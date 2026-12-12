# Bảo vệ quyền tệp và tài khoản tiến trình khi khóa được lưu trên đĩa

Khóa riêng dùng trong xác thực bằng chứng chỉ là tài sản nhạy cảm. Nếu khóa bị sao chép, đọc trái phép hoặc thay thế, kẻ tấn công có thể mạo danh chủ thể, tạo chữ ký giả hoặc thiết lập phiên giao tiếp dưới danh tính bị chiếm đoạt. Khi khóa được lưu trên đĩa, bảo vệ mật mã của bản thân tệp là chưa đủ. Hệ thống còn phải kiểm soát ai có thể đọc, ghi, thay thế, sao lưu và xóa tệp; tiến trình nào được phép sử dụng khóa; và những bản sao nào có thể xuất hiện trong quá trình vận hành.

Quyền truy cập tệp và tài khoản tiến trình là hai lớp kiểm soát liên kết chặt chẽ. Quyền tệp xác định chủ thể nào được truy cập đối tượng lưu trữ. Danh tính tiến trình xác định các quyền mà một dịch vụ thực sự mang theo khi nó mở hoặc sử dụng tệp. Nếu một tiến trình chạy với quyền quá rộng, cấu hình quyền tệp tốt có thể bị vô hiệu hóa bởi chính tiến trình đó. Ngược lại, một tài khoản dịch vụ bị giới hạn vẫn có thể làm lộ khóa nếu tệp được cấp quyền đọc cho quá nhiều người dùng.

Bài học này trình bày các nguyên tắc bảo vệ khóa ở mức hệ điều hành và vận hành, độc lập với ngôn ngữ lập trình hoặc nền tảng cụ thể.

## 1. Mô hình rủi ro khi khóa riêng nằm trên đĩa

Tệp khóa riêng có thể bị lộ qua nhiều con đường:

- Người dùng hoặc tiến trình không được phép đọc trực tiếp tệp.
- Tài khoản dịch vụ bị chiếm quyền và dùng quyền của dịch vụ để sao chép khóa.
- Tệp được đặt trong thư mục mà nhiều người dùng có quyền truy cập hoặc có thể thay thế nội dung.
- Bản sao xuất hiện trong thư mục tạm, bản sao lưu, snapshot, ảnh máy hoặc phương tiện lưu trữ di động.
- Khóa bị đưa vào nhật ký, báo cáo lỗi, gói hỗ trợ hoặc hệ thống đồng bộ tệp.
- Một tiến trình có quyền quản trị quá rộng bị khai thác và truy cập được nhiều khóa ngoài phạm vi nhiệm vụ.
- Khóa bị thay thế bằng khóa do kẻ tấn công kiểm soát, khiến hệ thống tiếp tục hoạt động nhưng danh tính mật mã đã bị đổi.

Hậu quả phụ thuộc vào mục đích của khóa. Khóa ký chứng chỉ của CA có thể ảnh hưởng đến cả miền tin cậy; khóa máy chủ có thể cho phép mạo danh một dịch vụ; khóa thiết bị có thể cho phép giả lập thiết bị đó. Vì vậy, cần phân loại khóa theo mức độ ảnh hưởng, xác định chủ sở hữu và áp dụng quyền truy cập tương xứng.

## 2. Quyền truy cập tệp và thư mục

Hệ điều hành thường cung cấp mô hình quyền sở hữu và quyền truy cập cho tệp, thư mục hoặc đối tượng lưu trữ tương tự. Mô hình có thể gồm chủ sở hữu, nhóm, danh sách kiểm soát truy cập (Access Control List - ACL), quyền kế thừa và các đặc quyền bổ sung.

Các quyền phổ biến cần phân biệt:

| Quyền | Ý nghĩa đối với khóa riêng |
| --- | --- |
| Đọc | Có thể lấy nội dung khóa; đây là quyền có rủi ro cao nhất đối với tính bí mật. |
| Ghi | Có thể sửa hoặc thay nội dung khóa; có thể làm hỏng khóa hoặc thay khóa bằng vật liệu của kẻ tấn công. |
| Thực thi hoặc sử dụng như chương trình | Thường không cần cho tệp dữ liệu khóa riêng; quyền cụ thể phụ thuộc loại đối tượng và hệ điều hành. |
| Liệt kê thư mục | Có thể phát hiện tên tệp và cấu trúc lưu trữ. |
| Tạo hoặc xóa mục trong thư mục | Có thể thay thế, xóa hoặc đưa tệp giả vào vị trí khóa. |
| Thay đổi quyền hoặc chủ sở hữu | Có thể mở rộng quyền truy cập cho chủ thể khác. |

Quyền đọc và quyền ghi cần được xem xét riêng. Một tiến trình chỉ cần ký dữ liệu có thể cần đọc khóa nhưng không cần quyền sửa tệp khóa. Việc cấp quyền ghi cho tiến trình đó làm tăng khả năng khóa bị thay thế nếu tiến trình bị xâm phạm.

### 2.1. Giới hạn người có thể đọc khóa

Nguyên tắc mặc định là chỉ chủ thể hoặc nhóm dịch vụ thực sự cần dùng khóa mới được đọc tệp. Tài khoản người dùng thông thường, dịch vụ không liên quan và nhóm dùng chung không nên có quyền đọc chỉ vì thuận tiện vận hành.

Không nên áp dụng quyền đọc rộng cho toàn bộ người dùng trên máy hoặc toàn bộ thành viên của một nhóm lớn. Nếu cần một nhóm vận hành truy cập trong trường hợp khẩn cấp, quyền đó nên được cấp qua quy trình có kiểm soát, có thời hạn, được ghi nhận và rà soát sau khi sử dụng.

### 2.2. Bảo vệ cả thư mục chứa khóa

Chỉ giới hạn quyền đọc của tệp chưa đủ. Người có quyền ghi vào thư mục chứa khóa có thể có khả năng xóa, đổi tên hoặc thay thế mục trong thư mục, tùy mô hình quyền của hệ điều hành. Kẻ tấn công có thể không đọc được khóa hiện tại nhưng vẫn thay thế nó bằng tệp khác, khiến tiến trình sử dụng khóa giả ở lần khởi động tiếp theo.

Vì vậy, cần kiểm soát cả:

- Thư mục chứa khóa và mọi thư mục cha trên đường dẫn.
- Quyền tạo, xóa, đổi tên và thay thế tệp.
- Quyền thay đổi ACL, chủ sở hữu hoặc thuộc tính bảo mật.
- Cơ chế kế thừa quyền từ thư mục cha.
- Các liên kết hoặc đường dẫn gián tiếp có thể trỏ sang vị trí khác.

Thư mục cha không nên cho người dùng không tin cậy quyền thay đổi cấu trúc đường dẫn. Một tệp có quyền chặt chẽ nhưng nằm trong thư mục mà người khác có thể thay thế vẫn có thể bị đặt vào tình huống không an toàn.

### 2.3. Quyền kế thừa và ACL

ACL cho phép quy định quyền chi tiết cho từng người dùng hoặc nhóm. Một số hệ thống còn hỗ trợ quyền kế thừa từ thư mục cha. Điều này thuận tiện cho quản trị, nhưng có thể khiến tệp khóa mới nhận quyền rộng hơn dự kiến.

Khi rà soát ACL, cần xác định:

- Ai là chủ sở hữu thực tế của tệp và thư mục?
- Những tài khoản hoặc nhóm nào có quyền đọc, ghi, xóa hoặc đổi quyền?
- Có quyền kế thừa từ thư mục cha không?
- Có quyền gián tiếp qua nhóm lồng nhau hoặc đặc quyền quản trị không?
- Có mục quyền cũ còn tồn tại sau khi nhân sự hoặc dịch vụ đã bị loại bỏ không?

Không nên chỉ nhìn một dòng quyền hiển thị mà kết luận tệp được bảo vệ. Quyền hiệu lực có thể là kết quả tổng hợp từ ACL, nhóm, quyền kế thừa và đặc quyền của tài khoản.

## 3. Danh tính tài khoản của tiến trình

Một dịch vụ thường chạy dưới một danh tính hệ điều hành riêng, gọi là tài khoản dịch vụ hoặc tài khoản tiến trình. Danh tính này quyết định những tài nguyên mà tiến trình có thể truy cập khi hoạt động.

Ví dụ, một hệ thống có thể tách các vai trò:

| Tiến trình | Nhu cầu với khóa |
| --- | --- |
| Dịch vụ xác thực | Sử dụng khóa máy chủ tương ứng với vai trò xác thực của nó. |
| Dịch vụ ký tài liệu | Chỉ sử dụng khóa ký được giao cho nhiệm vụ ký. |
| Dịch vụ quản trị CA | Có quyền quản lý khóa CA theo quy trình đặc biệt và kiểm soát chặt. |
| Dịch vụ ghi log | Không cần đọc khóa riêng; chỉ nhận sự kiện không chứa bí mật. |
| Dịch vụ giám sát | Chỉ cần thông tin trạng thái, không cần nội dung khóa. |

Nếu tất cả tiến trình chạy dưới cùng một tài khoản có quyền đọc mọi khóa, việc tách quyền ở cấp ứng dụng sẽ không còn hiệu quả khi một tiến trình bị xâm phạm. Tách tài khoản theo vai trò giúp giới hạn phạm vi ảnh hưởng và làm rõ chủ thể nào được phép sử dụng từng khóa.

### 3.1. Dùng tài khoản dịch vụ riêng

Mỗi dịch vụ nên có danh tính riêng khi mức rủi ro và khả năng vận hành cho phép. Tài khoản dịch vụ không nên được dùng như tài khoản đăng nhập tương tác thông thường. Nó chỉ cần các quyền tối thiểu để khởi chạy, đọc cấu hình cần thiết, sử dụng khóa được giao và truy cập các tài nguyên nghiệp vụ liên quan.

Không nên dùng một tài khoản quản trị chung cho nhiều dịch vụ. Nếu một dịch vụ bị khai thác, tài khoản quá rộng có thể cho phép kẻ tấn công truy cập khóa và dữ liệu của các dịch vụ khác. Tách tài khoản giúp giảm tác động theo nguyên tắc phân vùng và giới hạn quyền.

### 3.2. Quyền hiệu lực của tiến trình

Tiến trình có thể có quyền hiệu lực khác với người dùng đã khởi tạo nó, tùy cách dịch vụ được quản lý. Nhóm bổ sung, quyền đặc biệt, quyền nâng cao hoặc cơ chế ủy quyền có thể mở rộng khả năng truy cập.

Do đó, cần đánh giá quyền mà tiến trình thực sự có khi chạy, không chỉ kiểm tra tài khoản được ghi trong cấu hình. Cần xác định tiến trình có thể:

- Đọc khóa của dịch vụ khác thông qua nhóm hoặc quyền quản trị không?
- Tự nâng quyền hoặc khởi chạy tiến trình con với quyền rộng hơn không?
- Thay đổi quyền tệp, thư mục hoặc cấu hình bảo mật không?
- Truy cập bản sao khóa trong vùng lưu trữ, bộ nhớ đệm hoặc thư mục tạm không?
- Ghi nội dung khóa ra vị trí mà tiến trình khác có thể đọc không?

Các quyền đặc biệt chỉ nên được cấp khi có nhu cầu rõ ràng, được giới hạn phạm vi và giám sát.

## 4. Nguyên tắc quyền tối thiểu cho khóa trên đĩa

Nguyên tắc quyền tối thiểu (least privilege) yêu cầu mỗi tài khoản, tiến trình và nhóm chỉ có quyền cần thiết để hoàn thành nhiệm vụ. Áp dụng cho khóa riêng, nguyên tắc này gồm:

1. Chỉ tài khoản dịch vụ được chỉ định mới có quyền đọc khóa.
2. Chỉ tiến trình quản lý vòng đời khóa mới có quyền thay thế hoặc cập nhật tệp khi cần.
3. Tiến trình sử dụng khóa để ký hoặc xác thực nên chỉ có quyền đọc hoặc gọi chức năng cần thiết, không mặc nhiên có quyền ghi/xóa.
4. Dịch vụ không liên quan, người dùng thông thường và hệ thống ghi log không có quyền truy cập khóa.
5. Quyền quản trị khẩn cấp phải được kiểm soát, ghi nhận và rà soát.
6. Quyền cũ cần được loại bỏ khi dịch vụ, tài khoản hoặc nhân sự không còn trách nhiệm.

Không có một cấu hình quyền số học duy nhất phù hợp cho mọi hệ điều hành. Cần sử dụng cơ chế ACL và quyền tương ứng của môi trường triển khai, sau đó xác minh quyền hiệu lực từ góc nhìn của từng tài khoản dịch vụ.

## 5. Tách quyền sử dụng khóa khỏi quyền quản trị khóa

Một hệ thống an toàn thường phân biệt người hoặc tiến trình cần sử dụng khóa với người hoặc tiến trình được phép thay đổi vòng đời khóa.

Ví dụ:

- Tiến trình xác thực chỉ cần sử dụng khóa để chứng minh danh tính máy chủ.
- Tiến trình cấp phát hoặc luân chuyển có thể cần quyền tạo khóa mới, cập nhật tệp hoặc thay chứng chỉ.
- Nhóm kiểm toán chỉ cần xem metadata, dấu vân tay, thời hạn và sự kiện truy cập; không cần đọc nội dung khóa.
- Nhóm vận hành không nên có quyền đọc khóa thường trực nếu công việc hàng ngày không yêu cầu.

Việc tách vai trò giúp ngăn một lỗi trong dịch vụ thường ngày biến thành quyền thay thế khóa hoặc xóa dấu vết. Khi cần luân chuyển, một quy trình có kiểm soát có thể cấp quyền ghi tạm thời cho thành phần chuyên trách, thực hiện thay đổi, xác minh kết quả rồi thu hồi quyền ghi.

## 6. Vị trí lưu trữ và đường dẫn đến tệp khóa

Khóa riêng nên được lưu trong một vùng dữ liệu chuyên biệt, có quyền truy cập rõ ràng và không dùng chung với dữ liệu công khai hoặc tệp tải lên. Tránh đặt khóa trong thư mục cá nhân đồng bộ tự động, thư mục chia sẻ nhóm, thư mục web công khai hoặc vùng lưu trữ mà nhiều dịch vụ có thể đọc.

Đường dẫn đến khóa cũng là một phần của ranh giới bảo mật. Cần xem xét:

- Các thư mục cha có thể bị người không tin cậy thay đổi không?
- Có liên kết tượng trưng, liên kết cứng hoặc cơ chế chuyển hướng đường dẫn không?
- Tiến trình có thể bị đánh lừa để mở một tệp khác tại cùng vị trí dự kiến không?
- Tệp có thể bị thay thế giữa thời điểm kiểm tra quyền và thời điểm sử dụng không?
- Vùng lưu trữ có bị chia sẻ qua mạng hoặc đồng bộ đến thiết bị khác không?

Quy trình mở và sử dụng tệp nên bảo đảm đối tượng được truy cập chính là tệp đã được kiểm tra, và thư mục chứa tệp không bị chủ thể không tin cậy thay đổi. Cần tránh quy trình kiểm tra đường dẫn ở một thời điểm rồi mở lại một đường dẫn có thể bị thay thế trước khi sử dụng.

## 7. Mã hóa dữ liệu lưu trữ không thay thế quyền truy cập

Mã hóa ổ đĩa hoặc vùng lưu trữ giúp bảo vệ dữ liệu khi thiết bị lưu trữ bị tháo rời, thất lạc hoặc truy cập ngoại tuyến. Tuy nhiên, khi hệ thống đã mở khóa vùng lưu trữ và tiến trình có quyền đọc tệp, mã hóa ở lớp đĩa thường không ngăn được tiến trình hoặc tài khoản có quyền lấy nội dung khóa.

Các lớp bảo vệ có vai trò khác nhau:

| Biện pháp | Giảm rủi ro nào? | Giới hạn |
| --- | --- | --- |
| Quyền tệp và ACL | Người dùng hoặc tiến trình không được phép truy cập tệp. | Không bảo vệ nếu tài khoản có quyền bị chiếm đoạt hoặc quyền quản trị vượt qua kiểm soát. |
| Mã hóa đĩa hoặc vùng lưu trữ | Đọc dữ liệu trực tiếp từ thiết bị lưu trữ khi vùng chưa được mở khóa. | Không ngăn tiến trình được phép đọc dữ liệu khi vùng lưu trữ đã mở. |
| Mã hóa riêng tệp khóa | Đọc nội dung tệp khi không có bí mật giải mã. | Bí mật giải mã phải được bảo vệ; tiến trình đang dùng khóa có thể cần truy cập bản rõ trong một số thiết kế. |
| Kho khóa hoặc phần cứng bảo mật | Hạn chế việc xuất khóa và kiểm soát thao tác sử dụng khóa. | Cần quản lý quyền gọi, cấu hình, sao lưu và khả năng phục hồi. |
| Kiểm toán truy cập | Phát hiện hoặc điều tra hoạt động truy cập bất thường. | Không tự ngăn việc đọc khóa; nhật ký phải được bảo vệ. |

Mã hóa ở trạng thái lưu trữ nên là lớp bổ sung. Nó không thay thế tài khoản dịch vụ riêng, quyền tệp chặt chẽ, bảo vệ bí mật giải mã và giám sát truy cập.

## 8. Bản sao lưu, snapshot và bản sao tạm thời

Khóa riêng có thể tồn tại ở nhiều nơi ngoài tệp đang được dịch vụ sử dụng. Một bản sao lưu không được bảo vệ có thể làm mất ý nghĩa của quyền truy cập chặt chẽ trên bản gốc.

Những vị trí cần kiểm kê gồm:

- Bản sao lưu định kỳ và bản sao lưu ngoại tuyến.
- Snapshot của máy ảo, hệ thống tệp hoặc vùng lưu trữ.
- Ảnh máy hoặc bản mẫu được dùng để tạo máy mới.
- Thư mục tạm, vùng trao đổi dữ liệu và bản xuất hỗ trợ.
- Bộ nhớ đệm hoặc bản sao do công cụ quản trị tạo ra.
- Phương tiện di động và bản sao chuyển giữa các môi trường.
- Hệ thống đồng bộ hoặc lưu trữ đám mây được cấu hình để sao chép thư mục.

Mỗi bản sao cần có chủ sở hữu, mục đích, thời hạn lưu, quyền truy cập và phương thức xóa an toàn. Bản sao lưu chứa khóa riêng phải được mã hóa bằng cơ chế phù hợp và quyền giải mã phải được giới hạn độc lập với quyền truy cập bản sao lưu. Không nên cho rằng bản sao lưu an toàn chỉ vì kho lưu trữ yêu cầu đăng nhập.

Nếu khóa cần sao lưu để phục hồi, cần quyết định liệu có thể tái tạo khóa thay vì sao lưu hay không. Với khóa CA hoặc khóa có giá trị lâu dài, khả năng phục hồi có thể là yêu cầu nghiệp vụ; khi đó phải bảo vệ bản sao, phân tách người giữ quyền, kiểm soát quy trình khôi phục và ghi nhận mọi lần sử dụng.

## 9. Nhật ký, báo lỗi và dữ liệu ngoài ý muốn

Tiến trình có thể vô tình làm lộ khóa qua nhật ký hoặc chẩn đoán. Ví dụ, một công cụ hỗ trợ có thể đính kèm tệp cấu hình và khóa; một bản ghi lỗi có thể chứa nội dung nhạy cảm; một tiến trình có thể ghi bản sao khóa vào thư mục tạm để chuyển đổi định dạng.

Các nguyên tắc kiểm soát:

- Không ghi nội dung khóa riêng, passphrase hoặc token giải mã vào log.
- Nhật ký chỉ nên chứa thông tin cần cho kiểm toán, như định danh khóa, dấu vân tay, chủ thể sử dụng, thời điểm và kết quả thao tác.
- Tệp tạm phải được tạo trong vùng có quyền phù hợp, không dùng tên dễ đoán trong thư mục chia sẻ và phải được dọn dẹp theo quy trình.
- Gói hỗ trợ, báo cáo sự cố và bản xuất cấu hình cần loại bỏ bí mật trước khi chia sẻ.
- Quyền đọc nhật ký không nên đồng nghĩa với quyền đọc thư mục chứa khóa.
- Cần xem xét vùng trao đổi bộ nhớ, bản kết xuất tiến trình và cơ chế chẩn đoán có thể chứa dữ liệu nhạy cảm.

Xóa tệp tạm không phải lúc nào cũng bảo đảm dữ liệu đã biến mất khỏi mọi bản sao vật lý, snapshot hoặc bản sao lưu. Thiết kế tốt nhất là hạn chế tạo bản sao ngay từ đầu và áp dụng chính sách lưu trữ/xóa phù hợp với loại phương tiện.

## 10. Luân chuyển khóa và thay thế tệp an toàn

Khi khóa được luân chuyển, hệ thống thường phải tạo khóa mới, phát hành chứng chỉ mới, chuyển dịch vụ sang khóa mới và xử lý khóa cũ. Quyền ghi cần được cấp đúng thành phần và trong đúng thời gian cần thiết.

Một quy trình thay thế nên:

1. Xác minh danh tính và quyền của thành phần thực hiện luân chuyển.
2. Tạo khóa mới bằng nguồn ngẫu nhiên và cơ chế được phê duyệt.
3. Lưu khóa mới vào vùng bảo vệ với quyền truy cập dự kiến trước khi sử dụng.
4. Kiểm tra chủ sở hữu, ACL, đường dẫn và khả năng đọc của đúng tài khoản dịch vụ.
5. Cấp hoặc nhận chứng chỉ tương ứng và xác minh khóa công khai trong chứng chỉ khớp với khóa riêng đang lưu.
6. Chuyển dịch vụ sang khóa mới theo quy trình có thể kiểm soát và khôi phục.
7. Thu hồi hoặc ngừng sử dụng chứng chỉ cũ theo chính sách; xử lý khóa cũ và bản sao của nó an toàn.
8. Thu hồi quyền ghi tạm thời và lưu lại dấu vết kiểm toán.

Việc thay tệp cần tránh trạng thái nửa chừng, chẳng hạn chứng chỉ mới được cài nhưng khóa riêng chưa được cập nhật hoặc ngược lại. Nên có cơ chế thay thế nguyên tử hoặc một quy trình chuyển đổi có kiểm tra để dịch vụ không vô tình dùng cặp khóa không khớp. Cũng cần kiểm tra rằng tệp mới không nhận quyền rộng do kế thừa hoặc do tạo trong thư mục tạm.

## 11. Khi nào nên tránh lưu khóa riêng trực tiếp trên đĩa?

Đối với khóa có mức ảnh hưởng cao, có thể cân nhắc dịch vụ quản lý khóa, phần tử bảo mật hoặc mô-đun bảo mật phần cứng (HSM). Các giải pháp này có thể giữ khóa trong vùng được bảo vệ và chỉ cho phép thực hiện thao tác ký hoặc giải mã theo quyền đã cấp, thay vì xuất khóa riêng thành tệp có thể sao chép.

Không phải mọi hệ thống đều cần phần cứng chuyên dụng. Quyết định nên dựa trên:

- Giá trị và phạm vi ảnh hưởng của khóa.
- Khả năng bảo vệ tài khoản và hệ thống lưu trữ hiện có.
- Yêu cầu kiểm toán, tuân thủ và phân tách nhiệm vụ.
- Khả năng sẵn sàng, khôi phục và vận hành khi dịch vụ quản lý khóa gặp sự cố.
- Chi phí, độ trễ và khả năng tích hợp với các bên sử dụng.

Ngay cả khi khóa không thể xuất khỏi HSM, quyền gọi thao tác ký vẫn cần được bảo vệ. Kẻ tấn công có thể không lấy được khóa nhưng vẫn lạm dụng một tiến trình được phép yêu cầu HSM ký dữ liệu. Vì vậy, kiểm soát danh tính tiến trình, chính sách sử dụng khóa và giám sát vẫn cần thiết.

## 12. Ví dụ: phân quyền cho dịch vụ xác thực

Một tổ chức vận hành ba thành phần: dịch vụ xác thực máy chủ, dịch vụ cấp phát chứng chỉ và hệ thống ghi nhật ký. Mỗi thành phần có tài khoản dịch vụ riêng.

| Tài nguyên | Dịch vụ xác thực | Dịch vụ cấp phát | Hệ thống ghi nhật ký |
| --- | --- | --- | --- |
| Khóa riêng máy chủ | Được đọc/sử dụng | Không cần truy cập | Không được đọc |
| Khóa riêng CA | Không được đọc | Chỉ được sử dụng qua quy trình được ủy quyền | Không được đọc |
| Thông tin chứng chỉ công khai | Được đọc | Được đọc/ghi theo nhiệm vụ | Được nhận metadata cần thiết |
| Nhật ký vận hành | Ghi sự kiện của mình | Ghi sự kiện cấp phát | Đọc/thu thập theo quyền |
| Cấu hình bảo mật | Chỉ đọc cấu hình cần thiết | Chỉ đọc cấu hình cần thiết | Chỉ đọc cấu hình thu thập |

Trong thiết kế này, dịch vụ xác thực không có quyền đọc khóa CA. Nếu dịch vụ xác thực bị khai thác, kẻ tấn công không tự động có quyền ký chứng chỉ mới. Hệ thống ghi nhật ký có thể ghi nhận sự kiện sử dụng khóa nhưng không cần nhận nội dung khóa. Dịch vụ cấp phát có quyền rộng hơn nhưng được giới hạn vào vai trò và quy trình chuyên biệt.

Nếu cả ba thành phần chạy dưới cùng một tài khoản quản trị, sự phân tách trên chỉ tồn tại trên tài liệu. Cấu hình thực tế phải bảo đảm danh tính tiến trình và quyền truy cập phản ánh đúng ranh giới trách nhiệm.

## 13. Kiểm tra quyền hiệu lực và giám sát

Rà soát quyền không nên chỉ thực hiện một lần khi cài đặt. Quyền có thể thay đổi khi tài khoản được thêm vào nhóm, thư mục được di chuyển, dịch vụ được nâng cấp hoặc quy trình triển khai tạo lại tệp.

Một chương trình rà soát nên:

- Liệt kê các khóa đang lưu trên đĩa và chủ sở hữu nghiệp vụ của chúng.
- Xác định tài khoản dịch vụ nào cần sử dụng từng khóa.
- Đánh giá quyền hiệu lực của tài khoản đó và các tài khoản khác.
- Kiểm tra quyền trên mọi thư mục cha, ACL kế thừa và quyền thay thế/xóa.
- Xác định các bản sao lưu, snapshot và bản sao tạm.
- Phát hiện thay đổi quyền, chủ sở hữu, kích thước hoặc dấu vân tay tệp bất thường.
- Rà soát tài khoản dịch vụ không còn hoạt động và loại bỏ quyền cũ.
- Kiểm tra khả năng phục hồi mà không mở rộng quyền đọc khóa cho nhóm không cần thiết.

Giám sát nên phát hiện truy cập bất thường, ví dụ một tài khoản không thuộc dịch vụ sử dụng khóa, một tiến trình ghi hoặc sao chép tệp khóa, hoặc một thay đổi ACL ngoài lịch bảo trì. Nhật ký truy cập cần được bảo vệ và gửi đến nơi mà tiến trình sử dụng khóa không thể tùy ý sửa hoặc xóa dấu vết.

## 14. Các lỗi thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Cho phép mọi người dùng đọc khóa | Khóa có thể bị sao chép bởi tài khoản không liên quan. | Giới hạn quyền đọc cho tài khoản dịch vụ được chỉ định. |
| Chỉ bảo vệ tệp, bỏ qua thư mục cha | Người khác có thể thay thế hoặc xóa mục chứa khóa. | Kiểm tra quyền trên toàn bộ đường dẫn và quyền quản lý thư mục. |
| Dùng một tài khoản chung cho nhiều dịch vụ | Một dịch vụ bị chiếm quyền có thể truy cập khóa của dịch vụ khác. | Tách tài khoản và quyền theo vai trò. |
| Cấp quyền quản trị để tránh lỗi truy cập | Tiến trình bị xâm phạm có thể kiểm soát nhiều tài nguyên. | Chỉ cấp quyền cần thiết và xác minh quyền hiệu lực. |
| Cho tiến trình sử dụng khóa quyền ghi không cần thiết | Khóa có thể bị thay thế hoặc phá hủy. | Tách quyền sử dụng với quyền quản trị/luân chuyển khóa. |
| Cho rằng mã hóa đĩa là đủ | Tiến trình được phép truy cập vẫn có thể đọc khóa sau khi vùng lưu trữ mở khóa. | Kết hợp mã hóa với ACL, tài khoản riêng và kiểm toán. |
| Bỏ quên bản sao lưu và tệp tạm | Khóa vẫn có thể lộ từ một bản sao ít được bảo vệ. | Kiểm kê, mã hóa, giới hạn quyền và thời hạn lưu. |
| Ghi khóa vào log hoặc gói hỗ trợ | Bí mật lan sang hệ thống có nhiều người truy cập. | Lọc dữ liệu nhạy cảm và chỉ ghi metadata cần thiết. |
| Không kiểm tra quyền sau khi triển khai | Quyền kế thừa hoặc nhóm mới có thể mở rộng truy cập. | Rà soát định kỳ và giám sát thay đổi quyền. |

## 15. Danh sách kiểm tra bảo vệ khóa riêng trên đĩa

Trước khi đưa một khóa riêng vào sử dụng, hãy xác nhận:

1. Khóa có chủ sở hữu nghiệp vụ, mục đích và mức độ nhạy cảm được ghi nhận.
2. Tệp nằm trong vùng lưu trữ chuyên biệt, không công khai và không chia sẻ tùy tiện.
3. Chỉ tài khoản hoặc nhóm dịch vụ được chỉ định có quyền đọc khóa.
4. Quyền ghi, xóa, đổi tên, thay chủ sở hữu và thay ACL được giới hạn riêng.
5. Mọi thư mục cha và quyền kế thừa đều được kiểm tra.
6. Tiến trình sử dụng khóa chạy dưới danh tính riêng với quyền tối thiểu.
7. Quyền hiệu lực, nhóm bổ sung và đặc quyền nâng cao đã được rà soát.
8. Đường dẫn và đối tượng tệp không thể bị chủ thể không tin cậy thay thế hoặc chuyển hướng.
9. Mã hóa lưu trữ được dùng như lớp bổ sung và bí mật giải mã được bảo vệ riêng.
10. Bản sao lưu, snapshot, tệp tạm và bản xuất hỗ trợ đều nằm trong phạm vi kiểm soát.
11. Nhật ký không chứa nội dung khóa hoặc bí mật giải mã.
12. Quy trình luân chuyển, phục hồi, thu hồi và xóa khóa có phân quyền và kiểm toán.
13. Có giám sát truy cập và rà soát định kỳ khi tài khoản, dịch vụ hoặc cấu hình thay đổi.
14. Với khóa có ảnh hưởng cao, đã đánh giá việc dùng kho khóa hoặc phần cứng bảo mật thay cho tệp khóa thông thường.

Khóa riêng lưu trên đĩa chỉ được bảo vệ tốt khi quyền truy cập của tệp, thư mục, tài khoản tiến trình và mọi bản sao được quản lý đồng bộ. Tách danh tính dịch vụ, giới hạn quyền đọc/ghi, bảo vệ đường dẫn, kiểm soát bản sao lưu và ghi nhận truy cập giúp giảm nguy cơ lộ hoặc thay thế khóa. Những biện pháp này tạo thành một lớp bảo vệ vận hành thiết yếu bên cạnh mật mã và chính sách chứng chỉ.
