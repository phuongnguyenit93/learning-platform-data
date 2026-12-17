# Dựng bảng số dư sau chuỗi nộp tiền, chuyển tiền và thu phí

Bài thực hành yêu cầu dựng lại số dư tài khoản sau một chuỗi nghiệp vụ tiền gửi và thanh toán. Người phân tích phải theo dõi riêng số dư của từng khách hàng, phí dịch vụ, thuế trên phí và nghĩa vụ thanh toán liên ngân hàng. Mỗi giao dịch có mã tham chiếu và bút toán riêng; việc khách hàng gửi lại một yêu cầu do timeout không được làm phát sinh lần ghi Nợ thứ hai.

Tình huống dùng hai tài khoản thanh toán tại cùng ngân hàng và một người thụ hưởng ở ngân hàng khác. Trong chuỗi có nộp tiền mặt, chuyển tiền nội bộ, chuyển liên ngân hàng, thu phí và một lần retry cùng mã. Sau đó khách hàng tạo một lệnh mới độc lập đến cùng người thụ hưởng. Người học cần xác định số dư sau từng sự kiện, tổng phí/thuế, số tiền còn phải thanh toán và kết quả sau khi đối tác quyết toán.

Các số liệu, mức phí và thuế dưới đây là giả định phục vụ bài tập. Khi áp dụng vào sản phẩm thực tế, phải dùng biểu phí, thuế suất, điều khoản tài khoản và quy tắc ghi sổ của ngân hàng.

## 1. Mục tiêu nghiệp vụ

Sau khi hoàn thành tình huống, cần xác định được:
- Số dư đầu kỳ và số dư sau từng giao dịch của từng tài khoản khách hàng.
- Số tiền khách hàng thực sự bị ghi Nợ, gồm cả phí và thuế.
- Số tiền người thụ hưởng nội bộ được ghi Có.
- Số tiền ngân hàng còn phải trả qua clearing trước khi đối tác quyết toán.
- Tác động của retry cùng mã và một lệnh mới độc lập.
- Bút toán Nợ/Có của từng nghiệp vụ.
- Số dư cuối cùng sau khi các lệnh liên ngân hàng được quyết toán.

## 2. Phạm vi và giả định

Ngân hàng A cung cấp hai tài khoản thanh toán VND:

| Thông tin | Tài khoản A-001 | Tài khoản B-002 |
|---|---:|---:|
| Chủ tài khoản | Khách hàng An | Khách hàng Bình |
| Số dư sổ đầu kỳ | 20.000.000 đồng | 3.000.000 đồng |
| Khoản phong tỏa đầu kỳ | 0 đồng | 0 đồng |
| Khoản giữ đầu kỳ | 0 đồng | 0 đồng |
| Số dư khả dụng đầu kỳ | 20.000.000 đồng | 3.000.000 đồng |

Người thụ hưởng X có tài khoản tại ngân hàng P. Ngân hàng A chỉ theo dõi lệnh chuyển và tài khoản thanh toán/clearing của mình; không quản lý số dư tiền gửi của X.

Giả định chung:
- Tất cả số tiền tính bằng VND.
- Không có lãi tiền gửi, lãi vay hoặc giao dịch nào khác trong kỳ.
- Không có phong tỏa, khoản giữ, thấu chi hoặc hạn mức tín dụng.
- Số dư khả dụng bằng số dư sổ sau khi mỗi giao dịch đã ghi sổ, vì không còn khoản giữ hoặc hạn chế khác.
- Phí được thu cùng lúc với giao dịch.
- Thuế trên phí giả định là 10% của phí dịch vụ.
- Nộp tiền mặt vào A-001 không thu phí.
- Chuyển nội bộ có phí 5.000 đồng/lệnh và thuế 500 đồng/lệnh.
- Chuyển liên ngân hàng có phí 10.000 đồng/lệnh và thuế 1.000 đồng/lệnh.
- Khi ngân hàng A chấp nhận lệnh liên ngân hàng trong tình huống này, tài khoản khách hàng được ghi Nợ và tài khoản phải trả thanh toán/clearing được ghi Có. Khi P quyết toán, ngân hàng A ghi Nợ clearing và ghi Có tài khoản Nostro.
- Retry cùng mã và cùng nội dung chỉ tra cứu trạng thái lệnh gốc; không tạo thêm giao dịch, khoản giữ, phí hoặc bút toán.

## 3. Biểu phí dùng trong bài

| Loại giao dịch | Tiền gốc | Phí dịch vụ | Thuế trên phí | Biến động tài khoản khách hàng |
|---|---:|---:|---:|---:|
| Nộp tiền mặt vào tài khoản | 10.000.000 | 0 | 0 | +10.000.000 vào A-001 |
| Chuyển nội bộ A-001 sang B-002 | 8.000.000 | 5.000 | 500 | -8.005.500 tại A-001 |
| Chuyển liên ngân hàng TRF-101 | 6.000.000 | 10.000 | 1.000 | -6.011.000 tại A-001 |
| Chuyển liên ngân hàng TRF-102 | 2.000.000 | 10.000 | 1.000 | -2.011.000 tại A-001 |

Công thức áp dụng cho mỗi lệnh chuyển:

**Tổng ghi Nợ tài khoản nguồn = Tiền gốc chuyển + Phí dịch vụ + Thuế trên phí.**

Phí và thuế không được cộng vào số tiền người nhận nếu chỉ thị chuyển quy định người nhận nhận đúng tiền gốc.

## 4. Dữ liệu giao dịch theo trình tự thời gian

| Thứ tự | Thời điểm | Mã giao dịch | Sự kiện | Chi tiết |
|---|---|---|---|---|
| 1 | 08:30 | DEP-001 | An nộp tiền mặt vào A-001 | Nộp 10.000.000 đồng; không thu phí. |
| 2 | 08:45 | INT-201 | An chuyển nội bộ sang B-002 | Chuyển 8.000.000 đồng; phí 5.000; thuế 500. |
| 3 | 09:10 | TRF-101 | An chuyển liên ngân hàng cho X | Chuyển 6.000.000 đồng; phí 10.000; thuế 1.000; ngân hàng A ghi Nợ khách hàng và ghi Có clearing. |
| 4 | 09:11 | TRF-101 | Kênh bị timeout sau khi gửi | Không nhận được phản hồi cuối từ P; trạng thái trên kênh là chưa rõ kết quả. |
| 5 | 09:12 | TRF-101 | An gửi lại cùng yêu cầu | Cùng mã và nội dung; ngân hàng tra cứu lệnh gốc, trả trạng thái đã ghi Nợ tại ngân hàng và đang chờ quyết toán tại P. |
| 6 | 09:20 | TRF-102 | An tạo lệnh mới độc lập cho X | Chuyển thêm 2.000.000 đồng; mã riêng, chỉ thị riêng, được xác thực riêng; phí 10.000; thuế 1.000. |
| 7 | 10:00 | SET-001 | P xác nhận quyết toán hai lệnh | TRF-101 và TRF-102 đã quyết toán; tổng tiền chuyển là 8.000.000 đồng. |

Lưu ý khi đọc trình tự:
- TRF-101 đã được ngân hàng A ghi Nợ và tạo nghĩa vụ clearing trước khi kênh timeout.
- Lần gửi lại lúc 09:12 là retry cùng mã, không phải lệnh chuyển mới.
- TRF-102 là chỉ thị độc lập vì có mã riêng và khách hàng xác nhận riêng, dù cùng người thụ hưởng X.
- SET-001 chỉ tất toán nghĩa vụ clearing; không ghi Nợ khách hàng lần nữa.

## 5. Yêu cầu thực hành

Từ dữ liệu đã cho, hãy lập bảng theo dõi tối thiểu các cột sau:

| Thứ tự | Mã giao dịch/sự kiện | Phát sinh tài khoản A-001 | Số dư A-001 sau giao dịch | Phát sinh tài khoản B-002 | Số dư B-002 sau giao dịch | Clearing còn phải trả |
|---|---|---:|---:|---:|---:|---:|
| Đầu kỳ | Số dư đầu kỳ | | | | | |
| 1 | DEP-001 | | | | | |
| 2 | INT-201 | | | | | |
| 3 | TRF-101 | | | | | |
| 4 | Retry TRF-101 | | | | | |
| 5 | TRF-102 | | | | | |
| 6 | SET-001 | | | | | |

Cần trả lời thêm:
1. Sau DEP-001, số dư sổ và số dư khả dụng của An là bao nhiêu?
2. Sau INT-201, An bị ghi Nợ tổng cộng bao nhiêu; Bình được ghi Có bao nhiêu?
3. TRF-101 làm số dư An thay đổi thế nào và clearing tăng bao nhiêu?
4. Lần retry TRF-101 có làm thay đổi số dư An, phí hoặc clearing không? Vì sao?
5. TRF-102 có được ghi nhận là giao dịch thứ hai không? Căn cứ nào để phân biệt với retry?
6. Sau TRF-102, tổng phí dịch vụ và tổng thuế đã thu là bao nhiêu?
7. Trước SET-001, clearing còn phải trả bao nhiêu?
8. Sau SET-001, clearing còn bao nhiêu và số dư hai khách hàng có thay đổi thêm không?
9. Tổng số tiền An bị ghi Nợ từ hai lệnh liên ngân hàng là bao nhiêu?
10. Những mã giao dịch và chứng từ nào cần được lưu để đối soát cuối ngày?

## 6. Mẫu bút toán cần dựng

Hãy lập riêng từng bộ bút toán cho:
- DEP-001: nhận tiền mặt và ghi Có tiền gửi An.
- INT-201: ghi Nợ tiền gửi An; ghi Có tiền gửi Bình; ghi nhận phí và thuế.
- TRF-101: ghi Nợ tiền gửi An; ghi Có clearing; ghi nhận phí và thuế.
- TRF-102: ghi Nợ tiền gửi An; ghi Có clearing; ghi nhận phí và thuế.
- SET-001: tất toán clearing và giảm tiền gửi thanh toán tại P (Nostro).

Mỗi bộ bút toán phải thể hiện tài khoản, số tiền Nợ, số tiền Có và tổng Nợ/Có. Không tạo bút toán cho lần retry TRF-101 vì lần gửi lại chỉ tra cứu trạng thái giao dịch gốc.

## 7. Tự đối chiếu kết quả

Phần này là đáp án kiểm tra sau khi người học đã tự lập bảng.

### 7.1. Bảng số dư sau từng sự kiện

| Sự kiện | Phát sinh A-001 | Số dư A-001 | Phát sinh B-002 | Số dư B-002 | Clearing còn phải trả |
|---|---:|---:|---:|---:|---:|
| Đầu kỳ | — | 20.000.000 | — | 3.000.000 | 0 |
| DEP-001 | +10.000.000 | 30.000.000 | 0 | 3.000.000 | 0 |
| INT-201 | -8.005.500 | 21.994.500 | +8.000.000 | 11.000.000 | 0 |
| TRF-101 | -6.011.000 | 15.983.500 | 0 | 11.000.000 | 6.000.000 |
| Retry TRF-101 | 0 | 15.983.500 | 0 | 11.000.000 | 6.000.000 |
| TRF-102 | -2.011.000 | 13.972.500 | 0 | 11.000.000 | 8.000.000 |
| SET-001 | 0 | 13.972.500 | 0 | 11.000.000 | 0 |

Vì không có khoản giữ, phong tỏa hoặc thấu chi trong tình huống, số dư khả dụng sau mỗi giao dịch bằng số dư sổ tương ứng.

Kết quả:
- An bắt đầu với 20.000.000 đồng.
- An nộp thêm 10.000.000 đồng.
- An chuyển nội bộ và bị ghi Nợ 8.005.500 đồng.
- An chuyển liên ngân hàng hai lệnh độc lập, bị ghi Nợ tổng cộng 8.022.000 đồng.
- An kết thúc với 13.972.500 đồng.
- Bình bắt đầu với 3.000.000 đồng, nhận 8.000.000 đồng và kết thúc với 11.000.000 đồng.
- Clearing tăng 6.000.000 đồng sau TRF-101, không tăng khi retry, tăng thêm 2.000.000 đồng sau TRF-102 và về 0 sau settlement.

### 7.2. Bút toán DEP-001

Ngân hàng nhận 10.000.000 đồng tiền mặt và tăng nghĩa vụ tiền gửi đối với An:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền mặt tại quỹ | 10.000.000 | |
| Tiền gửi khách hàng A-001 | | 10.000.000 |
| **Tổng** | **10.000.000** | **10.000.000** |

### 7.3. Bút toán INT-201

An chuyển 8.000.000 đồng cho Bình. Phí là 5.000 đồng, thuế là 500 đồng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 8.005.500 | |
| Tiền gửi khách hàng B-002 | | 8.000.000 |
| Thu nhập phí dịch vụ | | 5.000 |
| Thuế phải nộp trên phí | | 500 |
| **Tổng** | **8.005.500** | **8.005.500** |

An bị ghi Nợ 8.005.500 đồng; Bình được ghi Có đúng 8.000.000 đồng. Phí và thuế là hai thành phần riêng.

### 7.4. Bút toán TRF-101

An chuyển 6.000.000 đồng ra ngân hàng P. Ngân hàng A ghi Nợ An và ghi nhận nghĩa vụ thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 6.011.000 | |
| Phải trả thanh toán/clearing | | 6.000.000 |
| Thu nhập phí dịch vụ | | 10.000 |
| Thuế phải nộp trên phí | | 1.000 |
| **Tổng** | **6.011.000** | **6.011.000** |

Sau bút toán này, An còn 15.983.500 đồng và clearing còn phải trả 6.000.000 đồng.

Khi kênh timeout và An gửi lại cùng mã TRF-101, ngân hàng tra cứu giao dịch gốc và trả trạng thái đã ghi Nợ tại ngân hàng, đang chờ quyết toán tại P. Đây chưa phải xác nhận quyết toán cuối cùng. Không có bút toán mới, không ghi Nợ thêm 6.011.000 đồng và không thu thêm phí/thuế.

### 7.5. Bút toán TRF-102

TRF-102 là một lệnh mới độc lập, được khách hàng xác thực riêng, chuyển thêm 2.000.000 đồng cho X:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A-001 | 2.011.000 | |
| Phải trả thanh toán/clearing | | 2.000.000 |
| Thu nhập phí dịch vụ | | 10.000 |
| Thuế phải nộp trên phí | | 1.000 |
| **Tổng** | **2.011.000** | **2.011.000** |

Sau TRF-102:
- An còn 13.972.500 đồng.
- Clearing còn phải trả 8.000.000 đồng.
- Phí dịch vụ lũy kế là 25.000 đồng.
- Thuế trên phí lũy kế là 2.500 đồng.

### 7.6. Bút toán SET-001

P xác nhận hai lệnh đã quyết toán. Ngân hàng A tất toán tổng clearing 8.000.000 đồng và ghi giảm tài sản Nostro:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/clearing | 8.000.000 | |
| Tiền gửi thanh toán tại P (Nostro) | | 8.000.000 |
| **Tổng** | **8.000.000** | **8.000.000** |

SET-001 không ghi Nợ An thêm lần nữa và không làm thay đổi số dư B-002. Nó chỉ tất toán nghĩa vụ thanh toán đã được ghi nhận khi hai lệnh liên ngân hàng được chấp nhận.

### 7.7. Tổng hợp phí, thuế và số dư cuối

| Chỉ tiêu | Số tiền |
|---|---:|
| Phí chuyển nội bộ INT-201 | 5.000 |
| Phí chuyển liên ngân hàng TRF-101 | 10.000 |
| Phí chuyển liên ngân hàng TRF-102 | 10.000 |
| **Tổng phí dịch vụ** | **25.000** |
| Thuế trên phí INT-201 | 500 |
| Thuế trên phí TRF-101 | 1.000 |
| Thuế trên phí TRF-102 | 1.000 |
| **Tổng thuế trên phí** | **2.500** |
| **Tổng phí và thuế An đã trả** | **27.500** |

| Tài khoản/đối tượng | Số dư đầu kỳ | Biến động ròng | Số dư cuối kỳ |
|---|---:|---:|---:|
| Tiền gửi An (A-001) | 20.000.000 | -6.027.500 | 13.972.500 |
| Tiền gửi Bình (B-002) | 3.000.000 | +8.000.000 | 11.000.000 |
| Phải trả thanh toán/clearing | 0 | +8.000.000 - 8.000.000 | 0 |
| Thu nhập phí dịch vụ phát sinh | 0 | +25.000 | 25.000 |
| Thuế phải nộp trên phí phát sinh | 0 | +2.500 | 2.500 |

Kiểm tra biến động tài khoản An:

20.000.000 + 10.000.000 − 8.005.500 − 6.011.000 − 2.011.000 = 13.972.500 đồng.

Kiểm tra clearing:

0 + 6.000.000 + 2.000.000 − 8.000.000 = 0 đồng.

Tổng Nợ và Có của từng bộ bút toán đều bằng nhau. Retry TRF-101 không xuất hiện như một phát sinh mới trong bảng số dư hoặc tổng phí.

## 8. Hồ sơ cần lưu để đối soát

| Mã | Chứng từ/dữ liệu cần có | Mục đích |
|---|---|---|
| DEP-001 | Phiếu nộp tiền, chứng từ kiểm đếm, bút toán tiền mặt và tiền gửi. | Chứng minh tiền mặt đã nhận và tài khoản An được ghi Có 10 triệu. |
| INT-201 | Chỉ thị chuyển nội bộ, xác thực, biểu phí, bút toán và lịch sử số dư A/B. | Chứng minh An bị ghi Nợ 8.005.500, Bình được ghi Có 8 triệu. |
| TRF-101 | Chỉ thị gốc, mã tham chiếu đối tác, phản hồi gửi, timeout, lần retry và bút toán clearing. | Chứng minh retry chỉ tra cứu cùng giao dịch, không ghi Nợ lần hai. |
| TRF-102 | Chỉ thị mới, xác thực riêng, mã tham chiếu riêng, bút toán và phí. | Chứng minh đây là giao dịch độc lập thứ hai. |
| SET-001 | Báo cáo settlement/sao kê P, danh sách TRF-101 và TRF-102, bút toán Nostro/clearing. | Chứng minh 8 triệu đã quyết toán và clearing về 0. |

Khi đối soát, phải nối mã nội bộ với mã đối tác và settlement reference. Không ghép chỉ bằng số tiền 6 triệu hoặc 2 triệu vì các giao dịch khác có thể cùng giá trị.

## 9. Điểm kiểm soát nghiệp vụ cần đánh giá

- Nộp tiền chỉ được ghi Có khi ngân hàng xác nhận đã nhận tiền mặt theo quy trình.
- Chuyển nội bộ ghi Nợ nguồn và ghi Có người nhận đúng một lần.
- Phí và thuế được tính theo từng lệnh, không thu lại do retry.
- Chuyển liên ngân hàng ghi nhận clearing trước khi tất toán theo xác nhận settlement.
- Timeout không phải bằng chứng giao dịch thất bại.
- Retry cùng mã và cùng nội dung không tạo thêm khoản ghi Nợ, phí hoặc bút toán.
- Lệnh mới có mã riêng và xác thực riêng được xử lý như giao dịch độc lập.
- Số dư khả dụng phải được kiểm tra cùng các khoản giữ, phong tỏa và hạn mức nếu tình huống có phát sinh.
- Mỗi bộ bút toán phải cân bằng; số dư sổ phụ phải khớp biến động GL.
- Đối soát cuối ngày phải chỉ ra lệnh nào settled, pending, returned hoặc chưa rõ kết quả.

## 10. Tiêu chí nghiệm thu

| Tình huống | Kết quả phải đạt |
|---|---|
| Nộp 10 triệu vào A-001 | Số dư A tăng từ 20 triệu lên 30 triệu; Nợ tiền mặt/Có tiền gửi 10 triệu. |
| Chuyển nội bộ 8 triệu | A giảm 8.005.500; B tăng đúng 8 triệu; phí 5.000 và thuế 500 được tách riêng. |
| Chuyển TRF-101 6 triệu | A giảm 6.011.000; clearing tăng 6 triệu; phí 10.000 và thuế 1.000. |
| Retry TRF-101 | Không phát sinh biến động số dư, phí, thuế hoặc clearing. |
| Chuyển TRF-102 2 triệu | A giảm thêm 2.011.000; clearing tăng thêm 2 triệu; đây là giao dịch độc lập. |
| Settlement hai lệnh | Clearing giảm 8 triệu về 0; Nostro giảm 8 triệu; số dư khách hàng không thay đổi thêm. |
| Tổng phí | Đúng 25.000 đồng. |
| Tổng thuế | Đúng 2.500 đồng theo giả định bài tập. |
| Số dư An cuối kỳ | Đúng 13.972.500 đồng. |
| Số dư Bình cuối kỳ | Đúng 11.000.000 đồng. |
| Tổng Nợ/Có | Từng bộ bút toán cân bằng. |
| Đối soát cuối ngày | TRF-101 và TRF-102 có hai mã riêng; retry TRF-101 không bị ghi nhận thành giao dịch mới; clearing khớp xác nhận P. |

Nghiệm thu chỉ đạt khi bảng số dư phản ánh đúng từng sự kiện; tiền gốc, phí và thuế không bị gộp sai; retry không làm phát sinh lần ghi Nợ thứ hai; lệnh độc lập vẫn được ghi nhận riêng; clearing chỉ được tất toán khi có xác nhận quyết toán; và toàn bộ số dư cuối kỳ có thể tính lại từ số dư đầu kỳ cùng các bút toán có chứng từ.
