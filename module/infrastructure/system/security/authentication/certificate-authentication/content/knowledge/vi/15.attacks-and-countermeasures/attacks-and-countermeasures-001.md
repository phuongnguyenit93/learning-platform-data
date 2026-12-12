# Đánh cắp khóa riêng và giả mạo chủ thể hợp lệ

Trong xác thực bằng chứng chỉ số, chứng chỉ công khai liên kết một khóa công khai với danh tính theo chính sách của CA. Chủ thể chứng minh quyền sử dụng danh tính đó bằng cách thực hiện thao tác mật mã với khóa riêng tương ứng. Nếu kẻ tấn công lấy được khóa riêng hoặc điều khiển được thiết bị có khả năng sử dụng khóa, họ có thể tạo bằng chứng mật mã trông như đến từ chủ thể hợp lệ. Relying party có thể nhầm kẻ tấn công với người dùng, máy chủ, thiết bị hoặc workload thật nếu không phát hiện và xử lý sự cố kịp thời.

Đánh cắp khóa riêng không phải lúc nào cũng đồng nghĩa với việc sao chép được vật liệu khóa ra ngoài. Kẻ tấn công có thể chiếm quyền điều khiển thiết bị hoặc dịch vụ giữ khóa và yêu cầu nó ký/xác thực thay mình. Cả hai tình huống đều có thể tạo ra hành vi giả mạo, nhưng cách điều tra và biện pháp khắc phục khác nhau.

Bài học tập trung vào rủi ro bảo mật, phát hiện và phòng vệ ở mức tổng quát, độc lập với ngôn ngữ lập trình, thư viện mật mã, hệ điều hành hoặc nền tảng triển khai.

## Khóa riêng là bằng chứng cần được bảo vệ

Trong một hệ thống chứng chỉ, CA ký chứng chỉ chứa khóa công khai và các thuộc tính định danh. Khóa riêng tương ứng được chủ thể giữ bí mật. Khi xác thực, chủ thể có thể ký một thử thách mới hoặc dữ liệu bắt tay; bên xác minh dùng khóa công khai để kiểm tra chữ ký.

Các thành phần cần phân biệt:

| Thành phần | Vai trò | Có cần giữ bí mật? |
|---|---|---|
| Chứng chỉ số | Công bố khóa công khai và định danh được CA chứng thực | Thông thường không; cần bảo vệ tính toàn vẹn và nguồn phát hành |
| Khóa công khai | Cho phép kiểm tra chữ ký hoặc thực hiện thao tác công khai tương ứng | Không, nhưng phải liên kết đúng với chứng chỉ và danh tính |
| Khóa riêng | Tạo chữ ký hoặc thực hiện thao tác mật mã đại diện cho chủ thể | Có; phải giới hạn truy cập và sử dụng |
| PIN hoặc yếu tố mở khóa | Kiểm soát quyền sử dụng khóa trên thiết bị | Có; không được ghi log hoặc chia sẻ |
| Trust store | Xác định CA/trust anchor được chấp nhận | Cần bảo vệ khỏi thay đổi trái phép |
| Trạng thái thu hồi | Cho biết chứng chỉ còn được chấp nhận hay không | Cần xác minh nguồn, chữ ký và thời điểm cập nhật |

Kẻ tấn công không cần làm giả chứng chỉ hoặc phá chữ ký CA nếu đã lấy được khóa riêng hợp lệ. Họ có thể sử dụng chứng chỉ công khai thật cùng khóa riêng bị đánh cắp để tạo chữ ký hợp lệ về mặt toán học. Vì vậy, bảo vệ chuỗi CA là chưa đủ; phải bảo vệ khóa riêng trong toàn bộ vòng đời và kiểm soát nơi khóa được phép thực hiện thao tác.

## Mục tiêu và hậu quả của việc giả mạo chủ thể

Khi có khả năng sử dụng khóa riêng, kẻ tấn công có thể tìm cách mạo danh chủ thể trong những hệ thống chấp nhận chứng chỉ đó. Hậu quả phụ thuộc vào mục đích chứng chỉ và quyền được cấp cho danh tính.

- **Giả mạo người dùng:** đăng nhập bằng chứng chỉ của người dùng và có thể tiếp cận tài nguyên theo quyền tài khoản.
- **Giả mạo máy chủ:** trình bày chứng chỉ hợp lệ để đánh lừa client nếu client kết nối đến endpoint do kẻ tấn công kiểm soát và xác minh sai hoặc không đúng tên.
- **Giả mạo máy khách/workload:** tạo kết nối mTLS dưới danh tính của dịch vụ hoặc thiết bị bị ảnh hưởng.
- **Giả mạo chữ ký:** tạo chữ ký số mới khiến người nhận tin rằng chủ thể hợp lệ đã ký dữ liệu.
- **Lạm dụng quyền tin cậy:** dùng danh tính bị chiếm để gọi API, phê duyệt hành động hoặc truy cập hệ thống mà chủ thể được cấp quyền.
- **Mở rộng phạm vi ảnh hưởng:** nếu khóa thuộc CA hoặc danh tính có quyền phát hành, sự cố có thể ảnh hưởng nhiều chứng chỉ hoặc miền tin cậy.

Khóa bị đánh cắp không tự động trao cho kẻ tấn công mọi quyền của tổ chức. Họ chỉ có thể vượt qua những bước xác minh dựa vào khóa và chứng chỉ bị ảnh hưởng; authorization, trạng thái tài khoản, giới hạn mạng, xác thực bổ sung và kiểm soát nghiệp vụ vẫn có thể ngăn hành động tiếp theo. Tuy nhiên, nếu các hệ thống dựa quá nhiều vào một chứng chỉ như bằng chứng duy nhất, phạm vi thiệt hại có thể lớn.

## Hai dạng xâm phạm cần phân biệt

### Khóa riêng bị sao chép hoặc lộ vật liệu khóa

Đây là trường hợp kẻ tấn công có được bản sao vật liệu khóa riêng hoặc có khả năng sử dụng bản sao ở một môi trường khác. Khóa có thể bị lộ do lưu trữ không an toàn, bản sao lưu, tệp xuất, thiết bị bị mất hoặc quyền truy cập trái phép vào kho khóa.

Khi có bản sao khóa, kẻ tấn công có thể tiếp tục sử dụng khóa ngay cả khi thiết bị ban đầu đã được khôi phục hoặc chủ thể hợp pháp đã đổi PIN. Đổi PIN không làm vô hiệu hóa bản sao khóa riêng đã bị lấy. Cần đánh giá thu hồi chứng chỉ, tạo khóa mới và thay thế mọi nơi sử dụng khóa cũ.

### Thiết bị giữ khóa hoặc đường sử dụng khóa bị chiếm quyền

Trong một số thiết kế, khóa riêng được tạo và giữ trong thẻ thông minh, phần cứng bảo vệ hoặc dịch vụ quản lý khóa với thuộc tính không thể xuất. Điều này giảm nguy cơ sao chép vật liệu khóa nhưng không loại bỏ khả năng lạm dụng.

Nếu kẻ tấn công chiếm quyền điều khiển máy trạm, tài khoản quản trị, middleware hoặc dịch vụ được phép gọi thao tác ký, họ có thể yêu cầu thiết bị thực hiện phép toán thay mình. Khóa vẫn ở trong thiết bị, nhưng danh tính bị sử dụng trái phép. Do đó, “không thể xuất khóa” không đồng nghĩa “không thể bị lạm dụng”.

| Tình huống | Khả năng của kẻ tấn công | Biện pháp trọng tâm |
|---|---|---|
| Bản sao khóa riêng bị lấy | Có thể dùng khóa ở thiết bị/môi trường khác | Thu hồi chứng chỉ, thay khóa, tìm và hủy bản sao trái phép |
| Thẻ hoặc thiết bị bị mất | Có thể tiếp cận vật mang khóa; rủi ro phụ thuộc PIN và kiểm soát thiết bị | Báo mất, khóa/vô hiệu hóa thẻ, đánh giá thu hồi và cấp lại |
| Máy trạm bị chiếm quyền khi thẻ đang mở khóa | Có thể yêu cầu thẻ ký hoặc xác thực mà không xuất khóa | Cô lập endpoint, chặn quyền gọi khóa, điều tra thao tác và phiên |
| Tài khoản quản trị kho khóa bị chiếm | Có thể thay đổi quyền, cấu hình hoặc yêu cầu thao tác khóa | Thu hồi quyền quản trị, kiểm tra audit log, cô lập hệ thống và thay credential |
| Dịch vụ quản lý khóa bị xâm phạm | Có thể ảnh hưởng nhiều khóa hoặc nhiều workload | Xác định phạm vi tenant/namespace, ngừng cấp thao tác, phối hợp ứng phó diện rộng |

## Các con đường dẫn đến lộ hoặc lạm dụng khóa

Khóa riêng có thể bị xâm phạm ở nhiều điểm trong vòng đời. Điều tra cần xem xét cả người, thiết bị, quy trình, kho lưu trữ và dịch vụ quản trị.

| Nhóm nguyên nhân | Ví dụ ở mức khái niệm | Rủi ro chính |
|---|---|---|
| Lưu trữ không an toàn | Khóa được lưu trong tệp hoặc thư mục có quyền truy cập quá rộng | Người không có thẩm quyền đọc và sao chép khóa |
| Bản sao lưu không được bảo vệ | Bản sao khóa tồn tại ở nơi có kiểm soát yếu hoặc không còn owner | Khóa bị lộ ngoài hệ thống chính |
| Thiết bị đầu cuối bị xâm phạm | Mã độc, tài khoản người dùng hoặc quyền quản trị bị chiếm | Kẻ tấn công sử dụng khóa qua ứng dụng hoặc thiết bị |
| Thẻ hoặc thiết bị vật lý bị mất | Vật mang khóa không còn dưới sự kiểm soát của chủ thể | Người khác có thể thử mở khóa hoặc lợi dụng phiên đã mở |
| Quản lý quyền yếu | Quá nhiều người có quyền xuất, khôi phục hoặc yêu cầu ký | Lạm dụng nội bộ hoặc chiếm quyền có phạm vi rộng |
| Quy trình cấp phát sai | Khóa được tạo, bàn giao hoặc liên kết với sai chủ thể | Kẻ tấn công nhận được khóa hợp lệ ngay từ đầu |
| Hạ tầng trung gian bị xâm phạm | Middleware, máy chủ xác thực hoặc dịch vụ quản lý khóa bị kiểm soát | Yêu cầu ký/xác thực trái phép hoặc thay đổi ánh xạ danh tính |
| Chuỗi cung ứng và cấu hình | Thiết bị, phần mềm hoặc cấu hình quản trị bị thay đổi trái phép | Khóa hoặc thao tác khóa bị lộ qua thành phần tin cậy |
| Lừa đảo và thao túng người dùng | Người dùng bị dụ cung cấp PIN, bàn giao thẻ hoặc xác nhận thao tác không mong đợi | Kẻ tấn công có thể sử dụng khóa thông qua người dùng hoặc thiết bị |
| Hủy bỏ không an toàn | Thiết bị hoặc phương tiện lưu trữ cũ chưa được xóa/hủy theo quy trình | Khóa còn sót lại sau khi tài sản được thanh lý |

Một cuộc điều tra không nên mặc định khóa bị lộ từ máy chủ CA. CA thường chỉ có khóa riêng của CA; khóa riêng của chủ thể được tạo và giữ ở nơi khác theo thiết kế. Cần truy vết đúng nơi khóa chủ thể được tạo, lưu, sao lưu, sử dụng và quản trị.

## Dấu hiệu nhận biết khóa bị sử dụng trái phép

Không phải mọi lần sử dụng khóa đều tạo dấu hiệu rõ ràng. Kẻ tấn công có thể dùng khóa trong các giao dịch trông hợp lệ. Vì vậy, phát hiện cần kết hợp log sử dụng khóa, dữ liệu xác thực, trạng thái thiết bị, hoạt động tài khoản và bối cảnh truy cập.

Các dấu hiệu cần xem xét gồm:

- Chữ ký hoặc yêu cầu xác thực xuất hiện ngoài lịch hoạt động thông thường của chủ thể.
- Cùng một danh tính chứng chỉ được sử dụng từ các thiết bị, vùng hoặc vị trí không mong đợi trong khoảng thời gian gần nhau.
- Thao tác ký tăng đột biến hoặc xuất hiện ở dịch vụ chưa từng sử dụng khóa.
- Quyền truy cập kho khóa, thiết bị hoặc tài khoản quản trị thay đổi bất thường.
- Có yêu cầu xuất, sao lưu, khôi phục hoặc thay đổi thuộc tính khóa không được phê duyệt.
- Thẻ được sử dụng sau khi người dùng đã báo mất hoặc tài khoản đã bị vô hiệu hóa.
- Chứng chỉ được sử dụng sau khi owner yêu cầu thu hồi hoặc sau thời điểm sự cố được xác nhận.
- Log xác thực cho thấy danh tính hợp lệ nhưng hành động tiếp theo không phù hợp với vai trò hoặc nghiệp vụ.
- Thiết bị giữ khóa có thay đổi cấu hình, phần mềm hoặc trạng thái bảo vệ ngoài kế hoạch.

Một địa chỉ mạng lạ hoặc một lần xác thực ngoài giờ không đủ để kết luận khóa đã bị đánh cắp. Có thể có proxy, roaming, tác vụ tự động hoặc thay đổi vận hành hợp lệ. Cần đối chiếu với owner, lịch thay đổi, nguồn danh tính và bằng chứng độc lập trước khi kết luận.

### Nhật ký cần có để điều tra

Tùy hệ thống, log có thể ghi nhận:

- Định danh khóa và chứng chỉ, chẳng hạn fingerprint, serial, issuer và mục đích.
- Danh tính người hoặc dịch vụ yêu cầu thao tác khóa.
- Thiết bị, dịch vụ, tenant hoặc môi trường thực hiện thao tác.
- Loại thao tác: tạo, ký, xác thực, khôi phục, thay đổi quyền hoặc hủy.
- Thời điểm, kết quả, lý do từ chối và mã tương quan giao dịch.
- Thay đổi cấu hình, quyền truy cập, firmware hoặc phần mềm có liên quan.
- Sự kiện phát hành, gia hạn, thu hồi và triển khai chứng chỉ.

Không ghi khóa riêng, PIN, bí mật phiên hoặc dữ liệu xác thực có thể tái sử dụng vào log. Nhật ký phải được bảo vệ khỏi sửa/xóa trái phép và có đồng bộ thời gian để phục vụ dựng lại dòng sự kiện.

## Biện pháp phòng ngừa ở cấp khóa

### Tạo và lưu khóa trong môi trường được bảo vệ

Khi phù hợp với mục đích và mức rủi ro, nên tạo khóa trong thẻ thông minh, phần cứng bảo vệ hoặc dịch vụ quản lý khóa được kiểm soát để giảm việc vật liệu khóa xuất hiện dưới dạng tệp thông thường. Cấu hình không thể xuất (non-exportable) giúp giảm khả năng sao chép nhưng cần được kết hợp với bảo vệ quyền gọi khóa.

Các nguyên tắc:

- Dùng nguồn ngẫu nhiên và quy trình tạo khóa đáp ứng chính sách mật mã.
- Tách khóa theo chủ thể, dịch vụ và mục đích khi cần giảm phạm vi ảnh hưởng.
- Giới hạn thao tác được phép của từng khóa, chẳng hạn chỉ ký xác thực hoặc chỉ ký tài liệu.
- Hạn chế quyền đọc, xuất, sao lưu, khôi phục và xóa khóa.
- Bảo vệ bản sao lưu nếu chính sách cho phép; kiểm tra tính toàn vẹn và quyền khôi phục.
- Xóa hoặc hủy khóa khi hết vòng đời theo quy trình được phê duyệt.

Khóa ký xác thực, khóa mã hóa dữ liệu và khóa CA có yêu cầu vòng đời khác nhau. Không nên áp dụng cùng một chính sách sao lưu hoặc chia sẻ khóa cho tất cả loại khóa.

### Giới hạn quyền sử dụng khóa

Không chỉ giới hạn ai có thể đọc vật liệu khóa; cần giới hạn ai có thể yêu cầu thiết bị sử dụng khóa. Một khóa không thể xuất vẫn có thể bị lạm dụng nếu bất kỳ tiến trình nào trên thiết bị đều có thể yêu cầu ký.

Kiểm soát nên bao gồm:

- Xác thực mạnh người và dịch vụ được phép gọi thao tác khóa.
- Phân tách quyền quản trị thiết bị khỏi quyền sử dụng khóa.
- Chỉ cho phép các thao tác phù hợp với Key Usage, EKU và mục đích đã phê duyệt.
- Giới hạn phạm vi dịch vụ, tenant, dữ liệu hoặc loại giao dịch mà khóa được dùng để xác thực.
- Yêu cầu phê duyệt bổ sung cho thao tác rủi ro cao hoặc thay đổi quyền.
- Theo dõi tần suất và bối cảnh sử dụng, cảnh báo các hành vi bất thường.
- Rà soát quyền định kỳ và thu hồi quyền của người/ứng dụng không còn trách nhiệm.

### Bảo vệ endpoint và đường sử dụng khóa

Máy trạm, thiết bị đầu cuối và thành phần trung gian có thể nhìn thấy yêu cầu ký, dữ liệu cần ký hoặc trạng thái mở khóa. Cần bảo vệ chúng bằng kiểm soát truy cập, cập nhật an toàn, giám sát và phân tách nhiệm vụ. Với thao tác nhạy cảm, giao diện cần giúp người dùng nhận biết nội dung hoặc ngữ cảnh đang được xác nhận.

Không nên cho phép ứng dụng tự động yêu cầu thẻ ký một nội dung mà người dùng tưởng là thao tác khác. Đối với chữ ký giao dịch, phải ràng buộc chữ ký với nội dung cụ thể và có xác nhận ý định thích hợp. Với xác thực mạng, thử thách cần mới, gắn với phiên và có thời hạn để tránh phát lại.

## Phòng vệ ở cấp PKI và relying party

Ngay cả khi khóa bị lộ, các lớp kiểm soát bổ sung có thể giảm khả năng kẻ tấn công sử dụng danh tính để gây thiệt hại.

- Chỉ tin CA và trust anchor cần thiết; giới hạn phạm vi phát hành của CA trung gian.
- Kiểm tra chuỗi chứng chỉ, thời hạn, SAN, Key Usage, EKU và chính sách chứng chỉ.
- Kiểm tra trạng thái thu hồi bằng CRL, OCSP hoặc cơ chế được chính sách quy định.
- Ánh xạ chứng chỉ sang principal duy nhất; kiểm tra trạng thái tài khoản và quyền hiện hành.
- Áp dụng authorization theo hành động, tài nguyên, tenant và ngữ cảnh.
- Dùng challenge-response mới, nonce và transcript binding theo giao thức để chống phát lại hoặc thay thế thông điệp.
- Giới hạn thời gian phiên, token và credential phát sinh từ danh tính.
- Theo dõi việc sử dụng cùng chứng chỉ ở nhiều điểm hoặc bối cảnh bất thường.

Một chứng chỉ hợp lệ không tự cấp quyền truy cập mọi dịch vụ. Nếu relying party chỉ kiểm tra chữ ký mà không xác minh tên, mục đích, trạng thái và quyền, kẻ tấn công có thể khai thác khóa bị lộ để vượt qua nhiều lớp kiểm soát.

## Xử lý sự cố khi nghi khóa riêng bị đánh cắp

Khi có dấu hiệu khóa bị lộ hoặc bị lạm dụng, tổ chức cần hành động theo quy trình ứng phó sự cố. Mục tiêu là ngăn tiếp tục sử dụng trái phép, xác định phạm vi, bảo toàn bằng chứng, thu hồi tin cậy và khôi phục bằng khóa mới.

```mermaid
flowchart TD
    A[Phát hiện dấu hiệu bất thường] --> B[Xác định khóa, chứng chỉ, owner và phụ thuộc]
    B --> C[Bảo toàn log và bằng chứng]
    C --> D[Khoanh vùng thiết bị, tài khoản và quyền sử dụng khóa]
    D --> E{Có nguy cơ khóa bị lạm dụng?}
    E -- Có hoặc chưa thể loại trừ --> F[Phối hợp CA và relying party để thu hồi theo chính sách]
    E -- Đã loại trừ có bằng chứng --> G[Tiếp tục giám sát và xử lý nguyên nhân]
    F --> H[Tạo khóa mới và cấp chứng chỉ thay thế]
    H --> I[Triển khai và xác minh mọi điểm sử dụng]
    I --> J[Rà soát phiên, token, chữ ký và quyền liên quan]
    J --> K[Theo dõi tăng cường và đóng sự cố]
```

### 1. Tiếp nhận và phân loại

Ghi nhận thời điểm phát hiện, nguồn báo cáo, danh tính bị ảnh hưởng, loại khóa, mục đích và mức độ quan trọng. Xác định sự cố là mất phương tiện, nghi lộ bản sao, thiết bị bị chiếm quyền hay hành vi ký/xác thực trái phép. Không kết luận chỉ từ một cảnh báo đơn lẻ; nhưng khi không thể loại trừ nguy cơ nghiêm trọng, áp dụng biện pháp phòng ngừa theo chính sách trong lúc điều tra.

### 2. Xác định phạm vi ảnh hưởng

Tìm mọi chứng chỉ gắn với khóa, các endpoint và dịch vụ sử dụng, tài khoản/role được ánh xạ, đối tác và hệ thống có trust vào chứng chỉ. Với khóa được dùng ở nhiều môi trường, cần kiểm tra tất cả môi trường chứ không chỉ nơi phát hiện sự cố. Với khóa CA, xác định các chứng chỉ cấp dưới và đường dẫn tin cậy liên quan.

### 3. Khoanh vùng và ngăn sử dụng tiếp

Tùy mức rủi ro, có thể cô lập thiết bị, vô hiệu hóa tài khoản gọi khóa, thu hồi quyền quản trị, chặn yêu cầu ký hoặc tạm dừng dịch vụ liên quan. Cần ghi lại hành động đã thực hiện và phối hợp với owner để cân bằng ngăn giả mạo với duy trì dịch vụ. Nếu khóa vẫn nằm trong phần cứng nhưng thiết bị bị kiểm soát, phải ngăn đường gọi khóa chứ không chỉ tìm cách xuất khóa.

### 4. Thu hồi chứng chỉ và cập nhật trạng thái

Nếu khóa có thể đã bị lộ hoặc bị dùng trái phép, phối hợp CA để thu hồi chứng chỉ theo chính sách. Xác minh CRL/OCSP được cập nhật và các verifier quan trọng đã nhận trạng thái mới. Tính đến cache, độ trễ phân phối, kết nối dài hạn và phiên đã được xác thực trước đó.

Thu hồi chứng chỉ không xóa được bản sao khóa riêng mà kẻ tấn công đã lấy. Nó chỉ giúp relying party biết chứng chỉ không còn được chấp nhận theo cơ chế trạng thái mà họ kiểm tra. Cần thay khóa và loại bỏ mọi cấu hình hoặc bản sao cũ khỏi các vị trí được quản lý.

### 5. Tạo khóa mới và cấp chứng chỉ thay thế

Tạo cặp khóa mới trong môi trường đã được khôi phục và kiểm soát. Không tái sử dụng khóa bị nghi xâm phạm. Xác minh lại danh tính, quyền yêu cầu, mục đích, SAN/Subject, Key Usage, EKU và chính sách trước khi CA phát hành. Phân phối chứng chỉ mới qua kênh được bảo vệ và giới hạn quyền triển khai.

### 6. Xác minh và khôi phục

Kiểm tra từng endpoint và relying party rằng chứng chỉ mới được trình bày, chuỗi hợp lệ và quyền hoạt động đúng. Xác nhận chứng chỉ cũ không còn được chấp nhận hoặc sử dụng ở những nơi thuộc phạm vi. Rà soát phiên, token, giao dịch và chữ ký được tạo trong khoảng thời gian nghi vấn. Tăng cường giám sát sau khi khôi phục và cập nhật danh mục khóa/chứng chỉ cùng hồ sơ sự cố.

## Ảnh hưởng đến chữ ký số và dữ liệu đã ký

Nếu khóa ký bị đánh cắp, kẻ tấn công có thể tạo chữ ký mới trông hợp lệ theo khóa công khai trong chứng chỉ. Điều này có thể ảnh hưởng đến tài liệu, giao dịch, bản phát hành hoặc thông điệp đã ký. Cần phân biệt thời điểm chữ ký được tạo, thời điểm khóa có thể bị xâm phạm, trạng thái chứng chỉ và bằng chứng thời gian đáng tin cậy.

Một chữ ký được tạo trước khi khóa bị xâm phạm không tự động trở nên vô hiệu chỉ vì chứng chỉ sau đó bị thu hồi. Việc đánh giá phụ thuộc vào bằng chứng về thời điểm ký, chính sách, loại chữ ký, timestamp đáng tin cậy, trạng thái chứng chỉ tại thời điểm liên quan và quy định áp dụng. Ngược lại, chữ ký không có bằng chứng thời gian đáng tin cậy có thể khó xác định liệu nó được tạo trước hay sau khi khóa bị lộ.

Tổ chức cần có quy trình:

- Xác định những tài liệu, giao dịch hoặc bản phát hành đã được ký bằng khóa bị ảnh hưởng.
- Đối chiếu thời điểm ký với dòng thời gian sự cố và nguồn timestamp đáng tin cậy nếu có.
- Xác định chữ ký nào cần kiểm tra lại, đánh dấu nghi vấn hoặc thông báo cho bên nhận.
- Không xóa hoặc thay đổi bằng chứng chữ ký gốc trong quá trình điều tra.
- Cấp chứng chỉ và khóa mới cho các lần ký tiếp theo.

Với xác thực TLS, việc khóa riêng chứng chỉ bị lộ không đồng nghĩa mọi lưu lượng đã ghi trước đó đều giải mã được. Nếu các phiên dùng thỏa thuận khóa ephemeral có forward secrecy và bí mật tạm thời đã được bảo vệ, khóa chứng chỉ bị lộ về sau thường không đủ để khôi phục bí mật phiên cũ. Tuy nhiên, kẻ tấn công có thể dùng khóa bị lộ để mạo danh trong các kết nối mới cho đến khi chứng chỉ bị từ chối và các điểm tin cậy cập nhật. Forward secrecy không bảo vệ endpoint hoặc traffic key đã bị lấy trực tiếp.

## Quản lý sao lưu và hủy khóa

Sao lưu khóa riêng có thể cần thiết với một số mục đích, đặc biệt khi mất khóa sẽ làm dữ liệu không thể khôi phục. Tuy nhiên, bản sao lưu tạo thêm nơi mà kẻ tấn công có thể tìm thấy khóa. Chính sách phải phân biệt khóa xác thực, khóa ký và khóa mã hóa dữ liệu.

Nếu cho phép sao lưu:

- Chỉ sao lưu loại khóa được chính sách cho phép và có lý do nghiệp vụ rõ ràng.
- Mã hóa bản sao và giới hạn quyền truy cập độc lập với hệ thống chính.
- Yêu cầu phê duyệt phù hợp cho thao tác xuất hoặc khôi phục.
- Ghi nhật ký người thực hiện, thời điểm, mục đích và kết quả.
- Kiểm tra định kỳ khả năng khôi phục và tính toàn vẹn của bản sao.
- Có quy trình hủy bản sao khi hết hạn hoặc khi khóa bị thu hồi vì xâm phạm.
- Bảo đảm phương tiện lưu trữ cũ được xử lý an toàn khi thanh lý.

Không nên tạo bản sao lưu bí mật cho khóa xác thực nếu chính sách yêu cầu khóa chỉ tồn tại trong thiết bị không thể xuất. Khi cần thay thẻ hoặc thiết bị, có thể tạo khóa mới và cấp chứng chỉ mới thay vì sao chép khóa cũ. Với khóa mã hóa dữ liệu cần khôi phục, quy trình lưu trữ phải bảo đảm khả năng phục hồi mà không làm lộ khóa cho người không có thẩm quyền.

## Phân tách trách nhiệm và kiểm soát nội bộ

Một người hoặc một tài khoản không nên có khả năng tự tạo khóa, tự phê duyệt cấp phát, tự thay đổi quyền, tự xuất bản sao và tự xóa log nếu mức rủi ro yêu cầu phân tách nhiệm vụ. Kiểm soát nội bộ có thể bao gồm:

- Người yêu cầu khác người phê duyệt đối với khóa hoặc chứng chỉ có quyền cao.
- Quyền quản trị kho khóa tách khỏi quyền yêu cầu thao tác ký.
- Quy trình nhiều người phê duyệt cho sao lưu, khôi phục hoặc thay đổi khóa quan trọng.
- Rà soát định kỳ tài khoản dịch vụ và quyền truy cập thiết bị.
- Giám sát độc lập log sử dụng khóa và thay đổi cấu hình.
- Kiểm toán quy trình phát hành, bàn giao, gia hạn, thu hồi và hủy khóa.
- Cập nhật owner khi nhân sự hoặc dịch vụ chuyển nhóm.

Phân tách nhiệm vụ cần có bằng chứng kỹ thuật. Một quy định yêu cầu hai người phê duyệt sẽ không hiệu quả nếu cùng một tài khoản có thể tự phê duyệt cả hai bước hoặc log có thể bị sửa bởi người vận hành.

## Các lỗi phòng vệ thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ bảo vệ chứng chỉ công khai, bỏ qua khóa riêng | Kẻ tấn công có thể dùng khóa thật để giả mạo | Bảo vệ vật liệu khóa, quyền sử dụng và nơi lưu trữ |
| Cho rằng non-exportable đồng nghĩa không thể lạm dụng | Kẻ tấn công có thể gọi thiết bị ký qua endpoint bị chiếm | Bảo vệ thiết bị, middleware và quyền gọi thao tác khóa |
| Dùng chung khóa cho nhiều người hoặc dịch vụ | Khó xác định phạm vi và cô lập sự cố | Tách khóa theo principal, dịch vụ và mục đích |
| Đổi PIN nhưng không thay khóa đã lộ | Bản sao khóa vẫn có thể được dùng | Thu hồi chứng chỉ và tạo khóa mới |
| Thu hồi chứng chỉ nhưng không cập nhật verifier | Một số hệ thống vẫn chấp nhận trạng thái cũ | Theo dõi CRL/OCSP, cache và xác nhận các relying party |
| Chỉ điều tra máy chủ CA | Bỏ sót nơi khóa chủ thể được tạo, lưu và sử dụng | Truy vết toàn bộ vòng đời khóa và các thiết bị phụ thuộc |
| Không theo dõi thao tác ký | Không phát hiện sớm hành vi sử dụng bất thường | Ghi log có kiểm soát và phân tích hành vi |
| Giữ bản sao lưu vô thời hạn | Mở rộng số nơi có thể bị lộ khóa | Giới hạn thời hạn, quyền truy cập và hủy bản sao |
| Coi mọi chữ ký cũ đều vô hiệu sau thu hồi | Đánh giá sai tài liệu/giao dịch hợp lệ trước sự cố | Đánh giá thời điểm ký, timestamp và bằng chứng theo chính sách |
| Không xử lý phiên và token | Quyền đã cấp có thể tiếp tục được sử dụng | Thu hồi phiên/token và rà soát quyền phát sinh |
| Không xác định owner khóa | Cảnh báo và quyết định thu hồi bị chậm | Gắn owner chính, nhóm hỗ trợ và người dự phòng |

## Kiểm thử và tiêu chí review

Một thiết kế bảo vệ khóa cần được kiểm tra cả khả năng chống sao chép và khả năng ngăn lạm dụng thao tác khóa. Các trường hợp kiểm thử nên gồm:

1. **Quyền truy cập trái phép:** người hoặc tiến trình không được cấp quyền không thể đọc, xuất, khôi phục hoặc yêu cầu sử dụng khóa.
2. **Thiết bị không thể xuất khóa:** xác minh thuộc tính bảo vệ và kiểm tra quyền gọi thao tác vẫn bị giới hạn.
3. **Endpoint bị xâm phạm:** xác định khả năng cô lập thiết bị, chặn yêu cầu ký và bảo toàn bằng chứng.
4. **Mất thẻ hoặc thiết bị:** kiểm tra thời gian báo cáo, vô hiệu hóa, thu hồi và cấp lại.
5. **Bản sao lưu:** xác minh chỉ người có thẩm quyền mới khôi phục được và việc khôi phục được ghi nhận.
6. **Sử dụng bất thường:** phát hiện cùng chứng chỉ được sử dụng ở bối cảnh không mong đợi hoặc thao tác ký tăng đột biến.
7. **Thu hồi:** xác minh các verifier cập nhật CRL/OCSP và từ chối chứng chỉ sau giới hạn độ trễ chính sách.
8. **Thay khóa:** xác nhận khóa mới được tạo an toàn, chứng chỉ mới đúng định danh và mọi endpoint đã chuyển đổi.
9. **Chữ ký trong thời gian nghi vấn:** kiểm tra quy trình rà soát timestamp, chữ ký và giao dịch bị ảnh hưởng.
10. **Phiên/token:** xác minh phiên và token được xử lý theo chính sách sau khi khóa hoặc tài khoản bị xâm phạm.
11. **Phân tách nhiệm vụ:** người yêu cầu không thể tự phê duyệt hoặc tự xóa bằng chứng về thao tác khóa quan trọng.
12. **Hủy khóa:** xác minh khóa và bản sao không còn được sử dụng sau khi hết vòng đời hoặc bị thu hồi.

Khi review, cần trả lời được: khóa được tạo ở đâu, ai có thể sử dụng, ai có thể thay đổi quyền, khóa có xuất được không, bản sao ở đâu, thao tác khóa được ghi nhận thế nào, chứng chỉ nào phụ thuộc và relying party cập nhật thu hồi trong bao lâu. Một thiết kế tốt phải có khả năng ngăn ngừa, phát hiện, khoanh vùng và khôi phục; chỉ tuyên bố dùng phần cứng bảo vệ khóa là chưa đủ.

## Kết luận

Đánh cắp khóa riêng cho phép kẻ tấn công tạo bằng chứng mật mã dưới danh tính của chủ thể hợp lệ. Rủi ro cũng tồn tại khi khóa không thể xuất nhưng thiết bị hoặc đường sử dụng khóa bị chiếm quyền. Phòng vệ cần bảo vệ vật liệu khóa, giới hạn quyền gọi thao tác, bảo vệ endpoint và bản sao lưu, theo dõi hành vi sử dụng, xác minh chứng chỉ và áp dụng authorization riêng. Khi nghi xâm phạm, cần xác định phạm vi, bảo toàn bằng chứng, khoanh vùng, thu hồi chứng chỉ theo chính sách, cập nhật relying party, tạo khóa mới và rà soát phiên, token cùng chữ ký liên quan. Khôi phục chỉ hoàn tất khi mọi điểm sử dụng đã chuyển sang khóa mới và không còn chấp nhận credential bị ảnh hưởng theo chính sách.
