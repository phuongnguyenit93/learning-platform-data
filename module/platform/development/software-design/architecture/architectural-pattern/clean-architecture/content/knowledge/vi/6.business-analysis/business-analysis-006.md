# Xác định dữ liệu cần đọc, dữ liệu cần ghi và hệ thống cần tương tác

## 1. Vì sao phân tích dữ liệu và tương tác phải đi trước sơ đồ tầng?

Một nhóm phát triển nhận yêu cầu: **“Cho phép học viên ghi danh vào một khóa học nếu đã hoàn thành các khóa tiên quyết và có quyền truy cập phù hợp.”** Nhóm có thể lập tức tạo `EnrollmentController`, `EnrollmentService` và `EnrollmentRepository`. Nhưng ba tên lớp đó chưa trả lời được:

- Hệ thống phải **đọc** những dữ liệu nào để quyết định học viên đủ điều kiện?
- Quy tắc nào là **chính sách nghiệp vụ**, quy tắc nào thuộc về nguồn dữ liệu?
- Khi ghi danh thành công, hệ thống phải **ghi** những gì và bảo đảm điều gì không bị ghi hai lần?
- Những quyết định nào cần hỏi **hệ thống khác**, ví dụ dịch vụ quản lý quyền truy cập gói học?
- Nếu hệ thống bên ngoài chậm, mất kết nối hoặc trả kết quả không chắc chắn, use case xử lý thế nào?

Nếu các câu hỏi này chưa rõ, lớp và interface được tạo ra rất dễ phản chiếu bảng SQL, HTTP endpoint hoặc SDK hiện có, thay vì phản ánh nhiệm vụ nghiệp vụ.

Trong Clean Architecture, phân tích nghiệp vụ xác định **dữ liệu, quy tắc, kết quả và tác dụng phụ** trước; sau đó mới thiết kế **entity/domain policy, use case, boundary, adapter và composition root**. Dependency Rule yêu cầu các phụ thuộc ở mức mã nguồn hướng từ cơ chế bên ngoài vào chính sách bên trong. Việc liệt kê đúng các nhu cầu đọc, ghi và giao tiếp giúp ta đặt các port ở phía application và giữ SQL, HTTP, message broker, framework hoặc SDK khỏi chính sách.

> **Phạm vi:** Bài học tập trung vào cách tìm nhu cầu I/O của một use case và biến chúng thành các ranh giới có ý nghĩa. Đọc dữ liệu không đồng nghĩa với một lệnh SQL `SELECT`; ghi dữ liệu không đồng nghĩa với HTTP `POST`; tương tác ngoài không nhất thiết là một microservice.

## 2. Ba câu hỏi phân tích khác nhau

| Câu hỏi | Ý nghĩa nghiệp vụ | Ví dụ khi ghi danh khóa học |
| --- | --- | --- |
| **Cần đọc gì?** | Thông tin nào phải biết để đưa ra quyết định, và nguồn nào chịu trách nhiệm về sự thật đó? | Khóa tiên quyết, khóa đã hoàn thành, trạng thái khóa học, ghi danh hiện có |
| **Cần ghi gì?** | Khi hành động thành công, trạng thái nghiệp vụ nào thay đổi và phải duy trì bất biến nào? | Bản ghi ghi danh duy nhất; dấu vết sự kiện ghi danh phục vụ thông báo |
| **Cần tương tác với ai?** | Năng lực nào do hệ thống khác sở hữu và điều kiện giao tiếp nào ảnh hưởng đến quyết định? | Hệ thống quản lý quyền theo gói đăng ký, dịch vụ gửi thông báo |

Một thao tác có thể thuộc **nhiều nhóm**. Gọi API để tra quyền truy cập vừa là *đọc một thông tin* vừa là *tương tác với hệ thống bên ngoài*. Lưu sự kiện vào outbox vừa là *ghi dữ liệu* vừa chuẩn bị một *tương tác bất đồng bộ*. Không nên buộc mỗi thao tác phải thuộc đúng một loại.

### 2.1. Phân biệt dữ liệu đầu vào với dữ liệu cần truy xuất

Use case nhận `learnerId` và `courseId` từ tầng giao tiếp không có nghĩa nó đã có đầy đủ thông tin để quyết định ghi danh. Học viên có thể gửi mã khóa học, nhưng trạng thái khóa học và các điều kiện học tiên quyết phải được tra từ nguồn có thẩm quyền.

Tương tự, danh tính đã xác thực do adapter hoặc cơ chế xác thực cung cấp khác với một `learnerId` tùy ý lấy từ JSON do người dùng gửi. Cần phân tích **nguồn đáng tin** của mỗi trường dữ liệu, tránh để use case đưa ra quyết định dựa trên thông tin khách hàng tự khai khi thông tin ấy phải được xác minh.

### 2.2. Phân biệt nhu cầu nghiệp vụ với cách hiện thực

Yêu cầu **“biết học viên đã hoàn thành khóa tiên quyết chưa”** là nhu cầu nghiệp vụ. Cách triển khai có thể là đọc SQL, gọi API tiến độ học tập hoặc nhận một snapshot đã được cập nhật định kỳ.

Port ở phía trong nên mô tả điều cần biết; adapter phía ngoài quyết định cách lấy thông tin. Nếu application nhận `Prisma.LearningProgress` hoặc gọi `GET /v2/completions?user=...` trực tiếp, chi tiết hạ tầng đã vượt ranh giới.

## 3. Xuất phát từ một use case có điều kiện chấp nhận rõ ràng

Giả định một nền tảng học tập có chức năng **Ghi danh khóa học** với các quy tắc được xác nhận:

1. Khóa học phải tồn tại và đang mở đăng ký.
2. Một học viên không được có hai bản ghi ghi danh cho cùng một khóa.
3. Học viên phải hoàn thành tất cả khóa tiên quyết.
4. Với khóa học yêu cầu gói trả phí, học viên phải có quyền truy cập còn hiệu lực theo hệ thống quản lý gói học.
5. Khi ghi danh mới thành công, hệ thống phải lưu bản ghi và ghi nhận sự kiện để gửi thông báo sau đó.
6. Nếu thông báo chậm hoặc nhà cung cấp email bị lỗi, bản ghi ghi danh đã cam kết không được tự ý mất đi.

Chúng ta cố ý **không** giả định hệ thống có số chỗ học hữu hạn, hàng đợi duyệt thủ công, thanh toán ngay khi ghi danh hoặc cơ chế đóng học phí trả góp. Những yêu cầu chưa được xác nhận không nên tự động xuất hiện trong thiết kế.

### 3.1. Kịch bản chính

**Tác nhân:** học viên đã đăng nhập.

**Đầu vào nghiệp vụ:** định danh học viên được xác thực, mã khóa học muốn ghi danh và mã yêu cầu để truy vết.

**Đầu ra:** một trong các kết quả có nghĩa như `ENROLLED`, `ALREADY_ENROLLED`, `COURSE_NOT_FOUND`, `ENROLLMENT_CLOSED`, `MISSING_PREREQUISITE` hoặc `SUBSCRIPTION_REQUIRED`. Lỗi hạ tầng và tình huống kết quả chưa chắc chắn cần được xử lý riêng, không giả làm từ chối nghiệp vụ.

**Hậu điều kiện khi thành công:** tồn tại tối đa một bản ghi ghi danh cho cặp học viên/khóa học; nếu đây là lần ghi danh mới, dấu vết sự kiện liên quan được ghi bền vững để tiến trình thông báo xử lý.

### 3.2. Luồng nghiệp vụ trước khi thiết kế code

```mermaid
flowchart TD
    A["Nhận yêu cầu và danh tính đã xác thực"] --> B["Tìm khóa học và quy tắc ghi danh"]
    B --> C{Khóa học tồn tại?}
    C -- Không --> X["COURSE_NOT_FOUND"]
    C -- Có --> D["Kiểm tra ghi danh hiện có"]
    D --> E{Đã ghi danh?}
    E -- Có --> Y["ALREADY_ENROLLED"]
    E -- Không --> F{Đang mở ghi danh?}
    F -- Không --> Z["ENROLLMENT_CLOSED"]
    F -- Có --> G["Đọc kết quả hoàn thành khóa tiên quyết"]
    G --> H{Đủ tiên quyết?}
    H -- Không --> R["MISSING_PREREQUISITE"]
    H -- Có --> I{Cần gói học trả phí?}
    I -- Có --> J["Kiểm tra quyền truy cập qua hệ thống gói học"]
    J --> K{Có quyền truy cập?}
    K -- Không --> S["SUBSCRIPTION_REQUIRED"]
    K -- Có --> L["Ghi danh có kiểm soát trùng lặp và ghi nhận sự kiện"]
    I -- Không --> L
    L --> M{Đã tồn tại do yêu cầu đồng thời?}
    M -- Có --> Y
    M -- Không --> N["ENROLLED"]
```

Sơ đồ diễn đạt **quyết định nghiệp vụ** và **nhu cầu đọc/ghi**. Nó không yêu cầu các nút trở thành từng lớp hoặc từng service. Đáng chú ý, việc kiểm tra trùng lặp trước khi ghi chỉ giúp đưa ra phản hồi sớm; để an toàn trước hai yêu cầu đồng thời, **bước ghi phải tự bảo đảm không tạo bản ghi trùng**.

## 4. Lập bảng dữ liệu cần đọc

Với từng dữ liệu, nên ghi rõ: *được dùng cho quyết định nào, nguồn sự thật ở đâu, độ mới cần thiết và trường hợp thiếu dữ liệu được hiểu ra sao*.

| Dữ liệu đọc | Dùng để quyết định | Nguồn chịu trách nhiệm | Điều kiện cần làm rõ |
| --- | --- | --- | --- |
| Khóa học tồn tại, đang mở đăng ký | Có thể bắt đầu quy trình ghi danh? | Danh mục khóa học | Khóa bị ẩn/xóa có khác khóa chưa tồn tại không? |
| Danh sách mã khóa tiên quyết | Quy tắc đủ điều kiện | Danh mục/chính sách khóa học | Danh sách rỗng có nghĩa không có tiên quyết? |
| Danh sách khóa học đã hoàn thành | Đã thỏa tiên quyết? | Hệ thống tiến độ học tập | “Hoàn thành” có cần đạt điểm tối thiểu không? |
| Bản ghi ghi danh hiện có | Có cần tạo mới? | Nguồn lưu ghi danh | Thế nào là đã ghi danh: active, cancelled, pending? |
| Quyền truy cập gói trả phí | Có quyền ghi danh khóa tính phí? | Hệ thống quản lý gói học | Quyền truy cập tính tại thời điểm nào? Có dùng cache không? |
| Danh tính và quyền của người gọi | Được phép thực hiện yêu cầu? | Authentication/authorization boundary | Ai có quyền ghi danh hộ người khác? |

Bảng này đồng thời chỉ ra chỗ cần **làm rõ yêu cầu**. Ví dụ, khóa học đã hủy trước đây có được ghi danh lại hay không làm thay đổi cả quy tắc kiểm tra tồn tại và bất biến lưu trữ. Nếu chưa có câu trả lời, ghi thành câu hỏi mở trong phân tích; đừng âm thầm quyết định bằng một truy vấn SQL.

### 4.1. Nguồn sự thật và bản sao đọc

Một hệ thống có thể có nhiều bản sao của cùng thông tin: bảng dữ liệu gốc, cache, search index, read model và sự kiện đã đồng bộ. Hãy chỉ rõ đâu là **source of truth** và đâu chỉ là bản sao phục vụ tốc độ.

Ví dụ, quyền gói học từ một read model cập nhật chậm có thể không phù hợp nếu yêu cầu “ngừng quyền ngay khi hủy gói”. Ngược lại, dùng dữ liệu trễ vài phút có thể được chấp nhận trong màn hình gợi ý khóa học. Độ mới cần thiết là **quy tắc nghiệp vụ**, không chỉ là lựa chọn hạ tầng.

### 4.2. Chỉ đọc trường thực sự dùng

Use case cần danh sách mã khóa đã hoàn thành, không nhất thiết cần toàn bộ transcript gồm email, địa chỉ, điểm chi tiết và nhận xét của giảng viên. Một port:

```ts
interface LearningProgressReader {
  completedCourseIds(learnerId: string): Promise<readonly string[]>;
}
```

thường có mục đích rõ hơn một hợp đồng tổng quát như `getFullStudentRecord(): Promise<OrmStudent>`. Việc giới hạn dữ liệu đọc giúp giảm coupling, cải thiện tính riêng tư và khiến kiểm thử dễ hiểu.

## 5. Lập bảng dữ liệu cần ghi và tác dụng phụ

Một quyết định nghiệp vụ có thể tạo nhiều **tác dụng phụ (side effects)**. Cần phân biệt *trạng thái bắt buộc phải bền vững ngay* với *tác vụ có thể xử lý sau*.

| Dữ liệu hoặc tác dụng phụ | Kích hoạt khi nào? | Chủ sở hữu | Cam kết mong muốn |
| --- | --- | --- | --- |
| Bản ghi ghi danh | Khi toàn bộ điều kiện ghi danh hợp lệ | Module ghi danh | Tối đa một ghi danh theo quy tắc duy nhất của nghiệp vụ |
| Sự kiện `EnrollmentRegistered` | Chỉ khi tạo ghi danh mới | Module ghi danh | Ghi nhận bền vững cùng giao dịch với bản ghi mới nếu yêu cầu không mất sự kiện |
| Email thông báo | Sau khi sự kiện được xử lý | Bộ gửi thông báo | Có thể gửi trễ; lỗi email không tự hủy ghi danh |
| Dấu vết xử lý yêu cầu | Theo yêu cầu truy vết/idempotency | Thành phần có quyền sở hữu phù hợp | Cho phép phân biệt lần gọi lại và điều tra sự cố |

**Không phải mọi thay đổi đều nhất thiết thành bảng riêng.** Có thể biểu diễn sự kiện trong outbox của cơ sở dữ liệu đang quản lý ghi danh hoặc dùng cơ chế khác nếu đáp ứng đúng cam kết bền vững. Điều quan trọng là xác định *bất biến và thứ tự tác dụng phụ*, không bắt đầu từ tên bảng.

### 5.1. Định nghĩa “ghi thành công”

Với use case này, `ENROLLED` nên có nghĩa bản ghi ghi danh được cam kết và việc phát thông báo đã được ghi nhận đủ bền vững theo thiết kế. Nó **không** có nghĩa email đã tới hộp thư hoặc đã được đọc.

Nếu ghi danh thành công nhưng email API trả lỗi, có thể xử lý thông báo bất đồng bộ. Nếu hệ thống bắt buộc ghi cả ghi danh và sự kiện trong một giao dịch, một **transactional outbox** là giải pháp thường phù hợp: lưu cùng transaction, sau đó worker gửi và đánh dấu xử lý. Điều này không biến gửi email thành hoạt động exactly-once; người tiêu thụ sự kiện vẫn cần xử lý trùng lặp khi cần.

### 5.2. Phân biệt kiểm tra trước khi ghi với bảo đảm tại điểm ghi

Hai request đồng thời có thể cùng đọc kết quả “chưa ghi danh”. Nếu sau đó cả hai đều thực hiện `INSERT`, kiểm tra trước không ngăn ghi trùng. Cần ràng buộc duy nhất hoặc cơ chế transaction/đồng bộ tương đương theo mô hình lưu trữ. Lệnh ghi có thể trả `CREATED` hoặc `ALREADY_EXISTS` để use case phản hồi chính xác.

Khóa duy nhất theo `(learnerId, courseId)` chỉ hợp lý khi chính sách thực sự không cho phép nhiều lượt ghi danh theo thời gian. Nếu nghiệp vụ hỗ trợ hủy rồi đăng ký lại với lịch sử nhiều phiên, khóa và invariant phải được điều chỉnh theo mô hình đó.

## 6. Liệt kê hệ thống cần tương tác

Giao tiếp với hệ thống khác cần được phân tích riêng vì nó mang theo **quyền sở hữu, độ trễ, lỗi từng phần và hợp đồng dữ liệu**.

| Hệ thống hoặc thành phần | Năng lực cần | Kiểu giao tiếp | Phụ thuộc và rủi ro |
| --- | --- | --- | --- |
| Danh mục khóa học | Đọc điều kiện ghi danh | Cùng tiến trình, database hoặc API tùy hệ thống | Dữ liệu khóa học đổi khi đang ghi danh |
| Tiến độ học tập | Đọc kết quả hoàn thành | Reader/port; adapter SQL hoặc API | Dữ liệu trễ hoặc thiếu; cần ngữ nghĩa “hoàn thành” thống nhất |
| Nguồn ghi danh | Kiểm tra và tạo ghi danh duy nhất | Port lưu trữ, giao dịch có kiểm soát | Đua ghi, mất phản hồi sau commit |
| Hệ thống quyền gói học | Xác minh quyền truy cập khóa tính phí | Outbound port → API adapter | Timeout, quyền bị thu hồi, giới hạn tốc độ |
| Hệ thống thông báo | Gửi email sau khi tạo mới | Event/outbox → consumer/adapter | Gửi trễ, gửi lại, lỗi dịch vụ email |
| Authentication/authorization | Xác lập danh tính và quyền thao tác | Inbound boundary, chính sách ứng dụng khi cần | Giả mạo ID hoặc quyền ghi danh hộ |

Một thành phần “bên ngoài” trong Clean Architecture **không nhất thiết ở máy chủ khác**. SQL adapter và thư viện PDF trên cùng tiến trình vẫn là các cơ chế ở vòng ngoài. Ngược lại, một hệ thống gói học là dịch vụ độc lập có thể tạo ra cả **coupling về hợp đồng** và **coupling vận hành**, dù không có import mã nguồn trực tiếp.

### 6.1. Xác định đồng bộ hay bất đồng bộ bằng nhu cầu kết quả

Nếu use case phải xác minh quyền gói học **trước khi ghi danh**, lời gọi kiểm tra thường nằm trong luồng quyết định đồng bộ hoặc phải có bản sao dữ liệu đủ tin cậy theo hợp đồng. Nếu email chỉ phục vụ thông báo sau khi hoàn tất, gửi bất đồng bộ giúp hệ thống không biến việc gửi email thành điều kiện thành công của ghi danh.

Đây là quyết định về **tính đúng của nghiệp vụ và trải nghiệm người dùng**. Không thể chọn queue cho mọi tương tác chỉ vì queue giúp giảm độ trễ, cũng không nên gọi đồng bộ mọi dịch vụ chỉ vì dễ lập trình.

### 6.2. Khi hệ thống bên ngoài không phản hồi

Không được tự suy luận rằng “không truy cập được quyền gói học” đồng nghĩa “học viên không có quyền”. Hai trạng thái phải khác nhau:

- **Kết quả nghiệp vụ âm tính:** hệ thống quyền truy cập trả lời rằng học viên không đủ điều kiện; use case có thể trả `SUBSCRIPTION_REQUIRED`.
- **Kết quả chưa xác định do lỗi kỹ thuật:** timeout, mạng lỗi, circuit breaker mở; use case phải trả lỗi tạm thời hoặc thực hiện chính sách retry/fallback đã được chấp thuận.

Một cổng `hasPaidAccess(): Promise<boolean>` có thể đủ nếu hợp đồng quy định `false` chỉ có nghĩa *xác nhận không có quyền*, còn lỗi truy xuất phải được biểu diễn riêng bằng exception hoặc result type. Đừng gộp cả hai thành `false` trong adapter.

## 7. Từ bảng phân tích sang thiết kế port và adapter

Ta có thể rút ra những **hợp đồng tối thiểu** từ các nhu cầu đã xác nhận:

| Nhu cầu nghiệp vụ | Port do application sở hữu | Adapter có thể sử dụng |
| --- | --- | --- |
| Đọc khóa học và điều kiện đăng ký | `CourseAdmissionCatalog.findById` | SQL course catalog adapter |
| Biết các khóa đã hoàn thành | `LearningProgressReader.completedCourseIds` | SQL hoặc learning API adapter |
| Biết ghi danh đã tồn tại và tạo mới an toàn | `EnrollmentRecords.exists / registerOnce` | Transactional enrollment store |
| Xác minh quyền học trả phí | `SubscriptionEntitlementChecker.hasAccess` | Subscription API adapter |
| Lưu dấu vết thông báo khi đăng ký mới | Cam kết của `EnrollmentRecords.registerOnce` | Transactional outbox bên trong persistence adapter |

Port phản ánh **điều mà use case cần đạt**, không phải một interface sao chép mọi phương thức CRUD của ORM hoặc tất cả endpoint của hệ thống thuê bao. Có thể gộp `exists` và `registerOnce` trong cùng một port vì chúng thuộc cùng năng lực và quyền sở hữu; không bắt buộc tạo một interface cho từng câu truy vấn.

```mermaid
flowchart LR
    HTTP["HTTP/CLI adapter"] --> APP["Application<br/>EnrollLearner + ports"]
    SQL["SQL adapters<br/>course/progress/enrollment"] --> APP
    SUB["Subscription API adapter"] --> APP
    APP --> DOMAIN["Domain<br/>EnrollmentEligibilityPolicy"]
    BOOT["Composition root"] --> HTTP
    BOOT --> SQL
    BOOT --> SUB
    BOOT --> APP
    EVENT["Outbox publisher"] --> MSG["Notification adapter"]
    SQL -. "Lưu event cùng giao dịch" .-> EVENT
```

Đây là sơ đồ **phụ thuộc mã nguồn chính** ở phía luồng ghi danh; đường nét đứt minh họa đường đi của sự kiện sau commit. Trong hệ thống thực tế, publisher và notification adapter cũng phải được gắn vào cấu hình và hợp đồng riêng của luồng xử lý sự kiện. Không hiểu các mũi tên sự kiện là lời gọi đồng bộ từ domain.

## 8. Ví dụ TypeScript: code từ chính sách đến tương tác bên ngoài

Các ví dụ sau dùng cấu trúc thư mục theo một năng lực nghiệp vụ:

```text
src/
  enrollment/
    domain/
      eligibility.ts
    application/
      enroll-learner.ts
    adapters/
      http/enrollment-controller.ts
      persistence/sql-course-catalog.ts
      persistence/sql-progress-reader.ts
      persistence/sql-enrollment-records.ts
      subscription/subscription-api-checker.ts
  bootstrap/main.ts
```

Các đường dẫn mang tính minh họa. Không nhất thiết phải có đúng số thư mục trên để tuân thủ Dependency Rule; quan trọng là module bên trong không import adapter hay framework cụ thể.

### 8.1. Domain policy: quy tắc học tiên quyết

```ts
// enrollment/domain/eligibility.ts
export function hasCompletedPrerequisites(
  requiredCourseIds: readonly string[],
  completedCourseIds: readonly string[]
): boolean {
  const completed = new Set(completedCourseIds);
  return requiredCourseIds.every((id) => completed.has(id));
}
```

Hàm thuần túy này không đọc SQL hoặc gọi subscription API. Nó chỉ bảo vệ quy tắc “phải hoàn thành mọi khóa tiên quyết”. Danh sách yêu cầu rỗng trả `true`, nghĩa là không có điều kiện tiên quyết phải thỏa.

Trong hệ thống phức tạp hơn, domain có thể sở hữu các entity, value object và chính sách đủ điều kiện khác như quy tắc nhóm học viên hoặc hiệu lực chứng chỉ. Chúng chỉ nên được thêm khi có nhu cầu nghiệp vụ thực tế.

### 8.2. Application: hợp đồng dựa trên dữ liệu thật sự cần đọc/ghi

```ts
// enrollment/application/enroll-learner.ts
import { hasCompletedPrerequisites } from "../domain/eligibility";

export type CourseAdmission = Readonly<{
  courseId: string;
  openForEnrollment: boolean;
  requiredCourseIds: readonly string[];
  requiresPaidSubscription: boolean;
}>;

export interface CourseAdmissionCatalog {
  findById(courseId: string): Promise<CourseAdmission | null>;
}

export interface LearningProgressReader {
  completedCourseIds(learnerId: string): Promise<readonly string[]>;
}

export interface SubscriptionEntitlementChecker {
  // false nghĩa là đã xác minh KHÔNG có quyền;
  // lỗi mạng/tạm thời không được chuyển thành false.
  hasAccess(learnerId: string, courseId: string): Promise<boolean>;
}

export type Registration = Readonly<{
  learnerId: string;
  courseId: string;
  requestId: string;
}>;

export interface EnrollmentRecords {
  exists(learnerId: string, courseId: string): Promise<boolean>;

  // Phải chống ghi trùng một cách nguyên tử; khi CREATED,
  // ghi danh và dấu vết sự kiện được lưu bền vững cùng giao dịch.
  registerOnce(registration: Registration):
    Promise<"CREATED" | "ALREADY_EXISTS">;
}

export type EnrollInput = Registration;

export type EnrollResult =
  | "COURSE_NOT_FOUND"
  | "ALREADY_ENROLLED"
  | "ENROLLMENT_CLOSED"
  | "MISSING_PREREQUISITE"
  | "SUBSCRIPTION_REQUIRED"
  | "ENROLLED";

export class EnrollLearner {
  constructor(
    private readonly courses: CourseAdmissionCatalog,
    private readonly progress: LearningProgressReader,
    private readonly entitlements: SubscriptionEntitlementChecker,
    private readonly enrollments: EnrollmentRecords
  ) {}

  async execute(input: EnrollInput): Promise<EnrollResult> {
    const course = await this.courses.findById(input.courseId);
    if (course === null) return "COURSE_NOT_FOUND";

    if (await this.enrollments.exists(input.learnerId, input.courseId)) {
      return "ALREADY_ENROLLED";
    }
    if (!course.openForEnrollment) return "ENROLLMENT_CLOSED";

    const completed = await this.progress.completedCourseIds(input.learnerId);
    if (!hasCompletedPrerequisites(course.requiredCourseIds, completed)) {
      return "MISSING_PREREQUISITE";
    }

    if (course.requiresPaidSubscription) {
      const hasAccess = await this.entitlements.hasAccess(
        input.learnerId,
        input.courseId
      );
      if (!hasAccess) return "SUBSCRIPTION_REQUIRED";
    }

    const writeResult = await this.enrollments.registerOnce(input);
    return writeResult === "CREATED" ? "ENROLLED" : "ALREADY_ENROLLED";
  }
}
```

Use case thể hiện đúng các quyết định và nhu cầu:

- **Đọc:** khóa học, ghi danh hiện có, tiến độ học tập, quyền gói học nếu khóa tính phí.
- **Ghi:** một lần ghi danh có kiểm soát trùng và dấu vết sự kiện khi có ghi danh mới.
- **Tương tác ngoài:** các port do application sở hữu; implementation có thể gọi SQL và API ngoài.
- **Chính sách:** hàm domain quyết định điều kiện tiên quyết, application điều phối thứ tự xử lý và kết quả.

Nếu API gói học bị timeout, port phải báo lỗi phù hợp. Use case không trả nhầm `SUBSCRIPTION_REQUIRED` vì một lỗi kết nối. Cách ánh xạ lỗi thành HTTP 503, retry hoặc trạng thái người dùng được quyết định ở application boundary và adapter theo chính sách đã chốt.

**Lưu ý về thứ tự đọc:** để đáp ứng idempotency theo hành vi đã chọn, ví dụ kiểm tra ghi danh hiện có trước khi kiểm tra cửa sổ đăng ký. Vì vậy người đã ghi danh có thể nhận `ALREADY_ENROLLED` ngay cả khi khóa sau đó đóng đăng ký. Nếu sản phẩm cần ưu tiên thứ tự khác, phải quyết định từ tiêu chí chấp nhận rồi sửa use case và test, không để câu truy vấn quyết định ngầm.

### 8.3. Outbound adapter: dữ liệu kỹ thuật không lọt vào use case

Ví dụ adapter của hệ thống gói học có thể được viết bằng một client tổng quát với kết quả trả về đã khai báo:

```ts
// enrollment/adapters/subscription/subscription-api-checker.ts
import {
  type SubscriptionEntitlementChecker
} from "../../application/enroll-learner";

type SubscriptionApi = {
  getEntitlement(
    learnerId: string,
    courseId: string
  ): Promise<{ state: "ACTIVE" | "INACTIVE" }>;
};

export class SubscriptionApiChecker
  implements SubscriptionEntitlementChecker {
  constructor(private readonly api: SubscriptionApi) {}

  async hasAccess(learnerId: string, courseId: string): Promise<boolean> {
    const entitlement = await this.api.getEntitlement(
      learnerId,
      courseId
    );
    return entitlement.state === "ACTIVE";
  }
}
```

Đây chỉ là phần ánh xạ trạng thái cơ bản. Client thực tế phải xác định schema, xác thực, timeout, cách xử lý lỗi và tình huống response không hợp lệ. Nếu mạng lỗi, lời gọi `getEntitlement` phải báo lỗi để luồng bên trên nhận biết kết quả chưa xác định. Không được tùy tiện catch mọi lỗi rồi trả `false`.

Ở adapter SQL, lệnh `registerOnce` phải thực hiện ràng buộc duy nhất và ghi nhận sự kiện trong cùng transaction nếu kiến trúc đã chọn cam kết không mất sự kiện. Cách làm phụ thuộc database; không nên đưa cú pháp `INSERT ON CONFLICT` hoặc đối tượng transaction của ORM vào interface application.

### 8.4. Inbound adapter: thông tin nào được tin cậy?

Giả sử một HTTP controller nhận mã khóa học trong route, còn danh tính học viên từ phiên đăng nhập đã xác thực. Nó ánh xạ đầu vào theo hợp đồng application:

```ts
// enrollment/adapters/http/enrollment-controller.ts
import { type EnrollLearner } from "../../application/enroll-learner";

type AuthenticatedRequest = Readonly<{
  authenticatedLearnerId: string;
  routeCourseId: string;
  requestId: string;
}>;

export class EnrollmentController {
  constructor(private readonly useCase: EnrollLearner) {}

  async handle(request: AuthenticatedRequest) {
    return this.useCase.execute({
      learnerId: request.authenticatedLearnerId,
      courseId: request.routeCourseId,
      requestId: request.requestId
    });
  }
}
```

Adapter thực tế phải xác thực định dạng ID, quyền truy cập và ánh xạ kết quả/lỗi thành HTTP status phù hợp. Ví dụ cố ý không sử dụng `Express.Request`, `Prisma.Model` hoặc kiểu của một framework cụ thể trong domain/application. Một hệ thống cần ghi danh hộ phải có quy tắc authorization rõ ràng, không đơn giản đổi thành nhận `learnerId` từ JSON.

### 8.5. Composition root: gắn những phụ thuộc cụ thể

```ts
// bootstrap/main.ts — minh họa wiring, các biến cụ thể tạo ở bootstrap
const enrollLearner = new EnrollLearner(
  new SqlCourseAdmissionCatalog(courseDb),
  new SqlLearningProgressReader(progressDb),
  new SubscriptionApiChecker(subscriptionClient),
  new SqlEnrollmentRecords(enrollmentDb)
);

const controller = new EnrollmentController(enrollLearner);
```

Đây là đoạn lắp ghép minh họa, không phải chương trình tự chạy khi chưa định nghĩa các class SQL và client hạ tầng. Composition root biết cả port, adapter và cấu hình; application chỉ biết hợp đồng của mình. Việc đổi nhà cung cấp quyền gói học hoặc database không cần buộc domain thay đổi nếu ngữ nghĩa nghiệp vụ không đổi.

## 9. Kiểm thử dựa trên bảng nhu cầu dữ liệu, không dựa trên SDK

Mỗi quyết định nghiệp vụ từ bảng phân tích cần có một kiểm thử mà **không cần khởi chạy SQL, HTTP server hoặc subscription API**. Fake port chỉ trả dữ liệu mà use case thật sự đọc.

```ts
// enrollment/application/enroll-learner.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  EnrollLearner,
  type CourseAdmissionCatalog,
  type LearningProgressReader,
  type SubscriptionEntitlementChecker,
  type EnrollmentRecords
} from "./enroll-learner";

test("thiếu tiên quyết thì không ghi và không hỏi gói học", async () => {
  const courses: CourseAdmissionCatalog = {
    findById: async (courseId) => ({
      courseId,
      openForEnrollment: true,
      requiredCourseIds: ["intro"],
      requiresPaidSubscription: true
    })
  };
  const progress: LearningProgressReader = {
    completedCourseIds: async () => []
  };

  let entitlementChecked = false;
  const entitlements: SubscriptionEntitlementChecker = {
    hasAccess: async () => {
      entitlementChecked = true;
      return true;
    }
  };

  let registered = false;
  const enrollments: EnrollmentRecords = {
    exists: async () => false,
    registerOnce: async () => {
      registered = true;
      return "CREATED";
    }
  };

  const result = await new EnrollLearner(
    courses, progress, entitlements, enrollments
  ).execute({
    learnerId: "learner-1",
    courseId: "advanced",
    requestId: "request-1"
  });

  assert.equal(result, "MISSING_PREREQUISITE");
  assert.equal(entitlementChecked, false);
  assert.equal(registered, false);
});

test("đủ điều kiện tạo ghi danh và trả ENROLLED", async () => {
  const courses: CourseAdmissionCatalog = {
    findById: async (courseId) => ({
      courseId,
      openForEnrollment: true,
      requiredCourseIds: ["intro"],
      requiresPaidSubscription: false
    })
  };
  const progress: LearningProgressReader = {
    completedCourseIds: async () => ["intro"]
  };
  const entitlements: SubscriptionEntitlementChecker = {
    hasAccess: async () => {
      throw new Error("Should not call entitlement for free course");
    }
  };
  let writes = 0;
  const enrollments: EnrollmentRecords = {
    exists: async () => false,
    registerOnce: async () => {
      writes++;
      return "CREATED";
    }
  };
  const result = await new EnrollLearner(
    courses, progress, entitlements, enrollments
  ).execute({
    learnerId: "learner-1",
    courseId: "basic",
    requestId: "request-2"
  });

  assert.equal(result, "ENROLLED");
  assert.equal(writes, 1);
});
```

Hai test trên chứng minh nhánh điều phối; chúng **không chứng minh** SQL thật có unique constraint hoặc outbox transaction đúng. Cần kiểm thử tích hợp đối với:

- Hai yêu cầu ghi danh đồng thời: chỉ tạo một bản ghi và một sự kiện nghiệp vụ tương ứng.
- Ghi bản ghi thành công nhưng transaction lưu sự kiện thất bại: toàn bộ transaction phải rollback nếu cam kết là nguyên tử.
- Timeout khi gọi dịch vụ gói học: application không trả sai “không có quyền”.
- Publisher gửi lại sự kiện: thông báo xử lý idempotency/dedup theo chính sách đã xác định.
- SQL adapter trả đúng kiểu dữ liệu và không vô tình rò rỉ thông tin nhạy cảm.

## 10. Các chiều phân tích thường bị bỏ sót

### 10.1. Tính nhất quán và ranh giới giao dịch

Cần hỏi **dữ liệu nào phải thay đổi cùng nhau**. Bản ghi ghi danh và outbox event có thể cùng một transaction trong nguồn dữ liệu sở hữu ghi danh. Nhưng giao dịch đó thường không bao trùm subscription API hoặc email provider ở mạng ngoài.

Khi quyết định nghiệp vụ phụ thuộc vào trạng thái của hệ thống khác, hãy xác định độ mới cho phép và cách ứng xử nếu trạng thái thay đổi giữa lúc kiểm tra và lúc commit. Ví dụ, nếu quyền gói học bị thu hồi ngay sau khi kiểm tra, chính sách phải nêu rõ ghi danh đã được chấp nhận có còn hợp lệ không. Không có một interface nào tự loại bỏ vấn đề này.

### 10.2. Idempotency và yêu cầu lặp

Người dùng bấm hai lần, client retry sau timeout hoặc gateway gửi lại request đều có thể tạo yêu cầu trùng. Một mã `requestId` giúp truy vết và có thể làm idempotency key nếu cơ chế lưu trạng thái xử lý được thiết kế rõ. Tuy nhiên, **chỉ thêm trường mã yêu cầu không tự bảo đảm idempotency**.

Trong ví dụ, `registerOnce` và ràng buộc duy nhất bảo vệ điều kiện không ghi danh trùng. Tình huống “đã commit nhưng client không nhận được phản hồi” cần có kết quả xác định khi retry. Nếu hành vi hỗ trợ hủy và ghi danh lại, khóa idempotency phải được phân biệt với khóa tính duy nhất của nghiệp vụ.

### 10.3. Quyền riêng tư và phân quyền theo dữ liệu

Dữ liệu tiến độ học tập có thể là thông tin cá nhân. Khi phân tích mỗi thao tác đọc, xác định ai được quyền đọc, có cần toàn bộ dữ liệu hay chỉ các ID khóa đã hoàn thành, log nào không được ghi và dữ liệu nào có thể truyền sang hệ thống ngoài.

Không nên cho adapter HTTP nhận một `learnerId` bất kỳ rồi chuyển thẳng vào use case nếu chính sách yêu cầu người học chỉ xem hoặc đăng ký cho chính mình. Danh tính từ cơ chế xác thực phải được phân biệt với dữ liệu do client khai báo.

### 10.4. Khả năng quan sát và xử lý lỗi

Một bảng dữ liệu nghiệp vụ nên bổ sung **đường lỗi**: nguồn không tìm thấy, trả dữ liệu lỗi, chậm, bị từ chối hoặc mất liên lạc. Ghi rõ những trạng thái nào là kết quả nghiệp vụ và trạng thái nào là lỗi hạ tầng.

Sử dụng correlation/request ID để lần theo luồng qua HTTP, application và adapter, nhưng tránh đưa thông tin nhạy cảm vào log. Nếu gọi API ngoài có retry, cần giới hạn retry, timeout và quan sát tần suất lỗi; không nên biến lỗi thành dữ liệu nghiệp vụ sai.

### 10.5. Dữ liệu phát sinh từ tính toán thuần túy

Không phải dữ liệu nào cũng cần một repository. Giá trị `hasCompletedPrerequisites` được **tính** từ hai tập dữ liệu đã đọc; đó là chính sách thuần túy. Tạo một `EligibilityServiceApi` chỉ để gọi hàm `every` là một abstraction thêm chi phí mà chưa tạo boundary cần thiết.

### 10.6. Nhu cầu đồng bộ và tải hệ thống

Việc đọc từng khóa tiên quyết bằng nhiều lời gọi API có thể tạo vấn đề N+1, độ trễ hoặc vượt quota. Port nên dựa trên **năng lực dữ liệu cần thiết** như `completedCourseIds(learnerId)` hoặc một truy vấn nhóm thích hợp, để adapter được quyền tối ưu cách truy xuất mà không làm application phụ thuộc vào trang dữ liệu/SQL query cụ thể.

Không nên thiết kế một port cực rộng cho mọi truy vấn tương lai; cũng không nên chia thành nhiều lời gọi nhỏ tới một service ngoài nếu nghiệp vụ hiện tại cần một tập dữ liệu nhất quán.

## 11. Quy trình phân tích áp dụng cho use case khác

### Bước 1. Viết actor, trigger, mục tiêu và hậu điều kiện

Ví dụ: “Học viên đăng nhập yêu cầu ghi danh khóa X; nếu đủ điều kiện, hệ thống có một ghi danh duy nhất và ghi nhận thông báo cần gửi.” Mô tả này giúp phát hiện phần nào thực sự là mục tiêu, phần nào chỉ là chi tiết kỹ thuật.

### Bước 2. Chuyển điều kiện chấp nhận thành các quyết định

Liệt kê mỗi câu hỏi nghiệp vụ: khóa có mở không, học viên đủ tiên quyết không, có quyền gói học không, có ghi danh trùng không? Đừng bắt đầu bằng tên endpoint hoặc bảng.

### Bước 3. Đối với mỗi quyết định, liệt kê dữ liệu và nguồn sự thật

Ghi trường cần đọc, ai sở hữu, độ mới, quyền đọc và cách ứng xử khi dữ liệu thiếu. Một trường không dùng cho quyết định nào có thể không cần nằm trong hợp đồng.

### Bước 4. Đối với mỗi kết quả thành công, liệt kê thay đổi bền vững

Ghi trạng thái nào cần lưu, unique invariant nào phải bảo vệ, sự kiện nào được sinh ra, hành động nào xảy ra sau commit. Tách hậu điều kiện bắt buộc khỏi tác vụ thông báo phụ trợ.

### Bước 5. Vẽ tương tác với hệ thống ngoài và đường lỗi

Xác định ai sở hữu hợp đồng, gọi đồng bộ hay nhận sự kiện, timeout, retry, dữ liệu trễ và trạng thái chưa chắc chắn. Đừng gộp lỗi kỹ thuật vào kết quả từ chối nghiệp vụ.

### Bước 6. Thiết kế domain, use case và port theo bảng phân tích

Đưa quy tắc tính toán vào domain. Đặt các port đầu vào/đầu ra của use case ở tầng trong theo hành vi cần thiết, không chép toàn bộ SDK/ORM API. Adapter hiện thực truy vấn, giao thức và mapping. Composition root lắp chúng.

### Bước 7. Viết test cho quyết định và hợp đồng quan trọng

Unit test dùng fake port để kiểm tra logic điều phối. Integration test kiểm tra SQL transaction, serialization, hợp đồng API, permission và event delivery. Test nghiệp vụ không thay được test tích hợp; mỗi loại chứng minh một phần cam kết khác nhau.

### Bước 8. Xem lại khi yêu cầu thay đổi

Khi nghiệp vụ thêm giới hạn chỗ học, phê duyệt thủ công hoặc chính sách hoàn tiền, cập nhật bảng đọc/ghi/tương tác trước khi tạo lớp. Nếu cần một bất biến mới, xác định nơi bảo vệ nó và cơ chế nhất quán cần thiết. Không tự động thêm một microservice hay một interface chỉ vì số tính năng tăng.

## 12. Mẫu bảng có thể dùng trong buổi phân tích

Một mẫu gọn đủ để nhóm sản phẩm, nghiệp vụ và kỹ thuật cùng xác nhận:

| ID | Bước/điều kiện | Dữ liệu cần | Loại thao tác | Nguồn/chủ sở hữu | Quy tắc/lỗi cần làm rõ | Tác động kiến trúc |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | Khóa có mở đăng ký? | Trạng thái khóa | Đọc | Course catalog | Khóa đóng hoặc không tồn tại | `CourseAdmissionCatalog` |
| R2 | Đã học đủ tiên quyết? | IDs tiên quyết, IDs hoàn thành | Đọc + tính | Catalog + learning progress | Độ mới, ngữ nghĩa hoàn thành | Reader ports + domain policy |
| R3 | Có quyền gói học? | Quyền với khóa học | Đọc + hệ thống ngoài | Subscription service | Timeout khác “không có quyền” | Entitlement port + API adapter |
| W1 | Tạo ghi danh | Học viên, khóa học, mã yêu cầu | Ghi | Enrollment store | Unique, đồng thời, retry | `registerOnce` + transaction |
| W2 | Ghi nhận thông báo | Sự kiện đăng ký mới | Ghi + phát bất đồng bộ | Enrollment + notification | Không mất sự kiện, xử lý trùng | Outbox + publisher |

Mẫu này không thay cho tài liệu hợp đồng chi tiết. Nó giúp truy vết từ *một quyết định nghiệp vụ* tới *một nhu cầu dữ liệu hoặc tương tác* và *một lựa chọn ranh giới*. Khi một port được đề xuất, hãy hỏi port đó phục vụ dòng nào trong bảng. Nếu không tìm được nhu cầu, abstraction có thể đang được tạo theo suy đoán.

## 13. Bài tập: phân tích use case hủy đơn hàng

Một cửa hàng trực tuyến cho phép khách hủy đơn hàng chưa giao. Yêu cầu được xác nhận:

- Chỉ người đặt hàng hoặc nhân viên được ủy quyền mới có thể hủy.
- Đơn đã bàn giao cho bên vận chuyển không được hủy tự động.
- Nếu khách đã thanh toán, cần thực hiện quy trình hoàn tiền.
- Trạng thái hủy phải được lưu và một thông báo được gửi sau đó.
- Cổng thanh toán có thể timeout sau khi đã chấp nhận yêu cầu hoàn tiền.

**Nhiệm vụ:**

1. Lập bảng **dữ liệu cần đọc**: ID đơn, chủ sở hữu đơn, trạng thái giao hàng, thanh toán và quyền người gọi.
2. Lập bảng **dữ liệu cần ghi**: trạng thái đơn, yêu cầu hoàn tiền và thông báo/sự kiện liên quan.
3. Liệt kê **hệ thống cần tương tác**: kho đơn hàng, cổng thanh toán, hệ thống vận chuyển và thông báo; xác định hệ thống nào thật sự phải gọi theo yêu cầu hiện tại.
4. Đề xuất các port theo **nhu cầu use case**, không sao chép `PaymentSdk` hoặc API vận chuyển.
5. Định nghĩa ít nhất ba tình huống thất bại, trong đó phải có “hoàn tiền chưa xác định do timeout”.
6. Mô tả test unit dùng fake port và test tích hợp cần chạy cho tác vụ có tác dụng phụ.

### Một hướng giải tham khảo

| Năng lực | Dữ liệu và kết quả use case cần | Hợp đồng có thể đặt ở application |
| --- | --- | --- |
| Xác định quyền hủy | Người gọi, chủ sở hữu đơn, trạng thái đơn | `OrderCancellationPolicy` (domain), dữ liệu đơn qua `OrderReader` |
| Kiểm tra đã giao chưa | Trạng thái giao hàng có thẩm quyền | Có thể dùng trường của order nếu là nguồn sự thật; nếu trạng thái ở hãng vận chuyển, cần port đọc tương ứng |
| Lưu yêu cầu hủy | ID đơn, trạng thái mới, version hiện tại | `OrderCancellationWriter` bảo đảm kiểm tra đồng thời |
| Yêu cầu hoàn tiền | ID giao dịch, số tiền, idempotency key | `RefundRequester` với kết quả success/pending/uncertain rõ nghĩa |
| Phát thông báo | Sự kiện đơn đã hủy | Outbox/event adapter và consumer thông báo |

Thứ tự hủy và hoàn tiền cần được quyết định rõ: không thể mặc định một HTTP call hoàn tiền và một transaction SQL nằm trong cùng giao dịch nguyên tử. Một phương án là ghi **yêu cầu hủy/hoàn tiền đang xử lý** với idempotency key, thực hiện hoàn tiền qua worker, rồi cập nhật trạng thái cuối sau khi đối chiếu kết quả. Nếu yêu cầu nghiệp vụ chọn luồng khác, phải mô tả trạng thái trung gian và cơ chế khôi phục tương ứng.

Test quan trọng gồm: người không có quyền bị từ chối trước khi ghi; đơn đã giao không tự hủy; hai lệnh hủy đồng thời không sinh hai hoàn tiền; timeout được biểu diễn là **chưa xác định** để đối chiếu thay vì gửi một lệnh hoàn tiền mới tùy tiện; sự kiện hủy chỉ được phát theo quy tắc đã cam kết.

## 14. Checklist trước khi chốt bản phân tích nghiệp vụ

- **Nguồn tin cậy:** Mọi thông tin ảnh hưởng quyết định đã có nguồn chịu trách nhiệm rõ ràng chưa?
- **Dữ liệu tối thiểu:** Có đang đọc hoặc truyền toàn bộ ORM entity/HTTP request khi chỉ cần vài trường không?
- **Quy tắc:** Điều kiện chấp nhận nào nên nằm trong domain policy, điều kiện nào là workflow của use case?
- **Ghi và bất biến:** Trạng thái nào phải bền vững, unique/transaction nào cần bảo đảm tại điểm ghi?
- **Tương tác:** Hệ thống nào là ngoại vi, đồng bộ hay bất đồng bộ, ai sở hữu hợp đồng?
- **Kết quả không chắc chắn:** Timeout, dữ liệu trễ và mất phản hồi sau commit đã được phân biệt với kết quả nghiệp vụ âm tính chưa?
- **Quyền truy cập:** Nguồn danh tính, authorization và giới hạn dữ liệu cá nhân đã rõ chưa?
- **Tác dụng phụ:** Email, sự kiện và quy trình hậu kỳ có được tách khỏi kết quả nghiệp vụ chính theo yêu cầu không?
- **Dependency Rule:** Port do phía cần năng lực sở hữu; domain/application có tránh import adapter, SDK, ORM, framework không?
- **Kiểm chứng:** Mỗi quyết định quan trọng có một test nghiệp vụ và mỗi cam kết I/O có test tích hợp tương ứng chưa?

## 15. Kết luận

Phân tích nghiệp vụ cho Clean Architecture phải bắt đầu bằng **điều kiện quyết định**, **dữ liệu cần đọc**, **trạng thái cần ghi** và **năng lực của hệ thống phải tương tác**. Khi xác định được nguồn sự thật, bất biến, lỗi và tác dụng phụ, chúng ta mới có đủ cơ sở để đặt entity/domain policy, use case, boundary và adapter.

Một port nhỏ, có ngữ nghĩa như `completedCourseIds` hoặc `registerOnce` thường bảo vệ chính sách tốt hơn một gateway tổng quát phản chiếu toàn bộ database hoặc SDK. Composition root lắp implementation ở vòng ngoài; unit test kiểm tra quyết định bằng fake, integration test chứng minh giao dịch và tương tác thực.

Khi chuẩn bị thiết kế một use case, hãy tự hỏi: **“Để thực hiện đúng một quyết định nghiệp vụ, tôi cần biết sự thật gì, phải thay đổi điều gì và phải nhờ hệ thống nào làm điều gì?”** Trả lời cụ thể ba câu hỏi ấy là nền tảng để tuân thủ Dependency Rule và xây một hệ thống dễ thay đổi, kiểm thử và tái cấu trúc hơn.
