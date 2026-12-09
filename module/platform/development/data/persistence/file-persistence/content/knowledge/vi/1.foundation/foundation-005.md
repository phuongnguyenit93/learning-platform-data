# Khi nào nên lưu bằng tệp và khi nào nên chọn cơ sở dữ liệu

Không phải dữ liệu nào cũng cần một hệ quản trị cơ sở dữ liệu. Một tệp JSON, CSV hoặc nhị phân có thể là cách lưu trữ bền vững phù hợp cho cấu hình, báo cáo, tài liệu và trạng thái cục bộ của ứng dụng. Ngược lại, khi nhiều người cùng cập nhật dữ liệu, cần tìm kiếm theo nhiều điều kiện hoặc phải bảo đảm một nhóm thay đổi thành công cùng nhau, cơ sở dữ liệu thường là lựa chọn an toàn và dễ phát triển hơn.

Quyết định nên dựa trên cách ứng dụng tạo, đọc, cập nhật, chia sẻ và khôi phục dữ liệu. Kích thước dữ liệu chỉ là một yếu tố; một tập dữ liệu nhỏ nhưng có nhiều giao dịch đồng thời vẫn có thể cần cơ sở dữ liệu, trong khi một tệp lớn chỉ dùng để lưu trữ và tải tuần tự có thể vẫn phù hợp.

## Hai cách lưu trữ giải quyết hai nhóm nhu cầu

**Lưu bằng tệp** nghĩa là ứng dụng tổ chức dữ liệu thành các tệp và thư mục, sau đó dùng hệ thống tệp để tạo, đọc, thay thế, di chuyển và xóa chúng. Ứng dụng tự chịu trách nhiệm về cấu trúc bản ghi, cách tìm dữ liệu, quy tắc cập nhật, khóa truy cập, kiểm tra tính toàn vẹn và khôi phục khi thao tác bị gián đoạn. Trong Java, các API thường dùng là `Path`, `Files`, `FileChannel` và các lớp trong `java.nio.file`.

**Lưu bằng cơ sở dữ liệu** nghĩa là ứng dụng giao việc quản lý bản ghi cho một hệ quản trị cơ sở dữ liệu. Hệ quản trị cung cấp cơ chế truy vấn, chỉ mục, giao dịch, ràng buộc dữ liệu, điều phối truy cập đồng thời và các công cụ vận hành. Cơ sở dữ liệu có thể chạy như một dịch vụ riêng hoặc được nhúng trong ứng dụng.

Hai khái niệm này không hoàn toàn đối lập. Một cơ sở dữ liệu nhúng như SQLite có thể nằm trong một tệp duy nhất trên đĩa, nhưng nó vẫn là cơ sở dữ liệu vì có bộ máy truy vấn, chỉ mục, giao dịch và quy tắc đồng thời. Việc dữ liệu nằm trong một tệp không có nghĩa ứng dụng đang tự quản lý dữ liệu theo kiểu tệp thông thường.

## Khi nào lưu bằng tệp là lựa chọn phù hợp?

Lưu bằng tệp thường phù hợp khi dữ liệu có ranh giới tự nhiên theo tệp, cách truy cập đơn giản và ứng dụng có thể kiểm soát tốt các thao tác đọc ghi.

- **Dữ liệu là một tài liệu hoặc một đối tượng hoàn chỉnh.** Ví dụ: ảnh, tài liệu tải lên, bản xuất báo cáo, bản sao lưu, tệp cấu hình hoặc một ảnh chụp trạng thái. Ứng dụng thường đọc hoặc ghi toàn bộ nội dung thay vì liên tục truy vấn từng trường.
- **Cách truy cập chủ yếu là tuần tự hoặc theo đường dẫn đã biết.** Nếu ứng dụng đã biết chính xác tệp cần mở, không cần quét và kết hợp nhiều tập bản ghi để tìm kết quả, một cấu trúc thư mục rõ ràng có thể đủ dùng.
- **Số lượng người ghi và quy tắc cập nhật đơn giản.** Một tiến trình ghi, hoặc một cơ chế điều phối ghi rõ ràng, giúp giảm đáng kể độ phức tạp. Nếu nhiều tiến trình cùng cập nhật một tệp, ứng dụng phải giải quyết khóa, xung đột và cập nhật bị mất.
- **Dữ liệu cần dễ di chuyển hoặc trao đổi.** Các định dạng phổ biến như JSON, CSV và văn bản có thể được công cụ khác đọc mà không cần kết nối đến một máy chủ cơ sở dữ liệu. Đây là lợi thế với dữ liệu xuất nhập hoặc định dạng trao đổi.
- **Ứng dụng cần hoạt động cục bộ hoặc ngoại tuyến.** Một công cụ cá nhân, tiện ích dòng lệnh hoặc ứng dụng nhỏ có thể cần lưu trạng thái trên máy mà không phải triển khai thêm dịch vụ cơ sở dữ liệu.
- **Yêu cầu truy vấn và giao dịch còn giới hạn.** Nếu không cần chỉ mục phức tạp, ràng buộc giữa nhiều bảng hoặc giao dịch bao trùm nhiều bản ghi, chi phí tự quản lý tệp có thể chấp nhận được.

Ví dụ, một ứng dụng tạo báo cáo định kỳ có thể lưu mỗi báo cáo thành một tệp riêng theo ngày. Người dùng tải hoặc chia sẻ tệp đó như một tài liệu độc lập. Một ứng dụng nhỏ cũng có thể lưu tùy chọn hiển thị trong `settings.json`, vì dữ liệu ít, cấu trúc đơn giản và thường được đọc cùng nhau.

Tuy nhiên, “ít dữ liệu” không tự động đồng nghĩa với “nên dùng tệp”. Nếu hai người dùng cùng đặt chỗ cho một chỗ ngồi cuối cùng, ứng dụng cần một thao tác kiểm tra và cập nhật nguyên tử để không cấp chỗ hai lần. Cơ sở dữ liệu có giao dịch và ràng buộc phù hợp sẽ xử lý tình huống này tự nhiên hơn.

## Khi nào nên chọn cơ sở dữ liệu?

Cơ sở dữ liệu phù hợp khi ứng dụng cần quản lý một tập bản ghi có quan hệ, truy vấn linh hoạt hoặc cập nhật nhất quán dưới tải đồng thời.

- **Cần tìm kiếm, lọc, sắp xếp và tổng hợp thường xuyên.** Ví dụ: tìm đơn hàng theo khách hàng, trạng thái và khoảng ngày; thống kê doanh thu theo tháng; hoặc phân trang hàng nghìn bản ghi. Cơ sở dữ liệu có thể dùng chỉ mục và bộ tối ưu truy vấn để thực hiện các thao tác này hiệu quả.
- **Nhiều người dùng hoặc tiến trình cùng đọc và ghi.** Hệ quản trị cơ sở dữ liệu cung cấp cơ chế khóa hoặc kiểm soát đồng thời, giúp các giao dịch phối hợp mà ứng dụng không phải tự xây dựng toàn bộ giao thức khóa tệp.
- **Một nghiệp vụ cập nhật nhiều bản ghi phải thành công cùng nhau.** Ví dụ chuyển tiền cần ghi nợ một tài khoản và ghi có tài khoản khác. Nếu chỉ một nửa thao tác hoàn tất, dữ liệu sẽ sai. Giao dịch cơ sở dữ liệu cho phép commit toàn bộ hoặc rollback khi có lỗi.
- **Cần ràng buộc tính hợp lệ và quan hệ dữ liệu.** Khóa chính, khóa ngoại, `UNIQUE`, `NOT NULL` và các ràng buộc khác giúp ngăn dữ liệu trùng lặp hoặc tham chiếu đến bản ghi không tồn tại.
- **Cấu trúc và nhu cầu truy vấn sẽ phát triển.** Khi ứng dụng cần thêm trường, quan hệ, chỉ mục, phân trang hoặc báo cáo, lược đồ và công cụ migration của cơ sở dữ liệu giúp thay đổi có kiểm soát.
- **Dữ liệu được chia sẻ qua một dịch vụ hoặc nhiều máy.** Cơ sở dữ liệu máy chủ thường phù hợp hơn khi nhiều phiên ứng dụng cần truy cập một nguồn dữ liệu chung, kèm theo phân quyền, sao lưu, giám sát và khả năng phục hồi tập trung.

Ví dụ, hệ thống quản lý đơn hàng cần liên kết khách hàng, đơn hàng, dòng hàng, thanh toán và tồn kho. Một yêu cầu tạo đơn có thể phải kiểm tra tồn kho, ghi đơn và giảm số lượng hàng trong cùng một giao dịch. Lưu từng đối tượng thành các tệp riêng khiến ứng dụng phải tự xử lý trạng thái dở dang, khóa và khôi phục cho mọi tổ hợp lỗi. Cơ sở dữ liệu quan hệ thường là lựa chọn phù hợp hơn.

## So sánh theo tiêu chí thực tế

| Tiêu chí | Lưu bằng tệp | Cơ sở dữ liệu |
|---|---|---|
| Đơn vị dữ liệu | Tài liệu, ảnh chụp trạng thái, nội dung hoặc bản ghi được ứng dụng tự tổ chức | Bản ghi có cấu trúc, bảng hoặc tài liệu được hệ quản trị quản lý |
| Truy vấn | Thường đọc tệp rồi phân tích; ứng dụng tự xây dựng cách tìm kiếm | Có ngôn ngữ truy vấn, chỉ mục và bộ tối ưu truy vấn |
| Cập nhật | Ứng dụng tự thiết kế thay thế an toàn và xử lý ghi đồng thời | Có giao dịch và cơ chế điều phối truy cập |
| Toàn vẹn | Ứng dụng tự kiểm tra định dạng, checksum, phiên bản và quan hệ | Có thể khai báo kiểu, ràng buộc, khóa và quan hệ |
| Triển khai | Đơn giản với ứng dụng cục bộ; cần quản lý quyền và vị trí thư mục | Có thể cần cấu hình, vận hành và giám sát hệ quản trị |
| Chia sẻ giữa nhiều máy | Cần giao thức chia sẻ và hiểu rõ đặc tính hệ thống tệp | Cơ sở dữ liệu máy chủ thường hỗ trợ truy cập tập trung tốt hơn |
| Sao lưu, phục hồi | Phải xác định thời điểm chụp, tính nhất quán và cách khôi phục thư mục | Thường có công cụ sao lưu, phục hồi và log giao dịch |
| Trao đổi dữ liệu | JSON, CSV và các định dạng tệp phổ biến dễ trao đổi | Thường cần export, API hoặc công cụ kết nối |

Không có cột nào luôn thắng. Tệp giảm chi phí triển khai cho những trường hợp đơn giản, nhưng phần trách nhiệm về tính nhất quán và phục hồi nằm trong mã ứng dụng. Cơ sở dữ liệu có chi phí thiết lập và vận hành, đổi lại cung cấp sẵn nhiều cơ chế mà ứng dụng nhiều người dùng thường cần.

## Đừng đánh giá chỉ bằng dung lượng

Dung lượng là một tín hiệu cần xem xét, nhưng không nên dùng một ngưỡng số bản ghi cố định để quyết định. Một tệp vài kilobyte vẫn có thể gây lỗi nghiêm trọng nếu nhiều tiến trình ghi đồng thời. Ngược lại, một tệp media nhiều gigabyte có thể được lưu rất hợp lý trong hệ thống tệp, còn cơ sở dữ liệu chỉ lưu đường dẫn, kích thước, chủ sở hữu và checksum của nó.

Hãy xem xét cách ứng dụng truy cập dữ liệu:

1. Nếu thường đọc hoặc ghi toàn bộ một đối tượng độc lập, lưu tệp có thể đơn giản.
2. Nếu thường tìm một phần nhỏ trong tập dữ liệu lớn theo nhiều điều kiện, cơ sở dữ liệu và chỉ mục có lợi thế.
3. Nếu một thay đổi nghiệp vụ chạm đến nhiều bản ghi và phải được áp dụng cùng nhau, hãy ưu tiên hệ thống có giao dịch phù hợp.
4. Nếu có nhiều tiến trình ghi, hãy tính chi phí điều phối và xử lý xung đột trước khi chọn tệp.

## Nếu chọn lưu bằng tệp, cần thiết kế độ tin cậy

Tệp tồn tại sau khi ứng dụng đóng không có nghĩa dữ liệu đã được bảo vệ trước mọi sự cố. Một thao tác ghi trực tiếp có thể bị ngắt giữa chừng, để lại tệp rỗng hoặc nội dung chỉ được ghi một phần. Hai tiến trình có thể cùng đọc một phiên bản cũ rồi ghi đè thay đổi của nhau. Một lỗi ổ đĩa cũng có thể làm hỏng dữ liệu đã lưu.

Với dữ liệu quan trọng, thiết kế lưu tệp cần tối thiểu các biện pháp sau:

- **Ghi thay thế an toàn.** Tạo tệp tạm trong cùng thư mục, ghi đầy đủ nội dung, sau đó thay thế tệp đích bằng thao tác di chuyển nguyên tử nếu hệ thống tệp hỗ trợ. Khi không hỗ trợ `ATOMIC_MOVE`, phải quyết định rõ mức bảo đảm thấp hơn có chấp nhận được hay không.
- **Đẩy dữ liệu xuống thiết bị lưu trữ khi cần.** `FileChannel.force(true)` yêu cầu hệ điều hành đẩy nội dung và metadata của tệp xuống thiết bị lưu trữ. Mức bảo đảm cuối cùng vẫn phụ thuộc hệ điều hành, thiết bị và hệ thống tệp; thao tác di chuyển nguyên tử tự nó không đồng nghĩa dữ liệu đã bền vững sau mất điện.
- **Điều phối nhiều người ghi.** Dùng khóa liên tiến trình hoặc một cơ chế chỉ định một tiến trình ghi. `synchronized` trong Java chỉ điều phối các luồng trong cùng một JVM, không khóa được tiến trình Java khác.
- **Kiểm tra tính toàn vẹn.** Có thể lưu phiên bản định dạng, kích thước, checksum hoặc thông tin xác thực để phát hiện tệp bị cắt cụt hay hỏng. Khi đọc, cần từ chối hoặc cách ly dữ liệu không hợp lệ thay vì âm thầm dùng một phần nội dung.
- **Có chiến lược khôi phục và sao lưu.** Xác định cách xử lý tệp tạm còn sót, bản ghi lỗi, phiên bản cũ và bản sao lưu. Kiểm tra khả năng phục hồi bằng cách thực sự khôi phục trong môi trường thử nghiệm.
- **Kiểm thử các điểm lỗi.** Thử dừng tiến trình giữa lúc ghi, ghi đồng thời, hết dung lượng, quyền truy cập bị từ chối, dữ liệu sai định dạng và phục hồi sau khi khởi động lại.

Ví dụ dưới đây minh họa thao tác ghi tệp thông thường bằng `Path` và `Files`:

```java
Path settingsFile = dataDirectory.resolve("settings.json");
Files.createDirectories(settingsFile.getParent());
Files.writeString(settingsFile, json, StandardCharsets.UTF_8);
```

Đoạn mã ngắn này phù hợp với ví dụ đơn giản hoặc dữ liệu có thể tạo lại. Nó ghi trực tiếp vào tệp đích, vì vậy không nên xem là quy trình an toàn cho dữ liệu quan trọng: nếu tiến trình dừng giữa lúc ghi, nội dung cũ có thể đã bị thay thế một phần. Với dữ liệu cần bảo vệ, hãy triển khai quy trình ghi tệp tạm, `force`, thay thế an toàn, khóa và khôi phục như các yêu cầu ở trên; đồng thời kiểm thử hành vi trên hệ thống tệp đích thực tế.

## Có thể kết hợp tệp và cơ sở dữ liệu

Nhiều hệ thống dùng cả hai cách. Cơ sở dữ liệu lưu metadata cần truy vấn và kiểm soát quan hệ; hệ thống tệp lưu nội dung lớn như ảnh, video, tài liệu hoặc bản xuất. Bản ghi trong cơ sở dữ liệu có thể chứa mã định danh, đường dẫn lưu trữ, kích thước, loại nội dung và checksum.

Thiết kế kết hợp cần xử lý trường hợp chỉ một phía cập nhật thành công. Chẳng hạn, tệp đã được ghi nhưng giao dịch cơ sở dữ liệu thất bại có thể tạo tệp mồ côi; ngược lại, bản ghi đã commit nhưng tệp chưa được tạo sẽ để lại tham chiếu hỏng. Ứng dụng cần quy trình dọn dẹp, thử lại hoặc trạng thái trung gian để khôi phục các trường hợp này.

Với ứng dụng cục bộ cần truy vấn và giao dịch nhưng không muốn vận hành máy chủ riêng, SQLite là một lựa chọn đáng cân nhắc. Cơ sở dữ liệu nằm trong một tệp, song ứng dụng vẫn sử dụng các giao dịch, chỉ mục và ràng buộc của bộ máy cơ sở dữ liệu. Cần kiểm tra giới hạn ghi đồng thời, cách đặt tệp trên hệ thống tệp và nhu cầu chia sẻ dữ liệu trước khi chọn.

## Quy trình ra quyết định

Trước khi chọn, hãy trả lời các câu hỏi sau:

1. **Dữ liệu có hình dạng gì?** Nếu là tài liệu độc lập hoặc nội dung nhị phân, tệp thường tự nhiên. Nếu là nhiều bản ghi có quan hệ, cơ sở dữ liệu có thể phù hợp hơn.
2. **Ứng dụng truy cập dữ liệu ra sao?** Đọc toàn bộ theo đường dẫn khác với truy vấn theo nhiều điều kiện, kết hợp và tổng hợp.
3. **Có bao nhiêu nơi cùng ghi?** Một người ghi được kiểm soát khác hoàn toàn nhiều người dùng hoặc nhiều tiến trình ghi đồng thời.
4. **Điều gì phải xảy ra cùng nhau?** Nếu một nghiệp vụ cập nhật nhiều bản ghi và không được phép dở dang, cần giao dịch hoặc một giao thức khôi phục tương đương đã được thiết kế và kiểm thử.
5. **Dữ liệu được chia sẻ ở đâu?** Một máy, một thư mục cục bộ, ổ đĩa mạng hay nhiều máy qua dịch vụ sẽ dẫn đến yêu cầu khác nhau.
6. **Ai chịu trách nhiệm phục hồi?** Xác định mục tiêu mất dữ liệu tối đa có thể chấp nhận, thời gian khôi phục, cách sao lưu và cách kiểm tra bản sao lưu.
7. **Chi phí nào có thể duy trì lâu dài?** So sánh công sức vận hành cơ sở dữ liệu với công sức tự xây dựng khóa, chỉ mục, kiểm tra toàn vẹn, sao lưu và phục hồi cho tệp.

Nếu các câu trả lời cho thấy dữ liệu đơn giản, ít cạnh tranh ghi và thao tác chủ yếu theo từng tệp, hãy bắt đầu bằng lưu trữ tệp với quy trình ghi và khôi phục rõ ràng. Nếu ứng dụng cần truy vấn phong phú, giao dịch nhiều bản ghi hoặc nhiều người ghi đồng thời, hãy chọn cơ sở dữ liệu sớm để tránh tự xây dựng một hệ quản trị dữ liệu thu nhỏ. Khi yêu cầu nằm giữa hai nhóm, hãy thử nghiệm với tải truy cập thực tế và đo độ phức tạp vận hành trước khi chốt.

## Kết luận

Hãy chọn tệp khi dữ liệu có ranh giới rõ ràng theo tài liệu, cách truy cập đơn giản và ứng dụng có thể kiểm soát đáng tin cậy việc ghi, khóa, kiểm tra và khôi phục. Hãy chọn cơ sở dữ liệu khi cần truy vấn theo bản ghi, quan hệ dữ liệu, giao dịch và phối hợp nhiều người dùng. Trong cả hai trường hợp, tiêu chí cuối cùng là khả năng giữ dữ liệu đúng và khôi phục được khi ứng dụng, tiến trình hoặc thiết bị gặp sự cố.
