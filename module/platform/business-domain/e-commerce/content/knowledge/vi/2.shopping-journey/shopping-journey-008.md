# Liên kết thông báo cho khách với thay đổi thực tế của giao dịch

> Thông báo phải phản ánh một kết quả nghiệp vụ có bằng chứng, đúng dòng hàng, số tiền và thời điểm, chứ không chỉ phản ánh việc hệ thống vừa nhận một yêu cầu. Nguyên tắc cốt lõi là tách ba việc: giao dịch đã thay đổi, hệ thống đã gửi tin và khách đã biết tin; không dùng bằng chứng của việc này thay cho việc kia.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Ánh xạ thông báo cho khách với thay đổi được xác nhận của đơn, từng dòng hàng, khoản thu, khoản hoàn và lô giao.
- Xác định dữ kiện, bằng chứng và phạm vi cần có trước khi dùng các từ “đã chấp nhận”, “đã thu”, “đã giao” hoặc “đã hoàn”.
- Thiết kế nội dung khi đơn giao nhiều phần, yêu cầu được gửi lại, thông báo đến sai thứ tự hoặc kết quả tiền chưa rõ.
- Viết tiêu chí nghiệm thu để việc gửi tin không tạo thêm đơn, giữ hàng, thu tiền hoặc hoàn tiền và không che giấu nghĩa vụ còn mở.

## 1. Một thông báo đang xác nhận điều gì?

Trong thương mại điện tử, nhiều hành động xảy ra gần nhau nhưng không có cùng ý nghĩa. Khách nhấn đặt hàng, hệ thống nhận yêu cầu, kho giữ hàng, đơn được chấp nhận và cổng xác nhận thu tiền có thể là những mốc khác nhau. Gọi tất cả là “đặt hàng thành công” làm khách không biết cửa hàng đã hứa điều gì.

Cần phân biệt ba lớp bằng chứng:

| Lớp | Câu hỏi cần trả lời | Ví dụ bằng chứng | Không được suy ra |
|---|---|---|---|
| Kết quả nghiệp vụ | Điều gì đã thực sự thay đổi trong giao dịch? | Dòng L1 được giữ 2 chiếc; khoản thu PAY-41 đã được xác nhận | Khách đã nhận email hoặc đã đọc |
| Việc chuyển thông báo | Hệ thống đã làm gì với tin cần gửi? | Đã lập tin; dịch vụ gửi đã tiếp nhận; gửi thất bại | Hàng đã giao, tiền đã thu hoặc khách chắc chắn đã biết |
| Việc khách tiếp nhận | Có bằng chứng khách đã xem hoặc xác nhận gì? | Khách mở trang trạng thái sau đăng nhập; chủ động xác nhận đã nhận đúng phần hàng | Khách đồng ý với mọi thay đổi giá hoặc việc mở trang tự là bằng chứng nhận đủ hàng |

Một email gửi thành công không làm khoản hoàn từ “đang xử lý” thành “hoàn thành”. Ngược lại, khoản hoàn đã hoàn thành vẫn là kết quả nghiệp vụ đó dù email bị trả lại. Hệ thống cần giải quyết lỗi liên lạc, không sửa ngược lịch sử tiền để làm trạng thái khớp với email.

### 1.1. Đặt tên theo kết quả, không theo cảm giác thành công

| Cách viết dễ gây hiểu nhầm | Cách diễn đạt có căn cứ hơn |
|---|---|
| “Đặt hàng thành công” ngay khi nhận thao tác | “Đã nhận yêu cầu R-41; chúng tôi đang kiểm tra điều kiện của giỏ hàng” |
| “Thanh toán thành công” khi khách quay về từ trang thanh toán | “Đang xác minh kết quả thanh toán cho O-41” nếu chưa có kết quả thu được đối chiếu |
| “Đơn đang giao” khi kho mới in nhãn | “Đang chuẩn bị kiện PA” nếu hàng chưa được bàn giao cho vận chuyển |
| “Đã giao đơn” khi chỉ một kiện có kết quả | “Đã ghi nhận giao kiện PA gồm 2 Bình P; kiện PB chưa hoàn tất” |
| “Bạn đã nhận tiền” khi mới duyệt yêu cầu hoàn | “Yêu cầu hoàn 225.000 đồng đã được duyệt; giao dịch hoàn chưa hoàn thành” |

Không cần gửi một tin riêng cho mọi thao tác kỹ thuật. Có thể chỉ hiển thị một số mốc trong trang trạng thái. Điều bắt buộc là mỗi thông điệp được hiển thị hoặc gửi ra đều có nghĩa rõ ràng và không vượt quá bằng chứng hiện có.

## 2. Lập hợp đồng thông báo từ sự kiện nghiệp vụ

“Hợp đồng thông báo” trong bài là tập quy tắc xác định **khi nào được nói gì, nói về phần nào và khách cần làm gì tiếp**. Đây là sản phẩm phân tích nghiệp vụ, không phải yêu cầu bắt buộc dùng một công nghệ gửi tin cụ thể.

### 2.1. Bảng ánh xạ phải có trước mẫu câu

| Thay đổi được xác nhận | Phạm vi thực tế | Điều kiện để thông báo | Điều khách cần biết | Điều không được hứa |
|---|---|---|---|---|
| Yêu cầu đặt được tiếp nhận | Một ý định đặt có mã nhận diện | Yêu cầu đã được ghi nhận và có thể tra cứu theo mã | Đã nhận; đang kiểm tra hoặc đang xử lý | Đã chắc chắn có hàng hoặc đã thu tiền |
| Đơn được chấp nhận | Đơn và các dòng được cam kết theo chính sách | Hoàn tất các điều kiện chấp nhận của cửa hàng; lưu được giá, lượng và quyền lợi đã chốt | Mã đơn, phần được chấp nhận, tổng phải trả, việc tiếp theo | Mọi dòng đã giao; mọi khoản đã thu |
| Giữ hàng thất bại | Đúng dòng hoặc nhóm phải chốt cùng nhau | Có kết quả kiểm tra/giữ hàng hợp lệ | Dòng không đáp ứng; lựa chọn tiếp theo và tác động giá nếu có | Tự thay SKU, tự đổi ưu đãi rồi coi khách đã đồng ý |
| Khoản thu được xác nhận | Một giao dịch thu của đơn | Đối chiếu đúng mã, số tiền, tiền tệ và kết quả có thẩm quyền | Đã ghi nhận khoản thu nào; đơn còn nghĩa vụ hàng gì | Hàng đã được giao hoặc tiền đã về tài khoản quyết toán của cửa hàng |
| Kiện được bàn giao | Kiện cùng dòng và lượng trong kiện | Có bằng chứng bàn giao theo quy trình đã thống nhất | Giao phần nào; cách theo dõi | Khách đã nhận hàng |
| Phần hàng được ghi nhận đã giao | Dòng, phần lượng hoặc kiện đủ căn cứ | Có bằng chứng đạt điều kiện “đã giao” của mô hình | Phần đã giao và phần còn lại | Khách đã nhận đủ toàn đơn khi còn phần chưa rõ |
| Yêu cầu trả được chấp nhận | Đúng lượng của đúng dòng | Có quyết định hợp lệ và còn quyền trả | Phần được nhận trả; việc khách cần làm | Đã nhận lại hàng, đã nhập hàng bán được hoặc đã hoàn tiền |
| Giao dịch hoàn được khởi tạo | Khoản hoàn gắn nghĩa vụ được duyệt | Có mã theo dõi khoản hoàn và số tiền hợp lệ | Đang xử lý bao nhiêu; theo phương thức nào | Khách đã nhận tiền |
| Khoản hoàn được xác nhận hoàn thành | Đúng giao dịch hoàn | Có kết quả hoàn thành hợp lệ, không chỉ xác nhận đã nhận lệnh | Kết quả khoản hoàn và cách kiểm tra tiếp | Đã ghi có trên phía khách nếu nguồn hiện có không chứng minh điều đó |
| Kết quả phát sinh ngoại lệ | Phần lượng hoặc khoản tiền bị ảnh hưởng | Có xung đột, thất bại hoặc chưa rõ cần theo dõi | Việc còn mở; mã theo dõi; hành động cần thiết | Một thời hạn hoặc kết quả chưa được xác nhận |

Các điều kiện “đơn được chấp nhận” và “đã giao” phải do mô hình kinh doanh chốt rõ. Không lấy một nhãn của nền tảng làm định nghĩa cho mọi cửa hàng. Ví dụ, có mô hình tạo đơn chờ kiểm tra trước khi cam kết bán; khi đó thông báo tạo mã đơn không được biến thành lời hứa chắc chắn đáp ứng.

### 2.2. Hồ sơ tối thiểu để kiểm chứng một tin

Thông tin dùng nội bộ để giải thích một thông báo có thể gồm:

| Nhóm dữ kiện | Nội dung cần giữ | Tác dụng |
|---|---|---|
| Nhận diện | Mã sự kiện nghiệp vụ, mã đơn, mã giao dịch hoặc mã kiện liên quan | Không gộp nhầm hai khoản hoàn hoặc hai đợt giao |
| Phạm vi | Mã dòng, SKU/biến thể, số lượng, thành phần tiền bị tác động | Không biến trả 1 chiếc thành trả cả dòng 2 chiếc |
| Căn cứ | Nguồn xác nhận, kết quả, thời điểm xảy ra và thời điểm tiếp nhận | Phân biệt tin mới với sự kiện cũ đến muộn |
| Bản giá đã chốt | Tiền thực trả của phần hàng, phân bổ ưu đãi, phí và chính sách liên quan | Giải thích khoản thu hoặc hoàn mà không dùng giá hiện tại |
| Liên lạc | Người nhận hợp lệ, kênh, loại thông báo, phiên bản nội dung | Gửi đúng người, đúng ngôn ngữ và truy lại câu đã gửi |
| Theo dõi gửi | Mã tin, lần thử, kết quả gửi, lý do lỗi nếu có | Thử gửi lại mà không xử lý lại nghiệp vụ |

Không phải mọi trường nội bộ đều được đưa vào tin cho khách. Mã giao dịch bí mật, thông tin thanh toán đầy đủ, dữ liệu khách khác hoặc ghi chú nội bộ không phải nội dung thông báo. Một mã đơn để nhận biết cùng đường dẫn được bảo vệ phù hợp thường hữu ích hơn việc đổ toàn bộ dữ liệu giao dịch vào SMS.

## 3. Giữ thông báo nhất quán với từng dòng hàng, tiền và ưu đãi

### 3.1. Đơn tổng phải nói rõ phần nào đã thay đổi

Một đơn có thể có dòng đã giao, dòng đang chuẩn bị và một khoản hoàn đang chờ. Nhãn “đơn hoàn tất” không thể thay thế bản mô tả các nghĩa vụ này.

Khi nhận sự kiện của một phần đơn, cần xác định:

1. Đúng dòng và biến thể nào được tác động?
2. Tác động bao nhiêu đơn vị, có trùng phần lượng đã xử lý không?
3. Có khoản tiền nào đã thay đổi hay chỉ thay đổi hàng?
4. Có phần nào khác vẫn giữ cam kết cũ?
5. Khách cần hành động hay chỉ cần được biết?

Ví dụ, một dòng mua 2 Bình P đã giao đủ, sau đó chấp nhận trả 1 bình. Thông báo cần nói “chấp nhận trả 1/2 Bình P”, không nói “đơn đã hủy”. Chiếc còn lại vẫn có lịch sử đã giao và được xét quyền lợi theo chính sách của chính chiếc đó.

### 3.2. Số tiền trong tin phải nối được về bản chốt

Trước khi gửi thông báo hoàn, đối chiếu ít nhất ba phần:

- **Quyền được hoàn:** phần hàng và thành phần tiền nào được chấp nhận hoàn theo tình huống?
- **Giới hạn còn có thể hoàn:** đã hoàn bao nhiêu, còn nghĩa vụ hoàn nào đang xử lý hoặc đã dành số tiền để xử lý?
- **Kết quả thực hiện:** mới duyệt, đã khởi tạo, chưa rõ, thất bại hay đã được xác nhận hoàn thành?

Giảm giá phân bổ vào dòng thường làm tiền hoàn khác giá niêm yết. Mẫu tin phải dùng số tiền đã xác định cho đúng phần lượng, không lấy giá SKU đang hiển thị ngày gửi tin. Nếu chính sách yêu cầu tính lại ưu đãi khi trả một phần, thông báo phải giải thích kết quả theo chính sách đó; không mặc định mọi cửa hàng đều giữ hoặc đều thu hồi ưu đãi.

Phí giao cũng là thành phần riêng. Trả một trong hai sản phẩm không tự chứng minh khách được hoàn một nửa tổng đơn, nhất là khi phí giao đã thực hiện và chính sách ví dụ không hoàn khoản đó.

### 3.3. Thông báo không phải là cách xin chấp thuận ngầm

Trước khi chấp nhận đơn, nếu SKU cuối không giữ được khiến giỏ còn lại mất mã ưu đãi, khách cần thấy **giỏ sửa đổi và tổng tiền mới** theo luồng xác nhận. Gửi email “giá đã đổi” không tự tạo sự đồng ý với giá mới.

Sau khi đã có cam kết, yêu cầu tăng tiền hoặc thay hàng cần đi theo quy tắc thay đổi đã được xác định. Một tin chứa nút “Xem đơn” không đồng nghĩa khách đã chấp thuận thay đổi chỉ vì họ mở đường dẫn. Phải tách thông báo để biết, yêu cầu quyết định và hành động chấp thuận có bằng chứng.

## 4. Tách vòng đời nghiệp vụ khỏi vòng đời gửi tin

Sơ đồ dưới thể hiện điểm phân tách quan trọng: chỉ sau khi có thay đổi hợp lệ mới lập thông báo; việc chuyển tin được theo dõi riêng.

```mermaid
flowchart TD
    A["Nhận sự kiện gắn đơn và phạm vi"] --> B{"Bằng chứng đủ và đúng phạm vi?"}
    B -->|"Chưa"| C["Giữ kết quả cần xác minh"]
    B -->|"Đủ"| D["Ghi nhận thay đổi nghiệp vụ duy nhất"]
    D --> E["Chọn thông báo theo loại thay đổi"]
    E --> F{"Tin còn phù hợp với tiến độ hiện tại?"}
    F -->|"Không"| G["Bỏ tin cũ hoặc thay bằng tin tổng hợp có căn cứ"]
    F -->|"Có"| H["Lập nội dung cho đúng người và đúng phần đơn"]
    H --> I["Gửi qua kênh được phép"]
    I --> J{"Kết quả chuyển tin?"}
    J -->|"Lỗi hoặc chưa rõ"| K["Theo dõi và thử gửi lại cùng ý nghĩa thông báo"]
    K --> F
    J -->|"Được tiếp nhận"| L["Lưu bằng chứng chuyển tin riêng"]
    L --> M["Khách xem trạng thái giao dịch có kiểm soát truy cập"]
```

### 4.1. Ba loại gửi lại không được gộp

| Hiện tượng | Căn cứ nhận diện | Cách xử lý nghiệp vụ | Cách xử lý thông báo |
|---|---|---|---|
| Khách gửi lại yêu cầu đặt | Cùng phạm vi khách, mã yêu cầu và nội dung | Trả tiến độ/kết quả của giao dịch gốc; không tạo thêm đơn hay giữ thêm hàng | Không tạo thêm xác nhận cho một đơn mới không có thật |
| Nguồn gửi lại cùng sự kiện | Cùng sự kiện hoặc tác động đã nhận diện | Không cộng thêm khoản thu, lượng giao hoặc tiền hoàn | Không phát hành lại một thông báo mới cho cùng tác động chỉ vì nhận lại sự kiện |
| Dịch vụ gửi không rõ đã chuyển tin chưa | Cùng tin cần chuyển, kết quả lần thử chưa xác định | Không chạy lại đặt hàng, thanh toán hay hoàn tiền | Theo dõi cùng tin và thử theo quy tắc kênh; giữ dấu vết các lần thử |

Cần phân biệt **một thay đổi được xử lý một lần** với **khách chắc chắn chỉ thấy một tin**. Khi mất xác nhận từ dịch vụ gửi, có thể có tình huống một tin đã được chuyển nhưng hệ thống chưa biết; việc thử lại có nguy cơ làm khách nhận lặp. Không nên hứa khả năng loại bỏ tuyệt đối mọi bản tin lặp chỉ bằng một trạng thái nội bộ.

Thiết kế tốt cần giảm lặp, giữ cùng mã đơn/sự kiện có thể nhận biết và bảo đảm rằng nhận lặp không tạo thêm cam kết hoặc thao tác tiền. Nội dung lặp cũng không được nói như có thêm một lần giao hay thêm một khoản hoàn.

### 4.2. Tin cũ đến sau không được làm lùi giao dịch

Ví dụ, khoản hoàn đã có kết quả hoàn thành nhưng tin “đang xử lý hoàn” vẫn nằm trong hàng chờ. Trước khi gửi lại, hệ thống cần kiểm tra quy tắc còn hiệu lực:

- Tin tiến độ đã bị thay thế có thể được bỏ hoặc gộp vào tin kết quả cuối.
- Tin có giá trị chứng từ/sự kiện vẫn có thể được giữ theo chính sách, nhưng cần ghi rõ mốc của nó và không nói như trạng thái hiện tại.
- Tin mới không được chỉnh sai thời điểm của sự kiện cũ để trông như mọi việc vừa xảy ra.
- Trang theo dõi phải thể hiện tiến độ hiện tại và lịch sử phù hợp, không đọc trạng thái đơn bằng cách suy từ email khách vừa mở.

Nếu tin “đã bàn giao kiện PA” đến sau tin “đã giao kiện PA”, đây là vấn đề chuyển thông báo và thứ tự sự kiện. Không được đổi kiện từ đã giao trở lại đang vận chuyển chỉ để khớp với tin gửi muộn.

### 4.3. Gộp tin có điều kiện, không xóa mất ý nghĩa tiền

Có thể gộp hai thông báo chuẩn bị kiện gần nhau thành một bản cập nhật “hai kiện đang được chuẩn bị” nếu cả hai đều còn đúng. Nhưng không được cộng hai khoản hoàn độc lập rồi trình bày như một giao dịch hoàn duy nhất khi khách cần đối chiếu từng khoản.

Nếu gộp để giảm làm phiền, vẫn cần:

- Chỉ rõ từng phần đơn hoặc từng giao dịch trong bản tổng hợp.
- Giữ căn cứ và lịch sử của các sự kiện cấu thành.
- Không che lỗi của một phần bằng kết quả thành công của phần khác.
- Bảo đảm thông báo yêu cầu khách hành động không bị chìm trong bản tin tổng hợp không còn thời hạn phù hợp.

## 5. Ví dụ hoàn chỉnh: thông báo từ chốt giỏ đến hoàn một phần

Toàn bộ dữ kiện sau là giả định học tập của cửa hàng Mây, không phải chính sách bắt buộc cho mọi hệ thống.

### 5.1. Giỏ hàng và điều kiện đã thống nhất

| Dòng | Mặt hàng | Số lượng | Đơn giá | Tiền trước giảm | Giảm phân bổ | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|---:|
| L1 | Bình P, xanh | 2 | 250.000 | 500.000 | 50.000 | 450.000 |
| L2 | Tai nghe Q, đen | 1 | 600.000 | 600.000 | 60.000 | 540.000 |
| **Tổng** | | **3** | | **1.100.000** | **110.000** | **990.000** |

Chính sách của tình huống:

- Mã giảm 10% tiền hàng, không có trần; cả L1 và L2 đủ điều kiện, phí giao không thuộc nền tính giảm.
- Giảm giá đã chốt không bị thu hồi trên hàng còn lại khi chấp nhận trả một phần. Hai bình cùng điều kiện nên mỗi bình nhận giảm 25.000 đồng và có tiền hàng thực trả 225.000 đồng.
- Kiện PA giao 2 Bình P, phí 20.000 đồng. Kiện PB giao 1 Tai nghe Q, phí 30.000 đồng. Tổng phải trả là `990.000 + 20.000 + 30.000 = 1.040.000 đồng`.
- Kho còn đủ 2 Bình P nhưng chỉ còn 1 Tai nghe Q. Chỉ chấp nhận toàn giỏ khi giữ được cả hai dòng. Không có giữ hàng trước khi nhận yêu cầu trong ca này.
- Đơn O-41 được chấp nhận sau khi giữ đủ, lưu được bản giá khách chấp nhận và các dòng; khi đó còn chờ thu tiền. Bắt đầu thực hiện giao sau khi xác nhận đã thu đủ.
- Yêu cầu đặt R-41 thuộc đúng khách và bản giỏ; cùng mã nhưng đổi nội dung là xung đột, không được tự sửa đơn gốc.
- Sau khi đã giao đủ, cửa hàng chấp nhận khách trả 1 Bình P. Ca này không hoàn phí giao ban đầu. Việc hoàn dùng phương thức thanh toán gốc và một nghĩa vụ hoàn xác định.
- “Đã giao” trong luồng thành công có căn cứ giao theo chính sách tình huống và không có tranh chấp đang mở. Khi khách báo thiếu, phải chuyển sang nhánh xác minh thay vì tiếp tục khẳng định đã nhận đủ.

### 5.2. Nhật ký sự kiện và nội dung có thể gửi

| Mốc | Bằng chứng/thay đổi thực tế | Nội dung phù hợp cho khách | Điều cần tránh |
|---|---|---|---|
| E1 | Đã ghi nhận R-41, chưa biết giữ đủ | “Đã nhận yêu cầu R-41. Chúng tôi đang kiểm tra hàng và điều kiện đặt.” | “Đã đảm bảo Tai nghe Q cho bạn” |
| E2 | Giữ đủ L1 = 2, L2 = 1; chấp nhận O-41 với bản giá đã chốt | “Đơn O-41 đã được chấp nhận với 2 Bình P và 1 Tai nghe Q. Số tiền cần thanh toán: 1.040.000 đồng.” | “Đã thu 1.040.000 đồng” khi chưa thu |
| E3 | Đã gửi yêu cầu thanh toán; mất phản hồi, chưa xác định kết quả | “Đang xác minh thanh toán của O-41. Xem tiến độ trên cùng đơn; chưa tạo giao dịch thanh toán mới chỉ vì chưa nhận phản hồi.” | Khẳng định thất bại hoặc hướng dẫn trả lần nữa khi chưa có căn cứ |
| E4 | PAY-41 được đối chiếu đúng đơn, tiền tệ và khoản thu 1.040.000 đồng | “Đã ghi nhận thanh toán 1.040.000 đồng cho O-41. Hai kiện sẽ được theo dõi riêng.” | Dùng kết quả thu để nói hàng đã giao |
| E5 | Bàn giao PA gồm 2 Bình P; PB còn chuẩn bị | “Kiện PA gồm 2 Bình P đã được bàn giao vận chuyển. Tai nghe Q ở kiện PB chưa bàn giao.” | “Cả đơn đã lên đường” |
| E6 | PA đạt điều kiện ghi nhận đã giao; PB chưa có kết quả giao | “Đã ghi nhận giao 2 Bình P trong kiện PA. Tai nghe Q vẫn đang được theo dõi ở PB.” | Đóng toàn đơn hoặc xóa phần PB chưa hoàn tất |
| E7 | PB đạt điều kiện đã giao, không còn phần lượng chưa rõ trong ca thành công | “Đã ghi nhận giao đủ 3 sản phẩm của O-41: 2 Bình P và 1 Tai nghe Q.” | Ngụ ý không còn quyền hậu mãi |
| E8 | Chấp nhận nhận trả 1 Bình P; chưa xác nhận nhận lại hàng và chưa hoàn | “Yêu cầu trả 1/2 Bình P đã được chấp nhận. Tiền hàng dự kiến xử lý hoàn theo phê duyệt: 225.000 đồng; chưa có kết quả hoàn tiền.” | “Đã hoàn” hoặc “đã trả cả dòng L1” |
| E9 | Đã nhận và kiểm tra bình trả, đủ điều kiện thực hiện khoản hoàn | “Đã kiểm tra phần hàng trả của yêu cầu TR-41. Khoản hoàn 225.000 đồng đang được thực hiện.” khi giao dịch hoàn đã được khởi tạo tương ứng | “Hàng đã trở lại tồn bán” nếu mới kiểm nhận |
| E10 | REF-41 được xác nhận hoàn thành theo nguồn kết quả đã chọn | “Giao dịch hoàn REF-41 trị giá 225.000 đồng đã được xác nhận hoàn thành qua phương thức thanh toán gốc.” | “Tài khoản của bạn đã ghi có” nếu chưa có bằng chứng phía khách |

Bảng này là bản ánh xạ và mẫu nội dung để chọn chính sách, không bắt buộc gửi cả mười mốc qua SMS. Ví dụ E1 và E3 có thể chỉ hiển thị trong trang theo dõi, còn E2, E4 và E10 được ưu tiên gửi ra kênh đã thống nhất. Kênh cụ thể, thời hạn liên lạc và cơ chế chuyển cấp phải được xác nhận trong yêu cầu thực tế.

### 5.3. Bản ghi thông báo hoàn tiền mẫu

Một bản đặc tả đủ để phát triển và kiểm thử, không phụ thuộc cấu trúc cơ sở dữ liệu cụ thể:

| Thuộc tính | Giá trị trong ca mẫu |
|---|---|
| Loại thông báo | Kết quả hoàn tiền đã được xác nhận |
| Đơn và yêu cầu liên quan | O-41, TR-41, REF-41 |
| Phạm vi hàng | L1, Bình P xanh, 1 chiếc trong số 2 chiếc đã mua |
| Thành phần hoàn | Tiền hàng 225.000 đồng; phí giao hoàn 0 đồng theo ca này |
| Điều kiện phát hành | REF-41 được xác nhận hoàn thành; chưa phát hành cùng thông báo kết quả cho cùng người nhận/kênh theo chính sách chống lặp |
| Nguồn số tiền | Bản giá đã chốt: 250.000 − 25.000 = 225.000 đồng cho một bình |
| Nội dung chính | “Giao dịch hoàn REF-41 trị giá 225.000 đồng cho 1 Bình P của O-41 đã được xác nhận hoàn thành.” |
| Nội dung hỗ trợ | Nêu phương thức gốc ở mức an toàn; đường dẫn xem chi tiết và cách liên hệ nếu có vướng mắc |
| Giới hạn khẳng định | Không xác nhận thời điểm tiền hiển thị trên tài khoản khách nếu nguồn không chứng minh; không hứa lại ưu đãi khi chính sách không có |
| Khi nhận sự kiện E10 lặp | Không tạo khoản hoàn hoặc một thông báo kết quả mới mang nghĩa có thêm khoản hoàn |
| Khi gửi tin lỗi | Giữ trạng thái REF-41; theo dõi gửi lại thông báo, không tạo REF-42 để có tin mới |

### 5.4. Đối soát cuối luồng

Sau khi REF-41 được xác nhận hoàn thành:

- Tổng thu đã xác nhận: **1.040.000 đồng**.
- Tổng hoàn đã xác nhận: **225.000 đồng**.
- Tiền thu ròng của giao dịch: **815.000 đồng**.
- Đối chiếu độc lập phần khách giữ và phí theo chính sách: 1 Bình P `225.000` + Tai nghe Q `540.000` + phí giao `50.000` = **815.000 đồng**.
- L1 vẫn có lịch sử giao 2 bình và trả 1 bình; không sửa thành ban đầu chỉ mua 1 bình. L2 không bị trả hoặc hủy.

Số tiền thu ròng không được gọi mặc định là doanh thu được ghi nhận hoặc khoản quyết toán thực nhận. Bài học chỉ dùng phép tính này để kiểm chứng nội dung cho khách và trạng thái khoản hoàn của ca mẫu.

### 5.5. Vì sao chọn cách phân tích này?

1. **Nối tin với một sự kiện có phạm vi** giúp E6 không biến thành khẳng định cả đơn đã giao. Cùng nguyên tắc đó bảo vệ L2 khi chỉ một bình của L1 được trả.
2. **Tách giá đã chốt khỏi giá hiện tại** giải thích chính xác tiền hoàn 225.000 đồng. Khách không phải đoán vì sao giá niêm yết 250.000 đồng khác khoản hoàn.
3. **Tách duyệt, thực hiện và kết quả hoàn** ngăn E8 tạo lời hứa sai rằng khách đã có tiền. Một thông báo rõ không che các bước còn mở.
4. **Giữ kết quả nghiệp vụ độc lập với gửi tin** giúp lỗi email không biến thành lỗi tài chính mới. Có thể sửa kênh liên lạc và gửi lại cùng kết quả mà không tạo thêm khoản thu hoặc hoàn.

### 5.6. Ba nhánh ngoại lệ độc lập

**Nhánh A — Không giữ được Tai nghe Q cuối cùng.** Nếu khách khác đã giữ Q trước, R-41 không được chấp nhận toàn giỏ theo chính sách giả định. Thông báo phải chỉ rõ không thể đáp ứng Q; phần Bình P đã giữ tạm phải được xử lý giải phóng. Không gửi tin E2 hoặc hướng dẫn thanh toán 1.040.000 đồng cho một đơn chưa được chấp nhận. Nếu cho khách chọn giỏ sửa, phải tính và xác nhận lại giỏ đó trước khi cam kết.

**Nhánh B — E10 có kết quả trước khi tin E9 được chuyển.** Không gửi tin muộn “đang hoàn” như tiến độ hiện tại sau tin kết quả. Có thể bỏ tin tiến độ bị thay thế, lưu dấu nội bộ và gửi E10. Nếu cần hiển thị lịch sử, giữ thời điểm và ý nghĩa từng sự kiện, không sửa lùi REF-41.

**Nhánh C — Dịch vụ gửi báo lỗi sau khi REF-41 đã hoàn thành.** Ghi nhận lỗi chuyển tin và theo dõi cùng thông báo kết quả. REF-41 vẫn hoàn thành; tổng hoàn vẫn 225.000 đồng. Không bấm lại thao tác hoàn vì khách chưa nhận email và không cộng thêm 225.000 đồng vào số tiền đã hoàn.

Ba nhánh trên là phép thử riêng. Không cộng dồn dữ kiện giữ hàng thất bại của nhánh A vào dòng thành công đã giao đủ rồi hoàn một phần của mục 5.2.

## 6. Tiêu chí nghiệm thu từ thay đổi thực tế đến thông báo

### AC1 — Chưa có cam kết hàng thì không gửi xác nhận có hàng

**Given** R-41 đã được tiếp nhận nhưng chưa có kết quả giữ Q, **When** hệ thống hiển thị hoặc gửi thông báo, **Then** chỉ xác nhận đã nhận yêu cầu; không khẳng định đã chấp nhận toàn giỏ, đã đảm bảo Q hoặc đã thu 1.040.000 đồng.

### AC2 — Sản phẩm cuối chỉ có một cam kết hợp lệ

**Given** Q khả dụng còn 1 chiếc và hai yêu cầu độc lập cùng mua 1 chiếc, **When** cạnh tranh giữ được phân xử, **Then** tổng giữ hợp lệ không vượt 1; chỉ giao dịch đáp ứng điều kiện chấp nhận mới được gửi xác nhận tương ứng. Yêu cầu thua không được nhận cùng lời hứa có hàng vì dùng chung một mẫu “thành công”.

### AC3 — Gửi lại yêu cầu không sinh một đơn “mới” trong thông báo

**Given** R-41 đã gắn O-41 và nội dung không đổi, **When** khách gửi lại R-41, **Then** kết quả nối về O-41; không tạo thêm đơn, giữ thêm hàng hoặc một mã thanh toán mới. Nội dung phản hồi phải nhận biết đây là tiến độ của cùng giao dịch.

### AC4 — Thu tiền chưa rõ thì không gọi là thất bại hay thành công

**Given** yêu cầu thanh toán đã gửi nhưng chưa có kết quả đủ căn cứ, **When** khách quay lại trang hoặc thông báo cần phát hành, **Then** trạng thái là đang xác minh cho đúng đơn/giao dịch, không khẳng định đã thu và không tạo hướng dẫn thu lại trái với quy trình xử lý kết quả chưa rõ.

### AC5 — Một kiện không đại diện cho cả đơn

**Given** PA gồm 2 Bình P đã bàn giao vận chuyển và PB chưa bàn giao, **When** tạo thông báo giao hàng, **Then** tin xác định PA và 2 Bình P, còn PB được thể hiện chưa bàn giao. Không khẳng định 3 sản phẩm đều đang giao.

### AC6 — Hoàn một phần dùng đúng phần tiền thực trả

**Given** bản giá O-41 và chính sách hoàn của mục 5.1, **When** chấp nhận trả 1 Bình P, **Then** số tiền hàng của phần được xét hoàn là 225.000 đồng, phí giao hoàn là 0 trong ca này; không gửi số 250.000 đồng, 450.000 đồng hoặc một nửa tổng đơn.

### AC7 — Hoàn thành và lỗi gửi là hai trạng thái độc lập

**Given** REF-41 đã được xác nhận hoàn thành, **When** email kết quả thất bại hoặc cùng sự kiện hoàn được nhận lại, **Then** tiền hoàn vẫn 225.000 đồng, không tạo khoản hoàn thứ hai. Hệ thống theo dõi gửi lại cùng kết quả; không hạ trạng thái khoản hoàn về chưa thực hiện.

### AC8 — Tin cũ không làm khách hiểu sai tiến độ hiện tại

**Given** REF-41 đã hoàn thành và tin đang xử lý vẫn chờ gửi, **When** tác vụ gửi lại chọn tin đó, **Then** áp dụng chính sách bỏ/thay thế/tổng hợp đã xác định; không chuyển một tin “đang xử lý” như trạng thái hiện tại sau kết quả cuối mà không làm rõ lịch sử.

### AC9 — Đúng người nhận và đúng quyền xem

**Given** thông báo O-41 được gửi tới kênh hợp lệ của khách đã xác định, **When** một người không có quyền mở đường dẫn trạng thái, **Then** không hiện chi tiết riêng của O-41 chỉ vì biết mã đơn hoặc lấy được đường dẫn. Nội dung ngoài trang được giới hạn theo chính sách riêng tư của kênh.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả đối với khách và giao dịch | Cách sửa cụ thể |
|---|---|---|
| Dùng một mẫu “thành công” cho tiếp nhận, chấp nhận và thu tiền | Khách tin hàng hoặc tiền đã chắc chắn trong khi chưa có bằng chứng | Đặt tên thông báo theo thay đổi; chỉ rõ phần còn chờ |
| Gửi tin đã giao từ thao tác in nhãn | Khách đi tìm kiện chưa rời kho | Chọn đúng sự kiện bàn giao/giao đạt điều kiện, không dùng nhãn kỹ thuật thay thế |
| Lấy tổng đơn làm số tiền hoàn | Hoàn một bình nhưng tin nói hoàn cả đơn, dễ tạo khiếu nại và thao tác sửa sai | Gắn yêu cầu trả với dòng, lượng, phân bổ ưu đãi và thành phần tiền |
| Nhận lại sự kiện là phát hành thêm một kết quả mới | Khách hiểu có hai khoản hoàn hoặc hai lô hàng | Nhận diện tác động gốc; phân biệt sự kiện lặp với sự kiện mới thực sự |
| Gửi email lỗi thì chạy lại hoàn tiền | Có thể tạo hoàn trùng dù nghiệp vụ đã đúng | Thử lại tác vụ thông báo, không thử lại tác vụ tiền chỉ để có email |
| Tin đang xử lý gửi muộn sau tin hoàn thành | Khách không biết đâu là tiến độ mới nhất | Kiểm tra độ phù hợp trước chuyển tin, giữ mốc lịch sử và trang trạng thái hiện tại |
| Thay đổi giá rồi chỉ gửi tin để coi là đã đồng ý | Khách bị gán chấp thuận một nghĩa vụ chưa chấp nhận | Tạo luồng xác nhận thay đổi với nội dung rõ; thông báo và chấp thuận là hai kết quả |
| Đưa đầy đủ địa chỉ và dữ liệu thanh toán vào mọi kênh | Dữ liệu có thể lộ trên màn hình khóa hoặc tới người dùng lại số điện thoại | Giới hạn dữ liệu theo kênh, xác minh người nhận và bảo vệ trang chi tiết |

## Bài thực hành

### Bài 1 — Chọn đúng thông điệp theo bằng chứng

Ba tình huống độc lập:

- A: hệ thống đã lưu yêu cầu đặt, chưa giữ hàng và chưa khởi tạo thu.
- B: cổng đã tiếp nhận lệnh thanh toán 600.000 đồng nhưng phản hồi kết quả thu chưa có.
- C: kho đã in nhãn kiện 2 áo, hàng vẫn nằm ở bàn đóng gói.

Với từng tình huống, viết một câu có thể hiển thị cho khách và một khẳng định chưa được phép đưa ra. Nêu sự kiện cần có để được chuyển sang thông điệp tiếp theo.

### Bài 2 — Tính số tiền và tách quyền hoàn khỏi kết quả hoàn

Đơn O-77 có 3 cốc cùng loại, mỗi cốc 200.000 đồng. Giảm tiền hàng 60.000 đồng được chia đều cho 3 cốc; không có ưu đãi khác. Phí giao 30.000 đồng đã thực hiện, theo chính sách của bài không hoàn phí này khi trả một phần. Toàn bộ tổng tiền đã được thu; hàng đã giao đủ.

Khách được chấp nhận trả 1 cốc, hàng trả đã kiểm tra đạt và giao dịch hoàn RF-77 được khởi tạo nhưng **chưa có kết quả hoàn thành**. Cửa hàng giữ nguyên ưu đãi của hàng còn lại.

Hãy tính tổng thu, tiền hàng được hoàn và tiền thu ròng dự kiến sau khi hoàn thành. Viết một thông báo phù hợp hiện tại, một thông báo khi RF-77 được xác nhận hoàn thành; nêu vì sao hai thông báo không thể dùng cùng một trạng thái.

### Bài 3 — Xử lý sự kiện và thông báo đến không cùng thứ tự

Đơn O-88 đã thu 500.000 đồng và có nghĩa vụ hoàn 100.000 đồng gắn RF-88. Không có khoản thu hoặc hoàn khác. Nhật ký:

1. RF-88 được khởi tạo; tin T1 “đang xử lý hoàn 100.000 đồng” được lập nhưng chưa chuyển.
2. Nguồn được chọn xác nhận RF-88 hoàn thành; tin T2 về kết quả được chuyển thành công.
3. Sự kiện hoàn thành của bước 2 được gửi lại cùng mã và nội dung.
4. Dịch vụ gửi thử lại T1, đồng thời người vận hành thấy khách nói chưa đọc T2.

Lập bảng cho bốn mốc, ghi: số tiền hoàn có bằng chứng, trạng thái RF-88, việc xử lý T1/T2 và việc có được tạo khoản hoàn mới không. Đề xuất quy tắc để tin tiến độ cũ không gây hiểu nhầm.

### Bài 4 — Đặc tả thông báo cho đơn chia kiện và hoàn một phần

Đơn O-96 có L1 gồm 2 chai giá 150.000 đồng/chai và L2 gồm 1 máy giá 400.000 đồng. Giảm 10% tiền hàng, phân bổ đều theo tỷ lệ giá trị, không có trần; phí giao L1 là 20.000 đồng, L2 là 30.000 đồng. Cửa hàng đã thu đủ; hai dòng đã giao đủ trong hai kiện riêng. Chính sách giữ nguyên ưu đãi của hàng còn lại và không hoàn phí giao trong nhánh trả một chai.

Nhà bán chấp nhận trả đúng 1 chai, đã kiểm nhận đạt; RF-96 đã được khởi tạo. Sau đó nguồn được chọn xác nhận RF-96 hoàn thành, nhưng dịch vụ gửi chưa trả kết quả của tin hoàn thành. Cùng sự kiện hoàn được chuyển lại một lần. Người dùng không có quyền truy cập lấy được mã O-96 và thử mở trang chi tiết. Không có khoản thu hoặc hoàn khác.

Hãy bàn giao: (a) tổng thu, số hoàn và tiền thu ròng sau hoàn có bằng chứng; (b) bảng ánh xạ ba mốc khởi tạo hoàn, hoàn thành và kết quả gửi chưa rõ, chỉ rõ phạm vi, nguồn tiền và một câu khách được thấy; (c) ba tiêu chí Given–When–Then cho sự kiện lặp, gửi tin chưa rõ và truy cập không có quyền. Không đưa địa chỉ đầy đủ hoặc dữ liệu thanh toán vào tin chỉ để “đủ thông tin”.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.**

| Tình huống | Câu phù hợp | Chưa được khẳng định | Bằng chứng cần có tiếp theo |
|---|---|---|---|
| A | “Đã nhận yêu cầu, đang kiểm tra điều kiện đặt” | Đã chắc chắn có hàng hoặc đã thu tiền | Kết quả giữ và điều kiện chấp nhận hợp lệ để xác nhận cam kết |
| B | “Đang xác minh kết quả thanh toán 600.000 đồng cho giao dịch này” | Đã thu hoặc đã thất bại chỉ từ việc thiếu phản hồi | Kết quả thu có thẩm quyền được đối chiếu đúng giao dịch, tiền và tiền tệ |
| C | “Kiện 2 áo đang được chuẩn bị” | Đã bàn giao hoặc khách đã nhận | Bằng chứng bàn giao để nói đang vận chuyển; bằng chứng đạt điều kiện giao để nói đã giao |

Các câu đều bám kết quả đã biết, không biến hành động vừa làm thành kết quả cuối của toàn chuỗi.

**Bài 2.** Tổng trước giảm `3 × 200.000 = 600.000 đồng`; tiền hàng sau giảm `540.000 đồng`; tổng thu gồm phí là **570.000 đồng**. Mỗi cốc nhận 20.000 đồng giảm, thực trả **180.000 đồng**. Hoàn 1 cốc là **180.000 đồng**; sau khi khoản hoàn hoàn thành, tiền thu ròng dự kiến **390.000 đồng**, đối chiếu `2 × 180.000 + 30.000`.

Hiện tại có thể nói: “Khoản hoàn RF-77 trị giá 180.000 đồng cho 1 cốc của O-77 đang được xử lý; chưa có kết quả hoàn thành.” Khi có xác nhận hợp lệ: “Giao dịch hoàn RF-77 trị giá 180.000 đồng đã được xác nhận hoàn thành.” Không khẳng định tài khoản khách đã ghi có nếu nguồn chưa chứng minh. Trước kết quả, tổng hoàn thành công vẫn là 0; 390.000 đồng là kết quả dự kiến sau hoàn, không phải tiền thu ròng đã xác nhận ở thời điểm đang xử lý.

**Bài 3.**

| Mốc | Hoàn có bằng chứng | RF-88 | Xử lý tin | Tạo hoàn mới? |
|---|---:|---|---|---|
| 1 | 0 đồng | Đang xử lý | T1 hợp lệ tại lúc lập, còn chờ chuyển | Không |
| 2 | 100.000 đồng | Hoàn thành | T2 phản ánh kết quả; T1 trở thành tin tiến độ cũ | Không |
| 3 | 100.000 đồng | Vẫn hoàn thành | Không tạo thêm kết quả hoặc T2 mới chỉ vì cùng sự kiện lặp | Không |
| 4 | 100.000 đồng | Vẫn hoàn thành | Áp quy tắc bỏ/thay T1; hỗ trợ khách tra kết quả hoặc gửi lại cùng nội dung phù hợp theo chính sách | Không |

Tiền thu ròng sau mốc 2 là **400.000 đồng**, không giảm tiếp ở mốc 3 hoặc 4. Quy tắc phù hợp là kiểm tra tiến độ hiện tại trước khi chuyển lại tin tiến độ; bỏ T1 đã bị thay thế và lưu dấu lý do. Nếu bắt buộc giữ lịch sử, trình bày T1 như mốc cũ, không như hiện trạng. “Khách chưa đọc” là vấn đề tiếp nhận thông tin, không phải bằng chứng khoản hoàn chưa thực hiện.

**Bài 4.** Tiền hàng trước giảm `2 × 150.000 + 400.000 = 700.000 đồng`; giảm 70.000 đồng, còn 630.000 đồng. Cộng phí 50.000 đồng, tổng thu là **680.000 đồng**. Mỗi chai thực trả `150.000 − 15.000 = 135.000 đồng`; số hoàn cho một chai là **135.000 đồng**. Sau xác nhận RF-96 hoàn thành, tiền thu ròng là **545.000 đồng**, đối chiếu `135.000 + 360.000 + 50.000`. Không dùng 150.000 đồng hoặc một nửa tổng đơn làm khoản hoàn.

| Mốc | Phạm vi và căn cứ | Nội dung phù hợp | Trạng thái cần giữ riêng |
|---|---|---|---|
| RF-96 được khởi tạo | 1/2 chai của L1; tiền thực trả đã chốt là 135.000 đồng; mới có mã hoàn | “Khoản hoàn RF-96 cho 1 chai của O-96 đang được xử lý: 135.000 đồng.” | Tiền hoàn thành công vẫn 0; L2 không thay đổi |
| RF-96 được xác nhận hoàn thành | Cùng một nghĩa vụ, nguồn kết quả hợp lệ xác nhận 135.000 đồng | “Giao dịch hoàn RF-96 trị giá 135.000 đồng đã được xác nhận hoàn thành.” | Hoàn thành công 135.000 đồng; không khẳng định tiền đã hiện trên tài khoản khách nếu chưa có bằng chứng |
| Kết quả gửi tin chưa rõ | Tin về chính RF-96; chưa biết dịch vụ đã chuyển hay chưa | Trang trạng thái vẫn hiển thị kết quả hoàn thành; nếu thử gửi lại thì nội dung vẫn nói về cùng RF-96, không về khoản mới | RF-96 không quay về đang hoàn; việc thử chuyển tin có dấu vết riêng và có thể có nguy cơ nhận lặp |

Ba tiêu chí mẫu:

1. **Given** RF-96 đã hoàn thành 135.000 đồng, **When** cùng sự kiện có cùng nội dung được tiếp nhận lại, **Then** tổng hoàn vẫn 135.000 đồng, không tạo RF mới và không phát hành tin mang nghĩa hoàn thêm một lần. Căn cứ là cùng tác động gốc, không phải số lần webhook tới.
2. **Given** chưa biết tin kết quả đã được chuyển hay chưa, **When** tác vụ thử gửi lại, **Then** nó theo dõi cùng thông báo, kiểm tra nội dung còn phù hợp và không gọi lại nghiệp vụ hoàn. Không được cam kết chắc chắn khách chỉ nhận một bản tin nếu kênh chưa bảo đảm điều đó.
3. **Given** người xem chỉ biết mã O-96 nhưng chưa chứng minh quyền, **When** họ mở trang chi tiết, **Then** hệ thống không hiện dữ liệu riêng và yêu cầu xác minh theo cơ chế đã chọn. Mã để nhận diện đơn không tự là quyền truy cập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cần tách mã sự kiện nghiệp vụ, mã thông báo và mã lần thử gửi, thay vì dùng một mã cho mọi thứ?
2. Vì sao giảm được sự kiện xử lý lặp không tự bảo đảm khách chỉ nhìn thấy đúng một bản thông báo?
3. Khách mở email báo tăng phí có đủ bằng chứng rằng họ đã chấp nhận khoản tăng không? Cần phân biệt những kết quả nào?
4. Vì sao một tin giao hàng cần chỉ rõ kiện hoặc phần lượng dù khách chỉ có một mã đơn tổng?
5. Khi thông báo chứa đường dẫn trạng thái, vì sao không nên đưa toàn bộ dữ liệu riêng vào tin để tránh bước xác minh?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Ba mã nhận diện ba phạm vi khác nhau.** Một sự kiện có thể được thể hiện ở nhiều kênh, còn một thông báo có nhiều lần thử chuyển. Tách mã giúp thử gửi lại email mà không xử lý lại khoản hoàn, đồng thời truy được thông báo dựa trên thay đổi nào.
2. **Bằng chứng xử lý nghiệp vụ và bằng chứng chuyển tin là hai lớp khác nhau.** Một lần thử có thể đã chuyển nhưng phản hồi bị mất. Thử lại có thể làm khách nhận lặp; nội dung và mã tham chiếu phải cho biết đó vẫn là cùng kết quả, không tạo thêm hàng hoặc tiền.
3. **Không.** Mở tin là tiếp nhận thông tin, không tự là hành động chấp thuận. Cần tách đã thông báo, khách đã xem và khách đã đồng ý với bộ điều kiện mới; việc thu thêm phải theo luồng thay đổi có căn cứ, không theo suy đoán từ một lần mở email.
4. **Đơn tổng có thể gồm nhiều nghĩa vụ độc lập.** Một kiện giao xong không chứng minh dòng trong kiện khác đã hoàn tất. Nêu đúng kiện, dòng và lượng giúp khách biết phần đã thay đổi và việc còn chờ, tránh đóng sai phần chưa giao.
5. **Tin có thể hiện trên màn hình khóa, bị chuyển tiếp hoặc tới kênh đã đổi chủ.** Giới hạn nội dung ở mức đủ nhận biết; trang chi tiết phải kiểm soát quyền theo thiết kế. Đường dẫn tiện tra cứu không có nghĩa mọi người giữ tin đều được xem mọi dữ liệu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại tin nối được tới sự kiện có bằng chứng, nguồn xác nhận và phạm vi đơn/dòng/lượng/tiền cụ thể.
- [ ] Phân biệt tiếp nhận yêu cầu, chấp nhận cam kết, thu tiền, bàn giao, đã giao, duyệt trả và hoàn thành hoàn.
- [ ] Dữ liệu tiền trong tin dùng bản giá đã chốt, phần ưu đãi phân bổ và phí đúng chính sách; không dùng giá hiện tại.
- [ ] Tin giao một kiện hoặc hoàn một đơn vị không làm khách hiểu toàn đơn đã giao, hủy hoặc hoàn hết.
- [ ] Có nội dung cho kết quả tiền chưa rõ, kèm mã theo dõi và việc tiếp theo thay vì khẳng định thành công/thất bại thiếu căn cứ.
- [ ] Gửi lại yêu cầu đặt hoặc nhận lặp sự kiện không tạo thêm đơn, giữ tồn, khoản thu hay khoản hoàn.
- [ ] Lỗi hoặc kết quả chưa rõ của dịch vụ gửi được xử lý trên thông báo, không chạy lại nghiệp vụ tiền.
- [ ] Trước khi thử gửi tin tiến độ cũ, kiểm tra quy tắc bỏ, thay thế hoặc thể hiện lịch sử để không làm lùi nhận thức về giao dịch.
- [ ] Người nhận, dữ liệu được hiện theo kênh và quyền mở trang chi tiết được kiểm chứng; mã đơn không tự cấp quyền xem.
- [ ] Tách được đã lập tin, dịch vụ đã tiếp nhận, khách đã đọc và khách đã chấp thuận; không hứa “nhận đúng một tin” vượt khả năng kênh.

## Ghi nhớ khi bàn giao yêu cầu

Một bản đặc tả thông báo tốt không chỉ có danh sách mẫu email. Với mỗi loại tin, cần lần ngược được tới **sự kiện có bằng chứng, phạm vi dòng/lượng/tiền, điều kiện được khẳng định và việc tiếp theo**. Ngược lại, từ mỗi thay đổi ảnh hưởng quyền lợi khách, cần biết khách nhìn thấy gì, ở đâu và xử lý thế nào nếu việc liên lạc lỗi.

Khách có thể đọc tin muộn, nhận tin lặp hoặc quay lại cùng đơn từ nhiều thiết bị. Thiết kế đúng vẫn giữ một lịch sử giao dịch nhất quán: tin không tạo thêm hàng, không tạo thêm tiền, không sửa lại cam kết và không khiến phần nghĩa vụ chưa rõ biến mất chỉ vì một thông báo đã được gửi.

## Tài liệu tham khảo

1. [Shopify Help Center — Setting up customer notifications](https://help.shopify.com/en/manual/fulfillment/setup/notifications/customer-notifications). Tra cứu loại thông báo gắn sự kiện đặt, hoàn và cập nhật vận chuyển; dùng để lập bảng sự kiện–thông báo, không lấy tên mẫu của nền tảng thay cho định nghĩa cam kết riêng của cửa hàng.
2. [Stripe Documentation — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks). Tra cứu các mục **Event ordering** và **Handle duplicate events** để đối chiếu rủi ro sự kiện lặp hoặc đến không theo thứ tự; tài liệu về sự kiện thanh toán không tự bảo đảm việc chuyển tin cho khách đúng một lần.
3. [Shopify Help Center — How order status pages work](https://help.shopify.com/en/manual/fulfillment/setup/order-status-page/understanding-order-status-pages). Tra cứu theo dõi nhiều lô giao và bảo vệ thông tin trang trạng thái; dùng để phân biệt cập nhật theo phần với tiến độ toàn đơn và xác định quyền xem chi tiết từ liên kết thông báo.
