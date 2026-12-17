# Lập kế hoạch phát triển từ bản chạy tối thiểu đến bản có thể phát hành

> **Trọng tâm bài học:** Lập một lộ trình đưa ứng dụng Python từ lát cắt chạy xuyên suốt đến gói có thể phát hành, với đầu ra và bằng chứng kiểm chứng ở mỗi mốc. **Nguyên tắc cốt lõi:** Chỉ chuyển mốc khi điều kiện qua cổng đã đạt; khi thiếu thời gian, giảm phạm vi tính năng thay vì âm thầm bỏ kiểm soát truy cập, kiểm thử hoặc khả năng phục hồi cần thiết.

## Mục tiêu học tập

- Phân biệt bản chạy tối thiểu, bản dùng thử có ích, ứng viên phát hành và bản đã phát hành bằng bằng chứng tương ứng.
- Thiết kế lát cắt dọc đầu tiên, ghi rõ môi trường được phép chạy và thứ tự phụ thuộc giữa các đầu việc.
- Viết mốc phát triển, tiêu chí chấp nhận và điều kiện chặn phát hành có thể kiểm chứng.
- Ước lượng công sức theo khoảng, chỉ ra giả định, thời gian chờ và ảnh hưởng của yêu cầu tăng phạm vi.
- Xây dựng kế hoạch kiểm thử, đóng gói, nâng cấp dữ liệu và phục hồi gắn với rủi ro của ứng dụng Python.

## 1. Phân biệt các mốc trưởng thành của ứng dụng

Một ứng dụng Python không trở thành sản phẩm chỉ vì đã chạy được trên máy người viết. Giữa hai trạng thái đó còn có cài đặt, cấu hình, lưu dữ liệu, xử lý lỗi, kiểm thử, vận hành và khả năng quay lại bản trước khi phát hành gặp sự cố.

Lập kế hoạch phát triển là cách biến khoảng cách này thành những bước nhỏ có thể kiểm chứng. Mục tiêu không phải dự đoán chính xác mọi công việc ngay từ đầu, mà là trả lời được ba câu hỏi ở từng bước:

- Giá trị nào sẽ xuất hiện cho người dùng?
- Điều gì cần được chứng minh trước khi đầu tư tiếp?
- Bằng chứng nào cho phép chuyển sang bước sau hoặc phát hành?

Bài học đặt trong phạm vi xây dựng và phát hành ứng dụng Python: công cụ dòng lệnh, dịch vụ web, môi trường và phụ thuộc, cơ sở dữ liệu, API, tác vụ nền, máy chủ WSGI hoặc ASGI, kiểm thử và đóng gói. Không phải ứng dụng nào cũng cần tất cả các thành phần này. Kế hoạch tốt chọn đúng thành phần cần thiết và ghi rõ phần chưa làm.

Cụm từ “bản tối thiểu” thường được dùng cho nhiều thứ khác nhau. Nếu không làm rõ, nhóm có thể cho rằng một bản thử nghiệm đã đủ điều kiện phục vụ người dùng thật.

| Mốc | Câu hỏi cần trả lời | Bằng chứng điển hình | Chưa được suy ra |
|---|---|---|---|
| Thử nghiệm kỹ thuật | Hướng tiếp cận này có khả thi không? | Đoạn thử tích hợp, số đo hoặc kết luận có giới hạn | Mã thử đã sẵn sàng làm sản phẩm |
| Bản chạy tối thiểu | Luồng chính có đi xuyên qua các thành phần thiết yếu không? | Một thao tác thật từ đầu vào đến kết quả, chạy lại được | Đã an toàn để mở ra Internet |
| Bản giá trị tối thiểu | Người dùng mục tiêu có hoàn thành được một việc hữu ích không? | Nhóm dùng thử hoàn thành kịch bản đã định | Đã có đủ khả năng phục hồi hoặc hỗ trợ |
| Ứng viên phát hành | Gói dự định phát hành có đáp ứng các điều kiện đã chốt không? | Gói cài đặt hoặc ảnh triển khai, kết quả kiểm thử và diễn tập | Đã được đưa vào môi trường thật |
| Bản đã phát hành | Người dùng nhận được đúng phiên bản và hệ thống hoạt động trong điều kiện dự kiến không? | Xác nhận phiên bản, kiểm tra sau triển khai, theo dõi vận hành | Không còn cần giám sát hoặc sửa lỗi |

**Bản chạy tối thiểu là một lát cắt dọc**, không phải tập hợp các lớp chưa nối với nhau. Ví dụ với dịch vụ web, một yêu cầu tạo công việc đi từ HTTP qua kiểm tra dữ liệu, logic nghiệp vụ, kho lưu trữ rồi trả về mã định danh là một lát cắt dọc. Viết xong toàn bộ mô hình dữ liệu nhưng chưa có thao tác sử dụng được thì chưa đạt mốc đó.

Bản chạy tối thiểu có thể chỉ được phép chạy trên máy phát triển với dữ liệu giả. Nếu chưa có xác thực, phân quyền, quản lý bí mật hay sao lưu cần thiết, giới hạn này phải được ghi rõ chứ không để người khác tự suy đoán.

## 2. Bắt đầu bằng một hợp đồng phạm vi ngắn

Trước khi chia đầu việc, cần có một mô tả sản phẩm đủ cụ thể để loại bỏ việc không cần làm. Một trang ngắn thường hữu ích hơn danh sách hàng chục tính năng chưa được ưu tiên.

### Ví dụ xuyên suốt: ứng dụng công việc nội bộ

Các dữ kiện sau là giả định học tập của bài, không phải yêu cầu chung cho mọi dự án:

- Một nhóm 12 người cần ghi công việc, xem danh sách và đánh dấu hoàn thành.
- Người dùng chủ yếu thao tác qua trình duyệt; ứng dụng Python cung cấp HTTP API cho giao diện.
- Mỗi người đăng nhập bằng tài khoản riêng. Trong bản đầu, công việc thuộc về người tạo; không có chia sẻ giữa các tài khoản.
- Mỗi công việc có tiêu đề, trạng thái, thời điểm tạo và chủ sở hữu. Tiêu đề có từ 1 đến 120 ký tự sau khi bỏ khoảng trắng ở hai đầu.
- Môi trường chạy thật có một máy chủ ứng dụng. Quy mô dự kiến ban đầu dưới 5.000 công việc và tải thấp.
- Không có yêu cầu tải tệp, thanh toán, thông báo email, lịch lặp, báo cáo thống kê hay ứng dụng di động.
- Mục tiêu thử tải ban đầu: với 10 người dùng đồng thời và dữ liệu thử đại diện, 95% yêu cầu đọc danh sách hoàn tất trong 500 ms, không tính thời gian mạng bên ngoài môi trường đo. Đây là mục tiêu cần kiểm chứng, không phải cam kết đã đạt.

Một hợp đồng phạm vi có thể ghi như sau:

```text
Người dùng: thành viên nhóm nội bộ.
Việc cần làm: tạo, xem và hoàn thành công việc của chính mình.
Luồng quan trọng nhất: đăng nhập -> tạo công việc -> tìm thấy trong danh sách
                      -> đánh dấu hoàn thành -> tải lại vẫn thấy kết quả.
Giới hạn bản đầu: không chia sẻ công việc, không gửi thông báo.
Dữ liệu: công việc và thông tin tài khoản cần thiết; không thu thập thêm dữ liệu nhạy cảm.
Đích phát hành: dịch vụ web nội bộ có kiểm soát truy cập.
Thành công ban đầu: nhóm dùng thử hoàn thành được luồng chính mà không cần sửa dữ liệu thủ công.
```

“Có kiểm soát truy cập” không thể chỉ dựa vào việc URL khó đoán hoặc ứng dụng nằm trong mạng nội bộ. Bản phát hành vẫn cần xác định ai đăng nhập, ai được đọc hoặc sửa công việc nào, và thông tin xác thực được bảo vệ ra sao.

Với ứng dụng dòng lệnh, hợp đồng tương tự nhưng đổi đích phát hành thành gói cài đặt, người chạy lệnh, hệ điều hành hỗ trợ, đầu vào, đầu ra và quyền truy cập dữ liệu. Không nên đưa máy chủ HTTP hay hàng đợi vào kế hoạch nếu chúng không phục vụ nhu cầu đã xác nhận.

### Tách yêu cầu thành ba lớp

1. **Kết quả nghiệp vụ:** người dùng xem và hoàn thành đúng công việc của mình.
2. **Ràng buộc:** chạy trên môi trường được hỗ trợ, dữ liệu không mất sau khi khởi động lại, không lộ công việc của người khác.
3. **Lựa chọn triển khai:** dùng framework nào, thư viện truy cập dữ liệu nào, đóng gói bằng cách nào.

Hai lớp đầu quyết định lựa chọn ở lớp cuối. “Dùng một framework bất đồng bộ” không tự nó là kết quả có giá trị cho người dùng.

## 3. Chọn lát cắt đầu tiên và làm rõ thứ tự phụ thuộc

### Lát cắt đầu tiên nên nhỏ nhưng thật

Trong ví dụ, bản chạy tối thiểu được giới hạn vào môi trường phát triển:

1. Tạo môi trường Python sạch và cài ứng dụng theo hướng dẫn.
2. Khởi tạo kho dữ liệu thử.
3. Gửi yêu cầu tạo một công việc với chủ sở hữu thử nghiệm cố định.
4. Đọc lại công việc qua API.
5. Khởi động lại tiến trình và xác nhận dữ liệu còn tồn tại.
6. Chạy một kiểm thử tự động cho luồng này.

Chủ sở hữu cố định chỉ là điểm nối tạm thời để kiểm chứng luồng lưu dữ liệu. Nó không phải cơ chế đăng nhập và không được phép đi cùng cấu hình phát hành. Kế hoạch phải có điều kiện chặn việc đưa chế độ thử nghiệm đó lên môi trường thật.

Lát cắt này kiểm chứng sớm những rủi ro liên kết: cấu trúc gói, cấu hình kết nối, lưu trữ, xử lý yêu cầu, trả lỗi và chạy kiểm thử. Sau đó mới mở rộng sang đăng nhập, phân quyền, sửa trạng thái và giới hạn truy vấn.

### Sắp theo phụ thuộc, không chỉ theo sở thích

Một trình tự hợp lý cho ví dụ là:

```mermaid
flowchart TD
    A["M0: Phạm vi và mô hình dữ liệu tối thiểu"] --> B["M1: Cài đặt, cấu hình và luồng lưu/đọc thật"]
    A --> C["Kiểm chứng kết nối dịch vụ đăng nhập"]
    B --> D["M2: Đăng nhập, chủ sở hữu và hoàn thành công việc"]
    C --> D
    D --> E["M3: Gói triển khai, migration và quan sát vận hành"]
    E --> F["M4: Kiểm thử đúng ứng viên và diễn tập phục hồi"]
    F --> G{"Đủ bằng chứng và hết lỗi chặn?"}
    G -->|Không| H["Dừng, sửa lỗi và kiểm chứng lại"]
    H --> F
    G -->|Có| I["M5: Phát hành có kiểm soát và kiểm tra sau triển khai"]
    I --> J["Theo dõi và đóng mốc khi bằng chứng đạt"]
```

Một số việc chạy song song được. Có thể viết hướng dẫn cài đặt ngay khi xây cấu trúc gói; có thể chuẩn bị dữ liệu thử trong khi thiết kế API. Nhưng không thể xác nhận phục hồi dữ liệu khi chưa có cách sao lưu và khôi phục, cũng không thể xác nhận gói cài đặt khi chỉ chạy từ thư mục mã nguồn.

### Xử lý điều chưa chắc bằng thử nghiệm có giới hạn

Nếu một phụ thuộc chưa rõ có thể phá vỡ toàn bộ kế hoạch, hãy thử nó trước. Chẳng hạn nhóm chưa biết nơi triển khai có cho phép kết nối dịch vụ đăng nhập hay không.

Một đầu việc khám phá tốt cần có:

- Câu hỏi: môi trường đích có kết nối được dịch vụ đăng nhập với phương thức dự kiến không?
- Giới hạn thời gian: chẳng hạn nửa ngày làm việc.
- Đầu ra: bằng chứng kết nối thành công hoặc lỗi cụ thể, các lựa chọn khả thi và khuyến nghị.
- Quyết định sau thử nghiệm: tiếp tục, đổi phương án hoặc điều chỉnh phạm vi.

Không để đầu việc “tìm hiểu xác thực” kéo dài vô hạn. Cũng không mặc nhiên đưa mã thử vào sản phẩm; mã cần giữ lại vẫn phải đáp ứng yêu cầu kiểm thử, cấu hình và xử lý lỗi.

## 4. Lập các mốc có đầu ra và điều kiện qua cổng

Mỗi mốc nên kết thúc bằng một thứ có thể chạy, cài, xem hoặc kiểm chứng. “Hoàn thành 80% backend” không phải điều kiện nghiệm thu có ý nghĩa rõ ràng.

| Mốc | Giá trị hoặc rủi ro được giải quyết | Đầu ra | Điều kiện qua cổng |
|---|---|---|---|
| M0: chốt hướng | Tránh xây sai nhu cầu, lộ sớm phụ thuộc bên ngoài | Phạm vi, luồng chính, quyết định kỹ thuật ban đầu, danh sách rủi ro | Có người duyệt phạm vi; không còn phụ thuộc sống còn chưa có hướng xử lý |
| M1: chạy xuyên suốt | Chứng minh chuỗi cài đặt, API và dữ liệu nối được | Lát cắt tạo và đọc công việc trong môi trường phát triển | Cài được từ môi trường sạch; dữ liệu tồn tại sau khởi động lại; kiểm thử lát cắt chạy đạt |
| M2: dùng thử có ích | Kiểm chứng người dùng hoàn thành công việc an toàn | Luồng đăng nhập, tạo, xem, hoàn thành và cô lập dữ liệu giữa tài khoản | Người dùng thử thực hiện được kịch bản; kiểm thử truy cập chéo bị từ chối |
| M3: sẵn sàng vận hành | Không phụ thuộc thao tác tay hay máy của tác giả | Gói triển khai, cấu hình, migration, log, kiểm tra sức khỏe, hướng dẫn | Cài và nâng cấp ở môi trường tương đương đích; lỗi được nhận biết; có phương án phục hồi |
| M4: ứng viên phát hành | Chứng minh đúng gói sẽ phân phối đủ điều kiện | Phiên bản được gắn định danh, báo cáo kiểm thử, ghi chú phát hành | Kiểm thử và diễn tập đạt; không còn lỗi chặn; có người chịu trách nhiệm quyết định phát hành |
| M5: phát hành | Xác nhận thay đổi hoạt động trong môi trường thật | Bản được triển khai và kết quả kiểm tra sau triển khai | Đúng phiên bản, đúng dữ liệu, luồng chính hoạt động; giám sát không cho thấy điều kiện phải dừng |

Các mốc không buộc phải thành các giai đoạn dài, tách biệt. Một nhóm nhỏ có thể đi qua nhiều mốc trong cùng tuần. Điểm quan trọng là bằng chứng, không phải số ngày hay số tài liệu.

### “Xong đầu việc” khác “đủ phát hành”

Một đầu việc sửa trạng thái có thể được coi là xong khi:

- Hành vi khớp tiêu chí chấp nhận.
- Có kiểm thử cho đường đi thành công và lỗi liên quan.
- Không làm hỏng hành vi đã có.
- Tài liệu hoặc cấu hình bị ảnh hưởng đã được cập nhật.
- Mã đã được rà soát theo quy trình của nhóm.

Nhưng cả bản phát hành còn cần cài đặt, bảo mật, migration, quan sát, sao lưu và hỗ trợ. Hoàn thành từng tính năng không tự động chứng minh các yêu cầu tổng thể này.

## 5. Biến mốc thành backlog có thể thực hiện

Đầu việc nên đủ nhỏ để cho ra bằng chứng trong khoảng thời gian ngắn, nhưng không nhỏ đến mức chỉ là tên hàm hoặc tên tệp. Ưu tiên mô tả hành vi quan sát được.

### Ví dụ backlog đã chia nhỏ

| Mã | Đầu việc | Tiêu chí chấp nhận trọng tâm | Phụ thuộc |
|---|---|---|---|
| A1 | Cài và khởi chạy ứng dụng từ môi trường sạch | Người khác làm theo hướng dẫn, cài được gói và chạy kiểm tra sức khỏe mà không sửa mã | Quyết định môi trường Python hỗ trợ |
| A2 | Tạo công việc với dữ liệu hợp lệ | Trả về mã định danh; tiêu đề đã chuẩn hóa được lưu; đọc lại đúng dữ liệu | A1, lược đồ ban đầu |
| A3 | Từ chối tiêu đề không hợp lệ | Rỗng sau khi cắt khoảng trắng hoặc quá 120 ký tự đều bị từ chối; không ghi bản ghi | A2 |
| A4 | Xác thực và giới hạn dữ liệu theo chủ sở hữu | Chưa đăng nhập không được thao tác; tài khoản khác không đọc hoặc sửa được công việc | Hướng tích hợp đăng nhập đã được xác nhận |
| A5 | Hoàn thành công việc của mình | Trạng thái được lưu; gửi lại cùng thao tác không tạo bản sao hoặc làm sai trạng thái | A2, A4 |
| A6 | Giới hạn và phân trang danh sách | Truy vấn có giới hạn tối đa và thứ tự ổn định; danh sách rỗng vẫn có kết quả hợp lệ | A4 |
| A7 | Nâng cấp dữ liệu thử qua migration | Chạy được trên dữ liệu tạo từ bản trước; có hướng xử lý nếu migration thất bại | Lược đồ và công cụ migration |
| A8 | Cài ứng viên phát hành từ gói đã dựng | Không lấy nhầm mã trong thư mục phát triển; lệnh hoặc tiến trình dịch vụ chạy được | Gói, cấu hình, các luồng bắt buộc |
| A9 | Diễn tập sao lưu, khôi phục và dừng phát hành | Khôi phục được bản sao dữ liệu thử; xác định được phiên bản và điều kiện dừng | A7, A8 |

Các mã trên minh họa quan hệ phụ thuộc, không phải thứ tự duy nhất. A4 có thể được chuẩn bị song song với A2, nhưng bản dùng thử có tài khoản thật không được vượt qua cổng M2 trước khi A4 đạt.

### Viết tiêu chí chấp nhận như một kịch bản

```text
Cho trước:
- Tài khoản An đã đăng nhập.
- Tài khoản Bình sở hữu công việc có mã 42.

Khi:
- An yêu cầu đánh dấu công việc 42 là hoàn thành.

Thì:
- Yêu cầu bị từ chối theo chính sách API đã thống nhất.
- Không trả về nội dung riêng của công việc.
- Trạng thái trong cơ sở dữ liệu không thay đổi.
```

Kịch bản này rõ hơn “có phân quyền”. Với chính sách không tiết lộ sự tồn tại của tài nguyên, nhóm có thể chọn phản hồi không tìm thấy thay vì phân biệt “không có quyền”. Điều cần chốt là hành vi nhất quán, kiểm thử được và không làm lộ dữ liệu.

### Ưu tiên theo giá trị và rủi ro

- **Bắt buộc cho bản đầu:** hoàn thành luồng chính, cô lập dữ liệu, cài đặt, kiểm thử tối thiểu, sao lưu và phục hồi phù hợp.
- **Nên có nếu còn năng lực:** cải thiện cách trình bày lỗi, tìm kiếm đơn giản hoặc tinh chỉnh trải nghiệm đã được phản hồi.
- **Để sau:** nhắc việc qua email, hàng đợi nền, dashboard thống kê, chia sẻ công việc.

Không dùng nhãn “để sau” cho kiểm soát truy cập hay bảo vệ dữ liệu nếu bản đầu đã phục vụ người dùng thật. Khi phải rút ngắn thời gian, giảm số tính năng thường an toàn hơn giảm các điều kiện phát hành thiết yếu.

## 6. Đưa đặc thù ứng dụng Python vào kế hoạch từ đầu

Các việc dưới đây dễ bị xem là “đóng gói sau cùng”, nhưng thường tác động đến thiết kế và lịch phát hành.

### Môi trường, phụ thuộc và cấu hình

Kế hoạch phải trả lời được:

- Hỗ trợ phiên bản Python và hệ điều hành nào? Kiểm thử trên những tổ hợp nào?
- Cách tạo môi trường cô lập là gì? Lệnh cài đặt của nhà phát triển và môi trường chạy thật có khác nhau không?
- Phụ thuộc trực tiếp được khai báo ở đâu? Cách tái tạo tập phụ thuộc đã kiểm thử là gì?
- Có phụ thuộc native, thư viện hệ thống hoặc công cụ ngoài Python không?
- Cấu hình kết nối dữ liệu, cổng nghe, mức log và khóa bí mật được cung cấp thế nào?

Có thể khai báo thông tin dự án và phụ thuộc bằng `pyproject.toml`, rồi chọn công cụ giải quyết, khóa và cài phụ thuộc phù hợp. Không cần trộn nhiều trình quản lý chỉ để có nhiều tệp cấu hình. Ghi rõ tệp nào là nguồn khai báo và tệp nào là kết quả khóa phụ thuộc.

Môi trường ảo không đồng nghĩa với khả năng tái tạo. Nếu mỗi lần cài đều nhận tập phiên bản khác nhau, “cùng mã nguồn” vẫn có thể cho hành vi khác. Ngược lại, khóa phụ thuộc không loại bỏ nhu cầu cập nhật và kiểm thử lại khi có bản sửa lỗi.

Bí mật không được ghi vào mã nguồn hay gói phân phối. Tệp cấu hình mẫu chỉ chứa tên biến và giá trị giả. Ứng dụng nên báo lỗi rõ khi thiếu cấu hình bắt buộc thay vì âm thầm dùng thông tin thử nghiệm trong môi trường thật.

### Cơ sở dữ liệu và nâng cấp lược đồ

SQLite có thể phù hợp cho phát triển hoặc một số ứng dụng nhỏ. PostgreSQL có thể thích hợp hơn khi cần nhiều tiến trình ghi, nhiều bản sao ứng dụng hoặc đặc tính vận hành khác. Không suy ra lựa chọn chỉ từ số người dùng; cần xét mô hình ghi, cách triển khai, đồng thời, sao lưu và yêu cầu truy vấn.

Trong ví dụ, nhóm có thể dùng SQLite ở bản chạy tối thiểu để giảm công việc ban đầu. Trước khi chốt bản phát hành, phải kiểm chứng lựa chọn đó với cách chạy thật. Nếu đích phát hành dùng PostgreSQL thì cần đưa tích hợp PostgreSQL vào kế hoạch sớm, kiểm thử trên chính hệ cơ sở dữ liệu đó, và không coi việc đổi chuỗi kết nối là toàn bộ công việc chuyển đổi.

Kế hoạch dữ liệu tối thiểu cần có:

- Lược đồ và ràng buộc để giữ dữ liệu hợp lệ.
- Cách tạo cơ sở dữ liệu mới.
- Migration từ phiên bản đã phát hành trước, nếu có.
- Dữ liệu thử không chứa thông tin riêng thật.
- Sao lưu, khôi phục và quyền truy cập phù hợp.
- Cách xử lý dữ liệu nếu phát hành bị dừng giữa chừng.

### API và máy chủ ứng dụng

Nếu sản phẩm là dịch vụ web, cần dự trù hợp đồng API: đường dẫn, phương thức, dữ liệu vào/ra, quy tắc lỗi, phân trang và xác thực. Không cần thiết kế toàn bộ API tương lai trước lát cắt đầu tiên.

WSGI và ASGI là các giao diện giữa ứng dụng Python và máy chủ tương thích. Chọn máy chủ phù hợp với framework và nhu cầu của ứng dụng. ASGI hỗ trợ mô hình bất đồng bộ và các kiểu kết nối như WebSocket, nhưng chọn ASGI không tự làm mã chặn trở thành không chặn, cũng không tự giải quyết tải cao.

Với bản phát hành dịch vụ web, đưa vào kế hoạch việc chọn máy chủ vận hành, số tiến trình hoặc worker theo tài nguyên và kết quả đo, cách khởi động lại, dừng mềm, xử lý timeout và triển khai HTTPS phù hợp. Không lấy máy chủ phát triển làm cấu hình phục vụ thật chỉ vì nó chạy được trên máy cá nhân.

### Tác vụ nền chỉ khi có nhu cầu

Ví dụ hiện tại không cần email nên không có lý do thêm hàng đợi ngay từ M1. Nếu bản sau có gửi nhắc việc, hãy bổ sung cả các câu hỏi vận hành chứ không chỉ đầu việc “gọi hàm gửi email”:

- Tác vụ có cần tồn tại khi tiến trình web khởi động lại không?
- Khi gửi thất bại thì thử lại thế nào?
- Nếu một tác vụ được thực hiện hai lần, có gửi trùng hoặc làm sai dữ liệu không?
- Theo dõi tác vụ bị kẹt, bí mật dịch vụ và chi phí bằng cách nào?

Đưa việc quan trọng vào một luồng chạy tạm trong tiến trình web không tự bảo đảm độ bền. Yêu cầu độ bền, thử lại và xử lý lặp phải dẫn dắt lựa chọn giải pháp.

### Đóng gói theo nơi người dùng nhận ứng dụng

| Kiểu ứng dụng | Đầu ra phát hành có thể chọn | Kiểm chứng cần đưa vào kế hoạch |
|---|---|---|
| Công cụ dòng lệnh | Gói Python có điểm vào lệnh; hoặc bản phân phối phù hợp người dùng đích | Cài trong môi trường sạch; chạy `--help`; mã thoát, stdout và stderr đúng; hành vi trên hệ điều hành hỗ trợ |
| Dịch vụ web | Gói ứng dụng hoặc ảnh container cùng cấu hình triển khai | Khởi động bằng máy chủ tương thích; nhận cấu hình ngoài; kết nối dữ liệu; dừng và khởi động lại đúng |
| Thư viện kèm ứng dụng | Gói phân phối có metadata và giao diện công khai rõ | Cài và import từ gói đã dựng; tài liệu sử dụng; không thiếu tệp cần thiết |

Container là một lựa chọn đóng gói, không phải yêu cầu mặc định của mọi ứng dụng Python. Wheel cũng không tự đóng gói toàn bộ hệ điều hành hoặc thay thế cấu hình môi trường chạy.

## 7. Lập kế hoạch kiểm thử gắn với rủi ro

Không chờ đến lúc “xong tính năng” mới hỏi cần kiểm thử gì. Mỗi cổng phải gắn với bằng chứng tương ứng.

| Rủi ro | Loại kiểm chứng phù hợp | Ví dụ trong ứng dụng công việc |
|---|---|---|
| Quy tắc nghiệp vụ sai | Kiểm thử đơn vị | Tiêu đề rỗng hoặc dài quá giới hạn bị từ chối |
| Tích hợp dữ liệu sai | Kiểm thử tích hợp | Ghi, đọc, cập nhật và rollback giao dịch với hệ cơ sở dữ liệu đích |
| Lộ dữ liệu giữa tài khoản | Kiểm thử phân quyền qua API | An không xem hoặc hoàn thành được công việc của Bình |
| Luồng chính không sử dụng được | Kiểm thử xuyên suốt hoặc kịch bản nghiệm thu | Đăng nhập, tạo, tìm thấy, hoàn thành, tải lại |
| Mã chỉ chạy từ thư mục phát triển | Kiểm thử gói | Dựng gói, cài vào môi trường sạch rồi gọi điểm vào |
| Nâng cấp gây mất dữ liệu | Kiểm thử migration và phục hồi | Nâng cấp bản dữ liệu thử cũ; kiểm tra tính toàn vẹn; khôi phục bản sao |
| Tải vượt khả năng | Đo tải với mục tiêu đã chốt | 10 người dùng đồng thời, dữ liệu đại diện, đo độ trễ và tỷ lệ lỗi |

Tỷ lệ bao phủ mã giúp nhận biết phần chưa được thực thi nhưng không thay thế các kịch bản quan trọng. Một bộ kiểm thử có độ bao phủ cao vẫn có thể bỏ sót việc tài khoản này truy cập dữ liệu tài khoản khác.

### Tích hợp liên tục theo từng lần thay đổi

Một luồng CI ban đầu có thể gồm:

```text
Lấy mã nguồn
  -> chuẩn bị phiên bản Python được hỗ trợ
  -> cài phụ thuộc theo chính sách đã chọn
  -> kiểm tra định dạng và phân tích tĩnh đã thống nhất
  -> chạy kiểm thử đơn vị và tích hợp
  -> dựng gói
  -> cài gói vào môi trường sạch
  -> kiểm tra khởi động hoặc lệnh chính
```

Nếu kiểm thử tích hợp cần cơ sở dữ liệu, CI cần có dịch vụ hoặc môi trường thử tương ứng. Không dùng cơ sở dữ liệu thật của người dùng để chạy kiểm thử phá hủy dữ liệu.

Đối với ứng viên phát hành, nên kiểm chứng chính gói có định danh sẽ được triển khai. Nếu dựng lại ở nơi khác mà không kiểm soát đầu vào, đó có thể là một gói khác dù cùng số phiên bản hiển thị.

## 8. Ước lượng, phân công và quản lý thay đổi

### Ước lượng có giả định, không chỉ có một ngày kết thúc

Ví dụ dưới đây chỉ minh họa cách trình bày ước lượng cho một người phát triển, không phải định mức cho ứng dụng tương tự:

| Nhóm việc | Khoảng công sức minh họa | Giả định chính |
|---|---:|---|
| Làm rõ phạm vi và kiểm chứng tích hợp đăng nhập | 1–2 ngày-người | Môi trường đăng nhập đã có đầu mối hỗ trợ |
| Lát cắt đầu tiên và các luồng bắt buộc | 3–5 ngày-người | Không phải xây giao diện phức tạp |
| Gói triển khai, dữ liệu và vận hành | 2–4 ngày-người | Có nơi triển khai và quyền truy cập đúng lúc |
| Nghiệm thu, sửa lỗi và diễn tập phát hành | 2–3 ngày-người | Người dùng thử tham gia theo lịch |

Cộng các khoảng cho tổng công sức minh họa là 8–14 ngày-người. Đây chưa phải lịch 8–14 ngày theo lịch: thời gian chờ cấp quyền, chờ phản hồi, nghỉ và công việc khác làm thời gian trôi qua dài hơn. Hai người cũng không mặc nhiên giảm một nửa vì có phụ thuộc và chi phí phối hợp.

Không dành toàn bộ năng lực cho tính năng rồi hy vọng kiểm thử và sửa lỗi không tốn thời gian. Dự trù công sức cho chúng như các nhóm việc thực sự, đồng thời giữ phần dự phòng phù hợp mức bất định của dự án.

### Mỗi kết quả cần người chịu trách nhiệm

Ngay cả nhóm nhỏ cũng nên ghi rõ:

- Ai quyết định phạm vi và chấp nhận đánh đổi?
- Ai thực hiện, ai rà soát từng nhóm việc?
- Ai cung cấp quyền môi trường và dữ liệu thử?
- Ai có quyền quyết định phát hành hoặc dừng phát hành?
- Ai theo dõi hệ thống sau khi người phát triển kết thúc ca làm việc?

Một người có thể giữ nhiều vai trò, nhưng không nên để trách nhiệm chỉ tồn tại trong suy nghĩ của từng thành viên.

### Quản lý rủi ro bằng hành động

| Rủi ro | Dấu hiệu sớm | Hành động giảm rủi ro | Quyết định khi xảy ra |
|---|---|---|---|
| Tích hợp đăng nhập bị chặn bởi môi trường | Chưa có tài liệu, tài khoản thử hoặc quyền kết nối | Thử kết nối ở M0, chỉ định đầu mối | Dời mốc dùng thử có tài khoản thật; không thay bằng chế độ bỏ qua xác thực |
| Cơ sở dữ liệu không phù hợp cách triển khai | Xung đột ghi, nhiều tiến trình truy cập, khó sao lưu đúng | Thử trên cấu hình đích và dữ liệu đại diện | Đổi phương án dữ liệu hoặc giảm phạm vi triển khai trước khi phát hành |
| Gói thiếu tệp hoặc phụ thuộc | Chạy từ mã nguồn được nhưng cài sạch lỗi | Kiểm thử gói từ M1 và trong CI | Chặn ứng viên phát hành |
| Migration không tương thích với bản cũ | Mã cũ không đọc được lược đồ mới | Thiết kế thay đổi tương thích hoặc có kế hoạch bảo trì | Không quay về mã cũ một cách mù quáng; áp dụng phương án phục hồi đã thử |
| Tăng phạm vi liên tục | Đầu việc mới chen vào mỗi vòng mà không bỏ việc cũ | Mọi yêu cầu mới phải nêu giá trị và ảnh hưởng lịch | Bỏ hoặc dời tính năng ít quan trọng hơn; cập nhật mốc công khai |

Khi có yêu cầu thêm email nhắc việc, không chỉ thêm một dòng backlog. Cần ước lượng cả lưu cấu hình, dịch vụ gửi, xử lý thất bại, tránh gửi trùng, kiểm thử và theo dõi. Sau đó người quyết định phạm vi chọn đổi hạn, đổi nguồn lực hoặc lùi tính năng khác.

## 9. Thiết kế đường phát hành và đường quay lại

“Triển khai được” và “phát hành an toàn” không đồng nghĩa. Kế hoạch phát hành cần bao gồm thao tác trước, trong và sau khi đưa bản mới vào sử dụng.

### Trước phát hành

- Chốt phiên bản và gói phân phối có định danh truy vết được về mã nguồn.
- Kiểm thử các luồng bắt buộc, lỗi quan trọng, cài mới và nâng cấp có liên quan.
- Xác nhận biến cấu hình, bí mật, quyền truy cập và dung lượng cần thiết.
- Kiểm tra không bật chế độ gỡ lỗi, tài khoản thử hoặc cơ chế bỏ qua xác thực.
- Sao lưu theo kế hoạch và xác nhận đã diễn tập khôi phục bằng dữ liệu thử phù hợp.
- Ghi rõ thay đổi dữ liệu, khoảng gián đoạn nếu có, điều kiện dừng và người quyết định.
- Chuẩn bị hướng dẫn sử dụng ngắn, ghi chú thay đổi và cách báo sự cố.

### Trong phát hành

- Triển khai đúng gói đã kiểm chứng.
- Chạy migration theo thứ tự đã định, với quyền và quy trình phù hợp.
- Khởi động ứng dụng bằng cấu hình vận hành.
- Kiểm tra sức khỏe, phiên bản và kết nối thành phần thiết yếu.
- Thực hiện kịch bản kiểm tra nhanh có kiểm soát, không làm hỏng hoặc lộ dữ liệu thật.

Một phản hồi HTTP thành công từ điểm kiểm tra sức khỏe không chứng minh mọi hành vi đều đúng. Cần phân biệt tiến trình còn sống với ứng dụng đã sẵn sàng nhận công việc, và bổ sung kiểm tra luồng chính sau triển khai.

### Sau phát hành

- Theo dõi lỗi, độ trễ, tài nguyên và dấu hiệu sai dữ liệu trong cửa sổ đã định.
- Xác nhận với nhóm dùng thử rằng công việc thực tế hoàn thành được.
- Ghi nhận sự cố hoặc việc còn tồn, phân biệt lỗi chặn với cải tiến có thể lên lịch sau.
- Đóng mốc khi bằng chứng đạt, không chỉ khi lệnh triển khai trả về thành công.

Ví dụ nhóm có thể dành 30 phút đầu để kiểm tra sát sau triển khai và một lượt đánh giá vào ngày làm việc tiếp theo. Khoảng này là lựa chọn minh họa; mức quan trọng của hệ thống và nhịp sử dụng quyết định thời lượng thật.

### Quay lại bản trước không chỉ là quay lại mã

Nếu chỉ thay mã và cấu hình tương thích, quay lại gói trước có thể đơn giản. Nếu migration đã xóa cột hoặc chuyển đổi dữ liệu không đảo được, mã cũ có thể không còn chạy được.

Cần chốt một trong các hướng phù hợp trước phát hành:

- Thay đổi lược đồ theo các bước vẫn tương thích với cả mã mới và mã cũ trong giai đoạn chuyển tiếp.
- Dừng ghi trong cửa sổ bảo trì và thực hiện phương án phục hồi đã diễn tập.
- Sửa tiến về phía trước khi việc quay về bản trước nguy hiểm hơn, với phạm vi và người quyết định rõ ràng.

Khôi phục bản sao lưu có thể làm mất các thay đổi người dùng tạo sau thời điểm sao lưu. Vì vậy phải xác định mức mất dữ liệu chấp nhận được và thời gian phục hồi mục tiêu. Có bản sao lưu mà chưa từng khôi phục thử không phải bằng chứng đầy đủ về khả năng phục hồi.

## 10. Mẫu kế hoạch ngắn có thể dùng lại

Mẫu dưới đây dành cho dự án nhỏ. Có thể rút gọn hoặc mở rộng, nhưng nên giữ được mối liên hệ giữa mục tiêu, mốc, bằng chứng và quyết định.

```text
TÊN ỨNG DỤNG / NGƯỜI PHỤ TRÁCH

1. Người dùng và công việc cần hoàn thành
   - Ai dùng?
   - Luồng quan trọng nhất là gì?
   - Thành công được quan sát bằng cách nào?

2. Phạm vi bản đầu
   - Bắt buộc:
   - Không làm trong bản đầu:
   - Giới hạn sử dụng của bản chạy tối thiểu:

3. Ràng buộc và giả định
   - Python / hệ điều hành / môi trường triển khai:
   - Dữ liệu, quyền truy cập và mức tải dự kiến:
   - Phụ thuộc ngoài nhóm, người xác nhận và hạn xác nhận:

4. Lát cắt đầu tiên
   - Đầu vào -> xử lý -> lưu trữ -> kết quả:
   - Cách cài và chạy lại:
   - Kiểm thử chứng minh:

5. Các mốc
   - Mã mốc / kết quả / điều kiện qua cổng / người duyệt:
   - Đầu việc / tiêu chí chấp nhận / phụ thuộc / người thực hiện:

6. Ước lượng và rủi ro
   - Khoảng công sức và giả định:
   - Thời gian chờ và phần dự phòng:
   - Rủi ro / dấu hiệu sớm / hành động / người xử lý:

7. Điều kiện phát hành
   - Gói có định danh và cài sạch:
   - Kiểm thử, bảo mật, dữ liệu, vận hành:
   - Lỗi nào chặn phát hành:

8. Triển khai và phục hồi
   - Thứ tự triển khai và migration:
   - Kiểm tra sau triển khai:
   - Điều kiện dừng, phương án quay lại và trách nhiệm:
   - Theo dõi sau phát hành và cách báo sự cố:
```

Kế hoạch nên được cập nhật sau lát cắt đầu tiên, sau dùng thử và trước phát hành. Khi một giả định đã được kiểm chứng, ghi bằng chứng và điều chỉnh ước lượng. Khi một giả định sai, thay kế hoạch thay vì giữ ngày hẹn cũ bằng cách âm thầm bỏ kiểm thử hoặc bảo vệ dữ liệu.

## 11. Ví dụ hoàn chỉnh: kế hoạch phát hành ứng dụng công việc nội bộ

### Đầu vào và sản phẩm kế hoạch

Giữ nguyên dữ kiện ở mục 2: 12 người, dưới 5.000 công việc, một máy chủ ứng dụng, không chia sẻ công việc hoặc gửi email. Giả định bổ sung của riêng ví dụ: Lan phụ trách phát triển và vận hành; Minh đại diện người dùng, duyệt phạm vi và quyết định phát hành sau khi đọc bằng chứng. Đây là vai trò minh họa, không phải khuyến nghị để một người tự duyệt mọi thay đổi.

Sản phẩm đầu ra là bản kế hoạch `Workboard 0.1` dưới đây. Mọi bằng chứng trong bảng là **đầu ra phải tạo**, chưa phải kết quả đã đạt. Định danh wheel minh họa là `workboard-0.1.0-py3-none-any.whl`; dự án thật phải lưu cả mã nguồn tương ứng và checksum của chính gói được kiểm chứng, không chỉ dựa vào tên tệp.

| Thành phần kế hoạch | Nội dung đã chốt cho ví dụ |
|---|---|
| Giá trị bản đầu | Thành viên đăng nhập, tạo, xem và hoàn thành công việc của chính mình; tải lại vẫn thấy trạng thái đúng |
| Phạm vi loại trừ | Không email, không chia sẻ, không tải tệp; yêu cầu mới vào backlog sau bản đầu |
| Lát cắt M1 | Cài sạch → tạo công việc bằng chủ sở hữu thử → đọc lại → khởi động lại → đọc lại; chỉ môi trường phát triển với dữ liệu giả |
| Lựa chọn cần xác nhận ở M0 | Phiên bản Python hỗ trợ, kết nối đăng nhập, cơ sở dữ liệu và máy chủ WSGI/ASGI phù hợp; ghi quyết định sau thử nghiệm, không mặc định là đã xác nhận |
| Ngưỡng hiệu năng cần đo | 10 người dùng đồng thời, dữ liệu đại diện, 95% yêu cầu đọc danh sách hoàn tất trong 500 ms theo phạm vi đo của mục 2 |
| Ước lượng | 8–14 ngày-người như mục 8; lịch thực tế còn phụ thuộc thời gian chờ đăng nhập, môi trường và người dùng thử |
| Quyền quyết định | Lan tổng hợp bằng chứng, Minh chấp thuận hoặc dừng; thiếu bằng chứng quan trọng thì chưa được phát hành |

| Mốc | Việc thực hiện và người phụ trách | Bằng chứng phải tạo / cổng ra |
|---|---|---|
| M0 | Lan thử kết nối đăng nhập trong nửa ngày; Minh chốt phạm vi | Biên bản khả thi hoặc lỗi cụ thể và phương án xử lý; không giữ lịch dùng thử nếu phụ thuộc sống còn chưa giải quyết |
| M1 | Lan triển khai A1–A3 trong môi trường phát triển | Hướng dẫn cài sạch, kiểm thử tạo/đọc/khởi động lại và kiểm thử tiêu đề; không mở bản này cho tài khoản thật |
| M2 | Lan làm A4–A6, Minh kiểm tra luồng người dùng | Kiểm thử hai tài khoản bị cô lập; chưa đăng nhập bị từ chối; luồng hoàn thành chạy được và danh sách có giới hạn |
| M3 | Lan làm A7–A9 và chuẩn bị hướng dẫn vận hành | Cài gói ở môi trường tương đương đích, kiểm tra log/cấu hình, diễn tập migration và khôi phục dữ liệu thử |
| M4 | Lan gắn định danh ứng viên, chạy lại kiểm chứng; Minh xét bằng chứng | Báo cáo gắn đúng gói, không lỗi chặn; kế hoạch triển khai và phục hồi có người quyết định |
| M5 | Lan triển khai sau duyệt, Minh xác nhận dùng được | Đúng gói và lược đồ; kiểm tra luồng chính sau triển khai; theo dõi sát 30 phút và rà soát vào ngày làm việc tiếp theo |

Backlog A1–A9 ở mục 5 là phần công việc của kế hoạch này. A4 có thể chuẩn bị cùng A2, nhưng cổng M2 đòi hỏi cả hai đã đạt; A9 không thể đóng chỉ vì đã có tệp sao lưu. Nếu thời gian chờ đăng nhập tăng, Lan tiếp tục phần đóng gói và dữ liệu thử độc lập, đồng thời cập nhật lịch M2, không đưa cơ chế chủ sở hữu cố định lên bản thật.

### Tiêu chí chấp nhận đầu-cuối và nhánh biên

| Tình huống | Cho trước | Khi | Thì / bằng chứng cần ghi |
|---|---|---|---|
| Luồng chính | An đã đăng nhập trên đúng ứng viên; dữ liệu thử riêng biệt | Tạo tiêu đề `  Soạn hướng dẫn  `, đọc danh sách, hoàn thành rồi khởi động lại dịch vụ | Lưu `Soạn hướng dẫn`, có chủ sở hữu An; sau khởi động lại vẫn hoàn thành; báo cáo ghi định danh gói và kết quả từng bước |
| Đầu vào biên | An đã đăng nhập | Tạo tiêu đề chỉ có khoảng trắng hoặc 121 ký tự | Bị từ chối, không sinh bản ghi; tiêu đề 120 ký tự được chấp nhận |
| Truy cập chéo | Bình sở hữu công việc 42 | An đọc hoặc hoàn thành công việc 42 | Không trả nội dung riêng, không đổi dữ liệu; phản hồi theo chính sách thống nhất |
| Chặn triển khai | Một migration đã đổi lược đồ khiến mã cũ không đọc được | Cần dừng phát hành | Không tự động quay về mã cũ; dừng ghi theo kế hoạch và dùng phương án phục hồi đã diễn tập, tính cả thay đổi phát sinh sau sao lưu |

### Công cụ nhỏ kiểm tra cổng trong kế hoạch

Tệp hoàn chỉnh `release_gate.py` dưới đây dùng thư viện chuẩn và dữ liệu mô phỏng để minh họa cách biến điều kiện mơ hồ thành quyết định xác định. Lưu đoạn mã thành tệp rồi chạy `python release_gate.py` trên môi trường Python của bài. Nó **không chạy kiểm thử, không xác thực nội dung báo cáo và không tự triển khai**; dự án thật phải tạo bằng chứng từ CI, lưu nguồn báo cáo và gắn bằng checksum của gói. Việc thay giá trị thành `True` không chứng minh ứng dụng an toàn.

```python
REQUIRED = (
    "clean_install",
    "main_flow",
    "authorization",
    "migration",
    "restore",
    "runtime_config",
    "load_target",
)
CANDIDATE = "workboard-0.1.0-py3-none-any.whl"


def release_blockers(candidate, evidence):
    reasons = []
    for key in REQUIRED:
        record = evidence.get(key)
        if record is None:
            reasons.append(f"{key}: missing evidence")
            continue
        artifact, passed = record
        if artifact != candidate:
            reasons.append(f"{key}: different artifact")
        elif passed is not True:
            reasons.append(f"{key}: not passed")
    return reasons


def show_decision(label, evidence):
    reasons = release_blockers(CANDIDATE, evidence)
    print(f"{label}: {'BLOCK' if reasons else 'READY_FOR_APPROVAL'}")
    for reason in reasons:
        print(f"- {reason}")


if __name__ == "__main__":
    complete = {key: (CANDIDATE, True) for key in REQUIRED}
    show_decision("Complete", complete)

    incomplete = dict(complete)
    incomplete["clean_install"] = ("older-candidate.whl", True)
    incomplete["authorization"] = (CANDIDATE, False)
    del incomplete["restore"]
    show_decision("Incomplete", incomplete)
```

Đầu ra theo logic của mã và dữ kiện mô phỏng:

```text
Complete: READY_FOR_APPROVAL
Incomplete: BLOCK
- clean_install: different artifact
- authorization: not passed
- restore: missing evidence
```

`READY_FOR_APPROVAL` chỉ có nghĩa đã đủ bản ghi trong mô hình đơn giản để người có thẩm quyền xem xét; không đồng nghĩa được triển khai ngay. Nếu đóng gói lại sau khi sửa phân quyền, phải kiểm chứng lại ứng viên mới, không gắn nhãn đạt của gói cũ lên gói mới.

### Vì sao thiết kế kế hoạch theo cách này?

1. **Lát cắt dọc đi trước mở rộng tính năng:** cài, lưu và đọc dữ liệu thật bộc lộ lỗi tích hợp sớm; chỉ viết từng tầng riêng sẽ che giấu rủi ro nối chúng với nhau.
2. **Cổng M2 tách khỏi M1:** chủ sở hữu thử giúp khám phá kỹ thuật nhưng không bảo vệ tài khoản thật. Tách hai mốc ngăn ngộ nhận rằng “chạy được” là “được mở cho người dùng”.
3. **Bằng chứng gắn với ứng viên cụ thể:** kết quả cài sạch hoặc kiểm thử trên gói khác không chứng minh gói định phát hành đạt. Vì thế trường hợp sai gói là lỗi chặn, không phải cảnh báo có thể bỏ qua.
4. **Migration và phục hồi là hai nghĩa vụ riêng:** nâng cấp thành công chưa chứng minh có thể cứu dữ liệu nếu cần dừng. Kế hoạch giữ cả kiểm chứng nâng cấp và diễn tập khôi phục, không coi quay về mã là luôn đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi “xong 80% backend” làm mốc | Đếm mã hoặc tầng kỹ thuật thay vì giá trị; không ai biết được phép chuyển bước chưa | Sai: “xong API”. Đúng: “cài sạch, tạo và đọc lại công việc qua API, khởi động lại vẫn còn dữ liệu; có báo cáo kiểm thử” |
| Mở bản dùng chủ sở hữu cố định cho người dùng thật | Nhầm lát cắt kỹ thuật với bản dùng thử; tài khoản không được cô lập | Gắn giới hạn “chỉ phát triển” ở M1; chặn M2 đến khi có xác thực và kiểm thử truy cập chéo qua API |
| Chỉ kiểm thử trong thư mục mã nguồn rồi phát hành wheel | Đường import, tệp dữ liệu và phụ thuộc trên máy tác giả che lỗi đóng gói | Dựng gói, cài vào môi trường sạch ngoài checkout; gọi lệnh hoặc khởi động dịch vụ từ gói đã cài |
| Dùng kết quả đạt của ứng viên cũ để duyệt gói mới | Báo cáo không gắn định danh gói; thay đổi cuối cùng chưa được kiểm chứng | Lưu định danh/checksum với từng báo cáo và triển khai đúng gói đó; thay gói thì kiểm chứng lại các cổng liên quan |
| Có sao lưu nên cho rằng luôn quay lại được | Chưa kiểm tra khôi phục, hoặc bỏ qua dữ liệu mới sau sao lưu; có thể mất dữ liệu hay chạy mã cũ trên lược đồ mới | Diễn tập trên bản sao dữ liệu thử; chốt tương thích lược đồ, cửa sổ dừng ghi, mức mất dữ liệu và người quyết định trước phát hành |
| Thêm email nhưng giữ nguyên toàn bộ phạm vi và hạn cũ | Chỉ ước lượng lời gọi gửi, bỏ qua thử lại, trùng lặp và vận hành; lịch không còn đáng tin | Liệt kê trọn chi phí tích hợp; yêu cầu người duyệt chọn lùi email, bỏ việc khác hoặc đổi lịch/nguồn lực |
| Đồng nhất 8 ngày-người với 8 ngày theo lịch | Bỏ qua thời gian chờ, công việc song song và phối hợp; tạo cam kết không có cơ sở | Ghi khoảng công sức và giả định riêng, rồi dựng lịch theo phụ thuộc và thời gian chờ đã xác nhận |

## Bài thực hành

### Bài 1. Chọn lát cắt cho một công cụ dòng lệnh

**Đầu vào:** Một nhân viên dùng CLI Python để đọc CSV có cột `task_id,title`, bỏ khoảng trắng quanh tiêu đề và xuất JSON. Tệp hợp lệ mẫu có hai dòng `1,  Soạn báo cáo  ` và `2,Kiểm tra số liệu`. Chỉ chạy trên máy của nhân viên, không mạng, không cần cơ sở dữ liệu hoặc tài khoản.

**Yêu cầu đầu ra:** Viết hợp đồng phạm vi tối đa sáu dòng, xác định lát cắt đầu tiên và ba bằng chứng nghiệm thu. Nêu một thành phần không cần đưa vào bản đầu và lý do; không tự thêm web hoặc hàng đợi.

### Bài 2. Biến quy tắc biên thành đầu việc có thể kiểm chứng

**Đầu vào:** Một API công việc đã xác thực, tiêu đề từ 1 đến 120 ký tự sau khi bỏ khoảng trắng hai đầu. Các giá trị thử là `"   "`, `"  X  "`, chuỗi 120 ký tự `A` và chuỗi 121 ký tự `A`. Mỗi yêu cầu được thử trên dữ liệu ban đầu rỗng riêng biệt.

**Yêu cầu đầu ra:** Lập bảng bốn ca với kết quả chấp nhận/từ chối, giá trị lưu hoặc số bản ghi; viết hai đầu việc backlog kèm tiêu chí chấp nhận và phụ thuộc, một cho hành vi và một cho kiểm thử hồi quy. Không chỉ ghi “thêm validation”.

### Bài 3. Quyết định qua cổng khi bằng chứng không khớp

**Đầu vào:** Ứng viên đích là gói B. Báo cáo cài sạch chỉ kiểm tra gói A; luồng chính và phân quyền đã đạt trên B; không có diễn tập khôi phục. Migration của B xóa một cột mà mã A còn đọc. Nhóm đề nghị triển khai B và tự động quay về A nếu kiểm tra sức khỏe lỗi.

**Yêu cầu đầu ra:** Kết luận phát hành hay chặn, chỉ ra ba lý do cụ thể, liệt kê ba hành động cần làm trước khi xét lại và viết một điều kiện phục hồi an toàn. Không giả định báo cáo thiếu là đạt.

### Bài 4. Tổng hợp kế hoạch cho ứng dụng công việc nội bộ

Dùng ứng dụng công việc nội bộ với toàn bộ giả định ở mục 2. Nhóm có một người phát triển, nơi triển khai dự kiến đã được chọn nhưng kết nối dịch vụ đăng nhập chưa được kiểm chứng. Người dùng đề nghị bổ sung email nhắc việc, dù bản đầu chưa có yêu cầu đó.

Hãy lập kế hoạch ngắn gồm:

1. Lát cắt chạy tối thiểu và giới hạn nơi được phép chạy.
2. Ít nhất bốn mốc, mỗi mốc có đầu ra và điều kiện qua cổng.
3. Sáu đầu việc có tiêu chí chấp nhận, trong đó có một đầu việc kiểm thử truy cập chéo tài khoản và một đầu việc cài gói trong môi trường sạch.
4. Ba rủi ro kèm hành động kiểm chứng hoặc giảm rủi ro.
5. Quyết định về email nhắc việc và lý do.
6. Điều kiện chặn phát hành, cách theo dõi sau triển khai và một lưu ý về quay lại phiên bản cũ khi có migration.

Không cần viết toàn bộ ứng dụng hoặc chọn phiên bản cụ thể của framework. Nếu tự thêm giả định, ghi riêng để người khác không nhầm đó là dữ kiện đã được xác nhận.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

Hợp đồng phạm vi sáu dòng có thể viết:

```text
Người dùng: nhân viên chạy lệnh trên máy riêng.
Luồng: đọc CSV task_id,title → bỏ khoảng trắng tiêu đề → xuất JSON.
Kết quả mẫu: [{"task_id": "1", "title": "Soạn báo cáo"}, {"task_id": "2", "title": "Kiểm tra số liệu"}].
Phạm vi đầu: tệp CSV hợp lệ có hai cột đã chốt; lỗi đọc tệp phải được báo rõ.
Không làm: web, đăng nhập, cơ sở dữ liệu và hàng đợi.
Đích phát hành: gói CLI cài được trên hệ điều hành đã xác nhận ở bước lập kế hoạch.
```

Lát cắt là cài gói → gọi lệnh với CSV mẫu → kiểm tra JSON. Ba bằng chứng: cài được ở môi trường sạch và `--help` chạy; hai bản ghi đầu ra khớp dữ liệu mẫu; tệp không tồn tại gây lỗi rõ, mã thoát khác 0 và không tạo đầu ra như thể thành công. Không cần máy chủ HTTP vì tác vụ là biến đổi tệp cục bộ, không phục vụ yêu cầu mạng. Kiểu chuỗi cho `task_id` là lựa chọn đã ghi trong kết quả mẫu; nếu cần số nguyên phải thay hợp đồng và kiểm thử, không tự suy đoán.

### Bài 2

| Đầu vào | Quyết định | Kết quả lưu trong ca độc lập |
|---|---|---|
| `"   "` | Từ chối | 0 bản ghi vì sau chuẩn hóa là rỗng |
| `"  X  "` | Chấp nhận | 1 bản ghi, tiêu đề `X` |
| 120 ký tự `A` | Chấp nhận | 1 bản ghi, giữ đúng 120 ký tự |
| 121 ký tự `A` | Từ chối | 0 bản ghi vì vượt giới hạn |

Đầu việc V1: chuẩn hóa rồi kiểm tra độ dài trước ghi; tiêu chí là cả bốn ca đúng bảng và yêu cầu lỗi không tạo dữ liệu. V1 phụ thuộc hợp đồng API và luồng lưu hiện có. Đầu việc V2: tự động hóa bốn ca API, kiểm tra cả phản hồi lẫn kho dữ liệu; phụ thuộc V1 và bộ dữ liệu thử cô lập. V2 phải chạy trong CI để phát hiện việc đổi thứ tự kiểm tra/chuẩn hóa, vì chỉ kiểm tra phản hồi có thể bỏ sót bản ghi sai đã lưu.

### Bài 3

Chặn phát hành vì (1) gói B chưa có bằng chứng cài sạch, (2) chưa chứng minh khôi phục được và (3) quay về A không tương thích với lược đồ sau migration. Các kết quả luồng chính và phân quyền đã đạt không bù cho ba thiếu hụt này.

Ba hành động trước khi xét lại: kiểm thử cài sạch chính B; diễn tập sao lưu và khôi phục trên dữ liệu thử đại diện; sửa kế hoạch migration thành tương thích hoặc thiết kế cửa sổ bảo trì/phục hồi có người duyệt. Điều kiện an toàn: chỉ cho quay về A nếu đã chứng minh A đọc/ghi đúng lược đồ hiện tại; nếu không, phải theo phương án phục hồi đã diễn tập, kiểm soát ghi mới và mức mất dữ liệu được chấp thuận. Kiểm tra sức khỏe chỉ là tín hiệu để dừng, không phải bằng chứng cho phép tự động đổi mã.

### Bài 4

Một phương án hợp lý sẽ có những đặc điểm sau, nhưng không bắt buộc dùng cùng tên mốc:

- Lát cắt đầu tiên chứng minh cài đặt, nhận đầu vào, lưu và đọc lại dữ liệu. Nếu dùng chủ sở hữu thử nghiệm thì chỉ chạy trong môi trường phát triển, không mở cho người dùng thật.
- Rủi ro tích hợp đăng nhập được kiểm chứng sớm; bản dùng thử có tài khoản thật bị chặn nếu chưa hoàn thành xác thực và phân quyền.
- Các mốc tách được chạy xuyên suốt, dùng thử có ích, sẵn sàng vận hành và xác nhận ứng viên phát hành.
- Tiêu chí chấp nhận mô tả kết quả quan sát được, không chỉ ghi “viết API”, “thêm test” hay “xong database”.
- Email được để sau vì không nằm trong luồng giá trị bắt buộc và kéo theo dịch vụ ngoài, xử lý thất bại và kiểm soát gửi trùng. Nếu muốn đưa vào bản đầu, phải thay đổi phạm vi, lịch hoặc nguồn lực một cách rõ ràng.
- Kế hoạch kiểm tra gói đã dựng trong môi trường sạch, không chỉ chạy kiểm thử ngay trong thư mục mã nguồn.
- Có lỗi chặn phát hành về lộ dữ liệu, mất dữ liệu, không cài được, không nâng cấp được hoặc không có phương án phục hồi phù hợp.
- Việc quay lại không giả định mã cũ luôn tương thích với dữ liệu sau migration; ảnh hưởng đến dữ liệu được xử lý trước khi triển khai.

Một bản trả lời cụ thể có thể chọn M0 xác nhận đăng nhập/phạm vi → M1 lát cắt nội bộ → M2 dùng thử an toàn → M3 gói và phục hồi → M4 duyệt ứng viên → M5 phát hành. Đầu ra và cổng từng mốc dùng bảng ở mục 11, nhưng thêm lỗi chặn M0: kết nối đăng nhập chưa được kiểm chứng thì chưa cam kết lịch M2. Sáu đầu việc tối thiểu:

| Đầu việc | Tiêu chí chấp nhận và phụ thuộc |
|---|---|
| T1: cài và tạo/đọc công việc | Hướng dẫn chạy lại được; sau khởi động lại còn dữ liệu; cần môi trường Python đã chọn |
| T2: kiểm tra tiêu đề | Rỗng sau chuẩn hóa và trên 120 ký tự bị từ chối, không ghi; phụ thuộc T1 |
| T3: đăng nhập và kiểm thử truy cập chéo | Chưa đăng nhập bị từ chối, An không đọc/sửa được công việc của Bình; phụ thuộc thử kết nối và T1 |
| T4: hoàn thành công việc | Lưu trạng thái đúng và lặp thao tác không làm sai; phụ thuộc T1, T3 |
| T5: cài đúng gói ứng viên trong môi trường sạch | Khởi động bằng cấu hình vận hành, không import nhầm checkout; phụ thuộc T1–T4 và gói đã dựng |
| T6: diễn tập nâng cấp và phục hồi | Kiểm tra dữ liệu sau nâng cấp, khôi phục thử thành công, ghi điều kiện dừng; phụ thuộc T5 và lược đồ đã chốt |

Ba rủi ro và hành động: kết nối đăng nhập bị chặn → thử có giới hạn ở M0; gói thiếu tệp/phụ thuộc → T5 chạy trên gói thật; migration không tương thích → T6 và xét khả năng đọc/ghi của mã cũ trước khi duyệt. Email để sau vì ngoài phạm vi và thêm rủi ro gửi trùng, dịch vụ ngoài, thử lại. Lỗi lộ dữ liệu, mất dữ liệu, cài gói thất bại hoặc thiếu phương án phục hồi đều chặn phát hành. Theo dõi lỗi, độ trễ và dấu hiệu sai dữ liệu trong 30 phút đầu, rồi rà soát ngày làm việc tiếp theo như giả định minh họa. Cách này dành công sức cho rủi ro có thể làm hỏng bản đầu thay vì tích lũy thêm tính năng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bản chạy tối thiểu không nhất thiết được phép phục vụ người dùng thật?
2. “Thêm hàng đợi nền” là kết quả nghiệp vụ, ràng buộc hay lựa chọn triển khai? Vì sao phân biệt này ảnh hưởng kế hoạch?
3. Một môi trường ảo mới có đủ để bảo đảm tái tạo đúng tập phụ thuộc đã kiểm thử không?
4. Vì sao báo cáo kiểm thử đạt trên mã nguồn chưa đủ để chấp thuận gói phát hành?
5. Điều gì xảy ra nếu khôi phục bản sao lưu mà bỏ qua các thay đổi người dùng tạo sau thời điểm sao lưu?
6. Tại sao tăng gấp đôi số người chưa chắc giảm một nửa thời gian hoàn thành?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Bản chạy tối thiểu chỉ chứng minh một luồng xuyên suốt trong giới hạn đã ghi. Nó có thể còn dùng dữ liệu giả, thiếu xác thực hoặc phục hồi; đưa cho người thật vượt quá bằng chứng và có thể lộ hoặc mất dữ liệu.
2. Đây là lựa chọn triển khai. Kết quả nghiệp vụ có thể là người dùng nhận nhắc việc đúng lúc; yêu cầu bền vững và xử lý lặp mới quyết định có cần hàng đợi hay giải pháp khác. Chọn công nghệ trước sẽ tạo việc không phục vụ giá trị đã xác nhận.
3. Không. Môi trường ảo cô lập cài đặt nhưng không tự cố định phiên bản phụ thuộc. Cần chính sách tái tạo tập đã kiểm thử, ghi môi trường hỗ trợ và kiểm chứng cài sạch; vẫn phải cập nhật có kiểm soát khi cần.
4. Gói có thể thiếu tệp, sai điểm vào hoặc khai báo thiếu phụ thuộc, trong khi checkout che các lỗi đó. Cần kiểm chứng gói đã dựng trong môi trường sạch và gắn báo cáo với đúng ứng viên định triển khai.
5. Những thay đổi sau sao lưu có thể mất dù tiến trình khôi phục báo thành công. Phải chốt mức mất dữ liệu chấp nhận được, kiểm soát ghi và phương án phục hồi trước phát hành, không quyết định vội khi sự cố đã xảy ra.
6. Nhiều đầu việc phụ thuộc nhau hoặc chờ hệ thống/người ngoài; thêm người còn tăng chi phí phối hợp và rà soát. Công sức ngày-người khác thời gian trôi qua, nên lịch cần dựa trên phụ thuộc và năng lực thực tế.

</details>

## Checklist trước khi xuất bản

- [ ] Phạm vi nêu rõ người dùng, luồng giá trị, việc loại trừ và người có quyền duyệt thay đổi.
- [ ] Lát cắt M1 đi qua cài đặt, xử lý, lưu/đọc và kiểm thử; giới hạn môi trường phát triển được ghi rõ nếu còn chế độ thử.
- [ ] Mỗi mốc có đầu ra quan sát được, bằng chứng cần tạo, người phụ trách và điều kiện qua cổng, không chỉ có tỷ lệ phần trăm.
- [ ] Backlog thể hiện phụ thuộc và tiêu chí chấp nhận cho đầu vào hợp lệ, tiêu đề biên và thao tác lặp.
- [ ] Có kiểm chứng đăng nhập, từ chối truy cập chéo tài khoản và không còn cấu hình bỏ qua xác thực ở ứng viên.
- [ ] Phiên bản Python, môi trường hỗ trợ và cách tái tạo phụ thuộc đã được ghi; cài sạch chính gói ứng viên có báo cáo.
- [ ] Migration được kiểm chứng trên dữ liệu thử đại diện; tương thích mã/lược đồ khi quay lại đã được đánh giá.
- [ ] Sao lưu đã được khôi phục thử; mức mất dữ liệu, thời gian phục hồi và người quyết định dừng được chốt.
- [ ] Báo cáo kiểm thử, định danh/checksum gói, cấu hình và gói định triển khai khớp nhau; không suy ra bằng chứng thiếu là đạt.
- [ ] Ước lượng tách công sức khỏi thời gian chờ; yêu cầu mới đã có quyết định đổi phạm vi, lịch hoặc nguồn lực.
- [ ] Quy trình triển khai nêu kiểm tra luồng chính sau phát hành, chỉ số theo dõi, cửa sổ theo dõi và đầu mối nhận sự cố.
- [ ] Cấu hình vận hành không chứa bí mật trong mã/gói, không bật gỡ lỗi và không dùng máy chủ phát triển thay máy chủ phù hợp.

## Kết luận

Một kế hoạch phát triển tốt đưa ứng dụng Python qua những bước có thể chứng minh: chạy xuyên suốt, giúp người dùng hoàn thành việc thật, vận hành được và phát hành có kiểm soát. Hãy chia nhỏ tính năng, nhưng giữ trọn các yêu cầu an toàn và khả năng phục hồi phù hợp với nơi ứng dụng sẽ được sử dụng.

Câu hỏi hữu ích nhất trước mỗi mốc không phải “đã viết được bao nhiêu mã?”, mà là: **“Chúng ta đã có bằng chứng gì để tin rằng có thể đi tiếp?”**

## Tài liệu tham khảo

- [Python Packaging User Guide](https://packaging.python.org/) — Tra cứu hướng dẫn đóng gói dự án, metadata, dựng bản phân phối và cài đặt; dùng để xây đầu việc và cổng kiểm chứng gói ở môi trường sạch.
- [Python: venv — Creation of virtual environments](https://docs.python.org/3/library/venv.html) — Tra cứu phạm vi cô lập và cách tạo môi trường ảo; phân biệt môi trường riêng với việc tái tạo đúng phiên bản phụ thuộc.
- [Django: Deployment checklist](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/) — Tra cứu các nhóm kiểm tra cấu hình, bảo mật và vận hành trước triển khai dịch vụ web; điều chỉnh cho framework thực tế, không coi mọi mục là yêu cầu của CLI.
- [pytest documentation](https://docs.pytest.org/en/stable/) — Tra cứu cách tổ chức và chạy kiểm thử Python, fixture và kiểm thử tham số để biến các tiêu chí chấp nhận, trường hợp biên thành bằng chứng tự động.
