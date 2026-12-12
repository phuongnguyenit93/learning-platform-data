# Nguồn ngẫu nhiên và yêu cầu sinh khóa an toàn

Mật mã dựa trên những giá trị mà kẻ tấn công không thể đoán trước. Một khóa bí mật có thể dùng thuật toán mạnh, độ dài phù hợp và được lưu trong kho bảo vệ tốt, nhưng vẫn mất an toàn nếu được tạo từ dữ liệu dễ dự đoán. Vì vậy, nguồn ngẫu nhiên và quy trình sinh khóa là nền tảng của xác thực bằng chứng chỉ số cũng như nhiều cơ chế bảo mật khác.

Bài học này giải thích vai trò của entropy, phân biệt nguồn entropy với bộ sinh số giả ngẫu nhiên mật mã, trình bày các yêu cầu đối với khóa đối xứng và cặp khóa bất đối xứng, đồng thời nêu cách đánh giá, vận hành và kiểm thử quy trình sinh khóa. Các nguyên tắc được trình bày ở mức khái niệm, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao khóa cần được sinh từ nguồn ngẫu nhiên an toàn?

Khóa mật mã phải khó đoán đối với người không được phép. Nếu khóa được tạo từ thời điểm hiện tại, mã thiết bị, tên người dùng, bộ đếm hoặc một chuỗi có quy luật, kẻ tấn công có thể thu hẹp không gian tìm kiếm bằng cách đoán đầu vào.

Ví dụ, một hệ thống tạo khóa bằng cách băm thời gian khởi động và mã máy. Kết quả có thể trông như một chuỗi dài, nhưng nếu hai đầu vào ban đầu dễ đoán thì không gian các khóa có thể có vẫn nhỏ. Hàm băm không biến dữ liệu ít bất định thành entropy mật mã mới.

Một khóa an toàn cần đáp ứng đồng thời các điều kiện:

- Được tạo bằng quy trình phù hợp với thuật toán và mức an toàn dự kiến.
- Có đủ entropy và không thể dự đoán thực tế trước khi được sử dụng.
- Không có sai lệch phân phối làm giảm không gian khóa hiệu dụng.
- Được tạo độc lập khi cần các khóa riêng biệt.
- Được bảo vệ trong suốt vòng đời, từ khởi tạo đến thu hồi hoặc hủy bỏ.

Độ dài biểu diễn của khóa không tự chứng minh độ an toàn. Một chuỗi 256 bit được tạo từ một giá trị có thể đoán được vẫn có thể chỉ chứa rất ít bất định. Ngược lại, một quy trình sinh khóa đúng phải cung cấp đủ entropy cho mức an toàn mà thuật toán và chính sách yêu cầu.

## 2. Entropy là gì?

Entropy mô tả mức độ bất định của một nguồn dữ liệu. Trong mật mã, điều quan trọng là mức bất định mà kẻ tấn công không thể biết hoặc dự đoán, dựa trên mô hình đe dọa và thông tin có thể quan sát.

Một khái niệm thường dùng khi đánh giá nguồn entropy là **min-entropy**. Với một biến ngẫu nhiên rời rạc (X), min-entropy được định nghĩa:

\[
H_{\infty}(X) = -\log_2 \left(\max_x P(X=x)\right)
\]

Công thức này tập trung vào kết quả có xác suất lớn nhất. Nếu một kết quả có khả năng xuất hiện rất cao, min-entropy thấp ngay cả khi dữ liệu nhìn bề ngoài có vẻ đa dạng.

Ví dụ đơn giản:

- Một bit luôn bằng 0 có min-entropy bằng 0.
- Một bit cân bằng, có xác suất 0 và 1 bằng nhau, có min-entropy bằng 1 bit.
- Một chuỗi gồm nhiều bit có thể có độ dài lớn nhưng min-entropy thấp nếu các bit tương quan hoặc được tạo từ một trạng thái dễ đoán.

Không nên đồng nhất entropy với:

- **Độ dài dữ liệu:** số byte được thu thập không phải số bit entropy.
- **Sự đa dạng bề ngoài:** chuỗi có nhiều ký tự hoặc thay đổi liên tục chưa chắc khó đoán.
- **Tốc độ thay đổi:** một bộ đếm tăng nhanh vẫn hoàn toàn có thể dự đoán.
- **Kết quả kiểm thử thống kê:** dữ liệu vượt qua một bộ kiểm thử thống kê không tự chứng minh có entropy mật mã.

Entropy cần được đánh giá theo nguồn, cách thu thập, mô hình đe dọa, tương quan giữa các mẫu và giới hạn mà kẻ tấn công có thể kiểm soát.

## 3. Nguồn entropy và bộ sinh số giả ngẫu nhiên mật mã

Một hệ thống mật mã thường kết hợp hai thành phần: nguồn entropy và bộ sinh số giả ngẫu nhiên mật mã (Cryptographically Secure Pseudorandom Number Generator, CSPRNG; trong nhiều chuẩn còn được mô tả là DRBG).

### Nguồn entropy

Nguồn entropy thu thập các biến động vật lý hoặc sự kiện có tính bất định. Tùy kiến trúc, nguồn có thể dựa trên nhiễu điện tử, dao động vật lý, cảm biến chuyên dụng hoặc các nguồn phần cứng được đánh giá.

Nguồn có chất lượng phải có mô hình giải thích được vì sao đầu ra chứa bất định, cách ước lượng min-entropy và cách phát hiện lỗi. Các sự kiện như thời điểm thao tác, bộ đếm hoặc trạng thái hệ thống có thể đóng góp vào quá trình khởi tạo trong một số thiết kế, nhưng không được mặc nhiên xem là nguồn entropy đủ mạnh.

### CSPRNG hoặc DRBG

CSPRNG tạo ra chuỗi bit có vẻ ngẫu nhiên bằng thuật toán xác định, dựa trên trạng thái bí mật được khởi tạo từ đủ entropy. Khi được thiết kế và sử dụng đúng, người quan sát đầu ra không thể dự đoán các đầu ra tiếp theo một cách khả thi nếu không biết trạng thái bí mật.

DRBG không tự tạo ra entropy mới. Nó mở rộng một lượng entropy ban đầu thành lượng dữ liệu lớn hơn, đồng thời áp dụng quy tắc cập nhật trạng thái và tái gieo hạt (reseed) theo thiết kế.

| Thành phần | Vai trò | Điều cần đánh giá |
|---|---|---|
| Nguồn entropy | Cung cấp bất định ban đầu | Chất lượng vật lý, min-entropy, tương quan, lỗi nguồn |
| Quá trình thu thập và điều hòa | Kết hợp, xử lý và đưa entropy vào trạng thái khởi tạo | Không đếm trùng entropy; bảo toàn các giả định của thiết kế |
| CSPRNG / DRBG | Sinh chuỗi bit khó dự đoán từ trạng thái bí mật | Thuật toán, trạng thái, khởi tạo, reseed và bảo vệ trạng thái |
| Quy trình sinh khóa | Lấy bit ngẫu nhiên và tạo khóa đúng định dạng | Tham số, phân phối, độ dài, kiểm tra hợp lệ và xử lý lỗi |

Một bộ sinh giả ngẫu nhiên thông thường phục vụ mô phỏng hoặc thống kê không nhất thiết an toàn cho mật mã. Chỉ sử dụng bộ sinh được thiết kế và đánh giá cho mục đích mật mã.

## 4. Những thuộc tính cần có của nguồn ngẫu nhiên an toàn

Nguồn ngẫu nhiên không chỉ cần tạo ra dữ liệu thay đổi. Một hệ thống cần có cơ sở kỹ thuật để tin rằng dữ liệu đủ bất định và nguồn đang hoạt động trong điều kiện đã đánh giá.

### 4.1. Khó dự đoán

Kẻ tấn công không thể dự đoán đầu ra dựa trên dữ liệu công khai hoặc trạng thái mà họ có thể kiểm soát. Nguồn không được phụ thuộc vào một giá trị duy nhất như đồng hồ, địa chỉ mạng, số thứ tự hoặc mã nhận diện thiết bị.

### 4.2. Đủ entropy theo yêu cầu

Quy trình khởi tạo phải thu thập đủ entropy cho mức an toàn mong muốn. Nếu nguồn chưa sẵn sàng hoặc chưa có đủ entropy, hệ thống cần chờ hoặc báo lỗi theo chính sách. Không được tự động thay thế bằng dữ liệu dễ đoán để tiếp tục tạo khóa.

### 4.3. Phân phối và tương quan được kiểm soát

Đầu ra dùng làm khóa phải có phân phối phù hợp với thuật toán. Tương quan giữa các mẫu, sai lệch, chu kỳ hoặc mẫu lặp có thể làm giảm số khóa hiệu dụng.

Khi cần lấy số ngẫu nhiên trong một miền giới hạn, không nên mặc nhiên lấy số ngẫu nhiên rồi chia dư cho kích thước miền. Nếu kích thước miền không chia hết cho số giá trị có thể của đầu vào, một số kết quả sẽ xuất hiện thường xuyên hơn. Các phương pháp lấy mẫu không thiên lệch, chẳng hạn rejection sampling, giúp tránh sai lệch này.

### 4.4. Phát hiện lỗi và trạng thái suy giảm

Nguồn entropy có thể bị lỗi phần cứng, thay đổi môi trường hoặc bị can thiệp. Hệ thống cần cơ chế kiểm tra sức khỏe nguồn, phát hiện mẫu bất thường hoặc trạng thái không còn đáp ứng giả định thiết kế.

Khi kiểm tra báo lỗi, quy trình sinh khóa phải dừng hoặc chuyển sang trạng thái an toàn được thiết kế trước. Không được âm thầm dùng nguồn thay thế chưa được đánh giá.

### 4.5. Khả năng khởi tạo và tái gieo hạt

CSPRNG cần được khởi tạo từ đủ entropy. Trong suốt vòng đời, nó có thể cần reseed theo giới hạn của thiết kế, sau thời gian nhất định, sau lượng dữ liệu sinh ra hoặc khi có sự kiện làm thay đổi môi trường tin cậy.

Reseed không phải thao tác trang trí. Nó đưa entropy mới vào trạng thái sinh, nhưng không thể bù cho một thiết kế nguồn yếu hoặc cách quản lý trạng thái sai.

## 5. Khởi tạo và vận hành CSPRNG

Quy trình khởi tạo có thể được mô tả ở mức khái niệm:

1. Thu thập mẫu từ một hoặc nhiều nguồn entropy đã đánh giá.
2. Ước lượng lượng entropy có thể ghi nhận theo mô hình nguồn, không dựa trên số byte thô.
3. Điều hòa hoặc kết hợp dữ liệu theo thiết kế đã được đánh giá.
4. Khởi tạo trạng thái bí mật của DRBG bằng lượng entropy và dữ liệu bổ sung phù hợp.
5. Chỉ cho phép sinh dữ liệu mật mã sau khi trạng thái đã sẵn sàng.
6. Cập nhật trạng thái và reseed theo yêu cầu của thiết kế.
7. Bảo vệ trạng thái nội bộ, hạt giống và dữ liệu trung gian khỏi việc đọc trái phép.

Luồng khái quát:

```mermaid
flowchart TD
    A[Nguồn entropy đã đánh giá] --> B[Thu thập và kiểm tra sức khỏe]
    B --> C{Đủ entropy và nguồn khỏe?}
    C -- Không --> D[Chờ hoặc báo lỗi an toàn]
    C -- Có --> E[Điều hòa và khởi tạo DRBG]
    E --> F[Trạng thái sinh bí mật]
    F --> G[Sinh bit ngẫu nhiên mật mã]
    G --> H[Quy trình tạo khóa]
    G --> I[Theo dõi giới hạn và reseed]
    I --> F
```

Không nên tự xây dựng CSPRNG từ các phép toán tùy ý hoặc ghép nhiều nguồn bằng cách nối chuỗi rồi cho rằng kết quả an toàn. Quá trình thu thập, điều hòa và sinh đầu ra phải tuân theo thiết kế mật mã đã được đánh giá.

### Trạng thái khởi động và môi trường sao chép

Một hệ thống mới khởi động có thể chưa thu thập đủ entropy. Nếu tạo khóa quá sớm, khóa có thể yếu hoặc trùng với khóa được tạo trong môi trường có trạng thái giống nhau.

Các tình huống như khôi phục ảnh chụp máy ảo, sao chép trạng thái thiết bị, nhân bản môi trường hoặc khởi động đồng thời nhiều bản sao có thể làm trùng trạng thái sinh nếu quy trình không xử lý đúng. Thiết kế phải đảm bảo mỗi bản thể có trạng thái CSPRNG độc lập và được khởi tạo lại theo cách an toàn sau khi khôi phục hoặc nhân bản.

Không được tự tạo seed từ thời gian hoặc mã định danh để xử lý nhanh vấn đề khởi động. Cần sử dụng cơ chế entropy và CSPRNG đáng tin cậy của môi trường vận hành hoặc thành phần mật mã đã được đánh giá.

## 6. Yêu cầu khi sinh khóa đối xứng

Khóa đối xứng là cùng một bí mật được dùng cho thao tác mã hóa và giải mã, hoặc cho các chức năng mật mã liên quan theo thiết kế. Vì mọi bên được phép sử dụng khóa đều phải bảo vệ cùng một bí mật, việc sinh và phân phối khóa có ảnh hưởng trực tiếp đến toàn bộ nhóm sử dụng.

Một khóa đối xứng an toàn cần:

- Có độ dài phù hợp với thuật toán và mức an toàn mục tiêu.
- Được lấy từ CSPRNG đã khởi tạo đúng.
- Có phân phối phù hợp, không thiên lệch.
- Được tạo riêng cho từng mục đích hoặc miền sử dụng theo chính sách.
- Không được suy ra từ tên, ngày tháng, mã tài sản hoặc dữ liệu có thể đoán.
- Được lưu và phân phối bằng cơ chế bảo vệ khóa thích hợp.

Ví dụ, nếu một thuật toán yêu cầu khóa 256 bit, quy trình phải tạo đủ 256 bit khóa từ nguồn mật mã phù hợp. Việc lấy 256 ký tự từ một bộ sinh thông thường hoặc băm một chuỗi dễ đoán không đáp ứng yêu cầu này.

### Không tái sử dụng khóa tùy tiện

Dùng cùng một khóa cho nhiều mục đích có thể tạo ra tương tác ngoài dự kiến giữa các giao thức. Một khóa dùng để mã hóa dữ liệu không nên tự động được dùng làm khóa xác thực thông điệp hoặc khóa bảo vệ kênh khác.

Khi một thiết kế cần nhiều khóa từ một bí mật gốc, hãy sử dụng cơ chế dẫn xuất khóa (KDF) phù hợp, có phân tách miền rõ ràng. KDF không thay thế yêu cầu phải có bí mật gốc đủ entropy. Các nhãn mục đích, định danh giao thức và ngữ cảnh dẫn xuất cần được xác định để tránh tạo cùng khóa cho hai mục đích khác nhau.

## 7. Yêu cầu khi sinh cặp khóa bất đối xứng

Mật mã bất đối xứng sử dụng một cặp khóa có quan hệ toán học: khóa riêng cần được giữ bí mật, còn khóa công khai có thể phân phối. Sinh cặp khóa phải tuân theo quy trình riêng của thuật toán, vì không phải mọi chuỗi bit ngẫu nhiên đều là một khóa hợp lệ.

Tùy thuật toán, quy trình có thể cần:

- Chọn tham số hoặc bộ tham số đã được phê duyệt.
- Sinh giá trị bí mật từ miền hợp lệ bằng lấy mẫu phù hợp.
- Tạo các thành phần toán học liên quan theo thuật toán.
- Kiểm tra điều kiện hợp lệ và các ràng buộc an toàn.
- Tính khóa công khai tương ứng.
- Bảo vệ khóa riêng và chỉ xuất khóa công khai theo định dạng được phép.

Ví dụ ở mức khái niệm:

- Một cặp khóa dựa trên đường cong elliptic cần một giá trị riêng nằm trong miền vô hướng hợp lệ; chọn giá trị phải tránh sai lệch và giá trị ngoài miền.
- Một cặp khóa RSA cần các số nguyên tố phù hợp được sinh bằng quy trình ngẫu nhiên và kiểm tra chuyên biệt; không thể chọn hai số bất kỳ rồi coi đó là khóa hợp lệ.

Không nên tự viết thuật toán sinh khóa từ các phép toán số học cơ bản nếu không có chuyên môn và quy trình đánh giá mật mã tương ứng. Hãy sử dụng thư viện hoặc mô-đun mật mã đáng tin cậy, được duy trì và cấu hình theo tiêu chuẩn của tổ chức.

## 8. Chọn tham số và mức an toàn

Nguồn ngẫu nhiên tốt không thể sửa một lựa chọn thuật toán yếu hoặc tham số sai. Trước khi sinh khóa, cần xác định:

- Mục đích: mã hóa, ký số, trao đổi khóa hay xác thực.
- Thuật toán và bộ tham số được chấp nhận.
- Mức an toàn cần đạt trong vòng đời dự kiến của dữ liệu.
- Khả năng tương tác với hệ thống và đối tác.
- Chính sách quản lý, lưu trữ, xoay vòng và thu hồi khóa.

Độ dài khóa không thể so sánh trực tiếp giữa mọi thuật toán. Ví dụ, số bit của khóa đối xứng và số bit của khóa công khai không biểu thị cùng một mức an toàn. Với khóa bất đối xứng, mức an toàn phụ thuộc cấu trúc toán học và tham số; với khóa đối xứng, nó phụ thuộc không gian khóa và thuật toán.

Tổ chức nên dùng bộ tham số và mức an toàn theo chuẩn hiện hành, yêu cầu pháp lý hoặc chính sách ngành áp dụng. Không tự giảm độ dài khóa để tiết kiệm tài nguyên nếu chưa có đánh giá rủi ro và phê duyệt phù hợp.

## 9. Mật khẩu, salt và KDF không giống sinh khóa ngẫu nhiên

Mật khẩu do con người chọn thường có entropy thấp và chịu ảnh hưởng của thói quen, từ phổ biến hoặc quy tắc đặt mật khẩu. Không nên dùng trực tiếp mật khẩu làm khóa mật mã.

Khi cần tạo khóa từ mật khẩu, dùng password-based key derivation function (PBKDF) hoặc KDF phù hợp với mục tiêu. Cơ chế này thường kết hợp:

- **Salt:** giá trị riêng cho từng lần dẫn xuất, thường được tạo ngẫu nhiên và lưu cùng dữ liệu cần thiết. Salt không cần bí mật; nó ngăn việc dùng lại bảng tra cứu và giúp cùng mật khẩu tạo ra kết quả khác nhau.
- **Tham số chi phí:** điều chỉnh thời gian, bộ nhớ hoặc số vòng tính toán để tăng chi phí đoán mật khẩu.
- **Mật khẩu đầu vào:** vẫn là bí mật có entropy giới hạn, nên KDF chỉ làm tăng chi phí thử đoán chứ không biến mật khẩu yếu thành bí mật có entropy cao.

KDF dành cho dẫn xuất từ mật khẩu không nên bị nhầm với quy trình sinh khóa ngẫu nhiên. Nếu có thể tạo khóa trực tiếp bằng CSPRNG, đó thường là lựa chọn phù hợp hơn cho khóa máy-máy. KDF từ mật khẩu chỉ dùng khi bài toán thực sự cần người dùng ghi nhớ hoặc cung cấp bí mật đầu vào.

## 10. Phân biệt khóa, nonce, IV và salt

Các giá trị này đều có thể cần tính ngẫu nhiên hoặc duy nhất, nhưng yêu cầu không giống nhau:

| Giá trị | Vai trò | Yêu cầu chính |
|---|---|---|
| Khóa bí mật | Kiểm soát thao tác mật mã | Bí mật, đủ entropy, phân phối đúng |
| Nonce | Giá trị dùng một lần trong một giao thức hoặc phép toán | Thường cần duy nhất trong phạm vi khóa; một số giao thức còn yêu cầu khó đoán |
| IV | Tham số khởi tạo của chế độ mã hóa | Yêu cầu phụ thuộc chế độ: có thể cần ngẫu nhiên, duy nhất hoặc không lặp |
| Salt | Tham số làm đa dạng quá trình dẫn xuất | Thường cần ngẫu nhiên và duy nhất; không cần bí mật |

Không được mặc định rằng nonce, IV, salt và khóa có thể dùng thay thế nhau. Một giá trị có thể công khai nhưng vẫn cần duy nhất; một khóa cần bí mật và khó đoán. Việc lặp nonce hoặc IV trong một số chế độ mã hóa có thể gây hậu quả nghiêm trọng dù khóa vẫn được sinh đúng.

Yêu cầu cụ thể phải được lấy từ tiêu chuẩn và đặc tả của thuật toán hoặc giao thức đang sử dụng.

## 11. Những lỗi sinh khóa thường gặp

| Lỗi | Vì sao nguy hiểm | Cách phòng tránh |
|---|---|---|
| Dùng bộ sinh phục vụ mô phỏng | Đầu ra có thể dự đoán từ seed hoặc trạng thái | Chỉ dùng CSPRNG được thiết kế cho mật mã |
| Seed từ đồng hồ hoặc mã thiết bị | Không đủ entropy và dễ đoán | Khởi tạo từ nguồn entropy đã đánh giá |
| Tự nối nhiều giá trị tưởng như ngẫu nhiên | Không đảm bảo entropy cộng được hoặc độc lập | Dùng cơ chế thu thập và điều hòa đã được thiết kế |
| Sinh khóa trước khi nguồn sẵn sàng | Khóa có thể yếu hoặc lặp | Chờ trạng thái sẵn sàng; thất bại an toàn khi thiếu entropy |
| Lấy modulo trực tiếp cho miền không chia hết | Tạo phân phối thiên lệch | Dùng lấy mẫu không thiên lệch theo thư viện mật mã |
| Dùng một khóa cho nhiều mục đích | Tạo tương tác giữa các giao thức và làm khó quản lý | Phân tách khóa theo mục đích hoặc dùng KDF có domain separation |
| Dùng mật khẩu làm khóa | Không gian đoán thường nhỏ | Dùng KDF chuyên dụng hoặc khóa ngẫu nhiên |
| Ghi khóa hoặc seed vào log | Làm lộ bí mật cho người đọc log | Che giấu dữ liệu nhạy cảm, phân quyền và kiểm soát log |
| Sao chép trạng thái sinh giữa các bản thể | Có thể tạo đầu ra trùng hoặc dự đoán được | Khởi tạo độc lập, reseed sau khôi phục/nhân bản |
| Tự cài đặt thuật toán sinh khóa | Dễ sai phân phối, tham số và kiểm tra hợp lệ | Dùng thư viện hoặc mô-đun mật mã đã được đánh giá |

Một lỗi khó phát hiện là tạo khóa từ đầu ra có vẻ ngẫu nhiên nhưng trạng thái bên trong của bộ sinh bị lặp. Khi hai bản thể khởi tạo với cùng trạng thái, chúng có thể sinh cùng chuỗi đầu ra. Vì vậy, cần đánh giá cả vòng đời trạng thái của CSPRNG, không chỉ nhìn vào một mẫu đầu ra.

## 12. Bảo vệ khóa sau khi sinh

Sinh khóa an toàn chỉ là bước đầu. Sau khi tạo, khóa cần được quản lý theo vòng đời:

1. **Đăng ký:** ghi nhận định danh khóa, mục đích, thuật toán, tham số, chủ sở hữu và thời điểm tạo; không ghi giá trị bí mật vào hệ thống kiểm kê.
2. **Lưu trữ:** ưu tiên kho khóa chuyên dụng hoặc phần cứng bảo mật khi mức rủi ro yêu cầu; giới hạn ai và thành phần nào có thể sử dụng khóa.
3. **Sử dụng:** áp dụng quyền tối thiểu, phân tách vai trò và kiểm soát thao tác ký/giải mã.
4. **Xoay vòng:** thay khóa theo chính sách, sự kiện rủi ro hoặc thời hạn sử dụng; đảm bảo dữ liệu cũ có kế hoạch giải mã hoặc xác minh phù hợp.
5. **Thu hồi:** vô hiệu hóa khóa khi nghi bị lộ, thiết bị mất hoặc danh tính không còn hợp lệ; cập nhật chứng chỉ và hệ thống phụ thuộc.
6. **Sao lưu và khôi phục:** chỉ sao lưu khóa khi có yêu cầu nghiệp vụ và cơ chế bảo vệ được phê duyệt; kiểm thử khả năng khôi phục và kiểm soát quyền.
7. **Hủy bỏ:** xóa hoặc làm mất khả năng sử dụng khóa theo quy trình phù hợp, bao gồm bản sao và bản lưu dự phòng theo chính sách.

Khóa riêng dùng trong chứng chỉ số cần được bảo vệ đặc biệt vì nó có thể cho phép ký, xác thực client hoặc thiết lập tin cậy. Chứng chỉ công khai có thể được phân phối, nhưng khóa riêng tương ứng không được gửi cùng chứng chỉ hoặc ghi vào log.

## 13. Kiểm thử và đánh giá quy trình sinh khóa

Không có một phép thử đơn lẻ nào chứng minh nguồn ngẫu nhiên an toàn. Cần kết hợp kiểm tra thiết kế, đánh giá nguồn entropy, kiểm thử trạng thái vận hành và xác minh đầu ra.

### Kiểm thử chức năng

- Khóa được tạo đúng thuật toán, độ dài và bộ tham số được yêu cầu.
- Cặp khóa công khai/riêng có quan hệ hợp lệ; phép kiểm tra hoặc thao tác mật mã tương ứng thành công.
- Khóa không được trả về khi nguồn entropy chưa sẵn sàng.
- Khi nguồn báo lỗi, hệ thống không âm thầm chuyển sang bộ sinh yếu.
- Quyền truy cập và lưu trữ khóa được áp dụng đúng.

### Kiểm thử vận hành và lỗi

- Khởi động lạnh khi entropy chưa tích lũy đủ.
- Khởi động đồng thời nhiều bản thể.
- Khôi phục hoặc nhân bản môi trường.
- Nguồn entropy bị lỗi hoặc báo trạng thái bất thường.
- Reseed không thành công hoặc trạng thái CSPRNG bị mất.
- Thiết bị bị mất, khóa bị thu hồi hoặc nghi bị xâm phạm.
- Hệ thống log, giám sát và báo lỗi không để lộ seed hoặc khóa.

### Đánh giá chất lượng đầu ra

Kiểm tra thống kê có thể phát hiện một số sai lệch rõ ràng, mẫu lặp hoặc lỗi triển khai. Tuy nhiên, dữ liệu vượt qua các phép thử thống kê vẫn có thể được tạo từ nguồn dễ đoán. Đánh giá bảo mật cần xem xét thiết kế nguồn, min-entropy, cơ chế điều hòa, DRBG, trạng thái khởi tạo và cách sử dụng.

Các bộ kiểm thử và tiêu chuẩn như NIST SP 800-90A (DRBG), SP 800-90B (nguồn entropy) và SP 800-90C (xây dựng hệ thống sinh bit ngẫu nhiên) cung cấp khung tham chiếu hữu ích. Việc tuân thủ cần được đánh giá theo phiên bản, phạm vi và yêu cầu chứng nhận áp dụng; chỉ gọi tên một tiêu chuẩn không đồng nghĩa hệ thống đã được xác nhận phù hợp.

### Môi trường thử nghiệm và môi trường thật

Trong kiểm thử, có thể dùng seed cố định hoặc bộ sinh xác định để tái tạo lỗi và làm kết quả lặp lại. Seed cố định chỉ dành cho test vector hoặc môi trường thử nghiệm được cô lập. Không đưa cơ chế này vào đường sinh khóa thật.

## 14. Ví dụ đánh giá một quy trình sinh khóa

Một dịch vụ cần tạo khóa bí mật mới cho từng thiết bị được đăng ký. Có hai thiết kế:

**Thiết kế A:** tạo chuỗi từ mã thiết bị, thời gian đăng ký và số thứ tự, sau đó băm để có độ dài mong muốn.

**Thiết kế B:** sử dụng CSPRNG đã khởi tạo từ nguồn entropy được đánh giá; tạo khóa theo thuật toán và tham số đã phê duyệt; lưu khóa vào kho bảo vệ; ghi lại metadata không bí mật.

Thiết kế A không an toàn vì các đầu vào có thể dự đoán hoặc quan sát. Băm chỉ biến đổi dữ liệu đầu vào, không làm tăng entropy bí mật. Thiết kế B có cơ sở tốt hơn vì tách nguồn entropy, bộ sinh, quy trình tạo khóa và quản lý khóa theo trách nhiệm riêng.

Trước khi triển khai thiết kế B, nhóm vận hành vẫn phải xác minh:

- CSPRNG thực sự được khởi tạo và báo trạng thái sẵn sàng đúng.
- Mỗi thiết bị có khóa độc lập, không dùng lại khóa mặc định.
- Thuật toán và tham số phù hợp với mục đích.
- Khóa riêng không bị xuất hoặc ghi vào log ngoài chính sách.
- Có quy trình xoay vòng, thu hồi, sao lưu và hủy bỏ.
- Việc nhân bản hoặc khôi phục môi trường không làm lặp trạng thái sinh.

## 15. Checklist thiết kế

Trước khi phê duyệt một quy trình sinh khóa, hãy trả lời các câu hỏi sau:

1. Nguồn entropy là gì và mô hình đe dọa của nguồn đã được đánh giá chưa?
2. Lượng entropy được ước lượng như thế nào? Có tránh đếm trùng hoặc nhầm số byte với số bit entropy không?
3. CSPRNG/DRBG nào được sử dụng và trạng thái khởi tạo được bảo vệ ra sao?
4. Hệ thống xử lý thế nào khi nguồn chưa sẵn sàng, lỗi hoặc cần reseed?
5. Thuật toán, tham số và độ dài khóa có phù hợp mục đích và chính sách không?
6. Quy trình lấy mẫu có tránh sai lệch và kiểm tra miền giá trị hợp lệ không?
7. Khóa có được phân tách theo mục đích và chủ thể sử dụng không?
8. Khóa riêng, seed và trạng thái sinh có được bảo vệ khỏi log, bản sao và truy cập trái phép không?
9. Khởi động lại, nhân bản hoặc khôi phục môi trường có tạo trạng thái độc lập không?
10. Có quy trình xoay vòng, thu hồi, khôi phục và hủy bỏ khóa không?
11. Kiểm thử có bao gồm trạng thái nguồn lỗi và tình huống vận hành bất thường không?
12. Có tài liệu và bằng chứng đánh giá phù hợp với tiêu chuẩn, phiên bản và phạm vi áp dụng không?

## Kết luận

Nguồn ngẫu nhiên cung cấp entropy; CSPRNG/DRBG sử dụng trạng thái được khởi tạo đúng để sinh bit khó dự đoán; quy trình sinh khóa biến các bit đó thành khóa hợp lệ theo thuật toán và tham số đã chọn. Ba thành phần phải được thiết kế và vận hành nhất quán.

Khóa dài không tự động là khóa an toàn. Điều quyết định là entropy thực sự, chất lượng bộ sinh, cách lấy mẫu, tham số thuật toán và quản lý khóa trong suốt vòng đời. Khi hệ thống thiếu entropy hoặc nguồn sinh gặp lỗi, cần dừng theo chính sách an toàn thay vì tạo khóa từ dữ liệu dễ đoán. Những nguyên tắc này áp dụng cho mọi môi trường và ngôn ngữ triển khai.
