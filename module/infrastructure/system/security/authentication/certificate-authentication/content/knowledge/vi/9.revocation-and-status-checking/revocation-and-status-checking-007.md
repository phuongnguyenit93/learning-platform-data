# Kiểm tra trạng thái trong mạng cô lập và giới hạn của chứng chỉ ngắn hạn

Khi xác minh chứng chỉ số, bên nhận cần biết chứng chỉ có còn được chấp nhận hay đã bị thu hồi trước ngày hết hạn. Trong mạng cô lập (isolated network), nơi không thể truy cập Internet hoặc dịch vụ trạng thái bên ngoài, việc lấy thông tin thu hồi có thể khó khăn. Một số tổ chức dùng chứng chỉ có thời hạn ngắn để giảm khoảng thời gian chứng chỉ cũ còn hiệu lực. Tuy nhiên, chứng chỉ ngắn hạn không tự động giải quyết mọi vấn đề thu hồi.

Để thiết kế đúng, cần hiểu ba điều: trạng thái chứng chỉ phải đủ mới tại thời điểm xác minh; mạng cô lập vẫn cần một cơ chế phân phối trạng thái đáng tin cậy; và thời hạn ngắn chỉ giới hạn thời gian tồn tại của chứng chỉ, không thay thế hoàn toàn khả năng ứng phó khi khóa riêng hoặc CA bị xâm phạm.

Nội dung này trình bày các nguyên tắc PKI và vận hành bảo mật chung, độc lập với ngôn ngữ lập trình hoặc nền tảng triển khai.

## 1. Vì sao cần kiểm tra trạng thái thu hồi?

Chứng chỉ X.509 có thời hạn `Not Before` và `Not After`. Trong khoảng thời gian đó, chứng chỉ có thể vẫn bị thu hồi vì nhiều lý do, chẳng hạn:

- Khóa riêng tương ứng bị mất, sao chép hoặc nghi ngờ đã bị lộ.
- Chủ thể không còn đủ điều kiện sử dụng chứng chỉ, ví dụ người dùng rời tổ chức hoặc thiết bị bị mất.
- Thông tin nhận diện trong chứng chỉ không còn chính xác.
- Chứng chỉ được cấp sai chính sách hoặc được phát hành do quy trình xác minh bị xâm phạm.
- CA hoặc khóa phát hành có sự cố, cần thu hồi chứng chỉ cấp dưới hoặc thay đổi phạm vi tin cậy.

Vì vậy, kiểm tra chữ ký CA, chuỗi tin cậy và thời hạn chưa đủ để kết luận chứng chỉ vẫn được chấp nhận. Bên xác minh cần áp dụng chính sách trạng thái: kiểm tra CRL, OCSP, nguồn trạng thái nội bộ hoặc cơ chế phù hợp khác.

Thu hồi khác với hết hạn. Hết hạn là kết thúc hiệu lực theo mốc thời gian được ghi trong chứng chỉ. Thu hồi là quyết định ngừng chấp nhận chứng chỉ trước mốc đó. Một chứng chỉ đã bị thu hồi vẫn có thể còn thời hạn nhiều ngày hoặc nhiều tháng, nhưng bên xác minh có chính sách kiểm tra thu hồi phải từ chối nó.

## 2. Các cơ chế kiểm tra trạng thái phổ biến

### Certificate Revocation List (CRL)

CRL là danh sách chứng chỉ đã bị thu hồi do CA hoặc bên phát hành CRL được ủy quyền ký. Một CRL thường xác định tổ chức phát hành, thời điểm phát hành (`thisUpdate`), thời điểm dự kiến phát hành bản tiếp theo (`nextUpdate`) và các mục thu hồi, thường gồm số sê-ri chứng chỉ, ngày thu hồi và lý do nếu có.

Bên xác minh tải hoặc nhận CRL, kiểm tra chữ ký và tính phù hợp của CRL, sau đó đối chiếu cặp tổ chức phát hành và số sê-ri của chứng chỉ cần kiểm tra. Nếu chứng chỉ có trong CRL phù hợp, chứng chỉ đã bị thu hồi. Nếu không có trong CRL, kết quả chỉ có ý nghĩa khi CRL đúng phạm vi, chữ ký hợp lệ và dữ liệu đủ mới theo chính sách.

CRL có thể được phân phối trước và lưu tại chỗ, nên phù hợp với môi trường hạn chế kết nối. Đổi lại, CRL có thể lớn và có độ trễ giữa thời điểm thu hồi, phát hành CRL mới và thời điểm các bên xác minh nhận được CRL đó.

### Online Certificate Status Protocol (OCSP)

OCSP cho phép bên xác minh gửi truy vấn trạng thái cho một chứng chỉ cụ thể tới OCSP responder. Phản hồi thường cho biết `good`, `revoked` hoặc `unknown`, kèm thông tin thời điểm như `thisUpdate` và `nextUpdate` nếu có. Bên xác minh phải kiểm tra chữ ký phản hồi, danh tính và thẩm quyền của responder, phạm vi phản hồi, cũng như độ mới theo chính sách. Trạng thái `good` chỉ là thông tin trạng thái thu hồi; nó không tự chứng minh chứng chỉ đã được phát hành hợp lệ, đúng danh tính, còn hạn hoặc phù hợp mục đích. Các bước xác minh chứng chỉ khác vẫn phải được thực hiện.

OCSP có thể giảm nhu cầu tải một danh sách lớn nếu chỉ cần kiểm tra một số chứng chỉ. Tuy nhiên, OCSP thường cần kết nối tới responder. Trong mạng cô lập, responder phải được triển khai bên trong mạng hoặc phản hồi phải được cung cấp qua một cơ chế chuyển tiếp được kiểm soát. Nếu không thể lấy phản hồi mới, trạng thái không thể được coi là `good` chỉ vì truy vấn thất bại.

### OCSP stapling và phản hồi được phân phối trước

Với OCSP stapling, máy chủ có thể gửi kèm phản hồi OCSP đã được ký trong quá trình thiết lập kết nối. Cách này giúp bên kết nối nhận được thông tin trạng thái mà không phải tự truy vấn responder trong mọi phiên. Phản hồi vẫn phải được xác minh về chữ ký, responder, chứng chỉ liên quan và độ mới.

Trong mạng cô lập, phản hồi OCSP có thể được tạo hoặc lấy từ responder nội bộ rồi phân phối theo quy trình quản lý. Stapling không loại bỏ yêu cầu cập nhật: phản hồi cũ hết hạn hoặc không còn đủ mới vẫn không đáp ứng chính sách.

| Cơ chế | Cách lấy trạng thái | Ưu điểm | Giới hạn chính |
| --- | --- | --- | --- |
| CRL | Tải hoặc nhận danh sách được ký, rồi tra số sê-ri | Có thể phân phối trước và dùng ngoại tuyến trong thời gian cho phép | Kích thước, độ trễ phát hành và độ mới |
| OCSP | Truy vấn responder cho chứng chỉ cụ thể | Phản hồi tập trung vào một chứng chỉ, thường nhỏ | Cần responder khả dụng và kênh truy cập |
| OCSP stapling | Máy chủ gửi phản hồi OCSP kèm kết nối | Giảm truy vấn trực tiếp từ từng bên xác minh | Phụ thuộc việc máy chủ cập nhật phản hồi; vẫn phải kiểm tra freshness |
| Cơ chế nội bộ khác | Phân phối trạng thái đã ký theo chính sách | Có thể thích nghi với mạng bị phân vùng hoặc không kết nối Internet | Cần xác định định dạng, nguồn tin cậy, thời điểm, phạm vi và chống phát lại |

## 3. Những trường thời gian cần kiểm tra

Kiểm tra trạng thái không chỉ là tìm số sê-ri trong danh sách. Bên xác minh cần đánh giá dữ liệu có mới và còn áp dụng tại thời điểm kiểm tra hay không.

- `thisUpdate`: thời điểm thông tin trạng thái được xác định hoặc phát hành.
- `nextUpdate`: thời điểm dự kiến có bản cập nhật tiếp theo, nếu được cung cấp.
- Thời điểm thu hồi: thời điểm chứng chỉ bị thu hồi theo bản ghi.
- Thời gian phản hồi và chính sách cache: xác định dữ liệu được lưu bao lâu trước khi phải lấy bản mới.
- Thời gian hệ thống: đồng hồ của bên phát hành và bên xác minh cần đủ chính xác để đánh giá các mốc thời gian.

Một CRL có chữ ký hợp lệ nhưng đã quá `nextUpdate` có thể không còn đáp ứng yêu cầu freshness. Tương tự, phản hồi OCSP cũ có thể không phản ánh một quyết định thu hồi mới hơn. Bên xác minh không nên coi dữ liệu cũ là trạng thái hiện tại chỉ vì chữ ký mật mã vẫn kiểm tra được.

Chính sách cần quy định khoảng tuổi tối đa của CRL hoặc OCSP response, thời gian cache, cách xử lý khi đồng hồ sai lệch và cách đánh giá dữ liệu khi không có `nextUpdate`. Không nên tự đặt một giá trị chung cho mọi hệ thống; mức freshness phải dựa trên rủi ro và chu kỳ cập nhật thực tế.

## 4. Thách thức khi kiểm tra trạng thái trong mạng cô lập

Mạng cô lập có thể không có đường truy cập trực tiếp tới Internet, CA công cộng hoặc OCSP responder bên ngoài. Tuy vậy, các bên xác minh trong mạng vẫn cần nhận được trạng thái thu hồi đủ mới.

Những thách thức thường gặp gồm:

- **Không truy cập được điểm phân phối công khai:** URL CRL Distribution Point hoặc OCSP trong chứng chỉ có thể trỏ tới địa chỉ không thể truy cập từ mạng cô lập.
- **Độ trễ chuyển dữ liệu:** CRL hoặc phản hồi trạng thái phải được chuyển qua vùng trung gian, phương tiện vật lý hoặc cổng kiểm soát; quá trình này có thể mất thời gian.
- **Mạng bị phân vùng:** các vùng nội bộ có thể không liên lạc thường xuyên với nhau, dẫn đến mỗi vùng đang giữ một phiên bản trạng thái khác nhau.
- **Thiết bị ngoại tuyến:** thiết bị chỉ kết nối theo đợt có thể dùng dữ liệu trạng thái đã cũ khi quay lại mạng.
- **Phụ thuộc vào thời gian:** đồng hồ không chính xác có thể khiến dữ liệu mới bị coi là chưa có hiệu lực hoặc dữ liệu cũ bị coi là vẫn hợp lệ.
- **Thiếu quan sát tập trung:** đội vận hành có thể không biết vùng nào chưa nhận CRL hoặc phản hồi mới nhất.

Mạng cô lập không làm mất nhu cầu thu hồi. Nó làm thay đổi cách phân phối, xác minh và giám sát dữ liệu trạng thái.

## 5. Thiết kế phân phối CRL trong mạng cô lập

CRL thường là lựa chọn thực tế khi cần phân phối trạng thái tới nhiều bên xác minh không thể truy vấn trực tiếp một responder. Một mô hình triển khai có thể gồm:

1. **Phát hành:** CA hoặc CRL issuer được ủy quyền tạo CRL theo lịch và khi có sự kiện cần thiết.
2. **Ký và kiểm tra:** kiểm tra chữ ký CRL, danh tính issuer, phạm vi CRL, `thisUpdate`, `nextUpdate` và các phần mở rộng liên quan.
3. **Đóng gói và chuyển giao:** chuyển CRL qua kênh nội bộ hoặc quy trình truyền dữ liệu được phê duyệt. Nếu phải dùng phương tiện vật lý, cần kiểm soát người bàn giao, nguồn gốc và tính toàn vẹn.
4. **Nhập vào vùng cô lập:** xác minh chữ ký và nguồn trước khi đưa CRL vào kho trạng thái nội bộ. Không chỉ tin tên tệp hoặc thư mục chứa.
5. **Phân phối nội bộ:** cung cấp cùng phiên bản CRL tới các vùng, máy chủ hoặc thiết bị thuộc phạm vi.
6. **Theo dõi:** ghi nhận phiên bản, thời điểm nhận, thời điểm hết freshness và vùng chưa cập nhật.
7. **Thay thế an toàn:** khi CRL mới đến, xác minh rồi cập nhật theo quy trình; ngăn việc vô tình quay lại bản cũ hơn.

### CRL đầy đủ và delta CRL

CRL đầy đủ chứa trạng thái thu hồi của phạm vi được phát hành. Với danh sách lớn, delta CRL có thể chứa các thay đổi kể từ một CRL nền theo quy tắc của chuẩn và chính sách triển khai. Bên xác minh phải có đúng CRL nền và delta tương ứng, xác minh chữ ký, phạm vi, số hiệu và thời điểm trước khi hợp nhất.

Delta CRL có thể giảm dữ liệu phải chuyển qua mạng hạn chế, nhưng làm quy trình quản lý phức tạp hơn. Nếu thiếu CRL nền hoặc delta không phù hợp, bên xác minh không thể giả định danh sách hợp nhất phản ánh đầy đủ trạng thái. Với hệ thống cần tính đơn giản và dễ kiểm toán, CRL đầy đủ theo lịch có thể dễ vận hành hơn dù tốn băng thông.

## 6. Thiết kế OCSP nội bộ hoặc phân phối phản hồi trước

Nếu cần phản hồi theo từng chứng chỉ và độ trễ thấp, tổ chức có thể triển khai OCSP responder trong mạng cô lập. Responder cần được quản lý về tính sẵn sàng, khóa ký phản hồi, chứng chỉ responder, đồng bộ dữ liệu thu hồi và giám sát.

Một mô hình nội bộ có thể hoạt động như sau:

- CA phát hành thông tin thu hồi từ hệ thống quản lý chứng chỉ.
- Dữ liệu trạng thái được đồng bộ tới responder nội bộ qua kênh được kiểm soát.
- Responder trả lời truy vấn cho các bên xác minh trong mạng.
- Bên xác minh kiểm tra chữ ký phản hồi, thẩm quyền responder, serial, thời gian và trạng thái.
- Nếu vùng mạng bị ngắt kết nối với responder, hệ thống áp dụng chính sách đã định cho dữ liệu cache và trạng thái không xác định.

Một lựa chọn khác là tạo trước phản hồi OCSP hoặc dùng stapling tại điểm kết thúc kết nối. Tuy nhiên, việc phân phối trước phải có quy trình làm mới, xác minh chữ ký và loại bỏ phản hồi quá cũ. Không nên lưu phản hồi `good` vô thời hạn trong một vùng cô lập.

Nếu OCSP responder hoặc khóa ký phản hồi bị xâm phạm, thông tin trạng thái có thể bị giả mạo hoặc không đáng tin. Cần bảo vệ khóa responder, giới hạn quyền phát hành phản hồi, giám sát bất thường và có phương án chuyển sang CRL hoặc nguồn trạng thái đã được phê duyệt.

## 7. Xử lý khi không thể lấy được trạng thái mới

Khi bên xác minh không thể truy cập CRL hoặc OCSP, trạng thái của chứng chỉ có thể là **không xác định (unknown)**. Điều này khác với trạng thái `good` và cũng khác với kết quả `revoked`.

Hai chiến lược thường được cân nhắc:

- **Fail closed:** từ chối hoặc tạm ngừng thao tác nhạy cảm nếu không thể xác minh trạng thái đủ mới. Cách này giảm nguy cơ chấp nhận chứng chỉ đã bị thu hồi nhưng có thể làm gián đoạn dịch vụ khi hệ thống phân phối trạng thái gặp sự cố.
- **Fail open hoặc soft-fail:** cho phép tiếp tục trong một số điều kiện khi nguồn trạng thái không khả dụng. Cách này tăng tính sẵn sàng nhưng có thể chấp nhận chứng chỉ đã bị thu hồi trong khoảng thời gian không thể kiểm tra.

Không có lựa chọn mặc định phù hợp cho mọi hệ thống. Chính sách nên phân loại theo mức độ nhạy cảm của thao tác, khả năng thay thế, trạng thái dữ liệu cache, tuổi của CRL/OCSP response và thời gian gián đoạn. Ví dụ, một thao tác quản trị có thể yêu cầu trạng thái mới và fail closed; một quy trình ít nhạy cảm có thể có ngoại lệ giới hạn khi còn CRL được xác minh trong một khoảng tuổi cho phép.

Nếu áp dụng soft-fail, cần có giới hạn thời gian và phạm vi rõ ràng, ghi log, cảnh báo, phê duyệt ngoại lệ và cơ chế chuyển sang fail closed khi vượt ngưỡng. Soft-fail không nên trở thành cách vận hành bình thường chỉ vì mạng cô lập khó cập nhật.

## 8. Chứng chỉ ngắn hạn giúp giảm rủi ro như thế nào?

Chứng chỉ ngắn hạn có thời gian từ `Not Before` đến `Not After` tương đối ngắn so với chu kỳ truyền thống của loại chứng chỉ đó. Nếu khóa riêng bị lộ hoặc danh tính không còn phù hợp, khoảng thời gian chứng chỉ có thể tiếp tục được chấp nhận sẽ bị giới hạn bởi thời điểm hết hạn, ngay cả khi trạng thái thu hồi chưa được phân phối tới mọi bên xác minh.

Ví dụ, một chứng chỉ đầu cuối có thời hạn ngắn được cấp tự động và luân chuyển thường xuyên. Nếu một chứng chỉ bị bỏ quên hoặc việc thu hồi chưa tới được một vùng mạng, chứng chỉ đó cuối cùng cũng hết hạn theo `Not After`. Đây là một cách giảm thời gian phơi nhiễm khi trạng thái thu hồi bị chậm.

Chứng chỉ ngắn hạn có thể giảm:

- Khoảng thời gian chứng chỉ cũ còn được chấp nhận khi trạng thái thu hồi chưa được cập nhật.
- Số ngày một danh tính cũ hoặc quyền truy cập cũ có thể tồn tại nếu quy trình cấp mới phản ánh thay đổi danh tính.
- Sự phụ thuộc vào việc phân phối một bản ghi thu hồi cho mọi bên trong một khoảng thời gian rất ngắn, trong một số mô hình vận hành.

Tuy nhiên, lợi ích chỉ có được nếu hệ thống cấp mới, xác minh và triển khai chứng chỉ hoạt động ổn định. Chứng chỉ ngắn hạn không tự động làm cho khóa riêng an toàn hơn, cũng không bảo đảm chứng chỉ bị xâm phạm bị từ chối ngay lập tức.

## 9. Giới hạn của chứng chỉ ngắn hạn

### Không thay thế thu hồi khẩn cấp

Nếu khóa riêng bị lộ, chứng chỉ có thể tiếp tục được sử dụng cho tới khi hết hạn ở các bên chưa nhận được trạng thái thu hồi. Với một chứng chỉ ngắn hạn, cửa sổ này ngắn hơn, nhưng vẫn có thể quá dài đối với hệ thống có rủi ro cao. Khi cần ngừng chấp nhận ngay, phải có cơ chế thu hồi, chặn danh tính hoặc cập nhật chính sách khẩn cấp.

### Không giải quyết sự cố CA hoặc trust anchor

Nếu CA phát hành hoặc khóa CA bị xâm phạm, chỉ chờ chứng chỉ đầu cuối ngắn hạn hết hạn có thể không đủ. Tổ chức có thể cần thu hồi chứng chỉ CA trung gian, thay khóa CA, thay trust anchor hoặc ngừng chấp nhận cả một phạm vi chứng chỉ. Đây là sự cố ở cấp chuỗi tin cậy, không chỉ ở một chứng chỉ đầu cuối.

### Tăng phụ thuộc vào cấp phát và gia hạn

Thời hạn ngắn làm số lần cấp mới tăng. Nếu mạng cô lập không thể liên lạc với CA nội bộ, hoặc quy trình chuyển dữ liệu cấp phát không đáng tin cậy, chứng chỉ có thể hết hạn trước khi nhận được bản mới. Hệ quả là mất kết nối hoặc không thể thực hiện nghiệp vụ.

### Không tự động phát hiện khóa bị sao chép

Một khóa riêng bị sao chép có thể được dùng với chứng chỉ mới nếu quy trình gia hạn tiếp tục sử dụng cùng khóa hoặc kẻ tấn công có thể tham gia quy trình cấp phát. Muốn loại bỏ rủi ro khóa bị lộ cần thay cặp khóa, xác minh quyền yêu cầu, bảo vệ khóa mới và thu hồi chứng chỉ liên quan.

### Không thay thế kiểm tra danh tính và mục đích

Chứng chỉ ngắn hạn vẫn phải được xác minh chuỗi tin cậy, thời hạn, danh tính, KU/EKU và các chính sách khác. Chứng chỉ hết hạn nhanh nhưng được cấp sai tên hoặc sai mục đích vẫn là chứng chỉ không phù hợp ngay từ đầu.

### Không phù hợp với mọi thiết bị hoặc môi trường

Thiết bị ngoại tuyến lâu ngày, thiết bị có năng lực tính toán hạn chế hoặc hệ thống có quy trình phê duyệt thủ công có thể không đáp ứng chu kỳ cấp mới ngắn. Cần đánh giá thời gian kết nối, độ trễ phân phối, khả năng lưu trữ an toàn và phương án phục hồi.

## 10. Kết hợp trạng thái thu hồi và chứng chỉ ngắn hạn

Hai cơ chế có thể bổ sung cho nhau. Chứng chỉ ngắn hạn giới hạn thời gian tồn tại của chứng chỉ cũ; CRL hoặc OCSP cho phép từ chối sớm trước khi chứng chỉ hết hạn. Một thiết kế có thể:

1. Cấp chứng chỉ đầu cuối với thời hạn phù hợp rủi ro và khả năng vận hành.
2. Tự động hoặc định kỳ cấp mới trước hạn, ưu tiên thay khóa theo chu kỳ hoặc khi có sự cố.
3. Phát hành CRL hoặc cập nhật OCSP khi chứng chỉ cần bị thu hồi sớm.
4. Phân phối trạng thái tới các vùng mạng cô lập qua kênh được kiểm soát.
5. Yêu cầu bên xác minh kiểm tra trạng thái mới theo mức độ nhạy cảm.
6. Theo dõi thời hạn còn lại, tuổi dữ liệu trạng thái, tỷ lệ gia hạn thành công và độ trễ phân phối.
7. Có quy trình khẩn cấp để chặn chứng chỉ hoặc danh tính bị xâm phạm mà không chờ tới hết hạn.

Trong môi trường có thể tự động hóa cấp phát nhưng khó phân phối CRL thường xuyên, chứng chỉ ngắn hạn có thể giảm thời gian phơi nhiễm. Dù vậy, cần đánh giá liệu thời hạn có đủ ngắn so với thời gian phát hiện và xử lý sự cố hay không. Trong mạng cô lập có kênh cập nhật trạng thái đáng tin cậy, CRL nội bộ hoặc OCSP nội bộ vẫn có thể cung cấp khả năng thu hồi sớm.

## 11. Ví dụ thiết kế cho một mạng phân vùng

Giả sử một tổ chức có ba vùng mạng không kết nối trực tiếp với Internet. Mỗi vùng có các dịch vụ nội bộ dùng chứng chỉ máy chủ và chứng chỉ máy khách. CA trung tâm nằm trong vùng quản trị riêng; CRL được phát hành theo lịch và khi có sự cố thu hồi quan trọng.

Một quy trình phù hợp có thể là:

- CA phát hành CRL có chữ ký và gắn `thisUpdate`, `nextUpdate` rõ ràng.
- Bộ phận vận hành xác minh chữ ký, issuer, phạm vi và thời điểm trước khi chuyển CRL vào từng vùng.
- Cổng nhập dữ liệu trong mỗi vùng xác minh nguồn gốc, ngăn nạp lại phiên bản cũ và ghi nhận thời điểm nhận.
- Dịch vụ xác minh trong vùng dùng CRL mới nhất đáp ứng chính sách freshness.
- Bảng giám sát tổng hợp vùng nào đã cập nhật, vùng nào sắp hết freshness và vùng nào không thể xác minh trạng thái.
- Chứng chỉ đầu cuối có thời hạn tương đối ngắn được gia hạn trước hạn qua quy trình cấp phát nội bộ hoặc kênh chuyển giao được kiểm soát.
- Nếu một khóa bị lộ, CA phát hành CRL cập nhật và quy trình ứng phó khẩn cấp phân phối trạng thái tới cả ba vùng; không chờ chứng chỉ tự hết hạn nếu rủi ro yêu cầu chặn ngay.

Nếu một vùng không nhận được CRL mới, trạng thái không được coi là mới chỉ vì vùng đó không có kết nối Internet. Hệ thống áp dụng chính sách đã định: từ chối các thao tác nhạy cảm khi dữ liệu quá cũ, hoặc dùng ngoại lệ soft-fail có thời hạn và cảnh báo cho các thao tác được phép.

## 12. Kiểm thử và giám sát

Các kiểm thử nên bao gồm cả kết quả mật mã và tình huống vận hành:

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| CRL có chữ ký hợp lệ, đúng issuer và còn freshness | Có thể dùng để tra trạng thái trong phạm vi CRL |
| Chứng chỉ có serial trong CRL | Từ chối chứng chỉ theo chính sách thu hồi |
| CRL hết `nextUpdate` hoặc vượt ngưỡng tuổi tối đa | Không coi dữ liệu là trạng thái mới; áp dụng chính sách khi trạng thái không xác định |
| CRL có chữ ký không hợp lệ hoặc sai issuer | Từ chối CRL |
| Delta CRL không có CRL nền phù hợp | Không coi dữ liệu hợp nhất là đầy đủ |
| OCSP trả về `revoked` | Từ chối chứng chỉ |
| OCSP trả về `unknown` | Xử lý theo chính sách trạng thái không xác định; không coi là `good` |
| OCSP response cũ hoặc chữ ký responder không hợp lệ | Từ chối phản hồi trạng thái |
| Không truy cập được responder trong mạng cô lập | Áp dụng fail-closed hoặc soft-fail có giới hạn theo chính sách |
| Thiết bị ngoại tuyến quay lại với CRL cache quá cũ | Yêu cầu cập nhật hoặc áp dụng chính sách cho trạng thái không xác định |
| Chứng chỉ ngắn hạn bị thu hồi trước hạn | Bên xác minh có trạng thái mới phải từ chối trước khi hết hạn |
| Chứng chỉ ngắn hạn hết hạn nhưng chưa bị thu hồi | Từ chối do hết hạn |
| Khóa CA hoặc trust anchor bị xâm phạm | Kiểm thử quy trình xử lý ở cấp CA/chuỗi tin cậy, không chỉ chứng chỉ đầu cuối |
| Đồng hồ hệ thống sai lệch | Phát hiện sai lệch và không đưa ra quyết định dựa trên mốc thời gian sai |

Các chỉ số vận hành nên theo dõi:

- Tuổi CRL hoặc OCSP response mà từng vùng đang sử dụng.
- Thời gian từ khi CA ghi nhận thu hồi đến khi mọi vùng nhận và áp dụng trạng thái mới.
- Tỷ lệ vùng hoặc thiết bị có dữ liệu trạng thái quá hạn.
- Tỷ lệ yêu cầu bị từ chối do `revoked`, `unknown`, dữ liệu quá cũ hoặc không truy cập được nguồn trạng thái.
- Tỷ lệ cấp mới thành công và số chứng chỉ ngắn hạn sắp hết hạn.
- Thời gian từ khi phát hiện khóa bị lộ tới khi chứng chỉ và danh tính bị chặn trên các vùng.
- Số lần soft-fail và thời gian các ngoại lệ còn hiệu lực.

Không chỉ theo dõi việc CRL đã được tải xuống. Cần xác nhận CRL đã được xác minh, được nạp vào đúng vùng và thực sự được bên xác minh sử dụng.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Cho rằng mạng cô lập không cần kiểm tra thu hồi | Chứng chỉ bị xâm phạm có thể tiếp tục được chấp nhận | Phân phối CRL hoặc trạng thái nội bộ theo lịch và khi khẩn cấp |
| Dùng CRL đã quá cũ vì chữ ký vẫn hợp lệ | Bỏ lỡ các lần thu hồi mới | Kiểm tra `thisUpdate`, `nextUpdate` và ngưỡng freshness |
| Coi OCSP `unknown` là `good` | Chấp nhận chứng chỉ khi chưa biết trạng thái | Xử lý `unknown` theo chính sách riêng |
| Soft-fail không giới hạn | Trạng thái không xác định trở thành đường bỏ qua kiểm tra | Đặt phạm vi, thời hạn, cảnh báo và phê duyệt ngoại lệ |
| Cho rằng chứng chỉ ngắn hạn loại bỏ nhu cầu thu hồi | Không thể chặn ngay chứng chỉ hoặc khóa bị lộ | Duy trì quy trình thu hồi và chặn khẩn cấp |
| Gia hạn liên tục bằng cùng khóa đã bị lộ | Kẻ tấn công vẫn có thể dùng khóa | Thay khóa, cấp chứng chỉ mới và thu hồi chứng chỉ cũ |
| Chỉ cập nhật vùng trung tâm | Các vùng cô lập khác vẫn dùng trạng thái cũ | Theo dõi xác nhận cập nhật theo từng vùng |
| Không kiểm tra đồng hồ | Đánh giá sai thời hạn và freshness | Duy trì đồng bộ thời gian và giám sát sai lệch |
| Rút ngắn thời hạn nhưng không tự động hóa cấp mới | Tăng nguy cơ chứng chỉ hết hạn và gián đoạn | Thử nghiệm năng lực cấp phát, phân phối và phục hồi trước khi áp dụng |

## 14. Danh sách kiểm tra khi thiết kế chính sách

- [ ] Đã xác định các vùng mạng, điểm xác minh và nguồn trạng thái mà từng vùng có thể truy cập.
- [ ] Đã chọn CRL, OCSP nội bộ, stapling hoặc cơ chế phân phối trạng thái phù hợp.
- [ ] Đã quy định cách xác minh chữ ký, issuer, phạm vi và thời gian của dữ liệu trạng thái.
- [ ] Đã xác định lịch phát hành, kênh phân phối, ngưỡng freshness và quy trình cập nhật khẩn cấp.
- [ ] Đã có cơ chế ngăn nạp lại dữ liệu cũ và theo dõi phiên bản tại từng vùng.
- [ ] Đã quy định cách xử lý `revoked`, `good`, `unknown` và không thể lấy trạng thái.
- [ ] Đã xác định trường hợp nào fail closed và trường hợp nào có ngoại lệ soft-fail có thời hạn.
- [ ] Đã đánh giá thời hạn chứng chỉ ngắn theo khả năng cấp mới, thiết bị ngoại tuyến và thời gian xử lý sự cố.
- [ ] Đã có quy trình thay khóa khi khóa riêng bị lộ, không chỉ chờ chứng chỉ hết hạn.
- [ ] Đã kiểm thử sự cố CA, trust anchor, responder và kênh phân phối trạng thái.
- [ ] Đã theo dõi độ trễ cập nhật, trạng thái quá hạn và các ngoại lệ trong vận hành.

## Ghi nhớ

- Mạng cô lập vẫn cần kiểm tra trạng thái chứng chỉ; cần phân phối CRL hoặc trạng thái đã xác minh qua kênh nội bộ được kiểm soát.
- Chữ ký CRL hoặc OCSP hợp lệ chưa đủ nếu dữ liệu đã quá cũ hoặc không đúng phạm vi.
- `unknown` và không thể lấy trạng thái không đồng nghĩa với `good`; chính sách phải quy định rõ fail-closed hoặc soft-fail có giới hạn.
- Chứng chỉ ngắn hạn giảm thời gian một chứng chỉ cũ còn hiệu lực nhưng không thay thế thu hồi khẩn cấp hoặc xử lý sự cố CA.
- Chứng chỉ ngắn hạn làm tăng yêu cầu về tự động hóa, giám sát và khả năng gia hạn, đặc biệt với thiết bị ngoại tuyến.
- Kết hợp thời hạn phù hợp, kiểm tra trạng thái mới, thay khóa và quy trình ứng phó giúp giảm rủi ro trong cả mạng kết nối và mạng cô lập.
