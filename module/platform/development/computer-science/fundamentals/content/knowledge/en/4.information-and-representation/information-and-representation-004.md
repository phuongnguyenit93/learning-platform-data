# Hệ nhị phân, thập lục phân và chuyển đổi giữa các cơ số

> **Chương:** Thông tin và biểu diễn  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; liên hệ cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi mở một tệp bằng trình xem mã thập lục phân, bạn có thể thấy dãy **4D 5A 90 00**. Khi đọc tài liệu mạng, bạn gặp **11000000** hoặc **0xC0**. Cả hai cách viết đều có thể chỉ cùng một giá trị: **192** trong hệ thập phân. Khác biệt nằm ở **cơ số dùng để biểu diễn**, không nhất thiết nằm ở lượng thông tin được biểu diễn.

Máy tính lưu trữ và xử lý trạng thái bằng các bit. Hệ nhị phân giúp ta hiểu cấu trúc bit; hệ thập lục phân rút gọn các chuỗi bit dài thành ký hiệu dễ đọc; hệ thập phân giúp con người diễn giải các giá trị quen thuộc. Hiểu cách chuyển đổi giữa chúng là nền tảng để đọc dữ liệu, phân tích thuật toán, thao tác bit, kiểm tra bộ nhớ, gói tin và định dạng tệp.

Sau bài này, bạn sẽ:

1. Giải thích cơ số, chữ số, giá trị theo vị trí và sự khác nhau giữa **giá trị số** với **cách viết số**.
2. Chuyển đổi chính xác giữa hệ nhị phân (cơ số 2), thập phân (cơ số 10) và thập lục phân (cơ số 16).
3. Đổi trực tiếp giữa nhị phân và thập lục phân bằng cách nhóm **4 bit**.
4. Biểu diễn được phần nguyên, phần phân số hữu hạn và nhận diện phân số không có biểu diễn nhị phân hữu hạn.
5. Phân biệt số không dấu, số có dấu theo bù hai, độ rộng bit, tràn số và thứ tự byte.
6. Áp dụng kiến thức để đọc mã màu, byte văn bản, địa chỉ mạng, cờ trạng thái và giá trị trong chương trình.

## 1. Cơ số là gì? Cùng một giá trị, nhiều cách viết

**Cơ số** (*base* hoặc *radix*) là số lượng ký hiệu chữ số khác nhau được dùng trong một hệ đếm theo vị trí. Trong hệ cơ số **b**, các chữ số hợp lệ có giá trị từ **0** đến **b − 1**. Mỗi vị trí mang trọng số là một lũy thừa của **b**.

| Hệ đếm | Cơ số | Ký hiệu chữ số | Ví dụ biểu diễn giá trị mười |
|---|---:|---|---|
| Nhị phân | 2 | 0, 1 | **1010₂** |
| Bát phân | 8 | 0–7 | **12₈** |
| Thập phân | 10 | 0–9 | **10₁₀** |
| Thập lục phân (*hexadecimal*) | 16 | 0–9, A, B, C, D, E, F | **A₁₆** |

Khi không có chỉ dẫn đặc biệt, ta thường hiểu số **10** trong văn bản thông thường là **10₁₀**. Nhưng:

- **10₂ = 2₁₀**.
- **10₁₀ = 10₁₀**.
- **10₁₆ = 16₁₀**.

Các chuỗi ký hiệu giống nhau không nhất thiết chỉ cùng một số. Vì vậy, trong bài học và tài liệu kỹ thuật, hãy ghi rõ cơ số khi có nguy cơ nhầm lẫn.

### 1.1. Công thức giá trị theo vị trí

Với số nguyên có các chữ số \(d_k d_{k-1}\dots d_1 d_0\) trong cơ số \(b\):

\[
(d_k d_{k-1}\dots d_0)_b
=\sum_{i=0}^{k}d_i b^i,
\qquad 0\leq d_i < b.
\]

Vị trí được đếm **từ phải qua trái, bắt đầu ở 0**. Ví dụ quen thuộc trong hệ thập phân:

\[
472_{10}=4\times10^2+7\times10^1+2\times10^0.
\]

Trong hệ nhị phân, chỉ cần thay cơ số 10 thành cơ số 2:

\[
101101_2=1\times2^5+0\times2^4+1\times2^3+
1\times2^2+0\times2^1+1\times2^0=45_{10}.
\]

Trong hệ thập lục phân, chữ số **A** có giá trị 10, **B** là 11, …, **F** là 15. Ví dụ:

\[
2D_{16}=2\times16^1+13\times16^0=45_{10}.
\]

Do đó:

\[
\boxed{45_{10}=101101_2=2D_{16}}
\]

Đây là **ba biểu diễn của cùng một số nguyên**; khi chuyển cơ số, ta đổi **ký hiệu**, không đổi **giá trị**.

### 1.2. Ký pháp thường dùng trong lập trình

| Cách ghi | Ý nghĩa | Ví dụ cho số 45 |
|---|---|---|
| Chỉ số cơ số trong toán học | Ghi cơ số ở góc dưới | **101101₂**, **2D₁₆** |
| Tiền tố **0b** | Hằng số nhị phân trong nhiều ngôn ngữ, bao gồm Python | **0b101101** |
| Tiền tố **0x** | Hằng số thập lục phân trong nhiều ngôn ngữ | **0x2D** |
| Không tiền tố | Thông thường là thập phân trong Python | **45** |

Các tiền tố này là **quy ước cú pháp** khi con người viết mã nguồn; chúng không phải bit bổ sung được lưu trong giá trị số. Trong ngôn ngữ hoặc định dạng khác có thể có ký pháp khác, nên cần theo đúng đặc tả đang sử dụng.

## 2. Hệ nhị phân: hiểu giá trị của từng bit

**Bit** (*binary digit*) chỉ nhận giá trị 0 hoặc 1. Một chuỗi gồm 8 bit thường được gọi là **một byte** trong hệ thống máy tính hiện đại. Khi viết một byte theo thứ tự thông dụng, bit bên trái có trọng số cao nhất (**MSB**, *most significant bit*), bit bên phải có trọng số thấp nhất (**LSB**, *least significant bit*).

Ví dụ byte **00101101₂**:

| Vị trí bit (từ phải) | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Trọng số | 128 | 64 | 32 | 16 | 8 | 4 | 2 | 1 |
| Giá trị bit | 0 | 0 | 1 | 0 | 1 | 1 | 0 | 1 |

Tổng các trọng số có bit bằng 1 là **32 + 8 + 4 + 1 = 45**.

Một byte chứa \(2^8=256\) **mẫu bit** khác nhau. Nếu diễn giải như số nguyên **không dấu**, các mẫu bit này biểu diễn giá trị từ **0 đến 255**. Nếu dùng quy ước có dấu, cùng tám bit có thể mang giá trị khác; ta sẽ làm rõ ở mục 7.

### 2.1. Lũy thừa của 2 nên nhớ

| Lũy thừa | Giá trị thập phân | Công dụng |
|---|---:|---|
| \(2^0\) | 1 | Bit 0 |
| \(2^1\) | 2 | Bit 1 |
| \(2^2\) | 4 | Bit 2 |
| \(2^3\) | 8 | Bit 3 |
| \(2^4\) | 16 | Một chữ số hex tương ứng 4 bit |
| \(2^5\) | 32 | Bit 5 |
| \(2^6\) | 64 | Bit 6 |
| \(2^7\) | 128 | Bit 7 trong một byte |
| \(2^8\) | 256 | Số mẫu bit có thể có của 1 byte |
| \(2^{10}\) | 1.024 | Cơ sở của các đơn vị nhị phân như KiB |
| \(2^{16}\) | 65.536 | Số mẫu bit của 16 bit |

Độ rộng bit quan trọng vì **giới hạn số lượng giá trị** có thể mã hóa. Với **n bit không dấu**, miền giá trị là \(0\) đến \(2^n-1\). Đặc tả của chương trình phải cho biết n là bao nhiêu nếu cần hiểu tràn số hoặc thao tác ở mức bit.

## 3. Hệ thập lục phân: vì sao 4 bit thành 1 chữ số hex?

Vì \(16=2^4\), mỗi chữ số hex có thể biểu diễn **chính xác một nhóm 4 bit** (một *nibble*). Hai chữ số hex biểu diễn **8 bit**, tức **một byte**. Sự tương ứng này khiến hex phù hợp để đọc địa chỉ, byte trong bộ nhớ, dữ liệu mạng và mã màu.

| Thập phân | Nhị phân 4 bit | Hex | Thập phân | Nhị phân 4 bit | Hex |
|---:|:---:|:---:|---:|:---:|:---:|
| 0 | 0000 | 0 | 8 | 1000 | 8 |
| 1 | 0001 | 1 | 9 | 1001 | 9 |
| 2 | 0010 | 2 | 10 | 1010 | A |
| 3 | 0011 | 3 | 11 | 1011 | B |
| 4 | 0100 | 4 | 12 | 1100 | C |
| 5 | 0101 | 5 | 13 | 1101 | D |
| 6 | 0110 | 6 | 14 | 1110 | E |
| 7 | 0111 | 7 | 15 | 1111 | F |

**A–F không phải sáu ký tự “đặc biệt” mang thêm ý nghĩa số học**: chúng đơn thuần là chữ số có giá trị 10 đến 15. Hex thường được viết bằng chữ hoa hoặc chữ thường, chẳng hạn **0x2D** và **0x2d** biểu diễn cùng một giá trị.

Ví dụ:

~~~text
Nhị phân: 0010 1101
             2    D
Hex:            2D
Thập phân:      45
~~~

**Hex không phải một phương pháp nén dữ liệu.** Nó là cách viết ngắn hơn của cùng các bit: 8 bit được trình bày bằng 2 chữ số hex. Số lượng bit thông tin vẫn không đổi; khi lưu chuỗi văn bản “2D” trong tệp văn bản, số byte lưu **các ký tự** có thể khác với một byte có giá trị **0x2D**.

## 4. Đổi nhị phân sang thập phân: cộng trọng số các bit 1

**Quy trình:**

1. Đánh số vị trí bit từ phải sang trái, bắt đầu bằng 0.
2. Với mỗi vị trí có bit bằng 1, lấy \(2^{\text{vị trí}}\).
3. Cộng các trọng số đó để được giá trị thập phân.

Ví dụ: đổi **11001010₂** sang thập phân.

\[
11001010_2
=1\times128+1\times64+0\times32+0\times16+
1\times8+0\times4+1\times2+0\times1
=202_{10}.
\]

**Kiểm tra nhanh:** bit ngoài cùng bên phải bằng 0 nên số này là **số chẵn**; tổng 202 quả thực chẵn. Bit cao nhất bằng 1 của chuỗi 8 bit nghĩa là giá trị không dấu ít nhất bằng 128; 202 phù hợp.

### 4.1. Cách tính cuốn chiếu (Horner)

Ta cũng có thể đọc các chữ số **từ trái sang phải**, mỗi bước nhân tổng hiện tại với cơ số rồi cộng chữ số mới:

~~~text
Các bit: 1 1 0 0 1 0 1 0
Khởi đầu: 0
→ 0×2+1 = 1
→ 1×2+1 = 3
→ 3×2+0 = 6
→ 6×2+0 = 12
→ 12×2+1 = 25
→ 25×2+0 = 50
→ 50×2+1 = 101
→ 101×2+0 = 202
~~~

Nguyên tắc “**nhân cơ số, cộng chữ số kế tiếp**” hoạt động với mọi hệ đếm theo vị trí; khi đọc số hex chỉ cần nhân **16** thay vì **2**.

## 5. Đổi thập phân sang nhị phân: chia liên tiếp cho 2

Với **số nguyên không âm**, ta chia lấy phần nguyên liên tiếp cho 2 và ghi lại **số dư**. Dư chỉ có thể là 0 hoặc 1. Đọc các số dư **từ dưới lên** để được chữ số nhị phân từ trái sang phải.

Ví dụ đổi **45₁₀**:

| Giá trị đang xét | Thương nguyên khi chia 2 | Số dư |
|---:|---:|:---:|
| 45 | 22 | 1 |
| 22 | 11 | 0 |
| 11 | 5 | 1 |
| 5 | 2 | 1 |
| 2 | 1 | 0 |
| 1 | 0 | 1 |

Số dư theo thứ tự từ cuối về đầu là **1 0 1 1 0 1**, vì thế:

\[
45_{10}=101101_2.
\]

Nếu cần **đúng 8 bit**, thêm các số 0 ở đầu để có **00101101₂**. Việc thêm số 0 ở đầu **không đổi giá trị số nguyên**, nhưng có thể rất quan trọng khi biểu diễn byte hoặc giao thức yêu cầu độ dài cố định.

### 5.1. Vì sao thuật toán chia lấy dư đúng?

Với số nguyên không âm \(n\), phép chia có dư cho 2 luôn có dạng:

\[
n=2q+r,\qquad r\in\{0,1\}.
\]

Số dư **r** chính là bit thấp nhất của \(n\). Phần thương **q** chứa các bit cao hơn và tiếp tục được phân tích bằng cách chia cho 2. Lặp đến khi thương bằng 0 sẽ thu được toàn bộ các bit, theo thứ tự từ thấp lên cao.

**Trường hợp đặc biệt:** nếu đầu vào là **0**, kết quả phải viết là **0₂**. Không được trả về chuỗi rỗng chỉ vì vòng lặp chia không chạy lần nào.

### 5.2. Tự kiểm tra bằng chuyển đổi ngược

Sau khi tìm được **101101₂**, tính \(32+8+4+1=45\). Việc đổi lại là cách phát hiện nhiều lỗi thường gặp như:

- Đọc số dư từ **trên xuống** thành 101101 tình cờ đúng với một số có tính đối xứng nhưng sai nói chung.
- Quên một số dư 0 ở giữa.
- Bắt đầu trọng số từ \(2^1\) thay vì \(2^0\).
- Nhầm số bit cố định với giá trị số, ví dụ cho rằng **00101101₂** khác giá trị **101101₂**.

## 6. Đổi giữa hệ thập phân và thập lục phân

### 6.1. Hex → thập phân: nhân lũy thừa của 16

Đổi **3AF₁₆** sang thập phân. Thay A bằng 10, F bằng 15:

\[
3AF_{16}=3\times16^2+10\times16^1+15\times16^0
=768+160+15=943_{10}.
\]

Có thể tính cuốn chiếu: \(3\rightarrow3\times16+10=58\rightarrow58\times16+15=943\).

### 6.2. Thập phân → hex: chia liên tiếp cho 16

Đổi **943₁₀**:

| Giá trị đang xét | Thương nguyên khi chia 16 | Số dư thập phân | Chữ số hex |
|---:|---:|---:|:---:|
| 943 | 58 | 15 | F |
| 58 | 3 | 10 | A |
| 3 | 0 | 3 | 3 |

Đọc chữ số hex từ cuối lên đầu: **3AF₁₆**.

Kỹ thuật này giống đổi sang nhị phân, chỉ khác cơ số chia và tập chữ số dư. Nếu số dư là 10, 11, 12, 13, 14 hoặc 15, ta ghi tương ứng **A, B, C, D, E, F**.

**Ví dụ đối chiếu nhanh:**

| Thập phân | Nhị phân | Hex |
|---:|---|---|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 10 | 1010 | A |
| 15 | 1111 | F |
| 16 | 10000 | 10 |
| 31 | 11111 | 1F |
| 45 | 101101 | 2D |
| 127 | 1111111 | 7F |
| 128 | 10000000 | 80 |
| 255 | 11111111 | FF |
| 256 | 100000000 | 100 |
| 943 | 1110101111 | 3AF |

Với **943₁₀**, kiểm tra nhị phân ở bảng: **1110101111₂** có nhóm bốn từ phải thành **0011 1010 1111₂**, đúng **3AF₁₆**.

## 7. Đổi trực tiếp nhị phân ↔ thập lục phân: nhóm 4 bit

Do \(16=2^4\), ta không cần qua hệ thập phân khi đổi **nhị phân ↔ hex**.

### 7.1. Nhị phân → hex

1. Từ **bên phải** của **phần nguyên**, chia bit thành các nhóm 4.
2. Nếu nhóm ngoài cùng bên trái chưa đủ 4 bit, thêm **số 0 bên trái**.
3. Đổi từng nhóm theo bảng nibble ở mục 3.

Ví dụ đổi **1101011011₂**:

~~~text
Bit ban đầu:      1101011011
Nhóm từ phải:   11 0101 1011
Thêm 0 bên trái: 0011 0101 1011
Hex tương ứng:     3    5    B

1101011011₂ = 35B₁₆ = 859₁₀
~~~

Không được nhóm từ trái sang phải trên phần nguyên rồi tùy tiện thêm 0 vào cuối; thêm 0 bên phải **làm thay đổi giá trị số nguyên**. Ví dụ **101₂** là 5, còn **1010₂** là 10.

### 7.2. Hex → nhị phân

Thay từng chữ số hex bằng đúng **4 bit**, sau đó ghép theo thứ tự ban đầu:

~~~text
Hex:          3    A    F
Nhị phân:    0011 1010 1111

3AF₁₆ = 001110101111₂ = 943₁₀
~~~

Các số 0 bên trái có thể bỏ đi khi chỉ quan tâm **giá trị số nguyên**: **001110101111₂ = 1110101111₂**. Nhưng nếu dữ liệu được định nghĩa là **12 bit**, không nên xóa các bit đệm khi trình bày cấu trúc trường dữ liệu.

### 7.3. Số 0 ở đầu: bằng nhau về giá trị, có thể khác về biểu diễn

| Cách viết | Giá trị không dấu | Điều cần lưu ý |
|---|---:|---|
| **1111₂** | 15 | Chỉ cần 4 bit để biểu diễn |
| **00001111₂** | 15 | Mẫu bit dài 8 bit |
| **F₁₆** | 15 | Một chữ số hex |
| **0F₁₆** | 15 | Hai chữ số hex, thường dùng để hiển thị một byte |

Khi đọc bản ghi nhị phân, số chữ số có thể mã hóa **độ rộng trường dữ liệu**; khi tính toán số học thuần túy, số 0 ở đầu không ảnh hưởng kết quả.

## 8. Chuyển đổi tổng quát giữa các cơ số

Các phép đổi trên là hai trường hợp của một thuật toán tổng quát:

- **Từ cơ số b về thập phân:** cộng chữ số nhân lũy thừa \(b^i\), hoặc dùng cách Horner: **tổng = tổng × b + chữ số**.
- **Từ thập phân sang cơ số b:** chia liên tiếp cho **b**, lấy các số dư từ dưới lên, rồi thay mỗi số dư bằng chữ số tương ứng.

Ví dụ số **100₁₀**:

| Cơ số | Cách viết | Kiểm tra |
|---|---|---|
| 2 | **1100100₂** | 64 + 32 + 4 = 100 |
| 8 | **144₈** | 1 × 64 + 4 × 8 + 4 = 100 |
| 10 | **100₁₀** | 100 |
| 16 | **64₁₆** | 6 × 16 + 4 = 100 |

Muốn đổi từ cơ số không phải 10 sang một cơ số khác, có thể **quy về giá trị thập phân để kiểm tra**, hoặc dùng nhóm bit khi hai cơ số đều là lũy thừa của 2. Với nhị phân ↔ hex, nhóm 4 bit thường nhanh và ít sai hơn.

### 8.1. Khi nào cần chú ý độ phức tạp?

Nếu n là số nguyên dương, số chữ số của nó trong cơ số b xấp xỉ **\(\lfloor\log_b n\rfloor+1\)**. Do đó, cách chia lấy dư có số **vòng lặp** tỷ lệ với số chữ số của kết quả. Nhận xét này **chưa đồng nghĩa** với chi phí thời gian chính xác của một phép đổi cơ số trên số nguyên tùy ý lớn: phép chia và nhân với số nguyên lớn có thể tốn nhiều công hơn phép toán trên số nguyên có độ rộng cố định.

Trong bối cảnh thuật toán cơ bản, điều cần nhớ là: **số chữ số và số vòng lặp phụ thuộc vào cơ số**, còn thời gian thực chạy phụ thuộc thêm vào cách biểu diễn số và chi phí phép toán của ngôn ngữ/môi trường.

## 9. Phần phân số: các vị trí sau dấu phân cách

Hệ đếm theo vị trí còn dùng được cho **phần phân số**. Các vị trí bên phải dấu phân cách có trọng số \(b^{-1}, b^{-2}, b^{-3}, \dots\):

\[
(d_k\dots d_0.d_{-1}d_{-2}\dots)_b
=\sum_{i=0}^{k}d_i b^i+\sum_{j=1}^{\infty}d_{-j}b^{-j}.
\]

Ví dụ:

\[
10.101_2=1\times2^1+0\times2^0+
1\times2^{-1}+0\times2^{-2}+1\times2^{-3}
=2+\tfrac12+\tfrac18=2.625_{10}.
\]

**Dấu chấm trong biểu thức này là dấu phân cách phần nguyên/phần phân số** theo ký pháp toán học, không phải dấu phân cách hàng nghìn. Trong văn bản tiếng Việt, ta cũng có thể viết giá trị thập phân là **2,625** nếu ngữ cảnh không gây nhầm.

### 9.1. Đổi phần phân số thập phân sang nhị phân: nhân liên tiếp với 2

Để đổi **0.625₁₀**, nhân phần phân số với 2. Mỗi lần, phần nguyên của tích (0 hoặc 1) là **bit tiếp theo**, phần phân số còn lại dùng cho bước kế tiếp.

| Bước | Phần phân số × 2 | Bit lấy ra | Phần phân số còn lại |
|---:|---|:---:|---|
| 1 | 0.625 × 2 = 1.25 | 1 | 0.25 |
| 2 | 0.25 × 2 = 0.5 | 0 | 0.5 |
| 3 | 0.5 × 2 = 1.0 | 1 | 0 |

Suy ra **0.625₁₀ = 0.101₂**. Nếu đổi **10.625₁₀**, hãy đổi riêng phần nguyên **10₁₀ = 1010₂**, rồi ghép:

\[
10.625_{10}=1010.101_2=A.A_{16}.
\]

Với **phần nguyên**, ta nhóm bit từ phải sang trái và thêm 0 **bên trái** nếu cần. Với **phần phân số**, ta nhóm từ trái sang phải kể từ dấu phân cách và thêm 0 **bên phải của phần phân số** nếu cần:

~~~text
1010.101₂
1010 . 1010₂  (thêm số 0 cuối phần phân số)
   A .    A₁₆

A.A₁₆ = 10 + 10/16 = 10.625₁₀
~~~

### 9.2. Có những phân số thập phân không thể viết hữu hạn bằng nhị phân

**0.1₁₀** không có biểu diễn nhị phân hữu hạn:

\[
0.1_{10}=0.00011001100110011\dots_2.
\]

Các bit **0011** lặp lại mãi sau một đoạn đầu. Khi lưu số dưới dạng dấu phẩy động nhị phân với độ chính xác hữu hạn, máy tính phải chọn một **giá trị gần đúng**. Bởi vậy, phép tính với số thực dạng này có thể xuất hiện sai số làm tròn.

Nguyên tắc toán học: một phân số tối giản \(\frac{p}{q}\) có biểu diễn **hữu hạn** ở cơ số b khi và chỉ khi các thừa số nguyên tố của **q** đều là thừa số nguyên tố của **b**. Trong hệ nhị phân, mẫu số tối giản phải là **lũy thừa của 2**. Chẳng hạn **1/8** viết hữu hạn là **0.001₂**, còn **1/10** không thể viết hữu hạn.

Đây là một lý do phải phân biệt **giá trị toán học**, **cách biểu diễn lưu trữ** và **kết quả phép tính** khi học biểu diễn thông tin hoặc lập trình tài chính.

## 10. Số không dấu và số có dấu: cùng bit, khác cách diễn giải

Không thể đọc một mẫu bit bất kỳ thành số có dấu hay không dấu nếu chưa biết **quy tắc diễn giải**. Ví dụ byte **11111111₂ = FF₁₆**:

| Quy ước cho 8 bit | Giá trị của 11111111₂ |
|---|---:|
| Số nguyên không dấu (*unsigned*) | 255 |
| Số nguyên có dấu theo **bù hai** (*two's complement*) | −1 |

Các bit **không tự chứa nhãn “âm” hay “dương”**; ý nghĩa do kiểu dữ liệu/giao thức và quy tắc mã hóa xác định.

### 10.1. Bù hai (*two's complement*) cho n bit

Trong biểu diễn bù hai n bit, bit cao nhất góp trọng số **\(-2^{n-1}\)**; các bit còn lại góp trọng số dương \(2^i\). Vì vậy, miền của số nguyên có dấu n bit theo bù hai là:

\[
-2^{n-1}\leq x\leq2^{n-1}-1.
\]

Với 8 bit, miền là **−128 đến 127**. Muốn mã hóa **−13** trong 8 bit, có thể:

1. Viết **+13** thành **00001101₂**.
2. Đảo toàn bộ 8 bit thành **11110010₂**.
3. Cộng 1 được **11110011₂ = F3₁₆**.

Để giải mã **11110011₂** theo bù hai 8 bit, nhận thấy giá trị không dấu của nó là **243**. Vì bit dấu bằng 1, lấy **243 − 256 = −13**.

~~~text
 +13 (8 bit): 00001101   = 0x0D
Đảo các bit: 11110010
Cộng 1:       11110011   = 0xF3  → -13 (bù hai 8 bit)
~~~

Phải xác định **độ rộng bit trước khi đảo bit**. Viết **−13** như một số nguyên thông thường bằng ký hiệu **−1101₂** (dấu trừ trước độ lớn) **không đồng nghĩa** với mẫu bit bù hai **11110011₂** trong 8 bit.

### 10.2. Tràn số và kết quả phụ thuộc hợp đồng số học

Với số nguyên không dấu **8 bit** trong mô hình **cộng theo modulo 256**:

\[
250+10=260 \equiv 4 \pmod{256}.
\]

Khi chỉ giữ 8 bit thấp, kết quả là **00000100₂ = 0x04**. Nhưng **không phải mọi ngôn ngữ và mọi phép toán đều mặc định tràn theo cách này**. Một kiểu số có thể báo lỗi, nâng độ rộng hoặc tuân theo quy tắc khác. Cũng không nên suy ra hành vi tràn của số có dấu từ ví dụ không dấu khi chưa có đặc tả ngôn ngữ.

Để tránh lỗi, hãy tự hỏi: **độ rộng là bao nhiêu, có dấu hay không, và chính sách tràn/kiểm tra phạm vi là gì?**

### 10.3. Dấu, số 0 ở đầu và sign extension

Khi tăng độ rộng của một số bù hai âm, ta thường cần **mở rộng bit dấu** (*sign extension*). Ví dụ:

~~~text
-13 với 8 bit:   11110011₂
-13 với 16 bit:  11111111 11110011₂
~~~

Đây vẫn là **−13**, vì các bit 1 được thêm ở bên trái để giữ nguyên giá trị âm theo bù hai. Ngược lại, khi mở rộng số không dấu ta thường thêm **0** ở bên trái. Không nên trộn lẫn quy tắc mở rộng có dấu với việc thêm 0 để nhóm nibble trong chuyển đổi số nguyên không dấu.

## 11. Thực hành Python: đọc, chuyển đổi và định dạng cơ số

Trong Python 3, các hằng số **0b101101**, **45** và **0x2D** đều biểu diễn cùng một số nguyên:

~~~python
n = 45

print(0b101101 == 45 == 0x2D)  # True
print(bin(n))                   # 0b101101
print(hex(n))                   # 0x2d
print(format(n, "b"))           # 101101
print(format(n, "08b"))         # 00101101
print(format(n, "02X"))         # 2D
print(int("101101", 2))         # 45
print(int("2D", 16))            # 45
~~~

**Lưu ý:** định dạng **08b** yêu cầu **độ rộng tối thiểu 8 ký tự**, không ép mọi số vào đúng 8 bit. Nếu số lớn hơn 255, chuỗi có thể dài hơn 8 bit. Để mô phỏng giá trị byte, cần xác định rõ phạm vi hoặc áp dụng một phép mặt nạ bit có chủ đích.

### 11.1. Tự xây dựng thuật toán đổi từ số nguyên thập phân sang cơ số 2–16

~~~python
DIGITS = "0123456789ABCDEF"


def to_base(n: int, base: int) -> str:
    """Đổi giá trị nguyên n sang chuỗi cơ số base, 2 <= base <= 16.

    Số âm được viết theo dấu trừ và độ lớn; không dùng bù hai.
    """
    if not (2 <= base <= 16):
        raise ValueError("base must be between 2 and 16")
    if n == 0:
        return "0"

    sign = "-" if n < 0 else ""
    n = abs(n)
    result = []
    while n > 0:
        n, remainder = divmod(n, base)
        result.append(DIGITS[remainder])

    return sign + "".join(reversed(result))


for number in (0, 10, 45, 255, 256, 943):
    print(number, to_base(number, 2), to_base(number, 16))

assert to_base(45, 2) == "101101"
assert to_base(45, 16) == "2D"
assert to_base(943, 16) == "3AF"
assert to_base(0, 2) == "0"
assert to_base(-13, 2) == "-1101"
~~~

Thuật toán phù hợp với **số nguyên**: sau mỗi vòng, n là thương nguyên, remainder là chữ số ít trọng số nhất còn chưa lấy, và ta đảo thứ tự các chữ số trước khi trả về.

**Không dùng trực tiếp hàm trên để tạo mẫu bit bù hai.** Số âm trong kết quả của nó có dấu trừ ở đầu. Mẫu bit bù hai yêu cầu **độ rộng n bit cụ thể**.

### 11.2. Xem số âm qua mẫu bit 8 bit

~~~python
value = -13
raw_byte = value & 0xFF  # Chỉ lấy 8 bit thấp.

print(format(raw_byte, "08b"))  # 11110011
print(format(raw_byte, "02X"))  # F3
print(raw_byte)                 # 243 nếu đọc không dấu

signed_value = raw_byte if raw_byte < 128 else raw_byte - 256
print(signed_value)             # -13 nếu đọc bù hai 8 bit
~~~

Cặp thao tác **mã hóa thành mẫu bit 8 bit** và **giải mã theo đúng quy ước 8 bit** giúp bạn thấy rằng giá trị âm không được xác định từ chuỗi bit một cách tự nhiên; nó phụ thuộc vào cách diễn giải.

### 11.3. Phép toán bit để đọc các cờ trạng thái

Một số hệ thống dùng từng bit để bật/tắt cờ. Giả sử quy ước ba cờ như sau:

- Bit 0 (**001₂**) cho phép đọc.
- Bit 1 (**010₂**) cho phép ghi.
- Bit 2 (**100₂**) cho phép thực thi.

Mẫu **101₂** nghĩa là **đọc và thực thi**, nhưng không ghi. Dùng phép **AND theo bit** để kiểm tra cờ:

~~~python
READ = 0b001
WRITE = 0b010
EXECUTE = 0b100

permissions = 0b101

print(bool(permissions & READ))     # True
print(bool(permissions & WRITE))    # False
print(bool(permissions & EXECUTE))  # True

permissions |= WRITE               # Bật bit ghi.
print(format(permissions, "03b"))   # 111
~~~

Các phép AND, OR và dịch bit chỉ trở nên có nghĩa khi ta biết **vị trí bit nào đại diện cho thuộc tính nào** theo đặc tả. Giá trị nhị phân tự nó chưa nói “bit 2 là quyền thực thi”.

## 12. Ứng dụng thực tế trong hệ thống máy tính

### 12.1. Byte của văn bản: khác biệt giữa giá trị và mã hóa

Trong ASCII và UTF-8, chữ **A** có byte **0x41**, tức **01000001₂**, tương ứng **65₁₀**. Nhưng điều đó **không** có nghĩa mọi ký tự đều nằm gọn trong một byte UTF-8.

Ví dụ chữ **á** viết sẵn có điểm mã Unicode **U+00E1** (giá trị hex E1), nhưng khi mã hóa theo **UTF-8**, nó trở thành **hai byte 0xC3 0xA1**:

~~~python
print("A".encode("utf-8").hex(" "))   # 41
print("á".encode("utf-8").hex(" "))   # c3 a1
~~~

**U+00E1** là cách ghi **điểm mã Unicode**; **C3 A1** là dãy byte khi lưu điểm mã ấy bằng **UTF-8**. Hai lớp biểu diễn này không được đồng nhất. Khi xem dữ liệu dạng hex, bạn cần biết byte đang được diễn giải theo bảng mã, cấu trúc tệp hoặc giao thức nào.

### 12.2. Màu RGB trên web

Một số dạng mã màu dùng ba cặp chữ số hex **#RRGGBB** cho ba thành phần đỏ, lục và lam. Ví dụ **#FF8800**:

| Kênh | Hex | Thập phân | Nhị phân 8 bit |
|---|---|---:|---|
| Đỏ (R) | FF | 255 | 11111111 |
| Lục (G) | 88 | 136 | 10001000 |
| Lam (B) | 00 | 0 | 00000000 |

Đây là ví dụ của **ba byte thành phần** trong một quy ước màu cụ thể. Từ mã hex không thể tự suy ra toàn bộ cách thiết bị hiển thị màu; những yếu tố như không gian màu và quản lý màu còn ảnh hưởng kết quả.

### 12.3. IPv4: bốn octet, mỗi octet 8 bit

Địa chỉ IPv4 **192.168.1.10** gồm bốn số thập phân trong khoảng 0–255, thường gọi là **octet**:

| Octet thập phân | Nhị phân 8 bit | Hex |
|---:|---|---|
| 192 | 11000000 | C0 |
| 168 | 10101000 | A8 |
| 1 | 00000001 | 01 |
| 10 | 00001010 | 0A |

Vì vậy, khi bốn octet được viết theo thứ tự mạng, ta thấy chuỗi byte hex **C0 A8 01 0A**. Nhận biết từng nhóm 8 bit giúp bạn đọc mặt nạ mạng, phần mạng và phần máy; tuy nhiên muốn xác định mạng con cụ thể còn cần **độ dài tiền tố mạng** hoặc mặt nạ được quy định.

### 12.4. Thứ tự byte (*endianness*): không thể chỉ nhìn giá trị số

Giá trị số **0x1234** cần 16 bit, tức hai byte **0x12** và **0x34**. Khi lưu trong bộ nhớ:

- **Big-endian:** byte trọng số cao hơn trước → **12 34**.
- **Little-endian:** byte trọng số thấp hơn trước → **34 12**.

~~~python
number = 0x1234
print(number.to_bytes(2, "big").hex(" "))     # 12 34
print(number.to_bytes(2, "little").hex(" "))  # 34 12
~~~

Thứ tự byte ảnh hưởng cách **nhiều byte** được sắp xếp khi mã hóa một giá trị; nó không thay đổi giá trị toán học **0x1234**. Endianness cũng không đồng nghĩa với việc đảo bit trong từng byte.

Trong giao thức mạng, định dạng tệp nhị phân hoặc cơ sở dữ liệu mức thấp, cần biết cả **độ rộng trường**, **có dấu hay không** và **thứ tự byte** để giải mã chính xác. Không thể biết hết những thông tin ấy chỉ từ dãy hex.

### 12.5. Công cụ chẩn đoán, hệ điều hành và dữ liệu nhị phân

Các công cụ xem bộ nhớ, trình gỡ lỗi và trình đọc tệp thường hiển thị dữ liệu thành các cặp hex vì **mỗi cặp đại diện một byte**, dễ nhận ra các mẫu bit hơn chuỗi 0 và 1 dài.

Tuy nhiên, dãy byte **01 00 00 00** có thể được hiểu thành:

- Số nguyên 32 bit **1** nếu diễn giải theo **little-endian không dấu**.
- Số nguyên 32 bit **16.777.216** nếu diễn giải theo **big-endian không dấu**.
- Bốn byte độc lập thuộc bốn trường, nếu định dạng tệp quy định như vậy.

Không tồn tại cách hiểu duy nhất chỉ từ bốn byte. Người đọc phải dựa vào **đặc tả định dạng** và ngữ cảnh của hệ thống.

## 13. Những nhầm lẫn thường gặp và cách tự kiểm tra

| Nhầm lẫn | Vì sao sai | Cách kiểm tra |
|---|---|---|
| Cho rằng **10₂ = 10₁₀** | Nhầm ký hiệu với giá trị | Tính \(1\times2^1+0=2\) |
| Đọc số dư phép chia từ trên xuống | Chữ số lấy ra đầu tiên là chữ số có trọng số thấp nhất | Đọc số dư từ dưới lên, rồi đổi ngược lại |
| Nhóm bit từ trái trên phần nguyên | Có thể đặt nhóm sai vị trí | Nhóm từ phải; thêm 0 **ở trái** phần nguyên |
| Thêm 0 bên phải phần nguyên | Làm số nguyên tăng theo bội cơ số | **101₂ = 5**, còn **1010₂ = 10** |
| Cho rằng **F₁₆ = 16₁₀** | F là chữ số có giá trị 15 | **F = 15**, **10₁₆ = 16** |
| Cho rằng mọi chuỗi hex là “văn bản đã mã hóa” | Hex chỉ là cách hiển thị bit/byte, không phải loại dữ liệu | Tra định dạng hoặc bảng mã trước khi diễn giải |
| Mặc định bit cao bằng 1 nghĩa là số âm | Chỉ đúng trong một số quy ước có dấu | Xác định có dấu, độ rộng và cách mã hóa |
| Cho rằng số 8 bit luôn biểu diễn được 256 | 8 bit không dấu chỉ biểu diễn 0–255 | \(2^8-1=255\); 256 cần ít nhất 9 bit không dấu |
| Bỏ qua thứ tự byte | Nhiều byte có thể tạo ra các giá trị khác nhau | Kiểm tra big/little-endian theo đặc tả |
| Cho rằng **0.1₁₀** lưu đúng tuyệt đối bằng nhị phân hữu hạn | Mẫu số tối giản 10 có thừa số 5 | Xem phép đổi phần phân số và quy tắc làm tròn |

### 13.1. Quy trình xác minh khi chuyển cơ số bằng tay

1. **Ghi rõ cơ số nguồn và cơ số đích.** Ví dụ 45₁₀ → ?₂.
2. **Phân biệt phần nguyên/phân số**, số âm, và độ rộng bit nếu có.
3. **Chọn thuật toán đúng:** trọng số hoặc Horner khi về thập phân; chia lấy dư khi đi từ thập phân; nhóm 4 bit khi nhị phân ↔ hex.
4. **Giữ đúng thứ tự chữ số.** Phần nguyên đọc số dư ngược chiều xuất hiện; phần phân số đọc các bit phát sinh theo chiều nhân liên tiếp.
5. **Đổi ngược để đối chiếu**, nhất là ở các điểm dễ nhầm như F=15, A=10, bit 0 có trọng số 1.
6. **Xác nhận ngữ nghĩa khi đọc dữ liệu thực:** không dấu/có dấu, số byte, endianness, bảng mã hoặc ý nghĩa cờ bit.

## 14. Bài tập thực hành có đáp án

Hãy tự tính trước khi xem lời giải. Nên ghi các bước trung gian thay vì chỉ ghi kết quả.

**Bài 1 — Nhị phân sang thập phân và hex.** Đổi **11001010₂** sang thập phân và hex. Hãy chỉ ra vì sao cách nhóm nibble phù hợp.

**Bài 2 — Hex sang nhị phân và thập phân.** Đổi **7B₁₆** sang nhị phân 8 bit và thập phân.

**Bài 3 — Thập phân sang nhị phân và hex.** Đổi **73₁₀** sang nhị phân, sau đó sang hex; nếu cần một byte thì biểu diễn như thế nào?

**Bài 4 — Phát hiện chuyển đổi sai.** Một người cho rằng **101011₂ = 53₁₀**. Hãy xác định kết quả đúng và lỗi có thể đã xảy ra.

**Bài 5 — Phân số.** Đổi **13.625₁₀** sang nhị phân, rồi sang hex. Giải thích vì sao phần phân số có thể viết hữu hạn.

**Bài 6 — Số có dấu.** Byte **11110011₂** tương ứng giá trị thập phân nào nếu diễn giải không dấu? Nếu diễn giải bù hai 8 bit?

**Bài 7 — Độ rộng và tràn.** Giá trị **FF₁₆ + 1** bằng bao nhiêu nếu tính với số nguyên không giới hạn? Kết quả mẫu bit nếu phép cộng 8 bit không dấu theo modulo 256 là gì?

**Bài 8 — Đọc dữ liệu thực.** Một hệ thống lưu hai byte **12 34**. Giải thích hai giá trị có thể nhận được nếu diễn giải thành số nguyên 16 bit không dấu big-endian và little-endian. Vì sao phải biết định dạng trước khi kết luận?

**Bài 9 — Kiểm tra đoạn mã.** Một bạn dùng **format(n, "08b")** và khẳng định kết quả luôn có đúng 8 ký tự. Hãy tìm phản ví dụ và đề xuất cách giải thích đúng.

### Đáp án và gợi ý đối chiếu

1. **11001010₂ = 202₁₀ = CA₁₆**; nhóm **1100 1010₂** tương ứng **C A** vì mỗi chữ số hex đại diện 4 bit.
2. **7B₁₆ = 01111011₂ = 7×16 + 11 = 123₁₀**.
3. **73₁₀ = 1001001₂ = 49₁₆**; khi hiển thị một byte: **01001001₂** hoặc **0x49**.
4. **101011₂ = 32 + 8 + 2 + 1 = 43₁₀**. Cần kiểm tra trọng số \(2^i\) gán từ phải; 53 không phải tổng của các bit 1 trong chuỗi ấy.
5. **13₁₀ = 1101₂**, **0.625₁₀ = 0.101₂** nên **13.625₁₀ = 1101.101₂ = D.A₁₆**. Vì \(0.625=5/8\), mẫu số là \(2^3\), biểu diễn nhị phân hữu hạn.
6. Không dấu: **243**; bù hai 8 bit: **243 − 256 = −13**.
7. Trong số nguyên không giới hạn: **0x100 = 256**. Nếu chỉ giữ 8 bit theo modulo 256: **00000000₂ = 0x00**.
8. Big-endian: **0x1234 = 4660**; little-endian: **0x3412 = 13330**. Dãy byte giống nhau nhưng thứ tự trọng số khác.
9. Với **n=256**, **format(256, "08b")** cho **100000000** (9 bit). Cách mô tả đúng là **độ rộng tối thiểu 8**, không phải cố định đúng 8; nếu định dạng giao thức chỉ cho 8 bit, cần kiểm tra hoặc xử lý miền đầu vào theo quy định.

## 15. Checklist để tự đánh giá

- [ ] Tôi phân biệt được **giá trị số** và **chuỗi ký hiệu** dùng để viết số đó.
- [ ] Tôi biết trọng số \(b^0, b^1, b^2,\dots\) của các chữ số phần nguyên.
- [ ] Tôi đổi được số nhị phân/hex về thập phân bằng cách cộng trọng số hoặc Horner.
- [ ] Tôi đổi được số nguyên thập phân sang nhị phân/hex bằng phép chia lấy dư và đọc số dư đúng chiều.
- [ ] Tôi nhớ **4 bit ↔ 1 chữ số hex** và biết thêm số 0 đúng phía khi nhóm bit.
- [ ] Tôi xử lý được số 0, số có số 0 ở đầu và một ví dụ có phần phân số.
- [ ] Tôi biết vì sao một số phân số thập phân không có biểu diễn nhị phân hữu hạn.
- [ ] Tôi không đọc mẫu bit thành số âm khi chưa biết **độ rộng** và **quy ước có dấu**.
- [ ] Tôi phân biệt **thứ tự byte** với thứ tự bit và kiểm tra được một ví dụ big/little-endian.
- [ ] Tôi giải thích được hex xuất hiện ở mã màu, UTF-8, byte của gói mạng và trình xem bộ nhớ.

**Điểm cốt lõi:** nhị phân, thập phân và thập lục phân là các **cách biểu diễn giá trị theo cơ số**. Phép chuyển đổi dựa trên **trọng số vị trí**, **chia lấy dư** hoặc **nhóm bit**; khi đem các biểu diễn ấy vào máy tính thực, phải bổ sung ngữ nghĩa về **độ rộng, dấu, kiểu dữ liệu, bảng mã và thứ tự byte**. Đó là cầu nối từ tư duy toán học về số sang cách thông tin được lưu, xử lý và trao đổi trong chương trình, hệ điều hành, mạng và cơ sở dữ liệu.
