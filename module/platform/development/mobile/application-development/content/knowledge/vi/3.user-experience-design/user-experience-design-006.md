# Thiết kế trải nghiệm khi mất mạng hoặc mạng không ổn định

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt các tình huống **mất kết nối, kết nối yếu, dịch vụ không phản hồi, hết phiên đăng nhập** và ảnh hưởng của chúng đến trải nghiệm.
- Thiết kế hành trình sử dụng ứng dụng di động mà người dùng vẫn **hiểu được trạng thái dữ liệu, tiếp tục được công việc phù hợp và khôi phục sau gián đoạn**.
- Phân biệt rõ **đã lưu trên thiết bị, đang chờ gửi, đang đồng bộ, máy chủ đã xác nhận, lỗi cần thử lại và xung đột dữ liệu**.
- Chọn chính sách tải trước, lưu trữ ngoại tuyến, đồng bộ và thông báo phù hợp với giá trị, độ nhạy cảm của từng tác vụ.
- Xây dựng tiêu chí nghiệm thu và kịch bản kiểm thử trên Android/iOS, kể cả khi ứng dụng bị đưa xuống nền hoặc tiến trình bị hệ điều hành kết thúc.

## 1. Vì sao trải nghiệm mạng yếu phải được thiết kế từ đầu?

Trong phát triển ứng dụng di động **MOBILE_APPLICATION_DEVELOPMENT**, người dùng không kiểm soát hoàn toàn chất lượng mạng: họ có thể đi vào thang máy, tầng hầm, vùng xa, chuyển giữa Wi-Fi và dữ liệu di động hoặc mất kết nối đúng lúc đang nhập biểu mẫu. Trạng thái điện thoại hiển thị “có mạng” cũng chưa bảo đảm yêu cầu đến được máy chủ.

Nếu chỉ hiển thị một vòng quay chờ đến khi hết thời gian và báo “Lỗi mạng”, ứng dụng có thể khiến người dùng:

- Không biết thao tác đã được ghi nhận chưa và có nên bấm lại hay không.
- Nhập lại dữ liệu đã mất, gửi trùng giao dịch hoặc bỏ dở quy trình.
- Tưởng rằng dữ liệu đã lên máy chủ trong khi thực tế mới được lưu trên điện thoại.
- Không biết lúc nào có thể tiếp tục, cần đổi kết nối hay cần tự xử lý xung đột.

**Nguyên tắc trung tâm:** thiết kế trạng thái trải nghiệm xoay quanh **việc người dùng đang cố hoàn thành và mức độ an toàn của dữ liệu**, thay vì chỉ quanh thông báo “online/offline”.

Một trải nghiệm tốt không nhất thiết làm mọi chức năng hoạt động ngoại tuyến. Nó phải nói rõ chức năng nào dùng được, thông tin nào đã lưu, giới hạn nào đang tồn tại và bước tiếp theo người dùng có thể làm.

## 2. Hiểu đúng các tình huống kết nối

Khi lập thiết kế, nên phân biệt các tình huống sau:

| Tình huống | Biểu hiện có thể thấy | Cách phản hồi UX thích hợp |
| --- | --- | --- |
| Không có đường kết nối | Tắt Wi-Fi/dữ liệu di động, thiết bị ở chế độ máy bay | Cho phép xem dữ liệu cục bộ và lưu bản nháp nếu có hỗ trợ; hiển thị trạng thái chờ đồng bộ |
| Có kết nối nhưng không ra Internet | Wi-Fi yêu cầu đăng nhập, mạng nội bộ hạn chế, lỗi DNS | Báo rằng chưa thể kết nối dịch vụ; không kết luận chắc chắn là người dùng đã tắt mạng |
| Kết nối chậm/độ trễ cao | Màn hình tải lâu, gửi ảnh kéo dài | Hiển thị tiến độ có ý nghĩa, cho phép tiếp tục việc độc lập hoặc hoãn tải nội dung lớn |
| Mạng chập chờn | Gửi được một phần, yêu cầu lúc thành công lúc thất bại | Giữ tiến độ an toàn, thử lại có kiểm soát, tránh tạo dữ liệu trùng |
| Máy chủ không sẵn sàng | Thiết bị vẫn truy cập Internet nhưng API lỗi hoặc không phản hồi | Thông báo dịch vụ tạm gián đoạn; tiếp tục những thao tác có thể lưu cục bộ |
| Phiên đăng nhập/ủy quyền không hợp lệ | API từ chối thao tác dù có Internet | Yêu cầu xác thực lại; giữ dữ liệu được phép giữ, không thử vô hạn với cùng thông tin xác thực |
| Dữ liệu bị thay đổi ở nơi khác | Khi đồng bộ gặp phiên bản mới hơn trên máy chủ | Hiển thị xung đột và lựa chọn xử lý có thể hiểu được |

Không nên dùng một cờ “đã kết nối” để đại diện cho tất cả các điều kiện trên. Khả năng truy cập dịch vụ phải được kết luận từ kết quả thao tác hoặc phép kiểm tra phù hợp, với tần suất hợp lý. Nếu chưa đủ bằng chứng, dùng câu “Chưa thể kết nối đến dịch vụ” thay vì gán nguyên nhân chắc chắn.

**Ví dụ:** người dùng vừa lưu phiếu, ứng dụng gửi dữ liệu, nhưng phản hồi từ máy chủ bị mất. Người dùng thấy lỗi thời gian chờ; thực tế máy chủ *có thể đã nhận*. Vì vậy, nút “Thử lại” cần dùng mã định danh thao tác ổn định để máy chủ nhận ra bản gửi lặp, không tạo thêm phiếu mới.

## 3. Xác định giá trị cần bảo vệ trong từng hành trình

Trước khi vẽ giao diện, liệt kê các tác vụ chính và trả lời bốn câu:

1. Người dùng cần hoàn thành điều gì ngay tại chỗ?
2. Tác vụ có thể lưu cục bộ an toàn, hay bắt buộc phải được máy chủ xác nhận?
3. Nếu gửi lại một lần nữa thì hậu quả là gì?
4. Người dùng cần biết trạng thái nào để quyết định bước tiếp theo?

Ví dụ cho ứng dụng kỹ thuật viên kiểm tra thiết bị:

| Tác vụ | Khi mất mạng có thể làm gì? | Ranh giới quan trọng |
| --- | --- | --- |
| Xem lịch kiểm tra đã tải | Xem bản sao lưu cục bộ; ghi rõ thời điểm cập nhật gần nhất | Lịch có thể đã thay đổi trên máy chủ |
| Nhập biểu mẫu kiểm tra | Tạo/sửa bản nháp, lưu ngay trên thiết bị | Chỉ ghi “Đã lưu trên thiết bị” cho đến khi máy chủ xác nhận |
| Chụp ảnh minh chứng | Lưu tệp cục bộ, giữ liên kết với biểu mẫu | Cần dung lượng, quyền truy cập và cơ chế lưu tệp đáng tin |
| Gửi phiếu hoàn thành | Cho vào hàng đợi và hiển thị “Chờ đồng bộ” | Chưa được coi là máy chủ đã nhận |
| Xem kết quả phê duyệt từ quản lý | Hiển thị dữ liệu đã tải và chú thích có thể đã cũ | Không tự suy ra phê duyệt mới khi offline |
| Xác nhận giao dịch không thể đảo ngược | Thường phải chờ xác nhận trực tuyến hoặc quy trình chuyên biệt | Không hiển thị thành công chỉ nhờ lưu cục bộ |

Từ đây, nhóm có thể phân loại tính năng:

- **Offline-capable:** thực hiện và lưu kết quả cục bộ một cách an toàn.
- **Read-only offline:** chỉ xem dữ liệu đã lưu, có cảnh báo dữ liệu có thể cũ.
- **Online-required:** cần kết quả trực tiếp từ máy chủ; khi offline cho biết lý do và cách tiếp tục.

Không nên bật “làm việc offline” cho chức năng có nguy cơ gây mất tiền, xung đột quyền sở hữu hoặc vi phạm nghiệp vụ khi chưa có cơ chế xác nhận phù hợp.

## 4. Thiết kế trạng thái dữ liệu như một phần của giao diện

Người dùng không chỉ cần biết tình trạng mạng; họ cần biết **tình trạng của mỗi nội dung quan trọng**. Có thể dùng mô hình trạng thái tối thiểu sau cho một phiếu kiểm tra:

| Trạng thái | Ý nghĩa hệ thống | Hiển thị đề xuất | Hành động phù hợp |
| --- | --- | --- | --- |
| Đang chỉnh sửa | Thay đổi chưa được ghi bền vững | “Đang lưu…” nếu có thao tác lưu | Chờ ghi xong hoặc cho thử lại |
| Đã lưu trên thiết bị | Bản nháp đã được ghi cục bộ | “Đã lưu trên thiết bị” | Tiếp tục chỉnh sửa hoặc đưa vào hàng đợi |
| Chờ đồng bộ | Có yêu cầu cần gửi, chưa được máy chủ xác nhận | “Chờ đồng bộ” kèm số mục chờ | Xem chi tiết, gửi lại khi phù hợp |
| Đang đồng bộ | Ứng dụng đang truyền hoặc xác minh kết quả | “Đang đồng bộ…” hoặc tiến độ tệp | Có thể tiếp tục tác vụ độc lập |
| Đã đồng bộ | Máy chủ đã xác nhận bản gửi tương ứng | “Đã đồng bộ” và thời điểm xác nhận thực | Xem kết quả, tiếp tục công việc |
| Tạm lỗi, sẽ thử lại | Lỗi mạng/tạm thời, bản cục bộ còn nguyên | “Chưa gửi được. Sẽ thử lại khi có thể.” | Thử lại thủ công hoặc chờ |
| Cần đăng nhập lại | Không thể tiếp tục vì thông tin xác thực không hợp lệ | “Đăng nhập để tiếp tục đồng bộ” | Mở luồng xác thực |
| Xung đột | Bản cục bộ khác phiên bản mới hơn trên máy chủ | “Có thay đổi từ nơi khác. Cần xem lại.” | So sánh, gộp hoặc chọn theo quy tắc |
| Không thể hoàn tất | Máy chủ từ chối vì dữ liệu sai hoặc quy tắc nghiệp vụ | “Cần sửa thông tin trước khi gửi” | Chỉnh sửa, không thử lại vô hạn |

Một thông báo thành công phải tương ứng với **cấp xác nhận thực sự**. Ghi thành công vào SQLite/Room hoặc Core Data/SwiftData chỉ chứng minh dữ liệu đang ở máy; không chứng minh máy chủ đã nhận. Nếu tệp ảnh còn chờ tải, phiếu cũng chưa nên hiển thị “Đã hoàn tất đồng bộ” trừ khi quy tắc nghiệp vụ cho phép xác nhận từng phần và giao diện thể hiện điều ấy.

### 4.1. Sơ đồ chuyển trạng thái

~~~mermaid
flowchart TD
    A["Người dùng nhập/sửa phiếu"] --> B{"Lưu cục bộ thành công?"}
    B -->|Không| C["Báo lỗi lưu; giữ nội dung đang nhập"]
    C --> A
    B -->|Có| D["Đã lưu trên thiết bị"]
    D --> E["Chờ đồng bộ"]
    E --> F{"Đủ điều kiện thử gửi?"}
    F -->|Chưa| E
    F -->|Có| G["Đang đồng bộ"]
    G -->|Máy chủ xác nhận| H["Đã đồng bộ"]
    G -->|Lỗi tạm thời| I["Sẽ thử lại"]
    I --> E
    G -->|Cần xác thực| J["Đăng nhập lại"]
    J --> E
    G -->|Xung đột| K["Cần xử lý xung đột"]
    K --> D
    G -->|Dữ liệu không hợp lệ| L["Cần sửa dữ liệu"]
    L --> A
~~~

Sơ đồ tập trung vào trải nghiệm của một phiếu. Trong triển khai thật, có thể cần trạng thái trung gian như đang tải ảnh, hủy yêu cầu, đang chờ Wi-Fi hoặc tạm dừng do thiếu dung lượng. Điều quan trọng là **không gom mọi trường hợp vào cùng một nhãn “Lỗi”**.

### 4.2. Phản hồi trên từng vị trí giao diện

Nên dùng nhiều mức phản hồi bổ trợ nhau:

- **Mức toàn ứng dụng:** dải thông báo nhỏ khi dịch vụ tạm không truy cập được hoặc khi có nhiều mục chờ đồng bộ. Không che toàn màn hình nếu người dùng vẫn làm việc được.
- **Mức danh sách:** biểu tượng/trạng thái riêng bên cạnh từng bản ghi và bộ lọc “Chờ đồng bộ”, “Cần xử lý”.
- **Mức chi tiết:** trạng thái, thời điểm xác nhận, diễn giải nguyên nhân và hành động “Thử lại”, “Xem xung đột”.
- **Mức thao tác:** sau khi bấm lưu, xác nhận ngay “Đã lưu trên thiết bị”; khi có kết quả máy chủ, cập nhật tiếp thành “Đã đồng bộ”.

Tránh dùng màu đơn độc để biểu thị trạng thái: phải có nhãn chữ, biểu tượng có ý nghĩa và thông báo đọc được bằng công nghệ hỗ trợ.

## 5. Thiết kế thông điệp để người dùng biết nên làm gì

Thông báo tốt gồm ba phần: **việc gì đã xảy ra, dữ liệu hiện an toàn ở đâu, người dùng có thể làm gì tiếp theo**. Không cần giải thích HTTP hay mã lỗi kỹ thuật cho người dùng thông thường.

| Tình huống | Thông điệp không nên dùng | Thông điệp phù hợp hơn |
| --- | --- | --- |
| Bản nháp lưu cục bộ, chưa gửi | “Lưu thành công lên hệ thống” | “Đã lưu trên thiết bị. Phiếu sẽ được gửi khi kết nối cho phép.” |
| Gửi bị gián đoạn nhưng dữ liệu an toàn | “Error 408” | “Chưa thể gửi phiếu. Dữ liệu của bạn vẫn được lưu trên thiết bị.” |
| Kết nối có nhưng máy chủ lỗi | “Bạn không có Internet” | “Chưa thể kết nối đến dịch vụ. Bạn vẫn có thể tiếp tục nhập phiếu.” |
| Ảnh chưa tải xong | “Phiếu hoàn tất” | “Phiếu đã lưu. Còn 2 ảnh đang chờ tải lên.” |
| Yêu cầu đã được xác nhận | “OK” | “Đã đồng bộ lúc 14:32.” nếu thời điểm này thực sự được ghi nhận |
| Phiếu bị từ chối do quy tắc dữ liệu | “Thử lại sau” | “Phiếu thiếu mã thiết bị. Bổ sung thông tin để gửi lại.” |
| Dữ liệu trên máy chủ đã thay đổi | “Conflict 409” | “Phiếu này đã được cập nhật từ thiết bị khác. Xem các thay đổi trước khi tiếp tục.” |

Đối với thông báo mang thời gian, cần lấy mốc thời gian từ sự kiện thật (lưu cục bộ, máy chủ xác nhận, lần đồng bộ gần nhất). Không tạo cảm giác dữ liệu “vừa cập nhật” chỉ vì người dùng mới mở màn hình.

### Thông báo vừa đủ, không gây mệt mỏi

Không nên hiện hộp thoại chặn người dùng sau mỗi lần mạng chập chờn. Nếu người dùng đang điền biểu mẫu và vẫn được lưu cục bộ, một nhãn trạng thái thường hữu ích hơn một hộp thoại phải bấm “Đóng” liên tục. Dùng cảnh báo nổi bật khi có nguy cơ mất dữ liệu, cần xác thực lại, phải xử lý xung đột hoặc tác vụ bắt buộc trực tuyến không thể thực hiện.

Một khi trạng thái đã chuyển thành “Đã đồng bộ”, có thể giảm độ nổi bật của nhãn. Với nhiều bản ghi, màn hình “Đồng bộ” nên cho thấy **tổng số chờ, số lỗi, số cần người dùng xử lý**, thay vì gửi hàng loạt thông báo giống nhau.

## 6. Offline-first và lựa chọn chiến lược dữ liệu

**Offline-first** nghĩa là những luồng đã chọn được thiết kế để dựa vào nguồn dữ liệu cục bộ một cách có chủ đích, rồi đồng bộ với máy chủ theo quy tắc rõ ràng. Nó không có nghĩa mọi màn hình đều chạy được mà không có mạng.

Ba hướng thường gặp:

| Chiến lược | Cách vận hành | Dùng khi |
| --- | --- | --- |
| **Online-first với phương án lỗi** | Truy vấn máy chủ, báo lỗi rõ và có thể hiển thị cache khi không liên lạc được | Thông tin phải mới; hành động cần xác nhận trực tuyến |
| **Cache cho chế độ chỉ xem** | Hiển thị bản đã tải, kèm thời điểm cập nhật; thử làm mới khi có thể | Danh mục, tài liệu, lịch xem ngoại tuyến |
| **Offline-first có hàng đợi ghi** | Đọc/ghi cục bộ, lưu ý định thay đổi, đồng bộ bất đồng bộ | Nhập biểu mẫu, ghi chú hiện trường, dữ liệu thu thập trong vùng sóng yếu |

Đối với dữ liệu có thể thay đổi từ nơi khác, “dữ liệu cục bộ” có thể đã cũ. Cần quyết định thông tin nào được phép cũ và trong bao lâu. Ví dụ:

- Danh sách loại sự cố có thể dùng bản đã tải nếu vẫn phù hợp quy tắc nghiệp vụ.
- Chỉ tiêu tồn kho, số dư hoặc kết quả phê duyệt có thể yêu cầu truy vấn trực tiếp.
- Dữ liệu ngoại tuyến nhạy cảm có thể cần thời hạn lưu cục bộ, kiểm soát người dùng trên thiết bị và chính sách xóa riêng.

**Tải trước theo nhu cầu:** nếu biết người dùng sẽ xuống vùng mất sóng, cung cấp thao tác “Tải dữ liệu cho chuyến công tác” và thông báo dung lượng cần thiết. Phải phân biệt “đã tải đủ dữ liệu cần thiết” với “đã tải một phần”; tránh để người dùng phát hiện thiếu tài liệu sau khi đã offline.

## 7. Lưu thay đổi và đồng bộ mà không gây mất/trùng dữ liệu

### 7.1. Luồng ghi an toàn

Với một phiếu kiểm tra có thể tạo offline, trình tự khuyến nghị:

1. Người dùng chỉnh sửa; giao diện giữ dữ liệu đang nhập và hiển thị trạng thái lưu phù hợp.
2. Ứng dụng kiểm tra những điều kiện có thể kiểm tra cục bộ; chỉ xác nhận “đã lưu” sau khi thao tác ghi bền vững thành công.
3. Phiếu, tệp đính kèm và một tác vụ đồng bộ liên quan được lưu với định danh ổn định.
4. Bộ đồng bộ chọn công việc khi đủ điều kiện, thực hiện yêu cầu, ghi nhận phản hồi và cập nhật trạng thái.
5. Chỉ khi máy chủ xác nhận đúng phiên bản/tác vụ thì giao diện mới chuyển thành “Đã đồng bộ”.

Không nên đưa yêu cầu mạng vào một nút bấm duy nhất rồi xóa mọi dữ liệu khỏi bộ nhớ sau khi bấm. Phải tính đến việc tiến trình bị kết thúc ngay giữa gửi và nhận phản hồi.

### 7.2. Định danh và gửi lại an toàn

Mỗi thao tác tạo bản ghi nên có **mã thao tác do client tạo một lần và giữ nguyên qua mọi lần thử lại**. Máy chủ cần biết cách loại bỏ hoặc trả lại kết quả cũ đối với yêu cầu lặp. Với thao tác cập nhật, cần quy tắc xử lý phiên bản và điều kiện ghi tương ứng.

Ví dụ một mô hình lưu cục bộ khái niệm (tên trường chỉ có tính minh họa):

~~~json
{
  "localId": "inspection-local-51",
  "operationId": "op-51-create",
  "recordVersion": 3,
  "syncState": "pending",
  "lastLocalSave": "2026-12-15T07:30:00Z",
  "lastServerAck": null,
  "attachmentIds": ["photo-1", "photo-2"]
}
~~~

**Điểm cần nhớ:** hai lần chạm “Thử lại” cùng một ý định tạo phiếu phải dùng cùng mã thao tác để tránh phát sinh hai phiếu. Nếu người dùng cố ý tạo **phiếu mới**, đó là ý định mới và phải có mã mới. Việc tránh trùng thực sự cần được thực hiện ở cả ứng dụng và máy chủ.

### 7.3. Tác vụ có nhiều bước

Phiếu và ảnh có thể được tải lên thành nhiều yêu cầu, dẫn đến tình huống “biểu mẫu đã gửi, còn ảnh chưa gửi”. Có hai hướng:

- Nếu nghiệp vụ chỉ chấp nhận phiếu đầy đủ, giữ trạng thái **“Đang hoàn tất đồng bộ”** cho đến khi cả dữ liệu và ảnh được xác nhận.
- Nếu nghiệp vụ cho phép nhận trước nội dung rồi bổ sung ảnh, biểu diễn trạng thái **từng phần** và không nói quá mức độ hoàn tất.

Thiết kế API và UI phải thống nhất thế nào là “hoàn tất”. Không dùng một nhãn thành công chung cho hai hợp đồng nghiệp vụ khác nhau.

### 7.4. Thử lại có điều kiện

Lỗi tạm thời có thể được thử lại tự động theo chính sách: tăng khoảng chờ dần và thêm độ ngẫu nhiên để tránh nhiều thiết bị cùng gửi dồn. Khi máy chủ chỉ ra giới hạn tần suất hoặc thời điểm thử lại phù hợp, client cần tuân thủ hướng dẫn áp dụng.

Không nên tự động thử mãi với lỗi dữ liệu không hợp lệ, không đủ quyền hoặc phiên đăng nhập hết hiệu lực. Khi lỗi cần người dùng hành động, trạng thái phải chuyển sang “Cần xử lý”, kèm cách xử lý cụ thể.

## 8. Thiết kế trải nghiệm giải quyết xung đột

Xung đột xuất hiện khi một phiếu được sửa trên điện thoại lúc offline và đồng thời bị người khác cập nhật trên máy chủ. Không phải mọi xung đột đều xử lý được bằng “ai lưu sau thì thắng”.

Ví dụ: kỹ thuật viên đánh dấu “Thiết bị đã sửa”, còn điều phối viên cùng lúc đổi lịch và thêm ghi chú an toàn. Nếu ứng dụng ghi đè cả bản ghi theo ảnh chụp cũ, có thể làm mất ghi chú an toàn.

Quy trình UX có thể gồm:

1. Hệ thống phát hiện phiên bản phía máy chủ khác với phiên bản mà bản sửa cục bộ dựa trên.
2. Lưu nguyên bản sửa chưa đồng bộ; không âm thầm xóa nó.
3. Với các trường an toàn để tự hợp nhất (chẳng hạn các trường khác nhau, không phụ thuộc nhau), áp dụng quy tắc nghiệp vụ đã thống nhất.
4. Khi không thể tự quyết định, hiển thị so sánh **“Bản trên thiết bị”** và **“Bản trên máy chủ”**, nêu rõ dữ liệu có nguy cơ bị thay thế.
5. Người có quyền chọn cách xử lý; thao tác này lại tạo yêu cầu đồng bộ mới cần được xác nhận.

| Loại dữ liệu | Cách xử lý có thể cân nhắc | Rủi ro nếu áp dụng máy móc |
| --- | --- | --- |
| Ghi chú cá nhân độc lập | Lưu hai phiên bản, cho người dùng hợp nhất | Mất đoạn văn nếu ghi đè |
| Các trường không liên quan | Gộp theo trường sau khi kiểm tra quy tắc | Các trường có thể thực tế phụ thuộc nhau |
| Trạng thái phê duyệt | Tuân theo quyền và quy trình máy chủ | Người chưa có quyền có thể “phê duyệt” offline |
| Số lượng/tồn kho | Phải áp dụng quy tắc giao dịch phía máy chủ | Dùng “bản cập nhật cuối” có thể sai số |
| Ảnh minh chứng | Giữ ảnh có định danh riêng, xử lý bản đính kèm trùng | Ghi đè mất bằng chứng hiện trường |

**Quyết định về xung đột là quyết định nghiệp vụ và trải nghiệm**, không chỉ là lựa chọn thuật toán đồng bộ. Khi sản phẩm liên quan thông tin quan trọng hoặc thao tác khó đảo ngược, ưu tiên minh bạch và khả năng kiểm tra lịch sử hơn thao tác hợp nhất tự động thiếu kiểm soát.

## 9. Tải ảnh và dữ liệu lớn trên kết nối yếu

Ảnh, video hoặc tài liệu ngoại tuyến có thể tiêu tốn dung lượng lưu trữ và băng thông. Nếu người dùng chụp 10 ảnh rồi mất mạng, một thông báo “Đang gửi” chung có thể không cho họ biết điều gì đang xảy ra.

Đề xuất giao diện cho từng tệp:

- Hiển thị ảnh thu nhỏ đã lưu cục bộ, có trạng thái “Chờ tải lên”, “Đang tải”, “Đã tải lên”, “Cần thử lại”.
- Thể hiện tiến độ theo tệp **nếu lớp truyền tải đo được tiến độ có ý nghĩa**. Không dùng thanh phần trăm giả hoặc nhảy lên 100% trước khi máy chủ xác nhận.
- Nếu phù hợp, hỗ trợ tải theo phần hoặc tiếp tục tải sau gián đoạn; khả năng này đòi hỏi cơ chế ở cả client lẫn server.
- Cho phép người dùng chọn chỉ tải ảnh dung lượng lớn khi có Wi-Fi nếu sản phẩm có chính sách ấy; phải có giải thích về việc đồng bộ có thể chậm.
- Báo lỗi thiếu dung lượng trước khi hoặc trong lúc lưu; không được khẳng định ảnh đã lưu nếu thao tác ghi thất bại.

Với tệp lớn, nên cân nhắc nén/đổi kích thước theo yêu cầu chất lượng, nhưng không tự giảm chất lượng ảnh dùng làm bằng chứng kỹ thuật nếu độ phân giải là điều kiện nghiệp vụ. Tách rõ “ảnh đã lưu trong điện thoại” và “ảnh đã được máy chủ nhận”.

## 10. Giới hạn nền tảng Android/iOS ảnh hưởng trực tiếp tới UX

Ứng dụng di động không tự quyết định được tất cả thời điểm chạy. SDK và hệ điều hành quản lý vòng đời, quyền, bộ nhớ, pin, mạng và tác vụ nền; thiết kế giao diện cần phản ánh những giới hạn này.

| Khía cạnh | Android | iOS | Hệ quả cho UX |
| --- | --- | --- | --- |
| Vòng đời | Activity và tiến trình có thể bị tạo lại/kết thúc; trạng thái cần lưu phù hợp | App/Scene có thể bị chuyển nền, tạm dừng hoặc chấm dứt | Bản nháp quan trọng phải được ghi bền vững, khôi phục sau khi mở lại |
| Đồng bộ nền | WorkManager hỗ trợ nhiều công việc có thể trì hoãn, có điều kiện | BackgroundTasks cho phép hệ thống quyết định cơ hội chạy cho những loại công việc phù hợp | Không cam kết “sẽ gửi ngay lập tức” khi ứng dụng đóng hoặc thiết bị offline |
| Quyền truy cập | Cơ chế cấp quyền theo API và phiên bản Android; phạm vi có thể bị giới hạn | Mô tả mục đích, xin quyền và các điều kiện truy cập theo API iOS | Luôn có nhánh từ chối/thu hồi quyền, nhất là camera và ảnh |
| Lưu dữ liệu | SQLite/Room, tệp trong phạm vi ứng dụng, giải pháp bảo vệ bí mật | SQLite/Core Data/SwiftData, tệp trong sandbox, Keychain | Chọn cơ chế lưu đáng tin cậy và bảo vệ dữ liệu phù hợp |
| Kết nối | Trạng thái kết nối và khả năng đến dịch vụ là hai khái niệm khác nhau | Tương tự, đường mạng hiện diện chưa đảm bảo API thành công | Hiển thị trạng thái dựa trên kết quả thực, tránh đoán nguyên nhân quá mức |

### 10.1. Thiết kế theo khả năng chạy nền thực tế

Một bộ đồng bộ có thể xếp lịch công việc, nhưng không bảo đảm hệ điều hành sẽ thực thi vào một thời điểm chính xác. Trên cả Android và iOS, thời điểm chạy phụ thuộc phiên bản hệ điều hành, trạng thái thiết bị, ràng buộc năng lượng và loại tác vụ.

Vì vậy, thông điệp “Sẽ đồng bộ lúc 15:00” chỉ hợp lý nếu hệ thống thật sự có hợp đồng bảo đảm điều đó. Phần lớn trường hợp nên dùng “Sẽ thử đồng bộ khi kết nối và điều kiện thiết bị cho phép”. Khi người dùng đang mở ứng dụng và cần hoàn tất ngay, có thể cho họ thực hiện thao tác gửi trực tiếp và chờ phản hồi máy chủ.

### 10.2. Khôi phục sau khi hệ điều hành kết thúc tiến trình

Không thể chỉ lưu bản nháp vào bộ nhớ của một màn hình rồi đợi sự kiện “ứng dụng đóng” để ghi xuống đĩa. Hệ thống có thể kết thúc tiến trình mà không cho ứng dụng kịp thực hiện callback mong muốn. Những thay đổi quan trọng cần được ghi tại các mốc thích hợp, ví dụ khi chỉnh sửa xong một trường, khi chuyển bước hoặc theo cơ chế lưu tự động đã kiểm thử.

Sau khi mở lại ứng dụng, hiển thị bản nháp gần nhất đã lưu bền vững, các thao tác đồng bộ đang chờ và lỗi cần người dùng xử lý. Không tự xóa hàng đợi chỉ vì lần trước ứng dụng đang ở trạng thái “đang gửi”.

### 10.3. Khi dùng Flutter, React Native hoặc Kotlin Multiplatform

Giải pháp đa nền tảng có thể dùng chung phần lớn giao diện và mô hình trạng thái, nhưng quyền truy cập, background scheduling, lưu tệp và giới hạn tiến trình vẫn cần được kiểm tra trên từng hệ điều hành. Plugin hoặc cầu nối native phải thể hiện chính xác kết quả lưu/gửi và chuyển trạng thái về lớp giao diện.

Không nên suy luận rằng một ca đồng bộ thành công trên thiết bị Android sẽ tự động thành công với cùng kịch bản trên iOS. Quy trình kiểm thử hai nền tảng vẫn bắt buộc.

## 11. Bảo vệ dữ liệu và quyền riêng tư trong chế độ ngoại tuyến

Offline-first tạo thêm trách nhiệm: dữ liệu ở lại trên thiết bị khi mạng không có hoặc khi người dùng chưa đăng xuất.

- **Phân loại dữ liệu:** thông tin công khai có thể cache dễ hơn tài liệu nội bộ, dữ liệu cá nhân hoặc bí mật nghiệp vụ.
- **Kiểm soát truy cập:** xác định ứng dụng có cho xem dữ liệu khi phiên đăng nhập đã hết hạn hay không; tránh để người dùng khác trên cùng thiết bị thấy bản nháp của tài khoản trước.
- **Lưu bí mật:** không lưu token hoặc khóa bí mật dạng văn bản thuần trong log, bộ nhớ cache hoặc tệp cấu hình. Dùng cơ chế bảo vệ thích hợp của nền tảng, như Keychain trên iOS và giải pháp bảo vệ khóa dựa trên Android Keystore.
- **Xóa và đăng xuất:** thiết kế rõ dữ liệu đã đồng bộ, bản nháp chưa đồng bộ và tệp tạm sẽ được xử lý như thế nào khi đăng xuất, chuyển tài khoản hoặc xóa dữ liệu.
- **Thời hạn và dung lượng:** xác định khi nào dữ liệu cũ có thể được dọn, có cần thông báo trước hay không; không âm thầm xóa phiếu chưa đồng bộ.
- **Bản sao lưu và khôi phục:** việc sao lưu cục bộ qua cơ chế hệ điều hành phải được đánh giá theo loại dữ liệu và quy định sản phẩm.

Một xung đột thường gặp: người dùng bấm “Đăng xuất” khi còn 3 phiếu chưa gửi. Không nên xóa âm thầm. Tùy chính sách dữ liệu, ứng dụng có thể yêu cầu người dùng gửi xong, cảnh báo rõ dữ liệu sẽ bị xóa hoặc lưu dữ liệu theo cách được phép và có thể khôi phục sau xác thực. Chính sách phải nhất quán với mô hình tài khoản và quy định bảo vệ dữ liệu áp dụng.

## 12. Thiết kế trợ năng và khả năng sử dụng trong điều kiện thực tế

Mạng yếu thường xuất hiện khi người dùng đang di chuyển, đeo găng tay, sử dụng màn hình nhỏ hoặc làm việc dưới ánh sáng mạnh. Giao diện cần giảm thao tác dư và tránh phụ thuộc vào tín hiệu khó nhận thấy.

Các nguyên tắc thiết kế:

1. **Nhãn trạng thái bằng chữ:** không chỉ dùng biểu tượng đám mây hoặc màu đỏ/vàng/xanh. Nhãn cần đọc được qua trình đọc màn hình.
2. **Thông báo thay đổi vừa đủ:** khi đồng bộ hoàn thành hoặc thất bại, cập nhật vùng trạng thái phù hợp; tránh phát thông báo trợ năng liên tục theo từng phần trăm.
3. **Nút hành động rõ:** “Thử lại gửi phiếu”, “Xem lỗi”, “Xem bản nháp” rõ nghĩa hơn “OK” hoặc “Retry”.
4. **Giữ dữ liệu nhập:** không đặt lại biểu mẫu khi người dùng đổi mạng, xoay màn hình hoặc mở lại ứng dụng.
5. **Tránh khóa toàn màn hình:** những phần việc không cần máy chủ nên tiếp tục được ngay cả khi một tác vụ mạng đang chờ.
6. **Hỗ trợ thao tác chậm:** người dùng có thể cần thời gian đọc cảnh báo và sửa xung đột, không nên tự đóng màn hình so sánh dữ liệu sau vài giây.
7. **Cung cấp đường phục hồi:** khi lỗi lặp lại, người dùng cần biết còn dữ liệu cục bộ không, có thể thử lại ở đâu và liên hệ hỗ trợ như thế nào.

Một thanh trạng thái ngoại tuyến không nên chiếm phần lớn màn hình. Hãy đặt thông điệp ở nơi dễ nhận thấy nhưng không cản trở hành động quan trọng.

## 13. Tình huống thực hành: một ca kiểm tra tại công trình

### 13.1. Bối cảnh và yêu cầu

Giả sử kỹ thuật viên cần kiểm tra 12 hạng mục của một thiết bị, ghi chú và chụp tối đa 3 ảnh. Người dùng có thể làm việc trong hầm kỹ thuật không có sóng. Khi ra ngoài, ứng dụng cần gửi phiếu và ảnh cho máy chủ. Việc xác nhận phiếu **đã nộp** chỉ có giá trị sau khi máy chủ trả kết quả.

Mục tiêu UX:

- Người dùng vẫn mở được danh sách công việc đã tải trước, nhập và lưu phiếu khi không có mạng.
- Mỗi ảnh được lưu dưới dạng tệp cục bộ có liên kết với phiếu, kể cả khi ứng dụng khởi động lại.
- Khi chọn “Hoàn tất tại hiện trường”, ứng dụng kiểm tra dữ liệu cục bộ rồi đặt phiếu vào hàng đợi; không hiển thị sai rằng đã nộp lên máy chủ.
- Khi có mạng, ứng dụng thử gửi theo điều kiện hệ thống cho phép; người dùng có thể xem trạng thái và gửi thủ công khi đang mở ứng dụng.
- Nếu có người khác thay đổi phiếu trên máy chủ, ứng dụng không được ghi đè bản ghi một cách âm thầm.

### 13.2. Phác thảo luồng màn hình

~~~text
Danh sách công việc
  [Thông tin lần cập nhật: 08:15]
  3 phiếu chờ đồng bộ  >  [Xem]

Phiếu kiểm tra: TB-208
  12/12 hạng mục đã nhập
  3 ảnh đã lưu trên thiết bị
  [Hoàn tất tại hiện trường]

Sau khi nhấn:
  Đã lưu trên thiết bị
  Phiếu đang chờ đồng bộ với máy chủ.
  [Xem trạng thái đồng bộ]  [Tiếp tục công việc]

Màn hình đồng bộ
  TB-208   Chờ đồng bộ         [Thử lại]
  TB-207   Cần đăng nhập lại  [Đăng nhập]
  TB-206   Đã đồng bộ lúc 08:20
~~~

Các thời điểm trong minh họa là dữ liệu ví dụ; ứng dụng thật phải lấy từ sự kiện đã ghi nhận, không đặt cố định trong giao diện.

### 13.3. Kịch bản sự cố và đáp ứng mong đợi

| Sự kiện | Phản ứng của ứng dụng | Điều kiện kiểm chứng |
| --- | --- | --- |
| Người dùng tắt mạng trước khi nhập | Vẫn mở bản đã tải, lưu biểu mẫu và ảnh cục bộ | Không mất dữ liệu hoặc treo màn hình |
| Đang gửi ảnh thì chuyển từ Wi-Fi sang 4G | Ghi nhận tác vụ chưa xác nhận, thử lại an toàn | Không tải trùng gây phiếu trùng; ảnh còn liên kết |
| Máy chủ đã lưu phiếu nhưng phản hồi bị mất | Giữ mã thao tác, xác minh hoặc gửi lại theo hợp đồng chống trùng | Máy chủ chỉ tạo một phiếu theo ý định của người dùng |
| Ứng dụng bị hệ điều hành kết thúc | Khôi phục bản nháp và hàng đợi từ lưu trữ bền vững | Không phụ thuộc callback đóng ứng dụng |
| Hết phiên đăng nhập | Tạm dừng đồng bộ phần cần xác thực, mời đăng nhập | Không xóa dữ liệu đang chờ một cách âm thầm |
| Máy chủ trả lỗi dữ liệu không hợp lệ | Hiển thị trường cần sửa, giữ nội dung đã nhập | Không lặp lại vô hạn cùng lỗi |
| Có bản sửa mới trên máy chủ | Cho so sánh và xử lý xung đột theo quyền | Không tự ghi đè dữ liệu quan trọng |
| Thiết bị thiếu dung lượng khi lưu ảnh | Thông báo chưa lưu được, hướng dẫn giải phóng dung lượng | Không khẳng định ảnh đã lưu |

### 13.4. Tiêu chí nghiệm thu mẫu

- **AC-01 — Lưu bền vững:** sau khi giao diện thông báo “Đã lưu trên thiết bị”, đóng ứng dụng rồi mở lại vẫn có dữ liệu đã xác nhận lưu.
- **AC-02 — Trung thực trạng thái:** không hiện “Đã đồng bộ” trước khi nhận được xác nhận phù hợp từ máy chủ.
- **AC-03 — Gửi lại an toàn:** một thao tác tạo phiếu có thể thử lại nhiều lần mà không tạo nhiều phiếu tương ứng trên máy chủ.
- **AC-04 — Thông báo có hướng xử lý:** lỗi mạng tạm thời, lỗi dữ liệu, lỗi xác thực và xung đột dùng thông điệp/hành động khác nhau.
- **AC-05 — Gián đoạn nền:** khi hệ điều hành dừng tiến trình, ứng dụng khôi phục trạng thái và thử tiếp theo điều kiện cho phép, không hứa thời điểm chạy chính xác.
- **AC-06 — Trợ năng:** trạng thái được truyền đạt bằng chữ và có thể truy cập bằng trình đọc màn hình.

Các tiêu chí trên là đầu vào cho thiết kế và kiểm thử. Ngưỡng dung lượng, thời gian phản hồi, phiên bản hệ điều hành và thiết bị cần được xác định riêng từ yêu cầu sản phẩm thực tế.

## 14. Kiểm thử UX trên Android và iOS

### 14.1. Ma trận kiểm thử cốt lõi

Một ma trận tối thiểu nên bao phủ **loại mạng × trạng thái ứng dụng × kiểu thao tác × trạng thái dữ liệu**. Ví dụ:

| Mạng | Ứng dụng | Thao tác | Điều cần quan sát |
| --- | --- | --- | --- |
| Ngoại tuyến hoàn toàn | Đang mở | Tạo, sửa và lưu phiếu | Lưu cục bộ thành công, phản hồi rõ ràng |
| Mạng chậm | Đang mở | Tải danh sách, gửi ảnh | UI không bị khóa vô ích, tiến độ hợp lý |
| Mạng ngắt giữa chừng | Đang mở | Gửi phiếu | Lưu lại yêu cầu chờ, không nhân đôi |
| Mạng trở lại | Đang mở | Thử lại thủ công | Máy chủ xác nhận, trạng thái cập nhật chính xác |
| Mạng trở lại | Đang ở nền | Tác vụ chờ đồng bộ | Không giả định thời điểm chạy; trạng thái khôi phục chính xác |
| Không ổn định | Tiến trình bị kết thúc | Mở lại ứng dụng | Giữ bản nháp, ảnh và hàng đợi |
| Có mạng | Đang mở | Gửi với token hết hạn | Yêu cầu xác thực, không mất bản nháp |
| Có mạng | Đang mở | Đồng bộ bản đã bị sửa nơi khác | Có giao diện xử lý xung đột |

Trên cả hai hệ điều hành, cần thử trên **thiết bị thật** cùng với máy mô phỏng, bởi hành vi camera, dung lượng lưu trữ, quản lý pin, quyền và tiến trình nền có thể khác trong môi trường mô phỏng.

### 14.2. Kiểm thử những điều người dùng thực sự thấy

Không chỉ kiểm tra API trả mã thành công. Cần xác minh:

1. Người dùng có hiểu dữ liệu đang ở trên thiết bị hay trên máy chủ không?
2. Họ có biết liệu bấm lại có tạo tác vụ trùng không?
3. Sau lỗi, biểu mẫu có còn nội dung, ảnh và vị trí thao tác như trước không?
4. Khi mạng trở lại, họ có biết dữ liệu đã được máy chủ xác nhận chưa?
5. Khi không thể đồng bộ, họ có bước xử lý rõ ràng không?
6. Người dùng có thể hoàn thành luồng với trình đọc màn hình và không phụ thuộc vào màu sắc không?

Nếu có điều kiện, thực hiện thử nghiệm quan sát với người dùng mục tiêu trong bối cảnh có chuyển đổi mạng. Đo các chỉ số như **tỷ lệ mất dữ liệu, tỷ lệ thao tác gửi trùng, tỷ lệ phiếu cần can thiệp, thời gian khôi phục sau lỗi và tỷ lệ người dùng hiểu đúng trạng thái đồng bộ**.

### 14.3. Kiểm thử thất bại có chủ đích

Nhóm kỹ thuật có thể tạo lỗi mô phỏng: làm chậm phản hồi, trả lỗi xác thực, ngắt kết nối sau khi server đã xử lý nhưng trước khi client nhận phản hồi, làm đầy bộ nhớ, xóa quyền camera, thay đổi dữ liệu cùng lúc từ thiết bị khác. Với mỗi lỗi, xác định **bản ghi trên máy**, **bản ghi trên máy chủ** và **nội dung hiển thị** có nhất quán không.

Đặc biệt, kiểm thử tình huống mất phản hồi **sau khi máy chủ đã nhận yêu cầu** thường giúp phát hiện thiết kế nút “Thử lại” gây trùng dữ liệu.

## 15. Sai lầm thường gặp

**“Thiết bị có Wi-Fi là máy chủ truy cập được.”** Wi-Fi có thể không có Internet hoặc dịch vụ đang gặp lỗi. Cần dựa vào kết quả thao tác thực tế.

**“Đã lưu vào cache là dữ liệu an toàn tuyệt đối.”** Thiết bị có thể thiếu dung lượng, ứng dụng bị xóa hoặc người dùng đổi tài khoản. Phải xác định thời điểm ghi bền vững và chính sách bảo vệ dữ liệu.

**“Đã xếp lịch chạy nền nghĩa là đã gửi.”** Tác vụ nền chịu quyền quyết định của hệ điều hành. Chỉ xác nhận đã gửi khi có kết quả từ phía nhận.

**“Thử lại là gửi cùng dữ liệu với mã yêu cầu mới.”** Điều này có thể tạo bản ghi trùng khi phản hồi trước đó bị mất. Mỗi ý định tạo mới cần mã ổn định qua các lần thử lại.

**“Tất cả lỗi mạng nên dùng một hộp thoại.”** Lỗi tạm thời, hết phiên, dữ liệu bị từ chối và xung đột cần các cách xử lý khác nhau.

**“Ứng dụng đa nền tảng có một luồng UX thì hành vi nền sẽ giống nhau.”** Các SDK Android/iOS có giới hạn khác nhau, vì vậy phải kiểm thử và trình bày trạng thái dựa trên khả năng thực tế của từng nền tảng.

## 16. Bài tập tự kiểm tra

### Bài tập 1 — Viết thông báo

Một phiếu gồm 12 trường và 2 ảnh đã được lưu cục bộ. Thiết bị không có mạng. Viết nội dung cho: (a) thông báo sau khi người dùng bấm “Hoàn tất tại hiện trường”; (b) nhãn của phiếu trong danh sách; (c) thông báo khi máy chủ xác nhận toàn bộ dữ liệu sau đó. Giải thích vì sao không nên dùng chữ “Đã nộp” ở bước (a).

### Bài tập 2 — Lập sơ đồ trạng thái

Thiết kế luồng khi ứng dụng gửi phiếu, máy chủ đã nhận nhưng phản hồi bị mất. Hãy chỉ ra dữ liệu gì cần lưu trên máy, mã nào phải giữ nguyên qua lần thử lại và điều kiện nào mới cho phép hiển thị “Đã đồng bộ”.

### Bài tập 3 — Xử lý xung đột

Kỹ thuật viên sửa trường “Mô tả lỗi” khi ngoại tuyến, còn điều phối viên thay “Mức độ ưu tiên” trên máy chủ. Đề xuất quy tắc hợp nhất, cách phản hồi UI và một trường hợp mà không thể tự hợp nhất an toàn.

### Bài tập 4 — Kiểm thử hai nền tảng

Hãy lập ít nhất sáu ca kiểm thử kết hợp hai trạng thái ứng dụng (đang mở, đang ở nền), ba điều kiện mạng (ngoại tuyến, chập chờn, kết nối trở lại) và hai loại thao tác (lưu phiếu, gửi ảnh). Mỗi ca phải nêu dữ liệu mong đợi được lưu ở đâu và trạng thái giao diện hiển thị.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. (a) “Đã lưu trên thiết bị. Phiếu đang chờ đồng bộ.”; (b) “Chờ đồng bộ”; (c) “Đã đồng bộ” kèm thời điểm thực tế. Vì (a) chưa có xác nhận từ máy chủ nên không được gọi là đã nộp nếu quy trình chỉ coi nộp thành công sau xác nhận.
2. Lưu phiếu và tác vụ trong hàng đợi bền vững cùng mã thao tác cố định; máy chủ xử lý yêu cầu lặp an toàn. Nếu phản hồi bị mất thì trạng thái chưa chắc chắn, ứng dụng thử lại/xác minh và chỉ đánh dấu hoàn tất sau xác nhận có giá trị.
3. Có thể gộp hai trường khác nhau nếu không có quy tắc nghiệp vụ liên quan. Nếu sửa “Mức độ ưu tiên” phụ thuộc vào nội dung “Mô tả lỗi” thì cần người dùng có quyền xem xét; phải giữ cả bản chưa đồng bộ và bản trên máy chủ.
4. Một bộ test hợp lệ phải kiểm tra khôi phục bản nháp, không mất liên kết ảnh, không tạo phiếu trùng, không đưa ra thời điểm chạy nền không được đảm bảo, nhãn trạng thái chính xác và hành động khắc phục khi gặp lỗi.

</details>

## Tổng kết

Thiết kế trải nghiệm khi mất mạng hoặc mạng không ổn định đòi hỏi phối hợp **giao diện, trạng thái dữ liệu, lưu trữ ngoại tuyến, đồng bộ và giới hạn của SDK Android/iOS**. Điều người dùng cần nhất là sự minh bạch: thao tác nào đã được lưu, ở đâu, còn chờ điều gì và họ phải làm gì khi lỗi xuất hiện. Khi trạng thái hiển thị khớp với xác nhận thực tế, dữ liệu được giữ qua gián đoạn và các tình huống gửi lại/xung đột được xử lý có chủ đích, ứng dụng có thể duy trì niềm tin của người dùng ngay cả khi đường truyền không đáng tin cậy.
