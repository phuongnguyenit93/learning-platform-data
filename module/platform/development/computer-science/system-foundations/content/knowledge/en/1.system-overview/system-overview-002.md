# Các lớp trừu tượng: mạch số, tập lệnh, hệ điều hành và ứng dụng

## 1. Vì sao máy tính được tổ chức thành nhiều lớp trừu tượng?

Một ứng dụng có thể hiển thị trang web, chỉnh sửa ảnh hoặc tính toán dữ liệu mà không cần biết transistor trong CPU chuyển trạng thái như thế nào. Khi chương trình đọc một tệp, nó thường dùng tên tệp và lời gọi thư viện; khi cần bộ nhớ, nó làm việc với địa chỉ ảo; khi cần thực hiện phép cộng, trình biên dịch tạo lệnh máy để bộ xử lý thực thi. Mỗi bước dựa trên một lớp trừu tượng do phần cứng hoặc phần mềm cung cấp.

**Lớp trừu tượng (abstraction layer)** là một mô hình và tập giao diện che giấu một phần chi tiết bên dưới, đồng thời quy định cách lớp bên trên sử dụng dịch vụ. Nhờ đó, người thiết kế có thể giải quyết một phần bài toán tại một thời điểm. Người viết ứng dụng tập trung vào chức năng; người phát triển hệ điều hành quản lý tiến trình và tài nguyên; người thiết kế bộ xử lý triển khai tập lệnh bằng các mạch điện tử.

Trong phạm vi nền tảng hệ thống máy tính, có thể xem xét bốn lớp chính:

1. **Mạch số và phần cứng:** biểu diễn bit, thực hiện phép toán logic, lưu trạng thái và truyền dữ liệu.
2. **Tập lệnh kiến trúc (Instruction Set Architecture, ISA):** quy định các lệnh máy, thanh ghi, kiểu dữ liệu và hành vi mà phần mềm nhìn thấy từ bộ xử lý.
3. **Hệ điều hành:** cung cấp tiến trình, luồng, bộ nhớ ảo, tệp, thiết bị và các dịch vụ hệ thống để quản lý tài nguyên.
4. **Ứng dụng:** sử dụng ngôn ngữ lập trình, thư viện, runtime và giao diện hệ điều hành để thực hiện nhu cầu của người dùng.

Đây là cách phân chia để học và phân tích. Trong hệ thống thật, các lớp có thể tương tác qua nhiều giao diện và không phải mọi thao tác đều đi qua tuần tự tất cả các lớp.

## 2. Lớp mạch số: biến bit thành thao tác vật lý

Ở mức thấp nhất, máy tính điện tử biểu diễn thông tin bằng các trạng thái vật lý có thể phân biệt. Trong mạch số, hai mức logic thường được quy ước thành 0 và 1. Điện áp, dòng điện hoặc trạng thái của phần tử lưu trữ được diễn giải thành các bit theo thiết kế mạch.

### 2.1. Cổng logic và mạch tổ hợp

Các cổng logic như AND, OR, NOT, XOR nhận một hoặc nhiều đầu vào nhị phân và tạo đầu ra theo quy tắc Boolean. Ghép nhiều cổng tạo thành mạch thực hiện các chức năng như so sánh, cộng nhị phân, chọn dữ liệu và giải mã lệnh.

Ví dụ, bộ cộng toàn phần (full adder) nhận hai bit A, B và bit nhớ vào Cin, tạo bit tổng S và bit nhớ ra Cout:

| A | B | Cin | S | Cout |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Một bộ cộng nhiều bit được tạo bằng cách kết hợp các phần tử cộng và đường truyền bit nhớ. Ở mức phần mềm, phép cộng có thể chỉ là toán tử `+`; ở mức mạch, nó cần các cổng và đường tín hiệu thực hiện phép toán trên bit.

### 2.2. Mạch tuần tự và lưu trạng thái

Mạch tổ hợp chỉ phụ thuộc vào đầu vào hiện tại. Để lưu trạng thái, máy tính dùng các phần tử tuần tự như chốt (latch), flip-flop và các cấu trúc bộ nhớ. Thanh ghi CPU được xây dựng từ các phần tử lưu trữ này, cho phép giữ một nhóm bit để CPU sử dụng nhanh.

Xung nhịp (clock) phối hợp thời điểm cập nhật trạng thái trong nhiều mạch đồng bộ. Trong mỗi chu kỳ, tín hiệu điều khiển và dữ liệu đi qua các khối logic; tại thời điểm thích hợp, kết quả được chốt vào thanh ghi. Thiết kế thực tế còn phải xử lý độ trễ lan truyền, vi phạm thời gian setup/hold và các miền xung nhịp khác nhau.

### 2.3. Từ mạch đến các khối chức năng của CPU

Một CPU hiện đại có thể gồm các khối như:

- **ALU (Arithmetic Logic Unit):** thực hiện phép toán số học và logic.
- **Thanh ghi:** lưu toán hạng, địa chỉ, kết quả và trạng thái điều khiển.
- **Bộ điều khiển:** điều phối việc lấy lệnh, giải mã và thực thi.
- **Đường dữ liệu:** kết nối thanh ghi, ALU và các khối chức năng.
- **Bộ nhớ đệm (cache):** giữ bản sao dữ liệu/lệnh thường dùng để giảm độ trễ truy cập bộ nhớ chính.

Ở lớp này, các khái niệm quen thuộc như cộng hai số, nạp dữ liệu hay so sánh được triển khai bằng tín hiệu, cổng logic, thanh ghi và đường dữ liệu. Tuy nhiên, người viết phần mềm không cần điều khiển trực tiếp từng cổng logic vì lớp ISA cung cấp giao diện ở mức cao hơn.

## 3. Lớp tập lệnh: hợp đồng giữa phần mềm và bộ xử lý

**Tập lệnh kiến trúc (ISA)** mô tả giao diện mà phần mềm có thể dựa vào khi chạy trên một họ bộ xử lý. ISA thường quy định:

- Các lệnh máy và ý nghĩa của chúng, chẳng hạn cộng, tải, lưu, nhảy và so sánh.
- Các thanh ghi mà chương trình có thể truy cập và vai trò của chúng.
- Kiểu dữ liệu, kích thước toán hạng và cách biểu diễn số.
- Các chế độ định địa chỉ và quy tắc truy cập bộ nhớ.
- Hành vi ngoại lệ, ngắt và một số trạng thái kiến trúc.
- Quy tắc đặc quyền và các lệnh chỉ được phép ở mức quyền phù hợp.

ISA là một **hợp đồng kiến trúc**. Phần mềm được biên dịch cho một ISA có thể chạy trên các bộ xử lý khác nhau nếu chúng triển khai đúng ISA và môi trường phần mềm tương thích. Ví dụ, nhiều bộ xử lý có thể thực hiện cùng một ISA nhưng có thiết kế nội bộ và hiệu năng rất khác nhau.

### 3.1. ISA khác với vi kiến trúc

Cần phân biệt hai khái niệm:

- **ISA (Instruction Set Architecture):** mô tả hành vi được công khai cho phần mềm, gồm tập lệnh, thanh ghi và mô hình kiến trúc.
- **Vi kiến trúc (microarchitecture):** mô tả cách một thiết kế CPU cụ thể thực hiện ISA, chẳng hạn độ rộng pipeline, bộ dự đoán nhánh, số đơn vị thực thi, cache và cách xử lý lệnh nội bộ.

Hai CPU có thể cùng hỗ trợ một ISA nhưng khác vi kiến trúc. Một CPU có thể thực hiện lệnh theo cách đơn giản tuần tự; CPU khác có thể giải mã lệnh thành vi thao tác, thực thi ngoài thứ tự và hoàn tất kết quả theo quy tắc kiến trúc. Miễn là hành vi nhìn thấy phù hợp với ISA, phần mềm không cần biết chi tiết triển khai nội bộ.

### 3.2. Một lệnh máy được thực thi như thế nào?

Xét lệnh giả định:

```asm
ADD R1, R2, R3
```

Có thể hiểu lệnh này là cộng nội dung R2 và R3 rồi ghi kết quả vào R1. Ở mức ISA, đây là một thao tác có ngữ nghĩa xác định. Ở mức vi kiến trúc, CPU có thể thực hiện các bước như:

1. Lấy mã lệnh từ cache lệnh hoặc bộ nhớ.
2. Giải mã mã lệnh và xác định toán hạng.
3. Đọc các thanh ghi nguồn.
4. Đưa toán hạng qua đơn vị số học.
5. Ghi kết quả vào thanh ghi đích theo quy tắc của ISA.

Đây là mô hình đơn giản để hiểu. CPU hiện đại có thể chồng lấp các giai đoạn, thực thi nhiều lệnh đồng thời hoặc thực thi ngoài thứ tự; cơ chế nội bộ phức tạp hơn nhưng vẫn phải bảo đảm kết quả kiến trúc đúng.

### 3.3. Vì sao ISA tạo tính di động?

Một chương trình biên dịch thành mã máy cho ISA x86-64 không thể mặc nhiên chạy trực tiếp trên bộ xử lý chỉ hỗ trợ AArch64, vì mã lệnh và quy tắc kiến trúc khác nhau. Để chạy trên nền tảng khác, chương trình cần được biên dịch lại, thông dịch hoặc dịch mã động; môi trường thư viện và hệ điều hành cũng phải tương thích.

Do đó, tính di động luôn có phạm vi. Mã nguồn ở ngôn ngữ cấp cao có thể được biên dịch cho nhiều ISA, nhưng tệp thực thi nhị phân thường gắn với một kiến trúc, hệ điều hành và ABI cụ thể.

## 4. Lớp hệ điều hành: biến phần cứng thành tài nguyên có thể quản lý

ISA cho phép phần mềm yêu cầu CPU thực hiện lệnh máy, nhưng ứng dụng vẫn cần cách tạo tiến trình, cấp phát bộ nhớ, đọc tệp và trao đổi dữ liệu qua mạng. Hệ điều hành cung cấp các trừu tượng và dịch vụ để quản lý những hoạt động đó.

### 4.1. Tiến trình và luồng

**Tiến trình (process)** là môi trường thực thi có trạng thái và tài nguyên được hệ điều hành quản lý, thường gồm không gian địa chỉ ảo, các tệp đang mở và thông tin bảo mật. **Luồng (thread)** là dòng thực thi bên trong tiến trình; các luồng cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên, nhưng có trạng thái thực thi riêng.

Bộ lập lịch chọn luồng sẵn sàng để CPU thực thi. Trên một lõi, hệ điều hành chuyển đổi giữa các luồng để tạo cảm giác đồng thời; trên nhiều lõi, nhiều luồng có thể thực thi song song.

### 4.2. Bộ nhớ ảo

Ứng dụng thường thao tác với địa chỉ ảo thay vì địa chỉ RAM vật lý. MMU phối hợp với hệ điều hành và bảng trang để ánh xạ địa chỉ ảo sang bộ nhớ vật lý, đồng thời áp dụng quyền đọc, ghi và thực thi.

Không gian địa chỉ riêng giúp tiến trình được cô lập. Một tiến trình không thể tùy ý đọc hoặc sửa bộ nhớ của tiến trình khác nếu không đi qua cơ chế chia sẻ được thiết lập và kiểm soát. Nhờ đó, lập trình viên có thể sử dụng con trỏ và vùng nhớ theo mô hình nhất quán mà không cần tự quản lý vị trí RAM vật lý.

### 4.3. Tệp, thiết bị và mạng

Hệ điều hành cung cấp các giao diện như mở/đọc/ghi/đóng tệp, thao tác với thiết bị và socket mạng. Trình điều khiển chuyển yêu cầu ở mức giao diện hệ điều hành thành thao tác phù hợp với thiết bị cụ thể.

Một ứng dụng có thể mở tệp theo đường dẫn, đọc một vùng dữ liệu rồi đóng tệp. Hệ điều hành và hệ thống tệp xử lý quyền truy cập, siêu dữ liệu, bộ đệm và các yêu cầu tới thiết bị lưu trữ. Tương tự, ứng dụng có thể gửi dữ liệu qua socket mà không phải tự lập trình thanh ghi của card mạng.

### 4.4. Lời gọi hệ thống: ranh giới giữa ứng dụng và nhân

Khi ứng dụng cần thao tác được bảo vệ, nó sử dụng **lời gọi hệ thống (system call)**. CPU chuyển sang chế độ đặc quyền qua điểm vào được kiểm soát; nhân kiểm tra tham số và quyền rồi thực hiện dịch vụ hoặc trả về lỗi.

```text
Ứng dụng
   |
   | API thư viện / runtime
   v
Lời gọi hệ thống (system call)
   |
   v
Nhân hệ điều hành
   |
   | quản lý tiến trình, bộ nhớ, tệp, thiết bị
   v
Phần cứng và trình điều khiển
```

Không phải mọi hàm thư viện đều dẫn tới system call. Một phép cộng số nguyên hoặc thao tác trên cấu trúc dữ liệu trong bộ nhớ có thể được thực hiện hoàn toàn ở user mode. System call chỉ cần thiết khi ứng dụng yêu cầu dịch vụ thuộc quyền quản lý của nhân.

## 5. Lớp ứng dụng: giải quyết nhu cầu của người dùng

Ứng dụng là lớp mà người dùng thường tương tác trực tiếp. Ứng dụng kết hợp mã chương trình, thư viện, runtime và dịch vụ hệ điều hành để thực hiện một chức năng như duyệt web, chỉnh sửa tài liệu, phát nhạc hoặc xử lý dữ liệu.

Các lớp hỗ trợ ứng dụng gồm:

- **Ngôn ngữ lập trình:** cung cấp cú pháp và cấu trúc như biến, hàm, kiểu dữ liệu, vòng lặp và mô-đun.
- **Trình biên dịch (compiler):** chuyển mã nguồn thành mã máy, mã trung gian hoặc một dạng khác tùy nền tảng.
- **Trình thông dịch và runtime:** thực thi mã trung gian, quản lý bộ nhớ, tải thư viện hoặc cung cấp dịch vụ thời gian chạy.
- **Thư viện (library):** cung cấp các hàm dùng lại được, chẳng hạn xử lý chuỗi, phân tích JSON, mã hóa và giao tiếp mạng.
- **API (Application Programming Interface):** định nghĩa cách một thành phần phần mềm yêu cầu dịch vụ từ thành phần khác.

Ứng dụng thường dùng API thư viện trước. Thư viện có thể xử lý một phần công việc trong user mode rồi mới gọi system call khi cần. Vì vậy, API và system call có liên quan nhưng không đồng nghĩa: API là giao diện phần mềm nói chung; system call là giao diện vào nhân hệ điều hành.

## 6. Một thao tác đi qua các lớp như thế nào?

Xét đoạn mã đơn giản:

```c
int total = a + b;
```

Nếu chương trình cần cộng hai số nguyên, các lớp có thể phối hợp như sau:

1. **Lớp ứng dụng và ngôn ngữ:** lập trình viên viết biểu thức `a + b`; trình biên dịch kiểm tra kiểu và chuyển biểu thức thành mã máy phù hợp.
2. **Lớp ISA:** mã máy có thể chứa một lệnh cộng với toán hạng nằm trong thanh ghi hoặc bộ nhớ, tùy kiến trúc và cách tối ưu.
3. **Lớp vi kiến trúc và mạch số:** CPU giải mã lệnh, đưa dữ liệu tới đơn vị số học và dùng mạch logic để tính kết quả.
4. **Lớp hệ điều hành:** với phép cộng thông thường, hệ điều hành có thể không tham gia trực tiếp. Tiến trình đã được lập lịch chạy và có các trang bộ nhớ hợp lệ để CPU truy cập.
5. **Kết quả ở ứng dụng:** CPU ghi kết quả theo quy tắc ISA; chương trình tiếp tục sử dụng biến `total`.

Ví dụ này cho thấy không phải mọi thao tác đều phải gọi hệ điều hành. Phần lớn phép tính thông thường được thực thi trực tiếp bởi CPU trong chế độ người dùng.

Xét một thao tác khác: ứng dụng đọc nội dung tệp `data.txt`. Đường đi có thêm dịch vụ hệ điều hành:

1. Ứng dụng gọi hàm thư viện như `fopen` và `fread` hoặc API tương đương.
2. Thư viện có thể gọi system call để yêu cầu nhân mở và đọc tệp.
3. Nhân kiểm tra đường dẫn, quyền truy cập và trạng thái tệp, sau đó làm việc với hệ thống tệp.
4. Trình điều khiển và thiết bị lưu trữ cung cấp dữ liệu; hệ điều hành có thể phục vụ từ cache nếu dữ liệu đã có trong bộ nhớ.
5. Dữ liệu được đưa vào bộ đệm của tiến trình và ứng dụng tiếp tục xử lý.

Hai ví dụ có đường đi khác nhau vì chúng sử dụng các dịch vụ khác nhau. Trừu tượng hóa cho phép lập trình viên sử dụng một giao diện ổn định trong khi hệ thống quyết định cách thực hiện bên dưới.

## 7. Các lớp trừu tượng phối hợp và phụ thuộc lẫn nhau

Có thể mô tả mối quan hệ tổng quát như sau:

```text
+--------------------------------------+
| ỨNG DỤNG                             |
| Chức năng người dùng, logic nghiệp vụ|
+-------------------+------------------+
                    | API, thư viện
+-------------------v------------------+
| HỆ ĐIỀU HÀNH                         |
| Tiến trình, bộ nhớ ảo, tệp, thiết bị  |
+-------------------+------------------+
                    | System call, driver
+-------------------v------------------+
| TẬP LỆNH KIẾN TRÚC (ISA)             |
| Lệnh máy, thanh ghi, trạng thái       |
+-------------------+------------------+
                    | Triển khai ISA
+-------------------v------------------+
| VI KIẾN TRÚC VÀ MẠCH SỐ              |
| ALU, thanh ghi, cache, cổng logic     |
+--------------------------------------+
```

Sơ đồ là mô hình khái niệm. Trong thực tế, ứng dụng gọi thư viện; thư viện có thể gọi nhân, nhưng mã ứng dụng và thư viện cũng có thể thực thi trực tiếp các lệnh ISA. Nhân điều khiển tài nguyên bằng các lệnh đặc quyền và giao tiếp với thiết bị qua trình điều khiển. Phần cứng có thể cung cấp cơ chế như MMU, ngắt và chế độ đặc quyền để hỗ trợ hệ điều hành.

Mỗi lớp dựa trên hợp đồng của lớp bên dưới:

- Phần mềm dựa vào ISA để biết lệnh máy có hành vi gì.
- Hệ điều hành dựa vào cơ chế CPU và MMU để cách ly tiến trình và quản lý bộ nhớ.
- Ứng dụng dựa vào API, thư viện và dịch vụ hệ điều hành để thao tác với tệp, mạng và thiết bị.
- Các lớp bên dưới không cần biết toàn bộ mục đích nghiệp vụ của ứng dụng.

Sự phụ thuộc này cũng có chiều ngược lại trong vận hành: ứng dụng có thể tạo tải CPU, bộ nhớ và mạng; hệ điều hành phân bổ tài nguyên để đáp ứng; phần cứng thực hiện các lệnh và thao tác vào ra tương ứng.

## 8. Lợi ích và giới hạn của trừu tượng hóa

### 8.1. Lợi ích

**Giảm độ phức tạp.** Người phát triển ứng dụng không cần thiết kế cổng logic, quản lý từng chu kỳ CPU hay điều khiển trực tiếp thiết bị.

**Tăng khả năng thay thế.** Một hệ điều hành có thể chạy trên nhiều thiết kế CPU cùng hỗ trợ ISA tương thích. Một ứng dụng có thể dùng API tệp thống nhất trên nhiều thiết bị lưu trữ.

**Hỗ trợ chia sẻ và bảo vệ.** Hệ điều hành quản lý quyền, cô lập tiến trình và điều phối tài nguyên thay cho từng ứng dụng tự cạnh tranh.

**Tạo điều kiện phát triển độc lập.** Người thiết kế CPU có thể thay đổi vi kiến trúc mà vẫn giữ tương thích ISA; nhà phát triển ứng dụng có thể nâng cấp thư viện mà không phải thay đổi mạch phần cứng.

### 8.2. Chi phí và giới hạn

Trừu tượng hóa có thể tạo thêm chi phí. Chuyển ngữ cảnh, system call, sao chép dữ liệu hoặc đi qua nhiều lớp phần mềm đều có thể tăng độ trễ và tiêu thụ tài nguyên. Các hệ thống hiệu năng cao đôi khi cần giảm số lần chuyển lớp, dùng I/O bất đồng bộ, bộ nhớ ánh xạ hoặc giao diện phần cứng chuyên dụng.

Trừu tượng cũng có thể che đi đặc điểm quan trọng của lớp bên dưới. Ví dụ:

- Địa chỉ ảo làm bộ nhớ có vẻ liên tục, nhưng truy cập trang chưa có trong RAM có thể gây lỗi trang và độ trễ lớn.
- Tệp tạo cảm giác dữ liệu được truy cập theo tên, nhưng hiệu năng phụ thuộc cache, hệ thống tệp và thiết bị lưu trữ.
- Một API mạng thống nhất không loại bỏ độ trễ, mất gói, giới hạn băng thông và lỗi kết nối.
- Cùng ISA không bảo đảm mọi CPU có hiệu năng, mức tiêu thụ điện hoặc tập phần mở rộng giống nhau.

Hiện tượng lớp bên trên vẫn chịu ảnh hưởng từ chi tiết của lớp dưới thường được gọi là **trừu tượng bị rò rỉ (leaky abstraction)**. Khi điều tra hiệu năng hoặc lỗi hệ thống, cần biết lúc nào mô hình đơn giản không còn đủ và phải xem xét cơ chế bên dưới.

## 9. Những ranh giới cần phân biệt

| Cặp khái niệm | Khác biệt cốt lõi |
|---|---|
| Mạch số và ISA | Mạch số là cách triển khai vật lý; ISA là hành vi kiến trúc mà phần mềm nhìn thấy. |
| ISA và vi kiến trúc | ISA là hợp đồng lệnh; vi kiến trúc là cách một CPU cụ thể thực hiện hợp đồng đó. |
| API và system call | API là giao diện phần mềm nói chung; system call là yêu cầu dịch vụ vào nhân hệ điều hành. |
| Tiến trình và chương trình | Chương trình là mã và dữ liệu được lưu; tiến trình là một lần thực thi có trạng thái và tài nguyên. |
| Địa chỉ ảo và địa chỉ vật lý | Địa chỉ ảo thuộc không gian địa chỉ của tiến trình; địa chỉ vật lý xác định vị trí trong hệ thống bộ nhớ. |
| Đồng thời và song song | Đồng thời là nhiều công việc cùng tiến triển theo thời gian; song song là thực thi thực sự cùng lúc trên nhiều đơn vị xử lý. |

Khi đọc tài liệu kỹ thuật, hãy xác định khái niệm đang được mô tả thuộc lớp nào. Câu hỏi “lệnh ADD có ý nghĩa gì?” thuộc ISA; “CPU có bao nhiêu đơn vị cộng?” thuộc vi kiến trúc; “tiến trình được cấp bao nhiêu thời gian CPU?” thuộc hệ điều hành; “ứng dụng tính tổng các mặt hàng trong giỏ?” thuộc lớp ứng dụng.

## 10. Kết nối với các chủ đề nền tảng hệ thống máy tính

Các lớp trừu tượng liên kết những kiến thức khác nhau thành một bức tranh thống nhất:

- **Biểu diễn nhị phân và logic số** giải thích cách thông tin và phép toán được biểu diễn ở mức bit.
- **CPU và tập lệnh** giải thích cách chương trình được biểu diễn thành lệnh và cách bộ xử lý thực thi chúng.
- **Bộ nhớ và hệ thống lưu trữ** giải thích cách dữ liệu được giữ trong thanh ghi, cache, RAM và thiết bị lưu trữ.
- **Biên dịch và runtime** giải thích cách mã nguồn trở thành mã máy hoặc mã trung gian có thể thực thi.
- **Tiến trình, luồng và hệ điều hành** giải thích cách nhiều chương trình chia sẻ CPU, bộ nhớ và thiết bị.
- **Mạng máy tính** cho thấy socket và giao thức tạo trừu tượng cho việc trao đổi dữ liệu qua các liên kết vật lý.
- **Ảo hóa và container** bổ sung các lớp trừu tượng để phân chia tài nguyên và môi trường thực thi.
- **Hệ phân tán** mở rộng tư duy lớp và giao diện sang nhiều máy tính, nơi độ trễ, lỗi mạng, đồng bộ và độ tin cậy trở thành vấn đề trung tâm.

Khi một chương trình chậm hoặc gặp lỗi, có thể lần theo các lớp: logic ứng dụng có làm quá nhiều việc không; thư viện có cách dùng tài nguyên hiệu quả không; hệ điều hành có phải chờ bộ nhớ hoặc thiết bị không; mã máy có thực thi nhiều lệnh không; CPU và bộ nhớ có giới hạn vật lý nào? Tư duy theo lớp giúp đặt câu hỏi đúng vị trí và kết nối hành vi phần mềm với cơ chế thực thi bên dưới.

