# Chế độ bắt buộc hoặc tùy chọn chứng chỉ máy khách

Trong TLS hai chiều (mutual TLS hoặc mTLS), máy chủ có thể yêu cầu máy khách trình chứng chỉ số để chứng minh danh tính. Khi triển khai, cần quyết định chứng chỉ máy khách là **bắt buộc** hay **tùy chọn**. Ở chế độ bắt buộc, kết nối chỉ được tiếp tục khi máy khách cung cấp chứng chỉ đáp ứng các điều kiện xác minh. Ở chế độ tùy chọn, máy chủ có thể chấp nhận máy khách không trình chứng chỉ, nhưng phải nhận biết rõ kết nối đó chưa có danh tính máy khách được xác thực bằng chứng chỉ.

Lựa chọn này ảnh hưởng trực tiếp tới ranh giới tin cậy. Nếu hệ thống cho phép kết nối không có chứng chỉ nhưng ứng dụng vẫn coi kết nối đó như đã xác thực, người gọi có thể truy cập tài nguyên vượt quá quyền được cấp. Ngược lại, nếu bắt buộc chứng chỉ ở một điểm truy cập vốn phục vụ nhiều nhóm client khác nhau, các client không được cấp chứng chỉ có thể không kết nối được.

Bài học trình bày cách lựa chọn và thực thi hai chế độ ở mức bảo mật hệ thống nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt yêu cầu trình chứng chỉ với yêu cầu chứng chỉ bắt buộc phải hợp lệ.
- Giải thích hành vi của máy chủ và máy khách khi chứng chỉ được yêu cầu nhưng máy khách không có chứng chỉ phù hợp.
- Phân biệt chế độ bắt buộc, tùy chọn và xác thực một chiều.
- Xác định các điều kiện xác minh chứng chỉ máy khách, bao gồm chuỗi tin cậy, thời hạn, mục đích và bằng chứng kiểm soát khóa riêng.
- Thiết kế cách ánh xạ danh tính chứng chỉ sang quyền ứng dụng mà không coi kết nối tùy chọn là đã xác thực.
- Lập ma trận kiểm thử cho trường hợp có chứng chỉ, không có chứng chỉ và chứng chỉ không hợp lệ.

## 1. Chứng chỉ máy khách có vai trò gì trong mTLS?

Trong TLS thông thường với xác thực máy chủ, máy khách xác minh chứng chỉ của máy chủ. Máy chủ chứng minh danh tính dịch vụ và máy khách thiết lập kênh bảo mật tới đúng dịch vụ.

Với mTLS, máy chủ cũng yêu cầu máy khách chứng minh danh tính bằng chứng chỉ. Mỗi phía xác minh phía còn lại theo chính sách:

~~~text
XÁC THỰC MÁY CHỦ
Máy khách  ---------------------->  Máy chủ
           xác minh chứng chỉ máy chủ

XÁC THỰC HAI CHIỀU
Máy khách  <--------------------->  Máy chủ
           xác minh chứng chỉ
           của cả hai phía
~~~

Chứng chỉ máy khách thường đại diện cho một người dùng, thiết bị, dịch vụ hoặc tổ chức. Nó chứa khóa công khai và thông tin định danh được CA ký. Trong quá trình bắt tay, máy khách còn phải chứng minh quyền kiểm soát khóa riêng tương ứng; chỉ gửi bản sao chứng chỉ không đủ chứng minh quyền sử dụng khóa.

Máy chủ sau đó cần ánh xạ danh tính đã xác thực sang một hồ sơ hoặc chủ thể được quản lý. Việc xác thực chứng chỉ không tự cấp quyền đọc dữ liệu, gọi API hay thực hiện thao tác quản trị.

## 2. Phân biệt yêu cầu chứng chỉ và bắt buộc chứng chỉ

Hai quyết định cần được tách rõ:

1. **Máy chủ có yêu cầu máy khách trình chứng chỉ trong bắt tay không?**
2. **Nếu máy khách không trình chứng chỉ hoặc không có chứng chỉ phù hợp, máy chủ có cho phép kết nối tiếp tục không?**

Máy chủ có thể gửi yêu cầu chứng chỉ nhưng vẫn cho phép bắt tay tiếp tục nếu máy khách không có chứng chỉ. Đây là chế độ xác thực tùy chọn. Nếu máy chủ yêu cầu chứng chỉ hợp lệ và từ chối khi không nhận được chứng chỉ phù hợp, đó là chế độ bắt buộc.

| Chế độ | Máy chủ yêu cầu chứng chỉ? | Máy khách không trình chứng chỉ | Ý nghĩa xác thực |
|---|---|---|---|
| Không dùng xác thực client bằng chứng chỉ | Không | Bắt tay tiếp tục theo xác thực máy chủ | Không có danh tính client được xác minh bằng chứng chỉ |
| Tùy chọn | Có | Có thể tiếp tục nếu chính sách cho phép | Kết nối không có chứng chỉ phải được xem là chưa xác thực bằng mTLS |
| Bắt buộc | Có | Bắt tay bị từ chối hoặc không được chấp nhận | Chỉ client có chứng chỉ hợp lệ mới được thiết lập kết nối theo chính sách |

Vì vậy, "đã gửi yêu cầu chứng chỉ" không đồng nghĩa "đã xác thực client". Trạng thái cuối cùng của quá trình bắt tay và quyết định ứng dụng phải phản ánh liệu client thực sự cung cấp được danh tính hợp lệ hay không.

## 3. Hành vi trong quá trình bắt tay TLS

### Máy chủ gửi yêu cầu CertificateRequest

Khi cần xác thực client, máy chủ gửi thông điệp yêu cầu chứng chỉ trong quá trình bắt tay. Yêu cầu có thể chỉ ra loại chứng chỉ, thuật toán chữ ký và các CA mà máy chủ chấp nhận hoặc muốn client ưu tiên lựa chọn.

Danh sách CA trong yêu cầu giúp client chọn chứng chỉ phù hợp. Nó không thay thế trust store hoặc chính sách xác minh ở phía máy chủ. Máy chủ vẫn phải tự xác minh chuỗi chứng nhận và danh tính của chứng chỉ nhận được.

### Máy khách có chứng chỉ phù hợp

Nếu client có chứng chỉ đáp ứng yêu cầu, client gửi chứng chỉ và bằng chứng trong bắt tay cho thấy nó kiểm soát khóa riêng tương ứng. Máy chủ xác minh chữ ký trong bắt tay, chuỗi chứng nhận, mục đích sử dụng, thời hạn, trạng thái thu hồi và các chính sách khác.

Nếu tất cả điều kiện bắt buộc đạt, máy chủ có thể xác nhận danh tính client và tiếp tục thiết lập kết nối.

### Máy khách không có chứng chỉ phù hợp

Nếu client không có chứng chỉ phù hợp, giao thức cho phép client biểu thị rằng không có chứng chỉ để gửi, tùy phiên bản TLS. Trong TLS 1.2, client có thể gửi danh sách chứng chỉ rỗng. Trong TLS 1.3, client gửi thông điệp Certificate rỗng khi không có chứng chỉ thích hợp.

Sau đó, hành vi phụ thuộc chính sách máy chủ:

- Ở chế độ bắt buộc, máy chủ từ chối kết nối vì không nhận được bằng chứng danh tính cần thiết.
- Ở chế độ tùy chọn, máy chủ có thể tiếp tục bắt tay nhưng phải đánh dấu kết nối là không có client certificate authentication.

### Máy khách gửi chứng chỉ nhưng chứng chỉ không hợp lệ

Chế độ tùy chọn thường chỉ có nghĩa là chấp nhận trường hợp không có chứng chỉ. Nó không nên được hiểu là bỏ qua một chứng chỉ đã trình nhưng không hợp lệ. Nếu client gửi chứng chỉ sai chữ ký, hết hạn, không đáng tin, sai mục đích hoặc không chứng minh được quyền kiểm soát khóa riêng, chính sách an toàn thường phải từ chối xác thực và có thể từ chối cả kết nối.

Một số sản phẩm có tùy chọn cấu hình riêng cho việc xử lý chứng chỉ không đáng tin. Không nên dựa vào tên tùy chọn hoặc giả định chung; cần xác minh hành vi thực tế và bảo đảm ứng dụng không coi chứng chỉ lỗi là danh tính đã xác thực.

## 4. Khác biệt cần lưu ý giữa TLS 1.2 và TLS 1.3

TLS 1.2 và TLS 1.3 đều hỗ trợ yêu cầu chứng chỉ client trong bắt tay, nhưng cấu trúc và vị trí thông điệp khác nhau.

| Khía cạnh | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Yêu cầu chứng chỉ | Máy chủ gửi CertificateRequest trong bắt tay | Máy chủ gửi CertificateRequest trong bắt tay |
| Không có chứng chỉ phù hợp | Client có thể gửi Certificate với danh sách rỗng | Client gửi Certificate rỗng |
| Máy chủ quyết định | Máy chủ quyết định có tiếp tục khi không có chứng chỉ hay không | Máy chủ quyết định có tiếp tục khi không có chứng chỉ hay không |
| Bằng chứng kiểm soát khóa | Client ký dữ liệu bắt tay theo cơ chế giao thức | Client gửi CertificateVerify để chứng minh kiểm soát khóa riêng |
| Xác thực sau bắt tay | Không có cơ chế post-handshake client authentication chuẩn như TLS 1.3 | Có thể dùng post-handshake authentication khi được hỗ trợ và đã thương lượng |

Trong cả hai phiên bản, việc client gửi danh sách chứng chỉ rỗng không tự quyết định kết nối phải thành công hay thất bại. Chính sách máy chủ quyết định chế độ bắt buộc hay tùy chọn.

TLS 1.3 còn hỗ trợ xác thực client sau bắt tay trong một số trường hợp. Cơ chế này không có nghĩa ứng dụng có thể tùy tiện nâng một kết nối chưa xác thực thành đã xác thực. Máy chủ phải yêu cầu, hoàn tất và xác minh quy trình đó trước khi cho phép thao tác cần danh tính client.

## 5. Điều kiện xác minh chứng chỉ máy khách

Khi client trình chứng chỉ, máy chủ cần xác minh đầy đủ. Không nên chỉ kiểm tra rằng chứng chỉ có thể đọc được hoặc được một CA nào đó ký.

### Chuỗi tin cậy

Máy chủ xây dựng đường dẫn từ chứng chỉ client tới CA hoặc điểm tin cậy được phép cho mục đích xác thực client. Nên dùng tập CA phù hợp với nhóm client hoặc đối tác, thay vì chấp nhận mọi CA trong một kho tin cậy quá rộng nếu không cần thiết.

### Danh tính

Thông tin định danh trong chứng chỉ phải ánh xạ được tới một chủ thể đã đăng ký. Có thể dùng Subject, Subject Alternative Name hoặc thuộc tính theo hồ sơ chứng chỉ đã thống nhất. Quy tắc ánh xạ cần rõ ràng, duy nhất trong phạm vi cần thiết và không dựa vào chuỗi tên tùy ý do client tự khai báo.

### Thời hạn và trạng thái thu hồi

Chứng chỉ phải nằm trong khoảng Not Before và Not After tại thời điểm đánh giá. Máy chủ cũng cần kiểm tra trạng thái thu hồi theo chính sách, chẳng hạn qua OCSP, OCSP stapling, CRL hoặc cơ chế trạng thái được tổ chức sử dụng.

### Mục đích sử dụng và loại khóa

Nếu chứng chỉ có Extended Key Usage (EKU), mục đích clientAuth phải phù hợp với xác thực client. Key Usage và loại khóa phải cho phép hoạt động ký cần thiết trong bắt tay. Nếu chứng chỉ được cấp cho mục đích khác, không nên chấp nhận nó chỉ vì chuỗi tin cậy hợp lệ.

### Bằng chứng kiểm soát khóa riêng

Máy chủ phải xác minh bằng chứng trong bắt tay rằng client kiểm soát khóa riêng tương ứng với khóa công khai trong chứng chỉ. Một bản sao chứng chỉ có thể được công khai và sao chép; nó không chứng minh người gửi có quyền sử dụng khóa riêng.

### Các ràng buộc khác

Máy chủ cần áp dụng Basic Constraints, Key Usage của CA, path length, Name Constraints, critical extensions và các chính sách đường dẫn có liên quan. Việc chứng chỉ client được CA ký hợp lệ không miễn trừ các kiểm tra này.

## 6. Chế độ bắt buộc: khi nào nên dùng?

Chế độ bắt buộc phù hợp khi mọi client được phép truy cập phải có danh tính mật mã đã đăng ký trước. Ví dụ:

- Giao tiếp giữa các dịch vụ nội bộ đã được quản lý.
- Thiết bị thuộc tổ chức kết nối tới cổng điều khiển hoặc dịch vụ nhạy cảm.
- API đối tác chỉ dành cho tổ chức đã được cấp chứng chỉ.
- Hệ thống quản trị yêu cầu xác thực mạnh cho mọi kết nối.

### Ưu điểm

- Không cho phép client ẩn danh đi qua điểm kết nối yêu cầu mTLS.
- Chính sách xác thực rõ ràng và dễ kiểm tra ở ranh giới kết nối.
- Có thể gắn danh tính client với chứng chỉ và hồ sơ đã đăng ký.
- Giảm nguy cơ ứng dụng vô tình xử lý yêu cầu từ client chưa được xác thực.

### Chi phí và rủi ro vận hành

- Mỗi client cần được cấp, phân phối và bảo vệ chứng chỉ cùng khóa riêng.
- Chứng chỉ hết hạn, bị thu hồi hoặc không được gia hạn đúng hạn có thể làm gián đoạn kết nối.
- Client mới phải được đăng ký và cấp thông tin xác thực trước khi truy cập.
- Hệ thống phải xử lý vòng đời khóa, thay thiết bị, chuyển chủ sở hữu và thu hồi.
- Nếu máy chủ dùng tập CA sai hoặc quá hẹp, client hợp lệ có thể bị từ chối.

### Điều kiện triển khai

Trước khi bật chế độ bắt buộc, cần có:

1. Quy trình xác minh danh tính và cấp chứng chỉ cho client.
2. Kênh phân phối chứng chỉ và khóa riêng an toàn.
3. Danh mục client, chủ sở hữu và thời hạn chứng chỉ.
4. Quy trình gia hạn, thu hồi và thay khóa.
5. Tập CA tin cậy và chính sách xác minh riêng cho client.
6. Cơ chế giám sát lỗi xác thực và hỗ trợ client.
7. Phương án cấp lại thông tin xác thực khi thiết bị mất hoặc bị thay thế.

Nếu chưa có quy trình cấp phát và thu hồi, bắt buộc mTLS có thể tạo ra điểm gián đoạn vận hành khó khắc phục.

## 7. Chế độ tùy chọn: khi nào nên dùng?

Chế độ tùy chọn phù hợp khi một điểm kết nối phục vụ nhiều nhóm client, trong đó chỉ một số nhóm có chứng chỉ client. Ví dụ:

- Một cổng dịch vụ nhận cả client nội bộ có chứng chỉ và client bên ngoài dùng cơ chế xác thực khác.
- Giai đoạn chuyển đổi từ xác thực không dùng chứng chỉ sang mTLS.
- Một dịch vụ hỗ trợ client có chứng chỉ cho các chức năng nâng cao, đồng thời cho phép nhóm khác truy cập chức năng công khai.

### Lợi ích

- Hỗ trợ chuyển đổi từng bước mà không buộc mọi client phải được cấp chứng chỉ ngay lập tức.
- Có thể phục vụ các nhóm client khác nhau tại cùng một điểm kết nối nếu phân quyền được thiết kế rõ.
- Cho phép cung cấp một phần chức năng công khai hoặc ít nhạy cảm cho client không có chứng chỉ.

### Rủi ro

- Kết nối không có chứng chỉ vẫn có thể hoàn tất TLS; ứng dụng có thể nhầm nó với kết nối đã xác thực.
- Một số luồng xử lý có thể không kiểm tra trạng thái chứng chỉ trước khi cho phép truy cập.
- Nếu danh tính chứng chỉ được dùng để cấp quyền nhưng trạng thái xác thực không được truyền chính xác, có thể xảy ra nhầm lẫn danh tính.
- Việc chuyển từ tùy chọn sang bắt buộc có thể gây lỗi cho client chưa được đăng ký.

### Quy tắc an toàn cho chế độ tùy chọn

- Phân biệt rõ trạng thái có chứng chỉ hợp lệ và không có chứng chỉ.
- Nếu client không trình chứng chỉ, chỉ cho phép luồng truy cập không yêu cầu danh tính mTLS.
- Nếu client trình chứng chỉ nhưng chứng chỉ không hợp lệ, xử lý theo chính sách từ chối; không tự động hạ xuống trạng thái vô danh.
- Không ánh xạ kết nối không có chứng chỉ thành tài khoản mặc định có quyền rộng.
- Áp dụng phân quyền ở tầng ứng dụng cho mọi yêu cầu.
- Ghi nhật ký trạng thái xác thực và lý do từ chối.
- Đặt thời hạn cho giai đoạn tùy chọn nếu nó được dùng để chuyển đổi sang bắt buộc.

## 8. Ma trận quyết định cho các trường hợp client

Chính sách cần xác định trước kết quả mong muốn cho từng tình huống. Bảng dưới đây là một mẫu để tổ chức điều chỉnh:

| Trường hợp | Chế độ bắt buộc | Chế độ tùy chọn an toàn |
|---|---|---|
| Client gửi chứng chỉ hợp lệ và chứng minh khóa riêng | Chấp nhận kết nối, sau đó phân quyền | Chấp nhận kết nối, đánh dấu danh tính client đã xác thực |
| Client không gửi chứng chỉ | Từ chối | Có thể tiếp tục nhưng không có danh tính mTLS |
| Client gửi chứng chỉ hết hạn | Từ chối | Từ chối chứng chỉ; không coi là client đã xác thực |
| Client gửi chứng chỉ không được CA tin cậy ký | Từ chối | Từ chối chứng chỉ theo chính sách |
| Client gửi chứng chỉ sai mục đích | Từ chối | Từ chối chứng chỉ theo chính sách |
| Client không chứng minh được quyền kiểm soát khóa riêng | Từ chối | Từ chối xác thực; không được gán danh tính từ chứng chỉ |
| Client có chứng chỉ hợp lệ nhưng không có quyền ứng dụng | Kết nối có thể được xác thực, yêu cầu bị từ chối | Kết nối có thể được xác thực, yêu cầu bị từ chối |

Điểm phân biệt quan trọng: ở chế độ tùy chọn, việc không có chứng chỉ có thể được cho phép; việc gửi một chứng chỉ không hợp lệ không nên trở thành cách để bỏ qua kiểm tra.

## 9. Xác thực và phân quyền phải được tách biệt

Sau khi xác minh chứng chỉ, máy chủ có thể biết client là dịch vụ, thiết bị hoặc người dùng nào. Ứng dụng vẫn cần quyết định danh tính đó được phép làm gì.

Ví dụ, hai dịch vụ đều có chứng chỉ hợp lệ:

- Dịch vụ báo cáo chỉ được đọc dữ liệu tổng hợp.
- Dịch vụ quản trị được phép thay đổi cấu hình trong phạm vi được phê duyệt.

Cả hai đều hoàn tất mTLS, nhưng quyền của chúng khác nhau. Không nên cấp cùng quyền chỉ vì cả hai chứng chỉ đều được CA tin cậy phát hành.

Với chế độ tùy chọn, ứng dụng cần ít nhất phân biệt:

- Client đã được xác thực bằng chứng chỉ và đã ánh xạ danh tính.
- Client không trình chứng chỉ và chưa có danh tính mTLS.
- Client đã trình chứng chỉ nhưng xác thực thất bại.

Không được gộp hai trạng thái sau thành một trạng thái "đã kết nối". Trạng thái bắt tay thành công chỉ nói rằng kênh TLS được thiết lập; nó không tự chứng minh client có danh tính hoặc quyền truy cập.

## 10. Ranh giới tin cậy và kiến trúc triển khai

Trong kiến trúc có bộ cân bằng tải, reverse proxy, API gateway hoặc cổng bảo mật, cần xác định thành phần nào thực sự kết thúc TLS.

### TLS kết thúc tại proxy hoặc gateway

Nếu proxy kết thúc TLS từ client, proxy là thành phần nhận và xác minh chứng chỉ client. Kết nối từ proxy tới máy chủ phía sau là một kết nối riêng. Máy chủ phía sau không nên tự tin vào một header chứa danh tính client trừ khi:

- Chỉ proxy được phép gửi header đó.
- Kết nối proxy tới backend được xác thực và bảo vệ.
- Header từ client bên ngoài đã bị loại bỏ hoặc ghi đè.
- Danh tính được truyền có nguồn gốc và tính toàn vẹn được bảo vệ.
- Backend áp dụng chính sách tin cậy rõ ràng với proxy.

Nếu backend cũng cần xác thực mật mã độc lập, có thể dùng mTLS giữa proxy và backend. Đây là một quan hệ xác thực riêng, không tự động kế thừa danh tính client đầu cuối.

### TLS kết thúc tại dịch vụ đích

Nếu TLS kết thúc trực tiếp tại dịch vụ, dịch vụ đó phải yêu cầu, xác minh và ánh xạ chứng chỉ client. Mọi nút hoặc vùng triển khai cần có chính sách tương thích để tránh một số nút bắt buộc và một số nút tùy chọn ngoài dự kiến.

### Không để chế độ tùy chọn bị hiểu nhầm ở lớp sau

Nếu một proxy cho phép client không có chứng chỉ nhưng backend mặc định tin rằng mọi yêu cầu đến từ proxy đều đã xác thực bằng mTLS, ranh giới tin cậy đã bị hiểu sai. Cần truyền trạng thái xác thực một cách bảo vệ và chỉ cho phép backend tin nguồn đã được xác minh.

## 11. Chuyển từ tùy chọn sang bắt buộc

Một tổ chức có thể bắt đầu với chế độ tùy chọn để đo lường client, sau đó chuyển sang bắt buộc. Quá trình chuyển đổi cần có dữ liệu và mốc kết thúc rõ ràng.

### Giai đoạn 1: quan sát

- Bật yêu cầu chứng chỉ nhưng cho phép client không có chứng chỉ tiếp tục vào phạm vi chức năng phù hợp.
- Ghi nhận nhóm client có chứng chỉ hợp lệ, không có chứng chỉ và có chứng chỉ lỗi.
- Xác định chủ sở hữu các client chưa được cấp chứng chỉ.
- Không cấp quyền nhạy cảm cho các kết nối không có danh tính mTLS.

### Giai đoạn 2: cấp phát và hỗ trợ

- Xác minh danh tính các client cần tiếp tục truy cập.
- Cấp chứng chỉ và khóa riêng theo quy trình an toàn.
- Phân phối chứng chỉ, chuỗi trung gian và cấu hình CA phù hợp.
- Kiểm tra gia hạn, thu hồi và thay khóa.
- Thử nghiệm trên từng nhóm client đại diện.

### Giai đoạn 3: giới hạn phạm vi tùy chọn

- Chuyển các nhóm đã sẵn sàng sang yêu cầu bắt buộc.
- Giới hạn client không chứng chỉ vào chức năng công khai hoặc môi trường chuyển tiếp.
- Thông báo thời hạn cuối cho các client còn lại.
- Theo dõi lỗi và hỗ trợ xử lý theo chủ sở hữu.

### Giai đoạn 4: thực thi bắt buộc

- Chuyển chính sách tại điểm kết thúc TLS sang bắt buộc.
- Từ chối client không cung cấp chứng chỉ hợp lệ.
- Kiểm tra tất cả nút, vùng, gateway và đường dự phòng.
- Theo dõi lỗi xác thực và xác nhận các client hợp lệ vẫn hoạt động.
- Gỡ cấu hình ngoại lệ khi không còn cần thiết.

Nếu một client không thể nâng cấp, cần quyết định có loại bỏ client, cung cấp một điểm truy cập riêng với phạm vi quyền hạn chế hay giữ ngoại lệ có thời hạn. Không nên âm thầm giữ chế độ tùy chọn vô thời hạn cho một dịch vụ nhạy cảm.

## 12. Lỗi và tình huống vận hành

### Client không gửi chứng chỉ

Ở chế độ bắt buộc, từ chối kết nối và ghi nhận rằng thiếu bằng chứng xác thực client. Ở chế độ tùy chọn, chỉ cho phép phạm vi chức năng không yêu cầu danh tính mTLS.

### Client gửi chứng chỉ không được tin cậy

Kiểm tra CA phát hành, chuỗi trung gian, kho tin cậy và mục đích chứng chỉ. Không tự động thêm CA mới vào tập tin cậy chỉ để kết nối thành công. Việc mở rộng tin cậy cần phê duyệt.

### Client gửi chứng chỉ đã hết hạn hoặc bị thu hồi

Từ chối chứng chỉ theo chính sách. Yêu cầu cấp lại hoặc thay khóa nếu cần. Không chuyển kết nối sang trạng thái vô danh để bỏ qua lỗi chứng chỉ nếu client đã cố gắng xác thực bằng chứng chỉ.

### Client không có khóa riêng

Một bản sao chứng chỉ có thể được phân phối công khai nhưng không thể hoàn tất bằng chứng kiểm soát khóa riêng. Cần cấp lại hoặc khôi phục khóa theo quy trình được phê duyệt; không được coi việc gửi chứng chỉ là đủ.

### Máy chủ thay đổi CA tin cậy

Việc thay đổi tập CA có thể khiến client hợp lệ bị từ chối hoặc mở rộng phạm vi client được chấp nhận. Cần kiểm thử đường dẫn, phân phối thay đổi có kiểm soát và theo dõi nhóm client bị ảnh hưởng.

### Session resumption sau khi thu hồi

Phiên tiếp tục có thể không thực hiện lại toàn bộ trao đổi chứng chỉ. Nếu chứng chỉ client bị thu hồi hoặc quyền đã thay đổi, cần xem xét thời hạn session ticket, cơ chế xoay khóa ticket, hủy phiên và kiểm tra quyền ở tầng ứng dụng. Không nên giả định thu hồi chứng chỉ tự động chấm dứt mọi phiên đã được thiết lập.

## 13. Nhật ký, giám sát và kiểm thử

Để vận hành đúng hai chế độ, hệ thống cần ghi nhận trạng thái xác thực đủ rõ:

- Máy chủ có yêu cầu chứng chỉ hay không.
- Client có gửi chứng chỉ hay không.
- Chứng chỉ có được xác minh thành công không.
- Danh tính nào được ánh xạ sau xác thực.
- Lý do từ chối: thiếu chứng chỉ, chuỗi không tin cậy, sai mục đích, hết hạn, thu hồi hoặc lỗi bằng chứng khóa.
- Quyết định phân quyền của ứng dụng.
- Phiên được thiết lập mới hay tiếp tục từ phiên trước.

Không ghi khóa riêng, bí mật phiên hoặc toàn bộ dữ liệu nhạy cảm của chứng chỉ vào nhật ký nếu không cần thiết. Nhật ký cần được bảo vệ và chỉ người có thẩm quyền mới được truy cập.

### Ma trận kiểm thử

| Ca kiểm thử | Chế độ bắt buộc | Chế độ tùy chọn |
|---|---|---|
| Client có chứng chỉ hợp lệ | Kết nối được xác thực | Kết nối được xác thực |
| Client không có chứng chỉ | Từ chối | Có thể kết nối với trạng thái chưa xác thực mTLS |
| Chứng chỉ sai CA | Từ chối | Từ chối chứng chỉ |
| Chứng chỉ hết hạn | Từ chối | Từ chối chứng chỉ |
| Chứng chỉ bị thu hồi | Từ chối | Từ chối chứng chỉ |
| Chứng chỉ sai EKU hoặc Key Usage | Từ chối | Từ chối chứng chỉ |
| Không chứng minh được khóa riêng | Từ chối | Từ chối xác thực |
| Chứng chỉ hợp lệ nhưng không có quyền ứng dụng | Từ chối yêu cầu ứng dụng | Từ chối yêu cầu ứng dụng |
| Phiên tiếp tục sau khi thu hồi hoặc khóa tài khoản | Xác minh chính sách phiên và chặn quyền cũ | Xác minh chính sách phiên và chặn quyền cũ |

Ngoài các ca trên, cần kiểm tra các client khác nhau, phiên bản TLS được hỗ trợ, proxy/gateway, cân bằng tải, gia hạn chứng chỉ và hành vi khi dịch vụ trạng thái thu hồi không sẵn sàng.

## 14. Những lỗi thường gặp

- **Cho rằng gửi CertificateRequest là đã bắt buộc client phải có chứng chỉ:** máy chủ vẫn cần quyết định có chấp nhận phản hồi rỗng hay không.
- **Dùng chế độ tùy chọn nhưng không kiểm tra trạng thái xác thực ở ứng dụng:** client không chứng chỉ có thể nhận quyền của client đã xác thực.
- **Coi chứng chỉ không hợp lệ như không có chứng chỉ:** điều này có thể làm client gửi chứng chỉ sai được hạ xuống đường truy cập vô danh.
- **Chỉ kiểm tra chuỗi CA:** bỏ qua EKU, Key Usage, thời hạn, thu hồi và bằng chứng kiểm soát khóa riêng.
- **Dùng chung CA tin cậy quá rộng:** nhiều chủ thể không liên quan có thể được chấp nhận.
- **Không ánh xạ danh tính chứng chỉ:** máy chủ xác thực được khóa nhưng ứng dụng không biết quyền nào thuộc về chủ thể đó.
- **Bật bắt buộc mà chưa cấp chứng chỉ cho client:** gây gián đoạn ngay khi chính sách có hiệu lực.
- **Không tính đến proxy kết thúc TLS:** backend có thể hiểu nhầm trạng thái xác thực hoặc tin header do client giả mạo.
- **Quên phiên tiếp tục:** chứng chỉ bị thu hồi nhưng phiên cũ hoặc token vẫn còn quyền.
- **Không đặt thời hạn cho chế độ tùy chọn:** giai đoạn chuyển tiếp trở thành ngoại lệ vĩnh viễn.

## 15. Bài tập tự kiểm tra

1. Một máy chủ gửi yêu cầu chứng chỉ client nhưng chấp nhận phản hồi không có chứng chỉ. Đây là chế độ nào? Danh tính client có được xác thực bằng mTLS không?
2. Một client gửi chứng chỉ hết hạn tới máy chủ đang chạy chế độ tùy chọn. Vì sao không nên xem trường hợp này giống client không gửi chứng chỉ?
3. Thiết kế ma trận quyền cho một dịch vụ có client mTLS và client không chứng chỉ. Xác định chức năng nào được phép cho từng nhóm và cách ứng dụng nhận biết trạng thái xác thực.
4. Một tổ chức muốn chuyển API từ tùy chọn sang bắt buộc trong ba tháng. Hãy lập các giai đoạn quan sát, cấp phát, thử nghiệm và thực thi.
5. Một proxy kết thúc TLS và xác thực client, sau đó chuyển yêu cầu tới backend. Backend cần tin cậy những gì trước khi sử dụng danh tính client do proxy truyền?
6. Chứng chỉ client bị thu hồi nhưng kết nối đã được tiếp tục từ session ticket cũ. Nêu các biện pháp để tránh quyền cũ tiếp tục tồn tại.
7. Một dịch vụ chỉ cho phép các thiết bị thuộc tổ chức truy cập. Hãy đề xuất lý do chọn mTLS bắt buộc, tập CA tin cậy và quy trình thu hồi khi thiết bị bị mất.

## Kết luận

Chế độ bắt buộc yêu cầu client cung cấp chứng chỉ hợp lệ và chứng minh quyền kiểm soát khóa riêng trước khi kết nối được chấp nhận. Chế độ tùy chọn cho phép client không có chứng chỉ tiếp tục theo chính sách, nhưng kết nối đó không có danh tính mTLS và phải nhận quyền tương ứng. Trong cả hai chế độ, chứng chỉ đã trình nhưng không hợp lệ cần được xử lý như lỗi xác thực, không được âm thầm bỏ qua. Việc chọn chế độ phải gắn với quy trình cấp phát, xác minh, phân quyền, thu hồi và giám sát. Khi chuyển từ tùy chọn sang bắt buộc, cần chuẩn bị client và kiểm tra toàn bộ điểm kết thúc TLS để không tạo ra khoảng trống tin cậy hoặc gián đoạn ngoài dự kiến.
