# Chi phí cho đăng ký: chọn work factor an toàn mà hệ thống vẫn chịu tải

Trong chức năng đăng ký tài khoản, ứng dụng thường nhận mật khẩu mới, kiểm tra chính sách và **tạo password hash trước khi lưu thông tin xác thực**. Phép tính này phải đủ tốn kém để làm chậm việc thử đoán mật khẩu **ngoại tuyến** nếu bảng hash bị lộ. Nhưng yêu cầu đăng ký thường xuất phát từ người **chưa được xác thực**, nên kẻ tấn công cũng có thể gửi rất nhiều yêu cầu để buộc máy chủ liên tục chạy những phép tính đắt đỏ.

Vì vậy, câu hỏi **“Chi phí cho đăng ký”** trong chương **Work factor** có hai mặt không thể tách rời:

1. **An toàn dữ liệu sau khi lộ hash:** mỗi phép thử mật khẩu phải tiêu tốn CPU/thời gian và, với thuật toán phù hợp, bộ nhớ đáng kể.
2. **Tính sẵn sàng của dịch vụ đăng ký:** số yêu cầu đồng thời, thời gian chờ, giới hạn tài nguyên và cơ chế chống lạm dụng phải được đo và kiểm soát.

Bài viết thuộc module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**: lưu và xác minh mật khẩu một chiều thay vì mã hóa có thể giải mã; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt; hiệu chỉnh chi phí; và thiết kế có thể nâng cấp hash, bảo vệ luồng xác thực. **Không có một mức work factor tối ưu cho mọi hạ tầng**. Mục tiêu của bài là phương pháp lựa chọn, triển khai và kiểm chứng chi phí trên **đường đăng ký**.

## 1. Work factor là gì khi người dùng đăng ký?

**Work factor** là tập tham số điều khiển lượng tài nguyên cần để tạo hoặc xác minh password hash. Tùy thuật toán, nó thể hiện bằng số vòng lặp, thời gian tính, bộ nhớ hoặc độ song song. Password hashing khác với SHA-256 trực tiếp: SHA-256 được thiết kế để băm nhanh, trong khi password KDF cố tình làm mỗi phép thử mật khẩu đắt hơn.

Đường đi điển hình:

~~~text
Mật khẩu người dùng nhập
       |
       v
Kiểm tra yêu cầu và chính sách mật khẩu
       |
       v
Sinh salt ngẫu nhiên riêng, dùng password KDF
       |                    ^
       |                    |
       |             work factor hiện hành
       v
Chuỗi hash tự mô tả (thuật toán, salt, tham số, kết quả)
       |
       v
Lưu bản ghi tài khoản
~~~

Một lần tạo hash trên đường đăng ký phải dùng **cùng chính sách bảo vệ đang được phê duyệt cho mật khẩu mới**. Nếu người dùng đổi hoặc đặt lại mật khẩu, hệ thống cũng phải tạo hash mới với chính sách hiện hành. Khi đăng nhập, thư viện cần xác minh bằng các tham số gắn với **bản ghi đã lưu**, có thể nâng cấp hash sau một lần xác minh hợp lệ.

**Salt** và **work factor** giải quyết hai bài toán khác nhau:

| Thành phần | Mục đích | Lưu ý trong đăng ký |
|---|---|---|
| Salt ngẫu nhiên | Ngăn tái sử dụng phép tính giữa các hash; cùng mật khẩu thường tạo hash khác nhau | Thư viện tạo salt riêng **mỗi lần tạo hash**, có thể lưu công khai cùng hash |
| Work factor | Tăng chi phí tính một ứng viên mật khẩu | Phải đo theo phần cứng, tải, độ trễ và ngân sách RAM/CPU |
| Mật khẩu khó đoán | Mở rộng tập ứng viên đối thủ cần thử | Kiểm tra mật khẩu phổ biến/đã lộ; khuyến khích mật khẩu dài, duy nhất |
| Pepper (nếu có) | Thêm bí mật phía ứng dụng để bảo vệ một số kịch bản chỉ lộ database | Quản lý riêng, không thay salt hay password KDF |
| Rate limit | Hạn chế nguồn gửi yêu cầu trực tuyến | Giảm nguy cơ tạo tài khoản hàng loạt và gây cạn tài nguyên |

Ngay cả hash đầu ra dài 256 bit cũng **không tạo ra 256 bit entropy** cho mật khẩu mà người dùng tự chọn. Work factor không làm mật khẩu yếu trở thành ngẫu nhiên; nó chỉ khiến mỗi phép đoán tốn kém hơn.

## 2. Đường đăng ký đặc biệt nhạy cảm với lạm dụng

Khác đăng nhập của tài khoản đã có, endpoint đăng ký thường cho phép khách truy cập chưa định danh kích hoạt phép hash mới. Nếu chỉ tăng work factor mà không có giới hạn đồng thời, kẻ tấn công có thể dùng đúng tính năng bảo mật để gây **từ chối dịch vụ (DoS)**.

| Tình huống | Mối nguy | Kiểm soát phù hợp |
|---|---|---|
| Gửi hàng nghìn yêu cầu đăng ký giả | Mỗi yêu cầu bắt CPU/RAM chạy KDF | Giới hạn tốc độ, admission control, hàng đợi hữu hạn, chính sách chống bot |
| Gửi mật khẩu cực dài | Chi phí xử lý chuỗi, bộ nhớ và các tầng tiền xử lý tăng ngoài ý muốn | Giới hạn kích thước đầu vào theo byte, xử lý Unicode nhất quán, phản hồi an toàn |
| Tạo nhiều tài khoản chưa xác minh email | Tốn hash, ghi database và gửi email | Quản lý vòng đời tài khoản chờ kích hoạt, giới hạn gửi, chống spam và dọn dữ liệu có hạn |
| CPU/RAM bão hòa ở giờ cao điểm | Đăng ký, đăng nhập và khôi phục mật khẩu cùng chậm | Ngân sách KDF chung, giới hạn đồng thời và ưu tiên các đường xác thực quan trọng |
| Cơ sở dữ liệu lộ sau đó | Đối thủ thử mật khẩu không đi qua API | Dùng password KDF chuyên dụng, salt riêng và work factor được benchmark |
| Lộ khóa pepper hoặc thiếu pepper khi vận hành | Khó xác minh hash hoặc mất lớp bảo vệ bổ sung | Quản lý bí mật, giám sát và quy trình xoay/khôi phục khóa |

**Rate limit không chống được dò đoán ngoại tuyến sau khi đối thủ sao chép hash.** Ngược lại, work factor dù cao cũng không tự ngăn được đối thủ gửi vô số yêu cầu đăng ký trực tuyến. Hai biện pháp phải được thiết kế cùng nhau.

Thiết kế cần phân biệt **yêu cầu đã được chấp nhận xử lý** với **tài khoản đã được tạo thành công**. Một request bị từ chối sớm vì vượt hạn mức không nên chiếm suất KDF. Một yêu cầu hợp lệ nhưng thất bại khi ghi database cũng không được tạo trạng thái credential nửa vời.

## 3. Chọn thuật toán và hiểu đúng tham số chi phí

| Thuật toán | Tham số tiêu biểu | Tác động chính | Điểm cần lưu ý |
|---|---|---|---|
| **Argon2id** | \`m\` (bộ nhớ), \`t\` (số lượt), \`p\` (mức song song) | Tăng tài nguyên tính và bộ nhớ, hạn chế lợi thế nhiều kiểu phần cứng dò đoán | Ưu tiên trong nhiều thiết kế mới; phải giới hạn RAM khi nhiều request đồng thời |
| **scrypt** | \`N\`, \`r\`, \`p\` | Dùng nhiều bộ nhớ và công việc tính toán | Bộ nhớ lõi thường xấp xỉ \`128 × N × r\` byte, chưa kể overhead; phải đo thật |
| **bcrypt** | Cost factor, thường ký hiệu \`cost\` | Chi phí tính toán tăng mạnh theo cost | Tăng cost thêm một mức thường làm công việc xấp xỉ gấp đôi; nhiều thư viện giới hạn đầu vào 72 **byte** |
| **PBKDF2-HMAC** | PRF/HMAC và số vòng lặp | Tăng số phép tính, chủ yếu tiêu thụ CPU | Phù hợp một số yêu cầu nền tảng/tuân thủ; cần đánh giá lợi thế tăng tốc phần cứng của đối thủ |

Các thuật toán đều có khả năng kiểm tra mật khẩu sau khi lưu hash, nhưng không nhất thiết có cùng độ khó đoán ở mức latency giống nhau. Ví dụ **200 ms Argon2id với bộ nhớ lớn** và **200 ms PBKDF2 trên CPU ứng dụng** không có nghĩa chi phí đối với phần cứng đối thủ giống hệt nhau.

Đừng dùng thời gian phản hồi trên một máy làm “bằng chứng không thể bẻ khóa”: đối thủ có thể dùng GPU/ASIC, song song hóa, tối ưu công cụ và thay đổi ngân sách. Các số đo phía máy chủ chỉ là **một đầu vào** cho quyết định bảo mật cùng với tài liệu thuật toán và mô hình đe dọa.

### Ví dụ chính sách Argon2id

~~~text
algorithm     = Argon2id
memory_cost   = 65536 KiB    # 64 MiB cho một phép hash
time_cost     = 3            # số lượt tính
parallelism   = 1
salt_length   = 16 bytes
output_length = 32 bytes
~~~

Đây là **ví dụ phục vụ tính toán và benchmark**, không phải ngưỡng bắt buộc trên mọi hệ thống. Tham số phải phù hợp khả năng thực thi và khuyến nghị đã được phê duyệt tại thời điểm triển khai. Không tùy tiện hạ \`m\` hoặc \`t\` chỉ để né lỗi quá tải trước khi phân tích lưu lượng và cơ chế kiểm soát đồng thời.

Salt được thư viện tạo bằng CSPRNG và lưu cùng hash. Với định dạng PHC của Argon2id, một bản ghi minh họa có dạng:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<derived_base64>
~~~

Các phần trong dấu ngoặc nhọn là ký hiệu thay thế, **không phải giá trị hash thật**. Bộ xác minh đọc phiên bản và tham số từ chuỗi đã lưu; dữ liệu tham số phải được kiểm tra trong giới hạn được phép để tránh bản ghi bị hỏng hoặc cố ý sửa gây quá tải.

## 4. Xác định ngân sách độ trễ trước khi chọn work factor

Không nên lấy cảm giác “hash càng lâu càng an toàn” làm tiêu chí duy nhất. Đội phát triển và vận hành cần thỏa thuận các đại lượng có thể đo:

- **Độ trễ đăng ký:** phân vị p50, p95, p99 của toàn bộ request hợp lệ, và riêng thời gian chạy password KDF.
- **Ngân sách CPU:** số core thực dùng, mức tải nền, khả năng tăng trưởng và giới hạn container/pod.
- **Ngân sách RAM:** bộ nhớ KDF cho mỗi tác vụ, số tác vụ đồng thời, heap/runtime và phần dự phòng.
- **Lưu lượng:** đăng ký hợp lệ trung bình, đỉnh, burst và lượng yêu cầu bị chặn; đặc biệt giờ triển khai chiến dịch hoặc mở đăng ký.
- **Mức ảnh hưởng chéo:** đăng ký có làm trễ đăng nhập hoặc đặt lại mật khẩu trên cùng cụm máy không?
- **Yêu cầu bảo mật:** thuật toán được cho phép, tham số tối thiểu, lộ hash ngoại tuyến, kế hoạch tăng work factor và nâng cấp bản ghi.

**Độ trễ KDF và độ trễ request là hai chỉ số khác nhau.** Một phép Argon2id có thể mất 180 ms trong benchmark một tác vụ, nhưng request đăng ký có thể kéo dài nhiều giây nếu phải chờ hàng đợi, truy vấn database, gửi email hoặc tranh chấp tài nguyên.

### Ví dụ phân bổ ngân sách request

Giả sử nhóm đặt **mục tiêu nội bộ minh họa**, không phải một chuẩn chung:

| Công đoạn | Mục tiêu đo trong phòng thử nghiệm |
|---|---:|
| Kiểm tra dữ liệu, chính sách và admission | 20 ms |
| Password KDF | 200 ms |
| Ghi credential bằng giao dịch | 30 ms |
| Dự phòng giao tiếp và xử lý khác | 100 ms |
| **Tổng ngân sách ước tính** | **350 ms** |

Tổng trên chỉ giúp lập kế hoạch khi các bước chạy tuần tự và chưa tính thời gian chờ do cạnh tranh tài nguyên. Với luồng gửi email bất đồng bộ, cần đo riêng khả năng xếp hàng và giao email. Trong hệ thống thật, **ngưỡng p95/p99** có ý nghĩa hơn việc cộng các số trung bình.

## 5. Tính tải đồng thời và bộ nhớ của KDF

Từ **Little's Law**, ở trạng thái ổn định, nếu có tốc độ bắt đầu tính hash là \(\lambda\) tác vụ/giây và mỗi tác vụ ở giai đoạn KDF trong thời gian trung bình \(W\) giây, số phép KDF đang thực thi trung bình xấp xỉ:

\[
L=\lambda W.
\]

Đây là **giá trị trung bình dưới giả định hệ thống ổn định**, không phải mức đỉnh hay kích thước hàng đợi bắt buộc. Nếu endpoint nhận 100 request/giây nhưng chỉ 30 request hợp lệ đi tới KDF, cần dùng tốc độ **30 KDF/giây**, không dùng 100.

Với mỗi phép hash sử dụng khoảng \(M\) MiB bộ nhớ cấu hình, bộ nhớ cho các tác vụ KDF đồng thời được ước lượng bước đầu:

\[
RAM_{\mathrm{KDF}}\approx L \times M.
\]

Trong hệ thống thực, phải cộng bộ nhớ runtime, chi phí cấp phát của thư viện, buffer, stack, tiến trình khác, bộ nhớ hệ điều hành và dự phòng. Tham số \`p\` của Argon2id là mức song song nội bộ, **không có nghĩa tự động nhân thẳng \`m\` lên \`p\`**: ý nghĩa và tổng bộ nhớ cần được hiểu theo đặc tả/triển khai, rồi xác nhận bằng đo thực tế.

### Ví dụ A: Tải đăng ký ổn định

Giả sử:

- Sau các bước lọc, hệ thống chạy \(\lambda=50\) phép hash/giây.
- Mỗi lần tính Argon2id có thời gian trung bình \(W=0{,}2\) giây.
- Mỗi phép được cấu hình dùng \(M=64\) MiB.

Khi đó:

\[
L=50\times0{,}2=10\text{ tác vụ KDF đồng thời (trung bình).}
\]

\[
RAM_{\mathrm{KDF}}\approx10\times64=640\text{ MiB}.
\]

**640 MiB chỉ là bộ nhớ cho phần KDF được cấu hình**, không phải tổng RAM của máy. Ngoài ra, 50 phép KDF/giây ở 200 ms mỗi phép tương đương nhu cầu tính toán đáng kể; cần kiểm tra CPU thực tế và tổng số core trước khi kết luận hệ thống chịu được lưu lượng này.

### Ví dụ B: Lưu lượng đỉnh

Nếu cùng thời gian trung bình 0,2 giây nhưng tốc độ tăng lên **150 KDF/giây**, số phép đồng thời trung bình khoảng:

\[
L=150\times0{,}2=30.
\]

\[
RAM_{\mathrm{KDF}}\approx30\times64=1920\text{ MiB}\approx1{,}875\text{ GiB}.
\]

Đây vẫn chưa phải upper bound. Nếu CPU bị nghẽn làm mỗi phép hash tăng từ 0,2 lên 0,5 giây, số tác vụ chờ/chạy có thể tiếp tục tăng nếu không giới hạn đầu vào. Số request tới tăng nhanh hơn khả năng xử lý dẫn đến **hàng đợi dài, timeout và cạn RAM**, thậm chí trước khi database đạt công suất tối đa.

### Từ ước lượng sang giới hạn cấp tài nguyên

Nếu một instance dành tối đa 512 MiB **riêng cho hoạt động KDF**, và mỗi tác vụ dùng gần 64 MiB, ta chỉ có **8 suất theo phép chia lý thuyết**. Trong thực tế cần chọn mức thấp hơn hoặc dựa vào phép đo để chừa dự phòng; CPU cũng có thể trở thành giới hạn trước RAM. Với nhiều instance, phải tính tổng thông lượng và tải lên các thành phần chung, không chỉ nhân số suất theo số pod một cách máy móc.

Do đó, thiết kế nên xác định **số lượng tác vụ hash đang chạy tối đa** và **số yêu cầu chờ tối đa**, rồi trả lời quá tải theo chính sách. Không cho hàng đợi chứa mật khẩu plaintext kéo dài vô hạn: hàng đợi không giới hạn vừa tăng nguy cơ DoS vừa khiến dữ liệu nhạy cảm lưu lại trong bộ nhớ lâu hơn.

## 6. Quy trình benchmark và chọn tham số đăng ký

Một quy trình thực tế có thể triển khai theo các bước:

### Bước 1 — Chọn thuật toán và phiên bản thư viện

Ưu tiên Argon2id khi hệ sinh thái và yêu cầu triển khai cho phép. Nếu dùng scrypt, bcrypt hoặc PBKDF2-HMAC, ghi rõ lý do, phiên bản, giới hạn và các tham số được chấp thuận. Chọn thư viện password hashing đã được kiểm chứng, có API tạo hash, verify và nhận biết khi bản ghi cần rehash.

Không tự viết Argon2id hoặc PBKDF2 từ vòng lặp SHA. Không chuyển password hash thành phép mã hóa đối xứng có thể giải mã: việc xác minh mật khẩu **không cần** phục hồi mật khẩu gốc.

### Bước 2 — Đo một tác vụ trên môi trường gần production

Đo nhiều lần với đầu vào đại diện và ở trạng thái khởi động nóng, ghi p50/p95 cùng RAM đỉnh và CPU. Nên đo trên **container limit, CPU quota, loại máy và hệ điều hành thực tế**, vì benchmark laptop có thể khác xa production.

Ví dụ tập kịch bản tối thiểu:

~~~text
Kịch bản 1: một tác vụ hash trên một instance
Kịch bản 2: 2, 4, 8, ... tác vụ đồng thời trong giới hạn cho phép
Kịch bản 3: request đăng ký hoàn chỉnh với DB và hàng đợi email
Kịch bản 4: đồng thời đăng ký + đăng nhập + đặt lại mật khẩu
Kịch bản 5: các giới hạn CPU/RAM được cấu hình gần ngưỡng
Kịch bản 6: đầu vào Unicode và độ dài tối đa được chấp nhận
~~~

Đầu vào khác nhau thường không nên làm thay đổi quá lớn chi phí KDF khi đã được chuyển sang định dạng hợp lệ, nhưng vẫn phải đo phần xử lý Unicode, kiểm tra mật khẩu, tra cứu dữ liệu và giới hạn byte đầu vào trước khi hash.

### Bước 3 — Hiệu chỉnh tham số có kiểm soát

Với Argon2id, chọn bộ nhớ và thời gian theo rủi ro ngoại tuyến và giới hạn tải, sau đó tinh chỉnh \`m\`, \`t\`, \`p\` theo phép đo. Với bcrypt, thay đổi \`cost\` theo các mức nhỏ và đo lại vì công việc tăng theo cấp số nhân. Với PBKDF2-HMAC, số vòng lặp là một đòn bẩy trực tiếp cho công việc tính toán; với scrypt phải đồng thời xét bộ nhớ, CPU và \`N/r/p\`.

Kết quả không nên chỉ là “hash mất 200 ms” mà là một **policy có phiên bản**, ví dụ:

~~~yaml
# Cấu hình minh họa, không phải mặc định bắt buộc
passwordHashPolicy:
  algorithm: argon2id
  memoryKiB: 65536
  iterations: 3
  parallelism: 1
  saltBytes: 16
  digestBytes: 32
  maxConcurrentHashesPerInstance: 6
  maxWaitingRegistrationsPerInstance: 12
  benchmarkEnvironment: "production-equivalent"
  reviewWhen: "thay đổi phần cứng, lưu lượng hoặc yêu cầu bảo mật"
~~~

Các khóa \`maxConcurrentHashesPerInstance\` và \`maxWaitingRegistrationsPerInstance\` trong ví dụ là **quy tắc điều phối ứng dụng**, không phải tham số mật mã của Argon2id. Giá trị 6/12 chỉ minh họa cách ghi chính sách và phải được benchmark riêng.

### Bước 4 — Thử dưới tải và tình huống lạm dụng

Chạy thử luồng đăng ký hợp lệ theo tải tăng dần, sau đó thử luồng yêu cầu bị từ chối sớm và yêu cầu đồng thời với đăng nhập. Xác nhận hành vi ở ngưỡng quá tải: không OOM, không tăng bộ nhớ vô hạn, không cấp tài khoản khi giao dịch chưa commit và không tự động giảm work factor chỉ vì queue đang dài.

### Bước 5 — Chốt ngưỡng và lịch xem xét lại

Ghi lại thuật toán, tham số, thư viện, hạ tầng, kết quả đo, giới hạn tài nguyên, ngày đánh giá và người phê duyệt. Đánh giá lại khi phần cứng mạnh hơn, mô hình đe dọa thay đổi, tỷ lệ đăng ký cao hơn hoặc phát hiện cấu hình cũ không còn phù hợp.

## 7. Tổ chức luồng đăng ký để tránh tiêu hao KDF vô ích

Thứ tự kiểm tra giúp giảm số lần chạy KDF trên request không hợp lệ, nhưng cũng phải bảo vệ dữ liệu người dùng và tránh rò rỉ sự tồn tại tài khoản.

~~~mermaid
flowchart TD
    A["Yêu cầu đăng ký qua HTTPS"] --> B["Giới hạn kích thước & định dạng dữ liệu"]
    B --> C["Kiểm tra hạn mức, abuse và trạng thái hệ thống"]
    C --> D{"Được phép tiếp tục?"}
    D -->|Không| E["Phản hồi theo chính sách, không chạy KDF"]
    D -->|Có| F["Kiểm tra email, chính sách mật khẩu, điều kiện đăng ký"]
    F --> G{"Đầu vào hợp lệ?"}
    G -->|Không| H["Thông báo kiểm tra đầu vào phù hợp"]
    G -->|Có| I["Xin một suất KDF có giới hạn"]
    I --> J{"Có suất trong ngưỡng chờ?"}
    J -->|Không| E
    J -->|Có| K["Hash với salt mới & work factor đã phê duyệt"]
    K --> L["Giao dịch lưu credential và trạng thái tài khoản"]
    L --> M["Xếp hàng thông báo xác minh email"]
    M --> N["Trả kết quả đăng ký"]
~~~

Các kiểm tra giá rẻ có thể làm trước KDF gồm cú pháp email, giới hạn độ dài theo byte, chính sách mật khẩu cơ bản, trạng thái chống lạm dụng, tính hợp lệ của phiên/bước xác minh đã hoàn thành. **Không lưu mật khẩu plaintext để “hash sau khi có tài nguyên”** trong database, message queue hoặc telemetry. Nếu chính sách yêu cầu xác minh email trước khi đặt mật khẩu, nên hoàn tất bước xác minh rồi **yêu cầu người dùng nhập mật khẩu ở bước sau**, thay vì giữ plaintext trong thời gian đợi email.

Việc kiểm tra email đã tồn tại cần xử lý thận trọng. Nếu endpoint trả kết quả khác nhau hoặc thời gian chênh lệch rõ rệt cho email có/không có tài khoản, kẻ tấn công có thể **liệt kê tài khoản**. Có thể sử dụng phản hồi trung tính, xử lý bất đồng bộ hoặc quy trình xác minh quyền sở hữu email; cách làm phải được kiểm thử, vì việc bỏ KDF cho tài khoản trùng có thể tạo chênh lệch thời gian. Ngược lại, tính KDF vô điều kiện cho mọi email trùng chỉ để che thời gian có thể làm DoS dễ hơn. Đây là quyết định kiến trúc cần cân bằng chống enumeration với ngân sách tài nguyên.

### Kiểm soát tải ở nhiều tầng

- **Tại edge/API gateway:** giới hạn số request theo nguồn, danh tính tạm thời, dấu hiệu bot và tổng lưu lượng; tránh phụ thuộc hoàn toàn vào IP vì nhiều người dùng chung NAT.
- **Tại ứng dụng:** giới hạn số suất KDF và kích thước hàng đợi; từ chối/giảm nhịp yêu cầu vượt ngưỡng thay vì chờ vô hạn.
- **Ở lớp tài khoản:** giới hạn đăng ký/khởi tạo xác minh trên cùng email hoặc domain theo rủi ro; tránh gửi email hàng loạt gây quấy rối.
- **Ở lớp tài nguyên:** giám sát CPU, RAM, queue time, số thao tác KDF và tỷ lệ timeout; có phương án điều phối tài nguyên riêng nếu đăng nhập bị ảnh hưởng.
- **Ở lớp dữ liệu:** ràng buộc duy nhất tài khoản, giao dịch nhất quán và TTL dọn dẹp tài khoản chưa xác minh; tránh giữ nhiều hash không cần thiết.

CAPTCHA hoặc bước xác minh tương tác có thể giúp giảm lạm dụng trong một số tình huống, nhưng **không phải biện pháp duy nhất** và không bảo vệ chống dò đoán offline.

## 8. Mã giả triển khai: hạn mức rồi mới hash

Đoạn dưới mô tả **hợp đồng hành vi**, không đại diện cho API thật của một ngôn ngữ cụ thể. Sơ đồ dùng thao tác \`withKdfPermit\` giới hạn số lần hash đang chạy và bảo đảm trả suất ngay cả khi lỗi.

~~~text
function register(request, context):
    requireHttps(request)
    rejectOversizedBody(request)
    enforceRegistrationRateLimits(context)

    email = normalizeAccountIdentifier(request.email)
    validateEmailAndRegistrationPolicy(email)
    validatePasswordPolicy(request.password)
    ensureEligibilityWithoutLeakingAccountExistence(email)

    # Không đưa plaintext password vào hàng đợi bền vững.
    # Hàng đợi chờ suất KDF phải ngắn và được giới hạn.
    withKdfPermit(timeout = configuredShortAdmissionTimeout):
        passwordBytes = encodePasswordWithDocumentedPolicy(request.password)
        encodedHash = passwordHasher.hash(
            passwordBytes,
            currentPolicy
        )
        # Thư viện tạo salt mới và mã hóa salt/chi phí vào hash.

    begin transaction
        createAccountInPendingOrActiveState(email)
        storePasswordHash(encodedHash)
        recordCredentialVersionAndTimestamps()
        enqueueEmailVerificationEventIfNeeded()
    commit transaction

    return registrationResponseAccordingToPrivacyPolicy()

function verifyPasswordAfterRegistration(account, submittedPassword):
    validateStoredHashFormatAndResourceBounds(account.passwordHash)
    valid = passwordHasher.verify(
        account.passwordHash,
        encodePasswordWithDocumentedPolicy(submittedPassword)
    )
    if not valid:
        return genericAuthenticationFailure()
    requireAccountStatusAndMFA(account)
    return issueSessionAfterAuthentication()
~~~

Trong sản phẩm thật, không nên giữ mật khẩu trong phạm vi biến lâu hơn cần thiết, không ghi plaintext hoặc hash ra log, và không dựa vào thao tác “xóa chuỗi khỏi bộ nhớ” như một bảo đảm tuyệt đối đối với runtime có garbage collector. Khi hệ thống dùng nhiều thuật toán để hỗ trợ bản ghi cũ, **đăng ký mới phải dùng thuật toán/chi phí hiện hành**, còn verify chọn cách xác minh được cho phép dựa trên bản ghi.

### Thứ tự giao dịch và ràng buộc duy nhất

Ví dụ hai request cùng đăng ký một email. Cả hai có thể vượt qua bước kiểm tra “email chưa tồn tại”, cùng tiêu tốn KDF, nhưng chỉ một giao dịch được chấp nhận bởi **ràng buộc duy nhất ở database**. Ứng dụng phải xử lý xung đột mà không ghi lộ mật khẩu, không tạo tài khoản nhân đôi và không trả lỗi nội bộ chi tiết cho người dùng. Các bộ lọc trước KDF chỉ tối ưu tải; **database vẫn là nơi thực thi tính nhất quán cuối cùng**.

Nếu email verification bắt buộc, có hai mô hình hợp lệ: (a) tạo tài khoản *pending* với hash đã bảo vệ rồi yêu cầu xác minh, hoặc (b) xác minh quyền sở hữu kênh trước rồi mới thu mật khẩu và hash. Mô hình (b) có thể giảm số hash cho email không xác minh, nhưng cần đảm bảo mã xác minh có thời hạn, chống đoán và không bị dùng làm bằng chứng vượt quyền. Chọn mô hình dựa trên UX, rủi ro và chi phí; **không lưu mật khẩu thô chờ email xác minh**.

## 9. Bảo toàn an toàn khi quá tải hoặc lỗi hạ tầng

Các lỗi cần được xác định trước để việc xử lý quá tải không phá vỡ chính sách:

| Lỗi hoặc điều kiện | Hành vi an toàn |
|---|---|
| Không còn suất KDF / quá ngưỡng queue | Giảm nhịp hoặc từ chối tạm thời, không tạo tài khoản chưa được hash, không âm thầm chọn KDF yếu hơn |
| Thư viện KDF trả lỗi hoặc thiếu RAM | Trả lỗi có kiểm soát, theo dõi sức khỏe dịch vụ, không lưu credential rỗng hoặc plaintext |
| Tạo hash thành công nhưng ghi database thất bại | Không xác nhận đăng ký thành công; cho phép thử lại với quy trình tạo hash và salt mới |
| Tạo tài khoản rồi gửi email xác minh thất bại | Dùng hàng đợi/outbox có khả năng gửi lại; không làm lộ mật khẩu hoặc phá trạng thái credential đã commit |
| Truyền tham số cost sai hoặc phiên bản thư viện đổi | Dùng cấu hình phê duyệt và test tương thích, chặn giá trị bất thường trước khi tiếp nhận |
| Ngừng hỗ trợ hash cũ | Có kế hoạch rehash sau đăng nhập hợp lệ hoặc đặt lại mật khẩu; không làm đứt luồng xác minh hiện hữu vô kế hoạch |
| Pepper được cấu hình nhưng KMS không dùng được | Fail closed; không bỏ pepper để ghi hash theo đường yếu hơn một cách âm thầm |

Không nên điều chỉnh work factor động theo mỗi request bằng cách giảm cost khi đông khách. Điều đó có thể tạo ra **hash yếu hơn đúng vào lúc kẻ tấn công đang chủ động gây tải**, dẫn đến nhiều tài khoản cần nâng cấp về sau. Nếu cần cập nhật tham số để vận hành, phải là thay đổi chính sách được phê duyệt, có giám sát và chiến lược rehash.

Hệ thống cũng nên cân nhắc **ưu tiên tài nguyên cho đăng nhập hợp lệ** và các thao tác khôi phục quan trọng. Một endpoint đăng ký mở không nên được phép độc chiếm pool password KDF đến mức khiến tất cả người dùng hiện hữu không thể đăng nhập.

## 10. Kết quả hash cần tự mô tả để nâng cấp lâu dài

Đăng ký là thời điểm tạo hash đầu tiên; không nên coi quyết định lúc này là bất biến. Ví dụ khi người dùng đăng ký bằng Argon2id cấu hình A, sau một năm hạ tầng đủ mạnh để tăng chi phí lên B:

1. Đăng ký mới dùng B ngay sau khi chính sách B được phê duyệt.
2. Người dùng cũ vẫn xác minh được bằng thông tin thuật toán, salt và chi phí của hash A.
3. Sau đăng nhập thành công, nếu thư viện đánh giá \`needsRehash\`, hệ thống tính hash B từ **mật khẩu vừa được nhập** với salt mới và cập nhật có điều kiện.
4. Người dùng lâu không đăng nhập cần chính sách chuyển tiếp hoặc đặt lại mật khẩu; không thể suy mật khẩu gốc từ hash A để “chuyển đổi hàng loạt” thành B.

Định dạng tự mô tả như PHC string của Argon2id làm việc này dễ hơn. Không cần lưu plaintext, không giải mã hash và không hash lại chính chuỗi hash cũ rồi coi như mật khẩu gốc. Nếu dùng pepper, bản ghi cần thêm **phiên bản pepper** và chính sách quản lý khóa riêng.

Mỗi lần tăng work factor phải được benchmark ở **cả tạo và xác minh**: nếu tăng chi phí đăng ký, đăng nhập của tài khoản mới cũng sẽ chịu chi phí mới. Kết quả vận hành phải kiểm tra tải cộng dồn từ đăng ký, đăng nhập, đổi và đặt lại mật khẩu.

## 11. Bài tập tính toán và đánh giá thiết kế

### Tình huống A — Tăng work factor có làm tăng độ trễ đăng ký?

Một nhóm nâng bcrypt \`cost=11\` lên \`cost=12\`. Nếu không có khác biệt đáng kể từ hạ tầng và điều kiện đo, lượng công việc cốt lõi của bcrypt thường tăng **xấp xỉ gấp đôi**.

**Phân tích:** Thời gian KDF trung bình cũng có thể tăng gần gấp đôi, nhưng request cuối cùng phụ thuộc thêm queue, DB và cạnh tranh CPU. Nhóm phải benchmark thực tế, kiểm tra lưu lượng hợp lệ và tổng chi phí đăng nhập sau khi chính sách được áp dụng. Không suy ra tăng độ an toàn “gấp đôi” theo cùng nghĩa xác suất mật khẩu được đoán; đó là tăng **chi phí mỗi phép thử** trong mô hình cụ thể.

### Tình huống B — 100 request/giây đều tới Argon2id

Giả sử mỗi phép hash chạy 0,25 giây và cấu hình bộ nhớ 64 MiB. Nếu thực sự bắt đầu 100 phép hash/giây ở trạng thái ổn định:

\[
L=100\times0{,}25=25,
\]

\[
RAM_{\mathrm{KDF}}\approx25\times64=1600\text{ MiB}.
\]

**Phân tích:** Số 1.600 MiB chưa bao gồm tài nguyên khác. Nếu instance không đủ CPU/RAM, thời gian xử lý tăng lên, khiến mức đồng thời và hàng đợi lớn hơn. Cần giới hạn số suất KDF, chặn yêu cầu lạm dụng và cân nhắc phân phối tải. Thêm RAM đơn thuần không giải quyết lưu lượng vô hạn.

### Tình huống C — Tiết kiệm bằng cách hash mật khẩu sau khi gửi email

Ứng dụng nhận mật khẩu, lưu plaintext vào bảng \`pending_registration\`, gửi email xác minh và chỉ hash sau khi người dùng bấm link.

**Phân tích:** Thiết kế này **không đạt**, vì mật khẩu plaintext nằm trong database, backup và có thể đi vào log. Nếu muốn xác minh email trước KDF, hãy xác minh email **trước khi yêu cầu người dùng nhập mật khẩu**. Hoặc hash ngay khi tạo bản ghi pending, chấp nhận chi phí và áp dụng biện pháp hạn chế lạm dụng.

### Tình huống D — Giảm cost mỗi khi CPU vượt 80%

Ứng dụng tự đổi Argon2id từ cấu hình mạnh sang cấu hình rất nhẹ nếu CPU cao hơn một ngưỡng.

**Phân tích:** Kẻ tấn công có thể chủ động làm tăng tải và khiến nhiều tài khoản mới được lưu với hash yếu. Cách phù hợp là giới hạn request KDF, giảm nhịp và trả lỗi quá tải có kiểm soát. Chính sách hash phải được thay đổi qua quy trình có phê duyệt và kế hoạch nâng cấp, không theo ngưỡng CPU tức thời.

### Tình huống E — Dùng cùng bộ tham số trên mọi hạ tầng

Một nhóm benchmark Argon2id trên laptop và triển khai nguyên kết quả lên container chỉ có một phần CPU core, RAM hạn chế.

**Phân tích:** Benchmark không phản ánh môi trường thật; khi tải tăng, latency và lỗi bộ nhớ có thể khác biệt lớn. Cần đo trên cấu hình tương đương production, dưới cả tải hợp lệ lẫn bất thường, và kiểm tra ảnh hưởng tới đăng nhập.

## 12. Bộ kiểm thử nghiệm thu

| Phép thử | Kết quả mong đợi |
|---|---|
| Hai lần đăng ký hoặc tạo hash với cùng mật khẩu | Salt mới cho mỗi lần, hash thường khác nhau, đều có thể xác minh khi được dùng đúng |
| Mật khẩu đúng và sai sau khi đăng ký | Đúng xác minh thành công; sai bị từ chối, không cấp phiên hợp lệ |
| Mật khẩu phổ biến/đã lộ, quá ngắn hoặc không đạt chính sách | Bị từ chối theo chính sách trước khi làm các phép KDF không cần thiết |
| Đầu vào Unicode và độ dài lớn | Có giới hạn byte và quy tắc mã hóa nhất quán; không cắt bớt âm thầm |
| Đăng ký đồng thời cùng email | Không tạo tài khoản trùng; xử lý xung đột giao dịch an toàn |
| Request bị rate limit hoặc không có suất KDF | Không chạy hash ngoài ngân sách, không tạo hash yếu hoặc credential plaintext |
| Lưu lượng tăng từ thấp tới cao | Quan sát được p50/p95/p99, CPU/RAM đỉnh, hàng đợi và lỗi trong giới hạn chấp nhận |
| Đăng ký và đăng nhập chạy đồng thời | Đăng ký không chiếm hết tài nguyên khiến dịch vụ đăng nhập bị đình trệ |
| Thư viện KDF lỗi hoặc DB không ghi được | Không có tài khoản nửa chừng; phản hồi và log lỗi không chứa mật khẩu |
| Chính sách hash đổi từ A sang B | Đăng ký mới dùng B; bản ghi A vẫn xác minh, và có đường nâng cấp an toàn |
| Account chưa xác minh email, gửi email lỗi | Chính sách pending và gửi lại hoạt động, không lưu mật khẩu plaintext |
| Xem log, metrics, queue, backup, crash reports | Không tìm thấy mật khẩu gốc hoặc pepper; hash được bảo vệ và phân quyền |

Không cần tạo bộ test chỉ để kiểm tra một hằng số cấu hình đã được khai báo. Cần kiểm chứng **hành vi hệ thống**: khi tải tăng, hash vẫn mạnh; khi lỗi xảy ra, mật khẩu không bị lộ; khi thay đổi thuật toán, ứng dụng vẫn xác minh và nâng cấp được.

## 13. Checklist trước khi đưa đăng ký vào production

- [ ] Đăng ký mới dùng password KDF chuyên dụng, có giải thích lựa chọn Argon2id/bcrypt/scrypt/PBKDF2 và phiên bản thư viện.
- [ ] Mỗi hash có salt riêng sinh bằng CSPRNG; bản ghi lưu đủ thuật toán, salt và tham số để xác minh về sau.
- [ ] Tham số work factor đã được benchmark trên môi trường gần production, có ghi p50/p95/p99, CPU và RAM.
- [ ] Đã tính công suất theo số phép KDF/giây, số tác vụ đồng thời và bộ nhớ cấp phát; có dự phòng cho burst.
- [ ] Có giới hạn request, hạn mức KDF đồng thời, hàng đợi hữu hạn và xử lý quá tải không làm giảm work factor.
- [ ] Có quy tắc xử lý email trùng/chưa xác minh và kiểm thử tránh lộ sự tồn tại tài khoản qua API.
- [ ] Kiểm tra đầu vào/độ dài byte, Unicode và chính sách mật khẩu trước KDF khi có thể, không cắt chuỗi âm thầm.
- [ ] Không lưu plaintext password ở bất kỳ trạng thái đăng ký, hàng đợi email, log, backup hay telemetry nào.
- [ ] Các giao dịch tạo tài khoản có ràng buộc duy nhất, lỗi an toàn và cơ chế phát thông báo phù hợp.
- [ ] Tải đăng ký không làm cạn ngân sách xác minh đăng nhập; có metric, cảnh báo và quy trình xử lý sự cố.
- [ ] Có chính sách thay đổi work factor, rehash sau xác minh hợp lệ và hỗ trợ bản ghi có thuật toán/chi phí cũ.

**Kết luận:** Chi phí password hashing cho đăng ký phải được chọn để **mỗi phép thử đoán ngoại tuyến trở nên tốn kém**, trong khi ứng dụng vẫn **kiểm soát được số phép hash do người dùng chưa xác thực kích hoạt**. Thiết kế tốt có một thuật toán password KDF phù hợp, salt mới cho từng hash, tham số được benchmark, ngân sách CPU/RAM rõ ràng, admission control và cơ chế cập nhật hash theo thời gian. Tăng work factor chỉ có ý nghĩa khi hệ thống còn đủ tài nguyên để xử lý đăng ký và bảo vệ đăng nhập một cách tin cậy.
