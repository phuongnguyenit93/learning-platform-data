# Giữ khả năng nhận diện hàng đã mua khi tên hoặc thuộc tính thay đổi

> Trọng tâm là giúp khách, kho và bộ phận hậu mãi xác định đúng mặt hàng đã được mua, dù danh mục hiện tại đã đổi tên, đổi cách gọi màu hoặc bổ sung mẫu mới. Nguyên tắc cốt lõi: nhãn đang hiển thị có thể thay đổi, nhưng không được âm thầm đổi đối tượng, quy cách, giá đã chốt, lượng được cam kết hay quyền được hoàn của dòng đơn cũ.

## Mục tiêu học tập

- Phân biệt định danh mặt hàng, mã hàng, nhãn hiển thị và bản mô tả được chấp nhận trong một lần mua.
- Phân loại thay đổi tên hoặc thuộc tính theo việc chúng có làm thay đổi cam kết về hàng hay không.
- Xác định dữ liệu phải giữ ở cấp dòng đơn để tra cứu, giao, đổi trả và hoàn tiền sau khi danh mục thay đổi.
- Đối chiếu hàng khách gửi trả với đúng biến thể, quy cách và phần lượng đã mua thay vì chỉ tìm theo tên hiện tại.
- Viết tiêu chí nghiệm thu cho yêu cầu gửi lại, tranh chiếc cuối và hoàn một phần khi thông tin danh mục đã khác thời điểm đặt.

## 1. Vì sao tên hiện tại không đủ để nhận diện hàng đã mua?

Một khách mua “Bình Mây 500 ml, xanh rêu” vào tháng trước. Tháng này cửa hàng đổi tên dòng sản phẩm thành “Bình Vân”, đổi nhãn màu “xanh rêu” thành “xanh lá” và bán thêm mẫu 600 ml. Nếu trang lịch sử đơn chỉ truy vấn tên và dung tích từ danh mục hiện tại, khách có thể thấy mình đã mua một mẫu chưa tồn tại khi đặt hàng. Khi trả hàng, nhân viên lại tìm theo tên mới và cho rằng chiếc bình 500 ml không khớp đơn.

Vấn đề không nằm ở việc đổi tên. Vấn đề là hệ thống đã dùng dữ liệu phục vụ **bán hôm nay** để thay thế bằng chứng về **cam kết đã chấp nhận hôm trước**. Sai lệch này lan tới việc giữ hàng, giao bù, phân bổ ưu đãi, quyền trả và số tiền hoàn.

Cần trả lời được đồng thời ba câu hỏi:

| Câu hỏi | Nguồn căn cứ chính | Không được suy ra chỉ từ |
|---|---|---|
| Khách đã mua mặt hàng nào? | Dòng đơn và cấu hình được chấp nhận ở thời điểm chốt | Tên sản phẩm hiện tại hoặc ảnh mới nhất |
| Hôm nay cửa hàng đang bán mặt hàng nào? | Danh mục/chào bán đang có hiệu lực | Việc từng có một đơn mua mã tương tự |
| Chiếc hàng đang được giao hoặc gửi trả thuộc dòng nào? | Định danh, quy cách và bằng chứng thực hiện gắn với dòng/phần lượng | Một chuỗi tên giống nhau hoặc lời mô tả thiếu mã đơn |

Giữ lịch sử không có nghĩa mọi thay đổi đều bị cấm. Cửa hàng vẫn có thể sửa tên, bổ sung mô tả và ngừng bán. Nhưng thay đổi phải có phạm vi: sửa cách gọi của mặt hàng hiện tại không được biến lịch sử thành một giao dịch khác; tạo mẫu thay thế không được tự chuyển các đơn cũ sang mẫu đó.

Bài này tập trung vào phân tích nghiệp vụ cho giỏ, dòng đơn, biến thể và hậu mãi. Không triển khai lại các kỹ thuật BA chung, cũng không quy định một kiến trúc lưu trữ duy nhất. Tên cửa hàng, mã, giá và chính sách dưới đây đều là dữ kiện giả định để luyện đặc tả.

## 2. Tách bốn lớp nhận diện trước khi quyết định giữ dữ liệu gì

### 2.1. Định danh ổn định của đối tượng được bán

Định danh trả lời “đây có còn là cùng mặt hàng theo hợp đồng nghiệp vụ không?”. Một sản phẩm gốc có thể bao gồm nhiều biến thể; mặt hàng bán được còn có thể là hộp, bộ, cấu hình cá nhân hóa hoặc chào bán của một nhà bán cụ thể.

Ví dụ, dòng đơn không thể chỉ nối tới sản phẩm gốc `P-BINH`. Nó cần xác định được biến thể 500 ml xanh rêu, đơn vị bán là một chiếc, và chào bán của đúng bên bán. Nếu cùng sản phẩm có cả hộp hai chiếc, hộp phải có quy cách bán rõ; lượng `1` của hộp không được hiểu thành một chiếc.

“Ổn định” là ràng buộc nghiệp vụ, không chỉ là chọn kiểu khóa trong cơ sở dữ liệu. Nếu một mã định danh hôm qua chỉ mẫu 500 ml nhưng hôm nay bị sửa thành mẫu 600 ml, việc khóa kỹ thuật vẫn không đổi không chứng minh rằng nghĩa vụ với khách được bảo toàn.

### 2.2. Mã hàng dùng trong vận hành

SKU, mã nhà bán, mã vạch và mã trên bao bì hỗ trợ tìm, quét hoặc đối chiếu hàng. Chúng không tự có cùng phạm vi:

- SKU nội bộ có thể nhận diện hàng quản lý tồn của cửa hàng.
- Mã nhà bán có thể chỉ có ý nghĩa trong phạm vi chính nhà bán đó.
- Mã vạch có thể đại diện quy cách bao gói, không mặc nhiên đại diện dòng thương mại của một đơn.
- Một mã cũ có thể được giữ làm bí danh tra cứu sau khi đổi quy tắc đặt mã.

Không nên coi mọi chuỗi mã là khóa toàn cục có thể dùng thay nhau. Phân tích phải chỉ rõ mã thuộc loại nào, ai cấp, áp dụng cho đơn vị bán nào và có thể đổi hay tái sử dụng không. Với dữ liệu lịch sử, **một mã đã dùng không được tự dẫn sang mặt hàng mới mà mất dấu đối tượng cũ**.

Nếu hệ thống cũ từng tái sử dụng SKU, giải pháp nghiệp vụ không phải giả vờ mã luôn duy nhất. Cần thêm phạm vi và thời điểm hiệu lực để xác định đúng bản ghi, kết hợp căn cứ của dòng đơn; khi vẫn còn mơ hồ thì chuyển xác minh, không tự đoán một kết quả để giao hoặc hoàn.

### 2.3. Nhãn và nội dung phục vụ trình bày

Tên thương mại, tên màu, tiêu đề SEO, ảnh minh họa và cách viết kích cỡ giúp con người hiểu mặt hàng. Chúng có thể thay đổi mà không tạo một đối tượng bán mới, nhưng phải có quy tắc kiểm chứng sự tương đương.

Đổi “xanh rêu” thành “xanh lá” chỉ là thay nhãn nếu cửa hàng xác nhận vẫn cùng màu vật lý và cùng biến thể. Nếu “xanh lá” là một màu mới khác mẫu cũ, đó không còn là đổi cách gọi. Tương tự, chuẩn hóa “0,5 lít” thành “500 ml” có thể là đổi cách biểu diễn cùng dung tích; đổi `500 ml` thành `600 ml` không phải vậy.

Không dùng tên để quyết định hai dòng là một. Hai cấu hình khác nhau có thể có tên giống nhau; ngược lại, cùng một cấu hình có thể mang nhiều tên qua thời gian. Tên hữu ích cho người đọc nhưng không thay thế căn cứ cấu hình đã chốt.

### 2.4. Bản mô tả cam kết của lần mua

Dòng đơn cần giữ đủ nội dung để người có quyền trả lời được: khách chọn đúng gì, theo quy cách nào, số lượng bao nhiêu, từ ai, với những điều kiện tiền và hậu mãi nào. Đây là **bản chốt của giao dịch**, không phải bản sao không giới hạn của toàn bộ danh mục.

Một bản chốt tốt có thể gồm dữ liệu lưu trực tiếp và tham chiếu tới phiên bản vẫn tra cứu được. Điều quan trọng là kết quả nghiệp vụ: sau khi đổi danh mục, dòng đơn vẫn tái hiện đúng hàng đã mua. Chỉ lưu một đường dẫn tới bản ghi luôn bị ghi đè không đáp ứng được yêu cầu này.

Ví dụ tối thiểu cho một dòng bình bán theo chiếc:

| Nhóm | Nội dung phải nhận diện được | Lý do cần giữ |
|---|---|---|
| Đối tượng | Mã sản phẩm, biến thể và chào bán theo phạm vi cửa hàng | Không lẫn mẫu khác hoặc nhà bán khác |
| Nhãn lúc mua | Tên “Bình Mây”, màu “xanh rêu” khách đã chấp nhận | Giải thích lịch sử cho khách và vận hành |
| Quy cách | 500 ml, một chiếc/đơn vị bán, cấu hình được chọn | Không nhầm 600 ml hoặc hộp hai chiếc |
| Lượng | Số lượng đặt, cùng đơn vị tính | Làm gốc đối chiếu giao, trả và hủy |
| Tiền | Đơn giá đã chốt, từng nguồn giảm phân bổ, phần tiền thực trả | Tính hoàn đúng, không lấy giá mới |
| Điều kiện | Phiên bản chính sách áp dụng và những cam kết liên quan | Xét quyền lợi theo đúng căn cứ đã thống nhất |
| Thực hiện | Liên kết tới giữ hàng, kiện, phần lượng và các lần hậu mãi | Không làm mất lịch sử khi trả một phần |

Không nhất thiết mọi thuộc tính mô tả đều phải chép vào từng dòng. Cần ưu tiên thuộc tính quyết định nhận diện, khả năng thay thế, giá, điều kiện giao hoặc quyền lợi. Một đoạn quảng cáo mới không được tự sửa lịch sử, nhưng cũng không cần biến mọi thay đổi dấu câu thành một mặt hàng mới.

## 3. Phân loại thay đổi theo tác động tới cam kết

### 3.1. Thay nhãn nhưng không thay đối tượng

Các trường hợp như sửa lỗi chính tả tên, đổi tên dòng thương mại hoặc chuẩn hóa đơn vị có thể giữ cùng đối tượng nếu bản chất hàng không đổi. Yêu cầu bàn giao phải nêu được bằng chứng tương đương, thời điểm hiệu lực và nơi được phép hiển thị tên mới.

Một cách trình bày hợp lý cho lịch sử đơn là:

> Bình Mây — 500 ml — xanh rêu — 2 chiếc. Tên đang sử dụng trong danh mục: Bình Vân.

Dòng đầu vẫn giúp khách nhận ra lựa chọn cũ. Ghi chú tên hiện tại hỗ trợ tìm kiếm mà không thay thế nội dung đã chốt. Nếu liên kết tới trang bán mới, phải làm rõ đó là thông tin hiện tại, không phải bằng chứng rằng đơn cũ mang cấu hình mới.

### 3.2. Thay thuộc tính làm khác mặt hàng hoặc quy cách

Dung tích, chất liệu, công suất, kích cỡ thực tế, thành phần bộ và số chiếc trong hộp có thể làm thay đổi đối tượng cửa hàng cam kết giao. Khi thay đổi như vậy, phải xác định đây là biến thể mới, quy cách mới hoặc phiên bản hàng cần phân biệt trong vận hành.

Không giải quyết bằng cách đổi nhãn cũ rồi dùng lại mọi liên kết. Nếu mẫu 500 ml đã bán được thay bằng mẫu 600 ml:

1. Giữ khả năng tra cứu và xử lý đơn của mẫu 500 ml.
2. Tạo nhận diện phù hợp cho mẫu 600 ml theo mô hình hàng của cửa hàng.
3. Quy định quan hệ “mẫu thay thế” nếu có, tách khỏi quan hệ “cùng hàng”.
4. Không lấy tồn 600 ml bù vào cam kết 500 ml nếu chưa có quy tắc và sự chấp nhận cần thiết.
5. Không đổi quy cách của yêu cầu trả đang mở sang quy cách mới.

Một mẫu thay thế có thể tốt hơn về thông số nhưng vẫn không tự là hàng khách đã đồng ý mua. Nếu cửa hàng đề nghị đổi sang mẫu khác, đó là một quyết định thay đổi nghĩa vụ có dấu vết, không phải một lần sửa mô tả âm thầm.

### 3.3. Sửa thông tin sai đã tồn tại lúc bán

Có trường hợp danh mục từng ghi sai dung tích hoặc ảnh không khớp hàng giao. Giữ bản chốt không có nghĩa khẳng định thông tin sai là đúng hoặc từ chối khách vì hàng không giống mô tả sai.

Phải phân biệt:

- **Bằng chứng khách từng được cung cấp và chấp nhận:** giữ nguyên để xác minh sự việc.
- **Kết luận sau kiểm tra:** ghi điều gì sai, ai xác nhận, ảnh hưởng tới những dòng nào và hướng giải quyết đã thống nhất.
- **Thông tin hiện tại đã sửa:** phục vụ giao dịch mới, không làm mất căn cứ của sự cố cũ.

Ví dụ, đơn ghi 500 ml nhưng hàng thực tế theo lô chỉ có 450 ml. Không được sửa dòng đơn thành 450 ml rồi kết luận khách đã mua đúng 450 ml. Cần hồ sơ điều chỉnh và phương án xử lý quyền lợi theo ca cụ thể. Ngược lại, không tự công bố một nghĩa vụ hoàn theo luật hoặc chính sách chưa được xác nhận trong bài toán.

### 3.4. Ma trận quyết định thay đổi

| Thay đổi | Câu hỏi cần xác nhận | Hệ quả với dòng cũ |
|---|---|---|
| “Bình Mây” → “Bình Vân” | Có còn cùng hàng và cùng cấu hình không? | Giữ tên lúc mua; có thể thêm tên hiện tại như thông tin hỗ trợ |
| “0,5 lít” → “500 ml” | Có cùng ý nghĩa và cùng quy cách không? | Có thể chuẩn hóa cách hiển thị nhưng vẫn truy được bản đã chấp nhận |
| “Xanh rêu” → “Xanh lá” | Chỉ đổi nhãn hay thay màu vật lý? | Chỉ coi tương đương khi có căn cứ; không tự gộp hai màu |
| 500 ml → 600 ml | Có phải mẫu mới hoặc thông tin cũ bị sai? | Không ghi đè quy cách cũ; tách mẫu mới hoặc mở hồ sơ sửa sai |
| Hộp 2 chiếc → hộp 3 chiếc | Đơn vị bán và thành phần đã thay đổi thế nào? | Giữ hệ số và cấu thành của hộp đã mua, không tính lại lượng lịch sử |
| SKU nội bộ đổi cách đặt | Mã cũ sẽ tra cứu tới đâu và trong phạm vi nào? | Giữ dấu mã cũ và quan hệ tới đúng đối tượng, không trỏ mù sang mẫu mới |
| Ảnh mới dùng cho mẫu mới | Ảnh nào thể hiện cấu hình đã mua? | Không dùng ảnh mới làm bằng chứng duy nhất để bác hàng trả cũ |

## 4. Giữ nhận diện xuyên suốt từ giỏ đến hậu mãi

### 4.1. Trước chấp nhận: giỏ chưa phải lịch sử mua bất biến

Giỏ hàng là lựa chọn dự kiến. Một khách lưu bình 500 ml trong giỏ, sau đó quay lại khi cửa hàng đã đóng bán mẫu này, không có quyền mặc nhiên mua mẫu cũ chỉ vì tên còn nằm trong giỏ.

Hệ thống cần đánh giá lại mặt hàng, tình trạng mở bán, giá, ưu đãi và khả năng giữ hàng ở đúng điểm chốt. Nếu mặt hàng không còn được bán, thông báo phải chỉ rõ dòng nào bị ảnh hưởng. Có thể đề xuất mẫu thay thế nhưng khách cần nhận biết cấu hình mới và giá mới; không giữ nguyên dòng cũ rồi đổi ngầm đối tượng sang 600 ml.

Nếu chỉ đổi tên mà hàng không đổi, bản giỏ có thể được trình bày theo nhãn hiện tại theo thiết kế. Tuy vậy, hệ thống phải nhận diện đó là cùng lựa chọn, không nhân đôi dòng vì hai tên khác nhau. Một yêu cầu sửa lượng từ giỏ cũ cũng phải được kiểm tra theo phiên bản hiện tại, không ghi lùi cấu hình mới đã được khách chấp nhận.

### 4.2. Tại điểm chốt: nối bản tính, cấu hình và ý định đặt

Bản chốt phải gắn với đúng nội dung yêu cầu: khách, phạm vi chào bán, biến thể, cấu hình dòng, số lượng và điều kiện tiền. Sau khi nhận yêu cầu, mất phản hồi không được làm hệ thống tự tạo giao dịch mới dựa trên danh mục đã đổi.

- Cùng mã yêu cầu và cùng nội dung đã được tiếp nhận: trả lại kết quả hoặc tiến độ của giao dịch gốc.
- Cùng mã nhưng đổi từ 500 ml sang 600 ml: phát hiện xung đột, không coi là gửi lại hợp lệ.
- Một ý định mua mới mẫu 600 ml: thực hiện như yêu cầu mới với căn cứ mới, không sửa đơn cũ để tiện xử lý.

Cơ chế chống lặp phải đi theo ý định nghiệp vụ và phạm vi của giao dịch, không chỉ theo chuỗi tên. Hai khách mua cùng tên không phải yêu cầu trùng; một khách gửi lại cùng yêu cầu sau đổi tên cũng không phải một lần mua mới.

### 4.3. Giữ và giao hàng: nhãn mới không tạo thêm tồn

Giữ một chiếc 500 ml phải chiếm đúng nguồn hàng của mẫu đó. Đổi tên hoặc thêm bí danh không làm phát sinh một nguồn tồn độc lập. Nếu hai yêu cầu đi vào qua hai tên khác nhau nhưng cùng mặt hàng và chỉ còn một chiếc, tổng lượng giữ hợp lệ vẫn không vượt một.

Đóng bán mẫu 500 ml cũng không tự giải phóng lượng đang được cam kết cho đơn đã chấp nhận. Phải chốt chính sách riêng cho các giữ tạm chưa chuyển đổi, các đơn đã nhận, hàng đang giao và sự kiện tiền đến muộn. Không dùng một thao tác danh mục để hủy đồng loạt những nghĩa vụ đã phát sinh.

Phiếu soạn và chi tiết kiện cần giúp kho nhận đúng quy cách cũ. Nếu công cụ vận hành luôn lấy ảnh/thuộc tính mới, nhân viên có thể lấy nhầm 600 ml dù dữ liệu tiền trong đơn vẫn đúng. Vì vậy, yêu cầu nhận diện không chỉ áp dụng cho màn hình khách hàng mà cả điểm kiểm hàng, giao bù và tiếp nhận trả.

### 4.4. Hậu mãi: tìm được mặt hàng chưa đủ để quyết định hoàn

Nhận diện đúng mẫu là bước đầu. Còn phải xác định dòng đơn, phần lượng, tình trạng giao/trả, điều kiện chấp nhận và phần tiền còn được phép hoàn. Một SKU đúng không cho phép hoàn mọi đơn có SKU đó; người nhận một kiện cũng chưa chắc có toàn quyền xem hoặc yêu cầu hoàn các dòng khác.

Khi yêu cầu trả có kết quả chưa rõ, cần giữ phần lượng và tiền đang dành cho xử lý. Ví dụ, dòng có hai bình, một bình đã được duyệt trả và đang hoàn: không được cho một yêu cầu khác với mã mới tiếp tục xin hoàn chính bình đó chỉ vì khoản hoàn đầu chưa thành công. Ngược lại, cũng không được chặn quyền xét trả bình còn lại khi nó là phần lượng độc lập đủ điều kiện.

```mermaid
flowchart TD
    A["Nhận yêu cầu xem, giao hoặc hậu mãi"] --> B["Xác định quyền và dòng đơn gốc"]
    B --> C["Đọc nhận diện, quy cách và bản chốt lúc mua"]
    C --> D{"Thông tin hiện tại có khác?"}
    D -->|Không| E["Đối chiếu hàng và phần lượng liên quan"]
    D -->|Có| F["Phân loại đổi nhãn, mẫu mới hoặc sửa sai"]
    F --> G{"Có đủ căn cứ nối đúng hàng cũ?"}
    G -->|Không| H["Giữ hồ sơ mở để xác minh, không tự thay hàng"]
    G -->|Có| E
    E --> I["Kiểm tra lượng đã giao, đã trả và đang xử lý"]
    I --> J["Xác định quyền lợi từ giá và ưu đãi đã chốt"]
    J --> K["Thực hiện quyết định theo mã nghiệp vụ duy nhất"]
    K --> L["Đối chiếu kết quả tiền và ghi dấu lịch sử"]
    L --> M["Cập nhật cho khách mà không sửa ngầm đơn gốc"]
```

## 5. Ví dụ hoàn chỉnh: đổi tên bình nhưng không đổi hàng khách đã mua

### 5.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc bán bình theo chiếc. Giá dưới đây là số tiền trong bài toán; không có khoản thuế, phụ phí hay điều kiện tính tiền khác ngoài các thành phần đã nêu.

| Dòng | Định danh biến thể | Mã hàng lúc mua | Tên và quy cách lúc mua | Lượng | Đơn giá |
|---|---|---|---|---:|---:|
| L1 | V-500-X | B500-X01 | Bình Mây, 500 ml, xanh rêu, một chiếc/đơn vị | 2 chiếc | 300.000 |
| L2 | V-750-T | B750-T01 | Bình Mây, 750 ml, trắng, một chiếc/đơn vị | 1 chiếc | 400.000 |

Chính sách của ca này:

- Mã `MOC100` giảm 100.000 đồng cho tiền hàng 1.000.000 đồng, phân bổ theo tiền trước giảm; cả hai dòng đều đủ điều kiện.
- Phí giao là 30.000 đồng, tách khỏi nền phân bổ ưu đãi.
- Khi trả một phần được chấp nhận, không tính lại ưu đãi của hàng khách giữ; không hoàn phí giao đã thực hiện trong nhánh này.
- Dòng L1 được phân bổ đều ưu đãi cho hai chiếc giống nhau. Mỗi chiếc giữ căn cứ tiền riêng để xét hoàn.
- Đơn chỉ được chấp nhận khi giữ đủ lượng của cả hai dòng; kết quả thu tiền phải được xác nhận riêng.
- Sau bán, khách được trả một bình L1 nếu đủ điều kiện giả định và được duyệt. Không suy rộng điều kiện này thành chính sách chung cho hàng cá nhân hóa hoặc mọi cửa hàng.

### 5.2. Bản tính và bản nhận diện được chốt

| Thành phần | Trước giảm | Giảm phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|
| L1: 2 bình 500 ml | 600.000 | 60.000 | 540.000 |
| L2: 1 bình 750 ml | 400.000 | 40.000 | 360.000 |
| **Tổng tiền hàng** | **1.000.000** | **100.000** | **900.000** |

Cộng phí giao 30.000 đồng, tổng phải trả là **930.000 đồng**. Mỗi bình L1 có 30.000 đồng ưu đãi và tiền hàng thực trả **270.000 đồng**.

Bản ghi dưới đây minh họa sản phẩm phân tích ở cấp dòng; tên trường chỉ mang tính mô tả. Một hệ thống thực tế có thể tổ chức lưu trữ khác nhưng phải giữ được cùng ý nghĩa.

```json
{
  "order": "O-MOC-51",
  "line": "L1",
  "variantAtPurchase": "V-500-X",
  "skuAtPurchase": "B500-X01",
  "nameAtPurchase": "Bình Mây",
  "specificationAtPurchase": {
    "capacity": "500 ml",
    "color": "xanh rêu",
    "sellingUnit": "chiếc",
    "unitsPerSellingUnit": 1
  },
  "orderedQuantity": 2,
  "unitPriceAtPurchase": 300000,
  "allocatedDiscount": 60000,
  "lineMerchandisePaid": 540000,
  "refundBasisPerUnit": 270000,
  "acceptedPolicy": "MOC-RETURN-01"
}
```

Bản chốt không dùng tên hiện tại làm khóa và không chứa một dung tích có thể bị sửa theo mẫu bán mới. `refundBasisPerUnit` ở đây là kết quả của chính sách giả định, không phải quy tắc mọi khoản hoàn chỉ cần lấy một trường có sẵn; vẫn phải kiểm tra quyền, lượng và lịch sử xử lý trước khi thực hiện.

### 5.3. Nhật ký đầu-cuối có thể kiểm chứng

| Mốc | Sự kiện và căn cứ | Kết quả về hàng và tiền | Nội dung người có quyền có thể tra cứu |
|---|---|---|---|
| E1 | Khách xác nhận giỏ hai dòng và tổng 930.000 | Chưa được suy ra đã thu hoặc đã giao | Đúng cấu hình 500 ml xanh rêu và 750 ml trắng, điều kiện ưu đãi/phí |
| E2 | Yêu cầu REQ-51 được chấp nhận; giữ đủ L1=2, L2=1 | Một đơn O-MOC-51, không có lượng giữ trùng | Bản nhận diện và bản tiền đã chốt cho từng dòng |
| E3 | Xác nhận thu thành công 930.000 từ giao dịch gốc | Ghi đã thu 930.000 một lần | Bằng chứng tiền riêng với bằng chứng giao |
| E4 | Kho soạn đúng V-500-X và V-750-T, khách nhận đủ | L1 giao 2, L2 giao 1 | Quy cách lúc mua cùng liên kết kiện/phần lượng |
| E5 | Đổi tên sản phẩm thành Bình Vân, đổi nhãn màu xanh rêu thành xanh lá; xác nhận vẫn cùng màu/mẫu | Không tạo thêm tồn, không sửa đơn hoặc tiền | Giữ tên lúc mua; có thể chú thích tên hiện tại |
| E6 | Thêm mẫu 600 ml V-600-X, mã B600-X02; ngừng nhận mới mẫu 500 ml | Đó là mặt hàng bán mới khác nhận diện; đơn cũ vẫn còn nghĩa vụ hậu mãi | Không biến L1 thành 600 ml hoặc trỏ mã cũ sang mẫu mới |
| E7 | Khách yêu cầu trả 1 bình L1, gửi ảnh/nhãn mẫu cũ và được xác minh đúng hàng | Mở yêu cầu R-51 cho đúng 1 trong 2 chiếc; L2 không bị trả | Mã cũ, quy cách cũ và phần lượng liên quan vẫn tìm được |
| E8 | Yêu cầu được duyệt, đã tiếp nhận bình; khởi tạo hoàn 270.000 | Lượng một chiếc đã được dành cho R-51; tiền đang hoàn, chưa phải đã hoàn | Căn cứ giá cũ và ưu đãi phân bổ, không lấy giá 600 ml |
| E9 | Có xác nhận hoàn thành 270.000 | Tổng thu ròng còn 660.000; không có khoản hoàn thứ hai | Lịch sử trả 1/2 L1; L2 vẫn hoàn tất, phí giao giữ theo chính sách |

Đối chiếu độc lập sau E9: một bình L1 còn giữ có giá thực trả 270.000, L2 là 360.000 và phí giao 30.000; tổng **660.000 đồng**. Đây là tiền thu ròng sau nhánh hoàn đã hoàn tất, không phải doanh thu được ghi nhận và không phải định giá tồn kho.

Bình trả về đã được nhận không tự làm tăng khả dụng bán lại. Cần biết hàng đã kiểm tra, có được phép bán tiếp, đang cách ly hay thuộc mẫu đã đóng bán. Không thể dùng sự kiện hoàn tiền để kết luận hàng đã sẵn bán.

### 5.4. Sản phẩm BA bàn giao và lý do thiết kế

1. **Bản nhận diện lịch sử:** O-MOC-51/L1 vẫn chỉ V-500-X, B500-X01, 500 ml xanh rêu và đơn vị chiếc. Điều này giúp khách và kho nhận đúng hàng ngay cả khi trang bán đã đổi.
2. **Quy tắc tương đương nhãn:** đổi Bình Mây/Bình Vân và xanh rêu/xanh lá chỉ được coi cùng mặt hàng khi có xác nhận không đổi bản chất; không áp dụng suy diễn đó cho dung tích 500/600 ml.
3. **Quan hệ với mẫu thay thế:** V-600-X có thể được giới thiệu để mua mới, nhưng không thay dòng cũ, không chiếm lượng giữ của V-500-X và không đổi điều kiện hoàn L1.
4. **Bảng phần lượng hậu mãi:** L1 đã đặt 2, giao 2, trả theo R-51 là 1; bình còn lại vẫn được quản lý riêng. Lịch sử không bị sửa thành “khách chỉ từng mua 1”.
5. **Bản đối soát tiền:** giá gốc, ưu đãi phân bổ, tiền thực trả, khoản đang hoàn và khoản đã hoàn nối được tới cùng dòng. Người xử lý không phải suy ngược từ một tổng đơn đã thay đổi.

### 5.5. Các nhánh ngoại lệ độc lập

**Nhánh A — Giỏ cũ chưa được chấp nhận:** khách còn một bình 500 ml trong giỏ sau E6. Hệ thống thông báo mẫu này không nhận đơn mới; không tự đổi giỏ sang 600 ml. Nếu khách chọn mẫu mới, tính lại giá và ưu đãi theo mẫu mới, rồi yêu cầu xác nhận theo thiết kế. Không dùng tổng 930.000 của ca O-MOC-51 cho giỏ này.

**Nhánh B — Hai khách đi qua hai tên vào chiếc cuối:** trước khi đóng bán, V-500-X còn đúng 1 chiếc khả dụng. Một yêu cầu dùng tên cũ, một dùng tên mới nhưng đều chọn cùng biến thể. Chỉ một yêu cầu có thể giữ chiếc đó. Bí danh hoặc cách gọi màu không tạo thêm một chiếc khả dụng; yêu cầu còn lại nhận kết quả không đủ hàng theo chính sách chốt.

**Nhánh C — Gửi lại khi tên đã đổi:** REQ-51 đã được tiếp nhận nhưng khách mất phản hồi rồi gửi lại cùng nội dung sau E5. Kết quả vẫn nối tới O-MOC-51, không tạo một đơn Bình Vân mới hoặc thu thêm 930.000. Nếu khách đổi nội dung thành 600 ml mà vẫn dùng REQ-51, hệ thống trả xung đột để xử lý ý định mới, không sửa đơn cũ.

**Nhánh D — Nhãn bị mất hoặc thông tin mâu thuẫn:** khách nói đã gửi đúng bình nhưng mã không đọc được, ảnh và kích thước chưa đủ phân biệt 500/600 ml. Kết quả nghiệp vụ là cần xác minh theo dòng và bằng chứng phù hợp, không tự bác đơn vì tên cũ không còn, cũng không tự chấp nhận mọi hàng trông giống. Giữ hồ sơ có người xử lý và không báo đã hoàn khi chưa có quyết định hoặc kết quả tiền.

**Nhánh E — Yêu cầu trả lặp và yêu cầu khác mã:** R-51 gửi lại không tạo hoàn lần hai. Một yêu cầu R-52 khác mã nhưng cùng phần lượng đã dành cho R-51 cũng không được cấp thêm quyền hoàn cho chiếc đó. Nếu khách thực sự đề nghị trả bình còn lại, xác định đúng phần lượng còn đủ điều kiện và tiền còn có thể hoàn; không chặn toàn bộ L1 chỉ vì đã có một hồ sơ trước.

## 6. Tiêu chí nghiệm thu từ góc nhìn người mua và vận hành

Các tiêu chí dưới áp dụng cho mô hình và chính sách giả định đã nêu; không thay thế quyết định thương mại cần xác nhận khi triển khai.

### AC1 — Lịch sử không đổi quy cách theo danh mục

**Given** O-MOC-51/L1 đã chốt V-500-X, 500 ml, xanh rêu, **When** tên danh mục đổi và mẫu 600 ml được mở bán, **Then** lịch sử vẫn thể hiện được quy cách 500 ml và tên lúc mua; mẫu mới chỉ xuất hiện như thông tin riêng nếu có. Không hiện 600 ml như hàng khách đã mua.

### AC2 — Đổi nhãn không nhân đôi dòng hoặc nguồn tồn

**Given** hai cách gọi được xác nhận cùng V-500-X và còn 1 chiếc khả dụng, **When** hai khách đồng thời đặt qua hai nhãn, **Then** tổng lượng giữ hợp lệ không vượt 1 và không có hai nguồn tồn tách theo tên. Bên không giữ được nhận đúng kết quả của chính yêu cầu đó.

### AC3 — Không thay mẫu ngầm trong giỏ cũ

**Given** giỏ chưa chấp nhận còn mẫu 500 ml đã ngừng nhận mới, **When** khách quay lại để chốt, **Then** hệ thống chỉ rõ dòng bị ảnh hưởng; không tự chuyển sang 600 ml hoặc thu theo giá mới bằng một xác nhận cũ. Giỏ chưa chốt không được dùng làm bằng chứng rằng cửa hàng đã cam kết giao.

### AC4 — Phiếu soạn và bằng chứng giao nhận khớp dòng cũ

**Given** một đơn 500 ml đã được chấp nhận trước khi ngừng bán, **When** kho soạn hoặc nhân viên xử lý giao bù, **Then** họ tra được quy cách cũ và phần lượng phải thực hiện. Không dùng ảnh mẫu 600 ml mới làm chỉ dẫn duy nhất và không tự giải phóng lượng đã cam kết chỉ vì đóng trang bán.

### AC5 — Hoàn theo căn cứ đã chốt

**Given** đã thu 930.000 và chấp nhận trả 1 bình L1 theo ca này, **When** tính nghĩa vụ hoàn, **Then** số tiền hàng của chiếc đó là 270.000, không phải giá niêm yết 300.000, giá mẫu mới hoặc một nửa tổng đơn. L2 và phí giao không bị sửa ngoài chính sách nhánh này.

### AC6 — Tách lượng được xét, đang xử lý và đã hoàn

**Given** R-51 dành 1 chiếc L1 và 270.000 đang xử lý, **When** có yêu cầu khác cho cùng chiếc hoặc cùng R-51 được gửi lại, **Then** không tạo thêm nghĩa vụ độc lập cho phần lượng đã dành. Giao diện phân biệt đang hoàn với đã hoàn; một yêu cầu mới cho chiếc còn lại vẫn được xét theo căn cứ riêng.

### AC7 — Gửi lại yêu cầu đặt không chốt lại theo danh mục mới

**Given** REQ-51 đã gắn với giao dịch gốc, **When** khách gửi lại cùng nội dung sau đổi tên, **Then** nhận lại kết quả/tiến độ gốc, không sinh đơn, giữ hàng hoặc thu tiền mới. Nếu cùng mã nhưng khác biến thể hoặc cấu hình, không coi là lần gửi lại hợp lệ và không sửa ngầm O-MOC-51.

### AC8 — Sửa sai có dấu vết, không xóa bằng chứng

**Given** phát hiện thuộc tính đã trình bày lúc bán bị sai, **When** cửa hàng sửa dữ liệu hiện tại, **Then** vẫn tra được thông tin đã dùng cho đơn và kết luận điều chỉnh có căn cứ. Không ghi đè dòng cũ rồi dùng chính nội dung vừa sửa để khẳng định khách đã chấp nhận một quy cách khác.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách phân tích và sửa yêu cầu |
|---|---|---|
| Lịch sử đơn luôn lấy tên, ảnh và thuộc tính mới nhất | Khách thấy mình đã mua mẫu khác; kho không nhận ra hàng trả | Tách bản chốt của lần mua khỏi thông tin bán hiện tại; có thể hiển thị cả hai với ý nghĩa rõ |
| Dùng tên sản phẩm làm khóa gộp dòng | Hai cấu hình trùng tên bị trộn; cùng hàng đổi tên lại bị tách | Định danh đúng biến thể, đơn vị bán và cấu hình dòng; tên chỉ hỗ trợ đọc |
| Giữ SKU cũ nhưng sửa 500 ml thành 600 ml | Khóa không đổi nhưng cam kết hàng đã bị đổi | Phân biệt mẫu mới với đổi nhãn; giữ quan hệ tới đối tượng cũ và quy tắc hiệu lực |
| Mã cũ tự chuyển hướng tới bất kỳ mẫu thay thế nào | Nhân viên giao hoặc hoàn theo nhầm hàng | Bí danh phải nối tới đúng đối tượng/phạm vi; quan hệ thay thế chỉ là thông tin riêng |
| Sửa tên trong đơn là đủ, bỏ qua phiếu soạn và trang hậu mãi | Một màn hình đúng nhưng điểm vận hành vẫn sai | Kiểm cả người mua, kho, chăm sóc khách và hồ sơ tiền theo cùng dòng |
| Lấy giá mới để hoàn đơn cũ | Hoàn thiếu hoặc vượt tiền của phần hàng đã mua | Dùng giá, ưu đãi và chính sách đã chốt; kiểm cả phần đang dành cho xử lý |
| Nhận bình trả về là cộng ngay khả dụng | Hàng lỗi hoặc mẫu đóng bán lại bị hứa cho khách mới | Tách tiếp nhận, kiểm nhận, khả năng tái bán và tiền; không dùng một trạng thái thay tất cả |
| Khác mã yêu cầu thì coi mọi lần trả là độc lập | Hai yêu cầu cùng phần lượng làm hoàn trùng | Kiểm phạm vi dòng/phần lượng và nghĩa vụ tiền ngoài việc so mã gửi lại |
| Xóa bản mô tả sai để lịch sử trông sạch | Không còn giải thích được khách đã được hứa gì | Giữ căn cứ cũ, ghi kết luận sửa sai và tác động được phê duyệt; không làm giả lịch sử |

## Bài thực hành

### Bài 1 — Đổi nhãn hay đổi đối tượng?

Một mẫu áo có biến thể `V-A-M`, cỡ M, màu “trắng ngà”, bán theo chiếc. Cửa hàng đề nghị bốn thay đổi độc lập:

1. Sửa tên “Áo Mâi” thành “Áo Mây”.
2. Đổi “trắng ngà” thành “kem” và khẳng định đây là tên mới của cùng màu vải, không đổi hàng.
3. Đổi bảng thông số thực tế từ vòng ngực 96 cm thành 104 cm vì đây là lô mẫu cắt mới.
4. Giữ ảnh cũ nhưng chuyển cách bán từ chiếc sang túi ba chiếc.

Hãy phân loại từng thay đổi, nêu dữ liệu của dòng đã mua phải giữ, điều gì cần xác minh trước khi dùng cùng định danh và một kết quả không được tự động áp dụng cho đơn cũ. Không giả định chỉ vì tên “cỡ M” không đổi mà mọi áo đều tương đương.

### Bài 2 — Tính hoàn khi mặt hàng đã đổi tên và giá

Đơn O-72 đã mua 3 cốc C250, 250 ml, tên lúc mua “Cốc Sương”, giá 200.000 đồng/chiếc. Dòng được giảm 60.000 đồng, phân bổ đều cho ba chiếc; phí giao 25.000 đồng, khách đã thanh toán đủ và nhận đủ. Sau đó cửa hàng đổi tên thành “Cốc Ban Mai” và giá mới là 230.000 đồng/chiếc, nhưng xác nhận vẫn cùng mẫu C250.

Chính sách của bài: chấp nhận trả một chiếc; không tính lại ưu đãi của hàng giữ, không hoàn phí giao đã thực hiện. R-72 đang xử lý khoản hoàn cho một chiếc, chưa có xác nhận hoàn thành.

Hãy lập bảng: tổng đã thu, căn cứ tiền thực trả mỗi chiếc, nghĩa vụ hoàn của R-72, số đã hoàn theo bằng chứng hiện có và tiền thu ròng hiện tại. Sau khi R-72 thành công thì thu ròng còn bao nhiêu? Nêu cách xử lý nếu khách gửi lại R-72 hoặc gửi yêu cầu khác mã cho chính chiếc đang xử lý.

### Bài 3 — Chiếc cuối giữa giỏ cũ và danh mục mới

Biến thể V-500 còn 1 chiếc khả dụng và đang được phép nhận đơn. Tên cũ là “Bình A”, tên mới “Bình B” đã được xác nhận là cùng hàng 500 ml; mẫu V-600 là hàng khác, tồn 5 chiếc. Khách K1 gửi REQ-1 chọn V-500 từ giỏ tên cũ; K2 gửi REQ-2 cũng chọn V-500 từ trang tên mới. Chưa có ai giữ hàng. Đơn chỉ được chấp nhận khi giữ được hàng; chỉ khởi tạo thu sau khi giữ thành công.

Viết ba tiêu chí Given–When–Then cho: tranh chiếc cuối; gửi lại yêu cầu không đổi nội dung sau khi đã có kết quả; dùng lại REQ-1 nhưng thay biến thể thành V-600. Nêu vì sao không được cộng tồn V-600 vào khả năng đáp ứng V-500 và không được mặc định K1 thắng do được nhắc trước trong đề.

### Bài 4 — Bàn giao quy cách hộp cũ khi mã được dùng lại và hoàn còn chờ

Đơn O-H8 đã mua 2 hộp biến thể `V-H3`, SKU lúc mua `HB-01`, tên “Hộp Cốc Mây”, **3 cốc/hộp**, giá 240.000 đồng/hộp. Giảm 48.000 đồng cho cả dòng, phân bổ đều theo hộp rồi theo cốc; phí giao 24.000 đồng. Khách đã trả đủ và nhận đủ 2 hộp, tổng 6 cốc. Chính sách giả định cho phép trả cốc lẻ đủ điều kiện, giữ ưu đãi của hàng còn lại và không hoàn phí giao đã thực hiện.

Danh mục hiện tại đã ngừng bán `V-H3`. Do lỗi quản trị mã, SKU `HB-01` nay xuất hiện trên biến thể khác `V-H4`, tên “Hộp Cốc Vân”, **4 cốc/hộp**, giá 280.000 đồng/hộp. Bản chốt O-H8 vẫn giữ `V-H3`, quy cách 3 cốc và SKU lúc mua. Không có xác nhận hai quy cách tương đương.

Tại thời điểm rà soát, R-H1 đã được duyệt và tiếp nhận **2 cốc thuộc hộp thứ nhất**; khoản hoàn tương ứng đang xử lý, chưa có kết quả cuối. R-H2 cho **1 cốc thuộc hộp thứ hai** là phần độc lập đã được duyệt, tiếp nhận và hoàn thành đúng tiền. Khách gửi lại R-H1; một yêu cầu R-H3 khác mã cũng đề nghị trả chính 2 cốc đã dành cho R-H1. Nhân viên quét `HB-01` trên bao bì cũ nhưng công cụ chỉ hiện hàng 4 cốc.

Hãy bàn giao: (a) bảng nhận diện dòng cũ và hàng đang bán, cùng kết quả khi chỉ quét được SKU; (b) bảng lượng theo đơn vị bán và cốc, tách đã dành cho từng yêu cầu; (c) bảng tổng đã thu, nghĩa vụ hoàn, đã hoàn, đang xử lý, thu ròng hiện tại và sau khi R-H1 thành công; (d) ba tiêu chí Given–When–Then bảo vệ quy cách cũ, chống yêu cầu chồng lượng và chống ghi hoàn lặp. Giải thích vì sao không tính hoàn từ giá 280.000 đồng hoặc quy cách 4 cốc hiện tại.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:**

- Sửa “Mâi” thành “Mây” là ứng viên đổi nhãn. Giữ được tên đã trình bày lúc mua và có thể bổ sung tên chuẩn; không tạo lại đơn hoặc sửa tiền vì lỗi chính tả.
- “Trắng ngà” thành “kem” có căn cứ tương đương trong dữ kiện, nhưng quy tắc cần ghi rõ đó là cùng màu vật lý. Giữ nhãn cũ trong bản chốt; không suy rằng mọi mặt hàng có chữ “kem” đều cùng biến thể.
- Lô cắt 104 cm khác quy cách 96 cm cần được phân biệt theo mô hình hàng của cửa hàng. Phải nhận diện đúng phiên bản/mẫu và nguồn hàng; không dùng cỡ M như lý do ghi đè số đo của áo khách đã mua hoặc tự giao lô mới thay lô cũ.
- Chiếc và túi ba chiếc khác đơn vị bán, hệ số và nghĩa vụ lượng. Phải giữ quy cách chiếc của đơn cũ, không nhân lượng đã đặt lên ba hoặc diễn giải một chiếc được trả thành một túi. Ảnh giống không chứng minh cùng đơn vị bán.

**Bài 2:**

| Đại lượng | Kết quả | Giải thích |
|---|---:|---|
| Tiền hàng trước giảm | 600.000 | 3 × 200.000 theo bản chốt, không dùng giá mới |
| Tiền hàng thực trả | 540.000 | Trừ 60.000 đã phân bổ |
| Tổng đã thu | 565.000 | 540.000 cộng phí giao 25.000 |
| Tiền hàng mỗi chiếc | 180.000 | 200.000 trừ 20.000 giảm của chiếc |
| Nghĩa vụ hoàn của R-72 | 180.000 | Một chiếc được chấp nhận theo chính sách bài |
| Đã hoàn thành theo dữ kiện | 0 | Mới đang xử lý, không được báo đã hoàn |
| Thu ròng hiện tại | 565.000 | Chưa có hoàn thành để giảm tổng đã thu ròng |
| Thu ròng sau R-72 thành công | 385.000 | 565.000 − 180.000; khớp 2 × 180.000 + 25.000 |

R-72 gửi lại nối về nghĩa vụ cũ, không khởi tạo lần hoàn thứ hai. Yêu cầu khác mã cho chính chiếc đang được R-72 xử lý phải bị phát hiện trùng phạm vi hoặc được đưa vào xác minh theo thiết kế, không tự cấp thêm một nghĩa vụ hoàn. Hai chiếc còn lại được quản lý riêng nếu có yêu cầu hợp lệ sau này; không dùng một cờ “dòng đã có hoàn” để xóa hết quyền còn lại.

**Bài 3:**

1. **Given** V-500 còn đúng 1 chiếc, **When** REQ-1 và REQ-2 cùng yêu cầu giữ, **Then** chỉ một yêu cầu giữ thành công; yêu cầu kia không được cam kết giao V-500. Tổng lượng giữ hợp lệ không vượt 1 và chỉ yêu cầu giữ thành công mới được phép khởi tạo thu theo đề. K1 hoặc K2 có thể thắng tùy kết quả xử lý thực tế.
2. **Given** một mã đã có kết quả cho đúng khách và nội dung, **When** nhận lại cùng mã/nội dung sau đổi tên, **Then** trả giao dịch/kết quả gốc hoặc tiến độ của nó, không giữ thêm, tạo đơn hoặc thu thêm. Điều này áp dụng cả khi kết quả gốc là không giữ được hàng.
3. **Given** REQ-1 vốn chọn V-500, **When** gửi REQ-1 với V-600, **Then** phát hiện xung đột nội dung; không sửa ngầm đơn gốc hoặc coi đó là lần gửi lại tương đương. Một ý định mua V-600 mới phải đi qua kiểm tra giá, ưu đãi và lượng riêng.

V-600 là đối tượng khác theo đề nên 5 chiếc của nó không làm tăng lượng V-500. Có thể đề xuất thay thế, nhưng không được tự coi khách đã chấp nhận thay đổi quy cách. Tên được nhắc trước trong hồ sơ cũng không phải bằng chứng về thứ tự chiếm chiếc cuối.

**Bài 4:**

| Phạm vi nhận diện | Căn cứ phải dùng | Kết quả bàn giao |
|---|---|---|
| O-H8 và dòng đã mua | `V-H3`, “Hộp Cốc Mây”, `HB-01` lúc mua, 3 cốc/hộp, 240.000 đồng/hộp | Giữ nguyên cam kết cũ, nối tới đúng hai hộp và các cốc đã giao |
| Hàng đang bán | `V-H4`, “Hộp Cốc Vân”, SKU hiện tại trùng chuỗi `HB-01`, 4 cốc/hộp, 280.000 đồng/hộp | Là hàng khác; không được dùng làm bản mô tả thay thế cho O-H8 |
| Chỉ quét được `HB-01` | Mã có xung đột qua thời gian, chưa đủ kết luận | Đối chiếu mã đơn, biến thể và bản chốt/quy cách; nếu bằng chứng còn thiếu thì giữ hồ sơ xác minh, không tự đổi hộp 3 thành hộp 4 hoặc từ chối hàng cũ chỉ do trang hiện tại khác |

Lượng đặt gốc vẫn là **2 hộp × 3 cốc = 6 cốc**, không sửa thành 2 hộp × 4 cốc và cũng không giảm lượng đặt để che lịch sử trả. R-H1 dành 2 cốc ở hộp thứ nhất, R-H2 dành 1 cốc ở hộp thứ hai. Tổng phần trả đã được chấp nhận là 3 cốc; 3 cốc còn lại chưa bị các yêu cầu này chiếm. R-H3 không tạo thêm phần lượng hoặc nghĩa vụ tiền cho 2 cốc của R-H1. Việc nhận hàng trả không tự chứng minh hàng đã sẵn bán lại.

| Phần hàng gốc | Đã mua / đã giao | Dành cho R-H1, hoàn đang xử lý | Dành cho R-H2, đã hoàn | Phần lượng độc lập còn lại |
|---|---|---:|---:|---:|
| Hộp thứ nhất | 1 hộp / 3 cốc | 2 cốc | 0 | 1 cốc |
| Hộp thứ hai | 1 hộp / 3 cốc | 0 | 1 cốc | 2 cốc |
| **Tổng** | **2 hộp / 6 cốc** | **2 cốc** | **1 cốc** | **3 cốc** |

| Đại lượng | Kết quả | Căn cứ |
|---|---:|---|
| Tiền hàng sau giảm | 432.000 đồng | 2 × 240.000 − 48.000 |
| Tiền thực trả mỗi hộp / mỗi cốc | 216.000 / 72.000 đồng | Phân bổ theo quy cách và ưu đãi đã chốt: 216.000 ÷ 3 |
| Tổng đã thu | 456.000 đồng | 432.000 tiền hàng + 24.000 phí giao |
| Nghĩa vụ của R-H1 | 144.000 đồng, đang xử lý | 2 cốc × 72.000; chưa có kết quả hoàn thành |
| Nghĩa vụ của R-H2 | 72.000 đồng, đã hoàn | 1 cốc × 72.000, có xác nhận thành công |
| Tổng nghĩa vụ hoàn đã duyệt | 216.000 đồng | Hai phần lượng độc lập, không cộng R-H3 lần nữa |
| Tổng đã hoàn / đang xử lý | 72.000 / 144.000 đồng | Tách kết quả tiền khỏi việc đã duyệt và tiếp nhận hàng |
| Thu ròng hiện tại | 384.000 đồng | 456.000 − 72.000, chưa trừ khoản còn chờ như đã thành công |
| Thu ròng sau R-H1 thành công | 240.000 đồng | 456.000 − 216.000; khớp 3 cốc còn giữ × 72.000 + 24.000 phí giao |

Giá mới và quy cách mới không phải căn cứ của O-H8: lấy 280.000 ÷ 4 còn bỏ sót cả giảm giá đã chốt lẫn việc đó là một biến thể khác. Ba tiêu chí có thể viết:

1. **Given** O-H8 chốt `V-H3` với 3 cốc/hộp, **When** SKU hiện tại trỏ tới `V-H4`, **Then** lịch sử và hồ sơ trả vẫn giữ quy cách 3 cốc, hiển thị xung đột mã để đối chiếu; không tự sửa biến thể, lượng hoặc giá của đơn cũ.
2. **Given** R-H1 đã dành đúng 2 cốc và 144.000 đồng đang xử lý, **When** R-H1 được gửi lại hoặc R-H3 xin trả cùng phần lượng, **Then** không phát sinh phần trả/hoàn thứ hai. R-H1 trả tiến độ gốc; R-H3 được phát hiện trùng phạm vi và xử lý theo thiết kế, không chiếm 2 cốc còn độc lập để làm cho số lượng có vẻ hợp lệ.
3. **Given** có một nghĩa vụ R-H1 trị giá 144.000 đồng, **When** xác nhận thành công của chính khoản hoàn đến lần đầu rồi lặp lại, **Then** tổng đã hoàn chuyển từ 72.000 thành 216.000 đúng một lần, thu ròng là 240.000; giữ liên kết với dòng và phần lượng cũ, không khởi tạo khoản hoàn mới từ tin lặp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ nguyên khóa kỹ thuật hoặc SKU chưa đủ chứng minh một biến thể vẫn là mặt hàng khách đã mua?
2. Khi tên hiện tại khác tên lúc mua, vì sao có thể hiển thị cả hai nhưng phải phân biệt ý nghĩa của chúng?
3. Thông tin cũ bị sai nên được bảo toàn như thế nào để không biến “giữ lịch sử” thành việc bảo vệ một mô tả sai?
4. Vì sao giữ được tên, ảnh và SKU lúc mua vẫn chưa đủ căn cứ chấp nhận một yêu cầu hoàn tiền?
5. Một mã cũ được dùng làm bí danh tra cứu khác gì với quan hệ giới thiệu “mẫu thay thế”?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Khóa là phương tiện nối bản ghi, không tự bảo đảm ngữ nghĩa của hàng.** Nếu bản ghi bị sửa từ 500 ml thành 600 ml hoặc SKU bị tái sử dụng, cùng chuỗi mã vẫn có thể chỉ hàng khác. Cần đối chiếu đối tượng, quy cách và hiệu lực với căn cứ của dòng đã chốt.
2. **Tên lúc mua giải thích cam kết cũ; tên hiện tại hỗ trợ tìm kiếm hôm nay.** Hiển thị đồng thời có ích khi cùng hàng đã được xác minh, nhưng không được làm khách hiểu tên mới hoặc mẫu mới là nội dung họ từng chấp nhận. Liên kết tới trang hiện tại cũng không thay thế bản chốt.
3. **Giữ riêng bằng chứng từng cung cấp, kết luận kiểm tra và thông tin hiện tại đã sửa.** Nếu xóa mô tả cũ, không còn căn cứ xác định lời hứa sai; nếu coi mô tả cũ luôn đúng, quyền lợi khách lại bị bỏ qua. Hồ sơ điều chỉnh phải ghi phạm vi ảnh hưởng và cách xử lý được xác nhận, không ghi lùi lịch sử.
4. **Nhận diện hàng mới trả lời được “hàng nào”, chưa trả lời đủ “ai có quyền, phần nào và bao nhiêu tiền”.** Cần kiểm dòng đơn, lượng đã giao, điều kiện trả, phần lượng/tiền đã hoàn hoặc đang xử lý và bằng chứng tiền. Nếu bỏ các bước này, hai yêu cầu khác mã vẫn có thể hoàn trùng cùng hàng.
5. **Bí danh nhằm tìm lại đúng đối tượng trong phạm vi xác định; mẫu thay thế là một đối tượng khác được đề xuất.** Bí danh không tạo thêm tồn; quan hệ thay thế không tự cấp quyền sửa đơn cũ hay giao hàng khác. Đề xuất chỉ trở thành thay đổi cam kết khi có quy tắc và sự chấp nhận cần thiết.

</details>

## Checklist nghiệm thu

- [ ] Dòng đơn vẫn nhận diện đúng sản phẩm, biến thể, chào bán và đơn vị bán đã được chấp nhận.
- [ ] Tên, thuộc tính và quy cách lúc mua tra cứu được dù bản danh mục hiện tại đã đổi hoặc đóng bán.
- [ ] Mỗi thay đổi được phân loại là đổi nhãn, tạo hàng/quy cách khác hoặc sửa sai, với căn cứ tương ứng.
- [ ] Mã cũ, mã nhà bán và bí danh có phạm vi/hiệu lực rõ; xung đột hoặc tái sử dụng mã không dẫn tự động sang hàng mới.
- [ ] Giỏ chưa chốt được kiểm tra lại; mẫu thay thế và giá mới không được áp dụng bằng một xác nhận cũ.
- [ ] Phiếu soạn, bằng chứng giao và tiếp nhận trả cùng đối chiếu về cấu hình và phần lượng của dòng cũ.
- [ ] Hai tên tương đương dùng cùng nguồn hàng; ca tranh chiếc cuối không tạo hai lượng giữ hợp lệ.
- [ ] Yêu cầu đặt gửi lại nối kết quả gốc; cùng mã nhưng khác cấu hình bị phát hiện xung đột, không sửa ngầm đơn.
- [ ] Khoản hoàn dùng giá, ưu đãi phân bổ và chính sách đã chốt; tách đã duyệt, đang xử lý và đã hoàn thành.
- [ ] Yêu cầu hậu mãi khác mã nhưng chồng phần lượng bị phát hiện; không xóa quyền của phần lượng độc lập còn lại.
- [ ] Sửa sai có hồ sơ giữ bằng chứng cũ, kết luận và phạm vi điều chỉnh; không dùng bản vừa sửa để làm giả cam kết trước đó.

## 7. Ghi nhớ khi bàn giao yêu cầu

Khả năng nhận diện sau đổi tên là một yêu cầu xuyên suốt giao dịch, không chỉ là giữ lại một nhãn cũ trong trang lịch sử. Phải nối được mặt hàng và quy cách khách đã chấp nhận với phần giữ, kiện giao, phần lượng hậu mãi và căn cứ tiền của đúng dòng.

Đổi nhãn, đổi mẫu và sửa sai là ba loại việc khác nhau. Giữ quan hệ giữa chúng giúp tìm kiếm và phục vụ khách, nhưng không cho phép dùng mặt hàng hiện tại thay bằng chứng quá khứ. Khi chưa đủ căn cứ khớp hàng, kết quả đúng là một hồ sơ xác minh có người chịu trách nhiệm, không phải một thao tác giao thay hoặc hoàn mù.

Mọi thay đổi phải bảo toàn điều quan trọng nhất của đơn cũ: khách đã mua gì, cửa hàng đã cam kết lượng nào, đã thu bao nhiêu, phần nào đang được xử lý và phần tiền nào thực sự đã hoàn. Danh mục có thể tiếp tục phát triển mà lịch sử mua không bị biến thành một giao dịch khác.

## Tài liệu tham khảo

1. [Shopify Help Center — Viewing and managing order details](https://help.shopify.com/en/manual/fulfillment/managing-orders/managing-order-details). Tra cứu phần **Understanding order product information** về dữ liệu sản phẩm theo thời điểm đặt và sự khác biệt với liên kết tới trang sản phẩm hiện tại; dùng để đối chiếu yêu cầu giữ bản chốt, không áp đặt một cấu trúc lưu trữ duy nhất.
2. [Shopify Help Center — Editing variants for an existing product](https://help.shopify.com/en/manual/products/variants/edit-variants). Tra cứu chỉnh thông tin, lựa chọn và việc quản lý xuất bản biến thể để phân biệt thay đổi danh mục hiện tại với nhu cầu giữ dữ liệu lịch sử; không suy rằng mọi sửa trường đều cho phép thay hàng của đơn cũ.
3. [Shopify Help Center — Exporting orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/exporting-orders). Tra cứu cấu trúc xuất theo dòng, các trường tên, SKU, lượng và giá; dùng làm ví dụ kiểm chứng bộ dữ liệu nhận diện khi bàn giao hoặc tra cứu ngoài màn hình danh mục.
