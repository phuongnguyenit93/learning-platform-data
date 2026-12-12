# Phân biệt định danh, xác thực và phân quyền

Định danh, xác thực và phân quyền là ba bước liên quan nhưng giải quyết ba câu hỏi khác nhau trong một hệ thống bảo mật:

- **Định danh:** Chủ thể đang yêu cầu truy cập tự nhận là ai?
- **Xác thực:** Bằng chứng nào cho thấy chủ thể đúng là người, thiết bị hoặc dịch vụ mà họ khai báo?
- **Phân quyền:** Chủ thể đã được xác thực được phép thực hiện hành động nào trên tài nguyên nào?

Một tài khoản có tên đăng nhập không có nghĩa người đang nhập tên đó là chủ tài khoản. Xác thực thành công cũng không có nghĩa chủ thể được quyền đọc mọi dữ liệu hoặc thực hiện mọi thao tác. Hệ thống an toàn cần phân biệt rõ ba câu hỏi, áp dụng chúng theo đúng thứ tự và kiểm tra quyền tại từng lần truy cập cần bảo vệ.

Bài học này trình bày các khái niệm ở mức bảo mật hệ thống nói chung, không phụ thuộc vào một ngôn ngữ lập trình cụ thể. Chứng chỉ số được dùng như một ví dụ về thông tin xác thực: chứng chỉ có thể liên kết một danh tính với khóa công khai, còn việc chứng minh quyền kiểm soát khóa riêng và quyết định quyền truy cập là những bước riêng biệt.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt định danh, xác thực và phân quyền bằng câu hỏi mà mỗi bước trả lời.
- Giải thích vì sao định danh không phải là bằng chứng về danh tính.
- Phân biệt thông tin xác thực với quyền truy cập.
- Mô tả cách chứng chỉ số hỗ trợ xác thực và vì sao chỉ có tệp chứng chỉ chưa đủ chứng minh quyền kiểm soát khóa riêng.
- Nhận diện các lỗi thiết kế như bỏ qua xác thực, cấp quyền quá rộng hoặc dùng danh tính chưa được xác minh để ra quyết định.

## 1. Ba khái niệm và ba câu hỏi

### Định danh: chủ thể khai báo mình là ai

Định danh (identification) là bước một chủ thể đưa ra thông tin để hệ thống nhận biết tài khoản, người dùng, thiết bị hoặc dịch vụ mà họ muốn đại diện. Thông tin đó có thể là tên tài khoản, mã định danh, địa chỉ thư điện tử, mã thiết bị hoặc một tên dịch vụ.

Định danh giúp hệ thống biết cần tra cứu hồ sơ nào. Nó không chứng minh người đưa ra thông tin có quyền sử dụng hồ sơ đó. Tên tài khoản thường có thể được biết hoặc đoán bởi người khác; vì vậy, không nên xem tên đăng nhập hay mã định danh là bí mật xác thực.

Ví dụ: một người nhập mã tài khoản để mở cổng dịch vụ. Hệ thống có thể dùng mã đó để tìm hồ sơ và các chính sách liên quan. Ở thời điểm này, hệ thống mới biết người yêu cầu muốn truy cập dưới danh tính nào; danh tính đó chưa được chứng minh.

### Xác thực: kiểm tra bằng chứng về danh tính

Xác thực (authentication) là quá trình kiểm tra bằng chứng để xác định chủ thể có thực sự kiểm soát một hoặc nhiều yếu tố gắn với danh tính đã khai báo hay không.

Các nhóm yếu tố xác thực thường gặp:

- **Điều chủ thể biết:** mật khẩu, mã bí mật hoặc câu trả lời bí mật.
- **Điều chủ thể có:** thiết bị, thẻ, khóa bảo mật hoặc khóa riêng tương ứng với chứng chỉ số.
- **Đặc điểm của chủ thể:** một đặc trưng sinh trắc học được hệ thống hỗ trợ.

Một yếu tố riêng lẻ có thể bị lộ, đánh cắp, sao chép hoặc giả mạo. Xác thực nhiều yếu tố kết hợp các nhóm yếu tố độc lập để tăng độ tin cậy. Hai mật khẩu khác nhau vẫn thuộc cùng nhóm "điều chủ thể biết", nên bản thân chúng không tạo thành xác thực nhiều yếu tố.

Kết quả xác thực thường cho hệ thống biết chủ thể nào đã được xác minh, bằng phương thức nào và ở mức độ tin cậy nào. Kết quả này là đầu vào cho bước quyết định quyền truy cập.

### Phân quyền: quyết định chủ thể được làm gì

Phân quyền (authorization) là quá trình quyết định một chủ thể đã được nhận diện và xác thực có được phép thực hiện một hành động cụ thể trên một tài nguyên trong một ngữ cảnh nhất định hay không.

Một quyết định phân quyền thường xét đến:

- Danh tính hoặc loại chủ thể: người dùng, nhóm, thiết bị hay dịch vụ.
- Tài nguyên: hồ sơ, tệp, dữ liệu, chức năng hoặc dịch vụ cần truy cập.
- Hành động: xem, tạo, sửa, xóa, phê duyệt, xuất dữ liệu hoặc quản trị.
- Ngữ cảnh: thời điểm, thiết bị, vị trí, mức rủi ro, trạng thái phiên hoặc mục đích nghiệp vụ.
- Chính sách: quy tắc cho phép, từ chối và các điều kiện đi kèm.

Ví dụ: một nhân viên đã đăng nhập thành công có thể được xem hồ sơ thuộc bộ phận của mình nhưng không được phê duyệt khoản chi vượt thẩm quyền. Xác thực xác nhận người đó là ai; phân quyền quyết định hành động nào người đó được thực hiện.

## 2. So sánh trực tiếp

| Khía cạnh | Định danh | Xác thực | Phân quyền |
|---|---|---|---|
| Câu hỏi | Bạn khai báo là ai? | Bằng chứng có xác nhận khai báo đó không? | Bạn được phép làm gì? |
| Đầu vào thường gặp | Tên tài khoản, mã chủ thể, mã thiết bị | Mật khẩu, yếu tố sở hữu, sinh trắc học, chứng chỉ và bằng chứng kiểm soát khóa riêng | Danh tính đã xác thực, tài nguyên, hành động, ngữ cảnh và chính sách |
| Kết quả | Tham chiếu đến một danh tính hoặc hồ sơ | Kết quả xác thực và mức độ tin cậy | Cho phép, từ chối hoặc yêu cầu điều kiện bổ sung |
| Rủi ro nếu làm sai | Tra cứu nhầm hồ sơ hoặc giả mạo tên chủ thể | Chấp nhận người không đúng danh tính | Cấp quyền vượt nhu cầu hoặc từ chối sai yêu cầu hợp lệ |
| Ví dụ | Nhập mã tài khoản | Chứng minh quyền kiểm soát yếu tố xác thực | Được xem báo cáo nhưng không được sửa báo cáo |

Ba bước có quan hệ phụ thuộc. Nếu hệ thống không biết đang đánh giá yêu cầu của danh tính nào, nó không thể xác thực đúng chủ thể. Nếu chưa có kết quả xác thực đáng tin cậy, hệ thống có thể đang cấp quyền dựa trên một danh tính giả. Nếu bỏ qua phân quyền, mọi người đã đăng nhập có nguy cơ nhận cùng một mức truy cập.

## 3. Quy trình truy cập từ yêu cầu đến quyết định

Một quy trình truy cập thông thường có thể mô tả như sau:

~~~text
Chủ thể gửi yêu cầu
        |
        v
Định danh: khai báo tài khoản hoặc danh tính
        |
        v
Xác thực: kiểm tra bằng chứng
        |
        v
Liên kết kết quả với danh tính đã xác minh
        |
        v
Phân quyền: đánh giá hành động, tài nguyên và chính sách
        |
        +---- Không được phép ----> Từ chối và ghi nhận sự kiện
        |
        +---- Được phép ----------> Thực hiện hành động trong phạm vi quyền
                                      |
                                      v
                               Ghi nhận và giám sát
~~~

Quy trình này là mô hình khái niệm. Một hệ thống thực tế có thể dùng dịch vụ định danh, nhà cung cấp xác thực, dịch vụ chính sách và dịch vụ tài nguyên riêng biệt. Các thành phần có thể trao đổi kết quả qua phiên hoặc thông điệp có bảo vệ. Dù triển khai theo cách nào, hệ thống vẫn cần giữ rõ ranh giới giữa bằng chứng xác thực và quyết định phân quyền.

### Ví dụ: nhân viên truy cập hồ sơ

Giả sử một nhân viên muốn mở hồ sơ khách hàng:

1. Nhân viên khai báo tài khoản của mình. Đây là định danh.
2. Hệ thống yêu cầu bằng chứng phù hợp, chẳng hạn mật khẩu kết hợp một yếu tố sở hữu. Hệ thống kiểm tra bằng chứng và liên kết kết quả với tài khoản. Đây là xác thực.
3. Dịch vụ hồ sơ kiểm tra vai trò, phạm vi dữ liệu được giao và hành động mà nhân viên yêu cầu. Đây là phân quyền.
4. Nếu chính sách cho phép xem hồ sơ đó, hệ thống trả dữ liệu trong phạm vi đã duyệt. Nếu không, yêu cầu bị từ chối dù đăng nhập thành công.

Nhân viên có thể xác thực thành công nhưng vẫn không được mở một hồ sơ nằm ngoài phạm vi công việc. Đây là hành vi đúng của một hệ thống có phân quyền.

## 4. Chứng chỉ số nằm ở đâu trong quy trình?

Chứng chỉ số là một cấu trúc dữ liệu được một tổ chức phát hành và ký số, dùng để liên kết một khóa công khai với thông tin về một chủ thể hoặc mục đích sử dụng. Tùy loại chứng chỉ, chủ thể có thể là cá nhân, thiết bị, máy chủ hoặc dịch vụ.

Trong mô hình khóa công khai:

- Khóa công khai có thể được chia sẻ và thường được đưa vào chứng chỉ.
- Khóa riêng cần được chủ thể kiểm soát và bảo vệ.
- Chữ ký của tổ chức phát hành cho phép bên kiểm tra xác minh chứng chỉ được phát hành dưới danh nghĩa tổ chức đó và nội dung chưa bị sửa đổi.

Chứng chỉ hỗ trợ xác thực khi bên yêu cầu chứng minh mình kiểm soát khóa riêng tương ứng với khóa công khai trong chứng chỉ. Ví dụ, bên kiểm tra gửi một thử thách mới; chủ thể dùng khóa riêng để tạo chữ ký trên thử thách; bên kiểm tra dùng khóa công khai trong chứng chỉ để xác minh chữ ký. Cách làm này giúp chứng minh quyền kiểm soát khóa riêng mà không cần gửi khóa riêng cho bên kiểm tra.

**Chỉ gửi một bản sao chứng chỉ không chứng minh người gửi đang kiểm soát khóa riêng.** Chứng chỉ chứa khóa công khai và thông tin đã được ký, không chứa bằng chứng rằng người đang trình chứng chỉ có thể sử dụng khóa riêng tương ứng. Bằng chứng kiểm soát khóa riêng là một phần của quy trình xác thực.

### Những điều cần kiểm tra với chứng chỉ

Khi sử dụng chứng chỉ làm cơ sở xác thực, hệ thống cần kiểm tra các yếu tố phù hợp với mục đích và chính sách:

- **Chữ ký và chuỗi tin cậy:** chữ ký chứng chỉ hợp lệ và dẫn đến một tổ chức phát hành nằm trong tập tin cậy của hệ thống.
- **Thời hạn:** chứng chỉ đang trong khoảng thời gian có hiệu lực theo đồng hồ và chính sách của bên kiểm tra.
- **Danh tính hoặc tên chủ thể:** thông tin định danh trong chứng chỉ phù hợp với danh tính hoặc tên dịch vụ mà bên kiểm tra mong đợi.
- **Mục đích sử dụng:** các trường chỉ định mục đích và giới hạn sử dụng của chứng chỉ phù hợp với hoạt động xác thực đang thực hiện.
- **Trạng thái chứng chỉ:** chứng chỉ chưa bị thu hồi theo cơ chế kiểm tra trạng thái được hệ thống sử dụng.
- **Bằng chứng kiểm soát khóa riêng:** chủ thể hoàn thành thử thách hoặc cơ chế chứng minh quyền kiểm soát tương ứng.

Việc xác minh chứng chỉ trả lời câu hỏi liệu khóa công khai có được liên kết đáng tin cậy với thông tin chủ thể theo chính sách hay không. Việc xác thực còn cần bằng chứng chủ thể đang kiểm soát khóa riêng. Sau đó, hệ thống mới ánh xạ danh tính đã xác thực sang quyền và chính sách truy cập.

### Ví dụ: thiết bị dùng chứng chỉ để kết nối

Một thiết bị được cấp chứng chỉ trong quá trình đăng ký. Khi thiết bị yêu cầu kết nối với dịch vụ:

1. Thiết bị trình chứng chỉ chứa khóa công khai và thông tin nhận diện thiết bị.
2. Dịch vụ kiểm tra chuỗi tin cậy, thời hạn, mục đích sử dụng và trạng thái chứng chỉ theo chính sách.
3. Thiết bị chứng minh quyền kiểm soát khóa riêng tương ứng.
4. Dịch vụ liên kết kết quả với danh tính thiết bị đã đăng ký.
5. Chính sách truy cập quyết định thiết bị được kết nối tới tài nguyên hoặc chức năng nào.

Chứng chỉ hợp lệ không tự động cấp quyền truy cập toàn bộ hệ thống. Một thiết bị có thể được xác thực thành công nhưng chỉ được truy cập một nhóm dịch vụ nhất định.

## 5. Xác thực thành công không đồng nghĩa được cấp quyền

Một lỗi thiết kế phổ biến là xem trạng thái đăng nhập thành công như một quyền truy cập tổng quát. Điều đó làm mờ ranh giới giữa xác thực và phân quyền.

Hãy xem các trường hợp sau:

| Tình huống | Xác thực | Phân quyền |
|---|---|---|
| Nhân viên đăng nhập hợp lệ và xem báo cáo thuộc phạm vi công việc | Thành công | Cho phép |
| Nhân viên đăng nhập hợp lệ nhưng yêu cầu xem dữ liệu thuộc bộ phận khác | Thành công | Từ chối |
| Thiết bị trình chứng chỉ hợp lệ và chứng minh kiểm soát khóa riêng, nhưng yêu cầu chức năng quản trị | Thành công | Từ chối nếu thiết bị không có quyền quản trị |
| Người lạ biết tên tài khoản nhưng không cung cấp được bằng chứng hợp lệ | Thất bại | Không cấp quyền dựa trên khai báo đó |

Một kết quả xác thực nên được hiểu là bằng chứng cho danh tính trong một ngữ cảnh và khoảng thời gian nhất định. Quyết định phân quyền còn phụ thuộc vào tài nguyên và hành động cụ thể. Một phiên được xác thực không nên được xem là giấy phép vô thời hạn cho mọi thao tác.

## 6. Các mô hình phân quyền thường gặp

Sau khi xác thực, hệ thống có thể đánh giá quyền theo nhiều mô hình. Các mô hình này trả lời câu hỏi quyền được gắn và kiểm tra như thế nào.

### Phân quyền dựa trên vai trò

RBAC (Role-Based Access Control) gán quyền cho vai trò; người dùng hoặc chủ thể được gán một hay nhiều vai trò. Ví dụ, vai trò "người xem" có quyền đọc báo cáo, vai trò "người phê duyệt" có thêm quyền phê duyệt trong phạm vi được giao.

Vai trò giúp quản lý quyền theo nhóm trách nhiệm, nhưng cần tránh cấp vai trò quá rộng hoặc để quyền cũ tồn tại sau khi nhiệm vụ thay đổi.

### Phân quyền dựa trên thuộc tính

ABAC (Attribute-Based Access Control) đánh giá các thuộc tính của chủ thể, tài nguyên, hành động và môi trường. Ví dụ, một nhân viên chỉ được xem hồ sơ nếu hồ sơ thuộc đơn vị của họ, yêu cầu đến từ thiết bị đạt điều kiện và hành động là đọc.

ABAC phù hợp khi quyết định phụ thuộc nhiều điều kiện. Tuy nhiên, chính sách cần được thiết kế, kiểm tra và giám sát cẩn thận để tránh quy tắc mâu thuẫn hoặc khó giải thích.

### Phân quyền dựa trên quyền sở hữu hoặc quan hệ

Một số hệ thống cho phép chủ sở hữu tài nguyên quyết định người khác có thể xem hoặc sửa tài nguyên. Hệ thống khác đánh giá quan hệ giữa chủ thể và đối tượng, chẳng hạn người phụ trách một hồ sơ hoặc thành viên của một nhóm dự án.

Các mô hình có thể được kết hợp. Dù chọn mô hình nào, quyết định cuối cùng vẫn phải gắn với chủ thể đã được xác thực, hành động, tài nguyên và ngữ cảnh cụ thể.

## 7. Nguyên tắc thiết kế để ba bước phối hợp an toàn

### Không xem định danh là bí mật

Tên tài khoản, mã nhân viên, địa chỉ thư điện tử hoặc tên thiết bị thường cần được chia sẻ để hệ thống định tuyến yêu cầu. Chúng có thể giúp tìm đúng hồ sơ nhưng không phải bằng chứng xác thực. Không cấp quyền chỉ vì yêu cầu chứa một mã định danh hợp lệ.

### Chọn mức xác thực phù hợp với rủi ro

Tài nguyên và hành động có mức độ rủi ro khác nhau. Một thao tác xem thông tin thông thường có thể yêu cầu mức xác thực khác với thao tác thay đổi thông tin thanh toán hoặc quản trị hệ thống. Có thể yêu cầu xác thực tăng cường khi rủi ro thay đổi, nhưng cần xác định rõ điều kiện kích hoạt và thời hạn hiệu lực.

### Cấp quyền tối thiểu cần thiết

Chủ thể chỉ nên nhận những quyền cần cho nhiệm vụ của mình. Giới hạn quyền theo tài nguyên, hành động và thời gian giúp giảm thiệt hại nếu tài khoản, thiết bị hoặc phiên bị xâm phạm. Khi nhiệm vụ kết thúc, quyền tạm thời cần được thu hồi.

### Kiểm tra quyền tại điểm truy cập tài nguyên

Không nên chỉ kiểm tra quyền ở giao diện hoặc ở bước đăng nhập. Mỗi yêu cầu truy cập tài nguyên cần được kiểm tra theo chính sách phù hợp. Một người có thể được phép mở một chức năng nhưng không được phép đọc mọi bản ghi mà chức năng đó có thể truy cập.

### Có mặc định từ chối khi thiếu bằng chứng hoặc chính sách

Nếu không xác thực được danh tính, không kiểm tra được trạng thái cần thiết hoặc không có chính sách cho phép rõ ràng, hệ thống nên từ chối yêu cầu theo nguyên tắc mặc định từ chối. Không nên tự suy diễn quyền từ việc thiếu thông tin.

### Duy trì vòng đời danh tính và thông tin xác thực

Danh tính, tài khoản, thiết bị, chứng chỉ và quyền đều có vòng đời. Khi người dùng rời tổ chức, thiết bị bị mất, khóa riêng bị lộ hoặc chứng chỉ bị thu hồi, hệ thống cần có quy trình cập nhật trạng thái, thu hồi thông tin xác thực và đánh giá lại quyền liên quan.

### Ghi nhận sự kiện có ý nghĩa

Nhật ký nên phân biệt các sự kiện như định danh không tìm thấy, xác thực thất bại, chứng chỉ không hợp lệ, quyền bị từ chối và hành động được cho phép. Ghi nhận đúng loại sự kiện giúp điều tra sự cố và nhận diện cấu hình sai. Nhật ký cũng cần tránh lưu bí mật xác thực hoặc dữ liệu nhạy cảm không cần thiết.

## 8. Những nhầm lẫn thường gặp

- **"Biết tên tài khoản nghĩa là đã xác thực."** Sai. Tên tài khoản chỉ giúp khai báo hoặc tra cứu danh tính.
- **"Đăng nhập thành công thì được dùng mọi chức năng."** Sai. Xác thực xác nhận danh tính; phân quyền quyết định hành động cụ thể.
- **"Có chứng chỉ là đã chứng minh quyền kiểm soát khóa riêng."** Sai. Cần kiểm tra chứng chỉ và yêu cầu bằng chứng kiểm soát khóa riêng tương ứng.
- **"Chứng chỉ hợp lệ tự cấp quyền truy cập."** Sai. Chứng chỉ là một phần của cơ chế xác thực; quyền truy cập do chính sách phân quyền quyết định.
- **"Người dùng có vai trò thì không cần kiểm tra tài nguyên."** Sai. Vai trò là một đầu vào chính sách; phạm vi tài nguyên, hành động và ngữ cảnh vẫn có thể giới hạn quyền.
- **"Xác thực một lần thì quyền luôn hợp lệ."** Sai. Quyền có thể thay đổi; phiên có thể hết hạn; thông tin xác thực có thể bị thu hồi hoặc rủi ro của yêu cầu có thể tăng.
- **"Không có quy tắc từ chối thì có thể cho phép."** Đây là lựa chọn nguy hiểm. Chính sách nên quy định rõ hành động được phép và mặc định từ chối khi không đủ căn cứ.

## 9. Bài tập tự kiểm tra

1. Một người nhập đúng mã tài khoản nhưng không cung cấp được bằng chứng xác thực. Hệ thống đã hoàn thành bước nào và còn thiếu bước nào?
2. Một nhân viên xác thực thành công nhưng bị từ chối khi mở hồ sơ ngoài phạm vi công việc. Giải thích vì sao đây không phải lỗi xác thực.
3. Một thiết bị gửi chứng chỉ số hợp lệ nhưng không chứng minh được quyền kiểm soát khóa riêng. Hệ thống có đủ cơ sở xác thực thiết bị không? Vì sao?
4. Một thiết bị đã được xác thực bằng chứng chỉ và được phép kết nối tới dịch vụ giám sát. Thiết bị có đương nhiên được quyền thay đổi cấu hình dịch vụ không? Hãy xác định đầu vào cần có cho quyết định phân quyền.
5. Phân loại từng thông tin sau theo vai trò chính: mã người dùng, mật khẩu, khóa riêng, vai trò công việc, tên tài nguyên và hành động "xóa". Giải thích thông tin nào dùng để định danh, xác thực hoặc phân quyền.
6. Thiết kế quy trình truy cập một tài liệu nội bộ, nêu rõ dữ liệu định danh, bằng chứng xác thực, chính sách phân quyền và sự kiện cần ghi nhật ký.

## Kết luận

Định danh cho biết chủ thể khai báo mình là ai; xác thực kiểm tra bằng chứng cho khai báo đó; phân quyền quyết định chủ thể được làm gì với tài nguyên cụ thể. Chứng chỉ số có thể hỗ trợ xác thực bằng cách liên kết khóa công khai với danh tính, nhưng chủ thể còn phải chứng minh quyền kiểm soát khóa riêng. Sau khi danh tính được xác thực, hệ thống vẫn phải áp dụng chính sách phân quyền theo hành động, tài nguyên và ngữ cảnh. Giữ ranh giới rõ ràng giữa ba bước là nền tảng để xây dựng kiểm soát truy cập đáng tin cậy.
