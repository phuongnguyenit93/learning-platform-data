# Đo kết quả, siết quy tắc phụ thuộc và mở rộng tái cấu trúc theo giá trị mang lại

## Mục tiêu

Sau bài học, người học có thể:

- Thiết lập baseline trước khi tái cấu trúc và chọn chỉ số phản ánh đúng mục tiêu.
- Đo cả chất lượng kiến trúc lẫn hiệu quả thay đổi phần mềm.
- Đưa quy tắc Dependency Rule vào CI để ngăn vi phạm mới.
- Chọn lát cắt tiếp theo dựa trên giá trị nghiệp vụ, rủi ro và chi phí.
- Mở rộng từng bước mà vẫn giữ hành vi hiện tại và khả năng phát hành.

## 1. Đo trước khi kết luận tái cấu trúc thành công

Tái cấu trúc Clean Architecture không thành công chỉ vì số package tăng hoặc controller ngắn hơn. Cần đo xem thay đổi có làm hệ thống dễ hiểu, dễ kiểm thử và ít rủi ro hơn không.

Trước khi sửa, chọn một phạm vi có thể quan sát được, chẳng hạn luồng duyệt hóa đơn. Ghi nhận baseline:

| Nhóm | Chỉ số nên đo | Câu hỏi cần trả lời |
| --- | --- | --- |
| Phụ thuộc | Số dependency từ application sang framework; số chu trình package | Chính sách nghiệp vụ đang bị khóa vào đâu? |
| Khả năng thay đổi | Thời gian từ lúc bắt đầu sửa đến khi merge; số module phải sửa cho một yêu cầu | Một thay đổi nghiệp vụ lan rộng đến mức nào? |
| Kiểm thử | Thời gian chạy unit test; số test cần khởi động database/framework | Có thể xác minh policy nhanh và độc lập không? |
| Chất lượng | Defect hồi quy, change failure rate, số lần rollback | Thay đổi có an toàn hơn không? |
| Vận hành | Tỷ lệ lỗi, latency hoặc incident liên quan luồng đó | Tái cấu trúc có làm hành vi runtime xấu đi không? |

Đo cùng một cách trước và sau, trong điều kiện tương đương. Ví dụ, so sánh thời gian test trên cùng CI runner và cùng tập test; so sánh lead time của các thay đổi có độ phức tạp tương tự.

**Không dùng một chỉ số đơn lẻ làm mục tiêu.** Code coverage cao không chứng minh test có assertion tốt; số interface nhiều không chứng minh dependency direction đúng; số dòng giảm không chứng minh hệ thống dễ thay đổi.

## 2. Tạo baseline có thể kiểm chứng

Với một lát cắt, ghi rõ:

1. Phạm vi package/use case được đo.
2. Lệnh và môi trường chạy test.
3. Các dependency bị cấm và số vi phạm hiện có.
4. Một vài thay đổi gần đây cùng lead time và phạm vi file/module bị ảnh hưởng.
5. Lỗi hồi quy hoặc sự cố đã biết của luồng.

Ví dụ bảng theo dõi dưới đây chỉ minh họa cách trình bày; số liệu thực phải lấy từ repository và CI của nhóm:

| Chỉ số của luồng duyệt hóa đơn | Baseline | Sau lát cắt đầu tiên |
| --- | ---: | ---: |
| Application import Spring/JPA/HTTP | 7 | 0 |
| Package cycle liên quan application | 2 | 0 |
| Unit test use case cần Spring context | 4 | 0 |
| Thời gian chạy nhóm unit test | 48 giây | 9 giây |
| Module phải sửa cho thay đổi policy nhỏ | 5 | 2 |

Không tự suy ra rằng mọi chỉ số phải về 0. Ví dụ, adapter vẫn cần phụ thuộc framework; điều cần kiểm soát là chiều phụ thuộc từ lõi ra ngoài. Ghi rõ phạm vi và ngoại lệ để người khác có thể lặp lại phép đo.

## 3. Đo giá trị của một lát cắt tái cấu trúc

Ưu tiên nơi có thay đổi thường xuyên, rủi ro cao hoặc chi phí kiểm thử lớn. Một cách chấm điểm đơn giản:

**Ưu tiên = (giá trị giảm đau × mức tin cậy) / công sức dự kiến**

Đánh giá riêng rủi ro triển khai và khả năng rollback; điểm cao không tự động có nghĩa nên làm ngay nếu lát cắt ảnh hưởng luồng thanh toán hoặc dữ liệu quan trọng.

| Lát cắt | Giá trị kỳ vọng | Công sức | Rủi ro | Quyết định minh họa |
| --- | --- | --- | --- | --- |
| Tách policy duyệt hóa đơn khỏi controller | Cao, nhiều adapter dùng chung | Thấp | Thấp | Làm sớm |
| Thay ORM cho toàn bộ hệ thống | Chưa rõ lợi ích trước mắt | Rất cao | Cao | Chưa mở rộng |
| Tách client thuế thành output port | Cao, nhiều lỗi provider | Trung bình | Trung bình | Làm sau khi có test contract |
| Chia lại toàn bộ package theo layer | Lợi ích khó đo | Cao | Trung bình | Chờ bằng chứng cụ thể |

~~~mermaid
flowchart TD
    A["Thu thập baseline và điểm đau"] --> B["Xác định lát cắt nghiệp vụ"]
    B --> C["Ước lượng giá trị, effort, rủi ro"]
    C --> D{"Có giá trị và rollback được?"}
    D -- "Chưa" --> E["Thu thập thêm bằng chứng / hoãn"]
    D -- "Có" --> F["Characterization test"]
    F --> G["Tách port và adapter từng bước"]
    G --> H["Đo lại và chạy architecture rule"]
    H --> I{"Chỉ số tốt hơn, hành vi giữ nguyên?"}
    I -- "Chưa" --> J["Sửa lát cắt hoặc rollback"]
    I -- "Có" --> K["Ghi nhận kết quả, chọn lát cắt kế"]
~~~

## 4. Tái cấu trúc theo lát cắt dọc

Không cần chuyển cả ứng dụng sang cấu trúc mới trong một lần. Với luồng duyệt hóa đơn:

1. **Characterize behavior:** viết test ghi nhận các trường hợp hiện có: được duyệt, sai trạng thái, sai quyền, thuế không hợp lệ.
2. **Tạo application contract:** định nghĩa command, result và input port cho thao tác duyệt.
3. **Đưa policy vào lõi:** use case gọi repository port và tax-validation port; domain kiểm tra trạng thái và quyền.
4. **Tạo adapter:** JPA adapter triển khai repository port; HTTP adapter triển khai tax-validation port; inbound adapter ánh xạ principal thành ActorContext.
5. **Wire tại composition root:** đăng ký use case cùng các adapter.
6. **Chạy song song bằng bằng chứng:** unit test use case, adapter integration test và architecture test.
7. **Loại bỏ đường cũ:** chỉ xóa controller/service cũ sau khi caller đã chuyển và hành vi được xác nhận.

Mỗi bước nên tạo thay đổi nhỏ, review được và có thể rollback. Tránh vừa đổi schema database, vừa đổi API ngoài, vừa di chuyển toàn bộ policy nếu các thay đổi đó không bắt buộc cùng nhau.

## 5. Siết Dependency Rule bằng architecture test

Sau khi application đã độc lập, biến quy tắc thành kiểm tra tự động. Ví dụ ArchUnit cấm package application phụ thuộc Spring, ORM và HTTP framework:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme")
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule applicationMustNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("com.acme..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "javax.persistence..",
                "org.springframework.security.."
            );
}
~~~

Rule này kiểm tra dependency ở cấp bytecode/package; cần điều chỉnh package pattern theo cấu trúc thực tế. Nếu application cần một thư viện tiện ích thuần Java, đánh giá riêng xem nó có phải policy/framework detail hay không trước khi cho phép.

### Với legacy còn nhiều vi phạm

Không nhất thiết phải sửa hàng trăm vi phạm trong một pull request. Dùng quy tắc ratchet:

- Chụp baseline vi phạm đã review và lưu cùng repository.
- CI cho phép các vi phạm cũ đã được ghi nhận.
- Mọi dependency vi phạm mới làm build thất bại.
- Mỗi lần xử lý một lát cắt, xóa các vi phạm tương ứng khỏi baseline.
- Gắn owner, lý do và thời hạn cho ngoại lệ; không thêm wildcard miễn trừ toàn package.

ArchUnit có FreezingArchRule để đóng băng tập vi phạm hiện có và phát hiện vi phạm mới. Chỉ tạo baseline sau khi nhóm đã xem xét danh sách; nếu tự động chấp nhận mọi vi phạm ban đầu mà không review, ratchet có thể hợp thức hóa cả dependency nguy hiểm.

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.library.freeze.FreezingArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme")
class LegacyArchitectureRatchetTest {
    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule noNewFrameworkDependency =
        FreezingArchRule.freeze(
            noClasses()
                .that().resideInAPackage("com.acme..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                    "org.springframework..",
                    "org.hibernate..",
                    "jakarta.persistence.."
                )
        );
}
~~~

Commit violation store/baseline theo hướng dẫn phiên bản ArchUnit đang dùng. Khi nâng phiên bản hoặc đổi package, review diff baseline như review code; không xóa file baseline để làm CI xanh.

## 6. Kiểm thử chứng minh hành vi được giữ nguyên

Architecture test chứng minh chiều phụ thuộc, không chứng minh nghiệp vụ đúng. Một lát cắt cần ít nhất:

| Test | Bằng chứng |
| --- | --- |
| Characterization/regression | Kết quả nghiệp vụ trước và sau tương đương với các trường hợp đã ghi nhận |
| Use-case unit | Policy và side effect qua fake output port |
| Adapter integration | Mapping ORM/HTTP/security và transaction |
| Architecture test | Application không phụ thuộc framework; không phát sinh cycle |
| End-to-end chọn lọc | Luồng quan trọng vẫn hoạt động qua wiring thật |

Ví dụ test giữ nguyên kết quả của use case sau khi thay repository cụ thể bằng port:

~~~java
import example.application.*;
import example.domain.Invoice;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ApprovalRefactorRegressionTest {
    static final class FakeInvoiceRepository implements InvoiceRepository {
        private Invoice stored;

        FakeInvoiceRepository(Invoice initial) {
            this.stored = initial;
        }

        @Override
        public Optional<Invoice> findById(String tenantId, String invoiceId) {
            if (!stored.tenantId().equals(tenantId)
                    || !stored.id().equals(invoiceId)) {
                return Optional.empty();
            }
            return Optional.of(stored);
        }

        @Override
        public void save(Invoice invoice) {
            stored = invoice;
        }

        Invoice savedInvoice() {
            return stored;
        }
    }

@Test
void approvalResultAndPersistenceRemainStableAfterExtraction() {
    var repository = new FakeInvoiceRepository(
        invoicePendingFor("tenant-1", "approver-7")
    );
    TaxValidation tax = (id, amount, currency) -> true;
    ApproveInvoiceInputPort useCase =
        new ApproveInvoiceUseCase(repository, tax);

    var result = useCase.execute(
        new ApproveInvoiceCommand("inv-42"),
        new ActorContext("approver-7", "tenant-1")
    );

    assertEquals(
        new ApproveInvoiceResult.Approved("inv-42"), result
    );
    assertEquals(Invoice.Status.APPROVED,
        repository.savedInvoice().status());
}
~~~

Hàm invoicePendingFor là test fixture tạo một hóa đơn PENDING hợp lệ theo constructor/factory của domain hiện có. Test quan trọng phải kiểm tra cả kết quả trả về lẫn trạng thái đã lưu; chỉ kiểm tra method được gọi không chứng minh chuyển đổi nghiệp vụ thành công.

## 7. Đọc số liệu sau mỗi lát cắt

Sau khi merge, đo lại đúng phạm vi baseline và xem cả tác động phụ:

- Dependency từ application tới framework giảm hay chỉ bị chuyển sang một package khác nhưng vẫn nằm trong lõi?
- Số caller dùng chung input port tăng lên hay xuất hiện nhiều interface không có giá trị?
- Unit test có chạy nhanh và ổn định hơn không?
- Thay đổi policy có ít file/module hơn không?
- Lỗi hồi quy, thời gian review và thời gian triển khai có thay đổi không?
- Latency, error rate và tài nguyên runtime có bị ảnh hưởng bởi adapter/decorator mới không?

Ghi kết quả, cách đo và giới hạn dữ liệu. Một thay đổi có thể cải thiện dependency direction nhưng chưa giảm lead time ngay; khi đó ghi nhận đây là kết quả kiến trúc trung gian và tiếp tục quan sát các thay đổi tiếp theo.

## 8. Khi nào nên mở rộng?

Mở rộng khi lát cắt hiện tại:

- giữ được hành vi và có test bảo vệ;
- giảm được dependency hoặc phạm vi thay đổi đo được;
- có adapter và composition root hoạt động ổn định;
- có architecture rule ngăn vi phạm tái xuất hiện;
- có rollback path và owner chịu trách nhiệm.

Chọn lát cắt kế tiếp từ dữ liệu thay đổi thực tế: package có nhiều churn, module thường gây conflict, use case cần nhiều framework để test, hoặc dependency ngoài thường gây sự cố. Không tái cấu trúc mọi module chỉ để đồng nhất folder.

## 9. Checklist hoàn tất một lát cắt

- [ ] Baseline trước thay đổi có phạm vi và cách đo rõ.
- [ ] Characterization test bảo vệ hành vi hiện tại.
- [ ] Use case phụ thuộc port do application sở hữu.
- [ ] Adapter và composition root được wire rõ ràng.
- [ ] Unit, integration và architecture test phù hợp đều đạt.
- [ ] Không tạo dependency vi phạm mới; ngoại lệ có owner và lý do.
- [ ] Đã đo lại latency, test time, dependency và phạm vi thay đổi.
- [ ] Có ghi nhận kết quả, rủi ro còn lại và lát cắt tiếp theo.

## Ghi nhớ

**Tái cấu trúc có giá trị khi số liệu cho thấy việc thay đổi an toàn và ít tốn kém hơn, không phải khi sơ đồ package trông đẹp hơn.** Đo baseline, chọn lát cắt có giá trị, giữ hành vi bằng test, siết dependency bằng architecture rule và mở rộng khi kết quả đã được xác nhận.

Trong legacy system, ratchet giúp dừng vi phạm mới trong khi nhóm xử lý nợ kiến trúc từng phần. Mỗi ngoại lệ phải có chủ sở hữu; mỗi lát cắt phải tạo bằng chứng đủ rõ để quyết định bước tiếp theo.
