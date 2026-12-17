# So sánh khả năng chia sẻ mã với mức độ khác biệt trải nghiệm

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chia sẻ mã nguồn**, **chia sẻ giao diện** và **đồng nhất trải nghiệm người dùng (UX)** khi phát triển ứng dụng di động cho Android và iOS.
2. So sánh Native, Kotlin Multiplatform, Flutter, React Native và các hướng tiếp cận khác theo **hai trục độc lập**: phần mã tái sử dụng và mức độ cần thích ứng theo nền tảng.
3. Xác định phần nào nên dùng chung, phần nào nên viết riêng đối với giao diện, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền.
4. Đánh giá lựa chọn bằng yêu cầu sản phẩm, năng lực nhóm, thử nghiệm thực tế và chi phí bảo trì thay vì chỉ nhìn vào tỷ lệ mã chung.

**Bối cảnh:** Trong phát triển ứng dụng di động, Android và iOS cung cấp SDK, quy tắc tương tác, vòng đời ứng dụng và giới hạn hệ thống khác nhau. Một nhóm có thể dùng chung nhiều mã để giảm trùng lặp nhưng vẫn phải tôn trọng những hành vi mà người dùng từng hệ điều hành mong đợi.

## 1. Hai trục cần so sánh

**Trục A — Khả năng chia sẻ mã:** Phần triển khai có thể tái sử dụng giữa các bản Android và iOS. Cần phân biệt các lớp:

| Lớp | Ví dụ | Khả năng chia sẻ thường gặp |
| --- | --- | --- |
| Miền nghiệp vụ | Tính giá, kiểm tra biểu mẫu, quy tắc đồng bộ | Cao nếu quy tắc hai hệ điều hành giống nhau |
| Dữ liệu và dịch vụ | Mô hình dữ liệu, gọi API, phân tích JSON, cơ chế lưu nháp | Có thể chia sẻ, nhưng còn tùy thư viện và cơ chế lưu trữ |
| Trạng thái và luồng màn hình | Quản lý trạng thái, luồng đăng nhập, điều hướng | Chia sẻ được một phần hoặc toàn bộ tùy kiến trúc |
| Giao diện | Màn hình danh sách, biểu mẫu, nút, hoạt ảnh | Phụ thuộc trực tiếp vào công nghệ UI |
| Tích hợp hệ điều hành | Camera, thông báo, quyền truy cập, background task | Thường cần adapter, plugin hoặc mã riêng theo nền tảng |
| Phát hành | Ký ứng dụng, cấu hình quyền, kiểm thử, quy trình store | Vẫn có công việc riêng cho Android và iOS |

**Trục B — Mức độ khác biệt trải nghiệm:** Mức độ cần điều chỉnh cách ứng dụng **hiển thị và hành xử** để phù hợp với nền tảng. Khác biệt có thể nằm ở:

- **Điều hướng:** nút/động tác quay lại của Android, cử chỉ điều hướng và quy ước màn hình trên iOS, thanh tab, menu ngữ cảnh.
- **Thành phần giao diện:** hộp chọn ngày, cách hiển thị biểu mẫu, bàn phím, phản hồi rung, vùng an toàn, chuyển cảnh.
- **Khả năng tiếp cận:** TalkBack trên Android, VoiceOver trên iOS, cỡ chữ động, vùng chạm và thứ tự đọc.
- **Tương tác với hệ thống:** lời nhắc xin quyền, bộ chọn ảnh, chia sẻ dữ liệu, thông báo, liên kết mở ứng dụng.
- **Vòng đời và tác vụ nền:** thời điểm có thể xử lý dữ liệu khi ứng dụng ở nền, quy tắc tiết kiệm pin, trạng thái bị hệ điều hành dừng.

Cần tách ba khái niệm dễ nhầm:

- **Chung mã nguồn** nghĩa là cùng một phần triển khai được sử dụng ở cả Android và iOS.
- **Giống hình thức** nghĩa là màn hình có bố cục, màu sắc và thành phần tương tự nhau.
- **Phù hợp nền tảng** nghĩa là người dùng thao tác thuận tự nhiên trên hệ điều hành của họ. Hai ứng dụng có thể trông khác nhau nhưng thực hiện cùng nghiệp vụ với chất lượng UX tương đương.

**Không có quy luật rằng chia sẻ mã càng cao thì UX càng kém.** Một ứng dụng dùng chung phần nghiệp vụ và UI vẫn có thể chọn thành phần, điều hướng, cử chỉ và tích hợp riêng theo nền tảng. Điều đánh đổi thực tế là **công sức duy trì các nhánh thích ứng** trong một kiến trúc dùng chung.

## 2. Bản đồ các hướng tiếp cận

Bảng sau là **đánh giá định tính**, dựa trên kiểu kiến trúc phổ biến, không phải tỷ lệ phần trăm hay số liệu hiệu năng được bảo đảm.

| Hướng tiếp cận | Mã nghiệp vụ | Mã giao diện | Khả năng tạo UX đặc thù Android/iOS | Chi phí cần lưu ý |
| --- | --- | --- | --- | --- |
| **Native riêng**: Kotlin/Jetpack Compose trên Android, Swift/SwiftUI trên iOS | Thường riêng ở hai ứng dụng (có thể chia sẻ đặc tả, API, dữ liệu) | Riêng | Rất trực tiếp nhờ dùng SDK và UI gốc | Duy trì hai phần triển khai, đồng bộ chức năng giữa hai nhóm |
| **Kotlin Multiplatform (KMP) + UI native** | Chia sẻ được logic, mô hình, một phần dữ liệu | Jetpack Compose/Android UI và SwiftUI/UIKit riêng | Cao; mỗi hệ dùng thành phần và quy tắc riêng | Tích hợp Kotlin–Swift, quản lý thư viện đa nền tảng, hai phần UI |
| **KMP + Compose Multiplatform** | Chia sẻ được | Có thể chia sẻ toàn bộ hoặc một phần UI | Linh hoạt; cần kiểm tra và tùy biến hành vi theo OS | Tương tác UI native, API chưa có lớp chung, vấn đề thích ứng |
| **Flutter (Dart)** | Chia sẻ phần lớn nếu cùng quy tắc | Thường chia sẻ cây widget và bố cục | Có thể thiết kế theo nhận diện chung hoặc chọn cách hiển thị/điều hướng theo nền tảng | Plugin, kênh gọi mã native, kiểm thử cảm giác thao tác |
| **React Native (JavaScript/TypeScript)** | Chia sẻ phần lớn | Thường chia sẻ cấu trúc component; có nhánh Android/iOS | Dùng thành phần kết nối với hệ thống native và có thể tùy biến theo nền tảng | Native module, tương thích thư viện, kiểm soát hành vi/điều hướng |
| **.NET MAUI (C#/XAML)** | Chia sẻ phần lớn | Có thể chia sẻ bố cục qua hệ thống UI trừu tượng hóa | Hỗ trợ tùy biến ở lớp native/platform handler | Năng lực .NET, độ phủ thư viện, bảo trì phần riêng |
| **PWA/Web trên di động** | Thường dùng chung web app giữa các trình duyệt | UI web dùng chung | Có thể tối ưu cho thiết bị, nhưng hành vi phụ thuộc trình duyệt và OS | Khả năng API thiết bị, nền, cài đặt và phát hành khác ứng dụng native |

**Lưu ý về KMP:** KMP là cơ chế chia sẻ mã Kotlin; không nên mặc định mọi dự án KMP đều dùng chung giao diện. Compose Multiplatform là **lựa chọn bổ sung** khi muốn chia sẻ UI. Nhóm có thể bắt đầu bằng logic chung và giữ hoàn toàn UI native.

**Lưu ý về React Native:** Dùng chung file màn hình không đồng nghĩa mọi thành phần hiển thị hoặc hành xử giống hệt nhau. Có thể viết mã riêng bằng các file mang hậu tố Android/iOS hoặc điều kiện theo nền tảng.

**Lưu ý về Flutter:** Flutter chủ động dựng phần lớn giao diện bằng hệ widget riêng, cho phép kiểm soát giao diện thống nhất. Có thể dùng mẫu Material/Cupertino và tùy biến theo OS; tác vụ tích hợp SDK gốc vẫn có thể yêu cầu mã Android/iOS.

## 3. Vì sao “tỷ lệ mã chung” không nói hết hiệu quả?

Giả sử hai đội phát triển cùng một chức năng lưu ghi chú ngoại tuyến:

- Đội A dùng chung 80% số dòng mã, nhưng 20% còn lại là tích hợp camera, quyền, điều hướng và chạy nền. Phần này khó kiểm thử và thường xuyên phải sửa theo cập nhật OS.
- Đội B dùng chung 45% số dòng mã ở lớp nghiệp vụ, có hai giao diện native riêng và các adapter hệ thống được kiểm soát tốt. Người dùng có trải nghiệm tự nhiên trên mỗi hệ, còn quy tắc nghiệp vụ quan trọng vẫn chỉ có một nguồn.

Các tỷ lệ **80% và 45% chỉ là giả định minh họa**, không phải số liệu benchmark. Không thể kết luận đội A rẻ hơn đội B chỉ vì tỷ lệ mã chung cao hơn.

Có thể đo tỷ lệ chia sẻ mã bằng:

~~~text
Tỷ lệ mã chung =
  Số dòng mã nguồn dùng chung
  / (Số dòng dùng chung + số dòng riêng Android + số dòng riêng iOS)
~~~

Nhưng trước khi so sánh phải thống nhất cách đếm: chỉ mã do đội viết, loại trừ mã sinh tự động, tệp cấu hình và thư viện bên thứ ba; phân biệt mã đang chạy thực tế với mã chết. Ngay cả khi đếm nhất quán, chỉ số này **không đo được** độ phức tạp, chất lượng UX, thời gian tích hợp hay chi phí nâng cấp.

Các thước đo bổ sung có ích hơn trong quyết định công nghệ:

1. **Thời gian hoàn thành một chức năng ở cả hai nền tảng**, tính cả kiểm thử và sửa khác biệt.
2. **Số nhánh, plugin và adapter riêng theo OS** phải duy trì; xác suất bị ảnh hưởng khi nâng cấp SDK.
3. **Tính nhất quán nghiệp vụ:** cùng đầu vào có cho cùng kết quả trên Android và iOS không?
4. **Chất lượng UX theo nền tảng:** thao tác quay lại, biểu mẫu, hiệu năng cảm nhận, khả năng tiếp cận, thông báo.
5. **Khả năng phục hồi:** dữ liệu nháp có tồn tại khi mất mạng, ứng dụng bị dừng hoặc đồng bộ thất bại không?
6. **Khả năng bảo trì:** năng lực đội ngũ, chất lượng thư viện, tốc độ sửa lỗi và phát hành.

Một chỉ số tổng hợp hữu ích để lập kế hoạch là:

~~~text
Công sức thực tế =
  công sức phần chung
  + công sức riêng Android
  + công sức riêng iOS
  + công sức tích hợp và thích ứng UX
  + công sức kiểm thử hai nền tảng
  + công sức nâng cấp và vận hành
~~~

Đây là **khung ước lượng**, không phải công thức dự báo tự động. Từng hạng mục phải được đo từ prototype và dữ liệu của chính đội phát triển.

## 4. Chia sẻ lõi, thích ứng ở rìa hệ thống

Đối với ứng dụng di động có nghiệp vụ tương đối giống nhau, một kiến trúc thực dụng là **dùng chung quy tắc, tách giao tiếp với hệ điều hành qua interface/adapter**.

~~~mermaid
flowchart TB
    A["Android UI<br/>Jetpack Compose hoặc UI chia sẻ"] --> UC["Use case / Domain<br/>Quy tắc nghiệp vụ dùng chung"]
    I["iOS UI<br/>SwiftUI hoặc UI chia sẻ"] --> UC
    UC --> R["Repository / Đồng bộ<br/>Có thể dùng chung"]
    R --> P["Cổng dịch vụ nền tảng<br/>Interface / Plugin / Bridge"]
    P --> AD["Android adapter<br/>Quyền, camera, WorkManager"]
    P --> IO["iOS adapter<br/>Quyền, camera, BackgroundTasks"]
~~~

Sơ đồ mô tả **ranh giới trách nhiệm**, không yêu cầu mọi dự án phải dùng Kotlin. Có thể áp dụng cùng nguyên tắc với Dart/Flutter, TypeScript/React Native hoặc C#/.NET MAUI.

Ví dụ khi chọn KMP để dùng chung quy tắc lưu nháp, đoạn Kotlin bên dưới đặt trong mã chung, không truy cập trực tiếp UI hay API chạy nền:

~~~kotlin
data class Draft(val title: String, val body: String)

interface DraftRepository {
    suspend fun save(draft: Draft): String
}

sealed interface SaveResult {
    data object MissingTitle : SaveResult
    data class Saved(val id: String) : SaveResult
}

class SaveDraft(private val repository: DraftRepository) {
    suspend fun execute(title: String, body: String): SaveResult {
        if (title.isBlank()) return SaveResult.MissingTitle

        val id = repository.save(
            Draft(title = title.trim(), body = body)
        )
        return SaveResult.Saved(id)
    }
}
~~~

**Điểm được chia sẻ:** Cả Android và iOS đều áp dụng cùng quy tắc “tiêu đề không được rỗng”, cùng hợp đồng lưu dữ liệu và cùng trạng thái thành công/thất bại.

**Điểm có thể khác:** Android hiển thị trạng thái bằng Jetpack Compose và xử lý quay lại theo hệ thống Android; iOS dùng SwiftUI, điều hướng và hành vi bàn phím phù hợp iOS. Để triển khai thực tế cần thêm repository, xử lý lỗi, tương tác bất đồng bộ với UI và mã gọi KMP từ Swift. Ví dụ ở trên chỉ minh họa **ranh giới chia sẻ nghiệp vụ**.

Tương tự, không nên nhét các lời gọi camera hoặc bộ lập lịch công việc nền vào hàm lưu nháp. Hãy định nghĩa hợp đồng cần thiết, triển khai từng nền tảng theo các quyền và chính sách hệ điều hành hiện có.

## 5. Ví dụ xuyên suốt: ứng dụng ghi nhận công việc ngoại tuyến

**Yêu cầu:** Nhân viên hiện trường dùng Android hoặc iPhone để tạo biên bản, chụp ảnh, lưu khi không có mạng và gửi lên máy chủ khi có điều kiện. Ứng dụng phải thông báo tiến trình, xin quyền đúng lúc, không mất dữ liệu và không khiến người dùng bị lạc khi quay lại màn hình trước.

Bảng phân tích giúp phân biệt *logic dùng chung* và *trải nghiệm cần thích ứng*:

| Chức năng | Phần có thể dùng chung | Phần phải đánh giá riêng theo Android/iOS |
| --- | --- | --- |
| Biểu mẫu biên bản | Mô hình, quy tắc bắt buộc, kiểm tra dữ liệu, trạng thái gửi | Kiểu bàn phím, tự động điền, thông báo lỗi, vùng an toàn và cử chỉ quay lại |
| Chụp/chọn ảnh | Quy tắc giới hạn dung lượng, ánh xạ metadata, hàng đợi tải lên | Camera, bộ chọn ảnh, lời nhắc cấp quyền, đường dẫn/URI và vòng đời kết quả |
| Lưu ngoại tuyến | Định dạng bản ghi, quy tắc xung đột, trạng thái chưa đồng bộ | Cơ chế lưu trữ và bảo vệ dữ liệu, giới hạn dung lượng, đồng bộ theo vòng đời |
| Đồng bộ khi có mạng | API, retry/backoff ở cấp nghiệp vụ, đánh dấu idempotency | Tín hiệu kết nối, cơ chế gọi tác vụ ở nền, giới hạn pin và điều kiện OS |
| Thông báo hoàn tất | Nội dung sự kiện và điều kiện gửi thông báo | Kênh/thể loại thông báo, quyền, cách mở màn hình sau khi nhấn |
| Truy cập hỗ trợ | Nhãn nội dung, thứ tự thao tác, xử lý lỗi rõ ràng | Thử TalkBack/VoiceOver, Dynamic Type/scale chữ và thành phần điều hướng |

### 5.1. Cùng một yêu cầu nhưng tác vụ nền không giống nhau

Người quản lý yêu cầu “tự đồng bộ đúng mỗi 5 phút, kể cả khi người dùng không mở ứng dụng”. Đây là yêu cầu **cần xem lại trước khi chọn framework**:

- Trên Android, WorkManager hỗ trợ xếp lịch công việc bền vững và công việc định kỳ theo điều kiện; **thời điểm chạy thực tế còn phụ thuộc ràng buộc và tối ưu của hệ thống**. Không thể suy ra một cam kết chạy đúng từng phút.
- Trên iOS, BackgroundTasks/BGTaskScheduler cung cấp cơ chế đăng ký và xếp lịch công việc nền, nhưng **hệ thống quyết định thời điểm cơ hội chạy**. Ứng dụng thông thường không thể xem lịch nền như bộ hẹn giờ chính xác khi đã bị đưa vào nền.
- Flutter, React Native hay KMP không xóa bỏ các giới hạn này. Plugin hoặc adapter vẫn phải tuân thủ cơ chế Android/iOS.

Do đó, đặc tả khả thi hơn là: **lưu dữ liệu bền vững ngay khi người dùng bấm Lưu; đồng bộ khi đang mở ứng dụng hoặc khi hệ điều hành cho phép; thử lại có giới hạn; hiển thị rõ bản ghi đang chờ và thời điểm đồng bộ gần nhất**. Nếu nghiệp vụ thật sự đòi hỏi thời gian thực, cần đổi thiết kế sản phẩm và kiểm tra các khả năng được hệ điều hành cho phép cho đúng loại tác vụ.

### 5.2. Hai chiến lược triển khai cùng tình huống

**Phương án A — KMP dùng chung logic + UI native:**

- Chia sẻ mô hình biên bản, kiểm tra hợp lệ, hàng đợi đồng bộ và quy tắc giải quyết xung đột khi thư viện đáp ứng.
- Android triển khai UI bằng Jetpack Compose và tích hợp API Android; iOS triển khai UI bằng SwiftUI và API iOS.
- Phù hợp khi thao tác và khả năng tiếp cận theo hệ điều hành là yêu cầu quan trọng, đội có năng lực cả Kotlin lẫn Swift.
- Đổi lại, màn hình và một số luồng UI phải bảo trì riêng; tích hợp Kotlin–Swift cần được kiểm thử.

**Phương án B — Flutter dùng chung UI và nghiệp vụ:**

- Dùng chung cấu trúc biểu mẫu, xử lý trạng thái và nhiều thành phần màn hình trên Android/iOS.
- Chọn tương tác, kiểu thành phần và điều hướng theo OS ở những nơi người dùng kỳ vọng khác biệt; truy cập camera/đồng bộ nền qua plugin hoặc mã platform-specific.
- Phù hợp khi sản phẩm có bộ nhận diện trực quan thống nhất, nhiều màn hình tương đồng và đội muốn tập trung vào một hệ UI.
- Đổi lại, các tích hợp sâu và trải nghiệm đặc thù vẫn phải thực hiện, kiểm chứng và bảo trì trên **cả hai thiết bị**.

Không phương án nào tự động thắng. Nếu định hướng sản phẩm là UI tùy biến thống nhất và nhóm đã thành thạo Dart, phương án B có thể hợp lý hơn. Nếu chuẩn tương tác native là điều kiện bắt buộc và đội có cả Android/iOS, phương án A thường đáng thử trước.

### 5.3. Thí nghiệm nhỏ trước khi quyết định

Thay vì viết toàn bộ ứng dụng, hãy dựng một **prototype dọc** gồm: một biểu mẫu có bàn phím và lỗi xác thực; một thao tác chọn/chụp ảnh; một bản ghi offline rồi đồng bộ; một điều hướng quay lại. Dùng cùng dữ liệu và cùng tiêu chí trên Android và iOS.

Quan sát:

1. Thời gian làm xong và số đoạn mã riêng cho từng OS.
2. Mức độ tự nhiên của điều hướng, biểu mẫu, quyền và hỗ trợ trình đọc màn hình.
3. Hành vi khi từ chối quyền, mất mạng, chuyển ứng dụng xuống nền rồi mở lại.
4. Số lỗi phát hiện trên thiết bị thật và thời gian sửa.
5. Mức độ phụ thuộc plugin, phiên bản SDK và rủi ro khi phải gọi API native mới.

Kết quả thử nghiệm này có giá trị hơn một lời quảng cáo “viết một lần chạy mọi nơi”.

## 6. Cách đánh giá theo yêu cầu sản phẩm

Hãy phân loại yêu cầu của sản phẩm **trước** khi chấm điểm công nghệ:

| Câu hỏi | Nếu câu trả lời là “cao/có” | Hàm ý lựa chọn |
| --- | --- | --- |
| Cần cử chỉ và thành phần UI rất đặc thù từng OS? | Quy ước Android/iOS là một phần của tiêu chí nghiệm thu | Ưu tiên đánh giá native hoặc KMP + native UI; công nghệ dùng chung UI cần prototype khả năng thích ứng |
| Có nhiều quy tắc nghiệp vụ giống nhau? | Quy tắc đổi thường xuyên và phải nhất quán | Đầu tư vào lớp nghiệp vụ chung; cân nhắc KMP hoặc framework chia sẻ toàn bộ ứng dụng |
| Giao diện phải giống nhau về thương hiệu? | Cùng hệ thiết kế và bố cục chính | Flutter, React Native, Compose Multiplatform hoặc MAUI có lợi thế tái sử dụng UI |
| Tích hợp sâu phần cứng/API OS? | Camera nâng cao, Bluetooth, cảm biến, tác vụ nền đặc thù | Kiểm tra SDK/plugin/bridge và làm một tính năng khó nhất trước |
| Có đội web TypeScript hay đội .NET mạnh? | Đã có kỹ năng và quy trình tương ứng | React Native hoặc .NET MAUI có thể giảm chi phí đào tạo; vẫn phải phân công kiến thức native |
| Ứng dụng chủ yếu cung cấp nội dung/form nhẹ? | Không phụ thuộc sâu vào thiết bị, chấp nhận trải nghiệm web | Cân nhắc PWA trước khi cam kết phát triển app native |
| Đã có ứng dụng native đang vận hành? | Cần thay đổi từng phần, không thể viết lại một lần | Xem xét chia sẻ dần module nghiệp vụ hoặc nhúng từng màn hình theo khả năng framework |

Có thể chấm điểm mỗi phương án từ 1–5 ở các tiêu chí do nhóm tự chọn (ví dụ: chất lượng UX theo nền tảng, tích hợp SDK, khả năng chia sẻ, kỹ năng đội ngũ, bảo trì). **Trọng số cần xuất phát từ yêu cầu thật của sản phẩm**; không sử dụng một bộ trọng số cố định cho mọi dự án.

### Ba trường hợp lựa chọn minh họa

**Trường hợp 1 — Ứng dụng dịch vụ có biểu mẫu, danh sách, giao diện thương hiệu giống nhau:** UI và logic tương đồng trên hai OS; Flutter hoặc React Native là ứng viên tốt để thử nghiệm. Sự phù hợp cuối cùng phụ thuộc plugin, thiết kế điều hướng và đội ngũ.

**Trường hợp 2 — Ứng dụng có nhiều thao tác bám sát thói quen iOS/Android, tích hợp SDK riêng:** Native hoặc KMP + native UI thường là điểm xuất phát phù hợp; vẫn có thể chia sẻ dữ liệu và quy tắc ở tầng khác.

**Trường hợp 3 — Đã có hai ứng dụng native, quy tắc đồng bộ bị lệch kết quả:** Thử chia sẻ module dữ liệu/nghiệp vụ bằng KMP trước. Không nhất thiết thay giao diện đang ổn định để đạt mục tiêu dùng chung mã.

## 7. Kiểm thử trải nghiệm không thể “chia sẻ” hoàn toàn

Dù cùng một codebase, sản phẩm vẫn cần bộ kiểm thử cho từng OS:

| Nhóm kiểm thử | Ca kiểm chứng tiêu biểu |
| --- | --- |
| Tương tác và điều hướng | Android: hành vi quay lại bằng hệ thống; iOS: cử chỉ quay lại, vùng an toàn và trạng thái thanh điều hướng |
| Nhập liệu | Bàn phím số/chữ, tự động điền, lỗi nhập, form bị bàn phím che, thay đổi kích thước chữ |
| Khả năng tiếp cận | TalkBack/VoiceOver, thứ tự focus, nhãn nút, vùng chạm, tương phản |
| Quyền và dữ liệu | Cấp/từ chối/rút quyền camera; chọn ảnh không cấp quyền rộng; bảo vệ dữ liệu nhạy cảm |
| Ngoại tuyến | Thoát/mở lại ứng dụng, ứng dụng bị OS kết thúc, hết dung lượng, gửi trùng, xung đột khi kết nối lại |
| Chạy nền | App bị đưa xuống nền, hệ thống trì hoãn hoặc hủy tác vụ, pin yếu, mất mạng, thử lại |
| Phát hành | Quyền được khai báo đúng, cấu hình ký, chính sách store, crash monitoring, cập nhật SDK |

Hai màn hình có ảnh chụp tương tự nhau **chưa chứng minh UX tương đương**. Cần kiểm tra bằng tương tác trên thiết bị thật và thử ít nhất các luồng bất lợi: mất quyền, mất kết nối, ứng dụng tạm dừng, tăng cỡ chữ.

## 8. Sai lầm thường gặp và cách tránh

**Sai lầm 1: “Cùng giao diện = UX tốt trên mọi máy.”** Một biểu tượng, thao tác quay lại hoặc bộ chọn có thể hợp với Android nhưng gây khó hiểu trên iOS. Hãy có tiêu chí nghiệm thu riêng cho hành vi và khả năng tiếp cận của từng nền tảng.

**Sai lầm 2: “Dùng framework đa nền tảng thì không cần biết Android/iOS.”** Quyền, vòng đời, background task, ký ứng dụng và cập nhật SDK vẫn theo nền tảng. Ít nhất một thành viên hoặc luồng hỗ trợ phải xử lý được phần native.

**Sai lầm 3: “KMP luôn dùng chung UI.”** KMP cho phép chọn **mức chia sẻ**. Dùng riêng SwiftUI trên iOS và Compose trên Android là thiết kế hợp lệ; Compose Multiplatform là một lựa chọn khác.

**Sai lầm 4: “Tỷ lệ mã chung cao = tiết kiệm tương ứng.”** Mã chung khó duy trì, plugin thiếu tính năng hoặc kiểm thử nhiều hơn có thể làm mất lợi ích. Đo thời gian giao tính năng và sửa lỗi thực tế.

**Sai lầm 5: “Chạy nền là một API đa nền tảng duy nhất.”** Adapter có thể dùng cùng một giao diện lập trình, nhưng thời điểm thực thi, quyền, giới hạn hệ thống và trải nghiệm người dùng vẫn khác nhau.

**Sai lầm 6: “Phải chọn một framework cho mọi màn hình và tính năng.”** Có thể chia sẻ logic nhưng giữ UI native, hoặc dùng chung phần lớn UI rồi tích hợp native ở màn hình đặc biệt. Kiến trúc nên phản ánh chỗ nào cần linh hoạt.

## 9. Bài tập tự đánh giá

**Đề bài:** Một đội 5 người xây ứng dụng quản lý đơn hàng cho Android và iOS. Nhóm thành thạo TypeScript, chưa có nhiều kinh nghiệm Swift. Sản phẩm có 20 màn hình biểu mẫu/danh sách, bắt buộc hoạt động ngoại tuyến, sử dụng camera quét mã, đồng bộ khi có mạng và tôn trọng điều hướng quen thuộc của từng OS. Chủ sản phẩm yêu cầu “dùng chung ít nhất 90% mã nguồn và đồng bộ đúng mỗi 5 phút khi app đóng”.

Hãy trả lời:

1. Những lớp nào có thể chia sẻ và những lớp nào cần kiểm tra riêng?
2. Công nghệ nào đáng dựng prototype đầu tiên? Có điều kiện nào khiến bạn đổi phương án?
3. Hai yêu cầu “90% mã chung” và “đúng mỗi 5 phút” có nên được nhận làm cam kết ban đầu không?
4. Nêu bốn ca kiểm thử chấp nhận được trên cả Android và iOS.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Có thể chia sẻ mô hình đơn hàng, xác thực, chính sách xung đột, mã gọi API và phần lớn UI nếu chọn framework phù hợp; camera, quyền, điều hướng và tác vụ nền cần xác nhận riêng theo OS.
- React Native là ứng viên hợp lý cho prototype vì nền tảng TypeScript sẵn có. Flutter/KMP/native vẫn có thể tốt hơn nếu tích hợp quét mã, UI đặc thù hoặc tiêu chí khác cho kết quả thử nghiệm tốt hơn.
- Tỷ lệ 90% chỉ nên là **mục tiêu khảo sát**, không phải cam kết kỹ thuật trước khi biết cách đếm và độ phức tạp tích hợp. Yêu cầu đồng bộ chính xác mỗi 5 phút khi ứng dụng đóng cần điều chỉnh theo chính sách thực thi của Android/iOS.
- Các ca kiểm thử mẫu: quét mã khi đã/từ chối quyền; lưu đơn lúc mất mạng và mở lại vẫn còn; thử lại không tạo đơn trùng; điều hướng/quay lại và trình đọc màn hình hoạt động đúng trên cả hai OS.

</details>

## 10. Ghi nhớ

- **Chia sẻ mã** là lựa chọn kiến trúc theo lớp; **khác biệt trải nghiệm** là yêu cầu sản phẩm theo từng hệ điều hành. Hai trục liên quan nhưng không thay thế nhau.
- Phần nghiệp vụ tương đồng thường là ứng viên tốt để chia sẻ. Quyền, API thiết bị, vòng đời và thực thi nền luôn cần đánh giá theo Android/iOS.
- Chọn công nghệ dựa trên prototype với chức năng khó nhất, trải nghiệm thực tế, chi phí kiểm thử và năng lực bảo trì. Không dùng tỷ lệ mã chung làm chỉ tiêu duy nhất.

## Tài liệu tham khảo chính thức

1. [Kotlin Multiplatform — tổng quan và mức độ chia sẻ mã](https://kotlinlang.org/docs/multiplatform/kmp-overview.html).
2. [Compose Multiplatform — hành vi mặc định khác nhau theo nền tảng](https://kotlinlang.org/docs/multiplatform/compose-platform-specifics.html).
3. [Flutter — gọi mã đặc thù nền tảng](https://docs.flutter.dev/platform-integration/platform-channels).
4. [React Native — mã riêng cho từng nền tảng](https://reactnative.dev/docs/platform-specific-code).
5. [Microsoft — .NET MAUI](https://learn.microsoft.com/dotnet/maui/what-is-maui).
6. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started).
7. [Apple Developer — Background Tasks](https://developer.apple.com/documentation/backgroundtasks).
