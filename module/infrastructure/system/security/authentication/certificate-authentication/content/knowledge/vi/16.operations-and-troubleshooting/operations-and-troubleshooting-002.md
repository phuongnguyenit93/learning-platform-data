# Phân phối, cập nhật và chuyển đổi CA gốc có kiểm soát

CA gốc (Root Certificate Authority) đứng ở đỉnh của một hệ thống phân cấp chứng chỉ. Khóa công khai của CA gốc được cấu hình làm điểm tin cậy (trust anchor) trong trust store của thiết bị, ứng dụng hoặc tổ chức. Khi xác minh một chứng chỉ đầu cuối, bên xác minh xây dựng đường dẫn chứng thực qua các CA trung gian tới một trust anchor được chấp nhận.

Vì vậy, phân phối hoặc thay đổi CA gốc là thay đổi trực tiếp nền tảng tin cậy của hệ thống. Cài một root CA không phù hợp có thể khiến chứng chỉ do một chủ thể không mong muốn phát hành được chấp nhận. Xóa một root CA đang được sử dụng có thể làm gián đoạn đăng nhập, kết nối dịch vụ, ký mã hoặc các giao dịch phụ thuộc vào chuỗi chứng chỉ đó. Chuyển đổi cần có kế hoạch, xác minh độc lập, triển khai theo giai đoạn và theo dõi tác động.

Bài học trình bày cách quản lý trust anchor, phân phối và cập nhật CA gốc, chuyển đổi từ root cũ sang root mới, xử lý sự cố và ứng cứu khi khóa gốc bị lộ. Nội dung thuộc phạm vi PKI và bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. CA gốc và trust anchor là gì?

CA gốc là CA ở đỉnh của một phân cấp chứng thực. CA này thường ký chứng chỉ cho một hoặc nhiều CA trung gian. Các CA trung gian tiếp tục phát hành chứng chỉ cho máy chủ, người dùng, thiết bị hoặc workload.

Trust anchor là điểm mà bên xác minh được cấu hình để bắt đầu tin cậy khi xử lý đường dẫn chứng thực. Trong PKI dựa trên X.509, trust anchor thường được biểu diễn bằng chứng chỉ CA gốc tự ký, nhưng về mặt xử lý đường dẫn, trust anchor là thông tin tin cậy được cấu hình ngoài đường dẫn chứng chỉ đang xác minh.

Một chứng chỉ tự ký không tự trở thành đáng tin chỉ vì chữ ký của chính nó hợp lệ. Chữ ký tự ký có thể chứng minh cấu trúc và tính nhất quán của chứng chỉ, nhưng không chứng minh ai đã tạo ra khóa đó hoặc tổ chức có chủ đích tin cậy CA ấy. Niềm tin phải đến từ quy trình phân phối và phê duyệt có thẩm quyền.

~~~text
                 Trust Store
                     |
                Trust Anchor
                  Root CA
                     |
              ký chứng chỉ CA
                     |
               Intermediate CA
                     |
              ký chứng chỉ đầu cuối
                     |
          Server / User / Device Cert
~~~

Trong một tổ chức, trust anchor có thể nằm trong trust store hệ điều hành, trình duyệt, thiết bị mạng, ứng dụng, thiết bị nhúng hoặc một kho tin cậy riêng của dịch vụ. Các kho này có thể khác nhau về phạm vi, chính sách và thời điểm cập nhật. Vì vậy, thêm root vào một kho không có nghĩa mọi thành phần trong môi trường đều đã tin root đó.

## 2. Phân biệt CA gốc, chứng chỉ gốc và khóa gốc

Ba khái niệm có liên quan nhưng không đồng nhất:

| Khái niệm | Nội dung | Điều cần quản lý |
|---|---|---|
| Root CA | Tổ chức hoặc chức năng CA ở đỉnh phân cấp | Quy trình vận hành, nhân sự, chính sách và kiểm soát |
| Root certificate | Chứng chỉ X.509 chứa khóa công khai và thông tin CA | Subject, SPKI, thời hạn, extension và chữ ký |
| Root private key | Khóa riêng dùng để ký chứng chỉ CA cấp dưới hoặc thực hiện tác vụ CA | Bảo vệ vật lý, quyền sử dụng, sao lưu và nghi thức ký |

Một root CA có thể phát hành chứng chỉ gốc mới chứa cùng khóa công khai nhưng thời hạn hoặc thuật toán chữ ký khác. Ngược lại, một lần rollover khóa thực sự tạo cặp khóa mới, nên SPKI và fingerprint khóa thay đổi.

Khi trao đổi thông tin với đội vận hành, cần nói rõ đang cập nhật chứng chỉ gốc, thay khóa gốc, thay chính sách tin cậy hay chuyển sang một CA gốc khác. Các thay đổi này có tác động và kế hoạch khác nhau.

## 3. Trust store và phạm vi tin cậy

Trust store là nơi lưu các điểm tin cậy và chính sách liên quan. Một môi trường có thể có nhiều trust store độc lập:

- Kho tin cậy do hệ điều hành hoặc thiết bị quản lý.
- Kho riêng của trình duyệt hoặc ứng dụng.
- Kho CA của một dịch vụ hoặc tổ chức.
- Trust store trong thiết bị mạng, gateway hoặc thiết bị chuyên dụng.
- Kho tin cậy được đóng gói trong firmware hoặc image hệ thống.
- Danh sách root CA do một nền tảng quản lý tập trung phân phối.

Một root CA có thể được tin cho một mục đích nhưng không được tin cho mục đích khác. Ví dụ, chính sách có thể cho phép root phục vụ xác thực máy chủ nội bộ nhưng không cho phép nó phát hành chứng chỉ ký mã hoặc xác thực người dùng.

Cần xác định:
- Root được cài ở đâu và quản lý bởi ai?
- Phạm vi tin cậy là toàn hệ thống hay chỉ một ứng dụng?
- Root được phép xác thực loại chủ thể và mục đích nào?
- Có ràng buộc tên miền, chính sách chứng chỉ hoặc mục đích sử dụng không?
- Ai có quyền thêm, xóa hoặc thay đổi trust anchor?
- Làm thế nào để biết mọi bản sao trust store đã được cập nhật?

Không nên coi trust store là một thư mục chứng chỉ đơn giản. Việc cài root có thể đi kèm trust flags, policy OID, giới hạn tên, mục đích sử dụng và metadata riêng của nền tảng.

## 4. Vì sao phân phối CA gốc là thao tác nhạy cảm?

Khi một root CA được thêm vào trust store, các chứng chỉ phù hợp với chính sách và đường dẫn tới root đó có thể được chấp nhận. Nếu root được kiểm soát bởi đối tượng không đáng tin, đối tượng đó có thể phát hành chứng chỉ giả mạo danh tính trong phạm vi mà các bên xác minh cho phép.

Rủi ro gồm:
- Cài nhầm root CA hoặc cài root từ nguồn không xác thực.
- Kẻ tấn công thay chứng chỉ trong quá trình tải xuống.
- Một người có quyền quản trị cài root trái phép.
- Root được cài với phạm vi rộng hơn nhu cầu.
- Trust store của một số máy không được cập nhật hoặc không được thu hồi root cũ.
- Bản cập nhật bị rollback về trạng thái chứa root đã bị loại bỏ.
- Root thử nghiệm hoặc root cá nhân bị đưa vào môi trường sản xuất.
- Root CA bị xâm phạm nhưng vẫn được tin ở một số thiết bị ngoại tuyến.

Vì thế, phân phối root CA cần được xem như thay đổi chính sách bảo mật. Quy trình phải có người phê duyệt, bằng chứng xác minh, kiểm soát tính toàn vẹn, danh sách đối tượng nhận và khả năng kiểm toán.

## 5. Xác minh root CA trước khi phân phối

Trước khi cài root, phải xác minh rằng chứng chỉ đúng là chứng chỉ do tổ chức dự định tin cậy. Không nên dựa vào tên Subject hoặc tên tệp vì chúng có thể bị sao chép.

Các thông tin nên đối chiếu:

- Subject và Issuer.
- Serial number.
- Subject Public Key Info (SPKI).
- Subject Key Identifier nếu có.
- Fingerprint của toàn bộ chứng chỉ.
- Fingerprint của khóa công khai nếu quy trình sử dụng giá trị đó.
- Basic Constraints, đặc biệt CA phải được đánh dấu phù hợp.
- Key Usage, bao gồm quyền keyCertSign theo profile áp dụng.
- Thuật toán, tham số và kích thước khóa.
- Thời hạn và chính sách chứng chỉ.
- Trust purpose hoặc policy được tổ chức phê duyệt.

Fingerprint phải được tính bằng thuật toán được nêu rõ, chẳng hạn SHA-256. Cần phân biệt fingerprint của toàn bộ chứng chỉ với fingerprint của SPKI: hai giá trị nhận diện hai đối tượng khác nhau. Nếu chứng chỉ được cấp lại với cùng khóa nhưng nội dung hoặc thời hạn thay đổi, fingerprint chứng chỉ có thể đổi trong khi fingerprint SPKI vẫn giữ nguyên.

### Xác minh qua kênh độc lập

Nếu tải chứng chỉ từ một máy chủ, hãy so sánh fingerprint với giá trị được công bố qua một kênh độc lập có thẩm quyền, chẳng hạn tài liệu đã ký, kênh quản trị được xác thực hoặc quy trình bàn giao trực tiếp. Không dùng chính trang tải chứng chỉ làm nguồn duy nhất để xác minh giá trị mà trang đó cung cấp.

Việc tự xác minh chữ ký của chứng chỉ root không thay thế xác minh nguồn gốc. Kẻ tấn công có thể tạo một root tự ký khác và cung cấp cùng tên Subject.

## 6. Phân phối root CA qua kênh tin cậy

Có thể phân phối root CA bằng hệ thống quản lý thiết bị, công cụ cấu hình tập trung, gói cập nhật được ký, quy trình provisioning an toàn hoặc kênh quản trị đã xác thực. Phương thức cụ thể phụ thuộc môi trường, nhưng cần bảo đảm nguồn gốc và tính toàn vẹn của gói cập nhật.

Một quy trình phân phối nên có:

1. Người có thẩm quyền phê duyệt root CA và phạm vi sử dụng.
2. Tệp chứng chỉ được lấy từ nguồn đã xác minh.
3. Fingerprint và metadata được kiểm tra độc lập.
4. Gói cấu hình hoặc chính sách phân phối được ký bởi khóa quản lý đã tin cậy.
5. Thiết bị xác minh chữ ký, phiên bản và đối tượng nhận trước khi cài.
6. Việc cài root được ghi log cùng định danh thiết bị và thời điểm.
7. Kết quả cài đặt được báo về hệ thống quản lý.
8. Có cơ chế phát hiện thiết bị không nhận được hoặc cài sai phiên bản.

Không nên gửi tệp root qua email hoặc kho chia sẻ công khai rồi yêu cầu người dùng tự cài mà không có quy trình xác minh. Nếu buộc phải bàn giao thủ công, fingerprint cần được xác nhận qua kênh khác và người thực hiện phải có hướng dẫn rõ.

## 7. Chống giả mạo và chống rollback cho cập nhật trust store

Tính toàn vẹn của gói cập nhật rất quan trọng, nhưng chỉ xác minh chữ ký là chưa đủ nếu thiết bị có thể cài lại một phiên bản cũ đã bị thu hồi.

Cơ chế cập nhật cần xem xét:
- Chữ ký số trên gói cấu hình hoặc manifest.
- Danh tính và quyền của bên phát hành.
- Phiên bản tăng đơn điệu hoặc metadata chống rollback.
- Thời điểm hiệu lực và thời hạn của gói.
- Định danh thiết bị hoặc nhóm thiết bị đích.
- Nhật ký cài đặt và kết quả xác minh.
- Quy trình thu hồi khóa ký gói cập nhật.
- Bảo vệ khóa ký và phân tách quyền phê duyệt/phát hành.

Nếu gói cập nhật bị sửa, thiết bị phải từ chối. Nếu gói hợp lệ nhưng cũ hơn phiên bản tối thiểu được phép, thiết bị cũng phải từ chối hoặc chuyển sang quy trình phục hồi được kiểm soát.

Chống rollback đặc biệt quan trọng khi một root CA bị loại bỏ do sự cố. Nếu thiết bị có thể cài lại bản trust store cũ chứa root bị xâm phạm, toàn bộ nỗ lực loại bỏ trust anchor có thể bị vô hiệu hóa.

## 8. Quy trình bootstrap niềm tin ban đầu

Một hệ thống mới cần một điểm tin cậy ban đầu để xác minh các bản cập nhật tiếp theo. Đây là bài toán bootstrap: làm sao thiết bị biết khóa ký gói cập nhật hoặc root CA đầu tiên là đúng?

Các cách có thể sử dụng:
- Provisioning trong môi trường sản xuất được kiểm soát.
- Khóa gốc hoặc khóa quản lý được nạp trong quá trình sản xuất thiết bị.
- Kênh đăng ký thiết bị có xác thực mạnh.
- Gói cài đặt được ký và bàn giao qua quy trình có xác minh độc lập.
- Cấu hình được phê duyệt bởi nhiều người và lưu dấu vết.

Không nên tải root đầu tiên qua một kết nối chưa xác thực rồi lập tức dùng chính root đó để xác minh nguồn tải. Quy trình bootstrap cần một cơ sở tin cậy khác đã được bảo vệ.

Đối với thiết bị ngoại tuyến, cần xác định cách cập nhật an toàn qua phương tiện vật lý, cách xác minh gói và cách kiểm tra phiên bản chống rollback trước khi áp dụng.

## 9. Phân phối theo nhóm và theo giai đoạn

Không nên thay đổi trust store trên toàn bộ môi trường cùng lúc nếu có thể triển khai theo nhóm. Triển khai theo giai đoạn giúp phát hiện vấn đề tương thích và giới hạn phạm vi ảnh hưởng.

Một chiến lược có thể gồm:

| Giai đoạn | Phạm vi | Mục tiêu |
|---|---|---|
| Thử nghiệm | Môi trường lab và thiết bị kiểm thử | Kiểm tra gói, chữ ký, chain building và ứng dụng phụ thuộc |
| Canary | Một nhóm nhỏ thiết bị hoặc dịch vụ | Phát hiện lỗi thực tế với rủi ro giới hạn |
| Mở rộng | Các nhóm đại diện theo khu vực hoặc loại hệ thống | Kiểm tra tương thích và tỷ lệ thành công |
| Triển khai chính | Các nhóm còn lại theo lịch | Hoàn tất phân phối |
| Xác nhận | Toàn bộ nhóm mục tiêu | Đối chiếu inventory, trạng thái và telemetry |

Mỗi giai đoạn cần tiêu chí vào/ra. Ví dụ, chỉ mở rộng khi tỷ lệ cài đặt thành công đạt ngưỡng, không có lỗi chain nghiêm trọng và các dịch vụ trọng yếu đã xác nhận tương thích.

Cần có danh sách rõ những thiết bị không nhận cập nhật, thiết bị ngoại tuyến và thiết bị hết vòng đời. Một dashboard báo 100% thành công trên số thiết bị đang trực tuyến không chứng minh toàn bộ tài sản đã được cập nhật.

## 10. Cập nhật chứng chỉ gốc nhưng giữ nguyên khóa

Một root certificate có thể được cấp lại trong khi vẫn sử dụng cùng khóa công khai. Trường hợp này có thể thay đổi thời hạn, thuật toán chữ ký hoặc một số thuộc tính chứng chỉ nhưng không nhất thiết thay đổi danh tính khóa.

Cần đánh giá:
- SPKI có giống root đang dùng không?
- Subject và các thuộc tính CA có thay đổi không?
- Thuật toán chữ ký có còn được chấp nhận không?
- Thời hạn mới có phù hợp chính sách không?
- Các trust store có nhận diện chứng chỉ mới là trust anchor riêng không?
- Có cần giữ cả chứng chỉ cũ và mới trong giai đoạn chuyển tiếp không?

Cấp lại chứng chỉ với cùng khóa không phải là biện pháp xử lý khi khóa riêng bị lộ. Nếu khóa bị xâm phạm, việc phát hành một chứng chỉ mới chứa cùng khóa không khôi phục được tính bí mật hoặc độ tin cậy của khóa.

Cũng cần nhớ rằng trust anchor thường được cấu hình ngoài đường dẫn chứng thực. Việc hết hạn của chứng chỉ root không phải lúc nào cũng được xử lý giống chứng chỉ CA trung gian hoặc chứng chỉ đầu cuối; hành vi có thể phụ thuộc trust store và chính sách triển khai. Không nên dựa riêng vào ngày hết hạn để loại bỏ root khỏi mọi kho tin cậy.

## 11. Rollover khóa gốc sang cặp khóa mới

Rollover khóa gốc là thay cặp khóa của root CA. Root mới có SPKI khác và cần được phân phối như một trust anchor mới.

Các lý do có thể gồm:
- Thuật toán hoặc kích thước khóa cũ không còn đáp ứng chính sách.
- Khóa đã gần hết vòng đời mật mã.
- Cần thay thiết bị bảo vệ khóa hoặc kiến trúc CA.
- Thay đổi tổ chức, miền quản trị hoặc chính sách tin cậy.
- Nghi ngờ hoặc xác nhận khóa gốc bị xâm phạm.

Rollover có kế hoạch thường cần:
1. Thiết kế root mới và profile chứng chỉ.
2. Tạo khóa trong môi trường bảo vệ phù hợp.
3. Kiểm tra nghi thức tạo khóa và kiểm soát nhiều người.
4. Phê duyệt trust anchor mới.
5. Phân phối root mới tới các trust store.
6. Xây dựng và kiểm thử chuỗi CA trung gian mới.
7. Chuyển hoạt động phát hành sang nhánh mới.
8. Theo dõi các chứng chỉ và dịch vụ còn phụ thuộc root cũ.
9. Ngừng phát hành dưới root cũ.
10. Loại bỏ root cũ khi đã đạt điều kiện an toàn.

Không nên bắt đầu phát hành chứng chỉ đầu cuối dưới root mới trước khi các bên xác minh mục tiêu đã nhận và tin cậy root mới, trừ khi có thiết kế chuyển tiếp đã được kiểm chứng.

## 12. Phân biệt rollover có kế hoạch và ứng cứu khẩn cấp

Rollover có kế hoạch cho phép hai root cùng tồn tại trong một khoảng thời gian. Ứng cứu khi khóa bị xâm phạm có mục tiêu khác: loại bỏ niềm tin vào root bị ảnh hưởng càng sớm càng tốt, chấp nhận tác động tương thích và sẵn sàng từ chối các chuỗi phụ thuộc root đó.

| Tiêu chí | Rollover có kế hoạch | Ứng cứu root compromise |
|---|---|---|
| Nguyên nhân | Thay đổi thuật toán, vòng đời hoặc kiến trúc | Khóa riêng bị lộ hoặc nghi ngờ có căn cứ |
| Thời gian | Có lịch và giai đoạn chuyển tiếp | Khẩn cấp theo mức độ sự cố |
| Hai root cùng được tin | Thường cần trong thời gian overlap | Có thể nguy hiểm nếu giữ root cũ bị xâm phạm |
| Chuyển chứng chỉ | Có thể chuyển dần theo nhóm | Cần xác định chứng chỉ/CA bị ảnh hưởng và chặn nhanh |
| Loại bỏ root cũ | Sau khi hoàn tất migration | Theo quyết định ứng cứu, có thể phải loại bỏ ngay |
| Khả năng tương thích | Có thể tối ưu để giảm gián đoạn | Có thể chấp nhận gián đoạn để giảm rủi ro |
| Truyền thông | Theo kế hoạch thay đổi | Theo quy trình ứng cứu và thông báo khẩn |

Không áp dụng quy trình dual-trust thông thường một cách máy móc khi root cũ đã bị xâm phạm. Giữ root cũ trong trust store có thể tiếp tục cho phép kẻ tấn công phát hành chứng chỉ giả mạo.

## 13. Chuyển đổi hai root với giai đoạn overlap

Với rollover có kế hoạch, một chiến lược phổ biến là đưa root mới vào trust store trước, sau đó chuyển các chuỗi chứng chỉ sang CA trung gian thuộc root mới. Root cũ chỉ được gỡ khi không còn dịch vụ hoặc thiết bị hợp lệ phụ thuộc vào nó.

~~~text
Giai đoạn A: Trust store chỉ có Root Old
Client Trust Store: [Root Old]
Issued chains:      Old Root -> Old Intermediate -> Leaf

Giai đoạn B: Phân phối Root New
Client Trust Store: [Root Old, Root New]
Issued chains:      Old Root -> Old Intermediate -> Leaf

Giai đoạn C: Chuyển phát hành
Client Trust Store: [Root Old, Root New]
Issued chains:      New Root -> New Intermediate -> Leaf

Giai đoạn D: Xác nhận không còn phụ thuộc Root Old
Client Trust Store: [Root New]
Issued chains:      New Root -> New Intermediate -> Leaf
~~~

Overlap chỉ an toàn khi root cũ vẫn được phép tin cậy trong giai đoạn đó. Cần có ngày bắt đầu, ngày kết thúc dự kiến, điều kiện kéo dài và người có quyền quyết định. Không nên để hai root cùng tồn tại vô thời hạn chỉ vì một số thiết bị chưa được cập nhật.

### Điều kiện trước khi gỡ root cũ

- Tất cả chứng chỉ đầu cuối còn hoạt động đã chuyển sang đường dẫn mới hoặc đã bị ngừng.
- CA trung gian cũ không còn phát hành chứng chỉ được chấp nhận.
- Các dịch vụ đã kiểm tra đường dẫn mới trong môi trường thực tế.
- Thiết bị trực tuyến và ngoại tuyến đã được inventory.
- Các hệ thống khôi phục, bản sao lưu và image triển khai không tự cài lại root cũ.
- Các ứng dụng có trust store riêng đã được cập nhật.
- Có quy trình xử lý ngoại lệ cho hệ thống chưa thể chuyển đổi.

## 14. Cross-signing và alternate certification path

Trong một số kế hoạch chuyển đổi, CA mới có thể được một CA cũ ký chéo (cross-sign) để thiết bị chỉ tin root cũ vẫn xây dựng được đường dẫn tới khóa CA mới. Điều này có thể hỗ trợ chuyển đổi, nhưng làm tăng độ phức tạp của chain building.

Các vấn đề cần xem xét:
- Có nhiều chứng chỉ CA cùng Subject và SPKI nhưng Issuer khác nhau.
- Bộ xây dựng đường dẫn có thể chọn một đường dẫn khác với dự kiến.
- Chứng chỉ trung gian có thể có thời hạn hoặc extension khác nhau.
- Name Constraints, path length và policy constraints có thể ảnh hưởng đường dẫn.
- Một số thiết bị không xử lý alternate path giống nhau.
- Việc giữ cross-certificate có thể kéo dài phụ thuộc vào root cũ.

Cross-signing không thay thế phân phối trust anchor mới nếu mục tiêu là để thiết bị tin trực tiếp root mới. Cần kiểm thử trên các bộ xác minh thực tế và xác định rõ khi nào cross-certificate được ngừng sử dụng.

Không nên giả định hai chứng chỉ có cùng Subject hoặc cùng khóa là tương đương trong mọi chính sách. Issuer, extension, thời hạn, trust flags và đường dẫn vẫn có thể khác.

## 15. Thiết kế root mới và nghi thức tạo khóa

Root mới cần được thiết kế theo yêu cầu bảo mật và vòng đời dài hạn. Một số quyết định quan trọng:

- Thuật toán và kích thước khóa.
- Thuật toán chữ ký và tham số.
- Thời hạn chứng chỉ root.
- Basic Constraints và path length.
- Key Usage và các policy liên quan.
- Name Constraints hoặc giới hạn namespace nếu cần.
- Mô hình CA trung gian và phân tách mục đích.
- Hệ thống bảo vệ khóa riêng.
- Quy trình sao lưu, phục hồi và hủy khóa.
- Phân quyền người vận hành và yêu cầu phê duyệt nhiều bên.

Khóa gốc thường có quyền ảnh hưởng lớn, vì vậy nên được tạo và sử dụng trong môi trường bảo vệ phù hợp, có kiểm soát truy cập, ghi nhận nghi thức và phân tách nhiệm vụ. Không nên tạo khóa root trong môi trường dùng chung hoặc lưu bản sao khóa riêng không mã hóa.

Nghi thức tạo khóa cần ghi lại ai tham gia, thiết bị nào được dùng, tham số nào được chọn, kết quả kiểm tra và nơi lưu giữ. Việc ghi log không được làm lộ material khóa riêng.

## 16. Chuyển đổi CA trung gian và chứng chỉ đầu cuối

Thay root thường kéo theo thay đổi ở CA trung gian và quy trình phát hành. Cần lập bản đồ các loại chứng chỉ đang phụ thuộc root cũ:

- Chứng chỉ máy chủ và dịch vụ.
- Chứng chỉ người dùng và xác thực máy khách.
- Chứng chỉ thiết bị hoặc workload.
- Chứng chỉ ký mã hoặc ký tài liệu.
- Chứng chỉ thiết bị mạng và hạ tầng.
- Chứng chỉ dùng trong hệ thống ngoại tuyến hoặc thiết bị có vòng đời dài.

Với mỗi nhóm, xác định:
- CA trung gian hiện tại.
- Thời hạn chứng chỉ và chu kỳ gia hạn.
- Khả năng phát hành lại dưới root mới.
- Hệ thống nào cần nhận root mới.
- Tác động khi thay chứng chỉ hoặc khóa.
- Cách xử lý thiết bị không thể cập nhật ngay.

Không nên chỉ cập nhật root trong trust store mà quên thay các CA trung gian hoặc chứng chỉ đầu cuối. Một trust anchor mới không tự tạo ra chuỗi chứng thực mới; CA phải phát hành và triển khai các chứng chỉ thuộc nhánh mới.

## 17. Trust constraints và giới hạn phạm vi root

Một root CA có thể được cài với phạm vi tin cậy rộng hoặc giới hạn. Cần ưu tiên nguyên tắc quyền tối thiểu.

Có thể áp dụng:
- Trust purpose riêng cho server authentication, client authentication hoặc code signing.
- Giới hạn tên miền hoặc namespace.
- Policy OID cho mục đích chứng chỉ.
- Danh sách CA được phép cho từng ứng dụng.
- Trust store riêng cho dịch vụ hoặc nhóm thiết bị.
- Quy tắc từ chối chứng chỉ có thuật toán hoặc extension không được chấp nhận.

Các ràng buộc cần được thực thi nhất quán bởi bên xác minh. Chỉ ghi mục đích trong tài liệu mà không cấu hình hoặc kiểm tra ở trust store không tạo ra bảo đảm kỹ thuật.

Không nên cài một root CA nội bộ vào trust store toàn hệ thống nếu nó chỉ cần phục vụ một ứng dụng hoặc một miền. Phạm vi càng rộng, hậu quả khi CA hoặc khóa ký bị xâm phạm càng lớn.

## 18. Gỡ bỏ hoặc distrust một root CA

Gỡ root CA là thay đổi bảo mật quan trọng như cài root mới. Cần xác định chính xác đối tượng cần loại bỏ và tất cả nơi lưu trữ nó.

Quy trình:
1. Xác định lý do gỡ: hết nhu cầu, thay đổi chính sách, thuật toán yếu hay sự cố bảo mật.
2. Tìm tất cả trust store, image, bản sao lưu và thiết bị ngoại tuyến có root đó.
3. Xác định chứng chỉ và dịch vụ còn phụ thuộc.
4. Lập lịch chuyển đổi hoặc kế hoạch ứng cứu nếu có compromise.
5. Phân phối chính sách xóa/distrust đã ký.
6. Xác minh root không còn được tin trong các kho mục tiêu.
7. Kiểm tra các đường dẫn cũ bị từ chối.
8. Theo dõi lỗi ứng dụng và các thiết bị chưa cập nhật.
9. Ngăn bản cập nhật cũ cài lại root.
10. Lưu bằng chứng hoàn tất và các ngoại lệ còn lại.

### Không dựa riêng vào CRL/OCSP để vô hiệu hóa trust anchor

Trust anchor thường được cấu hình ngoài đường dẫn chứng thực và không được xử lý như một chứng chỉ CA trung gian trong mọi cơ chế kiểm tra thu hồi. Vì vậy, việc phát hành CRL hoặc OCSP response cho root không bảo đảm mọi bên xác minh sẽ ngừng tin root đó.

Nếu cần loại bỏ niềm tin vào root, phải cập nhật trust store hoặc áp dụng cơ chế distrust được bên xác minh hỗ trợ. Với root compromise, cần phân phối lệnh loại bỏ qua kênh quản trị đáng tin cậy và kiểm tra trạng thái thực tế trên các thiết bị.

## 19. Ứng cứu khi khóa CA gốc bị xâm phạm

Nếu có bằng chứng đáng tin cậy rằng khóa riêng root CA bị lộ, cần kích hoạt quy trình ứng cứu PKI. Đây là tình huống nghiêm trọng vì kẻ tấn công có thể tạo chứng chỉ CA trung gian hoặc chứng chỉ khác được các bên tin root chấp nhận.

Các bước ở mức tổng quát:

1. Kích hoạt đội ứng cứu và xác định phạm vi nghi ngờ.
2. Dừng sử dụng khóa gốc bị ảnh hưởng theo quy trình an toàn.
3. Bảo toàn log, bằng chứng và dữ liệu phục vụ điều tra.
4. Đánh giá khả năng kẻ tấn công đã phát hành chứng chỉ trái phép.
5. Xác định trust store và hệ thống phụ thuộc root.
6. Quyết định distrust hoặc loại bỏ root theo mức độ khẩn cấp.
7. Tạo root mới với khóa mới trong nghi thức được kiểm soát.
8. Phân phối trust anchor mới qua kênh quản trị tin cậy.
9. Cấp lại CA trung gian và chứng chỉ đầu cuối bị ảnh hưởng.
10. Thu hồi hoặc chặn các chứng chỉ và khóa liên quan.
11. Kiểm tra phiên, token và danh tính đã được xác thực trong thời gian sự cố.
12. Theo dõi thiết bị ngoại tuyến và hệ thống chưa nhận chính sách mới.
13. Lưu hồ sơ quyết định, thông báo và bài học sau sự cố.

Trong tình huống này, ưu tiên là loại bỏ khả năng tiếp tục tin khóa đã bị xâm phạm. Duy trì overlap với root bị compromise chỉ để tránh gián đoạn có thể kéo dài quyền giả mạo của kẻ tấn công. Mức độ gián đoạn chấp nhận được cần được quyết định theo quy trình ứng cứu và rủi ro thực tế.

## 20. Phục hồi sau khi loại bỏ root cũ

Sau khi distrust root cũ, một số dịch vụ có thể không thiết lập được kết nối vì chuỗi chứng chỉ vẫn kết thúc ở root đã bị loại bỏ. Đây là kết quả dự kiến đối với các chuỗi cũ và cần được xử lý bằng chứng chỉ mới.

Quá trình phục hồi:
- Phát hành lại CA trung gian dưới root mới.
- Phát hành lại chứng chỉ đầu cuối cho dịch vụ quan trọng.
- Cập nhật trust store trên các bên xác minh.
- Kiểm tra cấu hình chain gửi từ máy chủ.
- Kiểm tra chứng chỉ cache và session resumption.
- Thu hồi credential cũ theo chính sách.
- Xác minh ứng dụng không còn fallback sang root cũ.
- Kiểm tra thiết bị ngoại tuyến khi chúng kết nối lại.
- Ghi nhận dịch vụ đã phục hồi và dịch vụ còn ngoại lệ.

Không nên thêm lại root cũ chỉ để làm kết nối hoạt động trở lại nếu root đã bị loại bỏ do compromise. Cần sửa chuỗi chứng chỉ hoặc cấu hình tin cậy theo phương án phục hồi đã phê duyệt.

## 21. Hệ thống ngoại tuyến và thiết bị có vòng đời dài

Thiết bị ngoại tuyến, thiết bị công nghiệp, thiết bị nhúng hoặc hệ thống chỉ cập nhật theo đợt có thể không nhận được thay đổi trust store đúng thời điểm.

Cần có:
- Inventory chính xác về thiết bị, phiên bản firmware và trust store.
- Cơ chế cập nhật offline có chữ ký và chống rollback.
- Quy trình bàn giao phương tiện cập nhật được kiểm soát.
- Giới hạn thời gian tối đa thiết bị được phép hoạt động với trust store cũ.
- Cơ chế đưa thiết bị vào trạng thái hạn chế nếu không thể cập nhật.
- Kế hoạch cập nhật tại hiện trường hoặc thay thiết bị khi cần.
- Kiểm tra sau cập nhật và bằng chứng thiết bị đã áp dụng chính sách.

Với thiết bị không thể cập nhật ngay, cần đánh giá rủi ro theo quyền truy cập và khả năng bị khai thác. Nếu root cũ bị compromise, việc giữ thiết bị ngoại tuyến hoạt động với trust store cũ có thể tạo ra vùng tin cậy không còn an toàn. Cần quyết định cô lập, hạn chế kết nối hoặc ngừng vận hành nếu không thể cập nhật trong thời gian cho phép.

## 22. Theo dõi tiến độ chuyển đổi và phát hiện thiết bị chưa cập nhật

Một kế hoạch chuyển đổi cần có số liệu chứng minh thay đổi đã được áp dụng, không chỉ có trạng thái job phân phối.

Các chỉ số hữu ích:
- Tổng số thiết bị thuộc phạm vi.
- Số thiết bị đã nhận gói cập nhật.
- Số thiết bị xác minh chữ ký gói thành công.
- Số thiết bị đã cài root mới.
- Số thiết bị đã gỡ root cũ.
- Số thiết bị ngoại tuyến hoặc chưa báo cáo.
- Số dịch vụ đã chuyển chuỗi chứng chỉ.
- Tỷ lệ handshake thành công theo root/chain.
- Số lỗi chain building hoặc trust failure.
- Số ứng dụng có trust store riêng chưa cập nhật.
- Số ngoại lệ được phê duyệt và thời hạn của ngoại lệ.

Cần phân biệt “gói đã gửi”, “thiết bị đã tải”, “chữ ký đã xác minh”, “trust store đã cập nhật” và “ứng dụng thực sự sử dụng trust store mới”. Đây là các trạng thái khác nhau.

Telemetry không nên ghi dữ liệu nhạy cảm không cần thiết. Có thể báo cáo phiên bản trust store, fingerprint root đã cài và kết quả kiểm tra mà không thu thập khóa riêng hoặc dữ liệu người dùng.

## 23. Kiểm thử trước, trong và sau chuyển đổi

Kiểm thử cần bao phủ cả xác minh chứng chỉ, phân phối cấu hình và hành vi ứng dụng.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Cài root mới với gói đã ký hợp lệ | Thiết bị xác minh nguồn và cài đúng root |
| Gói cập nhật bị sửa | Chữ ký hoặc tính toàn vẹn thất bại; không cài |
| Gói cũ hơn phiên bản tối thiểu | Từ chối rollback theo chính sách |
| Fingerprint root không khớp giá trị phê duyệt | Dừng phân phối và cảnh báo |
| Root mới chưa được cài | Chuỗi mới không được chấp nhận nếu chưa có trust anchor |
| Root mới đã cài và chain mới hợp lệ | Xác minh thành công |
| Chuỗi cũ trong giai đoạn overlap | Chỉ được chấp nhận khi root cũ vẫn được tin theo kế hoạch |
| Root cũ đã bị gỡ | Chuỗi chỉ phụ thuộc root cũ bị từ chối |
| CA trung gian sai Basic Constraints hoặc Key Usage | Từ chối đường dẫn không hợp lệ |
| Chain có cross-certificate | Chọn đường dẫn đúng theo chính sách và kiểm tra alternate path |
| Ứng dụng dùng trust store riêng | Cập nhật và xác minh độc lập |
| Thiết bị ngoại tuyến nhận gói cập nhật | Kiểm tra chữ ký, phiên bản và kết quả cài |
| Thiết bị khởi động lại | Trust store mới vẫn được giữ đúng |
| Bản sao lưu được phục hồi | Không đưa root đã distrust trở lại |
| Root bị compromise | Chính sách khẩn cấp loại bỏ root và chặn chain phụ thuộc |
| Thiết bị chưa cập nhật | Được phát hiện, cảnh báo và xử lý theo ngoại lệ |

Ngoài test chức năng, cần diễn tập chuyển đổi với các nhóm thiết bị đại diện và kiểm tra khả năng phục hồi khi một giai đoạn phân phối thất bại.

## 24. Kế hoạch rollback và giới hạn của rollback

Trong triển khai thay đổi thông thường, rollback có thể giúp khôi phục cấu hình trước đó nếu bản cập nhật gây lỗi. Tuy nhiên, với thay đổi trust anchor, rollback có thể làm tái xuất hiện một root không còn an toàn.

Phải phân biệt:
- **Rollback cấu hình không liên quan tới compromise:** có thể khôi phục phiên bản trước nếu nó vẫn đáp ứng chính sách tin cậy.
- **Rollback do lỗi tương thích:** có thể giữ cả root cũ và mới trong thời gian ngắn nếu root cũ vẫn an toàn và có phê duyệt.
- **Rollback sau khi root bị compromise hoặc bị distrust:** không được khôi phục niềm tin vào root đó chỉ để khôi phục dịch vụ.

Kế hoạch cần xác định:
- Ai có quyền phê duyệt rollback?
- Phiên bản trust store nào được phép khôi phục?
- Làm thế nào để chống cài lại root đã bị loại bỏ?
- Thiết bị offline sẽ nhận trạng thái chống rollback ra sao?
- Dữ liệu nào cần lưu để chứng minh root bị distrust vẫn không được tin?
- Khi nào phải chuyển sang phương án phục hồi thay vì rollback?

Trong sự cố nghiêm trọng, khả năng phục hồi dịch vụ phải đi qua root mới và chuỗi chứng chỉ mới, không phải quay lại trạng thái tin cậy đã bị xác định là nguy hiểm.

## 25. Kiểm toán và phân tách nhiệm vụ

Quản lý root CA cần có dấu vết đầy đủ vì một thay đổi trust store có thể ảnh hưởng nhiều dịch vụ và tổ chức.

Nên ghi nhận:
- Người đề xuất và người phê duyệt.
- Lý do thay đổi và phạm vi.
- Fingerprint chứng chỉ và SPKI.
- Phiên bản gói cập nhật và chữ ký.
- Danh sách nhóm thiết bị nhận cập nhật.
- Kết quả cài đặt, lỗi và ngoại lệ.
- Thời điểm root mới bắt đầu được tin.
- Thời điểm root cũ bị gỡ hoặc distrust.
- Quyết định giữ overlap hoặc kéo dài thời gian chuyển đổi.
- Các dịch vụ và chứng chỉ đã chuyển đổi.
- Kết quả kiểm thử và xác nhận sau triển khai.

Nên phân tách người tạo root, người phê duyệt trust, người ký gói cập nhật và người triển khai. Với thay đổi có tác động lớn, áp dụng phê duyệt nhiều bên và lưu biên bản nghi thức.

Log cần được bảo vệ tính toàn vẹn, kiểm soát quyền đọc và đồng bộ thời gian. Không ghi khóa riêng hoặc bí mật CA vào hệ thống kiểm toán.

## 26. Những lỗi vận hành thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Cài root chỉ dựa trên tên Subject | Có thể cài nhầm root giả mạo | Đối chiếu fingerprint và nguồn phê duyệt |
| Tin chữ ký tự ký là đủ | Không xác minh được nguồn gốc root | Xác minh qua kênh độc lập |
| Chỉ cập nhật trust store hệ điều hành | Ứng dụng có kho tin cậy riêng vẫn dùng root cũ | Inventory mọi trust store |
| Phân phối gói không có chữ ký | Có thể bị thay đổi trên đường truyền | Ký gói và xác minh trước cài |
| Không chống rollback | Root bị distrust có thể được cài lại | Dùng version floor và chính sách chống rollback |
| Cài root mới sau khi đã chuyển phát hành | Client chưa tin root mới sẽ lỗi xác minh | Phân phối root mới trước khi chuyển chain |
| Gỡ root cũ quá sớm | Dịch vụ còn chain cũ bị gián đoạn | Theo dõi phụ thuộc và điều kiện gỡ |
| Giữ root cũ vô thời hạn | Duy trì bề mặt tin cậy không cần thiết | Đặt deadline và tiêu chí kết thúc overlap |
| Cấp lại root nhưng giữ khóa đã lộ | Không xử lý được root compromise | Tạo cặp khóa mới khi khóa bị xâm phạm |
| Dùng CRL/OCSP thay cho distrust root | Một số bên vẫn tiếp tục tin trust anchor | Cập nhật trust store hoặc distrust mechanism |
| Không kiểm tra thiết bị offline | Thiết bị vẫn tin root cũ | Inventory, cập nhật offline và giới hạn ngoại lệ |
| Không kiểm tra backup/image | Root cũ xuất hiện lại sau phục hồi | Cập nhật image và kiểm thử restore |
| Cross-sign không được kiểm thử | Chain builder chọn đường dẫn ngoài dự kiến | Test alternate path trên môi trường thực |
| Không phân tách phê duyệt và triển khai | Một người có thể thay đổi niềm tin không kiểm soát | Phân tách nhiệm vụ và audit |

## 27. Tình huống luyện tập

**Tình huống 1: Chứng chỉ root tải từ một website**

Một quản trị viên tải chứng chỉ root từ trang web nội bộ và cài vào toàn bộ thiết bị. Trang web dùng HTTPS. Có đủ cơ sở để tin root không?

Chưa đủ. HTTPS bảo vệ kết nối tới website theo trust store hiện có, nhưng không tự chứng minh tệp root tải xuống đúng với root đã được phê duyệt. Cần đối chiếu fingerprint qua kênh độc lập và xác nhận phạm vi cài đặt.

**Tình huống 2: Root mới đã phát hành chứng chỉ nhưng chưa phân phối**

CA bắt đầu phát hành chứng chỉ máy chủ dưới root mới trong khi nhiều client chưa nhận root mới. Điều gì có thể xảy ra?

Các client đó không xây dựng được đường dẫn tới trust anchor mà chúng chấp nhận và sẽ từ chối kết nối. Cần phân phối root mới và xác nhận mức độ bao phủ trước khi chuyển phát hành, hoặc dùng một chiến lược cross-sign đã được kiểm thử.

**Tình huống 3: Cấp lại root với cùng khóa sau khi khóa bị lộ**

Root CA phát hiện khóa riêng bị sao chép. Đội vận hành định tạo chứng chỉ root mới với thời hạn dài hơn nhưng dùng lại khóa công khai cũ. Có giải quyết được sự cố không?

Không. Khóa riêng đã bị lộ vẫn có thể được dùng để ký. Cần tạo cặp khóa mới, distrust root cũ theo quy trình ứng cứu và cấp lại các CA trung gian/chứng chỉ bị ảnh hưởng.

**Tình huống 4: Gỡ root cũ trước khi kiểm tra ứng dụng riêng**

Trust store hệ điều hành đã nhận root mới. Đội vận hành xóa root cũ, nhưng một ứng dụng vẫn dùng trust store riêng và chỉ tin root cũ. Kết quả có thể là gì?

Ứng dụng đó sẽ từ chối chuỗi chứng chỉ mới hoặc gặp lỗi kết nối. Cần inventory và cập nhật các kho tin cậy riêng trước khi gỡ root cũ khỏi môi trường.

**Tình huống 5: Thiết bị ngoại tuyến chưa nhận lệnh distrust**

Một thiết bị không kết nối mạng trong thời gian dài vẫn giữ root bị compromise. Khi thiết bị kết nối lại, cần xử lý ra sao?

Thiết bị phải nhận chính sách cập nhật/distrust đã ký, xác minh phiên bản và loại bỏ root cũ trước khi được phép truy cập tài nguyên nhạy cảm. Nếu không thể cập nhật, cần cô lập hoặc giới hạn quyền theo quy trình ứng cứu.

**Tình huống 6: Rollback gói cập nhật sau khi root bị distrust**

Một bản cập nhật trust store gây lỗi ứng dụng. Root cũ trong bản trước đó đã bị loại bỏ vì compromise. Có thể rollback nguyên gói không?

Không. Rollback nguyên gói sẽ tái cài root nguy hiểm. Cần khắc phục lỗi tương thích trong cấu hình hiện tại hoặc phát hành gói phục hồi giữ nguyên trạng thái distrust.

**Tình huống 7: Root cũ vẫn còn trong bản sao lưu**

Sau khi chuyển đổi, một thiết bị được phục hồi từ image cũ và root cũ xuất hiện lại trong trust store. Cần kiểm soát nào?

Image và quy trình restore phải được cập nhật, có kiểm tra phiên bản trust policy sau phục hồi và có cơ chế chống rollback. Thiết bị chỉ được đưa trở lại môi trường tin cậy sau khi xác minh root cũ đã bị loại bỏ.

**Tình huống 8: Cross-sign tạo ra nhiều đường dẫn**

Sau khi cross-sign CA mới, một số client chọn đường dẫn qua root cũ, số khác chọn đường dẫn qua root mới. Điều này có nhất thiết là lỗi không?

Không nhất thiết, nhưng phải nằm trong thiết kế chuyển đổi đã kiểm thử. Cần kiểm tra extension, thời hạn, trust store và thuật toán path building của từng nhóm client. Nếu đường dẫn cũ phải bị loại bỏ, cần ngừng cross-certificate và xác nhận các client đã chuyển sang root mới.

## 28. Checklist triển khai và chuyển đổi CA gốc

Trước khi phân phối, cập nhật hoặc chuyển đổi root CA, hãy kiểm tra:

- Đã xác định rõ thay đổi là cập nhật chứng chỉ root, thay khóa hay thay trust anchor chưa?
- Root mới có lý do, chủ sở hữu và phạm vi tin cậy được phê duyệt không?
- Fingerprint chứng chỉ và SPKI đã được xác minh độc lập chưa?
- Basic Constraints, Key Usage, thuật toán và policy có phù hợp không?
- Khóa riêng root được tạo và bảo vệ theo nghi thức được kiểm soát không?
- Gói cập nhật có chữ ký, phiên bản và chống rollback không?
- Quy trình bootstrap có điểm tin cậy ban đầu rõ ràng không?
- Đã inventory mọi trust store, ứng dụng và thiết bị ngoại tuyến chưa?
- Có triển khai thử nghiệm và canary trước khi mở rộng không?
- Root mới đã được phân phối trước khi chuyển phát hành chưa?
- Chuỗi CA trung gian và chứng chỉ đầu cuối đã được kiểm thử chưa?
- Cross-signing và alternate path có được đánh giá nếu sử dụng không?
- Có deadline và điều kiện gỡ root cũ không?
- Root cũ có bị compromise hay chỉ hết vòng đời?
- Nếu compromise, quy trình có loại bỏ trust anchor thay vì chỉ dựa vào CRL/OCSP không?
- Backup, image và quy trình restore có ngăn root cũ quay lại không?
- Có dashboard cho thiết bị chưa cập nhật và ứng dụng dùng trust store riêng không?
- Có kiểm thử rollback, thiết bị offline và lỗi chain building không?
- Có phân tách nhiệm vụ, audit và kế hoạch truyền thông không?

## 29. Quy trình ra quyết định

Khi vận hành hoặc chuyển đổi CA gốc, hãy thực hiện theo trình tự:

1. **Phân loại thay đổi:** xác định đang cập nhật chứng chỉ, thay khóa, chuyển CA hay ứng cứu compromise.
2. **Xác minh root:** đối chiếu fingerprint, SPKI, profile, nguồn gốc và phê duyệt.
3. **Xác định phạm vi:** liệt kê trust store, ứng dụng, thiết bị, CA trung gian và dịch vụ phụ thuộc.
4. **Thiết kế chính sách:** quy định trust purpose, constraints, thời gian overlap và điều kiện gỡ root cũ.
5. **Chuẩn bị khóa và CA mới:** thực hiện nghi thức tạo khóa, bảo vệ khóa và cấp CA trung gian.
6. **Đóng gói cập nhật:** ký gói, gắn phiên bản, chống rollback và xác định nhóm thiết bị.
7. **Thử nghiệm:** xác minh chữ ký gói, cài root, xây dựng đường dẫn và tương thích ứng dụng.
8. **Phân phối theo giai đoạn:** canary, mở rộng và theo dõi thiết bị chưa cập nhật.
9. **Chuyển phát hành:** chỉ chuyển CA trung gian và chứng chỉ đầu cuối khi mức độ tin cậy mới đã đủ bao phủ.
10. **Xác nhận phụ thuộc:** kiểm tra chain, phiên, thiết bị offline, backup và trust store riêng.
11. **Gỡ root cũ:** thực hiện khi đạt điều kiện; nếu compromise, theo quy trình ứng cứu khẩn cấp.
12. **Kiểm toán:** lưu quyết định, fingerprint, phiên bản, kết quả phân phối và ngoại lệ còn lại.

CA gốc là nền tảng của quyết định tin cậy trong PKI. Phân phối root phải xác minh được nguồn gốc và tính toàn vẹn; chuyển đổi phải bảo đảm các bên xác minh nhận root mới trước khi dùng chuỗi mới; loại bỏ root cũ phải dựa trên inventory và bằng chứng thực tế. Khi khóa gốc bị xâm phạm, cần distrust trust anchor và phục hồi bằng khóa mới, thay vì chỉ gia hạn chứng chỉ hoặc dựa vào cơ chế thu hồi thông thường.
