# Quy định hành vi khi điều kiện gặp null hoặc dữ liệu thiếu

Trong pipeline **DATA_PROCESSING**, các bước chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp thường dựa vào những điều kiện như “đơn hàng đã xác nhận”, “số tiền lớn hơn 0”, “mã quốc gia thuộc phạm vi hỗ trợ” hoặc “bản ghi có khóa để định tuyến”. Một điều kiện tưởng chừng đơn giản có thể gặp trường bị thiếu, giá trị `null`, dữ liệu sai kiểu hoặc một kết quả chưa xác định. Nếu chỉ viết `filter` mà không định nghĩa hành vi của những trường hợp đó, pipeline dễ **loại nhầm dữ liệu**, **cho qua bản ghi chưa được kiểm chứng**, **gây `NullPointerException`**, hoặc **đánh dấu nguồn đã xử lý thành công dù bản ghi thực tế biến mất**.

Chủ đề này thuộc chương **Lọc và định tuyến**. Mục tiêu là thiết kế một **hợp đồng đánh giá điều kiện**: nhận diện trạng thái dữ liệu, chọn hành vi khi thông tin không đủ, ghi nhận lý do và đưa bản ghi đến đúng nhánh xử lý. Hợp đồng phải có thể áp dụng nhất quán cho **Java Collections và Stream API**, batch hữu hạn, streaming liên tục và hệ thống xử lý phân tán.

## 1. Phân biệt null, dữ liệu thiếu, rỗng và sai kiểu

Một trường dữ liệu có thể rơi vào nhiều trạng thái khác nhau:

| Trạng thái | JSON minh họa cho trường `riskApproved` | Ý nghĩa có thể có | Có tự coi là `false` không? |
|---|---|---|---|
| Có mặt và hợp lệ, giá trị `true` | `{"riskApproved": true}` | Đã phê duyệt | Không |
| Có mặt và hợp lệ, giá trị `false` | `{"riskApproved": false}` | Đã từ chối phê duyệt | Chính là `false` hợp lệ |
| Có mặt nhưng `null` | `{"riskApproved": null}` | Chưa xác định, chưa nhập hoặc cố tình xóa tùy hợp đồng | **Không tự động** |
| Trường bị thiếu | `{}` | Nguồn chưa gửi trường hoặc khác schema | **Không tự động** |
| Có mặt nhưng sai kiểu | `{"riskApproved": "true"}` | Chuỗi, không phải boolean theo schema | Không được tự đoán |
| Có mặt nhưng chuỗi rỗng | `{"riskApproved": ""}` | Dữ liệu hiện diện nhưng không hợp lệ nếu yêu cầu boolean | Không |
| Có mặt nhưng mang giá trị mặc định | `{"riskApproved": 0}` | Số 0; có thể là mã trạng thái ở schema khác | Chỉ chuyển đổi khi hợp đồng cho phép |

Đối với trường danh sách, cũng phải tách biệt `items=[]` (mảng rỗng hợp lệ) với `items=null` và hoàn toàn không có khóa `items`. Đối với trường văn bản, `""`, chuỗi chỉ có khoảng trắng và `null` thường cần các quy tắc riêng. Đối với số, **0 là một số thực sự**, không tương đương “không có dữ liệu”. Đối với timestamp, một chuỗi sai định dạng khác với không có timestamp.

Trong hệ thống phân tích, **`NULL` của SQL** là giá trị chưa biết/không có giá trị theo mô hình SQL; **Java `null`** là thiếu tham chiếu; **trường vắng mặt trong JSON** là không có thành viên đó. Chúng có thể được ánh xạ cho nhau ở một số bước, nhưng không có nghĩa hoàn toàn giống nhau ở mọi ngữ cảnh.

### Vì sao quy tắc này ảnh hưởng đến kết quả?

Giả sử bộ lọc chỉ nhận đơn đã được phê duyệt rủi ro:

```text
riskApproved = true   -> giữ
riskApproved = false  -> loại theo nghiệp vụ
riskApproved = null   -> chưa thể quyết định
riskApproved vắng mặt -> chưa thể quyết định, đồng thời có thể sai schema
```

Nếu gộp cả bốn trường hợp thành `false`, pipeline sẽ loại âm thầm những đơn chưa được kiểm tra hoặc thiếu trường do lỗi phiên bản dữ liệu. Nếu gộp mọi giá trị “không phải false” thành true, pipeline có thể đưa đơn chưa được phê duyệt vào kết quả. Vì vậy phải **phân biệt điều kiện không đạt với điều kiện chưa đánh giá được**.

## 2. Thiết kế kết quả đánh giá: TRUE, FALSE, UNKNOWN

Ở tầng nghiệp vụ, một phép so sánh trên dữ liệu đầy đủ có thể cho **TRUE** hoặc **FALSE**. Nếu dữ liệu cần thiết không có hoặc không đáng tin cậy, phép đánh giá có thể là **UNKNOWN**.

| Kết quả | Ý nghĩa | Hành động mặc định tham khảo |
|---|---|---|
| `TRUE` | Đã đủ dữ liệu để chứng minh điều kiện đúng | Cho qua bộ lọc hoặc chuyển nhánh `ACCEPT` |
| `FALSE` | Đã đủ dữ liệu để chứng minh điều kiện sai | Chuyển nhánh `REJECT` có lý do |
| `UNKNOWN` | Chưa có đủ thông tin hợp lệ để kết luận | Chuyển `QUARANTINE` / `NEEDS_REVIEW`; có thể retry hoặc bổ sung dữ liệu theo chính sách |

`UNKNOWN` không đồng nghĩa với một bản ghi chắc chắn sai. Ngược lại, nó cũng không thể được cho qua chỉ vì chưa chứng minh điều kiện sai.

Đối với điều kiện quan trọng như quyền truy cập, tuân thủ điều kiện thanh toán hoặc phê duyệt rủi ro, chính sách an toàn thông thường là **không chấp nhận khi kết quả UNKNOWN**, đồng thời bảo tồn bản ghi và lý do để điều tra. Với dữ liệu ít nhạy cảm hơn, chẳng hạn một trường mô tả tùy chọn, nghiệp vụ có thể cho phép giá trị mặc định. Mặc định đó phải được khai báo ở **schema/hợp đồng xử lý**, không tự suy đoán trong mỗi lời gọi `filter`.

### Bảng logic ba giá trị

Các luật logic kiểu SQL ba giá trị minh họa cách kết hợp điều kiện:

| A | B | `A AND B` | `A OR B` |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Ngoài ra: `NOT TRUE = FALSE`, `NOT FALSE = TRUE`, `NOT UNKNOWN = UNKNOWN`.

Ví dụ điều kiện “`country = VN AND riskApproved = true`”. Nếu `country=SG` (FALSE) còn `riskApproved` chưa biết (UNKNOWN), kết quả logic của toàn biểu thức **FALSE** theo ba giá trị. Tuy nhiên một hệ thống có hợp đồng **kiểm tra bắt buộc tất cả trường trước khi định tuyến** vẫn có thể chuyển bản ghi sang `QUARANTINE` vì dữ liệu thiếu, rồi mới xét điều kiện nghiệp vụ. Đây là **quy tắc ưu tiên validation**, cần quy định rõ; nó không phải bảng chân trị khác.

Trong Java, `Stream.filter` nhận một `Predicate<T>` phải trả về `boolean` nguyên thủy. Java không tự cung cấp `UNKNOWN` cho `Predicate`. Vì vậy muốn giữ ba trạng thái phải **đánh giá thành một kiểu kết quả riêng** trước khi gọi bộ lọc hoặc định tuyến.

## 3. Chốt chính sách cho từng trường trước khi viết predicate

Một bảng hợp đồng mẫu cho sự kiện đơn hàng:

| Trường | Kiểu theo hợp đồng | Khi thiếu | Khi `null` | Khi sai kiểu | Khi có giá trị hợp lệ |
|---|---|---|---|---|---|
| `orderId` | Chuỗi không rỗng | `QUARANTINE`, `ORDER_ID_MISSING` | `QUARANTINE`, `ORDER_ID_NULL` | `QUARANTINE`, `ORDER_ID_INVALID` | Dùng làm khóa truy vết |
| `country` | Chuỗi mã quốc gia đã chuẩn hóa | `QUARANTINE` | `QUARANTINE` | `QUARANTINE` | Chỉ nhận `VN` trong ví dụ |
| `riskApproved` | Boolean | `QUARANTINE` | `QUARANTINE` | `QUARANTINE` | `true` nhận, `false` loại theo nghiệp vụ |
| `amount` | `BigDecimal` không âm | `QUARANTINE` | `QUARANTINE` | `QUARANTINE` | Phải lớn hơn 0 để được nhận |
| `couponCode` | Chuỗi tùy chọn | Coi là không có mã giảm giá **theo hợp đồng** | Cũng coi là không có mã giảm giá nếu hợp đồng khai báo | `QUARANTINE` hoặc lỗi chuẩn hóa | Nếu có, xác minh mã và tính hợp lệ |

Quy định thêm thứ tự xử lý:

1. **Validation về sự hiện diện và kiểu** trước khi thực hiện luật nghiệp vụ. Trường bắt buộc thiếu, null, sai kiểu hoặc không đạt ràng buộc schema → `QUARANTINE` với mã lý do riêng.
2. Sau khi dữ liệu đủ hợp lệ, thực hiện quy tắc nghiệp vụ. Ví dụ `country != VN`, `riskApproved == false`, `amount == 0` → `REJECT` có lý do.
3. Chỉ `ACCEPT` khi mọi điều kiện bắt buộc đều đúng.
4. Khi một bản ghi có nhiều lỗi validation, ví dụ này ghi **lỗi đầu tiên theo thứ tự trường**. Nếu cần tổng hợp mọi lỗi, phải quy định danh sách reason và xử lý độc lập; không được dựa vào thứ tự đánh giá ngẫu nhiên.

**Phân biệt kết quả:** `QUARANTINE` là trường hợp thiếu/không hợp lệ cần xử lý bổ sung; `REJECT` là quyết định nghiệp vụ có đủ dữ liệu. Hai nhánh có thể cùng không xuất hiện ở đầu ra cuối, nhưng cần **đếm và lưu khác nhau**.

Với một nguồn dữ liệu có `schemaVersion`, trường trước kia tùy chọn có thể trở thành bắt buộc. Việc gộp giá trị thiếu và null có thể tương thích với schema cũ, nhưng phải ghi rõ **phiên bản nào áp dụng chính sách nào**. Không tự coi “source không gửi trường” là “source gửi false”.

## 4. Những lỗi null thường gặp trong Java

### Gọi phương thức trên tham chiếu null

```java
// Có thể ném NullPointerException khi order.country() == null:
boolean isVietnam = order.country().equals("VN");
```

Đảo phía so sánh giúp so chuỗi an toàn hơn trong một số trường hợp:

```java
boolean isVietnam = "VN".equals(order.country());
```

Nhưng kết quả `false` khi `country == null` **không tự nói được** bản ghi bị từ chối vì quốc gia khác VN hay đang thiếu dữ liệu. Nếu đó là trường bắt buộc, phải validation trước.

### Auto-unboxing một `Boolean` bằng `null`

```java
Boolean approved = order.riskApproved();

// Sai khi approved có thể null: Java cố unbox Boolean thành boolean.
if (approved) {
    // ...
}

// Không gây unboxing NPE, nhưng cần đặt chính sách riêng cho null.
boolean confirmed = Boolean.TRUE.equals(approved);
```

`Boolean.TRUE.equals(null)` trả `false` và an toàn ở mức kỹ thuật. Tuy nhiên nếu muốn phân biệt “được từ chối” với “chưa biết”, không nên chỉ dựa vào giá trị `confirmed=false`.

### So sánh với số hoặc ngày vắng mặt

```java
// Có thể NPE nếu amount null:
boolean eligible = amount.signum() > 0;

// Có thể NPE nếu occurredAt null:
boolean recent = occurredAt.isAfter(cutoff);
```

Cách tốt hơn là kiểm tra tại biên dữ liệu, chuyển sang kiểu đối tượng đã validate và giữ lý do lỗi. Không ép số null thành 0 vì “không được biết số tiền” khác với “số tiền bằng 0”.

### Phép nối điều kiện có thể che mất null

```java
boolean eligible = order != null
        && order.country() != null
        && "VN".equals(order.country())
        && Boolean.TRUE.equals(order.riskApproved());
```

Đoạn mã trên tránh một số NPE nhờ short-circuit, nhưng chỉ trả `true`/`false`. Nó không phân biệt quốc gia không hợp lệ, không có quốc gia, rủi ro từ chối hay rủi ro chưa xác định; cũng không phát ra lý do cho nhánh lỗi.

**Khi dữ liệu đến từ nguồn bên ngoài, câu hỏi đúng không chỉ là “làm sao tránh NPE?” mà còn là “bản ghi gặp NPE trước đây phải được định tuyến thế nào?”**

## 5. Phân biệt thiếu khóa và khóa có giá trị null trong Java Map

Với `Map<String,Object>`, `get` có thể trả `null` trong **hai** trường hợp:

- Khóa **không có** trong bản đồ.
- Khóa **có** nhưng giá trị được đặt là `null`.

Để phân biệt, dùng `containsKey`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> row = new HashMap<>();

// Trường hoàn toàn thiếu:
System.out.println(row.containsKey("riskApproved")); // false
System.out.println(row.get("riskApproved"));         // null

// Trường hiện diện nhưng explicit null:
row.put("riskApproved", null);
System.out.println(row.containsKey("riskApproved")); // true
System.out.println(row.get("riskApproved"));         // null

// Trường boolean false hợp lệ:
row.put("riskApproved", false);
System.out.println(row.containsKey("riskApproved")); // true
System.out.println(row.get("riskApproved"));         // false
```

`Map.of(...)` không chấp nhận khóa hoặc giá trị `null`; vì thế ví dụ cố ý dùng `HashMap`. Điều này quan trọng khi mô phỏng dữ liệu JSON có explicit null.

Nếu sử dụng Jackson dạng cây JSON, `JsonNode.get("field")` thường trả tham chiếu Java `null` khi field **không tồn tại**; một field JSON explicit null được biểu diễn bởi **`NullNode`** với `isNull() == true`. `has("field")` kiểm tra sự hiện diện (kể cả null), còn `hasNonNull("field")` chỉ đúng khi tồn tại và không phải JSON null. Cần đối chiếu hành vi theo phiên bản thư viện và cơ chế deserialize đang dùng.

Việc deserialize trực tiếp vào POJO/record với trường `Boolean` có thể khiến cả “thiếu” và “explicit null” cùng thành Java `null`. Nếu hợp đồng cần phân biệt, **kiểm tra ở bước parse** hoặc dùng kiểu ba trạng thái, metadata hiện diện, hay cơ chế deserialize chuyên biệt.

## 6. Mẫu Java 17: định tuyến tường minh khi dữ liệu thiếu

Ví dụ bên dưới nhận các `Map<String,Object>` **đã được parse** nhưng chưa được xác nhận schema. Trong ví dụ, tiền phải ở dạng `BigDecimal`, quốc gia ở dạng chuỗi chuẩn hóa, phê duyệt rủi ro phải là boolean. Một bản ghi hợp lệ được nhận nếu:

```text
country == "VN"
AND riskApproved == true
AND amount > 0
```

Quy tắc validation kiểm tra tất cả trường bắt buộc trước điều kiện nghiệp vụ. Vì vậy giá trị thiếu/null/sai kiểu đi tới `QUARANTINE`; bản ghi hợp lệ nhưng không thỏa điều kiện đi tới `REJECT`.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class NullAwareOrderRouter {

    enum Decision { ACCEPT, REJECT, QUARANTINE }

    record Result(String orderId, Decision decision, String reason) {}

    static final List<String> REQUIRED_FIELDS =
            List.of("orderId", "country", "riskApproved", "amount");

    static Result route(Map<String, Object> row) {
        String sourceId = row.get("orderId") instanceof String id
                ? id : "<unknown>";

        // Bước 1: Kiểm tra tồn tại và explicit null.
        for (String field : REQUIRED_FIELDS) {
            if (!row.containsKey(field)) {
                return new Result(sourceId, Decision.QUARANTINE,
                        field + "_MISSING");
            }
            if (row.get(field) == null) {
                return new Result(sourceId, Decision.QUARANTINE,
                        field + "_NULL");
            }
        }

        // Bước 2: Kiểm tra kiểu và các ràng buộc schema.
        if (!(row.get("orderId") instanceof String id)
                || id.isBlank()) {
            return new Result(sourceId, Decision.QUARANTINE,
                    "orderId_INVALID");
        }
        if (!(row.get("country") instanceof String country)
                || country.isBlank()) {
            return new Result(sourceId, Decision.QUARANTINE,
                    "country_INVALID");
        }
        if (!(row.get("riskApproved") instanceof Boolean approved)) {
            return new Result(sourceId, Decision.QUARANTINE,
                    "riskApproved_INVALID_TYPE");
        }
        if (!(row.get("amount") instanceof BigDecimal amount)
                || amount.signum() < 0) {
            return new Result(sourceId, Decision.QUARANTINE,
                    "amount_INVALID");
        }

        // Bước 3: Dữ liệu đã hợp lệ; áp dụng luật nghiệp vụ.
        if (!"VN".equals(country)) {
            return new Result(id, Decision.REJECT,
                    "COUNTRY_NOT_SUPPORTED");
        }
        if (!approved) {
            return new Result(id, Decision.REJECT,
                    "RISK_NOT_APPROVED");
        }
        if (amount.signum() == 0) {
            return new Result(id, Decision.REJECT,
                    "NON_POSITIVE_AMOUNT");
        }
        return new Result(id, Decision.ACCEPT, "ELIGIBLE");
    }

    static Map<String, Object> sample(
            String id, String country, Object approved, Object amount) {
        Map<String, Object> row = new HashMap<>();
        row.put("orderId", id);
        row.put("country", country);
        row.put("riskApproved", approved);
        row.put("amount", amount);
        return row;
    }

    public static void main(String[] args) {
        List<Map<String, Object>> input = new ArrayList<>();

        input.add(sample("O1", "VN", true, new BigDecimal("150")));
        Map<String, Object> missingCountry =
                sample("O2", "VN", true, new BigDecimal("100"));
        missingCountry.remove("country");
        input.add(missingCountry);
        input.add(sample("O3", "VN", null, new BigDecimal("90")));
        input.add(sample("O4", "SG", true, new BigDecimal("100")));
        input.add(sample("O5", "VN", false, new BigDecimal("50")));
        input.add(sample("O6", "VN", true, BigDecimal.ZERO));
        input.add(sample("O7", "VN", "true", new BigDecimal("25")));

        // Đánh giá mỗi bản ghi đúng một lần để giữ đủ nhánh kết quả.
        List<Result> outcomes = input.stream()
                .map(NullAwareOrderRouter::route)
                .toList();

        Map<Decision, Long> counts = outcomes.stream()
                .collect(Collectors.groupingBy(
                        Result::decision,
                        Collectors.counting()));

        outcomes.forEach(System.out::println);
        System.out.println("Counts: " + counts);
    }
}
```

Kết quả logic của bảy bản ghi:

| Bản ghi | Trường đặc biệt | Nhánh | Mã lý do |
|---|---|---|---|
| O1 | `VN, true, 150` | `ACCEPT` | `ELIGIBLE` |
| O2 | Thiếu `country` | `QUARANTINE` | `country_MISSING` |
| O3 | `riskApproved=null` | `QUARANTINE` | `riskApproved_NULL` |
| O4 | `country=SG` | `REJECT` | `COUNTRY_NOT_SUPPORTED` |
| O5 | `riskApproved=false` | `REJECT` | `RISK_NOT_APPROVED` |
| O6 | `amount=0` | `REJECT` | `NON_POSITIVE_AMOUNT` |
| O7 | `riskApproved="true"` (chuỗi) | `QUARANTINE` | `riskApproved_INVALID_TYPE` |

Tổng kết: **1 ACCEPT, 3 REJECT, 3 QUARANTINE**. Không có bản ghi nào bị biến mất khi đánh giá; kết quả định tuyến của cả bảy trường hợp đều được ghi nhận.

Mẫu dùng `String`/`Boolean`/`BigDecimal` ở tầng Java. Nếu parser JSON mặc định tạo `Integer`, `Double` hoặc một kiểu số khác, cần **chuẩn hóa có kiểm soát ở bước parse** trước khi áp dụng bộ định tuyến; không ép kiểu số tùy tiện trong predicate. Đối với tiền, `BigDecimal` thường phù hợp hơn số thực dấu phẩy động.

**Giới hạn của ví dụ:** nó tạo các kết quả định tuyến trong bộ nhớ để minh họa. Trong production, cần gắn input ID/offset, raw payload, schema version, thời điểm nhận, nơi lưu quarantine và cơ chế ghi đầu ra có khả năng khôi phục. `Result` ở ví dụ chỉ chứa kết quả quyết định, chưa mang payload đến sink. Một record Java bị `row == null` cũng cần kiểm tra ở biên trước khi gọi `route`; ví dụ giả định mỗi phần tử trong danh sách là một `Map` không null.

## 7. Không biến predicate thành nơi giấu lỗi

Một cách viết nhanh nhưng thường khó kiểm toán:

```java
// Tưởng là tiện nhưng đang âm thầm vứt bản ghi thiếu dữ liệu:
List<Map<String, Object>> valid = input.stream()
        .filter(row -> "VN".equals(row.get("country"))
                && Boolean.TRUE.equals(row.get("riskApproved")))
        .toList();
```

Với ví dụ trên, bản ghi có `country=null`, thiếu `country` và `country=SG` đều bị loại giống nhau. `riskApproved=false` và `riskApproved=null` cũng bị loại như nhau. Kết quả sau `filter` **không giữ lý do**, nên downstream không thể đối soát dữ liệu bị mất.

Nên làm theo chu trình:

```text
[Đọc, parse dữ liệu gốc]
             |
             v
[Kiểm tra schema / phân biệt thiếu, null, sai kiểu]
          /       \
         /         \--- lỗi dữ liệu ---> [Quarantine có lý do]
        v
[Đánh giá điều kiện nghiệp vụ]
       /       \
      /         \--- FALSE ---------> [Reject có lý do]
     v
   TRUE
     |
     v
[Chuẩn hóa/enrich/join/aggregate] ---> [Commit sink chính]
```

Nếu việc đưa bản ghi vào `QUARANTINE` cũng có thể thất bại, phải có cơ chế xử lý lỗi/quay lại phù hợp; không được checkpoint nguồn chỉ vì đã **tính** được nhánh quarantine nhưng chưa ghi bền vững.

Khi chỉ cần chấp nhận hoặc loại và đã có một bước validation riêng lưu đủ lý do, `Stream.filter` vẫn là lựa chọn tốt. Vấn đề là **đảm bảo mục đích và phạm vi của predicate tường minh**.

## 8. Khi cần giữ đầy đủ ngữ nghĩa: kiểu giá trị ba trạng thái

Nếu một schema cần phân biệt “khóa không xuất hiện” với “khóa xuất hiện nhưng null” sau khi parse, có thể biểu diễn tường minh:

```java
import java.util.Map;
import java.util.Objects;

sealed interface FieldState<T>
        permits Missing, ExplicitNull, Present {}

record Missing<T>() implements FieldState<T> {}

record ExplicitNull<T>() implements FieldState<T> {}

record Present<T>(T value) implements FieldState<T> {
    Present {
        Objects.requireNonNull(value, "present value");
    }
}

final class FieldReader {
    static FieldState<Object> readField(
            Map<String, Object> row, String field) {
        if (!row.containsKey(field)) {
            return new Missing<>();
        }
        Object value = row.get(field);
        return value == null
                ? new ExplicitNull<>()
                : new Present<>(value);
    }
}
```

Kiểu `FieldState` minh họa ba trạng thái **MISSING**, **EXPLICIT_NULL** và **PRESENT**. Dữ liệu PRESENT vẫn phải **kiểm tra kiểu và ràng buộc** (ví dụ chuỗi `"true"` không tự trở thành Boolean). Trong ứng dụng thật có thể bổ sung `Invalid(reason)` thành một trạng thái thứ tư hoặc trả về cấu trúc validation riêng.

Không nhất thiết triển khai sealed interface cho mọi trường. Điều quan trọng là **không làm mất thông tin ở tầng parse** khi hợp đồng nghiệp vụ cần phân biệt ba trạng thái.

`Optional<T>` thường tốt để diễn đạt một giá trị **có/không** ở kết quả API Java, nhưng `Optional.empty()` không phân biệt được một cách tự nhiên giữa “field thiếu” và “field explicit null”. Nếu hai trạng thái có quy tắc khác nhau, cần kiểu kết quả phong phú hơn.

## 9. So sánh với SQL: NULL trong WHERE và JOIN

Trong SQL chuẩn, phép so sánh với `NULL` thông thường tạo ra **UNKNOWN**:

```sql
-- Không đúng để kiểm tra NULL:
WHERE risk_approved = NULL

-- Đúng khi muốn lọc trường đang NULL:
WHERE risk_approved IS NULL

-- Chỉ giữ bản ghi có điều kiện TRUE:
WHERE risk_approved = TRUE
```

Với `WHERE`, hàng có điều kiện FALSE **hoặc UNKNOWN** đều không được chọn. Điều đó không đồng nghĩa hệ thống đã phân loại được lý do. Nếu một pipeline Java tái hiện điều kiện `WHERE risk_approved = TRUE` bằng `Boolean.TRUE.equals(...)` thì các hàng `false` và `null` cũng bị loại, nhưng để quan sát lỗi dữ liệu vẫn phải đếm chúng riêng.

### Phân biệt bản ghi không ghép được với cột giá trị null trong join

```sql
SELECT o.order_id, c.segment
FROM orders o
LEFT JOIN customers c ON o.customer_id = c.customer_id;
```

Sau `LEFT JOIN`, `c.segment IS NULL` có thể do:

1. Không có hàng khách hàng khớp `customer_id`.
2. Có hàng khớp nhưng cột `segment` thực sự có `NULL`.

Muốn phân biệt, sử dụng một cột khóa **không null** của phía khách hàng (hoặc cờ match do engine cung cấp), ví dụ:

```sql
CASE
  WHEN c.customer_id IS NULL THEN 'CUSTOMER_NOT_FOUND'
  WHEN c.segment IS NULL THEN 'SEGMENT_UNKNOWN'
  ELSE 'SEGMENT_PRESENT'
END
```

Ví dụ này giả định `customers.customer_id` là khóa **NOT NULL**. Với kiểu join khác hoặc khóa nullable, phải điều chỉnh phép thử. Nếu không phân biệt, `filter(segment != null)` sau join sẽ giấu cả lỗi thiếu bảng tham chiếu lẫn lỗi thiếu giá trị của một hàng đã ghép.

**Lưu ý:** ngữ nghĩa `IS DISTINCT FROM`, thao tác so sánh null-safe và cú pháp boolean có thể khác nhau theo hệ quản trị hoặc engine. Không sao chép cú pháp của một nền tảng mà chưa xác nhận tương thích.

## 10. Trường thiếu, null và cấu hình mặc định

Một dữ liệu thiếu không phải lúc nào cũng là lỗi. Ví dụ trường `couponCode` tùy chọn có thể được thiết kế:

```text
couponCode missing   -> Không áp mã
couponCode null      -> Không áp mã
couponCode ""        -> Lỗi nếu chuỗi rỗng bị cấm
couponCode "SAVE10"  -> Kiểm tra coupon và áp chính sách
```

Ở đây việc gộp missing và explicit null là **quyết định nghiệp vụ được công bố**. Hợp đồng có thể khác, đặc biệt trong API cập nhật một phần (PATCH):

- **Không có khóa trong PATCH** đôi khi nghĩa là “không thay đổi trường hiện tại”.
- **Khóa có giá trị null** có thể nghĩa là “xóa giá trị hiện tại”.
- **Khóa có chuỗi rỗng** có thể là “đặt thành chuỗi rỗng” hoặc bị từ chối.

Nếu áp dụng cùng một phương pháp `getOrDefault` hoặc `Objects.requireNonNullElse` cho mọi trường, hệ thống có thể phá vỡ khác biệt giữa các thao tác. Chú ý: `Map.getOrDefault(key, fallback)` chỉ dùng fallback khi không có mapping cho khóa; nếu khóa tồn tại và mapping là null, nó có thể trả null. Điều này khác với `Objects.requireNonNullElse(value, fallback)`, vốn thay cho giá trị null.

### Đặt default ở đâu?

Một quy trình dễ kiểm soát:

1. **Parse nguyên trạng**: biết field có xuất hiện hay không, giá trị gốc và kiểu được gửi.
2. **Validate theo schema version**: required, nullable, format, khoảng giá trị, enumeration.
3. **Chuẩn hóa có khai báo**: ví dụ country = `trim + uppercase` chỉ khi hợp đồng cho phép; không tự đoán từ nội dung bất thường.
4. **Bổ sung giá trị mặc định cho trường tùy chọn** theo quy tắc versioned.
5. **Đánh giá điều kiện và định tuyến**, ghi lại nếu giá trị đã được default.
6. **Ghi đầu ra/side output và audit**, rồi mới cập nhật tiến độ nguồn.

Default phải có phạm vi rõ ràng. Việc đặt `amount=0` khi `amount` thiếu có thể ảnh hưởng tới doanh thu; đặt `riskApproved=false` khi giá trị thiếu có thể làm dashboard không phân biệt “không được duyệt” và “chưa đánh giá”.

## 11. Lọc trong batch: đếm từng nhánh để không mất dữ liệu

Batch có tập đầu vào hữu hạn và có thể đối soát sau khi kết thúc:

| Chỉ số | Giả định |
|---|---:|
| Bản ghi đã đọc | 1.000 |
| ACCEPT | 820 |
| REJECT có đầy đủ điều kiện | 150 |
| QUARANTINE do thiếu/null/sai kiểu | 30 |
| Tổng đã phân loại | **1.000** |

Bất biến cần xác minh (khi mỗi đầu vào được định tuyến đúng một lần):

```text
input_count = accept_count + reject_count + quarantine_count

1.000 = 820 + 150 + 30
```

Nếu một bản ghi được nhân thành nhiều phần tử ở bước biến đổi, đừng dùng bất biến này giữa **số bản ghi cha** và **số phần tử con**. Hãy đối soát ở cùng độ hạt hoặc giữ `parentId/childId` để tính đúng lượng nhân lên.

Batch “hoàn thành thành công” nên yêu cầu:

- Đã đọc hết snapshot/nguồn theo hợp đồng.
- Mọi bản ghi đã được phân loại thành nhánh xác định, kể cả lỗi dữ liệu.
- Kết quả ACCEPT, REJECT và QUARANTINE được ghi theo chính sách, hoặc các nhánh không cần sink được ghi nhận đầy đủ theo quy định.
- Commit và đối soát hoàn tất; không báo thành công khi file quarantine ghi thất bại.

Có thể đặt **ngưỡng chất lượng**, ví dụ `quarantine_ratio ≤ 0.5%`, và quyết định fail batch nếu vượt ngưỡng. Ngưỡng này phải dựa trên SLA dữ liệu thực tế; con số ở đây chỉ là ví dụ.

### Ví dụ dữ liệu rỗng hoặc toàn null

- Input 0 bản ghi vì snapshot thực sự rỗng: có thể hoàn thành với cả ba counter = 0.
- Input 100 bản ghi, tất cả trường `riskApproved` null: `quarantine=100` theo ví dụ; không được gán “nguồn rỗng”.
- Input 100 bản ghi, tất cả `riskApproved=false` hợp lệ: `reject=100`; không được gộp với lỗi chất lượng.

Việc phân biệt này quyết định cảnh báo, retry, trách nhiệm sửa dữ liệu và ý nghĩa báo cáo.

## 12. Streaming: dữ liệu thiếu có thể đến sau, nhưng không được chờ vô hạn

Trong streaming, một sự kiện có thể đến **trước thông tin tham chiếu cần thiết**. Ví dụ đơn hàng cần kiểm tra segment khách hàng từ một luồng cập nhật khác. Điều kiện thiếu ở thời điểm xử lý không nhất thiết có nghĩa dữ liệu sẽ không bao giờ có.

Chính sách thường gặp:

| Tình huống | Phản ứng | Đánh đổi |
|---|---|---|
| Field bắt buộc thật sự thiếu trong payload | Quarantine và yêu cầu xử lý nguồn | Không phỏng đoán dữ liệu |
| Field chưa có do join stream đến trễ | Buffer/chờ tối đa trong một khoảng đã định | Tốn state, tăng latency |
| Hết timeout chờ tham chiếu | Side output “unresolved”, hoặc quyết định theo chính sách | Cần đối soát/chạy bù |
| Event đến lại sau sửa dữ liệu | Dedup/replay có kiểm soát, đánh giá lại | Phải ngăn cộng trùng |
| Điều kiện trở nên khác sau bản cập nhật | Upsert hoặc retraction kết quả đã phát | Sink cần hỗ trợ cập nhật hoặc phiên bản |

**Không** thay UNKNOWN bằng TRUE chỉ để đạt tỷ lệ thông qua cao hơn; cũng không nên giữ trạng thái chờ vô hạn. Hợp đồng cần quy định thời gian chờ, thời điểm bắt đầu, cách đo độ trễ, giới hạn memory/state, hành vi timeout và chính sách tiếp nhận bản cập nhật.

### Event time và cửa sổ thời gian

Giả sử một sự kiện được nhận lúc 10:05 nhưng xảy ra lúc 10:01, thiếu trường được bổ sung lúc 10:08. Nếu phải tổng hợp theo **phút phát sinh**, sự kiện vẫn thuộc cửa sổ event time 10:01. Khi xử lý sau, cửa sổ có thể đã được công bố hoặc chốt theo watermark.

Cần chỉ rõ:

- Bản ghi đang chờ hoặc bị quarantine có giữ **event time gốc** không?
- Khi được bổ sung dữ liệu, kết quả cũ được **update/upsert/retract** hay được đưa vào kỳ đối soát?
- Allowed lateness và state retention có đủ cho quá trình bổ sung không?
- Nếu không thể cập nhật cửa sổ đã chốt, đưa bản ghi vào luồng bù nào?
- Việc retry làm phát lại cùng event ID có thể gây double count không?

**Một quyết định lọc tại processing time không tự động thay đổi thời điểm phát sinh dữ liệu.** Việc giữ event time là cần thiết để kết quả cửa sổ có ý nghĩa nhất quán.

### Backpressure và tải của nhánh lỗi

Nếu nguồn nâng phiên bản và 90% bản ghi thiếu trường bắt buộc, lưu lượng quarantine có thể tăng đột biến. Nhánh lỗi phải có hạn mức queue, sink throughput, retry và cảnh báo riêng. Nếu chỉ tối ưu đường ACCEPT còn quarantine sink nghẽn, hệ thống vẫn có nguy cơ mất dữ liệu hoặc chậm checkpoint.

## 13. Phân tán: cùng một điều kiện phải cho cùng một quyết định

Khi nhiều worker đánh giá dữ liệu đồng thời, một điều kiện không tường minh sẽ gây kết quả khác nhau giữa partition hoặc phiên bản dịch vụ.

Ví dụ:

```text
Worker A (schema v1): field riskApproved thiếu -> coi là false -> REJECT
Worker B (schema v2): field riskApproved thiếu -> QUARANTINE
```

Một batch có thể đưa các bản ghi cùng kiểu đến hai nhánh khác nhau chỉ vì worker không dùng chung version/policy. Cần bảo đảm:

- **Phiên bản schema và policy** có thể xác định cho từng bản ghi hoặc từng lần chạy.
- **Chuẩn hóa nhất quán**: country viết hoa/trim, locale, timezone, parse boolean, parse decimal theo quy tắc chung.
- **Hàm quyết định deterministic** từ dữ liệu đã normalize + policy version. Không phụ thuộc vào giờ hệ thống hoặc state mutable ẩn trừ khi nghiệp vụ yêu cầu và đã mô hình hóa.
- **Routing key ổn định**, ví dụ event ID cho quarantine và order ID cho sink nghiệp vụ; xử lý đúng khi key thiếu.
- **Checkpoint và idempotency**: record được gửi đến nhánh quarantine/accept phải được ghi an toàn trước khi source offset được công nhận đã xử lý.
- **Tổng hợp metric theo outcome** để phát hiện worker nào có tỷ lệ UNKNOWN cao khác thường.

Cần chú ý join phân tán: một hàng không khớp ở thời điểm hiện tại có thể do bản tham chiếu chưa được đồng bộ tới worker, không nhất thiết do khóa nguồn sai. Phân biệt **missing field trong payload** với **lookup miss trong state/table tham chiếu**; hai lỗi thường cần xử lý khác nhau.

### Một bản ghi có thể đổi nhánh khi được sửa

Sự kiện ban đầu thiếu `riskApproved` nên vào `QUARANTINE`. Sau khi có bản vá đúng hợp đồng, nó có thể chuyển thành `ACCEPT`. Không nên đưa sự kiện mới có cùng ID vào sink dạng append-only mà không kiểm soát:

1. Định danh sự kiện và phiên bản sửa.
2. Ghi thay đổi trạng thái route (`QUARANTINE → ACCEPT`) vào log/audit.
3. Bảo đảm xử lý lại không cộng trùng vào aggregate.
4. Nếu kết quả trước đó đã được công bố, dùng upsert/retraction hoặc bản điều chỉnh.
5. Thực hiện checkpoint sau khi sự thay đổi đã được commit theo ngữ nghĩa hệ thống.

## 14. Quan sát và kiểm thử chính sách null/missing

Những metric nên có:

| Metric | Ý nghĩa |
|---|---|
| `records_seen_total` | Tổng bản ghi được nhận từ nguồn |
| `records_routed_total{outcome="accept/reject/quarantine"}` | Đếm bản ghi theo quyết định cuối cùng |
| `validation_failure_total{field,reason}` | Thống kê trường thiếu/null/sai kiểu/không hợp lệ |
| `business_reject_total{reason}` | Lý do loại theo nghiệp vụ khi dữ liệu đầy đủ |
| `quarantine_backlog`, `quarantine_oldest_age_seconds` | Theo dõi bản ghi chưa giải quyết |
| `retry_total`, `reprocessed_total` | Quan sát xử lý bổ sung/replay |
| `side_output_commit_failure_total` | Phát hiện lỗi ghi nhánh quarantine |
| `route_evaluation_latency_seconds` | Giám sát độ trễ đánh giá/định tuyến |
| `event_time_lag_seconds` | Độ trễ từ thời điểm phát sinh đến khi xử lý thành công |

Nhãn metric nên có cardinality thấp, ví dụ `field` từ danh sách schema và `reason` từ tập mã cố định. **Không gắn event ID, order ID, raw payload hoặc thông tin cá nhân vào nhãn metric**; sử dụng log/trace có kiểm soát để truy nguyên bản ghi cụ thể.

### Bảng trường hợp kiểm thử

| Trường hợp | Dữ liệu đầu vào | Kỳ vọng theo chính sách mẫu |
|---|---|---|
| Đủ trường và đạt điều kiện | VN, approved=true, amount=150 | ACCEPT |
| Boolean false hợp lệ | VN, approved=false, amount=150 | REJECT/RISK_NOT_APPROVED |
| Boolean explicit null | `riskApproved=null` | QUARANTINE/riskApproved_NULL |
| Thiếu khóa boolean | Không có `riskApproved` | QUARANTINE/riskApproved_MISSING |
| Chuỗi thay boolean | `riskApproved="true"` | QUARANTINE/riskApproved_INVALID_TYPE |
| Country explicit null | `country=null` | QUARANTINE/country_NULL |
| Country không hỗ trợ | `country="SG"`, các trường khác hợp lệ | REJECT/COUNTRY_NOT_SUPPORTED |
| Amount null | `amount=null` | QUARANTINE/amount_NULL |
| Amount bằng 0 | `amount=0`, các trường khác hợp lệ | REJECT/NON_POSITIVE_AMOUNT |
| Amount âm | `amount=-5` | QUARANTINE/amount_INVALID |
| ID rỗng | `orderId=""` | QUARANTINE/orderId_INVALID |
| Thiếu nhiều trường | Không có country và riskApproved | Quy tắc validation chọn lỗi đầu tiên theo thứ tự đã công bố |
| Toàn bộ bản ghi bị loại | 100 bản ghi không đạt business rule | Input=100, REJECT=100, không được báo input=0 |
| Replay từ checkpoint | Cùng event ID gửi lại | Không tạo double count hoặc ghi lặp ngoài hợp đồng |
| Nâng schema | Có bản ghi cũ thiếu field mới | Chính sách theo version, có thể backward compatible nếu quy định |
| Side output lỗi | Quarantine sink unavailable | Không báo đã xử lý thành công nếu chưa commit được |
| Cửa sổ đã chốt | Late event vừa bổ sung trường còn thiếu | Theo đúng chính sách đối soát/upsert/retraction |

Các phép kiểm chứng bao gồm: **đầu ra thực tế ở từng nhánh**, **reason code**, **số bản ghi đã nhận so với số bản ghi đã xử lý**, **trạng thái commit/checkpoint**, và **kết quả khi chạy lại**. Kiểm thử chỉ xác nhận Java không ném NPE là chưa đủ.

## 15. Những lỗi thiết kế thường gặp

1. **Gộp false với null và missing.** Đơn bị từ chối hợp lệ không giống đơn chưa được đánh giá.
2. **Dùng `row.get(field) == null` để phát hiện field thiếu.** `get` không phân biệt absent và explicit null với map cho phép null.
3. **Dùng `Boolean.TRUE.equals(value)` rồi không ghi lý do.** Tránh được NPE nhưng có thể âm thầm loại bản ghi không hợp lệ.
4. **Lấy `String.valueOf(null)` hoặc nối chuỗi tùy tiện.** Có thể tạo chuỗi literal `"null"` thay vì thể hiện trường dữ liệu thiếu.
5. **Coi rỗng, 0 và null là đồng nghĩa.** Dễ sai số liệu, đặc biệt với tiền và phép tổng hợp.
6. **Đặt default trước khi xác định ngữ nghĩa PATCH hoặc schema.** Có thể biến “không thay đổi” thành “xóa” hoặc ngược lại.
7. **Chỉ có một nhánh `filter(false)` cho mọi dữ liệu không đạt.** Bỏ sót lỗi chất lượng và không còn cơ hội xử lý bù.
8. **Bỏ qua lỗi của sink quarantine.** Đã route nhưng chưa commit không có nghĩa là đã xử lý an toàn.
9. **Không version policy trong phân tán.** Hai worker có thể đưa cùng bản ghi vào hai nhánh khác nhau.
10. **Chờ bổ sung dữ liệu không có timeout/TTL.** State tăng mãi và cản trở watermark hoặc checkpoint.
11. **Cộng lại bản ghi sau khi sửa mà không idempotency.** Làm tăng gấp đôi doanh thu.
12. **Chuyển UNKNOWN thành TRUE để “không bỏ sót”.** Có thể cho qua dữ liệu chưa đủ điều kiện nghiệp vụ.

## 16. Checklist chốt hợp đồng lọc và định tuyến

- [ ] Đã liệt kê trường required, optional, nullable, kiểu, format, enum và phiên bản schema.
- [ ] Đã quy định riêng cho **absent**, **explicit null**, **giá trị rỗng**, **sai kiểu**, **giá trị mặc định** và **giá trị hợp lệ**.
- [ ] Có cách biểu diễn điều kiện `TRUE/FALSE/UNKNOWN` hoặc validation outcome tương đương, không gộp âm thầm.
- [ ] Đã xác định thứ tự ưu tiên validation so với business rule và khi có nhiều lỗi.
- [ ] Có các nhánh ACCEPT, REJECT, QUARANTINE (hoặc tên phù hợp) và reason code ổn định.
- [ ] Bản ghi lỗi giữ ID nguồn, schema version, timestamp và dữ liệu đủ để sửa/replay.
- [ ] Đã xác định trường nào được default có chủ đích và trường nào phải fail/quarantine.
- [ ] Với batch, có đối soát tổng bản ghi và điều kiện hoàn tất cả nhánh phụ.
- [ ] Với streaming, có timeout/state TTL, handling dữ liệu đến muộn, backpressure và retry.
- [ ] Với phân tán, policy đồng nhất giữa worker, checkpoint sau khi commit và sink có khả năng idempotency.
- [ ] Đã có metric và kiểm thử cho missing/null/false/zero/sai kiểu, nhiều lỗi, replay và hỏng side output.

**Ghi nhớ:** Lọc và định tuyến chính xác đòi hỏi phân biệt ba tình huống: **điều kiện đúng**, **điều kiện sai với dữ liệu hợp lệ**, và **chưa thể quyết định vì dữ liệu thiếu, null hoặc không hợp lệ**. Trong DATA_PROCESSING, cách lựa chọn nhánh và ghi nhận lý do quan trọng không kém bản thân biểu thức `filter`. Một chính sách nhất quán giúp pipeline Java, batch, streaming và xử lý phân tán giữ được tính đúng đắn và khả năng kiểm chứng kết quả.
