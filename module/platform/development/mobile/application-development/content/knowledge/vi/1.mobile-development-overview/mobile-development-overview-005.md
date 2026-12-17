# Chu trình thiết kế, phát triển, kiểm thử và phát hành ứng dụng di động

## Mục tiêu và phạm vi

Một ứng dụng di động không hoàn thành khi lập trình viên viết xong màn hình hoặc khi dự án biên dịch thành công. Sản phẩm chỉ thực sự đến tay người dùng khi nhu cầu được xác định đúng, trải nghiệm sử dụng phù hợp thiết bị, dữ liệu hoạt động an toàn, các trường hợp lỗi được kiểm thử, bản dựng được ký và phân phối qua kênh phù hợp, rồi tiếp tục được theo dõi sau phát hành.

Bài học thuộc chương **Tổng quan di động**, trong phạm vi **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên **Android và iOS**; sử dụng SDK gốc; xử lý vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời đánh giá khi nào nên dùng giải pháp đa nền tảng.

Sau bài học, người học có thể:

- Mô tả các giai đoạn của chu trình phát triển ứng dụng di động và sản phẩm bàn giao tại mỗi giai đoạn.
- Chuyển nhu cầu người dùng thành luồng tương tác, yêu cầu kỹ thuật và tiêu chí chấp nhận có thể kiểm chứng.
- Nhận diện những quyết định đặc thù của Android/iOS: vòng đời, thiết bị, mạng không ổn định, quyền truy cập, dữ liệu cục bộ và giới hạn thực thi nền.
- Lập kế hoạch kiểm thử nhiều tầng, xây dựng quy trình phát hành có kiểm soát và vận hành sau khi lên cửa hàng ứng dụng.
- Phân biệt tiêu chí chọn SDK gốc với framework đa nền tảng dựa trên yêu cầu thực tế.

## 1. Bức tranh toàn cảnh: một vòng lặp, không phải đường thẳng

Các bước thường xuất hiện theo thứ tự từ ý tưởng đến phát hành, nhưng kết quả kiểm thử và dữ liệu vận hành có thể buộc nhóm quay lại thiết kế hoặc thay đổi phạm vi.

```mermaid
flowchart TD
    A["Khám phá nhu cầu và xác định yêu cầu"] --> B["Thiết kế trải nghiệm và kiến trúc"]
    B --> C["Lập kế hoạch và dựng nền tảng kỹ thuật"]
    C --> D["Phát triển theo lát cắt tính năng"]
    D --> E["Kiểm thử chức năng và chất lượng"]
    E --> F{"Đạt tiêu chí phát hành?"}
    F -- "Chưa" --> D
    F -- "Đạt" --> G["Ký, phân phối thử và phát hành"]
    G --> H["Giám sát, hỗ trợ và cải tiến"]
    H --> A
    H --> D
```

| Giai đoạn | Câu hỏi cần trả lời | Kết quả có thể kiểm tra |
|---|---|---|
| Khám phá | Ai gặp vấn đề gì? Thành công được đo bằng gì? | Phạm vi, chân dung người dùng, kịch bản, chỉ số và tiêu chí chấp nhận |
| Thiết kế | Người dùng thao tác ra sao? Dữ liệu và hệ thống phối hợp thế nào? | Luồng màn hình, nguyên mẫu, kiến trúc, hợp đồng API và quyết định công nghệ |
| Chuẩn bị triển khai | Nhóm sẽ phát triển, tích hợp và giao bản thử như thế nào? | Backlog, môi trường, quy ước mã nguồn, quy trình CI |
| Phát triển | Từng chức năng xử lý trường hợp bình thường lẫn lỗi ra sao? | Mã nguồn, kiểm thử tự động, bản dựng nội bộ, tài liệu thay đổi |
| Kiểm thử | Ứng dụng có đúng, ổn định, an toàn và dễ dùng trên thiết bị mục tiêu? | Kết quả kiểm thử, danh sách lỗi, báo cáo rủi ro, quyết định đạt/chưa đạt |
| Phát hành | Bản dựng nào được cung cấp cho ai và bằng cách nào? | Gói đã ký, metadata cửa hàng, bản thử, kế hoạch triển khai và xử lý sự cố |
| Vận hành | Người dùng thật gặp vấn đề gì và cần cải tiến gì? | Chỉ số chất lượng, phản hồi, sự cố và backlog cho vòng phát triển tiếp theo |

Trong nhóm dùng Agile, một *lát cắt tính năng* (vertical slice) thường đi qua thiết kế, phát triển và kiểm thử nhiều lần trong một đợt ngắn. Tuy nhiên, những việc như bảo mật, khả năng truy cập, kiểm soát phiên bản và quan sát lỗi cần được thực hiện xuyên suốt, không để dồn về cuối dự án.

## 2. Khám phá vấn đề và đặc tả yêu cầu

### 2.1. Xác định người dùng, bối cảnh và giới hạn

Ứng dụng di động chịu ảnh hưởng trực tiếp từ ngữ cảnh sử dụng: màn hình nhỏ, thao tác chạm, có thể bị gián đoạn bất cứ lúc nào, mạng mất kết nối và pin hạn chế. Vì vậy, câu hỏi "ứng dụng làm gì?" cần được bổ sung bằng "ứng dụng hoạt động trong hoàn cảnh nào?".

Ví dụ xuyên suốt bài học là **Việc Hôm Nay**, ứng dụng quản lý công việc cá nhân trên Android và iOS. Người dùng có thể tạo và đánh dấu hoàn thành công việc khi không có mạng; khi đăng nhập và kết nối trở lại, dữ liệu sẽ được đồng bộ. Ứng dụng có chức năng nhắc việc nếu người dùng cho phép thông báo.

Khảo sát ban đầu cần làm rõ:

1. **Nhóm người dùng:** họ dùng thiết bị và phiên bản hệ điều hành nào; có thường xuyên mất kết nối không?
2. **Nhiệm vụ cốt lõi:** tạo việc, sửa việc, xem danh sách, hoàn thành, đồng bộ và nhận nhắc việc.
3. **Ràng buộc:** nền tảng được hỗ trợ, khả năng truy cập, dữ liệu cá nhân, nhân lực, thời hạn và ngân sách.
4. **Giới hạn phiên bản đầu:** chức năng nào bắt buộc; chức năng nào có thể hoãn để tránh tăng rủi ro?
5. **Kết quả mong đợi:** người dùng hoàn thành nhiệm vụ nhanh hơn, dữ liệu không bị mất, ứng dụng không gây khó chịu bởi thông báo hoặc lỗi lặp.

Đừng xem một chỉ số như số lượt cài đặt là thước đo duy nhất. Tỷ lệ người dùng tạo được công việc đầu tiên, tỷ lệ đồng bộ thành công và mức độ ổn định của phiên sử dụng phản ánh giá trị thực tế rõ hơn.

### 2.2. Viết yêu cầu có thể kiểm thử

Một *user story* mô tả nhu cầu theo góc nhìn người dùng: "Là người thường làm việc khi di chuyển, tôi muốn thêm công việc khi mất mạng để không bỏ sót ý tưởng". Story cần đi kèm điều kiện chấp nhận cụ thể; câu "ứng dụng phải mượt và ổn định" chưa đủ để kiểm chứng.

Ví dụ:

| Mã | Yêu cầu | Tiêu chí chấp nhận |
|---|---|---|
| F-01 | Thêm công việc ngoại tuyến | Khi bật chế độ máy bay, tạo công việc thành công; danh sách cập nhật ngay; sau khi đóng rồi mở lại ứng dụng, công việc vẫn còn |
| F-02 | Đồng bộ khi có mạng | Khi kết nối trở lại và ứng dụng có cơ hội đồng bộ, công việc được gửi lên máy chủ; thử gửi lại cùng một thao tác không tạo bản ghi trùng |
| F-03 | Nhắc việc có kiểm soát | Chỉ yêu cầu quyền thông báo khi người dùng bật nhắc việc; nếu từ chối quyền, các chức năng quản lý công việc vẫn dùng được |
| F-04 | Bảo vệ phiên đăng nhập | Token được lưu bằng cơ chế lưu trữ bảo mật của nền tảng; đăng xuất không để người dùng kế tiếp xem dữ liệu tài khoản trước |
| Q-01 | Khả năng sử dụng | Có trạng thái tải, trống, lỗi và ngoại tuyến; người dùng biết công việc nào chưa đồng bộ |

Yêu cầu **chức năng** mô tả hành vi cần có. Yêu cầu **phi chức năng** mô tả tính chất như hiệu năng, tính sẵn sàng, bảo mật, khả năng truy cập và mức tiêu thụ tài nguyên. Mỗi yêu cầu nên có cách đo, môi trường đo và ngưỡng chấp nhận do dự án thống nhất; một con số hiệu năng cho mọi thiết bị là không thực tế.

Nên lập bảng truy vết đơn giản: **yêu cầu → màn hình/API → trường hợp kiểm thử → kết quả**. Khi thay đổi yêu cầu, bảng này giúp phát hiện màn hình hoặc bài kiểm thử bị bỏ sót.

## 3. Thiết kế trải nghiệm: đi từ luồng người dùng đến trạng thái thực tế

### 3.1. Dựng luồng thao tác trước khi vẽ giao diện chi tiết

Với Việc Hôm Nay, luồng chính là:

```text
Mở ứng dụng
  -> Xem danh sách hoặc trạng thái trống
  -> Chạm "Thêm việc"
  -> Nhập tiêu đề và hạn hoàn thành
  -> Lưu vào thiết bị
  -> Thấy việc mới ngay, kèm trạng thái đồng bộ
  -> Nếu có mạng: đồng bộ khi phù hợp
  -> Nếu mất mạng: giữ việc, đồng bộ vào lần sau
```

Luồng phụ và ngoại lệ cũng quan trọng: người dùng nhấn Lưu hai lần, tiêu đề bỏ trống, từ chối thông báo, mạng mất trong lúc gửi, ứng dụng bị hệ điều hành kết thúc hoặc một công việc được sửa trên hai thiết bị.

Một thiết kế màn hình nên chỉ rõ ít nhất các trạng thái **đang tải**, **có dữ liệu**, **trống**, **lỗi có thể thử lại**, **ngoại tuyến** và **đồng bộ có xung đột** nếu sản phẩm có cơ chế đồng bộ. Thông báo lỗi cần đề xuất hành động thực tế, chẳng hạn "Chưa thể đồng bộ, dữ liệu đã lưu trên thiết bị".

### 3.2. Tôn trọng quy ước nền tảng

Android và iOS cùng có khái niệm màn hình, điều hướng và thông báo nhưng khác nhau về cử chỉ điều hướng, mô hình cấp quyền, quy tắc chạy nền, kiểu điều khiển hệ thống và hành vi khi quay lại ứng dụng. Cần kiểm tra thiết kế trên cả hai, thay vì mặc định một giao diện áp dụng nguyên vẹn cho mọi hệ điều hành.

- **Bố cục:** đáp ứng màn hình nhỏ, lớn, xoay ngang, vùng an toàn, bàn phím ảo và cỡ chữ động.
- **Khả năng truy cập:** nhãn cho phần tử tương tác, thứ tự đọc hợp lý, vùng chạm đủ lớn, độ tương phản thích hợp và không truyền tải ý nghĩa chỉ bằng màu sắc.
- **Phản hồi thao tác:** hiển thị tiến trình khi cần, chống bấm lặp, có cơ chế hủy hoặc thử lại phù hợp.
- **Quyền truy cập:** giải thích lợi ích trước thời điểm xin quyền; có đường đi khác khi quyền bị từ chối.
- **Quyền riêng tư:** chỉ yêu cầu dữ liệu và quyền thiết bị cần thiết cho tính năng đã cam kết.

Nguyên mẫu có thể ở mức phác thảo để thử luồng sớm. Nên kiểm thử mẫu với vài nhiệm vụ thật, ghi lại nơi người dùng lúng túng, rồi mới đầu tư chi tiết vào hình ảnh và hiệu ứng.

## 4. Thiết kế kỹ thuật và lựa chọn công nghệ

### 4.1. Chọn SDK gốc hay giải pháp đa nền tảng

Không có một lựa chọn đúng cho mọi sản phẩm. Quyết định nên dựa trên chức năng thiết bị, kinh nghiệm nhóm, mức độ chia sẻ mã cần thiết và chi phí bảo trì.

| Tiêu chí | Phát triển gốc Android và iOS | Phát triển đa nền tảng |
|---|---|---|
| Công cụ điển hình | Kotlin/Java với Android SDK; Swift với iOS SDK | Flutter, React Native hoặc hướng chia sẻ logic như Kotlin Multiplatform |
| Giao diện và API hệ thống | Trực tiếp dùng khả năng riêng của từng hệ điều hành | Tái sử dụng một phần mã; tính năng riêng có thể cần cầu nối hoặc module gốc |
| Tổ chức nhân sự | Thường cần năng lực chuyên sâu riêng từng nền tảng | Có thể chia sẻ logic và phần giao diện tùy công nghệ, nhưng vẫn cần kiến thức Android/iOS |
| Rủi ro tích hợp | Công việc trùng lặp giữa hai ứng dụng | Phụ thuộc mức hỗ trợ SDK/plugin và khả năng tương thích khi hệ điều hành thay đổi |
| Thường phù hợp | Tương tác chuyên sâu với thiết bị, giao diện đặc thù, yêu cầu tối ưu cao | Nghiệp vụ tương đồng trên hai nền tảng, ưu tiên tái sử dụng mã và nhóm có năng lực phù hợp |

Với Việc Hôm Nay, phần lớn nghiệp vụ là danh sách, biểu mẫu, dữ liệu và đồng bộ; một framework đa nền tảng **có thể** giúp tiết kiệm công sức. Nếu kế hoạch mở rộng đòi hỏi tích hợp hệ thống phức tạp hoặc tác vụ nền đặc biệt, nhóm cần làm nguyên mẫu kỹ thuật trên **cả Android lẫn iOS** trước khi chốt. Dùng đa nền tảng không loại bỏ trách nhiệm kiểm thử từng hệ điều hành.

### 4.2. Tách giao diện, nghiệp vụ và dữ liệu

Một cấu trúc tham khảo:

```mermaid
flowchart TB
    UI["UI / trạng thái màn hình"] --> VM["Điều phối trạng thái, ViewModel hoặc tương đương"]
    VM --> DOMAIN["Nghiệp vụ: kiểm tra, tạo, sửa, hoàn thành việc"]
    DOMAIN --> REPO["Repository: hợp nhất dữ liệu và đồng bộ"]
    REPO --> LOCAL["Cơ sở dữ liệu trên thiết bị"]
    REPO --> REMOTE["API máy chủ"]
    REPO --> QUEUE["Hàng đợi thay đổi chưa đồng bộ"]
```

**UI** chỉ hiển thị trạng thái và gửi ý định người dùng. **Tầng nghiệp vụ** kiểm soát quy tắc như tiêu đề không được rỗng. **Repository** che giấu việc đọc từ bộ nhớ cục bộ hay máy chủ. Cách tách này giúp kiểm thử phần logic mà không cần mở màn hình thật và giúp thay đổi backend mà ít ảnh hưởng UI.

Các lựa chọn phổ biến gồm Room/SQLite trên Android, SwiftData/Core Data/SQLite trên iOS hoặc lớp cơ sở dữ liệu được framework hỗ trợ. Không nên chọn công nghệ chỉ theo tên thư viện; cần xét khối lượng dữ liệu, migration, mã hóa nếu cần, khả năng hoạt động ngoại tuyến và khả năng kiểm thử.

### 4.3. Thiết kế ngoại tuyến ngay từ đầu

Ứng dụng có ghi dữ liệu ngoại tuyến cần định nghĩa rõ **nguồn dữ liệu hiển thị**, **thời điểm ghi**, **cách chuyển thay đổi lên máy chủ** và **cách giải quyết xung đột**.

Một hướng *local-first* thường thực hiện:

1. Người dùng tạo công việc; ứng dụng ghi dữ liệu vào cơ sở dữ liệu cục bộ trong một giao dịch.
2. Cùng giao dịch đó, ứng dụng lưu một thao tác vào hàng đợi đồng bộ (*outbox*) với mã thao tác duy nhất.
3. UI quan sát dữ liệu cục bộ nên hiển thị công việc ngay, kể cả không có mạng.
4. Khi có kết nối **và có cơ hội chạy**, bộ đồng bộ gửi các thao tác còn chờ.
5. Máy chủ xử lý lặp an toàn theo mã thao tác, trả kết quả hoặc báo xung đột.
6. Ứng dụng xác nhận thao tác đã đồng bộ hoặc lưu trạng thái lỗi để thử lại có kiểm soát.

```text
Người dùng bấm "Lưu"
  -> transaction {
       upsert(localTask)
       enqueue(operationId, taskId, expectedVersion, payload)
     }
  -> UI đọc dữ liệu cục bộ và hiển thị ngay

Khi mạng sẵn sàng và hệ điều hành cho phép chạy:
  -> gửi operationId + expectedVersion + payload
  -> nếu thành công: đánh dấu thao tác hoàn tất
  -> nếu lỗi mạng tạm thời: giữ hàng đợi, thử lại có giới hạn
  -> nếu xung đột phiên bản: lưu trạng thái xung đột để xử lý
```

Đây là **giả mã thiết kế**, không phải mã gọi trực tiếp một thư viện. Việc ghi nội dung và thao tác chờ trong **cùng giao dịch** tránh trường hợp UI đã có dữ liệu nhưng hàng đợi đồng bộ bị bỏ sót sau khi ứng dụng bị kết thúc. Máy chủ phải hỗ trợ thao tác lặp an toàn (*idempotency*), vì mạng có thể ngắt sau khi máy chủ đã xử lý nhưng trước khi thiết bị nhận phản hồi.

Xung đột không nên mặc định giải bằng "lần ghi cuối thắng" khi dữ liệu quan trọng. Có thể dùng phiên bản bản ghi và cho người dùng chọn dữ liệu, hoặc đặt quy tắc hợp nhất riêng từng trường. Xóa bản ghi cũng cần chiến lược đồng bộ, chẳng hạn đánh dấu xóa tạm (*tombstone*), để dữ liệu cũ không xuất hiện lại trên thiết bị khác.

### 4.4. Vòng đời, quyền truy cập và tác vụ nền

Trên thiết bị di động, ứng dụng có thể chuyển giữa trạng thái đang hoạt động, nền và bị kết thúc bởi người dùng hoặc hệ điều hành. **Không được giả định tiến trình luôn tồn tại** hay tác vụ nền sẽ chạy đúng vào một thời điểm cố định.

| Vấn đề | Android | iOS | Nguyên tắc chung |
|---|---|---|---|
| Vòng đời giao diện | Activity/Fragment và lifecycle liên quan; trạng thái tiến trình có thể thay đổi | Cảnh ứng dụng, trạng thái active/inactive/background và vòng đời tương ứng | Lưu trạng thái quan trọng bền vững, khôi phục màn hình và tránh phụ thuộc vào bộ nhớ tạm |
| Công việc nền có thể trì hoãn | WorkManager thường phù hợp với công việc bền vững có điều kiện | BGTaskScheduler và các cơ chế nền được hệ thống cho phép | Lập lịch theo điều kiện; chấp nhận trì hoãn, hủy và chạy lại |
| Thông báo | Quyền thông báo phụ thuộc phiên bản Android và tính năng | Cần xin quyền thông báo theo cơ chế iOS | Xin quyền lúc người dùng hiểu lợi ích; thiết kế cho trường hợp bị từ chối |
| Lưu bí mật | Android Keystore và các API lưu trữ an toàn phù hợp | Keychain | Không lưu token trong mã nguồn hoặc tệp văn bản thông thường |
| Kết nối mạng | Trạng thái mạng có thể đổi ngay giữa yêu cầu | Tình trạng tương tự | Xử lý timeout, lỗi tạm thời, thử lại và truy cập ngoại tuyến |

**Ví dụ:** khi người dùng thêm công việc rồi lập tức chuyển sang ứng dụng khác, dữ liệu đã ghi cục bộ phải tồn tại. Android có thể lên lịch đồng bộ bằng WorkManager với ràng buộc có mạng; iOS dùng cơ chế tác vụ nền tương ứng nếu thỏa điều kiện. Ở cả hai nền tảng, lần ứng dụng trở lại foreground là dịp thích hợp để kiểm tra và đồng bộ tiếp. Không dùng lời hứa "sẽ đồng bộ đúng sau 30 giây" nếu thời điểm chạy phụ thuộc hệ điều hành.

Quyền truy cập không phải tập ô cần bật ngay khi khởi động. Hãy áp dụng nguyên tắc **ít quyền nhất**: tính năng nhắc việc có thể cần quyền thông báo, nhưng tạo danh sách công việc thì không cần truy cập danh bạ, vị trí hoặc ảnh. Nếu cần truy cập ảnh hoặc camera trong phiên bản sau, hãy giải thích tình huống sử dụng và kiểm thử cả trường hợp người dùng chỉ cấp quyền giới hạn hoặc thu hồi quyền.

## 5. Lập kế hoạch và thiết lập quy trình phát triển

### 5.1. Chia sản phẩm thành lát cắt hoàn chỉnh

Thay vì lập trình toàn bộ giao diện rồi mới xây tầng dữ liệu, nhóm có thể hoàn thiện lần lượt:

1. **Lát cắt 1:** xem danh sách và tạo việc chỉ lưu cục bộ, có kiểm thử khởi động lại.
2. **Lát cắt 2:** sửa, hoàn thành, xóa việc; kiểm tra migration dữ liệu.
3. **Lát cắt 3:** đăng nhập, API và hàng đợi đồng bộ; kiểm thử mất mạng và gửi lại.
4. **Lát cắt 4:** nhắc việc và quy trình xin quyền phù hợp.
5. **Lát cắt 5:** cải thiện khả năng truy cập, hiệu năng, quan sát lỗi và phát hành thử.

Mỗi lát cắt phải có định nghĩa hoàn thành (*Definition of Done*): mã được xem xét, build thành công trên nền tảng liên quan, tiêu chí chấp nhận được kiểm thử, lỗi nghiêm trọng được xử lý và tài liệu cần thiết được cập nhật.

### 5.2. Môi trường, mã nguồn và tích hợp liên tục

Thiết lập tối thiểu:

- **Quản lý mã nguồn:** nhánh có mục đích rõ ràng, thay đổi nhỏ để dễ xem xét, quy ước commit và pull request.
- **Môi trường:** phân biệt phát triển, kiểm thử và production; cấu hình API và khóa theo môi trường; không đưa bí mật vào repository.
- **Chất lượng tự động:** kiểm tra định dạng/tĩnh, unit test, build Android và iOS, kiểm tra phụ thuộc nếu có trong hạ tầng.
- **Quản lý phiên bản dữ liệu:** migration cơ sở dữ liệu và tương thích API với ứng dụng đã phát hành trước đó.
- **Thông tin bản dựng:** mã commit, số phiên bản, cấu hình, môi trường và kết quả kiểm thử phải truy vết được.

Quy trình CI điển hình:

```text
Mở pull request
  -> kiểm tra tĩnh + unit test
  -> build các nền tảng bị ảnh hưởng
  -> review và tích hợp
  -> tạo bản dựng nội bộ có thể truy vết
  -> kiểm thử thiết bị, hồi quy và chấp nhận
  -> phê duyệt ứng viên phát hành
```

CI nhanh có thể chạy sau từng thay đổi; các kiểm thử tốn thời gian trên nhiều thiết bị được lên lịch hợp lý hoặc thực hiện trước phát hành. Không nên thay thế hoàn toàn kiểm thử thiết bị thật bằng giả lập.

## 6. Triển khai chức năng theo hợp đồng rõ ràng

### 6.1. Bắt đầu bằng dữ liệu và hành vi

Với chức năng "Tạo việc", xác định một bản ghi tối thiểu:

| Trường | Vai trò | Lưu ý |
|---|---|---|
| `id` | Định danh duy nhất cho công việc | Có thể tạo cục bộ; cần tương thích khi đồng bộ |
| `title` | Nội dung công việc | Kiểm tra độ dài và khoảng trắng |
| `dueAt` | Hạn nếu người dùng chọn | Lưu thời điểm nhất quán; định dạng hiển thị theo múi giờ |
| `completed` | Trạng thái hoàn thành | Cần quy tắc cập nhật khi nhiều thiết bị cùng sửa |
| `version` | Phiên bản dữ liệu phía máy chủ | Hỗ trợ phát hiện xung đột |
| `syncState` | Trạng thái cục bộ, đang chờ hoặc lỗi | Chỉ phục vụ quản lý đồng bộ ở thiết bị |

Hợp đồng API cần làm rõ cách xác thực, mã lỗi, định dạng thời gian, hỗ trợ gửi lại thao tác, phân trang nếu có, phiên bản và xử lý xung đột. Ví dụ, một phản hồi lỗi mạng tạm thời khác hẳn dữ liệu bị từ chối vì vi phạm quy tắc nghiệp vụ; hai trường hợp phải dẫn đến hành động UI khác nhau.

### 6.2. Xử lý trạng thái giao diện và lỗi một cách chủ động

Khi người dùng bấm Lưu:

1. Kiểm tra dữ liệu nhập tại giao diện để phản hồi nhanh, đồng thời vẫn kiểm tra tại tầng nghiệp vụ.
2. Vô hiệu hóa thao tác trùng khi cần.
3. Lưu thay đổi cục bộ và cập nhật UI theo kết quả thực.
4. Nếu lưu cục bộ thất bại, hiển thị lỗi và cho phép thử lại; không báo "đã lưu" sai.
5. Nếu lưu cục bộ thành công nhưng chưa lên máy chủ, hiển thị trạng thái "chờ đồng bộ" phù hợp.

Trong môi trường Android, trạng thái màn hình thường được quan sát qua cơ chế trạng thái có nhận biết vòng đời; ở iOS cần bảo đảm tương tự theo mô hình SwiftUI/UIKit. Khi người dùng xoay màn hình, chuyển ứng dụng hoặc tiến trình bị thu hồi, dữ liệu quan trọng phải được khôi phục từ nguồn bền vững; **không** dựa vào việc giữ biến trong bộ nhớ.

### 6.3. Các quy tắc chất lượng cần áp dụng trong lúc viết mã

- **Bảo mật:** yêu cầu mạng qua kết nối được bảo vệ, kiểm tra xác thực/phân quyền ở máy chủ, giữ token trong kho an toàn, không ghi mật khẩu hoặc dữ liệu nhạy cảm vào log.
- **Hiệu năng:** tránh thao tác dữ liệu lớn trên luồng giao diện, tải danh sách có phân trang khi cần, đo thời gian mở màn hình và mức sử dụng bộ nhớ trên thiết bị mục tiêu.
- **Pin và mạng:** gom yêu cầu hợp lý, dùng bộ nhớ đệm có quy tắc, thử lại với độ trễ tăng dần; không chạy vòng lặp đồng bộ liên tục.
- **Dữ liệu:** xử lý migration khi thay đổi schema; kiểm thử nâng cấp từ phiên bản cũ có dữ liệu thật.
- **Quan sát:** ghi nhận lỗi theo ngữ cảnh đủ để chẩn đoán nhưng không thu thập quá mức thông tin cá nhân.

## 7. Kiểm thử: xác minh hành vi, chất lượng và các tình huống bị gián đoạn

### 7.1. Những tầng kiểm thử bổ trợ nhau

| Tầng | Trả lời câu hỏi | Ví dụ cho Việc Hôm Nay |
|---|---|---|
| Unit test | Quy tắc nhỏ có đúng trong trường hợp biên? | Tiêu đề rỗng bị từ chối; phép hợp nhất và phát hiện xung đột phiên bản |
| Component/UI test | Màn hình phản ứng đúng với trạng thái và thao tác? | Lưu việc mới, lỗi lưu, màn hình trống, điều hướng trở lại |
| Integration/contract test | Các thành phần giao tiếp đúng theo hợp đồng? | Repository + database; ứng dụng + API; xử lý mã lỗi, gửi lại cùng `operationId` |
| End-to-end test | Người dùng hoàn thành luồng thực tế được không? | Tạo việc ngoại tuyến → đóng/mở ứng dụng → kết nối lại → thấy việc trên thiết bị thứ hai |
| Kiểm thử phi chức năng | Ứng dụng có đủ an toàn, nhanh, dễ dùng và ổn định? | Khởi động lạnh, danh sách dài, máy yếu, quyền bị từ chối, trợ năng và tiêu thụ pin |

Tăng số lượng bài kiểm thử tự động không có nghĩa là có thể bỏ kiểm thử thủ công. Cử chỉ, bàn phím, thông báo, thiết bị thật, chất lượng mạng, bố cục và tương tác trợ năng thường cần được quan sát trực tiếp.

### 7.2. Lập ma trận thiết bị và điều kiện sử dụng

Không thể kiểm tra mọi tổ hợp điện thoại và hệ điều hành. Hãy ưu tiên theo mức phổ biến của người dùng, mức thay đổi hành vi hệ thống và mức rủi ro của tính năng.

| Chiều kiểm thử | Tổ hợp có ích |
|---|---|
| Nền tảng | Android và iOS trên các phiên bản hệ điều hành mà sản phẩm tuyên bố hỗ trợ |
| Thiết bị | Thiết bị cấu hình vừa/thấp, màn hình nhỏ/lớn; máy thật và giả lập/mô phỏng |
| Mạng | Wi-Fi ổn định, mạng chậm, ngoại tuyến, chuyển mạng giữa lúc đồng bộ |
| Quyền | Chưa hỏi, đã cấp, từ chối, thu hồi sau khi cấp |
| Vòng đời | Chuyển sang nền, quay lại, xoay màn hình nếu hỗ trợ, khởi động lại, tiến trình bị hệ thống thu hồi |
| Dữ liệu | Mới cài, nhiều bản ghi, dữ liệu cũ được nâng cấp, tài khoản có dữ liệu xung đột |
| Ngôn ngữ và giao diện | Cỡ chữ lớn, trình đọc màn hình, định dạng ngày/giờ, múi giờ, chế độ sáng/tối nếu được hỗ trợ |

Các ca có giá trị cao cho ví dụ:

**Ca A — Mất mạng khi tạo việc.** Bật chế độ máy bay, tạo một việc, thoát hẳn rồi mở lại. Kỳ vọng: việc vẫn tồn tại; UI báo trạng thái chờ; không hiện lỗi "mất dữ liệu".

**Ca B — Phản hồi bị mất sau khi máy chủ đã ghi.** Máy chủ xử lý yêu cầu nhưng thiết bị không nhận phản hồi; lần đồng bộ sau gửi lại cùng mã thao tác. Kỳ vọng: máy chủ không tạo việc trùng và thiết bị cuối cùng nhận được trạng thái thành công.

**Ca C — Xung đột hai thiết bị.** Thiết bị A và B cùng sửa một việc từ phiên bản cũ; A đồng bộ trước. Kỳ vọng: B phát hiện khác biệt và áp dụng chính sách xử lý đã công bố, không âm thầm xóa thay đổi ngoài ý muốn.

**Ca D — Thu hồi quyền thông báo.** Bật nhắc việc rồi thu hồi quyền trong cài đặt hệ thống. Kỳ vọng: ứng dụng không lỗi, hiển thị trạng thái thích hợp và các chức năng khác tiếp tục hoạt động.

**Ca E — Nâng cấp ứng dụng.** Cài bản cũ chứa dữ liệu rồi nâng cấp lên bản ứng viên phát hành. Kỳ vọng: migration hoàn thành, dữ liệu được bảo toàn và màn hình tiếp tục sử dụng được.

Với đồng bộ, bài kiểm thử cần phân biệt **gửi yêu cầu thành công** với **dữ liệu đã nhất quán trên các thiết bị**; hai mốc có thể cách nhau do mạng và lịch chạy nền.

### 7.3. Kiểm thử bảo mật, quyền riêng tư và chất lượng hệ thống

Đánh giá tối thiểu các trường hợp truy cập trái phép vào dữ liệu người khác, sử dụng token hết hạn, xác thực lại sau đăng xuất, dữ liệu nhạy cảm lộ qua log hoặc bản sao lưu, lưu trữ trên thiết bị mất an toàn, và yêu cầu quyền không phù hợp.

Đối với trải nghiệm, kiểm tra thời gian khởi động, độ trễ thao tác, cuộn danh sách dài, mức sử dụng bộ nhớ, tình trạng đóng bất thường và hành vi khi thiếu tài nguyên. Kết quả đo cần ghi rõ thiết bị, cấu hình, phiên bản ứng dụng và hoàn cảnh thử nghiệm để có thể so sánh.

Một lỗi có thể là **chặn phát hành** nếu gây mất dữ liệu, rò rỉ thông tin, thao tác chính không hoạt động hoặc ứng dụng liên tục đóng trên thiết bị được hỗ trợ. Các lỗi thẩm mỹ nhỏ hơn có thể được đưa vào backlog với mức ưu tiên và quyết định chấp nhận rủi ro có ghi nhận.

## 8. Chuẩn bị phát hành: từ bản dựng đến người dùng thật

### 8.1. Quản lý các kênh phát hành

Nhóm thường có ít nhất ba mức:

- **Development:** phục vụ lập trình và kiểm thử nhanh, có thể trỏ đến backend thử nghiệm.
- **Testing/Beta:** bản dựng gần production gửi cho QA hoặc nhóm người dùng thử được chọn.
- **Production:** bản phát hành chính thức, sử dụng cấu hình và dịch vụ đã được phê duyệt.

Các kênh có thể khác nhau về cấu hình, nhưng phải biết chính xác bản nào đã được kiểm thử. Tránh việc kiểm thử một gói rồi phát hành lại một gói khác có thay đổi chưa được xác nhận.

### 8.2. Ký bản dựng và đưa lên cửa hàng

**Android** thường đóng gói và ký bản phát hành theo quy trình Gradle/Android build, sử dụng định danh ứng dụng, mã phiên bản và cơ chế quản lý khóa ký thích hợp; phân phối và quản lý bản phát hành thông qua **Google Play Console** hoặc kênh được tổ chức cho phép.

**iOS** dùng hệ thống ký mã của Apple, định danh ứng dụng, các cấu hình quyền/capability cần thiết và quy trình lưu trữ/phân phối bản dựng; thử nghiệm qua **TestFlight** và phát hành trên **App Store Connect** khi phù hợp.

Ở cả hai nền tảng, việc phát hành thường gồm:

1. Chốt commit và số phiên bản; kiểm tra ứng dụng kết nối đúng môi trường production.
2. Tạo bản dựng phát hành, ký bằng thông tin được quản lý an toàn và lưu bằng chứng build.
3. Kiểm thử nhanh gói đã ký trên thiết bị thật: cài mới, nâng cấp, mở ứng dụng, tạo việc, xử lý lỗi mạng, đăng nhập nếu có.
4. Chuẩn bị tên, mô tả, ảnh chụp, phân loại, thông tin hỗ trợ, chính sách quyền riêng tư và phần khai báo dữ liệu/quyền theo yêu cầu hiện hành của cửa hàng.
5. Phân phối cho nhóm kiểm thử hoặc qua kênh beta; tổng hợp lỗi và quyết định ứng viên phát hành.
6. Gửi xét duyệt/phân phối production và theo dõi trạng thái; kiểm tra lại bản phát hành thực tế sau khi được cung cấp cho người dùng.

Quy định cửa hàng, yêu cầu SDK và chính sách khai báo có thể thay đổi. Trước **mỗi đợt phát hành**, người phụ trách phải đối chiếu hướng dẫn hiện hành của Google Play và Apple thay vì dựa cố định vào một tài liệu viết trước đó.

### 8.3. Checklist quyết định "được phát hành"

| Nhóm kiểm tra | Câu hỏi kiểm chứng |
|---|---|
| Phạm vi | Các tiêu chí chấp nhận quan trọng đã đạt và được truy vết tới kết quả kiểm thử? |
| Ổn định | Lỗi làm đóng ứng dụng hoặc mất dữ liệu đã được xử lý hoặc có quyết định chấp nhận rủi ro rõ ràng? |
| Nền tảng | Đã xác nhận trên Android/iOS và thiết bị, phiên bản hệ điều hành đã cam kết hỗ trợ? |
| Dữ liệu | Tình huống ngoại tuyến, đồng bộ, migration, đăng xuất và phục hồi sau gián đoạn đã được kiểm thử? |
| Bảo mật | Khóa ký và bí mật được bảo vệ; cấu hình production, quyền truy cập và khai báo dữ liệu chính xác? |
| Cửa hàng | Gói, phiên bản, ảnh, mô tả, thông tin hỗ trợ và nội dung bắt buộc đã sẵn sàng? |
| Vận hành | Có người theo dõi crash, phản hồi người dùng, tình trạng backend và kế hoạch xử lý sự cố? |

Không nên xem "build thành công" là đủ để ký duyệt. Quyết định phát hành cần một người có trách nhiệm được xác định và bằng chứng đạt các tiêu chí quan trọng.

### 8.4. Triển khai có kiểm soát và xử lý sự cố

Khi kênh phân phối hỗ trợ, có thể đưa bản mới đến một nhóm người dùng trước, quan sát lỗi rồi mở rộng phạm vi. Việc bật/tắt tính năng bằng cấu hình từ xa có thể giảm tác động của một số lỗi, nhưng không sửa được mọi lỗi trong mã ứng dụng.

Với ứng dụng đã cài trên thiết bị, **không thể giả định có thể lập tức quay về binary cũ cho toàn bộ người dùng**. Kế hoạch xử lý sự cố thường gồm tạm dừng mở rộng phát hành khi có thể, tắt tính năng rủi ro nếu đã thiết kế cơ chế phù hợp, sửa dịch vụ phía máy chủ nếu tương thích, và chuẩn bị bản ứng dụng vá lỗi. Phải tính đến người dùng còn sử dụng các phiên bản cũ khi backend thay đổi.

## 9. Vận hành sau phát hành và cải tiến sản phẩm

Phát hành là mốc bắt đầu quan sát sản phẩm trong điều kiện thực. Nhóm cần trả lời: ứng dụng có hoạt động ổn định không, luồng chính có hoàn thành không, lỗi xuất hiện ở phiên bản hay thiết bị nào, dữ liệu có được đồng bộ như mong đợi không?

| Tín hiệu | Ý nghĩa | Hành động khi bất thường |
|---|---|---|
| Crash và ANR/treo giao diện | Khả năng ổn định theo phiên bản, thiết bị và luồng sử dụng | Ưu tiên lỗi nghiêm trọng, tái hiện và chuẩn bị bản sửa |
| Tỷ lệ hoàn thành luồng chính | Người dùng có thêm và hoàn thành công việc được không | Điều tra UX, lỗi nghiệp vụ, API và quyền |
| Tỷ lệ/hàng đợi đồng bộ thất bại | Nguy cơ dữ liệu không nhất quán hoặc chậm xuất hiện trên thiết bị khác | Kiểm tra mã lỗi, cơ chế gửi lại, backend và lịch chạy nền |
| Thời gian khởi động và phản hồi | Cảm nhận tốc độ trên thiết bị mục tiêu | Đo theo phiên bản/thiết bị, tối ưu điểm nghẽn đã xác nhận |
| Phản hồi hỗ trợ và đánh giá | Những tình huống phòng thử nghiệm chưa bao quát | Phân loại vấn đề và bổ sung kiểm thử hồi quy |

Cần cân bằng giữa khả năng chẩn đoán và quyền riêng tư: chỉ thu thập tín hiệu cần thiết, hạn chế dữ liệu cá nhân trong log, kiểm soát truy cập vào hệ thống giám sát và tuân theo chính sách dữ liệu đã công bố.

Những phát hiện sau phát hành trở thành yêu cầu cho vòng tiếp theo. Ví dụ, nếu nhiều người dùng tạo công việc ngoại tuyến nhưng không hiểu biểu tượng "chờ đồng bộ", nhóm có thể cải thiện nội dung trạng thái và thử nghiệm UX, thay vì chỉ tăng số lần gọi API.

## 10. Tình huống xuyên suốt: bàn giao phiên bản 1.0 của Việc Hôm Nay

Giả sử nhóm có mục tiêu: **người dùng tạo và quản lý công việc ổn định trên Android và iOS; dữ liệu được lưu trên thiết bị và đồng bộ khi có điều kiện; nhắc việc là tùy chọn**. Các quyết định dưới đây cho thấy các giai đoạn liên kết với nhau thế nào.

| Mốc | Quyết định và kết quả cần bàn giao |
|---|---|
| Khám phá | Chọn ba thao tác cốt lõi: tạo, xem, hoàn thành; viết tiêu chí F-01 đến F-04; xác định tập thiết bị cần hỗ trợ |
| Thiết kế UX | Phác thảo danh sách, biểu mẫu tạo việc, trạng thái chờ đồng bộ; thử luồng trên màn hình nhỏ và với cỡ chữ lớn |
| Thiết kế kỹ thuật | Chọn kiến trúc UI → nghiệp vụ → repository → dữ liệu cục bộ/API; thống nhất `operationId`, `version` và cách xử lý xung đột |
| Phát triển | Hoàn thành lưu cục bộ trước; tích hợp API và outbox sau; thêm xin quyền nhắc việc tại thời điểm bật tính năng |
| Kiểm thử | Chạy unit/UI/integration test; xác nhận ca A–E trên thiết bị Android/iOS đã chọn |
| Beta | Cung cấp bản gần production cho người dùng thử; ghi nhận trường hợp bấm Lưu nhiều lần hoặc quay lại ứng dụng sau thời gian dài |
| Phát hành | Ký và phân phối ứng viên đã kiểm thử, hoàn tất metadata/quyền riêng tư; theo dõi triển khai |
| Vận hành | Theo dõi crash, tỷ lệ tạo việc thành công, hàng đợi đồng bộ và phản hồi; ưu tiên cải tiến tiếp theo |

**Tình huống phát hiện lỗi:** trong beta, người dùng bấm Lưu khi đang ngoại tuyến, thấy công việc xuất hiện rồi lập tức đóng ứng dụng. Khi mở lại, công việc mất. Kết quả này không chỉ là lỗi màn hình: nó chỉ ra rằng dữ liệu có thể mới được lưu trong bộ nhớ tạm hoặc thao tác ghi bền vững chưa kết thúc. Nhóm phải kiểm tra thứ tự ghi dữ liệu, bảo đảm thao tác lưu hoàn tất trước khi báo thành công, rồi bổ sung ca hồi quy "tạo ngoại tuyến → đóng/mở → dữ liệu còn nguyên". Nếu chỉ sửa thông báo UI, lỗi mất dữ liệu vẫn tồn tại.

**Tình huống phát hành:** bản mới gây lỗi đồng bộ trên một nhóm phiên bản hệ điều hành. Nhóm dùng thông tin bản dựng và log đã hạn chế dữ liệu cá nhân để khoanh vùng, tạm dừng mở rộng phân phối nếu có thể, giữ dữ liệu ngoại tuyến an toàn và phát hành bản vá sau khi kiểm thử lại các tình huống mất mạng, gửi lặp và migration. Kịch bản này cho thấy thiết kế ngoại tuyến, quan sát lỗi và quy trình phát hành là các phần của cùng một hệ thống.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ thiết kế luồng khi có mạng | Người dùng không rõ dữ liệu đã lưu hay chưa | Xác định trạng thái ngoại tuyến và nguyên tắc dữ liệu cục bộ từ đầu |
| Tự coi tác vụ nền là hẹn giờ chính xác | Đồng bộ/nhắc việc không diễn ra đúng thời điểm dự kiến | Hiểu giới hạn hệ điều hành, thiết kế cơ chế thử lại và phục hồi khi mở ứng dụng |
| Xin mọi quyền lúc khởi động | Người dùng từ chối, mất tin tưởng hoặc không dùng được tính năng chính | Xin từng quyền tại điểm cần thiết, xử lý từ chối và thu hồi |
| Chỉ thử trên một giả lập cấu hình mạnh | Bỏ sót lỗi bộ nhớ, bàn phím, hiệu năng và hành vi trên máy thật | Dùng ma trận thiết bị, thử điều kiện mạng và vòng đời |
| Chỉ kiểm thử khi hoàn tất lập trình | Phát hiện lỗi kiến trúc và dữ liệu quá muộn | Kiểm thử theo từng lát cắt, tự động hóa các quy tắc quan trọng |
| Ghi thành công trước khi lưu bền vững | Mất dữ liệu khi tiến trình bị kết thúc | Ghi transaction cục bộ và chỉ thông báo theo kết quả thực |
| Không kiểm tra nâng cấp/migration | Bản mới gây mất hoặc lỗi đọc dữ liệu người dùng cũ | Kiểm thử nâng cấp với cơ sở dữ liệu từ bản đã phát hành |
| Coi upload lên cửa hàng là kết thúc | Không phát hiện sớm sự cố của người dùng thật | Theo dõi chất lượng và có kế hoạch vá lỗi, hỗ trợ và cải tiến |

## 12. Ghi nhớ khi áp dụng vào dự án

Chu trình ứng dụng di động có một quan hệ nhân quả rất rõ: **yêu cầu quyết định thiết kế; thiết kế tạo ra ranh giới kỹ thuật; ranh giới kỹ thuật quyết định chiến lược kiểm thử; bằng chứng kiểm thử cho phép phát hành có trách nhiệm; dữ liệu vận hành quay lại điều chỉnh yêu cầu**.

Khi bắt đầu một tính năng mới, hãy tự lần theo chuỗi câu hỏi:

1. Người dùng cần hoàn thành việc gì, trong điều kiện nào, và ta sẽ biết là thành công bằng cách nào?
2. Những trạng thái nào phát sinh khi mất mạng, từ chối quyền, chuyển nền, khởi động lại hoặc dùng hai thiết bị?
3. Dữ liệu nào phải được lưu bền vững, bảo vệ hoặc đồng bộ; ai chịu trách nhiệm xử lý xung đột?
4. Bằng chứng kiểm thử nào đủ để xác nhận chức năng trên Android và iOS, gồm cả thiết bị thật?
5. Bản dựng nào sẽ được ký, phân phối thử, phát hành, giám sát và xử lý khi sự cố xảy ra?

Giải quyết năm câu hỏi đó từ sớm giúp một nhóm phát triển di động tiến từ "có tính năng chạy được" đến một sản phẩm có thể **duy trì, kiểm chứng và phát hành an toàn** qua nhiều phiên bản.
