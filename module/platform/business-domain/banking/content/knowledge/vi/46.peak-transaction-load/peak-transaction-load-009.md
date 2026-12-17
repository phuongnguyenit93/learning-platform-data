# Thông báo trạng thái khi giao dịch vượt thời gian phản hồi đã cam kết

Khi giao dịch ngân hàng chưa có kết quả trong thời gian phản hồi đã cam kết, hệ thống phải thông báo rõ giao dịch đang ở trạng thái nào, ngân hàng đã tiếp nhận đến đâu, số dư có bị giữ hoặc ghi Nợ hay chưa và khách hàng cần làm gì tiếp theo. Thông báo đúng giúp khách hàng tránh gửi lại lệnh ngoài ý muốn, đồng thời giúp vận hành tra cứu giao dịch chưa rõ kết quả.

**Quá thời gian phản hồi không đồng nghĩa giao dịch thất bại.** Ngân hàng có thể đã nhận chỉ thị, giữ tiền, ghi Nợ hoặc chuyển giao dịch sang hệ thống thanh toán nhưng phản hồi cuối chưa quay về kênh. Khi chưa có bằng chứng kết luận, trạng thái phải thể hiện là đang xử lý hoặc chưa xác định kết quả; không được thông báo thành công hay thất bại chỉ dựa trên timeout.

Bài này tập trung vào quy tắc thông báo trạng thái khi giao dịch vượt thời gian phản hồi đã cam kết: xác định mốc SLA, phân biệt phản hồi tiếp nhận với kết quả cuối và settlement, chuyển trạng thái đúng, nội dung thông báo, cách khách hàng tra cứu, xử lý retry, tác động ledger/hold/available, thông báo khi tải cao, theo dõi SLA và tiêu chí nghiệm thu. Ngưỡng thời gian và mẫu thông điệp là ví dụ; SLA thực tế phải theo hợp đồng, kênh và loại giao dịch.

## 1. Phân biệt thời gian phản hồi và thời gian hoàn tất giao dịch

Một giao dịch có nhiều mốc thời gian. Nếu chỉ có một chỉ số “thời gian xử lý”, khách hàng và vận hành có thể hiểu sai trạng thái.

| Mốc thời gian | Ý nghĩa | Thông báo phù hợp |
|---|---|---|
| Thời gian xác nhận đã nhận yêu cầu (acknowledgement) | Kênh/ngân hàng xác nhận đã nhận yêu cầu để xử lý. | Đã tiếp nhận hoặc đã nhận yêu cầu. |
| Thời gian phản hồi đồng bộ (synchronous response) | Thời gian kênh chờ một phản hồi trong phiên hiện tại. | Kết quả ngay hoặc trạng thái đang xử lý nếu vượt ngưỡng. |
| Thời gian xử lý nghiệp vụ (processing time) | Thời gian kiểm tra quyền, số dư, hạn mức, gian lận và xử lý thanh toán. | Đang xử lý, cần bổ sung thông tin hoặc kết quả cuối. |
| Thời gian ghi sổ (posting time) | Thời gian bút toán được ghi vào tài khoản/sổ. | Đã ghi Nợ/Ghi Có nếu có bằng chứng posting. |
| Thời gian quyết toán (settlement time) | Thời gian thanh toán giữa các ngân hàng/đối tác hoàn tất theo kênh. | Đã quyết toán hoặc đang chờ quyết toán. |
| Thời gian ghi Có người thụ hưởng | Thời gian ngân hàng nhận ghi Có tài khoản người nhận, nếu có dữ liệu xác nhận. | Đã ghi Có người thụ hưởng khi có bằng chứng. |

### 1.1. SLA phản hồi không phải SLA settlement

Ví dụ hợp đồng kênh quy định:

- Phản hồi tiếp nhận trong 5 giây.
- Nếu chưa có kết quả cuối sau 15 giây, trả trạng thái PROCESSING.
- Chuyển tiền liên ngân hàng có thể cần thêm thời gian để settlement theo lịch của hệ thống thanh toán.

Nếu hệ thống trả PROCESSING sau 15 giây, điều đó có nghĩa thời gian chờ phản hồi cuối đã vượt ngưỡng; không có nghĩa ngân hàng cam kết settlement trong 15 giây. Nội dung thông báo phải nêu rõ sự khác nhau này.

### 1.2. Định nghĩa SLA theo kênh và loại giao dịch

SLA cần được xác định theo từng nhóm:

- Chuyển khoản nội bộ.
- Chuyển khoản liên ngân hàng.
- Chuyển tiền quốc tế.
- Thanh toán hóa đơn.
- Thu nợ tự động.
- Giao dịch thẻ.
- Giao dịch tiền gửi/đáo hạn.
- Giao dịch batch hoặc file thanh toán doanh nghiệp.

Không dùng SLA chuyển khoản nội bộ để thông báo cho chuyển tiền quốc tế. Không gộp SLA trả phản hồi của API với thời gian hoàn tất một file gồm hàng nghìn giao dịch.

### 1.3. Điểm bắt đầu tính SLA

Cần thống nhất mốc bắt đầu:

- Khi ngân hàng nhận đủ yêu cầu hợp lệ.
- Khi lệnh đã đủ phê duyệt.
- Khi kênh gửi thông điệp tới ngân hàng.
- Khi hệ thống thanh toán tiếp nhận.
- Khi batch bắt đầu xử lý một giao dịch thành phần.

Ví dụ, lệnh được maker tạo lúc 09:00 nhưng checker duyệt lúc 09:05. Nếu SLA của ngân hàng chỉ bắt đầu khi lệnh đủ phê duyệt và được gửi, không tính 5 phút chờ checker vào thời gian phản hồi của ngân hàng. Cần lưu cả thời điểm tạo, duyệt, gửi và ngân hàng nhận để giải thích được cách tính.

### 1.4. Thời gian tạm dừng và ngoại lệ SLA

Một số SLA có thể tạm dừng khi chờ khách hàng bổ sung thông tin, chờ xác nhận từ đơn vị thụ hưởng hoặc bị gián đoạn theo điều khoản. Quy tắc phải nêu rõ:

- Điều kiện bắt đầu tạm dừng.
- Thời điểm tiếp tục tính.
- Bên chịu trách nhiệm trong thời gian chờ.
- Có gửi thông báo cho khách hàng không.
- Thời gian chờ có được tính vào SLA tổng không.
- Mã lý do và bằng chứng cho việc tạm dừng.

Không tự dừng đồng hồ SLA chỉ vì hệ thống nội bộ đang quá tải nếu hợp đồng không loại trừ trường hợp đó.

## 2. Trạng thái giao dịch cần phân biệt trước khi gửi thông báo

Thông báo chỉ chính xác khi trạng thái nguồn được phân loại đúng. Trạng thái kênh, trạng thái thanh toán, trạng thái tài khoản và trạng thái đối soát có thể khác nhau tại cùng một thời điểm.

| Trạng thái | Ý nghĩa nghiệp vụ | Có thể thông báo |
|---|---|---|
| RECEIVED | Ngân hàng đã nhận yêu cầu. | Đã tiếp nhận yêu cầu. |
| VALIDATING | Đang kiểm tra dữ liệu, quyền, số dư và hạn mức. | Đang kiểm tra giao dịch. |
| PENDING_APPROVAL | Chờ người có thẩm quyền phê duyệt. | Giao dịch đang chờ phê duyệt. |
| ACCEPTED | Ngân hàng/kênh đã chấp nhận yêu cầu để xử lý. | Đã tiếp nhận, đang xử lý. |
| PROCESSING | Đang xử lý, chưa có kết quả cuối. | Đang xử lý, chưa có kết quả cuối. |
| HELD/RESERVED | Tiền đã được giữ theo giao dịch. | Đã giữ tiền; chưa đồng nghĩa đã ghi Nợ. |
| DEBIT_POSTED | Tài khoản nguồn đã có bút toán Ghi Nợ. | Đã ghi Nợ tài khoản nguồn. |
| SETTLEMENT_PENDING | Đã ghi Nợ hoặc chuyển clearing nhưng chưa có kết quả settlement cuối. | Đang chờ quyết toán. |
| SETTLED | Đã quyết toán theo bằng chứng của kênh. | Đã quyết toán. |
| BENEFICIARY_CREDITED | Có xác nhận người thụ hưởng đã được ghi Có. | Đã ghi Có người thụ hưởng nếu nguồn cung cấp xác nhận này. |
| REJECTED | Ngân hàng từ chối giao dịch theo trạng thái cuối. | Giao dịch bị từ chối, kèm lý do phù hợp. |
| RETURNED | Tiền đã được trả lại theo một sự kiện return. | Giao dịch đã được trả lại; nêu số tiền hoàn nếu xác nhận được. |
| CANCELLED | Lệnh được hủy thành công trước khi thực hiện hoặc theo cơ chế cho phép. | Đã hủy khi có xác nhận hủy cuối. |
| UNKNOWN | Chưa đủ bằng chứng xác định trạng thái cuối. | Chưa xác định kết quả; đang tra soát. |

### 2.1. Timeout là sự kiện thời gian, không phải trạng thái tài chính

Timeout mô tả việc không nhận được phản hồi trong thời gian chờ. Sau timeout, giao dịch có thể:

- Chưa đến ngân hàng.
- Đã đến ngân hàng nhưng chưa được xử lý.
- Đã accepted và đang pending.
- Đã giữ tiền.
- Đã Ghi Nợ nhưng phản hồi bị mất.
- Đã settlement nhưng kênh chưa nhận thông báo.
- Bị từ chối nhưng phản hồi chưa được đồng bộ.

Vì vậy, hệ thống có thể ghi nhận sự kiện TIMEOUT nhưng trạng thái nghiệp vụ vẫn là UNKNOWN hoặc PROCESSING cho đến khi có bằng chứng mới.

### 2.2. Không gộp accepted, posted và settled

Accepted chứng minh yêu cầu đã được tiếp nhận. Posted chứng minh bút toán đã ghi sổ. Settled chứng minh bước quyết toán theo kênh đã hoàn tất. Các mốc này có thể cách nhau. Không gửi thông báo “người nhận đã nhận tiền” nếu chỉ có accepted hoặc debit posted.

### 2.3. Trạng thái phải có nguồn và thời điểm

Mỗi trạng thái hiển thị cần gắn:

- Nguồn trạng thái (core banking, payment hub, ngân hàng đối tác, clearing, sao kê).
- Thời điểm nguồn phát sinh sự kiện.
- Thời điểm hệ thống nhận sự kiện.
- Phiên bản/thứ tự sự kiện nếu nguồn cung cấp.
- Mã tham chiếu.
- Độ mới của dữ liệu.

Nếu nguồn báo trạng thái cập nhật đến 10:00 nhưng hiện tại đã 10:20, thông báo cần tránh khẳng định đây là trạng thái tức thời.

## 3. Quy tắc chuyển sang thông báo khi vượt thời gian cam kết

Thông báo quá thời gian phản hồi phải được kích hoạt theo SLA áp dụng cho giao dịch và trạng thái thực tế.

### 3.1. Mốc thông báo minh họa

Giả sử kênh quy định phản hồi đồng bộ trong 15 giây:

| Mốc | Điều kiện | Hành động |
|---|---|---|
| Trước 15 giây | Có kết quả cuối. | Trả kết quả cuối, không gửi thông báo pending. |
| Đến 15 giây | Chưa có kết quả cuối nhưng yêu cầu đã được nhận. | Trả PROCESSING/UNKNOWN và mã tra cứu. |
| Sau 15 giây | Giao dịch vẫn chưa có kết quả cuối. | Hiển thị trạng thái đang xử lý; tạo/duy trì tác vụ tra cứu. |
| Đến mốc cập nhật tiếp theo | Chưa có thay đổi trạng thái. | Gửi thông báo tiến độ nếu chính sách kênh yêu cầu; nêu thời điểm cập nhật tiếp. |
| Có trạng thái cuối | Ngân hàng xác nhận posted/settled/rejected/returned. | Gửi thông báo kết quả cuối và cập nhật lịch sử giao dịch. |
| Vượt SLA xử lý tổng | Chưa có kết quả trong thời gian xử lý đã cam kết. | Escalate tra soát, thông báo chậm xử lý và thời hạn cập nhật tiếp theo. |

Các mốc trong bảng là ví dụ. Ngân hàng phải cấu hình thời gian cho từng kênh và sản phẩm, tránh một con số cố định cho mọi loại giao dịch.

### 3.2. Điều kiện gửi thông báo

Trước khi gửi, kiểm tra:

1. Giao dịch đã được nhận diện bằng Payment/Instruction ID.
2. SLA tương ứng đã vượt ngưỡng.
3. Chưa có kết quả cuối có thẩm quyền.
4. Trạng thái hiện tại đã được cập nhật từ nguồn mới nhất có thể truy vấn.
5. Chưa gửi cùng một thông báo cho cùng một phiên bản trạng thái.
6. Kênh nhận thông báo và quyền liên hệ phù hợp.
7. Nội dung không tiết lộ dữ liệu tài khoản/beneficiary quá mức cần thiết.

Nếu kết quả cuối đến đúng lúc tác vụ gửi pending chuẩn bị chạy, chỉ một thông báo phù hợp với trạng thái mới nhất được phát hành. Không gửi “đang xử lý” sau khi đã có “đã hoàn tất”.

### 3.3. Thông báo tiến độ có giới hạn

Không gửi thông báo lặp mỗi vài giây chỉ vì giao dịch chưa xong. Xác định chu kỳ cập nhật, ví dụ khi có thay đổi trạng thái, khi vượt một mốc SLA tiếp theo hoặc khi có hành động khách hàng cần thực hiện. Mỗi thông báo phải có giá trị mới: trạng thái, mốc thời gian, bằng chứng hoặc hành động tiếp theo.

### 3.4. Không tạo kết quả cuối giả để đáp ứng SLA

Không được đổi trạng thái thành rejected chỉ để trả lời nhanh. Không được trả success chỉ vì đã gửi thông điệp hoặc đã tạo hold. Nếu chưa có kết quả, phản hồi PROCESSING/UNKNOWN là kết quả hợp lệ của việc kiểm tra SLA.

## 4. Nội dung thông báo cho khách hàng

Thông báo phải ngắn gọn, rõ trạng thái và hướng dẫn hành động. Nội dung cần tránh thuật ngữ kỹ thuật không cần thiết nhưng vẫn phản ánh đúng sự thật tài chính.

### 4.1. Trường nội dung tối thiểu

| Trường | Mục đích |
|---|---|
| Mã tham chiếu giao dịch | Giúp khách tra cứu cùng một giao dịch. |
| Trạng thái hiện tại | Đang xử lý, chưa rõ kết quả, đã ghi Nợ, đã quyết toán, bị từ chối hoặc đã trả lại. |
| Số tiền và đồng tiền | Xác định giao dịch đang được nói tới; che bớt thông tin nhạy cảm nếu cần. |
| Thời điểm cập nhật | Cho biết dữ liệu mới nhất đến khi nào. |
| Tác động tài khoản | Đã giữ tiền, đã Ghi Nợ hoặc chưa có xác nhận về biến động. |
| Hành động khách cần làm | Thường là không gửi lại lệnh; chờ cập nhật hoặc liên hệ kênh hỗ trợ. |
| Mốc cập nhật tiếp theo | Thời điểm hoặc khoảng thời gian dự kiến thông báo lại nếu có cam kết. |
| Kênh tra cứu | Ứng dụng, Internet Banking, hotline hoặc mã tra cứu. |

### 4.2. Mẫu thông báo khi chưa có kết quả cuối

**Mẫu A — đã tiếp nhận, chưa có kết quả cuối**

> Giao dịch chuyển tiền 120.000.000 VND, mã tham chiếu PAY-9101 đã được tiếp nhận và đang xử lý. Hiện chưa có kết quả cuối. Vui lòng không tạo lệnh chuyển tiền mới cho cùng khoản thanh toán. Bạn có thể tra cứu bằng mã PAY-9101. Chúng tôi sẽ cập nhật khi có kết quả.

**Mẫu B — chưa xác định ngân hàng đã xử lý đến đâu**

> Chúng tôi chưa nhận được kết quả xác nhận cho giao dịch PAY-9102 trị giá 60.000.000 VND. Trạng thái hiện tại là chưa xác định kết quả; điều này không có nghĩa giao dịch đã thất bại. Vui lòng không gửi lại lệnh. Hãy kiểm tra trạng thái trong lịch sử giao dịch hoặc liên hệ hỗ trợ với mã PAY-9102.

**Mẫu C — tài khoản đã Ghi Nợ, settlement còn chờ**

> Giao dịch PAY-9103 trị giá 80.000.000 VND đã được Ghi Nợ từ tài khoản nguồn. Ngân hàng đang chờ xác nhận quyết toán từ hệ thống thanh toán. Trạng thái người thụ hưởng chưa được xác nhận. Vui lòng không tạo lệnh mới cho cùng khoản thanh toán.

### 4.3. Mẫu thông báo khi có kết quả cuối

| Kết quả | Nội dung cần thể hiện |
|---|---|
| Đã quyết toán | Mã giao dịch, số tiền, thời điểm và trạng thái settlement. Chỉ nêu người thụ hưởng đã được ghi Có nếu có xác nhận. |
| Bị từ chối | Mã giao dịch, lý do có thể công khai, tác động tài khoản và trạng thái hold. |
| Đã hủy | Xác nhận hủy thành công, thời điểm và số tiền giữ đã được giải phóng nếu có. |
| Đã trả lại | Số tiền đã được hoàn, thời điểm Ghi Có và phí bị khấu trừ nếu có. |
| Đã ghi Nợ, còn chờ settlement | Nêu rõ tiền đã rời ledger tài khoản nguồn nhưng kết quả quyết toán còn chờ. |

### 4.4. Ngôn ngữ không được dùng khi chưa có bằng chứng

Không dùng các câu:

- “Giao dịch thất bại” chỉ vì timeout.
- “Tiền đã đến người nhận” khi mới accepted hoặc debit posted.
- “Tiền chưa bị trừ” khi chưa kiểm tra hold và sao kê.
- “Tiền đã được hoàn” khi mới có thông báo return nhưng chưa có credit booking.
- “Bạn có thể gửi lại” khi chưa xác nhận lệnh cũ không còn khả năng thực hiện.

### 4.5. Thông tin nhạy cảm

Không đưa toàn bộ số tài khoản, số thẻ, thông tin định danh, dữ liệu người thụ hưởng hoặc nội dung chuyển tiền nhạy cảm vào SMS/push/email nếu không cần thiết. Dùng mã tham chiếu và che bớt dữ liệu. Thông báo không được chứa thông tin có thể giúp người khác chiếm quyền hoặc giả mạo yêu cầu hỗ trợ.

## 5. Quy trình xử lý khi vượt SLA phản hồi

### 5.1. Quy trình tổng thể

~~~mermaid
flowchart TD
    A[Nhận lệnh hợp lệ] --> B[Bắt đầu đồng hồ SLA theo kênh]
    B --> C[Kiểm tra quyền, hạn mức, số dư và gửi xử lý]
    C --> D{Có kết quả cuối trước deadline?}
    D -->|Có| E[Trả kết quả cuối]
    D -->|Không| F[Tra cứu trạng thái nguồn]
    F --> G{Có bằng chứng trạng thái hiện tại?}
    G -->|Accepted/Processing| H[Trả PROCESSING]
    G -->|Debit posted/Settlement pending| I[Thông báo đã Ghi Nợ, còn chờ quyết toán]
    G -->|Chưa rõ| J[Trả UNKNOWN, không kết luận thành công/thất bại]
    G -->|Rejected/Settled/Returned| K[Trả kết quả cuối có bằng chứng]
    H --> L[Gửi thông báo và giữ mã tham chiếu]
    I --> L
    J --> L
    L --> M[Theo dõi và truy vấn lại cùng Payment ID]
    M --> N{Có kết quả cuối?}
    N -->|Chưa| O[Giữ case, cập nhật theo SLA/escalation]
    O --> M
    N -->|Có| P[Thông báo kết quả cuối và cập nhật lịch sử]
~~~

### 5.2. Bước 1: chốt mốc SLA

Xác định đúng SLA theo kênh, loại giao dịch, số tiền, đồng tiền và giờ làm việc. Lưu start time, deadline, timezone, phiên bản cấu hình và lý do tạm dừng nếu có.

### 5.3. Bước 2: tra cứu trạng thái trước khi gửi thông báo

Khi gần hoặc vượt deadline, tra cứu theo Payment ID/End-to-End ID. Nếu có trạng thái mới, dùng trạng thái đó. Nếu nguồn chưa cập nhật, ghi rõ source_as_of và giữ UNKNOWN.

### 5.4. Bước 3: xác định tác động lên tài khoản

Kiểm tra:

- Có hold/reservation không.
- Ledger đã có debit/credit chưa.
- Available đã giảm bao nhiêu.
- Clearing/settlement có trạng thái nào.
- Có phí đã thu riêng không.
- Có return/reversal không.

Không suy luận số dư từ trạng thái giao diện. Nếu chưa có dữ liệu ledger mới, thông báo không khẳng định đã hoặc chưa trừ tiền.

### 5.5. Bước 4: gửi thông báo và giữ tham chiếu

Thông báo phải liên kết với cùng Payment ID, không tạo giao dịch mới. Lưu message ID của thông báo, kênh gửi, thời điểm, trạng thái giao hàng và phiên bản nội dung.

### 5.6. Bước 5: tiếp tục theo dõi

Tiếp tục truy vấn trạng thái theo chu kỳ SLA. Nếu quá SLA xử lý tổng, tạo/escalate case cho Payment Operations/Reconciliation và cập nhật khách theo mốc cam kết. Khi có kết quả cuối, gửi thông báo cuối và ngừng các thông báo tiến độ không còn cần thiết.

## 6. Tác động của thông báo đến ledger, hold và số dư khả dụng

Thông báo chỉ phản ánh trạng thái nghiệp vụ; việc gửi thông báo không tự tạo hoặc thay đổi bút toán. Cần tách sự kiện thông báo khỏi sự kiện tài chính.

### 6.1. Công thức số dư khả dụng

\[
Available=Ledger-Holds-Restrictions+EligibleOD
\]

Trong đó:

- Ledger: số dư đã ghi sổ.
- Holds: khoản giữ tiền cho giao dịch đang chờ.
- Restrictions: phong tỏa/hạn chế khác.
- EligibleOD: phần thấu chi còn khả dụng được phép sử dụng.

### 6.2. Đã giữ tiền nhưng chưa Ghi Nợ

Tài khoản có ledger 500 triệu VND. Giao dịch 120 triệu được accepted và hold thành công:

- Ledger vẫn 500 triệu.
- Hold tăng 120 triệu.
- Available giảm còn 380 triệu nếu không có hạn chế/OD khác.

Thông báo đúng: “Đã giữ 120 triệu cho giao dịch đang xử lý; chưa có xác nhận Ghi Nợ cuối cùng.” Không thông báo “đã trừ 120 triệu” nếu chỉ có hold.

### 6.3. Đã Ghi Nợ nhưng chưa settlement

Khi debit posted 120 triệu và hold được tiêu thụ/release:

- Ledger giảm còn 380 triệu.
- Hold của giao dịch giảm về 0 hoặc trạng thái đã chuyển đổi.
- Available còn 380 triệu nếu không có giao dịch khác.

Thông báo đúng: “Tài khoản nguồn đã được Ghi Nợ 120 triệu; giao dịch đang chờ quyết toán.” Không thông báo người nhận đã nhận tiền nếu chưa có bằng chứng.

### 6.4. Rejected và release hold

Nếu ngân hàng xác nhận rejected trước posting:

- Ledger không đổi.
- Hold được release sau xác nhận.
- Available tăng lại đúng số hold được giải phóng.
- Phí chỉ thu nếu biểu phí có căn cứ.

Thông báo cần nêu trạng thái từ chối và việc giải phóng hold chỉ khi hệ thống xác nhận đã hoàn tất.

### 6.5. Timeout không được tự động release hold

Nếu timeout xảy ra sau khi ngân hàng đã nhận lệnh, hold có thể vẫn cần duy trì. Không release chỉ để làm số dư khả dụng tăng lên khi ngân hàng vẫn có thể thực hiện giao dịch. Cần tra cứu trạng thái hoặc áp dụng quy tắc hết hạn hold có kiểm soát.

## 7. Phân biệt retry cùng lệnh với hai giao dịch hợp lệ

Khi khách không nhận được phản hồi, họ có thể nhấn gửi lại. Hệ thống cũng có thể tự retry do lỗi truyền. Cần nhận diện đúng giao dịch gốc để không tạo debit trùng và không loại nhầm lệnh độc lập.

**Retry cùng một lệnh** là cùng Payment/Instruction ID hoặc idempotency key được truyền lại. Message ID có thể mới, nhưng các lần gửi phải quy về cùng giao dịch kinh tế và cùng kết quả.

**Hai giao dịch hợp lệ** là hai Payment ID riêng, có chỉ thị/phê duyệt riêng. Cùng số tiền, người nhận và thời điểm không làm hai lệnh thành một giao dịch.

| Tiêu chí | Retry cùng lệnh | Hai giao dịch hợp lệ |
|---|---|---|
| Payment/Instruction ID | Cùng ID gốc. | Hai ID riêng. |
| Idempotency key | Cùng khóa. | Khóa riêng. |
| Message ID | Có thể khác nhau. | Thông điệp riêng của từng lệnh. |
| Phê duyệt | Thuộc cùng nội dung/phiên bản đã duyệt. | Mỗi lệnh có phê duyệt riêng. |
| Booking reference | Một tác động tài chính cho lệnh gốc. | Hai booking nếu cả hai được thực hiện. |
| Hold/debit | Một lần. | Có thể hai hold và hai debit. |
| Thông báo | Cập nhật cùng lịch sử giao dịch. | Thông báo riêng cho từng Payment ID. |

### 7.1. Ví dụ retry sau timeout

Khách gửi PAY-9101 chuyển 120 triệu VND lúc 14:00. Kênh chờ 15 giây nhưng không có phản hồi cuối. Ngân hàng đã accepted và tạo một hold 120 triệu, nhưng chưa có debit posted.

Kết quả đúng:

- Trả trạng thái PROCESSING/UNKNOWN theo bằng chứng.
- Gửi thông báo gắn PAY-9101.
- Hiển thị hold 120 triệu và ledger chưa đổi nếu đã xác nhận.
- Hướng dẫn khách không tạo lệnh mới.
- Nếu khách nhấn gửi lại, truy vấn PAY-9101 và trả trạng thái cũ.
- Không tạo PAY-9102 chỉ để thử lại cùng khoản thanh toán.

### 7.2. Ví dụ hai lệnh riêng cùng số tiền

Khách lập PAY-9201 và PAY-9202, mỗi lệnh 80 triệu VND cho cùng nhà cung cấp, với hai chỉ thị và phê duyệt riêng. Cả hai đều được ngân hàng tiếp nhận.

Kết quả:

- Hai Payment ID riêng.
- Hai lịch sử trạng thái và thông báo riêng.
- Nếu cả hai được hold, tổng hold có thể là 160 triệu.
- Nếu cả hai được ghi Nợ, ledger giảm 160 triệu.
- Không gộp PAY-9202 thành retry của PAY-9201 chỉ vì số tiền và người nhận giống nhau.

### 7.3. Khi nào được hướng dẫn khách gửi lệnh mới?

Chỉ hướng dẫn tạo lệnh mới khi có bằng chứng đáng tin cậy rằng lệnh cũ đã rejected/cancelled hoặc chưa được ngân hàng tiếp nhận và không còn khả năng được thực hiện; đồng thời đã kiểm tra debit/hold, hạn mức và quy trình của kênh. Nếu kết quả vẫn unknown, tiếp tục tra cứu cùng Payment ID.

## 8. Kênh thông báo và đồng bộ trạng thái

Một giao dịch có thể hiển thị trên ứng dụng, Internet Banking, SMS, email, webhook hoặc host-to-host. Các kênh phải dùng cùng trạng thái nguồn và mã tham chiếu.

| Kênh | Cách thông báo | Kiểm soát |
|---|---|---|
| Ứng dụng ngân hàng | Cập nhật lịch sử giao dịch và push notification. | Hiển thị trạng thái mới nhất, thời điểm cập nhật và hành động. |
| Internet Banking | Hiển thị trạng thái trên danh sách/chi tiết giao dịch. | Cùng Payment ID, không tạo dòng giao dịch mới khi retry. |
| SMS | Nội dung ngắn, mã tham chiếu, trạng thái và hướng dẫn không gửi lại. | Không đưa dữ liệu tài khoản/beneficiary nhạy cảm. |
| Email | Chi tiết trạng thái và mã tra cứu. | Chỉ gửi đến địa chỉ đã đăng ký, hạn chế thông tin nhạy cảm. |
| Webhook/API doanh nghiệp | Gửi sự kiện trạng thái có sequence/version. | Có retry giao nhận thông báo, nhưng không tạo lại payment. |
| Host-to-host/file | Báo trạng thái theo từng dòng và tổng file. | Phân biệt file accepted với từng giao dịch thành phần đã posted/settled. |
| Hotline/chi nhánh | Tra cứu theo mã tham chiếu và xác minh khách. | Không khẳng định trạng thái vượt quá bằng chứng tra cứu. |

### 8.1. Thông báo trùng và thứ tự thông báo

Một trạng thái có thể được gửi qua nhiều kênh. Cần xác định thông báo nào là push bổ sung và thông báo nào là bản ghi trạng thái chính. Không tạo nhiều thông báo giống hệt cho cùng một sự kiện nếu khách đã nhận được thông báo.

Nếu sự kiện đến sai thứ tự, ví dụ SETTLED đến trước ACCEPTED, không được gửi lại thông báo ACCEPTED sau khi đã thông báo SETTLED. Dùng event time, sequence/version và trạng thái hiện tại để ngăn thông báo cũ ghi đè trạng thái mới.

### 8.2. Không để lỗi gửi thông báo làm thay đổi giao dịch

Nếu SMS/push/webhook gửi thất bại:

- Giữ nguyên trạng thái giao dịch.
- Lưu trạng thái delivery của thông báo.
- Thử gửi lại thông báo theo chính sách.
- Không gửi lại payment.
- Cho phép khách tra cứu trạng thái trên kênh chính.
- Không coi thông báo gửi thành công là bằng chứng giao dịch thành công.

### 8.3. Khách không nhận được thông báo

Khách có thể không nhận SMS/push do thiết bị, nhà mạng hoặc thông tin liên hệ. Hệ thống vẫn phải lưu trạng thái giao dịch và cho phép tra cứu bằng mã tham chiếu. Không chuyển trạng thái payment về pending chỉ vì delivery notification thất bại.

## 9. Thông báo trạng thái cho giao dịch batch và file doanh nghiệp

File doanh nghiệp có thể chứa nhiều lệnh. Phản hồi tiếp nhận file không chứng minh mọi dòng đã thành công.

### 9.1. Trạng thái file và trạng thái từng dòng

Cần tách:

- File received.
- File validated.
- File accepted/rejected.
- Batch processing.
- Row accepted/processing/posted/settled/rejected.
- Batch completed/partial/failed.

Ví dụ file có 1.000 dòng, 980 dòng đã xử lý, 15 dòng pending và 5 dòng rejected. Không thông báo “file thành công” nếu 20 dòng chưa hoàn tất hoặc bị từ chối.

### 9.2. Nội dung thông báo batch

Thông báo nên có:

- File ID/batch ID.
- Tổng số dòng.
- Số dòng đã hoàn tất.
- Số dòng đang xử lý.
- Số dòng bị từ chối.
- Tổng số tiền theo từng trạng thái nếu có thể cung cấp.
- Thời điểm snapshot.
- Liên kết tải báo cáo chi tiết an toàn.
- Mốc cập nhật tiếp theo.

Không gửi toàn bộ số tài khoản người nhận qua email hoặc thông báo đẩy.

### 9.3. Retry file và retry từng dòng

Nếu file bị gửi lại, cần xác định file ID/version và dòng giao dịch. Một file retry không được tạo lại mọi giao dịch đã xử lý. Có thể chỉ tiếp tục các dòng chưa có kết quả hoặc dòng được phép gửi lại theo quy trình. Hai dòng có Payment ID khác nhau vẫn là hai giao dịch độc lập dù cùng amount/beneficiary.

## 10. Thông báo khi tải giao dịch tăng cao

Khi tải tăng đột biến, thời gian xử lý có thể kéo dài. Thông báo cần phản ánh mức độ chậm và trạng thái thật, đồng thời không làm tăng thêm tải do truy vấn/nhấn gửi lại liên tục.

### 10.1. Phân biệt chậm do hàng đợi và chậm do đối tác

Có thể phân loại nguyên nhân vận hành:

- Đang chờ xử lý trong hàng đợi nội bộ.
- Đang kiểm tra quyền/số dư/hạn mức.
- Đang chờ ngân hàng/đối tác phản hồi.
- Đang chờ clearing/settlement.
- Đang chờ cập nhật sao kê hoặc kết quả đối soát.
- Kênh thông báo bị chậm nhưng payment đã có kết quả.

Chỉ nêu nguyên nhân cụ thể cho khách khi có bằng chứng và chính sách cho phép. Nếu không, dùng câu “giao dịch đang được xử lý, chưa có kết quả cuối”.

### 10.2. Không tạo thêm giao dịch do khách gửi lại

Khi hệ thống đang quá tải, khách có thể thấy ứng dụng chậm và nhấn nút nhiều lần. Cần:

- Giữ một Payment ID cho một yêu cầu đã nhận.
- Hiển thị trạng thái đang xử lý và mã tham chiếu.
- Vô hiệu hóa thao tác gửi lại cùng yêu cầu khi lệnh đang pending, nếu phù hợp trải nghiệm kênh.
- Cho phép tra cứu trạng thái mà không tạo payment mới.
- Nếu khách thực sự muốn lập giao dịch thứ hai, yêu cầu thao tác tạo lệnh mới và phê duyệt riêng, có cảnh báo xác nhận.

### 10.3. SLA và chỉ số vận hành

Theo dõi ít nhất:

- Tỷ lệ phản hồi tiếp nhận trong SLA.
- Tỷ lệ có kết quả cuối trong SLA.
- P50/P95/P99 thời gian phản hồi.
- P95/P99 thời gian từ accepted đến posted/settled.
- Số lượng giao dịch pending/unknown.
- Tuổi giao dịch pending lâu nhất.
- Số timeout theo kênh và loại giao dịch.
- Tỷ lệ retry trên mỗi Payment ID.
- Số nghi vấn debit/hold trùng.
- Tỷ lệ thông báo gửi thành công và độ trễ thông báo.
- Số case quá SLA và thời gian xử lý tra soát.
- Số sai lệch ledger/available/clearing.

P95/P99 giúp thấy nhóm giao dịch chậm ở phần đuôi phân phối. Ví dụ P50 là 2 giây nhưng P99 là 45 giây nghĩa là một nhóm nhỏ khách hàng chờ lâu đáng kể. Không dùng trung bình để che khuất các giao dịch vượt SLA.

### 10.4. Mốc cập nhật khi tải cao

Nếu chưa có kết quả cuối, có thể thông báo mốc cập nhật tiếp theo theo SLA vận hành. Không hứa giờ hoàn tất nếu không có cơ sở. Nếu ETA chưa thể xác định, nêu rằng ngân hàng sẽ cập nhật khi có thay đổi trạng thái và cung cấp kênh tra cứu.

### 10.5. Ưu tiên và công bằng

Giao dịch có thể được ưu tiên theo loại dịch vụ, cut-off, giá trị, mức độ ảnh hưởng hoặc cam kết khách hàng. Quy tắc ưu tiên phải được công bố nội bộ và không làm mất các giao dịch khác. Thông báo cho khách không nên hứa giao dịch được ưu tiên nếu không có chính sách thực tế.

## 11. SLA, escalation và trách nhiệm xử lý

Mỗi trạng thái quá SLA cần có owner và hành động tiếp theo.

| Vai trò | Trách nhiệm |
|---|---|
| Payment Operations | Tra cứu Payment ID, bank reference, trạng thái và xử lý ngoại lệ giao dịch. |
| Reconciliation | Đối chiếu ledger, hold, sao kê, clearing và case unknown. |
| Channel Support | Kiểm tra thời gian phản hồi, delivery notification và lỗi kênh. |
| Treasury/Settlement | Theo dõi clearing, nostro và kết quả quyết toán. |
| Branch/Relationship team | Hỗ trợ khách xác minh chỉ thị và hướng dẫn theo trạng thái. |
| Customer Service | Tra cứu theo mã tham chiếu, truyền đạt đúng trạng thái và không yêu cầu gửi lại khi unknown. |
| Supervisor | Escalate giao dịch trọng yếu, phê duyệt điều chỉnh và giám sát SLA. |

### 11.1. Trường theo dõi SLA

- Payment ID.
- Kênh và loại giao dịch.
- SLA profile/version.
- SLA start time và deadline.
- Acknowledgement time.
- First response time.
- Final status time.
- Posting/settlement time.
- Timeout event time.
- Last status source/as-of.
- Last notification time và delivery status.
- Owner, next action và escalation level.

### 11.2. Quy tắc escalation

Escalate khi:

- Không có acknowledgement trong SLA.
- Giao dịch vẫn unknown sau thời gian xử lý tổng.
- Có debit nhưng chưa có settlement/reference trong ngưỡng quy định.
- Hold còn sau khi ngân hàng xác nhận rejected/cancelled.
- Có hai debit cho cùng Payment ID.
- Có hai hold hoặc hai fee event do retry.
- Số dư ledger/available sai hoặc vượt hạn mức.
- Thông báo sai trạng thái đã được gửi cho khách.
- Batch doanh nghiệp có nhiều dòng quá SLA.
- Giao dịch trọng yếu gần cut-off hoặc qua ngày vẫn chưa rõ.

### 11.3. Thông báo khi vượt SLA tổng

Khi vượt SLA xử lý tổng, thông báo phải:

- Nêu giao dịch vẫn đang được tra soát.
- Nêu tác động tài khoản chỉ khi đã xác nhận.
- Cho biết mã case hoặc mã giao dịch.
- Nêu thời điểm cập nhật tiếp hoặc kênh liên hệ.
- Không hứa thời điểm hoàn tất không có căn cứ.
- Không yêu cầu khách gửi lại lệnh khi trạng thái chưa rõ.

## 12. Nhật ký thông báo và bằng chứng

Mỗi lần gửi thông báo cần được lưu để chứng minh khách đã được cung cấp thông tin nào tại thời điểm nào.

| Trường | Nội dung |
|---|---|
| Notification ID | Mã duy nhất của lần gửi. |
| Payment ID | Giao dịch được thông báo. |
| Status version/event ID | Trạng thái/sự kiện làm phát sinh thông báo. |
| Template/version | Phiên bản mẫu nội dung. |
| Channel | App, push, SMS, email, webhook hoặc kênh khác. |
| Recipient reference | Tham chiếu người nhận đã đăng ký; không cần lưu lộ dữ liệu nhạy cảm trong báo cáo. |
| Created/sent/delivered time | Thời điểm tạo, gửi và giao thành công nếu có. |
| Delivery result | Sent, delivered, failed, expired hoặc retrying. |
| Content variables | Mã giao dịch, số tiền hiển thị, trạng thái và mốc cập nhật. |
| Source status/as-of | Nguồn và thời điểm trạng thái được dùng để tạo thông báo. |
| Retry count | Số lần thử gửi thông báo. |
| Audit actor | Hệ thống/người kích hoạt và lý do. |

### 12.1. Phân biệt retry thông báo với retry giao dịch

Thông báo SMS bị lỗi có thể được gửi lại cùng Notification ID/event key theo chính sách. Việc này không được tạo payment mới. Retry giao dịch là hành động khác, phải giữ Payment ID/idempotency key và tra cứu trạng thái gốc trước khi gửi lại.

### 12.2. Thông báo sai phải có cơ chế đính chính

Nếu đã gửi “thành công” nhưng sau đó có bằng chứng giao dịch bị return, phải gửi thông báo cập nhật/đính chính phù hợp, giữ thông báo cũ trong lịch sử và nêu trạng thái mới. Không xóa dấu vết thông báo sai. Nếu thông báo “thất bại” đã gửi nhưng ngân hàng xác nhận đã posted, phải chủ động đính chính và xử lý rủi ro khách tạo lệnh trùng.

## 13. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Timeout trước khi ngân hàng nhận lệnh | Không có ACK, không có bank reference. | Trả UNKNOWN; tra cứu theo Payment ID; không kết luận thất bại chỉ từ timeout. |
| Timeout sau accepted | Bank status accepted, channel không có kết quả cuối. | Thông báo đang xử lý; giữ cùng Payment ID. |
| Timeout sau khi có hold | Available giảm, ledger chưa đổi. | Thông báo đã giữ tiền nếu có bằng chứng; không nói đã Ghi Nợ. |
| Timeout sau debit posted | Sao kê có debit nhưng kênh timeout. | Thông báo đã Ghi Nợ, settlement có thể còn chờ; không retry payment. |
| Accepted nhưng status query stale | Nguồn chưa cập nhật đến thời điểm hiện tại. | Nêu trạng thái theo thời điểm dữ liệu; tiếp tục tra cứu. |
| Rejected nhưng hold chưa release | Có rejection reference, hold còn tồn tại. | Giữ case mở; chỉ thông báo hold đã release sau xác nhận. |
| Settled nhưng beneficiary credit chưa xác nhận | Clearing settled, thiếu thông tin tài khoản nhận. | Chỉ thông báo settled theo kênh; không khẳng định người nhận đã thấy tiền. |
| Return sau thông báo thành công | Có credit return reference sau đó. | Gửi thông báo cập nhật, giữ lịch sử debit và return. |
| Hai lệnh riêng cùng số tiền | Hai Payment ID/phê duyệt khác nhau. | Gửi thông báo riêng; không gộp do nội dung giống nhau. |
| Retry cùng Payment ID nhưng Message ID mới | Có nhiều message cho một payment. | Nhóm cùng lịch sử; không tạo thông báo giao dịch mới như payment độc lập. |
| Thông báo pending đến sau thông báo settled | Sự kiện cũ được giao trễ. | Chặn thông báo cũ hoặc đánh dấu lịch sử; không làm trạng thái hiện tại lùi lại. |
| SMS/push gửi thất bại | Payment có trạng thái nhưng notification delivery fail. | Retry notification theo chính sách; payment không thay đổi. |
| Webhook nhận nhiều lần | Đối tác retry callback. | Dùng event ID/sequence; xử lý một lần về mặt nghiệp vụ. |
| Batch file chỉ một phần hoàn tất | File accepted nhưng nhiều dòng pending/rejected. | Thông báo trạng thái file và từng dòng riêng. |
| Tải cao làm P99 vượt SLA | Một nhóm giao dịch phản hồi rất chậm. | Gửi pending/unknown đúng hạn, tăng theo dõi và escalation; không tạo success giả. |
| Giao dịch quá SLA tổng | Chưa có kết quả cuối theo cam kết xử lý. | Mở case tra soát, owner, next update và thông báo chậm xử lý. |
| Hai giao dịch cùng trừ vượt available | Hai lệnh đồng thời dùng số dư cũ. | Kiểm tra hold/debit; ngăn vượt số dư/hạn mức và đối soát từng payment. |
| Lỗi thông báo làm khách gửi lại | Khách không nhận push/SMS nhưng payment đã accepted. | Cho tra cứu theo Payment ID; hướng dẫn không tạo lệnh mới. |
| Giao dịch pending qua ngày | SLA/cut-off qua business date. | Giữ case và hold hợp lệ, cập nhật aging và tiếp tục tra soát. |
| Thông báo nhầm số tiền hoặc trạng thái | Template dùng dữ liệu cũ/sai phiên bản. | Đính chính, lưu audit, xác minh các kênh đã nhận thông báo. |

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra thông báo trạng thái khi giao dịch vượt thời gian phản hồi đã cam kết. SLA cụ thể, nguồn trạng thái có thẩm quyền và nội dung thông báo phải được cấu hình theo hợp đồng/kênh.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Giao dịch có kết quả cuối trong SLA phản hồi. | Trả kết quả cuối; không gửi thông báo pending không cần thiết. |
| AC-02 | Hết SLA phản hồi nhưng chưa có kết quả cuối. | Trả PROCESSING/UNKNOWN theo bằng chứng; cung cấp Payment ID để tra cứu. |
| AC-03 | Timeout xảy ra trước khi có ACK ngân hàng. | Không kết luận failed; thông báo chưa rõ kết quả và hướng dẫn không gửi lại. |
| AC-04 | Ngân hàng đã accepted nhưng chưa posted. | Thông báo đã tiếp nhận/đang xử lý; không nói đã Ghi Nợ hoặc settled. |
| AC-05 | Có hold nhưng chưa debit posted. | Thông báo đã giữ tiền nếu có bằng chứng; ledger không bị mô tả là đã giảm. |
| AC-06 | Debit posted nhưng settlement pending. | Thông báo đã Ghi Nợ và còn chờ quyết toán; không khẳng định beneficiary credited. |
| AC-07 | Settlement đã hoàn tất và có bằng chứng. | Gửi thông báo kết quả cuối với booking/settlement reference phù hợp. |
| AC-08 | Rejected có xác nhận cuối. | Thông báo từ chối và lý do được phép công khai; kiểm tra hold/debit trước khi nói tiền không bị trừ. |
| AC-09 | Giao dịch bị return sau thông báo thành công. | Gửi thông báo cập nhật/đính chính; giữ lịch sử debit và return. |
| AC-10 | Cùng Payment ID được retry với Message ID khác. | Cùng một lịch sử giao dịch; không tạo debit/hold/notification payment độc lập lần hai. |
| AC-11 | Hai Payment ID riêng cùng số tiền và beneficiary. | Hai giao dịch riêng, hai trạng thái/thông báo riêng nếu cả hai được tiếp nhận. |
| AC-12 | Khách nhấn gửi lại khi giao dịch còn unknown. | Tra cứu và trả trạng thái Payment ID gốc; không tự tạo payment mới. |
| AC-13 | Khách tạo lệnh thứ hai có chủ ý. | Tạo Payment ID riêng và kiểm tra quyền, số dư, hạn mức/phê duyệt riêng. |
| AC-14 | Hold chuyển thành debit posted. | Hold được tiêu thụ/release đúng; available không giảm hai lần; thông báo theo trạng thái mới. |
| AC-15 | Rejected và hold đã release. | Ledger không đổi nếu chưa debit; available tăng đúng; chỉ thông báo release sau xác nhận. |
| AC-16 | Timeout sau debit posted nhưng trước phản hồi kênh. | Tra cứu booking; thông báo đã Ghi Nợ; không gửi payment retry. |
| AC-17 | Nguồn trạng thái có watermark cũ. | Hiển thị source_as_of/last updated; không khẳng định trạng thái mới hơn dữ liệu nguồn. |
| AC-18 | Sự kiện PROCESSING đến sau SETTLED. | Không làm trạng thái hiện tại lùi lại; bỏ qua hoặc lưu như sự kiện cũ. |
| AC-19 | Thông báo pending và settled cùng được kích hoạt gần nhau. | Chỉ phát thông báo phù hợp với trạng thái mới nhất; không gửi pending sau final. |
| AC-20 | SMS/push/webhook thất bại. | Lưu delivery failure và retry notification theo chính sách; payment không đổi trạng thái. |
| AC-21 | Webhook/callback được gửi lại nhiều lần. | Xử lý idempotent theo notification/event ID; không tạo giao dịch hoặc trạng thái trùng. |
| AC-22 | Giao dịch vượt SLA xử lý tổng. | Tạo/escalate case, gán owner và thông báo chậm xử lý với mốc cập nhật tiếp theo. |
| AC-23 | Batch file có dòng success, pending và rejected. | Hiển thị trạng thái file và số lượng/trạng thái từng dòng; không báo toàn file thành công. |
| AC-24 | Thông báo chứa dữ liệu tài khoản/beneficiary. | Che/mask dữ liệu theo chính sách; chỉ hiển thị thông tin tối thiểu cần thiết. |
| AC-25 | Khách tra cứu giao dịch sau khi không nhận push/SMS. | Hiển thị trạng thái nguồn mới nhất và cùng Payment ID; không tạo payment mới. |
| AC-26 | Tải cao làm P95/P99 vượt SLA. | Trả pending/unknown đúng ngưỡng, lưu SLA breach và theo dõi độ trễ đuôi. |
| AC-27 | Hai lệnh đồng thời cùng trích một tài khoản. | Kiểm tra hold/available nhất quán; không vượt số dư/hạn mức; thông báo riêng từng lệnh. |
| AC-28 | Giao dịch pending qua ngày nghiệp vụ. | Giữ Payment ID/case/hold hợp lệ, cập nhật thời gian và tiếp tục tra soát; không reset trạng thái. |
| AC-29 | Thông báo trước đó sai trạng thái hoặc số tiền. | Gửi đính chính, lưu nội dung cũ/mới, nguồn và thời điểm; kiểm tra các kênh đã nhận. |
| AC-30 | Đóng case giao dịch đã vượt SLA. | Có trạng thái cuối, bằng chứng, ledger/hold/settlement khớp, lịch sử thông báo, owner và resolution reference. |

Mỗi ca nghiệm thu cần lưu Payment ID, Message ID, End-to-End ID/idempotency key, SLA profile/version, start time, deadline, acknowledgement time, timeout time, trạng thái nguồn, source_as_of, ledger/available/hold, booking/settlement reference, Notification ID, template version, channel, delivery result, owner và resolution code. Với retry, phải chứng minh cùng một Payment ID chỉ có một tác động tài chính. Với hai lệnh hợp lệ, phải chứng minh mỗi Payment ID có lịch sử và phê duyệt riêng, được kiểm tra số dư/hạn mức riêng và nhận thông báo riêng.

## 15. Checklist kiểm tra thông báo quá SLA

- SLA nào áp dụng cho kênh và loại giao dịch?
- Đồng hồ SLA bắt đầu ở thời điểm nào?
- Có điều kiện tạm dừng SLA không và đã lưu bằng chứng chưa?
- Đã vượt SLA phản hồi hay SLA xử lý tổng?
- Ngân hàng đã nhận lệnh chưa?
- Trạng thái cuối đã có chưa?
- Nguồn trạng thái cập nhật đến thời điểm nào?
- Payment ID và End-to-End ID là gì?
- Có các Message ID retry nào?
- Có hold không, số tiền và Hold ID là gì?
- Ledger đã bị Ghi Nợ/Ghi Có chưa?
- Settlement đã hoàn tất chưa?
- Có bằng chứng beneficiary credited không?
- Nội dung thông báo có phản ánh đúng trạng thái không?
- Có nói rõ khách không nên gửi lại khi kết quả còn unknown không?
- Có nêu mã tham chiếu và thời điểm cập nhật không?
- Có hứa ETA mà không có căn cứ không?
- Có thông báo trùng hoặc sự kiện cũ đến muộn không?
- Notification delivery có thành công không?
- Nếu gửi thông báo thất bại, payment có bị giữ nguyên trạng thái không?
- Nếu batch, trạng thái file và từng dòng đã tách chưa?
- P95/P99 và số giao dịch quá SLA có được theo dõi không?
- Có owner và next action cho case chưa rõ không?
- Có escalation khi vượt SLA tổng không?
- Điều kiện đóng case và bằng chứng cuối đã đủ chưa?

Thông báo khi giao dịch vượt thời gian phản hồi cam kết phải nói đúng điều ngân hàng đã xác nhận tại thời điểm gửi. Timeout không phải thất bại; accepted không phải posted; posted không phải settlement; settlement không tự động chứng minh người thụ hưởng đã thấy tiền nếu thiếu xác nhận. Một retry cùng Payment ID chỉ cập nhật trạng thái của giao dịch gốc, trong khi hai Payment ID độc lập phải được theo dõi riêng. Thông báo cần có mã tham chiếu, trạng thái, tác động tài khoản đã xác nhận, thời điểm dữ liệu và hướng dẫn tiếp theo; đối soát ledger, hold, clearing và lịch sử thông báo là căn cứ để kết luận và đóng case.

