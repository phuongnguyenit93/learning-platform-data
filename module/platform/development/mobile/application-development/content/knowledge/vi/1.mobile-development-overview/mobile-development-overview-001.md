# Đặc điểm của ứng dụng di động so với web và phần mềm máy tính

> **Chương:** Tổng quan di động  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ứng dụng di động, ứng dụng web và phần mềm máy tính theo môi trường chạy, cách tương tác, khả năng truy cập hệ điều hành và cách phân phối.
2. Giải thích vì sao thiết bị di động đòi hỏi thiết kế khác biệt về giao diện, hiệu năng, năng lượng, mạng và việc lưu trạng thái.
3. Mô tả tác động của vòng đời Android/iOS, quyền riêng tư, lưu trữ ngoại tuyến và giới hạn tác vụ nền đến thiết kế ứng dụng.
4. Chọn hướng triển khai phù hợp giữa ứng dụng gốc, đa nền tảng và web/PWA trong một tình huống cụ thể.
5. Xây dựng danh sách tình huống cần kiểm thử cho một ứng dụng di động thực tế.

## 1. Ba môi trường ứng dụng: khác nhau ở đâu?

**Ứng dụng di động (mobile application)** trong bài này là phần mềm được thiết kế để chạy trên điện thoại hoặc máy tính bảng, chủ yếu dưới Android/iOS. Ứng dụng có thể viết bằng SDK gốc, framework đa nền tảng hoặc kết hợp phần giao diện web với phần tích hợp hệ điều hành. Nhiều ứng dụng được cài lên thiết bị và có khả năng dùng API của hệ điều hành.

**Ứng dụng web** chạy trong trình duyệt, được truy cập bằng địa chỉ web. Giao diện thường sử dụng HTML, CSS, JavaScript và giao tiếp với dịch vụ máy chủ. Web có thể mở trên điện thoại hoặc máy tính; **mở một website bằng điện thoại không tự động biến website thành ứng dụng di động gốc**. Progressive Web App (PWA) có thể cài vào màn hình chính và dùng một số tính năng ngoại tuyến, thông báo hoặc phần cứng, tùy trình duyệt và hệ điều hành.

**Phần mềm máy tính (desktop application)** thường chạy trên Windows, macOS hoặc Linux, với môi trường sử dụng chủ đạo là màn hình lớn, bàn phím, chuột, nhiều cửa sổ và hệ thống tệp. Phần mềm desktop cũng có thể cần mạng, chạy trong môi trường hạn chế tài nguyên hoặc được xây dựng bằng công nghệ web.

Điểm mấu chốt: **đặc điểm của ứng dụng phụ thuộc vào môi trường thực thi, quyền được cấp và hành vi thực tế của nền tảng**, không chỉ phụ thuộc vào ngôn ngữ lập trình.

### Bảng so sánh tổng quan

| Tiêu chí | Ứng dụng di động Android/iOS | Ứng dụng web trong trình duyệt | Phần mềm máy tính |
|---|---|---|---|
| Cách sử dụng phổ biến | Chạm, vuốt, bàn phím ảo; phiên thao tác ngắn và hay bị ngắt | Tương tác qua trang web; thích ứng với màn hình và thiết bị | Chuột, bàn phím, phím tắt; có thể dùng nhiều cửa sổ |
| Truy cập hệ điều hành | SDK/API di động, tùy quyền và chính sách nền tảng | Web API, quyền trình duyệt và mức hỗ trợ trên từng hệ điều hành | API desktop, quyền của người dùng và cơ chế sandbox nếu có |
| Vòng đời tiến trình | Có thể bị đưa xuống nền, tạm dừng hoặc bị hệ điều hành kết thúc | Tab có thể bị đóng, ngưng hoạt động hoặc bị thu hồi tài nguyên | Thường hoạt động trong khi tiến trình còn chạy, nhưng vẫn có thể bị đóng/treo |
| Làm việc ngoại tuyến | Cơ sở dữ liệu, tệp và hàng đợi cục bộ; cần đồng bộ khi có mạng | Có thể dùng cache, Service Worker, IndexedDB nếu nền tảng hỗ trợ | Thường có quyền lưu tệp hoặc cơ sở dữ liệu cục bộ |
| Tác vụ nền | Bị giới hạn theo pin, quyền, trạng thái và chính sách Android/iOS | Hạn chế theo vòng đời tab, trình duyệt và API được hỗ trợ | Có thể chạy tiến trình/dịch vụ nền theo cơ chế hệ điều hành |
| Phân phối và cập nhật | Gói ký số; thường qua cửa hàng ứng dụng hoặc kênh được cho phép | Triển khai máy chủ; phiên bản web mới thường có sẵn khi truy cập | Gói cài đặt, cửa hàng ứng dụng hoặc cập nhật tự động |
| Rủi ro nổi bật | Mất mạng khi di chuyển, gián đoạn, pin yếu, phân mảnh thiết bị và phiên bản OS | Tương thích trình duyệt, bảo mật web và khả năng API không đồng nhất | Tương thích OS/thiết bị, quyền tệp, cài đặt và cập nhật |

Bảng phản ánh các đặc điểm **thường gặp**, không phải quy tắc tuyệt đối. Chẳng hạn, một ứng dụng desktop có thể chạy trong sandbox chặt chẽ, còn một PWA có thể hỗ trợ ngoại tuyến rất tốt.

## 2. Tính di động thay đổi cách thiết kế sản phẩm

Người dùng di động thường thao tác khi đang di chuyển, dùng một tay, phải nhìn ánh sáng ngoài trời, mất tập trung hoặc chỉ có vài chục giây để hoàn tất công việc. Điện thoại cũng có kích thước màn hình, tỷ lệ hiển thị, vùng an toàn và phương thức nhập khác nhau.

Vì vậy, một màn hình tốt trên desktop không nên chỉ được thu nhỏ để chạy trên điện thoại:

- **Ưu tiên tác vụ chính:** đưa hành động quan trọng lên vị trí dễ tìm; tránh buộc người dùng đi qua nhiều màn hình cho một thao tác lặp lại.
- **Thiết kế cho cảm ứng:** vùng chạm đủ lớn, có phản hồi khi chạm, tránh dựa hoàn toàn vào thao tác rê chuột (hover).
- **Tôn trọng bố cục hệ thống:** thanh trạng thái, vùng camera/khoét màn hình, khu vực thao tác điều hướng và bàn phím ảo có thể che nội dung.
- **Hỗ trợ khả năng tiếp cận:** nhãn có nghĩa cho trình đọc màn hình, tương phản đủ rõ, phóng to chữ, không dùng màu sắc làm dấu hiệu duy nhất.
- **Chịu được gián đoạn:** khi có cuộc gọi, người dùng khóa máy hoặc chuyển sang ứng dụng khác, công việc đang làm phải có cơ hội được tiếp tục.
- **Cung cấp trạng thái rõ ràng:** phân biệt dữ liệu đã lưu trên thiết bị, đang chờ đồng bộ và đã được máy chủ xác nhận.

**Ví dụ:** Trong ứng dụng giao hàng, nút “Đã giao” phải dễ chạm khi nhân viên đứng ngoài đường. Nếu mạng mất ngay sau khi chạm, ứng dụng cần cho biết bản ghi đã được lưu trên máy và còn chờ gửi lên máy chủ; không nên hiển thị “Đồng bộ thành công” khi chưa nhận được xác nhận.

## 3. Vòng đời ứng dụng: không thể giả định tiến trình luôn sống

Ứng dụng desktop thường có vòng đời tương đối dễ hình dung: người dùng mở ứng dụng, làm việc rồi đóng. Ứng dụng di động đối diện với nhiều thay đổi trạng thái hơn vì hệ điều hành cần tiết kiệm pin và bộ nhớ.

Ở **Android**, Activity có các trạng thái/vòng đời được phản ánh qua callback như onCreate, onStart, onResume, onPause, onStop và onDestroy. Đây là vòng đời của một thành phần giao diện, **không đồng nghĩa** với bảo đảm rằng mọi callback sẽ chạy trước khi cả tiến trình bị hệ điều hành thu hồi.

Ở **iOS**, ứng dụng hoặc scene có thể chuyển giữa các trạng thái hoạt động, không hoạt động và chạy nền; hệ điều hành có thể tạm ngưng rồi kết thúc tiến trình khi cần. Đối với dự án SwiftUI, việc theo dõi scene phase là một cách nhận biết những chuyển đổi liên quan.

### Sơ đồ tình huống

~~~mermaid
flowchart TD
    A["Người dùng mở ứng dụng"] --> B["Hiển thị và tương tác"]
    B --> C{"Điều gì xảy ra?"}
    C -->|"Chuyển ứng dụng / khóa màn hình"| D["Ứng dụng vào nền"]
    C -->|"Người dùng tiếp tục"| B
    D -->|"Được mở lại, tiến trình còn sống"| B
    D -->|"Hệ điều hành thu hồi tiến trình"| E["Tiến trình kết thúc"]
    E -->|"Mở lại"| F["Khôi phục từ dữ liệu đã lưu"]
    F --> B
~~~

Hệ quả thiết kế:

1. **Lưu dữ liệu có giá trị khi phát sinh thay đổi:** một biểu mẫu dài nên được lưu nháp khi người dùng chỉnh sửa hoặc tại các mốc phù hợp, thay vì chỉ chờ lúc ứng dụng thoát.
2. **Phân biệt trạng thái giao diện và dữ liệu nghiệp vụ:** ví dụ vị trí cuộn có thể khôi phục bằng state UI, nhưng đơn hàng đã xác nhận cần được lưu bền vững trong hệ thống dữ liệu.
3. **Không phụ thuộc vào callback kết thúc để hoàn tất thao tác quan trọng:** tiến trình có thể bị kết thúc đột ngột.
4. **Thiết kế khôi phục:** khi mở lại, ứng dụng đọc dữ liệu đã lưu, kiểm tra tác vụ còn dang dở và giải thích trạng thái cho người dùng.

Một ứng dụng chỉ chạy đúng trong điều kiện mở liên tục trên máy của lập trình viên vẫn có thể thất bại nghiêm trọng ngoài thực tế.

## 4. Tài nguyên thiết bị và chất lượng trải nghiệm

Điện thoại hiện đại có phần cứng mạnh, nhưng ứng dụng vẫn bị ràng buộc bởi **pin, nhiệt, bộ nhớ, dung lượng lưu trữ, dữ liệu di động và tình trạng kết nối**. Hiệu suất tối ưu không đơn thuần là chạy nhanh trên một thiết bị cao cấp.

### Bộ nhớ và xử lý

Tải hàng trăm ảnh độ phân giải lớn cùng lúc có thể gây thiếu bộ nhớ hoặc giật khi cuộn. Hướng xử lý là tải theo nhu cầu, thu nhỏ ảnh đúng kích thước hiển thị, phân trang, cache có giới hạn và giải phóng tài nguyên không còn cần thiết.

### Pin và tác vụ tính toán

Theo dõi GPS ở tần suất cao, bật camera liên tục, thực hiện nhiều yêu cầu mạng hoặc đánh thức CPU quá thường xuyên đều có thể tiêu tốn năng lượng. Chỉ thu thập vị trí với mức độ chính xác và tần suất tương xứng với chức năng; dừng công việc khi không còn cần thiết.

### Mạng không ổn định

Ứng dụng có thể đi từ Wi-Fi sang mạng di động, vào thang máy hoặc khu vực không sóng. Mỗi yêu cầu mạng nên có cơ chế timeout, xử lý lỗi, thông báo phù hợp và chiến lược thử lại có giới hạn. Với hành động tạo dữ liệu, cần tránh gửi lặp khiến máy chủ ghi nhận nhiều lần.

### Thước đo chất lượng nên theo dõi

- Thời gian khởi động và thời gian hiển thị màn hình có thể thao tác.
- Độ mượt khi cuộn/chuyển màn hình, tỷ lệ treo và crash.
- Dung lượng tải xuống, dữ liệu mạng tiêu thụ, tác động đến pin.
- Tỷ lệ hoàn thành tác vụ thực tế, tỷ lệ lỗi đồng bộ và khả năng phục hồi sau mất mạng.

Số liệu cần được kiểm tra trên **thiết bị thực**, nhiều cấu hình máy và tình trạng mạng khác nhau; trình giả lập không thay thế toàn bộ việc kiểm thử này.

## 5. Phần cứng, quyền truy cập và bảo mật dữ liệu

Một lợi thế của ứng dụng di động là có thể tích hợp camera, micro, GPS, cảm biến, sinh trắc học, Bluetooth, NFC hoặc thông báo đẩy thông qua API tương ứng. Tuy nhiên, **có API không có nghĩa ứng dụng mặc nhiên có quyền sử dụng**.

Quy trình chuẩn khi cần dữ liệu nhạy cảm là:

1. Giải thích ngắn gọn cho người dùng tính năng cần quyền và lý do.
2. Chỉ yêu cầu quyền khi thực sự cần cho tác vụ (cơ chế và thời điểm cụ thể tùy OS/API).
3. Xử lý các trường hợp được cấp, bị từ chối, bị thu hồi, chỉ cấp giới hạn hoặc chỉ cấp tạm thời.
4. Cung cấp cách tiếp tục hợp lý khi tính năng không bắt buộc quyền đó.

**Ví dụ:** Ứng dụng bảo trì cần chụp ảnh thiết bị. Hãy xin quyền camera tại lúc người dùng chọn “Chụp ảnh”. Nếu người dùng không cấp quyền, có thể cho nhập ghi chú hoặc chọn ảnh qua cơ chế chọn ảnh do hệ thống cung cấp, nếu yêu cầu sản phẩm cho phép. Không nên yêu cầu quyền truy cập toàn bộ thư viện ảnh khi chỉ cần chọn một ảnh.

Dữ liệu nhạy cảm đòi hỏi thêm nguyên tắc:

- **Tối thiểu hóa dữ liệu:** chỉ thu thập thông tin cần cho chức năng đã nêu.
- **Đúng nơi lưu:** thông tin xác thực, khóa và token nên sử dụng cơ chế lưu an toàn của nền tảng (như Android Keystore/giải pháp tích hợp phù hợp hoặc iOS Keychain); không đưa chúng vào log hay tệp cấu hình công khai.
- **Bảo vệ truyền dữ liệu:** dùng kết nối được mã hóa; kiểm tra xác thực và phân quyền ở máy chủ, không chỉ dựa trên giao diện.
- **Giới hạn quyền:** khi người dùng từ chối vị trí chính xác, cân nhắc vị trí gần đúng hoặc nhập địa chỉ thủ công nếu nghiệp vụ cho phép.
- **Tuân thủ nền tảng:** quyền, định danh quảng cáo, thu thập dữ liệu và chính sách cửa hàng ứng dụng có thể thay đổi theo phiên bản OS và thời điểm phát hành.

Ứng dụng web cũng có thể dùng camera, vị trí và các Web API khác khi được hỗ trợ; khác biệt nằm ở **phạm vi API và chính sách trình duyệt/hệ điều hành**, chứ không phải web tuyệt đối không truy cập được phần cứng.

## 6. Lưu trữ ngoại tuyến và đồng bộ: trọng tâm của ứng dụng di động thực tế

Một website thông tin đơn giản có thể chỉ cần tải nội dung khi có mạng. Ngược lại, nhiều ứng dụng di động cần cho phép người dùng tiếp tục thao tác khi kết nối chập chờn.

Cần phân biệt ba trạng thái dữ liệu:

| Trạng thái | Ý nghĩa với người dùng | Hành động của ứng dụng |
|---|---|---|
| Đã lưu trên thiết bị | Thao tác không mất khi ứng dụng bị đóng hoặc khởi động lại, trong giới hạn lưu trữ đã thiết kế | Ghi dữ liệu/tác vụ xuống bộ nhớ bền vững |
| Đang chờ đồng bộ | Máy chủ chưa xác nhận; dữ liệu có thể chưa hiển thị trên thiết bị khác | Xếp hàng và thử đồng bộ khi điều kiện cho phép |
| Đã đồng bộ | Máy chủ đã xác nhận kết quả tương ứng với tác vụ | Cập nhật trạng thái và thời điểm xác nhận |

**Không đánh đồng “đã lưu” với “đã đồng bộ”.** Đây là nguồn gây mất niềm tin rất phổ biến khi nhân viên làm việc ở vùng mạng yếu.

### Các thành phần chính

- **Lưu cục bộ:** dùng cơ sở dữ liệu phù hợp như SQLite, Room trên Android, Core Data/SwiftData trên iOS hoặc giải pháp tương thích trong framework đang dùng. Ảnh/tệp lớn thường cần lưu theo cơ chế quản lý tệp riêng, với metadata trong cơ sở dữ liệu.
- **Hàng đợi thao tác:** ghi nhận thao tác cần gửi lên máy chủ, cùng mã định danh duy nhất và trạng thái xử lý.
- **Đồng bộ có khả năng thử lại:** chỉ thử khi có mạng và điều kiện hệ điều hành cho phép; tăng khoảng nghỉ giữa các lần lỗi tạm thời, tránh vòng lặp hao pin.
- **Chống ghi trùng:** máy chủ nên hiểu mã thao tác (idempotency key) để việc gửi lại cùng một yêu cầu không vô tình tạo nhiều đơn hàng/bản ghi.
- **Xử lý xung đột:** hai thiết bị có thể sửa cùng dữ liệu. Cần quy tắc rõ ràng như lưu phiên bản, yêu cầu người dùng chọn, hoặc quy định trường nào do phía nào quản lý. Không mặc định “bản cập nhật sau cùng thắng” cho dữ liệu quan trọng.

~~~mermaid
flowchart TD
    A["Người dùng ghi nhận thao tác"] --> B["Lưu vào dữ liệu cục bộ và hàng đợi"]
    B --> C["Hiển thị: Đang chờ đồng bộ"]
    C --> D{"Có thể đồng bộ lúc này?"}
    D -->|"Chưa"| E["Giữ hàng đợi; chờ lần chạy phù hợp"]
    E --> D
    D -->|"Có"| F["Gửi thao tác kèm mã duy nhất"]
    F --> G{"Máy chủ trả kết quả"}
    G -->|"Đã xác nhận"| H["Đánh dấu: Đã đồng bộ"]
    G -->|"Lỗi tạm thời"| I["Ghi nhận lỗi, thử lại có giới hạn"]
    I --> E
    G -->|"Xung đột / lỗi nghiệp vụ"| J["Báo cần xử lý hoặc áp dụng quy tắc nghiệp vụ"]
    J --> K["Người dùng hoặc quy tắc giải quyết"]
    K --> B
~~~

### Ví dụ nghiệp vụ: nhân viên kiểm tra thiết bị

Nhân viên bảo trì đến một trạm không có sóng, chụp ảnh, nhập kết quả kiểm tra và bấm “Lưu phiếu”. Ứng dụng ghi phiếu vào cơ sở dữ liệu trên máy, lưu ảnh trong vùng dữ liệu phù hợp và hiển thị **“Đã lưu trên thiết bị — chờ đồng bộ”**. Khi có kết nối, ứng dụng cố gắng gửi phiếu; máy chủ trả mã phiếu thì trạng thái chuyển sang **“Đã đồng bộ”**.

Cần quyết định rõ trường hợp ảnh chưa tải xong, người dùng sửa phiếu trong lúc đang gửi, hoặc máy chủ phát hiện mã thiết bị đã bị người khác cập nhật. Nếu không có quy tắc nghiệp vụ, thao tác “thử lại” đơn thuần không thể xử lý tất cả tình huống.

## 7. Tác vụ nền và thông báo: bị giới hạn có chủ đích

**Tác vụ nền** là công việc diễn ra khi người dùng không trực tiếp tương tác với màn hình ứng dụng, như đồng bộ hàng đợi, tải tệp cần thiết hoặc cập nhật nội dung. Trên di động, hệ điều hành kiểm soát loại tác vụ nào được chạy, trong bao lâu và ở điều kiện nào để bảo vệ pin và trải nghiệm.

- **Android:** có các cơ chế như WorkManager cho công việc cần được lên lịch và có thể tiếp tục sau khi tiến trình kết thúc, tùy loại công việc và điều kiện hệ thống. Công việc dài hoặc yêu cầu chạy ngay có thể cần mô hình khác và phải tuân thủ quy định về foreground service.
- **iOS:** có các API nền cho những loại tác vụ được hỗ trợ, chẳng hạn BGTaskScheduler. Hệ điều hành quyết định thời điểm cấp cơ hội chạy theo chính sách của nó; ứng dụng không thể mặc định được đánh thức chính xác theo một giờ tự chọn.
- **Web/PWA:** có các API như Service Worker và một số khả năng nền tùy trình duyệt/hệ điều hành. Không nên suy từ hỗ trợ trên một trình duyệt sang mọi thiết bị.

**Nguyên tắc:** công việc quan trọng phải có khả năng tiếp tục/khôi phục, nhưng giao diện không được hứa “tự đồng bộ ngay cả khi đã đóng app” nếu nền tảng và cơ chế cụ thể không bảo đảm điều đó. Nên có nút đồng bộ thủ công khi sản phẩm cần.

**Thông báo đẩy (push notification)** khác với tác vụ nền: hệ thống có thể chuyển thông báo đến thiết bị qua dịch vụ push và người dùng quyết định mở ứng dụng hay không. Việc chuyển thông báo phụ thuộc vào quyền thông báo, cài đặt thiết bị, mạng và chính sách OS; không có bảo đảm mọi thông báo sẽ được nhận ngay. Nội dung thông báo nên tránh lộ thông tin nhạy cảm trên màn hình khóa.

## 8. Phân phối, cập nhật và vòng đời phát hành

Trên web, nhóm phát triển có thể triển khai phiên bản mới lên máy chủ và người dùng nhận phiên bản đó khi truy cập/tải lại theo cơ chế cache và cập nhật. Trên mobile, bản phát hành thường đi qua quy trình đóng gói, ký số, kiểm thử và phân phối phù hợp với hệ sinh thái Android/iOS.

Một quy trình phổ biến gồm:

1. Xác định phiên bản, quyền cần thiết, khả năng tương thích và thay đổi dữ liệu.
2. Build gói ứng dụng cho từng nền tảng, ký bằng thông tin phù hợp.
3. Kiểm thử bản phát hành, kể cả nâng cấp từ phiên bản cũ và di chuyển dữ liệu cục bộ.
4. Phân phối qua Google Play, App Store hoặc kênh được nền tảng cho phép; thực hiện quy trình xét duyệt nếu kênh yêu cầu.
5. Theo dõi crash, lỗi đồng bộ, đánh giá người dùng và tỷ lệ dùng phiên bản mới; triển khai dần hoặc xử lý sự cố khi cần.

Không nên cho rằng bản cập nhật sẽ được cài ngay trên tất cả điện thoại. Trong thực tế, máy chủ có thể phải hỗ trợ **nhiều phiên bản ứng dụng cùng tồn tại**. API và định dạng dữ liệu cần có chiến lược tương thích; cập nhật cơ sở dữ liệu phải được thử trên dữ liệu từ bản cũ.

Phần mềm desktop cũng có thể cần ký số, cửa hàng ứng dụng và cơ chế cập nhật phức tạp. Khác biệt nằm ở **quy trình phân phối và các chính sách cụ thể của từng môi trường**, không phải desktop luôn cập nhật thủ công.

## 9. Khi nào chọn native, đa nền tảng hoặc web/PWA?

Trong phạm vi MOBILE_APPLICATION_DEVELOPMENT, một quyết định kiến trúc quan trọng là có nên phát triển riêng cho Android/iOS hay chia sẻ mã giữa hai nền tảng.

| Cách tiếp cận | Đặc điểm | Phù hợp khi | Điều cần đánh giá |
|---|---|---|---|
| **Native Android/iOS** | Dùng SDK, công cụ và ngôn ngữ theo nền tảng, ví dụ Kotlin/Java hoặc Swift | Tích hợp hệ điều hành sâu, yêu cầu UX đặc thù hoặc tính năng nền tảng mới | Công sức duy trì hai codebase, đội ngũ và thời gian phát triển |
| **Đa nền tảng** (ví dụ Flutter, React Native) | Chia sẻ phần lớn mã, đồng thời gọi API gốc qua thư viện hoặc cầu nối khi cần | Cùng quy trình nghiệp vụ trên Android/iOS, muốn chia sẻ UI/logic | Mức hỗ trợ plugin, khác biệt OS, hiệu năng, xử lý lỗi và bảo trì tích hợp gốc |
| **Web responsive / PWA** | Một ứng dụng dựa trên trình duyệt, có thể cung cấp trải nghiệm giống app và ngoại tuyến trong phạm vi hỗ trợ | Tác vụ chủ yếu xem/nhập dữ liệu, triển khai thường xuyên, mức tích hợp thiết bị vừa phải | Khả năng truy cập API, hỗ trợ offline/push/cài đặt theo nền tảng và trải nghiệm UX |
| **Hybrid với WebView** | Phần giao diện web đóng trong ứng dụng và tích hợp gốc tại các điểm cần thiết | Có sẵn ứng dụng web, cần một số tính năng và kênh phân phối mobile | Chất lượng trải nghiệm, bảo mật cầu nối, vòng đời WebView và khả năng offline |

Không có công nghệ “tốt nhất” cho mọi dự án. Hãy ra quyết định theo yêu cầu đo được:

- **Ứng dụng đọc tin nội bộ:** nội dung cập nhật liên tục, ít yêu cầu phần cứng → web responsive hoặc PWA thường là điểm xuất phát hợp lý.
- **Ứng dụng kiểm kê tại kho:** quét mã, làm việc khi mất mạng, có hàng đợi đồng bộ → cần kiểm tra kỹ khả năng phần cứng/offline; native hoặc đa nền tảng có tích hợp phù hợp thường là lựa chọn mạnh.
- **Ứng dụng vẽ đồ họa chuyên sâu trên máy tính:** cửa sổ lớn, bút vẽ và hiệu năng xử lý phức tạp → có thể phù hợp với desktop hơn mobile; vẫn cần xét đối tượng sử dụng.
- **Ứng dụng khách hàng trên cả Android và iOS:** chức năng gần giống nhau, đội ngũ nhỏ → đa nền tảng là ứng viên đáng đánh giá, sau khi thử tính năng khó nhất trên cả hai OS.

Đặc biệt, **chia sẻ mã không xóa bỏ sự khác biệt giữa Android và iOS**. Quyền truy cập, vòng đời, thông báo, tác vụ nền, giao diện hệ thống và quy trình phát hành vẫn phải được kiểm tra riêng.

## 10. Ví dụ tổng hợp: thiết kế ứng dụng kiểm tra hiện trường

Giả sử một doanh nghiệp cần ứng dụng cho nhân viên kiểm tra thiết bị ở vùng sóng yếu. Một phiếu gồm mã thiết bị, thời điểm kiểm tra, ghi chú, một ảnh minh chứng và trạng thái đồng bộ. Người quản lý cần xem phiếu trên hệ thống máy chủ.

| Yêu cầu thực tế | Đặc điểm mobile liên quan | Hướng thiết kế |
|---|---|---|
| Nhân viên thao tác một tay, ngoài trời | Màn hình nhỏ, cảm ứng, môi trường sử dụng | Form ngắn, nút rõ, chữ dễ đọc, thao tác chạm đơn giản |
| Có thể mất mạng giữa chừng | Kết nối di động không ổn định | Lưu nháp/phiếu cục bộ trước; có trạng thái chờ đồng bộ |
| Chụp ảnh thiết bị | Tích hợp phần cứng và quyền | Yêu cầu quyền khi dùng camera; xử lý từ chối; lưu ảnh an toàn |
| Khóa màn hình khi đang nhập | Vòng đời, tiến trình có thể bị dừng | Khôi phục phiếu đang làm từ dữ liệu bền vững |
| Gửi phiếu sau khi có sóng | Giới hạn tác vụ nền | Hàng đợi bền vững; đồng bộ khi mở app và lập lịch khi được phép |
| Nhân viên bấm gửi nhiều lần | Mạng trễ và gửi lặp | Mã thao tác duy nhất, server chống ghi trùng, UI phản hồi trạng thái |
| Cần dùng Android và iOS | Chi phí và tính năng theo nền tảng | Thử tích hợp camera, lưu trữ, nền và phân phối trước khi chốt native/đa nền tảng |

Một kiến trúc tối giản có thể gồm: **màn hình nhập liệu → lớp xử lý nghiệp vụ → kho dữ liệu cục bộ + hàng đợi → thành phần đồng bộ → API máy chủ**. Máy chủ cần xác nhận nhận phiếu và giải quyết trùng/xung đột theo quy tắc nghiệp vụ.

### Kịch bản kiểm thử thiết yếu

1. **Mất mạng trước khi bấm lưu:** phiếu và ảnh còn trên máy sau khi đóng, mở lại ứng dụng.
2. **Mất mạng trong lúc gửi:** ứng dụng báo chưa xác nhận; thử lại không tạo hai phiếu trên máy chủ.
3. **Khóa màn hình/chuyển app khi nhập:** không mất dữ liệu, trạng thái được khôi phục.
4. **Bị từ chối quyền camera:** không crash; có hướng dẫn hoặc phương án nhập thay thế.
5. **Đầy bộ nhớ hoặc thiếu dung lượng:** lưu thất bại được báo rõ, không hiển thị thành công giả.
6. **Hai thiết bị sửa cùng một phiếu:** có cách xử lý xung đột dễ hiểu.
7. **Nâng cấp phiên bản khi còn phiếu chờ:** dữ liệu cục bộ và hàng đợi không bị mất.
8. **Thử trên máy thật:** kiểm tra cảm ứng, bàn phím, pin, mạng yếu, kích thước màn hình và các phiên bản OS đang hỗ trợ.

## 11. Bài tập vận dụng

**Tình huống:** Trường học muốn cung cấp lịch học, bản đồ các tòa nhà, thông báo đổi phòng và khả năng xem lịch đã tải khi không có mạng. Sinh viên sử dụng cả Android và iOS. Trường có website phục vụ sinh viên, nhưng chưa có ứng dụng cài đặt.

Hãy trả lời trước khi xem gợi ý:

1. Những chức năng nào có thể triển khai tốt trên web responsive? Chức năng nào phải khảo sát thêm khả năng của trình duyệt/PWA và của Android/iOS?
2. Khi mất mạng, ứng dụng nên hiển thị lịch học và thông báo đổi phòng thế nào để không khiến sinh viên hiểu nhầm dữ liệu cũ là mới?
3. Nếu trường yêu cầu thông báo đẩy và bản đồ vị trí trong khuôn viên, bạn cần kiểm tra những quyền, nền tảng và tình huống lỗi nào?
4. Đề xuất một phương án triển khai ban đầu (web/PWA, đa nền tảng hoặc native) và nêu **hai điều kiện** khiến bạn đổi quyết định.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Lịch học, tra cứu tòa nhà và thông tin công khai phù hợp với web responsive. Cần khảo sát hỗ trợ PWA ngoại tuyến, thông báo và vị trí trên từng trình duyệt/OS mà sinh viên thực sự dùng.
- Lịch đã tải có thể lưu cục bộ và gắn thời điểm “Cập nhật lần cuối ...”. Khi không có mạng, hiển thị dữ liệu lưu gần nhất với cảnh báo rằng thay đổi phòng mới có thể chưa được nhận.
- Thông báo cần quyền và sự đồng ý phù hợp; kiểm tra tình huống người dùng tắt thông báo, thiết bị không kết nối hoặc hệ thống trì hoãn. Định vị cần xét quyền, độ chính xác và tùy chọn tìm tòa nhà thủ công.
- Có thể bắt đầu bằng web responsive/PWA nếu thử nghiệm xác nhận các tính năng thiết yếu hoạt động đủ tốt trên thiết bị mục tiêu. Chuyển sang đa nền tảng/native nếu hỗ trợ push, offline hoặc API thiết bị không đạt yêu cầu; cũng cần xét ngân sách, thời hạn, kỹ năng đội ngũ và chính sách phát hành.

Không có một đáp án công nghệ duy nhất: điều quan trọng là biến giả định thành tiêu chí có thể thử nghiệm.

</details>

## 12. Ghi nhớ trước khi phát triển một ứng dụng di động

Khi chuyển một yêu cầu từ web hoặc desktop sang mobile, hãy tự hỏi:

1. Người dùng đang ở đâu, cầm thiết bị thế nào và thao tác chính là gì?
2. Ứng dụng sẽ làm gì khi bị ngắt, chuyển nền hoặc tiến trình bị kết thúc?
3. Dữ liệu nào cần lưu cục bộ; làm sao phân biệt **đã lưu** và **đã đồng bộ**?
4. Những quyền và API phần cứng nào thực sự cần thiết, và điều gì xảy ra nếu bị từ chối?
5. Công việc nào cần chạy nền; Android/iOS có bảo đảm điều kiện chạy đó không?
6. Ứng dụng hoạt động ra sao khi mạng yếu, thiết bị nóng, pin thấp hoặc bộ nhớ hạn chế?
7. Cần kiểm thử trên thiết bị, phiên bản OS và con đường nâng cấp nào?
8. Lựa chọn native, đa nền tảng hay web/PWA đã được kiểm chứng bằng tính năng rủi ro cao nhất chưa?

**Kết luận học thuật:** Ứng dụng di động khác web và desktop chủ yếu ở **bối cảnh sử dụng, vòng đời do hệ điều hành quản lý, khả năng tích hợp thiết bị, giới hạn tài nguyên và các ràng buộc phân phối**. Thiết kế mobile tốt phải coi gián đoạn, mất mạng, quyền bị từ chối và tiến trình bị thu hồi là những tình huống bình thường cần xử lý ngay từ đầu, thay vì chỉ kiểm thử đường đi thành công khi có mạng và ứng dụng luôn mở.

### Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
|---|---|
| **SDK** (Software Development Kit) | Bộ API và công cụ giúp xây dựng ứng dụng cho nền tảng |
| **Native application** | Ứng dụng viết bằng công cụ/API gốc cho hệ điều hành mục tiêu |
| **Cross-platform** | Phát triển cho nhiều nền tảng với một phần mã dùng chung |
| **PWA** (Progressive Web App) | Ứng dụng web tăng cường khả năng cài đặt/ngoại tuyến và các tính năng khác tùy hỗ trợ |
| **Lifecycle** | Các trạng thái và chuyển đổi khi ứng dụng/thành phần được khởi tạo, hiển thị, dừng hoặc kết thúc |
| **Permission** | Quyền do hệ điều hành hoặc trình duyệt quản lý cho việc truy cập tài nguyên/chức năng |
| **Offline-first** | Hướng thiết kế ưu tiên việc ứng dụng tiếp tục hữu ích khi tạm mất mạng |
| **Background task** | Tác vụ được thực hiện ngoài thời gian tương tác trực tiếp với UI, theo giới hạn nền tảng |
| **Idempotency** | Tính chất giúp việc gửi lại cùng một thao tác không tạo thêm tác dụng ngoài ý muốn |
