# Thực hành rà soát hồ sơ sửa sai có nhiều lần đảo và ghi lại

Một giao dịch ngân hàng đã ghi sổ sai có thể phải trải qua nhiều vòng sửa: phát hiện sai, đảo bút toán cũ, ghi lại theo dữ liệu đã sửa, tiếp tục phát hiện sai sót mới, đảo lần ghi lại trước và ghi lại lần cuối. Khi rà soát hồ sơ như vậy, người đối soát phải chứng minh được từng lần ghi Nợ/Có có căn cứ, mỗi bút toán đảo triệt tiêu đúng bút toán gốc, mỗi lần ghi lại gắn với phiên bản chỉ thị hợp lệ và số dư cuối cùng phản ánh đúng ý định giao dịch.

Không được chỉ nhìn bút toán cuối cùng rồi kết luận hồ sơ đã đúng. Cần giữ toàn bộ lịch sử để trả lời: giao dịch ban đầu sai ở đâu; ai phát hiện; ai cho phép sửa; mỗi lần đảo đã đảo đúng số tiền, đồng tiền, tài khoản và ngày giá trị chưa; các lần ghi lại có trùng lặp không; số dư khách hàng đã biến động qua từng bước thế nào; và kết quả cuối có khớp với chỉ thị được phê duyệt hay không.

Bài thực hành sử dụng một chuyển khoản nội bộ giữa hai tài khoản cùng ngân hàng để tập trung vào chuỗi bút toán. Trường hợp thanh toán liên ngân hàng đã settlement được phân tích riêng vì đảo bút toán trong sổ ngân hàng không tự động thu hồi được tiền đã chuyển ra ngoài.

## 1. Phạm vi và mục tiêu rà soát

Hồ sơ sửa sai có nhiều lần đảo và ghi lại phải được rà soát trên bốn lớp liên quan:

1. **Chỉ thị nghiệp vụ:** khách hàng yêu cầu giao dịch gì, dữ liệu nào là đúng, phiên bản nào được xác nhận và phê duyệt.
2. **Lịch sử ghi sổ:** bút toán ban đầu, các bút toán đảo, các lần ghi lại, các điều chỉnh liên quan và thứ tự phát sinh.
3. **Biến động tài khoản:** số dư sổ cái, số dư khả dụng, khoản giữ, hạn mức và ngày giá trị sau từng sự kiện.
4. **Dấu vết kiểm soát:** người tạo, người kiểm tra, người phê duyệt, lý do sửa, chứng cứ, thời điểm và quan hệ giữa các bản ghi.

Kết quả rà soát phải chỉ ra được:

- Bút toán nào là bút toán gốc của giao dịch.
- Bút toán nào đảo hoàn toàn hoặc đảo một phần bút toán nào.
- Bút toán nào là lần ghi lại thứ nhất, thứ hai hoặc lần cuối.
- Vì sao mỗi vòng sửa được thực hiện và ai có thẩm quyền chấp thuận.
- Từng vòng có làm số dư khách hàng thay đổi đúng theo quy tắc không.
- Có bút toán nào bị đảo hai lần, ghi lại hai lần hoặc còn treo không.
- Trạng thái cuối của giao dịch và case sửa sai là gì.
- Các hệ thống liên quan đã đồng bộ và đối soát đến cùng một kết quả chưa.

## 2. Phân biệt các nghiệp vụ sửa sai

Các thao tác dưới đây có mục đích và tác động khác nhau. Không dùng chung một nhãn “sửa giao dịch” cho tất cả.

| Nghiệp vụ | Ý nghĩa | Tác động điển hình |
|---|---|---|
| Cancel instruction | Hủy chỉ thị trước khi giao dịch tạo nghĩa vụ không thể hủy | Đóng lệnh; giải phóng reservation nếu có; chưa chắc cần journal đảo |
| Reverse journal | Ghi bút toán đối ứng để triệt tiêu toàn bộ hoặc một phần bút toán đã posted | Tạo journal mới tham chiếu journal gốc; không xóa dòng cũ |
| Repost | Ghi nhận lại giao dịch theo dữ liệu đã được xác minh/phê duyệt | Tạo journal mới, liên kết với case sửa sai và phiên bản chỉ thị phù hợp |
| Adjustment | Ghi bút toán điều chỉnh phần sai lệch theo chính sách | Có thể không đảo toàn bộ journal; phải nêu rõ thành phần được điều chỉnh |
| Refund/return | Ghi nhận tiền hoàn hoặc tiền bị trả lại từ đối tác | Là sự kiện dòng tiền riêng, có reference của payment gốc |
| Reclassification | Chuyển số dư giữa các tài khoản kế toán khi bản chất giao dịch vẫn đúng nhưng phân loại GL sai | Ghi bút toán phân loại lại; không mặc nhiên thay đổi số dư khách hàng |
| Back-value correction | Sửa ngày giá trị theo quy trình được phép | Có thể ảnh hưởng lãi, phí, hạn mức và kỳ báo cáo; cần lưu ngày cũ/mới |
| Data correction | Sửa thông tin mô tả/hồ sơ không làm thay đổi nghĩa vụ tiền | Lưu giá trị trước/sau và người sửa; không tự tạo journal tài chính |

### 2.1. Đảo không phải xóa

Journal đã posted là một phần của lịch sử kế toán. Khi sai, ngân hàng tạo journal đảo có reference đến dòng gốc. Bút toán gốc vẫn phải truy xuất được trên sổ, báo cáo kiểm toán và hồ sơ khách hàng. Không xóa dòng gốc, ghi đè số tiền hoặc đổi tài khoản trên lịch sử để làm cho dữ liệu nhìn giống như chưa từng xảy ra.

### 2.2. Đảo không đồng nghĩa hủy thanh toán bên ngoài

Nếu giao dịch chỉ là chuyển khoản nội bộ và chưa phát sinh thanh toán ngoài ngân hàng, bút toán đảo có thể khôi phục nghĩa vụ giữa các tài khoản nội bộ theo quy trình. Nếu payment đã gửi qua clearing và settlement, journal đảo trong core banking không tự động kéo tiền về từ ngân hàng nhận. Khi đó phải có quy trình recall/return/claim riêng và đối soát dòng tiền thực tế.

### 2.3. Repost phải dựa trên dữ liệu được xác nhận

Repost không phải thao tác “thử lại” tùy ý. Trước khi ghi lại, phải xác định dữ liệu đích, số tiền, đồng tiền, phí, ngày giá trị, tài khoản nguồn và trạng thái bút toán/payment cũ. Nếu nội dung chỉ thị thay đổi ở trường trọng yếu, cần version mới và phê duyệt phù hợp.

### 2.4. Điều chỉnh hay đảo và ghi lại?

Chọn cách xử lý theo bản chất lỗi và chính sách kế toán:

- Sai toàn bộ tài khoản đối ứng hoặc sai số tiền chính: thường cần đảo và ghi lại giao dịch đúng.
- Sai một thành phần phí có thể điều chỉnh riêng nếu chính sách cho phép và không làm sai lịch sử principal.
- Sai phân loại GL nhưng số dư khách hàng và nghĩa vụ thanh toán vẫn đúng: có thể cần reclassification.
- Sai ngày giá trị: tùy kỳ đã mở/đóng và chính sách, có thể điều chỉnh ngày hoặc đảo/ghi lại; không mặc định luôn phải đảo toàn bộ.
- Payment đã settlement sai người nhận: phải xử lý thu hồi/claim bên ngoài, không chỉ repost vào người nhận đúng.

## 3. Bộ hồ sơ cần có trước khi rà soát

Không bắt đầu bằng cách cộng các journal rời rạc. Trước hết lập bộ hồ sơ liên kết được chỉ thị, phiên bản, phê duyệt, tài khoản, bút toán và các lần sửa.

| Thành phần hồ sơ | Trường cần có | Mục đích |
|---|---|---|
| Original instruction | Instruction ID, customer, source account, destination account, amount, currency, value date, purpose | Xác định ý định giao dịch ban đầu |
| Instruction version history | Version, trường thay đổi, before/after, người sửa, thời điểm, lý do | Xác định nội dung nào được phép thực hiện |
| Approval evidence | Approval ID, maker, checker, approver, role, limit, version, timestamp | Chứng minh đúng thẩm quyền |
| Posting journal | Journal ID, line ID, debit/credit, account, amount, currency, posting/value date | Xác định tác động sổ cái |
| Reversal journal | Reversal ID, original journal/line ID, amount, reason, approval | Chứng minh bút toán đảo |
| Repost journal | Repost ID, correction case ID, source instruction/version, journal lineage | Chứng minh giao dịch được ghi lại theo dữ liệu đúng |
| Account statement/subledger | Opening/closing balance, debit/credit, available balance, hold | Kiểm tra biến động số dư |
| Event/audit log | Event ID, actor, timestamp, action, source system, correlation ID | Dựng lại trình tự thao tác |
| Reconciliation record | Match result, exception ID, evidence, owner, resolution | Chứng minh các lớp dữ liệu đã được đối soát |
| Customer communication | Notice, acknowledgement, complaint, receipt | Kiểm tra thông tin đã gửi và cam kết với khách hàng |

### 3.1. Mã định danh cần liên kết

Một case sửa sai có thể có một instruction gốc nhưng nhiều journal. Nên duy trì các định danh riêng:

- Correction case ID: mã hồ sơ sửa sai.
- Instruction ID: mã chỉ thị nghiệp vụ ban đầu.
- Instruction version: phiên bản dữ liệu lệnh.
- Original journal ID: bút toán ghi sổ ban đầu.
- Reversal journal ID: mã từng lần đảo.
- Repost journal ID: mã từng lần ghi lại.
- Account transaction ID: mã giao dịch hiển thị trên sổ phụ.
- Approval ID: mã quyết định phê duyệt cho từng hành động.
- Correlation/reference ID: mã liên kết giữa các hệ thống.

Không tái sử dụng journal ID cho lần ghi lại. Mỗi lần ghi sổ hoặc đảo phải có định danh riêng; quan hệ giữa chúng được thể hiện bằng reference.

### 3.2. Chứng cứ tối thiểu cho từng lần sửa

Mỗi vòng sửa phải có lỗi được xác định, dữ liệu đúng đã được xác minh, người đề xuất, người phê duyệt, thời điểm, hành động được cho phép và kết quả sau hành động. Ghi chú chung như “đã xử lý” hoặc “đã sửa theo yêu cầu” không đủ để giải thích một chuỗi nhiều lần đảo.

## 4. Tình huống thực hành: hai vòng đảo và ghi lại

### 4.1. Dữ kiện nghiệp vụ

Khách hàng doanh nghiệp yêu cầu chuyển khoản nội bộ 18.000.000 VND từ tài khoản A sang tài khoản B. Lệnh đã được maker tạo và checker phê duyệt. Không có phí trong tình huống này để tập trung vào principal. Ngày giá trị đúng theo chỉ thị là ngày D.

Thông tin ban đầu:

| Thuộc tính | Giá trị đúng theo chỉ thị |
|---|---|
| Correction case ID | COR-2026-0415-09 |
| Instruction ID | TRF-2026-0415-0087 |
| Instruction version | V1 |
| Tài khoản nguồn | A-001 |
| Tài khoản đích đúng | B-002 |
| Số tiền | 18.000.000 VND |
| Ngày giá trị đúng | D |
| Loại giao dịch | Chuyển khoản nội bộ |
| Phí | 0 VND |
| Trạng thái chỉ thị | Đã xác thực và phê duyệt |

Số dư đầu kỳ trước giao dịch:

| Tài khoản | Số dư đầu kỳ |
|---|---:|
| A-001 | 50.000.000 VND |
| B-002 | 20.000.000 VND |
| C-003 | 10.000.000 VND |

Tài khoản C-003 không phải người thụ hưởng trong chỉ thị. Đây là tài khoản bị ghi Có nhầm ở lần posting đầu tiên.

Giả định tài khoản C-003 chưa sử dụng khoản ghi Có nhầm và ngân hàng có thể đảo toàn bộ J-001 theo thẩm quyền. Nếu tiền đã được sử dụng/chuyển đi, phải chuyển sang nhánh xử lý thu hồi một phần ở mục 13; không được áp dụng máy móc reversal toàn bộ.

### 4.2. Chuỗi sự kiện

| Thứ tự | Sự kiện | Nội dung |
|---:|---|---|
| 1 | Posting J-001 | Ghi Nợ A-001 18 triệu, ghi Có nhầm C-003 18 triệu |
| 2 | Phát hiện lỗi thứ nhất | Đối chiếu beneficiary trên instruction với account trên journal; phát hiện ghi Có sai tài khoản |
| 3 | Reversal R-001 | Đảo toàn bộ J-001, khôi phục A-001 và C-003 |
| 4 | Repost J-002 | Ghi Nợ A-001 và Có đúng B-002 18 triệu nhưng dùng sai value date D+1 |
| 5 | Phát hiện lỗi thứ hai | Ngày giá trị trên journal không khớp instruction V1 và chính sách ngày hiệu lực |
| 6 | Reversal R-002 | Đảo toàn bộ J-002 theo quy trình do ngày giá trị đã khóa sau posting |
| 7 | Repost J-003 | Ghi lại đúng A-001, B-002, 18 triệu và value date D |
| 8 | Đối soát cuối | Xác nhận hai lần đảo triệt tiêu hai lần posting trước; chỉ J-003 còn tác động ròng |

Giả định trong bài: ngày giá trị đã khóa sau khi journal posted và chính sách yêu cầu đảo/ghi lại để sửa ngày. Nếu ngân hàng có cơ chế điều chỉnh ngày giá trị trong kỳ mở, phải áp dụng đúng quy trình đó thay vì mặc định đảo toàn bộ.

### 4.3. Dòng bút toán theo từng lần

**Lần posting đầu J-001 – sai tài khoản đích**

| Journal | Tài khoản | Nợ (VND) | Có (VND) | Ghi chú |
|---|---|---:|---:|---|
| J-001 | Tiền gửi khách hàng A-001 | 18.000.000 | | Ghi Nợ nguồn |
| J-001 | Tiền gửi khách hàng C-003 | | 18.000.000 | Sai beneficiary |
| | **Tổng** | **18.000.000** | **18.000.000** | Journal cân bằng |

**Đảo lần thứ nhất R-001 – triệt tiêu J-001**

| Journal | Tài khoản | Nợ (VND) | Có (VND) | Ghi chú |
|---|---|---:|---:|---|
| R-001 | Tiền gửi khách hàng C-003 | 18.000.000 | | Đảo phần ghi Có nhầm |
| R-001 | Tiền gửi khách hàng A-001 | | 18.000.000 | Hoàn lại số tiền nguồn |
| | **Tổng** | **18.000.000** | **18.000.000** | Reversal of J-001 |

Sau R-001, tác động ròng của J-001 và R-001 bằng 0. Số dư A-001 và C-003 trở về số dư trước giao dịch.

**Lần ghi lại J-002 – đúng tài khoản nhưng sai ngày giá trị**

| Journal | Tài khoản | Nợ (VND) | Có (VND) | Ghi chú |
|---|---|---:|---:|---|
| J-002 | Tiền gửi khách hàng A-001 | 18.000.000 | | Ghi Nợ nguồn |
| J-002 | Tiền gửi khách hàng B-002 | | 18.000.000 | Đúng beneficiary, sai value date D+1 |
| | **Tổng** | **18.000.000** | **18.000.000** | Journal cân bằng |

J-002 cân bằng về Nợ/Có và đúng tài khoản, nhưng vẫn sai nghiệp vụ vì ngày giá trị là D+1 thay vì D. Cân bằng kế toán không đủ để kết luận giao dịch đúng.

**Đảo lần thứ hai R-002 – triệt tiêu J-002**

| Journal | Tài khoản | Nợ (VND) | Có (VND) | Ghi chú |
|---|---|---:|---:|---|
| R-002 | Tiền gửi khách hàng B-002 | 18.000.000 | | Đảo phần ghi Có của J-002 |
| R-002 | Tiền gửi khách hàng A-001 | | 18.000.000 | Hoàn lại số tiền nguồn |
| | **Tổng** | **18.000.000** | **18.000.000** | Reversal of J-002 |

Sau R-002, tác động ròng của J-002 và R-002 bằng 0. B-002 trở về số dư trước lần ghi lại; A-001 được khôi phục trước lần ghi lại cuối.

**Lần ghi lại cuối J-003 – đúng tài khoản và ngày giá trị**

| Journal | Tài khoản | Nợ (VND) | Có (VND) | Ghi chú |
|---|---|---:|---:|---|
| J-003 | Tiền gửi khách hàng A-001 | 18.000.000 | | Ghi Nợ nguồn |
| J-003 | Tiền gửi khách hàng B-002 | | 18.000.000 | Đúng beneficiary và value date D |
| | **Tổng** | **18.000.000** | **18.000.000** | Repost cuối |

J-003 là lần ghi sổ hợp lệ cuối cùng theo instruction V1 và hồ sơ sửa sai đã được phê duyệt.

## 5. Rà soát biến động số dư qua từng bước

Người rà soát phải dựng được số dư sau mỗi journal theo thứ tự thời gian. Không chỉ xem số dư cuối vì hai lần sai có thể đã được đảo hết nhưng vẫn để lại một lần ghi lại đúng, hoặc một reversal bị thiếu có thể làm số dư sai.

| Sau sự kiện | A-001 | B-002 | C-003 | Giải thích |
|---|---:|---:|---:|---|
| Đầu kỳ | 50.000.000 | 20.000.000 | 10.000.000 | Số dư trước giao dịch |
| J-001 | 32.000.000 | 20.000.000 | 28.000.000 | Ghi Nợ A, ghi Có nhầm C |
| R-001 | 50.000.000 | 20.000.000 | 10.000.000 | Đảo đúng J-001 |
| J-002 | 32.000.000 | 38.000.000 | 10.000.000 | Ghi đúng B nhưng sai value date |
| R-002 | 50.000.000 | 20.000.000 | 10.000.000 | Đảo đúng J-002 |
| J-003 | 32.000.000 | 38.000.000 | 10.000.000 | Ghi lại cuối cùng đúng |

### 5.1. Kiểm tra tác động ròng

Tổng tác động trên tài khoản nguồn A-001:

- J-001: ghi Nợ 18 triệu.
- R-001: ghi Có 18 triệu.
- J-002: ghi Nợ 18 triệu.
- R-002: ghi Có 18 triệu.
- J-003: ghi Nợ 18 triệu.
- Tác động ròng: ghi Nợ 18 triệu.

Tổng tác động trên B-002: chỉ J-003 còn tác động ròng ghi Có 18 triệu. Tác động J-002 đã bị R-002 triệt tiêu. Tài khoản C-003 không còn tác động ròng vì J-001 đã được R-001 đảo đúng.

### 5.2. Kiểm tra số dư khả dụng

Nếu các bút toán đều đã posted và không có hold khác, số dư khả dụng cuối có thể bằng số dư sổ cái cuối. Nếu ngân hàng dùng reservation trước khi posting, phải đưa reservation vào phép tính riêng. Mỗi lần reversal/repost không được để lại reservation cũ chưa giải phóng hoặc tạo reservation mới trùng với debit đã posted.

### 5.3. Kiểm tra ngày giá trị

J-002 dùng value date D+1, R-002 phải tham chiếu đúng journal đó và xử lý hiệu lực của ngày sai theo chính sách. J-003 phải có value date D nếu đây là ngày được phê duyệt và còn hợp lệ. Nếu kỳ D đã đóng, không tự backdate; cần quy trình điều chỉnh kỳ/ngày giá trị có thẩm quyền và đánh giá ảnh hưởng lãi/phí/báo cáo.

## 6. Cách kiểm tra từng cặp reversal và journal gốc

Một reversal hợp lệ phải đảo đúng phần đã ghi trong journal gốc. Kiểm tra theo từng line, không chỉ so tổng Nợ/Có của cả journal.

| Thuộc tính | Journal gốc | Reversal phải đáp ứng |
|---|---|---|
| Original journal ID | Có ID duy nhất | Lưu chính xác ID được đảo |
| Account | Tài khoản bị ghi Nợ/Có | Đúng tài khoản tương ứng, đảo đúng chiều |
| Amount | Số tiền đã posted | Bằng số tiền đảo; nếu partial phải ghi rõ phần còn lại |
| Currency | Đồng tiền nguyên tệ | Khớp currency; không đổi currency để làm cân |
| Value date | Ngày giá trị gốc | Theo chính sách reversal và kỳ kế toán |
| Posting date | Ngày journal gốc được ghi | Reversal có posting date thực tế của lần đảo |
| Debit/Credit | Chiều ghi sổ gốc | Đảo chiều từng line |
| Reason code | Lý do giao dịch gốc | Reversal reason giải thích vì sao cần triệt tiêu |
| Approval | Phê duyệt giao dịch gốc | Có phê duyệt sửa sai/đảo theo thẩm quyền |
| Reference | Instruction/payment liên quan | Giữ liên kết về instruction và case sửa sai |

### 6.1. Đảo toàn bộ

Nếu journal gốc có hai dòng Nợ/Có 18 triệu, reversal toàn bộ phải có hai dòng đối ứng đúng tài khoản, cùng currency và amount. Tổng tác động của journal gốc cộng reversal bằng 0.

### 6.2. Đảo một phần

Nếu chỉ 5 triệu trong journal 18 triệu sai, chỉ được đảo một phần khi chính sách và bản chất giao dịch cho phép. Hồ sơ phải thể hiện:

- Amount gốc 18 triệu.
- Amount đã đảo 5 triệu.
- Amount còn hiệu lực 13 triệu.
- Lý do phần 5 triệu được điều chỉnh.
- Journal điều chỉnh/ghi lại liên quan.

Không ghi reversal 18 triệu rồi repost 13 triệu nếu nghiệp vụ thực tế là chỉ điều chỉnh 5 triệu, trừ khi quy trình yêu cầu đảo toàn bộ và ghi lại toàn bộ.

### 6.3. Đảo reversal

Nếu chính bút toán reversal bị ghi sai, không xóa reversal. Có thể cần một bút toán đảo reversal hoặc adjustment có phê duyệt để khôi phục trạng thái đúng. Khi đó quan hệ lineage phải cho thấy rõ:

- Journal gốc.
- Reversal thứ nhất.
- Bút toán đảo reversal hoặc điều chỉnh.
- Bút toán sửa cuối cùng.

Không được chỉ đánh dấu reversal sai thành cancelled mà không có bút toán tài chính bù trừ nếu reversal đã posted.

### 6.4. Không đảo quá số dư gốc

Tổng amount đã reversal của một journal/line không được vượt amount đã posted, trừ khi có nghiệp vụ điều chỉnh riêng có căn cứ. Nếu reversal đã thực hiện toàn bộ, yêu cầu đảo tiếp cùng journal phải bị từ chối hoặc chuyển thành xử lý lỗi reversal.

## 7. Kiểm tra quan hệ giữa nhiều lần ghi lại

Nhiều lần repost có thể hợp lệ nếu mỗi lần trước đã được đảo/điều chỉnh đúng và lần cuối có dữ liệu được xác minh. Nhưng nhiều journal cùng mang một instruction ID không có nghĩa tất cả đều là giao dịch tài chính còn hiệu lực.

### 7.1. Lập cây quan hệ

Với case thực hành, cây quan hệ cần thể hiện:

| Journal | Loại | Tham chiếu đến | Trạng thái |
|---|---|---|---|
| J-001 | Original posting | TRF-2026-0415-0087/V1 | Reversed |
| R-001 | Reversal | J-001 | Posted |
| J-002 | Repost attempt 1 | COR-2026-0415-09, TRF-.../V1 | Reversed |
| R-002 | Reversal | J-002 | Posted |
| J-003 | Final repost | COR-2026-0415-09, TRF-.../V1 | Posted/Final |

Tên loại “Original”, “Repost attempt” hoặc “Final repost” có thể được lưu trong correction case hoặc metadata journal. Quan trọng là reference phải rõ và không làm thay đổi ý nghĩa kế toán của từng journal.

### 7.2. Quan hệ không được mơ hồ

Một journal đảo phải chỉ rõ journal/line được đảo. Một repost phải chỉ rõ instruction version và case sửa sai. Nếu một instruction sinh nhiều payment hoặc nhiều installment, phải ghi rõ phần nào được repost và amount còn lại. Không dùng một trường note tự do duy nhất để thay thế quan hệ tham chiếu.

### 7.3. Repost không được dùng lại journal ID

Mỗi lần repost phải có journal ID mới. Reuse ID sẽ làm mất khả năng xác định số lần ghi sổ và có thể khiến hệ thống đối soát coi lần mới là bản cập nhật của lần cũ. Nếu cùng instruction ID được giữ nguyên, journal ID vẫn phải khác nhau.

### 7.4. Chỉ một lần ghi lại được coi là hiệu lực cuối

Trong case minh họa, J-003 là journal hiệu lực cuối. J-001 và J-002 vẫn tồn tại trong lịch sử nhưng bị triệt tiêu bởi R-001 và R-002. Báo cáo số dư phải phản ánh tổng tác động ròng, không cộng tất cả debit/repost như ba giao dịch độc lập.

## 8. Hồ sơ phê duyệt cho từng vòng sửa

Một giao dịch ban đầu có thể đã được phê duyệt đúng, nhưng hành động đảo và ghi lại vẫn cần quyền riêng theo ma trận. Không mặc định phê duyệt giao dịch gốc đồng thời cho phép mọi lần sửa sau đó.

| Hành động | Người đề xuất | Người kiểm tra/phê duyệt | Nội dung phải xác nhận |
|---|---|---|---|
| Mở correction case | Ops/đối soát/khách hàng qua kênh | Người có quyền tiếp nhận case | Transaction, lỗi nghi ngờ, mức độ ảnh hưởng |
| Xác nhận lỗi beneficiary | Reconciliation analyst | Checker/operations supervisor | Instruction đúng và journal sai |
| Đảo J-001 | Maker điều chỉnh | Approver theo hạn mức | Journal gốc, amount, account, reason và tác động |
| Repost J-002 | Maker điều chỉnh | Approver theo quy tắc | Beneficiary đúng, amount, currency, value date |
| Đảo J-002 | Maker điều chỉnh | Approver theo hạn mức | Lý do ngày giá trị sai và reversal mapping |
| Repost J-003 | Maker điều chỉnh | Approver độc lập | Dữ liệu cuối, version, số dư, ngày giá trị và không trùng |
| Đóng case | Reconciliation analyst | Controller/manager | Tác động ròng, chứng cứ, exception và thông báo |

### 8.1. Maker-checker

Người tạo bút toán sửa sai không được tự phê duyệt nếu chính sách yêu cầu độc lập. Người duyệt phải xem được journal gốc, các lần đảo trước, số dư trước/sau, lý do sửa và nội dung lần ghi lại. Không chỉ phê duyệt dòng J-003 mà bỏ qua hai lần đảo trước.

### 8.2. Hạn mức phê duyệt

Hạn mức áp dụng có thể dựa trên amount gốc, amount điều chỉnh, tổng tác động ròng hoặc giá trị rủi ro theo chính sách. Nếu một case có nhiều lần reversal/repost, không được chia nhỏ từng lần để né cấp phê duyệt. Quy tắc phải chỉ rõ cách cộng gộp giá trị trong cùng correction case.

### 8.3. Phê duyệt version

Nếu thay đổi beneficiary hoặc amount, phải có version mới của instruction và approval gắn đúng version. Nếu chỉ sửa value date theo quy trình kế toán, hồ sơ vẫn phải ghi before/after và quyết định có thẩm quyền. Không dùng approval cũ cho dữ liệu mới khi nội dung trọng yếu đã thay đổi.

### 8.4. Quyền tại thời điểm hành động

Kiểm tra quyền của maker/approver tại thời điểm tạo hoặc ký hành động. Nếu user bị thu hồi quyền sau đó, lưu lại snapshot quyền và đánh giá theo chính sách hiệu lực. Nếu phát hiện credential bị compromise, chuyển vụ việc sang rà soát fraud/access và xem xét hold các lệnh liên quan.

## 9. Audit trail phải giữ những gì?

Audit trail phải cho phép dựng lại ai đã làm gì, trên đối tượng nào, vào lúc nào, vì sao và kết quả ra sao. Không chỉ lưu trạng thái cuối hoặc nội dung ghi chú.

| Trường audit | Nội dung |
|---|---|
| Audit event ID | ID duy nhất của sự kiện |
| Correction case ID | Case sửa sai liên quan |
| Instruction ID/version | Chỉ thị và phiên bản liên quan |
| Journal ID/line ID | Bút toán/dòng bút toán được tác động |
| Related/reversal/repost reference | Quan hệ với journal gốc và các lần sửa |
| Actor ID/role | Người thực hiện và vai trò tại thời điểm đó |
| Approver ID/approval ID | Người duyệt và bằng chứng phê duyệt |
| Action | Create, submit, approve, reject, reverse, repost, adjust, reconcile, close |
| Before/after values | Trường thay đổi, giá trị trước và sau |
| Reason code/narrative | Lý do sửa và giải thích |
| Event timestamp/timezone | Thời điểm phát sinh sự kiện |
| Source channel/system | Kênh hoặc hệ thống phát sinh |
| Correlation/reference ID | Mã nối các hệ thống |
| Result/status | Thành công, thất bại, pending, unknown |
| Evidence reference | Hồ sơ, chứng từ, statement, log hoặc xác nhận liên quan |

### 9.1. Ghi sự kiện theo kiểu chỉ bổ sung

Mỗi hành động tạo một event mới. Khi người dùng sửa lý do hoặc bổ sung chứng từ, lưu sự kiện bổ sung; không xóa bản ghi trước. Nếu cần sửa thông tin sai trong audit event, tạo correction event tham chiếu event cũ và nêu rõ lý do.

### 9.2. Lưu cả hành động thất bại

Một lần thử đảo bị từ chối do journal đã được đảo đủ, một lần repost thất bại vì thiếu số dư hoặc một lần phê duyệt bị từ chối cũng là sự kiện cần lưu. Những sự kiện này giải thích vì sao có khoảng trống thời gian hoặc vì sao một hành động không tạo journal.

### 9.3. Đồng bộ timestamp

Các hệ thống có thể ghi timestamp khác nhau. Cần lưu timezone, nguồn thời gian và event sequence/correlation để dựng thứ tự. Không sắp xếp chỉ theo timestamp hiển thị nếu hai sự kiện cùng mili giây hoặc đồng hồ hệ thống lệch.

### 9.4. Phân quyền xem audit

Thông tin audit có thể chứa dữ liệu khách hàng và nhân viên. Chỉ người có nhiệm vụ được truy cập; mọi lần xem/trích xuất nhạy cảm cũng cần được ghi nhận theo chính sách. Không đưa đầy đủ số tài khoản hoặc thông tin xác thực vào ghi chú không được bảo vệ.

## 10. Kiểm tra tính đúng của bút toán đảo và ghi lại

Người rà soát nên thực hiện kiểm tra theo từng lớp thay vì chỉ xem trạng thái case.

### 10.1. Kiểm tra tính cân bằng

Với journal đơn tệ:

\[
\sum Debit = \sum Credit
\]

Mỗi journal gốc, reversal và repost phải cân bằng theo quy tắc kế toán. Tuy nhiên, journal cân bằng không đảm bảo đúng beneficiary, đúng ngày giá trị hoặc đúng thẩm quyền. Cần kiểm tra cả tính cân bằng và tính đúng nghiệp vụ.

### 10.2. Kiểm tra reversal completeness

- Mọi line của journal gốc cần được đảo đúng amount hoặc được ghi rõ phần còn hiệu lực.
- Debit phải được đảo bằng credit tương ứng trên đúng account; credit phải được đảo bằng debit.
- Currency phải khớp.
- Tổng reversal không vượt số đã posted.
- Reversal ID phải tham chiếu đúng journal/line gốc.
- Không có một reversal được dùng để đảo đồng thời nhiều journal không liên quan nếu thiếu phân bổ line-level.

### 10.3. Kiểm tra repost correctness

- Account source và destination khớp instruction đã phê duyệt.
- Amount và currency đúng.
- Value date/posting date đúng chính sách.
- Fee/tax được tách đúng nếu có.
- Journal ID mới và liên kết correction case.
- Không có repost khác còn hiệu lực cho cùng phần nghĩa vụ.
- Số dư khả dụng và hạn mức được kiểm tra lại tại thời điểm thực hiện.

### 10.4. Kiểm tra trạng thái cuối

Case chỉ được đóng khi xác định rõ journal hiệu lực cuối, các journal trước đã được triệt tiêu/điều chỉnh hợp lệ, số dư tài khoản đúng, exception được giải quyết và thông báo cần thiết đã gửi. Trạng thái Reversed của một journal không tự động có nghĩa toàn bộ correction case đã hoàn tất.

## 11. Ngày hạch toán, ngày giá trị và ảnh hưởng kỳ kế toán

Ngày hạch toán và ngày giá trị có ý nghĩa khác nhau. Sai ngày có thể ảnh hưởng lãi tiền gửi, lãi vay, phí, hạn mức ngày, báo cáo và kỳ kế toán.

| Thuộc tính ngày | Câu hỏi cần xác minh |
|---|---|
| Transaction date | Khách hàng thực hiện/ủy quyền giao dịch ngày nào? |
| Posting date | Journal được ghi vào sổ ngày nào? |
| Value date | Số dư được tính hiệu lực từ ngày nào theo sản phẩm? |
| Settlement date | Tiền thực tế chuyển giữa các bên ngày nào? |
| Correction date | Ngày phát hiện/ghi nhận case sửa sai? |
| Reversal posting date | Ngày bút toán đảo được posted? |
| Repost posting date | Ngày ghi lại được posted? |

### 11.1. Sửa trong kỳ đang mở

Nếu kỳ kế toán còn mở, chính sách có thể cho phép reversal/repost với ngày hạch toán hiện tại và value date đúng theo nghiệp vụ. Cần kiểm tra ảnh hưởng lãi và báo cáo; không tự backdate posting date nếu không được phép.

### 11.2. Sửa kỳ đã đóng

Nếu journal gốc thuộc kỳ đã đóng, việc đảo về kỳ cũ có thể bị cấm. Ngân hàng có thể phải ghi điều chỉnh ở kỳ hiện tại, có tham chiếu kỳ gốc và thẩm quyền cao hơn. Báo cáo cần thể hiện sai lệch thuộc kỳ nào và tác động điều chỉnh vào kỳ nào.

### 11.3. Back-value và tính lãi

Nếu ngày giá trị bị sai, tính lại lãi/thu nhập hoặc chi phí liên quan theo quy tắc sản phẩm. Ví dụ tài khoản bị ghi Nợ sớm hơn một ngày có thể làm khách hàng mất lãi một ngày; sửa journal principal nhưng không tính lại lãi sẽ để lại sai lệch. Mọi khoản lãi bù/thu hồi phải có phép tính và phê duyệt.

### 11.4. Ngày nghỉ và cutoff

Ngày giá trị có thể được điều chỉnh theo lịch làm việc của đồng tiền/rail. Kiểm tra lịch holiday, cutoff và quy tắc ngày làm việc trước khi kết luận ngày trên journal sai. Không dùng ngày máy chủ thay thế ngày giá trị đã được quy định.

## 12. Tác động đến số dư, khoản giữ và hạn mức

Mỗi vòng đảo/ghi lại có thể thay đổi số dư khả dụng và hạn mức. Người rà soát phải xác định tác động của journal đã posted, reservation còn hiệu lực và giao dịch đang pending.

### 12.1. Số dư sổ cái

Số dư sổ cái thay đổi khi debit/credit được posted. Với case ví dụ, J-001 làm A giảm 18 triệu và C tăng 18 triệu; R-001 khôi phục hai số dư. J-002 lại làm A giảm và B tăng; R-002 khôi phục; J-003 là tác động cuối.

### 12.2. Số dư khả dụng

Nếu ngân hàng tạo hold trước khi posting, cần theo dõi riêng:

- Ledger balance: số dư đã ghi sổ.
- Active reservation: khoản đang giữ cho lệnh chưa hoàn tất.
- Restricted amount: khoản bị phong tỏa/hạn chế.
- Available balance: số dư được phép sử dụng theo sản phẩm.

Khi lệnh chuyển từ reservation sang posted debit, reservation phải được tiêu thụ/đóng đúng một lần. Reversal của debit không tự động tạo reservation mới; chỉ tạo lại nếu có chỉ thị hợp lệ và chính sách yêu cầu.

### 12.3. Hạn mức giao dịch

Nếu giao dịch ban đầu đã tiêu thụ hạn mức ngày, khi đảo phải xác định chính sách có hoàn lại hạn mức hay không. Nếu repost là cùng nghĩa vụ được sửa, không được tính thành hai lần tiêu thụ hạn mức. Nếu có hai instruction độc lập, mỗi lệnh được tính riêng theo quy tắc.

### 12.4. Phí và lãi

Nếu giao dịch gốc có phí, reversal phải xác định phí có được hoàn không. Nếu phí là khoản thu hợp lệ dù payment bị sửa do lỗi ngân hàng, có thể phải hoàn phí theo chính sách. Nếu ngày giá trị thay đổi, đánh giá lãi phát sinh trên tài khoản nguồn/đích. Không giả định reversal principal tự động đảo mọi fee/interest liên quan.

### 12.5. Tài khoản thứ ba bị ghi Có nhầm

Trong ví dụ, C-003 đã nhận 18 triệu sai. R-001 ghi Nợ lại C-003 để triệt tiêu khoản ghi Có nhầm. Nếu tiền đã được sử dụng và tài khoản không đủ số dư, xử lý thu hồi/âm số dư/phong tỏa phải theo quyền và quy định. Không giả định reversal có thể làm số dư tài khoản thứ ba âm tùy ý.

## 13. Xử lý khi tài khoản đã sử dụng tiền ghi Có nhầm

Đây là ngoại lệ quan trọng. Nếu tài khoản nhận nhầm đã rút/chuyển tiền trước khi ngân hàng phát hiện, không thể chỉ ghi Nợ đảo mà không xét quyền sử dụng tiền và trạng thái tài khoản.

### 13.1. Xác minh số dư còn lại

Kiểm tra số dư hiện tại, các giao dịch sau khoản ghi Có nhầm, khoản giữ và trạng thái phong tỏa. Xác định số tiền còn có thể thu hồi ngay và phần đã được sử dụng/chuyển tiếp.

### 13.2. Phân biệt lỗi ngân hàng và nghĩa vụ của người nhận

Việc ghi Có nhầm có thể tạo nghĩa vụ hoàn trả theo hợp đồng/quy định, nhưng biện pháp thu hồi phải theo quy trình pháp lý và quyền ngân hàng. Không tự ý ghi Nợ vượt quyền hoặc bỏ qua yêu cầu thông báo/đồng ý nếu chính sách bắt buộc.

### 13.3. Nếu thu hồi được một phần

Ví dụ tài khoản C-003 đã sử dụng 5 triệu trong số 18 triệu ghi Có nhầm. Ngân hàng xác nhận chỉ còn 13 triệu có thể thu hồi ngay:

| Thành phần | Số tiền |
|---|---:|
| Ghi Có nhầm ban đầu | 18.000.000 VND |
| Số dư còn có thể thu hồi | 13.000.000 VND |
| Phần đã sử dụng/chuyển đi | 5.000.000 VND |

Không ghi reversal toàn bộ 18 triệu như thể đã thu hồi được tiền nếu thực tế chưa có căn cứ. Có thể cần ghi nhận khoản phải thu/claim cho phần chưa thu hồi và xử lý phần tiền đã về theo bút toán thực tế. Cách hạch toán phụ thuộc chính sách kế toán và kết quả pháp lý.

### 13.4. Không ghi lại vào tài khoản đích đúng trước khi kiểm soát rủi ro

Nếu nguồn tiền của khách hàng chưa được khôi phục hoặc khoản ghi Có nhầm chưa được xử lý, không ghi lại vào B-002 theo cách khiến tổng nghĩa vụ tăng gấp đôi. Xác định rõ ai đang chịu rủi ro thiếu hụt và liệu ngân hàng có thể thực hiện lệnh đúng theo hợp đồng hay cần khách hàng xác nhận lại.

## 14. Trường hợp thanh toán liên ngân hàng đã gửi hoặc settled

Chuỗi journal reversal/repost trong core banking không đủ để sửa một payment đã ra khỏi ngân hàng. Phải nối hồ sơ sửa sai với trạng thái payment, clearing và tiền thực tế.

### 14.1. Payment chưa gửi

Nếu lệnh mới tạo journal/hold nhưng payment chưa được gửi, ngân hàng có thể dừng thực hiện theo quyền, đảo journal và giải phóng reservation. Cần xác minh trạng thái gửi cuối cùng, không chỉ dựa trên trạng thái giao diện.

### 14.2. Payment đã sent nhưng chưa rõ kết quả

Giữ payment reference gốc, chuyển trạng thái cần tra soát và không gửi payment mới bằng ID khác. Tra cứu clearing/đối tác trước khi quyết định reversal hoặc repost. Nếu kết quả UNKNOWN, không giả định tiền chưa đi.

### 14.3. Payment accepted nhưng chưa settled

Kiểm tra rail có hỗ trợ cancel/recall trước settlement không. Nếu có, gửi yêu cầu theo đúng reference và chờ xác nhận. Không coi thao tác hủy nội bộ là bằng chứng payment đã bị hủy tại clearing.

### 14.4. Payment đã settled sai beneficiary

Ngân hàng cần mở recall/claim với ngân hàng nhận và theo dõi tiền thực thu hồi. Repost vào beneficiary đúng là giao dịch mới hoặc bước sửa theo thỏa thuận, cần xác định nguồn tiền và phê duyệt. Không ghi nhận tiền đã thu hồi chỉ vì đã gửi yêu cầu recall.

### 14.5. Payment đã settled đúng số tiền nhưng sai ngày giá trị

Có thể cần điều chỉnh value date, lãi/phí hoặc bút toán theo quy tắc rail/kế toán; không nhất thiết phải gửi payment thứ hai. Repost một payment mới chỉ để sửa ngày có thể gây trả tiền hai lần.

## 15. Phân biệt retry và các lần ghi lại có chủ đích

Nhiều journal trong cùng hồ sơ không tự động là nhiều giao dịch độc lập. Cần phân biệt lần gửi lại kỹ thuật, lần ghi lại sau khi sửa sai và chỉ thị mới do khách hàng tạo.

| Tình huống | Dấu hiệu | Xử lý |
|---|---|---|
| Retry cùng instruction | Cùng instruction ID/idempotency key và payload | Tra cứu trạng thái gốc; không tạo thêm debit/payment |
| Retry cùng payment message | Cùng payment ID/reference, nhiều message attempt | Gắn attempt vào payment gốc; chỉ một payment effect |
| Repost sau reversal | Journal ID mới, cùng correction case, reference đến journal/reversal trước | Được phép nếu dữ liệu đúng và có phê duyệt |
| Repost lần thứ hai | Journal ID mới, lần repost trước đã được đảo/điều chỉnh hoàn tất | Chỉ có một lần repost cuối còn tác động ròng |
| Hai instruction độc lập | Hai instruction ID riêng, hai chỉ thị/approval riêng | Đối soát và hạch toán riêng; có thể cùng trừ một tài khoản |
| Instruction mới thay thế | ID mới, có quan hệ replaces với lệnh cũ đã hủy cuối | Kiểm tra lệnh cũ không còn payment/settlement hiệu lực |
| Cùng ID nhưng payload khác | Cùng key nhưng amount/account/beneficiary thay đổi | Từ chối xung đột; yêu cầu version/lệnh mới |

### 15.1. Ví dụ retry không phải repost

Kênh gửi lại cùng instruction vì timeout. Không có correction case, không có lý do sửa dữ liệu và không có phê duyệt đảo. Hệ thống phải trả trạng thái lệnh gốc; không tạo journal mới. Nếu mỗi lần retry tạo một debit mới, đó là lỗi idempotency, không phải một chuỗi correction hợp lệ.

### 15.2. Ví dụ repost có chủ đích

Ops mở correction case, xác nhận journal cũ sai, được phê duyệt đảo, rồi tạo journal mới theo dữ liệu đúng. Repost có ID mới và liên kết case; đó là hành động sửa sai được kiểm soát, không phải retry.

### 15.3. Hai lệnh hợp lệ cùng tài khoản

Khách hàng tạo hai instruction ID độc lập, mỗi lệnh 18 triệu, người thụ hưởng hoặc nghĩa vụ riêng và được phê duyệt. Nếu đủ số dư/hạn mức, hai lần ghi Nợ là hợp lệ. Không được gộp thành một lệnh hoặc coi lệnh thứ hai là repost chỉ vì số tiền bằng nhau.

### 15.4. Kiểm tra idempotency trong quy trình sửa sai

Mỗi thao tác reversal/repost phải có action ID riêng và idempotency key của hành động. Nếu người dùng bấm xác nhận hai lần do giao diện timeout, hệ thống phải trả kết quả của action đã xử lý; không tạo hai reversal hoặc hai repost. Đây là idempotency của hành động sửa sổ, tách biệt với idempotency của instruction/payment gốc.

## 16. Rà soát các lỗi thường gặp trong hồ sơ nhiều lần đảo

| Lỗi | Dấu hiệu | Rủi ro | Cách xử lý |
|---|---|---|---|
| Reversal không tham chiếu journal gốc | Có journal đảo nhưng thiếu original ID | Không chứng minh được khoản nào được triệt tiêu | Tra cứu lineage và bổ sung reference theo quy trình |
| Đảo sai account | Reversal ghi vào tài khoản khác | Số dư không trở về đúng | Mở exception, xác minh và điều chỉnh có phê duyệt |
| Đảo sai amount | Reversal thiếu/thừa so với original | Còn số dư treo hoặc đảo quá mức | Đối chiếu line-level, xử lý phần chênh |
| Đảo sai currency | Original VND, reversal currency khác | Sai nghĩa vụ và số dư | Không tự quy đổi; xác định lỗi và điều chỉnh |
| Reversal lặp | Một journal gốc có tổng reversal vượt amount | Ghi nhận tiền quá mức | Chặn reversal tiếp; kiểm tra action idempotency |
| Repost trước khi reversal hoàn tất | Repost đã posted nhưng original vẫn còn hiệu lực | Khách hàng có thể bị ghi Nợ/ghi Có hai lần | Xác định trạng thái và xử lý duplicate effect |
| Repost trùng | Hai repost cùng một nghĩa vụ đều còn hiệu lực | Tác động tài chính lặp | Giữ bằng chứng, xác định repost hợp lệ và đảo phần thừa |
| Repost sai version | Journal theo dữ liệu chưa được duyệt | Sai beneficiary/amount | Hold, điều tra quyền và phê duyệt lại |
| Value date sai | Journal không khớp instruction | Lãi/phí/báo cáo sai | Đánh giá back-value và điều chỉnh theo kỳ |
| Fee bị đảo nhầm | Principal sai được sửa nhưng phí hợp lệ bị hoàn | Thiếu doanh thu hoặc sai số tiền khách hàng | Tách fee component và xác định quyền hoàn |
| Audit trail bị ghi đè | Không còn giá trị trước/sau | Không dựng được lịch sử | Giữ dữ liệu gốc; tạo correction event bổ sung |
| Đóng case quá sớm | Còn UNKNOWN/suspense/hold | Số dư và nghĩa vụ chưa rõ | Mở lại hoặc tạo follow-up case có liên kết |

### 16.1. Không dùng số dư cuối để bỏ qua lịch sử

Một số dư cuối đúng có thể được tạo ra bởi nhiều sai sót bù trừ nhau. Ví dụ debit thừa 18 triệu và credit thừa 18 triệu có thể làm tổng GL cân nhưng tài khoản khách hàng sai. Phải kiểm tra đúng tài khoản, đúng chiều, đúng reference và đúng thời điểm.

### 16.2. Không tự động đóng khi tổng Nợ bằng tổng Có

Journal cân bằng là điều kiện cần. Hồ sơ còn phải chứng minh đúng instruction, đúng người nhận, đúng ngày giá trị, đúng approval và đúng payment. Một journal có thể cân bằng nhưng ghi Có nhầm beneficiary như J-001.

### 16.3. Không xóa bút toán đã đảo

Bút toán đã đảo vẫn cần xuất hiện trong lịch sử và báo cáo truy vết. Trạng thái Reversed phải liên kết với reversal journal; không xóa bản ghi hoặc thay đổi amount gốc.

## 17. Quy trình rà soát thực hành theo từng bước

Người rà soát có thể thực hiện theo trình tự dưới đây và ghi kết quả vào correction case.

1. **Xác định phạm vi:** lấy case ID, instruction ID, khách hàng, tài khoản, amount, currency và ngày giá trị.
2. **Chốt dữ liệu đúng:** so sánh lệnh gốc, chứng từ và version được phê duyệt.
3. **Liệt kê toàn bộ journal:** lấy original, reversal, repost, adjustment và các dòng phí/lãi liên quan.
4. **Dựng lineage:** ghi quan hệ original-of, reversal-of, repost-of và supersedes cho từng ID.
5. **Sắp thứ tự sự kiện:** dùng event sequence, timestamp, timezone và correlation ID.
6. **Kiểm tra từng journal:** debit/credit, account, amount, currency, posting date, value date.
7. **Kiểm tra từng reversal:** đảo đúng line, amount, currency và không vượt phần đã posted.
8. **Kiểm tra từng repost:** đúng instruction version, beneficiary, amount, ngày và approval.
9. **Tính số dư theo từng bước:** dựng opening, debit, credit, reversal và closing cho mọi tài khoản bị tác động.
10. **Kiểm tra available/limit:** đối chiếu reservation, hold, consumed limit, fee và interest.
11. **Đối chiếu payment:** xác định lệnh có ra ngoài ngân hàng không; kiểm tra accepted, settled, returned hoặc UNKNOWN.
12. **Kiểm tra quyền:** maker, checker, approver, hạn mức và quyền tại thời điểm hành động.
13. **Đánh giá ngoại lệ:** duplicate, missing reversal, orphan journal, wrong value date, suspense hoặc stale status.
14. **Đề xuất xử lý:** nêu journal cần giữ, đảo, điều chỉnh hoặc repost; kèm amount và reference.
15. **Phê duyệt và thực hiện:** tách người đề xuất, người duyệt và người ghi sổ theo ma trận.
16. **Chạy lại đối soát:** xác nhận tác động ròng, số dư và trạng thái ba lớp sau điều chỉnh.
17. **Đóng case:** chỉ đóng khi chứng cứ, thông báo, owner và các ngoại lệ đã hoàn tất hoặc được chuyển tiếp đúng quy trình.

### 17.1. Bảng làm việc cho reviewer

| STT | Journal ID | Loại | Original reference | Account | Debit | Credit | Currency | Value date | Kết quả |
|---:|---|---|---|---|---:|---:|---|---|---|
| 1 | J-001 | Original | TRF-.../V1 | A-001/C-003 | 18.000.000 | 18.000.000 | VND | D | Sai beneficiary |
| 2 | R-001 | Reversal | J-001 | C-003/A-001 | 18.000.000 | 18.000.000 | VND | D theo policy | Đảo đủ |
| 3 | J-002 | Repost 1 | COR-.../V1 | A-001/B-002 | 18.000.000 | 18.000.000 | VND | D+1 | Sai value date |
| 4 | R-002 | Reversal | J-002 | B-002/A-001 | 18.000.000 | 18.000.000 | VND | D+1 theo policy | Đảo đủ |
| 5 | J-003 | Final repost | COR-.../V1 | A-001/B-002 | 18.000.000 | 18.000.000 | VND | D | Đúng |

Reviewer phải bổ sung posting date, approval ID, reason code, timestamp, journal line ID và trạng thái thực tế từ hệ thống; bảng trên chỉ là khung minh họa.

### 17.2. Kết luận reviewer cho case mẫu

Với dữ kiện đã cho, kết luận đạt khi:

- J-001 sai beneficiary và đã được R-001 đảo toàn bộ.
- J-002 đúng beneficiary nhưng sai value date và đã được R-002 đảo toàn bộ theo giả định chính sách.
- J-003 đúng tài khoản, amount, currency và value date.
- Tác động ròng của toàn chuỗi là debit A-001 18 triệu, credit B-002 18 triệu; C-003 không còn tác động.
- Không còn reservation hoặc hạn mức bị giữ trùng.
- Các approval và audit event có đủ reference.
- Không có payment bên ngoài chưa được xử lý.

Nếu thiếu một trong các bằng chứng trên, không kết luận case hoàn tất; chuyển sang trạng thái chờ bổ sung hoặc mở exception tương ứng.

## 18. Đối soát cuối ngày và báo cáo sửa sai

Case có nhiều lần đảo phải được thể hiện đầy đủ trong báo cáo cuối ngày để người kiểm soát phân biệt tác động gộp với tác động ròng.

### 18.1. Chỉ tiêu cần báo cáo

- Số correction case mở mới, đang xử lý, chờ phê duyệt và đã đóng.
- Số journal original, reversal, repost và adjustment.
- Tổng amount gốc, tổng amount đảo, tổng amount repost và tác động ròng.
- Số tài khoản khách hàng bị ảnh hưởng và số tiền bị ảnh hưởng.
- Số case có nhiều hơn một vòng reversal/repost.
- Số reversal thiếu reference, vượt amount gốc hoặc bị retry trùng.
- Số repost sai version, sai beneficiary, sai value date hoặc còn duplicate.
- Số case còn UNKNOWN, suspense, hold hoặc chờ đối tác.
- Tuổi case, owner, SLA và deadline.
- Số dư GL/subledger và chênh lệch chưa giải quyết.

### 18.2. Tổng hợp tác động ròng

Với mỗi correction case, cần hiển thị:

\[
Net\ Effect = Original\ Posting + Reversals + Reposts + Adjustments
\]

Các thành phần phải được tính theo từng tài khoản, đồng tiền và chiều Nợ/Có. Không chỉ cộng số tuyệt đối vì debit và credit có chiều ngược nhau. Báo cáo nên hiển thị gross movement và net movement song song.

### 18.3. Gross movement và net movement

Trong case mẫu, tổng gross debit của toàn bộ chuỗi journal là 90 triệu và tổng gross credit cũng là 90 triệu. Xét riêng tài khoản A-001, gross debit là 54 triệu qua J-001, J-002 và J-003; gross credit là 36 triệu qua R-001 và R-002; tác động ròng là debit 18 triệu. Với B-002, gross credit là 36 triệu và gross debit là 18 triệu; tác động ròng là credit 18 triệu. Với C-003, gross credit và gross debit đều là 18 triệu; tác động ròng bằng 0. Nếu chỉ báo net, người kiểm soát không thấy hai lần ghi sai; nếu chỉ báo gross mà không phân biệt tài khoản/chiều, người đọc có thể tưởng khách hàng bị trừ 90 triệu. Cần trình bày gross movement và net movement theo từng tài khoản, đồng tiền và chiều Nợ/Có.

### 18.4. Điều kiện carry forward

Case chưa đóng có thể được chuyển sang ngày tiếp theo nếu còn chờ đối tác, chứng từ hoặc phê duyệt. Báo cáo phải giữ case ID, journal lineage, số tiền đang treo, trạng thái payment, owner và deadline mới. Không tạo case mới tách rời khiến mất lịch sử.

## 19. Tải cao, độ trễ và kiểm soát ghi sổ lặp

Khi nhiều yêu cầu sửa sai được gửi đồng thời, ngân hàng phải ngăn việc một journal bị đảo hai lần hoặc cùng một correction case tạo nhiều repost. Độ trễ xử lý không được làm mất trạng thái hoặc khiến số dư bị cập nhật sai.

### 19.1. Độ trễ cần theo dõi

- Thời gian từ phát hiện sai đến khi tạo correction case.
- Thời gian từ submit yêu cầu đảo đến khi reversal journal posted.
- Thời gian từ reversal posted đến khi số dư/subledger được cập nhật.
- Thời gian phê duyệt repost và kiểm tra lại số dư/hạn mức.
- Thời gian ghi repost và đồng bộ sang statement/GL.
- Thời gian dựng lại lineage và chạy reconciliation sau mỗi vòng sửa.
- Thời gian xử lý exception và thời gian case ở trạng thái UNKNOWN.

Chỉ tiêu p95/p99 cần được xác định theo loại điều chỉnh, giá trị, cấp phê duyệt và kênh. Hành động khẩn cấp bảo vệ số dư khách hàng có thể có SLA riêng; không lấy SLA batch cuối ngày thay cho thời gian xử lý một debit sai đang ảnh hưởng khách hàng.

### 19.2. Idempotency cho reversal và repost

- Mỗi action đảo có action ID và idempotency key riêng.
- Retry cùng action không tạo thêm reversal journal.
- Mỗi repost có journal ID mới nhưng gắn correction case và instruction version.
- Repost đã thành công mà phản hồi về kênh bị timeout phải trả lại kết quả journal cũ.
- Cùng correction case không được có hai final repost còn hiệu lực cho cùng phần nghĩa vụ.
- Một journal gốc không được reversal vượt amount đã posted.
- Một reversal đã posted không được gửi lại thành một reversal khác chỉ vì người dùng chưa thấy thông báo.

### 19.3. Kiểm soát đồng thời

Nếu hai nhân viên cùng mở một case, hệ thống cần kiểm soát trạng thái và quyền sở hữu hành động. Trước khi post reversal, kiểm tra journal chưa bị đảo bởi người khác. Trước khi post repost, kiểm tra trạng thái reversal và các repost hiện có. Nếu phát hiện trạng thái thay đổi, yêu cầu tải lại hồ sơ và xác nhận lại thay vì tiếp tục trên dữ liệu cũ.

### 19.4. Không dùng stale balance

Trước repost, kiểm tra lại số dư, hold, phong tỏa và hạn mức. Nếu tài khoản đích đã bị hạn chế hoặc nguồn không còn đủ tiền theo quy tắc, xử lý theo chính sách. Không dùng snapshot số dư trước lần đảo đầu tiên để quyết định ghi lại sau nhiều giờ/ngày.

### 19.5. UNKNOWN trong thao tác sửa sổ

Nếu người dùng gửi lệnh reversal nhưng timeout, trạng thái reversal action có thể UNKNOWN. Tra cứu action ID/journal log trước khi retry. Nếu reversal đã posted, không gửi reversal thứ hai. Nếu chưa posted và có bằng chứng cuối cùng thất bại, mới thực hiện lại theo cùng action reference. Tương tự, repost UNKNOWN phải được tra cứu trước khi tạo journal mới.

## 20. Bài tập tự rà soát

### 20.1. Dữ kiện bổ sung

Một case khác có instruction yêu cầu chuyển 25.000.000 VND từ tài khoản X sang Y. Journal P-100 ghi Nợ X 25 triệu, Có Z 25 triệu. Reversal V-100 ghi Nợ Z 25 triệu, Có X 25 triệu. Repost P-101 ghi Nợ X 25 triệu, Có Y 25 triệu. Sau đó một người dùng gửi lại action repost do timeout và hệ thống xuất hiện P-102 cũng ghi Nợ X 25 triệu, Có Y 25 triệu. Cả P-101 và P-102 đều posted. Không có instruction mới và không có approval cho giao dịch thứ hai.

### 20.2. Câu hỏi cần trả lời

1. P-100 và V-100 có triệt tiêu đúng nhau không?
2. P-101 là repost hợp lệ hay giao dịch mới?
3. P-102 có phải giao dịch độc lập hợp lệ không? Bằng chứng nào xác nhận?
4. Số dư X và Y đang bị ảnh hưởng bao nhiêu so với chỉ thị?
5. Cần giữ journal nào, mở exception nào và đề xuất reversal nào?
6. Cần kiểm tra idempotency key/action ID nào để xác định lỗi phát sinh?
7. Ai có thẩm quyền phê duyệt bút toán sửa P-102?

### 20.3. Hướng tự đối chiếu

- P-100/V-100: kiểm tra amount, currency, account và chiều; nếu khớp, tác động ròng bằng 0.
- P-101: là repost của instruction gốc nếu có correction case, phê duyệt và lineage hợp lệ.
- P-102: không có instruction/approval độc lập; cùng correction case và cùng action bị retry nên là duplicate repost cần điều tra.
- Tác động thừa là debit X 25 triệu và credit Y 25 triệu so với nghĩa vụ được phép.
- Không xóa P-102; giữ journal và tạo reversal/adjustment có phê duyệt, tham chiếu P-102.
- Kiểm tra action ID, idempotency key, correlation ID, timestamp và phản hồi lần đầu.
- Sau khi sửa, chạy lại đối soát và xác nhận chỉ P-101 còn tác động ròng.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Mở case sửa sai cho một instruction đã posted | Có correction case ID và liên kết instruction/journal gốc |
| AC-02 | Journal gốc ghi sai beneficiary | Hồ sơ xác định đúng beneficiary theo instruction được xác nhận |
| AC-03 | Tạo reversal cho journal gốc hai dòng | Reversal đảo đúng tài khoản, amount, currency và chiều của từng line |
| AC-04 | Reversal được posted | Journal gốc vẫn truy xuất được và có trạng thái/quan hệ Reversed |
| AC-05 | Retry cùng action reversal sau timeout | Trả kết quả reversal gốc; không tạo reversal journal thứ hai |
| AC-06 | Gửi reversal lần nữa khi journal đã đảo đủ | Từ chối hoặc trả trạng thái đã đảo; tổng reversal không vượt amount gốc |
| AC-07 | Reversal chỉ đảo một phần journal | Lưu amount gốc, amount đã đảo và amount còn hiệu lực |
| AC-08 | Reversal có currency khác journal gốc | Chặn hoặc tạo exception; không tự quy đổi để làm khớp |
| AC-09 | Reversal thiếu original journal reference | Không cho đóng case; yêu cầu bổ sung liên kết có chứng cứ |
| AC-10 | Reversal ghi sai account đối ứng | Phát hiện mismatch và yêu cầu điều chỉnh có phê duyệt |
| AC-11 | Reversal gốc đã posted nhưng cần sửa chính reversal | Tạo reversal-of-reversal/adjustment mới; giữ toàn bộ lịch sử |
| AC-12 | Repost sau khi reversal hoàn tất | Journal ID mới, liên kết correction case và instruction version |
| AC-13 | Repost có beneficiary khác instruction được phê duyệt | Chặn thực hiện hoặc yêu cầu version/phê duyệt mới |
| AC-14 | Repost có amount khác instruction | Kiểm tra version và approval; không tự dùng phê duyệt cũ |
| AC-15 | Repost có value date sai | Phát hiện date mismatch; áp dụng quy trình sửa ngày được phê duyệt |
| AC-16 | Repost lần thứ hai sau khi lần trước đã bị đảo | Chỉ lần repost cuối đúng mới còn tác động ròng |
| AC-17 | Hai repost cùng instruction/case đều posted và chưa đảo | Phát hiện duplicate effect; mở exception, không tự đóng case |
| AC-18 | Repost bị retry cùng action ID sau timeout | Trả journal đã tạo; không sinh journal mới |
| AC-19 | Hai instruction ID riêng cùng amount và cùng source account | Xử lý như hai giao dịch độc lập nếu có hai chỉ thị/approval hợp lệ |
| AC-20 | Cùng instruction ID nhưng payload thay đổi | Báo conflict; yêu cầu version mới hoặc quy trình sửa được duyệt |
| AC-21 | Kiểm tra J-001 trong case mẫu | Xác định debit A-001 18 triệu và credit nhầm C-003 18 triệu |
| AC-22 | Kiểm tra R-001 trong case mẫu | Đảo đủ J-001; số dư A-001/C-003 trở về mức trước J-001 |
| AC-23 | Kiểm tra J-002 trong case mẫu | Xác định đúng B-002 nhưng sai value date D+1 |
| AC-24 | Kiểm tra R-002 trong case mẫu | Đảo đủ J-002 theo giả định ngày giá trị đã khóa |
| AC-25 | Kiểm tra J-003 trong case mẫu | Debit A-001, credit B-002 18 triệu với value date D |
| AC-26 | Tính số dư sau toàn bộ case mẫu | A-001 còn 32 triệu; B-002 còn 38 triệu; C-003 còn 10 triệu |
| AC-27 | Cộng tác động ròng của J-001 và R-001 | Bằng 0 trên từng tài khoản liên quan |
| AC-28 | Cộng tác động ròng của J-002 và R-002 | Bằng 0 trên từng tài khoản liên quan |
| AC-29 | Cộng toàn bộ chuỗi J-001/R-001/J-002/R-002/J-003 | Chỉ còn debit A-001 18 triệu và credit B-002 18 triệu |
| AC-30 | Journal cân bằng nhưng beneficiary sai | Không được kết luận giao dịch đúng chỉ vì tổng Nợ bằng tổng Có |
| AC-31 | Phê duyệt reversal | Lưu maker/checker/approver, reason, amount, account và original reference |
| AC-32 | Phê duyệt repost | Approver xác nhận version, beneficiary, amount, currency, date và trạng thái reversal |
| AC-33 | Maker tự phê duyệt trong khi self-approval bị cấm | Từ chối phê duyệt; không cho posting |
| AC-34 | Ma trận phê duyệt thay đổi trong khi case đang mở | Áp dụng quy tắc hiệu lực được cấu hình và lưu version ma trận |
| AC-35 | Case có nhiều lần đảo/repost vượt ngưỡng tổng hợp | Áp dụng cấp phê duyệt theo giá trị cộng gộp của case |
| AC-36 | Thay đổi value date làm ảnh hưởng lãi tiền gửi | Tính lại lãi theo chính sách và lưu adjustment/approval |
| AC-37 | Sửa giao dịch thuộc kỳ kế toán đã đóng | Dùng quy trình điều chỉnh kỳ hiện tại hoặc quy trình được phép; không backdate trái quyền |
| AC-38 | Tài khoản nhận nhầm đã sử dụng một phần tiền | Xác định số tiền còn thu hồi, phần đã sử dụng và xử lý theo quyền; không giả định reversal thu đủ |
| AC-39 | Chỉ thu hồi được một phần khoản ghi Có nhầm | Chỉ ghi nhận tiền thực thu hồi; phần còn lại tiếp tục claim/receivable theo chính sách |
| AC-40 | Payment liên ngân hàng đã sent/UNKNOWN | Tra cứu payment gốc; không gửi payment mới hoặc coi journal reversal là recall |
| AC-41 | Payment đã settled sai beneficiary | Mở recall/claim với ngân hàng nhận; theo dõi tiền thực thu hồi riêng |
| AC-42 | Payment đã settled đúng amount nhưng sai value date | Xem xét điều chỉnh ngày/lãi theo rail; không tự gửi payment thứ hai |
| AC-43 | Audit event được tạo cho reversal | Có event ID, actor, role, timestamp, before/after, reason và reference |
| AC-44 | Người dùng bổ sung lý do/chứng từ sau đó | Tạo audit event mới; giữ nguyên event cũ |
| AC-45 | Một hành động sửa sai thất bại | Lưu kết quả thất bại/reason; không tạo journal tài chính nếu chưa posted |
| AC-46 | Reviewer dựng lineage nhiều vòng | Nhìn thấy original, từng reversal, từng repost và journal cuối theo đúng quan hệ |
| AC-47 | Số dư khả dụng có reservation | Tách ledger/hold/available; reservation được consume hoặc release đúng một lần |
| AC-48 | Reversal làm khôi phục hạn mức | Áp dụng chính sách limit; không tính reserved và consumed hai lần |
| AC-49 | Case còn một journal UNKNOWN | Không đóng case; có owner, age, deadline và bước tra soát |
| AC-50 | Repost có phí | Tách principal/fee; xác định fee nào được giữ, đảo hoặc hoàn |
| AC-51 | Chạy lại batch đối soát cùng dữ liệu | Không tạo duplicate match, exception, reversal hoặc repost |
| AC-52 | Hai nhân viên đồng thời yêu cầu đảo cùng journal | Chỉ một action được thực hiện; action còn lại nhận trạng thái đã xử lý hoặc conflict |
| AC-53 | Trước repost, số dư nguồn đã thay đổi | Kiểm tra lại available balance/hold/limit; không dùng snapshot cũ |
| AC-54 | Tất cả journal trong case đã cân bằng | Vẫn phải kiểm tra account, amount, currency, beneficiary, date và approval |
| AC-55 | Đóng correction case | Có journal cuối, tác động ròng, audit lineage, số dư, approval và exception đã giải quyết |

### Checklist hồ sơ sửa sai có nhiều lần đảo và ghi lại

- Correction case ID và instruction ID gốc.
- Instruction version được khách hàng/đơn vị xác nhận và phê duyệt.
- Source/destination account, amount, currency, fee, purpose và value date đúng.
- Journal gốc, từng journal reversal, từng repost và adjustment.
- Quan hệ original/reversal/repost/supersedes giữa các ID.
- Amount đã đảo, amount còn hiệu lực và amount đã ghi lại.
- Posting date, value date, settlement date và kỳ kế toán.
- Số dư đầu/cuối của mọi tài khoản bị tác động sau từng journal.
- Ledger balance, available balance, reservation, hold và hạn mức.
- Approval ID, maker/checker/approver, role, limit và timestamp.
- Reason code, before/after values, evidence reference và audit event.
- Payment reference, clearing, Nostro, return/recall nếu có.
- Idempotency key/action ID, retry attempt và kết quả UNKNOWN nếu có.
- Exception owner, age, SLA, next action và bằng chứng đóng case.

Khi hồ sơ đáp ứng các kiểm tra trên, người rà soát có thể chứng minh mỗi lần đảo triệt tiêu đúng bút toán được chỉ định, mỗi lần ghi lại có căn cứ và thẩm quyền, số dư sau cùng phản ánh đúng chỉ thị, đồng thời toàn bộ lịch sử vẫn được bảo toàn. Retry cùng action/instruction/payment ID chỉ có một tác động tài chính; các lệnh độc lập phải được rà soát riêng theo số dư, hạn mức và quyền phê duyệt.
