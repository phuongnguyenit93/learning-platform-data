# Cặp khóa bất đối xứng và mối liên hệ giữa khóa với danh tính

Xác thực bằng chứng chỉ số dựa trên mật mã khóa công khai để chứng minh một khóa công khai thuộc về danh tính được nêu trong chứng chỉ. Nền tảng của cơ chế này là một cặp khóa có quan hệ toán học: khóa riêng được giữ bí mật, còn khóa công khai có thể được phân phối cho người khác. Tuy nhiên, chỉ có cặp khóa vẫn chưa đủ để xác định chủ thể ngoài đời thực hoặc một hệ thống trên mạng. Cần có cơ chế đáng tin cậy liên kết khóa công khai với danh tính, cùng quy trình kiểm tra chứng chỉ và bằng chứng rằng bên đang giao tiếp thực sự kiểm soát khóa riêng tương ứng.

Bài học này trình bày các khái niệm mật mã và bảo mật ở mức tổng quát. Các nguyên tắc áp dụng cho hệ thống, thiết bị, dịch vụ và tổ chức, không phụ thuộc vào một ngôn ngữ lập trình cụ thể.

## 1. Mật mã bất đối xứng và cặp khóa

Mật mã bất đối xứng, còn gọi là mật mã khóa công khai, sử dụng hai khóa có liên hệ toán học nhưng có vai trò khác nhau:

- **Khóa riêng (private key):** phải được bảo vệ và chỉ chủ thể được ủy quyền mới được sử dụng. Khóa này dùng để tạo chữ ký số hoặc tham gia các phép toán mật mã theo thiết kế của thuật toán.
- **Khóa công khai (public key):** có thể được chia sẻ. Bên khác sử dụng khóa này để kiểm tra chữ ký, mã hóa dữ liệu trong những cơ chế hỗ trợ, hoặc tham gia thiết lập khóa phiên tùy thuật toán.

Hai khóa được tạo thành một cặp bằng thuật toán sinh khóa. Khóa công khai được tính từ cùng vật liệu khóa hoặc quan hệ toán học với khóa riêng. Với các thuật toán được thiết kế đúng và tham số đủ mạnh, việc biết khóa công khai không cho phép tính ngược khóa riêng trong giới hạn khả thi về mặt tính toán hiện nay.

Không phải mọi thuật toán bất đối xứng đều dùng cặp khóa theo cùng một cách. Một số thuật toán hỗ trợ chữ ký số; một số hỗ trợ trao đổi hoặc thỏa thuận khóa; một số cơ chế mã hóa khóa công khai có cách sử dụng riêng. Vì vậy, không nên mặc định rằng khóa riêng luôn “giải mã” mọi thứ mà khóa công khai “mã hóa”. Vai trò cụ thể phụ thuộc vào thuật toán và giao thức.

### 1.1. Cặp khóa dùng cho chữ ký số

Trong cơ chế chữ ký số, chủ thể dùng khóa riêng để tạo chữ ký cho một thông điệp hoặc dữ liệu. Người nhận dùng khóa công khai tương ứng để xác minh chữ ký. Nếu phép xác minh thành công, người nhận có bằng chứng mật mã rằng chữ ký được tạo bởi bên kiểm soát khóa riêng tương ứng và dữ liệu được ký không bị thay đổi sau khi ký, theo các giả định của thuật toán.

Quy trình khái quát:

1. Bên gửi chuẩn bị dữ liệu cần ký.
2. Cơ chế chữ ký tính toán thông tin đại diện của dữ liệu và tạo chữ ký bằng khóa riêng.
3. Bên nhận có dữ liệu, chữ ký và khóa công khai tương ứng.
4. Bên nhận chạy phép xác minh chữ ký bằng khóa công khai.
5. Chữ ký hợp lệ cho biết dữ liệu phù hợp với chữ ký được tạo bằng khóa riêng tương ứng.

Chữ ký số không tự chứng minh tên thật của người ký. Nó gắn dữ liệu với một khóa. Muốn diễn giải khóa đó là của một cá nhân, tổ chức hay dịch vụ cụ thể, phải xác minh mối liên hệ giữa khóa công khai và danh tính.

### 1.2. Cặp khóa dùng trong thiết lập khóa và mã hóa

Một số cơ chế khóa công khai giúp các bên thiết lập bí mật chung hoặc bảo vệ một khóa phiên. Trong nhiều giao thức hiện đại, dữ liệu lớn được mã hóa bằng thuật toán khóa đối xứng vì hiệu năng phù hợp hơn; cơ chế bất đối xứng được dùng để xác thực hoặc thiết lập khóa phiên. Khóa phiên sau đó bảo vệ dữ liệu trong phiên liên lạc.

Do đó, cần phân biệt các mục tiêu:

| Mục tiêu | Ý nghĩa |
| --- | --- |
| Bí mật (confidentiality) | Người không được phép không đọc được nội dung dữ liệu. |
| Toàn vẹn (integrity) | Có thể phát hiện dữ liệu bị sửa đổi trái phép. |
| Xác thực (authentication) | Xác minh bên giao tiếp hoặc nguồn gốc dữ liệu theo một cơ chế tin cậy. |
| Chống chối bỏ (non-repudiation) | Cung cấp bằng chứng chữ ký trong một quy trình và bối cảnh pháp lý, vận hành phù hợp; không chỉ dựa vào thuật toán. |

Chữ ký số chủ yếu hỗ trợ xác thực nguồn gốc và toàn vẹn. Mã hóa chủ yếu hỗ trợ bí mật. Một giao thức có thể kết hợp nhiều cơ chế để đạt nhiều mục tiêu cùng lúc.

## 2. Vì sao khóa công khai chưa đủ để xác định danh tính

Giả sử một dịch vụ gửi cho bạn một khóa công khai và tuyên bố rằng khóa đó thuộc về `portal.example.org`. Bạn có thể dùng khóa để kiểm tra chữ ký hoặc thiết lập kênh bảo mật. Nhưng làm sao biết khóa thật sự thuộc về dịch vụ được nêu, thay vì thuộc về kẻ đang giả mạo?

Khóa công khai tự nó không chứa bằng chứng đáng tin cậy về tên chủ thể. Một kẻ tấn công có thể tạo cặp khóa riêng của mình rồi gửi khóa công khai đó kèm tuyên bố về danh tính của một dịch vụ khác. Nếu người nhận tin vào tuyên bố mà không xác minh, kết nối có thể bị chuyển hướng đến kẻ tấn công.

Vì thế, xác thực bằng chứng chỉ cần một liên kết được xác nhận giữa:

- một khóa công khai cụ thể;
- danh tính hoặc tên chủ thể được chứng nhận;
- một tổ chức phát hành có thẩm quyền theo chính sách tin cậy;
- thời hạn và phạm vi sử dụng của chứng chỉ.

Liên kết này được thể hiện bằng chứng chỉ số và chữ ký của bên phát hành. Người xác minh không chỉ đọc khóa công khai; họ còn kiểm tra xem chứng chỉ có được phát hành bởi một chuỗi tin cậy phù hợp và có còn hợp lệ cho mục đích đang thực hiện hay không.

## 3. Chứng chỉ số liên kết khóa với danh tính như thế nào?

Chứng chỉ số là một cấu trúc dữ liệu điện tử được bên phát hành ký số. Trong hạ tầng khóa công khai (Public Key Infrastructure - PKI), chứng chỉ thường theo định dạng X.509 và chứa các thông tin như:

| Thành phần | Vai trò |
| --- | --- |
| Subject | Danh tính hoặc chủ thể được chứng nhận, tùy loại chứng chỉ và chính sách phát hành. |
| Subject Public Key Info | Thuật toán và khóa công khai của chủ thể. |
| Issuer | Tên bên phát hành chứng chỉ. |
| Serial Number | Số định danh chứng chỉ trong phạm vi bên phát hành. |
| Validity | Khoảng thời gian chứng chỉ có hiệu lực theo thời gian bắt đầu và kết thúc. |
| Extensions | Các giới hạn và mục đích sử dụng, chẳng hạn Subject Alternative Name, Key Usage, Extended Key Usage và Basic Constraints. |
| Signature | Chữ ký số của bên phát hành trên phần dữ liệu chứng chỉ cần được bảo vệ. |

Bên phát hành, thường là Certificate Authority (CA), kiểm tra thông tin chủ thể theo quy trình và chính sách của mình trước khi ký chứng chỉ. Chữ ký của CA bảo vệ nội dung chứng chỉ khỏi việc sửa đổi không bị phát hiện và cho phép bên xác minh kiểm tra chứng chỉ được ký bởi khóa của CA tương ứng.

Chứng chỉ thông thường chứa khóa công khai, không chứa khóa riêng. Khóa riêng phải được giữ tại chủ thể hoặc trong thiết bị/dịch vụ bảo vệ khóa. Nếu một chứng chỉ bị công khai, điều đó không có nghĩa khóa riêng cũng bị lộ.

### 3.1. Danh tính trong chứng chỉ có thể là gì?

Danh tính được chứng nhận phụ thuộc vào mục đích sử dụng:

- Với chứng chỉ máy chủ, tên DNS của dịch vụ thường được thể hiện trong Subject Alternative Name (SAN). Bên kết nối kiểm tra tên mình định truy cập có khớp với tên được chứng nhận hay không.
- Với chứng chỉ người dùng, chứng chỉ có thể chứa định danh cá nhân, địa chỉ thư điện tử hoặc mã định danh theo chính sách của tổ chức phát hành.
- Với chứng chỉ thiết bị hoặc dịch vụ nội bộ, định danh có thể là tên thiết bị, mã tài sản, định danh workload hoặc một tên trong miền quản trị riêng.
- Với chứng chỉ tổ chức, thông tin tổ chức được xác minh theo mức độ và quy trình mà CA áp dụng.

Không phải mọi trường trong Subject đều được xác minh với cùng mức độ. Cần hiểu chính sách chứng chỉ và loại xác minh mà CA thực hiện. Một chứng chỉ chứng minh một ràng buộc danh tính theo chính sách đã công bố, không phải một bảo đảm vô điều kiện về mọi thuộc tính của chủ thể.

## 4. Chuỗi tin cậy và vai trò của CA

Một chứng chỉ thường được xác minh thông qua chuỗi chứng chỉ. Chứng chỉ của chủ thể có thể được ký bởi CA trung gian; CA trung gian lại được ký bởi CA cấp cao hơn. Chuỗi thường kết thúc tại một chứng chỉ gốc (root certificate) được bên xác minh cấu hình hoặc tin cậy thông qua một cơ chế quản trị.

Ví dụ về chuỗi:

```text
Chứng chỉ của dịch vụ
        |
        v  được ký bởi
CA trung gian
        |
        v  được ký bởi
CA gốc đáng tin cậy
        |
        v
Kho tin cậy của bên xác minh
```

Chứng chỉ gốc thường là chứng chỉ tự ký. Điều làm nó trở thành điểm tin cậy không chỉ là chữ ký tự ký, mà là việc bên xác minh đã chấp nhận khóa công khai gốc thông qua cấu hình, hệ điều hành, thiết bị, tổ chức hoặc một quy trình phân phối tin cậy.

Khi xác minh một chứng chỉ, hệ thống cần kiểm tra đường dẫn chứng chỉ có thể xây dựng đến một trust anchor phù hợp hay không. Việc kiểm tra thường bao gồm chữ ký trên từng chứng chỉ trong chuỗi, thời hạn hiệu lực, giới hạn CA, mục đích sử dụng, thuật toán và chính sách liên quan. Một chứng chỉ có chữ ký hợp lệ nhưng không nối được tới điểm tin cậy mà bên xác minh chấp nhận thì chưa đủ để xác thực danh tính.

CA là một thành phần trong hệ thống tin cậy, không phải một thực thể mà mọi hệ thống đều mặc nhiên phải tin. Mỗi tổ chức hoặc nền tảng cần quản lý trust store, danh sách CA được chấp nhận và chính sách xác minh phù hợp với rủi ro của mình.

## 5. Chứng minh đang kiểm soát khóa riêng

Ngay cả khi chứng chỉ hợp lệ và liên kết khóa công khai với một danh tính, bên kết nối vẫn cần bằng chứng rằng đối tác đang giao tiếp kiểm soát khóa riêng tương ứng. Nếu chỉ gửi một chứng chỉ công khai, kẻ khác có thể sao chép chứng chỉ đó và tự nhận là chủ thể.

Một cách phổ biến là cơ chế thử thách - đáp ứng (challenge-response):

1. Bên xác minh tạo một giá trị ngẫu nhiên mới (nonce) hoặc dữ liệu thử thách gắn với phiên giao tiếp.
2. Bên được xác thực dùng khóa riêng để ký dữ liệu thử thách theo giao thức.
3. Bên xác minh dùng khóa công khai trong chứng chỉ để kiểm tra chữ ký.
4. Nếu chữ ký hợp lệ và thử thách gắn với đúng phiên hiện tại, bên xác minh có bằng chứng rằng đối tác kiểm soát khóa riêng tại thời điểm xác thực.

Nonce cần đủ ngẫu nhiên, không dễ đoán và không được tái sử dụng theo cách cho phép phát lại. Gắn chữ ký với ngữ cảnh phiên, vai trò và dữ liệu bắt tay giúp tránh việc lấy một chữ ký hợp lệ ở phiên cũ để giả mạo phiên mới.

Bằng chứng kiểm soát khóa riêng không nhất thiết có nghĩa một con người trực tiếp nhập hoặc nhìn thấy khóa. Khóa có thể nằm trong smart card, phần tử bảo mật, thiết bị phần cứng, dịch vụ quản lý khóa hoặc HSM. Điều cần xác minh là hoạt động ký hoặc phép toán tương ứng được thực hiện bởi thành phần có quyền kiểm soát khóa riêng.

## 6. Ví dụ: xác thực danh tính máy chủ

Khi người dùng kết nối đến một dịch vụ web, trình duyệt hoặc ứng dụng cần xác minh rằng đầu bên kia là máy chủ của tên miền dự định truy cập. Ở mức khái quát, quy trình TLS có xác thực máy chủ diễn ra như sau:

1. Máy chủ gửi chứng chỉ của mình và có thể gửi thêm các chứng chỉ CA trung gian cần thiết.
2. Máy khách kiểm tra chữ ký và xây dựng chuỗi đến một CA gốc được tin cậy.
3. Máy khách kiểm tra thời hạn, tên máy chủ trong SAN, mục đích sử dụng, thuật toán và trạng thái thu hồi theo chính sách áp dụng.
4. Trong quá trình bắt tay, máy chủ cung cấp bằng chứng mật mã về việc kiểm soát khóa riêng tương ứng với khóa công khai trong chứng chỉ.
5. Nếu các bước xác minh cần thiết thành công, hai bên hoàn tất thiết lập kênh bảo mật và máy khách có thể tin rằng nó đang giao tiếp với máy chủ phù hợp theo chính sách tin cậy đã cấu hình.

Chứng chỉ hợp lệ của `api.example.org` không tự động xác thực `admin.example.org`. Bên xác minh phải kiểm tra tên đích thực tế khớp với tên được chứng nhận. Tương tự, chứng chỉ máy chủ không tự cấp quyền cho người dùng truy cập API; nó xác thực đầu cuối máy chủ. Việc phân quyền người dùng là một quyết định riêng.

## 7. Xác thực hai chiều bằng chứng chỉ

Trong một số hệ thống, máy chủ cũng yêu cầu máy khách trình chứng chỉ. Cơ chế này thường được gọi là xác thực TLS hai chiều (mutual TLS hoặc mTLS):

- Máy khách xác minh chứng chỉ máy chủ để tránh kết nối nhầm dịch vụ.
- Máy chủ xác minh chứng chỉ máy khách theo CA, định danh và chính sách được phép.
- Máy khách chứng minh kiểm soát khóa riêng tương ứng bằng cơ chế mật mã trong phiên bắt tay.
- Máy chủ ánh xạ danh tính đã xác minh sang tài khoản, thiết bị hoặc workload trong hệ thống của mình.

mTLS hữu ích cho giao tiếp giữa dịch vụ, thiết bị quản lý, API nội bộ hoặc hệ thống cần xác thực ở tầng kết nối. Tuy vậy, chứng chỉ hợp lệ chỉ trả lời câu hỏi danh tính được xác thực là ai theo chính sách. Hệ thống vẫn cần kiểm tra quyền của danh tính đó đối với từng tài nguyên và thao tác.

## 8. Các bước xác minh chứng chỉ cần được xem xét

Không nên kết luận một chứng chỉ hợp lệ chỉ vì chữ ký CA xác minh thành công. Một quy trình xác minh thường cần xem xét các điều kiện sau:

| Kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| Chuỗi tin cậy | Có thể xây dựng chuỗi hợp lệ đến trust anchor được chấp nhận không? |
| Chữ ký | Chữ ký của bên phát hành trên từng chứng chỉ có hợp lệ không? |
| Thời hạn | Thời điểm hiện tại có nằm trong khoảng hiệu lực không? Đồng hồ hệ thống có chính xác không? |
| Danh tính | Tên máy chủ, định danh người dùng hoặc định danh thiết bị có khớp với mục tiêu xác thực không? |
| Key Usage và Extended Key Usage | Chứng chỉ có được phép dùng cho thao tác đang thực hiện không? |
| Basic Constraints và chính sách CA | Chứng chỉ trung gian có quyền phát hành chứng chỉ khác và có tuân thủ giới hạn đường dẫn không? |
| Thu hồi | Chứng chỉ có bị thu hồi hay không, theo cơ chế và chính sách kiểm tra đang áp dụng? |
| Thuật toán và độ mạnh khóa | Thuật toán, kích thước khóa và tham số có còn được chấp nhận không? |

Các cơ chế phổ biến để phân phối thông tin thu hồi gồm Certificate Revocation List (CRL) và Online Certificate Status Protocol (OCSP). Môi trường có thể chọn cách xử lý khi không truy vấn được trạng thái thu hồi, chẳng hạn từ chối kết nối hoặc áp dụng chính sách dự phòng có kiểm soát. Quyết định này cần dựa trên mức độ nhạy cảm của tài nguyên và rủi ro khi chấp nhận chứng chỉ chưa kiểm tra được trạng thái.

Chứng chỉ hết hạn, bị thu hồi, sai tên, sai mục đích hoặc có chuỗi không đáng tin cậy đều có thể khiến xác thực thất bại dù chữ ký trên chứng chỉ vẫn hợp lệ về mặt toán học.

## 9. Bảo vệ khóa riêng và quản lý vòng đời khóa

Khóa riêng là tài sản nhạy cảm nhất trong cơ chế xác thực bằng khóa công khai. Nếu kẻ tấn công lấy được khóa riêng, họ có thể tạo chữ ký giả hoặc mạo danh chủ thể trong phạm vi hệ thống chấp nhận khóa đó, cho đến khi khóa/chứng chỉ bị vô hiệu hóa hoặc các biện pháp khác ngăn chặn.

Các nguyên tắc bảo vệ quan trọng:

- **Giới hạn quyền truy cập:** chỉ người, tiến trình hoặc thiết bị cần thiết mới được phép sử dụng khóa.
- **Lưu trữ an toàn:** dùng kho khóa được bảo vệ, thiết bị phần cứng, smart card hoặc HSM khi mức độ rủi ro yêu cầu; tránh lưu khóa riêng dạng rõ trong nơi lưu trữ không được bảo vệ.
- **Không chia sẻ tùy tiện:** mỗi chủ thể hoặc workload nên có khóa phù hợp với danh tính và phạm vi sử dụng; chia sẻ một khóa riêng giữa nhiều hệ thống làm suy yếu khả năng truy vết và thu hồi.
- **Sao lưu có kiểm soát:** chỉ sao lưu khi cần thiết, bảo vệ bản sao và giới hạn người có quyền khôi phục.
- **Luân chuyển khóa:** tạo khóa mới theo chu kỳ hoặc khi chính sách yêu cầu, cập nhật chứng chỉ và loại bỏ khóa cũ an toàn.
- **Ứng phó sự cố:** nếu nghi ngờ khóa riêng bị lộ, cần ngừng sử dụng, thu hồi chứng chỉ liên quan, phát hành khóa/chứng chỉ mới và đánh giá phạm vi ảnh hưởng.

Thời hạn chứng chỉ ngắn hơn có thể giảm khoảng thời gian một chứng chỉ bị lộ vẫn được chấp nhận, nhưng cũng làm tăng nhu cầu tự động hóa việc cấp mới và phân phối chứng chỉ. Tổ chức cần cân bằng mức rủi ro, khả năng vận hành và năng lực giám sát.

## 10. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| Có khóa công khai là biết danh tính chủ sở hữu. | Khóa công khai chỉ định danh một khóa; chứng chỉ và chuỗi tin cậy liên kết khóa với danh tính theo chính sách. |
| Có chứng chỉ là đã chứng minh đang sở hữu khóa riêng. | Chứng chỉ có thể được sao chép; bên giao tiếp cần chứng minh kiểm soát khóa riêng trong phiên xác thực. |
| Chữ ký CA hợp lệ nghĩa là chứng chỉ luôn được chấp nhận. | Còn phải kiểm tra chuỗi, thời hạn, tên, mục đích, thu hồi và chính sách. |
| Chứng chỉ chứa cả khóa công khai lẫn khóa riêng. | Chứng chỉ thông thường chứa khóa công khai; khóa riêng phải được bảo vệ riêng. |
| Xác thực chứng chỉ đồng nghĩa được phép truy cập. | Xác thực xác định danh tính theo chính sách; phân quyền quyết định danh tính đó được làm gì. |
| Mọi cặp khóa bất đối xứng đều dùng cho cả ký và mã hóa. | Chức năng phụ thuộc thuật toán; cần dùng đúng thuật toán và giao thức cho từng mục tiêu. |

## 11. Tóm tắt quy trình liên kết khóa với danh tính

Có thể ghi nhớ quá trình xác thực bằng chứng chỉ qua bốn lớp:

1. **Sinh khóa:** chủ thể có một cặp khóa phù hợp với thuật toán và mục đích sử dụng.
2. **Chứng nhận:** CA hoặc bên phát hành có thẩm quyền xác minh thông tin theo chính sách, sau đó ký chứng chỉ chứa khóa công khai và danh tính được chứng nhận.
3. **Xác minh danh tính:** bên nhận kiểm tra chứng chỉ, chuỗi tin cậy, tên hoặc định danh, thời hạn, mục đích và trạng thái thu hồi.
4. **Chứng minh kiểm soát khóa:** chủ thể thực hiện phép toán bằng khóa riêng trong phiên xác thực để chứng minh đang kiểm soát khóa tương ứng.

Sau bốn lớp này, hệ thống có cơ sở để gắn phiên giao tiếp với danh tính đã được xác minh theo chính sách tin cậy. Hệ thống vẫn phải thực hiện phân quyền, ghi nhật ký và giám sát phù hợp. Cặp khóa cung cấp nền tảng mật mã; chứng chỉ tạo liên kết với danh tính; quy trình xác minh và quản lý khóa biến liên kết đó thành một cơ chế xác thực có thể vận hành an toàn.
