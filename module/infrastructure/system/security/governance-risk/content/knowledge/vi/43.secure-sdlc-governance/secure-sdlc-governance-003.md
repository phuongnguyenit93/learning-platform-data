# Threat modeling gate

Trong vòng đời phát triển phần mềm an toàn (Secure SDLC), nhóm dự án cần nhận diện rủi ro bảo mật từ khi hình thành ý tưởng và thiết kế, thay vì đợi đến khi kiểm thử hoặc vận hành mới tìm kiếm điểm yếu. Threat modeling là hoạt động phân tích có cấu trúc để hiểu hệ thống, xác định tài sản cần bảo vệ, nhận diện mối đe dọa và đường tấn công, đánh giá rủi ro, rồi xác định yêu cầu hoặc biện pháp xử lý phù hợp.

Threat modeling gate là điểm kiểm soát trong quy trình phát triển, tại đó dự án phải cung cấp kết quả threat modeling đủ chất lượng trước khi được chuyển sang một giai đoạn quan trọng tiếp theo, chẳng hạn phê duyệt thiết kế, bắt đầu triển khai, phát hành hoặc đưa thay đổi có ảnh hưởng lớn vào sản xuất. Gate giúp tổ chức kiểm tra rằng các rủi ro đáng kể đã được nhận diện, có người chịu trách nhiệm, có phương án xử lý và có quyết định rõ ràng đối với phần rủi ro còn lại.

Gate không phải một buổi họp hoặc biểu mẫu ký tên. Nó là cơ chế quản trị có tiêu chí, bằng chứng, thẩm quyền quyết định, quy trình ngoại lệ và điều kiện mở lại khi thiết kế thay đổi. Bài học này trình bày cách xây dựng và vận hành threat modeling gate trong Secure SDLC, từ xác định phạm vi, lập mô hình hệ thống, phân tích mối đe dọa, đánh giá rủi ro đến phê duyệt và theo dõi hành động.

## 1. Threat modeling và threat modeling gate

**Threat modeling** là quá trình xem xét một hệ thống từ góc nhìn của tài sản, tác nhân đe dọa, bề mặt tấn công, ranh giới tin cậy, điểm yếu và hậu quả có thể xảy ra. Kết quả thường gồm mô hình luồng dữ liệu, danh sách mối đe dọa, kịch bản tấn công, yêu cầu bảo mật, biện pháp giảm thiểu và các rủi ro còn lại.

**Threat modeling gate** là một cổng quyết định trong SDLC. Gate kiểm tra rằng hoạt động threat modeling đã được thực hiện ở mức phù hợp với độ rủi ro của thay đổi và kết quả đã được xử lý theo quy định. Người có thẩm quyền xem xét bằng chứng và quyết định cho phép chuyển giai đoạn, yêu cầu bổ sung, đặt điều kiện hoặc từ chối chuyển tiếp.

Hai khái niệm có liên quan nhưng có mục đích khác nhau:

| Hoạt động | Câu hỏi chính | Kết quả điển hình |
|---|---|---|
| Threat modeling | Hệ thống có thể bị tấn công hoặc sử dụng sai theo cách nào? | Mô hình hệ thống, mối đe dọa, kịch bản, yêu cầu và biện pháp xử lý |
| Security review | Thiết kế hoặc triển khai có đáp ứng yêu cầu bảo mật không? | Nhận xét, phát hiện, khuyến nghị và quyết định xử lý |
| Security testing | Hệ thống có điểm yếu có thể xác minh bằng kiểm thử không? | Kết quả SAST, DAST, SCA, kiểm thử xâm nhập và kiểm thử cấu hình |
| Threat modeling gate | Bằng chứng và quyết định cần thiết đã đủ để chuyển giai đoạn chưa? | Quyết định pass, conditional pass, rework hoặc exception |

Threat modeling không thay thế kiểm thử bảo mật. Một mô hình có thể dự đoán rằng API dễ bị lạm dụng do thiếu kiểm soát quyền, nhưng kiểm thử vẫn cần xác minh cách API thực sự xử lý yêu cầu. Ngược lại, công cụ quét mã có thể phát hiện một thư viện lỗi thời nhưng không tự hiểu đầy đủ tác động nghiệp vụ của đường truy cập mà thư viện đó hỗ trợ.

Gate cần áp dụng theo mức độ rủi ro. Một thay đổi giao diện tĩnh không xử lý dữ liệu hoặc xác thực có thể chỉ cần sàng lọc ngắn. Một dịch vụ xử lý dữ liệu cá nhân, tích hợp thanh toán, sử dụng quyền quản trị hoặc mở API ra Internet cần phân tích sâu hơn. Mục tiêu là dành độ sâu tương xứng với tác động và độ phức tạp của hệ thống.

## 2. Mục tiêu quản trị của gate

Threat modeling gate giúp tổ chức:

- **Đưa bảo mật vào quyết định thiết kế:** Nhận diện vấn đề trước khi kiến trúc và hợp đồng kỹ thuật trở nên khó thay đổi.
- **Làm rõ rủi ro và trách nhiệm:** Chỉ ra tài sản, kịch bản, chủ sở hữu rủi ro, nhóm thực hiện biện pháp và cấp có thẩm quyền chấp nhận rủi ro.
- **Chuyển mối đe dọa thành yêu cầu:** Mỗi kịch bản đáng kể cần dẫn đến yêu cầu bảo mật, biện pháp kiểm soát, hành động xử lý hoặc quyết định có căn cứ.
- **Tạo tiêu chí chuyển giai đoạn nhất quán:** Các dự án được đánh giá theo một bộ tiêu chí công khai, có thể điều chỉnh theo phân loại rủi ro.
- **Giảm chi phí sửa lỗi muộn:** Những vấn đề về ranh giới tin cậy, xác thực, phân quyền, lưu trữ hoặc chia sẻ dữ liệu thường khó sửa hơn khi hệ thống đã phát hành.
- **Tạo bằng chứng kiểm toán:** Tổ chức có thể truy vết từ kiến trúc và kịch bản đe dọa đến quyết định, hành động, kiểm thử và người phê duyệt.
- **Duy trì rủi ro trong suốt vòng đời:** Threat model có thể được cập nhật khi tính năng, tích hợp, dữ liệu, nhà cung cấp hoặc môi trường triển khai thay đổi.

Gate cũng hỗ trợ kết nối Secure SDLC với quản trị rủi ro doanh nghiệp. Rủi ro kỹ thuật có thể được ghi nhận trong backlog hoặc hệ thống quản lý lỗ hổng; rủi ro có ảnh hưởng đến mục tiêu, nghĩa vụ hoặc khẩu vị rủi ro cần được liên kết với risk register và đưa đến đúng cấp quản lý.

## 3. Vị trí của threat modeling trong Secure SDLC

Threat modeling nên bắt đầu khi nhóm có đủ thông tin về mục tiêu, dữ liệu, người dùng và kiến trúc dự kiến. Việc phân tích tiếp tục khi thiết kế thay đổi và được xem xét lại khi có thay đổi đáng kể trong triển khai hoặc vận hành.

| Giai đoạn SDLC | Hoạt động threat modeling | Bằng chứng hoặc quyết định |
|---|---|---|
| Ý tưởng và yêu cầu | Sàng lọc dữ liệu, mức độ quan trọng, người dùng, tích hợp và tác động | Quyết định có cần threat modeling đầy đủ; phạm vi ban đầu |
| Kiến trúc và thiết kế | Lập sơ đồ luồng dữ liệu, ranh giới tin cậy, tài sản, mối đe dọa và yêu cầu bảo mật | Threat model; yêu cầu bảo mật; gate phê duyệt thiết kế |
| Lập kế hoạch triển khai | Chuyển biện pháp thành công việc, người phụ trách và tiêu chí nghiệm thu | Backlog bảo mật; kế hoạch xử lý rủi ro |
| Phát triển | Cập nhật khi có thành phần, endpoint, quyền hoặc luồng dữ liệu mới | Phiên bản threat model; liên kết thay đổi |
| Kiểm thử | Xác minh biện pháp và kịch bản trọng yếu | Kết quả kiểm thử; bằng chứng khắc phục |
| Phát hành | Rà soát rủi ro còn lại, ngoại lệ và điều kiện phát hành | Quyết định release gate |
| Vận hành | Cập nhật theo sự cố, lỗ hổng, thay đổi kiến trúc hoặc mối đe dọa mới | Rà soát lại threat model; hành động cải tiến |
| Ngừng dịch vụ | Xem xét dữ liệu, thông tin xác thực, tích hợp và tài sản cần thu hồi | Kế hoạch xóa, thu hồi quyền và đóng kết nối |

Một gate thiết kế thường kiểm tra chất lượng phân tích và tính đầy đủ của yêu cầu bảo mật. Một gate phát hành tập trung vào bằng chứng rằng các biện pháp đã được triển khai và kiểm tra, các vấn đề còn mở đã được xử lý hoặc chấp nhận đúng thẩm quyền. Không nên dùng một lần phê duyệt thiết kế để mặc nhiên cho rằng rủi ro vẫn được kiểm soát sau nhiều lần thay đổi.

## 4. Khi nào cần threat modeling?

Tổ chức nên xác định các điều kiện kích hoạt rõ ràng. Các thay đổi sau thường cần đánh giá:

- Hệ thống, dịch vụ hoặc sản phẩm mới.
- API mới hoặc thay đổi cách xác thực, phân quyền, quản lý phiên và tích hợp.
- Xử lý dữ liệu cá nhân, dữ liệu nhạy cảm, dữ liệu tài chính hoặc dữ liệu có yêu cầu bảo vệ cao.
- Thay đổi kiến trúc, ranh giới mạng, mô hình triển khai hoặc nhà cung cấp nền tảng.
- Thêm bên thứ ba, SDK, thư viện, dịch vụ phân tích hoặc kênh chia sẻ dữ liệu.
- Sử dụng công nghệ mới như AI, xử lý ngôn ngữ, thiết bị IoT hoặc dịch vụ đám mây mới.
- Thay đổi quyền đặc quyền, cơ chế quản trị, quản lý khóa hoặc bí mật.
- Mở rộng đối tượng sử dụng, quy mô giao dịch hoặc mức độ phơi bày Internet.
- Thay đổi có thể ảnh hưởng tính sẵn sàng, tính toàn vẹn hoặc khả năng khôi phục của dịch vụ trọng yếu.
- Sự cố, lỗ hổng hoặc phát hiện kiểm toán cho thấy giả định trong threat model cũ không còn đúng.

Không phải mọi commit đều cần một phiên threat modeling mới. Tổ chức có thể dùng cơ chế phân loại thay đổi để xác định mức rà soát:

| Mức thay đổi | Ví dụ | Cách xử lý gợi ý |
|---|---|---|
| Thấp | Sửa nội dung tĩnh, không thay luồng dữ liệu, quyền hoặc thành phần chạy | Ghi nhận sàng lọc; không cần phân tích đầy đủ nếu tiêu chí cho phép |
| Trung bình | Thêm endpoint nội bộ, thay schema dữ liệu hoặc thêm tích hợp giới hạn | Cập nhật phần liên quan trong threat model và rà soát có mục tiêu |
| Cao | Mở API công khai, xử lý dữ liệu nhạy cảm, thay đổi xác thực hoặc ranh giới tin cậy | Threat modeling đầy đủ và gate có người đánh giá độc lập phù hợp |
| Rất cao | Thay đổi nền tảng dịch vụ trọng yếu, quyền quản trị diện rộng hoặc luồng dữ liệu quy mô lớn | Phân tích sâu, tham vấn chuyên gia, xác minh độc lập và phê duyệt cấp có thẩm quyền |

Mức phân loại phải dựa trên tác động và bối cảnh. Một thay đổi nhỏ về mã nguồn vẫn có thể có rủi ro cao nếu nó làm thay đổi quyền truy cập dữ liệu hoặc cơ chế xác thực.

## 5. Đầu vào cần chuẩn bị

Chất lượng threat modeling phụ thuộc vào thông tin đầu vào. Trước buổi phân tích hoặc trước gate, nhóm dự án nên chuẩn bị:

1. **Mục tiêu và phạm vi:** Tên dịch vụ, mục đích nghiệp vụ, nhóm người dùng, chức năng thuộc phạm vi và phần nằm ngoài phạm vi.
2. **Kiến trúc hiện tại hoặc dự kiến:** Thành phần ứng dụng, dịch vụ, cơ sở dữ liệu, hạ tầng, nền tảng và môi trường triển khai.
3. **Luồng dữ liệu:** Nguồn, đích, giao thức, loại dữ liệu, nơi lưu trữ, nơi xử lý và bên nhận.
4. **Tài sản cần bảo vệ:** Dữ liệu, thông tin xác thực, khóa, giao dịch, cấu hình, dịch vụ và chức năng trọng yếu.
5. **Tác nhân và quyền:** Người dùng, quản trị viên, dịch vụ máy, nhà cung cấp, đối tác và mức quyền của từng nhóm.
6. **Ranh giới tin cậy:** Vùng mạng, tenant, tổ chức, môi trường, tài khoản hoặc thành phần mà mức độ tin cậy thay đổi.
7. **Kiểm soát hiện có:** Xác thực, phân quyền, mã hóa, ghi nhật ký, kiểm tra đầu vào, giới hạn tốc độ, sao lưu và giám sát.
8. **Yêu cầu và ràng buộc:** Nghĩa vụ pháp lý, hợp đồng, tiêu chuẩn, chính sách, mục tiêu sẵn sàng và yêu cầu quyền riêng tư.
9. **Phụ thuộc:** API bên ngoài, thư viện, dịch vụ đám mây, nhà thầu phụ, pipeline triển khai và hệ thống kế thừa.
10. **Thay đổi so với phiên bản trước:** Thành phần, luồng, quyền, dữ liệu hoặc giả định mới.

Nếu thông tin kiến trúc chưa hoàn chỉnh, nhóm có thể bắt đầu bằng mô hình sơ bộ nhưng phải ghi giả định và phần chưa xác minh. Gate có thể yêu cầu bổ sung nếu thiếu thông tin làm thay đổi đáng kể kết luận.

## 6. Xây dựng mô hình hệ thống

Mô hình hệ thống giúp nhóm nhìn thấy những gì cần bảo vệ và cách một tác nhân có thể tương tác với hệ thống. Một sơ đồ đơn giản vẫn có thể hữu ích nếu thể hiện đúng thành phần, luồng dữ liệu và ranh giới tin cậy.

### 6.1. Xác định tài sản và mục tiêu bảo vệ

Tài sản có thể gồm:

- Dữ liệu khách hàng, nhân viên, giao dịch hoặc dữ liệu nghiệp vụ.
- Thông tin xác thực, token, khóa mã hóa, bí mật dịch vụ.
- Chức năng thanh toán, đặt hàng, phê duyệt hoặc xử lý nghiệp vụ.
- Cấu hình, mã nguồn, pipeline build và artifact phát hành.
- Nhật ký, bằng chứng kiểm toán và dữ liệu giám sát.
- Tính sẵn sàng của dịch vụ và khả năng khôi phục.

Đối với mỗi tài sản, xác định thuộc tính cần bảo vệ: bí mật, toàn vẹn, sẵn sàng, xác thực, khả năng truy vết hoặc tính không thể chối bỏ khi phù hợp. Không phải mọi tài sản đều có cùng mức ưu tiên.

### 6.2. Vẽ luồng dữ liệu

Data Flow Diagram (DFD) thường thể hiện:

- **External entity:** Người dùng, hệ thống hoặc tổ chức bên ngoài.
- **Process:** Thành phần xử lý hoặc chuyển đổi dữ liệu.
- **Data store:** Cơ sở dữ liệu, kho tệp, cache, hàng đợi hoặc nơi lưu trữ.
- **Data flow:** Dữ liệu truyền giữa các thực thể, tiến trình và kho dữ liệu.
- **Trust boundary:** Ranh giới nơi quyền, mức tin cậy hoặc vùng quản lý thay đổi.

Mỗi luồng nên có thông tin về loại dữ liệu, giao thức, hướng truyền, cơ chế xác thực, mã hóa và bên chịu trách nhiệm. Nếu sơ đồ chỉ có các hộp hệ thống mà không mô tả luồng, nhóm có thể bỏ sót dữ liệu nhạy cảm đi qua log, hàng đợi, công cụ phân tích hoặc dịch vụ phụ trợ.

### 6.3. Xác định ranh giới tin cậy

Ranh giới tin cậy là điểm mà dữ liệu hoặc lệnh đi qua giữa các vùng có mức độ kiểm soát khác nhau. Ví dụ:

- Internet vào vùng ứng dụng.
- Người dùng cuối vào API.
- Dịch vụ ứng dụng truy cập cơ sở dữ liệu.
- Tenant của khách hàng này với tenant khác.
- Môi trường phát triển, kiểm thử và sản xuất.
- Hệ thống nội bộ kết nối nhà cung cấp.
- Pipeline build nhận mã nguồn hoặc artifact từ bên ngoài.

Mỗi ranh giới cần đặt câu hỏi: ai có thể gửi dữ liệu qua ranh giới; dữ liệu được xác thực và kiểm tra thế nào; quyền được áp dụng ở đâu; thông tin xác thực được bảo vệ ra sao; hoạt động có được ghi nhận và giám sát không.

### 6.4. Ví dụ DFD đơn giản

~~~mermaid
flowchart LR
    U["Khách hàng"] -->|"HTTPS: yêu cầu đặt hàng"| W["Web / API"]
    W -->|"Lệnh xử lý"| O["Order Service"]
    O -->|"Dữ liệu đơn hàng"| D[("Order Database")]
    O -->|"Yêu cầu thanh toán"| P["Payment Provider"]
    O -->|"Thông báo"| N["Notification Service"]
    A["Quản trị viên"] -->|"Kênh quản trị"| I["Identity Provider"]
    I -->|"Token / claims"| W
    W -.-> T1["Ranh giới Internet"]
    O -.-> T2["Ranh giới dịch vụ nội bộ"]
    P -.-> T3["Ranh giới bên thứ ba"]
~~~

Sơ đồ này là bản phác thảo khái niệm. Khi dùng trong dự án, cần chỉ rõ ranh giới trên sơ đồ bằng vùng hoặc ký hiệu nhất quán, mô tả dữ liệu thực tế, giao thức, xác thực và các luồng phụ. Một sơ đồ đúng cần được chủ sở hữu kiến trúc và nhóm vận hành xác nhận.

## 7. Phương pháp nhận diện mối đe dọa

Không có một phương pháp duy nhất phù hợp với mọi hệ thống. Tổ chức có thể chọn một phương pháp chính và kết hợp các kỹ thuật khác.

### 7.1. STRIDE

STRIDE là cách phân loại mối đe dọa theo sáu nhóm:

| Nhóm | Ý nghĩa | Câu hỏi gợi ý |
|---|---|---|
| Spoofing | Giả mạo danh tính | Tác nhân có thể giả làm người dùng, dịch vụ hoặc hệ thống khác không? |
| Tampering | Sửa đổi trái phép | Dữ liệu, cấu hình, thông điệp hoặc artifact có thể bị thay đổi không? |
| Repudiation | Chối bỏ hành động | Có thể phủ nhận một hành động vì thiếu bằng chứng hoặc nhật ký không? |
| Information Disclosure | Tiết lộ thông tin | Dữ liệu có thể bị đọc, trích xuất hoặc chia sẻ trái phép không? |
| Denial of Service | Từ chối dịch vụ | Thành phần nào có thể bị làm quá tải hoặc mất khả năng phục vụ? |
| Elevation of Privilege | Nâng quyền | Tác nhân có thể vượt quyền hoặc chiếm quyền cao hơn không? |

STRIDE thường được áp dụng theo thành phần hoặc luồng dữ liệu. Với mỗi thành phần, nhóm đặt câu hỏi phù hợp thay vì cố gán đủ sáu loại một cách máy móc. Ví dụ, với kho dữ liệu khách hàng, Information Disclosure và Tampering có thể là trọng tâm; với cơ chế xác thực, Spoofing và Elevation of Privilege có thể quan trọng hơn.

### 7.2. Attack tree

Attack tree mô tả mục tiêu của tác nhân và các bước hoặc điều kiện có thể dẫn đến mục tiêu đó. Nút gốc là mục tiêu tấn công, các nhánh mô tả cách đạt mục tiêu theo quan hệ AND/OR.

Ví dụ, mục tiêu “truy cập dữ liệu khách hàng trái phép” có thể đạt bằng cách chiếm tài khoản nhân viên, khai thác API thiếu kiểm tra quyền, hoặc truy cập trực tiếp kho dữ liệu do cấu hình sai. Mỗi nhánh giúp nhóm xác định kiểm soát phòng ngừa, phát hiện và giảm thiểu.

### 7.3. Misuse case và abuse case

Misuse case mô tả cách một chức năng hợp lệ có thể bị sử dụng sai; abuse case tập trung vào hành vi có chủ đích gây hại. Ví dụ, chức năng “tải báo cáo” có thể bị lạm dụng để tải dữ liệu vượt phạm vi được phép hoặc tạo tải lớn làm ảnh hưởng dịch vụ.

Kỹ thuật này giúp nhóm nghiệp vụ và thiết kế hiểu được hành vi sai lệch ngay cả khi họ không quen với thuật ngữ bảo mật.

### 7.4. Phân tích theo tài sản, tác nhân và bề mặt tấn công

Nhóm có thể bắt đầu từ tài sản trọng yếu, liệt kê tác nhân có khả năng tiếp cận, quyền họ có thể sử dụng và bề mặt tấn công. Cách này hữu ích khi hệ thống có nhiều thành phần hoặc khi cần ưu tiên bảo vệ tài sản có tác động lớn.

### 7.5. Kết hợp phương pháp

Một phiên phân tích thực tế có thể:

1. Vẽ DFD và ranh giới tin cậy.
2. Dùng STRIDE để rà soát từng thành phần và luồng.
3. Dùng attack tree cho mục tiêu có tác động cao.
4. Dùng misuse case để thảo luận với chủ sở hữu nghiệp vụ.
5. Đối chiếu với lịch sử sự cố, yêu cầu bảo mật và các điểm yếu đã biết.

Điều quan trọng là kết quả phải có thể truy vết đến hệ thống, luồng, giả định và yêu cầu xử lý cụ thể.

## 8. Viết kịch bản đe dọa có thể hành động

Một mối đe dọa nên được mô tả đủ rõ để nhóm hiểu điều gì có thể xảy ra và vì sao. Có thể dùng cấu trúc:

> Do [nguyên nhân hoặc điều kiện], [tác nhân] có thể [thực hiện hành động hoặc khai thác điểm yếu] trên [tài sản/thành phần], dẫn đến [hậu quả đối với mục tiêu].

Ví dụ:

“Do API tra cứu đơn hàng chỉ kiểm tra người dùng đã đăng nhập mà không xác minh quyền sở hữu từng đơn hàng, một khách hàng có thể thay mã đơn trong yêu cầu để xem thông tin đơn hàng của người khác, dẫn đến tiết lộ dữ liệu cá nhân và thông tin giao dịch.”

Một kịch bản có ích cần:

- Nêu thành phần, luồng hoặc ranh giới liên quan.
- Chỉ ra tác nhân hoặc điều kiện kích hoạt.
- Mô tả điểm yếu hoặc giả định bị vi phạm.
- Nêu hậu quả đối với bí mật, toàn vẹn, sẵn sàng hoặc mục tiêu nghiệp vụ.
- Có thể liên kết đến yêu cầu, kiểm soát, kiểm thử hoặc hành động xử lý.

Tránh mô tả quá chung như “hệ thống có thể bị hack” hoặc “có nguy cơ rò rỉ dữ liệu”. Những câu này không giúp xác định nơi cần kiểm soát và cách kiểm chứng.

## 9. Đánh giá và ưu tiên rủi ro

Threat modeling thường tạo ra nhiều kịch bản. Gate cần biết kịch bản nào phải được xử lý trước, kịch bản nào có thể theo dõi và kịch bản nào cần chuyển cấp.

### 9.1. Xem xét khả năng và tác động

Khả năng có thể được đánh giá dựa trên mức phơi bày, độ khó khai thác, mức độ phổ biến của kỹ thuật tấn công, điều kiện tiên quyết, quyền cần có và hiệu quả của kiểm soát hiện tại. Tác động có thể gồm:

- Tiết lộ, mất mát hoặc thay đổi dữ liệu.
- Chiếm quyền tài khoản hoặc quyền quản trị.
- Gián đoạn dịch vụ và ảnh hưởng đến khách hàng.
- Tổn thất tài chính, chi phí ứng phó và bồi thường.
- Vi phạm nghĩa vụ pháp lý hoặc hợp đồng.
- Ảnh hưởng uy tín và niềm tin.
- Ảnh hưởng đến an toàn con người hoặc dịch vụ thiết yếu khi có liên quan.

Không nên coi một điểm CVSS là toàn bộ mức rủi ro. CVSS mô tả mức độ nghiêm trọng kỹ thuật của lỗ hổng theo một mô hình; rủi ro của kịch bản còn phụ thuộc vào khả năng khai thác trong môi trường, tài sản, dữ liệu, kiểm soát và hậu quả nghiệp vụ.

### 9.2. Rủi ro vốn có và rủi ro còn lại

- **Rủi ro vốn có:** Mức rủi ro trước khi tính hiệu quả của kiểm soát.
- **Rủi ro hiện tại:** Mức phơi nhiễm khi xét các kiểm soát đang vận hành và có bằng chứng.
- **Rủi ro còn lại:** Phần rủi ro tồn tại sau biện pháp xử lý.
- **Rủi ro mục tiêu:** Mức rủi ro dự kiến sau khi hoàn tất các hành động đã chọn.

Rủi ro mục tiêu là ước lượng dự kiến, không phải bằng chứng rằng kiểm soát đã hoạt động. Chỉ cập nhật mức rủi ro còn lại sau khi có xác minh phù hợp về thiết kế, triển khai và hiệu quả vận hành.

### 9.3. Dùng tiêu chí ưu tiên nhất quán

Tổ chức có thể dùng ma trận khả năng – tác động, thang điểm hoặc phương pháp định lượng. Dù dùng phương pháp nào, cần công bố định nghĩa, ngưỡng, thời gian đánh giá và thẩm quyền quyết định.

Ví dụ, một kịch bản có thể được ưu tiên cao nếu:

- Tác động đến dữ liệu nhạy cảm hoặc tài sản trọng yếu.
- Có thể khai thác từ Internet hoặc từ tài khoản có quyền thấp.
- Kiểm soát hiện tại không ngăn chặn hoặc phát hiện kịp thời.
- Có khả năng lan sang nhiều tenant hoặc hệ thống.
- Vi phạm nghĩa vụ hoặc vượt khẩu vị rủi ro đã phê duyệt.

Gate không nên chỉ dựa trên tổng điểm. Một rủi ro có hậu quả pháp lý hoặc tác động đến an toàn con người có thể cần chuyển cấp dù xác suất được đánh giá thấp.

## 10. Chuyển mối đe dọa thành yêu cầu và biện pháp xử lý

Mỗi kịch bản đáng kể cần được liên kết với một hoặc nhiều biện pháp. Có thể phân nhóm:

- **Phòng ngừa:** Ngăn sự kiện xảy ra, như kiểm tra quyền sở hữu tài nguyên, xác thực đa yếu tố, mã hóa và kiểm tra đầu vào.
- **Phát hiện:** Nhận biết hành vi hoặc sai lệch, như ghi nhật ký, cảnh báo truy cập bất thường và phát hiện lạm dụng.
- **Ứng phó và khôi phục:** Giảm hậu quả, như thu hồi token, cô lập thành phần, khôi phục dữ liệu và quy trình xử lý sự cố.
- **Quản trị:** Quy định trách nhiệm, phê duyệt, rà soát, quản lý ngoại lệ và bằng chứng.

Yêu cầu bảo mật cần có tiêu chí kiểm chứng. Ví dụ:

| Kịch bản | Yêu cầu bảo mật | Cách xác minh |
|---|---|---|
| Người dùng xem đơn hàng của người khác | API phải kiểm tra quyền truy cập theo từng đối tượng đơn hàng ở phía máy chủ | Kiểm thử truy cập ngang bằng tài khoản và mã đơn khác nhau |
| Token bị đánh cắp được sử dụng | Token cần có thời hạn, phạm vi quyền và cơ chế thu hồi phù hợp | Kiểm thử hết hạn, thu hồi và giới hạn phạm vi |
| Dữ liệu nhạy cảm bị đọc từ đường truyền | Kênh truyền phải dùng cấu hình mã hóa được phê duyệt | Kiểm tra cấu hình TLS và kết nối thực tế |
| Lạm dụng API gây cạn tài nguyên | Áp dụng giới hạn tốc độ, quota hoặc kiểm soát tải phù hợp | Kiểm thử tải và xác minh cảnh báo |
| Không thể điều tra hành vi quản trị | Ghi nhận sự kiện quản trị với danh tính, thời gian, hành động và đối tượng | Kiểm tra log, quyền truy cập log và khả năng truy vấn |

Yêu cầu phải có người sở hữu và được đưa vào nơi nhóm dự án quản lý công việc. Không nên để khuyến nghị chỉ tồn tại trong biên bản họp mà không có mã theo dõi, thời hạn và tiêu chí hoàn thành.

## 11. Tiêu chí của threat modeling gate

Một gate hiệu quả cần xác định rõ điều kiện pass. Tổ chức có thể chia tiêu chí thành các nhóm sau:

### 11.1. Phạm vi và mô hình hệ thống

- Phạm vi phân tích và thành phần quan trọng được xác định.
- Tài sản, nhóm dữ liệu và mục tiêu bảo vệ được ghi nhận.
- DFD thể hiện các thành phần, luồng dữ liệu và ranh giới tin cậy chính.
- Các tích hợp, bên thứ ba, môi trường và điểm truy cập quan trọng được xem xét.
- Giả định và phần chưa xác minh được ghi lại, có người chịu trách nhiệm.

### 11.2. Phân tích mối đe dọa

- Phương pháp phân tích phù hợp với độ phức tạp và mức rủi ro.
- Các kịch bản đáng kể có nguyên nhân, tác nhân, đường tấn công và hậu quả rõ.
- Rủi ro đối với dữ liệu, danh tính, quyền, cấu hình, tính sẵn sàng và chuỗi cung ứng được xem xét khi phù hợp.
- Các kịch bản có tác động lớn được ưu tiên và có phân tích đủ sâu.

### 11.3. Xử lý và kiểm chứng

- Kịch bản đáng kể được liên kết với yêu cầu hoặc biện pháp xử lý.
- Mỗi hành động có người phụ trách, thời hạn và tiêu chí hoàn thành.
- Các yêu cầu trọng yếu có cách kiểm thử hoặc xác minh.
- Rủi ro còn lại được đánh giá và đối chiếu với khẩu vị, ngưỡng và thẩm quyền.
- Ngoại lệ có lý do, thời hạn, biện pháp bù đắp và người phê duyệt phù hợp.

### 11.4. Hồ sơ và trách nhiệm

- Threat model có phiên bản, ngày, phạm vi và người tham gia.
- Chủ sở hữu rủi ro, người thực hiện kiểm soát và người phê duyệt được xác định.
- Bằng chứng có thể truy vết đến yêu cầu, backlog, kiểm thử và quyết định.
- Có điều kiện kích hoạt rà soát lại khi thay đổi.

### 11.5. Kết quả gate

| Trạng thái | Ý nghĩa | Điều kiện tiếp theo |
|---|---|---|
| Pass | Các tiêu chí bắt buộc đạt; rủi ro còn lại trong giới hạn được phép | Được chuyển giai đoạn |
| Conditional pass | Còn hành động có thể hoàn tất sau gate nhưng có điều kiện kiểm soát rõ, thời hạn và người chịu trách nhiệm | Chỉ chuyển giai đoạn trong phạm vi điều kiện được phê duyệt |
| Rework | Thiếu thông tin hoặc biện pháp trọng yếu; kết luận chưa đủ cơ sở | Bổ sung, phân tích hoặc sửa thiết kế rồi đánh giá lại |
| Exception | Có quyết định chấp nhận rủi ro theo đúng thẩm quyền và thời hạn | Theo dõi điều kiện, biện pháp bù đắp và ngày hết hiệu lực |
| Reject / Hold | Rủi ro hoặc bằng chứng không đáp ứng tiêu chí chuyển giai đoạn | Dừng chuyển tiếp cho đến khi có quyết định mới |

Conditional pass không nên trở thành cách bỏ qua các rủi ro nghiêm trọng. Các điều kiện phải cụ thể, có thời hạn ngắn phù hợp, không tạo ra phơi nhiễm không thể chấp nhận và có cơ chế chặn phát hành nếu không hoàn tất.

## 12. Quy trình vận hành gate

Một quy trình thực tế có thể gồm:

1. **Đăng ký thay đổi:** Chủ dự án mô tả hệ thống, thay đổi, mục đích, dữ liệu và thời điểm cần qua gate.
2. **Sàng lọc mức độ:** Xác định mức rủi ro và độ sâu threat modeling cần thiết.
3. **Chuẩn bị mô hình:** Nhóm kỹ thuật lập kiến trúc, DFD, ranh giới tin cậy và danh sách tài sản.
4. **Tổ chức phân tích:** Các bên liên quan cùng nhận diện tác nhân, mối đe dọa, kịch bản và giả định.
5. **Đánh giá rủi ro:** Ước lượng khả năng, tác động, mức rủi ro và ưu tiên.
6. **Xác định xử lý:** Chuyển kịch bản thành yêu cầu, kiểm soát, hành động, người phụ trách và thời hạn.
7. **Rà soát độc lập phù hợp:** Chuyên gia an toàn thông tin hoặc người được phân công kiểm tra tính đầy đủ và nhất quán.
8. **Nộp hồ sơ gate:** Tập hợp threat model, yêu cầu, trạng thái hành động, rủi ro còn lại và ngoại lệ.
9. **Ra quyết định:** Người có thẩm quyền ghi pass, conditional pass, rework, exception hoặc hold.
10. **Theo dõi và cập nhật:** Đóng hành động, xác minh hiệu quả và cập nhật threat model khi thay đổi.

~~~mermaid
flowchart TD
    A["Đăng ký hệ thống / thay đổi"] --> B["Sàng lọc mức rủi ro"]
    B --> C["Lập DFD và ranh giới tin cậy"]
    C --> D["Nhận diện mối đe dọa"]
    D --> E["Đánh giá và ưu tiên rủi ro"]
    E --> F["Yêu cầu / biện pháp / người phụ trách"]
    F --> G["Nộp bằng chứng gate"]
    G --> H{"Đạt tiêu chí?"}
    H -->|Có| I["Pass / Conditional pass"]
    H -->|Thiếu thông tin| J["Rework"]
    H -->|Rủi ro vượt ngưỡng| K["Hold / chuyển cấp"]
    J --> C
    K --> L["Xử lý hoặc xin exception đúng thẩm quyền"]
    L --> G
    I --> M["Theo dõi hành động và thay đổi"]
~~~

Quy trình cần quy định thời gian phản hồi, kênh nộp hồ sơ, cách xử lý trường hợp khẩn cấp và người thay thế khi người phê duyệt vắng mặt. Các điều kiện này giúp gate vận hành được trong nhịp phát triển thực tế.

## 13. Vai trò và trách nhiệm

Threat modeling là hoạt động liên chức năng. Một nhóm duy nhất khó có đủ thông tin nghiệp vụ, kiến trúc, dữ liệu, vận hành và rủi ro.

| Vai trò | Trách nhiệm |
|---|---|
| Product owner / chủ sở hữu nghiệp vụ | Giải thích mục tiêu, dữ liệu, tác động đến khách hàng và ưu tiên |
| Kiến trúc sư / technical lead | Cung cấp kiến trúc, DFD, ranh giới tin cậy và quyết định thiết kế |
| Nhóm phát triển | Phân tích luồng, xác định điểm yếu, triển khai yêu cầu và cập nhật threat model |
| AppSec / chuyên gia an toàn ứng dụng | Hướng dẫn phương pháp, phản biện kịch bản, kiểm tra chất lượng và tư vấn biện pháp |
| Chủ sở hữu rủi ro | Chịu trách nhiệm về rủi ro nghiệp vụ, theo dõi xử lý và trình cấp có thẩm quyền |
| Chủ sở hữu kiểm soát | Thiết kế, triển khai, vận hành và cung cấp bằng chứng kiểm soát |
| QA / security testing | Xác minh yêu cầu và biện pháp bằng kiểm thử phù hợp |
| Vận hành / SRE | Xác nhận giám sát, log, khôi phục, quyền vận hành và điều kiện sản xuất |
| Privacy / pháp chế | Rà soát dữ liệu cá nhân, mục đích, nghĩa vụ và yêu cầu pháp lý |
| Người phê duyệt gate | Ra quyết định chuyển giai đoạn theo thẩm quyền và tiêu chí |

Người phê duyệt gate không nhất thiết là người viết threat model. Tách vai trò lập hồ sơ, rà soát và phê duyệt giúp tăng khả năng phát hiện thiếu sót. Với dự án nhỏ, một người có thể đảm nhiệm nhiều vai trò nhưng cần lưu rõ cách xử lý xung đột lợi ích và cơ chế rà soát thay thế.

## 14. Tích hợp gate vào Agile và CI/CD

Trong môi trường Agile, threat modeling có thể được thực hiện theo từng lát cắt kiến trúc hoặc nhóm tính năng. Không cần chờ đến khi toàn bộ hệ thống hoàn tất mới bắt đầu phân tích.

Các cách tích hợp:

- Đưa câu hỏi về dữ liệu, danh tính, quyền, tích hợp và ranh giới tin cậy vào refinement.
- Thêm security acceptance criteria cho user story có tác động đến tài sản hoặc quyền.
- Yêu cầu threat model được cập nhật khi thêm endpoint, loại dữ liệu hoặc nhà cung cấp.
- Liên kết threat scenario với backlog item và yêu cầu kiểm thử.
- Dùng pipeline để kiểm tra bằng chứng tự động như SAST, SCA, secret scanning, IaC scanning và cấu hình triển khai.
- Đặt gate thủ công hoặc phê duyệt chuyên gia cho thay đổi có rủi ro cao.
- Theo dõi các hành động còn mở trong sprint và không để chúng mất dấu khi chuyển nhóm.

CI/CD có thể tự động kiểm tra một số điều kiện kỹ thuật, nhưng không thể tự quyết định toàn bộ rủi ro nghiệp vụ. Ví dụ, pipeline có thể xác nhận không còn secret được phát hiện trong repository, nhưng không tự xác định liệu mục đích xử lý dữ liệu có phù hợp hay việc chấp nhận rủi ro có đúng thẩm quyền.

Với thay đổi nhỏ, có thể dùng mẫu sàng lọc ngắn để xác nhận không có thay đổi về dữ liệu, quyền, ranh giới hoặc phụ thuộc. Nếu có thay đổi đáng kể, hệ thống cần yêu cầu cập nhật threat model trước khi chuyển gate.

## 15. Quản lý ngoại lệ và rủi ro còn lại

Không phải mọi rủi ro đều có thể loại bỏ trước thời điểm phát hành. Tuy nhiên, việc chấp nhận rủi ro phải có kiểm soát:

- Mô tả rõ kịch bản và phạm vi rủi ro.
- Nêu lý do chưa xử lý và các phương án đã cân nhắc.
- Đánh giá rủi ro còn lại và tác động nếu sự kiện xảy ra.
- Ghi biện pháp bù đắp, giới hạn phơi nhiễm và giám sát bổ sung.
- Chỉ định người chịu trách nhiệm và người phê duyệt có thẩm quyền.
- Xác định thời hạn ngoại lệ, ngày rà soát và điều kiện hết hiệu lực.
- Ghi điều kiện buộc phải dừng phát hành hoặc quay lui.

Nhóm dự án không tự chấp nhận rủi ro vượt thẩm quyền. Nếu rủi ro vượt khẩu vị hoặc liên quan nghĩa vụ bắt buộc, cần chuyển cấp hoặc yêu cầu thay đổi thiết kế. Một ngoại lệ không nên tồn tại vô thời hạn; nếu điều kiện thay đổi hoặc biện pháp bù đắp không còn hiệu quả, phải đánh giá lại.

## 16. Bằng chứng và hồ sơ cần lưu

Hồ sơ gate cần đủ để người khác có thể hiểu điều gì đã được phân tích, ai đã tham gia, quyết định dựa trên cơ sở nào và hành động nào còn mở.

Một bộ hồ sơ có thể gồm:

- Mã hệ thống, dự án, phiên bản và phạm vi threat modeling.
- Mô tả nghiệp vụ, tài sản, nhóm dữ liệu và mục tiêu bảo vệ.
- Sơ đồ kiến trúc, DFD, ranh giới tin cậy và giả định.
- Phương pháp phân tích, danh sách tác nhân và kịch bản đe dọa.
- Đánh giá khả năng, tác động, mức ưu tiên và rủi ro vốn có.
- Yêu cầu bảo mật, biện pháp xử lý, liên kết backlog và người phụ trách.
- Kết quả rà soát, kiểm thử, xác minh và bằng chứng triển khai.
- Rủi ro còn lại, ngoại lệ, người phê duyệt và thời hạn.
- Quyết định gate, ngày, người ra quyết định và điều kiện chuyển giai đoạn.
- Lịch sử cập nhật và lý do thay đổi threat model.

Hồ sơ nên được lưu trong hệ thống quản lý có phân quyền và lịch sử thay đổi. Sơ đồ có thể chứa thông tin kiến trúc nhạy cảm, vì vậy cần hạn chế quyền truy cập, bảo vệ khi chia sẻ và tuân thủ thời hạn lưu giữ của tổ chức.

## 17. Ví dụ thực hành: API tra cứu đơn hàng

Một doanh nghiệp phát triển API để khách hàng tra cứu trạng thái đơn hàng. API nhận mã đơn hàng từ ứng dụng, xác thực người dùng qua identity provider, đọc dữ liệu từ order service và trả về trạng thái, địa chỉ giao hàng rút gọn và thông tin giao dịch. Dịch vụ còn gọi nhà cung cấp thông báo để gửi cập nhật đơn hàng.

### 17.1. Mô tả hệ thống và tài sản

Tài sản chính gồm:

- Thông tin định danh và tài khoản khách hàng.
- Mã đơn hàng, trạng thái, địa chỉ và thông tin giao dịch.
- Token truy cập và thông tin xác thực dịch vụ.
- Order service, cơ sở dữ liệu đơn hàng và dịch vụ thông báo.

Ranh giới tin cậy gồm Internet/API, ứng dụng với dịch vụ nội bộ, dịch vụ nội bộ với cơ sở dữ liệu và kết nối với nhà cung cấp thông báo.

### 17.2. Kịch bản đe dọa

| ID | Kịch bản | Tác động | Ưu tiên minh họa |
|---|---|---|---|
| TM-01 | Người dùng thay mã đơn để đọc đơn hàng của người khác do API thiếu kiểm tra quyền sở hữu | Tiết lộ dữ liệu cá nhân và thông tin giao dịch | Cao |
| TM-02 | Token bị đánh cắp được dùng lại do thời hạn dài và không có cơ chế thu hồi phù hợp | Chiếm quyền truy cập tài khoản | Cao |
| TM-03 | API bị gửi yêu cầu với tần suất lớn làm cạn tài nguyên | Gián đoạn tra cứu đơn hàng | Trung bình đến cao |
| TM-04 | Bí mật dịch vụ của nhà cung cấp thông báo bị lộ | Gửi thông báo giả hoặc truy cập sai phạm vi | Cao |
| TM-05 | Nhật ký ghi toàn bộ địa chỉ và thông tin giao dịch | Dữ liệu nhạy cảm bị lộ qua hệ thống log | Trung bình đến cao |

Mức ưu tiên trong bảng chỉ nhằm minh họa. Dự án thực tế cần đánh giá theo dữ liệu, bối cảnh triển khai, kiểm soát hiện có và tiêu chí rủi ro đã được phê duyệt.

### 17.3. Yêu cầu và biện pháp xử lý

| Kịch bản | Biện pháp | Bằng chứng xác minh |
|---|---|---|
| TM-01 | Kiểm tra quyền sở hữu đơn hàng ở phía máy chủ; không tin mã đối tượng do client gửi | Kiểm thử truy cập ngang bằng nhiều tài khoản và mã đơn |
| TM-02 | Token có thời hạn, phạm vi tối thiểu, cơ chế thu hồi và phát hiện sử dụng bất thường | Kiểm thử hết hạn/thu hồi; rà soát cấu hình và log |
| TM-03 | Rate limit, quota, timeout và giám sát tải | Kiểm thử tải; xác minh ngưỡng cảnh báo và phản ứng |
| TM-04 | Quản lý secret trong kho bí mật, xoay vòng và giới hạn quyền nhà cung cấp | Bằng chứng cấu hình, quyền truy cập và kết quả kiểm tra secret |
| TM-05 | Loại bỏ hoặc che dữ liệu không cần thiết trong log; giới hạn truy cập log | Kiểm tra mẫu log, chính sách lưu giữ và quyền truy cập |

### 17.4. Quyết định gate

Giả sử trước khi phát hành, nhóm đã triển khai kiểm tra quyền sở hữu, giới hạn tốc độ và che dữ liệu log. Kiểm thử xác nhận các yêu cầu trọng yếu hoạt động; secret của nhà cung cấp đã được lưu trong kho bí mật và giới hạn quyền. Tuy nhiên, một hành động xoay vòng secret định kỳ vẫn còn mở.

Người phê duyệt cần xem xét mức độ phơi nhiễm còn lại, thời hạn, giám sát và thẩm quyền. Nếu quy trình cho phép conditional pass, quyết định phải ghi rõ người thực hiện, hạn hoàn thành, điều kiện theo dõi và hậu quả nếu quá hạn. Nếu rủi ro còn lại vượt giới hạn hoặc điều kiện chưa đủ an toàn, gate phải giữ phát hành để xử lý hoặc chuyển cấp.

Ví dụ này cho thấy gate kiểm tra cả nội dung threat model và cách tổ chức xử lý kết quả. Một danh sách mối đe dọa đầy đủ vẫn chưa đủ nếu không có yêu cầu, người phụ trách, bằng chứng và quyết định.

## 18. Các chỉ số theo dõi gate

Chỉ số nên giúp phát hiện điểm nghẽn và chất lượng quản trị:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ thay đổi thuộc diện đã được sàng lọc | Đo mức bao phủ của cơ chế kích hoạt |
| Tỷ lệ threat model hoàn tất trước gate | Đo mức tuân thủ quy trình |
| Tỷ lệ kịch bản rủi ro cao có hành động và chủ sở hữu | Đo khả năng chuyển phân tích thành xử lý |
| Số hành động quá hạn | Phát hiện tồn đọng và nguy cơ kéo dài |
| Thời gian trung bình từ nộp đến quyết định gate | Đánh giá khả năng vận hành và điểm nghẽn |
| Tỷ lệ conditional pass được đóng đúng hạn | Theo dõi chất lượng điều kiện phát hành |
| Số ngoại lệ hết hạn chưa rà soát | Phát hiện rủi ro được chấp nhận quá thời hạn |
| Tỷ lệ thay đổi trọng yếu kích hoạt rà soát lại | Đo mức duy trì threat model |
| Số sự cố liên quan đến kịch bản đã biết | Đánh giá khả năng dự báo và hiệu quả xử lý |

Không nên tối ưu chỉ số bằng cách giảm số lượng threat model hoặc hạ mức phân loại. Cần xem xét cả chất lượng kịch bản, mức độ bao phủ, tỷ lệ phát hiện vấn đề sau phát hành và hiệu quả của biện pháp xử lý.

## 19. Những sai lầm thường gặp

- **Chỉ làm threat modeling trước release:** Vấn đề kiến trúc đã trở nên đắt đỏ khi phải sửa.
- **Coi gate là thủ tục ký duyệt:** Không có tiêu chí, bằng chứng hoặc thẩm quyền rõ ràng.
- **Vẽ sơ đồ mà không xác định trust boundary:** Bỏ qua nơi dữ liệu chuyển giữa vùng tin cậy khác nhau.
- **Liệt kê mối đe dọa quá chung:** Không thể chuyển thành yêu cầu và kiểm thử cụ thể.
- **Chỉ dùng một công cụ hoặc một phương pháp:** Bỏ qua các kịch bản không được phương pháp đó bao phủ.
- **Chỉ dựa vào CVSS:** Không xét bối cảnh, tài sản, khả năng khai thác và tác động nghiệp vụ.
- **Không gắn hành động với người phụ trách:** Khuyến nghị không được thực hiện hoặc bị quên trong backlog.
- **Chấp nhận rủi ro sai thẩm quyền:** Quyết định không phù hợp với khẩu vị và giới hạn được giao.
- **Không cập nhật khi kiến trúc thay đổi:** Threat model nhanh chóng lỗi thời.
- **Coi conditional pass là pass không điều kiện:** Hành động mở không được theo dõi và rủi ro tồn tại kéo dài.
- **Không kiểm tra biện pháp bằng bằng chứng:** Giả định rằng thiết kế kiểm soát đồng nghĩa kiểm soát đã hoạt động.
- **Không bảo vệ hồ sơ threat model:** Sơ đồ và thông tin kiến trúc bị chia sẻ vượt nhu cầu.

## 20. Tự kiểm tra

Trước khi trình threat modeling gate, hãy tự hỏi:

1. Phạm vi, mục tiêu, tài sản và nhóm dữ liệu đã được xác định chưa?
2. DFD có thể hiện các thành phần, luồng dữ liệu và ranh giới tin cậy quan trọng không?
3. Người dùng, quản trị viên, dịch vụ máy và bên thứ ba đã được xem xét chưa?
4. Các kịch bản có nguyên nhân, tác nhân, đường tấn công và hậu quả rõ ràng không?
5. Phương pháp phân tích có phù hợp với độ phức tạp và mức rủi ro không?
6. Các rủi ro trọng yếu đã được ưu tiên và liên kết với yêu cầu bảo mật chưa?
7. Hành động có người phụ trách, thời hạn và cách xác minh không?
8. Rủi ro còn lại và ngoại lệ đã được trình đúng thẩm quyền chưa?
9. Gate có quyết định, điều kiện và bằng chứng truy vết được không?
10. Có sự kiện kích hoạt cập nhật threat model khi hệ thống thay đổi không?

**Bài tập áp dụng:** Một nhóm phát triển thêm chức năng chia sẻ báo cáo cho khách hàng doanh nghiệp. Người dùng có thể tạo liên kết chia sẻ để đồng nghiệp xem báo cáo; liên kết có thể được gửi qua thư điện tử và truy cập từ Internet. Hãy xác định tài sản, các thành phần và ranh giới tin cậy; vẽ DFD đơn giản; dùng STRIDE để nhận diện ít nhất năm kịch bản; viết kịch bản theo cấu trúc nguyên nhân – tác nhân – hành động – hậu quả; đề xuất yêu cầu bảo mật và cách kiểm chứng. Cuối cùng, xây dựng tiêu chí pass/conditional pass/rework cho gate và xác định ai có thẩm quyền chấp nhận rủi ro còn lại.

Threat modeling gate có hiệu quả khi biến hiểu biết về hệ thống và mối đe dọa thành yêu cầu, hành động, bằng chứng và quyết định có trách nhiệm. Khi được tích hợp xuyên suốt Secure SDLC, gate giúp nhóm phát triển phát hiện rủi ro sớm, giúp lãnh đạo hiểu phần rủi ro còn lại và giúp tổ chức truy vết được lý do một thay đổi được phép chuyển sang giai đoạn tiếp theo.
