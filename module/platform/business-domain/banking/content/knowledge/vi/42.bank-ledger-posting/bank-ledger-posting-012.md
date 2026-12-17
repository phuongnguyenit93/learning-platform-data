# Số dư sổ chi tiết và số dư tài khoản tổng hợp

Ngân hàng theo dõi một nghiệp vụ trên nhiều lớp sổ. Sổ chi tiết ghi số dư theo từng khách hàng, tài khoản tiền gửi, khoản vay, hợp đồng, giao dịch hoặc loại nghĩa vụ. Sổ cái tổng hợp ghi nhận giá trị kế toán theo tài khoản tổng hợp và phạm vi báo cáo. Số dư hai lớp phải đối chiếu được, nhưng chỉ có thể so sánh khi cùng pháp nhân, đồng tiền, sản phẩm, ngày hạch toán và phạm vi tài khoản.

Ví dụ, sổ chi tiết tiền gửi có ba khách hàng với số dư lần lượt 100 triệu, 250 triệu và 150 triệu VND. Tổng nghĩa vụ tiền gửi của ba khách hàng là 500 triệu VND. Tài khoản kiểm soát tiền gửi khách hàng trên sổ cái phải phản ánh đúng 500 triệu VND Có cho cùng phạm vi. Nếu sổ chi tiết là 500 triệu nhưng sổ cái chỉ là 498 triệu, ngân hàng có chênh lệch 2 triệu cần tìm nguyên nhân; không được tự sửa số dư khách hàng hoặc ghi một bút toán cân bằng không có chứng từ chỉ để làm hai con số bằng nhau.

Bài học tập trung vào quan hệ giữa sổ chi tiết và tài khoản tổng hợp, cách số dư biến động theo bút toán, chênh lệch do thời điểm ghi nhận, đối soát cuối ngày, tài khoản chờ và xử lý giao dịch chưa rõ kết quả. Các ví dụ dùng tên tài khoản nghiệp vụ; mã tài khoản và cách ánh xạ thực tế phải theo hệ thống tài khoản và chính sách kế toán của ngân hàng.

## 1. Sổ chi tiết và sổ cái tổng hợp

### 1.1. Sổ chi tiết

Sổ chi tiết (subledger) theo dõi nghĩa vụ hoặc tài sản ở mức đối tượng nghiệp vụ. Ví dụ:

- Sổ tiền gửi theo khách hàng, tài khoản, loại tiền và sản phẩm.
- Sổ cho vay theo khách hàng, hợp đồng, khế ước, kỳ hạn và dư nợ gốc.
- Sổ lãi phải thu theo khoản vay, kỳ tính lãi và ngày đến hạn.
- Sổ lãi tiền gửi phải trả theo khách hàng, tài khoản và kỳ tính lãi.
- Sổ phí theo khách hàng, dịch vụ và giao dịch.
- Sổ thanh toán theo lệnh, mã tham chiếu, tài khoản nguồn/đích và trạng thái.

Sổ chi tiết cần giải thích được số dư của từng đối tượng hình thành từ giao dịch nào. Mỗi dòng phát sinh phải có mã giao dịch, ngày hạch toán, ngày giá trị, loại nghiệp vụ, số tiền, đồng tiền, tài khoản đối ứng và trạng thái.

### 1.2. Sổ cái tổng hợp

Sổ cái (general ledger, GL) tổng hợp phát sinh theo hệ thống tài khoản kế toán. Một tài khoản kiểm soát trên GL có thể gom số dư của hàng nghìn hoặc hàng triệu đối tượng trên sổ chi tiết.

Ví dụ:

| Sổ chi tiết tiền gửi | Số dư Có |
|---|---:|
| Khách hàng KH001 | 100.000.000 |
| Khách hàng KH002 | 250.000.000 |
| Khách hàng KH003 | 150.000.000 |
| **Tổng sổ chi tiết** | **500.000.000** |
| Tài khoản kiểm soát tiền gửi khách hàng trên GL | **500.000.000 Có** |

Tài khoản kiểm soát phải có thể truy ngược về các sổ chi tiết cấu thành số dư. Nếu ngân hàng cho phép bút toán trực tiếp vào tài khoản kiểm soát GL, các bút toán này phải được nhận diện riêng, có phê duyệt và có lý do; nếu không, tổng sổ chi tiết sẽ không giải thích được toàn bộ số dư GL.

### 1.3. Quan hệ giữa hai lớp sổ

Sổ chi tiết là nguồn giải thích số dư theo từng khách hàng/khoản vay/giao dịch. GL là lớp tổng hợp phục vụ báo cáo kế toán và tài chính. Hai lớp phải thống nhất theo phạm vi đã định nghĩa:

- Cùng pháp nhân ngân hàng hoặc đơn vị hạch toán.
- Cùng đồng tiền.
- Cùng sản phẩm/nhóm tài khoản.
- Cùng ngày hạch toán và thời điểm chốt.
- Cùng cơ sở số dư: gốc, lãi phải thu, phí, dự phòng hoặc khoản phải trả.
- Cùng trạng thái ghi nhận: đã ghi sổ, chưa ghi sổ, đang chờ hoặc đã đảo.

Không so tổng số dư khả dụng của khách hàng với tài khoản kiểm soát tiền gửi trên GL nếu khoản giữ chưa được ghi sổ. Không so dư nợ gốc với giá trị khoản vay thuần sau khi trừ dự phòng hoặc cộng/trừ phí chưa phân bổ.

## 2. Tài khoản kiểm soát và ánh xạ sổ chi tiết

Mỗi loại nghĩa vụ/tài sản cần có quy tắc ánh xạ rõ ràng từ nghiệp vụ sang tài khoản tổng hợp.

| Sổ chi tiết | Tài khoản kiểm soát GL thường tương ứng | Nhóm kế toán |
|---|---|---|
| Tiền gửi thanh toán khách hàng | Tiền gửi khách hàng – thanh toán | Nợ phải trả |
| Tiền gửi tiết kiệm/có kỳ hạn | Tiền gửi khách hàng – tiết kiệm/có kỳ hạn | Nợ phải trả |
| Dư nợ gốc cho vay | Cho vay khách hàng – dư nợ gốc | Tài sản |
| Lãi cho vay phải thu | Lãi phải thu từ cho vay | Tài sản |
| Lãi tiền gửi phải trả | Lãi phải trả cho khách hàng | Nợ phải trả |
| Phí dịch vụ phải thu | Phải thu phí dịch vụ | Tài sản |
| Thu nhập phí đã đủ điều kiện ghi nhận | Thu nhập phí dịch vụ | Thu nhập |
| Chi phí lãi tiền gửi | Chi phí lãi tiền gửi | Chi phí |
| Khoản phải trả thanh toán | Phải trả thanh toán/clearing | Nợ phải trả |
| Dự phòng tổn thất tín dụng | Dự phòng/allowance cho vay | Tài khoản điều chỉnh giảm tài sản |

Ánh xạ có thể chi tiết hơn theo đồng tiền, sản phẩm, chi nhánh, phân khúc, trạng thái khoản vay hoặc nguồn giao dịch. Không gom các số dư có bản chất khác nhau vào một tài khoản kiểm soát chỉ vì cùng liên quan đến một khách hàng.

### 2.1. Tách gốc, lãi và phí

Một khoản vay có thể có:

- Dư nợ gốc phải thu.
- Lãi trong hạn phải thu.
- Lãi quá hạn phải thu.
- Phí phải thu.
- Dự phòng tổn thất tín dụng.
- Phí/chiết khấu chưa phân bổ nếu chính sách yêu cầu theo dõi riêng.

Không đối chiếu tổng số phải thu của khách hàng với riêng tài khoản kiểm soát dư nợ gốc. Mỗi thành phần cần đối chiếu với đúng tài khoản GL tương ứng.

### 2.2. Tài khoản kiểm soát theo đồng tiền

Số dư VND, USD và các đồng tiền khác cần được theo dõi riêng. Tổng số dư theo nguyên tệ phải đối chiếu với GL cùng đồng tiền. Nếu báo cáo quy đổi sang VND, phải dùng tỷ giá và ngày đánh giá được quy định; chênh lệch tỷ giá được theo dõi riêng theo chính sách.

Không cộng trực tiếp 100 triệu VND với 10.000 USD để kết luận tổng số dư. Không lấy số quy đổi trên báo cáo quản trị để đối chiếu với số dư nguyên tệ của tài khoản kiểm soát.

## 3. Cách tính biến động số dư

Số dư đầu kỳ, phát sinh trong kỳ và số dư cuối kỳ phải được tính theo đúng bên tăng/giảm của từng nhóm tài khoản.

| Nhóm tài khoản | Công thức số dư cuối kỳ theo số dư thông thường |
|---|---|
| Tài sản có số dư Nợ | Dư Nợ đầu kỳ + phát sinh Nợ − phát sinh Có |
| Nợ phải trả có số dư Có | Dư Có đầu kỳ + phát sinh Có − phát sinh Nợ |
| Thu nhập có số dư Có | Dư Có đầu kỳ + phát sinh Có − phát sinh Nợ |
| Chi phí có số dư Nợ | Dư Nợ đầu kỳ + phát sinh Nợ − phát sinh Có |

Tài khoản điều chỉnh hoặc tài khoản có số dư ngược phải được tính theo bản chất và số dư thực tế. Không áp dụng máy móc công thức số dư thông thường cho tài khoản dự phòng, giảm trừ thu nhập hoặc tài khoản suspense có thể mang số dư hai bên.

### 3.1. Số dư tiền gửi khách hàng

Tiền gửi khách hàng là nợ phải trả của ngân hàng. Với một tài khoản khách hàng có số dư Có:

\[
Dư\ cuối = Dư\ đầu + Phát\ sinh\ Có - Phát\ sinh\ Nợ
\]

Ví dụ:

| Sự kiện | Phát sinh Có | Phát sinh Nợ | Số dư Có sau giao dịch |
|---|---:|---:|---:|
| Số dư đầu kỳ | – | – | 100.000.000 |
| Khách hàng nộp tiền | 20.000.000 | – | 120.000.000 |
| Khách hàng rút tiền | – | 30.000.000 | 90.000.000 |
| Chuyển tiền ra ngoài | – | 10.000.000 | 80.000.000 |

Số dư cuối là 100 + 20 − 30 − 10 = 80 triệu VND.

### 3.2. Số dư dư nợ cho vay

Dư nợ gốc là tài sản của ngân hàng và thường có số dư Nợ:

\[
Dư\ cuối = Dư\ đầu + Phát\ sinh\ Nợ - Phát\ sinh\ Có
\]

Ví dụ khoản vay có dư nợ đầu kỳ 1 tỷ VND, giải ngân thêm 200 triệu, thu gốc 50 triệu:

\[
1.000 + 200 - 50 = 1.150\ triệu\ VND
\]

Dư nợ gốc cuối kỳ là 1,15 tỷ VND. Thu lãi không làm giảm dư nợ gốc; lãi phải thu được theo dõi riêng.

### 3.3. Số dư GL tổng hợp

GL tổng hợp biến động từ các bút toán đã được ghi sổ. Tổng phát sinh trên GL phải khớp tổng các bút toán được chuyển từ sổ chi tiết, cộng/trừ các bút toán trực tiếp hợp lệ và các bút toán điều chỉnh có kiểm soát trong cùng phạm vi.

Một báo cáo đối chiếu phải tách được:

- Số dư đầu kỳ sổ chi tiết.
- Phát sinh sổ chi tiết đã ghi sổ.
- Phát sinh bị từ chối hoặc đang chờ.
- Bút toán tổng hợp được ghi nhận.
- Bút toán trực tiếp GL được phê duyệt.
- Số dư cuối kỳ sổ chi tiết và GL.

## 4. Ví dụ đối chiếu sổ tiền gửi cuối ngày

Giả sử đầu ngày có ba tài khoản tiền gửi khách hàng:

| Khách hàng | Số dư Có đầu ngày |
|---|---:|
| KH001 | 100.000.000 |
| KH002 | 250.000.000 |
| KH003 | 150.000.000 |
| **Tổng** | **500.000.000** |

Trong ngày phát sinh ba giao dịch:

1. KH001 nộp thêm 20.000.000 VND.
2. KH002 rút 30.000.000 VND.
3. KH003 chuyển 40.000.000 VND sang ngân hàng khác.

### 4.1. Biến động theo từng khách hàng

| Khách hàng | Đầu ngày | Phát sinh tăng tiền gửi | Phát sinh giảm tiền gửi | Cuối ngày |
|---|---:|---:|---:|---:|
| KH001 | 100.000.000 | 20.000.000 | 0 | 120.000.000 |
| KH002 | 250.000.000 | 0 | 30.000.000 | 220.000.000 |
| KH003 | 150.000.000 | 0 | 40.000.000 | 110.000.000 |
| **Tổng** | **500.000.000** | **20.000.000** | **70.000.000** | **450.000.000** |

Tổng nghĩa vụ tiền gửi cuối ngày là 450 triệu VND Có.

### 4.2. Bút toán ngân hàng

KH001 nộp tiền mặt 20 triệu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền mặt/tài sản thanh toán | 20.000.000 | |
| Tiền gửi khách hàng KH001 | | 20.000.000 |

KH002 rút tiền mặt 30 triệu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng KH002 | 30.000.000 | |
| Tiền mặt/tài sản thanh toán | | 30.000.000 |

KH003 chuyển liên ngân hàng 40 triệu. Khi ghi Nợ tài khoản khách hàng và ghi nhận khoản phải trả thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng KH003 | 40.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 40.000.000 |

Khi thanh toán qua tài khoản dự trữ/clearing:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 40.000.000 | |
| Tiền gửi/dự trữ tại ngân hàng trung ương | | 40.000.000 |

Tài khoản kiểm soát tiền gửi khách hàng biến động:

\[
500 + 20 - 30 - 40 = 450\ triệu\ VND
\]

Số dư Có của tài khoản kiểm soát trên GL phải bằng tổng số dư cuối của ba khách hàng là 450 triệu VND, nếu cùng phạm vi sản phẩm, pháp nhân, đồng tiền và thời điểm chốt.

### 4.3. Chuyển tiền nội bộ giữa hai khách hàng cùng ngân hàng

Nếu KH001 chuyển thêm 10 triệu cho KH002 trong cùng ngân hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng KH001 | 10.000.000 | |
| Tiền gửi khách hàng KH002 | | 10.000.000 |

KH001 giảm 10 triệu, KH002 tăng 10 triệu. Tổng nghĩa vụ tiền gửi của ngân hàng không đổi. Sổ chi tiết từng khách hàng thay đổi nhưng tài khoản kiểm soát tiền gửi tổng hợp không đổi về tổng giá trị.

## 5. Ví dụ đối chiếu dư nợ cho vay và lãi phải thu

Giả sử sổ chi tiết có ba khoản vay:

| Khoản vay | Dư nợ gốc đầu kỳ |
|---|---:|
| LN001 | 500.000.000 |
| LN002 | 400.000.000 |
| LN003 | 300.000.000 |
| **Tổng** | **1.200.000.000** |

Trong ngày:

- LN001 giải ngân thêm 100 triệu VND.
- LN002 thu gốc 50 triệu VND.
- LN003 không phát sinh thu/giải ngân.

Số dư cuối:

| Khoản vay | Đầu kỳ | Giải ngân | Thu gốc | Cuối kỳ |
|---|---:|---:|---:|---:|
| LN001 | 500.000.000 | 100.000.000 | 0 | 600.000.000 |
| LN002 | 400.000.000 | 0 | 50.000.000 | 350.000.000 |
| LN003 | 300.000.000 | 0 | 0 | 300.000.000 |
| **Tổng** | **1.200.000.000** | **100.000.000** | **50.000.000** | **1.250.000.000** |

Trên GL, tài khoản kiểm soát cho vay khách hàng phải có số dư Nợ gộp 1,25 tỷ VND cho đúng phạm vi.

### 5.1. Bút toán giải ngân và thu gốc

Giải ngân LN001 100 triệu vào tài khoản thanh toán tại cùng ngân hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng – dư nợ gốc | 100.000.000 | |
| Tiền gửi khách hàng | | 100.000.000 |

Thu gốc LN002 50 triệu từ tài khoản tiền gửi:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 50.000.000 | |
| Cho vay khách hàng – dư nợ gốc | | 50.000.000 |

Tổng dư nợ gốc tăng ròng 50 triệu. Nếu giải ngân ra ngân hàng khác, chân Có có thể đi qua tài khoản thanh toán/clearing thay vì tiền gửi khách hàng tại chính ngân hàng.

### 5.2. Đối chiếu lãi phải thu riêng

Giả sử lãi phải thu đầu kỳ của ba khoản vay là 12 triệu VND. Trong ngày ghi nhận thêm 3 triệu lãi phát sinh và khách hàng thanh toán 5 triệu lãi đã ghi nhận trước đó:

\[
12 + 3 - 5 = 10\ triệu\ VND
\]

Sổ chi tiết lãi phải thu cuối ngày là 10 triệu. Tài khoản kiểm soát lãi phải thu trên GL phải có số dư Nợ 10 triệu cho cùng phạm vi.

Ghi nhận lãi phát sinh:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi cho vay phải thu | 3.000.000 | |
| Thu nhập lãi cho vay | | 3.000.000 |

Thu lãi đã dự thu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 5.000.000 | |
| Lãi cho vay phải thu | | 5.000.000 |

Không ghi Có thu nhập lãi lần thứ hai khi thu 5 triệu đã dự thu. Nếu lãi chưa được ghi nhận phải thu và đủ điều kiện ghi nhận tại thời điểm thu, cách hạch toán sẽ khác theo chính sách.

## 6. Đối chiếu số dư sổ chi tiết với GL

Đối chiếu phải được thực hiện trên cùng một lát cắt dữ liệu. Ví dụ đối với tiền gửi VND của một pháp nhân ngân hàng, cùng sản phẩm và cùng ngày hạch toán:

| Chỉ tiêu | Sổ chi tiết | GL control | Chênh lệch |
|---|---:|---:|---:|
| Số dư đầu ngày | 500.000.000 | 500.000.000 | 0 |
| Phát sinh tăng nghĩa vụ tiền gửi | 20.000.000 | 20.000.000 | 0 |
| Phát sinh giảm nghĩa vụ tiền gửi | 70.000.000 | 70.000.000 | 0 |
| Số dư cuối ngày | 450.000.000 | 450.000.000 | 0 |

Nếu có chênh lệch, phải xác định phát sinh nào chưa đi qua đủ hai lớp sổ, bị ghi trùng, bị từ chối, sai ngày hoặc bị ghi trực tiếp vào GL.

### 6.1. Các chiều phải khớp

- Pháp nhân/đơn vị hạch toán.
- Đồng tiền nguyên tệ.
- Sản phẩm và loại tài khoản.
- Chi nhánh hoặc đơn vị ghi nhận nếu GL có phân đoạn này.
- Ngày hạch toán và thời điểm chốt.
- Trạng thái giao dịch.
- Loại số dư: gốc, lãi, phí, dự phòng, khoản phải trả hoặc khoản chờ.

Không so một báo cáo quản trị hợp nhất với tài khoản GL của một chi nhánh. Không so số dư tại 23:59 của sổ chi tiết với GL được chốt lúc 23:00 mà không điều chỉnh giao dịch sau giờ chốt.

### 6.2. Không dùng số dư khả dụng để đối chiếu GL

Số dư khả dụng của tài khoản tiền gửi có thể đã trừ:

- Khoản giữ cho lệnh thanh toán.
- Tiền phong tỏa hoặc ký quỹ.
- Lệnh chi đã được chấp nhận nhưng chưa ghi sổ.
- Hạn chế sử dụng theo hợp đồng hoặc yêu cầu có thẩm quyền.

Các khoản này có thể làm giảm số dư khả dụng nhưng chưa làm thay đổi số dư sổ cái. Đối chiếu GL phải dùng số dư đã ghi sổ và theo dõi khoản giữ/pending ở báo cáo riêng.

Ví dụ khách hàng có số dư sổ cái 100 triệu, hold 30 triệu:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái trên sổ chi tiết | 100.000.000 |
| Khoản giữ chưa ghi sổ | 30.000.000 |
| Số dư khả dụng | 70.000.000 |
| Số dư Có GL control tiền gửi | 100.000.000 |

Không kết luận GL lệch 30 triệu. Khoản giữ được đối chiếu với sổ quản lý hold/pending theo mã lệnh; số dư ghi sổ vẫn là 100 triệu.

## 7. Chênh lệch thường gặp giữa sổ chi tiết và GL

### 7.1. Chênh lệch do thời điểm chuyển sổ

Giao dịch đã được ghi nhận ở sổ chi tiết nhưng batch tổng hợp chưa chuyển vào GL, hoặc GL đã ghi nhận nhưng sổ chi tiết chưa cập nhật. Chênh lệch này phải có mã batch, danh sách giao dịch và thời hạn hoàn tất.

Không được xem mọi chênh lệch timing là chấp nhận được. Chỉ phân loại là timing difference khi có bằng chứng giao dịch đang ở đúng trạng thái chờ và được xử lý trong SLA.

### 7.2. Chênh lệch do ngày hạch toán và ngày giá trị

Ngày giao dịch, ngày hạch toán và ngày giá trị có thể khác nhau. Nếu một lớp sổ dùng ngày hạch toán còn lớp kia lọc theo ngày giá trị, báo cáo có thể lệch dù giao dịch không mất.

Đối chiếu phải ghi rõ:

- Ngày giờ khách hàng lập/xác nhận giao dịch.
- Ngày giờ ngân hàng chấp nhận.
- Ngày hạch toán.
- Ngày giá trị.
- Kỳ kế toán và giờ cắt.

Không tự ghi lùi ngày vào GL để khớp số dư nếu chưa có phê duyệt điều chỉnh kỳ và căn cứ kế toán.

### 7.3. Chênh lệch do bút toán trực tiếp GL

Một bút toán thủ công hoặc bút toán tổng hợp có thể ghi vào tài khoản kiểm soát mà không có dòng tương ứng trong sổ chi tiết. Điều này có thể hợp lệ trong một số trường hợp được phép, nhưng phải có:

- Mã bút toán và chứng từ.
- Lý do nghiệp vụ.
- Người lập và người phê duyệt độc lập theo thẩm quyền.
- Phạm vi tài khoản, đồng tiền và kỳ.
- Tài liệu chỉ rõ vì sao không ghi ở sổ chi tiết.
- Kế hoạch phân bổ hoặc hoàn tất nếu đây chỉ là bút toán tạm thời.

Không dùng bút toán trực tiếp GL để sửa số dư khách hàng mà không cập nhật sổ chi tiết liên quan.

### 7.4. Chênh lệch do ánh xạ sai

Giao dịch có thể được ghi vào tài khoản GL sai sản phẩm, chi nhánh, đồng tiền hoặc tài khoản đối ứng. Tổng số dư toàn ngân hàng có thể vẫn cân nhưng tài khoản kiểm soát của một sản phẩm bị lệch.

Ví dụ khoản thu gốc bị ghi Có vào tài khoản thu nhập lãi thay vì tài khoản cho vay. Cần đảo/điều chỉnh theo quy trình, đồng thời sửa ánh xạ cho giao dịch tương lai.

### 7.5. Chênh lệch do giao dịch trùng hoặc thiếu

Một giao dịch có thể chỉ ghi ở một lớp, bị ghi hai lần ở lớp còn lại hoặc bị bỏ qua khi batch lỗi. Cần so mã giao dịch gốc, mã bút toán, số tiền, đồng tiền, tài khoản và dấu thời gian. Không chỉ so tổng số tiền vì hai giao dịch khác nhau có thể có cùng giá trị.

## 8. Phân loại và xử lý khoản chênh lệch

Mỗi break cần được phân loại, có chủ sở hữu và thời hạn xử lý.

| Loại break | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Chờ chuyển batch | Sổ chi tiết đã ghi, GL chưa nhận batch | Kiểm tra trạng thái batch, gửi lại cùng mã nếu chưa ghi GL |
| GL ghi nhưng chi tiết chưa cập nhật | GL có bút toán, không tìm thấy dòng chi tiết | Tra cứu mã nguồn, kiểm tra xử lý sổ chi tiết |
| Sai tài khoản ánh xạ | Giao dịch vào sai tài khoản kiểm soát | Đảo/điều chỉnh đúng tài khoản, sửa mapping |
| Bút toán trực tiếp GL | GL có dòng không có subledger reference | Kiểm tra chứng từ, phê duyệt và tính hợp lệ |
| Sai ngày/giờ chốt | Số dư khác do phạm vi thời gian | Chạy lại cùng mốc thời gian hoặc lập bảng cut-off |
| Giao dịch trùng | Cùng chỉ thị có nhiều tác động tài chính | Xác định giao dịch gốc, đảo bút toán trùng |
| Giao dịch thiếu | Có chỉ thị và bằng chứng tiền nhưng thiếu bút toán | Xác minh trạng thái cuối, bổ sung bút toán đúng kỳ |
| Sai đồng tiền | Nguyên tệ hoặc tỷ giá không khớp | Tách nguyên tệ và quy đổi, điều chỉnh FX theo chính sách |
| Hold/pending bị đưa vào số dư ghi sổ | Số dư khả dụng bị so với GL | Tách báo cáo hold và số dư đã ghi sổ |
| Chênh lệch làm tròn | Sai số nhỏ do quy tắc làm tròn | Kiểm tra quy tắc và ngưỡng được phê duyệt; không tự xóa |

### 8.1. Ví dụ sổ chi tiết 500 triệu, GL 498 triệu

Giả sử:

- Tổng số dư Có sổ chi tiết tiền gửi: 500.000.000 VND.
- Số dư Có GL control: 498.000.000 VND.
- Chênh lệch: GL thấp hơn sổ chi tiết 2.000.000 VND.

Điều tra phát hiện một khoản nộp tiền 2 triệu đã cập nhật vào tài khoản khách hàng nhưng batch GL bị từ chối do lỗi ánh xạ. Cần:

1. Xác minh tiền đã nhận và giao dịch nộp tiền có kết quả cuối.
2. Kiểm tra mã giao dịch và mã batch bị từ chối.
3. Xác nhận chưa có bút toán GL khác ghi nhận khoản này.
4. Sửa lỗi ánh xạ hoặc xử lý batch theo quy trình.
5. Ghi nhận bút toán GL đúng tài khoản kiểm soát.
6. Chạy lại đối chiếu để xác nhận GL đạt 500 triệu.

Không ghi một bút toán Có 2 triệu vào tài khoản tiền gửi chỉ để khớp tổng nếu không xác định được giao dịch và tài khoản chi tiết liên quan.

### 8.2. Ví dụ GL 505 triệu, sổ chi tiết 500 triệu

Nếu GL cao hơn sổ chi tiết 5 triệu, có thể có bút toán trực tiếp GL, giao dịch trùng hoặc sai phân đoạn. Cần kiểm tra nhật ký bút toán thủ công, tài khoản đối ứng, người lập/duyệt và chứng từ. Nếu bút toán không hợp lệ, đảo theo quy trình; nếu hợp lệ nhưng thiếu dòng chi tiết, xác định có cần ghi chi tiết hay chuyển sang tài khoản phù hợp.

## 9. Tài khoản chờ và giao dịch chưa phân bổ

Tài khoản suspense/clearing được sử dụng để theo dõi khoản chưa thể phân loại hoặc chưa hoàn tất một chân giao dịch. Đây là trạng thái kiểm soát tạm thời, không phải nơi che giấu chênh lệch.

Mỗi khoản chờ cần có:

- Mã giao dịch gốc và mã tham chiếu đối tác.
- Tài khoản nguồn/đích và chủ thể liên quan nếu đã biết.
- Số tiền, đồng tiền và ngày giá trị.
- Nguyên nhân chưa phân bổ/chưa quyết toán.
- Ngày phát sinh và tuổi tồn.
- Đơn vị/người chịu trách nhiệm.
- Thời hạn xử lý và cấp cần báo cáo khi quá hạn.
- Bút toán đã ghi và bút toán còn thiếu.

Không được chuyển khoản chờ sang thu nhập hoặc chi phí chỉ vì đã tồn lâu. Việc xử lý phải dựa trên bản chất và chứng từ.

### 9.1. Phân biệt khoản tiền chờ với khoản chênh lệch sổ

- Tiền đã nhận nhưng chưa xác định khách hàng: có thể ghi nhận tiền và khoản phải trả/chưa phân bổ theo chính sách, sau đó phân bổ khi có bằng chứng.
- Giao dịch đã ghi Nợ khách hàng nhưng clearing chưa xác nhận: theo dõi nghĩa vụ thanh toán/tiền đang chuyển.
- Sổ chi tiết và GL lệch do batch chưa chuyển: theo dõi batch chờ, không coi đó là tiền chưa nhận.
- Giao dịch bị từ chối và tiền đã hoàn: ghi nhận hoàn/đảo theo đường đi của tiền, liên kết lệnh gốc.

### 9.2. Tuổi tồn và escalations

Khoản chờ nên được phân nhóm theo tuổi, ví dụ trong ngày, 1 ngày làm việc, 2–5 ngày và quá 5 ngày; thời hạn thực tế phải theo SLA từng loại thanh toán. Break vượt SLA cần được chuyển cấp, có nguyên nhân, người xử lý và ngày dự kiến đóng.

## 10. Ngày hạch toán, ngày giá trị và cut-off cuối ngày

Đối soát chỉ có ý nghĩa khi hai lớp sổ dùng cùng mốc thời gian.

| Mốc thời gian | Ý nghĩa |
|---|---|
| Thời điểm tạo lệnh | Khách hàng/nhân viên bắt đầu lập giao dịch |
| Thời điểm xác nhận | Chỉ thị được khách hàng hoặc người duyệt xác nhận |
| Thời điểm chấp nhận | Ngân hàng chấp nhận lệnh sau kiểm tra |
| Ngày hạch toán | Ngày ghi nhận giao dịch trên sổ kế toán |
| Ngày giá trị | Ngày có hiệu lực tính lãi/thanh toán theo quy tắc |
| Thời điểm ghi GL | Thời điểm bút toán tổng hợp được ghi vào sổ cái |
| Thời điểm quyết toán | Thời điểm nghĩa vụ thanh toán liên ngân hàng hoàn tất |

Một lệnh được xác nhận lúc 23:58 nhưng được ghi sổ sau giờ cut-off có thể thuộc ngày hạch toán kế tiếp theo quy tắc. Ngày giá trị có thể vẫn là ngày giao dịch hoặc ngày làm việc tiếp theo tùy sản phẩm. Phải áp dụng chính sách thống nhất và lưu đủ mốc thời gian.

### 10.1. Bảng cut-off

Cuối ngày, ngân hàng cần xác định:

- Lệnh đã ghi sổ trong ngày.
- Lệnh được chấp nhận nhưng chờ ghi sổ.
- Lệnh đã ghi Nợ nhưng chưa quyết toán.
- Lệnh đã bị từ chối/hoàn.
- Bút toán lãi/phí dự thu, dự chi.
- Batch sổ chi tiết đã gửi GL và kết quả nhận.
- Bút toán trực tiếp GL được phê duyệt.

Không đưa lệnh pending vào tổng giao dịch thành công. Không bỏ qua giao dịch đã ghi Nợ chỉ vì clearing chưa hoàn tất; cần trình bày riêng nghĩa vụ thanh toán đang chờ.

## 11. Đối soát nhiều lớp trong thanh toán

Đối với một lệnh chuyển tiền, ngân hàng cần nối được:

1. Chỉ thị thanh toán của khách hàng.
2. Sổ chi tiết tài khoản nguồn.
3. Bút toán GL tiền gửi khách hàng.
4. Tài khoản phải trả/clearing hoặc tài khoản thanh toán.
5. Sao kê tài khoản dự trữ/nostro.
6. Phản hồi từ hệ thống thanh toán/ngân hàng nhận.
7. Bút toán hoàn/đảo nếu giao dịch thất bại.

Một chân ghi Nợ khách hàng không đủ chứng minh giao dịch đã quyết toán. Một phản hồi từ kênh không đủ chứng minh GL đã ghi sổ. Phải đối chiếu mã tham chiếu, số tiền, đồng tiền, tài khoản, ngày giá trị và trạng thái cuối.

## 12. Retry và hai giao dịch hợp lệ cùng tác động một tài khoản

Đối soát sổ chi tiết và GL phải phân biệt việc gửi lại cùng một lệnh với hai giao dịch độc lập. Cả hai có thể mang cùng số tiền và cùng tài khoản nguồn nhưng chỉ thị và tác động tài chính khác nhau.

**Retry cùng lệnh:** cùng mã yêu cầu gốc/idempotency key, cùng tài khoản nguồn, tài khoản đích, số tiền, đồng tiền, ngày giá trị và nội dung đã xác nhận. Lần gửi lại phải truy vấn trạng thái lệnh gốc; không tạo thêm dòng ghi Nợ sổ chi tiết, bút toán GL, phí hoặc giao dịch clearing.

**Hai lệnh hợp lệ:** hai chỉ thị riêng được khách hàng xác nhận độc lập, có mã giao dịch riêng. Mỗi lệnh phải kiểm tra số dư khả dụng và hạn mức tại thời điểm chấp nhận; nếu cả hai hợp lệ thì cả hai có dòng sổ chi tiết và bộ bút toán GL riêng.

| Dấu hiệu | Retry cùng lệnh | Hai giao dịch hợp lệ |
|---|---|---|
| Mã yêu cầu gốc | Cùng mã | Hai mã riêng |
| Chỉ thị khách hàng | Một chỉ thị gửi lại | Hai chỉ thị xác nhận độc lập |
| Dòng sổ chi tiết | Một tác động tài chính | Mỗi lệnh một tác động |
| Bút toán GL | Một bộ bút toán | Hai bộ bút toán |
| Phí | Một lần theo lệnh gốc | Theo từng lệnh nếu biểu phí quy định |
| Đối soát | Nối mọi lần gửi về mã gốc | Đối chiếu từng mã riêng |

Ví dụ tài khoản có 100 triệu VND khả dụng. Khách hàng tạo lệnh A chuyển 40 triệu, ngân hàng ghi Nợ và ứng dụng timeout. Khách hàng gửi lại cùng mã A: số dư không được giảm thêm 40 triệu. Sau đó khách hàng chủ động xác nhận lệnh B chuyển thêm 40 triệu với mã riêng; nếu còn đủ số dư và hạn mức, lệnh B được ghi nhận riêng. Sau hai lệnh độc lập hợp lệ, số dư sổ cái giảm tổng 80 triệu, còn 20 triệu trước các khoản phí khác.

Không gộp hai lệnh riêng chỉ vì cùng số tiền và người nhận. Không tạo hai bút toán chỉ vì một lệnh được gửi qua nhiều lần hoặc nhiều kênh.

## 13. Xử lý timeout và kết quả chưa rõ

Timeout có thể xảy ra khi ghi sổ chi tiết, chuyển batch sang GL, ghi bút toán GL, gửi thanh toán hoặc nhận phản hồi clearing. Cần xác định chính xác lớp nào đã ghi nhận trước khi thử lại.

Thông tin cần tra cứu:

- Mã lệnh và mã yêu cầu gốc.
- Mã giao dịch sổ chi tiết.
- Mã batch và trạng thái tiếp nhận của GL.
- Mã bút toán GL và tài khoản Nợ/Có.
- Tài khoản nguồn/đích, số tiền, đồng tiền.
- Ngày hạch toán và ngày giá trị.
- Mã tham chiếu clearing/settlement và tài khoản trung gian.
- Sao kê tài khoản dự trữ/nostro.
- Phản hồi ngân hàng nhận.
- Lịch sử retry, hoàn và đảo.

### 13.1. Các tình huống cần phân biệt

| Tình huống | Cách xử lý |
|---|---|
| Sổ chi tiết đã ghi, GL chưa ghi, batch đang chờ | Tra cứu mã batch; gửi lại cùng batch ID nếu xác nhận chưa được GL nhận |
| GL đã ghi nhưng phản hồi timeout | Tra cứu mã bút toán; không gửi lại batch tạo bút toán mới |
| Sổ chi tiết ghi hai lần, GL ghi một lần | Xác minh chỉ thị gốc, đảo dòng chi tiết trùng theo quy trình |
| GL ghi hai lần, sổ chi tiết ghi một lần | Tìm bút toán trùng, kiểm tra nguồn và đảo bút toán sai |
| Tài khoản nguồn đã ghi Nợ, clearing chưa rõ | Giữ trạng thái tra soát; không ghi Nợ lại hoặc hoàn tiền khi chưa có kết quả |
| Hai lệnh độc lập đều được xác nhận | Ghi nhận và đối chiếu riêng từng mã lệnh |

Không dùng số tổng hợp cuối ngày để tự động bù trừ một giao dịch không rõ. Phải truy ngược từng mã giao dịch và bút toán.

## 14. Đối soát cuối ngày

Đối soát cuối ngày phải khép được quan hệ giữa giao dịch nguồn, sổ chi tiết, GL và tài khoản thanh toán. Quy trình có thể bao gồm:

1. Chốt mốc thời gian và phạm vi pháp nhân, đồng tiền, sản phẩm.
2. Lấy số dư đầu kỳ và phát sinh sổ chi tiết.
3. Xác định giao dịch pending, bị từ chối, hoàn/đảo và batch lỗi.
4. Lấy số dư đầu kỳ và phát sinh GL theo cùng phạm vi.
5. Đối chiếu tổng phát sinh Nợ/Có và số dư cuối.
6. Đối chiếu tài khoản clearing/dự trữ với sao kê đối tác.
7. Phân loại chênh lệch theo timing, mapping, duplicate, missing, direct journal hoặc currency.
8. Giao chủ sở hữu và thời hạn cho từng break.
9. Xác nhận số dư cuối kỳ và lập báo cáo ngoại lệ.
10. Khóa kỳ theo quy trình sau khi các điều kiện đóng sổ được đáp ứng.

### 14.1. Điều kiện đóng đối soát

- Tổng sổ chi tiết khớp tài khoản kiểm soát GL theo từng phạm vi.
- Mọi bút toán trực tiếp GL có chứng từ và phê duyệt.
- Mọi batch bị từ chối hoặc timeout có trạng thái cuối hoặc được ghi nhận là ngoại lệ có chủ sở hữu.
- Tài khoản suspense có tuổi tồn và kế hoạch xử lý.
- Chênh lệch clearing/nostro được giải thích và theo dõi.
- Giao dịch trùng đã được xử lý bằng bút toán đảo/điều chỉnh có liên kết.
- Số dư khả dụng và khoản giữ được báo cáo riêng, không làm sai đối chiếu sổ cái.
- Số dư nguyên tệ được đối chiếu riêng; chênh lệch quy đổi được trình bày riêng.

Không nhất thiết mọi giao dịch pending đều phải quyết toán trước giờ đóng sổ, nhưng chúng phải được phân loại và hạch toán/trình bày theo đúng chính sách. Không được gộp pending vào giao dịch thành công.

## 15. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Xử lý |
|---|---|---|
| Tổng sổ chi tiết lớn hơn GL | Thiếu bút toán tổng hợp hoặc batch lỗi | Tra mã giao dịch/batch, kiểm tra trạng thái nhận và ghi GL |
| GL lớn hơn tổng sổ chi tiết | Bút toán trực tiếp, trùng hoặc thiếu dòng chi tiết | Kiểm tra nhật ký GL, chứng từ và tài khoản đối ứng |
| So sánh khác ngày chốt | Break giả do cut-off | Chạy lại cùng mốc thời gian hoặc lập bảng cut-off |
| So số dư khả dụng với GL | Nhầm khoản giữ thành chênh lệch sổ | Tách hold/pending khỏi số dư đã ghi sổ |
| Dư nợ gốc so với khoản vay thuần | Nhầm dự phòng/chiết khấu là sai lệch | Đối chiếu gốc, lãi, phí và dự phòng riêng |
| Sai đồng tiền | Tổng quy đổi không khớp nguyên tệ | Đối chiếu theo nguyên tệ và tỷ giá/ngày đánh giá |
| Bút toán sai mapping | Sai tài khoản kiểm soát | Đảo/điều chỉnh và sửa quy tắc ánh xạ |
| Batch được gửi lại sau timeout | Ghi GL trùng | Tra cứu batch ID và mã bút toán trước retry |
| Giao dịch chỉ ghi một lớp | Sổ chi tiết và GL lệch | Xác định trạng thái cuối, bổ sung/đảo đúng lớp |
| Suspense tồn quá hạn | Không rõ quyền/nghĩa vụ | Gán chủ xử lý, escalation và hạn hoàn tất |
| Giao dịch pending bị coi là thành công | Sai số dư và báo cáo | Giữ trạng thái pending đến khi có kết quả cuối |
| Hai lệnh riêng bị coi là retry | Bỏ sót giao dịch hợp lệ | Xác minh hai chỉ thị và mã giao dịch độc lập |
| Retry cùng lệnh bị coi là lệnh mới | Ghi Nợ và ghi GL hai lần | Nối mọi lần gửi về mã yêu cầu gốc |

## 16. Yêu cầu khi tải cao

Cuối ngày, ngày trả lương hoặc kỳ chốt lãi, ngân hàng có thể xử lý đồng thời lượng lớn giao dịch và batch ghi sổ. Yêu cầu nghiệp vụ cần bảo đảm tốc độ cập nhật nhưng không hy sinh tính đúng của số dư.

- **Độ trễ sổ chi tiết:** đo thời gian từ khi giao dịch được chấp nhận đến khi số dư booked của khách hàng/khoản vay được cập nhật; theo dõi SLA, p95 và p99.
- **Độ trễ GL:** đo thời gian từ khi subledger tạo bút toán đến khi GL nhận và ghi sổ batch; theo dõi backlog và tuổi batch chờ.
- **Tính đúng số dư:** số dư khách hàng phải phản ánh mọi giao dịch đã chấp nhận và khoản giữ theo quy tắc; không sử dụng số dư cũ để chấp nhận đồng thời các lệnh vượt khả năng thanh toán.
- **Tính cân bằng:** mỗi bút toán phải cân Nợ/Có; batch lỗi không được ghi một phần rồi hiển thị như đã hoàn tất.
- **Không ghi trùng:** cùng mã giao dịch/batch gốc chỉ tạo một tác động tài chính trên subledger và GL.
- **Hai giao dịch riêng:** mỗi chỉ thị có mã riêng, được kiểm tra số dư/hạn mức độc lập theo thứ tự xử lý và có dòng sổ riêng.
- **Đối soát liên tục:** chênh lệch subledger-GL phải được phát hiện theo batch hoặc chu kỳ ngắn, không đợi đến cuối ngày mới phát hiện.
- **Giao dịch chưa rõ:** tra cứu mã gốc, batch, bút toán GL, clearing và sao kê trước khi retry.
- **Đóng sổ:** báo cáo riêng pending, suspense, direct journals, timing differences và break chưa xử lý.
- **Khả năng truy vết:** mỗi số dư tổng hợp phải truy được về giao dịch chi tiết, nguồn, ngày hạch toán và người phê duyệt điều chỉnh.

SLA cần tách thời gian ghi nhận subledger, chuyển batch, ghi GL, cập nhật số dư, đối soát clearing và đóng break. Phản hồi đã nhận giao dịch không chứng minh cả subledger lẫn GL đã ghi sổ thành công.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Chức năng đối chiếu số dư sổ chi tiết và tài khoản tổng hợp được nghiệm thu khi đáp ứng:

1. **Đúng phạm vi:** đối chiếu cùng pháp nhân, đồng tiền, sản phẩm, chi nhánh và mốc chốt.
2. **Đúng loại số dư:** dùng số dư đã ghi sổ; hold/pending và available được theo dõi riêng.
3. **Ánh xạ đầy đủ:** mỗi loại sổ chi tiết liên kết đúng tài khoản kiểm soát GL.
4. **Tách thành phần:** gốc, lãi, phí, dự phòng và khoản phải trả được đối chiếu riêng.
5. **Công thức số dư đúng:** áp dụng đúng chiều tăng/giảm theo nhóm tài khoản và số dư thông thường.
6. **Tiền gửi:** tổng số dư khách hàng khớp tài khoản kiểm soát tiền gửi theo cùng phạm vi.
7. **Cho vay:** tổng dư nợ gốc khớp tài khoản kiểm soát dư nợ gộp; dự phòng và lãi phải thu được đối chiếu riêng.
8. **Bút toán cân:** tổng phát sinh Nợ bằng tổng phát sinh Có ở từng giao dịch và batch.
9. **Giao dịch nội bộ:** chuyển giữa khách hàng cùng ngân hàng cập nhật đúng từng sổ chi tiết nhưng không làm sai tổng nghĩa vụ tiền gửi.
10. **Ngày hạch toán/ngày giá trị:** báo cáo thể hiện rõ hai mốc và giờ cut-off.
11. **Đối chiếu batch:** trạng thái gửi/nhận/từ chối/ghi GL được truy theo batch ID.
12. **Bút toán trực tiếp GL:** được nhận diện, có chứng từ, lý do và phê duyệt; không làm mất khả năng giải thích số dư.
13. **Sai mapping:** phát hiện và phân loại đúng tài khoản, sản phẩm, chi nhánh hoặc đồng tiền bị ánh xạ sai.
14. **Break:** mỗi chênh lệch có số tiền, nguyên nhân sơ bộ, mã tham chiếu, tuổi tồn, người phụ trách và hạn xử lý.
15. **Suspense:** khoản chờ không bị tự chuyển thành thu nhập/chi phí; có quy trình phân bổ/hoàn.
16. **Retry an toàn:** cùng mã giao dịch/batch chỉ tạo một tác động tài chính trên sổ chi tiết và GL.
17. **Hai lệnh độc lập:** hai chỉ thị riêng được ghi nhận riêng khi đủ số dư/hạn mức; không bị gộp thành retry.
18. **Timeout:** tra cứu subledger, batch, GL, clearing và sao kê trước khi gửi lại hoặc hoàn tiền.
19. **Đối soát clearing:** từng chân ghi Nợ/Ghi Có và trạng thái ngân hàng nhận được nối với cùng mã giao dịch.
20. **Đóng ngày:** báo cáo tổng hợp khớp số dư đầu kỳ, phát sinh, số dư cuối kỳ và danh sách ngoại lệ.
21. **Tải cao:** đo p95/p99 cho cập nhật subledger, ghi GL và đối soát; không phát sinh số dư sai hoặc bút toán trùng.
22. **Lịch sử kiểm toán:** lưu người lập/duyệt, thời điểm, mã lệnh, mã batch, tài khoản Nợ/Có và các điều chỉnh.

## 18. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Sổ chi tiết tiền gửi có KH001 100 triệu, KH002 250 triệu và KH003 150 triệu VND. Tính tổng số dư phải đối chiếu với tài khoản kiểm soát GL.
2. Trong ngày KH001 nộp 20 triệu, KH002 rút 30 triệu và KH003 chuyển liên ngân hàng 40 triệu. Tính số dư cuối từng khách hàng và tổng sổ chi tiết; nêu các bút toán ngân hàng.
3. Sổ chi tiết dư nợ ba khoản vay là 500 triệu, 400 triệu và 300 triệu. Trong ngày giải ngân 100 triệu cho khoản thứ nhất và thu 50 triệu gốc khoản thứ hai. Tính dư nợ cuối và số dư GL control cần đối chiếu.
4. Sổ chi tiết tiền gửi là 500 triệu nhưng GL control chỉ có 498 triệu. Nêu các dữ liệu cần tra cứu để xác định khoản thiếu 2 triệu.
5. Tài khoản khách hàng có số dư sổ cái 100 triệu và hold 30 triệu. Xác định số dư khả dụng và giải thích vì sao GL control vẫn đối chiếu với 100 triệu.
6. Một batch đã cập nhật sổ chi tiết nhưng phản hồi GL timeout. Nêu cách phân biệt batch chưa được nhận với batch đã ghi GL nhưng phản hồi bị mất.
7. Khách hàng gửi lệnh A 40 triệu, ngân hàng đã ghi Nợ nhưng timeout. Sau đó khách hàng gửi lại cùng mã A và tiếp tục lập lệnh B 40 triệu với xác nhận riêng. Phân biệt số lần ghi Nợ và số dư còn lại nếu số dư đầu là 100 triệu, chưa tính phí.

Khi giải, cần nêu phạm vi pháp nhân/đồng tiền/sản phẩm/ngày chốt, số dư đầu, phát sinh Nợ/Có, số dư cuối, mã giao dịch/batch, trạng thái và tài khoản kiểm soát. Không so số dư khả dụng với GL và không tự điều chỉnh chênh lệch khi chưa truy được chứng từ.

## 19. Kết luận

Sổ chi tiết giải thích số dư theo khách hàng, tài khoản, khoản vay và giao dịch; GL tổng hợp các phát sinh theo tài khoản kế toán. Hai lớp sổ phải khớp khi cùng phạm vi, đồng tiền, ngày hạch toán và cơ sở số dư. Tiền gửi khách hàng cần đối chiếu với tài khoản kiểm soát nợ tiền gửi; dư nợ gốc, lãi phải thu, phí và dự phòng cần được đối chiếu riêng.

Đối soát cuối ngày phải phân biệt chênh lệch timing, sai mapping, bút toán trực tiếp, giao dịch thiếu/trùng, sai ngày và khoản pending. Hold làm giảm số dư khả dụng nhưng không tự động làm giảm số dư đã ghi sổ. Mỗi break cần mã tham chiếu, nguyên nhân, người xử lý và thời hạn.

Khi tải cao hoặc timeout, ngân hàng phải cập nhật số dư đúng, giữ cân bằng Nợ/Có và tra cứu mã giao dịch/batch gốc trước khi retry. Một lệnh gửi lại chỉ được tạo một tác động tài chính; hai chỉ thị hợp lệ riêng phải có hai dòng sổ chi tiết và hai bộ bút toán GL riêng nếu đáp ứng số dư và hạn mức.
