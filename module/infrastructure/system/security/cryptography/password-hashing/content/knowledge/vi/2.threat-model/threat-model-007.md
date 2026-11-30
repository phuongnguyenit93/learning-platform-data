# Backup bị lấy cắp: mô hình đe dọa đối với mật khẩu đã hash

Một hệ thống có thể triển khai đăng nhập qua HTTPS, giới hạn số lần thử sai và chỉ lưu mật khẩu dưới dạng hash, nhưng vẫn gặp sự cố nghiêm trọng khi **bản sao lưu (backup) cơ sở dữ liệu bị lấy cắp**. Bản sao lưu thường tồn tại ngoài máy chủ ứng dụng, được lưu lâu hơn dữ liệu đang hoạt động và có thể đi qua nhiều tài khoản dịch vụ, kho lưu trữ, hệ thống vận hành hoặc môi trường kiểm thử.

Khi một bản backup chứa bảng người dùng rơi vào tay kẻ tấn công, họ có thể mang dữ liệu về máy của mình và **thử đoán mật khẩu ngoại tuyến**. Họ không cần gửi từng yêu cầu tới API đăng nhập nên giới hạn tốc độ, khóa tài khoản sau nhiều lần sai và CAPTCHA trên website không ngăn được bước thử đoán này. Vì vậy, tình huống “backup bị lấy cắp” phải được xem xét đồng thời ở hai lớp: **bảo vệ đường đi của bản backup** và **giới hạn thiệt hại ngay cả khi nội dung backup đã bị lộ**.

Bài học này xây dựng mô hình đe dọa, phân tích những điều kẻ tấn công thật sự làm được, so sánh mức độ bảo vệ của Argon2id, scrypt, bcrypt và PBKDF2, rồi thực hành đánh giá biện pháp phòng ngừa và ứng phó sự cố.

## 1. Xác định tài sản và phạm vi tin cậy

Giả sử một dịch vụ web có các thành phần:

- **Ứng dụng đăng nhập:** nhận mật khẩu do người dùng nhập, xác minh bằng thuật toán password hashing và quản lý phiên.
- **Cơ sở dữ liệu chính:** chứa định danh tài khoản, chuỗi hash mật khẩu, thông tin liên hệ và trạng thái xác thực.
- **Tiến trình sao lưu:** định kỳ tạo snapshot hoặc bản dump và chuyển đến kho lưu trữ.
- **Kho backup:** có thể là object storage, ổ đĩa, hệ thống lưu trữ bên ngoài hoặc bản sao ở khu vực khác.
- **Dịch vụ quản lý khóa/bí mật:** quản lý khóa giải mã backup và, nếu có, bí mật *pepper* hỗ trợ bảo vệ hash.
- **Nhân sự và tài khoản tự động:** có quyền tạo, đọc, khôi phục, xóa hoặc kiểm tra bản sao lưu.

### Tài sản nào có giá trị đối với kẻ tấn công?

| Tài sản trong hoặc liên quan tới backup | Kẻ tấn công có thể khai thác thế nào? | Cách bảo vệ trọng tâm |
| --- | --- | --- |
| Chuỗi password hash, salt và tham số chi phí | Thử các mật khẩu ứng viên ngoại tuyến, sau đó dùng mật khẩu đoán được để chiếm tài khoản | Password hashing chuyên dụng, salt riêng, chi phí đủ cao, MFA và giám sát |
| Email, tên người dùng, số điện thoại | Xác định mục tiêu, lừa đảo có chủ đích, ghép danh tính với dữ liệu rò rỉ khác | Giảm thiểu dữ liệu, phân quyền, mã hóa backup |
| Token đăng nhập, refresh token, API key hoặc khóa riêng (nếu bị sao lưu) | Có thể cho phép truy cập trực tiếp mà không cần đoán mật khẩu | Tránh lưu bí mật không cần thiết trong backup, quản lý và thu hồi bí mật riêng |
| Khóa mã hóa backup hoặc pepper (nếu bị sao lưu chung) | Làm mất một hoặc nhiều lớp bảo vệ dự kiến | Tách miền tin cậy, khóa trong KMS/HSM hoặc kho bí mật được kiểm soát độc lập |
| Bản backup lịch sử | Chứa hash với thuật toán/chi phí cũ hoặc dữ liệu đã xóa ở hệ thống chính | Quản lý vòng đời và thời hạn lưu, cập nhật thuật toán, kiểm soát quyền với mọi phiên bản |

Ranh giới tin cậy quan trọng là **từ cơ sở dữ liệu đang hoạt động sang hệ thống backup**. Chính sách truy cập của máy chủ ứng dụng không tự động bảo vệ được file dump đã xuất ra. Một tài khoản chỉ được phép thực hiện sao lưu chưa chắc nên có quyền đọc lại toàn bộ nội dung ở dạng rõ; tài khoản vận hành khôi phục dữ liệu cũng không mặc nhiên cần quyền quản lý khóa mã hóa.

## 2. Xây dựng mô hình đe dọa

### Giả định tình huống

Trong tình huống chính, kẻ tấn công lấy được **một bản backup có thể đọc được nội dung** của bảng tài khoản. Họ không nhất thiết kiểm soát máy chủ đang chạy, không có quyền truy cập API nội bộ và không biết mật khẩu gốc. Tuy nhiên, họ có thể sao chép file, sử dụng phần cứng của riêng mình, chạy chương trình thử đoán trong thời gian dài và đối chiếu kết quả với các dữ liệu rò rỉ khác.

Điều kiện “có thể đọc được nội dung” rất quan trọng. Nếu file backup được mã hóa đúng cách và kẻ tấn công **không có quyền giải mã**, họ chưa có dữ liệu hash để thử đoán. Ngược lại, nếu đánh cắp tài khoản dịch vụ có quyền tải và giải mã file, hoặc khóa giải mã nằm ngay trong cùng gói backup, lớp mã hóa có thể không còn giúp ích.

```mermaid
flowchart LR
    A[Ứng dụng đăng nhập] --> B[(CSDL chính)]
    B --> C[Tiến trình sao lưu]
    C --> D[(Kho backup)]
    K[Quản lý khóa độc lập] -. Cấp quyền giải mã có kiểm soát .-> C
    D -. Sao chép trái phép .-> E[Hệ thống của kẻ tấn công]
    E --> F[Thử mật khẩu ngoại tuyến]
    F --> G{Đoán đúng?}
    G -->|Có| H[Thử đăng nhập hoặc tái sử dụng mật khẩu]
    G -->|Chưa| I[Tiếp tục thử ứng viên khác]
```

Hãy phân biệt **mục tiêu**, **năng lực** và **giới hạn** của đối thủ:

| Thành phần mô hình | Giả định cần kiểm tra |
| --- | --- |
| Mục tiêu | Chiếm tài khoản, thu thập dữ liệu cá nhân hoặc lấy thêm quyền bằng mật khẩu tái sử dụng |
| Đường vào | Object storage cấu hình sai, quyền IAM rộng, tài khoản backup bị chiếm, file dump gửi nhầm, máy trạm vận hành bị xâm nhập |
| Năng lực sau khi có backup | Đọc file, trích xuất hash, thử đoán ngoại tuyến, lựa chọn mục tiêu và chuyển sang tấn công trực tuyến |
| Điều kẻ tấn công **chưa mặc nhiên có** | Mật khẩu bản rõ, pepper lưu độc lập, khóa giải mã được tách riêng, phiên đăng nhập đang hoạt động |
| Yếu tố làm tăng tác động | Hash nhanh hoặc không có salt, mật khẩu yếu, backup cũ, không dùng MFA, tái sử dụng mật khẩu |
| Yếu tố làm giảm tác động | Backup được mã hóa với khóa độc lập; Argon2id/scrypt có chi phí phù hợp; mật khẩu mạnh; pepper độc lập; MFA |

Mô hình này chủ yếu xét **rò rỉ tính bí mật (information disclosure)**. Nếu đối thủ còn có khả năng sửa bản backup rồi khiến hệ thống khôi phục từ dữ liệu đó, sẽ phát sinh thêm bài toán **toàn vẹn** và **khả năng phục hồi**; cần kiểm soát độc lập chữ ký/kiểm tra tính toàn vẹn và quy trình restore. Không nên suy ra quyền sửa hoặc quyền truy cập máy chủ chỉ từ việc biết rằng backup đã bị sao chép.

## 3. Chuỗi tấn công sau khi bản backup bị lộ

Một cuộc tấn công điển hình có thể diễn ra theo các giai đoạn:

1. **Tiếp cận bản sao lưu.** Đối thủ tìm thấy một đối tượng trong bucket công khai, chiếm quyền truy cập tài khoản có quyền tải bản backup, hoặc lấy file từ máy tính của người vận hành.
2. **Khả năng đọc dữ liệu.** Đối thủ kiểm tra định dạng; nếu backup được mã hóa và không có khóa giải mã, họ chưa thể đọc bảng người dùng. Nếu backup ở dạng có thể đọc, họ trích xuất các bản ghi hash và thông tin nhận diện.
3. **Phân nhóm hash.** Họ nhận biết bản ghi dùng thuật toán nào, salt ra sao, tham số chi phí mạnh hay yếu. Một bản backup có thể chứa lẫn hash mới và hash rất cũ.
4. **Thử đoán ngoại tuyến.** Đối thủ kiểm tra các mật khẩu phổ biến, biến thể dễ đoán và dữ liệu lấy từ các vụ rò rỉ khác; mỗi ứng viên được kiểm tra theo đúng thuật toán và tham số của bản ghi đích.
5. **Khai thác kết quả.** Nếu đoán đúng mật khẩu, họ có thể thử đăng nhập vào dịch vụ hoặc các dịch vụ khác nơi người dùng tái sử dụng mật khẩu. Lúc này, hệ thống kiểm soát đăng nhập trực tuyến và MFA mới trở thành các rào cản bổ sung.

### Vì sao rate limiting không giải quyết được giai đoạn 4?

Trong đăng nhập thông thường, máy chủ kiểm soát số lần gọi hàm xác minh:

```text
Ứng viên mật khẩu -> HTTPS -> API đăng nhập -> verify -> chấp nhận/từ chối
                           ^ giới hạn tốc độ, theo dõi bất thường
```

Sau khi backup bị đánh cắp, đường đi khác hẳn:

```text
Bản backup bị lộ -> hash + salt + tham số -> thiết bị của đối thủ
                                         -> thử nhiều ứng viên tại chỗ
                           (không có lời gọi API để ứng dụng chặn)
```

Tốc độ thử đoán phụ thuộc vào phần cứng, thuật toán, chi phí được cấu hình và danh sách ứng viên, không phụ thuộc vào số lần đăng nhập mà website cho phép. **Không có thuật toán hash nào bảo đảm mật khẩu yếu sẽ không bị đoán ra.** Mục tiêu của password hashing là tăng chi phí cho mỗi lần thử và thu hẹp khả năng thử quy mô lớn.

### Salt giúp gì khi toàn bộ bảng hash bị lộ?

Salt là giá trị ngẫu nhiên được tạo riêng cho mỗi bản ghi mật khẩu, thường được lưu cùng hash. Nếu hai người dùng chọn cùng mật khẩu nhưng có salt khác nhau, kết quả hash sẽ khác nhau. Điều này ngăn đối thủ áp dụng một bảng hash tính sẵn cho mọi tài khoản và làm giảm khả năng chia sẻ phép tính giữa những bản ghi có salt khác nhau.

**Salt không được coi là bí mật.** Trong tình huống backup bị lấy cắp, phải giả định đối thủ biết salt. Một lỗi thường gặp là tin rằng chỉ cần thêm salt vào SHA-256 là đủ: salt giúp chống dùng lại phép tính, nhưng SHA-256 vẫn quá nhanh cho việc lưu mật khẩu. Thuật toán password hashing chuyên dụng mới là cơ chế tăng chi phí thử đoán.

## 4. Đánh giá mức bảo vệ của thuật toán hash

Khi một bản backup chứa nhiều đời hash, độ khó thử đoán có thể khác nhau rất lớn giữa các nhóm tài khoản:

| Cách lưu mật khẩu trong backup | Khi đối thủ đọc được bản ghi | Đánh giá |
| --- | --- | --- |
| Mật khẩu bản rõ | Biết mật khẩu ngay, không cần đoán | Rủi ro rất cao; tuyệt đối không lưu như vậy |
| Mật khẩu mã hóa có thể giải mã, khóa bị lộ cùng backup | Có thể khôi phục bản rõ | Không phù hợp với mục tiêu chỉ xác minh mật khẩu |
| `SHA256(password)` | Thử đoán rất nhanh, hash trùng với mật khẩu trùng | Không phù hợp để lưu mật khẩu |
| `SHA256(salt || password)` | Hạn chế bảng tính sẵn nhưng vẫn tính rất nhanh | Không đủ cho password hashing |
| **PBKDF2** với salt và số vòng lặp thích hợp | Tốn nhiều phép tính CPU hơn mỗi lần thử | Có thể phù hợp khi cần tương thích hoặc đáp ứng yêu cầu triển khai; phải hiệu chỉnh chi phí |
| **bcrypt** với salt và `cost` phù hợp | Tăng công việc CPU theo `cost` | Được sử dụng rộng rãi; cần xử lý đúng giới hạn đầu vào thường gặp 72 byte |
| **scrypt** với salt và tham số phù hợp | Tốn cả thời gian và bộ nhớ | Hạn chế phần nào lợi thế thử đoán song song quy mô lớn |
| **Argon2id** với salt và tham số phù hợp | Điều chỉnh được bộ nhớ, thời gian và song song | Thường là lựa chọn ưu tiên cho hệ thống mới khi có thư viện hỗ trợ tốt |

Argon2id và scrypt được gọi là các thiết kế **memory-hard**: một lần tính hash cần lượng bộ nhớ đáng kể theo tham số cấu hình. Điều này làm cho việc tăng quy mô thử đoán trên GPU/ASIC tốn tài nguyên hơn so với dùng các hàm hash nhanh. Bcrypt và PBKDF2 vẫn có ứng dụng thực tế, nhưng cần hiểu giới hạn về chi phí bộ nhớ và khả năng mở rộng trên phần cứng của đối thủ.

Không có một giá trị chi phí áp dụng an toàn cho mọi hệ thống. Quản trị viên phải đo thời gian xác minh, lượng RAM dùng đồng thời, sức chịu tải của API và nguy cơ từ chối dịch vụ khi tăng chi phí. Với Argon2id, các tham số chính thường gồm **bộ nhớ**, **số lượt xử lý** và **mức song song**; với bcrypt là `cost`; với PBKDF2 là **số vòng lặp**; với scrypt thường là các tham số liên quan đến chi phí CPU/bộ nhớ và mức song song.

Một chuỗi hash được định dạng tốt thường chứa đủ thông tin về thuật toán, salt và tham số để thư viện có thể kiểm tra lại mật khẩu về sau. Ví dụ minh họa **cấu trúc**, không phải một hash có thể dùng để xác minh:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<derived-hash>
```

Vì các tham số nằm trong bản ghi, đối thủ có thể biết tài khoản nào dùng cấu hình yếu; do đó **không dựa vào việc che giấu tên thuật toán hoặc tham số** để bảo vệ dữ liệu.

## 5. Bảo vệ backup trước khi xảy ra sự cố

Phòng ngừa có nhiều lớp độc lập; một lớp thất bại không nên làm mất toàn bộ khả năng bảo vệ.

### Lớp 1: Giảm khả năng lấy được bản backup

- **Kiểm kê đường đi của dữ liệu:** biết backup nào được tạo, bởi tiến trình nào, lưu ở đâu, ai đọc được và bao lâu sẽ xóa. Bao gồm cả bản dump thủ công, snapshot, bản sao xuyên khu vực và bản copy trong môi trường thử nghiệm.
- **Quyền tối thiểu:** tách quyền tạo backup, đọc backup, xóa backup và giải mã backup. Tài khoản tác vụ chỉ có các quyền thực sự cần.
- **Không công khai kho lưu trữ:** tắt quyền truy cập ẩn danh/công khai, kiểm soát chia sẻ liên tổ chức và các đường dẫn tải tạm thời.
- **Bảo vệ danh tính vận hành:** dùng MFA ở tài khoản quản trị có hỗ trợ, thông tin xác thực thời hạn ngắn, hạn chế khóa truy cập lâu dài và theo dõi thay đổi IAM.
- **Kiểm tra cấu hình định kỳ:** xác minh chính sách bucket, quyền truy cập trên từng phiên bản và các bản sao cũ; kiểm soát cả dữ liệu sao chép phục vụ restore thử nghiệm.
- **Ghi nhật ký và cảnh báo:** theo dõi thao tác đọc/tải hàng loạt, truy cập từ vị trí hoặc danh tính bất thường và thay đổi quyền quản lý khóa. Lưu log ở miền tin cậy riêng, có thời hạn đủ phục vụ điều tra.

### Lớp 2: Mã hóa backup và tách khóa

Bản backup chứa dữ liệu có thể khôi phục phải được **mã hóa với cơ chế quản lý khóa chặt chẽ**. Mã hóa dữ liệu backup và password hashing bổ trợ cho nhau:

- **Mã hóa backup** có thể ngăn đối thủ xem dữ liệu khi họ chỉ có file mã hóa và **không có khả năng giải mã**.
- **Password hashing** tăng chi phí đoán mật khẩu khi đối thủ đã đọc được bảng hash, chẳng hạn do khóa giải mã cũng bị lộ.

Không nên đặt khóa giải mã hoặc bản xuất bí mật trong cùng gói backup. Với mã hóa phía nhà cung cấp lưu trữ, phải xem xét cả quyền gọi dịch vụ giải mã: một tài khoản có thể tải về dữ liệu đã được giải mã nếu quyền đối với kho lưu trữ và KMS bị cấp quá rộng. Cần thử nghiệm bằng một danh tính chỉ có quyền đọc object nhưng không được giải mã để xác nhận ranh giới thực tế.

### Lớp 3: Giảm giá trị của dữ liệu trong backup

Backup cần đủ dữ liệu để phục hồi, nhưng không nên vô tình sao lưu mật khẩu bản rõ từ log, payload HTTP, bản dump bộ nhớ, token phiên không cần thiết hoặc file cấu hình chứa khóa riêng. Các bí mật cần phục hồi phải có quy trình mã hóa, quản lý khóa, thu hồi và khôi phục riêng.

Thiết lập chính sách thời hạn lưu hợp lý và kiểm soát cả phiên bản cũ. Backup rất cũ có thể còn chứa các hash SHA-256, bcrypt chi phí thấp hoặc tài khoản đã bị xóa; đổi thuật toán ở CSDL chính **không tự thay đổi các file backup đã tồn tại**. Mặt khác, việc xóa backup cũng phải phù hợp yêu cầu khôi phục, lưu giữ và điều tra; không tự xóa bằng chứng đang liên quan đến một sự cố.

### Lớp 4: Làm khó việc đoán mật khẩu từ dữ liệu lộ

Dùng thư viện password hashing được duy trì, tạo salt ngẫu nhiên riêng cho mỗi mật khẩu, cấu hình chi phí dựa trên tải thực tế và **nâng cấp hash sau lần đăng nhập hợp lệ** khi tham số/thuật toán cũ không còn đáp ứng chính sách. Khuyến khích mật khẩu dài, khó đoán, tránh các mật khẩu đã lộ và bổ sung MFA cho các tài khoản quan trọng.

Một **pepper** bảo mật độc lập có thể tăng thêm lớp bảo vệ: đây là một bí mật toàn hệ thống, không được lưu trong backup của CSDL. Nó phải nằm trong KMS/HSM hoặc kho bí mật với quyền truy cập tách biệt. Không xem pepper là biện pháp thay thế salt, thuật toán password hashing hay tham số chi phí. Luồng xoay vòng pepper phải được thiết kế trước, bởi việc thay bí mật thường đòi hỏi người dùng nhập lại mật khẩu hoặc đặt lại mật khẩu để tạo bản ghi xác minh mới.

## 6. Đánh giá theo các kịch bản rò rỉ khác nhau

Không phải mọi thông báo “backup bị lấy cắp” đều đồng nghĩa mật khẩu đã bị lộ ở cùng mức độ.

| Kịch bản | Đối thủ có thể làm gì ngay? | Hướng xử lý ưu tiên |
| --- | --- | --- |
| **A.** Chỉ lấy được file backup mã hóa; khóa và quyền giải mã vẫn an toàn | Chưa thể đọc hash; vẫn có rủi ro nếu lớp mã hóa hoặc khóa bị xâm phạm sau này | Xác minh thuật toán mã hóa, quyền KMS, log truy cập, phạm vi dữ liệu và tình trạng khóa |
| **B.** Đọc được CSDL với hash Argon2id/scrypt có salt riêng, chi phí tốt | Thử đoán ngoại tuyến, nhưng mỗi ứng viên tốn tài nguyên hơn | Khoanh vùng tài khoản, đánh giá độ mạnh hash/mật khẩu, theo dõi tấn công tiếp diễn và cân nhắc reset dựa trên rủi ro |
| **C.** Đọc được CSDL với hash nhanh hoặc mật khẩu bản rõ | Tìm ra nhiều mật khẩu yếu rất nhanh, hoặc biết mật khẩu ngay | Ưu tiên cưỡng chế đặt lại mật khẩu, thu hồi phiên/token liên quan, chuyển sang password hashing phù hợp |
| **D.** Đọc được hash và cả pepper/khóa dùng để giải mã | Lớp bí mật bổ sung không còn độc lập, hoặc dữ liệu mã hóa có thể bị giải mã | Thu hồi/xoay vòng bí mật bị lộ, xử lý mật khẩu và phiên bị ảnh hưởng, sửa ranh giới quyền truy cập |
| **E.** Đọc được backup chứa refresh token, khóa API hoặc khóa ký | Một số bí mật có thể bị dùng trực tiếp, không cần đoán mật khẩu | Thu hồi, xoay vòng các bí mật đó ngay theo phạm vi ảnh hưởng; kiểm tra tài khoản và phiên liên quan |

Các kịch bản có thể xảy ra **đồng thời**. Chẳng hạn backup bị lộ có thể chứa hash rất mạnh nhưng lại kèm một file cấu hình với API key có hiệu lực. Không đánh giá sự cố chỉ dựa trên thuật toán hash.

## 7. Thực hành: lập bảng kiểm kê rủi ro cho một bản backup

Giả sử dịch vụ quản lý người học có bản backup hằng ngày gồm các thành phần dưới đây:

```yaml
# Ví dụ giả định phục vụ phân tích, không phải cấu hình triển khai
backup_id: users-snapshot-2026-11-01
contents:
  - table: users
    fields: [id, email, password_hash, mfa_enabled]
  - table: sessions
    fields: [user_id, refresh_token]
  - file: old-application-config
    fields: [database_url, third_party_api_key]
storage:
  location: object-storage
  encryption: enabled
  access_pattern: backup-job-and-operators
retention_days: 90
```

**Bước 1 — Xác định điều cần chứng minh.** Không dừng ở trường `encryption: enabled`. Cần trả lời ai có quyền tải object, ai có quyền giải mã, quyền có tách biệt hay không, và bản backup giải mã có từng được sao chép sang máy khác hay không.

**Bước 2 — Phân loại dữ liệu.** `password_hash` là dữ liệu để thử đoán ngoại tuyến nếu lộ; `email` giúp xác định mục tiêu; `refresh_token` và `third_party_api_key` là bí mật có thể cần thu hồi ngay. File cấu hình cũ thường bị bỏ sót trong chính sách bảo vệ backup.

**Bước 3 — Kiểm tra độ mạnh hash.** Lấy một tập mẫu **metadata hash** (thuật toán, tham số, định dạng và tính duy nhất của salt) qua kênh truy cập được phê duyệt; không cần xuất mật khẩu hay thử đoán mật khẩu thực. Phân nhóm bản ghi theo phiên bản, đánh giá thuật toán lỗi thời, hash không hợp lệ hoặc chi phí quá thấp.

**Bước 4 — Xác định phạm vi thời gian.** Backup ngày 01/11 có thể chứa tài khoản, mật khẩu và token ở thời điểm đó. Việc người dùng đổi mật khẩu vào ngày 10/11 có thể làm mật khẩu cũ hết hiệu lực trên dịch vụ này, nhưng không bảo đảm mật khẩu cũ không bị tái sử dụng ở nơi khác. Cần kiểm tra hiệu lực của token/khóa theo từng loại.

**Bước 5 — Đề xuất kiểm soát.** Tách quyền đọc và giải mã; loại token/bí mật không cần thiết khỏi backup; điều chỉnh vòng đời; bổ sung cảnh báo tải bất thường; triển khai kế hoạch nâng cấp hash và chính sách ứng phó sự cố.

### Bảng ghi nhận kết quả khảo sát

| Câu hỏi kiểm tra | Minh chứng cần tìm | Nếu chưa đạt |
| --- | --- | --- |
| Có thể tải bản backup bằng tài khoản ngoài phạm vi phục hồi không? | IAM policy, kiểm tra quyền bằng tài khoản giới hạn | Thu hẹp quyền và gỡ các đường dẫn truy cập thừa |
| Người có quyền đọc file mã hóa có tự giải mã được không? | Chính sách KMS, phân tách vai trò, kết quả thử truy cập | Tách quyền giải mã, xem lại chính sách khóa |
| Backup có chứa token hoặc khóa còn hiệu lực không? | Danh sách schema/file, chính sách thời hạn sống của token | Bỏ bí mật khỏi backup nếu có thể; chuẩn bị phương án thu hồi |
| Mỗi bản ghi dùng salt riêng và KDF phù hợp không? | Metadata hash và chính sách tạo hash | Lập kế hoạch nâng cấp và xử lý tài khoản dùng hash cũ |
| Có biết ai đã đọc hoặc xuất bản backup không? | Log đọc object, audit KMS, nhật ký job sao lưu | Bật audit và cảnh báo bất thường với quyền truy cập phù hợp |
| Có thể xác nhận backup cũ đã hết hạn được xử lý đúng không? | Chính sách retention, phiên bản/lifecycle và kết quả kiểm tra | Sửa vòng đời trên toàn bộ bản sao được quản lý |

## 8. Ứng phó khi nghi ngờ backup đã bị lấy cắp

Ứng phó phải dựa trên **nội dung thực sự có nguy cơ lộ** và mức độ tin cậy của bằng chứng, đồng thời giữ lại thông tin phục vụ điều tra.

### Giai đoạn 1 — Phát hiện, cô lập và bảo toàn chứng cứ

1. Ghi nhận thời điểm cảnh báo, tên bản backup, vùng lưu trữ, tài khoản truy cập và lý do nghi ngờ lộ dữ liệu.
2. Chặn đường truy cập trái phép: sửa quyền bucket/IAM, thu hồi thông tin xác thực bị chiếm, vô hiệu hóa liên kết chia sẻ hoặc tiến trình đã bị lợi dụng.
3. Bảo toàn log đọc/tải đối tượng, log KMS, lịch sử thay đổi quyền và bản sao bằng chứng cần thiết trong nơi lưu trữ có kiểm soát.
4. Tránh kết luận “không có tải xuống” chỉ vì không tìm thấy log; nhiều hệ thống không ghi đầy đủ truy cập dữ liệu nếu chưa bật đúng chế độ audit trước sự cố.

### Giai đoạn 2 — Xác minh phạm vi và mức độ khẩn cấp

Xác định file bị truy cập có được mã hóa không, khóa có lộ không, có thể giải mã bằng danh tính đã bị lộ không, dữ liệu là phiên bản ngày nào và chứa những loại bí mật gì. Với bảng người dùng, thống kê số tài khoản theo **thuật toán hash, phiên bản và tham số chi phí**, kiểm tra có mật khẩu bản rõ hay không và đánh giá nhóm tài khoản có quyền cao.

Phân biệt ba phát biểu:

- **“Một danh tính trái phép đã có quyền đọc backup”**: có nguy cơ rò rỉ, cần điều tra khả năng truy cập và tải.
- **“Đã xác nhận nội dung backup bị lấy ra”**: có bằng chứng lộ file; mức độ đọc được nội dung còn phụ thuộc mã hóa và quyền giải mã.
- **“Một số mật khẩu đã bị đoán hoặc dùng để đăng nhập”**: có bằng chứng khai thác thông tin xác thực; phải xử lý các tài khoản, phiên và hành vi đăng nhập liên quan.

Không thay thế phân tích bằng phỏng đoán; mức độ chắc chắn của từng kết luận cần được ghi rõ.

### Giai đoạn 3 — Thu hồi quyền và giảm thiệt hại

- Xoay vòng **API key, token, khóa riêng và bí mật đã thực sự bị lộ** theo quy trình của từng hệ thống; thu hồi token/phiên bị ảnh hưởng và ưu tiên tài khoản đặc quyền.
- Nếu có khả năng mật khẩu bản rõ hoặc hash yếu đã lộ, thực hiện chính sách **bắt buộc đặt lại mật khẩu** phù hợp với mức độ sự cố. Token đặt lại phải có thời hạn ngắn, một lần dùng và gửi qua kênh an toàn.
- Với hash chậm có salt và chi phí đủ cao, vẫn đánh giá rủi ro mật khẩu yếu, tái sử dụng và thời gian đối thủ đã sở hữu file. Quyết định có ép đặt lại mật khẩu đại trà hay không dựa trên phạm vi, hướng dẫn pháp lý và tình trạng điều tra.
- Tăng giám sát đăng nhập bất thường, credential stuffing và hoạt động trên các tài khoản rủi ro; tăng cường MFA khi phù hợp.
- Nếu **pepper** bị lộ, chuẩn bị quy trình chuyển đổi bí mật và tái tạo bản ghi xác minh khi có mật khẩu người dùng. Không giả định chỉ đổi pepper là mọi hash cũ lập tức được bảo vệ lại.

**Giới hạn kỹ thuật cần nhớ:** nếu không biết mật khẩu gốc, hệ thống không thể biến mọi hash yếu đã lưu thành hash Argon2id mạnh chỉ bằng cách đổi tham số cấu hình. Có thể xác minh mật khẩu rồi rehash ở lần đăng nhập hợp lệ, hoặc yêu cầu người dùng đặt lại mật khẩu. Đơn thuần chạy `Argon2id(old_hash)` mà không có thiết kế chuyển đổi và xác minh rõ ràng không tương đương với hash lại mật khẩu gốc, và có thể để lại rủi ro của lớp hash cũ.

### Giai đoạn 4 — Khắc phục dài hạn

Rà soát quyền truy cập backup, tách biệt hệ thống quản lý khóa, kiểm soát file cấu hình/bí mật, cấu hình logging, thời hạn lưu, bản sao lịch sử và phương pháp restore. Kiểm thử khả năng phục hồi với một danh tính giới hạn quyền và ghi lại bài học để cập nhật mô hình đe dọa. Thực hiện nghĩa vụ thông báo sự cố theo chính sách tổ chức và quy định áp dụng.

## 9. Những sai lầm thường khiến sự cố trầm trọng hơn

| Nhận định hoặc hành động sai | Vấn đề thực tế | Cách hiểu đúng |
| --- | --- | --- |
| “Backup chỉ có hash, coi như không lộ mật khẩu.” | Hash bị đánh cắp cho phép thử đoán ngoại tuyến. | Đánh giá thuật toán, salt, chi phí và độ mạnh mật khẩu. |
| “Đã bật HTTPS và rate limiting nên backup an toàn.” | Các biện pháp này bảo vệ luồng giao tiếp/đăng nhập, không bảo vệ file đã tải. | Bảo vệ riêng đường đi, quyền truy cập, khóa và dữ liệu trong backup. |
| “Đã mã hóa backup nên ai tải cũng không sao.” | Quyền đọc và giải mã có thể đi cùng nhau; khóa có thể bị lộ. | Chứng minh việc tách quyền đọc file và quyền giải mã. |
| “Salt là bí mật; kẻ tấn công không biết salt.” | Salt thường nằm ngay trong chuỗi hash. | Giả định salt đã lộ; dùng KDF chậm và tham số hợp lý. |
| “Chuyển CSDL chính sang Argon2id là mọi backup cũ an toàn.” | Backup cũ vẫn chứa hash với cấu hình/thuật toán lịch sử. | Quản lý vòng đời backup và lập kế hoạch nâng cấp mật khẩu. |
| “Đổi khóa backup sẽ khiến file cũ đã bị lấy không thể đọc.” | Nếu đối thủ đã có bản rõ hoặc khóa cũ, thay khóa ở hệ thống hiện tại không thu hồi được dữ liệu trước đó. | Giới hạn thiệt hại, xử lý bí mật/mật khẩu lộ và đánh giá lịch sử truy cập. |
| “Không thấy log truy cập nên chắc chắn không có exfiltration.” | Audit có thể chưa bật hoặc không đủ chi tiết. | Nêu rõ mức tin cậy, lỗ hổng chứng cứ và phạm vi điều tra. |
| “Xóa ngay mọi file backup để hết rủi ro.” | Có thể mất khả năng khôi phục và bằng chứng điều tra. | Cô lập, bảo toàn chứng cứ và xử lý retention theo quy trình. |

## 10. Tình huống tự đánh giá

### Tình huống 1 — Backup có hash tốt

Một bản backup chứa 80.000 tài khoản bị tải xuống qua tài khoản vận hành bị chiếm. Mỗi tài khoản có hash Argon2id với salt riêng, tham số đã được đo đạc trên hạ tầng hiện tại. Không có token hoặc khóa giải mã trong file; một số người dùng có thể dùng mật khẩu yếu.

**Câu hỏi:** Có thể tuyên bố không có rủi ro chỉ vì dùng Argon2id không?

**Gợi ý trả lời:** Không. Đối thủ vẫn có thể thử đoán ngoại tuyến, đặc biệt đối với mật khẩu phổ biến. Cần thu hồi quyền truy cập, điều tra exfiltration, khoanh vùng tài khoản, đánh giá chính sách reset phù hợp, tăng giám sát và bảo vệ MFA. Argon2id làm giảm tốc độ thử đoán chứ không chứng minh rằng không mật khẩu nào bị đoán ra.

### Tình huống 2 — Backup mã hóa nhưng quyền KMS rộng

Một object backup được mã hóa. Tài khoản bị chiếm có quyền `GetObject` và quyền giải mã KMS đúng khóa dùng cho object đó. Quản trị viên kết luận “đã có mã hóa nên không thể đọc hash”.

**Câu hỏi:** Phần nào trong kết luận không đứng vững?

**Gợi ý trả lời:** Tài khoản có cả quyền đọc object và quyền giải mã nên có thể nhận được nội dung đã giải mã; cần kiểm tra cơ chế mã hóa thực tế và log để xác nhận. Phải thu hồi quyền và điều tra phạm vi truy cập, đồng thời tách quyền KMS khỏi các danh tính không cần giải mã.

### Tình huống 3 — Backup cũ chứa SHA-256

Ứng dụng hiện tại dùng Argon2id, nhưng snapshot sáu tháng trước có 20.000 tài khoản lưu bằng `SHA256(password)` không có salt; nhiều người dùng đã đổi mật khẩu từ đó.

**Câu hỏi:** Việc đổi thuật toán ở hiện tại đã xử lý triệt để snapshot bị lấy cắp chưa?

**Gợi ý trả lời:** Chưa. Đối thủ vẫn có thể thử đoán hash cũ; những mật khẩu đã đổi có thể không còn đăng nhập được vào dịch vụ này nhưng vẫn có giá trị ở dịch vụ khác nếu bị tái sử dụng. Cần xác định tài khoản chịu ảnh hưởng theo thời điểm snapshot, thực hiện biện pháp bảo vệ thích hợp và xử lý các bản backup cũ còn tồn tại.

### Tình huống 4 — Pepper nằm chung với backup

Nhóm phát triển dùng pepper để tăng bảo vệ hash, nhưng file backup đồng thời chứa cấu hình môi trường với chính giá trị pepper.

**Câu hỏi:** Pepper còn tạo ra ranh giới tin cậy độc lập không?

**Gợi ý trả lời:** Không. Đối thủ có được cả hash lẫn bí mật bổ sung. Phải tách pepper sang nơi quản lý bí mật độc lập, hạn chế quyền truy cập, lập kế hoạch xoay vòng và tái tạo bản ghi xác minh theo quy trình phù hợp.

## 11. Ghi nhớ khi thiết kế hệ thống

Mô hình đe dọa “backup bị lấy cắp” buộc người thiết kế nhìn ra ngoài màn hình đăng nhập. **Mã hóa và kiểm soát truy cập backup** giảm khả năng đối thủ lấy được dữ liệu có thể đọc; **Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt riêng và chi phí phù hợp** làm việc thử đoán mật khẩu khó hơn nếu hash đã lộ; **MFA, quản lý phiên và quy trình ứng phó** giảm tác động khi mật khẩu bị đoán hoặc bí mật khác trong backup bị khai thác. Các lớp bảo vệ này giải quyết những điểm khác nhau trên cùng một chuỗi tấn công và phải được thiết kế, kiểm tra, cập nhật xuyên suốt vòng đời của cả dữ liệu chính lẫn các bản sao lưu.
