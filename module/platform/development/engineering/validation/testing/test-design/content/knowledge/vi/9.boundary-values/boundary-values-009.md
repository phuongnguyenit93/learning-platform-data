# Phân biệt biên hợp lệ với biên do giới hạn kỹ thuật

Khi thiết kế kiểm thử giá trị biên, cần phân biệt hai loại giới hạn thường bị nhầm lẫn. **Biên hợp lệ** xuất phát từ quy tắc nghiệp vụ hoặc hợp đồng sản phẩm: nó xác định giá trị nào người dùng được phép cung cấp và hệ thống phải xử lý thế nào. **Biên kỹ thuật** xuất phát từ khả năng biểu diễn hoặc xử lý của nền tảng: kiểu dữ liệu, bộ nhớ, cơ sở dữ liệu, giao thức, cấu hình máy chủ hoặc dịch vụ phụ thuộc.

Hai loại biên có thể trùng nhau, nhưng không mặc nhiên giống nhau. Một sản phẩm có thể quy định tên hiển thị tối đa 50 ký tự trong khi cơ sở dữ liệu chỉ lưu được 50 byte. Một API có thể cam kết nhận tệp 10 MiB nhưng cổng mạng chỉ cho phép request 8 MiB. Khi đó, người dùng cung cấp dữ liệu hợp lệ theo quy tắc sản phẩm vẫn có thể gặp lỗi do giới hạn kỹ thuật ở một lớp phía sau.

Kiểm thử cần xác định nguồn của từng biên, kiểm tra hành vi tại biên nghiệp vụ và biên kỹ thuật, đồng thời xác minh các lớp trong hệ thống thực hiện giới hạn nhất quán. Mục tiêu là bảo đảm giới hạn kỹ thuật không âm thầm làm hẹp miền hành vi đã cam kết.

Sau bài học, người học có thể:

- Phân biệt giới hạn do nghiệp vụ, hợp đồng sản phẩm và nền tảng kỹ thuật.
- Xác định nguồn có thẩm quyền, đơn vị đo và phạm vi áp dụng của từng giới hạn.
- Phân tích xung đột khi giới hạn kỹ thuật thấp hơn miền dữ liệu hợp lệ.
- Kiểm thử các giới hạn ở giao diện, API, dịch vụ, cơ sở dữ liệu và hạ tầng.
- Thiết kế test cho kiểu số, văn bản, tệp, thời gian, phân trang và tài nguyên.
- Xác minh hệ thống từ chối an toàn, báo lỗi rõ ràng và không làm hỏng dữ liệu khi chạm giới hạn.

## 1. Hai loại biên có nguồn gốc khác nhau

### 1.1. Biên hợp lệ

Biên hợp lệ là ranh giới được xác định bởi quy tắc nghiệp vụ, chính sách sản phẩm hoặc hợp đồng mà hệ thống công bố. Nó trả lời câu hỏi: **giá trị nào được chấp nhận và hành vi nào phải xảy ra?**

Ví dụ:

- Người đăng ký dịch vụ phải đủ 18 tuổi.
- Một đơn hàng có tối đa 99 sản phẩm.
- Tên hiển thị dài từ 1 đến 50 ký tự.
- Mã giảm giá có hiệu lực đến một thời điểm được xác định.
- Một yêu cầu đặt chỗ chỉ được giữ trong 5 phút.
- API công khai cam kết nhận tệp có nội dung tối đa 10 MiB.

Biên hợp lệ thường được tìm trong yêu cầu, tiêu chí chấp nhận, chính sách, tài liệu sản phẩm hoặc hợp đồng API. Nó có thể thay đổi khi chính sách hoặc cam kết sản phẩm thay đổi.

### 1.2. Biên kỹ thuật

Biên kỹ thuật là giới hạn do cách hệ thống được xây dựng hoặc môi trường vận hành áp đặt. Nó trả lời câu hỏi: **thành phần có thể biểu diễn, truyền, lưu hoặc xử lý tối đa bao nhiêu?**

Ví dụ:

- Một kiểu số nguyên có miền biểu diễn hữu hạn.
- Một cột cơ sở dữ liệu giới hạn số ký tự hoặc số byte.
- Một gateway giới hạn kích thước request.
- Một giao thức hoặc thư viện có giới hạn chiều dài trường.
- Một tiến trình có giới hạn bộ nhớ, số luồng hoặc số kết nối.
- Một dịch vụ bên ngoài giới hạn số yêu cầu trong một khoảng thời gian.

Biên kỹ thuật có thể phụ thuộc vào phiên bản phần mềm, cấu hình, kiến trúc, hệ điều hành hoặc nhà cung cấp. Nó có thể thay đổi khi nâng cấp nền tảng mà không làm thay đổi quy tắc nghiệp vụ.

### 1.3. So sánh nhanh

| Tiêu chí | Biên hợp lệ | Biên kỹ thuật |
|---|---|---|
| Nguồn | Quy tắc nghiệp vụ, chính sách, hợp đồng sản phẩm | Kiểu dữ liệu, lưu trữ, giao thức, cấu hình và hạ tầng |
| Mục đích | Xác định hành vi được cam kết | Xác định khả năng xử lý hoặc giới hạn triển khai |
| Người quyết định | Chủ sở hữu nghiệp vụ/sản phẩm hoặc bên sở hữu hợp đồng | Kiến trúc sư, nhóm kỹ thuật, nhà cung cấp hoặc quản trị nền tảng; thay đổi cam kết vẫn cần chủ sở hữu sản phẩm xác nhận |
| Ví dụ | Đơn hàng tối đa 99 sản phẩm | Cột lưu số lượng có miền lớn hơn hoặc nhỏ hơn 99 |
| Khi thay đổi | Có thể làm thay đổi chính sách hoặc trải nghiệm người dùng | Có thể thay đổi do nâng cấp hoặc cấu hình, nhưng không tự động đổi chính sách |
| Cách kiểm thử | Xác minh giá trị được chấp nhận/từ chối theo quy tắc | Xác minh giới hạn được xử lý rõ ràng và không làm hỏng dữ liệu |

Một giới hạn kỹ thuật có thể trở thành một phần của hợp đồng sản phẩm nếu được công bố, phê duyệt và thiết kế trải nghiệm phù hợp. Ví dụ, API công khai có thể quy định kích thước request tối đa 1 MiB. Khi đó, 1 MiB vừa là giới hạn kỹ thuật vừa là biên hợp đồng cần kiểm thử. Điều quan trọng là không xem một giới hạn nội bộ chưa được công bố như thể đó là quy tắc nghiệp vụ.

## 2. Vì sao phải phân biệt hai loại biên?

Nếu nhóm chỉ nhìn vào kết quả cuối cùng, một yêu cầu có thể bị từ chối mà không rõ đó là hành vi đúng hay lỗi. Người dùng có thể nhập dữ liệu nằm trong miền hợp lệ nhưng bị chặn bởi gateway, thư viện hoặc cơ sở dữ liệu. Nếu nhóm chỉ sửa test để chấp nhận lỗi đó, sản phẩm có thể âm thầm vi phạm cam kết.

Ngược lại, nếu chỉ kiểm tra biên nghiệp vụ mà không kiểm tra giới hạn kỹ thuật, hệ thống có thể chấp nhận đầu vào ở lớp giao diện rồi thất bại khi lưu hoặc xử lý. Điều này gây lỗi một phần, dữ liệu không nhất quán hoặc mất tác động đã thực hiện trước đó.

Phân biệt hai loại biên giúp:

- Xác định đúng nguồn cần làm rõ khi kết quả không như mong đợi.
- Phát hiện khoảng cách giữa hợp đồng sản phẩm và khả năng thực tế của hệ thống.
- Thiết kế test xuyên suốt các lớp, không chỉ kiểm tra một thành phần riêng lẻ.
- Phân biệt lỗi xác thực dữ liệu với lỗi năng lực, cấu hình hoặc lưu trữ.
- Tránh để một giới hạn nội bộ trở thành hành vi công khai ngoài ý muốn.
- Đưa ra quyết định có căn cứ khi cần thay đổi yêu cầu hoặc kiến trúc.

## 3. Miền được chấp nhận thực tế là giao của nhiều giới hạn

Một giá trị thường đi qua nhiều lớp: giao diện, API gateway, dịch vụ ứng dụng, thư viện, cơ sở dữ liệu và dịch vụ bên ngoài. Mỗi lớp có thể áp dụng một giới hạn riêng.

Nếu tất cả giới hạn đo cùng một đại lượng và đều là giới hạn trên, giá trị tối đa có thể đi qua toàn bộ đường xử lý là giới hạn nhỏ nhất trong các lớp. Ví dụ, sản phẩm cho phép tệp 10 MiB, gateway cho phép 8 MiB và dịch vụ lưu trữ cho phép 12 MiB thì request lớn hơn 8 MiB có thể bị chặn trước khi tới dịch vụ lưu trữ.

Tuy nhiên, không phải lúc nào cũng có thể lấy số nhỏ nhất trực tiếp. Các lớp có thể đo những đại lượng khác nhau: byte so với ký tự, kích thước nội dung so với kích thước request, thời gian tuyệt đối so với thời lượng, số bản ghi so với số byte. Khi đơn vị hoặc phạm vi đo khác nhau, cần chuyển đổi và xác định quan hệ trước khi so sánh.

### 3.1. Mô hình các lớp giới hạn

```mermaid
flowchart TD
    U[Đầu vào từ người dùng] --> V[Kiểm tra giao diện]
    V --> G[API Gateway / giao thức]
    G --> A[Kiểm tra nghiệp vụ trong dịch vụ]
    A --> L[Thư viện và kiểu dữ liệu]
    L --> D[Cơ sở dữ liệu / lưu trữ]
    D --> E[Dịch vụ phụ thuộc]
    E --> R[Kết quả trả về]
```

Mỗi lớp có thể từ chối dữ liệu vì lý do khác nhau. Test tích hợp cần xác định lớp nào thực sự từ chối và bảo đảm phản hồi cuối cùng có ý nghĩa đối với người dùng.

### 3.2. Ví dụ miền hợp lệ lớn hơn giới hạn kỹ thuật

Giả sử sản phẩm quy định tên hiển thị tối đa 50 ký tự, nhưng cột cơ sở dữ liệu chỉ lưu được 40 ký tự. Người dùng nhập 45 ký tự:

- Theo quy tắc sản phẩm: dữ liệu hợp lệ.
- Theo giới hạn cơ sở dữ liệu: dữ liệu vượt khả năng lưu hiện tại.
- Kết quả mong đợi của hệ thống: phải lưu thành công theo cam kết 50 ký tự, hoặc sản phẩm phải được thay đổi chính thức để công bố giới hạn thấp hơn.

Nếu giao diện chấp nhận nhưng cơ sở dữ liệu âm thầm cắt chuỗi còn 40 ký tự, hệ thống đã làm sai dữ liệu. Nếu API trả lỗi chung 500, người dùng không biết cách xử lý. Đây là vấn đề thiết kế cần được giải quyết, không phải lý do để tự đổi expected result của test nghiệp vụ.

### 3.3. Khi giới hạn kỹ thuật được phê duyệt thành giới hạn sản phẩm

Đôi khi sản phẩm chủ động chọn giới hạn vì chi phí, hiệu năng hoặc chính sách vận hành. Ví dụ, dịch vụ công khai giới hạn mỗi trang tối đa 100 bản ghi dù cơ sở dữ liệu có thể trả nhiều hơn.

Khi đó, giới hạn cần được:

- Ghi rõ trong tài liệu hoặc hợp đồng.
- Thể hiện nhất quán ở giao diện, API và tài liệu tích hợp.
- Có hành vi rõ khi người dùng yêu cầu vượt giới hạn.
- Có phiên bản hoặc chính sách thay đổi được quản lý.
- Có test tại, dưới và trên biên đã công bố.

Một giới hạn kỹ thuật trở thành cam kết sản phẩm khi được quyết định có chủ đích, không chỉ vì một thành phần tình cờ đang có cấu hình như vậy.

## 4. Phân loại các tình huống khi hai biên không khớp

| Quan hệ giữa hai biên | Ví dụ | Rủi ro | Hướng xử lý |
|---|---|---|---|
| Biên kỹ thuật rộng hơn biên hợp lệ | Sản phẩm cho phép 50 ký tự, cột lưu trữ hỗ trợ 200 | Thường ít rủi ro về khả năng lưu; vẫn cần chặn theo quy tắc sản phẩm | Xác minh đầu vào 51 ký tự bị từ chối theo nghiệp vụ dù nền tảng có thể lưu |
| Biên kỹ thuật trùng biên hợp lệ | Cả hợp đồng và cột lưu trữ cùng giới hạn 50 ký tự | Có thể trùng đơn vị đo nhưng vẫn cần xác minh cách đếm | Test ở mọi lớp và kiểm tra cách đo thống nhất |
| Biên kỹ thuật hẹp hơn biên hợp lệ | Sản phẩm cho phép tệp 10 MiB, gateway chỉ cho 8 MiB | Dữ liệu hợp lệ bị từ chối ở một lớp | Sửa cấu hình/kiến trúc hoặc thay đổi cam kết có phê duyệt |
| Biên kỹ thuật không được công bố | Dịch vụ ngầm từ chối payload trên 2 MiB | Hành vi không nhất quán, khó hỗ trợ | Làm rõ và công bố nếu là giới hạn có chủ đích; nếu không, sửa triển khai |
| Nhiều giới hạn đo khác đơn vị | Giới hạn 50 ký tự ở giao diện và 50 byte ở DB | Dữ liệu Unicode có thể bị từ chối hoặc cắt | Chuẩn hóa định nghĩa và kiểm thử dữ liệu đa byte |
| Giới hạn thay đổi theo cấu hình | Rate limit khác nhau giữa môi trường | Test cho kết quả khác nhau giữa môi trường | Ghi cấu hình, hợp đồng và ngưỡng theo môi trường |

Không nên tự động kết luận mọi giới hạn kỹ thuật hẹp hơn đều là lỗi. Có thể đó là giới hạn được thiết kế và phê duyệt. Câu hỏi cần trả lời là giới hạn đó có phù hợp với hợp đồng, có được công bố và có được xử lý nhất quán không.

## 5. Ví dụ: giới hạn ký tự và giới hạn byte

Giả sử quy tắc sản phẩm cho phép tên hiển thị tối đa 50 ký tự hiển thị. Giao diện đếm theo grapheme cluster, nhưng cơ sở dữ liệu dùng giới hạn 50 byte UTF-8.

Một ký tự ASCII thường chiếm một byte UTF-8. Nhiều ký tự tiếng Việt có dấu hoặc emoji chiếm nhiều byte. Vì vậy, chuỗi có 45 ký tự hiển thị có thể vượt 50 byte dù vẫn nằm trong miền hợp lệ của sản phẩm.

### 5.1. Bộ test cần phân biệt đơn vị

| ID | Dữ liệu | Số ký tự hiển thị | Số byte UTF-8 | Kỳ vọng theo sản phẩm |
|---|---|---:|---:|---|
| TC-NAME-TECH-01 | 50 ký tự ASCII | 50 | 50 | Chấp nhận |
| TC-NAME-TECH-02 | 45 ký tự đa byte | 45 | Trên 50 | Chấp nhận nếu vẫn đúng 45 grapheme và không có giới hạn byte được công bố |
| TC-NAME-TECH-03 | 51 ký tự ASCII | 51 | 51 | Từ chối do vượt biên nghiệp vụ |
| TC-NAME-TECH-04 | 50 grapheme có dấu kết hợp | 50 | Có thể lớn hơn 50 | Chấp nhận nếu quy tắc đếm là grapheme cluster |

Các chuỗi cụ thể cần được tạo và đếm bằng cùng quy tắc đã được xác nhận trong sản phẩm. Bảng nhấn mạnh rằng số ký tự hiển thị và số byte không thể thay thế cho nhau.

### 5.2. Điều cần quan sát

- Giao diện và API có áp dụng cùng định nghĩa về độ dài không?
- Dịch vụ có từ chối trước khi ghi dữ liệu nếu không thể lưu không?
- Có cắt chuỗi âm thầm hoặc làm mất dấu không?
- Nếu bị từ chối, thông báo có chỉ rõ giới hạn mà người dùng cần biết không?
- Dữ liệu hiện có có bị thay đổi khi nâng cấp giới hạn cột không?

Nếu hợp đồng chỉ giới hạn 50 ký tự hiển thị, giải pháp kỹ thuật cần hỗ trợ dữ liệu đó xuyên suốt. Nếu nhóm quyết định giới hạn theo byte vì lý do sản phẩm, phải sửa mô tả công khai để người dùng hiểu đúng giới hạn.

## 6. Ví dụ: giới hạn tệp ở nhiều lớp

Giả sử sản phẩm cam kết nhận tệp có kích thước nội dung tối đa 10 MiB. Đường xử lý gồm:

- API gateway giới hạn toàn bộ request ở 8 MiB.
- Dịch vụ ứng dụng kiểm tra nội dung tệp tối đa 10 MiB.
- Dịch vụ lưu trữ cho phép mỗi đối tượng tối đa 12 MiB.

Với request multipart, kích thước toàn bộ request có thể lớn hơn nội dung tệp do phần header và boundary. Gateway có thể từ chối một tệp có nội dung nhỏ hơn 8 MiB nếu phần overhead làm request vượt giới hạn.

### 6.1. Phân biệt đại lượng

| Giới hạn | Đại lượng được đo | Ví dụ |
|---|---|---|
| Sản phẩm | Kích thước nội dung tệp | Tối đa 10 MiB |
| Gateway | Kích thước toàn bộ request | Tối đa 8 MiB |
| Dịch vụ ứng dụng | Kích thước nội dung sau khi nhận | Tối đa 10 MiB |
| Lưu trữ | Kích thước đối tượng được lưu | Tối đa 12 MiB |

Không thể kết luận gateway thấp hơn sản phẩm chỉ bằng cách so sánh 8 với 10 nếu hai giới hạn đo khác đại lượng. Cần tính cả overhead và cách truyền dữ liệu. Tuy nhiên, nếu request chứa một tệp 9 MiB chắc chắn lớn hơn giới hạn gateway 8 MiB thì cam kết 10 MiB không thể được đáp ứng trên đường đi đó.

### 6.2. Các test tích hợp cần có

- Tệp nội dung ngay dưới, đúng tại và ngay trên 10 MiB.
- Request có nội dung tệp dưới 10 MiB nhưng tổng request gần giới hạn gateway.
- Tệp hợp lệ được nhận qua gateway, xử lý và lưu thành công.
- Tệp vượt giới hạn bị từ chối trước khi tạo bản ghi hoặc đối tượng dở dang.
- Gateway từ chối request thì hệ thống trả lỗi có thể hiểu được, không phải lỗi máy chủ chung không giải thích.
- Nếu upload bị gián đoạn, tài nguyên tạm được giải phóng theo chính sách.

Nếu gateway không thể hỗ trợ request cần thiết, nhóm cần điều chỉnh giới hạn gateway hoặc thay đổi hợp đồng sản phẩm qua quy trình phê duyệt. Chỉ sửa kiểm tra ở dịch vụ ứng dụng không giải quyết được giới hạn xảy ra trước khi request đến dịch vụ.

## 7. Giới hạn kiểu số và giới hạn nghiệp vụ

Một kiểu dữ liệu có miền biểu diễn hữu hạn. Ví dụ, số nguyên có dấu 32 bit thường biểu diễn từ −2.147.483.648 đến 2.147.483.647. Một nghiệp vụ có thể chỉ cho phép số lượng từ 1 đến 99, hoặc cần lưu một số định danh lớn hơn miền của kiểu đang dùng.

### 7.1. Các trường hợp cần phân biệt

1. **Kiểu dữ liệu rộng hơn miền nghiệp vụ:** kiểu số có thể lưu giá trị lớn hơn nhiều so với mức sản phẩm cho phép. Hệ thống vẫn phải từ chối giá trị ngoài miền nghiệp vụ.
2. **Kiểu dữ liệu hẹp hơn miền nghiệp vụ:** một giá trị được yêu cầu chấp nhận nhưng không thể biểu diễn. Đây là xung đột cần sửa kiểu hoặc thay đổi cam kết có phê duyệt.
3. **Tràn trong phép tính trung gian:** hai giá trị riêng lẻ đều hợp lệ nhưng phép nhân hoặc cộng có thể vượt miền biểu diễn.
4. **Ép kiểu mất dữ liệu:** giá trị lớn bị chuyển sang kiểu nhỏ hơn, bị cắt phần thập phân hoặc đổi dấu.

### 7.2. Ví dụ số lượng và tổng tiền

Giả sử số lượng mỗi dòng được phép đến 99.999 và đơn giá đến 2.000.000.000 đồng. Mỗi đầu vào có thể hợp lệ riêng lẻ, nhưng tích số lượng nhân đơn giá có thể vượt miền của một kiểu số nguyên 32 bit.

Test cần kiểm tra:

- Giá trị nhỏ nhất và lớn nhất được phép của từng trường.
- Tích của hai giá trị lớn nhất hợp lệ.
- Tổng nhiều dòng hàng khi cộng dồn.
- Giá trị ngay dưới, đúng tại và ngay trên giới hạn kiểu lưu trữ hoặc kiểu tính toán.
- Giá trị âm hoặc vượt miền nghiệp vụ phải bị từ chối trước khi gây tràn.
- Kết quả không bị đổi dấu, quay vòng hoặc bị cắt âm thầm.

Đối với tiền tệ, cần xác định kiểu số thập phân hoặc đơn vị nhỏ nhất được dùng, số chữ số thập phân, quy tắc làm tròn và giới hạn tổng. Không nên dùng một kiểu số thực gần đúng cho tiền chỉ vì nó có thể lưu một phạm vi lớn; cần chọn biểu diễn phù hợp với yêu cầu chính xác.

### 7.3. Phép tính trung gian cũng có biên

Một hệ thống có thể lưu được hai giá trị đầu vào nhưng không lưu được kết quả trung gian. Ví dụ, tính `width × height × bytesPerPixel` có thể tràn trước khi kiểm tra kích thước ảnh. Test nên kiểm tra phép nhân ở gần giới hạn và xác minh hệ thống từ chối an toàn trước khi cấp phát bộ nhớ hoặc xử lý dữ liệu quá lớn.

## 8. Giới hạn thời gian và miền thời gian của nền tảng

Biên nghiệp vụ có thể là thời hạn mã xác thực, thời gian đặt chỗ hoặc ngày hiệu lực chính sách. Biên kỹ thuật có thể đến từ kiểu timestamp, độ chính xác đồng hồ, múi giờ, giới hạn lịch của thư viện hoặc cách lưu thời gian.

Ví dụ, nghiệp vụ yêu cầu lưu ngày sinh từ năm 1900 đến hiện tại. Cơ sở dữ liệu hoặc thư viện có thể hỗ trợ một miền ngày khác. Cần kiểm tra ngày biên theo quy tắc nghiệp vụ và khả năng lưu trữ, đồng thời không nhầm miền ngày được hỗ trợ bởi nền tảng với miền ngày được phép theo sản phẩm.

Các rủi ro gồm:

- Múi giờ khiến ngày địa phương chuyển sang ngày UTC khác.
- Timestamp bị giới hạn ở một khoảng thời gian nhất định.
- Độ chính xác mili giây bị mất khi chuyển sang giây.
- Ngày nhuận hoặc ngày cuối tháng được xử lý khác nhau.
- Đồng hồ máy chủ lệch làm thời hạn hết sớm hoặc muộn.
- Chuyển đổi ngày giờ tràn hoặc không thể biểu diễn ở nền tảng đích.

Test nên dùng đồng hồ cố định, xác định rõ múi giờ và kiểm tra cả giá trị nghiệp vụ lẫn khả năng chuyển đổi qua từng lớp. Nếu hợp đồng cho phép một ngày mà nền tảng không thể lưu, cần xử lý như xung đột yêu cầu-kỹ thuật.

## 9. Giới hạn phân trang, giao thức và dịch vụ phụ thuộc

### 9.1. Kích thước trang

Sản phẩm có thể cho phép người dùng yêu cầu tối đa 100 bản ghi mỗi trang, trong khi dịch vụ truy vấn hoặc gateway giới hạn 50. Nếu API nhận `pageSize=100` nhưng trả về 50 mà không thông báo, hành vi không rõ ràng.

Hãy xác định API phải:

- Chấp nhận đến 100 và trả đủ nếu có dữ liệu.
- Từ chối giá trị trên 100.
- Hay giới hạn về 50 theo hợp đồng đã công bố.

Sau đó kiểm tra 49, 50, 51, 99, 100 và 101 nếu 50 là giới hạn kỹ thuật hoặc 100 là giới hạn sản phẩm. Kiểm tra metadata phân trang, tổng số bản ghi và việc không trùng hoặc thiếu dữ liệu.

### 9.2. Giới hạn giao thức và header

HTTP server, proxy hoặc thư viện có thể giới hạn độ dài URL, header, cookie hoặc số header. Một yêu cầu hợp lệ theo nghiệp vụ vẫn có thể bị từ chối trước khi tới ứng dụng.

Test cần xác định giới hạn nằm ở đâu, phản hồi nào được trả, log có chỉ ra lớp từ chối không và các thành phần có cùng cấu hình hay không. Không nên đưa dữ liệu nhạy cảm vào log chỉ để chẩn đoán giới hạn.

### 9.3. Rate limit của dịch vụ ngoài

Một nhà cung cấp có thể giới hạn số yêu cầu mỗi giây hoặc mỗi ngày. Giới hạn này là ràng buộc tích hợp, không nhất thiết là quy tắc nghiệp vụ người dùng.

Kiểm tra hệ thống xử lý phản hồi giới hạn, retry theo thời gian chờ được chỉ định, không retry vô hạn và không tạo tác động trùng lặp. Nếu giới hạn nhà cung cấp thấp hơn nhu cầu sản phẩm, cần có cơ chế hàng đợi, cache, thỏa thuận hạn mức hoặc điều chỉnh cam kết.

## 10. Cách thiết kế test cho hai loại biên

### 10.1. Bước 1: lập danh sách biên và nguồn

Với mỗi trường hoặc hành động, ghi:

- Biên nghiệp vụ và nguồn yêu cầu.
- Biên kỹ thuật ở từng lớp.
- Đơn vị đo và cách chuyển đổi.
- Giá trị bao gồm hay loại trừ biên.
- Cấu hình hoặc phiên bản có ảnh hưởng.

Không ghi một con số đơn lẻ mà không có nguồn. Ví dụ “max=50” chưa cho biết đó là 50 ký tự, byte, phần tử hay request.

### 10.2. Bước 2: so sánh miền và tìm xung đột

Với cùng một đại lượng, so sánh biên sản phẩm với biên kỹ thuật. Nếu biên kỹ thuật nhỏ hơn, xác định đường đi nào bị chặn và người dùng nào bị ảnh hưởng. Nếu đơn vị khác nhau, chuyển đổi theo định nghĩa chính xác trước khi so sánh.

### 10.3. Bước 3: chọn bộ giá trị

Với mỗi biên quan trọng, chọn:

- Ngay dưới biên.
- Đúng tại biên.
- Ngay trên biên.
- Giá trị đại diện ở giữa miền nếu cần kiểm tra hành vi thông thường.
- Giá trị cực đoan hoặc tổ hợp nhiều biên theo rủi ro.

Lặp lại cho cả biên nghiệp vụ và biên kỹ thuật. Nếu hai biên gần nhau, cần kiểm tra cả khoảng nằm giữa chúng.

### 10.4. Bước 4: chạy xuyên suốt các lớp

Gửi dữ liệu qua đường xử lý thực tế và quan sát:

- Lớp nào chấp nhận hoặc từ chối.
- Giá trị có bị chuẩn hóa, làm tròn, cắt hoặc chuyển đổi không.
- Dữ liệu sau lưu có giữ nguyên không.
- Có tác động phụ xảy ra trước khi lỗi được trả về không.
- Phản hồi có đúng hợp đồng và đủ thông tin cho người dùng không.

Test đơn vị có thể xác minh từng giới hạn nội bộ, nhưng test tích hợp cần xác minh toàn bộ đường đi. Một bài test chỉ gọi hàm validation không chứng minh gateway hoặc cơ sở dữ liệu dùng cùng quy tắc.

### 10.5. Bước 5: xác minh hành vi từ chối và phục hồi

Khi chạm giới hạn kỹ thuật, hệ thống cần từ chối hoặc xử lý theo chính sách đã xác định. Kiểm tra:

- Không lưu dữ liệu một phần hoặc dữ liệu bị cắt ngoài ý muốn.
- Không trừ tiền, tạo giao dịch hoặc phát sự kiện khi thao tác đã thất bại.
- Tài nguyên tạm được giải phóng.
- Có thể tiếp tục thao tác hợp lệ sau khi điều kiện giới hạn được giải phóng.
- Lỗi được ghi nhận đủ để điều tra nhưng không lộ dữ liệu nhạy cảm.

## 11. Ma trận ví dụ kết hợp biên hợp lệ và biên kỹ thuật

| Tình huống | Biên hợp lệ | Biên kỹ thuật | Test trọng tâm |
|---|---|---|---|
| Tên hiển thị | 50 grapheme | 50 byte ở DB | 50 ký tự ASCII; 45 ký tự đa byte; 51 ký tự; kiểm tra lưu nguyên vẹn |
| Tệp tải lên | Nội dung 10 MiB | Request gateway 8 MiB | Nội dung hợp lệ nhưng request vượt gateway; kiểm tra lớp từ chối |
| Số lượng | 1 đến 99.999 | Kiểu số nguyên 16 bit | Giá trị nghiệp vụ tối đa và giá trị có thể tràn kiểu |
| Tổng tiền | Đơn hàng đến 10 tỷ đồng | Kiểu tính toán có giới hạn thấp hơn | Phép nhân và cộng dồn tại cực đại; không tràn hoặc đổi dấu |
| Ngày hiệu lực | Từ 1900 đến hiện tại | Thư viện timestamp có miền khác | Ngày biên nghiệp vụ và chuyển đổi qua DB/API |
| Kích thước trang | Tối đa 100 | Truy vấn nội bộ chỉ lấy 50 | 51 và 100 bản ghi; xác minh hợp đồng và metadata |
| Tần suất | Người dùng được 100 yêu cầu/phút | Nhà cung cấp chỉ cho 20 yêu cầu/giây | Tạo tải gần ngưỡng, kiểm tra hàng đợi, retry và phản hồi |

Các con số trong bảng là ví dụ giả định để minh họa cách so sánh. Khi áp dụng vào dự án, thay bằng giá trị và nguồn thực tế của sản phẩm, thư viện, cơ sở dữ liệu và hạ tầng.

## 12. Viết test case khi biên kỹ thuật thấp hơn biên hợp lệ

Khi phát hiện xung đột, test case cần ghi nhận cả cam kết và giới hạn thực tế để tránh kết luận sai.

| Thuộc tính | Nội dung minh họa |
|---|---|
| ID | TC-UPLOAD-LIMIT-INT-001 |
| Mục tiêu | Xác minh tệp nằm trong miền sản phẩm được xử lý xuyên suốt các lớp |
| Biên hợp lệ | Nội dung tệp tối đa 10 MiB theo hợp đồng sản phẩm |
| Biên kỹ thuật đã biết | Gateway giới hạn request ở 8 MiB |
| Dữ liệu | Tệp nội dung 9 MiB; request multipart lớn hơn 8 MiB |
| Bước thực hiện | Gửi tệp qua endpoint công khai và theo dõi phản hồi ở gateway, dịch vụ và lưu trữ |
| Kết quả theo hợp đồng | Tệp 9 MiB phải được nhận và lưu thành công nếu hợp đồng cam kết nội dung đến 10 MiB |
| Quan sát kỹ thuật | Gateway từ chối trước khi dịch vụ ứng dụng nhận request |
| Kết luận | Có xung đột giữa cam kết sản phẩm và cấu hình gateway; cần sửa cấu hình/kiến trúc hoặc phê duyệt thay đổi hợp đồng |

Test này có thể thất bại ở trạng thái hiện tại và vẫn có giá trị: nó cung cấp bằng chứng rõ về khoảng cách giữa cam kết và khả năng thực tế. Không nên đổi kết quả mong đợi thành “từ chối” chỉ để phù hợp với cấu hình gateway nếu chưa có quyết định thay đổi sản phẩm.

## 13. Những nhầm lẫn thường gặp

**“Giới hạn kỹ thuật là giới hạn hợp lệ của sản phẩm.”** Chỉ đúng khi giới hạn đó được công bố và phê duyệt như một phần của hợp đồng. Giới hạn nội bộ không tự động thay đổi cam kết.

**“Nếu cơ sở dữ liệu lưu được thì sản phẩm phải chấp nhận.”** Khả năng lưu rộng hơn không có nghĩa nghiệp vụ cho phép mọi giá trị. Hệ thống vẫn phải kiểm tra biên hợp lệ.

**“Chỉ cần test validation ở giao diện.”** Dữ liệu còn đi qua API, dịch vụ, thư viện, cơ sở dữ liệu và hạ tầng. Các lớp có thể dùng đơn vị hoặc giới hạn khác nhau.

**“Giới hạn 50 luôn có cùng ý nghĩa.”** Nó có thể là 50 byte, ký tự, code point, grapheme, bản ghi hoặc request. Phải ghi đơn vị và cách đo.

**“Lỗi vượt giới hạn chỉ cần trả thông báo.”** Cần kiểm tra dữ liệu, giao dịch, sự kiện và tài nguyên có bị thay đổi một phần hay không.

**“Nâng cấp nền tảng tự động giải quyết xung đột.”** Nâng cấp có thể mở rộng một giới hạn nhưng vẫn còn giới hạn ở lớp khác. Cần kiểm tra lại toàn bộ đường đi và hợp đồng.

## 14. Checklist phân biệt hai loại biên

- Đã xác định nguồn yêu cầu hoặc hợp đồng cho biên hợp lệ chưa?
- Đã liệt kê giới hạn kiểu dữ liệu, thư viện, DB, gateway và dịch vụ phụ thuộc chưa?
- Mỗi giới hạn có đơn vị và phạm vi đo rõ ràng chưa?
- Có giới hạn kỹ thuật nào thấp hơn miền sản phẩm không?
- Có giới hạn kỹ thuật nào đã được công bố như một phần hợp đồng không?
- Đã kiểm tra giá trị ngay dưới, tại và ngay trên từng biên quan trọng chưa?
- Đã kiểm tra dữ liệu đa byte, chuyển đổi, làm tròn hoặc phép tính trung gian chưa?
- Đã xác định lớp thực sự từ chối dữ liệu chưa?
- Dữ liệu có bị cắt, đổi dấu, tràn hoặc lưu một phần không?
- Phản hồi lỗi có nhất quán và có thể hiểu được không?
- Sau khi giải phóng tài nguyên hoặc sửa cấu hình, thao tác hợp lệ có hoạt động lại không?
- Các giới hạn được ghi nhận và truy vết tới chủ sở hữu phù hợp chưa?

## 15. Tự kiểm tra kiến thức

1. Sản phẩm cho phép tên tối đa 50 ký tự nhưng cơ sở dữ liệu chỉ lưu 40 ký tự. Người dùng nhập 45 ký tự. Đây là lỗi thuộc loại biên nào và cần kiểm tra gì?
2. API cam kết nhận tệp 10 MiB, nhưng gateway giới hạn toàn bộ request ở 8 MiB. Vì sao chỉ tăng giới hạn ở dịch vụ ứng dụng có thể không giải quyết được vấn đề?
3. Một kiểu số có thể lưu giá trị lớn hơn giới hạn nghiệp vụ. Hệ thống có nên chấp nhận giá trị vượt giới hạn nghiệp vụ chỉ vì kiểu dữ liệu cho phép không?
4. Khi giới hạn sản phẩm và giới hạn kỹ thuật dùng đơn vị khác nhau, cần làm gì trước khi so sánh?
5. Một request vượt giới hạn bị từ chối. Ngoài thông báo lỗi, cần xác minh những gì?
6. Khi nào một giới hạn kỹ thuật có thể được xem là một phần của hợp đồng sản phẩm?

**Gợi ý trả lời:**

1. Miền hợp lệ của sản phẩm rộng hơn giới hạn lưu trữ kỹ thuật. Cần xác minh API và DB có giữ nguyên 45 ký tự hay không; nếu DB từ chối hoặc cắt dữ liệu thì có xung đột cần sửa.
2. Gateway từ chối request trước khi nó tới dịch vụ ứng dụng. Cần điều chỉnh gateway hoặc thay đổi hợp đồng sản phẩm qua phê duyệt.
3. Không. Biên nghiệp vụ vẫn phải được thực thi dù nền tảng có khả năng lưu giá trị lớn hơn.
4. Xác định chính xác đại lượng và cách đo, sau đó chuyển đổi về cùng đơn vị hoặc cùng phạm vi trước khi so sánh.
5. Xác minh không có dữ liệu một phần, giao dịch, sự kiện hoặc tác động phụ; tài nguyên được giải phóng và trạng thái trước đó được giữ đúng.
6. Khi được chủ sở hữu sản phẩm phê duyệt, ghi rõ trong tài liệu/hợp đồng, có hành vi từ chối nhất quán và được kiểm thử tại biên.

## 16. Ghi nhớ khi kiểm thử giới hạn

- Biên hợp lệ xuất phát từ nghiệp vụ hoặc hợp đồng; biên kỹ thuật xuất phát từ khả năng biểu diễn và xử lý.
- Một giới hạn nội bộ không tự động trở thành cam kết sản phẩm.
- Miền thực tế phải đi qua mọi lớp xử lý và các lớp cần thống nhất về đơn vị, cách đo và kết quả.
- Khi giới hạn kỹ thuật hẹp hơn biên hợp lệ, ghi nhận xung đột và xử lý ở cấp thiết kế hoặc hợp đồng.
- Kiểm tra cả biên nghiệp vụ, biên kỹ thuật và khoảng giữa hai biên.
- Xác minh dữ liệu không bị cắt, tràn, lưu một phần hoặc tạo tác động phụ khi bị từ chối.
- Ghi nguồn, đơn vị, cấu hình, phiên bản và chủ sở hữu của từng giới hạn để test có thể truy vết.
