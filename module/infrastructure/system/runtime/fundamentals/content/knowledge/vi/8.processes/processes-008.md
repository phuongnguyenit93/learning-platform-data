# Chờ tiến trình con, thu nhận kết quả và thu hồi thông tin kết thúc

## 1. Vì sao chương trình phải chờ và thu nhận kết quả của tiến trình con?

Một chương trình có thể tạo ra tiến trình khác để thực hiện một công việc riêng: chạy công cụ chuyển đổi tệp, gọi chương trình xử lý dữ liệu, thực thi một tác vụ nền hoặc khởi động thành phần hỗ trợ. Khi tiến trình con kết thúc, tiến trình tạo ra nó thường cần biết **công việc đã hoàn tất chưa, kết quả ra sao và tài nguyên quản lý tiến trình có thể được thu hồi chưa**.

Trong module **RUNTIME_FUNDAMENTALS**, runtime là các cơ chế và dịch vụ phục vụ vòng đời thực thi của **chương trình và phần mềm nói chung**, không gắn với riêng một ngôn ngữ lập trình. Bài này tập trung vào mô hình tiến trình và trách nhiệm giữa ứng dụng, runtime, hệ điều hành và môi trường vận hành. API cụ thể có thể khác nhau theo nền tảng.

Ví dụ, một chương trình quản lý sao lưu tạo tiến trình con để nén một thư mục. Chương trình cha cần:

1. Khởi chạy công việc con với đầu vào và quyền phù hợp.
2. Tiếp tục làm việc khác hoặc chờ công việc hoàn tất.
3. Thu nhận mã kết thúc và thông tin cần thiết để biết nén thành công hay thất bại.
4. Thu hồi handle hoặc thông tin trạng thái mà hệ điều hành giữ lại.
5. Quyết định có tiếp tục quy trình sao lưu, thử lại hay báo lỗi.

Nếu chương trình chỉ tạo tiến trình rồi bỏ qua kết quả, nó có thể báo sao lưu thành công dù tiến trình nén thất bại. Nếu nó chờ sai cách, tiến trình cha có thể bị treo hoặc làm đầy bộ đệm I/O. Nếu không thu nhận trạng thái kết thúc theo cơ chế nền tảng yêu cầu, tài nguyên quản lý tiến trình có thể bị giữ lại lâu hơn cần thiết.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao tiến trình tạo ra tiến trình con thường cần thu nhận trạng thái kết thúc.
- Phân biệt chờ đồng bộ, kiểm tra không chặn và chờ bất đồng bộ.
- Diễn giải mã kết thúc và nguyên nhân tiến trình dừng theo hợp đồng nền tảng.
- Giải thích khái niệm zombie và reaping trong một số hệ thống, đồng thời phân biệt với việc đóng handle trên nền tảng khác.
- Thiết kế cách chờ nhiều tiến trình, đọc pipe và thu hồi tài nguyên mà tránh deadlock.

## 2. Vòng đời của tiến trình con và thông tin kết thúc

Một tiến trình con thường được tạo bởi một tiến trình đang chạy. Quan hệ cha-con và thời gian tồn tại của quan hệ đó phụ thuộc hệ điều hành. Trong nhiều hệ thống, tiến trình cha có thể chờ tiến trình con và lấy kết quả khi con kết thúc; một số môi trường còn cung cấp cơ chế theo dõi tiến trình thông qua handle hoặc đối tượng quản lý.

Mô hình khái niệm:

~~~text
Tiến trình cha
     |
     | yêu cầu tạo tiến trình con
     v
Tiến trình con được khởi chạy
     |
     +---- thực hiện công việc ----+
     |                             |
     v                             v
Tiến trình con còn chạy       Tiến trình con kết thúc
     |                             |
     |                             v
     |                      Hệ thống lưu kết quả
     |                      và thông tin kết thúc
     |                             |
     +---------- chờ / nhận sự kiện+
                                   |
                                   v
                         Tiến trình cha thu nhận
                         trạng thái kết thúc
                                   |
                                   v
                         Thu hồi tài nguyên quản lý
~~~

Sơ đồ giản lược các chi tiết khác nhau giữa nền tảng. Có hệ thống giữ một bản ghi kết thúc tối thiểu cho tới khi cha thu nhận; có hệ thống yêu cầu cha đóng handle sau khi đã đọc trạng thái; có môi trường quản lý vòng đời tiến trình qua một đối tượng hoặc dịch vụ khác.

### 2.1. Tiến trình kết thúc và kết quả được thu nhận là hai mốc khác nhau

Khi tiến trình con dừng thực thi, CPU không còn chạy mã của tiến trình đó. Tuy nhiên, thông tin về việc kết thúc có thể vẫn được hệ thống giữ lại để tiến trình cha đọc. **Kết thúc thực thi không đồng nghĩa mọi thông tin quản lý đã được thu hồi ngay lập tức.**

Tiến trình cha có thể cần chờ hoặc nhận một sự kiện để biết rằng kết quả đã sẵn sàng. Sau đó nó đọc trạng thái, giải phóng handle hoặc thực hiện thao tác thu nhận theo API của nền tảng.

### 2.2. Không phải mọi chương trình đều có một tiến trình cha còn sống

Tiến trình cha có thể kết thúc trước tiến trình con. Hệ điều hành có thể chuyển việc quản lý tiến trình mồ côi sang một tiến trình hệ thống hoặc cơ chế giám sát khác. Vì vậy, không nên giả định chương trình tạo ra tiến trình con sẽ luôn tồn tại đủ lâu để thu nhận kết quả.

Nếu công việc cần được theo dõi lâu dài, có thể cần một bộ quản lý dịch vụ, hàng đợi công việc hoặc hệ thống điều phối có vòng đời độc lập với tiến trình khởi chạy ban đầu.

## 3. Chờ tiến trình con là gì?

**Chờ tiến trình con** là thao tác mà tiến trình cha tạm dừng hoặc đăng ký chờ cho đến khi tiến trình con đạt một trạng thái xác định, thường là kết thúc. Cơ chế này giúp cha đồng bộ với công việc con và thu nhận kết quả đúng thời điểm.

Tùy nền tảng, chờ có thể:

- **Chặn (blocking):** lời gọi chưa trả về cho đến khi có tiến trình phù hợp kết thúc hoặc sự kiện chờ xảy ra.
- **Không chặn (non-blocking):** kiểm tra trạng thái hiện tại; nếu chưa có kết quả thì trả về ngay.
- **Chờ có thời hạn:** đợi trong một khoảng thời gian tối đa, sau đó trả về trạng thái hết thời hạn nếu con vẫn đang chạy.
- **Bất đồng bộ (asynchronous):** đăng ký callback, future, promise hoặc sự kiện để chương trình tiếp tục công việc khác trong lúc chờ.

### 3.1. Chờ một tiến trình con cụ thể

Nếu cha chỉ cần kết quả của một tiến trình con, nó có thể chờ đúng tiến trình đó:

~~~text
child = startProcess(task)

result = waitFor(child)

if result.exitStatus indicates success:
    continueWorkflow()
else:
    reportTaskFailure(result)

releaseProcessReference(child)
~~~

Đây là mã giả. Tên thao tác và cách biểu diễn kết quả chỉ mang tính minh họa. Một API thực tế có thể trả về mã kết thúc, đối tượng kết quả hoặc trạng thái cho biết đã hết thời hạn.

### 3.2. Kiểm tra mà không chặn

Đôi khi cha cần tiếp tục cập nhật giao diện, xử lý yêu cầu khác hoặc giám sát nhiều công việc:

~~~text
state = pollProcess(child)

if state is STILL_RUNNING:
    doOtherWork()
else if state is TERMINATED:
    result = collectTerminationInfo(child)
    handleResult(result)
    releaseProcessReference(child)
~~~

Không nên gọi poll trong một vòng lặp bận liên tục mà không nghỉ hoặc chờ sự kiện. Cách đó có thể tiêu tốn CPU dù không có tiến trình nào thay đổi trạng thái. Nếu nền tảng có cơ chế chờ sự kiện hoặc chờ có thời hạn, hãy ưu tiên cơ chế phù hợp với tải và yêu cầu phản hồi.

### 3.3. Chờ bất đồng bộ

Trong hệ thống có nhiều công việc đồng thời, chờ bất đồng bộ cho phép tiến trình cha tiếp tục xử lý việc khác:

~~~text
childTask = startProcessAsync(task)

registerCompletionHandler(childTask, function(result):
    handleResult(result)
    releaseProcessReference(childTask)
)

continueServingOtherRequests()
~~~

Callback hoặc handler cần có quy tắc xử lý lỗi, hủy và vòng đời tài nguyên rõ ràng. Nếu cha kết thúc trước khi handler chạy, kết quả có thể cần được bàn giao cho một thành phần quản lý khác.

## 4. Chờ một con, bất kỳ con nào hay toàn bộ con?

Chương trình cha có thể quản lý một hoặc nhiều tiến trình con. Chiến lược chờ cần phù hợp với quan hệ giữa các công việc.

| Nhu cầu | Cách chờ thường dùng | Khi phù hợp |
| --- | --- | --- |
| Chờ một công việc cụ thể | Chờ handle hoặc định danh của tiến trình đó | Kết quả của con này quyết định bước tiếp theo. |
| Nhận con nào kết thúc trước | Chờ bất kỳ tiến trình con nào có kết quả | Có nhiều công việc độc lập; cần xử lý ngay khi một công việc hoàn tất. |
| Chờ tất cả công việc | Theo dõi từng con và hoàn tất khi tất cả có kết quả | Có bước tổng hợp cần kết quả của toàn bộ nhóm. |
| Chờ một nhóm có giới hạn thời gian | Chờ đến deadline, sau đó áp dụng chính sách còn lại | Quy trình cần kết thúc trong một ngân sách thời gian. |
| Chờ theo sự kiện | Dùng notification hoặc callback | Ứng dụng cần duy trì khả năng đáp ứng trong lúc công việc con chạy. |

### 4.1. Không giả định thứ tự kết thúc bằng thứ tự khởi chạy

Nếu cha khởi chạy A trước B, B vẫn có thể kết thúc trước A. Thời gian thực thi phụ thuộc tải CPU, I/O, lập lịch, tài nguyên và hành vi của công việc.

Nếu dùng một API chờ tiến trình cụ thể, cha có thể chặn lâu ở A dù B đã hoàn tất. Nếu cần thu kết quả sớm nhất, dùng cơ chế nhận bất kỳ con nào kết thúc hoặc theo dõi sự kiện từ nhiều tiến trình.

### 4.2. Thu nhận từng kết quả để tránh giữ trạng thái quá lâu

Với một nhóm tiến trình lớn, đợi tất cả cùng kết thúc rồi mới thu nhận kết quả có thể giữ nhiều thông tin quản lý hơn cần thiết. Nếu API cho phép, hãy thu nhận mỗi tiến trình ngay khi nó kết thúc, ghi lại kết quả cần thiết và giải phóng tham chiếu tương ứng.

Tuy nhiên, việc thu nhận sớm phải bảo toàn thông tin mà bước tổng hợp cần dùng. Có thể lưu mã kết thúc, định danh công việc và thời điểm hoàn tất trong một cấu trúc kết quả riêng trước khi đóng handle.

## 5. Thu nhận trạng thái kết thúc

Khi tiến trình con kết thúc, tiến trình cha thường cần đọc một hoặc nhiều thông tin:

- **Mã kết thúc (exit status/code):** kết quả mà tiến trình con công bố khi hoàn tất.
- **Nguyên nhân kết thúc:** kết thúc bình thường, bị yêu cầu dừng, bị hệ thống kết thúc hoặc gặp một ngoại lệ/lỗi nghiêm trọng theo cơ chế nền tảng.
- **Thông tin định danh:** tiến trình hoặc công việc nào vừa kết thúc.
- **Thông tin thời gian:** thời điểm kết thúc hoặc thời lượng, nếu nền tảng và ứng dụng cung cấp.
- **Kết quả phụ:** dữ liệu trên stdout/stderr, tệp kết quả hoặc trạng thái lưu trữ do công việc tạo ra.

Không phải API nào cũng trả tất cả thông tin này trong cùng một cấu trúc. Một số nền tảng cung cấp mã kết thúc qua thao tác chờ và nguyên nhân dừng qua một trường hoặc sự kiện khác. Thông tin stdout/stderr cũng thường là các kênh riêng, không tự động trở thành một phần của mã kết thúc.

### 5.1. Mã kết thúc không phải kết quả nghiệp vụ đầy đủ

Mã kết thúc là tín hiệu gọn để tiến trình cha biết tiến trình con báo thành công hay thất bại theo quy ước của nó. Ví dụ phổ biến là mã 0 biểu thị thành công và mã khác 0 biểu thị lỗi hoặc trạng thái đặc biệt. Nhưng ý nghĩa chính xác do chương trình con và nền tảng quy định.

Một mã thành công không chứng minh dữ liệu đầu ra đã đúng nghiệp vụ nếu chương trình con định nghĩa sai hợp đồng. Ngược lại, một tiến trình có thể hoàn tất một phần hữu ích nhưng trả mã khác 0 để báo rằng có bản ghi lỗi. Cha cần hiểu hợp đồng kết quả của từng công cụ thay vì chỉ nhìn con số.

### 5.2. Phân biệt kết thúc bình thường và bị dừng bất thường

Một tiến trình có thể kết thúc theo nhiều cách:

| Cách kết thúc | Ý nghĩa | Điều cha cần cân nhắc |
| --- | --- | --- |
| **Hoàn tất bình thường** | Tiến trình đi đến đường kết thúc đã thiết kế và trả trạng thái | Đọc mã kết thúc và xác minh đầu ra cần thiết. |
| **Tự báo lỗi rồi thoát** | Tiến trình phát hiện lỗi và kết thúc theo quy ước | Dùng mã kết thúc và chẩn đoán để xác định nguyên nhân. |
| **Bị yêu cầu dừng** | Tiến trình nhận yêu cầu kết thúc từ cha hoặc bộ quản lý | Xem yêu cầu có được xử lý có kiểm soát hay không. |
| **Bị hệ thống kết thúc** | Hệ điều hành hoặc nền tảng chấm dứt tiến trình | Có thể không chạy được cleanup ở mức ứng dụng; cần đánh giá công việc dở dang. |
| **Lỗi nghiêm trọng/ngoại lệ không xử lý** | Cơ chế thực thi dừng tiến trình do lỗi không phục hồi | Thu nhận thông tin chẩn đoán nếu nền tảng cung cấp; không coi như kết thúc bình thường. |

Một số nền tảng biểu diễn việc bị dừng bằng tín hiệu, mã ngoại lệ hoặc trường trạng thái riêng. Không nên giả định mọi nguyên nhân đều được mã hóa thành một mã kết thúc thông thường giống nhau.
## 6. Thu hồi thông tin kết thúc và tài nguyên quản lý tiến trình

Sau khi tiến trình con kết thúc, hệ thống có thể vẫn giữ một số thông tin để cha hoặc thành phần quản lý đọc kết quả. **Thu nhận trạng thái kết thúc** và **giải phóng tham chiếu tới tiến trình** là các thao tác liên quan nhưng không phải lúc nào cũng là một thao tác duy nhất.

Mục tiêu là:

1. Đọc kết quả kết thúc khi hệ thống còn cung cấp.
2. Không để thông tin quản lý tiến trình tồn tại lâu hơn cần thiết.
3. Giải phóng handle hoặc đối tượng mà tiến trình cha đã mở.
4. Lưu lại những thông tin nghiệp vụ cần dùng sau khi tài nguyên hệ thống được thu hồi.

### 6.1. Zombie và reaping trong một số hệ thống kiểu Unix

Trong các hệ thống Unix-like có mô hình wait/reap truyền thống, tiến trình con đã kết thúc nhưng chưa được tiến trình cha thu nhận trạng thái có thể tồn tại dưới dạng **zombie**:

- Mã của tiến trình con không còn được thực thi.
- Phần lớn tài nguyên thực thi như không gian địa chỉ và các tài nguyên đang mở đã được hệ thống giải phóng khi tiến trình kết thúc.
- Một bản ghi tối thiểu trong bảng tiến trình vẫn được giữ để cha có thể lấy mã kết thúc và thông tin liên quan.
- Khi cha thực hiện thao tác wait phù hợp, bản ghi này được thu hồi; quá trình đó thường được gọi là **reaping**.

Zombie không phải tiến trình đang chạy ngầm và cũng không tiêu thụ CPU như một tiến trình hoạt động. Tuy vậy, nếu chương trình tạo rất nhiều tiến trình rồi không thu nhận trạng thái kết thúc, các bản ghi zombie có thể tích lũy và giữ các định danh tiến trình cho tới khi được xử lý.

Minh họa:

~~~text
Con đang chạy
     |
     v
Con kết thúc
     |
     v
Hệ thống giữ bản ghi kết thúc
     |
     +---- cha chưa wait ----> zombie (trong mô hình áp dụng)
     |
     +---- cha wait/reap ----> bản ghi được thu hồi
~~~

Đây là hành vi gắn với một số mô hình hệ điều hành, không phải trạng thái phổ quát của mọi runtime hay mọi nền tảng. Cách cấu hình xử lý tiến trình con mồ côi hoặc tự động thu nhận cũng có thể thay đổi chi tiết hành vi.

### 6.2. Handle và đối tượng tiến trình trên các nền tảng khác

Một số nền tảng, chẳng hạn Windows, cung cấp **process object** và handle để tham chiếu tiến trình. Khi tiến trình kết thúc, đối tượng có thể tiếp tục tồn tại trong khi còn handle mở; chương trình có thể chờ handle ở trạng thái đã báo hiệu, lấy thông tin kết thúc rồi đóng handle.

Ở mô hình này, đóng handle là thao tác giải phóng tham chiếu của chương trình tới đối tượng hệ thống. Nó không đồng nghĩa với việc “reap zombie” theo nghĩa Unix. Cần phân biệt:

- **Tiến trình đã kết thúc:** mã không còn chạy.
- **Đối tượng/handle còn được tham chiếu:** hệ thống vẫn giữ thông tin cần thiết theo quy tắc nền tảng.
- **Handle được đóng:** tham chiếu của chương trình được giải phóng; hệ thống có thể thu hồi đối tượng khi không còn tham chiếu nào cần thiết.

Vì vậy, khi xây dựng phần mềm đa nền tảng, hãy dùng khái niệm chung là **thu nhận kết quả và giải phóng tài nguyên quản lý tiến trình**, sau đó ánh xạ sang wait/reap, wait/close handle hoặc cơ chế tương ứng.

### 6.3. Ai chịu trách nhiệm thu nhận?

Nếu ứng dụng trực tiếp tạo tiến trình con, nó thường phải có chính sách theo dõi và thu nhận. Nếu một runtime, thư viện hoặc bộ quản lý công việc tạo tiến trình thay ứng dụng, trách nhiệm có thể thuộc thành phần đó. Cần tránh tình trạng cả ứng dụng và thư viện cùng cố thu nhận một kết quả hoặc không thành phần nào nhận trách nhiệm.

Một hợp đồng quản lý tiến trình nên xác định:

- Thành phần nào sở hữu handle hoặc định danh tiến trình.
- Ai chờ và đọc trạng thái kết thúc.
- Ai đóng handle hoặc thu nhận bản ghi kết thúc.
- Điều gì xảy ra nếu chủ sở hữu kết thúc trước tiến trình con.
- Kết quả nào cần lưu lại cho bước tiếp theo.

## 7. Chờ tiến trình con và pipe I/O: nguy cơ deadlock

Một lỗi phổ biến là **chờ tiến trình con kết thúc trong khi không đọc dữ liệu mà nó đang ghi ra pipe**.

Pipe thường có dung lượng bộ đệm hữu hạn. Nếu tiến trình con ghi stdout hoặc stderr nhiều hơn dung lượng còn trống, nó có thể bị chặn cho tới khi tiến trình cha đọc bớt dữ liệu. Nếu cha lại chờ con kết thúc trước khi đọc, hai bên không thể tiến triển.

### 7.1. Một tình huống deadlock điển hình

~~~text
Tiến trình cha                         Tiến trình con
     |                                      |
     | start child                         |
     |------------------------------------->|
     |                                      |
     | wait for child exit                  | ghi nhiều dữ liệu
     | (không đọc pipe)                     |
     |                                      v
     |                               pipe buffer đầy
     |                                      |
     |                               write bị chặn
     |                                      |
     |<---------- chờ nhau ---------------->|
~~~

Con không thể kết thúc vì đang bị chặn khi ghi; cha không đọc dữ liệu vì đang chờ con kết thúc. Đây là deadlock do thứ tự phối hợp I/O và wait.

### 7.2. Cách phối hợp đúng

Một số cách xử lý:

- Đọc stdout và stderr trong khi tiến trình con còn chạy, có thể bằng hai luồng đọc hoặc một cơ chế multiplexing I/O.
- Chuyển đầu ra vào tệp nếu không cần xử lý trực tiếp trong bộ nhớ.
- Nếu chỉ cần một phần thông tin, giới hạn đầu ra hoặc thiết kế giao thức để con không ghi vô hạn.
- Khi dùng pipe riêng cho stdout và stderr, bảo đảm cả hai đều được tiêu thụ; chỉ đọc một pipe vẫn có thể làm pipe còn lại đầy.

Mã giả:

~~~text
child = startProcess(
    command,
    stdout = PIPE,
    stderr = PIPE
)

startReader(child.stdout, collectStandardOutput)
startReader(child.stderr, collectDiagnostics)

result = waitFor(child)
joinReaderTasks()
saveExitStatus(result)
releaseProcessReference(child)
~~~

Reader cần có giới hạn bộ nhớ hoặc chính sách ghi ra tệp nếu đầu ra lớn. Không nên gom vô hạn mọi byte vào một danh sách trong RAM chỉ để tránh deadlock.

### 7.3. Đóng đầu pipe không còn dùng

Khi tiến trình cha tạo pipe, các đầu đọc/ghi có thể được kế thừa hoặc sao chép sang tiến trình khác. Nếu một bản sao của đầu ghi vẫn mở, bên đọc có thể không nhận EOF dù tiến trình dự kiến gửi dữ liệu đã kết thúc. Nếu một đầu đọc còn mở nhưng không có ai tiêu thụ, bên ghi có thể bị chặn khi bộ đệm đầy.

Vì vậy, phải đóng những đầu pipe mà mỗi tiến trình không sử dụng và xác định rõ ai sở hữu đầu đọc/ghi. Đây là một phần của quản lý vòng đời tài nguyên, không chỉ là chi tiết cú pháp I/O.

## 8. Hủy tiến trình con và xử lý kết thúc có kiểm soát

Đôi khi tiến trình cha không thể hoặc không muốn chờ vô hạn. Công việc con có thể chạy quá thời hạn, không còn cần thiết hoặc cần dừng khi ứng dụng cha đóng.

Một quy trình dừng có kiểm soát thường gồm:

1. Gửi yêu cầu dừng hoặc tín hiệu hủy theo giao thức mà con hỗ trợ.
2. Cho con một khoảng thời gian hữu hạn để hoàn tất công việc và giải phóng tài nguyên.
3. Tiếp tục đọc đầu ra cần thiết và chờ trạng thái kết thúc.
4. Nếu quá thời hạn, áp dụng biện pháp cưỡng chế kết thúc mà nền tảng hỗ trợ.
5. Thu nhận kết quả kết thúc và giải phóng handle/bản ghi tiến trình.

Không phải mọi nền tảng đều có cùng khái niệm graceful shutdown hoặc cùng loại tín hiệu. Một số chỉ cung cấp thao tác terminate; một số cho phép gửi thông điệp ứng dụng, tín hiệu hoặc yêu cầu hủy có thể bị từ chối.

### 8.1. Yêu cầu dừng không đồng nghĩa tiến trình đã dừng

Một yêu cầu hủy thường chỉ là **đề nghị hoặc lệnh gửi tới hệ thống**. Tiến trình con có thể cần thời gian để xử lý; nó cũng có thể không phản hồi nếu đang kẹt, bị lỗi hoặc không hỗ trợ cơ chế dừng đó.

Sau khi gửi yêu cầu, cha vẫn cần chờ hoặc kiểm tra trạng thái để xác nhận kết thúc. Không nên đóng mọi tham chiếu và giả định công việc đã dừng nếu hệ thống còn cho biết tiến trình đang chạy.

### 8.2. Hủy có thể làm công việc hoàn tất một phần

Nếu con đang ghi tệp, cập nhật dữ liệu hoặc gửi yêu cầu từ xa, việc dừng giữa chừng có thể để lại kết quả chưa hoàn chỉnh. Cha cần biết:

- Tác vụ có tạo ra dữ liệu tạm hay trạng thái trung gian không.
- Có thể chạy lại an toàn không.
- Cần xóa hoặc khôi phục tài nguyên nào.
- Có thao tác bên ngoài nào đã được chấp nhận và không thể hoàn tác không.

Không phải lúc nào cưỡng chế kết thúc cũng cho phép chạy cleanup trong tiến trình con. Những bảo đảm quan trọng cần được thiết kế trước, ví dụ ghi tệp tạm rồi công bố sau khi hoàn tất, giao dịch có tính nguyên tử hoặc khóa chống trùng ở dịch vụ nhận.

## 9. Quản lý nhiều tiến trình con

Một tiến trình cha có thể tạo một nhóm con để xử lý nhiều phần công việc. Khi đó, ngoài việc chờ, nó còn cần quản lý số lượng, giới hạn tài nguyên, kết quả từng con và chính sách khi một con thất bại.

Ví dụ:

~~~text
children = startTasks(inputPartitions)
results = []

while children is not empty:
    completed = waitForAny(children)
    result = collectTerminationInfo(completed)
    results.add(result)
    releaseProcessReference(completed)

    if result indicates fatal failure:
        requestCancellationOfRemaining(children)

for child in children:
    waitWithinShutdownDeadline(child)
    collectIfTerminated(child)
    releaseProcessReference(child)

return aggregate(results)
~~~

Đây là mã giả cho một chính sách cụ thể: thu nhận từng con khi hoàn tất, và yêu cầu dừng các con còn lại khi có lỗi nghiêm trọng. Một ứng dụng khác có thể cho phép các tác vụ độc lập tiếp tục, hoặc thu nhận mọi kết quả trước khi quyết định thất bại toàn bộ.

### 9.1. Giới hạn số tiến trình đang hoạt động

Tạo quá nhiều tiến trình cùng lúc có thể gây:

- Cạnh tranh CPU và bộ nhớ.
- Cạn handle, descriptor hoặc tài nguyên hệ thống khác.
- Tăng thời gian chuyển ngữ cảnh.
- Làm quá tải ổ lưu trữ, mạng hoặc dịch vụ mà các con cùng truy cập.
- Tạo quá nhiều kết quả kết thúc cần thu nhận.

Một bộ quản lý công việc nên đặt giới hạn số con đồng thời dựa trên tài nguyên và đặc tính công việc. Không nên mặc định càng nhiều tiến trình thì tổng thời gian càng ngắn.

### 9.2. Kết quả từng phần và chính sách lỗi

Khi có nhiều con, cần xác định:

- Một con thất bại có làm toàn bộ nhóm thất bại không?
- Có chấp nhận kết quả một phần không?
- Có thử lại công việc con thất bại không, và thử lại có an toàn không?
- Những con còn chạy có được phép hoàn tất hay phải hủy?
- Kết quả tổng hợp cần lưu mã kết thúc, nguyên nhân lỗi và đầu ra nào?

Nếu tác vụ có tác dụng phụ, thử lại không có kiểm soát có thể tạo kết quả trùng. Dùng mã định danh công việc ổn định hoặc cơ chế idempotency phù hợp với hệ thống nhận.

## 10. Quan hệ cha-con, tiến trình mồ côi và vòng đời bộ quản lý

Quan hệ cha-con mô tả nguồn gốc tạo tiến trình trong hệ điều hành hoặc runtime. Nhưng quan hệ đó không bảo đảm cha sẽ luôn sống lâu hơn con hoặc luôn là thành phần chịu trách nhiệm quản lý con đến cuối.

### 10.1. Cha kết thúc trước con

Khi cha kết thúc, hệ thống có thể:

- Chuyển tiến trình con sang một tiến trình quản lý khác.
- Giữ tiến trình con tiếp tục chạy như một công việc độc lập.
- Kết thúc con theo chính sách của nền tảng hoặc bộ quản lý dịch vụ.
- Yêu cầu cơ chế giám sát ngoài tiến trình tiếp nhận việc theo dõi.

Hành vi phụ thuộc hệ điều hành, cách tạo tiến trình, nhóm tiến trình, job object, session hoặc chính sách của bộ quản lý. Không nên giả định “cha chết thì mọi con tự động chết” hoặc “con luôn tiếp tục chạy”.

### 10.2. Công việc cần sống lâu hơn tiến trình khởi chạy

Nếu công việc phải tồn tại qua việc đóng terminal, khởi động lại giao diện hoặc kết thúc tiến trình yêu cầu, nên dùng cơ chế quản lý có vòng đời riêng:

- Bộ quản lý dịch vụ hoặc hệ điều phối.
- Hàng đợi công việc và worker độc lập.
- Dịch vụ nền nhận yêu cầu rồi tự theo dõi trạng thái.
- Một tiến trình supervisor có trách nhiệm giám sát và thu nhận các tiến trình con.

Trong mô hình này, chương trình khởi chạy ban đầu có thể chỉ gửi yêu cầu và nhận mã định danh công việc. Kết quả được thu nhận qua API hoặc kho trạng thái thay vì chờ một tiến trình con trực tiếp.

## 11. Ví dụ xuyên suốt: chương trình cha chạy công cụ nén

Giả sử một ứng dụng sao lưu tạo tiến trình con để nén thư mục. Ứng dụng cần biết tệp kết quả có thể sử dụng hay không.

### 11.1. Hợp đồng giữa cha và con

| Nội dung | Quy ước ví dụ |
| --- | --- |
| Đầu vào | Đường dẫn nguồn và đường dẫn tệp tạm do cha cung cấp |
| Đầu ra chính | Tệp nén được ghi vào vị trí tạm |
| Chẩn đoán | stdout/stderr hoặc log theo giao diện của công cụ |
| Kết quả | Mã kết thúc; mã thành công chỉ khi tệp nén hoàn tất theo hợp đồng |
| Thời hạn | Cha có deadline cho toàn bộ công việc |
| Hủy | Cha yêu cầu dừng có kiểm soát, sau đó có thể kết thúc cưỡng chế khi quá hạn |
| Công bố kết quả | Cha xác minh rồi mới đổi tên hoặc đánh dấu bản sao lưu hoàn tất |

### 11.2. Trình tự cha quản lý tiến trình con

~~~text
Kiểm tra cấu hình sao lưu
        |
        v
Tạo đường dẫn tệp tạm
        |
        v
Khởi chạy công cụ nén
        |
        v
Đọc stdout/stderr trong khi con chạy
        |
        v
Chờ con kết thúc hoặc deadline
        |
        v
Thu nhận mã kết thúc và nguyên nhân dừng
        |
        +---- thất bại / quá hạn ----> ghi lỗi, dọn tệp tạm
        |
        v
Xác minh tệp kết quả
        |
        v
Công bố bản sao lưu hoàn tất
        |
        v
Đóng handle và lưu kết quả công việc
~~~

Điểm đáng chú ý: cha không công bố bản sao lưu chỉ vì tiến trình con đã dừng. Nó cần kiểm tra mã kết thúc và điều kiện đầu ra theo hợp đồng. Nếu công cụ nén trả mã thành công nhưng tệp không tồn tại hoặc không hợp lệ, ứng dụng vẫn phải coi công việc chưa đạt.

### 11.3. Điều gì xảy ra nếu cha bị dừng?

Nếu ứng dụng sao lưu là tiến trình cha duy nhất và nó bị kết thúc, việc con tiếp tục chạy hay bị dừng phụ thuộc nền tảng và cách khởi chạy. Nếu yêu cầu là công việc phải tiếp tục độc lập, nên chuyển trách nhiệm cho supervisor hoặc dịch vụ quản lý có vòng đời riêng và có nơi lưu trạng thái công việc.

## 12. Cách thiết kế API quản lý tiến trình rõ ràng

Một lớp quản lý tiến trình trong ứng dụng nên biểu diễn rõ vòng đời và quyền sở hữu tài nguyên. Ví dụ, đối tượng công việc có thể có các trạng thái:

~~~text
CREATED
   |
   v
STARTING
   |
   v
RUNNING
   |
   +------> CANCELLING
   |            |
   v            v
EXITED <--------+
   |
   v
RESULT_COLLECTED
   |
   v
RELEASED
~~~

Đây là mô hình trạng thái minh họa. Một nền tảng có thể gộp một số trạng thái hoặc cung cấp sự kiện khác nhau. Tuy nhiên, phân biệt các mốc giúp tránh lỗi như:

- Chờ một tiến trình chưa được tạo thành công.
- Đọc mã kết thúc trước khi tiến trình thực sự kết thúc.
- Thu nhận kết quả hai lần nếu API chỉ cho phép một lần.
- Đóng handle trong khi một tác vụ khác vẫn đang chờ trên handle đó.
- Quên giải phóng tham chiếu sau khi đã thu nhận kết quả.

Một API tốt cũng cần xác định rõ:

- Chờ vô hạn hay có deadline.
- Hủy là yêu cầu mềm hay kết thúc cưỡng chế.
- Ai đọc stdout/stderr và ai đóng pipe.
- Kết quả có thể được lấy một lần hay nhiều lần.
- Khi lỗi khởi chạy, tài nguyên nào đã được cấp và ai phải giải phóng.
- Khi chủ sở hữu kết thúc, ai tiếp nhận công việc còn chạy.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Tạo con nhưng không theo dõi kết quả | Không biết công việc thành công hay thất bại; có thể giữ bản ghi kết thúc | Có một chủ sở hữu chịu trách nhiệm chờ và thu nhận. |
| Chờ vô hạn không có chính sách timeout | Cha có thể treo mãi khi con không phản hồi | Đặt deadline hoặc chính sách chờ theo yêu cầu nghiệp vụ. |
| Chờ con trước khi đọc pipe | Deadlock khi pipe đầy | Đọc đồng thời hoặc chuyển đầu ra vào tệp. |
| Chỉ đọc stdout, bỏ quên stderr | Con có thể bị chặn khi stderr đầy | Tiêu thụ cả hai kênh hoặc chuyển hướng rõ ràng. |
| Đóng handle quá sớm | Không lấy được trạng thái hoặc làm tác vụ chờ thất bại | Đóng sau khi hoàn tất mọi thao tác chờ/thu nhận cần thiết. |
| Nhiều thành phần cùng thu nhận | Một thành phần có thể mất kết quả hoặc gặp lỗi do đã được thu nhận | Xác định quyền sở hữu duy nhất hoặc API chia sẻ kết quả an toàn. |
| Không thu nhận zombie trong hệ thống cần wait/reap | Bản ghi tiến trình kết thúc tích lũy | Dùng wait phù hợp hoặc cơ chế tự thu nhận có chủ đích. |
| Hủy con nhưng không xác nhận kết thúc | Công việc có thể vẫn chạy và giữ tài nguyên | Chờ xác nhận kết thúc, rồi thu nhận và giải phóng. |
| Thử lại công việc có tác dụng phụ mà không chống trùng | Dữ liệu hoặc giao dịch bị tạo lặp | Thiết kế idempotency và khôi phục công việc dở dang. |
| Giả định cha chết thì con tự chết | Công việc có thể tiếp tục ngoài dự kiến hoặc bị mất ngoài ý muốn | Quy định rõ chính sách vòng đời và dùng supervisor khi cần. |

## 14. Kiểm thử hành vi chờ và thu nhận

Một bài kiểm thử quản lý tiến trình nên bao gồm nhiều đường kết thúc, không chỉ trường hợp con hoàn tất thành công:

1. Con kết thúc ngay với mã thành công.
2. Con kết thúc với mã thất bại và có chẩn đoán.
3. Con bị dừng bởi yêu cầu hủy.
4. Con bị hệ thống kết thúc bất thường.
5. Con chạy lâu hơn deadline.
6. Nhiều con kết thúc theo thứ tự khác với thứ tự khởi chạy.
7. Con ghi lượng dữ liệu lớn ra stdout và stderr.
8. Consumer đóng pipe trước khi con ghi xong.
9. Cha đóng hoặc kết thúc khi con vẫn còn chạy.
10. Có nhiều lần khởi chạy và thu nhận liên tiếp để phát hiện handle hoặc bản ghi kết thúc bị giữ lại.
11. Một công việc được thử lại sau lỗi để xác minh không tạo tác dụng phụ trùng.
12. Tiến trình con không khởi chạy được, chẳng hạn do thiếu quyền hoặc tạo tác không tương thích.

Khi kiểm thử, cần quan sát cả **kết quả nghiệp vụ**, **mã kết thúc**, **nguyên nhân dừng**, **đầu ra**, **thời gian chờ** và **tài nguyên quản lý còn lại**. Chỉ xác nhận rằng hàm wait đã trả về là chưa đủ.

## 15. Ghi nhớ cốt lõi

Khi một chương trình tạo tiến trình con, nó thường cần một cơ chế để **chờ hoặc nhận sự kiện kết thúc, thu nhận kết quả và giải phóng thông tin quản lý tiến trình**.

- Chờ có thể chặn, không chặn, có thời hạn hoặc bất đồng bộ.
- Mã kết thúc và nguyên nhân dừng giúp xác định cách công việc kết thúc; chúng cần được diễn giải theo hợp đồng của chương trình và nền tảng.
- Trong một số hệ thống Unix-like, con đã kết thúc nhưng chưa được wait có thể tồn tại dưới dạng zombie cho tới khi được reaping; các nền tảng khác có cơ chế handle/đối tượng tiến trình và giải phóng tham chiếu khác.
- Khi dùng pipe, phải đọc đầu ra trong lúc con chạy để tránh deadlock do bộ đệm đầy.
- Hủy tiến trình cần xác nhận kết thúc, thu nhận kết quả và xử lý tác dụng phụ có thể đã xảy ra.
- Với nhiều tiến trình con, cần giới hạn đồng thời, thu nhận từng kết quả và quy định rõ chính sách khi một công việc thất bại.

Những nguyên tắc này mô tả cách chương trình và môi trường thực thi phối hợp vòng đời tiến trình, **độc lập với một ngôn ngữ lập trình cụ thể**.
