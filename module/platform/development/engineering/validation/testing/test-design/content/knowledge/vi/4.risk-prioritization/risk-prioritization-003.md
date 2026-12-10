# Chọn kỹ thuật kiểm thử theo dạng lỗi cần phát hiện

Không có một kỹ thuật kiểm thử nào phát hiện tốt mọi loại lỗi. Một kỹ thuật phù hợp với giới hạn dữ liệu có thể bỏ sót lỗi do thứ tự sự kiện; kiểm tra chuyển trạng thái có thể bỏ qua một tổ hợp quyền và phương thức thanh toán; bao phủ nhánh cao vẫn có thể không phát hiện kết quả nghiệp vụ sai. Vì vậy, người kiểm thử nên bắt đầu bằng câu hỏi **lỗi nào có thể xảy ra và hậu quả của nó là gì**, sau đó chọn kỹ thuật tạo được dữ liệu, điều kiện và đường thực thi có khả năng làm lộ lỗi đó.

Thiết kế theo dạng lỗi không có nghĩa là đoán ngẫu nhiên. Người kiểm thử phân tích yêu cầu, lịch sử lỗi, kiến trúc, dữ liệu và cách sử dụng để hình thành giả thuyết về lỗi. Mỗi giả thuyết cần được chuyển thành một test có tiền điều kiện, đầu vào, hành động, kết quả mong đợi và bằng chứng có thể quan sát. Khi có nhiều rủi ro, ưu tiên kiểm thử dựa trên khả năng xảy ra và mức độ ảnh hưởng.

Sau bài học, người học có thể:

- Nhận diện các dạng lỗi thường gặp từ yêu cầu, dữ liệu và luồng xử lý.
- Chọn phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái, kỹ thuật tổ hợp hoặc kỹ thuật hộp trắng theo cơ chế lỗi.
- Kết hợp dự đoán lỗi, checklist, kiểm thử thăm dò và kiểm thử khả năng phục hồi để mở rộng phạm vi.
- Ước lượng rủi ro và sắp xếp thứ tự thực hiện test có căn cứ.
- Viết test case có khả năng phát hiện lỗi cụ thể và truy vết được về yêu cầu hoặc rủi ro.

## 1. Bắt đầu từ dạng lỗi, không bắt đầu từ tên kỹ thuật

Một yêu cầu mô tả hành vi mong muốn. Người kiểm thử cần suy nghĩ thêm về cách hành vi đó có thể bị thực hiện sai. Ví dụ, yêu cầu “đơn hàng được giảm giá 10% khi tổng tiền hàng đạt từ 1.000.000 đồng” có thể gặp các lỗi sau:

- Dùng sai dấu so sánh, khiến đơn hàng đúng 1.000.000 đồng không được giảm giá.
- Tính tổng tiền sau phí giao hàng thay vì trước phí giao hàng.
- Áp dụng giảm giá hai lần khi khách gửi lại yêu cầu.
- Kết hợp sai mã giảm giá với chương trình thành viên.
- Làm tròn sai số tiền hoặc dùng sai đơn vị tiền tệ.
- Tính đúng số tiền nhưng hiển thị sai hoặc lưu sai vào hóa đơn.

Các lỗi này có cơ chế khác nhau. Kiểm tra giá trị biên phù hợp với lỗi dấu so sánh; bảng quyết định phù hợp với điều kiện kết hợp; kiểm thử chuyển trạng thái hoặc kiểm tra tính idempotent phù hợp với yêu cầu gửi lại; kiểm thử dữ liệu và đối chiếu đầu ra phù hợp với lỗi làm tròn hoặc lưu hóa đơn.

Vì thế, không nên chọn kỹ thuật chỉ vì nhóm đã quen dùng nó. Hãy xác định dạng lỗi có thể xảy ra, bằng chứng cần quan sát và kỹ thuật có thể tạo điều kiện để lỗi bộc lộ.

### 1.1. Phân biệt nguồn và dạng lỗi

Một lỗi có thể xuất phát từ nhiều nguồn:

| Nguồn lỗi | Ví dụ | Dấu hiệu cần tìm |
|---|---|---|
| Yêu cầu hoặc quy tắc mơ hồ | Không xác định rõ ngưỡng có bao gồm giá trị bằng hay không | Hai người hiểu cùng yêu cầu theo hai cách khác nhau |
| Thiết kế hoặc mô hình | Thiếu trạng thái hết hạn hoặc thiếu quy tắc cho thao tác lặp | Có sự kiện thực tế nhưng không có hành vi tương ứng |
| Mã nguồn | Điều kiện sai, cập nhật biến sai, bỏ qua nhánh | Kết quả sai trong một đường thực thi cụ thể |
| Dữ liệu | Dữ liệu rỗng, sai định dạng, trùng hoặc không nhất quán | Lỗi chỉ xuất hiện với một lớp dữ liệu |
| Tích hợp | Hợp đồng API không khớp, thông điệp đến trễ hoặc lặp | Hai thành phần diễn giải cùng dữ liệu khác nhau |
| Môi trường và vận hành | Mất mạng, hết dung lượng, đồng hồ lệch, dịch vụ chậm | Hệ thống xử lý sai khi điều kiện vận hành thay đổi |
| Con người và quy trình | Người dùng thực hiện sai thứ tự hoặc bỏ qua bước | Luồng sử dụng thực tế khác với luồng lý tưởng |

Phân loại nguồn giúp tìm nơi cần điều tra. Phân loại dạng lỗi giúp chọn cách thiết kế test. Một lỗi tích hợp, chẳng hạn, có thể là lỗi dữ liệu, lỗi thứ tự sự kiện, lỗi timeout hoặc lỗi xác thực; mỗi dạng cần phép thử khác nhau.

### 1.2. Xây dựng giả thuyết lỗi

Một giả thuyết lỗi có thể viết theo mẫu:

> Khi **điều kiện hoặc sự kiện X** xảy ra, thành phần có thể **thực hiện sai Y**, làm cho **kết quả quan sát Z** khác với quy tắc.

Ví dụ: “Khi khách gửi lại yêu cầu thanh toán sau khi mạng bị timeout, hệ thống có thể ghi nhận giao dịch hai lần, khiến số tiền bị trừ hai lần.” Giả thuyết này gợi ra test gửi lại cùng mã yêu cầu, kiểm tra tính idempotent, đối chiếu số giao dịch và số tiền cuối cùng.

Giả thuyết cần dựa trên quy tắc, kiến trúc hoặc kinh nghiệm có thể giải thích. Nếu chưa biết kết quả nghiệp vụ mong muốn, hãy ghi câu hỏi cần xác nhận. Không tự đặt một chính sách chưa có trong yêu cầu rồi xem mọi kết quả khác với giả định cá nhân là lỗi.

## 2. Bản đồ dạng lỗi và kỹ thuật phù hợp

Bảng sau là điểm khởi đầu để lựa chọn. Một dạng lỗi có thể cần nhiều kỹ thuật; một kỹ thuật cũng có thể phát hiện nhiều dạng lỗi. Cần điều chỉnh theo đặc điểm hệ thống và bằng chứng mà nhóm có thể thu thập.

| Dạng lỗi cần phát hiện | Kỹ thuật phù hợp | Vì sao phù hợp |
|---|---|---|
| Giá trị sai, dữ liệu rỗng, dữ liệu không hợp lệ | Phân lớp tương đương, kiểm thử xác thực dữ liệu | Chọn đại diện từ các nhóm được xử lý giống nhau và các nhóm bị từ chối |
| Sai giới hạn, lệch một đơn vị, sai dấu so sánh | Phân tích giá trị biên | Tập trung vào ngay dưới, đúng tại và ngay trên ngưỡng |
| Sai khi nhiều điều kiện nghiệp vụ kết hợp | Bảng quyết định, biểu đồ nguyên nhân-kết quả | Bao phủ các tổ hợp điều kiện và hành động tương ứng |
| Sai trạng thái, chuyển tiếp bị thiếu hoặc trái phép | Kiểm thử chuyển trạng thái | Kiểm tra trạng thái hiện tại, sự kiện, điều kiện và trạng thái kế tiếp |
| Sai khi nhiều yếu tố đầu vào kết hợp | Pairwise hoặc kiểm thử tổ hợp | Chọn tập tổ hợp có chủ đích để phát hiện lỗi tương tác |
| Sai trình tự nhiều bước hoặc vai trò | Kiểm thử theo kịch bản/use case, sơ đồ tương tác | Kiểm tra chuỗi hành động và kết quả xuyên suốt quy trình |
| Nhánh mã chưa được chạy, điều kiện hoặc luồng dữ liệu sai | Bao phủ câu lệnh, nhánh, điều kiện, MC/DC và luồng dữ liệu | Chọn dữ liệu theo cấu trúc mã để thực thi đường đi quan trọng |
| Lỗi bất thường đã từng gặp hoặc chưa được mô tả | Dự đoán lỗi, checklist, kiểm thử thăm dò | Khai thác lịch sử lỗi và hiểu biết của người kiểm thử |
| Timeout, mất mạng, dịch vụ lỗi, phục hồi không đúng | Fault injection, kiểm thử khả năng phục hồi | Chủ động tạo điều kiện lỗi và quan sát khả năng phục hồi, tính nhất quán |
| Xử lý lặp, thông điệp trễ hoặc đến sai thứ tự | Kiểm thử chuyển trạng thái, kiểm thử tích hợp, kiểm thử idempotency | Tạo chuỗi sự kiện lặp/trễ và xác minh trạng thái cuối |
| Vi phạm quyền hoặc lộ dữ liệu | Bảng quyết định quyền, kiểm thử dựa trên rủi ro, kiểm thử bảo mật | Bao phủ vai trò, tài nguyên, hành động và ranh giới tin cậy |
| Sai kết quả tính toán hoặc chuyển đổi dữ liệu | Phân lớp, giá trị biên, kiểm thử dựa trên oracle độc lập | Kiểm tra miền giá trị, độ chính xác và tính nhất quán giữa các biểu diễn |

Không nên coi bảng là quy tắc cứng. Ví dụ, lỗi thanh toán hai lần có thể được phát hiện bằng test theo kịch bản, test trạng thái, kiểm thử tích hợp và kiểm tra bất biến dữ liệu. Chọn cách phù hợp với rủi ro và tầng kiểm thử đang làm.

## 3. Chọn kỹ thuật theo dạng lỗi dữ liệu và giới hạn

### 3.1. Phân lớp tương đương: lỗi phụ thuộc nhóm đầu vào

Phân lớp tương đương chia miền dữ liệu thành các nhóm mà hệ thống được kỳ vọng xử lý giống nhau. Kỹ thuật này phù hợp khi có nhiều giá trị nhưng số cách xử lý thực tế tương đối ít.

Ví dụ, hệ thống áp dụng mã giảm giá cho khách hàng có thể có các lớp:

| Trường dữ liệu | Lớp hợp lệ | Lớp không hợp lệ hoặc cần xử lý riêng |
|---|---|---|
| Mã giảm giá | Mã đang hiệu lực và áp dụng cho sản phẩm trong đơn | Mã không tồn tại, hết hạn, bị thu hồi hoặc không áp dụng cho sản phẩm |
| Email | Địa chỉ đúng định dạng theo quy tắc sản phẩm | Rỗng, sai định dạng hoặc vượt giới hạn được hỗ trợ |
| Số lượng | Số nguyên dương trong phạm vi cho phép | 0, âm, số thập phân nếu không được hỗ trợ, vượt giới hạn |
| Hạng thành viên | Hạng hợp lệ và đang có hiệu lực | Hạng không tồn tại, đã hết hiệu lực hoặc thiếu dữ liệu |

Chọn một hoặc một vài giá trị đại diện cho mỗi lớp. Nếu các lớp có thể tương tác, hãy kết hợp với bảng quyết định hoặc kỹ thuật tổ hợp. Không nên chọn một giá trị duy nhất cho mọi lớp nếu bên trong lớp có ranh giới hoặc quy tắc phụ.

### 3.2. Giá trị biên: lỗi tại giới hạn

Phân tích giá trị biên phù hợp với giới hạn về số tiền, số lượng, độ dài, dung lượng, thời gian hoặc số lần thử. Với ngưỡng giảm giá từ 1.000.000 đồng, các giá trị cần xem xét là:

- 999.999 đồng: ngay dưới ngưỡng.
- 1.000.000 đồng: đúng ngưỡng.
- 1.000.001 đồng: ngay trên ngưỡng.

Nếu tổng tiền được lưu theo đơn vị nhỏ nhất của tiền tệ, hãy xác định đơn vị biên tương ứng. Với khoảng hợp lệ từ 1 đến 10 sản phẩm, kiểm tra 0, 1, 2, 9, 10 và 11. Giá trị đúng tại biên đặc biệt quan trọng vì lỗi thường xuất phát từ dùng nhầm `>` với `>=`, `<=` với `<` hoặc làm tròn trước khi so sánh.

Với thời gian, cần xác định độ chính xác của đồng hồ. Nếu hệ thống xử lý đến mili giây, dùng `T - 1 ms`, `T` và `T + 1 ms`; nếu chỉ chính xác đến giây, dùng giây. Nên điều khiển thời gian trong test thay vì chờ đồng hồ thật.

### 3.3. Kiểm thử định dạng, miền giá trị và dữ liệu kết hợp

Ngoài lớp hợp lệ/không hợp lệ, hãy kiểm tra những khác biệt về kiểu, định dạng, độ chính xác và quy tắc chuẩn hóa. Ví dụ: số tiền được gửi dưới dạng số nguyên hay chuỗi; dấu phân cách hàng nghìn; ký tự Unicode; khoảng trắng đầu/cuối; múi giờ; dấu âm; giá trị null so với trường không xuất hiện.

Nếu cùng một dữ liệu được chuyển qua nhiều thành phần, hãy xác minh giá trị trước và sau chuyển đổi. Có thể dùng oracle độc lập, ví dụ tính lại tổng tiền bằng công thức đã được nghiệp vụ xác nhận, để phát hiện lỗi cùng xuất hiện trong phần tính và phần kiểm tra.

## 4. Chọn kỹ thuật theo điều kiện nghiệp vụ và tương tác

### 4.1. Bảng quyết định: lỗi do tổ hợp điều kiện

Bảng quyết định phù hợp khi hành động phụ thuộc vào nhiều điều kiện. Ví dụ, mức giảm giá phụ thuộc vào tổng tiền, trạng thái mã và hạng thành viên:

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| Tổng tiền đạt 1.000.000 đồng? | Có | Có | Không | Có | Có |
| Mã giảm giá còn hiệu lực? | Có | Không | Có | Có | Có |
| Mã áp dụng cho sản phẩm trong đơn? | Có | — | — | Không | Có |
| Hạng thành viên đủ điều kiện? | Có | — | — | — | Không |
| **Áp dụng giảm giá?** | Có | Không | Không | Không | Không |
| **Lý do từ chối (nếu có)** | — | Mã hết hạn/không hiệu lực | Không đạt ngưỡng | Mã không áp dụng cho đơn | Hạng không đủ điều kiện |

Ví dụ giả định này giúp phân biệt lỗi điều kiện đơn lẻ và lỗi ưu tiên giữa các điều kiện. Khi thiết kế bảng cho hệ thống thật, cần bổ sung các quy tắc như khách hàng có được dùng nhiều mã, mã có giới hạn số lượt hay không và hạng thành viên có làm thay đổi ngưỡng không. Các tổ hợp không thể xảy ra hoặc có cùng hành động có thể được rút gọn khi có căn cứ.

### 4.2. Pairwise và kiểm thử tổ hợp: lỗi tương tác giữa nhiều yếu tố

Một chức năng có thể nhận nhiều chiều dữ liệu: trình duyệt, hệ điều hành, phương thức thanh toán, loại khách hàng, loại sản phẩm, ngôn ngữ và trạng thái mạng. Kiểm tra mọi tổ hợp có thể rất tốn kém. Pairwise chọn tập test sao cho mọi cặp giá trị giữa hai yếu tố đều xuất hiện ít nhất một lần.

Ví dụ, trang thanh toán hỗ trợ ba trình duyệt, hai hệ điều hành và ba phương thức thanh toán. Kiểm tra toàn bộ cần 3 × 2 × 3 = 18 tổ hợp. Bộ pairwise có thể giảm số tổ hợp, nhưng số lượng thực tế phụ thuộc vào ràng buộc và cách sinh bộ dữ liệu.

Pairwise hữu ích khi nhiều lỗi xuất phát từ tương tác giữa hai yếu tố. Nó không bảo đảm phát hiện lỗi chỉ xảy ra khi ba hoặc nhiều yếu tố cùng kết hợp. Nếu có rủi ro đặc biệt, hãy thêm các tổ hợp bậc cao theo giả thuyết lỗi. Ví dụ, một lỗi chỉ xuất hiện khi trình duyệt cụ thể dùng phương thức thanh toán cụ thể trên mạng chậm cần test riêng.

Trước khi sinh tổ hợp, hãy xác định các kết hợp không hợp lệ. Không nên đưa vào bộ test một phương thức thanh toán không được hỗ trợ trên một loại đơn hàng nếu hệ thống không cho phép tình huống đó, trừ khi mục tiêu là xác minh hệ thống từ chối đúng.

### 4.3. Nguyên nhân-kết quả và phân tích tổ hợp

Biểu đồ nguyên nhân-kết quả giúp biểu diễn quan hệ logic giữa điều kiện đầu vào và kết quả. Nó hữu ích khi có nhiều điều kiện, phủ định, AND/OR hoặc phụ thuộc lẫn nhau. Từ biểu đồ, có thể tạo bảng quyết định và chọn các test đại diện.

Kỹ thuật tổ hợp nên được dùng khi có nhiều yếu tố đầu vào độc lập hoặc gần độc lập. Hãy chọn bậc kết hợp dựa trên lịch sử lỗi, kiến trúc và mức độ ảnh hưởng. Pairwise là một mức bao phủ, không phải bằng chứng rằng mọi tương tác đã được kiểm tra.

## 5. Chọn kỹ thuật theo trạng thái, trình tự và thời gian

### 5.1. Kiểm thử chuyển trạng thái: lỗi vòng đời

Khi kết quả phụ thuộc vào trạng thái hiện tại và lịch sử sự kiện, dùng mô hình trạng thái. Ví dụ, một đơn hàng có thể đi qua:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: Gửi đơn
    PENDING_PAYMENT --> PAID: Thanh toán thành công
    PENDING_PAYMENT --> CANCELLED: Người dùng hủy
    PENDING_PAYMENT --> EXPIRED: Hết hạn thanh toán
    PAID --> FULFILLING: Bắt đầu xử lý
    FULFILLING --> SHIPPED: Bàn giao vận chuyển
    SHIPPED --> DELIVERED: Giao thành công
    PAID --> REFUNDED: Hoàn tiền theo chính sách
```

Các dạng lỗi có thể gồm: đơn hàng chuyển sang `SHIPPED` khi chưa thanh toán, đơn đã hủy vẫn nhận xác nhận thanh toán, đơn đã giao lại chuyển về trạng thái chờ thanh toán, hoặc sự kiện đến trễ ghi đè trạng thái mới hơn.

Thiết kế test nên bao phủ trạng thái quan trọng, chuyển tiếp hợp lệ, chuyển tiếp không hợp lệ và chuỗi chuyển tiếp có rủi ro. Cần kiểm tra cả trạng thái cuối và tác động phụ như tồn kho, hóa đơn, thông báo và giao dịch thanh toán.

### 5.2. Kiểm thử theo kịch bản/use case: lỗi do trình tự nhiều bước

Kiểm thử theo kịch bản phù hợp với luồng người dùng hoặc quy trình liên hệ nhiều thành phần. Ví dụ: chọn sản phẩm, áp dụng mã, nhập địa chỉ, chọn giao hàng, thanh toán, nhận xác nhận. Kỹ thuật này phát hiện lỗi chỉ xuất hiện sau một chuỗi thao tác, chẳng hạn đổi địa chỉ sau khi tính phí vận chuyển nhưng hệ thống không tính lại tổng tiền.

Hãy thiết kế ít nhất các loại kịch bản:

- Luồng chính hoàn tất thành công.
- Luồng thay thế có điều kiện khác nhau.
- Luồng ngoại lệ như dữ liệu không hợp lệ hoặc dịch vụ từ chối.
- Luồng hủy, quay lại, thử lại hoặc tiếp tục sau gián đoạn.
- Luồng có vai trò khác nhau hoặc quyền khác nhau.

Không nên chỉ kiểm tra đường đi lý tưởng. Các lỗi thường xuất hiện khi người dùng quay lại bước trước, mở nhiều tab, gửi lại thao tác hoặc thay đổi dữ liệu giữa chừng.

### 5.3. Kiểm thử thời gian, sự kiện lặp và sự kiện đến sai thứ tự

Các hệ thống bất đồng bộ có thể nhận thông điệp trễ, lặp, thiếu hoặc sai thứ tự. Hãy thiết kế test cho những chuỗi như:

- Gửi yêu cầu thanh toán, timeout phía người dùng, sau đó gửi lại cùng mã yêu cầu.
- Nhận thông báo thanh toán thành công hai lần.
- Nhận thông báo thất bại sau khi đã nhận thành công.
- Nhận sự kiện hết hạn gần như đồng thời với sự kiện thanh toán.
- Dịch vụ ngoài phản hồi sau khi yêu cầu đã bị hủy.

Kiểm tra idempotency khi hợp đồng yêu cầu thao tác lặp không tạo thêm tác động. Kiểm tra thứ tự sự kiện khi hệ thống phải bảo toàn một thứ tự hoặc xử lý sự kiện cũ mà không làm hỏng trạng thái mới. Đối chiếu số giao dịch, số tiền, trạng thái và các sự kiện phát ra.

### 5.4. Kiểm thử đồng thời: lỗi tranh chấp và race condition

Kiểm thử đồng thời phù hợp khi nhiều yêu cầu có thể đọc hoặc cập nhật cùng một tài nguyên. Lỗi thường gặp là hai yêu cầu cùng đọc thấy chỗ còn trống rồi cùng ghi nhận giữ chỗ, hai thao tác cùng trừ tồn kho, hoặc hai lần thanh toán cùng vượt qua bước kiểm tra trạng thái.

Để tạo test có thể lặp lại, chuẩn bị nhiều yêu cầu từ các người dùng khác nhau cùng nhắm đến một tài nguyên và dùng một điểm đồng bộ để chúng bắt đầu gần như cùng lúc. Ví dụ, gửi 10 yêu cầu từ 10 người dùng để giữ một chỗ cuối cùng. Kết quả mong đợi theo quy tắc “một chỗ chỉ có một chủ thể giữ” là đúng một yêu cầu được chấp nhận; các yêu cầu còn lại bị từ chối hoặc nhận kết quả đã được quy định. Kiểm tra trạng thái cuối, số bản ghi giữ chỗ hiệu lực và số lượng tồn kho.

Với thanh toán, thử hai yêu cầu cùng mã idempotency và hai yêu cầu có mã khác nhau nếu hợp đồng cho phép. Xác minh số lần ghi nợ thực tế, số giao dịch được ghi nhận và trạng thái đơn hàng. Có thể lặp lại test với các thứ tự hoàn tất khác nhau để tăng khả năng phát hiện lỗi phụ thuộc lịch thực thi. Không nên dựa vào một lần chạy thành công để kết luận đã loại trừ race condition.

## 6. Chọn kỹ thuật theo cấu trúc mã và luồng dữ liệu

Khi có quyền truy cập mã nguồn và mục tiêu là tìm lỗi trong cấu trúc nội bộ, dùng kỹ thuật hộp trắng để chọn đường thực thi.

| Dạng lỗi cấu trúc | Kỹ thuật phù hợp | Câu hỏi kiểm tra |
|---|---|---|
| Câu lệnh quan trọng chưa chạy | Statement coverage | Câu lệnh cập nhật hoặc xử lý lỗi đã được thực thi chưa? |
| Một nhánh xử lý bị bỏ sót | Branch/decision coverage | Mỗi kết quả đúng và sai của quyết định đã được thực thi chưa? |
| Điều kiện con xử lý sai | Condition coverage | Mỗi điều kiện nguyên tử đã nhận cả đúng và sai chưa? |
| Điều kiện con không tác động độc lập như mong muốn | MC/DC | Mỗi điều kiện có thể tự làm thay đổi kết quả quyết định khi giữ các điều kiện khác phù hợp không? |
| Đường đi hoặc vòng lặp sai | Path/basis-path và kiểm thử vòng lặp | Các đường đi quan trọng và trường hợp lặp 0, 1, nhiều lần đã được kiểm tra chưa? |
| Biến được gán hoặc dùng sai | Data-flow testing | Giá trị được khởi tạo, cập nhật và sử dụng đúng trên các đường đi không? |
| Lỗi logic bị test bỏ qua | Mutation testing để đánh giá bộ test | Khi tạo một thay đổi nhỏ có chủ đích trong mã, test có phát hiện không? |

Bao phủ mã cho biết phần cấu trúc nào đã được chạy; nó không tự chứng minh kết quả đúng. Mutation testing cũng không phải cách thay thế việc thiết kế test từ yêu cầu. Nó giúp đánh giá liệu bộ test có nhạy với một số thay đổi sai có chủ đích hay không. Hãy xác minh kết quả đầu ra và trạng thái nghiệp vụ song song với chỉ số bao phủ.

## 7. Chọn kỹ thuật theo lỗi vận hành và khả năng phục hồi

Một hệ thống có thể đúng trong điều kiện lý tưởng nhưng sai khi dịch vụ ngoài chậm, mạng gián đoạn hoặc tài nguyên cạn kiệt. Với các rủi ro này, cần chủ động tạo điều kiện lỗi trong môi trường kiểm thử được kiểm soát.

### 7.1. Fault injection

Fault injection chủ động tạo lỗi ở một thành phần hoặc kết nối, ví dụ:

- Làm dịch vụ thanh toán trả timeout hoặc lỗi 5xx.
- Ngắt kết nối mạng sau khi yêu cầu đã được gửi nhưng trước khi người dùng nhận phản hồi.
- Trả về dữ liệu thiếu trường hoặc sai định dạng từ dịch vụ phụ thuộc.
- Làm chậm phản hồi để kiểm tra timeout và retry.
- Làm một dịch vụ tạm thời không khả dụng rồi khôi phục.

Mục tiêu là xác minh hệ thống giữ được tính nhất quán, thông báo đúng, thử lại an toàn và phục hồi theo chính sách. Ví dụ, timeout không được khiến đơn hàng vừa báo thất bại vừa bị trừ tiền; khi thử lại, hệ thống không được tạo giao dịch thứ hai nếu yêu cầu có cùng mã idempotency.

### 7.2. Kiểm thử phục hồi và tính nhất quán

Sau khi lỗi được loại bỏ, kiểm tra hệ thống có trở lại trạng thái hợp lệ không. Xác minh tác vụ đang chờ được xử lý, dữ liệu không bị nhân đôi, giao dịch không bị bỏ quên và người dùng có thể tiếp tục hoặc nhận hướng dẫn rõ ràng.

Không chỉ kiểm tra thông báo lỗi. Cần quan sát trạng thái đơn hàng, số dư, giao dịch, tồn kho, hàng đợi và các sự kiện phát ra ở mức phù hợp. Nếu một thao tác nhiều bước không thể hoàn tất nguyên tử, xác minh cơ chế bù trừ hoặc trạng thái trung gian theo thiết kế.

### 7.3. Kiểm thử bảo mật theo rủi ro

Khi rủi ro liên quan đến quyền truy cập hoặc dữ liệu nhạy cảm, hãy kết hợp bảng quyết định quyền với các tình huống vượt ranh giới tin cậy. Có thể lập ma trận vai trò, tài nguyên và hành động; kiểm tra người dùng không có quyền, quyền hết hiệu lực, truy cập chéo tài khoản và thay đổi định danh tài nguyên trong yêu cầu.

Kỹ thuật phù hợp phụ thuộc vào dạng lỗi: bảng quyết định giúp bao phủ tổ hợp quyền; kiểm thử theo kịch bản giúp phát hiện lỗ hổng trong quy trình; kiểm thử thăm dò giúp tìm hành vi bất thường; kiểm thử bảo mật chuyên biệt xác minh các lớp tấn công. Ưu tiên cao cho lỗi có thể làm lộ dữ liệu, thay đổi giao dịch trái phép hoặc vượt qua kiểm soát truy cập.

### 7.4. Dự đoán lỗi, checklist và kiểm thử thăm dò

Khi yêu cầu chưa mô tả hết cách người dùng có thể thao tác hoặc lịch sử lỗi cho thấy các tình huống khó đoán, hãy dùng kinh nghiệm để tạo thêm giả thuyết. Ví dụ với thanh toán: người dùng mở hai tab, quay lại trang sau khi thanh toán, gửi lại thao tác khi trình duyệt đứng, đổi giỏ hàng trong lúc đang thanh toán hoặc đóng trình duyệt ngay sau khi xác nhận.

Checklist giúp rà soát có hệ thống các điểm thường bị bỏ sót: dữ liệu rỗng và sai định dạng, ngưỡng, quyền, gửi lặp, timeout, thông báo đến trễ, phục hồi và dữ liệu sau khi hủy. Kiểm thử thăm dò cho phép điều chỉnh bước tiếp theo theo dấu hiệu vừa quan sát. Mỗi phiên nên có mục tiêu rõ, phạm vi và thời lượng; ghi lại dữ liệu, thao tác, kết quả và bằng chứng. Khi phát hiện lỗi, chuyển tình huống đó thành test hồi quy có thể tái tạo.

Kinh nghiệm tạo ra giả thuyết, không tự quyết định chính sách sản phẩm. Nếu chưa có oracle, ghi câu hỏi cần xác nhận với người sở hữu nghiệp vụ hoặc hợp đồng tích hợp.

## 8. Kết hợp kỹ thuật trong một ví dụ thanh toán

Xét yêu cầu minh họa: đơn hàng được thanh toán một lần; khi thanh toán thành công, đơn chuyển sang `PAID`; nếu dịch vụ thanh toán timeout, người dùng có thể thử lại; cùng một mã yêu cầu không được tạo giao dịch trùng. Có thể xây dựng ma trận như sau:

| Giả thuyết lỗi | Kỹ thuật | Dữ liệu hoặc chuỗi hành động | Bằng chứng cần kiểm tra |
|---|---|---|---|
| Số tiền sai tại ngưỡng giảm giá | Giá trị biên | Tổng tiền ngay dưới, đúng tại và ngay trên ngưỡng | Tổng tiền, chiết khấu và số tiền gửi sang cổng thanh toán |
| Mã giảm giá kết hợp sai với hạng thành viên | Bảng quyết định | Các tổ hợp mã còn hiệu lực, hạng và điều kiện đơn hàng | Quyết định áp dụng và lý do từ chối |
| Hai yêu cầu cùng thanh toán được chấp nhận | Kiểm thử đồng thời và bất biến dữ liệu | Cùng đơn hàng, cùng hoặc khác mã yêu cầu, gửi gần đồng thời | Số giao dịch và tổng số tiền bị ghi nhận |
| Đơn hàng nhận sự kiện sai trạng thái | Chuyển trạng thái | Gửi thanh toán thành công sau khi đơn đã hủy | Trạng thái cuối, giao dịch và hành động bù trừ |
| Gửi lại sau timeout tạo giao dịch thứ hai | Kịch bản, kiểm thử idempotency, fault injection | Gửi yêu cầu, làm mất phản hồi, gửi lại cùng mã | Chỉ một giao dịch có hiệu lực; trạng thái nhất quán |
| Nhánh xử lý timeout chưa được kiểm tra | Branch coverage và kiểm thử lỗi tích hợp | Làm dịch vụ trả timeout, lỗi và phản hồi chậm | Nhánh xử lý lỗi chạy; kết quả nghiệp vụ đúng |
| Vai trò không được phép có thể xem hóa đơn | Bảng quyết định quyền, kiểm thử bảo mật | Các vai trò truy cập hóa đơn của tài khoản khác | Yêu cầu bị từ chối; không lộ dữ liệu |

Ma trận giúp nhìn thấy khoảng trống: nếu chỉ có test giá trị biên, nhóm chưa kiểm tra gửi lại sau timeout; nếu chỉ có test trạng thái, nhóm chưa chắc đã kiểm tra tổ hợp quyền hoặc lỗi chuyển đổi tiền. Hãy chọn tập test bao phủ các cơ chế lỗi có ý nghĩa với hệ thống.

## 9. Ưu tiên test theo rủi ro

Không phải mọi test đều có mức ưu tiên như nhau. Khi thời gian hoặc môi trường hạn chế, nhóm cần kiểm tra trước những lỗi có khả năng xảy ra và hậu quả lớn.

### 9.1. Đánh giá rủi ro

Một cách đơn giản là đánh giá hai chiều:

- **Khả năng xảy ra:** mức độ dễ xuất hiện dựa trên độ phức tạp, thay đổi gần đây, lịch sử lỗi, tần suất sử dụng và số lượng tích hợp.
- **Mức độ ảnh hưởng:** thiệt hại nếu lỗi xảy ra, xét đến người dùng, dữ liệu, tài chính, bảo mật, vận hành, pháp lý và uy tín.

Có thể dùng ma trận định tính:

| Khả năng xảy ra / Ảnh hưởng | Thấp | Trung bình | Cao |
|---|---|---|---|
| Thấp | Thấp | Trung bình | Cao |
| Trung bình | Trung bình | Cao | Rất cao |
| Cao | Cao | Rất cao | Rất cao |

Ma trận chỉ hỗ trợ thảo luận và sắp xếp. Nhóm cần ghi lý do cho mức đánh giá, không nên xem màu hoặc điểm số là sự thật tuyệt đối. Rủi ro bảo mật, an toàn, pháp lý hoặc mất dữ liệu có thể cần ưu tiên cao dù xác suất được đánh giá thấp.

### 9.2. Các yếu tố làm tăng ưu tiên

- Chức năng được sử dụng thường xuyên hoặc nằm trên luồng doanh thu chính.
- Lỗi có thể gây mất tiền, mất dữ liệu, truy cập trái phép hoặc gián đoạn diện rộng.
- Thành phần vừa được thay đổi, có độ phức tạp cao hoặc có lịch sử lỗi.
- Có nhiều dịch vụ, giao thức hoặc nhóm sở hữu tham gia.
- Lỗi khó phát hiện sau khi phát hành hoặc khó khôi phục.
- Có ranh giới thời gian, đồng thời hoặc trạng thái trung gian dễ phát sinh lỗi.
- Yêu cầu có tính bắt buộc về bảo mật, quyền riêng tư hoặc tuân thủ.

### 9.3. Xếp thứ tự thực thi

Một cách sắp xếp thực tế:

1. Kiểm tra luồng chính và các bất biến quan trọng để xác nhận chức năng nền tảng hoạt động.
2. Kiểm tra lỗi có ảnh hưởng nghiêm trọng: giao dịch trùng, sai quyền, mất dữ liệu, sai số tiền hoặc bỏ qua trạng thái bảo vệ.
3. Kiểm tra ranh giới và tổ hợp điều kiện ở các quy tắc trọng yếu.
4. Kiểm tra lỗi tích hợp, timeout, retry, sự kiện trễ và phục hồi.
5. Mở rộng sang tổ hợp ít gặp, khác biệt môi trường và các trường hợp thăm dò.

Thứ tự này cần điều chỉnh theo bối cảnh. Một thay đổi nhỏ trong kiểm soát quyền có thể khiến test bảo mật phải chạy đầu tiên; một bản phát hành chỉ sửa logic tính phí có thể cần ưu tiên test tính toán và giá trị biên.

## 10. Viết test case tập trung vào khả năng phát hiện lỗi

Một test case tốt cần mô tả rõ lỗi mà nó có thể phát hiện. Cấu trúc tối thiểu gồm:

- **ID và mục tiêu:** mã duy nhất, mô tả dạng lỗi hoặc quy tắc cần xác minh.
- **Liên kết:** yêu cầu, rủi ro hoặc giả thuyết lỗi liên quan.
- **Kỹ thuật:** cách chọn dữ liệu hoặc đường đi và lý do chọn.
- **Tiền điều kiện:** trạng thái, dữ liệu, quyền và môi trường.
- **Đầu vào và bước thực hiện:** giá trị cụ thể, thứ tự thao tác, thời điểm hoặc cách tạo lỗi.
- **Kết quả mong đợi:** phản hồi, trạng thái cuối, dữ liệu và tác động phụ.
- **Bằng chứng:** log, mã giao dịch, bản ghi hoặc quan sát đủ để kết luận.
- **Ưu tiên:** mức rủi ro và lý do.

Ví dụ test case cho giả thuyết gửi lại thanh toán sau timeout:

| Thuộc tính | Nội dung |
|---|---|
| ID | TC-PAY-RETRY-001 |
| Mục tiêu | Phát hiện giao dịch thanh toán bị ghi nhận hai lần sau timeout và gửi lại |
| Rủi ro | Khách hàng bị trừ tiền hai lần cho cùng đơn hàng |
| Kỹ thuật | Kịch bản, fault injection và kiểm tra idempotency |
| Tiền điều kiện | Đơn hàng đang chờ thanh toán; cổng thanh toán test có thể giả lập timeout; có mã yêu cầu duy nhất |
| Dữ liệu | Đơn hàng O-100; số tiền 500.000 đồng; mã yêu cầu PAY-100 |
| Bước thực hiện | Gửi thanh toán PAY-100; làm mất phản hồi sau khi cổng đã xử lý; gửi lại PAY-100; truy vấn trạng thái giao dịch |
| Kết quả mong đợi | Chỉ một lần ghi nợ có hiệu lực ở cổng thanh toán và một giao dịch được ghi nhận nội bộ; đơn hàng có trạng thái nhất quán; tổng tiền là 500.000 đồng |
| Bằng chứng | Mã giao dịch phía cổng thanh toán và hệ thống nội bộ, số tiền, số lần ghi nợ, trạng thái đơn và phản hồi của lần thử lại |
| Ưu tiên | Cao vì có thể gây thiệt hại tài chính trực tiếp |

Test này có thể phát hiện lỗi trùng giao dịch, nhưng chưa chứng minh mọi loại retry đều đúng. Cần thêm trường hợp retry sau khi yêu cầu chưa đến cổng thanh toán, retry với mã khác, thông báo lặp và thông báo đến sai thứ tự nếu các tình huống đó nằm trong phạm vi rủi ro.

## 11. Đánh giá hiệu quả của lựa chọn kỹ thuật

Sau khi chạy test, đánh giá xem kỹ thuật có tạo ra bằng chứng hữu ích hay không:

- Test có thực sự kích hoạt điều kiện hoặc đường đi dự kiến không?
- Kết quả mong đợi có được xác định từ yêu cầu hoặc chính sách đã xác nhận không?
- Test có phát hiện lỗi cụ thể, hay chỉ chứng minh thao tác không bị lỗi kỹ thuật?
- Có dữ liệu hoặc điều kiện nào chưa được bao phủ trong cùng nhóm rủi ro không?
- Test có lặp lại ổn định và đủ bằng chứng để điều tra không?
- Khi yêu cầu hoặc mã thay đổi, có thể xác định test nào cần chạy lại không?

Khi một lỗi được phát hiện, hãy ghi lại dạng lỗi, nguyên nhân gốc, điều kiện kích hoạt và test hồi quy. Dùng thông tin đó để cập nhật checklist, giả thuyết lỗi và mức ưu tiên cho các lần kiểm thử sau. Một lỗi thực tế là dữ liệu giúp cải thiện lựa chọn kỹ thuật trong tương lai.

Không nên dùng riêng số lượng test, tỷ lệ pass hoặc phần trăm bao phủ mã để kết luận chất lượng. Các chỉ số này cần được đọc cùng mức rủi ro đã kiểm tra, dạng lỗi đã phát hiện, độ ổn định của test và những khoảng trống còn lại.

## 12. Những nhầm lẫn thường gặp

**“Một kỹ thuật tốt có thể phát hiện mọi lỗi.”** Mỗi kỹ thuật nhắm đến một cơ chế lỗi hoặc dạng đầu vào nhất định. Cần kết hợp nhiều kỹ thuật theo rủi ro.

**“Pairwise nghĩa là đã kiểm tra mọi tổ hợp.”** Pairwise bảo đảm các cặp giá trị theo thiết kế được xuất hiện, không bảo đảm mọi tổ hợp ba chiều trở lên hoặc mọi quy tắc nghiệp vụ đều được kiểm tra.

**“100% branch coverage nghĩa là chức năng đúng.”** Bao phủ nhánh chỉ cho biết các kết quả quyết định đã được thực thi. Kết quả nghiệp vụ, dữ liệu biên, tổ hợp điều kiện và hành vi tích hợp vẫn cần được xác minh.

**“Test âm tính chỉ cần kiểm tra mã lỗi.”** Cần xác minh trạng thái không bị thay đổi trái phép, không phát sinh giao dịch phụ và không làm lộ dữ liệu.

**“Lỗi hiếm thì có thể bỏ qua.”** Tần suất thấp không đồng nghĩa rủi ro thấp. Một lỗi hiếm nhưng gây mất tiền hoặc vượt quyền có thể cần ưu tiên rất cao.

**“Có thể tự suy ra mọi kết quả từ kinh nghiệm.”** Kinh nghiệm tạo giả thuyết. Quy tắc chưa rõ cần được xác nhận trước khi trở thành oracle.

## 13. Tự kiểm tra kiến thức

1. Một trường số lượng cho phép từ 1 đến 20. Kỹ thuật nào phù hợp để phát hiện lỗi ở giới hạn và nên chọn các giá trị nào?
2. Giá trị giảm giá phụ thuộc vào tổng tiền, hạng thành viên và trạng thái mã. Kỹ thuật nào giúp bao phủ các tổ hợp điều kiện?
3. Một đơn hàng nhận thông báo thanh toán thành công sau khi đã bị hủy. Nên dùng mô hình hoặc kỹ thuật nào để xác minh hành vi?
4. Một ứng dụng hỗ trợ nhiều trình duyệt, hệ điều hành và phương thức thanh toán. Khi số tổ hợp lớn, pairwise giúp gì và không bảo đảm điều gì?
5. Dịch vụ thanh toán đã xử lý yêu cầu nhưng phản hồi bị mất. Cần thiết kế test thế nào để phát hiện giao dịch trùng?
6. Vì sao rủi ro mất dữ liệu có thể được ưu tiên cao dù khả năng xảy ra được đánh giá thấp?

**Gợi ý trả lời:**

1. Dùng phân tích giá trị biên; kiểm tra 0, 1, 2, 19, 20 và 21 nếu miền hợp lệ là từ 1 đến 20.
2. Dùng bảng quyết định hoặc biểu đồ nguyên nhân-kết quả; xác định tổ hợp điều kiện và hành động mong đợi.
3. Dùng kiểm thử chuyển trạng thái và kiểm thử sự kiện đến trễ; xác minh đơn không quay lại trạng thái được xác nhận trái phép và kiểm tra tác động thanh toán.
4. Pairwise giảm số test bằng cách bảo đảm mọi cặp giá trị giữa các yếu tố xuất hiện; nó không bảo đảm phát hiện lỗi chỉ xuất hiện ở tổ hợp ba yếu tố trở lên.
5. Dùng kịch bản kết hợp fault injection và kiểm tra idempotency; gửi lại cùng mã yêu cầu và xác minh chỉ có một giao dịch có hiệu lực.
6. Vì hậu quả có thể nghiêm trọng, khó khôi phục hoặc ảnh hưởng nhiều người dùng; ưu tiên phải xét cả khả năng và mức độ ảnh hưởng.

## 14. Ghi nhớ khi chọn kỹ thuật

- Xác định dạng lỗi và cơ chế có thể gây lỗi trước khi chọn kỹ thuật.
- Dùng phân lớp cho nhóm dữ liệu, giá trị biên cho ngưỡng, bảng quyết định cho điều kiện kết hợp và chuyển trạng thái cho hành vi phụ thuộc lịch sử.
- Dùng pairwise để giảm tổ hợp, nhưng bổ sung tổ hợp bậc cao khi rủi ro yêu cầu.
- Dùng kịch bản cho quy trình nhiều bước, hộp trắng cho cấu trúc mã và fault injection cho lỗi vận hành.
- Xác định oracle, trạng thái cuối và tác động phụ để test có thể kết luận.
- Ưu tiên theo khả năng xảy ra, mức độ ảnh hưởng, độ khó phục hồi và yêu cầu tuân thủ.
- Ghi lại lỗi thực tế và cập nhật test hồi quy, checklist cùng giả thuyết lỗi.
