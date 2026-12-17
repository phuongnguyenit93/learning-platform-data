# Kiểm thử prototype và cải thiện khả dụng trước khi triển khai

> **Chương:** Thiết kế trải nghiệm  
> **Phạm vi:** Thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; chú ý vòng đời ứng dụng, quyền truy cập thiết bị, trạng thái ngoại tuyến, tác vụ nền và khác biệt giữa triển khai native với đa nền tảng.

Một luồng ứng dụng có thể trông hợp lý trên bản thiết kế nhưng khiến người dùng thật lúng túng: họ không tìm được nút thêm ảnh, tưởng dữ liệu đã được gửi khi mới chỉ lưu trên máy, hoặc rời khỏi màn hình vì không biết ứng dụng đang yêu cầu quyền truy cập để làm gì. Nếu những vấn đề này chỉ được phát hiện sau khi phát triển và phát hành, việc sửa có thể liên quan đến cả thiết kế, mã nguồn, xử lý dữ liệu và tài liệu hướng dẫn.

**Kiểm thử khả dụng (usability testing) với prototype** giúp quan sát người dùng thực hiện nhiệm vụ trên một bản mô phỏng có chủ đích, nhận diện vấn đề trước khi đầu tư vào triển khai đầy đủ. Đây không phải cuộc thi xem bản thiết kế đẹp đến đâu hay buổi hỏi “bạn có thích màn hình này không?”. Mục tiêu là **xem người dùng có hiểu, thao tác và phục hồi sau lỗi để đạt kết quả mong muốn hay không**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn mức độ chi tiết của prototype phù hợp với câu hỏi kiểm thử, đồng thời nhận biết những gì prototype chưa chứng minh được.
2. Xác định người tham gia, tình huống sử dụng, nhiệm vụ và tiêu chí thành công có thể quan sát được.
3. Tổ chức buổi kiểm thử có điều phối, ghi nhận hành vi và phản hồi mà không dẫn dắt người dùng.
4. Đọc kết quả định tính, định lượng một cách thận trọng; phân biệt quan sát, cách diễn giải và giả thuyết về nguyên nhân.
5. Ưu tiên chỉnh sửa, tạo bản prototype mới, kiểm thử lại và chuyển giao quyết định thiết kế cho nhóm Android/iOS.
6. Đưa các tình huống quyền truy cập, mất mạng, quay lại ứng dụng, trợ năng và khác biệt nền tảng vào thiết kế trước khi lập trình.

## 1. Kiểm thử prototype nằm ở đâu trong quy trình thiết kế?

Trong phát triển di động, nhóm thường đi từ nhu cầu người dùng đến luồng tác vụ, phác thảo, prototype, thử nghiệm với người dùng, hoàn thiện đặc tả và triển khai. Đây là quá trình **lặp**: quan sát có thể khiến nhóm quay lại sửa cấu trúc màn hình hoặc thậm chí xem lại cách tổ chức tác vụ.

~~~mermaid
flowchart LR
    A["Nhu cầu và bối cảnh sử dụng"] --> B["Luồng tác vụ"]
    B --> C["Prototype có thể thử"]
    C --> D["Người dùng thực hiện nhiệm vụ"]
    D --> E["Ghi nhận bằng chứng"]
    E --> F["Ưu tiên vấn đề"]
    F --> G["Điều chỉnh thiết kế"]
    G --> C
    F --> H["Chốt những phần đủ bằng chứng"]
    H --> I["Đặc tả cho Android/iOS"]
~~~

### 1.1. Ba loại câu hỏi không nên trộn lẫn

| Loại câu hỏi | Ví dụ | Cách kiểm tra phù hợp |
| --- | --- | --- |
| **Khả dụng** | Người dùng có nhận ra cách lưu biên bản khi mất mạng không? Họ có hiểu trạng thái “Chờ đồng bộ” không? | Giao nhiệm vụ trên prototype, quan sát thao tác và cách giải thích của người dùng. |
| **Khả thi kỹ thuật** | Ảnh chụp có được lưu bền vững sau khi hệ điều hành kết thúc app? Có thể chạy tác vụ nền theo giới hạn Android/iOS? | Proof of Concept (PoC) có mã thật, API hệ điều hành và thiết bị thật. |
| **Chất lượng sản phẩm sau triển khai** | Tỉ lệ crash, thời gian khởi động, độ ổn định đồng bộ và tiêu thụ pin có đạt yêu cầu không? | Kiểm thử tích hợp, hiệu năng, bảo mật, phát hành thử và quan sát vận hành. |

Một prototype bấm được có thể **mô phỏng** màn hình xin quyền camera, hàng đợi đồng bộ hoặc giao diện lỗi mạng, nhưng không tự chứng minh rằng quyền thật đã được cấp hoặc API tác vụ nền sẽ chạy như mong muốn. Vì vậy, các kết luận từ kiểm thử phải ghi rõ phạm vi: **“Người dùng hiểu được luồng mô phỏng”** khác với **“Hệ thống triển khai chạy đúng”**.

## 2. Chọn loại prototype phù hợp với rủi ro cần học

Không phải cứ prototype càng giống sản phẩm cuối cùng thì càng tốt. Mức độ chi tiết nên được chọn theo câu hỏi cần trả lời, chi phí dựng và nguy cơ làm người dùng hiểu sai điều đang được mô phỏng.

| Mức độ | Hình thức | Khi nên dùng | Không nên suy ra |
| --- | --- | --- | --- |
| **Phác thảo/giấy (low fidelity)** | Vẽ màn hình, thẻ giấy, sơ đồ luồng; người điều phối thay màn hình khi người tham gia thao tác. | Kiểm tra cấu trúc thông tin, ý nghĩa nhãn, thứ tự các bước, nhận thức ban đầu. | Không chứng minh thao tác chạm, animation, khả năng đọc trên điện thoại hay hiệu năng. |
| **Wireframe có liên kết** | Khung màn hình tương đối đơn giản, nút chuyển trạng thái và các nhánh luồng chính. | Thử điều hướng, vị trí nút, cách người dùng tìm hành động. | Không thể kết luận về quyền thật, dữ liệu hay tương tác hệ thống. |
| **Prototype độ chi tiết cao** | Giao diện gần giống sản phẩm: nội dung, màu, biểu tượng, phản hồi, trạng thái lỗi, dữ liệu mẫu. | Thử mức độ dễ hiểu, microcopy, phản hồi, thao tác nhiều bước, cảm nhận tổng thể. | Chưa chứng minh độ mượt, trợ năng thực tế, lưu trữ và API native. |
| **Prototype viết mã/vertical slice** | Một luồng nhỏ chạy trên Android/iOS, có thể dùng API thật và thiết bị thật. | Kiểm chứng cử chỉ, bàn phím, permission, vòng đời, cảm biến, offline và giới hạn framework. | Kết quả của một luồng chưa chứng minh toàn bộ sản phẩm đã hoàn chỉnh. |

Có thể kết hợp các mức: dùng bản giấy để chọn cách tổ chức thông tin, bản liên kết để tìm lỗi điều hướng, sau đó xây **một** luồng có mã để kiểm tra rủi ro liên quan camera và lưu trữ ngoại tuyến.

### 2.1. Mô phỏng trạng thái, không chỉ mô phỏng màn hình

Một prototype thực tế cần cho người tham gia thấy *trước*, *trong* và *sau* khi thực hiện hành động:

- **Trạng thái ban đầu:** chưa có dữ liệu, chưa có ảnh, quyền chưa được yêu cầu.
- **Trạng thái đang xử lý:** đang chụp ảnh, đang lưu cục bộ, đang gửi dữ liệu.
- **Trạng thái thành công:** đã lưu trên máy, đã được máy chủ xác nhận; đây là hai kết quả **khác nhau**.
- **Trạng thái lỗi:** mất mạng, không có quyền, ảnh vượt giới hạn, lưu thất bại, đồng bộ thất bại hoặc dữ liệu xung đột.
- **Trạng thái quay lại:** người dùng rời màn hình, app chuyển nền rồi mở lại, phiên đăng nhập hết hạn.

Nếu prototype chỉ vẽ màn hình “Thành công” sau mọi thao tác, nhóm có thể vô tình bỏ qua nơi người dùng gặp khó khăn nhất. Cần thể hiện cả lối thoát và khả năng thử lại, sửa dữ liệu hoặc tiếp tục công việc khác.

## 3. Chuyển mục tiêu nghiên cứu thành câu hỏi kiểm thử

Hãy bắt đầu bằng một quyết định đang cần bằng chứng, ví dụ: **“Nên đặt hành động Lưu tạm ở đâu để nhân viên kỹ thuật hiểu và sử dụng khi không có mạng?”**. Sau đó ghi rõ giả thuyết, nhóm người dùng và cách nhận biết người dùng đã thành công.

### 3.1. Ví dụ một giả thuyết kiểm chứng được

Giả định sản phẩm là ứng dụng ghi nhận kiểm tra thiết bị tại công trường, dùng trên Android và iOS. Nhân viên có thể mất mạng trong nhiều giờ và cần chụp ảnh. Nhóm đang thiết kế hai nút: **Lưu trên thiết bị** và **Gửi biên bản**.

| Thành phần | Nội dung ví dụ |
| --- | --- |
| **Giả thuyết** | Người dùng có thể phân biệt việc lưu cục bộ với việc máy chủ đã nhận biên bản khi giao diện hiển thị trạng thái rõ ràng. |
| **Câu hỏi nghiên cứu** | Khi không có mạng, người dùng có biết thao tác nào để không mất công việc? Họ có nhận ra biên bản còn chờ gửi không? |
| **Hành vi cần quan sát** | Vị trí họ chạm, thời điểm họ dừng, cách họ diễn giải nhãn, hành động khi thấy cảnh báo hoặc lỗi. |
| **Dấu hiệu thành công** | Người dùng lưu biên bản mà không cần nhắc; nhận biết trạng thái chờ; biết cách kiểm tra hoặc thử gửi lại. |
| **Điều cần hỏi thêm** | Người dùng thường làm việc bằng một tay không? Có dùng găng tay? Mạng yếu đến mức nào? Có sử dụng thiết bị chung không? |

Thay vì hỏi “Bạn có thấy nút Lưu rất rõ không?”, hãy giao một nhiệm vụ thực: “Bạn vừa hoàn tất một biên bản trong khu vực không có mạng. Hãy làm sao để công việc của bạn được giữ lại cho lần tiếp theo.” Cách diễn đạt này tránh tiết lộ trực tiếp nhãn mà nhóm muốn thử.

### 3.2. Xác định phạm vi và giả định

Trước buổi thử nghiệm, ghi rõ những tính năng **đã mô phỏng** và những tính năng **chưa hoạt động**. Ví dụ:

> “Bản thử này có thể chuyển màn hình, hiện trạng thái offline và mô phỏng chụp ảnh. Ảnh, mạng và thao tác lưu chỉ là dữ liệu giả lập; chúng tôi đang kiểm tra liệu luồng thao tác có dễ hiểu hay không.”

Thông báo này giúp người tham gia hiểu giới hạn nghiên cứu nhưng không bật mí đáp án của từng nhiệm vụ. Khi muốn kiểm chứng việc người dùng hiểu một nhãn, tránh giải thích ý nghĩa nhãn đó trước khi họ thao tác.

## 4. Tuyển người tham gia và tổ chức buổi kiểm thử

### 4.1. Người tham gia cần giống bối cảnh sử dụng

Không chỉ tuyển đồng nghiệp trong nhóm phát triển. Nếu sản phẩm phục vụ kỹ thuật viên hiện trường, cần ưu tiên người có nhiệm vụ, môi trường và trình độ sử dụng điện thoại gần với nhóm mục tiêu. Có thể phân theo các yếu tố như kinh nghiệm dùng ứng dụng di động, quen hay không quen sản phẩm, Android/iOS, kết nối mạng, nhu cầu trợ năng, độ phức tạp công việc.

**Cỡ mẫu:** với kiểm thử *định tính, khám phá vấn đề*, một vòng nhỏ khoảng **5–8 người phù hợp** có thể hữu ích để phát hiện mẫu hành vi và sửa nhanh. Đây là lựa chọn thực hành, **không phải quy tắc đảm bảo đã tìm thấy mọi lỗi**. Đánh giá nhóm người dùng khác nhau, hiệu ứng hiếm gặp, so sánh hai phương án hoặc kết luận thống kê cần thiết kế và cỡ mẫu riêng. Nếu dữ liệu chỉ có 6 người, không thể khái quát chắc chắn thành “70% người dùng toàn thị trường sẽ làm được”.

Trường hợp có nhóm người dùng khác biệt rõ (nhân viên mới, người rất quen nghiệp vụ, người dùng trình đọc màn hình), cần đảm bảo họ có cơ hội tham gia thích hợp. Không “cộng chung” mọi kết quả để che đi một nhóm gặp vấn đề nghiêm trọng.

### 4.2. Hình thức tiến hành

| Hình thức | Lợi thế | Điểm cần kiểm soát |
| --- | --- | --- |
| **Có điều phối, trực tiếp** | Dễ quan sát tư thế cầm điện thoại, thao tác chạm, môi trường và phản ứng phi ngôn ngữ. | Người điều phối có thể vô thức hướng dẫn; cần quy tắc không gợi ý. |
| **Có điều phối, từ xa** | Thuận tiện với người dùng ở nhiều địa điểm; quan sát qua chia sẻ màn hình hoặc camera theo đồng ý. | Độ trễ, thu nhỏ màn hình, khó quan sát thiết bị thật hoặc thao tác hệ thống. |
| **Tự thực hiện, không điều phối** | Thu được nhiều luồng thao tác trong điều kiện phân tán. | Khó biết vì sao người dùng dừng; prototype phải có hướng dẫn rõ và ghi nhận đủ. |

Với luồng có quyền truy cập, offline và chuyển nền, **kiểm thử trên thiết bị di động thật** mang lại quan sát đáng tin hơn về kích thước chạm, tư thế cầm, bàn phím và điều hướng hệ điều hành. Bản prototype mở trong trình duyệt máy tính phù hợp cho việc thử nội dung hoặc cấu trúc tổng quát, nhưng không thể đại diện đầy đủ cho tương tác trên điện thoại.

### 4.3. Đạo đức nghiên cứu và bảo vệ dữ liệu

Giải thích mục đích buổi thử, việc ghi âm/ghi màn hình (nếu có), cách dùng dữ liệu, quyền từ chối hoặc dừng bất cứ lúc nào. Chỉ ghi hình/âm thanh khi có sự đồng ý rõ ràng. Dùng **tài khoản và dữ liệu giả**, không yêu cầu người tham gia nhập mật khẩu thật, ảnh riêng tư, danh bạ hoặc thông tin nhạy cảm. Tránh để họ bị đánh giá năng lực cá nhân; mục tiêu là cải thiện thiết kế.

Khi tổng hợp, nên dùng mã người tham gia như **P01**, **P02** thay cho tên thật; chỉ lưu thông tin đủ phục vụ nghiên cứu, kiểm soát người có quyền truy cập và thời hạn giữ tài liệu.

## 5. Thiết kế nhiệm vụ và kịch bản kiểm thử

Một nhiệm vụ tốt có **bối cảnh thực tế, mục tiêu rõ và điểm kết thúc quan sát được**, nhưng không chỉ từng nút phải chạm. Với ứng dụng kiểm tra thiết bị, có thể chuẩn bị ba nhiệm vụ:

| Mã | Kịch bản giao cho người tham gia | Dấu hiệu hoàn thành đúng | Trạng thái cần có trong prototype |
| --- | --- | --- | --- |
| **T1 – Lập biên bản** | “Bạn vừa kiểm tra thiết bị A-17. Hãy ghi nhận có vết nứt và đính kèm hai hình minh họa.” | Tìm được màn hình phù hợp, nhập thông tin, thêm hai ảnh mẫu, hoàn thành thao tác. | Biểu mẫu, chọn ảnh, ảnh đã thêm, xác nhận hoặc lỗi. |
| **T2 – Khi không dùng được camera** | “Bạn muốn đính kèm ảnh nhưng lúc này không cấp quyền camera. Hãy hoàn tất công việc theo cách bạn thấy hợp lý.” | Xử lý từ chối quyền, tìm được phương án khả dụng (ví dụ chọn ảnh có sẵn nếu sản phẩm hỗ trợ), không bị mắc kẹt. | Mô phỏng màn hình quyền bị từ chối, lựa chọn khác, giải thích và quay lại. |
| **T3 – Mất mạng và gửi lại** | “Bạn đang ở tầng hầm không có mạng. Hãy giữ lại biên bản vừa nhập và cho biết bạn sẽ kiểm tra ở đâu sau khi kết nối trở lại.” | Lưu cục bộ, xác định trạng thái **Chờ đồng bộ**, biết cách xem/đồng bộ lại khi mạng phục hồi. | Trạng thái offline, lưu cục bộ, hàng đợi, kết nối phục hồi, gửi thành công/lỗi. |

**Lưu ý:** T1–T3 là **ba nhiệm vụ độc lập phục vụ ví dụ kiểm thử**, không có dữ liệu tồn kho bắt buộc phải cộng dồn. Người điều phối cần chuẩn bị trạng thái bắt đầu cho mỗi nhiệm vụ, tránh kết quả của nhiệm vụ trước làm người sau dễ hoặc khó hơn ngoài ý muốn.

### 5.1. Chuẩn hóa điều kiện kiểm thử

Trong mỗi phiên cần thống nhất:

1. Thiết bị và kích thước màn hình, phiên bản prototype, ngôn ngữ UI, hướng dẫn ban đầu.
2. Dữ liệu mẫu (ví dụ mã thiết bị A-17, tình trạng giả lập, ảnh mẫu) và trạng thái bắt đầu.
3. Điều kiện mô phỏng: online/offline, quyền được cấp/từ chối, tài khoản đang đăng nhập.
4. Thời điểm bắt đầu/kết thúc tính thời gian và thế nào là cần “trợ giúp”.
5. Câu hỏi sau nhiệm vụ và cách người quan sát ghi lại sự kiện.

Tránh thay đổi nhãn nút hoặc thứ tự màn hình giữa các người tham gia của **cùng một vòng** mà không ghi nhận phiên bản; nếu sửa giữa chừng, cần tách rõ kết quả theo phiên bản. Nếu mục tiêu là so sánh hai phương án, cân nhắc thứ tự giới thiệu để hạn chế hiệu ứng học từ giao diện đầu tiên.

### 5.2. Kịch bản điều phối gợi ý

~~~text
MỞ ĐẦU
“Chúng tôi đang thử bản thiết kế của ứng dụng, không đánh giá khả năng
sử dụng điện thoại của bạn. Nếu có chỗ khó hiểu, đó là dữ liệu để chúng tôi sửa.”

TRƯỚC NHIỆM VỤ
“Bạn có thể nói ra điều bạn đang tìm kiếm hoặc mong đợi.
Nếu muốn im lặng để thao tác cũng được.”

GIAO VIỆC
Đọc đúng tình huống đã chuẩn bị; không chỉ vị trí nút hay giải thích nhãn.

KHI NGƯỜI THAM GIA DỪNG LẠI
“Bạn đang mong đợi điều gì sẽ xảy ra ở bước này?”
“Bạn sẽ thử làm gì tiếp theo?”

SAU NHIỆM VỤ
“Điều gì làm bạn dễ hoặc khó hoàn thành?”
“Thông báo này có ý nghĩa thế nào với bạn?”

KẾT THÚC
“Cảm ơn bạn. Chúng tôi sẽ dùng các quan sát để chỉnh sửa thiết kế.”
~~~

Nếu người tham gia hỏi “Bấm nút nào?”, người điều phối có thể trả lời trung lập: “Bạn hãy thử cách bạn thường làm; chúng tôi muốn xem cách giao diện hướng dẫn bạn.” Chỉ hỗ trợ khi cần bảo đảm an toàn, bảo vệ quyền lợi hoặc theo quy tắc đã xác định. **Mọi lần trợ giúp đều cần ghi lại**, vì chúng ảnh hưởng đến tiêu chí thành công không cần trợ giúp.

## 6. Đo lường kết quả và ghi nhận bằng chứng

Số liệu bổ sung cho quan sát, không thay thế lý do đằng sau hành vi. Đối với một vòng thử khám phá, nên ưu tiên các phép đo có định nghĩa đơn giản, dễ thống nhất và không yêu cầu suy diễn quá mức.

### 6.1. Các chỉ số hữu ích

| Chỉ số | Cách ghi | Cần cẩn trọng |
| --- | --- | --- |
| **Hoàn thành nhiệm vụ không cần trợ giúp** | Số người đạt tiêu chí / số người thực hiện nhiệm vụ. | Ghi riêng “thành công có trợ giúp”, “thất bại” và “bỏ dở”; không gộp để làm đẹp số. |
| **Thời gian hoàn thành** | Từ lúc bắt đầu nhiệm vụ đến lúc đạt tiêu chí; thường ghi thêm trung vị cho mẫu nhỏ. | Nếu prototype có bước chờ giả, không suy ra hiệu năng thật; nêu rõ đo thời gian thao tác trong bản thử. |
| **Số lỗi và vòng lặp** | Chạm nhầm, quay lại màn hình cũ, thực hiện hành động trái mục tiêu, bị mắc ở một điểm. | Phải định nghĩa lỗi phù hợp; không coi mọi hành vi khám phá là lỗi. |
| **Trợ giúp từ điều phối viên** | Thời điểm, câu nhắc và tác động đến kết quả. | Không dùng kết quả có dẫn dắt như bằng chứng tự tìm được thao tác. |
| **Đánh giá dễ/khó sau nhiệm vụ** | Có thể dùng câu hỏi ngắn hoặc thang 1–7, thống nhất lời hỏi và chiều điểm. | Đây là cảm nhận tự báo cáo, cần đối chiếu hành vi thực. |
| **Phản hồi định tính** | Lời nói nguyên văn ngắn, sự do dự, mong đợi, cách giải thích trạng thái. | Phân biệt trích dẫn và suy luận của người phân tích. |

Ví dụ:

~~~text
Tỷ lệ thành công không cần trợ giúp
  = Số người hoàn thành đúng, không cần gợi ý / Số người được giao nhiệm vụ

Nếu 4 trong 6 người hoàn thành:
  4 / 6 × 100% = 66,7% trong mẫu thử 6 người.
~~~

Đây là **thống kê mô tả cho những người tham gia**, không phải ước lượng chắc chắn cho toàn bộ người dùng. Với mẫu nhỏ, chỉ một người thay đổi kết quả đã khiến tỉ lệ biến động lớn.

Các bộ câu hỏi chuẩn hóa như **System Usability Scale (SUS)** có thể hữu ích nếu sử dụng đúng phương pháp và đủ mục đích nghiên cứu, nhưng không bắt buộc cho mọi thử nghiệm prototype. Đừng đưa một “điểm SUS” lên báo cáo khi chỉ hỏi vài câu cảm nhận hoặc thay đổi thang đo mà không ghi rõ.

### 6.2. Tách quan sát và diễn giải

Một bản ghi chất lượng nên có ba lớp:

| Loại ghi chú | Ví dụ |
| --- | --- |
| **Quan sát trực tiếp** | P03 nhìn nút “Gửi” trong 9 giây, bấm “Quay lại”, sau đó hỏi liệu dữ liệu đã được lưu chưa. |
| **Lời người dùng** | P03: “Tôi không biết gửi thất bại thì phần vừa nhập có còn không.” |
| **Giả thuyết cần kiểm tra** | Thông báo “Không thể gửi” chưa thể hiện dữ liệu vẫn nằm trên máy, nên gây lo lắng. |

Không ghi “P03 không hiểu công nghệ” như một nguyên nhân. Nhận định đó không được chứng minh bằng hành vi và khó chuyển thành sửa thiết kế. Quan sát cụ thể như “không phân biệt Lưu và Gửi” cho phép nhóm thử một cách hiển thị trạng thái khác.

## 7. Ví dụ tổng hợp: từ quan sát đến quyết định sửa thiết kế

Giả sử nhóm thử **một prototype phiên bản V1 với 6 kỹ thuật viên**, mỗi người thực hiện ba nhiệm vụ T1–T3. Bảng dưới là **dữ liệu giả định để minh họa cách phân tích**, không phải kết quả nghiên cứu thực tế.

| Nhiệm vụ | Hoàn thành đúng, không cần trợ giúp | Tỷ lệ trong mẫu | Thời gian trung vị của người hoàn thành | Vấn đề quan sát được |
| --- | ---: | ---: | ---: | --- |
| **T1: Tạo biên bản và thêm ảnh** | 4/6 | 66,7% | 3 phút 40 giây | Hai người không nhận ra biểu tượng thêm ảnh. |
| **T2: Từ chối camera rồi dùng phương án khác** | 3/6 | 50,0% | 2 phút 30 giây | Ba người tưởng từ chối quyền đồng nghĩa không thể tiếp tục. |
| **T3: Lưu offline rồi tìm trạng thái gửi** | 2/6 | 33,3% | 4 phút 10 giây | Bốn người nhầm “Đã lưu” với “Đã gửi”; không tìm thấy hàng đợi. |

Các mốc thời gian trong bảng được giả định là **trung vị của người hoàn thành thành công**, nhằm tránh trộn thời gian của nhiệm vụ bị bỏ dở với thời gian hoàn thành. Không so sánh trực tiếp mốc thời gian giữa T1, T2 và T3 để suy ra nhiệm vụ nào “nhanh hơn” vì mục tiêu và độ phức tạp khác nhau.

### 7.1. Gom nhóm vấn đề theo tác động

| Mã vấn đề | Bằng chứng giả định | Ảnh hưởng đến nhiệm vụ | Hướng sửa cần thử |
| --- | --- | --- | --- |
| **UX-01** | 2/6 không nhận ra biểu tượng hình kẹp giấy là “thêm ảnh”. | Không hoàn tất biên bản có ảnh. | Dùng nút có nhãn “Thêm ảnh”; kiểm tra lại độ dễ thấy và khả năng chạm. |
| **UX-02** | 3/6 dừng sau khi từ chối camera. | Người dùng không biết có thể tiếp tục bằng ảnh có sẵn. | Hiển thị lời giải thích và hành động “Chọn ảnh từ thư viện” nếu sản phẩm hỗ trợ. |
| **UX-03** | 4/6 hiểu “Đã lưu” là máy chủ đã nhận. | Có nguy cơ người dùng rời app khi biên bản chưa được gửi. | Phân biệt “Đã lưu trên thiết bị – Chờ đồng bộ” với “Đã đồng bộ”; tạo lối xem hàng đợi. |

Khi ưu tiên, có thể xét **mức độ ảnh hưởng**, **số người gặp**, **nguy cơ mất dữ liệu hoặc vi phạm quyền**, **chi phí sửa** và **độ tin cậy của bằng chứng**. Số người gặp ít không làm vấn đề trở nên không quan trọng nếu nó có thể khiến mất dữ liệu, lộ thông tin hoặc chặn thao tác quan trọng.

Ví dụ, **UX-03 nên được ưu tiên cao** vì ảnh hưởng đến độ tin cậy của biên bản dù việc đổi nhãn có vẻ nhỏ. Tuy nhiên, chỉ đổi chữ không đủ nếu hệ thống chưa có trạng thái “đã lưu cục bộ/đã được máy chủ xác nhận”. Nhóm phải thống nhất cả thiết kế trạng thái và hợp đồng xử lý dữ liệu khi triển khai.

### 7.2. Ghi quyết định có khả năng kiểm chứng lại

~~~text
Quyết định thiết kế UX-03
Vấn đề: Người dùng hiểu "Đã lưu" là "Đã gửi".
Bằng chứng: 4/6 người tham gia V1 hiểu sai trong T3.
Giả thuyết: Hiển thị trạng thái cụ thể theo nơi lưu sẽ giảm nhầm lẫn.

Thay đổi V2:
- Trạng thái 1: "Đã lưu trên thiết bị".
- Trạng thái 2: "Chờ đồng bộ" + số bản ghi đang chờ.
- Trạng thái 3: "Đang gửi".
- Trạng thái 4: "Đã đồng bộ" khi máy chủ xác nhận.
- Trạng thái 5: "Gửi thất bại – Dữ liệu vẫn lưu trên thiết bị" + cách thử lại.

Cách xác minh:
- Giao lại nhiệm vụ offline, không nhắc tên nhãn.
- Yêu cầu người tham gia giải thích dữ liệu đang ở đâu.
- Quan sát họ có tìm được danh sách chờ đồng bộ hay không.
~~~

Một thay đổi thiết kế tốt phải đi kèm **điều kiện để biết nó có giải quyết đúng vấn đề không**. Nếu chỉ đổi màu nút rồi hỏi “Bạn thấy đẹp hơn không?”, nhóm chưa kiểm chứng giả thuyết về hiểu sai trạng thái.

## 8. Cải tiến prototype và kiểm thử vòng tiếp theo

Quy trình cải tiến có thể triển khai theo sáu bước:

1. **Chuẩn hóa phát hiện:** gom hành vi giống nhau, liên kết minh chứng với nhiệm vụ và phiên bản prototype.
2. **Xác định tác động:** vấn đề chặn tác vụ, gây hiểu sai, tạo nguy cơ dữ liệu, ảnh hưởng trợ năng hay chỉ là bất tiện nhỏ?
3. **Nêu giả thuyết sửa:** ví dụ “đổi biểu tượng không nhãn thành nút có chữ sẽ giúp nhận ra thao tác thêm ảnh”.
4. **Thiết kế phương án V2:** bổ sung trạng thái và các nhánh mà V1 thiếu; sửa nội dung, điều hướng hoặc bố cục phù hợp.
5. **Kiểm thử lại với nhiệm vụ tương đương:** tránh vô tình dạy người tham gia đáp án rồi tính đó là thành công; ghi ai đã xem V1.
6. **Ra quyết định:** chấp nhận thay đổi, tiếp tục lặp hoặc đưa vấn đề cần API thật sang PoC kỹ thuật.

Không nên đặt mục tiêu “không ai gặp lỗi trong một vòng rất nhỏ” như bảo đảm chất lượng. Cần xác định **ngưỡng chấp nhận của dự án**, mức độ rủi ro và những điểm còn thiếu dữ liệu.

### 8.1. So sánh trước/sau đúng cách

Giả sử V2 được thử với một **nhóm sáu người khác**, có đặc điểm tuyển chọn tương đương. Ví dụ giả định:

| Chỉ số nhiệm vụ T3 | V1: 6 người | V2: 6 người |
| --- | ---: | ---: |
| Hoàn thành không cần trợ giúp | 2/6 | 5/6 |
| Giải thích đúng “Chờ đồng bộ” | 2/6 | 6/6 |
| Người không tìm thấy chỗ xem hàng đợi | 4/6 | 1/6 |

Kết quả ví dụ cho thấy **tín hiệu tích cực trong hai vòng thử**, chưa chứng minh bằng kiểm định thống kê rằng V2 tốt hơn ở mọi người dùng. Đặc biệt, cần xem từng người thuộc nhóm mới hay cũ, thiết bị và nhiệm vụ có tương đương không, người điều phối có thay đổi cách hỗ trợ không. Nếu dùng **cùng người tham gia**, phải ghi rõ hiệu ứng học tập có thể góp phần cải thiện kết quả.

Đối với giao diện có hai phương án, thử ngẫu nhiên có kiểm soát hoặc thử lần lượt với thứ tự cân bằng có thể giảm sai lệch trong phạm vi thiết kế nghiên cứu. Tuy nhiên, với mẫu nhỏ phục vụ phát hiện vấn đề, **bằng chứng hành vi cụ thể** thường hữu ích hơn việc cố tuyên bố phương án “thắng” bằng phần trăm.

## 9. Đặc thù Android và iOS phải đưa vào prototype

Một màn hình giống nhau về màu sắc chưa chắc có trải nghiệm giống nhau trên Android và iOS. Hệ điều hành có mô hình điều hướng, bàn phím, cử chỉ quay lại, thông báo hệ thống, quyền truy cập và khả năng truy cập khác nhau. Nếu dùng Flutter, React Native hay một giải pháp đa nền tảng, nhóm vẫn cần kiểm tra riêng từng nền tảng.

### 9.1. Điều hướng, vùng chạm và khả năng đọc

| Điểm cần xem | Cách kiểm thử trước triển khai |
| --- | --- |
| **Điều hướng quay lại** | Người dùng hiểu nút/cử chỉ Back trên Android và cách quay lại theo mô hình điều hướng iOS không? Dữ liệu form có được giữ theo kỳ vọng? |
| **Bàn phím** | Khi nhập biên bản dài, nút Lưu còn nhìn thấy không? Có thể đóng bàn phím? Thao tác chọn ảnh có che khuất dữ liệu đang nhập không? |
| **Màn hình nhỏ và kích thước chữ lớn** | Nội dung, nhãn và hành động có đọc được, không bị cắt hoặc chồng lấp? Tình huống cần cuộn và phục hồi vị trí cuộn có rõ không? |
| **Vùng chạm, thao tác một tay** | Nút chính có dễ chạm, đủ khoảng cách với hành động nguy hiểm và nằm ở vị trí phù hợp? |
| **Trợ năng** | Nhãn có ý nghĩa khi dùng trình đọc màn hình? Trạng thái có chỉ phân biệt bằng màu không? Thứ tự tập trung và thông báo lỗi có dễ hiểu? |
| **Thông báo và hộp thoại hệ thống** | Ngôn ngữ giải thích quyền của app có khớp với lời nhắc hệ thống? Người dùng hiểu đường quay lại khi từ chối? |

Prototype hình ảnh cho phép thử **khả năng hiểu thông tin**, nhưng không thể thay thế kiểm tra bằng **TalkBack trên Android** hoặc **VoiceOver trên iOS** nếu prototype không cung cấp các thuộc tính trợ năng thật. Với rủi ro lớn về accessibility, nên có một bản giao diện được viết mã để thử focus order, semantics, dynamic text và các điều khiển native.

### 9.2. Xin quyền đúng thời điểm và thiết kế đường từ chối

Ví dụ luồng chụp ảnh:

~~~mermaid
flowchart TD
    A["Người dùng chọn Thêm ảnh"] --> B["Giải thích vì sao cần camera (nếu phù hợp)"]
    B --> C{"Có thể dùng camera?"}
    C -->|Được phép| D["Mở camera / chụp ảnh"]
    C -->|Không cho phép| E["Giải thích trạng thái và lựa chọn khác"]
    E --> F{"Có ảnh sẵn và được hỗ trợ?"}
    F -->|Có| G["Chọn ảnh có sẵn"]
    F -->|Không| H["Tiếp tục không ảnh hoặc hướng dẫn cấp quyền theo nhu cầu"]
    D --> I["Xác nhận ảnh"]
    G --> I
    I --> J["Lưu ảnh vào nơi phù hợp"]
~~~

Trong prototype có thể mô phỏng **các nhánh quyết định** và xem lời giải thích có dễ hiểu không. Khi triển khai, màn hình hệ thống thật có thể khác theo phiên bản, trạng thái quyền và hệ điều hành. Android/iOS đều có những trường hợp quyền bị từ chối, bị thu hồi hoặc chỉ cho truy cập một phần; không thể giả định app luôn mở lại được hộp thoại xin quyền.

**Quy tắc thiết kế:** quyền được yêu cầu khi người dùng hiểu mục đích của hành động; khi bị từ chối, ứng dụng giải thích hệ quả và cung cấp lối tiếp tục hợp lệ. Không nên tạo một màn hình chặn hoàn toàn sản phẩm chỉ vì người dùng từ chối quyền không thiết yếu.

### 9.3. Offline, trạng thái lưu và vòng đời ứng dụng

Đối với ứng dụng hiện trường, bản mô phỏng nên biểu diễn chuỗi trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> DangNhap
    DangNhap --> DangLuu: Chọn Lưu biên bản
    DangLuu --> ChoDongBo: Đã ghi cục bộ thành công
    DangLuu --> LoiLuu: Lưu cục bộ thất bại
    LoiLuu --> DangLuu: Thử lại
    ChoDongBo --> DangGui: Có mạng và bắt đầu gửi
    DangGui --> DaDongBo: Máy chủ xác nhận
    DangGui --> ChoDongBo: Lỗi mạng / cần thử lại
    DaDongBo --> [*]
~~~

Trong prototype, mỗi trạng thái cần có **thông điệp dễ hiểu**, khả năng người dùng quay lại màn hình trước và đường xử lý lỗi. Trong mã thật, chuyển **DangLuu → ChoDongBo** chỉ hợp lệ khi tầng lưu trữ xác nhận đã ghi dữ liệu; chuyển **DangGui → DaDongBo** chỉ hợp lệ khi có xác nhận của máy chủ. Trạng thái hiển thị phải phản ánh sự thật hệ thống, không chỉ là animation.

Vòng đời ứng dụng còn bao gồm xoay màn hình, khóa thiết bị, chuyển sang ứng dụng khác, hệ thống thu hồi tài nguyên và người dùng quay lại. Khi thử một prototype dạng màn hình liên kết, có thể hỏi: “Nếu đang nhập dở rồi nhận cuộc gọi, bạn kỳ vọng điều gì khi quay lại?” Đó là **nghiên cứu kỳ vọng**; tính bền vững thực tế phải được chứng minh sau này với lưu trữ và lifecycle của Android/iOS.

### 9.4. Native và đa nền tảng: cùng mục tiêu, khác điểm kiểm chứng

| Cách triển khai | Hệ quả đối với việc thử prototype |
| --- | --- |
| **Native Android (Kotlin/Compose/Views)** | Nên kiểm tra mẫu điều hướng, hành vi Back, Material components, quyền và tương tác với API Android trên thiết bị mục tiêu. |
| **Native iOS (Swift/SwiftUI/UIKit)** | Nên kiểm tra kỳ vọng điều hướng iOS, cử chỉ, bàn phím, hộp thoại hệ thống và quy ước thành phần iOS. |
| **Flutter/React Native** | Dù chia sẻ UI và logic, cần chạy thử cả Android và iOS; khác biệt bàn phím, accessibility, permission/plugin và vòng đời vẫn có thể xuất hiện. |
| **Hybrid/WebView/PWA** | Cần thử cảm giác chạm, focus, bàn phím, vùng an toàn, màn hình mất mạng và phạm vi Web APIs; không coi prototype web trên máy tính là bằng chứng về app mobile. |

Không nhất thiết thiết kế **hai giao diện hoàn toàn khác**. Hãy giữ nhất quán mục tiêu, từ ngữ và mô hình dữ liệu, rồi điều chỉnh tương tác nơi kỳ vọng người dùng hoặc API hệ điều hành thực sự khác nhau.

## 10. Chuyển kết quả kiểm thử thành yêu cầu triển khai

Đầu ra của kiểm thử không chỉ là bảng ảnh chụp màn hình có ghi chú. Nhóm cần một **gói bàn giao** đủ để người thiết kế, Android developer, iOS developer, tester và người quản lý sản phẩm hiểu quyết định.

### 10.1. Mỗi luồng quan trọng cần có gì?

| Hiện vật bàn giao | Nội dung |
| --- | --- |
| **Bản đồ tác vụ** | Điểm bắt đầu, hành động chính, các nhánh từ chối quyền, lỗi, hủy, quay lại và hoàn thành. |
| **Prototype/thiết kế cuối** | Liên kết đúng phiên bản đã được thử và các trạng thái, kích thước thiết bị đã xem xét. |
| **Quy tắc nội dung** | Nhãn, thông báo, giải thích trạng thái, cách báo lỗi và lựa chọn phục hồi. |
| **Đặc tả trạng thái** | Khi nào xuất hiện “Đang lưu”, “Chờ đồng bộ”, “Đã đồng bộ”, “Gửi thất bại”; dữ liệu nguồn cho từng trạng thái. |
| **Khác biệt nền tảng** | Những chỗ Android/iOS cần hành vi hoặc API riêng; điều gì được chia sẻ nếu dùng framework đa nền tảng. |
| **Yêu cầu trợ năng** | Semantics/nhãn, thứ tự focus, khả năng đọc với chữ lớn, thông báo lỗi và hỗ trợ thao tác. |
| **Bằng chứng thử nghiệm** | Mục tiêu, phương pháp, mẫu, nhiệm vụ, số liệu, quan sát, mức độ tin cậy, vấn đề tồn đọng. |
| **Tiêu chí nghiệm thu** | Mệnh đề có thể kiểm tra ở app thật, bao gồm các đường thất bại và vòng đời. |

### 10.2. Ví dụ tiêu chí nghiệm thu rõ ràng

Ví dụ cho hành động **Lưu biên bản khi offline**:

- Khi không có mạng, người dùng vẫn có thể chọn **Lưu trên thiết bị** nếu dữ liệu đáp ứng yêu cầu kiểm tra đầu vào.
- Nếu lưu cục bộ thành công, UI hiển thị **“Đã lưu trên thiết bị – Chờ đồng bộ”**, không hiển thị “Đã đồng bộ”.
- Nếu thao tác lưu cục bộ thất bại, UI thông báo lỗi và hướng phục hồi phù hợp; không báo thành công giả.
- Khi người dùng đóng/mở lại ứng dụng theo điều kiện được hỗ trợ, biên bản và ảnh đã lưu còn truy cập được.
- Khi có kết nối và việc gửi được kích hoạt, UI chuyển sang **“Đang gửi”**; chỉ chuyển **“Đã đồng bộ”** sau khi máy chủ xác nhận.
- Khi gửi thất bại, dữ liệu còn ở trạng thái chờ/lỗi có thể thử lại theo cơ chế của hệ thống; tránh tạo biên bản trùng.

Ba tiêu chí đầu có thể được **thử về tính dễ hiểu trên prototype**. Những tiêu chí về lưu bền vững, API gửi dữ liệu và idempotency phải được **kiểm chứng bằng phần mềm hoạt động thật**. Nếu nhóm ghi chung tất cả là “Prototype PASS” sẽ làm sai mức bằng chứng.

### 10.3. Mẫu phiếu ghi vấn đề và quyết định

~~~text
ID vấn đề: UX-03
Phiên bản prototype: V1
Nhiệm vụ: T3 - Lưu offline và gửi lại
Bối cảnh: Biên bản có ảnh; mạng giả lập đã mất

Quan sát: P01, P02, P04, P06 diễn giải "Đã lưu" là đã gửi lên máy chủ.
Phản hồi nguyên văn: [trích dẫn đã được đồng ý sử dụng]
Tác động: Có thể rời luồng với niềm tin sai về tình trạng biên bản.
Mức ưu tiên: Cao (dựa trên ảnh hưởng nghiệp vụ và tần suất trong mẫu).
Giả thuyết: Tách trạng thái lưu cục bộ và đồng bộ sẽ giảm hiểu sai.
Thay đổi: V2 có "Đã lưu trên thiết bị", "Chờ đồng bộ", danh sách chờ.
Xác minh: Thử lại T3; hỏi người tham gia dữ liệu đang ở đâu.
Tồn đọng kỹ thuật: API trạng thái đồng bộ thực và lưu trữ bền vững.
Người chịu trách nhiệm: [vai trò được nhóm chỉ định]
Kết quả vòng sau: [điền sau khi kiểm thử]
~~~

Trong sản phẩm thực tế, dùng mã vấn đề, tên vai trò và đường dẫn liên kết theo hệ thống quản lý công việc của nhóm. Mục tiêu là **truy vết từ vấn đề quan sát được đến thiết kế và cách nghiệm thu**, không chỉ tạo thêm tài liệu.

## 11. Các sai lầm phổ biến và cách tránh

| Sai lầm | Điều gì xảy ra? | Cách cải thiện |
| --- | --- | --- |
| Hỏi “Bạn có thích thiết kế này không?” thay cho giao nhiệm vụ. | Thu được ý kiến chung, bỏ sót thao tác gây lỗi. | Cho người dùng thực hiện mục tiêu cụ thể và quan sát hành vi. |
| Điều phối viên vô thức hướng dẫn. | Tỷ lệ hoàn thành bị thổi phồng. | Dùng kịch bản trung lập; ghi mọi lần trợ giúp. |
| Chỉ thử luồng thành công. | Bỏ sót quyền từ chối, mất mạng, lỗi lưu và trạng thái quay lại. | Thiết kế nhánh lỗi/khôi phục ngay trong prototype. |
| Dùng mẫu thuận tiện không đại diện cho bối cảnh. | Không phát hiện khó khăn của người dùng thật. | Tuyển theo nhiệm vụ, điều kiện sử dụng và nhu cầu trợ năng. |
| Suy diễn kết quả 5–6 người thành tỷ lệ toàn bộ thị trường. | Kết luận quá chắc chắn so với dữ liệu. | Mô tả đúng quy mô mẫu, hành vi và giới hạn. |
| Chỉ đổi màu/biểu tượng mà không nêu giả thuyết. | Có thể không sửa được nguyên nhân. | Liên kết thay đổi với một vấn đề quan sát và cách kiểm chứng lại. |
| Coi prototype bấm được là bằng chứng chạy nền/offline. | Hiểu sai rủi ro kỹ thuật khi triển khai. | Chuyển API, lưu bền vững, lifecycle và hiệu năng sang PoC/test thật. |
| Bỏ qua khác biệt Android/iOS và trợ năng. | Đến lúc phát triển mới phát hiện điều hướng hoặc tương tác không phù hợp. | Thử theo từng nền tảng, có người dùng và công cụ trợ năng phù hợp. |
| Sửa sau thử nhưng không kiểm tra lại. | Không biết vấn đề đã được giải quyết hay chuyển sang chỗ khác. | Kiểm thử V2 với nhiệm vụ tương đương và ghi lại kết quả. |

## 12. Bài tập vận dụng

Bạn phụ trách UX cho ứng dụng bảo trì thiết bị trên Android và iOS. Nhân viên cần nhập biên bản kiểm tra, đính kèm tối đa **3 ảnh** và làm việc tại nơi sóng yếu. Nhóm dự kiến dùng giải pháp đa nền tảng để chia sẻ giao diện và nghiệp vụ, nhưng thao tác camera, quyền truy cập và lưu trữ ngoại tuyến vẫn phải phù hợp từng hệ điều hành. Bản prototype hiện tại có nút “Lưu”, thông báo “Hoàn tất” và một biểu tượng nhỏ để mở ảnh; chưa có màn hình thể hiện dữ liệu đang chờ gửi.

### Nhiệm vụ

1. Viết **ba câu hỏi nghiên cứu** về thao tác thêm ảnh, nhận thức trạng thái ngoại tuyến và cách phục hồi khi quyền camera bị từ chối.
2. Soạn **ba nhiệm vụ thử nghiệm** có bối cảnh, mục tiêu và dấu hiệu thành công. Không chỉ trực tiếp vị trí nút hoặc dùng đúng tên nhãn mà bạn muốn kiểm tra.
3. Chọn loại prototype phù hợp cho vòng đầu. Liệt kê các trạng thái cần mô phỏng và các điều không thể kết luận chỉ từ prototype.
4. Lập kế hoạch một vòng thử với **6 người tham gia giả định**: tiêu chí tuyển, thiết bị, thời lượng, cách xin đồng ý và cách ghi dữ liệu. Nêu giới hạn khi suy rộng kết quả.
5. Giả sử trong 6 người có **4 người nhầm “Lưu” là đã gửi**, **2 người không tìm thấy thao tác thêm ảnh** và **3 người mắc kẹt sau khi từ chối camera**. Hãy gom vấn đề, xác định thứ tự sửa, đề xuất giao diện V2 và cách thử lại.
6. Viết tối thiểu **bốn tiêu chí nghiệm thu** để bàn giao cho Android/iOS; đánh dấu tiêu chí nào kiểm tra được ở prototype và tiêu chí nào cần app thật.

### Gợi ý tự đối chiếu

Một bài làm tốt sẽ nhận ra việc **lưu trên thiết bị khác với được máy chủ xác nhận**, thiết kế được thông báo trạng thái đủ rõ, có đường tiếp tục khi từ chối quyền, phân biệt kiểm thử khả dụng với kiểm thử kỹ thuật và mô tả cách xác minh lại sau khi sửa. Với số liệu của sáu người, chỉ có thể nói “4/6 người trong vòng thử giả định nhầm trạng thái”, chưa thể suy ra chính xác tỷ lệ ngoài thực tế. Không nên chỉ đề xuất “đổi màu nút” mà bỏ qua luồng dữ liệu và các trạng thái.

## 13. Checklist trước khi chuyển sang triển khai

- [ ] Mỗi câu hỏi nghiên cứu dẫn đến một quyết định thiết kế cần bằng chứng.
- [ ] Prototype có điểm bắt đầu, đường hoàn thành, nhánh từ chối, lỗi, offline và phục hồi phù hợp.
- [ ] Người tham gia phù hợp bối cảnh; đã giải thích mục đích, quyền tham gia và cách xử lý dữ liệu.
- [ ] Nhiệm vụ trung lập, có tiêu chí hoàn thành và hướng dẫn điều phối nhất quán.
- [ ] Đã quan sát trên thiết bị di động và xét đến Android/iOS, chữ lớn, vùng chạm, điều hướng, trợ năng.
- [ ] Báo cáo tách hành vi thực, lời người dùng, giả thuyết và số liệu trong đúng phạm vi mẫu.
- [ ] Các vấn đề có tác động cao đã được ưu tiên; thay đổi V2 có kế hoạch thử lại.
- [ ] Trạng thái quyền, lưu cục bộ, hàng đợi đồng bộ, lỗi và xác nhận máy chủ có đặc tả rõ.
- [ ] Các giới hạn không thể chứng minh bằng prototype được chuyển thành PoC hoặc tiêu chí nghiệm thu kỹ thuật.
- [ ] Nhóm triển khai có bản thiết kế, bằng chứng, trạng thái, ngoại lệ và quyết định dành riêng cho từng nền tảng.

## 14. Tài liệu tham khảo

Các nguồn dưới đây hữu ích để đối chiếu quy ước giao diện và xây dựng phương pháp kiểm thử phù hợp với dự án:

- [Android Developers – Design for Android](https://developer.android.com/design) và [Accessibility](https://developer.android.com/guide/topics/ui/accessibility) — mẫu tương tác, tính khả dụng và trợ năng trên Android.
- [Apple Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/) và [Apple Accessibility](https://developer.apple.com/accessibility/) — nguyên tắc giao diện, điều hướng, tương tác và trợ năng trên hệ sinh thái Apple.
- [W3C Web Content Accessibility Guidelines (WCAG)](https://www.w3.org/WAI/standards-guidelines/wcag/) — nguyên tắc trợ năng có thể tham khảo cho nội dung và tương tác số; cần áp dụng đúng phạm vi native/web.
- [Nielsen Norman Group – Usability Testing](https://www.nngroup.com/articles/usability-testing-101/) — kiến thức nền về cách tổ chức thử nghiệm khả dụng và phân tích quan sát.

**Điểm cốt lõi:** kiểm thử prototype có giá trị khi kết quả dẫn đến một quyết định có thể kiểm tra lại. Trong phát triển Android/iOS, thiết kế tốt còn phải thể hiện rõ giới hạn của hệ điều hành và trạng thái dữ liệu: người dùng hiểu được điều gì đã xảy ra, điều gì còn chờ và họ có thể làm gì tiếp theo trước khi nhóm bắt đầu triển khai đầy đủ.
