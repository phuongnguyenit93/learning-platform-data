# Kết quả kiểm thử kiến trúc và ranh giới mô-đun

Một bộ kiểm thử có thể chạy thành công và coverage vẫn cao, nhưng hệ thống vẫn dần mất cấu trúc nếu các mô-đun phụ thuộc lẫn nhau sai hướng. Ví dụ, mô-đun nghiệp vụ bắt đầu gọi trực tiếp cơ sở dữ liệu, lớp giao diện truy cập repository nội bộ của mô-đun khác, hoặc hai mô-đun tạo thành vòng phụ thuộc. Những thay đổi này có thể không làm unit test thất bại ngay lập tức, nhưng khiến việc thay thế, kiểm thử và phát triển từng phần ngày càng khó.

Kiểm thử kiến trúc giúp biến các nguyên tắc thiết kế thành quy tắc có thể kiểm tra tự động. Kết quả của chúng cung cấp bằng chứng về hướng phụ thuộc, giới hạn truy cập, hợp đồng giữa các mô-đun và các ràng buộc cấu trúc khác. Trong phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, bài học này trình bày cách thu thập và diễn giải bằng chứng kiểm thử kiến trúc, theo dõi ranh giới mô-đun và đưa các quy tắc phù hợp vào commit, pull request (PR) và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ranh giới mô-đun và các dạng phụ thuộc cần kiểm soát.
- Phân biệt kiểm thử kiến trúc với unit test, integration test và code coverage.
- Nhận diện các nguồn bằng chứng như kết quả architecture test, dependency graph, API contract và báo cáo CI.
- Đọc một vi phạm kiến trúc theo quy tắc, mô-đun nguồn, mô-đun đích và tác động.
- Thiết kế quy tắc để ngăn phụ thuộc sai hướng, vòng phụ thuộc và truy cập xuyên ranh giới.
- Quản lý vi phạm cũ, ngoại lệ và xu hướng chất lượng dựa trên bằng chứng.

## 2. Ranh giới mô-đun là gì?

Mô-đun là một phần của hệ thống được tổ chức quanh một trách nhiệm hoặc một nhóm khả năng liên quan. Tùy kiến trúc, mô-đun có thể là package, library, project trong build, service, bounded context hoặc thành phần triển khai riêng. Một ranh giới mô-đun xác định phần nào được sở hữu bên trong và phần nào được phép sử dụng từ bên ngoài.

Ranh giới thường được thể hiện qua một số khía cạnh:

- **Mã và phụ thuộc:** package, namespace, project reference, import và dependency giữa các thành phần.
- **API công khai:** interface, contract, event hoặc endpoint mà mô-đun cho phép bên khác sử dụng.
- **Dữ liệu và quyền sở hữu:** mô-đun nào sở hữu bảng dữ liệu, schema, trạng thái và quy tắc nghiệp vụ.
- **Luồng điều khiển:** mô-đun nào được gọi mô-đun nào, qua giao diện nào và theo hướng nào.
- **Triển khai và vận hành:** thành phần nào được build, phát hành, mở rộng hoặc giám sát độc lập.

Không phải mọi dự án đều cần tách thành nhiều service. Một ứng dụng nguyên khối dạng mô-đun (modular monolith) vẫn có thể có ranh giới rõ ràng nếu các package và project tuân thủ API và hướng phụ thuộc đã định nghĩa. Ranh giới có ý nghĩa khi nó giúp giới hạn thay đổi, giữ trách nhiệm rõ ràng và cho phép kiểm thử từng phần.

### Ví dụ về hướng phụ thuộc

Trong kiến trúc phân lớp hoặc hexagonal, mô-đun nghiệp vụ thường không nên phụ thuộc trực tiếp vào chi tiết triển khai như web framework, database driver hoặc client của nhà cung cấp. Thay vào đó, mô-đun nghiệp vụ định nghĩa abstraction cần thiết; adapter ở lớp ngoài triển khai abstraction đó.

```mermaid
flowchart TD
    WEB[Web / API adapter] --> APP[Application]
    DB[Database adapter] --> PORT[Port / interface]
    APP --> DOMAIN[Domain]
    APP --> PORT
    PORT -. được định nghĩa gần application .-> APP
    DOMAIN -. không phụ thuộc .-> WEB
    DOMAIN -. không phụ thuộc .-> DB
```

Sơ đồ mô tả một nguyên tắc phổ biến: chi tiết ở bên ngoài có thể phụ thuộc vào abstraction bên trong, trong khi logic nghiệp vụ không cần biết chi tiết hạ tầng. Hướng phụ thuộc chính xác phải theo kiến trúc đã chọn; không nên áp dụng máy móc một sơ đồ cho mọi hệ thống.

## 3. Kiểm thử kiến trúc kiểm tra điều gì?

Kiểm thử kiến trúc (architecture test) là các kiểm tra tự động xác nhận mã và cấu trúc hệ thống tuân theo những quy tắc kiến trúc đã công bố. Các quy tắc thường được biểu diễn dưới dạng điều kiện có thể kiểm tra trên source code, bytecode, dependency graph, build graph, API hoặc cấu hình triển khai.

Các nhóm kiểm tra thường gặp:

| Nhóm kiểm tra | Điều cần xác minh | Ví dụ vi phạm |
|---|---|---|
| **Hướng phụ thuộc** | Mô-đun chỉ phụ thuộc vào những lớp hoặc thành phần được phép. | Domain import trực tiếp database adapter. |
| **Phân lớp** | Các lớp thuộc tầng nào chỉ gọi tầng được cho phép. | Controller gọi thẳng persistence implementation. |
| **Vòng phụ thuộc** | Dependency graph không có chu trình bị cấm. | Module A phụ thuộc B, B lại phụ thuộc A. |
| **API công khai** | Mô-đun khác chỉ truy cập qua contract đã công bố. | Module khác import class nội bộ hoặc package implementation. |
| **Quyền sở hữu dữ liệu** | Một mô-đun không truy cập trực tiếp schema hoặc repository nội bộ của mô-đun khác. | Billing đọc trực tiếp bảng nội bộ của Customer. |
| **Ràng buộc công nghệ** | Chỉ thành phần được phép mới dùng framework hoặc thư viện nhất định. | Domain phụ thuộc web framework. |
| **Contract giữa thành phần** | Request, response, event và schema tương thích với contract. | Producer đổi trường bắt buộc nhưng consumer chưa cập nhật. |
| **Cấu trúc build/triển khai** | Project reference, package hoặc deployment unit tuân thủ quy tắc. | Một library dùng chung kéo theo dependency chỉ dành cho ứng dụng cụ thể. |

Kiểm thử kiến trúc có thể chạy trên từng commit hoặc PR, giống các kiểm tra tự động khác. Một số quy tắc kiểm tra mã tĩnh nhanh; một số cần build hoặc khởi chạy thành phần để xác minh contract và hành vi tích hợp.

## 4. Phân biệt architecture test với các loại kiểm thử khác

Các loại kiểm thử bổ sung cho nhau vì chúng trả lời các câu hỏi khác nhau.

| Loại kiểm thử | Câu hỏi chính | Bằng chứng thường có |
|---|---|---|
| **Unit test** | Một hàm hoặc đối tượng có hành xử đúng với đầu vào đã cho không? | Test case, assertion, kết quả pass/fail và log. |
| **Integration test** | Các thành phần khi kết hợp có giao tiếp và hoạt động đúng không? | Kết quả gọi API, truy vấn, message, log và trạng thái test. |
| **Contract test** | Producer và consumer có tuân thủ cùng một giao kèo dữ liệu/giao tiếp không? | Contract, schema, compatibility result và test report. |
| **Architecture test** | Mã và thành phần có tuân thủ cấu trúc, hướng phụ thuộc và ranh giới đã định nghĩa không? | Architecture rule, dependency path, module pair và kết quả vi phạm. |
| **End-to-end test** | Một luồng nghiệp vụ xuyên hệ thống có hoàn thành đúng không? | Kết quả luồng, trạng thái hệ thống và log liên quan. |

Code coverage cho biết phần mã nào được thực thi trong test theo phương pháp đo của công cụ. Coverage cao không chứng minh ranh giới mô-đun đúng. Một architecture test có thể chỉ gồm vài quy tắc nhưng bắt được phụ thuộc sai hướng mà hàng nghìn unit test không phát hiện. Ngược lại, architecture test đạt không chứng minh nghiệp vụ hoặc runtime behavior chính xác.

## 5. Nguồn bằng chứng về kiến trúc

Không nên dựa vào một dấu tick “Architecture tests passed” mà không biết quy tắc nào đã chạy và phạm vi nào được kiểm tra. Một bộ bằng chứng hữu ích thường kết hợp nhiều nguồn.

### Kết quả architecture test

Đây là bằng chứng trực tiếp rằng các quy tắc kiến trúc tự động đã được thực thi. Báo cáo nên thể hiện:

- Tên rule và mục đích của rule.
- Trạng thái pass/fail và số lượng vi phạm.
- Thành phần hoặc lớp nguồn và đích tạo ra phụ thuộc.
- Đường dẫn file, package hoặc module liên quan.
- Phiên bản test, cấu hình và commit được kiểm tra.
- Thời điểm chạy và liên kết đến log chi tiết.

### Dependency graph

Dependency graph mô tả quan hệ phụ thuộc giữa package, project, module hoặc service. Nó giúp nhận diện vòng phụ thuộc, thành phần có quá nhiều phụ thuộc đi vào/đi ra và các liên kết xuyên ranh giới. Graph có giá trị khi có thể truy về source hoặc build metadata và được tạo từ đúng commit.

### API và contract report

Với module hoặc service giao tiếp qua API, bằng chứng có thể gồm OpenAPI specification, schema event, contract test, kết quả kiểm tra backward compatibility và danh sách consumer bị ảnh hưởng. Chỉ có tài liệu API chưa đủ chứng minh implementation đang tuân thủ contract; cần so sánh contract với code hoặc chạy test tương ứng.

### Build và module metadata

Các tệp cấu hình build, project reference và dependency declaration thể hiện quan hệ ở cấp compile/build. Đây là nguồn hữu ích để phát hiện một mô-đun kéo dependency không được phép hoặc một thư viện dùng chung phụ thuộc vào ứng dụng cụ thể.

### Báo cáo CI và lịch sử thay đổi

CI cung cấp ngữ cảnh cho kết quả: commit SHA, PR, branch, job, phiên bản tool, trạng thái build/test và artifact. Lịch sử theo thời gian cho biết vi phạm nào mới xuất hiện, vi phạm nào đã được sửa và module nào thường xuyên phá vỡ quy tắc.

### Quyết định kiến trúc và quyền sở hữu

Architecture Decision Record (ADR), sơ đồ context/container, tài liệu API và danh sách owner giải thích vì sao ranh giới tồn tại, ai chịu trách nhiệm và ngoại lệ nào được chấp thuận. Những tài liệu này là bằng chứng về ý định thiết kế; kiểm thử tự động và báo cáo thực thi cung cấp bằng chứng về trạng thái hiện tại. Cần đối chiếu cả hai.

## 6. Viết quy tắc kiểm thử ranh giới mô-đun

Quy tắc tốt phải mô tả rõ nguồn, đích, loại phụ thuộc và ngoại lệ. Tránh các quy tắc quá rộng như “các module phải độc lập” vì không thể xác định chính xác pass/fail.

Ví dụ về các quy tắc có thể kiểm tra:

1. Domain không import web framework, database driver hoặc messaging client.
2. Module `orders` chỉ truy cập API công khai của `customers`, không import package `customers.internal`.
3. Dependency graph giữa các module nghiệp vụ không có chu trình.
4. Adapter triển khai port được định nghĩa bởi application/domain theo hướng phụ thuộc đã thống nhất.
5. Chỉ module sở hữu dữ liệu mới được ghi trực tiếp vào schema tương ứng.
6. Contract API công khai phải tương thích với consumer hiện tại hoặc có phiên bản thay đổi rõ ràng.

### Ví dụ với ArchUnit trong Java

Đoạn mã sau minh họa một architecture test ngăn package domain phụ thuộc vào adapter và hạ tầng. Tên package cần điều chỉnh theo cấu trúc thật của ứng dụng.

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ArchitectureTest {
    @Test
    void domainMustNotDependOnAdaptersOrInfrastructure() {
        JavaClasses classes = new ClassFileImporter()
            .importPackages("com.acme");

        ArchRule rule = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..adapter..", "..infrastructure..");

        rule.check(classes);
    }
}
```

Test này kiểm tra dependency tĩnh giữa các class được import. Nó không xác minh mọi luồng gọi runtime, quyền sở hữu dữ liệu hoặc giao tiếp qua message broker. Những yêu cầu đó cần kiểm thử hoặc kiểm soát bổ sung phù hợp.

### Ví dụ quy tắc ở cấp module

Giả sử hệ thống có ba mô-đun `orders`, `customers` và `payments`. Nhóm có thể quy định:

| Module nguồn | Được phụ thuộc vào | Không được phụ thuộc vào |
|---|---|---|
| `orders` | API công khai của `customers`, API công khai của `payments`, shared kernel nhỏ đã thống nhất. | Package nội bộ, repository hoặc database schema riêng của `customers` và `payments`. |
| `customers` | Các thư viện nền tảng dùng chung đã được phê duyệt. | `orders` và `payments` nếu thiết kế không quy định chiều phụ thuộc đó. |
| `payments` | API công khai hoặc event contract được công bố. | Class implementation nội bộ của `orders` hoặc `customers`. |

Đây chỉ là ví dụ. Hướng phụ thuộc phải xuất phát từ domain boundary và quyết định kiến trúc của dự án. Nếu hai mô-đun thực sự cần trao đổi, hãy xác định contract, owner và cách xử lý version thay vì thêm một dependency trực tiếp tùy tiện.

## 7. Đọc một kết quả kiểm thử kiến trúc

Khi architecture test thất bại, hãy xem kết quả như một bằng chứng cần phân tích. Không nên chỉ nhìn số lượng lỗi hoặc sửa code theo gợi ý máy móc.

Giả sử CI trả về:

```text
Rule: DomainMustNotDependOnInfrastructure
Status: FAILED
Source: com.acme.orders.domain.OrderPolicy
Target: com.acme.shared.infrastructure.DatabaseConfig
Dependency: field type reference
Commit: 4f2a91c
```

Đọc kết quả theo trình tự:

1. **Xác định rule.** Quy tắc nào thất bại và mục tiêu thiết kế của nó là gì?
2. **Xác định nguồn và đích.** Class hoặc module nào tạo phụ thuộc? Phụ thuộc trực tiếp hay qua một đường dẫn trung gian?
3. **Xác minh bằng source/graph.** Mở dòng mã, import, project reference hoặc dependency path để hiểu vì sao quan hệ xuất hiện.
4. **Đánh giá ý nghĩa.** Đây là lỗi thiết kế thật, cấu hình quét sai, class được sinh tự động hay ngoại lệ hợp lệ đã được phê duyệt?
5. **Chọn cách xử lý.** Đưa interface về đúng abstraction, di chuyển implementation, dùng API công khai hoặc cập nhật quy tắc nếu quy tắc đã lỗi thời.
6. **Chạy lại test.** Xác nhận vi phạm đã biến mất và các test liên quan vẫn đạt.

Một kết quả fail không luôn đồng nghĩa kiến trúc đã bị phá vỡ. Công cụ có thể quét nhầm generated code, áp dụng pattern package không chính xác hoặc không hiểu một ranh giới được biểu diễn bằng cơ chế khác. Tuy nhiên, không nên gắn nhãn false positive chỉ để làm pipeline xanh; cần có bằng chứng và quyết định được ghi lại.

## 8. Đánh giá chất lượng của chính bằng chứng

Một báo cáo chỉ hữu ích khi người khác có thể truy vết, tái hiện và hiểu được kết quả. Hãy đánh giá bằng chứng theo các tiêu chí sau:

| Tiêu chí | Dấu hiệu tốt | Dấu hiệu yếu |
|---|---|---|
| **Nguồn gốc** | Gắn với commit SHA, branch, PR và job cụ thể. | Không rõ báo cáo thuộc phiên bản mã nào. |
| **Phạm vi** | Nêu rõ module, package, file, loại dependency và phần bị loại trừ. | Không rõ công cụ đã quét những gì. |
| **Quy tắc** | Có tên, mô tả, owner và lý do kiến trúc. | Chỉ có thông báo “architecture failed”. |
| **Tái lập** | Có phiên bản tool, cấu hình và lệnh chạy. | Chỉ có ảnh chụp hoặc kết quả không có ngữ cảnh. |
| **Khả năng hành động** | Nêu nguồn, đích, đường phụ thuộc và cách mở chi tiết. | Chỉ có tổng số violation. |
| **Tính nhất quán** | Dùng cùng quy tắc ở IDE/CI hoặc giải thích rõ khác biệt. | Máy cá nhân và CI liên tục cho kết quả trái ngược. |
| **Lịch sử** | Có thể so sánh vi phạm mới, đã sửa và còn tồn tại. | Mỗi lần chạy ghi đè kết quả cũ mà không lưu xu hướng. |

Không nên dùng số lượng architecture test làm thước đo duy nhất. Mười quy tắc rõ ràng, có owner và bảo vệ các ranh giới quan trọng có thể hữu ích hơn hàng trăm quy tắc trùng lặp hoặc không ai hiểu.

## 9. Đưa kiểm thử kiến trúc vào commit, PR và CI

Các quy tắc kiến trúc cần được thực thi thường xuyên để không biến thành tài liệu chỉ đọc.

### Trong IDE và trước commit

Nếu công cụ hỗ trợ, lập trình viên có thể chạy nhanh các kiểm tra phụ thuộc cho module đang sửa. Trước commit, chạy các architecture test phù hợp với thay đổi hoặc ít nhất chạy bộ kiểm tra cục bộ có thời gian phản hồi chấp nhận được. Lưu ý rằng kết quả cục bộ chỉ có giá trị khi phiên bản và cấu hình gần với CI.

### Trong pull request

CI nên chạy các quy tắc có khả năng phát hiện thay đổi ranh giới do PR tạo ra. Kết quả cần gắn với commit của PR và cung cấp đường dẫn đến báo cáo. Một PR có thể bị chặn nếu tạo phụ thuộc bị cấm, vòng dependency hoặc phá vỡ contract quan trọng.

### Sau merge

Chạy lại kiểm tra trên nhánh chính để xác nhận trạng thái tích hợp. Lưu kết quả để theo dõi các vi phạm tồn tại, thay đổi số lượng dependency, xu hướng module có nhiều liên kết và các ngoại lệ cần xem xét lại.

Luồng tham chiếu:

```mermaid
flowchart TD
    A[Thay đổi module hoặc dependency] --> B[Build và architecture tests]
    B --> C{Các quy tắc kiến trúc đạt?}
    C -- Không --> D[Đọc rule và dependency path]
    D --> E[Sửa thiết kế hoặc đề xuất ngoại lệ có căn cứ]
    E --> B
    C -- Có --> F[Review PR và các kiểm tra khác]
    F --> G[Merge]
    G --> H[Kiểm tra nhánh chính và lưu bằng chứng]
    H --> I[Theo dõi xu hướng ranh giới mô-đun]
```

Không phải mọi quy tắc đều cần chặn merge. Có thể chia thành:

- **Blocking rule:** bảo vệ ranh giới cốt lõi, ngăn phụ thuộc sai hướng, vòng phụ thuộc hoặc vi phạm contract nghiêm trọng.
- **Advisory rule:** cảnh báo về coupling, kích thước mô-đun hoặc xu hướng cần review thêm.
- **Scheduled check:** quét rộng hoặc phân tích tốn thời gian được chạy theo lịch hoặc trước phát hành.

Phân loại cần dựa trên tác động và độ tin cậy của quy tắc. Nếu một blocking rule thường xuyên báo sai, hãy sửa rule hoặc phạm vi quét; đừng để nhóm quen với việc bỏ qua cảnh báo.

## 10. Xử lý vi phạm kiến trúc cũ

Một codebase lâu năm có thể đã có nhiều vi phạm trước khi architecture test được thiết lập. Yêu cầu sửa toàn bộ ngay trong một lần có thể tạo ra thay đổi lớn và rủi ro. Có thể bắt đầu bằng baseline:

1. Chạy kiểm tra trên nhánh chính và lưu danh sách vi phạm theo commit.
2. Xác minh các phát hiện, loại bỏ lỗi cấu hình và phân loại rủi ro.
3. Ưu tiên vi phạm làm đảo hướng phụ thuộc, phá vỡ ownership hoặc tạo coupling nguy hiểm.
4. Đặt gate để không cho phép PR tạo thêm vi phạm mới ở các ranh giới quan trọng.
5. Tạo backlog có owner, mức ưu tiên và thời hạn xem xét cho phần nợ cũ.
6. Theo dõi số vi phạm cũ giảm dần và kiểm tra lại baseline khi cấu trúc thay đổi có chủ đích.

Baseline cần được quản lý minh bạch. Không nên cập nhật baseline để che đi vi phạm mới hoặc làm số liệu giảm giả tạo. Khi một quy tắc thay đổi, ghi lại lý do, phạm vi ảnh hưởng và thời điểm áp dụng.

## 11. Ngoại lệ và false positive

Một số ngoại lệ có thể hợp lệ, chẳng hạn adapter tương thích ngược trong giai đoạn chuyển đổi hoặc module tích hợp bên ngoài phải dùng một API đặc thù. Ngoại lệ cần có phạm vi hẹp và thông tin đủ để xem xét lại:

- Rule được miễn và thành phần bị ảnh hưởng.
- Lý do kỹ thuật và bằng chứng cho thấy ngoại lệ cần thiết.
- Người phê duyệt hoặc owner chịu trách nhiệm.
- Thời hạn, điều kiện kết thúc hoặc ngày xem xét lại.
- Issue/backlog liên quan nếu ngoại lệ chỉ là giải pháp tạm thời.

Nếu phát hiện là false positive, hãy kiểm tra thuật toán quét, pattern package, generated code, dependency metadata hoặc contract. Sau khi điều chỉnh, chạy lại trên ví dụ đã gây báo sai và các trường hợp liên quan để tránh vô tình nới lỏng toàn bộ quy tắc.

## 12. Ví dụ thực tế: ngăn truy cập xuyên ranh giới

Giả sử ứng dụng có ba mô-đun `orders`, `customers` và `payments`. Mô-đun `customers` sở hữu dữ liệu khách hàng và công bố API tra cứu. Một PR trong `orders` thêm đoạn mã import trực tiếp `customers.internal.CustomerRepository` để lấy dữ liệu.

Unit test của `orders` vẫn có thể đạt vì test dùng mock repository. Integration test có thể cũng chạy thành công trong môi trường hiện tại. Nhưng architecture test phát hiện package nội bộ của `customers` bị truy cập từ bên ngoài. Đây là bằng chứng cho thấy ranh giới mô-đun bị phá vỡ.

Nhóm xử lý bằng cách gọi API công khai đã được công bố hoặc bổ sung một contract phù hợp do `customers` sở hữu. Sau đó chạy lại architecture test, contract test và các test liên quan. Báo cáo CI lưu rule đã chạy, đường phụ thuộc trước khi sửa và kết quả sau khi sửa. Reviewer có thể xác nhận thay đổi đã tuân thủ ranh giới và không tạo một phụ thuộc nội bộ mới.

Ví dụ cũng cho thấy architecture test không thay thế test nghiệp vụ. Nó bảo vệ cấu trúc phụ thuộc; unit/integration/contract test xác minh hành vi và giao tiếp của thành phần.

## 13. Checklist đánh giá bằng chứng kiến trúc

### Quy tắc và ranh giới

- [ ] Mỗi mô-đun có trách nhiệm và owner được xác định.
- [ ] API công khai và package nội bộ được phân biệt rõ.
- [ ] Hướng phụ thuộc được mô tả và có quy tắc kiểm tra tự động.
- [ ] Vòng phụ thuộc và truy cập xuyên ranh giới quan trọng được phát hiện.
- [ ] Quy tắc phản ánh kiến trúc đã chọn và có lý do rõ ràng.

### Chất lượng kết quả

- [ ] Báo cáo gắn với commit, PR, phiên bản tool và cấu hình.
- [ ] Có tên rule, trạng thái, module nguồn/đích và đường phụ thuộc.
- [ ] Phạm vi quét và các phần loại trừ được công bố.
- [ ] Có thể mở log, dependency graph hoặc contract report để xác minh.
- [ ] Kết quả có thể tái lập và so sánh giữa các lần chạy.

### Tích hợp và cải tiến

- [ ] Các blocking rule chạy trong CI trước merge.
- [ ] Quy tắc advisory và scheduled check có nơi theo dõi.
- [ ] Vi phạm cũ có baseline, owner và kế hoạch giảm dần.
- [ ] Ngoại lệ có lý do, người phê duyệt và thời hạn xem xét.
- [ ] Sau merge, kết quả được lưu để theo dõi xu hướng ranh giới mô-đun.

Kết quả kiểm thử kiến trúc có giá trị khi nó nối được một nguyên tắc thiết kế với một quy tắc thực thi và bằng chứng có thể truy vết. Khi ranh giới mô-đun được định nghĩa rõ, kiểm tra tự động chạy đều đặn và vi phạm được xử lý minh bạch, nhóm có thể phát hiện coupling không mong muốn sớm hơn và giữ cấu trúc hệ thống ổn định qua từng thay đổi.
