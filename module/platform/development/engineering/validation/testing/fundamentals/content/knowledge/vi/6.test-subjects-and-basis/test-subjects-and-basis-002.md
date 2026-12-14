# Xác định ranh giới hệ thống đang được kiểm thử

## Mục tiêu học tập

Trong một sản phẩm có nhiều dịch vụ, cơ sở dữ liệu, giao diện và hệ thống bên ngoài, câu hỏi “đang kiểm thử hệ thống nào?” không phải lúc nào cũng có câu trả lời hiển nhiên. Một nhóm có thể kiểm tra riêng một API, kiểm tra sự phối hợp giữa vài dịch vụ, hoặc đánh giá toàn bộ luồng nghiệp vụ từ giao diện đến hệ thống thanh toán. Mỗi cách chọn tạo ra một **ranh giới kiểm thử** khác nhau và dẫn đến những kết luận khác nhau.

Sau bài học, người học có thể:

- Giải thích khái niệm đối tượng kiểm thử (*test object*), hệ thống đang được kiểm thử (*system under test — SUT*) và ranh giới kiểm thử.
- Xác định thành phần, dữ liệu, hành vi và giao diện nằm trong phạm vi kiểm thử; phân biệt chúng với tác nhân, môi trường và phụ thuộc bên ngoài.
- Vẽ sơ đồ ngữ cảnh đơn giản, chỉ ra luồng dữ liệu và các điểm giao tiếp đi qua ranh giới.
- Điều chỉnh ranh giới theo mục tiêu và cấp độ kiểm thử, tránh suy luận rằng một ca kiểm thử thành công đã xác minh toàn bộ sản phẩm.
- Ghi rõ nội dung bao gồm, loại trừ, giả định, phụ thuộc và căn cứ của phạm vi kiểm thử để người khác có thể xem xét.

## 1. Ranh giới kiểm thử trả lời câu hỏi nào?

Hãy tưởng tượng một khách hàng đặt hàng trên website. Luồng đặt hàng có thể đi qua giao diện web, dịch vụ giỏ hàng, dịch vụ tính giá, dịch vụ đơn hàng, kho dữ liệu, dịch vụ tồn kho, cổng thanh toán và dịch vụ gửi email. Nếu nhóm báo “đã kiểm thử chức năng đặt hàng”, ta vẫn chưa biết họ đã kiểm tra phần nào trong chuỗi đó.

Họ có thể chỉ kiểm tra API tạo đơn hàng với dữ liệu giả. Họ cũng có thể kiểm tra dịch vụ đơn hàng cùng cơ sở dữ liệu thử nghiệm. Hoặc họ có thể chạy toàn bộ luồng từ website đến cổng thanh toán sandbox. Cả ba hoạt động đều có thể là kiểm thử hợp lệ, nhưng **đối tượng và phạm vi được xác minh khác nhau**.

**Ranh giới kiểm thử** xác định phần nào của sản phẩm hoặc quy trình được xem là đối tượng cần đánh giá trong một hoạt động kiểm thử cụ thể, và phần nào được xem là bối cảnh hoặc phụ thuộc xung quanh. Ranh giới giúp trả lời:

- Thành phần hoặc hành vi nào đang được kiểm tra?
- Những thành phần nào được xem là một phần của đối tượng kiểm thử?
- Những tác nhân, dịch vụ hay hệ thống nào nằm ngoài đối tượng nhưng có tương tác với nó?
- Dữ liệu và tín hiệu nào đi qua các điểm giao tiếp?
- Kết luận của phép kiểm tra áp dụng đến đâu?

Ranh giới không phải lúc nào cũng trùng với một máy chủ, một repository, một nhóm phát triển, một subnet mạng hoặc một đơn vị triển khai. Nó được xác định theo **mục tiêu kiểm thử và căn cứ kiểm thử**. Cùng một dịch vụ có thể là đối tượng được kiểm thử trong một ca, nhưng chỉ là phụ thuộc bên ngoài trong ca khác.

## 2. Các khái niệm cần phân biệt

### 2.1. Đối tượng kiểm thử và SUT

**Đối tượng kiểm thử (test object)** là sản phẩm, hệ thống, thành phần hoặc vật phẩm được chọn để kiểm thử. Đối tượng có thể là:

- Một hàm, lớp, module hoặc thư viện.
- Một service, API, ứng dụng web hoặc ứng dụng di động.
- Một hệ thống gồm nhiều thành phần phối hợp.
- Một quy trình nghiệp vụ, cấu hình, dữ liệu chuyển đổi hoặc tài liệu, tùy mục tiêu đánh giá.

**System under test (SUT)** là hệ thống đang được kiểm thử. Trong một bài kiểm thử API, SUT có thể là một service cung cấp API. Trong một kiểm thử đầu-cuối, SUT có thể là một hệ thống gồm nhiều service và giao diện. Từ “hệ thống” ở đây mô tả đối tượng theo góc nhìn kiểm thử; không bắt buộc nó phải là một ứng dụng nguyên khối hay một tiến trình duy nhất.

Trong bài học này, “đối tượng kiểm thử” được dùng theo nghĩa rộng. “SUT” được dùng khi muốn nhấn mạnh hệ thống hoặc phần hệ thống được đặt trong ranh giới kiểm thử.

### 2.2. Bối cảnh và phụ thuộc bên ngoài

**Bối cảnh kiểm thử (test context)** gồm các yếu tố xung quanh có ảnh hưởng đến cách SUT được sử dụng hoặc đánh giá: người dùng, hệ thống tích hợp, thiết bị, mạng, môi trường chạy, cấu hình, dữ liệu và các điều kiện vận hành.

Một **phụ thuộc (dependency)** là thành phần mà SUT cần tương tác để hoàn thành một hành vi. Ví dụ, dịch vụ đơn hàng có thể gọi dịch vụ tồn kho để giữ hàng. Phụ thuộc có thể do cùng tổ chức phát triển hoặc do nhà cung cấp bên ngoài vận hành. Quyền sở hữu không tự quyết định nó có nằm trong ranh giới hay không.

Trong một ca kiểm thử, phụ thuộc có thể được:

- Đưa vào trong SUT nếu mục tiêu là đánh giá hành vi tích hợp của nó.
- Giữ ngoài ranh giới và sử dụng phiên bản thật để quan sát tương tác.
- Thay bằng một thành phần mô phỏng (*test double*) để cô lập SUT.

Điều quan trọng là ghi rõ lựa chọn đó. Nếu cổng thanh toán được mô phỏng, ca kiểm thử có thể đánh giá cách dịch vụ đơn hàng xử lý phản hồi thanh toán giả lập; nó chưa xác minh kết nối thực tế với nhà cung cấp thanh toán.

### 2.3. Giao diện và điểm đi qua ranh giới

**Giao diện (interface)** là nơi SUT nhận đầu vào, cung cấp đầu ra hoặc trao đổi với bối cảnh. Ví dụ:

- API HTTP, hàng đợi thông điệp hoặc sự kiện.
- Lời gọi hàm giữa hai module.
- Biểu mẫu, thao tác chạm và nội dung hiển thị trên giao diện người dùng.
- Bảng dữ liệu, tệp trao đổi, luồng dữ liệu hoặc kết nối thiết bị.
- Tín hiệu vận hành như mã phản hồi, log, metric và trạng thái giao dịch.

Các giao diện này thường là điểm quan sát quan trọng. Ranh giới được xác định tốt phải cho biết **đầu vào nào đi vào, đầu ra nào đi ra, trạng thái nào được thay đổi và phụ thuộc nào được gọi**.

### 2.4. Căn cứ kiểm thử

**Căn cứ kiểm thử (test basis)** là thông tin dùng để xác định điều gì cần được kiểm tra và tiêu chí nào được dùng để đánh giá. Căn cứ có thể là yêu cầu, user story, tiêu chí chấp nhận, hợp đồng API, quy tắc nghiệp vụ, kiến trúc, thiết kế, quy định hoặc rủi ro đã được xác định.

Căn cứ giúp trả lời “vì sao phần này nằm trong phạm vi?” và “hành vi nào được kỳ vọng?”. Ranh giới không nên chỉ dựa vào sơ đồ triển khai hoặc những gì nhóm dễ chạy nhất. Cần liên kết phạm vi với yêu cầu và rủi ro cần xác minh.

## 3. Minh họa ranh giới qua một hệ thống đặt hàng

Giả sử kiến trúc giản lược như sau:

```mermaid
flowchart LR
    U[Khách hàng] --> W[Website]
    W --> C[Cart API]
    C --> P[Pricing Service]
    C --> O[Order Service]
    O --> I[Inventory Service]
    O --> D[(Order Database)]
    O --> G[Payment Gateway]
    O --> M[Email Provider]
```

Sơ đồ chỉ minh họa các quan hệ cần xem xét; trong hệ thống thực tế, luồng có thể đi qua gateway, message broker hoặc nhiều lớp trung gian khác.

### 3.1. Khi kiểm thử riêng Order Service

Mục tiêu có thể là xác minh Order Service tạo đơn hợp lệ, tính trạng thái đơn và xử lý phản hồi từ các phụ thuộc. Nhóm có thể chọn:

| Phần tử | Cách xem xét trong phạm vi này |
| --- | --- |
| Order Service và logic xử lý đơn | Thuộc SUT |
| API nhận yêu cầu tạo đơn | Giao diện vào của SUT |
| Cơ sở dữ liệu đơn hàng | Phụ thuộc; có thể đưa phần adapter/lưu trữ vào phạm vi nếu mục tiêu kiểm tra việc ghi dữ liệu |
| Inventory Service | Phụ thuộc; có thể mô phỏng hoặc dùng môi trường tích hợp |
| Payment Gateway | Phụ thuộc; có thể trả về kết quả giả lập thành công, từ chối hoặc timeout |
| Website | Tác nhân/bên gọi nằm ngoài phạm vi |
| Email Provider | Phụ thuộc ngoài nếu không phải mục tiêu của ca kiểm thử |

Với ranh giới này, kết luận “Order Service xử lý phản hồi thanh toán timeout và giữ trạng thái đơn phù hợp” có thể được hỗ trợ bằng kiểm thử. Kết luận “khách hàng thực sự nhận được email” thì chưa, nếu nhà cung cấp email nằm ngoài phạm vi và chưa được kiểm tra.

### 3.2. Khi kiểm thử toàn bộ luồng đặt hàng

Nếu mục tiêu là đánh giá hành trình mua hàng từ trình duyệt đến khi đơn được xác nhận, SUT có thể bao gồm Website, Cart API, Pricing Service, Order Service, Inventory Service và phần lưu trữ cần thiết. Payment Gateway có thể được kết nối qua sandbox. Nhà cung cấp thanh toán thật và hạ tầng ngân hàng vẫn nằm ngoài ranh giới của môi trường kiểm thử.

Kết quả lúc này có thể hỗ trợ kết luận về luồng đặt hàng trong môi trường tích hợp đã dùng. Nó vẫn không chứng minh mọi ngân hàng, mọi cấu hình production hoặc mọi nhà cung cấp đều hoạt động.

### 3.3. Cùng một thành phần có thể đổi vai trò

| Thành phần | Kiểm thử Order Service | Kiểm thử đầu-cuối đặt hàng |
| --- | --- | --- |
| Website | Bên gọi bên ngoài | Có thể thuộc SUT |
| Order Service | SUT | Một thành phần của SUT lớn hơn |
| Payment Gateway | Phụ thuộc ngoài hoặc mô phỏng | Phụ thuộc tích hợp, thường dùng sandbox |
| Order Database | Phụ thuộc hoặc một phần phạm vi lưu trữ | Có thể thuộc phạm vi hệ thống cần đánh giá |
| Người mua | Tác nhân cung cấp thao tác và dữ liệu | Tác nhân tương tác với SUT |

Không có nhãn “bên trong” hoặc “bên ngoài” cố định cho mọi dự án. Phải ghi rõ ranh giới của **lần kiểm thử đang mô tả**.

## 4. Những chiều cần xem xét khi xác định ranh giới

Đừng chỉ khoanh các hộp trong sơ đồ kiến trúc. Một ranh giới hữu ích cần xem xét nhiều chiều liên quan đến hành vi và rủi ro.

### 4.1. Thành phần và chức năng

Liệt kê các module, service, API, tiến trình hoặc quy trình tham gia vào hành vi cần đánh giá. Nêu rõ chức năng nào được kiểm tra và chức năng nào không thuộc mục tiêu hiện tại.

Ví dụ, kiểm thử “tạo đơn hàng” có thể bao gồm kiểm tra dữ liệu đơn và trạng thái tạo mới, nhưng không nhất thiết bao gồm báo cáo doanh thu tháng hoặc gửi chiến dịch marketing.

### 4.2. Dữ liệu và trạng thái

Xác định dữ liệu đầu vào, dữ liệu được đọc, dữ liệu được tạo hoặc thay đổi, và trạng thái ban đầu cần có. Với luồng đặt hàng, dữ liệu có thể gồm tài khoản, giỏ hàng, giá, tồn kho, địa chỉ và phương thức thanh toán.

Đặc biệt chú ý tác động phụ: tạo bản ghi, giữ tồn kho, trừ tiền, phát sự kiện, gửi thông báo hoặc cập nhật trạng thái. Một giao diện hiển thị “thành công” chưa chứng minh mọi tác động phụ đã xảy ra đúng.

### 4.3. Giao diện và luồng tương tác

Vẽ các điểm vào và ra: ai gọi SUT, SUT gọi ai, giao thức nào được dùng, dữ liệu nào được trao đổi và phản hồi nào được mong đợi. Ranh giới qua API có thể khác ranh giới qua giao diện người dùng.

### 4.4. Môi trường và cấu hình

Ghi rõ phiên bản, môi trường, cấu hình tính năng, quyền truy cập, thiết bị, trình duyệt, mạng và các dịch vụ phụ trợ có liên quan. Cấu hình có thể thay đổi hành vi, do đó môi trường thử nghiệm là một phần quan trọng của bối cảnh.

Ví dụ, thanh toán sandbox có thể trả về trạng thái mô phỏng; nó không thực hiện giao dịch tài chính thật. Cần ghi điều đó để người đọc hiểu đúng bằng chứng thu được.

### 4.5. Tác nhân và quyền hạn

Xác định người dùng, vai trò, hệ thống gọi và quyền mà mỗi tác nhân có. Với chức năng quản trị, ranh giới cần làm rõ API nào yêu cầu xác thực, vai trò nào được phép và dữ liệu nào có thể truy cập.

### 4.6. Tin cậy, bảo mật và lỗi phụ thuộc

Ranh giới tin cậy (*trust boundary*) là nơi dữ liệu hoặc quyền kiểm soát đi qua một vùng có mức tin cậy khác. Nó có thể trùng hoặc không trùng với ranh giới của SUT. Ví dụ, API nhận dữ liệu từ trình duyệt không đáng tin cậy; dịch vụ cũng cần xử lý dữ liệu từ đối tác như đầu vào có thể sai hoặc bị thao túng.

Khi phù hợp với mục tiêu, cần xem xét xác thực, phân quyền, kiểm tra dữ liệu, mã hóa, timeout, retry, phản hồi lỗi và tính nhất quán khi một phụ thuộc ngừng hoạt động. Không nên bỏ qua một phụ thuộc quan trọng chỉ vì nó do nhà cung cấp khác quản lý.

## 5. Quy trình xác định ranh giới có thể áp dụng

Có thể thực hiện theo bảy bước sau. Với một thay đổi nhỏ, các bước có thể được ghi gọn trong test plan hoặc test case; với một hệ thống phức tạp, nên có sơ đồ và bảng phạm vi riêng.

### Bước 1: Nêu mục tiêu kiểm thử

Viết một câu mô tả hành vi hoặc rủi ro muốn đánh giá. Tránh mục tiêu quá rộng như “test hệ thống” hoặc “kiểm tra chất lượng”.

Ví dụ: “Xác minh đơn hàng chỉ được chuyển sang trạng thái `CONFIRMED` sau khi tồn kho được giữ thành công và thanh toán được chấp nhận”.

### Bước 2: Tìm căn cứ kiểm thử

Đọc yêu cầu, tiêu chí chấp nhận, hợp đồng API, quy tắc nghiệp vụ và tài liệu kiến trúc có liên quan. Ghi lại phiên bản hoặc nguồn của căn cứ nếu chúng có thể thay đổi. Khi tài liệu mâu thuẫn, làm rõ với chủ sở hữu yêu cầu trước khi biến giả định thành expected result.

### Bước 3: Xác định đối tượng chính

Chọn sản phẩm, thành phần hoặc quy trình trực tiếp chịu trách nhiệm cho hành vi. Nêu tên và phiên bản của SUT nếu có. Nếu đang kiểm thử một luồng xuyên nhiều thành phần, ghi rõ danh sách thành phần được xem là một phần của SUT.

### Bước 4: Vẽ bối cảnh và các giao diện

Đặt SUT ở trung tâm; thêm tác nhân, hệ thống tích hợp, kho dữ liệu và môi trường xung quanh. Vẽ mũi tên cho dữ liệu hoặc điều khiển đi qua giao diện. Đánh dấu các điểm mà kiểm thử có thể gửi đầu vào và quan sát kết quả.

### Bước 5: Chốt nội dung bao gồm và loại trừ

Ghi rõ thành phần, hành vi, dữ liệu và giao diện nằm trong phạm vi. Với mỗi phụ thuộc bị loại trừ, ghi lý do và cách nó được xử lý: dùng bản thật, sandbox, stub, mock, dữ liệu cố định hay không kiểm tra trong lượt này.

### Bước 6: Xem xét rủi ro và các đường đi lỗi

Đặt câu hỏi: nếu một thành phần bên ngoài timeout, trả dữ liệu sai hoặc từ chối yêu cầu, SUT phải làm gì? Nếu dữ liệu được ghi một phần, hệ thống có khôi phục hoặc giữ tính nhất quán không? Ranh giới có bao phủ những điểm tương tác mang rủi ro cao không?

### Bước 7: Xác nhận và truyền đạt

Đối chiếu phạm vi với yêu cầu và người liên quan. Ghi lại giả định, giới hạn và điều kiện chưa thể kiểm tra. Sau đó dùng cùng một mô tả trong test plan, test case, báo cáo kết quả và trao đổi về lỗi để tránh mỗi người hiểu một phạm vi khác nhau.

## 6. Bảng phạm vi: ví dụ cho chức năng xác nhận đơn hàng

Giả sử mục tiêu là xác minh hệ thống xác nhận đơn đúng khi hàng còn đủ và thanh toán thành công. Nhóm chọn kiểm thử tích hợp giữa Order Service, Inventory Service và Payment Adapter trong môi trường test.

| Hạng mục | Phạm vi đã chọn | Lý do / cách kiểm tra |
| --- | --- | --- |
| Order Service | Bao gồm | Thành phần chính cần đánh giá |
| Inventory Service | Bao gồm qua tích hợp test | Cần xác minh giữ hàng và phản hồi tồn kho |
| Payment Adapter | Bao gồm | Cần xác minh ánh xạ phản hồi thanh toán vào trạng thái đơn |
| Payment Provider | Ngoài SUT, dùng sandbox | Nhà cung cấp thật không nằm trong môi trường kiểm thử này |
| Order Database | Bao gồm phần lưu trạng thái đơn | Cần xác minh trạng thái và mã giao dịch được lưu đúng |
| Website | Ngoài phạm vi | Ca kiểm thử gọi API trực tiếp; UI được kiểm tra ở lượt khác |
| Email Provider | Ngoài phạm vi | Việc gửi email không phải mục tiêu của ca này |
| Dữ liệu đơn hàng | Bao gồm dữ liệu thử có thể kiểm soát | Cần có đơn hợp lệ và tồn kho đủ |

Từ bảng trên, kết luận có thể là: “Trong môi trường test, với tồn kho đủ và sandbox thanh toán trả về chấp nhận, luồng tích hợp đã lưu đơn ở trạng thái xác nhận”. Không nên rút gọn thành “toàn bộ chức năng đặt hàng đã được xác minh”, vì website, gửi email và giao dịch thanh toán thật nằm ngoài phạm vi.

## 7. Ranh giới thay đổi theo cấp độ kiểm thử

Các cấp độ kiểm thử thường tập trung vào những phạm vi khác nhau. Cùng một yêu cầu nghiệp vụ có thể được kiểm tra ở nhiều cấp, nhưng mỗi cấp cung cấp loại bằng chứng riêng.

| Cấp độ | Đối tượng và ranh giới thường gặp | Điều có thể đánh giá |
| --- | --- | --- |
| Kiểm thử thành phần (*component testing*) | Hàm, lớp, module hoặc service riêng lẻ; phụ thuộc thường được cô lập | Logic nội bộ, xử lý dữ liệu, trường hợp biên |
| Kiểm thử tích hợp thành phần (*component integration testing*) | Hai hay nhiều thành phần cùng giao tiếp | Hợp đồng, dữ liệu trao đổi, thứ tự gọi và xử lý lỗi giữa thành phần |
| Kiểm thử hệ thống (*system testing*) | Hệ thống được xem như một sản phẩm hoàn chỉnh trong môi trường xác định | Hành vi đầu-cuối, yêu cầu chức năng và phi chức năng trong phạm vi hệ thống |
| Kiểm thử tích hợp hệ thống (*system integration testing*) | Hệ thống kết nối với hệ thống khác | Trao đổi dữ liệu, giao thức, cấu hình, lỗi và tương thích giữa các hệ thống |
| Kiểm thử chấp nhận (*acceptance testing*) | Sản phẩm hoặc quy trình theo góc nhìn người dùng/nghiệp vụ và tiêu chí chấp nhận | Mức đáp ứng nhu cầu và điều kiện chấp nhận đã thống nhất |

Tên gọi và cách phân chia có thể khác giữa tổ chức, nhưng nguyên tắc vẫn vậy: phải mô tả rõ đối tượng được đặt trong phạm vi ở cấp độ đang thực hiện. Một ca kiểm thử thành phần dùng mock có thể xác minh logic xử lý phản hồi timeout; nó không chứng minh kết nối mạng thật và hợp đồng thực tế với nhà cung cấp hoạt động.

### Minh họa ranh giới thay đổi

```mermaid
flowchart TB
    subgraph C[Kiểm thử thành phần]
      C1[Order Service]
      C2[Mock Inventory]
      C3[Mock Payment]
      C1 <--> C2
      C1 <--> C3
    end
    subgraph I[Kiểm thử tích hợp]
      I1[Order Service]
      I2[Inventory Service]
      I3[Test Payment Adapter]
      I1 <--> I2
      I1 <--> I3
    end
    subgraph S[Kiểm thử hệ thống / đầu-cuối]
      S1[Website]
      S2[Cart + Pricing]
      S3[Order + Inventory]
      S4[Payment Sandbox]
      S1 --> S2 --> S3 --> S4
    end
```

Sơ đồ cho thấy phạm vi được mở rộng khi mục tiêu chuyển từ logic của một thành phần sang phối hợp nhiều thành phần rồi đến luồng hệ thống. Mở rộng phạm vi thường làm tăng độ gần với hành vi thực tế, nhưng cũng làm tăng số phụ thuộc, thời gian chuẩn bị và khó khăn khi xác định nguyên nhân lỗi. Vì vậy không nên cố đưa mọi phụ thuộc vào mọi ca kiểm thử.

## 8. Dùng test double mà vẫn mô tả đúng ranh giới

Khi cô lập SUT, nhóm có thể dùng các thành phần thay thế trong môi trường test. Một số loại thường gặp:

- **Stub:** trả về dữ liệu hoặc phản hồi được định trước để SUT có thể tiếp tục.
- **Mock:** cho phép đặt kỳ vọng về tương tác, chẳng hạn một lời gọi phải được thực hiện với tham số nhất định.
- **Fake:** triển khai đơn giản nhưng có thể hoạt động, ví dụ kho dữ liệu trong bộ nhớ thay cho cơ sở dữ liệu thật.
- **Spy:** ghi nhận lời gọi hoặc tương tác để kiểm tra sau khi thực thi.

Các tên gọi này đôi khi được sử dụng khác nhau giữa các nhóm; cần mô tả vai trò cụ thể của thành phần thay thế trong ca kiểm thử.

Ví dụ, khi Payment Gateway được thay bằng stub trả về `APPROVED`, ca kiểm thử có thể xác minh Order Service chuyển đơn sang trạng thái phù hợp. Nhưng nó không kiểm tra chứng thư, thông tin xác thực, định dạng request thực tế, độ trễ mạng hay cách nhà cung cấp thật xử lý giao dịch.

Test double có ích để kiểm tra logic cô lập, tái tạo tình huống hiếm và giảm phụ thuộc môi trường. Tuy nhiên, nếu chỉ dùng test double, nhóm có thể bỏ sót lỗi hợp đồng hoặc cấu hình khi tích hợp. Nên chọn thêm các ca kiểm thử hợp đồng hoặc tích hợp với hệ thống thật/sandbox khi rủi ro đó quan trọng.

Khi ghi test case, hãy nói rõ phụ thuộc nào được thay thế, phản hồi nào được thiết lập và tương tác nào được xác minh. Không ghi “đã kiểm tra cổng thanh toán” nếu thực tế chỉ gọi một stub nội bộ.

## 9. Ví dụ thực hành: xác định ranh giới cho API đặt lại mật khẩu

Giả sử yêu cầu nghiệp vụ là: người dùng có tài khoản hợp lệ có thể yêu cầu đặt lại mật khẩu; hệ thống gửi một liên kết dùng một lần, có thời hạn. Liên kết không hợp lệ hoặc hết hạn phải bị từ chối.

Trước khi viết test case, hãy xác định phạm vi. Nếu mục tiêu là kiểm tra logic xác thực token của Password Reset Service, một lựa chọn hợp lý là:

| Thành phần / tác nhân | Vai trò trong ca kiểm thử |
| --- | --- |
| Password Reset Service | SUT; xác minh token, thời hạn và cập nhật mật khẩu |
| API yêu cầu đặt lại và API xác nhận mật khẩu mới | Giao diện vào của SUT |
| Kho lưu token | Phụ thuộc; có thể dùng kho test hoặc đưa thao tác lưu/đọc token vào phạm vi tích hợp |
| Email Provider | Phụ thuộc ngoài; có thể mô phỏng việc gửi email |
| Người dùng | Tác nhân cung cấp email, token và mật khẩu mới |
| Dịch vụ danh tính bên ngoài (nếu có) | Phụ thuộc ngoài; cần ghi rõ có tham gia hay không |
| Đồng hồ hệ thống | Điều kiện ảnh hưởng đến kiểm tra hết hạn; cần kiểm soát hoặc ghi nhận |

Các ca có thể tập trung vào:

1. Token hợp lệ, còn hạn và chưa dùng được chấp nhận.
2. Token hết hạn bị từ chối.
3. Token đã sử dụng không được dùng lần thứ hai.
4. Token không tồn tại hoặc bị sửa đổi bị từ chối.
5. Sau khi đổi mật khẩu thành công, mật khẩu mới dùng được và mật khẩu cũ không còn hợp lệ theo yêu cầu.

Nếu Email Provider được mô phỏng, ca kiểm thử chưa chứng minh email thật đến hộp thư người dùng. Nếu kho token được thay bằng fake, kết quả cũng chưa chứng minh cấu hình lưu trữ production. Nếu mục tiêu là kiểm thử đầu-cuối, nhóm cần mở rộng ranh giới và xác minh các tích hợp đó trong môi trường phù hợp.

## 10. Mẫu mô tả ranh giới kiểm thử

Có thể dùng mẫu sau trong test plan hoặc phần đầu của một nhóm test case. Không phải trường nào cũng cần ghi dài; hãy điền mức chi tiết phù hợp với rủi ro và độ phức tạp.

```text
Tên hoạt động kiểm thử:
Mục tiêu / rủi ro cần xác minh:
Căn cứ kiểm thử (yêu cầu, hợp đồng, tiêu chí chấp nhận):
SUT / đối tượng kiểm thử:
Phiên bản hoặc cấu hình được kiểm tra:

Bao gồm:
- Thành phần và hành vi:
- Giao diện và luồng dữ liệu:
- Dữ liệu / trạng thái cần xác minh:

Ngoài phạm vi:
- Thành phần hoặc hành vi:
- Lý do loại trừ:

Phụ thuộc và cách xử lý:
- Phụ thuộc dùng bản thật / sandbox / stub / mock / fake:
- Tín hiệu hoặc tương tác được quan sát:

Môi trường và giả định:
Giới hạn của kết luận:
Người xác nhận phạm vi:
```

Một mô tả ranh giới tốt phải đủ cụ thể để hai người khác nhau có thể chuẩn bị cùng một môi trường và hiểu giống nhau về điều sẽ được kiểm tra. Nếu “bao gồm” chỉ ghi tên một sản phẩm lớn mà không nói đến hành vi, giao diện và phụ thuộc, phạm vi vẫn còn mơ hồ.

## 11. Những sai lầm thường gặp khi chọn ranh giới

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Xem toàn bộ hệ thống là SUT nhưng không liệt kê thành phần | Không biết điều gì thực sự đã được kiểm tra | Ghi thành phần, chức năng và giao diện cụ thể |
| Chọn phạm vi theo repository hoặc quyền sở hữu của một nhóm | Bỏ sót phụ thuộc quan trọng nằm ở nhóm khác | Chọn theo mục tiêu, hành vi và luồng tương tác |
| Dùng mock nhưng báo đã kiểm tra tích hợp thật | Kết luận vượt quá bằng chứng | Ghi rõ test double và bổ sung kiểm thử hợp đồng/tích hợp khi cần |
| Chỉ kiểm tra giao diện thành công | Có thể bỏ qua dữ liệu sai hoặc tác động phụ không xảy ra | Quan sát trạng thái và dữ liệu liên quan qua tín hiệu đáng tin cậy |
| Không ghi môi trường và cấu hình | Khó tái hiện; kết quả giữa các lần chạy không so sánh được | Ghi phiên bản, cấu hình và điều kiện môi trường |
| Không xác định tác nhân và quyền | Bỏ sót hành vi sai theo vai trò hoặc quyền truy cập | Liệt kê vai trò, trạng thái xác thực và quyền cần kiểm tra |
| Gộp mọi cấp độ vào một kết luận | Không biết bằng chứng thuộc kiểm thử thành phần, tích hợp hay hệ thống | Ghi rõ cấp độ và ranh giới cho từng nhóm kiểm thử |
| Không nói điều gì nằm ngoài phạm vi | Người đọc suy diễn rằng mọi thứ đều đã được xác minh | Nêu loại trừ và giới hạn kết luận |

## 12. Checklist trước khi bắt đầu kiểm thử

Trước khi chuẩn bị dữ liệu hoặc chạy ca kiểm thử, hãy kiểm tra:

1. **Mục tiêu:** Có thể diễn đạt hành vi hoặc rủi ro cần xác minh bằng một câu rõ ràng không?
2. **Căn cứ:** Có yêu cầu, hợp đồng, tiêu chí chấp nhận hoặc quy tắc làm cơ sở cho kỳ vọng không?
3. **SUT:** Đã nêu tên thành phần/hệ thống và phiên bản hoặc cấu hình liên quan chưa?
4. **Bao gồm:** Đã liệt kê chức năng, dữ liệu, trạng thái và giao diện nằm trong phạm vi chưa?
5. **Loại trừ:** Đã xác định phụ thuộc và hành vi ngoài phạm vi, kèm lý do chưa?
6. **Tích hợp:** Đã ghi rõ phụ thuộc nào dùng thật, sandbox hoặc test double chưa?
7. **Môi trường:** Có đủ điều kiện để tái hiện và diễn giải kết quả không?
8. **Rủi ro:** Những lỗi ở điểm giao tiếp, quyền, dữ liệu hoặc phụ thuộc nào cần được kiểm tra?
9. **Giới hạn:** Báo cáo có thể nói chính xác điều gì đã được xác minh và điều gì chưa?

Nếu một câu trả lời còn mơ hồ, hãy làm rõ trước khi kết luận. Với kiểm thử khám phá, phạm vi có thể được điều chỉnh khi phát hiện thông tin mới; hãy cập nhật ghi chú để người đọc biết ranh giới đã thay đổi như thế nào.

## 13. Tự kiểm tra

### Tình huống A

Nhóm kiểm thử Order Service bằng cách gọi API trực tiếp. Inventory Service và Payment Gateway được thay bằng stub trả phản hồi định trước. Tất cả ca đều PASS. Nhóm báo cáo: “Đã xác minh tích hợp thanh toán production”.

**Câu hỏi:** Kết luận này có phù hợp với ranh giới đã chọn không?

### Tình huống B

Nhóm kiểm thử toàn bộ website đặt hàng trong môi trường staging. Payment Gateway dùng sandbox, email được ghi vào hộp thư thử nghiệm. Nhóm xác minh người dùng tạo được đơn và nhận được email thử nghiệm.

**Câu hỏi:** Có thể kết luận giao dịch tiền thật và email đến hộp thư thật đều hoạt động không?

### Tình huống C

Một service thuộc cùng nhóm phát triển với SUT nhưng được triển khai riêng. Nhóm kiểm thử đang đánh giá logic của SUT và dùng mock cho service kia.

**Câu hỏi:** Service được mock có tự động thuộc SUT vì cùng nhóm sở hữu không?

### Tình huống D

Một ca kiểm thử API tạo đơn hàng chỉ kiểm tra HTTP 201. Yêu cầu còn quy định đơn phải được lưu, tồn kho phải được giữ và mã giao dịch phải được liên kết.

**Câu hỏi:** Ranh giới và điểm quan sát hiện tại đã đủ để đánh giá yêu cầu chưa?

<details>
<summary>Gợi ý đáp án</summary>

- **A — Không.** Các stub chỉ cung cấp phản hồi mô phỏng. Ca kiểm thử hỗ trợ kết luận về cách Order Service xử lý những phản hồi đó, không chứng minh tích hợp với hệ thống thanh toán production.
- **B — Không.** Sandbox và hộp thư thử nghiệm chứng minh hành vi trong môi trường staging đã chọn. Không có giao dịch tiền thật hay email thật được xác minh.
- **C — Không.** Quyền sở hữu tổ chức không quyết định ranh giới. Trong ca này, service kia được xem là phụ thuộc ngoài và được thay bằng mock.
- **D — Chưa đủ.** HTTP 201 chỉ xác minh một tín hiệu phản hồi. Cần quan sát trạng thái đơn, việc giữ tồn kho và liên kết mã giao dịch hoặc các bằng chứng tương đương theo yêu cầu.

</details>

## Ghi nhớ

Ranh giới kiểm thử cho biết **đang đánh giá phần nào của sản phẩm, trong bối cảnh nào và thông qua những giao diện nào**. Hãy bắt đầu từ mục tiêu và căn cứ kiểm thử, xác định SUT, vẽ tác nhân cùng phụ thuộc, rồi ghi rõ nội dung bao gồm, loại trừ và giả định. Khi ranh giới được mô tả rõ, nhóm có thể chọn đúng dữ liệu, môi trường và cách quan sát; báo cáo cũng sẽ phản ánh đúng điều đã được xác minh và những phần còn nằm ngoài phạm vi.
