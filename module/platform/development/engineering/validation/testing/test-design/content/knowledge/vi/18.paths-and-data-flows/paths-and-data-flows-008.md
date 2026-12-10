# Đường đi qua exception handler, finally và cleanup

Một thao tác nghiệp vụ có thể đi qua nhiều bước trước khi hoàn tất: mở tệp, lấy kết nối, giữ tài nguyên, gọi dịch vụ, ghi dữ liệu và trả kết quả. Nếu một bước phát sinh exception, chương trình phải quyết định nơi xử lý lỗi, lỗi có được chuyển đổi hay tiếp tục lan truyền, và những tài nguyên đã mở cần được giải phóng như thế nào. Đường đi lỗi vì thế có thể khác đáng kể so với luồng thành công.

Khi thiết kế test case, cần theo dõi toàn bộ đường đi qua **exception handler**, **finally** và **cleanup**. Exception handler quyết định cách phản ứng với lỗi; finally là đoạn xử lý được chạy khi luồng rời khỏi cấu trúc try/catch theo quy tắc của ngôn ngữ; cleanup giải phóng tài nguyên hoặc đưa hệ thống về trạng thái an toàn. Một test chỉ xác minh loại exception trả về có thể bỏ sót kết nối chưa đóng, reservation chưa được giải phóng hoặc lỗi ban đầu bị lỗi cleanup che khuất.

Bài học này tập trung vào cách mô hình hóa đường đi bình thường và đường đi lỗi, chọn điểm gây lỗi có kiểm soát, kiểm tra thứ tự xử lý và xác minh trạng thái cuối. Mỗi kỳ vọng phải dựa trên hợp đồng của ngôn ngữ, framework và nghiệp vụ đang kiểm thử, vì chi tiết exception và cleanup có thể khác nhau giữa các nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt exception, exception handler, finally và cleanup.
- Mô tả quá trình exception lan truyền qua các hàm và khối xử lý lồng nhau.
- Thiết kế test cho luồng thành công, lỗi được bắt, lỗi được chuyển đổi và lỗi tiếp tục lan truyền.
- Kiểm tra finally được thực thi đúng trong các đường thoát bình thường và bất thường.
- Xác minh tài nguyên được giải phóng đúng thứ tự và đúng số lần.
- Phân tích trường hợp cleanup cũng phát sinh lỗi và cách bảo toàn lỗi ban đầu.
- Phân biệt cleanup kỹ thuật với hành động bù trừ nghiệp vụ.
- Thiết kế fault injection cho lỗi tại từng ranh giới quan trọng.
- Kiểm tra timeout, cancellation và xử lý bất đồng bộ theo hợp đồng.
- Duy trì truy vết từ quy tắc lỗi đến test case và bằng chứng.

## 1. Các khái niệm cần phân biệt

### 1.1. Exception

Exception là cơ chế biểu diễn một tình huống bất thường làm thay đổi luồng xử lý thông thường. Exception có thể được tạo bởi chương trình, runtime, thư viện hoặc thành phần bên ngoài.

Ví dụ:

- Không tìm thấy bản ghi.
- Không đủ quyền truy cập.
- Kết nối cơ sở dữ liệu bị mất.
- Dịch vụ thanh toán trả về lỗi.
- Dữ liệu không hợp lệ khi phân tích.
- Hết thời gian chờ hoặc thao tác bị hủy.

Không phải mọi kết quả nghiệp vụ không thành công đều nhất thiết phải là exception. Một số API biểu diễn từ chối nghiệp vụ bằng kết quả hoặc kiểu dữ liệu lỗi. Test cần dựa trên hợp đồng thực tế thay vì mặc định mọi trường hợp lỗi đều ném exception.

### 1.2. Exception handler

Exception handler là đoạn mã tiếp nhận một loại exception để thực hiện hành động đã định:

- Khôi phục và tiếp tục xử lý nếu có thể.
- Chuyển exception kỹ thuật thành lỗi nghiệp vụ hoặc lỗi API có ý nghĩa.
- Ghi log, audit hoặc bổ sung ngữ cảnh.
- Thực hiện hành động bù trừ nếu một tác dụng phụ đã xảy ra.
- Ném lại exception để tầng gọi cao hơn xử lý.

Handler cần bắt đúng phạm vi lỗi. Bắt một loại lỗi quá rộng có thể che giấu lỗi lập trình hoặc biến một lỗi nghiêm trọng thành kết quả thành công giả. Ngược lại, không bắt lỗi cần xử lý tại tầng hiện tại có thể khiến tài nguyên không được giải phóng hoặc phản hồi không đúng hợp đồng.

### 1.3. finally

finally là khối xử lý gắn với try/catch trong một số ngôn ngữ. Theo ngữ nghĩa thông thường, khối này được chạy khi luồng rời khỏi cấu trúc try/catch, dù đường đi kết thúc bình thường, return hay exception được ném ra.

finally thường được dùng để:

- Đóng tệp, socket hoặc kết nối.
- Nhả khóa hoặc semaphore.
- Dừng timer hoặc worker tạm.
- Xóa tệp tạm và dữ liệu trung gian.
- Giải phóng tài nguyên được giữ trong phạm vi xử lý.

Chi tiết thực thi phụ thuộc ngôn ngữ và runtime. finally không thể bảo đảm chạy khi tiến trình bị chấm dứt đột ngột, máy mất điện hoặc runtime bị dừng cưỡng bức. Với tác vụ bất đồng bộ, cancellation và việc dừng tiến trình cần được kiểm tra theo hợp đồng cụ thể.

### 1.4. Cleanup

Cleanup là công việc đưa tài nguyên hoặc trạng thái tạm về trạng thái được phép sau khi thao tác kết thúc. Cleanup có thể nằm trong finally, destructor, scope guard, hàm defer, cơ chế tự động quản lý tài nguyên hoặc một bước xử lý riêng.

Ví dụ:

- Đóng file handle sau khi đọc.
- Trả connection về connection pool.
- Hủy reservation tạm nếu thanh toán thất bại.
- Xóa thư mục làm việc tạm.
- Nhả khóa sau khi cập nhật dữ liệu.

Cleanup kỹ thuật và bù trừ nghiệp vụ có mục tiêu khác nhau. Đóng kết nối là cleanup kỹ thuật; hoàn tiền sau khi giao dịch đã được thu là hành động bù trừ nghiệp vụ. Không giả định finally có thể tự hoàn tác một giao dịch đã xảy ra ở hệ thống bên ngoài.

## 2. Mô hình đường đi qua try, catch và finally

Một cấu trúc xử lý lỗi có thể có các đường đi chính:

1. **Thành công:** try hoàn tất và finally chạy trước khi hàm tiếp tục hoặc trả về.
2. **Lỗi được bắt:** exception phát sinh trong try, handler phù hợp tiếp nhận, sau đó finally chạy.
3. **Lỗi được chuyển đổi:** handler tạo exception khác có ý nghĩa hơn, thường giữ exception ban đầu làm nguyên nhân, rồi exception mới tiếp tục lan truyền.
4. **Lỗi được ném lại:** handler ghi nhận hoặc bổ sung ngữ cảnh rồi ném lại exception.
5. **Lỗi không được bắt tại tầng hiện tại:** exception tiếp tục lan lên stack gọi; finally của các phạm vi đã rời khỏi vẫn được xử lý theo ngữ nghĩa ngôn ngữ.
6. **Lỗi trong handler:** một exception mới phát sinh trong catch; finally tương ứng vẫn cần được xem xét.
7. **Lỗi trong finally hoặc cleanup:** thao tác dọn dẹp thất bại và có thể ảnh hưởng đến kết quả đang được trả về hoặc exception đang lan truyền.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A[Bắt đầu try] --> B[Thực hiện thao tác]
    B --> C{Có exception?}
    C -- Không --> D[Đường đi bình thường]
    C -- Có --> E{Có handler phù hợp?}
    E -- Có --> F[Chạy catch handler]
    E -- Không --> G[Đánh dấu exception tiếp tục lan truyền]
    F --> H[Chuyển tới finally]
    D --> H
    G --> H
    H --> I[Cleanup]
    I --> J{Cleanup thành công?}
    J -- Có --> K[Tiếp tục hoặc trả kết quả]
    J -- Không --> L[Áp dụng chính sách lỗi cleanup]
    L --> M[Trả lỗi hoặc lan truyền theo hợp đồng]
~~~

Sơ đồ chỉ mô tả ý tưởng. Nếu handler ném exception mới, luồng sẽ tiếp tục lan truyền sau khi finally hoàn tất. Nếu cleanup cũng lỗi, kết quả cuối phụ thuộc quy tắc của ngôn ngữ và cách mã xử lý exception thứ cấp.

### 2.1. Exception propagation và stack unwinding

Khi một exception không được xử lý tại hàm hiện tại, runtime thường tìm handler phù hợp ở tầng gọi tiếp theo. Trong quá trình rời khỏi các phạm vi gọi hàm, các cơ chế cleanup gắn với từng phạm vi có thể được thực thi. Quá trình này thường được gọi là stack unwinding.

Ví dụ:

~~~text
controller()
  -> enrollmentService()
       -> paymentGateway()
            -> throw PaymentTimeout
~~~

Nếu paymentGateway không bắt PaymentTimeout, lỗi có thể lan lên enrollmentService. Tầng service có thể đối soát giao dịch, chuyển lỗi thành trạng thái đang xử lý hoặc ném lại. Controller có thể ánh xạ lỗi thành phản hồi API. Các khối finally/cleanup ở những phạm vi đã thoát cần được kiểm tra theo thứ tự thực thi thực tế.

### 2.2. Handler phù hợp và thứ tự bắt lỗi

Một handler chỉ nên xử lý loại exception mà nó có thể đưa ra quyết định đúng. Khi có nhiều handler, quy tắc chọn handler phụ thuộc ngôn ngữ:

- Trong Java và một số ngôn ngữ có catch theo kiểu, handler cho lớp exception cụ thể thường phải đứng trước handler cho lớp cha; nếu không, handler cụ thể có thể không bao giờ được tới.
- Trong JavaScript, một catch nhận exception rồi mã bên trong tự kiểm tra kiểu hoặc thuộc tính để quyết định cách xử lý.
- Các ngôn ngữ khác có thể dùng pattern matching, bộ lọc exception hoặc cơ chế lỗi riêng.

Không áp dụng thứ tự của một ngôn ngữ cho ngôn ngữ khác. Hãy xác định handler nào được chọn cho từng loại lỗi trong runtime của dự án.

## 3. Thiết kế test cho từng đường đi

Trước khi viết test, liệt kê các điểm có thể phát sinh exception và kết quả mong đợi tại từng tầng.

| Đường đi | Tình huống | Kết quả cần kiểm tra |
|---|---|---|
| Bình thường | Không có lỗi trong try | Kết quả thành công; finally/cleanup chạy đúng |
| Bắt và khôi phục | Handler xử lý lỗi có thể phục hồi | Kết quả khôi phục đúng; cleanup hoàn tất |
| Bắt và chuyển đổi | Lỗi kỹ thuật được ánh xạ thành lỗi nghiệp vụ | Loại lỗi, mã lỗi, cause và thông điệp theo hợp đồng |
| Ném lại | Handler bổ sung log rồi ném lại | Lỗi tiếp tục tới đúng tầng; không mất nguyên nhân |
| Không có handler cục bộ | Lỗi lan lên tầng gọi | Handler ở tầng trên được chọn; cleanup các tầng đã thoát chạy |
| Lỗi trong catch | Bản thân handler thất bại | Lỗi mới được xử lý hoặc lan truyền theo hợp đồng |
| Lỗi trong cleanup | Đóng tài nguyên thất bại | Lỗi cleanup được ghi nhận; lỗi chính không bị mất ngoài chủ đích |

### 3.1. Luồng thành công

Test luồng thành công phải xác minh:

- Kết quả nghiệp vụ đúng.
- finally được thực thi theo hợp đồng.
- Mỗi tài nguyên được giải phóng đúng một lần.
- Không có exception ngoài dự kiến.
- Không có trạng thái tạm bị bỏ quên.

Đừng chỉ xác minh rằng hàm trả về thành công. Một hàm có thể trả kết quả đúng nhưng vẫn để connection đang mở hoặc khóa chưa được nhả.

### 3.2. Exception được bắt và khôi phục

Ví dụ, dịch vụ có thể thử đọc dữ liệu từ cache; nếu cache không khả dụng thì chuyển sang nguồn chính. Test cần xác minh:

- Đúng loại lỗi cache kích hoạt fallback.
- Lỗi không thuộc nhóm được phép fallback vẫn được báo ra.
- Nguồn chính chỉ được gọi theo chính sách.
- Kết quả trả về lấy từ nguồn đúng.
- Tài nguyên của cache được giải phóng.
- Không ghi nhận thành công giả nếu cả hai nguồn đều thất bại.

### 3.3. Exception được chuyển đổi

Một tầng có thể chuyển lỗi kỹ thuật thành lỗi nghiệp vụ hoặc lỗi API. Ví dụ, lỗi từ nhà cung cấp thanh toán được ánh xạ thành PaymentUnavailable.

Test nên kiểm tra:

- Loại exception hoặc mã lỗi mới.
- Mã nghiệp vụ và HTTP status nếu có.
- Exception gốc được giữ làm cause khi hợp đồng yêu cầu.
- Ngữ cảnh như payment ID hoặc correlation ID được giữ an toàn.
- Thông tin nhạy cảm không bị lộ trong phản hồi công khai.
- finally và cleanup vẫn chạy trước khi lỗi rời khỏi phạm vi.

Không chỉ so sánh thông điệp hiển thị; thông điệp có thể thay đổi theo ngôn ngữ hoặc phiên bản. Ưu tiên kiểm tra loại lỗi, mã ổn định và cấu trúc cause.

### 3.4. Exception tiếp tục lan truyền

Nếu tầng hiện tại không thể xử lý lỗi, nó nên để lỗi lan tới tầng có đủ ngữ cảnh. Test cần xác minh:

- Exception đến đúng handler ở tầng trên.
- Không có handler tổng quát nuốt lỗi trước đó.
- Cleanup của tầng hiện tại đã hoàn tất.
- Stack trace hoặc cause không bị mất theo hợp đồng.
- Không có tác dụng phụ nghiệp vụ giả như ghi danh thành công.

## 4. finally và các đường thoát

finally thường được dùng để đảm bảo cleanup được thực hiện khi rời khỏi try/catch. Các đường thoát quan trọng cần xem xét:

| Cách rời khỏi try/catch | finally có chạy theo ngữ nghĩa thông thường? | Điều cần xác minh |
|---|---|---|
| Đi hết try bình thường | Có | Cleanup chạy trước khi tiếp tục |
| return trong try | Có | Cleanup chạy trước khi giá trị trả về hoàn tất |
| Exception được catch | Có | Cleanup chạy sau handler phù hợp |
| Exception không được catch tại tầng này | Có khi stack unwinding bình thường | Cleanup chạy trước khi lỗi lan qua tầng gọi |
| return trong catch | Có | Cleanup chạy trước khi hàm trả về |
| Exception mới trong catch | Có | Cleanup vẫn được xử lý khi rời cấu trúc |
| finally tự ném exception | finally đã bắt đầu chạy | Kết quả lỗi cuối có thể thay đổi theo ngữ nghĩa ngôn ngữ |
| Tiến trình bị dừng cưỡng bức | Không được bảo đảm | Cần cơ chế phục hồi ngoài finally nếu nghiệp vụ yêu cầu |

### 4.1. Test finally với return

Một lỗi dễ bị bỏ sót là kiểm tra return trong try mà không xác minh finally đã chạy. Có thể dùng fake hoặc spy cho thao tác cleanup để ghi nhận số lần gọi.

Ví dụ giả mã:

~~~text
function readValue():
    resource = openResource()
    try:
        return resource.read()
    finally:
        resource.close()
~~~

Test cần xác minh:

- read trả dữ liệu đúng thì close được gọi đúng một lần.
- read ném exception thì close vẫn được gọi.
- Nếu openResource thất bại trước khi trả resource, không gọi close trên một resource chưa được tạo.
- Nếu close thất bại, lỗi cleanup được xử lý theo chính sách.

### 4.2. Tránh return hoặc throw không chủ đích trong finally

Trong một số ngôn ngữ, return hoặc throw từ finally có thể thay thế kết quả return đang chờ hoặc che exception ban đầu. Ví dụ trong Java, một return trong finally có thể làm mất exception đang lan truyền; một exception mới trong finally cũng có thể trở thành lỗi quan sát được cuối cùng.

Đây thường là cấu trúc khó hiểu và dễ gây lỗi. Test nên phát hiện nếu mã vô tình:

- Trả về thành công dù try đã thất bại.
- Che exception gốc bằng lỗi cleanup.
- Bỏ qua lỗi nghiệp vụ do finally tạo ra kết quả khác.

Ưu tiên không đặt return hoặc throw tùy tiện trong finally. Nếu ngôn ngữ có cơ chế ghi nhận exception thứ cấp, dùng cơ chế đó để bảo toàn thông tin lỗi chính.

### 4.3. Giới hạn bảo đảm của finally

finally không phải cơ chế phục hồi sau mọi dạng sự cố. Nếu tiến trình bị kill cưỡng bức, runtime crash, máy mất điện hoặc môi trường thực thi bị dừng mà không có stack unwinding, finally có thể không chạy.

Nếu nghiệp vụ yêu cầu tài nguyên hoặc trạng thái được phục hồi sau khi tiến trình chết, cần cơ chế bền vững như lease có thời hạn, transaction recovery, outbox, job dọn dẹp định kỳ hoặc quy trình đối soát. Test cho các tình huống này cần mô phỏng khởi động lại hoặc mất tiến trình ở cấp tích hợp/hệ thống.

## 5. Cleanup tài nguyên và thứ tự thực hiện

Cleanup phải được kiểm tra theo loại tài nguyên và vòng đời thực tế.

| Tài nguyên | Cleanup mong đợi | Bằng chứng |
|---|---|---|
| File handle | Đóng sau khi hoàn tất hoặc thất bại | Spy, trạng thái handle hoặc thao tác mở lại |
| Database connection | Đóng hoặc trả về pool | Pool metric, mock verify hoặc kiểm tra số connection |
| Lock/semaphore | Nhả khi rời phạm vi | Thread khác lấy được lock; trạng thái lock |
| Temporary file | Xóa hoặc giữ theo chính sách | Kiểm tra đường dẫn và nội dung |
| Reservation tạm | Xác nhận, giải phóng hoặc hết hạn | Trạng thái reservation và sức chứa |
| Timer/background task | Hủy hoặc chờ kết thúc | Trạng thái task, callback và log |
| Transaction | Commit hoặc rollback theo kết quả | Trạng thái dữ liệu và transaction log |

### 5.1. Cleanup đúng một lần

Một số tài nguyên không an toàn nếu đóng nhiều lần; một số API cho phép close idempotent. Test phải theo hợp đồng của loại tài nguyên:

- Cleanup được gọi ít nhất một lần khi đã acquire thành công.
- Cleanup không được gọi nếu acquisition thất bại trước khi có tài nguyên.
- Cleanup không bị gọi hai lần do catch và finally cùng xử lý.
- Nếu close có thể gọi lặp an toàn, vẫn kiểm tra số lần gọi nếu hợp đồng yêu cầu đúng một lần.

### 5.2. Thứ tự cleanup

Khi nhiều tài nguyên phụ thuộc nhau, thứ tự giải phóng có thể quan trọng. Thông thường tài nguyên được acquire sau cùng sẽ được giải phóng trước, tương tự thứ tự ngược của stack.

Ví dụ:

1. Mở transaction.
2. Lấy connection.
3. Mở cursor.
4. Đọc dữ liệu.
5. Đóng cursor.
6. Trả connection.
7. Commit hoặc rollback transaction theo hợp đồng.

Thứ tự thực tế phụ thuộc cách quản lý tài nguyên và transaction. Test cần xác minh thứ tự được yêu cầu, đặc biệt khi việc đóng tài nguyên con cần tài nguyên cha vẫn còn hoạt động.

### 5.3. Acquisition thất bại giữa chừng

Giả sử chương trình lấy connection thành công nhưng mở cursor thất bại. Cleanup cần đóng connection đã lấy được; không có cursor thành công để đóng. Nếu có nhiều tài nguyên, test lần lượt làm lỗi ở từng điểm acquisition để xác minh chỉ những tài nguyên thực sự được tạo mới được giải phóng.

Không chỉ kiểm tra trường hợp tất cả tài nguyên đều được tạo thành công. Lỗi giữa chừng là nơi thường xuất hiện rò rỉ.

## 6. Cleanup cũng có thể thất bại

Cleanup là mã thực thi thật và có thể ném exception. Ví dụ, đóng file có thể lỗi I/O; trả connection về pool có thể thất bại; xóa tệp tạm có thể bị từ chối quyền.

Khi có lỗi chính và lỗi cleanup cùng xảy ra, cần chính sách xác định lỗi nào là lỗi chính và lỗi nào là lỗi thứ cấp.

| Tình huống | Kỳ vọng cần xác nhận |
|---|---|
| Thao tác chính thành công, cleanup thất bại | Kết quả có bị coi là thất bại không; lỗi cleanup được báo hoặc ghi nhận thế nào |
| Thao tác chính thất bại, cleanup thành công | Lỗi chính tiếp tục được trả hoặc lan truyền |
| Thao tác chính thất bại, cleanup cũng thất bại | Bảo toàn lỗi chính và lưu thông tin lỗi cleanup theo hợp đồng |
| Nhiều cleanup cùng thất bại | Ghi nhận đầy đủ lỗi thứ cấp; tiếp tục cleanup các tài nguyên còn lại nếu có thể |

### 6.1. Không để lỗi cleanup che mất lỗi ban đầu

Giả sử thao tác đọc dữ liệu ném ReadFailure, sau đó close ném CloseFailure. Nếu CloseFailure thay thế hoàn toàn ReadFailure, người vận hành có thể mất nguyên nhân thực sự khiến thao tác thất bại.

Một thiết kế tốt cần giữ được lỗi chính và ghi nhận lỗi cleanup như thông tin thứ cấp, theo cơ chế của ngôn ngữ hoặc framework. Ví dụ, Java try-with-resources có thể gắn exception phát sinh khi đóng tài nguyên vào danh sách suppressed exceptions khi một exception khác đã xảy ra trong thân try. Các ngôn ngữ khác có cơ chế khác; cần kiểm tra đúng semantics của nền tảng.

Test cần xác minh:

- Lỗi chính vẫn có thể nhận diện được.
- Lỗi cleanup được giữ lại hoặc ghi log theo hợp đồng.
- Không có lỗi thứ cấp nào bị bỏ qua mà không có chủ đích.
- Cleanup các tài nguyên còn lại vẫn tiếp tục nếu chính sách yêu cầu.

### 6.2. Nhiều tài nguyên và lỗi đóng

Với nhiều tài nguyên, hãy tạo test để từng thao tác đóng có thể thất bại:

- Tài nguyên cuối cùng đóng lỗi.
- Tài nguyên ở giữa đóng lỗi.
- Nhiều thao tác đóng cùng lỗi.
- Lỗi trong thân try và một hoặc nhiều lỗi đóng cùng xảy ra.

Nếu dùng cơ chế tự động quản lý tài nguyên, kiểm tra thứ tự đóng và cách lưu suppressed exception theo tài liệu runtime. Không giả định mọi ngôn ngữ đều tự động đóng tài nguyên theo thứ tự ngược hoặc giữ lỗi thứ cấp giống Java.

## 7. Cleanup kỹ thuật và bù trừ nghiệp vụ

Cleanup kỹ thuật giải phóng tài nguyên tạm trong phạm vi xử lý. Bù trừ nghiệp vụ khôi phục hoặc điều chỉnh tác động đã được ghi nhận ở hệ thống nghiệp vụ.

Ví dụ ghi danh khóa học có phí:

| Bước | Tác động | Khi bước sau thất bại |
|---|---|---|
| Giữ chỗ | Reservation tạm làm giảm chỗ khả dụng | Giải phóng reservation |
| Gửi yêu cầu thanh toán | Nhà cung cấp có thể đã nhận yêu cầu | Đối soát trước khi gửi lại |
| Thu tiền thành công | Tài khoản đã bị ghi nợ | Có thể cần hoàn tiền theo chính sách |
| Xác nhận ghi danh | Ghi danh hoạt động | Có thể cần hủy ghi danh hoặc giữ trạng thái chờ xử lý |
| Cấp quyền | Người học có thể truy cập khóa học | Thu hồi quyền nếu nghiệp vụ yêu cầu |

Không thể dùng finally để giả định rằng một khoản tiền đã thu ở hệ thống ngoài sẽ tự động được hoàn lại. Bù trừ thường cần trạng thái bền vững, retry, idempotency và đối soát.

### 7.1. Test hành động bù trừ

Khi một tác dụng phụ đã xảy ra trước khi lỗi xuất hiện, test cần xác minh:

- Bản ghi hoặc giao dịch gốc được nhận diện bằng ID ổn định.
- Hành động bù trừ được tạo đúng một lần hoặc idempotent theo hợp đồng.
- Trạng thái cuối phản ánh rõ đã bù trừ, đang chờ hoặc cần xử lý thủ công.
- Không cấp quyền hoặc báo thành công khi nghiệp vụ chưa hoàn tất.
- Retry không tạo khoản thu, hoàn tiền hoặc thao tác trùng.

Đây là test tích hợp hoặc test quy trình phân tán; một unit test của finally không đủ chứng minh toàn bộ bù trừ đã hoàn tất.

## 8. Fault injection để kiểm tra đường đi lỗi

Fault injection là cách chủ động tạo lỗi tại một điểm được kiểm soát để kiểm tra handler và cleanup. Có thể dùng fake, mock, stub, hook kiểm thử hoặc môi trường sandbox.

### 8.1. Chọn điểm gây lỗi

Với mỗi bước có thể thất bại, ghi:

- Điểm thực thi.
- Loại lỗi cần tạo.
- Tài nguyên đã được acquire trước điểm lỗi.
- Tác dụng phụ đã xảy ra.
- Handler mong đợi.
- Cleanup hoặc bù trừ cần chạy.
- Trạng thái cuối và bằng chứng.

Ví dụ cho quy trình đọc tệp:

| Điểm gây lỗi | Tài nguyên đã có | Kết quả cần kiểm tra |
|---|---|---|
| Mở tệp thất bại | Chưa có handle | Không gọi close |
| Đọc tệp thất bại | Handle đã mở | Handler đúng; handle được đóng |
| Parse dữ liệu thất bại | Handle đã mở; dữ liệu đã đọc | Lỗi parse được báo; handle được đóng |
| Đóng tệp thất bại | Handle đã mở | Lỗi cleanup được ghi nhận theo hợp đồng |
| Ghi kết quả thất bại sau khi đọc | Handle đã mở; dữ liệu trung gian có thể tồn tại | Không để trạng thái kết quả dở dang; cleanup hoàn tất |

### 8.2. Fault injection có tính quyết định

Test lỗi nên tái tạo được. Tránh phụ thuộc vào mất mạng ngẫu nhiên hoặc thời gian thực không ổn định nếu có thể mô phỏng lỗi qua interface.

Ví dụ:

- Fake repository ném DatabaseUnavailable ở lần gọi thứ hai.
- Mock gateway trả PaymentTimeout sau khi ghi nhận đã nhận request.
- Fake resource ném CloseFailure khi close được gọi.
- Clock giả lập hết hạn reservation.
- Hook kiểm thử làm consumer thất bại trước khi xác nhận message.

Nếu lỗi phụ thuộc thời gian hoặc concurrency, dùng barrier, latch hoặc cơ chế đồng bộ phù hợp để tạo đúng điểm cạnh tranh.

### 8.3. Không mock mất chính hành vi cần kiểm tra

Nếu mục tiêu là xác minh finally gọi close, có thể dùng fake resource ghi nhận close. Nếu mục tiêu là xác minh connection pool thực sự trả connection về pool, cần thêm test tích hợp với pool thật hoặc môi trường tương đương.

Mock mọi tầng có thể chứng minh mã gọi đúng interface nhưng không chứng minh runtime, driver hoặc thư viện thực hiện cleanup đúng. Chọn cấp test theo rủi ro của hành vi.

## 9. Kiểm tra cancellation, timeout và tác vụ bất đồng bộ

Trong hệ thống bất đồng bộ, luồng xử lý có thể kết thúc do cancellation hoặc timeout thay vì exception thông thường.

Các tình huống cần xem xét:

- Người dùng hủy yêu cầu khi thao tác đang chạy.
- Request timeout trong khi dịch vụ bên ngoài có thể đã xử lý.
- Worker bị hủy khi đang giữ tài nguyên.
- Task con thất bại trong khi task cha đang chờ.
- Cancellation xảy ra trong lúc cleanup.

### 9.1. Cancellation có đi qua finally không?

Điều này phụ thuộc runtime và cách cancellation được biểu diễn. Trong nhiều mô hình async có structured unwinding, cancellation được truyền như một luồng thoát bất thường và finally/cleanup có cơ hội chạy. Tuy nhiên, việc dừng tiến trình cưỡng bức hoặc runtime bị kết thúc vẫn không bảo đảm cleanup.

Test phải xác định:

- Cancellation được truyền bằng exception, token hay trạng thái riêng.
- finally có chạy khi task bị hủy không.
- Cleanup có được phép chạy không bị hủy giữa chừng hay không.
- Tác vụ con được chờ kết thúc hay bị bỏ lại.
- Trạng thái nghiệp vụ chuyển sang Cancelled, Pending hoặc cần đối soát.

### 9.2. Timeout không luôn đồng nghĩa thao tác chưa xảy ra

Một timeout có thể chỉ có nghĩa là caller không nhận được phản hồi đúng hạn. Dịch vụ bên ngoài vẫn có thể đã xử lý yêu cầu.

Test cần xác minh:

- Không tạo request trùng khi retry.
- Có mã idempotency hoặc định danh để tra cứu trạng thái.
- Cleanup tài nguyên cục bộ hoàn tất.
- Tác động nghiệp vụ chưa rõ được đối soát.
- Không báo thất bại chắc chắn khi trạng thái thực tế chưa được xác định.

### 9.3. Cleanup bất đồng bộ

Nếu cleanup trả về Promise, Future hoặc Task, phải chờ nó hoàn tất theo hợp đồng trước khi kết luận trạng thái cuối. Một finally không await thao tác cleanup bất đồng bộ có thể khiến hàm kết thúc trước khi cleanup xong.

Test nên kiểm tra:

- Cleanup được bắt đầu.
- Cleanup được await hoặc theo dõi đúng.
- Lỗi cleanup được quan sát và xử lý.
- Không còn task cleanup chạy nền sau khi test kết thúc ngoài chủ đích.

## 10. Ví dụ xuyên suốt: đọc dữ liệu và giải phóng tài nguyên

Giả sử một dịch vụ đọc dữ liệu khóa học từ nguồn lưu trữ, phân tích nội dung rồi trả kết quả. Tài nguyên được mở trước khi đọc và phải được đóng dù đọc hoặc phân tích thành công hay thất bại.

### 10.1. Mã giả

~~~text
function loadCourse(courseId):
    resource = openCourseFile(courseId)
    try:
        content = resource.read()
        course = parseCourse(content)
        validateCourse(course)
        return course
    catch ParseError as error:
        raise InvalidCourseData(cause = error)
    finally:
        resource.close()
~~~

Giả sử hợp đồng quy định:

- Không tìm thấy tệp được chuyển thành CourseNotFound trước khi resource được tạo.
- Lỗi parse được chuyển thành InvalidCourseData và giữ nguyên nguyên nhân.
- Lỗi đọc hoặc lỗi I/O khác được lan truyền dưới dạng lỗi lưu trữ đã định nghĩa.
- Resource đã mở phải được đóng trên mọi đường thoát bình thường hoặc exception.
- Nếu close lỗi cùng lúc với lỗi chính, lỗi chính phải vẫn nhận diện được và lỗi close được ghi nhận như lỗi thứ cấp.

Đây là chính sách minh họa. Hệ thống thực tế cần xác định loại exception, mã lỗi và cách lưu lỗi thứ cấp.

### 10.2. Ma trận test

| Mã test | Điểm gây lỗi | Kết quả chính | Cleanup mong đợi |
|---|---|---|---|
| TC-EX-01 | Không có lỗi | Trả đối tượng khóa học hợp lệ | Close đúng một lần |
| TC-EX-02 | Mở tệp thất bại | CourseNotFound | Không close resource chưa được tạo |
| TC-EX-03 | Đọc tệp thất bại | StorageReadError hoặc lỗi theo hợp đồng | Close resource đã mở |
| TC-EX-04 | Parse thất bại | InvalidCourseData, giữ cause ParseError | Close resource đã mở |
| TC-EX-05 | Validate thất bại | ValidationError theo hợp đồng | Close resource đã mở |
| TC-EX-06 | Close thất bại sau khi đọc thành công | Lỗi cleanup được báo theo chính sách | Ghi nhận close failure |
| TC-EX-07 | Parse và close cùng thất bại | Lỗi parse vẫn là lỗi chính; lỗi close là thứ cấp | Cleanup được thử và lỗi thứ cấp được giữ |

### 10.3. Test chi tiết cho lỗi parse

**Tiền điều kiện**

- Fake storage trả về resource hợp lệ.
- Resource trả nội dung sai định dạng.
- close có thể được theo dõi và không lỗi.

**Thực hiện**

1. Gọi loadCourse với courseId thử nghiệm.
2. Resource được mở thành công.
3. read trả nội dung không hợp lệ.
4. parse phát sinh ParseError.
5. Handler chuyển thành InvalidCourseData.
6. finally gọi close.

**Kết quả cần xác minh**

- Caller nhận InvalidCourseData.
- Cause là ParseError theo hợp đồng.
- close được gọi đúng một lần.
- Không có đối tượng Course hợp lệ được trả về.
- Không để resource ở trạng thái đang mở.

### 10.4. Test khi cleanup cũng thất bại

**Tiền điều kiện**

- read trả nội dung sai định dạng.
- parse phát sinh ParseError.
- close phát sinh CloseFailure.

**Kết quả cần xác minh**

- Lỗi parse vẫn có thể nhận diện theo chính sách.
- CloseFailure được lưu trong suppressed exception, error metadata hoặc log phù hợp với nền tảng.
- Không có kết quả thành công giả.
- Không có tài nguyên khác bị bỏ qua nếu quy trình quản lý nhiều tài nguyên.

Nếu runtime không hỗ trợ suppressed exception, nhóm phải xác định cơ chế lưu lỗi thứ cấp khác. Không áp dụng giả định của Java cho các nền tảng khác.

## 11. Cách viết test case cho exception và cleanup

Một test case nên có các trường:

| Trường | Nội dung |
|---|---|
| Mã và tên | Định danh duy nhất và đường đi cần kiểm tra |
| Quy tắc nguồn | Yêu cầu, hợp đồng lỗi hoặc quy tắc cleanup |
| Điểm gây lỗi | Lệnh gọi hoặc ranh giới tạo exception |
| Loại lỗi | Exception, cancellation hoặc timeout |
| Tiền điều kiện | Tài nguyên nào đã được acquire; tác dụng phụ nào đã xảy ra |
| Handler mong đợi | Handler tại tầng nào được chọn |
| Luồng lan truyền | Được bắt, chuyển đổi, ném lại hay tiếp tục lan truyền |
| finally/cleanup | Thao tác nào phải chạy, thứ tự và số lần |
| Kết quả chính | Exception hoặc kết quả trả về cuối cùng |
| Lỗi thứ cấp | Cách xử lý nếu cleanup cũng thất bại |
| Trạng thái cuối | Dữ liệu, tài nguyên và trạng thái nghiệp vụ |
| Bằng chứng | Spy, log, resource count, transaction, API hoặc event |

Mỗi test nên xác minh cả kết quả dương và âm:

- Dương: handler đúng được gọi, resource được đóng, lỗi được chuyển đổi đúng.
- Âm: handler không phù hợp không được gọi, không tạo ghi danh thành công, không giữ khóa hoặc connection sau khi kết thúc.

## 12. Đo độ bao phủ đường đi lỗi

Không chỉ đo số dòng trong catch hoặc finally đã được thực thi. Cần theo dõi những đường đi quan trọng:

| Chiều bao phủ | Câu hỏi |
|---|---|
| Handler coverage | Mỗi handler cần thiết đã được kích hoạt chưa? |
| Exception type coverage | Các loại exception quan trọng đã được thử chưa? |
| Propagation coverage | Lỗi được bắt, chuyển đổi, ném lại và lan truyền đúng chưa? |
| Finally coverage | finally đã chạy trên các đường thoát cần thiết chưa? |
| Cleanup coverage | Mỗi thao tác cleanup đã được thử khi thành công và khi thất bại chưa? |
| Acquisition-failure coverage | Lỗi ở từng bước mở tài nguyên đã được kiểm tra chưa? |
| Secondary-error coverage | Trường hợp lỗi chính và cleanup cùng lỗi đã được kiểm tra chưa? |
| Cancellation/timeout coverage | Đường đi bất đồng bộ và trạng thái chưa rõ đã được xử lý chưa? |
| State/side-effect coverage | Trạng thái và tác dụng phụ cuối có đúng không? |

Coverage của exception phụ thuộc công cụ và định nghĩa dự án. Một số công cụ đo catch block hoặc exception branch; một số không ghi nhận finally như một tiêu chí riêng. Hãy báo cáo rõ cách đo, phạm vi mã và các ngoại lệ được loại trừ.

### 12.1. Ưu tiên theo rủi ro

Ưu tiên test đường đi lỗi có thể gây:

- Rò rỉ connection, file handle, lock hoặc tài nguyên giới hạn.
- Ghi dữ liệu dở dang hoặc transaction không nhất quán.
- Thu tiền nhưng không xác nhận nghiệp vụ.
- Cấp quyền dù thao tác thất bại.
- Mất exception gốc khiến việc chẩn đoán khó khăn.
- Retry tạo tác dụng phụ trùng.
- Bỏ sót cleanup trong luồng cancellation hoặc timeout.

Đường đi hiếm gặp vẫn có thể có rủi ro cao. Tần suất thấp không phải lý do duy nhất để loại khỏi phạm vi.

## 13. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra exception trả về | Không phát hiện resource leak hoặc cleanup bị bỏ qua | Xác minh trạng thái và số lần cleanup |
| Chỉ test luồng thành công | Handler và finally trên đường lỗi chưa được kiểm tra | Fault injection tại từng ranh giới |
| Bắt exception quá rộng | Lỗi lập trình có thể bị biến thành kết quả bình thường | Bắt loại lỗi có thể xử lý và để lỗi khác lan truyền |
| Ném lỗi mới mà bỏ cause | Mất nguyên nhân ban đầu | Giữ cause hoặc metadata theo hợp đồng |
| Return trong finally | Có thể ghi đè kết quả hoặc che exception | Tránh điều khiển luồng từ finally |
| Cho rằng finally chạy cả khi tiến trình bị kill | Bỏ sót phục hồi sau crash | Dùng lease, recovery và cleanup bền vững |
| Giả định cleanup không thể lỗi | Lỗi thứ cấp có thể che lỗi chính | Test cleanup failure và bảo toàn lỗi gốc |
| Cleanup hai lần | Đóng tài nguyên lặp hoặc giải phóng sai | Kiểm tra ownership và số lần gọi |
| Không xử lý acquisition thất bại giữa chừng | Rò rỉ tài nguyên đã mở trước đó | Gây lỗi tại từng bước acquire |
| Dùng finally để hoàn tác giao dịch ngoài | Không khôi phục được tác động đã commit | Thiết kế bù trừ nghiệp vụ và đối soát |
| Xem timeout là thất bại chắc chắn | Retry có thể tạo giao dịch trùng | Đối soát bằng ID và idempotency |

## 14. Checklist rà soát exception handler, finally và cleanup

- [ ] Các điểm có thể phát sinh exception đã được liệt kê.
- [ ] Loại lỗi và handler phù hợp đã được xác định.
- [ ] Đường đi thành công, bị bắt, chuyển đổi, ném lại và lan truyền đã được xem xét.
- [ ] Thứ tự handler phù hợp với ngôn ngữ và runtime.
- [ ] finally được kiểm tra khi try hoàn tất bình thường.
- [ ] finally được kiểm tra khi return hoặc exception rời khỏi phạm vi.
- [ ] Các ngoại lệ khi tiến trình bị dừng cưỡng bức được phân biệt.
- [ ] Tài nguyên chỉ được cleanup sau khi acquire thành công.
- [ ] Mỗi cleanup chạy đúng số lần và đúng thứ tự.
- [ ] Lỗi tại từng bước acquisition được kiểm tra.
- [ ] Cleanup failure được kiểm tra riêng.
- [ ] Lỗi chính không bị lỗi cleanup che khuất ngoài chủ đích.
- [ ] Tài nguyên còn lại vẫn được xử lý khi một cleanup thất bại.
- [ ] Cleanup kỹ thuật được phân biệt với bù trừ nghiệp vụ.
- [ ] Timeout, cancellation và retry được kiểm tra theo hợp đồng.
- [ ] Trạng thái, tác dụng phụ và bằng chứng cuối được xác minh.
- [ ] Test case truy vết được đến yêu cầu và quy tắc lỗi.

## Kết luận

Thiết kế test cho đường đi qua exception handler, finally và cleanup cần theo dõi cả luồng điều khiển lẫn trạng thái tài nguyên. Handler phải xử lý đúng loại lỗi và giữ thông tin nguyên nhân; finally cần được kiểm tra trên các đường thoát bình thường và bất thường; cleanup phải giải phóng đúng tài nguyên, đúng thứ tự và có chính sách khi chính nó thất bại. Fault injection tại từng ranh giới, kiểm tra lỗi thứ cấp, cancellation, timeout và hành động bù trừ giúp phát hiện lỗi mà test luồng thành công không thể nhìn thấy. Kết quả coverage chỉ có ý nghĩa khi đi cùng oracle, bằng chứng và truy vết rõ ràng.
