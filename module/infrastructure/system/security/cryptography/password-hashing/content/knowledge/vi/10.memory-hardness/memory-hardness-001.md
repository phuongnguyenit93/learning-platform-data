# Memory hardness là gì

**Memory hardness** (tính khó tính toán khi thiếu bộ nhớ) là đặc tính của một thuật toán khiến việc thực hiện phép tính hiệu quả đòi hỏi **một lượng bộ nhớ đáng kể**, đồng thời làm cho phương án dùng ít bộ nhớ hơn phải trả thêm chi phí tính toán, thời gian hoặc truy cập dữ liệu. Trong bảo vệ mật khẩu, mục tiêu quan trọng của đặc tính này là tăng chi phí **thử hàng loạt mật khẩu ứng viên**, nhất là với các thiết bị chuyên dụng có khả năng chạy nhiều phép tính song song.

Bài học thuộc chương **Memory hardness** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Để lưu và xác minh mật khẩu an toàn, ta cần phân biệt password hashing với mã hóa có thể giải mã, hiểu nguy cơ dò đoán ngoại tuyến, dùng salt riêng cho mỗi bản ghi, chọn và điều chỉnh chi phí của Argon2id, bcrypt, scrypt, PBKDF2, cũng như bảo vệ toàn bộ luồng đăng nhập. Memory hardness giải thích **vì sao Argon2id và scrypt cố tình tiêu thụ bộ nhớ**, và tại sao chỉ tăng số vòng tính CPU chưa mô tả đầy đủ khả năng chống thử đoán ở quy mô lớn.

## 1. Vì sao password hashing cần làm chậm kẻ tấn công?

Giả sử một ứng dụng bị lộ bảng tài khoản gồm `username`, `salt`, `hash`, thuật toán và các tham số KDF. Người có dữ liệu này có thể thử từng mật khẩu ứng viên trên phần cứng của họ:

```text
Ứng viên P1, P2, P3, ...
           |
           v
Password KDF(ứng viên, salt đã lộ, tham số đã lưu)
           |
           v
So sánh với hash trong database
           |
           +-- Bằng nhau -> tìm được mật khẩu ứng viên đúng
           |
           +-- Khác nhau -> thử ứng viên tiếp theo
```

Đây là **dò đoán ngoại tuyến (offline guessing)**. Kẻ tấn công không phải gửi từng ứng viên đến endpoint đăng nhập, nên rate limiting, CAPTCHA và khóa tài khoản của ứng dụng **không làm chậm trực tiếp các phép thử trên bản dump**. Tốc độ thử phụ thuộc vào chi phí KDF, năng lực phần cứng, nguồn lực triển khai và chất lượng mật khẩu được chọn.

Vì vậy, hàm băm nhanh như SHA-256 hay SHA-512 dùng trực tiếp để lưu mật khẩu là không phù hợp, ngay cả khi có salt: thiết kế của chúng ưu tiên tốc độ. Password KDF chuyên dụng chủ động tạo ra **chi phí cho mỗi phép thử**, nhờ đó việc xác minh hợp lệ vẫn có thể chấp nhận được, còn việc thử hàng triệu hoặc hàng tỷ ứng viên trở nên đắt đỏ hơn.

Một mật khẩu yếu như `123456` vẫn có thể bị thử sớm dù dùng KDF tốt. KDF tăng chi phí thử, **không tăng entropy nội tại** của mật khẩu gốc. Memory hardness là một phần của việc tăng chi phí thử, không phải cơ chế bảo đảm mật khẩu “không thể phá”.

## 2. Memory hardness nghĩa là gì?

Một phép tính *memory-hard* được thiết kế để trong quá trình thực hiện phải tạo, giữ và truy cập **tập dữ liệu làm việc** (*working set*) đủ lớn. Nếu bên thực hiện cố giảm lượng bộ nhớ, họ thường phải tính lại những giá trị đã bỏ đi hoặc chấp nhận truy cập và độ trễ cao hơn.

Có hai ý cần tách biệt:

1. **Dùng nhiều RAM:** mô tả lượng bộ nhớ mà một lần chạy thuật toán yêu cầu với một cấu hình cụ thể.
2. **Khó giảm RAM mà vẫn tính nhanh:** mô tả đặc tính *đánh đổi thời gian – bộ nhớ* (*time–memory trade-off*) khi cố chạy cùng phép tính với ít bộ nhớ hơn.

Thuật toán được coi là memory-hard khi cấu trúc phụ thuộc dữ liệu, cách tạo khối và cách truy cập bộ nhớ khiến việc tiết kiệm bộ nhớ **có cái giá đáng kể** theo mô hình phân tích của thuật toán. Chỉ viết chương trình cấp phát 1 GiB RAM rồi không sử dụng số RAM đó **không tạo ra một KDF memory-hard**. Tương tự, không thể kết luận một thuật toán memory-hard chỉ dựa vào biểu đồ RAM tăng.

### Minh họa bằng trực giác

Giả sử một thuật toán cần tạo nhiều khối trung gian và các khối sau liên tục phụ thuộc vào những khối trước:

```mermaid
flowchart LR
    A["Mật khẩu + salt"] --> B["Khởi tạo các khối"]
    B --> C["Lấp đầy vùng nhớ"]
    C --> D["Truy cập / trộn nhiều khối phụ thuộc"]
    D --> E["Tạo kết quả KDF"]
    C -.->|"Nếu bỏ khối quá sớm"| F["Phải tính lại dữ liệu đã bỏ"]
    F -.-> D
```

Đây là **sơ đồ khái niệm**, không phải mô tả chính xác vòng lặp của Argon2id hay scrypt. Mấu chốt là thuật toán muốn hạn chế lợi ích của việc bỏ bớt bộ nhớ để tiết kiệm chi phí phần cứng.

## 3. Tại sao RAM quan trọng đối với GPU và phần cứng chuyên dụng?

Một người dùng hợp lệ thường chỉ cần tính KDF vài lần khi tạo hoặc xác minh mật khẩu. Kẻ tấn công muốn kiểm tra **nhiều ứng viên và nhiều tài khoản**, có thể chạy phép thử song song trên GPU, ASIC hoặc cụm máy.

Để tăng thông lượng phép thử, đối tượng tấn công có thể bị giới hạn bởi nhiều nguồn lực:

| Nguồn lực | Ý nghĩa trong phép thử mật khẩu | Memory hardness tác động như thế nào? |
| --- | --- | --- |
| **Năng lực tính toán** | Số phép toán CPU/GPU/ASIC thực hiện mỗi giây | Tăng thời gian tính nếu thuật toán cần nhiều bước |
| **Dung lượng bộ nhớ** | Số vùng nhớ làm việc có thể giữ đồng thời | Mỗi phép thử chiếm thêm RAM/VRAM, hạn chế số phép thử chạy song song |
| **Băng thông bộ nhớ** | Lượng dữ liệu có thể đọc/ghi mỗi giây | Nhiều truy cập buộc thiết bị phải dành băng thông cho các phép thử |
| **Độ trễ truy cập** | Thời gian chờ để lấy dữ liệu cần thiết | Mẫu phụ thuộc dữ liệu có thể làm khó việc che giấu độ trễ |
| **Chi phí phần cứng/điện năng** | Giá bộ nhớ, thiết bị, vận hành và làm mát | Giảm lợi thế của phần cứng chỉ tối ưu lượng phép toán trên một đơn vị chi phí |

**Ví dụ định tính:** nếu mỗi phép thử cần một vùng làm việc 64 MiB, thiết bị có 8 GiB bộ nhớ khả dụng không thể lưu vô hạn các vùng làm việc 64 MiB cùng lúc. Giới hạn chỉ tính theo dung lượng là khoảng `8192 / 64 = 128` vùng nhớ; trong thực tế số phép thử đồng thời còn thấp hơn vì bộ nhớ của hệ điều hành, dữ liệu phụ, băng thông, tính toán và cách tổ chức thuật toán.

Memory hardness có thể khiến việc tăng số phép thử song song phải đầu tư thêm bộ nhớ và băng thông. **Không có nghĩa GPU bị vô hiệu hóa**: GPU vẫn có bộ nhớ tốc độ cao, tính toán song song mạnh và cách triển khai tối ưu. ASIC cũng có thể tối ưu theo cấu trúc thuật toán và đánh đổi bộ nhớ – thời gian. Vì vậy, không nên nói một KDF memory-hard là “miễn nhiễm GPU” hay có tốc độ thử cố định trên mọi phần cứng.

## 4. Đánh đổi thời gian – bộ nhớ (*time–memory trade-off*)

Một cách mô tả đơn giản là xét:

- `M`: lượng bộ nhớ mà phép tính sử dụng.
- `T`: thời gian để hoàn thành phép tính.
- `M' < M`: phương án cố tiết kiệm bộ nhớ.
- `T'`: thời gian thực tế khi áp dụng phương án ít bộ nhớ.

Thuật toán memory-hard mong muốn khi giảm bộ nhớ đáng kể, đối tượng thực hiện phải chịu **tăng thời gian hoặc công việc tính toán đáng kể**:

\[
M' < M \quad\Longrightarrow\quad
\text{chi phí bổ sung khi cố hoàn thành cùng phép tính}.
\]

Điều này không phải một bất đẳng thức có mức tăng cố định: **hình dạng đánh đổi phụ thuộc thuật toán, tham số và chiến lược tấn công**. Không tồn tại quy tắc phổ quát như “giảm RAM một nửa chắc chắn tăng thời gian gấp đôi” cho mọi KDF.

Một số nghiên cứu đánh giá **tích thời gian – bộ nhớ** hoặc những thước đo phần cứng khác khi phân tích tấn công, nhưng các thước đo đó có điều kiện và mô hình riêng. Không được coi `T × M` là bằng chứng đầy đủ về mức bảo vệ thực tế. Một thiết bị có thể bị giới hạn bởi băng thông, độ trễ, tính song song hoặc chi phí vận hành ngoài hai đại lượng này.

### Thêm bộ nhớ khác với thêm vòng lặp

Giả sử hai phương án đều khiến đăng nhập trên một máy chủ mất khoảng 200 ms:

- Phương án A dùng rất ít bộ nhớ và thực hiện nhiều phép tính CPU.
- Phương án B thực hiện các phép tính phụ thuộc một vùng nhớ đáng kể.

Thời gian đo trên một CPU tương đương **không chứng minh** chi phí phá hash trên GPU/ASIC tương đương. Khi thử hàng loạt ứng viên, lượng bộ nhớ và tốc độ truy cập bộ nhớ có thể quyết định mức song song và giá thành.

Ngược lại, chọn tham số memory cost cao hơn không **tự động** tốt hơn nếu gây quá tải dịch vụ đăng nhập hoặc giảm khả năng chống tấn công trực tuyến. Cần cân bằng hiệu quả chống dò đoán ngoại tuyến và tài nguyên của hệ thống phục vụ người dùng thật.

## 5. Argon2id, scrypt, bcrypt và PBKDF2 khác nhau ra sao?

Đều là các lựa chọn liên quan đến password hashing, nhưng cách gây chi phí cho đối tượng thử đoán khác nhau.

| Thuật toán | Cơ chế chi phí nổi bật | Mức memory hardness trong thực hành | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Argon2id** | Điều chỉnh bộ nhớ, số lượt tính và mức song song; kết hợp đặc tính của Argon2i và Argon2d | **Có**, được thiết kế để gây chi phí bộ nhớ và hạn chế một số kiểu tối ưu phần cứng | Thường được ưu tiên cho hệ thống mới khi thư viện/hạ tầng đáp ứng; cần hiệu chỉnh và chọn bản triển khai được duy trì |
| **scrypt** | Dùng vùng nhớ lớn qua các bước trộn và tra cứu nội bộ; tham số `N`, `r`, `p` | **Có**, nhằm làm các phép thử hàng loạt tốn bộ nhớ | Cần hiểu cách tham số tác động tới bộ nhớ và thời gian; không dùng mặc định không được đánh giá |
| **bcrypt** | Tăng số vòng xử lý theo cost, có trạng thái bộ nhớ tương đối nhỏ và cố định | **Không cùng mức điều chỉnh chi phí bộ nhớ** như Argon2id/scrypt | Phổ biến trong hệ thống cũ; nhiều triển khai chỉ xử lý tối đa **72 byte đầu** của mật khẩu |
| **PBKDF2** | Lặp lại hàm giả ngẫu nhiên/HMAC nhiều lần theo số vòng lặp | Chủ yếu **tốn CPU**, không thiết kế theo hướng memory-hard dung lượng lớn | Hữu ích khi có yêu cầu tương thích/tuân thủ; số vòng phải được đo và tăng khi cần |

**Argon2id** thường là lựa chọn hợp lý cho ứng dụng mới vì kết hợp tính chi phí bộ nhớ và cách truy cập được thiết kế để cân bằng những cân nhắc về side-channel và khả năng chống dò đoán. Argon2 có các biến thể:

- **Argon2d:** phụ thuộc dữ liệu khi lựa chọn truy cập bộ nhớ; có những đánh đổi bảo mật kênh kề cần cân nhắc.
- **Argon2i:** sử dụng mẫu truy cập độc lập dữ liệu để giảm một số nguy cơ lộ thông tin qua mẫu truy cập.
- **Argon2id:** cách kết hợp nhằm cân bằng các đặc tính trên trong ngữ cảnh password hashing.

Khi lưu và xác minh mật khẩu trên máy chủ, nên ưu tiên **Argon2id** trong những môi trường phù hợp, thay vì tự chọn biến thể chỉ vì một kết quả benchmark nhanh hơn. Không tự triển khai thuật toán từ đầu.

Scrypt cũng có tính memory-hard, nhưng các tham số và cách triển khai khác Argon2id. Bcrypt và PBKDF2 vẫn có chỗ đứng khi hệ thống đang sử dụng hoặc có yêu cầu tương thích, song không được mô tả rằng **chỉ tăng cost của chúng là tương đương tăng RAM của Argon2id**.

## 6. Tham số memory hardness điều khiển điều gì?

### 6.1. Argon2id: memory cost, time cost, parallelism

Một cấu hình Argon2id thường gồm:

| Tham số | Tên thường gặp | Tác động |
| --- | --- | --- |
| **Bộ nhớ** | `m` hoặc `memory_cost` | Tổng lượng bộ nhớ làm việc của một phép tính, thường đo bằng **KiB** trong API; tác động lớn tới RAM và khả năng chạy đồng thời |
| **Thời gian** | `t` hoặc `time_cost` | Số lượt xử lý trên vùng nhớ, tăng công việc tính toán và độ trễ |
| **Song song** | `p` hoặc `parallelism` | Số lane/luồng logic mà phép tính hỗ trợ; thay đổi cách sử dụng lõi CPU và băng thông |
| **Đầu ra** | `hash_len` | Độ dài kết quả dẫn xuất; không nên dùng thay cho điều chỉnh memory/time cost |
| **Salt** | `salt` | Giá trị ngẫu nhiên riêng theo từng bản ghi; **không** tính là bí mật hay lượng RAM memory-hard |

Lưu ý: `memory_cost` thường mô tả **bộ nhớ tổng của một phép tính Argon2id**, không phải tự động nhân thêm `parallelism` lần. Tăng `p` không có nghĩa dung lượng cấp phát bằng `m × p`; ảnh hưởng thực tế tới tốc độ, luồng xử lý và băng thông phải đo theo thư viện/hạ tầng cụ thể.

Ví dụ về **một bộ tham số minh họa**, không phải mặc định đúng cho mọi hệ thống:

```text
algorithm     = Argon2id
memory_cost   = 65536 KiB  # 64 MiB mỗi phép hash
time_cost     = 3
parallelism   = 1
salt          = thư viện tự sinh riêng cho từng bản ghi
```

Với cấu hình như vậy, mỗi phép tính có thể cần cỡ 64 MiB vùng làm việc; độ trễ phụ thuộc CPU, RAM, băng thông, thư viện và số yêu cầu cùng lúc. Các giá trị phải được đánh giá trên hệ thống thực tế trước khi dùng production, và nên được rà soát lại khi phần cứng hoặc mô hình rủi ro thay đổi.

### 6.2. scrypt: `N`, `r` và `p`

Trong scrypt, `N` là tham số chi phí (thường phải là lũy thừa của 2 hợp lệ theo triển khai), `r` là kích thước khối tương đối và `p` liên quan mức độ công việc song song. Ước lượng bộ nhớ chính của một đơn vị ROMix thường là:

\[
M \approx 128 \times N \times r\ \text{byte}.
\]

Với `N = 2^{14} = 16384` và `r = 8`:

\[
M \approx 128\times 16384\times 8
=16\,777\,216\ \text{byte}\approx 16\ \text{MiB}.
\]

Đây là **ước lượng vùng làm việc chủ yếu** chứ không phải con số RAM cực đại chính xác của mọi thư viện. `p` tăng tổng công việc và có thể làm tăng tài nguyên chạy đồng thời tùy cách triển khai; không được tự suy ra rằng mọi cấu hình `p` đều nhân bộ nhớ tức thời giống nhau. Cần kiểm tra giới hạn tham số của API và benchmark thực tế.

### 6.3. bcrypt và PBKDF2 không có núm chỉnh RAM tương đương

Ở **bcrypt**, tăng cost làm tăng đáng kể lượng công việc CPU, thường theo hàm mũ của cost, nhưng không tạo bộ nhớ làm việc lớn có thể cấu hình giống `memory_cost` của Argon2id. Ngoài ra, một số triển khai giới hạn đầu vào ở **72 byte đầu**; với Unicode, số byte khác số ký tự hiển thị. Không cắt ngầm mật khẩu hoặc thêm bước pre-hash tùy tiện mà chưa có thiết kế và kiểm chứng phù hợp.

Ở **PBKDF2**, tham số chính là số lượt lặp của hàm giả ngẫu nhiên; thuật toán không sử dụng một vùng nhớ lớn có thể điều chỉnh độc lập. Có thể đặt số vòng đủ lớn để tăng chi phí tính, nhưng không nên đánh đồng điều đó với việc đạt được memory hardness tương đương scrypt/Argon2id.

## 7. Đo và chọn cấu hình: bảo vệ cả người dùng hợp lệ

Một hệ thống password hashing phải thỏa hai yêu cầu cùng lúc:

1. Mỗi phép thử ngoại tuyến của kẻ tấn công càng tốn tài nguyên càng tốt trong ngân sách vận hành hợp lý.
2. Đăng ký, đăng nhập, đổi/đặt lại mật khẩu vẫn đáp ứng được thời gian phản hồi và tải đồng thời được dự kiến, kể cả khi có yêu cầu lạm dụng.

### 7.1. Không chỉ đo một lần hash

Nên đo độ trễ và tải dưới **điều kiện sản xuất đại diện**, bao gồm:

- Loại máy, CPU, RAM, kiến trúc container, giới hạn bộ nhớ, CPU quota và độ rộng băng thông.
- Số yêu cầu đăng nhập/đặt lại mật khẩu đồng thời trong giờ cao điểm và khi có bot gửi yêu cầu.
- Độ trễ median và các phân vị đuôi như p95/p99, mức sử dụng CPU/RAM, thời gian chờ hàng đợi, lỗi cấp phát và OOM.
- Trường hợp nhiều tài khoản dùng bản ghi cũ với tham số khác nhau và cần nâng cấp hash lúc đăng nhập.
- Mức tăng tải khi thay đổi `m`, `t` hoặc `p`, cùng ảnh hưởng tới các dịch vụ dùng chung tài nguyên.

**Giới hạn RAM đồng thời** có thể ước lượng ban đầu:

\[
M_{\text{đồng thời}} \approx C \times M_{\text{mỗi hash}} + M_{\text{overhead}},
\]

với `C` là số phép xác minh hoạt động cùng lúc. Ví dụ, `C = 100`, mỗi phép Argon2id tiêu thụ khoảng 64 MiB vùng làm việc thì riêng những vùng này đã cần khoảng **6.25 GiB**. Chưa kể ứng dụng, kết nối, cache, runtime và các overhead khác.

Con số trên chỉ phản ánh **dung lượng vùng làm việc**, không dự đoán thông lượng: 100 phép xác minh còn có thể cùng tranh chấp CPU và băng thông bộ nhớ, nên độ trễ cao hơn đáng kể so với 100 lần chạy riêng lẻ.

### 7.2. Quy trình hiệu chỉnh thực tế

1. **Chọn thuật toán:** ưu tiên Argon2id khi môi trường và thư viện cho phép; chọn scrypt hoặc KDF khác khi có lý do kỹ thuật, tương thích hoặc tuân thủ rõ ràng.
2. **Xác định ngân sách:** chọn giới hạn độ trễ phù hợp trải nghiệm và ngân sách RAM/CPU theo mức đồng thời dự kiến; có phần dự phòng cho tải đột biến.
3. **Bắt đầu từ cấu hình khuyến nghị của thư viện/tiêu chuẩn áp dụng**, sau đó benchmark trên phần cứng thật; tránh chép thông số từ bài viết mà không kiểm tra.
4. **Tăng chi phí có kiểm soát:** xem xét bộ nhớ, số lượt và song song để nâng chi phí tấn công; mỗi thay đổi phải được đo trên tải đại diện.
5. **Giới hạn đồng thời và chống lạm dụng:** đảm bảo số phép KDF hoạt động không thể làm cạn RAM; áp dụng giới hạn tốc độ, hàng đợi có trần, quota, phân quyền và giám sát phù hợp.
6. **Lưu metadata và kế hoạch nâng cấp:** bản ghi phải mang thuật toán, phiên bản, salt và tham số để xác minh bản cũ; nâng cấp khi người dùng nhập mật khẩu hợp lệ hoặc yêu cầu reset nếu cần.

Không có một giá trị “càng nhiều RAM càng tốt” vô hạn. Tăng `memory_cost` vượt khả năng hệ thống có thể khiến ứng dụng bị từ chối dịch vụ; việc từ chối đăng nhập hợp lệ do OOM **không phải thành công bảo mật**.

## 8. Ví dụ Python: Argon2id với memory cost có thể cấu hình

Ví dụ dùng thư viện `argon2-cffi` để minh họa mối liên hệ giữa **memory cost**, tạo bản ghi hash có salt riêng và xác minh. Các tham số chỉ là **đầu vào để thử nghiệm**, không phải cấu hình có thể đem triển khai ở mọi nơi mà không đo:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB cho một phép tính
    parallelism=1,
    type=Type.ID,        # Argon2id
)


def create_password_record(raw_password: str) -> str:
    # Thư viện tự tạo salt ngẫu nhiên riêng và mã hóa metadata vào chuỗi.
    return hasher.hash(raw_password)


def verify_password(encoded_hash: str, candidate: str) -> bool:
    try:
        return hasher.verify(encoded_hash, candidate)
    except (InvalidHashError, VerificationError):
        return False


def needs_upgrade(encoded_hash: str) -> bool:
    # So sánh tham số đã lưu với cấu hình hiện hành.
    return hasher.check_needs_rehash(encoded_hash)


# Ví dụ kiểm tra cục bộ; không đưa mật khẩu thật vào code hoặc log.
record = create_password_record("demo-only-use-a-unique-password")
assert verify_password(record, "demo-only-use-a-unique-password")
assert not verify_password(record, "wrong-candidate")
```

`PasswordHasher.hash()` tạo salt mới khi sinh bản ghi, còn `verify()` lấy salt và tham số từ chuỗi đã lưu. **Không tự tạo salt mới khi xác minh**, vì cùng mật khẩu với salt khác sẽ tạo kết quả khác.

Trong hệ thống thực, cần xử lý lỗi thiếu RAM/tài nguyên, bản ghi hỏng, thư viện không tương thích và hành vi cập nhật cạnh tranh. Không lấy kết quả `assert` trong mã minh họa làm một bài test đầy đủ cho dịch vụ. Khi bản ghi cũ cần nâng cấp, chỉ rehash **từ mật khẩu người dùng vừa nhập và đã xác minh hợp lệ**, tạo salt mới rồi cập nhật dữ liệu an toàn; không thể “biến” hash cũ thành hash mật khẩu gốc với chi phí mới nếu không có plaintext hợp lệ.

Để đo thời gian đơn lẻ ở môi trường thử nghiệm, có thể dùng đoạn nhỏ sau; phải lặp lại trên tải đồng thời đại diện và theo dõi CPU/RAM riêng:

```python
from time import perf_counter

start = perf_counter()
encoded_hash = hasher.hash("representative-test-only-password")
elapsed_ms = (perf_counter() - start) * 1000

# Chỉ ghi độ trễ và trạng thái kỹ thuật, không ghi password hoặc hash.
# Ghi nhận elapsed_ms vào bộ đo nội bộ an toàn nếu cần.
```

Việc benchmark bằng một phép hash riêng lẻ không mô phỏng được băng thông nhớ bị tranh chấp hoặc lưu lượng của bot. Đánh giá đầy đủ phải dùng môi trường thử nghiệm kiểm soát, tránh đo gây quá tải hệ thống production.

## 9. Memory hardness không thay thế các biện pháp khác

Memory-hard KDF tăng chi phí **phép thử hash**, nhưng các hình thức chiếm tài khoản khác không phụ thuộc vào việc tính hash ngoại tuyến:

| Rủi ro | Memory hardness giúp gì? | Cần thêm gì? |
| --- | --- | --- |
| **Lộ hash và salt** | Tăng chi phí thử ứng viên, đặc biệt ở quy mô song song | Mật khẩu khó đoán/duy nhất, salt riêng, cấu hình KDF phù hợp, quản lý dữ liệu |
| **Mật khẩu yếu, phổ biến** | Mỗi phép thử tốn hơn, nhưng mật khẩu vẫn có thể bị thử sớm | Kiểm tra mật khẩu phổ biến/bị lộ, hỗ trợ password manager và passphrase ngẫu nhiên |
| **Credential stuffing** | Gần như không chặn việc dùng mật khẩu đã biết để đăng nhập | Mật khẩu riêng mỗi tài khoản, MFA/passkey, kiểm soát bất thường |
| **Phishing hoặc mã độc** | Không bảo vệ plaintext bị đánh cắp trước hoặc trong lúc đăng nhập | Phương thức chống phishing, bảo vệ thiết bị và khôi phục |
| **Đăng nhập brute force trực tuyến** | Mỗi lần xác minh có chi phí cao hơn cho cả máy chủ | Rate limit, kiểm soát đồng thời, phát hiện bot, quota tài nguyên |
| **Lộ phiên/token** | Không ngăn kẻ có token sử dụng phiên | Bảo vệ cookie/token, giới hạn phiên và khả năng thu hồi |
| **Ứng dụng bị chiếm quyền** | Có thể không bảo vệ mật khẩu nhập vào ứng dụng đã bị kiểm soát | Phân quyền, bảo vệ luồng nhập liệu, secret management, giám sát và ứng phó |

**Salt và pepper khác memory hardness:** salt là giá trị ngẫu nhiên **không bí mật**, được sinh bằng bộ sinh ngẫu nhiên an toàn cho mật mã (CSPRNG) và dùng riêng cho từng bản ghi, giúp chống tái sử dụng phép tính và bảng hash tính trước. Pepper là bí mật bổ sung phía máy chủ **nếu được dùng trong thiết kế thích hợp**, không thay salt/KDF; khi pepper bị lộ, đối tượng tấn công có thể lấy lại lợi thế trong việc thử ứng viên. Memory hardness điều chỉnh **chi phí mỗi phép thử**, không biến salt thành bí mật hoặc thay thế bảo vệ pepper.

Memory hardness cũng không giống **mã hóa mật khẩu**. Mã hóa có khóa giải mã cho phép lấy lại dữ liệu gốc; password hashing phục vụ **xác minh một ứng viên** mà không lưu cơ chế khôi phục plaintext. Với mật khẩu, cần password KDF, không phải dùng AES để lưu rồi giải mã khi đăng nhập.

## 10. Tình huống vận hành: tăng memory cost nhưng dịch vụ quá tải

Một dịch vụ đang dùng Argon2id với vùng nhớ làm việc khoảng **32 MiB** mỗi lần xác minh. Đội kỹ thuật muốn tăng lên **128 MiB** để làm phép thử ngoại tuyến đắt hơn. Trên máy đơn lẻ, thời gian verify chỉ tăng vừa phải. Tuy nhiên, tại thời điểm cao điểm có **80 yêu cầu xác minh chạy đồng thời**.

Xét riêng vùng làm việc (chưa có overhead):

| Bộ nhớ mỗi phép | 80 phép chạy đồng thời | Ý nghĩa |
| --- | --- | --- |
| 32 MiB | 2.5 GiB | Có thể nằm trong ngân sách RAM của một số cấu hình |
| 64 MiB | 5 GiB | Tăng gấp đôi dung lượng vùng làm việc |
| 128 MiB | 10 GiB | Có nguy cơ vượt giới hạn container hoặc cạnh tranh RAM mạnh |

**Vấn đề:** chỉ nhìn độ trễ của một lần hash không cho thấy nhu cầu RAM khi tải lớn. Nếu máy chủ chỉ có ít bộ nhớ khả dụng, tăng memory cost quá nhanh có thể khiến xác minh hợp lệ bị lỗi, làm chậm toàn bộ dịch vụ hoặc bị lợi dụng để gây từ chối dịch vụ.

**Hướng xử lý:**

1. Đo p95/p99, RAM/CPU và băng thông dưới số lượng đăng nhập đồng thời đại diện.
2. Giới hạn số phép KDF được chạy cùng lúc; xử lý hàng đợi có trần, rate limit và kiểm soát lạm dụng để tránh kẻ tấn công ép hệ thống cấp phát quá nhiều RAM.
3. Chọn bộ tham số trong ngân sách tài nguyên thực; nếu cần tăng chi phí, cân nhắc nâng năng lực hệ thống, thay đổi chiến lược giới hạn đồng thời hoặc điều chỉnh bộ nhớ và số lượt.
4. Lưu tham số cùng mỗi bản ghi. Khi thay chính sách, nhận biết hash cũ và **rehash hợp lệ** bằng tham số mới khi người dùng đăng nhập, hoặc reset trong trường hợp cần thiết.
5. Theo dõi sự cố xác minh và OOM sau triển khai, có kế hoạch giảm tác động mà không hạ âm thầm bảo mật của bản ghi.

**Không có kết luận “128 MiB luôn tốt hơn 64 MiB” độc lập với tải và môi trường.** Mục tiêu là nâng chi phí tấn công ngoại tuyến nhưng vẫn duy trì khả năng phục vụ an toàn, ổn định.

## 11. Những ngộ nhận thường gặp

**“Memory-hard chỉ có nghĩa là chiếm thật nhiều RAM.”** Không đủ. Tính memory-hard nằm ở cấu trúc phép tính và **chi phí khi cố tiết kiệm RAM**, không đơn thuần là cấp phát bộ nhớ.

**“GPU không thể chạy Argon2id hoặc scrypt.”** Sai. GPU và phần cứng chuyên dụng vẫn có thể tính những thuật toán đó; mục tiêu là khiến phép thử đồng thời phải trả chi phí bộ nhớ, băng thông và thời gian cao hơn.

**“Thời gian verify trên CPU bằng nhau thì độ mạnh bằng nhau.”** Sai. Cấu trúc bộ nhớ, mức song song và khả năng tối ưu trên GPU/ASIC có thể khác nhau.

**“Chỉ cần tăng Argon2id memory cost lên cực đại.”** Điều đó có thể khiến ứng dụng hết RAM khi có nhiều người dùng đăng nhập và gây rủi ro từ chối dịch vụ. Phải đo dưới tải thực tế.

**“Salt 128 bit nghĩa là mật khẩu có thêm 128 bit entropy.”** Sai. Salt được lưu công khai, không cộng vào độ khó đoán nội tại của mật khẩu; nó giảm tái sử dụng công sức thử đoán giữa các bản ghi.

**“Bcrypt có thể chỉnh cost cao nên có cùng tính memory-hard với Argon2id.”** Không chính xác. Bcrypt tăng công việc CPU với mô hình bộ nhớ khác; không có tham số tăng vùng làm việc lớn tương đương `memory_cost` của Argon2id.

**“Password hash càng mạnh thì khỏi cần giới hạn đăng nhập.”** Sai. Dò đoán trực tuyến vẫn có thể diễn ra, và một KDF đắt có thể khiến máy chủ tự chịu thiệt hại tài nguyên nếu thiếu kiểm soát lạm dụng.

## 12. Checklist và câu hỏi tự kiểm tra

### Checklist khi chọn password KDF

- [ ] Có phân biệt **dò đoán ngoại tuyến** trên bản dump với **dò đoán trực tuyến** qua endpoint?
- [ ] Thuật toán có đặc tính chi phí phù hợp với mục tiêu, đặc biệt là memory hardness khi chọn Argon2id/scrypt?
- [ ] Đã hiểu ý nghĩa các tham số `m/t/p` của Argon2id hoặc `N/r/p` của scrypt? Có dùng thư viện được bảo trì thay vì tự triển khai?
- [ ] Đã đo độ trễ, RAM, CPU, băng thông và tình trạng OOM khi nhiều phép xác minh chạy đồng thời?
- [ ] Có kiểm soát số phép KDF đồng thời, rate limiting, phát hiện lạm dụng và chính sách xử lý hàng đợi?
- [ ] Mỗi bản ghi dùng salt ngẫu nhiên riêng; metadata thuật toán, phiên bản và tham số được lưu để xác minh và nâng cấp?
- [ ] Hệ thống hỗ trợ mật khẩu dài và duy nhất, tránh cắt ngầm, không lưu plaintext vào log, và bảo vệ đường truyền bằng TLS?
- [ ] Có kế hoạch rehash, xử lý hash cũ, MFA/passkey và phản ứng khi database hash bị lộ?

### Câu hỏi tự kiểm tra

1. Tại sao cấp phát một vùng RAM rất lớn rồi không dùng tới chưa đủ để gọi một phép tính là memory-hard?
2. Vì sao GPU có nhiều nhân xử lý có thể gặp giới hạn khi chạy hàng loạt phép KDF cần các vùng RAM độc lập?
3. Phân biệt tăng **số vòng lặp PBKDF2** với tăng **memory cost Argon2id**. Hai cách làm thay đổi chi phí tấn công ra sao?
4. Với `memory_cost = 65536 KiB`, một phép Argon2id dùng khoảng bao nhiêu MiB? Nếu 100 phép chạy cùng lúc, chỉ riêng vùng làm việc cần khoảng bao nhiêu GiB?
5. Trong scrypt, công thức `128 × N × r` ước lượng tài nguyên nào? Tại sao không được coi nó là số RAM cực đại chính xác của mọi thư viện?
6. Nếu một mật khẩu phổ biến được lưu bằng Argon2id có bộ nhớ lớn, còn một mật khẩu ngẫu nhiên dài được lưu bằng thuật toán có tham số yếu, vì sao không thể đánh giá an toàn chỉ từ tên thuật toán?
7. Tại sao vẫn cần salt riêng, giới hạn đăng nhập và MFA/passkey khi đã dùng password KDF memory-hard?

**Ghi nhớ:** memory hardness khiến việc **giảm bộ nhớ để tăng số phép thử song song** phải trả thêm chi phí, nhờ đó làm các cuộc tấn công dò đoán ngoại tuyến đắt hơn trong nhiều mô hình phần cứng. Argon2id và scrypt cung cấp khả năng điều chỉnh chi phí bộ nhớ; bcrypt và PBKDF2 chủ yếu có cơ chế tăng chi phí tính toán khác. Sức mạnh bảo vệ thực tế đến từ **mật khẩu khó đoán và duy nhất + salt riêng + KDF/tham số được hiệu chỉnh + bảo vệ luồng đăng nhập**, cùng kế hoạch nâng cấp hash khi khả năng phần cứng hoặc nhu cầu hệ thống thay đổi.
