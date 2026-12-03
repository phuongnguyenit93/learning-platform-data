# Chuyển quyền điều khiển vào ứng dụng và xác định trạng thái sẵn sàng

Một chương trình có thể đã được hệ thống nạp vào bộ nhớ và bắt đầu thực thi, nhưng điều đó chưa có nghĩa ứng dụng đã sẵn sàng phục vụ công việc. Giữa thời điểm hệ thống **chuyển quyền điều khiển vào mã ứng dụng** và thời điểm ứng dụng **đáp ứng được yêu cầu hợp lệ** còn có các bước khởi tạo, kiểm tra cấu hình, chuẩn bị tài nguyên và kết nối phụ thuộc.

Bài học thuộc chương **Khởi động** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Vì vậy, “entry point”, “runtime initialization” và “readiness” được trình bày theo nghĩa kiến trúc tổng quát; chi tiết cụ thể có thể khác giữa hệ điều hành, bộ nạp, chương trình chủ, firmware và loại ứng dụng.

## 1. Khởi động có nhiều mốc khác nhau

Khi người dùng mở ứng dụng hoặc bộ quản lý dịch vụ yêu cầu chạy một chương trình, ta thường nói ngắn gọn là “ứng dụng khởi động”. Nhưng thực tế có nhiều mốc:

1. **Được yêu cầu khởi chạy:** người dùng, supervisor, bộ lập lịch hoặc chương trình khác đưa ra yêu cầu.
2. **Được tạo và nạp:** hệ thống chuẩn bị ngữ cảnh thực thi, nạp mã và các thành phần cần thiết.
3. **Bắt đầu thực thi:** bộ nạp hoặc chương trình chủ chuyển quyền điều khiển đến điểm bắt đầu phù hợp.
4. **Khởi tạo ứng dụng:** mã khởi tạo thiết lập cấu hình, bộ nhớ, tài nguyên và các thành phần nghiệp vụ.
5. **Sẵn sàng:** ứng dụng đáp ứng các điều kiện tối thiểu để nhận loại công việc mà nó tuyên bố hỗ trợ.
6. **Hoạt động ổn định:** ứng dụng tiếp tục xử lý, theo dõi phụ thuộc và duy trì trạng thái vận hành.

Các mốc này không đồng nghĩa. Một tiến trình có thể tồn tại nhưng chưa chạy đến logic ứng dụng; một ứng dụng có thể đã vào hàm xử lý chính nhưng chưa mở được dịch vụ; một máy chủ có thể đã mở cổng nhưng chưa thể xử lý giao dịch vì cơ sở dữ liệu chưa sẵn sàng.

**Câu hỏi chính của bài:** hệ thống chuyển quyền điều khiển vào ứng dụng bằng cách nào, và ứng dụng dựa trên điều kiện nào để tuyên bố “tôi đã sẵn sàng”?

## 2. Từ yêu cầu khởi chạy đến điểm bắt đầu thực thi

Trên hệ điều hành có tiến trình, một đường khởi chạy phổ biến gồm các bước sau:

### 2.1. Hệ thống tiếp nhận yêu cầu và chuẩn bị ngữ cảnh

Một thành phần như shell, giao diện desktop, service manager hoặc supervisor yêu cầu chạy một tạo tác. Hệ điều hành xác định chương trình cần chạy và tạo hoặc thiết lập ngữ cảnh thực thi tương ứng.

Ngữ cảnh có thể bao gồm:

- Không gian địa chỉ và các vùng nhớ cần thiết.
- Thông tin định danh/quyền của tiến trình.
- Tham số dòng lệnh, biến môi trường và thư mục làm việc.
- Các handle hoặc tài nguyên được kế thừa nếu chính sách cho phép.
- Thông tin lập lịch và các thuộc tính giới hạn tài nguyên.

Không phải mọi hệ thống đều truyền tất cả dữ liệu theo cùng một cách. Chẳng hạn, một ứng dụng được mở qua chương trình chủ có thể nhận cấu hình thông qua API hoặc thông điệp khởi tạo thay vì tham số dòng lệnh.

### 2.2. Loader nạp image và chuẩn bị môi trường ban đầu

**Loader (bộ nạp)** là thành phần đưa tạo tác có thể thực thi vào ngữ cảnh chạy và chuẩn bị những tham chiếu cần thiết. Tùy nền tảng, công việc có thể bao gồm:

- Đọc metadata của định dạng executable hoặc image.
- Ánh xạ các vùng mã và dữ liệu vào không gian địa chỉ.
- Thiết lập quyền truy cập bộ nhớ phù hợp.
- Xử lý relocation và liên kết thư viện động cần thiết.
- Chuẩn bị stack ban đầu, tham số và thông tin môi trường.
- Thiết lập trạng thái ban đầu để CPU hoặc bộ thực thi có thể bắt đầu.

Loader có thể là một phần của hệ điều hành, một thành phần trong user space, firmware, bootloader hoặc chương trình chủ. Không nên mặc định mọi nền tảng đều có một tệp loader độc lập.

### 2.3. Chuyển quyền điều khiển tới entry point

Sau khi chuẩn bị xong những gì cần thiết, hệ thống chuyển quyền điều khiển tới **entry point** — điểm bắt đầu thực thi theo hợp đồng của tạo tác hoặc môi trường chủ.

Entry point là khái niệm rộng hơn tên hàm `main`. Trên một số nền tảng, loader bắt đầu tại một đoạn mã khởi động thấp cấp; đoạn này thiết lập thêm trạng thái rồi mới gọi logic ứng dụng. Trong chương trình được một host điều khiển, entry point có thể là callback hoặc giao diện khởi tạo mà host gọi. Trong firmware, điểm bắt đầu có thể gắn với reset vector hoặc quy trình khởi động thiết bị.

Vì thế, **“chuyển quyền điều khiển vào ứng dụng” không nhất thiết là nhảy thẳng vào hàm nghiệp vụ đầu tiên**. Có thể còn một lớp mã khởi động hoặc runtime initialization ở giữa.

## 3. Runtime initialization và điểm vào của ứng dụng

Sau khi quyền điều khiển được chuyển đến điểm bắt đầu thích hợp, các thành phần hỗ trợ runtime có thể cần chuẩn bị thêm trạng thái trước khi logic chính hoạt động.

Các công việc điển hình:

- Thiết lập cấu trúc dữ liệu toàn cục hoặc trạng thái nội bộ.
- Khởi tạo bộ cấp phát bộ nhớ, cơ chế xử lý lỗi hoặc hệ thống log.
- Chuẩn bị thư viện dùng chung và các thành phần được nạp động.
- Thiết lập luồng thực thi, bộ lập lịch tác vụ hoặc event loop nếu kiến trúc sử dụng chúng.
- Chạy các hook, constructor hoặc callback khởi tạo theo quy tắc của nền tảng.
- Chuyển tham số, môi trường và tài nguyên đã chuẩn bị tới ứng dụng.

Một số hệ thống thực hiện một phần công việc này trước khi entry point của ứng dụng được gọi; một số khác trì hoãn khởi tạo cho đến khi thành phần cụ thể được dùng lần đầu. Cũng có hệ thống để ứng dụng tự quản lý gần như toàn bộ quy trình.

### Ví dụ cấu trúc khởi động khái quát

```text
Hệ thống / chương trình chủ
    |
    | yêu cầu chạy tạo tác
    v
Loader / cơ chế khởi chạy
    |
    | nạp mã, ánh xạ vùng, xử lý tham chiếu,
    | chuẩn bị ngữ cảnh và tham số
    v
Điểm bắt đầu cấp thấp (nếu có)
    |
    | thiết lập trạng thái nền tảng
    v
Runtime initialization (nếu có)
    |
    | khởi tạo thành phần hỗ trợ thực thi
    v
Application entry point
    |
    | cấu hình, tài nguyên, phụ thuộc,
    | kiểm tra điều kiện phục vụ
    v
READY -> nhận và xử lý công việc
```

Đây là sơ đồ khái niệm. Một số bước có thể được gộp, đổi thứ tự hoặc do cùng một thành phần đảm nhiệm. Ví dụ một chương trình rất nhỏ có thể được nạp và bắt đầu trực tiếp mà không có runtime initialization đáng kể.

## 4. Entry point, main loop và readiness khác nhau thế nào?

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Entry point** | Quyền điều khiển bắt đầu ở đâu theo hợp đồng của nền tảng? | Điểm vào executable, callback khởi tạo của host, reset vector |
| **Runtime initialization** | Những thành phần hỗ trợ thực thi nào cần sẵn sàng trước logic ứng dụng? | Thiết lập bộ nhớ, thư viện, log, bộ điều phối |
| **Application initialization** | Ứng dụng cần chuẩn bị gì để thực hiện chức năng? | Đọc cấu hình, nạp luật, tạo pool kết nối |
| **Main loop / event loop** | Sau khi khởi tạo, ứng dụng điều phối công việc như thế nào? | Chờ sự kiện, lấy tác vụ, xử lý và tiếp tục |
| **Readiness** | Ứng dụng đã đáp ứng điều kiện để nhận công việc chưa? | Có cấu hình hợp lệ, tài nguyên bắt buộc và khả năng phục vụ |

Entry point là **mốc bắt đầu**, còn readiness là **một trạng thái đạt được sau quá trình chuẩn bị**. Main loop có thể đã chạy trong khi ứng dụng vẫn chưa sẵn sàng nhận yêu cầu bên ngoài. Chẳng hạn, event loop có thể đang chờ cấu hình được nạp hoặc một dịch vụ phụ thuộc kết nối xong.

## 5. Xác định trạng thái sẵn sàng

**Readiness** là trạng thái ứng dụng đáp ứng tập điều kiện được định nghĩa để nhận và xử lý một loại công việc. Điều kiện đó phải xuất phát từ chức năng thực tế, không chỉ từ việc tiến trình đã được tạo hoặc một cổng mạng đã mở.

Một bộ điều kiện readiness thường gồm:

### 5.1. Cấu hình và danh tính hợp lệ

- Đã đọc được cấu hình bắt buộc.
- Các giá trị nằm trong miền cho phép; không có tham số mâu thuẫn.
- Danh tính và quyền truy cập của ứng dụng được thiết lập đúng.
- Các khóa hoặc thông tin xác thực cần thiết đã được cung cấp an toàn.

Nếu thiếu một cấu hình bắt buộc, ứng dụng nên báo trạng thái khởi tạo thất bại hoặc chưa sẵn sàng với nguyên nhân rõ ràng. Tự thay bằng giá trị mặc định không an toàn có thể khiến ứng dụng chạy sai môi trường.

### 5.2. Tài nguyên cục bộ sẵn sàng

- Cấu trúc dữ liệu quan trọng đã được tạo.
- Bộ nhớ, worker, hàng đợi và pool tài nguyên đã được khởi tạo trong giới hạn.
- Tệp, socket hoặc thiết bị bắt buộc có thể truy cập.
- Các cổng hoặc điểm giao tiếp cần thiết đã được thiết lập thành công.

“Đã mở cổng” chỉ chứng minh một thao tác bind/listen thành công theo điều kiện của hệ thống. Nó chưa chứng minh ứng dụng có thể hoàn thành yêu cầu nghiệp vụ.

### 5.3. Phụ thuộc thiết yếu có thể sử dụng

Nếu ứng dụng cần cơ sở dữ liệu để xử lý mọi yêu cầu, khả năng kết nối và thực hiện thao tác tối thiểu có thể là điều kiện readiness. Nếu một phụ thuộc chỉ phục vụ chức năng tùy chọn, có thể không cần đưa nó vào điều kiện sẵn sàng chung; thay vào đó, ứng dụng có thể báo riêng khả năng của chức năng đó.

Không nên kiểm tra mọi dịch vụ bên ngoài một cách máy móc. Một kiểm tra readiness quá rộng có thể khiến ứng dụng bị đánh dấu không sẵn sàng vì một tính năng không thiết yếu, dù chức năng chính vẫn hoạt động. Ngược lại, kiểm tra quá nông có thể cho phép nhận yêu cầu khi ứng dụng chưa thể hoàn thành chúng.

### 5.4. Có khả năng thực sự nhận công việc

- Bộ xử lý hoặc worker cần thiết đã hoạt động.
- Hàng đợi có dung lượng hoặc chính sách quá tải phù hợp.
- Event loop hoặc cơ chế điều phối đã bắt đầu nhận sự kiện.
- Ứng dụng có thể xác thực, xử lý và trả lời loại yêu cầu được công bố.

Một dịch vụ có thể sẵn sàng cho truy vấn đọc nhưng chưa sẵn sàng cho thao tác ghi. Khi hệ thống hỗ trợ, nên biểu diễn readiness theo **năng lực hoặc loại công việc** thay vì một cờ chung không rõ nghĩa.

## 6. Các trạng thái khởi động và chuyển tiếp

Một mô hình trạng thái đơn giản:

| Trạng thái | Ý nghĩa | Hành vi với yêu cầu bên ngoài |
| --- | --- | --- |
| **STARTING** | Đang nạp hoặc khởi tạo thành phần | Chưa nhận công việc cần chức năng chưa sẵn sàng |
| **INITIALIZING** | Đang đọc cấu hình, chuẩn bị tài nguyên/phụ thuộc | Có thể chỉ nhận kiểm tra trạng thái khởi động |
| **READY** | Đáp ứng điều kiện phục vụ đã công bố | Có thể nhận công việc phù hợp |
| **DEGRADED** | Một phần chức năng bị hạn chế | Chỉ nhận loại việc còn đáp ứng được, nếu chính sách cho phép |
| **DRAINING** | Đang ngừng nhận việc mới | Hoàn tất hoặc hủy việc đang xử lý theo chính sách |
| **FAILED** | Không thể hoàn tất khởi tạo hoặc gặp lỗi không thể phục hồi | Không nhận công việc; cần báo nguyên nhân |
| **TERMINATED** | Đã kết thúc | Không còn phục vụ |

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> INITIALIZING: Loader chuyển quyền điều khiển
    INITIALIZING --> READY: Điều kiện bắt buộc đạt
    INITIALIZING --> FAILED: Khởi tạo thất bại
    READY --> DEGRADED: Mất một phần năng lực
    DEGRADED --> READY: Năng lực được phục hồi
    READY --> DRAINING: Nhận yêu cầu dừng
    DEGRADED --> DRAINING: Dừng trong trạng thái hạn chế
    DRAINING --> TERMINATED: Dọn dẹp hoàn tất
    FAILED --> TERMINATED: Dọn dẹp sau lỗi
    TERMINATED --> [*]
```

Trạng thái thực tế có thể phức tạp hơn, nhưng cần định nghĩa rõ **điều kiện vào, điều kiện ra và hành vi được phép** của từng trạng thái. Ví dụ, nếu readiness chuyển từ READY sang DEGRADED khi mất một phụ thuộc tùy chọn, ứng dụng cần xác định yêu cầu nào còn xử lý được và thông báo giới hạn đó cho bên gọi.

## 7. Readiness khác liveness và startup check

Ba loại kiểm tra thường được dùng trong vận hành:

| Kiểm tra | Mục đích | Câu hỏi |
| --- | --- | --- |
| **Startup check** | Xác định ứng dụng đã hoàn thành giai đoạn khởi tạo ban đầu chưa | Quá trình startup còn đang diễn ra hay đã kết thúc? |
| **Readiness check** | Xác định ứng dụng có nên nhận thêm công việc không | Hiện tại có thể phục vụ loại yêu cầu này không? |
| **Liveness check** | Xác định ứng dụng còn có khả năng tiến triển hay cần biện pháp phục hồi | Ứng dụng có đang bị kẹt hoặc ở trạng thái không thể phục hồi không? |

Ví dụ, ứng dụng mất 45 giây để nạp chỉ mục dữ liệu. Trong thời gian này:

- Tiến trình còn sống.
- Startup chưa hoàn tất.
- Readiness chưa đạt vì chưa thể xử lý truy vấn đúng.
- Liveness vẫn có thể đạt nếu quá trình nạp chỉ mục đang tiến triển bình thường.

Sau khi chỉ mục sẵn sàng, readiness chuyển thành đạt. Nếu sau đó ứng dụng bị deadlock và không còn tiến triển, liveness có thể thất bại dù tiến trình vẫn tồn tại.

**Không nên dùng một kiểm tra duy nhất cho cả ba mục đích.** Nếu liveness thất bại chỉ vì phụ thuộc bên ngoài tạm thời mất, supervisor có thể restart hàng loạt ứng dụng trong khi restart không giải quyết được nguyên nhân. Nếu readiness chỉ kiểm tra PID, lưu lượng có thể được gửi đến ứng dụng chưa sẵn sàng.

## 8. Đồng bộ khởi động với các thành phần khác

Một ứng dụng thường phụ thuộc vào các thành phần được khởi động cùng hệ thống: cơ sở dữ liệu, message broker, dịch vụ xác thực, hệ thống tệp hoặc cấu hình từ xa. Có nhiều cách điều phối:

### 8.1. Thứ tự khởi động và dependency declaration

Supervisor hoặc service manager có thể biết dịch vụ A cần B được khởi động trước. Tuy nhiên, **B đã được khởi động không có nghĩa B đã sẵn sàng**. Một cơ sở dữ liệu có thể có tiến trình nhưng vẫn đang phục hồi dữ liệu hoặc dựng chỉ mục.

Vì vậy, điều phối tốt cần kết hợp thứ tự khởi động với tín hiệu readiness hoặc phép kiểm tra chức năng tối thiểu.

### 8.2. Retry có giới hạn và backoff

Nếu phụ thuộc chưa sẵn sàng, ứng dụng có thể chờ rồi thử lại. Một chính sách nên có:

- Timeout mỗi lần thử.
- Khoảng chờ tăng dần hoặc lịch thử lại phù hợp.
- Giới hạn thời gian khởi tạo tổng thể hoặc chính sách chờ dài hạn được công bố.
- Cách phân biệt lỗi cấu hình cố định với lỗi tạm thời.
- Log và metric để biết đang chờ phụ thuộc nào.

Thử lại vô hạn không phải lúc nào cũng phù hợp. Nếu cấu hình sai hoặc thông tin xác thực không hợp lệ, chờ lâu không làm ứng dụng tự phục hồi. Nếu phụ thuộc tạm thời chưa lên, kết thúc ngay có thể tạo vòng restart liên tục.

### 8.3. Khởi tạo song song

Những thành phần độc lập có thể được khởi tạo đồng thời để giảm thời gian startup. Nhưng cần có điểm đồng bộ trước khi công bố readiness nếu tất cả đều thiết yếu. Nếu một nhánh thất bại, chương trình cần hủy hoặc dọn dẹp những nhánh đã thành công.

### 8.4. Lazy initialization

Một số thành phần có thể được khởi tạo khi chức năng tương ứng được dùng lần đầu. Cách này giảm công việc khởi động và tránh chuẩn bị tài nguyên không bao giờ dùng. Đổi lại, yêu cầu đầu tiên của chức năng đó có thể chậm hoặc thất bại trong lúc khởi tạo.

Nếu ứng dụng tuyên bố đã sẵn sàng toàn phần nhưng một tính năng quan trọng chỉ được khởi tạo khi có yêu cầu đầu tiên, cần cân nhắc liệu readiness có phản ánh đúng năng lực được công bố hay không.

## 9. Ví dụ xuyên suốt: khởi động dịch vụ quản lý đơn hàng

Giả sử phần mềm `order-service` cần nhận yêu cầu, đọc cấu hình, kết nối cơ sở dữ liệu, nạp bộ quy tắc giá và bắt đầu phục vụ.

### 9.1. Các bước khởi động

1. **Supervisor yêu cầu chạy:** truyền đường dẫn tạo tác, cấu hình môi trường, danh tính và giới hạn tài nguyên.
2. **Hệ thống nạp chương trình:** tạo tiến trình, ánh xạ mã/dữ liệu, chuẩn bị thư viện và chuyển quyền điều khiển tới entry point.
3. **Runtime initialization:** chuẩn bị bộ nhớ, log, xử lý lỗi và cơ chế điều phối công việc.
4. **Application initialization:** đọc cấu hình, kiểm tra thông tin xác thực, nạp bộ quy tắc và tạo pool kết nối.
5. **Kiểm tra phụ thuộc:** thực hiện thao tác tối thiểu với cơ sở dữ liệu; nếu chưa sẵn sàng thì chờ theo chính sách.
6. **Thiết lập điểm phục vụ:** mở socket, đăng ký tuyến xử lý hoặc bắt đầu nhận thông điệp.
7. **Công bố READY:** chỉ khi các điều kiện bắt buộc để xử lý đơn đã đạt.
8. **Vào vòng xử lý chính:** nhận, xác thực, lưu đơn, trả kết quả và tiếp tục theo dõi trạng thái.

### 9.2. Bảng điều kiện readiness

| Điều kiện | Bắt buộc? | Vì sao? | Khi chưa đạt |
| --- | --- | --- | --- |
| Cấu hình cổng và danh tính hợp lệ | Có | Không thể nhận yêu cầu đúng endpoint hoặc quyền | Startup thất bại nếu cấu hình không thể phục hồi |
| Bộ quy tắc giá đã nạp và hợp lệ | Có | Mọi đơn cần tính giá đúng | Chưa READY; báo lỗi dữ liệu/cấu hình |
| Kết nối cơ sở dữ liệu có thể thực hiện thao tác cần thiết | Có | Ghi nhận đơn là chức năng chính | Retry có giới hạn hoặc chờ theo chính sách |
| Pool worker tối thiểu hoạt động | Có | Có khả năng xử lý yêu cầu | Chưa READY |
| Dịch vụ gửi email hoạt động | Không, nếu gửi email là chức năng phụ | Có thể ghi đơn dù thông báo email bị chậm | READY nhưng báo năng lực email đang suy giảm |
| Cổng mạng đã bind/listen | Có với dịch vụ nhận mạng | Có điểm tiếp nhận kết nối | Chưa READY |

Việc một điều kiện là “bắt buộc” phụ thuộc hợp đồng sản phẩm. Nếu dịch vụ không thể ghi đơn khi email lỗi thì email trở thành phụ thuộc thiết yếu theo thiết kế đó. Không nên coi bảng này là quy tắc cố định cho mọi hệ thống.

### 9.3. Sơ đồ tuần tự

```mermaid
sequenceDiagram
    participant S as Supervisor / hệ thống
    participant L as Loader
    participant R as Runtime
    participant A as Ứng dụng
    participant D as Cơ sở dữ liệu
    S->>L: Yêu cầu khởi chạy
    L->>L: Nạp image và chuẩn bị ngữ cảnh
    L->>R: Chuyển quyền điều khiển tới entry point
    R->>R: Khởi tạo thành phần hỗ trợ thực thi
    R->>A: Gọi điểm vào ứng dụng
    A->>A: Đọc cấu hình và nạp quy tắc
    A->>D: Kiểm tra thao tác tối thiểu
    alt Phụ thuộc chưa sẵn sàng
        D-->>A: Chưa thể phục vụ
        A->>D: Thử lại theo timeout/backoff
    else Phụ thuộc sẵn sàng
        D-->>A: Thành công
    end
    A->>A: Khởi tạo worker và điểm tiếp nhận
    A-->>S: Công bố READY
    S-->>A: Cho phép nhận lưu lượng
```

Trong thực tế, ứng dụng có thể mở cổng trước khi kiểm tra phụ thuộc, nhưng vẫn giữ trạng thái chưa sẵn sàng để bộ cân bằng tải không gửi lưu lượng. Hoặc nó có thể chỉ mở cổng sau khi đạt readiness. Cả hai cách đều có thể hợp lệ nếu hành vi được định nghĩa rõ và không để yêu cầu đi vào đường xử lý chưa chuẩn bị xong.

## 10. Lỗi khởi động và cách phân tích

| Triệu chứng | Lớp có thể liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Không tạo được tiến trình | Hệ điều hành, quyền, định dạng tạo tác | Đường dẫn, quyền thực thi, kiến trúc, tài nguyên và lỗi loader |
| Loader không nạp được thư viện | Liên kết và phụ thuộc | Thư viện thiếu/sai phiên bản, ABI, đường dẫn tìm kiếm, relocation |
| Có tiến trình nhưng không vào được logic ứng dụng | Entry point hoặc runtime initialization | Log sớm, lỗi khởi tạo, cấu hình môi trường, callback khởi động |
| Ứng dụng khởi động rồi thoát | Application initialization | Cấu hình, tài nguyên bắt buộc, lỗi không thể phục hồi |
| Ứng dụng chạy nhưng luôn NOT READY | Điều kiện readiness | Phụ thuộc, pool, dữ liệu, cổng, tiêu chí quá chặt hoặc phép kiểm tra sai |
| READY nhưng yêu cầu đầu tiên thất bại | Readiness không phản ánh đủ năng lực hoặc lazy initialization | Tính năng chưa khởi tạo, phụ thuộc chưa kiểm tra, lỗi đường xử lý |
| Startup kéo dài bất thường | I/O, retry, khởi tạo song song, nạp dữ liệu | Đo thời gian từng bước, timeout, số lần thử lại |
| Supervisor restart liên tục | Chính sách phục hồi hoặc lỗi cố định | Phân biệt lỗi tạm thời/vĩnh viễn, backoff, giới hạn restart và nguyên nhân gốc |

### Quy trình chẩn đoán

1. **Xác định mốc cuối cùng đã đạt:** yêu cầu khởi chạy, tạo tiến trình, loader hoàn tất, entry point, runtime initialization, application initialization hay readiness.
2. **Đọc log theo giai đoạn:** ghi rõ timestamp, bước đang làm, phụ thuộc liên quan và mã lỗi gốc.
3. **Kiểm tra môi trường:** tham số, biến môi trường, thư mục làm việc, quyền, thư viện, giới hạn tài nguyên và endpoint.
4. **Kiểm tra phụ thuộc:** đo thời gian phản hồi và thực hiện thao tác tối thiểu cần cho chức năng, không chỉ ping hoặc kiểm tra cổng.
5. **Kiểm tra tiêu chí readiness:** bảo đảm điều kiện đủ để phục vụ nhưng không phụ thuộc quá mức vào thành phần tùy chọn.
6. **Xem chính sách supervisor:** timeout, restart, backoff và hành vi khi startup thất bại.
7. **Tái hiện có kiểm soát:** phân biệt lỗi từ tạo tác, loader/runtime, cấu hình, phụ thuộc hay logic ứng dụng.

## 11. Các lưu ý về an toàn và vận hành

**Không công bố READY quá sớm.** Nếu nhận lưu lượng trước khi có đủ tài nguyên, ứng dụng có thể trả lỗi hàng loạt hoặc ghi dữ liệu sai. Readiness nên phản ánh khả năng thực hiện hợp đồng dịch vụ.

**Không để startup chờ vô hạn mà không quan sát được.** Nếu chính sách cho phép chờ dài hạn, cần log tiến triển, trạng thái phụ thuộc và khả năng dừng. Nếu có deadline, cần định nghĩa kết quả khi hết hạn.

**Giữ bí mật thông tin cấu hình.** Log khởi động hữu ích nhưng không nên in mật khẩu, token, khóa riêng hoặc toàn bộ biến môi trường. Chỉ ghi tên cấu hình và trạng thái cần thiết.

**Khởi tạo có thể lặp lại hoặc thất bại giữa chừng.** Một số supervisor có thể thử khởi động lại. Các thao tác khởi tạo nên tránh tạo tác dụng phụ không kiểm soát khi chạy lại; tài nguyên đã mở trước khi lỗi cần được dọn dẹp.

**Readiness không thay thế kiểm tra từng yêu cầu.** Trạng thái READY chỉ phản ánh điều kiện tại thời điểm kiểm tra. Một phụ thuộc có thể lỗi ngay sau đó, nên mỗi thao tác vẫn cần timeout, xử lý lỗi và cơ chế phục hồi phù hợp.

**Tách trạng thái của ứng dụng khỏi trạng thái của tiến trình.** Supervisor có thể thấy tiến trình đang chạy, trong khi ứng dụng báo STARTING, DEGRADED hoặc DRAINING. Hai góc nhìn cần được liên kết nhưng không nên nhập làm một.

## 12. Trường hợp chương trình không dùng loader kiểu hệ điều hành

Khái niệm chuyển quyền điều khiển và readiness vẫn có ý nghĩa trong môi trường khác:

- **Chương trình được host điều khiển:** host nạp plugin hoặc module, rồi gọi callback khởi tạo. Plugin chỉ sẵn sàng khi đăng ký dịch vụ và tài nguyên cần thiết thành công.
- **Firmware/bare metal:** CPU có thể bắt đầu từ reset vector; startup code thiết lập stack, clock, vùng nhớ và thiết bị trước khi gọi logic ứng dụng. “READY” có thể là một cờ trạng thái hoặc tín hiệu phần cứng.
- **RTOS:** một tác vụ khởi động thiết lập tài nguyên rồi báo cho scheduler hoặc tác vụ quản lý rằng hệ thống đã sẵn sàng nhận công việc.
- **Job hữu hạn:** entry point thực hiện một pipeline, kiểm tra đầu vào, mở tài nguyên và chỉ bắt đầu xử lý dữ liệu khi các điều kiện đầu vào hợp lệ. Readiness có thể chỉ tồn tại rất ngắn hoặc được biểu diễn bằng việc chuyển sang bước xử lý đầu tiên.

Điểm chung là **điểm bắt đầu thực thi khác với trạng thái sẵn sàng**. Nền tảng nào cũng cần một cách xác định khi nào các điều kiện tối thiểu cho công việc tiếp theo đã đạt.

## 13. Tự kiểm tra

**Câu 1.** Loader đã nạp mã và chuyển quyền điều khiển tới entry point. Ứng dụng đã chắc chắn READY chưa?

**Trả lời:** Chưa. Ứng dụng còn có thể cần khởi tạo runtime, đọc cấu hình, chuẩn bị tài nguyên và kiểm tra phụ thuộc.

**Câu 2.** Một dịch vụ đã mở cổng mạng nhưng chưa kết nối được cơ sở dữ liệu bắt buộc. Có nên công bố READY không?

**Trả lời:** Thông thường không, nếu không thể hoàn thành chức năng chính khi thiếu cơ sở dữ liệu. Mở cổng chỉ là một điều kiện trong nhiều điều kiện readiness.

**Câu 3.** Một ứng dụng đang nạp chỉ mục trong 30 giây nhưng có tiến triển liên tục. Startup check chưa đạt có đồng nghĩa liveness phải thất bại không?

**Trả lời:** Không. Startup chưa hoàn tất nhưng ứng dụng vẫn có thể sống và tiến triển. Ba loại kiểm tra cần có mục đích riêng.

**Câu 4.** Một thư viện được nạp khi ứng dụng đang chạy có entry point khởi động giống executable độc lập không?

**Trả lời:** Không nhất thiết. Thư viện thường được loader hoặc chương trình chủ nạp như một thành phần; host có thể gọi các hook/callback khởi tạo theo hợp đồng của nó.

**Câu 5.** Một phụ thuộc tùy chọn như dịch vụ gửi email bị lỗi. Ứng dụng quản lý đơn hàng có nhất thiết phải chuyển sang NOT READY không?

**Trả lời:** Không nếu hợp đồng cho phép tiếp tục ghi đơn mà không gửi email tức thời. Có thể ở trạng thái DEGRADED và giới hạn hoặc trì hoãn chức năng thông báo.

**Câu 6.** Vì sao supervisor không nên chỉ dựa vào việc tiến trình tồn tại để đưa ứng dụng vào cân bằng tải?

**Trả lời:** Tiến trình có thể còn tồn tại nhưng ứng dụng chưa khởi tạo xong, đang drain hoặc không thể phục vụ. Cần tín hiệu readiness phản ánh khả năng thực tế.

**Ghi nhớ:** **Entry point** là nơi quyền điều khiển bắt đầu theo hợp đồng của nền tảng; **runtime/application initialization** chuẩn bị thành phần hỗ trợ và chức năng; **readiness** chỉ đạt khi ứng dụng đáp ứng các điều kiện để nhận công việc đã công bố. Phân biệt các mốc này giúp khởi động có kiểm soát, tránh báo sẵn sàng quá sớm và chẩn đoán đúng lỗi trong runtime của chương trình, phần mềm nói chung.
