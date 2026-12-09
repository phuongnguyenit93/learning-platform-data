# Thiết kế điểm mở rộng có hợp đồng thay vì chèn mã thực thi tùy ý

Một hệ thống thường cần cho phép từng dự án hoặc từng khách hàng thay đổi một phần hành vi: cách tính phí, quy tắc phân loại, chính sách giao hàng, cách xác thực hoặc cách chuyển đổi dữ liệu. Nếu mọi thay đổi đều phải sửa mã lõi, hệ thống khó tái sử dụng. Nhưng nếu cho phép người dùng chèn bất kỳ đoạn mã nào vào cấu hình, hệ thống sẽ khó kiểm soát kiểu dữ liệu, lỗi, tác dụng phụ, bảo mật và khả năng tương thích.

Một hướng thiết kế cân bằng là tạo **điểm mở rộng có hợp đồng** (*contract-based extension point*). Hệ thống lõi công bố một giao diện hoặc schema rõ ràng: extension nhận loại đầu vào nào, phải trả loại kết quả nào, được phép thực hiện tác dụng phụ gì, báo lỗi ra sao và tuân thủ những giới hạn vận hành nào. Cấu hình khai báo chọn một extension đã được đăng ký và cung cấp tham số hợp lệ cho nó.

Như vậy, cấu hình mô tả **muốn dùng chính sách nào và với tham số nào**; phần triển khai có kiểu thực hiện chính sách theo hợp đồng. Engine hoặc framework kết nối hai phần, kiểm tra cấu hình và điều phối vòng đời. Đây là cách mở rộng theo hướng khai báo: thay đổi hành vi trong phạm vi được thiết kế mà không biến file cấu hình thành một chương trình tùy ý.

## 1. Điểm mở rộng là ranh giới giữa hệ thống lõi và hành vi có thể thay thế

Giả sử một ứng dụng thương mại điện tử có quy trình tính giá. Hệ thống lõi biết cách tải giỏ hàng, tính tổng, lưu đơn và phát sự kiện. Mỗi cửa hàng có thể áp dụng chính sách giảm giá khác nhau.

Một thiết kế đóng cứng có thể viết trực tiếp mọi chính sách trong một method:

```java
Money calculateDiscount(Cart cart, Store store) {
    if (store.isPremium()) {
        // premium calculation
    } else if (store.isSeasonalCampaign()) {
        // seasonal calculation
    } else {
        // default calculation
    }
}
```

Khi có chính sách mới, method trung tâm tiếp tục phình to và phải phát hành lại hệ thống lõi.

Điểm mở rộng tách phần thay đổi ra thành một hợp đồng:

```text
Core application
      |
      | provides PricingContext
      v
DiscountPolicy contract
      |
      +---- VolumeDiscountPolicy
      |
      +---- SeasonalDiscountPolicy
      |
      +---- NoDiscountPolicy
```

Hệ thống lõi chỉ phụ thuộc vào `DiscountPolicy`. Từng implementation chịu trách nhiệm một chính sách cụ thể. Cấu hình chọn chính sách cần dùng.

### 1.1. Điểm mở rộng không phải là một vị trí để chạy bất kỳ mã nào

Một extension point tốt giới hạn điều mà phần mở rộng có thể làm và làm rõ cách hệ thống đánh giá kết quả. Ví dụ, chính sách giảm giá có thể nhận một snapshot giỏ hàng và trả về quyết định giảm giá. Nó không cần được cấp quyền ghi trực tiếp vào database, đọc file tùy ý hoặc gọi mọi dịch vụ bên ngoài.

Nếu extension cần thực hiện hành động, hãy cung cấp capability hoặc service interface cụ thể cho hành động đó. Quyền được cấp theo nhu cầu giúp dễ kiểm soát và kiểm thử hơn một đối tượng tổng quát có quyền truy cập toàn bộ ứng dụng.

### 1.2. Một hợp đồng có nhiều phần

Hợp đồng extension không chỉ là chữ ký method. Nó thường bao gồm:

- Kiểu và ý nghĩa của đầu vào.
- Kiểu, invariant và ý nghĩa của đầu ra.
- Preconditions và postconditions.
- Lỗi có thể phát sinh và cách phân loại lỗi.
- Tác dụng phụ được phép.
- Quy tắc thứ tự, tính lặp lại và idempotency nếu có.
- Vòng đời, concurrency và giới hạn thời gian/tài nguyên.
- Phiên bản API, schema cấu hình và quy tắc tương thích.
- Cách ghi log, metric, trace và xử lý khi extension không khả dụng.

Nếu các phần này không được nói rõ, hai implementation có thể cùng biên dịch nhưng tạo ra hành vi rất khác nhau.

## 2. Bắt đầu từ hợp đồng kiểu rõ ràng

Ví dụ một extension tính chiết khấu:

```java
public interface DiscountPolicy {
    DiscountDecision evaluate(PricingContext context);
}
```

Đầu vào và đầu ra có thể được mô hình hóa bằng immutable record:

```java
public record PricingContext(
    String storeId,
    CustomerTier customerTier,
    List<PricingLine> lines,
    Money subtotal,
    Instant evaluatedAt
) {}

public record DiscountDecision(
    Money discount,
    String reasonCode
) {}
```

Chữ ký method cho biết extension nhận `PricingContext` và trả `DiscountDecision`. Record làm rõ hình dạng dữ liệu. Nhưng cần đặc tả thêm các invariant, chẳng hạn:

- `subtotal` và `discount` phải dùng cùng currency.
- Discount không âm.
- Discount không vượt subtotal.
- `reasonCode` thuộc tập mã đã công bố.
- `evaluatedAt` là thời điểm hệ thống xác định chính sách áp dụng.

Nếu extension không thể đưa ra quyết định, hợp đồng cần quy định rõ trả về quyết định không giảm giá, kết quả từ chối hay lỗi. Không nên để mỗi implementation tự chọn một cách không tương thích.

### 2.1. Tránh `Object` hoặc `Map<String, Object>` làm hợp đồng chính

Một interface như sau rất linh hoạt nhưng khó kiểm tra:

```java
public interface Extension {
    Object execute(Map<String, Object> input);
}
```

Người gọi không biết key nào bắt buộc, kiểu nào được phép, kết quả có hình dạng ra sao hoặc lỗi nào có thể xảy ra. Nhiều lỗi chỉ xuất hiện khi chạy.

Hãy dùng kiểu cụ thể hoặc một hierarchy có chủ đích. Nếu extension thật sự cần dữ liệu mở rộng, có thể thêm một trường metadata có schema, nhưng đừng biến toàn bộ hợp đồng thành túi giá trị không kiểu.

### 2.2. Đầu vào nên là snapshot có ý nghĩa

Tránh đưa trực tiếp entity mutable hoặc persistence session vào extension. Extension có thể sửa entity hoặc giữ tham chiếu rồi thay đổi dữ liệu sau khi method kết thúc.

Snapshot bất biến giúp xác định rõ dữ liệu mà extension được phép quan sát trong một lần đánh giá. Nếu cần cập nhật trạng thái, trả về một decision/command để hệ thống lõi xác minh và thực hiện theo ranh giới riêng.

## 3. Phân biệt API contract với cấu hình chọn extension

API contract quy định những implementation phải tuân thủ. Configuration contract quy định người vận hành hoặc ứng dụng có thể chọn extension nào và truyền những tham số gì.

Ví dụ cấu hình:

```yaml
pricing:
  discount-policy: volume-v1
  settings:
    minimum-items: 5
    rate: 0.05
```

`discount-policy` là định danh ổn định của implementation đã đăng ký. `settings` chứa tham số có schema và giới hạn rõ.

Hệ thống khởi tạo registry:

```java
Map<String, DiscountPolicyFactory> policies = Map.of(
    "volume-v1", new VolumeDiscountPolicyFactory(),
    "seasonal-v2", new SeasonalDiscountPolicyFactory(),
    "none", new NoDiscountPolicyFactory()
);
```

Khi đọc cấu hình, ứng dụng tìm định danh trong registry, validate settings theo schema tương ứng và tạo implementation. Nếu key không tồn tại, ứng dụng nên báo lỗi cấu hình rõ ràng hoặc dùng fallback đã được chính sách cho phép.

### 3.1. Cấu hình chọn chính sách, không chứa mã nguồn

Không nên cho phép cấu hình từ người dùng chứa biểu thức Java, JavaScript, class name tùy ý hoặc lệnh shell rồi thực thi trực tiếp. Việc đó biến cấu hình thành mã có quyền chạy trong tiến trình ứng dụng.

Thay vào đó, cấu hình nên:

- Chọn một implementation từ danh sách được cho phép.
- Cung cấp dữ liệu thuần theo schema.
- Chỉ bật các capability đã được cấp.
- Có giới hạn kích thước, độ sâu, số lượng rule và thời gian xử lý.
- Được validate trước khi áp dụng.

Nếu sản phẩm thật sự cần người dùng viết code, hãy xem đó là một ranh giới thực thi mã riêng với mô hình tin cậy, phân quyền, cô lập tiến trình và quản lý tài nguyên. Không nên coi nó như một tùy chọn cấu hình thông thường.

### 3.2. Không dùng tên class làm định danh công khai mặc định

Cho phép cấu hình một fully qualified class name rồi dùng reflection để khởi tạo tạo ra phụ thuộc vào cấu trúc package và tên lớp nội bộ. Nó cũng mở rộng phạm vi class có thể bị khởi tạo nếu không có allow-list.

Một ID như `volume-v1` hoặc `seasonal-v2` ổn định hơn. Registry ánh xạ ID đó tới factory đã được ứng dụng tin cậy đăng ký. Có thể đổi package hoặc implementation mà không buộc người vận hành sửa cấu hình.

## 4. Factory và registry quản lý cách tạo extension

Factory tách việc chọn implementation khỏi cách khởi tạo cụ thể.

```java
public interface DiscountPolicyFactory {
    DiscountPolicy create(DiscountSettings settings);
}
```

Ví dụ implementation:

```java
public record VolumeDiscountSettings(
    int minimumItems,
    BigDecimal rate
) {}

public final class VolumeDiscountPolicy implements DiscountPolicy {
    private final VolumeDiscountSettings settings;

    public VolumeDiscountPolicy(VolumeDiscountSettings settings) {
        this.settings = settings;
    }

    @Override
    public DiscountDecision evaluate(PricingContext context) {
        int itemCount = context.lines().stream()
            .mapToInt(PricingLine::quantity)
            .sum();

        if (itemCount < settings.minimumItems()) {
            return new DiscountDecision(
                Money.zero(context.subtotal().currency()),
                "VOLUME_THRESHOLD_NOT_MET"
            );
        }

        Money discount = context.subtotal().multiply(settings.rate());
        return new DiscountDecision(discount, "VOLUME_DISCOUNT");
    }
}
```

Đây là ví dụ minh họa; trong ứng dụng thực tế cần constructor/value object kiểm tra `minimumItems` dương, `rate` nằm trong miền cho phép và phép tính tiền có rounding policy rõ ràng.

Factory có thể validate và tạo implementation một lần lúc khởi động, hoặc tạo theo từng tenant/request tùy vòng đời được thiết kế. Không nên tạo instance mới tùy tiện ở mỗi lần gọi nếu implementation giữ tài nguyên đắt hoặc có trạng thái cần quản lý.

### 4.1. Registry là allow-list

Registry vừa là cơ chế tra cứu, vừa xác định tập extension được phép sử dụng. Việc đăng ký nên diễn ra ở startup hoặc qua quy trình quản trị được bảo vệ.

Không nên để request không tin cậy tự thêm class vào registry. Nếu cần cập nhật extension động, phải có cơ chế xác thực artifact, kiểm tra phiên bản, quyền triển khai và rollback.

### 4.2. Tách cấu hình chung và cấu hình riêng của extension

Một số thuộc tính có thể dùng chung như timeout hoặc enable/disable. Các tham số chuyên biệt nên được gắn với schema của extension tương ứng.

Ví dụ:

```yaml
extension:
  id: volume-v1
  enabled: true
  timeout: 100ms
  config:
    minimum-items: 5
    rate: 0.05
```

Schema của `volume-v1` định nghĩa `minimum-items` và `rate`. Nếu chọn `seasonal-v2`, cấu hình có thể có trường khác. Không nên chấp nhận mọi key lạ một cách im lặng vì lỗi chính tả sẽ khó phát hiện.

## 5. Hợp đồng đầu vào phải quy định phạm vi và tính nhất quán

Extension cần biết dữ liệu nào được cung cấp và dữ liệu đó đại diện cho thời điểm nào.

Với `PricingContext`, cần xác định:

- `subtotal` đã bao gồm thuế hay chưa.
- `lines` đã được chuẩn hóa số lượng và giá hay chưa.
- Có bao gồm sản phẩm không được giảm giá không.
- `customerTier` được xác định ở thời điểm nào.
- `evaluatedAt` dùng timezone/clock nào.
- Dữ liệu là snapshot nhất quán hay có thể thay đổi trong lúc extension chạy.

Nếu các implementation hiểu khác nhau, chúng có thể cùng nhận một kiểu nhưng tính ra kết quả không tương thích.

### 5.1. Đầu vào nên được xác thực trước khi gọi

Core nên xác thực dữ liệu cơ bản trước khi truyền cho extension. Nếu extension cũng cần kiểm tra điều kiện riêng, hợp đồng cần nói rõ trách nhiệm nào thuộc core và trách nhiệm nào thuộc implementation.

Không nên dựa vào việc mọi extension tự đoán dữ liệu có thể null hay không. Hãy thể hiện nullable/optional trong kiểu và tài liệu.

### 5.2. Tránh extension tự tải dữ liệu tùy ý

Nếu extension tự truy vấn database hoặc gọi dịch vụ ngoài, hai lần đánh giá cùng một context có thể nhìn thấy trạng thái khác nhau. Điều đó làm kết quả khó tái lập và khó cache.

Ưu tiên truyền snapshot đã được core chuẩn bị. Nếu extension cần dữ liệu bổ sung, cung cấp một port/interface cụ thể với giới hạn và semantics rõ, ví dụ `InventorySnapshotProvider` hoặc `TaxRateLookup`.

## 6. Hợp đồng đầu ra phải có invariant và ý nghĩa ổn định

Một kết quả có kiểu `DiscountDecision` chưa đủ nếu không xác định các điều kiện hợp lệ.

Ví dụ postconditions:

- Discount phải có cùng currency với subtotal.
- Discount phải không âm.
- Discount không được lớn hơn subtotal.
- Reason code phải thuộc danh sách được công bố.
- Không có discount phải được biểu diễn bằng 0 hoặc một kết quả `NoDiscount` theo hợp đồng thống nhất.

Core nên kiểm tra lại invariant quan trọng trước khi áp dụng kết quả. Việc validate output giúp cô lập lỗi implementation và ngăn kết quả bất thường lan vào dữ liệu nghiệp vụ.

### 6.1. Kết quả nghiệp vụ khác với lỗi thực thi

Một policy có thể quyết định “không áp dụng giảm giá”. Đó là kết quả hợp lệ, không phải exception.

Ngược lại, không đọc được cấu hình, dependency timeout hoặc implementation bị lỗi là vấn đề thực thi. Hợp đồng nên phân biệt:

| Tình huống | Cách biểu diễn gợi ý |
| --- | --- |
| Chính sách không áp dụng | `NoDiscount` hoặc discount bằng 0 theo schema thống nhất |
| Dữ liệu đầu vào không hợp lệ | Validation error |
| Chính sách từ chối vì điều kiện nghiệp vụ | Decision/rejection có mã lý do |
| Dependency tạm thời không khả dụng | Transient error có thể retry theo policy |
| Cấu hình sai hoặc extension không tương thích | Startup/configuration error |
| Lỗi lập trình trong extension | Internal error, log/trace và xử lý theo mức cô lập |

Không nên biến mọi lỗi thành kết quả mặc định. Nếu hệ thống fallback sang `NoDiscount` khi policy lỗi, đó phải là quyết định nghiệp vụ được phê duyệt, có quan sát và có cảnh báo.

## 7. Hợp đồng tác dụng phụ và tính xác định

Extension có thể thuần hoặc có tác dụng phụ. Cần phân loại rõ.

### 7.1. Extension thuần

Extension thuần chỉ tính kết quả từ context và cấu hình:

```text
PricingContext + DiscountSettings -> DiscountDecision
```

Không ghi database, không gửi email, không đọc đồng hồ hệ thống tùy ý và không thay đổi trạng thái dùng chung. Với cùng đầu vào và cùng phiên bản policy, kết quả có thể xác định.

Đây là dạng dễ kiểm thử, cache và chạy song song nhất.

### 7.2. Extension có tác dụng phụ

Nếu extension cần gọi dịch vụ ngoài hoặc ghi dữ liệu, cần nêu rõ:

- Hành động nào được phép.
- Dữ liệu nào được gửi ra ngoài.
- Timeout và retry policy.
- Idempotency key nếu thao tác có thể gửi lặp.
- Cách xử lý partial failure.
- Ai sở hữu transaction và compensation.
- Cách audit và quan sát.

Không nên để một method tên `evaluate` âm thầm thu tiền hoặc gửi thông báo. Tách query/policy decision khỏi command thực thi hành động.

### 7.3. Tính xác định và cache

Nếu kết quả phụ thuộc `Instant.now()`, random, trạng thái database hoặc dịch vụ ngoài, cùng context có thể tạo kết quả khác nhau. Muốn cache hoặc tái lập kết quả, hãy đưa mọi yếu tố ảnh hưởng vào context, ví dụ `evaluatedAt` và phiên bản policy.

Không cache một kết quả chỉ theo `cartId` nếu chính sách còn phụ thuộc tenant, currency, customer tier hoặc thời điểm.

## 8. Vòng đời extension phải được quy định

Một extension có thể được tạo lúc ứng dụng khởi động, theo tenant, theo request hoặc theo lần gọi. Mỗi lựa chọn có hệ quả về tài nguyên và trạng thái.

Hợp đồng vòng đời cần trả lời:

- Ai tạo và sở hữu instance?
- Có thể dùng chung instance giữa nhiều thread không?
- Có method initialize/start/close không?
- Có tài nguyên cần giải phóng không?
- Cấu hình thay đổi thì tạo instance mới hay cập nhật instance cũ?
- Khi reload thất bại, tiếp tục dùng phiên bản cũ hay dừng dịch vụ?

### 8.1. Stateless và thread-safe

Nếu registry giữ một singleton instance, nhiều request có thể gọi đồng thời. Implementation phải stateless hoặc đồng bộ trạng thái chia sẻ đúng cách.

Không nên lưu dữ liệu request vào field mutable của singleton extension. Hãy giữ dữ liệu invocation trong biến cục bộ hoặc context bất biến.

### 8.2. Khởi tạo và đóng tài nguyên

Extension có kết nối hoặc thread riêng cần lifecycle rõ. Core hoặc dependency injection container phải biết khi nào khởi tạo và đóng tài nguyên.

Nếu extension không thể khởi tạo, startup nên thất bại rõ ràng hoặc chuyển sang trạng thái degraded theo policy. Không nên để lỗi chỉ xuất hiện ở request đầu tiên mà không có cảnh báo.

### 8.3. Timeout và giới hạn tài nguyên

Một extension không được phép làm request treo vô hạn. Hợp đồng vận hành nên xác định timeout, giới hạn kích thước input, số lượng rule, độ sâu cấu trúc và concurrency tối đa khi phù hợp.

Timeout ở caller không nhất thiết dừng được computation đang chạy. Với extension chạy trong cùng JVM, cần thiết kế cancellation và resource management; với code không tin cậy, process isolation đáng tin cậy hơn cố gắng ngắt thread tùy ý.

## 9. Hợp thành nhiều extension theo cách có kiểm soát

Một điểm mở rộng có thể chỉ chọn một policy, hoặc cho phép ghép nhiều policy. Cách ghép cần là một phần của hợp đồng.

### 9.1. Chain of responsibility

Một chuỗi rule có thể lần lượt đánh giá context cho đến khi có rule quyết định:

```text
Context
   |
   v
Rule A -- no decision --> Rule B
   |                         |
   | decision                | decision
   v                         v
 Result                    Result
```

Hợp đồng cần xác định:

- Rule được sắp xếp theo priority nào.
- “Không áp dụng” có cho phép chạy rule tiếp không.
- Nhiều rule cùng trả decision thì chọn cái nào.
- Có dừng ở kết quả đầu tiên hay tổng hợp tất cả.
- Lỗi của một rule làm dừng chuỗi hay được bỏ qua.

Không nên dựa vào thứ tự không ổn định của `Map` hoặc thứ tự scan classpath để quyết định nghiệp vụ.

### 9.2. Decorator

Decorator bọc một implementation để bổ sung logging, metrics, cache hoặc validation mà vẫn giữ contract bên ngoài:

```text
Core -> MetricsDecorator -> ValidationDecorator -> DiscountPolicy
```

Thứ tự decorator có thể ảnh hưởng kết quả quan sát. Ví dụ cache đặt ngoài validation có thể trả kết quả trước khi validator được gọi. Hãy xác định thứ tự lắp ghép trong composition root và kiểm thử nó.

### 9.3. Pipeline có kiểu

Nếu mỗi stage đổi kiểu, pipeline nên mô tả rõ signature:

```text
RawRequest
   -> ParsedRequest
   -> ValidatedRequest
   -> PricingDecision
   -> PersistedOrder
```

Một stage chỉ nhận loại đầu vào mà stage trước tạo ra. Điều này giảm việc truyền object không rõ trạng thái và làm rõ nơi validation đã hoàn tất.

### 9.4. Không ghép các policy theo phép cộng nếu chưa có semantics

Hai policy giảm giá có thể trả 10% và 5%. Cộng thành 15%, áp dụng lần lượt hay chọn mức cao nhất là ba quy tắc khác nhau. Hệ thống phải định nghĩa semantics hợp thành, bao gồm rounding, giới hạn và thứ tự trước khi cho phép nhiều policy cùng hoạt động.

## 10. Tách cấu hình, schema và implementation

Một thiết kế extension thường có ba artifact:

1. **Extension API/SPI:** interface và kiểu dữ liệu mà implementation phải tuân thủ.
2. **Configuration schema:** định nghĩa ID, tham số, giá trị mặc định và giới hạn hợp lệ.
3. **Implementation:** mã thực thi policy theo contract.

```text
             Configuration
             - extension id
             - typed settings
                    |
                    v
             Schema validation
                    |
                    v
               Registry lookup
                    |
                    v
                Factory
                    |
                    v
            Extension instance
                    |
                    v
             Contract invocation
                    |
                    v
              Result validation
```

Schema validation kiểm tra cấu hình trước khi tạo extension. Factory tạo implementation. Khi gọi, core truyền context và kiểm tra kết quả theo contract.

### 10.1. Configuration schema không phải implementation

Schema có thể nói `rate` là số từ 0 đến 0.5. Nó không thực hiện phép tính giảm giá. Implementation thực hiện tính toán theo contract.

### 10.2. Implementation không nên tự diễn giải mọi key tùy ý

Nếu implementation nhận một map không schema và tự đọc key, cấu hình sai chính tả có thể bị bỏ qua. Nên deserialize thành typed settings hoặc validate bằng schema cụ thể trước khi khởi tạo.

### 10.3. Defaults phải có chủ sở hữu rõ

Giá trị mặc định có thể đến từ schema, factory hoặc application config. Hãy chọn một nơi có thẩm quyền và ghi rõ khi giá trị được áp dụng. Hai nơi cùng đặt default khác nhau sẽ tạo hành vi khó dự đoán.

## 11. Service Provider Interface và plugin discovery

Java có thể dùng Service Provider Interface (SPI) để khám phá implementation đã được đóng gói và đăng ký.

Ví dụ interface:

```java
public interface DiscountPolicyProvider {
    String id();
    int apiVersion();
    DiscountPolicy create(DiscountSettings settings);
}
```

Ứng dụng có thể khám phá provider qua `ServiceLoader`:

```java
ServiceLoader<DiscountPolicyProvider> providers =
    ServiceLoader.load(DiscountPolicyProvider.class);

Map<String, DiscountPolicyProvider> registry = new HashMap<>();
for (DiscountPolicyProvider provider : providers) {
    if (registry.putIfAbsent(provider.id(), provider) != null) {
        throw new IllegalStateException("Duplicate extension id: " + provider.id());
    }
}
```

Provider cần được đăng ký theo cơ chế SPI phù hợp với classpath hoặc module system. Ví dụ trên lược bỏ phần khai báo metadata đóng gói.

SPI chỉ là cơ chế discovery và khởi tạo. Nó không tự bảo đảm implementation an toàn, tương thích, stateless hoặc đúng nghiệp vụ. Những điều đó vẫn thuộc contract, kiểm tra artifact, kiểm thử và chính sách triển khai.

### 11.1. Phát hiện trùng ID

Hai provider cùng ID làm lựa chọn implementation trở nên không xác định nếu registry tùy tiện giữ provider đầu tiên. Hãy fail fast khi trùng định danh hoặc có quy tắc override được quản lý rõ.

### 11.2. Phiên bản API và khả năng tương thích

Provider có thể công bố phiên bản API mà nó hỗ trợ. Core kiểm tra trước khi khởi tạo. Không nên chỉ dựa vào việc class load thành công; method signature giống nhau không chứng minh semantics tương thích.

## 12. Phiên bản hóa contract và cấu hình

Extension API và configuration schema đều có thể thay đổi. Cần quản lý tương thích như một API công khai.

### 12.1. Thay đổi thường là breaking change

Ví dụ:

- Đổi kiểu tham số từ `Money` sang `BigDecimal`.
- Đổi nghĩa `subtotal` từ trước thuế sang sau thuế.
- Thay đổi đơn vị của `timeout`.
- Đổi semantics của “không có decision” từ tiếp tục chuỗi sang dừng chuỗi.
- Thay đổi thứ tự rule hoặc cách kết hợp discount.
- Xóa field cấu hình mà implementation cũ cần.

Một số thay đổi không làm chữ ký Java thay đổi nhưng vẫn phá hợp đồng ngữ nghĩa.

### 12.2. Schema version

Có thể khai báo version cấu hình:

```yaml
extension:
  id: volume-v1
  schema-version: 1
  config:
    minimum-items: 5
    rate: 0.05
```

Khi schema mới không tương thích, dùng migration rõ ràng hoặc giữ provider tương thích với schema cũ trong một khoảng chuyển đổi.

### 12.3. SemVer không thay thế contract tests

Semantic Versioning hữu ích để truyền đạt mức độ thay đổi API, nhưng chỉ có giá trị khi đội phát triển áp dụng quy tắc nhất quán. Contract tests vẫn cần để kiểm tra behavior mà số phiên bản không thể diễn đạt.

### 12.4. Deprecation có lộ trình

Khi thay extension ID hoặc field cấu hình, nên thông báo trước, ghi log cảnh báo, cung cấp migration và xác định phiên bản loại bỏ. Không nên âm thầm đổi nghĩa cấu hình cũ.

## 13. Bảo mật và ranh giới tin cậy

Extension thường chạy trong cùng tiến trình với ứng dụng, nên mã extension có thể có quyền của tiến trình đó. Một interface hẹp không phải sandbox bảo mật cho mã Java tùy ý.

Các biện pháp cần cân nhắc:

- Chỉ nạp artifact từ nguồn tin cậy đã xác thực.
- Allow-list extension ID và phiên bản được phép.
- Kiểm tra checksum/chữ ký và provenance của artifact theo chính sách.
- Không đưa secret hoặc credential không cần thiết vào context.
- Cấp capability tối thiểu thay vì truyền service locator toàn cục.
- Validate cấu hình và giới hạn kích thước input.
- Theo dõi timeout, memory, CPU và số lần gọi.
- Tách process hoặc dùng giao thức RPC có xác thực khi cần chạy code không tin cậy.

### 13.1. Reflection và script execution

Reflection có thể hữu ích trong framework nội bộ, nhưng nếu đầu vào không tin cậy có thể chọn bất kỳ class nào, nó mở rộng bề mặt khởi tạo đối tượng ngoài dự kiến.

Script engine hoặc biểu thức có thể thực thi mã tùy ý tùy ngôn ngữ và quyền được cấp. Không nên coi expression từ người dùng là dữ liệu thuần. Nếu phải hỗ trợ rule expression, cần grammar giới hạn, parser, type checker, interpreter có tập operation allow-list và giới hạn tài nguyên.

### 13.2. Capability-based design

Thay vì truyền toàn bộ application context, chỉ truyền capability cụ thể:

```java
public interface ExchangeRateLookup {
    ExchangeRate rate(Currency from, Currency to, Instant at);
}
```

Extension cần tỷ giá chỉ nhận capability tra tỷ giá. Nó không tự có quyền truy cập tài khoản, gửi email hoặc đọc secret khác.

### 13.3. Cô lập code không tin cậy

Không có cách an toàn tổng quát để dừng một thread Java bất kỳ hoặc giới hạn mọi hành vi của code tùy ý trong cùng JVM. Nếu người dùng có thể tải extension không tin cậy, cân nhắc process/container riêng, danh tính dịch vụ riêng, quyền hệ điều hành hạn chế, network policy và protocol có schema.

## 14. Kiểm thử hợp đồng

Contract test là bộ kiểm thử chung mà mọi implementation của extension point phải vượt qua. Nó giúp đảm bảo các provider khác nhau tuân thủ cùng semantics.

Ví dụ abstract test suite:

```java
abstract class DiscountPolicyContractTest {

    protected abstract DiscountPolicy createPolicy();

    @Test
    void discountMustNotBeNegative() {
        DiscountDecision decision = createPolicy().evaluate(validContext());
        assertTrue(decision.discount().amount().signum() >= 0);
    }

    @Test
    void discountMustNotExceedSubtotal() {
        PricingContext context = validContext();
        DiscountDecision decision = createPolicy().evaluate(context);

        assertEquals(context.subtotal().currency(), decision.discount().currency());
        assertTrue(
            decision.discount().amount().compareTo(context.subtotal().amount()) <= 0
        );
    }
}
```

Mỗi implementation cung cấp `createPolicy()` và chạy cùng contract suite. Test cần fixture và assertion phù hợp với semantics thật của API.

### 14.1. Kiểm thử schema cấu hình

- Cấu hình hợp lệ được deserialize.
- Thiếu field bắt buộc bị từ chối.
- Giá trị ngoài range bị từ chối.
- Unknown key được xử lý theo chính sách rõ.
- Version schema không tương thích bị phát hiện.
- ID không đăng ký không được khởi tạo.

### 14.2. Kiểm thử lỗi và fallback

- Extension trả decision hợp lệ.
- Extension trả kết quả nghiệp vụ “không áp dụng”.
- Extension ném lỗi được phân loại.
- Timeout được xử lý theo policy.
- Fallback chỉ xảy ra khi được cấu hình.
- Lỗi extension được quan sát và không làm lộ thông tin nhạy cảm.

### 14.3. Kiểm thử concurrency và lifecycle

- Gọi đồng thời trên cùng instance.
- Đảm bảo không rò rỉ dữ liệu giữa request/tenant.
- Khởi tạo và đóng tài nguyên đúng vòng đời.
- Reload cấu hình không tạo instance nửa khởi tạo.
- Timeout/cancellation không để lại tài nguyên hoặc tác dụng phụ ngoài dự kiến.

### 14.4. Compatibility tests

Khi nâng core hoặc provider, chạy contract suite của các implementation đang hỗ trợ. Kiểm tra cả binary compatibility lẫn semantics đầu vào/đầu ra. Nếu extension được phát triển bởi đội khác, công bố test kit và phiên bản API tương ứng.

## 15. Quan sát và vận hành extension

Khi extension là một phần của production path, cần biết implementation nào được gọi và kết quả ra sao.

Nên ghi nhận:

- Extension ID và version.
- API/schema version.
- Thời gian thực thi và timeout.
- Số lần gọi, lỗi theo nhóm và tỷ lệ fallback.
- Kết quả nghiệp vụ theo mã reason đã chuẩn hóa.
- Trace/correlation ID để nối với request.
- Sự kiện khởi tạo, reload, disable và shutdown.

Không log toàn bộ context nếu chứa dữ liệu cá nhân, token hoặc thông tin thanh toán. Dùng reason code và metadata tối thiểu để quan sát.

### 15.1. Health và readiness

Extension có dependency ngoài có thể cần health check. Phân biệt:

- **Liveness:** tiến trình hoặc thành phần còn hoạt động.
- **Readiness:** extension có thể nhận yêu cầu với dependency hiện tại.
- **Business availability:** policy có thể đưa ra quyết định cho loại request cụ thể.

Một extension có thể sống nhưng chưa sẵn sàng vì dependency không khả dụng. Health contract cần tránh làm một lỗi tạm thời của extension kéo toàn bộ ứng dụng khỏi readiness nếu kiến trúc cho phép degraded mode an toàn.

### 15.2. Disable và rollback

Vận hành nên có cách disable extension hoặc quay lại phiên bản trước. Cần xác định request đang chạy có được hoàn tất với instance cũ không, và instance cũ được đóng khi nào.

## 16. Các mẫu thiết kế thường dùng

| Mẫu | Vai trò | Khi phù hợp |
| --- | --- | --- |
| Strategy | Nhiều implementation cùng một interface, chọn một implementation | Chọn chính sách tính phí, xác thực hoặc phân loại. |
| Plugin/SPI | Khám phá và đăng ký implementation từ module/artifact | Cho phép triển khai provider độc lập. |
| Factory | Tạo implementation từ typed settings | Tách khởi tạo khỏi caller. |
| Registry | Ánh xạ ID ổn định tới provider/factory | Allow-list và tra cứu implementation. |
| Chain of Responsibility | Cho nhiều rule xử lý theo thứ tự | Rule có thể quyết định hoặc chuyển tiếp. |
| Decorator | Bọc implementation để thêm behavior | Metrics, logging, caching, validation. |
| Adapter | Chuyển đổi giữa hai contract khác nhau | Tích hợp provider/API phiên bản cũ. |
| Template Method | Lớp cơ sở định nghĩa khung thuật toán với hook có giới hạn | Chỉ khi kế thừa và lifecycle là abstraction phù hợp. |

Không cần dùng tất cả mẫu cùng lúc. Hãy bắt đầu từ contract và chọn cơ chế ít phức tạp nhất đáp ứng nhu cầu mở rộng.

## 17. Những anti-pattern cần tránh

### 17.1. Một hook tổng quát cho mọi hành vi

Một `execute(Map<String, Object>)` cho cả tính phí, gửi mail, kiểm tra quyền và ghi dữ liệu làm hợp đồng mơ hồ. Tách extension point theo capability và trách nhiệm.

### 17.2. Chèn expression tùy ý vào YAML

Ví dụ cấu hình có `script: "..."` rồi thực thi trong process khiến cấu hình trở thành mã. Nếu cần rule language, thiết kế DSL giới hạn và interpreter có kiểm soát.

### 17.3. Dùng thứ tự phát hiện plugin làm thứ tự nghiệp vụ

Thứ tự classpath hoặc filesystem không phải hợp đồng. Nếu thứ tự rule có ý nghĩa, dùng priority/sequence tường minh, kiểm tra trùng và test thứ tự.

### 17.4. Không validate kết quả extension

Core không nên tin tuyệt đối rằng mọi provider trả kết quả hợp lệ. Kiểm tra invariant đầu ra quan trọng trước khi lưu hoặc thực thi.

### 17.5. Không phân biệt lỗi với quyết định nghiệp vụ

Không có discount, từ chối discount và lỗi không tải được policy là ba tình huống khác nhau. Mô hình kết quả cần phân biệt chúng.

### 17.6. API thay đổi nhưng không có versioning

Thêm field bắt buộc, đổi đơn vị hoặc thay semantics mà không có migration có thể phá mọi extension đang triển khai. Version hóa API và schema, cung cấp compatibility test.

### 17.7. Extension có quyền quá rộng

Truyền toàn bộ container, database connection hoặc credential cho extension khiến việc kiểm soát side effect khó hơn. Cấp capability tối thiểu và tách process khi cần.

## 18. Ví dụ hoàn chỉnh: extension point cho chính sách giao hàng

Giả sử core cần xác định thời gian giao hàng và phí vận chuyển.

Contract:

```java
public interface ShippingPolicy {
    ShippingQuote quote(ShippingContext context);
}

public record ShippingContext(
    Address destination,
    List<PackageLine> packages,
    Instant requestedAt,
    String serviceLevel
) {}

public record ShippingQuote(
    Duration estimatedTransit,
    Money fee,
    String serviceCode,
    List<String> conditions
) {}
```

Hợp đồng ngữ nghĩa có thể quy định:

- `estimatedTransit` không âm.
- `fee` cùng currency với cấu hình store.
- `serviceCode` thuộc danh sách dịch vụ đã đăng ký.
- `conditions` chỉ chứa mã điều kiện đã công bố.
- Policy không tự tạo shipment hoặc thu phí; nó chỉ trả quote.
- Nếu vùng giao không hỗ trợ, trả một kết quả `Unavailable` có kiểu hoặc lỗi nghiệp vụ được chuẩn hóa.

Cấu hình chọn policy:

```yaml
shipping:
  policy: regional-standard-v2
  settings:
    default-service-level: STANDARD
    remote-area-surcharge: 15000
```

Core validate cấu hình, tra registry, tạo policy và gọi `quote(context)`. Sau khi nhận kết quả, core kiểm tra invariant rồi mới cho phép use case tiếp tục tạo shipment hoặc tính tổng đơn.

Nếu cần lấy phí theo thời gian thực từ nhà vận chuyển, có thể cung cấp `CarrierRateLookup` như capability riêng. Khi đó contract phải quy định timeout, lỗi tạm thời, cache và retry. Policy vẫn không nên có quyền gọi mọi endpoint tùy ý.

### 18.1. Thay policy mà không đổi core flow

Một cửa hàng có thể chọn `regional-standard-v2`, cửa hàng khác chọn `flat-rate-v1`. Core vẫn gọi cùng interface và xử lý cùng loại `ShippingQuote`.

Khả năng thay thế này chỉ đáng tin khi hai provider tuân thủ cùng semantics: currency, thời gian, unavailable result, timeout và các điều kiện đầu ra. Cùng chữ ký method chưa đủ nếu một provider trả thời gian theo giờ làm việc còn provider khác trả giờ liên tục.

## 19. Quy trình thiết kế một extension point

Khi cần mở rộng một phần hành vi, hãy đi theo các bước:

1. **Xác định phần biến thiên:** chính sách hoặc phép biến đổi nào thực sự cần thay thế?
2. **Giữ trách nhiệm lõi:** phần nào luôn thuộc core và không được extension quyết định?
3. **Thiết kế kiểu đầu vào/đầu ra:** dùng snapshot/value object và result type có ý nghĩa.
4. **Viết semantics:** precondition, postcondition, invariant, lỗi và effect.
5. **Xác định capability:** extension cần đọc hoặc thực hiện điều gì?
6. **Thiết kế registry/factory:** ID ổn định, allow-list và quy tắc tạo instance.
7. **Thiết kế configuration schema:** field, type, range, default, version và unknown-key behavior.
8. **Xác định lifecycle/concurrency:** singleton hay per-call, thread safety, timeout và shutdown.
9. **Định nghĩa composition:** một policy hay nhiều policy; priority và conflict resolution.
10. **Thiết kế bảo mật:** nguồn artifact, quyền, secret, process boundary và resource limit.
11. **Công bố contract test kit:** mọi implementation chạy cùng bộ kiểm thử.
12. **Quan sát production:** ID/version, latency, lỗi, fallback và trace.
13. **Lập lộ trình versioning:** compatibility, deprecation, migration và rollback.

## 20. Liên hệ với lập trình khai báo

Điểm mở rộng có hợp đồng cho phép mô tả lựa chọn hành vi bằng dữ liệu cấu hình, còn implementation thực hiện phần tính toán hoặc hành động theo API đã công bố.

Ví dụ:

```yaml
pricing:
  policy: volume-v1
  settings:
    minimum-items: 5
    rate: 0.05
```

Cấu hình này nói rằng hệ thống muốn dùng policy `volume-v1` với các tham số đã khai báo. Nó không chứa lệnh tạo object tùy ý, gọi database hay chạy script. Registry và factory kết nối cấu hình với implementation đã được cho phép.

Mô hình này hỗ trợ:

- Thay chính sách mà không sửa flow lõi.
- Validate cấu hình trước khi chạy.
- Kiểm tra kiểu và invariant của dữ liệu trao đổi.
- Giới hạn capability và tác dụng phụ.
- Test mọi implementation bằng cùng contract suite.
- Version hóa và triển khai provider độc lập.
- Quan sát rõ implementation nào đã xử lý request.

## Kết luận

Một extension point đáng tin cậy cần hợp đồng rõ về kiểu đầu vào/đầu ra, semantics, lỗi, tác dụng phụ, lifecycle, concurrency và phiên bản. Cấu hình nên chọn implementation từ registry được cho phép và cung cấp tham số theo schema; phần mã extension thực hiện hành vi trong phạm vi contract.

Strategy, SPI, factory, registry, decorator và pipeline là các cách hiện thực hóa điểm mở rộng. Chúng chỉ hiệu quả khi core xác định ranh giới trách nhiệm, validate cấu hình và kết quả, cấp capability tối thiểu, kiểm thử contract và quản lý tương thích. Thiết kế như vậy cho phép hệ thống thay đổi hành vi một cách có kiểm soát mà không phải thực thi mã tùy ý từ cấu hình.
