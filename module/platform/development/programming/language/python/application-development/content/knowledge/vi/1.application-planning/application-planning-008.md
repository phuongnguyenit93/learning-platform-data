# Lựa chọn CLI, GUI desktop, giao diện dữ liệu hoặc dịch vụ web theo cách tương tác và môi trường phân phối

> **Trọng tâm bài học:** Chọn bề mặt tương tác và môi trường phân phối từ luồng công việc, người dùng và ranh giới dữ liệu cụ thể. **Nguyên tắc cốt lõi:** Loại phương án vi phạm yêu cầu bắt buộc trước khi so sánh chi phí, đồng thời giữ lõi nghiệp vụ độc lập để có thể bổ sung giao diện mà không sao chép quy tắc.

## Mục tiêu học tập

- Phân biệt CLI, GUI desktop, giao diện dữ liệu và dịch vụ web theo cách người hoặc hệ thống sử dụng.
- Tách quyết định về bề mặt tương tác khỏi quyết định về nơi thực thi, lưu dữ liệu và phân phối.
- Lập bảng ràng buộc để loại phương án không đáp ứng mạng, thiết bị, quyền cài đặt hoặc ranh giới dữ liệu.
- Thiết kế hợp đồng đầu vào, đầu ra và lỗi cho một CLI có lõi nghiệp vụ dùng chung.
- Đề xuất một lát cắt dọc cùng ca kiểm thử để kiểm chứng lựa chọn trên môi trường đích.

Một ứng dụng Python có thể thực hiện cùng một nghiệp vụ bằng nhiều cách: nhận lệnh trong terminal, mở cửa sổ trên máy người dùng, cung cấp màn hình phân tích dữ liệu hoặc phục vụ yêu cầu qua mạng. Lựa chọn này quyết định không chỉ diện mạo sản phẩm mà cả cách cài đặt, cập nhật, kiểm thử, bảo vệ dữ liệu và xử lý lỗi.

Trong phát triển ứng dụng Python, câu hỏi đầu tiên không phải là “dùng thư viện giao diện nào?”, mà là:

> Ai khởi động công việc, họ tương tác như thế nào, dữ liệu nằm ở đâu và ai chịu trách nhiệm vận hành phần mềm?

Bài này xây dựng cách trả lời câu hỏi đó để chọn hình thức ứng dụng phù hợp. Các chủ đề môi trường, phụ thuộc, cơ sở dữ liệu, API, tác vụ nền, máy chủ WSGI/ASGI, kiểm thử và đóng gói được đặt trong bối cảnh của quyết định này, không thay thế bằng một danh sách công nghệ.

## 1. Bốn hình thức và một điểm cần phân biệt

### CLI: công việc được mô tả bằng lệnh

CLI, hay giao diện dòng lệnh, nhận tham số, tùy chọn và dữ liệu đầu vào rồi trả kết quả, thông báo chẩn đoán và mã thoát. Người dùng có thể gọi nó trực tiếp hoặc để một chương trình khác gọi thay.

Ví dụ:

```text
doisoat check don-hang.csv --format json
doisoat import don-hang.csv --dry-run
```

CLI phù hợp với thao tác lặp lại, xử lý theo lô, công việc của lập trình viên, quản trị viên hoặc quy trình tự động. “Không có cửa sổ” không có nghĩa là “chỉ dành cho bản thử nghiệm”: tham số ổn định, mã thoát đúng và đầu ra có cấu trúc là một giao diện sản phẩm thực sự.

### GUI desktop: tương tác trực tiếp với ứng dụng trên máy

GUI desktop là ứng dụng có cửa sổ, nút bấm, biểu mẫu, menu hoặc các tương tác trực quan khác, chạy trên máy người dùng. Nó thường được chọn khi người dùng cần nhiều thao tác liên tiếp, tương tác với tệp hoặc thiết bị cục bộ, hoặc làm việc không có mạng.

Ví dụ: nhân viên tại quầy quét mã hàng, xem đơn, sửa số lượng và in phiếu. Một cửa sổ chuyên dụng có thể giảm số bước thao tác so với ghi nhớ nhiều lệnh.

GUI desktop vẫn có thể gọi API và dùng dữ liệu trên máy chủ. Ngược lại, có GUI không đồng nghĩa với có khả năng ngoại tuyến: nếu mọi thao tác đều phụ thuộc vào API, mất mạng vẫn làm ứng dụng ngừng phục vụ.

### Giao diện dữ liệu: thao tác xoay quanh bảng, bộ lọc và biểu đồ

Trong bài này, **giao diện dữ liệu** là giao diện thiên về xem, lọc, đối chiếu, phân tích hoặc điều khiển một quy trình dữ liệu. Nó có thể gồm bảng có thể tương tác, bộ chọn khoảng thời gian, biểu đồ và nút xuất báo cáo. Nó không chỉ có nghĩa là một màn hình quản trị cơ sở dữ liệu.

Ví dụ: chuyên viên tải một tệp bán hàng, chọn kỳ đối soát, xem các dòng sai lệch, điều chỉnh giả định và tải báo cáo.

“Giao diện dữ liệu” mô tả **kiểu trải nghiệm**, không xác định duy nhất nơi chạy. Nó có thể là:

- Một màn hình desktop trên máy phân tích.
- Một ứng dụng mở bằng trình duyệt nhưng chỉ chạy cục bộ.
- Một bảng điều khiển được triển khai trên máy chủ cho nhiều người dùng.

Vì vậy, chọn giao diện dữ liệu vẫn phải trả lời tiếp: chạy ở đâu, ai truy cập, có bao nhiêu người dùng đồng thời và dữ liệu được chia sẻ như thế nào?

### Dịch vụ web: giao tiếp qua mạng bằng một hợp đồng

Dịch vụ web nhận và xử lý yêu cầu qua mạng, thường qua HTTP. Bên gọi có thể là trình duyệt, ứng dụng di động, chương trình đối tác hoặc một dịch vụ khác. Nó có thể chỉ cung cấp API, cung cấp trang web hoặc phục vụ cả hai.

Ví dụ: đối tác gửi mã đơn đến một API để kiểm tra trạng thái; nhân viên đăng nhập vào trang web để xem kết quả và xử lý ngoại lệ.

Một API JSON không tự tạo ra màn hình cho người dùng không kỹ thuật. Ngược lại, có màn hình web chưa chắc đã cần một API công khai riêng cho đối tác.

### Các lựa chọn có thể kết hợp

Không nên ép bốn hình thức thành bốn hộp loại trừ nhau:

```mermaid
flowchart TD
    U["Người hoặc hệ thống sử dụng"] --> C["CLI"]
    U --> G["GUI desktop"]
    U --> D["Trình duyệt với giao diện dữ liệu"]
    U --> W["Khách gọi API"]
    C --> A["Bộ chuyển đổi giao diện tương ứng"]
    G --> A
    D --> A
    W --> A
    A --> B["Nghiệp vụ ứng dụng"]
    B --> I["Hạ tầng truy cập dữ liệu"]
    I --> S["Tệp, CSDL hoặc API bên ngoài"]
```

Sơ đồ thể hiện chiều gọi, không khẳng định các lớp nằm trên cùng một máy. Chẳng hạn, bộ chuyển đổi HTTP và nghiệp vụ có thể ở máy chủ trong khi trình duyệt ở máy người dùng; quyết định phân phối vẫn phải được ghi riêng.

Ví dụ, một sản phẩm có thể dùng dịch vụ web làm nơi lưu dữ liệu chung, giao diện dữ liệu cho chuyên viên và CLI cho tác vụ quản trị. Tuy nhiên, mỗi giao diện bổ sung đều làm tăng chi phí kiểm thử, hỗ trợ và duy trì hợp đồng. Chỉ thêm khi có một nhóm người dùng hoặc một luồng công việc cụ thể cần nó.

## 2. Mô tả cách tương tác trước khi chọn công nghệ

Hãy viết một luồng công việc thật, không chỉ viết “ứng dụng quản lý bán hàng”. Một mô tả có ích gồm người dùng, đầu vào, thao tác, thời gian chờ, đầu ra và tình huống lỗi.

Ví dụ:

> Mỗi sáng, chuyên viên chọn một tệp CSV xuất từ hệ thống bán hàng, xem các đơn có tổng tiền không khớp, lọc theo cửa hàng rồi tải báo cáo. Họ không dùng terminal. Dữ liệu không được tải ra khỏi máy công ty. Một lượt xử lý có thể mất vài chục giây.

Mô tả này tạo ra những câu hỏi cần giải quyết:

- Người dùng cần xem và chỉnh trước khi xác nhận, hay chỉ nhận kết quả cuối cùng?
- Thao tác có được gọi tự động, không có người ngồi trước máy không?
- Công việc có phải tiếp tục nếu người dùng đóng cửa sổ hoặc ngắt kết nối không?
- Có cần dùng thiết bị, thư mục hoặc phần mềm khác trên máy không?
- “Không rời máy công ty” nghĩa là không rời máy cá nhân, không rời mạng nội bộ hay không rời một vùng lưu trữ được phê duyệt?

Các câu trả lời này có giá trị hơn việc chọn hình thức vì một bản trình diễn trông hấp dẫn.

### Ba nhịp tương tác thường gặp

| Nhịp tương tác | Đặc điểm | Hình thức thường đáng xem xét |
|---|---|---|
| Gửi việc rồi nhận kết quả | Đầu vào rõ, ít tương tác giữa chừng | CLI, API hoặc tác vụ nền |
| Quan sát rồi điều chỉnh | Người dùng lọc, thử giả định, xem bảng/biểu đồ nhiều lần | Giao diện dữ liệu |
| Làm việc liên tục theo bước | Nhiều biểu mẫu, phản hồi tức thì, tương tác với máy hoặc thiết bị | GUI desktop hoặc web có giao diện phù hợp |

Đây là gợi ý khởi đầu, không phải quy tắc cứng. Một công việc theo lô vẫn có thể cần màn hình xem trước; một dashboard vẫn có thể cần nút gửi tác vụ chạy dài.

## 3. Chọn hình thức và chọn nơi chạy là hai quyết định khác nhau

Một ứng dụng mở trong trình duyệt không nhất thiết nằm trên máy chủ từ xa. Một chương trình CLI cũng có thể chỉ là khách gọi một API trung tâm.

Hãy ghi riêng hai dòng trong kế hoạch:

1. **Bề mặt tương tác:** CLI, cửa sổ desktop, bảng điều khiển dữ liệu, trang web hoặc API.
2. **Mô hình thực thi và phân phối:** chạy cục bộ, chạy trên máy chủ hay kết hợp cả hai.

### So sánh các mô hình triển khai

| Mô hình | Ai cài và cập nhật? | Dữ liệu thường được xử lý ở đâu? | Trách nhiệm cần dự trù |
|---|---|---|---|
| CLI chạy cục bộ | Người dùng hoặc bộ phận quản trị máy | Trên máy đang gọi lệnh, trừ phần gửi qua mạng | Môi trường Python hoặc gói thực thi, quyền tệp, tương thích hệ điều hành |
| Desktop chạy cục bộ | Người dùng hoặc hệ thống phân phối nội bộ | Cục bộ, trên máy chủ hoặc kết hợp | Bộ cài, cập nhật, ký/phê duyệt phần mềm nếu môi trường yêu cầu, hỗ trợ nhiều máy |
| Giao diện dữ liệu cục bộ qua trình duyệt | Cài ứng dụng và khởi động tiến trình cục bộ | Thường cục bộ; phải kiểm tra đường đi của từng dữ liệu | Cổng lắng nghe, địa chỉ truy cập, vòng đời tiến trình, quyền truy cập |
| Web hoặc giao diện dữ liệu trên máy chủ | Nhóm vận hành triển khai máy chủ; người dùng mở trình duyệt | Máy chủ và các hệ thống mà nó kết nối | Xác thực, phân quyền, TLS, giám sát, sao lưu, năng lực phục vụ |
| Desktop/CLI gọi API trung tâm | Cập nhật cả máy khách và dịch vụ khi cần | Chia giữa máy khách và máy chủ | Tương thích phiên bản, bí mật truy cập, lỗi mạng và chính sách dữ liệu |

Không có mô hình nào tự động “an toàn hơn” chỉ vì vị trí chạy. Cục bộ có thể để lộ tệp, nhật ký hoặc thông tin kết nối; máy chủ có thể chia sẻ nhầm dữ liệu giữa người dùng. Phải đánh giá theo luồng dữ liệu và quyền thực tế.

### Những ràng buộc nên coi là điều kiện loại

- Người dùng phải làm việc khi hoàn toàn mất mạng: một dịch vụ chỉ có thể truy cập từ xa không đủ đáp ứng.
- Không được cài phần mềm trên máy người dùng: CLI hoặc desktop cài trực tiếp có thể bị loại, trừ khi bộ phận quản trị cung cấp cách phân phối được chấp nhận.
- Đối tác cần tích hợp bằng chương trình: chỉ cung cấp nút bấm không đáp ứng hợp đồng máy-với-máy.
- Phải truy cập thiết bị cục bộ: cần kiểm chứng khả năng truy cập, quyền và cơ chế tích hợp; không mặc định trình duyệt có đầy đủ quyền như ứng dụng desktop.
- Dữ liệu không được gửi khỏi một ranh giới cụ thể: mọi phương án đều phải chứng minh luồng dữ liệu tuân thủ ranh giới đó.

Không lấy điểm cao ở tiêu chí “dễ làm” để bù cho một điều kiện bắt buộc bị vi phạm.

## 4. Khi nào CLI là lựa chọn tốt?

### Dấu hiệu phù hợp

- Người dùng chính đã quen terminal hoặc bên gọi là một chương trình khác.
- Một lần chạy có đầu vào và đầu ra rõ ràng, có thể tái hiện bằng cùng tham số.
- Cần xử lý nhiều tệp, kết hợp với pipeline hoặc chạy từ lịch của hệ điều hành.
- Môi trường mục tiêu là máy chủ không có màn hình hoặc quy trình kiểm thử tự động.

Ví dụ: kiểm tra chất lượng một thư mục CSV, chuyển đổi tài liệu, chạy migration được kiểm soát, tạo báo cáo theo kỳ.

### Hợp đồng CLI phải được thiết kế

Một CLI đáng tin cậy cần xác định:

| Thành phần | Quyết định cần có |
|---|---|
| Cách gọi | Tên lệnh, lệnh con, đối số bắt buộc, tùy chọn và giá trị mặc định |
| Đầu vào | Định dạng tệp, mã hóa, đường dẫn và quy tắc đọc từ stdin nếu hỗ trợ |
| Kết quả | Đầu ra cho con người và đầu ra có cấu trúc cho chương trình |
| Lỗi | Mã thoát, thông báo có hành động khắc phục, phân biệt lỗi dữ liệu và lỗi hệ thống |
| Tính tự động | Không hỏi tương tác khi được gọi ở chế độ không tương tác; trả lỗi rõ khi thiếu đầu vào |
| Tác động | Chế độ xem trước, cách xác nhận thao tác phá hủy, ghi tệp nguyên tử khi cần |

Với một CLI dùng trong pipeline, nên giữ dữ liệu kết quả trên stdout và chẩn đoán trên stderr. Nếu in thanh tiến trình vào cùng luồng JSON, chương trình bên gọi có thể không đọc được kết quả.

Mã thoát phải được tài liệu hóa. Chẳng hạn, có thể quy ước `0` là thành công, `1` là không xử lý được dữ liệu hoặc gặp lỗi nghiệp vụ, `2` là cách gọi không hợp lệ. Đó là hợp đồng của ứng dụng, không phải một quy ước bắt buộc cho mọi CLI.

### Những chi phí thường bị bỏ quên

- Cài được gói không có nghĩa là mọi máy đều có đúng phiên bản Python và phụ thuộc.
- Đường dẫn có khoảng trắng, dấu tiếng Việt, ký tự shell và thư mục làm việc khác nhau đều có thể gây lỗi sử dụng.
- Một cron job hoặc tác vụ theo lịch có thể có biến môi trường và quyền khác phiên terminal của người phát triển.
- Tên tùy chọn, cấu trúc JSON và mã thoát đã được script khác dùng thì cần quản lý thay đổi như một API.

Không nên chọn CLI chỉ vì viết ít mã giao diện nếu người dùng sẽ phải nhờ người khác chạy lệnh mỗi ngày.

## 5. Khi nào GUI desktop là lựa chọn tốt?

### Dấu hiệu phù hợp

- Tương tác trên một máy là trung tâm của công việc.
- Cần chọn tệp, kéo thả, phím tắt, xem trước hoặc thao tác với thiết bị cục bộ thường xuyên.
- Người dùng không quen dòng lệnh nhưng cần làm việc nhanh và liên tục.
- Có yêu cầu ngoại tuyến thực sự và có thể lưu dữ liệu hợp lệ tại máy.

Ví dụ: công cụ ghi nhận kiểm kê trong kho không có mạng ổn định, phần mềm kiểm tra tệp thiết kế trên máy, ứng dụng nhập liệu gắn với thiết bị chuyên dụng.

### Không chặn vòng lặp giao diện

GUI thường xử lý sự kiện trên một luồng giao diện. Đọc tệp lớn, gọi mạng hoặc tính toán dài ngay trong hàm xử lý nút bấm có thể làm cửa sổ mất phản hồi.

Kế hoạch ứng dụng cần tách:

```text
Sự kiện giao diện
      |
Kiểm tra đầu vào nhanh
      |
Gửi công việc sang cơ chế nền thích hợp
      |
Nhận tiến độ/kết quả qua cơ chế an toàn của bộ công cụ GUI
      |
Cập nhật giao diện
```

Không tự ý cập nhật các thành phần GUI từ một luồng nền nếu bộ công cụ không cho phép. Việc dùng luồng, tiến trình hay hàng đợi phụ thuộc loại công việc và quy tắc của bộ công cụ giao diện.

“Chạy nền” cũng cần có nghĩa cụ thể: công việc chỉ chạy khi ứng dụng còn mở, hay phải sống sót sau khi đóng ứng dụng? Trường hợp thứ hai đòi hỏi cơ chế bền vững riêng, không chỉ một luồng trong tiến trình GUI.

### Phân phối là một phần của thiết kế

Lập danh sách hệ điều hành mục tiêu và thử phân phối sớm. Một gói chạy được trên máy phát triển chưa chứng minh rằng bộ cài chạy trên máy sạch.

Cần tính đến:

- Thư viện có phần native, tài nguyên giao diện và tệp cấu hình phải được đóng gói.
- Vị trí lưu dữ liệu phải phù hợp quyền người dùng; không giả định thư mục cài đặt luôn ghi được.
- Cách cập nhật, quay lại phiên bản trước và bảo toàn dữ liệu khi nâng cấp.
- Cách thu thập lỗi để hỗ trợ từ xa mà không gom cả dữ liệu nhạy cảm.
- Sự khác nhau về màn hình, độ phóng đại, font, phím tắt và phương thức nhập liệu.

Nếu ứng dụng đồng bộ dữ liệu ngoại tuyến lên máy chủ, phải thiết kế nhận dạng bản ghi, phát hiện trùng lặp, xung đột và quyền sửa. Đây là một bài toán nghiệp vụ, không chỉ là thêm nút “Đồng bộ”.

## 6. Khi nào giao diện dữ liệu là lựa chọn tốt?

### Dấu hiệu phù hợp

- Giá trị chính nằm ở việc giúp người dùng hiểu dữ liệu.
- Luồng điển hình là tải/chọn dữ liệu, lọc, so sánh, xem biểu đồ và xuất kết quả.
- Nhóm người dùng có cùng một số câu hỏi phân tích rõ ràng.
- Cần rút ngắn vòng lặp thử giả định và xem kết quả hơn là xây một ứng dụng nhiều quy trình phức tạp.

Ví dụ: theo dõi chất lượng dữ liệu, đối chiếu doanh số, xem kết quả mô hình hoặc kiểm tra sai lệch giữa hai nguồn.

### Tách tính toán, trạng thái và trình bày

Một bộ lọc thay đổi không nhất thiết phải đọc lại toàn bộ dữ liệu hoặc gọi lại API. Kế hoạch cần phân biệt:

1. Dữ liệu nguồn và thời điểm lấy dữ liệu.
2. Dữ liệu đã chuẩn hóa, tổng hợp hoặc tính toán.
3. Trạng thái bộ lọc và lựa chọn của từng người dùng.
4. Cách trình bày bảng và biểu đồ.

Nếu cơ chế giao diện chạy lại mã khi người dùng thay đổi một điều khiển, phải kiểm tra điều gì sẽ được chạy lại. Lệnh ghi vào cơ sở dữ liệu hoặc gửi một công việc không được vô tình lặp chỉ vì màn hình dựng lại.

### Các câu hỏi trước khi chia sẻ cho nhiều người

- Mỗi người có phiên làm việc và vùng dữ liệu riêng không?
- Bộ nhớ đệm có được dùng chung không? Khóa cache có bao gồm phạm vi người dùng hoặc tổ chức khi cần không?
- Bộ lọc trên màn hình chỉ là tiện ích trình bày hay thực sự giới hạn quyền truy cập? Phân quyền phải được thực thi ở phía đáng tin cậy, không dựa vào việc ẩn một lựa chọn.
- Một bảng rất lớn sẽ được phân trang, tổng hợp hay tải toàn bộ về máy người dùng?
- Khi hai người cùng ghi dữ liệu, điều gì ngăn ghi đè hoặc tạo bản ghi trùng?
- Khi xuất báo cáo, tệp nằm ở đâu và người dùng nào có thể tải nó?

Một dashboard nội bộ cũng cần xác thực và phân quyền nếu dữ liệu đòi hỏi. “Nội bộ” không thay thế thiết kế bảo mật.

### Khi nào nên mở rộng sang ứng dụng web nghiệp vụ?

Nếu sản phẩm chuyển từ “xem và phân tích” sang phê duyệt nhiều cấp, chỉnh sửa đồng thời, theo dõi lịch sử thay đổi và tích hợp nhiều hệ thống, cần đánh giá lại kiến trúc. Không nhất thiết phải bỏ giao diện dữ liệu, nhưng phần nghiệp vụ, lưu trữ và quyền truy cập phải đủ độc lập để hỗ trợ các quy trình mới.

## 7. Khi nào dịch vụ web là lựa chọn tốt?

### Dấu hiệu phù hợp

- Nhiều người hoặc nhiều hệ thống cần dùng cùng dữ liệu và quy tắc nghiệp vụ.
- Cần cập nhật tập trung thay vì phát hành bộ cài tới từng máy.
- Có nhu cầu tích hợp qua API, webhook hoặc ứng dụng khách khác.
- Phải truy cập từ nhiều loại thiết bị hoặc nhiều địa điểm có mạng phù hợp.

Ví dụ: hệ thống tiếp nhận đơn dùng chung cho nhiều chi nhánh, API kiểm tra giá cho đối tác hoặc cổng báo cáo có đăng nhập.

### Độ phức tạp chuyển từ cài đặt máy khách sang vận hành

Không phải cài Python cho người dùng cuối là một lợi thế phân phối, nhưng máy chủ vẫn cần được triển khai và duy trì. Kế hoạch tối thiểu phải đề cập:

- Xác thực ai đang gọi và phân quyền họ được làm gì với từng tài nguyên.
- Kiểm tra đầu vào ở phía máy chủ, kiểm soát kích thước tệp và lượng tài nguyên sử dụng.
- Cấu hình, bí mật, kết nối cơ sở dữ liệu và migration theo môi trường.
- TLS, nhật ký, giám sát, sao lưu và khả năng phục hồi.
- Triển khai phiên bản mới, kiểm tra sức khỏe và quay lui khi lỗi.
- Timeout, lỗi mạng, yêu cầu lặp lại và cập nhật đồng thời.

Một dịch vụ chỉ dành cho một nhóm nhỏ vẫn phải xác định ai chịu trách nhiệm nếu máy chủ dừng hoạt động.

### Đừng giữ mọi công việc trong một yêu cầu HTTP

Yêu cầu HTTP có thể hết thời gian chờ hoặc khách có thể đóng kết nối. Với một công việc dài cần theo dõi tiến độ và giữ kết quả, một thiết kế thường dùng là:

```text
Khách gửi yêu cầu tạo công việc
          |
Máy chủ xác thực, kiểm tra dữ liệu và ghi nhận công việc bền vững
          |
Trả mã công việc và cách xem trạng thái
          |
Worker xử lý, lưu tiến độ/kết quả
          |
Khách xem trạng thái rồi nhận kết quả khi hoàn tất
```

Trả lời “đã nhận” không đồng nghĩa với “đã làm xong”. Nếu cam kết rằng công việc không mất khi tiến trình web khởi động lại, cơ chế hàng đợi và lưu trạng thái phải đáp ứng cam kết đó. Một hàm chạy nền trong cùng tiến trình có thể không đủ.

Không tự động thử lại thao tác tạo đơn, thanh toán hoặc ghi dữ liệu chỉ vì bị timeout. Phải có chiến lược chống xử lý lặp, chẳng hạn khóa định danh yêu cầu và ràng buộc duy nhất theo nghiệp vụ.

### WSGI hay ASGI là quyết định bên trong phương án web

WSGI và ASGI là các giao diện giữa ứng dụng Python và máy chủ ứng dụng, không phải hai loại giao diện người dùng.

- WSGI phục vụ mô hình gọi ứng dụng đồng bộ theo yêu cầu/phản hồi.
- ASGI hỗ trợ mô hình bất đồng bộ và các kiểu giao tiếp như WebSocket khi toàn bộ stack liên quan hỗ trợ.

Chọn dựa trên khả năng của framework, loại kết nối, thư viện I/O và yêu cầu vận hành. ASGI không tự làm mã tính toán nặng chạy nhanh hơn, không tự chuyển lệnh chặn thành bất đồng bộ và không thay thế hàng đợi tác vụ. Chưa cần chốt WSGI/ASGI nếu còn chưa biết sản phẩm cần máy chủ hay chỉ xử lý cục bộ.

## 8. Sản phẩm mẫu: một lõi nghiệp vụ, nhiều bộ chuyển đổi giao diện

Cách giảm rủi ro chọn sai giao diện là giữ nghiệp vụ độc lập với lớp tương tác. Không để quy tắc tính tiền chỉ tồn tại trong sự kiện nút bấm, hàm xử lý HTTP hoặc hàm in ra terminal.

**Kịch bản đầu-cuối:** Một nhân viên kỹ thuật cần tính tổng một dòng hàng trên máy có Python, không cần mạng và muốn gọi lại từ script. Đầu vào là đơn giá thập phân hữu hạn không âm và số lượng nguyên dương; đầu ra là tổng tiền ở dạng văn bản hoặc JSON. Chọn CLI chạy cục bộ cho lát cắt này, không thêm máy chủ, cơ sở dữ liệu hay GUI vì chưa có nhu cầu lưu chung hoặc tương tác nhiều bước. Sản phẩm gồm hai tệp hoàn chỉnh dưới đây, chỉ dùng thư viện chuẩn; đặt chúng cùng thư mục rồi gọi lệnh minh họa.

### Ví dụ: kiểm tra tổng tiền một đơn hàng

Phần nghiệp vụ nhận kiểu dữ liệu rõ ràng và trả giá trị hoặc lỗi nghiệp vụ. Nó không hỏi người dùng, không ghi ra màn hình và không biết HTTP là gì.

```python
# order_check.py
from decimal import Decimal


class InvalidOrder(ValueError):
    pass


def calculate_total(unit_price: Decimal, quantity: int) -> Decimal:
    if not unit_price.is_finite() or unit_price < 0:
        raise InvalidOrder("Đơn giá phải là số hữu hạn không âm")
    if quantity <= 0:
        raise InvalidOrder("Số lượng phải lớn hơn 0")
    return unit_price * quantity
```

Ví dụ dùng `Decimal` cho phép biểu diễn chính xác giá trị thập phân đầu vào; một hệ thống tiền tệ thật còn phải quy định đơn vị tiền, số chữ số thập phân và cách làm tròn. Hàm trên chỉ minh họa ranh giới nghiệp vụ, không phải toàn bộ mô hình đơn hàng.

Một bộ chuyển đổi CLI mỏng có thể dùng thư viện chuẩn:

```python
# cli.py
import argparse
import json
import sys
from decimal import Decimal, InvalidOperation

from order_check import InvalidOrder, calculate_total


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Tính tổng tiền một dòng hàng")
    parser.add_argument("unit_price", help="Đơn giá, ví dụ 12500.50")
    parser.add_argument("quantity", type=int)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    try:
        total = calculate_total(Decimal(args.unit_price), args.quantity)
    except (InvalidOperation, InvalidOrder) as exc:
        print(f"Dữ liệu không hợp lệ: {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        # Chuỗi giữ nguyên giá trị thập phân, tránh đổi sang float.
        print(json.dumps({"total": str(total)}))
    else:
        print(f"Tổng tiền: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Với hai tệp trong cùng thư mục, cách gọi minh họa là:

```text
python cli.py 12500.50 2 --json
```

Kết quả mong đợi trên stdout:

```json
{"total": "25001.00"}
```

Lệnh hợp lệ kết thúc với mã thoát `0` và không ghi chẩn đoán lên stderr. Ví dụ không có bước làm tròn tiền tệ riêng hay tự chuyển đổi đơn vị; bên gọi phải thống nhất đơn vị trước khi truyền giá trị. Các giá trị minh họa nằm trong độ chính xác mặc định của `Decimal`; triển khai thật còn phải chốt giới hạn độ lớn đầu vào, ngữ cảnh độ chính xác và chính sách làm tròn thay vì mặc định mọi phép nhân đều chính xác với độ dài bất kỳ.

### Phân tích thiết kế và nhánh ngoại lệ

1. **CLI cục bộ đúng với bên gọi:** script có thể truyền tham số và đọc JSON mà không cần mở cửa sổ hay duy trì dịch vụ mạng. Nếu người sử dụng chính chuyển thành nhân viên không dùng terminal, cần đánh giá lại lớp tương tác chứ không đổi công thức tính.
2. **Lõi nhận kiểu dữ liệu miền:** `calculate_total` dùng `Decimal` và số nguyên, không phụ thuộc `argparse` hoặc HTTP. Điều này cho phép kiểm thử quy tắc giá/số lượng độc lập và tái sử dụng cho giao diện khác.
3. **Bộ chuyển đổi chịu trách nhiệm hợp đồng:** CLI chuyển chuỗi thành kiểu dữ liệu, tách stdout/stderr và quy định mã thoát. Giá trị JSON là chuỗi thập phân để tránh đổi qua số thực nhị phân trước khi bên nhận xử lý.
4. **Phân phối tối thiểu nhưng có điều kiện:** hai tệp đủ cho ví dụ học tập trong môi trường có Python đã quản lý. Khi phát hành cho người dùng thật, phải thử trên môi trường sạch và chọn cách cài đặt/đóng gói phù hợp thay vì mặc định máy nào cũng có Python.

**Nhánh biên/ngoại lệ:** `python cli.py 12500.50 0 --json` vi phạm quy tắc miền, nên stdout rỗng, stderr có `Dữ liệu không hợp lệ: Số lượng phải lớn hơn 0` và mã thoát `1`. Đơn giá `NaN` cũng bị chặn bởi kiểm tra hữu hạn. Nếu số lượng là `abc`, `argparse` từ chối cách gọi và kết thúc với mã `2` trước khi gọi nghiệp vụ; đây là lỗi khác với số nguyên `0` hợp lệ về cú pháp nhưng sai nghiệp vụ. Các nhánh này không tạo kết quả JSON giả có tổng bằng `0` để che lỗi.

Nếu sau này thêm GUI, lớp giao diện chuyển văn bản từ ô nhập thành `Decimal` và số nguyên, gọi cùng hàm rồi hiện kết quả. Nếu thêm API, lớp HTTP chuyển dữ liệu yêu cầu thành kiểu dữ liệu miền, gọi hàm và ánh xạ lỗi sang phản hồi đã quy định. Không sao chép công thức sang mỗi giao diện.

### Không phải mọi thứ đều nên dùng chung

Những phần nên chia sẻ gồm quy tắc nghiệp vụ, kiểm tra tính hợp lệ theo miền và các ca sử dụng. Những phần thường riêng cho giao diện gồm:

- Cách đọc tham số CLI và cách trình bày thông báo lỗi.
- Điều hướng màn hình và trạng thái nút bấm.
- Xác thực phiên web, mã trạng thái HTTP và schema truyền qua mạng.
- Bộ lọc trình bày và cấu hình biểu đồ.

Việc kiểm tra ở lớp giao diện giúp phản hồi nhanh, nhưng không được là nơi duy nhất bảo vệ một quy tắc nghiệp vụ. Một lối gọi khác có thể bỏ qua lớp giao diện đó.

## 9. Ma trận quyết định: ưu tiên ràng buộc rồi mới chấm điểm

Thực hiện theo thứ tự:

1. Ghi các yêu cầu bắt buộc có bằng chứng.
2. Loại hoặc điều chỉnh phương án không đáp ứng.
3. So sánh các phương án còn lại theo chi phí toàn vòng đời.
4. Thử nghiệm điểm chưa chắc chắn nhất.
5. Ghi quyết định và điều kiện khiến quyết định cần được xem lại.

### Bảng câu hỏi để dùng trong buổi định hướng

| Câu hỏi | Nếu câu trả lời là “có”, điều gì cần được ưu tiên? |
|---|---|
| Bên gọi là chương trình hoặc tác vụ theo lịch? | CLI hoặc API với đầu ra, lỗi và tính tự động ổn định |
| Người dùng chủ yếu quan sát và lọc dữ liệu? | Trải nghiệm bảng/biểu đồ; tiếp tục chọn cục bộ hay máy chủ |
| Phải làm việc khi mất mạng? | Lưu trữ và thực thi cục bộ, kèm chiến lược đồng bộ nếu có |
| Phải tích hợp thiết bị cục bộ? | Kiểm chứng quyền và giao thức thiết bị trên môi trường đích |
| Không được cài phần mềm ở máy khách? | Phương án trình duyệt hoặc môi trường chạy đã được tổ chức cung cấp |
| Nhiều người sửa cùng dữ liệu? | Nguồn dữ liệu chung, kiểm soát đồng thời và phân quyền |
| Cần đổi phiên bản cho mọi người cùng lúc? | Phân phối tập trung có thể thuận lợi; vẫn kiểm tra tương thích khách/API |
| Công việc dài phải tiếp tục sau khi khách thoát? | Lưu công việc bền vững và cơ chế thực thi độc lập với phiên tương tác |

### Ví dụ chấm điểm sau khi đã qua điều kiện bắt buộc

Giả sử một nhóm nội bộ có mạng ổn định, không được tự cài Python và cần cùng xem dữ liệu trên máy chủ đã được phê duyệt. Hai phương án còn phù hợp là giao diện dữ liệu trên máy chủ và ứng dụng web nghiệp vụ riêng.

Nhóm thống nhất thang `1–5`, trong đó `5` luôn là tốt hơn, và các trọng số minh họa sau:

| Tiêu chí | Trọng số | Giao diện dữ liệu trên máy chủ | Web nghiệp vụ riêng |
|---|---:|---:|---:|
| Phù hợp luồng xem, lọc, xuất báo cáo | 4 | 5 | 4 |
| Công sức làm phiên bản đầu | 3 | 5 | 2 |
| Khả năng hỗ trợ quy trình phê duyệt phức tạp | 2 | 2 | 5 |
| Công sức vận hành dự kiến | 1 | 3 | 3 |
| **Tổng có trọng số** | | **42** | **35** |

Công thức là tổng của `trọng số × điểm` cho từng tiêu chí. Các điểm ở đây là giả định của tình huống, không phải thuộc tính cố định của một loại công nghệ.

Kết luận hợp lý là chọn giao diện dữ liệu cho phiên bản đầu nếu công việc thực tế chủ yếu là phân tích, đồng thời tách nghiệp vụ khỏi giao diện. Nếu phê duyệt nhiều cấp là chức năng bắt buộc ngay từ ngày đầu, không được cho điểm thấp rồi bỏ qua: phải kiểm chứng phương án đáp ứng trước khi chấm.

Ma trận giúp lộ ra lý do và giả định. Nó không biến một phán đoán chưa được kiểm chứng thành sự thật chỉ vì có con số.

## 10. Chi phí kiểm thử thay đổi theo giao diện

Lõi nghiệp vụ độc lập cho phép kiểm thử phần lớn quy tắc mà không khởi động màn hình hay máy chủ. Tuy nhiên, mỗi hình thức còn có những lỗi riêng cần kiểm tra trên môi trường phân phối thật.

| Hình thức | Ca kiểm thử bổ sung quan trọng |
|---|---|
| CLI | Tham số sai, mã thoát, stdout/stderr, đường dẫn có dấu/khoảng trắng, chạy không tương tác |
| Desktop | Đóng cửa sổ khi đang xử lý, hủy tác vụ, độ phản hồi giao diện, vị trí lưu tệp, bộ cài trên máy sạch |
| Giao diện dữ liệu | Lọc rỗng, dữ liệu lớn, dữ liệu cũ, dựng lại màn hình, cache đúng phạm vi và cách ly phiên |
| Web/API | Xác thực, phân quyền theo tài nguyên, đầu vào sai, timeout, yêu cầu lặp và truy cập đồng thời |

Nếu một giao diện dữ liệu được triển khai trên web, cần cả nhóm kiểm thử dữ liệu lẫn nhóm kiểm thử web. Nếu CLI gọi API, cần kiểm thử cả hành vi CLI khi gặp lỗi mạng và hợp đồng của API.

### Thử một lát cắt dọc trước khi xây nhiều tính năng

Một lát cắt dọc đi qua đủ các lớp cho một công việc nhỏ: nhận dữ liệu, thực hiện nghiệp vụ, lưu hoặc đọc dữ liệu cần thiết và trả kết quả trên môi trường đích.

Ví dụ, với desktop, hãy thử chọn một tệp có dấu tiếng Việt, xử lý trên nền, hiển thị tiến độ và xuất kết quả bằng bản đóng gói trên một máy sạch. Với web, hãy thử một người đăng nhập, gửi tệp, tạo tác vụ, xem trạng thái và tải kết quả chỉ thuộc quyền của họ.

Thử nghiệm này có giá trị hơn việc xây nhiều màn hình nhưng chưa từng cài ứng dụng hoặc chưa từng triển khai ra ngoài máy phát triển.

## 11. Một số tình huống lựa chọn

### Tình huống A: đội dữ liệu chuẩn hóa tệp hằng đêm

**Dữ kiện:** bên gọi là tác vụ theo lịch, tham số được xác định trước, không cần xem trước hoặc sửa giữa chừng, kết quả là một tệp và báo cáo lỗi.

**Hướng chọn:** CLI chạy trong môi trường thực thi được quản lý. Tập trung vào đầu vào/đầu ra rõ ràng, chạy không tương tác, mã thoát và nhật ký có ích.

**Điểm cần kiểm chứng:** quyền truy cập nguồn/đích khi chạy theo lịch, xử lý tệp đang được ghi, chống chạy trùng và hành vi khi chỉ một phần dữ liệu lỗi. Không cần làm dashboard chỉ để có nút “Chạy”.

### Tình huống B: nhân viên kho nhập liệu khi mạng gián đoạn

**Dữ kiện:** cần quét mã bằng thiết bị đã chọn, thao tác liên tục, phải lưu được công việc khi mất mạng, sau đó đồng bộ lên hệ thống chung.

**Hướng chọn:** khảo sát GUI desktop với lưu trữ cục bộ và một cơ chế đồng bộ rõ ràng. Dịch vụ trung tâm có thể vẫn cần cho dữ liệu dùng chung.

**Điểm cần kiểm chứng:** thiết bị và hệ điều hành đích, cách nhận diện bản ghi, xử lý hai máy sửa cùng dữ liệu và phân phối bản cập nhật. Trước khi kết luận, thử tích hợp thiết bị thật thay vì suy đoán từ bản demo giao diện.

### Tình huống C: chuyên viên đối chiếu doanh thu

**Dữ kiện:** cần lọc cửa hàng, xem đồ thị và tải báo cáo; người dùng không dùng terminal. Chưa có quy trình phê duyệt hoặc chỉnh sửa dữ liệu nguồn.

**Hướng chọn:** giao diện dữ liệu. Nếu nhiều người cần chung dữ liệu và tổ chức cho phép xử lý tập trung, triển khai trên máy chủ là một ứng viên; nếu dữ liệu phải giữ trên từng máy, đánh giá bản chạy cục bộ.

**Điểm cần kiểm chứng:** ranh giới dữ liệu, cách tải tệp, kích thước dữ liệu, trạng thái phiên và tần suất cập nhật. Không tự coi một notebook dùng để phân tích cá nhân là một sản phẩm đã sẵn sàng chia sẻ cho nhiều người.

### Tình huống D: đối tác gửi đơn từ hệ thống của họ

**Dữ kiện:** không có người bấm nút cho từng đơn, cần xác thực bên gọi, phản hồi có cấu trúc và tra cứu trạng thái xử lý.

**Hướng chọn:** dịch vụ web/API có hợp đồng rõ. Có thể bổ sung màn hình vận hành cho nhân viên nhưng màn hình đó không thay thế API tích hợp.

**Điểm cần kiểm chứng:** quyền của từng đối tác, định danh yêu cầu để chống tạo trùng, giới hạn đầu vào, phiên bản hợp đồng và cách xử lý lỗi mạng. Chỉ thêm hàng đợi nếu thời gian xử lý và yêu cầu độ bền của công việc khiến nó cần thiết.

## 12. Mẫu ghi quyết định cho ứng dụng Python

Trước khi chọn thư viện, nhóm có thể hoàn thành một bản ghi ngắn như sau:

```text
Tên ứng dụng:
Người dùng chính và người vận hành:
Một luồng công việc quan trọng:

Kiểu tương tác chính:
  [ ] Lệnh tự động hoặc thao tác theo lô
  [ ] Thao tác trực tiếp trên máy
  [ ] Xem/lọc/phân tích dữ liệu
  [ ] Truy cập hoặc tích hợp qua mạng

Hình thức giao diện đã chọn:
Nơi chạy nghiệp vụ và nơi lưu dữ liệu:
Hệ điều hành / trình duyệt / môi trường mục tiêu:
Yêu cầu mạng và khả năng ngoại tuyến:
Quyền truy cập tệp, thiết bị, cơ sở dữ liệu, API:

Điều kiện bắt buộc:
Phương án đã loại và lý do:
Giả định còn cần kiểm chứng:

Hợp đồng đầu vào, đầu ra và lỗi:
Công việc nào cần chạy nền, có cần tồn tại sau khi đóng khách không:
Cách cài đặt, cập nhật hoặc triển khai:
Cách kiểm thử trên môi trường đích:
Ai nhận cảnh báo và hỗ trợ khi có lỗi:

Lát cắt dọc đầu tiên để kiểm chứng:
Điều kiện sẽ khiến nhóm xem lại quyết định:
```

Mỗi dòng nên có câu trả lời cụ thể hoặc được đánh dấu là giả định chưa kiểm chứng. “Sau này tính” ở phần phân phối, quyền truy cập hoặc lưu dữ liệu có thể khiến ứng dụng phải đổi kiến trúc muộn.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn web vì điểm tổng cao dù bắt buộc làm việc khi mất mạng hoàn toàn | Dùng điểm ưu tiên để bù điều kiện loại; người dùng không hoàn thành nghiệp vụ ở môi trường thật | Tách bảng điều kiện bắt buộc khỏi bảng chấm điểm. Loại phương án chỉ chạy từ xa, hoặc chứng minh một luồng ngoại tuyến đầy đủ trước khi đưa lại vào so sánh |
| Giao CLI cho nhân viên không dùng terminal chỉ vì ít mã giao diện | Tối ưu công sức lập trình thay vì công việc của người dùng; họ phải nhờ người khác chạy và dễ nhập sai lệnh | Quan sát luồng chọn tệp, xem lỗi, xác nhận; thử GUI hoặc giao diện dữ liệu cho luồng đó. Chỉ giữ CLI cho nhóm kỹ thuật hoặc tự động hóa có nhu cầu cụ thể |
| Cho rằng mở bằng trình duyệt nghĩa là không cần cài đặt và luôn gửi dữ liệu lên đám mây | Nhầm bề mặt tương tác với nơi thực thi; bỏ sót tiến trình cục bộ hoặc đánh giá sai ranh giới dữ liệu | Ghi riêng máy khởi động tiến trình, địa chỉ lắng nghe, nơi lưu tệp và mọi kết nối ra ngoài. Kiểm chứng luồng dữ liệu thay vì suy từ biểu tượng trình duyệt |
| Đọc tệp lớn ngay trong hàm xử lý nút bấm, khiến cửa sổ đứng | Chặn vòng lặp sự kiện GUI; người dùng tưởng ứng dụng hỏng và bấm chạy nhiều lần | Chuyển công việc dài sang cơ chế nền phù hợp, khóa thao tác gửi trùng và gửi tiến độ về qua cơ chế an toàn của bộ công cụ GUI; thử hủy/đóng cửa sổ khi đang chạy |
| Dùng chung cache báo cáo chỉ theo tên tệp, rồi ẩn bộ lọc để “phân quyền” | Cache không có phạm vi chủ sở hữu và giao diện không phải ranh giới tin cậy; người dùng có thể nhận dữ liệu của người khác | Kiểm tra quyền ở máy chủ khi đọc/xuất kết quả, lưu chủ sở hữu và dùng khóa cache có phạm vi phù hợp; kiểm thử hai tài khoản cùng tên tệp nhưng khác nội dung |
| Trả “đã nhận” rồi chỉ giữ tác vụ trong bộ nhớ của tiến trình web | Nhầm chạy nền với lưu bền vững; khởi động lại có thể làm mất việc đã cam kết | Ghi bản ghi công việc và dữ liệu cần thiết vào nơi bền vững, dùng cơ chế thực thi độc lập đáp ứng yêu cầu phục hồi; thử khởi động lại trong môi trường kiểm thử nếu hợp đồng cam kết chịu được sự cố đó |

## Bài thực hành

### Bài 1. Phân loại bên gọi và bề mặt tương tác

Ba nhu cầu độc lập có dữ kiện sau:

- A: tác vụ theo lịch đọc một thư mục CSV mỗi đêm trên máy chủ đã quản lý, không cần xem trước, trả tệp kết quả và mã thoát.
- B: ba chuyên viên không dùng terminal cần chọn bộ lọc, xem bảng/biểu đồ và xuất báo cáo trên máy chủ nội bộ được phép sử dụng; không có chỉnh sửa dữ liệu.
- C: hệ thống đối tác gửi mã đơn qua mạng để lấy trạng thái, không có người bấm nút cho từng lần hỏi.

**Đầu ra:** bảng ba hàng, mỗi hàng ghi bên gọi, bề mặt tương tác chính, nơi chạy nghiệp vụ đề xuất và một lý do gắn với dữ kiện. Không coi “giao diện dữ liệu” là câu trả lời đầy đủ cho nơi chạy.

### Bài 2. Xử lý ràng buộc ngoại tuyến và thiết bị

Một điểm kiểm kê có hai máy được bộ phận quản trị cho phép cài phần mềm. Nhân viên không dùng terminal, cần quét bằng thiết bị USB đã mua và lưu bản ghi khi mạng mất liên tục bốn giờ. Sau khi có mạng, dữ liệu phải đồng bộ lên máy chủ công ty; một kiện hàng có thể bị quét ở cả hai máy.

**Đầu ra:** bản ghi quyết định tối đa sáu ý gồm bề mặt tương tác, nơi lưu khi mất mạng, phương án không đáp ứng, hai phép thử với thiết bị/mạng thật và quy tắc đề xuất để nhận diện bản ghi trùng khi đồng bộ. Không giả định GUI tự có khả năng ngoại tuyến hoặc mọi thiết bị USB đều tích hợp giống nhau.

### Bài 3. Thiết kế bảng nghiệm thu hợp đồng CLI

Với sản phẩm mẫu hai tệp ở mục 8, cần nghiệm thu bốn cách gọi độc lập:

```text
python cli.py 4000.25 3 --json
python cli.py 0 3 --json
python cli.py 5 0 --json
python cli.py 5 abc --json
```

**Đầu ra:** bảng bốn hàng dự đoán stdout, loại thông báo stderr, mã thoát và lớp phát hiện lỗi. Giải thích vì sao hai lệnh cuối không được trả một JSON “thành công” có tổng bằng không. Không cần chép toàn bộ thông báo trợ giúp của `argparse`.

### Bài 4. Thiết kế tổng hợp cho công cụ đối soát

Một nhóm sáu chuyên viên cần công cụ kiểm tra tệp đối soát. Họ không dùng terminal. Mỗi lượt làm việc gồm chọn tệp, xem các dòng sai, lọc theo chi nhánh và tải báo cáo. Họ không sửa dữ liệu nguồn. Công ty cho phép xử lý dữ liệu trên một máy chủ nội bộ được phê duyệt, nhưng không cho người dùng tự cài Python. Mạng nội bộ luôn cần có để lấy tệp từ kho chung. Một lượt kiểm tra có thể kéo dài đến hai phút và kết quả phải còn truy cập được khi người dùng đóng rồi mở lại trình duyệt.

Hãy:

1. Chọn bề mặt tương tác và nơi chạy. Giải thích vì sao đây là hai quyết định riêng.
2. Nêu ít nhất ba ràng buộc bắt buộc và hai phương án không nên ưu tiên trong tình huống này.
3. Phác thảo đường đi từ tệp đến báo cáo, bao gồm nơi ghi trạng thái công việc.
4. Chỉ rõ phần nào thuộc nghiệp vụ dùng chung và phần nào thuộc giao diện.
5. Đề xuất một lát cắt dọc và các ca kiểm thử để kiểm chứng lựa chọn trước khi mở rộng.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Bài 1

| Nhu cầu | Bên gọi | Bề mặt tương tác | Nơi chạy đề xuất và lý do |
|---|---|---|---|
| A | Bộ lập lịch | CLI | Máy chủ được quản lý; đầu vào/đầu ra xác định và không cần người thao tác nên hợp đồng mã thoát phù hợp |
| B | Chuyên viên | Giao diện dữ liệu qua trình duyệt | Máy chủ nội bộ đã được phép; tập trung vào bảng, bộ lọc và báo cáo, đồng thời tránh phân phối phần mềm tới từng người |
| C | Chương trình đối tác | API của dịch vụ web | Máy chủ có thể truy cập theo chính sách mạng; bên gọi cần dữ liệu có cấu trúc chứ không phải màn hình |

Đây là các đề xuất theo dữ kiện, không khẳng định mọi dashboard phải ở máy chủ hoặc mọi CLI phải chạy trên máy chủ.

### Bài 2

1. Chọn khảo sát GUI desktop vì nhân viên thao tác liên tục với thiết bị cục bộ và không dùng terminal.
2. Lưu bản ghi vào kho cục bộ có khả năng phục hồi trên từng máy trong lúc mất mạng, ghi trạng thái chưa đồng bộ; quyền lưu dữ liệu phải được xác nhận.
3. Loại phương án chỉ gọi dịch vụ từ xa cho mọi lần quét vì nó không đáp ứng bốn giờ mất mạng; website có cơ chế ngoại tuyến riêng chỉ được xét nếu đã chứng minh đủ luồng.
4. Thử thiết bị USB thật trên hệ điều hành đích: quét một mã có ký tự đặc thù, kiểm tra nhận đủ ký tự và không ghi hai lần do một lần quét.
5. Ngắt mạng, ghi bản ghi, đóng/mở lại ứng dụng rồi kết nối lại; kiểm tra dữ liệu còn nguyên và việc đồng bộ lại không nhân đôi bản ghi.
6. Đề xuất khóa nghiệp vụ như `đợt kiểm kê + mã kiện` nếu mỗi kiện chỉ được tính một lần trong một đợt. Kèm mã sự kiện ổn định cho từng lần ghi để thử lại an toàn; máy chủ phát hiện xung đột và yêu cầu xử lý thay vì tự cộng hai lần quét. Quy tắc khóa phải được nghiệp vụ xác nhận vì có quy trình cho phép kiểm đếm lại.

### Bài 3

| Cách gọi | stdout | stderr | Mã thoát | Lớp quyết định |
|---|---|---|---:|---|
| `4000.25 3 --json` | `{"total": "12000.75"}` | Rỗng | 0 | Nghiệp vụ tính hợp lệ, CLI xuất JSON |
| `0 3 --json` | `{"total": "0"}` | Rỗng | 0 | Nghiệp vụ cho phép đơn giá không âm, nên giá 0 vẫn là đầu vào hợp lệ |
| `5 0 --json` | Rỗng | Lỗi dữ liệu, nêu số lượng phải lớn hơn 0 | 1 | Lõi nghiệp vụ phát hiện `InvalidOrder`, CLI ánh xạ lỗi |
| `5 abc --json` | Rỗng | Hướng dẫn cách gọi và lỗi số nguyên không hợp lệ | 2 | `argparse` từ chối trước khi gọi nghiệp vụ |

Số không ở lệnh thứ hai là một kết quả hợp lệ. Hai lệnh cuối không có kết quả hợp lệ; che lỗi bằng cùng giá trị đó khiến script bên gọi không phân biệt được dữ liệu đúng với thất bại.

### Bài 4

Một phương án phù hợp là giao diện dữ liệu qua trình duyệt, chạy trên máy chủ nội bộ đã được phê duyệt. Kiểu trải nghiệm được chọn vì công việc thiên về bảng, lọc và xuất báo cáo; máy chủ được chọn vì chính sách cài đặt và nhu cầu phân phối trong tình huống này.

CLI do chuyên viên tự chạy không phù hợp với cách sử dụng đã nêu. Desktop có thể được bộ phận quản trị đóng gói mà không cần người dùng tự cài Python, nhưng tạo thêm công việc phân phối không có lợi ích cục bộ hoặc ngoại tuyến rõ ràng ở đây. Không được kết luận desktop là bất khả thi chỉ từ lệnh cấm tự cài Python.

Yêu cầu lưu kết quả sau khi đóng trình duyệt loại bỏ việc chỉ giữ toàn bộ trạng thái trong phiên của khách. Máy chủ cần lưu dữ liệu công việc và kết quả theo chủ sở hữu cùng chính sách lưu giữ. Một quy trình điển hình là tiếp nhận tệp, kiểm tra đầu vào, tạo bản ghi công việc, chạy xử lý độc lập với phiên, lưu kết quả rồi cho phép tải xuống sau khi kiểm tra quyền.

Quy tắc kiểm tra đối soát, chuẩn hóa dữ liệu và tạo nội dung báo cáo nên độc lập với điều khiển giao diện. Trạng thái bộ lọc và cách hiện bảng thuộc lớp tương tác. Việc lưu tệp, ghi trạng thái và đọc cơ sở dữ liệu thuộc các thành phần hạ tầng được ca sử dụng điều phối.

Lát cắt dọc nên chứng minh một tệp đi hết luồng bằng tài khoản thật trong môi trường thử nghiệm: gửi công việc, đóng trình duyệt, mở lại, xem đúng trạng thái và tải đúng báo cáo. Cần thêm kiểm thử rằng một chuyên viên không lấy được tệp của người khác, tệp sai bị từ chối rõ ràng và gửi lặp không vô tình tạo các tác động nghiệp vụ không mong muốn. Nếu công việc phải tồn tại qua lần khởi động lại máy chủ, hãy kiểm chứng riêng yêu cầu đó; việc tồn tại qua đóng trình duyệt chưa tự chứng minh độ bền qua sự cố máy chủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “giao diện dữ liệu” và “chạy trên máy chủ” không phải hai lựa chọn loại trừ nhau?
2. Điều gì xảy ra nếu CLI in thanh tiến trình vào stdout khi chương trình bên gọi đang đọc JSON?
3. Vì sao một ứng dụng mở bằng trình duyệt vẫn có thể cần cài đặt và chạy tiến trình trên máy người dùng?
4. Tác vụ chạy ở luồng nền trong GUI có mặc nhiên tiếp tục sau khi người dùng đóng toàn bộ ứng dụng không? Cần làm rõ yêu cầu nào?
5. Vì sao chọn ASGI không tự giải quyết phép tính CPU kéo dài hoặc yêu cầu lưu công việc bền vững?
6. Một bộ lọc chỉ hiện chi nhánh của người đăng nhập đã đủ để phân quyền báo cáo chưa? Cần kiểm tra gì thêm?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Giao diện dữ liệu mô tả trải nghiệm xem/lọc/phân tích; máy chủ mô tả nơi thực thi. Cùng trải nghiệm đó có thể được triển khai cục bộ hoặc tập trung, nên phải quyết định trên hai trục riêng.
2. Đầu ra không còn là tài liệu JSON hợp lệ mà bên gọi mong đợi và có thể gây lỗi phân tích. Giữ dữ liệu ở stdout, chuyển chẩn đoán/tiến trình sang stderr theo hợp đồng đã công bố.
3. Trình duyệt có thể chỉ kết nối tới một máy chủ cục bộ do ứng dụng khởi động. Vẫn cần phân phối môi trường, quản lý tiến trình/cổng và kiểm tra kết nối ra ngoài; cách mở màn hình không tự xác định nơi xử lý dữ liệu.
4. Không. Luồng nằm trong tiến trình GUI không phải cơ chế công việc độc lập bền vững. Cần tách yêu cầu sống qua đóng cửa sổ, thoát ứng dụng và khởi động lại máy; mỗi mức cần được thiết kế và thử riêng.
5. ASGI là giao diện ứng dụng–máy chủ, hỗ trợ mô hình giao tiếp phù hợp chứ không tăng tốc thuật toán CPU hay cung cấp nơi lưu công việc. Công việc dài có thể cần tiến trình/worker riêng và lưu trạng thái bền vững theo cam kết.
6. Chưa đủ vì bộ lọc là lớp trình bày và có thể bị bỏ qua khi gọi trực tiếp. Phải kiểm tra quyền ở phía máy chủ khi đọc/tải kết quả, xác định chủ sở hữu và tránh cache dùng chung sai phạm vi; thử bằng hai tài khoản.

</details>

## Checklist trước khi xuất bản

- [ ] Bản ghi quyết định nêu rõ bên gọi và ít nhất một luồng đầu vào → thao tác → đầu ra thực tế.
- [ ] Bề mặt tương tác và nơi thực thi/lưu dữ liệu được ghi thành hai quyết định riêng, không dùng tên framework thay câu trả lời.
- [ ] Mọi điều kiện bắt buộc về mạng, cài đặt, thiết bị và ranh giới dữ liệu đã được kiểm chứng hoặc ghi giả định cùng phép thử; phương án vi phạm không được cứu bằng điểm tổng.
- [ ] Mỗi giao diện bổ sung có nhóm người dùng hoặc luồng công việc cụ thể, không chỉ thêm vì dễ trình diễn.
- [ ] Lõi nghiệp vụ có thể được gọi và kiểm thử mà không khởi động màn hình hay máy chủ; không sao chép quy tắc sang từng giao diện.
- [ ] Hợp đồng CLI/API đã xác định đầu vào, kết quả và lỗi; nếu có CLI JSON thì ca lỗi không trộn chẩn đoán vào stdout.
- [ ] Nếu có yêu cầu ngoại tuyến, đã thử mất mạng và mở lại ứng dụng, đồng thời kiểm tra trùng/xung đột khi đồng bộ.
- [ ] Nếu có tác vụ dài, đã thử độ phản hồi giao diện và ghi rõ công việc/kết quả phải tồn tại qua mức đóng khách hoặc sự cố nào.
- [ ] Nếu chia sẻ nhiều người, đã thử hai tài khoản để kiểm tra quyền đọc/xuất, cách ly phiên và phạm vi cache/kết quả.
- [ ] Lát cắt dọc đã chạy trên môi trường phân phối đích hoặc máy sạch, có người chịu trách nhiệm cập nhật/vận hành và điều kiện xem lại quyết định.

## Kết luận

Chọn hình thức ứng dụng là chọn cách người dùng hoàn thành công việc và cách đội phát triển chịu trách nhiệm đưa phần mềm đến nơi sử dụng.

- Chọn **CLI** khi đầu vào/đầu ra rõ, cần tự động hóa hoặc kết hợp với công cụ khác.
- Chọn **GUI desktop** khi thao tác cục bộ, thiết bị hoặc yêu cầu ngoại tuyến là trọng tâm đã được kiểm chứng.
- Chọn **giao diện dữ liệu** khi người dùng cần quan sát, lọc, đối chiếu và phân tích; tiếp tục xác định chạy cục bộ hay trên máy chủ.
- Chọn **dịch vụ web** khi cần truy cập tập trung hoặc một hợp đồng tích hợp qua mạng, đồng thời dự trù vận hành và bảo mật.

Giữ lõi nghiệp vụ độc lập, thử một lát cắt dọc trên môi trường đích và ghi lại các giả định. Nhờ đó, giao diện đầu tiên là một quyết định có căn cứ, không trở thành chiếc khuôn buộc toàn bộ ứng dụng phải chạy theo.

## Tài liệu tham khảo

- [Python: argparse](https://docs.python.org/3/library/argparse.html) — Tra cách khai báo đối số, kiểm tra kiểu dữ liệu, sinh trợ giúp và xử lý lỗi cách gọi CLI.
- [Python: tkinter](https://docs.python.org/3/library/tkinter.html) — Tra mô hình sự kiện và lưu ý về luồng khi xây GUI desktop, đặc biệt khi có công việc chặn giao diện.
- [Streamlit Documentation](https://docs.streamlit.io/) — Tra cách xây giao diện dữ liệu, mô hình thực thi, trạng thái phiên, cache và hướng triển khai để đánh giá phương án dashboard.
- [PEP 3333: Python Web Server Gateway Interface](https://peps.python.org/pep-3333/) — Tra ranh giới hợp đồng giữa ứng dụng Python và máy chủ WSGI, tránh nhầm WSGI với giao diện người dùng.
- [ASGI Documentation](https://asgi.readthedocs.io/en/stable/) — Tra đặc tả giao tiếp ứng dụng–máy chủ và các giao thức được hỗ trợ khi cân nhắc stack dịch vụ web.
