# Thiết kế khóa nhóm với equals và hashCode

> **Chương:** Collections trong Java  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách `HashMap`, `HashSet` và `Collectors.groupingBy` sử dụng `hashCode()` và `equals()` để xác định các phần tử có thuộc **cùng một nhóm logic** hay không.
2. Phân biệt **khóa nghiệp vụ**, **khóa nhóm**, **khóa phân vùng** và **ID của lần giao sự kiện**; biết tại sao một khóa thiếu tenant/time/currency dễ làm sai kết quả.
3. Tuân thủ hợp đồng của `Object.equals` và `Object.hashCode`: phản xạ, đối xứng, bắc cầu, nhất quán, đối tượng không bằng `null`; đối tượng bằng nhau phải có hash giống nhau.
4. Thiết kế **khóa ghép bất biến** bằng `record` Java 17 hoặc một class thủ công, dùng chính xác các thuộc tính và phép chuẩn hóa do hợp đồng dữ liệu quy định.
5. Nhận biết lỗi phổ biến: thiếu override `hashCode`, dùng `==` thay cho `equals` trên `String`, khóa mutable, dựa vào array/list mutable, so sánh `BigDecimal` khác scale, xử lý `null` không rõ và dùng thời gian sai múi giờ.
6. Viết pipeline Java 17 lọc, dedup và `groupingBy` theo `(tenantId, accountId, minuteStartUtc)`, đối soát kết quả từ `HashMap.merge`, `Collectors.groupingBy` và `groupingByConcurrent`.
7. Hiểu sự khác nhau giữa **equality dùng để nhóm** và **partitioner/hash ổn định xuyên tiến trình**, đặc biệt khi scale-out, khôi phục state, checkpoint hoặc dùng các phiên bản schema/rule khác nhau.
8. Xây dựng kiểm thử contract, property-based tests, ma trận dữ liệu xấu và kiểm tra **count/sum theo từng khóa** để phát hiện việc gộp nhầm hoặc tách nhóm sai.

## 2. Bài toán: khi hai bản ghi có vẻ giống nhau nhưng không được gom như mong đợi

Một pipeline DATA_PROCESSING nhận sự kiện thanh toán và tính **số giao dịch cùng tổng tiền VND theo tenant, tài khoản, phút UTC**.

Nguồn có thể chứa:

- `" a01 "`, `"A01"` cùng là một tài khoản nếu hợp đồng cho phép **bỏ khoảng trắng đầu/cuối và không phân biệt chữ hoa/thường**.
- `"T1/A01"` và `"T2/A01"` là **hai khách hàng khác tenant**, dù account ID giống nhau.
- `"T1/A01"` ở phút **10:00** và phút **10:01** thuộc **hai cửa sổ báo cáo khác nhau**.
- Một event có thể được giao lại do retry, nhưng cùng event ID phải được xử lý **một đóng góp nghiệp vụ** theo chính sách dedup.
- Một event `FAILED` không được góp vào KPI `CAPTURED` theo hợp đồng ví dụ.

Cần phân biệt hai quan hệ:

1. **Quan hệ trùng event:** cùng `(sourceNamespace, eventId)` và cùng canonical payload, dùng để tránh giao lại gây cộng trùng.
2. **Quan hệ cùng nhóm:** cùng `(tenantId, canonicalAccountId, minuteStartUtc)`, dùng để `count/sum`.

Hai sự kiện E01 và E02 khác ID nhưng cùng tài khoản/phút **phải được cộng chung nhóm**. Hai bản giao E01 trùng ID không được coi là **hai giao dịch mới** chỉ vì chúng cùng GroupKey.

### 2.1. Dữ liệu xuyên suốt bài

Tất cả thời điểm thuộc ngày **29/11/2026 UTC**:

| Delivery | eventId | tenant | account thô | Giờ UTC | Trạng thái | VND |
| ---: | --- | --- | --- | --- | --- | ---: |
| 1 | E01 | T1 | `" a01 "` | 10:00:10 | CAPTURED | 100000 |
| 2 | E02 | T1 | `"A01"` | 10:00:25 | CAPTURED | 50000 |
| 3 | E03 | T1 | `"A02"` | 10:00:40 | CAPTURED | 70000 |
| 4 | E04 | T2 | `"A01"` | 10:00:47 | CAPTURED | 90000 |
| 5 | E05 | T1 | `"A01"` | 10:01:02 | CAPTURED | 30000 |
| 6 | E06 | T1 | `"a02"` | 10:01:06 | CAPTURED | 20000 |
| 7 | E07 | T2 | `"A01"` | 10:01:14 | CAPTURED | 10000 |
| 8 | E08 | T1 | `"A01"` | 10:00:55 | FAILED | 40000 |
| 9 | E01 (replay) | T1 | `" a01 "` | 10:00:10 | CAPTURED | 100000 |
| 10 | E10 | T1 | `"A02"` | 10:00:58 | CAPTURED | 5000 |

Có **10 deliveries**, **1 FAILED**, **1 CAPTURED replay trùng hoàn toàn** và **8 CAPTURED phân biệt**. Tổng đúng:

\[
100000+50000+70000+90000+30000+20000+10000+5000
=375000\;\text{VND}.
\]

Kết quả chuẩn:

| GroupKey (tenant/account/phút UTC) | count | sumVnd |
| --- | ---: | ---: |
| T1 / A01 / 10:00 | 2 | 150000 |
| T1 / A01 / 10:01 | 1 | 30000 |
| T1 / A02 / 10:00 | 2 | 75000 |
| T1 / A02 / 10:01 | 1 | 20000 |
| T2 / A01 / 10:00 | 1 | 90000 |
| T2 / A01 / 10:01 | 1 | 10000 |
| **Toàn bộ 6 groups** | **8** | **375000** |

Nếu quên `tenantId`, hai khoản `T1/A01` và `T2/A01` có thể bị trộn. Nếu dùng account thô không chuẩn hóa, `" a01 "` và `"A01"` có thể thành hai khóa. Nếu quên phút, giao dịch 10:01 bị cộng vào 10:00. Những sai lệch này **không nhất thiết làm grand total thay đổi**, nên cần đối soát từng GroupKey.

## 3. Khóa nhóm là một định nghĩa về “hai bản ghi thuộc cùng nhóm”

### 3.1. Quan hệ tương đương nghiệp vụ

Định nghĩa:

\[
k(e)=
\big(\operatorname{tenant}(e),\,
\operatorname{canonicalAccount}(e),\,
\operatorname{minuteStartUtc}(e)\big).
\]

Hai events thuộc cùng nhóm nếu:

\[
e_1\sim e_2
\iff k(e_1).equals(k(e_2)).
\]

Ở đây `equals` của `GroupKey` được thiết kế để phản ánh **ý nghĩa nghiệp vụ** của ba trường. Nhóm không được xác định bằng “các đối tượng có cùng địa chỉ bộ nhớ”, “cùng hash” hoặc “cùng nội dung JSON thô”.

Khi hợp đồng yêu cầu thêm `currency`, `businessType`, `schemaVersion` hoặc `dimensionEffectiveDate` vào grain, **GroupKey cũng phải thay đổi**. Đừng tự thêm/bớt thuộc tính chỉ để map có ít phần tử hơn.

### 3.2. Cái gì nên và không nên đặt vào GroupKey?

| Trường | Có thuộc GroupKey ví dụ? | Lý do |
| --- | --- | --- |
| `tenantId` | **Có** | Cô lập namespace của account |
| `canonicalAccountId` | **Có** | Định danh nhóm khách hàng |
| `minuteStartUtc` | **Có** | Phút xảy ra sự kiện theo event time |
| `eventId` | **Không** | Dùng cho dedup; nếu thêm sẽ tách mỗi event thành nhóm riêng |
| `amountVnd` | **Không** | Đại lượng được tổng hợp; nếu thêm sẽ chia theo mức tiền |
| `processingTime` | **Không** | Retry sẽ làm đổi GroupKey nếu dùng giờ xử lý |
| `deliveryAttempt` | **Không** | Cùng business event có thể được giao lại |
| `workerId`/`partitionNumber` | **Không** | Thuộc hạ tầng thực thi, không phải grain nghiệp vụ |
| `currency` | Nếu nguồn đa tiền tệ | Phải nhóm theo currency hoặc chuẩn hóa tỷ giá có version |
| `ruleVersion` | Theo contract output | Có thể thuộc namespace của snapshot/output, không mặc định là GroupKey |

**GroupKey không thay thế việc lọc/dedup**. Dedupe dùng identity của sự kiện hoặc business revision, còn group-by gom nhiều sự kiện hợp lệ vào một nhóm.

### 3.3. Đừng chọn group key chỉ từ dữ liệu có sẵn

Dễ viết:

~~~java
Map<String, Long> byAccount = ...;
~~~

Nhưng đây là một thiết kế **thiếu phạm vi** nếu một account ID có thể tồn tại trong nhiều tenants hoặc nhiều windows. Việc input hiện tại chỉ có một tenant **không phải lý do** để bỏ tenant khỏi key nếu hợp đồng cho phép nhiều tenant.

Thiết kế đúng phải xuất phát từ **grain**, không từ dữ liệu thử nghiệm nhỏ.

## 4. HashMap dùng `hashCode` và `equals` như thế nào?

### 4.1. Hai bước có vai trò khác nhau

Ở mức khái niệm, khi gọi:

~~~java
map.merge(groupKey, partial, Summary::merge);
~~~

`HashMap` làm các bước gần như sau:

1. Lấy `groupKey.hashCode()` và xử lý giá trị hash nội bộ để chọn vị trí/bucket.
2. Trong các entry có khả năng khớp, dùng `equals` để xác định đây là **cùng một key logic**.
3. Nếu key đã tồn tại, merge vào value của entry đó; nếu chưa có, tạo entry mới.
4. Khi `get`, `containsKey` và `remove`, tiếp tục dựa trên hash/equality tương ứng.

Đây là mô tả **ngữ nghĩa**, không phải cam kết về cấu trúc bucket, thứ tự duyệt hay độ phức tạp của mọi phiên bản triển khai.

### 4.2. `hashCode` bằng nhau chưa chắc `equals` bằng nhau

Một hash là giá trị `int`; không thể mã hóa duy nhất mọi tuple String/Instant có thể tồn tại vào 32 bit. **Va chạm hash là bình thường**, không phải bằng chứng hai keys bằng nhau.

~~~text
k1.hashCode() == k2.hashCode()
    KHÔNG suy ra k1.equals(k2).

k1.equals(k2) == true
    BẮT BUỘC k1.hashCode() == k2.hashCode().
~~~

Ví dụ hai `String` khác nhau có thể cùng hash:

~~~java
System.out.println("FB".hashCode() == "Ea".hashCode()); // true
System.out.println("FB".equals("Ea"));                  // false
~~~

`HashMap` vẫn phân biệt hai key đó nhờ `equals`. **Không được** dùng `hashCode` một mình làm ID bản ghi hoặc nhóm.

### 4.3. Vì sao chỉ override equals mà không override hashCode là lỗi?

Đây là **phản ví dụ**:

~~~java
final class BrokenKey {
    final String account;

    BrokenKey(String account) {
        this.account = account;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof BrokenKey that
            && account.equals(that.account);
    }

    // Sai: kế thừa Object.hashCode() theo identity.
}

Map<BrokenKey, Integer> totals = new HashMap<>();
totals.put(new BrokenKey("A01"), 1);
Integer seen = totals.get(new BrokenKey("A01"));
~~~

Hai đối tượng `BrokenKey("A01")` được `equals` coi bằng nhau nhưng có thể có **hash khác nhau** theo `Object.hashCode`. Khi đó `HashMap.get` có thể trả `null` dù entry nghiệp vụ tương ứng đã có.

Đây là **vi phạm hợp đồng**, không chỉ vấn đề hiệu năng. Nếu override `equals`, phải override `hashCode` trên **cùng tập trường định nghĩa equality**.

### 4.4. Vì sao `==` không thay thế `equals` cho String?

~~~java
String a = new String("A01");
String b = new String("A01");

System.out.println(a == b);      // false: object identity
System.out.println(a.equals(b)); // true: string content
~~~

String literal interning đôi khi làm `==` “có vẻ đúng” trong một phép thử, nhưng không phải hợp đồng equality của String. Với account ID lấy từ CSV, JSON, database hoặc API, phải dùng `String.equals` sau bước canonicalization theo business rules.

## 5. Hợp đồng chuẩn của equals và hashCode

### 5.1. Năm thuộc tính của equals

Với các đối tượng không null `x,y,z`:

1. **Reflexive:** `x.equals(x) == true`.
2. **Symmetric:** nếu `x.equals(y)` thì `y.equals(x)`.
3. **Transitive:** nếu `x.equals(y)` và `y.equals(z)` thì `x.equals(z)`.
4. **Consistent:** nếu các trường tham gia equality không thay đổi, nhiều lần gọi `equals` phải cho kết quả nhất quán.
5. **Non-null:** `x.equals(null) == false`.

Ngoài ra:

\[
x.equals(y)\Rightarrow x.hashCode()=y.hashCode().
\]

Hướng ngược lại không bắt buộc.

### 5.2. Consistency của hashCode

Theo hợp đồng, một đối tượng không đổi ở các trường dùng cho `equals` cần trả cùng giá trị `hashCode` giữa các lần gọi trong cùng lần thực thi. Java **không cam kết** hash tùy ý có giá trị giống nhau giữa các JVM/phiên bản thư viện.

Một `hashCode` trả về cùng một giá trị cho mọi đối tượng vẫn **đúng về hợp đồng equality** nhưng có hiệu năng kém vì nhiều va chạm. Một `hashCode` có phân bố tốt nhưng dùng trường khác `equals` là **sai hợp đồng**.

### 5.3. Không sửa các trường tham gia equality sau khi làm map key

`HashMap` lưu entry dựa trên hash của key tại thời điểm ghi. Nếu sau đó sửa `key.accountId` hoặc `key.windowStart` mà không xây lại map, `get`/`remove` có thể **không tìm được entry**, và map có thể xuất hiện hành vi khó giải thích.

Bất biến:

> **Trong suốt thời gian một đối tượng làm key cho hash-based collection, các giá trị dùng bởi `equals` và `hashCode` phải ổn định.**

Dù `HashMap` có thể không bị lỗi ngay trong mọi input, hành vi truy vấn không còn đáng tin. Hãy dùng **immutable keys**, không mutate rồi “hy vọng hash map tự reindex”.

## 6. Thiết kế khóa ghép bất biến bằng Java 17 record

### 6.1. Tại sao record phù hợp?

Trong Java 17, một `record` tự tạo:

- Private final fields cho các components.
- Public accessor như `tenantId()`, `accountId()`.
- `equals` và `hashCode` dựa trên **các record components**.
- `toString` hỗ trợ quan sát/logging.

Ví dụ:

~~~java
record GroupKey(
    String tenantId,
    String accountId,
    Instant minuteStartUtc
) {}
~~~

Hai `GroupKey` có cùng cả ba component và component equality tương ứng sẽ được coi bằng nhau, kể cả khi được khởi tạo riêng.

**Nhưng record chỉ bảo đảm reference field là final**, không tự làm object lồng bên trong bất biến. Nếu component là `List` mutable hoặc `byte[]`, record vẫn có thể chứa đối tượng thay đổi sau khi làm map key.

### 6.2. Canonicalization phải xảy ra trước khi tạo key

Giả sử hợp đồng tài khoản quy định:

- Bỏ khoảng trắng Unicode được Java nhận là whitespace ở **đầu/cuối**.
- Không phân biệt chữ hoa/thường cho mã tài khoản.
- Mã tenant cũng theo dạng uppercase.
- Không tự xóa khoảng trắng **bên trong** account, không tự đổi định danh Unicode theo NFKC trừ khi contract cho phép.

Một hàm minh họa:

~~~java
static String canonicalId(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("Missing ID");
    }
    String result = raw.strip().toUpperCase(Locale.ROOT);
    if (result.isEmpty()) {
        throw new IllegalArgumentException("Blank ID");
    }
    return result;
}
~~~

`Locale.ROOT` tránh phụ thuộc default locale của worker; ví dụ các quy tắc chữ hoa/thường trong Turkish locale có thể gây kết quả khác. `strip()` tốt hơn `trim()` trong việc xử lý nhiều whitespace Unicode, nhưng không đồng nghĩa loại được **mọi** ký tự hiển thị như khoảng trắng; cần kiểm tra theo hợp đồng dữ liệu.

**Quan trọng:** chuẩn hóa làm **thay đổi nghĩa equality**. Nếu account IDs phân biệt chữ hoa/thường, không được tùy tiện uppercase. Ví dụ trong bài **đã giả định** hợp đồng cho phép hai bước strip + uppercase.

### 6.3. Validate bất biến ngay tại lúc tạo key

~~~java
record GroupKey(
    String tenantId,
    String accountId,
    Instant minuteStartUtc
) {
    GroupKey {
        tenantId = canonicalId(tenantId);
        accountId = canonicalId(accountId);

        Objects.requireNonNull(
            minuteStartUtc, "minuteStartUtc"
        );

        if (!minuteStartUtc.equals(
                minuteStartUtc.truncatedTo(
                    ChronoUnit.MINUTES
                ))) {
            throw new IllegalArgumentException(
                "Key must start at a UTC minute"
            );
        }
    }
}
~~~

Với **compact constructor** của record, Java dùng các giá trị parameters sau khi chuẩn hóa để gán vào các final fields. `Instant` là immutable và mô tả mốc UTC tuyệt đối, tránh việc hai worker dùng local timezone khác nhau cho `LocalDateTime`.

Không nên dùng `Instant.now()` để tạo key của một payment khi KPI dựa trên `occurredAt`; retry lúc 10:06 không được đổi event của 10:00 sang group 10:06.

### 6.4. Thành phần nào của record tham gia equality?

**Mọi record components** tham gia `equals`/`hashCode` tự sinh, kể cả component thêm sau này. Nếu thêm `debugLabel` hoặc `sourceFile` vào `GroupKey` dưới dạng component, nó có thể **làm đổi logic nhóm** và phân rã một group thành nhiều.

Các thuộc tính chỉ phục vụ quan sát nên nằm trong **record event**, summary metadata hoặc cấu trúc khác, không đặt trong key record trừ khi chúng đúng là thành phần của grain.

### 6.5. HashMap cho phép collision, record không tự tạo partitioner chuẩn cụm

`GroupKey.hashCode()` giúp lookup trong **JVM đang chạy**, không thay thế giao thức shard được version hóa. Một hệ phân tán cần hash/serialization/partitioner nhất quán giữa workers và khi rescale; Java record không cung cấp điều đó tự động.

## 7. Khóa mutable: lỗi khó tái hiện trong xử lý dữ liệu

### 7.1. Phản ví dụ thay account sau khi put

~~~java
final class MutableKey {
    String accountId;

    MutableKey(String accountId) {
        this.accountId = accountId;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
            && Objects.equals(accountId, that.accountId);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(accountId);
    }
}

MutableKey key = new MutableKey("A01");
Map<MutableKey, Long> map = new HashMap<>();
map.put(key, 100_000L);

key.accountId = "A02"; // nguy hiểm: đã thay hash/equality
Long found = map.get(key); // có thể null: không được dựa vào kết quả
~~~

Dù object còn nằm trong map, lookup có thể đi tới bucket khác vì hash đã thay. Một số trường hợp tình cờ vẫn hoạt động do collision hoặc bucket index không thay, nhưng **không có bảo đảm**.

**Cách đúng:** tạo một `GroupKey` immutable mới và cập nhật trạng thái theo key mới bằng thao tác nghiệp vụ rõ (có thể phải rút contribution từ group cũ rồi cộng vào group mới).

### 7.2. Record chứa List hoặc array vẫn có nguy cơ

~~~java
record ListKey(List<String> parts) {}

List<String> parts = new ArrayList<>();
parts.add("T1");
parts.add("A01");

ListKey key = new ListKey(parts);
Map<ListKey, Long> totals = new HashMap<>();
totals.put(key, 1L);

parts.add("10:00"); // List.hashCode/equals của key thay đổi
~~~

`record` không tự defensive-copy `parts`. Có thể viết constructor:

~~~java
record SafeListKey(List<String> parts) {
    SafeListKey {
        parts = List.copyOf(parts);
    }
}
~~~

Vẫn phải bảo đảm **phần tử bên trong list** cũng bất biến hoặc có equality ổn định. Với `byte[]`, record không tự deep-copy; array mặc định có `equals/hashCode` theo identity và phần tử có thể mutate. Nếu thật sự cần array làm key, hãy thiết kế wrapper bất biến và dùng `Arrays.equals/hashCode` đúng phạm vi, thay vì tin record sinh ra phép so sánh nội dung mảng.

### 7.3. Bản ghi mutable trong pipeline stream

Một stream pipeline dạng:

~~~java
events.parallelStream()
    .collect(Collectors.groupingBy(
        event -> event.getMutableGroupKey()
    ));
~~~

có thể sai nếu object key bị thay đổi bởi thread khác hoặc bởi chính pipeline trong lúc collector đang chạy. `groupingByConcurrent` **không làm mutable keys thành an toàn**; nó chỉ giải quyết một phần đồng thời của map/collector.

Lý tưởng là **normalize → tạo immutable key → aggregate**, không mutate records hoặc key trong khi đang grouping.

## 8. Chọn trường khóa và chuẩn hóa theo hợp đồng

### 8.1. Null và giá trị thiếu

`HashMap` cho phép một key `null` và một số values `null`, nhưng trong Java 17, `Collectors.groupingBy(classifier)` **không chấp nhận classifier trả về null** và có thể ném `NullPointerException`. `Map.of` cũng không chấp nhận null.

Thay vì mặc định `null → ""` hoặc `"UNKNOWN"`, chọn rõ policy:

- **Reject/quarantine:** nếu ID là bắt buộc.
- **Nhóm unknown riêng:** chỉ khi nghiệp vụ muốn tổng hợp toàn bộ missing IDs vào một nhóm, và dùng sentinel/enum không nhầm với ID thật.
- **Derived key:** chỉ khi có quy tắc xác định và có thể audit.
- **Separate missing-reason groups:** nếu cần tách `MISSING`, `INVALID`, `UNRESOLVED`.

Dùng một String `"UNKNOWN"` không có namespace có thể va chạm với một account ID thật cũng mang tên UNKNOWN.

### 8.2. Tenant và namespace

Hai tenants có thể đều có `accountId="A01"`. Nếu không có tenant trong GroupKey, `HashMap` sẽ gộp sai; một `hashCode` “chất lượng cao” không sửa được lỗi mô hình.

Nếu có source namespaces, region hoặc ledger khác nhau, xác định **identity domain** thực tế. Một sự kiện có `eventId="E01"` ở hai sources không nhất thiết là duplicate nếu event ID chỉ unique trong từng nguồn.

### 8.3. Currency và kiểu số

Trong ví dụ toàn bộ tiền là VND và kiểu `long`. Nếu đầu vào đa currency:

- Thêm `currency` vào GroupKey; hoặc
- Quy đổi về một đơn vị đích theo **tỷ giá/version/rounding policy** đã chốt trước grouping.

Không cộng trực tiếp 100 USD với 100 VND rồi đặt tên tổng là VND. Không dùng `double` cho tổng tiền đòi độ chính xác decimal; có thể dùng minor units `long` với `Math.addExact` hoặc `BigDecimal` theo contract.

### 8.4. BigDecimal trong key: equals có tính scale

~~~java
new BigDecimal("1.0").compareTo(
    new BigDecimal("1.00")) == 0; // true

new BigDecimal("1.0").equals(
    new BigDecimal("1.00"));      // false
~~~

`BigDecimal.equals` phân biệt **scale**. Nếu nghiệp vụ cần 1.0 và 1.00 thuộc một nhóm, phải canonicalize giá trị theo quy tắc rõ, ví dụ `stripTrailingZeros()` hoặc setScale theo currency/precision. Không dùng comparator so sánh tiền làm hash equality một cách ngầm.

Ngược lại, nếu scale mang ý nghĩa dữ liệu quan trọng, không được tự bỏ. Tốt hơn đừng đưa **amount** vào GroupKey nếu mục tiêu là tổng hợp amount.

### 8.5. Số thực và các góc cạnh của equality

Với `Double`/`Float`, có các trường hợp NaN và âm không (`-0.0`) khiến equality/hash khác kỳ vọng của toán học thông thường. Key dùng số thực có thể làm group không ổn định do rounding.

Nếu dữ liệu là cảm biến, cân nhắc lượng tử hóa/quy định khoảng giá trị **trước khi tạo key**, nhưng phải mô tả bucket boundary rõ. Không dùng giá trị floating-point được tính toán gần đúng làm group identity mà không có tolerance/bucketing contract.

### 8.6. LocalDateTime, Instant và timezone

Với event time, nhóm theo phút UTC nên dùng:

~~~java
Instant minute =
    event.occurredAt().truncatedTo(
        ChronoUnit.MINUTES
    );
~~~

`Instant` là mốc tuyệt đối. `LocalDateTime` không chứa timezone/offset; hai máy có múi giờ cấu hình khác nhau có thể diễn giải một chuỗi local time thành hai instant khác nhau. Nếu cần nhóm theo **ngày địa phương của tenant**, phải có `ZoneId` nghiệp vụ và quy tắc DST/cut, không đổi `ZoneId.systemDefault()` tùy nơi chạy.

### 8.7. Unicode, case-folding và canonical version

Hai chuỗi “trông giống nhau” có thể khác mã Unicode (ký tự dựng sẵn/tổ hợp, ký tự confusable, whitespace). `String.equals` so sánh nội dung chuỗi, không tự chuẩn hóa Unicode theo nghiệp vụ.

Có thể dùng `Normalizer.normalize(..., Form.NFC)` nếu hợp đồng cho phép; NFKC, case folding và bỏ dấu có thể gộp các định danh **khác nhau** nên cần phê duyệt trước. Ghi **normalizationVersion** trong rule/output metadata khi thay đổi cách chuẩn hóa, để backfill đúng.

Khi một worker dùng rule v1 và worker khác dùng v2, cùng input có thể sinh **hai GroupKeys khác nhau** và khó merge. Tái lập dữ liệu đòi cùng schema/rule/reference versions.


## 9. Java 17: nhóm theo khóa ghép bằng Collections và Stream API

### 9.1. Mục đích, phạm vi và giả định

Chương trình `GroupingKeyExample.java` sử dụng **Java 17** và **không cần thư viện ngoài**. Nó thực hiện:

1. Đọc một tập `List<Event>` hữu hạn gồm 10 deliveries.
2. Validate schema cơ bản, currency `VND` và event time `Instant`.
3. Lọc chỉ `CAPTURED`.
4. Dedupe những CAPTURED có cùng `eventId` và **payload giống nhau**; cùng ID mà payload khác thì fail, không âm thầm coi là cùng revision.
5. Chuẩn hóa tenant/account bằng `strip().toUpperCase(Locale.ROOT)` theo hợp đồng của **ví dụ**, tạo `GroupKey` bất biến gồm tenant, account và phút UTC.
6. Gom bằng ba cách: `HashMap.merge` trong vòng lặp, `Collectors.groupingBy` và `parallelStream().collect(groupingByConcurrent(...))`.
7. Đối chiếu cả ba map với oracle `Map.of` gồm sáu nhóm.
8. In count/sum có **thứ tự xác định** bằng comparator; không dựa vào thứ tự duyệt `HashMap`.

**Giới hạn:** Đây là demo **một JVM với nguồn hữu hạn**, không mô phỏng network shuffle, distributed checkpoint, state store hay sink commit. Dedup trong `LinkedHashMap` giữ mọi eventId của tập ví dụ, **không phải thuật toán memory-bounded cho stream vô hạn**.

### 9.2. Chương trình Java 17 hoàn chỉnh

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class GroupingKeyExample {

    enum Kind { CAPTURED, FAILED }

    record Event(
        String eventId,
        String tenantId,
        String rawAccountId,
        String currency,
        Kind kind,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || rawAccountId == null
                    || rawAccountId.isBlank()
                    || !Objects.equals(currency, "VND")
                    || kind == null || occurredAt == null
                    || amountVnd < 0L
                    || (kind == Kind.CAPTURED
                        && amountVnd == 0L)) {
                throw new IllegalArgumentException(
                    "Invalid event"
                );
            }
        }
    }

    // Trong ví dụ này tenant/account đều không phân biệt
    // hoa-thường và được bỏ whitespace đầu/cuối.
    static String canonicalId(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException(
                "Missing identifier"
            );
        }
        String canonical =
            raw.strip().toUpperCase(Locale.ROOT);
        if (canonical.isEmpty()) {
            throw new IllegalArgumentException(
                "Blank identifier"
            );
        }
        return canonical;
    }

    // Mọi component tham gia equals/hashCode của record.
    // Chỉ dùng các loại immutable: String + Instant.
    record GroupKey(
        String tenantId,
        String accountId,
        Instant minuteStartUtc
    ) {
        GroupKey {
            tenantId = canonicalId(tenantId);
            accountId = canonicalId(accountId);
            Objects.requireNonNull(
                minuteStartUtc, "minuteStartUtc"
            );
            if (!minuteStartUtc.equals(
                    minuteStartUtc.truncatedTo(
                        ChronoUnit.MINUTES
                    ))) {
                throw new IllegalArgumentException(
                    "Expected minute boundary"
                );
            }
        }

        static GroupKey from(Event event) {
            return new GroupKey(
                event.tenantId(),
                event.rawAccountId(),
                event.occurredAt().truncatedTo(
                    ChronoUnit.MINUTES
                )
            );
        }
    }

    record Summary(long count, long totalVnd) {
        static final Summary ZERO =
            new Summary(0L, 0L);

        static Summary one(Event event) {
            return new Summary(1L, event.amountVnd());
        }

        static Summary merge(Summary left, Summary right) {
            return new Summary(
                Math.addExact(left.count(), right.count()),
                Math.addExact(
                    left.totalVnd(), right.totalVnd()
                )
            );
        }
    }

    // Dedup theo eventId là một bước KHÁC với group-by.
    // Chỉ áp dụng trên CAPTURED cho contract mẫu này.
    static List<Event> uniqueCaptured(
        List<Event> deliveries
    ) {
        Map<String, Event> byEventId =
            new LinkedHashMap<>();

        for (Event event : deliveries) {
            if (event.kind() != Kind.CAPTURED) {
                continue;
            }

            Event previous = byEventId.putIfAbsent(
                event.eventId(), event
            );
            if (previous != null
                    && !previous.equals(event)) {
                throw new IllegalStateException(
                    "Conflicting eventId: "
                    + event.eventId()
                );
            }
        }

        return List.copyOf(byEventId.values());
    }

    static Map<GroupKey, Summary> imperative(
        List<Event> canonical
    ) {
        Map<GroupKey, Summary> result = new HashMap<>();

        for (Event event : canonical) {
            result.merge(
                GroupKey.from(event),
                Summary.one(event),
                Summary::merge
            );
        }
        return Map.copyOf(result);
    }

    static Map<GroupKey, Summary> streamGrouping(
        List<Event> canonical
    ) {
        return Map.copyOf(
            canonical.stream().collect(
                Collectors.groupingBy(
                    GroupKey::from,
                    Collectors.reducing(
                        Summary.ZERO,
                        Summary::one,
                        Summary::merge
                    )
                )
            )
        );
    }

    static Map<GroupKey, Summary> parallelGrouping(
        List<Event> canonical
    ) {
        return Map.copyOf(
            canonical.parallelStream().collect(
                Collectors.groupingByConcurrent(
                    GroupKey::from,
                    Collectors.reducing(
                        Summary.ZERO,
                        Summary::one,
                        Summary::merge
                    )
                )
            )
        );
    }

    static List<Event> sample() {
        return List.of(
            new Event("E01", "T1", " a01 ", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:10Z"),
                100_000L),
            new Event("E02", "T1", "A01", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:25Z"),
                50_000L),
            new Event("E03", "T1", "A02", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:40Z"),
                70_000L),
            new Event("E04", "T2", "A01", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:47Z"),
                90_000L),
            new Event("E05", "T1", "A01", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:02Z"),
                30_000L),
            new Event("E06", "T1", "a02", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:06Z"),
                20_000L),
            new Event("E07", "T2", "A01", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:14Z"),
                10_000L),
            new Event("E08", "T1", "A01", "VND",
                Kind.FAILED,
                Instant.parse("2026-11-29T10:00:55Z"),
                40_000L),
            // E01 được giao lại với payload giống hệt.
            new Event("E01", "T1", " a01 ", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:10Z"),
                100_000L),
            new Event("E10", "T1", "A02", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:58Z"),
                5_000L)
        );
    }

    static void require(boolean check, String description) {
        if (!check) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        List<Event> deliveries = sample();
        List<Event> canonical =
            uniqueCaptured(deliveries);

        long filtered = deliveries.stream()
            .filter(e -> e.kind() == Kind.FAILED)
            .count();
        long duplicates =
            deliveries.size() - filtered - canonical.size();

        Instant minute10 =
            Instant.parse("2026-11-29T10:00:00Z");
        Instant minute11 =
            Instant.parse("2026-11-29T10:01:00Z");

        GroupKey key1 =
            new GroupKey("T1", " a01 ", minute10);
        GroupKey key2 =
            new GroupKey("t1", "A01", minute10);
        GroupKey differentTenant =
            new GroupKey("T2", "A01", minute10);
        GroupKey differentMinute =
            new GroupKey("T1", "A01", minute11);

        require(key1.equals(key2),
            "Equivalent canonical key");
        require(key1.hashCode() == key2.hashCode(),
            "Equal keys require equal hash");
        require(!key1.equals(differentTenant),
            "Tenant isolation");
        require(!key1.equals(differentMinute),
            "Window isolation");
        require(!key1.equals(null),
            "Non-null equality");

        Map<GroupKey, Summary> expected = Map.of(
            new GroupKey("T1", "A01", minute10),
                new Summary(2L, 150_000L),
            new GroupKey("T1", "A01", minute11),
                new Summary(1L, 30_000L),
            new GroupKey("T1", "A02", minute10),
                new Summary(2L, 75_000L),
            new GroupKey("T1", "A02", minute11),
                new Summary(1L, 20_000L),
            new GroupKey("T2", "A01", minute10),
                new Summary(1L, 90_000L),
            new GroupKey("T2", "A01", minute11),
                new Summary(1L, 10_000L)
        );

        Map<GroupKey, Summary> fromMap =
            imperative(canonical);
        Map<GroupKey, Summary> fromStream =
            streamGrouping(canonical);
        Map<GroupKey, Summary> fromParallel =
            parallelGrouping(canonical);

        require(deliveries.size() == 10,
            "Source deliveries");
        require(filtered == 1 && duplicates == 1
                && canonical.size() == 8,
            "Filter and dedup");
        require(expected.equals(fromMap)
                && expected.equals(fromStream)
                && expected.equals(fromParallel),
            "Group totals differ");
        require(expected.size() == 6,
            "Unexpected group cardinality");

        Summary grand = fromMap.values().stream()
            .reduce(Summary.ZERO, Summary::merge);
        require(grand.equals(new Summary(8L, 375_000L)),
            "Grand reconciliation");

        System.out.printf(
            "deliveries=%d filtered=%d duplicates=%d accepted=%d%n",
            deliveries.size(), filtered, duplicates,
            canonical.size()
        );
        System.out.println("keysEquivalent=true");
        System.out.printf(
            "imperativeGroups=%d streamGroups=%d parallelGroups=%d%n",
            fromMap.size(), fromStream.size(),
            fromParallel.size()
        );

        Comparator<Map.Entry<GroupKey, Summary>> order =
            Comparator.comparing(
                (Map.Entry<GroupKey, Summary> entry) ->
                    entry.getKey().tenantId()
            ).thenComparing(
                entry -> entry.getKey().accountId()
            ).thenComparing(
                entry -> entry.getKey().minuteStartUtc()
            );

        fromMap.entrySet().stream()
            .sorted(order)
            .forEach(entry -> {
                GroupKey key = entry.getKey();
                Summary value = entry.getValue();
                System.out.printf(
                    "%s/%s/%s count=%d totalVnd=%d%n",
                    key.tenantId(), key.accountId(),
                    key.minuteStartUtc(), value.count(),
                    value.totalVnd()
                );
            });

        System.out.printf(
            "grandCount=%d grandTotalVnd=%d%n",
            grand.count(), grand.totalVnd()
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Lưu thành `GroupingKeyExample.java`. Trong môi trường **Java 17**, có thể chạy:

~~~text
javac GroupingKeyExample.java
java GroupingKeyExample
~~~

### 9.3. Kết quả dự kiến

~~~text
deliveries=10 filtered=1 duplicates=1 accepted=8
keysEquivalent=true
imperativeGroups=6 streamGroups=6 parallelGroups=6
T1/A01/2026-11-29T10:00:00Z count=2 totalVnd=150000
T1/A01/2026-11-29T10:01:00Z count=1 totalVnd=30000
T1/A02/2026-11-29T10:00:00Z count=2 totalVnd=75000
T1/A02/2026-11-29T10:01:00Z count=1 totalVnd=20000
T2/A01/2026-11-29T10:00:00Z count=1 totalVnd=90000
T2/A01/2026-11-29T10:01:00Z count=1 totalVnd=10000
grandCount=8 grandTotalVnd=375000
RECONCILIATION=PASS
~~~

Các con số trong output là **kỳ vọng theo dữ liệu chương trình**, chưa phải xác nhận đã chạy trên máy. Mã mô tả cùng một kết quả logic theo ba chiến lược; không dùng kết quả này để kết luận `parallelStream` nhanh hơn hoặc có checkpoint chịu lỗi phân tán.

### 9.4. Vì sao ba cách grouping phải cho cùng map?

- **Vòng lặp `Map.merge`:** mỗi event tạo một `GroupKey` mới, HashMap dùng record `equals/hashCode` để nhận diện entry cũ.
- **`groupingBy`:** collector phân chia canonical events theo đúng `GroupKey.from` và `Summary.merge`.
- **`groupingByConcurrent`:** có thể tổ chức giảm song song trong một JVM; key record bất biến, result per-key phải khớp nếu phép combine đúng.
- **`Summary.merge`:** cộng `count`/`totalVnd` bằng `Math.addExact`. Với tập CAPTURED đã dedup, phép cộng số nguyên chính xác có tính kết hợp trong miền **không tràn**, nên thứ tự gộp không đổi giá trị cuối.

`HashMap`/`groupingBy` không cam kết thứ tự iteration. Phần output sử dụng `Comparator` trên tenant/account/Instant chỉ để hiển thị **ổn định**; không nên dùng thứ tự duyệt map làm thứ tự nghiệp vụ.

### 9.5. Vì sao không đưa eventId vào GroupKey?

E01 và E02 là **hai CAPTURED thật** của cùng T1/A01 trong phút 10:00; chúng phải tạo **count=2, sum=150000**. Nếu GroupKey chứa eventId, E01/E02 tạo hai nhóm khác nhau. Nếu chỉ nhóm theo account mà quên tenant/phút, nhiều nhóm thật lại bị trộn.

Dedup là bước dùng `eventId` **trước khi group**, không phải thay đổi equality của group key để chống trùng.

### 9.6. Phạm vi bảo vệ của demo

Đoạn mã không chứng minh:

- Idempotency bền vững sau crash JVM thật.
- Khả năng xử lý input không giới hạn mà không hết heap.
- Đồng bộ state giữa nhiều JVM/nodes.
- Tính đúng của currency conversion, CDC UPDATE/DELETE hoặc late-event correction.
- Thứ tự output cố định nếu bỏ comparator.
- Hiệu năng cao hơn của groupingByConcurrent trên mọi workload.

Tài liệu production cần thêm source contract, checkpoint/offset, state TTL, sink mode, retry, output revision và đối soát.

## 10. Thực hiện equals/hashCode bằng class thủ công khi không dùng record

### 10.1. Mẫu class bất biến

Với codebase cần class thông thường, một triển khai đúng có thể là:

~~~java
final class LegacyGroupKey {
    private final String tenantId;
    private final String accountId;
    private final Instant minuteStartUtc;

    LegacyGroupKey(
        String tenantId,
        String accountId,
        Instant minuteStartUtc
    ) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.accountId = Objects.requireNonNull(accountId);
        this.minuteStartUtc =
            Objects.requireNonNull(minuteStartUtc);
    }

    @Override
    public boolean equals(Object object) {
        if (this == object) {
            return true;
        }
        if (!(object instanceof LegacyGroupKey other)) {
            return false;
        }
        return tenantId.equals(other.tenantId)
            && accountId.equals(other.accountId)
            && minuteStartUtc.equals(
                other.minuteStartUtc
            );
    }

    @Override
    public int hashCode() {
        return Objects.hash(
            tenantId, accountId, minuteStartUtc
        );
    }
}
~~~

Đoạn này giả định caller đã canonicalize các IDs và minute **trước khi tạo** `LegacyGroupKey`. Trong một implementation nghiêm ngặt, constructor nên **tự validate/canonicalize** để không có đường khác tạo key sai, tương tự `record GroupKey` ở ví dụ chính.

Đặc biệt:

- `equals` so **đúng ba trường**.
- `hashCode` cũng sử dụng **đúng ba trường**.
- Các trường `private final` và các loại thành phần `String/Instant` bất biến.
- Class là `final` tránh vấn đề symmetry/transitivity khi subclass thêm trạng thái equality khác.
- Dùng `instanceof` pattern matching hợp lệ trên Java 17.

### 10.2. Không thêm trường “tiện ích” vào equals nếu grain không cần

Giả sử có thêm `sourceFile` để log. Nếu `equals`/`hashCode` bắt đầu so cả `sourceFile`, hai sự kiện cùng account/phút từ hai input files có thể thành hai nhóm khác nhau. Metadata không thuộc group identity nên để bên ngoài key hoặc trong value/lineage.

### 10.3. Vì sao kế thừa class key thường khó?

Một base key so tenant/account có thể coi hai đối tượng bằng nhau, trong khi subclass có thêm currency hoặc window và dùng equality khác. Điều này dễ phá **symmetric** hoặc **transitive** giữa base/subclass.

Ưu tiên **final immutable class/record**, hoặc sử dụng composition với một key type cụ thể cho từng grain, thay vì phân cấp inheritance phức tạp cho các khóa hash.

### 10.4. Thay đổi schema của key cũng thay đổi equality

Thêm một record component hoặc thay canonicalization có thể thay logic tạo nhóm sau deployment. Khi backfill hoặc merge state giữa versions, phải:

- Version hóa `GroupKey`/normalization contract.
- Di trú/recompute state hoặc chạy batch backfill có source cut pin.
- Không merge tùy tiện state được xây theo rule v1 với state v2.
- Kiểm tra total và cardinality trước/sau migration, theo từng tenant/key.
- Có rollback/output publication version khi đổi grouping rule.

## 11. HashMap, HashSet, groupingBy và TreeMap: lựa chọn có ảnh hưởng semantics

### 11.1. HashMap và HashSet

`HashMap<K,V>` dùng hash/equality của K; `HashSet<K>` thường dùng cùng semantics vì nó được xây trên cơ chế hash-based set.

~~~java
Set<GroupKey> keys = new HashSet<>();
keys.add(new GroupKey("T1", "A01", minute));
keys.add(new GroupKey("T1", " a01 ", minute));
// Nếu constructor canonicalize như ví dụ, size là 1.
~~~

**Lưu ý:** đây là minh họa với class `GroupKey` từ ví dụ chính; imports `Set/HashSet` cần được thêm nếu chạy snippet tách riêng. Thêm hai keys bằng nhau không tạo hai entry.

### 11.2. groupingBy trả map dựa trên equality của key

~~~java
Map<GroupKey, Long> counts =
    events.stream().collect(
        Collectors.groupingBy(
            GroupKey::from,
            Collectors.counting()
        )
    );
~~~

Đoạn này giả định `events` đã qua filter/dedup nếu KPI yêu cầu. `Collectors.counting()` đếm số **phần tử stream**, không biết phần tử nào là bản giao lại của cùng event.

`groupingBy(classifier)` mặc định có thể tạo `Map` theo implementation, không nên dựa vào loại map cụ thể hoặc iteration order nếu không cấu hình. Để yêu cầu loại map cụ thể, dùng overload có `mapFactory` phù hợp; nhưng **loại map không sửa được một classifier sai grain**.

### 11.3. groupingByConcurrent là in-process parallelism

~~~java
Map<GroupKey, Long> counts =
    events.parallelStream().collect(
        Collectors.groupingByConcurrent(
            GroupKey::from,
            Collectors.counting()
        )
    );
~~~

`groupingByConcurrent` có thể dùng concurrent map và phối hợp downstream collector, nhưng không có nghĩa “cứ mỗi key chạy song song hoàn toàn không lock”. Hot key, chi phí combiner, contention và overhead có thể làm tốc độ thấp hơn vòng lặp tuần tự.

**Không mutate key/record đang làm classifier**, không chia sẻ `HashMap` thường để các threads tự `merge` không đồng bộ, và không tự suy collector này có checkpoint/replay qua nhiều JVM.

### 11.4. TreeMap dùng Comparator thay vì hashCode

`TreeMap` sắp và xác định “cùng một key trong map” qua thứ tự comparator/natural order: nếu `compare(k1,k2)==0`, hai keys được coi là tương đương theo ordering của map, ngay cả khi `equals` cho kết quả khác.

Do đó comparator dùng cho `TreeMap` nên **consistent with equals** khi ứng dụng muốn semantics như `Map` thông thường. Nếu comparator chỉ so `accountId` mà bỏ tenant/time, một `TreeMap` có thể **đè/gộp nhầm** keys mà `HashMap` phân biệt.

`TreeMap` không phải cách “sửa collision hash”; chọn nó khi cần sorted traversal/range queries và có comparator phản ánh **toàn bộ grain**.

### 11.5. Đừng dùng toString làm key vì tiện

~~~java
String key = tenantId + "|" + accountId + "|" + minute;
~~~

Cách nối chuỗi có nguy cơ:

- Không escape delimiter, nên một component chứa `|` có thể làm hai tuple khác nhau cho cùng string.
- Có thay đổi format thời gian/timezone giữa versions.
- Khó kiểm soát null/canonicalization.
- Format serialization bị trộn với equality nghiệp vụ.

Ưu tiên typed `record GroupKey`; khi thật sự cần key dạng bytes/String cho cache/partition/network, hãy định nghĩa **schema/length-prefix/escaping và version** rõ.

## 12. Đánh giá và tối ưu chi phí của khóa nhóm

### 12.1. Bộ nhớ phụ thuộc số khóa, không chỉ số dòng

Với \(N\) records và \(K\) GroupKeys đang mở:

- Một `Map<GroupKey, Summary>` có state tăng theo **số nhóm K**.
- `Collectors.groupingBy(key, toList())` giữ **toàn bộ events** theo nhóm, có thể tăng bộ nhớ theo N.
- `Collectors.groupingBy(key, counting()/summingLong())` chỉ giữ **một accumulator mỗi nhóm**, tiết kiệm hơn khi không cần mọi input rows.

Ví dụ này dùng `Summary(count,sum)` nên state hợp logic tăng theo số groups, nhưng `uniqueCaptured` vẫn giữ **dedup ledger theo số event IDs** — trong một stream lâu dài nó có thể lớn hơn aggregate map nhiều lần.

### 12.2. Hash collisions, chất lượng hash và CPU

Độ phức tạp trung bình kỳ vọng của các thao tác hash map thường gần `O(1)` với hashing/phân bố hợp lý, nhưng không phải cam kết worst-case cho mọi pattern dữ liệu/implementation. Nhiều collisions có thể làm map chậm, tiêu CPU để gọi `equals`, nhất là khi key chứa String dài hoặc nested structures.

Không tự thay `hashCode` thành một hàm chỉ lấy **ký tự đầu của account**; điều này gây collisions lớn khi nhiều tài khoản cùng tiền tố. `Objects.hash` hoặc record auto-generated là điểm xuất phát an toàn về tính đúng, sau đó benchmark với dữ liệu thật.

### 12.3. Tạo GroupKey một lần hay nhiều lần?

Trong stream phức tạp, classifier có thể được chạy trong nhiều stages. Có thể chuẩn hóa sự kiện và tạo key sớm:

~~~java
record KeyedEvent(GroupKey key, Event event) {}

List<KeyedEvent> keyed = canonical.stream()
    .map(e -> new KeyedEvent(
        GroupKey.from(e), e
    ))
    .toList();
~~~

Đây là ví dụ với tên types từ chương trình chính. Trong production, phải chọn giữa **giảm tính lại canonicalization** và **chi phí giữ thêm objects/records**. Không giữ toàn bộ `keyed` trong heap nếu nguồn lớn; có thể xử lý tuần tự/streaming và chỉ giữ accumulator/state cần thiết.

### 12.4. Nếu cardinality K quá lớn

Khi số group keys có thể lên hàng chục triệu, ngay cả immutable key tốt cũng không giải quyết memory ceiling một JVM. Cân nhắc:

- Sort theo GroupKey rồi streaming aggregate từng nhóm.
- External sort hoặc hash partition/spill ra disk.
- Embedded state store theo key có eviction/TTL và checkpoint.
- Chia computation/state giữa workers hoặc nhiều nodes.
- Chốt window/watermark để giải phóng state khi hợp đồng cho phép.
- Đo peak RSS/heap/GC/spill và state-bytes, không chỉ đếm records.

**Đổi sang một hashCode “lạ” để cố gộp nhiều keys không phải cách tiết kiệm RAM đúng.** Nó làm sai semantic grain.


## 13. Từ khóa nhóm trong JVM tới keyed state phân tán

### 13.1. Bốn loại identity cần phân biệt

Trong một pipeline:

~~~mermaid
flowchart LR
    I["Nguồn events"] --> V["Validate + normalize"]
    V --> D["Dedup theo event/business ID"]
    D --> K["Immutable GroupKey"]
    K --> P["Partition/shuffle"]
    P --> S["Keyed aggregate/window state"]
    S --> O["Versioned sink + reconciliation"]
~~~

Có bốn khái niệm liên quan nhưng khác biệt:

1. **Event identity:** `eventId` hoặc `(sourceNamespace,eventId)` xác định một sự kiện đã được giao trước đó hay chưa.
2. **Group identity:** `GroupKey` xác định các contributions được cộng cùng nhóm.
3. **Partition/owner identity:** `partitionId` hoặc owner epoch cho biết worker đang giữ state của một tập keys.
4. **Output identity:** `(GroupKey,outputRevision)` hoặc change ID cho biết một kết quả ở sink đã được công bố trước đó hay chưa.

Không thể thay mọi loại ID bằng `groupKey.hashCode()`. Hai events khác nhau có thể cùng GroupKey; hai GroupKeys khác nhau có thể cùng hash; hai attempts của cùng event có thể xảy ra trên hai workers khác nhau.

### 13.2. Java hashCode không phải giao thức partition bền vững

Một ví dụ minh họa chia nhóm vào P partitions:

~~~java
int partition =
    Math.floorMod(groupKey.hashCode(), partitionCount);
~~~

Công thức có thể dùng để **thảo luận về hash partition trong một chương trình**, nhưng để dùng làm giao thức lâu dài qua nhiều nodes cần thêm:

- Canonical field encoding: thứ tự, kiểu, charset, Unicode, null và delimiter/length prefix.
- Hash/partitioner algorithm và version được quy định thống nhất.
- Quy tắc khi `partitionCount` hoặc key schema thay đổi.
- State migration/checkpoint khi một key đổi owner.
- Cơ chế bảo vệ khi hash collision: lưu **đầy đủ key**, không chỉ hash 32-bit.

Một mô hình:

\[
owner(k)=\operatorname{floorMod}
\big(\operatorname{stableHash}(\operatorname{encodeVersioned}(k)),P\big).
\]

**Đừng mặc định record auto-generated hashCode là stable partition key trên disk/cluster xuyên runtime hoặc phiên bản schema.** Hợp đồng hash trong Java Collections không phải hợp đồng network serialization.

### 13.3. Hash collision khác sai equality

Hai keys có thể cùng hash nhưng vẫn phải thuộc hai groups nếu `!k1.equals(k2)`. Một state store hoặc DB chỉ lưu hash như khóa chính mà không lưu đủ GroupKey có nguy cơ **trộn account/tenant** khi collision.

Ngược lại, nếu classifier thiếu tenant hoặc chuẩn hóa sai, hai nhóm bị gộp ngay tại bước **GroupKey.equals**. Một hash algorithm chất lượng cao cũng không sửa được một mô hình equality sai.

### 13.4. Phân vùng theo toàn GroupKey hay account?

Có ít nhất hai chiến lược:

- **Hash theo toàn GroupKey:** những phút khác nhau của một account có thể nằm trên nhiều workers; phù hợp nếu các window độc lập, nhưng cần lưu ý session/cross-window operations.
- **Hash theo tenant+account:** mọi phút của account cùng owner; thuận lợi cho state theo timeline/session, nhưng một account quá nóng có thể trở thành bottleneck.

Với phép group-by append-only, một partitioner đúng phải bảo đảm **các contributions của cùng logical GroupKey cuối cùng được hợp nhất**. Nếu tạm chia hot key thành subkeys để tính partial, phải **merge lại theo original GroupKey** trước khi công bố final.

**GroupKey là hợp đồng nghiệp vụ; partitioner là quyết định thực thi.** Không tự thêm shard number vào kết quả business group chỉ để load balancing.

### 13.5. State migration và CDC đổi group

Một payment P1 ở revision 1 thuộc T1/A01, phút 10:00, amount 100000. Revision 2 chuyển sang T1/A02, cùng phút, amount 80000:

~~~text
P1 rev1: GroupKey(T1,A01,10:00) -> +1 / +100000
P1 rev2: GroupKey(T1,A02,10:00) -> desired new state

Correction:
    A01/10:00 -> count -= 1, sum -= 100000
    A02/10:00 -> count += 1, sum += 80000
~~~

Phải lưu business key/revision/before image để biết group cũ. Nếu hai keys thuộc hai owners, hai cập nhật cần transaction/changelog/output revision phù hợp; `ConcurrentHashMap.merge` riêng trên mỗi worker không tạo transaction cross-key.

Khi worker crash và key đổi owner, cần restore keyed state, dedup ledger, source offsets, window timers và ownership epoch nhất quán. `equals/hashCode` đúng trong JVM không tự bảo đảm checkpoint bền vững hoặc exactly-once effect ở sink.

### 13.6. Event time và state cardinality

Một event xảy ra lúc 10:00:58 nhưng được giao lại lúc 10:06 vẫn thuộc minuteStartUtc=10:00. Dùng `Instant.now()` trong GroupKey khiến replay đổi nhóm.

Với streaming nhiều triệu GroupKeys/window mở, state có thể vượt heap dù key bất biến và hash đúng. Cần watermark/late policy, TTL, spill/state store, bounded queues và backpressure. Không dùng hash kém cố gộp nhóm để giảm state vì sẽ làm sai dữ liệu.

## 14. Nhận diện các lỗi thường gặp

### 14.1. Bảng nguyên nhân, hậu quả và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Override `equals` nhưng thiếu `hashCode` | Equal keys không có equal hash | Cùng fields ở cả hai methods |
| Dùng `==` so `String` | Tách keys có nội dung bằng nhau | `String.equals` |
| Lưu duy nhất `hashCode` làm group ID | Hash collisions trộn groups | Lưu đầy đủ key |
| Key object mutable | `get/remove` thất thường sau sửa field | Record/final immutable class |
| Record chứa mutable List/array | Giá trị equality đổi gián tiếp | Defensive copy/immutable nested data |
| Thiếu tenantId | Trộn account ID giữa tenants | Composite key có namespace |
| Thiếu minuteStartUtc | Trộn 10:00 và 10:01 | Event-time grain chính xác |
| Thêm eventId vào GroupKey | Tách mỗi payment thành một group | Dedup riêng theo event ID |
| Thêm amount vào key | Chia nhóm theo giá trị cần sum | Amount đặt trong accumulator |
| Không canonicalize | `" a01 "` và `"A01"` tách nhóm | Normalize theo business contract |
| Normalize vượt contract | Hai account thật khác nhau bị gộp | Chốt case/Unicode policy |
| Dùng default Locale/timezone | Keys khác giữa machines | `Locale.ROOT`, `Instant`/business zone |
| `groupingBy` trả null key | NPE ở Java 17 | Validate/quarantine/sentinel có kiểu |
| `BigDecimal` trong key sai scale | Tách 1.0 và 1.00 ngoài ý muốn | Numeric canonicalization theo contract |
| `TreeMap` comparator bỏ field | Map coi hai keys khác nhau là một | Comparator consistent with equals |
| Parallel Stream trên mutable keys | Race, grouping sai | Immutable keys và safe collector |
| Aggregate FAILED | KPI CAPTURED bị thừa | Filter trước grouping |
| Không dedup giao lại | Same event cộng hai lần | Ledger/idempotent sink |
| Key rule v1/v2 không nhất quán | Replay/state merge sai | Pin normalization/schema version |
| Chỉ so grand total | Không bắt được gộp nhầm tenant | Reconcile theo từng GroupKey |
| Không giới hạn K | OOM khi cardinality cao | External sort/state store/TTL/spill |

### 14.2. Ba lớp lỗi tách biệt

- **Sai data contract:** group grain hoặc quy tắc chuẩn hóa không phù hợp business reality.
- **Sai Java equality:** triển khai `equals/hashCode` vi phạm hợp đồng, mutate key hoặc dùng reference equality.
- **Sai pipeline:** filter, dedup, join, windows, sink revision hoặc checkpoint làm đóng góp tăng/giảm sai.

Một chương trình có `record GroupKey` chuẩn tuyệt đối vẫn **sai nghiệp vụ** nếu selector bỏ tenant, nguồn bị dedup nhầm hoặc event time bị đổi thành processing time. Đừng giới hạn điều tra ở `HashMap`.

### 14.3. Vì sao unit test đơn giản dễ bỏ sót?

- Chỉ một tenant không thể phát hiện thiếu tenant.
- Chỉ một phút không thể phát hiện thiếu minuteStartUtc.
- Chỉ dùng String literals có thể che lỗi dùng `==` vì interning.
- Không có replay không thể phát hiện thiếu dedup.
- Không có distinct account IDs với cùng hash không thể phát hiện việc dùng hash làm ID.
- Test chỉ có ASCII uppercase không kiểm tra normalization/Locale/Unicode.
- Chỉ kiểm grand total không thấy chuyển nhầm giữa nhóm.
- Chỉ chạy tuần tự không phơi bày mutation/unsafe concurrent collectors.

Cần chủ động tạo test về **phạm vi khóa**, **bản ghi sai** và **retry** thay vì chỉ sử dụng happy-path.

## 15. Kiểm chứng equals/hashCode và đối soát kết quả

### 15.1. Các bất biến cần kiểm

**Bất biến 1 — Reflexive:** `k.equals(k) == true`.

**Bất biến 2 — Symmetric:** `a.equals(b) == b.equals(a)`.

**Bất biến 3 — Transitive:** nếu `a.equals(b)` và `b.equals(c)`, phải có `a.equals(c)`.

**Bất biến 4 — Non-null:** `k.equals(null) == false`.

**Bất biến 5 — Equal hash:** `a.equals(b)` thì `a.hashCode() == b.hashCode()`.

**Bất biến 6 — Hash ổn định:** nếu các equality components không đổi, hash trong cùng lần thực thi phải ổn định.

**Bất biến 7 — Canonicalization:** `new GroupKey("t1"," a01 ",m)` bằng `new GroupKey("T1","A01",m)` theo policy ví dụ.

**Bất biến 8 — Tenant isolation:** T1/A01 và T2/A01 không bằng nhau.

**Bất biến 9 — Minute isolation:** T1/A01 ở 10:00 và 10:01 không bằng nhau.

**Bất biến 10 — Dedup khác grouping:** E01 giao lại không làm tăng count; E02 khác ID nhưng cùng nhóm phải được cộng.

**Bất biến 11 — Nguồn:** 10 deliveries = 1 FAILED + 1 duplicate + 8 accepted CAPTURED.

**Bất biến 12 — Tổng:** 6 groups, grand count=8, total=375000 VND.

**Bất biến 13 — Order-independence:** hoán vị accepted events không đổi map với phép cộng số nguyên không tràn.

**Bất biến 14 — Parallel equality:** vòng lặp, stream tuần tự và groupingByConcurrent phải cho cùng map dưới contract của ví dụ.

**Bất biến 15 — Key version:** những workers cùng source cut dùng cùng key normalization/encoding version.

### 15.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi bắt được |
| --- | --- | --- |
| `" a01 "` và `"A01"` ở T1, cùng phút | Một group | Thiếu canonicalization |
| T1/A01 và T2/A01 | Hai groups | Thiếu tenant |
| T1/A01 10:00 và 10:01 | Hai groups | Thiếu time |
| E01 giao lại y nguyên | Một contribution | Thiếu dedup |
| E01 trùng ID khác amount | Conflict theo contract | Mất/nhân contribution |
| Hai eventId thật cùng nhóm | Count=2 | Nhầm group với dedup |
| FAILED 40000 | Không vào KPI | Filter sai |
| Account null hoặc whitespace | Reject/quarantine | Null/blank key |
| Currency khác VND | Reject/route có kiểm soát | Cộng sai đơn vị |
| `new String("A01")` | Equal theo nội dung | So `==` |
| `"FB"` và `"Ea"` | Hash collision không merge | Hash làm identity |
| Mutable key sau `put` | Bị cấm | Lookup mất |
| Record có mutable array | Cần immutable wrapper | Equality sai kỳ vọng |
| BigDecimal 1.0/1.00 | Theo canonical policy | Scale semantics |
| Unicode forms khác | Theo normalization policy | Key drift |
| Event time tại ranh giới phút | Group phút đúng | Off-by-one |
| Parallel stream | Bằng oracle | Shared mutation/combiner |
| TreeMap comparator thiếu tenant | Phải fail contract test | Comparator inconsistency |
| Group cardinality K rất lớn | Bound/spill/state store | Heap OOM |
| CDC đổi account | Retract old/apply new | Half-correction |
| Worker partition đổi owner | Identity không đổi | State restore sai |
| Rule v1 khác v2 | Version/rollback rõ | Merge state sai |

### 15.3. Property-based và metamorphic tests

Ngoài bảng expected, nên sinh các biến thể dữ liệu rồi kiểm tra:

1. Nhiều biểu diễn `"A01"` với khoảng trắng và hoa/thường phù hợp rule đều cho cùng key/hash.
2. Đổi một component thật sự thuộc grain (tenant/account/minute) làm key khác.
3. Sinh khác biệt String identity (`new String(...)`) nhưng cùng content để kiểm tra `equals`.
4. Sinh ba đối tượng bằng nhau và kiểm reflexive/symmetric/transitive/hash.
5. Hoán vị input source, sau filter/dedup/group phải cho cùng map.
6. Nhân bản delivery 0–3 lần với cùng eventId/payload, summary không đổi.
7. Chia accepted events thành P partitions, local combine rồi merge theo đầy đủ GroupKey, map khớp oracle.
8. Sinh nhiều keys/collisions để đo GC/CPU và kiểm tra kết quả đúng.
9. Bổ sung null, blank, BigDecimal scale, Unicode và thời gian sát phút.
10. Dùng dataset có hot key và test với `parallelStream`, đo correctness trước throughput.

**Oracle phải độc lập với implementation đang được thử.** Nếu “expected” cũng dùng một hàm classifier sai y hệt code production, property tests có thể pass nhưng business groups vẫn sai.

### 15.4. Bảng đối soát chuẩn của ví dụ

~~~text
SOURCE:
  deliveries=10
  filtered FAILED=1
  duplicate E01=1
  accepted CAPTURED=8

GROUPS:
  T1/A01/10:00 -> count=2, sum=150000
  T1/A01/10:01 -> count=1, sum=30000
  T1/A02/10:00 -> count=2, sum=75000
  T1/A02/10:01 -> count=1, sum=20000
  T2/A01/10:00 -> count=1, sum=90000
  T2/A01/10:01 -> count=1, sum=10000

GROUP COUNT=6
GRAND COUNT=8
GRAND TOTAL=375000 VND
~~~

Nếu kết quả T1/A01 thừa 10000 và T2/A01 thiếu 10000 thì grand total vẫn có thể bằng 375000. Để phát hiện, so **từng group count/sum**, source IDs, rule/schema version và output revision.

### 15.5. Đối chiếu Java với SQL

~~~sql
SELECT
    tenant_id,
    account_id_canonical,
    minute_start_utc,
    COUNT(*) AS transaction_count,
    SUM(amount_vnd) AS total_vnd
FROM canonical_captured_events
GROUP BY
    tenant_id,
    account_id_canonical,
    minute_start_utc;
~~~

SQL `GROUP BY` còn chịu ảnh hưởng **collation, null grouping, timezone conversion và kiểu dữ liệu**; chúng có thể khác Java `GroupKey.equals`. Muốn đối soát hai hệ, phải dùng cùng canonicalization/time/rounding policy và cùng source cut. Không so kết quả SQL trên account thô với Java trên account đã normalize rồi kết luận Java sai.


## 16. Checklist thiết kế khóa nhóm trước khi triển khai

### 16.1. Checklist dữ liệu, Java và vận hành

1. **Grain rõ chưa?** Group đại diện tenant/account/phút hay dimension nào khác?
2. **Namespace đủ chưa?** Account ID có trùng giữa tenants, sources hoặc regions không?
3. **Chuẩn hóa có hợp đồng?** Strip, case-fold, Unicode, currency và timezone có rule version không?
4. **Key bất biến?** Record components đều immutable hoặc được defensive-copy đúng chưa?
5. **Hợp đồng equality?** `equals`/`hashCode` dùng cùng fields, reflexive/symmetric/transitive/consistent?
6. **Fields thừa?** EventId, amount, attemptId, source file, worker ID có vô tình nằm trong GroupKey?
7. **Collision xử lý đúng?** Lưu/so đầy đủ key, không dùng một hash integer như business identity?
8. **Null policy?** Classifier của `groupingBy` có thể trả null không? Missing được reject hay route đâu?
9. **Số học chính xác?** VND long với `Math.addExact`, currency/version, overflow và scale đã được kiểm?
10. **Event time đúng?** Tạo phút từ `occurredAt`/`Instant`, không dùng processing time hoặc default zone?
11. **Dedup riêng?** Business event identity/revision có được xử lý trước aggregation không?
12. **Combiner đúng?** `Map.merge`, `groupingBy` và parallel collector dùng cùng một phép toán?
13. **Không mutate key?** Mọi thread và callback có được ngăn thay đổi fields làm hash không?
14. **Comparator đúng?** Khi dùng `TreeMap`, ordering có nhất quán với equality và đầy đủ grain không?
15. **State cardinality?** Dự báo K keys, dedup IDs, window retention, heap/GC/spill?
16. **Key encoding phân tán?** Partition hash, serialization, schema và migration có version không?
17. **Replay/CDC?** Duplicate deliveries không cộng trùng, correction rút group cũ/cộng group mới?
18. **Dữ liệu lỗi đủ đa dạng?** Có tenant trùng ID, null, whitespace, collision, Unicode, mutable objects?
19. **Đối soát theo key?** So count/sum từng tenant/account/window, không chỉ grand total?
20. **Công bố có phiên bản?** Source cut, rule version và output revision đã ghi để tái lập/rollback chưa?

### 16.2. Quy trình kiểm tra theo bước

~~~mermaid
flowchart TD
    A["Chốt grain/source contract"] --> B["Liệt kê đúng các key fields"]
    B --> C["Chuẩn hóa và null policy"]
    C --> D["Immutable record/final class"]
    D --> E["Test equals/hashCode"]
    E --> F["Filter + dedup event/business ID"]
    F --> G["Map.merge / groupingBy + correct combiner"]
    G --> H["Reconcile từng GroupKey"]
    H --> I{"Đúng với oracle?"}
    I -->|Không| B
    I -->|Có| J["Benchmark K/heap/parallelism"]
    J --> K["Pin versions + output/checkpoint contract"]
~~~

Khi thay đổi canonicalization hoặc các trường của GroupKey sau khi đã có state/outputs, đừng chỉ triển khai code mới rồi dùng checkpoint cũ. Cần **version hóa key schema, migrate hoặc recompute state, đối soát trước/sau và publish report revision mới**, với cách rollback khi không đạt.

## 17. Bài tập vận dụng và đáp án

**Bài 1 — Số nhóm.** Tập mẫu có 10 deliveries, một FAILED và một delivery E01 lặp. Có bao nhiêu CAPTURED phân biệt, bao nhiêu groups?

**Đáp án:** **8 CAPTURED** phân biệt và **6 groups**.

**Bài 2 — Tổng tiền.** Tổng tiền CAPTURED hợp lệ sau dedup là bao nhiêu?

**Đáp án:** **375000 VND**: T1 là 275000 VND và T2 là 100000 VND.

**Bài 3 — Cùng canonical key.** `("T1"," a01 ",10:00)` và `("t1","A01",10:00)` có bằng nhau theo hợp đồng ví dụ không?

**Đáp án:** Có. Sau `strip()+uppercase(Locale.ROOT)` chúng có cùng components; record `equals` true và `hashCode` bắt buộc giống nhau.

**Bài 4 — Khác tenant.** T1/A01/10:00 và T2/A01/10:00 có được gộp không?

**Đáp án:** Không. Tenant là một component bắt buộc của GroupKey.

**Bài 5 — Khác phút.** Cùng T1/A01 nhưng một event lúc 10:00:59 và một event lúc 10:01:00. Có cùng group không?

**Đáp án:** Không. `minuteStartUtc` lần lượt là 10:00 và 10:01.

**Bài 6 — Dedup khác grouping.** E01 và E02 có hai event IDs nhưng cùng GroupKey. Có được coi là một payment không?

**Đáp án:** Không. Chúng đóng góp **count=2**, tổng **150000 VND** cho T1/A01/10:00; chỉ E01 *replay* mới bị dedup.

**Bài 7 — Collision.** `k1.hashCode() == k2.hashCode()` có suy ra `k1.equals(k2)` không?

**Đáp án:** Không. Khác keys có thể trùng hash; map phải dùng đầy đủ equality.

**Bài 8 — Thiếu hashCode.** Class override `equals` theo account nhưng không override `hashCode`. Có đúng hợp đồng key không?

**Đáp án:** Không. Equal objects có thể có hash khác nhau, gây lookup/grouping sai.

**Bài 9 — Mutable key.** Sau `map.put(key,value)`, đổi `key.accountId`. Có thể tin `map.get(key)` luôn trả về value cũ không?

**Đáp án:** Không. Hash/equality bị thay đổi, map không tự reindex.

**Bài 10 — Array trong record.** `record Key(byte[] bytes)` có tự deep-copy và so nội dung byte array không?

**Đáp án:** Không. Array mutable và mặc định equality theo reference; cần wrapper/defensive copy/content equality khi cần.

**Bài 11 — Chuẩn hóa.** Có thể luôn uppercase mọi account IDs mà không kiểm hợp đồng không?

**Đáp án:** Không. Một hệ phân biệt hoa/thường sẽ bị gộp nhầm định danh.

**Bài 12 — Null classifier.** Trên Java 17, `groupingBy` classifier trả `null` có an toàn để gom missing values không?

**Đáp án:** Không. Collector không chấp nhận key null từ classifier; cần validate, quarantine hoặc sentinel đúng contract.

**Bài 13 — BigDecimal.** `new BigDecimal("1.0")` và `new BigDecimal("1.00")` có `equals` true không?

**Đáp án:** Không; `equals` phân biệt scale, dù `compareTo` có thể trả 0.

**Bài 14 — TreeMap.** Comparator bỏ tenant/minute nhưng record equals dùng đủ ba fields. Nguy cơ gì?

**Đáp án:** TreeMap có thể coi hai keys nghiệp vụ khác nhau là một vì comparator trả 0; comparator cần phù hợp grain.

**Bài 15 — Parallelism.** `groupingByConcurrent` có tự phân tán qua nhiều máy hoặc luôn nhanh hơn không?

**Đáp án:** Không. Nó chạy trong JVM, còn tốc độ phụ thuộc skew, contention, downstream collectors và kích thước nguồn.

**Bài 16 — Hot key.** 80% events thuộc một account. Hash theo account có bảo đảm cân bằng 100 workers không?

**Đáp án:** Không. Một owner có thể bị quá tải; cân nhắc local combine/hai tầng merge với dedup và final GroupKey đúng.

**Bài 17 — CDC.** P1 từ A01/100000 chuyển thành A02/80000 ở revision mới. Có thể chỉ cộng 80000 vào A02 không?

**Đáp án:** Không nếu revision thay thế dữ liệu cũ. Cần rút contribution từ A01, thêm vào A02 và xử lý ordering/replay.

**Bài 18 — Sai nhóm nhưng đúng tổng.** T1/A01 thừa 10000 còn T1/A02 thiếu 10000, grand total vẫn 375000. Có đạt không?

**Đáp án:** Không. Phải so count/sum theo từng GroupKey.

**Bài 19 — String interning.** Vì sao test với literals có thể làm `==` “có vẻ đúng”?

**Đáp án:** Một số String literals được intern cùng object. Hãy thử `new String(...)`/dữ liệu từ input và dùng `equals`.

**Bài 20 — Đổi key schema.** Sau khi thay Unicode normalization, có thể coi checkpoint state v1 và v2 tương đương ngay không?

**Đáp án:** Không. Cần đánh giá/migrate/recompute state theo version, đối soát và công bố kết quả mới.

## 18. Tổng kết: khóa nhóm đúng là điều kiện của kết quả đúng

Bốn lớp cần được bảo vệ:

1. **Nghĩa nghiệp vụ:** GroupKey chứa đúng namespace, thực thể, cửa sổ thời gian và các dimensions thuộc grain.
2. **Java Collections:** `equals/hashCode` nhất quán, key bất biến và canonicalization đúng; hash collision không tự làm hai keys bằng nhau.
3. **Thuật toán:** filter/dedup theo sự kiện riêng, sau đó `Map.merge` hoặc `groupingBy` với accumulator chính xác, không thay key trong lúc map đang dùng.
4. **Vận hành:** batch/streaming/distributed cần version hóa key/partitioner, source cut, state, checkpoint, correction, backpressure và reconciliation.

**Kết luận:** `equals` và `hashCode` không chỉ là hai methods “để HashMap chạy”. Chúng tham gia định nghĩa **khi nào hai bản ghi được xem là cùng một nhóm**. Thiếu tenant, quên phút, normalize sai, đưa eventId vào GroupKey hoặc mutate key sau `put` có thể khiến báo cáo sai **mà không hề ném exception**. Quy trình an toàn là **chốt grain → chuẩn hóa theo contract → tạo immutable GroupKey → kiểm tra equals/hashCode → group → đối soát từng GroupKey** trước khi tối ưu song song hoặc phân tán.
