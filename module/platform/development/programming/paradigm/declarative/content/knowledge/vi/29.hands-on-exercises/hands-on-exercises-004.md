# Mô hình hóa chính sách nghiệp vụ bằng dữ liệu và bộ đánh giá quy tắc

## Mục tiêu thực hành

Trong ứng dụng, chính sách nghiệp vụ thường xuất hiện dưới dạng nhiều nhánh `if`, `switch` hoặc điều kiện lặp lại ở các service. Khi chính sách thay đổi thường xuyên, cách viết này khiến việc rà soát, kiểm thử và truy vết quyết định trở nên khó khăn. Ta có thể biểu diễn chính sách dưới dạng dữ liệu có cấu trúc, sau đó dùng một bộ đánh giá quy tắc (rule evaluator) để diễn giải dữ liệu đó thành quyết định.

Bài thực hành sử dụng chính sách phí giao hàng để xây dựng một luồng hoàn chỉnh: xác định dữ kiện, mô hình hóa điều kiện, lưu quy tắc, đánh giá theo ngữ nghĩa xác định, giải thích kết quả và áp dụng quyết định qua lớp điều phối.

Sau bài học, bạn có thể:

- Tách dữ kiện, điều kiện, quy tắc và kết quả quyết định thành các khái niệm có kiểu rõ ràng.
- Chuyển chính sách đang nằm trong mã điều khiển thành tài liệu dữ liệu có schema và phiên bản.
- Xây dựng bộ đánh giá quy tắc xác định, có thứ tự và có thể kiểm thử.
- Xử lý trường hợp nhiều quy tắc cùng khớp, không có quy tắc khớp hoặc dữ kiện không đầy đủ.
- Giữ tác dụng phụ ở lớp thực thi và ghi lại lý do của mỗi quyết định.

## 1. Bài toán: chính sách phí giao hàng nằm trong mã

Giả sử cửa hàng có chính sách như sau:

- Khách hàng hạng GOLD có đơn từ 500.000 VND được miễn phí giao hàng.
- Đơn hàng từ 300.000 VND có phí giao hàng 5.000 VND.
- Đơn hàng từ 100.000 VND có phí giao hàng 10.000 VND.
- Các đơn còn lại có phí giao hàng 30.000 VND.

Một cách triển khai ban đầu có thể viết trực tiếp:

```java
ShippingDecision calculateShipping(Customer customer, Order order) {
    if (customer.tier() == CustomerTier.GOLD
            && order.subtotal().compareTo(new BigDecimal("500000")) >= 0) {
        return new ShippingDecision(BigDecimal.ZERO, "GOLD_FREE");
    }

    if (order.subtotal().compareTo(new BigDecimal("300000")) >= 0) {
        return new ShippingDecision(new BigDecimal("5000"), "LARGE_ORDER");
    }

    if (order.subtotal().compareTo(new BigDecimal("100000")) >= 0) {
        return new ShippingDecision(new BigDecimal("10000"), "REGULAR_ORDER");
    }

    return new ShippingDecision(new BigDecimal("30000"), "DEFAULT");
}
```

Đoạn mã ngắn và có thể phù hợp khi chính sách rất ổn định. Tuy nhiên, nếu mỗi kênh bán hàng có một bộ ngưỡng riêng, hoặc nhân viên nghiệp vụ cần đề xuất thay đổi chính sách mà không sửa mã ứng dụng, các nhánh điều kiện sẽ nhanh chóng trở nên khó quản lý. Việc kiểm tra một quyết định cũng đòi hỏi người đọc phải lần theo mã nguồn và xác định đúng phiên bản đã chạy.

Ta sẽ chuyển các điều kiện và kết quả thành dữ liệu. Bộ đánh giá chỉ đọc dữ kiện và quy tắc để trả về quyết định; service điều phối vẫn chịu trách nhiệm lưu đơn hàng và thực hiện các thao tác bên ngoài.

## 2. Xác định mô hình dữ liệu của chính sách

Trước khi chọn YAML, JSON hay một bảng dữ liệu, hãy xác định các khái niệm nghiệp vụ. Một mô hình tối thiểu thường có:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Policy | Một chính sách có phạm vi và phiên bản | `SHIPPING_FEE`, phiên bản 3 |
| Fact | Dữ kiện đầu vào tại thời điểm đánh giá | Hạng khách hàng, tổng tiền hàng |
| Condition | Điều kiện kiểm tra trên fact | `tier = GOLD`, `subtotal >= 500000` |
| Rule | Tập điều kiện và kết quả khi điều kiện khớp | Quy tắc miễn phí cho khách GOLD |
| Priority | Thứ tự ưu tiên khi nhiều rule cùng khớp | 100 được xét trước 80 |
| Decision | Kết quả nghiệp vụ được tính ra | Phí giao hàng bằng 0 |
| Reason code | Mã giải thích ngắn gọn cho kết quả | `GOLD_FREE` |

Hãy phân biệt **decision** với **action**. Decision là kết quả đánh giá, ví dụ phí giao hàng được tính là 0 VND. Action là thao tác làm thay đổi hệ thống, ví dụ lưu phí vào đơn hàng, phát sự kiện hoặc gửi thông báo. Tài liệu chính sách nên tạo ra decision; lớp thực thi được cấp quyền mới quyết định action nào được phép chạy.

### 2.1. Biểu diễn quy tắc bằng YAML

Ví dụ dưới đây mô tả cùng chính sách. `FIRST_MATCH` có nghĩa là xét quy tắc theo thứ tự ưu tiên giảm dần và dùng kết quả của quy tắc đầu tiên khớp:

```yaml
policy:
  id: SHIPPING_FEE
  version: 3
  currency: VND
  effectiveFrom: "2026-12-01T00:00:00Z"
  combination: FIRST_MATCH

  rules:
    - id: GOLD_FREE
      priority: 100
      when:
        all:
          - fact: customer.tier
            operator: EQ
            value: GOLD
          - fact: order.subtotal
            operator: GTE
            value: 500000
      then:
        shippingFee: 0
        reasonCode: GOLD_FREE

    - id: LARGE_ORDER
      priority: 80
      when:
        all:
          - fact: order.subtotal
            operator: GTE
            value: 300000
      then:
        shippingFee: 5000
        reasonCode: LARGE_ORDER

    - id: REGULAR_ORDER
      priority: 50
      when:
        all:
          - fact: order.subtotal
            operator: GTE
            value: 100000
      then:
        shippingFee: 10000
        reasonCode: REGULAR_ORDER

  default:
    shippingFee: 30000
    reasonCode: DEFAULT
```

Tài liệu này chứa dữ liệu và cấu trúc điều kiện. Các giá trị `EQ`, `GTE` và `GOLD_FREE` là ký hiệu thuộc tập đã được ứng dụng định nghĩa. Chúng không phải tên class hoặc đoạn mã Java được nạp rồi thực thi tùy ý.

### 2.2. Kiểm tra kết quả theo các trường hợp mẫu

Với chính sách trên, ta có thể lập bảng tình huống trước khi viết evaluator:

| Hạng khách hàng | Tổng tiền hàng | Quy tắc được chọn | Phí giao hàng |
|---|---:|---|---:|
| GOLD | 550.000 VND | `GOLD_FREE` | 0 VND |
| STANDARD | 350.000 VND | `LARGE_ORDER` | 5.000 VND |
| GOLD | 150.000 VND | `REGULAR_ORDER` | 10.000 VND |
| STANDARD | 80.000 VND | `DEFAULT` | 30.000 VND |

Bảng này vừa là ví dụ nghiệp vụ vừa là bộ test case ban đầu. Nó giúp phát hiện sớm lỗi về ngưỡng, thứ tự và giá trị mặc định.

## 3. Xây dựng fact và điều kiện có kiểu

Không nên để evaluator nhận một `Map<String, Object>` tùy ý rồi tự đoán kiểu dữ liệu. Hãy xác định hợp đồng đầu vào trước. Ví dụ với Java 17:

```java
enum CustomerTier {
    STANDARD, GOLD
}

record OrderFacts(
    String orderId,
    CustomerTier customerTier,
    BigDecimal subtotal,
    String currency
) {}
```

`OrderFacts` là snapshot dữ kiện được tạo tại một thời điểm xác định. Trước khi đánh giá, service phải xác thực rằng đơn hàng và khách hàng thuộc cùng phạm vi, tiền tệ được hỗ trợ, tổng tiền không âm và các trường bắt buộc đã có giá trị. Không nên để evaluator tự truy vấn cơ sở dữ liệu hoặc gọi API để bổ sung dữ kiện vì điều đó làm kết quả phụ thuộc vào thời điểm và trạng thái bên ngoài.

Ta có thể biểu diễn điều kiện bằng một kiểu dữ liệu đóng:

```java
sealed interface Condition
    permits TierIs, SubtotalAtLeast {}

record TierIs(CustomerTier expected) implements Condition {}

record SubtotalAtLeast(BigDecimal threshold) implements Condition {}
```

Mỗi loại điều kiện có kiểu giá trị riêng. Bộ nạp policy chuyển tài liệu YAML đã được kiểm tra thành các đối tượng này. Nếu YAML chứa `GTE` cho một trường dạng ngày hoặc chứa `GOLD` cho một trường số, policy phải bị từ chối ở bước kiểm tra ngữ nghĩa.

Hàm đánh giá một điều kiện có thể viết như sau:

```java
final class ConditionMatcher {
    static boolean matches(Condition condition, OrderFacts facts) {
        if (condition instanceof TierIs tierIs) {
            return facts.customerTier() == tierIs.expected();
        }

        if (condition instanceof SubtotalAtLeast amount) {
            return facts.subtotal().compareTo(amount.threshold()) >= 0;
        }

        throw new IllegalArgumentException("Unsupported condition type");
    }
}
```

Với tiền tệ, dùng `BigDecimal` và `compareTo` thay cho `double` để tránh sai số nhị phân khi so sánh giá trị tiền. Đơn vị tiền tệ cũng phải được xác thực trước khi so sánh; không thể lấy ngưỡng VND áp dụng trực tiếp cho một đơn hàng bằng USD.

## 4. Xây dựng rule và bộ đánh giá

Một rule kết hợp danh sách điều kiện, mức ưu tiên và decision. Với ví dụ này, tất cả điều kiện trong `all` phải đúng:

```java
record ShippingDecision(BigDecimal fee, String reasonCode) {}

record Rule(
    String id,
    int priority,
    List<Condition> all,
    ShippingDecision decision
) {
    Rule {
        all = List.copyOf(all);
    }

    boolean matches(OrderFacts facts) {
        return all.stream()
            .allMatch(condition -> ConditionMatcher.matches(condition, facts));
    }
}
```

Policy giữ danh sách rule đã được sắp xếp và decision mặc định:

```java
record Policy(
    String id,
    int version,
    List<Rule> rules,
    ShippingDecision fallback
) {
    Policy {
        rules = rules.stream()
            .sorted(Comparator.comparingInt(Rule::priority).reversed())
            .toList();
    }
}

record DecisionResult(
    String policyId,
    int policyVersion,
    String matchedRuleId,
    ShippingDecision decision
) {}
```

Trong bước nạp policy, hãy từ chối các rule trùng `id` hoặc trùng `priority` nếu chiến lược `FIRST_MATCH` yêu cầu ưu tiên duy nhất. Việc sắp xếp được thực hiện một lần khi nạp policy, không cần lặp lại ở mỗi lần đánh giá.

Evaluator chọn rule đầu tiên khớp và trả về thông tin truy vết:

```java
DecisionResult evaluate(Policy policy, OrderFacts facts) {
    for (Rule rule : policy.rules()) {
        if (rule.matches(facts)) {
            return new DecisionResult(
                policy.id(),
                policy.version(),
                rule.id(),
                rule.decision()
            );
        }
    }

    return new DecisionResult(
        policy.id(),
        policy.version(),
        "DEFAULT",
        policy.fallback()
    );
}
```

Đoạn mã tập trung vào việc đánh giá. Nó không cập nhật đơn hàng, gửi thông điệp hay ghi log ra hệ thống bên ngoài. Cùng một policy và cùng một snapshot facts sẽ cho cùng một decision, miễn là ngữ nghĩa của evaluator không phụ thuộc trạng thái ngoài hoặc thời gian hiện tại.

## 5. Quy định rõ ngữ nghĩa của bộ đánh giá

Một rule engine chỉ hữu ích khi mọi người hiểu thống nhất cách nó xử lý các trường hợp khác nhau. Cần mô tả rõ ít nhất các điểm sau.

### 5.1. Kết hợp điều kiện

- `all`: mọi điều kiện con phải đúng (AND).
- `any`: ít nhất một điều kiện con phải đúng (OR).
- `not`: điều kiện con không được đúng (NOT).

Nếu hỗ trợ cấu trúc lồng nhau, hãy giới hạn độ sâu và số lượng node để tránh policy quá lớn hoặc tiêu tốn tài nguyên bất thường. Cần quy định rõ cách xử lý nhóm rỗng; ví dụ `all` rỗng có thể bị từ chối khi kiểm tra policy thay vì tự hiểu là luôn đúng.

### 5.2. Nhiều rule cùng khớp

Có một số chiến lược thường gặp:

| Chiến lược | Cách xử lý | Phù hợp khi |
|---|---|---|
| `FIRST_MATCH` | Chọn rule đầu tiên theo thứ tự ưu tiên | Các rule có thứ tự ưu tiên rõ ràng |
| `UNIQUE_MATCH` | Yêu cầu đúng một rule khớp; nhiều hơn một là lỗi cấu hình | Các điều kiện cần loại trừ lẫn nhau |
| `COLLECT` | Thu thập mọi kết quả khớp rồi áp dụng quy tắc tổng hợp | Các rule đóng góp những phần độc lập, có thể kết hợp |

Không được ngầm chọn một chiến lược chỉ vì vòng lặp hiện tại tình cờ trả về kết quả mong muốn. Chiến lược phải là một phần của schema và hợp đồng policy. Nếu dùng `COLLECT`, cần quy định cách cộng, lấy mức lớn nhất, xử lý kết quả mâu thuẫn và giới hạn số kết quả.

### 5.3. Không có rule khớp và dữ kiện không đầy đủ

Policy cần có decision mặc định hoặc quy định rõ rằng không có kết quả là lỗi nghiệp vụ. Không nên tự động coi dữ kiện bị thiếu là `false` trong mọi trường hợp. Ví dụ, không biết hạng khách hàng vì dịch vụ hồ sơ lỗi khác với việc khách hàng có hạng STANDARD.

Hãy phân biệt ba trạng thái: điều kiện đúng, điều kiện sai và không thể đánh giá. Với dữ kiện bắt buộc bị thiếu, ứng dụng có thể từ chối đánh giá và yêu cầu bổ sung dữ liệu. Với dữ kiện tùy chọn, schema có thể quy định giá trị mặc định hoặc toán tử kiểm tra rỗng. Cách xử lý phải nhất quán và được kiểm thử.

### 5.4. Thời gian và tính xác định

Nếu policy phụ thuộc ngày hiệu lực, giờ địa phương hoặc thời điểm đặt hàng, hãy đưa thời điểm đó vào facts thay vì gọi `now()` bên trong điều kiện. Chỉ dùng một mốc thời gian đã chuẩn hóa, có múi giờ rõ ràng. Cần xác định policy được chọn theo thời điểm tạo đơn, thời điểm thanh toán hay thời điểm đánh giá lại.

## 6. Đưa evaluator vào luồng xử lý ứng dụng

Một luồng thực tế có thể được chia thành các bước sau:

1. Nhận yêu cầu tính phí giao hàng.
2. Nạp đơn hàng và thông tin khách hàng, kiểm tra quyền truy cập và phạm vi tenant.
3. Tạo snapshot `OrderFacts` bất biến từ dữ liệu đã xác thực.
4. Chọn policy đúng theo thị trường, kênh bán hàng và thời điểm hiệu lực.
5. Đánh giá policy và nhận `DecisionResult`.
6. Ghi decision cùng mã policy, phiên bản và rule đã khớp.
7. Áp dụng kết quả qua service hoặc adapter có quyền cập nhật đơn hàng.

```mermaid
flowchart TD
    A[Yêu cầu tính phí] --> B[Kiểm tra quyền và dữ kiện]
    B --> C[Tạo snapshot facts]
    C --> D[Chọn policy đã xác thực]
    D --> E[Rule evaluator]
    E --> F[Decision và rule đã khớp]
    F --> G[Lưu quyết định và audit]
    G --> H[Service thực thi]
    H --> I[Cập nhật đơn hàng hoặc phát sự kiện]
```

Nếu cần cập nhật cơ sở dữ liệu và phát sự kiện, có thể ghi thay đổi cùng một bản ghi outbox trong một transaction. Một tiến trình riêng phát thông điệp sau khi transaction commit. Cách này giúp xử lý trường hợp ứng dụng dừng sau khi lưu decision nhưng trước khi gửi thông điệp. Thao tác phát lại cần có định danh ổn định để bên nhận có thể xử lý idempotent.

Ví dụ, kết quả `GOLD_FREE` có thể được lưu thành `shippingFee = 0` cùng `policyId`, `policyVersion` và `matchedRuleId`. Một adapter cập nhật đơn hàng dựa trên decision đó. Policy không chứa lệnh SQL, URL, tên class hay đoạn mã gọi cổng thanh toán.

## 7. Kiểm tra và bảo vệ policy trước khi kích hoạt

Không nên đưa trực tiếp một file YAML bất kỳ vào production. Hãy xây dựng pipeline kiểm tra trước khi policy được đánh giá:

| Lớp kiểm tra | Nội dung cần xác nhận | Ví dụ lỗi |
|---|---|---|
| Cú pháp | Tài liệu đúng định dạng, không có khóa trùng hoặc cấu trúc sai | Thiếu dấu `:` hoặc trường `rules` không phải danh sách |
| Schema | Trường bắt buộc, kiểu dữ liệu, enum và phiên bản schema hợp lệ | `priority` là chuỗi tùy ý |
| Ngữ nghĩa | Fact, operator và kiểu giá trị tương thích | So sánh `order.subtotal` bằng một ngày tháng |
| Nghiệp vụ | Ngưỡng, miền giá trị và decision nằm trong giới hạn được phép | Phí giao hàng âm |
| Xung đột | Phát hiện rule trùng, ưu tiên trùng hoặc vùng điều kiện chồng lấn đáng ngờ | Hai rule cùng mức ưu tiên có thể trả kết quả khác nhau |
| Phạm vi | Policy thuộc đúng tenant, thị trường và khoảng hiệu lực | Policy của thị trường A được áp dụng cho thị trường B |
| Phê duyệt | Người tạo, người duyệt và phiên bản được ghi nhận | Policy chưa được duyệt đã được kích hoạt |

Schema nên định nghĩa danh sách fact và operator được phép. Ví dụ, `customer.tier` chỉ chấp nhận `EQ` với một giá trị `CustomerTier`; `order.subtotal` có thể chấp nhận `GTE`, `GT`, `LTE`, `LT` với số tiền không âm. Nếu thêm fact hoặc operator mới, phải cập nhật schema, evaluator và test tương ứng.

Đối với policy do người dùng hoặc hệ thống ngoài cung cấp, hãy coi nội dung đó là dữ liệu không đáng tin cậy. Không dùng `eval`, reflection tùy ý, tên class trong YAML hoặc script tự do để thực thi policy. Tập action và decision phải được giới hạn bằng enum hoặc schema do ứng dụng quản lý. Giới hạn số rule, số điều kiện, độ sâu cấu trúc và thời gian đánh giá để tránh tiêu tốn tài nguyên quá mức.

## 8. Kiểm thử bộ đánh giá và chính sách

Hãy tách kiểm thử thành nhiều lớp để biết lỗi xuất phát từ dữ liệu, evaluator hay phần thực thi.

### 8.1. Kiểm thử từng điều kiện

Với `SubtotalAtLeast(300000)`, cần kiểm tra:

- 299.999 VND: không khớp.
- 300.000 VND: khớp vì toán tử là `>=`.
- 300.001 VND: khớp.
- Giá trị âm hoặc null: bị từ chối ở bước xác thực facts.

Với `TierIs(GOLD)`, kiểm tra cả GOLD, STANDARD và dữ liệu hạng khách hàng không hợp lệ. Các test này xác nhận ý nghĩa của operator và kiểu dữ liệu.

### 8.2. Kiểm thử toàn bộ bảng quyết định

Tạo test theo các tình huống ở mục 2.2. Mỗi test xác nhận cả phí giao hàng lẫn `matchedRuleId`. Chỉ kiểm tra số tiền là chưa đủ vì hai rule khác nhau có thể tình cờ trả cùng một số tiền nhưng mang ý nghĩa nghiệp vụ và thời hạn khác nhau.

### 8.3. Kiểm thử ưu tiên và xung đột

Tạo facts thỏa nhiều rule, ví dụ khách GOLD có subtotal 550.000 VND. Kết quả phải là `GOLD_FREE` theo `FIRST_MATCH`. Thử nạp policy có hai rule trùng priority để xác nhận validator từ chối. Với `UNIQUE_MATCH`, kiểm tra cả trường hợp không có rule, đúng một rule và nhiều rule cùng khớp.

### 8.4. Kiểm thử tính xác định và dữ kiện biên

Đánh giá nhiều lần với cùng policy version và cùng facts phải trả cùng kết quả. Thử các thời điểm ngay trước, đúng tại và ngay sau thời điểm policy bắt đầu có hiệu lực. Kiểm tra tiền tệ không khớp, dữ kiện thiếu, rule mặc định và các giá trị ở biên.

### 8.5. Kiểm thử adapter riêng

Evaluator có thể đúng nhưng ứng dụng vẫn sai nếu adapter lưu nhầm phí hoặc phát sự kiện nhiều lần. Kiểm tra transaction, outbox, idempotency key và cách xử lý khi tiến trình dừng giữa chừng. Không đặt các thao tác này trong unit test của hàm `matches`; chúng thuộc kiểm thử tích hợp của lớp thực thi.

## 9. Theo dõi quyết định và quản lý phiên bản

Mỗi quyết định nên có đủ thông tin để giải thích và tái dựng trong phạm vi chính sách lưu trữ dữ liệu cho phép:

- `policyId` và `policyVersion` đã được dùng.
- `matchedRuleId` hoặc mã `DEFAULT`.
- Kết quả decision và reason code.
- Thời điểm đánh giá, mã phiên bản evaluator và mã tương quan của yêu cầu.
- Tham chiếu tới snapshot facts hoặc hash của snapshot nếu cần đối chiếu.

Không ghi tràn lan dữ liệu cá nhân hoặc thông tin nhạy cảm vào log. Chỉ lưu các fact thực sự cần cho audit, áp dụng thời hạn lưu trữ và phân quyền truy cập phù hợp. Nếu cần tái dựng quyết định, phải bảo đảm phiên bản policy cũ và ngữ nghĩa evaluator tương ứng vẫn có thể tra cứu.

Policy đã phát hành nên được quản lý theo phiên bản bất biến. Khi thay đổi ngưỡng từ 500.000 thành 600.000 VND, tạo phiên bản mới, chạy validation và test, phê duyệt rồi mới kích hoạt. Không chỉnh sửa âm thầm phiên bản đã dùng cho các quyết định cũ.

Trước khi chuyển toàn bộ traffic sang policy mới, có thể chạy shadow evaluation: đánh giá policy mới song song với policy đang hoạt động nhưng chỉ dùng kết quả cũ để thực thi. So sánh rule được chọn và decision để tìm khác biệt. Sau khi hiểu các khác biệt, triển khai theo tỷ lệ nhỏ và theo dõi tỷ lệ không khớp, thời gian đánh giá, số lần kích hoạt từng rule và tỷ lệ lỗi.

## 10. Khi nào nên dùng decision table hoặc rule engine?

Không phải mọi chính sách đều cần một nền tảng rule engine chuyên dụng.

| Cách tiếp cận | Nên dùng khi | Điểm cần cân nhắc |
|---|---|---|
| Hàm thuần trong mã | Chính sách ít thay đổi, ít nhánh và chỉ do nhóm phát triển quản lý | Thay đổi thường cần phát hành ứng dụng |
| Bảng quyết định hoặc cấu hình có schema | Điều kiện và kết quả đơn giản, người nghiệp vụ cần xem hoặc đề xuất dữ liệu | Cần validator, phiên bản, quyền sửa và quy tắc ưu tiên rõ |
| Rule engine chuyên dụng | Nhiều luật tương tác, cần suy diễn, quản lý agenda hoặc cơ chế xung đột phức tạp | Tốn chi phí học, vận hành, quan sát và kiểm thử ngữ nghĩa engine |
| DSL có kiểm soát | Cần ngôn ngữ miền riêng với biểu thức hoặc cấu trúc phong phú | Cần parser, type checker, giới hạn capability và quản lý phiên bản ngữ pháp |

Với chính sách phí giao hàng trong bài này, một bảng dữ liệu có schema và evaluator nhỏ là đủ. Nếu chuyển sang bài toán xét duyệt tín dụng với hàng trăm quy tắc phụ thuộc lẫn nhau, khả năng giải thích, suy diễn và quản lý xung đột có thể khiến rule engine chuyên dụng trở nên phù hợp hơn. Quyết định chọn công cụ nên dựa trên độ phức tạp và yêu cầu vận hành thực tế.

## 11. Quy trình thực hành để chuyển một chính sách hiện có

Hãy áp dụng quy trình sau cho một chính sách trong ứng dụng:

1. **Thu thập ví dụ:** ghi lại các đầu vào và kết quả hiện tại, bao gồm trường hợp biên và ngoại lệ.
2. **Tách facts:** xác định dữ kiện nào được dùng để ra quyết định, nguồn dữ liệu và thời điểm chụp snapshot.
3. **Đặt tên rule:** chuyển từng nhánh nghiệp vụ thành rule có mã, điều kiện và decision rõ ràng.
4. **Chọn ngữ nghĩa:** quy định `all`, `any`, thứ tự ưu tiên, chiến lược khi nhiều rule khớp và giá trị mặc định.
5. **Định nghĩa schema:** khai báo kiểu fact, operator, kiểu giá trị, phạm vi và phiên bản policy.
6. **Viết evaluator thuần:** chuyển policy thành mô hình có kiểu, đánh giá và trả về decision kèm rule đã khớp.
7. **Tách phần thực thi:** lưu decision và gọi adapter qua service; quản lý transaction, outbox và idempotency ở đây.
8. **Đối chiếu hành vi:** chạy bộ test chung cho mã cũ và evaluator mới; giải thích mọi khác biệt trước khi chuyển traffic.
9. **Phát hành có kiểm soát:** phê duyệt phiên bản mới, chạy shadow hoặc rollout từng phần và theo dõi số liệu.

## 12. Bài tập vận dụng

Một hệ thống xét duyệt đơn hoàn tiền đang có nhiều nhánh điều kiện trong service. Chính sách dự kiến gồm:

- Đơn còn trong thời hạn hoàn tiền và chưa được hoàn trước đó mới đủ điều kiện.
- Đơn có giá trị từ 2.000.000 VND cần kiểm tra thủ công.
- Đơn dưới ngưỡng đó có thể được tự động chấp thuận nếu sản phẩm thuộc nhóm được phép hoàn.
- Nếu thiếu dữ kiện về trạng thái giao hàng, hệ thống phải yêu cầu bổ sung dữ liệu thay vì tự động từ chối.

Hãy thiết kế một policy dữ liệu và mô tả bộ đánh giá cho tình huống này. Bài làm cần thể hiện:

1. Các fact cần có, kiểu dữ liệu và nguồn của từng fact.
2. Các rule, priority, decision và reason code.
3. Cách phân biệt `false` với dữ kiện chưa biết hoặc chưa được nạp.
4. Chiến lược xử lý khi nhiều rule cùng khớp và khi không có rule khớp.
5. Những thao tác nào thuộc evaluator và những thao tác nào thuộc service/adapter.
6. Bộ test bao gồm thời hạn biên, đơn đã hoàn trước đó, ngưỡng 2.000.000 VND, sản phẩm không được phép hoàn và dữ kiện giao hàng bị thiếu.
7. Cách lưu phiên bản policy và giải thích quyết định khi có khiếu nại.

Một thiết kế tốt cho phép người đọc xác định policy nào đã tạo ra quyết định, rule nào đã khớp và dữ kiện nào được dùng. Bộ đánh giá giữ ngữ nghĩa ổn định; lớp thực thi chịu trách nhiệm áp dụng quyết định an toàn và có thể truy vết.
