# Tổng hợp quyết định, nợ kiến trúc và tiêu chí hoàn thành việc áp dụng Clean Architecture

## Mục tiêu

Sau bài học, người học có thể:

- Ghi lại quyết định kiến trúc cùng bối cảnh, đánh đổi và điều kiện xem xét lại.
- Lập sổ nợ kiến trúc có tác động, owner, cách giảm thiểu và thời điểm xử lý.
- Xác định phạm vi áp dụng Clean Architecture và tiêu chí hoàn thành có thể kiểm chứng.
- Dùng test hành vi và architecture test làm bằng chứng trong review.
- Phân biệt “đã hoàn thành trong phạm vi” với “không còn nợ kiến trúc”.

## 1. Vì sao cần tổng hợp quyết định và nợ kiến trúc?

Áp dụng Clean Architecture thường diễn ra theo từng lát cắt. Trong quá trình đó, nhóm phải chọn cách chia module, đặt port, xử lý transaction, ánh xạ persistence model, tổ chức authorization và giữ tương thích với hệ thống cũ. Nếu chỉ ghi lại sơ đồ cuối cùng, người review khó biết vì sao nhóm chọn cách đó và những ngoại lệ nào còn tồn tại.

Một đợt áp dụng nên để lại ba loại bằng chứng:

1. **Quyết định kiến trúc:** lựa chọn nào đã được đưa ra, trong bối cảnh nào, đánh đổi gì và khi nào cần xem xét lại.
2. **Sổ nợ kiến trúc:** phần nào chưa đạt mục tiêu, tác động hiện tại, người chịu trách nhiệm và điều kiện xử lý.
3. **Tiêu chí hoàn thành:** những hành vi và ranh giới nào phải được kiểm chứng trước khi đóng phạm vi công việc.

Ba loại bằng chứng này giúp người khác tiếp tục phát triển hệ thống mà không phải suy đoán ý định của nhóm trước.

## 2. Ghi quyết định bằng ADR

ADR (Architecture Decision Record) là một bản ghi ngắn cho một quyết định quan trọng. Mỗi ADR nên có:

- **Bối cảnh:** vấn đề và các ràng buộc đã biết.
- **Quyết định:** lựa chọn cụ thể, phạm vi áp dụng và thời điểm có hiệu lực.
- **Phương án đã cân nhắc:** các lựa chọn khả thi và lý do không chọn.
- **Hệ quả:** lợi ích, chi phí, rủi ro và việc cần làm tiếp.
- **Trạng thái:** đề xuất, chấp nhận, thay thế hoặc không còn áp dụng.
- **Điều kiện xem xét lại:** sự kiện hoặc số liệu khiến quyết định cần được đánh giá lại.

### Ví dụ ADR: giữ modular monolith và tách application port

~~~markdown
# ADR-012: Tách use case đăng ký khóa học khỏi persistence adapter

Trạng thái: Accepted

## Bối cảnh

Use case xác nhận đăng ký đang gọi Spring Data repository trực tiếp.
Unit test phải khởi động Spring context và dùng database kiểm thử.
Module đăng ký cần được gọi từ HTTP API và message consumer.

## Quyết định

- Giữ ứng dụng ở dạng modular monolith trong phạm vi hiện tại.
- Định nghĩa EnrollmentRepository trong application.
- Chuyển Spring Data implementation sang adapter-persistence.
- Use case chỉ nhận port qua constructor.
- Composition root lắp adapter thực tế.

## Phương án đã cân nhắc

- Giữ repository framework trong use case: ít thay đổi trước mắt,
  nhưng tiếp tục khóa policy vào persistence framework.
- Tách microservice ngay: tăng vận hành và giao tiếp phân tán,
  chưa có bằng chứng về nhu cầu triển khai độc lập.

## Hệ quả

Tích cực:
- Unit test use case không cần database.
- HTTP và message adapter dùng chung input port.

Chi phí/rủi ro:
- Cần mapper giữa persistence row và domain entity.
- Transaction boundary phải được cấu hình rõ ở adapter/wiring.

## Xem xét lại khi

Có nhu cầu triển khai module đăng ký độc lập hoặc dữ liệu tăng đến
mức modular monolith không đáp ứng được yêu cầu vận hành.
~~~

ADR không phải tài liệu quảng bá lựa chọn. Hãy ghi cả hệ quả bất lợi và điều kiện khiến nhóm có thể đổi quyết định. Khi quyết định cũ bị thay thế, tạo ADR mới tham chiếu ADR cũ; không viết lại lịch sử khiến người đọc mất dấu lý do thay đổi.

## 3. Phân biệt quyết định kiến trúc với chi tiết triển khai

Không phải mọi lựa chọn code đều cần ADR. Ghi ADR khi lựa chọn:

- ảnh hưởng nhiều module hoặc nhiều nhóm;
- tạo ranh giới phụ thuộc khó đảo ngược;
- ảnh hưởng dữ liệu, transaction, bảo mật hoặc triển khai;
- có nhiều phương án hợp lý với đánh đổi khác nhau;
- cần được giữ nhất quán qua nhiều đợt thay đổi.

Ví dụ, “application sở hữu repository port” là quyết định kiến trúc. Tên biến trong một method thường là chi tiết triển khai. Tránh tạo ADR cho mọi thay đổi nhỏ vì hồ sơ sẽ khó tìm và không còn tập trung vào quyết định có ý nghĩa.

## 4. Quản lý nợ kiến trúc bằng sổ theo dõi

Nợ kiến trúc là khoảng cách có chủ đích hoặc tồn đọng giữa kiến trúc hiện tại và mục tiêu đã thống nhất. Nợ có thể chấp nhận tạm thời, nhưng phải nhìn thấy được và có người chịu trách nhiệm.

Mỗi khoản nợ nên ghi:

| Trường | Nội dung cần ghi |
| --- | --- |
| ID/phạm vi | Mã duy nhất và module/use case liên quan |
| Mô tả | Vi phạm hoặc thiếu sót cụ thể, có thể kiểm chứng |
| Tác động | Chi phí thay đổi, rủi ro lỗi, bảo mật hoặc vận hành |
| Mức độ | Mức ưu tiên và lý do |
| Owner | Người/nhóm chịu trách nhiệm theo dõi |
| Giảm thiểu tạm thời | Biện pháp giới hạn rủi ro hiện tại |
| Điều kiện xử lý | Mốc thời gian, sự kiện hoặc thay đổi phụ thuộc |
| Trạng thái | Open, planned, in progress, accepted hoặc resolved |

### Ví dụ sổ nợ cho module đăng ký

| ID | Nợ kiến trúc | Tác động | Giảm thiểu hiện tại | Owner/điều kiện |
| --- | --- | --- | --- | --- |
| AD-07 | Một báo cáo cũ gọi JDBC trực tiếp từ application | Khó test độc lập, query gắn schema | Không thêm caller mới; test query hiện có | Team reporting; xử lý khi thay báo cáo |
| AD-11 | Transaction boundary còn nằm trong service Spring cũ | Use case phụ thuộc proxy/framework | Giữ integration test transaction và không chuyển thêm nghiệp vụ vào service | Team enrollment; xử lý trước khi chuyển write path tiếp theo |
| AD-14 | Một adapter legacy chưa có contract test | Thay provider có nguy cơ phá mapping | Giám sát lỗi và giữ smoke test thủ công | Team integrations; xử lý trước lần nâng cấp provider |

Các ID và tình huống trên là ví dụ. Trong dự án thật, không ghi “cần refactor sau” chung chung. Hãy nêu file/module hoặc luồng cụ thể, rủi ro đang chấp nhận và sự kiện khiến khoản nợ được ưu tiên.

### Nợ được chấp nhận khác với vi phạm bị bỏ qua

- **Accepted debt:** nhóm biết rõ, có lý do và owner; có biện pháp giới hạn tác động.
- **Untracked violation:** dependency sai chưa được ghi nhận, không có người chịu trách nhiệm.
- **Resolved:** thay đổi đã được merge và bằng chứng kiểm thử đã đạt; cần xóa hoặc cập nhật mục nợ cùng liên kết thay đổi.

Không dùng nhãn “legacy” để miễn trừ mọi quy tắc. Ngoại lệ phải có phạm vi nhỏ, thời hạn hoặc trigger xem xét lại và không tạo tiền lệ cho code mới.

## 5. Định nghĩa tiêu chí hoàn thành theo phạm vi

“Đã áp dụng Clean Architecture” quá mơ hồ nếu không nói module, use case và bằng chứng nào thuộc phạm vi. Trước khi bắt đầu, xác định:

- module/use case được chuyển;
- inbound adapter và output adapter liên quan;
- dữ liệu và transaction boundary;
- dependency nào bị cấm trong domain/application;
- test nào phải chạy;
- ngoại lệ nào được chấp nhận và ai phê duyệt.

### Tiêu chí có thể kiểm chứng

| Tiêu chí | Bằng chứng hoàn thành |
| --- | --- |
| Domain giữ invariant và độc lập framework | Domain unit test chạy bằng Java thuần; không có import ORM/framework |
| Use case phụ thuộc abstraction do application sở hữu | Constructor nhận input/output port; use-case test dùng fake |
| Adapter chịu trách nhiệm công nghệ | Integration test xác minh SQL/HTTP/message mapping và lỗi |
| Dependency Rule được bảo vệ | ArchUnit hoặc module build rule đạt trong CI |
| Composition root lắp implementation | Wiring test hoặc context test xác nhận đúng bean/adapter |
| Hành vi bên ngoài được giữ | Characterization/regression test và API contract test đạt |
| Nợ kiến trúc được minh bạch | Sổ nợ có owner, tác động và điều kiện xử lý |
| Vận hành có thể quan sát | Log/metric/trace và alert thiết yếu không bị mất sau chuyển đổi |

Không yêu cầu mọi module phải có cùng số lượng interface hoặc package. Tiêu chí đo dependency direction, hành vi và khả năng kiểm thử, không đo mức độ “trông giống sơ đồ”.

## 6. Tự động kiểm tra Dependency Rule

Architecture test có thể biến ranh giới thành điều kiện CI. Ví dụ ArchUnit cấm domain/application phụ thuộc adapter và framework:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme")
class CleanArchitectureRulesTest {
    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule domainIsIndependent =
        noClasses()
            .that().resideInAPackage("com.acme..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.acme..application..",
                "com.acme..adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule applicationIsIndependent =
        noClasses()
            .that().resideInAPackage("com.acme..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.acme..adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "java.sql.."
            );
}
~~~

Điều chỉnh package pattern theo cấu trúc thực tế. Rule trên chỉ là ví dụ cho package layout tương ứng; hãy kiểm tra rule thực sự bắt được dependency vi phạm bằng một fixture nhỏ hoặc test rule trên code mẫu. Nếu legacy còn nhiều vi phạm, dùng baseline/ratchet đã review để chặn vi phạm mới, rồi giảm baseline theo từng lát cắt.

## 7. Kiểm thử hành vi trước khi đóng phạm vi

Architecture test không chứng minh policy đúng. Một use case vẫn cần test kết quả và side effect. Ví dụ:

~~~java
import example.application.ConfirmEnrollmentCommand;
import example.application.ConfirmEnrollmentResult;
import example.application.ConfirmEnrollmentUseCase;
import example.application.EnrollmentRepository;
import example.application.PaymentStatusReader;
import example.domain.Enrollment;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ConfirmEnrollmentReviewTest {
    static final class FakeEnrollmentRepository
            implements EnrollmentRepository {
        private final Enrollment stored;
        private int writes;

        FakeEnrollmentRepository(Enrollment stored) {
            this.stored = stored;
        }

        @Override
        public Optional<Enrollment> findById(String tenant, String id) {
            if (!stored.tenantId().equals(tenant)
                    || !stored.id().equals(id)) {
                return Optional.empty();
            }
            return Optional.of(stored);
        }

        @Override
        public void save(Enrollment enrollment) {
            writes++;
        }

        int saveCalls() { return writes; }
    }

@Test
void rejectsUnpaidEnrollmentWithoutChangingState() {
    var enrollment = new Enrollment(
        "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
    );
    var repository = new FakeEnrollmentRepository(enrollment);
    PaymentStatusReader payment = reference -> false;
    var useCase = new ConfirmEnrollmentUseCase(
        repository, payment, Clock.fixed(Instant.EPOCH, ZoneOffset.UTC)
    );

    var result = useCase.execute(
        new ConfirmEnrollmentCommand("tenant-1", "en-1")
    );

    assertEquals(new ConfirmEnrollmentResult.PaymentPending(), result);
    assertEquals(0, repository.saveCalls());
    assertEquals(Enrollment.Status.PENDING, enrollment.status());
}
~~~

Ví dụ dùng các domain/application types đã định nghĩa trong module; fake repository ở ngay trong test giữ bộ đếm write. Assertion kiểm tra ba điều: kết quả nghiệp vụ, không có write và entity giữ nguyên trạng thái. Chỉ assert kết quả trả về là chưa đủ nếu use case có side effect.

### Ma trận test khi review

| Loại test | Câu hỏi review |
| --- | --- |
| Domain unit | Invariant có được bảo vệ khi gọi trực tiếp entity không? |
| Use-case unit | Policy có chạy với fake ports mà không cần framework/database không? |
| Adapter integration | Mapping, transaction, timeout và lỗi công nghệ có đúng không? |
| Architecture test | Dependency direction và package/module boundary có được giữ không? |
| Composition/e2e | Các implementation thực tế có được wire đúng và luồng quan trọng có hoạt động không? |

Mỗi test phải có phạm vi rõ. Không dùng một test end-to-end chậm để thay cho hàng loạt unit test, cũng không dùng unit test fake để tuyên bố SQL mapping đã đúng.

## 8. Mẫu tổng hợp review khi đóng một đợt áp dụng

Dùng bản ghi ngắn dưới đây trong pull request hoặc biên bản review:

~~~markdown
## Phạm vi
- Module/use case:
- Adapter đã chuyển:
- Phần ngoài phạm vi:

## Quyết định
- ADR liên quan:
- Lý do chọn:
- Đánh đổi và điều kiện xem xét lại:

## Bằng chứng
- Domain/use-case tests:
- Adapter integration tests:
- Architecture rules:
- Composition/e2e tests:
- CI/build:

## Nợ kiến trúc còn lại
- ID, tác động, owner:
- Biện pháp giảm thiểu:
- Trigger/mốc xử lý:

## Kết luận
- Tiêu chí đạt:
- Tiêu chí chưa đạt và lý do:
- Rủi ro chấp nhận:
- Người chấp thuận ngoại lệ:
- Phạm vi tiếp theo:
~~~

Không đánh dấu “hoàn thành” nếu tiêu chí bắt buộc chưa đạt. Nếu nhóm chấp nhận một ngoại lệ, ghi rõ đó là quyết định có chủ đích và cập nhật sổ nợ; không âm thầm bỏ qua kết quả CI.

## 9. Khi nào có thể nói phạm vi đã hoàn thành?

Một phạm vi có thể được đóng khi:

1. Use case/domain trong phạm vi đã độc lập với framework/database theo Dependency Rule.
2. Hành vi quan trọng được bảo vệ bởi domain và use-case tests.
3. Adapter được kiểm thử ở ranh giới công nghệ thực tế.
4. Architecture rule chạy trong CI và không có vi phạm mới ngoài ngoại lệ được duyệt.
5. Composition root lắp đúng adapter và luồng quan trọng đã được kiểm tra.
6. ADR và sổ nợ phản ánh đúng trạng thái sau thay đổi.
7. Rủi ro còn lại có owner, cách giảm thiểu và trigger xử lý.

Đóng phạm vi không có nghĩa toàn bộ hệ thống đã “sạch” hoặc sẽ không cần thay đổi nữa. Nó có nghĩa phạm vi được nêu đã đáp ứng tiêu chí, các ngoại lệ đã minh bạch và nhóm có thể tiếp tục mở rộng theo cùng quy trình.

## 10. Checklist review cuối

- [ ] Phạm vi áp dụng được ghi rõ theo module/use case.
- [ ] Quyết định quan trọng có ADR, bối cảnh, đánh đổi và trigger xem xét lại.
- [ ] Nợ kiến trúc có ID, tác động, owner và cách giảm thiểu.
- [ ] Domain/use case không phụ thuộc framework hoặc database cụ thể.
- [ ] Domain, use-case, adapter và architecture tests đều có bằng chứng phù hợp.
- [ ] Dependency Rule được thực thi tự động trong CI.
- [ ] Composition root và luồng tích hợp đã được kiểm tra.
- [ ] Tiêu chí chưa đạt và rủi ro được công khai; không che bằng ngoại lệ rộng.
- [ ] Có người chịu trách nhiệm và phạm vi tiếp theo được xác định.

## Ghi nhớ

**Một đợt áp dụng Clean Architecture chỉ có thể được review tốt khi quyết định, nợ còn lại và tiêu chí hoàn thành đều nhìn thấy được.** ADR giải thích vì sao chọn cấu trúc; sổ nợ cho biết ngoại lệ nào đang được chấp nhận; test và tiêu chí đo được chứng minh phạm vi đã đạt đến đâu.

Hãy đóng theo phạm vi nhỏ, có bằng chứng và có owner. Không cần tuyên bố toàn hệ thống đã hoàn hảo; cần chứng minh phần đã chuyển tuân thủ hướng phụ thuộc, giữ hành vi và có kế hoạch rõ cho phần còn lại.
