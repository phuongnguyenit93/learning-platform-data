# Runbook credential

## Mục tiêu và phạm vi

Runbook credential là hướng dẫn vận hành thống nhất cho các thao tác tạo, xác minh, thay đổi, khôi phục, nâng cấp và thu hồi thông tin xác thực. Trong module password hashing, trọng tâm là mật khẩu người dùng và dữ liệu cần thiết để xác minh mật khẩu an toàn trong suốt vòng đời tài khoản.

Runbook giúp đội phát triển, vận hành và bảo mật xử lý các tác vụ thường gặp theo cùng một trình tự, biết cần kiểm tra gì trước khi thay đổi, cách nhận biết thao tác thành công và cách phản ứng khi có dấu hiệu lộ lọt. Mỗi thao tác phải có người chịu trách nhiệm, phạm vi ảnh hưởng, dấu vết kiểm toán và phương án xử lý lỗi.

Phạm vi gồm:

- Tạo tài khoản và lưu password hash mới.
- Xác minh mật khẩu trong luồng đăng nhập.
- Đổi mật khẩu khi người dùng đã đăng nhập.
- Reset mật khẩu qua kênh khôi phục đã xác minh.
- Nâng cấp hash cũ khi người dùng đăng nhập hoặc khi chính sách thay đổi.
- Quản lý pepper nếu hệ thống có sử dụng.
- Xử lý nghi ngờ lộ cơ sở dữ liệu hash hoặc bí mật liên quan.
- Khôi phục dịch vụ sau sự cố, vô hiệu hóa tài khoản và kết thúc vòng đời credential.

Runbook này không thay thế quy trình quản lý danh tính, phê duyệt quyền truy cập, ứng phó sự cố hoặc quản lý khóa chung của tổ chức. Khi thao tác chạm đến các quy trình đó, hãy phối hợp với chủ sở hữu tương ứng và tuân thủ quy trình đang có hiệu lực.

## Phân loại dữ liệu xác thực

Trước khi vận hành, cần phân biệt các loại dữ liệu để áp dụng cách bảo vệ đúng:

| Dữ liệu | Cách xử lý |
|---|---|
| Mật khẩu người dùng | Chỉ tồn tại trong bộ nhớ trong thời gian cần thiết để xác minh hoặc tạo hash; không ghi log, không lưu bản rõ |
| Password hash và salt | Lưu trong kho dữ liệu xác thực có kiểm soát truy cập; hash cần định dạng tự mô tả để biết thuật toán và tham số |
| Pepper | Nếu sử dụng, lưu tách khỏi cơ sở dữ liệu trong secret manager, KMS hoặc HSM; hạn chế quyền truy cập và có kế hoạch khôi phục |
| Token reset hoặc mã xác minh | Là thông tin xác thực tạm thời; sinh ngẫu nhiên, giới hạn mục đích và thời hạn, chỉ lưu digest khi phù hợp |
| Session cookie và refresh token | Bảo vệ như bearer credential; hỗ trợ thu hồi, giới hạn thời hạn và không ghi giá trị vào log |
| Credential kết nối dịch vụ hoặc cơ sở dữ liệu | Quản lý trong kho bí mật riêng, cấp quyền tối thiểu và luân chuyển theo quy trình quản lý secret |

Password hash không phải mật khẩu có thể giải mã. Khi cần đổi hoặc khôi phục mật khẩu, hệ thống nhận mật khẩu mới từ người dùng rồi tạo hash mới. Không có thao tác vận hành hợp lệ nào cần giải mã hash cũ để lấy lại mật khẩu.

Salt là giá trị ngẫu nhiên riêng cho mỗi mật khẩu, được lưu cùng hash để phục vụ xác minh. Salt không cần giữ bí mật. Pepper là bí mật bổ sung tùy chọn; nếu dùng, nó phải được lưu tách khỏi kho hash và không được nhúng trực tiếp vào mã nguồn hay file cấu hình công khai.

## Nguyên tắc vận hành bắt buộc

1. Dùng thư viện password hashing được duy trì và cấu hình đã được phê duyệt. Ưu tiên Argon2id khi nền tảng hỗ trợ; lựa chọn bcrypt, scrypt hoặc PBKDF2 cần có căn cứ tương thích và cấu hình đã kiểm thử.
2. Sinh salt mới bằng CSPRNG cho mỗi mật khẩu. Để thư viện quản lý salt và định dạng hash nếu API của thư viện hỗ trợ.
3. Lưu đầy đủ thuật toán, phiên bản và tham số cần thiết trong chuỗi hash hoặc metadata được liên kết an toàn với bản ghi.
4. Chọn chi phí tính toán dựa trên benchmark ở môi trường gần với sản xuất, cân bằng khả năng chống dò đoán ngoại tuyến với độ trễ đăng nhập và năng lực xử lý.
5. Dùng API xác minh của thư viện. Không tự so sánh chuỗi hash, không tự viết thuật toán và không dùng hash nhanh như SHA-256 trực tiếp để lưu mật khẩu.
6. Không ghi mật khẩu, hash, token reset, session token, pepper hoặc khóa bí mật vào log, ticket, trace hay báo cáo hỗ trợ.
7. Thay đổi dữ liệu xác thực phải có kiểm soát đồng thời. Không để hai yêu cầu đăng nhập hoặc reset ghi đè thay đổi mới hơn.
8. Kiểm soát quyền truy cập cơ sở dữ liệu hash và bản sao lưu. Một bản dump hash bị lấy cắp có thể bị dò đoán ngoại tuyến mà không cần đi qua giới hạn đăng nhập của ứng dụng.
9. Theo dõi cả bảo mật và khả năng phục vụ: tỷ lệ đăng nhập thành công, độ trễ xác minh, lỗi thư viện, số hash cũ còn lại và dấu hiệu lạm dụng.
10. Mọi thay đổi thuật toán, tham số, thư viện hoặc pepper phải có người phê duyệt, kế hoạch triển khai, tiêu chí thành công và phương án quay lui đã đánh giá.

## Sơ đồ vòng đời credential

~~~mermaid
flowchart TD
    A[Tạo tài khoản hoặc đặt mật khẩu] --> B[Sinh salt và tạo password hash]
    B --> C[Lưu hash cùng metadata]
    C --> D[Người dùng đăng nhập]
    D --> E[Xác minh bằng thư viện]
    E -->|Sai| F[Từ chối và ghi sự kiện an toàn]
    E -->|Đúng| G{Hash còn đạt chính sách?}
    G -->|Có| H[Cấp phiên theo chính sách]
    G -->|Không| I[Tạo hash mới từ mật khẩu vừa xác minh]
    I --> J[Cập nhật có điều kiện]
    J --> H
    H --> K[Đổi, reset hoặc thu hồi khi cần]
    K --> B
~~~

Các trạng thái trong sơ đồ là các giai đoạn logic. Một hệ thống có thể dùng nhiều dịch vụ hoặc kho dữ liệu khác nhau, nhưng trách nhiệm xác minh, ghi nhận và thu hồi phải được xác định rõ.

## Chuẩn bị trước khi thực hiện thao tác

Trước mỗi thay đổi credential, người vận hành cần xác định:

- Môi trường và dịch vụ bị tác động: phát triển, kiểm thử, staging hay production.
- Tài khoản hoặc nhóm tài khoản liên quan; tránh dùng truy vấn diện rộng khi chỉ cần xử lý một người dùng.
- Mục đích thao tác: tạo mới, đổi mật khẩu, reset, nâng cấp hash, xử lý sự cố hay vô hiệu hóa.
- Quyền thực hiện và phê duyệt cần thiết; các thao tác hàng loạt hoặc ảnh hưởng tài khoản đặc quyền cần mức kiểm soát cao hơn.
- Phiên bản ứng dụng, thư viện password hashing, thuật toán và tham số hiện hành.
- Tình trạng backup, khả năng khôi phục và cách theo dõi kết quả.
- Kênh liên lạc với chủ sở hữu dịch vụ và đội ứng phó sự cố khi có bất thường.

Không yêu cầu người dùng gửi mật khẩu qua chat, email hoặc ticket để hỗ trợ thao tác. Khi cần kiểm thử, dùng tài khoản thử nghiệm và mật khẩu giả lập được quản lý an toàn.

## Runbook 1: Tạo tài khoản hoặc đặt mật khẩu lần đầu

**Khi sử dụng:** Người dùng đăng ký tài khoản, được cấp tài khoản mới hoặc hoàn tất bước thiết lập mật khẩu ban đầu.

**Thực hiện:**

1. Xác minh luồng tạo tài khoản đã xác thực và chuẩn hóa định danh theo quy tắc của hệ thống.
2. Kiểm tra mật khẩu mới theo chính sách hiện hành, bao gồm độ dài tối thiểu/tối đa và kiểm tra mật khẩu phổ biến hoặc đã bị lộ nếu hệ thống hỗ trợ.
3. Gọi API tạo hash của thư viện với cấu hình được phê duyệt. Thư viện phải sinh salt mới cho bản ghi này.
4. Lưu password hash và metadata cần thiết vào bản ghi tài khoản. Không lưu mật khẩu bản rõ, không ghi nó vào sự kiện phân tích.
5. Đảm bảo thao tác tạo tài khoản và lưu hash có tính nhất quán; nếu lưu thất bại, không để lại một tài khoản ở trạng thái có thể đăng nhập mà thiếu credential hợp lệ.
6. Ghi sự kiện tạo hoặc thiết lập credential bằng mã tài khoản nội bộ phù hợp và thời điểm thao tác, không ghi nội dung bí mật.
7. Trả phản hồi rõ ràng cho người dùng và yêu cầu xác minh kênh liên hệ nếu chính sách đăng ký yêu cầu.

**Xác nhận hoàn tất:** Người dùng có thể đăng nhập bằng mật khẩu vừa thiết lập; mật khẩu sai bị từ chối; bản ghi chỉ chứa hash theo định dạng được phê duyệt; log không chứa mật khẩu.

**Nếu thất bại:** Không thử lưu mật khẩu bản rõ như phương án dự phòng. Giữ tài khoản ở trạng thái chưa kích hoạt hoặc yêu cầu người dùng thử lại qua luồng an toàn. Ghi mã lỗi vận hành không chứa dữ liệu nhạy cảm và chuyển đội phụ trách nếu lỗi thư viện hoặc kho dữ liệu kéo dài.

## Runbook 2: Xác minh mật khẩu khi đăng nhập

**Khi sử dụng:** Người dùng gửi thông tin đăng nhập để truy cập hệ thống.

**Thực hiện:**

1. Chuẩn hóa định danh và áp dụng rate limiting theo tài khoản, địa chỉ IP, thiết bị hoặc tín hiệu rủi ro. Không chỉ dựa vào một chiều giới hạn.
2. Tra cứu bản ghi tài khoản và trạng thái cho phép đăng nhập. Phản hồi cho định danh không tồn tại, mật khẩu sai hoặc tài khoản không được phép đăng nhập cần tránh tiết lộ chi tiết cho người ngoài.
3. Với tài khoản tồn tại, lấy chuỗi hash đã lưu và gọi API verify của thư viện bằng mật khẩu người dùng vừa gửi.
4. Với tài khoản không tồn tại, có thể thực hiện phép tính giả có chi phí tương đương để giảm chênh lệch thời gian phản hồi, tùy thiết kế và ngân sách tài nguyên.
5. Nếu xác minh thất bại, từ chối đăng nhập, tăng bộ đếm hoặc tín hiệu phát hiện lạm dụng và trả thông báo chung. Không ghi mật khẩu hoặc hash vào log.
6. Nếu xác minh thành công, kiểm tra tài khoản còn hoạt động và các yêu cầu xác thực bổ sung như MFA.
7. Kiểm tra hash có cần nâng cấp không bằng API của thư viện. Nếu cần, thực hiện Runbook 5 sau khi xác minh thành công.
8. Chỉ cấp session hoặc refresh token sau khi toàn bộ điều kiện đăng nhập đạt yêu cầu.

**Xác nhận hoàn tất:** Mật khẩu đúng được xác minh; mật khẩu sai không tạo phiên; giới hạn đăng nhập và MFA vẫn được áp dụng; log chỉ chứa sự kiện và metadata cần thiết.

**Nếu độ trễ tăng bất thường:** Kiểm tra CPU, bộ nhớ, độ trễ kho dữ liệu, số phép xác minh đồng thời và thay đổi tham số gần đây. Áp dụng giới hạn tải ở tầng đăng nhập để bảo vệ dịch vụ. Không giảm chi phí hash trên production một cách tùy tiện khi chưa đánh giá rủi ro và chưa có phê duyệt.

## Runbook 3: Đổi mật khẩu khi người dùng đã đăng nhập

**Khi sử dụng:** Người dùng muốn đổi mật khẩu từ trang cài đặt tài khoản.

**Thực hiện:**

1. Yêu cầu phiên đăng nhập hợp lệ và xác minh lại danh tính theo mức rủi ro, ví dụ yêu cầu mật khẩu hiện tại hoặc MFA gần đây.
2. Kiểm tra CSRF, nguồn yêu cầu và giới hạn tốc độ cho thao tác thay đổi credential.
3. Xác minh mật khẩu hiện tại với password hash đang lưu bằng API của thư viện.
4. Kiểm tra mật khẩu mới theo chính sách và tránh mật khẩu trùng với danh sách phổ biến hoặc đã bị lộ.
5. Tạo hash mới bằng cấu hình hiện hành và salt mới.
6. Cập nhật bản ghi có điều kiện dựa trên phiên bản hoặc giá trị hash đã đọc để tránh ghi đè một thay đổi đồng thời.
7. Thu hồi các session và refresh token khác theo chính sách. Nếu giữ phiên hiện tại, cần có lý do và hành vi được xác định rõ.
8. Gửi thông báo bảo mật đến kênh liên hệ đã xác minh và ghi nhận sự kiện đổi mật khẩu.

**Xác nhận hoàn tất:** Mật khẩu mới đăng nhập được; mật khẩu cũ không còn được chấp nhận; session cũ được xử lý đúng chính sách; thông báo được gửi mà không chứa bí mật.

**Nếu cập nhật đồng thời thất bại:** Đọc lại trạng thái tài khoản và yêu cầu người dùng thực hiện lại thao tác nếu cần. Không tự động ghi đè hash vừa được một yêu cầu khác cập nhật.

## Runbook 4: Reset mật khẩu qua kênh khôi phục

**Khi sử dụng:** Người dùng quên mật khẩu hoặc cần đặt lại sau một quyết định bảo mật.

**Thực hiện:**

1. Tiếp nhận yêu cầu qua giao diện chính thức. Trả cùng thông báo cho tài khoản tồn tại và không tồn tại để hạn chế dò tài khoản.
2. Áp dụng giới hạn theo định danh, IP, thiết bị và tổng lưu lượng; không khóa tài khoản chỉ vì có nhiều yêu cầu reset.
3. Chỉ gửi liên kết đến kênh khôi phục đã xác minh. Sinh token ngẫu nhiên bằng CSPRNG, gắn với đúng tài khoản, mục đích và thời hạn.
4. Chỉ lưu digest của token trong cơ sở dữ liệu. Token nguyên bản chỉ được cung cấp cho người dùng qua kênh khôi phục và không được ghi vào log.
5. Khi nhận yêu cầu hoàn tất, kiểm tra token đúng mục đích, còn hạn, chưa dùng và chưa bị thu hồi.
6. Kiểm tra mật khẩu mới, tạo hash bằng cấu hình hiện hành và salt mới.
7. Trong transaction, tiêu thụ token có điều kiện, cập nhật hash và thu hồi các token reset khác. Chỉ một yêu cầu đồng thời được phép thành công.
8. Thu hồi session và refresh token theo chính sách, giữ nguyên MFA đã đăng ký và gửi thông báo thay đổi mật khẩu.

**Xác nhận hoàn tất:** Token chỉ dùng được một lần; token hết hạn hoặc đã dùng bị từ chối; mật khẩu mới hoạt động; phiên cũ được thu hồi đúng chính sách.

**Nếu người dùng mất kênh khôi phục:** Chuyển sang quy trình xác minh danh tính riêng của tổ chức. Không bỏ qua xác minh dựa trên yêu cầu qua điện thoại, thông tin cá nhân dễ tìm hoặc sự thúc giục của người yêu cầu.

## Runbook 5: Nâng cấp hash khi người dùng đăng nhập

**Khi sử dụng:** Hash hiện tại vẫn xác minh được nhưng thuật toán, phiên bản thư viện hoặc tham số đã thấp hơn chính sách đang áp dụng.

**Thực hiện:**

1. Chỉ bắt đầu sau khi thư viện xác minh hash cũ thành công.
2. Dùng API của thư viện để kiểm tra hash có cần rehash hay không. Không tự phân tích chuỗi hash bằng logic riêng.
3. Nếu cần, tạo hash mới từ mật khẩu vừa được xác minh, sử dụng thuật toán và tham số hiện hành cùng salt mới.
4. Cập nhật bản ghi có điều kiện: chỉ thay thế nếu hash hiện tại vẫn bằng hash đã được xác minh. Điều này tránh một yêu cầu đăng nhập cũ ghi đè mật khẩu vừa đổi hoặc reset.
5. Nếu cập nhật thất bại vì bản ghi đã thay đổi, không ghi đè. Có thể tiếp tục phiên đăng nhập theo kết quả xác minh và chính sách phiên, nhưng cần đảm bảo credential mới hơn không bị thay thế.
6. Tăng bộ đếm tổng hợp cho số hash được nâng cấp và ghi nhận lỗi theo loại, không ghi hash.

**Xác nhận hoàn tất:** Bản ghi mới xác minh được cùng mật khẩu; hash mới dùng cấu hình hiện hành; thao tác không làm thay đổi mật khẩu người dùng.

**Nếu hash cũ không còn được thư viện hỗ trợ:** Không tự viết bộ giải mã hoặc xác minh. Đưa trường hợp vào kế hoạch khôi phục có kiểm soát, có thể yêu cầu reset mật khẩu sau khi xác minh quyền kiểm soát tài khoản.

## Runbook 6: Thay đổi thuật toán hoặc tham số password hashing

**Khi sử dụng:** Tổ chức nâng cấp từ bcrypt, scrypt hoặc PBKDF2 sang cấu hình mới; tăng chi phí; cập nhật phiên bản thư viện; hoặc điều chỉnh cấu hình theo năng lực hạ tầng.

**Trước khi thay đổi:**

- Xác định chính sách đích, thuật toán và tham số được phê duyệt.
- Benchmark trên phần cứng và tải gần với production, bao gồm độ trễ p50/p95/p99, bộ nhớ, CPU và số yêu cầu đồng thời.
- Kiểm tra giới hạn của thư viện, định dạng hash, tương thích dữ liệu cũ và hành vi đối với mật khẩu dài.
- Xác định cách nâng cấp hash sau đăng nhập, cách xử lý tài khoản không hoạt động và tỷ lệ bản ghi cũ dự kiến còn lại.
- Đảm bảo mọi phiên bản ứng dụng đang chạy có thể đọc định dạng hash được tạo bởi phiên bản mới trong giai đoạn triển khai.
- Chuẩn bị dashboard, cảnh báo, cửa sổ triển khai và người có quyền quyết định dừng rollout.

**Triển khai:**

1. Phát hành thư viện có thể xác minh định dạng cũ và tạo định dạng mới.
2. Bật cấu hình tạo hash mới theo từng môi trường hoặc nhóm lưu lượng nhỏ.
3. Theo dõi độ trễ, lỗi xác minh, lỗi tạo hash, CPU, bộ nhớ và tỷ lệ đăng nhập thành công.
4. Mở rộng dần khi số liệu nằm trong ngưỡng đã duyệt.
5. Cho phép nâng cấp hash cũ sau đăng nhập thành công và theo dõi số lượng còn lại.
6. Xử lý tài khoản không hoạt động theo thời hạn và chính sách đã phê duyệt; không giả định rằng mọi hash cũ sẽ tự biến mất.
7. Khi đạt tiêu chí hoàn tất, loại bỏ đường tạo hash cũ và cập nhật tài liệu vận hành.

**Điều kiện dừng rollout:** Tỷ lệ lỗi xác minh tăng bất thường, độ trễ vượt ngưỡng dịch vụ, tài nguyên cạn, lỗi tương thích định dạng hoặc phát hiện thư viện có vấn đề bảo mật. Khi dừng, giữ khả năng xác minh các định dạng đã tồn tại. Không xóa metadata hoặc ghi đè hàng loạt hash để quay lui.

Việc quay lui phiên bản ứng dụng không được làm mất khả năng xác minh hash mới đã tạo. Trước rollout phải kiểm tra tương thích ngược và có kế hoạch khắc phục nếu phiên bản cũ không hiểu định dạng mới.

## Runbook 7: Quản lý pepper

**Khi sử dụng:** Hệ thống có bổ sung pepper như một lớp bảo vệ ngoài salt.

Pepper là bí mật có phạm vi ảnh hưởng rộng hơn salt. Nếu pepper bị lộ cùng bản sao hash, lợi ích bổ sung của nó có thể mất đi. Vì vậy:

1. Lưu pepper trong secret manager, KMS hoặc HSM phù hợp; không đặt trong cùng cơ sở dữ liệu với password hash.
2. Cấp quyền đọc pepper cho đúng dịch vụ và danh tính workload cần thiết. Ưu tiên truy cập qua cơ chế quản lý danh tính máy thay vì phân phối file bí mật.
3. Theo dõi việc truy cập và thay đổi quyền đối với secret; không ghi giá trị secret vào log.
4. Có kế hoạch khôi phục dịch vụ nếu secret manager không khả dụng. Không tạo đường dự phòng bỏ qua pepper mà không có đánh giá và phê duyệt.
5. Khi cần luân chuyển pepper, xác định chính xác cách pepper tham gia vào quy trình hash. Nếu không thể tính lại hash mới khi thiếu mật khẩu gốc, cần hỗ trợ nhiều phiên bản pepper trong giai đoạn chuyển tiếp và nâng cấp hash khi người dùng đăng nhập, hoặc yêu cầu reset cho tài khoản chưa được nâng cấp.
6. Sau khi xác nhận các bản ghi cũ đã được chuyển đổi hoặc xử lý, thu hồi phiên bản pepper cũ theo kế hoạch và lưu bằng chứng.

**Khi pepper bị nghi lộ:** Kích hoạt đánh giá sự cố, hạn chế quyền truy cập secret, kiểm tra dấu vết sử dụng, đánh giá khả năng kết hợp với dữ liệu hash bị lộ và lập kế hoạch rehash hoặc reset. Không cho rằng thay giá trị pepper trong kho bí mật sẽ tự động cập nhật các hash hiện có.

## Runbook 8: Nghi ngờ lộ password hash hoặc dữ liệu xác thực

**Tín hiệu kích hoạt:** Cơ sở dữ liệu hoặc bản sao lưu bị truy cập trái phép; hash xuất hiện trong log, ticket hoặc kho mã; tài khoản dịch vụ đọc dữ liệu xác thực có dấu hiệu bị chiếm; pepper hoặc khóa liên quan bị lộ; có dấu hiệu dò đoán hàng loạt hoặc chiếm tài khoản.

**Xử lý ban đầu:**

1. Mở sự cố an ninh và thông báo đội ứng phó sự cố, chủ sở hữu dịch vụ, bảo mật và các bên chịu trách nhiệm theo quy trình.
2. Bảo toàn log, metadata truy cập, thời gian, nguồn truy cập và dấu vết thay đổi. Không sao chép hash hoặc bí mật vào ticket trao đổi thông thường.
3. Giới hạn hoặc thu hồi quyền truy cập trái phép; cô lập thành phần bị xâm nhập khi cần và theo quyết định ứng phó.
4. Xác định loại dữ liệu bị lộ: chỉ password hash, cả pepper, token reset, session token, thông tin định danh hay dữ liệu khác.
5. Đánh giá số tài khoản, mức đặc quyền, thuật toán và tham số hash, khả năng truy cập bản sao lưu và khoảng thời gian kẻ tấn công có quyền truy cập.
6. Thu hồi session và refresh token có nguy cơ bị lộ. Thu hồi reset token đang hiệu lực nếu có khả năng bị truy cập.
7. Quyết định yêu cầu reset bắt buộc, ưu tiên tài khoản đặc quyền hoặc tài khoản có dấu hiệu bị chiếm. Kế hoạch phải xét đến khả năng kẻ tấn công dò đoán ngoại tuyến.
8. Nếu pepper hoặc secret quản lý khóa bị lộ, thực hiện quy trình luân chuyển có kiểm soát và đánh giá lại các hash phụ thuộc vào secret đó.
9. Theo dõi đăng nhập bất thường, yêu cầu reset, lỗi xác minh và dấu hiệu chiếm tài khoản trong giai đoạn sau sự cố.
10. Lưu quyết định, người phê duyệt, thời điểm và bằng chứng khắc phục theo quy trình ứng phó sự cố.

**Lưu ý:** Thay đổi mật khẩu hoặc pepper không xóa được bản hash đã bị đánh cắp. Hash đã lộ vẫn có thể bị dò đoán ngoại tuyến. Rate limiting tại màn hình đăng nhập không ngăn được việc thử đoán trên bản sao dữ liệu. Cần đánh giá nguy cơ dựa trên thuật toán, tham số, chất lượng mật khẩu, việc lộ pepper và mức độ quan trọng của tài khoản.

## Runbook 9: Khôi phục từ backup

**Khi sử dụng:** Khôi phục cơ sở dữ liệu xác thực sau lỗi dữ liệu, sự cố hạ tầng hoặc diễn tập khôi phục.

**Thực hiện:**

1. Xác minh nguồn backup, thời điểm tạo, tính toàn vẹn và quyền truy cập của người thực hiện.
2. Khôi phục vào môi trường được kiểm soát, giới hạn quyền đọc và không đưa dữ liệu xác thực vào môi trường phát triển dùng chung.
3. Đảm bảo phiên bản ứng dụng và thư viện hiện tại có thể xác minh các định dạng hash trong backup.
4. Đối chiếu thời điểm backup với các thay đổi credential, sự kiện reset, thu hồi session và sự cố bảo mật xảy ra sau thời điểm đó.
5. Nếu backup cũ có thể khôi phục token reset đã bị thu hồi hoặc mật khẩu cũ, áp dụng chính sách vô hiệu hóa token và session liên quan trước khi mở dịch vụ.
6. Nếu có sự cố lộ dữ liệu, không đưa bản backup bị ảnh hưởng trở lại production trước khi hoàn tất đánh giá và biện pháp ứng phó.
7. Kiểm tra đăng nhập bằng tài khoản thử nghiệm được phê duyệt, xác minh hash đúng/sai và kiểm tra quyền truy cập dữ liệu.
8. Ghi nhận RPO/RTO thực tế, sai lệch dữ liệu và các thao tác khắc phục.

**Xác nhận hoàn tất:** Dịch vụ xác minh credential đúng; token và session đã hết hiệu lực theo yêu cầu; quyền truy cập kho dữ liệu đúng; không có dữ liệu bí mật bị xuất vào log hoặc môi trường không phù hợp.

## Runbook 10: Vô hiệu hóa và kết thúc vòng đời tài khoản

**Khi sử dụng:** Nhân viên rời tổ chức, tài khoản bị xâm phạm, tài khoản không còn nhu cầu hoặc chủ sở hữu yêu cầu xóa theo chính sách.

**Thực hiện:**

1. Xác minh yêu cầu và thẩm quyền thực hiện; với tài khoản đặc quyền, phối hợp chủ sở hữu hệ thống.
2. Vô hiệu hóa đăng nhập hoặc chuyển trạng thái tài khoản theo chính sách.
3. Thu hồi session, refresh token, reset token và credential liên quan.
4. Thu hồi quyền truy cập hệ thống, nhóm, API và tài nguyên khác theo quy trình quản lý danh tính.
5. Xác định nghĩa vụ lưu giữ dữ liệu. Xóa hoặc ẩn danh bản ghi xác thực khi được phép và khi hết nhu cầu lưu giữ.
6. Nếu tài khoản dùng chung hoặc credential dịch vụ, xác định người dùng và hệ thống phụ thuộc trước khi thu hồi để tránh gián đoạn ngoài dự kiến.
7. Ghi nhận người yêu cầu, người phê duyệt, thời điểm vô hiệu hóa và kết quả kiểm tra.

Không coi việc xóa password hash là đủ để kết thúc vòng đời tài khoản. Cần thu hồi các phiên và credential khác có thể tiếp tục cấp quyền truy cập.

## Giám sát và cảnh báo vận hành

Các chỉ số nên được tổng hợp theo dịch vụ và môi trường, không chứa dữ liệu bí mật:

| Chỉ số | Mục đích |
|---|---|
| Độ trễ xác minh password hash p50/p95/p99 | Phát hiện cấu hình quá tốn tài nguyên hoặc suy giảm hiệu năng |
| Tỷ lệ xác minh thất bại và đăng nhập thất bại theo khoảng thời gian | Phát hiện lỗi triển khai, tấn công dò mật khẩu hoặc thay đổi bất thường |
| Số lượng hash theo thuật toán/phiên bản/tham số | Theo dõi tiến độ nâng cấp và phát hiện cấu hình cũ còn tồn tại |
| Số hash được nâng cấp sau đăng nhập | Đo tiến độ chuyển đổi theo thời gian |
| Tỷ lệ lỗi tạo hash và lỗi xác minh | Phát hiện lỗi thư viện, cấu hình hoặc dữ liệu |
| Số yêu cầu reset, tỷ lệ token hết hạn và số yêu cầu bị giới hạn | Phát hiện lạm dụng và đánh giá trải nghiệm khôi phục |
| Tỷ lệ reset thành công và thời gian hoàn tất | Tìm điểm gây khó khăn cho người dùng |
| Sự kiện truy cập kho hash, backup và pepper | Phát hiện truy cập bất thường hoặc thay đổi quyền |

Thiết lập ngưỡng dựa trên đường cơ sở của hệ thống và mục tiêu dịch vụ. Cảnh báo cần chỉ rõ dịch vụ, môi trường, khoảng thời gian, mức độ ảnh hưởng và hướng dẫn xử lý; tránh đưa hash hoặc token vào nội dung cảnh báo.

## Bằng chứng vận hành cần lưu

Mỗi thay đổi credential quan trọng cần có dấu vết đủ để tái dựng quyết định:

- Mã yêu cầu hoặc sự cố, dịch vụ và môi trường.
- Người thực hiện, người phê duyệt và thời điểm.
- Phạm vi tài khoản hoặc nhóm bị tác động, ưu tiên dùng số liệu tổng hợp.
- Phiên bản thư viện, thuật toán và tham số trước/sau thay đổi.
- Kết quả benchmark, kiểm thử xác minh và kiểm thử tương thích khi thay đổi thuật toán.
- Kết quả rollout, số hash còn lại theo định dạng cũ và các lỗi đã xử lý.
- Bằng chứng thu hồi session, reset token hoặc quyền truy cập khi cần.
- Kết quả kiểm tra log, backup và quyền truy cập để xác nhận không làm lộ dữ liệu xác thực.

Không lưu mật khẩu, hash thực, token nguyên bản, pepper hoặc khóa bí mật trong hồ sơ bằng chứng. Nếu cần điều tra dữ liệu xác thực, sử dụng kênh điều tra có kiểm soát truy cập và tuân thủ quy trình ứng phó sự cố.

## Mẫu checklist cho một thay đổi credential

~~~text
Yêu cầu: ______________________________
Dịch vụ / môi trường: __________________
Loại thao tác: tạo mới / đổi / reset / rehash / luân chuyển / thu hồi
Phạm vi tài khoản: _____________________
Người thực hiện: _______________________
Người phê duyệt: _______________________

Trước thao tác
[ ] Xác minh yêu cầu và thẩm quyền
[ ] Xác định phạm vi và tác động
[ ] Kiểm tra thuật toán, tham số và phiên bản thư viện
[ ] Kiểm tra backup, giám sát và phương án khôi phục
[ ] Xác định cách xử lý session, reset token và MFA

Sau thao tác
[ ] Xác minh kết quả đúng/sai bằng tài khoản thử nghiệm phù hợp
[ ] Xác nhận hash dùng cấu hình được phê duyệt
[ ] Xác nhận token và session được xử lý đúng chính sách
[ ] Kiểm tra log không chứa bí mật
[ ] Theo dõi lỗi, độ trễ và tỷ lệ đăng nhập
[ ] Lưu bằng chứng và cập nhật trạng thái yêu cầu

Kết quả: thành công / thất bại / cần theo dõi
Ghi chú không chứa bí mật: __________________________
~~~

## Khi nào cần dừng và chuyển cấp?

Dừng thao tác và chuyển chủ sở hữu hoặc đội ứng phó khi:

- Phát hiện hash, mật khẩu, token hoặc pepper bị ghi vào log, ticket hay kho mã.
- Không xác định được thuật toán hoặc định dạng hash của dữ liệu hiện có.
- Có dấu hiệu cơ sở dữ liệu hoặc backup bị truy cập trái phép.
- Tỷ lệ lỗi xác minh tăng đột ngột sau thay đổi.
- Không thể thu hồi session hoặc reset token theo chính sách.
- Pepper hoặc secret manager không khả dụng và phương án dự phòng chưa được phê duyệt.
- Yêu cầu reset hoặc đổi mật khẩu không có xác minh danh tính đủ tin cậy.
- Phạm vi thay đổi lớn hơn phạm vi đã phê duyệt hoặc xuất hiện tác động đến tài khoản đặc quyền.

Không tự giảm tiêu chuẩn hash, tắt MFA, bỏ qua xác minh reset hoặc xuất dữ liệu xác thực để khắc phục nhanh khi chưa có đánh giá và phê duyệt phù hợp.

## Tiêu chí hoàn thành runbook

Một thao tác credential chỉ được xem là hoàn tất khi hệ thống ở trạng thái nhất quán, người dùng hoặc dịch vụ có thể tiếp tục hoạt động theo quyền được cấp, các credential cũ cần thu hồi đã bị vô hiệu hóa, và bằng chứng vận hành đã được lưu an toàn. Nếu còn lỗi hoặc rủi ro cần theo dõi, ghi rõ chủ sở hữu, thời hạn xử lý và điều kiện đóng; không đánh dấu hoàn tất chỉ vì lệnh cập nhật đã chạy thành công.
