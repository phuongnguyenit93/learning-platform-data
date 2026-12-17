# Liên kết hồ sơ đề nghị với quyết định cho phép điều chỉnh

## 1. Bản chất nghiệp vụ

Trong hoạt động ngân hàng, một bút toán đã ghi sổ có thể cần điều chỉnh do nhập sai tài khoản, sai số tiền, sai ngày giá trị, ghi nhận trùng, phân bổ nhầm người thụ hưởng hoặc nhận được kết quả thanh toán mới. Mọi điều chỉnh làm thay đổi số dư khách hàng, nghĩa vụ với đối tác, tài khoản thanh toán hoặc báo cáo kế toán phải có hồ sơ đề nghị, bằng chứng, quyết định cho phép và bút toán thực hiện liên kết được với nhau.

Hồ sơ đề nghị điều chỉnh giải thích **vì sao cần sửa**. Quyết định cho phép điều chỉnh xác định **ai có thẩm quyền chấp thuận, chấp thuận nội dung nào, trong giới hạn nào và vào thời điểm nào**. Bút toán điều chỉnh thể hiện **tác động tài chính thực tế sau khi được phép**. Nhật ký kiểm toán lưu lại toàn bộ quá trình và bằng chứng.

Một hồ sơ đầy đủ phải nối được:

1. Giao dịch nghiệp vụ gốc và yêu cầu của khách hàng.
2. Bút toán gốc đã ghi sổ.
3. Sai lệch được phát hiện và bằng chứng xác minh.
4. Hồ sơ đề nghị điều chỉnh, người lập và lý do.
5. Kết quả thẩm định và quyết định của người có thẩm quyền.
6. Bút toán đảo/điều chỉnh thực tế, ngày hạch toán và ngày giá trị.
7. Kết quả đối chiếu sau điều chỉnh và thông báo liên quan.

Không xóa bút toán gốc hoặc sửa lịch sử để làm cho số dư mới trông như chưa từng có sai lệch. Điều chỉnh phải tạo dấu vết mới, tham chiếu bản ghi bị ảnh hưởng và giữ được số dư trước/sau. Quyết định được phê duyệt cũng không tự làm thay đổi số dư; chỉ bút toán được thực hiện hợp lệ mới tạo hiệu lực tài chính.

Bài này tập trung vào hồ sơ đề nghị, quyết định phê duyệt, bút toán điều chỉnh và audit trail trong nghiệp vụ ngân hàng. Ví dụ dùng sai lệch ghi Nợ trùng của một lệnh chuyển tiền đã được thanh toán một lần. Cần phân biệt rõ lệnh bị ghi sổ trùng với hai chỉ thị độc lập mà khách hàng thực sự xác nhận riêng.

## 2. Phân biệt đề nghị, quyết định và bút toán

### 2.1. Hồ sơ đề nghị điều chỉnh

Hồ sơ đề nghị là bản ghi nghiệp vụ do người được giao nhiệm vụ lập để yêu cầu xử lý sai lệch. Hồ sơ chưa phải là quyết định và chưa được phép tự tạo bút toán.

Nội dung tối thiểu:

- Mã hồ sơ đề nghị duy nhất.
- Mã khách hàng, tài khoản, pháp nhân và đơn vị nghiệp vụ liên quan.
- Mã giao dịch gốc, mã tham chiếu thanh toán và mã bút toán gốc.
- Loại sai lệch và thời điểm phát hiện.
- Số tiền/đồng tiền bị ảnh hưởng.
- Số dư trước và sau theo sổ hiện tại, số dư đúng dự kiến.
- Bằng chứng từ Core Banking, sổ cái, sao kê và hệ thống thanh toán.
- Phương án điều chỉnh đề xuất và bút toán dự kiến.
- Ảnh hưởng đến số dư khả dụng, khoản giữ, hạn mức, phí/lãi và đối tác.
- Người lập, đơn vị, thời điểm lập và người chịu trách nhiệm.

Người lập phải mô tả được nguyên nhân và số liệu đối chiếu. Nội dung “khách hàng khiếu nại, đề nghị hoàn tiền” chưa đủ để kết luận ngân hàng đã ghi Nợ sai.

### 2.2. Quyết định cho phép điều chỉnh

Quyết định là kết quả xem xét của người có thẩm quyền. Quyết định phải tham chiếu đúng hồ sơ đề nghị và ghi rõ:

- Chấp thuận, từ chối, yêu cầu bổ sung hay trả lại.
- Phạm vi được phép điều chỉnh.
- Số tiền và đồng tiền tối đa được điều chỉnh.
- Tài khoản Nợ/Có hoặc loại thao tác được phép.
- Ngày hạch toán và ngày giá trị được phép áp dụng.
- Điều kiện phải hoàn tất trước khi ghi sổ.
- Người đề xuất, người thẩm định và người phê duyệt.
- Căn cứ chính sách, hợp đồng hoặc kết quả xác minh.
- Thời hạn hiệu lực của quyết định.

Quyết định cho phép ghi Có 12 triệu vào tài khoản khách hàng không tự động cho phép ghi Có 15 triệu, hoàn phí, điều chỉnh lãi hoặc sửa ngày giá trị nếu những nội dung đó không nằm trong phạm vi được duyệt.

### 2.3. Bút toán điều chỉnh

Bút toán là hành động tài chính thực tế được ghi vào sổ. Mỗi bút toán phải có mã riêng và liên kết:

- Mã hồ sơ đề nghị.
- Mã quyết định phê duyệt.
- Mã giao dịch gốc.
- Mã bút toán bị điều chỉnh/đảo.
- Người hoặc quy trình thực hiện.
- Thời điểm ghi sổ, ngày hạch toán và ngày giá trị.
- Tài khoản Nợ/Có, số tiền và đồng tiền.

Bút toán phải cân Nợ/Có và nằm trong phạm vi quyết định. Nếu thực hiện một phần, phải lưu số tiền được duyệt, số tiền đã thực hiện và phần còn lại.

### 2.4. Nhật ký kiểm toán

Audit trail ghi nhận ai đã làm gì, trên đối tượng nào, lúc nào, vì sao và kết quả ra sao. Nhật ký phải cho phép dựng lại chuỗi sự kiện mà không cần dựa vào trí nhớ của nhân viên.

Nhật ký không thay thế hồ sơ và chứng từ. Nó chứng minh lịch sử thao tác, trong khi hồ sơ lưu lý do/bằng chứng và sổ kế toán chứng minh hiệu lực tài chính.

## 3. Hồ sơ giao dịch mẫu

### 3.1. Khách hàng và tài khoản

| Thuộc tính | Giá trị |
|---|---:|
| Mã khách hàng | CUS-AP-081 |
| Tài khoản thanh toán | 111-222-333 |
| Đồng tiền | VND |
| Số dư kế toán đầu tình huống | 90.000.000 |
| Khoản giữ khác | 5.000.000 |
| Số dư khả dụng đầu tình huống | 85.000.000 |
| Hạn mức chuyển tiền trong ngày | 50.000.000 |
| Hạn mức đã sử dụng trước giao dịch | 10.000.000 |
| Hạn mức còn lại | 40.000.000 |

Không có thấu chi và không tính phí trong ví dụ. Khoản giữ 5 triệu thuộc nghĩa vụ khác, không liên quan đến lệnh chuyển tiền đang được điều chỉnh.

### 3.2. Giao dịch gốc

Ngày 25/06/2027, khách hàng xác nhận chuyển 12.000.000 VND đến Công ty Dịch vụ Minh Long:

| Thuộc tính | Giá trị |
|---|---|
| Mã giao dịch nghiệp vụ | TRF-AP-20270625-009 |
| Mã tham chiếu thanh toán | CLX-2506-7781 |
| Tài khoản nguồn | 111-222-333 |
| Người thụ hưởng | CTY Dịch vụ Minh Long |
| Số tiền | 12.000.000 VND |
| Kênh | Mobile Banking |
| Ngày giao dịch | 25/06/2027 |
| Ngày giá trị | 25/06/2027 |
| Trạng thái thanh toán | Đã quyết toán |

### 3.3. Sai lệch phát hiện

Do sự kiện ghi sổ bị xử lý lặp, Core Banking có hai bút toán ghi Nợ tiền gửi khách hàng cùng tham chiếu TRF-AP-20270625-009:

| Mã bút toán | Nội dung | Nợ tiền gửi khách hàng | Có phải trả clearing |
|---|---|---:|---:|
| JRN-AP-2506-091 | Ghi Nợ chuyển tiền gốc | 12.000.000 | 12.000.000 |
| JRN-AP-2506-092 | Bản ghi trùng | 12.000.000 | 12.000.000 |
| **Tổng ghi nhận** | | **24.000.000** | **24.000.000** |

Sao kê CLEARING-X chỉ có một lần ghi Nợ tài khoản thanh toán 12 triệu với mã CLX-2506-7781. Ngân hàng thụ hưởng xác nhận chỉ nhận một khoản 12 triệu.

Vì vậy, sai lệch đang xét là bút toán JRN-AP-2506-092 ghi nhận trùng. Lệnh chuyển tiền gốc hợp lệ và đã được thanh toán một lần. Không được đảo JRN-AP-2506-091 hoặc hủy giao dịch gốc.

## 4. Tác động số dư trước khi điều chỉnh

### 4.1. Số dư đúng nếu chỉ ghi nhận một lần

| Chỉ tiêu | Đầu kỳ | Một giao dịch hợp lệ | Số dư đúng |
|---|---:|---:|---:|
| Số dư kế toán | 90.000.000 | -12.000.000 | 78.000.000 |
| Khoản giữ khác | 5.000.000 | 0 | 5.000.000 |
| Số dư khả dụng | 85.000.000 | -12.000.000 | 73.000.000 |
| Hạn mức đã dùng | 10.000.000 | +12.000.000 | 22.000.000 |
| Hạn mức còn lại | 40.000.000 | -12.000.000 | 28.000.000 |

### 4.2. Số dư thực tế đang hiển thị do ghi Nợ trùng

| Chỉ tiêu | Đầu kỳ | Hai bút toán ghi Nợ | Số dư đang có |
|---|---:|---:|---:|
| Số dư kế toán | 90.000.000 | -24.000.000 | 66.000.000 |
| Khoản giữ khác | 5.000.000 | 0 | 5.000.000 |
| Số dư khả dụng | 85.000.000 | -24.000.000 | 61.000.000 |
| Hạn mức đã dùng theo sổ | 10.000.000 | +24.000.000 | 34.000.000 |
| Hạn mức còn lại theo sổ | 40.000.000 | -24.000.000 | 16.000.000 |

### 4.3. Sai lệch cần điều chỉnh

| Chỉ tiêu | Số dư đang có | Số dư đúng | Chênh lệch |
|---|---:|---:|---:|
| Số dư kế toán | 66.000.000 | 78.000.000 | +12.000.000 |
| Số dư khả dụng | 61.000.000 | 73.000.000 | +12.000.000 |
| Hạn mức đã dùng | 34.000.000 | 22.000.000 | -12.000.000 |
| Hạn mức còn lại | 16.000.000 | 28.000.000 | +12.000.000 |
| Phải trả clearing của giao dịch | 24.000.000 | 12.000.000 | -12.000.000 |

Sao kê clearing chứng minh tiền thực tế đã rời tài khoản thanh toán một lần. Do đó, ngoài việc khôi phục số dư khách hàng, phải giảm phần nghĩa vụ clearing bị ghi tăng trùng. Không được chỉ ghi Có khách hàng mà bỏ nguyên khoản phải trả clearing sai.

## 5. Phân biệt loại điều chỉnh

### 5.1. Reversal — đảo bút toán

Reversal tạo bút toán ngược chiều để triệt tiêu một bút toán sai hoặc giao dịch đã bị hủy/trả về. Bút toán đảo phải tham chiếu bản gốc và giữ nguyên lịch sử.

Ví dụ, JRN-AP-2506-092 ghi trùng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả clearing — CLEARING-X | 12.000.000 | |
| Tiền gửi khách hàng — CUS-AP-081 | | 12.000.000 |
| **Tổng** | **12.000.000** | **12.000.000** |

Bút toán này đảo riêng bản ghi trùng JRN-AP-2506-092. Nó không đảo giao dịch gốc JRN-AP-2506-091.

### 5.2. Adjustment — điều chỉnh chênh lệch

Adjustment ghi nhận phần chênh lệch cần sửa khi không thể đảo toàn bộ bút toán gốc hoặc khi cần bổ sung số tiền/tài khoản/ngày giá trị đúng. Điều chỉnh phải nêu rõ cơ sở tính và quan hệ với giao dịch gốc.

Ví dụ ngân hàng ghi phí 200.000 VND trong khi biểu phí và quyết định thu phí chỉ cho phép 150.000 VND. Điều chỉnh 50.000 VND phải tham chiếu bút toán phí gốc, bảng phí và quyết định cho phép; không sửa trực tiếp số tiền lịch sử.

### 5.3. Refund — hoàn tiền

Refund là dòng tiền hoàn lại cho khách hàng hoặc bên trả tiền theo một giao dịch hoàn/return hợp lệ. Refund không đồng nghĩa với reversal của lỗi hạch toán.

Nếu chuyển tiền đã thực sự được thanh toán rồi ngân hàng thụ hưởng trả lại, ngân hàng phải ghi nhận tiền hoàn nhận được và sau đó ghi Có khách hàng theo căn cứ. Nếu chỉ có bút toán nội bộ ghi trùng nhưng tiền ra ngoài chỉ một lần, xử lý reversal của bút toán trùng; không tạo thêm một giao dịch hoàn tiền từ đối tác.

### 5.4. Reclassification — chuyển loại tài khoản

Reclassification chuyển số dư giữa các tài khoản kế toán khi bản chất giao dịch không đổi nhưng phân loại GL sai. Ví dụ, khoản phải trả được ghi nhầm vào tài khoản suspense. Việc chuyển loại phải có hồ sơ và quyết định, không làm thay đổi tổng tài sản/nợ phải trả nếu chỉ chuyển giữa các tài khoản cùng bản chất.

### 5.5. Không dùng một loại bút toán cho mọi trường hợp

| Nguyên nhân | Cách xử lý thường phù hợp |
|---|---|
| Ghi Nợ trùng nhưng thanh toán ngoài chỉ một lần | Reversal bút toán ghi trùng |
| Giao dịch gốc bị từ chối trước quyết toán | Đảo bút toán ghi Nợ/ghi phải trả nếu đã phát sinh |
| Đã thanh toán rồi bị ngân hàng nhận trả về | Refund/return theo dòng tiền hoàn thực tế |
| Sai số tiền nhưng một phần giao dịch hợp lệ | Adjustment phần chênh lệch hoặc hủy/thực hiện lại theo quy trình |
| Sai tài khoản GL, bản chất giao dịch đúng | Reclassification |
| Sai ngày giá trị | Điều chỉnh ngày giá trị theo thẩm quyền và quy định kỳ |

Không chọn reversal chỉ vì khách hàng yêu cầu hoàn tiền. Trước hết phải xác định tiền đã đi đâu, bút toán nào sai và trạng thái quyết toán.

## 6. Hồ sơ đề nghị điều chỉnh

### 6.1. Mã hồ sơ và thông tin nhận diện

Hồ sơ mẫu:

| Thuộc tính | Giá trị |
|---|---|
| Mã hồ sơ đề nghị | ADJ-AP-20270626-017 |
| Mã giao dịch gốc | TRF-AP-20270625-009 |
| Bút toán bị đề nghị đảo | JRN-AP-2506-092 |
| Bút toán gốc hợp lệ | JRN-AP-2506-091 |
| Mã clearing reference | CLX-2506-7781 |
| Khách hàng | CUS-AP-081 |
| Tài khoản | 111-222-333 |
| Số tiền đề nghị | 12.000.000 VND |
| Loại điều chỉnh | Reversal bút toán trùng |
| Người lập | Maker-OPS-014 |
| Đơn vị | Vận hành thanh toán |
| Thời điểm lập | 26/06/2027 09:30 |

### 6.2. Mô tả sai lệch

Hồ sơ phải trình bày sự kiện theo trình tự:

1. Khách hàng xác nhận một lệnh chuyển 12 triệu, mã TRF-AP-20270625-009.
2. Hệ thống ghi hai bút toán JRN-AP-2506-091 và JRN-AP-2506-092 cùng tham chiếu lệnh gốc.
3. Sao kê CLEARING-X chỉ ghi Nợ 12 triệu một lần.
4. BANK-B xác nhận người thụ hưởng chỉ nhận 12 triệu.
5. Số dư khách hàng bị giảm thừa 12 triệu và phải trả clearing bị tăng thừa 12 triệu.
6. Đề nghị đảo JRN-AP-2506-092, giữ nguyên JRN-AP-2506-091.

### 6.3. Bằng chứng đính kèm

| Mã bằng chứng | Nội dung | Mục đích |
|---|---|---|
| EVD-001 | Chỉ thị chuyển tiền đã xác thực | Chứng minh khách chỉ xác nhận một lệnh |
| EVD-002 | Sổ phụ khách hàng | Chứng minh có hai dòng ghi Nợ 12 triệu |
| EVD-003 | Sổ GL hai bút toán | Chứng minh hai voucher có cùng business transaction ID |
| EVD-004 | Sao kê CLEARING-X | Chứng minh chỉ có một dòng thanh toán 12 triệu |
| EVD-005 | Xác nhận từ BANK-B | Chứng minh người thụ hưởng chỉ nhận một lần |
| EVD-006 | Báo cáo số dư và hạn mức | Lượng hóa tác động sai lệch |
| EVD-007 | Nhật ký xử lý sự kiện | Xác định nguyên nhân ghi sổ lặp |

Bằng chứng phải có nguồn, thời điểm lấy, người cung cấp và phạm vi. Ảnh chụp màn hình có thể hỗ trợ nhưng cần đối chiếu với bản ghi nguồn hoặc báo cáo được kiểm soát.

### 6.4. Phương án và bút toán dự kiến

Hồ sơ đề nghị:

- Đảo bút toán JRN-AP-2506-092.
- Nợ phải trả clearing 12 triệu.
- Có tiền gửi khách hàng CUS-AP-081 12 triệu.
- Không thay đổi bút toán gốc JRN-AP-2506-091.
- Không tạo lệnh thanh toán mới.
- Cập nhật hạn mức đã dùng từ 34 triệu về 22 triệu và hạn mức còn lại từ 16 triệu lên 28 triệu theo quy tắc hạn mức.
- Đối chiếu lại tài khoản khách hàng và tài khoản phải trả clearing sau điều chỉnh.

### 6.5. Ảnh hưởng nếu không điều chỉnh

Hồ sơ phải chỉ ra hậu quả:

- Khách hàng bị giảm số dư thêm 12 triệu không có căn cứ.
- Số dư khả dụng thấp hơn đúng 12 triệu.
- Hạn mức ngày bị tiêu thụ thừa 12 triệu.
- Nghĩa vụ phải trả clearing cao hơn số tiền thực tế cần thanh toán.
- Báo cáo giao dịch, khiếu nại và đối soát bị sai.
- Khách hàng có thể bị từ chối một giao dịch hợp lệ do số dư/hạn mức bị giảm sai.

## 7. Thẩm định hồ sơ trước khi quyết định

### 7.1. Kiểm tra tính đầy đủ

Người thẩm định kiểm tra:

- Mã hồ sơ, mã giao dịch và mã bút toán có đầy đủ không.
- Hồ sơ có đúng khách hàng/tài khoản/pháp nhân không.
- Số tiền và đồng tiền có thống nhất trên các nguồn không.
- Có bút toán gốc và bút toán bị đề nghị đảo không.
- Bằng chứng có nguồn đáng tin cậy và đủ thời điểm không.
- Phương án điều chỉnh có bút toán cân Nợ/Có không.
- Tác động đến số dư, hạn mức, phí/lãi và đối tác đã được tính chưa.

Thiếu sao kê hoặc chưa xác định được giao dịch đã quyết toán hay chưa thì chưa đủ căn cứ đảo bút toán. Hồ sơ được trả lại để bổ sung hoặc chuyển trạng thái chờ xác minh.

### 7.2. Kiểm tra đúng bản chất

Người thẩm định phải xác định:

- Khách hàng thực sự gửi một chỉ thị hay hai chỉ thị độc lập.
- Hai bút toán có cùng mã giao dịch hay có hai mã nghiệp vụ khác nhau.
- Có một hay hai lần thanh toán thực tế ở hệ thống bên ngoài.
- Bút toán nào hợp lệ, bút toán nào trùng.
- Tiền đã rời tài khoản thanh toán chưa.
- Có khoản hoàn/trả về nào đang xử lý không.

Không kết luận duplicate chỉ vì hai dòng có cùng số tiền và gần nhau về thời gian. Phải kiểm tra mã chỉ thị, bằng chứng xác nhận và dòng tiền ngoài ngân hàng.

### 7.3. Kiểm tra phạm vi quyền

Người thẩm định kiểm tra:

- Người lập có quyền đề nghị loại điều chỉnh này không.
- Người phê duyệt có thẩm quyền theo số tiền và loại tài khoản không.
- Người lập có đồng thời là người duyệt hay không.
- Điều chỉnh có ảnh hưởng tài khoản khách hàng, GL kiểm soát, Nostro hoặc tài khoản đối tác không.
- Có cần phê duyệt bổ sung từ kế toán, vận hành thanh toán hoặc quản lý rủi ro không.

### 7.4. Kết quả thẩm định

| Kết quả | Ý nghĩa | Bước tiếp theo |
|---|---|---|
| Đủ điều kiện trình duyệt | Bằng chứng và phương án đầy đủ | Chuyển người có thẩm quyền |
| Yêu cầu bổ sung | Thiếu dữ kiện hoặc chứng từ | Trả hồ sơ, giữ nguyên số dư |
| Không đủ căn cứ | Không chứng minh được sai lệch | Từ chối hoặc chuyển tra soát |
| Sai loại điều chỉnh | Phương án không phù hợp trạng thái dòng tiền | Yêu cầu lập lại phương án |
| Nghi ngờ gian lận/lạm quyền | Có dấu hiệu can thiệp trái phép | Chuyển đơn vị kiểm soát/điều tra |

## 8. Quyết định cho phép điều chỉnh

### 8.1. Nội dung quyết định mẫu

| Thuộc tính | Giá trị |
|---|---|
| Mã quyết định | DEC-AP-20270626-008 |
| Hồ sơ đề nghị | ADJ-AP-20270626-017 |
| Kết quả | Chấp thuận |
| Loại điều chỉnh | Reversal bút toán trùng |
| Bút toán được phép đảo | JRN-AP-2506-092 |
| Số tiền tối đa | 12.000.000 VND |
| Tài khoản Nợ | Phải trả clearing |
| Tài khoản Có | Tiền gửi khách hàng CUS-AP-081 |
| Điều kiện | Chỉ đảo voucher trùng, giữ nguyên voucher gốc |
| Ngày hạch toán | 26/06/2027 |
| Ngày giá trị | Theo quy tắc điều chỉnh được phê duyệt |
| Người thẩm định | Reviewer-OPS-022 |
| Người phê duyệt | Approver-FIN-006 |
| Thời điểm phê duyệt | 26/06/2027 11:10 |

### 8.2. Kiểm tra quyết định trước khi thực hiện

Trước khi tạo bút toán, hệ thống hoặc nhân viên thực hiện phải xác minh:

- Quyết định thuộc đúng hồ sơ ADJ-AP-20270626-017.
- Quyết định còn hiệu lực và chưa bị thu hồi.
- Bút toán JRN-AP-2506-092 vẫn tồn tại và chưa bị đảo trước đó.
- Số tiền được phép bằng số tiền thực hiện.
- Tài khoản Nợ/Có đúng như quyết định.
- Không có quyết định khác đang xử lý cùng bút toán.
- Người thực hiện có quyền ghi sổ nhưng không tự phê duyệt hồ sơ của mình.

Nếu trạng thái bút toán gốc thay đổi sau khi duyệt, phải đánh giá lại. Không thực hiện một quyết định cũ trên đối tượng đã được điều chỉnh bởi hồ sơ khác.

### 8.3. Từ chối hoặc yêu cầu bổ sung

Quyết định từ chối cần nêu:

- Lý do từ chối.
- Bằng chứng chưa đáp ứng.
- Rủi ro nếu thực hiện điều chỉnh.
- Có được lập hồ sơ mới sau khi bổ sung hay không.
- Trạng thái số dư và khoản giữ trong thời gian chờ.

Không xóa hồ sơ bị từ chối. Nếu hồ sơ được lập lại, hồ sơ mới phải liên kết hồ sơ trước và chỉ rõ nội dung đã thay đổi.

## 9. Thực hiện bút toán theo quyết định

### 9.1. Bút toán đảo bản ghi trùng

Sau khi DEC-AP-20270626-008 được chấp thuận, người thực hiện tạo bút toán mới:

| Thuộc tính | Giá trị |
|---|---|
| Mã bút toán điều chỉnh | ADJ-JRN-20270626-031 |
| Hồ sơ đề nghị | ADJ-AP-20270626-017 |
| Quyết định | DEC-AP-20270626-008 |
| Bút toán gốc bị đảo | JRN-AP-2506-092 |
| Mã giao dịch gốc | TRF-AP-20270625-009 |
| Số tiền | 12.000.000 VND |
| Trạng thái | Đã ghi sổ |

Bút toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả clearing — CLEARING-X | 12.000.000 | |
| Tiền gửi khách hàng — CUS-AP-081 | | 12.000.000 |
| **Tổng** | **12.000.000** | **12.000.000** |

### 9.2. Kết quả số dư sau điều chỉnh

| Chỉ tiêu | Trước điều chỉnh | Biến động | Sau điều chỉnh |
|---|---:|---:|---:|
| Số dư kế toán khách hàng | 66.000.000 | +12.000.000 | 78.000.000 |
| Khoản giữ khác | 5.000.000 | 0 | 5.000.000 |
| Số dư khả dụng | 61.000.000 | +12.000.000 | 73.000.000 |
| Hạn mức đã dùng | 34.000.000 | -12.000.000 | 22.000.000 |
| Hạn mức còn lại | 16.000.000 | +12.000.000 | 28.000.000 |
| Phải trả clearing của giao dịch | 24.000.000 | -12.000.000 | 12.000.000 |

Phải trả clearing còn 12 triệu là nghĩa vụ đúng cho giao dịch đã thanh toán một lần. Khi đối chiếu settlement, bút toán quyết toán 12 triệu sẽ tất toán số dư này:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả clearing — CLEARING-X | 12.000.000 | |
| Tiền gửi tại CLEARING-X | | 12.000.000 |

Sau quyết toán, phải trả clearing của giao dịch về 0. Bút toán quyết toán không làm thay đổi số dư khách hàng lần nữa.

### 9.3. Hạn mức và các chỉ tiêu liên quan

Hạn mức đã dùng phải phản ánh một chỉ thị chuyển tiền hợp lệ, không phải số lượng bút toán. Sau điều chỉnh:

- Giao dịch gốc vẫn tiêu thụ 12 triệu hạn mức.
- Bản ghi trùng không được tính thêm.
- Hạn mức đã dùng trở về 22 triệu, bao gồm 10 triệu đã dùng trước và 12 triệu giao dịch hợp lệ.
- Hạn mức còn lại là 28 triệu.

Nếu phí, lãi hoặc hạn mức khác bị ảnh hưởng, phải tính riêng theo chính sách. Không tự động hoàn phí nếu hồ sơ chỉ đề nghị đảo bút toán ghi Nợ trùng.

### 9.4. Nếu phát hiện tiền đã rời tài khoản thanh toán hai lần

Nếu sao kê CLEARING-X chứng minh hai lần trừ 12 triệu và có hai mã thanh toán đã quyết toán, không được dùng bút toán đảo phải trả như ví dụ trên để giả định dòng tiền chỉ ra một lần.

Khi đó cần:

- Xác minh lần thanh toán thứ hai có phải chỉ thị độc lập hay thanh toán trùng.
- Nếu là thanh toán trùng ngoài ngân hàng, ghi nhận khoản phải thu/thu hồi từ đối tác hoặc bên nhận theo căn cứ.
- Ghi Có lại khách hàng chỉ khi có quyết định và căn cứ tài chính phù hợp.
- Theo dõi việc thu hồi tiền và ngày giá trị.
- Giữ hai mã thanh toán và quan hệ với cùng chỉ thị gốc trong hồ sơ điều tra.

Đây là tình huống khác về bản chất với duplicate posting nội bộ nhưng chỉ có một dòng tiền ra.

## 10. Phân biệt một chỉ thị bị ghi sổ trùng và hai chỉ thị hợp lệ

### 10.1. Một chỉ thị bị gửi lại hoặc xử lý lặp

Một lệnh gốc TRF-AP-20270625-009 có thể tạo:

- Hai channel request ID do ứng dụng gửi lại.
- Nhiều thông điệp kỹ thuật cùng tham chiếu business transaction ID.
- Nhiều alert hoặc log xử lý.
- Một bút toán hợp lệ và một bút toán ghi sổ trùng.

Chỉ thị vẫn là một giao dịch. Nếu clearing chỉ quyết toán một lần, một bút toán ghi Nợ khách hàng và một nghĩa vụ phải trả là đúng. Bản ghi ghi sổ thứ hai phải được xử lý như sai lệch có hồ sơ và quyết định.

### 10.2. Hai chỉ thị hợp lệ độc lập

Khách hàng có thể chủ động lập hai lệnh 12 triệu cùng tài khoản và cùng người thụ hưởng:

| Thuộc tính | Chỉ thị A | Chỉ thị B |
|---|---|---|
| Mã nghiệp vụ | TRF-AP-20270625-101 | TRF-AP-20270625-102 |
| Số tiền | 12.000.000 | 12.000.000 |
| Người thụ hưởng | CTY Dịch vụ Minh Long | CTY Dịch vụ Minh Long |
| Nội dung | Hóa đơn ML-A | Hóa đơn ML-B |
| Bằng chứng xác nhận | Riêng | Riêng |
| Mã thanh toán | CLX-101 | CLX-102 |

Nếu cả hai chỉ thị được xác thực, được cấp quyền và có đủ số dư/hạn mức, cả hai phải được thực hiện. Không lập hồ sơ đảo chỉ vì số tiền, người nhận và tài khoản nguồn giống nhau.

### 10.3. Biến động số dư cho hai chỉ thị riêng

Giả sử số dư kế toán đầu 90 triệu, khoản giữ khác 5 triệu và số dư khả dụng 85 triệu:

| Chỉ tiêu | Ban đầu | Sau A | Sau B |
|---|---:|---:|---:|
| Số dư kế toán | 90.000.000 | 78.000.000 | 66.000.000 |
| Khoản giữ khác | 5.000.000 | 5.000.000 | 5.000.000 |
| Số dư khả dụng | 85.000.000 | 73.000.000 | 61.000.000 |
| Hạn mức đã dùng | 10.000.000 | 22.000.000 | 34.000.000 |
| Hạn mức còn lại | 40.000.000 | 28.000.000 | 16.000.000 |

Đây là hai lần ghi Nợ hợp lệ nếu mỗi chỉ thị có mã, xác nhận và kết quả thanh toán riêng. Hồ sơ điều chỉnh chỉ được mở khi có bằng chứng sai lệch thực sự.

## 11. Phân quyền và nguyên tắc maker-checker

### 11.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Maker | Lập hồ sơ, mô tả sai lệch, đính kèm bằng chứng, đề xuất bút toán |
| Reviewer | Kiểm tra tính đúng, đầy đủ, bản chất giao dịch và số liệu |
| Approver | Quyết định cho phép/từ chối theo hạn mức thẩm quyền |
| Executor | Thực hiện bút toán đã được duyệt |
| Reconciler | Đối chiếu kết quả sau điều chỉnh với sổ và sao kê |
| Supervisor | Xử lý ngoại lệ, vượt hạn mức hoặc xung đột quyết định |

Một người có thể có nhiều vai trò theo quy định nội bộ, nhưng phải bảo đảm tách biệt các bước bắt buộc. Người lập không tự phê duyệt hồ sơ của mình nếu chính sách yêu cầu maker-checker.

### 11.2. Ma trận phê duyệt minh họa

| Giá trị điều chỉnh | Thẩm quyền tối thiểu |
|---|---|
| Đến 5 triệu VND | Reviewer và Approver cấp nhóm |
| Trên 5 đến 50 triệu VND | Reviewer và trưởng đơn vị |
| Trên 50 đến 500 triệu VND | Reviewer, trưởng đơn vị và quản lý kế toán/vận hành |
| Trên 500 triệu VND | Cấp phê duyệt theo chính sách cấp cao |

Các ngưỡng trên chỉ là giả định đào tạo. Ngân hàng phải áp dụng ma trận thẩm quyền thực tế, loại tài khoản, loại điều chỉnh và mức rủi ro. Không chia nhỏ hồ sơ để né cấp phê duyệt.

### 11.3. Quy tắc quyền

- Người lập chỉ được đề nghị loại điều chỉnh trong phạm vi được giao.
- Người thẩm định không được tự sửa bằng chứng nguồn.
- Người phê duyệt chỉ được duyệt trong hạn mức và phạm vi ủy quyền.
- Người thực hiện chỉ ghi sổ đúng quyết định.
- Người đối soát xác nhận kết quả độc lập với người thực hiện khi chính sách yêu cầu.
- Thay đổi tài khoản Nợ/Có, số tiền hoặc ngày giá trị sau phê duyệt phải quay lại bước duyệt.
- Thu hồi quyết định phải lưu người thực hiện, lý do và thời điểm.

## 12. Nhật ký kiểm toán

### 12.1. Sự kiện cần ghi

| Sự kiện | Dữ liệu phải lưu |
|---|---|
| Tạo hồ sơ | Người lập, thời điểm, mã hồ sơ, dữ liệu ban đầu |
| Sửa hồ sơ | Trường trước/sau, người sửa, lý do |
| Thêm bằng chứng | Mã chứng từ, nguồn, thời điểm, người tải lên |
| Gửi thẩm định | Người gửi, thời điểm, phiên bản hồ sơ |
| Yêu cầu bổ sung | Nội dung thiếu, người yêu cầu, hạn bổ sung |
| Phê duyệt/từ chối | Người quyết định, vai trò, kết quả, lý do, phạm vi |
| Thực hiện bút toán | Mã bút toán, tài khoản, số tiền, ngày giá trị |
| Thất bại khi ghi sổ | Mã lỗi, thời điểm, trạng thái trước/sau |
| Đối soát | Người xác nhận, nguồn đối chiếu, kết quả |
| Đóng hồ sơ | Người đóng, điều kiện đóng, thời điểm |

### 12.2. Tính toàn vẹn của audit trail

Nhật ký phải:

- Có định danh người dùng hoặc quy trình hệ thống.
- Có dấu thời gian đủ chính xác và đồng bộ.
- Ghi được giá trị trước và sau đối với trường thay đổi.
- Liên kết được phiên bản hồ sơ và quyết định.
- Không cho người dùng nghiệp vụ tùy tiện xóa hoặc sửa lịch sử.
- Có cơ chế kiểm soát truy cập và lưu trữ theo thời hạn.
- Cho phép truy xuất khi kiểm toán hoặc tra soát.

Nếu cần sửa một dữ liệu đã lưu, phải tạo sự kiện sửa mới, ghi lý do và giữ giá trị trước đó. Không ghi đè lịch sử để che thay đổi.

### 12.3. Bằng chứng và phiên bản

Mỗi tài liệu đính kèm cần:

- Mã bằng chứng.
- Tên/loại chứng từ.
- Nguồn tạo và người cung cấp.
- Thời điểm nhận và thời điểm có hiệu lực.
- Phiên bản hoặc mã kiểm tra tính toàn vẹn nếu áp dụng.
- Quan hệ với giao dịch, bút toán, hồ sơ và quyết định.

Nếu sao kê được thay thế bằng bản cập nhật, giữ cả phiên bản cũ và mới; chỉ rõ phiên bản được dùng để ra quyết định.

### 12.4. Truy vết hai chiều

Kiểm toán viên phải có thể:

- Từ giao dịch gốc đi đến tất cả hồ sơ đề nghị, quyết định và bút toán điều chỉnh.
- Từ bút toán điều chỉnh quay về hồ sơ, quyết định, bằng chứng và bút toán gốc.
- Từ một quyết định xem được các bút toán đã thực hiện, phần chưa thực hiện và lý do.
- Từ một hồ sơ bị từ chối xem được lý do và trạng thái tài chính không đổi.

## 13. Trạng thái hồ sơ và quyết định

### 13.1. Vòng đời hồ sơ

| Trạng thái | Ý nghĩa |
|---|---|
| Nháp | Maker đang lập, chưa gửi |
| Đã gửi | Hồ sơ được chuyển thẩm định |
| Đang thẩm định | Reviewer kiểm tra |
| Chờ bổ sung | Thiếu bằng chứng/dữ liệu |
| Đủ điều kiện trình duyệt | Đã qua thẩm định |
| Đã chấp thuận | Approver cho phép theo phạm vi |
| Đã từ chối | Không cho phép điều chỉnh |
| Đang thực hiện | Executor đang ghi bút toán |
| Thực hiện một phần | Một phần quyết định đã được ghi sổ |
| Đã thực hiện | Bút toán được ghi sổ thành công |
| Chờ đối soát | Chờ xác nhận số dư/sao kê |
| Đã đối soát | Kết quả khớp |
| Đã đóng | Hoàn tất và lưu trữ |
| Đã hủy | Hồ sơ được hủy theo thẩm quyền trước khi thực hiện |

### 13.2. Trạng thái quyết định

Quyết định có trạng thái riêng:

- Chờ phê duyệt.
- Được chấp thuận.
- Bị từ chối.
- Hết hiệu lực.
- Bị thu hồi.
- Đã sử dụng hết phạm vi.
- Được thực hiện một phần.

Hồ sơ có thể đã được chấp thuận nhưng bút toán chưa ghi sổ. Không hiển thị hồ sơ là “đã thực hiện” chỉ vì approver đã bấm duyệt.

### 13.3. Điều kiện đóng hồ sơ

Chỉ đóng khi:

- Quyết định hợp lệ và đã được thực hiện hoặc từ chối cuối cùng.
- Bút toán thực tế khớp phạm vi được duyệt.
- Số dư khách hàng và tài khoản GL đã được kiểm tra.
- Hạn mức, khoản giữ, phí/lãi được cập nhật đúng.
- Sao kê đối tác hoặc báo cáo clearing đã khớp, hoặc khoản tồn được chuyển sang hồ sơ theo dõi riêng có người chịu trách nhiệm.
- Bằng chứng, nhật ký và thông báo cần thiết đã được lưu.

## 14. Ngoại lệ trong quá trình điều chỉnh

| Tình huống | Cách xử lý | Kiểm soát |
|---|---|---|
| Hồ sơ thiếu sao kê | Trả bổ sung hoặc chờ xác minh | Không phê duyệt khi chưa đủ căn cứ |
| Bằng chứng mâu thuẫn | Yêu cầu đối chiếu nguồn gốc | Không chọn dữ liệu thuận tiện |
| Người lập cũng là người duyệt | Chuyển người duyệt độc lập | Bảo đảm maker-checker |
| Quyết định quá hạn | Không thực hiện | Lập lại hoặc gia hạn theo quyền |
| Bút toán gốc đã được đảo bởi hồ sơ khác | Dừng thực hiện | Tránh đảo hai lần |
| Số tiền thực tế khác quyết định | Trả lại để phê duyệt lại | Không tự sửa số tiền |
| Tài khoản đối ứng đã đổi | Dừng và trình duyệt lại | Quyết định phải nêu đúng tài khoản |
| Giao dịch đã quyết toán hai lần ngoài ngân hàng | Chuyển xử lý thu hồi/đòi tiền | Không giả định chỉ là lỗi GL |
| Giao dịch bị trả về trong lúc chờ duyệt | Đánh giá lại bản chất và số tiền | Không vừa hoàn vừa đảo trùng |
| Bút toán thực hiện thất bại | Giữ hồ sơ ở trạng thái lỗi/chờ | Không đánh dấu đã thực hiện |
| Bút toán đã thành công nhưng phản hồi timeout | Tra cứu mã bút toán | Không thực hiện lần hai |
| Quyết định bị thu hồi sau thực hiện | Mở hồ sơ xử lý tiếp theo | Không xóa bút toán đã ghi |
| Sai ngày giá trị | Đánh giá kỳ và ảnh hưởng lãi | Phê duyệt riêng nội dung ngày |
| Điều chỉnh làm vượt hạn mức | Chuyển cấp thẩm quyền | Không chia nhỏ hồ sơ |
| Khách yêu cầu hoàn tiền nhưng chưa có tiền hoàn | Tra soát trạng thái thanh toán | Không ghi Có dựa trên yêu cầu đơn thuần |
| Nghi ngờ lạm quyền | Bảo toàn nhật ký, chuyển kiểm soát | Hạn chế quyền theo quy trình |

## 15. Đối soát sau điều chỉnh

### 15.1. Kiểm tra bút toán

Sau khi thực hiện, đối chiếu:

- Bút toán điều chỉnh tham chiếu đúng bút toán bị đảo.
- Số tiền và đồng tiền bằng quyết định.
- Tài khoản Nợ/Có đúng nội dung được duyệt.
- Tổng Nợ bằng tổng Có.
- Ngày hạch toán/ngày giá trị đúng phạm vi.
- Không có bút toán điều chỉnh trùng cho cùng quyết định.

### 15.2. Kiểm tra số dư khách hàng

Với ca mẫu:

\[
\text{Số dư đúng}=90.000.000-12.000.000=78.000.000
\]

\[
\text{Số dư khả dụng}=78.000.000-5.000.000=73.000.000
\]

Kiểm tra sao kê khách hàng phải thể hiện:

- Một giao dịch chuyển tiền hợp lệ 12 triệu.
- Một dòng điều chỉnh Có 12 triệu tham chiếu bản ghi trùng.
- Không xóa dòng ghi Nợ gốc.
- Số dư cuối đúng 78 triệu và khả dụng 73 triệu.

### 15.3. Kiểm tra phải trả clearing

Trước điều chỉnh, hai bút toán ghi tăng phải trả 24 triệu nhưng hệ thống thanh toán chỉ quyết toán 12 triệu. Sau khi đảo bản ghi trùng:

- Phải trả clearing còn 12 triệu.
- Bút toán quyết toán Nợ phải trả/Có tài khoản thanh toán 12 triệu.
- Phải trả clearing về 0.
- Tài khoản thanh toán giảm đúng 12 triệu theo sao kê.

Không được để dư Có 12 triệu trên phải trả sau khi đã quyết toán, cũng không được ghi Có tài khoản thanh toán hai lần.

### 15.4. Kiểm tra hạn mức

Hạn mức ngày:

- Đã dùng trước giao dịch: 10 triệu.
- Giao dịch gốc hợp lệ: 12 triệu.
- Bản ghi trùng: không được tính thêm.
- Đã dùng sau điều chỉnh: 22 triệu.
- Hạn mức còn lại: 28 triệu.

Hạn mức phải được tính theo chỉ thị nghiệp vụ hợp lệ và quy tắc sản phẩm, không tính theo số bút toán kế toán phát sinh.

### 15.5. Kiểm tra liên kết audit trail

Từ mã ADJ-JRN-20270626-031 phải truy ngược được:

- ADJ-AP-20270626-017.
- DEC-AP-20270626-008.
- JRN-AP-2506-092.
- TRF-AP-20270625-009.
- CLX-2506-7781.
- EVD-001 đến EVD-007.
- Người lập, thẩm định, phê duyệt, thực hiện và đối soát.

## 16. Tải cao và kiểm soát điều chỉnh

Cuối ngày hoặc trong đợt xử lý hàng loạt, nhiều hồ sơ có thể cùng đề nghị điều chỉnh trên một tài khoản hoặc cùng một bút toán. Yêu cầu nghiệp vụ:

- Một bút toán gốc không được đảo hai lần bởi hai hồ sơ khác nhau.
- Một quyết định không được thực hiện lặp khi phản hồi ghi sổ bị timeout.
- Hai hồ sơ độc lập trên cùng tài khoản phải được đánh giá số dư và hạn mức theo thứ tự hiệu lực.
- Maker-checker phải được giữ nguyên khi xử lý theo lô.
- Quyết định và bút toán phải liên kết được theo mã duy nhất.
- Số dư khách hàng và GL phải nhất quán sau mỗi lần ghi sổ thành công.
- Giao dịch chưa rõ kết quả không được tự động chuyển thành điều chỉnh hoàn tiền.
- Các hồ sơ vượt SLA phải có tuổi tồn, chủ xử lý và cấp escalations.

Có thể đặt mục tiêu tham chiếu p95 dưới 2 giây cho tra cứu trạng thái một hồ sơ/quyết định và p99 dưới 5 giây cho truy vấn đầy đủ audit trail. Sau khi bút toán được ghi sổ thành công, số dư liên quan nên phản ánh trên kênh trong vòng 5 giây theo SLA giả định. Đây là mục tiêu kiểm thử, không phải chuẩn chung cho mọi ngân hàng.

Nếu phản hồi ghi sổ không rõ, người thực hiện phải tra cứu mã bút toán/định danh quyết định trước khi gửi lại. Không tạo bút toán mới để thử lại khi bút toán trước có thể đã ghi sổ. Nếu số dư đã thay đổi bởi giao dịch khác trong lúc hồ sơ chờ duyệt, phải tính lại điều kiện và xác minh quyết định còn phù hợp trước khi thực hiện.

## 17. Tình huống thực hành

### 17.1. Đề bài

Dựa trên hồ sơ CUS-AP-081:

1. Số dư kế toán đầu tình huống là 90.000.000 VND.
2. Khoản giữ khác là 5.000.000 VND; số dư khả dụng 85.000.000 VND.
3. Hạn mức chuyển tiền ngày là 50.000.000 VND; đã dùng 10.000.000 VND.
4. Khách xác nhận một lệnh chuyển 12.000.000 VND, mã TRF-AP-20270625-009.
5. Core Banking ghi hai bút toán JRN-AP-2506-091 và JRN-AP-2506-092 cùng ghi Nợ 12 triệu.
6. CLEARING-X chỉ quyết toán 12 triệu một lần với mã CLX-2506-7781.
7. BANK-B xác nhận người thụ hưởng nhận 12 triệu một lần.
8. Hồ sơ ADJ-AP-20270626-017 đề nghị đảo JRN-AP-2506-092.

Yêu cầu:

- Xác định bút toán nào hợp lệ và bút toán nào bị ghi trùng.
- Tính số dư kế toán, khả dụng và hạn mức trước/sau điều chỉnh.
- Nêu bằng chứng cần có trong hồ sơ.
- Xác định ai được lập, thẩm định, phê duyệt và thực hiện.
- Lập bút toán đảo và xác định số dư phải trả clearing sau điều chỉnh.
- Phân biệt với trường hợp khách thực sự tạo hai lệnh 12 triệu có mã và xác nhận riêng.
- Nêu cách xử lý nếu phản hồi ghi sổ bị timeout sau khi bút toán có thể đã thành công.

### 17.2. Hướng dẫn tự đối chiếu

Một lệnh hợp lệ:

- Số dư kế toán đúng: 90 - 12 = 78 triệu.
- Số dư khả dụng đúng: 78 - 5 = 73 triệu.
- Hạn mức đã dùng đúng: 10 + 12 = 22 triệu.
- Hạn mức còn lại đúng: 50 - 22 = 28 triệu.

Hai bút toán ghi Nợ làm số dư thực tế còn 66 triệu, khả dụng 61 triệu, hạn mức đã dùng 34 triệu. Chênh lệch do bản ghi trùng là 12 triệu.

Bút toán đảo JRN-AP-2506-092:

- Nợ phải trả clearing 12 triệu.
- Có tiền gửi khách hàng 12 triệu.

Sau đảo:

- Số dư kế toán 78 triệu.
- Số dư khả dụng 73 triệu.
- Phải trả clearing còn 12 triệu, đúng với một lần thanh toán.
- Sau bút toán quyết toán, phải trả clearing về 0.

Nếu có hai mã chỉ thị riêng, hai lần xác nhận và hai mã thanh toán, đó có thể là hai giao dịch hợp lệ; không đảo chỉ vì cùng số tiền.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| REQ-01 | Tạo hồ sơ đề nghị điều chỉnh | Có mã hồ sơ duy nhất |
| REQ-02 | Hồ sơ tham chiếu giao dịch gốc | Truy xuất đúng khách hàng, tài khoản và chỉ thị |
| REQ-03 | Hồ sơ đề nghị đảo một bút toán | Chỉ rõ mã bút toán bị đảo |
| REQ-04 | Hồ sơ có bằng chứng | Lưu nguồn, thời điểm và người cung cấp |
| REQ-05 | Hồ sơ nêu ảnh hưởng số dư/hạn mức | Có số dư hiện tại, số dư đúng và chênh lệch |
| REQ-06 | Hồ sơ thiếu bằng chứng quyết toán | Không đủ điều kiện trình duyệt |
| DEC-01 | Hồ sơ đủ điều kiện | Chuyển đúng cấp phê duyệt |
| DEC-02 | Quyết định được chấp thuận | Ghi số tiền, tài khoản, loại điều chỉnh và điều kiện |
| DEC-03 | Quyết định bị từ chối | Lưu lý do, người duyệt và giữ nguyên bút toán |
| DEC-04 | Quyết định hết hiệu lực | Không cho thực hiện |
| DEC-05 | Thay đổi số tiền sau phê duyệt | Yêu cầu phê duyệt lại |
| AUTH-01 | Maker gửi hồ sơ | Không tự phê duyệt nếu maker-checker bắt buộc |
| AUTH-02 | Approver vượt hạn mức | Không cho phép duyệt |
| AUTH-03 | Executor thực hiện | Chỉ ghi sổ đúng quyết định |
| AUTH-04 | Người đối soát | Xác nhận kết quả theo quyền độc lập |
| POST-01 | Đảo bút toán JRN-AP-2506-092 | Nợ phải trả clearing/Có tiền gửi khách 12m |
| POST-02 | Bút toán điều chỉnh | Cân Nợ/Có |
| POST-03 | Bút toán gốc hợp lệ | Không bị xóa hoặc sửa |
| POST-04 | Bút toán bị đảo | Có mã đảo riêng và tham chiếu bản gốc |
| BAL-01 | Số dư đầu 90m, một giao dịch 12m | Số dư đúng 78m |
| BAL-02 | Khoản giữ 5m | Số dư khả dụng đúng 73m |
| BAL-03 | Hai lần ghi Nợ 12m | Số dư sai 66m, khả dụng 61m |
| BAL-04 | Đảo bút toán trùng 12m | Số dư kế toán 78m, khả dụng 73m |
| LIM-01 | Hạn mức 50m, đã dùng 10m, một lệnh 12m | Đã dùng 22m, còn 28m |
| LIM-02 | Có bút toán trùng | Không tính trùng 12m vào hạn mức |
| LIM-03 | Sau điều chỉnh | Hạn mức còn 28m |
| GL-01 | Hai bút toán ghi tăng phải trả 24m, clearing settle 12m | Nhận diện dư phải trả 12m do duplicate |
| GL-02 | Đảo bản ghi trùng | Phải trả clearing còn 12m |
| GL-03 | Quyết toán một lần 12m | Phải trả clearing về 0 |
| GL-04 | Thanh toán ngoài thực tế hai lần | Chuyển sang xử lý khoản phải thu/thu hồi, không dùng kịch bản posting duplicate |
| IDEM-01 | Retry cùng business transaction ID | Không tạo hiệu lực tài chính mới |
| IDEM-02 | Hai chỉ thị khác mã, xác nhận riêng | Có thể ghi Nợ hai lần nếu hợp lệ |
| IDEM-03 | Cùng số tiền/người nhận nhưng hai mã riêng | Không tự kết luận trùng |
| IDEM-04 | Timeout sau khi ghi bút toán | Tra cứu mã bút toán trước khi gửi lại |
| AUD-01 | Sửa hồ sơ | Lưu giá trị trước/sau, người sửa và lý do |
| AUD-02 | Phê duyệt | Lưu người duyệt, vai trò, thời điểm và phạm vi |
| AUD-03 | Thực hiện bút toán | Liên kết hồ sơ, quyết định, giao dịch gốc và voucher |
| AUD-04 | Đính kèm chứng từ mới | Lưu nguồn và phiên bản |
| AUD-05 | Nhật ký kiểm toán | Không cho người dùng nghiệp vụ xóa/sửa lịch sử |
| AUD-06 | Truy vết từ bút toán điều chỉnh | Tìm được toàn bộ hồ sơ và bằng chứng |
| AUD-07 | Truy vết từ giao dịch gốc | Tìm được tất cả đề nghị, quyết định và điều chỉnh |
| REC-01 | Đối chiếu sau điều chỉnh | Số dư khách hàng khớp số dư đúng |
| REC-02 | Đối chiếu GL phải trả | Khớp một lần quyết toán thực tế |
| REC-03 | Đóng hồ sơ | Có kết quả đối soát và bằng chứng |
| REC-04 | Hồ sơ bị từ chối | Không phát sinh bút toán |
| REC-05 | Quyết định chấp thuận nhưng chưa ghi sổ | Trạng thái chưa phải đã thực hiện |
| PERF-01 | Nhiều hồ sơ cùng tham chiếu một voucher | Không đảo một voucher hai lần |
| PERF-02 | Retry thực hiện sau timeout | Không tạo bút toán lặp |
| PERF-03 | Tra cứu trạng thái hồ sơ/quyết định | Đạt SLA p95/p99 đã thống nhất |
| PERF-04 | Số dư thay đổi trong lúc chờ duyệt | Kiểm tra lại điều kiện trước khi thực hiện |

## 19. Kết luận mẫu hồ sơ

Hồ sơ ADJ-AP-20270626-017 đề nghị đảo bút toán JRN-AP-2506-092 của giao dịch TRF-AP-20270625-009. Chỉ thị gốc 12 triệu đã được khách xác nhận một lần, CLEARING-X quyết toán một lần và BANK-B xác nhận người thụ hưởng nhận một lần. Hai bút toán JRN-AP-2506-091 và JRN-AP-2506-092 cùng ghi Nợ khách hàng là sai lệch ghi sổ trùng; JRN-AP-2506-091 được giữ lại.

Sau khi thẩm định chứng từ, DEC-AP-20270626-008 chấp thuận đảo tối đa 12 triệu đối với đúng JRN-AP-2506-092. Bút toán ADJ-JRN-20270626-031 ghi Nợ phải trả clearing 12 triệu và ghi Có tiền gửi khách hàng 12 triệu. Số dư kế toán khách hàng tăng từ 66 triệu lên 78 triệu, số dư khả dụng tăng từ 61 triệu lên 73 triệu, hạn mức đã dùng giảm về 22 triệu và hạn mức còn lại tăng lên 28 triệu. Phải trả clearing còn 12 triệu, tương ứng một lần thanh toán thực tế; sau bút toán quyết toán, số dư phải trả về 0.

Hồ sơ chỉ được đóng khi bút toán điều chỉnh khớp quyết định, sổ khách hàng và GL đúng số dư, hạn mức được cập nhật, sao kê clearing khớp một lần thanh toán, và audit trail nối được giao dịch gốc, bút toán trùng, hồ sơ, quyết định, bằng chứng, người thực hiện và kết quả đối soát.

Nếu khách thực sự tạo hai chỉ thị 12 triệu có mã riêng, xác nhận riêng và hai kết quả thanh toán riêng, cả hai là giao dịch độc lập và không được đảo chỉ vì cùng tài khoản hoặc người thụ hưởng. Quyết định điều chỉnh phải dựa trên bản chất dòng tiền và bằng chứng, không dựa riêng vào sự giống nhau của số tiền.

## 20. Những điểm cần nhớ

- Hồ sơ đề nghị, quyết định phê duyệt và bút toán thực hiện là ba đối tượng khác nhau.
- Đề nghị chưa phải quyết định; quyết định chưa phải hiệu lực tài chính.
- Mỗi điều chỉnh phải tham chiếu giao dịch gốc và bút toán bị ảnh hưởng.
- Reversal, adjustment, refund và reclassification có bản chất khác nhau.
- Không xóa hoặc ghi đè bút toán gốc; tạo bút toán mới có liên kết.
- Phải kiểm tra tiền thực tế đã đi một lần hay nhiều lần trước khi chọn tài khoản đối ứng.
- Một lệnh bị gửi lại không tạo giao dịch mới; hai chỉ thị độc lập có thể cùng trừ tiền nếu đủ điều kiện.
- Hạn mức phản ánh giao dịch hợp lệ, không phản ánh số lượng bút toán.
- Maker-checker và ma trận thẩm quyền phải được kiểm tra trước khi thực hiện.
- Audit trail phải ghi ai, làm gì, khi nào, vì sao và kết quả.
- Bút toán điều chỉnh phải cân Nợ/Có và nằm trong phạm vi được duyệt.
- Timeout sau ghi sổ phải tra cứu mã bút toán trước khi retry.
- Đối soát sau điều chỉnh phải kiểm tra số dư khách hàng, GL, tài khoản thanh toán, hạn mức và sao kê đối tác.
- Chỉ đóng hồ sơ khi có bằng chứng về kết quả thực tế và liên kết truy vết đầy đủ.
