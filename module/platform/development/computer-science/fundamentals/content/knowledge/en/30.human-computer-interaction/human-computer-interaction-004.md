# Ngăn ngừa lỗi, thông báo lỗi và hỗ trợ phục hồi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi thao tác của người dùng, lỗi do hiểu sai cách hệ thống hoạt động và lỗi kỹ thuật phát sinh trong hệ thống.
2. Thiết kế giao diện để **ngăn ngừa lỗi** bằng ràng buộc hợp lý, dấu hiệu nhận biết, phản hồi kịp thời và giá trị mặc định an toàn.
3. Viết **thông báo lỗi** rõ điều gì xảy ra, ảnh hưởng đến đâu và người dùng có thể làm gì tiếp theo.
4. Chọn cách **phục hồi** phù hợp như sửa tại chỗ, hoàn tác, thử lại, lưu bản nháp, khôi phục phiên hoặc liên hệ hỗ trợ.
5. Liên hệ thiết kế tương tác với các khái niệm khoa học máy tính: kiểm tra dữ liệu, máy trạng thái, giao dịch, tính lặp lại an toàn và xử lý lỗi mạng.
6. Kiểm thử và đo lường khả năng ngăn lỗi, phát hiện lỗi và hoàn thành tác vụ sau lỗi, kể cả với người dùng sử dụng bàn phím hoặc công nghệ hỗ trợ.

Bài thuộc chương **Tương tác người và máy** của học phần **Nền tảng khoa học máy tính (COMPUTER_SCIENCE_FUNDAMENTALS)**. Mục tiêu là kết nối tư duy thuật toán, logic, biểu diễn thông tin, chương trình, mạng và cơ sở dữ liệu với trải nghiệm của người thật khi sử dụng phần mềm.

## 1. Lỗi trong tương tác người và máy là gì?

Một người đặt vé tàu chọn nhầm ngày, một người điền biểu mẫu thiếu mã bưu chính, hoặc người dùng bấm “Thanh toán” rồi mất kết nối mạng. Các tình huống đều cản trở mục tiêu, nhưng nguyên nhân và cách xử lý khác nhau.

Trong tương tác người và máy (Human–Computer Interaction, **HCI**), “lỗi” không chỉ là chương trình bị crash. Lỗi có thể xảy ra khi:

- Người dùng chọn hoặc nhập một hành động không khớp với mục tiêu của họ.
- Giao diện khiến người dùng hiểu sai ý nghĩa nút, trạng thái hay quy trình.
- Phần mềm từ chối dữ liệu hợp lệ vì kiểm tra không phù hợp.
- Một thao tác hợp lệ không hoàn tất vì mất mạng, hết phiên, xung đột dữ liệu hoặc dịch vụ gặp sự cố.
- Hệ thống hoàn tất hành động nhưng không báo rõ kết quả, khiến người dùng không biết có nên làm lại.

**Trách nhiệm thiết kế:** hỗ trợ người dùng đạt mục tiêu trong điều kiện thực tế, kể cả khi họ thiếu kinh nghiệm, bị phân tâm, nhập sai hoặc gặp sự cố. Một giao diện tốt giảm khả năng lỗi xảy ra và giúp phục hồi khi lỗi vẫn xuất hiện.

### 1.1. Slips, mistakes và lỗi hệ thống

Có thể dùng ba nhóm để phân tích nguyên nhân:

| Nhóm | Đặc điểm | Ví dụ | Hướng xử lý chính |
|---|---|---|---|
| **Slips** — sai thao tác | Người dùng biết mục tiêu đúng nhưng thực hiện sai động tác | Bấm “Xóa” thay vì “Lưu”, gõ nhầm một chữ số | Tăng khả năng phân biệt, giới hạn thao tác nguy hiểm, hoàn tác, xác nhận khi cần. |
| **Mistakes** — sai trong cách hiểu hoặc quyết định | Người dùng xây dựng kế hoạch sai vì không hiểu hệ thống hoặc thông tin | Tưởng “Lưu nháp” đã gửi hồ sơ; hiểu nhầm múi giờ | Làm rõ mô hình hoạt động, nhãn, ngữ cảnh, xem trước kết quả và hướng dẫn đúng thời điểm. |
| **Lỗi kỹ thuật/hệ thống** | Hệ thống không thực hiện được thao tác như dự kiến | Timeout, lỗi lưu dữ liệu, xung đột phiên bản | Thông báo trạng thái chính xác, bảo toàn dữ liệu, thử lại an toàn và đường phục hồi. |

Một sự cố có thể có nhiều nguyên nhân. Nếu nút “Gửi” nằm sát nút “Hủy”, người dùng bấm nhầm là slip nhưng bố cục giao diện cũng đã góp phần gây lỗi. Không nên mặc định quy mọi sự cố cho “người dùng bất cẩn”.

### 1.2. Phân biệt lỗi, phát hiện lỗi và hậu quả

- **Lỗi đầu vào:** một trường không đáp ứng quy tắc, ví dụ email thiếu ký tự cần thiết.
- **Lỗi thao tác:** hành động không khớp mục tiêu, ví dụ chọn nhầm tài khoản nhận.
- **Lỗi thực thi:** yêu cầu đã hợp lệ nhưng máy chủ xử lý thất bại.
- **Hậu quả:** mất dữ liệu, mất thời gian, phải làm lại, thanh toán trùng, hoặc đưa ra quyết định sai.

Cùng một lỗi đầu vào có thể chỉ mất vài giây nếu hệ thống chỉ rõ cách sửa, nhưng cũng có thể khiến người dùng bỏ dở quy trình nếu biểu mẫu xóa sạch dữ liệu đã nhập. Vì vậy đánh giá thiết kế cần xét cả **mức nghiêm trọng và khả năng phục hồi**, không chỉ đếm số thông báo lỗi.

## 2. Chu trình tương tác: hành động, phản hồi và điều chỉnh

Người dùng thường đi qua một vòng lặp: hình thành mục tiêu, chọn hành động, thao tác, nhìn phản hồi, so sánh kết quả với mục tiêu rồi quyết định bước tiếp theo.

~~~mermaid
flowchart LR
    A[Mục tiêu của người dùng] --> B[Chọn hành động]
    B --> C[Thực hiện thao tác]
    C --> D[Hệ thống xử lý]
    D --> E[Phản hồi hiển thị]
    E --> F[Người dùng đánh giá kết quả]
    F -->|Cần điều chỉnh| B
    F -->|Đạt mục tiêu| G[Hoàn thành]
~~~

Rủi ro xuất hiện ở nhiều chỗ:

- **Trước thao tác:** nhãn không rõ, điều khiển quá giống nhau, quy tắc bị giấu.
- **Trong thao tác:** trường nhập dễ nhầm, nút bị bấm nhiều lần, không hỗ trợ kiểm tra.
- **Sau thao tác:** không có trạng thái đang xử lý, báo lỗi chung chung, xóa dữ liệu, hoặc không biết hệ thống đã nhận yêu cầu chưa.

Ba lớp thiết kế tương ứng là:

1. **Ngăn ngừa:** làm cho lựa chọn hợp lệ trở nên dễ nhận biết và thao tác sai khó xảy ra.
2. **Phát hiện và giải thích:** cho người dùng biết vấn đề cụ thể, đúng thời điểm và bằng ngôn ngữ có thể hiểu.
3. **Hỗ trợ phục hồi:** giữ lại công việc, cung cấp bước tiếp theo và tạo đường quay lại trạng thái phù hợp.

Cả ba phải được xét ngay từ thiết kế luồng tác vụ, không chỉ thêm thông báo lỗi sau khi phần mềm đã viết xong.

## 3. Ngăn ngừa lỗi trước khi người dùng bấm nút

### 3.1. Hiển thị rõ ý nghĩa và kết quả của hành động

Nhãn như “OK”, “Xác nhận”, “Tiếp tục” đôi khi thiếu ngữ cảnh. Với hành động quan trọng, mô tả rõ kết quả:

| Ít rõ ràng | Rõ hơn trong ngữ cảnh |
|---|---|
| “OK” ở hộp thoại xóa tệp | “Xóa 3 tệp” |
| “Xác nhận” ở trang đặt hàng | “Đặt hàng và thanh toán” |
| “Gửi” ở biểu mẫu | “Gửi hồ sơ đăng ký” |
| “Hủy” nằm cạnh nút lưu | “Bỏ thay đổi chưa lưu” |

Nhãn phải phản ánh **hành vi thực tế**. Nếu hệ thống chỉ tạo đơn chờ thanh toán, không được ghi “Đã thanh toán”.

Một **signifier** (dấu hiệu cho biết cách tương tác) như nút rõ trạng thái, con trỏ phù hợp, nhãn trường hoặc biểu tượng kèm chữ giúp người dùng nhận ra điều khiển. Khả năng thao tác (*affordance*) phải phù hợp với điều mà giao diện gợi ra.

### 3.2. Ràng buộc hợp lý thay vì bắt người dùng tự đoán

**Constraint** giới hạn lựa chọn để giảm thao tác không hợp lệ:

- Chỉ cho chọn ngày trong khoảng hợp lệ nếu lịch thực sự đã biết khoảng đó.
- Chỉ hiển thị phương thức vận chuyển được hỗ trợ cho địa chỉ đã chọn.
- Với số lượng hàng, dùng điều khiển nhập số có mô tả min/max phù hợp; vẫn kiểm tra phía máy chủ.
- Khi người dùng chọn “Nhận tại cửa hàng”, hiển thị trường chọn cửa hàng thay vì buộc nhập địa chỉ nhận hàng không cần thiết.

Tuy nhiên, ràng buộc cứng có thể gây lỗi mới. Nếu lịch không cho chọn ngày vì dữ liệu tải chưa xong, người dùng có thể tưởng hết chỗ. Cần phân biệt **đang tải**, **không có lựa chọn** và **không hợp lệ**.

**Không sử dụng disabled làm lời giải thích duy nhất.** Nút bị vô hiệu hóa mà không chỉ rõ điều kiện để bật lại tạo cảm giác “giao diện bị hỏng”. Khi hợp lý, trình bày ngay gần nút điều kiện còn thiếu.

### 3.3. Giá trị mặc định an toàn

Mặc định nên giảm rủi ro khi người dùng giữ nguyên:

- Tùy chọn không công khai dữ liệu cá nhân có thể là mặc định phù hợp với ngữ cảnh.
- Với thao tác gửi thông báo hàng loạt, chọn “Xem trước” trước khi gửi thực tế.
- Hệ thống chỉnh sửa tài liệu cần hiển thị rõ thay đổi đã lưu hay còn nháp.

Tránh điền sẵn những lựa chọn mang ý nghĩa pháp lý, tài chính hoặc đồng ý sử dụng dữ liệu mà người dùng chưa chủ động quyết định. “An toàn” cần xét cả quyền lựa chọn và tác động thực tế, không chỉ giảm số lần nhấp.

### 3.4. Ngăn lỗi dựa vào nhận biết thay vì trí nhớ

Người dùng dễ mắc lỗi khi phải nhớ mã, tên trường hoặc quy tắc nằm ở một màn hình khác. Hãy giúp họ **nhận biết** ngay tại điểm cần quyết định:

- Hiển thị định dạng mong muốn ngay dưới trường nhập.
- Đưa ví dụ giá trị hợp lệ, nhưng phân biệt ví dụ với dữ liệu thật.
- Duy trì nhãn trường kể cả khi đã có nội dung; không dùng placeholder làm nhãn duy nhất.
- Hiển thị đơn vị (kg, MB, VND) thay vì để người dùng đoán.
- Nếu hệ thống hiển thị thời gian, nêu rõ múi giờ.
- Xem lại chi tiết đơn hàng, địa chỉ nhận và tổng phí trước hành động khó hoàn tác.

Kỹ thuật này liên hệ đến **biểu diễn thông tin**: cùng một giá trị có thể được hiểu khác nhau nếu thiếu đơn vị, kiểu dữ liệu hoặc ngữ cảnh.

### 3.5. Phản hồi tức thời và trạng thái hệ thống

Khi người dùng thao tác, giao diện cần cho biết:

- Hệ thống **đã nhận** hành động hay chưa.
- Tác vụ **đang thực hiện** hay đã hoàn tất.
- Kết quả **thành công**, **thất bại** hay **chưa thể xác định**.
- Có thể tiếp tục, hủy hoặc thử lại không.

Ví dụ: khi tải lên tệp, hiển thị tên tệp, kích thước, tiến trình nếu đo được, trạng thái “Đang tải lên”, “Đã lưu” hoặc “Không tải lên được”. Một spinner vô thời hạn thiếu ngữ cảnh chỉ khiến người dùng chờ hoặc bấm lại.

Phản hồi phải đúng với trạng thái thật của hệ thống. Không hiện thông báo “Đã lưu” chỉ vì giao diện đã thêm dòng dữ liệu trên màn hình trong khi máy chủ chưa xác nhận.

## 4. Kiểm tra dữ liệu đầu vào đúng thời điểm

**Validation** là quá trình kiểm tra dữ liệu so với các điều kiện hợp lệ. Có thể kiểm tra khi nhập, khi rời trường, khi gửi biểu mẫu và trên máy chủ.

### 4.1. Kiểm tra ở đâu?

| Thời điểm | Phù hợp cho | Rủi ro cần tránh |
|---|---|---|
| **Trong lúc nhập** | Gợi ý định dạng, độ dài, mức hoàn thành mật khẩu | Báo lỗi khi người dùng chưa nhập xong; nhảy bố cục liên tục. |
| **Khi rời trường (blur)** | Kiểm tra định dạng đã hoàn tất như ngày sinh, địa chỉ email | Cảnh báo quá sớm hoặc không cập nhật sau khi sửa. |
| **Khi gửi** | Kiểm tra tổng thể, quan hệ giữa nhiều trường | Nếu chỉ báo lỗi lúc gửi, người dùng phải quay lại sửa nhiều chỗ. |
| **Trên máy chủ** | Xác thực dữ liệu có thẩm quyền, quyền truy cập, tồn kho, tính duy nhất | Độ trễ và gián đoạn; cần trả lỗi có thể ánh xạ về giao diện. |

**Kiểm tra phía giao diện không phải cơ chế bảo mật.** Người dùng hoặc phần mềm khác có thể gửi yêu cầu trực tiếp đến API, bỏ qua trình duyệt. Máy chủ vẫn phải kiểm tra quy tắc nghiệp vụ và quyền truy cập.

### 4.2. Đừng báo lỗi quá sớm

Giả sử người dùng đang gõ email `an@example.com`. Khi họ mới nhập `an@`, việc hiện thông báo đỏ “Email không hợp lệ!” có thể gây nhiễu. Một chính sách dễ chịu hơn:

- Hướng dẫn ngắn về định dạng ngay từ đầu, nếu cần.
- Kiểm tra khi rời trường hoặc khi gửi lần đầu.
- Sau khi trường đã được báo lỗi, cập nhật phản hồi khi người dùng sửa, theo nhịp phù hợp.
- Tránh thay đổi dữ liệu người dùng một cách âm thầm nếu việc tự sửa có thể làm đổi ý nghĩa.

Điều này khác với kiểm tra ở cấp hệ thống: máy chủ vẫn thực hiện xác thực đầy đủ khi gửi.

### 4.3. Phân biệt quy tắc kiểm tra và nguyên nhân thất bại

Ví dụ trường số lượng vé:

- **Sai định dạng:** nhập “hai” khi trường yêu cầu số nguyên.
- **Ngoài giới hạn:** nhập 0 khi quy tắc cho phép từ 1 đến 6.
- **Không còn chỗ:** nhập 4 vé đúng định dạng nhưng hiện chỉ còn 2.
- **Dịch vụ chưa phản hồi:** chưa xác định được số vé còn lại.

Bốn tình huống cần bốn thông báo khác nhau và cách phục hồi khác nhau. Không nên gộp tất cả thành “Giá trị không hợp lệ”.

## 5. Thông báo lỗi có ích cần chứa gì?

Một thông báo tốt giúp người dùng trả lời được ba câu hỏi:

1. **Điều gì xảy ra?**
2. **Điều đó ảnh hưởng đến công việc của tôi thế nào?**
3. **Tôi có thể làm gì tiếp theo?**

Công thức viết ngắn gọn:

> **Vấn đề cụ thể + phạm vi ảnh hưởng + hành động tiếp theo (khi có).**

Không phải lỗi nào cũng cần đoạn văn dài. Lỗi ở một trường có thể chỉ cần “Ngày kết thúc phải sau ngày bắt đầu”. Một lỗi thanh toán không rõ kết quả lại cần giải thích kỹ để tránh người dùng chuyển tiền hai lần.

### 5.1. So sánh thông báo mơ hồ và thông báo có thể hành động

| Thông báo kém hữu ích | Thông báo cải thiện | Vì sao tốt hơn |
|---|---|---|
| “Có lỗi xảy ra.” | “Chưa lưu được bản nháp. Nội dung bạn nhập vẫn ở đây. Hãy thử lưu lại.” | Nêu trạng thái dữ liệu và bước tiếp theo. |
| “Invalid input.” | “Số lượng phải từ 1 đến 6.” | Chỉ rõ quy tắc bằng ngôn ngữ quen thuộc. |
| “Error 409.” | “Tài liệu đã được chỉnh sửa ở nơi khác. Xem thay đổi mới trước khi lưu.” | Dịch mã kỹ thuật thành vấn đề thực tế. |
| “Đăng nhập thất bại.” | “Email hoặc mật khẩu chưa đúng. Kiểm tra và thử lại hoặc đặt lại mật khẩu.” | Hỗ trợ sửa mà không tiết lộ tài khoản có tồn tại hay không. |
| “Upload failed.” | “Không tải lên được tệp vì vượt giới hạn 10 MB. Chọn tệp nhỏ hơn.” | Cung cấp lý do và cách khắc phục cụ thể nếu đã xác định được. |
| “Timeout.” | “Chưa xác nhận được trạng thái đơn hàng. Kiểm tra lịch sử đơn trước khi đặt lại.” | Tránh gợi ý hành động có thể gây trùng giao dịch. |

Chỉ khẳng định nguyên nhân khi hệ thống **có bằng chứng đáng tin cậy**. Nếu mạng mất trong lúc thanh toán, giao diện không nên tuyên bố “Thanh toán thất bại” nếu chưa biết máy chủ có xử lý thành công hay không.

### 5.2. Chỉ đúng vị trí và giữ đúng ngữ cảnh

Nếu lỗi thuộc về một trường, đặt thông báo gần trường đó. Nếu nhiều trường cùng lỗi, có thể thêm **bản tổng hợp lỗi** ở đầu biểu mẫu; mỗi mục dẫn tới trường tương ứng và cũng giữ lỗi ở ngay trường.

Nếu lỗi liên quan toàn bộ tác vụ, như không thể lưu vì dịch vụ tạm ngừng, thông báo có thể xuất hiện ở vùng trạng thái của tác vụ hoặc vùng thông báo toàn trang. Không nên đặt lỗi máy chủ “lạc chỗ” dưới một trường email vô can.

Người dùng nên nhìn thấy:

- Dữ liệu nào họ đã nhập vẫn còn.
- Trường hoặc bước nào cần sửa.
- Phần nào đã lưu thành công và phần nào chưa.
- Nút hành động thích hợp: “Sửa”, “Thử lại”, “Xem bản mới”, “Khôi phục bản nháp”...

### 5.3. Giọng điệu và ngôn ngữ

Thông báo nên:

- Trung tính, lịch sự, trực tiếp; tránh “Bạn đã làm sai” hoặc câu gây đổ lỗi.
- Dùng từ người dùng hiểu, không đòi biết stack trace hay HTTP status.
- Hạn chế mã nội bộ trong phần nội dung chính; mã tham chiếu có thể đặt ở phần hỗ trợ.
- Sử dụng cách viết số, ngày và đơn vị quen thuộc với ngôn ngữ giao diện.
- Phân biệt chắc chắn, khả năng và chưa xác định được; không hứa rằng dữ liệu đã lưu nếu chưa có xác nhận.

Ví dụ, thay “Bạn nhập sai số thẻ”, viết “Kiểm tra lại số thẻ và thử lại” nếu biết lỗi liên quan định dạng; không tự chỉ rõ số thẻ sai khi nhà cung cấp thanh toán chỉ trả một lỗi chung.

## 6. Thiết kế thông báo lỗi trong biểu mẫu

Xét biểu mẫu tạo tài khoản có các trường họ tên, email và mật khẩu.

### 6.1. Trạng thái cần hiển thị

Một trường có thể có các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> ChuaNhap
    ChuaNhap --> DangNhap: Bắt đầu nhập
    DangNhap --> HopLe: Hoàn tất kiểm tra
    DangNhap --> CanSua: Kiểm tra phát hiện vấn đề
    CanSua --> DangNhap: Người dùng chỉnh sửa
    HopLe --> DangNhap: Người dùng chỉnh sửa
    HopLe --> DangGui: Gửi biểu mẫu
    DangGui --> ThanhCong: Máy chủ xác nhận
    DangGui --> CanSua: Máy chủ trả lỗi thuộc trường
    DangGui --> LoiHeThong: Lỗi tác vụ / chưa xác định
    LoiHeThong --> DangGui: Thử lại an toàn
~~~

Sơ đồ mô tả một luồng mẫu, không bắt buộc giao diện phải hiển thị đủ mọi trạng thái theo cùng cách. Một form có nhiều trường còn cần trạng thái tổng thể riêng với trạng thái từng trường.

### 6.2. Ví dụ HTML cho một trường có lỗi

~~~html
<form>
  <div>
    <label for="email">Địa chỉ email</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      aria-invalid="true"
      aria-describedby="email-hint email-error"
      value="abc@"
    >
    <p id="email-hint">Ví dụ: ten@example.com</p>
    <p id="email-error">Kiểm tra lại địa chỉ email, ví dụ ten@example.com.</p>
  </div>

  <button type="submit">Tạo tài khoản</button>
</form>
~~~

Đây là mã **minh họa một trạng thái lỗi tĩnh**, chưa phải biểu mẫu hoạt động đầy đủ. Trong ứng dụng thực tế:

- `aria-invalid` nên phản ánh trạng thái kiểm tra hiện tại thay vì luôn đặt `true`.
- `aria-describedby` liên kết thông tin trợ giúp và thông báo lỗi với trường.
- Trường cần có nhãn thực sự; màu đỏ hoặc biểu tượng cảnh báo không phải tín hiệu duy nhất.
- Sau khi submit có lỗi, giao diện cần đưa sự chú ý tới phần tổng hợp lỗi hoặc trường đầu tiên theo một cách có thể dự đoán được, tránh tự ý thay đổi tiêu điểm quá nhiều lần.
- Khi lỗi xuất hiện động, cần thiết kế thông báo để người dùng công nghệ hỗ trợ nhận biết; chỉ thêm ARIA không đảm bảo mọi trình đọc màn hình đều thông báo như mong muốn.
- Giá trị đã nhập nên được giữ lại để sửa. Với dữ liệu nhạy cảm như mật khẩu, cân nhắc riêng chính sách giữ lại, tự động điền và bảo mật.

### 6.3. Đối với nhiều lỗi cùng lúc

Nếu biểu mẫu có 15 trường, người dùng cần thấy tổng quan thay vì chỉ một câu “Có 3 lỗi”. Ví dụ:

~~~text
Chưa gửi được hồ sơ. Hãy kiểm tra 3 mục:
- Ngày sinh: nhập ngày hợp lệ theo định dạng được hướng dẫn.
- Số điện thoại: thiếu 1 chữ số.
- Tệp đính kèm: chỉ hỗ trợ PDF hoặc PNG, tối đa 10 MB.
Các mục khác bạn đã nhập vẫn được giữ lại.
~~~

Mục đích không phải gom mọi thứ thành một banner dài. Bản tóm tắt giúp điều hướng; thông báo ở từng trường vẫn giúp sửa đúng chỗ.

Một tình huống thường bị bỏ qua: phía giao diện kiểm tra thành công nhưng phía máy chủ báo lỗi. Phải đưa lỗi máy chủ về đúng trường nếu có thể, đồng thời giữ mọi giá trị đã nhập ở những trường khác.

## 7. Hỗ trợ phục hồi: giúp người dùng tiếp tục công việc

**Recovery** là đưa người dùng từ trạng thái gặp vấn đề trở về trạng thái có thể đạt mục tiêu. Có những kiểu phục hồi khác nhau.

| Tình huống | Hướng phục hồi thích hợp | Điểm cần bảo đảm |
|---|---|---|
| Sai một trường biểu mẫu | Sửa trực tiếp tại trường | Giữ dữ liệu ở các trường khác. |
| Lỡ xóa một ghi chú | **Hoàn tác (Undo)** nếu có thể | Nêu rõ phạm vi và thời hạn hoàn tác. |
| Mất mạng khi lưu bản nháp | Lưu cục bộ tạm, đồng bộ lại hoặc đưa lựa chọn thử lại | Không báo “đã lưu lên máy chủ” khi chưa được xác nhận. |
| Phiên đăng nhập hết hạn | Cho đăng nhập lại, sau đó tiếp tục tác vụ nếu an toàn | Tránh làm mất nội dung soạn trước đó; giữ an toàn thông tin nhạy cảm. |
| Một tệp tải lên thất bại | Thử lại đúng tệp hoặc chọn lại tệp | Hiển thị tệp nào thành công, tệp nào lỗi. |
| Hai người cùng sửa tài liệu | Xem bản mới, hợp nhất hoặc chọn phiên bản | Không âm thầm ghi đè công việc của người khác. |
| Giao dịch thanh toán chưa rõ kết quả | Tra cứu trạng thái giao dịch trước khi tạo yêu cầu khác | Tránh thu phí hoặc tạo đơn trùng. |

### 7.1. Undo và xác nhận: chọn theo khả năng đảo ngược

**Undo** thường phù hợp với hành động dễ đảo ngược, ví dụ chuyển ghi chú sang thùng rác. Giao diện có thể hiển thị “Đã chuyển 1 ghi chú vào thùng rác. Hoàn tác” và giữ hành động hoàn tác trong một khoảng đủ dùng.

**Confirmation** hữu ích khi hậu quả nghiêm trọng hoặc khó đảo ngược, ví dụ xóa vĩnh viễn dữ liệu, xuất bản nội dung cho toàn bộ tổ chức, hoặc chuyển tiền. Hộp thoại nên:

- Nêu **đối tượng** và **hậu quả cụ thể**.
- Dùng nút hành động rõ nghĩa như “Xóa vĩnh viễn”, không phải “OK”.
- Đưa lựa chọn an toàn dễ tìm, ví dụ “Giữ lại”.
- Không dùng kiểu cảnh báo lặp lại liên tục cho thao tác thường ngày, vì người dùng dễ hình thành thói quen bấm xác nhận mà không đọc.

Một hộp thoại xác nhận không thay thế biện pháp kỹ thuật: nếu hai yêu cầu gửi đồng thời vẫn tạo hai giao dịch, giao diện có hỏi xác nhận cũng không ngăn được lỗi ở tầng xử lý.

### 7.2. Giữ tiến trình công việc

Phục hồi thường tốt hơn khi hệ thống đã chuẩn bị trước:

- **Autosave:** lưu bản nháp định kỳ hoặc khi có thay đổi có ý nghĩa; phân biệt “Đang lưu”, “Đã lưu lúc ...”, “Lưu chưa thành công”.
- **Bản nháp và lịch sử phiên bản:** giúp quay lại nội dung đã lưu khi chỉnh sửa sai.
- **Nhớ bước đang làm:** khi phiên đăng nhập hết hạn, cố gắng trở về đúng trang và bước, miễn là an toàn.
- **Lưu bộ lọc và trạng thái điều hướng:** người dùng không phải thực hiện lại hàng loạt thao tác để trở về vị trí cũ.
- **Tải lên có thể tiếp tục:** nếu hạ tầng hỗ trợ, không buộc tải lại tệp lớn từ đầu; nếu không hỗ trợ, thông báo rõ phải tải lại.
- **Liên hệ hỗ trợ:** cung cấp mã tham chiếu, thời điểm, bước bị lỗi mà không buộc người dùng tự thu thập log kỹ thuật.

Việc lưu bản nháp cũng cần xác định ai được truy cập, lưu ở đâu, lưu bao lâu và khi nào phải xóa; không nên tự lưu lâu dài thông tin nhạy cảm mà người dùng không biết.

## 8. Sự cố mạng: vì sao “Thử lại” không phải lúc nào cũng an toàn?

Một ví dụ quan trọng kết nối HCI với mạng và cơ sở dữ liệu:

1. Người dùng bấm “Thanh toán”.
2. Trình duyệt gửi yêu cầu tới máy chủ.
3. Máy chủ xử lý thành công và lưu giao dịch.
4. Kết nối bị ngắt trước khi phản hồi tới trình duyệt.

Trình duyệt chỉ biết **không nhận được phản hồi**. Nó không biết yêu cầu **chưa tới**, **đã tới nhưng thất bại**, hay **đã xử lý thành công**.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Giao diện
    participant S as Máy chủ
    U->>C: Bấm Thanh toán
    C->>S: Yêu cầu thanh toán (mã tác vụ K)
    S->>S: Ghi nhận giao dịch thành công
    S--xC: Phản hồi bị mất
    C-->>U: Chưa xác nhận được kết quả
    C->>S: Tra cứu trạng thái tác vụ K
    S-->>C: Đã hoàn tất
    C-->>U: Hiển thị xác nhận đã thanh toán
~~~

### 8.1. Tính lặp lại an toàn (idempotency)

Trong thiết kế API, một thao tác **idempotent** cho phép gửi lại cùng yêu cầu mà không tạo thêm tác dụng ngoài ý muốn sau lần đầu đã áp dụng. Đối với tạo giao dịch hoặc đơn hàng, có thể dùng **idempotency key** do phía gọi gửi kèm; máy chủ lưu và nhận diện các lần yêu cầu trùng khóa theo phạm vi và thời hạn được thiết kế.

Ví dụ giả lập:

~~~text
POST /payments
Idempotency-Key: checkout-7f2d

{ "orderId": "ORDER-42", "amount": 150000 }
~~~

Một lần gửi lại với cùng khóa và cùng nội dung cần được máy chủ xử lý theo hợp đồng API để không thu tiền hai lần. **Chỉ vô hiệu hóa nút trên giao diện không đảm bảo idempotency**: người dùng có thể tải lại trang, mở tab khác hoặc mạng tự gửi lại.

Cần lưu ý:

- Thiết kế server phải xác định phạm vi khóa, lưu kết quả, kiểm tra nội dung yêu cầu và xử lý yêu cầu đồng thời.
- Không dùng lại khóa cũ cho một giao dịch mới khác.
- Khi chưa biết kết quả, giao diện nên tra cứu trạng thái bằng mã tác vụ hoặc tham chiếu giao dịch trước khi gợi ý thử tạo giao dịch mới.
- Giao diện chỉ thông báo “đã thanh toán” khi có bằng chứng từ nguồn có thẩm quyền.

### 8.2. Phân biệt retry, resume và recreate

**Retry** là thử lại cùng thao tác theo quy tắc an toàn. **Resume** là tiếp tục phần chưa hoàn tất, ví dụ tải tệp theo từng khối. **Recreate** là tạo một tác vụ mới, có thể phát sinh tác dụng khác.

Nút “Thử lại” mơ hồ giữa ba ý nghĩa này. Với thao tác nhạy cảm, nhãn và hành vi phải nói rõ sẽ “Kiểm tra lại trạng thái” hay “Gửi lại yêu cầu”.

## 9. Trạng thái hệ thống và mã lỗi: thiết kế từ bên trong ra ngoài

Thông báo lỗi thân thiện cần dựa trên trạng thái chính xác ở tầng kỹ thuật. Một ứng dụng đặt đơn có thể mô tả trạng thái như sau:

~~~text
DRAFT -> SUBMITTING -> CONFIRMED
                  -> REJECTED_VALIDATION
                  -> REJECTED_BUSINESS_RULE
                  -> UNKNOWN_RESULT
                  -> FAILED_RETRYABLE
~~~

Trong đó:

- **DRAFT:** dữ liệu còn là bản nháp, chưa gửi.
- **SUBMITTING:** đã bắt đầu gửi, đang chờ kết quả.
- **CONFIRMED:** nguồn có thẩm quyền xác nhận hoàn tất.
- **REJECTED_VALIDATION:** dữ liệu chưa hợp lệ, người dùng có thể sửa.
- **REJECTED_BUSINESS_RULE:** dữ liệu hợp định dạng nhưng vi phạm quy tắc, ví dụ không đủ hàng.
- **UNKNOWN_RESULT:** chưa xác định yêu cầu đã được áp dụng hay chưa; cần đối soát.
- **FAILED_RETRYABLE:** hệ thống biết thao tác chưa hoàn tất và có cơ chế thử lại an toàn.

Đây là **một mô hình minh họa**; ứng dụng thật cần định nghĩa chuyển trạng thái, mã phản hồi và thứ tự xử lý chính xác. Không nên suy ra `UNKNOWN_RESULT` chỉ từ mọi lỗi mạng nếu quy trình có cơ chế chứng minh kết quả.

### 9.1. Hợp đồng lỗi giữa API và giao diện

Máy chủ có thể trả lỗi có cấu trúc để giao diện định vị và diễn giải:

~~~json
{
  "code": "QUANTITY_EXCEEDS_AVAILABLE",
  "field": "quantity",
  "params": {
    "available": 2
  },
  "requestId": "req-abc123"
}
~~~

Giao diện tiếng Việt có thể dùng mã lỗi và tham số để hiển thị:

> “Hiện chỉ còn 2 sản phẩm. Giảm số lượng rồi thử lại.”

Các nguyên tắc thực hiện:

- **Mã lỗi ổn định:** tách ý nghĩa máy đọc được khỏi câu chữ dùng để hiển thị.
- **Tham số có kiểm soát:** chỉ cung cấp dữ liệu an toàn để người dùng xem; không để lộ chi tiết SQL, đường dẫn nội bộ hay dữ liệu của tài khoản khác.
- **Lỗi có vị trí:** nếu thuộc một trường, máy chủ nên chỉ rõ tên trường hoặc đường dẫn dữ liệu tương ứng.
- **Request ID:** giúp đội hỗ trợ tra cứu log; không dùng làm bằng chứng rằng giao dịch đã thành công.
- **Không xem HTTP status là đủ:** `400`, `409` hay `500` có ý nghĩa kỹ thuật nhưng người dùng cần câu giải thích theo hành động.

Các định dạng lỗi cụ thể tùy API. Tên trường và mã trong ví dụ chỉ dùng để minh họa, không phải một chuẩn bắt buộc.

### 9.2. Những bảo đảm kỹ thuật giúp phục hồi thật sự

| Mong muốn của người dùng | Cơ chế kỹ thuật có thể cần |
|---|---|
| “Tôi không muốn mất nội dung vừa soạn.” | Bản nháp, autosave, lưu bền vững và khôi phục. |
| “Tôi không muốn thanh toán hai lần.” | Idempotency key, giao dịch và đối soát trạng thái. |
| “Tôi không muốn ghi đè nội dung đồng nghiệp.” | Versioning, kiểm tra phiên bản, optimistic concurrency control. |
| “Tôi muốn biết yêu cầu đã xong chưa.” | Trạng thái tác vụ có thể tra cứu, mã tham chiếu và phản hồi chính xác. |
| “Tôi muốn hoàn tác khi xóa nhầm.” | Soft delete, lịch sử sửa đổi hoặc thao tác đảo ngược được. |
| “Tôi không muốn người khác xem thông tin riêng.” | Kiểm tra quyền phía máy chủ, giới hạn dữ liệu lỗi và chính sách lưu tạm. |

**Thiết kế giao diện và thiết kế hệ thống phải phối hợp.** Một nút “Hoàn tác” không có ý nghĩa nếu dữ liệu đã bị xóa không thể khôi phục; một dòng “Đã lưu” là sai nếu kết quả chỉ còn nằm trong bộ nhớ trình duyệt.

## 10. Xung đột khi nhiều người cùng chỉnh sửa

Giả sử hai người mở cùng hồ sơ ở phiên bản 5:

1. Người A đổi số điện thoại và lưu, tạo phiên bản 6.
2. Người B vẫn nhìn bản 5 và đổi địa chỉ.
3. Nếu B ghi toàn bộ hồ sơ bằng dữ liệu cũ, số điện thoại A vừa sửa có thể bị ghi đè.

Đây là **lost update**. Giao diện cần tránh đưa người dùng vào tình huống không nhận ra công việc của người khác bị mất.

Một cách xử lý thường gặp là cập nhật có điều kiện theo phiên bản:

~~~text
B gửi yêu cầu:
  update profile
  expected_version = 5

Máy chủ phát hiện phiên bản hiện tại = 6
  => Từ chối ghi đè; trả CONFLICT

Giao diện:
  "Hồ sơ đã được cập nhật ở nơi khác.
   Xem phiên bản mới và giữ lại những thay đổi bạn vừa nhập."
~~~

Nếu các thay đổi không chồng lấn, hệ thống có thể đề xuất hợp nhất có kiểm soát. Nếu cùng sửa một trường, cần người dùng chọn giá trị phù hợp. Với nội dung phức tạp, có thể hiển thị bản so sánh hai phiên bản; không tự động chấp nhận ghi đè khi chưa có quy tắc rõ.

Khóa phiên bản, ETag/If-Match hoặc kiểm tra điều kiện trong giao dịch có thể hỗ trợ nguyên tắc này. Giao diện phải **giữ bản thay đổi của B** trong khi giúp giải quyết xung đột, nếu không thông báo “có xung đột” chỉ tạo thêm mất mát.

## 11. Ưu tiên và cách trình bày lỗi

Không phải mọi vấn đề đều cần hộp thoại toàn màn hình. Chọn mức hiển thị theo **ảnh hưởng đến tác vụ** và **mức hành động cần thiết**.

| Loại vấn đề | Vị trí/phản hồi thường phù hợp | Ví dụ |
|---|---|---|
| Hướng dẫn trước lỗi | Dòng hướng dẫn ngay cạnh điều khiển | “Tối đa 10 MB, PDF hoặc PNG.” |
| Lỗi một trường có thể sửa | Thông báo ngay cạnh trường, kèm trạng thái | “Ngày kết thúc phải sau ngày bắt đầu.” |
| Nhiều lỗi khi gửi | Tóm tắt đầu biểu mẫu + lỗi từng trường | “Còn 3 mục cần kiểm tra.” |
| Thao tác phụ thất bại | Thông báo gần tính năng liên quan, cho thử lại | “Không tải được ảnh xem trước.” |
| Toàn bộ tác vụ bị chặn | Thông báo rõ trong luồng chính, kèm hành động phục hồi | “Chưa lưu được tài liệu.” |
| Thao tác có hậu quả khó đảo ngược | Xác nhận có chủ đích trước khi thực hiện | “Xóa vĩnh viễn 15 tệp?” |
| Kết quả giao dịch chưa xác định | Trạng thái riêng và tra cứu kết quả | “Đang kiểm tra trạng thái thanh toán.” |

Không cần dùng màu đỏ cho mọi thông tin. Màu sắc, biểu tượng, chữ, vị trí và tiêu đề cần phối hợp để phân biệt mức độ, nhưng **không dựa duy nhất vào màu**. Một trạng thái “Đang kiểm tra” có thể là thông tin trung tính, không nên tô màu như thất bại chắc chắn.

Tránh thông báo tự biến mất quá nhanh đối với lỗi cần đọc hoặc thao tác. Nếu dùng toast cho thành công thông thường, lỗi quan trọng vẫn cần vị trí ổn định để người dùng quay lại xem.

## 12. Khả năng tiếp cận khi xảy ra lỗi

Người dùng có thể thao tác bằng bàn phím, trình đọc màn hình, phóng to, điều khiển giọng nói hoặc thiết bị cảm ứng. Một luồng báo lỗi chỉ hoạt động tốt với chuột và màn hình lớn là chưa đủ.

### 12.1. Những nguyên tắc cần kiểm tra

- **Nhãn và chỉ dẫn:** mọi trường quan trọng có nhãn chương trình nhận diện được; chỉ dẫn không ẩn trong placeholder.
- **Liên kết lỗi:** thông báo được gắn với trường tương ứng để công nghệ hỗ trợ có thể truy xuất.
- **Thông báo động:** khi lỗi được bổ sung sau submit hoặc khi xử lý xong, người dùng công nghệ hỗ trợ có cách nhận biết phù hợp.
- **Tiêu điểm (focus):** sau khi gửi biểu mẫu lỗi, hướng tiêu điểm đến nơi có ích; không tạo vòng lặp hoặc di chuyển tiêu điểm bất ngờ khi người dùng còn đang gõ.
- **Bàn phím:** có thể tới lỗi và điều khiển phục hồi mà không bắt buộc dùng chuột.
- **Màu sắc và độ tương phản:** vẫn hiểu lỗi khi không phân biệt được màu đỏ/xanh; văn bản đủ dễ đọc.
- **Thời gian:** không buộc người dùng đọc và sửa quá gấp; khi hết phiên, cần cân nhắc cảnh báo và cách giữ công việc theo chính sách bảo mật.
- **Ngôn ngữ:** dùng câu ngắn, từ quen thuộc, nhất quán; không dùng riêng biểu tượng mà thiếu văn bản.

**ARIA không thay thế HTML ngữ nghĩa.** Nên ưu tiên `label`, loại điều khiển đúng và cấu trúc trang hợp lý trước khi thêm các thuộc tính hỗ trợ. Sau đó cần thử với bàn phím và công nghệ hỗ trợ thực tế, vì chỉ nhìn DOM hoặc kiểm tra tự động không đủ đánh giá trải nghiệm.

### 12.2. Ví dụ về tiêu điểm và lỗi

Khi người dùng bấm “Gửi” và có ba lỗi, một mẫu thiết kế có thể là:

1. Hiển thị phần tóm tắt với tiêu đề “Chưa gửi được hồ sơ”.
2. Đưa tiêu điểm đến tiêu đề hoặc vùng tóm tắt theo cách được kiểm thử với công nghệ hỗ trợ.
3. Cho phép đi tới từng lỗi, sửa và gửi lại mà không mất dữ liệu.
4. Tránh vừa di chuyển tiêu điểm vừa mở hộp thoại mới nếu không cần thiết.

Không có một quy tắc “luôn focus ô đầu tiên” phù hợp mọi luồng. Điều cần đo là người dùng **nhận ra lỗi, biết nơi sửa và không bị mất vị trí**.

## 13. Tình huống thực tế: thiết kế luồng nộp hồ sơ trực tuyến

Giả sử một cổng học tập có quy trình nộp hồ sơ gồm: thông tin cá nhân, chọn khóa học, tải tệp và xác nhận gửi.

### 13.1. Phiên bản kém

- Trường ngày sinh chỉ dùng placeholder “DD/MM/YYYY”.
- Nút “Tiếp tục” bị vô hiệu hóa mà không có giải thích.
- Người dùng tải tệp lớn; màn hình chỉ hiện spinner.
- Hết phiên đăng nhập, toàn bộ biểu mẫu bị xóa.
- Sau khi bấm “Gửi”, hiển thị “Error 500”.
- Người dùng bấm “Gửi” lần nữa vì không biết hồ sơ trước đã tạo hay chưa.

Các lỗi này thuộc nhiều giai đoạn: hướng dẫn kém, thiếu phản hồi, không có bảo toàn dữ liệu, thông báo mơ hồ và phục hồi không an toàn.

### 13.2. Phiên bản cải thiện

**Bước thông tin:** trường ngày sinh có nhãn, gợi ý định dạng và phản hồi sau khi nhập xong; dữ liệu không hợp lệ được chỉ rõ mà vẫn giữ các trường khác.

**Bước chọn khóa học:** chỉ hiển thị khóa còn nhận đăng ký khi đã tải xong dữ liệu; nếu dữ liệu chưa tải được, nói rõ “Chưa tải được danh sách khóa học” kèm nút “Thử tải lại”.

**Bước tải tệp:** hiển thị định dạng, giới hạn kích thước và tiến trình tải; chỉ đánh dấu “Tải lên thành công” khi máy chủ xác nhận; nếu một tệp lỗi thì giữ những tệp đã tải thành công.

**Trong khi soạn:** lưu bản nháp theo khả năng hệ thống; thể hiện “Đang lưu”, “Đã lưu” hoặc “Chưa lưu được”. Khi phiên hết hạn, hướng dẫn đăng nhập lại và khôi phục dữ liệu theo cơ chế an toàn.

**Trước khi gửi:** trang xem lại thông tin hiển thị nội dung, tệp, khóa đăng ký, chính sách liên quan và nút “Gửi hồ sơ”.

**Sau khi gửi:** sử dụng mã yêu cầu hoặc cơ chế xử lý trùng hợp lý. Khi có kết quả xác nhận, hiển thị mã hồ sơ. Nếu mạng mất, cho tra cứu trạng thái trước khi tạo yêu cầu khác.

### 13.3. Bảng kiểm thiết kế cho tình huống

| Bước | Lỗi dễ gặp | Ngăn ngừa | Khi vẫn có lỗi |
|---|---|---|---|
| Nhập ngày sinh | Sai định dạng hoặc ngày không tồn tại | Nhãn, gợi ý, kiểm tra giá trị | Nêu định dạng và trường cần sửa. |
| Chọn khóa | Chọn khóa đã đóng | Trạng thái tuyển sinh rõ ràng, cập nhật dữ liệu | Giải thích khóa đã đóng, gợi ý chọn lại. |
| Tải tệp | Tệp quá lớn, mất mạng | Nêu giới hạn, hiển thị tiến trình | Giữ tệp thành công, cho tải lại tệp lỗi. |
| Lưu nháp | Mất kết nối | Lưu định kỳ, trạng thái lưu | Giữ bản local nếu an toàn và báo chưa đồng bộ. |
| Gửi cuối | Nhấn trùng hoặc mất phản hồi | Trạng thái đang xử lý, mã thao tác | Tra cứu kết quả, tránh tạo hồ sơ trùng. |
| Sửa sau nộp | Không còn được phép sửa | Làm rõ mốc chốt hồ sơ trước gửi | Hướng dẫn quy trình yêu cầu chỉnh sửa nếu có. |

Bảng này thể hiện một nguyên tắc: **cách ngăn và xử lý lỗi phải phụ thuộc tác vụ cụ thể**, không áp dụng cùng một hộp thoại “Thử lại” cho mọi lỗi.

## 14. Kiểm thử thiết kế ngăn ngừa và phục hồi lỗi

Một giao diện trông rõ ràng với người xây dựng có thể vẫn gây khó khăn cho người mới. Kiểm thử nên bao gồm cả hành vi chức năng và trải nghiệm thực tế.

### 14.1. Những kịch bản quan trọng

1. **Thiếu dữ liệu bắt buộc:** nộp biểu mẫu với một trường trống; quan sát có biết trường nào và cách sửa không.
2. **Sai định dạng:** nhập ngày không tồn tại, số quá giới hạn, tệp sai loại; kiểm tra câu báo có chính xác không.
3. **Sửa nhiều lỗi:** người dùng sửa lỗi thứ nhất rồi thứ hai; dữ liệu ở trường khác phải còn nguyên.
4. **Bấm hành động nhiều lần:** nhấp nút gửi liên tiếp và/hoặc tải lại trang; xác nhận không sinh tác dụng trùng ngoài ý muốn.
5. **Mất mạng trước/sau khi máy chủ ghi:** thử cả hai tình huống để kiểm tra thông báo “chưa xác định” và cách phục hồi.
6. **Phiên đăng nhập hết hạn:** đang điền biểu mẫu hoặc tải tệp; kiểm tra khả năng quay lại làm tiếp.
7. **Hai người cùng sửa:** cố tình tạo xung đột phiên bản; bảo đảm không mất thay đổi âm thầm.
8. **Thao tác nhầm:** thử xóa nhầm và hoàn tác; kiểm tra thời hạn hoàn tác và thông báo.
9. **Bàn phím/công nghệ hỗ trợ:** điều hướng lỗi không dùng chuột; kiểm tra nhãn, tiêu điểm và thông báo động.
10. **Màn hình hẹp hoặc phóng to:** lỗi không che nút hành động, không làm mất khả năng cuộn hoặc định hướng.

Với kịch bản mạng, test cần điều khiển được thời điểm mất phản hồi. Chỉ giả lập “máy chủ luôn trả 500” không kiểm tra được trường hợp đã ghi thành công nhưng phản hồi bị mất.

### 14.2. Đo lường hiệu quả

Một vài chỉ số có ích:

| Chỉ số | Cách hiểu | Lưu ý |
|---|---|---|
| **Tỷ lệ hoàn thành tác vụ** | Phần người dùng đạt mục tiêu trong điều kiện thử nghiệm | Phải xác định “hoàn thành” theo kết quả thực, không chỉ bấm nút. |
| **Tỷ lệ lỗi theo bước** | Số lượt xảy ra vấn đề trên số lượt thực hiện bước | Nên phân loại theo nguyên nhân; tỷ lệ thấp không tự chứng minh giao diện dễ hiểu. |
| **Thời gian phục hồi** | Khoảng thời gian từ lúc phát hiện lỗi đến lúc tiếp tục hoặc hoàn thành | Có thể tăng do chính sách xác minh an toàn cần thiết. |
| **Tỷ lệ bỏ dở sau lỗi** | Phần người dùng dừng quy trình sau khi gặp sự cố | Phải xét lý do bỏ dở, không quy hoàn toàn cho UI. |
| **Tỷ lệ thử lại thành công** | Phần lần thử lại hợp lệ giúp hoàn tất | Không dùng để khuyến khích retry với thao tác có tác dụng trùng. |
| **Dữ liệu bị mất hoặc tác dụng trùng** | Sự cố mất nội dung, gửi trùng, thu phí trùng | Có thể ít gặp nhưng mức nghiêm trọng cao. |
| **Khả năng hiểu thông báo** | Người dùng giải thích đúng lỗi và bước tiếp theo | Có thể đánh giá bằng quan sát và phỏng vấn tác vụ. |

Ví dụ: trong 100 lần gửi biểu mẫu, có 20 lượt báo lỗi; 18 lượt sửa và hoàn thành, 2 lượt bỏ dở. Điều này gợi ý cần xem xét **vì sao 20 lỗi xảy ra** và **vì sao 2 người không phục hồi được**; không nên chỉ kết luận thông báo đạt tỷ lệ phục hồi 90% là đủ tốt.

Phân tích số liệu cần tôn trọng quyền riêng tư. Log có thể ghi **mã lỗi, bước tác vụ, thời điểm, phiên bản ứng dụng và mã tham chiếu** thay vì lưu toàn bộ giá trị người dùng đã nhập. Với lỗi liên quan mật khẩu, thông tin thanh toán hoặc nội dung cá nhân, tuyệt đối tránh ghi giá trị nhạy cảm vào log lỗi.

## 15. Những sai lầm thiết kế thường gặp

### “Chỉ cần thêm một hộp thoại cảnh báo”

Nếu người dùng phải xác nhận liên tục, họ có thể bấm theo thói quen. Với hành động đảo ngược được, Undo thường thuận tiện hơn; với hành động không thể đảo ngược, cần xác nhận có ý nghĩa và cơ chế kỹ thuật hạn chế hậu quả.

### “Có mã lỗi là đủ”

Mã `ERR_27` hữu ích cho hệ thống ghi log nhưng không chỉ ra người dùng cần làm gì. Nội dung chính nên nói bằng ngôn ngữ tác vụ, có thể kèm mã tham chiếu trong phần hỗ trợ.

### “Kiểm tra ở trình duyệt thì máy chủ không cần kiểm tra nữa”

Kiểm tra trình duyệt giúp phản hồi nhanh, nhưng không phải nguồn bảo đảm tính đúng đắn hoặc quyền truy cập. API phải kiểm tra đầy đủ, và giao diện phải xử lý phản hồi lỗi của API.

### “Thất bại thì xóa biểu mẫu để bắt đầu lại”

Điều này làm tăng mất mát công sức, nhất là với biểu mẫu dài. Phần lớn trường hợp cần giữ dữ liệu đã nhập, đưa người dùng về nơi cần sửa và bảo vệ thông tin nhạy cảm theo chính sách.

### “Mất kết nối là chắc chắn chưa xử lý”

Trong hệ thống phân tán, mất phản hồi không đồng nghĩa máy chủ chưa áp dụng yêu cầu. Những thao tác như thanh toán, tạo đơn hoặc gửi biểu mẫu phải có cơ chế truy vấn trạng thái và phòng tránh tác dụng trùng.

### “Thông báo lỗi chỉ là việc của người viết câu chữ”

Một giao diện không thể nói “Có thể hoàn tác” nếu dữ liệu không được giữ lại; không thể nói “Đã lưu” nếu chưa có xác nhận. Trải nghiệm lỗi phụ thuộc cả thiết kế, API, cơ sở dữ liệu và hạ tầng.

## 16. Bài tập vận dụng

**Bài 1 — Phân loại tình huống.** Một người biết cần lưu tài liệu nhưng bấm nhầm “Xóa”; một người tưởng “Xem trước” đồng nghĩa “Đã gửi”; một người bấm “Gửi” đúng nhưng máy chủ timeout. Hãy phân loại và đề xuất một cách hỗ trợ cho mỗi trường hợp.

**Gợi ý đáp án:** bấm nhầm là slip, nên tách nút và hỗ trợ Undo; hiểu sai là mistake, nên cải thiện nhãn/trạng thái; timeout là lỗi kỹ thuật, nên giữ dữ liệu và cung cấp cách kiểm tra hoặc thử lại an toàn.

**Bài 2 — Viết lại thông báo.** Thay “Something went wrong” trong tình huống biểu mẫu có 2 trường sai, máy chủ đã xác định rõ các trường ấy.

**Ví dụ đáp án:** “Chưa gửi được hồ sơ. Kiểm tra lại số điện thoại và ngày sinh được đánh dấu bên dưới; các thông tin khác vẫn được giữ lại.” Kèm thông báo cụ thể ngay mỗi trường.

**Bài 3 — Phân biệt phản hồi mạng.** Người dùng tạo đơn hàng, máy chủ đã lưu đơn nhưng phản hồi mất. Có thể hiển thị ngay “Đơn hàng thất bại, hãy đặt lại” không? Vì sao?

**Đáp án:** Không. Kết quả chưa biết từ phía trình duyệt; đặt lại có thể tạo đơn trùng. Cần tra cứu trạng thái bằng mã giao dịch/yêu cầu và sử dụng cơ chế chống gửi trùng.

**Bài 4 — Thiết kế luồng xóa.** Với một ghi chú có thể khôi phục từ thùng rác và một dữ liệu sẽ bị xóa vĩnh viễn, hãy chọn Undo hoặc Confirmation và giải thích.

**Gợi ý:** Với ghi chú có thùng rác, có thể cho xóa và Undo; với xóa vĩnh viễn, cần cảnh báo hậu quả và xác nhận rõ ràng, đồng thời cân nhắc quy trình sao lưu/phục hồi.

**Bài 5 — Phân tích xung đột.** Hai người sửa cùng hồ sơ từ phiên bản 5. Người A lưu phiên bản 6; người B gửi bản cũ. Hệ thống nên làm gì để tránh mất dữ liệu?

**Đáp án:** Kiểm tra phiên bản khi ghi, phát hiện xung đột, giữ thay đổi B, cho xem bản mới và hỗ trợ hợp nhất hoặc lựa chọn có kiểm soát.

**Bài 6 — Kiểm thử khả năng tiếp cận.** Khi bấm gửi, một biểu mẫu hiện lỗi bằng viền đỏ nhưng không có chữ. Người dùng chỉ dùng bàn phím và trình đọc màn hình gặp khó khăn gì?

**Đáp án:** Họ có thể không biết trường nào lỗi hoặc vì sao. Cần văn bản liên kết với trường, chỉ dẫn cụ thể, tiêu điểm và thông báo động phù hợp, đồng thời kiểm thử bằng công nghệ hỗ trợ.

## 17. Ghi nhớ

- **Ngăn ngừa lỗi** bắt đầu từ nhãn rõ nghĩa, trạng thái hiển thị, ràng buộc hợp lý, giá trị mặc định an toàn và khả năng nhận biết lựa chọn.
- **Thông báo lỗi hữu ích** mô tả vấn đề cụ thể, mức ảnh hưởng và hành động tiếp theo; không đổ lỗi hoặc khẳng định điều hệ thống chưa biết.
- **Phục hồi** cần giữ lại công sức, hỗ trợ sửa, Undo, khôi phục hoặc đối soát trạng thái; mỗi loại lỗi có đường xử lý khác nhau.
- **UI và backend cùng chịu trách nhiệm.** Xác thực dữ liệu ở máy chủ, chống yêu cầu trùng, kiểm tra phiên bản và lưu bản nháp tạo cơ sở kỹ thuật cho một trải nghiệm phục hồi đáng tin.
- **Khả năng tiếp cận là một phần của xử lý lỗi:** người dùng phải nhận ra, hiểu và sửa lỗi được qua nhiều phương thức tương tác.
- **Đo và kiểm thử theo mục tiêu thật:** bao nhiêu người hoàn thành sau lỗi, có mất dữ liệu hay tác dụng trùng không, và lỗi nào lặp lại có thể ngăn từ đầu.

### Thuật ngữ chính

| Thuật ngữ | Ý nghĩa |
|---|---|
| Slip | Thực hiện sai thao tác dù mục tiêu người dùng là đúng. |
| Mistake | Chọn kế hoạch hoặc hành động sai vì hiểu sai tình huống/hệ thống. |
| Constraint | Giới hạn lựa chọn để giảm hành động không hợp lệ. |
| Signifier | Dấu hiệu giúp nhận biết nơi và cách tương tác. |
| Validation | Kiểm tra dữ liệu đáp ứng quy tắc hợp lệ. |
| Inline error | Thông báo lỗi gần điều khiển hoặc trường liên quan. |
| Error summary | Phần tổng hợp lỗi, thường có liên kết đến các vị trí cần sửa. |
| Recovery | Đưa người dùng trở về trạng thái có thể tiếp tục và đạt mục tiêu. |
| Undo | Thao tác đảo ngược một thay đổi đã thực hiện nếu hệ thống hỗ trợ. |
| Autosave | Tự lưu tiến trình công việc, cần báo rõ trạng thái lưu. |
| Idempotency | Tính chất cho phép lặp yêu cầu theo hợp đồng mà không nhân tác dụng ngoài ý muốn. |
| Conflict / lost update | Xung đột cập nhật / việc thay đổi trước đó bị ghi đè không chủ ý. |
| Focus management | Cách giao diện điều hướng tiêu điểm bàn phím hoặc công nghệ hỗ trợ. |
| Error code / request ID | Mã phân loại lỗi / mã tham chiếu để tra cứu hỗ trợ kỹ thuật. |
