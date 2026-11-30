# Đánh đổi CPU với memory trong password hashing

Khi chọn thuật toán lưu mật khẩu, ta thường muốn tăng chi phí mà kẻ tấn công phải trả cho **mỗi lần thử đoán ngoại tuyến**. Một cách là bắt thuật toán lặp lại rất nhiều phép tính CPU. Cách khác là buộc thuật toán cần một lượng **bộ nhớ lớn với các lần truy cập dữ liệu phụ thuộc nhau**, để đối thủ khó tăng thông lượng bằng cách chạy hàng nghìn phép đoán song song trên phần cứng có tài nguyên bộ nhớ hữu hạn. Cơ chế thứ hai được gọi là **memory hardness**.

Vấn đề thực tế nằm ở **đánh đổi CPU với memory** (*time–memory trade-off*): nếu đối thủ cấp ít RAM hơn mức thuật toán được thiết kế để sử dụng, họ có thể phải tái tính nhiều trạng thái trung gian, tăng thời gian hoặc lượng công việc cho một lần thử. Nhưng ở phía hệ thống đăng ký và đăng nhập, tăng RAM cho mỗi phép hash cũng làm giảm số yêu cầu có thể xử lý đồng thời. Vì vậy, lựa chọn tham số phải xét **chi phí tấn công và tính sẵn sàng của dịch vụ** trong cùng một thiết kế.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu cuối cùng là lưu và xác minh mật khẩu an toàn trước việc dò đoán hash bị lộ, không lưu mật khẩu dưới dạng mã hóa có thể giải mã; hiểu vai trò của salt, so sánh Argon2id, bcrypt, scrypt, PBKDF2, điều chỉnh work factor và hỗ trợ nâng cấp hash. Bài thuộc chương **Memory hardness**, tập trung vào cơ chế và cách ra quyết định khi tăng thời gian tính so với tăng bộ nhớ.

## 1. Ba loại tài nguyên cần phân biệt

Trong một phép password hashing, có ít nhất ba đại lượng cần đo:

| Đại lượng | Ý nghĩa | Vì sao ảnh hưởng tới chi phí đoán |
|---|---|---|
| **Thời gian tính** | Thời gian một lần chạy hoàn thành, gồm thời gian CPU và chờ bộ nhớ | Quy định độ trễ của từng phép đoán, nhưng không trực tiếp nói được thông lượng trên nhiều thiết bị |
| **Dung lượng bộ nhớ** | Lượng RAM/VRAM cần giữ trạng thái làm việc trong một lần chạy | Làm giảm số phép đoán có thể thực hiện song song khi tổng bộ nhớ có giới hạn |
| **Băng thông và độ trễ truy cập bộ nhớ** | Tốc độ và thời gian đọc/ghi các vùng dữ liệu trong trạng thái làm việc | Có thể tạo nút thắt ngay cả khi vẫn còn đủ dung lượng RAM/VRAM |

Không nên xem các đại lượng trên là một con số duy nhất. Một thuật toán dùng nhiều RAM không nhất thiết cần CPU mạnh hơn theo cùng tỉ lệ. Tương tự, tăng số vòng lặp có thể làm phép hash chậm hơn nhưng không tăng lượng trạng thái cần giữ.

**Memory-hard** không đơn thuần có nghĩa “cấp phát một mảng lớn”. Một thiết kế memory-hard phải có cấu trúc phụ thuộc dữ liệu khiến việc bỏ lưu trạng thái để tiết kiệm bộ nhớ dẫn tới chi phí bổ sung đáng kể. Chỉ cấp phát một mảng rồi không dùng đến nó sẽ không cản trở đối thủ tối ưu bộ nhớ.

### CPU-bound và memory-bound khác nhau thế nào?

- Một hàm tính toán **CPU-bound** bị giới hạn chủ yếu bởi tốc độ thực hiện phép toán. Đối thủ có nhiều nhân xử lý hoặc phần cứng chuyên dụng có thể tăng thông lượng nếu bộ nhớ cho mỗi tác vụ nhỏ.
- Một phép tính **memory-capacity-bound** cần nhiều bộ nhớ riêng cho mỗi ứng viên; số tác vụ song song bị giới hạn bởi dung lượng khả dụng.
- Một phép tính **memory-bandwidth/latency-bound** liên tục truy cập trạng thái trong RAM hoặc VRAM; thêm nhân xử lý không cải thiện tương ứng nếu đường truyền dữ liệu đã bão hòa.

Các tình huống này có thể xảy ra đồng thời. Khi điều chỉnh một password KDF, cần đo trên phần cứng thật để biết điểm nghẽn ở đâu.

## 2. Mô hình tấn công: tại sao phải nghĩ đến bộ nhớ?

Giả sử đối thủ đã lấy được một bảng tài khoản có password hash và salt. Nếu ứng dụng dùng SHA-256 trực tiếp, mỗi phép thử ứng viên rất nhanh. Nếu ứng dụng dùng PBKDF2-HMAC với nhiều vòng lặp, mỗi phép thử tốn thêm công việc tính toán. Với Argon2id hoặc scrypt được cấu hình phù hợp, mỗi phép thử còn phải xử lý một vùng dữ liệu bộ nhớ đáng kể.

~~~mermaid
flowchart LR
    A["Mật khẩu ứng viên"] --> B["Password KDF"]
    S["Salt từ bản ghi"] --> B
    P["Chi phí: thời gian và bộ nhớ"] --> B
    B --> C{"Khớp hash đã lưu?"}
    C -->|Không| D["Thử ứng viên tiếp theo"]
    C -->|Có| E["Đã tìm được giá trị được chấp nhận"]
~~~

Đối thủ không cần “giải mã hash”. Họ thử các mật khẩu có xác suất cao, tính kết quả xác minh và so khớp. **Salt ngẫu nhiên riêng cho từng hash** khiến các bản ghi không dễ dùng chung phép tính đã chuẩn bị trước, nhưng salt được lưu công khai và không tăng entropy vốn có của mật khẩu.

Phân biệt hai con đường:

| Đường tấn công | Đối thủ có gì? | Biện pháp có ý nghĩa chính |
|---|---|---|
| **Online** | Chỉ gửi mật khẩu ứng viên qua API đăng nhập | Rate limit, kiểm soát bot, MFA, thông báo lỗi chung và giới hạn tải KDF |
| **Offline** | Đã có hash, salt và tham số; thử trên hạ tầng riêng | Mật khẩu khó đoán, salt riêng, password KDF có chi phí phù hợp, quản lý pepper nếu dùng |

Rate limiting của API **không hạn chế** số lần đoán ngoại tuyến trên bản sao hash. Ngược lại, tăng memory cost không tự ngăn được bot gửi lượng lớn request đăng nhập khiến chính máy chủ phải cấp phát RAM liên tục.

## 3. Time–memory trade-off là gì?

Giả sử thuật toán cần tính một chuỗi trạng thái trung gian rồi nhiều lần truy cập các trạng thái đã tính. Có hai cách triển khai tổng quát:

1. **Giữ nhiều trạng thái trong bộ nhớ:** sử dụng RAM lớn hơn nhưng tránh tính lại chúng, giúp phép hash chạy theo thiết kế thông thường.
2. **Chỉ giữ một phần trạng thái:** giảm bộ nhớ phải cấp phát nhưng khi cần dữ liệu đã bỏ, thuật toán phải tái tính hoặc lấy lại dữ liệu bằng một phương án chậm khác.

~~~text
Phương án đủ bộ nhớ:
  Tính trạng thái A, B, C, D, E ...
  Lưu trạng thái cần thiết trong RAM
  Truy cập lại khi cần
  -> Tốn RAM, ít tái tính hơn

Phương án giảm bộ nhớ:
  Tính trạng thái A, B, C ...
  Chỉ giữ một phần
  Khi cần trạng thái đã bỏ -> tính lại từ trạng thái còn giữ
  -> Ít RAM hơn, thêm tính toán và truy cập phụ
~~~

Đây là **đánh đổi thời gian–bộ nhớ** (*time–memory trade-off*, TMTO). Độ khó của việc tiết kiệm RAM phụ thuộc vào cấu trúc thuật toán, lịch truy cập dữ liệu và chiến lược của đối thủ. Không thể kết luận đơn giản rằng “giảm RAM còn một nửa thì CPU tăng đúng gấp đôi”.

Với một password KDF memory-hard, người thiết kế muốn những phương án tiết kiệm bộ nhớ của đối thủ **không tạo được lợi thế chi phí tổng thể quá lớn**. Trong phân tích chuyên sâu có thể dùng các khái niệm như chi phí tính toán, dung lượng/băng thông bộ nhớ, *cumulative memory cost* hoặc các thước đo diện tích–thời gian của phần cứng. Chúng không thay thế benchmark thông thường, mà giải thích vì sao độ trễ của **một** tác vụ chưa phản ánh đầy đủ chi phí của **nhiều** tác vụ chạy song song.

### Memory hardness không phải là rào cản tuyệt đối

- Đối thủ vẫn có thể mua nhiều RAM/VRAM hoặc dùng nhiều máy.
- Một số dạng tối ưu có thể giảm bộ nhớ với chi phí tính lại chấp nhận được, tùy thuật toán và tham số.
- Kết quả phụ thuộc phần cứng: GPU có băng thông cao nhưng dung lượng VRAM có hạn; CPU thường có bộ nhớ hệ thống lớn hơn và đặc điểm truy cập khác.
- Nếu mật khẩu rất phổ biến hoặc đã bị lộ ở dịch vụ khác, đối thủ chỉ cần ít ứng viên; dù mỗi lần thử đắt, mật khẩu vẫn có thể bị đoán.
- Không có căn cứ để nói “dùng 128 MiB ⇒ an toàn 128 bit”. MiB đo dung lượng bộ nhớ, còn bit entropy mô tả tính khó đoán của mật khẩu được sinh ra.

## 4. Tại sao tăng CPU không tương đương tăng bộ nhớ?

Giả sử hai cấu hình được đo trên cùng máy và cùng cho độ trễ một lần hash là 250 ms:

- **Cấu hình A:** KDF chủ yếu tăng số phép lặp CPU, bộ nhớ cho mỗi phép thử tương đối nhỏ.
- **Cấu hình B:** KDF memory-hard với vùng trạng thái lớn, truy cập bộ nhớ nhiều, đồng thời có chi phí CPU.

Đối thủ có thể dùng phần cứng tăng tốc để chạy nhiều phép thử theo cấu hình A. Với B, họ phải tính cả **số vùng nhớ chạy đồng thời**, khả năng cấp phát bộ nhớ, băng thông và chi phí tính lại nếu giảm bộ nhớ. Như vậy, **cùng thời gian 250 ms trên một máy không chứng minh cùng mức chống dò đoán ngoại tuyến**.

Không có công thức chung để chuyển “64 MiB bộ nhớ” thành “bao nhiêu lần lặp CPU” có bảo mật tương đương. Để so sánh, cần:

1. Cùng một mô hình đối thủ và ngân sách phần cứng.
2. Tham số và phiên bản thư viện cụ thể.
3. Thông lượng đoán ứng viên thực tế hoặc ước lượng có căn cứ trên phần cứng liên quan.
4. Đặc điểm đa mục tiêu khi đối thủ nhắm nhiều hash khác salt.
5. Chi phí vận hành hợp lệ trên phía máy chủ.

Trong báo cáo thiết kế, nên nói rõ **điều gì đã đo, điều gì chỉ là giả định** và không suy diễn một chỉ số latency thành “số năm để crack” chắc chắn.

## 5. Các thuật toán đặt chi phí vào đâu?

| Thuật toán | Cách điều chỉnh điển hình | Đặc tính bộ nhớ | Ý nghĩa đối với đánh đổi CPU/memory |
|---|---|---|---|
| **Argon2id** | Bộ nhớ m, số lượt t, mức song song p | Bộ nhớ được cấu hình rõ ràng, có lịch xử lý khối phụ thuộc | Cho phép cân bằng chi phí bộ nhớ, thời gian và khả năng song song |
| **scrypt** | N, r, p | Dùng bộ nhớ lớn cho cấu trúc xử lý của thuật toán | Chi phí giảm bộ nhớ phụ thuộc vào cấu trúc scrypt và chiến lược tái tính |
| **bcrypt** | Cost factor | Dùng trạng thái bộ nhớ tương đối nhỏ so với Argon2id/scrypt cấu hình nhiều MiB | Chủ yếu tăng công việc tính toán; không tạo memory cost lớn có thể điều chỉnh tương tự |
| **PBKDF2-HMAC** | Số vòng lặp và hàm HMAC | Bộ nhớ làm việc tương đối nhỏ | Chủ yếu tăng số phép tính; đối thủ có thể khai thác song song trên phần cứng phù hợp |

Đây là mô tả khác biệt về **kiểu tài nguyên**, không phải bảng xếp hạng an toàn tuyệt đối. Thuật toán nào phù hợp còn phụ thuộc khả năng triển khai, yêu cầu tiêu chuẩn/tuân thủ, thư viện và tham số cụ thể. Một cấu hình Argon2id quá nhẹ không mặc nhiên an toàn hơn mọi cấu hình được phê duyệt của thuật toán khác.

### 5.1. Argon2id

Argon2id thường là lựa chọn ưu tiên cho hệ thống mới khi nền tảng và thư viện hỗ trợ. Thuật toán kết hợp các đặc điểm của Argon2i và Argon2d, sử dụng lịch truy cập dữ liệu hỗn hợp để cân bằng các mục tiêu bảo mật. Vì vậy không nên tự thay đổi cách đánh địa chỉ bộ nhớ hoặc tạo biến thể Argon2 riêng.

Ba tham số cần hiểu chính xác:

- **m — memory cost:** tổng lượng bộ nhớ làm việc được cấu hình, thường biểu diễn theo KiB. Ví dụ m = 65536 KiB tương đương 64 MiB.
- **t — time cost:** số lượt đi qua cấu trúc bộ nhớ theo đặc tả; tăng t thường tăng công việc và thời gian nhưng mức tăng thực tế phải đo.
- **p — parallelism:** số lane/khả năng xử lý song song theo thuật toán. Tăng p thay đổi lịch thực thi và tải CPU; **không tự động nhân tổng memory cost m lên p**. Thư viện có thể tạo nhiều luồng hoặc xử lý lanes theo cách riêng.

Với nhiều API cấp cao, m là **tổng** bộ nhớ làm việc của một phép Argon2id, được chia giữa các lane tương ứng, không phải “m MiB cho mỗi lane”. Dù vậy, tổng bộ nhớ tiến trình còn gồm overhead và buffer của thư viện. Cũng cần tuân theo ràng buộc hợp lệ giữa m, t và p mà triển khai áp đặt; không chấp nhận các tham số tùy ý lấy từ dữ liệu bị sửa.

Ví dụ một cấu hình minh họa:

~~~text
algorithm    = argon2id
memory_cost  = 65536 KiB  # 64 MiB cho toàn bộ phép hash
time_cost    = 3
parallelism  = 1
salt_length  = 16 bytes
hash_length  = 32 bytes
~~~

**Đây không phải bộ tham số bắt buộc**. Lựa chọn thực tế cần dựa vào khuyến nghị an toàn phù hợp, benchmark trên hạ tầng của tổ chức và khả năng xử lý tải đồng thời.

Chuỗi hash tự mô tả kiểu PHC có thể có dạng:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<hash_base64>
~~~

Các phần trong dấu ngoặc nhọn chỉ là chỗ giữ chỗ, không phải hash thật. Thư viện tạo salt mới cho từng hash, lưu các tham số cần xác minh; pepper nếu dùng được quản lý như bí mật riêng.

### 5.2. scrypt

scrypt có các tham số N (hệ số chi phí, thường là lũy thừa của 2 trong những API phổ biến), r (kích thước khối) và p (hệ số song song). Một ước lượng bộ nhớ cho **một khối tính scrypt** thường có dạng:

~~~text
memory_core_bytes ~= 128 * N * r
~~~

Đây chỉ là kích thước lõi xấp xỉ; một triển khai có thể dùng thêm buffer, và mức bộ nhớ đỉnh phụ thuộc cách xử lý p và khả năng song song thực tế. **Không nhân p một cách máy móc vào con số trên rồi gọi đó là RSS bắt buộc**, cũng không bỏ qua p khi tính thông lượng hoặc số công việc.

Thay đổi N, r hoặc p có thể ảnh hưởng đồng thời chi phí tính, dung lượng và khả năng song song. Tham số cần được đo, giới hạn và lưu trong định dạng cho phép xác minh về sau.

### 5.3. bcrypt và PBKDF2

bcrypt điều khiển công việc chủ yếu bằng cost factor; tăng cost một đơn vị thường làm lượng công việc lõi xấp xỉ gấp đôi. Một số triển khai chỉ dùng **72 byte đầu tiên của mật khẩu**: giới hạn theo byte khác số ký tự Unicode, vì vậy ứng dụng không được âm thầm cắt mật khẩu hoặc đặt thêm bước xử lý mà không có chính sách tương thích.

PBKDF2-HMAC điều chỉnh bằng số vòng lặp và loại PRF/HMAC. Việc tăng số vòng lặp làm mỗi phép thử tốn CPU hơn, nhưng không tạo vùng làm việc memory-hard lớn như cấu hình Argon2id hoặc scrypt. Trong các môi trường có ràng buộc tiêu chuẩn hoặc thư viện, PBKDF2-HMAC vẫn có thể phù hợp nếu tham số được lựa chọn theo chính sách đã phê duyệt.

**Không nên thay thế bất kỳ password KDF nào bằng MD5, SHA-1 hoặc SHA-256 trực tiếp**, kể cả khi đã thêm salt bằng một phép nối đơn giản. Các hàm hash nhanh không được thiết kế để đặt chi phí cao lên từng phép thử mật khẩu.

## 6. Bộ nhớ cấu hình khác với tổng RAM của ứng dụng

Đối với Argon2id có m = 65536 KiB, ta thường nói mỗi phép hash “dùng 64 MiB”. Con số này chỉ nêu **memory cost của thuật toán**. Tổng tài nguyên thực tế còn chịu ảnh hưởng của:

- Buffer đầu vào/đầu ra, bộ nhớ tạm và metadata của thư viện.
- Bộ nhớ runtime, garbage collector, stack luồng, TLS và thư viện nền.
- Số phép hash được chạy đồng thời, không chỉ số request đang mở.
- Các tác vụ ứng dụng khác: API, database client, cache, hàng đợi, logging.
- Hạn mức CPU/RAM của container, NUMA và thực tế có swap hoặc chịu memory pressure.
- Cách thư viện triển khai p lanes và cách hệ điều hành lập lịch.

Một hàm hash dùng RAM lớn có thể bị hệ thống đẩy dữ liệu ra swap khi thiếu RAM, làm thời gian xử lý tăng đột biến. Không được xem swap là phương án tăng công suất an toàn; độ trễ lớn, cạn tài nguyên và lưu dấu dữ liệu nhạy cảm trong bộ nhớ ngoài có thể tạo thêm rủi ro vận hành.

### Ước lượng RAM đồng thời

Nếu có **C** phép hash đang chạy cùng lúc và mỗi phép được cấu hình **M MiB**, ước lượng tối thiểu cho vùng làm việc là:

~~~text
RAM_KDF_configured ~= C * M
RAM_total          > RAM_KDF_configured
~~~

Ví dụ:

| Số phép Argon2id đồng thời | m cho mỗi phép | Tổng vùng làm việc cấu hình |
|---:|---:|---:|
| 4 | 64 MiB | 256 MiB |
| 8 | 64 MiB | 512 MiB |
| 16 | 64 MiB | 1.024 MiB = 1 GiB |
| 8 | 128 MiB | 1.024 MiB = 1 GiB |
| 16 | 128 MiB | 2.048 MiB = 2 GiB |

Đây là **phép nhân tài nguyên cấu hình**, không phải đo RSS, mức RAM đỉnh hoặc công suất thực tế. Nếu mỗi phép hash phải chạy lâu hơn do CPU/memory contention, số yêu cầu đang chờ và độ trễ tăng; hệ thống cần **giới hạn concurrent KDF riêng** thay vì cấp phát cho mọi request đến.

### Liên hệ tốc độ yêu cầu và độ đồng thời

Tại trạng thái ổn định, Little's Law cho phép ước lượng:

~~~text
L = lambda * W

L      = số tác vụ KDF đang chạy trung bình
lambda = tốc độ bắt đầu/hoàn tất tác vụ ở trạng thái ổn định, tác vụ/giây
W      = thời gian trung bình trong giai đoạn thực thi KDF, giây
~~~

Giả sử đo được **40 phép hash/giây**, mỗi phép ở giai đoạn KDF trung bình **0,2 giây**:

~~~text
L             = 40 * 0.2 = 8 phép đang chạy trung bình
M             = 128 MiB
RAM_configured ~= 8 * 128 = 1024 MiB = 1 GiB
~~~

Kết quả trên không phải giới hạn đỉnh: burst có thể làm số tác vụ lớn hơn và W tăng khi tài nguyên bão hòa. CPU cũng phải đủ để xử lý 40 phép/giây; có 1 GiB RAM cho KDF **chưa chắc** đạt được thông lượng đó.

## 7. Đối thủ đánh đổi CPU với memory ra sao?

Đối thủ không nhất thiết triển khai KDF theo đúng cách tối ưu độ trễ của ứng dụng. Họ có thể ưu tiên **giá thành mỗi phỏng đoán** hoặc **số phỏng đoán trong một khoảng thời gian**:

- **Đầu tư bộ nhớ lớn:** chạy nhiều tác vụ, mỗi tác vụ có đủ RAM/VRAM, giảm việc phải tái tính trạng thái.
- **Tiết kiệm bộ nhớ mỗi tác vụ:** giữ ít dữ liệu hơn và tính lại khi cần; phù hợp nếu chi phí RAM/VRAM đắt hơn công việc CPU bổ sung, nhưng khả năng lời/lỗ phụ thuộc thuật toán.
- **Đổi loại phần cứng:** GPU/ASIC, CPU có RAM lớn hoặc nhiều máy có kết nối khác nhau sẽ có tỷ lệ CPU/bộ nhớ/băng thông khác nhau.
- **Đổi chiến lược đoán:** tập trung các mật khẩu phổ biến, một tập người dùng mục tiêu hoặc nhiều hash đã lộ; điều này thay đổi tổng ngân sách cần thiết.

### Ví dụ giới hạn sức chứa

Giả sử một thiết bị tấn công có **8 GiB bộ nhớ khả dụng riêng cho các tác vụ KDF**, và mỗi tác vụ cần **128 MiB** vùng làm việc theo cấu hình:

~~~text
8 GiB / 128 MiB = 64 tác vụ song song (trần dung lượng lý thuyết)
~~~

Con số **64** chưa tính phần mềm, trạng thái khác, băng thông, xử lý CPU và lựa chọn tái tính để giảm bộ nhớ. Đó **không phải** 64 lần bẻ khóa mỗi giây hay một bảo đảm thuật toán chống được mọi GPU. Nếu đối thủ dùng kỹ thuật tiết kiệm bộ nhớ, số tác vụ khả thi có thể thay đổi nhưng chi phí tính toán tăng, phải được phân tích hoặc đo cho đúng chiến lược.

### Vì sao không thể lấy một tỷ lệ RAM thay cho “bit bảo mật”?

Giảm từ 128 MiB xuống 64 MiB không chứng minh kẻ tấn công “mất thêm 1 bit” hoặc “phải chạy gấp đôi thời gian”. Lợi ích phụ thuộc vào cách dữ liệu được truy cập, số lượt tính, mức song song, băng thông và công cụ tối ưu. Cũng không thể nói tăng m gấp đôi luôn tăng bảo mật gấp đôi.

Khi có các tài liệu phân tích TMTO của thuật toán, cần áp dụng chúng trong đúng mô hình tham số và phần cứng. Đối với thiết kế ứng dụng, các kết luận phải được kiểm chứng thêm bằng benchmark, tính công suất và mô hình rủi ro chấp nhận được.

## 8. Điều chỉnh m, t, p như thế nào?

Với Argon2id, ba tham số **m, t, p** tương tác với nhau. Khi thay đổi một tham số, có thể thấy độ trễ, thông lượng và mức dùng CPU/RAM cùng thay đổi.

### Tăng m khi phù hợp

Tăng memory cost buộc mỗi phép tính giữ và xử lý nhiều trạng thái hơn. Nó có thể làm giảm số tác vụ đối thủ chạy song song trên phần cứng bị giới hạn bộ nhớ. Tuy nhiên phía ứng dụng cũng giảm số suất KDF theo RAM, và bộ nhớ/băng thông có thể trở thành điểm nghẽn trước CPU.

### Tăng t khi phù hợp

Tăng time cost làm thuật toán đi qua bộ nhớ thêm lượt. Điều này thường tăng thời gian và lượng công việc mỗi phép hash, nhưng không có nghĩa nó luôn thay thế được việc tăng m: hai thay đổi gây áp lực tài nguyên khác nhau và có tác động TMTO không giống nhau.

### Thay p có chủ đích

Tham số p điều khiển mức song song của thuật toán, không phải số phép hash của nhiều người dùng đang chạy đồng thời. Nếu tăng p, thư viện có thể sử dụng nhiều nhân CPU hơn **cho một lần hash** và rút ngắn thời gian thành phẩm trên máy nhiều core, nhưng cạnh tranh CPU có thể làm thông lượng tổng giảm dưới tải. Tổng m không tự động tăng p lần. Không tăng p chỉ vì server có nhiều core mà bỏ qua benchmark toàn hệ thống.

### Ma trận benchmark tham khảo

Các cấu hình trong bảng **chỉ để thử nghiệm**, chưa có kết quả đo nên không thể kết luận cấu hình nào tốt nhất:

| Cấu hình thử | m | t | p | Mục đích so sánh |
|---|---:|---:|---:|---|
| A | 64 MiB | 3 | 1 | Đường cơ sở |
| B | 128 MiB | 3 | 1 | Ảnh hưởng khi tăng bộ nhớ, giữ t và p |
| C | 64 MiB | 4 | 1 | Ảnh hưởng khi tăng lượt tính, giữ m và p |
| D | 64 MiB | 3 | 2 | Ảnh hưởng khi tăng số lane song song |
| E | 128 MiB | 2 | 1 | Quan sát một điểm đánh đổi khác giữa m và t |

Cần ghi tối thiểu cho từng cấu hình: latency p50/p95/p99, thông lượng tác vụ/giây, RSS đỉnh, CPU sử dụng, số suất KDF đồng thời, lỗi/timeout, và hành vi dưới tải pha trộn đăng ký–đăng nhập–đặt lại mật khẩu. Cùng một thời gian hash đơn lẻ không có nghĩa các cấu hình tương đương về an toàn ngoại tuyến.

## 9. Quy trình benchmark có thể lặp lại

### Bước 1 — Nêu rõ mục tiêu an toàn và ngân sách dịch vụ

Xác định mô hình lộ database; thuật toán được phép; phạm vi tài khoản; phần cứng triển khai; mục tiêu p95/p99 đăng nhập, đăng ký; hạn mức RAM và CPU từng instance; và phần tài nguyên cần dành cho các request khác. Không chọn chi phí chỉ theo cảm giác “càng lớn càng tốt”.

### Bước 2 — Đo một phép KDF trong môi trường gần production

Dùng **thư viện/phiên bản thật**, CPU quota, bộ nhớ container và cấu hình runtime giống triển khai. Chạy đủ mẫu để đo biến thiên, phân biệt thời gian tính KDF với tổng thời gian API (bao gồm mạng, DB, rate limit và MFA). Không lấy một lần thử trên laptop làm cơ sở duy nhất.

### Bước 3 — Đo dưới các mức đồng thời

Thử từ 1 suất KDF đến các mức 2, 4, 8... trong ngân sách an toàn. Quan sát thông lượng, CPU, RSS đỉnh, băng thông bộ nhớ, hàng đợi, lỗi cấp phát và tình huống swap/throttling. Kiểm tra cùng lúc request **đăng nhập** và **đăng ký** để tránh endpoint mở cho khách ẩn danh chiếm tài nguyên xác minh của người dùng hợp lệ.

### Bước 4 — Đo trường hợp quá tải

Với số request vượt năng lực, hệ thống phải từ chối hoặc điều tiết theo chính sách **trước khi** cấp phát không kiểm soát. Giới hạn số suất thực thi và hàng đợi hữu hạn. Không giảm m/t/cost theo request khi CPU cao, vì có thể vô tình tạo hash yếu hơn đúng lúc bị tấn công.

### Bước 5 — Chọn policy, lưu tham số, định lịch nâng cấp

Chọn cấu hình đáp ứng mức bảo vệ và ngân sách vận hành đã được phê duyệt; ghi rõ thuật toán, phiên bản, m/t/p, salt, độ dài output, nguồn thư viện, hạ tầng benchmark và ngày xem xét lại. Khi tăng tham số, đăng ký và đặt lại mật khẩu mới dùng policy hiện hành; các hash cũ được xác minh bằng tham số gắn trong bản ghi và có thể **rehash sau khi người dùng xác thực thành công**.

### Mẫu biểu ghi kết quả

~~~text
policy_id            = "argon2id-policy-v3"
algorithm/version    = ...
m/t/p                = ...
library/version      = ...
CPU quota / RAM      = ...
instance count       = ...
single hash p50/p95  = ...
mixed load p95/p99   = ...
throughput           = ... KDF/s
peak RSS             = ... MiB
max concurrent KDF   = ...
max queue length     = ...
timeout/error rate   = ...
approval date        = ...
rebenchmark trigger  = thay đổi phần cứng/tải/tiêu chuẩn bảo mật
~~~

Các dấu ba chấm là chỗ cần điền **kết quả đo**, không phải giá trị đã kiểm nghiệm.

## 10. Tích hợp memory-hard KDF vào đăng ký và đăng nhập

Một cấu hình memory-hard có chi phí cao sẽ vô ích nếu ứng dụng để request chưa xác thực kích hoạt KDF không giới hạn. Phải xử lý bảo vệ tài nguyên **trước** hoặc song song với bảo vệ hash.

~~~mermaid
flowchart TD
    A["Request đăng ký hoặc đăng nhập"] --> B["Kiểm tra đầu vào và hạn mức"]
    B --> C{"Cho phép xử lý?"}
    C -->|Không| D["Phản hồi an toàn, không chiếm suất KDF"]
    C -->|Có| E["Đăng ký suất KDF hữu hạn"]
    E --> F{"Có suất trong hạn chờ?"}
    F -->|Không| D
    F -->|Có| G["Password KDF với bộ nhớ và chi phí cố định theo policy"]
    G --> H{"Loại tác vụ"}
    H -->|Đăng ký / đổi mật khẩu| I["Lưu hash với salt mới"]
    H -->|Đăng nhập| J["Verify hash đã lưu"]
    J --> K["Kiểm tra MFA, trạng thái và nâng cấp hash khi cần"]
~~~

Mã giả sau minh họa kiểm soát tài nguyên, không phải API của một framework:

~~~text
function register(account, rawPassword, requestContext):
    validateRequestAndPasswordPolicy(rawPassword)
    enforceRegistrationRateLimit(requestContext)

    withLimitedKdfPermit(maxConcurrent, maxQueueWait):
        hash = passwordHasher.hash(
            encodePasswordByPolicy(rawPassword),
            currentArgon2idPolicy
        )  # Salt mới được thư viện sinh an toàn.

    saveAccountAndHashAtomically(account, hash)

function login(account, rawPassword, requestContext):
    enforceLoginRateLimit(account, requestContext)
    validateStoredHashFormatAndCostBounds(account.passwordHash)

    withLimitedKdfPermit(maxConcurrent, maxQueueWait):
        verified = passwordHasher.verify(
            account.passwordHash,
            encodePasswordByPolicy(rawPassword)
        )

    if not verified:
        return genericAuthenticationFailure()

    if passwordHasher.needsRehash(account.passwordHash, currentArgon2idPolicy):
        withLimitedKdfPermit(maxConcurrent, maxQueueWait):
            newHash = passwordHasher.hash(
                encodePasswordByPolicy(rawPassword),
                currentArgon2idPolicy
            )
        replaceHashIfCredentialUnchanged(account, newHash)

    requireAccountChecksAndMFA(account)
    return issueAuthorizedSession()
~~~

Một lần đăng nhập thành công có thể phát sinh **hai** phép KDF: một lần xác minh hash cũ và một lần tạo hash mới nếu cần nâng cấp. Do đó benchmark chỉ đường đăng nhập thông thường sẽ đánh giá thiếu tài nguyên cho đợt migration. Cần phân phối thời điểm nâng cấp có kiểm soát mà không làm mất các kiểm soát bảo mật.

Trong triển khai thực tế:

- Giới hạn kích thước request và mật khẩu bằng quy tắc rõ ràng, tránh cấp phát không cần thiết; xử lý Unicode nhất quán, không âm thầm cắt byte mật khẩu.
- Dùng API **hash/verify** của thư viện đã được kiểm chứng; không tự viết hàm Argon2id, scrypt hoặc phép so sánh digest.
- Kiểm tra thuật toán và giới hạn m/t/p hoặc các tham số từ bản ghi lưu, không cho phép bản ghi bị sửa ép verifier cấp phát RAM khổng lồ.
- Với tài khoản không tồn tại, giảm rò rỉ thông tin qua phản hồi/timing bằng thiết kế phù hợp; trường hợp dùng hash giả cũng phải tính ngân sách KDF.
- Cần ràng buộc cập nhật để rehash không ghi đè hash của lần đổi mật khẩu xảy ra đồng thời.
- Không log plaintext password, pepper, token xác thực hoặc giá trị dẫn xuất nhạy cảm; quản lý quyền đọc bảng hash và bản sao lưu.
- Giới hạn đồng thời có thể dùng chung hoặc có lớp ưu tiên theo nghiệp vụ, để đăng ký chưa xác thực không làm nghẽn đăng nhập và khôi phục tài khoản.

Mật khẩu sau khi hash **không thể giải mã** để lấy plaintext. Nếu muốn nâng cấp tham số cho tài khoản chưa đăng nhập, cần có quy trình tương thích tạm thời hoặc đặt lại mật khẩu an toàn; không thể chuyển mọi hash cũ sang cấu hình mới chỉ từ dữ liệu đã lưu.

## 11. Các tình huống phân tích đánh đổi

### Tình huống A — Có thể thay 128 MiB bằng nhiều lượt tính hơn không?

Nhóm A đề xuất cấu hình Argon2id m = 128 MiB, t = 2. Nhóm B đề xuất m = 32 MiB, t = 8 vì “tổng m × t như nhau”.

**Phân tích:** Phép nhân m × t **không phải một đơn vị bảo mật có thể so ngang**. Giảm m có thể cho phép nhiều tác vụ chạy song song hơn trên phần cứng đối thủ; tăng t tạo thêm công việc tính nhưng không bắt buộc đối thủ giữ 128 MiB cho mỗi tác vụ. Hai cấu hình có thể khác rõ về thông lượng và TMTO. Cần dựa vào phân tích thuật toán và benchmark, không so sánh bằng tích đơn giản.

### Tình huống B — Tăng p từ 1 lên 4 để “tốn RAM gấp bốn”

Ứng dụng dùng Argon2id m = 64 MiB, p = 1, sau đó đổi p = 4 vì nghĩ mỗi lane dùng thêm 64 MiB.

**Phân tích:** m là tổng memory cost đã cấu hình theo đặc tả Argon2. p không tự làm 64 MiB thành 256 MiB. Nó ảnh hưởng cách chia công việc và thực thi song song; trong container ít CPU, tăng p thậm chí có thể làm tài nguyên tranh chấp nặng hơn. Cần đo và tuân theo giới hạn thư viện.

### Tình huống C — Server có 2 GiB RAM, chọn m = 256 MiB cho mọi request

Ứng dụng chia 2 GiB cho 256 MiB rồi quyết định chạy 8 phép hash đồng thời.

**Phân tích:** 8 × 256 MiB = 2 GiB là **toàn bộ RAM vật lý**, chưa có bộ nhớ cho runtime, hệ điều hành, request, database client và overhead KDF. Cấu hình có nguy cơ OOM. Phải xác định **RAM dành riêng cho KDF**, chừa biên an toàn, đo RSS, đồng thời tính CPU và số request đỉnh. Có thể chọn số suất nhỏ hơn, tăng instance hoặc hiệu chỉnh tham số theo policy đã phê duyệt.

### Tình huống D — Một phép hash mất 200 ms, suy ra 5 phép/giây

Nhóm đo một Argon2id mất trung bình 200 ms trên một luồng rồi khẳng định toàn bộ cụm xử lý chính xác 5 phép/giây.

**Phân tích:** 5 phép/giây chỉ là nghịch đảo thời gian một phép **nếu thực thi tuần tự**. Cụm nhiều instance có thể chạy song song, nhưng thông lượng thực bị giới hạn bởi CPU, RAM, băng thông, queue và tải khác. Phải benchmark thông lượng theo mức đồng thời thay vì suy ra máy chủ chỉ từ một phép chia.

### Tình huống E — “Đã có memory hardness, không cần rate limit”

API đăng nhập cho phép vô số yêu cầu với mật khẩu sai, mỗi yêu cầu chạy Argon2id m = 128 MiB.

**Phân tích:** Chính việc KDF tiêu tốn nhiều RAM khiến endpoint dễ bị gây quá tải nếu không có bảo vệ trực tuyến. Cần rate limit, hàng đợi hữu hạn, ngân sách KDF và quan sát vận hành. Memory hardness chủ yếu tăng chi phí dò **ngoại tuyến**, còn giới hạn truy cập bảo vệ **online**.

### Tình huống F — “Hash dài 32 byte nên mật khẩu an toàn 256 bit”

Người dùng đặt mật khẩu dễ đoán nhưng Argon2id tạo hash 32 byte, dùng 64 MiB RAM.

**Phân tích:** Độ dài digest không phản ánh entropy của mật khẩu. Salt và bộ nhớ khiến mỗi phép đoán đắt hơn, nhưng đối thủ có thể thử ứng viên phổ biến rất sớm. Chính sách cần kiểm tra mật khẩu đã lộ, khuyến khích chuỗi ngẫu nhiên/duy nhất và áp dụng MFA cho rủi ro trực tuyến.

## 12. Kiểm thử nghiệm thu

| Phép thử | Kết quả mong đợi |
|---|---|
| Hash hai lần cùng mật khẩu | Salt mới, chuỗi hash thường khác nhau; cả hai đều verify đúng |
| Đổi m, giữ t và p | Đo sự thay đổi RSS, p50/p95, thông lượng và tài nguyên; không kết luận chỉ từ lý thuyết |
| Đổi t, giữ m và p | Đo chi phí bổ sung và ảnh hưởng latency; kết quả báo rõ điều kiện đo |
| Đổi p, giữ m và t | Không tự nhân tổng m lên p; ghi số luồng/CPU và tác động thực tế |
| Đăng nhập sai, tài khoản không tồn tại, bản ghi hash hỏng | Không cấp phiên; lỗi an toàn và không gây cấp phát vượt giới hạn |
| Tham số m/t/p bị sửa thành giá trị bất thường | Bị từ chối hoặc xử lý theo chính sách trước khi cấp phát tài nguyên quá mức |
| 4, 8, 16... request KDF đồng thời | RAM đỉnh, CPU, p95/p99 và queue được kiểm soát; không OOM hoặc swap ngoài dự kiến |
| Burst đăng ký không xác thực | Rate limit/admission control hoạt động; không hạ work factor khi quá tải |
| Đăng ký, đăng nhập và reset chạy đồng thời | Tài nguyên được chia theo chính sách; đăng nhập hợp lệ vẫn có khả năng phục vụ |
| Đăng nhập thành công bằng hash cũ | Verify bằng tham số đã lưu; tạo hash mới nếu cần, cập nhật có điều kiện |
| Mật khẩu Unicode và rất dài | Mã hóa nhất quán, giới hạn byte rõ ràng; không cắt ngầm và không log plaintext |
| Đổi phần cứng, phiên bản thư viện hoặc số instance | Benchmark được chạy lại; tham số và giới hạn KDF được rà soát |

Trong quá trình kiểm thử, các tham số và số liệu nên được ghi với **đơn vị rõ ràng**: KiB khác KB, MiB khác MB; milliseconds khác seconds; memory cost cấu hình khác RSS đỉnh. Thiếu đơn vị là nguồn gây lỗi cấu hình và sai kết luận công suất.

## 13. Checklist review thiết kế CPU–memory

- [ ] Hiểu memory hardness như cấu trúc buộc duy trì trạng thái hoặc chấp nhận chi phí tái tính, không phải chỉ cấp phát mảng lớn.
- [ ] Phân biệt đánh đổi của đối thủ **offline** với tài nguyên của máy chủ xử lý yêu cầu **online**.
- [ ] Đã xem xét dung lượng, băng thông/độ trễ bộ nhớ và CPU thay vì chỉ một số milliseconds cho một hash.
- [ ] Thuật toán được lựa chọn có lý do; nêu rõ sự khác nhau giữa Argon2id/scrypt và bcrypt/PBKDF2 về chi phí bộ nhớ.
- [ ] Với Argon2id, m/t/p được hiểu đúng; không nhân m theo p hoặc coi m × t là thước đo bảo mật phổ quát.
- [ ] Tham số được benchmark dưới tải có giới hạn CPU/RAM tương đương production, có p50/p95/p99 và RSS đỉnh.
- [ ] Có giới hạn số phép KDF đồng thời, queue hữu hạn, xử lý quá tải và bảo vệ luồng đăng ký/đăng nhập.
- [ ] Không hạ work factor âm thầm khi cao điểm; hash mới luôn theo policy được phê duyệt.
- [ ] Salt riêng được tạo bởi thư viện an toàn; không suy entropy mật khẩu từ dung lượng RAM hay độ dài digest.
- [ ] Có thể xác minh hash cũ theo tham số lưu, kiểm tra giới hạn trước verify, rehash an toàn và xử lý hash không hoạt động.
- [ ] Có kiểm thử dưới tải hỗn hợp, khối lượng tăng, dữ liệu hỏng, Unicode, MFA và rò rỉ thông tin nhạy cảm.

**Kết luận:** Đánh đổi CPU với memory là lý do quan trọng khiến Argon2id và scrypt hữu ích trong bảo vệ password hash trước dò đoán ngoại tuyến. Buộc mỗi phép thử giữ và truy cập nhiều dữ liệu có thể giảm lợi thế song song trên phần cứng có bộ nhớ hữu hạn; giảm bộ nhớ thường phải trả bằng công việc tái tính, nhưng mức đánh đổi cụ thể phụ thuộc thuật toán và đối thủ. Một cấu hình đúng phải đồng thời **tăng chi phí tấn công** và **giữ hệ thống đăng ký/đăng nhập trong ngân sách CPU, RAM và độ trễ được đo**, với salt riêng, giới hạn tải và kế hoạch nâng cấp hash rõ ràng.
