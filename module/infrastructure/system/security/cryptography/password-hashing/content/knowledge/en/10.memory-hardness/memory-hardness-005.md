# GPU và password cracking

Một hệ thống có thể giới hạn người dùng đăng nhập sai năm lần, nhưng điều gì xảy ra nếu kẻ tấn công lấy được bản sao cơ sở dữ liệu chứa các **password hash**? Họ không cần gửi từng mật khẩu dự đoán tới máy chủ nữa: mỗi lần thử có thể được tính trên phần cứng riêng. GPU (*graphics processing unit*) đặc biệt đáng quan tâm vì nó có khả năng thực hiện nhiều tác vụ tính toán tương tự nhau song song. Đó là lý do việc lưu mật khẩu bằng một lần SHA-256, dù là hàm băm mật mã đáng tin cậy trong các mục đích khác, lại không phù hợp để chống dò đoán ngoại tuyến.

Bài học **“GPU và password cracking”** thuộc chương **Memory hardness** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu module là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này giải thích **vì sao GPU có thể tăng tốc việc thử mật khẩu**, **memory-hard KDF thay đổi lợi thế đó thế nào**, và **cách chọn cấu hình phù hợp cho hệ thống phòng thủ**.

## 1. Dò đoán mật khẩu ngoại tuyến là gì?

**Password cracking** trong ngữ cảnh bài học là quá trình tìm ra mật khẩu ban đầu bằng cách đoán các ứng viên và kiểm tra chúng với dữ liệu xác minh đã có. Trong tấn công **offline**, đối tượng tấn công sở hữu một bản sao verifier, chẳng hạn:

```text
account_id: 42
password_verifier: "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>"
```

Chuỗi trên chỉ minh họa định dạng PHC: `<salt>` và `<hash>` là chỗ giữ chỗ, không phải verifier thực. Một verifier thường lưu **tên thuật toán, phiên bản, salt, tham số chi phí và giá trị hash**. Những dữ liệu này đủ để tính thử các mật khẩu dự đoán, nhưng không trực tiếp tiết lộ mật khẩu gốc.

Đối tượng tấn công có thể lặp một chu trình:

```mermaid
flowchart TD
    A[Đọc bản sao verifier] --> B[Chọn mật khẩu dự đoán]
    B --> C[Tính password hash với salt và cost đã lưu]
    C --> D{Kết quả khớp verifier?}
    D -->|Không| B
    D -->|Có| E[Ứng viên đã đoán đúng]
    E --> F[Nguy cơ lạm dụng mật khẩu nếu không có lớp bảo vệ khác]
```

Khi quá trình này diễn ra trên phần cứng của người giữ bản sao, **rate limiting, CAPTCHA hoặc khóa đăng nhập tạm thời ở API không trực tiếp giới hạn số phép tính**. MFA có thể giúp giảm nguy cơ chiếm tài khoản ngay cả khi mật khẩu đã bị đoán ra, nhưng nó không làm các phép thử hash ngoại tuyến chậm hơn.

Trường hợp cơ sở dữ liệu lưu **mật khẩu dạng rõ**, kẻ tấn công không cần đoán. Nếu cơ sở dữ liệu lưu mật khẩu bằng **mã hóa hai chiều** và khóa giải mã cũng bị lộ, mật khẩu có thể bị giải mã hàng loạt. Vì hệ thống xác thực chỉ cần kiểm tra mật khẩu nhập vào, phương án phù hợp là **password hashing chuyên dụng**, không phải cơ chế lưu mật khẩu có thể đọc lại.

## 2. Vì sao GPU có lợi thế khi thử nhiều mật khẩu?

CPU và GPU đều có thể thực hiện phép tính mật mã, nhưng được tối ưu cho những kiểu khối lượng công việc khác nhau.

| Đặc điểm | CPU thông dụng | GPU thông dụng |
| --- | --- | --- |
| Mô hình xử lý nổi bật | Ít lõi mạnh, linh hoạt với điều khiển và tác vụ đa dạng | Nhiều đơn vị xử lý song song với số lượng lớn tác vụ tương tự |
| Phép tính hash nhanh, lặp lại trên nhiều ứng viên | Thực thi được, nhưng số tác vụ song song bị giới hạn bởi kiến trúc | Có thể xử lý rất nhiều ứng viên độc lập cùng lúc |
| Khả năng chứa trạng thái tính toán lớn cho mỗi ứng viên | RAM hệ thống thường lớn, nhưng số luồng tính toán và băng thông có giới hạn | VRAM và băng thông cao, song dung lượng và tài nguyên trên từng tác vụ là hữu hạn |
| Hiệu năng thực tế | Phụ thuộc thuật toán, SIMD, bộ nhớ đệm, phần mềm | Phụ thuộc thuật toán, lượng VRAM, băng thông, khả năng song song, triển khai |

Giả sử phải thử rất nhiều ứng viên độc lập bằng một hàm băm nhanh. Mỗi ứng viên có thể xử lý theo cùng quy tắc mà không cần trao đổi nhiều dữ liệu với ứng viên khác. Đây là dạng công việc thích hợp để chia ra hàng nghìn tác vụ tương tự và chạy trên GPU. GPU cũng có thể tăng tốc một số cách triển khai PBKDF2 hoặc bcrypt, dù mức tăng tùy thuật toán và phần cứng.

GPU **không tự biết mật khẩu** và không thể đảo ngược bất kỳ hash nào bằng một thao tác đặc biệt. Nó giúp thử nhiều ứng viên hiệu quả hơn. Với mật khẩu ngẫu nhiên đủ mạnh và không gian tìm kiếm rất lớn, việc thử hàng loạt vẫn có thể không khả thi trong ngân sách của đối tượng tấn công.

### “Hash nhanh” là ưu điểm ở nơi khác, nhưng bất lợi khi lưu mật khẩu

SHA-256 rất hữu ích khi kiểm tra toàn vẹn hoặc làm thành phần của HMAC. Tuy nhiên, nếu chỉ lưu `SHA-256(password)` hoặc `SHA-256(salt || password)`, mỗi mật khẩu dự đoán có thể được kiểm tra với chi phí tương đối thấp. Salt giúp chống dùng chung bảng tính sẵn và tạo hash khác nhau cho hai mật khẩu giống nhau, nhưng **không làm SHA-256 thành thuật toán password hashing có work factor đáng kể**.

**Memory hardness** giải quyết một phần bài toán: thiết kế phép tính mà việc chạy nhiều ứng viên song song cần **nhiều bộ nhớ** và sử dụng bộ nhớ theo cách không dễ thay thế bằng một số ít phép tính bổ sung. Argon2id và scrypt là hai ví dụ quan trọng.

## 3. Memory-hard nghĩa là gì?

Một thuật toán **memory-hard** được thiết kế để yêu cầu lượng bộ nhớ đáng kể khi tính toán. Nếu đối tượng tấn công không cấp đủ bộ nhớ, họ có thể buộc phải tính lại các giá trị trung gian, truy cập bộ nhớ chậm hơn hoặc giảm số phép thử có thể chạy đồng thời. Những lựa chọn đó có thể làm tăng chi phí thời gian, phần cứng và năng lượng.

Cần phân biệt ba thuộc tính:

1. **Dung lượng bộ nhớ:** một phép hash cần vùng nhớ làm việc lớn đến đâu?
2. **Băng thông và mẫu truy cập bộ nhớ:** phép tính phải đọc/ghi những vùng nhớ như thế nào, có tranh chấp tài nguyên không?
3. **Chi phí tính toán và khả năng song song:** mỗi phép hash có bao nhiêu bước, và có thể chạy bao nhiêu phép hash cùng lúc?

Một password KDF memory-hard cố gắng khiến việc tiết kiệm bộ nhớ bằng cách tính lại nhiều lần (*time–memory tradeoff*) trở nên **tốn kém**, chứ không đảm bảo cách tiết kiệm bộ nhớ là bất khả thi. Nhiều GPU có VRAM và băng thông rất lớn; memory-hard hashing **làm tăng chi phí dò đoán**, không có nghĩa “GPU không chạy được Argon2id”.

### Minh họa: dung lượng VRAM và số phép thử song song

Giả sử một thiết bị có đúng **16 GiB VRAM khả dụng** cho công việc được xét và mỗi lần Argon2id dùng khoảng **64 MiB bộ nhớ làm việc**. Chỉ xét dung lượng, ta được:

```text
16 GiB = 16 × 1.024 MiB = 16.384 MiB

Số vùng nhớ 64 MiB có thể chứa đồng thời, theo lý thuyết:
floor(16.384 / 64) = 256
```

| Bộ nhớ làm việc giả định cho một lần hash | Số vùng nhớ tối đa theo phép chia 16 GiB |
| ---: | ---: |
| 16 MiB | 1.024 |
| 32 MiB | 512 |
| 64 MiB | 256 |
| 128 MiB | 128 |
| 256 MiB | 64 |

**Đây không phải số phép hash/giây và cũng không phải số tác vụ GPU thực sự có thể xử lý đồng thời.** Ví dụ cố ý chỉ dùng phép chia dung lượng: VRAM thực tế còn dành cho runtime, buffer và dữ liệu khác; số luồng thực thi, băng thông, độ trễ, phân mảnh bộ nhớ và cách lập lịch đều làm kết quả thực tế thay đổi. Đối tượng tấn công có thể chạy nhiều lượt nối tiếp hoặc dùng nhiều thiết bị. Khi tăng memory cost, điều ta có thể suy ra trực tiếp là **nhu cầu bộ nhớ mỗi phép thử tăng**, chứ không phải thời gian bẻ khóa tăng đúng cùng tỷ lệ.

```mermaid
flowchart LR
    A[Memory cost cho mỗi hash tăng] --> B[Cần nhiều RAM hoặc VRAM hơn mỗi phép thử]
    B --> C[Ít vùng làm việc cùng tồn tại hơn với cùng dung lượng]
    B --> D[Áp lực lên băng thông và chi phí phần cứng]
    C --> E[Giảm thông lượng có thể đạt trong nhiều điều kiện]
    D --> E
    E --> F[Tăng chi phí thử đoán ngoại tuyến]
```

Sơ đồ là mô hình định tính, không phải bảo đảm một tỷ lệ tăng chi phí cụ thể trên mọi GPU. Để đánh giá một cấu hình, cần cân nhắc bộ nhớ **và** các tham số tính toán, thời gian, độ song song.

## 4. So sánh thuật toán dưới góc nhìn GPU

| Thuật toán | Đặc điểm liên quan đến GPU và dò đoán offline | Cấu hình cần chú ý |
| --- | --- | --- |
| **SHA-256/MD5 dùng trực tiếp cho mật khẩu** | Hàm băm nhanh, ứng viên độc lập, rất thuận lợi cho thử hàng loạt; không phù hợp để lưu mật khẩu | Không có cost chống dò đoán thích hợp |
| **PBKDF2-HMAC** | Tăng lượng tính toán bằng nhiều vòng PRF; vẫn chủ yếu dựa vào CPU/GPU compute thay vì vùng nhớ lớn | PRF, số `iterations`, độ dài đầu ra |
| **bcrypt** | Cost điều chỉnh tăng theo lũy thừa hai; nhiều phép thử vẫn có thể được xử lý song song trên phần cứng phù hợp | `cost`, phiên bản, giới hạn đầu vào thường 72 byte |
| **scrypt** | Dùng lượng bộ nhớ đáng kể theo cấu hình, gây chi phí bộ nhớ cho nhiều ứng viên | `N`, `r`, `p` và giới hạn bộ nhớ triển khai |
| **Argon2id** | Điều chỉnh bộ nhớ, lượt xử lý và độ song song; thường được ưu tiên cho password hashing mới khi hỗ trợ tốt | `m` (KiB), `t`, `p`, phiên bản |

### 4.1. Argon2id: memory cost, time cost và parallelism

Một verifier Argon2id thường dùng chuỗi PHC:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
```

- **`m`:** vùng nhớ làm việc, thường được biểu diễn bằng KiB. Ví dụ `m=65536` là 64 MiB.
- **`t`:** số lượt xử lý, làm tăng lượng công việc; độ trễ thực tế cần đo.
- **`p`:** mức song song trong một lần thực thi. Không được tự suy ra tổng RAM là `m × p`; vùng nhớ tổng được cấu hình theo `m` cộng chi phí triển khai.

Tăng memory cost có thể khiến mỗi ứng viên đòi hỏi nhiều RAM/VRAM hơn; tăng time cost thêm các lượt xử lý. Hai chiều chi phí bổ trợ nhau, nhưng không có một công thức chung quy đổi từ `m,t,p` sang “số mật khẩu thử được trên GPU mỗi giây”. Cần đo trên hạ tầng phòng thủ và tham khảo nghiên cứu/khuyến nghị hiện hành về khả năng chống phần cứng song song.

**Argon2id** kết hợp tính chất của Argon2i và Argon2d nhằm cân bằng các yêu cầu bảo vệ, bao gồm mối lo về truy cập bộ nhớ phụ thuộc dữ liệu. Với hệ thống mới, nên dùng thư viện duy trì tốt thay vì tự triển khai biến thể hoặc tự tối ưu hóa cơ chế điền bộ nhớ.

### 4.2. scrypt: chi phí bộ nhớ và tính toán

scrypt cũng là password-based KDF memory-hard. Một ước lượng thường dùng về phần bộ nhớ làm việc chính là:

```text
memory_bytes ≈ 128 × N × r

Ví dụ: N = 2^15 = 32.768 và r = 8
memory_bytes ≈ 33.554.432 byte ≈ 32 MiB
```

`p` ảnh hưởng lượng công việc và có thể ảnh hưởng bộ nhớ thực tế theo cách triển khai. Công thức trên **không tính toàn bộ overhead, buffer hoặc mọi cách thực thi song song**. Cấu hình scrypt phải tuân các ràng buộc hợp lệ của thuật toán và API thư viện; không so sánh số `N` với `m` của Argon2id theo kiểu hai giá trị cùng đơn vị.

### 4.3. bcrypt và PBKDF2: làm chậm bằng tính toán

bcrypt có cost factor xấp xỉ dạng `2^cost`. Ví dụ, khi tăng từ cost 11 lên 12, phần công việc lõi thường tăng gần gấp đôi; tốc độ thực tế còn tùy môi trường. bcrypt có lịch sử ứng dụng lâu dài, nhưng không được thiết kế với tham số dung lượng bộ nhớ lớn linh hoạt như Argon2id/scrypt và có giới hạn đầu vào thường 72 byte.

PBKDF2 lặp hàm giả ngẫu nhiên, ví dụ HMAC-SHA-256, một số vòng được cấu hình. Nếu cùng PRF và độ dài đầu ra, tăng gấp đôi số vòng thường làm lượng tính toán tăng gần gấp đôi. Mặc dù có thể rất tốn thời gian, nó vẫn khác mô hình memory-hard: kẻ tấn công có phần cứng song song phù hợp có thể tận dụng lợi thế tính toán.

**Không nên diễn giải rằng bcrypt hoặc PBKDF2 “không an toàn” trong mọi hoàn cảnh.** Các hệ thống hiện hữu, ràng buộc nền tảng hoặc yêu cầu tuân thủ có thể khiến chúng là lựa chọn phù hợp. Cần dùng tham số và thư viện đúng, xem xét lộ trình nâng cấp và đánh giá rủi ro theo hệ thống.

## 5. Salt và pepper ảnh hưởng đến việc thử trên GPU ra sao?

**Salt** là giá trị ngẫu nhiên riêng cho mỗi lần tạo hash, thường lưu cùng verifier. Hai tài khoản có cùng mật khẩu nhưng salt khác nhau sẽ có kết quả hash khác nhau. Với bản sao cơ sở dữ liệu chứa nhiều tài khoản, salt riêng làm giảm khả năng dùng chung bảng giá trị đã tính trước và yêu cầu đánh giá ứng viên theo salt tương ứng.

Điểm cần nhớ: **salt không bí mật**. Nếu kẻ tấn công lấy được verifier, họ thường cũng biết salt. Salt không ngăn đối tượng chạy GPU, không làm PIN yếu thành mạnh và không thay thế cost của thuật toán.

**Pepper** là bí mật tùy chọn được giữ ở phía máy chủ, ngoài cơ sở dữ liệu password verifier, ví dụ trong secret manager hoặc HSM. Nếu kẻ tấn công chỉ lấy được database mà không có pepper, một thiết kế pepper đúng có thể tạo thêm rào cản. Nhưng pepper đòi hỏi quản lý khóa, phân quyền và kế hoạch xử lý khi mất hoặc lộ bí mật; nó không phải biến thể khác của salt.

| Khi dữ liệu bị đọc trái phép | Điều đối tượng tấn công biết | Lớp bảo vệ còn có tác dụng |
| --- | --- | --- |
| Chỉ có salt | Giá trị ngẫu nhiên công khai; không có verifier để kiểm tra | Không cần che salt |
| Có SHA-256 hash và salt | Có dữ liệu kiểm tra ứng viên với hash nhanh | Salt cản trở bảng tính sẵn dùng chung, nhưng thử từng ứng viên vẫn rẻ |
| Có Argon2id verifier và salt | Có dữ liệu kiểm tra ứng viên với cost của bản ghi | Mỗi lần thử phải trả chi phí bộ nhớ và tính toán |
| Có verifier nhưng không có pepper được bảo vệ riêng | Thiếu một bí mật phía máy chủ nếu cơ chế pepper được dùng đúng | Pepper có thể thêm chi phí/rào cản phụ thuộc thiết kế |
| Có mật khẩu dạng rõ do log hoặc DB bị lộ | Biết ngay bí mật gốc | Password hashing ở vị trí khác không bù được rò rỉ plaintext |

Mặc dù salt có thể công khai, **không nên công bố password verifier qua API hoặc bản xuất dữ liệu**. Nếu verifier bị lấy đi, đối tượng tấn công có thể thử mật khẩu ngoại tuyến; phân quyền DB, bảo vệ backup, hạn chế log nhạy cảm và quy trình ứng phó sự cố vẫn rất quan trọng.

## 6. Memory-hard không đồng nghĩa với “không thể crack”

Có bốn giới hạn quan trọng khi diễn giải memory hardness:

1. **Mật khẩu yếu vẫn có thể bị đoán sớm.** Nếu người dùng chọn một mật khẩu rất phổ biến, đối tượng tấn công có thể thử đúng ở những ứng viên đầu. Dù mỗi lần thử tốn tài nguyên, tổng số lần thử vẫn có thể nhỏ.
2. **Phần cứng của kẻ tấn công có thể mở rộng.** Có thể có nhiều GPU, nhiều máy và cách cài đặt tối ưu khác nhau. Memory cost làm tăng chi phí, không tạo giới hạn toán học tuyệt đối cho số lần thử.
3. **Có sự đánh đổi giữa thời gian và bộ nhớ.** Một số chiến lược giảm bộ nhớ phải tính lại nhiều giá trị, đổi RAM lấy phép tính; độ hiệu quả của chúng phụ thuộc thiết kế thuật toán và tham số.
4. **GPU hiện đại có bộ nhớ và băng thông cao.** Memory-hard KDF không khiến GPU trở nên vô dụng; chúng thay đổi bài toán tài nguyên và làm việc tăng tốc hàng loạt khó hơn trong nhiều điều kiện.

Do đó, báo cáo bảo mật nên mô tả rủi ro theo **mật khẩu, cấu hình hash, phần cứng, khả năng song song và ngân sách tấn công**, thay vì khẳng định rằng “đã dùng Argon2id nên GPU không thể đoán được”.

### Entropy và tốc độ thử là hai yếu tố độc lập

Nếu mật khẩu được **sinh đồng đều từ N khả năng** và kẻ tấn công thử `q` ứng viên khác nhau, xác suất đoán đúng trong mô hình đó là:

```text
P(đoán đúng sau q lần thử) = min(q / N, 1)
```

Password KDF làm mỗi lần thử tốn tài nguyên và qua đó có thể giảm `q` mà đối tượng tấn công đạt được trong một ngân sách nhất định. Nó không tự làm tăng `N`. Đối với mật khẩu do con người tự chọn, phân phối xác suất thường không đều; kẻ tấn công có thể đoán các ứng viên thông dụng trước, nên công thức `q/N` **không phải dự đoán thực tế** nếu chưa biết cách sinh mật khẩu.

## 7. Hệ thống phòng thủ phải trả chi phí gì?

Memory-hard hashing làm việc thử đoán ngoại tuyến tốn kém hơn nhưng cũng tiêu tốn RAM/CPU khi người dùng hợp lệ đăng nhập. Một hệ thống chỉ benchmark **một lần hash riêng lẻ** có thể bỏ qua vấn đề nghiêm trọng khi nhiều người cùng đăng nhập.

Giả sử một lần Argon2id sử dụng khoảng **64 MiB bộ nhớ làm việc**. Nếu máy chủ cho phép **100 phép verify chạy đồng thời**, chỉ riêng vùng nhớ làm việc có thể cần khoảng:

```text
100 × 64 MiB = 6.400 MiB ≈ 6,25 GiB
```

Con số chưa bao gồm web server, heap của ứng dụng, bộ nhớ thư viện, connection pool, hệ điều hành và các tiến trình khác. Nếu container chỉ được cấp giới hạn RAM nhỏ hơn, việc nhận 100 phép hashing đồng thời có thể gây lỗi thiếu bộ nhớ hoặc làm dịch vụ suy giảm.

| Biện pháp vận hành | Mục đích |
| --- | --- |
| Giới hạn số worker hash đồng thời | Không để tác vụ hashing chiếm toàn bộ RAM |
| Hàng đợi có giới hạn và backpressure | Từ chối hoặc hoãn có kiểm soát khi quá tải |
| Rate limiting và phát hiện đăng nhập bất thường | Giảm yêu cầu online gây tiêu thụ tài nguyên |
| Giám sát p50/p95/p99, CPU, RAM, OOM, timeout | Đánh giá độ trễ và khả năng chịu tải thực tế |
| Đo trên instance và container gần production | Tránh chọn tham số chỉ dựa trên máy cá nhân |
| Kiểm soát các endpoint tạo hash | Đăng ký, đổi mật khẩu và reset cũng có thể bị lạm dụng |

**Không tự động hạ cost mỗi khi máy chủ quá tải.** Các verifier mới có cost thấp hơn sẽ giảm lớp bảo vệ khi database bị lộ. Thay vào đó cần đánh giá giới hạn đồng thời, tài nguyên hạ tầng và điều chỉnh có kiểm soát theo chính sách an ninh.

## 8. Đo memory cost và độ trễ Argon2id trong môi trường học tập

Ví dụ Python sau dùng `argon2-cffi` để đo thời gian tạo hash và xác minh với **hai cấu hình minh họa**. Chúng không phải khuyến nghị tham số cố định cho production. Trong hệ thống thật phải đối chiếu hướng dẫn an ninh hiện hành, giới hạn hạ tầng và kiểm thử tải đồng thời.

```python
from statistics import median
from time import perf_counter
from argon2 import PasswordHasher

LAB_PASSWORD = "example-only-long-random-password"

# memory_cost tính bằng KiB, không phải byte.
CONFIGS = [
    {"label": "A", "memory_cost": 32768, "time_cost": 2, "parallelism": 1},
    {"label": "B", "memory_cost": 65536, "time_cost": 3, "parallelism": 1},
]

for config in CONFIGS:
    hasher = PasswordHasher(
        memory_cost=config["memory_cost"],
        time_cost=config["time_cost"],
        parallelism=config["parallelism"],
        hash_len=32,
        salt_len=16,
    )
    hash_times_ms = []
    verify_times_ms = []

    for _ in range(5):
        start = perf_counter()
        verifier = hasher.hash(LAB_PASSWORD)
        hash_times_ms.append((perf_counter() - start) * 1000)

        start = perf_counter()
        assert hasher.verify(verifier, LAB_PASSWORD)
        verify_times_ms.append((perf_counter() - start) * 1000)

    print(
        config["label"],
        "memory_MiB=", config["memory_cost"] / 1024,
        "median_hash_ms=", round(median(hash_times_ms), 1),
        "median_verify_ms=", round(median(verify_times_ms), 1),
    )
```

Thời gian mà chương trình in ra phụ thuộc vào CPU, RAM, tải nền và phiên bản thư viện. Chương trình chỉ đo thời gian **một luồng** cho mỗi cấu hình; nó **không đo VRAM, hiệu năng GPU của đối tượng tấn công hoặc hiệu năng dưới tải đồng thời**. Không ghi mật khẩu thử nghiệm, mật khẩu thật hoặc verifier của người dùng vào log. Việc đo RAM peak và kiểm thử cạnh tranh tài nguyên phải thực hiện bằng công cụ quan sát phù hợp với môi trường của hệ thống.

### Cách diễn giải số liệu đúng

Nếu cấu hình B chậm hơn A trên máy thử, ta có thể nói rằng **hệ thống hợp lệ cần nhiều thời gian hơn để verify B trên máy đó**. Không thể suy ra tốc độ dò trên GPU của đối tượng tấn công giảm đúng cùng tỷ lệ; phần cứng, mã thực thi và cách tận dụng bộ nhớ có thể khác.

Để chọn tham số có trách nhiệm, cần kết hợp **khuyến nghị bảo mật hiện hành** với **benchmark trên production-like infrastructure**. Những cấu hình quá thấp hoặc quá cao đều có thể gây vấn đề: thấp thì giảm chi phí dò đoán, cao thì có thể khiến ứng dụng dễ bị gây quá tải.

## 9. Quy trình chọn tham số khi quan tâm đến GPU

Một quy trình thực dụng có thể thực hiện theo thứ tự:

1. **Xác định mô hình đe dọa.** Giả định DB hoặc backup chứa verifier có thể bị lộ; xác định giá trị cần bảo vệ và nguy cơ mật khẩu người dùng yếu hoặc dùng lại.
2. **Chọn thuật toán phù hợp.** Với hệ thống mới, cân nhắc **Argon2id** trước khi dùng thuật toán khác, trừ khi có yêu cầu nền tảng/tuân thủ; scrypt cũng memory-hard, bcrypt/PBKDF2 có trường hợp triển khai riêng.
3. **Lấy điểm khởi đầu từ khuyến nghị hiện hành.** Không chép tham số từ bài học hoặc máy thử của người khác như cấu hình bất biến.
4. **Đo thời gian, bộ nhớ và khả năng chịu tải.** Benchmark hash/verify, độ trễ p95/p99, thông lượng, memory peak, hành vi khi nhiều request đồng thời và giới hạn container.
5. **Giới hạn tài nguyên của luồng xác thực.** Tạo worker pool/hàng đợi phù hợp, đặt rate limiting, theo dõi lỗi và đột biến truy cập.
6. **Lưu đủ metadata.** Đảm bảo verifier lưu thuật toán, phiên bản, salt và tham số để xác minh dữ liệu cũ khi cấu hình mới được triển khai.
7. **Nâng cấp theo vòng đời.** Khi thư viện, phần cứng và hướng dẫn thay đổi, xác minh bằng cấu hình cũ rồi rehash bằng cấu hình mới sau khi mật khẩu được nhập đúng.

```mermaid
flowchart TD
    A[Đánh giá nguy cơ lộ verifier] --> B[Chọn Argon2id hoặc KDF phù hợp]
    B --> C[Chọn m, t, p ban đầu theo khuyến nghị]
    C --> D[Đo độ trễ, RAM, CPU dưới tải]
    D --> E{Đáp ứng an ninh và SLO/tài nguyên?}
    E -->|Không| F[Điều chỉnh cấu hình hoặc hạ tầng]
    F --> D
    E -->|Có| G[Triển khai, quan sát và lên kế hoạch nâng cấp]
```

Hệ thống có nhiều node cần triển khai **khả năng verify cấu hình mới** trước khi bật việc tạo verifier theo cấu hình đó. Nếu một số node không đọc được hash đời mới, người dùng có thể gặp lỗi đăng nhập tùy node nhận yêu cầu.

### Nâng cấp hash không chỉ là sửa thông số

Giả sử một tài khoản đang có verifier `m=32768,t=2,p=1` và hệ thống chọn cấu hình mới. Không được chỉ sửa chuỗi thành `m=65536,t=3,p=1`: hash đã lưu được tính từ tham số cũ, nên việc đổi metadata sẽ làm xác minh thất bại.

Luồng nâng cấp đúng:

```text
saved = database.get_password_verifier(user_id)
ok = password_hasher.verify(saved, password_input)
if not ok:
    return generic_failure()

if password_hasher.needs_rehash(saved):
    fresh = password_hasher.hash(password_input)   # salt và cost mới
    database.update_if_unchanged(user_id, saved, fresh)

continue_authentication_and_check_mfa()
```

Đây là **mã giả**, không phải giao diện giống hệt trong mọi thư viện. Một thao tác cập nhật có điều kiện giúp tránh ghi đè thay đổi mật khẩu đồng thời. Các tài khoản không đăng nhập trong thời gian dài có thể cần chính sách đặt lại mật khẩu nếu không còn muốn duy trì thuật toán/cấu hình quá cũ.

## 10. Tình huống: khi nào memory hardness giúp ích?

### Tình huống A — Hash nhanh bị lộ

Một dịch vụ lưu `SHA-256(password)` và bản sao lưu bị sao chép. Kẻ tấn công có dữ liệu kiểm tra nhanh nhiều mật khẩu dự đoán; nếu không có salt, các mật khẩu giống nhau còn cho digest giống nhau. **Hướng xử lý:** chuyển sang password hasher có salt riêng và cost phù hợp, đánh giá phạm vi rò rỉ, khả năng cần đặt lại mật khẩu và các bản sao còn tồn tại.

### Tình huống B — Argon2id có chi phí bộ nhớ nhưng mật khẩu phổ biến

Ứng dụng dùng Argon2id với salt ngẫu nhiên và memory cost được đánh giá phù hợp. Một số tài khoản vẫn chọn mật khẩu rất phổ biến. Đối tượng tấn công không cần thử toàn bộ không gian tìm kiếm để tìm những mật khẩu đó. **Hướng xử lý:** kiểm tra mật khẩu bị lộ/phổ biến, khuyến khích password manager, mật khẩu riêng từng dịch vụ và MFA. Memory hardness là một lớp phòng vệ, không thay thế chất lượng mật khẩu.

### Tình huống C — Tăng memory cost nhưng thiếu RAM

Một đội tăng memory cost gấp bốn nhưng không giới hạn verify đồng thời. Khi số request đăng nhập tăng mạnh, dịch vụ dùng hết RAM và trả lỗi. **Hướng xử lý:** benchmark concurrency, thiết lập giới hạn worker, queue và backpressure; đo lại SLO trước khi áp dụng chính sách cost mới.

### Tình huống D — So sánh Argon2id với PBKDF2 chỉ bằng “thời gian một hash”

Hai cấu hình đều cho độ trễ 200 ms trên một CPU. Điều đó **không chứng minh** hai cấu hình gây chi phí tấn công GPU giống nhau. Một cấu hình có thể đòi hỏi vùng nhớ lớn, cấu hình kia chủ yếu dùng phép tính. **Hướng xử lý:** kết hợp hiểu biết thuật toán, khuyến nghị an ninh và đo hiệu năng; tránh dùng độ trễ CPU như thước đo duy nhất về an toàn offline.

### Tình huống E — Insider chỉ đọc bảng tài khoản

Một nhân sự hỗ trợ có quyền `SELECT` trên bảng `users` chứa hash, salt và cost. Nếu lấy được bản xuất, họ có thể thử đoán ngoại tuyến ngoài hệ thống. **Hướng xử lý:** giới hạn truy cập verifier bằng nguyên tắc quyền tối thiểu, bảo vệ backup/log, dùng KDF đúng cách, theo dõi bản xuất bất thường; nếu có pepper thì giữ bí mật ở ranh giới phân quyền riêng.

## 11. Những hiểu nhầm cần tránh

| Nhận định sai | Điều cần hiểu |
| --- | --- |
| “GPU có thể giải mã mọi password hash.” | GPU tăng tốc một số cách thử đoán ứng viên; hash chuyên dụng không có thao tác giải mã trực tiếp |
| “Argon2id làm GPU không thể chạy được.” | GPU vẫn có thể tính Argon2id; memory-hard nhằm tăng chi phí, giảm lợi thế thực tế trong nhiều trường hợp |
| “Chỉ cần `m` thật lớn, không cần `t`.” | Phải xét bộ nhớ, thời gian, song song, thư viện và tài nguyên hệ thống; tham số có vai trò bổ trợ |
| “`p=4` có nghĩa Argon2id dùng `4 × m` RAM.” | `m` thường là tổng memory cost cho invocation, không tự nhân với `p` |
| “Salt 128 bit khiến mật khẩu có thêm 128 bit entropy.” | Salt công khai, làm hash khác nhau và cản trở bảng tính sẵn; không làm mật khẩu khó đoán hơn |
| “Một GPU có 16 GiB VRAM nên chắc chắn chạy đúng 256 hash 64 MiB đồng thời.” | 256 chỉ là phép chia dung lượng lý thuyết; còn overhead, scheduling, bandwidth và tài nguyên khác |
| “KDF mất 200 ms trên CPU tức là kẻ tấn công chỉ thử được 5 mật khẩu/giây.” | Tốc độ tấn công phụ thuộc phần cứng, số thiết bị và triển khai; CPU benchmark không phải phép đo GPU |
| “Có rate limiting thì không cần memory-hard hash.” | Rate limiting bảo vệ online; bản sao verifier bị lộ cho phép đoán offline |
| “Có Argon2id thì không cần đổi hash khi phần cứng phát triển.” | Cần theo dõi thư viện/khuyến nghị, nâng cost/thuật toán bằng quy trình rehash |

## 12. Bảng kiểm thiết kế lưu mật khẩu chống dò đoán bằng GPU

| Câu hỏi kiểm tra | Dấu hiệu đã xử lý tốt |
| --- | --- |
| Password verifier có dùng hash chuyên dụng không? | Argon2id/scrypt hoặc phương án phù hợp được bảo trì, cấu hình có cơ sở |
| Có salt riêng cho mỗi lần tạo hash không? | Salt ngẫu nhiên từ CSPRNG, thường do thư viện sinh và lưu cùng verifier |
| Tham số có hiểu đúng đơn vị không? | Argon2id `m` theo KiB; `t,p` được đo; không nhầm với cost của bcrypt/PBKDF2 |
| Đã xem xét kẻ tấn công có GPU và bản sao DB chưa? | Threat model offline, không dựa duy nhất vào rate limiting |
| Tham số có dựa trên khuyến nghị hiện hành không? | Có tài liệu căn cứ, biết phiên bản thuật toán và thư viện |
| Đã benchmark dưới tải hợp lệ chưa? | Độ trễ, thông lượng, RAM, CPU, p95/p99 và giới hạn đồng thời |
| Có kiểm soát online DoS không? | Rate limiting, worker limit, queue/backpressure và giám sát |
| Có lưu thuật toán, phiên bản, salt, cost cùng verifier không? | Có thể verify hash đời cũ rồi rehash mà không mất tài khoản |
| Có hạn chế lộ hash và log mật khẩu không? | Quyền tối thiểu với DB/backup/log, không ghi plaintext vào telemetry |
| Có MFA và kiểm tra mật khẩu yếu/phổ biến không? | Có lớp bổ sung để giảm khả năng dùng được mật khẩu sau khi bị đoán |

## 13. Ghi nhớ

- **GPU phù hợp để thực hiện rất nhiều phép kiểm tra ứng viên độc lập.** Một hash nhanh như SHA-256 sử dụng trực tiếp cho mật khẩu tạo điều kiện thuận lợi cho việc thử đoán ngoại tuyến.
- **Memory-hard KDF tăng chi phí tài nguyên mỗi lần thử.** Argon2id và scrypt buộc phép tính dùng lượng bộ nhớ đáng kể; điều đó có thể hạn chế mức song song và tăng chi phí phần cứng, nhưng không khiến GPU hoàn toàn vô hiệu.
- **Argon2id có các tham số `m`, `t` và `p`**, cần được hiểu đúng và đo trên hạ tầng thật. Bcrypt và PBKDF2 chủ yếu điều chỉnh chi phí tính toán theo cách khác.
- **Salt, work factor và mật khẩu khó đoán giải quyết những vấn đề riêng.** Salt hạn chế dùng chung kết quả, work factor làm mỗi phép thử đắt hơn, còn entropy của mật khẩu quyết định độ khó đoán của bí mật gốc.
- **Đừng dùng benchmark một CPU để tuyên bố tốc độ crack trên GPU.** Cần hiểu giới hạn bộ nhớ, băng thông, phần cứng, cách triển khai và ngân sách của đối tượng tấn công.
- **Thiết kế phải giữ được khả năng đăng nhập hợp lệ.** Benchmark độ trễ/tải đồng thời, kiểm soát CPU/RAM và duy trì lộ trình rehash khi cost thay đổi.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn Argon2id/scrypt/bcrypt/PBKDF2, cấu hình work factor, salt, pepper và nâng cấp hash.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): mục tiêu memory hardness, biến thể Argon2id và các tham số `m,t,p`.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): thiết kế scrypt, vai trò `N,r,p` và chi phí bộ nhớ.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): yêu cầu password verifier, khả năng chống đoán ngoại tuyến và bảo vệ luồng xác thực.
