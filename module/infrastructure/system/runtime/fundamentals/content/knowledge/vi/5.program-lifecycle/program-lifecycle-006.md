# Vòng xử lý chính và các điều kiện duy trì chương trình

Một chương trình có thể khởi động thành công nhưng chỉ thực hiện được công việc khi nó tiếp tục nhận đầu vào, xử lý trạng thái, quản lý tài nguyên và biết khi nào cần chờ hoặc kết thúc. Phần tổ chức các hoạt động lặp lại đó thường được gọi là **vòng xử lý chính** (*main loop*). Trong phần mềm hướng sự kiện, nó có thể xuất hiện dưới dạng **event loop**, vòng lấy công việc từ hàng đợi hoặc cơ chế điều phối của một runtime.

Để hiểu vòng xử lý chính, cần trả lời hai câu hỏi: **mỗi lượt chương trình làm gì?** và **điều kiện nào cho phép chương trình tiếp tục hoạt động một cách đúng đắn?** Bài học thuộc chương **Vòng đời chương trình** của **RUNTIME_FUNDAMENTALS**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình.

## 1. Vòng xử lý chính là gì?

**Vòng xử lý chính** là cơ chế tổ chức việc lặp lại các bước điều phối và xử lý trong thời gian chương trình còn phải phục vụ công việc. Một lượt có thể gồm:

1. Kiểm tra trạng thái điều khiển: có yêu cầu dừng, hủy hoặc thay đổi chế độ không?
2. Nhận một sự kiện, yêu cầu, tác vụ hoặc phần dữ liệu cần xử lý.
3. Kiểm tra đầu vào và điều kiện thực hiện.
4. Thực hiện công việc và cập nhật trạng thái.
5. Ghi nhận kết quả, giải phóng tài nguyên tạm và phát tín hiệu cho các thành phần liên quan.
6. Quyết định tiếp tục xử lý, chờ thêm công việc, chuyển sang giai đoạn khác hoặc kết thúc.

Trong chương trình đơn giản, vòng này có thể là một vòng lặp rõ ràng trong mã. Trong phần mềm phức tạp, runtime, thư viện hoặc chương trình chủ có thể điều phối nó bằng bộ lập lịch, callback, hàng đợi sự kiện, bộ xử lý I/O hoặc nhiều luồng thực thi. Vì vậy, **vòng xử lý chính là vai trò điều phối trong vòng đời**, không nhất thiết là một câu lệnh lặp duy nhất.

Ví dụ khái quát:

```text
Khởi tạo chương trình
    |
    v
Trong khi chưa có điều kiện kết thúc:
    kiểm tra yêu cầu điều khiển
    nhận công việc hoặc chờ sự kiện
    kiểm tra công việc
    xử lý và cập nhật trạng thái
    công bố kết quả / giải phóng tài nguyên tạm
Kết thúc có kiểm soát
```

Vòng xử lý chính không tự tạo ra mục tiêu nghiệp vụ. Nó duy trì nhịp điều phối để logic của chương trình có cơ hội thực hiện công việc khi điều kiện phù hợp.

## 2. Vòng xử lý chính nằm ở đâu trong vòng đời chương trình?

Một vòng đời điển hình có thể chia thành các giai đoạn:

| Giai đoạn | Hoạt động chính | Điều kiện chuyển tiếp thường gặp |
| --- | --- | --- |
| **Tạo và nạp** | Hệ thống tạo ngữ cảnh thực thi, nạp mã và thành phần cần thiết | Có thể bắt đầu khởi tạo |
| **Khởi tạo** | Đọc cấu hình, tạo cấu trúc dữ liệu, mở tài nguyên, kết nối phụ thuộc | Thành phần bắt buộc sẵn sàng |
| **Sẵn sàng** | Công bố khả năng nhận công việc | Được bộ điều phối hoặc người dùng cho phép hoạt động |
| **Hoạt động** | Lặp nhận việc, xử lý, chờ, cập nhật trạng thái | Có yêu cầu dừng, hoàn thành, lỗi nghiêm trọng hoặc điều kiện chuyển chế độ |
| **Ngừng nhận việc / draining** | Không nhận thêm công việc mới; hoàn tất hoặc hủy công việc đang xử lý theo chính sách | Công việc đang chạy đã kết thúc hoặc hết thời hạn |
| **Dọn dẹp và kết thúc** | Đóng tài nguyên, lưu trạng thái cần thiết, báo kết quả cuối | Tài nguyên thuộc chương trình đã được xử lý |

Đây là mô hình tổng quát. Chương trình chạy một lần rồi thoát có thể không có giai đoạn “sẵn sàng” kéo dài. Một dịch vụ nền có thể ở trạng thái hoạt động nhiều ngày. Một tác vụ định kỳ có thể kết thúc sau mỗi lần chạy và được bộ lập lịch bên ngoài khởi động lại ở chu kỳ kế tiếp.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Initializing
    Initializing --> Ready: Thành phần bắt buộc sẵn sàng
    Initializing --> Stopping: Khởi tạo thất bại
    Ready --> Running: Bắt đầu nhận công việc
    Running --> Running: Nhận và xử lý lượt tiếp theo
    Running --> Draining: Yêu cầu dừng / hoàn tất
    Draining --> Stopping: Hoàn tất hoặc hết hạn xử lý
    Stopping --> Terminated: Dọn dẹp xong
    Terminated --> [*]
```

Không phải mọi chương trình đều biểu diễn đầy đủ các trạng thái trên. Điểm quan trọng là phân biệt **đang khởi tạo**, **đủ điều kiện phục vụ**, **đang xử lý**, **đang dừng** và **đã kết thúc**. Chúng giúp tránh coi mọi trạng thái “tiến trình còn tồn tại” là “chương trình đang hoạt động bình thường”.

## 3. Một lượt xử lý cần giữ những điều kiện nào?

### 3.1. Có công việc hoặc có điều kiện chờ hợp lệ

Vòng lặp cần biết khi nào có việc để làm và khi nào nên chờ. Công việc có thể đến từ:

- Người dùng hoặc thiết bị gửi yêu cầu.
- Dữ liệu đọc được từ tệp, mạng hoặc luồng đầu vào.
- Hàng đợi công việc nội bộ hoặc hàng đợi thông điệp.
- Bộ định thời phát sinh tác vụ theo thời gian.
- Một thành phần khác thông báo trạng thái đã thay đổi.

Nếu không có công việc, chương trình có thể:

- Chờ một sự kiện hoặc thông báo từ hệ điều hành/runtime.
- Ngủ trong một khoảng thời gian rồi kiểm tra lại.
- Chờ đến thời điểm chạy định kỳ tiếp theo.
- Kết thúc nếu đây là chương trình xử lý hữu hạn và đã hết đầu vào.

**Không có việc để xử lý không đồng nghĩa chương trình bị lỗi.** Một dịch vụ đang chờ yêu cầu có thể hoàn toàn khỏe mạnh. Vấn đề nằm ở việc chờ có đúng cơ chế hay không: chờ vô thời hạn khi cần phản hồi dừng, hoặc kiểm tra quá thường xuyên gây tốn CPU, đều có thể là lỗi thiết kế.

### 3.2. Trạng thái nhất quán

Mỗi lượt xử lý có thể đọc hoặc thay đổi trạng thái trong bộ nhớ, cơ sở dữ liệu, tệp hay dịch vụ bên ngoài. Chương trình cần xác định:

- Trạng thái nào là nguồn dữ liệu có thẩm quyền.
- Khi nào một thay đổi được coi là đã hoàn tất.
- Điều gì xảy ra nếu lỗi xuất hiện giữa chừng.
- Một công việc có thể được thử lại hay không, và thử lại có gây tác dụng phụ lặp không.
- Những phần trạng thái nào phải được bảo vệ khi nhiều tác vụ cùng truy cập.

Ví dụ, khi xử lý đơn hàng, việc trừ tồn kho và ghi đơn hàng phải theo một quy tắc nhất quán. Nếu vòng xử lý đánh dấu yêu cầu “hoàn thành” trước khi lưu dữ liệu thành công, chương trình có thể báo kết quả sai. Cần xác định ranh giới commit, cơ chế bù trừ hoặc cách khôi phục tùy hệ thống lưu trữ.

### 3.3. Có đủ tài nguyên và quyền truy cập

Một lượt xử lý chỉ có thể tiến triển nếu môi trường thực thi đáp ứng yêu cầu. Các điều kiện có thể gồm:

- Bộ nhớ còn trong giới hạn; hàng đợi và vùng đệm không tăng vô hạn.
- CPU có thời gian thực thi; tác vụ không bị bỏ đói kéo dài.
- Tệp, socket, thiết bị và handle cần thiết có thể truy cập.
- Quyền người dùng và chính sách bảo vệ cho phép thao tác.
- Các dịch vụ phụ thuộc có thể đáp ứng hoặc có phương án xử lý khi tạm thời không sẵn sàng.
- Thời hạn, tốc độ xử lý và dung lượng hàng đợi phù hợp với tải thực tế.

Không phải mọi điều kiện đều phải luôn đúng. Một kết nối mạng có thể tạm thời mất, miễn chương trình có cách chờ, thử lại hoặc báo lỗi đúng hợp đồng. Điều quan trọng là phân biệt **điều kiện bắt buộc để tiếp tục**, **điều kiện có thể phục hồi** và **điều kiện khiến chương trình phải dừng**.

### 3.4. Có đường tiến triển và điểm kết thúc

Một chương trình sống lâu cần có cơ chế cho công việc tiến triển và cho phép kết thúc khi cần. Nếu mỗi lượt lặp lại mà không xử lý được gì, không chờ đúng cách và không thay đổi trạng thái, chương trình có thể đang **bận vô ích** hoặc mắc kẹt.

Vòng xử lý nên có:

- Quy tắc xác định một lượt đã hoàn tất hay cần tiếp tục.
- Giới hạn thời gian hoặc số lần thử lại cho thao tác có thể thất bại.
- Cơ chế hủy hoặc dừng tác vụ không còn cần thiết.
- Điểm kiểm tra yêu cầu dừng tại những nơi chương trình có thể phản hồi an toàn.
- Quy trình giải phóng tài nguyên khi một nhánh thành công, thất bại hoặc bị hủy.

## 4. Các kiểu tổ chức vòng xử lý thường gặp

### 4.1. Polling — kiểm tra định kỳ

Vòng lặp chủ động kiểm tra trạng thái đầu vào theo từng lượt:

```text
lặp:
    kiểm tra cảm biến hoặc nguồn dữ liệu
    nếu có dữ liệu:
        xử lý dữ liệu
    nếu chưa có:
        chờ một khoảng ngắn hoặc làm công việc khác
```

Polling đơn giản và có thể phù hợp khi việc kiểm tra rẻ, chu kỳ rõ ràng hoặc phần cứng không có cơ chế thông báo phù hợp. Nhưng polling quá dày có thể tiêu thụ CPU và điện năng; polling quá thưa làm tăng độ trễ phát hiện sự kiện.

### 4.2. Blocking wait — chờ đến khi có việc

Thay vì liên tục hỏi “đã có dữ liệu chưa?”, chương trình gọi cơ chế chờ. Hệ điều hành/runtime có thể đưa luồng vào trạng thái chờ và đánh thức nó khi có sự kiện hoặc khi hết timeout.

Mô hình này giảm việc tiêu tốn CPU trong lúc rỗi. Tuy nhiên, cần có timeout hoặc một cơ chế đánh thức riêng nếu chương trình phải phản hồi yêu cầu dừng, cập nhật cấu hình hoặc kiểm tra sức khỏe.

### 4.3. Event loop — vòng lặp sự kiện

**Event loop** lấy sự kiện từ một nguồn hoặc hàng đợi, phân phối tới bộ xử lý tương ứng rồi tiếp tục lấy sự kiện khác. Một lượt có thể rất ngắn; tác vụ dài thường được chia nhỏ hoặc chuyển cho worker khác để event loop vẫn xử lý được sự kiện tiếp theo.

```mermaid
flowchart TD
    A["Khởi tạo event loop"] --> B["Chờ / lấy sự kiện"]
    B --> C{"Có yêu cầu dừng?"}
    C -->|Có| G["Ngừng nhận sự kiện mới"]
    C -->|Không| D["Phân loại sự kiện"]
    D --> E["Gọi bộ xử lý phù hợp"]
    E --> F["Cập nhật trạng thái và phát kết quả"]
    F --> B
    G --> H["Xử lý sự kiện còn tồn / hủy theo chính sách"]
    H --> I["Dọn dẹp và kết thúc"]
```

Event loop không có nghĩa chỉ có một luồng trong toàn bộ phần mềm. Một ứng dụng có thể có một event loop điều phối I/O, nhiều worker thực hiện tác vụ tính toán và các tiến trình phụ trợ. Cũng không phải mọi callback đều tự chạy song song: thứ tự thực thi tùy runtime và cơ chế điều phối.

### 4.4. Worker loop — vòng lấy việc từ hàng đợi

Một worker thường lấy một công việc, thực hiện, ghi nhận kết quả rồi quay lại hàng đợi. Nhiều worker có thể cùng lấy việc để tăng thông lượng. Cần kiểm soát số worker, kích thước hàng đợi và quyền sở hữu công việc để tránh quá tải hoặc xử lý trùng.

### 4.5. Batch loop — vòng xử lý tập dữ liệu hữu hạn

Chương trình có thể đọc từng bản ghi hoặc từng nhóm dữ liệu, xử lý cho tới khi hết đầu vào. Điều kiện kết thúc tự nhiên là EOF, hết trang dữ liệu hoặc hết danh sách công việc. Cần phân biệt “hết dữ liệu” với “nguồn dữ liệu tạm thời chưa có dữ liệu mới”; hai trường hợp có thể đòi hỏi hành vi khác nhau.

### 4.6. Control loop — vòng điều khiển theo chu kỳ

Trong hệ thống điều khiển, mỗi lượt lấy trạng thái hiện tại, so sánh với mục tiêu, tính hành động và gửi lệnh điều chỉnh. Tính đúng đắn có thể phụ thuộc thời hạn và chu kỳ, không chỉ kết quả cuối. Nếu một lượt mất quá lâu, hệ thống có thể bỏ lỡ thời điểm điều khiển dù chương trình vẫn còn chạy.

## 5. Điều gì giữ cho chương trình tiếp tục hoạt động?

Có thể nhóm các điều kiện duy trì thành năm lớp:

| Lớp điều kiện | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Thực thi** | Có thành phần nào tiếp tục được lập lịch và thực hiện không? | Tiến trình/luồng còn tồn tại, worker không bị treo |
| **Đầu vào và điều phối** | Chương trình có nhận hoặc chờ công việc đúng cách không? | Socket, hàng đợi, timer, sự kiện thiết bị |
| **Trạng thái và dữ liệu** | Các thay đổi có nhất quán và có thể phục hồi không? | Commit, checkpoint, lưu trạng thái, chống xử lý trùng |
| **Tài nguyên và quyền** | Có đủ tài nguyên và được phép thực hiện không? | Bộ nhớ, file handle, kết nối, quota, quyền truy cập |
| **Vận hành và kiểm soát** | Có phát hiện lỗi, quá tải, dừng và khởi động lại không? | Timeout, log, health check, supervisor, shutdown |

### 5.1. Tiến trình còn sống không có nghĩa chương trình còn tiến triển

Một tiến trình có thể vẫn tồn tại nhưng:

- Bị kẹt trong vòng lặp không tạo kết quả (*livelock*).
- Chờ khóa mà không thể được cấp (*deadlock*).
- Liên tục ưu tiên công việc mới khiến một công việc cũ không được phục vụ (*starvation*).
- Chờ phụ thuộc bên ngoài vô thời hạn.
- Nhận việc nhanh hơn tốc độ xử lý, làm hàng đợi tăng không giới hạn.

Vì vậy cần phân biệt:

- **Liveness của tiến trình:** thực thể thực thi chưa kết thúc.
- **Liveness của chức năng:** hệ thống vẫn có khả năng đáp ứng công việc hợp lệ.
- **Progress:** công việc đang tiến gần tới trạng thái hoàn thành.
- **Readiness:** chương trình hiện có đủ điều kiện nhận loại công việc mà nó tuyên bố có thể phục vụ.

Một kiểm tra “process còn tồn tại” chỉ phản ánh một phần nhỏ của sức khỏe ứng dụng.

### 5.2. Không để vòng lặp bận vô ích

Vòng lặp như sau có thể chiếm CPU liên tục nếu điều kiện không đổi:

```text
lặp mãi:
    nếu chưa có sự kiện:
        kiểm tra lại ngay
```

Đây là **busy waiting**. Trong một số trường hợp rất đặc biệt, chờ bận có thể được cân nhắc để giảm độ trễ; nhưng cần đo đạc và kiểm soát. Với phần lớn ứng dụng, nên dùng chờ sự kiện, sleep có giới hạn, hoặc cơ chế chờ phù hợp do hệ điều hành/runtime cung cấp.

Nếu dùng polling, có thể điều chỉnh chu kỳ hoặc backoff khi lỗi lặp lại. Backoff cần có giới hạn và có thể thêm jitter để nhiều thành phần không cùng thử lại đồng loạt. Việc chờ phải vẫn phản hồi được lệnh dừng hoặc tín hiệu điều khiển quan trọng.

### 5.3. Kiểm soát hàng đợi và áp lực ngược

Nếu tốc độ nhận việc `λ` lớn hơn tốc độ xử lý trung bình `μ` trong thời gian dài, số việc chờ có xu hướng tăng. Hàng đợi không giới hạn có thể khiến bộ nhớ cạn dù mỗi công việc riêng lẻ đều hợp lệ.

Các cơ chế thường dùng:

- Giới hạn kích thước hàng đợi hoặc số công việc đang chạy.
- Từ chối, trì hoãn hoặc giảm tốc độ nhận việc khi quá tải.
- Áp dụng **backpressure** để truyền tín hiệu quá tải về phía gửi.
- Ưu tiên, phân loại hoặc loại bỏ công việc theo chính sách đã công bố.
- Theo dõi tuổi của công việc chờ, không chỉ số lượng công việc.

Không phải mọi hệ thống đều có thể từ chối đầu vào. Ví dụ, thiết bị ghi dữ liệu liên tục có thể cần bộ nhớ đệm hoặc lưu trữ trung gian. Khi đó phải xác định giới hạn dung lượng và hành vi khi giới hạn đạt tới.

## 6. Yêu cầu dừng, hủy và kết thúc có kiểm soát

Một chương trình hoạt động lâu dài không thể chỉ có đường “chạy mãi”. Nó cần một cơ chế kết thúc:

1. Nhận yêu cầu dừng từ người dùng, hệ điều hành, supervisor hoặc một thành phần quản lý.
2. Chuyển trạng thái sang **ngừng nhận công việc mới**.
3. Quyết định với công việc đang chạy: chờ hoàn tất, hủy an toàn hoặc lưu trạng thái để tiếp tục sau.
4. Đóng kết nối, tệp, handle, timer và tài nguyên thuộc chương trình.
5. Ghi lại trạng thái cuối hoặc checkpoint nếu cần.
6. Trả mã/kết quả kết thúc và thông báo cho thành phần quản lý.

Đây thường được gọi là **graceful shutdown**. Nếu quá trình dừng bị giới hạn bởi deadline, chương trình cần có hành vi khi hết thời hạn: hủy phần còn lại, ghi nhận công việc chưa xong hoặc để supervisor thực hiện biện pháp mạnh hơn.

**Cancellation** cũng cần được thiết kế xuyên suốt. Hủy một yêu cầu không nhất thiết đồng nghĩa kết thúc toàn bộ tiến trình. Một worker có thể bỏ một tác vụ nhưng quay lại hàng đợi; một dịch vụ có thể hủy các yêu cầu đang chờ nhưng tiếp tục phục vụ yêu cầu mới nếu chính sách cho phép.

Ví dụ pseudo-code tổng quát:

```text
khởi tạo tài nguyên bắt buộc
trạng thái = READY

trong khi trạng thái == RUNNING:
    nếu có yêu cầu dừng:
        trạng thái = DRAINING
        dừng nhận việc mới
        thoát vòng xử lý

    công việc = chờ_lấy_việc(timeout)

    nếu timeout:
        kiểm tra timer và yêu cầu điều khiển
        tiếp tục

    nếu công việc không hợp lệ:
        ghi nhận lỗi và xử lý theo chính sách
        tiếp tục

    thử:
        kết_quả = xử_lý(công_việc)
        công_bố(kết_quả)
    nếu lỗi có thể phục hồi:
        ghi nhận và thử lại có giới hạn / đưa vào hàng lỗi
    nếu lỗi nghiêm trọng:
        trạng thái = DRAINING

hoàn tất hoặc hủy công việc đang chạy theo deadline
đóng tài nguyên
lưu trạng thái cuối nếu cần
trạng thái = TERMINATED
```

Đây là mã giả mô tả ý tưởng. Trong hệ thống thật, việc bắt lỗi, hủy tác vụ, xử lý nhiều luồng và bảo đảm dữ liệu cần được triển khai theo hợp đồng cụ thể. Không nên bắt mọi lỗi rồi bỏ qua, vì như vậy có thể che giấu trạng thái hỏng.

## 7. Ví dụ xuyên suốt: dịch vụ tiếp nhận và xử lý đơn hàng

Giả sử một phần mềm có dịch vụ tiếp nhận đơn hàng. Dịch vụ cần chạy liên tục, nhận yêu cầu qua mạng, kiểm tra dữ liệu, lưu đơn và trả kết quả.

### 7.1. Khởi động và đi vào vòng xử lý

- Hệ thống tạo tiến trình hoặc ngữ cảnh thực thi.
- Chương trình đọc cấu hình, xác định địa chỉ/cổng lắng nghe và kết nối tới dịch vụ lưu trữ.
- Chương trình kiểm tra các thành phần bắt buộc.
- Khi sẵn sàng, nó đăng ký khả năng phục vụ với bộ điều phối hoặc mở cổng nhận yêu cầu.
- Vòng xử lý bắt đầu chờ sự kiện mạng hoặc công việc từ hàng đợi.

Nếu cơ sở dữ liệu bắt buộc chưa sẵn sàng, chương trình cần quyết định có thử lại có giới hạn, ở trạng thái chưa sẵn sàng hay kết thúc để supervisor khởi động lại. Không nên báo “ready” khi chưa đáp ứng điều kiện tối thiểu để xử lý đơn.

### 7.2. Một lượt xử lý đơn

| Bước | Hoạt động | Điều kiện cần giữ |
| --- | --- | --- |
| 1. Nhận | Nhận yêu cầu từ mạng hoặc hàng đợi | Đầu vào đầy đủ, giới hạn kích thước và thời gian chờ |
| 2. Xác thực | Kiểm tra danh tính, quyền và dữ liệu | Không tin cậy đầu vào; từ chối dữ liệu không hợp lệ |
| 3. Kiểm tra nghiệp vụ | Kiểm tra tồn kho, giá và điều kiện đơn | Dữ liệu phụ thuộc đủ mới và có cách xử lý lỗi |
| 4. Ghi nhận | Lưu đơn và cập nhật trạng thái liên quan | Ranh giới commit, tính nhất quán, chống xử lý trùng |
| 5. Phản hồi | Trả kết quả cho bên gửi | Phân biệt kết quả đã commit với kết nối bị ngắt |
| 6. Hoàn tất | Ghi log/metric và giải phóng tài nguyên tạm | Không giữ handle, buffer hoặc khóa quá lâu |

Sau lượt này, vòng xử lý quay lại chờ công việc mới. Nếu không có đơn, dịch vụ vẫn có thể ở trạng thái hoạt động bình thường.

### 7.3. Khi hệ thống gặp vấn đề

- **Cơ sở dữ liệu chậm:** nếu mỗi worker giữ kết nối và bộ nhớ trong lúc chờ quá lâu, số worker đang bận có thể tăng. Cần timeout, giới hạn đồng thời và chính sách thử lại có backoff.
- **Đơn đến nhanh hơn khả năng xử lý:** hàng đợi tăng. Cần giới hạn dung lượng, backpressure hoặc từ chối có kiểm soát.
- **Một yêu cầu bị gửi lại:** cần mã định danh hoặc cơ chế idempotency phù hợp để tránh tạo hai đơn.
- **Có yêu cầu dừng:** ngừng nhận đơn mới, hoàn tất hoặc hủy công việc đang chạy theo deadline rồi giải phóng kết nối.
- **Tiến trình còn sống nhưng không trả lời:** kiểm tra deadlock, worker cạn, hàng đợi, phụ thuộc và khả năng lập lịch; chỉ nhìn PID không đủ.

### 7.4. Sơ đồ hoạt động

```mermaid
flowchart TD
    A["Khởi tạo cấu hình và tài nguyên"] --> B{"Điều kiện bắt buộc sẵn sàng?"}
    B -->|Không| C["Báo chưa sẵn sàng / thử lại có giới hạn"]
    C --> B
    B -->|Có| D["Đăng ký sẵn sàng"]
    D --> E["Chờ yêu cầu / sự kiện"]
    E --> F{"Có yêu cầu dừng?"}
    F -->|Có| G["Ngừng nhận việc mới"]
    F -->|Không| H["Kiểm tra và xử lý đơn"]
    H --> I["Commit / phản hồi / giải phóng tài nguyên"]
    I --> E
    G --> J["Drain hoặc hủy công việc đang chạy"]
    J --> K["Đóng tài nguyên và kết thúc"]
```

## 8. Giám sát: biết chương trình đang sống, sẵn sàng hay tiến triển

Để duy trì một chương trình, cần quan sát nhiều tín hiệu:

| Tín hiệu | Nó trả lời điều gì? | Ví dụ |
| --- | --- | --- |
| **Liveness check** | Chương trình có còn khả năng tiếp tục chạy hay cần khởi động lại? | Vòng điều phối còn phản hồi; tiến trình không ở trạng thái treo |
| **Readiness check** | Hiện có thể nhận loại công việc nào? | Cấu hình hợp lệ, phụ thuộc bắt buộc sẵn sàng, còn khả năng nhận tải |
| **Progress metric** | Công việc có thực sự được hoàn thành theo thời gian? | Số yêu cầu hoàn tất, tuổi công việc lâu nhất, thời điểm checkpoint |
| **Resource metric** | Chương trình có sắp vượt giới hạn? | Bộ nhớ, CPU, số handle, số kết nối, kích thước hàng đợi |
| **Error signal** | Lỗi có tăng hoặc lặp theo mẫu nào? | Tỷ lệ timeout, lỗi phụ thuộc, số lần thử lại, công việc vào hàng lỗi |

**Liveness và readiness không giống nhau.** Một dịch vụ có thể sống nhưng chưa sẵn sàng vì đang khởi tạo hoặc đang drain. Một dịch vụ có thể sẵn sàng nhận công việc nhưng một loại phụ thuộc tùy chọn lại đang lỗi. Cần định nghĩa rõ điều kiện của từng kiểm tra để bộ điều phối không khởi động lại liên tục một ứng dụng chỉ đang bận xử lý.

Một số chỉ số có ích cho vòng xử lý:

- Số lượt lặp hoặc sự kiện được nhận trong một khoảng thời gian.
- Số công việc hoàn thành, thất bại, thử lại và bị hủy.
- Thời gian chờ trong hàng đợi và thời gian xử lý.
- Thời gian từ lần tiến triển cuối cùng.
- Số worker bận/rỗi, dung lượng hàng đợi và số tác vụ quá hạn.
- Thời gian shutdown và số công việc còn lại khi hết deadline.

Log nên ghi đủ ngữ cảnh để nối các bước của cùng một công việc, nhưng tránh ghi dữ liệu nhạy cảm hoặc toàn bộ nội dung đầu vào không cần thiết.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao xảy ra | Hướng xử lý |
| --- | --- | --- |
| **Vòng lặp bận** | Kiểm tra lại liên tục khi chưa có việc | Chờ sự kiện, sleep/backoff hoặc dùng cơ chế lập lịch |
| **Deadlock** | Các tác vụ chờ lẫn nhau hoặc giữ khóa sai thứ tự | Quy định thứ tự khóa, timeout phù hợp, giảm vùng giữ khóa |
| **Livelock** | Các tác vụ liên tục phản ứng nhưng không hoàn thành việc | Giới hạn thử lại, thêm backoff/jitter, kiểm tra điều kiện tiến triển |
| **Starvation** | Một nhóm công việc luôn bị ưu tiên thấp | Công bằng hàng đợi, aging hoặc phân bổ tài nguyên |
| **Queue growth** | Nhận việc nhanh hơn xử lý, không có giới hạn | Backpressure, giới hạn đồng thời và chính sách quá tải |
| **Retry storm** | Nhiều thành phần thử lại đồng loạt khi phụ thuộc lỗi | Backoff có jitter, giới hạn retry và circuit breaker khi phù hợp |
| **Resource leak** | Tài nguyên không được giải phóng ở nhánh lỗi/hủy | Quản lý vòng đời thống nhất, cleanup theo mọi đường ra |
| **Shutdown không hoàn tất** | Tác vụ chờ vô hạn hoặc không kiểm tra hủy | Deadline, timeout và quy trình drain rõ ràng |
| **Báo ready quá sớm** | Chỉ kiểm tra tiến trình hoặc cổng mở mà bỏ qua phụ thuộc bắt buộc | Định nghĩa readiness theo khả năng phục vụ thực tế |

Không phải mọi lỗi đều nên được giải quyết bằng cách khởi động lại tiến trình. Restart có thể phục hồi một số trạng thái tạm thời, nhưng nếu nguyên nhân là cấu hình sai, dữ liệu lỗi hoặc phụ thuộc không sẵn sàng thì restart liên tục có thể làm vấn đề nặng hơn. Cần ghi nhận nguyên nhân và quyết định phục hồi theo loại lỗi.

## 10. Những khác biệt theo loại chương trình

| Loại chương trình | Vòng xử lý thường gặp | Điều kiện duy trì đặc trưng |
| --- | --- | --- |
| **Chương trình dòng lệnh hữu hạn** | Đọc đầu vào, xử lý, ghi kết quả rồi thoát | Đầu vào hợp lệ, đủ tài nguyên, kết thúc khi hết dữ liệu |
| **Dịch vụ máy chủ** | Chờ kết nối/sự kiện, xử lý yêu cầu, phản hồi | Sẵn sàng, giới hạn tải, phụ thuộc, khả năng drain |
| **Worker nền** | Lấy việc từ hàng đợi, xử lý, xác nhận kết quả | Quyền sở hữu tác vụ, retry, chống xử lý trùng |
| **Ứng dụng giao diện** | Nhận sự kiện người dùng, cập nhật trạng thái và hiển thị | Vòng giao diện phản hồi kịp thời, không bị tác vụ dài chặn |
| **Bộ điều khiển thiết bị** | Đọc tín hiệu, tính hành động, cập nhật đầu ra theo chu kỳ | Deadline, tính xác định thời gian, an toàn khi mất tín hiệu |
| **Tác vụ định kỳ** | Chờ thời điểm, thực hiện một lượt, ghi nhận kết quả | Chính sách khi trễ lịch, chạy trùng, bỏ lỡ hoặc thất bại |

Trên hệ thống nhúng hoặc bare metal, vòng xử lý có thể chạy trong vòng lặp firmware, được ngắt phần cứng đánh thức hoặc do RTOS lập lịch. Không cần có tiến trình hệ điều hành kiểu máy chủ để tồn tại khái niệm vòng xử lý và điều kiện duy trì chương trình.

## 11. Tự kiểm tra

**Câu 1.** Một dịch vụ không nhận yêu cầu trong 10 phút nhưng đang chờ socket bằng cơ chế blocking. Có thể kết luận vòng xử lý bị treo không?

**Trả lời:** Không. Nếu chờ là hành vi thiết kế và dịch vụ vẫn phản hồi được yêu cầu điều khiển/giám sát cần thiết, nó có thể đang hoạt động bình thường.

**Câu 2.** Tiến trình còn PID nhưng số yêu cầu hoàn thành không tăng, hàng đợi ngày càng lớn. Điều này chứng minh chương trình khỏe mạnh không?

**Trả lời:** Không. Tiến trình còn sống nhưng chức năng không tiến triển hoặc không theo kịp tải. Cần kiểm tra worker, phụ thuộc, deadlock, tài nguyên và backpressure.

**Câu 3.** Tại sao một event loop thường không nên thực hiện trực tiếp một tác vụ CPU kéo dài?

**Trả lời:** Tác vụ dài có thể chặn việc phân phối sự kiện khác, làm tăng độ trễ toàn hệ thống. Nên chia nhỏ công việc hoặc chuyển sang worker phù hợp, đồng thời quản lý trạng thái và kết quả.

**Câu 4.** Khi nhận yêu cầu graceful shutdown, chương trình có phải hủy ngay tất cả công việc đang chạy không?

**Trả lời:** Không. Chính sách có thể cho phép drain và hoàn tất công việc đang xử lý trong một deadline; sau đó mới hủy phần còn lại hoặc kết thúc theo quy định.

**Câu 5.** Hàng đợi tăng liên tục dù không có lỗi xử lý riêng lẻ. Nên xem xét điều kiện nào?

**Trả lời:** So sánh tốc độ nhận và xử lý, giới hạn đồng thời, thời gian chờ, backpressure và dung lượng hàng đợi. Mỗi tác vụ hợp lệ không bảo đảm toàn hệ thống chịu được tổng tải.

**Câu 6.** Một ứng dụng bare metal có vòng lặp đọc cảm biến và điều khiển động cơ. Có cần event loop hoặc tiến trình hệ điều hành để gọi đó là vòng xử lý chính không?

**Trả lời:** Không. Vòng lặp firmware hoặc cơ chế điều khiển theo ngắt/chu kỳ vẫn đảm nhận vai trò điều phối chính.

**Ghi nhớ:** Vòng xử lý chính duy trì nhịp **nhận hoặc chờ công việc → kiểm tra điều kiện → xử lý → cập nhật trạng thái → giải phóng tài nguyên → tiếp tục hoặc kết thúc**. Một chương trình được duy trì tốt cần có đường tiến triển, quản lý tài nguyên và lỗi, giới hạn tải, cơ chế dừng, cùng tín hiệu giám sát phân biệt **còn sống**, **sẵn sàng** và **thực sự hoàn thành công việc**.
