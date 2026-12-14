# Kiểm thử tích hợp thành phần và các tương tác nội bộ

Một thành phần phần mềm có thể hoạt động đúng khi được kiểm tra riêng nhưng vẫn gây lỗi khi phối hợp với thành phần khác. Một hàm tính điều kiện đăng ký có thể trả kết quả chính xác; một bộ quản lý sức chứa có thể cập nhật số chỗ đúng; một kho dữ liệu có thể lưu bản ghi thành công. Tuy nhiên, nếu thành phần điều phối gọi chúng sai thứ tự, truyền nhầm dữ liệu hoặc không xử lý giao dịch thất bại, toàn bộ luồng đăng ký vẫn có thể tạo dữ liệu không nhất quán.

**Kiểm thử tích hợp thành phần (component integration testing)** tập trung kiểm tra các tương tác và giao diện giữa những thành phần đã được kết hợp trong một đơn vị lớn hơn. Mục tiêu là tìm lỗi ở ranh giới: lời gọi, tham số, dữ liệu trả về, thứ tự xử lý, trạng thái dùng chung, ngoại lệ và các giả định giữa các thành phần. Đây là một cấp độ kiểm thử quan trọng sau khi các thành phần riêng lẻ đã được kiểm tra và trước khi đánh giá toàn bộ hệ thống.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Trong bài này, các nguyên tắc đó được áp dụng vào việc kiểm tra tích hợp giữa các thành phần và tương tác nội bộ.

Sau bài học, người học có thể:

- Phân biệt kiểm thử thành phần, kiểm thử tích hợp thành phần và kiểm thử tích hợp hệ thống.
- Xác định giao diện, phụ thuộc, luồng dữ liệu và trạng thái cần kiểm chứng khi ghép các thành phần.
- Chọn chiến lược tích hợp phù hợp như big bang, top-down, bottom-up hoặc sandwich.
- Sử dụng stub, driver, mock, fake và test harness đúng mục đích.
- Thiết kế test case cho lời gọi, hợp đồng, thứ tự, lỗi, giao dịch, sự kiện và tương tác đồng thời.
- Chuẩn bị dữ liệu và môi trường có thể tái lập, đồng thời thu thập log, trace và bằng chứng phù hợp.
- Đánh giá rủi ro, ghi nhận defect và xác định phạm vi kiểm thử hồi quy sau thay đổi.

## 1. Kiểm thử tích hợp thành phần là gì?

Một phần mềm thường được chia thành các thành phần có trách nhiệm riêng. Một thành phần có thể là module, lớp, package, service nội bộ, thư viện hoặc nhóm chức năng có ranh giới rõ. Khi các thành phần phối hợp, chúng trao đổi dữ liệu và điều khiển thông qua giao diện.

Kiểm thử tích hợp thành phần đánh giá liệu các thành phần đã kết hợp có giao tiếp và phối hợp đúng theo thiết kế, hợp đồng và yêu cầu hay không. Phạm vi thường nằm bên trong một hệ thống hoặc một subsystem, chẳng hạn:

- Thành phần điều phối gọi thành phần xác thực điều kiện nghiệp vụ.
- Dịch vụ nghiệp vụ gọi repository để đọc và ghi dữ liệu.
- Thành phần xử lý đơn hàng cập nhật tồn kho và tạo sự kiện.
- Bộ xử lý sự kiện chuyển thông điệp cho các handler nội bộ.
- Thành phần giao diện gọi API client và diễn giải phản hồi.

Trọng tâm không phải chỉ xác nhận từng thành phần có thể chạy. Cần kiểm tra cả **đường đi qua ranh giới**: dữ liệu được tạo ở đâu, được chuyển như thế nào, ai chịu trách nhiệm xác thực, lỗi được truyền hoặc chuyển đổi ra sao và trạng thái cuối cùng có nhất quán không.

### 1.1. Phân biệt ba cấp độ liên quan

| Cấp độ | Đối tượng chính | Câu hỏi kiểm thử | Ví dụ |
| --- | --- | --- | --- |
| **Kiểm thử thành phần (component testing)** | Một thành phần được kiểm tra riêng, thường cô lập phụ thuộc. | Thành phần này có thực hiện đúng trách nhiệm của nó không? | Kiểm tra `EligibilityPolicy` trả kết quả đúng với các trạng thái học phần. |
| **Kiểm thử tích hợp thành phần (component integration testing)** | Tương tác giữa các thành phần bên trong một subsystem hoặc hệ thống. | Các thành phần có gọi nhau, trao đổi dữ liệu và phối hợp đúng không? | Kiểm tra `EnrollmentService` gọi policy, capacity manager và repository đúng thứ tự. |
| **Kiểm thử tích hợp hệ thống (system integration testing)** | Giao tiếp giữa hệ thống đang kiểm thử và hệ thống khác. | Các hệ thống độc lập có trao đổi đúng qua giao diện đã thỏa thuận không? | Kiểm tra nền tảng khóa học trao đổi với hệ thống thanh toán hoặc định danh bên ngoài. |

Ranh giới cụ thể có thể thay đổi theo kiến trúc. Trong kiến trúc microservices, một service có thể được xem là thành phần ở góc nhìn của toàn hệ thống, nhưng việc kiểm tra giao tiếp giữa service nội bộ vẫn thường được xếp vào kiểm thử tích hợp ở cấp phù hợp. Khi lập kế hoạch, hãy ghi rõ thành phần nào nằm trong phạm vi và đâu là ranh giới tích hợp để tránh tranh luận về tên gọi.

### 1.2. Vì sao kiểm thử từng thành phần riêng chưa đủ?

Giả sử ba thành phần đã vượt qua kiểm thử riêng:

1. `EligibilityPolicy` trả về `eligible = true` cho học viên đủ điều kiện.
2. `CapacityManager` trả về `remaining = 1` khi khóa học còn một chỗ.
3. `EnrollmentRepository` lưu một bản ghi đăng ký hợp lệ.

Khi tích hợp, `EnrollmentService` có thể truyền nhầm mã khóa học cho `CapacityManager`, bỏ qua kết quả của `EligibilityPolicy` hoặc lưu bản ghi trước khi giữ chỗ thành công. Mỗi thành phần riêng lẻ vẫn đúng, nhưng tương tác giữa chúng tạo ra failure.

Các lỗi tích hợp thường xuất hiện do:

- Hai bên hiểu khác nhau về tên, kiểu, đơn vị hoặc ý nghĩa của dữ liệu.
- Thành phần gọi không tuân theo hợp đồng hoặc truyền tham số sai.
- Kết quả trả về không được kiểm tra hoặc diễn giải sai.
- Thứ tự gọi không phù hợp với điều kiện tiên quyết.
- Ngoại lệ, timeout hoặc kết quả một phần không được xử lý nhất quán.
- Trạng thái, cache hoặc dữ liệu dùng chung bị cập nhật sai thời điểm.
- Các thành phần giả định khác nhau về giao dịch, tính đồng bộ hoặc khả năng gửi lại.

## 2. Xác định ranh giới và giao diện cần kiểm thử

Trước khi viết test case, hãy hiểu cấu trúc tích hợp. Một sơ đồ thành phần đơn giản giúp xác định ai gọi ai, dữ liệu đi theo hướng nào và nơi nào có thể phát sinh lỗi.

Ví dụ một luồng đăng ký khóa học:

```mermaid
flowchart LR
    A[Enrollment API] --> B[Enrollment Service]
    B --> C[Eligibility Policy]
    B --> D[Capacity Manager]
    B --> E[Enrollment Repository]
    B --> F[Event Publisher]
    E --> G[(Enrollment Database)]
    F --> H[Notification Handler]
```

Trong ví dụ này, phạm vi component integration có thể bao gồm API và service nội bộ, policy, capacity manager, repository và event publisher. Nếu Notification Handler là thành phần trong cùng ứng dụng, tương tác handler cũng có thể thuộc phạm vi tích hợp thành phần. Nếu thông điệp được gửi sang một hệ thống thông báo độc lập, phần giao tiếp qua ranh giới đó có thể thuộc kiểm thử tích hợp hệ thống.

### 2.1. Lập danh sách giao diện

Giao diện không chỉ là API HTTP. Các thành phần có thể tương tác qua nhiều cơ chế:

| Kiểu giao diện | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Lời gọi hàm hoặc phương thức | `service.register(command)` | Tham số, kiểu, giá trị trả về, ngoại lệ và thứ tự gọi. |
| API nội bộ | REST, GraphQL hoặc RPC giữa các module/service. | Schema, mã phản hồi, xác thực, timeout và hợp đồng. |
| Dữ liệu dùng chung | Bảng dữ liệu, cache hoặc cấu trúc bộ nhớ. | Quyền sở hữu, tính nhất quán, khóa và quy tắc cập nhật. |
| Sự kiện và thông điệp | Event bus, queue, callback. | Schema sự kiện, thứ tự, giao nhận, retry và xử lý trùng. |
| File hoặc luồng dữ liệu | CSV, JSON, stream hoặc tệp xuất/nhập nội bộ. | Định dạng, encoding, thứ tự trường, kích thước và dữ liệu lỗi. |
| Giao diện bất đồng bộ | Future, Promise, callback hoặc tác vụ nền. | Hoàn tất, lỗi, hủy, timeout và đồng bộ trạng thái. |

Với mỗi giao diện, ghi rõ thành phần cung cấp (provider), thành phần sử dụng (consumer), dữ liệu trao đổi, điều kiện gọi, kết quả và cách xử lý lỗi. Một hợp đồng giao diện rõ ràng là cơ sở kiểm thử quan trọng.

### 2.2. Kiểm tra hợp đồng giao diện

Hợp đồng (contract) mô tả những gì bên cung cấp cam kết và những gì bên sử dụng được phép kỳ vọng. Hợp đồng có thể được thể hiện qua interface trong mã, schema, tài liệu API, kiểu dữ liệu, quy tắc nghiệp vụ hoặc thỏa thuận về sự kiện.

Ví dụ hợp đồng cho `CapacityManager.reserve(courseId, studentId)`:

- Nhận mã khóa học và mã học viên hợp lệ.
- Chỉ giữ chỗ khi khóa học đang mở và còn sức chứa.
- Trả về kết quả thành công cùng mã reservation khi giữ chỗ được xác nhận.
- Trả về kết quả từ chối có thể phân biệt khi hết chỗ hoặc không đủ điều kiện.
- Không tạo reservation trùng cho cùng một yêu cầu logic.
- Nếu xảy ra lỗi kỹ thuật, không để lại trạng thái giữ chỗ một phần không thể giải thích.

Những điểm này cần được xác nhận với thiết kế và quy tắc nghiệp vụ thật của dự án. Ví dụ chỉ minh họa cách viết hợp đồng. Khi hợp đồng thay đổi, cả provider, consumer và test case liên quan cần được rà soát.

### 2.3. Dữ liệu qua ranh giới

Nhiều defect tích hợp bắt nguồn từ dữ liệu. Hãy kiểm tra:

- Tên trường, kiểu dữ liệu, định dạng và đơn vị đo.
- Giá trị bắt buộc, giá trị tùy chọn, null và giá trị mặc định.
- Quy tắc chuẩn hóa, chuyển đổi múi giờ, tiền tệ hoặc mã hóa.
- Mã định danh và quan hệ giữa các bản ghi.
- Giá trị enum và hành vi khi gặp giá trị mới hoặc không hợp lệ.
- Quy tắc làm tròn, độ chính xác và giới hạn kích thước.
- Dữ liệu có bị mất, lặp, đảo thứ tự hoặc thay đổi ý nghĩa khi chuyển qua nhiều thành phần không.

Ví dụ, một thành phần gửi `courseId` dưới dạng chuỗi, trong khi thành phần nhận kỳ vọng một số nguyên. Một trường `remainingSeats` có thể được hiểu là số chỗ chưa có đăng ký, trong khi thành phần khác tính cả chỗ đang giữ tạm. Cả hai trường hợp đều có thể khiến luồng nghiệp vụ sai dù từng thành phần xử lý đúng dữ liệu theo giả định riêng.

## 3. Những loại tương tác nội bộ cần kiểm thử

Kiểm thử tích hợp thành phần nên bao phủ nhiều hơn đường đi thành công. Hãy phân loại tương tác theo cách các thành phần phối hợp.

### 3.1. Lời gọi và thứ tự thực hiện

Kiểm tra thành phần điều phối gọi đúng phụ thuộc, đúng số lần và đúng thứ tự. Nếu một bước cần kết quả của bước trước, không được gọi bước sau khi điều kiện chưa đạt.

Ví dụ luồng đăng ký:

1. Xác thực yêu cầu và danh tính.
2. Kiểm tra điều kiện tiên quyết.
3. Giữ chỗ hoặc xác nhận sức chứa.
4. Lưu đăng ký theo cơ chế giao dịch đã thiết kế.
5. Phát sự kiện sau khi trạng thái chính được xác nhận.

Test case cần kiểm tra không chỉ kết quả cuối mà cả các lời gọi quan trọng. Khi học viên thiếu tiên quyết, `CapacityManager` không nên giữ chỗ và repository không nên tạo đăng ký đã xác nhận.

### 3.2. Truyền dữ liệu và ánh xạ dữ liệu

Kiểm tra dữ liệu đầu vào của thành phần này có được ánh xạ đúng sang dữ liệu đầu ra của thành phần tiếp theo hay không. Có thể dùng dữ liệu có giá trị đặc biệt như chuỗi rỗng, null, số 0, ký tự Unicode, giá trị biên hoặc enum không còn được hỗ trợ.

Ví dụ, `EligibilityPolicy` trả về `reasonCode = PREREQUISITE_MISSING`; `EnrollmentService` phải chuyển mã này thành phản hồi phù hợp mà không làm mất thông tin cần thiết. Nếu service chỉ kiểm tra boolean và bỏ qua reason code, giao diện có thể hiển thị sai lý do từ chối.

### 3.3. Chuyển trạng thái và dữ liệu dùng chung

Các thành phần có thể cùng đọc hoặc cập nhật một trạng thái. Kiểm tra:

- Trạng thái ban đầu và trạng thái sau từng bước.
- Quy tắc chuyển trạng thái hợp lệ.
- Tính nguyên tử của cập nhật nhiều bản ghi.
- Khóa, transaction isolation và khả năng xảy ra lost update.
- Cache có được cập nhật hoặc vô hiệu hóa đúng lúc không.
- Thành phần đọc có nhìn thấy dữ liệu mới theo cam kết nhất quán không.

Ví dụ, sau khi hủy đăng ký, số chỗ phải được giải phóng đúng một lần. Nếu `EnrollmentService` cập nhật trạng thái đăng ký nhưng `CapacityManager` không được gọi do lỗi, dữ liệu có thể không nhất quán. Test cần xác minh trạng thái sau cả thành công lẫn thất bại giữa chừng.

### 3.4. Ngoại lệ và xử lý lỗi

Kiểm tra cách lỗi đi qua ranh giới:

- Provider ném exception hoặc trả mã lỗi nào?
- Consumer có bắt, chuyển đổi hoặc truyền lỗi đúng không?
- Lỗi có bị nuốt khiến caller tưởng thành công không?
- Thông tin lỗi có đủ để điều tra nhưng không tiết lộ dữ liệu nhạy cảm không?
- Có rollback hoặc bù trừ khi một bước sau thất bại không?
- Retry có an toàn hay tạo tác động phụ lặp không?

Hãy kiểm thử cả lỗi dự kiến (ví dụ hết chỗ) và lỗi kỹ thuật (ví dụ repository timeout). Hai loại lỗi có thể cần phản hồi và cách phục hồi khác nhau.

### 3.5. Bất đồng bộ và sự kiện

Khi thành phần giao tiếp bằng event hoặc queue, kết quả không nhất thiết xuất hiện ngay lập tức. Kiểm tra:

- Sự kiện có được tạo với schema và định danh đúng không?
- Sự kiện được phát ở thời điểm nào so với commit dữ liệu?
- Handler có nhận và xử lý thông điệp đúng không?
- Hệ thống xử lý thông điệp trùng hoặc đến sai thứ tự thế nào?
- Retry, dead-letter queue và poison message được quản lý ra sao?
- Trạng thái cuối có hội tụ về kết quả mong đợi không?

Không nên kiểm tra bất đồng bộ bằng một khoảng `sleep` cố định rồi giả định mọi thứ đã hoàn tất. Tốt hơn là chờ một điều kiện quan sát được với timeout có giới hạn, hoặc sử dụng cơ chế đồng bộ dành riêng cho test.

### 3.6. Đồng thời và tranh chấp tài nguyên

Khi nhiều luồng hoặc request gọi các thành phần cùng lúc, có thể phát sinh race condition, deadlock, dữ liệu ghi đè hoặc xử lý trùng.

Ví dụ hai học viên cùng đăng ký khi chỉ còn một chỗ. Test cần xác minh chỉ một reservation thành công, tổng số đăng ký xác nhận không vượt sức chứa và không có reservation mồ côi. Không nên chỉ kiểm tra hai phản hồi HTTP; cần kiểm tra trạng thái dữ liệu sau khi các luồng hoàn tất.

### 3.7. Thời gian, tài nguyên và vòng đời

Kiểm tra timeout, retry, hủy tác vụ, đóng kết nối, giải phóng khóa, quản lý bộ nhớ và tài nguyên dùng chung. Một thành phần có thể hoạt động đúng trong một lần gọi nhưng làm rò rỉ kết nối khi được gọi hàng nghìn lần.

Đối với tương tác nhạy cảm thời gian, xác định nguồn thời gian, độ chính xác và điều kiện đồng hồ. Đối với tài nguyên, quan sát số lượng kết nối, file handle, thread hoặc bộ nhớ khi cần.

## 4. Chiến lược tích hợp thành phần

Chiến lược tích hợp quyết định cách ghép các thành phần và thời điểm kiểm thử. Lựa chọn phụ thuộc cấu trúc kiến trúc, mức độ sẵn sàng của thành phần, rủi ro giao diện và khả năng kiểm soát phụ thuộc.

### 4.1. Tích hợp big bang

Trong chiến lược big bang, nhiều hoặc tất cả thành phần được ghép lại rồi kiểm thử tích hợp cùng lúc.

**Ưu điểm:**

- Dễ tổ chức khi số thành phần nhỏ và chúng sẵn sàng cùng thời điểm.
- Không cần tạo nhiều stub hoặc driver tạm thời.

**Hạn chế:**

- Khi phát hiện lỗi, khó xác định ranh giới nào gây ra vấn đề.
- Nhiều phụ thuộc cùng thay đổi làm việc điều tra phức tạp.
- Lỗi tích hợp có thể chỉ được phát hiện muộn.

Big bang có thể phù hợp với một thay đổi nhỏ, ít thành phần và rủi ro thấp, nhưng thường không phù hợp với hệ thống có nhiều phụ thuộc hoặc yêu cầu phản hồi sớm.

### 4.2. Tích hợp top-down

Tích hợp top-down bắt đầu từ thành phần điều phối hoặc cấp cao, sau đó lần lượt tích hợp các thành phần cấp thấp hơn. Những phụ thuộc chưa sẵn sàng được thay bằng stub.

```text
        [Enrollment Service]
                 |
        [Eligibility Policy]
                 |
         [Capacity Manager]
                 |
       [Enrollment Repository]

Thứ tự minh họa: từ trên xuống; thành phần chưa có có thể dùng stub.
```

**Ưu điểm:** kiểm tra sớm luồng điều khiển và kiến trúc điều phối; có thể demo một luồng đầu cuối đơn giản khi tầng dưới chưa hoàn thiện.

**Hạn chế:** cần duy trì stub cho nhiều phụ thuộc; logic ở tầng thấp có thể được kiểm tra muộn; stub quá đơn giản có thể che giấu khác biệt so với thành phần thật.

### 4.3. Tích hợp bottom-up

Tích hợp bottom-up bắt đầu từ các thành phần cấp thấp hoặc dịch vụ nền, sau đó ghép dần lên thành phần điều phối. Các thành phần cấp cao chưa có được thay bằng driver.

```text
       [Enrollment Service]
                 ^
        [Capacity Manager]
                 ^
       [Enrollment Repository]

Thứ tự minh họa: từ dưới lên; driver gọi các thành phần đang được tích hợp.
```

**Ưu điểm:** kiểm tra sớm thành phần nền, truy cập dữ liệu và xử lý kỹ thuật; có thể phát hiện lỗi ở tầng thấp trước khi xây dựng luồng cấp cao.

**Hạn chế:** cần driver; luồng nghiệp vụ đầu cuối có thể xuất hiện muộn; việc tích hợp tầng trên có thể làm lộ các giả định chưa được kiểm tra.

### 4.4. Tích hợp sandwich hoặc hybrid

Chiến lược sandwich kết hợp top-down và bottom-up. Nhóm tích hợp từ tầng trên và tầng dưới song song rồi kết nối ở giữa. Cách này có thể phù hợp với hệ thống phân lớp hoặc nhiều nhóm làm việc độc lập.

Điều cần chú ý là hợp đồng ở điểm kết nối phải rõ. Nếu nhóm trên và nhóm dưới phát triển theo hai giả định khác nhau, lỗi giao diện có thể chỉ lộ ra khi hai nhánh được ghép.

### 4.5. Tích hợp theo lát cắt dọc

Trong phát triển lặp, nhóm có thể tích hợp theo một lát cắt chức năng nhỏ đi qua nhiều tầng: giao diện, API, service, repository và dữ liệu. Cách này giúp kiểm tra sớm một luồng có giá trị và nhận phản hồi từ toàn bộ đường đi.

Ví dụ, thay vì xây dựng toàn bộ tầng repository rồi mới nối API, nhóm hoàn thành một luồng “xem danh sách khóa học” xuyên qua các tầng, kiểm thử và cải thiện trước khi mở rộng sang lọc hoặc đăng ký.

### 4.6. So sánh lựa chọn

| Chiến lược | Phù hợp khi | Rủi ro chính cần quản lý |
| --- | --- | --- |
| Big bang | Ít thành phần, thay đổi nhỏ, tất cả phụ thuộc sẵn sàng. | Khó cô lập nguyên nhân khi có lỗi. |
| Top-down | Muốn kiểm tra sớm luồng điều phối hoặc kiến trúc cấp cao. | Stub có thể không phản ánh đúng hành vi thật. |
| Bottom-up | Muốn xác minh sớm thành phần nền và xử lý dữ liệu. | Driver có thể che giấu vấn đề của luồng cấp cao. |
| Sandwich | Nhiều tầng có thể phát triển và tích hợp song song. | Hợp đồng ở điểm nối và đồng bộ giữa nhóm. |
| Lát cắt dọc | Phát triển theo increment nhỏ, cần phản hồi đầu cuối sớm. | Phải kiểm soát phạm vi lát cắt và hồi quy tích lũy. |

Không có một chiến lược tốt nhất cho mọi dự án. Hãy chọn theo phụ thuộc, rủi ro, thời điểm sẵn sàng và khả năng quan sát lỗi.

## 5. Stub, driver, mock, fake và test harness

Khi một phụ thuộc chưa sẵn sàng hoặc cần cô lập điều kiện, người kiểm thử có thể dùng test double. Những công cụ này thay thế hoặc quan sát một thành phần trong phạm vi kiểm thử.

| Công cụ | Vai trò | Ví dụ |
| --- | --- | --- |
| **Stub** | Trả về phản hồi đã định trước để thay thế một phụ thuộc. | `EligibilityPolicy` stub trả về “không đủ tiên quyết”. |
| **Driver** | Đóng vai trò gọi thành phần đang kiểm thử khi caller thật chưa sẵn sàng. | Một chương trình test gọi trực tiếp `CapacityManager.reserve()`. |
| **Mock** | Mô phỏng phụ thuộc và thường cho phép xác minh tương tác hoặc kỳ vọng lời gọi. | Kiểm tra `EnrollmentService` không gọi repository khi policy từ chối. |
| **Fake** | Cài đặt đơn giản nhưng có hành vi thực thi được, thường dùng thay dịch vụ thật. | Repository lưu dữ liệu trong bộ nhớ để kiểm thử nhanh. |
| **Spy** | Ghi nhận lời gọi hoặc dữ liệu đi qua để kiểm tra tương tác. | Ghi số lần publisher được gọi và payload phát ra. |
| **Test harness** | Bộ khung hỗ trợ khởi chạy, điều khiển, quan sát và thu thập kết quả kiểm thử. | Script khởi tạo container, dữ liệu, dịch vụ và báo cáo test run. |

Tên gọi có thể khác nhau giữa thư viện và nhóm phát triển. Hãy quan tâm đến vai trò thực tế của test double hơn là tên API của công cụ.

### 5.1. Khi nào dùng test double?

Test double hữu ích khi:

- Phụ thuộc chưa được xây dựng hoặc chưa sẵn sàng.
- Cần tạo lỗi hiếm hoặc phản hồi khó tái hiện.
- Cần kiểm tra một tương tác cụ thể, chẳng hạn không phát sự kiện khi giao dịch thất bại.
- Muốn cô lập kiểm thử để kết quả ổn định và nhanh.
- Cần tránh gọi dịch vụ ngoài hoặc tạo chi phí không cần thiết.

### 5.2. Giới hạn của test double

Test double có thể không giống hành vi thật. Một stub luôn trả thành công không mô phỏng timeout; fake repository trong bộ nhớ có thể không phản ánh transaction hoặc constraint của cơ sở dữ liệu thật; mock kiểm tra số lần gọi có thể khiến test phụ thuộc vào cấu trúc nội bộ không quan trọng với người dùng.

Vì vậy:

- Chỉ mô phỏng hành vi cần thiết cho mục tiêu kiểm thử.
- Giữ hợp đồng giữa test double và phụ thuộc thật đồng bộ.
- Bổ sung kiểm thử với thành phần thật hoặc môi trường tích hợp đại diện ở nơi rủi ro yêu cầu.
- Tránh xác minh quá nhiều chi tiết triển khai khiến test dễ hỏng khi refactor không thay đổi hành vi.
- Ghi rõ phần nào được thay thế và giới hạn bằng chứng.

## 6. Thiết kế test case cho tương tác nội bộ

Test case tích hợp cần dựa trên hợp đồng, luồng điều khiển, dữ liệu, trạng thái và rủi ro. Một test case rõ ràng thường có ID, mục tiêu, thành phần liên quan, tiền điều kiện, dữ liệu, bước thực hiện, kết quả mong đợi, bằng chứng và trạng thái.

### 6.1. Kiểm thử đường đi thành công

Xác minh các thành phần phối hợp theo luồng thông thường. Ví dụ:

1. `EnrollmentService` nhận yêu cầu hợp lệ.
2. `EligibilityPolicy` xác nhận học viên đủ điều kiện.
3. `CapacityManager` giữ được một chỗ.
4. `EnrollmentRepository` lưu đăng ký.
5. `EventPublisher` phát sự kiện sau khi trạng thái chính được xác nhận.

Kết quả cần kiểm tra gồm phản hồi, trạng thái dữ liệu, số chỗ, sự kiện và số lần gọi quan trọng.

### 6.2. Kiểm thử đường đi từ chối

Thay đổi một điều kiện để xác minh thành phần điều phối dừng đúng lúc. Ví dụ, học viên thiếu tiên quyết:

- Policy trả kết quả từ chối và reason code.
- Capacity manager không giữ chỗ.
- Repository không tạo đăng ký xác nhận.
- Event publisher không phát sự kiện đăng ký thành công.
- Caller nhận được kết quả từ chối phù hợp.

Điểm quan trọng là kiểm tra cả **điều không được xảy ra**. Chỉ xác nhận phản hồi “từ chối” là chưa đủ nếu hệ thống vẫn trừ chỗ hoặc phát sự kiện thành công.

### 6.3. Kiểm thử dữ liệu biên và không hợp lệ

Kiểm tra null, trường thiếu, chuỗi rỗng, kiểu sai, mã không tồn tại, giá trị vượt giới hạn, enum không hỗ trợ và dữ liệu Unicode khi có liên quan. Xác minh thành phần nhận xử lý theo hợp đồng và không làm trạng thái bị hỏng.

### 6.4. Kiểm thử thứ tự và số lần gọi

Khi thứ tự có ý nghĩa, dùng spy hoặc mock để xác minh trình tự. Ví dụ:

```text
Khi policy từ chối:
  gọi EligibilityPolicy một lần
  không gọi CapacityManager
  không gọi EnrollmentRepository.save
  không gọi EventPublisher.publish

Khi đăng ký thành công:
  kiểm tra điều kiện
  giữ chỗ
  lưu đăng ký theo giao dịch
  phát sự kiện theo chính sách sau commit
```

Không phải mọi tương tác đều cần kiểm tra chính xác thứ tự. Chỉ khóa thứ tự khi đó là yêu cầu hoặc điều kiện cần để bảo đảm tính đúng đắn. Nếu không, test có thể trở nên mong manh khi nhóm thay đổi cách triển khai.

### 6.5. Kiểm thử lỗi giữa chừng và rollback

Giả sử giữ chỗ thành công nhưng repository không lưu được do lỗi cơ sở dữ liệu. Nhóm cần xác định chính sách:

- Reservation có được giải phóng không?
- Trạng thái giao dịch có được rollback không?
- Có sự kiện thành công nào được phát ra không?
- Caller nhận mã lỗi nào và có thể gửi lại an toàn không?
- Log có đủ thông tin điều tra mà không lộ dữ liệu nhạy cảm không?

Test nên chủ động tạo lỗi tại từng ranh giới quan trọng và xác minh trạng thái cuối. Với hệ thống dùng saga hoặc bù trừ thay cho transaction xuyên thành phần, cần kiểm tra từng bước bù trừ và hành vi khi bù trừ cũng thất bại.

### 6.6. Kiểm thử tương tác bất đồng bộ

Ví dụ publisher phát `EnrollmentConfirmed` và handler tạo thông báo. Kiểm tra:

- Payload có mã học viên, mã khóa học và định danh sự kiện chính xác.
- Sự kiện chỉ được phát khi đăng ký đã được xác nhận theo chính sách.
- Handler xử lý một sự kiện hợp lệ đúng một lần về mặt tác động nghiệp vụ, kể cả khi nhận thông điệp lặp.
- Thông điệp lỗi được retry hoặc đưa vào nơi xử lý lỗi theo thiết kế.
- Sự kiện đến trễ hoặc sai thứ tự không làm trạng thái bị lùi ngoài ý muốn.

### 6.7. Kiểm thử tương tác đồng thời

Thiết kế test với hai hoặc nhiều luồng đồng thời, dùng barrier hoặc cơ chế đồng bộ để tạo thời điểm tranh chấp có thể lặp lại. Sau khi tất cả luồng hoàn tất, kiểm tra bất biến: số đăng ký xác nhận không vượt sức chứa, không có bản ghi trùng và không còn reservation không được giải phóng.

## 7. Ví dụ ma trận test case tích hợp

Giả sử luồng nội bộ gồm `EnrollmentService`, `EligibilityPolicy`, `CapacityManager`, `EnrollmentRepository` và `EventPublisher`. Bảng sau minh họa cách tổ chức test condition:

| ID | Tình huống | Thành phần tương tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| CIT-01 | Học viên đủ điều kiện, khóa học còn chỗ. | Service, policy, capacity, repository, publisher | Một đăng ký được lưu; chỗ giảm một; sự kiện được phát theo hợp đồng. |
| CIT-02 | Học viên thiếu tiên quyết. | Service, policy | Trả lý do từ chối; không giữ chỗ, không lưu đăng ký xác nhận. |
| CIT-03 | Khóa học hết chỗ. | Service, policy, capacity | Từ chối; không tạo bản ghi xác nhận hoặc sự kiện thành công. |
| CIT-04 | Repository lỗi sau khi giữ chỗ. | Service, capacity, repository | Rollback hoặc bù trừ theo thiết kế; không để trạng thái mồ côi. |
| CIT-05 | Gửi lại cùng yêu cầu. | Service, repository, capacity | Không tạo đăng ký hoặc giữ chỗ trùng. |
| CIT-06 | Publisher lỗi sau commit. | Service, repository, publisher | Trạng thái đăng ký theo chính sách; sự kiện được xử lý lại an toàn nếu có cơ chế outbox/retry. |
| CIT-07 | Hai yêu cầu tranh chỗ cuối. | Service, capacity, repository | Chỉ một đăng ký được xác nhận; dữ liệu nhất quán. |
| CIT-08 | Policy trả reason code không được ánh xạ. | Policy, service, API mapper | Hệ thống xử lý an toàn, có log và phản hồi theo hợp đồng lỗi. |

ID và hành vi trong bảng là ví dụ. Khi triển khai thực tế, phải căn cứ vào hợp đồng và kiến trúc đã được duyệt. Nếu hệ thống dùng cơ chế outbox, transaction hoặc saga, kết quả mong đợi cần phản ánh cơ chế đó.

## 8. Chuẩn bị môi trường và dữ liệu kiểm thử

Kiểm thử tích hợp dễ bị ảnh hưởng bởi trạng thái phụ thuộc. Một môi trường dùng chung có dữ liệu thay đổi liên tục có thể khiến kết quả không ổn định hoặc khó tái hiện.

### 8.1. Môi trường

Trước khi chạy, xác nhận:

- Phiên bản của từng thành phần và tương thích giữa chúng.
- Cấu hình kết nối, endpoint nội bộ, timeout và retry.
- Phiên bản schema, migration và dữ liệu tham chiếu.
- Cấu hình queue, event bus, cache và transaction.
- Quyền, tài khoản và bí mật cần thiết được cấp qua cơ chế an toàn.
- Log, metric, trace và correlation ID có thể thu thập.
- Các test run song song được cô lập dữ liệu và tài nguyên.

Không dùng bí mật thật trong test log hoặc mã nguồn. Dùng cấu hình kiểm thử và secret store theo quy trình của tổ chức.

### 8.2. Dữ liệu

Chuẩn bị dữ liệu cho các trường hợp:

- Thành phần nhận dữ liệu hợp lệ, không hợp lệ và dữ liệu biên.
- Mã định danh tồn tại, không tồn tại và thuộc phạm vi khác.
- Trạng thái ban đầu khác nhau.
- Nhiều bản ghi liên quan và quan hệ dữ liệu.
- Thông điệp lặp, đến trễ hoặc sai thứ tự.
- Nhiều yêu cầu tranh chấp cùng tài nguyên.

Ưu tiên fixture hoặc script seed có phiên bản để tạo dữ liệu lặp lại. Sau mỗi lần chạy, cần làm sạch hoặc khôi phục trạng thái. Nếu test thay đổi dữ liệu dùng chung, xác định cách cô lập hoặc khóa để không ảnh hưởng test khác.

### 8.3. Quan sát và bằng chứng

Một test tích hợp có thể thất bại ở một thành phần trung gian. Để xác định nguyên nhân, cần thu thập:

- Correlation ID hoặc trace ID xuyên suốt các lời gọi.
- Log có cấu trúc ở các thành phần liên quan.
- Request/response đã loại bỏ dữ liệu nhạy cảm.
- Số lần gọi, thời gian, timeout và retry.
- Trạng thái dữ liệu trước và sau giao dịch.
- Thông điệp được phát, nhận, retry hoặc đưa vào hàng đợi lỗi.

Không nên chỉ lưu thông báo lỗi cuối cùng. Một trace xuyên thành phần giúp xác định ranh giới đầu tiên có hành vi sai.

## 9. Thực hiện kiểm thử tích hợp từng bước

Một quy trình thực hành có thể gồm:

1. **Xác định phạm vi:** liệt kê thành phần, giao diện, phụ thuộc và ranh giới tích hợp.
2. **Đọc hợp đồng:** xem interface, schema, tài liệu, quy tắc dữ liệu và hành vi lỗi.
3. **Phân tích rủi ro:** ưu tiên giao diện quan trọng, giao dịch, quyền, dữ liệu và luồng đồng thời.
4. **Chọn chiến lược:** quyết định top-down, bottom-up, sandwich, lát cắt dọc hoặc big bang trong phạm vi phù hợp.
5. **Chọn test double:** xác định phụ thuộc nào cần stub, driver, mock hoặc fake và giới hạn của chúng.
6. **Thiết kế test case:** bao gồm thành công, từ chối, biên, lỗi, thứ tự, trạng thái và đồng thời.
7. **Chuẩn bị môi trường:** đồng bộ phiên bản, cấu hình, dữ liệu, quyền và khả năng quan sát.
8. **Thực thi theo lát cắt:** tích hợp từng nhóm nhỏ, kiểm tra ngay và ghi nhận failure.
9. **Điều tra và sửa:** xác định thành phần hoặc hợp đồng gây lỗi, tạo defect có bằng chứng.
10. **Xác nhận và hồi quy:** kiểm tra bản sửa và các tương tác liên quan.
11. **Cập nhật truy vết:** liên kết test case, yêu cầu, giao diện, defect và test run.
12. **Đánh giá rủi ro còn lại:** ghi rõ phụ thuộc chưa kiểm tra hoặc phần đang dùng test double.

Khi một nhóm thành phần nhỏ đã ổn định, tiếp tục tích hợp với nhóm kế tiếp. Cách làm tăng dần này thường giúp khoanh vùng lỗi dễ hơn và cung cấp phản hồi sớm.

## 10. Tự động hóa kiểm thử tích hợp

Các tương tác nội bộ có thể được kiểm tra tự động bằng test ở cấp service, module, API nội bộ, database hoặc event handler. Tự động hóa hữu ích khi test có thể chạy lặp lại, kết quả mong đợi rõ và môi trường có thể kiểm soát.

### 10.1. Những phần nên tự động hóa

- Hợp đồng giao diện và schema.
- Ánh xạ dữ liệu và quy tắc chuyển đổi.
- Luồng gọi thành phần và xử lý kết quả.
- Giao dịch, rollback và bất biến dữ liệu.
- Xử lý lỗi, timeout, retry và idempotency.
- Sự kiện, thông điệp và xử lý trùng.
- Các kịch bản hồi quy có tần suất chạy cao.

### 10.2. Những điều cần tránh

- Mock mọi phụ thuộc đến mức không còn kiểm tra tích hợp thật.
- Dùng database trong bộ nhớ nhưng kết luận đã kiểm chứng transaction của database thật.
- Chia sẻ dữ liệu giữa test khiến kết quả phụ thuộc thứ tự.
- Dùng sleep cố định để chờ sự kiện bất đồng bộ.
- Chỉ kiểm tra số lần gọi mà không kiểm tra kết quả nghiệp vụ.
- Kiểm tra quá nhiều chi tiết nội bộ khiến test hỏng khi refactor.
- Bỏ qua test flaky hoặc tự động retry che khuất lỗi.

### 10.3. Đặt kiểm thử vào pipeline

Một pipeline có thể chạy unit test trước, sau đó component integration test, contract test và một tập system smoke test. Các test tích hợp cần môi trường hoặc dịch vụ phụ thuộc nặng có thể chạy trong job riêng hoặc theo lịch, nhưng phải có cơ chế báo cáo rõ ràng.

Khi pipeline thất bại, phân loại nguyên nhân: defect sản phẩm, defect test, lỗi cấu hình, dữ liệu hoặc hạ tầng. Lưu log và trace đủ để người khác điều tra mà không cần chạy lại nhiều lần theo cách không kiểm soát.

## 11. Đánh giá rủi ro và mức bao phủ

Không phải mọi giao diện đều có cùng mức rủi ro. Hãy ưu tiên theo khả năng xảy ra lỗi và hậu quả nếu lỗi xuất hiện. Có thể dùng mô hình định tính hoặc thang điểm đã thống nhất:

\[
\text{Rủi ro} = \text{Khả năng xảy ra} \times \text{Mức tác động}
\]

Mô hình này hỗ trợ ưu tiên, không phải phép đo chính xác tuyệt đối. Với component integration, các rủi ro cao thường gồm:

- Giao diện xử lý tiền, quyền, dữ liệu cá nhân hoặc giao dịch quan trọng.
- Các thành phần cùng cập nhật một trạng thái hoặc tài nguyên.
- Giao tiếp bất đồng bộ có retry hoặc giao nhận ít nhất một lần.
- Nhiều thành phần có phiên bản hoặc schema thay đổi độc lập.
- Đường đi lỗi và rollback phức tạp.
- Thành phần nền được nhiều luồng nghiệp vụ dùng chung.

### 11.1. Bao phủ giao diện

Ma trận giao diện giúp theo dõi nơi đã có bằng chứng:

| Giao diện | Producer | Consumer | Rủi ro | Kiểm tra cần có | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| Eligibility result | Eligibility Policy | Enrollment Service | Cao | Kết quả, reason code, dữ liệu biên | Theo test run |
| Reservation | Capacity Manager | Enrollment Service | Rất cao | Sức chứa, gửi lại, đồng thời, rollback | Theo test run |
| Repository save | Enrollment Repository | Enrollment Service | Rất cao | Schema, transaction, constraint, lỗi lưu | Theo test run |
| Enrollment event | Event Publisher | Notification Handler | Cao | Schema, thời điểm phát, retry, duplicate | Theo test run |

Một giao diện được liệt kê chưa có nghĩa đã được kiểm thử. Hãy ghi test case và test run cụ thể, điều kiện, phiên bản và bằng chứng.

### 11.2. Bao phủ tương tác và luồng

Ngoài việc đếm giao diện, cần đánh giá:

- Các đường đi thành công và từ chối quan trọng.
- Các kết hợp thành phần trong luồng nghiệp vụ.
- Các đường đi lỗi và phục hồi.
- Các chuyển trạng thái và bất biến dữ liệu.
- Các tình huống đồng thời và bất đồng bộ.
- Các phiên bản hoặc cấu hình phụ thuộc được hỗ trợ.

Bao phủ câu lệnh hoặc nhánh trong mã có thể bổ sung thông tin nhưng không thay thế bao phủ hợp đồng và tương tác. Mã có thể được thực thi mà không kiểm tra dữ liệu truyền qua ranh giới có đúng hay không.

### 11.3. Báo cáo giới hạn bằng chứng

Nếu test dùng stub cho repository, hãy ghi rõ transaction của database thật chưa được kiểm tra. Nếu event handler được gọi trực tiếp thay vì qua queue, hãy nêu phần giao nhận, retry và thứ tự thông điệp còn thiếu. Báo cáo giới hạn giúp người ra quyết định hiểu chính xác điều gì đã được xác minh.

## 12. Ghi nhận defect trong kiểm thử tích hợp

Một báo cáo defect tích hợp cần đủ thông tin để khoanh vùng tương tác bị lỗi:

- Phiên bản các thành phần và cấu hình tương ứng.
- Sơ đồ hoặc tên các thành phần liên quan.
- Giao diện, lời gọi hoặc sự kiện gây lỗi.
- Tiền điều kiện, dữ liệu và thứ tự thao tác.
- Kết quả mong đợi và kết quả thực tế.
- Correlation ID, trace, log và request/response đã che bí mật.
- Trạng thái dữ liệu trước và sau khi xảy ra lỗi.
- Tần suất tái hiện và điều kiện đồng thời nếu có.
- Phạm vi ảnh hưởng và test case liên quan.

Ví dụ tiêu đề tốt: “EnrollmentService vẫn phát EnrollmentConfirmed khi repository rollback do lỗi lưu”. Tiêu đề này mô tả hành vi sai và ranh giới liên quan, giúp nhóm điều tra nhanh hơn tiêu đề chung như “Đăng ký bị lỗi”.

Không kết luận ngay thành phần nào là nguyên nhân chỉ vì lỗi xuất hiện tại đó. Failure có thể do consumer truyền dữ liệu sai, provider vi phạm hợp đồng, cấu hình không phù hợp hoặc tương tác của nhiều thành phần. Điều tra cần dựa trên trace và trạng thái thực tế.

## 13. Ví dụ thực hành: tích hợp luồng đăng ký

Giả sử một subsystem có các thành phần:

- `EnrollmentController`: nhận request và trả response.
- `EnrollmentService`: điều phối nghiệp vụ.
- `EligibilityPolicy`: kiểm tra điều kiện học tập.
- `CapacityManager`: kiểm soát sức chứa.
- `EnrollmentRepository`: lưu trạng thái đăng ký.
- `EventPublisher`: phát sự kiện cho handler nội bộ.

### 13.1. Trường hợp thành công

Tiền điều kiện: học viên đang hoạt động, đủ tiên quyết, chưa đăng ký khóa học, khóa học còn một chỗ.

Thao tác: gửi yêu cầu đăng ký hợp lệ.

Kết quả mong đợi:

1. Controller chuyển dữ liệu đúng sang service.
2. Service gọi policy với đúng mã học viên và khóa học.
3. Policy trả kết quả đủ điều kiện.
4. Service yêu cầu giữ chỗ.
5. Repository lưu một lượt đăng ký theo cơ chế giao dịch.
6. Sự kiện được phát đúng thời điểm theo hợp đồng.
7. Response phản ánh trạng thái đã xác nhận.
8. Số chỗ còn lại bằng 0 và không có bản ghi trùng.

### 13.2. Trường hợp thiếu tiên quyết

Tiền điều kiện: học viên thiếu một học phần tiên quyết; khóa học còn chỗ.

Kết quả mong đợi: policy trả từ chối; service chuyển lý do phù hợp; capacity không giữ chỗ; repository không tạo đăng ký xác nhận; publisher không phát sự kiện thành công.

### 13.3. Lỗi sau khi giữ chỗ

Tiền điều kiện: học viên đủ điều kiện, capacity manager có thể giữ chỗ, repository được cấu hình để trả lỗi lưu trong test.

Kết quả mong đợi cần theo thiết kế giao dịch: hệ thống rollback hoặc thực hiện bù trừ để giải phóng chỗ; không phát sự kiện xác nhận; caller nhận kết quả lỗi có thể xử lý; trạng thái dữ liệu cuối không còn reservation mồ côi.

### 13.4. Hai yêu cầu đồng thời

Tiền điều kiện: khóa học còn đúng một chỗ; hai học viên đều đủ điều kiện.

Thao tác: gửi hai yêu cầu gần như đồng thời và đồng bộ điểm bắt đầu để tạo tranh chấp.

Kết quả mong đợi: tối đa một yêu cầu được xác nhận; yêu cầu còn lại nhận kết quả hết chỗ hoặc kết quả cạnh tranh đã định nghĩa; dữ liệu cuối không vượt sức chứa và không có reservation mồ côi.

### 13.5. Câu hỏi khi điều tra

- Lời gọi đầu tiên có nhận đúng mã học viên và khóa học không?
- Policy trả gì và service có sử dụng kết quả đó không?
- Capacity manager có ghi nhận reservation nào và có khóa tài nguyên đúng cách không?
- Repository commit hay rollback? Có transaction boundary nào bị đặt sai không?
- Event được phát trước hay sau khi dữ liệu chính được xác nhận?
- Retry có làm lặp side effect không?
- Trace có correlation ID xuyên suốt các thành phần không?

Ví dụ này cho thấy kiểm thử tích hợp cần xem cả tương tác, trạng thái trung gian và trạng thái cuối cùng. Chỉ kiểm tra response của controller không đủ để chứng minh các thành phần phối hợp đúng.

## 14. Những sai lầm thường gặp

- **Nhầm kiểm thử tích hợp với kiểm thử từng thành phần:** chỉ kiểm tra hàm riêng mà không kiểm tra hợp đồng giữa chúng.
- **Ghép quá nhiều thành phần cùng lúc:** khi lỗi xuất hiện, khó khoanh vùng nguyên nhân.
- **Dùng stub quá đơn giản:** test Pass nhưng hành vi thật khác về lỗi, transaction hoặc dữ liệu.
- **Chỉ kiểm tra đường đi thành công:** bỏ qua từ chối, lỗi giữa chừng, rollback và retry.
- **Chỉ kiểm tra response:** không xác minh dữ liệu và tác động phụ ở các thành phần liên quan.
- **Bỏ qua thứ tự và số lần gọi:** gây gọi lặp, phát sự kiện sớm hoặc cập nhật sai trạng thái.
- **Không kiểm tra hợp đồng dữ liệu:** lỗi kiểu, đơn vị, null hoặc enum chỉ xuất hiện khi tích hợp thật.
- **Dùng sleep cố định cho bất đồng bộ:** test chập chờn theo tải và thời gian môi trường.
- **Không cô lập dữ liệu:** các test ảnh hưởng lẫn nhau và khó tái lập.
- **Không giữ trace xuyên thành phần:** điều tra mất thời gian và dễ quy sai nguyên nhân.
- **Không chạy hồi quy sau thay đổi giao diện:** một sửa đổi có thể phá consumer khác.

## 15. Checklist thiết kế và thực hiện

Trước khi kết luận một hoạt động kiểm thử tích hợp thành phần đã đủ bằng chứng, hãy kiểm tra:

- [ ] Ranh giới thành phần và phạm vi tích hợp đã được xác định.
- [ ] Provider, consumer và hợp đồng của từng giao diện đã rõ.
- [ ] Dữ liệu, kiểu, đơn vị, null, enum và quy tắc ánh xạ đã được xem xét.
- [ ] Đường đi thành công, từ chối và lỗi giữa chừng đã có test case phù hợp.
- [ ] Thứ tự lời gọi và số lần gọi quan trọng đã được kiểm chứng.
- [ ] Trạng thái dùng chung, transaction, rollback và bất biến dữ liệu đã được kiểm tra.
- [ ] Sự kiện, retry, duplicate và xử lý bất đồng bộ đã được xem xét khi có liên quan.
- [ ] Tình huống đồng thời và tranh chấp tài nguyên được kiểm thử theo rủi ro.
- [ ] Stub, driver, mock và fake được dùng có chủ đích; giới hạn của chúng được ghi lại.
- [ ] Môi trường, phiên bản, cấu hình và dữ liệu có thể tái lập.
- [ ] Log, trace, correlation ID và bằng chứng đủ để khoanh vùng failure.
- [ ] Defect có bước tái hiện, kết quả mong đợi/thực tế và trạng thái dữ liệu.
- [ ] Kiểm thử xác nhận và hồi quy đã bao phủ các tương tác bị ảnh hưởng.
- [ ] Những giao diện hoặc hành vi chưa có bằng chứng được ghi rõ trong báo cáo rủi ro.

## Kết luận

Kiểm thử tích hợp thành phần xác minh rằng các module hoặc thành phần phối hợp đúng qua giao diện và luồng dữ liệu nội bộ. Để thực hiện hiệu quả, nhóm cần hiểu ranh giới, hợp đồng, thứ tự gọi, trạng thái, lỗi và các tương tác đồng bộ hoặc bất đồng bộ; chọn chiến lược tích hợp và test double phù hợp; chuẩn bị môi trường, dữ liệu và khả năng quan sát; sau đó thiết kế kiểm thử theo rủi ro. Bằng chứng phải bao gồm cả kết quả cuối và những tác động quan trọng giữa các thành phần. Khi phát hiện defect, cần khoanh vùng bằng trace, kiểm tra bản sửa và chạy hồi quy trên các giao diện liên quan.
