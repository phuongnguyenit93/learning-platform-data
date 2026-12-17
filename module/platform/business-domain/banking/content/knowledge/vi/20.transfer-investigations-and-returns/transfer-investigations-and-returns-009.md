# Nhiều yêu cầu tra soát cùng liên quan một giao dịch gốc

Một giao dịch chuyển tiền có thể phát sinh nhiều yêu cầu tra soát trong suốt vòng đời. Người gửi hỏi vì tài khoản đã bị ghi Nợ nhưng người hưởng chưa nhận tiền; người hưởng đồng thời hỏi ngân hàng nhận vì chưa thấy ghi Có; ngân hàng gửi yêu cầu ngân hàng nhận xác minh; ngân hàng trung gian yêu cầu bổ sung dữ liệu; hoặc khách hàng gửi lại yêu cầu trước đó vì chưa nhận được phản hồi. Các yêu cầu này có thể cùng nói về một khoản chuyển tiền, nhưng không nhất thiết có cùng câu hỏi, cùng người yêu cầu hoặc cùng kết quả cần xử lý.

Ngân hàng phải quản lý **một giao dịch gốc và nhiều hồ sơ/yêu cầu tra soát liên quan**. Mỗi yêu cầu cần có mã riêng, người yêu cầu, phạm vi câu hỏi, bằng chứng, thời hạn và trạng thái xử lý riêng; đồng thời phải liên kết với mã giao dịch gốc để các đơn vị nhìn thấy lịch sử chung. Kết quả xác minh về giao dịch gốc có thể được tái sử dụng cho các yêu cầu cùng nội dung, nhưng quyết định trả lời, cung cấp thông tin hoặc hoàn trả vẫn phải xét đúng người có quyền và phạm vi từng yêu cầu.

Điểm kiểm soát quan trọng nhất là **không để nhiều yêu cầu tra soát tạo ra nhiều lần hoàn tiền cho cùng một nghĩa vụ**. Việc mở thêm hồ sơ, gửi lại yêu cầu hoặc có nhiều bên cùng khiếu nại không làm tăng số tiền phải hoàn. Ngược lại, không được gộp mọi yêu cầu về một giao dịch thành một yêu cầu duy nhất rồi bỏ sót câu hỏi độc lập, ví dụ một yêu cầu hỏi trạng thái thanh toán và một yêu cầu khác tranh chấp phí.

## 1. Phân biệt giao dịch gốc, yêu cầu tra soát và vụ việc tra soát

| Đối tượng | Ý nghĩa nghiệp vụ | Định danh cần có |
|---|---|---|
| Giao dịch gốc (original transaction) | Lệnh chuyển tiền đã được tạo và có vòng đời xử lý riêng | Mã lệnh, mã giao dịch, khóa idempotency, mã tham chiếu thanh toán |
| Yêu cầu tra soát (investigation request) | Một yêu cầu cụ thể của khách hàng, ngân hàng đối tác hoặc đơn vị nội bộ về giao dịch gốc | Mã yêu cầu, người gửi yêu cầu, kênh, thời điểm, loại câu hỏi và phạm vi |
| Vụ việc tra soát (case) | Hồ sơ quản lý một hoặc nhiều yêu cầu có liên quan, cùng tập bằng chứng và kết quả xác minh | Mã vụ việc/nhóm vụ việc, giao dịch gốc liên kết và chủ sở hữu xử lý |
| Tác vụ tra soát với đối tác | Yêu cầu xác minh được gửi đến ngân hàng gửi, ngân hàng nhận, trung gian hoặc hệ thống thanh toán | Mã thông điệp/tác vụ, đối tác, mã tham chiếu gốc, thời hạn và phản hồi |
| Quyết định xử lý | Kết luận nghiệp vụ đối với một yêu cầu hoặc một phần nghĩa vụ | Mã quyết định, căn cứ, người phê duyệt, phạm vi và số tiền |
| Giao dịch hoàn trả/điều chỉnh | Giao dịch tài chính phát sinh sau kết quả tra soát | Mã giao dịch hoàn/điều chỉnh, tham chiếu giao dịch gốc và quyết định |

### 1.1. Một giao dịch gốc có thể có nhiều yêu cầu độc lập

Ví dụ giao dịch `TRF-501` chuyển 12.000.000 đồng từ khách hàng A sang khách hàng B. Cùng ngày:

- A gửi yêu cầu hỏi vì sao tài khoản đã bị ghi Nợ nhưng B chưa xác nhận nhận tiền.
- B gửi yêu cầu hỏi ngân hàng nhận vì tài khoản chưa hiển thị khoản ghi Có.
- Bộ phận vận hành của ngân hàng gửi mở yêu cầu xác minh với ngân hàng nhận.
- Sau đó A gửi thêm yêu cầu về khoản phí bị thu.

Đây là nhiều yêu cầu với các câu hỏi khác nhau, cùng liên quan `TRF-501`. Ngân hàng có thể gom chúng vào một vụ việc chính để chia sẻ bằng chứng và tiến độ xử lý, nhưng vẫn phải giữ từng mã yêu cầu, người yêu cầu, quyền truy cập và kết quả trả lời riêng.

### 1.2. Gửi lại cùng yêu cầu không phải yêu cầu mới

Nếu A gửi lại đúng nội dung tra soát ban đầu vì chưa nhận được mã tiếp nhận hoặc phản hồi, ngân hàng cần nhận diện đây là lần gửi lại cùng yêu cầu. Hệ thống trả mã yêu cầu cũ và trạng thái hiện tại, không mở thêm một yêu cầu làm tăng số lượng vụ việc hoặc tạo thêm một nghĩa vụ hoàn trả.

Nếu A bổ sung câu hỏi mới, cung cấp bằng chứng mới hoặc khiếu nại một khoản phí khác, đó có thể là yêu cầu bổ sung hoặc yêu cầu con mới liên kết với giao dịch gốc. Không tự gộp chỉ vì cùng người gửi và cùng mã giao dịch.

### 1.3. Hai giao dịch gốc khác nhau không được gộp chỉ vì nội dung giống nhau

Hai lệnh chuyển riêng có thể cùng tài khoản nguồn, người hưởng, số tiền và ngày thực hiện. Nếu chúng có mã lệnh/mã tham chiếu và bằng chứng xác nhận riêng, mỗi giao dịch có hồ sơ tra soát và nghĩa vụ tài chính riêng. Không dùng CIF, số tiền hoặc tên người hưởng làm khóa duy nhất để gộp các yêu cầu.

## 2. Mô hình quản lý nhiều yêu cầu trên một giao dịch gốc

Ngân hàng nên có một hồ sơ giao dịch gốc làm điểm tham chiếu chung và các yêu cầu tra soát con liên kết đến hồ sơ đó. Một vụ việc có thể bao gồm nhiều nhóm yêu cầu: xác minh trạng thái, truy tìm tiền, tranh chấp người hưởng, tranh chấp phí, yêu cầu thu hồi, yêu cầu hoàn trả hoặc khiếu nại về thời gian xử lý.

```mermaid
flowchart TD
    T[Giao dịch gốc TRF-501] --> C[Vụ việc tra soát CASE-501]
    C --> R1[Yêu cầu A: xác minh đã ghi Có chưa]
    C --> R2[Yêu cầu B: người hưởng chưa nhận tiền]
    C --> R3[Yêu cầu ngân hàng gửi: truy tìm thanh toán]
    C --> R4[Yêu cầu A: tranh chấp phí]
    R1 --> E[Tập bằng chứng chung và riêng]
    R2 --> E
    R3 --> E
    R4 --> E
    E --> D[Kết quả xác minh giao dịch gốc]
    D --> P1[Phản hồi riêng cho từng yêu cầu]
    D --> P2[Quyết định xử lý tài chính nếu có]
    P2 --> X[Giao dịch hoàn trả/điều chỉnh có mã riêng]
    X --> Q[Đối soát một lần theo nghĩa vụ tài chính]
```

### 2.1. Hồ sơ giao dịch gốc là nguồn sự thật về dòng tiền

Hồ sơ gốc cần giữ nội dung lệnh đã được khách hàng xác nhận, tài khoản nguồn/đích, số tiền, đồng tiền, phí, người hưởng, thời điểm, xác thực/phê duyệt, mã tham chiếu và trạng thái từng chặng. Hồ sơ này liên kết với sổ phụ, bút toán, tài khoản clearing/trung gian và xác nhận của ngân hàng đối tác.

Không ghi đè trạng thái giao dịch gốc bằng trạng thái của một yêu cầu tra soát. Ví dụ, yêu cầu `OPEN` không có nghĩa giao dịch gốc vẫn `PROCESSING`; giao dịch có thể đã `COMPLETED` nhưng yêu cầu phí vẫn đang mở. Trạng thái giao dịch, trạng thái vụ việc và trạng thái từng yêu cầu phải được quản lý riêng.

### 2.2. Yêu cầu con giữ phạm vi riêng

Mỗi yêu cầu cần nêu rõ điều khách hàng/đối tác muốn biết hoặc muốn ngân hàng thực hiện. Ví dụ:

| Mã yêu cầu | Chủ thể | Câu hỏi/phạm vi | Kết quả cần trả |
|---|---|---|---|
| `INV-01` | Người gửi A | Lệnh đã được ngân hàng nhận và ghi Nợ chưa? | Thời điểm tiếp nhận, ghi Nợ và mã giao dịch |
| `INV-02` | Người hưởng B | Tiền đã được ghi Có vào tài khoản chưa? | Kết quả tại ngân hàng nhận và số tiền ghi Có |
| `INV-03` | Ngân hàng gửi | Ngân hàng nhận đã nhận/quyết toán khoản tiền chưa? | Xác nhận theo mã tham chiếu liên ngân hàng |
| `INV-04` | Người gửi A | Vì sao phí thực tế cao hơn phí hiển thị? | Cấu phần phí, đơn vị thu và căn cứ áp dụng |

Các yêu cầu có thể chia sẻ kết quả kỹ thuật về trạng thái chuyển tiền nhưng không nhất thiết chia sẻ toàn bộ dữ liệu khách hàng. Quyền cung cấp thông tin phải được xác định theo người yêu cầu, vai trò và căn cứ pháp lý/thỏa thuận.

### 2.3. Một kết quả xác minh có thể đóng một số yêu cầu nhưng không đóng tất cả

Nếu ngân hàng nhận xác nhận đã ghi Có 12.000.000 đồng, yêu cầu hỏi trạng thái ghi Có có thể được giải quyết. Tuy nhiên, yêu cầu tranh chấp phí vẫn cần đối chiếu biểu phí và bút toán phí; yêu cầu thu hồi tiền do chuyển nhầm người hưởng vẫn cần quyết định riêng. Không đóng toàn bộ vụ việc chỉ vì một câu hỏi đã có câu trả lời.

## 3. Nhận diện trùng lặp và liên kết yêu cầu

Nhiều kênh có thể gửi yêu cầu về cùng giao dịch: ứng dụng, quầy, tổng đài, email nghiệp vụ, ngân hàng đối tác hoặc hệ thống tra soát tự động. Ngân hàng phải phân biệt bản gửi lại của cùng yêu cầu, yêu cầu bổ sung và yêu cầu mới có phạm vi khác.

| Tình huống | Dấu hiệu | Cách xử lý |
|---|---|---|
| Retry cùng yêu cầu | Cùng mã yêu cầu/khóa idempotency, cùng người yêu cầu và nội dung | Trả mã yêu cầu cũ; ghi nhận lần gửi lại trong nhật ký |
| Yêu cầu bổ sung bằng chứng | Cùng yêu cầu gốc, thêm tài liệu hoặc thông tin mới | Bổ sung vào hồ sơ yêu cầu; lưu phiên bản và nguồn tài liệu |
| Yêu cầu mới cùng giao dịch gốc | Mã yêu cầu khác, câu hỏi/phạm vi khác hoặc người yêu cầu khác | Tạo yêu cầu con mới, liên kết cùng giao dịch/vụ việc gốc |
| Hai người cùng hỏi một trạng thái | Hai người yêu cầu khác nhau, quyền truy cập khác nhau | Giữ hai yêu cầu và phản hồi đúng phạm vi từng người; có thể dùng chung kết quả đã xác minh |
| Hai giao dịch gốc giống số tiền/người hưởng | Mã giao dịch/tham chiếu khác nhau | Tạo hai hồ sơ gốc; không gộp yêu cầu theo thuộc tính gần giống |
| Yêu cầu không xác định được giao dịch | Thiếu mã tham chiếu hoặc dữ liệu không đủ | Tạo hồ sơ tiếp nhận chờ định danh; không gắn nhầm vào giao dịch gần giống |

### 3.1. Khóa nhận diện yêu cầu

Mỗi yêu cầu tra soát cần có mã riêng và có thể có khóa idempotency cho lần gửi lại. Khóa nên gắn với kênh/đối tác, chủ thể yêu cầu, loại yêu cầu và định danh giao dịch gốc. Nếu cùng khóa được gửi lại với nội dung khác đáng kể, phải phát hiện xung đột thay vì âm thầm ghi đè.

Không dùng khóa idempotency của giao dịch chuyển tiền để thay cho mã yêu cầu tra soát. Một giao dịch có thể có nhiều yêu cầu độc lập; nếu tất cả dùng cùng một mã duy nhất, hệ thống sẽ không thể quản lý thời hạn, câu hỏi và kết quả riêng.

### 3.2. Liên kết giao dịch gốc khi thiếu mã tham chiếu

Nếu khách hàng không có mã giao dịch, ngân hàng có thể tìm theo tài khoản, ngày giờ, số tiền, đồng tiền, người hưởng và kênh. Đây là dữ liệu để thu hẹp tìm kiếm, không phải căn cứ tự động chọn một giao dịch. Nếu có nhiều kết quả phù hợp, cần yêu cầu thêm thông tin hoặc xác minh qua lịch sử giao dịch của khách hàng.

Khi đã xác định giao dịch, hồ sơ yêu cầu phải lưu mã giao dịch gốc và căn cứ ghép. Nếu chưa xác định được, giữ trạng thái `PENDING_IDENTIFICATION`; không gắn yêu cầu vào một giao dịch chỉ vì số tiền trùng.

### 3.3. Liên kết yêu cầu giữa các ngân hàng

Ngân hàng gửi, ngân hàng nhận và ngân hàng trung gian có thể dùng các mã nội bộ khác nhau. Hồ sơ vụ việc cần có bảng liên kết mã: mã lệnh ngân hàng gửi, mã giao dịch nội bộ, mã tham chiếu hệ thống thanh toán, mã đối tác và mã yêu cầu tra soát từng chặng. Phản hồi từ đối tác phải được gắn đúng giao dịch gốc và đúng tác vụ đã gửi.

## 4. Phân loại nhiều yêu cầu cùng liên quan một giao dịch

Phân loại giúp ngân hàng tránh xử lý trùng và bảo đảm mỗi câu hỏi được giải quyết. Một giao dịch có thể đồng thời có các nhóm yêu cầu sau:

| Nhóm yêu cầu | Ví dụ | Dữ liệu cần xác minh | Có thể dẫn đến hoàn trả? |
|---|---|---|---|
| Xác minh trạng thái | Đã tiếp nhận, ghi Nợ, gửi đi, quyết toán hay ghi Có? | Nhật ký giao dịch, sổ phụ, mã tham chiếu, xác nhận đối tác | Không tự động; chủ yếu cung cấp trạng thái |
| Truy tìm tiền | Tiền đang ở ngân hàng gửi, clearing, trung gian hay ngân hàng nhận? | Sao kê clearing/Nostro, thông điệp thanh toán, phản hồi từng chặng | Có thể dẫn đến trả lại nếu xác định không thể ghi Có hoặc có căn cứ thu hồi |
| Người hưởng không nhận được tiền | Ngân hàng nhận chưa ghi Có hoặc ghi Có sai tài khoản? | Dữ liệu người hưởng, tài khoản đích, ngày giá trị, sổ phụ nhận | Có thể có hoàn trả/ghi Có lại sau khi xác minh |
| Chuyển nhầm người hưởng | Sai số tài khoản/người nhận hoặc thông tin lệnh | Chỉ thị gốc, xác thực, kết quả ghi Có và khả năng thu hồi | Có thể yêu cầu thu hồi; không bảo đảm thu hồi được |
| Tranh chấp số tiền | Người hưởng nhận ít hơn số tiền lệnh | Phí từng chặng, tỷ giá, khoản khấu trừ, số tiền quyết toán | Có thể hoàn phần bị thu sai hoặc bù phần thiếu theo cam kết |
| Tranh chấp phí | Thu sai/thu trùng phí | Phiên bản biểu phí, lựa chọn bên chịu phí, bút toán phí | Có thể hoàn phí; không nhất thiết hoàn tiền chuyển |
| Giao dịch trùng | Khách hàng cho rằng cùng một lệnh bị trừ tiền hai lần | Mã lệnh, khóa idempotency, mã tham chiếu và hai dòng ghi Nợ | Có thể hoàn một giao dịch nếu xác nhận xử lý trùng; cần chứng minh nghĩa vụ trùng |
| Khiếu nại thời gian xử lý | Giao dịch chậm hoặc phản hồi không nhất quán | Mốc thời gian, SLA/tuyến, trạng thái từng chặng | Thường không; có thể bồi hoàn theo chính sách nếu có căn cứ |
| Yêu cầu hủy/thu hồi | Người gửi muốn lấy lại tiền sau khi lệnh đã gửi | Trạng thái thanh toán, khả năng hủy, đồng ý của bên liên quan | Có thể dẫn đến hoàn trả nếu thu hồi thành công |

Một yêu cầu có thể thuộc nhiều nhóm, nhưng phải xác định câu hỏi chính và các nhánh phụ. Ví dụ khiếu nại “bị trừ tiền hai lần” có thể yêu cầu cả xác minh hai mã giao dịch và hoàn trả một khoản nếu chứng minh chỉ có một ý định thanh toán.

## 5. Quản lý trạng thái giao dịch, vụ việc và từng yêu cầu

Không dùng một trạng thái chung cho toàn bộ hồ sơ. Giao dịch gốc có vòng đời thanh toán; vụ việc có vòng đời điều phối; từng yêu cầu có vòng đời phản hồi; giao dịch hoàn trả có vòng đời tài chính riêng.

| Đối tượng | Trạng thái ví dụ | Ý nghĩa |
|---|---|---|
| Giao dịch gốc | `PROCESSING`, `COMPLETED`, `REJECTED`, `RETURNED`, `UNKNOWN` | Kết quả thực hiện chuyển tiền |
| Vụ việc tra soát | `OPEN`, `INVESTIGATING`, `WAITING_PARTNER`, `PARTIALLY_RESOLVED`, `RESOLVED`, `CLOSED` | Tiến độ xử lý tổng thể các yêu cầu liên quan |
| Yêu cầu con | `RECEIVED`, `VALIDATING`, `ASSIGNED`, `WAITING_INFO`, `WAITING_PARTNER`, `ANSWERED`, `REJECTED`, `CLOSED` | Tiến độ của một câu hỏi/yêu cầu cụ thể |
| Tác vụ đối tác | `CREATED`, `SENT`, `ACKNOWLEDGED`, `REPLIED`, `OVERDUE`, `CANCELLED` | Tiến độ xác minh ở từng ngân hàng/hệ thống |
| Quyết định tài chính | `PROPOSED`, `PENDING_APPROVAL`, `APPROVED`, `EXECUTING`, `POSTED`, `FAILED` | Trạng thái phê duyệt và thực hiện hoàn/điều chỉnh |
| Giao dịch hoàn trả | `INITIATED`, `PENDING`, `SETTLED`, `RETURNED`, `REJECTED`, `UNKNOWN` | Vòng đời khoản tiền hoàn lại/thu hồi |

### 5.1. Vụ việc có thể giải quyết một phần

Ví dụ giao dịch gốc đã được xác minh thành công và người hưởng đã nhận đủ tiền. Yêu cầu về trạng thái có thể đóng. Tuy nhiên, khách hàng vẫn khiếu nại phí 20.000 đồng; yêu cầu phí tiếp tục mở cho đến khi xác minh biểu phí. Vụ việc chuyển `PARTIALLY_RESOLVED`, không đóng hoàn toàn.

### 5.2. Một yêu cầu có thể chờ trong khi yêu cầu khác đã trả lời

Yêu cầu của người gửi có thể đã được trả lời bằng dữ liệu sổ phụ của ngân hàng gửi, trong khi yêu cầu của ngân hàng nhận vẫn chờ xác nhận từ hệ thống thanh toán. Trạng thái từng yêu cầu cần phản ánh thực tế; không buộc tất cả cùng chuyển sang `WAITING_PARTNER` hoặc `CLOSED`.

### 5.3. Đóng vụ việc cần điều kiện tổng hợp

Chỉ đóng vụ việc khi tất cả yêu cầu trong phạm vi đã có kết quả hoặc được hủy/đóng theo căn cứ; các tác vụ đối tác cần thiết đã hoàn tất; nghĩa vụ tài chính đã được ghi nhận/đối soát; và các yêu cầu còn mở đã được chủ thể có thẩm quyền quyết định. Không đóng chỉ vì đã gửi phản hồi cho người gửi nếu còn một yêu cầu độc lập về phí hoặc người hưởng.

## 6. Quy trình xử lý nhiều yêu cầu cùng một giao dịch gốc

### 6.1. Tiếp nhận và định danh

Khi tiếp nhận yêu cầu, ngân hàng tạo mã yêu cầu, xác định người yêu cầu, kênh, thời điểm, giao dịch gốc và phạm vi câu hỏi. Nếu đã có vụ việc cùng giao dịch, liên kết yêu cầu mới vào vụ việc đó; nếu không, tạo vụ việc mới.

Việc liên kết phải dựa trên mã giao dịch hoặc tham chiếu đã xác minh. Nếu chưa đủ dữ liệu, yêu cầu ở trạng thái chờ định danh. Không liên kết tự động theo tên, số tiền hoặc ngày gần đúng.

### 6.2. Kiểm tra quyền và phạm vi thông tin

Người gửi có thể được cung cấp trạng thái ghi Nợ và kết quả xử lý lệnh của mình. Người hưởng có thể được cung cấp thông tin khoản tiền đến tài khoản của họ. Ngân hàng đối tác chỉ nhận dữ liệu cần thiết theo quan hệ thanh toán/tra soát. Một người yêu cầu không mặc nhiên được xem toàn bộ dữ liệu của bên còn lại.

Nếu người đại diện/ủy quyền gửi yêu cầu, kiểm tra phạm vi ủy quyền và hiệu lực tại thời điểm yêu cầu. Với tài khoản đồng sở hữu/doanh nghiệp, áp dụng quy tắc người có quyền yêu cầu tra soát và nhận thông tin.

### 6.3. Phân nhóm và liên kết yêu cầu

Xác định yêu cầu mới là retry, bổ sung bằng chứng hay yêu cầu con độc lập. Nếu nhiều yêu cầu cùng hỏi một trạng thái, có thể chia sẻ kết quả xác minh chung nhưng vẫn trả lời riêng theo mã yêu cầu. Nếu yêu cầu có phạm vi khác nhau, phân công xử lý theo nhóm nghiệp vụ: trạng thái thanh toán, phí, người hưởng, hoàn trả hoặc khiếu nại.

### 6.4. Thu thập bằng chứng dùng chung và riêng

Bằng chứng chung thường gồm lệnh gốc, mã tham chiếu, trạng thái hệ thống thanh toán, bút toán và kết quả đối soát. Bằng chứng riêng có thể gồm giấy tờ xác thực người yêu cầu, ủy quyền, ảnh chụp sao kê do khách hàng cung cấp, nội dung khiếu nại hoặc chỉ thị yêu cầu thu hồi.

Mỗi bằng chứng phải lưu nguồn, thời điểm, người tiếp nhận, mã giao dịch liên quan và phạm vi sử dụng. Tài liệu từ khách hàng là dữ liệu cần kiểm tra; không tự coi ảnh chụp màn hình là bằng chứng quyết toán nếu không đối chiếu được nguồn ngân hàng.

### 6.5. Gửi tác vụ tra soát đến đối tác

Nếu cần xác minh ngân hàng nhận, ngân hàng gửi hoặc trung gian, tạo tác vụ riêng cho đối tác, dùng mã tham chiếu giao dịch gốc và nêu câu hỏi cụ thể. Nhiều yêu cầu nội bộ có thể được giải quyết bằng một tác vụ đối tác nếu cùng câu hỏi; nhưng nếu câu hỏi khác nhau, cần bổ sung nội dung hoặc tạo tác vụ khác theo quy trình.

Không gửi lặp yêu cầu đối tác bằng mã mới khi chưa tra cứu tác vụ cũ. Nếu đối tác gửi lại cùng phản hồi, gắn phản hồi vào tác vụ gốc; không tạo kết quả mới làm thay đổi quyết định đã được phê duyệt.

### 6.6. Đánh giá kết quả và quyết định

Kết quả xác minh cần chỉ ra giao dịch đã được thực hiện đến đâu, tiền đang ở đâu, người hưởng đã nhận bao nhiêu, khoản phí nào đã thu và có căn cứ hoàn trả/điều chỉnh hay không. Nếu kết quả chưa đủ, giữ yêu cầu mở và nêu rõ bằng chứng còn thiếu.

Quyết định tài chính phải có phạm vi cụ thể: hoàn toàn bộ, hoàn một phần, hoàn phí, đảo bút toán, yêu cầu ngân hàng nhận thu hồi hoặc không hoàn. Quyết định phải xác định số tiền, đồng tiền, tài khoản nhận hoàn, phí liên quan và căn cứ.

### 6.7. Phản hồi từng yêu cầu và đóng hồ sơ

Phản hồi cần tham chiếu mã yêu cầu và giao dịch gốc, trả lời đúng câu hỏi, nêu trạng thái và phạm vi kết luận. Nếu không thể cung cấp dữ liệu của bên khác, giải thích trong phạm vi được phép. Yêu cầu chỉ đóng sau khi có bằng chứng gửi phản hồi hoặc quyết định đóng hợp lệ.

## 7. Phân biệt tra soát, thu hồi, đảo bút toán và hoàn trả

Nhiều yêu cầu liên quan một giao dịch có thể đề nghị các hành động khác nhau. Cần phân biệt hoạt động xác minh với hành động tài chính.

| Khái niệm | Bản chất | Tác động tài chính |
|---|---|---|
| Tra soát (investigation) | Xác minh trạng thái, nguyên nhân, chứng từ và dòng tiền | Không tự làm thay đổi số dư |
| Yêu cầu thu hồi (recall request) | Đề nghị ngân hàng nhận/đối tác thu hồi tiền đã gửi | Chưa làm thay đổi số dư cho đến khi kết quả và tiền hoàn được xác nhận |
| Hủy lệnh (cancellation) | Dừng lệnh trước khi hoàn tất nếu phương thức còn cho phép | Có thể giải phóng khoản giữ; nếu đã ghi Nợ cần xử lý theo trạng thái |
| Đảo bút toán (reversal) | Ghi bút toán đối ứng để đảo tác động đã ghi | Tạo bút toán mới, không xóa bút toán gốc |
| Hoàn trả (return/refund) | Trả lại tiền theo kết quả thanh toán hoặc thỏa thuận | Tạo giao dịch hoàn riêng, có thể toàn bộ hoặc một phần |
| Hoàn phí | Trả lại khoản phí thu sai/được hoàn theo điều khoản | Ghi Có phí riêng, liên kết khoản phí gốc |

Tra soát có thể kết luận không có cơ sở hoàn tiền. Ngược lại, một giao dịch có thể cần hoàn trả dù không có khiếu nại của khách hàng, ví dụ hệ thống thanh toán trả lại khoản tiền. Không được biến mọi yêu cầu tra soát thành yêu cầu hoàn tiền.

## 8. Kiểm soát nhiều yêu cầu hoàn trả trên cùng giao dịch gốc

Một giao dịch gốc có thể có nhiều yêu cầu hoàn trả từ các bên khác nhau. Ví dụ người gửi yêu cầu lấy lại tiền vì chuyển nhầm; ngân hàng gửi đồng thời gửi recall; người hưởng lại yêu cầu hoàn một phần vì nhận thừa. Các yêu cầu này có thể cùng dẫn đến một nghĩa vụ trả tiền hoặc các nghĩa vụ khác nhau, nên phải phân biệt đối tượng nhận, căn cứ và số tiền.

### 8.1. Một nghĩa vụ hoàn trả chỉ được thực hiện một lần

Nếu nhiều yêu cầu cùng đòi hoàn lại 12.000.000 đồng cho người gửi đối với một giao dịch đã chuyển nhầm, ngân hàng không được hoàn 12.000.000 đồng cho từng yêu cầu. Cần xác định bên có quyền nhận hoàn, căn cứ thu hồi, số tiền thực tế thu được và một mã nghĩa vụ hoàn trả duy nhất cho phần tiền đó.

Các yêu cầu còn lại có thể được trả lời rằng kết quả hoàn trả đã được xử lý theo mã giao dịch/ quyết định liên quan, trong phạm vi thông tin được phép cung cấp. Việc trả lời không làm phát sinh thêm giao dịch hoàn.

### 8.2. Phân biệt nhiều yêu cầu với nhiều phần nghĩa vụ

Một giao dịch 12.000.000 đồng có thể có một yêu cầu hoàn 12.000.000 đồng và một yêu cầu khác hoàn phí 20.000 đồng. Đây là hai nghĩa vụ tài chính khác nhau: hoàn tiền chuyển và hoàn phí. Có thể phát sinh hai giao dịch hoàn riêng, mỗi giao dịch tham chiếu đúng thành phần gốc.

Nếu một yêu cầu hoàn 5.000.000 đồng và yêu cầu khác hoàn 7.000.000 đồng, cần xác minh đây là hai phần của cùng nghĩa vụ 12.000.000 đồng hay hai yêu cầu trùng lặp đòi cùng một khoản. Chỉ ghi nhận hai phần khi có căn cứ, phạm vi và người nhận rõ ràng; tổng hoàn không được vượt nghĩa vụ hợp lệ hoặc số tiền thu hồi được, trừ khoản ngân hàng tự bù theo cam kết.

### 8.3. Khóa định danh nghĩa vụ hoàn trả

Mỗi nghĩa vụ hoàn cần có mã riêng liên kết với giao dịch gốc, loại hoàn, người nhận, số tiền, đồng tiền, căn cứ, quyết định phê duyệt và trạng thái thực hiện. Các yêu cầu tra soát liên quan cùng một nghĩa vụ phải trỏ về mã nghĩa vụ đó. Khi yêu cầu thứ hai đến, hệ thống kiểm tra nghĩa vụ đã được tạo, đang chờ phê duyệt, đang thực hiện hay đã ghi sổ.

Nếu cùng mã nghĩa vụ hoàn được gửi lại do timeout, trả trạng thái cũ; không tạo giao dịch hoàn mới. Nếu có yêu cầu hoàn một phần bổ sung, phải kiểm tra tổng các phần đã hoàn và phần còn lại trước khi tạo nghĩa vụ mới.

### 8.4. Yêu cầu từ nhiều bên có quyền lợi khác nhau

Người gửi, người hưởng và ngân hàng gửi có thể có lợi ích khác nhau. Ngân hàng không tự chọn người nhận tiền hoàn chỉ dựa trên bên gửi yêu cầu trước. Phải căn cứ quy định, thỏa thuận thanh toán, trạng thái tiền, quyền sở hữu/nhận tiền và kết quả xác minh. Nếu có tranh chấp quyền nhận, giữ khoản tiền theo cơ chế phù hợp và chuyển cấp có thẩm quyền; không hoàn cho nhiều bên.

## 9. Bút toán và tác động số dư khi có nhiều yêu cầu

Nhiều yêu cầu tra soát tự thân không làm thay đổi số dư. Chỉ các giao dịch tài chính được phê duyệt và thực hiện mới tạo bút toán. Ngân hàng phải tách rõ số tiền chuyển gốc, phí, khoản hoàn, khoản thu hồi và điều chỉnh.

Các bút toán dưới đây là ví dụ minh họa, giả định chuyển tiền cùng đồng tiền và tài khoản kế toán sử dụng theo mô hình đơn giản. Sơ đồ tài khoản thực tế phụ thuộc ngân hàng và phương thức thanh toán.

### 9.1. Giao dịch gốc đã ghi Nợ nhưng chưa có kết quả cuối

Khách hàng A chuyển 12.000.000 đồng, phí 5.000 đồng. Ngân hàng gửi đã ghi Nợ tài khoản A và chuyển tiền vào clearing; chưa nhận xác nhận cuối từ ngân hàng nhận.

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A | 12.005.000 |  |
| Tiền thanh toán liên ngân hàng/clearing |  | 12.000.000 |
| Thu nhập phí dịch vụ |  | 5.000 |
| **Tổng** | **12.005.000** | **12.005.000** |

Nếu A, B và ngân hàng gửi cùng mở yêu cầu tra soát, các yêu cầu chỉ tạo hồ sơ nghiệp vụ. Không ghi Nợ thêm tài khoản A hoặc ghi Có khoản hoàn chỉ vì số yêu cầu tăng lên.

### 9.2. Ngân hàng xác minh giao dịch đã ghi Có đúng người hưởng

Nếu ngân hàng nhận xác nhận B đã được ghi Có 12.000.000 đồng, ngân hàng cập nhật trạng thái giao dịch gốc thành hoàn tất. Các yêu cầu về trạng thái được trả lời. Không phát sinh bút toán hoàn tiền. Yêu cầu tranh chấp phí 5.000 đồng vẫn được xử lý riêng nếu khách hàng nêu căn cứ.

### 9.3. Một khoản hoàn trả được phê duyệt và ghi Có lại người gửi

Giả sử xác minh giao dịch bị xử lý trùng do lỗi ngân hàng và ngân hàng có nghĩa vụ hoàn 12.000.000 đồng cho A. Tiền đã được thu hồi về tài khoản thanh toán. Bút toán minh họa khi hoàn:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền thanh toán liên ngân hàng/tiền thu hồi | 12.000.000 |  |
| Tiền gửi khách hàng A |  | 12.000.000 |
| **Tổng** | **12.000.000** | **12.000.000** |

Nếu phí 5.000 đồng cũng phải hoàn theo chính sách, tạo giao dịch hoàn phí riêng:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí/giảm thu nhập phí theo sơ đồ kế toán | 5.000 |  |
| Tiền gửi khách hàng A |  | 5.000 |
| **Tổng** | **5.000** | **5.000** |

Hai khoản hoàn có hai mã nghĩa vụ khác nhau: hoàn tiền chuyển và hoàn phí. Nhiều yêu cầu tra soát cùng tham chiếu hai nghĩa vụ này nhưng không làm chúng được thực hiện lặp lại.

### 9.4. Hoàn trả một phần

Nếu chỉ thu hồi được 8.000.000 đồng trong giao dịch 12.000.000 đồng và có căn cứ hoàn phần đã thu hồi, bút toán ghi Có lại A là 8.000.000 đồng. Phần 4.000.000 đồng còn lại tiếp tục ở trạng thái chưa thu hồi/tranh chấp theo hồ sơ. Không ghi Có 12.000.000 đồng khi ngân hàng mới thu được 8.000.000 đồng, trừ khi ngân hàng quyết định bù phần thiếu theo nghĩa vụ riêng.

### 9.5. Nhiều yêu cầu nhưng chỉ một lần hoàn

Giả sử `INV-01` của A và `INV-02` của ngân hàng gửi cùng yêu cầu thu hồi 12.000.000 đồng từ B. Ngân hàng nhận thu hồi được 12.000.000 đồng và ghi nhận giao dịch hoàn `RET-9001` một lần. `INV-01` và `INV-02` đều liên kết với `RET-9001`. Yêu cầu sau không tạo `RET-9002` chỉ vì được tiếp nhận muộn hơn.

## 10. Quyền quyết định, phê duyệt và phân tách nhiệm vụ

Người tiếp nhận yêu cầu tra soát không mặc nhiên có quyền quyết định hoàn tiền. Người xác minh giao dịch không nhất thiết được phê duyệt bút toán hoàn. Nhiều yêu cầu cùng giao dịch càng cần kiểm soát rõ ai được xem, ai được kết luận và ai được tạo tác động tài chính.

| Vai trò | Trách nhiệm nghiệp vụ | Quyền cần kiểm soát |
|---|---|---|
| Tiếp nhận dịch vụ khách hàng | Ghi nhận câu hỏi, xác thực người yêu cầu, cấp mã yêu cầu | Không tự kết luận thanh toán hoặc hoàn tiền nếu chưa có bằng chứng/thẩm quyền |
| Vận hành thanh toán | Tra cứu lệnh, mã tham chiếu, clearing và trạng thái từng chặng | Có quyền cập nhật kết quả vận hành theo bằng chứng; không tự phê duyệt hoàn vượt hạn mức |
| Bộ phận tra soát | Quản lý vụ việc, gửi yêu cầu đối tác, tổng hợp bằng chứng | Phân loại và đề xuất; bảo đảm các yêu cầu liên quan cùng được nhìn thấy |
| Bộ phận quản lý rủi ro/tuân thủ | Đánh giá cảnh báo, tranh chấp và hạn chế theo thẩm quyền | Quyết định/đề xuất theo phạm vi chuyên môn; bảo mật thông tin hạn chế |
| Kế toán/kiểm soát tài chính | Kiểm tra bút toán, tài khoản đối ứng, số tiền và đối soát | Không ghi nhận hoàn trùng; kiểm tra mã nghĩa vụ hoàn và số tiền còn phải xử lý |
| Người phê duyệt | Phê duyệt quyết định hoàn/điều chỉnh theo hạn mức | Không phê duyệt yêu cầu không đủ bằng chứng hoặc vượt quyền |
| Đơn vị chăm sóc khách hàng | Phản hồi từng yêu cầu theo phạm vi được phép | Không tiết lộ thông tin của bên khác; không hứa hoàn trước khi có quyết định |

### 10.1. Một quyết định có thể áp dụng cho nhiều yêu cầu, nhưng phải ghi phạm vi

Nếu một kết quả xác minh chung trả lời ba yêu cầu cùng hỏi trạng thái ghi Có, quyết định có thể tham chiếu cả ba mã yêu cầu. Hồ sơ phải thể hiện yêu cầu nào được giải quyết, dữ liệu nào được dùng và thông tin nào được phép cung cấp cho từng bên.

Nếu quyết định hoàn tiền chỉ được phê duyệt cho người gửi A, không được dùng quyết định đó để ghi Có cho tài khoản B hoặc bên thứ ba. Mọi thay đổi người nhận hoàn phải được xác minh và phê duyệt lại.

### 10.2. Phê duyệt theo tổng nghĩa vụ, không theo số lượng yêu cầu

Hạn mức phê duyệt hoàn trả phải tính theo tổng số tiền nghĩa vụ tài chính thực tế đối với giao dịch gốc, không tính riêng mỗi yêu cầu tra soát. Nếu ba yêu cầu cùng đòi hoàn 12.000.000 đồng, nghĩa vụ là 12.000.000 đồng chứ không phải 36.000.000 đồng. Nếu có thêm nghĩa vụ hoàn phí độc lập 5.000 đồng, tổng nghĩa vụ tài chính có thể là 12.005.000 đồng và cần áp dụng hạn mức theo quy tắc.

### 10.3. Phân tách người xác minh và người ghi sổ

Người đề xuất hoàn trả cần cung cấp kết quả xác minh và mã nghĩa vụ. Người phê duyệt kiểm tra căn cứ, số tiền, người nhận và tình trạng đã hoàn trước đó. Người ghi sổ thực hiện theo quyết định được duyệt và phải kiểm tra mã nghĩa vụ chưa được thực hiện. Không để cùng một người vừa tạo yêu cầu, tự phê duyệt và tự ghi sổ một khoản hoàn vượt phạm vi được phép.

## 11. Giao tiếp với khách hàng và ngân hàng đối tác

Một giao dịch có thể có nhiều người hỏi cùng lúc. Ngân hàng cần bảo đảm thông tin gửi ra nhất quán nhưng phù hợp quyền của từng bên. Không gửi toàn bộ kết quả điều tra cho mọi người chỉ vì cùng mã giao dịch.

### 11.1. Phản hồi riêng theo người yêu cầu

Người gửi có thể được thông báo lệnh đã ghi Nợ, đã gửi, đang tra soát hoặc đã hoàn trả. Người hưởng có thể được thông báo khoản tiền đã ghi Có vào tài khoản của mình hoặc đang chờ xác minh. Ngân hàng đối tác nhận thông tin định tuyến và kết quả cần thiết để xử lý. Các dữ liệu cá nhân, tài khoản hoặc cảnh báo của bên khác chỉ được chia sẻ theo căn cứ.

### 11.2. Tránh phản hồi mâu thuẫn

Nếu một đơn vị trả lời “đã thành công” trong khi đơn vị khác trả lời “đang xử lý”, ngân hàng phải xác định các phản hồi đang nói về mốc nào. Ví dụ ngân hàng gửi đã ghi Nợ, nhưng ngân hàng nhận chưa ghi Có; cả hai trạng thái có thể đúng tại hai chặng khác nhau. Phản hồi cần nêu rõ “đã ghi Nợ tại ngân hàng gửi” khác với “đã ghi Có người hưởng”.

Mọi phản hồi sử dụng cùng nguồn trạng thái đã xác minh và ghi thời điểm dữ liệu. Khi trạng thái thay đổi, phát hành cập nhật có tham chiếu; không âm thầm thay nội dung phản hồi cũ.

### 11.3. Phản hồi khi nhiều yêu cầu trùng nội dung

Nếu yêu cầu thứ hai là retry của yêu cầu thứ nhất, trả mã yêu cầu cũ và tiến độ. Nếu là yêu cầu mới từ người khác, cấp mã riêng nhưng có thể trả kết quả xác minh đã có trong phạm vi quyền. Không bắt khách hàng mở nhiều yêu cầu giống nhau chỉ để hỏi tiến độ; cũng không gộp các yêu cầu khác phạm vi mà không thông báo.

## 12. Đối soát và kiểm soát sau tra soát

Đối soát cần nối giao dịch gốc, mọi yêu cầu liên quan, tác vụ đối tác, quyết định và giao dịch hoàn/điều chỉnh. Mục tiêu là bảo đảm mỗi yêu cầu có kết quả, mỗi nghĩa vụ tài chính được thực hiện đúng một lần và tổng số tiền hoàn không vượt số tiền được phép.

| Nguồn dữ liệu | Nội dung cần khớp |
|---|---|
| Giao dịch gốc | Mã lệnh, mã tham chiếu, tài khoản, người hưởng, số tiền, đồng tiền, phí và trạng thái |
| Yêu cầu tra soát | Mã yêu cầu, người yêu cầu, loại câu hỏi, phạm vi, thời điểm và trạng thái |
| Vụ việc | Mã vụ việc, các yêu cầu con, đơn vị phụ trách và trạng thái tổng |
| Tác vụ đối tác | Mã tác vụ, ngân hàng nhận/gửi/trung gian, câu hỏi, phản hồi và thời hạn |
| Bằng chứng | Nguồn, thời điểm, người tiếp nhận, nội dung và liên kết giao dịch/yêu cầu |
| Quyết định | Căn cứ, người phê duyệt, người nhận, loại xử lý và số tiền |
| Nghĩa vụ hoàn trả | Mã nghĩa vụ, tổng số tiền được duyệt, số đã thực hiện, số còn lại và trạng thái |
| Giao dịch hoàn/điều chỉnh | Mã giao dịch mới, tham chiếu gốc, bút toán Nợ/Có, ngày giá trị và số tiền thực tế |
| Sổ phụ/sổ cái | Số dư trước/sau, tài khoản clearing, tài khoản khách hàng, phí và khoản phải trả |

### 12.1. Các sai lệch cần phát hiện

- Một giao dịch gốc có nhiều yêu cầu nhưng một số yêu cầu không liên kết vào vụ việc chung.
- Retry cùng yêu cầu tạo nhiều mã yêu cầu và nhiều tác vụ đối tác không cần thiết.
- Hai yêu cầu độc lập bị gộp khiến một câu hỏi về phí hoặc người hưởng bị bỏ sót.
- Một quyết định hoàn được áp dụng nhiều lần do mỗi yêu cầu tạo một giao dịch hoàn riêng.
- Tổng tiền hoàn vượt số tiền được duyệt hoặc vượt nghĩa vụ hợp lệ.
- Một phần hoàn đã ghi sổ nhưng hồ sơ yêu cầu khác vẫn tạo hoàn toàn bộ.
- Hoàn tiền và hoàn phí bị gộp thành một khoản không giải thích được.
- Giao dịch hoàn không tham chiếu giao dịch gốc hoặc mã nghĩa vụ.
- Yêu cầu đã đóng nhưng tác vụ đối tác còn chờ hoặc bút toán hoàn chưa thực hiện.
- Vụ việc đã đóng trong khi còn yêu cầu con chưa trả lời.
- Phản hồi cho người gửi tiết lộ thông tin tài khoản của người hưởng hoặc ngược lại.
- Trạng thái giao dịch gốc bị ghi đè bởi trạng thái vụ việc.
- Hai giao dịch gốc khác nhau bị gộp do cùng số tiền, người gửi và ngày.

### 12.2. Kiểm soát tổng số tiền hoàn

Với một nghĩa vụ hoàn có tổng số tiền được duyệt `A`, tổng số tiền đã ghi sổ `R` và số tiền còn lại `B`, cần duy trì:

\[
B = A - R, \qquad 0 \le R \le A
\]

Nếu hoàn một phần nhiều lần, mỗi lần phải có mã giao dịch riêng nhưng cùng liên kết với mã nghĩa vụ. Trước khi ghi sổ lần tiếp theo, ngân hàng kiểm tra số còn lại và trạng thái các giao dịch hoàn đang chờ để tránh vượt `A` do xử lý đồng thời.

Nếu ngân hàng quyết định bù thêm ngoài số tiền thu hồi được, phần bù phải là nghĩa vụ riêng có căn cứ, phê duyệt và hạch toán đúng tài khoản; không âm thầm tăng số tiền hoàn gốc.

## 13. Tải cao, độ trễ và tính đúng số dư

Trong giờ cao điểm, một giao dịch lớn hoặc giao dịch có lỗi có thể nhận nhiều yêu cầu tra soát từ nhiều kênh và nhiều bên. Số lượng yêu cầu tăng không được làm số tiền hoàn tăng, không được tạo nhiều tác vụ đối tác trùng lặp và không được khiến các đơn vị trả lời mâu thuẫn.

### 13.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian tiếp nhận và định danh từng yêu cầu.
- Thời gian liên kết yêu cầu với giao dịch gốc/vụ việc hiện có.
- Thời gian phân loại, phân công và xác minh quyền người yêu cầu.
- Thời gian truy vấn sổ phụ, bút toán, clearing và đối tác.
- Thời gian nhận phản hồi từng ngân hàng/đối tác.
- Thời gian ra quyết định và phê duyệt nghĩa vụ hoàn/điều chỉnh.
- Thời gian ghi sổ, đối soát tổng tiền hoàn và phản hồi từng yêu cầu.

Mục tiêu p95/p99 cần được xác định theo loại yêu cầu, kênh và phụ thuộc đối tác. Thời gian phản hồi cho yêu cầu tra soát khác thời gian hoàn tất thu hồi tiền. Ngân hàng cần công bố đúng trạng thái: đã tiếp nhận, đang xác minh, chờ đối tác, đã có kết luận hay đã thực hiện hoàn trả.

### 13.2. Tính đúng số dư khi nhiều yêu cầu đồng thời

- Nhiều yêu cầu tra soát cùng giao dịch không tạo nhiều khoản giữ hoặc nhiều bút toán hoàn.
- Mỗi giao dịch gốc có mã tham chiếu và trạng thái tài chính độc lập.
- Mỗi nghĩa vụ hoàn có tổng số tiền được duyệt và số đã thực hiện; không cho phép ghi sổ vượt số còn lại.
- Các giao dịch hoàn đang chờ phải được tính vào số tiền còn có thể hoàn để tránh hai yêu cầu cùng ghi sổ đồng thời.
- Hoàn phí và hoàn tiền chuyển là hai nghĩa vụ riêng nếu có căn cứ riêng.
- Retry cùng yêu cầu hoàn trả không tạo giao dịch hoàn mới; hai nghĩa vụ hoàn độc lập có mã riêng.
- Số dư tài khoản khách hàng chỉ thay đổi khi bút toán hoàn/điều chỉnh được ghi sổ hợp lệ.
- Việc mở/đóng yêu cầu hoặc nhận thêm bằng chứng không được làm thay đổi số dư.

### 13.3. Đối soát cuối ngày

Cuối ngày, ngân hàng tổng hợp số giao dịch gốc có tra soát, số yêu cầu mới, số retry, số yêu cầu con đang mở, số vụ việc đã giải quyết một phần/đóng, số tác vụ đối tác chờ và số nghĩa vụ hoàn đã phê duyệt/đã thực hiện/còn lại. Tổng tiền hoàn phải đối chiếu với bút toán và sổ phụ, không lấy số lượng yêu cầu làm cơ sở tính tiền.

Danh sách ngoại lệ cần có mã giao dịch gốc, mã vụ việc, mã yêu cầu, mã nghĩa vụ hoàn, số tiền được duyệt/đã thực hiện/còn lại, trạng thái đối tác, tuổi ngoại lệ và người phụ trách. Không đóng đối soát khi có giao dịch hoàn chưa rõ kết quả hoặc tổng hoàn vượt nghĩa vụ.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Người gửi mở yêu cầu tra soát cho giao dịch `TRF-501` | Tạo mã yêu cầu riêng, liên kết đúng giao dịch gốc và lưu người yêu cầu/phạm vi |
| AC-02 | Người gửi gửi lại cùng yêu cầu do chưa nhận phản hồi | Trả mã yêu cầu cũ và trạng thái hiện tại; không tạo yêu cầu/ nghĩa vụ hoàn trùng |
| AC-03 | Người hưởng mở yêu cầu khác về cùng `TRF-501` | Tạo yêu cầu con riêng, liên kết cùng giao dịch/vụ việc; giữ quyền truy cập riêng |
| AC-04 | Ngân hàng gửi mở yêu cầu xác minh với ngân hàng nhận cho cùng giao dịch | Tạo tác vụ đối tác riêng có mã tham chiếu gốc; không tạo giao dịch thanh toán mới |
| AC-05 | Khách hàng mở yêu cầu thứ hai về phí của `TRF-501` | Tạo nhánh yêu cầu phí riêng; không đóng cùng yêu cầu xác minh trạng thái |
| AC-06 | Nhiều yêu cầu cùng hỏi trạng thái ghi Có và đã có một kết quả xác minh | Có thể dùng chung bằng chứng/kết luận; phản hồi riêng theo mã yêu cầu và quyền từng bên |
| AC-07 | Hai yêu cầu cùng giao dịch nhưng phạm vi khác nhau | Trạng thái và kết quả từng yêu cầu được quản lý độc lập; vụ việc có thể `PARTIALLY_RESOLVED` |
| AC-08 | Hai giao dịch gốc cùng số tiền, người gửi và người hưởng nhưng mã tham chiếu khác | Tạo hai hồ sơ giao dịch/vụ việc riêng; không gộp theo thuộc tính giống nhau |
| AC-09 | Yêu cầu thiếu mã giao dịch và có nhiều giao dịch phù hợp | Chuyển `PENDING_IDENTIFICATION`; yêu cầu bổ sung; không tự gắn nhầm |
| AC-10 | Người không có quyền yêu cầu dữ liệu chi tiết của bên còn lại | Từ chối/giới hạn thông tin theo quyền; vẫn có thể trả trạng thái thuộc phạm vi được phép |
| AC-11 | Bằng chứng mới được bổ sung vào yêu cầu đang mở | Lưu nguồn, thời điểm, người nhận, phiên bản và liên kết đúng yêu cầu/giao dịch |
| AC-12 | Một kết quả đối tác trả lời đồng thời cho nhiều yêu cầu cùng phạm vi | Liên kết một phản hồi gốc đến các yêu cầu liên quan; không tạo nhiều kết quả đối tác giả lập |
| AC-13 | Đối tác gửi lại cùng phản hồi do timeout | Nhận diện cùng mã tác vụ/phản hồi; không nhân đôi quyết định hoặc giao dịch hoàn |
| AC-14 | Một yêu cầu về trạng thái đã được trả lời nhưng yêu cầu phí còn mở | Đóng yêu cầu trạng thái; giữ yêu cầu phí và vụ việc ở trạng thái chưa hoàn tất |
| AC-15 | Nhiều yêu cầu cùng đòi hoàn 12.000.000 đồng cho một giao dịch gốc | Tạo một nghĩa vụ hoàn 12.000.000 đồng; các yêu cầu cùng liên kết; không hoàn nhiều lần |
| AC-16 | Một yêu cầu hoàn tiền và một yêu cầu hoàn phí độc lập | Tạo hai nghĩa vụ riêng nếu đủ căn cứ; số tiền và bút toán không bị gộp sai |
| AC-17 | Hai yêu cầu hoàn 5.000.000 và 7.000.000 đồng | Xác minh chúng là hai phần của cùng nghĩa vụ 12.000.000 đồng hay yêu cầu trùng; tổng hoàn không vượt căn cứ |
| AC-18 | Một nghĩa vụ hoàn 12.000.000 đồng đã được thực hiện đủ | Yêu cầu đến sau cùng đòi cùng khoản trả trạng thái đã hoàn; không tạo giao dịch hoàn mới |
| AC-19 | Một nghĩa vụ hoàn 12.000.000 đồng mới thực hiện 8.000.000 đồng | Số còn lại là 4.000.000 đồng; phần tiếp theo chỉ được ghi sổ trong giới hạn còn lại |
| AC-20 | Hai tác vụ hoàn đồng thời cùng tham chiếu một nghĩa vụ 12.000.000 đồng | Kiểm tra tổng đã ghi sổ và đang thực hiện; ngăn tổng hoàn vượt 12.000.000 đồng |
| AC-21 | Cùng mã nghĩa vụ hoàn được gửi lại sau timeout | Trả trạng thái giao dịch hoàn cũ; không tạo bút toán hoàn lần hai |
| AC-22 | Người gửi và ngân hàng gửi cùng yêu cầu thu hồi nhưng khác người liên hệ | Xác minh quyền và người nhận tiền hoàn; một nghĩa vụ không trả cho hai bên |
| AC-23 | Yêu cầu thu hồi được gửi nhưng chưa có phản hồi đối tác | Giữ trạng thái chờ; không ghi Có lại người gửi khi chưa có căn cứ tiền hoàn/nghĩa vụ hoàn |
| AC-24 | Giao dịch gốc đã ghi Có đúng người hưởng; có yêu cầu hoàn do chuyển nhầm | Không tự động hoàn; xử lý thu hồi theo quy định và khả năng nhận lại tiền |
| AC-25 | Nhiều yêu cầu tra soát được đóng một phần | Trạng thái vụ việc thể hiện `PARTIALLY_RESOLVED`; các yêu cầu chưa có kết quả vẫn mở |
| AC-26 | Đóng vụ việc có yêu cầu con đang chờ đối tác | Không cho đóng toàn bộ nếu chưa có quyết định đóng ngoại lệ hợp lệ; ghi rõ lý do và người duyệt |
| AC-27 | Phản hồi cho người gửi và người hưởng cùng một giao dịch | Nội dung nhất quán về mốc trạng thái nhưng chỉ tiết lộ dữ liệu thuộc quyền từng người |
| AC-28 | Một giao dịch gốc có hai lần ghi Nợ do lỗi xử lý trùng đã được xác minh | Tạo sự cố/đề xuất hoàn cho khoản trùng; hoàn một lần theo nghĩa vụ được duyệt và tham chiếu cả hai bút toán |
| AC-29 | Đối soát phát hiện tổng tiền hoàn vượt số tiền được duyệt | Chặn/đưa ngoại lệ; không ghi sổ vượt số còn lại; yêu cầu phê duyệt điều chỉnh nếu có căn cứ mới |
| AC-30 | Hoàn tiền và hoàn phí cùng được thực hiện | Có mã nghĩa vụ và bút toán riêng; tổng số tiền khách hàng nhận khớp từng thành phần |
| AC-31 | Nhiều yêu cầu được tiếp nhận đồng thời cho cùng giao dịch | Liên kết đúng giao dịch gốc; trạng thái yêu cầu riêng; không tạo tác động số dư từ việc tiếp nhận |
| AC-32 | Tải cao có nhiều retry cùng yêu cầu | Một mã yêu cầu gốc được giữ; không nhân đôi tác vụ đối tác/hoàn trả; p95/p99 theo mục tiêu |
| AC-33 | Tải cao có nhiều yêu cầu độc lập trên cùng giao dịch | Mỗi yêu cầu được quản lý và phản hồi riêng; bằng chứng chung được tái sử dụng; không bỏ sót phạm vi |
| AC-34 | Tải cao có nhiều nghĩa vụ hoàn độc lập cùng tài khoản | Kiểm tra quyền/hạn mức và tổng số tiền từng nghĩa vụ; không vượt số dư/hạn mức hoặc phê duyệt |
| AC-35 | Cuối ngày có vụ việc `PARTIALLY_RESOLVED` | Báo cáo rõ yêu cầu đã đóng/chưa đóng, tác vụ đối tác, nghĩa vụ hoàn và người phụ trách |
| AC-36 | Cuối ngày có giao dịch hoàn `UNKNOWN` | Không gửi lại bằng mã mới; tra cứu mã nghĩa vụ/tham chiếu gốc và đối soát trước khi xử lý tiếp |
| AC-37 | Đóng vụ việc sau khi mọi yêu cầu và nghĩa vụ tài chính hoàn tất | Có phản hồi từng yêu cầu, bằng chứng, phê duyệt, bút toán và kết quả đối soát đầy đủ |
| AC-38 | Một yêu cầu được đóng do không đủ căn cứ hoàn tiền | Lưu lý do, bằng chứng và người phê duyệt; không tạo bút toán hoàn |

### Checklist dữ liệu cần có để tra soát nhiều yêu cầu

- Mã giao dịch gốc, mã lệnh, khóa idempotency và mã tham chiếu từng chặng.
- Mã vụ việc, mã từng yêu cầu, loại yêu cầu, người yêu cầu, kênh và thời điểm.
- Quan hệ retry/bổ sung/yêu cầu mới giữa các yêu cầu; căn cứ liên kết giao dịch gốc.
- Tài khoản nguồn/đích, người gửi/người hưởng, số tiền, đồng tiền, phí và trạng thái giao dịch.
- Sổ phụ, bút toán Nợ/Có, tài khoản clearing/trung gian và số dư trước/sau.
- Tác vụ tra soát đối tác, mã tác vụ, thời hạn, phản hồi và bằng chứng.
- Quyền người yêu cầu, ủy quyền, phạm vi thông tin được cung cấp và lịch sử phản hồi.
- Quyết định xử lý, người đề xuất/phê duyệt, căn cứ, người nhận hoàn và số tiền.
- Mã nghĩa vụ hoàn/hoàn phí, số tiền được duyệt, đã thực hiện, đang chờ và còn lại.
- Mã giao dịch hoàn/điều chỉnh, bút toán đối ứng, trạng thái và kết quả đối soát.
- Tuổi từng yêu cầu/vụ việc, đơn vị phụ trách, ngoại lệ và bằng chứng đóng.

Khi các dữ liệu này được liên kết đầy đủ, ngân hàng có thể quản lý nhiều câu hỏi và nhiều bên cùng liên quan một giao dịch mà không làm mất lịch sử hoặc quyền riêng của từng yêu cầu. Kết quả xác minh có thể dùng chung khi phù hợp, nhưng phản hồi và quyết định phải đúng phạm vi; mỗi nghĩa vụ hoàn chỉ được ghi nhận và thực hiện trong giới hạn được phê duyệt, một lần cho đúng số tiền và người nhận.
