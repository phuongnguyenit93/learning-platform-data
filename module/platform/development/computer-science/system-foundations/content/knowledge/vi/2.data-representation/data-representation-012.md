# Kiểm tra lỗi dữ liệu: bit chẵn lẻ, checksum, CRC và giới hạn phát hiện lỗi

Dữ liệu trong máy tính được biểu diễn bằng bit, lưu trong bộ nhớ hoặc truyền qua các đường kết nối. Trong quá trình lưu trữ và truyền nhận, nhiễu điện, suy hao tín hiệu, lỗi phần cứng, va chạm hoặc sự cố phần mềm có thể làm một hay nhiều bit thay đổi. Một chuỗi bit bị thay đổi vẫn có thể trông hoàn toàn hợp lệ, vì vậy hệ thống cần một cách kiểm tra để nhận ra dữ liệu có khả năng đã bị hỏng.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học xây dựng kiến thức nền tảng về hệ thống máy tính từ biểu diễn nhị phân, logic số, CPU, bộ nhớ và biên dịch đến tiến trình, luồng và hệ điều hành; đồng thời kết nối cơ chế lưu trữ, mạng, ảo hóa, container và hệ phân tán để giải thích hiệu năng, đồng bộ và độ tin cậy. Trong chương **Biểu diễn dữ liệu**, bài học này tập trung vào ba kỹ thuật phát hiện lỗi thường gặp: bit chẵn lẻ (*parity bit*), tổng kiểm tra (*checksum*) và mã kiểm tra dư vòng (*cyclic redundancy check*, CRC). Các kỹ thuật này thêm thông tin dư vào dữ liệu để bên nhận có thể kiểm tra tính nhất quán của chuỗi bit.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao dữ liệu cần thông tin dư để phát hiện lỗi.
- Tạo và kiểm tra bit chẵn lẻ chẵn hoặc lẻ.
- Mô tả cách tính checksum bù một trên các từ 16 bit.
- Giải thích phép chia đa thức nhị phân trong CRC và tính một ví dụ đơn giản.
- So sánh khả năng phát hiện lỗi, chi phí và giới hạn của parity, checksum và CRC.
- Chọn cơ chế phù hợp với một tình huống lưu trữ hoặc truyền dữ liệu, đồng thời phân biệt phát hiện lỗi với sửa lỗi và xác thực dữ liệu.

## 1. Phát hiện lỗi hoạt động như thế nào?

Giả sử bên gửi cần truyền một thông điệp gồm các bit \(m\). Thay vì gửi riêng thông điệp, bên gửi tính thêm một số bit dư \(r\), rồi tạo thành một chuỗi mã:

\[
c = \operatorname{encode}(m)
\]

Bên nhận tính lại thông tin kiểm tra từ chuỗi nhận được và so sánh với phần dư đi kèm. Nếu kết quả không thỏa quy tắc của mã, bên nhận biết rằng dữ liệu đã bị lỗi. Phần dư càng được thiết kế tốt thì tập lỗi có thể phát hiện càng rộng.

Có thể hình dung các chuỗi được tạo đúng theo quy tắc là những **từ mã hợp lệ**. Khi bit bị lật, chuỗi nhận được có thể rời khỏi tập từ mã hợp lệ và lỗi được phát hiện. Tuy nhiên, một mẫu lỗi khác có thể biến từ mã này thành một từ mã hợp lệ khác. Trong trường hợp đó, phép kiểm tra không nhận ra lỗi.

Vì vậy, phát hiện lỗi luôn phụ thuộc vào loại mã và dạng lỗi. Không có một mã phát hiện lỗi thông dụng nào bảo đảm nhận ra mọi thay đổi có thể xảy ra với dữ liệu.

Cần phân biệt ba mục tiêu:

- **Phát hiện lỗi:** xác định dữ liệu có dấu hiệu bị thay đổi.
- **Sửa lỗi:** xác định và khôi phục bit hoặc dữ liệu ban đầu, thường cần thêm thông tin dư.
- **Xác thực:** xác định dữ liệu có đến từ nguồn đáng tin cậy và có bị người khác cố ý sửa hay không.

Parity, checksum và CRC chủ yếu phục vụ mục tiêu thứ nhất. Một hệ thống có thể kết hợp chúng với truyền lại dữ liệu, mã sửa lỗi hoặc cơ chế mật mã tùy yêu cầu.

## 2. Bit chẵn lẻ (parity bit)

Parity là cách đơn giản để kiểm tra số lượng bit 1 trong một nhóm dữ liệu. Bên gửi thêm một bit gọi là **bit chẵn lẻ** sao cho tổng số bit 1 trong cả nhóm đạt tính chất đã chọn.

Có hai quy ước phổ biến:

- **Chẵn (even parity):** tổng số bit 1, tính cả bit parity, phải là số chẵn.
- **Lẻ (odd parity):** tổng số bit 1, tính cả bit parity, phải là số lẻ.

### Ví dụ tính parity

Cho dữ liệu:

\[
1011001
\]

Dữ liệu có bốn bit 1.

| Quy ước | Số bit 1 trong dữ liệu | Bit parity cần thêm | Chuỗi gửi đi |
|---|---:|---:|---|
| Chẵn | 4 | 0 | **10110010** |
| Lẻ | 4 | 1 | **10110011** |

Với parity chẵn, bên gửi thêm 0 vì số bit 1 đã là số chẵn. Với parity lẻ, bên gửi thêm 1 để tổng số bit 1 trở thành số lẻ.

Ở bên nhận, hệ thống đếm số bit 1 trong toàn bộ chuỗi. Nếu dùng parity chẵn mà tổng số bit 1 là lẻ, phép kiểm tra báo lỗi. Nếu dùng parity lẻ mà tổng số bit 1 là chẵn, phép kiểm tra cũng báo lỗi.

### Parity phát hiện được loại lỗi nào?

Một lần lật bit làm thay đổi tính chẵn lẻ của số bit 1. Vì vậy, parity một chiều phát hiện được mọi lỗi làm thay đổi **số lẻ bit**, chẳng hạn một, ba hoặc năm bit bị lật.

Nếu một số chẵn bit cùng bị lật, tính chẵn lẻ không thay đổi. Ví dụ, hai bit 0 cùng đổi thành 1 làm số bit 1 tăng thêm hai; hai bit 1 cùng đổi thành 0 làm số bit 1 giảm đi hai. Trong cả hai trường hợp, phép kiểm tra vẫn có thể chấp nhận chuỗi đã hỏng.

Parity cũng không cho biết bit nào bị lỗi. Nó chỉ cho biết quy tắc chẵn lẻ đã bị vi phạm.

### Parity hai chiều

Có thể tăng khả năng phát hiện bằng cách sắp xếp các bit thành bảng, rồi thêm parity cho từng hàng và từng cột. Nếu đúng một bit bị lật, hàng và cột chứa bit đó đều không đạt parity; giao điểm của chúng xác định vị trí bit lỗi.

Cách này có thể hỗ trợ sửa một lỗi bit đơn trong một khối dữ liệu, nhưng không giải quyết được mọi mẫu lỗi nhiều bit. Một số tổ hợp lỗi có thể làm các kiểm tra hàng và cột cùng cân bằng trở lại.

Parity phù hợp với các hệ thống đơn giản, nơi chi phí phần cứng và số bit dư cần rất thấp. Nó không đủ mạnh để làm cơ chế bảo vệ duy nhất cho dữ liệu quan trọng.

## 3. Checksum (tổng kiểm tra)

Checksum là một giá trị được tính từ nội dung dữ liệu. Bên gửi chia dữ liệu thành các phần có kích thước xác định, kết hợp các phần đó theo một phép toán rồi gửi kết quả cùng dữ liệu. Bên nhận thực hiện lại phép tính để kiểm tra.

Có nhiều thuật toán checksum. Một dạng quen thuộc trong các giao thức mạng là **Internet checksum**, sử dụng phép cộng bù một trên các từ 16 bit.

### Cách tính Internet checksum

Quy trình cơ bản:

1. Chia dữ liệu thành các từ 16 bit. Nếu số byte lẻ, thuật toán đệm thêm một byte 0 ở cuối để đủ từ.
2. Cộng các từ bằng phép cộng bù một (*one's-complement addition*).
3. Nếu phép cộng sinh ra bit nhớ vượt quá 16 bit, cộng bit nhớ đó vòng lại vào 16 bit thấp.
4. Đảo tất cả bit của tổng cuối cùng để tạo checksum.

Ví dụ, giả sử ba từ dữ liệu là:

- **0x1234**
- **0x5678**
- **0x9ABC**

Cộng theo số học thông thường:

\[
0x1234 + 0x5678 + 0x9ABC = 0x10368
\]

Kết quả có bit nhớ vượt quá 16 bit. Ta cộng bit nhớ 1 trở lại phần 16 bit thấp:

\[
0x0368 + 0x0001 = 0x0369
\]

Đảo tất cả bit của **0x0369** trong phạm vi 16 bit:

\[
\operatorname{checksum} = 0xFC96
\]

Bên gửi đặt checksum này vào trường tương ứng của gói dữ liệu. Theo cách kiểm tra bù một thường dùng, bên nhận cộng các từ dữ liệu cùng checksum; kết quả hợp lệ là **0xFFFF**. Nếu kết quả khác giá trị mong đợi, gói dữ liệu bị xem là có lỗi.

### Checksum có ưu điểm và giới hạn gì?

Checksum thường dễ triển khai bằng phép cộng số nguyên, có chi phí tính toán thấp và tạo ra giá trị kiểm tra gọn. Nó hữu ích trong các giao thức cần kiểm tra lỗi với chi phí vừa phải.

Tuy nhiên, checksum có thể bỏ sót những thay đổi bù trừ nhau. Chẳng hạn, nếu một phần dữ liệu tăng và phần khác giảm theo cách giữ nguyên tổng kiểm tra, checksum có thể không đổi. Với Internet checksum, việc hoán đổi thứ tự các từ 16 bit cũng không làm thay đổi tổng vì phép cộng có tính giao hoán. Đây là một lý do checksum không thể thay thế CRC trong mọi môi trường.

Checksum cũng không chứng minh dữ liệu là xác thực. Người cố ý sửa dữ liệu có thể tính lại checksum mới nếu họ biết thuật toán và không có khóa bí mật bảo vệ.

## 4. CRC (mã kiểm tra dư vòng)

CRC là kỹ thuật phát hiện lỗi mạnh và phổ biến trong truyền thông, mạng và lưu trữ. Thay vì cộng các khối dữ liệu như checksum, CRC xem chuỗi bit như các hệ số của một đa thức nhị phân và thực hiện phép chia đa thức trên trường \(GF(2)\).

Trong phép toán \(GF(2)\):

- Cộng và trừ đều tương đương phép XOR.
- Không có bit nhớ khi cộng.
- Phép nhân và chia đa thức được thực hiện theo quy tắc nhị phân.

Một CRC được xác định bởi **đa thức sinh** (*generator polynomial*) \(G(x)\). Nếu đa thức sinh có bậc \(r\), CRC tạo ra \(r\) bit dư.

### Quy trình tạo CRC

Giả sử dữ liệu có chuỗi bit \(D\), đa thức sinh có bậc \(r\):

1. Nối thêm \(r\) bit 0 vào cuối \(D\).
2. Chia chuỗi mới cho đa thức sinh bằng phép chia nhị phân modulo 2.
3. Lấy phần dư \(R\), có tối đa \(r\) bit.
4. Thay các bit 0 vừa nối bằng phần dư \(R\). Chuỗi kết quả là dữ liệu kèm CRC.

Bên nhận chia toàn bộ chuỗi nhận được cho cùng đa thức sinh. Nếu phần dư bằng 0, chuỗi vượt qua phép kiểm tra CRC. Phần dư khác 0 cho biết đã phát hiện lỗi.

### Ví dụ CRC với chuỗi bit ngắn

Cho dữ liệu **1101** và đa thức sinh **1011**. Đa thức sinh có bốn bit nên có bậc 3; vì vậy CRC dài 3 bit.

Nối ba bit 0 vào dữ liệu:

\[
1101 \rightarrow 1101000
\]

Chia **1101000** cho **1011** bằng phép XOR từng bước, phần dư thu được là **001**. Bên gửi tạo chuỗi:

\[
\text{Chuỗi gửi} = 1101\,001 = 1101001
\]

Bên nhận chia **1101001** cho **1011**. Phần dư bằng **000**, nên chuỗi vượt qua phép kiểm tra trong ví dụ này.

Phần dư bằng 0 chỉ có nghĩa là không phát hiện được lỗi theo đa thức đã chọn. Nó không chứng minh chắc chắn rằng dữ liệu chưa từng bị thay đổi.

### CRC phát hiện lỗi tốt hơn như thế nào?

Khả năng phát hiện chính xác phụ thuộc vào đa thức sinh và độ dài khung dữ liệu. Với đa thức sinh có bậc \(r\) và hệ số tự do bằng 1, CRC phát hiện mọi lỗi dạng một cụm (*burst error*) có độ dài không vượt quá \(r\) bit. Các đa thức CRC được chọn cẩn thận còn có những tính chất phát hiện lỗi nhiều bit khác.

Với các mẫu lỗi dài hơn và phân bố ngẫu nhiên, xác suất một lỗi không bị phát hiện thường được ước lượng xấp xỉ \(2^{-r}\). Đây là ước lượng theo giả định về mẫu lỗi, không phải bảo đảm rằng mọi lỗi dài hơn đều có xác suất lọt qua như nhau.

Ví dụ, CRC-32 tạo 32 bit dư. Trong mô hình lỗi ngẫu nhiên thường dùng, xác suất một lỗi ngẫu nhiên lọt qua xấp xỉ \(1/2^{32}\). CRC-32 được dùng trong nhiều định dạng khung và tệp, trong đó có Ethernet. Các biến thể CRC khác nhau sử dụng đa thức, cách khởi tạo và quy tắc xử lý bit khác nhau; hai bên phải thống nhất cùng một biến thể để kiểm tra đúng.

CRC phù hợp khi cần phát hiện lỗi truyền theo cụm với độ tin cậy cao và chi phí tính toán thấp. Nhiều bộ điều khiển mạng và thiết bị lưu trữ có thể tính CRC bằng phần cứng.

## 5. So sánh parity, checksum và CRC

| Tiêu chí | Bit chẵn lẻ | Checksum | CRC |
|---|---|---|---|
| Thông tin dư | Thường 1 bit cho mỗi nhóm | Một giá trị tổng kiểm tra, thường 16 bit trong Internet checksum | Phần dư có độ dài bằng bậc đa thức, thường 8, 16 hoặc 32 bit |
| Phép tính | Đếm số bit 1 hoặc XOR | Cộng các từ dữ liệu, thường dùng phép cộng bù một | Chia đa thức nhị phân bằng XOR |
| Khả năng phát hiện | Phát hiện mọi số lẻ bit bị lật trong nhóm | Phát hiện nhiều lỗi nhưng có thể bỏ sót thay đổi bù trừ | Phát hiện tốt nhiều lỗi bit và lỗi theo cụm; tính chất phụ thuộc đa thức |
| Chi phí | Rất thấp | Thấp | Thấp đến vừa; có thể tăng tốc bằng phần cứng |
| Ví dụ sử dụng | Liên kết nối tiếp và kiểm tra đơn giản | Một số trường kiểm tra trong giao thức mạng | Ethernet, nhiều định dạng lưu trữ và truyền dữ liệu |
| Giới hạn chính | Bỏ sót mọi mẫu lật một số chẵn bit | Có thể có các thay đổi giữ nguyên tổng | Có thể bỏ sót mẫu lỗi chia hết cho đa thức sinh; không xác thực nguồn |

Không nên chỉ nhìn vào số bit dư để kết luận một cơ chế tốt hơn. Khả năng phát hiện còn phụ thuộc cấu trúc mã, độ dài dữ liệu, loại lỗi thường gặp và cách triển khai. Một CRC ngắn được chọn phù hợp có thể hiệu quả hơn một checksum dài hơn đối với một số dạng lỗi cụ thể.

## 6. Giới hạn chung của các kỹ thuật phát hiện lỗi

### Một số lỗi vẫn có thể tạo ra chuỗi hợp lệ

Mỗi mã phát hiện lỗi chỉ kiểm tra một tập quy tắc. Nếu dữ liệu bị thay đổi thành một chuỗi khác vẫn thỏa quy tắc, phép kiểm tra sẽ chấp nhận. Đây là giới hạn nền tảng của phát hiện lỗi, không phải lỗi triển khai riêng của một thuật toán.

Trong lý thuyết mã, khoảng cách Hamming tối thiểu \(d_{\min}\) giữa các từ mã hợp lệ mô tả một phần khả năng phát hiện và sửa lỗi. Một mã có thể phát hiện mọi lỗi có số bit lật nhỏ hơn \(d_{\min}\); để sửa lỗi duy nhất, số bit lỗi phải nhỏ hơn một nửa khoảng cách tối thiểu. Parity một bit có khoảng cách tối thiểu bằng 2, nên phát hiện được một bit lật nhưng không sửa được vị trí bit lỗi.

### Phát hiện lỗi không đồng nghĩa với khôi phục dữ liệu

Khi checksum hoặc CRC báo lỗi, bên nhận thường biết rằng cần loại bỏ hoặc xử lý lại dữ liệu, nhưng không biết giá trị đúng ban đầu. Một hệ thống có thể yêu cầu truyền lại gói tin, đọc lại khối lưu trữ hoặc chuyển sang bản sao dự phòng.

Nếu yêu cầu phải khôi phục dữ liệu mà không cần truyền lại, hệ thống cần mã sửa lỗi tiến (*forward error correction*, FEC), chẳng hạn mã Hamming, Reed–Solomon hoặc các mã LDPC trong những ứng dụng phù hợp. Các mã này thêm đủ thông tin dư để suy ra dữ liệu ban đầu trong một phạm vi lỗi xác định.

### CRC và checksum không chống được sửa đổi có chủ ý

CRC và checksum được thiết kế chủ yếu để phát hiện lỗi ngẫu nhiên. Chúng không phải cơ chế bảo mật: người có thể thay đổi dữ liệu cũng có thể tính lại giá trị kiểm tra tương ứng.

Khi cần phát hiện sửa đổi có chủ ý hoặc xác minh nguồn gửi, hệ thống cần cơ chế mật mã có khóa, chẳng hạn mã xác thực thông điệp (MAC/HMAC), hoặc chế độ mã hóa có xác thực (AEAD). Chữ ký số có thể được dùng khi cần kiểm tra chữ ký gắn với khóa công khai. Không nên dùng CRC thay cho các cơ chế này.

### Phạm vi kiểm tra phải được xác định rõ

Một giá trị kiểm tra chỉ bảo vệ phần dữ liệu được đưa vào phép tính. Nếu một trường quan trọng bị bỏ khỏi phạm vi kiểm tra, lỗi tại trường đó có thể không được phát hiện. Tương tự, hai đầu kết nối phải thống nhất ranh giới khung, thứ tự bit, cách đệm, đa thức sinh và các tham số thuật toán.

## 7. Chọn kỹ thuật trong thực tế

Có thể dùng các nguyên tắc sau để lựa chọn:

- Dùng parity khi chỉ cần một kiểm tra rất rẻ cho nhóm bit nhỏ và hệ thống chấp nhận giới hạn phát hiện của nó.
- Dùng checksum khi cần phép kiểm tra đơn giản, dễ tính trên các từ dữ liệu và mức bảo vệ phù hợp với giao thức.
- Dùng CRC khi cần phát hiện lỗi truyền theo cụm tốt hơn, đặc biệt ở tầng liên kết dữ liệu hoặc trong định dạng lưu trữ.
- Dùng mã sửa lỗi khi hệ thống cần khôi phục dữ liệu ngay cả khi một số bit bị hỏng.
- Dùng MAC, HMAC hoặc AEAD khi cần bảo vệ tính toàn vẹn trước đối thủ có thể chủ động sửa dữ liệu.

Trong một luồng truyền dữ liệu thông thường, bên gửi tạo khung và tính giá trị kiểm tra; bên nhận kiểm tra khung trước khi chuyển dữ liệu lên tầng tiếp theo. Nếu kiểm tra thất bại, bên nhận có thể loại bỏ khung hoặc yêu cầu truyền lại tùy giao thức. Với dữ liệu lưu trữ, hệ thống có thể kiểm tra khi ghi, khi đọc hoặc cả hai, rồi thử đọc lại hay phục hồi từ bản sao khác nếu phát hiện lỗi.

Một hệ thống đáng tin cậy thường kết hợp nhiều lớp kiểm tra. CRC ở tầng liên kết có thể phát hiện lỗi trên một chặng truyền, còn checksum ở tầng giao vận có thể kiểm tra dữ liệu ở phạm vi rộng hơn. Mỗi lớp bảo vệ một phạm vi khác nhau; việc vượt qua một phép kiểm tra không thay thế mọi kiểm tra còn lại.

## 8. Tự kiểm tra kiến thức

1. Một chuỗi dữ liệu có 5 bit 1. Với parity chẵn, cần thêm bit nào? Nếu hai bit dữ liệu cùng bị lật, parity một chiều có chắc chắn phát hiện được không?
2. Trong Internet checksum, vì sao bit nhớ vượt quá 16 bit được cộng vòng trở lại phần thấp?
3. Với CRC có đa thức sinh bậc 8, phần dư CRC có độ dài bao nhiêu bit?
4. Vì sao một gói tin vượt qua CRC vẫn có thể đã bị sửa đổi có chủ ý?
5. Một hệ thống cần khôi phục dữ liệu khi có lỗi mà không thể yêu cầu truyền lại. Hệ thống cần cơ chế phát hiện lỗi hay mã sửa lỗi?

**Gợi ý trả lời:** Câu 1: thêm 1; hai bit lật có thể không bị phát hiện vì tính chẵn lẻ không đổi. Câu 2: đó là quy tắc cộng bù một của Internet checksum. Câu 3: 8 bit. Câu 4: CRC không dùng khóa bí mật, nên người sửa dữ liệu có thể tính lại CRC. Câu 5: cần mã sửa lỗi, chẳng hạn một dạng FEC phù hợp với mô hình lỗi.


