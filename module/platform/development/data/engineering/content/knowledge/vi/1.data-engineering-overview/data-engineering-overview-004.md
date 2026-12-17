# So sánh xử lý theo lô, vi lô và luồng liên tục

Một hệ thống dữ liệu có thể tính doanh số sau mỗi ngày, cập nhật bảng theo từng phút hoặc kiểm tra giao dịch ngay khi nhận được. Cả ba đều thực hiện thu thập và biến đổi dữ liệu, nhưng cách tổ chức công việc dẫn đến khác biệt về độ trễ, tài nguyên, trạng thái và khả năng phục hồi.

Đối với Data Engineer, lựa chọn chế độ xử lý không chỉ là chọn lịch chạy. Nó ảnh hưởng đến cách thiết kế kho dữ liệu hoặc lakehouse, điều phối tác vụ, kiểm tra chất lượng, theo dõi nguồn gốc và vận hành. Trong bài này, **theo lô**, **vi lô** và **luồng liên tục** được xem như những cách tổ chức xử lý để đáp ứng yêu cầu phục vụ dữ liệu. dbt, Spark cùng các công cụ DataOps chỉ hữu ích khi được đặt vào đúng yêu cầu và kiến trúc.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt tập dữ liệu hữu hạn với nguồn dữ liệu tiếp tục phát sinh.
- Giải thích điểm giống và khác nhau giữa batch, micro-batch và xử lý liên tục.
- Ước lượng các thành phần tạo nên độ trễ đầu cuối.
- Nhận diện tác động của cửa sổ thời gian, trạng thái, bản sao và dữ liệu đến trễ.
- Đưa ra lựa chọn dựa trên nhu cầu nghiệp vụ, khả năng vận hành và chi phí.

## 2. Trước hết cần phân biệt dữ liệu và cách thực thi

### 2.1. Dữ liệu hữu hạn và dữ liệu tiếp tục phát sinh

**Dữ liệu hữu hạn — bounded data** là tập dữ liệu có ranh giới xác định cho một lần xử lý. Ví dụ: các tệp của ngày hôm qua đã chốt, ảnh chụp một bảng tại một thời điểm, hoặc các sự kiện có vị trí từ 10.000 đến 20.000 trong nhật ký.

**Dữ liệu không có điểm kết thúc tự nhiên — unbounded data** là nguồn tiếp tục phát sinh, như dòng sự kiện nhấp chuột hoặc các thay đổi liên tục từ hệ thống đơn hàng. “Không có điểm kết thúc tự nhiên” không có nghĩa hệ thống phải giữ toàn bộ lịch sử trong bộ nhớ. Hệ thống cần cơ chế giới hạn dữ liệu đang lưu và trạng thái đang duy trì.

Một nguồn sự kiện không hữu hạn vẫn có thể được chia thành nhiều phần hữu hạn để xử lý. Ngược lại, một tác vụ chạy lâu không tự trở thành streaming: nó có thể chỉ đang xử lý một tệp rất lớn.

### 2.2. Streaming và micro-batch không phải hai phạm trù luôn loại trừ nhau

Từ **streaming** có thể mô tả bài toán xử lý nguồn phát sinh liên tục, hoặc mô tả cơ chế thực thi. Một hệ thống streaming có thể thực thi bằng vi lô, tức liên tục lấy thêm dữ liệu rồi xử lý từng phần nhỏ. Hệ thống khác có thể xử lý các bản ghi theo một đồ thị tác vụ chạy thường trực, không đợi tạo vi lô ở cấp ứng dụng.

Trong bài này:

- **Batch — xử lý theo lô:** mỗi lần xử lý một tập dữ liệu có ranh giới xác định rồi hoàn tất.
- **Micro-batch — xử lý theo vi lô:** lặp lại việc xử lý các phần dữ liệu mới tương đối nhỏ, thường được kích hoạt theo thời gian hoặc lượng dữ liệu.
- **Continuous streaming — xử lý luồng liên tục:** các toán tử chạy thường trực và xử lý dữ liệu khi bản ghi hoặc các phần dữ liệu truyền nội bộ đến, không đợi một đợt gom vi lô theo lịch ứng dụng.

Hệ thống liên tục vẫn có thể dùng bộ đệm, gói truyền mạng, checkpoint hoặc ghi theo nhóm. Vì vậy, “liên tục” không có nghĩa mọi thành phần vật lý đều chỉ xử lý đúng một bản ghi tại một thời điểm, cũng không bảo đảm độ trễ bằng không.

## 3. Xử lý theo lô

### 3.1. Cách hoạt động

Một tác vụ nhận phạm vi đầu vào, thực hiện biến đổi, ghi kết quả và kết thúc. Bộ điều phối có thể chạy tác vụ theo lịch, sau khi một nguồn sẵn sàng hoặc khi người vận hành yêu cầu.

```mermaid
flowchart LR
    A[Phạm vi đầu vào đã xác định] --> B[Đọc và biến đổi]
    B --> C[Kiểm tra]
    C --> D[Ghi hoặc công bố kết quả]
    D --> E[Kết thúc lần chạy]
```

Ví dụ, lúc 02:00 mỗi ngày, pipeline đọc dữ liệu giao dịch của ngày trước, chuẩn hóa, tổng hợp và cập nhật bảng báo cáo. Batch không bắt buộc phải chạy theo ngày: một lô có thể chạy theo giờ, theo sự kiện tệp đến, hoặc theo một yêu cầu nạp bù nhiều năm.

### 3.2. Điểm mạnh

- Ranh giới đầu vào và đầu ra dễ mô tả cho từng lần chạy.
- Thuận tiện cho xử lý lịch sử, đối soát và nạp bù.
- Có thể phân bổ tài nguyên cho một khoảng thời gian rồi giải phóng sau khi hoàn tất.
- Dễ phối hợp với dữ liệu vốn chỉ được cung cấp định kỳ.
- Có thể kiểm tra đầu ra trước khi công bố cả lô cho người sử dụng.

### 3.3. Giới hạn và lỗi thường gặp

Dữ liệu mới phải đợi đến lần chạy phù hợp. Nếu nguồn gửi thiếu dữ liệu nhưng tác vụ vẫn chạy, lô có thể thành công về kỹ thuật mà chưa hoàn chỉnh. Cần biết nguồn đã chốt hay chưa, thay vì chỉ căn cứ vào thời gian trên lịch.

Một lô cũng có thể quá lớn để hoàn tất trong cửa sổ phục vụ. Chuyển từ xử lý toàn bộ lịch sử sang xử lý tăng dần có thể giảm công việc, nhưng phải giải quyết cập nhật, xóa và dữ liệu trễ. “Batch” không đồng nghĩa với “đọc lại toàn bộ dữ liệu”.

## 4. Xử lý theo vi lô

### 4.1. Cách hoạt động

Hệ thống xác định phần dữ liệu mới kể từ vị trí đã xử lý, gom thành một phần nhỏ, thực hiện phép biến đổi và ghi nhận tiến độ. Chu trình lặp lại khi nguồn còn phát sinh dữ liệu.

```text
Lần 1: đọc đoạn mới A → xử lý → ghi đầu ra → xác nhận tiến độ
Lần 2: đọc đoạn mới B → xử lý → ghi đầu ra → xác nhận tiến độ
Lần 3: đọc đoạn mới C → xử lý → ghi đầu ra → xác nhận tiến độ
...
```

Điều kiện gom có thể là mỗi 30 giây, mỗi số lượng bản ghi nhất định hoặc một chính sách do hệ thống cung cấp. Ranh giới vi lô cần được khôi phục nhất quán khi có lỗi; nếu lần thử lại đọc một phạm vi khác nhưng ghi đè hoặc cộng dồn tùy tiện, kết quả có thể không còn đúng.

Một chuỗi tác vụ SQL tăng dần chạy mỗi 5 phút cũng có thể đáp ứng mô hình xử lý theo các lô nhỏ. Tuy nhiên, việc gọi chúng là micro-batch không tự cung cấp checkpoint, khả năng khôi phục trạng thái hoặc bảo đảm giao nhận. Phải đánh giá cơ chế thực tế.

### 4.2. Điểm mạnh

- Rút ngắn thời gian đợi so với những lô lớn chạy thưa.
- Có thể tận dụng các phép biến đổi và cách tối ưu theo tập dữ liệu.
- Tạo các đơn vị tiến độ hữu hạn để theo dõi, thử lại và đối soát.
- Có thể là lựa chọn phù hợp khi người dùng cần cập nhật định kỳ ngắn nhưng không cần phản ứng cho từng sự kiện ngay lập tức.

### 4.3. Giới hạn

Dữ liệu có thể phải đợi lần kích hoạt tiếp theo. Nếu thời gian xử lý thường xuyên dài hơn khoảng kích hoạt, hệ thống có thể tích tụ phần việc chưa xử lý hoặc vận hành theo cách điều chỉnh lịch riêng của công cụ. Giảm khoảng kích hoạt không làm năng lực xử lý tăng tự động.

Các vi lô rất nhỏ có thể khiến chi phí khởi tạo, lập lịch, commit hoặc tạo tệp chiếm tỷ trọng lớn. Trên một số kiểu lưu trữ, quá nhiều tệp nhỏ còn gây khó cho đọc dữ liệu và bảo trì. Cần xem xét cả bước gộp tệp và tổ chức bảng, không chỉ thời gian chạy của phép biến đổi.

## 5. Xử lý luồng liên tục

### 5.1. Cách hoạt động

Các toán tử như đọc nguồn, chuẩn hóa, lọc, liên kết và tổng hợp được vận hành như một hệ thống chạy dài hạn. Dữ liệu đi qua các toán tử khi có dữ liệu mới và tài nguyên cho phép.

```mermaid
flowchart LR
    A[Nguồn sự kiện] --> B[Đọc liên tục]
    B --> C[Chuẩn hóa và kiểm tra]
    C --> D[Tính toán có thể có trạng thái]
    D --> E[Ghi hoặc phát kết quả]
    F[Checkpoint và khôi phục] -.-> B
    F -.-> D
```

Ví dụ, mỗi giao dịch mới cần được kiểm tra một quy tắc phát hiện bất thường và phát ra tín hiệu cho hệ thống xử lý tiếp. Độ trễ phải được đo từ giao dịch đến tác động hoặc kết quả cần sử dụng, thay vì chỉ đo thời gian bên trong một toán tử.

### 5.2. Điểm mạnh

- Phù hợp với nhu cầu phản ứng nhanh trên dữ liệu liên tục phát sinh.
- Có thể cung cấp kết quả tăng dần thay vì chờ kết thúc một kỳ báo cáo dài.
- Cho phép duy trì trạng thái để tính toán theo khóa, cửa sổ hoặc lịch sử gần.

### 5.3. Giới hạn

Hệ thống chạy liên tục cần theo dõi áp lực ngược, trạng thái, độ trễ, checkpoint và khả năng phục hồi. Một bước chậm hoặc một đích ghi quá tải có thể làm ảnh hưởng toàn luồng. Khối lượng tăng đột biến hoặc phân bố khóa lệch cũng có thể tạo điểm nghẽn dù số tài nguyên tổng thể còn dư.

Kết quả xuất hiện sớm chưa chắc là kết quả đã chốt. Nếu đang tính doanh số theo cửa sổ thời gian sự kiện, dữ liệu trễ có thể làm kết quả thay đổi. Người dùng cần biết đầu ra là cập nhật tạm thời hay đã hoàn tất theo chính sách nào.

## 6. So sánh theo các tiêu chí thực tế

| Tiêu chí | Theo lô | Theo vi lô | Luồng liên tục |
|---|---|---|---|
| Đơn vị công việc | Tập dữ liệu hữu hạn cho một lần chạy | Các phần hữu hạn của dữ liệu mới | Dữ liệu đi qua đồ thị toán tử thường trực |
| Điểm hoàn tất | Có cho từng lần chạy | Có cho từng vi lô; truy vấn có thể chạy dài hạn | Thường không có điểm kết thúc toàn bộ khi nguồn còn hoạt động |
| Thời gian đợi gom dữ liệu | Phụ thuộc lịch hoặc điều kiện nguồn sẵn sàng | Phụ thuộc khoảng kích hoạt và tình trạng tồn đọng | Không có lịch gom vi lô ở cấp ứng dụng; vẫn có đệm và chờ tài nguyên |
| Độ trễ đầu cuối | Có thể cao hoặc thấp tùy tần suất và khối lượng | Thường phù hợp cập nhật ngắn định kỳ | Có thể phù hợp yêu cầu phản ứng rất nhanh |
| Tính toán lịch sử | Tự nhiên với phạm vi hữu hạn | Có thể xử lý bù các phần lịch sử nếu thiết kế hỗ trợ | Cần cơ chế replay hoặc luồng nạp bù và phối hợp với dữ liệu hiện tại |
| Trạng thái | Có thể nằm trong phép tính hoặc bảng đích giữa các lần chạy | Có thể duy trì qua các vi lô | Thường phải quản lý rõ khi có tổng hợp, liên kết hoặc phát hiện mẫu |
| Phục hồi | Chạy lại lô hoặc phần thất bại với cơ chế ghi phù hợp | Khôi phục tiến độ và trạng thái nhất quán | Khôi phục vị trí nguồn, trạng thái và tác động đầu ra |
| Rủi ro chi phí | Lô lớn, xử lý lại dư thừa, đỉnh tài nguyên | Chi phí điều phối và commit, nhiều tệp nhỏ | Tài nguyên thường trực, trạng thái lớn, lưu giữ log và dự phòng |
| Năng lực vận hành | Cần quan sát nguồn, phụ thuộc và đầu ra | Thêm theo dõi tốc độ xử lý và tiến độ vi lô | Thêm yêu cầu liên tục về trạng thái, áp lực ngược và phục hồi |

Bảng mô tả khuynh hướng, không phải bảo đảm tuyệt đối. Một batch được tối ưu tốt có thể hoàn thành nhanh hơn một hệ thống streaming đang bị tồn đọng. Chi phí cũng không có thứ tự cố định “batch luôn rẻ nhất, streaming luôn đắt nhất”. Kết quả phụ thuộc khối lượng, tần suất, nền tảng, cách phân bổ tài nguyên và yêu cầu độ tin cậy.

## 7. Độ trễ đầu cuối gồm những gì?

Có thể phân tích độ trễ bằng mô hình đơn giản:

```text
Độ trễ đầu cuối
= thời gian đến được nền tảng
+ thời gian đợi xử lý
+ thời gian tính toán
+ thời gian ghi và làm kết quả có thể đọc
+ thời gian phục vụ hoặc làm mới phía người dùng
```

Các thành phần có thể chồng lấp trong hệ thống thực tế, nên không phải lúc nào cũng lấy các số đo độc lập rồi cộng máy móc. Mô hình này giúp xác định nơi dữ liệu đang phải chờ.

### 7.1. Ví dụ ước lượng vi lô

Giả sử một hệ thống bắt đầu vi lô mỗi 60 giây và có các điều kiện:

- Bản ghi đến đều theo thời gian.
- Không có phần việc tồn đọng.
- Mỗi bản ghi được đưa vào lần kích hoạt kế tiếp.
- Thời gian xử lý, ghi và làm dữ liệu đọc được là 8 giây cho mỗi vi lô.
- Bỏ qua các thành phần khác chỉ để minh họa.

Thời gian đợi kích hoạt nằm gần khoảng 0 đến 60 giây; trung bình khoảng 30 giây. Độ trễ trung bình theo mô hình xấp xỉ là **30 + 8 = 38 giây**. Bản ghi vừa lỡ một lần kích hoạt có thể phải chờ gần **60 + 8 = 68 giây**.

Đây không phải cam kết rằng hệ thống sẽ đáp ứng 68 giây. Nguồn chậm, dữ liệu dồn cục, xử lý vượt 60 giây, sự cố và chu kỳ làm mới dashboard đều có thể tăng độ trễ.

### 7.2. Tần suất chạy không phải thời gian phục vụ

Một luồng xử lý liên tục ghi dữ liệu sau vài giây nhưng dashboard chỉ làm mới mỗi 15 phút sẽ không cho người dùng thấy thông tin cập nhật trong vài giây. Tương tự, một job chạy mỗi phút nhưng cần 10 phút để hoàn tất đang gặp vấn đề năng lực hoặc cách tổ chức công việc; đổi tên thành “thời gian thực” không thay đổi điều đó.

Cần đo ít nhất phân vị độ trễ phù hợp, phần việc chưa xử lý và độ mới của dữ liệu đã công bố. Chỉ nhìn trung bình có thể che mất những đợt chậm dài ảnh hưởng người dùng.

## 8. Những vấn đề đúng sai xuất hiện ở cả ba chế độ

### 8.1. Thời gian sự kiện và thời gian xử lý

**Event time** là thời điểm sự kiện diễn ra theo thông tin của nguồn. **Processing time** là thời điểm một hệ thống thực hiện xử lý. Thời điểm nhận tại nền tảng là một mốc khác có ích để đo thời gian vận chuyển.

Một đơn được tạo lúc 23:59 nhưng đến kho dữ liệu lúc 00:03 cần được xếp vào ngày nào? Nếu báo cáo theo ngày tạo đơn, phải dùng event time với quy tắc múi giờ thống nhất. Batch, vi lô và luồng liên tục đều có thể sai nếu chọn nhầm trường thời gian.

### 8.2. Cửa sổ giới hạn phạm vi tính toán

Muốn đếm lượt truy cập theo mỗi 5 phút, cần định nghĩa các cửa sổ, chẳng hạn `[10:00, 10:05)` và `[10:05, 10:10)`. Ký hiệu `[a, b)` nghĩa là lấy thời điểm từ `a`, loại thời điểm đúng bằng `b`, giúp tránh một sự kiện thuộc cả hai cửa sổ liền kề.

Cửa sổ có thể dựa trên event time hoặc processing time. Việc chọn loại thời gian làm thay đổi nghĩa của chỉ số; đó không chỉ là tùy chọn tối ưu.

### 8.3. Watermark và dữ liệu trễ

Một số hệ thống dùng **watermark** để biểu diễn tiến độ của thời gian sự kiện và hỗ trợ quyết định khi nào có thể kết thúc một số xử lý hoặc giải phóng trạng thái. Cách tính và hành vi cụ thể phụ thuộc công cụ, phép toán và cấu hình.

Trong một mô hình minh họa, watermark có thể được tính từ thời gian sự kiện lớn nhất đã quan sát trừ khoảng trễ cho phép. Không nên hiểu rằng cứ đợi đủ một khoảng thời gian đồng hồ thực là mọi cửa sổ tự hoàn tất. Nếu nguồn ngừng phát sinh hoặc có nhiều đầu vào tiến độ khác nhau, watermark có thể không tiến như người học dự đoán; công cụ có thể có thêm chính sách xử lý nguồn không hoạt động.

Dữ liệu đến sau ngưỡng được chấp nhận phải có chính sách: bỏ có theo dõi, chuyển sang vùng riêng, điều chỉnh kết quả hoặc nạp bù. Cần biết ảnh hưởng và người quyết định cách công bố.

### 8.4. Trạng thái không chỉ tồn tại trong streaming

Đếm số giao dịch gần nhất theo khách hàng cần nhớ một phần lịch sử. Liên kết hai luồng có thể cần giữ sự kiện từ một phía để đợi phía còn lại. Đây là **state — trạng thái**.

Batch cũng có trạng thái: bảng đích tăng dần, giá trị mốc đã đọc hoặc lịch sử được giữ giữa các lần chạy. Điểm khác nằm ở cách quản lý và phục hồi. Đối với hệ thống dài hạn, cần đặc biệt chú ý kích thước trạng thái, thời hạn lưu và khả năng khôi phục sau lỗi.

Giải phóng trạng thái quá sớm có thể làm mất khả năng xử lý dữ liệu trễ hoặc phát hiện bản sao. Giữ trạng thái vô hạn có thể khiến hệ thống không còn đủ tài nguyên.

### 8.5. Thử lại và chống trùng

Nếu nguồn gửi lại một sự kiện, cả ba chế độ đều có thể gặp bản sao. Nếu tác vụ ghi xong rồi lỗi trước khi xác nhận tiến độ, lần thử lại có thể ghi lại đầu ra.

Cần phối hợp các cơ chế như định danh sự kiện, khóa nghiệp vụ, vị trí đọc, checkpoint, giao dịch ghi hoặc thao tác có tính idempotent. **Idempotent** nghĩa là lặp lại cùng thao tác không gây thêm hiệu ứng ngoài kết quả đã thiết kế, trong phạm vi điều kiện cụ thể.

Không thể suy ra tính đúng đầu cuối chỉ từ nhãn “exactly once” của một thành phần. Phải xem bảo đảm đó áp dụng giữa những ranh giới nào, đích ghi có tham gia cơ chế không và các tác động bên ngoài như gửi thông báo được xử lý ra sao.

## 9. Ví dụ: cùng một dữ liệu, ba cách tính

### 9.1. Yêu cầu và dữ kiện

Một hệ thống muốn tính tổng giá trị giao dịch theo cửa sổ 5 phút dựa trên event time. Xét cửa sổ `[10:00, 10:05)` của một ngày giả định, cùng một múi giờ. Mỗi sự kiện có `event_id` duy nhất; giá trị tiền tính bằng VND.

| Thời điểm nhận | `event_id` | Event time | Giá trị | Ghi chú |
|---|---|---|---:|---|
| 10:00:11 | A | 10:00:10 | 100.000 | Bản gốc |
| 10:02:31 | B | 10:02:30 | 200.000 | Bản gốc |
| 10:02:35 | A | 10:00:10 | 100.000 | Bản sao gửi lại |
| 10:04:00 | C | 10:01:20 | 50.000 | Đến muộn hơn thứ tự sự kiện |
| 10:08:21 | X | 10:08:20 | 10.000 | Thuộc cửa sổ sau |
| 10:09:00 | D | 10:03:00 | 70.000 | Đến rất trễ so với tiến độ đã quan sát |

Giả sử ví dụ sử dụng watermark bằng event time lớn nhất quan sát được trừ 3 phút. Sau khi nhận X, watermark là `10:05:20`. Giả sử công cụ đã hoàn tất cửa sổ `[10:00, 10:05)` theo chính sách này và chuyển các sự kiện muộn của cửa sổ đã hoàn tất sang vùng riêng. Quy tắc chống trùng giữ đủ thông tin để nhận diện bản sao A trong phạm vi ví dụ.

Đây là giả định minh họa cụ thể, không phải mô tả mặc định của mọi hệ thống streaming.

### 9.2. Batch chốt dữ liệu sau 10:10

Nếu lô chạy sau 10:10 và nguồn xác nhận đã nhận đủ sáu dòng trong bảng, phép tính loại bản sao A và chọn theo event time sẽ thu được:

```text
100.000 + 200.000 + 50.000 + 70.000 = 420.000 VND
```

X không thuộc cửa sổ đang xét. Đổi lại, kết quả đầu tiên chỉ xuất hiện khi lô hoàn tất. Nếu sau 10:10 còn sự kiện đến trễ hơn nữa, vẫn cần chính sách điều chỉnh; batch không tự miễn nhiễm với dữ liệu trễ.

### 9.3. Vi lô cập nhật định kỳ

Các vi lô có thể lần lượt công bố tổng tạm thời khi nhận A, B và C. Sau chống trùng, tổng trước khi D đến là **350.000 VND**.

Nếu vi lô cũng dùng cùng mô hình event time và chính sách watermark đã nêu, D được chuyển sang vùng riêng. Nếu sau đó có quy trình điều chỉnh hoặc nạp bù chấp nhận D, tổng được sửa thành **420.000 VND**. Nếu chính sách chỉ giữ kết quả chốt và theo dõi D riêng, kết quả công bố vẫn là 350.000 VND theo chính sách đó, kèm lượng dữ liệu bị loại cần được báo cáo.

### 9.4. Luồng liên tục cập nhật khi có dữ liệu

Hệ thống có thể cập nhật kết quả nhanh hơn sau mỗi lần nhận sự kiện, nhưng nếu cùng áp dụng chính sách chống trùng, cửa sổ và watermark như trên, kết quả trước D vẫn là **350.000 VND**, và D vẫn cần đi qua cùng quyết định xử lý trễ.

Tốc độ xử lý không quyết định việc D có được tính hay không. Điều đó do ngữ nghĩa thời gian và chính sách chất lượng quyết định. Muốn hai hệ thống cho kết quả tương đương, cần đối chiếu cả phạm vi dữ liệu, khóa chống trùng, quy tắc thời gian, cập nhật và điều kiện chốt.

## 10. Chọn phương án dựa trên nhu cầu

### 10.1. Các câu hỏi cần trả lời

1. **Người dùng cần kết quả lúc nào?** Một thời điểm cố định mỗi sáng, mỗi vài phút hay ngay khi có sự kiện?
2. **Nguồn có cung cấp dữ liệu đủ nhanh không?** Một tệp chỉ xuất hiện mỗi ngày không trở thành dữ liệu mới theo giây chỉ vì phần xử lý dùng streaming.
3. **Kết quả có thể thay đổi không?** Người dùng chấp nhận số tạm thời hay chỉ cần số đã chốt?
4. **Nguồn thay đổi và xóa dữ liệu như thế nào?** Cần CDC, lịch sử hay chỉ ảnh chụp mới nhất?
5. **Có trạng thái hoặc dữ liệu trễ không?** Thời gian giữ trạng thái và chính sách điều chỉnh là gì?
6. **Đội ngũ có thể vận hành ở mức nào?** Cảnh báo, trực sự cố, phục hồi và nạp bù đã sẵn sàng chưa?
7. **Chi phí cho mỗi phương án là bao nhiêu?** Tính cả xử lý, lưu trữ, log, checkpoint, bảo trì và công sức vận hành.

### 10.2. Những lựa chọn điển hình

| Nhu cầu | Hướng khởi đầu hợp lý | Điều kiện cần kiểm chứng |
|---|---|---|
| Báo cáo ngày trước sẵn sàng lúc 08:00 | Batch theo điều kiện nguồn hoàn tất | Đủ dữ liệu, đủ thời gian kiểm tra và phục hồi trước giờ phục vụ |
| Bảng theo dõi bán hàng cập nhật vài phút | Vi lô hoặc xử lý tăng dần theo lịch ngắn | Độ trễ đầu cuối, tải nguồn, khả năng theo kịp và xử lý cập nhật |
| Phát hiện bất thường cần phản ứng rất nhanh | Luồng liên tục hoặc giải pháp có độ trễ phù hợp | Đo thực tế toàn đường đi, trạng thái, lỗi và tác động đầu ra |
| Tính lại lịch sử hai năm | Batch hoặc cơ chế replay có kiểm soát | Nguồn lịch sử, chi phí và tránh xung đột với luồng hiện tại |
| Nguồn chỉ gửi tệp mỗi ngày | Batch hoặc kích hoạt khi tệp sẵn sàng | Tính đầy đủ của tệp, bản gửi lại và quy tắc chốt |

Đây là điểm xuất phát cho đánh giá, không phải chỉ định công nghệ. Nếu một nền tảng vi lô đã đo được độ trễ đáp ứng yêu cầu, không cần thay cơ chế chỉ vì tên gọi. Nếu một batch không còn đủ cửa sổ chạy, trước hết phải tìm điểm nghẽn và nhu cầu thực tế để quyết định tăng dần, chia nhỏ hay thay kiến trúc.

## 11. Đặt công cụ và DataOps vào đúng vị trí

### 11.1. dbt, Spark và điều phối

Trong một kiến trúc phân tích, dbt thường hỗ trợ quản lý các phép biến đổi SQL, mô hình phụ thuộc, kiểm thử và tài liệu trên nền tảng phù hợp. Một lịch chạy dbt mỗi vài phút có thể tạo nhịp cập nhật ngắn, nhưng độ trễ còn phụ thuộc nguồn và cách truy vấn dữ liệu tăng dần.

Spark có thể phục vụ xử lý batch và các bài toán streaming bằng những cơ chế thực thi mà nền tảng hỗ trợ. Cần kiểm tra mô hình thực thi và các phép toán được hỗ trợ khi chọn chế độ, thay vì giả định mọi kiểu truy vấn đều hoạt động như nhau.

Bộ điều phối thường thích hợp để quản lý phụ thuộc, lịch chạy, nạp bù và các bước kiểm tra. Với dịch vụ chạy dài hạn, còn cần cơ chế quản lý vòng đời dịch vụ, giám sát và khởi động lại phù hợp. Không nên dùng một tác vụ “đang chạy” vô thời hạn để thay thế toàn bộ thiết kế vận hành.

### 11.2. Các kiểm soát dùng chung

Dù chọn chế độ nào, nhóm vẫn cần:

- Quản lý phiên bản mã, cấu hình và thay đổi schema.
- Kiểm tra các quy tắc có ý nghĩa như khóa, mức chi tiết, đơn vị và đối soát.
- Ghi nhận nguồn gốc, phạm vi đầu vào và phiên bản logic tạo ra đầu ra.
- Theo dõi độ mới, phần việc tồn đọng, tỷ lệ lỗi và ảnh hưởng tới người dùng.
- Có quy trình thử lại, phục hồi, nạp bù và điều chỉnh dữ liệu.
- Quản lý quyền truy cập và thời hạn lưu giữ cho dữ liệu, log và trạng thái.

Đây là cách DataOps giúp việc phát triển và vận hành dữ liệu trở thành một quá trình có thể kiểm soát. Công cụ chỉ thực hiện một phần của quy trình này.

## 12. Bài tập lựa chọn và giải thích

### 12.1. Đề bài

Xét ba yêu cầu độc lập sau, không cộng dồn khối lượng giữa các tình huống:

**Tình huống A.** Một đối tác gửi tệp giao dịch của ngày trước lúc 03:00. Báo cáo cần sẵn sàng trước 08:00. Hiện tại đọc, kiểm tra, biến đổi và công bố mất 40 phút. Đối tác có thể gửi lại tệp sửa đổi; mỗi tệp có mã phiên bản.

**Tình huống B.** Dữ liệu đơn hàng đến liên tục. Người dùng muốn nhìn thấy thay đổi trong tối đa 3 phút ở điều kiện phục vụ đã thỏa thuận. Một thiết kế vi lô kích hoạt mỗi 60 giây, xử lý và công bố trong 20 giây khi không tồn đọng. Dashboard làm mới mỗi 30 giây. Chưa có số đo trong giờ cao điểm.

**Tình huống C.** Một hệ thống cần phát ra tín hiệu xử lý trong 2 giây từ khi giao dịch được nguồn xác nhận. Nguồn phát sự kiện liên tục. Quy tắc cần nhìn lại giao dịch của cùng khách hàng trong 10 phút gần nhất.

Với mỗi tình huống, hãy:

1. Chọn hướng xử lý ban đầu và giải thích bằng yêu cầu sử dụng.
2. Nêu điều chưa thể kết luận từ dữ kiện.
3. Đề xuất ít nhất hai kiểm soát về tính đúng hoặc vận hành.

### 12.2. Tự đối chiếu

**A:** Batch kích hoạt sau khi tệp hợp lệ và được xác nhận sẵn sàng là hướng tự nhiên. Khoảng 40 phút nằm trong cửa sổ từ 03:00 đến 08:00, nhưng còn phải dành thời gian phục hồi và xử lý tệp đến trễ. Cần quản lý phiên bản tệp, tránh cộng lặp khi đối tác gửi lại, kiểm tra tính đầy đủ và quy định cách thay thế kết quả đã công bố. Chưa thể kết luận độ tin cậy dài hạn chỉ từ thời gian một lần chạy.

**B:** Vi lô có thể là ứng viên. Theo mô hình đơn giản không tồn đọng, một thay đổi có thể đợi gần 60 giây, cộng 20 giây xử lý và công bố, rồi gần 30 giây chờ dashboard: khoảng **110 giây**, chưa kể thời gian từ nguồn đến nền tảng và các yếu tố khác. Con số này gợi ý khả năng đáp ứng 3 phút, chưa chứng minh được cam kết. Cần đo đầu cuối và giờ cao điểm, theo dõi phần việc tồn đọng, xử lý cập nhật hoặc gửi lại và kiểm tra dashboard đọc đúng phiên bản dữ liệu.

**C:** Luồng liên tục hoặc một giải pháp có độ trễ tương đương là hướng cần đánh giá. Quy tắc 10 phút theo khách hàng yêu cầu định nghĩa event time hay processing time, quản lý trạng thái theo khóa và chính sách dữ liệu đến trễ. Cần đo toàn đường đi từ xác nhận giao dịch đến phát tín hiệu, thử khi tải tăng, xác định cách phục hồi trạng thái và ngăn tín hiệu bị tạo trùng. Chỉ việc nguồn phát liên tục không chứng minh đích đáp ứng 2 giây.

## 13. Câu hỏi tự kiểm tra

- Vì sao chạy một job hàng phút chưa đủ để gọi hệ thống là phục vụ dữ liệu trong một phút?
- Một hệ thống streaming thực thi bằng micro-batch có mâu thuẫn về khái niệm không?
- Batch có thể xử lý tăng dần và gặp dữ liệu trễ như thế nào?
- Nếu giảm khoảng kích hoạt từ 60 giây xuống 5 giây, những chi phí và điểm nghẽn nào có thể tăng?
- Tại sao một tổng được cập nhật ngay có thể khác tổng của một lô chạy sau nhiều giờ?
- Khi checkpoint khôi phục thành công nhưng đích ghi đã nhận dữ liệu trước lỗi, cơ chế nào ngăn kết quả bị cộng lặp?

Lựa chọn chế độ xử lý bắt đầu từ thời điểm dữ liệu cần trở nên hữu ích và nghĩa của kết quả được công bố. Sau đó, Data Engineer thiết kế phạm vi xử lý, quy tắc thời gian, trạng thái, cách phục hồi và cơ chế quan sát để hệ thống thực sự đáp ứng nhu cầu đó.