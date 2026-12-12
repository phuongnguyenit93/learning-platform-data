# Ứng phó xâm phạm CA và khôi phục tin cậy trên diện rộng

CA (Certificate Authority) là một thành phần gốc của hệ thống tin cậy dựa trên chứng chỉ. Khi khóa ký của CA, hệ thống phát hành hoặc quy trình xác minh yêu cầu bị xâm phạm, các chứng chỉ được phát hành trong phạm vi ảnh hưởng có thể không còn đáng tin cậy. Sự cố có thể lan rộng qua nhiều dịch vụ, thiết bị, tổ chức và chuỗi chứng nhận. Việc khôi phục vì thế cần phối hợp giữa điều tra, cô lập, thu hồi, thay khóa, phân phối trust store mới và xác minh lại các hệ thống phụ thuộc.

Không phải mọi sự cố liên quan tới CA đều đồng nghĩa khóa CA đã bị lộ. Một responder ngừng hoạt động, cơ sở dữ liệu phát hành bị sửa, tài khoản quản trị bị chiếm hoặc khóa ký bị sử dụng trái phép có mức độ và biện pháp xử lý khác nhau. Đội ứng phó cần xác định điều gì đã bị xâm phạm, khoảng thời gian, CA và chứng chỉ nào chịu ảnh hưởng, sau đó chọn phạm vi khôi phục phù hợp.

Bài học này trình bày cách ứng phó và khôi phục ở mức bảo mật hệ thống chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt xâm phạm khóa CA, xâm phạm hệ thống phát hành và sự cố sẵn sàng của dịch vụ trạng thái.
- Xác định phạm vi ảnh hưởng từ CA gốc, CA trung gian, RA và các chứng chỉ đã phát hành.
- Tổ chức cô lập, bảo toàn bằng chứng và ngăn phát hành chứng chỉ trái phép.
- Lựa chọn biện pháp thu hồi hoặc loại bỏ trust anchor phù hợp với loại CA bị xâm phạm.
- Lập kế hoạch thay khóa, xây dựng CA mới và cấp lại chứng chỉ.
- Phân phối trust store và trạng thái thu hồi mới tới các hệ thống phụ thuộc.
- Xử lý cache, OCSP stapling, CRL, phiên tiếp tục và client ngoại tuyến.
- Khôi phục dịch vụ theo giai đoạn, kiểm chứng diện rộng và rút bỏ ngoại lệ tạm thời.

## 1. Vì sao sự cố CA có thể ảnh hưởng trên diện rộng?

Một chứng chỉ được chấp nhận khi bên xác minh xây dựng được đường dẫn tới điểm tin cậy và các kiểm tra liên quan đều đạt. CA ở phía trên có thể phát hành chứng chỉ cho CA cấp dưới; CA cấp dưới lại phát hành chứng chỉ cho người dùng, thiết bị hoặc dịch vụ.

Nếu một CA trung gian bị xâm phạm, chứng chỉ giả có thể được phát hành trong phạm vi tên hoặc mục đích mà CA đó được phép cấp. Nếu CA gốc bị xâm phạm, phạm vi rủi ro có thể bao gồm nhiều CA cấp dưới và nhiều miền danh tính. Nếu hệ thống RA hoặc quy trình cấp phát bị chiếm quyền, kẻ tấn công có thể yêu cầu chứng chỉ hợp lệ về chữ ký nhưng cấp cho sai chủ thể.

~~~text
                    CA GỐC
                       |
          +------------+------------+
          |                         |
      CA trung gian A           CA trung gian B
          |                         |
      Dịch vụ / thiết bị        Người dùng / dịch vụ
          |
     Chứng chỉ leaf

Xâm phạm một CA hoặc quy trình phát hành
          |
          v
Chứng chỉ không được phép có thể được chấp nhận
          |
          v
Nhiều dịch vụ và client phụ thuộc chuỗi tin cậy
          |
          v
Cần cô lập, thay trust và xác minh lại trên diện rộng
~~~

Sự cố có thể lan tới các hệ thống không trực tiếp kết nối với CA. Một thiết bị ngoại tuyến vẫn có thể giữ chứng chỉ cũ và trust store cũ; một dịch vụ có thể giữ OCSP response hoặc CRL trong cache; một phiên TLS đã tiếp tục có thể không thực hiện lại đầy đủ bước xác thực chứng chỉ.

## 2. Phân loại sự cố trước khi chọn biện pháp

Phản ứng đúng phụ thuộc vào thành phần bị ảnh hưởng. Không nên xóa một CA khỏi mọi trust store hoặc thay toàn bộ chứng chỉ ngay khi chỉ có lỗi kết nối của OCSP responder.

| Loại sự cố | Dấu hiệu hoặc phạm vi có thể gặp | Hướng xử lý chính |
|---|---|---|
| Khóa riêng CA bị lộ hoặc bị sử dụng trái phép | Có thể tồn tại chứng chỉ được ký ngoài quy trình | Cô lập khóa và CA, xác định chứng chỉ phát hành trái phép, thu hồi hoặc loại trust |
| Hệ thống CA/RA bị chiếm quyền | Yêu cầu, phê duyệt hoặc dữ liệu chủ thể bị sửa | Dừng hoặc giới hạn phát hành, bảo toàn log, kiểm tra hồ sơ và cấp lại chứng chỉ |
| Tài khoản quản trị CA bị chiếm | Thay đổi cấu hình, profile hoặc quyền phê duyệt bất thường | Vô hiệu hóa tài khoản, xoay thông tin xác thực, rà soát thay đổi và quyền |
| Khóa OCSP responder bị xâm phạm | Phản hồi trạng thái có thể bị giả mạo | Cô lập responder, thay khóa/chứng chỉ responder, xác minh và phát hành lại trạng thái |
| CRL/OCSP không sẵn sàng | Client không lấy được trạng thái mới | Khôi phục dịch vụ trạng thái và áp dụng chính sách fail-closed hoặc dự phòng đã phê duyệt |
| Sai cấu hình trust store hoặc profile | Chứng chỉ ngoài phạm vi được chấp nhận hoặc chứng chỉ hợp lệ bị từ chối | Thu hẹp trust, sửa profile và kiểm thử đường dẫn |
| CA hết hạn hoặc mất khả năng vận hành | Không thể phát hành hoặc gia hạn theo kế hoạch | Lập kế hoạch chuyển CA và cấp lại chứng chỉ trước khi dịch vụ gián đoạn |

### Xâm phạm khóa khác với mất khả năng sẵn sàng

Nếu OCSP responder tạm thời không truy cập được, điều đó không tự chứng minh CA đã bị xâm phạm. Cần phân biệt lỗi mạng, lỗi vận hành, lỗi đồng bộ dữ liệu và bằng chứng giả mạo phản hồi.

Nếu khóa ký CA bị lộ, chỉ khôi phục responder là không đủ. Một bên không đáng tin có thể đã dùng khóa đó để ký chứng chỉ giả. Khi đó cần đánh giá mọi chứng chỉ có thể đã được phát hành trái phép và thay đổi cơ sở tin cậy.

### Xác định mức độ ảnh hưởng

Đánh giá ban đầu cần trả lời:

- CA nào bị ảnh hưởng: root, intermediate, issuing CA hay responder?
- Khóa riêng có bị lộ, sao chép hoặc sử dụng ngoài quy trình không?
- Hệ thống phát hành, RA, tài khoản quản trị hoặc kho khóa có bị chiếm quyền không?
- Thời điểm bắt đầu và kết thúc có thể xác định được không?
- Những profile, namespace, loại chủ thể và mục đích nào nằm trong phạm vi?
- Chứng chỉ nào được phát hành trong khoảng thời gian nghi vấn?
- Những dịch vụ, client, thiết bị và tổ chức nào tin đường dẫn này?
- Có chứng chỉ hoặc khóa bị lộ ở phía leaf ngoài phạm vi CA không?

Nếu chưa thể xác định phạm vi, cần áp dụng biện pháp tạm thời bảo vệ các dịch vụ rủi ro cao trong khi tiếp tục điều tra.

## 3. Kích hoạt ứng phó và bảo toàn bằng chứng

Sự cố CA ảnh hưởng tới cơ sở xác thực của nhiều hệ thống. Cần có một đầu mối điều phối và phân công rõ người chịu trách nhiệm về PKI, vận hành dịch vụ, danh tính, mạng, pháp chế và truyền thông.

### Vai trò cần phối hợp

- **Incident lead:** điều phối mức độ ưu tiên, quyết định phạm vi cô lập và theo dõi tiến độ.
- **PKI/CA owner:** hiểu cấu trúc CA, profile, khóa, quy trình cấp phát và thu hồi.
- **Security operations:** phân tích dấu hiệu xâm nhập, log, endpoint và hoạt động trái phép.
- **Service owners:** xác định dịch vụ phụ thuộc, kiểm tra tác động và xác nhận phục hồi.
- **Identity/device owners:** quản lý chủ thể, thiết bị, khóa và cấp lại chứng chỉ.
- **Communications/legal/compliance:** xử lý thông báo, nghĩa vụ hợp đồng và yêu cầu báo cáo khi áp dụng.

### Bảo toàn bằng chứng

Trước khi thay đổi hệ thống, cần bảo toàn bằng chứng phù hợp mà không trì hoãn biện pháp ngăn chặn khẩn cấp:

- Log yêu cầu cấp chứng chỉ, phê duyệt, phát hành, thu hồi và thay đổi profile.
- Nhật ký truy cập quản trị, xác thực mạnh và thay đổi quyền.
- Log HSM hoặc thiết bị bảo vệ khóa, gồm các thao tác sử dụng khóa.
- Trạng thái cấu hình CA, RA, OCSP responder và CRL distribution.
- Bản sao chứng chỉ đáng ngờ, chuỗi chứng nhận và phản hồi trạng thái liên quan.
- Dữ liệu giám sát mạng và máy chủ trong khoảng thời gian ảnh hưởng.
- Thời điểm, người thực hiện và lý do cho mỗi hành động ứng phó.

Giữ bản sao bằng chứng theo quy trình bảo toàn tính toàn vẹn và quyền truy cập. Không chia sẻ khóa riêng, mật khẩu hoặc dữ liệu nhạy cảm qua kênh không được bảo vệ.

### Dừng phát hành trái phép

Nếu có khả năng quy trình phát hành bị kiểm soát, cần tạm dừng hoặc giới hạn việc cấp chứng chỉ từ CA/profile bị ảnh hưởng. Cô lập tài khoản hoặc hệ thống bị xâm nhập, bảo vệ thiết bị khóa và thu hồi quyền quản trị đáng ngờ.

Nếu khóa CA vẫn cần được sử dụng cho một hoạt động khẩn cấp, việc sử dụng phải được kiểm soát chặt, có phê duyệt độc lập và ghi nhận. Không tiếp tục phát hành bình thường chỉ vì dịch vụ vẫn hoạt động.

## 4. Xác định phạm vi chứng chỉ bị ảnh hưởng

Phạm vi điều tra không nên chỉ dựa trên các chứng chỉ mà đội ứng phó đã nhìn thấy. Cần đối chiếu nhiều nguồn dữ liệu để tìm chứng chỉ đã phát hành, chứng chỉ được sử dụng và chứng chỉ có thể đã bị phát hành ngoài quy trình.

### Nguồn dữ liệu

- Cơ sở dữ liệu phát hành của CA.
- Nhật ký RA và hệ thống phê duyệt yêu cầu.
- Danh mục chứng chỉ của thiết bị, dịch vụ và người dùng.
- Kho chứng chỉ được quản lý và cấu hình triển khai.
- Log xác thực tại proxy, gateway, máy chủ và dịch vụ.
- CRL, OCSP response và lịch sử cập nhật trạng thái.
- Certificate Transparency (CT) đối với các chứng chỉ thuộc phạm vi log công khai.
- Hồ sơ thay đổi, cấp lại và thu hồi trước sự cố.

CT hữu ích cho một số hệ thống web PKI công khai, nhưng không bao phủ mọi PKI nội bộ hoặc mọi loại chứng chỉ. Không được dùng việc không tìm thấy chứng chỉ trong CT để kết luận chứng chỉ nội bộ không tồn tại.

### Phân loại chứng chỉ

Nên lập danh sách theo:

- Issuer và serial number.
- Fingerprint của chứng chỉ.
- Chủ thể hoặc principal được ánh xạ.
- Loại chứng chỉ và profile.
- EKU, Key Usage, SAN và phạm vi tên.
- Thời điểm phát hành, hiệu lực và hết hạn.
- CA trung gian và đường dẫn tới trust anchor.
- Dịch vụ, thiết bị hoặc đối tác đang sử dụng.
- Trạng thái hiện tại và biện pháp cần thực hiện.

### Xác định khoảng thời gian nghi vấn

Nếu có bằng chứng khóa CA bị lộ tại một thời điểm cụ thể, khoảng nghi vấn có thể bắt đầu từ thời điểm sớm nhất khóa có thể đã bị truy cập trái phép. Nếu thời điểm không rõ, không nên tự đặt mốc quá hẹp. Cần xem xét toàn bộ khoảng thời gian kể từ lần xác nhận cuối cùng rằng khóa và quy trình phát hành còn an toàn.

Chứng chỉ phát hành trong khoảng nghi vấn cần được đánh giá theo nguồn yêu cầu, người phê duyệt, profile, danh tính, khóa công khai và dấu vết sử dụng. Một chứng chỉ phát hành hợp lệ trước sự cố vẫn có thể bị ảnh hưởng nếu khóa riêng của chủ thể hoặc thiết bị đã bị lộ riêng.

### Phân biệt chứng chỉ hợp lệ về quy trình và chứng chỉ bị phát hành trái phép

Chứng chỉ có chữ ký CA hợp lệ không nhất thiết được cấp đúng chủ thể. Cần đối chiếu yêu cầu ban đầu, bằng chứng xác minh danh tính, phê duyệt và thông tin trong chứng chỉ. Những chứng chỉ không tìm thấy hồ sơ yêu cầu, có thuộc tính bất thường hoặc được cấp bởi tài khoản đáng ngờ cần được ưu tiên điều tra.

## 5. Cô lập CA và khóa bị xâm phạm

Biện pháp cô lập phải ngăn tiếp tục sử dụng khóa hoặc quy trình bị kiểm soát, đồng thời tránh làm mất bằng chứng hoặc phá hủy dữ liệu cần cho phục hồi.

### Cô lập thành phần

- Ngừng hoặc hạn chế phát hành từ CA bị ảnh hưởng.
- Chặn tài khoản quản trị, tài khoản dịch vụ và quyền truy cập bất thường.
- Cô lập máy chủ CA, RA hoặc hệ thống quản lý nếu có dấu hiệu xâm nhập.
- Bảo vệ HSM, token hoặc thiết bị chứa khóa ký.
- Ngừng các tích hợp tự động có thể tiếp tục gửi yêu cầu cấp chứng chỉ.
- Giới hạn truy cập tới giao diện quản trị và dịch vụ ký.

### Xử lý khóa ký

Nếu khóa CA bị nghi ngờ xâm phạm, không tiếp tục sử dụng nó để ký chứng chỉ mới. Khóa mới cần được tạo trong môi trường được kiểm soát, có quy trình phê duyệt và bảo vệ phù hợp.

Không nên sao chép khóa cũ sang thiết bị khác để tiếp tục vận hành khi chưa xác định được phạm vi xâm phạm. Nếu có bản sao lưu khóa, cần xác minh bản sao có bị ảnh hưởng hoặc bị truy cập trái phép hay không.

### Trường hợp khóa responder bị xâm phạm

Nếu khóa ký phản hồi OCSP bị xâm phạm nhưng khóa CA phát hành chứng chỉ vẫn an toàn, cần cô lập responder, thay khóa/chứng chỉ responder và kiểm tra các phản hồi có thể đã bị giả mạo. Cần xác minh các client có tin responder được ủy quyền theo đúng chuỗi và mục đích OCSP hay không.

Thay khóa responder không tự động xử lý chứng chỉ leaf đã bị phát hành sai. Hai phạm vi cần được điều tra riêng.

## 6. Thu hồi và loại bỏ tin cậy theo loại CA

Thu hồi là một phần của ứng phó, nhưng cơ chế cần dùng phụ thuộc vào vị trí của chứng chỉ trong chuỗi.

### CA trung gian hoặc issuing CA bị xâm phạm

CA cấp trên có thể thu hồi chứng chỉ CA trung gian theo cơ chế trạng thái phù hợp. Bên xác minh cần kiểm tra trạng thái của chứng chỉ CA trung gian trong đường dẫn và bảo đảm không chấp nhận đường dẫn thay thế ngoài ý muốn.

Ngoài việc công bố thu hồi, cần phân phối cấu hình loại bỏ hoặc chặn CA bị ảnh hưởng nếu hệ thống có cơ chế quản lý trust riêng. Một số client hoặc thiết bị có thể giữ intermediate trong cache hoặc có đường dẫn cross-sign khác.

### CA gốc bị xâm phạm

CA gốc thường được cấu hình trực tiếp làm trust anchor. Trong nhiều hệ thống, trust anchor không được xử lý như một chứng chỉ CA thông thường trong quá trình kiểm tra thu hồi. Vì vậy, chỉ phát hành CRL hoặc OCSP response không bảo đảm mọi client sẽ ngừng tin root bị xâm phạm.

Biện pháp cốt lõi thường là loại bỏ trust anchor bị xâm phạm khỏi các kho tin cậy có liên quan và chuyển sang root mới được tạo an toàn. Phải xác định cách phân phối trust store cho từng nhóm thiết bị, dịch vụ và đối tác.

### Chứng chỉ leaf bị phát hành trái phép

Thu hồi các chứng chỉ leaf bị xác định là phát hành trái phép hoặc bị ảnh hưởng theo chính sách. Nếu khóa riêng của chủ thể cũng bị lộ, cần thay khóa chứ không chỉ cấp chứng chỉ mới dùng lại khóa cũ.

### Khi CRL hoặc OCSP không đủ

Không nên dựa duy nhất vào một cơ chế trạng thái nếu client không hỗ trợ hoặc không cập nhật kịp. Có thể cần:

- Danh sách chặn khẩn cấp tại gateway hoặc dịch vụ.
- Cập nhật trust store để loại CA hoặc chứng chỉ bị ảnh hưởng.
- Chính sách từ chối theo issuer, serial hoặc fingerprint trong phạm vi được xác định.
- Thu hồi phiên, ticket hoặc token có thể tiếp tục đại diện cho danh tính bị ảnh hưởng.
- Cập nhật cấu hình trên thiết bị ngoại tuyến khi chúng kết nối trở lại.

Danh sách chặn bổ sung phải có phạm vi, thời hạn và chủ sở hữu rõ ràng. Không nên để ngoại lệ tạm thời tồn tại vô thời hạn.

## 7. Xây dựng CA mới và thay khóa an toàn

Nếu khóa CA bị xâm phạm hoặc độ tin cậy của quy trình phát hành không thể khôi phục, cần xây dựng một trust domain mới. Việc tạo CA mới phải được thực hiện trong môi trường đã được làm sạch và kiểm soát.

### Điều kiện trước khi tạo CA mới

- Xác định hệ thống và tài khoản bị xâm nhập đã được cô lập, khắc phục.
- Xác minh môi trường tạo khóa và thiết bị bảo vệ khóa an toàn.
- Rà soát quyền quản trị, phê duyệt và phân tách nhiệm vụ.
- Xác định namespace, profile, chính sách và mục đích phát hành.
- Lập danh mục dịch vụ, thiết bị, người dùng và đối tác cần chuyển đổi.
- Xác định cơ chế công bố trạng thái thu hồi và điểm phân phối chứng chỉ.
- Chuẩn bị phương án khôi phục nếu phân phối trust store gặp lỗi.

### Tạo root mới

Root mới cần cặp khóa mới, định danh và chính sách được phê duyệt, thời hạn phù hợp và quy trình bảo vệ khóa. Khóa riêng nên được tạo và lưu trong môi trường bảo vệ thích hợp; quyền sử dụng phải được giới hạn và có kiểm soát nhiều bên đối với thao tác nhạy cảm.

Không tái sử dụng khóa riêng của CA cũ bị nghi ngờ xâm phạm. Không tạo root mới từ một hệ thống chưa được xác nhận sạch.

### Tạo CA trung gian và profile

Nếu kiến trúc dùng CA trung gian, cần phát hành chứng chỉ trung gian từ root mới và giới hạn phạm vi bằng Basic Constraints, Key Usage, path length, Name Constraints và profile thích hợp.

Tách profile cho người dùng, thiết bị, dịch vụ và các mục đích khác. Chỉ cấp các thuộc tính mà quy trình RA thực sự xác minh. Quyền phát hành, phê duyệt và vận hành nên được phân tách để giảm rủi ro một tài khoản có thể tự yêu cầu và tự phê duyệt chứng chỉ đặc quyền.

### Kiểm thử CA mới trước khi đưa vào sử dụng

- Kiểm tra chuỗi từ leaf tới root mới.
- Kiểm tra KU, EKU, SAN, policy và constraints.
- Kiểm tra cấp phát, gia hạn, thu hồi và truy vấn trạng thái.
- Kiểm tra khả năng tương thích của client và dịch vụ mục tiêu.
- Kiểm tra phân quyền khi chứng chỉ hợp lệ, sai mục đích hoặc ngoài phạm vi.
- Kiểm tra sao lưu, phục hồi và quy trình sử dụng khóa.
- Kiểm tra log, cảnh báo và phê duyệt.

## 8. Cấp lại chứng chỉ và luân chuyển khóa

Sau khi CA mới sẵn sàng, các chứng chỉ cần được cấp lại theo danh tính và profile đã xác minh. Không nên chỉ sao chép thuộc tính từ chứng chỉ cũ mà không xác nhận chủ thể còn đúng.

### Cấp lại theo mức rủi ro

Ưu tiên theo thứ tự:

1. Dịch vụ xác thực, hạ tầng mạng, quản lý danh tính và hệ thống bảo mật cốt lõi.
2. Dịch vụ công khai hoặc dịch vụ có quyền truy cập dữ liệu nhạy cảm.
3. Thiết bị quản trị, thiết bị đầu cuối và danh tính dịch vụ nội bộ.
4. Người dùng, đối tác và hệ thống ít rủi ro hơn theo mức độ phụ thuộc.

Thứ tự thực tế cần dựa trên phân tích tác động và khả năng chuyển đổi. Không để hệ thống phụ thuộc thiết yếu bị mất khả năng xác thực vì CA cũ đã bị loại trước khi trust mới được phân phối.

### Thay khóa khi cần

Nếu khóa leaf bị lộ hoặc có khả năng bị sao chép, tạo cặp khóa mới trong môi trường phù hợp và cấp chứng chỉ mới. Thu hồi chứng chỉ cũ và xử lý các bản sao khóa, backup hoặc thiết bị liên quan.

Nếu khóa leaf không bị ảnh hưởng nhưng CA phát hành bị xâm phạm, vẫn cần cấp chứng chỉ mới theo CA mới vì chuỗi tin cậy cũ không còn được chấp nhận. Có thể giữ nguyên khóa leaf chỉ khi đánh giá rủi ro xác nhận khóa đó an toàn và chính sách cho phép; đối với danh tính nhạy cảm, luân chuyển khóa thường là lựa chọn thận trọng hơn.

### Giữ ổn định định danh chủ thể

Khi thay CA hoặc khóa, principal của người dùng, thiết bị hoặc dịch vụ có thể vẫn là cùng một chủ thể. Cần giữ mã định danh ổn định theo hồ sơ đã xác minh, đồng thời thay issuer, serial và fingerprint của chứng chỉ. Không dùng serial hoặc fingerprint chứng chỉ làm định danh chủ thể lâu dài.

### Ngừng chứng chỉ cũ

Sau khi chứng chỉ mới hoạt động và client đã chuyển đổi, thu hồi hoặc chặn chứng chỉ cũ theo kế hoạch. Theo dõi các kết nối còn dùng issuer cũ để phát hiện thiết bị chưa cập nhật hoặc dịch vụ bị bỏ sót.

## 9. Phân phối trust store mới trên diện rộng

Khôi phục tin cậy phụ thuộc việc các bên xác minh nhận đúng trust store mới. Một CA mới được tạo nhưng chưa được phân phối tới client không giúp kết nối hoạt động. Ngược lại, nếu root cũ vẫn còn trong trust store, client có thể tiếp tục chấp nhận chứng chỉ thuộc miền đã bị xâm phạm.

### Xác định mọi điểm tiêu thụ trust

Lập danh sách:

- Máy chủ và dịch vụ xác minh client certificate.
- Trình duyệt, máy trạm và thiết bị đầu cuối.
- Proxy, gateway, bộ cân bằng tải và service mesh.
- Công cụ tự động, agent và hệ thống tích hợp.
- Thiết bị mạng, thiết bị IoT và thiết bị quản lý.
- Đối tác, nhà cung cấp và hệ thống liên tổ chức.
- Ứng dụng dùng trust store riêng hoặc bundle CA đóng gói.

Không giả định mọi ứng dụng trên cùng một máy dùng chung một trust store. Cần xác định chính xác nguồn tin cậy của từng nhóm.

### Kênh phân phối

Trust store mới cần được phân phối qua kênh quản trị có xác thực và bảo vệ tính toàn vẹn. Bản cập nhật phải có phiên bản, nguồn phát hành, phạm vi áp dụng và cách kiểm tra sau cài đặt.

Không gửi root mới qua một kênh mà chính CA cũ bị xâm phạm có thể kiểm soát. Cần có cách xác thực độc lập để client xác nhận trust anchor mới thực sự do tổ chức phê duyệt.

### Phân phối theo nhóm

Có thể chia thành:

- Nhóm thử nghiệm do đội PKI và service owner quản lý.
- Nhóm hạ tầng trọng yếu.
- Nhóm thiết bị và người dùng được quản lý tập trung.
- Nhóm dịch vụ đối tác và thiết bị không thường xuyên kết nối.
- Nhóm ngoại tuyến hoặc có quy trình cập nhật đặc biệt.

Mỗi nhóm cần người chịu trách nhiệm, thời hạn hoàn tất và cách xác nhận phiên bản trust store. Không nên tuyên bố khôi phục toàn diện chỉ vì các máy chủ trung tâm đã cập nhật.

## 10. CRL, OCSP, cache và OCSP stapling trong giai đoạn chuyển đổi

CRL và OCSP là hai cơ chế phân phối trạng thái thu hồi. Khi CA hoặc responder bị xâm phạm, các phản hồi cũ có thể vẫn còn trong cache và cần được xử lý theo chính sách.

### CRL

CRL là danh sách chứng chỉ bị thu hồi do CA phát hành và ký. Sau sự cố, cần phát hành CRL cập nhật từ nguồn đã được xác minh, bảo đảm thông tin thu hồi phản ánh đúng chứng chỉ bị ảnh hưởng.

Client có thể cache CRL cho tới thời điểm cập nhật tiếp theo. Nếu CRL mới không được phân phối hoặc client không tải được, thiết bị có thể tiếp tục dùng trạng thái cũ theo hành vi của nó. Cần kiểm tra thời điểm nextUpdate, điểm phân phối và chính sách khi CRL không sẵn sàng.

### OCSP

OCSP responder trả lời trạng thái cho chứng chỉ cụ thể. Nếu khóa responder hoặc dữ liệu trạng thái bị ảnh hưởng, phải xác minh độ tin cậy của phản hồi trước khi tiếp tục dùng.

Khi thay responder hoặc CA, cần cập nhật địa chỉ, chứng chỉ responder được ủy quyền, trust path và cấu hình liên quan. Client phải xác minh chữ ký phản hồi, CertID, trạng thái và thời gian; không coi một phản hồi cũ hoặc không xác minh được là good.

### OCSP stapling

Máy chủ có thể giữ phản hồi OCSP đã ký và gửi kèm trong TLS handshake. Sau sự cố, máy chủ có thể tiếp tục gửi staple cũ cho tới khi bộ đệm được làm mới hoặc hết hạn. Cần:

- Làm mới phản hồi từ responder đã được xác minh.
- Xóa hoặc vô hiệu hóa staple gắn với chứng chỉ/CA bị ảnh hưởng.
- Kiểm tra nextUpdate và các mốc thời gian.
- Xác nhận mọi nút kết thúc TLS đã nhận trạng thái mới.
- Kiểm tra hành vi client khi staple thiếu hoặc không hợp lệ.

### Cache và dữ liệu trạng thái cũ

Cache có thể tồn tại tại client, proxy, gateway, thư viện TLS, responder hoặc thiết bị trung gian. Khi khôi phục, cần lập danh sách nơi cache được sử dụng và xác định cách làm mới hoặc vô hiệu hóa. Không thể giả định một lần cập nhật CRL hoặc OCSP sẽ ngay lập tức thay đổi quyết định của mọi client.

## 11. Xử lý phiên, token và thiết bị ngoại tuyến

Thu hồi chứng chỉ không tự động chấm dứt mọi phiên đã được xác thực trước đó. Một số kết nối có thể tiếp tục qua session resumption, session ticket hoặc token ứng dụng được phát hành sau khi xác thực.

### Phiên TLS tiếp tục

Khi chứng chỉ bị thu hồi hoặc CA bị loại khỏi trust, cần đánh giá:

- Thời hạn session ticket và khả năng tiếp tục phiên.
- Cách xoay hoặc vô hiệu hóa khóa ticket.
- Cơ chế xóa cache phiên tại proxy và dịch vụ.
- Khả năng bắt buộc bắt tay đầy đủ sau thay đổi trust.
- Chính sách từ chối phiên gắn với principal hoặc chứng chỉ bị ảnh hưởng.

Không nên giả định mọi triển khai đều có cơ chế thu hồi session ticket giống nhau. Cần xác minh theo thành phần thực tế và có biện pháp ở tầng ứng dụng nếu cần.

### Token và phiên ứng dụng

Nếu chứng chỉ được dùng để đăng nhập hoặc lấy token, token có thể tiếp tục tồn tại sau khi chứng chỉ bị thu hồi. Cần kiểm tra thời hạn token, cơ chế thu hồi, trạng thái tài khoản và cách vô hiệu hóa phiên. Với thao tác nhạy cảm, có thể cần xác minh lại danh tính hoặc trạng thái trước khi cho phép.

### Thiết bị ngoại tuyến

Thiết bị ngoại tuyến có thể không nhận trust store mới hoặc danh sách thu hồi trong thời gian dài. Cần:

- Xác định thời điểm thiết bị phải kết nối lại để cập nhật.
- Có chính sách hạn chế truy cập cho thiết bị chưa đồng bộ trust.
- Chuẩn bị kênh cập nhật có xác thực cho thiết bị ở xa.
- Xác minh thiết bị sau khi cập nhật trước khi cấp lại quyền.
- Xử lý thiết bị mất, không thể cập nhật hoặc không còn được quản lý.

Không nên cho thiết bị ngoại tuyến tiếp tục tin CA cũ vô thời hạn chỉ vì khó cập nhật.

## 12. Khôi phục theo giai đoạn

Một kế hoạch theo giai đoạn giúp giảm nguy cơ vừa khôi phục vừa mở lại đường tin cậy bị xâm phạm.

### Giai đoạn 1: ngăn sự cố tiếp diễn

- Kích hoạt điều phối sự cố và bảo toàn bằng chứng.
- Dừng phát hành từ CA hoặc profile bị ảnh hưởng.
- Cô lập khóa, tài khoản và hệ thống bị xâm nhập.
- Chặn các chứng chỉ hoặc đường truy cập đã xác định là nguy hiểm.
- Bảo vệ các dịch vụ có rủi ro cao trong thời gian điều tra.

### Giai đoạn 2: xác định phạm vi và thiết kế thay thế

- Lập danh sách CA, chứng chỉ, dịch vụ và client bị ảnh hưởng.
- Xác định root, intermediate, responder hoặc quy trình nào phải thay.
- Tạo trust domain mới nếu cần.
- Thiết kế profile, namespace, quy trình cấp phát và trạng thái thu hồi.
- Lập kế hoạch phân phối trust store và cấp lại chứng chỉ.

### Giai đoạn 3: triển khai trust mới

- Tạo và kiểm thử root/CA mới trong môi trường an toàn.
- Phân phối trust anchor mới qua kênh độc lập và được xác thực.
- Triển khai CA trung gian và cấu hình trạng thái.
- Cấp chứng chỉ mới cho dịch vụ và client theo thứ tự ưu tiên.
- Cấu hình proxy, gateway và backend dùng đúng trust domain.

### Giai đoạn 4: chuyển đổi và loại bỏ trust cũ

- Chuyển từng nhóm client và dịch vụ sang chứng chỉ mới.
- Theo dõi kết nối còn dùng issuer hoặc trust anchor cũ.
- Loại bỏ root bị xâm phạm khỏi trust store theo kế hoạch.
- Thu hồi hoặc chặn chứng chỉ cũ và phiên liên quan.
- Gỡ ngoại lệ, fallback và cấu hình chuyển tiếp tạm thời.

### Giai đoạn 5: xác minh và đóng sự cố

- Kiểm tra chuỗi mới, mục đích, định danh và trạng thái thu hồi.
- Kiểm tra các nhóm client trực tuyến, ngoại tuyến và đối tác.
- Xác nhận không còn đường dẫn tin cậy ngoài dự kiến.
- Rà soát log, cảnh báo và hoạt động cấp chứng chỉ sau phục hồi.
- Tổ chức đánh giá sau sự cố và cập nhật quy trình.

## 13. Kiểm chứng khôi phục trên diện rộng

Khôi phục chỉ được xem là hoàn tất khi các thành phần phụ thuộc đã được kiểm tra, không chỉ khi CA mới phát hành được một chứng chỉ thử nghiệm.

### Ma trận kiểm chứng

| Nhóm kiểm tra | Câu hỏi xác minh | Kết quả mong đợi |
|---|---|---|
| Root mới | Trust store có đúng root mới đã phê duyệt? | Có, chữ ký và nguồn phân phối được xác minh |
| Root cũ | CA bị xâm phạm còn được tin ở đâu? | Đã loại bỏ hoặc bị chặn theo phạm vi |
| Intermediate | Đường dẫn có kết thúc tại CA được phép? | Có, đúng constraints và profile |
| Leaf certificate | Chứng chỉ mới có đúng chủ thể, mục đích và thời hạn? | Có, không dùng khóa bị ảnh hưởng |
| Revocation | CRL/OCSP có trạng thái mới và xác minh được? | Có, không dùng phản hồi cũ không hợp lệ |
| Proxy/gateway | Có tin đúng CA và profile cho client? | Có, header danh tính chỉ đến từ nguồn xác thực |
| Backend | Có chặn đường truy cập bỏ qua proxy? | Có, chỉ nhận kết nối từ proxy được xác thực |
| Session/token | Phiên và token bị ảnh hưởng đã được xử lý? | Có, theo chính sách và thời hạn |
| Client ngoại tuyến | Đã cập nhật trước khi được cấp quyền lại? | Có, hoặc bị giới hạn tới khi đồng bộ |
| Đối tác | Đã nhận trust mới và xác nhận chuyển đổi? | Có, có xác nhận của chủ sở hữu |

### Kiểm thử âm

Ngoài kết nối thành công, cần xác nhận:

- Chứng chỉ từ CA cũ bị xâm phạm bị từ chối.
- Chứng chỉ từ CA ngoài phạm vi không được chấp nhận.
- Chứng chỉ leaf cũ bị thu hồi không thể xác thực.
- Chứng chỉ mới sai EKU, sai SAN hoặc sai profile bị từ chối.
- Đường dẫn cross-sign không được phép không thể tạo trust ngoài ý muốn.
- Client không cập nhật trust store không thể tiếp tục truy cập theo ngoại lệ vô thời hạn.
- Phiên tiếp tục hoặc token cũ không duy trì quyền đã bị thu hồi.

### Xác nhận theo chủ sở hữu dịch vụ

Mỗi service owner cần xác nhận ứng dụng dùng đúng trust store, đúng CA, đúng chứng chỉ và đúng trạng thái thu hồi. Đội PKI không thể tự xác nhận thay mọi ứng dụng nếu không biết các kho riêng hoặc logic xác thực bên trong của chúng.

## 14. Truyền thông và phối hợp với bên phụ thuộc

Sự cố CA có thể ảnh hưởng tới khách hàng, đối tác và nhà cung cấp. Thông báo cần rõ ràng, nhất quán và không tiết lộ chi tiết có thể làm tăng rủi ro.

Thông tin phối hợp nên bao gồm:

- CA, profile hoặc nhóm chứng chỉ bị ảnh hưởng.
- Những hành động cần thực hiện và thời hạn.
- Trust anchor mới và kênh xác minh tính xác thực.
- Cách cấp lại chứng chỉ và thay khóa.
- Cách xử lý thiết bị ngoại tuyến hoặc không còn được hỗ trợ.
- Điểm liên hệ và cách báo cáo lỗi chuyển đổi.
- Tiêu chí xác nhận đã hoàn tất.

Không gửi khóa riêng hoặc mật khẩu trong thông báo. Nếu cần phân phối trust anchor, phải cung cấp cách xác thực độc lập để người nhận biết tệp không bị thay thế.

## 15. Sau sự cố: ngăn tái diễn

Sau khi khôi phục, cần xử lý nguyên nhân gốc và tăng khả năng phát hiện sớm.

### Bảo vệ khóa CA

- Dùng HSM hoặc môi trường bảo vệ khóa phù hợp với mức rủi ro.
- Giới hạn quyền sử dụng khóa và phân tách người yêu cầu, người phê duyệt, người vận hành.
- Yêu cầu phê duyệt nhiều bên cho thao tác quan trọng.
- Kiểm soát bản sao lưu và thử nghiệm phục hồi định kỳ.
- Theo dõi bất thường trong số lượng, loại và thời điểm ký chứng chỉ.
- Có quy trình xoay khóa và thay CA đã được diễn tập.

### Bảo vệ quy trình phát hành

- Xác minh danh tính và quyền yêu cầu theo từng profile.
- Giới hạn thuộc tính được phép đưa vào chứng chỉ.
- Không cho phép người yêu cầu tự cấp vai trò hoặc quyền đặc biệt.
- Ghi log yêu cầu, phê duyệt, phát hành và thu hồi.
- Rà soát tài khoản, API và tích hợp tự động có quyền phát hành.
- Kiểm tra việc cấp chứng chỉ ngoài quy trình hoặc ngoài namespace.

### Kiểm tra sức khỏe PKI

Theo dõi:

- Tuổi và trạng thái của CA, intermediate và chứng chỉ leaf.
- Thời hạn chứng chỉ, tỷ lệ gia hạn và lỗi gia hạn.
- Tính sẵn sàng, độ mới và chữ ký của CRL/OCSP.
- Số lượng chứng chỉ được cấp theo profile và CA.
- Các lần thay đổi trust store và profile.
- Hoạt động quản trị khóa và thiết bị bảo vệ khóa.
- Client còn dùng CA cũ hoặc trust anchor ngoài chính sách.
- Kết nối thất bại do trust path, thu hồi hoặc sai mục đích.

### Diễn tập khôi phục

Tổ chức nên diễn tập các tình huống như khóa intermediate bị lộ, root cần thay thế, responder bị xâm phạm và client ngoại tuyến không cập nhật trust. Diễn tập cần đo thời gian phát hiện, thời gian cô lập, tỷ lệ client chuyển đổi, số dịch vụ còn phụ thuộc CA cũ và khả năng phục hồi từ backup.

## 16. Những lỗi thường gặp

- **Chỉ thu hồi chứng chỉ leaf mà bỏ qua CA bị xâm phạm:** chứng chỉ giả khác vẫn có thể được phát hành và chấp nhận.
- **Chỉ phát hành CRL cho root bị xâm phạm:** nhiều client không xử lý trust anchor như chứng chỉ thông thường; cần loại root khỏi trust store.
- **Tiếp tục dùng khóa CA cũ để ký trong lúc điều tra:** có thể tạo thêm chứng chỉ không đáng tin.
- **Tạo CA mới trên hệ thống chưa được làm sạch:** khóa mới hoặc quy trình mới có thể bị xâm phạm tiếp.
- **Quên chứng chỉ trung gian và cross-sign:** đường dẫn thay thế có thể giữ lại niềm tin ngoài ý muốn.
- **Dùng trust store chung cho mọi mục đích:** CA được tin cho máy chủ Internet có thể bị chấp nhận sai khi xác minh client nội bộ.
- **Chỉ cập nhật máy chủ trung tâm:** trình duyệt, thiết bị, ứng dụng riêng và đối tác có thể vẫn giữ trust cũ.
- **Bỏ qua OCSP stapling và cache:** máy chủ có thể tiếp tục gửi phản hồi trạng thái cũ.
- **Cho rằng thu hồi chứng chỉ chấm dứt mọi phiên:** session ticket và token ứng dụng có thể còn hiệu lực.
- **Không thay khóa leaf đã bị lộ:** cấp chứng chỉ mới dùng khóa cũ không khắc phục việc khóa riêng đã bị sao chép.
- **Không giữ ổn định định danh chủ thể:** thay CA có thể tạo principal trùng hoặc mất liên kết kiểm toán.
- **Giữ ngoại lệ tạm thời vô thời hạn:** thiết bị chưa cập nhật có thể tiếp tục tin CA bị xâm phạm.
- **Đóng sự cố khi chỉ kiểm thử một dịch vụ:** chưa chứng minh toàn bộ hệ thống phụ thuộc đã chuyển đổi.

## 17. Bài tập tự kiểm tra

1. Một CA trung gian có dấu hiệu khóa ký bị sử dụng trái phép, nhưng CA gốc vẫn an toàn. Hãy lập thứ tự cô lập, điều tra, thu hồi intermediate và chuyển chứng chỉ leaf.
2. Một CA gốc bị xâm phạm và được cài trực tiếp trong trust store của nhiều client. Vì sao chỉ phát hành CRL có thể không đủ? Hãy đề xuất kế hoạch thay trust anchor.
3. Một tổ chức không xác định được thời điểm khóa CA bị lộ. Hãy xác định cách chọn khoảng thời gian nghi vấn và nguồn dữ liệu cần đối chiếu.
4. Khóa OCSP responder bị nghi ngờ xâm phạm nhưng khóa CA phát hành vẫn an toàn. Phân biệt các bước thay responder với các bước xử lý chứng chỉ leaf.
5. Một máy chủ vẫn gửi OCSP staple cũ sau khi chứng chỉ đã bị thu hồi. Hãy nêu những cache, nút kết thúc TLS và mốc thời gian cần kiểm tra.
6. Một thiết bị ngoại tuyến chưa nhận trust store mới. Hãy đề xuất chính sách khi thiết bị kết nối trở lại và điều kiện để được cấp quyền.
7. Chứng chỉ client đã bị thu hồi nhưng session ticket và token ứng dụng còn hiệu lực. Hãy lập kế hoạch vô hiệu hóa phiên và quyền liên quan.
8. Thiết kế ma trận kiểm chứng khôi phục cho root mới, intermediate, leaf, CRL/OCSP, proxy, backend, client ngoại tuyến và đối tác.
9. Sau khi chuyển CA, một số dịch vụ vẫn kết nối qua đường dẫn cross-sign cũ. Hãy xác định cách phát hiện và loại bỏ đường dẫn ngoài chính sách.
10. Xây dựng một kế hoạch diễn tập sự cố CA, gồm vai trò, bằng chứng cần thu thập, tiêu chí cô lập, thời hạn chuyển đổi và điều kiện đóng sự cố.

## Kết luận

Ứng phó xâm phạm CA đòi hỏi xác định đúng thành phần bị ảnh hưởng, ngăn tiếp tục sử dụng khóa hoặc quy trình không đáng tin, lập phạm vi chứng chỉ và chuyển toàn bộ hệ thống phụ thuộc sang cơ sở tin cậy đã được xác minh. Với CA trung gian, cần xử lý chứng chỉ CA và các đường dẫn liên quan; với root bị xâm phạm, thường phải loại trust anchor cũ và phân phối root mới thay vì chỉ dựa vào CRL. Khôi phục còn phải bao gồm cấp lại chứng chỉ, thay khóa bị lộ, cập nhật trust store, CRL/OCSP, cache, session và token. Chỉ đóng sự cố khi các nhóm dịch vụ, client, thiết bị và đối tác đã được kiểm chứng, các đường tin cậy cũ đã được loại bỏ theo kế hoạch và quy trình quản trị CA được củng cố.
