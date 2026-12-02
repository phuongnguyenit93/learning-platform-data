# Nhóm dữ liệu theo một khóa hoặc khóa ghép

> **Chương:** Nhóm và tổng hợp  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **group-by** như phép chia các bản ghi thành các nhóm dựa trên **giá trị khóa**, phân biệt **khóa đơn** và **khóa ghép**.
2. Chọn khóa từ **hợp đồng dữ liệu** và **đơn vị quan sát (grain)** để tránh gộp nhầm những bản ghi không cùng phạm vi nghiệp vụ.
3. Phân biệt **tạo nhóm dữ liệu** với **tổng hợp theo nhóm**; biết khi nào nên giữ danh sách phần tử và khi nào chỉ cần một accumulator.
4. Dùng Java 17, `Map`, `record`, `Collectors.groupingBy` và `Collectors.toMap` để nhóm, đếm và tính tổng theo một hoặc nhiều trường.
5. Thiết kế khóa ghép đúng về **kiểu dữ liệu, tính bất biến, `equals`/`hashCode`, null, timezone, đơn vị tiền và phiên bản sự kiện**.
6. Hiểu tác động của số khóa phân biệt, join, dữ liệu đến muộn, cập nhật, phân vùng, checkpoint và backpressure tới **trạng thái nhóm** khi xử lý batch, micro-batch và streaming.
7. Kiểm chứng **không mất/nhân bản bản ghi**, tổng trước và sau nhóm, cardinality, thứ tự kết quả và replay idempotent.

## 2. Tình huống xuyên suốt: tổng tiền thanh toán theo tài khoản và phút

Giả sử hệ thống phát các khoản thu đã xác nhận. Mỗi sự kiện hợp lệ có `eventId` duy nhất, `accountId`, `occurredAt` theo UTC và `amountVnd` là số tiền thu bằng VND. Một tập nhỏ gồm năm bản ghi:

| eventId | accountId | occurredAt (UTC) | amountVnd |
| --- | --- | --- | ---: |
| EVT-01 | A | 2026-11-29T10:00:05Z | 100000 |
| EVT-02 | A | 2026-11-29T10:00:40Z | 50000 |
| EVT-03 | B | 2026-11-29T10:00:55Z | 70000 |
| EVT-04 | A | 2026-11-29T10:01:02Z | 30000 |
| EVT-05 | B | 2026-11-29T10:01:11Z | 40000 |

Tổng của cả tập là:

\[
100000+50000+70000+30000+40000 = 290000\ \text{VND}.
\]

Có ít nhất ba câu hỏi báo cáo khác nhau:

- **Theo tài khoản:** tài khoản A thu bao nhiêu và B thu bao nhiêu trong phạm vi tập?
- **Theo phút:** tổng số tiền thu từ mọi tài khoản trong mỗi phút là bao nhiêu?
- **Theo tài khoản và phút:** mỗi tài khoản thu bao nhiêu trong **từng phút**?

Mỗi câu hỏi yêu cầu một **khóa nhóm khác nhau**, dù đầu vào và phép cộng không thay đổi.

### 2.1. Nhóm theo một khóa

Nếu khóa nhóm chỉ là `accountId`, ta có:

| accountId | Sự kiện thuộc nhóm | Tổng tiền (VND) | Số sự kiện |
| --- | --- | ---: | ---: |
| A | EVT-01, EVT-02, EVT-04 | 180000 | 3 |
| B | EVT-03, EVT-05 | 110000 | 2 |
| **Tổng** | 5 sự kiện | **290000** | **5** |

Ý nghĩa: các bản ghi cùng **mã tài khoản** thuộc cùng một nhóm, bất kể phát sinh ở phút nào trong phạm vi tập đã chọn.

### 2.2. Nhóm theo thời điểm quy về phút

Nếu khóa chỉ là `minuteStartUtc`, ta có:

| minuteStartUtc | Tổng tiền (VND) | Số sự kiện |
| --- | ---: | ---: |
| 2026-11-29T10:00:00Z | 220000 | 3 |
| 2026-11-29T10:01:00Z | 70000 | 2 |

Ý nghĩa: tất cả tài khoản được gộp chung nếu sự kiện thuộc cùng phút. Nếu báo cáo cần tách tài khoản, **khóa một trường phút là chưa đủ**.

### 2.3. Nhóm theo khóa ghép

Với khóa `(accountId, minuteStartUtc)`, ta thu được:

| accountId | minuteStartUtc | Tổng tiền (VND) | Số sự kiện |
| --- | --- | ---: | ---: |
| A | 2026-11-29T10:00:00Z | 150000 | 2 |
| A | 2026-11-29T10:01:00Z | 30000 | 1 |
| B | 2026-11-29T10:00:00Z | 70000 | 1 |
| B | 2026-11-29T10:01:00Z | 40000 | 1 |

Đây là bảng đúng cho yêu cầu **“tổng tiền thu theo tài khoản và phút xảy ra giao dịch”**. Việc nhóm theo `accountId` một mình sẽ trộn hai phút; việc nhóm theo phút một mình sẽ trộn hai tài khoản.

**Điểm cốt lõi:** một khóa ghép không chỉ là “nhiều trường cho tiện”; nó định nghĩa **grain của kết quả**. Mỗi dòng đầu ra ứng với **một cặp giá trị khóa cụ thể**.

## 3. Group-by thực hiện điều gì?

### 3.1. Từ tập bản ghi sang các lớp tương đương

Cho tập bản ghi \(R\) và hàm lấy khóa \(k(r)\). Hai bản ghi \(r_1\) và \(r_2\) được xếp cùng nhóm khi:

\[
r_1 \sim r_2 \iff k(r_1)=k(r_2).
\]

Nếu khóa là tài khoản, `EVT-01` và `EVT-04` cùng nhóm vì đều thuộc A. Nếu khóa là `(tài khoản, phút)`, chúng **không cùng nhóm** vì phút khác nhau.

Về tư duy, group-by tạo ánh xạ:

~~~text
khóa K1 -> các phần tử thuộc K1
khóa K2 -> các phần tử thuộc K2
...
khóa Kn -> các phần tử thuộc Kn
~~~

Nhưng một pipeline **không nhất thiết phải lưu toàn bộ phần tử** trong mỗi nhóm. Nếu mục tiêu chỉ là tính tổng, có thể lưu:

~~~text
khóa K1 -> (count, sum)
khóa K2 -> (count, sum)
...
khóa Kn -> (count, sum)
~~~

Sự khác biệt này quyết định mức dùng bộ nhớ.

### 3.2. Group-by khác sort, filter và partition

| Phép xử lý | Mục đích | Kết quả |
| --- | --- | --- |
| **Filter** | Giữ các bản ghi thỏa điều kiện | Một tập con bản ghi |
| **Group-by** | Phân loại các bản ghi theo giá trị khóa | Các nhóm logic |
| **Aggregation** | Rút gọn mỗi nhóm thành count/sum/min/max/... | Một hoặc vài giá trị mỗi nhóm |
| **Sort** | Đặt bản ghi/nhóm theo thứ tự xác định | Danh sách có thứ tự |
| **Partitioning** | Gán dữ liệu cho worker/phân vùng để thực thi | Phân bố vật lý |
| **Windowing** | Giới hạn tập sự kiện theo thời gian | Nhóm có phạm vi thời gian rõ ràng |
| **Join** | Kết hợp hai tập theo quan hệ khóa | Bản ghi có thể được nhân bản |

`GROUP BY accountId` **không bảo đảm thứ tự A rồi B**. Khi cần kết quả có thứ tự, phải `sort` hoặc `ORDER BY` riêng. `HashMap` và `Collectors.groupingBy` mặc định cũng **không cam kết thứ tự duyệt nhóm**.

Trong hệ phân tán, **partition by accountId** chỉ giúp các bản ghi cùng tài khoản đến cùng vùng xử lý theo chính sách; nó **không tự cộng tiền**. Cần một phép aggregation phía sau.

### 3.3. Grain và khóa định danh đầu vào

Giả sử một bảng đơn hàng có một dòng cho mỗi đơn, nhưng sau join với bảng item có thể xuất hai dòng cho một đơn. Nếu nhóm theo khách hàng và cộng **tổng tiền đơn** từ mỗi dòng đã join, tổng có thể bị **nhân đôi**.

Trước khi group-by, phải xác định **grain dữ liệu đầu vào**:

- Một dòng là **một sự kiện thanh toán**, một **khoản thu**, một **dòng sản phẩm**, hay một **trạng thái cập nhật**?
- Có thể có nhiều dòng cùng `eventId` do phát lại không?
- Một `paymentId` có nhiều `revision` hợp lệ không?
- Có phép join một-nhiều hoặc explode mảng nào làm tăng số hàng không?

Không nên dùng group-by như một cách “sửa nhanh” dữ liệu trùng. Nếu bản ghi bị nhân hai trước khi vào nhóm, tổng sẽ bị cộng hai trừ khi có bước xử lý danh tính/phiên bản hợp lệ.

## 4. Thiết kế khóa nhóm đúng hợp đồng

### 4.1. Khóa một trường

Khóa đơn có thể là `accountId`, `productId`, `countryCode` hoặc một mốc thời gian đã chuẩn hóa. Nó phù hợp khi mọi bản ghi cùng giá trị khóa **thực sự thuộc chung một nhóm nghiệp vụ**.

Ví dụ:

~~~text
groupKey = accountId
result[A] = sum(amountVnd of all valid events with accountId=A)
~~~

Nếu báo cáo cần “tổng trong tháng 11”, phạm vi dữ liệu nguồn phải **được giới hạn theo tháng đúng hợp đồng**. Chỉ nhóm theo accountId mà đọc nhiều tháng thì kết quả là tổng **xuyên các tháng**, không phải riêng tháng 11.

### 4.2. Khóa ghép nhiều trường

Một khóa ghép thường dùng:

~~~text
(accountId, minuteStartUtc)
(region, category)
(storeId, salesDate)
(tenantId, productId, currency)
(customerId, windowStart, windowEnd)
~~~

Các thành phần của khóa phải có **thứ tự và ngữ nghĩa rõ ràng**. Chẳng hạn `(accountId=A, minute=10:00)` và `(accountId=B, minute=10:00)` là hai khóa khác nhau.

Trong Java, biểu diễn bằng một `record` có kiểu:

~~~java
record GroupKey(String accountId, Instant minuteStartUtc) {}
~~~

`record` sinh `equals` và `hashCode` theo các thành phần được khai báo, phù hợp làm khóa `HashMap` nếu **mọi thành phần đều có ngữ nghĩa so sánh nhất quán và không bị thay đổi**.

### 4.3. Tránh ghép chuỗi khóa thủ công

Cách dễ gây lỗi:

~~~java
String key = accountId + "|" + minuteStartUtc;
~~~

Nó không đảm bảo an toàn nếu giá trị đầu vào có chứa dấu phân tách, thành phần bị thiếu, cách định dạng thời gian không nhất quán hoặc phải parse ngược. Ví dụ, ghép `("A|B", "C")` và `("A", "B|C")` theo dấu `|` có thể dẫn tới chuỗi giống nhau.

Nên dùng **kiểu khóa ghép** như `record`, tuple có schema hoặc cấu trúc khóa được định nghĩa. Trong SQL, nhóm trực tiếp theo các cột riêng:

~~~sql
GROUP BY account_id, minute_start_utc
~~~

Nếu bắt buộc xây khóa chuỗi để tương tác ngoài hệ thống, cần **encoding không mơ hồ, escape, version** và kiểm chứng tính duy nhất. Đừng giả định nối chuỗi là một hợp đồng khóa bền vững.

### 4.4. Chuẩn hóa trước khi nhóm

Những giá trị biểu diễn khác nhau có thể thuộc **cùng một nhóm nghiệp vụ**:

| Dữ liệu nhận | Vấn đề | Quy tắc cần xác nhận |
| --- | --- | --- |
| `"A"` và `" A "` | Dấu cách dư | Có cho phép `trim` không? |
| `"vn"` và `"VN"` | Khác chữ hoa/thường | `countryCode` có không phân biệt hoa/thường không? |
| `"2026-11-29T17:00:05+07:00"` và `"2026-11-29T10:00:05Z"` | Cùng thời điểm, khác offset | Parse thành `Instant` trước khi nhóm theo UTC |
| `"001"` và `"1"` | Mã có số 0 đầu | Là ID dạng chuỗi hay số lượng? |
| `"100000"` và `100000` | Khác kiểu dữ liệu | Convert có kiểm tra miền/đơn vị |
| `"USD"` và `"VND"` | Khác tiền tệ | Không cộng chung nếu chưa có chính sách quy đổi |

Không tự chuẩn hóa mọi ID bằng cách trim, lowercase hay ép sang số: `"001"` và `"1"` **có thể là hai ID khác nhau**. Hợp đồng dữ liệu phải quyết định chính xác phép chuẩn hóa nào hợp lệ.

### 4.5. Null, missing và giá trị không hợp lệ

Nếu `accountId` thiếu hoặc null:

- **Quarantine/reject** là lựa chọn thường hợp lý khi ID bắt buộc.
- Một nhóm `UNKNOWN` chỉ hợp lệ nếu nghiệp vụ cho phép và **không làm mất khả năng phân biệt** các loại thiếu dữ liệu.
- Nếu `accountId` null có nghĩa “không xác định”, không nên tự biến nó thành một tài khoản thật như `"0"`.

Trong `Collectors.groupingBy` của Java, **classifier trả null có thể dẫn đến `NullPointerException`**. Vì vậy kiểm tra các trường bắt buộc và chính sách null **trước khi nhóm**. Còn `Map` và SQL có thể có hành vi với null khác nhau; không đánh đồng chúng về ngữ nghĩa.

## 5. Java 17: nhóm theo một khóa và khóa ghép

Ví dụ sau **chạy độc lập trong Java 17**, dùng đúng năm khoản thu của mục 2. Nó minh họa:

- `record` định nghĩa bản ghi và khóa ghép có kiểu.
- `Collectors.toMap` để **tổng hợp trực tiếp trên khóa** mà không giữ toàn bộ `List<Payment>` cho từng nhóm.
- `Collectors.groupingBy` để **đếm số bản ghi theo khóa**.
- Sắp thứ tự khi hiển thị để kết quả không phụ thuộc thứ tự duyệt `HashMap`.
- `Math.addExact` để phát hiện tràn `long` khi cộng.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupingKeysExample {

    record Payment(
        String eventId,
        String accountId,
        Instant occurredAt,
        long amountVnd,
        String currency
    ) {
        Payment {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || occurredAt == null
                    || amountVnd <= 0
                    || !"VND".equals(currency)) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record GroupKey(String accountId, Instant minuteStartUtc) {}

    static GroupKey keyOf(Payment p) {
        return new GroupKey(
            p.accountId(),
            p.occurredAt().truncatedTo(ChronoUnit.MINUTES)
        );
    }

    public static void main(String[] args) {
        List<Payment> payments = List.of(
            new Payment(
                "EVT-01", "A",
                Instant.parse("2026-11-29T10:00:05Z"),
                100_000L, "VND"
            ),
            new Payment(
                "EVT-02", "A",
                Instant.parse("2026-11-29T10:00:40Z"),
                50_000L, "VND"
            ),
            new Payment(
                "EVT-03", "B",
                Instant.parse("2026-11-29T10:00:55Z"),
                70_000L, "VND"
            ),
            new Payment(
                "EVT-04", "A",
                Instant.parse("2026-11-29T10:01:02Z"),
                30_000L, "VND"
            ),
            new Payment(
                "EVT-05", "B",
                Instant.parse("2026-11-29T10:01:11Z"),
                40_000L, "VND"
            )
        );

        // Một khóa: accountId.
        Map<String, Long> totalByAccount = payments.stream()
            .collect(Collectors.toMap(
                Payment::accountId,
                Payment::amountVnd,
                Math::addExact,
                TreeMap::new
            ));

        // Khóa ghép: (accountId, minuteStartUtc).
        Map<GroupKey, Long> totalByAccountMinute = payments.stream()
            .collect(Collectors.toMap(
                GroupingKeysExample::keyOf,
                Payment::amountVnd,
                Math::addExact,
                HashMap::new
            ));

        // Đếm số event trong từng nhóm bằng groupingBy.
        Map<GroupKey, Long> countByAccountMinute = payments.stream()
            .collect(Collectors.groupingBy(
                GroupingKeysExample::keyOf,
                Collectors.counting()
            ));

        long totalInput = payments.stream()
            .mapToLong(Payment::amountVnd)
            .reduce(0L, Math::addExact);

        long totalOutput = totalByAccountMinute.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);

        System.out.println("By account: " + totalByAccount);
        System.out.println("By account and minute:");

        totalByAccountMinute.entrySet().stream()
            .sorted(
                Comparator.comparing(
                    (Map.Entry<GroupKey, Long> e) ->
                        e.getKey().accountId()
                ).thenComparing(e ->
                    e.getKey().minuteStartUtc()
                )
            )
            .forEach(e -> System.out.printf(
                "%s | %s | sum=%d | count=%d%n",
                e.getKey().accountId(),
                e.getKey().minuteStartUtc(),
                e.getValue(),
                countByAccountMinute.get(e.getKey())
            ));

        System.out.println(
            "Input total=" + totalInput
                + "; grouped total=" + totalOutput
        );
    }
}
~~~

Kết quả mong đợi:

~~~text
By account: {A=180000, B=110000}
By account and minute:
A | 2026-11-29T10:00:00Z | sum=150000 | count=2
A | 2026-11-29T10:01:00Z | sum=30000 | count=1
B | 2026-11-29T10:00:00Z | sum=70000 | count=1
B | 2026-11-29T10:01:00Z | sum=40000 | count=1
Input total=290000; grouped total=290000
~~~

### 5.1. Giải thích các quyết định thiết kế

1. **Khóa đơn:** `Payment::accountId` nhóm tất cả khoản thu của cùng tài khoản trong tập.
2. **Khóa ghép:** `keyOf` kết hợp `accountId` và phút UTC lấy từ `occurredAt`. `Instant.truncatedTo(MINUTES)` lấy điểm đầu phút theo mốc thời gian tuyệt đối, không phụ thuộc timezone mặc định của máy chạy.
3. **`record GroupKey`:** cung cấp `equals/hashCode` theo cả hai trường; hai khóa được xem là giống nhau khi **cả account và phút** giống nhau.
4. **`toMap` với merge:** khi nhiều khoản thu có cùng khóa, `Math.addExact` cộng giá trị cũ và mới; nếu tràn số `long` sẽ có lỗi thay vì cho một tổng âm hoặc sai.
5. **`groupingBy(..., counting())`:** lưu bộ đếm theo từng khóa, không phải danh sách sự kiện.
6. **Hiển thị có sort:** map đầu ra không có thứ tự ổn định mặc định; `Comparator` quyết định rõ account tăng và phút tăng.
7. **Đối soát:** tổng 290000 VND trước khi group phải bằng tổng mọi nhóm sau khi group, với điều kiện input đã hợp lệ, cùng đơn vị và không có bước lọc hay chỉnh sửa nghiệp vụ.

**Giới hạn minh họa:** danh sách `payments` nhỏ, đã chọn bản ghi hợp lệ, và không có event gửi trùng hoặc revision thay đổi. Chương trình chưa xử lý sự kiện hoàn tiền, đa tiền tệ, lỗi đọc nguồn, checkpoint và ghi đích. Nó mô phỏng một **batch hữu hạn** trong JVM; `java.util.stream.Stream` không tự cung cấp khả năng xử lý **event streaming phân tán**.

### 5.2. Khi nào dùng `groupingBy` và khi nào dùng `toMap`?

Đều có thể dùng để nhóm nhưng **giá trị lưu theo khóa** khác nhau:

~~~java
// Mỗi nhóm giữ tất cả bản ghi: bộ nhớ có thể tăng theo số record.
Map<String, List<Payment>> allByAccount = payments.stream()
    .collect(Collectors.groupingBy(Payment::accountId));

// Mỗi nhóm chỉ giữ tổng: bộ nhớ chủ yếu tăng theo số khóa.
Map<String, Long> sumByAccount = payments.stream()
    .collect(Collectors.toMap(
        Payment::accountId,
        Payment::amountVnd,
        Math::addExact
    ));

// Mỗi nhóm chỉ giữ count, sử dụng downstream collector.
Map<String, Long> countByAccount = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::accountId,
        Collectors.counting()
    ));
~~~

Đây là **đoạn mã bổ sung trong cùng phạm vi có `Payment`**, không phải chương trình Java độc lập. `groupingBy(classifier)` mặc định nhóm thành `List`, phù hợp khi phải thao tác với từng phần tử; nhưng nếu chỉ cần `count/sum/min/max`, giữ mọi record trong nhóm là không cần thiết và có thể gây đầy heap.

### 5.3. Tổng hợp nhiều chỉ tiêu trong một lượt quét

Khi muốn đồng thời tính `count`, `sum` và `min/max`, có thể dùng một accumulator có các trường tương ứng và một hàm combine đúng. Ví dụ mô tả:

~~~text
State cho GroupKey:
    count: số event hợp lệ
    sumVnd: tổng tiền đã thu
    minVnd: số tiền nhỏ nhất
    maxVnd: số tiền lớn nhất

Khi đọc một event p:
    count <- count + 1
    sumVnd <- sumVnd + p.amountVnd
    minVnd <- min(minVnd, p.amountVnd)
    maxVnd <- max(maxVnd, p.amountVnd)
~~~

Trạng thái của nhóm không cần giữ danh sách event nếu chỉ dùng bốn phép này. Tuy nhiên:

- **Trung bình (average)** không nên lấy “trung bình của các trung bình” nếu các phần dữ liệu có số lượng khác nhau. Hãy hợp nhất **sum và count** rồi tính `sum/count`.
- **Distinct count** chính xác có thể cần nhớ tập ID hoặc kho trạng thái bền vững; không thể lấy tổng distinct count cục bộ nếu khóa xuất hiện ở nhiều phân vùng.
- **Min/max** không đảo ngược dễ dàng khi có cập nhật/xóa: nếu bản ghi đang giữ min bị xóa, cần biết các ứng viên còn lại.
- Các phép cộng nên kiểm tra overflow, đơn vị tiền và sai số theo hợp đồng.

## 6. SQL: khóa đơn, khóa ghép và điều kiện lọc nhóm

### 6.1. Nhóm theo một trường

Ví dụ bảng `payment_events` đã chứa **một dòng cho mỗi khoản thu hợp lệ**, số tiền bằng VND:

~~~sql
SELECT
    account_id,
    COUNT(*) AS payment_count,
    SUM(amount_vnd) AS total_vnd
FROM payment_events
WHERE event_type = 'CAPTURED'
  AND currency = 'VND'
GROUP BY account_id
ORDER BY account_id;
~~~

Kết quả dự kiến: A có 3 sự kiện, 180000 VND; B có 2 sự kiện, 110000 VND. `WHERE` chạy trước nhóm để chọn đầu vào; `GROUP BY` gom theo account; `SUM/COUNT` tổng hợp từng nhóm; `ORDER BY` sắp kết quả để hiển thị.

### 6.2. Nhóm theo tài khoản và phút

Với hệ SQL hỗ trợ hàm `date_trunc` trên timestamp có ngữ nghĩa UTC rõ ràng, ví dụ theo cách viết PostgreSQL:

~~~sql
SELECT
    account_id,
    date_trunc('minute', occurred_at) AS minute_start_utc,
    COUNT(*) AS payment_count,
    SUM(amount_vnd) AS total_vnd
FROM payment_events
WHERE event_type = 'CAPTURED'
  AND currency = 'VND'
GROUP BY account_id, date_trunc('minute', occurred_at)
ORDER BY account_id, minute_start_utc;
~~~

**Lưu ý quan trọng về timezone:** với kiểu timestamp có timezone, cách hiển thị hoặc xử lý vùng giờ có thể phụ thuộc session/database. Hợp đồng ví dụ yêu cầu phút **UTC**; trước khi dùng truy vấn production, chuẩn hóa timezone session/biểu thức và xác minh hai timestamp có offset khác nhau nhưng cùng instant thuộc đúng nhóm. Cú pháp cụ thể sẽ khác trên các hệ SQL khác.

Không thay `occurred_at` bằng `ingested_at` hoặc `processed_at` chỉ vì cột đó dễ dùng hơn; khi dữ liệu đến muộn, kết quả nhóm theo phút sẽ thay đổi.

### 6.3. `WHERE` khác `HAVING`

`WHERE` lọc **bản ghi trước khi nhóm**. `HAVING` lọc **nhóm sau khi tính aggregate**:

~~~sql
SELECT account_id, SUM(amount_vnd) AS total_vnd
FROM payment_events
WHERE event_type = 'CAPTURED'
  AND currency = 'VND'
GROUP BY account_id
HAVING SUM(amount_vnd) >= 150000
ORDER BY account_id;
~~~

Với tập ví dụ, chỉ A được giữ lại vì tổng bằng 180000 VND. Nếu đẩy điều kiện “tổng nhóm ≥ 150000” thành `WHERE amount_vnd >= 150000`, sẽ **loại cả ba giao dịch A**, vì không có giao dịch riêng lẻ nào đạt ngưỡng. Đây là hai yêu cầu nghiệp vụ khác nhau.

### 6.4. Khóa nhóm có thể gồm hơn hai trường

Ví dụ tổng tiền theo **tenant, currency và ngày nghiệp vụ**:

~~~sql
SELECT
    tenant_id,
    currency,
    business_date,
    SUM(amount) AS total_amount
FROM valid_transactions
GROUP BY tenant_id, currency, business_date;
~~~

Nếu không group theo `currency` mà vẫn cộng các số tiền thuộc USD và VND, tổng không có ý nghĩa trừ khi đã chuyển đổi theo **tỷ giá, thời điểm áp dụng và quy tắc làm tròn** được phê duyệt. Tương tự, không được quên `tenantId` nếu cùng accountId có thể xuất hiện ở nhiều tenant.

## 7. Vấn đề đếm trùng, cập nhật và join trước khi nhóm

### 7.1. Bản gửi lại khác bản sửa trạng thái

Một event log có thể phát lại `EVT-02` do retry. Nếu ta cộng cả hai bản, nhóm `(A, 10:00)` trở thành 200000 VND thay vì 150000 VND.

Có thể có hai loại định danh:

- **`eventId`:** nhận diện một sự kiện đã gửi; cùng ID/payload thường là bản gửi lặp.
- **`paymentId + revision`:** nhận diện trạng thái hoặc phiên bản nghiệp vụ; cùng payment nhưng revision mới **không phải bản trùng cần bỏ**.

Nếu nguồn là snapshot/upsert, cần chọn phiên bản hợp lệ mới nhất cho từng khoản thanh toán trước khi tổng hợp. Nếu nguồn là **delta event**, phép cập nhật có thể cần cộng trừ theo đúng nghĩa delta. Không suy ra snapshot hay delta chỉ từ tên trường.

Ví dụ:

~~~text
PAY-01 rev1 capturedAmount = 100000
PAY-01 rev2 capturedAmount = 80000

Nếu rev2 thay thế rev1:
    đóng góp cuối cùng = 80000
    không phải 100000 + 80000.
~~~

Với streaming có upsert, khi revision mới chuyển `accountId` hoặc `eventTime` sang nhóm khác, cần **rút đóng góp khỏi nhóm cũ** và **cập nhật nhóm mới** (hoặc tái tính các nhóm liên quan). Chỉ cộng revision mới vào nhóm mới sẽ để lại tổng sai ở nhóm cũ.

### 7.2. Join có thể nhân số hàng trước khi cộng

Giả sử một khoản thu gắn với một đơn hàng có hai dòng sản phẩm. Join payment với order_items theo `orderId` có thể cho:

~~~text
PAY-01 100000 + item P1
PAY-01 100000 + item P2
~~~

Nếu sau đó group theo account và `SUM(payment.amount)`, tổng của PAY-01 bị thành **200000**.

Cách làm đúng phụ thuộc mục đích:

- Cần **tổng khoản thu**: tính tổng trên tập thanh toán ở grain khoản thu, không trên bản sao sau join một-nhiều.
- Cần **doanh thu theo sản phẩm**: phải có **quy tắc phân bổ tiền** xuống dòng sản phẩm, bao gồm chiết khấu, thuế, hoàn tiền nếu liên quan.
- Cần thuộc tính tham chiếu **nhiều-một**: bảo đảm bảng tham chiếu chỉ có một phiên bản hợp lệ cho mỗi khóa/thời điểm join.

Kiểm tra số dòng và tổng tiền **trước/sau join**. Việc `GROUP BY` tạo ra ít hàng cuối cùng không chứng minh các bản ghi đầu vào không bị nhân.

### 7.3. Lọc và phân nhóm là hai quyết định khác nhau

Có thể bỏ bản ghi `FAILED` khỏi báo cáo tiền đã thu, nhưng vẫn chuyển nó tới nhánh giám sát khác. Điều này thuộc **filter/routing** trước phép group-by. Không dùng một nhóm `FAILED` trong báo cáo thu tiền rồi cộng giá trị giao dịch thất bại vào KPI `CAPTURED`.

Thứ tự khái niệm nên là:

~~~mermaid
flowchart LR
    S["Dữ liệu nguồn"] --> V["Validate và normalize"]
    V --> D["Dedup / áp dụng revision"]
    D --> F["Filter loại sự kiện đúng KPI"]
    F --> J["Join tham chiếu nếu cần"]
    J --> K["Tạo khóa nhóm"]
    K --> A["Cộng dồn / tổng hợp"]
    A --> O["Ghi kết quả theo khóa + version"]
    V --> Q["Quarantine dữ liệu lỗi"]
~~~

Trong triển khai, có thể tối ưu thứ tự bước nếu giữ nguyên ngữ nghĩa. Chẳng hạn nếu một phép join có thể làm nhân hàng, phải bảo vệ grain trước khi tính tổng. Không nên để một phép filter loại mất trường cần cho đối soát mà chưa có chủ dữ liệu phê duyệt.

## 8. Bộ nhớ và lựa chọn thuật toán nhóm

### 8.1. Bộ nhớ tăng theo số khóa, không chỉ số bản ghi

Có hai kiểu cài đặt:

~~~text
A) Map<Key, List<Row>>
   Giữ toàn bộ hàng trong từng nhóm.
   Bộ nhớ có thể tăng theo tổng số hàng N.

B) Map<Key, AggregateState>
   Chỉ giữ count/sum/min/max/... của mỗi nhóm.
   Bộ nhớ chủ yếu tăng theo số khóa phân biệt K
   và kích thước trạng thái của từng khóa.
~~~

Với 100 triệu sự kiện nhưng chỉ 10 tài khoản, state tổng theo account có thể rất nhỏ. Tuy nhiên, nếu 100 triệu sự kiện thuộc gần 100 triệu khóa phân biệt, **HashMap vẫn có thể vượt RAM** dù mỗi state chỉ chứa một số `long`.

Khóa ghép có thể làm tăng `K` rất nhanh. Với 1 triệu tài khoản và nhiều cửa sổ phút đang mở, tập `(accountId, minuteStartUtc)` có thể chứa hàng chục triệu khóa, ngay cả khi bảng account đơn chỉ có 1 triệu nhóm.

### 8.2. Nhóm có input đã sắp xếp

Nếu dữ liệu được đảm bảo sắp theo `(accountId, minuteStartUtc)`, có thể:

1. Đọc lần lượt từng bản ghi.
2. Tính khóa của bản ghi.
3. Khi khóa bằng khóa hiện tại, cập nhật accumulator.
4. Khi khóa đổi, ghi kết quả nhóm trước và đặt lại accumulator.
5. Khi hết dữ liệu, ghi nhóm cuối cùng.

Trạng thái nghiệp vụ có thể gần \(O(1)\) với một nhóm đang mở và đầu vào có **record size có giới hạn**. Nhưng thứ tự phải được chứng minh bằng contract hoặc kiểm tra khi chạy. Một nhóm xuất hiện lại sau khi đã xuất kết quả sẽ làm đầu ra có nhiều bản ghi cho cùng khóa, cần pha hợp nhất bổ sung nếu không sắp đúng.

### 8.3. Input chưa sắp xếp và vượt bộ nhớ

Các lựa chọn:

| Cách làm | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| **Hash aggregation trong RAM** | Số khóa K đủ nhỏ | Bộ nhớ tăng theo K |
| **External sort + group scan** | Đầu vào lớn, cần kết quả chính xác | Tốn đĩa và I/O cho sort/merge |
| **Hash partition + group từng phân vùng** | Có thể phân phối khóa ổn định | Một phân vùng vẫn có thể quá lớn; cần spill/partition tiếp |
| **Kho trạng thái key-value ngoài heap** | K lớn, cập nhật liên tục | Quản lý I/O, durability, checkpoint |
| **Local partial aggregation rồi merge** | Phép tổng hợp có trạng thái gộp được | Phải gộp **state đúng**, không gộp bừa các kết quả đã tính |

Ví dụ, chia input thành 10 batch và tính tổng A trong từng batch sẽ tạo **10 tổng bộ phận** cho cùng A. Không được xuất chúng như 10 kết quả cuối; phải hợp nhất theo khóa.

**Quan trọng:** chunking giới hạn số bản ghi **đang đọc**, không tự giới hạn bản đồ nhóm xuyên toàn bộ quá trình. Nếu mỗi chunk cộng dồn vào một `HashMap` toàn cục không có cơ chế spill, bộ nhớ vẫn tăng theo số khóa mới.

### 8.4. Partial aggregation và tính kết hợp

Để tính sum, có thể gộp các tổng cục bộ:

\[
\operatorname{sum}(A\cup B) =
\operatorname{sum}(A) + \operatorname{sum}(B),
\]

khi A và B là các tập đóng góp không trùng, giá trị cùng đơn vị và không có vấn đề overflow. `count` cũng gộp bằng phép cộng; `min` bằng `min`; `max` bằng `max`.

**Average** phải hợp nhất `(sum, count)` rồi mới chia:

~~~text
Partition 1: sum=300, count=2, average=150
Partition 2: sum=100, count=1, average=100

Sai:  (150 + 100) / 2 = 125
Đúng: (300 + 100) / (2 + 1) = 133.333...
~~~

**Distinct count** chính xác không thể chỉ cộng hai số đếm distinct nếu cùng ID xuất hiện ở hai phân vùng. Cần thiết kế tập khóa, shuffle đúng khóa hoặc thuật toán xấp xỉ **được nghiệp vụ chấp thuận**.

### 8.5. Tràn số, độ chính xác và tiền tệ

- `Collectors.summingLong` thuận tiện nhưng phép cộng số nguyên có thể **tràn im lặng**; code mẫu dùng `Math.addExact` ở collector merge để kiểm tra.
- Nếu số tiền có phần thập phân, cân nhắc `BigDecimal` với scale/rounding theo hợp đồng thay vì `double`.
- Không cộng giá trị của nhiều loại tiền tệ mà chưa chuyển đổi theo quy tắc đã duyệt.
- Với phép group theo thời gian, parse timezone và chuẩn hóa thời điểm trước; các chuỗi biểu diễn cùng instant không nên rơi vào hai phút khác nhau chỉ vì khác offset.
- Thêm buffer, số worker và số khóa/cửa sổ vào **ngân sách heap/RSS**. Một collector tốt không bảo đảm toàn pipeline dùng ít RAM nếu join, queue hoặc sink lưu vô hạn.

## 9. Nhóm trong batch, micro-batch và streaming

### 9.1. Batch: nhóm trong tập dữ liệu có phạm vi chốt

Batch có thể đọc snapshot theo ngày, xác thực đầu vào, dedup, nhóm và ghi kết quả. Những điều cần bảo đảm:

- Phạm vi dữ liệu/snapshot được chốt rõ; **cùng input và cùng contract** phải tái lập cùng kết quả.
- Dữ liệu chia nhiều file/partition phải được **hợp nhất các tổng bộ phận** theo cùng khóa.
- Khi chạy lại, đầu ra nên overwrite/upsert theo **khóa nhóm + phạm vi** thay vì append các tổng lặp.
- Có thể tái tính nhóm khi nguồn lịch sử được điều chỉnh, nhưng phải có manifest/source version để đối soát.

### 9.2. Micro-batch: một nhóm có thể trải qua nhiều lô

Giả sử EVT-01 nằm ở batch 1, EVT-02 ở batch 2. Nhóm `(A, 10:00)` phải đạt **150000** VND, không phải hai kết quả độc lập được coi là cuối cùng.

Nếu các lô cập nhật state trên disk hoặc database, cần:

1. Khóa nhóm ổn định giữa các batch.
2. Quy tắc xác định sự kiện nào đã được áp dụng để tránh cộng lại sau retry.
3. Checkpoint/offset hoặc batch ID để biết phạm vi đọc.
4. Ghi upsert hoặc version output để consumer hiểu kết quả tạm thời và bản cập nhật.
5. Chính sách xử lý lô đến trễ và thay đổi revision nghiệp vụ.

Không thể kết luận “mỗi micro-batch đã đúng” thì toàn bộ báo cáo đúng; phải kiểm chứng **sự hợp nhất qua các lô**.

### 9.3. Streaming: group-by tạo state sống lâu

Trong luồng sự kiện liên tục, `groupBy(accountId)` toàn thời gian có thể giữ state **mãi mãi** nếu không có chính sách chốt/xóa. Khi thêm cửa sổ, key thường trở thành:

~~~text
(accountId, minuteStartUtc)
~~~

Với mỗi sự kiện:

~~~text
p = validateAndNormalize(input)
if validCaptured(p):
    key = (p.accountId, eventTimeMinute(p.occurredAt))
    state[key] = updateAggregate(state[key], p)
    emitUpsertOrCorrection(key, state[key], version)
~~~

Đây là mã giả về **stateful streaming**, không phải code `java.util.stream.Stream` chạy trực tiếp trên một `List`.

Cần chỉ rõ:

| Thành phần | Quyết định phải chốt |
| --- | --- |
| **Event time** | Dùng thời điểm xảy ra của nguồn hay giờ nhận? |
| **Window** | Cửa sổ tumbling 1 phút, sliding hay session? |
| **Key** | `accountId`, `accountId+window`, hoặc thêm tenant/currency? |
| **State retention** | Giữ bao lâu? Khi nào có thể evict? |
| **Watermark** | Quy tắc ước lượng tiến triển event time, không bảo đảm tuyệt đối hết dữ liệu muộn |
| **Late events** | Cập nhật cửa sổ cũ, correction, backfill, quarantine hay bỏ theo hợp đồng? |
| **Updates/retractions** | Bản sửa khoản thu có phải rút đóng góp cũ không? |
| **Output** | Bản tạm, bản chốt, revision/upsert, thời điểm phát |
| **Checkpoint** | Khôi phục state và offset khi crash thế nào? |

Nếu EVT-02 xảy ra lúc 10:00:40 nhưng đến consumer lúc 10:02, nhóm theo **event time** vẫn là `(A, 10:00)` nếu chính sách dữ liệu muộn cho phép. Nếu đã đóng và loại state phút 10:00, cần cơ chế correction/backfill hoặc cách xử lý ngoài hạn được phê duyệt.

### 9.4. Phân tán: partition theo khóa, state theo nhóm

Trong xử lý phân tán, cùng một `GroupKey` phải được tổng hợp **nhất quán**. Có thể:

1. Normalize và tính khóa ở mỗi worker.
2. **Local combine** các bản ghi cùng khóa trong partition nguồn để giảm lưu lượng shuffle.
3. **Shuffle/partition** theo hash khóa để các state của cùng khóa hội tụ.
4. Merge state theo quy tắc được phép.
5. Ghi đầu ra idempotent theo khóa và phiên bản.

Không nhầm **hash(accountId)** với **hash(accountId, minuteStartUtc)**: khóa phân vùng có thể khác khóa logic của aggregate, miễn kế hoạch thực thi đảm bảo hợp nhất đúng các bản ghi của **cùng khóa nhóm cuối cùng**.

**Data skew:** một tài khoản rất nóng có thể tạo lượng dữ liệu/nhà cập nhật tập trung ở một worker. Local combine, chia giai đoạn hoặc kỹ thuật phân tán state theo khóa nóng có thể hữu ích, nhưng mỗi cách đều cần cơ chế merge nhất quán. Đừng thay partition key tùy tiện rồi để hai state độc lập công bố hai tổng khác nhau cho cùng `GroupKey`.

### 9.5. Backpressure và giới hạn trạng thái

Giả sử nguồn tạo **15.000 sự kiện/giây** nhưng pipeline tổng hợp và ghi kết quả chỉ xử lý **11.000 sự kiện/giây**. Hàng đợi tăng khoảng **4.000 sự kiện/giây** nếu không điều tiết.

Một thiết kế cần:

- Buffer/queue **có giới hạn** và cơ chế tạm dừng nguồn, điều tiết tải hoặc ghi bền vững.
- Theo dõi cardinality nhóm, state size, số cửa sổ mở, heap/RSS, GC, checkpoint duration, lag, backlog và sink latency.
- Chính sách evict/TTL phù hợp dữ liệu muộn; giữ state vô hạn có thể hết tài nguyên, evict quá sớm có thể làm mất tính đúng.
- Xử lý lỗi tạm thời của sink khác với bản ghi sai schema; không bỏ sự kiện tài chính hợp lệ để “giải tỏa RAM”.

## 10. Đối soát và kiểm thử kết quả nhóm

### 10.1. Những bất biến quan trọng

**Bất biến 1 — Mỗi bản ghi hợp lệ thuộc đúng một nhóm cho một phép group-by.** Với khóa xác định và không có explode/fan-out, một bản ghi có một giá trị `keyOf`. Nếu thiếu khóa, chính sách reject/quarantine phải rõ ràng.

**Bất biến 2 — Tổng được bảo toàn khi không lọc/nhân hàng/điều chỉnh.** Với tập khoản thu hợp lệ cùng đơn vị và sau dedup:

\[
\sum_{r\in R}\operatorname{amount}(r)
=
\sum_{k\in\operatorname{keys}(R)}\operatorname{sumAmount}(k).
\]

Trong ví dụ: cả hai vế bằng **290000 VND**. Nếu có lọc, hoàn tiền hoặc điều chỉnh, phải nêu phạm vi/tập đóng góp ở hai phía tương ứng.

**Bất biến 3 — Số lượng nhóm bằng số khóa phân biệt hợp lệ.** Trong năm sự kiện, nhóm theo account có **2 nhóm**, nhóm theo `(account, minute)` có **4 nhóm**.

**Bất biến 4 — Tổng số bản ghi của các nhóm bằng số bản ghi hợp lệ.** Count theo các khóa ghép là `2+1+1+1=5`.

**Bất biến 5 — Phép cộng dồn không phụ thuộc thứ tự đọc.** Với số nguyên chính xác, không overflow, cùng tập khoản thu sau dedup và cùng khóa, thay đổi thứ tự input không làm đổi sum/count. Kết quả hiển thị có thể đổi thứ tự hàng nếu không sort riêng.

**Bất biến 6 — Replay không làm tăng tổng.** Xử lý lại event đã xác nhận không được cộng tiền thêm lần nữa. Cần dedup, revision/state và sink idempotent; chỉ gọi `groupingBy` không đảm bảo bất biến này.

**Bất biến 7 — Thời gian được thống nhất.** Hai timestamp diễn tả cùng instant phải rơi vào cùng cửa sổ phút UTC, bất kể offset biểu diễn ban đầu.

### 10.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| Năm sự kiện mẫu | Tổng 290000 VND; 2 account; 4 khóa ghép | Group nhầm hoặc bỏ record |
| Hai event A cùng phút 10:00 | Cùng nhóm, sum=150000 | Dùng nguyên `occurredAt` giây làm khóa |
| Event A phút 10:01 | Nhóm riêng, sum=30000 | Chỉ nhóm theo account |
| A và B cùng phút 10:00 | Hai nhóm khóa ghép | Chỉ nhóm theo phút |
| Input đảo thứ tự | Sum/count không đổi | Phụ thuộc iteration order |
| Thiếu `accountId` | Quarantine/reject theo hợp đồng | Dồn mọi thiếu ID vào một tài khoản giả |
| Hai offset cùng instant | Cùng phút UTC | Group theo chuỗi timestamp |
| `currency=USD` trong tập VND | Reject hoặc nhóm riêng theo currency | Cộng nhầm đơn vị |
| Cùng `eventId` được phát lại | Đóng góp chỉ một lần sau dedup | Tổng bị nhân |
| `paymentId` rev2 thay rev1 | Nhóm phản ánh snapshot mới | Cộng cả bản cũ và mới |
| Join một khoản thu với 2 items | Không làm gấp đôi khoản thu | Group sau join sai grain |
| Tổng vượt `Long.MAX_VALUE` | Báo overflow hoặc dùng kiểu chính xác hơn | Tổng âm/sai im lặng |
| Rất nhiều khóa khác nhau | Spill/partition/state store theo budget | `HashMap` tăng không giới hạn |
| Cửa sổ phút bị nhận dữ liệu muộn | Correction/late policy | Dồn sang processing-time minute |
| Crash sau ghi sink trước checkpoint | Replay không cộng hai lần | Thiếu idempotent sink |

### 10.3. Đối soát theo nhiều cấp

Với tập ví dụ, ba phép tổng hợp phải có quan hệ:

~~~text
Tổng toàn tập:
  290000

Tổng theo account:
  A = 100000 + 50000 + 30000 = 180000
  B = 70000 + 40000         = 110000

Tổng theo minute:
  10:00 = 100000 + 50000 + 70000 = 220000
  10:01 = 30000 + 40000          = 70000

Tổng theo (account, minute):
  (A, 10:00) = 150000
  (A, 10:01) = 30000
  (B, 10:00) = 70000
  (B, 10:01) = 40000

Tất cả tổng:
  290000 VND
~~~

Nếu một nhóm tổng không khớp, hãy truy lần lượt theo `eventId`, business key/revision, khóa nhóm, timezone, điều kiện filter, số dòng trước/sau join, dữ liệu bị cách ly và output revision. Một pipeline chạy xong không có exception vẫn có thể **sai nghiệp vụ** nếu khởi tạo khóa nhóm không đúng.

## 11. Bài tập vận dụng

**Bài 1 — Chọn khóa.** Cần tính doanh số bán theo `storeId` và `businessDate`. Nên nhóm theo một khóa hay khóa ghép?

**Đáp án:** Khóa ghép `(storeId, businessDate)`. Chỉ theo storeId sẽ trộn ngày; chỉ theo ngày sẽ trộn cửa hàng.

**Bài 2 — Xác định grain.** Một đơn có ba dòng sản phẩm. Sau khi join `orders` với `order_items`, `COUNT(*)` theo account có phải là số đơn hàng không?

**Đáp án:** Không. `COUNT(*)` đếm hàng sau join, ở grain dòng sản phẩm. Muốn đếm đơn phải dùng khóa `orderId` duy nhất, tính trước join hoặc chọn phép đếm phù hợp. Nếu còn yêu cầu tính tổng tiền, phải tránh nhân khoản thu do join một-nhiều.

**Bài 3 — Khóa thời gian.** Hai sự kiện `2026-11-29T17:00:30+07:00` và `2026-11-29T10:00:30Z` thuộc cùng tài khoản. Nếu nhóm theo phút UTC, chúng có cùng khóa không?

**Đáp án:** Có. Cả hai đại diện cùng instant 10:00:30 UTC và thuộc nhóm phút 10:00 UTC. Cần parse thời gian rồi chuẩn hóa, không nhóm theo chuỗi.

**Bài 4 — Bộ nhớ.** Input 200 triệu dòng nhưng chỉ có 20 khóa nhóm. Vì sao `groupingBy(key, toList())` có thể dùng rất nhiều bộ nhớ trong khi `groupingBy(key, counting())` có thể nhỏ hơn nhiều?

**Đáp án:** `toList` giữ mọi phần tử trong nhóm, nên dùng bộ nhớ theo số dòng. `counting` chủ yếu giữ một bộ đếm cho mỗi khóa. Nếu có rất nhiều khóa hoặc downstream buffer vô hạn, bộ nhớ vẫn có thể lớn.

**Bài 5 — Trung bình theo phân vùng.** Worker 1 có `sum=300, count=2`; worker 2 có `sum=100, count=1`. Có thể lấy trung bình hai giá trị average cục bộ không?

**Đáp án:** Không nếu mỗi worker có số phần tử khác nhau. Average toàn cục là `(300+100)/(2+1)=133,333...`, không phải `(150+100)/2=125`. Cần merge `sum` và `count`.

**Bài 6 — Sự kiện sửa đổi.** `PAY-01` rev1 là 100000 VND; rev2 thay bằng 80000 VND. Nếu nhóm theo account và cộng cả hai revision sẽ có vấn đề gì?

**Đáp án:** Tổng 180000 sai nếu revision là snapshot thay thế. Phải chọn phiên bản hợp lệ mới nhất hoặc rút đóng góp 100000 rồi áp dụng 80000, theo hợp đồng và chính sách correction.

**Bài 7 — Streaming.** Một sự kiện có `occurredAt=10:00:40Z` nhưng đến consumer lúc 10:02:10Z. Nên dùng mốc nào khi cần “tổng theo phút xảy ra giao dịch”?

**Đáp án:** Dùng **event time 10:00**; cần late-event policy, watermark và khả năng cập nhật/đối soát nhóm đã công bố. Nếu dùng processing time sẽ gán sai phút.

**Bài 8 — Phân tán.** Tại sao không thể công bố trực tiếp tổng account A ở từng partition như hai dòng cuối cùng mà không hợp nhất?

**Đáp án:** Một khóa A có thể có đóng góp ở nhiều phân vùng nguồn; các tổng từng partition chỉ là **partial aggregates**. Phải hợp nhất theo cùng khóa và phép combine hợp lệ để có một kết quả theo hợp đồng.

---

**Ghi nhớ:** Nhóm dữ liệu đúng bắt đầu từ việc xác định **grain, khóa và ngữ nghĩa của từng trường**. Khóa đơn phù hợp khi một thuộc tính đủ định danh nhóm; khóa ghép cần thiết khi báo cáo phân tách theo nhiều chiều, đặc biệt là **tài khoản + thời gian**. Trong Java Collections/Stream API có thể nhóm bằng `record`, `Map` và `Collectors`, nhưng khi dữ liệu tăng lớn hoặc chuyển sang batch/streaming phân tán phải kiểm soát **cardinality, bộ nhớ trạng thái, phát lại, cập nhật, cửa sổ, checkpoint và đối soát**.
