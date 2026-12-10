# Đối chiếu dữ liệu và xử lý khoảng trạng thái không chắc chắn

Sau một sự cố nghiêm trọng, khôi phục được máy chủ hoặc mở lại lưu lượng chưa chứng minh dữ liệu đã đầy đủ và nhất quán. Một giao dịch có thể đã commit ở hệ thống cũ nhưng phản hồi chưa đến client; một bản ghi có thể đã được sao chép sang vùng dự phòng nhưng sự kiện tương ứng chưa được chuyển tiếp; hoặc bản sao phục hồi có thể thiếu những thay đổi nằm ngoài điểm khôi phục đã chọn. Khi hai phía không có đủ bằng chứng để kết luận một thao tác đã hoàn tất hay chưa, hệ thống tồn tại một **khoảng trạng thái không chắc chắn** cần được quản lý và đối chiếu có kiểm soát.

Bài học thuộc chương **Khôi phục thảm họa**, trong module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Module tập trung vào kiểm thử độ tin cậy qua SLI/SLO, chạy dài hạn, fault injection, failover và khôi phục sau sự cố; người học cần xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và xác minh bằng chứng phục hồi theo RTO/RPO. Chủ đề này hướng dẫn xác định phần dữ liệu đã được xác nhận, phần còn thiếu hoặc trùng lặp, và phần chưa thể kết luận sau failover hay restore.

Sau bài học, người học có thể:

- Giải thích vì sao phản hồi bị mất hoặc điểm khôi phục không bao phủ toàn bộ thao tác có thể tạo ra trạng thái không chắc chắn.
- Xác định ranh giới dữ liệu đã commit, điểm khôi phục, watermark và phạm vi cần đối chiếu.
- Phân loại bản ghi thành đã xác nhận, bị thiếu, trùng, xung đột hoặc chưa rõ kết quả.
- Thiết kế quy trình đối chiếu dựa trên định danh ổn định, log giao dịch và bất biến nghiệp vụ.
- Xử lý thao tác chưa rõ bằng tra cứu, replay idempotent hoặc hành động bù trừ có kiểm soát.
- Thu thập bằng chứng để chứng minh tính toàn vẹn dữ liệu và mục tiêu RTO/RPO.

## 1. Khoảng trạng thái không chắc chắn hình thành như thế nào

Trong một hệ thống phân tán, client, dịch vụ nghiệp vụ, cơ sở dữ liệu, message broker và vùng dự phòng không nhất thiết quan sát một thao tác cùng lúc. Một thành phần có thể đã ghi bền vững thay đổi trong khi thành phần khác chưa nhận được xác nhận. Nếu sự cố xảy ra ở thời điểm đó, quá trình khôi phục có thể đưa hệ thống về một trạng thái mà một số thao tác đã được ghi, một số thao tác chưa được ghi và một số thao tác chưa thể xác định chỉ từ phản hồi ban đầu.

Ví dụ, client gửi yêu cầu tạo đơn hàng. Dịch vụ ghi đơn hàng và commit giao dịch, sau đó mất kết nối trước khi trả phản hồi. Client thấy timeout và không biết đơn hàng đã được tạo. Cùng lúc đó, vùng dự phòng có thể đã nhận bản ghi đơn hàng nhưng chưa nhận sự kiện trừ tồn kho. Nếu client gửi lại yêu cầu như một đơn hàng mới, hệ thống có nguy cơ tạo đơn trùng. Nếu nhóm vận hành kết luận đơn hàng thất bại chỉ vì client timeout, đối soát sau phục hồi có thể bỏ qua một giao dịch đã commit.

Một khoảng trạng thái không chắc chắn cũng xuất hiện khi:

- Primary bị mất kết nối sau khi ghi dữ liệu nhưng trước khi replication hoặc xác nhận hoàn tất.
- Failover xảy ra khi một số request vẫn đang chạy hoặc đang chờ commit.
- Backup hoặc snapshot được tạo ở một thời điểm khác với log giao dịch, event stream hoặc bản sao dữ liệu phụ thuộc.
- Restore đưa cơ sở dữ liệu về điểm trước một số thao tác đã được xác nhận ở phía ứng dụng.
- Message broker đã nhận thông điệp nhưng consumer chưa commit thay đổi nghiệp vụ, hoặc consumer đã commit nhưng ACK bị mất.
- Hai vùng cùng nhận ghi trong một khoảng split brain trước khi cơ chế fencing ngăn vùng cũ tiếp tục hoạt động.

### Trạng thái thực tế và trạng thái được quan sát

Cần phân biệt điều đã xảy ra với điều hệ thống có bằng chứng để kết luận:

| Góc nhìn | Ví dụ | Giới hạn |
| --- | --- | --- |
| Trạng thái nghiệp vụ | Đơn hàng đã commit trong cơ sở dữ liệu | Có thể chưa được dịch vụ khác xử lý |
| Trạng thái client | Client nhận timeout | Không chứng minh thao tác thất bại |
| Trạng thái replication | Replica đã nhận log đến một vị trí nhất định | Không tự chứng minh mọi side effect bên ngoài đã hoàn tất |
| Trạng thái message broker | Broker đã lưu thông điệp | Không chứng minh consumer đã commit tác động |
| Trạng thái backup/restore | Cơ sở dữ liệu được phục hồi đến một recovery point | Có thể thiếu thay đổi sau điểm đó |

Không nên dùng một tín hiệu đơn lẻ như HTTP timeout, ACK của broker, health check hoặc số lượng bản ghi để kết luận toàn bộ quy trình đã hoàn tất. Cần nối các bằng chứng bằng operation ID, transaction ID, event ID, sequence number hoặc vị trí log phù hợp.

## 2. Xác định ranh giới khôi phục và phạm vi đối chiếu

Trước khi đối chiếu, nhóm khôi phục cần xác định dữ liệu nào đã được bảo vệ và dữ liệu nào có thể nằm ngoài điểm khôi phục. Với cơ sở dữ liệu có write-ahead log, có thể dùng log sequence number hoặc vị trí log tương đương. Với hệ thống sự kiện, có thể dùng offset hoặc sequence number của partition. Với dịch vụ nghiệp vụ, có thể dùng transaction ID hoặc operation ID. Mỗi loại dữ liệu có thể có một ranh giới khác nhau.

Các khái niệm cần thống nhất:

- **Recovery point:** thời điểm hoặc vị trí logic mà dữ liệu được khôi phục về. Nó có thể được biểu diễn bằng timestamp, LSN, offset, snapshot ID hoặc một tập mốc tương ứng.
- **Replication lag:** khoảng cách giữa vị trí dữ liệu đã được tạo ở nguồn và vị trí đã được áp dụng ở bản sao. Cần xác định đơn vị đo và nguồn đo.
- **Watermark:** mốc cho biết dữ liệu hoặc sự kiện đã được xử lý đến đâu theo một luồng cụ thể.
- **Durable commit:** thay đổi đã được ghi bền vững theo cam kết của hệ thống lưu trữ.
- **Cutover point:** mốc tổ chức chuyển lưu lượng hoặc quyền ghi sang hệ thống phục hồi.
- **Reconciliation window:** khoảng dữ liệu và thao tác cần được đối chiếu, thường bao gồm vùng quanh thời điểm lỗi, failover, restore và cutover.

Một timestamp không phải lúc nào cũng là mốc đủ tin cậy, đặc biệt khi sự cố có liên quan đến đồng hồ. Ưu tiên định danh giao dịch, sequence number, LSN, offset và log commit có thứ tự rõ ràng. Nếu cần dùng timestamp, phải ghi rõ nguồn đồng hồ, độ lệch đã biết và giới hạn chính xác.

### Xây dựng timeline khôi phục

Một timeline hữu ích có thể bao gồm:

1. Thời điểm hoặc vị trí cuối cùng được xác nhận trên primary.
2. Mốc cuối cùng replica đã nhận và áp dụng.
3. Thời điểm phát hiện sự cố và bắt đầu cô lập hệ thống lỗi.
4. Recovery point được chọn cho restore hoặc failover.
5. Mốc log hoặc event cuối cùng được replay.
6. Thời điểm vùng phục hồi được mở cho kiểm tra hoặc nhận lưu lượng.
7. Mốc kết thúc đối chiếu và xác nhận các bất biến nghiệp vụ.

Timeline cần liên kết với từng nguồn dữ liệu. Một snapshot cơ sở dữ liệu và một event stream có thể có watermark khác nhau; không được coi chúng đồng bộ chỉ vì có timestamp gần nhau.

## 3. Phân loại dữ liệu và thao tác trước khi xử lý

Không nên bắt đầu replay toàn bộ hoặc sửa trực tiếp dữ liệu ngay khi phát hiện chênh lệch. Trước tiên, phân loại từng thao tác hoặc nhóm bản ghi theo bằng chứng hiện có.

| Nhóm | Dấu hiệu | Cách xử lý ban đầu |
| --- | --- | --- |
| Đã xác nhận hoàn tất | Có commit record hoặc bằng chứng bền vững và các bất biến liên quan đều đúng | Giữ nguyên, ghi nhận kết quả đối chiếu |
| Chưa được tiếp nhận | Có bằng chứng nguồn có thẩm quyền xác nhận request chưa được ghi nhận | Có thể gửi lại theo hợp đồng nghiệp vụ |
| Đã tiếp nhận nhưng đang xử lý | Operation record ở trạng thái đang chạy hoặc có bước chưa kết thúc | Tiếp tục theo dõi cùng danh tính thao tác |
| Kết quả không xác định | Thiếu bằng chứng để xác nhận commit hoặc rollback; phản hồi có thể đã mất | Giữ trạng thái pending/unknown và tra cứu thêm |
| Bị thiếu sau khôi phục | Có bằng chứng thao tác đã commit ở nguồn nhưng không xuất hiện trong đích phục hồi | Kiểm tra log, replication và replay theo ranh giới an toàn |
| Bị trùng | Nhiều bản ghi hoặc side effect cùng đại diện một ý định nghiệp vụ | Deduplicate theo định danh và quy tắc nghiệp vụ |
| Xung đột | Hai phía có giá trị khác nhau cho cùng một thực thể hoặc phiên bản | Dựa trên quy tắc sở hữu dữ liệu và lịch sử phiên bản để phân xử |
| Không còn hiệu lực | Thao tác hết hạn hoặc đã bị hủy hợp lệ | Áp dụng quy tắc bỏ qua, hủy hoặc bù trừ |

UNKNOWN không phải là một kết quả thất bại cuối cùng. Nó thể hiện rằng bằng chứng hiện tại chưa đủ. Trạng thái này cần có người hoặc quy trình sở hữu, thời hạn xử lý, dữ liệu cần tra cứu và điều kiện để chuyển sang trạng thái cuối. Nếu để trạng thái không xác định tồn tại vô hạn, hàng đợi đối soát sẽ tích lũy và làm sai lệch số liệu vận hành.

## 4. Chọn nguồn có thẩm quyền và bằng chứng đáng tin cậy

Khi hai bản sao không khớp, cần biết hệ thống nào sở hữu dữ liệu và quy tắc nào quyết định phiên bản đúng. Không phải lúc nào primary cũ cũng là nguồn đúng sau sự cố: nó có thể đã bị cô lập, tiếp tục nhận ghi hoặc chứa dữ liệu chưa được bảo vệ. Vùng phục hồi cũng có thể thiếu log hoặc chỉ có bản sao nhất quán đến một watermark cũ hơn.

Hãy xác định nguồn có thẩm quyền theo từng loại dữ liệu:

- Sổ cái giao dịch hoặc bảng ghi nhận commit có thể là nguồn chuẩn cho trạng thái thanh toán.
- Dịch vụ sở hữu đơn hàng có thể là nguồn chuẩn cho trạng thái đơn hàng.
- Event log có thể chứng minh sự kiện đã được phát ra, nhưng cần thêm bằng chứng consumer đã áp dụng sự kiện.
- Operation registry có thể cho biết trạng thái của yêu cầu bất đồng bộ.
- WAL/transaction log có thể xác định thay đổi nào đã commit trong phạm vi lưu trữ.
- Audit log có thể cho biết ai hoặc thành phần nào đã thay đổi cấu hình và dữ liệu.

Một nguồn có thẩm quyền phải có ngữ nghĩa rõ ràng: cách ghi bền vững, cách xác định commit, phạm vi retention và quyền sửa dữ liệu. Nếu không thể xác định nguồn chuẩn, không nên tự chọn bản ghi có timestamp mới nhất làm kết quả đúng. Cần giữ trường hợp xung đột để phân xử theo quy tắc nghiệp vụ.

### Định danh giúp nối các bằng chứng

| Định danh | Vai trò trong đối chiếu |
| --- | --- |
| Operation ID | Nối yêu cầu của client với trạng thái xử lý ở dịch vụ |
| Idempotency key | Nhận diện các lần gửi lại thuộc cùng một ý định nghiệp vụ |
| Transaction ID | Nối các thay đổi thuộc cùng giao dịch lưu trữ hoặc nghiệp vụ |
| Event ID | Nhận diện thông điệp và ngăn consumer áp dụng lặp |
| Sequence number / offset | Xác định vị trí và thứ tự trong log hoặc partition |
| LSN / commit position | Xác định tiến độ ghi và replay của cơ sở dữ liệu |
| Trace ID | Liên kết log và span của một luồng request qua nhiều dịch vụ |

Không nên tái sử dụng một định danh cho nhiều ý định nghiệp vụ khác nhau. Idempotency key phải có phạm vi và thời hạn lưu rõ ràng; event ID phải ổn định qua retry; operation ID nên được lưu đủ lâu để tra cứu và đối soát.

## 5. Phương pháp đối chiếu dữ liệu

Đối chiếu cần kết hợp nhiều cấp. Một phép so sánh tổng số bản ghi có thể phát hiện chênh lệch nhưng không chỉ ra bản ghi nào sai. Checksum có thể phát hiện nội dung khác nhưng không giải thích ý nghĩa nghiệp vụ. Đối chiếu chi tiết theo định danh và bất biến nghiệp vụ mới cho phép quyết định xử lý.

### Cấp 1: So sánh watermark và phạm vi dữ liệu

Trước hết, ghi nhận snapshot ID, LSN, offset, watermark, partition và thời gian tạo bản sao. So sánh phạm vi dữ liệu được bảo vệ giữa nguồn và đích. Nếu nguồn có dữ liệu đến offset 900 nhưng replica chỉ áp dụng đến 870, phần 871–900 cần được xác định là chưa được áp dụng, đã bị loại bỏ có chủ đích hay không thể khôi phục.

### Cấp 2: So sánh số lượng và phân nhóm

So sánh tổng số bản ghi theo khoảng thời gian, tenant, loại giao dịch hoặc trạng thái. Số lượng chỉ là chỉ báo ban đầu: hai hệ thống có thể có cùng số dòng nhưng chứa các giao dịch khác nhau. Hãy phân nhóm để thu hẹp khu vực cần điều tra.

### Cấp 3: So sánh định danh và phiên bản

Tìm các ID chỉ có ở nguồn, chỉ có ở đích, hoặc xuất hiện nhiều lần. Với bản ghi tồn tại ở cả hai nơi, so sánh version, transaction ID, event sequence và các trường nghiệp vụ quan trọng. Dùng quy tắc phiên bản hoặc thứ tự commit có thẩm quyền thay vì chỉ chọn timestamp lớn nhất.

### Cấp 4: Kiểm tra bất biến nghiệp vụ

Ví dụ:

- Tổng số tiền của các bút toán phải khớp với số dư sổ cái theo quy tắc kế toán.
- Một đơn hàng đã xác nhận không được trừ tồn kho hai lần cho cùng một dòng hàng.
- Một khoản thanh toán chỉ được liên kết với một ý định thu tiền theo idempotency key.
- Mỗi sự kiện được xác nhận đã áp dụng phải có trạng thái consumer hoặc bản ghi nghiệp vụ tương ứng.
- Tổng số lượng đã giữ, đã bán và còn khả dụng phải thỏa mãn quy tắc tồn kho.
- Trạng thái quy trình nhiều bước phải phù hợp với các bước đã hoàn tất và hành động bù trừ.

### Cấp 5: Đối chiếu liên hệ thống

Đối với luồng gồm cơ sở dữ liệu, broker và dịch vụ phụ thuộc, kiểm tra từng ranh giới. Bản ghi outbox có thể chứng minh dịch vụ đã lưu ý định phát sự kiện cùng giao dịch; event ID trong broker chứng minh thông điệp đã được nhận; inbox hoặc trạng thái consumer chứng minh sự kiện đã được áp dụng. Nếu thiếu một mắt xích, phân loại đúng bước còn chưa chắc chắn thay vì đánh dấu toàn bộ luồng đã hoàn tất.

Ví dụ truy vấn tổng hợp để tìm ID khác nhau giữa hai tập dữ liệu:

    SELECT COALESCE(p.operation_id, r.operation_id) AS operation_id,
           CASE
             WHEN p.operation_id IS NULL THEN 'ONLY_IN_RECOVERY'
             WHEN r.operation_id IS NULL THEN 'ONLY_IN_PRIMARY'
             WHEN p.version <> r.version THEN 'VERSION_MISMATCH'
             ELSE 'MATCH'
           END AS reconciliation_state
    FROM primary_operations p
    FULL OUTER JOIN recovery_operations r
      ON p.operation_id = r.operation_id;

Đây là SQL minh họa; cú pháp và cách xử lý NULL cần điều chỉnh theo hệ quản trị. Truy vấn chỉ tìm khác biệt về ID và version. Nó không tự xác định bản ghi nào đúng, cũng không thay thế kiểm tra commit log và bất biến nghiệp vụ.

## 6. Xử lý thao tác chưa rõ kết quả

Một thao tác chỉ nên chuyển khỏi UNKNOWN khi có bằng chứng đủ mạnh. Quy trình xử lý có thể đi theo thứ tự:

1. Tra cứu operation ID hoặc idempotency key ở dịch vụ sở hữu nghiệp vụ.
2. Kiểm tra commit record, transaction log hoặc trạng thái bền vững trong nguồn có thẩm quyền.
3. Kiểm tra event ID, outbox/inbox và trạng thái consumer nếu thao tác có phát sự kiện.
4. So sánh dữ liệu trước và sau recovery point, bao gồm phiên bản và sequence number.
5. Nếu xác nhận đã hoàn tất, ghi nhận kết quả và không tạo side effect mới.
6. Nếu xác nhận chưa được tiếp nhận hoặc chưa commit, gửi lại theo hợp đồng retry và cùng idempotency key khi phù hợp.
7. Nếu đã commit một phần, tiếp tục quy trình từ bước an toàn hoặc chạy hành động bù trừ đã thiết kế.
8. Nếu vẫn không thể kết luận, giữ trạng thái pending/unknown, đưa vào hàng đợi điều tra và ngăn thao tác mới tạo hiệu ứng trùng.

### Retry và idempotency

Retry sau failover cần dùng cùng danh tính thao tác logic. Nếu mỗi lần thử tạo một idempotency key mới, hệ thống có thể coi đó là yêu cầu mới và tạo side effect trùng. Dịch vụ nên lưu khóa, dấu vân tay payload, operation ID, trạng thái và kết quả để có thể phát lại phản hồi phù hợp.

Khi cùng khóa được gửi với payload khác, dịch vụ cần báo xung đột thay vì trả lại kết quả của một yêu cầu không liên quan. Khi hai request cùng khóa đến đồng thời, việc nhận diện khóa và tạo bản ghi thao tác cần được bảo vệ bằng ràng buộc duy nhất hoặc cơ chế đồng bộ tương đương.

Idempotency chỉ bảo vệ trong phạm vi hệ thống thực thi nó. Nếu thao tác gọi một dịch vụ ngoài, cần truyền mã tham chiếu ổn định sang dịch vụ đó khi được hỗ trợ, hoặc có quy trình đối soát trước khi gửi lại. Không được giả định một lệnh gọi mạng có thể được thực hiện đúng một lần chỉ vì client gửi một request.

### Hành động bù trừ

Với quy trình nhiều dịch vụ, không phải mọi thao tác đều có thể rollback như một giao dịch cơ sở dữ liệu duy nhất. Saga có thể dùng các hành động bù trừ để đưa nghiệp vụ về trạng thái chấp nhận được. Ví dụ, nếu giữ chỗ đã thành công nhưng thanh toán thất bại cuối cùng, hệ thống có thể hủy giữ chỗ. Hành động bù trừ cần có định danh, trạng thái, retry policy và khả năng chống lặp riêng.

Không nên tự động bù trừ khi kết quả của bước trước còn chưa rõ. Nếu khoản thanh toán có thể đã được ghi nhận, việc hủy đơn hoặc hoàn tiền có thể tạo sai lệch mới. Trước tiên phải tra cứu giao dịch gốc và xác định trạng thái có thẩm quyền.

## 7. Ngăn split brain và ghi đồng thời vào hai vùng

Một tình huống nguy hiểm xảy ra khi primary cũ mất liên lạc với hệ thống điều phối nhưng vẫn có thể nhận request từ một số client, trong khi vùng dự phòng đã được promote và bắt đầu nhận ghi. Khi đó hai phía có thể tạo dữ liệu khác nhau cho cùng một thực thể.

Quá trình failover cần có cơ chế fencing để ngăn primary cũ tiếp tục ghi sau khi quyền sở hữu đã chuyển. Cơ chế có thể dựa vào lease có epoch, generation number, token fencing hoặc quyền ghi do một thành phần điều phối có thẩm quyền cấp. Mọi thao tác ghi cần được kiểm tra với epoch hiện hành nếu kiến trúc yêu cầu.

Sau khi cô lập vùng cũ:

- Ghi lại epoch, quyền sở hữu và mốc chuyển vai trò.
- Xác minh không còn đường ghi từ client hoặc worker đến primary cũ.
- Đối chiếu các bản ghi được tạo ở cả hai phía trong khoảng chuyển đổi.
- Xác định phía nào có quyền quyết định theo quy tắc nhất quán và lịch sử commit.
- Hợp nhất, loại bỏ hoặc bù trừ dữ liệu xung đột theo quy trình đã phê duyệt.
- Chỉ cho phép vùng cũ quay lại làm replica sau khi đã đồng bộ từ nguồn chuẩn và không còn quyền ghi độc lập.

Không được nối lại hai vùng và để replication tự giải quyết xung đột nếu hệ thống không có quy tắc merge an toàn. Một số thay đổi không thể hợp nhất tự động, chẳng hạn hai lần thu tiền hoặc hai quyết định nghiệp vụ mâu thuẫn.

## 8. Kiểm thử đối chiếu trong diễn tập khôi phục thảm họa

Một diễn tập cần tạo được điều kiện khiến một phần dữ liệu hoặc xác nhận bị thiếu, sau đó chứng minh quy trình có thể phát hiện và giải quyết chính xác. Trước khi chạy, hãy xác định dữ liệu thử nghiệm, phạm vi lỗi, điều kiện dừng, recovery point dự kiến, RTO/RPO và tiêu chí đạt.

Quy trình đề xuất:

1. Tạo tập dữ liệu có định danh ổn định và ghi lại trạng thái ban đầu.
2. Phát sinh giao dịch, sự kiện, request lặp và một số thao tác chạy dài; lưu operation ID, transaction ID, event ID và watermark.
3. Tạo lỗi có kiểm soát, chẳng hạn mất phản hồi sau commit, ngắt replication, dừng consumer hoặc cô lập primary.
4. Ghi lại mốc cuối cùng được xác nhận trên từng nguồn dữ liệu.
5. Thực hiện failover hoặc restore theo runbook và ghi recovery point thực tế.
6. Giữ quyền ghi của primary cũ bị fencing; xác nhận vùng phục hồi là nơi duy nhất được phép nhận ghi.
7. Chạy đối chiếu theo watermark, số lượng, ID, version và bất biến nghiệp vụ.
8. Phân loại các thao tác missing, duplicate, conflict và unknown.
9. Tra cứu, replay idempotent hoặc bù trừ theo từng nhóm; ghi lại kết quả và người/quy trình sở hữu.
10. Chạy kiểm thử nghiệp vụ sau đối chiếu, sau đó kiểm tra failover lần nữa nếu nằm trong phạm vi diễn tập.
11. Đo thời gian khôi phục, thời gian giải quyết hết trạng thái chưa rõ và dữ liệu còn thiếu so với mục tiêu.
12. Lưu hồ sơ bằng chứng và các ngoại lệ chưa giải quyết.

### Ma trận fault injection

| Kịch bản | Tác động có thể tạo ra | Điều cần xác minh |
| --- | --- | --- |
| Mất phản hồi sau commit | Client không biết giao dịch đã hoàn tất | Tra cứu cùng operation ID cho kết quả đã commit; retry không tạo side effect thứ hai |
| Ngắt replication trước khi áp dụng log cuối | Replica thiếu một phần thay đổi | Watermark xác định chính xác phần thiếu; replay không bỏ sót hoặc áp dụng lặp |
| Broker nhận event nhưng ACK bị mất | Producer có thể gửi lại event | Event ID ổn định và consumer deduplicate đúng |
| Consumer commit nhưng ACK không đến broker | Broker phát lại thông điệp | Inbox hoặc trạng thái xử lý ngăn side effect trùng |
| Restore về recovery point cũ | Một số giao dịch đã xác nhận có thể không nằm trong bản restore | Xác định được khoảng dữ liệu ngoài recovery point và đối soát từ nguồn log khác |
| Failover khi request đang chạy | Request có thể tiếp tục ở vùng cũ hoặc bị ngắt giữa chừng | Fencing ngăn ghi kép; trạng thái request được tra cứu và phân loại |
| Split brain giả lập | Hai vùng có thể nhận ghi khác nhau | Phát hiện xung đột, xác định nguồn chuẩn và không tự merge sai |
| Replay cùng batch hai lần | Có nguy cơ nhân đôi dữ liệu | Idempotency/deduplication bảo đảm kết quả nghiệp vụ không đổi |
| Dữ liệu đến muộn sau cutover | Sự kiện cũ đến sau khi vùng mới đã hoạt động | Quy tắc sequence/version xử lý sự kiện muộn an toàn |
| Quá tải trong lúc đối chiếu | Backlog tăng và request nghiệp vụ chậm | Giới hạn tốc độ replay, ưu tiên luồng quan trọng và không vượt SLO ngoài ngưỡng |

Một thử nghiệm chỉ hợp lệ nếu lỗi đã được tạo và quan sát được. Nếu fault injection không gây ra điều kiện dự kiến, không thể dùng kết quả đó làm bằng chứng hệ thống đã xử lý tốt tình huống.

## 9. Đo lường SLI/SLO, RTO và RPO

Tính sẵn sàng của endpoint không phản ánh đầy đủ tính toàn vẹn dữ liệu. Hệ thống có thể nhận request sau failover nhưng vẫn thiếu giao dịch, có event chưa xử lý hoặc chứa trạng thái chưa rõ. Vì vậy cần theo dõi chỉ số kỹ thuật và chỉ số nghiệp vụ cùng lúc.

| SLI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Tỷ lệ bản ghi được đối chiếu | Số bản ghi có kết quả xác định / tổng bản ghi trong phạm vi | Đo mức hoàn tất của reconciliation |
| Số thao tác chưa rõ | Số operation còn UNKNOWN/PENDING theo thời gian | Đo backlog cần điều tra |
| Tỷ lệ bản ghi thiếu hoặc trùng | Số ID thiếu/trùng trên tổng tập kiểm tra | Đo sai lệch dữ liệu |
| Tỷ lệ xung đột | Số thực thể có version hoặc nội dung xung đột | Đo phạm vi cần phân xử |
| Thời gian giải quyết đối chiếu | Từ lúc bắt đầu phục hồi đến khi các nhóm dữ liệu có kết quả cuối | Đo khả năng hoàn tất khôi phục nghiệp vụ |
| Replication lag / replay lag | Khoảng cách giữa nguồn và đích theo LSN, offset hoặc watermark | Đo độ trễ và phạm vi dữ liệu có nguy cơ |
| Tỷ lệ side effect trùng | Số hiệu ứng nghiệp vụ lặp được phát hiện | Đo hiệu quả idempotency và deduplication |
| Tỷ lệ request thành công và latency | Kết quả và độ trễ của luồng nghiệp vụ sau cutover | Đo chất lượng dịch vụ sau khôi phục |

SLO cần nêu rõ cửa sổ đo, phạm vi dữ liệu, cách tính mẫu số và ngoại lệ được chấp nhận. Ví dụ, nhóm có thể đặt mục tiêu mọi giao dịch quan trọng trong reconciliation window phải được phân loại và giải quyết trong thời hạn đã thống nhất, đồng thời không có side effect trùng ngoài quy tắc. Giá trị cụ thể cần dựa trên yêu cầu nghiệp vụ, kiến trúc và khả năng vận hành.

RTO đo thời gian đưa dịch vụ trở lại mức hoạt động chấp nhận được. RPO xác định mức dữ liệu có thể mất theo mục tiêu khôi phục. Đối với diễn tập:

- Ghi thời điểm phát hiện sự cố, bắt đầu failover, mở vùng phục hồi, trở lại SLO và hoàn tất đối chiếu.
- Xác định recovery point thực tế bằng LSN, offset, snapshot ID hoặc mốc commit phù hợp.
- So sánh thay đổi đã được xác nhận bền vững với dữ liệu sau restore/failover.
- Dùng transaction ID, sequence number và event ID để phát hiện dữ liệu thiếu, kể cả khi timestamp không đáng tin cậy.
- Báo cáo riêng phần dữ liệu nằm ngoài RPO, phần chưa thể kết luận và phần đã được tái tạo từ log hoặc nguồn có thẩm quyền.

Không được tuyên bố đạt RPO chỉ vì số lượng bản ghi sau restore gần bằng trước sự cố. Cần chứng minh các giao dịch quan trọng trong phạm vi cam kết đều có mặt hoặc có kết quả xử lý được chấp nhận. Tương tự, không dừng RTO ở thời điểm endpoint trả health check nếu luồng nghiệp vụ chính vẫn chưa thể hoàn tất.

## 10. Hồ sơ bằng chứng và tiêu chí kết thúc đối chiếu

Một báo cáo khôi phục cần giúp người đọc tái dựng được dữ liệu nào đã được bảo vệ, dữ liệu nào bị thiếu, các quyết định phân xử dựa trên nguồn nào và tác động còn lại là gì.

| Bằng chứng | Nội dung cần ghi |
| --- | --- |
| Recovery point | Snapshot ID, LSN, offset, watermark và thời điểm liên quan |
| Phạm vi dữ liệu | Bảng, partition, tenant, loại giao dịch và cửa sổ đối chiếu |
| Danh tính thao tác | Operation ID, transaction ID, idempotency key, event ID |
| Kết quả so sánh | Số lượng, ID thiếu/trùng, version mismatch, checksum và bất biến |
| Nguồn có thẩm quyền | Hệ thống sở hữu dữ liệu, log commit và quy tắc phân xử |
| Hành động xử lý | Replay, deduplication, retry, bù trừ, bỏ qua hoặc chuyển điều tra |
| Fencing và cutover | Epoch, vùng được phép ghi, thời điểm chuyển vai trò |
| Chỉ số khôi phục | RTO, RPO, replication/replay lag, backlog và thời gian giải quyết |
| Ngoại lệ còn lại | Các trạng thái unknown, conflict, dữ liệu ngoài RPO và người sở hữu |

Đối chiếu chỉ kết thúc khi:

- Tất cả bản ghi trong phạm vi đã được phân loại theo quy tắc đã định.
- Các thao tác quan trọng không còn trạng thái chưa rõ vượt quá ngưỡng cho phép.
- Bản ghi thiếu hoặc trùng đã được phục hồi, deduplicate hoặc xử lý theo quyết định có kiểm soát.
- Xung đột đã có quyết định dựa trên nguồn có thẩm quyền và dấu vết kiểm toán.
- Các bất biến nghiệp vụ được xác minh trên dữ liệu sau khôi phục.
- Vùng cũ không còn quyền ghi độc lập và vùng phục hồi có thể vận hành ổn định.
- Báo cáo RTO/RPO và các ngoại lệ còn lại đã được ghi nhận.

Nếu còn trạng thái chưa chắc chắn, cần báo rõ số lượng, giá trị nghiệp vụ, lý do, bước tra cứu tiếp theo và người sở hữu. Không được gộp chúng vào nhóm thành công hoặc thất bại chỉ để đóng diễn tập.

## 11. Những lỗi thường gặp

- **Coi timeout là thất bại:** có thể tạo lại giao dịch đã commit. Hãy tra cứu bằng operation ID hoặc idempotency key.
- **Dùng timestamp làm bằng chứng duy nhất:** đồng hồ lệch có thể làm sai thứ tự. Hãy dùng LSN, offset, sequence number và commit record.
- **So sánh tổng số dòng rồi kết luận dữ liệu khớp:** cùng số lượng vẫn có thể chứa ID hoặc giá trị khác nhau. Hãy đối chiếu định danh và bất biến.
- **Replay toàn bộ log không có watermark:** sự kiện có thể được áp dụng hai lần hoặc sai thứ tự. Hãy chốt recovery point và vị trí bắt đầu replay.
- **Mở primary cũ trở lại nhận ghi:** có thể tạo split brain. Hãy fencing, đồng bộ lại từ nguồn chuẩn rồi mới cho phép vai trò phù hợp.
- **Tự chọn bản ghi có timestamp mới nhất:** có thể chọn nhầm phía không có thẩm quyền. Hãy áp dụng quy tắc sở hữu và lịch sử commit.
- **Bù trừ khi kết quả gốc chưa rõ:** có thể hoàn tiền hoặc hủy nghiệp vụ đã thất bại từ trước. Hãy xác minh trạng thái trước khi bù.
- **Bỏ qua event và consumer state:** database có thể đúng nhưng hệ thống phụ thuộc chưa cập nhật. Hãy đối chiếu outbox, broker và inbox/consumer.
- **Đóng đối chiếu khi còn UNKNOWN:** rủi ro được đẩy sang vận hành sau diễn tập. Hãy giữ backlog có chủ sở hữu và thời hạn xử lý.

## 12. Bài tập vận dụng

Một dịch vụ đặt hàng chạy ở vùng A và sao chép dữ liệu sang vùng B. Khi vùng A mất kết nối, client của một số request nhận timeout. Vùng B được promote từ bản sao có watermark thấp hơn nguồn A. Sau khi hệ thống mở lại lưu lượng, nhóm phát hiện một số đơn hàng có ở A trong log cũ nhưng không có ở B; một số event đã xuất hiện hai lần trong broker; một số client gửi lại yêu cầu với idempotency key cũ.

Hãy thiết kế kế hoạch đối chiếu và trả lời:

1. Cần ghi những mốc nào để xác định recovery point thực tế và reconciliation window?
2. Bằng chứng nào có thể xác nhận một đơn hàng đã commit ở A dù client nhận timeout?
3. Làm thế nào phân biệt event broker bị gửi lặp với một ý định nghiệp vụ mới?
4. Trước khi replay các đơn hàng thiếu, cần kiểm tra những hệ thống và bất biến nào để tránh tạo đơn hoặc trừ tồn kho hai lần?
5. Làm thế nào ngăn vùng A tiếp tục nhận ghi sau khi B đã được promote? Cần bằng chứng fencing nào?
6. Khi nào có thể đánh dấu một thao tác UNKNOWN thành thành công, thất bại hoặc cần bù trừ?
7. Những chỉ số và bằng chứng nào chứng minh RTO/RPO đạt mục tiêu và các dữ liệu quan trọng đã được đối chiếu?

Một kế hoạch tốt phải kết hợp watermark, log commit, định danh ổn định, nguồn dữ liệu có thẩm quyền, bất biến nghiệp vụ và cơ chế fencing. Các thao tác chưa rõ phải được giữ trong quy trình đối soát cho đến khi có bằng chứng đủ mạnh; mọi replay hoặc bù trừ phải có khả năng chống lặp và để lại dấu vết.

## Kết luận

Khôi phục thảm họa chỉ hoàn tất khi hệ thống có thể chứng minh dữ liệu và hành vi nghiệp vụ đã trở lại trạng thái chấp nhận được. Khoảng trạng thái không chắc chắn cần được xác định bằng recovery point và watermark, phân loại theo bằng chứng, rồi xử lý bằng tra cứu, replay idempotent hoặc hành động bù trừ có kiểm soát. Đối chiếu phải đi từ số lượng đến định danh, phiên bản, log commit và bất biến nghiệp vụ; đồng thời ngăn split brain bằng fencing. Cuối cùng, SLI/SLO, RTO/RPO và hồ sơ bằng chứng cần phản ánh cả thời gian phục hồi lẫn thời gian giải quyết hết dữ liệu thiếu, trùng, xung đột và chưa rõ kết quả.
