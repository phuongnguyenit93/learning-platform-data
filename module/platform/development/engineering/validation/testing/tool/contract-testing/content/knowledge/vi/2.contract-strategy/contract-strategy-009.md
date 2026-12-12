# Tiêu chí xác định một điểm tích hợp phù hợp để thí điểm

## 1. Vì sao phải chọn điểm tích hợp trước khi triển khai contract testing?

Khi bắt đầu áp dụng kiểm thử hợp đồng (*contract testing*), nhóm phát triển không nên lập tức viết hợp đồng cho mọi API trong hệ thống. Một đợt thí điểm (*pilot*) cần chọn một ranh giới tích hợp đủ rõ để chứng minh rằng hợp đồng có thể được tạo, chia sẻ, xác minh và dùng làm tín hiệu trong CI/CD. Từ kinh nghiệm thu được, nhóm mới mở rộng quy trình sang các tích hợp khác.

**Điểm tích hợp** là một quan hệ cụ thể giữa thành phần sử dụng giao diện (**consumer**) và thành phần cung cấp giao diện (**provider**), kèm một hoặc một số tương tác có thể xác định được. Chẳng hạn, điểm tích hợp giữa `order-service` và `inventory-service` có thể là lời gọi `GET /v1/inventory/{sku}` nhằm kiểm tra hàng tồn. Nó không đồng nghĩa với toàn bộ API của `inventory-service`, càng không đồng nghĩa với toàn bộ hệ thống đặt hàng.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, bài toán được xem xét theo hướng thực hành Java/Spring: dùng Pact để mô tả nhu cầu của consumer và xác minh provider, Pact Broker để quản lý hợp đồng cùng phiên bản, hoặc Spring Cloud Contract để sinh kiểm thử provider và stub. Cần chọn điểm thí điểm sao cho nhóm có thể thực hiện một vòng khép kín và quan sát được giá trị trong việc phát hiện thay đổi phá vỡ tích hợp.

### Một pilot tốt cần chứng minh điều gì?

Pilot không chỉ chứng minh rằng công cụ chạy được. Kết quả cần trả lời các câu hỏi:

1. **Có rủi ro tích hợp đáng giải quyết không?** Nếu provider thay đổi request/response, consumer có khả năng hỏng mà các bài test hiện tại không phát hiện kịp không?
2. **Hai bên có thể xác minh độc lập không?** Consumer chạy test với mock/stub theo hợp đồng; provider chạy verification trên triển khai thật trong môi trường kiểm thử.
3. **Kết quả có thể lặp lại không?** Provider state, dữ liệu đầu vào và điều kiện chạy được chuẩn bị rõ ràng, tránh test thất bại chập chờn.
4. **Có bằng chứng tích hợp vào quy trình phát triển không?** CI xuất bản hoặc trao đổi đúng hợp đồng, xác minh phiên bản liên quan và hiển thị lỗi khi hai bên không còn tương thích.
5. **Có khả năng nhân rộng không?** Nhóm nhận ra ai chịu trách nhiệm hợp đồng, cách bổ sung interaction mới, cách xử lý thay đổi và cách lựa chọn điểm tiếp theo.

Một endpoint “dễ nhất” nhưng gần như không thay đổi và không có consumer phụ thuộc có thể giúp kiểm tra thiết lập công cụ, song khó chứng minh giá trị thực tế. Ngược lại, một chuỗi thanh toán nhiều bên, cần dữ liệu thật và môi trường bên ngoài khó kiểm soát có thể là mục tiêu quá lớn cho vòng thí điểm đầu tiên. Lựa chọn phù hợp thường nằm giữa **ý nghĩa nghiệp vụ** và **khả năng hoàn thành vòng xác minh độc lập**.

## 2. Phân biệt phạm vi thí điểm với phạm vi dịch vụ

Trước khi chấm điểm các ứng viên, hãy ghi lại chính xác ranh giới và tương tác cần bảo vệ.

| Cấp độ | Ví dụ | Có phù hợp làm phạm vi pilot ban đầu? |
|---|---|---|
| Toàn hệ thống | “Kiểm thử toàn bộ quy trình mua hàng” | Quá rộng; phụ thuộc nhiều dịch vụ và môi trường |
| Toàn bộ dịch vụ | “Tạo hợp đồng cho mọi API của inventory-service” | Thường quá nhiều interaction cho một pilot |
| Một ranh giới dịch vụ | “order-service sử dụng inventory-service” | Phù hợp để xác định hai nhóm và cách phối hợp |
| Một tập tương tác nhỏ | “Tra cứu SKU còn hàng và SKU không tồn tại” | **Phạm vi khởi đầu ưu tiên:** rõ điều kiện, response và dữ liệu |

Một điểm tích hợp có thể sử dụng HTTP request/response, sự kiện qua message broker hoặc giao thức khác. Với ứng dụng Java/Spring mới bắt đầu, một API HTTP đồng bộ có request và response tường minh thường dễ triển khai thí điểm hơn vì có thể cô lập chính xác đường dẫn, phương thức, header, body và provider state. Đây là lựa chọn để giảm độ phức tạp ban đầu, không phải giới hạn của contract testing.

Ví dụ, phát biểu **“thí điểm tích hợp đặt hàng–tồn kho”** vẫn còn mơ hồ. Phát biểu có thể kiểm tra được sẽ là:

> Consumer: `order-service`; provider: `inventory-service`; tương tác: `GET /v1/inventory/SKU-42`; kịch bản: SKU tồn tại, còn hàng và provider trả về cấu trúc mà logic đặt hàng sử dụng; hai nhóm xác minh bằng pipeline riêng.

Phạm vi rõ ràng cho phép ước lượng công việc, xác định người chịu trách nhiệm và nhận biết khi nào pilot đã hoàn thành.

## 3. Các điều kiện bắt buộc trước khi chấm điểm

Nên sử dụng một bước sàng lọc (*eligibility gate*) trước bảng điểm. Nếu ứng viên thiếu điều kiện thiết yếu, tổng điểm hấp dẫn cũng không làm cho pilot có thể hoàn thành.

| Điều kiện | Câu hỏi sàng lọc | Nếu chưa đạt |
|---|---|---|
| Ranh giới xác định | Đã xác định một consumer thực sự sử dụng giao diện của một provider cụ thể chưa? | Thu hẹp phạm vi; làm rõ tương tác trước khi bắt đầu |
| Có đầu mối hai phía | Có người chịu trách nhiệm mã consumer, provider và việc xử lý lỗi verification không? | Chỉ tiếp tục sau khi có người sở hữu và phối hợp |
| Có khả năng kiểm tra provider | Có thể chạy phiên bản provider cần xác minh trong môi trường test và gửi request đến nó không? | Tìm cách dựng provider test; nếu không thể, chọn ứng viên khác |
| Kiểm soát được trạng thái | Có cách tạo trạng thái dữ liệu tương ứng với tương tác và chạy lại được không? | Thiết kế fixture, database test hoặc provider-state handler |
| Có giao diện quan sát được | Request/response hoặc event có cấu trúc và điều kiện dự kiến có thể mô tả được không? | Làm rõ giao diện, ví dụ và quy tắc trước khi viết hợp đồng |
| Có quyền tích hợp quy trình | Các nhóm có thể thêm test vào build/CI và chia sẻ artifact hợp đồng hoặc stub không? | Xác lập quyền truy cập, kênh chia sẻ và người cấu hình pipeline |

Không phải mọi điều kiện đều phải được hoàn thiện trước ngày đầu: chẳng hạn một Broker mới có thể được cài đặt trong pilot. Tuy nhiên, **phải có khả năng và người chịu trách nhiệm giải quyết** những điều kiện đó. Nếu không thể thực thi provider verification, pilot chỉ chứng minh việc consumer chạy với mock, chưa chứng minh tương thích giữa hai phía.

Ví dụ, API thanh toán do nhà cung cấp ngoài quản lý có thể rất quan trọng nhưng nhóm không kiểm soát được provider, không có kênh đối tác để chạy verification và không biết khi nào giao diện thay đổi. Đây là ứng viên khó phù hợp cho một pilot Pact hai phía. Nhóm có thể chọn tích hợp do nội bộ sở hữu trước, rồi sau đó đánh giá các giải pháp kiểm thử phù hợp cho nhà cung cấp ngoài.

## 4. Bộ tiêu chí chấm điểm có trọng số

Sau khi ứng viên vượt qua bước sàng lọc, có thể chấm từng tiêu chí từ **1 đến 5**: 1 là rất thấp hoặc khó đạt, 3 là trung bình/cần bổ sung một phần, 5 là rõ ràng và thuận lợi. Điểm số nên được thảo luận giữa hai nhóm, kèm bằng chứng cụ thể; không nên do một cá nhân tự ước lượng.

Một bộ trọng số gợi ý cho đợt thí điểm đầu tiên:

| Mã | Tiêu chí | Trọng số | Điểm 5 thể hiện điều gì? |
|---|---|---:|---|
| C1 | Tác động nghiệp vụ nếu tích hợp sai | 15% | Lỗi tích hợp ảnh hưởng đến một luồng nghiệp vụ quan trọng, có thể mô tả hậu quả |
| C2 | Khả năng xảy ra thay đổi phá vỡ tương thích | 15% | API/message đang thay đổi, nhiều thay đổi song song hoặc đã từng có lỗi giao diện |
| C3 | Nhu cầu phát hành độc lập | 10% | Consumer và provider triển khai ở các nhịp khác nhau, cần xác minh khả năng tương thích phiên bản |
| C4 | Sự sẵn sàng của hai nhóm sở hữu | 15% | Có đầu mối rõ ràng, thống nhất quy trình và có thể sửa mã/test ở cả hai phía |
| C5 | Độ rõ và tính giới hạn của tương tác | 10% | Request, response, tình huống và quy tắc matching được mô tả chính xác; phạm vi nhỏ |
| C6 | Khả năng tái lập dữ liệu và trạng thái | 15% | Có thể dựng provider state cô lập, chạy lặp lại và chạy song song ổn định |
| C7 | Mức độ sẵn sàng của công cụ và CI | 10% | Dễ thêm test Java/Spring, chạy provider, trao đổi contract và xem kết quả trên CI |
| C8 | Chi phí/độ phức tạp thí điểm | 10% | Công việc nằm trong phạm vi thời gian và nhân sự đã thống nhất, ít phụ thuộc bên ngoài |
| | **Tổng trọng số** | **100%** | |

**Cách tính điểm tổng hợp** (thang 100):

\[
\text{Điểm pilot}=\sum_{i=1}^{8}\frac{\text{Điểm }C_i}{5}\times\text{Trọng số }C_i
\]

Điểm cao đồng nghĩa ứng viên cân bằng tốt giữa giá trị và khả năng hoàn thành trong bối cảnh của nhóm. Nó **không** đồng nghĩa ứng viên có mức độ rủi ro lớn nhất toàn hệ thống. Với một đợt mở rộng sau khi đội ngũ đã thành thạo, nhóm có thể tăng trọng số C1, C2 hoặc C3 và giảm trọng số C7, C8. Trọng số là công cụ thảo luận, không phải tiêu chuẩn bắt buộc của Pact hay Spring Cloud Contract.

### Ví dụ so sánh ứng viên

Giả sử cả ba ranh giới sau đều vượt qua điều kiện sàng lọc. Các điểm minh họa được ghi theo thứ tự C1 đến C8:

| Ứng viên | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | Điểm /100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A. Order → Inventory: kiểm tra tồn kho | 4 | 4 | 5 | 5 | 5 | 5 | 4 | 5 | **92** |
| B. Order → Shipping: lấy phí vận chuyển | 3 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | **74** |
| C. Order → Notification: gửi thông báo | 3 | 3 | 4 | 4 | 3 | 4 | 3 | 3 | **68** |

Điểm của ứng viên A được tính bằng `(4×15 + 4×15 + 5×10 + 5×15 + 5×10 + 5×15 + 4×10 + 5×10) / 5 = 92`. Ứng viên A phù hợp thí điểm vì đội ngũ kiểm soát được cả hai phía, API tra cứu tồn kho có ý nghĩa nghiệp vụ và dữ liệu SKU có thể tái lập. Ứng viên B và C không nhất thiết kém quan trọng; chúng chỉ khó cho vòng thử đầu tiên hơn theo giả định hiện tại.

Nếu một ứng viên không vượt qua điều kiện bắt buộc ở phần 3, hãy đánh dấu **chưa đủ điều kiện**, không cố cộng điểm để hợp thức hóa lựa chọn. Chẳng hạn thanh toán với provider bên ngoài không thể được xác minh trong môi trường thử nghiệm là trường hợp cần xử lý điều kiện sở hữu/khả năng verification trước khi đem chấm điểm.

## 5. Đánh giá sâu bốn khía cạnh trước khi quyết định

Điểm tổng là công cụ sắp xếp ưu tiên. Trước khi lựa chọn cuối cùng, cần nhìn vào bằng chứng ở bốn khía cạnh: giá trị, hợp đồng, dữ liệu và triển khai.

### 5.1. Giá trị: rủi ro tích hợp có cụ thể không?

Hãy đặt câu hỏi “điều gì sẽ hỏng nếu giao diện thay đổi?” thay vì chỉ hỏi “API nào quan trọng?”. Với tích hợp đặt hàng–tồn kho, việc đổi tên trường `available`, đổi kiểu `quantity` từ số sang chuỗi, hay đổi mã trạng thái khi SKU không tồn tại có thể làm consumer xử lý đơn hàng sai. Những thay đổi này là đối tượng phù hợp để contract test phát hiện.

Một lịch sử lỗi tích hợp, pull request đổi DTO, số consumer đang dùng endpoint hoặc hai pipeline triển khai riêng là bằng chứng tốt hơn nhận định chung chung rằng “dịch vụ này phức tạp”. Với API hầu như không ai sử dụng, một hợp đồng chạy xanh có thể ít giá trị học hỏi, dù thiết lập ban đầu rất dễ.

### 5.2. Tính hợp đồng hóa: nhu cầu consumer có mô tả được không?

Tương tác lý tưởng cho pilot có các đặc điểm:

- Method/path hoặc loại message rõ ràng; biết consumer thực sự gửi gì.
- Biết những header, query parameter và trường body mà consumer phụ thuộc.
- Có một response thành công và, nếu quan trọng với consumer, một trường hợp lỗi cụ thể.
- Có thể phân biệt các giá trị mẫu với quy tắc matching cần bảo đảm.
- Có thể quan sát được thay đổi phá vỡ hợp đồng mà không cần chạy toàn bộ hệ thống.

Tránh chọn tương tác mà đội ngũ chưa thống nhất ý nghĩa trường dữ liệu, liên tục thay đổi thiết kế hoặc không xác định được bên nào là consumer thực sự. Contract test được viết dựa trên hiểu lầm chung của hai bên vẫn có thể xanh; bài test không tự chứng minh thỏa thuận phản ánh đúng nhu cầu nghiệp vụ.

### 5.3. Dữ liệu: provider state có độc lập không?

Một tương tác yêu cầu “SKU-42 có tồn kho bằng 5” phải có cách dựng dữ liệu tương ứng. Nếu test phụ thuộc vào database dùng chung đang thay đổi, kết quả dễ chập chờn. Trong ứng dụng Spring có thể sử dụng:

- Repository/fixture tạo dữ liệu trước từng interaction và dọn dẹp sau test.
- Database test riêng hoặc Testcontainers để tái lập trạng thái.
- Provider-state handler của Pact để liên kết tên trạng thái với bước chuẩn bị dữ liệu.
- Cấu hình test/base class của Spring Cloud Contract để tạo trạng thái cho các test sinh ra.

Pilot không nên đòi hỏi thực hiện cả luồng đăng ký khách hàng, thanh toán và vận chuyển mới tạo được một bản ghi cần dùng. Dữ liệu càng dễ cô lập thì việc phân biệt lỗi hợp đồng với lỗi môi trường càng đáng tin cậy.

### 5.4. Vận hành: hai pipeline có thể kết nối không?

Consumer phải có khả năng chạy test mà không cần provider thật luôn sẵn sàng. Provider phải có khả năng lấy hợp đồng phù hợp và chạy verification trên ứng dụng của chính mình. Nếu dùng Pact Broker, nhóm cần xác định tên consumer/provider, version identifier, branch và cách công bố kết quả. Nếu dùng Spring Cloud Contract, nhóm cần thống nhất nơi lưu contract DSL, cách sinh test và phát hành stub cho consumer.

Khi hợp đồng được xác minh thành công, giá trị của thí điểm còn nằm ở cách nhìn thấy kết quả trong pull request và bản dựng CI. Nếu chỉ có một bài test chạy thủ công trên máy cá nhân, nhóm chưa chứng minh được quy trình có thể lặp lại khi nhiều người cùng thay đổi mã.

## 6. Một ví dụ thí điểm cụ thể với Java/Spring

Chọn ranh giới `order-service` (consumer) gọi `inventory-service` (provider) qua HTTP. Consumer cần kiểm tra một SKU trước khi tạo đơn. Bắt đầu bằng hai interaction: sản phẩm còn hàng và sản phẩm không tồn tại.

**Interaction A — SKU tồn tại, còn hàng:**

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

**Interaction B — SKU không tồn tại:**

~~~http
GET /v1/inventory/UNKNOWN-SKU HTTP/1.1
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "PRODUCT_NOT_FOUND"
}
~~~

Các giá trị và mã trạng thái trên là **hợp đồng ví dụ do hai nhóm thống nhất**, không phải quy ước bắt buộc của mọi API tồn kho. Nếu consumer không đọc `quantity`, nhóm cần cân nhắc có cần ràng buộc trường này hay không; nếu consumer đọc và dùng nó, hợp đồng phải diễn đạt kiểu dữ liệu và quy tắc liên quan. Nếu mã lỗi `PRODUCT_NOT_FOUND` là cơ sở để consumer phản hồi cho người dùng, cần bảo vệ cả cấu trúc lỗi.

Để kiểm thử, nhóm định nghĩa hai provider state tương ứng:

| Tên trạng thái nghiệp vụ | Thiết lập trong inventory-service | Kỳ vọng |
|---|---|---|
| `SKU-42 is available` | Tạo bản ghi `SKU-42` với `quantity=5` trong database test | API trả về 200 và cấu trúc phù hợp |
| `UNKNOWN-SKU does not exist` | Bảo đảm không có bản ghi `UNKNOWN-SKU` | API trả về 404 và mã lỗi đã thống nhất |

Với **Pact**, nhóm consumer viết tương tác bằng Pact JVM và dùng mock provider để kiểm tra HTTP client thực tế. Sau đó xuất bản pact lên Pact Broker. Nhóm provider dùng JUnit/Pact verification để chạy hai tương tác trên `inventory-service` thật trong môi trường test; mỗi provider state được chuẩn bị trước interaction.

Với **Spring Cloud Contract**, nhóm có thể định nghĩa hai trường hợp trong contract DSL do provider quản lý, sinh test để kiểm tra provider và đóng gói stub để consumer thử client. Pilot nên chọn một cách quản lý hợp đồng chính cho ranh giới này để tránh có hai nguồn mô tả độc lập cùng một hành vi mà không được đồng bộ.

### Chứng minh phát hiện thay đổi phá vỡ tương thích

Một thí điểm chỉ chạy xanh chưa đủ thuyết phục. Sau khi đã có test xanh, nhóm có thể thực hiện một thay đổi thử nghiệm có chủ đích trên nhánh phát triển: chẳng hạn đổi `available` thành `inStock` nhưng giữ hợp đồng cũ. Provider verification phù hợp phải thất bại và CI phải hiện rõ interaction bị ảnh hưởng. Sau đó hoàn nguyên thay đổi hoặc cập nhật theo phương án tương thích đã thống nhất.

Đây là **thí nghiệm kiểm tra tín hiệu lỗi trong môi trường phát triển**, không phải thay đổi đưa vào production. Nếu hợp đồng dùng matcher quá rộng và thay đổi vẫn qua verification, nhóm có cơ sở điều chỉnh quy tắc matching cho đúng nhu cầu của consumer.

## 7. Chọn công cụ theo điểm tích hợp đã chọn

Không nên dùng việc nhóm đã có một thư viện để quyết định toàn bộ phạm vi pilot. Sau khi xác định ranh giới và chủ sở hữu hợp đồng, hãy chọn công cụ phù hợp với mô hình hợp tác.

| Bối cảnh | Hướng triển khai có thể phù hợp | Điều cần xác minh khi chọn |
|---|---|---|
| Consumer chủ động công bố những tương tác đang dùng, provider phục vụ nhiều consumer | Pact + Pact Broker | Consumer test tạo pact; provider verification lấy đúng hợp đồng; phiên bản và kết quả được truy vết |
| Provider Spring quản lý contract DSL và muốn sinh test/stub từ cùng nguồn | Spring Cloud Contract | Build provider sinh test đúng giao diện; stub được consumer lấy đúng phiên bản |
| Consumer/provider cùng nhóm, triển khai đồng bộ và ít thay đổi giao diện | Có thể bắt đầu bằng component/integration test | Contract test chỉ thêm nếu ranh giới có rủi ro tương thích đáng bảo vệ |
| Provider là dịch vụ ngoài, không có quyền chạy verification | Cần chiến lược kiểm thử API bên ngoài riêng | Không thể tuyên bố đã xác minh hợp đồng hai phía chỉ dựa vào mock/stub local |

Pact Broker hỗ trợ việc lưu hợp đồng, kết quả verification và thông tin phiên bản. Tính năng đánh giá khả năng triển khai như `can-i-deploy` chỉ có ý nghĩa khi các phiên bản, kết quả xác minh và trạng thái triển khai được ghi nhận phù hợp. Kết quả xanh của một interaction chưa chứng minh mọi phiên bản đang chạy đều tương thích.

## 8. Kế hoạch thí điểm tối thiểu

Một quy trình triển khai theo thứ tự giúp giảm tình trạng viết xong hợp đồng nhưng thiếu phía xác minh hoặc thiếu cách ghi nhận kết quả.

~~~mermaid
flowchart TD
    A[Chọn một consumer-provider boundary] --> B[Thống nhất interaction và tiêu chí hoàn thành]
    B --> C[Consumer test với mock hoặc stub]
    C --> D[Chia sẻ hợp đồng có phiên bản]
    D --> E[Provider chuẩn bị state và verification]
    E --> F{Verification đạt?}
    F -->|Không| G[Chỉnh sửa tương tác hoặc provider]
    G --> E
    F -->|Có| H[Thử thay đổi phá vỡ trên nhánh test]
    H --> I[Quan sát CI chặn lỗi đúng điểm]
    I --> J[Đánh giá kết quả và quyết định mở rộng]
~~~

Có thể chia công việc thành các mốc cụ thể:

1. **Xác nhận ranh giới và người sở hữu.** Ghi tên consumer, provider, endpoint, nguồn hợp đồng và người có quyền thay đổi CI.
2. **Định nghĩa tương tác và trạng thái.** Chọn một trường hợp thành công, một trường hợp lỗi mà consumer thực sự dùng; thống nhất dữ liệu test.
3. **Tạo bài kiểm tra consumer.** Chạy client thật trước mock/stub theo hợp đồng; xác nhận request được gửi và response được xử lý đúng.
4. **Xác minh provider.** Chạy provider thật trong test environment, thiết lập state cô lập và thực hiện toàn bộ interaction đã công bố.
5. **Gắn với CI và phiên bản.** Chia sẻ đúng contract hoặc stub, ghi nhận version của bản dựng, làm rõ việc kiểm tra trước triển khai.
6. **Thử tình huống âm tính.** Cố ý thay đổi giao diện trên nhánh thử nghiệm để chứng minh pipeline phát hiện sai lệch, sau đó khôi phục.
7. **Tổng kết và ra quyết định.** So sánh kết quả với tiêu chí thành công, ghi nhận chi phí duy trì, yếu tố cần chuẩn hóa và phạm vi mở rộng.

Đây là thứ tự công việc, không phải lịch cố định. Pilot có thể kéo dài hơn hoặc ngắn hơn tùy mức độ sẵn sàng của repository, quyền CI và cơ sở hạ tầng. Không nên đặt cam kết thời gian khi chưa xác minh những phụ thuộc này.

## 9. Xác định tiêu chí nghiệm thu trước khi viết test

Vì mục tiêu của pilot là kiểm chứng khả năng áp dụng, tiêu chí hoàn thành nên được ghi ra trước. Có thể dùng bảng sau làm mẫu:

| Kết quả cần chứng minh | Bằng chứng nghiệm thu |
|---|---|
| Consumer thực sự dùng hợp đồng | Consumer test gọi HTTP client hoặc message client thực tế và chạy thành công với mock/stub |
| Provider đáp ứng hợp đồng | Provider verification chạy trên ứng dụng provider trong test environment; tất cả interaction đã chọn đều đạt |
| Provider state tái lập được | Có thể chạy lại kiểm thử với fixture riêng mà không cần thao tác thủ công lên dữ liệu dùng chung |
| Phát hiện thay đổi phá vỡ giao diện | Thử đổi field/status có chủ đích tạo lỗi verification đúng interaction |
| Hợp đồng gắn với bản dựng | Có version/commit và nguồn hợp đồng hoặc stub rõ ràng, xác định được hai bên đã kiểm tra phiên bản nào |
| CI cung cấp phản hồi hữu ích | Test chạy tự động, kết quả và thông tin lỗi hiển thị cho người sửa mã |
| Có quyết định mở rộng | Nhóm ghi lại công sức, hạn chế, người chịu trách nhiệm duy trì và điểm tích hợp tiếp theo |

Các mục như “thời gian chạy contract test không quá một ngân sách cụ thể”, “không có lỗi chập chờn trong một số lượt chạy liên tiếp” hoặc “không cần người điều chỉnh dữ liệu bằng tay” có thể được lượng hóa theo môi trường của tổ chức. Không nên chọn một ngưỡng tùy tiện rồi coi đó là quy chuẩn chung.

**Phân biệt thành công kỹ thuật và thành công vận hành:** chạy được consumer test và provider verification là thành công kỹ thuật bước đầu; nếu chưa có người sở hữu, chưa chia sẻ version và chưa tích hợp pipeline thì quy trình chưa sẵn sàng nhân rộng.

## 10. Những dấu hiệu nên chọn điểm tích hợp khác

Trong quá trình sàng lọc, cần xem xét đổi ứng viên nếu xuất hiện các dấu hiệu:

- Không ai có thể thay đổi hoặc khởi động provider để chạy verification.
- Tương tác phụ thuộc vào dịch vụ ngoài không có test environment hoặc kênh phối hợp.
- Cần dựng toàn bộ hành trình nhiều dịch vụ mới tạo được provider state tối thiểu.
- API đang trong giai đoạn thiết kế chưa thống nhất request/response, nên hợp đồng sẽ thay đổi liên tục trước khi có consumer thật.
- Không có consumer sử dụng tương tác; mọi kỳ vọng được bịa ra để mock server chạy xanh.
- Test phụ thuộc vào dữ liệu production hoặc tài khoản chia sẻ không thể tạo/reset an toàn.
- Phạm vi thí điểm cần quá nhiều endpoint, nhiều nhóm và nhiều giao thức mới chứng minh được một giá trị nhỏ.
- Không có đường đưa kết quả xác minh vào quy trình xem xét thay đổi, hoặc không có người chịu trách nhiệm xử lý test đỏ.

Nếu chỉ thiếu cấu hình Broker, quyền tạo pipeline hoặc một fixture đơn giản mà nhóm có thể bổ sung trong phạm vi pilot, không nhất thiết phải loại ứng viên. Sự khác biệt nằm ở **phụ thuộc có thể giải quyết** so với **điều kiện không có cách xác minh**. Hãy ghi lại hành động và người phụ trách thay vì trừ điểm nhiều lần cho cùng một vấn đề.

## 11. Mẫu quyết định chọn điểm thí điểm

Trước khi viết mã, một trang quyết định ngắn giúp nhóm thống nhất phạm vi và tránh mở rộng không kiểm soát. Mẫu dưới đây chỉ là tài liệu minh họa:

~~~yaml
pilot:
  name: order-inventory-availability
  consumer: order-service
  provider: inventory-service
  protocol: HTTP
  interactions:
    - "GET /v1/inventory/SKU-42 -> 200"
    - "GET /v1/inventory/UNKNOWN-SKU -> 404"
  business_risk: "Consumer hiểu sai trạng thái tồn kho khi response đổi"
  contract_owner: "Nhóm consumer và provider thống nhất"
  consumer_test: "HTTP client thực tế với Pact mock server"
  provider_verification: "Inventory Spring Boot trong test environment"
  state_setup: "Fixture riêng cho SKU tồn tại và không tồn tại"
  contract_distribution: "Pact Broker, kèm commit version/branch"
  ci_evidence: "Consumer test, provider verification và báo cáo lỗi"
  negative_experiment: "Đổi available thành inStock trên nhánh thử nghiệm"
  exit_decision: "Giữ/mở rộng/điều chỉnh dựa trên tiêu chí nghiệm thu"
~~~

Nếu tổ chức sử dụng Spring Cloud Contract, các mục `consumer_test`, `contract_distribution` và `provider_verification` có thể được điều chỉnh thành kiểm thử với stub, hợp đồng lưu cùng provider và test sinh từ contract DSL. Quan trọng nhất là văn bản quyết định thể hiện **một nguồn hợp đồng được thống nhất**, người chịu trách nhiệm, trạng thái dữ liệu và bằng chứng cần thu thập.

## 12. Tình huống tự áp dụng

Giả sử nhóm Java/Spring có bốn điểm tích hợp: đặt hàng–tồn kho, đặt hàng–thanh toán của đối tác, đặt hàng–vận chuyển và đặt hàng–gửi email. Nhóm mới sử dụng Pact lần đầu và chỉ có nguồn lực làm một pilot.

Hãy thực hiện:

1. Lập danh sách consumer, provider, giao thức và người sở hữu từng điểm.
2. Loại hoặc hoãn những ứng viên chưa có cách xác minh provider hoặc chuẩn bị dữ liệu.
3. Chấm tám tiêu chí C1–C8 bằng bằng chứng từ hệ thống hiện tại; không sao chép máy móc điểm minh họa.
4. Chọn một điểm có ít nhất một thay đổi phá vỡ giao diện có thể thử nghiệm an toàn trên nhánh phát triển.
5. Viết bản mô tả ngắn gồm interaction, provider state, cách chạy consumer test, provider verification, nguồn phiên bản và điều kiện nghiệm thu.

Khi trình bày lựa chọn, cần giải thích vì sao ứng viên vừa tạo ra giá trị học hỏi về tương thích giao diện vừa có khả năng hoàn tất quy trình hai phía. Nếu ứng viên quan trọng nhất không thể xác minh provider, hãy ghi nhận là ưu tiên cải thiện về sau và chọn điểm nội bộ có điều kiện thuận lợi hơn cho vòng pilot đầu tiên.

## 13. Kết luận

Một điểm tích hợp phù hợp để thí điểm contract testing phải thỏa ba yêu cầu đồng thời: **có rủi ro tích hợp thực sự**, **mô tả được một tập tương tác nhỏ và kiểm tra được**, **có điều kiện vận hành để xác minh cả consumer lẫn provider**. Bộ điều kiện sàng lọc giúp tránh chọn sai phạm vi; bảng điểm có trọng số giúp trao đổi minh bạch giữa các nhóm; tiêu chí nghiệm thu giúp quyết định dựa trên bằng chứng thay vì cảm giác rằng công cụ “đã cài xong”.

Trong hệ sinh thái Java/Spring, Pact, Pact Broker và Spring Cloud Contract hỗ trợ biến hợp đồng thành bài kiểm tra và kết nối với CI/CD. Giá trị của pilot được thể hiện rõ nhất khi một thay đổi phá vỡ giao diện bị phát hiện sớm, lỗi có thể truy vết tới interaction và phiên bản liên quan, dữ liệu kiểm thử chạy lặp lại được, và hai nhóm sở hữu có thể duy trì quy trình sau khi kết thúc thí điểm.
