# Thực hành lập dòng tiền cho khoản gửi có rút một phần

Khi khách hàng rút trước hạn một phần tiền gửi có kỳ hạn, ngân hàng phải tách khoản tiền thành hai phần để tính và lập dòng tiền: **phần gốc khách hàng rút trước hạn** và **phần gốc còn tiếp tục duy trì đến ngày đáo hạn**. Hai phần có thể chịu cách tính lãi khác nhau. Nếu sản phẩm và hợp đồng cho phép rút một phần, phần rút trước hạn thường được tính lại lãi theo quy tắc rút trước hạn; phần còn lại tiếp tục hưởng lãi suất và kỳ hạn đã thỏa thuận nếu điều khoản sản phẩm quy định như vậy.

Không thể lấy tổng tiền gốc ban đầu nhân một lãi suất duy nhất rồi trừ số tiền khách hàng rút. Cần xác định ngày gửi, ngày rút, số ngày thực tế, lãi suất áp dụng cho từng phần, cách xử lý lãi đã tích lũy, số tiền chi tại ngày rút và khoản phải trả tại ngày đáo hạn. Dòng tiền phải khớp với số dư tiền gửi, bút toán lãi và chứng từ chi trả.

Bài thực hành dùng một khoản tiền gửi giả định có một lần rút trước hạn một phần. Mức lãi suất, quy ước ngày tính lãi và điều kiện duy trì phần còn lại chỉ là giả định học tập; khi vận hành phải áp dụng hợp đồng, biểu lãi suất, quy định pháp luật và chính sách ngân hàng có hiệu lực tại thời điểm giao dịch.

## 1. Các điều kiện phải xác định trước khi lập dòng tiền

Một khoản tiền gửi có rút một phần cần được đọc theo các thuộc tính sau:

| Thuộc tính | Nội dung cần xác định | Ảnh hưởng đến dòng tiền |
|---|---|---|
| Chủ sở hữu tiền gửi | Cá nhân, tổ chức, đồng chủ sở hữu hoặc người đại diện hợp lệ | Xác định ai được yêu cầu rút và tài khoản nhận tiền. |
| Số tiền gốc ban đầu | Gốc được ghi nhận trên hợp đồng/chứng chỉ tiền gửi | Là cơ sở xác định số gốc còn lại. |
| Ngày gửi và ngày đáo hạn | Ngày bắt đầu tính lãi, kỳ hạn và ngày trả gốc/lãi | Xác định số ngày tính lãi và thời điểm chi trả. |
| Lãi suất ban đầu | Lãi suất có kỳ hạn đã thỏa thuận | Áp dụng cho phần tiếp tục duy trì nếu điều kiện sản phẩm cho phép. |
| Điều kiện rút một phần | Có được rút trước hạn một phần không; số lần tối đa; số dư tối thiểu phải giữ lại | Xác định yêu cầu có hợp lệ và phần gốc còn lại có tiếp tục tồn tại không. |
| Lãi suất rút trước hạn | Lãi suất/qui tắc áp dụng cho phần rút trước hạn | Tính lãi trả trên phần gốc rút tại ngày rút. |
| Quy ước ngày tính lãi | Actual/365, Actual/360, 30/360 hoặc quy ước sản phẩm | Ảnh hưởng số lãi tích lũy. |
| Phương thức trả lãi | Cuối kỳ, định kỳ, trả trước hoặc nhập gốc | Xác định lãi đã trả, lãi còn phải trả và điều chỉnh khi rút. |
| Phí, thuế và khấu trừ | Có phí tất toán/rút một phần, thuế hoặc khoản khấu trừ không | Xác định tiền thực nhận và các bút toán riêng. |
| Tài khoản nhận tiền | Tài khoản thanh toán hoặc phương thức chi trả đã đăng ký | Xác định dòng tiền ra và kiểm soát người thụ hưởng. |

Đặc biệt, cần phân biệt **rút một phần trước hạn** với **tất toán toàn bộ trước hạn**. Khi rút một phần, hợp đồng có thể tiếp tục tồn tại với số gốc thấp hơn; khi tất toán toàn bộ, khoản tiền gửi kết thúc và toàn bộ gốc được hoàn trả. Không dùng quy tắc của tất toán toàn bộ cho phần gốc còn lại nếu sản phẩm cho phép duy trì phần đó.

## 2. Tình huống thực hành

### 2.1. Dữ liệu khoản tiền gửi

Khách hàng gửi 1.000.000.000 đồng vào sản phẩm tiền gửi có kỳ hạn với các điều kiện giả định:

| Thuộc tính | Giá trị giả định |
|---|---:|
| Mã khoản tiền gửi | TD-2026-001 |
| Ngày gửi (T0) | Ngày 0 |
| Kỳ hạn | 360 ngày |
| Ngày đáo hạn | Ngày 360 |
| Gốc ban đầu | 1.000.000.000 đồng |
| Lãi suất có kỳ hạn | 6,00%/năm |
| Quy ước tính lãi | 360 ngày/năm, lãi đơn theo số ngày thực tế |
| Rút trước hạn | Được rút một phần theo điều khoản sản phẩm |
| Số tiền rút tại ngày 120 | 300.000.000 đồng |
| Lãi suất cho phần rút trước hạn | 0,20%/năm |
| Phần gốc còn lại | Tiếp tục kỳ hạn ban đầu, hưởng 6,00%/năm đến ngày 360 |
| Phương thức trả lãi | Trả lãi phần rút tại ngày rút; trả lãi phần còn lại khi đáo hạn |
| Phí và thuế | Không xét trong ví dụ |

Giả định quan trọng: hợp đồng cho phép rút trước hạn một phần; sau khi rút 300 triệu đồng, số gốc còn lại 700 triệu đồng vẫn đáp ứng mức duy trì tối thiểu và được tiếp tục hưởng lãi suất 6,00%/năm đến ngày đáo hạn ban đầu. Lãi phần rút được tính lại theo 0,20%/năm cho 120 ngày đã gửi. Không có khoản lãi nào đã được trả định kỳ trước ngày rút.

Nếu điều khoản sản phẩm thực tế quy định phần còn lại phải đổi kỳ hạn, đổi lãi suất, lập khoản tiền gửi mới hoặc không cho phép rút một phần, phải lập dòng tiền theo điều khoản đó. Không tự mặc định mọi khoản tiền gửi đều giữ nguyên lãi suất và ngày đáo hạn sau khi rút.

### 2.2. Yêu cầu thực hành

Với dữ liệu trên, hãy xác định:

1. Số dư gốc trước và sau khi rút 300 triệu đồng.
2. Lãi tích lũy đến ngày 120 trên toàn bộ khoản tiền gửi trước khi điều chỉnh rút trước hạn.
3. Lãi được trả cho phần 300 triệu đồng rút trước hạn.
4. Phần lãi tích lũy phải điều chỉnh giảm do phần 300 triệu đồng không còn hưởng lãi suất có kỳ hạn.
5. Lãi của phần gốc 700 triệu đồng đến ngày đáo hạn.
6. Số tiền khách hàng nhận tại ngày 120 và ngày 360.
7. Bút toán tại ngày gửi, ngày rút một phần và ngày đáo hạn.
8. Cách xử lý nếu cùng một yêu cầu rút được gửi lại hoặc nếu khách hàng tạo hai yêu cầu rút độc lập.

## 3. Công thức tính lãi và cách tách phần gốc

### 3.1. Công thức lãi đơn theo quy ước 360 ngày

Với giả định của bài tập:

\[
Interest = Principal \times Rate \times \frac{Days}{360}
\]

Trong đó:

- `Principal`: số tiền gốc được tính lãi trong khoảng thời gian.
- `Rate`: lãi suất năm ở dạng thập phân; 6,00% được nhập là 0,06.
- `Days`: số ngày tính lãi của phần gốc đó.
- `360`: mẫu số theo quy ước ngày tính lãi đã giả định.

Nếu sản phẩm dùng Actual/365, Actual/360 hoặc quy ước khác, phải thay mẫu số và xác định chính xác ngày bắt đầu/kết thúc theo hợp đồng. Không được trộn quy ước 360 ngày trong một giai đoạn với 365 ngày ở giai đoạn khác nếu không có căn cứ.

### 3.2. Tách phần gốc tại ngày rút

Tại ngày 120:

\[
RemainingPrincipal = 1.000.000.000 - 300.000.000
= 700.000.000\text{ đồng}
\]

Sau khi rút, khoản tiền gửi tiếp tục được quản lý với gốc 700 triệu đồng theo giả định của sản phẩm. Phần 300 triệu đồng đã rút không còn là gốc tiền gửi từ ngày 120 trở đi.

### 3.3. Lãi tích lũy trước khi rút

Trong 120 ngày đầu, toàn bộ 1 tỷ đồng đang được ghi nhận theo lãi suất 6,00%/năm:

\[
I_{before}=1.000.000.000\times6\%\times\frac{120}{360}
=20.000.000\text{ đồng}
\]

Đây là số lãi tích lũy theo lãi suất có kỳ hạn trước khi áp dụng quy tắc rút trước hạn cho 300 triệu đồng. Không có nghĩa khách hàng được nhận đủ 20 triệu đồng tại ngày 120, vì phần rút trước hạn phải được tính lại theo lãi suất áp dụng cho rút trước hạn.

## 4. Tính lãi phần rút trước hạn và phần còn lại

### 4.1. Lãi được trả cho 300 triệu đồng rút trước hạn

Phần gốc rút là 300 triệu đồng, thời gian thực gửi 120 ngày, lãi suất rút trước hạn giả định 0,20%/năm:

\[
I_{withdrawn}=300.000.000\times0,20\%\times\frac{120}{360}
=200.000\text{ đồng}
\]

Khách hàng nhận 300.200.000 đồng tại ngày 120 nếu không có phí, thuế hoặc khấu trừ khác.

### 4.2. Điều chỉnh lãi đã tích lũy trên phần rút

Nếu hệ thống đã tích lũy lãi 6,00% cho toàn bộ 1 tỷ đồng trong 120 ngày, lãi đã tích lũy trên riêng 300 triệu đồng là:

\[
I_{contract,withdrawn}=300.000.000\times6\%\times\frac{120}{360}
=6.000.000\text{ đồng}
\]

Lãi được phép trả cho phần rút chỉ là 200.000 đồng. Vì vậy, phần lãi tích lũy vượt phải điều chỉnh giảm:

\[
Adjustment=6.000.000-200.000=5.800.000\text{ đồng}
\]

Khoản 5,8 triệu đồng là phần lãi đã tích lũy theo lãi suất có kỳ hạn nhưng không còn được hưởng sau khi áp dụng quy tắc rút trước hạn. Nếu hệ thống chỉ tính lãi tại thời điểm trả thay vì tích lũy trước, không nhất thiết có một bút toán đảo riêng; kết quả tiền lãi cuối cùng vẫn phải bằng 200.000 đồng cho phần gốc rút.

### 4.3. Lãi của 700 triệu đồng còn lại

Theo giả định hợp đồng, phần 700 triệu đồng tiếp tục hưởng lãi suất 6,00%/năm đến ngày đáo hạn ban đầu. Tổng thời gian tính lãi là đủ 360 ngày:

\[
I_{remaining}=700.000.000\times6\%\times\frac{360}{360}
=42.000.000\text{ đồng}
\]

Có thể tách theo hai giai đoạn để kiểm tra:

| Giai đoạn | Gốc còn lại | Số ngày | Lãi suất | Lãi |
|---|---:|---:|---:|---:|
| Ngày 0 đến ngày 120 | 700.000.000 | 120 | 6,00% | 14.000.000 |
| Ngày 120 đến ngày 360 | 700.000.000 | 240 | 6,00% | 28.000.000 |
| **Tổng** | | **360** | | **42.000.000** |

Lãi tích lũy của phần còn lại đến ngày 120 là 14 triệu đồng. Khi điều chỉnh phần 300 triệu đồng rút trước hạn, ngân hàng chỉ giảm 5,8 triệu đồng lãi tích lũy trên phần rút; 14 triệu đồng của phần còn lại tiếp tục được giữ nguyên theo hợp đồng.

## 5. Lập lịch dòng tiền theo từng mốc

### 5.1. Lịch dòng tiền của khách hàng

Quy ước dấu: tiền khách hàng nộp ra là dòng tiền âm; tiền ngân hàng trả cho khách hàng là dòng tiền dương.

| Mốc | Sự kiện | Gốc giao dịch | Lãi được trả | Dòng tiền khách hàng |
|---|---|---:|---:|---:|
| Ngày 0 | Gửi tiền có kỳ hạn | 1.000.000.000 | 0 | **-1.000.000.000** |
| Ngày 120 | Rút trước hạn một phần | 300.000.000 | 200.000 | **+300.200.000** |
| Ngày 360 | Đáo hạn phần còn lại | 700.000.000 | 42.000.000 | **+742.000.000** |
| | **Tổng tiền khách hàng nhận lại** | **1.000.000.000** | **42.200.000** | **+1.042.200.000** |

Tổng lãi khách hàng thực nhận trong ví dụ là:

\[
200.000+42.000.000=42.200.000\text{ đồng}
\]

Tổng tiền gốc nhận lại bằng đúng gốc ban đầu 1 tỷ đồng: 300 triệu tại ngày 120 và 700 triệu tại ngày 360. Tổng tiền khách hàng nhận lại là 1.042.200.000 đồng, chưa xét thuế/phí.

### 5.2. Dòng tiền của ngân hàng

Nhìn từ phía ngân hàng, chiều dòng tiền ngược lại:

| Mốc | Sự kiện | Dòng tiền ngân hàng |
|---|---|---:|
| Ngày 0 | Nhận tiền gửi của khách hàng | **+1.000.000.000** |
| Ngày 120 | Chi phần rút trước hạn và lãi tương ứng | **-300.200.000** |
| Ngày 360 | Chi phần gốc còn lại và lãi đáo hạn | **-742.000.000** |

Dòng tiền ngân hàng còn có các bút toán nội bộ về nghĩa vụ tiền gửi, chi phí lãi và tài khoản tiền mặt/tài khoản thanh toán. Bảng trên chỉ thể hiện dòng tiền thanh toán với khách hàng; không thay thế sổ cái kế toán.

### 5.3. Kiểm tra tổng gốc và tổng lãi

| Khoản | Phần rút ngày 120 | Phần còn lại ngày 360 | Tổng |
|---|---:|---:|---:|
| Gốc | 300.000.000 | 700.000.000 | 1.000.000.000 |
| Lãi | 200.000 | 42.000.000 | 42.200.000 |
| Tiền chi trả | 300.200.000 | 742.000.000 | 1.042.200.000 |

Kiểm tra bắt buộc: tổng gốc đã trả không vượt gốc ban đầu; gốc còn lại sau lần rút bằng 700 triệu đồng; tổng lãi bằng tổng lãi đã trả ở hai mốc; không có phần gốc nào vừa được trả tại ngày 120 vừa tiếp tục tính lãi đến ngày 360.

## 6. Bút toán kế toán theo từng sự kiện

Các bút toán dưới đây mô tả khái quát theo góc nhìn ngân hàng, giả định lãi được tích lũy định kỳ và trả khi có sự kiện. Tên tài khoản kế toán thực tế phụ thuộc hệ thống tài khoản và chính sách kế toán của ngân hàng.

### 6.1. Ngày nhận tiền gửi

Khách hàng nộp 1 tỷ đồng vào tiền gửi có kỳ hạn:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền mặt/tài khoản thanh toán nhận tiền | Nghĩa vụ tiền gửi có kỳ hạn phải trả khách hàng | 1.000.000.000 |

Số dư gốc tiền gửi được ghi nhận là 1 tỷ đồng. Chưa phát sinh lãi phải trả tại thời điểm bắt đầu nếu chưa có ngày tính lãi nào trôi qua.

### 6.2. Tích lũy lãi đến ngày 120

Lãi tích lũy theo lãi suất hợp đồng trên toàn bộ 1 tỷ đồng là 20 triệu đồng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Chi phí lãi tiền gửi | Lãi phải trả/lãi dồn tích | 20.000.000 |

Trong số này, 6 triệu đồng liên quan đến 300 triệu đồng dự kiến rút; 14 triệu đồng liên quan đến 700 triệu đồng tiếp tục duy trì.

### 6.3. Điều chỉnh lãi của phần rút trước hạn

Lãi được phép trả cho phần 300 triệu đồng là 200.000 đồng, trong khi đã tích lũy 6 triệu đồng theo lãi suất hợp đồng. Điều chỉnh giảm 5,8 triệu đồng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Lãi phải trả/lãi dồn tích | Chi phí lãi tiền gửi | 5.800.000 |

Sau điều chỉnh, lãi phải trả còn 14,2 triệu đồng, gồm 14 triệu đồng của phần gốc còn lại và 200.000 đồng của phần rút trước hạn.

### 6.4. Chi trả phần rút trước hạn tại ngày 120

Ngân hàng trả 300 triệu đồng gốc và 200.000 đồng lãi:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi có kỳ hạn phải trả khách hàng | Tiền mặt/tài khoản thanh toán chi trả | 300.000.000 |
| Lãi phải trả/lãi dồn tích | Tiền mặt/tài khoản thanh toán chi trả | 200.000 |
| **Tổng chi** | | **300.200.000** |

Sau bút toán, gốc tiền gửi còn 700 triệu đồng; lãi phải trả còn 14 triệu đồng, là phần lãi tích lũy trên 700 triệu đồng trong 120 ngày đầu.

### 6.5. Tích lũy lãi từ ngày 120 đến ngày 360

Lãi của 700 triệu đồng trong 240 ngày còn lại:

\[
700.000.000\times6\%\times\frac{240}{360}=28.000.000\text{ đồng}
\]

Bút toán:

| Nợ | Có | Số tiền |
|---|---|---:|
| Chi phí lãi tiền gửi | Lãi phải trả/lãi dồn tích | 28.000.000 |

Lãi phải trả tại ngày đáo hạn là 14 triệu + 28 triệu = 42 triệu đồng.

### 6.6. Đáo hạn phần gốc còn lại

Tại ngày 360, ngân hàng chi 700 triệu đồng gốc và 42 triệu đồng lãi:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi có kỳ hạn phải trả khách hàng | Tiền mặt/tài khoản thanh toán chi trả | 700.000.000 |
| Lãi phải trả/lãi dồn tích | Tiền mặt/tài khoản thanh toán chi trả | 42.000.000 |
| **Tổng chi** | | **742.000.000** |

Sau bút toán, gốc tiền gửi và lãi phải trả của khoản TD-2026-001 đều bằng 0; khoản tiền gửi chuyển sang trạng thái đáo hạn/tất toán theo quy trình.

## 7. Quyền rút, điều kiện duy trì và tác động đến khoản tiền gửi

Trước khi tính tiền, ngân hàng phải kiểm tra người yêu cầu có quyền rút và sản phẩm có cho phép rút một phần không. Hồ sơ cần xác định:

- Chủ sở hữu khoản tiền gửi và người được quyền yêu cầu rút.
- Người đại diện/ủy quyền, mẫu chữ ký hoặc phương thức xác thực.
- Khoản tiền gửi có đồng sở hữu, cầm cố, ký quỹ, phong tỏa hoặc đang bảo đảm khoản vay không.
- Số tiền tối thiểu được rút, số dư tối thiểu phải duy trì và số lần rút trước hạn tối đa.
- Phần gốc còn lại giữ nguyên ngày đáo hạn/lãi suất hay được chuyển sang điều kiện mới.
- Lãi đã trả định kỳ trước đó có phải điều chỉnh/thu hồi theo hợp đồng không.
- Tài khoản nhận tiền rút có đúng chủ thể và còn hoạt động không.

Nếu khoản tiền gửi đang được dùng làm tài sản bảo đảm, việc rút một phần có thể làm giảm giá trị bảo đảm và cần chấp thuận của bên nhận bảo đảm. Không được thực hiện chỉ vì số tiền khả dụng về mặt số học đủ.

### 7.1. Phần gốc còn lại có tiếp tục hưởng lãi suất ban đầu không?

Chỉ áp dụng mức 6,00% đến ngày 360 trong bài tập vì giả định hợp đồng quy định rõ điều đó. Các sản phẩm khác có thể quy định:

- Phần còn lại giữ nguyên lãi suất và ngày đáo hạn.
- Phần còn lại được tách thành khoản tiền gửi mới với kỳ hạn/lãi suất khác.
- Phải duy trì một số dư tối thiểu hoặc chỉ được rút theo bội số nhất định.
- Không cho phép rút một phần trước hạn; khách hàng phải tất toán toàn bộ.

Ngân hàng cần hiển thị điều kiện trước khi khách hàng xác nhận yêu cầu. Không được tính lãi phần còn lại theo giả định mặc định nếu hợp đồng không hỗ trợ.

### 7.2. Thời điểm ghi giảm gốc

Số gốc tiền gửi chỉ giảm khi nghiệp vụ rút được chấp nhận và ghi nhận theo mốc hiệu lực của sản phẩm. Nếu yêu cầu đang chờ phê duyệt, chưa đủ chữ ký hoặc đang chờ xác minh, không được coi gốc đã giảm và không được dùng số gốc dự kiến sau rút để tính các giao dịch khác. Khi giao dịch hoàn tất, số dư gốc và lịch sử giao dịch phải cùng phản ánh số tiền đã chi.

## 8. Ngoại lệ và cách xử lý

| Tình huống | Kiểm tra nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Sản phẩm không cho rút một phần | Kiểm tra điều khoản tiền gửi | Từ chối rút một phần hoặc đề xuất tất toán toàn bộ theo yêu cầu mới. |
| Số tiền rút vượt gốc còn lại | Đối chiếu gốc đã rút và khoản đang chờ | Không cho rút vượt số gốc đủ điều kiện. |
| Phần gốc còn lại thấp hơn mức tối thiểu | Kiểm tra điều kiện duy trì sản phẩm | Từ chối hoặc yêu cầu điều chỉnh số tiền theo quy tắc; không tự đổi sản phẩm. |
| Khoản tiền gửi đang cầm cố/phong tỏa | Kiểm tra hợp đồng bảo đảm và quyết định liên quan | Chỉ rút khi có chấp thuận/căn cứ giải tỏa phù hợp. |
| Người yêu cầu không có thẩm quyền | Đối chiếu chủ sở hữu, đại diện và ủy quyền | Từ chối hoặc chờ bổ sung; không giảm gốc. |
| Lãi suất rút trước hạn thay đổi theo chính sách | Xác định ngày hiệu lực và điều khoản áp dụng | Dùng đúng mức lãi suất có hiệu lực tại thời điểm được quy định; lưu phiên bản. |
| Đã trả lãi định kỳ trước ngày rút | Đối chiếu lãi đã trả và quy tắc điều chỉnh | Tính số lãi được hưởng cuối cùng; xử lý khoản đã trả thừa/thiếu theo hợp đồng và quy định. |
| Ngày rút rơi vào ngày nghỉ | Kiểm tra quy tắc ngày làm việc và ngày hiệu lực | Xác định ngày xử lý/ngày tính lãi theo điều khoản, không tự dịch ngày. |
| Khách hàng thay đổi số tiền sau khi ký | Kiểm tra nội dung phê duyệt và chứng từ | Yêu cầu xác nhận/ký lại nếu nội dung thay đổi. |
| Tài khoản nhận tiền bị đóng hoặc hạn chế | Kiểm tra phương thức nhận tiền hợp lệ | Chưa chi tiền vào tài khoản không phù hợp; yêu cầu phương thức nhận khác có xác minh. |
| Giao dịch đã chi nhưng phản hồi bị mất | Tra cứu mã yêu cầu và bút toán chi | Trả trạng thái giao dịch gốc; không chi lần hai. |
| Yêu cầu đã được gửi lại nhiều lần | Đối chiếu mã yêu cầu và nội dung | Chỉ có một lần giảm gốc và một lần chi tiền cho cùng yêu cầu. |
| Hai yêu cầu rút độc lập đến đồng thời | Kiểm tra tổng gốc yêu cầu, mức tối thiểu và thứ tự chấp nhận | Chỉ chấp nhận trong giới hạn gốc còn đủ điều kiện; mỗi yêu cầu có tính lãi và chứng từ riêng. |
| Lãi dồn tích không khớp với gốc còn lại | Đối chiếu kỳ tính lãi, ngày hiệu lực và lần rút trước | Điều chỉnh theo từng giai đoạn, không tính lãi trên phần gốc đã rút. |

## 9. Phân biệt gửi lại một yêu cầu rút với hai yêu cầu rút độc lập

Một yêu cầu rút trước hạn có thể được gửi lại do khách hàng không nhận được phản hồi. Ngân hàng phải nhận diện cùng một yêu cầu qua mã tham chiếu và nội dung. Hai yêu cầu có mã khác nhau, phản ánh hai quyết định rút riêng, phải được đánh giá độc lập.

### 9.1. Gửi lại cùng yêu cầu

Giả sử khách hàng gửi yêu cầu WD-100 rút 300 triệu đồng tại ngày 120. Ngân hàng đã phê duyệt, tính lãi rút trước hạn và chi 300.200.000 đồng, nhưng phản hồi về kênh số bị mất. Khách hàng gửi lại WD-100 với cùng mã và nội dung.

Kết quả đúng:

- Tra cứu trạng thái WD-100 và trả kết quả đã có.
- Không giảm gốc thêm 300 triệu đồng.
- Không trả thêm 300 triệu đồng gốc hoặc 200.000 đồng lãi.
- Không tạo thêm một chứng từ chi trả độc lập.
- Số dư gốc vẫn là 700 triệu đồng.

Nếu hệ thống chưa xác định giao dịch đã chi hay chưa, giữ trạng thái chờ xác minh và đối soát tài khoản nhận tiền, bút toán chi và trạng thái khoản tiền gửi. Không gửi lệnh chi mới bằng mã khác để thử lại.

### 9.2. Hai yêu cầu rút độc lập

Nếu khách hàng gửi WD-101 rút 100 triệu đồng và WD-102 rút 100 triệu đồng, hai mã khác nhau và là hai quyết định riêng, ngân hàng xử lý từng yêu cầu theo điều kiện sản phẩm. Nếu cả hai được chấp nhận, tổng gốc giảm 200 triệu đồng; mỗi yêu cầu có ngày hiệu lực, cách tính lãi, khoản chi và lịch sử riêng.

Không gộp hai yêu cầu chỉ vì cùng số tiền và cùng khoản tiền gửi. Ngược lại, không coi WD-100 gửi lại là yêu cầu thứ hai chỉ vì hệ thống nhận được thông điệp thêm lần nữa.

### 9.3. Hai yêu cầu độc lập cạnh tranh phần gốc còn lại

Sau khi WD-100 đã rút 300 triệu đồng, gốc còn lại là 700 triệu đồng. Nếu hai yêu cầu mới lần lượt xin rút 400 triệu và 350 triệu đồng, tổng yêu cầu là 750 triệu đồng, vượt gốc còn lại 50 triệu đồng. Ngân hàng không được chấp nhận cả hai dựa trên cùng số dư 700 triệu đồng.

Nếu yêu cầu 400 triệu được chấp nhận trước, gốc còn lại là 300 triệu; yêu cầu 350 triệu phải bị từ chối hoặc chờ xử lý theo chính sách vì vượt gốc đủ điều kiện. Nếu yêu cầu 350 triệu được chấp nhận trước, gốc còn lại là 350 triệu; yêu cầu 400 triệu không còn đủ điều kiện. Kết quả phụ thuộc thứ tự chấp nhận hợp lệ và điều kiện sản phẩm, nhưng tổng gốc đã rút và đang dành cho các yêu cầu không được vượt gốc đủ điều kiện.

## 10. Tải cao, độ trễ và đối soát giao dịch chưa rõ kết quả

Khi nhiều yêu cầu rút trước hạn phát sinh cùng lúc, ngân hàng phải duy trì tính đúng của gốc còn lại, lãi từng phần và số tiền đã chi. Độ trễ có thể tăng trong phạm vi SLA hoặc yêu cầu chuyển sang trạng thái chờ xử lý; không được trả tiền hai lần hoặc tính lãi trên phần gốc đã rút.

### 10.1. Độ trễ

- Xác định SLA riêng cho tiếp nhận yêu cầu, xác minh thẩm quyền, tính lãi, phê duyệt, chi trả và cập nhật gốc còn lại.
- Theo dõi P95/P99 theo loại tiền gửi, kênh yêu cầu, phương thức chi trả và loại khách hàng.
- Đo thời gian từ lúc nhận yêu cầu đến khi gốc được giảm, lãi được chốt và tiền được chuyển/chi.
- Theo dõi số yêu cầu chờ phê duyệt, yêu cầu chờ chi, giao dịch mất phản hồi và tuổi tồn đọng đối soát.
- Khi tải cao, ưu tiên theo SLA và mức độ khẩn cấp nhưng không bỏ qua kiểm tra quyền, điều kiện rút và số gốc còn lại.

Ngưỡng thời gian cụ thể phải được thống nhất theo SLA của ngân hàng và sản phẩm. Không dùng một chỉ tiêu chung cho yêu cầu rút tại quầy, rút trên ngân hàng số và khoản tiền gửi đang bị cầm cố.

### 10.2. Tính đúng của gốc và lãi

Trong xử lý đồng thời, cần bảo đảm:

- Một mã yêu cầu gửi lại nhiều lần chỉ làm giảm gốc và chi tiền một lần.
- Hai yêu cầu độc lập được tính riêng nhưng phải kiểm tra tổng gốc còn đủ điều kiện sau từng yêu cầu.
- Lãi phần rút trước hạn được tính theo đúng số ngày và lãi suất áp dụng cho phần đó.
- Lãi phần còn lại chỉ tính trên số gốc còn tồn tại sau các lần rút và theo đúng điều kiện hợp đồng.
- Không tính lãi tiếp trên phần gốc đã chi.
- Điều chỉnh lãi dồn tích phải khớp giữa lãi đã ghi nhận, lãi được hưởng và lãi đã trả.
- Tổng gốc đã trả, gốc còn lại và gốc đang dành cho yêu cầu hợp lệ phải đối chiếu được với gốc ban đầu.
- Mỗi khoản chi có một mã giao dịch, chứng từ và bút toán riêng.

### 10.3. Đối soát khi kết quả chi trả chưa rõ

Nếu ngân hàng đã chấp nhận yêu cầu nhưng mất phản hồi từ hệ thống chi trả, cần tra cứu theo mã yêu cầu gốc và đối chiếu:

1. Hồ sơ tiền gửi, gốc ban đầu, gốc còn lại và điều kiện rút.
2. Yêu cầu rút, người yêu cầu, chữ ký/phê duyệt và nội dung số tiền.
3. Phép tính lãi phần rút, phần lãi điều chỉnh và lãi còn phải trả.
4. Bút toán giảm gốc, bút toán lãi và tài khoản nhận tiền.
5. Trạng thái lệnh chi tại hệ thống thanh toán/ngân hàng nhận.

Nếu chưa xác định tiền đã đến người nhận hay chưa, không gửi một lệnh chi mới bằng mã khác và không giảm gốc lần hai. Giữ trạng thái chờ xác minh, có người phụ trách và thời hạn xử lý. Khi xác định đã chi, trả kết quả của giao dịch gốc; nếu chưa chi và yêu cầu còn hiệu lực, tiếp tục xử lý theo cùng mã; nếu thất bại cuối cùng, xử lý hoàn/khôi phục trạng thái theo quy tắc sản phẩm và bút toán đã phát sinh.

### 10.4. Đối soát cuối ngày

Đối soát cần so sánh ít nhất bốn lớp:

- Hợp đồng tiền gửi và số gốc còn lại theo sổ tiền gửi.
- Yêu cầu rút, phê duyệt, ngày hiệu lực và phép tính lãi.
- Lệnh chi, tài khoản nhận, trạng thái thanh toán và chứng từ khách hàng.
- Bút toán giảm gốc, lãi phải trả, chi phí lãi, tiền mặt/tài khoản thanh toán và số dư sau giao dịch.

Các sai lệch cần được đưa vào danh sách tồn đọng, ví dụ: gốc đã giảm nhưng lệnh chi chưa rõ; lệnh chi thành công nhưng gốc chưa giảm; lãi đã trả khác phép tính; lãi tiếp tục chạy trên phần gốc đã rút; hoặc cùng mã yêu cầu tạo hai khoản chi. Mỗi mục cần có mã tiền gửi, mã yêu cầu, số tiền, loại tiền, thời điểm, trạng thái, người xử lý và hạn xử lý.

Không tạo bút toán điều chỉnh chỉ để làm số dư gốc hoặc tổng chi trả khớp với báo cáo. Phải xác định sự kiện kinh tế, trạng thái chi trả và phép tính lãi đúng trước khi điều chỉnh.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để xác nhận việc lập dòng tiền cho khoản gửi có rút một phần. Lãi suất, quy ước ngày, giới hạn rút, phí và thời hạn phải thay bằng điều khoản sản phẩm và chính sách thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| TD-01 | Gửi 1 tỷ đồng, kỳ hạn 360 ngày, lãi suất 6%, quy ước 360 ngày | Gốc ban đầu 1 tỷ; lãi dự kiến nếu giữ toàn bộ đến hạn là 60 triệu đồng. |
| TD-02 | Rút 300 triệu tại ngày 120, lãi suất rút trước hạn 0,2% | Lãi phần rút là 200.000 đồng; tiền chi trước phí/thuế là 300.200.000 đồng. |
| TD-03 | Đã tích lũy 20 triệu lãi theo lãi suất hợp đồng đến ngày 120 | Điều chỉnh giảm 5,8 triệu trên phần 300 triệu rút; giữ 14 triệu lãi tích lũy trên phần 700 triệu. |
| TD-04 | Phần gốc còn lại 700 triệu giữ nguyên 6% trong 360 ngày theo giả định hợp đồng | Lãi phần còn lại là 42 triệu đồng. |
| TD-05 | Lập lịch dòng tiền khách hàng | Ngày 0: -1 tỷ; ngày 120: +300,2 triệu; ngày 360: +742 triệu. |
| TD-06 | Cộng gốc đã trả tại ngày 120 và ngày 360 | Tổng gốc bằng 1 tỷ; không thiếu hoặc trả trùng gốc. |
| TD-07 | Cộng lãi phần rút và phần còn lại | Tổng lãi 42,2 triệu đồng trước phí/thuế. |
| TD-08 | Sản phẩm không cho phép rút một phần | Từ chối rút một phần hoặc xử lý tất toán toàn bộ theo yêu cầu và quy tắc mới. |
| TD-09 | Số tiền rút làm phần còn lại thấp hơn mức duy trì tối thiểu | Không chấp nhận nếu vi phạm điều kiện; thông báo số tiền hợp lệ hoặc yêu cầu mới. |
| TD-10 | Khoản tiền gửi đang cầm cố/phong tỏa | Không rút nếu chưa có chấp thuận/căn cứ giải tỏa cần thiết. |
| TD-11 | Người yêu cầu rút không có quyền trên khoản tiền gửi | Từ chối/chờ bổ sung; không giảm gốc hoặc chi tiền. |
| TD-12 | Phần còn lại có điều kiện lãi suất/kỳ hạn khác theo hợp đồng | Tính theo điều kiện thực tế; không áp mặc định lãi suất ban đầu. |
| TD-13 | Quy ước tính lãi là Actual/365 thay vì 360 | Tính lại theo số ngày thực tế và mẫu số 365; không dùng kết quả của ví dụ 360 ngày. |
| TD-14 | Đã trả lãi định kỳ trước ngày rút | Đối chiếu lãi đã trả và điều khoản điều chỉnh; không trả trùng hoặc bỏ sót khoản thu hồi hợp lệ. |
| TD-15 | Cùng mã WD-100 được gửi lại sau khi đã chi | Chỉ một lần giảm gốc 300 triệu và một lần chi 300,2 triệu; trả trạng thái giao dịch gốc. |
| TD-16 | Hai yêu cầu độc lập WD-101 và WD-102 mỗi yêu cầu 100 triệu | Xử lý riêng; tổng gốc giảm 200 triệu nếu cả hai hợp lệ và đủ điều kiện. |
| TD-17 | Gốc còn 700 triệu; hai yêu cầu độc lập 400 triệu và 350 triệu cùng đến | Không chấp nhận cả hai; tổng gốc rút không vượt gốc còn đủ điều kiện. |
| TD-18 | Mất phản hồi sau khi gửi lệnh chi | Tra cứu cùng mã gốc; không chi lần hai hoặc giảm gốc lần hai. |
| TD-19 | Lệnh chi thất bại cuối cùng sau khi đã dành gốc | Khôi phục phần gốc/giải phóng khoản dành theo quy trình; điều chỉnh lãi và trạng thái tương ứng. |
| TD-20 | Bút toán tại ngày 120 | Giảm nghĩa vụ tiền gửi 300 triệu; trả 200.000 đồng lãi; điều chỉnh 5,8 triệu lãi tích lũy nếu đã ghi nhận theo 6%. |
| TD-21 | Bút toán đáo hạn ngày 360 | Chi 700 triệu gốc và 42 triệu lãi; gốc và lãi phải trả của khoản tiền gửi về 0. |
| TD-22 | Tải cao với nhiều yêu cầu rút trên cùng khoản tiền gửi | Báo cáo P95/P99 theo SLA; gốc và lãi không bị tính lặp hoặc âm ngoài điều kiện sản phẩm. |
| TD-23 | Đối soát cuối ngày có lệnh chi chưa rõ kết quả | Có mã yêu cầu, gốc, lãi, trạng thái chi, người phụ trách và hạn xử lý; không tự tạo lệnh chi thay thế. |
| TD-24 | Phát hiện lãi đang tiếp tục tích lũy trên phần gốc đã rút | Dừng tính lãi trên phần đã rút từ ngày hiệu lực; điều chỉnh dồn tích theo chứng từ. |

### 11.1. Tự đối chiếu kết quả tình huống

Với khoản TD-2026-001:

1. Gốc ban đầu: 1.000.000.000 đồng.
2. Rút trước hạn ngày 120: 300.000.000 đồng.
3. Gốc còn lại sau rút: 700.000.000 đồng.
4. Lãi phần rút trước hạn: 200.000 đồng.
5. Lãi phần còn lại đến ngày 360: 42.000.000 đồng.
6. Tiền chi ngày 120: 300.200.000 đồng.
7. Tiền chi ngày 360: 742.000.000 đồng.
8. Tổng tiền nhận lại: 1.042.200.000 đồng, trong đó 1 tỷ đồng là gốc và 42,2 triệu đồng là lãi.

Nếu kết quả tính ra khác, cần kiểm tra lại số ngày, mẫu số tính lãi, lãi suất rút trước hạn, điều kiện phần còn lại và việc lãi đã được trả định kỳ hay chưa. Không điều chỉnh số gốc để bù một sai lệch lãi.

## 12. Checklist lập dòng tiền cho khoản gửi rút một phần

Trước khi xác nhận yêu cầu và lập lịch chi trả, người xử lý cần kiểm tra:

- [ ] Đã xác minh đúng chủ sở hữu và người có quyền yêu cầu rút.
- [ ] Hợp đồng/sản phẩm cho phép rút trước hạn một phần.
- [ ] Số tiền rút, số dư tối thiểu và số lần rút nằm trong giới hạn.
- [ ] Khoản tiền gửi không bị cầm cố, phong tỏa hoặc có hạn chế chưa được giải quyết.
- [ ] Đã xác định ngày gửi, ngày rút, ngày đáo hạn và quy ước tính lãi.
- [ ] Đã tách gốc rút trước hạn khỏi gốc còn lại.
- [ ] Đã áp dụng đúng lãi suất cho phần rút và phần tiếp tục duy trì.
- [ ] Đã đối chiếu lãi đã tích lũy/đã trả và tính khoản điều chỉnh nếu có.
- [ ] Lịch dòng tiền thể hiện riêng ngày rút và ngày đáo hạn.
- [ ] Số tiền thực chi khớp với gốc, lãi, phí, thuế và khoản khấu trừ.
- [ ] Bút toán giảm gốc, lãi phải trả và tiền chi cân bằng, có tham chiếu.
- [ ] Yêu cầu gửi lại không tạo lần chi hoặc lần giảm gốc thứ hai.
- [ ] Hai yêu cầu độc lập được tính riêng và không vượt tổng gốc đủ điều kiện.
- [ ] Giao dịch chưa rõ kết quả có trạng thái chờ, người xử lý và thời hạn đối soát.

Một lịch dòng tiền chỉ được coi là hoàn tất khi gốc đã rút, gốc còn lại, lãi từng phần, các khoản chi và bút toán khớp nhau tại từng mốc. Nếu thiếu điều khoản về rút một phần hoặc cách tính lãi phần còn lại, phải dừng xác nhận và làm rõ điều kiện sản phẩm; không tự áp dụng giả định của bài thực hành cho hợp đồng thật.
