# Xem xét kỹ năng đội ngũ, chi phí bảo trì và vòng đời sản phẩm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân tích năng lực thực tế của đội phát triển trước khi chọn Android native, iOS native hoặc giải pháp đa nền tảng.
- Ước tính **tổng chi phí sở hữu (TCO)** của ứng dụng di động qua nhiều năm, thay vì chỉ so sánh thời gian viết phiên bản đầu tiên.
- Đánh giá sự phù hợp của công nghệ ở từng giai đoạn **thử nghiệm, tăng trưởng, vận hành ổn định và kết thúc vòng đời** sản phẩm.
- Thiết kế một quy trình ra quyết định có tiêu chí loại trừ, phép thử kỹ thuật và kế hoạch kiểm soát rủi ro.
- Trình bày được vì sao hai đội ngũ có cùng yêu cầu sản phẩm vẫn có thể lựa chọn những công nghệ khác nhau.

## 1. Lựa chọn công nghệ là một quyết định dài hạn

Đối với dịch vụ phát triển ứng dụng di động **MOBILE_APPLICATION_DEVELOPMENT**, lựa chọn công nghệ chi phối toàn bộ quá trình thiết kế, kiểm thử và phát hành trên Android/iOS. Quyết định ấy ảnh hưởng đến mức độ tiếp cận SDK gốc, cách xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và khả năng phát triển hoặc thay thế ứng dụng về sau.

Một khung công nghệ có thể rút ngắn thời gian tạo màn hình, nhưng không nhất thiết giảm chi phí sửa lỗi chạy nền, cập nhật SDK, kiểm thử trên thiết bị hoặc duy trì đội ngũ trong ba năm. Ngược lại, phát triển native có thể tốn nhiều công sức cho hai bộ giao diện, nhưng phù hợp nếu sản phẩm khai thác sâu năng lực riêng của từng hệ điều hành và nhân sự đã thông thạo Kotlin, Swift.

Hãy đặt quyết định vào ba câu hỏi liên kết với nhau:

1. **Ai sẽ phát triển và duy trì ứng dụng?** Năng lực nào sẵn có, còn thiếu và có thể bổ sung với chi phí bao nhiêu?
2. **Sẽ phải trả những khoản nào trong suốt thời gian sử dụng?** Phát triển, thử nghiệm, cập nhật hệ điều hành, sửa lỗi, bảo mật, đào tạo, tuyển dụng, chuyển giao và thay thế công nghệ.
3. **Sản phẩm đang ở đâu trong vòng đời?** Cần kiểm chứng nhanh ý tưởng, mở rộng chức năng, duy trì ổn định nhiều năm hay chuẩn bị chuyển sang hệ thống mới?

Không có công nghệ tối ưu cho mọi đội và mọi dự án. Kết luận cần dựa trên **bằng chứng có thể kiểm tra**, không dựa vào một tỷ lệ mã nguồn dùng chung hoặc danh tiếng của framework.

## 2. Xác định phạm vi công nghệ đang so sánh

Trong bài này, “lựa chọn công nghệ” chủ yếu là chọn cách tổ chức mã nguồn và tích hợp với hai nền tảng di động. Các hướng phổ biến gồm:

| Hướng triển khai | Mã và công cụ chủ đạo | Điểm mạnh đáng cân nhắc | Đầu việc vẫn phải thực hiện |
| --- | --- | --- | --- |
| **Native Android + iOS** | Kotlin/Jetpack Compose hoặc View; Swift/SwiftUI hoặc UIKit | Truy cập trực tiếp API nền tảng, linh hoạt theo giao diện và vòng đời từng hệ điều hành | Phát triển, kiểm thử và duy trì hai phần triển khai riêng |
| **Flutter** | Dart, Flutter; plugin và platform channel khi cần | Dùng chung nhiều mã giao diện và nghiệp vụ; thiết kế giao diện nhất quán | Duy trì plugin, mã cầu nối native, cấu hình build/ký và kiểm thử cả hai hệ điều hành |
| **React Native** | JavaScript/TypeScript, React Native và native module | Tận dụng kỹ năng React/TypeScript; chia sẻ đáng kể mã ứng dụng | Quản lý phiên bản JavaScript/native, phụ thuộc thư viện, tương thích module và hành vi thiết bị |
| **Kotlin Multiplatform (KMP)** | Kotlin cho logic chung; giao diện native hoặc giao diện chung tùy thiết kế | Chia sẻ mô hình dữ liệu/nghiệp vụ, có thể giữ UI riêng theo nền tảng | Tích hợp với Swift/iOS, công cụ build hai nền tảng và các API đặc thù |

Không có lựa chọn nào loại bỏ yêu cầu hiểu Android SDK và iOS SDK. Ví dụ, ứng dụng có tính năng cập nhật vị trí, quét mã qua camera hoặc chạy đồng bộ nền vẫn chịu chính sách quyền, giới hạn tiến trình và cơ chế phát hành của hệ điều hành.

**Cần làm rõ cấp độ chia sẻ mã:** chia sẻ UI, chia sẻ nghiệp vụ, chia sẻ mô hình dữ liệu hay chỉ chia sẻ định dạng API? “Dùng chung 80% mã” không có ý nghĩa kinh tế nếu 20% còn lại là những phần khó kiểm thử, hay thay đổi và chứa nhiều lỗi nhất.

## 3. Đánh giá kỹ năng đội ngũ bằng năng lực thực thi

### 3.1. Kiểm kê kỹ năng có thể quan sát

Không nên chỉ hỏi “đội có biết Flutter/Kotlin/Swift không?”. Một người đọc hiểu cú pháp không đồng nghĩa với khả năng xử lý sự cố phát hành, tối ưu tiêu thụ pin hoặc tìm nguyên nhân ứng dụng bị hệ điều hành kết thúc.

Có thể dùng bảng kiểm sau để đánh giá mỗi thành viên. Mỗi năng lực được chấm theo bằng chứng ở mức:

- **0 — Chưa có kinh nghiệm:** chưa thực hiện trên dự án tương tự.
- **1 — Đã thực hành có hướng dẫn:** làm được nhiệm vụ thông thường, cần hỗ trợ khi lỗi phức tạp.
- **2 — Tự triển khai:** đã đưa chức năng vào bản phát hành, sửa được lỗi phổ biến.
- **3 — Có thể dẫn dắt:** xử lý được sự cố khó, thiết kế giải pháp, hướng dẫn và rà soát mã cho người khác.

| Nhóm năng lực | Bằng chứng cần kiểm tra | Tại sao ảnh hưởng tới quyết định |
| --- | --- | --- |
| Lập trình và kiến trúc | Sản phẩm đã phát hành, code review, tổ chức module, quản lý trạng thái | Quyết định tốc độ phát triển và khả năng thay đổi |
| Android SDK | Activity/lifecycle, Compose, quyền, Room, WorkManager, build Gradle | Đảm bảo tính năng hoạt động trên Android thực |
| iOS SDK | Swift/SwiftUI, scene lifecycle, quyền, lưu trữ, BackgroundTasks, ký bằng Xcode | Đảm bảo tính năng hoạt động trên iOS thực |
| Framework dùng chung | Flutter/plugin, React Native/native module hoặc KMP/iOS integration | Đánh giá thời gian học và chi phí sửa cầu nối |
| Dữ liệu và bảo mật | Ngoại tuyến, đồng bộ, mã định danh, Keychain/Keystore, bảo vệ dữ liệu | Tránh mất dữ liệu, lộ thông tin và đồng bộ sai |
| Kiểm thử và phát hành | Unit/UI test, thiết bị thật, CI, phân phối thử, ký, rà soát lỗi | Quyết định chất lượng và chu kỳ cập nhật |
| Khả năng vận hành | Crash log, giám sát, rollback theo kênh cho phép, xử lý sự cố | Quyết định thời gian phục hồi khi có lỗi sau phát hành |

**Cách thu thập bằng chứng:** phỏng vấn ngắn về tình huống đã gặp, xem một thay đổi mã thực tế, yêu cầu xây dựng chức năng mẫu nhỏ và quan sát quy trình sửa lỗi. Không chấm cao chỉ vì thành viên từng liệt kê công nghệ trên hồ sơ.

### 3.2. Nhìn vào năng lực của đội, không chỉ người giỏi nhất

Giả sử đội có một lập trình viên Flutter rất giỏi nhưng không ai khác có thể phát hành bản iOS khi người này nghỉ phép. Đây là **rủi ro phụ thuộc cá nhân** (*bus factor* thấp). Công nghệ phù hợp về kỹ thuật vẫn có thể trở thành rủi ro vận hành.

Để đánh giá mức độ sẵn sàng:

1. Xác định công việc thiết yếu: thay đổi tính năng, sửa lỗi hệ thống, ký/phát hành, xử lý sự cố sau phát hành.
2. Xem mỗi công việc có **ít nhất hai người** thực hiện hoặc hỗ trợ được không; đây là mục tiêu tham khảo, không phải quy tắc cứng cho mọi quy mô đội.
3. Xác định người duy trì plugin, thư viện, CI và các cầu nối SDK gốc.
4. Tính thời gian đào tạo và thời gian mất năng suất ban đầu vào kế hoạch.
5. Xem thị trường tuyển dụng và khả năng nhận hỗ trợ bên ngoài cho công nghệ dự kiến.

Một đội mạnh về TypeScript/React có thể triển khai React Native nhanh hơn đội chỉ biết Dart cơ bản. Một đội đang vận hành nhiều ứng dụng Kotlin và Swift có thể duy trì native hiệu quả hơn việc đào tạo lại toàn bộ nhóm sang framework mới.

### 3.3. Phân biệt mức độ thông thạo với khả năng duy trì

Với dự án kéo dài nhiều năm, hãy đặt thêm câu hỏi: Khi tác giả ban đầu nghỉ việc, người tiếp nhận có thể dựng môi trường, chạy kiểm thử, tái tạo lỗi và phát hành bản sửa an toàn hay không?

Chi phí chuyển giao giảm đáng kể khi dự án có tài liệu kiến trúc vừa đủ, hướng dẫn dựng môi trường, quy trình phát hành, kiểm thử tự động cho luồng quan trọng, lịch nâng cấp phụ thuộc và khả năng thay thế module có rủi ro cao. Những yếu tố này nên có trong kế hoạch từ đầu dù lựa chọn native hay đa nền tảng.

## 4. Nhận diện toàn bộ chi phí bảo trì

### 4.1. Phân biệt chi phí tạo phiên bản đầu và chi phí sở hữu

Chi phí phát triển ban đầu thường dễ ước tính vì gắn với số màn hình, chức năng và thời gian giao hàng. Phần khó hơn là **chi phí vận hành và thay đổi sau khi ra mắt**:

| Khoản chi | Ví dụ trong dự án Android/iOS | Dễ bị bỏ quên ở giai đoạn nào? |
| --- | --- | --- |
| Khởi tạo và phát triển | Kiến trúc, màn hình, API, tích hợp camera/định vị | Dự toán ban đầu |
| Đào tạo hoặc tuyển mới | Học Dart, Swift, Android lifecycle, tìm người hiểu native module | Trước khi chọn framework |
| Kiểm thử và sửa lỗi | Máy thật, hệ điều hành khác nhau, mạng yếu, gián đoạn ứng dụng | Khi lập kế hoạch phát hành |
| Nâng cấp SDK và phụ thuộc | Android Gradle Plugin, Xcode, Flutter/React Native, plugin, thư viện bảo mật | Sau vài chu kỳ cập nhật |
| Tuân thủ chính sách nền tảng | Thay đổi yêu cầu quyền, khai báo dữ liệu, điều kiện phát hành | Khi cửa hàng thay đổi quy định |
| Khắc phục sự cố vận hành | Crash, thất bại đồng bộ, ảnh mất liên kết, thời gian phản hồi | Sau khi người dùng tăng |
| Hạ tầng và dịch vụ | API, cơ sở dữ liệu, push, giám sát, lưu trữ ảnh, dịch vụ bên thứ ba | Trong thời gian sử dụng |
| Chuyển giao hoặc thay thế | Rời nhà cung cấp, di chuyển dữ liệu, viết lại phần cũ | Cuối vòng đời hoặc khi đổi đối tác |

Chi phí dùng chung cho mọi phương án, chẳng hạn máy chủ giống hệt nhau, có thể **tạm loại khỏi phép so sánh chênh lệch** nếu giả định ấy được ghi rõ. Khi đánh giá ngân sách thực chi cho doanh nghiệp, các chi phí đó phải được cộng trở lại.

### 4.2. Tính TCO theo cùng một khoảng thời gian

Đặt \(T\) là số tháng cần đánh giá. Có thể ước tính:

\[
\text{TCO}(T) = C_{\text{khởi tạo}} + C_{\text{đào tạo}} + \sum_{t=1}^{T} C_{\text{bảo trì},t} + C_{\text{nâng cấp}} + C_{\text{hạ tầng}} + C_{\text{chuyển giao}}
\]

Trong đó:

- \(C_{\text{khởi tạo}}\): công sức thiết kế, lập trình, tích hợp và kiểm thử trước phát hành.
- \(C_{\text{đào tạo}}\): chi phí học công nghệ và giảm năng suất trong giai đoạn đầu.
- \(C_{\text{bảo trì},t}\): xử lý sự cố, sửa lỗi, hỗ trợ hệ điều hành và những cập nhật nhỏ trong tháng \(t\).
- \(C_{\text{nâng cấp}}\): các đợt cập nhật lớn của SDK, công cụ build, framework và kiểm thử hồi quy.
- \(C_{\text{hạ tầng}}\): dịch vụ vận hành, thiết bị thử nghiệm, tài khoản hoặc giải pháp hỗ trợ.
- \(C_{\text{chuyển giao}}\): tiếp nhận mã, thay nhà cung cấp hoặc chuyển đổi kiến trúc nếu nằm trong khoảng đánh giá.

**Tránh tính hai lần:** nếu giờ kiểm thử hồi quy đã nằm trong ngân sách nâng cấp SDK thì không cộng lại vào mục bảo trì. Cần thống nhất đơn vị (người-tháng, ngày công hoặc tiền) và phạm vi công việc trước khi so sánh.

Một chỉ số hữu ích khác là **thời gian đưa thay đổi ra sản phẩm** (*lead time*). Chi phí thấp nhưng mất nhiều tuần để phát hành bản sửa lỗi quan trọng có thể không phù hợp với ứng dụng phục vụ vận hành liên tục.

### 4.3. Vì sao chi phí đa nền tảng không tự động thấp hơn?

Đa nền tảng có thể giảm công việc lặp ở lớp giao diện và nghiệp vụ. Tuy nhiên, tổng chi phí còn phụ thuộc vào số lượng và độ phức tạp của tính năng nền tảng:

- **Quyền truy cập:** Android và iOS có quy tắc cấp quyền, lời nhắc và trạng thái từ chối khác nhau.
- **Vòng đời:** ứng dụng có thể bị tạm dừng hoặc hệ điều hành thu hồi tiến trình; khôi phục trạng thái phải được thử trên từng nền tảng.
- **Lưu trữ ngoại tuyến:** định dạng dữ liệu có thể dùng chung, nhưng truy cập tệp, mã hóa và một số thư viện lưu trữ phụ thuộc hệ điều hành.
- **Tác vụ nền:** WorkManager và BackgroundTasks có khả năng lập lịch khác nhau; framework UI không tạo ra bảo đảm chạy nền giống nhau.
- **Kiểm thử/phát hành:** vẫn cần thiết bị Android/iOS, chứng chỉ, cấu hình ký, kiểm tra cửa hàng và xử lý crash riêng cho từng nền tảng.

Nếu plugin quan trọng không được duy trì, dự án phải tự sửa plugin, viết native module, thay plugin hoặc chấp nhận giảm tính năng. Tất cả là khoản chi có thể tăng theo thời gian. Native cũng có chi phí riêng: hai triển khai cần phối hợp, tránh khác biệt logic nghiệp vụ và kiểm thử hai nền tảng.

## 5. Vòng đời sản phẩm làm thay đổi tiêu chí lựa chọn

### Giai đoạn 1 — Khám phá và kiểm chứng ý tưởng

Mục tiêu là trả lời sớm câu hỏi “người dùng có cần sản phẩm này không?”. Tiêu chí thường nổi bật: tốc độ tạo bản mẫu, chi phí thử nghiệm, khả năng điều chỉnh màn hình và tỷ lệ tái sử dụng thành phần.

Có thể chọn một framework chia sẻ UI để kiểm chứng nhanh **nếu** chức năng mạo hiểm nhất đã có lời giải kỹ thuật đáng tin. Với ứng dụng dựa vào BLE, camera chuyên sâu hoặc tác vụ nền phức tạp, nên làm thử khả năng tích hợp hệ điều hành trước khi cam kết công nghệ.

### Giai đoạn 2 — Xây dựng MVP và phát hành ban đầu

Mục tiêu là tạo một phiên bản nhỏ nhưng vận hành đúng. Cần ưu tiên:

- Kiểm thử quy trình cốt lõi trên thiết bị thật của cả Android và iOS.
- Kiểm tra quyền bị từ chối, kết nối gián đoạn, thay đổi trạng thái ứng dụng.
- Thiết lập CI, ký bản build, kênh thử nghiệm và nhật ký lỗi.
- Tách dữ liệu nghiệp vụ khỏi cách hiển thị để mở rộng hoặc đổi framework dễ hơn.

Không nên hứa “viết một lần chạy mọi nơi” nếu hai nền tảng có các ràng buộc khác nhau ở tính năng quyết định giá trị của MVP.

### Giai đoạn 3 — Tăng trưởng và mở rộng

Khi lượng người dùng, số màn hình và đội phát triển tăng, các vấn đề quan trọng chuyển sang: kiến trúc module, tốc độ build, xung đột mã, độ ổn định thư viện, độ bao phủ kiểm thử, hiệu năng, tính nhất quán dữ liệu và khả năng tuyển/đào tạo nhân sự.

Việc thay đổi công nghệ giữa giai đoạn tăng trưởng có thể khiến đội phải duy trì hai lớp mã một thời gian. Đánh giá cần tính đến chi phí di chuyển dữ liệu, chuyển đường dẫn điều hướng, bảo toàn tính năng và chạy song song các phiên bản.

### Giai đoạn 4 — Vận hành ổn định và duy trì nhiều năm

Đặc tính đáng giá không chỉ là tốc độ làm tính năng mới mà còn là **khả năng cập nhật đều đặn**:

- Công nghệ có lịch phát hành và hỗ trợ rõ ràng, hệ sinh thái thư viện được bảo trì.
- Đội có khả năng nâng Android/iOS SDK và công cụ build khi yêu cầu phân phối thay đổi.
- Các phụ thuộc quan trọng được kiểm kê; có phương án thay thế nếu thư viện ngừng hỗ trợ.
- Kiểm thử hồi quy đủ tốt để thay SDK mà không phá chức năng ngoại tuyến, quyền hoặc đăng nhập.

Không nên chọn dựa trên ngày “hết hỗ trợ” phỏng đoán. Hãy kiểm tra trực tiếp chính sách hỗ trợ hiện hành của từng framework, SDK, thư viện và kênh phân phối tại thời điểm quyết định.

### Giai đoạn 5 — Thu hẹp, chuyển đổi hoặc kết thúc

Khi sản phẩm ngừng phát triển hoặc cần thay thế, quyết định công nghệ trước đây ảnh hưởng tới:

- Khả năng xuất và di chuyển dữ liệu khỏi thiết bị.
- Cách duy trì bản cũ trong giai đoạn chuyển tiếp, nhất là khi người dùng còn dữ liệu chưa đồng bộ.
- Khả năng bàn giao mã và quy trình ký/phát hành cho đội khác.
- Chi phí đóng dịch vụ, thông báo tới người dùng và xử lý dữ liệu theo chính sách áp dụng.

Vòng đời kết thúc không có nghĩa chỉ xóa ứng dụng khỏi cửa hàng: cần kế hoạch đối với dữ liệu và những người dùng vẫn còn bản cài đặt cũ.

## 6. Tình huống minh họa: chọn công nghệ cho ứng dụng kiểm tra hiện trường

**Bối cảnh giả định:** doanh nghiệp muốn ứng dụng Android và iOS cho kỹ thuật viên. Nhân viên ghi phiếu kiểm tra, chụp ảnh, lưu dữ liệu khi mất mạng và đồng bộ khi kết nối phù hợp. Sản phẩm dự kiến sử dụng **24 tháng** trước khi đánh giá kiến trúc lớn. Đội hiện có **hai người thông thạo Android/Kotlin và hai người thông thạo iOS/Swift**; chưa triển khai Flutter trong sản phẩm thực. Nhu cầu về tác vụ nền phải được xác minh riêng trên cả hai hệ điều hành.

Đội cân nhắc ba hướng: phát triển native riêng, Flutter với phần cầu nối khi cần, hoặc Kotlin Multiplatform chia sẻ logic và giữ giao diện native. React Native vẫn là ứng viên hợp lệ khi đội có năng lực React/TypeScript thích hợp, nhưng không đưa vào bảng số giả định dưới đây vì chưa có dữ kiện ước lượng tương đương.

### 6.1. Giả định chi phí để học phương pháp

Các con số tiếp theo **hoàn toàn minh họa**, không phải báo giá thị trường hoặc kết luận thực tế về công nghệ. Dùng một đơn vị năng suất chung:

- \(1\) người-tháng là một người làm việc toàn thời gian trong một tháng.
- Chi phí quy đổi: **60 triệu đồng/người-tháng**, giả định đã bao gồm lương và chi phí nhân sự phân bổ.
- Thời gian so sánh: **24 tháng**.
- Các hạng mục backend, máy chủ, tài khoản phân phối và thiết bị thử nghiệm được **giả định giống nhau giữa ba phương án**, nên tạm loại khỏi phần so sánh chênh lệch. Khi lập tổng ngân sách thật vẫn cần bổ sung.
- “Bảo trì hàng tháng” chỉ gồm sửa lỗi, thay đổi nhỏ và hỗ trợ vận hành; “nâng cấp định kỳ” là những đợt lớn, không trùng khối lượng với bảo trì hàng tháng.
- Chi phí xây dựng ban đầu đã bao gồm phát triển và kiểm thử trước khi phát hành; chi phí đào tạo được tính riêng.

| Thành phần nỗ lực | Native hai nền tảng | Flutter | KMP với UI native |
| --- | ---: | ---: | ---: |
| Phát triển ban đầu (người-tháng) | 16 | 12 | 14 |
| Đào tạo ban đầu (người-tháng) | 1 | 2 | 1,5 |
| Bảo trì mỗi tháng (người-tháng) | 0,55 | 0,70 | 0,65 |
| Nâng cấp lớn mỗi năm (người-tháng) | 1,5 | 2 | 2,5 |

Từ những giả định đó, tổng người-tháng trên 24 tháng là:

\[
\begin{aligned}
E_{\text{native}} &= 16 + 1 + 24 \times 0{,}55 + 2 \times 1{,}5 = 33{,}2 \\
E_{\text{Flutter}} &= 12 + 2 + 24 \times 0{,}70 + 2 \times 2 = 34{,}8 \\
E_{\text{KMP}} &= 14 + 1{,}5 + 24 \times 0{,}65 + 2 \times 2{,}5 = 36{,}1
\end{aligned}
\]

Nhân với 60 triệu đồng/người-tháng:

| Phương án | Tổng nỗ lực 24 tháng | Chi phí nhân sự quy đổi |
| --- | ---: | ---: |
| Native | 33,2 người-tháng | **1.992 triệu đồng** |
| Flutter | 34,8 người-tháng | **2.088 triệu đồng** |
| KMP với UI native | 36,1 người-tháng | **2.166 triệu đồng** |

Trong tình huống này, **native có chi phí ước tính thấp nhất**, dù khối lượng phát triển ban đầu cao hơn. Nguyên nhân xuất phát từ **giả định kỹ năng sẵn có và chi phí duy trì sau phát hành**. Đây không phải khẳng định rằng native luôn rẻ hơn Flutter hay KMP.

### 6.2. Phân tích độ nhạy trước khi kết luận

Giả sử đội Flutter có thể giảm nỗ lực bảo trì từ **0,70 xuống 0,50 người-tháng mỗi tháng** sau khi chọn được plugin ổn định và hoàn thiện kiểm thử. Khi đó:

\[
E_{\text{Flutter mới}} = 12 + 2 + 24 \times 0{,}50 + 2 \times 2 = 30
\]

Tổng chi phí mới là **1.800 triệu đồng**, thấp hơn 192 triệu đồng so với ước tính native. Chỉ một thay đổi trong giả định bảo trì đã đảo chiều thứ hạng chi phí.

Điều này cho thấy cần thu thập **dữ liệu thực nghiệm**: thời gian triển khai tích hợp khó, số lỗi phát sinh, tốc độ xây dựng, thời gian sửa lỗi native, chất lượng plugin, năng suất đội và thời gian phát hành. Với ước tính chưa chắc chắn, nên lập ít nhất ba kịch bản thuận lợi, cơ sở và bất lợi, kèm giả định rõ ràng.

### 6.3. Chi phí không phải điều kiện duy nhất

Trước khi chọn phương án rẻ nhất theo bảng, nhóm phải xác nhận các **điều kiện bắt buộc**:

- Camera hoạt động đúng trên các dòng máy mục tiêu, kể cả khi người dùng từ chối quyền.
- Phiếu và ảnh có thể lưu, khôi phục và đồng bộ an toàn khi mạng chập chờn; máy chủ xử lý gửi trùng.
- Tác vụ nền tuân thủ giới hạn Android/iOS, không hứa hẹn thời điểm chạy mà hệ điều hành không bảo đảm.
- Có phương án thực tế để build, ký, phân phối và hỗ trợ cả hai ứng dụng.
- Có ít nhất một người chịu trách nhiệm và phương án bàn giao cho mỗi thành phần phụ thuộc sâu vào SDK gốc.

Nếu một phương án không đáp ứng điều kiện bắt buộc và chưa có kế hoạch khắc phục khả thi, không nên chấm điểm để bù bằng lợi thế về tốc độ hoặc chi phí.

## 7. Quy trình ra quyết định có thể kiểm chứng

### Bước 1 — Viết yêu cầu và phân loại ràng buộc

Chia tiêu chí thành hai nhóm:

**Điều kiện bắt buộc (gates):** nền tảng phải hỗ trợ phiên bản Android/iOS mục tiêu, hoạt động được với API thiết bị quan trọng, đáp ứng yêu cầu bảo mật và có đường phát hành hợp lệ. Một phương án không qua điều kiện bắt buộc phải được loại hoặc sửa thiết kế trước khi so sánh tiếp.

**Tiêu chí tối ưu:** tốc độ phát triển, mức độ tận dụng kỹ năng đội, TCO, trải nghiệm UI, chất lượng công cụ, khả năng tuyển người và mức độ rủi ro nâng cấp.

Các điều kiện cần được viết thành hành vi đo được. “Đồng bộ nền ổn định” là quá mơ hồ; “lưu phiếu khi ngoại tuyến, không mất ảnh nếu tiến trình bị kết thúc và tiếp tục thử đồng bộ khi hệ thống cho phép” là yêu cầu có thể kiểm thử.

### Bước 2 — Chấm mức phù hợp theo trọng số

Một nhóm có thể gán trọng số khác nhau tùy mục tiêu. Ví dụ cho ứng dụng hiện trường:

| Tiêu chí | Trọng số ví dụ | Câu hỏi cần trả lời |
| --- | ---: | --- |
| Tương thích API nền tảng và nghiệp vụ cốt lõi | 30% | Có đáp ứng quyền, camera, dữ liệu ngoại tuyến, chạy nền không? |
| Kỹ năng sẵn có và khả năng chuyển giao | 25% | Có người triển khai, kiểm thử, xử lý sự cố và thay thế khi cần? |
| TCO và độ ổn định bảo trì | 25% | Chi phí 24–36 tháng, cập nhật SDK, thư viện có chấp nhận được không? |
| Tốc độ phát hành và thay đổi tính năng | 15% | Có đạt mốc thử nghiệm và phát hành không? |
| Phù hợp lộ trình sản phẩm lâu dài | 5% | Có hỗ trợ các tính năng dự kiến và chiến lược kết thúc vòng đời không? |
| **Tổng** | **100%** | |

Mỗi phương án được chấm từ 1 (rất kém) đến 5 (rất tốt) dựa trên bằng chứng. Điểm tổng:

\[
S = \sum_{i=1}^{n} w_i s_i
\]

trong đó \(w_i\) là trọng số dưới dạng số thập phân, tổng bằng 1; \(s_i\) là điểm tiêu chí từ 1 đến 5. Ví dụ, một phương án đạt lần lượt \(5,4,3,4,4\) sẽ có:

\[
S=0{,}30(5)+0{,}25(4)+0{,}25(3)+0{,}15(4)+0{,}05(4)=4{,}05/5.
\]

Điểm giúp nhóm trao đổi nhất quán, nhưng không thay thế điều kiện bắt buộc, thử nghiệm thực tế hoặc TCO định lượng. Khi số liệu chưa đủ, ghi **“chưa xác minh”** thay vì cho điểm theo cảm tính. Nếu hai phương án gần nhau, kiểm tra lại những tiêu chí có trọng số lớn nhất trước.

### Bước 3 — Làm thử phần khó nhất trước khi chốt

Với ứng dụng hiện trường, một *proof of concept* (PoC) nên thử trên ít nhất một thiết bị Android và một iPhone thật thuộc nhóm thiết bị cần hỗ trợ:

1. Mở camera và thử cả trường hợp cấp quyền lẫn từ chối quyền.
2. Chụp ảnh, lưu phiếu ngoại tuyến, đóng/mở lại ứng dụng và xác minh dữ liệu.
3. Tắt mạng, tạo hai phiếu, bật lại mạng và theo dõi hàng đợi đồng bộ.
4. Đưa ứng dụng ra nền, để hệ điều hành quản lý và đánh giá việc đồng bộ có thể bị trì hoãn hoặc ngắt.
5. Tạo bản build phân phối thử, xác minh ký, cấu hình quyền và báo cáo crash.
6. Ghi công sức thực tế của từng bước cùng các lỗi/cầu nối native phải viết.

PoC phải được giới hạn thời gian và có **tiêu chí đạt trước khi bắt đầu**. Kết quả “demo chạy trên máy phát triển” chưa đủ để xác nhận nhu cầu vận hành nhiều năm.

### Bước 4 — Ra quyết định, ghi giả định và điểm đánh giá lại

Một biên bản quyết định nên ghi: lựa chọn được phê duyệt, phương án thay thế, điều kiện bắt buộc đã vượt qua, bằng chứng PoC, giả định TCO, những rủi ro còn lại, người chịu trách nhiệm và **thời điểm đánh giá lại**.

Ví dụ, đánh giá lại sau bản phát hành đầu tiên và mỗi đợt nâng cấp hệ điều hành lớn; ngoài lịch định kỳ, cần đánh giá ngay nếu plugin quan trọng ngừng bảo trì, chi phí khắc phục lỗi tăng bất thường hoặc sản phẩm mở rộng sang tính năng chưa được công nghệ hiện tại hỗ trợ tốt.

## 8. Kiến trúc giúp giảm chi phí đổi công nghệ về sau

Không thể bảo đảm di chuyển giữa framework luôn rẻ. Tuy vậy, có thể giảm mức phụ thuộc bằng cách tách:

- **Lõi nghiệp vụ:** quy tắc kiểm tra phiếu, trạng thái đồng bộ, tính hợp lệ của dữ liệu.
- **Hợp đồng dữ liệu:** cấu trúc API, mã định danh yêu cầu, quy tắc xử lý xung đột.
- **Bộ thích nghi nền tảng:** camera, vị trí, lưu tệp, bảo vệ bí mật, lập lịch đồng bộ.
- **Giao diện:** màn hình, điều hướng, tương tác và trạng thái trình bày.

~~~mermaid
flowchart TD
    UI["Giao diện ứng dụng"] --> UC["Nghiệp vụ / trường hợp sử dụng"]
    UC --> PORT["Hợp đồng truy cập thiết bị và dữ liệu"]
    PORT --> AND["Adapter Android SDK"]
    PORT --> IOS["Adapter iOS SDK"]
    PORT --> API["Adapter API / lưu trữ"]
~~~

Ví dụ, phần nghiệp vụ có thể yêu cầu “xếp một phiếu vào hàng đợi đồng bộ” thông qua một hợp đồng trung gian. Adapter Android dùng cơ chế thích hợp của Android; adapter iOS sử dụng cơ chế tương ứng của iOS. **Hợp đồng chung mô tả ý định**, không cam kết hai hệ điều hành chạy công việc vào cùng thời điểm.

Nhờ đó, khi thay UI hoặc nâng thư viện camera, nhóm giảm khả năng phải sửa quy tắc nghiệp vụ và cấu trúc dữ liệu. Đổi lại, quá nhiều lớp trừu tượng không phục vụ nhu cầu thật có thể làm dự án nhỏ chậm hơn; chỉ nên trừu tượng hóa những ranh giới có khả năng thay đổi hoặc cần kiểm thử độc lập.

## 9. Các sai lầm thường gặp khi chọn công nghệ

**Chỉ tính chi phí làm MVP.** Bỏ qua vòng đời hai hoặc ba năm có thể khiến một phương án rẻ lúc đầu trở nên đắt khi nâng SDK hoặc sửa plugin.

**Đánh đồng mã dùng chung với công sức dùng chung.** Giao diện có thể chia sẻ, nhưng kiểm thử thiết bị, quyền, tác vụ nền và phát hành vẫn diễn ra riêng trên Android/iOS.

**Chỉ hỏi người giỏi nhất đội.** Cần năng lực triển khai và tiếp nhận ở cấp độ nhóm. Phụ thuộc một cá nhân làm tăng thời gian khắc phục sự cố và chi phí tuyển dụng.

**Chọn theo xu hướng mà chưa thử chức năng rủi ro cao.** Với BLE, định vị nền, camera chuyên dụng, mã hóa hoặc hệ thống lưu trữ ngoại tuyến phức tạp, PoC cần được thực hiện trước cam kết lớn.

**Cho điểm cao để bù một yêu cầu bắt buộc bị thiếu.** Một phương án không đáp ứng bảo mật hoặc khả năng vận hành cốt lõi không thể được chọn chỉ nhờ tiết kiệm chi phí.

**Dùng một ước tính chi phí như chân lý.** Mô hình TCO nhạy với giả định lương, kinh nghiệm, phạm vi test và chi phí nâng cấp. Cần phân tích độ nhạy và điều chỉnh khi có dữ liệu thực.

**Không lập kế hoạch cho công nghệ bị thay thế.** Một số thư viện có thể ngừng cập nhật hoặc không hỗ trợ phiên bản hệ điều hành mới. Tài liệu, phân lớp hợp lý, kiểm thử và quy trình chuyển giao giúp giảm rủi ro.

## 10. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Đánh giá thay đổi năng lực đội

Giữ nguyên tình huống ứng dụng hiện trường ở mục 6, nhưng giả định doanh nghiệp thay đội thực hiện bằng một nhóm **ba người thông thạo React/TypeScript** và **một người có kinh nghiệm native Android/iOS**. Hãy:

1. Xếp lại mức độ hấp dẫn của Native, React Native, Flutter và KMP về **kỹ năng sẵn có**.
2. Chỉ ra tối thiểu ba rủi ro nếu chọn React Native khi dự án có camera, offline và đồng bộ nền.
3. Đề xuất một PoC có tiêu chí đạt để giảm rủi ro lớn nhất.

### Bài tập 2 — Tính TCO và phân tích độ nhạy

Dùng số liệu minh họa 24 tháng ở mục 6, với chi phí 60 triệu đồng/người-tháng. Nếu đội KMP giảm chi phí nâng cấp lớn từ **2,5 xuống 1 người-tháng mỗi năm**, các giả định khác giữ nguyên:

1. Tính tổng nỗ lực và chi phí mới.
2. So sánh với native và Flutter theo bảng ban đầu.
3. Giải thích vì sao vẫn chưa thể quyết định chỉ từ chênh lệch này.

### Bài tập 3 — Lựa chọn theo vòng đời

Hai sản phẩm cùng phục vụ Android/iOS:

- **Sản phẩm A:** thử ý tưởng đặt lịch trong ba tháng, giao diện là phần chính, ít tích hợp hệ thống.
- **Sản phẩm B:** thiết bị công nghiệp sử dụng ứng dụng trong năm năm, cần kết nối phần cứng chuyên dụng, lưu dữ liệu ngoại tuyến và chạy tác vụ nền theo hạn chế của hệ điều hành.

Hãy chọn các tiêu chí quan trọng nhất cho từng sản phẩm, đề xuất hướng công nghệ để **đem đi kiểm chứng** và nêu lý do kết luận có thể thay đổi khi năng lực đội khác nhau.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** React Native có thể trở nên hấp dẫn về kỹ năng sẵn có nhưng vẫn phải kiểm tra native module cho camera, quyền và vòng đời, tính an toàn của hàng đợi offline, giới hạn chạy nền, khả năng bảo trì của thư viện và năng lực phát hành iOS. Một PoC tốt phải chạy trên hai thiết bị thật, đo khối lượng native code phải viết và xác minh không mất dữ liệu khi ứng dụng bị gián đoạn.

**Bài 2.** Chi phí KMP mới:

\[
E = 14 + 1{,}5 + 24 \times 0{,}65 + 2 \times 1 = 33{,}1\ \text{người-tháng}.
\]

Số tiền tương ứng: \(33{,}1 \times 60 = 1.986\) triệu đồng. Theo bảng gốc, KMP mới thấp hơn native **6 triệu đồng** và Flutter **102 triệu đồng**. Chênh lệch với native rất nhỏ so với độ bất định của các giả định; vẫn phải xét API bắt buộc, năng lực đội, rủi ro và kiểm thử.

**Bài 3.** A nên ưu tiên thời gian thử nghiệm và năng lực làm UI của đội; Flutter hoặc React Native có thể đáng thử nếu tích hợp nền tảng đơn giản. B nên ưu tiên API phần cứng, đội duy trì dài hạn, tương thích hệ điều hành, kiểm thử thiết bị và kế hoạch thay SDK; native hoặc kiến trúc chia sẻ logic có adapter native là ứng viên đáng kiểm chứng. Không có lựa chọn mặc định khi chưa biết năng lực cụ thể và kết quả PoC.

</details>

## Kết luận

Lựa chọn công nghệ di động cần cân bằng **năng lực đội ngũ, chi phí sở hữu và vòng đời sản phẩm**. Đối với Android/iOS, bất kỳ hướng native hoặc đa nền tảng nào cũng phải đáp ứng hợp đồng với SDK, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và phát hành. Cách ra quyết định đáng tin cậy là xác nhận điều kiện bắt buộc, tính TCO theo cùng giả định, thử các chức năng khó trên thiết bị thật và ghi rõ thời điểm đánh giá lại khi sản phẩm phát triển.
