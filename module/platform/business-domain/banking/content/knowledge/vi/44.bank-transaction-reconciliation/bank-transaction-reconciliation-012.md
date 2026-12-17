# Thực hành lập danh sách giao dịch chưa rõ kết quả cần đối soát

Danh sách giao dịch chưa rõ kết quả là sổ theo dõi các lệnh đã được khởi tạo hoặc gửi đến ngân hàng nhưng chưa có đủ bằng chứng để kết luận giao dịch đã hoàn tất, bị từ chối, bị hủy hay được trả lại. Danh sách giúp vận hành biết lệnh nào cần tra cứu, khoản tiền nào đang bị giữ, giao dịch nào đã ghi Nợ, giao dịch nào còn chờ quyết toán và ai chịu trách nhiệm xử lý.

**Timeout hoặc mất phản hồi không chứng minh giao dịch thất bại.** Ngân hàng có thể đã nhận lệnh, giữ tiền, ghi Nợ tài khoản hoặc chuyển tiếp sang hệ thống thanh toán trước khi kênh trả kết quả. Nếu gửi lại một lệnh chưa rõ trạng thái, khách hàng có thể bị trừ tiền hai lần. Ngược lại, nếu hai lệnh riêng biệt được khách hàng chủ động lập và phê duyệt, cả hai có thể hợp lệ dù cùng tài khoản nguồn, người nhận và số tiền.

Bài này tập trung vào cách lập và vận hành danh sách đối soát giao dịch chưa rõ kết quả: nhận diện giao dịch gốc, thu thập bằng chứng, phân loại trạng thái, đánh giá tác động lên ledger/hold/available, xử lý retry và giao dịch độc lập, phân công tra soát, theo dõi tuổi khoản, đóng ngoại lệ và đối soát cuối ngày. Mã giao dịch, thời gian, số tiền và ngưỡng minh họa không thay thế quy trình, SLA hoặc quy tắc của ngân hàng cụ thể.

## 1. Khi nào một giao dịch phải vào danh sách đối soát?

Một giao dịch được đưa vào danh sách khi trạng thái kinh tế cuối cùng chưa được chứng minh bằng nguồn dữ liệu có thẩm quyền. Việc thiếu thông báo trên màn hình không tự động có nghĩa giao dịch chưa thành công; việc có thông báo “đã tiếp nhận” cũng chưa chắc chứng minh tiền đã được ghi Nợ hoặc người thụ hưởng đã nhận.

Các tình huống thường cần theo dõi:

- Kênh gửi lệnh bị timeout, mất kết nối hoặc không nhận được phản hồi.
- Ngân hàng trả trạng thái accepted/processing nhưng chưa có kết quả cuối.
- Tài khoản nguồn đã bị ghi Nợ nhưng chưa xác định được trạng thái settlement hoặc kết quả ở ngân hàng nhận.
- Có hold/giữ tiền nhưng không tìm thấy booking tương ứng.
- Sao kê có giao dịch nhưng hệ thống lệnh chưa cập nhật.
- Hệ thống lệnh báo thành công nhưng sao kê chưa có bút toán.
- Một thông điệp giao dịch được gửi lại nhiều lần.
- Có dấu hiệu cùng một lệnh bị ghi Nợ hai lần.
- Hai lệnh riêng có cùng số tiền, người nhận và thời điểm gần nhau, cần xác minh đó là hai chỉ thị hợp lệ hay một lần retry.
- Giao dịch bị trả lại sau khi đã ghi Nợ/settlement.
- Clearing/nostro còn số dư treo hoặc thiếu xác nhận từ đối tác.
- Giao dịch cuối ngày chưa thể kết luận trước khi khóa sổ.

### 1.1. Phân biệt trạng thái kỹ thuật và kết quả tài chính

| Thông tin nhận được | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Đã tạo lệnh (created) | Hệ thống đã lưu chỉ thị. | Ngân hàng đã nhận hoặc đã trừ tiền. |
| Đã gửi (submitted) | Kênh đã gửi thông điệp. | Ngân hàng đã nhận thành công. |
| Đã tiếp nhận (accepted/received) | Ngân hàng đã nhận lệnh theo phản hồi. | Tiền đã ghi Nợ, đã settlement hoặc beneficiary đã nhận. |
| Đang xử lý (processing/pending) | Giao dịch chưa có kết quả cuối. | Thành công hoặc thất bại. |
| Đã giữ tiền (held/reserved) | Số dư khả dụng có thể đã giảm. | Ledger đã giảm hoặc settlement đã hoàn tất. |
| Đã ghi sổ (booked/posted) | Bút toán đã xuất hiện trong sổ tài khoản theo nguồn được xác nhận. | Giao dịch liên ngân hàng đã settlement hoặc người nhận cuối đã được ghi Có. |
| Đã quyết toán (settled) | Bước quyết toán theo kênh/đối tác đã hoàn tất. | Không còn khả năng return/chargeback nếu sản phẩm có cơ chế đó. |
| Bị từ chối (rejected) | Có bằng chứng từ chối theo trạng thái cuối của ngân hàng. | Tiền đã được hoàn nếu trước đó từng ghi Nợ; phải kiểm tra riêng. |
| Bị trả lại (returned) | Có sự kiện return liên kết giao dịch gốc. | Có thể xóa giao dịch gốc khỏi lịch sử. |
| Timeout/không có phản hồi | Không nhận được kết quả trong thời gian chờ. | Không được suy ra failed hoặc successful. |

### 1.2. Định nghĩa “chưa rõ kết quả”

Một giao dịch ở trạng thái unknown khi các nguồn hiện có chưa đủ để xác định một trong các kết quả đã thống nhất: chưa được ngân hàng nhận, đang xử lý, đã ghi Nợ, đã settlement, bị từ chối, đã hủy hay bị trả lại. Unknown là trạng thái kiểm soát, không phải kết quả cuối và không phải lý do để gửi lệnh mới.

Cần tách ít nhất ba câu hỏi:

1. Ngân hàng đã nhận chỉ thị chưa?
2. Tài khoản nguồn đã bị giữ tiền hoặc ghi Nợ chưa?
3. Thanh toán đã settlement/đến ngân hàng nhận hoặc người thụ hưởng chưa?

Một giao dịch có thể đã được ghi Nợ nhưng settlement còn pending. Danh sách phải giữ riêng từng câu trả lời thay vì gộp thành “thành công”.

## 2. Đơn vị theo dõi và khóa nhận diện giao dịch

Đơn vị theo dõi chính là **giao dịch kinh tế gốc** (payment instruction/business transaction). Các lần gửi thông điệp, phản hồi, booking, hold, settlement và return là các sự kiện liên quan đến giao dịch đó. Không tạo một dòng kinh tế mới cho mỗi lần truyền lại thông điệp.

### 2.1. Các mã cần thu thập

| Mã | Mục đích |
|---|---|
| Business transaction ID | Định danh giao dịch kinh tế trong hệ thống nguồn. |
| Payment/Instruction ID | Định danh chỉ thị thanh toán của khách hàng. |
| End-to-End ID | Mã xuyên suốt để đối chiếu giữa các bên nếu kênh hỗ trợ. |
| Idempotency key | Khóa nhận diện cùng yêu cầu gửi lại; phải giữ ổn định qua retry. |
| Message ID | Định danh từng thông điệp truyền đi/nhận về; có thể khác nhau giữa các lần retry. |
| Bank transaction ID | Mã giao dịch do ngân hàng trả về. |
| Booking reference | Mã tham chiếu bút toán trên sao kê/sổ tài khoản. |
| Hold/Reservation ID | Mã khoản giữ tiền trên tài khoản nguồn. |
| Clearing/Settlement reference | Mã đối chiếu tại hệ thống thanh toán/đối tác. |
| Return/Reversal reference | Mã sự kiện trả lại/đảo giao dịch và liên kết với giao dịch gốc. |
| Journal ID | Mã bút toán kế toán trong sổ nội bộ. |

Không dùng Message ID làm khóa duy nhất của giao dịch kinh tế vì mỗi lần gửi lại có thể có Message ID mới. Cũng không dùng số tiền + tài khoản + thời điểm làm khóa duy nhất: hai lệnh hợp lệ có thể giống nhau ở các thuộc tính đó.

### 2.2. Thứ tự ghép nối bằng chứng

Ưu tiên các mã định danh theo thỏa thuận kết nối và đặc tả ngân hàng:

1. Payment/Instruction ID hoặc End-to-End ID được ngân hàng chấp nhận.
2. Bank transaction ID/booking reference.
3. Idempotency key và quan hệ retry.
4. Tài khoản nguồn, tài khoản nhận, đồng tiền, số tiền và ngày giá trị.
5. Dấu thời gian gửi/nhận trong phạm vi sai lệch được cho phép.
6. Nội dung chuyển tiền và thông tin đối tác.

Ghép theo thuộc tính mô tả chỉ tạo ứng viên đối chiếu. Nếu có nhiều giao dịch cùng khớp, đưa vào manual review thay vì tự động ghép một cách tùy tiện.

### 2.3. Một giao dịch có nhiều lần gửi

Ví dụ cùng Payment ID PAY-7001 được gửi ba lần:

- Message MSG-01: gửi lúc 09:05, timeout.
- Message MSG-02: retry lúc 09:12.
- Message MSG-03: truy vấn/truyền lại lúc 09:20.

Danh sách đối soát có một dòng giao dịch kinh tế PAY-7001 và ba dòng lịch sử thông điệp. Không tạo ba khoản phải trừ tiền.

## 3. Cấu trúc danh sách giao dịch chưa rõ kết quả

Danh sách phải đủ thông tin để người xử lý biết giao dịch nào, tiền ở đâu, bằng chứng nào còn thiếu, ai cần hành động và khi nào phải cập nhật tiếp. Một bảng chỉ có ngày, số tiền và trạng thái “pending” không đủ để vận hành.

### 3.1. Các trường dữ liệu bắt buộc

| Nhóm | Trường | Mục đích |
|---|---|---|
| Định danh | Reconciliation case ID | Mã duy nhất của hồ sơ đối soát. |
| Định danh | Payment/Instruction ID | Nối về lệnh gốc. |
| Định danh | End-to-End ID/idempotency key | Nhận diện retry và chống trùng. |
| Định danh | Message ID(s) | Lưu mọi lần gửi/nhận. |
| Định danh | Bank transaction ID/booking reference | Tra cứu ở ngân hàng và sao kê. |
| Khách hàng | CIF/pháp nhân, tài khoản nguồn | Xác định chủ thể và sổ số dư bị ảnh hưởng. |
| Người nhận | Beneficiary name/account/bank | Xác minh đích thanh toán. |
| Giá trị | Số tiền, đồng tiền, phí | Đối chiếu chính xác khoản tiền. |
| Thời gian | Created/sent/received/accepted time | Xác định trình tự và cut-off. |
| Thời gian | Posting date/value date/settlement date | Phân biệt ghi sổ và quyết toán. |
| Tài khoản | Ledger before/after | Xác định tiền đã ghi Nợ/Ghi Có chưa. |
| Tài khoản | Hold ID/hold amount/release time | Xác định tiền có đang bị giữ không. |
| Trạng thái | Bank status, channel status, statement status | Không gộp các trạng thái khác nguồn. |
| Bằng chứng | Nguồn, thời điểm truy vấn, nội dung phản hồi | Chứng minh kết luận. |
| Phân loại | Unknown/pending/posted/settled/rejected/returned/duplicate-suspect | Điều hành xử lý. |
| Xử lý | Next action, owner, due time, last updated | Giao việc và quản lý tuổi khoản. |
| Kết quả | Resolution code, journal/refund/release reference | Đóng hồ sơ có căn cứ. |

### 3.2. Mẫu cột danh sách vận hành

| Case ID | Payment ID | Amount/CCY | Bank status | Debit/hold | Evidence gap | Reconciliation status | Next action | Owner | Due |
|---|---|---:|---|---|---|---|---|---|---|
| REC-001 | PAY-7001 | 120.000.000 VND | Unknown after timeout | Hold 120m | Chưa có kết quả cuối từ ngân hàng | UNKNOWN | Tra cứu theo E2E ID, không gửi lại | Payment Ops | Theo SLA |
| REC-002 | PAY-7002 | 80.000.000 VND | Accepted/processing | Debit posted | Chưa có xác nhận settlement | DEBIT_POSTED_SETTLEMENT_PENDING | Tra clearing/đối tác | Reconciliation | Theo SLA |
| REC-003 | PAY-7003 | 80.000.000 VND | Settled | Debit posted | Không còn thiếu bằng chứng chính | SETTLED | Đóng sau kiểm tra beneficiary theo kênh | Payment Ops | Đạt |
| REC-004 | PAY-7004 | 50.000.000 VND | Rejected | Hold released; no debit | Đối chiếu xác nhận không có booking | REJECTED_CONFIRMED | Đóng và thông báo theo quy trình | Branch Ops | Đạt |

Các giá trị trên chỉ là trạng thái minh họa. Mỗi ngân hàng có thể dùng tên trạng thái khác; phải ánh xạ về định nghĩa nghiệp vụ thống nhất.

### 3.3. Không xóa lịch sử khi trạng thái thay đổi

Khi unknown chuyển sang posted hoặc returned, cập nhật trạng thái hiện tại nhưng giữ lịch sử:

- Trạng thái trước và sau.
- Thời điểm thay đổi.
- Nguồn bằng chứng.
- Người thực hiện.
- Lý do và nội dung tra soát.
- Mã bút toán/hold/return liên quan.

Nhờ vậy có thể giải thích vì sao tại 10:00 giao dịch còn unknown nhưng đến 10:25 được xác nhận đã ghi Nợ.

## 4. Nguồn bằng chứng để đối soát

Không có một nguồn duy nhất trả lời tất cả câu hỏi. Cần kết hợp hồ sơ lệnh, log kênh, phản hồi ngân hàng, trạng thái clearing, sao kê và sổ kế toán.

| Nguồn | Bằng chứng có thể cung cấp | Giới hạn cần lưu ý |
|---|---|---|
| Hệ thống lệnh doanh nghiệp | Nội dung lệnh, người lập/duyệt, Payment ID, phiên bản. | Không chứng minh ngân hàng đã nhận hoặc đã trừ tiền. |
| Log kênh gửi | Thời điểm gửi, Message ID, lỗi truyền, retry. | “Đã gửi” không đồng nghĩa “đã nhận”. |
| ACK/NACK ngân hàng | Tiếp nhận hoặc từ chối thông điệp. | Accepted không nhất thiết là posted/settled. |
| API/truy vấn trạng thái ngân hàng | Trạng thái tại thời điểm truy vấn, bank reference. | Có thể chưa phản ánh dữ liệu mới nhất; cần ghi thời điểm truy vấn. |
| Báo cáo giao dịch trong ngày | Giao dịch booked/posted, mã tham chiếu và ngày giá trị. | Có thể đến trễ hoặc chỉ bao phủ một phần trạng thái. |
| Sao kê tài khoản | Bút toán Ghi Nợ/Ghi Có thực tế trên tài khoản. | Không nhất thiết chứng minh beneficiary đã nhận tiền cuối cùng. |
| Hold/authorization report | Số tiền bị giữ, hold ID, trạng thái release. | Hold có thể chưa chuyển thành bút toán ledger. |
| Clearing/settlement report | Trạng thái quyết toán và mã tham chiếu. | Có thể không xác nhận việc ghi Có cuối cùng ở ngân hàng thụ hưởng. |
| Nostro/correspondent statement | Dòng tiền thanh toán giữa các ngân hàng. | Cần ghép với payment/settlement reference. |
| Return/reversal message | Bằng chứng tiền bị trả/đảo. | Cần đối chiếu số tiền, phí và giao dịch gốc. |
| Sổ GL/subledger | Journal, tài khoản kế toán, số dư khách hàng. | Phải kiểm tra đúng CIF/tài khoản và không chỉ dựa vào tổng GL. |

### 4.1. Xác định nguồn có thẩm quyền theo từng câu hỏi

- Lệnh khách hàng đã gửi nội dung gì: hệ thống lệnh và bản đã duyệt.
- Ngân hàng đã nhận chỉ thị chưa: ACK/trạng thái ngân hàng theo hợp đồng kết nối.
- Tài khoản nguồn đã bị giữ tiền chưa: hold report và available balance.
- Tài khoản nguồn đã bị ghi Nợ chưa: sổ tài khoản/sao kê/booking reference.
- Clearing đã quyết toán chưa: báo cáo clearing/settlement hoặc xác nhận đối tác.
- Tiền đã được trả lại chưa: bút toán Ghi Có return và return reference.
- Phí đã bị thu chưa: fee event và bút toán tài khoản.
- Sổ tổng hợp đã phản ánh chưa: GL và subledger.

Không dùng log gửi thành công thay sao kê để kết luận đã ghi Nợ. Không dùng sao kê Ghi Nợ thay xác nhận settlement nếu nghiệp vụ còn bước clearing riêng.

### 4.2. Thời điểm và độ mới của bằng chứng

Mỗi bằng chứng phải lưu received_at, source_as_of, queried_at và timezone. Một báo cáo lấy lúc 10:00 nhưng dữ liệu cập nhật đến 09:30 không chứng minh trạng thái tại 10:00. Nếu dữ liệu stale, giữ trạng thái chưa rõ và tiếp tục truy vấn.

### 4.3. Báo cáo ngân hàng theo chuẩn thông điệp

Nếu ngân hàng cung cấp ISO 20022, có thể gặp camt.052 (báo cáo tài khoản intraday), camt.053 (sao kê) và camt.054 (thông báo ghi Nợ/Ghi Có). Việc có thông điệp không tự bảo đảm nội dung đã đầy đủ hoặc cập nhật tức thời; cần đối chiếu đặc tả kết nối, mã trạng thái và thời điểm dữ liệu.

## 5. Phân loại trạng thái đối soát

Nên tách trạng thái vận hành của hồ sơ đối soát với trạng thái thanh toán do ngân hàng cung cấp.

### 5.1. Trạng thái hồ sơ đối soát

| Trạng thái | Định nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| NEW | Mới phát hiện, chưa phân công. | Đã tạo case và định danh giao dịch. |
| INVESTIGATING | Đang thu thập/đối chiếu bằng chứng. | Có owner và hành động tiếp theo. |
| UNKNOWN | Chưa có đủ bằng chứng kết luận. | Cần tiếp tục tra cứu, không gửi lệnh mới. |
| PENDING_BANK | Ngân hàng xác nhận đang xử lý. | Chờ phản hồi/kết quả theo SLA. |
| DEBIT_POSTED | Đã có bút toán Ghi Nợ nguồn. | Theo dõi settlement/beneficiary nếu còn bước. |
| SETTLED | Có bằng chứng quyết toán theo kênh. | Đối chiếu bút toán và các khoản phụ. |
| REJECTED_CONFIRMED | Có xác nhận từ chối cuối và không có debit chưa xử lý. | Kiểm tra hold release và phí. |
| RETURNED | Giao dịch đã được trả lại, có bút toán/return reference. | Đối chiếu số tiền hoàn và phí. |
| DUPLICATE_SUSPECT | Có dấu hiệu một nghĩa vụ bị ghi nhận nhiều lần. | Xác minh booking và xử lý điều chỉnh. |
| MANUAL_REVIEW | Bằng chứng mâu thuẫn hoặc không thể tự ghép. | Chuyển cấp có thẩm quyền. |
| CLOSED | Đã có kết luận, số dư/bút toán khớp và hành động hoàn tất. | Chỉ đóng khi đủ điều kiện đóng. |

Không bắt buộc mọi ngân hàng dùng đúng các nhãn trên. Điều bắt buộc là định nghĩa rõ ý nghĩa và điều kiện chuyển trạng thái.

### 5.2. Các trục trạng thái phải tách biệt

Một dòng đối soát nên giữ các trạng thái độc lập:

- Channel status: trạng thái gửi/nhận của kênh.
- Bank payment status: trạng thái xử lý thanh toán.
- Account posting status: đã ghi Nợ/Ghi Có hay chưa.
- Hold status: đang giữ, đã release hay không có hold.
- Settlement status: đã quyết toán hay chưa.
- Beneficiary credit status: có bằng chứng ghi Có người nhận hay không.
- Reconciliation status: kết luận đối soát hiện tại.

Ví dụ channel timeout + bank accepted + account debit posted + settlement pending là một tổ hợp hợp lệ. Không thể ghi chung “failed” chỉ vì channel timeout.

### 5.3. Điều kiện đóng hồ sơ

Chỉ đóng khi:

- Giao dịch gốc được nhận diện duy nhất.
- Có kết luận được hỗ trợ bởi bằng chứng phù hợp.
- Ledger, hold và available đã phản ánh đúng.
- Clearing/settlement đã được xử lý hoặc được theo dõi riêng theo quy trình.
- Phí/thuế liên quan đã đối chiếu.
- Retry không tạo tác động tài chính trùng.
- Nếu là hai lệnh độc lập, mỗi lệnh được ghi nhận riêng.
- Return/reversal đã liên kết giao dịch gốc.
- Có owner, người kiểm tra và dấu thời gian đóng.

Nếu chỉ biết tài khoản nguồn đã Ghi Nợ nhưng settlement chưa rõ, không đóng thành SETTLED. Có thể đóng phần đối chiếu debit và tiếp tục một case phụ theo dõi settlement nếu quy trình cho phép.

## 6. Quy trình lập và xử lý danh sách đối soát

### 6.1. Quy trình tổng thể

~~~mermaid
flowchart TD
    A[Phát hiện timeout, lệch sao kê hoặc pending quá hạn] --> B[Tạo reconciliation case]
    B --> C[Ghép Payment ID, E2E ID, message và tài khoản]
    C --> D[Thu thập ACK, trạng thái ngân hàng, hold, sao kê, clearing]
    D --> E[Đối chiếu ledger, available và settlement]
    E --> F{Đủ bằng chứng kết luận?}
    F -->|Chưa| G[Giữ UNKNOWN/PENDING, giao owner và hạn tra soát]
    G --> D
    F -->|Có| H{Kết quả giao dịch}
    H -->|Posted/Settled| I[Đối chiếu bút toán và đóng theo điều kiện]
    H -->|Rejected| J[Kiểm tra release hold và phí]
    H -->|Returned| K[Đối chiếu return/reversal và số tiền hoàn]
    H -->|Duplicate suspect| L[Khoanh vùng, phê duyệt điều chỉnh]
    I --> M[Kiểm tra độc lập và đóng case]
    J --> M
    K --> M
    L --> M
~~~

### 6.2. Bước 1: phát hiện và tạo case

Nguồn phát hiện có thể là timeout trên kênh, giao dịch pending vượt SLA, sai lệch giữa hệ thống lệnh và sao kê, hold không có booking, debit không có payment reference hoặc clearing treo.

Tạo case ID riêng và liên kết Payment ID gốc. Nếu phát hiện cùng một payment qua nhiều nguồn, hợp nhất về một case thay vì tạo nhiều case kinh tế.

### 6.3. Bước 2: khóa nhận diện và nhóm retry

Thu thập Payment ID, End-to-End ID, idempotency key, Message ID, tài khoản, số tiền, đồng tiền và người thụ hưởng. Gắn các lần gửi lại vào cùng payment. Nếu phát hiện hai Payment ID riêng, giữ hai dòng và xác minh từng lệnh.

Không tự động hủy một lệnh chỉ vì giống nội dung lệnh khác. Không tự động gửi lại lệnh chỉ vì không tìm thấy booking ở một nguồn dữ liệu chưa cập nhật.

### 6.4. Bước 3: tra cứu ngân hàng

Tra cứu theo bank transaction ID, End-to-End ID hoặc mã tham chiếu được ngân hàng hỗ trợ. Lưu:

- Thời điểm truy vấn.
- Nguồn/kênh truy vấn.
- Mã yêu cầu và phản hồi.
- Trạng thái trả về.
- Booking/settlement reference.
- Thông tin hold hoặc debit nếu có.
- Lý do từ chối/return nếu có.

Nếu không tìm thấy giao dịch, ghi rõ phạm vi tra cứu, thời điểm dữ liệu và mã đã dùng. “Không tìm thấy” chỉ có giá trị trong phạm vi nguồn đã tra cứu, không tự chứng minh giao dịch chưa từng được nhận.

### 6.5. Bước 4: đối chiếu tài khoản nguồn

Kiểm tra ledger, available, hold và các bút toán:

- Có hold theo payment ID không?
- Hold có đúng số tiền và đồng tiền không?
- Có bút toán Ghi Nợ chưa?
- Có hai booking reference cho cùng payment không?
- Có bút toán Ghi Có return/reversal không?
- Phí có bị trích riêng không?
- Posting date/value date có khác ngày gửi không?

Không trừ pending outgoing lần nữa nếu nó đã được phản ánh trong hold. Không giải phóng hold chỉ vì kênh timeout.

### 6.6. Bước 5: đối chiếu clearing/settlement

Nếu giao dịch liên ngân hàng, kiểm tra clearing/settlement reference và trạng thái ở từng chặng. Phân biệt ngân hàng gửi đã ghi Nợ khách với ngân hàng thanh toán đã quyết toán và ngân hàng nhận đã ghi Có người thụ hưởng. Phạm vi xác nhận phụ thuộc dịch vụ và thông tin mà ngân hàng cung cấp.

### 6.7. Bước 6: kết luận và thực hiện hành động

Chỉ kết luận khi có đủ bằng chứng. Hành động có thể gồm:

- Cập nhật trạng thái đã ghi Nợ/settled.
- Xác nhận rejected và giải phóng hold khi ngân hàng xác nhận.
- Ghi nhận return/reversal.
- Đề nghị ngân hàng tra soát sâu hơn.
- Chuyển manual review khi dữ liệu mâu thuẫn.
- Đảo bút toán trùng theo thẩm quyền.
- Gửi lại lệnh chỉ khi đã xác định lệnh cũ chưa được thực hiện và quy trình cho phép.

### 6.8. Bước 7: kiểm tra độc lập và đóng case

Người xử lý không tự xác nhận một khoản điều chỉnh trọng yếu nếu quy trình yêu cầu kiểm soát độc lập. Hồ sơ đóng phải lưu bằng chứng, trạng thái cuối, tác động số dư, người lập, người kiểm tra và mã bút toán.

## 7. Phân biệt retry với hai giao dịch hợp lệ cùng trích tiền

Đây là điểm kiểm soát bắt buộc trong danh sách đối soát.

**Retry cùng một lệnh** là cùng một chỉ thị kinh tế được truyền lại vì timeout hoặc không có phản hồi. Message ID có thể thay đổi nhưng Payment/Instruction ID hoặc idempotency key phải liên kết về lệnh gốc. Chỉ một lần ghi Nợ/hold và một bộ phí theo quy tắc của lệnh được ghi nhận.

**Hai lệnh hợp lệ** là hai chỉ thị riêng, mỗi lệnh có Payment ID, phê duyệt và căn cứ riêng. Cả hai có thể cùng tài khoản nguồn, beneficiary, số tiền và ngày. Nếu ngân hàng thực hiện cả hai, cả hai phải được ghi nhận.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Payment/Instruction ID | Cùng mã gốc. | Hai mã riêng. |
| Idempotency key | Cùng khóa kinh tế. | Khóa riêng. |
| Message ID | Có thể khác qua từng lần gửi. | Mỗi lệnh có thông điệp riêng. |
| Approval | Cùng lệnh/phiên bản đã duyệt. | Mỗi lệnh có bộ phê duyệt riêng. |
| Bank transaction/booking | Một giao dịch kinh tế; nhiều message có thể trỏ về cùng booking. | Hai giao dịch/booking riêng. |
| Hold | Một hold cho lệnh gốc. | Có thể có hai hold riêng. |
| Debit | Một lần. | Hai lần nếu cả hai được thực hiện. |
| Phí | Một fee event theo chính sách lệnh. | Phí từng lệnh nếu biểu phí quy định. |
| Cách xử lý | Tra cứu lệnh gốc, không gửi thêm lệnh kinh tế. | Giữ cả hai và đối chiếu riêng. |

### 7.1. Ví dụ cùng một lệnh bị gửi lại

Lệnh PAY-7001 chuyển 120 triệu VND:

- 09:05: hệ thống gửi MSG-01.
- 09:06: kênh timeout, chưa nhận phản hồi cuối.
- 09:12: hệ thống gửi lại cùng PAY-7001 với MSG-02.
- 09:14: ngân hàng xác nhận đã tiếp nhận lệnh gốc.
- 09:15: tài khoản có một hold 120 triệu.
- 09:30: chưa có bút toán Ghi Nợ trên sao kê intraday.

Kết quả đối soát:

- Một payment ID PAY-7001.
- Hai message ID MSG-01, MSG-02.
- Một hold 120 triệu.
- Chưa có debit posted theo bằng chứng 09:30.
- Trạng thái: PENDING_BANK/UNKNOWN về kết quả cuối, không được đánh dấu failed.
- Hành động: tiếp tục tra cứu cùng payment ID; không gửi lệnh mới.

Khi ngân hàng xác nhận lệnh bị từ chối và hold được release, cập nhật REJECTED_CONFIRMED. Nếu sau đó có debit posted, chuyển trạng thái DEBIT_POSTED và theo dõi settlement.

### 7.2. Ví dụ hai lệnh hợp lệ cùng số tiền

Doanh nghiệp lập:

- PAY-7002: chuyển 80 triệu VND cho nhà cung cấp X.
- PAY-7003: chuyển 80 triệu VND cho nhà cung cấp X.

Hai lệnh có ID riêng, hai lần phê duyệt riêng và hai booking reference riêng. Cả hai được ngân hàng chấp nhận.

Kết quả:

- Tổng tiền ghi Nợ: 160 triệu VND.
- Có hai giao dịch kinh tế độc lập.
- Hạn mức ngày được tính cho cả hai theo quy tắc.
- Không gộp PAY-7003 thành retry của PAY-7002.
- Nếu một lệnh settlement thành công và một lệnh pending, hai dòng có trạng thái khác nhau.

### 7.3. Dấu hiệu nghi ngờ ghi Nợ trùng

- Cùng Payment ID nhưng có hai booking reference và hai debit.
- Cùng idempotency key nhưng tạo hai hold hoặc hai journal.
- Cùng giao dịch gốc nhưng hai lần trích phí.
- Hai debit có thời gian gần nhau nhưng không có hai instruction ID/phê duyệt riêng.
- Tổng debit vượt số tiền lệnh và phí hợp lệ.

Dấu hiệu chỉ tạo DUPLICATE_SUSPECT; cần xác minh sao kê, booking reference và nguồn ngân hàng trước khi đảo. Không đảo chỉ dựa trên hai dòng có cùng số tiền.

### 7.4. Dấu hiệu hai giao dịch hợp lệ

- Hai Payment ID khác nhau.
- Hai phiên bản nội dung/ủy quyền riêng.
- Hai phê duyệt đáp ứng mandate.
- Hai bank transaction ID/booking reference riêng.
- Hai lần Ghi Nợ khớp hai chỉ thị.
- Tổng số tiền nằm trong hạn mức và số dư được phép.

Hai lệnh riêng không tự động hợp lệ chỉ vì ID khác nhau; vẫn phải xác minh ý định khách hàng, quyền phê duyệt và bằng chứng ngân hàng.

## 8. Tác động lên ledger, hold và số dư khả dụng

Danh sách đối soát phải thể hiện tiền đang ở trạng thái nào. Ledger, hold và available không được gộp thành một số.

### 8.1. Công thức minh họa

\[
Available=Ledger-Holds-Restrictions+EligibleOD
\]

Trong đó:

- Ledger: số dư đã ghi sổ.
- Holds: khoản giữ tiền chưa chuyển thành debit posted.
- Restrictions: các khoản phong tỏa/hạn chế khác chưa nằm trong Holds.
- EligibleOD: hạn mức thấu chi còn khả dụng và được phép dùng.

Nếu một pending debit đã được phản ánh trong hold, không trừ nó lần nữa. Khi hold chuyển thành debit posted, phải giảm hold tương ứng để không làm available giảm hai lần.

### 8.2. Ví dụ chuyển từ hold sang posted

Tài khoản có:

- Ledger: 500 triệu.
- Hold cho PAY-7001: 120 triệu.
- Restrictions khác: 0.
- OD: 0.

Khi chỉ hold:

\[
Available=500-120=380\ \text{triệu}
\]

Khi giao dịch được ghi Nợ 120 triệu:

- Ledger giảm còn 380 triệu.
- Hold được giải phóng/tiêu thụ theo trạng thái.
- Available vẫn là 380 triệu nếu không có giao dịch khác.

Nếu vừa giữ hold 120 triệu vừa trừ debit 120 triệu vào phép tính available mà không giải phóng hold, available sẽ sai còn 260 triệu.

### 8.3. Giao dịch bị từ chối

Nếu lệnh bị từ chối trước khi Ghi Nợ:

- Ledger không thay đổi.
- Hold được giải phóng sau xác nhận cuối.
- Available tăng lại bằng số hold được release.
- Phí chỉ thu nếu biểu phí có căn cứ thu cho tình huống từ chối.

Không giải phóng hold khi chỉ có timeout hoặc chưa có xác nhận ngân hàng.

### 8.4. Giao dịch bị trả lại sau khi ghi Nợ

Nếu lệnh đã Ghi Nợ 40 triệu và sau đó được return:

- Debit gốc vẫn nằm trong lịch sử.
- Có một sự kiện return riêng.
- Khi tiền hoàn được ghi Có, ledger tăng 40 triệu hoặc số thực hoàn theo bằng chứng.
- Phí return/đại lý được theo dõi riêng.
- Trạng thái giao dịch gốc chuyển RETURNED/RETURN_PARTIAL theo quy tắc.

Không xóa debit gốc hoặc ghi đè trạng thái thành “chưa từng giao dịch”.

## 9. Thực hành: dữ liệu đầu vào và yêu cầu lập danh sách

Phần này đưa một bộ dữ liệu giả định cho một ngày nghiệp vụ để người học lập danh sách các giao dịch cần đối soát. Tất cả tài khoản dùng VND, thời gian theo ICT, số tiền chưa bao gồm phí trừ khi nêu rõ. Không giả định giao dịch đã settlement nếu dữ kiện chỉ cho biết accepted hoặc debit posted.

### 9.1. Bối cảnh tài khoản

Doanh nghiệp ABC có tài khoản thanh toán AC-001 tại ngân hàng. Đầu ngày 15/12/2026:

- Số dư ledger đầu ngày: 500.000.000 VND.
- Hold đầu ngày: 0 VND.
- Phong tỏa khác: 0 VND.
- Hạn mức thấu chi đủ điều kiện: 0 VND.
- Hạn mức chuyển tiền ngày: 500.000.000 VND.
- Cut-off chuyển tiền nội địa: 17:00 ICT.
- Snapshot sao kê intraday gần nhất: 10:00 ICT.
- Quy tắc trong bài: một debit chỉ được tính vào ledger khi có booking; hold chỉ ảnh hưởng available; return phải có bút toán Ghi Có riêng.
- Ngân hàng cho phép tra cứu theo Payment ID/End-to-End ID và booking reference.

### 9.2. Dữ liệu các lệnh

| Payment ID | Message ID | Thời điểm gửi | Người nhận | Số tiền | Thông tin phản hồi ban đầu |
|---|---|---|---|---:|---|
| PAY-7001 | MSG-01 | 09:05 | Nhà cung cấp A | 120.000.000 | Timeout lúc 09:06; retry MSG-02 lúc 09:12 cùng Payment ID. |
| PAY-7002 | MSG-03 | 09:10 | Nhà cung cấp X | 80.000.000 | Accepted lúc 09:11; chưa nhận settlement confirmation. |
| PAY-7003 | MSG-04 | 09:13 | Nhà cung cấp X | 80.000.000 | Payment ID khác PAY-7002; phê duyệt riêng. |
| PAY-7004 | MSG-05 | 09:20 | Nhà cung cấp B | 50.000.000 | Bank rejected lúc 09:22 do thông tin người nhận không hợp lệ. |
| PAY-7005 | MSG-06 | 09:25 | Nhà cung cấp C | 40.000.000 | Đã debit posted; sau đó có return reference lúc 09:50. |
| PAY-7006 | MSG-07 | 09:40 | Nhà cung cấp D | 60.000.000 | Timeout; chưa có bank transaction ID trong phản hồi kênh. |

### 9.3. Bằng chứng ngân hàng và tài khoản tại 10:00

| Payment ID | Bằng chứng tài khoản/ngân hàng | Trạng thái có thể xác nhận tại 10:00 |
|---|---|---|
| PAY-7001 | Một hold 120.000.000; chưa có debit booking; ngân hàng trả accepted khi tra cứu theo Payment ID lúc 09:30 nhưng chưa có kết quả cuối. | Đã tiếp nhận và đang xử lý; chưa có debit posted. |
| PAY-7002 | Sao kê intraday có debit 80.000.000, booking BK-702; clearing report chưa có trạng thái cuối. | Debit posted; settlement còn pending/unknown. |
| PAY-7003 | Sao kê có debit 80.000.000, booking BK-703; clearing report báo settled. | Giao dịch độc lập đã settlement theo bằng chứng. |
| PAY-7004 | Bank rejection reference RJ-704; hold đã release; không có debit trên sao kê. | Rejected confirmed, không có debit. |
| PAY-7005 | Debit booking BK-705 40.000.000 và credit return booking RT-705 40.000.000; return reference liên kết PAY-7005. | Đã ghi Nợ rồi được trả lại; cần đối chiếu phí nếu có. |
| PAY-7006 | Không có ACK, không có hold và chưa thấy debit; báo cáo ngân hàng cập nhật đến 09:45, không có giao dịch tương ứng. | Chưa đủ bằng chứng kết luận; phạm vi tra cứu mới đến 09:45. |

### 9.4. Yêu cầu thực hành

Từ dữ liệu trên, lập một reconciliation register có tối thiểu các cột:

- Case ID.
- Payment ID và các Message ID.
- Số tiền/đồng tiền.
- Bank status.
- Debit/hold/return status.
- Evidence available và evidence còn thiếu.
- Reconciliation status.
- Tác động ledger/available.
- Next action.
- Owner.
- Due time/SLA.
- Resolution reference khi đóng.

Phân loại từng lệnh thành một trong các trạng thái: UNKNOWN, PENDING_BANK, DEBIT_POSTED_SETTLEMENT_PENDING, SETTLED, REJECTED_CONFIRMED hoặc RETURNED. Không kết luận PAY-7006 thất bại chỉ vì báo cáo lúc 09:45 chưa có giao dịch.

### 9.5. Bảng reconciliation register mẫu đã điền

| Case | Payment/Message | Amount | Kết quả ngân hàng | Ledger/hold | Trạng thái đối soát | Hành động tiếp theo |
|---|---|---:|---|---|---|---|
| REC-701 | PAY-7001 / MSG-01, MSG-02 | 120.000.000 | Accepted; chưa có kết quả cuối | Hold 120m; chưa debit | PENDING_BANK | Tra cứu cùng Payment ID; không gửi lệnh mới; kiểm tra hold và kết quả cuối. |
| REC-702 | PAY-7002 / MSG-03 | 80.000.000 | Accepted; clearing chưa có kết quả cuối | Debit BK-702 đã posted | DEBIT_POSTED_SETTLEMENT_PENDING | Tra clearing/đối tác; không trừ khách lần hai; theo dõi settlement. |
| REC-703 | PAY-7003 / MSG-04 | 80.000.000 | Settled | Debit BK-703 đã posted | SETTLED | Đối chiếu beneficiary/fee theo phạm vi dịch vụ rồi đóng. |
| REC-704 | PAY-7004 / MSG-05 | 50.000.000 | Rejected RJ-704 | Không debit; hold đã release | REJECTED_CONFIRMED | Xác nhận không có booking; đóng và thông báo lý do. |
| REC-705 | PAY-7005 / MSG-06 | 40.000.000 | Đã return RT-705 | Debit 40m và credit return 40m | RETURNED | Đối chiếu net, phí return và journal; đóng khi số dư khớp. |
| REC-706 | PAY-7006 / MSG-07 | 60.000.000 | Không ACK; dữ liệu ngân hàng chỉ đến 09:45 | Không hold; chưa thấy debit | UNKNOWN | Tra cứu lại sau watermark mới; hỏi ngân hàng theo mã nguồn; không gửi lại khi chưa kết luận. |

Bảng trên là một kết quả làm việc mẫu tại snapshot 10:00. Nếu bằng chứng đến sau 10:00 làm thay đổi trạng thái, phải cập nhật trạng thái hiện tại và giữ lịch sử snapshot/case.

## 10. Tính lại ledger và available trong bài thực hành

Từ dữ liệu tại 10:00, giả sử không có giao dịch nào khác ngoài sáu lệnh đã nêu.

### 10.1. Ledger

Các debit đã posted:

- PAY-7002: 80 triệu.
- PAY-7003: 80 triệu.
- PAY-7005: 40 triệu.

Return của PAY-7005 đã Ghi Có 40 triệu.

\[
Ledger_{10:00}=500-80-80-40+40=340\ \text{triệu VND}
\]

PAY-7001 mới có hold, chưa debit. PAY-7004 bị rejected và không có debit. PAY-7006 chưa có bằng chứng debit. Vì vậy không đưa các khoản đó vào ledger.

### 10.2. Hold và available

Hold còn hiệu lực theo dữ kiện:

- PAY-7001: 120 triệu.
- PAY-7004: 0 vì đã release.
- PAY-7006: 0 theo dữ liệu hiện có.

\[
Available_{10:00}=340-120=220\ \text{triệu VND}
\]

Đây là available theo giả định không có restriction hoặc OD khác. Nếu ngân hàng cung cấp số dư khả dụng khác, phải đối chiếu thêm hold ngoài danh sách, giao dịch pending khác và quy tắc sản phẩm.

### 10.3. Hạn mức chuyển tiền ngày

Theo giả định, hạn mức ngày tính giao dịch đã debit và lệnh accepted/held đang chiếm hạn mức; lệnh rejected không tiêu thụ hạn mức. Với giao dịch đã return, việc có khôi phục hạn mức hay không phụ thuộc chính sách sản phẩm. Để minh họa, tách tổng debit/hold gộp khỏi phần hạn mức được khôi phục:

- PAY-7001 đang accepted/held: 120 triệu.
- PAY-7002 đã debit: 80 triệu.
- PAY-7003 đã debit: 80 triệu.
- PAY-7004 rejected: 0.
- PAY-7005 returned: debit gốc 40 triệu đã phát sinh và credit return 40 triệu đã ghi sổ; chỉ khôi phục 40 triệu hạn mức nếu chính sách cho phép và return đã được xác nhận.
- PAY-7006 unknown chưa có bằng chứng accepted/hold: chưa xác định có chiếm hạn mức hay không; cần tra cứu.

Tổng debit/hold gộp của các lệnh đã biết là 320 triệu VND (120 + 80 + 80 + 40). Nếu chính sách khôi phục hạn mức khi PAY-7005 được return toàn bộ, mức sử dụng ròng còn 280 triệu VND; nếu không khôi phục, vẫn tính 320 triệu VND. PAY-7006 chưa xác định nên chưa thể chốt tổng sử dụng cuối cùng. Không kết luận hạn mức còn lại chỉ từ ledger nếu các lệnh accepted/pending cũng tiêu thụ hạn mức.

## 11. Hành động theo từng kết quả đối soát

### 11.1. Kết quả thành công và đã ghi Nợ

- Cập nhật booking reference và posting date/value date.
- Xác nhận hold đã chuyển trạng thái/được release đúng.
- Kiểm tra số tiền, phí và đồng tiền.
- Nếu settlement còn pending, giữ theo dõi clearing riêng.
- Không tạo lại payment hoặc debit.

### 11.2. Ngân hàng xác nhận rejected

- Lưu rejection code và thời điểm.
- Xác nhận không có debit booking; nếu có debit trước đó, phải có bút toán hoàn/return.
- Xác nhận hold đã release.
- Xác định phí xử lý thất bại có được phép thu không.
- Đóng case rejected khi ledger/available đã khớp.
- Nếu khách muốn gửi lại, tạo lệnh mới theo quy trình, kiểm tra lại quyền, số dư và hạn mức.

### 11.3. Giao dịch vẫn pending

- Giữ case PENDING_BANK/UNKNOWN.
- Tra cứu theo Payment ID/End-to-End ID.
- Kiểm tra hold và ledger ở snapshot mới nhất.
- Theo dõi tuổi khoản và SLA.
- Không gửi payment ID mới chỉ để nhận phản hồi.
- Chỉ chuyển sang success/rejected khi có bằng chứng kết luận.

### 11.4. Phát hiện debit trùng

- Tạm dừng xử lý tự động đối với khoản nghi trùng.
- So sánh Payment ID, idempotency key, booking reference và phê duyệt.
- Xác định một hay hai chỉ thị kinh tế.
- Nếu cùng một chỉ thị có hai debit, mở case duplicate và lấy xác nhận ngân hàng.
- Thực hiện reversal/refund theo thẩm quyền, liên kết bút toán gốc.
- Kiểm tra phí/thuế liên quan.
- Đối chiếu số dư sau điều chỉnh và thông báo theo quy trình.

Không đảo một debit chỉ vì có cùng số tiền và người nhận với giao dịch khác.

### 11.5. Return sau settlement

- Lưu return reference và reason code.
- Đối chiếu số tiền return với debit gốc.
- Kiểm tra phí ngân hàng/đại lý có bị khấu trừ không.
- Ghi nhận credit return riêng.
- Cập nhật trạng thái giao dịch gốc RETURNED hoặc PARTIALLY_RETURNED.
- Nếu số tiền return khác debit, giữ phần chênh lệch trong case riêng.
- Không xóa lịch sử debit gốc.

## 12. Phân công xử lý và thời hạn tra soát

Mỗi case cần một owner chịu trách nhiệm đến khi có kết luận. Các đơn vị có thể tham gia gồm Payment Operations, Reconciliation, chi nhánh, kế toán, Treasury, bộ phận kết nối ngân hàng và ngân hàng đối tác.

| Vai trò | Trách nhiệm |
|---|---|
| Payment Operations | Tra cứu trạng thái lệnh, message, Payment ID và phản hồi ngân hàng. |
| Reconciliation | Ghép sao kê, booking, clearing, hold và GL/subledger; quản lý case. |
| Branch/Relationship team | Xác minh chỉ thị khách hàng, thông tin beneficiary và trao đổi với khách theo quy trình. |
| Treasury/Settlement | Tra cứu clearing, nostro và trạng thái settlement. |
| Finance/Accounting | Kiểm tra journal, phí, thuế, reversal và số dư GL. |
| IT/Channel support | Cung cấp log kỹ thuật, message trace và trạng thái truyền. |
| Supervisor | Phê duyệt điều chỉnh, escalation và đóng ngoại lệ trọng yếu. |

### 12.1. Trường quản lý tuổi khoản

Nên lưu:

- Detected at.
- Last evidence at.
- Last bank query at.
- Last customer/contact update at.
- Next action due.
- SLA deadline.
- Aging bucket.
- Escalation level.
- Owner và backup owner.

Có thể chia nhóm tuổi khoản minh họa: dưới 15 phút, 15–60 phút, 1–4 giờ, quá 4 giờ và qua ngày. Ngưỡng thực tế phải theo SLA của kênh, hệ thống thanh toán và loại giao dịch. Một lệnh chuyển quốc tế có thể có thời gian xử lý khác chuyển nội bộ.

### 12.2. Escalation

Escalate khi:

- Không có phản hồi ngân hàng trong SLA.
- Có debit nhưng không tìm thấy booking/settlement.
- Có hai debit cho cùng payment ID.
- Hold còn tồn tại sau khi ngân hàng xác nhận rejected/cancelled.
- Số dư GL/subledger không khớp.
- Giao dịch gần cut-off hoặc cuối ngày vẫn unknown.
- Có nguy cơ khách gửi lại lệnh làm phát sinh debit thứ hai.
- Giá trị giao dịch vượt ngưỡng trọng yếu do ngân hàng/doanh nghiệp quy định.

## 13. Đối soát cuối ngày và chuyển tiếp giao dịch treo

Đóng ngày không có nghĩa mọi giao dịch đều phải được ép thành success hoặc failed. Những giao dịch chưa rõ cần được chuyển tiếp có kiểm soát.

### 13.1. Danh sách pending/unknown khi đóng ngày

Mỗi dòng chuyển tiếp phải có:

- Case ID và Payment ID.
- Số tiền/đồng tiền.
- Tài khoản nguồn/đích.
- Các Message ID và bank reference.
- Trạng thái bank/channel/ledger/hold/settlement.
- Bằng chứng mới nhất và thời điểm dữ liệu.
- Số dư ledger/available liên quan.
- Hành động đã thực hiện và còn thiếu.
- Owner, escalation và hạn xử lý ngày kế tiếp.

### 13.2. Không tự giải phóng hold khi đóng ngày

Nếu lệnh vẫn được ngân hàng tiếp nhận và đang xử lý, hold có thể cần tiếp tục tồn tại qua ngày. Chỉ giải phóng khi có xác nhận từ chối/hủy hoặc căn cứ theo quy trình. Nếu hold hết hạn theo sản phẩm nhưng giao dịch vẫn pending, phải có quy tắc xử lý riêng để tránh vừa giải phóng tiền vừa để ngân hàng thực hiện lệnh.

### 13.3. Đối soát sổ cuối ngày

Kiểm tra:

- Tổng debit/credit theo sao kê.
- Ledger opening + credit posted - debit posted + adjustments = closing ledger.
- Tổng hold theo hold report.
- Available theo quy tắc tài khoản.
- Clearing/nostro và giao dịch settlement chưa xong.
- Return/reversal.
- Phí và thuế.
- Danh sách unknown/pending.
- Case duplicate suspect.
- Journal GL/subledger.

Không đưa giao dịch pending vào ledger nếu chưa posted. Không bỏ giao dịch pending khỏi danh sách chỉ vì chưa có bút toán.

### 13.4. Chuyển ngày

Khi mở ngày mới, giữ nguyên liên kết Payment ID, hold ID và case ID. Cập nhật snapshot, business date, tuổi khoản và SLA tiếp tục. Không tạo case mới cho cùng payment chỉ vì ngày đã thay đổi.

## 14. Tải cao, độ trễ và tính đúng của số dư

Khi nhiều giao dịch cùng phát sinh hoặc nhiều nguồn gửi thông điệp không đồng bộ, danh sách đối soát phải tránh mất giao dịch, ghi trùng và kết luận sai.

### 14.1. Một giao dịch nhiều thông điệp

Các retry có thể có Message ID khác nhau nhưng cùng Payment ID/idempotency key. Cần nhóm các thông điệp về một giao dịch gốc. Nếu ngân hàng gửi nhiều trạng thái cập nhật, lưu lịch sử trạng thái và dùng phiên bản/thời điểm có thẩm quyền.

### 14.2. Hai giao dịch hợp lệ cùng số tiền

Hai Payment ID riêng có thể cùng số tiền, tài khoản nguồn, beneficiary và thời điểm. Không loại một dòng bằng fuzzy match đơn giản. Kiểm tra phê duyệt và bank booking reference của từng lệnh.

### 14.3. Hai lệnh đồng thời cùng sử dụng số dư

Nếu hai lệnh riêng cùng trích tài khoản, việc giữ tiền phải phản ánh nhất quán. Không để hai lệnh cùng đọc available cũ rồi cùng được chấp nhận vượt số dư. Danh sách đối soát cần ghi hold từng lệnh và thời điểm tạo/release.

### 14.4. Thông điệp đến sai thứ tự

Ví dụ debit advice đến trước accepted response, return message đến trước khi báo cáo settlement được cập nhật, hoặc snapshot số dư đến trước transaction detail. Dùng mã tham chiếu và source timestamp để liên kết; không lấy thứ tự nhận thông điệp làm thứ tự sự kiện kinh tế nếu nguồn cung cấp event time.

### 14.5. SLA và chỉ số theo dõi

Cần thống nhất SLA cho:

- Phát hiện timeout/unknown.
- Tra cứu trạng thái ngân hàng.
- Nhận và cập nhật sao kê intraday.
- Ghép payment với booking/hold/clearing.
- Xử lý duplicate suspect.
- Giải phóng hold sau rejection/cancellation.
- Cập nhật return/reversal.
- Đối soát cuối ngày.
- Chuyển tiếp case qua ngày mới.

Theo dõi P95/P99 thời gian từ timeout đến có kết luận, tuổi case, tỷ lệ case quá SLA, số debit chưa ghép, số hold không có payment, số duplicate suspect, số case qua ngày, số sai lệch ledger/available và tỷ lệ case đóng có đủ bằng chứng. Ngưỡng cụ thể do ngân hàng/doanh nghiệp thỏa thuận theo kênh và mức độ rủi ro.

## 15. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Timeout nhưng ngân hàng đã nhận | Channel không có phản hồi, bank query trả accepted. | Giữ một payment gốc; không gửi lệnh mới; tiếp tục theo dõi. |
| Không tìm thấy lệnh ở nguồn dữ liệu còn stale | Query không có kết quả nhưng watermark cũ. | Chưa kết luận failed; truy vấn lại khi dữ liệu mới. |
| Debit posted nhưng settlement pending | Sao kê có debit, clearing chưa có kết quả. | Theo dõi settlement riêng; không trừ khách lần hai. |
| Accepted nhưng chưa có hold/debit | Ngân hàng nhận lệnh nhưng chưa cập nhật tài khoản. | Giữ pending; xác định thời điểm dự kiến hold/posting. |
| Hold tồn tại nhưng không có payment reference | Available giảm, không tìm được lệnh. | Tra hold ID và nguồn tạo hold; không tự release. |
| Rejected nhưng vẫn còn hold | Có rejection reference nhưng hold chưa release. | Tra ngân hàng; release khi đủ xác nhận và quyền. |
| Cùng Payment ID có hai debit | Hai booking reference cùng trỏ về một lệnh. | Duplicate suspect; xác minh rồi reversal/refund theo thẩm quyền. |
| Hai Payment ID giống nội dung | Hai lệnh riêng cùng amount/beneficiary. | Kiểm tra phê duyệt và booking; giữ cả hai nếu hợp lệ. |
| Message ID khác nhưng Payment ID giống | Nhiều lần truyền cùng lệnh. | Nhóm về một payment; chỉ một tác động kinh tế. |
| Payment ID khác nhưng idempotency key giống | Dữ liệu nguồn không nhất quán. | Manual review; xác minh khóa và lịch sử phiên bản. |
| Debit đã ghi nhưng không có ACK | Phản hồi mất sau khi posting. | Dùng sao kê/booking làm bằng chứng debit; tra settlement nếu cần. |
| Có credit return nhưng không tìm thấy debit gốc | Return reference thiếu liên kết. | Tra bank reference, suspense/clearing và tạo case ghép thủ công. |
| Return một phần | Số tiền return nhỏ hơn debit gốc. | Theo dõi số tiền còn lại, phí và trạng thái partial return. |
| Phí bị thu hai lần do retry | Cùng fee event có hai debit. | Đối chiếu fee event; hoàn/đảo khoản trùng có phê duyệt. |
| Phí hai lệnh độc lập bị gộp nhầm | Hai Payment ID và hai fee event riêng. | Ghi nhận phí từng lệnh theo biểu phí. |
| Sao kê và hệ thống lệnh khác ngày | Posting date/value date hoặc múi giờ khác. | Đối chiếu cả timestamp và ngày giá trị; không ghép chỉ theo ngày. |
| Snapshot đến trước giao dịch | Số dư đã bao gồm debit nhưng transaction detail chưa về. | Dùng watermark/snapshot sequence để tránh trừ hai lần. |
| Clearing treo qua ngày | Debit đã có nhưng chưa có settlement. | Chuyển tiếp case, owner và tuổi khoản; đối chiếu ngày kế tiếp. |
| Nhiều case cho cùng payment | Các nguồn phát hiện cùng một giao dịch. | Hợp nhất về một case gốc, giữ liên kết nguồn phát hiện. |
| Giao dịch gần cut-off chưa rõ | Không rõ bank received time. | Giữ unknown; xác minh timestamp/kênh trước khi phân loại ngày. |
| Hệ thống đối soát bị chậm khi tải cao | Nhiều giao dịch chưa ghép hoặc trạng thái stale. | Ưu tiên theo giá trị/rủi ro/SLA; không bỏ qua giao dịch chưa xử lý. |

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc lập danh sách và xử lý giao dịch chưa rõ kết quả. Trạng thái ngân hàng, nguồn bằng chứng, SLA và quy tắc giải phóng hold phải được cấu hình theo hợp đồng/kênh cụ thể.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Lệnh gửi đi bị timeout và chưa có phản hồi. | Tạo case UNKNOWN; lưu Payment ID, Message ID, thời gian và owner; không kết luận failed. |
| AC-02 | Cùng Payment ID được gửi lại với Message ID khác. | Gộp về một giao dịch kinh tế; lưu mọi Message ID; không tạo debit/hold lần hai. |
| AC-03 | Hai Payment ID riêng có cùng tài khoản, người nhận và số tiền. | Giữ hai case/giao dịch riêng; xác minh phê duyệt và booking riêng, không loại theo nội dung giống nhau. |
| AC-04 | Ngân hàng trả accepted nhưng chưa có posting. | Trạng thái PENDING_BANK; không ghi nhận ledger debit; theo dõi hold nếu có. |
| AC-05 | Tài khoản nguồn có hold nhưng chưa có debit. | Ledger giữ nguyên; available giảm theo hold; hiển thị hold ID và trạng thái. |
| AC-06 | Có debit booking trên sao kê nhưng kênh timeout. | Ghi nhận debit posted theo booking; không gửi lại; settlement theo dõi riêng nếu chưa rõ. |
| AC-07 | Có debit posted nhưng clearing chưa settled. | Phân loại DEBIT_POSTED_SETTLEMENT_PENDING; không đánh dấu settled. |
| AC-08 | Ngân hàng xác nhận rejected và không có debit. | REJECTED_CONFIRMED; kiểm tra hold release và phí trước khi đóng. |
| AC-09 | Rejected nhưng hold chưa release. | Giữ case mở; tra cứu/release theo xác nhận; available chỉ tăng khi hold thực sự được giải phóng. |
| AC-10 | Giao dịch đã debit rồi được return toàn bộ. | Giữ debit gốc, ghi credit return riêng; trạng thái RETURNED và số dư net đúng. |
| AC-11 | Giao dịch chỉ return một phần. | Ghi số tiền return thực tế; giữ phần còn lại trong case; không đánh dấu returned toàn bộ. |
| AC-12 | Cùng Payment ID có hai debit booking. | Gắn DUPLICATE_SUSPECT; yêu cầu xác minh; chỉ reversal/refund sau phê duyệt. |
| AC-13 | Hai Payment ID riêng được ngân hàng thực hiện. | Ghi nhận hai debit hợp lệ và cộng hạn mức hai lần theo quy tắc. |
| AC-14 | Ngân hàng gửi lại cùng transaction advice. | Không tạo bút toán hoặc giảm available lần hai. |
| AC-15 | Sao kê intraday chưa cập nhật đến thời điểm hiện tại. | Hiển thị source_as_of/freshness; không dùng “không tìm thấy” làm bằng chứng thất bại. |
| AC-16 | Hold chuyển thành debit posted. | Giảm hold tương ứng và giảm ledger; available không bị trừ hai lần. |
| AC-17 | Lệnh rejected trước posting, hold được release. | Ledger không đổi; available tăng đúng số hold được release. |
| AC-18 | Lệnh chưa có bank reference nhưng có End-to-End ID. | Tra cứu theo ID được hỗ trợ; lưu phạm vi và thời điểm truy vấn. |
| AC-19 | Một giao dịch có nhiều nguồn phát hiện. | Hợp nhất về một case gốc, giữ liên kết từng nguồn và lịch sử. |
| AC-20 | Hai booking cùng amount nhưng một booking thuộc Payment ID khác. | Ghép theo reference; không kết luận duplicate chỉ từ số tiền. |
| AC-21 | Payment ID khác nhưng idempotency key giống. | Chuyển manual review; không tự gộp hoặc phát hành lệnh mới trước xác minh. |
| AC-22 | Giao dịch pending qua ngày nghiệp vụ. | Chuyển tiếp case, hold, owner, tuổi khoản và SLA; không reset trạng thái. |
| AC-23 | Giao dịch unknown gần cut-off. | Lưu timestamp/múi giờ; tra cứu bank received time; không tự phân loại thành công/thất bại. |
| AC-24 | Return reference không tìm được debit gốc. | Tạo case ghép thủ công, tra clearing/suspense và không ghi nhận trùng tiền về. |
| AC-25 | Phí thu hai lần cho cùng fee event. | Duplicate suspect; đối chiếu và hoàn/đảo khoản trùng theo thẩm quyền. |
| AC-26 | Hai lệnh độc lập có hai fee event. | Ghi nhận phí riêng theo biểu phí; không gộp vì cùng số tiền. |
| AC-27 | Ledger 500m, posted debit 200m, posted return 40m, hold 120m. | Ledger 340m; available 220m nếu không có restriction/OD khác. |
| AC-28 | Nhiều giao dịch đồng thời cùng trích tài khoản. | Không vượt available/hạn mức; mỗi hold/debit gắn đúng Payment ID. |
| AC-29 | Tải cao làm tăng tuổi case và độ trễ đối soát. | P95/P99, stale feed, case quá SLA và debit chưa ghép được theo dõi/cảnh báo. |
| AC-30 | Đóng case cuối ngày. | Có kết luận, bằng chứng, ledger/hold/clearing khớp, owner và resolution reference; unknown còn lại được chuyển tiếp. |

Mỗi ca nghiệm thu cần lưu Case ID, Payment ID, End-to-End ID, idempotency key, Message ID(s), bank transaction ID, booking reference, tài khoản nguồn/đích, số tiền/đồng tiền, timestamps, posting/value/settlement date, hold ID, ledger/available trước-sau, trạng thái các nguồn, evidence reference, owner, SLA và resolution code. Với retry, phải chứng minh nhiều lần truyền cùng một lệnh chỉ tạo một tác động tài chính. Với hai lệnh hợp lệ, phải chứng minh mỗi lệnh có ID và phê duyệt riêng, có booking riêng và làm biến động số dư đúng theo kết quả.

## 17. Checklist lập danh sách đối soát

- Giao dịch được phát hiện từ nguồn nào?
- Payment/Instruction ID và End-to-End ID là gì?
- Các Message ID nào thuộc cùng lệnh gốc?
- Idempotency key có ổn định qua các lần retry không?
- Có bank transaction ID/booking reference chưa?
- Tài khoản nguồn và beneficiary đã khớp chưa?
- Số tiền, đồng tiền, phí và ngày giá trị có đúng không?
- Thời điểm gửi, nhận, accepted và posting là khi nào?
- Nguồn dữ liệu mới nhất có watermark/as-of rõ không?
- Ngân hàng đã nhận lệnh chưa?
- Có hold không, hold ID và số tiền bao nhiêu?
- Ledger đã bị Ghi Nợ chưa?
- Clearing/settlement đã hoàn tất chưa?
- Có return/reversal hoặc credit hoàn lại chưa?
- Đây là retry cùng Payment ID hay hai Payment ID riêng?
- Có dấu hiệu duplicate debit/fee/hold không?
- Available đã tính hold đúng một lần chưa?
- Hạn mức ngày có tính lệnh pending/accepted theo quy tắc không?
- Evidence gap còn lại là gì?
- Case đang ở trạng thái nào và vì sao?
- Next action cụ thể là gì?
- Ai là owner và backup?
- Due time/SLA và tuổi khoản là bao nhiêu?
- Có cần escalation hoặc manual review không?
- Điều kiện đóng case đã đạt chưa?

Danh sách giao dịch chưa rõ kết quả phải theo dõi một giao dịch kinh tế gốc qua nhiều thông điệp và nhiều nguồn bằng chứng. Accepted, held, posted, settled, rejected và returned là các trạng thái khác nhau; timeout chỉ cho biết chưa nhận được phản hồi, không chứng minh giao dịch thất bại. Một retry cùng Payment ID chỉ được tạo một tác động tài chính, còn hai Payment ID độc lập có phê duyệt riêng phải được đối chiếu như hai giao dịch hợp lệ dù cùng số tiền và người nhận. Case chỉ được đóng khi bằng chứng ngân hàng, sao kê, hold, clearing và số dư ledger/available khớp; các khoản unknown phải có owner, tuổi khoản và kế hoạch tra soát khi chuyển ngày.

