# Từ chối chuỗi không tin cậy và xử lý lỗi xác minh an toàn

Xác thực chứng chỉ số không chỉ là kiểm tra xem chữ ký trên một chứng chỉ có đúng hay không. Bên xác thực phải xây dựng và kiểm tra một đường dẫn từ chứng chỉ của chủ thể tới một điểm tin cậy được cấu hình, sau đó áp dụng đầy đủ các ràng buộc về danh tính, thời hạn, mục đích sử dụng, thuật toán và trạng thái thu hồi. Nếu không thể chứng minh đường dẫn đáp ứng chính sách, hệ thống phải từ chối chứng chỉ cho mục đích đang xét.

Một lỗi thường gặp là coi mọi lỗi xác minh như lỗi kết nối tạm thời rồi tự động bỏ qua, chấp nhận chứng chỉ chưa kiểm tra hoặc chuyển sang một điểm tin cậy rộng hơn. Cách xử lý đó có thể biến một cơ chế xác thực thành cơ chế chấp nhận danh tính không được chứng minh. Cần phân biệt rõ chứng chỉ không đáng tin cậy, dữ liệu chứng chỉ không hợp lệ và việc tạm thời không thể hoàn tất một bước kiểm tra.

Bài học thuộc module **SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION**, chương **Xác minh chứng chỉ**. Nội dung trình bày nguyên tắc PKI và xử lý lỗi xác minh ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Giải thích cách xây dựng và xác minh đường dẫn chứng chỉ tới trust anchor.
- Nhận diện các nguyên nhân khiến chuỗi chứng chỉ không được tin cậy.
- Phân biệt lỗi xác minh mật mã, lỗi chính sách và lỗi dịch vụ kiểm tra trạng thái.
- Thiết kế cách từ chối an toàn và thông báo lỗi phù hợp.
- Tránh các cơ chế fallback, downgrade hoặc bỏ qua xác minh làm suy yếu miền tin cậy.
- Xây dựng kiểm thử cho chuỗi sai, CA không được tin cậy, chứng chỉ hết hạn, sai danh tính và lỗi hạ tầng.

## 1. Chuỗi chứng chỉ và miền tin cậy

Chứng chỉ X.509 liên kết khóa công khai với một chủ thể theo chữ ký của tổ chức phát hành. Trong một PKI phân cấp, chứng chỉ đầu cuối thường được ký bởi CA trung gian; CA trung gian lại được ký bởi CA cấp cao hơn. Bên xác thực cần xây dựng một đường dẫn chứng chỉ (certification path) từ chứng chỉ cần kiểm tra tới một trust anchor mà chính sách cục bộ chấp nhận.

Một đường dẫn điển hình:

    Trust anchor được cấu hình
              |
              v
        CA gốc / CA cấp cao
              |
              v
        CA trung gian
              |
              v
        Chứng chỉ chủ thể
              |
              v
        Kiểm tra mục đích và danh tính

Sơ đồ chỉ minh họa cấu trúc phổ biến. Trust anchor là điểm tin cậy được bên xác thực cấu hình hoặc phân phối qua một quy trình quản trị tin cậy. Nó không tự trở nên đáng tin chỉ vì chứng chỉ tự ký hoặc vì một chuỗi chữ ký có thể xác minh về mặt toán học.

Cần phân biệt ba khái niệm:

- **Chứng chỉ:** dữ liệu X.509 chứa danh tính, khóa công khai, thời hạn, extension và chữ ký của issuer.
- **Đường dẫn chứng chỉ:** chuỗi chứng chỉ được nối bằng quan hệ issuer/subject và chữ ký, từ chứng chỉ đầu cuối qua các CA trung gian.
- **Trust anchor:** thông tin tin cậy được cấu hình làm điểm kết thúc của quá trình xác minh đường dẫn. Nó thường là khóa công khai và tên của CA gốc hoặc một thực thể tin cậy được chấp nhận theo chính sách.

Một chữ ký hợp lệ chỉ cho biết dữ liệu được ký bởi khóa riêng tương ứng với khóa công khai dùng để xác minh. Nó không tự chứng minh khóa đó thuộc về một CA được tin cậy. Tương tự, một chứng chỉ có thể còn thời hạn và có chữ ký hợp lệ nhưng vẫn phải bị từ chối vì đường dẫn kết thúc ở CA không được chấp nhận.

## 2. Xây dựng đường dẫn và xác minh đường dẫn

Xây dựng đường dẫn (path building) là quá trình tìm các chứng chỉ issuer phù hợp để tạo thành một chuỗi ứng viên. Xác minh đường dẫn (path validation) là quá trình kiểm tra chuỗi ứng viên đó theo các quy tắc PKI và chính sách áp dụng.

Hai hoạt động có liên quan nhưng không đồng nhất. Việc tìm thấy một chứng chỉ CA có tên phù hợp chưa chứng minh nó là issuer hợp lệ. Bộ xác minh còn phải kiểm tra chữ ký, quyền CA, giới hạn tên, thời hạn, thuật toán và các ràng buộc khác.

Các nguồn chứng chỉ trung gian có thể bao gồm:

- Các chứng chỉ được gửi kèm trong quá trình xác thực.
- Kho chứng chỉ cục bộ được quản trị.
- Kho chứng chỉ được phân phối qua kênh tin cậy.
- Điểm truy cập thông tin CA được chứng chỉ công bố, nếu chính sách cho phép truy xuất.

Không được xem mọi chứng chỉ tìm thấy trên mạng là đáng tin. Chứng chỉ tải được từ một địa chỉ không có nghĩa nó được phép làm trust anchor. Chứng chỉ issuer lấy từ nguồn bên ngoài vẫn phải được kiểm tra theo đúng đường dẫn và chính sách.

Một bộ xác minh có thể tìm thấy nhiều đường dẫn ứng viên. Ví dụ, một CA trung gian có thể được ký chéo bởi hai CA cấp cao khác nhau. Mỗi đường dẫn cần được đánh giá độc lập; chỉ chấp nhận đường dẫn kết thúc ở trust anchor hợp lệ và thỏa các ràng buộc. Không được dừng ở đường dẫn đầu tiên chỉ vì chữ ký có thể xác minh nếu đường dẫn đó chưa được kiểm tra đầy đủ.

## 3. Các điều kiện cần kiểm tra trên đường dẫn

Xác minh đường dẫn phải đánh giá toàn bộ chứng chỉ và mối quan hệ giữa chúng. Các kiểm tra chính gồm:

| Nhóm kiểm tra | Câu hỏi | Ví dụ nguyên nhân từ chối |
|---|---|---|
| Trust anchor | Đường dẫn có kết thúc ở điểm tin cậy được cấu hình không? | CA gốc không nằm trong miền tin cậy |
| Chữ ký | Chữ ký của mỗi chứng chỉ có hợp lệ bằng khóa issuer tương ứng không? | Chữ ký sai hoặc nội dung bị sửa |
| Thời hạn | Các chứng chỉ trong đường dẫn có nằm trong thời hạn hiệu lực không? | Chứng chỉ chưa có hiệu lực hoặc đã hết hạn |
| Quyền CA | Chứng chỉ issuer có được phép đóng vai trò CA không? | Basic Constraints hoặc Key Usage không phù hợp |
| Giới hạn đường dẫn | Đường dẫn có vượt giới hạn CA cấp dưới không? | Vi phạm path length constraint |
| Giới hạn tên | Tên của chứng chỉ cấp dưới có nằm trong phạm vi được phép không? | Vi phạm Name Constraints |
| Danh tính | Danh tính trong chứng chỉ đầu cuối có khớp đối tượng cần xác thực không? | SAN không khớp tên đích |
| Mục đích | Key Usage và EKU có phù hợp mục đích đang yêu cầu không? | Chứng chỉ không được phép dùng cho vai trò đó |
| Extension | Các extension critical có được nhận biết và xử lý đúng không? | Extension critical không được hỗ trợ |
| Thuật toán | Thuật toán và tham số có nằm trong chính sách được chấp nhận không? | Thuật toán yếu hoặc tham số không hợp lệ |
| Thu hồi | Trạng thái chứng chỉ có được chấp nhận không? | CRL hoặc OCSP cho biết revoked |
| Chính sách | Đường dẫn có đáp ứng policy constraints và yêu cầu cục bộ không? | Chính sách chứng chỉ không được chấp nhận |

Không phải mọi ứng dụng đều dùng cùng một profile. Xác thực máy chủ, xác thực máy khách, xác thực thiết bị và xác thực workload có thể áp dụng mục đích, namespace và chính sách khác nhau. Vì vậy, quyết định chấp nhận phải gắn với đúng mục đích xác thực thay vì chỉ trả lời chung chung rằng “chứng chỉ hợp lệ”.

## 4. Những nguyên nhân khiến chuỗi không được tin cậy

### 4.1. Không tìm được đường dẫn tới trust anchor

Bên xác thực có thể nhận chứng chỉ đầu cuối nhưng thiếu chứng chỉ CA trung gian hoặc không có trust anchor phù hợp. Đường dẫn không thể được hoàn tất nên chứng chỉ không thể được chấp nhận theo miền tin cậy hiện tại.

Thiếu chứng chỉ trung gian đôi khi là lỗi cấu hình phân phối. Có thể khắc phục bằng cách bổ sung chứng chỉ issuer từ nguồn được quản trị hoặc được chính sách cho phép. Tuy nhiên, không được tự động thêm CA bất kỳ vào kho tin cậy chỉ để làm cho đường dẫn xác minh thành công.

### 4.2. CA phát hành không được tin cậy

Một CA có thể ký chứng chỉ hợp lệ nhưng không thuộc miền tin cậy mà tổ chức chấp nhận. Ví dụ, chứng chỉ được ký bởi CA thử nghiệm, CA cá nhân hoặc CA của một tổ chức khác không có thỏa thuận tin cậy.

Trong trường hợp này, xác minh chữ ký thành công không đủ. Cần từ chối đường dẫn cho mục đích hiện tại hoặc thực hiện quy trình quản trị để xem xét bổ sung trust anchor. Không được tự động tin CA vì nó có tên quen thuộc, chứng chỉ tự ký hoặc được gửi kèm trong yêu cầu.

### 4.3. Chữ ký không hợp lệ

Chữ ký chứng chỉ có thể không xác minh được vì dữ liệu đã bị sửa, dùng sai khóa issuer, thuật toán hoặc tham số không khớp, hay dữ liệu mã hóa không hợp lệ. Đây là lỗi mật mã hoặc lỗi cấu trúc cần từ chối. Không nên thử khóa khác một cách tùy tiện hoặc bỏ qua bước xác minh chữ ký.

### 4.4. Chứng chỉ hết hạn hoặc chưa có hiệu lực

Thời điểm xác thực phải nằm trong khoảng từ notBefore tới notAfter theo quy tắc áp dụng. Chứng chỉ CA trung gian hết hạn cũng có thể làm đường dẫn thất bại, ngay cả khi chứng chỉ đầu cuối còn hạn.

Sai lệch đồng hồ có thể khiến một chứng chỉ hợp lệ bị đánh giá sai. Hệ thống cần đồng bộ thời gian từ nguồn phù hợp và giám sát độ lệch. Không nên nới lỏng kiểm tra thời hạn một cách tùy tiện để khắc phục lỗi đồng hồ.

### 4.5. Chứng chỉ issuer không có quyền CA

Một chứng chỉ được dùng làm issuer cần thỏa các ràng buộc về Basic Constraints và Key Usage. Nếu chứng chỉ không được phép ký chứng chỉ khác, không thể dùng nó làm CA trung gian hợp lệ chỉ vì chữ ký của nó có thể xác minh.

### 4.6. Vi phạm Name Constraints hoặc path length

CA cấp trên có thể giới hạn các namespace mà CA cấp dưới được phép chứng nhận. Đường dẫn phải bị từ chối nếu chứng chỉ cấp dưới vi phạm giới hạn đó. Tương tự, path length constraint giới hạn số CA cấp dưới trong đường dẫn. Bỏ qua các ràng buộc này có thể mở rộng quyền phát hành vượt phạm vi được ủy quyền.

### 4.7. Extension critical không được hỗ trợ

Nếu chứng chỉ chứa extension critical mà bộ xác minh không nhận biết hoặc không thể thực thi, đường dẫn phải bị từ chối. Việc bỏ qua extension đó có thể làm mất một ràng buộc bảo mật quan trọng.

Extension non-critical không nhận biết có thể được bỏ qua theo quy tắc PKIX và chính sách cục bộ. Tuy nhiên, extension đã biết vẫn phải được áp dụng khi nó liên quan đến mục đích hoặc chính sách xác thực.

### 4.8. Thuật toán không được chấp nhận

Chứng chỉ có thể sử dụng thuật toán, độ dài khóa hoặc tham số không còn đáp ứng chính sách. Việc xác minh toán học thành công không có nghĩa thuật toán được phép dùng. Hệ thống cần áp dụng danh sách thuật toán và profile được phê duyệt cho cả khóa chủ thể lẫn chữ ký của từng issuer.

### 4.9. Chứng chỉ bị thu hồi

Nếu CRL hoặc OCSP cho biết chứng chỉ bị thu hồi, bên xác thực phải xử lý theo chính sách và từ chối khi trạng thái đó không được chấp nhận. Cần kiểm tra chữ ký và thời hạn của thông tin trạng thái, cũng như phạm vi issuer mà thông tin đó áp dụng.

### 4.10. Danh tính hoặc mục đích không phù hợp

Một chuỗi có thể hoàn toàn hợp lệ về mặt PKI nhưng chứng chỉ đầu cuối vẫn không đại diện cho máy chủ, người dùng hoặc dịch vụ mà bên xác thực mong đợi. Ví dụ, tên DNS không khớp SAN, EKU không phù hợp hoặc chứng chỉ thuộc môi trường thử nghiệm trong khi yêu cầu đến từ môi trường sản xuất.

Đây là lỗi xác thực danh tính hoặc chính sách ứng dụng, không nhất thiết là lỗi chữ ký chuỗi. Hệ thống phải từ chối chứng chỉ cho mục đích đang xét.

## 5. Phân biệt lỗi không tin cậy với lỗi hạ tầng

Không phải mọi thất bại đều có cùng nguyên nhân. Phân loại lỗi giúp hệ thống phản ứng đúng mà vẫn giữ nguyên ranh giới bảo mật.

| Loại lỗi | Ví dụ | Hành vi an toàn |
|---|---|---|
| Lỗi cấu trúc | Chứng chỉ sai định dạng, extension không giải mã được | Từ chối chứng chỉ; ghi nhận lỗi phân tích |
| Lỗi mật mã | Chữ ký sai, khóa issuer không khớp | Từ chối; không bỏ qua xác minh |
| Lỗi miền tin cậy | Không có đường dẫn tới trust anchor được chấp nhận | Từ chối theo chính sách hiện tại |
| Lỗi chính sách | EKU, SAN, Name Constraints hoặc thuật toán không phù hợp | Từ chối cho mục đích yêu cầu |
| Lỗi trạng thái | Chứng chỉ bị thu hồi hoặc trạng thái không xác định | Áp dụng chính sách thu hồi; không biến unknown thành good |
| Lỗi hạ tầng tạm thời | Không truy cập được responder hoặc kho issuer | Xử lý theo chính sách dự phòng đã phê duyệt; không giả định chứng chỉ hợp lệ |
| Lỗi cấu hình cục bộ | Trust store thiếu CA được phê duyệt, đồng hồ sai | Sửa cấu hình qua quy trình quản trị; không tự thêm ngoại lệ trong luồng xác thực |

Ví dụ, nếu OCSP responder tạm thời không khả dụng, điều đó không chứng minh chứng chỉ bị thu hồi. Nhưng nó cũng không chứng minh chứng chỉ chưa bị thu hồi. Hệ thống cần áp dụng chính sách đã định cho trạng thái không thể kiểm tra: có thể từ chối, dùng phản hồi cache còn hợp lệ hoặc sử dụng một cơ chế dự phòng được phê duyệt với giới hạn rõ ràng.

Tương tự, nếu thiếu chứng chỉ CA trung gian, việc tải được một chứng chỉ có tên issuer phù hợp chưa đủ để tin nó. Chứng chỉ bổ sung vẫn cần được xác minh trong đường dẫn và không được tự động nâng thành trust anchor.

## 6. Nguyên tắc từ chối an toàn

Từ chối an toàn (fail secure) nghĩa là khi không thể chứng minh một yêu cầu đáp ứng điều kiện xác thực, hệ thống không cấp quyền dựa trên giả định thuận tiện. Nguyên tắc này cần được áp dụng nhất quán qua các lớp xác minh.

Các nguyên tắc cơ bản:

**Mặc định không tin.** Chỉ chấp nhận chứng chỉ khi đường dẫn kết thúc ở trust anchor được cấu hình và mọi điều kiện xác minh đều đạt. Chứng chỉ tự ký hoặc chứng chỉ do bên yêu cầu gửi không tự động tạo ra niềm tin.

**Không bỏ qua lỗi mật mã.** Nếu chữ ký sai, dữ liệu bị sửa hoặc thuật toán không được phép, từ chối. Không có chế độ tiếp tục xác thực bằng cách bỏ qua chữ ký hoặc chấp nhận khóa không khớp.

**Không tự mở rộng trust store.** Không thêm CA mới vào kho tin cậy chỉ vì đường dẫn hiện tại thất bại. Việc thêm trust anchor là thay đổi chính sách tin cậy, cần được quản trị, phê duyệt và phân phối qua kênh đáng tin.

**Không hạ cấp mục đích.** Nếu chứng chỉ không đáp ứng EKU hoặc Key Usage cho vai trò yêu cầu, không thử chuyển sang một vai trò yếu hơn mà bên yêu cầu không được phép sử dụng.

**Không bỏ qua kiểm tra trạng thái một cách âm thầm.** Nếu CRL hoặc OCSP không khả dụng, chỉ dùng phương án dự phòng được xác định trước. Không coi lỗi mạng là trạng thái good.

**Không biến ngoại lệ tạm thời thành ngoại lệ vĩnh viễn.** Mọi ngoại lệ phải có phạm vi, người phê duyệt, thời hạn, lý do và cơ chế tự hết hiệu lực hoặc được rà soát.

**Không cho phép phiên tiếp tục bằng danh tính chưa xác minh.** Nếu xác thực chứng chỉ là điều kiện bắt buộc của giao thức, phiên hoặc yêu cầu phải dừng khi kiểm tra thất bại.

## 7. Xử lý lỗi trạng thái thu hồi và dịch vụ phụ thuộc

Việc kiểm tra thu hồi có thể dùng CRL, OCSP hoặc cơ chế trạng thái khác. Dù dùng cơ chế nào, bên xác thực cần đánh giá tính xác thực, phạm vi và độ mới của thông tin trạng thái.

### Khi CRL không tải được

Nếu CRL chưa từng tải được hoặc bản hiện có đã quá hạn, hệ thống không thể giả định rằng không có chứng chỉ nào bị thu hồi. Cách xử lý cần theo chính sách: từ chối xác thực, dùng bản cache còn trong thời hạn cho phép hoặc chuyển sang một nguồn trạng thái dự phòng đã được phê duyệt.

### Khi OCSP trả về unknown

Trạng thái unknown có nghĩa responder không xác định được trạng thái chứng chỉ theo dữ liệu của nó. Nó không tương đương good. Hệ thống phải áp dụng chính sách cho trạng thái không xác định, chẳng hạn từ chối hoặc chuyển sang nguồn trạng thái đáng tin khác nếu được thiết kế trước.

### Khi phản hồi trạng thái quá cũ

Phản hồi có chữ ký hợp lệ nhưng đã quá thời hạn chấp nhận không còn là bằng chứng trạng thái hiện tại. Cần kiểm tra thisUpdate, nextUpdate và các quy tắc thời gian liên quan. Không được kéo dài thời gian cache chỉ để tránh lỗi kết nối nếu chính sách không cho phép.

### Khi responder không khả dụng

Có thể có cơ chế dự phòng như CRL, phản hồi OCSP cache còn hợp lệ hoặc OCSP stapling. Mỗi cơ chế cần được kiểm tra chữ ký, nguồn, issuer, thời hạn và phạm vi áp dụng. Nếu không có bằng chứng trạng thái đủ tin cậy, hệ thống phải thực hiện hành vi đã được phê duyệt cho trạng thái không xác định.

### Khi trạng thái thu hồi không đồng bộ

Trong hệ thống phân tán, các điểm xác thực có thể nhận bản cập nhật ở thời điểm khác nhau. Cần xác định độ trễ tối đa chấp nhận được, cơ chế phân phối, giám sát và cách xử lý khi một nút chưa cập nhật. Không giả định rằng một CA đã thu hồi thì mọi điểm xác thực lập tức biết điều đó.

## 8. Xử lý lỗi mà không làm lộ thông tin nhạy cảm

Thông báo lỗi cho người dùng hoặc đối tác cần đủ để họ hiểu yêu cầu không được chấp nhận, nhưng không nên tiết lộ chi tiết nội bộ có thể hỗ trợ kẻ tấn công dò cấu hình.

Ví dụ, phản hồi bên ngoài có thể dùng thông điệp chung như “không thể xác thực danh tính” hoặc “chứng chỉ không được chấp nhận”. Nhật ký nội bộ có thể ghi mã lỗi cụ thể như chữ ký không hợp lệ, issuer không được tin cậy, chứng chỉ hết hạn hoặc trạng thái thu hồi không xác định, cùng với ngữ cảnh vận hành cần thiết.

Không ghi vào log:

- Khóa riêng, bí mật xác thực hoặc dữ liệu đủ để tái tạo khóa.
- Toàn bộ dữ liệu nhạy cảm của chứng chỉ nếu không cần thiết.
- Token, thông tin phiên hoặc nội dung giao dịch bí mật.
- Dữ liệu cá nhân vượt quá mục đích kiểm toán.

Thông tin chẩn đoán nội bộ cần được bảo vệ quyền truy cập và có thời hạn lưu giữ. Một thông báo quá chi tiết gửi cho bên không được xác thực có thể tiết lộ CA nội bộ, cấu trúc namespace, vị trí dịch vụ trạng thái hoặc quy tắc tin cậy. Ngược lại, log quá chung chung sẽ khiến đội vận hành không thể điều tra. Cần phân biệt rõ thông tin dành cho người dùng với thông tin dành cho người quản trị.

## 9. Tránh fallback và downgrade không an toàn

Một hệ thống có thể được thiết kế với nhiều trust anchor, nhiều đường dẫn hoặc nhiều phương thức kiểm tra. Điều đó không có nghĩa được phép thử mọi lựa chọn cho tới khi một lựa chọn nào đó chấp nhận chứng chỉ.

Các mẫu xử lý nguy hiểm:

### Tự động tin chứng chỉ tự ký khi CA không được tìm thấy

Chứng chỉ tự ký có thể dùng trong một số môi trường được quản trị, nhưng nó không tự chứng minh danh tính. Nếu hệ thống không tìm được CA, chuyển sang tin chứng chỉ do bên yêu cầu cung cấp sẽ làm mất kiểm soát miền tin cậy.

### Bỏ qua lỗi xác minh khi kết nối lại

Nếu lần xác minh đầu thất bại, việc kết nối lại mà bỏ qua lỗi không sửa được nguyên nhân. Nó chỉ tạo đường vòng cho chứng chỉ không hợp lệ. Retry chỉ phù hợp với lỗi tạm thời và phải giữ nguyên các kiểm tra bảo mật.

### Chuyển sang trust store rộng hơn

Nếu kho tin cậy riêng không tìm được CA, tự động dùng một kho tin cậy rộng hơn có thể làm thay đổi miền tin cậy mà ứng dụng dự kiến. Mọi thay đổi trust store phải được thiết kế và phê duyệt rõ ràng.

### Bỏ qua kiểm tra thu hồi khi responder lỗi

Responder không khả dụng không có nghĩa chứng chỉ good. Chỉ dùng cơ chế dự phòng đã định trước và kiểm tra thời hạn, nguồn và chữ ký của dữ liệu trạng thái.

### Hạ cấp thuật toán hoặc mục đích

Không thử thuật toán yếu hơn, bỏ tham số bắt buộc hoặc chấp nhận EKU không phù hợp để làm xác minh thành công. Chính sách thuật toán và mục đích phải được áp dụng nhất quán.

### Chấp nhận đường dẫn một phần

Một chuỗi có thể có chữ ký hợp lệ giữa các chứng chỉ nhưng chưa kết thúc ở trust anchor. Không được coi chuỗi một phần là đáng tin chỉ vì các liên kết đã tìm thấy đều xác minh được. Nếu chính sách cho phép một điểm kết thúc đặc biệt, điểm đó phải được cấu hình và quản trị như một trust anchor riêng.

## 10. Ví dụ tình huống xử lý

### Tình huống A: chứng chỉ do CA thử nghiệm ký được gửi tới dịch vụ sản xuất

Dịch vụ sản xuất chỉ tin một tập CA đã được phê duyệt. Chứng chỉ đầu cuối có chữ ký hợp lệ nhưng đường dẫn kết thúc ở CA thử nghiệm không nằm trong trust store sản xuất.

Kết quả: từ chối chứng chỉ cho phiên sản xuất. Không thêm CA thử nghiệm tự động. Nếu có nhu cầu hợp lệ, chủ sở hữu phải yêu cầu quy trình quản trị tin cậy xem xét riêng.

### Tình huống B: thiếu CA trung gian

Chứng chỉ đầu cuối được gửi nhưng thiếu chứng chỉ CA trung gian. Bộ xác minh không xây dựng được đường dẫn tới trust anchor.

Kết quả: từ chối vì chưa xây dựng được đường dẫn. Có thể bổ sung chứng chỉ trung gian từ nguồn được quản trị và chạy lại xác minh đầy đủ. Không chấp nhận chứng chỉ đầu cuối chỉ vì chữ ký của một thành phần có thể kiểm tra được.

### Tình huống C: OCSP responder tạm thời không truy cập được

Chứng chỉ có đường dẫn và danh tính hợp lệ, nhưng hệ thống không thể lấy trạng thái thu hồi mới.

Kết quả: áp dụng chính sách trạng thái đã định. Có thể dùng phản hồi cache còn hợp lệ hoặc CRL phù hợp nếu chính sách cho phép; nếu không có bằng chứng đủ mới, từ chối hoặc tạm dừng quyết định. Không ghi nhận trạng thái là good.

### Tình huống D: chữ ký chứng chỉ không hợp lệ

Một byte trong phần dữ liệu được CA ký bị thay đổi hoặc chữ ký không khớp khóa issuer.

Kết quả: từ chối ngay đường dẫn. Không thử chấp nhận bằng cách bỏ qua chữ ký, cũng không tìm một khóa khác chỉ dựa trên tên subject.

### Tình huống E: đường dẫn hợp lệ nhưng tên dịch vụ không khớp

Chứng chỉ được cấp bởi CA tin cậy, còn hạn và chữ ký đúng, nhưng SAN không chứa tên dịch vụ mà bên xác thực cần kết nối.

Kết quả: từ chối xác thực danh tính cho tên đích đó. Không thay thế việc kiểm tra SAN bằng việc tên CA hoặc subject có vẻ quen thuộc.

### Tình huống F: chứng chỉ bị thu hồi nhưng còn trong cache cục bộ

Một điểm xác thực đang dùng bản trạng thái cũ chưa ghi nhận việc thu hồi.

Kết quả: làm mới trạng thái theo chính sách, kiểm tra độ mới và áp dụng quyết định từ chối. Cần điều tra độ trễ phân phối và xác định những điểm xác thực khác có cùng nguy cơ hay không.

## 11. Quy trình xử lý lỗi xác minh

Một quy trình có thể tổ chức theo các bước sau:

    Nhận chứng chỉ và ngữ cảnh xác thực
                  |
                  v
       Phân tích cấu trúc và extension
                  |
                  v
       Xây dựng đường dẫn ứng viên
                  |
                  v
       Xác minh chữ ký từng liên kết
                  |
                  v
       Kiểm tra trust anchor và ràng buộc CA
                  |
                  v
       Kiểm tra thời hạn, thuật toán, mục đích
                  |
                  v
       Kiểm tra danh tính và trạng thái thu hồi
                  |
                  v
       Đánh giá chính sách ứng dụng
                  |
          +-------+-------+
          |               |
       Đạt hết          Có lỗi
          |               |
          v               v
   Chấp nhận theo    Phân loại lỗi
   đúng phạm vi           |
                          v
                 Từ chối hoặc xử lý
                 theo chính sách dự phòng
                          |
                          v
                 Ghi log an toàn và giám sát

Trình tự cụ thể có thể khác theo giao thức và bộ xác minh. Điều quan trọng là mọi điều kiện bắt buộc đều được kiểm tra trước khi quyết định chấp nhận. Một lỗi ở bước bắt buộc không được chuyển thành thành công chỉ vì bước khác đạt.

Khi gặp lỗi, quy trình vận hành nên:

1. Ghi nhận chứng chỉ và ngữ cảnh cần thiết bằng định danh an toàn như issuer, serial number hoặc fingerprint.
2. Phân loại lỗi là cấu trúc, mật mã, trust, danh tính, chính sách, trạng thái thu hồi hay hạ tầng.
3. Quyết định từ chối hoặc áp dụng cơ chế dự phòng đã phê duyệt.
4. Trả thông báo phù hợp với bên gọi, tránh tiết lộ chi tiết nội bộ.
5. Ghi log nội bộ với mã lỗi, thời điểm và điểm xác thực liên quan.
6. Tạo cảnh báo nếu lỗi có dấu hiệu bất thường, lặp lại hoặc ảnh hưởng nhiều dịch vụ.
7. Chỉ thay đổi trust store, chính sách hoặc cấu hình sau quy trình quản trị được phê duyệt.
8. Kiểm tra lại bằng ca kiểm thử sau khi khắc phục và xác minh rằng các kiểm tra bảo mật vẫn được giữ nguyên.

## 12. Kiểm thử từ chối chuỗi không tin cậy

Kiểm thử cần bao gồm cả trường hợp hợp lệ, trường hợp không tin cậy và lỗi hạ tầng. Mục tiêu không chỉ là xác nhận hệ thống từ chối, mà còn bảo đảm hệ thống không vô tình chấp nhận qua một đường fallback.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Chuỗi hợp lệ | Đường dẫn đầy đủ tới trust anchor được cấu hình, mọi ràng buộc hợp lệ | Chấp nhận đúng mục đích |
| CA không được tin cậy | Chuỗi kết thúc ở CA ngoài trust store | Từ chối |
| Chứng chỉ tự ký không được cấu hình | Chứng chỉ tự ký do bên yêu cầu gửi | Từ chối |
| Thiếu CA trung gian | Không có issuer cần thiết và không có nguồn bổ sung được phép | Từ chối vì không xây dựng được đường dẫn |
| Chữ ký sai | Chữ ký không khớp khóa issuer | Từ chối |
| Issuer sai | Chứng chỉ CA có tên gần giống nhưng khóa không xác minh được chữ ký | Từ chối |
| CA không có quyền phát hành | Basic Constraints hoặc Key Usage không phù hợp | Từ chối |
| Vi phạm Name Constraints | Tên trong chứng chỉ cấp dưới nằm ngoài phạm vi cho phép | Từ chối |
| Vượt path length | Đường dẫn có quá nhiều CA cấp dưới | Từ chối |
| Extension critical không hỗ trợ | Chứng chỉ có extension critical lạ | Từ chối |
| Chứng chỉ hết hạn | Thời điểm xác thực ngoài thời hạn | Từ chối |
| Sai tên đích | SAN không khớp danh tính mong đợi | Từ chối |
| EKU không phù hợp | Chứng chỉ không được cấp cho vai trò đang yêu cầu | Từ chối |
| Thuật toán bị cấm | Chữ ký hoặc khóa dùng thuật toán ngoài chính sách | Từ chối |
| Trạng thái revoked | CRL/OCSP hợp lệ cho biết chứng chỉ bị thu hồi | Từ chối |
| OCSP unknown | Responder không xác định được trạng thái | Áp dụng chính sách unknown, không coi là good |
| CRL/OCSP quá cũ | Dữ liệu trạng thái vượt giới hạn thời gian | Không chấp nhận như trạng thái hiện tại |
| Dịch vụ trạng thái mất kết nối | Không truy cập được nguồn trạng thái | Áp dụng chính sách dự phòng, không bỏ qua âm thầm |
| Thay đổi trust store ngoài quy trình | CA mới được thêm bởi thao tác không được phê duyệt | Bị ngăn chặn hoặc phát hiện và cảnh báo |
| Fallback tự ký | Lỗi CA dẫn tới thử chấp nhận chứng chỉ tự ký | Không được chấp nhận |
| Retry bỏ qua lỗi | Lần thử sau bỏ qua một kiểm tra bắt buộc | Kiểm thử phải thất bại; không được có đường chấp nhận |

Ngoài các ca trên, cần kiểm thử tính nhất quán giữa các điểm xác thực. Cùng một chứng chỉ và cùng chính sách phải cho kết quả tương thích trong các thành phần có cùng miền tin cậy. Nếu một nút chấp nhận CA ngoài trust store hoặc dùng cache trạng thái cũ hơn giới hạn, đó là lỗi cấu hình hoặc lỗi đồng bộ cần được xử lý.

## 13. Checklist thiết kế và vận hành

Trước khi đưa cơ chế xác minh vào hoạt động, hãy kiểm tra:

1. Trust anchor được lấy từ nguồn quản trị nào và ai có quyền thay đổi?
2. Đường dẫn có được xây dựng và xác minh đầy đủ hay chỉ kiểm tra chữ ký một chứng chỉ?
3. Các chứng chỉ CA trung gian có được kiểm tra Basic Constraints, Key Usage, path length và Name Constraints không?
4. Danh tính đích có được so khớp đúng với SAN hoặc định danh theo profile không?
5. Key Usage, EKU, extension critical và thuật toán có được áp dụng theo mục đích xác thực không?
6. CRL/OCSP có được xác minh chữ ký, issuer, phạm vi và thời hạn không?
7. Hệ thống xử lý unknown hoặc lỗi dịch vụ trạng thái theo chính sách nào?
8. Có cơ chế fallback nào tự động mở rộng trust store, bỏ qua lỗi hoặc hạ cấp thuật toán không?
9. Thông báo lỗi bên ngoài có tránh tiết lộ chi tiết nội bộ không?
10. Nhật ký nội bộ có đủ thông tin điều tra nhưng không chứa khóa riêng hoặc bí mật không?
11. Các ngoại lệ có người phê duyệt, phạm vi và thời hạn không?
12. Các điểm xác thực phân tán có nhận cùng chính sách và trạng thái tin cậy không?
13. Có kiểm thử chuỗi sai, CA lạ, chứng chỉ tự ký, thiếu issuer, revoked và lỗi hạ tầng không?
14. Có giám sát tỷ lệ lỗi xác minh, lỗi responder, độ trễ CRL và thay đổi trust store không?
15. Quy trình khắc phục có yêu cầu xác minh lại toàn bộ đường dẫn thay vì bỏ qua kiểm tra gây lỗi không?

## Kết luận

Một chuỗi chứng chỉ chỉ được chấp nhận khi đường dẫn được xây dựng tới trust anchor được cấu hình và mọi điều kiện về chữ ký, thời hạn, quyền CA, danh tính, mục đích, thuật toán, extension và trạng thái thu hồi đều đạt. Chữ ký hợp lệ hoặc việc tìm thấy chứng chỉ issuer không tự tạo ra niềm tin.

Xử lý lỗi an toàn đòi hỏi phân biệt lỗi chứng chỉ, lỗi chính sách và lỗi hạ tầng. Khi không thể chứng minh một điều kiện bắt buộc, hệ thống phải từ chối hoặc sử dụng đúng cơ chế dự phòng đã được phê duyệt. Không tự động thêm CA, chấp nhận chứng chỉ tự ký, bỏ qua trạng thái thu hồi hoặc hạ cấp thuật toán để làm cho xác minh thành công. Thông báo bên ngoài cần hạn chế thông tin, còn log nội bộ phải hỗ trợ điều tra mà không làm lộ bí mật. Những nguyên tắc này giữ cho miền tin cậy rõ ràng và giúp các thành phần xác thực đưa ra quyết định nhất quán.
