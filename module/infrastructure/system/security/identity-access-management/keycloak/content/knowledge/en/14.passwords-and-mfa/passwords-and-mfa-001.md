# Password policy và kiểm soát mật khẩu yếu

Password policy là tập quy tắc dùng khi tạo hoặc thay đổi mật khẩu. Trong Keycloak, nó giúp ngăn người dùng chọn những giá trị quá ngắn, dễ đoán, trùng thông tin danh tính hoặc nằm trong danh sách không được chấp nhận. Đây là một phần của hệ thống bảo vệ tài khoản, cần phối hợp với chống dò mật khẩu, MFA, quy trình khôi phục và quản lý phiên.

Một mật khẩu đáp ứng đủ chữ hoa, chữ thường, chữ số và ký tự đặc biệt vẫn có thể rất phổ biến. Ngược lại, một chuỗi dài do password manager sinh không nên bị từ chối chỉ vì thiếu một loại ký tự tùy ý. Mục tiêu là giảm khả năng bị đoán và tái sử dụng thông tin đã lộ, đồng thời giúp người dùng tạo được mật khẩu riêng cho dịch vụ.

Bài này giải thích cách lựa chọn quy tắc, cấu hình và kiểm tra chúng trong Keycloak ở cấp nền tảng danh tính. Nội dung không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Password policy giải quyết và không giải quyết điều gì?

| Nguy cơ | Kiểm soát liên quan |
|---|---|
| Chọn mật khẩu quá ngắn hoặc quá phổ biến | Độ dài tối thiểu và danh sách mật khẩu bị chặn |
| Dùng username hoặc email làm mật khẩu | Quy tắc so sánh với thông tin danh tính |
| Quay lại mật khẩu vừa bỏ | Lịch sử mật khẩu khi có nhu cầu phù hợp |
| Kẻ tấn công thử nhiều mật khẩu online | Giới hạn thử sai, phát hiện hành vi và kiểm soát lưu lượng |
| Database credential bị đánh cắp | Băm mật khẩu phù hợp và bảo vệ hệ thống lưu trữ |
| Người dùng nhập mật khẩu vào trang giả | Phương thức xác thực chống phishing và kiểm soát liên quan |
| Kẻ tấn công chiếm đường reset | Bảo vệ quy trình khôi phục và yếu tố dùng để khôi phục |

Một rule về độ dài không ngăn người dùng tái sử dụng cùng mật khẩu ở dịch vụ khác. Blocklist cũng không chứng minh mọi mật khẩu không nằm trong danh sách đều mạnh.

Cần coi kết quả “password policy passed” là đáp ứng các kiểm tra đã cấu hình, không phải một chứng nhận tuyệt đối về an toàn tài khoản.

## 2. Lựa chọn quy tắc theo hướng dẫn hiện hành

NIST SP 800-63B-4 yêu cầu tối thiểu 15 ký tự cho mật khẩu dùng như yếu tố duy nhất; khi mật khẩu chỉ được dùng trong MFA, mức tối thiểu có thể thấp hơn nhưng không dưới 8. NIST khuyến nghị cho phép độ dài tối đa ít nhất 64 ký tự và kiểm tra mật khẩu mới với blocklist. Đây là cơ sở kỹ thuật tham chiếu, không phải cấu hình mặc định tự có của Keycloak. Xem [Password Verifiers trong NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

NIST cũng không cho áp đặt quy tắc trộn loại ký tự hoặc bắt đổi mật khẩu định kỳ tùy ý; phải yêu cầu đổi khi có bằng chứng bị xâm phạm. Xem [FAQ triển khai Digital Identity Guidelines](https://pages.nist.gov/800-63-4-Implementation-Resources/faqs/index.html).

Khi dùng định hướng này, cần đọc đúng điều kiện “chỉ được dùng trong MFA”. Nếu hệ thống vẫn có một đường đăng nhập chỉ với mật khẩu, không lấy việc đã bật một tính năng OTP ở nơi khác để kết luận mọi tài khoản đều thuộc trường hợp MFA.

### Vì sao quy tắc thành phần dễ tạo cảm giác an toàn?

Một quy tắc “phải có chữ hoa, chữ số và dấu đặc biệt” có thể dẫn đến việc người dùng chọn cùng một mẫu quen thuộc với hậu tố theo năm. Kẻ tấn công cũng có thể ưu tiên những mẫu đó.

Do đó, không đánh giá chất lượng chỉ bằng số ô xanh trên giao diện. Độ dài, tính riêng cho từng dịch vụ, blocklist và hạn chế thử sai cần làm việc cùng nhau. NIST phân tích giới hạn của composition rules và vai trò của các kiểm soát khác trong [Strength of Passwords](https://pages.nist.gov/800-63-4/sp800-63b/passwords/).

## 3. Phạm vi password policy trong Keycloak

Password policy được cấu hình ở realm. Không giả định một client có Browser flow riêng thì tự có một password policy riêng.

| Loại danh tính | Câu hỏi cần đặt |
|---|---|
| Người dùng có mật khẩu local tại Keycloak | Mật khẩu mới được kiểm tra ở những đường tạo/đổi nào? |
| Người dùng từ thư mục liên kết | Keycloak và thư mục áp dụng chính sách nào, ở bước nào? |
| Đăng nhập qua IdP bên ngoài | Mật khẩu có được tạo và kiểm tra ở IdP thay vì Keycloak không? |
| Tài khoản không dùng mật khẩu | Những quy tắc mật khẩu nào thực sự tham gia? |
| Nhiều tenant dùng chung realm | Có đang chia sẻ cùng baseline và cách quản trị không? |

Đăng nhập broker thành công không có nghĩa mật khẩu ở IdP ngoài đã được kiểm tra theo password policy của realm Keycloak. Nếu Keycloak không tiếp nhận và quản lý mật khẩu đó, phải xác minh chính sách tại hệ thống nguồn.

Với LDAP hoặc hệ thống liên kết khác, cần kiểm thử cả cập nhật mật khẩu và điều kiện provider. Không suy ra một rule ở giao diện Keycloak đã thay đổi chính sách trong mọi thư mục doanh nghiệp.

Nếu các client trong cùng realm có mức nhạy cảm khác nhau, có thể dùng chung một baseline mật khẩu phù hợp và bổ sung yêu cầu MFA/độ mới xác thực cho client nhạy cảm. Không dùng khác biệt trải nghiệm login để che một sự khác biệt chính sách mật khẩu chưa được hỗ trợ.

## 4. Nhóm quy tắc trong Keycloak

Các quy tắc thường gặp có mục đích khác nhau:

| Nhóm | Ví dụ cấu hình | Điều cần hiểu |
|---|---|---|
| Độ dài | Giới hạn tối thiểu và tối đa theo bản hỗ trợ | Phải cho phép passphrase/password manager, có giới hạn xử lý hợp lý |
| Trùng danh tính | Not username, Not email | So sánh với thông tin được định nghĩa, không tự là bộ phát hiện mọi biến thể |
| Danh sách chặn | Password blacklist | Chặn giá trị trong dữ liệu đã triển khai |
| Lịch sử | Not recently used, giới hạn theo ngày nếu có | Ngăn quay về giá trị đã lưu trong phạm vi cấu hình |
| Tuổi mật khẩu | Expire password | Buộc thay sau thời gian cấu hình, khác thời hạn phiên |
| Thành phần hoặc mẫu | Chữ số, hoa/thường, ký tự đặc biệt, biểu thức mẫu | Công cụ có sẵn không đồng nghĩa nên bật làm mặc định |
| Lưu trữ verifier | Thuật toán băm, tham số chi phí | Bảo vệ khi credential bị lộ, khác kiểm tra mật khẩu dễ đoán |

Keycloak mô tả Not username và Not email là không cho mật khẩu bằng username hoặc email. Không suy ra hai rule đó sẽ chặn mọi mật khẩu chứa một phần username, tên công ty hay hậu tố năm. Xem [Password policy types của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_password-policies).

Lịch sử mật khẩu cũng không ngăn một người dùng chọn một biến thể dễ đoán chưa có trong lịch sử. Khi có yêu cầu lịch sử, dùng nó cho mục tiêu rõ ràng thay vì coi là thay thế blocklist.

## 5. Một baseline minh họa

Giả sử nền tảng học tập có tài khoản local và một số đường còn dùng mật khẩu như yếu tố duy nhất. Đội thiết kế chọn baseline dưới đây để thử nghiệm:

```text
Độ dài tối thiểu: 15 ký tự
Độ dài tối đa: cho phép ít nhất 64 ký tự, được kiểm thử toàn chuỗi
Danh sách chặn: mật khẩu phổ biến, đã lộ và giá trị dự đoán theo dịch vụ
Không cho mật khẩu bằng username hoặc email
Không ép đủ bốn loại ký tự làm quy tắc mặc định
Không bắt đổi định kỳ chỉ vì thời gian trôi qua
Đổi bắt buộc khi có bằng chứng xâm phạm hoặc đợt chuyển đổi có chủ đích
```

Đây là bản mô tả chính sách, không phải chuỗi cấu hình để import nguyên văn. Cần chuyển từng mục thành rule thực tế của bản Keycloak và xác minh các giới hạn của những hệ thống cùng tham gia.

Không đặt độ dài tối đa tùy tiện rất thấp vì form của ứng dụng có giới hạn cũ. Cũng không bỏ mọi giới hạn kích thước: request và xử lý băm vẫn phải chịu giới hạn tài nguyên phù hợp.

### Passphrase và password manager

Cho phép người dùng dùng một mật khẩu riêng, dài và được lưu bằng password manager. Form nên hoạt động với autofill, paste và những ký tự đã cam kết hỗ trợ. Đừng thêm mã frontend tự cắt ngắn hoặc sửa nội dung trước khi gửi.

Với Unicode, kiểm thử cách đếm độ dài và biểu diễn ký tự qua các thiết bị. Một ký tự nhìn giống nhau có thể có cách mã hóa khác. Nếu cần đáp ứng một chuẩn cụ thể, kiểm tra triển khai thực tế thay vì chỉ nhìn nhãn “length” của rule.

Không công bố một passphrase ví dụ rồi dùng lại nó cho tài khoản production. Trong tài liệu kiểm thử, dùng dữ liệu tổng hợp và mục đích rõ ràng.

## 6. Triển khai Password blacklist

Trong giao diện Keycloak, tên tính năng là **Password blacklist**; về chức năng, đây là một blocklist các mật khẩu không được chấp nhận.

Theo tài liệu Keycloak, file văn bản dùng UTF-8, xuống dòng kiểu Unix, mỗi dòng một giá trị; việc so sánh không phân biệt hoa/thường. Giá trị policy là tên file; thư mục mặc định là `data/password-blacklists/` dưới thư mục Keycloak. Xem [Password blacklist](https://www.keycloak.org/docs/latest/server_admin/#_password-policies).

Ví dụ file **chỉ dùng trong phòng thử nghiệm**:

```text
LearningPortal2026!
WelcomeLearner123!
CompanyTraining123!
```

Các giá trị dài trong mẫu giúp kiểm tra riêng tác dụng của blocklist thay vì tất cả đều bị loại ngay bởi giới hạn độ dài. File này không đại diện một blocklist production đầy đủ.

### Nguồn dữ liệu và mục đích

Một blocklist cần có chủ sở hữu, nguồn dữ liệu và lịch cập nhật. Có thể bao gồm giá trị phổ biến, dữ liệu mật khẩu đã bị lộ từ nguồn được quản lý và những giá trị dự đoán gắn với dịch vụ.

Không tự biến nó thành danh sách cấm mọi từ xuất hiện trong một passphrase. Mục tiêu là chặn mật khẩu mà kẻ tấn công có khả năng thử, không làm người dùng sửa một cụm từ dài đến khi chọn một mẫu khó nhớ hơn nhưng vẫn dễ đoán.

Nếu dùng dữ liệu bên ngoài, quy trình chuẩn bị nên xử lý dữ liệu blocklist phù hợp; không gửi mật khẩu thô của người dùng đến một endpoint tùy ý để kiểm tra.

### Realm policy và file trên các node là hai phần triển khai

```mermaid
flowchart LR
    P[Realm chọn Password blacklist] --> N[Tên file được tham chiếu]
    N --> A[Node A có dữ liệu blocklist]
    N --> B[Node B có dữ liệu blocklist]
    N --> C[Node C có dữ liệu blocklist]
    A --> V[Kiểm tra mật khẩu khi tạo hoặc đổi]
    B --> V
    C --> V
```

Lưu policy tại realm chưa chứng minh mọi node nhìn thấy cùng dữ liệu. Trong cụm, cần triển khai file, quyền đọc, đường mount và phiên bản dữ liệu nhất quán. Một lần tạo mật khẩu thành công trên node A không xác nhận node B đã có blocklist.

Keycloak 26.6.0 bổ sung khả năng tự nạp lại khi danh sách mật khẩu bị chặn thay đổi. Vì vậy, quy trình cập nhật cần đối chiếu bản triển khai; không mặc định mọi bản cũ đều tự reload. Xem [ghi chú phát hành Keycloak 26.6.0](https://www.keycloak.org/2026/04/keycloak-2660-released).

Khi thay file, dùng cách cập nhật nguyên vẹn phù hợp hạ tầng, tránh để tiến trình đọc file mới được ghi một phần. Xác minh thời điểm dữ liệu có hiệu lực trên các node trước khi công bố hoàn thành.

## 7. Cấu hình policy và xác minh hành vi

Trong Admin Console, mở đúng realm, vào Authentication và khu vực Policies/Password policy theo phiên bản. Thêm từng rule cần thiết, nhập tham số rồi lưu.

Một lần triển khai nên ghi rõ:

```text
Realm mục tiêu
Phiên bản Keycloak
Các rule và giá trị được chọn
Tên và phiên bản dữ liệu blocklist
Các node đã nhận dữ liệu
Những đường tạo/đổi mật khẩu đã kiểm thử
Kế hoạch xử lý credential tồn tại từ trước
```

Không chỉ kiểm tra rule đã xuất hiện trên form. Thực hiện một lần đặt mật khẩu qua từng đường mà sản phẩm hỗ trợ và xác nhận server từ chối dữ liệu không hợp lệ.

Frontend có thể cung cấp phản hồi nhanh, nhưng không phải nơi duy nhất áp dụng policy. Nếu chỉ form tự kiểm tra, caller khác có thể đi qua đường API mà không chịu cùng quy tắc.

### Phân biệt nguyên nhân bị từ chối

Một chuỗi tổng hợp có thể vi phạm nhiều rule cùng lúc. Khi kiểm thử blocklist, chọn chuỗi đủ dài và không trùng username/email; khi kiểm thử độ dài, chọn chuỗi không nằm trong blocklist.

Không yêu cầu thông báo lỗi xuất hiện theo một thứ tự rule chưa được cam kết. Điều cần kiểm tra là giá trị không hợp lệ không được lưu và thông báo đủ rõ để người dùng chọn một mật khẩu khác.

## 8. Policy mới không tự sửa toàn bộ mật khẩu đang tồn tại

Keycloak lưu ý rằng sau khi thay password policy, credential của người dùng hiện có không tự trở thành phù hợp. Có thể dùng required action **Update Password** cho đối tượng cần chuyển đổi hoặc một cơ chế chuyển đổi có chủ đích khác. Xem [áp dụng chính sách cho người dùng hiện có](https://www.keycloak.org/docs/latest/server_admin/#_password-policies).

Ví dụ:

```text
Ngày 1:
  User A có mật khẩu cũ được tạo khi policy chưa có blocklist

Ngày 2:
  Realm bật blocklist

Kết luận không được suy ra:
  Mật khẩu cũ của A tự bị thay thế hoặc mọi phiên của A tự mất hiệu lực
```

Cần lập kế hoạch riêng cho đối tượng cũ:

1. Xác định nhóm và đường đăng nhập cần chuyển đổi.
2. Chuẩn bị đường đặt lại/đổi mật khẩu hoạt động với policy mới.
3. Thông báo và yêu cầu cập nhật theo phạm vi triển khai.
4. Xác minh người dùng không bị mắc vòng lặp cập nhật.
5. Kiểm tra trạng thái phiên và quyền offline riêng nếu thuộc yêu cầu an ninh.

Không thể đọc lại mật khẩu gốc từ hash để quét toàn bộ người dùng theo một blocklist mới. Nếu một quy trình kiểm tra tại thời điểm xác thực được triển khai, đó là một cơ chế riêng cần đánh giá và kiểm thử, không tự có chỉ vì đã thêm file.

Đợt chuyển đổi có chủ đích khác với bắt đổi định kỳ vô hạn. Nếu phát hiện credential bị lộ, ngoài thay mật khẩu còn cần xử lý phiên, token và đường khôi phục liên quan theo phạm vi sự cố.

## 9. Băm mật khẩu là lớp bảo vệ khác

Một mật khẩu yếu được băm đúng vẫn có thể bị dò nếu kẻ tấn công có verifier và ưu tiên thử giá trị đó. Ngược lại, mật khẩu khó đoán vẫn cần được lưu bằng cơ chế băm phù hợp.

Keycloak hỗ trợ cấu hình thuật toán băm và chi phí xử lý; các mặc định phụ thuộc bản và môi trường, bao gồm khác biệt FIPS. Ví dụ, Keycloak công bố Argon2 là mặc định cho triển khai non-FIPS từ bản 25.0.0. Xem [giới thiệu Argon2 trong Keycloak 25](https://www.keycloak.org/2024/06/keycloak-2500-released).

Không tự giảm chi phí băm chỉ để làm một benchmark đăng nhập nhanh hơn. Cũng không tăng tham số tùy ý mà chưa đo tài nguyên và độ trễ khi nhiều người cùng xác thực. Khả năng phục vụ login, reset và các đợt cập nhật credential cần nằm trong đánh giá vận hành.

Đổi thuật toán hoặc tham số không tự chứng minh mọi credential trong database đã được chuyển cùng lúc. Cần phân biệt cấu hình mong muốn, cách nâng cấp credential khi sử dụng và trạng thái những tài khoản chưa đăng nhập lại.

Bài học về mật khẩu yếu không yêu cầu ứng dụng tự băm rồi gửi hash thay cho mật khẩu trong giao thức login thông thường. Hãy giữ trách nhiệm verifier tại hệ thống danh tính và dùng giao thức được hỗ trợ.

## 10. Phối hợp chống dò mật khẩu, MFA và khôi phục

Một policy đặt mật khẩu tốt vẫn cần kiểm soát thử sai. Password spraying có thể thử ít lần trên nhiều tài khoản; credential stuffing thử thông tin đã lộ từ dịch vụ khác. Chỉ xem số lần thất bại của một user có thể bỏ sót bức tranh tổng thể.

Cần phối hợp giới hạn thử sai tại Keycloak và các thành phần phù hợp, quan sát hành vi, bảo vệ lưu lượng và chọn MFA theo yêu cầu. Thiết kế khóa tài khoản cũng phải xét việc kẻ tấn công có thể cố tình gây gián đoạn cho người dùng hợp lệ.

MFA không phải lý do bỏ kiểm soát mật khẩu yếu ở những đường còn dùng mật khẩu. Đồng thời, mật khẩu dài không trở thành phương thức chống phishing chỉ vì vượt ngưỡng độ dài.

Đường khôi phục cần được bảo vệ tương xứng. Nếu tài khoản có thể reset bằng một email bị chiếm mà không có các kiểm soát cần thiết, việc thêm composition rule không sửa được điểm yếu đó.

Sau một thay đổi mật khẩu nhạy cảm, xác định rõ có cần kết thúc phiên khác hay thu hồi offline access không. Đừng dựa vào cảm giác rằng “đổi mật khẩu” đồng nghĩa mọi token đã phát hành lập tức mất hiệu lực.

## 11. Trải nghiệm lỗi và hướng dẫn người dùng

Thông báo nên giúp người dùng sửa đúng vấn đề mà không lộ dữ liệu bí mật.

| Tình huống | Nội dung nên truyền đạt |
|---|---|
| Quá ngắn | Ngưỡng tối thiểu áp dụng |
| Nằm trong blocklist | Giá trị quá phổ biến hoặc không được chấp nhận; chọn một giá trị khác |
| Trùng username/email | Không dùng chính thông tin danh tính đó làm mật khẩu |
| Vi phạm lịch sử | Chọn mật khẩu chưa dùng trong phạm vi policy |
| Dịch vụ cập nhật gặp lỗi | Không tuyên bố mật khẩu đã đổi khi thao tác chưa hoàn tất |

Không lặp lại mật khẩu vừa nhập trong log hay thông báo. Không gợi ý người dùng chỉ thêm một dấu hoặc đổi số cuối của chuỗi bị chặn.

Phân biệt lỗi đặt mật khẩu mới với thông báo đăng nhập thất bại. Trong lúc tạo mật khẩu, người dùng cần biết rule chưa đáp ứng; trong lúc login, thông báo lại cần tránh làm lộ thông tin tài khoản không cần thiết.

Nếu dùng một cơ chế kiểm tra có khả năng từ chối nhầm, cần có đường xử lý hỗ trợ mà không yêu cầu người dùng gửi mật khẩu thật. Đội hỗ trợ làm việc với rule, phiên bản dữ liệu và mã tương quan, không thu thập credential.

## 12. Ma trận kiểm thử policy

Thực hiện trên tài khoản và dữ liệu tổng hợp trong môi trường kiểm thử. Không đưa mật khẩu production vào bộ kiểm thử.

| Ca thử | Kết quả cần xác nhận |
|---|---|
| Dưới độ dài tối thiểu | Server từ chối lưu |
| Đúng ngưỡng tối thiểu | Không bị từ chối chỉ vì độ dài nếu các rule khác hợp lệ |
| Chuỗi dài trong giới hạn cam kết | Không bị cắt ngắn giữa form, request và verifier |
| Khoảng trắng, Unicode theo cam kết | Nhập, cập nhật và xác thực nhất quán |
| Bằng username hoặc email | Bị từ chối theo rule đã chọn |
| Một giá trị trong blocklist | Bị từ chối khi tạo và đổi mật khẩu |
| Khác hoa/thường của giá trị bị chặn | Đúng hành vi so sánh đã công bố |
| Chuỗi chứa một phần từ trong blocklist | Không suy ra cấm toàn bộ substring ngoài thiết kế |
| Mật khẩu cũ trong lịch sử | Đúng số lượng hoặc khoảng thời gian đã cấu hình |
| Credential có trước đợt thay policy | Hành vi chuyển đổi đúng kế hoạch |
| Đăng ký, Account Console, reset, thao tác quản trị được hỗ trợ | Cùng mục tiêu policy ở các đường thực tế |
| Danh tính liên kết hoặc broker | Phân biệt enforcement tại Keycloak với tại nguồn ngoài |
| Nhiều node sau cập nhật blocklist | Kết quả nhất quán với phiên bản dữ liệu dự kiến |
| Autofill và paste | Hoạt động theo trải nghiệm đã cam kết |

Với các giá trị được chấp nhận, kiểm tra tiếp khả năng login bằng đúng mật khẩu đó. Một thao tác lưu trả thành công không chứng minh toàn chuỗi đã giữ nguyên chuỗi ký tự người dùng nhập.

Khi triển khai nhiều node, lặp ca đọc file/blocklist trên các đường định tuyến phù hợp hoặc dùng bằng chứng cấu hình của từng node. Không kết luận toàn cụm chỉ từ một lần request qua load balancer.

## 13. Theo dõi hiệu quả và thay đổi policy

Các chỉ số có ích gồm tỷ lệ bị từ chối khi đặt mật khẩu theo nhóm rule, tỷ lệ hoàn tất cập nhật, yêu cầu hỗ trợ và hành vi thử sai. Không lưu mật khẩu vào dữ liệu phân tích; không dùng token hay thông tin định danh nhạy cảm làm nhãn metric không giới hạn.

Một lần cập nhật blocklist nên có mã phiên bản, nguồn dữ liệu, kết quả kiểm thử và phạm vi node đã triển khai. Một lần thay rule cần có lý do kỹ thuật, tác động đến người dùng cũ và kế hoạch quay lui cấu hình nếu phát sinh lỗi.

Quay lui policy không nên tự xóa lịch sử kiểm toán hoặc khôi phục credential yếu đã bỏ. Nếu thay đổi liên quan sự cố lộ credential, việc giảm rule để làm người dùng đăng nhập lại không thay thế xử lý sự cố.

Cũng không đánh giá policy bằng số lượng rule đã bật. Một baseline có độ dài phù hợp, blocklist được duy trì và các kiểm soát xác thực/khôi phục đúng có thể hữu ích hơn một danh sách dài các ràng buộc gây ra mẫu mật khẩu dễ đoán.

## 14. Bài tập tình huống

Một realm yêu cầu mật khẩu ít nhất 8 ký tự, đủ chữ hoa, chữ thường, số, ký tự đặc biệt và đổi mỗi 30 ngày. Người dùng thường chọn cùng một từ với hậu tố tháng. Đội vận hành thêm blocklist nhưng chỉ mount file vào một trong ba node. Họ cũng kỳ vọng mọi mật khẩu cũ lập tức bị từ chối sau khi lưu policy.

Hãy xác định các vấn đề và đề xuất thứ tự xử lý.

Một lời giải phù hợp là trước tiên xác định các đường xác thực và yêu cầu bảo đảm thực tế; lựa chọn baseline độ dài và blocklist theo hướng dẫn hiện hành thay vì tiếp tục tăng composition rules. Sau đó triển khai dữ liệu blocklist đồng nhất, kiểm tra hành vi trên các node và chuẩn bị đợt chuyển đổi credential cũ bằng quy trình cập nhật có chủ đích.

Đồng thời rà soát chống dò mật khẩu, MFA và khôi phục. Nếu việc đổi hàng tháng chỉ tạo mẫu dự đoán mà không có một lý do riêng được đánh giá, cần xem lại chính sách đó. Việc hoàn thành là khi những đường tạo/đổi được kiểm tra, người dùng cũ được xử lý đúng kế hoạch và hệ thống có bằng chứng policy hiệu lực; không chỉ khi dropdown đã hiển thị thêm một rule.