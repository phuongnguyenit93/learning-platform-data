# Lỗi thiết bị, hết thời gian chờ, hủy yêu cầu và khôi phục

Một thao tác vào ra (I/O) thường bắt đầu bằng lời gọi của chương trình, đi qua hệ điều hành và trình điều khiển thiết bị, rồi mới đến bộ điều khiển hoặc phần cứng. Trong suốt quá trình đó, thiết bị có thể bận, phản hồi chậm, mất kết nối, trả dữ liệu không hợp lệ hoặc gặp lỗi vật lý. Chương trình cũng có thể không còn cần kết quả vì người dùng đã hủy thao tác hoặc vì thời hạn xử lý đã hết.

Xử lý đúng các tình huống này đòi hỏi phân biệt ba sự kiện: yêu cầu thất bại, người gọi ngừng chờ và thao tác ở thiết bị thực sự đã dừng. Ba sự kiện đó có thể xảy ra ở những thời điểm khác nhau. Một timeout không tự chứng minh thiết bị đã ngừng làm việc; một yêu cầu hủy không tự hoàn tác dữ liệu đã ghi; và một lần thử lại có thể tạo tác dụng phụ lần thứ hai nếu lần đầu đã hoàn tất nhưng phản hồi bị mất.

## 1. Vòng đời của một yêu cầu I/O

Một yêu cầu I/O điển hình có thể đi qua các thành phần sau:

```mermaid
flowchart TD
    A[Ung dung tao yeu cau] --> B[API / runtime]
    B --> C[Hang doi trong he dieu hanh]
    C --> D[Trinh dieu khien thiet bi]
    D --> E[Bo dieu khien / thiet bi]
    E --> F[Hoan tat hoac bao loi]
    F --> G[Driver va he dieu hanh cap nhat trang thai]
    G --> H[Thong bao cho ung dung]
```

Không phải mọi thiết bị đều dùng cùng một đường đi. Một thao tác đọc tệp có thể được phục vụ một phần từ page cache; thao tác mạng đi qua ngăn xếp giao thức; thiết bị lưu trữ có thể dùng DMA và ngắt; thiết bị USB có thể gửi yêu cầu qua nhiều lớp driver. Sơ đồ mô tả các vai trò khái quát, không phải thứ tự lời gọi bắt buộc của mọi hệ điều hành.

Từ góc nhìn chương trình, yêu cầu có thể được mô hình hóa bằng các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Queued
    Queued --> InFlight
    InFlight --> Completed
    InFlight --> Failed
    Queued --> Cancelled
    InFlight --> CancelRequested
    CancelRequested --> Cancelled
    CancelRequested --> Completed
    CancelRequested --> Failed
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

`CancelRequested` biểu thị người gọi đã yêu cầu hủy, còn `Cancelled` chỉ nên được dùng khi tầng quản lý yêu cầu xác nhận thao tác đã được hủy theo hợp đồng của API. Nếu thao tác hoàn tất đúng lúc yêu cầu hủy đến, kết quả có thể là `Completed`. Hệ thống cần quy định rõ trạng thái cuối cùng nào được trả cho người gọi và cách xử lý dữ liệu đã nhận hoặc tác dụng phụ đã phát sinh.

Một thao tác I/O cũng có thể hoàn tất một phần. Ví dụ, `read` có thể trả về ít byte hơn số byte được yêu cầu; ghi vào socket có thể chỉ chấp nhận một phần bộ đệm. Vì thế, trạng thái yêu cầu nên ghi nhận lượng dữ liệu đã truyền, trạng thái lỗi và việc thao tác có thể tiếp tục hay không. Không nên mặc định rằng một lời gọi trả về nghĩa là toàn bộ dữ liệu đã được truyền.

## 2. Phân loại lỗi thiết bị và lỗi I/O

Phân loại lỗi giúp quyết định nên thử lại, sửa cấu hình, khởi tạo lại thiết bị hay trả lỗi cho ứng dụng. Có thể chia thành các nhóm sau:

| Nhóm lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Lỗi vật lý hoặc phương tiện | Đĩa có sector không đọc được, máy in kẹt giấy, thiết bị quá nhiệt | Báo lỗi rõ ràng; thử thao tác phục hồi phù hợp; thay thiết bị hoặc phương tiện nếu cần |
| Mất kết nối hoặc thiết bị biến mất | Rút USB, mất đường truyền, thiết bị mạng reset | Đánh dấu thiết bị không sẵn sàng; phát hiện kết nối lại và khởi tạo lại tài nguyên |
| Lỗi giao thức hoặc dữ liệu | Gói tin sai định dạng, phản hồi không đúng mã yêu cầu, checksum không hợp lệ | Kiểm tra giao thức, giới hạn số lần thử lại, loại bỏ dữ liệu không hợp lệ |
| Hết tài nguyên | Hết bộ đệm, hàng đợi đầy, hết descriptor hoặc không đủ dung lượng | Giảm tải, giải phóng tài nguyên, áp dụng backpressure hoặc báo lỗi tài nguyên |
| Lỗi quyền và cấu hình | Không có quyền truy cập, sai đường dẫn, sai chế độ thiết bị | Sửa quyền hoặc cấu hình; thường không có ích khi lặp lại nguyên trạng |
| Lỗi phần mềm hoặc driver | Driver treo, trạng thái nội bộ không nhất quán, lỗi tương thích | Thu thập log và phiên bản; có thể cần reset driver, cập nhật hoặc khởi động lại |
| Hủy bởi ứng dụng | Người dùng bỏ thao tác, tác vụ cha bị hủy | Dừng chờ hoặc hủy công việc theo hợp đồng; giải phóng tài nguyên an toàn |

Một phân loại khác hữu ích cho quyết định retry là **lỗi tạm thời** và **lỗi lâu dài**. Lỗi tạm thời có thể biến mất nếu thử lại sau một khoảng thời gian, chẳng hạn thiết bị đang bận hoặc đường truyền gián đoạn ngắn. Lỗi lâu dài như quyền truy cập sai, thiết bị không tồn tại hoặc định dạng yêu cầu không hợp lệ thường không tự biến mất khi lặp lại cùng yêu cầu.

Không nên suy ra khả năng retry chỉ từ tên mã lỗi. Ý nghĩa mã lỗi và hợp đồng của API phụ thuộc hệ điều hành, driver và loại thiết bị. Ví dụ, `EIO` thường biểu thị lỗi vào ra tổng quát nhưng không nói chính xác phương tiện hỏng ở đâu; `ENODEV` có thể báo thiết bị không tồn tại; `ETIMEDOUT` biểu thị hết thời gian chờ; `ECANCELED` có thể biểu thị thao tác bị hủy. Cần xem tài liệu API và ngữ cảnh trả lỗi.

### Lỗi có thể xảy ra sau khi đã có tác dụng phụ

Một điểm khó là chương trình có thể không biết thao tác đã hoàn tất đến đâu. Giả sử máy in nhận lệnh in, bắt đầu in tài liệu, nhưng kết nối bị mất trước khi máy chủ nhận được xác nhận. Máy chủ thấy timeout, song trang giấy có thể đã được in. Nếu gửi lại ngay, người dùng có thể nhận hai bản.

Điều tương tự xảy ra với ghi dữ liệu, gửi lệnh điều khiển và cập nhật thiết bị từ xa. Một phản hồi bị mất không đồng nghĩa yêu cầu chưa được thực hiện. Khi API không cung cấp cách xác định trạng thái cuối cùng, ứng dụng cần thiết kế để xử lý kết quả không chắc chắn thay vì coi mọi timeout là thất bại chắc chắn.

## 3. Timeout và deadline

**Timeout** là giới hạn thời gian một chương trình chờ một sự kiện hoặc kết quả. Khi thời gian chờ hết, chương trình có thể trả quyền điều khiển cho luồng gọi, báo lỗi hoặc yêu cầu hủy công việc. Timeout bảo vệ hệ thống khỏi việc chờ vô hạn, nhưng không tự bảo đảm thiết bị đã dừng xử lý.

Ví dụ, một ứng dụng gửi yêu cầu đọc đến thiết bị lưu trữ. Driver xếp yêu cầu vào hàng đợi, thiết bị bắt đầu xử lý, nhưng hoàn tất chậm hơn dự kiến. Ứng dụng hết timeout và trả thông báo cho người dùng. Yêu cầu trong driver có thể vẫn đang hoạt động, trừ khi tầng I/O hỗ trợ và thực hiện hủy thực sự.

Phân biệt hai cách đặt giới hạn thời gian:

- **Timeout cho một lần chờ hoặc một lần thử:** giới hạn thời gian một thao tác cụ thể được phép chờ.
- **Deadline tổng thể:** thời điểm muộn nhất mà toàn bộ công việc còn được phép hoàn tất, bao gồm thời gian nằm trong hàng đợi, thực hiện I/O, retry và xử lý kết quả.

Deadline tổng thể thường dễ kiểm soát hơn trong hệ thống có nhiều tầng. Nếu mỗi tầng tự đặt timeout 5 giây và gọi tầng tiếp theo, một yêu cầu có thể kéo dài lâu hơn 5 giây nhiều lần. Khi truyền một deadline tuyệt đối xuống các tầng, mỗi tầng có thể tính thời gian còn lại và tránh tiếp tục công việc đã không còn giá trị.

Đối với đo thời gian chờ trong một tiến trình, nên dùng đồng hồ đơn điệu (*monotonic clock*) thay vì đồng hồ lịch có thể nhảy do đồng bộ thời gian hoặc người dùng chỉnh giờ. Một deadline có thể được tính như sau:

\[
T_{deadline} = T_{start} + T_{budget}
\]

Và tại mỗi bước:

\[
T_{remaining} = \max(0, T_{deadline} - T_{now})
\]

`T_budget` là ngân sách thời gian cho toàn bộ thao tác; `T_now` phải lấy từ cùng loại đồng hồ đơn điệu. Khi `T_remaining` bằng 0, tầng hiện tại không nên bắt đầu thêm một lần thử mới.

Thời gian chờ thực tế thường gồm nhiều thành phần:

\[
T_{total} = T_{queue} + T_{device} + T_{transfer} + T_{completion}
\]

Trong đó `T_queue` là thời gian chờ trong hàng đợi, `T_device` là thời gian thiết bị xử lý, `T_transfer` là thời gian truyền dữ liệu và `T_completion` là thời gian hệ điều hành thông báo, hoàn tất hoặc chuyển kết quả cho ứng dụng. Đo riêng các thành phần này giúp xác định thiết bị chậm hay hàng đợi bị tắc.

### Chọn timeout phù hợp

Timeout quá ngắn gây lỗi giả: thao tác bình thường nhưng chậm hơn ngưỡng bị coi là thất bại. Timeout quá dài khiến luồng, bộ đệm và tài nguyên bị giữ lâu, làm tăng thời gian phục hồi. Khi chọn giá trị, cần xét phân bố độ trễ thực tế, tải hệ thống, loại thiết bị, kích thước dữ liệu và yêu cầu trải nghiệm.

Không phải mọi I/O đều cần timeout ở cùng một lớp. Driver có thể đặt timeout cho lệnh phần cứng; ứng dụng có thể đặt deadline cho toàn bộ yêu cầu; hệ thống quản lý thiết bị có thể phát hiện thiết bị không phản hồi. Các giới hạn này cần phối hợp để một tầng không chờ lâu hơn thời gian còn lại của tầng gọi.

## 4. Hủy yêu cầu và các cuộc đua trạng thái

Hủy (*cancellation*) là yêu cầu chấm dứt công việc đang chờ hoặc đang thực hiện. Có nhiều dạng:

- **Hủy trước khi bắt đầu:** yêu cầu còn trong hàng đợi và có thể được loại bỏ mà chưa tác động đến thiết bị.
- **Hủy khi đang thực hiện:** tầng I/O cố gắng yêu cầu driver hoặc thiết bị dừng lệnh đang chạy.
- **Hủy chờ:** thiết bị không thể dừng ngay; ứng dụng ngừng chờ kết quả nhưng yêu cầu vẫn được theo dõi đến khi hoàn tất hoặc được xử lý theo hợp đồng.
- **Hủy ở tầng ứng dụng:** tác vụ gọi không còn quan tâm đến kết quả, nhưng thao tác bên dưới có thể vẫn chạy.

Hủy thường có tính hợp tác. Một tác vụ kiểm tra cờ hủy tại các điểm an toàn, dừng nhận công việc mới, hoàn tất hoặc giải phóng phần tài nguyên mà nó sở hữu rồi mới xác nhận đã hủy. Với I/O phần cứng, khả năng hủy phụ thuộc thiết bị, giao thức, driver và API. Một lệnh đã được thiết bị thực hiện có thể không thể thu hồi.

### Hủy và hoàn tất có thể xảy ra gần như đồng thời

Giả sử ứng dụng gửi yêu cầu hủy đúng lúc thiết bị trả về kết quả. Hệ thống cần xử lý cuộc đua này theo quy tắc nhất quán:

```mermaid
flowchart TD
    A[Yeu cau dang InFlight] --> B{Su kien den truoc?}
    B -->|Hoan tat| C[Cong bo Completed]
    B -->|Yeu cau huy| D[Chuyen sang CancelRequested]
    D --> E{Tang I/O xac nhan?}
    E -->|Da huy truoc khi hoan tat| F[Cong bo Cancelled]
    E -->|Da hoan tat| C
    E -->|Khong the xac dinh ngay| G[Tiep tuc theo doi / bao trang thai chua ro]
```

Ứng dụng không nên giải phóng bộ đệm hoặc cấu trúc yêu cầu ngay khi gửi tín hiệu hủy nếu driver hoặc API còn có thể truy cập chúng. Chỉ giải phóng khi tầng sở hữu tài nguyên xác nhận thao tác đã kết thúc hoặc hợp đồng API cho phép giải phóng ở thời điểm đó.

Hủy cũng không phải giao dịch rollback. Nếu lệnh đã ghi một phần dữ liệu, in một phần tài liệu hoặc gửi một thông điệp ra mạng, việc hủy phần còn lại không thể tự đảo ngược phần đã xảy ra. Muốn có khả năng khôi phục, ứng dụng cần thiết kế thao tác bù, lưu tiến độ hoặc dùng giao thức có hỗ trợ giao dịch.

## 5. Thử lại an toàn

Thử lại (*retry*) hữu ích khi lỗi có khả năng tạm thời, nhưng chỉ an toàn khi ứng dụng hiểu được tác dụng của việc lặp lại. Trước khi retry, hãy trả lời:

1. Lỗi có khả năng biến mất sau một khoảng chờ không?
2. Lần thử trước đã chắc chắn không có tác dụng phụ, hay trạng thái đang chưa rõ?
3. Thao tác có tính lặp an toàn (*idempotent*) không?
4. Deadline tổng thể còn đủ thời gian cho lần thử tiếp theo không?
5. Thiết bị hoặc dịch vụ có đang quá tải đến mức retry làm tình hình xấu hơn không?

Một thao tác là idempotent nếu thực hiện lặp lại cùng thao tác với cùng ngữ cảnh tạo ra kết quả quan sát được tương đương với thực hiện một lần. Đọc một vùng dữ liệu thường có thể lặp lại an toàn nếu dữ liệu không thay đổi; đặt trạng thái thiết bị thành `OFF` có thể idempotent; lệnh “tăng bộ đếm thêm 1” hoặc “in thêm một bản” thường không idempotent.

Với thao tác không idempotent, có thể dùng mã yêu cầu duy nhất (*request ID* hoặc *operation ID*) và cơ chế chống trùng ở phía nhận. Bên nhận lưu kết quả theo mã yêu cầu và trả lại kết quả cũ nếu nhận lại cùng mã. Cách này chỉ có tác dụng khi giao thức và nơi thực hiện thao tác thực sự hỗ trợ khử trùng lặp; tự thêm ID ở phía gửi không đủ để bảo đảm thao tác chỉ xảy ra một lần.

### Backoff và jitter

Không nên retry liên tục ngay lập tức. Khi nhiều máy hoặc nhiều tiến trình cùng gặp lỗi, retry đồng loạt có thể tạo thêm tải và làm thiết bị phục hồi chậm hơn. Một chiến lược phổ biến là tăng dần thời gian chờ (*exponential backoff*) và thêm độ ngẫu nhiên (*jitter*):

\[
T_n = \min(T_{max}, T_{base} \times 2^n + J_n)
\]

Trong đó `n` là số lần thử lại, `T_base` là thời gian chờ ban đầu, `T_max` là giới hạn và `J_n` là phần ngẫu nhiên được giới hạn theo chính sách. Cần đặt tổng số lần thử hoặc deadline tối đa; không để retry vô hạn.

Một ví dụ chính sách:

```text
neu loi la loi tam thoi va thao tac co the thu lai an toan:
    neu deadline da het:
        tra ve timeout
    neu da dat gioi han retry:
        tra ve loi cuoi cung
    cho mot khoang backoff co jitter
    thu lai voi cung operation ID neu giao thuc ho tro khử trùng lặp
nguoc lai:
    tra loi cho tang goi
```

Nếu API trả về số byte đã đọc hoặc ghi, lần tiếp theo phải tiếp tục từ phần còn lại theo hợp đồng của API, tránh gửi lại toàn bộ dữ liệu và tạo bản sao. Nếu không biết thao tác trước đã tác động đến đâu, cần truy vấn trạng thái hoặc báo kết quả không chắc chắn thay vì tự ý lặp lại.

## 6. Các chiến lược khôi phục

Khôi phục (*recovery*) đưa hệ thống trở lại trạng thái có thể phục vụ yêu cầu. Không có một hành động khôi phục phù hợp cho mọi lỗi; cần chọn dựa trên loại thiết bị và mức độ chắc chắn về trạng thái.

| Chiến lược | Khi phù hợp | Điểm cần chú ý |
|---|---|---|
| Retry có giới hạn | Lỗi tạm thời, thao tác lặp an toàn | Dùng deadline, backoff và giới hạn số lần thử |
| Hủy và làm sạch | Yêu cầu đã hết giá trị, có thể dừng an toàn | Chờ xác nhận kết thúc trước khi giải phóng tài nguyên |
| Reset thiết bị hoặc driver | Thiết bị bị kẹt và có quy trình reset được hỗ trợ | Reset có thể làm mất trạng thái, dữ liệu đệm hoặc yêu cầu đang chờ |
| Đóng và mở lại tài nguyên | Handle, phiên hoặc kênh I/O bị lỗi | Khởi tạo lại cấu hình và xác minh thiết bị đã sẵn sàng |
| Chuyển sang thiết bị dự phòng | Có bản sao hoặc đường I/O thay thế | Cần xác định trạng thái dữ liệu để tránh ghi lệch hoặc xử lý trùng |
| Chế độ suy giảm | Chức năng chính còn dùng được dù một thiết bị phụ bị lỗi | Thông báo rõ chức năng nào tạm thời không khả dụng |
| Từ chối sớm và cách ly | Thiết bị liên tục lỗi hoặc quá tải | Tránh gửi thêm yêu cầu làm cạn tài nguyên |

### Circuit breaker

Với thiết bị hoặc dịch vụ I/O thường xuyên không phản hồi, có thể dùng *circuit breaker* (cầu dao ngắt mạch logic). Cơ chế này theo dõi lỗi và tạm ngừng gửi yêu cầu mới khi vượt ngưỡng. Sau một khoảng chờ, nó cho phép một số yêu cầu thăm dò (*half-open*) để xác định thiết bị đã phục hồi chưa.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Loi vuot nguong
    Open --> HalfOpen: Het thoi gian cach ly
    HalfOpen --> Closed: Yeu cau thu thanh cong
    HalfOpen --> Open: Yeu cau thu that bai
```

Circuit breaker không sửa thiết bị. Nó ngăn hệ thống lặp lại các yêu cầu chắc chắn sẽ thất bại, giảm áp lực lên hàng đợi và dành tài nguyên cho phần còn hoạt động. Ngưỡng lỗi, thời gian cách ly và số yêu cầu thăm dò cần được chọn theo đặc tính thiết bị.

### Quy trình khôi phục theo từng bước

Một quy trình tổng quát có thể gồm:

1. Dừng nhận thêm yêu cầu nếu thiết bị đang ở trạng thái không an toàn hoặc hàng đợi đã đầy.
2. Ghi nhận lỗi, mã yêu cầu, số byte đã truyền và thời điểm lỗi.
3. Xác định các yêu cầu đang chờ, đang thực hiện và đã hoàn tất; tránh coi mọi yêu cầu đều thất bại giống nhau.
4. Hủy những yêu cầu còn có thể hủy theo hợp đồng của driver hoặc API; chờ xác nhận trước khi giải phóng bộ đệm liên quan.
5. Làm sạch hoặc tái tạo handle, hàng đợi, phiên giao tiếp và trạng thái driver theo tài liệu thiết bị.
6. Khởi tạo lại thiết bị, kiểm tra nhận dạng, cấu hình và khả năng phản hồi bằng thao tác thăm dò an toàn.
7. Đưa thiết bị trở lại phục vụ theo từng bước; tiếp tục theo dõi lỗi và độ trễ để phát hiện phục hồi chưa hoàn chỉnh.
8. Báo cho tầng gọi kết quả của từng yêu cầu, kể cả yêu cầu có trạng thái chưa xác định hoặc chỉ hoàn tất một phần.

Một số thiết bị không thể reset mà không khởi động lại máy hoặc mất dữ liệu. Trong trường hợp đó, quy trình phải chuyển sang chế độ suy giảm, cách ly thiết bị hoặc yêu cầu can thiệp vận hành; không nên tự lặp reset vô hạn.

## 7. Ví dụ: đọc dữ liệu từ thiết bị có timeout và hủy

Giả sử một ứng dụng đọc dữ liệu cảm biến qua một file descriptor. API được cấu hình không chặn (*nonblocking*) và dùng `poll` để chờ dữ liệu. Đoạn mã dưới đây là mã giả theo phong cách C, minh họa cách phối hợp deadline, tín hiệu hủy và kết quả đọc một phần; tên hàm `cancel_requested()` và kiểu kết quả là phần trừu tượng do ứng dụng định nghĩa.

```c
result read_sensor(int fd, void *buffer, size_t capacity,
                   monotonic_time deadline) {
    size_t received = 0;

    while (received < capacity) {
        if (cancel_requested()) {
            return result_cancelled(received);
        }

        duration remaining = deadline - monotonic_now();
        if (remaining <= 0) {
            return result_timeout(received);
        }

        int ready = wait_readable(fd, remaining);
        if (ready == 0) {
            return result_timeout(received);
        }
        if (ready < 0) {
            if (error_is_interrupted()) continue;
            return result_error(received, last_error());
        }

        ssize_t n = read(fd, (char *)buffer + received,
                         capacity - received);
        if (n > 0) {
            received += (size_t)n;
            continue;
        }
        if (n == 0) {
            return result_end_of_stream(received);
        }
        if (error_is_would_block() || error_is_interrupted()) {
            continue;
        }
        return result_error(received, last_error());
    }

    return result_success(received);
}
```

Ví dụ này minh họa các nguyên tắc quan trọng:

- Mỗi vòng lặp tính thời gian còn lại từ cùng deadline, nên nhiều lần chờ không cộng dồn vượt ngân sách.
- Cờ hủy được kiểm tra tại điểm an toàn trước khi bắt đầu một lần chờ mới.
- Kết quả mang theo số byte đã nhận, kể cả khi timeout hoặc lỗi xảy ra sau một phần dữ liệu.
- `wait_readable` chỉ báo có khả năng đọc; `read` vẫn có thể trả `EAGAIN` nếu trạng thái thay đổi trước khi đọc.
- Khi hủy hoặc timeout, đoạn mã ngừng chờ ở tầng ứng dụng. Nó không chứng minh thiết bị đã dừng một lệnh vật lý đang chạy.

Trong chương trình thật, cần xử lý thêm các cờ sự kiện của `poll` như `POLLERR`, `POLLHUP`, `POLLNVAL`, quản lý vòng đời file descriptor, quy tắc đồng bộ giữa luồng hủy và luồng đọc, cũng như hợp đồng riêng của thiết bị. Mã giả không thay thế tài liệu API của hệ điều hành hoặc driver.

## 8. Quan sát và ghi log để tìm nguyên nhân

Một thông báo “I/O timeout” đơn lẻ thường không đủ để phân biệt thiết bị chậm, hàng đợi tắc hay ứng dụng đặt deadline quá ngắn. Nên ghi nhận các thông tin có thể liên kết một yêu cầu từ lúc tạo đến khi kết thúc:

- Mã yêu cầu duy nhất, mã thiết bị, loại thao tác và kích thước dữ liệu.
- Thời điểm tạo, thời điểm bắt đầu xử lý, thời điểm hoàn tất và deadline.
- Thời gian chờ hàng đợi, thời gian thiết bị xử lý và thời gian truyền dữ liệu nếu đo được.
- Số byte đã đọc hoặc ghi, trạng thái cuối cùng và mã lỗi của tầng trả lỗi.
- Số lần retry, thời gian backoff, lý do hủy và việc hủy đã được xác nhận hay chưa.
- Phiên bản driver, firmware, hệ điều hành và cấu hình thiết bị khi cần điều tra lỗi tương thích.

Các chỉ số hữu ích gồm tỷ lệ timeout, tỷ lệ lỗi theo thiết bị, số yêu cầu đang chờ, độ sâu hàng đợi, số lần reset, tỷ lệ retry thành công và phân vị độ trễ. Theo dõi theo thời gian giúp nhận ra thiết bị suy giảm dần trước khi hỏng hoàn toàn.

Log không nên ghi toàn bộ dữ liệu nhạy cảm chỉ để chẩn đoán. Với dữ liệu lớn, có thể ghi mã yêu cầu, kích thước, checksum hoặc một phần metadata đã được phép thay vì nội dung đầy đủ. Đồng bộ thời gian giữa các máy cũng quan trọng khi đối chiếu sự kiện phân tán; trong từng tiến trình, dùng đồng hồ đơn điệu để đo khoảng thời gian.

## 9. Các lỗi thiết kế thường gặp

- **Coi timeout là bằng chứng thao tác chưa xảy ra.** Điều này có thể tạo tác dụng phụ trùng lặp. Cần truy vấn trạng thái hoặc dùng cơ chế chống trùng nếu giao thức hỗ trợ.
- **Retry mọi mã lỗi.** Lỗi quyền, cấu hình hoặc định dạng không tự hết khi thử lại; retry còn có thể làm hàng đợi quá tải.
- **Dùng timeout riêng lẻ ở mỗi tầng mà không có deadline tổng.** Tổng thời gian xử lý có thể vượt xa điều người gọi cho phép.
- **Giải phóng bộ đệm ngay sau khi gửi yêu cầu hủy.** Driver có thể vẫn đang sử dụng bộ đệm. Phải tuân theo hợp đồng hoàn tất/hủy của API.
- **Giả định hủy sẽ rollback.** Dữ liệu đã ghi hoặc lệnh đã được thiết bị thực hiện có thể không đảo ngược được.
- **Bỏ qua kết quả một phần.** Không ghi nhận số byte đã truyền có thể làm mất dữ liệu hoặc gửi lặp dữ liệu khi tiếp tục.
- **Reset thiết bị mà không xử lý hàng đợi.** Yêu cầu cũ có thể trả kết quả muộn sau khi thiết bị đã khởi tạo lại, gây nhầm lẫn trạng thái.
- **Retry đồng loạt không có jitter.** Nhiều client có thể cùng đánh thức thiết bị vào một thời điểm và tạo đợt quá tải mới.
- **Không có giới hạn retry hoặc circuit breaker.** Một thiết bị hỏng có thể khiến luồng, bộ nhớ và hàng đợi bị chiếm vô hạn.

## 10. Tự kiểm tra

**Tình huống 1:** Một ứng dụng gửi lệnh in, chờ xác nhận rồi hết timeout. Có thể gửi lại ngay để chắc chắn tài liệu được in không?

Không nên gửi lại ngay nếu chưa biết lệnh đầu đã được thực hiện hay chưa. Máy in có thể đã in nhưng phản hồi bị mất. Hãy truy vấn trạng thái nếu thiết bị hỗ trợ, dùng mã thao tác chống trùng nếu giao thức có cơ chế đó, hoặc báo trạng thái chưa xác định để người vận hành quyết định.

**Tình huống 2:** Một yêu cầu đọc hết deadline trong khi driver vẫn đang xử lý. Ứng dụng có thể giải phóng bộ đệm ngay không?

Chỉ khi hợp đồng API xác nhận driver không còn truy cập bộ đệm. Nếu thao tác vẫn có thể hoàn tất hoặc callback vẫn có thể chạy, cần chờ xác nhận hủy/hoàn tất hoặc dùng cơ chế quản lý bộ đệm được API quy định.

**Tình huống 3:** Thiết bị trả về một phần dữ liệu rồi báo lỗi. Khi retry, có nên đọc lại toàn bộ vùng dữ liệu từ đầu không?

Phụ thuộc hợp đồng của thiết bị và tính ổn định của dữ liệu. Cần ghi nhận số byte đã nhận và xác định điểm tiếp tục an toàn. Đọc lại toàn bộ có thể đúng với thao tác đọc có thể lặp, nhưng có thể sai nếu dữ liệu thay đổi giữa hai lần hoặc thao tác có tác dụng phụ.

**Tình huống 4:** Nhiều thiết bị cùng timeout và các tiến trình liên tục retry. Cơ chế nào giúp tránh làm hệ thống quá tải hơn?

Giới hạn số lần retry, dùng exponential backoff có jitter, truyền deadline tổng thể và cân nhắc circuit breaker để tạm ngừng gửi yêu cầu tới thiết bị đang lỗi.

**Tình huống 5:** Một yêu cầu bị hủy đúng lúc thiết bị báo hoàn tất. Hệ thống nên trả trạng thái nào?

Trạng thái phải tuân theo quy tắc nhất quán của API. Nếu thao tác đã hoàn tất trước khi hủy có hiệu lực, kết quả có thể là `Completed`; nếu hủy được xác nhận trước khi hoàn tất thì có thể là `Cancelled`. Nếu không thể xác định, cần biểu diễn trạng thái chưa chắc chắn thay vì tuyên bố đã hủy thành công.

## Kết luận

Lỗi I/O cần được xử lý theo trạng thái thực tế của yêu cầu, lượng dữ liệu đã truyền và khả năng thiết bị còn đang hoạt động. Timeout giới hạn thời gian chờ; cancellation yêu cầu dừng công việc theo hợp đồng của API; recovery đưa thiết bị và hàng đợi về trạng thái phục vụ an toàn. Retry chỉ nên thực hiện khi lỗi có khả năng tạm thời và thao tác có thể lặp an toàn, với deadline, backoff và giới hạn rõ ràng. Khi ghi nhận đầy đủ mã yêu cầu, thời gian, trạng thái và lỗi, hệ thống có thể phục hồi có kiểm soát và tránh biến một sự cố thiết bị thành lỗi dây chuyền.
