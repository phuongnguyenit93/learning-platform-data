# Thống nhất trách nhiệm giữa các hệ thống khi dữ liệu không khớp

Khi hai màn hình hiển thị hai trạng thái giao hàng khác nhau, câu “đồng bộ lại cho giống” chưa đủ để xử lý. Một bên có thể giữ sự kiện gốc, bên khác giữ trạng thái đã suy ra; dữ liệu có thể đến muộn, truyền lặp hoặc thiếu. Nếu không biết ai cung cấp sự kiện, ai xác định trạng thái và ai được hiệu chỉnh, thao tác đồng bộ có thể làm mất bằng chứng hoặc tạo thêm tác động nghiệp vụ.

BA giúp các bên thống nhất **nghĩa dữ liệu, nguồn có thẩm quyền trong từng phạm vi, trách nhiệm phát hiện và quyền xử lý chênh lệch**. Hệ thống thực hiện hành vi; con người hoặc nhóm chịu trách nhiệm cho quyết định, vận hành và kết quả của hành vi đó. Cần mô tả cả hai lớp.

Bài sử dụng kiến trúc, mã và dữ liệu giả lập. Phân công minh họa là phương án để thảo luận, không phải trách nhiệm, SLA hoặc chính sách đã tồn tại của một tổ chức.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt dữ liệu gốc, bản sao, dữ liệu dẫn xuất và trạng thái quan sát.
- Xác định chênh lệch theo cùng đối tượng, cùng nghĩa và thời điểm.
- Phân loại truyền lặp, đến muộn, thiếu, khác nội dung và sai ánh xạ.
- Thống nhất bên phát hiện, chẩn đoán, quyết định và thực hiện hiệu chỉnh.
- Viết hợp đồng trao đổi và hồ sơ xử lý có bằng chứng.
- Thiết kế đối soát sự kiện theo mã vận đơn + mã sự kiện trong tình huống giao hàng.
- Kiểm chứng lại kết quả mà không tự tạo nghiệp vụ mới hoặc xóa dấu vết cần thiết.

## 2. Dữ liệu không giống nhau chưa chắc là lỗi cùng loại

### 2.1. Xác định thứ đang so sánh

| Tình huống | Vì sao có thể khác | Cần hỏi |
|---|---|---|
| Một bên có bản tin, bên kia có trạng thái cuối | Hai loại thông tin khác nhau | Trạng thái được suy từ quy tắc nào? |
| Một bên cập nhật trước bên kia | Có quá trình lan truyền | Chênh lệch còn trong điều kiện dự kiến hay đã bất thường? |
| Cùng sự kiện xuất hiện nhiều lần | Truyền lặp | Có thêm sự kiện nghiệp vụ hay chỉ thêm lần gửi? |
| Bản tin đến khác thứ tự | Tiếp nhận không theo diễn biến nghiệp vụ | Căn cứ thứ tự nghiệp vụ là gì? |
| Không thấy sự kiện ở một nơi | Chưa nhận, chưa xử lý, lọc bỏ hoặc không xảy ra | Có nguồn đối chiếu nào xác minh được? |
| Cùng khóa nhưng nội dung khác | Xung đột hoặc phiên bản/correction chưa rõ | Hợp đồng cho phép đổi nội dung thế nào? |
| Cùng nhãn nhưng khác nghĩa | Ánh xạ hoặc định nghĩa khác | Có cùng miền và quy tắc không? |

Không nên dùng một thao tác “lấy bản mới nhất” cho mọi dòng. Mỗi loại cần bằng chứng và trách nhiệm khác nhau.

### 2.2. Cùng đối tượng, cùng nghĩa, cùng thời điểm

Trước khi kết luận lệch, cần xác định:

1. Hai bản ghi nói cùng đối tượng chưa?
2. Các trường có cùng nghĩa, đơn vị và phạm vi chưa?
3. Đang so dữ kiện nguồn hay giá trị dẫn xuất?
4. Thời điểm xảy ra, thời điểm nhận và thời điểm cập nhật có được phân biệt không?
5. Có cùng phiên bản quy tắc hoặc ánh xạ không?
6. Tập dữ liệu đối chiếu có cùng mốc chốt và điều kiện lọc không?

Ví dụ, “đã nhận sự kiện” và “đã cập nhật trạng thái hiển thị” không phải một kết quả. Cả hai có thể đúng ở hai bước khác nhau mà vẫn cần làm rõ độ trễ và việc hoàn tất.

### 2.3. Không mặc định mọi bản sao phải giống tức thời

Microsoft mô tả dữ liệu phân tán cần được xác định yêu cầu nhất quán, cách lan truyền cập nhật và đâu là nguồn dùng làm căn cứ. Đây là lựa chọn cần thiết kế theo phạm vi; không có một cách duy nhất cho mọi dữ liệu. [Microsoft — Data Considerations for Microservices](https://learn.microsoft.com/en-us/azure/architecture/microservices/design/data-considerations)

Bài không mặc định kiến trúc phải là microservices hay cho phép dữ liệu lệch vô thời hạn. Nếu một phạm vi chấp nhận cập nhật sau, cần xác nhận điều kiện quan sát, cách phát hiện bất thường và hành vi khi chưa chắc chắn. Không tự đặt thời hạn hoặc SLA.

## 3. Phân định nguồn theo dữ kiện và mục đích

### 3.1. Tránh câu “hệ thống A luôn đúng”

Một hệ thống có thể là nguồn quản lý đơn hàng, hệ thống khác cung cấp sự kiện vận chuyển, và một thành phần nội bộ quản lý kết luận trạng thái để phục vụ người dùng. Chúng không thay thế nhau trên mọi trường.

Cần thống nhất theo từng dữ kiện:

| Dữ kiện | Câu hỏi về nguồn |
|---|---|
| Định danh đơn hàng/vận đơn | Nơi nào tạo và quản lý; ánh xạ được xác nhận ở đâu? |
| Sự kiện nghiệp vụ | Bên nào phát sinh, xác nhận và có thể cung cấp lại? |
| Nội dung đã tiếp nhận | Bên nào giữ bằng chứng nhận, kể cả lần gửi lặp? |
| Trạng thái được tính | Bên nào quản lý quy tắc và kết quả suy ra? |
| Trạng thái hiển thị | Là bản sao/biểu diễn của nguồn nào, cập nhật thế nào? |
| Kết quả đối soát | Ai chịu trách nhiệm so sánh và lưu chênh lệch? |
| Quyết định hiệu chỉnh | Ai có thẩm quyền chọn cách xử lý trong phạm vi? |

Một nguồn có thể có lỗi. Thỏa thuận nguồn không có nghĩa chép mù quáng mọi giá trị. Khi nguồn mâu thuẫn hoặc không đủ bằng chứng, cần luồng xác minh và quyết định.

### 3.2. Nguồn lưu khác nguồn xác nhận

Kho sự kiện nội bộ chứng minh hệ thống đã nhận bản tin nào, chưa tự chứng minh mọi thông tin trong bản tin là sự thật nghiệp vụ. Bên phát sinh sự kiện có thể cần xác nhận nội dung, nhưng cũng không tự quyết định cách hệ thống nội bộ suy ra trạng thái nếu quy tắc đó thuộc phạm vi khác.

Cần giữ đường về nguồn và bằng chứng mà không gộp mọi quyền vào nơi lưu dữ liệu.

### 3.3. Nguồn đọc và quyền ghi

Một hệ thống đọc bản sao để báo cáo không tự được quyền sửa dữ liệu nguồn. Được truy vấn để chẩn đoán cũng khác được thực hiện hiệu chỉnh.

Quyền xử lý nên nêu rõ hành động, đối tượng, phạm vi và điều kiện. Không mặc định người quản trị kỹ thuật được thay quyết định nghiệp vụ hoặc một dịch vụ được ghi trực tiếp vào dữ liệu của dịch vụ khác.

Cách hiện thực có thể khác nhau; bài chỉ yêu cầu trách nhiệm và ranh giới được xác nhận.

## 4. Bốn lớp trách nhiệm khi có chênh lệch

### 4.1. Phát hiện, chẩn đoán, quyết định, thực hiện

| Lớp | Cần trả lời | Ví dụ minh họa |
|---|---|---|
| Phát hiện | Ai nhận biết và ghi chênh lệch? | Thành phần đối soát hoặc nhóm vận hành |
| Chẩn đoán | Ai thu bằng chứng và tìm điểm dữ liệu bắt đầu lệch? | Chủ tích hợp và bên cung cấp dữ kiện |
| Quyết định | Ai xác nhận dữ kiện/quy tắc và chọn biện pháp? | Chủ dữ liệu hoặc nghiệp vụ theo phạm vi |
| Thực hiện | Ai có quyền chạy lại, bổ sung hoặc hiệu chỉnh? | Thành phần/nhóm được giao thực hiện |
| Kiểm chứng | Ai đối chiếu sau xử lý và kết luận đủ căn cứ? | Bên đối soát và chủ kết quả liên quan |

Một bên có thể đảm nhiệm nhiều lớp nhưng cần ghi rõ. Không nên ghi chung “IT xử lý” nếu chưa biết họ sửa gì và ai xác nhận kết quả.

### 4.2. Trách nhiệm nhận vấn đề khác trách nhiệm gây lỗi

Một đầu mối có thể tiếp nhận và điều phối mà chưa biết lỗi ở đâu. Điều này giúp tránh chuyển qua lại chỉ vì mỗi nhóm thấy dữ liệu của mình “đã gửi thành công”.

Việc xác định nguyên nhân cần bằng chứng, không phải điều kiện trước khi có ai nhận theo dõi. Phân công tiếp nhận không tự kết luận bên đó phải chịu lỗi nghiệp vụ hay nghĩa vụ hợp đồng.

### 4.3. Một biện pháp phải có chủ kết quả

Nếu cần gửi lại sự kiện, phải biết ai yêu cầu, ai cung cấp, ai tiếp nhận và ai kiểm tra rằng không tạo tác động lặp. Nếu cần sửa ánh xạ, phải biết phiên bản nào và các bản ghi bị ảnh hưởng.

“Đã chạy lại” chưa phải “đã khớp”. Chủ kết quả phải có tiêu chí và bằng chứng, không chỉ một tác vụ kỹ thuật hoàn tất.

## 5. Ca chính: đối soát sự kiện API giao hàng

### 5.1. Dữ kiện đã cho

Tình huống giả lập xác định:

- Sự kiện có thể **đến sai thứ tự**.
- Có thể **gửi trùng**.
- Có thể **thất lạc**.
- Đối soát theo **mã vận đơn + mã sự kiện**.

Chưa có dữ kiện về danh sách trạng thái, quy tắc chuyển trạng thái, thứ tự nghiệp vụ, nguồn truy vấn lại, SLA, tần suất đối soát hoặc quyền hiệu chỉnh. Các phần đó phải được làm rõ khi thuộc phạm vi thực tế.

### 5.2. Ranh giới hệ thống giả lập

Để thảo luận trách nhiệm, bài dùng ba vai trò hệ thống:

- **Nguồn S:** phát hoặc cung cấp bằng chứng về sự kiện giao hàng.
- **Tiếp nhận I:** nhận bản tin, kiểm tra hợp đồng và ghi bằng chứng xử lý.
- **Theo dõi T:** sử dụng dữ kiện để tính/hiển thị kết quả cho công việc.
- **Đối soát R:** chức năng so sánh bằng chứng giữa các phạm vi.

R có thể nằm trong I, T hoặc một nơi khác. Đây là phân rã chức năng giả lập, không bắt buộc có bốn ứng dụng hay khẳng định một nhà vận chuyển thật cung cấp mọi khả năng.

### 5.3. Dữ kiện cần tách khi lưu và trao đổi

| Nội dung | Nghĩa cần thống nhất |
|---|---|
| Mã vận đơn | Nhận diện vận đơn trong phạm vi tích hợp |
| Mã sự kiện | Thành phần còn lại của khóa đối soát đã cho |
| Nội dung sự kiện | Dữ kiện nghiệp vụ được nguồn cung cấp |
| Thời điểm sự kiện | Chỉ có ý nghĩa khi nguồn và cách xác định được xác nhận |
| Thời điểm nhận | Khi I quan sát/tiếp nhận một lần truyền |
| Kết quả kiểm tra | Đạt hợp đồng, chưa đủ dữ kiện hoặc xung đột theo cách phân loại được chọn |
| Kết quả xử lý | Đã thực hiện bước nào, chưa thực hiện bước nào |
| Quy tắc/ánh xạ dùng | Phiên bản căn cứ để tính kết quả |
| Bằng chứng đối soát | Nguồn, phạm vi, mốc chốt và phát hiện |

Dữ kiện đã cho chỉ xác định cặp khóa. Nếu có nhiều nguồn hoặc phạm vi mã khác nhau, cần làm rõ tính duy nhất trong phạm vi tích hợp, không tự đổi khóa của bài hoặc giả định các mã không bao giờ va chạm.

### 5.4. Tập dữ liệu để đi thử

**Dữ liệu bổ sung giả lập:** tại mốc chốt C, nguồn đối chiếu trong bài được giả định đã được xác nhận là có ba sự kiện cho vận đơn VN-01. Bài không gán tên trạng thái hoặc thứ tự nghiệp vụ cho chúng.

| Tập nguồn tại C | Nội dung ký hiệu |
|---|---|
| VN-01 + E-A | P-A |
| VN-01 + E-B | P-B |
| VN-01 + E-C | P-C |

Các lần I nhận được:

| Thứ tự tiếp nhận | Mã vận đơn | Mã sự kiện | Nội dung | Quan sát |
|---:|---|---|---|---|
| 1 | VN-01 | E-B | P-B | Nhận trước E-A |
| 2 | VN-01 | E-A | P-A | Nhận sau E-B |
| 3 | VN-01 | E-B | P-B | Lặp cùng cặp khóa và nội dung |
| 4 | VN-02 | E-A | P-X | Mã sự kiện giống nhưng vận đơn khác |

Kết luận trong phạm vi dữ kiện:

- Có 4 lần tiếp nhận.
- Có 3 cặp khóa duy nhất trong toàn bộ tập nhận: VN-01/E-A, VN-01/E-B, VN-02/E-A.
- Với riêng VN-01, nhận được 2 cặp duy nhất trong khi tập nguồn đã xác nhận tại C có 3.
- VN-01/E-B bị truyền lặp, không phải sự kiện nghiệp vụ thứ hai chỉ vì có thêm một dòng nhận.
- VN-01/E-C thiếu **trong tập nhận đang đối chiếu** so với tập nguồn tại C.
- VN-02/E-A không được gộp với VN-01/E-A chỉ vì cùng mã sự kiện.
- Thứ tự nhận không đủ để kết luận E-A hay E-B là trạng thái nghiệp vụ mới nhất.

Tập nguồn trong ví dụ là giả định có bằng chứng để luyện đối soát. Trong dự án thật, nếu chưa có nguồn đủ tin cậy hoặc mốc tương đương, chỉ được ghi “chưa thấy trong tập nhận”, chưa thể khẳng định đã thất lạc hoặc nguồn chắc chắn có đủ.

### 5.5. Cùng khóa nhưng khác nội dung

Giả sử nhận thêm **VN-01/E-B với nội dung P-B2**, khác P-B. Đây là dữ kiện bổ sung giả lập.

Không nên tự bỏ qua như một lần lặp bình thường hoặc lấy bản nhận sau ghi đè bản trước. Cần làm rõ:

- Nguồn có cơ chế sửa sự kiện dưới cùng mã không?
- Nội dung khác là hiệu chỉnh hợp lệ, lỗi nguồn hay lỗi ánh xạ?
- Có phiên bản hoặc bằng chứng xác nhận nào không?
- Kết quả đã dùng P-B trước đó chịu ảnh hưởng thế nào?
- Ai quyết định và ai thực hiện cập nhật?

Bài chưa có quy tắc hiệu chỉnh sự kiện, nên kết luận phù hợp là **xung đột cùng khóa cần xác minh**. Nhãn P-B2 không tự chứng minh nó mới hơn về nghiệp vụ.

## 6. Thống nhất xử lý theo loại chênh lệch

| Loại | Bằng chứng cần tìm | Hướng xử lý để thống nhất | Điều không được tự suy |
|---|---|---|---|
| Trùng cùng khóa, cùng nội dung | Cặp khóa và dữ kiện tương đương theo hợp đồng | Nhận biết truyền lại, không tạo thêm tác động nghiệp vụ | Thêm dòng nhận là thêm sự kiện |
| Cùng khóa, khác nội dung | Bản tin gốc, ánh xạ, cơ chế hiệu chỉnh | Xác minh và quyết định dữ kiện/cách sửa | Bản nhận sau luôn thắng |
| Đến muộn/sai thứ tự | Các mốc và quy tắc thứ tự đã xác nhận | Giữ bằng chứng, áp logic trạng thái phù hợp | Thứ tự nhận là thứ tự nghiệp vụ |
| Thiếu so với nguồn xác nhận | Hai tập cùng phạm vi/mốc, trạng thái xử lý | Tìm nơi mất, yêu cầu cung cấp lại nếu có cơ chế | Không thấy nghĩa chưa xảy ra |
| Nhận được nhưng chưa xử lý | Bằng chứng tiếp nhận và tiến trình | Tìm điều kiện cản, xử lý lại đúng phạm vi | ACK kỹ thuật là hoàn tất nghiệp vụ |
| Sai ánh xạ | Dữ liệu gốc và quy tắc chuyển đổi | Sửa ánh xạ và đánh giá bản ghi chịu ảnh hưởng | Sửa hiển thị là sửa dữ kiện nguồn |
| Sai phạm vi/khóa | Định danh và quan hệ đối tượng | Làm rõ ánh xạ trước khi ghép | Mã sự kiện đơn lẻ là đủ |
| Trạng thái dẫn xuất lệch | Tập sự kiện, quy tắc/phiên bản, dữ liệu hiển thị | Tính lại/cập nhật theo quyết định phù hợp | Sự kiện gốc chắc chắn sai |

Các hướng trong bảng là việc cần thỏa thuận, chưa cho phép một hệ thống tự chạy lại hoặc sửa dữ liệu thật.

### 6.1. Nhận thành công khác xử lý thành công

Một phản hồi kỹ thuật có thể chỉ xác nhận đã nhận bản tin, đã kiểm tra cấu trúc hoặc đã hoàn tất một bước. Hợp đồng phải nói rõ nghĩa.

Nếu S ghi “đã gửi”, I ghi “đã nhận” và T chưa cập nhật, cần tìm điểm chuyển giữa các bước. Không yêu cầu S tự đổi trạng thái nghiệp vụ chỉ vì T chưa hiển thị.

Một bản ghi thành công cần gắn với hành động cụ thể và cặp khóa. Câu “API xanh” không đủ làm bằng chứng toàn chuỗi đã khớp.

### 6.2. Gửi lại cần kiểm soát tác động

AWS Builders' Library giải thích rằng mất phản hồi có thể khiến bên gọi không biết thao tác đã xảy ra hay chưa; gửi lại cần tránh tạo thêm tác động ngoài ý định. Vì vậy, nhận diện yêu cầu và ý nghĩa kết quả khi thử lại phải nằm trong hợp đồng, thay vì chỉ dựa vào việc “gửi thêm lần nữa”. [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

Với ca giao hàng, cặp mã đã cho giúp đối soát sự kiện. Thiết kế vẫn cần xác định cách bảo đảm một sự kiện không gây lặp tác động ở các bước tiêu thụ liên quan. Ghi một khóa vào kho chưa tự chứng minh mọi bước sau đã xử lý đúng.

Bài không đặt số lần thử, thời gian chờ hoặc cam kết xử lý đúng một lần ở mọi tình huống.

## 7. Ma trận trách nhiệm đề xuất để thảo luận

Bảng dưới là **phương án giả lập**, cần thay bằng nhóm và quyền thực tế.

| Hoạt động | S | I | T | Đầu mối đối soát/vận hành và chủ nghiệp vụ |
|---|---|---|---|---|
| Giải thích nghĩa sự kiện nguồn | Cung cấp căn cứ trong phạm vi nguồn | Đối chiếu hợp đồng | Làm rõ cách dùng | Xác nhận các câu hỏi nghiệp vụ liên quan |
| Chứng minh đã gửi/nhận | Bằng chứng gửi | Bằng chứng nhận/xử lý | Bằng chứng tiêu thụ | Điều phối ghép bằng chứng |
| Nhận diện lặp ở tiếp nhận | Hỗ trợ xác minh định danh | Thực hiện theo hợp đồng | Giữ kiểm soát tác động phía mình | Kiểm chứng kết quả toàn luồng |
| Phát hiện thiếu | Cung cấp nguồn đối chiếu nếu có | So tập nhận | So dữ kiện đã dùng | Quản lý phát hiện và giới hạn |
| Xác định trạng thái dẫn xuất | Không tự quyết định phần thuộc T | Cung cấp dữ kiện đúng nghĩa | Thực thi quy tắc được xác nhận | Chủ quy tắc xác nhận logic |
| Yêu cầu/cung cấp lại | Theo khả năng đã thống nhất | Nhận và xử lý lại có phạm vi | Kiểm tra tác động | Quyết định/điều phối theo quyền |
| Hiệu chỉnh dữ liệu | Chỉ phần được quyền | Chỉ phần được quyền | Chỉ phần được quyền | Xác nhận biện pháp và kết quả |
| Đóng vấn đề | Cung cấp bằng chứng | Cung cấp bằng chứng | Cung cấp bằng chứng | Bên được giao kết luận kiểm chứng |

Bảng không phân công một bên phải có API truy vấn lại nếu họ chưa có khả năng đó. Nếu một ô cần thông tin nhưng chưa có nguồn đáp ứng, đó là khoảng trống hợp đồng cần làm rõ.

### 7.1. Nếu dùng RACI

Có thể dùng RACI hoặc cách biểu diễn khác để phân vai. Cần định nghĩa rõ việc nào đang phân, ai thực hiện, ai chịu trách nhiệm quyết định kết quả, ai được tham vấn và ai cần được biết.

Không dùng “hệ thống T là A” để thay người hoặc nhóm chịu trách nhiệm thực tế. Hệ thống thực thi một hành vi; vẫn cần chủ kết quả và quyền quyết định khi ngoại lệ xảy ra.

Bảng RACI cũng không thay hợp đồng dữ liệu, quy tắc trạng thái hoặc bằng chứng kỹ thuật.

## 8. Hợp đồng phối hợp khi dữ liệu lệch

### 8.1. Hợp đồng không chỉ là danh sách trường API

Cần thống nhất ít nhất:

| Nội dung | Câu hỏi |
|---|---|
| Nghĩa dữ kiện | Mỗi trường và sự kiện biểu thị điều gì? |
| Định danh | Đối soát đúng đối tượng bằng khóa nào, trong phạm vi nào? |
| Nguồn | Bên nào xác nhận nội dung, bên nào giữ bằng chứng nhận? |
| Thứ tự/thời điểm | Phân biệt sự kiện xảy ra, gửi, nhận và xử lý thế nào? |
| Truyền lặp | Cùng khóa/cùng nội dung và cùng khóa/khác nội dung được phân loại ra sao? |
| Thiếu | So với nguồn nào để kết luận thiếu, mốc và phạm vi nào? |
| Kết quả phản hồi | Mỗi phản hồi xác nhận bước nào, chưa xác nhận bước nào? |
| Xử lý lại | Ai yêu cầu, ai thực hiện, kiểm soát tác động thế nào? |
| Hiệu chỉnh | Ai được quyết định và ghi vào đâu? |
| Theo dõi | Ai nhận vấn đề, ai cung cấp bằng chứng, ai kết luận? |
| Chuyển phiên bản | Quy tắc/ánh xạ mới ảnh hưởng dữ liệu đang mở và lịch sử thế nào? |
| Giới hạn | Khả năng nào chưa có hoặc chưa được chứng minh? |

Chưa có thời hạn hoặc khả năng nào thì ghi rõ. Không tự đưa “sau 5 phút coi thất lạc” hoặc “nguồn phải gửi lại vô hạn” vào hợp đồng minh họa.

### 8.2. Hợp đồng phải có cả trường hợp chưa kết luận được

Có thể gặp:

- Không đủ dữ kiện để ghép đúng đối tượng.
- Nguồn đối chiếu chưa xác nhận tính đầy đủ.
- Cùng khóa có nội dung khác mà chưa có quy tắc hiệu chỉnh.
- Không biết bước xử lý đã gây tác động hay chưa.
- Hai bên dùng hai phiên bản ánh xạ.
- Bản ghi nguồn và bản sao có mốc chốt khác nhau.

Trường hợp này cần được ghi là chưa xác định hoặc đang xác minh theo cách quản lý của nhóm. Không tự gán về một trạng thái nghiệp vụ chắc chắn để báo cáo “không còn lỗi”.

### 8.3. Bằng chứng nên đủ để lần theo

Tùy phạm vi, có thể cần:

- Cặp định danh nghiệp vụ.
- Dấu nhận diện lần truyền hoặc lần xử lý nếu có.
- Nội dung nguồn và kết quả ánh xạ cần thiết.
- Mốc thời gian cùng nghĩa và quy ước.
- Kết quả kiểm tra/tiếp nhận/tiêu thụ.
- Phiên bản quy tắc hoặc ánh xạ.
- Liên hệ giữa phát hiện, quyết định và tác vụ xử lý.
- Kết quả đối soát lại.

Bài không đặt thời hạn giữ log hoặc yêu cầu lưu mọi dữ liệu vô hạn. Cần xác định bằng chứng cần dùng và căn cứ lưu giữ/quyền truy cập theo bối cảnh thực tế.

### 8.4. Một người tiếp nhận, nhiều bên đóng góp

Đầu mối nhận vấn đề cần biết:

- Nội dung nào đủ để phân loại ban đầu.
- Chuyển câu hỏi cho bên nào theo ranh giới.
- Cách theo dõi phản hồi và phụ thuộc.
- Ai quyết định khi các nguồn mâu thuẫn.
- Bằng chứng nào mới đủ để đề nghị đóng.

Không nên ép người dùng tự gọi từng nhóm để tìm lỗi. Cũng không nên để một đầu mối kỹ thuật tự sửa mọi dữ liệu chỉ vì họ được giao tiếp nhận.

## 9. Luồng xử lý chênh lệch có thể kiểm chứng

```mermaid
flowchart TD
    A["Phát hiện và ghi đúng đối tượng/phạm vi"] --> B["Giữ bằng chứng; xác định loại chênh lệch"]
    B --> C["Ghép dữ liệu theo nghĩa, khóa, phiên bản và mốc chốt"]
    C --> D{"Đủ căn cứ kết luận nguyên nhân/biện pháp?"}
    D -->|"Chưa"| E["Bổ sung nguồn hoặc chuyển câu hỏi đúng trách nhiệm"]
    E --> C
    D -->|"Có"| F["Quyết định cách xử lý theo quyền"]
    F --> G["Thực hiện trong phạm vi đã xác nhận"]
    G --> H["Đối soát lại dữ kiện và tác động nghiệp vụ"]
    H --> I{"Đủ bằng chứng đạt kết quả?"}
    I -->|"Chưa"| B
    I -->|"Có"| J["Đóng phát hiện; giữ liên hệ lịch sử"]
```

Sơ đồ minh họa logic xử lý, không quy định tên trạng thái hoặc cổng phê duyệt cho mọi tổ chức. Hành động đã nằm trong cơ chế và quyền được xác nhận có thể được thực hiện theo cơ chế đó; không cần hỏi lại cùng một quyền cho từng bản ghi.

### 9.1. Ghi nhận phát hiện

Một phiếu chênh lệch nên có:

1. Đối tượng, khóa và phạm vi.
2. Hai hoặc nhiều nguồn được so sánh.
3. Giá trị/quan sát cụ thể, mốc chốt và phiên bản.
4. Loại chênh lệch, mức chắc chắn và tác động.
5. Bằng chứng đã có, bằng chứng còn thiếu.
6. Bên tiếp nhận, bên cần làm rõ và quyền quyết định.
7. Biện pháp đề xuất hoặc đã được xác nhận.
8. Phạm vi tác vụ đã thực hiện.
9. Kết quả đối soát lại và giới hạn còn mở.

Ví dụ giả lập:

> VN-01/E-C có trong tập nguồn được xác nhận tại C nhưng không có trong tập nhận của I cùng phạm vi. Chưa có kết luận điểm thất lạc. I cung cấp bằng chứng nhận/lọc; S cung cấp bằng chứng gửi hoặc cơ chế cung cấp lại nếu có. Kết quả cần đạt là xác minh và xử lý dữ kiện thiếu, đồng thời không tạo tác động lặp cho các sự kiện đã có.

### 9.2. Chẩn đoán theo ranh giới

Tìm điểm cuối đã có bằng chứng và điểm tiếp theo chưa có:

- S có tạo sự kiện không?
- Có bằng chứng gửi không?
- I có nhận và trả phản hồi với nghĩa gì?
- I có loại hoặc chưa xử lý không?
- T có tiêu thụ dữ kiện nào và theo phiên bản nào?
- Kết quả dẫn xuất có được cập nhật không?
- Giao diện/báo cáo đang đọc dữ liệu ở mốc nào?

Không phải câu hỏi nào cũng cần trả lời cho mọi ca. Chọn đường đi phù hợp loại chênh lệch và bằng chứng đã có.

### 9.3. Biện pháp xử lý là những việc khác nhau

| Biện pháp | Mục đích | Điều cần xác nhận |
|---|---|---|
| Cung cấp lại bản tin | Bổ sung dữ liệu tiếp nhận chưa có | Nguồn, định danh, khả năng không tạo tác động lặp |
| Xử lý lại dữ kiện đã nhận | Hoàn tất bước bị lỗi/chưa chạy | Phạm vi, trạng thái trước, tác động đã xảy ra |
| Tính lại giá trị dẫn xuất | Sửa kết quả sau khi có dữ liệu/quy tắc phù hợp | Tập căn cứ, phiên bản và nơi cập nhật |
| Sửa ánh xạ | Khắc phục cách hiểu/chuyển đổi | Nguồn quy tắc và các bản ghi chịu ảnh hưởng |
| Hiệu chỉnh dữ kiện nguồn | Sửa nội dung sai ở nơi có quyền | Bằng chứng, quyền và cơ chế hiệu chỉnh |
| Điều chỉnh tác động nghiệp vụ | Xử lý hậu quả đã phát sinh | Quyết định nghiệp vụ, trách nhiệm và cách kiểm chứng |

Gửi lại không tự là tính lại; sửa bản hiển thị không tự sửa nguồn; xóa một dòng nhận không tự hủy tác động đã xảy ra. Cần gọi đúng tên hành động để các bên hiểu cùng phạm vi.

### 9.4. Không xóa dấu vết để làm dữ liệu trông khớp

Có thể cần loại lần truyền lặp khỏi tập đếm nghiệp vụ, nhưng việc đó khác xóa bằng chứng từng nhận. Một phép đối soát nên phân biệt dữ liệu đầu vào, tập duy nhất và kết quả xử lý.

Nếu cần hiệu chỉnh hoặc loại dữ liệu theo cơ chế thực tế, phải giữ được căn cứ và tác động cần giải thích theo nghĩa vụ áp dụng. Bài không tự đặt chính sách lưu giữ hoặc cho phép sửa trực tiếp dữ liệu thật.

### 9.5. Điều kiện đóng chênh lệch

“Đã gửi lại”, “đã sửa một cột” hoặc “đã mở được màn hình” chưa đủ. Có thể cần chứng minh:

- Đúng đối tượng và phạm vi đã được xử lý.
- Hai tập dữ kiện cần đối chiếu đã khớp theo tiêu chí được xác nhận.
- Kết quả dẫn xuất phù hợp tập căn cứ và quy tắc.
- Không tạo tác động nghiệp vụ lặp.
- Bản sao/hiển thị liên quan đã cập nhật đúng phạm vi.
- Phần chưa xác minh được không bị giấu.
- Có bằng chứng người/bên có trách nhiệm kết luận.

Mức kiểm chứng tùy tác động và cơ chế đã có. Không bắt buộc mọi lỗi nhỏ phải chờ một hội đồng; cần người và bằng chứng phù hợp.

## 10. Đối soát bằng tập dữ liệu, không chỉ bằng tổng số dòng

### 10.1. So theo khóa và nội dung

Với cùng phạm vi và mốc đối chiếu, cần tìm:

- Khóa chỉ có ở nguồn A.
- Khóa chỉ có ở nguồn B.
- Khóa có ở cả hai, nội dung tương đương.
- Khóa có ở cả hai, nội dung khác.
- Nhiều lần xuất hiện của cùng khóa trong mỗi tập.
- Bản ghi không đủ khóa để đối chiếu.

Đếm hai bên đều 100 dòng không chứng minh cùng 100 sự kiện. Một bên có thể thiếu một sự kiện và lặp một sự kiện khác.

### 10.2. Chuẩn hóa có giới hạn

Có thể cần thống nhất biểu diễn thời gian, đơn vị hoặc mã trước khi so sánh. Quy tắc chuẩn hóa phải giữ nghĩa và có căn cứ.

Không tự cắt mã, bỏ dấu, làm tròn số hoặc gộp trạng thái chỉ để tăng tỷ lệ khớp. Nếu hai giá trị cần ánh xạ, giữ quy tắc và phiên bản để giải thích.

### 10.3. SQL hỗ trợ bằng chứng, không tự chọn nguồn đúng

Truy vấn có thể tìm khóa thiếu, nhóm trùng hoặc nội dung khác; nó không tự quyết định bên nào có thẩm quyền hiệu chỉnh. Cần:

- Chọn đúng phạm vi và mốc dữ liệu.
- Dùng đúng cặp khóa đã cho.
- Phân biệt lần truyền và sự kiện.
- Không gộp xung đột cùng khóa thành một dòng tùy ý.
- Ghi giới hạn của tập nguồn.
- Kiểm tra kết quả bằng một số ca có ý nghĩa.

Nếu một bên chưa có dữ liệu đối chiếu đáng tin cậy, kết quả “không thấy” cần được diễn giải trong giới hạn đó.

## 11. Các tình huống nghiệp vụ độc lập

### 11.1. Hoàn tiền

Dữ kiện giả lập riêng: đơn hàng **900.000 đồng**, hai khoản hoàn **300.000** và **200.000 đồng**; yêu cầu thứ hai gửi trùng.

- Tổng hoàn duy nhất: **500.000 đồng**.
- Còn lại: **400.000 đồng**.
- Lần truyền lặp không tạo khoản thứ ba.

Nếu hệ thống tiếp nhận có ba dòng nhưng hệ thống nghiệp vụ có hai khoản, chưa thể kết luận hệ thống nghiệp vụ thiếu. Có thể hai bên đang đếm hai loại đối tượng.

Cần thống nhất nguồn xác nhận khoản hoàn, nhận diện yêu cầu mới/lặp, kết quả thực tế và quyền xử lý nếu đã phát sinh sai. Dữ kiện chưa cho khóa kỹ thuật của hoàn tiền; không tự lấy cặp mã giao hàng để điền.

Một tác vụ gửi lại không được mặc nhiên tạo thêm khoản 200.000 đồng. Nếu đã có hậu quả nghiệp vụ, cần biện pháp được xác nhận, không chỉ xóa một dòng log.

### 11.2. Phê duyệt chi phí

Dữ kiện giả lập riêng:

1. Kiểm tra tiền là **số nguyên dương trước tiên**.
2. Tiền hợp lệ nhưng thiếu chứng từ thì **trả bổ sung trước chọn cấp**.
3. Phiếu hợp lệ, đủ chứng từ: trưởng bộ phận dưới **20.000.000 đồng**; giám đốc từ **20.000.000 đồng**.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Nếu một hệ thống trả kết quả “giám đốc” cho phiếu 20 triệu đủ chứng từ nhưng một hệ thống khác thực tế giao trưởng bộ phận, cần phân biệt bên tính cấp đúng và bên tạo phân công. Kết quả hiển thị đúng không tự chứng minh luồng thực tế đúng.

Nếu phiếu thiếu chứng từ mà đã chọn cấp, đó là vi phạm điều kiện, không chỉ sai giá trị ngưỡng. Cần xác định nơi kiểm tra điều kiện và nơi thực hiện hành động.

Chưa có danh mục chứng từ, ánh xạ người nhận, SLA, mục tiêu hoặc thẩm quyền thay quy tắc. Không tự gán những phần đó.

### 11.3. Định nghĩa phép đo cần cùng nghĩa giữa hệ thống

**Tỷ lệ sai cấp lần đầu:**

- Mẫu số gồm phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- Tử số là các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù sửa sau.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ đã chọn cấp báo riêng.
- Mẫu số 0 không phải 0% sai.

**Thời gian chờ hoàn tất:**

**Lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

Có đủ mốc xác minh thì tính chờ hoàn tất. Xác nhận chưa bắt đầu tại mốc chốt thì báo tuổi chờ đang mở nếu có mốc giao. Chưa xác minh được tình trạng thì báo chưa xác định; không gán 0 và không tự coi đang mở.

Người nhận sai cấp bắt đầu là mốc người nhận đầu, khác với đúng cấp bắt đầu sau chuyển lại. Ví dụ giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18: ba khoảng có thể xét là **4 phút**, **18 phút**, **8 phút** theo các mốc tương ứng, với tên/định nghĩa riêng. Không thay cho nhau.

Không có SLA hoặc bằng chứng phê duyệt cuối để suy đạt SLA hay đã duyệt xong.

### 11.4. Hai bài lựa chọn không được trộn dữ liệu

Fit-Gap dùng **hai phương án CRM**. Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước khi chấm điểm**.

Khi dữ liệu tiêu chí/điểm giữa các hệ thống không khớp, cần xác định bộ hồ sơ, phiên bản tiêu chí, nguồn bằng chứng và bước sàng lọc. Không dùng một điểm cao để hợp thức hóa hồ sơ chưa qua điều kiện hoặc nhập ba hồ sơ nhà cung cấp vào hai CRM.

Bài chưa cung cấp khả năng sản phẩm hoặc nội dung điều kiện cụ thể. Ghi câu hỏi thay vì tự đặt.

## 12. Bàn giao thiết kế và trách nhiệm vận hành

### 12.1. Gói thông tin nên nối được các phần

Có thể chuẩn bị:

- Sơ đồ ranh giới và luồng dữ liệu.
- Từ điển dữ kiện, khóa và ánh xạ.
- Danh mục nguồn và quyền quyết định theo phạm vi.
- Hợp đồng phản hồi, truyền lặp, thiếu và hiệu chỉnh.
- Ma trận trách nhiệm hệ thống và nhóm vận hành.
- Luồng phát hiện, xử lý và kiểm chứng chênh lệch.
- Tình huống đầu cuối và kết quả cần quan sát.
- Các giới hạn, phụ thuộc và câu hỏi còn mở.
- Cách tiếp nhận sau bàn giao.

Không nhất thiết mỗi mục là một tài liệu riêng. Cần có nơi quản lý và liên kết đủ để các bên tìm đúng phiên bản.

### 12.2. Kiểm tra ranh giới bằng câu hỏi cụ thể

Với VN-01/E-C thiếu trong tập nhận, yêu cầu từng bên trả lời:

- Tôi biết chắc điều gì từ dữ liệu của mình?
- Tôi cần bên khác cung cấp gì?
- Tôi có quyền và khả năng thực hiện hành động nào?
- Tôi không được tự kết luận điều gì?
- Tôi sẽ trả bằng chứng nào sau xử lý?
- Ai là bên tiếp theo sử dụng kết quả đó?

Cách này làm lộ khoảng trống “bên kia sẽ tự làm” trước khi vận hành. Nếu một bên không có khả năng cung cấp lại hoặc nguồn kiểm tra đầy đủ, thiết kế cần phản ánh thay vì giả định.

### 12.3. Tình huống kiểm chứng đầu cuối

Nên xem xét những loại sau theo phạm vi:

| Ca | Điều cần chứng minh |
|---|---|
| Sự kiện được nhận và xử lý bình thường | Mỗi bước có nghĩa và bằng chứng đúng |
| Lặp cùng khóa/cùng nội dung | Không tạo thêm tác động nghiệp vụ |
| Cùng khóa/khác nội dung | Không âm thầm ghi đè hoặc coi là lặp bình thường |
| Sự kiện đến sau | Không dùng sai thứ tự nhận làm quy tắc nghiệp vụ |
| Thiếu so nguồn đã xác nhận | Phát hiện đúng và chuyển đúng trách nhiệm |
| Không đủ nguồn xác nhận | Giữ trạng thái chưa kết luận được |
| Đã nhận nhưng bước sau lỗi | Xác định được điểm cản và xử lý lại đúng phạm vi |
| Mất phản hồi | Không mặc định chưa thực hiện hoặc gửi lại vô điều kiện |
| Đổi ánh xạ | Biết phiên bản, dữ liệu ảnh hưởng và cách kiểm chứng |
| Đổi quyền/phạm vi | Không thực hiện ngoài quyền khi xử lý ngoại lệ |

Không phải kiểm chứng mọi thứ bằng cách tạo lỗi trên hệ thống thật. Có thể dùng môi trường, dữ liệu hoặc mô phỏng phù hợp, với kết luận đúng giới hạn bằng chứng.

### 12.4. Tiến độ khác với chất lượng dữ liệu

Một tác vụ có thể hoàn tất về kỹ thuật nhưng phát hiện vẫn mở vì chưa kiểm chứng kết quả. Một phát hiện có thể được xác minh là khác biệt hợp lệ về thời điểm, không cần sửa dữ liệu.

Báo cáo nên phân biệt:

- Chờ nguồn/bằng chứng.
- Đang chẩn đoán.
- Chờ quyết định trong phạm vi cần thiết.
- Đã thực hiện, chờ đối soát lại.
- Đã đủ căn cứ đóng.
- Không thể kết luận do giới hạn được ghi rõ.

Tên trạng thái có thể khác. Không đóng chỉ để giảm số lượng phát hiện hoặc giữ mở vì hai màn hình không giống dù khác biệt đã được giải thích đúng nghĩa.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chọn một hệ thống luôn đúng mọi dữ kiện | Ghi đè sai nguồn hoặc giá trị dẫn xuất | Xác định nguồn theo trường và mục đích |
| Chỉ so tổng số dòng | Thiếu có thể bù với trùng | So khóa, nội dung và phạm vi |
| Dùng mã sự kiện đơn lẻ | Gộp sai vận đơn | Dùng mã vận đơn + mã sự kiện theo dữ kiện |
| Cùng khóa khác nội dung vẫn bỏ như trùng | Mất xung đột hoặc hiệu chỉnh | Xác minh cơ chế và quyền quyết định |
| Bản nhận cuối luôn thắng | Sai khi đến muộn/sai thứ tự | Dùng quy tắc nghiệp vụ có nguồn |
| Không thấy nghĩa không xảy ra | Kết luận vượt bằng chứng | Tìm nguồn đối chiếu, giữ chưa xác định |
| ACK là coi hoàn tất | Bỏ bước chưa xử lý | Định nghĩa rõ phản hồi xác nhận bước nào |
| Gửi lại không xét tác động | Có thể tạo nghiệp vụ lặp | Hợp đồng nhận diện và kiểm chứng tác động |
| Xóa dòng trùng để làm báo cáo khớp | Mất bằng chứng và có thể chưa sửa hậu quả | Tách lần truyền, tập duy nhất và tác động |
| RACI thay hợp đồng dữ liệu | Biết tên nhóm nhưng không biết cách phối hợp | Có nghĩa, khóa, nguồn và kết quả |
| Giao “IT xử lý” mọi việc | Không rõ quyền sửa và chủ kết quả | Tách chẩn đoán, quyết định, thực hiện, kiểm chứng |
| Chạy lại xong là đóng | Dữ liệu/hiển thị có thể vẫn lệch | Đối soát lại theo tiêu chí |
| Tự đặt SLA hoặc mặc định nguồn có API | Thiết kế dựa trên khả năng không có | Ghi giới hạn và câu hỏi thực tế |
| Sửa bản sao thay dữ kiện nguồn | Lệch quay lại hoặc mất thống nhất | Chọn đúng biện pháp và nơi có quyền |

## 14. Bài tập tự thực hành

Các bài dưới đây là giả lập. Không tự đặt thứ tự trạng thái, SLA, thẩm quyền hiệu chỉnh hoặc cơ chế nhà vận chuyển chưa được cho.

### Bài 1. Phân loại tập sự kiện

Nguồn đối chiếu **được giả định đã xác nhận đầy đủ tại mốc C cho riêng VN-01** gồm E-A/P-A, E-B/P-B và E-C/P-C.

Tập nhận theo thứ tự:

1. VN-01, E-B, P-B.
2. VN-01, E-A, P-A.
3. VN-01, E-B, P-B.
4. VN-02, E-A, P-X.

Yêu cầu:

- Đếm số lần nhận và số cặp khóa duy nhất toàn tập.
- Đối soát riêng VN-01 với nguồn tại C.
- Giải thích vì sao VN-02/E-A không phải bản lặp của VN-01/E-A.
- Nêu có thể kết luận E-A hay E-B là trạng thái cuối không.
- Nêu có thể kết luận VN-02 là dữ liệu thừa/sai so với nguồn trên không.

### Bài 2. Cùng khóa khác nội dung

Nhận thêm VN-01/E-B/P-B2. Chưa có quy tắc hiệu chỉnh sự kiện.

Hãy phân loại, nêu ít nhất ba câu hỏi cần làm rõ và chỉ ra vì sao “bản đến sau thắng” hoặc “bỏ qua vì đã có mã” chưa phù hợp. Nêu bên nào cần cung cấp loại bằng chứng nào theo vai trò S/I/T, không tự gán một thẩm quyền thật.

### Bài 3. Ghi nhận vấn đề và trách nhiệm

T gửi báo cáo “không có E-C”; I nói “API luôn trả thành công”; S nói “đã gửi”. Chưa ghép được bằng chứng cho cùng cặp khóa và mốc chốt.

Hãy viết một ghi nhận đủ để đầu mối tiếp nhận. Nêu:

1. Điều biết và điều chưa biết.
2. Bằng chứng cần từ S, I, T.
3. Ai cần điều phối và ai quyết định biện pháp phải được làm rõ.
4. Vì sao chưa nên kết luận nguyên nhân.
5. Điều kiện trước khi đóng sau xử lý.

### Bài 4. Chọn biện pháp đúng loại

Có ba phát hiện giả lập:

- I đã giữ bản tin nhưng T chưa tiêu thụ.
- T dùng nhầm phiên bản ánh xạ, dữ kiện nguồn không thay đổi.
- S và I có cùng khóa nhưng khác nội dung chưa được giải thích.

Với từng phát hiện, phân biệt biện pháp có thể cần xem xét: cung cấp lại, xử lý lại, tính lại, sửa ánh xạ hay xác minh nguồn. Nêu điều kiện còn cần trước khi thực hiện; không tự cho phép ghi đè.

### Bài 5. Ca hoàn tiền độc lập

Đơn hàng 900.000 đồng, hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Kho tiếp nhận có ba dòng, hệ thống nghiệp vụ có hai khoản và tổng 500.000 đồng.

Một nhóm kết luận hệ thống nghiệp vụ thiếu một khoản, muốn tạo thêm 200.000 đồng.

Hãy nêu lỗi kết luận, kết quả đúng và trách nhiệm/thông tin cần làm rõ. Không dùng cặp mã giao hàng làm khóa của hoàn tiền.

### Bài 6. Ca phê duyệt và phép đo độc lập

Nguồn quy tắc:

- Tiền nguyên dương được kiểm tra trước.
- Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Dữ liệu giả lập:

- Có 4 phiếu tiền nguyên dương, chứng từ đủ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Một phiếu trong nhóm bị giao sai lần đầu rồi chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 4 phiếu: hai phiếu có chờ hoàn tất 5 và 11 phút; một phiếu xác nhận chưa bắt đầu với tuổi chờ 25 phút tại mốc chốt; một phiếu chưa xác minh tình trạng bắt đầu.

Tính tỷ lệ sai cấp lần đầu, trung bình chờ nhóm hoàn tất và các nhóm báo riêng. Nêu dữ kiện từ những bên nào cần đối chiếu, và điều chưa thể kết luận khi bài không cho SLA hoặc kết quả phê duyệt cuối.

### Bài 7. Hai bài lựa chọn riêng

Fit-Gap có hai CRM. Bài nhà cung cấp có ba hồ sơ độc lập; một bên chưa chứng minh đủ điều kiện nhưng vẫn được một hệ thống đưa vào chấm, hệ thống khác loại.

Hãy nêu nguồn cần xác định, quy tắc được cho phải giữ và cách đối chiếu phạm vi dữ liệu. Không dùng điểm của CRM để giải thích kết quả nhà cung cấp.

## 15. Gợi ý tự đối chiếu

### Bài 1

- Có **4 lần nhận**, **3 cặp khóa duy nhất** toàn tập.
- VN-01 có 3 lần nhận nhưng chỉ **2 sự kiện duy nhất**: E-A và E-B.
- VN-01/E-B truyền lặp cùng nội dung.
- VN-01/E-C thiếu trong tập nhận đang so với nguồn đã xác nhận tại C.
- VN-02/E-A khác khóa đầy đủ với VN-01/E-A, nên không gộp.
- Chưa có quy tắc thứ tự nghiệp vụ; không kết luận E-A hay E-B là trạng thái cuối từ thứ tự nhận.
- Nguồn chỉ xác nhận phạm vi VN-01, nên chưa đủ căn cứ gọi VN-02 là dữ liệu sai hoặc thừa. Cần nguồn cùng phạm vi VN-02 nếu muốn kết luận.

Nếu nguồn tại C chưa được xác nhận đầy đủ trong bối cảnh thật, kết luận thiếu cũng phải nêu giới hạn đó.

### Bài 2

Đây là **xung đột cùng cặp khóa, khác nội dung** theo dữ kiện hiện có. Cần hỏi:

- Có cơ chế hiệu chỉnh cùng mã không?
- P-B2 khác do nguồn, chuyển đổi hay biểu diễn?
- Có phiên bản/bằng chứng xác nhận không?
- P-B đã được dùng gây kết quả gì?
- Ai quyết định dữ kiện và biện pháp trong phạm vi?

S có thể cần cung cấp căn cứ nội dung nguồn; I cần bản tin nhận và ánh xạ; T cần dữ kiện đã dùng và kết quả phát sinh. Quyền quyết định phải được xác nhận thực tế.

Đến sau chỉ là thứ tự nhận; có mã rồi cũng không cho phép bỏ mất nội dung khác. Không đủ căn cứ ghi đè hoặc bỏ như lặp bình thường.

### Bài 3

Một ghi nhận phù hợp:

> Có báo cáo T chưa có VN-01/E-C trong phạm vi tại C. Các xác nhận thành công hiện chưa ghép được với cùng khóa và bước xử lý, nên chưa xác định điểm chênh lệch. Cần S cung cấp bằng chứng phát/gửi, I cung cấp bản nhận và kết quả kiểm tra/tiêu thụ, T cung cấp đầu vào/phiên bản và kết quả đã dùng. Đầu mối tiếp nhận điều phối; chủ dữ kiện/quy tắc và quyền chọn biện pháp cần được xác định theo phạm vi.

Không nên kết luận “S không gửi” hoặc “T lỗi” từ các câu nói chưa cùng đối tượng. Sau xử lý phải đối soát đúng tập, kết quả dẫn xuất và tác động, kèm bằng chứng không tạo lặp; tác vụ gửi lại hoàn tất chưa đủ.

### Bài 4

- **I có, T chưa tiêu thụ:** xem điều kiện cản và khả năng xử lý lại bước tiêu thụ; không nhất thiết yêu cầu S phát thêm một nghiệp vụ mới. Cần biết tác động đã xảy ra đến đâu.
- **Sai ánh xạ:** xác nhận và sửa phiên bản ánh xạ, đánh giá bản ghi chịu ảnh hưởng, tính/xử lý lại kết quả phù hợp. Chưa có căn cứ sửa dữ kiện nguồn.
- **Cùng khóa khác nội dung:** xác minh nguồn, hợp đồng và cơ chế hiệu chỉnh trước; chưa đủ căn cứ chọn bản thắng.

Các hướng là việc cần xem xét theo quyền đã có, không phải lệnh cho phép thao tác thật.

### Bài 5

Kho tiếp nhận đếm lần truyền; hệ thống nghiệp vụ đếm khoản hoàn duy nhất. Ba dòng không chứng minh thiếu nghiệp vụ.

Kết quả đúng: hoàn **500.000 đồng**, còn **400.000 đồng**. Tạo thêm 200.000 sẽ tính trùng yêu cầu thứ hai. Cần xác định nguồn kết quả hoàn, nhận diện khoản/yêu cầu, bằng chứng thực hiện và quyền hiệu chỉnh nếu có sai thật. Chưa có cơ chế khóa kỹ thuật trong dữ kiện.

### Bài 6

- Sai cấp lần đầu: **1/4 × 100% = 25%**.
- Sửa đúng sau đó không xóa lỗi đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(5 + 11)/2 = 8 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 25 phút và một phiếu chưa xác định.
- Không gán 0 hoặc tự coi chưa xác minh là đang mở.

Cần đối chiếu tiền/đơn vị, nguồn chứng từ, quy tắc cấp đúng, kết quả tính cấp, cấp giao thực tế đầu, mốc giao và bắt đầu của người nhận đầu. Trách nhiệm tính, giao và ghi sự kiện có thể ở các nơi khác nhau, phải được xác định.

Không có SLA, mục tiêu hoặc kết quả duyệt cuối để kết luận đạt SLA hay đã phê duyệt xong.

### Bài 7

Giữ hai CRM và ba hồ sơ nhà cung cấp tách riêng. Cần xác định phiên bản điều kiện, bằng chứng của từng hồ sơ và phạm vi vòng đánh giá.

Theo dữ kiện, bên chưa chứng minh đủ điều kiện phải loại trước chấm điểm. Nếu một hệ thống đã chấm, cần ghi sai lệch với bước điều kiện và đối chiếu cách dùng điểm, không lấy điểm tốt để bù điều kiện. Không dùng dữ liệu CRM để giải thích hồ sơ nhà cung cấp.

## 16. Bảng kiểm thống nhất trách nhiệm

- Đối tượng, nghĩa, phạm vi và mốc dữ liệu được xác định trước khi so.
- Nguồn được phân theo dữ kiện/mục đích, không gán một hệ thống đúng mọi thứ.
- Bản tin, sự kiện nghiệp vụ, giá trị dẫn xuất và hiển thị được phân biệt.
- Khóa đối soát đúng và có phạm vi rõ.
- Trùng, muộn, thiếu và xung đột cùng khóa có cách phân loại riêng.
- Thành công kỹ thuật nói rõ bước nào đã hoàn tất.
- Có đầu mối tiếp nhận mà không cần kết luận nguyên nhân trước.
- Có người/nhóm chịu trách nhiệm quyết định và chủ kết quả.
- Quyền yêu cầu lại, xử lý lại và hiệu chỉnh được xác định.
- Biện pháp không tự tạo thêm nghiệp vụ hoặc xóa bằng chứng cần thiết.
- Đối soát xét khóa/nội dung, không chỉ tổng số dòng.
- Tác vụ hoàn tất khác với phát hiện đủ căn cứ đóng.
- Giới hạn nguồn, thời điểm, phiên bản và trạng thái chưa xác định được giữ rõ.
- Không tự đặt SLA, thời hạn, nguồn truy vấn lại hoặc quyền sửa chưa có.
- Sau bàn giao, trách nhiệm tiếp nhận và duy trì vẫn có người đảm nhiệm.

Thống nhất trách nhiệm giúp chênh lệch đi tới đúng người và đúng hành động. Kết quả cần đạt là dữ kiện và tác động nghiệp vụ có thể giải thích bằng nguồn, quy tắc và bằng chứng, thay vì chỉ làm hai màn hình tạm thời giống nhau.

## Tài liệu tham khảo

- [Microsoft — Data Considerations for Microservices](https://learn.microsoft.com/en-us/azure/architecture/microservices/design/data-considerations): tham chiếu về nguồn dữ liệu, lan truyền cập nhật và yêu cầu nhất quán trong hệ thống phân tán.
- [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): tham chiếu về kết quả chưa chắc chắn khi mất phản hồi và tác động của gửi lại.

Kiến trúc, bảng phân công và dữ liệu mở rộng trong bài là giả lập. Chúng không khẳng định khả năng của một nhà vận chuyển hoặc hệ thống thật; cần xác nhận hợp đồng và trách nhiệm trong bối cảnh thực tế.
