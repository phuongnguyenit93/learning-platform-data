# Đánh giá đánh đổi giữa đơn giản, khả năng mở rộng và chi phí bảo trì

## 1. Vì sao phải cân nhắc đánh đổi kiến trúc?

Kiến trúc ứng dụng tốt không nhất thiết là kiến trúc có nhiều tầng, nhiều module hoặc áp dụng nhiều mẫu thiết kế nhất. Đó là tập hợp quyết định giúp sản phẩm **đáp ứng yêu cầu hiện tại, thích nghi với thay đổi và được bảo trì trong mức chi phí chấp nhận được**.

Một ứng dụng Android/iOS có ba màn hình thông tin có thể dùng một cấu trúc đơn giản. Một ứng dụng phục vụ nhân viên hiện trường, có nhiều nhóm phát triển, dữ liệu ngoại tuyến, tích hợp phần cứng và các quy tắc bảo mật thường cần ranh giới trách nhiệm rõ hơn. Tuy nhiên, xây quá nhiều abstraction sớm cũng khiến việc sửa một trường dữ liệu phải đi qua nhiều lớp mà chưa tạo ra giá trị tương xứng.

Ba mục tiêu cần đánh giá cùng nhau:

- **Đơn giản:** dễ hiểu, dễ phát triển và dễ xác định nơi một thay đổi phải diễn ra.
- **Khả năng mở rộng:** thêm tính năng, lượng dữ liệu, thiết bị, nhóm phát triển hoặc đáp ứng lượng sử dụng tăng mà không phải xây lại toàn bộ.
- **Chi phí bảo trì:** công sức sửa lỗi, cập nhật SDK/hệ điều hành, thay đổi nghiệp vụ, kiểm thử, phát hành và quản lý phụ thuộc trong suốt vòng đời.

Vì sản phẩm còn phải làm việc với SDK gốc, vòng đời Android/iOS, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đôi khi giải pháp đa nền tảng, một kiến trúc thuận tiện ban đầu có thể phát sinh chi phí lớn khi vận hành lâu dài. Ngược lại, ranh giới kỹ thuật hữu ích cho tương lai có thể không đáng thiết lập nếu sản phẩm chỉ là thử nghiệm ngắn hạn.

**Kết quả học tập:** người học có thể phân biệt các loại khả năng mở rộng, nhận diện chi phí kiến trúc, so sánh phương án theo điều kiện bắt buộc và ma trận trọng số, tính chi phí theo thời gian, đồng thời đặt tín hiệu để quyết định lúc nào cần tái cấu trúc.

## 2. Hiểu đúng từng mục tiêu

### 2.1. Đơn giản không chỉ là ít dòng mã

Có hai loại đơn giản cần phân biệt:

1. **Đơn giản khi tạo phiên bản đầu:** ít tệp, ít công cụ, ít cấu hình build và ít bước để thêm một màn hình.
2. **Đơn giản khi thay đổi:** dễ tìm trách nhiệm, sửa được một quy tắc mà ít chạm vào mã không liên quan và có thể kiểm chứng nhanh.

Viết tất cả xử lý vào một màn hình có thể rất nhanh lúc đầu nhưng về sau gây khó khi API thay đổi, dữ liệu cần lưu ngoại tuyến hoặc quyền camera bị thu hồi. Ngược lại, tạo một interface, use case và mapper mới cho từng thao tác không có quy tắc nghiệp vụ có thể làm tăng gánh nặng đọc mã mà chưa thu được lợi ích.

Các dấu hiệu của sự đơn giản có ích:

- Giao diện tập trung hiển thị và nhận hành động; dữ liệu, quy tắc nghiệp vụ và tương tác hệ điều hành có nơi phụ trách rõ.
- Người mới có thể lần theo luồng **hành động → xử lý → cập nhật trạng thái → phản hồi giao diện**.
- Thay đổi trong một tính năng hiếm khi buộc sửa các tính năng không liên quan.
- Luồng quan trọng có bài kiểm thử phù hợp, không phụ thuộc hoàn toàn vào thao tác thủ công.
- Tránh trùng logic, phụ thuộc vòng và các lớp chỉ chuyển tiếp một lời gọi mà không thêm giá trị.

Số lớp, số file và số dòng mã riêng lẻ không chứng minh một kiến trúc đơn giản hay phức tạp. Một lớp rất lớn có thể giữ số file thấp nhưng làm tăng chi phí đọc, review và thử nghiệm.

### 2.2. Khả năng mở rộng có nhiều chiều

| Chiều mở rộng | Câu hỏi cụ thể | Tác động của kiến trúc client |
|---|---|---|
| Tính năng | Thêm đặt lịch, báo cáo, thanh toán có ảnh hưởng hàng loạt màn hình không? | Ranh giới nghiệp vụ, quản lý trạng thái, hợp đồng dữ liệu. |
| Nhóm phát triển | Hai hoặc nhiều nhóm có thể giao việc độc lập không? | Sở hữu module, API nội bộ, kiểm soát phụ thuộc chéo. |
| Dữ liệu trên thiết bị | Danh sách và ảnh tăng lên có gây đầy bộ nhớ hoặc làm chậm không? | Phân trang, đánh chỉ mục, cache giới hạn, dọn tệp, migration. |
| Dùng offline | Có xử lý được nhiều bản ghi chưa đồng bộ và xung đột không? | Lưu bền vững, hàng đợi, retry/idempotency, quy tắc đối chiếu. |
| Nền tảng | Thêm phiên bản Android/iOS, thiết bị hoặc SDK gốc có khó không? | Adapter tích hợp OS, kiểm thử và chính sách hỗ trợ thiết bị. |
| Phát hành | Có thể cập nhật thường xuyên mà kiểm thử hồi quy vẫn kiểm soát được không? | Hợp đồng module, kiểm thử tự động, CI và quan sát lỗi. |
| Người dùng đồng thời | Máy chủ có chịu được lượng yêu cầu tăng không? | Client có thể phân trang, gộp yêu cầu và cache; backend vẫn quyết định phần lớn khả năng chịu tải. |

**Đặc biệt:** chia ứng dụng di động thành nhiều module không tự tăng khả năng chịu hàng triệu kết nối của máy chủ. Khả năng chịu tải phụ thuộc thiết kế dịch vụ, cơ sở dữ liệu, API và hạ tầng. Không được đánh đồng mở rộng **mã nguồn client** với mở rộng **năng lực backend**.

### 2.3. Chi phí bảo trì có phần ẩn

Ngoài công sức viết tính năng ban đầu, ứng dụng phải liên tục sửa lỗi vòng đời, lỗi mạng, thay đổi nghiệp vụ, tối ưu hiệu năng, cập nhật SDK, thư viện và hệ điều hành, đảm bảo tương thích thiết bị, sửa migration dữ liệu cục bộ, rà soát bảo mật và phát hành lên cửa hàng ứng dụng.

Chi phí còn đến từ người mới học kiến trúc, xung đột mã giữa các nhóm, chạy CI, đánh giá pull request, duy trì tài liệu và quản lý thư viện/plugin bên thứ ba. **Trừu tượng hóa là một khoản đầu tư có chi phí duy trì**, không phải công cụ miễn phí để làm mọi thay đổi trong tương lai trở nên dễ dàng.

## 3. Các lực kéo trong quyết định kiến trúc

| Quyết định | Lợi ích ngắn hạn | Chi phí hoặc rủi ro dài hạn | Khi nào hợp lý? |
|---|---|---|---|
| Để logic vào UI/ViewModel | Bắt đầu nhanh, ít lớp | Dễ trộn hiển thị, API, lưu trữ và quy tắc nghiệp vụ | Luồng nhỏ, logic đơn giản, có kỷ luật tách dần. |
| Tách UI và repository | Dữ liệu có nơi phụ trách, dễ kiểm thử hơn | Thêm hợp đồng, wiring và mapping nếu cần | Ứng dụng có dữ liệu mạng/cục bộ hoặc nhiều màn hình. |
| Tạo use case cho mọi hành động | Quy ước đồng nhất | Nhiều lớp chuyển tiếp vô nghĩa | Chỉ hữu ích nếu thực sự có logic, chính sách hoặc phối hợp nhiều nguồn. |
| Chia module ngay từ đầu | Chuẩn bị khả năng sở hữu độc lập | Cấu hình build, DI, kiểm soát dependency và API module phức tạp | Nhiều nhóm, ranh giới nghiệp vụ ổn định, quy mô có căn cứ. |
| Giữ một module được phân lớp | Ít chi phí khởi tạo và thay đổi cấu trúc | Phụ thuộc chéo dễ lan nếu thiếu kỷ luật | MVP, nhóm nhỏ, phạm vi còn thay đổi nhiều. |
| Bọc SDK camera/vị trí sau adapter | Cô lập phần cứng, dễ mock và thay thế | Phải duy trì adapter và biểu đạt khác biệt OS | Có nhiều chỗ dùng, SDK khó kiểm thử hoặc khác biệt Android/iOS đáng kể. |
| Dùng một codebase đa nền tảng | Chia sẻ UI/logic nếu hai OS tương đồng | Plugin/bridge, vòng đời, quyền, hiệu năng hoặc UX đặc thù có thể tăng công sức | Hai nền tảng cần nhiều tính năng chung, năng lực đội ngũ phù hợp. |
| Viết native Android và iOS | Tích hợp API gốc và UX đặc thù trực tiếp | Nhiều phần phải phát triển, kiểm thử và duy trì riêng | Tính năng phụ thuộc sâu vào OS hoặc yêu cầu khác biệt nền tảng lớn. |

Các lợi ích và rủi ro trên là **giả thuyết ban đầu cần kiểm chứng bằng tình huống cụ thể**. Kiến trúc nhiều tầng có thể vẫn rất nhanh nếu đội đã có nền tảng xây dựng tốt; ứng dụng một module vẫn có thể dễ bảo trì nếu các ranh giới được tuân thủ.

## 4. Chốt bối cảnh trước khi chọn phương án

Một quyết định nên bắt đầu bằng bản mô tả ngắn gồm:

1. **Hành trình quan trọng:** người dùng cần hoàn thành tác vụ nào và lỗi nào gây tổn thất thật?
2. **Quy mô có bằng chứng:** chức năng đang có, lượng dữ liệu, thiết bị hỗ trợ, số người phát triển, tần suất cập nhật.
3. **Ràng buộc Android/iOS:** quyền, camera, vị trí, thông báo, ngoại tuyến, tác vụ nền, giới hạn pin và RAM.
4. **Ràng buộc tổ chức:** thời hạn MVP, ngân sách, kinh nghiệm Kotlin/Swift/Flutter/React Native, năng lực CI và QA.
5. **Điều kiện bắt buộc:** không mất nháp đã xác nhận lưu, không tạo giao dịch trùng, bảo vệ dữ liệu nhạy cảm, kiểm tra quyền truy cập.
6. **Điều chưa chắc chắn:** kế hoạch nhiều nhóm, nhu cầu tích hợp phần cứng hoặc tăng chức năng trong tương lai đã được xác nhận hay chưa.

Tách **điều kiện bắt buộc** khỏi **tiêu chí tối ưu**. Nếu ứng dụng hiện trường phải giữ biên bản sau khi hệ điều hành kết thúc tiến trình, phương án không đáp ứng điều đó phải bị loại trước khi chấm điểm. Không nên hy sinh an toàn dữ liệu chỉ vì triển khai nhanh.

## 5. Ba phương án tổ chức kiến trúc để so sánh

Xét sản phẩm giả định: **ứng dụng kiểm tra thiết bị hiện trường** cho Android/iOS. Nhân viên xem công việc, nhập biên bản, đính kèm ảnh, lưu được khi mất mạng và đồng bộ về máy chủ.

### 5.1. A — Một module ứng dụng, có phân tách trách nhiệm

~~~text
app/
  ui/            Màn hình, thành phần giao diện
  presentation/  ViewModel, trạng thái UI
  data/          Repository, API, database, mapper cần thiết
  platform/      Camera, quyền truy cập, thông báo
~~~

Ưu điểm: thiết lập và thay đổi ban đầu nhanh, không phải cấu hình nhiều module, phù hợp một nhóm nhỏ và sản phẩm đang khám phá nhu cầu. Dù chỉ có một module, kiến trúc vẫn có thể tốt nếu UI không trực tiếp thao tác SQL/HTTP, logic quan trọng được tách và các phụ thuộc có hướng rõ.

Hạn chế: khi sản phẩm nhiều tính năng, package dễ trở thành vùng dùng chung thiếu kiểm soát; hai nhóm có thể sửa cùng file hoặc tác động lẫn nhau. Một module **không mặc nhiên** xấu hoặc không mở rộng được, nhưng cần giám sát độ lan truyền của thay đổi.

### 5.2. B — Module theo tính năng, lõi chia sẻ tối thiểu

~~~text
app/                      Khởi tạo và điều hướng tổng
features/
  assignments/            Công việc được giao
  inspections/            Biểu mẫu và quy trình kiểm tra
  reports/                Lịch sử và trạng thái báo cáo
core/
  data/                   Phần dữ liệu dùng chung thực sự
  platform/               Adapter OS và thiết bị
  design-system/          Thành phần giao diện được tái sử dụng
~~~

Ưu điểm: mỗi nhóm có thể sở hữu một tính năng, phân chia bài kiểm thử và giới hạn tác động khi thay đổi. Phụ thuộc được kiểm soát giúp việc mở rộng nhóm hoặc thêm nghiệp vụ ít xung đột hơn.

Hạn chế: tăng chi phí build, DI, API module và điều hướng; nếu mọi thành phần đều chuyển vào core thì lõi phình to và các tính năng lại phụ thuộc lẫn nhau. Nếu ranh giới nghiệp vụ thay đổi liên tục, việc tách module có thể gây nhiều lần di chuyển mã.

### 5.3. C — Kiến trúc nhiều tầng với hợp đồng nghiêm ngặt

Ví dụ tổ chức presentation, application/use cases, domain, repository contracts, data/infra và platform adapters. Quy tắc phụ thuộc được kiểm soát chặt; hợp đồng miền giúp tách quy tắc nghiệp vụ khỏi UI và công nghệ cụ thể.

Ưu điểm: phù hợp nghiệp vụ phức tạp cần nhiều triển khai dữ liệu, kiểm thử độc lập hoặc thay đổi đáng kể tại ranh giới tích hợp.

Hạn chế: thêm interface, mapper, dependency injection và thời gian học hệ thống. Tạo lớp use case chỉ gọi một phương thức repository cho mọi thao tác có thể là **nghi thức mã** không cần thiết.

**Phân biệt thuật ngữ:** MVVM/MVI chủ yếu tổ chức trạng thái và tương tác UI, còn Clean Architecture chủ yếu định hướng ranh giới phụ thuộc. Chúng không phải ba lựa chọn loại trừ nhau; có thể dùng MVVM trong A, B hoặc C.

### 5.4. Bảng so sánh

| Khía cạnh | A: Một module phân lớp | B: Module tính năng | C: Nhiều tầng nghiêm ngặt |
|---|---|---|---|
| Chi phí khởi tạo | Thường thấp | Trung bình | Thường cao |
| Phù hợp nhóm nhỏ, MVP còn biến động | Cao | Trung bình | Thấp nếu chưa có lý do rõ |
| Hỗ trợ nhiều nhóm độc lập | Phụ thuộc kỷ luật package | Thường tốt khi ranh giới rõ | Tốt nếu hợp đồng chính xác |
| Cô lập thay đổi tính năng | Có thể giảm khi phụ thuộc chéo tăng | Tốt khi module không phụ thuộc vòng | Tốt nhưng có chi phí lớp trung gian |
| Chi phí build và cấu hình | Thấp | Trung bình đến cao | Trung bình đến cao |
| Nguy cơ đặc trưng | Logic đan xen | Phân mảnh hoặc lõi dùng chung quá lớn | Trừu tượng hóa vượt nhu cầu |
| Hiệu năng runtime | Phải đo | Phải đo | Phải đo |

Nhiều tầng/module không tự khiến ứng dụng nhanh hơn, tiết kiệm pin hơn hay ít crash hơn. Các chỉ số đó phụ thuộc cách triển khai, dữ liệu, thiết bị và điều kiện đo.

## 6. Giữ đường mở rộng mà không xây quá mức

Ngay với phương án A, có thể đặt một vài ranh giới tạo giá trị thực:

- **UI trình bày và phản hồi trạng thái**, không trực tiếp quản lý HTTP, giao dịch cơ sở dữ liệu hoặc lịch chạy nền.
- **Repository có trách nhiệm về truy cập dữ liệu**; trạng thái cục bộ phục vụ UI được phân biệt với xác nhận từ máy chủ.
- **Nghiệp vụ quan trọng có nơi kiểm thử được** như xác thực biểu mẫu, điều kiện gửi, xử lý lỗi và quy tắc chống trùng.
- **SDK và quyền hệ điều hành có ranh giới phù hợp** để màn hình không phải sao chép nhiều lần cách xin quyền, kiểm tra thiết bị và xử lý từ chối.
- **Dữ liệu quan trọng được lưu bền vững**, không chỉ trong ViewModel/Widget State.
- **Không tạo vòng phụ thuộc** giữa các package/module và không xây lớp trừu tượng thiếu tình huống sử dụng.

Sơ đồ tương tác minh họa; lớp điều phối tác vụ chỉ cần khi có quy tắc đáng tách:

~~~mermaid
flowchart TD
    UI["UI Android / iOS"] --> VM["ViewModel / Presenter"]
    VM --> UC["Điều phối tác vụ khi cần"]
    UC --> R["Hợp đồng repository"]
    R --> IMP["Triển khai repository"]
    IMP --> DB["Lưu trữ cục bộ"]
    IMP --> API["API và máy chủ"]
    BG["Tác vụ nền theo OS"] --> IMP
    UC --> PC["Hợp đồng tích hợp nền tảng"]
    PC --> AD["Adapter camera / quyền / vị trí"]
~~~

Đường mũi tên thể hiện **luồng tương tác khi chạy**, không bắt buộc hướng import của mã nguồn. Khi áp dụng đảo chiều phụ thuộc, lớp triển khai có thể phụ thuộc vào hợp đồng do lớp nghiệp vụ định nghĩa. Với tác vụ chỉ đọc danh sách đơn giản, ViewModel có thể gọi repository trực tiếp mà không cần một use case rỗng.

Ví dụ Kotlin rút gọn, các kiểu ReportId, ReportDraft và SaveResult do dự án tự định nghĩa:

~~~kotlin
interface ReportRepository {
    fun observe(id: ReportId): Flow<ReportState>
    suspend fun saveDraft(draft: ReportDraft): SaveResult
    suspend fun requestSync(id: ReportId): EnqueueResult
}

class SaveDraft(
    private val reports: ReportRepository
) {
    suspend operator fun invoke(draft: ReportDraft): SaveResult {
        require(draft.workOrderId.isNotBlank())
        return reports.saveDraft(draft)
    }
}
~~~

Class SaveDraft có ích khi nó đảm nhiệm quy tắc kiểm tra hoặc phối hợp nghiệp vụ thực sự. Nếu chỉ chuyển nguyên lời gọi và không có nhu cầu độc lập, việc gọi repository từ ViewModel sẽ đơn giản hơn. Bất kể cách tổ chức, phương thức lưu phải đáp ứng mức **bền vững của dữ liệu** đã cam kết với người dùng.

## 7. Những đánh đổi đặc thù trên Android và iOS

### 7.1. Vòng đời: UI state và dữ liệu nghiệp vụ là hai vấn đề

Hệ điều hành có thể đưa ứng dụng vào nền, tạo lại giao diện hoặc kết thúc tiến trình. Trạng thái cuộn, tab đang mở và focus là **trạng thái hiển thị**; bản nháp, ảnh, mã giao dịch và hàng đợi đồng bộ là **dữ liệu nghiệp vụ** cần giữ sau khi tiến trình bị kết thúc, nếu sản phẩm đã cam kết.

Android có các cơ chế lưu/tái tạo trạng thái màn hình như ViewModel, SavedStateHandle khi phù hợp; iOS có các cơ chế quản lý trạng thái SwiftUI/UIKit tùy kiến trúc. Các cơ chế này không thay thế cơ sở dữ liệu bền vững cho bản nháp lớn. Callback rời ứng dụng không được bảo đảm sẽ chạy kịp trước khi tiến trình bị hệ điều hành kết thúc, nên phải lưu từ trước theo chính sách phù hợp.

### 7.2. Offline và đồng bộ làm tăng độ phức tạp đúng chỗ

Đối với sản phẩm cần làm việc khi mất mạng, **gọi API trực tiếp từ mọi màn hình** thường khiến logic retry, lỗi kết nối và xung đột bị lặp. Kiến trúc cần quyết định:

1. Dữ liệu nào được xem, sửa và lưu cục bộ.
2. Khi nào hệ thống được thông báo “Đã lưu trên thiết bị”; khi nào mới được thông báo “Đã đồng bộ”.
3. Hàng đợi công việc và ảnh có còn sau khởi động lại hay không.
4. Retry, backoff, đồng bộ xung đột và lỗi xác thực được xử lý ở đâu.
5. Cách tránh ghi trùng nếu máy chủ nhận yêu cầu nhưng phản hồi thất lạc: mã yêu cầu ổn định và idempotency phía máy chủ.

Trên Android, WorkManager hỗ trợ lập lịch một số dạng công việc có điều kiện; trên iOS, BackgroundTasks hỗ trợ các loại công việc nền phù hợp. **Không nền tảng nào bảo đảm tác vụ tùy ý sẽ chạy ngay ở một thời điểm chính xác**. Kiến trúc phải có cách đồng bộ/kiểm tra lại khi người dùng mở ứng dụng, đồng thời UX phản ánh đúng trạng thái.

Đầu tư vào repository, trạng thái đồng bộ và lưu cục bộ có thể tăng chi phí phát triển đầu tiên, nhưng giảm lỗi mất dữ liệu và chi phí sửa lại nhiều luồng về sau.

### 7.3. Quyền truy cập và SDK gốc

Camera, vị trí, thông báo, Bluetooth, bộ chọn tệp có hành vi khác nhau giữa Android và iOS. Với tính năng nhỏ, truy cập SDK trực tiếp tại nơi phù hợp có thể đủ. Khi nhiều luồng dùng cùng khả năng hoặc cần kiểm thử tình huống quyền bị từ chối/thu hồi, adapter riêng giúp tránh trùng code và cô lập khác biệt nền tảng.

Không nên trừu tượng hóa đến mức xóa mất những giới hạn riêng của OS. Hợp đồng nghiệp vụ cần mô tả khả năng ứng dụng đòi hỏi và trạng thái lỗi hữu ích; adapter có thể khác cách triển khai trên Android và iOS.

### 7.4. Native hay đa nền tảng: một trục quyết định khác

Chọn **cách tổ chức module/tầng** và chọn **công nghệ native/đa nền tảng** là hai quyết định liên quan nhưng khác nhau. Một ứng dụng Flutter cũng có thể bị trộn lẫn logic vào widget; một ứng dụng native cũng có thể tổ chức module theo tính năng.

| Tiêu chí | SDK gốc Android và iOS | Flutter/React Native hoặc cách chia sẻ UI/logic |
|---|---|---|
| Phần giao diện có thể dùng chung | Thường phải phát triển riêng | Có thể chia sẻ lớn nếu sản phẩm tương đồng |
| Tích hợp phần cứng/SDK đặc thù | Dùng API gốc trực tiếp | Có thể cần plugin hoặc viết bridge native |
| Điều hướng, quyền và UX theo OS | Tùy chỉnh trực tiếp | Vẫn cần xử lý khác biệt và kiểm thử cả hai OS |
| Tác vụ nền và vòng đời | Chịu quy tắc OS | Vẫn chịu quy tắc OS dù có lớp trừu tượng |
| Kỹ năng duy trì | Cần năng lực từng nền tảng | Cần framework chung và kiến thức native khi tích hợp sâu |
| Rủi ro phụ thuộc | Thư viện/SDK theo từng nền tảng | Thêm framework và hệ sinh thái plugin |

Nếu tích hợp SDK thiết bị là rủi ro lớn, nên **làm prototype cho tích hợp khó nhất** trước khi chốt chiến lược. Đo thời gian làm màn hình mẫu không đủ để kết luận TCO của cả sản phẩm.

### 7.5. Hiệu năng và chi phí build

Nhiều tầng không mặc nhiên làm runtime chậm; chia module cũng không mặc nhiên cải thiện thời gian build. Kết quả tùy cách code, số phụ thuộc, cấu hình cache và công cụ build. Cần đo khởi động lạnh, độ mượt, bộ nhớ khi xử lý ảnh, pin và network trên thiết bị mục tiêu, đồng thời đo thời gian build cục bộ/CI để xác định chi phí đối với đội ngũ.

## 8. Ma trận quyết định có trọng số

### 8.1. Bối cảnh ví dụ

Giả định ứng dụng kiểm tra thiết bị dự kiến có **ba nhóm phát triển**, nhiều tính năng nghiệp vụ độc lập và lưu bản ghi có ảnh khi offline. Chúng ta so sánh A, B, C trong mục 5. Điểm 1 đến 5 chỉ mô tả **độ phù hợp ước lượng theo bối cảnh giả định**, không phải số đo thực nghiệm hay quy luật chung.

| Tiêu chí | Trọng số | A: Một module | B: Theo tính năng | C: Nhiều tầng |
|---|---:|---:|---:|---:|
| Tốc độ tạo bản đầu | 25% | 5 | 3 | 1 |
| Mở rộng tính năng và đội ngũ | 20% | 2 | 4 | 5 |
| Dễ thay đổi, bảo trì lâu dài | 30% | 2 | 4 | 3 |
| Thuận lợi hiện thực offline an toàn | 15% | 3 | 5 | 4 |
| Tích hợp SDK/OS trong phạm vi đã biết | 10% | 4 | 4 | 3 |
| **Điểm tổng** | **100%** | **3,10/5** | **3,90/5** | **3,05/5** |

Công thức và phép tính:

~~~text
Điểm tổng = SUM(trọng số_i × điểm_i) / 100

A = (25×5 + 20×2 + 30×2 + 15×3 + 10×4) / 100 = 3,10
B = (25×3 + 20×4 + 30×4 + 15×5 + 10×4) / 100 = 3,90
C = (25×1 + 20×5 + 30×3 + 15×4 + 10×3) / 100 = 3,05
~~~

**Theo giả định của ví dụ**, B đáng ưu tiên để kiểm chứng tiếp. Điều này không chứng minh B luôn tốt nhất. Nếu chỉ có hai người và thời hạn MVP ngắn, trọng số tốc độ có thể tăng và A có thể thắng; nếu quy tắc nghiệp vụ phức tạp và nhiều triển khai độc lập, một số yếu tố có thể làm C phù hợp hơn.

### 8.2. Dùng ma trận đúng cách

1. **Loại phương án vi phạm điều kiện bắt buộc** trước khi tính tổng.
2. Ghi lý do từng điểm, đâu là quan sát thật và đâu là dự đoán.
3. Thử thay đổi trọng số để xem kết quả có nhạy cảm với một giả định hay không.
4. Dùng prototype và kịch bản thay đổi mẫu để kiểm chứng những điểm không chắc.
5. Không chọn kiến trúc chỉ bằng điểm trung bình nếu tồn tại rủi ro nghiêm trọng về dữ liệu, quyền riêng tư hoặc khả năng phát hành.

## 9. Ước lượng chi phí bảo trì theo thời gian

Chi phí sở hữu có thể ước lượng theo một khoảng thời gian T:

~~~text
TCO(T) ≈ Công sức xây dựng ban đầu
       + Chi phí thay đổi tính năng trong T
       + Chi phí sửa lỗi, kiểm thử, phát hành trong T
       + Chi phí cập nhật SDK, plugin và di chuyển dữ liệu trong T
       + Chi phí công cụ, hạ tầng và chuyển đổi kiến trúc nếu có
~~~

Các thành phần cần có đơn vị và giả định nhất quán. Chi phí bảo trì không nhất thiết tăng tuyến tính; số đội, mức phụ thuộc và tần suất sự cố có thể khiến số ngày công thay đổi đột ngột.

### 9.1. Ví dụ hòa vốn theo ngày công

**Giả định hoàn toàn minh họa**, chưa bao gồm vận hành máy chủ, sự cố bất thường, phần cứng, biến động nhân sự và chiết khấu:

- **A:** triển khai lần đầu 40 ngày công; mỗi quý 14 ngày công thay đổi và bảo trì.
- **B:** triển khai lần đầu 70 ngày công; mỗi quý 8 ngày công thay đổi và bảo trì.

Với q là số quý duy trì sau bản đầu:

~~~text
C_A(q) = 40 + 14q
C_B(q) = 70 +  8q

Điểm hòa vốn:
40 + 14q = 70 + 8q
6q = 30
q = 5 quý (15 tháng)
~~~

| Thời gian | Tổng ngày công A | Tổng ngày công B | Phương án ít ngày công hơn |
|---|---:|---:|---|
| Sau 2 quý (6 tháng) | 68 | 86 | A, ít hơn 18 |
| Sau 5 quý (15 tháng) | 110 | 110 | Bằng nhau |
| Sau 8 quý (24 tháng) | 152 | 134 | B, ít hơn 18 |

Trong ví dụ này, B trả thêm 30 ngày công ban đầu nhưng tiết kiệm 6 ngày công mỗi quý, nên bắt đầu có lợi sau 15 tháng. Nếu sản phẩm chỉ tồn tại vài tháng, A có thể phù hợp hơn; nếu cần bảo trì dài hạn và thay đổi thường xuyên, B đáng xem xét. Nếu số ngày công/ quý khác giả định, kết quả sẽ thay đổi. **Không dùng số minh họa làm dự báo chi phí của dự án thật.**

### 9.2. Nhìn vào nguồn chi phí, không chỉ tổng số

Hai phương án có thể có tổng ngày công giống nhau nhưng tính chất rủi ro khác:

- **Chi phí mỗi thay đổi:** có phải thêm nhiều lớp và cập nhật mapper cho một trường dữ liệu?
- **Chi phí do lỗi:** có mất dữ liệu ngoại tuyến, tạo yêu cầu trùng, rò quyền hoặc chỉ lỗi hiển thị nhỏ?
- **Chi phí phối hợp:** hai đội có thường chờ sửa cùng lõi chung hoặc giải quyết xung đột không?
- **Chi phí cập nhật OS/SDK:** một thay đổi nền tảng tác động bao nhiêu tính năng?
- **Chi phí tiếp nhận người mới:** mất bao lâu để hiểu dữ liệu đi qua những thành phần nào?

Một kiến trúc có TCO tính toán thấp nhưng không đáp ứng yêu cầu bảo toàn dữ liệu và bảo mật vẫn không được chấp nhận.

## 10. Tiến hóa kiến trúc bằng tín hiệu thực tế

### Giai đoạn 1 — Bắt đầu đủ gọn và giữ ranh giới

Nhóm nhỏ có thể dùng A: UI, trạng thái và repository rõ ràng; logic sync tập trung, adapter OS nơi cần thiết; kiểm thử các điều kiện quan trọng như lưu nháp và chống trùng. Tránh phụ thuộc vòng, biến toàn cục tùy tiện và dùng một màn hình làm nơi chứa mọi quy tắc.

### Giai đoạn 2 — Quan sát khi chi phí thay đổi tăng

Những tín hiệu nên theo dõi:

- Một thay đổi nhỏ thường xuyên chạm nhiều vùng mã không liên quan.
- Hai nhóm cùng sửa một phần lớn thời gian, review và tích hợp bị nghẽn.
- Logic quyền, retry hoặc truy cập dữ liệu bị sao chép ở nhiều màn hình.
- Đồ thị phụ thuộc có vòng, các tính năng phải import một khối lõi ngày càng lớn.
- Thời gian build, kiểm thử hồi quy hoặc phát hành tăng có bằng chứng đo.
- Một tính năng đã có người sở hữu, dữ liệu và hợp đồng đủ rõ để tách mà ít tác động nơi khác.

Không tự động tách module chỉ vì vượt một con số dòng mã tùy ý. Hãy quan sát **tác động thực tế của thay đổi**.

### Giai đoạn 3 — Tách một lát cắt và kiểm chứng

Ví dụ tách riêng tính năng inspections trước vì nhóm sở hữu và ranh giới nghiệp vụ rõ. Định nghĩa API công khai, dữ liệu, người chịu trách nhiệm migration và phép thử. Tách một phần, chạy kiểm thử, đo thời gian build và khả năng thay đổi, rồi quyết định có nhân rộng không. Nếu lớp trung gian không còn giá trị, có thể hợp nhất lại để đơn giản hơn.

### Giai đoạn 4 — Ghi quyết định bằng ADR

**Architecture Decision Record (ADR)** giúp nhóm nhớ bối cảnh, phương án bị loại và dấu hiệu xem xét lại. Mẫu ngắn:

~~~markdown
# ADR: Kiến trúc ứng dụng kiểm tra hiện trường

## Bối cảnh
Nhiều nhóm phát triển và có luồng lưu báo cáo offline trên Android/iOS.

## Điều kiện bắt buộc
- Không mất bản nháp đã xác nhận lưu sau process death.
- Không tạo biên bản trùng khi gửi lại.
- Không vượt quyền truy cập dữ liệu.

## Phương án
A: Một module có phân lớp.
B: Module theo tính năng.
C: Nhiều tầng trừu tượng nghiêm ngặt.

## Quyết định dự kiến
Thử B với tính năng inspections trước.

## Lý do và đánh đổi
Ưu tiên làm việc song song, cô lập thay đổi; chấp nhận chi phí cấu hình
module, API công khai và kiểm thử tích hợp cao hơn.

## Kiểm chứng và điều kiện xem lại
Đo build/CI, số vùng mã bị tác động, khả năng sửa yêu cầu mẫu,
độ ổn định offline trên Android/iOS và mức phình to của lõi dùng chung.
~~~

Đây là **ADR ví dụ**, chưa phải quyết định thật. Khi sử dụng trong dự án, cần ghi người tham gia, ngày quyết định, trạng thái đề xuất/được chấp nhận/bị thay thế, căn cứ đo và trách nhiệm kiểm tra lại.

## 11. Xác minh kiến trúc qua thử nghiệm và đo lường

Thay vì đánh giá sơ đồ theo sở thích, chọn những **thay đổi giả lập giống công việc tương lai**:

| Phép thử | Cần xem điều gì? | Ý nghĩa với kiến trúc |
|---|---|---|
| Thêm trường bắt buộc vào biên bản | Bao nhiêu nơi phải sửa, có lỗi mapping không? | Ranh giới dữ liệu và quy tắc có rõ? |
| Đổi API lấy danh sách công việc | UI có phải xử lý thay đổi DTO khắp nơi? | Repository/mapper có bảo vệ UI đúng mức? |
| Thay chính sách retry khi mất mạng | Có phải sửa mọi màn hình gửi dữ liệu? | Logic đồng bộ có tập trung và test được? |
| Thay SDK camera hoặc quyền | Có ảnh hưởng logic nghiệp vụ không? | Adapter nền tảng có đúng ranh giới? |
| Thêm nhóm phát triển thứ hai | Có xung đột nhiều PR hoặc chờ lõi chung? | Phân chia sở hữu có hỗ trợ làm song song? |
| OS kết thúc tiến trình sau khi lưu | Có mở lại đúng dữ liệu, không báo gửi thành công sai? | Dữ liệu bền vững có được thiết kế đúng? |
| Tăng ảnh/bản ghi cục bộ | Thời gian tải, RAM, ổ đĩa có vượt ngưỡng sản phẩm? | Chiến lược cache, phân trang và dữ liệu có phù hợp? |

### 11.1. Các chỉ số hữu ích

- Thời gian triển khai một **thay đổi mẫu có độ khó tương đương**; tránh so sánh hai tính năng hoàn toàn khác nhau.
- Số module hoặc package bị ảnh hưởng, mức phụ thuộc chéo, xung đột khi tích hợp.
- Thời gian build cục bộ, CI, kiểm thử, review và phát hành.
- Số lỗi hồi quy nghiêm trọng, tỷ lệ crash/ANR/hang theo thiết bị/OS, sự cố đồng bộ và mất bản nháp.
- p50/p95 khởi động, thời gian phản hồi tác vụ, RAM, pin và network trong điều kiện kiểm thử được kiểm soát.
- Thời gian cần thiết để cập nhật SDK, plugin, migration schema hoặc nâng phiên bản OS hỗ trợ.

Không suy ra kiến trúc tốt chỉ vì có **ít tệp bị sửa**: một lớp quá lớn cũng có thể tập trung mọi thay đổi vào một tệp. Không suy ra bảo trì kém chỉ vì phải sửa nhiều test: test cần thay đổi đôi khi là tín hiệu hệ thống đang bảo vệ hành vi đúng.

### 11.2. Ghép cấp kiểm thử với trách nhiệm

| Ranh giới | Kiểm thử thích hợp | Điều cần chứng minh |
|---|---|---|
| Quy tắc nghiệp vụ | Unit test | Xác thực dữ liệu, điều kiện chuyển trạng thái, quy tắc không trùng. |
| Repository/database | Integration test | Lưu/đọc, migration, xử lý lỗi, phục hồi dữ liệu. |
| API và đồng bộ | Contract/integration test | Timeout, retry/idempotency, xung đột, phân quyền. |
| UI | UI/end-to-end test | Thông báo trạng thái đúng, luồng rõ, xử lý lỗi khả dụng. |
| Vòng đời và quyền | Thiết bị Android/iOS thật | Foreground/background, process death, camera, permission, tác vụ nền. |
| Hiệu năng và khả năng giao hàng | Benchmark và telemetry/CI | Chất lượng app và tốc độ phát triển không suy giảm ngoài mức chấp nhận. |

Với giải pháp đa nền tảng, kiểm thử logic chung vẫn không thay thế các bài kiểm tra vòng đời và SDK riêng trên Android/iOS.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| “Chuyên nghiệp là phải có Clean Architecture đầy đủ” | Boilerplate và chi phí học có thể cao hơn giá trị | Bắt đầu từ nghiệp vụ, rủi ro và nhu cầu tách thật. |
| “Ít file nhất là dễ bảo trì nhất” | Một lớp nhiều trách nhiệm làm tăng tác động thay đổi | Đánh giá đường dữ liệu, khả năng đọc và kiểm thử. |
| “Chia module thì backend chịu tải tốt hơn” | Nhầm mở rộng mã nguồn client với server | Đo riêng khả năng chịu tải API và hiệu quả sử dụng dữ liệu client. |
| “Đa nền tảng không cần kỹ năng native” | Plugin/bridge vẫn chịu giới hạn OS | Kiểm chứng sớm các SDK và vòng đời khó nhất. |
| “Trừu tượng hóa mọi thứ để phòng tương lai” | Tăng lớp trung gian không có giá trị | Chỉ tạo ranh giới nơi có thay đổi hoặc yêu cầu kiểm thử thật. |
| “Giữ dữ liệu trong ViewModel là đủ” | Process death có thể làm mất dữ liệu | Lưu bền vững theo cam kết, tái tạo UI từ dữ liệu đã lưu. |
| “Có điểm ma trận cao thì chắc chắn thắng” | Trọng số cảm tính che khuất rủi ro nghiêm trọng | Loại phương án không đạt điều kiện bắt buộc; thử độ nhạy và prototype. |
| “Đã chọn kiến trúc thì không bao giờ sửa” | Sản phẩm và đội phát triển biến đổi, chi phí tăng | Theo dõi tín hiệu, ghi ADR và tái cấu trúc có kiểm chứng. |

## 13. Bài thực hành: chọn kiến trúc cho ứng dụng bảo trì

### Đề bài

Một nhóm **hai kỹ sư** xây ứng dụng đặt lịch bảo trì thiết bị cho Android/iOS. MVP cần đăng nhập, xem thiết bị, đặt lịch và theo dõi yêu cầu. Một số địa điểm có mạng kém, nên nhân viên phải lưu bản nháp đặt lịch và gửi lại an toàn. Trong 12 tháng tới **có khả năng** thêm chụp ảnh, báo cáo tại hiện trường; kế hoạch mở rộng nhân sự chưa được xác nhận. Ứng dụng cần camera và thông báo nhưng chưa có bằng chứng phải dùng SDK phần cứng chuyên dụng.

Đây là **bối cảnh giả định để học tập**, không phải dữ liệu của dự án thực. Hãy thực hiện:

1. Nêu ít nhất **ba điều kiện bắt buộc**, gồm một tiêu chí bảo toàn dữ liệu sau khi tiến trình bị kết thúc, một tiêu chí chống trùng và một tiêu chí bảo mật.
2. Chọn bốn chiều mở rộng (tính năng, đội ngũ, dữ liệu offline, lượng tải backend) và chỉ ra thành phần nào chịu trách nhiệm.
3. So sánh A, B, C với **năm tiêu chí có trọng số** và giải thích từng điểm; xác định yếu tố nào đang là giả định.
4. Lập ước lượng chi phí ban đầu và theo quý, tính **TCO sau 6 tháng, 24 tháng** và điểm hòa vốn giữa hai phương án.
5. Đề xuất cấu trúc khởi đầu cho hai kỹ sư, cùng **hai tín hiệu có thể đo** để quyết định tách module hoặc bổ sung abstraction.
6. Viết một ADR ngắn có bối cảnh, phương án, quyết định, chi phí/rủi ro, cách kiểm chứng và thời điểm xem xét lại.
7. Đề xuất ba bài kiểm thử: bản nháp sống qua process death, retry không tạo lịch trùng, và thay đổi API không gây sửa lan khắp UI.

### Gợi ý tự đối chiếu

Bài làm tốt không nhất thiết chọn cùng phương án với ví dụ. Người học cần chứng minh quyết định phù hợp **nguồn lực hai kỹ sư và phạm vi MVP**; không coi khả năng mở rộng đội chưa được xác nhận là sự thật. Trạng thái “lưu cục bộ” phải khác “đặt lịch được máy chủ xác nhận”; retry an toàn và dữ liệu riêng tư là điều kiện bắt buộc. Trọng số, giả định chi phí và phạm vi kiểm chứng phải đủ rõ để nhóm khác phản biện và thay đổi quyết định khi có bằng chứng mới.

## 14. Ghi nhớ

Đánh giá kiến trúc Android/iOS là cân đối **độ đơn giản ở thời điểm hiện tại**, **khả năng mở rộng theo nhiều chiều** và **chi phí bảo trì trong tương lai**. Cấu trúc tốt giữ ranh giới trách nhiệm đủ rõ để bảo vệ dữ liệu, quyền truy cập, đồng bộ và vòng đời; chỉ tăng module và tầng trừu tượng khi lợi ích được chứng minh. Điều kiện bắt buộc, ma trận trọng số, ước lượng chi phí, phép thử trên thiết bị và ADR giúp biến sở thích kiến trúc thành một quyết định có thể kiểm chứng và xem xét lại.
