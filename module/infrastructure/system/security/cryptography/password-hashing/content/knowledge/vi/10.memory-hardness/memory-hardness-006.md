# ASIC và password cracking

**ASIC** (*application-specific integrated circuit*) là vi mạch được thiết kế để thực hiện một nhiệm vụ cụ thể với mức tối ưu hóa phần cứng cao. Trong bối cảnh **password cracking** (dò tìm mật khẩu), ASIC có thể được thiết kế để thực hiện rất nhiều phép thử ứng viên mật khẩu, thay vì chạy một chương trình tổng quát trên CPU. Một thuật toán password hashing chỉ dựa vào những phép tính nhanh, ít tốn bộ nhớ thường cho phép đối thủ khai thác nhiều mức song song và phần cứng chuyên dụng.

Bài này thuộc chương **Memory hardness** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là giải thích vì sao **đòi hỏi bộ nhớ** có thể làm tăng chi phí khi kẻ tấn công dùng GPU, FPGA hoặc ASIC để đoán mật khẩu ngoại tuyến, trong khi máy chủ vẫn phải duy trì hiệu năng đăng nhập chấp nhận được. Đây là một phần trong bài toán lưu và xác minh mật khẩu an toàn, kết hợp **Argon2id, scrypt, bcrypt, PBKDF2**, salt riêng, work factor, nâng cấp hash và bảo vệ toàn bộ luồng xác thực.

> **Ý chính:** Memory hardness không làm thuật toán “miễn nhiễm với ASIC”. Nó buộc kẻ tấn công cân nhắc thêm dung lượng bộ nhớ, băng thông, độ trễ truy cập và diện tích/chi phí phần cứng cho mỗi phép thử, thay vì chỉ nhân lên số lõi tính toán.

## 1. Kẻ tấn công dò mật khẩu ngoại tuyến như thế nào?

Hãy xét một hệ thống lưu các bản ghi gồm thuật toán password hashing, salt, tham số chi phí và kết quả hash. Nếu cơ sở dữ liệu bị đánh cắp, kẻ tấn công có thể thực hiện các phép kiểm tra trên hạ tầng của chính họ, không cần gửi từng mật khẩu thử đến API đăng nhập:

```text
Đã lấy được bảng hash và salt
              |
              v
Chọn danh sách ứng viên: mật khẩu phổ biến,
quy luật biến đổi hoặc các chuỗi được tạo ra
              |
              v
Với mỗi ứng viên và salt tương ứng:
    PasswordKDF(ứng viên, salt, tham số)
              |
              v
So sánh với hash đã bị lộ
       |                  |
      đúng                sai
       |                  |
Đã tìm thấy ứng viên   Thử ứng viên kế tiếp
```

Đây là **dò đoán ngoại tuyến**: rate limiting, CAPTCHA và khóa tạm tài khoản ở website không giới hạn trực tiếp số phép tính trên máy của kẻ tấn công. Việc đoán có thành công hay không phụ thuộc vào **phân phối mật khẩu người dùng**, **thuật toán và tham số lưu hash**, **khả năng tính toán/bộ nhớ của đối thủ**, cùng **thời gian và ngân sách** họ sẵn sàng bỏ ra.

Một mật khẩu dài được sinh ngẫu nhiên khác về độ khó dự đoán so với một mật khẩu dài được tạo từ câu quen thuộc. Memory hardness làm tăng chi phí thử một ứng viên; nó **không thêm entropy** vào mật khẩu người dùng đã chọn.

### Vì sao có thể chạy hàng loạt phép thử?

Các phép kiểm tra ứng viên thường độc lập theo từng đầu vào và salt, nên kẻ tấn công có thể phân chia công việc cho nhiều thiết bị hoặc nhiều đơn vị xử lý. Nếu hàm kiểm tra chỉ dùng một lượng rất nhỏ bộ nhớ, việc bổ sung nhiều lõi tính toán có thể tạo ra thông lượng lớn. Ngược lại, nếu mỗi phép kiểm tra đòi một vùng RAM lớn và nhiều lần truy cập vùng đó, việc tăng số lõi không còn đủ: đối thủ cần thêm **bộ nhớ và hệ thống truyền dữ liệu**.

## 2. CPU, GPU, FPGA và ASIC khác nhau ra sao?

| Phần cứng | Điểm mạnh | Hạn chế cần cân nhắc khi password hashing memory-hard |
| --- | --- | --- |
| **CPU** | Linh hoạt, có cache, phù hợp nhiều loại công việc và luồng điều khiển | Số phép băm chạy đồng thời và băng thông RAM vẫn bị giới hạn; server hợp lệ cũng trả chi phí |
| **GPU** | Rất nhiều luồng xử lý, có thể đạt thông lượng lớn với khối lượng công việc song song | Dung lượng và băng thông bộ nhớ khả dụng trên mỗi thiết bị/luồng, xung đột truy cập và lập lịch tạo giới hạn; vẫn có thể chạy thuật toán memory-hard |
| **FPGA** | Mạch logic tái cấu hình, tối ưu pipeline và một số phép tính cụ thể | Logic, bộ nhớ trên chip và giao tiếp bộ nhớ ngoài là tài nguyên hữu hạn; hiệu quả phụ thuộc thiết kế cụ thể |
| **ASIC** | Vi mạch dành riêng cho một thuật toán, có thể tối ưu điện năng, diện tích và số phép tính/giây | Bộ nhớ lớn và đường truyền dữ liệu phải được bố trí hoặc kết nối; diện tích silicon, năng lượng, chi phí thiết kế và chế tạo có thể cao |

Không có quy tắc tuyệt đối rằng “GPU luôn nhanh hơn CPU” hoặc “ASIC luôn thắng với mọi thuật toán”. Kết quả phụ thuộc thuật toán, phiên bản triển khai, tham số, hệ thống bộ nhớ, quy mô đầu tư và chỉ số đang so sánh: **độ trễ một phép thử**, **số phép thử mỗi giây**, **điện năng mỗi phép thử** hay **chi phí mỗi phép thử**.

### 2.1. ASIC tối ưu được điều gì?

Với phép băm nhanh, ASIC có thể bỏ các thành phần không cần thiết của CPU tổng quát và triển khai nhiều mạch tính toán song song. Nếu trạng thái làm việc nhỏ, mạch có thể giữ dữ liệu trong thanh ghi hoặc bộ nhớ trên chip, giảm độ trễ và chi phí truy cập RAM ngoài.

Đối với hàm memory-hard, mỗi đơn vị băm có thể phải xử lý vùng dữ liệu lớn hơn nhiều so với thanh ghi/cache nhỏ. Thiết kế ASIC lúc này thường phải đánh đổi:

- **Bộ nhớ trên chip:** truy cập nhanh nhưng tốn diện tích và chi phí silicon nếu dung lượng lớn.
- **Bộ nhớ ngoài chip:** có thể cung cấp dung lượng lớn hơn nhưng cần giao tiếp, băng thông, công suất và đóng gói phù hợp.
- **Số đơn vị tính toán chạy song song:** tăng lõi băm không giúp nhiều nếu tất cả cùng chờ bộ nhớ hoặc tranh chấp băng thông.
- **Mức giảm bộ nhớ:** có thể tìm cách tính lại dữ liệu trung gian thay vì lưu; điều này có thể làm tăng thời gian và số phép tính.

Memory hardness hướng tới việc làm các lựa chọn ấy **đắt đỏ hơn** trên nhiều loại kiến trúc phần cứng, chứ không tuyên bố không thể chế tạo ASIC cho Argon2id hay scrypt.

## 3. Memory hardness chính xác là gì?

Một hàm *memory-hard* được thiết kế để **khai thác một lượng bộ nhớ đáng kể** trong quá trình tính toán, đồng thời làm cho việc cố sử dụng ít bộ nhớ hơn phải trả giá bằng thêm thời gian hoặc công việc. Tùy định nghĩa hình thức và thiết kế thuật toán, tính chất memory-hard có thể được phân tích theo mô hình bộ nhớ và thời gian khác nhau.

Ta cần phân biệt ba yếu tố:

1. **Dung lượng bộ nhớ làm việc:** mỗi phép băm cần bao nhiêu byte dành cho các khối trạng thái và dữ liệu trung gian?
2. **Băng thông bộ nhớ:** mỗi giây hệ thống có thể chuyển bao nhiêu dữ liệu giữa các bộ phận tính toán và bộ nhớ?
3. **Độ trễ và mẫu truy cập:** thuật toán cần chờ những địa chỉ dữ liệu nào; có thể dự đoán, gom nhóm hoặc xử lý song song hiệu quả đến đâu?

Một thuật toán chỉ **cấp phát thật nhiều RAM nhưng không sử dụng theo cấu trúc ràng buộc cần thiết** chưa chắc tạo được lợi thế bảo mật tương xứng. Tính memory-hard phụ thuộc thiết kế phép tính, cách truy cập dữ liệu và những đánh đổi thời gian–bộ nhớ có thể thực hiện, chứ không chỉ số byte yêu cầu cấp phát.

### 3.1. Time–memory trade-off là gì?

**Time–memory trade-off** là việc giảm bộ nhớ đang sử dụng bằng cách tính lại một số dữ liệu đã có trước đó. Ví dụ minh họa:

```text
Phương án A: giữ các khối trung gian trong RAM
    -> cần nhiều bộ nhớ
    -> truy cập lại khối đã tính nhanh hơn

Phương án B: chỉ giữ một phần khối trung gian
    -> giảm bộ nhớ
    -> khi cần khối đã bỏ, phải tái tính toán
    -> mất thêm thời gian / công việc
```

Một đối thủ có ASIC có thể thấy việc **tính lại** rẻ hơn việc bố trí quá nhiều RAM trong một thiết kế nhất định. Vì thế, khi so sánh chi phí tấn công không nên chỉ đo “bao nhiêu RAM bị cấp phát” mà cần xem **đường cong đánh đổi** giữa bộ nhớ, số phép tính và thời gian thực hiện. Một thuật toán tốt tìm cách khiến các phương án cắt giảm bộ nhớ không mang lại lợi thế chi phí quá lớn.

Memory hardness **không buộc** mọi lần thử phải chạy hoàn toàn nối tiếp và không loại bỏ mọi tối ưu hóa: vẫn có song song hóa hợp lệ, chuyên biệt hóa mạch và tối ưu phần mềm.

## 4. Phân tích Argon2id, scrypt, bcrypt và PBKDF2

| Thuật toán | Trọng tâm thiết kế và tham số | Khi kẻ tấn công có phần cứng chuyên dụng |
| --- | --- | --- |
| **Argon2id** | Điều chỉnh bộ nhớ `m`, số lượt xử lý `t`, mức song song `p`; kết hợp hai kiểu truy cập bộ nhớ trong thiết kế | Đặt áp lực lên dung lượng/băng thông bộ nhớ cho các phép thử song song; vẫn tồn tại các phương án tối ưu và đánh đổi thời gian–bộ nhớ |
| **scrypt** | Dùng cấu trúc khai thác bộ nhớ, điều chỉnh `N`, `r`, `p` | Giới hạn bởi cả tính toán và bộ nhớ; chi phí thay đổi theo lựa chọn tham số và phần cứng |
| **bcrypt** | Dùng hàm dẫn xuất dựa trên Blowfish, điều chỉnh `cost` theo thang logarit | Có thể làm phép thử tốn CPU, nhưng không yêu cầu dung lượng bộ nhớ lớn như Argon2id/scrypt; chú ý giới hạn đầu vào ở nhiều triển khai |
| **PBKDF2-HMAC** | Lặp PRF với số vòng lặp được cấu hình, lưu salt và định danh PRF | Tăng số phép tính cho mỗi ứng viên nhưng nhìn chung ít áp lực bộ nhớ, nên thích hợp hơn cho phần cứng song song so với các thiết kế memory-hard ở cấu hình phù hợp |

**Argon2id** thường được ưu tiên khi triển khai mới có thư viện đáng tin cậy và tài nguyên phù hợp. **scrypt** là lựa chọn memory-hard hữu ích khi đáp ứng tốt nhu cầu triển khai. **bcrypt** và **PBKDF2** vẫn gặp trong hệ thống có yêu cầu tương thích hoặc tiêu chuẩn cụ thể. Không đánh giá mức chống ASIC chỉ bằng **tên thuật toán**; tham số quá thấp cũng có thể làm một thuật toán memory-hard trở nên rẻ.

### 4.1. Argon2id dùng bộ nhớ thế nào?

Argon2id xử lý các khối bộ nhớ theo một cấu trúc xác định, với các giai đoạn truy cập kết hợp đặc tính **data-independent** và **data-dependent**. Điều này nhằm cân bằng khả năng chống lại một số rủi ro kênh kề (*side-channel*) và những kiểu tấn công tối ưu bộ nhớ–thời gian trong các mô hình đã nghiên cứu.

Ba tham số chính:

- `m` (*memory cost*): lượng bộ nhớ làm việc cho **một phép hash**; với thư viện `argon2-cffi`, `memory_cost` được đo bằng **KiB**.
- `t` (*time cost*): số lượt xử lý bộ nhớ. Thay đổi `t` ảnh hưởng thời gian/chi phí tính toán; không phải mọi tăng trưởng chi phí đều tuyến tính trong mọi môi trường.
- `p` (*parallelism*): số lane/mức song song **bên trong một phép băm**. Tổng bộ nhớ `m` không được nhân `p` thêm một lần nếu đã là bộ nhớ của toàn phép băm theo API.

Tăng `p` có thể giúp một lần băm dùng nhiều tài nguyên xử lý để hoàn tất nhanh hơn, nhưng đồng thời làm giảm số công việc độc lập mà máy chủ có thể xử lý. **Không mặc định tăng `p` sẽ tăng khả năng chống ASIC.**

### 4.2. scrypt dùng bộ nhớ thế nào?

scrypt có các tham số phổ biến `N`, `r` và `p`; vùng nhớ làm việc cốt lõi thường có quy mô gần:

\[
\text{Memory} \approx 128 \times N \times r\ \text{byte}
\]

Đây là ước lượng cho **phần làm việc chính**, chưa bao gồm overhead của triển khai và tác động của việc xử lý `p` tác vụ. Giá trị `N` thường cần đáp ứng điều kiện cụ thể của thư viện; cấu hình `N,r,p` phải được kiểm thử trên hạ tầng thực tế. Không so sánh trực tiếp `N` của scrypt với `m` của Argon2id như thể chúng có cùng ý nghĩa.

### 4.3. bcrypt và PBKDF2 vẫn có work factor

Không memory-hard **không có nghĩa** bcrypt/PBKDF2 không làm chậm kẻ tấn công. bcrypt tăng công việc khi tăng `cost`; tăng một bậc thường gần gấp đôi lượng phép tính. PBKDF2 tăng số vòng lặp PRF; trên cùng cách thực hiện, thời gian thường tăng theo số vòng.

Tuy nhiên, chúng có thể cho phép **mật độ phép thử cao** hơn trên phần cứng chuyên dụng khi bộ nhớ không phải tài nguyên hạn chế đáng kể. Chọn thuật toán cần dựa trên mô hình đe dọa, tiêu chuẩn áp dụng và khả năng di trú; không dùng SHA-256 thuần hoặc phép băm nhanh tự ghép salt như một thay thế.

## 5. Tính chi phí song song: bộ nhớ là tài nguyên hữu hạn

Giả sử mỗi phép hash Argon2id cần `64 MiB` bộ nhớ làm việc, còn một thiết bị có **8 GiB (8.192 MiB)** RAM **khả dụng dành riêng cho hoạt động băm**. Giới hạn trên theo **dung lượng** đối với số phép hash đồng thời có thể ước lượng:

\[
\left\lfloor \frac{8192\ \text{MiB}}{64\ \text{MiB/hash}}\right\rfloor = 128
\]

Tức là tối đa **128 phép cùng lúc theo dung lượng lý tưởng**, bỏ qua overhead, vùng nhớ dự trữ và tất cả giới hạn khác. **Không** suy ra phần cứng đạt 128 phép hash mỗi đơn vị thời gian: thông lượng còn chịu giới hạn băng thông RAM, bộ xử lý, lập lịch và thời lượng một phép băm.

Nếu tăng `memory_cost` cho mỗi hash:

| Bộ nhớ mỗi hash | Giới hạn đồng thời lý tưởng với 8 GiB | Điều kiện diễn giải |
| ---: | ---: | --- |
| 16 MiB | 512 | Chỉ theo dung lượng bộ nhớ |
| 32 MiB | 256 | Chưa tính thời gian xử lý |
| 64 MiB | 128 | Chưa tính băng thông và overhead |
| 128 MiB | 64 | Cần thêm kiểm thử về tải và RAM |
| 256 MiB | 32 | Không bảo đảm tăng hiệu quả tương ứng trên mọi phần cứng |

Con số trên dùng để **hiểu quan hệ giữa dung lượng và mức song song**, không phải khuyến nghị đặt `memory_cost` bằng một giá trị cụ thể. Đối với ASIC, dung lượng RAM và việc kết nối các chip nhớ có chi phí kinh tế và kỹ thuật; đối với GPU, bộ nhớ trên thiết bị cũng có dung lượng hữu hạn. Với cụm máy lớn, đối thủ vẫn có thể mua thêm thiết bị, nên một phép so sánh theo dung lượng đơn lẻ không đủ để dự đoán tổng năng lực tấn công.

### 5.1. Băng thông và độ trễ cũng quan trọng

Hai thiết bị có cùng 8 GiB RAM không nhất thiết chạy Argon2id nhanh như nhau. Một thiết bị có nhiều băng thông và khả năng xử lý song song các yêu cầu truy cập có thể hiệu quả hơn; thiết bị khác có RAM nhưng băng thông hạn chế sẽ phải chờ. Do đó, đánh giá tính memory-hard không chỉ từ `memory_cost` và tổng GB RAM, mà từ **tương tác thuật toán–kiến trúc phần cứng**.

Với ASIC, diện tích SRAM/đường truyền dữ liệu ngoài chip, tiêu thụ điện và đóng gói bộ nhớ có thể là rào cản chi phí. Tuy vậy, tiến bộ của công nghệ bộ nhớ và cách thiết kế mạch vẫn có thể làm giảm giá thành về sau; **memory hardness là ưu thế tương đối**, không phải mức bảo vệ bất biến theo thời gian.

## 6. ASIC cracking có hoàn toàn bị chặn bởi Argon2id không?

**Không.** Các tuyên bố như “ASIC không thể bẻ Argon2id” hoặc “chỉ CPU mới tính được scrypt” là sai. ASIC có thể triển khai các phép toán và bộ nhớ cần thiết, nhưng cần đánh giá **chi phí phần cứng và tài nguyên cho một mức thông lượng**. Thiết kế memory-hard làm cho việc nhân rộng số phép thử có thể phải nhân thêm những thành phần đắt tiền, không chỉ mạch tính toán nhỏ.

Cần lưu ý một số giới hạn:

1. **Mật khẩu phổ biến vẫn yếu:** nếu bí mật nằm trong nhóm ứng viên kẻ tấn công thử đầu tiên, không cần tốc độ rất cao để tìm thấy.
2. **Chi phí KDF có thể bị đặt quá thấp:** sử dụng Argon2id với dung lượng và thời gian không phù hợp có thể làm giảm nhiều lợi ích kỳ vọng.
3. **Khả năng tối ưu của đối thủ thay đổi:** nhiều thiết bị, tăng băng thông, tối ưu thư viện, trade-off bộ nhớ–thời gian hoặc thiết kế ASIC mới có thể làm chi phí thử giảm.
4. **Đối thủ có thể khai thác đường vòng:** phishing, mã độc, token bị lộ hoặc log chứa mật khẩu thuần có thể vượt qua lớp hash.
5. **Nguồn lực phòng thủ cũng hữu hạn:** cấu hình quá nặng tạo nguy cơ nghẽn đăng nhập và DoS, nhất là khi lượng yêu cầu không xác thực tăng cao.

Một đánh giá tốt vì vậy không dựa vào nhãn “ASIC-resistant” đơn lẻ mà xem cả **mức giá thành tấn công dự kiến**, độ khó đoán mật khẩu, chi phí phòng thủ và khả năng nâng cấp.

## 7. Chọn tham số để chống cracking mà không gây DoS

Trong một dịch vụ xác thực, mỗi lần đăng ký, đổi hoặc xác minh mật khẩu đều tiêu thụ tài nguyên thật. Mục tiêu là đặt chi phí khiến tấn công ngoại tuyến đắt hơn, đồng thời giữ độ trễ và độ ổn định chấp nhận được.

### Quy trình hiệu chỉnh

1. **Xác định mô hình tải:** số lượt đăng nhập tại thời điểm cao điểm, số worker/process/container, RAM thực sự khả dụng và độ trễ chấp nhận của endpoint.
2. **Tham khảo chính sách và thư viện được duy trì:** xem hướng dẫn bảo mật hiện hành và các tham số tương thích với phiên bản. Đừng chép nguyên một “cấu hình chuẩn” mà không kiểm tra điều kiện áp dụng.
3. **Bắt đầu với cấu hình memory-hard khả thi:** chọn `m` phù hợp ngân sách RAM và đồng thời; sau đó đo `t` và `p` trong đúng môi trường.
4. **Đo hash và verify riêng, rồi đo tải đồng thời:** theo dõi trung vị, p95/p99, CPU, RSS/đỉnh RAM, queue length, thông lượng, lỗi thiếu bộ nhớ và thời gian phản hồi toàn API.
5. **Thử điều kiện bị lạm dụng:** kẻ tấn công có thể gửi nhiều yêu cầu đăng nhập sai để máy chủ tiêu tốn CPU/RAM. Dùng rate limiting, admission control, giới hạn công việc hashing đồng thời và timeout phù hợp.
6. **Duy trì khả năng nâng cấp:** lưu thuật toán, salt, tham số và hash theo định dạng rõ ràng; thiết kế verify và rehash sau đăng nhập thành công; có phương án reset cho tài khoản lâu không đăng nhập.

Không có một giá trị `m`, `t` hoặc `p` nào an toàn tối ưu cho mọi dịch vụ, phần cứng và thời điểm. Cũng không nên hạ chi phí hashing **tùy tiện theo tải** cho các mật khẩu mới vì có thể tạo ra hash yếu không nhất quán. Bảo vệ thông lượng bằng giới hạn số công việc và quản lý tài nguyên.

### 7.1. Minh họa benchmark Argon2id bằng Python

Ví dụ sử dụng `argon2-cffi` (`pip install argon2-cffi`). Chương trình **chỉ dùng mật khẩu giả** và trả về thời gian; không in hash hay mật khẩu. Mục đích là minh họa cách đo một phép băm, không phải triển khai benchmark tải đồng thời cho production.

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher


def benchmark_argon2id(
    memory_kib: int = 65536,
    time_cost: int = 3,
    parallelism: int = 1,
    runs: int = 5,
) -> tuple[float, float]:
    if runs < 1:
        raise ValueError("runs phải lớn hơn 0")

    hasher = PasswordHasher(
        memory_cost=memory_kib,  # KiB, ví dụ 65536 KiB = 64 MiB
        time_cost=time_cost,
        parallelism=parallelism,
        salt_len=16,
    )
    password = "only-a-local-test-password"
    warmup = hasher.hash(password)
    assert hasher.verify(warmup, password)

    hashing_ms = []
    verifying_ms = []
    for _ in range(runs):
        start = perf_counter()
        stored = hasher.hash(password)  # salt mới, không ghi ra log
        hashing_ms.append((perf_counter() - start) * 1000)

        start = perf_counter()
        assert hasher.verify(stored, password)
        verifying_ms.append((perf_counter() - start) * 1000)

    return median(hashing_ms), median(verifying_ms)


# Gọi trên máy thử với ngân sách RAM được kiểm soát:
# median_hash_ms, median_verify_ms = benchmark_argon2id()
# Đo thêm RAM, băng thông và concurrent load bằng công cụ phù hợp.
```

**Giới hạn của ví dụ:** đo tuần tự một tiến trình không phản ánh băng thông bộ nhớ, concurrency, áp lực container hoặc khả năng khai thác ASIC. `memory_kib=65536`, `time_cost=3` và `parallelism=1` chỉ là tham số minh họa, không phải khuyến nghị bất biến. Trong quá trình khảo sát, phải kiểm thử theo nhiều cấu hình và trên máy tương đương production, không đo trên tài khoản thật.

### 7.2. Bảng ghi nhận quyết định tham số

| Thông tin | Cần ghi gì? | Tại sao? |
| --- | --- | --- |
| Thuật toán và phiên bản thư viện | Ví dụ Argon2id và phiên bản package thực tế | Để tái hiện kết quả và quản lý nâng cấp |
| Tham số hash | `m, t, p` hoặc `N,r,p`, `cost`, số vòng lặp | Để hiểu đúng mức chi phí đã chọn |
| Phần cứng và giới hạn dịch vụ | CPU, RAM, container memory limit, số worker | Để tránh so sánh sai giữa các môi trường |
| Thời gian và thông lượng | Median/p95/p99 verify, lượt xác minh mỗi giây | Để đo chất lượng trải nghiệm và năng lực phục vụ |
| Tài nguyên tại tải cao | Peak RSS, CPU, bandwidth, queue, lỗi OOM | Để tránh DoS hoặc giảm hiệu năng bất ngờ |
| Chính sách di trú | Khi nào rehash, khi nào yêu cầu reset | Để không giữ hash lỗi thời vô thời hạn |

## 8. Rehash: tăng memory hardness theo thời gian

Giả sử hôm nay hệ thống chấp nhận `Argon2id(m=32768 KiB,t=2,p=1)`, sau khi benchmark và đánh giá rủi ro quyết định dùng một cấu hình mới mạnh hơn. Không thể chỉ sửa metadata `m` trong chuỗi hash cũ: kết quả đã được tạo theo tham số ban đầu.

Quy trình cơ bản:

1. Khi nhận mật khẩu đăng nhập, dùng API `verify` để kiểm tra **chuỗi hash hiện đang lưu**, vốn chứa salt và các tham số cũ.
2. Nếu mật khẩu đúng và phiên bản/chi phí không đáp ứng chính sách, gọi `hash` với mật khẩu vừa nhập để tạo **hash mới và salt mới**.
3. Cập nhật hash trong database **có điều kiện**, chỉ khi bản ghi chưa bị đổi giữa lúc đọc và lúc ghi, tránh ghi đè thay đổi mật khẩu song song.
4. Theo dõi tỷ lệ hash cũ còn lại bằng metadata thay vì ghi hash vào log; với tài khoản không đăng nhập lâu hoặc định dạng không còn được phép, dùng quy trình đặt lại mật khẩu an toàn.

Đối với nhiều thư viện Argon2id, luồng có thể minh họa:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


current = PasswordHasher(memory_cost=65536, time_cost=3, parallelism=1)


def verify_and_maybe_rehash(password: str, stored_hash: str):
    try:
        current.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False, None

    if current.check_needs_rehash(stored_hash):
        return True, current.hash(password)
    return True, None


# Nếu new_hash khác None, cập nhật DB bằng compare-and-swap:
# UPDATE ... WHERE account_id = ? AND password_hash = stored_hash_cu
# Không ghi password hay new_hash vào log.
```

Ví dụ dùng `argon2-cffi` chỉ xử lý các định dạng Argon2 tương thích mà thư viện hỗ trợ. Nếu hệ thống cũ dùng bcrypt hay PBKDF2, phải có logic chọn **đúng thư viện verify theo định dạng cũ**, sau đó dùng mật khẩu đã xác minh để tạo Argon2id. Không lấy chuỗi hash cũ làm mật khẩu đầu vào để “nâng cấp” rồi coi tương đương rehash bằng mật khẩu gốc.

## 9. Câu hỏi tình huống và lỗi suy luận thường gặp

### Tình huống A: ASIC có nhiều lõi nhưng ít bộ nhớ

Một nhóm muốn thiết kế ASIC có số lõi tính toán cao để chạy password hashing. Thuật toán họ nhắm tới yêu cầu vùng nhớ lớn và đọc lại nhiều khối trung gian. Nhóm đề xuất tăng số lõi nhưng giữ nguyên tổng dung lượng/băng thông bộ nhớ.

**Phân tích:** số lõi tăng không bảo đảm thông lượng tăng tương ứng. Các phép băm có thể không đủ RAM độc lập hoặc phải chia sẻ băng thông, dẫn đến chờ đợi. Nhóm có thể thêm bộ nhớ hoặc dùng chiến lược tái tính toán; mỗi phương án kéo theo chi phí riêng. Không thể suy ra tốc độ thực tế chỉ từ số lõi.

### Tình huống B: “Máy chủ mất 300 ms, vậy hacker tối đa 3 lần/giây”

Một kỹ sư kết luận như trên từ benchmark verify của một instance.

**Phân tích:** sai vì kết quả đó là **độ trễ trên một cấu hình**; kẻ tấn công có thể dùng nhiều máy, nhiều lõi, GPU/ASIC hoặc tối ưu riêng. Cần đánh giá ngân sách đối thủ, throughput và đặc tính bộ nhớ thay vì dùng phép nghịch đảo của một thời gian đo đơn lẻ.

### Tình huống C: tăng RAM mà quên tải đồng thời

Một dịch vụ tăng `memory_cost` từ 64 MiB lên 256 MiB trong khi giới hạn đồng thời là 32 tác vụ. Bỏ qua overhead, bộ nhớ làm việc thay đổi:

\[
32 \times 64\ \text{MiB} = 2\ \text{GiB}
\qquad\longrightarrow\qquad
32 \times 256\ \text{MiB} = 8\ \text{GiB}.
\]

**Phân tích:** nếu instance không có đủ ngân sách RAM, cấu hình mới có thể gây OOM, trễ hoặc giảm khả năng phục vụ. Cần kiểm thử tải và giới hạn tác vụ, không chỉ xem việc tăng `memory_cost` là “tốt hơn”.

### Tình huống D: dùng Argon2id nhưng đặt mật khẩu dễ đoán

Người dùng có mật khẩu rất phổ biến; dịch vụ dùng Argon2id với salt riêng và cấu hình khá tốn tài nguyên.

**Phân tích:** kẻ tấn công có thể tìm được ứng viên rất sớm, nên không cần chạy hàng tỷ lần thử. Memory hardness tăng chi phí **mỗi lần thử**, không thay đổi xác suất người dùng chọn một mật khẩu đã phổ biến. Cần hỗ trợ mật khẩu ngẫu nhiên, passphrase đủ khó đoán và chặn mật khẩu đã bị lộ.

### Tình huống E: nhầm salt với memory cost

Một nhóm tuyên bố `salt_len = 16` (16 byte) nghĩa là phép hash cần 16 MiB RAM, rồi cho rằng tăng salt lên 64 byte sẽ làm ASIC khó xử lý hơn bốn lần.

**Phân tích:** không đúng. **Salt** giúp cô lập các hash và chống bảng tra cứu tính sẵn; **memory cost** là vùng nhớ làm việc mà thuật toán yêu cầu. Tăng độ dài salt không đồng nghĩa tăng `memory_cost` và không làm thời gian băm tốn gấp bốn theo cách suy luận trên.

### Checklist kiểm tra thiết kế

- [ ] Phân biệt rõ dò đoán ngoại tuyến và đăng nhập trực tuyến; không dựa vào rate limiting để bảo vệ hash bị lộ.
- [ ] Đã hiểu giới hạn CPU/GPU/FPGA/ASIC và các chi phí dung lượng, băng thông, độ trễ bộ nhớ.
- [ ] Chọn thuật toán password hashing chuyên dụng; không dùng SHA-256 thuần để thay thế.
- [ ] Mỗi lần tạo hash có salt ngẫu nhiên riêng; salt không bị nhầm với pepper hoặc memory cost.
- [ ] Tham số Argon2id/scrypt hoặc thuật toán khác được benchmark trên môi trường gần production.
- [ ] Đo cả latency, throughput, concurrency, RAM và rủi ro nghẽn đăng nhập/DoS.
- [ ] Định dạng hash lưu đủ thuật toán, tham số, salt để verify và rehash an toàn.
- [ ] Mật khẩu, token, pepper và giá trị hash không bị ghi vào log/debug/telemetry.
- [ ] Có quy trình nâng cấp chi phí và di trú các hash cũ bằng xác minh đúng thuật toán.

**Kết luận:** ASIC có thể tăng hiệu quả dò mật khẩu bằng tối ưu phần cứng chuyên dụng, nhưng **memory-hard password hashing** khiến việc mở rộng tấn công phải trả thêm giá cho bộ nhớ và hệ thống truy cập dữ liệu. Argon2id và scrypt hướng tới giảm lợi thế của phần cứng song song trong mô hình phù hợp; chúng không bảo đảm ngăn mọi ASIC. Bảo vệ thực tế đến từ **mật khẩu khó đoán + salt riêng + thuật toán/chi phí phù hợp + kiểm soát hệ thống đăng nhập + chính sách rehash theo thời gian**.
