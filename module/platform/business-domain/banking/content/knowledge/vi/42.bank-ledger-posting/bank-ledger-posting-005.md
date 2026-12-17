# Bút toán chính và bút toán phí, thuế, lãi đi kèm

Mỗi giao dịch ngân hàng có thể tạo ra một bút toán chính và một hoặc nhiều bút toán phụ để ghi nhận phí, thuế, lãi, khoản phải thu/phải trả hoặc điều chỉnh. Các bút toán phải phản ánh đúng bản chất giao dịch, đúng tài khoản khách hàng, đúng tài khoản kế toán tổng hợp (GL), đúng đồng tiền và đúng thời điểm hạch toán. Tổng Nợ phải bằng tổng Có theo đơn vị tiền tệ kế toán; các khoản phí, thuế và lãi không được làm thay đổi sai số tiền gốc của giao dịch.

**Bút toán chính ghi nhận sự kiện kinh tế cốt lõi; bút toán phụ ghi nhận nghĩa vụ hoặc khoản thu đi kèm.** Khi khách chuyển tiền 100 triệu, bút toán chính phản ánh tiền rời tài khoản nguồn và đến tài khoản đích/đơn vị thanh toán. Phí chuyển tiền là khoản thu riêng; thuế trên phí, nếu dịch vụ thuộc diện chịu thuế, là khoản phải nộp riêng. Không gộp phí và thuế vào số tiền chuyển cho người thụ hưởng, cũng không ghi nhận phí hoặc lãi hai lần khi khoản đó đã được trích trước.

Bài này trình bày bút toán từ góc nhìn sổ sách của ngân hàng. Tài khoản GL, cách phân loại nội bảng/ngoại bảng, thời điểm ghi nhận doanh thu và nghĩa vụ thuế phải theo hệ thống tài khoản, chính sách kế toán và quy định hiện hành của từng ngân hàng. Các mã tài khoản và số liệu là tên gọi/số minh họa, không phải mã GL bắt buộc.

## 1. Nguyên tắc đọc bút toán ngân hàng

### 1.1. Góc nhìn Nợ/Có của ngân hàng

Trong sổ sách ngân hàng, Nợ/Có không được diễn giải theo góc nhìn của khách hàng. Một khoản tiền gửi của khách hàng là **nợ phải trả của ngân hàng**. Vì vậy:

- Khi ngân hàng nhận tiền gửi, nghĩa vụ tiền gửi tăng: ghi Có tài khoản tiền gửi khách hàng.
- Khi khách hàng rút/chuyển tiền, nghĩa vụ tiền gửi giảm: ghi Nợ tài khoản tiền gửi khách hàng.
- Khi ngân hàng cho vay, tài sản cho vay tăng: ghi Nợ dư nợ cho vay.
- Khi khách trả gốc, tài sản cho vay giảm: ghi Có dư nợ cho vay.
- Khi ngân hàng thu lãi/phí đã phát sinh, ghi giảm khoản phải thu tương ứng hoặc ghi nhận thu nhập nếu chưa ghi nhận trước đó.

Một bút toán có thể ghi Nợ tài khoản tiền gửi khách hàng dù trên sao kê khách hàng thấy số dư bị giảm. Hai cách diễn đạt không mâu thuẫn vì đang nhìn từ hai phía khác nhau.

### 1.2. Phân biệt tài khoản khách hàng và tài khoản GL

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Customer account/subledger | Theo dõi số dư chi tiết theo từng khách hàng, tài khoản, khoản vay, hợp đồng hoặc giao dịch. | Tiền gửi thanh toán của công ty ABC; dư nợ khoản vay LN-01. |
| General Ledger (GL) | Tổng hợp theo nhóm tài sản, nợ phải trả, vốn, thu nhập và chi phí. | Tiền gửi khách hàng VND; cho vay khách hàng; thu nhập phí. |
| Suspense/unidentified account | Theo dõi tiền đã nhận hoặc khoản mục đã phát sinh nhưng chưa xác định đúng chủ thể/nội dung. | Tiền chuyển đến chưa rõ CIF/tài khoản nhận. |
| Clearing/settlement account | Theo dõi khoản đang chờ thanh toán/quyết toán giữa ngân hàng và đối tác. | Phải trả thanh toán liên ngân hàng; tài khoản nostro. |
| Accrual/receivable/payable | Theo dõi lãi, phí hoặc nghĩa vụ đã phát sinh nhưng chưa thu/chi. | Lãi phải thu cho vay; lãi phải trả tiền gửi; phí phải thu. |

Số dư chi tiết subledger phải đối chiếu được với số dư GL tương ứng. Không thể chỉ kiểm tra tổng GL nếu một tài khoản khách hàng bị ghi nhầm nhưng tổng nhóm tài khoản vẫn cân.

### 1.3. Quy tắc cân đối kép

Với mỗi journal/batch, tổng phát sinh Nợ bằng tổng phát sinh Có theo đồng tiền chức năng của sổ kế toán:

\[
\sum Debit=\sum Credit
\]

Nếu giao dịch có nhiều đồng tiền, cần lưu số tiền nguyên tệ, tỷ giá, số tiền quy đổi và chênh lệch tỷ giá. Không cộng trực tiếp 100 USD với 2,5 triệu VND để kiểm tra cân đối. Các dòng Nợ/Có phải cân bằng theo đồng tiền chức năng; số dư nguyên tệ được theo dõi riêng theo từng đồng tiền.

### 1.4. Bút toán chính và bút toán phụ

- Bút toán chính: ghi nhận dòng tiền, thay đổi tài sản/nợ phải trả hoặc nghĩa vụ chính của giao dịch.
- Bút toán phí: ghi nhận phí dịch vụ, phí cam kết, phí chuyển tiền hoặc phí quản lý.
- Bút toán thuế: ghi nhận thuế đầu ra phải nộp, thuế khấu trừ hoặc thuế đầu vào được khấu trừ nếu đủ điều kiện.
- Bút toán lãi: ghi nhận lãi phải thu/phải trả, thu nhập lãi hoặc chi phí lãi.
- Bút toán điều chỉnh: sửa sai, hoàn, đảo hoặc phân loại lại theo căn cứ được duyệt.

Các dòng phụ phải liên kết với giao dịch gốc nhưng có thể có journal ID, fee event ID hoặc tax event ID riêng để đối chiếu.

## 2. Dữ liệu phải xác định trước khi hạch toán

Không thể chọn đúng tài khoản Nợ/Có chỉ từ số tiền giao dịch. Cần xác định bản chất, chủ thể, thời điểm và cấu phần phải ghi nhận.

| Nhóm dữ liệu | Trường cần có |
|---|---|
| Định danh | Transaction ID, payment ID, journal ID, mã khách hàng, tài khoản nguồn/đích, mã khoản vay/hợp đồng. |
| Bản chất | Tiền gửi, chuyển tiền, thu nợ, giải ngân, tiền gửi có kỳ hạn, L/C, bảo lãnh, thu phí hoặc trả lãi. |
| Số tiền | Số tiền gốc, phí, thuế, lãi, đồng tiền và quy tắc làm tròn. |
| Thời gian | Transaction date, posting date, value date, settlement date và thời điểm nhận thông điệp. |
| Trạng thái | Pending, held, posted, settled, rejected, returned, reversed hoặc suspense. |
| Tài khoản kế toán | GL debit/credit, subledger, clearing, receivable/payable và tax code. |
| Giá trị tính phí/lãi | Cơ sở tính, lãi suất, mức phí, số ngày, kỳ tính và điều kiện miễn/giảm. |
| Phê duyệt | Người lập, người duyệt, thẩm quyền, mã phê duyệt và lý do ngoại lệ. |
| Tham chiếu | End-to-End ID, booking reference, mã giao dịch gốc và mã reversal/return. |

### 2.1. Xác định đúng chủ thể và tài khoản

Giao dịch phải được hạch toán vào đúng CIF/pháp nhân, tài khoản tiền gửi, khoản vay hoặc hợp đồng. Nếu chưa xác định được người nhận, dùng tài khoản suspense theo quy trình; không ghi Có tạm vào tài khoản khách hàng có tên gần giống.

### 2.2. Xác định ngày hạch toán và ngày giá trị

Ngày hạch toán là ngày bút toán được ghi vào sổ. Ngày giá trị là ngày hiệu lực tài chính theo điều khoản/kênh và có thể ảnh hưởng tính lãi. Settlement date là ngày khoản tiền được quyết toán giữa các bên nếu có bước clearing.

Ba mốc có thể khác nhau. Bút toán cần lưu cả ba khi nghiệp vụ yêu cầu. Không sửa ngày hạch toán chỉ để làm số dư lịch sử trùng với ngày giá trị.

### 2.3. Xác định phí, thuế và lãi trước khi tạo journal

Mỗi khoản phụ phải có căn cứ:

- Phí theo biểu phí/hợp đồng và loại dịch vụ.
- Thuế theo phân loại dịch vụ và quy định thuế tại thời điểm phát sinh.
- Lãi theo dư nợ/số dư tính lãi, lãi suất, số ngày và phương pháp tính.
- Miễn/giảm/hoàn theo phê duyệt.
- Khoản đã thu/đã trích trước đó để tránh ghi nhận lần hai.

Không mặc định mọi dịch vụ ngân hàng chịu VAT hoặc mọi khoản lãi chịu cùng một sắc thuế. Phải dùng tax code được xác định theo dịch vụ và quy định áp dụng.

## 3. Khung bút toán thường gặp theo bản chất tài khoản

Các tài khoản dưới đây dùng tên mô tả. Ngân hàng ánh xạ sang mã GL thực tế theo chart of accounts.

| Nhóm tài khoản | Tăng tài khoản thường ghi | Giảm tài khoản thường ghi |
|---|---|---|
| Tài sản (tiền mặt, nostro, cho vay, phải thu) | Nợ | Có |
| Nợ phải trả (tiền gửi khách hàng, tiền chờ trả, lãi phải trả, thuế phải nộp) | Có | Nợ |
| Vốn chủ sở hữu | Có | Nợ |
| Thu nhập (lãi, phí) | Có | Nợ |
| Chi phí (lãi tiền gửi, phí đối tác) | Nợ | Có |

Bảng này là nguyên tắc chung. Một số tài khoản điều chỉnh, dự phòng hoặc tài khoản kỹ thuật có số dư bình thường khác; phải theo sơ đồ tài khoản của ngân hàng.

### 3.1. Tiền gửi khách hàng

Tiền gửi thanh toán và tiền gửi có kỳ hạn là nghĩa vụ ngân hàng đối với khách hàng. Khi nhận tiền, ngân hàng ghi tăng nghĩa vụ tiền gửi bằng bút toán Có. Khi khách chi tiền, ngân hàng ghi giảm nghĩa vụ bằng bút toán Nợ.

### 3.2. Khoản cho vay

Dư nợ gốc là tài sản của ngân hàng. Giải ngân làm tăng dư nợ (Nợ). Thu gốc làm giảm dư nợ (Có). Lãi phải thu và thu nhập lãi cần tách riêng khỏi gốc.

### 3.3. Clearing và suspense

Clearing theo dõi khoản phải thu/phải trả trong quá trình thanh toán. Suspense theo dõi khoản chưa xác định hoặc đang chờ phân loại. Không dùng clearing thay cho tài khoản tiền gửi khách hàng, cũng không để suspense tồn đọng mà không có chủ sở hữu, tuổi khoản và thời hạn xử lý.

## 4. Bút toán tiền gửi và giao dịch tiền mặt

### 4.1. Khách hàng nộp tiền mặt vào tài khoản thanh toán

Khách hàng nộp 100.000.000 VND vào tài khoản thanh toán tại quầy.

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền mặt tại quỹ | 100.000.000 | |
| Tiền gửi thanh toán khách hàng ABC | | 100.000.000 |

Tác động:

- Tiền mặt ngân hàng tăng 100 triệu.
- Nghĩa vụ tiền gửi khách hàng tăng 100 triệu.
- Số dư sổ cái tài khoản ABC tăng 100 triệu.
- Số dư khả dụng tăng theo quy tắc tài khoản, sau khi kiểm tra hold/phong tỏa và điều kiện tiền mặt.

Nếu khoản nộp bị nghi ngờ, chưa xác định được chủ tài khoản hoặc chưa được kiểm đếm/xác nhận, không ghi Có vào tài khoản khách hàng trước khi điều kiện ghi nhận đạt.

### 4.2. Khách hàng rút tiền mặt

Khách rút 30.000.000 VND:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng ABC | 30.000.000 | |
| Tiền mặt tại quỹ | | 30.000.000 |

Tác động:

- Nghĩa vụ tiền gửi giảm 30 triệu.
- Tiền mặt tại quỹ giảm 30 triệu.
- Số dư tài khoản khách hàng giảm khi bút toán được ghi sổ.
- Nếu lệnh đã được giữ tiền trước khi chi, phải giải phóng/chuyển đổi hold đúng một lần khi ghi sổ.

### 4.3. Phong tỏa tiền gửi

Khách có số dư sổ cái 700 triệu VND, ngân hàng phong tỏa 200 triệu để bảo đảm nghĩa vụ.

Nếu phong tỏa chỉ là trạng thái hold trên tài khoản tiền gửi, thông thường không phát sinh bút toán GL mới. Kết quả quản lý số dư:

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Số dư sổ cái | 700 triệu | 700 triệu |
| Hold/phong tỏa | 0 | 200 triệu |
| Số dư khả dụng | 700 triệu | 500 triệu |

Không ghi Nợ tiền gửi 200 triệu và Có tài khoản khác chỉ để thể hiện hold nếu nghiệp vụ thực tế vẫn là cùng một khoản tiền gửi chưa chuyển quyền sở hữu. Nếu ngân hàng chuyển tiền sang một tài khoản ký quỹ riêng theo hợp đồng, khi đó cần bút toán phân loại lại giữa hai nghĩa vụ tiền gửi.

### 4.4. Chuyển từ tài khoản thanh toán sang tài khoản ký quỹ riêng

Khách chuyển 200 triệu từ tài khoản thanh toán sang tài khoản ký quỹ đứng tên khách hàng tại cùng ngân hàng:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng ABC | 200.000.000 | |
| Tiền gửi ký quỹ khách hàng ABC | | 200.000.000 |

Tổng nghĩa vụ tiền gửi của ngân hàng không đổi; chỉ thay đổi loại tài khoản và số dư khả dụng theo điều kiện ký quỹ. Không nhầm nghiệp vụ chuyển sang tài khoản ký quỹ riêng với hold trên cùng tài khoản.

## 5. Bút toán chuyển tiền trong và ngoài ngân hàng

### 5.1. Chuyển tiền nội bộ giữa hai khách hàng cùng ngân hàng

Khách A chuyển 100.000.000 VND cho khách B:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A | 100.000.000 | |
| Tiền gửi thanh toán khách hàng B | | 100.000.000 |

Tác động:

- Số dư khách A giảm 100 triệu.
- Số dư khách B tăng 100 triệu.
- Tổng nghĩa vụ tiền gửi của ngân hàng không đổi.
- Không phát sinh dòng tiền ra/vào nostro chỉ vì chuyển nội bộ.

Nếu chuyển nội bộ khác đồng tiền, cần ghi nhận số tiền nguồn, số tiền đích, tỷ giá, spread/phí và chênh lệch tỷ giá theo quy định. Không coi hai đồng tiền có cùng giá trị danh nghĩa.

### 5.2. Chuyển tiền liên ngân hàng đi

Khách A chuyển 100 triệu sang ngân hàng khác. Một mô hình phổ biến là ghi giảm tiền gửi khách hàng và ghi nhận khoản phải trả thanh toán trước, sau đó tất toán clearing khi quyết toán.

**Khi ngân hàng chấp nhận lệnh và ghi Nợ tài khoản khách hàng:**

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A | 100.000.000 | |
| Phải trả thanh toán/clearing outgoing | | 100.000.000 |

**Khi thanh toán liên ngân hàng hoàn tất:**

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả thanh toán/clearing outgoing | 100.000.000 | |
| Tiền gửi tại ngân hàng thanh toán/nostro | | 100.000.000 |

Tác động:

- Số dư khách hàng giảm ở mốc ghi Nợ theo sản phẩm.
- Khoản phải trả clearing được tất toán khi tiền thực sự rời tài khoản thanh toán của ngân hàng.
- Không ghi Nợ khách hàng lần hai khi clearing hoàn tất.
- Nếu ngân hàng chỉ ghi Nợ khách hàng khi settlement, sơ đồ thời điểm có thể khác; phải theo chính sách sản phẩm và không ghi nhận hai lần.

### 5.3. Chuyển tiền liên ngân hàng đến

Ngân hàng nhận 100 triệu từ ngân hàng khác cho khách B. Khi tiền được xác nhận nhận và đủ điều kiện ghi Có:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi tại ngân hàng thanh toán/nostro hoặc clearing asset | 100.000.000 | |
| Tiền gửi thanh toán khách hàng B | | 100.000.000 |

Nếu tiền đã đến nhưng chưa xác định được người nhận, có thể ghi Có tài khoản phải trả/suspense chưa xác định thay vì ghi Có nhầm khách hàng. Khi xác định đúng người nhận:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền nhận chưa xác định/suspense liability | 100.000.000 | |
| Tiền gửi thanh toán khách hàng B | | 100.000.000 |

Không ghi nhận tiền nhận hai lần khi một thông điệp incoming được ngân hàng gửi lại.

### 5.4. Lệnh chuyển tiền bị từ chối hoặc bị trả lại

Nếu ngân hàng đã ghi Nợ khách hàng và ghi Có clearing outgoing, nhưng lệnh bị trả lại trước settlement:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả thanh toán/clearing outgoing | 100.000.000 | |
| Tiền gửi thanh toán khách hàng A | | 100.000.000 |

Nếu khoản tiền đã settlement và sau đó ngân hàng nhận tiền trả lại, ghi nhận giao dịch return riêng khi nhận tiền:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi tại ngân hàng thanh toán/nostro | 100.000.000 | |
| Tiền gửi thanh toán khách hàng A | | 100.000.000 |

Nếu có phí return hợp lệ, ghi phí thành journal riêng; không giảm số tiền gốc hoàn lại nếu quy tắc yêu cầu hoàn đủ và thu phí riêng.

## 6. Bút toán phí chuyển tiền và thuế đi kèm

### 6.1. Thu phí chuyển tiền tại thời điểm thực hiện

Khách chuyển 100.000.000 VND và ngân hàng thu phí 10.000 VND. Giả sử dịch vụ thuộc diện chịu VAT 10% và phí được tính trước thuế:

- Phí: 10.000 VND.
- VAT: 1.000 VND.
- Tổng phí trích khách: 11.000 VND.

Bút toán chính chuyển tiền và bút toán phí/thuế là các phần riêng:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A – tiền chuyển | 100.000.000 | |
| Clearing outgoing | | 100.000.000 |

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A – phí | 11.000 | |
| Thu nhập phí chuyển tiền | | 10.000 |
| Thuế GTGT đầu ra phải nộp | | 1.000 |

Số tiền người thụ hưởng nhận là 100 triệu theo giả định phí do người gửi chịu riêng. Tổng số tiền trích tài khoản nguồn là 100.011.000 VND. Nếu biểu phí đã gồm thuế, cần tách phần doanh thu và thuế từ giá đã gồm thuế; không cộng VAT thêm lần nữa.

### 6.2. Phí được ghi nhận phải thu trước

Nếu ngân hàng cung cấp dịch vụ và ghi nhận phí phải thu trước, sau đó mới thu từ tài khoản khách:

**Khi phí phát sinh:**

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải thu phí khách hàng | 10.000 | |
| Thu nhập phí | | 10.000 |

**Khi thu phí và VAT (nếu áp dụng):**

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 11.000 | |
| Phải thu phí khách hàng | | 10.000 |
| Thuế GTGT đầu ra phải nộp | | 1.000 |

Nếu thuế phải ghi nhận cùng thời điểm cung cấp dịch vụ theo quy định, bút toán thuế phải được tạo đúng kỳ; ví dụ trên chỉ minh họa cách tách khoản phải thu phí và khoản thu tiền.

### 6.3. Phí miễn hoặc giảm

Nếu phí chuẩn là 10.000 VND nhưng được duyệt miễn toàn bộ, không tạo khoản thu phí 10.000 rồi xóa trực tiếp. Ghi nhận trạng thái miễn phí và lý do theo quyền phê duyệt. Nếu phí đã ghi nhận phải thu, thực hiện bút toán điều chỉnh/miễn theo chính sách; nếu đã thu, thực hiện hoàn phí có liên kết giao dịch gốc.

### 6.4. Phí do ngân hàng đại lý thu

Phí ngân hàng đại lý/đối tác có thể được trừ vào số tiền settlement hoặc thu riêng. Phải phân biệt:

- Phí khách hàng phải trả ngân hàng mình.
- Phí đại lý ngân hàng mình phải trả.
- Phí bị khấu trừ từ tiền người thụ hưởng nhận.
- Phí do khách hàng chịu hoặc do ngân hàng chịu theo điều kiện OUR/SHA/BEN.

Nếu ngân hàng chịu phí đại lý 50.000 VND:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí ngân hàng đại lý | 50.000 | |
| Tiền gửi tại ngân hàng thanh toán/nostro | | 50.000 |

Không tự thu thêm khách hàng nếu hợp đồng không cho phép.

## 7. Bút toán thuế và kiểm soát phân loại thuế

Thuế đi kèm giao dịch phụ thuộc bản chất dịch vụ, chủ thể, thời điểm phát sinh và quy định tại thời điểm đó. Ngân hàng cần dùng tax code phù hợp, không gán một thuế suất cho tất cả khoản phí.

### 7.1. Thuế trên phí dịch vụ

Nếu dịch vụ chịu VAT, khoản phí trước thuế là 100.000 VND và thuế suất giả định 10%:

\[
VAT=100.000\times10\%=10.000\ \text{VND}
\]

Tổng thu khách là 110.000 VND. Bút toán:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 110.000 | |
| Thu nhập phí | | 100.000 |
| Thuế GTGT đầu ra phải nộp | | 10.000 |

Nếu dịch vụ không chịu thuế, được miễn hoặc áp dụng cách tính khác, không tạo dòng VAT theo ví dụ này. Phải lưu mã phân loại và căn cứ.

### 7.2. Phí đã gồm thuế

Nếu tổng phí thu từ khách là 110.000 VND đã gồm VAT 10%, phần phí trước thuế được xác định:

\[
Fee_{net}=\frac{110.000}{1,10}=100.000
\]

\[
VAT=110.000-100.000=10.000
\]

Không tính 10% trên 110.000 rồi thu thêm 11.000; như vậy sẽ thu vượt số tiền đã thỏa thuận.

### 7.3. Thuế khấu trừ tại nguồn

Một số khoản lãi/thu nhập chi trả có thể phát sinh nghĩa vụ khấu trừ thuế theo quy định áp dụng. Khi có khấu trừ, tách số gross, số net trả khách và khoản thuế phải nộp. Không giảm chi phí lãi hoặc doanh thu phí bằng cách ghi số net nếu sổ cần thể hiện nghĩa vụ gross và thuế riêng.

### 7.4. Thuế đầu vào của ngân hàng

Phí ngân hàng trả nhà cung cấp có thể có thuế đầu vào. Chỉ ghi nhận thuế đầu vào được khấu trừ nếu đủ điều kiện theo quy định. Nếu không được khấu trừ, phần thuế có thể được tính vào chi phí theo chính sách kế toán. Không mặc định toàn bộ VAT trên hóa đơn đối tác đều được khấu trừ.

### 7.5. Thuế không được làm sai số tiền chuyển

Nếu khách chuyển 100 triệu và phí/thuế thu riêng, lệnh thanh toán cho beneficiary vẫn là 100 triệu. Bút toán thuế chỉ liên quan phí hoặc khoản chịu thuế tương ứng. Không cộng thuế phí vào tiền beneficiary trừ khi điều khoản thanh toán quy định khác.

## 8. Bút toán lãi tiền gửi khách hàng

Lãi tiền gửi là chi phí của ngân hàng và nghĩa vụ phải trả cho khách hàng. Phải phân biệt lãi đã tích lũy, lãi đã đến hạn, lãi đã ghi Có và thuế khấu trừ nếu có.

### 8.1. Trích trước lãi tiền gửi

Giả sử cuối kỳ ngân hàng tính lãi phải trả khách hàng 5.000.000 VND:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí lãi tiền gửi | 5.000.000 | |
| Lãi tiền gửi phải trả | | 5.000.000 |

Bút toán này ghi nhận chi phí và nghĩa vụ lãi theo kỳ, dù tiền chưa được ghi Có vào tài khoản khách hàng.

### 8.2. Ghi Có lãi vào tài khoản thanh toán

Khi trả lãi 5 triệu đã trích trước:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi tiền gửi phải trả | 5.000.000 | |
| Tiền gửi thanh toán khách hàng | | 5.000.000 |

Không ghi Nợ chi phí lãi lần nữa nếu khoản lãi đã được trích trước đầy đủ. Nếu chưa trích trước, phải ghi nhận chi phí lãi tại thời điểm phát sinh theo chính sách.

### 8.3. Khấu trừ thuế trên lãi nếu áp dụng

Giả sử lãi gross 5.000.000 VND, thuế khấu trừ theo ví dụ là 5%:

- Lãi gross: 5.000.000.
- Thuế khấu trừ: 250.000.
- Lãi net ghi Có khách hàng: 4.750.000.

Nếu đã trích trước toàn bộ lãi:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi tiền gửi phải trả | 5.000.000 | |
| Tiền gửi thanh toán khách hàng | | 4.750.000 |
| Thuế khấu trừ phải nộp | | 250.000 |

Thuế suất và đối tượng khấu trừ phải theo quy định thực tế; ví dụ không khẳng định mọi khách hàng doanh nghiệp đều chịu mức này.

### 8.4. Tất toán tiền gửi có kỳ hạn

Khi tiền gửi có kỳ hạn 1 tỷ VND đáo hạn, lãi đã trích trước 20 triệu, khách chọn chuyển cả gốc và lãi về tài khoản thanh toán:

**Chuyển gốc:**

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi có kỳ hạn khách hàng | 1.000.000.000 | |
| Tiền gửi thanh toán khách hàng | | 1.000.000.000 |

**Trả lãi đã trích trước:**

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi tiền gửi phải trả | 20.000.000 | |
| Tiền gửi thanh toán khách hàng | | 20.000.000 |

Nếu khách nhận tiền mặt, tài khoản Có cho phần gốc/lãi sẽ là tiền mặt tại quỹ. Nếu khách tái tục, phải ghi nhận chuyển sang khoản tiền gửi mới với kỳ hạn/lãi suất mới; không coi đó là một khoản tiền gửi mới được nhận từ bên ngoài.

### 8.5. Tất toán trước hạn

Nếu khách tất toán trước hạn, lãi được tính theo điều kiện rút trước hạn của sản phẩm. Nếu đã trích lãi cao hơn số lãi thực trả, phải điều chỉnh phần chênh lệch theo chính sách. Không ghi trả lãi theo mức đáo hạn nếu khách không đáp ứng điều kiện giữ đủ kỳ.

## 9. Bút toán lãi cho vay và thu nợ

Lãi cho vay có thể được tính và trích trước theo ngày, sau đó thu cùng gốc/phí khi đến hạn. Phải tách gốc, lãi, phí và thuế để dư nợ phản ánh đúng.

### 9.1. Trích trước lãi cho vay

Giả sử ngân hàng tính lãi phải thu kỳ này là 9.000.000 VND:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi cho vay phải thu | 9.000.000 | |
| Thu nhập lãi cho vay | | 9.000.000 |

Lãi phải thu tăng; thu nhập lãi được ghi nhận theo kỳ. Nếu khoản vay thuộc diện phải dừng ghi nhận lãi/dự thu theo chính sách do quá hạn hoặc suy giảm chất lượng, phải áp dụng quy định riêng, không tiếp tục dự thu máy móc.

### 9.2. Thu nợ gồm gốc, lãi và phí

Khách trả 50.000.000 VND gồm:

- Gốc: 40.000.000.
- Lãi đã trích trước: 9.000.000.
- Phí phải thu đã ghi nhận: 1.000.000.

Bút toán:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng/tiền thu nợ | 50.000.000 | |
| Dư nợ cho vay – gốc | | 40.000.000 |
| Lãi cho vay phải thu | | 9.000.000 |
| Phí phải thu khách hàng | | 1.000.000 |

Tác động:

- Dư nợ gốc giảm 40 triệu.
- Lãi phải thu giảm 9 triệu.
- Phí phải thu giảm 1 triệu.
- Tiền gửi khách hàng giảm 50 triệu nếu thu từ tài khoản nội bộ; nếu nhận từ ngân hàng khác thì tài khoản Nợ là nostro/clearing asset theo kênh.

Nếu lãi hoặc phí chưa được ghi nhận phải thu trước đó, phần tương ứng được ghi Có thu nhập theo đúng kỳ ghi nhận. Không ghi Có thu nhập lãi/phí lần nữa nếu đã ghi nhận accrual.

### 9.3. Thu nợ thiếu tiền

Nếu khách chỉ trả 35 triệu trong khi nghĩa vụ 50 triệu, phải áp dụng thứ tự phân bổ theo hợp đồng. Ví dụ giả định thứ tự thu phí 1 triệu, lãi 9 triệu rồi gốc:

- Phí thu: 1 triệu.
- Lãi thu: 9 triệu.
- Gốc thu: 25 triệu.
- Gốc còn phải thu: 15 triệu.

Bút toán:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng/tiền thu nợ | 35.000.000 | |
| Phí phải thu | | 1.000.000 |
| Lãi phải thu | | 9.000.000 |
| Dư nợ cho vay – gốc | | 25.000.000 |

Nếu hợp đồng quy định thứ tự khác, phải dùng thứ tự đó. Không lấy toàn bộ 35 triệu giảm gốc rồi để lãi/phí đã đến hạn chưa được xử lý.

### 9.4. Thu lãi chưa trích trước

Nếu thu 9 triệu lãi chưa ghi nhận phải thu, bút toán có thể ghi Nợ tiền gửi/tiền thu nợ và Có thu nhập lãi theo thời điểm ghi nhận. Cần xác định chính sách kế toán và kỳ phát sinh; không vừa ghi Có thu nhập tại thời điểm thu vừa giữ một khoản phải thu lãi đã ghi nhận trước đó.

### 9.5. Lãi quá hạn và lãi phạt

Phân biệt lãi trong hạn, lãi quá hạn, lãi chậm trả và khoản phạt/fee theo hợp đồng. Mỗi loại có cơ sở tính, tài khoản thu nhập/phải thu và cách áp dụng chính sách khác nhau. Không gộp mọi khoản vào một dòng “lãi” khiến không thể đối chiếu hợp đồng và báo cáo chất lượng tín dụng.

## 10. Bút toán giải ngân khoản vay và phí liên quan

### 10.1. Giải ngân vào tài khoản thanh toán cùng ngân hàng

Ngân hàng giải ngân 500.000.000 VND cho khách hàng ABC vào tài khoản tiền gửi thanh toán:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Cho vay khách hàng – gốc | 500.000.000 | |
| Tiền gửi thanh toán khách hàng ABC | | 500.000.000 |

Dư nợ gốc tăng 500 triệu; nghĩa vụ tiền gửi tăng 500 triệu. Nếu giải ngân ra ngân hàng khác, tài khoản Có có thể là clearing/nostro theo trạng thái thanh toán, không phải tiền gửi khách hàng.

### 10.2. Thu phí giải ngân

Giả sử phí dịch vụ giải ngân là 5 triệu VND, dịch vụ chịu VAT 10% theo giả định, thu từ tài khoản khách hàng:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng ABC | 5.500.000 | |
| Thu nhập phí | | 5.000.000 |
| Thuế GTGT đầu ra phải nộp | | 500.000 |

Nếu phí được khấu trừ trực tiếp vào số tiền giải ngân, cần ghi nhận giải ngân gốc đúng 500 triệu và khoản phí/thuế riêng; tiền thực ghi Có khách có thể là 494,5 triệu. Không giảm dư nợ gốc xuống 494,5 triệu chỉ vì khách nhận tiền ròng thấp hơn, trừ khi hợp đồng quy định số tiền giải ngân gốc khác.

### 10.3. Phí có tính chất điều chỉnh lãi suất hiệu dụng

Một số phí trực tiếp gắn với việc tạo lập khoản vay có thể phải được xử lý theo phương pháp lãi suất thực tế và phân bổ trong thời hạn khoản vay thay vì ghi nhận toàn bộ vào thu nhập phí ngay. Phải phân biệt phí dịch vụ độc lập với phí là bộ phận của lợi suất khoản vay theo chuẩn mực/chính sách áp dụng. Không tự động ghi nhận ngay toàn bộ phí giải ngân vào thu nhập nếu quy tắc kế toán yêu cầu phân bổ.

## 11. Bút toán phí tài khoản, phí định kỳ và phí thu trước

### 11.1. Phí quản lý tài khoản thu ngay

Ngân hàng thu phí quản lý tài khoản 100.000 VND, giả sử VAT 10%:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 110.000 | |
| Thu nhập phí quản lý tài khoản | | 100.000 |
| Thuế GTGT đầu ra phải nộp | | 10.000 |

### 11.2. Phí thu trước cho nhiều kỳ

Nếu thu phí dịch vụ 1.200.000 VND cho 12 tháng và chính sách yêu cầu phân bổ doanh thu theo thời gian, khi thu có thể ghi:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 1.200.000 | |
| Doanh thu phí chưa thực hiện/doanh thu nhận trước | | 1.200.000 |

Mỗi tháng ghi nhận 100.000 VND:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Doanh thu phí chưa thực hiện | 100.000 | |
| Thu nhập phí | | 100.000 |

Thời điểm ghi nhận thuế có thể khác thời điểm ghi nhận doanh thu kế toán; phải theo quy định thuế. Không mặc định VAT cũng được phân bổ 12 tháng chỉ vì doanh thu kế toán được phân bổ.

### 11.3. Phí chưa thu được

Nếu phí đã phát sinh và ngân hàng có quyền thu:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải thu phí khách hàng | 100.000 | |
| Thu nhập phí | | 100.000 |

Khi thu từ tài khoản khách hàng, ghi Nợ tiền gửi khách hàng và Có phải thu phí. Nếu khoản phí bị miễn hoặc không đủ điều kiện thu, thực hiện điều chỉnh theo phê duyệt, không giữ khoản phải thu không có căn cứ.

### 11.4. Hoàn phí

Nếu đã thu phí 100.000 VND và sau đó duyệt hoàn toàn bộ:

- Xác định phí đã được ghi nhận doanh thu hay còn là doanh thu nhận trước.
- Xác định thuế phải điều chỉnh theo quy định.
- Ghi nhận bút toán hoàn liên kết fee event ban đầu.
- Ghi Có tài khoản tiền gửi khách hàng hoặc phương thức hoàn hợp lệ.
- Không xóa bút toán thu ban đầu; lưu bút toán hoàn riêng.

## 12. Bút toán L/C, bảo lãnh và cam kết tài trợ thương mại

Phát hành L/C hoặc bảo lãnh có thể tạo nghĩa vụ dự phòng/ngoại bảng trước khi ngân hàng thực tế thanh toán. Không ghi nhận toàn bộ giá trị cam kết như một khoản cho vay đã giải ngân.

### 12.1. Phát hành bảo lãnh và ghi nhận phí

Bảo lãnh 5 tỷ VND, ký quỹ 10%, phí phát hành 30 triệu VND. Khi khách chuyển 500 triệu sang tài khoản ký quỹ riêng:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 500.000.000 | |
| Tiền gửi ký quỹ khách hàng | | 500.000.000 |

Khi thu phí phát hành (giả sử chưa xét thuế):

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng/phải thu phí | 30.000.000 | |
| Thu nhập phí bảo lãnh | | 30.000.000 |

Giá trị cam kết 5 tỷ được theo dõi trong sổ cam kết/ngoại bảng theo quy định kế toán. Ký quỹ 500 triệu không làm giảm nghĩa vụ tối đa của ngân hàng với beneficiary.

### 12.2. Thu phí bảo lãnh theo kỳ

Nếu phí được thu theo quý, cần xác định kỳ phí, số ngày, số tiền cam kết còn hiệu lực, phí tối thiểu và các lần tăng/giảm/gia hạn. Phần cam kết giảm chỉ làm giảm cơ sở tính phí từ ngày hiệu lực theo điều khoản. Không tính phí trên số tiền cũ cho cả kỳ nếu cam kết đã giảm hợp lệ, trừ khi biểu phí quy định khác.

### 12.3. Ngân hàng thanh toán theo bảo lãnh

Nếu beneficiary có yêu cầu thanh toán hợp lệ 2 tỷ và ngân hàng thanh toán:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải thu khách hàng theo nghĩa vụ hoàn trả/cho vay bắt buộc | 2.000.000.000 | |
| Tiền gửi tại ngân hàng thanh toán/nostro | | 2.000.000.000 |

Đồng thời cập nhật sổ cam kết theo điều khoản và sơ đồ ngoại bảng. Khi thu hồi từ ký quỹ, ghi Nợ tiền gửi ký quỹ khách hàng và Có khoản phải thu khách hàng theo số được sử dụng. Nếu hợp đồng quy định xử lý khác, dùng đúng điều khoản. Không vừa giữ nguyên khoản phải thu 2 tỷ vừa ghi thu hồi 2 tỷ mà không giảm công nợ.

### 12.4. L/C thanh toán trả ngay hoặc trả chậm

Khi ngân hàng thanh toán bộ chứng từ phù hợp, ghi nhận khoản thanh toán theo loại L/C và quan hệ với khách hàng/ngân hàng hoàn trả. Nếu khách đã ký quỹ, phần ký quỹ được sử dụng theo thỏa thuận; phần thiếu có thể trở thành khoản phải thu/cho vay bắt buộc. Với L/C trả chậm, cần theo dõi nghĩa vụ thanh toán đến hạn và lãi/chiết khấu nếu có; không ghi nhận cùng một khoản vừa là phải trả ngân hàng nước ngoài vừa là dư nợ khách hàng mà không có bút toán đối ứng rõ ràng.

## 13. Bút toán ngoại tệ và chênh lệch tỷ giá

Giao dịch ngoại tệ có thể phát sinh số tiền nguyên tệ, số tiền quy đổi, phí, spread và chênh lệch tỷ giá. Phải ghi nhận đồng tiền và tỷ giá theo mốc áp dụng của giao dịch.

### 13.1. Chuyển USD giữa hai tài khoản cùng ngân hàng

Khách chuyển 10.000 USD từ tài khoản USD A sang tài khoản USD B:

| Tài khoản ngân hàng | Nợ (USD) | Có (USD) |
|---|---:|---:|
| Tiền gửi USD khách hàng A | 10.000 | |
| Tiền gửi USD khách hàng B | | 10.000 |

Trong sổ chức năng VND, ghi nhận giá trị quy đổi theo tỷ giá áp dụng và quy tắc kế toán. Không coi bút toán USD cân bằng là đủ nếu sổ GL chức năng yêu cầu quy đổi.

### 13.2. Khách đổi VND sang USD

Khách bán 250.000.000 VND và nhận 10.000 USD theo tỷ giá giao dịch 25.000 VND/USD. Tài khoản VND của khách bị ghi Nợ 250 triệu; tài khoản USD được ghi Có 10.000 USD. Ngân hàng cần phản ánh vị thế ngoại tệ, tài khoản đối ứng và chênh lệch mua bán theo sơ đồ FX. Nếu tỷ giá kế toán/giá trị ghi sổ khác tỷ giá giao dịch, chênh lệch được ghi nhận theo quy định, không đưa vào phí nếu bản chất là lãi/lỗ tỷ giá.

### 13.3. Phí ngoại tệ

Nếu thu phí USD hoặc thu VND cho giao dịch USD, xác định đồng tiền thu, tỷ giá quy đổi, thời điểm áp dụng, thuế và tài khoản khách bị trích. Không tự đổi phí sang đồng tiền giao dịch bằng tỷ giá hiện tại nếu hợp đồng quy định tỷ giá khác.

## 14. Phí và lãi liên quan đến thấu chi

Thấu chi tạo dư nợ tín dụng khi tài khoản sử dụng vượt số dư tiền gửi theo hợp đồng. Phải phân biệt phần chi được tài trợ bằng tiền gửi với phần vượt được ghi nhận thành khoản cho vay/thấu chi.

### 14.1. Giao dịch làm phát sinh thấu chi

Tài khoản có số dư tiền gửi khả dụng 100 triệu, khách chuyển 150 triệu và có hạn mức thấu chi cho phép phần thiếu 50 triệu.

Một cách phân loại minh họa:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng – phần số dư sử dụng | 100.000.000 | |
| Cho vay thấu chi khách hàng | 50.000.000 | |
| Clearing outgoing/tiền thanh toán | | 150.000.000 |

Phần 50 triệu là dư nợ thấu chi, không được ghi làm số dư tiền gửi âm mà không có phân loại theo chính sách. Nếu hệ thống hiển thị tài khoản âm, sổ GL vẫn phải phân loại đúng giữa nghĩa vụ tiền gửi và tài sản cho vay theo sơ đồ ngân hàng.

### 14.2. Trích trước lãi thấu chi

Lãi thấu chi 1.000.000 VND phát sinh trong kỳ:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Lãi thấu chi phải thu | 1.000.000 | |
| Thu nhập lãi cho vay | | 1.000.000 |

Khi thu lãi từ tài khoản tiền gửi:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 1.000.000 | |
| Lãi thấu chi phải thu | | 1.000.000 |

Nếu hợp đồng cho phép nhập lãi vào dư nợ thấu chi, phải ghi tăng dư nợ theo điều khoản và theo dõi lãi vốn hóa riêng; không tự động cộng lãi vào gốc nếu chưa có căn cứ.

## 15. Bút toán hoàn, đảo và điều chỉnh sai sót

Không sửa hoặc xóa bút toán đã ghi sổ để che giao dịch sai. Dùng reversal, return, refund hoặc adjustment có tham chiếu tới bút toán gốc.

| Nghiệp vụ | Ý nghĩa | Cách xử lý |
|---|---|---|
| Reversal | Đảo bút toán do giao dịch ghi nhận sai hoặc cần hủy theo quy trình. | Ghi bút toán ngược, liên kết journal gốc và lý do. |
| Return | Tiền chuyển đã đi nhưng được ngân hàng nhận trả lại. | Ghi nhận dòng tiền về riêng và liên kết giao dịch chuyển ban đầu. |
| Refund | Hoàn lại phí hoặc khoản thu cho khách. | Ghi bút toán hoàn theo fee event ban đầu. |
| Adjustment | Điều chỉnh chênh lệch/sai phân loại có phê duyệt. | Ghi bút toán điều chỉnh riêng, có tài khoản đối ứng và audit trail. |
| Reclassification | Chuyển số dư giữa các nhóm tài khoản mà không làm thay đổi tổng nghĩa vụ/tài sản. | Ghi Nợ/Có hai tài khoản phân loại đúng. |

### 15.1. Ví dụ đảo một bút toán chuyển tiền nội bộ ghi nhầm

Bút toán ban đầu ghi Nợ khách A 100 triệu, Có khách B 100 triệu. Sau khi xác định sai tài khoản đích, thực hiện reversal:

| Tài khoản ngân hàng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng B | 100.000.000 | |
| Tiền gửi khách hàng A | | 100.000.000 |

Sau đó mới lập giao dịch đúng với tài khoản đích chính xác. Không sửa tên khách B thành khách C trên journal cũ.

### 15.2. Return sau khi đã settlement

Nếu giao dịch liên ngân hàng đã hoàn tất rồi ngân hàng nhận tiền trả lại, ghi nhận tiền về theo return reference và ghi Có tài khoản khách hàng theo điều kiện. Không xóa bút toán Ghi Nợ ban đầu vì lịch sử phải cho thấy tiền đã đi và đã quay về.

### 15.3. Hoàn phí

Nếu phí đã thu và sau đó được duyệt hoàn, tạo journal hoàn riêng. Nếu VAT đã kê khai/ghi nhận, điều chỉnh thuế theo quy định và chứng từ; không chỉ hoàn net cho khách mà bỏ qua nghĩa vụ thuế.

### 15.4. Không đảo nhầm giao dịch đã được gửi lại

Nếu một message retry tạo hai bản ghi kỹ thuật nhưng chỉ một giao dịch kinh tế được ghi sổ, không đảo giao dịch hợp lệ chỉ vì có hai message ID. Xác định booking reference, payment ID và bằng chứng settlement trước khi điều chỉnh. Nếu thật sự có hai bút toán Ghi Nợ cùng một payment ID, đảo bút toán trùng và giữ một bút toán hợp lệ.

## 16. Phân biệt retry với hai giao dịch hợp lệ cùng trích tiền

Một thông điệp được gửi lại sau timeout có thể bị hiểu nhầm là một giao dịch mới. Ngược lại, hai lệnh độc lập có thể cùng số tiền, cùng tài khoản và cùng người nhận. Bút toán phải dựa trên giao dịch kinh tế và tham chiếu nguồn, không dựa riêng vào số tiền.

**Retry cùng một lệnh** là cùng chỉ thị thanh toán được truyền lại do chưa nhận được kết quả. Chỉ một giao dịch kinh tế được ghi nhận; lần gửi lại phải trả trạng thái của giao dịch gốc.

**Hai lệnh hợp lệ** là hai chỉ thị độc lập có ID riêng, phê duyệt riêng và được ngân hàng chấp nhận. Cả hai đều phải tạo bút toán nếu được thực hiện.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Payment/Instruction ID | Cùng mã gốc. | Hai mã riêng. |
| End-to-End ID | Cùng chỉ thị kinh tế. | Hai tham chiếu riêng. |
| Booking reference | Một giao dịch ghi sổ; thông điệp có thể lặp. | Hai booking reference/giao dịch riêng. |
| Hold | Một hold cho lệnh gốc. | Có thể hai hold riêng. |
| Journal | Một bút toán chính cho giao dịch. | Hai bút toán chính độc lập. |
| Phí | Thu một lần nếu một lệnh. | Có thể thu hai lần nếu hai dịch vụ và biểu phí cho phép. |
| Số dư | Chỉ giảm một lần. | Giảm theo tổng hai lệnh. |

### 16.1. Ví dụ retry cùng một lệnh

Tài khoản khách A có 1 tỷ VND. Khách gửi PAY-1001 chuyển 200 triệu. Ngân hàng đã ghi Nợ và trả kết quả nhưng phản hồi bị timeout. Kênh gửi lại PAY-1001.

Kết quả:

- Một payment ID: PAY-1001.
- Một journal ghi Nợ tiền gửi khách A 200 triệu.
- Một journal ghi Có clearing/nostro theo sơ đồ thanh toán.
- Một lần thu phí cho PAY-1001 nếu biểu phí áp dụng.
- Số dư khách A còn 800 triệu trước giao dịch khác.
- Lần retry không tạo thêm bút toán, phí hoặc hold.

### 16.2. Ví dụ hai lệnh hợp lệ cùng trích tiền

Tài khoản khách A có 1 tỷ VND. Khách lập hai lệnh độc lập:

- PAY-2001: chuyển 200 triệu.
- PAY-2002: chuyển 200 triệu.

Hai lệnh có ID riêng, được phê duyệt và ngân hàng thực hiện cả hai. Kết quả:

- Hai journal ghi Nợ tiền gửi khách A, mỗi journal 200 triệu.
- Tổng Ghi Nợ: 400 triệu.
- Số dư còn 600 triệu trước giao dịch khác.
- Nếu có phí riêng cho từng lệnh, thu phí theo biểu phí và tạo hai fee event.
- Không gộp PAY-2002 thành retry chỉ vì số tiền và tài khoản giống PAY-2001.

### 16.3. Chống trùng theo khóa nghiệp vụ

Dữ liệu cần đối chiếu gồm payment ID, instruction ID, End-to-End ID, booking reference, account ID, số tiền, đồng tiền, beneficiary, ngày giá trị và trạng thái cuối. Một message ID mới không tự động có nghĩa là một payment ID mới. Hai payment ID riêng cũng không được loại bỏ chỉ vì các trường nội dung giống nhau.

## 17. Trạng thái giao dịch, thời điểm ghi sổ và bút toán

### 17.1. Phân biệt trạng thái trước và sau ghi sổ

| Trạng thái | Tác động thường gặp | Bút toán GL |
|---|---|---|
| Draft/Created | Chỉ thị được tạo, chưa được ngân hàng chấp nhận. | Chưa có bút toán chính. |
| Pending approval | Chờ người có quyền duyệt. | Chưa có bút toán chính; có thể chưa hold. |
| Approved | Đủ phê duyệt nhưng chưa chắc đã gửi ngân hàng. | Chưa tự động ghi sổ. |
| Accepted/Processing | Ngân hàng tiếp nhận và xử lý. | Có thể tạo hold hoặc clearing theo sản phẩm; phải xác định mốc posting. |
| Held/Reserved | Tiền bị giữ, số dư khả dụng giảm. | Thường chỉ thay đổi available/hold, không nhất thiết có GL. |
| Posted/Booked | Bút toán đã ghi vào sổ tài khoản. | Có journal Nợ/Có. |
| Settled | Khoản thanh toán đã quyết toán theo kênh. | Tất toán clearing/nostro nếu chưa làm ở bước trước. |
| Rejected/Failed | Giao dịch bị từ chối. | Nếu chưa posted, không có bút toán chính; giải phóng hold nếu có. |
| Returned/Reversed | Giao dịch đã ghi nhận bị trả/đảo. | Có journal return/reversal riêng. |

Không dùng một trạng thái “success” cho cả accepted, posted và settled. Các mốc này có tác động kế toán khác nhau.

### 17.2. Thời điểm tạo journal

Một giao dịch có thể có nhiều journal:

- Journal chính khi ghi Nợ/Ghi Có khách hàng.
- Journal clearing khi thanh toán liên ngân hàng.
- Journal phí và thuế.
- Journal accrual lãi.
- Journal thu lãi/gốc.
- Journal return/reversal.
- Journal điều chỉnh cuối ngày.

Các journal cần liên kết cùng transaction ID hoặc event group để có thể đối soát tổng thể.

### 17.3. Ngày hạch toán và ngày giá trị

Ví dụ giao dịch được ghi sổ ngày 15/12 nhưng ngày giá trị là 16/12. Hệ thống phải lưu riêng posting date và value date; việc tính lãi và báo cáo số dư theo ngày giá trị thực hiện theo hợp đồng. Không ghi journal vào ngày 16 chỉ vì value date là ngày 16 nếu chính sách yêu cầu posting date ngày 15.

### 17.4. Bút toán cuối ngày

Cuối ngày, ngân hàng có thể ghi accrual lãi, phân bổ phí, ghi nhận phí phải thu, xử lý clearing và điều chỉnh theo dữ liệu đã đối soát. Journal batch cuối ngày phải có ngày hạch toán, kỳ, nguồn dữ liệu, số lượng giao dịch, tổng Nợ/Có và mã batch. Không chạy lại batch tạo journal trùng nếu batch gốc đã thành công nhưng phản hồi tác vụ bị timeout.

## 18. Đối soát GL, subledger và biến động số dư

Đối soát cần chứng minh số dư khách hàng, tài khoản GL, clearing, phí, thuế và lãi khớp với nhau.

### 18.1. Đối soát tiền gửi khách hàng

Tổng số dư chi tiết tiền gửi theo đồng tiền và nhóm sản phẩm phải khớp số dư GL tiền gửi khách hàng tương ứng. Chênh lệch cần phân loại theo:

- Tài khoản khách hàng thiếu journal.
- Journal có nhưng subledger chưa cập nhật.
- Giao dịch duplicate/retry.
- Giao dịch pending bị tính nhầm là posted.
- Hold bị trừ vào ledger thay vì chỉ ảnh hưởng available.
- Bút toán return/reversal chưa liên kết giao dịch gốc.
- Sai đồng tiền hoặc sai tài khoản GL.
- Giao dịch đến muộn/ngày giá trị khác.

### 18.2. Đối soát dư nợ cho vay và lãi

Tổng dư nợ gốc theo loan subledger phải khớp GL cho vay theo sản phẩm/đồng tiền. Lãi phải thu phải đối chiếu được với bảng tính lãi và journal accrual/collection. Không gộp gốc và lãi vào cùng một số dư nếu báo cáo yêu cầu tách.

### 18.3. Đối soát phí và thuế

- Phí đã thu phải khớp fee event và tài khoản tiền gửi bị trích.
- Thu nhập phí phải khớp chính sách ghi nhận và các khoản miễn/hoàn.
- Thuế đầu ra phải khớp cơ sở tính thuế, tax code và chứng từ.
- Thuế khấu trừ phải khớp gross, net và khoản phải nộp.
- Phí đã thu trước phải khớp doanh thu nhận trước và lịch phân bổ nếu áp dụng.
- Không ghi nhận doanh thu phí hai lần khi thu khoản phải thu đã ghi nhận.

### 18.4. Đối soát clearing/nostro

Mỗi khoản phải trả/ phải thu clearing cần liên kết được payment ID, message reference, ngày settlement, tài khoản nostro và trạng thái cuối. Số dư clearing treo phải có tuổi khoản, nguyên nhân và người xử lý. Không bù trừ clearing bằng journal tổng không có danh sách giao dịch cấu thành.

### 18.5. Phương trình kiểm tra số dư khách hàng

Theo góc nhìn khách hàng:

\[
Balance_{closing}=Balance_{opening}+Credits_{posted}-Debits_{posted}+Adjustments
\]

Theo góc nhìn sổ tiền gửi của ngân hàng, tiền gửi khách hàng là nghĩa vụ có số dư Có; bút toán Nợ làm giảm nghĩa vụ và bút toán Có làm tăng nghĩa vụ. Báo cáo phải ghi rõ góc nhìn để không đảo dấu khi so sánh.

### 18.6. Đối soát tổng journal

Với mỗi journal/batch:

- Tổng Nợ bằng tổng Có theo đồng tiền chức năng.
- Mọi dòng journal có transaction/event reference.
- Subledger cập nhật khớp GL.
- Không có journal trùng do retry.
- Journal return/reversal liên kết journal gốc.
- Phí, thuế và lãi có tax code/fee code/interest event phù hợp.
- Các tài khoản suspense/clearing có danh sách khoản treo và thời hạn xử lý.

## 19. Tải cao, độ trễ và tính đúng của bút toán

Vào cuối ngày, ngày trả lương hoặc ngày đến hạn trả nợ, nhiều giao dịch có thể cùng ghi Nợ/Ghi Có một tài khoản. Bút toán phải cân bằng và số dư phải đúng ngay cả khi thông điệp đến lặp hoặc không theo thứ tự.

### 19.1. Không ghi sổ một payment ID hai lần

Một payment ID đã có journal posted thì retry phải trả trạng thái của journal gốc. Không tạo thêm journal Nợ tiền gửi khách hàng hoặc Có clearing. Nếu hai payment ID độc lập, cả hai có thể tạo journal riêng dù cùng số tiền và người thụ hưởng.

### 19.2. Không để số dư âm ngoài hạn mức

Nếu nhiều lệnh đồng thời trích một tài khoản, mỗi lệnh phải kiểm tra số dư khả dụng sau các hold/ghi Nợ đã được chấp nhận. Không để hai lệnh cùng đọc số dư cũ rồi cùng ghi Nợ vượt nguồn tiền hoặc hạn mức thấu chi.

### 19.3. Không ghi nhận phí/thuế/lãi hai lần

Retry của giao dịch gốc không được tạo thêm fee event, tax event hoặc interest collection event. Một phí định kỳ riêng hoặc một lần thu lãi độc lập phải có mã sự kiện riêng. Nếu phí thu theo từng lệnh, hai lệnh hợp lệ có thể có hai khoản phí; nếu phí tính theo batch, không tự nhân đôi theo số dòng thanh toán.

### 19.4. Độ trễ và SLA

Cần xác định SLA cho:

- Thời gian từ khi giao dịch đủ điều kiện đến khi ghi sổ subledger.
- Thời gian từ subledger đến GL.
- Thời gian tạo journal phí/thuế.
- Thời gian cập nhật số dư khả dụng sau hold/release/posting.
- Thời gian tất toán clearing sau settlement.
- Thời gian ghi accrual lãi và phân bổ phí cuối ngày.
- Thời gian tra cứu giao dịch pending/unknown.
- Thời gian hoàn tất đối soát GL/subledger/nostro.

Theo dõi P95/P99 posting latency, số journal pending, số journal retry, số bút toán mất cân đối, số dòng suspense, số hold chưa giải phóng và tuổi khoản clearing. Ngưỡng cụ thể do ngân hàng xác định theo sản phẩm/kênh; không đánh đồng phản hồi API nhanh với journal đã ghi sổ.

### 19.5. Đối soát giao dịch chưa rõ kết quả

Nếu timeout xảy ra sau khi journal được ghi nhưng trước khi kênh trả kết quả, tra cứu theo transaction ID, payment ID và journal ID. Nếu journal chưa có, kiểm tra trạng thái clearing/hold trước khi thử lại. Nếu journal đã posted nhưng clearing chưa settled, không ghi Nợ khách hàng lần hai; tiếp tục theo dõi khoản phải trả clearing.

## 20. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Bút toán cân bằng nhưng sai khách hàng | Tổng Nợ/Có khớp nhưng subledger gắn sai CIF. | Reversal/adjustment có phê duyệt và ghi lại đúng khách hàng. |
| Bút toán GL có nhưng subledger thiếu | GL tăng/giảm nhưng số dư tài khoản khách không đổi. | Tra cứu journal/event; đồng bộ hoặc điều chỉnh theo nguồn gốc. |
| Subledger có nhưng GL thiếu | Số dư khách thay đổi nhưng GL không khớp. | Khoanh vùng journal batch và cập nhật GL có kiểm soát. |
| Hold bị ghi như bút toán tiền gửi | Ledger giảm khi chỉ cần giảm available. | Đánh giá bản chất hold; điều chỉnh nếu đã ghi sai. |
| Clearing treo sau khi khách đã bị Ghi Nợ | Khách giảm số dư nhưng tiền chưa settlement. | Theo dõi payable/clearing; không ghi Nợ khách lần nữa. |
| Incoming chưa rõ người nhận | Nostro nhận tiền nhưng chưa xác định CIF/tài khoản. | Ghi suspense liability và tra soát; chỉ phân bổ khi có bằng chứng. |
| Phí bị thu hai lần do retry | Cùng fee event có hai journal. | Giữ một khoản thu hợp lệ; reversal/refund khoản trùng. |
| Hai giao dịch hợp lệ bị coi là trùng | Hai payment ID riêng nhưng cùng số tiền. | Ghi nhận cả hai journal nếu có hai chỉ thị/booking hợp lệ. |
| VAT bị tính trên phí không chịu thuế | Tax code không đúng dịch vụ. | Điều chỉnh tax code/journal và chứng từ theo quy định. |
| VAT bị tính hai lần | Phí đã gồm thuế nhưng hệ thống cộng thêm thuế. | Tách lại net/gross, hoàn/điều chỉnh phần thu thừa. |
| Phí được ghi nhận doanh thu trước khi cung cấp dịch vụ | Khoản thu trước nhiều kỳ bị ghi toàn bộ ngay. | Phân loại doanh thu nhận trước và phân bổ theo chính sách. |
| Thu lãi hai lần | Accrual đã có nhưng lúc thu lại ghi Có income thay vì giảm receivable. | Điều chỉnh về lãi phải thu; ngăn ghi nhận trùng thu nhập. |
| Gốc và lãi bị gộp | Dư nợ gốc giảm cả phần lãi. | Tách cấu phần theo repayment allocation và điều chỉnh loan subledger. |
| Ngày giá trị khác ngày hạch toán | Báo cáo lãi/số dư lệch kỳ. | Giữ hai mốc, điều chỉnh theo chính sách ngày giá trị. |
| Giao dịch return sau settlement | Tiền về sau khi giao dịch gốc đã hoàn tất. | Ghi nhận return riêng, liên kết giao dịch gốc và phí liên quan. |
| Journal batch cuối ngày chạy lại | Batch gốc đã posted nhưng tác vụ timeout. | Tra cứu batch ID và journal ID; không tạo batch trùng. |
| Tỷ giá quy đổi sai | GL chức năng không khớp nguyên tệ/FX deal. | Kiểm tra tỷ giá, ngày giá trị, spread và bút toán FX. |
| Tài khoản suspense tồn đọng | Tiền chưa xác định không có owner/tuổi khoản. | Giao owner, thời hạn tra soát và phương án phân loại. |
| Số dư tài khoản bị âm ngoài hạn mức | Hai lệnh đồng thời cùng dùng số dư cũ. | Đối chiếu hold và journal, xử lý ngoại lệ; kiểm soát lại khả năng chi. |

## 21. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra bút toán chính và bút toán phí, thuế, lãi đi kèm. Tài khoản GL, thuế suất, thời điểm ghi nhận và quy tắc ngày giá trị phải lấy từ chart of accounts, hợp đồng và chính sách có hiệu lực.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Khách nộp 100 triệu tiền mặt vào tài khoản thanh toán. | Nợ tiền mặt 100 triệu, Có tiền gửi khách hàng 100 triệu; ledger tăng đúng 100 triệu. |
| AC-02 | Khách rút 30 triệu tiền mặt. | Nợ tiền gửi khách hàng 30 triệu, Có tiền mặt 30 triệu; số dư giảm đúng. |
| AC-03 | Phong tỏa 200 triệu trên tài khoản có 700 triệu. | Ledger không đổi; hold tăng 200 triệu; available còn 500 triệu theo giả định. |
| AC-04 | Chuyển 200 triệu từ tài khoản thanh toán sang ký quỹ riêng. | Nợ tiền gửi thanh toán, Có tiền gửi ký quỹ; tổng nghĩa vụ tiền gửi không đổi. |
| AC-05 | Chuyển nội bộ 100 triệu giữa hai khách hàng. | Nợ tiền gửi người gửi, Có tiền gửi người nhận; không phát sinh nostro. |
| AC-06 | Chuyển liên ngân hàng đi 100 triệu. | Ghi Nợ khách hàng và Có clearing một lần; settlement tất toán clearing với nostro. |
| AC-07 | Nhận liên ngân hàng 100 triệu đã xác định người nhận. | Nợ nostro/clearing asset, Có tiền gửi khách hàng đúng tài khoản. |
| AC-08 | Tiền đến chưa xác định khách hàng. | Ghi vào suspense liability; không ghi Có nhầm tài khoản khách. |
| AC-09 | Lệnh chuyển bị từ chối trước settlement sau khi đã ghi Nợ khách. | Ghi bút toán hoàn/đảo riêng, khôi phục tiền gửi và tất toán clearing theo trạng thái. |
| AC-10 | Phí chuyển tiền 10.000, VAT giả định 10%. | Trích khách 11.000; Có thu nhập phí 10.000 và thuế phải nộp 1.000. |
| AC-11 | Phí 110.000 đã gồm VAT 10%. | Tách net 100.000 và VAT 10.000; không thu thêm 11.000. |
| AC-12 | Phí được ghi nhận phải thu trước khi thu. | Khi thu, Nợ tiền gửi khách hàng, Có phải thu phí; không ghi nhận thu nhập lần hai. |
| AC-13 | Miễn/hoàn phí đã thu. | Có phê duyệt và fee event gốc; tạo journal điều chỉnh/hoàn, xử lý thuế tương ứng. |
| AC-14 | Trích trước lãi tiền gửi 5 triệu. | Nợ chi phí lãi, Có lãi tiền gửi phải trả 5 triệu. |
| AC-15 | Trả lãi đã trích trước 5 triệu. | Nợ lãi tiền gửi phải trả, Có tiền gửi khách hàng; không ghi chi phí lãi lần hai. |
| AC-16 | Trả lãi gross 5 triệu, thuế khấu trừ giả định 5%. | Nợ lãi phải trả 5 triệu; Có tiền gửi khách 4,75 triệu và thuế phải nộp 0,25 triệu. |
| AC-17 | Trích trước lãi cho vay 9 triệu. | Nợ lãi phải thu, Có thu nhập lãi 9 triệu theo chính sách. |
| AC-18 | Thu nợ 50 triệu gồm gốc 40, lãi 9, phí 1 triệu đã phải thu. | Nợ tiền thu nợ 50 triệu; Có gốc 40, lãi phải thu 9, phí phải thu 1 triệu. |
| AC-19 | Khách trả thiếu 35 triệu theo waterfall phí 1, lãi 9, gốc 25 triệu. | Phân bổ đúng cấu phần; dư nợ gốc chỉ giảm 25 triệu. |
| AC-20 | Giải ngân khoản vay 500 triệu vào tài khoản thanh toán. | Nợ cho vay 500 triệu, Có tiền gửi khách hàng 500 triệu. |
| AC-21 | Thu phí giải ngân 5 triệu và VAT giả định 10%. | Nợ tiền gửi khách 5,5 triệu; Có phí 5 triệu và thuế 0,5 triệu; dư nợ gốc không tự giảm. |
| AC-22 | Phí vay phải phân bổ theo lãi suất thực tế. | Ghi nhận/phân bổ theo chính sách; không ghi toàn bộ ngay khi không đủ điều kiện. |
| AC-23 | Thu phí dịch vụ 1,2 triệu cho 12 tháng, ghi nhận theo thời gian. | Ghi doanh thu nhận trước và phân bổ 100.000/tháng; thuế theo thời điểm quy định. |
| AC-24 | Phát hành bảo lãnh 5 tỷ, ký quỹ 500 triệu. | Theo dõi cam kết theo quy định; ký quỹ riêng; không ghi khoản vay 5 tỷ chỉ vì phát hành. |
| AC-25 | Ngân hàng thanh toán bảo lãnh 2 tỷ. | Ghi Nợ phải thu khách/cho vay bắt buộc, Có nostro 2 tỷ; cập nhật cam kết và ký quỹ. |
| AC-26 | Chuyển USD 10.000 giữa hai tài khoản USD. | Nợ tiền gửi USD nguồn, Có tiền gửi USD đích; lưu giá trị quy đổi GL và tỷ giá. |
| AC-27 | Giao dịch phát sinh thấu chi 50 triệu. | Phân loại phần dư nợ thấu chi theo GL; không để sai bản chất tiền gửi/cho vay. |
| AC-28 | Cùng payment ID được gửi lại sau timeout. | Chỉ một journal chính, một fee/tax event theo lệnh; không giảm số dư lần hai. |
| AC-29 | Hai payment ID độc lập cùng trích 200 triệu. | Có hai journal chính, tổng Ghi Nợ 400 triệu; không loại một lệnh vì cùng số tiền. |
| AC-30 | Đối soát cuối ngày GL, subledger, phí, thuế, lãi và clearing. | Tổng Nợ=Có; số dư chi tiết khớp GL; pending/suspense/clearing có mã và owner. |

Mỗi ca nghiệm thu cần lưu transaction ID, payment ID, journal ID, tài khoản nguồn/đích, CIF/pháp nhân, số tiền nguyên tệ, số tiền quy đổi, tỷ giá, posting date, value date, settlement date, tài khoản GL Nợ/Có, fee/tax/interest event, số dư trước/sau và trạng thái cuối. Với retry, phải chứng minh cùng một payment ID chỉ tạo một tác động tài chính. Với hai lệnh độc lập, phải chứng minh hai payment ID và hai journal riêng, số dư thay đổi theo tổng tiền đã thực hiện.

## 22. Checklist rà soát bút toán

- Bút toán đang được lập từ góc nhìn sổ sách ngân hàng hay khách hàng?
- Bản chất giao dịch là tiền gửi, cho vay, chuyển tiền, phí, thuế hay lãi?
- CIF/pháp nhân và tài khoản khách hàng đã đúng chưa?
- Tài khoản GL Nợ/Có có đúng bản chất tài sản/nợ phải trả/thu nhập/chi phí không?
- Bút toán chính đã tách khỏi phí, thuế và lãi chưa?
- Phí có căn cứ biểu phí/hợp đồng và đúng thời điểm không?
- Thuế đã dùng đúng tax code và cơ sở tính chưa?
- Phí đã gồm thuế hay chưa?
- Lãi đã được trích trước chưa?
- Khoản thu đang giảm receivable hay ghi nhận income mới?
- Gốc, lãi và phí thu nợ có được phân bổ riêng không?
- Ngày hạch toán, ngày giá trị và settlement date có rõ không?
- Hold có chỉ làm giảm available hay đã chuyển thành bút toán?
- Clearing/nostro có được tất toán theo settlement không?
- Incoming chưa rõ người nhận có nằm trong suspense không?
- Giao dịch ngoại tệ có nguyên tệ, tỷ giá và giá trị quy đổi không?
- Reversal/return/refund có liên kết journal gốc không?
- Cùng payment ID có journal hoặc fee event trùng không?
- Hai payment ID độc lập có bị loại nhầm là retry không?
- Tổng Nợ có bằng tổng Có theo đồng tiền chức năng không?
- Subledger có khớp GL theo tài khoản/đồng tiền/sản phẩm không?
- Tài khoản suspense và clearing có tuổi khoản, owner và hạn xử lý không?
- Giao dịch pending/unknown đã được đối chiếu sao kê chưa?
- Báo cáo số dư trước/sau có phản ánh đúng bút toán và hold không?

Bút toán chính phải ghi đúng sự kiện kinh tế; phí, thuế và lãi phải được tách theo căn cứ và thời điểm ghi nhận. Tiền gửi khách hàng là nghĩa vụ của ngân hàng, dư nợ cho vay là tài sản; vì vậy chiều Nợ/Có phải được đọc từ góc nhìn ngân hàng. Hold thường làm giảm số dư khả dụng mà không làm giảm ledger; clearing theo dõi khoản thanh toán chưa quyết toán; accrual ghi nhận lãi/phí đã phát sinh nhưng chưa thu/chi. Một retry chỉ tạo một journal cho cùng giao dịch kinh tế, còn hai lệnh hợp lệ phải có hai tác động riêng. Đối soát GL, subledger, sao kê, clearing và các sự kiện phí/thuế/lãi giúp bảo đảm số dư và báo cáo kế toán chính xác.

