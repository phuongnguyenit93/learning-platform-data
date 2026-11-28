# Lập Data Flow Diagram (DFD)

## Mục tiêu thực hành

Sau bài thực hành này, người học có thể:

- Xác định phạm vi hệ thống, tác nhân bên ngoài, tiến trình xử lý, kho dữ liệu và luồng dữ liệu.
- Vẽ Data Flow Diagram (DFD) ở mức ngữ cảnh và mức chi tiết phù hợp với một chức năng nghiệp vụ.
- Đánh dấu ranh giới tin cậy, điểm vào, điểm ra, luồng dữ liệu nhạy cảm và phụ thuộc bên thứ ba.
- Mô tả từng luồng bằng nguồn, đích, loại dữ liệu, giao thức, cơ chế xác thực, mục đích và yêu cầu bảo vệ.
- Dùng DFD để tìm đường tấn công, đặt câu hỏi kiểm soát và xác minh sơ đồ với mã nguồn, cấu hình và chủ sở hữu hệ thống.
- Duy trì sơ đồ có phiên bản, chủ sở hữu và thời điểm rà soát.

## 1. Tình huống thực hành

Một doanh nghiệp vận hành nền tảng thương mại điện tử. Khách hàng truy cập website để đăng nhập, xem sản phẩm và đặt hàng. Dịch vụ đơn hàng gọi dịch vụ thanh toán của nhà cung cấp bên ngoài; thông tin đơn hàng được lưu trong cơ sở dữ liệu; email xác nhận được gửi qua dịch vụ email. Nhóm an ninh cần lập DFD để xác định dữ liệu nhạy cảm đi qua đâu, nơi nào có thể tiếp cận từ Internet, ranh giới tin cậy nằm ở đâu và cần kiểm tra những kiểm soát nào.

Sơ đồ hiện tại của nhóm chỉ có các hộp “frontend”, “backend” và “database”. Sơ đồ không thể hiện danh tính người dùng, dữ liệu thẻ, token thanh toán, dịch vụ bên thứ ba, luồng quản trị hay vị trí lưu log. Vì vậy, người xem không thể xác định đường đi của dữ liệu hoặc đánh giá rủi ro tại từng ranh giới.

Bài thực hành sẽ xây dựng DFD từ phạm vi tổng thể tới luồng đặt hàng, sau đó dùng sơ đồ để lập danh sách câu hỏi bảo mật và kế hoạch xác minh.

## 2. Data Flow Diagram là gì?

Data Flow Diagram là sơ đồ mô tả dữ liệu đi từ đâu, qua tiến trình nào, được lưu ở đâu và đi tới đâu. DFD tập trung vào luồng dữ liệu và các thành phần xử lý dữ liệu trong một phạm vi xác định. DFD giúp nhóm phát triển, vận hành và an ninh cùng hiểu cách hệ thống trao đổi, biến đổi, lưu trữ và bảo vệ thông tin.

Một DFD cơ bản gồm bốn loại thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Thực thể bên ngoài (External Entity) | Người, tổ chức hoặc hệ thống nằm ngoài phạm vi đang mô hình hóa nhưng gửi hoặc nhận dữ liệu | Khách hàng, nhà cung cấp thanh toán, dịch vụ email, hệ thống đối tác |
| Tiến trình (Process) | Hoạt động nhận dữ liệu, xử lý hoặc biến đổi dữ liệu rồi tạo đầu ra | Xác thực người dùng, tạo đơn hàng, tính phí, xử lý thanh toán |
| Kho dữ liệu (Data Store) | Nơi dữ liệu được lưu và có thể được đọc hoặc cập nhật | Cơ sở dữ liệu đơn hàng, kho hồ sơ khách hàng, log kiểm toán |
| Luồng dữ liệu (Data Flow) | Dữ liệu được truyền giữa các thực thể, tiến trình hoặc kho dữ liệu | Thông tin đăng nhập, yêu cầu thanh toán, trạng thái đơn hàng |

DFD nên đặt tên tiến trình bằng động từ và đối tượng, ví dụ “Xác thực người dùng” hoặc “Tạo đơn hàng”. Tên luồng nên nói rõ dữ liệu, ví dụ “Thông tin đăng nhập” hoặc “Kết quả thanh toán”. Tránh tên mơ hồ như “data”, “process”, “API” hoặc “request” nếu chưa mô tả loại dữ liệu cụ thể.

DFD không thay thế sơ đồ triển khai, sơ đồ mạng, sequence diagram hay sơ đồ luồng điều khiển. Sơ đồ triển khai mô tả thành phần chạy ở đâu; sequence diagram mô tả tương tác theo thời gian; DFD mô tả dữ liệu được trao đổi và biến đổi. Có thể liên kết các sơ đồ này nhưng cần giữ đúng mục đích của từng loại.

## 3. Ký hiệu và quy tắc mô hình hóa

Các phương pháp DFD phổ biến như Yourdon/DeMarco và Gane-Sarson có hình dạng ký hiệu khác nhau, nhưng cùng thể hiện thực thể ngoài, tiến trình, kho dữ liệu và luồng. Nhóm cần chọn một quy ước và dùng nhất quán trong cùng bộ sơ đồ.

Trong bài thực hành này, dùng quy ước:

- Thực thể bên ngoài: hình chữ nhật, tên là danh từ.
- Tiến trình: hình tròn hoặc hình bo góc, có mã số và tên hành động.
- Kho dữ liệu: hình mở hoặc hai đường song song, có mã `D` và tên.
- Luồng dữ liệu: mũi tên có nhãn mô tả dữ liệu được truyền.
- Ranh giới tin cậy: vùng hoặc đường bao thể hiện nơi thay đổi mức tin cậy, quyền quản trị hoặc chính sách bảo vệ.

Mermaid không cung cấp bộ ký hiệu DFD chuẩn cho mọi phương pháp. Có thể dùng hình chữ nhật, hình bo góc, hình trụ và nhãn mũi tên để biểu diễn gần đúng; phần chú giải phải giải thích quy ước đã chọn.

### 3.1. Quy tắc về luồng

1. Mỗi mũi tên biểu diễn một hướng truyền dữ liệu. Nếu có request và response, vẽ thành hai luồng riêng.
2. Ghi tên dữ liệu trên mũi tên, không chỉ ghi tên giao thức hoặc công nghệ.
3. Luồng đọc và ghi kho dữ liệu phải thể hiện rõ dữ liệu được đọc, tạo, cập nhật hoặc xóa.
4. Mỗi tiến trình cần có đầu vào và đầu ra hợp lý; không tạo tiến trình “hộp đen” không rõ dữ liệu nhận và phát.
5. Luồng phải nối tới thành phần có thật trong phạm vi; không để mũi tên lơ lửng hoặc không có nguồn/đích.
6. Không gộp dữ liệu có phân loại hoặc yêu cầu bảo vệ khác nhau thành một luồng chung nếu việc gộp che mất rủi ro.
7. Không dùng mũi tên chỉ để biểu diễn thứ tự thời gian hoặc quan hệ gọi hàm nếu không có dữ liệu được truyền.

### 3.2. Quy tắc về ranh giới tin cậy

Ranh giới tin cậy đánh dấu nơi dữ liệu đi qua một miền có chính sách bảo mật, quyền quản trị hoặc mức tin cậy khác. Ví dụ:

- Internet và vùng dịch vụ công khai.
- Vùng frontend và backend nội bộ.
- Namespace hoặc workload thuộc các nhóm sở hữu khác nhau.
- Hệ thống của doanh nghiệp và nhà cung cấp bên thứ ba.
- Mạng ứng dụng và mạng dữ liệu.
- Tiến trình ứng dụng và dịch vụ quản lý danh tính hoặc secret.
- Môi trường production và hệ thống phát triển/kiểm thử.

Không phải mọi kết nối mạng đều tạo một ranh giới tin cậy mới. Ranh giới cần phản ánh sự thay đổi thực tế về danh tính, quyền, kiểm soát hoặc trách nhiệm quản trị. Với mỗi ranh giới, ghi cơ chế xác thực, mã hóa, lọc, kiểm tra đầu vào, ghi log và chủ sở hữu kiểm soát.

## 4. Các mức DFD

DFD nên bắt đầu ở mức tổng quan rồi phân rã dần theo câu hỏi cần trả lời. Tên “Level 0” và “Level 1” có thể khác nhau giữa các quy ước; trong bài này, dùng cách gọi sau:

- **Sơ đồ ngữ cảnh (Context Diagram):** toàn bộ hệ thống là một tiến trình duy nhất, thể hiện các thực thể bên ngoài và dữ liệu trao đổi qua ranh giới hệ thống.
- **DFD mức 1:** phân rã hệ thống thành các tiến trình chính và kho dữ liệu quan trọng.
- **DFD mức 2:** phân rã một tiến trình quan trọng thành các bước nhỏ hơn để làm rõ luồng nhạy cảm hoặc kiểm soát.

Không nên tạo một sơ đồ duy nhất có quá nhiều chi tiết. Dùng sơ đồ ngữ cảnh để thảo luận phạm vi; dùng sơ đồ mức 1 để hiểu kiến trúc dữ liệu; và chỉ mở mức 2 cho chức năng có rủi ro cao hoặc cần kiểm thử sâu.

Khi phân rã, phải bảo toàn luồng vào và luồng ra ở ranh giới tiến trình cha. Ví dụ, nếu tiến trình “Đặt hàng” nhận yêu cầu đặt hàng và trả kết quả đơn hàng ở sơ đồ cha, sơ đồ con phải giải thích các luồng đó được xử lý như thế nào. Đây là nguyên tắc cân bằng luồng (*balancing*) giữa các mức.

## 5. Quy trình lập DFD

### Bước 1 — Xác định mục đích và phạm vi

Ghi rõ lý do cần DFD: đánh giá attack surface, rà soát quyền riêng tư, thiết kế kiểm soát, điều tra sự cố hay chuẩn bị kiểm thử. Chọn một hệ thống hoặc một luồng nghiệp vụ đủ cụ thể. Xác định điểm bắt đầu, điểm kết thúc, môi trường, người dùng, tích hợp và dữ liệu nằm trong phạm vi.

Ví dụ phạm vi bài này: luồng đặt hàng trên website production từ lúc khách hàng gửi yêu cầu tới khi đơn hàng được lưu và kết quả được thông báo. Việc xử lý nội bộ của nhà cung cấp thanh toán được xem là ngoài phạm vi, nhưng dữ liệu gửi sang và nhận về phải được thể hiện.

Ghi rõ những gì chưa bao gồm, chẳng hạn hệ thống kho vận hoặc đối soát kế toán. Không ngầm giả định một thành phần nằm ngoài phạm vi là không có rủi ro; hãy ghi phụ thuộc và chủ sở hữu bên ngoài.

### Bước 2 — Xác định thực thể bên ngoài

Liệt kê người dùng, tổ chức và hệ thống gửi hoặc nhận dữ liệu từ phạm vi. Với mỗi thực thể, ghi danh tính, mục đích, cách kết nối và mức độ tin cậy.

Trong tình huống thương mại điện tử:

- Khách hàng gửi thông tin đăng nhập và yêu cầu đặt hàng.
- Nhà cung cấp thanh toán nhận yêu cầu thanh toán và trả trạng thái giao dịch.
- Dịch vụ email nhận địa chỉ người nhận và nội dung thông báo.
- Nhân viên hỗ trợ có thể tra cứu đơn hàng qua giao diện nội bộ.
- Hệ thống định danh có thể xác thực người dùng hoặc phát token.

Một dịch vụ SaaS hoặc API bên thứ ba vẫn là thực thể bên ngoài nếu nằm ngoài phạm vi quản trị được mô hình hóa, kể cả khi doanh nghiệp đã ký hợp đồng sử dụng.

### Bước 3 — Xác định tiến trình

Chia hệ thống thành các hoạt động xử lý dữ liệu có trách nhiệm rõ ràng. Không nhất thiết mỗi microservice là một tiến trình riêng; chỉ tách khi khác biệt về dữ liệu, quyền, ranh giới hoặc mục đích khiến việc tách có giá trị.

Ví dụ:

- P1 — Xác thực người dùng.
- P2 — Tiếp nhận và kiểm tra đơn hàng.
- P3 — Tính tổng tiền và tạo yêu cầu thanh toán.
- P4 — Xử lý kết quả thanh toán.
- P5 — Lưu đơn hàng và trạng thái.
- P6 — Gửi thông báo xác nhận.
- P7 — Tra cứu đơn hàng cho nhân viên hỗ trợ.

Với mỗi tiến trình, ghi owner, nơi thực thi, danh tính chạy, đầu vào, đầu ra, dữ liệu biến đổi và phụ thuộc. Một tiến trình có thể được triển khai trên nhiều Pod hoặc máy chủ; DFD thể hiện trách nhiệm xử lý dữ liệu, còn sơ đồ triển khai thể hiện nơi chạy.

### Bước 4 — Xác định kho dữ liệu

Ghi các nơi lưu dữ liệu lâu dài hoặc tạm thời có ý nghĩa bảo mật. Có thể gồm cơ sở dữ liệu quan hệ, object storage, cache, message queue, log, search index, backup và secret manager.

Với mỗi kho, ghi:

- Loại dữ liệu và phân loại nhạy cảm.
- Chủ sở hữu, vị trí, vùng dữ liệu và môi trường.
- Cơ chế mã hóa khi lưu, quyền đọc/ghi và danh tính truy cập.
- Thời hạn lưu, backup, replication và quy trình xóa.
- Những tiến trình nào có thể đọc hoặc ghi.

Không đưa giá trị bí mật hoặc dữ liệu cá nhân thật vào sơ đồ. Dùng nhãn loại dữ liệu như “thông tin hồ sơ khách hàng”, “token thanh toán” hoặc “log kiểm toán”.

### Bước 5 — Vẽ luồng dữ liệu

Đi theo một hành trình nghiệp vụ từ đầu tới cuối. Với mỗi mũi tên, ghi tên dữ liệu, chiều truyền, giao thức hoặc kênh, phương thức xác thực, mức phân loại và mục đích. Nếu luồng chứa nhiều loại dữ liệu có chính sách khác nhau, tách thành các luồng riêng.

Ví dụ các luồng trong quy trình đặt hàng:

| ID | Nguồn | Đích | Dữ liệu | Kênh / kiểm soát cần xác minh |
|---|---|---|---|---|
| F1 | Khách hàng | P1 Xác thực | Email/tên đăng nhập, mật khẩu hoặc thông tin xác thực | HTTPS; chống dò mật khẩu; không ghi mật khẩu vào log |
| F2 | P1 | D1 Hồ sơ người dùng | User ID, hash mật khẩu hoặc tham chiếu danh tính | Kết nối nội bộ; quyền tối thiểu; mã hóa lưu trữ |
| F3 | Khách hàng | P2 Tiếp nhận đơn | SKU, số lượng, địa chỉ giao hàng, yêu cầu đặt hàng | HTTPS; xác thực phiên; kiểm tra dữ liệu và quyền sở hữu |
| F4 | P2 | P3 Thanh toán | Order ID, số tiền, tiền tệ, thông tin tham chiếu thanh toán | API nội bộ có xác thực; kiểm tra tính toàn vẹn và chống sửa giá |
| F5 | P3 | Nhà cung cấp thanh toán | Payment token, số tiền, mã giao dịch tham chiếu | TLS; xác thực dịch vụ; chỉ gửi dữ liệu cần thiết |
| F6 | Nhà cung cấp thanh toán | P4 Xử lý kết quả | Payment ID, trạng thái, chữ ký hoặc bằng chứng xác thực | Xác minh chữ ký/webhook; chống phát lại; kiểm tra trạng thái |
| F7 | P4 | P5 Lưu đơn hàng | Trạng thái thanh toán, mã giao dịch, Order ID | Kết nối được xác thực; kiểm soát cập nhật trạng thái |
| F8 | P5 | D2 Cơ sở dữ liệu đơn hàng | Chi tiết đơn, trạng thái, tổng tiền, tham chiếu giao dịch | Quyền ghi giới hạn; mã hóa; audit log |
| F9 | P5 | P6 Thông báo | Order ID, địa chỉ email, trạng thái và nội dung xác nhận | Hàng đợi nội bộ; giới hạn trường dữ liệu; chống gửi trùng |
| F10 | P6 | Dịch vụ email | Người nhận, mẫu email, dữ liệu đơn tối thiểu | API key/service identity; TLS; kiểm soát log nhà cung cấp |

Luồng request và response phải được mô tả riêng khi dữ liệu hoặc kiểm soát khác nhau. Ví dụ, webhook thanh toán là luồng từ nhà cung cấp về hệ thống, khác với API request từ hệ thống tới nhà cung cấp.

### Bước 6 — Đánh dấu ranh giới tin cậy

Vẽ đường bao hoặc vùng riêng cho các miền quản trị. Trong tình huống này, có thể có:

1. Internet và vùng dịch vụ công khai.
2. Vùng ứng dụng do doanh nghiệp quản trị.
3. Vùng dữ liệu chứa hồ sơ và đơn hàng.
4. Hệ thống định danh và secret management.
5. Nhà cung cấp thanh toán và dịch vụ email.
6. Vùng quản trị dành cho nhân viên.

Mỗi luồng vượt qua ranh giới cần có câu trả lời: bên gửi được xác thực thế nào; bên nhận xác minh dữ liệu ra sao; dữ liệu có được mã hóa; quyền có bị giới hạn; có chống replay hoặc giả mạo; và sự kiện có được ghi log hay không.

Không đánh dấu “đã an toàn” chỉ vì luồng dùng HTTPS. TLS bảo vệ kênh truyền nhưng không tự xác minh quyền nghiệp vụ, tính hợp lệ của dữ liệu, người nhận cuối cùng hoặc việc ứng dụng có ghi log dữ liệu nhạy cảm.

### Bước 7 — Phân loại dữ liệu và xác định kiểm soát

Gắn phân loại cho dữ liệu đi qua từng luồng và được lưu trong từng kho. Có thể dùng các nhóm: công khai, nội bộ, bí mật, dữ liệu cá nhân, dữ liệu tài chính hoặc thông tin xác thực. Dùng taxonomy của tổ chức nếu đã có.

Với từng loại dữ liệu, ghi kiểm soát cần có:

- Xác thực người dùng và danh tính dịch vụ.
- Phân quyền theo chức năng, đối tượng, trường dữ liệu và tenant.
- Mã hóa khi truyền và khi lưu.
- Kiểm tra định dạng, phạm vi, tính toàn vẹn và trạng thái nghiệp vụ.
- Giảm thiểu dữ liệu, che dữ liệu trong log và giới hạn thời gian lưu.
- Chống replay, idempotency và xác minh webhook khi phù hợp.
- Audit log có thể truy vết nhưng không làm lộ secret hoặc dữ liệu không cần thiết.
- Giới hạn tốc độ, kích thước, số lượng và chi phí xử lý.

### Bước 8 — Kiểm tra cân bằng và tính đầy đủ

Đối chiếu đầu vào/đầu ra của từng tiến trình. Nếu tiến trình nhận thông tin đơn hàng, hãy xác định dữ liệu đó được lưu, chuyển tiếp, loại bỏ hay biến đổi. Nếu kho dữ liệu có dữ liệu được ghi, hãy tìm tiến trình tạo dữ liệu và tiến trình đọc dữ liệu. Nếu thực thể ngoài gửi callback, hãy thể hiện luồng callback và cách xác minh nguồn.

Kiểm tra thêm:

- Có luồng dữ liệu nhạy cảm nào không có đích hoặc mục đích rõ ràng?
- Có tiến trình nào có quyền đọc dữ liệu rộng hơn nhu cầu?
- Có kho dữ liệu tạm, cache, log, backup hoặc queue bị bỏ sót?
- Có đường quản trị, hỗ trợ, export, import, webhook hoặc batch job không?
- Có dữ liệu đi qua nhà cung cấp hoặc vùng địa lý khác không?
- Có luồng lỗi, retry, dead-letter queue hoặc xử lý timeout không?
- Có đường truy cập trực tiếp bỏ qua API gateway hoặc lớp xác thực dự kiến không?

### Bước 9 — Xác minh sơ đồ với hệ thống thực tế

DFD là mô hình cần được kiểm chứng. Đối chiếu với kiến trúc, API contract, mã nguồn, cấu hình gateway, network policy, IAM, schema cơ sở dữ liệu, cấu hình queue và log. Phỏng vấn chủ sở hữu tiến trình và kho dữ liệu để xác nhận hành vi thực tế.

Mỗi thành phần hoặc luồng nên có nguồn bằng chứng và thời điểm xác minh. Nếu không thể xác minh, ghi trạng thái “chưa xác nhận”, người chịu trách nhiệm và dữ liệu cần bổ sung. Không tự suy diễn một luồng là không tồn tại chỉ vì tài liệu cũ không đề cập.

### Bước 10 — Lưu phiên bản và quản lý thay đổi

Ghi tên hệ thống, phạm vi, môi trường, người lập, người review, ngày cập nhật, phiên bản, nguồn dữ liệu và các giả định. Cập nhật DFD khi thêm API, thay đổi nhà cung cấp, thêm kho dữ liệu, đổi danh tính, tách dịch vụ, thay đổi vùng lưu trữ hoặc đưa workload mới ra Internet.

Liên kết sơ đồ với ticket thay đổi, threat model, kiểm thử bảo mật và inventory tài sản. Có thể dùng mã định danh ổn định cho tiến trình, kho và luồng để so sánh giữa các phiên bản.

## 6. DFD mức ngữ cảnh cho hệ thống thương mại điện tử

Sơ đồ dưới đây xem toàn bộ nền tảng là một tiến trình duy nhất. Nó cho thấy những thực thể bên ngoài và loại dữ liệu đi qua ranh giới hệ thống.

```mermaid
flowchart LR
    C[Khách hàng]
    E[Nhân viên hỗ trợ]
    P[Nhà cung cấp thanh toán]
    M[Dịch vụ email]
    SYS([Nền tảng thương mại điện tử])

    C -->|Thông tin đăng nhập, yêu cầu đặt hàng| SYS
    SYS -->|Kết quả đăng nhập, trạng thái đơn| C
    E -->|Yêu cầu tra cứu, thao tác hỗ trợ| SYS
    SYS -->|Thông tin đơn được phép xem| E
    SYS -->|Yêu cầu thanh toán, payment token| P
    P -->|Trạng thái thanh toán, webhook| SYS
    SYS -->|Email người nhận và nội dung tối thiểu| M
    M -->|Trạng thái gửi email| SYS
```

Ở mức ngữ cảnh, không cần vẽ từng bảng dữ liệu hoặc từng microservice. Tuy nhiên, cần thể hiện các thực thể quan trọng và loại dữ liệu trao đổi để xác định ranh giới hệ thống.

## 7. DFD mức 1 và ranh giới tin cậy

Sơ đồ mức 1 phân rã nền tảng thành các tiến trình và kho dữ liệu. Ranh giới được thể hiện bằng các vùng chú thích; khi dùng công cụ DFD chuyên dụng, hãy vẽ đường bao tin cậy rõ ràng và ghi chính sách tại từng đường cắt.

```mermaid
flowchart LR
    C[Khách hàng]
    PAY[Nhà cung cấp thanh toán]
    MAIL[Dịch vụ email]

    subgraph APP[Trust boundary: vùng ứng dụng doanh nghiệp]
        P1([P1 Xác thực người dùng])
        P2([P2 Tiếp nhận đơn hàng])
        P3([P3 Tạo yêu cầu thanh toán])
        P4([P4 Xử lý kết quả thanh toán])
        P5([P5 Lưu đơn hàng])
        P6([P6 Gửi thông báo])
        D1[(D1 Hồ sơ người dùng)]
        D2[(D2 Cơ sở dữ liệu đơn hàng)]
        Q1[(D3 Hàng đợi thông báo)]
    end

    C -->|Thông tin đăng nhập| P1
    P1 -->|Thông tin xác thực đã kiểm tra| D1
    D1 -->|Thông tin xác minh| P1
    P1 -->|Phiên hoặc kết quả xác thực| C
    C -->|Yêu cầu và chi tiết đơn| P2
    P2 -->|Order ID, tổng tiền, tham chiếu| P3
    P3 -->|Yêu cầu thanh toán, token| PAY
    PAY -->|Webhook và trạng thái| P4
    P4 -->|Kết quả đã xác minh| P5
    P2 -->|Chi tiết đơn đã kiểm tra| P5
    P5 -->|Đơn hàng và trạng thái| D2
    P5 -->|Sự kiện đơn hàng| Q1
    Q1 -->|Thông tin thông báo tối thiểu| P6
    P6 -->|Người nhận và nội dung email| MAIL
```

Sơ đồ trên là mô hình logic minh họa. Trong triển khai thực tế, cần xác định rõ thành phần nào chạy ở public subnet, private subnet, cluster, dịch vụ managed hoặc tài khoản cloud khác. Cũng cần bổ sung luồng trả kết quả tới khách hàng, luồng tra cứu hỗ trợ, audit log, secret manager và các luồng lỗi nếu chúng thuộc phạm vi đánh giá.

## 8. Phân rã luồng thanh toán ở mức 2

Thanh toán là luồng nhạy cảm vì có tiền, trạng thái giao dịch, token và callback từ bên ngoài. DFD mức 2 có thể tập trung vào các bước sau:

```mermaid
flowchart LR
    ORDER([P2 Đơn hàng đã kiểm tra])
    PROVIDER[Nhà cung cấp thanh toán]
    P31([P3.1 Kiểm tra số tiền và đơn hàng])
    P32([P3.2 Tạo payment request])
    P33([P3.3 Xác minh callback])
    P34([P3.4 Chống xử lý trùng])
    P35([P3.5 Cập nhật trạng thái])
    D2[(D2 Đơn hàng)]
    D4[(D4 Bản ghi giao dịch và idempotency key)]

    ORDER -->|Order ID, tổng tiền, tiền tệ| P31
    D2 -->|Số tiền và trạng thái hiện tại| P31
    P31 -->|Dữ liệu thanh toán hợp lệ| P32
    P32 -->|Payment token, số tiền, reference| PROVIDER
    PROVIDER -->|Callback, trạng thái, chữ ký| P33
    P33 -->|Sự kiện callback hợp lệ| P34
    P34 -->|Tra cứu khóa và giao dịch| D4
    D4 -->|Trạng thái xử lý trước đó| P34
    P34 -->|Sự kiện mới được chấp nhận| P35
    P35 -->|Trạng thái đơn hàng| D2
    P35 -->|Payment ID, kết quả xử lý| D4
```

Khi review luồng này, đặt câu hỏi:

- Số tiền được lấy từ dữ liệu đơn hàng phía server hay client có thể tự gửi giá trị?
- Payment token có bị ghi vào log, analytics hoặc queue không?
- Callback được xác minh bằng chữ ký, secret hoặc cơ chế xác thực nào?
- Hệ thống kiểm tra timestamp, nonce hoặc idempotency key để chống phát lại và xử lý trùng ra sao?
- Có kiểm tra Payment ID thuộc đúng Order ID và đúng tài khoản merchant không?
- Trạng thái đơn hàng có thể bị chuyển ngược hoặc cập nhật bởi callback cũ không?
- Khi timeout hoặc retry, hệ thống có tạo giao dịch trùng hoặc đánh dấu đã thanh toán sai không?
- Quy trình đối soát phát hiện giao dịch thành công nhưng callback thất lạc như thế nào?

## 9. Dùng DFD để tìm rủi ro và đường tấn công

Sau khi có sơ đồ, rà soát từng tiến trình, kho dữ liệu và luồng. Có thể dùng STRIDE làm khung gợi ý, kết hợp với phân loại dữ liệu và quyền thực tế.

| Nhóm rủi ro | Câu hỏi dựa trên DFD | Ví dụ kiểm soát |
|---|---|---|
| Spoofing — giả mạo | Ai có thể giả làm khách hàng, dịch vụ hoặc nhà cung cấp? Danh tính được xác minh ở đâu? | MFA, service identity, chữ ký webhook, xác thực lẫn nhau khi phù hợp |
| Tampering — sửa đổi | Dữ liệu có thể bị sửa trên đường truyền, tại queue hoặc trước khi ghi DB không? | TLS, kiểm tra chữ ký/MAC, validation phía server, quyền ghi tối thiểu |
| Repudiation — chối bỏ | Có bằng chứng ai thực hiện hành động và tiến trình nào đã xử lý không? | Audit log, correlation ID, đồng bộ thời gian, bảo vệ tính toàn vẹn log |
| Information Disclosure — lộ thông tin | Dữ liệu nhạy cảm đi qua log, cache, email, nhà cung cấp hoặc kho nào? | Data minimization, mã hóa, masking, phân quyền, retention |
| Denial of Service — từ chối dịch vụ | Luồng nào có thể bị gửi quá nhiều, payload lớn hoặc tạo chi phí lớn? | Rate limit, quota, timeout, queue limit, circuit breaker |
| Elevation of Privilege — nâng quyền | Tiến trình nào có quyền rộng hơn nhu cầu? Ranh giới nào cho phép truy cập dữ liệu khác tenant? | Least privilege, authorization theo đối tượng/tenant, tách workload và secret |

DFD cũng giúp tìm các vấn đề không chỉ nằm trong STRIDE:

- Luồng thu thập quá nhiều dữ liệu so với mục đích.
- Dữ liệu được sao chép sang kho hoặc nhà cung cấp không có owner.
- API nội bộ tin cậy dữ liệu do client kiểm soát.
- Webhook hoặc queue không xác minh nguồn gửi.
- Cache không phân tách tenant hoặc không phân biệt trạng thái xác thực.
- Luồng export, backup, support và analytics bị bỏ khỏi sơ đồ.
- Dịch vụ trung gian có thể trở thành confused deputy khi dùng quyền của chính nó cho yêu cầu từ người dùng.

## 10. Bài tập xác minh DFD

Với sơ đồ thương mại điện tử, thực hiện các bước sau trong môi trường hoặc tài liệu được phép:

1. Chọn một yêu cầu đặt hàng và truy vết từ điểm vào tới tiến trình, kho dữ liệu và hệ thống bên ngoài.
2. Đối chiếu API gateway hoặc ingress để xác định điểm kết thúc TLS, xác thực và giới hạn tốc độ.
3. Đối chiếu mã nguồn/API contract để xác nhận dữ liệu request, response và các trường được chuyển tiếp.
4. Kiểm tra cấu hình IAM/service account để xác định danh tính mà tiến trình sử dụng khi đọc hoặc ghi dữ liệu.
5. Đối chiếu schema DB, queue và object storage để tìm kho dữ liệu chưa có trên sơ đồ.
6. Kiểm tra log đã được làm sạch để xác định luồng thực tế, correlation ID và hệ thống nhận dữ liệu.
7. Xác minh callback thanh toán có xác thực nguồn, chống replay và liên kết đúng đơn hàng.
8. Phỏng vấn owner để xác nhận luồng lỗi, retry, batch job, hỗ trợ khách hàng và xử lý dữ liệu theo yêu cầu xóa.
9. Ghi chênh lệch giữa DFD và thực tế thành finding hoặc change request có owner và thời hạn.
10. Cập nhật sơ đồ, đánh dấu bằng chứng và yêu cầu người vận hành review.

Không gửi request giả mạo hoặc thay đổi trạng thái thanh toán trên production khi chưa có phê duyệt kiểm thử rõ ràng. Với kiểm thử động, dùng tài khoản, giao dịch và dữ liệu thử nghiệm được cấp phép.

## 11. Mẫu mô tả luồng dữ liệu

Có thể dùng mẫu sau cho từng luồng trong DFD:

| Trường | Nội dung cần điền |
|---|---|
| Flow ID / tên | Mã ổn định và tên dữ liệu |
| Nguồn / đích | Thực thể, tiến trình hoặc kho dữ liệu ở hai đầu |
| Mục đích nghiệp vụ | Vì sao dữ liệu được gửi |
| Trường dữ liệu | Danh sách trường hoặc loại dữ liệu, tránh ghi giá trị thật |
| Phân loại | Công khai, nội bộ, bí mật, cá nhân, tài chính hoặc taxonomy nội bộ |
| Kênh / giao thức | HTTPS, gRPC, message queue, file transfer hoặc kênh khác |
| Xác thực / phân quyền | Cơ chế danh tính và quyền ở phía gửi/nhận |
| Bảo vệ dữ liệu | Mã hóa, chữ ký, validation, masking, retention |
| Ranh giới đi qua | Các trust boundary và kiểm soát tại từng ranh giới |
| Bằng chứng | API contract, cấu hình, code path, log hoặc xác nhận owner |
| Chủ sở hữu | Người chịu trách nhiệm cho nguồn, đích và luồng |
| Trạng thái | Đã xác minh, cần xác minh, thay đổi hoặc đã ngừng |

Ví dụ một bản ghi rút gọn:

| Flow ID | F6 — Payment callback |
|---|---|
| Nguồn / đích | Nhà cung cấp thanh toán → P4 Xử lý kết quả thanh toán |
| Mục đích | Cập nhật kết quả giao dịch cho đơn hàng |
| Dữ liệu | Payment ID, Order reference, trạng thái, timestamp, chữ ký |
| Phân loại | Nội bộ / tài chính |
| Kênh | HTTPS webhook |
| Xác thực | Xác minh chữ ký theo tài liệu nhà cung cấp; kiểm tra merchant/account |
| Bảo vệ | Chống replay, idempotency, kiểm tra liên kết đơn hàng, log đã che dữ liệu |
| Ranh giới | Nhà cung cấp bên ngoài → vùng ứng dụng doanh nghiệp |
| Bằng chứng | Webhook configuration, code xác minh chữ ký, log thử nghiệm |
| Chủ sở hữu | Nhóm thanh toán và nhóm nền tảng |
| Trạng thái | Cần xác minh trong môi trường thử nghiệm |

## 12. Tiêu chí chất lượng DFD

Một DFD có thể dùng cho review bảo mật khi đáp ứng các tiêu chí:

- Phạm vi, giả định, hệ thống ngoài phạm vi và môi trường được ghi rõ.
- Có đủ thực thể bên ngoài, tiến trình chính, kho dữ liệu và luồng vào/ra.
- Mỗi luồng có hướng, tên dữ liệu và mục đích rõ ràng.
- Các ranh giới tin cậy được đánh dấu và có kiểm soát tương ứng.
- Dữ liệu nhạy cảm, danh tính, secret, log, backup và tích hợp bên thứ ba được xem xét.
- Sơ đồ cấp con cân bằng với luồng vào/ra của sơ đồ cấp cha.
- Không có tiến trình hoặc kho dữ liệu không rõ owner.
- Các luồng quan trọng có bằng chứng và ngày xác minh.
- Sơ đồ được review bởi owner kỹ thuật và owner dữ liệu/nghiệp vụ liên quan.
- Có phiên bản, ngày cập nhật và sự kiện yêu cầu rà soát lại.

## 13. Những lỗi thường gặp

**Vẽ sơ đồ thành danh sách máy chủ.** DFD cần cho thấy dữ liệu đi qua tiến trình nào và được lưu ở đâu. Địa chỉ IP hoặc tên máy chủ chỉ là thuộc tính bổ sung.

**Gộp mọi thứ vào một hộp “backend”.** Cách này che mất khác biệt về quyền, dữ liệu và trust boundary. Hãy phân rã những tiến trình có trách nhiệm hoặc mức tin cậy khác nhau.

**Ghi mũi tên “API” mà không ghi dữ liệu.** Người review không thể biết thông tin xác thực, dữ liệu cá nhân hay trạng thái nghiệp vụ có được truyền. Hãy đặt tên luồng theo dữ liệu.

**Bỏ qua luồng response, callback và lỗi.** Hệ thống bên ngoài có thể gửi webhook; queue có retry; dịch vụ có dead-letter queue; các luồng này cũng có thể bị giả mạo hoặc lạm dụng.

**Đánh dấu trust boundary nhưng không ghi kiểm soát.** Đường bao chỉ có ý nghĩa khi xác định ai xác thực, dữ liệu được bảo vệ ra sao và quyền nào được kiểm tra.

**Đưa giá trị thật vào sơ đồ.** Sơ đồ có thể được chia sẻ rộng. Chỉ ghi loại dữ liệu, không ghi mật khẩu, token, khóa, số thẻ hoặc dữ liệu cá nhân thật.

**Coi DFD là tài liệu làm một lần.** Khi API, nhà cung cấp, schema, quyền hoặc kho dữ liệu thay đổi, DFD cũ có thể dẫn tới quyết định sai. Cần gắn việc cập nhật với quy trình change management.

## 14. Checklist hoàn thành bài thực hành

- [ ] Ghi mục đích, phạm vi, môi trường và các giả định.
- [ ] Liệt kê thực thể bên ngoài và chủ sở hữu.
- [ ] Xác định tiến trình xử lý bằng tên hành động rõ ràng.
- [ ] Liệt kê kho dữ liệu, loại dữ liệu và quyền truy cập.
- [ ] Vẽ luồng vào, luồng ra, request, response, callback và luồng lỗi quan trọng.
- [ ] Ghi loại dữ liệu, mục đích, giao thức, xác thực và phân loại cho từng luồng.
- [ ] Đánh dấu ranh giới tin cậy và kiểm soát tại từng ranh giới.
- [ ] Phân rã tiến trình rủi ro cao và cân bằng luồng giữa các mức.
- [ ] Dùng STRIDE và câu hỏi dữ liệu/quyền để xác định rủi ro.
- [ ] Đối chiếu sơ đồ với code, API contract, cấu hình, log và owner.
- [ ] Ghi khoảng trống, giả định, owner, bằng chứng và thời hạn.
- [ ] Review, version hóa và đặt sự kiện cập nhật tiếp theo.

## 15. Tự kiểm tra

1. Bốn thành phần cơ bản của DFD là gì? Mỗi thành phần trả lời câu hỏi nào?
2. Vì sao request và response thường cần được biểu diễn thành hai luồng riêng?
3. Khi nào nên tạo DFD mức 2 thay vì thêm mọi chi tiết vào sơ đồ mức 1?
4. Một luồng HTTPS vượt qua ranh giới tin cậy vẫn cần những kiểm soát nào ngoài mã hóa?
5. Làm thế nào để xác minh một DFD phản ánh đúng hệ thống đang chạy?
6. Vì sao cần thể hiện callback, retry, queue và luồng lỗi trong mô hình thanh toán?

## Kết luận

DFD giúp biến kiến trúc dữ liệu thành một mô hình có thể review: dữ liệu đến từ đâu, được xử lý bởi ai, lưu ở đâu và đi qua những ranh giới nào. Một sơ đồ hữu ích cần phạm vi rõ, thành phần có owner, luồng có nhãn dữ liệu, ranh giới có kiểm soát và bằng chứng xác minh. Khi được cập nhật cùng thay đổi hệ thống, DFD trở thành nền tảng để tìm đường tấn công, ưu tiên kiểm thử và giảm bề mặt tấn công.
