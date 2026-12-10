# Quản lý ngoại lệ và nợ kiến trúc mà không làm vô hiệu hóa toàn bộ quy tắc

Trong hệ thống đang phát triển, có thể tồn tại một số vi phạm kiến trúc cũ cần thời gian xử lý. Nếu tắt rule để build tiếp tục chạy, những vi phạm mới sẽ lọt vào mà không ai nhận ra. Cách quản lý tốt hơn là giữ rule hoạt động, ghi nhận baseline của các vi phạm đã biết và gắn từng khoản nợ với phạm vi, người chịu trách nhiệm cùng hạn xử lý.

Trong Clean Architecture, các rule thường bảo vệ Dependency Rule, ranh giới giữa domain và adapter, hoặc sự độc lập giữa các module. Ngoại lệ cần được xem là khoản nợ có chủ sở hữu và kế hoạch loại bỏ, không phải một phần mặc định của kiến trúc.

## 1. Phân biệt vi phạm cũ và vi phạm mới

Giả sử một ứng dụng đã có một số lớp application phụ thuộc trực tiếp vào infrastructure. Đội ngũ muốn ngăn các phụ thuộc mới trong khi sửa dần phần cũ.

ArchUnit cung cấp `FreezingArchRule` để đóng băng tập vi phạm hiện có. Những vi phạm đã được ghi trong baseline được chấp nhận tạm thời; vi phạm mới sẽ làm test thất bại.

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.library.freeze.FreezingArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule application_must_not_depend_on_adapters =
        FreezingArchRule.freeze(
            noClasses()
                .that().resideInAPackage("..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage("..adapter..", "..infrastructure..")
        );
}
```

Baseline của `FreezingArchRule` được lưu trong violation store của ArchUnit. Cấu hình đường dẫn store và quyền tạo baseline theo phiên bản ArchUnit đang dùng; xem lần tạo baseline đầu tiên là một thay đổi cần review và commit cùng test. CI chỉ đọc baseline đã commit. Không tự động ghi lại baseline sau mỗi lần test thất bại, vì thao tác đó có thể vô tình chấp nhận vi phạm mới.

Nên chia rule theo ranh giới có ý nghĩa, chẳng hạn từng module hoặc từng loại dependency. Một rule quá rộng có thể tạo baseline lớn, khó xác định chủ sở hữu và khó đánh giá tiến độ giảm nợ.

## 2. Ghi nhận ngoại lệ có phạm vi và thời hạn

Baseline cho biết vi phạm nào đang tồn tại, nhưng chưa giải thích tại sao nó được chấp nhận. Duy trì metadata cho từng ngoại lệ: mã theo dõi, dependency cụ thể, lý do, người hoặc nhóm chịu trách nhiệm và ngày hết hạn.

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.List;

record ArchitectureDebt(
    String id,
    String dependency,
    String reason,
    String owner,
    LocalDate expiresOn
) {}

class ArchitectureDebtTest {
    private static final List<ArchitectureDebt> KNOWN_DEBT = List.of(
        new ArchitectureDebt(
            "ARCH-142",
            "orders.application.LegacyPayment -> payments.infrastructure.PaymentDao",
            "Luồng thanh toán cũ đang chờ chuyển sang PaymentPort",
            "team-orders",
            LocalDate.of(2027, 3, 31)
        )
    );

    @org.junit.jupiter.api.Test
    void every_exception_has_an_owner_and_a_valid_expiry() {
        var today = LocalDate.now(Clock.systemUTC());

        for (var debt : KNOWN_DEBT) {
            org.junit.jupiter.api.Assertions.assertFalse(debt.id().isBlank());
            org.junit.jupiter.api.Assertions.assertFalse(debt.dependency().isBlank());
            org.junit.jupiter.api.Assertions.assertFalse(debt.reason().isBlank());
            org.junit.jupiter.api.Assertions.assertFalse(debt.owner().isBlank());
            org.junit.jupiter.api.Assertions.assertFalse(
                debt.expiresOn().isBefore(today), debt.id() + " đã quá hạn"
            );
        }
    }
}
```

Mỗi mục trong danh sách phải trỏ tới đúng vi phạm trong baseline. Khi review, đối chiếu dependency trong metadata với đường đi mà ArchUnit báo cáo. Nếu một mục đã được sửa, xóa mục nợ tương ứng và cập nhật baseline bằng một thay đổi có chủ đích. Test hạn xử lý khiến ngoại lệ quá hạn làm CI thất bại, buộc nhóm phải gia hạn có lý do hoặc hoàn tất việc sửa.

## 3. Giới hạn ngoại lệ ở mức nhỏ nhất

Khi cần cho phép một phụ thuộc đặc biệt, hãy xác định chính xác:

- Lớp nguồn và lớp đích nào tạo ra phụ thuộc.
- Vì sao phụ thuộc đó tạm thời cần thiết.
- Module hoặc nhóm nào sở hữu việc loại bỏ.
- Điều kiện và ngày mà ngoại lệ phải được xem xét lại.

Tránh bỏ qua toàn bộ package `..application..`, module `orders` hoặc một nhóm tính năng chỉ vì một lớp cũ. Phạm vi bỏ qua càng lớn thì càng nhiều thay đổi mới có thể lọt qua. Nếu ngoại lệ có thể được thay bằng một port ổn định, hãy tạo port trong lớp sở hữu chính sách và chuyển implementation sang adapter; khi đó rule có thể được giữ nghiêm ngặt mà không cần ngoại lệ.

Ví dụ, `orders.application.LegacyPayment` đang gọi `payments.infrastructure.PaymentDao`. Hướng sửa là định nghĩa `PaymentPort` tại ranh giới application, để use case phụ thuộc vào port và adapter infrastructure triển khai port đó. Khi chuyển đổi hoàn tất, xóa mục `ARCH-142` khỏi danh sách nợ và baseline.

## 4. Theo dõi tiến độ giảm nợ

Đánh giá nợ kiến trúc theo từng lần thay đổi:

1. Xem báo cáo rule để phân biệt vi phạm mới với vi phạm đã có trong baseline.
2. Từ chối thay đổi làm tăng số vi phạm hoặc mở rộng phạm vi ngoại lệ mà không có quyết định được review.
3. Ưu tiên xử lý mục đã quá hạn, ảnh hưởng nhiều module hoặc cản trở thay đổi thường xuyên.
4. Sau khi sửa, xóa metadata của ngoại lệ và cập nhật baseline trong cùng pull request.
5. Định kỳ xem lại owner, lý do và ngày hết hạn của các mục còn lại.

Có thể theo dõi số lượng vi phạm còn lại theo module hoặc nhóm rule để thấy xu hướng. Số lượng giảm là tín hiệu hữu ích, nhưng cần xem cả mức độ phụ thuộc và tác động của từng vi phạm; một chu trình xuyên nhiều module có thể rủi ro hơn vài vi phạm cục bộ.

## 5. Checklist cho rule và ngoại lệ

- Rule kiến trúc vẫn được chạy trong CI trên toàn bộ bytecode production thuộc phạm vi.
- Baseline được review và lưu trong version control; CI không tự cập nhật baseline.
- Mỗi ngoại lệ có dependency cụ thể, lý do, owner và ngày hết hạn.
- Test thất bại khi ngoại lệ thiếu metadata hoặc đã quá hạn.
- Không loại trừ cả package hoặc module chỉ để che một vi phạm đơn lẻ.
- Khi sửa xong, xóa ngoại lệ và baseline tương ứng trong cùng thay đổi.

Baseline giúp đội ngũ cải thiện kiến trúc theo từng bước mà vẫn phát hiện được hồi quy. Khi mọi ngoại lệ đều có phạm vi, chủ sở hữu và thời hạn, nợ kiến trúc trở thành công việc có thể theo dõi và giảm dần thay vì một lý do để vô hiệu hóa các quy tắc bảo vệ hệ thống.
