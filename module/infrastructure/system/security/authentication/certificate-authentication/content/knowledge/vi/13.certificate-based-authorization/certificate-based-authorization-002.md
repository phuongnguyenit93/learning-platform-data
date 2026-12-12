# Thay đổi vai trò và vô hiệu hóa tài khoản độc lập với thu hồi chứng chỉ

Xác thực bằng chứng chỉ số và phân quyền tài khoản giải quyết hai câu hỏi khác nhau. Chứng chỉ cùng bằng chứng sở hữu khóa giúp xác minh một kết nối hoặc chủ thể có danh tính được chứng thực. Vai trò và trạng thái tài khoản quyết định chủ thể đó hiện được phép thực hiện hành động nào. Vì vậy, khi một nhân viên đổi nhóm, một workload mất quyền truy cập hoặc một tài khoản bị vô hiệu hóa, tổ chức cần cập nhật quyền ở hệ thống phân quyền ngay cả khi chứng chỉ vẫn còn hiệu lực.

Thu hồi chứng chỉ là một hành động PKI làm cho chứng chỉ không còn được chấp nhận theo cơ chế trạng thái và chính sách của relying party. Vô hiệu hóa tài khoản là một quyết định quản trị danh tính hoặc ứng dụng ngăn principal tiếp tục sử dụng quyền. Hai hành động có thể cùng cần thiết trong một sự cố, nhưng chúng không đồng nghĩa và không thay thế cho nhau.

Bài học tập trung vào quản trị danh tính, chứng chỉ và phân quyền ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## Phân biệt xác thực, tài khoản, vai trò và chứng chỉ

Một hệ thống xác thực bằng chứng chỉ thường có nhiều lớp thông tin:

- **Chứng chỉ số:** liên kết khóa công khai với một định danh theo chính sách của CA.
- **Bằng chứng sở hữu khóa:** cho thấy đầu kết nối có thể sử dụng khóa riêng tương ứng.
- **Principal:** danh tính chuẩn mà hệ thống ánh xạ từ chứng chỉ hoặc từ nguồn danh tính tin cậy.
- **Tài khoản:** bản ghi quản trị cho người dùng, dịch vụ, thiết bị hoặc workload; có thể có trạng thái hoạt động, tạm khóa, hết hạn hoặc bị vô hiệu hóa.
- **Vai trò:** tập hợp quyền được gán cho principal trong một phạm vi nghiệp vụ hoặc tài nguyên.
- **Phiên và token:** trạng thái xác thực hoặc thông tin ủy quyền được cấp sau khi đăng nhập; có vòng đời riêng.

| Thành phần | Câu hỏi được trả lời | Ví dụ thay đổi |
|---|---|---|
| Chứng chỉ và khóa | Danh tính nào được CA chứng thực và đầu kết nối có khóa tương ứng không? | Gia hạn, thay khóa, thu hồi chứng chỉ |
| Tài khoản | Principal có đang được phép sử dụng hệ thống không? | Vô hiệu hóa tài khoản khi nhân sự nghỉ việc |
| Vai trò | Principal được thực hiện hành động nào? | Bỏ vai trò quản trị, chuyển sang vai trò chỉ đọc |
| Phiên/token | Quyền đã được cấp trước đó còn được sử dụng đến khi nào? | Thu hồi phiên, token hoặc yêu cầu xác thực lại |
| Authorization policy | Hành động cụ thể có được phép trong ngữ cảnh hiện tại không? | Cập nhật chính sách cho tài nguyên hoặc tenant |

Chứng chỉ hợp lệ không chứng minh tài khoản còn hoạt động. Tài khoản đang hoạt động cũng không có nghĩa mọi chứng chỉ từng gắn với tài khoản đều hợp lệ. Một principal có thể xác thực thành công ở tầng TLS nhưng bị từ chối ở tầng ứng dụng vì tài khoản đã bị vô hiệu hóa hoặc vai trò không còn quyền thực hiện hành động.

## Vì sao thay đổi vai trò không nhất thiết cần thu hồi chứng chỉ?

Trong một thiết kế phân tách tốt, chứng chỉ xác nhận danh tính ổn định của người dùng, thiết bị hoặc workload; quyền được tra cứu từ hệ thống quản lý danh tính và chính sách phân quyền. Khi người dùng chuyển từ nhóm vận hành sang nhóm kiểm toán, danh tính vẫn là cùng một người và khóa riêng vẫn có thể thuộc quyền kiểm soát hợp lệ. Điều cần thay đổi là vai trò và quyền của principal.

Ví dụ, một nhân viên có chứng chỉ máy khách để xác thực với cổng nội bộ. Nhân viên chuyển từ vai trò quản trị hệ thống sang vai trò kiểm toán chỉ đọc. CA không nhất thiết phải thu hồi chứng chỉ chỉ vì thay đổi vai trò. Hệ thống danh tính cần gỡ quyền quản trị, gán vai trò kiểm toán, cập nhật các phiên/token có quyền cũ và kiểm tra những yêu cầu tiếp theo theo chính sách mới.

Việc thu hồi chứng chỉ chỉ vì mọi thay đổi vai trò có thể gây gián đoạn không cần thiết, làm tăng khối lượng cấp phát và khiến chứng chỉ bị dùng như một cơ chế quản lý quyền nghiệp vụ. Tuy nhiên, nếu chứng chỉ chứa thuộc tính vai trò hoặc quyền được relying party tin trực tiếp, thay đổi vai trò có thể khiến nội dung chứng chỉ không còn đúng. Khi đó, cần cấp lại chứng chỉ với thuộc tính mới và thu hồi chứng chỉ cũ theo chính sách.

### Khi nào cần cập nhật quyền, khi nào cần thu hồi chứng chỉ?

| Sự kiện | Hành động chính | Có cần thu hồi chứng chỉ không? |
|---|---|---|
| Người dùng đổi phòng ban, danh tính không đổi | Cập nhật nhóm và vai trò; rà soát quyền kế thừa | Thường không, nếu chứng chỉ chỉ xác nhận danh tính và vẫn hợp lệ |
| Người dùng mất quyền quản trị nhưng vẫn được dùng dịch vụ khác | Gỡ quyền quản trị, giữ quyền còn được phê duyệt | Thường không |
| Tài khoản bị vô hiệu hóa do nghỉ việc | Vô hiệu hóa principal, thu hồi phiên/token và chặn đăng nhập | Tùy chính sách; không tự động cần thu hồi nếu chứng chỉ không bị xâm phạm và không mang quyền độc lập |
| Khóa riêng bị lộ hoặc thiết bị giữ khóa bị xâm phạm | Thu hồi chứng chỉ, thay khóa, cập nhật trạng thái và xử lý phiên | Có, theo chính sách sự cố |
| Chứng chỉ chứa vai trò đã thay đổi | Cấp chứng chỉ mới với thuộc tính đúng; cập nhật relying party | Thường cần thay thế và thu hồi chứng chỉ cũ nếu thuộc tính cũ không còn được phép |
| Chủ thể hoặc định danh trong chứng chỉ không còn thuộc quyền quản lý | Thu hồi hoặc ngừng tin cậy theo chính sách; cập nhật danh tính | Thường cần |
| Tài khoản bị khóa tạm thời do điều tra | Chặn quyền tài khoản và phiên theo phạm vi | Chỉ thu hồi nếu có căn cứ về khóa/chứng chỉ hoặc chính sách yêu cầu |

Quyết định cần dựa trên mục đích chứng chỉ, cách ánh xạ principal, việc chứng chỉ có mang thuộc tính quyền hay không và lý do thay đổi. Không nên suy ra rằng đổi vai trò luôn đòi hỏi cấp chứng chỉ mới, hoặc rằng chứng chỉ chưa bị thu hồi thì tài khoản vẫn được phép truy cập.

## Vô hiệu hóa tài khoản độc lập với trạng thái PKI

Vô hiệu hóa tài khoản là thay đổi ở nguồn quản lý danh tính hoặc hệ thống ứng dụng. Sau khi principal bị vô hiệu hóa, hệ thống cần từ chối các yêu cầu mới dựa trên principal đó, kể cả khi TLS handshake đã xác minh chứng chỉ thành công.

Quy trình vô hiệu hóa thường cần:

1. Xác định principal và các bí danh/tài khoản liên kết.
2. Đặt trạng thái tài khoản thành disabled, suspended hoặc trạng thái tương đương theo chính sách.
3. Gỡ hoặc vô hiệu hóa vai trò, nhóm, quyền trực tiếp và quyền được kế thừa.
4. Thu hồi phiên, refresh token, access token hoặc credential ứng dụng khi cơ chế hỗ trợ và mức rủi ro yêu cầu.
5. Chặn các lần xác thực hoặc ủy quyền mới tại mọi dịch vụ thuộc phạm vi.
6. Rà soát kết nối dài hạn, tác vụ nền và quyền được cấp cho bên thứ ba.
7. Ghi nhận người phê duyệt, lý do, thời điểm có hiệu lực và các hệ thống đã áp dụng.

Đối với tài khoản người dùng, nguồn nhân sự hoặc hệ thống quản lý danh tính có thể phát tín hiệu nghỉ việc, nghỉ hợp đồng hoặc tạm đình chỉ. Đối với workload, sự kiện có thể là dịch vụ bị xóa, môi trường ngừng hoạt động hoặc quyền triển khai bị thu hồi. Quy trình phải liên kết sự kiện nguồn với các hệ thống phân quyền để tránh tài khoản cũ vẫn còn hoạt động ở một dịch vụ ít được quản lý.

### Chặn truy cập mới và xử lý quyền đã cấp

Việc đặt trạng thái tài khoản thành disabled thường chỉ ảnh hưởng đến các quyết định được kiểm tra sau khi trạng thái đã cập nhật. Một access token đã phát hành, một kết nối TLS dài hạn hoặc một phiên ứng dụng đang mở có thể tiếp tục hoạt động nếu hệ thống không kiểm tra lại trạng thái hoặc không có cơ chế thu hồi.

Do đó, cần phân biệt:

- **Chặn yêu cầu mới:** authorization kiểm tra trạng thái tài khoản tại thời điểm yêu cầu và từ chối principal đã bị vô hiệu hóa.
- **Thu hồi phiên/token:** làm cho thông tin xác thực đã cấp trước đó không còn được chấp nhận theo cơ chế của hệ thống.
- **Chấm dứt kết nối:** đóng kết nối dài hạn hoặc yêu cầu bắt tay/xác thực lại khi chính sách yêu cầu.
- **Thu hồi chứng chỉ:** cập nhật trạng thái PKI để các verifier không tiếp tục chấp nhận chứng chỉ.

Các hành động này có thể cần phối hợp trong sự cố nghiêm trọng, nhưng mỗi hành động tác động đến một lớp khác nhau. Vô hiệu hóa tài khoản mà không xử lý token dài hạn có thể để lại quyền cũ; thu hồi chứng chỉ mà không gỡ vai trò có thể không ngăn được một token đã phát hành; đóng kết nối mà không sửa chính sách có thể cho phép principal đăng nhập lại.

## Thay đổi vai trò an toàn

Thay đổi vai trò nên được thực hiện như một thay đổi quyền có kiểm soát. Trước khi áp dụng, hệ thống cần xác định quyền hiện tại, quyền mới, phạm vi tài nguyên và các quyền được kế thừa từ nhóm hoặc quan hệ khác.

Một quy trình tham khảo:

1. Nhận yêu cầu thay đổi từ nguồn có thẩm quyền và xác minh người phê duyệt.
2. Xác định principal chính xác, tránh nhầm tài khoản trùng tên hoặc nhiều tenant.
3. Tính tập quyền hiện tại, gồm quyền trực tiếp, vai trò, nhóm và quyền kế thừa.
4. Gỡ các vai trò và quyền không còn phù hợp.
5. Gán vai trò mới theo nguyên tắc quyền tối thiểu và phân tách nhiệm vụ.
6. Làm mới hoặc thu hồi phiên/token có thể chứa quyền cũ.
7. Kiểm thử hành động được phép và hành động phải bị từ chối.
8. Ghi nhận thay đổi, người phê duyệt, thời điểm hiệu lực và kết quả kiểm tra.

Nếu thay đổi vai trò từ quyền cao xuống quyền thấp, cần chú ý quyền đã được cache hoặc nhúng trong token. Nếu thay đổi từ quyền thấp lên quyền cao, cần xác minh phê duyệt và có thể yêu cầu xác thực tăng cường trước khi quyền mới có hiệu lực. Không nên cho phép một phiên cũ tự động giữ quyền cao sau khi vai trò đã bị gỡ.

### Quyền trực tiếp, quyền kế thừa và vai trò xung đột

Một principal có thể nhận quyền từ nhiều nguồn: gán trực tiếp, nhóm, vai trò tổ chức, vai trò theo dự án hoặc quyền tạm thời. Chỉ gỡ một vai trò có thể không loại bỏ quyền nếu quyền đó vẫn được kế thừa từ nhóm khác.

Hệ thống cần có cách tính quyền hiệu lực và hiển thị nguồn gốc quyền. Khi thay đổi vai trò, kiểm tra cả:

- Các nhóm và vai trò đang gán trực tiếp.
- Vai trò kế thừa qua đơn vị hoặc nhóm lồng nhau.
- Quyền tạm thời, quyền khẩn cấp và quyền được ủy quyền.
- Quyền trong từng tenant, dự án hoặc môi trường.
- Các tài khoản phụ, API credential và workload được quản lý bởi cùng chủ thể.
- Quy tắc phân tách nhiệm vụ có thể bị vi phạm khi kết hợp vai trò.

Nếu hệ thống không thể chứng minh một quyền đã bị gỡ khỏi mọi nguồn, không nên coi thay đổi là hoàn tất. Có thể cần kiểm tra quyền hiệu lực ở tầng authorization thay vì chỉ xem danh sách vai trò trong hồ sơ người dùng.

## Thiết kế authorization không phụ thuộc vào vòng đời chứng chỉ

Một thiết kế linh hoạt thường dùng chứng chỉ để xác thực danh tính kết nối và dùng chính sách bên ngoài chứng chỉ để quyết định quyền. Principal được ánh xạ từ SAN hoặc định danh được xác minh; hệ thống tra cứu trạng thái tài khoản và quyền hiện hành trước khi cho phép hành động.

```mermaid
flowchart TD
    A[Client gửi chứng chỉ] --> B[Kiểm tra chuỗi, tên, thời hạn và trạng thái]
    B --> C[Kiểm tra bằng chứng sở hữu khóa]
    C --> D[Ánh xạ sang principal]
    D --> E[Tra cứu trạng thái tài khoản]
    E --> F{Tài khoản đang hoạt động?}
    F -- Không --> X[Từ chối]
    F -- Có --> G[Đọc vai trò và quyền hiệu lực]
    G --> H{Hành động nằm trong quyền?}
    H -- Không --> X
    H -- Có --> I[Cho phép yêu cầu]
```

Trong mô hình này, thay đổi vai trò có thể có hiệu lực ở lần kiểm tra authorization tiếp theo mà không cần thay chứng chỉ. Thời gian để thay đổi có hiệu lực phụ thuộc cache, token, phiên và tần suất tra cứu trạng thái. Cần xác định giới hạn độ trễ mà chính sách chấp nhận.

### Vai trò có nằm trong chứng chỉ không?

Một số hệ thống đưa thuộc tính nhóm, vai trò hoặc quyền vào chứng chỉ dưới dạng extension hoặc thuộc tính định danh. Cách này có thể hữu ích cho một số mô hình nhưng tạo ra sự ràng buộc giữa vòng đời chứng chỉ và vòng đời quyền.

Nếu relying party tin trực tiếp vai trò được nhúng trong chứng chỉ, thay đổi vai trò làm dữ liệu trong chứng chỉ cũ không còn phản ánh trạng thái hiện tại. Các lựa chọn thiết kế gồm:

- Cấp chứng chỉ mới khi vai trò thay đổi và thu hồi chứng chỉ cũ nếu cần ngăn sử dụng thuộc tính cũ.
- Giữ chứng chỉ chỉ xác nhận danh tính, tra cứu vai trò động từ nguồn authorization có thẩm quyền.
- Dùng thuộc tính chứng chỉ như tín hiệu bổ trợ, đồng thời kiểm tra trạng thái quyền hiện tại trước hành động nhạy cảm.

Không nên vừa nhúng quyền dài hạn trong chứng chỉ vừa giả định quyền có thể thay đổi tức thời mà không có cơ chế cập nhật. Nếu dùng thuộc tính trong chứng chỉ, phải xác định thời hạn ngắn, quy trình cấp lại, trạng thái thu hồi và cách xử lý các phiên/token đã nhận thuộc tính cũ.

## Cache, token và độ trễ khi thay đổi quyền

Ngay cả khi nguồn danh tính đã cập nhật vai trò hoặc vô hiệu hóa tài khoản, thay đổi có thể chưa có hiệu lực tức thời ở mọi nơi. Một gateway có thể cache nhóm, một token có thể chứa claim quyền cũ, hoặc một dịch vụ có thể chỉ kiểm tra tài khoản tại lúc tạo phiên.

Các cơ chế thường dùng để giảm độ trễ gồm:

- Tra cứu trạng thái tài khoản và quyền tại mỗi yêu cầu nhạy cảm.
- Giới hạn TTL của cache và làm mới khi nhận sự kiện thay đổi.
- Dùng token có thời hạn ngắn và có cơ chế thu hồi hoặc introspection khi cần.
- Phát sự kiện vô hiệu hóa phiên đến gateway và dịch vụ liên quan.
- Yêu cầu xác thực hoặc đánh giá quyền lại cho hành động có rủi ro cao.
- Theo dõi thời gian từ lúc thay đổi tại nguồn đến lúc mọi điểm thực thi chính sách áp dụng.

| Thành phần giữ trạng thái | Nguy cơ | Biện pháp quản lý |
|---|---|---|
| Cache nhóm/vai trò | Quyền cũ tiếp tục được dùng sau khi thay đổi | TTL phù hợp, invalidation và kiểm tra quyền hiệu lực |
| Access token | Claim vai trò cũ còn hiệu lực đến khi token hết hạn | Thời hạn ngắn, denylist/introspection hoặc thu hồi theo rủi ro |
| Refresh token | Có thể tạo access token mới sau khi tài khoản bị vô hiệu hóa nếu không kiểm tra trạng thái | Thu hồi refresh token và kiểm tra trạng thái tài khoản khi refresh |
| Phiên ứng dụng | Phiên đã xác thực tiếp tục được sử dụng | Thu hồi phiên, giới hạn thời gian và kiểm tra lại cho hành động nhạy cảm |
| Kết nối mTLS dài hạn | TLS peer vẫn giữ kết nối đã thiết lập | Chính sách đóng kết nối, tái xác thực và kiểm tra authorization từng yêu cầu |
| Session resumption | Kết nối mới có thể tiếp tục phiên theo ticket/PSK mà không lặp lại toàn bộ quy trình | Giới hạn thời hạn, vô hiệu hóa ticket khi cần và kiểm tra quyền ở tầng ứng dụng |

Không nên dựa vào việc đóng kết nối để thay thế việc cập nhật quyền. Một client có thể mở kết nối mới ngay sau đó nếu tài khoản vẫn được phép. Ngược lại, chỉ cập nhật quyền mà không xử lý token hoặc phiên có quyền cũ có thể để quyền đã thu hồi tiếp tục được sử dụng.

## Vô hiệu hóa tài khoản và thu hồi chứng chỉ trong cùng một sự cố

Có những tình huống cần thực hiện cả hai hành động. Ví dụ, một nhân viên rời tổ chức và thiết bị chứa khóa riêng không được thu hồi; hoặc tài khoản workload bị chiếm cùng với dấu hiệu khóa riêng bị sao chép. Khi đó, vô hiệu hóa tài khoản ngăn principal tiếp tục nhận quyền, còn thu hồi chứng chỉ giúp các relying party từ chối credential bị ảnh hưởng.

Một ma trận quyết định tham khảo:

| Nguyên nhân | Vô hiệu hóa tài khoản/quyền | Thu hồi chứng chỉ | Xử lý bổ sung |
|---|---|---|---|
| Chuyển vai trò nội bộ | Cập nhật vai trò và quyền | Thường không | Làm mới cache, phiên/token và kiểm tra quyền mới |
| Nghỉ việc hoặc kết thúc hợp đồng | Có, theo thời điểm hiệu lực | Đánh giá theo chính sách và mục đích chứng chỉ | Thu hồi phiên/token, bàn giao tài sản và credential liên quan |
| Tài khoản bị khóa do điều tra | Có thể tạm vô hiệu hóa | Tùy bằng chứng về khóa/chứng chỉ | Bảo toàn log, hạn chế quyền và theo dõi hoạt động |
| Khóa riêng bị lộ | Vô hiệu hóa hoặc hạn chế principal nếu cần | Có, theo quy trình sự cố | Tạo khóa mới, cấp lại chứng chỉ, xử lý phiên và quyền đã cấp |
| Thiết bị bị chiếm quyền | Chặn tài khoản/thiết bị và quyền sử dụng | Thường cần đánh giá thu hồi nhanh | Cô lập thiết bị, bảo toàn bằng chứng và thay khóa |
| CA phát hành sai hoặc chứng chỉ sai định danh | Sửa principal/quyền liên quan nếu đã được cấp | Thu hồi chứng chỉ sai | Rà soát mọi chứng chỉ và quyết định đã dựa trên nó |

Không nên tự động thu hồi mọi chứng chỉ của một người chỉ vì tài khoản ứng dụng bị vô hiệu hóa, nếu chứng chỉ còn được dùng cho một mục đích độc lập và có owner khác. Cũng không nên chỉ vô hiệu hóa tài khoản nếu có bằng chứng khóa bị lộ và chứng chỉ có thể được dùng để xác thực ở hệ thống khác. Phạm vi xử lý cần dựa trên quan hệ giữa principal, chứng chỉ, khóa và các relying party.

## Quy trình thay đổi vai trò và vô hiệu hóa tài khoản

Một quy trình có kiểm soát cần liên kết nguồn sự kiện, hệ thống danh tính, authorization và các phiên/credential phụ thuộc.

```mermaid
sequenceDiagram
    participant S as Nguồn quản trị/nhân sự
    participant I as Hệ thống danh tính
    participant A as Authorization
    participant G as Gateway/dịch vụ
    participant P as PKI/CA
    S->>I: Gửi sự kiện đổi vai trò hoặc vô hiệu hóa
    I->>I: Xác minh thẩm quyền và cập nhật principal
    I->>A: Cập nhật vai trò, nhóm và trạng thái tài khoản
    A-->>G: Phát tín hiệu làm mới quyền/cache
    G->>G: Thu hồi hoặc đánh giá lại phiên/token theo chính sách
    opt Có căn cứ thu hồi chứng chỉ
        I->>P: Gửi yêu cầu thu hồi chứng chỉ liên quan
        P-->>G: Công bố trạng thái thu hồi
    end
    G-->>G: Từ chối hành động không còn được phép
```

Luồng trên mô tả trách nhiệm logic; một tổ chức có thể dùng hệ thống tập trung hoặc nhiều dịch vụ phân tán. Cần xác định rõ hệ thống nào là nguồn có thẩm quyền cho trạng thái tài khoản, ai được phép phê duyệt thay đổi, cách truyền sự kiện và cách xác nhận tất cả điểm thực thi đã cập nhật.

### Kiểm soát thay đổi và khôi phục

Thay đổi quyền có thể gây ảnh hưởng đến công việc hợp lệ nếu gỡ nhầm principal hoặc vai trò. Vì vậy, quy trình cần có:

- Yêu cầu có nguồn gốc và phê duyệt phù hợp.
- Xác nhận đúng principal, tenant, dịch vụ và thời điểm hiệu lực.
- Ghi nhận quyền trước/sau và nguồn quyền bị thay đổi.
- Kiểm tra hành động được phép và bị từ chối sau thay đổi.
- Cơ chế khôi phục có kiểm soát nếu thay đổi nhầm, không khôi phục quyền đã bị thu hồi vì sự cố mà chưa điều tra.
- Nhật ký bất biến hoặc được bảo vệ để điều tra ai đã thay đổi trạng thái và thời điểm nào.

Với vô hiệu hóa do sự cố bảo mật, không nên tự động bật lại tài khoản chỉ vì người dùng yêu cầu. Cần hoàn tất xác minh danh tính, nguyên nhân, trạng thái thiết bị/khóa và phê duyệt khôi phục theo chính sách.

## Ví dụ thực tế

### Nhân viên chuyển từ quản trị sang kiểm toán

Nhân viên vẫn dùng chứng chỉ máy khách đã cấp để xác thực danh tính. Hệ thống danh tính cập nhật vai trò, gỡ nhóm quản trị và gán vai trò kiểm toán. Các token có claim quản trị được thu hồi hoặc hết hiệu lực trong giới hạn thời gian đã định; gateway làm mới quyền. Chứng chỉ có thể tiếp tục được dùng nếu nó chỉ chứng thực danh tính, còn hợp lệ và không có dấu hiệu lộ khóa. Khi nhân viên thực hiện thao tác quản trị, authorization từ chối vì vai trò mới không có quyền.

### Nhân viên nghỉ việc

Nguồn nhân sự phát sự kiện kết thúc quan hệ lao động. Hệ thống vô hiệu hóa tài khoản, gỡ nhóm và vai trò, thu hồi phiên và token, chặn đăng nhập mới. Nhóm quản trị tài sản thu hồi thiết bị và credential được giao. Chứng chỉ máy khách được đánh giá theo chính sách: nếu chỉ dùng cho tài khoản đã bị vô hiệu hóa và không còn mục đích hợp lệ, có thể thu hồi; nếu khóa có nguy cơ bị giữ trái phép hoặc dùng ở hệ thống khác, cần thu hồi và thay thế. Mục tiêu là ngăn mọi quyền còn hiệu lực, không chỉ thay đổi một trạng thái ở một hệ thống.

### Workload bị xóa nhưng chứng chỉ vẫn còn hạn

Một workload bị xóa khỏi môi trường nhưng chứng chỉ máy khách chưa hết hạn. Hệ thống quản lý workload phải vô hiệu hóa principal hoặc đăng ký dịch vụ, gỡ quyền và xử lý credential. Nếu chứng chỉ được cấp riêng cho workload đó, nên thu hồi hoặc ngừng tin cậy theo chính sách để ngăn bản sao khóa còn sót lại được sử dụng. Nếu một workload khác cùng dịch vụ vẫn hoạt động, nó cần danh tính và khóa riêng để tránh chia sẻ quyền ngoài dự kiến.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi chứng chỉ hợp lệ là tài khoản đang hoạt động | Người đã nghỉ việc hoặc bị khóa vẫn có thể qua bước TLS | Kiểm tra trạng thái principal và authorization riêng |
| Coi vô hiệu hóa tài khoản là thu hồi chứng chỉ | Chứng chỉ vẫn có thể được dùng ở hệ thống khác không kiểm tra tài khoản đó | Đánh giá mọi relying party và thu hồi khi khóa/chứng chỉ không còn được tin |
| Thu hồi chứng chỉ cho mọi thay đổi vai trò | Tạo gián đoạn và gắn quyền nghiệp vụ vào vòng đời PKI không cần thiết | Tách danh tính chứng chỉ khỏi vai trò động khi kiến trúc cho phép |
| Vai trò được nhúng trong chứng chỉ nhưng không cấp lại khi thay đổi | Quyền cũ tiếp tục được relying party tin | Cấp lại/thu hồi hoặc tra cứu quyền hiện hành từ nguồn tin cậy |
| Chỉ gỡ vai trò trực tiếp | Quyền kế thừa từ nhóm hoặc tenant vẫn còn | Tính quyền hiệu lực từ mọi nguồn và kiểm tra sau thay đổi |
| Bỏ qua access token và refresh token | Principal đã bị vô hiệu hóa vẫn dùng token cũ hoặc lấy token mới | Thu hồi token, kiểm tra trạng thái khi refresh và giới hạn TTL |
| Chỉ đóng kết nối mTLS | Client có thể kết nối lại hoặc dùng phiên khác | Cập nhật authorization, xử lý session và credential theo chính sách |
| Cache quyền quá lâu | Quyền cũ tiếp tục được chấp nhận | TTL phù hợp, invalidation và giới hạn độ trễ |
| Vô hiệu hóa nhầm principal hoặc tenant | Người dùng hợp lệ mất quyền, hoặc tài khoản bị ảnh hưởng không bị chặn | Xác minh định danh duy nhất và phê duyệt trước thay đổi |
| Không ghi nhận thời điểm hiệu lực | Khó chứng minh yêu cầu sau thay đổi có hợp lệ không | Đồng bộ thời gian, audit log và lưu phiên bản chính sách |

## Kiểm thử và tiêu chí review

Một thiết kế cần kiểm thử riêng vòng đời chứng chỉ, tài khoản, vai trò và phiên. Các trường hợp nên bao gồm:

1. **Chứng chỉ hợp lệ, tài khoản hoạt động:** xác thực thành công và chỉ quyền được cấp mới được cho phép.
2. **Chứng chỉ hợp lệ, tài khoản bị vô hiệu hóa:** TLS có thể hoàn tất theo cấu hình nhưng ứng dụng phải từ chối yêu cầu theo trạng thái principal.
3. **Chứng chỉ hợp lệ, vai trò đã thay đổi:** hành động thuộc vai trò cũ bị từ chối; hành động thuộc vai trò mới được xử lý đúng.
4. **Quyền kế thừa:** gỡ một vai trò nhưng principal vẫn thuộc nhóm khác; kiểm tra quyền hiệu lực có được tính đúng không.
5. **Token cũ:** token mang claim quyền cũ bị xử lý theo TTL, introspection hoặc cơ chế thu hồi đã quy định.
6. **Refresh token:** principal bị vô hiệu hóa không thể dùng refresh token để tạo phiên mới.
7. **Kết nối dài hạn:** quyền bị gỡ trong khi kết nối mTLS đang mở; yêu cầu tiếp theo phải được đánh giá theo chính sách mới.
8. **Chứng chỉ chứa vai trò:** thay đổi vai trò làm phát sinh quy trình cấp lại/thu hồi phù hợp, không tiếp tục tin claim cũ ngoài thời hạn cho phép.
9. **Khóa bị lộ:** tài khoản/quyền, chứng chỉ, phiên và các relying party liên quan được xử lý đầy đủ.
10. **Sai principal hoặc tenant:** thay đổi tài khoản không tác động nhầm principal có tên tương tự ở tenant khác.
11. **Độ trễ phân tán:** đo thời gian từ sự kiện nguồn đến lúc các gateway và dịch vụ áp dụng trạng thái mới.
12. **Khôi phục:** chỉ người có thẩm quyền mới có thể bật lại tài khoản hoặc cấp lại quyền sau khi nguyên nhân được xử lý.

Khi review, cần trả lời được: nguồn nào có thẩm quyền về trạng thái tài khoản; vai trò được lưu ở đâu; quyền kế thừa được tính thế nào; chứng chỉ có chứa claim quyền không; token và phiên sống bao lâu; sự kiện thay đổi lan truyền ra sao; và cách xác minh mọi điểm thực thi đã áp dụng chính sách mới. Không nên kết luận hoàn tất chỉ từ một màn hình quản trị hiển thị tài khoản đã disabled.

## Kết luận

Chứng chỉ số xác thực danh tính và bằng chứng sở hữu khóa; tài khoản xác định principal còn được sử dụng hay không; vai trò và authorization xác định hành động được phép. Thay đổi vai trò thường cần cập nhật quyền và xử lý cache, phiên hoặc token, không nhất thiết phải thu hồi chứng chỉ nếu chứng chỉ chỉ xác nhận danh tính và khóa vẫn đáng tin cậy. Vô hiệu hóa tài khoản phải ngăn yêu cầu mới và xem xét các quyền đã cấp trước đó. Khi khóa bị lộ, thiết bị bị xâm phạm, định danh không còn hợp lệ hoặc chứng chỉ mang thuộc tính quyền đã lỗi thời, cần đánh giá thu hồi và cấp lại. Một quy trình an toàn quản lý riêng nhưng phối hợp chặt chẽ vòng đời chứng chỉ, tài khoản, vai trò, phiên và token.
