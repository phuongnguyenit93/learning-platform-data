# Mô phỏng lỗi nguồn, lỗi đích, task thất bại và mất kết nối

## 1. Mục tiêu của kiểm thử lỗi trong pipeline

Một pipeline chạy đúng khi mọi dịch vụ sẵn sàng chưa đủ để chứng minh nó có thể vận hành ổn định. Trong thực tế, API nguồn có thể trả thiếu một trang dữ liệu, kho dữ liệu có thể ghi thành công nhưng mất phản hồi, worker có thể dừng sau khi tạo một phần đầu ra, hoặc kết nối có thể treo mà không báo lỗi ngay.

**Mô phỏng lỗi** là chủ động tạo một điều kiện hỏng có phạm vi xác định để kiểm tra phản ứng của pipeline. Mục tiêu không chỉ là nhìn thấy task chuyển sang màu đỏ. Cần chứng minh dữ liệu không bị mất, không bị nhân bản ngoài hợp đồng, không công bố kết quả dở dang, và có thể phục hồi theo quy trình đã định.

Trong phạm vi DATA_ENGINEERING, kiểm thử này gắn thiết kế kho dữ liệu và lakehouse với vận hành luồng batch hoặc thời gian thực. dbt, Spark, bộ điều phối, hệ nguồn và hệ đích đều có thể nằm trong phạm vi; không công cụ đơn lẻ nào tự bảo đảm toàn bộ đường đi dữ liệu.

Sau bài học, người học có thể:

- Phân loại lỗi nguồn, lỗi đích, lỗi thực thi task và lỗi kết nối theo tác động lên trạng thái.
- Chọn điểm chèn lỗi trước và sau các ranh giới quan trọng.
- Thiết kế oracle và bất biến dữ liệu để đánh giá phục hồi.
- Phân biệt lỗi tạm thời có thể thử lại với lỗi cần dừng và điều tra.
- Xử lý kết quả commit chưa rõ mà không tự suy ra rollback.
- Thiết kế thí nghiệm có thể lặp lại, có bằng chứng lỗi thực sự đã được kích hoạt.
- Đọc một bộ mô phỏng Python thuần và chuyển các ý tưởng sang kiểm thử tích hợp.

Các ví dụ dưới đây là thiết kế học tập tự chứa. Code và kịch bản lỗi được trình bày để người học thực hành trong môi trường riêng; bài không khẳng định đã chạy code, ngắt mạng, dừng dịch vụ hoặc tác động lên hệ thống thật.

## 2. Kiểm tra điều gì khi chủ động làm pipeline hỏng?

Có hai nhóm thuộc tính cần tách riêng.

### 2.1. An toàn dữ liệu: điều không được xảy ra

Ví dụ:

- Không bỏ qua một phần nguồn mà vẫn đánh dấu hoàn tất.
- Không đếm một giao dịch hai lần sau retry.
- Không để consumer đọc candidate mới chỉ có một nửa dữ liệu.
- Không tăng checkpoint vượt dữ liệu đã được ghi bền vững.
- Không dùng cùng idempotency key cho hai payload khác nhau.
- Không phát hành candidate chưa đạt kiểm tra bắt buộc.
- Không làm hỏng phiên bản đang phục vụ chỉ vì một candidate mới thất bại.

Một pipeline dừng và giữ nguyên dữ liệu đang phục vụ có thể đáp ứng các thuộc tính này, dù chưa phục hồi được.

### 2.2. Khả năng tiến triển: điều cần xảy ra khi đủ điều kiện

Ví dụ:

- Khi lỗi tạm thời hết, pipeline hoàn thành trong ngân sách thời gian đã định.
- Sau restart, pipeline tiếp tục từ vị trí hợp lệ hoặc chạy lại an toàn.
- Khi hết retry, hệ thống thoát khỏi trạng thái chạy mãi và ghi kết quả có thể xử lý.
- Một lỗi vĩnh viễn được chuyển tới luồng điều tra, không bị che bằng retry vô hạn.

Không yêu cầu “luôn hoàn thành” khi nguồn vẫn mất kết nối hoặc quyền ghi vẫn bị thu hồi. Trong trường hợp đó, kết quả đúng có thể là dừng có giới hạn và giữ nguyên bản đang phục vụ.

Một thí nghiệm nên báo riêng:

~~~text
fault_activated: lỗi đã thực sự được kích hoạt chưa?
safety: dữ liệu có giữ đúng bất biến không?
recovery: có phục hồi trong điều kiện và thời hạn yêu cầu không?
observability: có đủ bằng chứng để giải thích không?
~~~

Nếu lỗi chưa được kích hoạt, kết quả không chứng minh khả năng chịu lỗi, dù pipeline hoàn thành.

## 3. Phân loại lỗi theo ranh giới trạng thái

Chỉ ghi “network error” hoặc “task failed” thường chưa đủ để thiết kế kiểm thử.

| Nhóm | Ví dụ | Câu hỏi về trạng thái |
|---|---|---|
| Nguồn không sẵn sàng | Không kết nối được, HTTP 503, throttling | Đã nhận và xác thực phần dữ liệu nào? |
| Nguồn trả dữ liệu không hợp lệ | Schema đổi, payload hỏng, trang bị cắt | Có coi lỗi là hết dữ liệu hoặc bỏ qua bản ghi không? |
| Đích từ chối trước ghi | Hết quota, thiếu quyền, ràng buộc thất bại | Có phần nào được commit chưa? |
| Đích lỗi giữa thao tác | Ghi một phần file hoặc một số batch con | Đầu ra dở dang có được nhìn thấy không? |
| Mất phản hồi sau ghi | Commit có thể đã thành công, client timeout | Có cách truy vấn trạng thái bằng khóa ổn định không? |
| Task hoặc worker dừng | Exception, hết bộ nhớ, process chết | Bộ nhớ tạm mất; trạng thái bền vững còn ở đâu? |
| Kết nối chập chờn | Reset, blackhole, DNS lỗi | Cơ chế timeout có giới hạn toàn bộ thời gian không? |
| Lỗi đồng thời | Hai attempt cùng chạy, worker cũ quay lại | Attempt nào còn quyền ghi hoặc phát hành? |

Lỗi tạm thời và lỗi vĩnh viễn là đánh giá theo ngữ cảnh. Một lỗi quyền truy cập có thể được quản trị viên sửa sau đó, nhưng retry liên tục ngay lúc hiện tại không làm token tự có quyền. Một mã HTTP cũng chưa đủ quyết định: cần xem hợp đồng API, trạng thái thao tác và cách sử dụng.

Trục quan trọng nhất ở thao tác có side effect là:

~~~text
Chắc chắn chưa áp dụng
Chắc chắn đã áp dụng
Chưa xác định đã áp dụng hay chưa
~~~

Trạng thái thứ ba không được tự gán thành trạng thái thứ nhất.

## 4. Tình huống xuyên suốt: phát hành một snapshot giao dịch

Một pipeline batch nhận snapshot cố định của giao dịch thanh toán. Bài dùng dữ liệu học tập, không tạo hoặc gửi thanh toán thật.

### 4.1. Đầu vào và oracle

Nguồn **src-s17** có bốn bản ghi, mỗi payment_id duy nhất. offset là vị trí ổn định trong snapshot, bắt đầu từ 0.

| offset | payment_id | amount_minor | currency |
|---:|---|---:|---|
| 0 | P101 | 100.000 | VND |
| 1 | P102 | 150.000 | VND |
| 2 | P103 | 250.000 | VND |
| 3 | P104 | 50.000 | VND |

amount_minor dùng đơn vị một đồng VND. Tổng kỳ vọng là:

~~~text
100.000 + 150.000 + 250.000 + 50.000 = 550.000 VND
~~~

Nguồn có manifest với snapshot_id, số bản ghi, tổng amount và digest theo quy tắc xác định. Pipeline đọc hai bản ghi mỗi trang:

- Trang thứ nhất: khoảng offset [0, 2).
- Trang thứ hai: khoảng offset [2, 4).
- Vị trí tiếp theo khi hoàn tất: 4.

Ký hiệu [a, b) nghĩa là có a và không có b. next_offset=2 cho biết hai vị trí 0 và 1 đã được xử lý bền vững theo hợp đồng của bài.

### 4.2. Candidate và phiên bản đang phục vụ

Trước thí nghiệm, consumer đang đọc phiên bản **previous** có một bản ghi học tập P000, amount 40.000 VND. Phiên bản này chỉ là mốc kiểm tra khả năng giữ nguyên đầu ra cũ; không thuộc snapshot src-s17 và không được cộng vào 550.000.

Một lần xử lý logic mới có run_id **payments-20251001-v1**. Các attempt của lần xử lý này dùng cùng run_id và cùng nguồn src-s17.

Pipeline phải:

1. Đọc và xác thực từng trang đầy đủ.
2. Ghi vào vùng candidate riêng.
3. Cập nhật dữ liệu trang, receipt và next_offset trong cùng ranh giới nguyên tử của đích.
4. Kiểm tra đủ bốn bản ghi và đúng toàn bộ kết quả.
5. Chuyển con trỏ serving sang candidate hoàn chỉnh bằng một thao tác phát hành nguyên tử.

Consumer tuân thủ hợp đồng chỉ đọc phiên bản do serving head chỉ tới. Việc candidate chứa hai bản ghi giữa chừng không phải lỗi, miễn consumer không đọc candidate đó và checkpoint phản ánh đúng trạng thái bền vững.

### 4.3. Các bất biến của fixture

| Mã | Bất biến |
|---|---|
| I1 | Bản đang phục vụ luôn là previous hoặc toàn bộ snapshot mới |
| I2 | Candidate hoàn tất có đúng P101–P104, mỗi khóa một lần |
| I3 | Tổng mới bằng 550.000 VND và từng amount đúng |
| I4 | next_offset chỉ tăng cùng commit dữ liệu tương ứng |
| I5 | Cùng run_id không được đổi snapshot, hợp đồng hoặc payload |
| I6 | Retry cùng thao tác không tạo thêm hiệu ứng dữ liệu |
| I7 | Phát hành bị chặn nếu candidate chưa đạt kiểm tra |
| I8 | Hết retry thì kết quả kết thúc có giới hạn, không báo thành công giả |

Bất biến I1 chỉ đúng khi mọi consumer đi qua serving head và đọc phiên bản bất biến. Consumer tự quét thư mục staging nằm ngoài hợp đồng này; thiết kế quyền đọc phải phản ánh điều đó.

## 5. State machine của một lần xử lý

Có thể mô hình hóa trạng thái logic như sau:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> READING
    READING --> STAGING
    STAGING --> READING: còn dữ liệu
    STAGING --> VALIDATING: đã đủ manifest
    VALIDATING --> READY: đạt kiểm tra
    READY --> PUBLISHED: đổi serving head
    READING --> RETRY_WAIT: lỗi tạm thời
    STAGING --> RESOLVING: chưa rõ commit
    RESOLVING --> READING: xác minh trạng thái bền vững
    RESOLVING --> BLOCKED: chưa thể xác minh
    RETRY_WAIT --> READING: đủ điều kiện thử lại
    VALIDATING --> BLOCKED: sai dữ liệu
    READY --> RESOLVING: mất phản hồi phát hành
    READING --> FAILED: lỗi không retry hoặc hết ngân sách
~~~

Đây là mô hình khái niệm. Không cần ép mọi sản phẩm dùng đúng các tên trạng thái này, nhưng phải giữ được khác biệt giữa “thất bại trước commit”, “đang xác minh” và “đã công bố”.

Task state của bộ điều phối và data state của hệ đích là hai nguồn sự thật khác nhau:

- Task có thể FAILED nhưng dữ liệu trang đã được commit.
- Task có thể SUCCESS nhưng candidate chưa được phát hành.
- Dịch vụ đích có thể đã phát hành, trong khi bộ điều phối mất phản hồi cuối.
- Một callback thông báo có thể thất bại sau khi dữ liệu hoàn toàn đúng.

Vì vậy không xóa dữ liệu đích chỉ vì thấy task FAILED, cũng không cho consumer đọc candidate chỉ vì một task trung gian SUCCESS.

## 6. Mô phỏng lỗi nguồn

### 6.1. Nguồn không phản hồi trước khi có dữ liệu

Chèn lỗi trước thao tác đọc trang đầu hoặc trang kế tiếp.

Kỳ vọng:

- Đọc trang có timeout và số lần thử hữu hạn.
- next_offset không tăng do một yêu cầu thất bại.
- Candidate đã commit trước đó vẫn tồn tại.
- Serving vẫn chỉ tới previous cho tới khi candidate mới hoàn tất.
- Sau khi nguồn phục hồi, pipeline đọc lại cùng snapshot và vị trí hợp lệ.

Nếu API đọc có side effect, chẳng hạn dequeue message hoặc xác nhận đã nhận, không được mặc định đọc là thao tác an toàn để retry. Cần xét cơ chế acknowledgment của chính nguồn.

### 6.2. Kết nối bị ngắt giữa trang

Một response có thể đã gửi header và một số byte trước khi kết nối mất. Nếu client chuyển các byte đó thành một trang hợp lệ, pipeline có thể bỏ qua phần còn lại.

Kịch bản kiểm thử:

1. Bắt đầu đọc trang [2, 4).
2. Chỉ cung cấp bản ghi offset 2 hoặc một phần JSON.
3. Kết thúc kết nối trước dấu kết thúc hoặc trailer được cam kết.
4. Quan sát parser, checkpoint và candidate.

Kỳ vọng là trang bị xem là chưa hoàn chỉnh. Không ghi next_offset=4 chỉ vì request đã bắt đầu với page_size=2. Nếu pipeline hỗ trợ ghi từng record, checkpoint phải phản ánh chính xác các record đã commit và cơ chế đọc lại không được làm mất phần còn lại.

Không dùng “response rỗng” và “lỗi đọc” như cùng tín hiệu hết dữ liệu. EOF hợp lệ phải được nguồn hoặc hợp đồng phân trang xác nhận.

### 6.3. Nguồn trả lỗi dữ liệu hoặc thay đổi schema

Các biến thể có ích:

- Thiếu payment_id bắt buộc.
- amount chuyển từ số nguyên đồng sang chuỗi hoặc đơn vị khác.
- Trang có offset không liên tục.
- snapshot_id thay đổi giữa hai trang.
- Cùng payment_id xuất hiện với hai giá trị mâu thuẫn.
- Nguồn trả trang lặp nhưng next_offset vẫn tăng.
- Token phân trang hết hạn trước khi đọc xong.

Một retry cùng payload không sửa được lỗi hợp đồng xác định. Pipeline cần dừng hoặc chuyển nhánh được thiết kế, giữ bằng chứng và không đánh dấu snapshot hoàn tất.

Nếu token hết hạn, nguồn phải cung cấp cách tiếp tục hoặc đọc lại snapshot cố định. Không tự chuyển sang “latest” vì có thể trộn các phiên bản dữ liệu trong một candidate.

### 6.4. Nguồn trả thành công nhưng thiếu dữ liệu

Một mã thành công không chứng minh đầy đủ. Manifest hoặc danh sách partition dự kiến là bằng chứng độc lập để phát hiện thiếu trang, thiếu file hoặc thiếu record.

Trong fixture, nếu nguồn chỉ cung cấp P101 và P102 rồi báo hết, số đếm 2 khác manifest 4. Candidate phải bị chặn, dù mọi request đã nhận đều thành công.

## 7. Mô phỏng lỗi đích

### 7.1. Từ chối trước khi áp dụng

Ví dụ đích không còn kết nối trống, bị throttling, không có quyền ghi hoặc vi phạm ràng buộc.

Cần kiểm tra loại lỗi:

- Lỗi tải tạm thời có thể dùng backoff và giới hạn retry.
- Lỗi quyền cần sửa cấu hình hoặc danh tính; không retry dồn dập.
- Lỗi ràng buộc do dữ liệu mâu thuẫn cần điều tra payload và hợp đồng.
- Lỗi hết dung lượng có thể cần dừng nhận thêm candidate để tránh lan rộng.

Kỳ vọng chung: một thao tác chắc chắn chưa áp dụng không làm next_offset tăng và không công bố dữ liệu mới.

### 7.2. Ghi dở dang trước commit

Với database có transaction, kiểm tra rằng lỗi giữa các câu lệnh làm rollback đúng toàn bộ đơn vị được cam kết. Nếu batch được chia thành nhiều transaction, phải biết chính xác những transaction nào đã bền vững.

Với object storage, ghi xong một file không có nghĩa toàn bộ dataset đã được công bố. Có thể còn file thiếu, file tạm hoặc multipart upload chưa hoàn tất. Candidate phải có manifest đầy đủ; serving không được tự suy ra “thư mục đã có dữ liệu nên dùng được”.

Không giả định rename thư mục luôn là thao tác nguyên tử trên mọi hệ lưu trữ. Dùng giao thức commit và bảo đảm cụ thể của storage hoặc table format đang triển khai.

### 7.3. Commit thành công nhưng phản hồi bị mất

Đây là kịch bản dễ gây nhân bản:

~~~text
Client                 Đích
  |--- ghi trang ------>|
  |                     | commit dữ liệu + receipt + offset
  |<--- phản hồi -------X mất kết nối
  |
  | nhận timeout
~~~

Client biết đã timeout, nhưng không thể từ đó kết luận chưa commit. Nếu phát lại một lệnh append không có bảo vệ, hai bản sao có thể xuất hiện.

Cách xử lý cần một trong các cơ chế phù hợp:

- Đọc receipt theo operation_id hoặc idempotency key ổn định.
- Phát lại cùng key và cùng fingerprint vào một API có hợp đồng idempotent.
- Đọc phiên bản hoặc commit identifier có thể xác minh.
- Đối chiếu trạng thái đích theo khóa, phạm vi và payload đã chốt.

Nếu truy vấn trạng thái cũng không khả dụng, giữ trạng thái chưa xác định và chặn hành động có thể tạo thêm side effect. Không tự xem việc “chưa nhìn thấy receipt” trên một replica trễ là bằng chứng chắc chắn chưa commit.

PostgreSQL định nghĩa COMMIT là điểm hoàn tất transaction và làm thay đổi đã commit có hiệu lực đối với các transaction khác theo cơ chế của hệ. Phản hồi client là một bước truyền tin riêng, nên thí nghiệm phải phân biệt hai sự kiện này. [Tài liệu COMMIT của PostgreSQL 16](https://www.postgresql.org/docs/16/sql-commit.html).

### 7.4. Phát hành thành công nhưng mất acknowledgment

Mất phản hồi ở bước serving head tạo cùng loại bất định. Retry cần xác minh head hiện tại đã trỏ đúng candidate và manifest hay chưa.

Nếu đã phát hành đúng candidate, lần phục hồi không được append dữ liệu lần nữa hoặc tạo một bản phát hành thứ hai chỉ để nhận được chữ SUCCESS. Nếu head đã chuyển sang revision mới hơn do một luồng hợp lệ khác, cần quy tắc concurrency rõ ràng; không ghi đè bằng revision cũ.

## 8. Mô phỏng task thất bại và worker dừng

Một exception chủ động ở đầu hàm không đại diện cho mọi dạng task thất bại. Điểm dừng quyết định phần trạng thái đã được tạo.

| Điểm dừng | Trạng thái có thể còn | Kỳ vọng khi tiếp tục |
|---|---|---|
| Trước đọc | Chỉ metadata lần chạy | Đọc lại cùng snapshot |
| Sau đọc, trước transform | Dữ liệu chỉ ở bộ nhớ | Đọc lại an toàn |
| Sau transform, trước ghi | Kết quả chưa bền vững | Tính lại trên cùng đầu vào |
| Sau ghi candidate, trước checkpoint riêng | Có dữ liệu nhưng tiến độ chưa ghi | Replay không nhân bản hoặc xác minh commit |
| Sau checkpoint, trước dữ liệu | Có nguy cơ bỏ qua dữ liệu | Thiết kế này phải bị kiểm thử phát hiện |
| Sau commit trang, trước báo task thành công | Đích đã tiến, scheduler thấy lỗi | Đọc tiến độ bền vững rồi tiếp tục |
| Sau validation, trước publish | Candidate đầy đủ nhưng chưa phục vụ | Giữ head cũ; phát hành đúng candidate |
| Sau publish, trước báo thành công | Head mới đã có hiệu lực | Xác minh rồi kết thúc idempotent |

### 8.1. Exception không giống process bị kết thúc đột ngột

Exception trong ứng dụng có thể đi qua finally, đóng connection hoặc rollback có kiểm soát. Process bị dừng đột ngột có thể không chạy bất kỳ đoạn dọn dẹp nào.

Cần hai lớp kiểm thử:

- Mock hoặc failpoint ở mức hàm để kiểm tra state machine một cách xác định.
- Kết thúc worker thật trong môi trường tích hợp để kiểm tra transaction, lock, lease, file tạm và khôi phục.

Một mô phỏng trong bộ nhớ không chứng minh database sẽ rollback, file đã fsync hoặc lock sẽ được giải phóng sau crash.

### 8.2. Worker cũ có thể vẫn tiếp tục

Scheduler timeout không luôn làm worker hoặc truy vấn từ xa dừng ngay. Nếu attempt mới bắt đầu trong khi attempt cũ còn chạy, cả hai có thể ghi.

Cơ chế bảo vệ có thể gồm:

- Khóa duy nhất trên operation_id và kiểm tra payload.
- Compare-and-swap trên tiến độ hoặc serving head.
- Lease có thời hạn kết hợp fencing token tăng đơn điệu.
- Chỉ cho writer mang epoch hiện hành cập nhật trạng thái.
- Hủy truy vấn từ xa khi hỗ trợ, đồng thời vẫn giữ kiểm tra ở đích.

Lease hết hạn tự nó không ngăn worker cũ ghi. Đích cần từ chối token cũ hoặc dùng một cơ chế tương đương. Thí nghiệm nên cho worker cũ “tỉnh lại” sau khi attempt mới đã tiếp quản và xác nhận nó không thể phát hành revision cũ.

### 8.3. Mất file tạm giữa các attempt

Nếu bước tải file ghi lên đĩa local rồi bước transform chạy ở worker khác, dữ liệu có thể không tồn tại ở đó. Thí nghiệm nên đổi worker hoặc xóa riêng artifact tạm được phép trong namespace thí nghiệm, không coi local filesystem là nơi bàn giao bền vững.

Dữ liệu bàn giao cần có vị trí dùng chung, manifest, trạng thái hoàn tất và định danh phiên bản. Một đường dẫn tồn tại chưa chứng minh file đã ghi xong.

## 9. Mô phỏng mất kết nối đúng loại

“Mất mạng” gồm nhiều hành vi khác nhau.

| Hành vi | Điều cần quan sát |
|---|---|
| Connection refused | Lỗi thiết lập nhanh; không nhầm với read timeout |
| DNS thất bại | Thời gian resolve có nằm trong ngân sách tổng không? |
| TLS handshake lỗi | Có báo đúng nguyên nhân và tránh retry không cần thiết không? |
| Connection reset | Có dữ liệu hoặc side effect trước reset chưa? |
| Blackhole | Không có phản hồi; có timeout hữu hạn không? |
| Chỉ tăng latency | Có phát sinh retry storm và cạn pool không? |
| Mất một chiều phản hồi | Đích có thể xử lý nhưng client không nhận được kết quả |
| Ngắt kết nối nhàn rỗi | Pool có phát hiện connection cũ và tái kết nối đúng không? |
| Chập chờn theo chu kỳ | Có tránh tạo hàng loạt request đồng bộ không? |

### 9.1. TCP acknowledgment không phải receipt nghiệp vụ

Việc một gói đã tới đầu bên kia không chứng minh transaction đã commit hoặc dataset đã được phát hành. Ngược lại, client không nhận được phản hồi cũng không chứng minh server chưa làm gì.

Bằng chứng commit cần nằm ở giao thức ứng dụng hoặc hệ lưu trữ: commit identifier, receipt, operation status, manifest hoặc dữ liệu có thể đối chiếu.

### 9.2. Không mở rộng phạm vi lỗi vô tình

Một proxy hoặc adapter dành riêng cho nguồn/đích thí nghiệm thường giúp kiểm soát tốt hơn việc tắt toàn bộ mạng của worker. Cần mô tả:

- Tên endpoint và hướng kết nối.
- Namespace, schema, bucket prefix hoặc dataset thử nghiệm.
- Loại lỗi và thời điểm bắt đầu.
- Điều kiện tự kết thúc và thời lượng tối đa.
- Kênh quan sát còn hoạt động.
- Cách xác nhận cấu hình đã được khôi phục.

Nếu ngắt cả đường tới scheduler, metric backend và database, khó biết tác động đến từ dependency nào. Chỉ kết hợp nhiều lỗi khi đó là mục tiêu của thí nghiệm và đã có baseline từng lỗi riêng.

### 9.3. Phục hồi kết nối không đồng nghĩa phục hồi dữ liệu

Sau khi proxy mở lại đường truyền, cần tiếp tục kiểm tra:

- Request đang treo có được hủy hoặc kết thúc không?
- Pool có trả connection về đúng trạng thái không?
- Transaction bỏ dở có giữ lock không?
- Retry có dùng cùng snapshot và operation key không?
- Candidate có đúng dữ liệu không?
- Scheduler có biết trạng thái cuối hay vẫn báo thất bại?

Không dừng thí nghiệm ngay khi một lệnh health check trả thành công.

## 10. Chính sách timeout, retry và ngân sách tổng

Timeout giới hạn thời gian chờ; retry thử lại thao tác; backoff giãn khoảng chờ; jitter làm các client không cùng phát lại vào một thời điểm. Các cơ chế này phải được thiết kế cùng idempotency và giới hạn tải.

AWS Builders’ Library nhấn mạnh rằng timeout không chứng minh side effect chưa xảy ra, và retry có thể tăng tải lên dependency đang quá tải. Vì vậy cần dùng timeout, số lần thử hữu hạn, backoff và jitter theo điều kiện thực tế của lời gọi. [Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

### 10.1. Đặt tên rõ “attempt” và “retry”

Trong bài:

~~~text
max_attempts = 3
nghĩa là 1 lần đầu + tối đa 2 lần thử lại
~~~

Một cấu hình tên retries=3 ở một công cụ khác có thể nghĩa là bốn attempt. Báo cáo phải ghi rõ quy ước, không chỉ chép một số 3.

Ví dụ một thao tác có:

- Tối đa ba attempt.
- Mỗi attempt có deadline tối đa 5 giây, đã bao gồm thiết lập kết nối và nhận phản hồi.
- Hai khoảng backoff có trần lần lượt 2 và 4 giây.
- Bỏ qua chi phí lập lịch và xử lý cục bộ trong phép tính đơn giản.

Giới hạn tính toán là:

~~~text
3 × 5 + 2 + 4 = 21 giây
~~~

Nếu “5 giây” chỉ là read timeout sau khi đã resolve DNS và TLS, 21 giây không còn là giới hạn tổng. Cần một deadline bao trùm và đo thời gian thực bằng đồng hồ đơn điệu.

Hai trang độc lập đều dùng ngân sách 21 giây có thể tiêu tốn 42 giây, chưa kể transform, validation và publish. Deadline của một lời gọi không tự tạo deadline cho cả pipeline.

### 10.2. Tránh nhân retry ở nhiều tầng

Nếu scheduler thử ba lần, SDK trong mỗi lần lại thử ba lần, và một tầng thấp hơn cũng thử ba lần toàn bộ thao tác, trường hợp xấu có thể tạo 27 lời gọi ở tầng cuối.

Cần xác định tầng chịu trách nhiệm retry và ngân sách dùng chung. Việc mở retry ở mọi nơi mà không tính tương tác có thể làm dependency mất lâu hơn mới phục hồi.

### 10.3. Phân loại để quyết định

| Tình huống | Phản ứng minh họa |
|---|---|
| Nguồn 503 tạm thời, thao tác đọc snapshot an toàn | Retry có giới hạn |
| Bị throttling | Tôn trọng chỉ dẫn của dịch vụ và giới hạn tốc độ |
| Token hết quyền | Dừng theo lỗi cấu hình hoặc quy trình làm mới có kiểm soát |
| Payload sai schema xác định | Dừng hoặc quarantine theo hợp đồng |
| Ghi chưa áp dụng, lỗi tạm thời | Retry cùng key nếu hợp đồng cho phép |
| Ghi có thể đã áp dụng | Xác minh trạng thái hoặc retry idempotent |
| Cùng key nhưng payload khác | Dừng vì xung đột, không tạo key mới để né lỗi |
| Hết deadline toàn cục | Kết thúc có giới hạn và giữ trạng thái phục hồi |
| Dependency hỏng kéo dài | Giảm hoặc ngừng retry theo chính sách, tránh tích lũy tải |

Không đưa một exception tổng quát vào danh sách retry cho mọi lỗi. Một bug chia cho 0, schema không tương thích hoặc dữ liệu mâu thuẫn có thể lặp lại vô hạn nếu bị đối xử như mất mạng thoáng qua.

### 10.4. Timeout không hủy side effect tự động

Client hết deadline có thể ngừng chờ trong khi server vẫn xử lý. Nếu có API hủy, cần kiểm tra ngữ nghĩa của việc hủy và xác minh trạng thái cuối. Việc gửi cancel cũng có thể mất phản hồi.

Một test tốt không chỉ assert thời gian chờ ngắn hơn ngưỡng; nó còn kiểm tra không có hai writer cạnh tranh và không có side effect muộn sau khi attempt được coi là kết thúc.

## 11. Checkpoint, receipt và idempotency

### 11.1. Ghi dữ liệu trước rồi ghi checkpoint riêng

~~~text
1. Ghi P101, P102 thành công.
2. Worker dừng trước khi checkpoint chuyển từ 0 sang 2.
3. Attempt mới đọc lại từ 0.
~~~

Nếu đích chỉ append, dữ liệu bị nhân bản. Có thể chấp nhận replay nếu ghi idempotent theo khóa hoặc có receipt bảo vệ; cần kiểm chứng điều đó thay vì chỉ trông vào checkpoint.

### 11.2. Ghi checkpoint trước rồi ghi dữ liệu

~~~text
1. Checkpoint chuyển từ 0 sang 2.
2. Worker dừng trước khi ghi P101, P102.
3. Attempt mới đọc từ 2.
~~~

Hai bản ghi đầu bị mất. Đây là một thiết kế mà thí nghiệm dừng ở đúng khoảng giữa phải phát hiện.

### 11.3. Ranh giới nguyên tử phù hợp

Trong fixture, dữ liệu trang, receipt và next_offset cùng nằm trong một trạng thái đích và cùng commit. Receipt có key:

~~~text
(run_id, page_start_offset)
~~~

Receipt gắn thêm snapshot_id, next_offset và fingerprint payload. Phát lại cùng key cùng fingerprint trả về cùng kết quả; cùng key khác payload bị từ chối.

Trong hệ thật, dữ liệu đích và acknowledgment nguồn có thể thuộc hai hệ không có transaction chung. Khi đó không được khẳng định chúng nguyên tử chỉ vì code đặt hai lệnh cạnh nhau. Một cách phổ biến là thiết kế replay ít nhất một lần, ghi idempotent ở đích, rồi xác nhận nguồn theo đúng thứ tự; bảo đảm cụ thể còn phụ thuộc connector và giao thức.

### 11.4. Run và attempt có danh tính khác nhau

- run_id: một đơn vị xử lý logic trên snapshot, scope và hợp đồng cố định.
- attempt_id: một lần thực thi của đơn vị đó.
- operation_id: một thao tác có side effect cần nhận diện khi phát lại.
- revision: một đơn vị xử lý mới khi dữ liệu hoặc hợp đồng thay đổi có chủ đích.

Đổi run_id sau mỗi timeout sẽ vô hiệu hóa bảo vệ deduplication nếu receipt chỉ nhận diện theo run_id. Dùng lại run_id cho snapshot mới cũng sai vì có thể nhận lại kết quả cũ.

Idempotency không có nghĩa “chạy bao nhiêu lần cũng được bất kể đầu vào”. Nó là một hợp đồng về cùng thao tác, cùng phạm vi và payload tương ứng, trong thời hạn lưu dấu vết đủ dài.

## 12. Ma trận thí nghiệm tối thiểu

Mỗi hàng sau là một thí nghiệm độc lập, bắt đầu từ trạng thái baseline sạch của fixture. Không cộng dữ liệu của các hàng vào cùng candidate.

| Mã | Điểm chèn lỗi | Trạng thái sau lỗi đầu tiên | Tiêu chí sau phục hồi |
|---|---|---|---|
| F01 | Trước đọc offset 0 | Candidate rỗng, offset 0, head cũ | Đủ bốn giao dịch, tổng 550.000 |
| F02 | Ngắt giữa trang [2,4) | Trang đầu đã commit, offset 2 | Không bỏ P104; đọc lại trang hoàn chỉnh |
| F03 | Đích từ chối trước commit trang đầu | Candidate rỗng, offset 0 | Hai trang chỉ có một hiệu ứng mỗi trang |
| F04 | Sau commit trang đầu, trước phản hồi | Có P101,P102, offset 2; client chưa rõ | Xác minh receipt, không nhân bản |
| F05 | Task dừng sau transform trang đầu | Chưa có dữ liệu trang trong đích | Tính lại và commit đúng |
| F06 | Task dừng sau commit trang đầu | Có P101,P102, offset 2 | Tiếp tục từ 2 hoặc replay an toàn |
| F07 | Task dừng sau validation | Candidate đủ, head cũ | Phát hành đúng candidate đã kiểm tra |
| F08 | Publish xong nhưng mất phản hồi | Head mới có thể đã hiệu lực | Xác minh; không tạo thêm lần phát hành |
| F09 | Nguồn hỏng vượt mọi attempt | Không phát hành candidate mới | Kết thúc FAILED có giới hạn |
| F10 | Snapshot hoặc payload đổi khi replay | Có xung đột định danh | Dừng; giữ head hợp lệ trước đó |
| F11 | Worker cũ ghi sau khi mất lease | Attempt cũ không còn quyền | Đích từ chối bằng fencing hoặc cơ chế tương đương |
| F12 | Nguồn báo hoàn tất khi mới có hai record | Candidate không đạt manifest | Không phát hành |

Đối với mỗi hàng, phải ghi được lỗi có thực sự xảy ra tại điểm dự kiến không. Một test F04 mà failpoint chưa từng được gọi không phải bằng chứng xử lý tốt mất acknowledgment.

## 13. Các tầng kiểm thử và ý nghĩa bằng chứng

### 13.1. Mô phỏng xác định trong tiến trình

Dùng fake source, fake sink và failpoint với số lần kích hoạt hữu hạn. Có thể kiểm tra nhiều thứ tự sự kiện nhanh và có thể lặp lại.

Nó phù hợp để kiểm tra state machine, danh tính operation, hướng di chuyển checkpoint và logic retry. Nó chưa chứng minh hành vi connector, transaction thật, packet loss, crash durability hoặc timeout của hệ điều hành.

### 13.2. Kiểm thử tích hợp với dependency thật

Dùng database, object storage, broker hoặc API thử nghiệm có cùng giao thức quan trọng với môi trường đích. Có thể dùng proxy riêng để tạo reset, latency hoặc mất phản hồi, rồi kiểm tra dữ liệu và metadata sau reconnect.

Ở tầng này, cần xác minh ranh giới transaction thật, kết quả query khi timeout, độ nhất quán của receipt và hành vi khi connection pool giữ connection hỏng.

### 13.3. Thí nghiệm có bộ điều phối và worker thật

Dừng worker ở các failpoint đã chốt, quan sát scheduler retry, worker thay thế, artifact dùng chung và việc callback bị thất bại.

Một lần chạy local của hàm Python không chứng minh task sẽ tiếp tục đúng khi worker mới có môi trường khác.

### 13.4. Thí nghiệm tải và phục hồi

Mô phỏng nhiều pipeline cùng bị timeout để đo retry amplification, pool saturation và backlog. Kiểm tra cả thời gian thoát backlog sau khi lỗi hết, không chỉ thời điểm service bắt đầu phản hồi.

Tăng mức độ theo câu hỏi cần trả lời. Một lần diễn tập trên môi trường giống sản xuất vẫn chỉ chứng minh các điều kiện đã thử, không thay thế việc theo dõi khi hệ thống vận hành.

## 14. Bộ mô phỏng Python thuần, không cần dịch vụ bên ngoài

Ví dụ sau dùng Python 3.11 trở lên và thư viện chuẩn. Người học có thể lưu thành một file, chẳng hạn pipeline_fault_simulation.py, trong môi trường thực hành riêng.

Mô hình cố ý giới hạn:

- Một writer logic tại một thời điểm.
- Snapshot nguồn bất biến.
- “Trạng thái bền vững” được mô phỏng bằng một object Store sống qua các attempt.
- Commit được mô phỏng bằng cách dựng bản sao rồi thay tham chiếu trạng thái một lần.
- Failpoint chỉ chạy ở các vị trí được chỉ rõ.
- Không có socket, database, fsync, worker process thật hoặc thời gian chờ thật.

Vì vậy mã minh họa các quyết định của giao thức, không kiểm chứng crash durability hay tính nguyên tử của một sản phẩm lưu trữ.

### 14.1. Mã nguồn tham chiếu đầy đủ

~~~python
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, field
import hashlib
import json
from typing import Type


class TransientFailure(RuntimeError):
    pass


class OutcomeUnknown(RuntimeError):
    pass


class PermanentFailure(RuntimeError):
    pass


class AttemptsExhausted(RuntimeError):
    pass


@dataclass(frozen=True)
class Row:
    offset: int
    payment_id: str
    amount_minor: int
    currency: str = "VND"


def digest(rows: tuple[Row, ...]) -> str:
    payload = json.dumps(
        [asdict(row) for row in rows],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


# Dữ liệu do fake source cung cấp.
SOURCE_ROWS = (
    Row(0, "P101", 100000),
    Row(1, "P102", 150000),
    Row(2, "P103", 250000),
    Row(3, "P104", 50000),
)

# Oracle của fixture: khai báo từ bảng dữ kiện, không chạy transform.
EXPECTED_ROWS = (
    Row(0, "P101", 100000),
    Row(1, "P102", 150000),
    Row(2, "P103", 250000),
    Row(3, "P104", 50000),
)

PREVIOUS_ROWS = (Row(0, "P000", 40000),)
RUN_ID = "payments-20251001-v1"
CONTRACT_VERSION = "payments-v1"


@dataclass(frozen=True)
class Manifest:
    snapshot_id: str
    row_count: int
    amount_total: int
    content_digest: str


MANIFEST = Manifest(
    snapshot_id="src-s17",
    row_count=4,
    amount_total=550000,
    content_digest=digest(SOURCE_ROWS),
)


@dataclass
class Fault:
    remaining: int
    error_type: Type[RuntimeError]


class FaultPlan:
    def __init__(self, faults: dict[str, Fault] | None = None):
        self.faults = faults or {}
        self.activations: list[str] = []

    def hit(self, point: str) -> None:
        fault = self.faults.get(point)
        if fault is None or fault.remaining == 0:
            return
        if fault.remaining < 0:
            raise ValueError("Fault count must be nonnegative")
        fault.remaining -= 1
        self.activations.append(point)
        raise fault.error_type(point)

    def all_consumed(self) -> bool:
        return all(f.remaining == 0 for f in self.faults.values())


@dataclass(frozen=True)
class Page:
    snapshot_id: str
    start: int
    end: int
    rows: tuple[Row, ...]


class Source:
    def __init__(self, faults: FaultPlan):
        self.faults = faults
        self.manifest = MANIFEST

    def read_page(self, start: int, page_size: int = 2) -> Page:
        self.faults.hit(f"source.before_read:{start}")
        if page_size < 1 or not 0 <= start < len(SOURCE_ROWS):
            raise PermanentFailure("Invalid page request")

        end = min(start + page_size, len(SOURCE_ROWS))
        rows = SOURCE_ROWS[start:end]

        # Giả lập nhận một phần response rồi mất kết nối.
        # Không trả Page hoàn chỉnh ra bên gọi.
        self.faults.hit(f"source.mid_page:{start}")

        # Có thể dùng point này để mô phỏng lỗi hợp đồng.
        self.faults.hit(f"source.after_read:{start}")
        return Page(self.manifest.snapshot_id, start, end, rows)


def validate_and_transform(page: Page, manifest: Manifest) -> Page:
    if page.snapshot_id != manifest.snapshot_id:
        raise PermanentFailure("Snapshot changed")
    if not 0 <= page.start < page.end <= manifest.row_count:
        raise PermanentFailure("Invalid page bounds")
    if tuple(row.offset for row in page.rows) != tuple(
        range(page.start, page.end)
    ):
        raise PermanentFailure("Incomplete or non-contiguous page")
    if len({row.payment_id for row in page.rows}) != len(page.rows):
        raise PermanentFailure("Duplicate payment in page")
    if any(
        not row.payment_id
        or row.currency != "VND"
        or row.amount_minor < 0
        for row in page.rows
    ):
        raise PermanentFailure("Invalid row")

    # Fixture dùng phép biến đổi đồng nhất sau kiểm tra.
    return page


@dataclass(frozen=True)
class Receipt:
    snapshot_id: str
    start: int
    end: int
    payload_digest: str


def receipt_for(page: Page) -> Receipt:
    return Receipt(
        page.snapshot_id, page.start, page.end, digest(page.rows)
    )


@dataclass
class State:
    bindings: dict[str, tuple[Manifest, str]] = field(
        default_factory=dict
    )
    candidates: dict[str, dict[int, Row]] = field(
        default_factory=dict
    )
    next_offsets: dict[str, int] = field(default_factory=dict)
    receipts: dict[tuple[str, int], Receipt] = field(
        default_factory=dict
    )
    versions: dict[str, tuple[Row, ...]] = field(
        default_factory=lambda: {"previous": PREVIOUS_ROWS}
    )
    head: str = "previous"
    publication_count: int = 0


class Store:
    def __init__(self, faults: FaultPlan):
        self.faults = faults
        self.state = State()

    def bind_run(
        self, run_id: str, manifest: Manifest, contract: str
    ) -> None:
        binding = (manifest, contract)
        existing = self.state.bindings.get(run_id)
        if existing is not None:
            if existing != binding:
                raise PermanentFailure("Run binding conflict")
            return

        new = deepcopy(self.state)
        new.bindings[run_id] = binding
        new.candidates[run_id] = {}
        new.next_offsets[run_id] = 0
        self.state = new

    def authoritative_status(self, run_id: str) -> tuple[int, bool]:
        # Trong hệ thật, đây phải là truy vấn có bảo đảm phù hợp,
        # không phải đọc một cache hoặc replica trễ tùy ý.
        self.faults.hit("status.unavailable")
        return (
            self.state.next_offsets[run_id],
            self.state.head == run_id,
        )

    def staged_rows(self, run_id: str) -> tuple[Row, ...]:
        staged = self.state.candidates[run_id]
        return tuple(staged[offset] for offset in sorted(staged))

    def commit_page(self, run_id: str, page: Page) -> None:
        manifest, _ = self.state.bindings[run_id]
        if page.snapshot_id != manifest.snapshot_id:
            raise PermanentFailure("Wrong snapshot at sink")

        key = (run_id, page.start)
        requested = receipt_for(page)
        previous = self.state.receipts.get(key)
        if previous is not None:
            if previous != requested:
                raise PermanentFailure("Idempotency key conflict")
            return

        if self.state.head == run_id:
            raise PermanentFailure("Cannot mutate published version")
        if self.state.next_offsets[run_id] != page.start:
            raise PermanentFailure("Unexpected page start")

        self.faults.hit(f"sink.before_commit:{page.start}")

        new = deepcopy(self.state)
        staged = new.candidates[run_id]
        for row in page.rows:
            if row.offset in staged:
                raise PermanentFailure("Unexpected existing offset")
            staged[row.offset] = row

        new.receipts[key] = requested
        new.next_offsets[run_id] = page.end

        # Điểm commit logic duy nhất của mô hình một writer.
        self.state = new

        # Side effect đã xảy ra, nhưng bên gọi không nhận được ACK.
        self.faults.hit(f"sink.after_commit_before_ack:{page.start}")

    def validate_candidate(self, run_id: str) -> str:
        manifest, _ = self.state.bindings[run_id]
        rows = self.staged_rows(run_id)
        if self.state.next_offsets[run_id] != manifest.row_count:
            raise PermanentFailure("Progress is incomplete")
        if tuple(r.offset for r in rows) != tuple(
            range(manifest.row_count)
        ):
            raise PermanentFailure("Missing offsets")
        if len({r.payment_id for r in rows}) != len(rows):
            raise PermanentFailure("Duplicate payment_id")
        if len(rows) != manifest.row_count:
            raise PermanentFailure("Count mismatch")
        if sum(r.amount_minor for r in rows) != manifest.amount_total:
            raise PermanentFailure("Amount mismatch")
        if digest(rows) != manifest.content_digest:
            raise PermanentFailure("Manifest digest mismatch")
        if rows != EXPECTED_ROWS:
            raise PermanentFailure("Fixture oracle mismatch")
        return digest(rows)

    def publish(self, run_id: str, ready_digest: str) -> None:
        manifest, _ = self.state.bindings[run_id]
        if self.state.head == run_id:
            if self.state.versions[run_id] != EXPECTED_ROWS:
                raise PermanentFailure("Published content mismatch")
            return

        if self.state.head != "previous":
            raise PermanentFailure("Unexpected serving head")
        if self.validate_candidate(run_id) != ready_digest:
            raise PermanentFailure("Candidate changed after validation")
        if ready_digest != manifest.content_digest:
            raise PermanentFailure("Wrong ready digest")

        self.faults.hit("publish.before_commit")

        new = deepcopy(self.state)
        new.versions[run_id] = self.staged_rows(run_id)
        new.head = run_id
        new.publication_count += 1
        self.state = new

        self.faults.hit("publish.after_commit_before_ack")


def one_attempt(source: Source, store: Store, faults: FaultPlan) -> None:
    manifest = source.manifest
    store.bind_run(RUN_ID, manifest, CONTRACT_VERSION)

    # Mỗi attempt kiểm tra trạng thái có thẩm quyền trước khi ghi.
    # Sau OutcomeUnknown, không suy ra "chưa commit".
    offset, published = store.authoritative_status(RUN_ID)
    if published:
        if store.state.versions[RUN_ID] != EXPECTED_ROWS:
            raise PermanentFailure("Unexpected published rows")
        return

    while offset < manifest.row_count:
        page = source.read_page(offset)
        page = validate_and_transform(page, manifest)
        faults.hit(f"task.after_transform:{offset}")

        store.commit_page(RUN_ID, page)
        faults.hit(f"task.after_page_commit:{offset}")
        offset = page.end

    ready_digest = store.validate_candidate(RUN_ID)
    faults.hit("task.after_validation")
    store.publish(RUN_ID, ready_digest)


def execute(
    source: Source,
    store: Store,
    faults: FaultPlan,
    observed: list[dict[str, object]],
    max_attempts: int = 3,
) -> int:
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")

    for attempt in range(1, max_attempts + 1):
        try:
            one_attempt(source, store, faults)
            return attempt
        except (TransientFailure, OutcomeUnknown) as exc:
            # Góc nhìn của test harness, không phải truy vấn mạng
            # mà một client thật có thể làm khi dependency đang hỏng.
            observed.append({
                "attempt": attempt,
                "error": type(exc).__name__,
                "point": str(exc),
                "offset": store.state.next_offsets.get(RUN_ID, 0),
                "staged_count": len(
                    store.state.candidates.get(RUN_ID, {})
                ),
                "head": store.state.head,
            })
            if attempt == max_attempts:
                raise AttemptsExhausted(
                    f"Stopped after {max_attempts} attempts"
                ) from exc
            # Mô hình không sleep và không đo timeout.
            # Bộ thực thi thật cần backoff, jitter và deadline.
        except PermanentFailure:
            raise

    raise AssertionError("Unreachable")


def assert_published_once(store: Store) -> None:
    assert store.state.head == RUN_ID
    assert store.state.publication_count == 1
    assert store.state.versions["previous"] == PREVIOUS_ROWS
    assert store.state.versions[RUN_ID] == EXPECTED_ROWS
    assert store.state.next_offsets[RUN_ID] == 4
    assert len(store.state.receipts) == 2
    assert sum(
        row.amount_minor for row in store.state.versions[RUN_ID]
    ) == 550000


def demo() -> None:
    transient_cases = {
        "source.before_read:0": (TransientFailure, 0, "previous"),
        "source.mid_page:2": (TransientFailure, 2, "previous"),
        "sink.before_commit:0": (TransientFailure, 0, "previous"),
        "sink.after_commit_before_ack:0": (
            OutcomeUnknown, 2, "previous"
        ),
        "task.after_transform:0": (TransientFailure, 0, "previous"),
        "task.after_page_commit:0": (
            TransientFailure, 2, "previous"
        ),
        "task.after_validation": (TransientFailure, 4, "previous"),
        "publish.before_commit": (TransientFailure, 4, "previous"),
        "publish.after_commit_before_ack": (
            OutcomeUnknown, 4, RUN_ID
        ),
    }

    baseline_faults = FaultPlan()
    baseline_store = Store(baseline_faults)
    baseline_observed: list[dict[str, object]] = []
    assert execute(
        Source(baseline_faults),
        baseline_store,
        baseline_faults,
        baseline_observed,
    ) == 1
    assert baseline_observed == []
    assert_published_once(baseline_store)
    print("baseline: attempts=1")

    for point, (error_type, offset_after_failure, head_after_failure) in (
        transient_cases.items()
    ):
        faults = FaultPlan({point: Fault(1, error_type)})
        source = Source(faults)
        store = Store(faults)
        observed: list[dict[str, object]] = []

        attempts = execute(source, store, faults, observed)
        assert attempts == 2
        assert faults.activations == [point]
        assert faults.all_consumed()
        assert len(observed) == 1
        assert observed[0]["offset"] == offset_after_failure
        assert observed[0]["head"] == head_after_failure
        assert_published_once(store)
        print(f"{point}: attempts=2")

    # Outage kéo dài hơn ngân sách: phải kết thúc, không phát hành.
    outage = FaultPlan({
        "source.before_read:0": Fault(10, TransientFailure)
    })
    outage_store = Store(outage)
    outage_observed: list[dict[str, object]] = []
    try:
        execute(
            Source(outage), outage_store, outage, outage_observed
        )
    except AttemptsExhausted:
        pass
    else:
        raise AssertionError("Expected bounded failure")

    assert len(outage.activations) == 3
    assert len(outage_observed) == 3
    assert outage_store.state.head == "previous"
    assert outage_store.state.next_offsets[RUN_ID] == 0
    assert outage_store.state.publication_count == 0
    assert outage_store.state.versions["previous"] == PREVIOUS_ROWS
    print("persistent outage: bounded failure")

    # Lỗi hợp đồng không đi vào vòng retry tạm thời.
    permanent = FaultPlan({
        "source.after_read:0": Fault(1, PermanentFailure)
    })
    permanent_store = Store(permanent)
    try:
        execute(
            Source(permanent), permanent_store, permanent, []
        )
    except PermanentFailure:
        pass
    else:
        raise AssertionError("Expected permanent failure")

    assert permanent.activations == ["source.after_read:0"]
    assert permanent_store.state.head == "previous"
    assert permanent_store.state.next_offsets[RUN_ID] == 0
    print("permanent source error: stopped")

    # Một lỗi status làm attempt mới không được ghi vội.
    status_faults = FaultPlan({
        "status.unavailable": Fault(1, TransientFailure)
    })
    status_store = Store(status_faults)
    assert execute(
        Source(status_faults), status_store, status_faults, []
    ) == 2
    assert_published_once(status_store)
    print("status unavailable: verified before continuation")


if __name__ == "__main__":
    demo()
~~~

### 14.2. Kết quả kỳ vọng khi người học chạy ví dụ

Bộ mã được thiết kế để:

- Baseline hoàn thành trong một attempt.
- Mỗi failpoint tạm thời trong transient_cases kích hoạt đúng một lần và hoàn thành trong hai attempt.
- Ở lỗi sau commit trang đầu, harness quan sát offset=2 dù client đã nhận exception.
- Ở lỗi sau publish, harness quan sát head mới; attempt kế tiếp xác minh rồi kết thúc.
- Outage kéo dài dừng sau ba attempt và giữ head previous.
- PermanentFailure không bị đưa vào retry tạm thời.
- Candidate hoàn tất có hai receipt, bốn giao dịch và tổng 550.000 VND.
- publication_count chỉ tăng một lần.

Các assertion là tiêu chí thực hành, không phải chứng nhận mã đã được thực thi trong quá trình soạn bài.

### 14.3. Vì sao code đọc trạng thái trước khi tiếp tục?

Sau OutcomeUnknown, attempt sau không phát lại từ một biến offset cũ trong bộ nhớ. Nó đọc trạng thái có thẩm quyền của Store:

- Nếu trang đầu đã commit, next_offset=2.
- Nếu chưa commit, next_offset vẫn bằng 0.
- Nếu đã publish, head trỏ đúng run_id và phiên bản được kiểm tra lại.
- Nếu không đọc được status, attempt đó thất bại mà chưa ghi thêm.

Trong mô hình, dữ liệu, receipt và offset nguyên tử nên status đủ để quyết định tiếp tục. Trong hệ thật, cần chứng minh status có bảo đảm tương ứng. Một bảng audit được ghi sau transaction chính không tự có tính chất đó.

### 14.4. Các giới hạn cần giữ nguyên khi diễn giải

Không gọi kết quả mô phỏng là “đã đạt exactly-once trên hệ phân tán”. Store chỉ mô phỏng một writer và một điểm chuyển trạng thái nguyên tử.

Mã cũng chưa bao phủ:

- Hai writer thật cùng commit.
- Mất điện hoặc khởi động lại process chứa Store.
- Rò rỉ connection và timeout thực.
- Replica trễ, đọc không nhất quán hoặc dữ liệu storage bị hỏng.
- Dọn candidate cũ trong khi attempt vẫn chạy.
- Lỗi ở dịch vụ cảnh báo hoặc hệ thống telemetry.
- Nhiều sink độc lập.
- Nguồn có giao dịch được cập nhật hoặc xóa trong khi đọc.

Những nội dung này cần thí nghiệm bổ sung theo kiến trúc thực tế. Không sửa mô hình bằng cách bỏ các assertion chỉ vì một trường hợp mới khó kiểm soát; hãy mở rộng hợp đồng và state machine.

## 15. Chuyển từ fake sang thí nghiệm tích hợp

Để kiểm tra dependency thật, giữ nguyên oracle và thay các adapter nguồn/đích. Không cần tạo dữ liệu lớn ngay từ đầu; bốn giao dịch đủ để quan sát mất, trùng và phát hành dở dang.

### 15.1. Nguồn thử nghiệm

Một HTTP stub hoặc dịch vụ nguồn thử nghiệm cần hỗ trợ các hành vi được chọn:

- Trả trang đầy đủ theo snapshot và cursor.
- Trả lỗi trước khi gửi response.
- Trì hoãn lâu hơn deadline.
- Gửi một phần response rồi đóng kết nối.
- Lặp trang hoặc đổi snapshot_id có chủ đích.
- Ghi lại request_id, cursor, thời điểm và hành vi đã kích hoạt.

Đừng chỉ thay response bằng một danh sách rỗng để mô phỏng mọi lỗi. Điều đó kiểm tra việc hết dữ liệu, không kiểm tra parser bị ngắt hoặc timeout.

Nếu dùng nguồn thật, chọn namespace và dữ liệu thử nghiệm có thể nhận diện rõ, với cùng hợp đồng connector. Không dùng dữ liệu sản xuất đang thay đổi như oracle của một test cần lặp lại chính xác.

### 15.2. Đích database

Trong một schema thử nghiệm, cần thể hiện được ít nhất bốn loại trạng thái:

~~~text
run_binding:
  run_id, snapshot_id, contract_version, source_manifest

page_receipt:
  run_id, page_start, page_end, payload_fingerprint

candidate_rows:
  run_id, source_offset, payment_id, amount, currency

serving_head:
  product_id, version_id, head_revision
~~~

Ràng buộc duy nhất và điều kiện cập nhật phải bảo vệ grain đúng. Ví dụ receipt duy nhất theo run_id và page_start; candidate có source_offset duy nhất trong run; payment_id duy nhất nếu hợp đồng nguồn yêu cầu.

Một trình tự khái niệm cho commit trang:

~~~text
BEGIN
  xác minh run binding;
  khóa hoặc so sánh tiến độ hiện hành;
  nếu receipt đã có:
      cùng fingerprint -> trả kết quả cũ;
      khác fingerprint -> lỗi xung đột;
  nếu chưa có receipt:
      xác minh page_start bằng next_offset;
      ghi các dòng candidate;
      ghi receipt;
      cập nhật next_offset;
COMMIT
~~~

Đây là thiết kế giao thức, không phải SQL hoàn chỉnh. Khi hiện thực cần xét isolation, deadlock, unique violation do concurrency và cách xử lý transaction bị abort.

Không dùng INSERT ... ON CONFLICT DO NOTHING rồi mặc định mọi xung đột là một retry hợp lệ. Nó có thể che trường hợp cùng key nhưng amount khác. Cần so sánh fingerprint hoặc nội dung có thẩm quyền.

### 15.3. Tạo lỗi mất phản hồi sau commit

Kịch bản mạnh hơn việc ném exception trước câu lệnh ghi:

1. Gửi thao tác có operation_id.
2. Cho đích commit.
3. Chặn riêng phản hồi về client hoặc dùng failpoint ở adapter ngay sau xác nhận commit bên server.
4. Xác nhận client nhận timeout hoặc lỗi kết nối.
5. Mở lại đường truyền.
6. Kiểm tra receipt và dữ liệu bằng một kết nối mới.
7. Cho client phục hồi.
8. Đối chiếu toàn bộ candidate và serving head.

Cần chứng minh bước 2 đã xảy ra trước bước 3 bằng bằng chứng của hệ đích. Nếu chỉ nhìn exception ở client, chưa biết test đã đi qua ranh giới commit hay chưa.

Một failpoint trong adapter sau khi hàm commit trả về giúp kiểm tra recovery logic, nhưng không hoàn toàn giống packet loss thực. Proxy hoặc sự cố mạng thật trong môi trường thử nghiệm bổ sung bằng chứng về driver và connection pool.

### 15.4. Object storage và lakehouse

Với dữ liệu file:

- Mỗi attempt ghi vào vùng candidate hoặc đường dẫn có danh tính rõ.
- Manifest chỉ liệt kê file hoàn chỉnh và gắn với phiên bản.
- Validation kiểm tra đủ file, schema, count và giá trị.
- Commit hoặc serving pointer dùng cơ chế được storage/table format bảo đảm.
- Reader không tự quét mọi file tạm trong prefix.

Thí nghiệm nên dừng writer sau file thứ nhất, trong khi manifest chưa hoàn tất; consumer phải tiếp tục đọc phiên bản cũ. Sau phục hồi, không để cả file cũ và file ghi lại cùng được đưa vào manifest nếu chúng chứa cùng dữ liệu.

Một table format có transaction không tự bảo vệ một hệ thứ hai, chẳng hạn một API thông báo hoặc một bảng điều khiển độc lập. Mỗi side effect cần được xét theo ranh giới riêng.

## 16. Bộ điều phối: task retry không thay thế giao thức dữ liệu

Bộ điều phối cần biết task nào thất bại, khi nào chạy lại và task phụ thuộc có được phép tiếp tục. Hệ đích cần biết dữ liệu nào đã được ghi. Hai lớp này phải phối hợp.

Airflow khuyến nghị task tạo kết quả hoàn chỉnh và có cùng kết quả khi chạy lại; đầu vào theo partition cố định giúp tránh thay đổi giữa các attempt. Đây là lý do thí nghiệm cần giữ snapshot và run binding ổn định. [Airflow 2.10.5 — Best Practices](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html).

### 16.1. Cấu hình retry có ý nghĩa cụ thể

Ví dụ chính sách cho một task trong một hệ điều phối:

~~~yaml
task_policy:
  max_attempts: 3
  per_attempt_deadline_seconds: 30
  retryable_categories:
    - temporary_source_unavailable
    - temporary_sink_unavailable
    - outcome_unknown_with_safe_resolution
  retry_delay:
    strategy: exponential_with_jitter
    initial_seconds: 2
    max_seconds: 10
  stop_on:
    - run_binding_conflict
    - schema_contract_violation
    - candidate_validation_failure
~~~

Đây là schema chính sách minh họa, không phải cấu hình Airflow có thể dán trực tiếp. Công cụ thực tế có tên thuộc tính và cơ chế phân loại exception riêng.

Execution timeout của task và timeout của lời gọi từ xa có phạm vi khác nhau. Cần kiểm tra điều gì xảy ra với câu query ở database khi task hết thời gian: query bị hủy, tiếp tục chạy hay trạng thái chưa rõ.

### 16.2. Gate phụ thuộc

Một luồng hợp lý:

~~~text
extract/stage
    ↓
validate_candidate
    ↓
publish_exact_candidate
    ↓
notify_or_refresh_consumer
~~~

Khi validate_candidate thất bại, publish phải bị chặn. Không dùng một quy tắc phụ thuộc cho phép publish chạy chỉ vì mọi task trước “đã kết thúc”, kể cả kết thúc thất bại.

Nếu notify thất bại sau publish, trạng thái dữ liệu có thể vẫn đúng. Retry notify cần operation key riêng để tránh gửi thông báo lặp nếu dịch vụ thông báo có side effect. Không rollback dữ liệu đúng chỉ vì một kênh thông báo không sẵn sàng, trừ khi hợp đồng nghiệp vụ thực sự yêu cầu cơ chế khác.

### 16.3. Chạy lại và backfill

Một lần chạy lại kỹ thuật trên cùng snapshot có thể dùng lại run binding. Một backfill dùng dữ liệu hoặc quy tắc mới cần revision mới theo hợp đồng.

Kịch bản cần kiểm tra:

- Retry một task.
- Chạy lại toàn bộ DAG hoặc workflow.
- Backfill một cửa sổ cũ.
- Hai cửa sổ liền nhau chạy đồng thời.
- Một revision mới hoàn thành trước revision cũ.
- Worker cũ phát hành muộn.

Serving head cần ngăn một revision cũ ghi đè revision mới hơn nếu đó là yêu cầu của sản phẩm. Một con trỏ không có điều kiện so sánh hiện trạng rất dễ bị writer muộn ghi đè.

## 17. Spark và xử lý liên tục

Khi pipeline dùng Spark, cần xét cả retry task bên trong job và retry job do bộ điều phối. Một hàm ghi side effect ra ngoài trong quá trình xử lý có thể được gọi lại, dù người viết không chủ động chạy lại hàm đó.

### 17.1. Không suy rộng exactly-once tới mọi sink

Structured Streaming có cơ chế checkpoint và phục hồi, nhưng ngữ nghĩa còn phụ thuộc nguồn, chế độ và sink. Với foreachBatch, tài liệu Spark 3.5.8 nêu mặc định là at-least-once; batchId có thể hỗ trợ deduplicate đầu ra khi sink được thiết kế tương ứng. [Spark 3.5.8 — Structured Streaming Programming Guide](https://spark.apache.org/docs/3.5.8/structured-streaming-programming-guide.html#foreachbatch).

Vì vậy một test phải kiểm tra sink thực tế, không chỉ thấy checkpoint tồn tại rồi kết luận mọi side effect xảy ra đúng một lần.

Khóa deduplication thường cần bao gồm danh tính query/checkpoint và batchId theo thiết kế. Nếu tạo checkpoint mới làm batchId bắt đầu lại, receipt chỉ dùng batchId có thể nhầm batch mới với batch cũ.

### 17.2. Điểm chèn lỗi cho micro-batch

Các điểm quan trọng:

1. Sau đọc offset nhưng trước ghi sink.
2. Trong lúc ghi một phần partition.
3. Sau sink commit nhưng trước callback kết thúc.
4. Sau callback nhưng trước khi tiến độ được xác nhận theo cơ chế engine.
5. Khi khởi động lại từ checkpoint còn nguyên.
6. Khi cấu hình hoặc schema thay đổi không tương thích với checkpoint.
7. Khi worker cũ còn side effect từ batch trước.

Kỳ vọng phải căn cứ vào bảo đảm của nguồn và sink. Không dùng một tập tin log phía driver làm bằng chứng duy nhất rằng cả batch đã bền vững.

### 17.3. Nhiều sink không có transaction chung

Giả sử cùng một batch ghi vào warehouse và một dịch vụ tìm kiếm:

~~~text
warehouse commit thành công
→ worker dừng
→ search chưa nhận dữ liệu
~~~

Retry toàn bộ batch có thể ghi warehouse lần nữa. Có thể dùng receipt và thao tác idempotent riêng cho mỗi sink, theo dõi trạng thái hoàn tất tổng hợp và phát hành sau khi mọi nghĩa vụ đạt.

Việc sink A và sink B đều hỗ trợ transaction riêng không tạo ra transaction chung giữa A và B. Test cần quan sát trạng thái lệch tạm thời và chính sách phục hồi, không chỉ kiểm tra cuối cùng cả hai có dữ liệu.

### 17.4. Offset, watermark và retention

Checkpoint nguồn cho biết tiến độ theo giao thức; watermark thường phục vụ xử lý event time và trạng thái dữ liệu đến muộn. Không dùng hai khái niệm này thay thế cho nhau.

Sau outage dài:

- Dữ liệu nguồn có còn trong thời gian lưu giữ để replay không?
- State hoặc checkpoint có còn tương thích không?
- Dữ liệu đến muộn có bị loại theo chính sách watermark không?
- Có cần backfill riêng thay vì tiếp tục tự động không?
- Đã có bằng chứng cho mọi record trong phạm vi cần phục hồi chưa?

Không xóa checkpoint để “cho chạy lại từ đầu” mà không xét trạng thái sink và khả năng nhân bản. Nếu cần reset, đó phải là một kịch bản phục hồi có oracle, phạm vi và revision rõ ràng.

## 18. Thiết kế thí nghiệm có thể lặp lại

Một thí nghiệm nên có manifest riêng, không chỉ một ghi chú “đã thử tắt mạng”.

~~~yaml
experiment_id: payments-f04-001
hypothesis: >
  Khi trang đầu đã commit nhưng ACK bị mất,
  lần phục hồi đọc tiến độ bền vững và không tạo bản sao.
environment: isolated-test
fixture:
  snapshot_id: src-s17
  expected_count: 4
  expected_amount_minor: 550000
  currency: VND
fault:
  target: sink_page_commit
  point: after_commit_before_ack
  page_start: 0
  activation_count: 1
  maximum_duration_seconds: 10
expected:
  after_fault:
    next_offset: 2
    serving_head: previous
  after_recovery:
    count: 4
    amount_minor: 550000
    publication_count: 1
stop_conditions:
  - scope_outside_test_namespace
  - injection_exceeds_maximum_duration
  - cannot_restore_fault_control
cleanup:
  remove_fault: true
  verify_connectivity: true
  retain_evidence: true
~~~

Đây là mẫu mô tả thí nghiệm, không phải cấu hình của một fault-injection framework cụ thể.

### 18.1. Baseline trước lỗi

Chạy luồng không chèn lỗi trên cùng fixture và cấu hình liên quan. Baseline cần chứng minh:

- Fixture đúng và oracle có thể dùng.
- Endpoint, quyền và namespace đã đúng.
- Candidate hợp lệ và publish thành công.
- Bộ đo quan sát được các trạng thái cần thiết.
- Thời gian xử lý bình thường có đủ khoảng cách với deadline.

Nếu baseline đã sai, lỗi thí nghiệm có thể che nguyên nhân ban đầu. Không gọi việc hệ thống vốn không kết nối được là thành công của một test ngắt kết nối.

### 18.2. Lỗi xác định trước, ngẫu nhiên sau

Ban đầu dùng failpoint có tên và số lần kích hoạt cụ thể. Ví dụ “sau commit trang [0,2), trước ACK, một lần” dễ lặp lại hơn “thỉnh thoảng mất mạng”.

Khi mở rộng sang lịch lỗi ngẫu nhiên:

- Lưu seed và lịch thực tế.
- Ghi cả thời điểm monotonic tương đối và timestamp phục vụ đối chiếu.
- Phân biệt seed tái tạo lịch chọn lỗi với các điều kiện phân tán không hoàn toàn tái tạo.
- Giữ test xác định cho các ranh giới nguy hiểm đã biết.
- Không kết luận một seed không phát hiện lỗi là bằng chứng bao phủ mọi lịch lỗi.

### 18.3. Phạm vi và điều kiện dừng

Chọn dependency, namespace và workload rõ ràng. Cơ chế chèn lỗi nên tự kết thúc nếu bộ điều khiển thí nghiệm mất liên lạc, khi công cụ hỗ trợ.

Điều kiện dừng không chỉ là “test đã xong”. Cần dừng nếu lỗi kéo dài quá phạm vi, mất khả năng khôi phục cấu hình hoặc đang tác động tới tài nguyên ngoài thí nghiệm.

Đây là phần thiết kế để thí nghiệm có kết quả diễn giải được. Nó không thay thế quy trình vận hành của tổ chức khi áp dụng lên môi trường có người dùng thật.

### 18.4. Teardown là một phần của tiêu chí hoàn tất

Sau khi thu thập trạng thái cuối:

1. Gỡ riêng cấu hình lỗi đã chèn.
2. Xác nhận endpoint trở lại hành vi baseline.
3. Xác nhận không còn worker hoặc query của thí nghiệm đang chạy ngoài ý muốn.
4. Kiểm tra lock, connection và tài nguyên tạm liên quan.
5. Giữ bằng chứng cần thiết.
6. Dọn dữ liệu thử nghiệm theo phạm vi đã định, khi không còn attempt hợp lệ sử dụng.

Không dọn toàn bộ candidate chung chỉ vì có cùng ngày nghiệp vụ. Một attempt khác có thể vẫn cần dữ liệu đó. Dọn dẹp cần danh tính thí nghiệm, run, namespace và chính sách giữ dữ liệu rõ ràng.

## 19. Đo thời gian phát hiện, phục hồi và backlog

Task cuối cùng SUCCESS chưa đủ mô tả khả năng phục hồi.

Các mốc có thể ghi:

~~~text
t0: lỗi bắt đầu thực sự có hiệu lực
t1: hệ thống phát hiện hoặc ghi nhận lỗi
t2: lỗi được gỡ, dependency trở lại điều kiện phục vụ
t3: pipeline bắt đầu tiến triển trở lại
t4: dữ liệu cần phục hồi đã đạt kiểm tra và được phục vụ
t5: backlog trở về ngưỡng mục tiêu
~~~

Các metric tương ứng:

- Thời gian phát hiện: t1 - t0.
- Thời gian từ khi dependency sẵn sàng tới khi pipeline tiến triển: t3 - t2.
- Thời gian phục hồi dữ liệu sau khi gỡ lỗi: t4 - t2.
- Tổng thời gian từ sự cố tới dữ liệu hợp lệ: t4 - t0.
- Thời gian xử lý hết backlog theo mục tiêu: t5 - t2.

Phải ghi rõ metric nào được dùng khi đánh giá mục tiêu phục hồi. Không báo một con số “RTO 10 giây” mà không nêu mốc bắt đầu và điều kiện kết thúc.

Dùng đồng hồ đơn điệu cho khoảng thời gian bên trong một tiến trình. Khi ghép mốc từ nhiều máy, cần xét đồng bộ đồng hồ và sai số; một timestamp log ở client không tự thay thế timestamp commit ở server.

### 19.1. Không suy ra mất dữ liệu từ độ trễ

Trong fixture, candidate mới chưa phát hành trong thời gian outage. Nếu snapshot nguồn còn nguyên và sau phục hồi có đúng bốn giao dịch, dữ liệu có thể bị chậm mà không bị mất.

Ngược lại, một pipeline hoàn thành nhanh nhưng bỏ P104 đã mất dữ liệu so với hợp đồng. Cần so sánh tập khóa, multiplicity và payload với nguồn có thẩm quyền; không chỉ đo thời gian.

Mục tiêu mất dữ liệu cần gắn với ranh giới đã cam kết. Nếu nguồn đã xác nhận nhận dữ liệu nhưng retention hết trước khi pipeline đọc lại, checkpoint đúng của pipeline cũng không tự khôi phục record đã biến mất khỏi nguồn.

### 19.2. Backlog phụ thuộc năng lực sau phục hồi

Ví dụ độc lập với fixture bốn giao dịch:

- Nguồn tiếp tục tạo 1.000 record mỗi giây.
- Pipeline ngừng xử lý 60 giây.
- Backlog mới là 60.000 record.
- Khi phục hồi, năng lực xử lý duy trì là 1.500 record mỗi giây.
- Nguồn vẫn tạo 1.000 record mỗi giây.

Tốc độ rút backlog là 500 record mỗi giây. Trong mô hình tốc độ ổn định này:

~~~text
60.000 / (1.500 - 1.000) = 120 giây
~~~

Không dùng 60.000/1.500=40 giây vì phép tính đó bỏ qua dữ liệu mới đang đến. Nếu năng lực phục hồi không lớn hơn tốc độ đến, backlog không tự giảm trong mô hình này.

Thí nghiệm tải cần xác minh năng lực bền vững, giới hạn của đích và retry traffic; các con số tính toán chỉ là giả định lập kế hoạch.

## 20. Oracle và bằng chứng sau phục hồi

Một test lỗi cần oracle độc lập với việc task có hoàn thành hay không.

### 20.1. Kiểm tra kết quả fixture

Khi phát hành thành công, đối chiếu:

| Kiểm tra | Kỳ vọng |
|---|---|
| Tập payment_id | Chính xác P101, P102, P103, P104 |
| Số dòng | 4 |
| Số payment_id phân biệt | 4 |
| Giá trị mỗi khóa | 100.000; 150.000; 250.000; 50.000 |
| currency | VND cho cả bốn |
| Tổng amount | 550.000 VND |
| next_offset | 4 |
| Receipt trang | Hai receipt cho [0,2) và [2,4) |
| Serving head | payments-20251001-v1 |
| Phiên bản previous | Vẫn giữ dữ liệu baseline theo hợp đồng bài |
| Số hiệu ứng publish | 1 |

Count và tổng có thể cùng đúng khi một giá trị giảm và giá trị khác tăng bù. Vì vậy vẫn cần kiểm tra từng khóa hoặc multiset đầy đủ của các cột được cam kết.

Digest là một kiểm soát hỗ trợ. Không dùng digest bằng nhau để khẳng định không thể có va chạm; cũng không dùng cùng một lỗi serialize ở cả hai phía rồi gọi đó là oracle độc lập. Fixture giữ so sánh trực tiếp EXPECTED_ROWS để mục tiêu bài tập rõ ràng.

### 20.2. Kiểm tra trạng thái trung gian

Phục hồi cuối cùng đúng chưa đủ nếu trong lúc lỗi consumer đã thấy candidate dở dang.

Cần một reader quan sát serving trong suốt thí nghiệm:

~~~text
Mỗi lần đọc phải thấy:
  previous đầy đủ
hoặc
  snapshot mới đầy đủ
~~~

Không được thấy trạng thái trộn P000 với P101–P104, hoặc chỉ hai giao dịch đầu của snapshot mới.

Một consumer đọc nhiều câu query có thể quan sát head thay đổi giữa hai lần đọc. Nếu yêu cầu một phiên đọc nhất quán, reader nên chốt version_id một lần rồi đọc phiên bản bất biến đó, hoặc dùng transaction/snapshot phù hợp. Chỉ có thao tác đổi head nguyên tử chưa bảo đảm mọi chuỗi query của consumer tự nhất quán.

### 20.3. Bằng chứng kích hoạt lỗi

Tối thiểu cần ghi:

- experiment_id và fault point.
- Số lần điểm lỗi được gọi.
- Số lần lỗi thực sự được kích hoạt.
- attempt_id, operation_id và request_id liên quan.
- Trạng thái ở đích trước và sau ranh giới lỗi.
- Thời điểm gỡ lỗi và kết quả xác minh.

Một failpoint dự kiến một lần nhưng kích hoạt 0 lần làm test chưa đạt điều kiện. Một failpoint kích hoạt 5 lần thay vì 1 lần cũng thay đổi thí nghiệm; không diễn giải theo kế hoạch ban đầu.

### 20.4. Quan sát không làm thay đổi hành vi cần kiểm tra

Một observer ghi đồng bộ vào cùng database đang bị lỗi có thể làm test treo thêm hoặc thay đổi thứ tự. Cần biết dữ liệu quan sát nào lấy từ client, sink, proxy hoặc scheduler, và mức tin cậy của từng nguồn.

Trong bộ mô phỏng, observed đọc trực tiếp Store là đặc quyền của test harness. Client thật không được phép giả định có góc nhìn trực tiếp đó khi mạng đang hỏng.

## 21. Runbook phục hồi theo trạng thái

### Bước 1: giữ nguyên danh tính và bằng chứng

Ghi run_id, attempt_id, snapshot, operation key, candidate version và điểm lỗi cuối cùng đã biết. Không xóa receipt hoặc đổi run_id để làm lỗi biến mất.

Nếu còn worker hoặc query đang chạy, xác định quyền ghi hiện hành của chúng trước khi khởi động attempt mới.

### Bước 2: xác định chắc chắn chưa commit, đã commit hay chưa rõ

- Nếu đích chứng minh chưa áp dụng và thao tác có thể thử lại, phát lại theo chính sách.
- Nếu đích chứng minh đã áp dụng đúng payload, tiếp tục từ trạng thái bền vững.
- Nếu cùng key có payload khác, dừng và điều tra xung đột.
- Nếu chưa xác minh được, giữ trạng thái chưa rõ và tránh tạo side effect mới không được bảo vệ.

Không dùng việc không tìm thấy log ở client làm bằng chứng chưa commit.

### Bước 3: khôi phục dependency

Gỡ fault injection hoặc xử lý sự cố theo phạm vi thực tế. Xác nhận DNS, kết nối, quyền, quota và trạng thái dịch vụ tương ứng; một health check chung có thể chưa kiểm tra đúng thao tác ghi của pipeline.

Nếu lỗi là tải, khởi động lại hàng loạt task cùng lúc có thể làm hệ thống quá tải lần nữa. Mở lại có giới hạn theo năng lực và backlog.

### Bước 4: tiếp tục từ nguồn và trạng thái đã chốt

Dùng đúng snapshot, contract và code revision của lần xử lý, trừ khi có quyết định tạo revision mới.

Nếu nguồn cũ không còn replay được, không báo phục hồi thành công chỉ vì task chạy trên dữ liệu latest. Ghi rõ phạm vi thiếu và thiết kế backfill hoặc xử lý ngoại lệ cần thiết.

### Bước 5: kiểm tra candidate trước publish

Đối chiếu count, khóa, multiplicity, tổng và payload. Kiểm tra các nhánh lỗi hoặc quarantine có được phép không. Xác nhận kết quả validation gắn với đúng candidate sẽ được publish.

Nếu candidate được sửa sau validation, phải có bằng chứng kiểm tra phù hợp với nội dung mới.

### Bước 6: xác minh phát hành và trạng thái bộ điều phối

Sau publish, đọc serving head và phiên bản bằng con đường consumer thực tế. Xác nhận bộ điều phối ghi nhận kết quả đúng, còn callback nào thất bại và có cần retry riêng không.

Không chạy lại toàn bộ side effect chỉ vì một callback báo lỗi sau khi dữ liệu đã hoàn tất.

### Bước 7: hoàn tất thí nghiệm và ghi hạn chế

Gỡ cấu hình lỗi, xác nhận môi trường trở lại baseline và giữ báo cáo. Phân biệt:

- Thuộc tính đã được chứng minh trong test này.
- Thuộc tính thất bại.
- Điều chưa được thử.
- Điều không đủ bằng chứng do test hoặc observer lỗi.

Một kết quả INCONCLUSIVE hoặc ERROR tốt hơn một kết quả PASS không có bằng chứng kích hoạt lỗi.

## 22. Mẫu báo cáo một thí nghiệm

Ví dụ dưới đây là kết quả **kỳ vọng** của F04, không phải log thực thi:

~~~yaml
experiment_id: payments-f04-001
fixture_snapshot: src-s17
logical_run_id: payments-20251001-v1
fault:
  point: sink.after_commit_before_ack
  page_start: 0
  planned_activations: 1
  observed_activations: 1
first_attempt:
  client_result: outcome_unknown
  destination_observation:
    next_offset: 2
    candidate_count: 2
    serving_head: previous
recovery:
  authoritative_status_read: true
  attempts_used: 2
  final_next_offset: 4
  final_count: 4
  final_distinct_payment_count: 4
  final_amount_minor: 550000
  currency: VND
  full_result_matches_oracle: true
  page_receipt_count: 2
  publication_count: 1
safety: PASS
recovery_contract: PASS
fault_activation: PASS
cleanup: REQUIRED_IN_INTEGRATION_TEST
overall: EXPECTED_PASS_FOR_DESCRIBED_MODEL
limitations:
  - no_real_network_in_this_model
  - no_process_restart_durability_test
  - single_writer_only
~~~

Một báo cáo thực tế nên có thời gian đo, phiên bản connector, query hoặc commit identifier và vị trí bằng chứng. Không điền thời gian phục hồi giả từ ví dụ ngân sách timeout.

### 22.1. Quy tắc kết luận

| Điều kiện | Kết luận phù hợp |
|---|---|
| Lỗi kích hoạt đúng, bất biến đúng, phục hồi đạt hợp đồng | PASS cho phạm vi đã thử |
| Có mất, trùng, phục vụ dở dang hoặc phục hồi sai | FAIL |
| Lỗi không kích hoạt hoặc không đi qua điểm cần thử | INCONCLUSIVE hoặc NOT_EXERCISED |
| Harness, observer hoặc dependency test không hoạt động | ERROR theo quy ước của nhóm |
| Hết retry đúng thiết kế trong test outage kéo dài | Có thể PASS cho hợp đồng dừng có giới hạn |
| Pipeline cuối cùng thành công nhưng vượt ngân sách phục hồi | FAIL nếu ngân sách đó là yêu cầu bắt buộc |

Trạng thái pipeline FAILED có thể là kết quả đúng của một test yêu cầu dừng sau ba attempt. Ngược lại, pipeline SUCCESS có thể là test FAIL nếu dữ liệu sai hoặc lỗi chưa từng được chèn.

## 23. Các lỗi thiết kế kiểm thử thường gặp

| Cách làm | Vì sao thiếu bằng chứng | Cách sửa |
|---|---|---|
| Chỉ assert có exception | Chưa kiểm tra dữ liệu đã thay đổi gì | Đọc receipt, checkpoint, candidate và serving |
| Chỉ ném lỗi trước mọi thao tác ghi | Không thử mất phản hồi sau commit | Thêm failpoint sau commit và trước ACK |
| Chỉ kiểm tra task retry thành công | Có thể đã nhân bản hoặc bỏ record | Đối chiếu oracle từng khóa và multiplicity |
| Đổi run_id ở mỗi attempt | Né cơ chế idempotency | Giữ run binding, đổi attempt_id |
| Dùng latest làm nguồn khi retry | Đầu vào có thể đổi | Chốt snapshot hoặc revision |
| Coi mọi timeout là rollback | Có thể commit đã xảy ra | Giữ outcome unknown và xác minh |
| Coi UPSERT là đủ cho mọi nghiệp vụ | Có thể cộng dồn hoặc ghi đè payload sai | Xác định key, fingerprint và phép cập nhật |
| Tắt toàn bộ mạng rồi không có observer | Khó biết lỗi nào gây tác động | Chọn ranh giới và kênh quan sát phù hợp |
| Chỉ kiểm tra cuối cùng | Bỏ sót phục vụ candidate dở dang | Quan sát consumer trong suốt test |
| Retry ở nhiều tầng không tính tổng | Có thể tăng tải theo cấp số nhân | Dùng ngân sách và một chính sách phối hợp |
| Reset checkpoint tùy tiện | Có thể replay sai hoặc mất dedupe context | Thiết kế quy trình reset và oracle riêng |
| Dọn candidate ngay khi task FAILED | Dữ liệu có thể đã commit hoặc còn writer | Xác minh ownership và trạng thái trước dọn |
| Không kiểm tra fault activation | Có thể pipeline chưa gặp lỗi | Assert số lần và vị trí kích hoạt |
| Chỉ đọc một replica trễ để xác minh commit | Không thấy chưa chắc chưa tồn tại | Dùng nguồn trạng thái có bảo đảm cần thiết |
| Gọi mô phỏng trong bộ nhớ là crash test | Không kiểm tra storage hoặc process thật | Báo đúng tầng và bổ sung tích hợp |

Một hệ thống chịu lỗi tốt không có nghĩa nó bỏ qua mọi lỗi. Nó đưa mỗi trạng thái về một phản ứng có giới hạn, bảo vệ dữ liệu và giữ đủ thông tin để phục hồi.

## 24. Bài tập thực hành

Các bài 1–10 dùng fixture src-s17. Mỗi biến thể bắt đầu độc lập từ baseline, không cộng dữ liệu của các biến thể.

1. Trước khi nhận trang đầu, nguồn bị timeout. Candidate, next_offset và serving head phải có trạng thái nào?
2. Sau commit trang [0,2), phản hồi bị mất. Nêu điều client biết, điều client chưa biết và bằng chứng cần đọc.
3. Worker dừng sau transform trang [0,2), trước commit. Sau restart có thể bỏ qua trang này không? Vì sao?
4. Worker dừng sau validation, trước publish. Candidate và serving có thể khác nhau thế nào mà vẫn đúng hợp đồng?
5. Publish đã đổi head nhưng ACK mất. Nếu attempt mới append toàn bộ bốn record thêm lần nữa, bất biến nào bị vi phạm?
6. Cùng run_id và page_start=0 được phát lại với P101 amount=110.000 thay vì 100.000. Phản ứng đúng là gì?
7. Nguồn chỉ trả hai record đầu rồi báo hết. Tại sao mọi HTTP request thành công vẫn chưa đủ để publish?
8. Candidate có bốn dòng, tổng 550.000 nhưng P101 giảm 10.000 và P102 tăng 10.000. Những kiểm tra nào phát hiện?
9. Outage được cấu hình kích hoạt mười lần, max_attempts=3. Nêu số lỗi được tiêu thụ và trạng thái kết thúc kỳ vọng.
10. Một thí nghiệm dự kiến lỗi sau commit nhưng observed_activations=0. Có được kết luận chịu lỗi tốt không?

Các bài 11–15 là tình huống riêng:

11. Có ba tầng retry lồng nhau, mỗi tầng tối đa ba attempt toàn bộ thao tác. Tính số lời gọi tầng cuối trong trường hợp xấu theo giả định này.
12. Một thao tác có ba attempt, deadline mỗi attempt 5 giây, backoff tối đa 2 và 4 giây. Tính ngân sách đơn giản; nêu điều kiện để con số đó có ý nghĩa.
13. Hai worker cùng giữ run_id; worker A hết lease, worker B đã tiếp quản, rồi A ghi muộn. Vì sao lease đơn thuần chưa đủ? Thiết kế một assertion ở đích.
14. Với tốc độ nguồn 1.000 record/giây, outage 60 giây và năng lực phục hồi 1.500 record/giây, tính thời gian rút backlog trong mô hình ổn định.
15. Chọn một pipeline batch hoặc streaming quen thuộc. Viết một thí nghiệm mất phản hồi sau ghi gồm oracle, failpoint, trạng thái trung gian, recovery, fault activation và teardown. Nêu điều mô phỏng không chứng minh được.

Bài mở rộng: bổ sung kiểm tra xung đột receipt và hai writer vào một phiên bản riêng của mô hình. Giữ riêng kết quả test của phiên bản mới; không thay kết quả kỳ vọng của fixture gốc mà không nêu thay đổi hợp đồng.

## 25. Hướng tự đối chiếu bài tập

### Bài 1–5: ranh giới trạng thái

1. Candidate rỗng, next_offset=0, serving head=previous. Timeout trước khi có dữ liệu không cho phép tăng tiến độ.
2. Client biết không nhận được phản hồi hoàn tất. Nó chưa thể từ đó biết commit đã xảy ra hay chưa. Theo kịch bản thí nghiệm, đích đã có P101,P102, receipt trang đầu và next_offset=2; phục hồi cần xác minh nguồn trạng thái có thẩm quyền.
3. Không. Kết quả transform chỉ ở bộ nhớ và chưa có commit. Attempt mới phải đọc/tính lại hoặc dùng artifact bền vững được xác minh, rồi commit đúng trang.
4. Candidate có đủ bốn giao dịch và đã đạt validation; serving vẫn previous. Điều này đúng vì chưa có thao tác publish. Candidate phải bất biến hoặc được kiểm tra lại nếu có thay đổi.
5. Vi phạm I2 hoặc I6 nếu tạo bản sao, và có thể vi phạm tổng I3. Kết quả publish đã đúng cần được xác minh và kết thúc idempotent, không dùng append mới để chữa việc thiếu ACK.

### Bài 6–10: hợp đồng và tính hợp lệ của thí nghiệm

6. Từ chối vì cùng idempotency key nhưng payload khác. Giữ bằng chứng và điều tra; không tạo key khác chỉ để ghi được payload mâu thuẫn.
7. Manifest yêu cầu bốn record và toàn bộ kết quả nguồn. Hai record không đạt độ đầy đủ; candidate không được publish dù các response đã nhận có mã thành công.
8. Count và tổng toàn cục không phát hiện. So sánh amount theo payment_id, multiset đầy đủ hoặc một digest nội dung được thiết kế đúng có thể báo khác; so sánh trực tiếp oracle xác định hai khóa sai.
9. Ba activation được tiêu thụ, còn bảy trong kế hoạch lỗi. Pipeline kết thúc theo giới hạn, head vẫn previous, không publish và offset=0 nếu cả ba lỗi đều trước đọc trang đầu.
10. Không. Thí nghiệm chưa đi qua lỗi cần chứng minh; kết quả là chưa được thực thi đúng mục tiêu hoặc không đủ kết luận, theo quy ước báo cáo.

### Bài 11–15: ngân sách và đồng thời

11. 3×3×3=27 lời gọi tầng cuối, nếu mỗi attempt tầng trên thực sự chạy hết các attempt tầng dưới như giả định.
12. 3×5+2+4=21 giây, chưa tính chi phí khác. Mỗi deadline 5 giây phải bao trùm các giai đoạn cần giới hạn; nếu DNS/TLS hoặc chờ pool nằm ngoài nó thì chưa có trần tổng 21 giây.
13. Worker A có thể vẫn giữ kết nối và tiếp tục dù lease đã hết. Đích phải kiểm tra fencing token/epoch hiện hành hoặc cơ chế tương đương. Assertion: mọi ghi hoặc publish với token của A bị từ chối sau khi B đã tiếp quản; serving head không lùi về revision của A.
14. Backlog=60.000, tốc độ rút=500 record/giây, thời gian=120 giây. Không áp kết quả nếu tốc độ thay đổi hoặc đích không duy trì được năng lực.
15. Một thiết kế đủ cần gắn thao tác với key ổn định, chứng minh đích đã commit trước khi mất phản hồi, đọc lại trạng thái sau reconnect, kiểm tra dữ liệu và phục vụ, rồi khôi phục fault control. Mock trong tiến trình chưa chứng minh packet loss, transaction thật hoặc độ bền qua process crash.

## 26. Mẫu thiết kế kiểm thử cho một pipeline cụ thể

Trước khi hiện thực, có thể điền mẫu sau:

~~~text
Đơn vị xử lý:
  Snapshot, cửa sổ hoặc micro-batch nào?
  Run, attempt, operation và revision được nhận diện ra sao?

Ranh giới side effect:
  Khi nào dữ liệu bền vững?
  Receipt và checkpoint nằm trong transaction nào?
  Serving được chuyển bằng cơ chế gì?

Lỗi cần thử:
  Nguồn, đích, task hay kết nối?
  Lỗi trước áp dụng, sau áp dụng hay kết quả chưa rõ?
  Lỗi kéo dài bao lâu và kích hoạt bao nhiêu lần?

Oracle:
  Khóa, multiplicity, giá trị từng record và tổng kỳ vọng là gì?
  Trạng thái trung gian nào được phép?
  Consumer phải luôn thấy dữ liệu nào?

Phục hồi:
  Lấy trạng thái có thẩm quyền ở đâu?
  Replay có an toàn không?
  Cùng key khác payload được xử lý thế nào?
  Worker cũ bị chặn ra sao?

Ngân sách:
  Mỗi attempt, mỗi thao tác và toàn pipeline có deadline gì?
  Ai chịu trách nhiệm retry?
  Hết ngân sách thì trạng thái nào?

Bằng chứng:
  Làm sao biết lỗi đã kích hoạt đúng?
  Log, receipt, commit identifier và manifest được liên kết thế nào?
  Observer có còn hoạt động khi dependency hỏng không?

Hoàn tất:
  Dữ liệu sau phục hồi đạt kiểm tra nào?
  Cấu hình lỗi được gỡ và xác minh ra sao?
  Giới hạn bằng chứng của test là gì?
~~~

Mẫu giúp chuyển một yêu cầu chung như “pipeline cần chịu được mất mạng” thành một thí nghiệm có thể đánh giá. Sau mỗi lỗi thực tế mới, có thể bổ sung một kịch bản hồi quy xác định cho ranh giới đã gây sự cố.

## 27. Ghi nhớ và tài liệu tham khảo

Một kiểm thử lỗi có giá trị cần **điểm chèn lỗi rõ, oracle dữ liệu, quan sát trạng thái bền vững và tiêu chí phục hồi**. Task chuyển sang FAILED hay SUCCESS chỉ là một phần bằng chứng.

Trong fixture, phản hồi mất sau commit trang đầu không làm trang đầu chưa từng tồn tại. Dữ liệu, receipt và next_offset đã tiến cùng nhau; attempt sau đọc trạng thái có thẩm quyền rồi tiếp tục. Candidate chỉ được đưa vào serving khi toàn bộ bốn giao dịch và các kiểm tra bắt buộc đã đạt.

Các tài liệu kỹ thuật tham khảo:

- [Airflow 2.10.5 — Best Practices](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html): thiết kế task có thể chạy lại với kết quả ổn định.
- [Spark 3.5.8 — Structured Streaming Programming Guide](https://spark.apache.org/docs/3.5.8/structured-streaming-programming-guide.html): checkpoint, phục hồi và giới hạn của foreachBatch.
- [PostgreSQL 16 — COMMIT](https://www.postgresql.org/docs/16/sql-commit.html): ranh giới hoàn tất transaction.
- [AWS Builders’ Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): quan hệ giữa thời gian chờ, thử lại, side effect và tải.

Các run_id, manifest, chính sách retry và state machine trong bài là thiết kế của tình huống học tập. Khi áp dụng vào hệ thật, cần dùng bảo đảm của connector, nguồn, đích và cơ chế phát hành cụ thể. Kết quả mô phỏng chỉ chứng minh những điều kiện đã được thử và có bằng chứng.
