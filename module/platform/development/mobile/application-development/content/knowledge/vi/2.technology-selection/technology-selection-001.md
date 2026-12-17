# Phân tích yêu cầu sản phẩm trước khi chọn native hoặc đa nền tảng

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Thu thập và phân loại yêu cầu của một sản phẩm Android/iOS trước khi quyết định công nghệ.
2. Chuyển các phát biểu mơ hồ như “chạy mượt”, “dùng được khi mất mạng” thành tiêu chí có thể kiểm thử.
3. Nhận diện các yêu cầu liên quan đến SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền.
4. Loại trừ phương án không đáp ứng ràng buộc bắt buộc, sau đó so sánh các phương án còn lại bằng bằng chứng.
5. Viết một bản đề xuất công nghệ có giả định, rủi ro, thử nghiệm khả thi và điều kiện xem xét lại.

Trong phát triển ứng dụng di động, lựa chọn công nghệ là một **quyết định kiến trúc dựa trên yêu cầu sản phẩm**. Câu hỏi mở đầu không phải “Flutter, React Native hay native tốt hơn?”, mà là “người dùng cần hoàn thành công việc gì, trong điều kiện thiết bị và hệ điều hành nào, với mức chất lượng nào?”.

## 1. Xác định vấn đề sản phẩm trước khi chọn công cụ

Một ứng dụng Android và iOS có thể được xây dựng theo nhiều cách:

| Hướng tiếp cận | Cách tổ chức chính | Phù hợp để cân nhắc khi |
| --- | --- | --- |
| **Native riêng từng nền tảng** | Android dùng Kotlin/Java và SDK Android; iOS dùng Swift/Objective-C và SDK Apple. Giao diện, tích hợp và vòng đời chủ yếu được xây dựng riêng. | Cần kiểm soát sâu tính năng nền tảng, trải nghiệm đặc thù từng hệ điều hành hoặc có đội ngũ native mạnh. |
| **Đa nền tảng chia sẻ giao diện và phần lớn mã** | Ví dụ Flutter hoặc React Native; giao diện và logic phần lớn dùng chung, tính năng nền tảng truy cập qua API, plugin hoặc mã cầu nối native. | Hai nền tảng có luồng nghiệp vụ tương tự, muốn chia sẻ phần lớn triển khai và có khả năng xử lý phần tích hợp riêng. |
| **Đa nền tảng chia sẻ một phần** | Ví dụ Kotlin Multiplatform chia sẻ logic nghiệp vụ, dữ liệu hoặc mạng; giao diện có thể vẫn được viết riêng cho Android/iOS. | Muốn giảm trùng lặp logic nhưng vẫn duy trì giao diện hoặc tích hợp native độc lập. |

Đây là các **mô hình tổ chức kỹ thuật**, không phải các mức chất lượng cố định. Một ứng dụng đa nền tảng vẫn có thể cần viết nhiều mã native; một ứng dụng native vẫn có thể dùng chung đặc tả API, thiết kế, quy tắc nghiệp vụ phía máy chủ và bộ kiểm thử. “Một codebase” không đồng nghĩa với “không có khác biệt Android/iOS”.

Sơ đồ quyết định tổng quát:

```mermaid
flowchart TD
    A["Hiểu mục tiêu người dùng và phạm vi sản phẩm"] --> B["Đặc tả yêu cầu và tiêu chí nghiệm thu"]
    B --> C{"Có ràng buộc bắt buộc về nền tảng, SDK, thiết bị?"}
    C --> D["Kiểm tra khả năng đáp ứng của từng phương án"]
    D --> E{"Phương án nào vượt qua ràng buộc?"}
    E -->|Không có| F["Điều chỉnh phạm vi, thiết kế hoặc giả định"]
    E -->|Có| G["Thử nghiệm các rủi ro kỹ thuật lớn"]
    G --> H["So sánh chi phí, tiến độ, năng lực đội ngũ và bảo trì"]
    H --> I["Ghi quyết định, bằng chứng và điều kiện xem xét lại"]
    F --> B
```

## 2. Thu thập đầu vào: sản phẩm phải làm gì và trong hoàn cảnh nào?

Tối thiểu, hãy trao đổi với người phụ trách sản phẩm, người dùng đại diện, thiết kế, phát triển, kiểm thử, vận hành và chủ sở hữu dữ liệu. Nếu có thiết bị chuyên dụng hay dịch vụ bên thứ ba, cần cả tài liệu và khả năng thử trực tiếp các tích hợp đó.

### 2.1. Bảy nhóm câu hỏi khám phá

| Nhóm | Câu hỏi cần trả lời | Ví dụ đầu ra |
| --- | --- | --- |
| Người dùng và tác vụ | Ai dùng? Họ cần hoàn thành tác vụ nào? Khi nào và ở đâu? Tác vụ nào gây thiệt hại nếu thất bại? | Nhân viên kho quét hàng tại khu vực mạng yếu; không được mất phiếu nhập. |
| Phạm vi nền tảng | Có bắt buộc Android và iOS ngay phiên bản đầu không? Thiết bị, phiên bản OS, máy tính bảng, màn hình gập hoặc thiết bị quét chuyên dụng nào phải hỗ trợ? | Android/iPhone là bắt buộc; thiết bị quét Bluetooth cần kiểm chứng. |
| Nghiệp vụ và dữ liệu | Dữ liệu nào được đọc/ghi? Có phân quyền, kiểm toán, đồng bộ, xung đột hay dữ liệu nhạy cảm không? | Phiếu hàng được tạo offline rồi đồng bộ có dấu vết thay đổi. |
| Khả năng thiết bị | Cần camera, NFC, BLE, GPS, sinh trắc học, thông báo, tiện ích hệ điều hành hay xử lý media theo thời gian thực không? | Camera quét mã liên tục và có lựa chọn dùng máy quét BLE. |
| Chất lượng trải nghiệm | Các thao tác quan trọng phải nhanh, ổn định, dễ tiếp cận đến mức nào? Có yêu cầu giao diện giống nhau hay tuân theo thói quen mỗi nền tảng? | Thao tác quét và xác nhận phải dùng được bằng một tay. |
| Phát hành và vận hành | Kênh phân phối nào, chu kỳ cập nhật, crash reporting, giám sát, hỗ trợ người dùng và quy trình phát hành ra sao? | Phát hành nội bộ trước, sau đó qua kho ứng dụng phù hợp. |
| Nguồn lực và ràng buộc | Ngân sách, mốc phát hành, kỹ năng đội ngũ, SDK bắt buộc, giấy phép, chính sách bảo mật và thời gian hỗ trợ dự kiến là gì? | Đội có kinh nghiệm Dart; bộ SDK thiết bị hiện chỉ có mẫu native. |

Ghi riêng **điều đã xác minh**, **giả định** và **điều chưa biết**. Chẳng hạn, “SDK máy quét hỗ trợ Flutter” chỉ là giả định cho đến khi có tài liệu tương thích phiên bản, mẫu chạy thực tế hoặc thử nghiệm trên thiết bị đích.

### 2.2. Phân loại yêu cầu

- **Yêu cầu chức năng:** đăng nhập, chụp ảnh, quét mã, tạo phiếu, tìm kiếm, nhận thông báo, đồng bộ.
- **Yêu cầu phi chức năng:** hiệu năng, khả dụng, khả năng truy cập, bảo mật, riêng tư, khả năng bảo trì, độ tin cậy, mức tiêu thụ pin, khả năng quan sát lỗi.
- **Ràng buộc:** hệ điều hành/thiết bị phải hỗ trợ, công cụ hoặc SDK bên thứ ba bắt buộc, thời hạn, ngân sách, chính sách cửa hàng ứng dụng, quy định dữ liệu.

Một yêu cầu có thể ảnh hưởng nhiều nhóm. Ví dụ “nhận dữ liệu ở nơi mất mạng” là chức năng nhưng cũng đặt ra tiêu chí về tính bền vững dữ liệu, xử lý xung đột, bảo mật lưu trữ và trải nghiệm khi khôi phục kết nối.

Đánh dấu mức độ ưu tiên rõ ràng:

- **Bắt buộc (must-have):** thiếu là sản phẩm không đáp ứng mục đích hoặc điều kiện hợp đồng/pháp lý.
- **Quan trọng (should-have):** ảnh hưởng lớn đến trải nghiệm nhưng có phương án giảm phạm vi.
- **Có thể hoãn (could-have):** thêm giá trị nhưng chưa cần cho bản đầu.

Không xem mọi yêu cầu “mong muốn” như điều kiện loại trừ công nghệ. Ngược lại, không dùng điểm số chi phí hoặc tốc độ để bù cho một yêu cầu bắt buộc không thể triển khai.

## 3. Chuyển lời mô tả thành yêu cầu kiểm thử được

Một yêu cầu tốt nên có: **người dùng/tác nhân**, **bối cảnh và tiền điều kiện**, **hành vi mong đợi**, **dữ liệu liên quan**, **tiêu chí chấp nhận**, **mức ưu tiên** và **người chịu trách nhiệm xác nhận**.

Ví dụ, các câu sau chưa đủ để chọn công nghệ:

| Phát biểu ban đầu | Cách viết có thể nghiệm thu (số liệu minh họa, cần thống nhất với chủ sản phẩm) |
| --- | --- |
| “Ứng dụng chạy mượt.” | Trên danh sách thiết bị tham chiếu được công bố, 95% lần mở màn hình danh sách có dữ liệu cục bộ hoàn tất trong tối đa 400 ms; đo trên bản phát hành thử với bộ dữ liệu 2.000 mục. |
| “Có chế độ offline.” | Khi bật chế độ máy bay trong 8 giờ, người dùng vẫn tạo, sửa và xem 100 phiếu; dữ liệu được lưu bền vững sau khi đóng và mở lại ứng dụng. |
| “Đồng bộ tự động.” | Khi ứng dụng hoạt động và có mạng ổn định, phiếu đang chờ được gửi lại có kiểm soát lỗi; không tạo bản ghi trùng khi yêu cầu gửi lại. Tác vụ khi ứng dụng ở nền được xác định riêng theo khả năng OS. |
| “Bảo mật tốt.” | Token dùng vùng lưu trữ bảo mật thích hợp; dữ liệu nhạy cảm lưu cục bộ có biện pháp bảo vệ; quyền truy cập tối thiểu; dữ liệu truyền qua kết nối an toàn; các tình huống đăng xuất và thu hồi phiên có kiểm thử. |
| “Hỗ trợ camera.” | Trên thiết bị đích, quét được các loại mã đã liệt kê trong điều kiện ánh sáng thử nghiệm; xử lý quyền camera bị từ chối, bị thu hồi hoặc bị ngắt giữa phiên. |

Các ngưỡng thời gian, số lượng và loại thiết bị trên đây chỉ là **ví dụ cách đặc tả**, không phải chuẩn hiệu năng mặc định cho mọi ứng dụng. Muốn so sánh kết quả công bằng, phải cố định dữ liệu thử, thiết bị, phiên bản OS, điều kiện mạng, cách đo và số lần đo.

Hãy liên kết yêu cầu với tiêu chí nghiệm thu và bằng chứng dự kiến. Cấu trúc có thể dùng:

```text
ID: OFF-01
Người dùng: nhân viên kiểm kê
Bối cảnh: mất mạng trong ca làm việc
Hành vi: tạo/sửa phiếu; xem trạng thái "chờ đồng bộ"
Tiêu chí chấp nhận: 100 phiếu được lưu qua lần khởi động lại;
    khi mạng trở lại không mất và không nhân đôi phiếu
Ưu tiên: bắt buộc
Kiểm thử: chế độ máy bay, buộc dừng/mở lại, gửi lại sau lỗi mạng
Chủ sở hữu nghiệm thu: đại diện vận hành kho
```

## 4. Những yêu cầu riêng của ứng dụng di động dễ làm sai quyết định

### 4.1. SDK gốc, phần cứng và tính năng nền tảng

Lập danh sách **API/SDK cụ thể** cho từng tính năng thay vì ghi chung “hỗ trợ thiết bị”. Cần xác nhận tài liệu chính thức, bản SDK được hỗ trợ, điều kiện chạy trên thiết bị thật và cách xử lý khác biệt Android/iOS.

Ví dụ:

- Camera, xử lý ảnh/video, âm thanh độ trễ thấp hoặc AR có thể đòi hỏi pipeline và API riêng để đạt mục tiêu hiệu năng.
- BLE, NFC, thiết bị ngoại vi, định vị hoặc cảm biến có khả năng và hạn chế khác nhau theo hệ điều hành, thiết bị và quyền truy cập.
- Widget, thông báo, chia sẻ dữ liệu, đăng nhập sinh trắc học, giao dịch trong ứng dụng hoặc các tích hợp hệ thống khác có quy trình và API riêng.
- SDK của nhà sản xuất phần cứng đôi khi chỉ cung cấp thư viện Android/iOS; với framework đa nền tảng cần viết và duy trì cầu nối.

Đừng kết luận rằng “native là bắt buộc” chỉ vì một tính năng dùng SDK gốc. Cần kiểm tra framework có plugin phù hợp, API cầu nối đáp ứng đủ tính năng hay không, chất lượng vận hành và chi phí duy trì tích hợp. Ngược lại, sự tồn tại của một plugin không bảo đảm plugin đó hỗ trợ đủ phiên bản OS, thiết bị hoặc mọi trường hợp lỗi.

### 4.2. Vòng đời ứng dụng và quyền truy cập

Ứng dụng có thể bị chuyển sang nền, bị hệ điều hành tạm dừng, bị chấm dứt tiến trình hoặc mở lại sau thời gian dài. Trên cả Android và iOS, người dùng có thể từ chối hoặc thu hồi quyền, và hành vi API có thể thay đổi theo phiên bản hệ điều hành.

Vì vậy, phân tích yêu cầu phải trả lời:

1. Nếu người dùng rời màn hình giữa lúc ghi dữ liệu, trạng thái nào phải được lưu?
2. Nếu quyền camera/vị trí/Bluetooth bị từ chối, thao tác có thể tiếp tục theo cách khác hay phải giải thích và hướng dẫn?
3. Nếu ứng dụng bị hệ điều hành đóng, điều gì phải khôi phục và điều gì được phép làm lại?
4. Có cần hiển thị rõ lý do xin quyền và chỉ xin tại thời điểm sử dụng tính năng không?

Việc chọn native hay đa nền tảng **không loại bỏ** yêu cầu thiết kế vòng đời, quyền và khôi phục trạng thái. Mỗi hướng tiếp cận cần chứng minh xử lý được những đường đi quan trọng trên cả hai hệ điều hành.

### 4.3. Ngoại tuyến và đồng bộ

“Hỗ trợ offline” thường kéo theo kiến trúc dữ liệu: lưu cục bộ bền vững, hàng đợi thao tác chưa gửi, định danh ổn định, gửi lại an toàn, phân giải xung đột và thông báo trạng thái đồng bộ cho người dùng.

Ví dụ, khi hai thiết bị cùng sửa một phiếu lúc không có mạng, ứng dụng cần quy tắc rõ ràng: ưu tiên phiên bản nào, từ chối thay đổi xung đột hay yêu cầu người dùng giải quyết. Không thể quyết định bằng cách chọn thư viện cơ sở dữ liệu trước rồi mới tìm hiểu quy tắc nghiệp vụ.

### 4.4. Tác vụ nền và giới hạn của hệ điều hành

“Ứng dụng phải đồng bộ đúng mỗi 5 phút ngay cả khi người dùng không mở ứng dụng” là một **ràng buộc cần kiểm chứng sớm**. Trên iOS, các cơ chế thực thi nền thường do hệ thống lập lịch và không bảo đảm chạy đúng giờ. Android cũng có các giới hạn theo chế độ tiết kiệm pin, trạng thái ứng dụng và chính sách tác vụ nền; công việc trì hoãn như WorkManager không bảo đảm mốc thực thi chính xác.

Cần tách:

- **Yêu cầu nghiệp vụ thật:** dữ liệu phải đến máy chủ chậm nhất bao lâu? Có thể đồng bộ ngay khi mở lại ứng dụng không?
- **Yêu cầu trải nghiệm:** người dùng có thấy trạng thái “đang chờ” và chủ động bấm đồng bộ được không?
- **Điều kiện khả thi:** có cần thông báo đẩy, đồng bộ phía máy chủ, tác vụ nền phù hợp hay điều chỉnh cam kết thời gian?

Không hứa hẹn tần suất chạy nền cố định chỉ dựa trên framework. Cần thử nghiệm riêng trên OS/thiết bị mục tiêu và xem xét chính sách phân phối.

### 4.5. Bảo mật, quyền riêng tư và phát hành

Đối với dữ liệu cá nhân hoặc dữ liệu kinh doanh nhạy cảm, cần phân tích phân quyền phía máy chủ, lưu trữ bí mật, khóa phiên, mã hóa thích hợp, nhật ký và xóa dữ liệu. Chia sẻ mã nguồn không tự tạo ra bảo mật. Đồng thời cần xác định quy trình ký ứng dụng, phân phối bản thử nghiệm, kiểm thử thiết bị, xét duyệt cửa hàng, giám sát lỗi và nâng cấp hệ điều hành.

Một sản phẩm phát hành lâu dài phải dự trù việc cập nhật SDK, plugin, công cụ biên dịch và kiểm thử trên Android lẫn iOS, kể cả khi phần lớn mã ứng dụng được chia sẻ.

## 5. Ví dụ xuyên suốt: ứng dụng kiểm kê kho

Giả sử một doanh nghiệp muốn phát hành ứng dụng cho nhân viên kho trên Android và iPhone. Mỗi ca nhân viên quét mã hàng, nhập số lượng, đôi khi chụp ảnh hàng lỗi và tạo phiếu kiểm kê; một số khu vực mất kết nối nhiều giờ. Đội dự kiến phát hành bản đầu sau một số đợt thử nghiệm nội bộ.

Các dữ liệu dưới đây là **giả định của bài học**, không phải khảo sát thực tế của doanh nghiệp.

| ID | Yêu cầu/điều kiện | Mức ưu tiên | Ảnh hưởng đến quyết định công nghệ |
| --- | --- | --- | --- |
| BUS-01 | Nhân viên quét mã bằng camera; có thể phải hỗ trợ máy quét BLE tùy kho. | Bắt buộc với camera; BLE cần xác nhận | Kiểm chứng thư viện quét, quyền và cầu nối SDK thiết bị. |
| OFF-01 | Có thể tạo/sửa 100 phiếu trong 8 giờ mất mạng và lưu qua lần khởi động lại. | Bắt buộc | Cần lưu trữ cục bộ, hàng đợi và kiểm thử lỗi. |
| SYNC-01 | Khi có mạng và ứng dụng đang hoạt động, đồng bộ phiếu không nhân đôi; xung đột phải có chính sách xử lý. | Bắt buộc | Thiết kế định danh, idempotency và hợp đồng API. |
| BG-01 | Ưu tiên gửi dữ liệu ở nền khi hệ điều hành cho phép; không cam kết lịch chạy chính xác. | Quan trọng | Đánh giá tác vụ nền riêng từng OS. |
| UX-01 | Cần biểu mẫu dễ dùng bằng một tay, hỗ trợ chữ lớn và thông báo lỗi dễ hiểu. | Bắt buộc | Kiểm thử khả năng truy cập, bàn phím, điều hướng và độ linh hoạt UI. |
| OPS-01 | Đội phát triển có kinh nghiệm Dart và có thể bổ sung hỗ trợ native cho tích hợp phần cứng. | Ràng buộc nguồn lực | Giảm chi phí ban đầu cho Flutter, nhưng vẫn dự trù mã native. |
| SEC-01 | Phiếu, ảnh và thông tin tài khoản phải được bảo vệ theo chính sách dữ liệu của doanh nghiệp. | Bắt buộc | Rà soát lưu trữ, truyền tải, quyền và vòng đời phiên. |

Trong ví dụ này, nghiệp vụ tạo phiếu, ngoại tuyến và đồng bộ khá giống nhau trên Android/iOS. Đây là cơ hội chia sẻ mã. Nhưng khả năng quét BLE và hoạt động nền còn chưa được xác minh, nên chưa thể chọn công nghệ chỉ từ sự tương đồng giao diện.

### 5.1. Điểm loại trừ trước khi chấm điểm

Một lựa chọn bị loại nếu **không có cách đáp ứng khả thi** cho yêu cầu bắt buộc trong thời gian, ngân sách và điều kiện vận hành đã thống nhất. Ví dụ, nếu thiết bị quét bắt buộc chỉ có SDK native và thử nghiệm cho thấy không thể tích hợp qua cầu nối đạt yêu cầu, phương án chia sẻ toàn bộ mã giao diện/thiết bị có thể không còn phù hợp. Tuy nhiên, vẫn có thể xem xét chia sẻ logic nghiệp vụ hoặc dùng native riêng.

Không loại công nghệ chỉ vì đội chưa biết cách triển khai một tính năng. Phải ghi rõ tính năng chưa được chứng minh, giải pháp khả dĩ, ước lượng công sức và thử nghiệm cần làm.

### 5.2. Ma trận so sánh có trọng số

Sau khi các phương án **đều vượt qua điểm loại trừ**, nhóm có thể đánh giá mức độ phù hợp tương đối. Ma trận minh họa dưới đây dùng điểm từ 1 (kém phù hợp) đến 5 (rất phù hợp) và trọng số có tổng 100%. Điểm là giả định để học cách ra quyết định, không phải kết quả benchmark hay xếp hạng chung của công nghệ.

| Tiêu chí | Trọng số | Native | Flutter | React Native |
| --- | ---: | ---: | ---: | ---: |
| Độ phù hợp SDK/phần cứng và tác vụ nền | 30% | 5 | 3 | 3 |
| Tốc độ thực hiện phạm vi bản đầu | 20% | 2 | 5 | 4 |
| Duy trì giao diện nhất quán giữa hai nền tảng | 15% | 3 | 5 | 4 |
| Năng lực hiện có của đội (theo giả định ví dụ) | 15% | 3 | 5 | 2 |
| Kiến trúc lưu trữ ngoại tuyến, đồng bộ | 10% | 5 | 4 | 4 |
| Nỗ lực bảo trì dự kiến | 10% | 3 | 4 | 4 |
| **Điểm có trọng số (thang 5)** | **100%** | **3,60** | **4,20** | **3,40** |

Công thức:

```text
Điểm phương án = Tổng (trọng số tiêu chí × điểm phù hợp)
Ví dụ Flutter = 0,30×3 + 0,20×5 + 0,15×5
              + 0,15×5 + 0,10×4 + 0,10×4 = 4,20/5
```

**Lưu ý về giả định:** hàng “năng lực đội” dựa trên tình huống nhóm đã biết Dart và chưa có kinh nghiệm React Native tương đương; trước khi áp dụng thực tế, phải thay bằng bằng chứng năng lực thật. Mọi điểm số nên có người đánh giá và lý do kèm theo.

Trong giả định này, Flutter đạt điểm cao nhất **nếu** thử nghiệm chứng minh camera, BLE và đồng bộ đáp ứng ràng buộc. Nếu tích hợp SDK chuyên dụng là rủi ro không thể khắc phục, phải loại Flutter bất kể điểm tổng; native hoặc phương án chia sẻ logic với giao diện native có thể hợp lý hơn.

Ma trận là công cụ ghi lại lập luận, không thay thế thử nghiệm. Thay đổi trọng số theo ưu tiên kinh doanh có thể làm thay đổi kết quả; nên kiểm tra độ nhạy bằng cách thử tăng trọng số cho tính năng nền tảng hoặc chi phí bảo trì.

## 6. Dùng thử nghiệm khả thi để giảm rủi ro

Đừng xây dựng toàn bộ ứng dụng rồi mới phát hiện tính năng trọng yếu không hoạt động. Hãy chọn một **thử nghiệm khả thi (proof of concept — PoC)** ngắn, tập trung vào các giả định có khả năng khiến phải đổi công nghệ.

Với ví dụ kiểm kê kho, PoC có thể bao gồm:

1. **Quét mã trên thiết bị thật:** dùng camera và thiết bị BLE mẫu trên phiên bản Android/iOS mục tiêu; kiểm thử quyền bị từ chối, mất kết nối và mở lại phiên.
2. **Lưu phiếu khi offline:** tạo 100 phiếu, chuyển ứng dụng về nền, khởi động lại, xác minh dữ liệu còn nguyên và có trạng thái chờ đồng bộ.
3. **Gửi lại an toàn:** mô phỏng mất mạng giữa lúc gửi, thử lại và kiểm tra máy chủ không lưu phiếu trùng; xác định cách phát hiện xung đột.
4. **Vòng đời và tác vụ nền:** kiểm thử khi đổi ứng dụng, khóa màn hình, tiết kiệm pin và mở lại; ghi nhận điều hệ điều hành thực sự cho phép.
5. **Chất lượng sử dụng:** đo tốc độ thao tác chính trên thiết bị tham chiếu, thử cỡ chữ lớn và quyền truy cập bị thu hồi.

Mỗi thử nghiệm có **đầu vào, môi trường, tiêu chí đạt, log/bằng chứng và người xác nhận**. Nên kiểm chứng trên cả thiết bị tầm trung thực tế, không chỉ trình giả lập hoặc điện thoại cao cấp. Với BLE hoặc một SDK phần cứng, kết quả trên trình giả lập không đủ để kết luận.

Ví dụ bảng kết quả cần điền sau PoC:

| Giả thuyết | Cách kiểm chứng | Điều kiện đạt | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| Framework dùng chung truy cập được máy quét mục tiêu | Tích hợp SDK/plugin hoặc cầu nối, chạy thử hai OS | Các thao tác quét bắt buộc hoạt động ổn định theo kịch bản | Mã PoC, phiên bản SDK, biên bản chạy trên thiết bị |
| Offline không làm mất phiếu | Mất mạng, tạo phiếu, đóng/mở lại, đồng bộ | Không mất dữ liệu, không sinh bản ghi trùng | Bộ dữ liệu trước/sau, log máy chủ |
| Giao diện phù hợp thao tác thực tế | Cho nhóm người dùng thử các luồng nhập/quét | Hoàn thành tác vụ và đạt tiêu chí trải nghiệm đã thống nhất | Quan sát, số đo và phản hồi |

Nếu PoC thất bại, xác định rõ lý do: giới hạn OS, thiếu API, lỗi thư viện, thiết kế nghiệp vụ chưa hợp lý hay không đủ nguồn lực. Sau đó có thể sửa phạm vi, thay plugin, bổ sung mã native, chọn kiến trúc chia sẻ một phần hoặc đổi phương án.

## 7. Viết quyết định công nghệ để nhóm có thể kiểm chứng lại

Sau quá trình phân tích, ghi lại quyết định dưới dạng ngắn gọn và truy vết được. Một bản **Architecture Decision Record (ADR)** có thể gồm:

```text
Tên quyết định: Công nghệ phát triển ứng dụng kiểm kê Android/iOS
Trạng thái: Đề xuất / Đã chấp thuận / Cần xem xét lại
Bối cảnh: người dùng, thiết bị, kịch bản offline và thời hạn
Yêu cầu bắt buộc: BUS-01, OFF-01, SYNC-01, UX-01, SEC-01
Các phương án đã xem xét: native, Flutter, React Native,
                           chia sẻ logic với giao diện native
Kết quả PoC: liên kết biên bản, thiết bị, OS, SDK và tiêu chí đạt
Quyết định: phương án được chọn; phạm vi mã dùng chung và mã native
Lý do: bằng chứng đáp ứng yêu cầu và chi phí vòng đời dự kiến
Rủi ro còn lại: hỗ trợ SDK, cập nhật OS, nguồn lực, đồng bộ ở nền
Điều kiện xem xét lại: thiết bị mới, yêu cầu mới, PoC thất bại,
                       thay đổi chính sách nền tảng hoặc phạm vi sản phẩm
Người xác nhận và ngày: ...
```

Bản ADR không nhất thiết dài. Giá trị lớn nhất của nó là giúp người đến sau hiểu **vì sao** dự án chọn một kiến trúc, giả định nào đã được kiểm tra và dấu hiệu nào yêu cầu đánh giá lại quyết định.

### Các sai lầm phổ biến

- **Chọn theo xu hướng hoặc theo sở thích đội ngũ:** bỏ qua nhu cầu người dùng và yêu cầu bắt buộc của thiết bị.
- **Đồng nhất “dùng chung code” với “ít công bảo trì”:** không tính cầu nối native, kiểm thử hai OS, thay đổi plugin và CI/CD.
- **Bỏ qua ngoại tuyến và vòng đời:** chỉ kiểm thử kết nối ổn định khi ứng dụng ở tiền cảnh.
- **Hứa chạy nền đúng lịch:** chưa xét hệ điều hành có thể trì hoãn hoặc chặn công việc nền.
- **Dùng điểm số che lấp ràng buộc loại trừ:** phương án được điểm cao vẫn có thể không thực hiện được một tính năng thiết yếu.
- **Không ghi điều chưa biết:** biến giả định về SDK, thiết bị hoặc năng lực đội thành “sự thật” trong kế hoạch.

## 8. Bài tập áp dụng

Một nhóm chuẩn bị làm ứng dụng đặt lịch khám trên Android và iOS. Bản đầu có tìm bác sĩ, đặt/hủy lịch, xem lịch sử, thông báo nhắc lịch và tải một phần dữ liệu đã xem khi mất mạng. Nhóm có bốn lập trình viên web, một lập trình viên Android; chưa có kinh nghiệm iOS. Khách hàng yêu cầu bảo vệ thông tin cá nhân và phát hành thử trên cả hai nền tảng trong một thời hạn ngắn. **Chưa có yêu cầu** sử dụng SDK phần cứng chuyên dụng.

Hãy thực hiện:

1. Viết ít nhất năm câu hỏi cần hỏi khách hàng trước khi lựa chọn công nghệ.
2. Đề xuất ba yêu cầu có tiêu chí nghiệm thu rõ ràng, gồm một yêu cầu offline và một yêu cầu liên quan đến thông báo.
3. Xác định hai rủi ro kỹ thuật cần PoC; so sánh native và ít nhất một hướng đa nền tảng.
4. Đề xuất một hướng triển khai có điều kiện, chỉ ra bằng chứng còn thiếu để chốt.

**Gợi ý tự đối chiếu (không phải đáp án duy nhất):** cần làm rõ phiên bản OS và thiết bị hỗ trợ, dữ liệu nào được lưu offline, quyền xem dữ liệu giữa các tài khoản, thông báo chỉ mang tính nhắc nhở hay là nghĩa vụ phải đến đúng thời điểm, thời hạn và khả năng tuyển/bổ sung nhân sự. Có thể đánh giá React Native nếu kỹ năng JavaScript/TypeScript phù hợp, nhưng cần kiểm tra năng lực mobile thực tế, quản lý quyền, thông báo và lưu trữ bảo mật. Thông báo đẩy có thể đến chậm hoặc bị người dùng tắt; ứng dụng không nên coi một lần đẩy thông báo là bằng chứng người dùng đã nhận đúng lúc. Chốt công nghệ sau thử nghiệm các luồng rủi ro và xác nhận tiêu chí bảo mật, thay vì chỉ dựa vào thành phần nhân sự hiện tại.

## 9. Checklist trước khi chốt native hay đa nền tảng

- [ ] Đã mô tả người dùng, tác vụ cốt lõi và giá trị của bản phát hành đầu.
- [ ] Đã thống nhất Android/iOS, thiết bị thực tế, phạm vi phiên bản OS và kênh phát hành.
- [ ] Đã phân biệt yêu cầu chức năng, chất lượng và ràng buộc bắt buộc.
- [ ] Đã có tiêu chí nghiệm thu đo được cho các luồng quan trọng.
- [ ] Đã phân tích SDK, quyền, vòng đời, offline, đồng bộ và tác vụ nền theo từng OS.
- [ ] Đã kiểm tra bảo mật, dữ liệu cá nhân, khả năng truy cập và vận hành sau phát hành.
- [ ] Đã liệt kê giả định/chỗ chưa biết và thử nghiệm các rủi ro lớn trên thiết bị thật.
- [ ] Đã loại phương án không thể đáp ứng yêu cầu bắt buộc trước khi so sánh điểm số.
- [ ] Đã tính công sức phát triển, tích hợp native, kiểm thử, nâng cấp và bảo trì.
- [ ] Đã ghi quyết định, bằng chứng, người xác nhận và điều kiện xem xét lại.

**Ghi nhớ:** Không có lựa chọn native hoặc đa nền tảng đúng cho mọi ứng dụng. Phương án phù hợp là phương án đáp ứng yêu cầu quan trọng của sản phẩm trên **cả Android và iOS**, với rủi ro đã được kiểm chứng và chi phí vòng đời chấp nhận được.
