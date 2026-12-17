# Thiết lập cửa hàng mẫu với biến thể, hai kho và nhiều loại ưu đãi

> Cửa hàng mẫu phải làm rõ cùng một giỏ hàng được tính tiền, giữ hàng và hoàn tiền như thế nào, không chỉ có đủ tên sản phẩm và hình ảnh. Đơn vị cần kiểm chứng là từng biến thể được bán, từng phần giữ tại kho và từng khoản ưu đãi đã phân bổ vào dòng đơn hàng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết lập bộ dữ liệu sản phẩm có biến thể và phân biệt sản phẩm hiển thị với đơn vị thực sự được định giá, giữ hàng và giao hàng.
- Tính lượng khả dụng của từng SKU tại hai kho mà không dùng tồn tổng để che thiếu hàng theo địa điểm.
- Xác định thứ tự, điều kiện cộng dồn và phạm vi phân bổ của ưu đãi sản phẩm, mã giảm đơn và hỗ trợ phí giao.
- Đối chiếu một đơn tách hai kiện với tiền phải trả và số tiền được hoàn khi khách chỉ trả một phần.
- Viết tiêu chí nghiệm thu cho tranh mua sản phẩm cuối, yêu cầu đặt hàng gửi lại và thay đổi dữ liệu trước khi chốt đơn.

## 1. Mục đích và ranh giới của cửa hàng mẫu

Một cửa hàng thử nghiệm có một sản phẩm, một kho và một mã giảm giá thường chỉ chứng minh được luồng thuận lợi. Nó chưa bộc lộ các câu hỏi như: áo màu trắng hết cỡ L nhưng còn cỡ M thì khách có mua được không; hai kho có được gộp hàng để đáp ứng một dòng không; mã giảm có áp dụng lên phí giao không; hoặc hoàn một chiếc áo cần trả lại bao nhiêu tiền.

Bài này xây dựng cửa hàng giả định **Mây Shop**, bán hàng vật lý trong một mô hình một bên bán. Mục tiêu là tạo bộ dữ liệu và quy tắc đủ cụ thể để các vai trò nghiệp vụ, phát triển và kiểm thử cùng đối chiếu. Đây không phải hướng dẫn thao tác của một nền tảng bán hàng cụ thể.

Các giá, số lượng, điều kiện ưu đãi và chính sách dưới đây là dữ liệu học tập. Trong bộ mẫu, giá niêm yết là giá dùng để tính số tiền khách trả; không cộng thêm thuế hoặc phụ phí nào ngoài phí giao đã nêu. Cửa hàng không có hàng ký gửi, bán vượt tồn hoặc đặt trước. Không suy các giả định này thành chính sách mặc định cho cửa hàng thực tế.

### 1.1. Kết quả phải bàn giao

Một bộ mẫu dùng được gồm bốn phần liên kết:

| Phần | Câu hỏi phải trả lời được |
|---|---|
| Danh mục và biến thể | Khách chọn đúng món nào; SKU nào nhận số lượng, giá và cam kết giao? |
| Nguồn hàng tại hai kho | Có bao nhiêu hàng có thể giữ cho yêu cầu mới; giữ ở kho nào? |
| Quy tắc tính tiền | Ưu đãi nào hợp lệ; áp theo thứ tự nào; tiền giảm thuộc dòng hoặc phí nào? |
| Bộ giao dịch kiểm chứng | Với giỏ cụ thể, kết quả đặt hàng, giao, hủy hoặc trả một phần phải là gì? |

Không chỉ bàn giao một danh sách sản phẩm rồi để người kiểm thử tự đoán quy tắc. Một bảng tồn thiếu định nghĩa “đã giữ” hoặc một mã giảm thiếu nền tính tiền đều có thể dẫn đến nhiều kết quả khác nhau dù dữ liệu nhìn giống nhau.

## 2. Tạo danh mục có biến thể nhưng không sinh tổ hợp giả

### 2.1. Tách sản phẩm cha và SKU

**Sản phẩm cha** phục vụ cách khách tìm và hiểu hàng hóa. **Biến thể bán được**, được định danh bằng SKU trong bộ mẫu, là đối tượng mà khách đưa vào giỏ và hệ thống kiểm tra tồn.

Mây Shop có hai sản phẩm cha:

| Mã sản phẩm | Tên hiển thị | Thuộc tính khách lựa chọn | Phạm vi dùng |
|---|---|---|---|
| SP-AO | Áo thun Mây | Màu, cỡ | Có nhiều biến thể nhưng không phải mọi tổ hợp đều được bán |
| SP-BINH | Bình giữ nhiệt Mây | Màu; dung tích cố định 500 ml | Mỗi màu có SKU riêng |

Bộ SKU được phép bán:

| SKU | Sản phẩm cha | Thuộc tính đã xác định | Giá/đơn vị | Đơn vị số lượng |
|---|---|---|---:|---|
| AO-TR-M | SP-AO | Trắng, M | 200.000 đồng | Chiếc |
| AO-TR-L | SP-AO | Trắng, L | 200.000 đồng | Chiếc |
| AO-DEN-M | SP-AO | Đen, M | 220.000 đồng | Chiếc |
| BINH-XANH | SP-BINH | Xanh, 500 ml | 280.000 đồng | Chiếc |
| BINH-DO | SP-BINH | Đỏ, 500 ml | 280.000 đồng | Chiếc |

Không có SKU **AO-DEN-L** trong bộ mẫu. Giao diện không được tự tạo khả năng chọn “Đen, L” chỉ vì từng thuộc tính “Đen” và “L” đều xuất hiện ở sản phẩm cha. Nếu cần thể hiện tổ hợp không được kinh doanh, phải phân biệt nó với tổ hợp có kinh doanh nhưng đang hết hàng.

Hai áo cùng tên sản phẩm nhưng khác cỡ không được dùng chung một lượng tồn không phân biệt. Ngược lại, cùng một SKU nằm tại hai kho vẫn là cùng hàng hóa được bán; hai vị trí tồn không biến nó thành hai sản phẩm mới trên giỏ.

### 2.2. Những thông tin cần chốt ở dòng giỏ và dòng đơn

Dòng giỏ phải nhận diện được SKU và số lượng. Khi khách xác nhận đặt hàng, dòng đơn còn cần giữ lại bằng chứng về điều kiện đã chốt:

- SKU, thuộc tính hiển thị và số lượng khách đã chấp nhận.
- Đơn giá tại lúc xác nhận, không chỉ tham chiếu tới giá danh mục có thể thay đổi sau đó.
- Tiền giảm sản phẩm, phần mã giảm đơn được phân bổ và tiền hàng thực trả.
- Chính sách ưu đãi đã dùng, điều kiện liên quan và cách xử lý hủy/trả một phần.
- Các phần giữ và phần thực hiện của dòng theo từng kho.

Đây là yêu cầu truy vết nghiệp vụ, không bắt buộc một thiết kế bảng dữ liệu cụ thể. Nếu khách mua hai chiếc AO-TR-L và mỗi kho đáp ứng một chiếc, đó vẫn là dòng hàng hai chiếc với hai phần thực hiện. Không cộng số lượng dòng thành bốn chỉ vì đã tạo thêm hai bản ghi phân bổ kho.

## 3. Thiết lập hai kho và định nghĩa lượng khả dụng

### 3.1. Hai địa điểm phục vụ mẫu

| Mã kho | Địa điểm giả định | Có thể giao đến địa chỉ mẫu tại Hà Nội | Ưu tiên cấp hàng | Phí cho một kiện của đơn mẫu |
|---|---|---|---|---:|
| K-HN | Hà Nội | Có | 1 | 30.000 đồng |
| K-HCM | Thành phố Hồ Chí Minh | Có | 2 | 40.000 đồng |

Trong bài, một đơn có hàng từ cả hai kho sẽ có hai kiện và chịu hai phí gốc. Nếu một kho không cấp hàng cho đơn thì không tính phí của kho đó. Không mặc định rằng mọi đơn hai kho đều phải có hai kiện trong các hệ thống khác; đó là quy tắc đã chọn riêng để bộ mẫu có kết quả xác định.

Chính sách cấp hàng của Mây Shop:

1. Xét các kho phục vụ được địa chỉ nhận.
2. Với mỗi SKU, dùng lượng khả dụng của K-HN trước rồi dùng K-HCM cho phần còn thiếu.
3. Được tách một dòng hàng cho hai kho; không thay SKU khách chọn bằng cỡ hoặc màu khác.
4. Chỉ chấp nhận đơn khi giữ được **đủ toàn bộ các dòng**. Bộ mẫu không cho tự đặt một phần giỏ.
5. Nếu không giữ đủ, không thông báo đặt hàng thành công và phải giải phóng các phần giữ tạm của chính lần thử đó.

Quy tắc này ưu tiên kho Hà Nội, không phải bài toán tự động chọn phương án có ít kiện nhất hoặc phí rẻ nhất. Khi đặc tả thay đổi mục tiêu cấp hàng, phải cập nhật cả kết quả mong đợi, không chỉ đổi tên chính sách.

### 3.2. Ảnh chụp tồn trước giao dịch mẫu

Trong bảng, **tồn vật lý** bao gồm cả phần đã giữ và phần đang bị cách ly. Các phần đã giữ và cách ly không giao nhau. Vì không có bán vượt tồn, lượng có thể nhận thêm được tính:

**Khả dụng cho yêu cầu mới = Tồn vật lý − Đã giữ hợp lệ − Cách ly.**

| SKU | Kho | Tồn vật lý | Đã giữ cho đơn khác | Cách ly | Khả dụng |
|---|---|---:|---:|---:|---:|
| AO-TR-M | K-HN | 4 | 1 | 0 | 3 |
| AO-TR-M | K-HCM | 3 | 1 | 0 | 2 |
| AO-TR-L | K-HN | 2 | 0 | 1 | 1 |
| AO-TR-L | K-HCM | 3 | 1 | 0 | 2 |
| AO-DEN-M | K-HN | 1 | 0 | 0 | 1 |
| AO-DEN-M | K-HCM | 0 | 0 | 0 | 0 |
| BINH-XANH | K-HN | 2 | 1 | 0 | 1 |
| BINH-XANH | K-HCM | 1 | 0 | 0 | 1 |
| BINH-DO | K-HN | 0 | 0 | 0 | 0 |
| BINH-DO | K-HCM | 2 | 0 | 0 | 2 |

Ví dụ, tồn vật lý AO-TR-L tại K-HN là hai chiếc nhưng chỉ một chiếc có thể cấp cho đơn mới. Cho phép giữ cả hai vì “trong kho vẫn còn hai” sẽ dùng nhầm hàng cách ly.

Các số trong bảng là ảnh chụp ban đầu cho từng ca kiểm thử độc lập. Nếu ca B cần chạy sau ca A trên cùng dữ liệu đã thay đổi, phải tính lại tồn đầu vào của ca B. Không vừa cộng tác động của ca A vừa dùng lại bảng gốc mà không nói rõ.

### 3.3. Không trừ tồn hai lần

| Sự kiện | Tồn vật lý | Phần đã giữ | Lượng khả dụng |
|---|---|---|---|
| Giữ thêm một chiếc hợp lệ | Chưa đổi | Tăng một | Giảm một |
| Hủy phần chưa giao đã giữ | Chưa đổi | Giảm phần được giải phóng | Tăng tương ứng |
| Xuất giao một chiếc đã giữ | Giảm một | Giảm một | Không giảm thêm lần nữa vì chiếc đó đã không còn khả dụng từ lúc giữ |
| Khách yêu cầu trả hàng | Chưa tự tăng | Không tạo giữ hàng mới | Chưa tăng vì chưa nhận và kiểm tra hàng |
| Hàng trả được nhận, kiểm tra và cho phép bán lại | Tăng phần được nhập lại theo sự kiện kho | Theo trạng thái thực tế | Chỉ tăng phần đã được phép bán |

Hoàn tiền là sự kiện về tiền, không phải bằng chứng rằng chiếc áo đã quay lại kho ở trạng thái bán được. Nếu bài kiểm thử chỉ có “hoàn thành hoàn tiền” mà đã tăng khả dụng ngay, bộ mẫu đang trộn hai loại cam kết.

## 4. Cấu hình ưu đãi theo thứ tự và phạm vi rõ ràng

### 4.1. Các chính sách đang hoạt động trong bộ mẫu

Để mỗi ca có cùng kết quả, giả định mọi ưu đãi dưới đây đang trong thời gian hiệu lực, còn đủ lượt và khách đủ điều kiện sử dụng. Các ca kiểm thử điều kiện hết lượt hoặc không hợp lệ phải được tạo riêng.

| Mã chính sách | Loại | Điều kiện | Cách giảm | Quan hệ cộng dồn |
|---|---|---|---|---|
| P-AO10 | Giảm tự động trên SKU | Các SKU áo trong bảng danh mục | Giảm 10% tiền hàng của từng dòng áo | Được cộng với một mã giảm đơn và F-SHIP50 |
| V-60 | Mã giảm đơn do khách chọn | Tổng tiền hàng sau P-AO10 từ 600.000 đồng | Giảm cố định 60.000 đồng trên tiền hàng | Không cộng với V-15 |
| V-15 | Mã giảm đơn thay thế | Tổng tiền hàng sau P-AO10 từ 500.000 đồng | Giảm 15% tiền hàng, tối đa 80.000 đồng | Không cộng với V-60 |
| F-SHIP50 | Hỗ trợ phí giao tự động | Tiền hàng sau mọi giảm sản phẩm và giảm đơn từ 700.000 đồng | Giảm phí giao tối đa 50.000 đồng cho cả đơn | Không nhân mức trần theo số kiện |

Tất cả SKU trong bộ mẫu đều đủ điều kiện nhận phần phân bổ của V-60 hoặc V-15. Phí giao không thuộc nền tính P-AO10, V-60 hoặc V-15. F-SHIP50 không làm giảm tiền hàng.

Khách được chọn tối đa **một** mã giảm đơn. Nếu khách nhập cả hai mã, hệ thống phải yêu cầu chọn hoặc áp quy tắc từ chối rõ ràng; không cộng hai mã. Bộ mẫu chọn cách giữ mã khách xác nhận gần nhất và hiển thị việc thay thế. Không tự đổi V-60 sang V-15 dù mã kia có thể có lợi hơn mà không cho khách biết.

### 4.2. Thứ tự tính tiền

Với giỏ hiện hành và phương án giao đủ hàng:

1. Tính tiền trước giảm của từng dòng bằng số lượng nhân đơn giá đã áp dụng.
2. Áp P-AO10 lên các dòng áo; cộng phần còn lại thành nền xét mã giảm đơn.
3. Kiểm tra mã khách chọn trên nền sau bước 2. Nếu hợp lệ, tính tiền giảm đơn và phân bổ về các dòng đủ điều kiện.
4. Cộng tiền hàng sau giảm đơn để xét ngưỡng F-SHIP50.
5. Xác định các kiện thực sự cần giao và tổng phí giao gốc.
6. Tính hỗ trợ phí giao bằng số nhỏ hơn giữa 50.000 đồng và phí giao gốc khi đạt ngưỡng; nếu không đạt thì bằng không.
7. Tính tổng phải trả: **Tiền hàng sau giảm + Phí giao gốc − Hỗ trợ phí giao**.

Không dùng tổng đã có phí giao để làm một giỏ 590.000 đồng đủ ngưỡng 600.000 đồng của V-60. Cũng không dùng số tiền trước P-AO10 để khẳng định mã giảm đơn vẫn hợp lệ.

### 4.3. Vì sao phải phân bổ giảm đơn về dòng?

Khách có thể trả một chiếc, không phải toàn bộ giỏ. Chỉ lưu “đơn được giảm 60.000 đồng” sẽ không trả lời được bao nhiêu tiền giảm gắn với chiếc được trả.

Bộ mẫu phân bổ tiền giảm đơn theo tỷ lệ tiền hàng của từng dòng **sau giảm sản phẩm**, trong các dòng đủ điều kiện. Tổng phần giảm đã phân bổ phải bằng đúng số tiền giảm đơn. Không phân bổ lại dựa vào các sản phẩm còn lại sau khi đã phát sinh trả hàng nếu chính sách đã chốt là giữ nguyên phân bổ ban đầu.

Quy ước làm tròn của bộ mẫu:

- Đơn vị tiền nhỏ nhất dùng trong sổ tính là một đồng.
- Tính tỷ lệ trên giá trị chính xác, lấy phần nguyên cho các dòng trước.
- Phân bổ các đồng còn dư theo phần lẻ giảm dần; nếu bằng nhau, dùng thứ tự dòng đã chốt làm quy tắc phá hòa ổn định.
- Nếu cần phân bổ tiếp đến từng đơn vị của cùng dòng, áp cùng một nguyên tắc và lưu được phần đã tiêu thụ khi hủy/trả theo số lượng.

Ví dụ độc lập: chia một khoản giảm hai đồng cho ba dòng có nền tính bằng nhau. Kết quả có thể là 1, 1 và 0 đồng theo thứ tự dòng đã chốt, không phải làm tròn từng dòng thành một đồng rồi ghi tổng giảm ba đồng. Khi nhận lại cùng yêu cầu, quy tắc phá hòa không được đổi do thứ tự dữ liệu hiển thị bị thay đổi.

## 5. Luồng từ giỏ tới cam kết đơn hàng

```mermaid
flowchart TD
    A["Khách chọn SKU và số lượng"] --> B["Kiểm tra địa chỉ và hai kho phục vụ"]
    B --> C["Lập phương án cấp đủ từng dòng"]
    C --> D["Tính giá, ưu đãi và phí giao dự kiến"]
    D --> E["Khách xác nhận phiên bản giỏ và mã giảm"]
    E --> F["Kiểm tra lại điều kiện và giữ hàng có kiểm soát"]
    F --> G{"Giữ đủ và điều kiện còn hợp lệ?"}
    G -- "Không" --> H["Giải phóng phần giữ tạm và trả kết quả thay đổi"]
    G -- "Có" --> I["Chốt dòng đơn, phân bổ tiền và định danh yêu cầu"]
    I --> J["Theo dõi thanh toán gắn với đơn gốc"]
    J --> K["Giao theo từng kiện và xử lý hậu mãi theo từng dòng"]
```

Giá và khả dụng hiển thị trên giỏ là thông tin tại một thời điểm, không bảo đảm tài nguyên vẫn còn khi chốt. Điểm chốt phải kiểm tra lại những điều kiện có thể đổi như lượng còn khả dụng, hiệu lực mã, giới hạn lượt dùng hoặc giá đang được khách xác nhận.

Nếu giá hoặc số tiền phải trả đổi trước khi đơn được chấp nhận, phải cho khách nhận biết và xác nhận lại theo thiết kế. Không âm thầm lấy số tiền mới cao hơn chỉ vì giỏ trước đó đã có một nút “Thanh toán”.

Kết quả đặt hàng và kết quả thanh toán cũng phải tách riêng. Đơn đã có phần giữ hợp lệ nhưng tiền đang chờ xác minh không được ghi thành đã thu; tiền đã bị thu trong một luồng thất bại giữ hàng cũng không được bỏ qua. Phải có nhánh đối soát và xử lý khoản tiền thực tế theo giao dịch gốc.

## 6. Ví dụ hoàn chỉnh: một giỏ, hai kho, ba lớp ưu đãi

### 6.1. Đầu vào đã xác định

Khách nhận tại địa chỉ mẫu ở Hà Nội, mua ba dòng theo thứ tự đã chốt:

| Dòng | SKU | Số lượng | Đơn giá | Tiền trước giảm |
|---|---|---:|---:|---:|
| L1 | AO-TR-M | 2 | 200.000 | 400.000 |
| L2 | AO-TR-L | 2 | 200.000 | 400.000 |
| L3 | BINH-XANH | 1 | 280.000 | 280.000 |
| **Tổng** | | **5 chiếc** | | **1.080.000** |

Khách chủ động chọn V-60. Không chọn V-15. P-AO10 và F-SHIP50 được xét tự động theo quy tắc đã cấu hình. Dùng ảnh chụp tồn ban đầu ở mục 3, không cộng thêm tác động từ một ca khác.

### 6.2. Phương án cấp hàng và kiện giao

| Dòng | Cấp từ K-HN | Cấp từ K-HCM | Giải thích |
|---|---:|---:|---|
| L1: hai AO-TR-M | 2 | 0 | K-HN có ba chiếc khả dụng trước ca |
| L2: hai AO-TR-L | 1 | 1 | K-HN chỉ có một chiếc bán được, cần lấy thêm một từ K-HCM |
| L3: một BINH-XANH | 1 | 0 | K-HN có một chiếc khả dụng |
| **Tổng số chiếc giữ** | **4** | **1** | Khớp năm chiếc của giỏ |

Đơn có kiện **GH-HN** từ K-HN và kiện **GH-HCM** từ K-HCM. Phí gốc là 30.000 + 40.000 = **70.000 đồng**.

Sau khi giữ thành công, khả dụng liên quan thay đổi như sau:

| SKU, kho | Khả dụng trước ca | Giữ cho đơn này | Khả dụng sau giữ |
|---|---:|---:|---:|
| AO-TR-M, K-HN | 3 | 2 | 1 |
| AO-TR-L, K-HN | 1 | 1 | 0 |
| AO-TR-L, K-HCM | 2 | 1 | 1 |
| BINH-XANH, K-HN | 1 | 1 | 0 |

Các phần giữ cũ của đơn khác và chiếc AO-TR-L cách ly vẫn được bảo toàn. Không giải phóng chúng khi đơn mẫu thất bại hoặc bị hủy.

### 6.3. Tiền hàng sau ưu đãi

P-AO10 giảm 40.000 đồng cho L1 và 40.000 đồng cho L2. Bình không nhận giảm sản phẩm. Nền xét V-60 là 360.000 + 360.000 + 280.000 = **1.000.000 đồng**, đủ ngưỡng 600.000 đồng.

Khoản V-60 tương đương 6% nền tính trong riêng ca này. Phân bổ theo tỷ lệ cho ba dòng:

| Dòng | Trước giảm | P-AO10 | Sau giảm sản phẩm | V-60 phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| L1 | 400.000 | 40.000 | 360.000 | 21.600 | 338.400 |
| L2 | 400.000 | 40.000 | 360.000 | 21.600 | 338.400 |
| L3 | 280.000 | 0 | 280.000 | 16.800 | 263.200 |
| **Tổng** | **1.080.000** | **80.000** | **1.000.000** | **60.000** | **940.000** |

Mỗi áo trắng trong L1 hoặc L2 có tiền hàng thực trả **169.200 đồng**. Tổng ưu đãi hàng hóa là 140.000 đồng. Không gọi 190.000 đồng là giảm tiền hàng bằng cách cộng thêm hỗ trợ giao vào cùng một trường không phân biệt.

Nếu khách đổi sang V-15 trước khi chốt, tiền giảm đơn sẽ là min(15% × 1.000.000; 80.000) = **80.000 đồng**, không phải 150.000 đồng và cũng không cộng thêm V-60. Khi đó cần tính lại toàn bộ bảng phân bổ và tổng phải trả theo phiên bản khách chọn. Kết quả V-15 không dùng cho đơn đã xác nhận V-60.

### 6.4. Hỗ trợ phí giao và tổng phải trả

Tiền hàng sau các giảm là 940.000 đồng, đủ ngưỡng 700.000 đồng của F-SHIP50. Phí gốc 70.000 đồng nên hỗ trợ cả đơn là **50.000 đồng**, không phải 50.000 đồng cho mỗi kiện.

Nếu cần ghi nhận hỗ trợ về từng kiện để đối soát, phân bổ theo tỷ lệ phí gốc và quy tắc làm tròn đã nêu:

| Kiện | Phí gốc | Hỗ trợ giao phân bổ | Phí khách thực trả |
|---|---:|---:|---:|
| GH-HN | 30.000 | 21.429 | 8.571 |
| GH-HCM | 40.000 | 28.571 | 11.429 |
| **Tổng** | **70.000** | **50.000** | **20.000** |

Phần chính xác trước làm tròn là 21.428,571… và 28.571,428… đồng. Hai phần nguyên cộng được 49.999 đồng; đồng còn dư được cấp cho GH-HN vì phần lẻ lớn hơn.

**Khách phải trả = 940.000 + 70.000 − 50.000 = 960.000 đồng.**

Kiểm tra theo cách khác: 1.080.000 tiền niêm yết − 80.000 giảm sản phẩm − 60.000 giảm đơn + 20.000 phí giao sau hỗ trợ = 960.000 đồng. Hai cách phải khớp.

### 6.5. Giao theo kiện không làm mất liên kết dòng

Giả định tiền 960.000 đồng đã thu thành công một lần. GH-HN giao trước, GH-HCM giao sau. Sau lần giao đầu, khách đã nhận hai AO-TR-M, một AO-TR-L và một BINH-XANH; còn một AO-TR-L chưa giao.

Không đánh dấu toàn dòng L2 đã giao hai chiếc chỉ vì một phần của dòng đã giao. Cũng không dùng trạng thái “đã thanh toán” để kết luận cả hai kiện đã hoàn tất. Một dòng có thể cần tổng hợp số lượng đã giữ, đã giao, đã hủy và đã chấp nhận trả, bên cạnh trạng thái tiền liên quan.

### 6.6. Trả một phần sau khi đã nhận đủ hàng

Chính sách học tập được chốt cho ca này:

- Khách trả một AO-TR-L đã nhận và được chấp nhận trả.
- Giữ nguyên ưu đãi đã phân bổ của hàng còn lại, không tính lại ngưỡng V-60 hoặc F-SHIP50.
- Không hoàn phí giao ban đầu trong ca trả một phần này.
- Không tự phát hành lại mã và không tăng tồn bán được cho tới khi có kết quả kho phù hợp.

Tiền hoàn của một AO-TR-L là **200.000 − 20.000 − 10.800 = 169.200 đồng**. Sau khi khoản hoàn thành công, tổng tiền khách thực chi còn **790.800 đồng**.

Đối chiếu độc lập: hai AO-TR-M giữ lại 338.400 đồng + một AO-TR-L giữ lại 169.200 đồng + bình 263.200 đồng + phí giao 20.000 đồng = **790.800 đồng**.

Nếu khách gửi lại chính yêu cầu hoàn đó, không phát sinh khoản hoàn thứ hai. Nếu khách có một yêu cầu mới trả chiếc AO-TR-L còn lại, phải kiểm tra lượng và tiền còn được trả/hoàn của dòng, không cấm mọi hoàn tiếp theo chỉ vì dòng đã từng có một lần hoàn.

### 6.7. Các quyết định thiết kế cần nêu khi bàn giao

1. **SKU là đơn vị cam kết hàng hóa.** Không thể lấy một áo cỡ M để bù thiếu cỡ L mà không có khách xác nhận thay đổi.
2. **Phân bổ kho tách khỏi dòng thương mại.** Một dòng hai chiếc vẫn có một bộ giá và ưu đãi đã chốt, dù chia hai kho thực hiện.
3. **Ưu đãi có nền tính và thứ tự.** Thay thứ tự mã giảm có thể thay số tiền hoặc điều kiện đạt ngưỡng; không để từng màn hình tự tính theo một cách.
4. **Hoàn một phần dựa trên tiền đã phân bổ.** Giá danh mục hôm trả hàng và kho nhận hàng trả không làm thay đổi ngược tiền khách từng trả cho chiếc đó.
5. **Tiền, hàng và quyền lợi cần bằng chứng riêng.** Giao xong không tự chứng minh hoàn tiền xong; hoàn tiền xong không tự chứng minh hàng đã bán lại được.

## 7. Nhánh ngoại lệ phải có trong bộ mẫu

### 7.1. Tranh mua biến thể cuối

Tạo ca độc lập từ ảnh chụp tồn ban đầu: AO-DEN-M còn đúng một chiếc khả dụng tại K-HN và không còn tại K-HCM. Hai khách cùng mua một chiếc.

Kết quả hợp lệ là chỉ một yêu cầu được giữ chiếc đó. Yêu cầu kia nhận kết quả thiếu hàng và không có cam kết bán thành công. Không coi việc cả hai từng nhìn thấy “còn hàng” trên trang sản phẩm là bằng chứng đủ để nhận cả hai đơn.

Bộ mẫu không cho phép tự đổi sang AO-TR-M hoặc tạo tồn âm để hợp thức hóa yêu cầu thua. Nếu bên thua đã có trạng thái tiền phát sinh trong một luồng khác, phải xử lý tiền đó rõ ràng, không che bằng trạng thái đơn “thành công”.

### 7.2. Gửi lại yêu cầu đặt hàng

Khách gửi yêu cầu R1 cho phiên bản giỏ đã xác nhận, sau đó mất phản hồi và gửi lại R1 với cùng nội dung. Kết quả phải trỏ về cùng giao dịch nghiệp vụ hoặc tiến độ đang xử lý. Không tạo thêm đơn, giữ thêm năm chiếc, tiêu thụ thêm lượt mã giảm hoặc thu thêm 960.000 đồng.

Nếu R1 được gửi lại nhưng đổi L2 từ hai chiếc xuống một chiếc, đó không còn là cùng nội dung. Phải phát hiện xung đột thay vì sửa ngầm giao dịch gốc. Khách cần xác nhận một yêu cầu mới với giá, phí giao và nguồn hàng được tính lại.

### 7.3. Một phần giữ thất bại

Giả định giữa lúc xem giỏ và lúc xác nhận, chiếc AO-TR-L khả dụng tại K-HN đã được đơn khác giữ. Khi đó K-HCM ban đầu có hai chiếc khả dụng, nên vẫn có thể cấp đủ hai AO-TR-L từ K-HCM nếu điều kiện khác không đổi. Không kết luận thất bại chỉ vì phương án dự kiến ban đầu không còn dùng được.

Nếu tổng lượng có thể cấp ở các kho phục vụ đều không đủ, đơn không được chấp nhận theo chính sách toàn giỏ. Phần giữ tạm cho L1 hoặc L3 phải được giải phóng đúng giao dịch. Không giải phóng phần giữ của đơn khác hoặc hàng cách ly.

### 7.4. Giỏ giảm xuống dưới ngưỡng trước chốt

Ca độc lập: khách chỉ mua hai AO-TR-M và một BINH-XANH. Nền sau P-AO10 là 360.000 + 280.000 = **640.000 đồng**, nên V-60 hợp lệ. Sau V-60 còn **580.000 đồng**, không đạt ngưỡng F-SHIP50.

Cả hai dòng có thể cấp từ K-HN theo ảnh chụp gốc, nên phí giao là 30.000 đồng, không có hỗ trợ. Tổng phải trả là **610.000 đồng**. Không giữ hỗ trợ giao cũ từ giỏ năm chiếc sau khi khách đã giảm giỏ nhưng chưa chốt.

Điều này khác với ca trả một phần sau khi chốt ở mục 6.6. Chính sách trước chốt tính lại giỏ hiện hành; chính sách sau chốt của bộ mẫu giữ phân bổ đã xác nhận. Hai thời điểm không được dùng chung một quy tắc mặc định mà không phân biệt.

## 8. Tiêu chí nghiệm thu có thể kiểm chứng

| Mã | Điều kiện ban đầu và thao tác | Kết quả mong đợi |
|---|---|---|
| AC01 | Khách xem SP-AO, chọn màu Đen và cỡ L | Không tạo SKU không tồn tại; giải thích tổ hợp không được bán, không mượn tồn của cỡ M |
| AC02 | K-HN có hai AO-TR-L vật lý, một cách ly; yêu cầu mới mua hai | Chỉ dùng một khả dụng từ K-HN, phần còn lại được xét ở kho phục vụ khác |
| AC03 | Giỏ năm chiếc ở mục 6, tồn ban đầu không đổi, chọn V-60 | Giữ bốn chiếc ở K-HN, một chiếc ở K-HCM; tiền hàng 940.000, phí giao sau hỗ trợ 20.000, tổng 960.000 đồng |
| AC04 | Giỏ đủ điều kiện, khách đổi mã V-60 thành V-15 trước xác nhận | Chỉ một mã giảm đơn có hiệu lực; V-15 giảm tối đa 80.000 đồng; tính lại phân bổ và số tiền cho khách xác nhận |
| AC05 | Hai khách tranh một AO-DEN-M cuối | Tổng lượng giữ mới không vượt một; không tự nhận cả hai đơn hoặc thay SKU |
| AC06 | R1 đã được nhận, cùng khách gửi lại cùng nội dung | Một giao dịch gốc, một bộ giữ, một lần tiêu thụ ưu đãi hợp lệ; không sinh khoản thu mới do gửi lại |
| AC07 | Một dòng không thể cấp đủ theo chính sách toàn giỏ | Không chốt thành công giỏ; phần giữ tạm thuộc lần thử được giải phóng; trạng thái tiền được xử lý riêng |
| AC08 | Hai kiện của đơn năm chiếc được giao vào hai lần | L2 phản ánh đúng một rồi hai chiếc đã giao; trạng thái đơn tổng không che phần chưa giao |
| AC09 | Một AO-TR-L của đơn mẫu được chấp nhận trả và hoàn | Hoàn 169.200 đồng một lần; giữ đúng tiền còn có thể hoàn và không tự tăng tồn bán được |
| AC10 | Khách sửa giỏ thành hai AO-TR-M và một bình trước chốt | V-60 còn hợp lệ, F-SHIP50 không hợp lệ; chỉ kiện K-HN, tổng 610.000 đồng |

Mỗi tiêu chí cần nêu bộ tồn và phiên bản giỏ dùng làm đầu vào. Không chạy liên tiếp các ca làm thay đổi tồn rồi so sánh với kết quả của ảnh chụp ban đầu như thể dữ liệu chưa từng đổi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao kết quả không đáng tin | Cách sửa |
|---|---|---|
| Chỉ nhập tồn cho sản phẩm cha SP-AO | Không biết cỡ nào bán được, dễ dùng hàng cỡ khác để đáp ứng | Ghi tồn theo SKU và kho, giữ nguyên thuộc tính khách chọn |
| Dùng tồn vật lý làm khả dụng | Bán cả hàng đang giữ hoặc cách ly | Nêu rõ thành phần và công thức, kiểm tra khả dụng tại điểm giữ |
| Tạo hai dòng thương mại cho cùng SKU chỉ vì hai kho | Dễ nhân số lượng, giảm giá hoặc tính quyền trả hàng sai | Tách dòng khách mua khỏi các phần cấp/giao theo kho |
| Chỉ lưu tổng giảm của đơn | Không giải thích được hoàn một phần | Phân bổ giảm đến dòng, giữ tổng khớp và có quy tắc làm tròn ổn định |
| Nhân mức hỗ trợ giao theo số kiện | Vượt trần 50.000 đồng của chính sách toàn đơn | Tính tổng mức hỗ trợ một lần rồi mới phân bổ về kiện |
| Chụp ảnh màn hình giỏ thay cho bộ kết quả mong đợi | Không chứng minh được chống gửi lại, tồn cuối và các trạng thái phía sau | Có giao dịch mẫu đầu-cuối cùng bảng tiền, lượng giữ, kiện và tiền hoàn |
| Hoàn tiền xong là cộng ngay vào tồn bán được | Tiền không chứng minh tình trạng hàng hoàn về | Chờ sự kiện nhận và kiểm tra hàng, phân biệt tồn cách ly với khả dụng |

## Bài thực hành

### Bài 1 — Chốt đúng biến thể và nguồn hàng

Dùng ảnh chụp tồn ban đầu. Khách mua ba AO-TR-L tới địa chỉ mẫu. Hãy xác định số lượng từ mỗi kho theo chính sách ưu tiên, lượng khả dụng còn lại của SKU này tại mỗi kho và lý do không dùng chiếc cách ly ở K-HN. Sau đó xét yêu cầu mua bốn chiếc trong một ca độc lập.

### Bài 2 — Tính tiền không cộng hai mã giảm đơn

Dùng giỏ năm chiếc của mục 6 nhưng khách chọn V-15 thay cho V-60. Hãy tính tổng giảm sản phẩm, giảm đơn thực tế sau trần, tiền hàng sau giảm, hỗ trợ phí giao và tổng phải trả. Chỉ ra mức chênh so với ca V-60; không áp đồng thời hai mã.

### Bài 3 — Viết kết quả hoàn một phần và gửi lại

Đơn V-60 năm chiếc đã thu 960.000 đồng, giao đủ, chính sách hoàn giữ nguyên như mục 6.6. Khách trả một AO-TR-L, sau đó gửi lại cùng yêu cầu hoàn vì chưa thấy tiền về. Hãy nêu số tiền tối đa được hoàn cho yêu cầu đó, tổng tiền thực chi sau hoàn thành công, lượng còn có thể trả trên L2 và sự kiện cần có trước khi tăng khả dụng tại kho.

### Bài 4 — Thiết kế ca tổng hợp cho hai kho và tồn cuối

Đây là ca độc lập, không chạy sau đơn ở mục 6. Hai kho đều phục vụ địa chỉ khách; ưu tiên K-HN trước và cho phép tách dòng/kiện như bộ mẫu. Ảnh chụp riêng cho ca này:

| SKU | Kho | Tồn vật lý | Đã giữ | Cách ly |
|---|---|---:|---:|---:|
| AO-DEN-M | K-HN | 1 | 0 | 0 |
| AO-DEN-M | K-HCM | 0 | 0 | 0 |
| BINH-DO | K-HN | 0 | 0 | 0 |
| BINH-DO | K-HCM | 2 | 0 | 0 |

Khách A gửi R-A và khách B gửi R-B gần như đồng thời. Mỗi yêu cầu đều mua một AO-DEN-M giá 220.000 đồng và hai BINH-DO giá 280.000 đồng/chiếc, chọn V-60. P-AO10 giảm 10% tiền áo; V-60 giảm 60.000 khi nền sau giảm sản phẩm đạt 600.000; F-SHIP50 chỉ áp khi tiền hàng sau giảm đơn đạt 700.000. Mọi ưu đãi còn hiệu lực, đủ lượt và hai khách đủ điều kiện. Phí một kiện K-HN là 30.000, K-HCM là 40.000 đồng. Không có khoản thuế/phí khác.

Chính sách chấp nhận toàn giỏ: chỉ khởi tạo thu tiền sau khi giữ đủ cả hai SKU. Giữ hàng phải có kiểm soát để không bán vượt tồn. Mỗi mã yêu cầu gắn với một khách và nội dung giỏ; gửi lại cùng mã/cùng nội dung nhận lại giao dịch cũ, cùng mã/khác nội dung phải báo xung đột. Sau đó A gửi lại R-A không đổi vì mất phản hồi, rồi thử dùng R-A nhưng đổi lượng BINH-DO xuống một chiếc.

Hãy bàn giao: (a) tổng phải trả của một giỏ hợp lệ và phương án kiện; (b) hai nhánh kết quả tùy khách thắng quyền giữ, không giả định A luôn thắng; (c) bốn tiêu chí nghiệm thu cho giữ đủ, hoàn tác giữ thiếu, gửi lại và nội dung xung đột; (d) điều gì chưa thể kết luận về tiền đã thu khi chỉ biết một giỏ đã giữ thành công. Không cần tính phân bổ V-60 đến từng dòng trong bài này.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** Ba chiếc được cấp một từ K-HN và hai từ K-HCM. Khả dụng còn lại của AO-TR-L tại cả hai kho đều bằng không; chiếc cách ly không thuộc nguồn bán được. Với bốn chiếc trong ca độc lập từ ảnh chụp gốc, tổng khả dụng chỉ ba nên không chấp nhận toàn giỏ; không giữ ba rồi thông báo đơn bốn chiếc thành công. Phải giải phóng các phần giữ tạm của lần thử thất bại nếu chúng đã được tạo.

**Bài 2:** Trước giảm 1.080.000 đồng; P-AO10 là 80.000 đồng; nền mã là 1.000.000 đồng. V-15 tính 150.000 nhưng bị giới hạn còn 80.000 đồng. Tiền hàng sau giảm là 920.000 đồng; đủ ngưỡng F-SHIP50. Phí hai kiện gốc 70.000, hỗ trợ 50.000, khách trả giao 20.000. Tổng phải trả **940.000 đồng**, thấp hơn ca V-60 **20.000 đồng**. Các phần phân bổ phải tính lại theo mã V-15, không giữ bảng tiền của V-60 rồi chỉ sửa tổng.

**Bài 3:** Yêu cầu hoàn cho một AO-TR-L là **169.200 đồng**; gửi lại cùng yêu cầu không tạo lần hoàn mới. Khi hoàn thành công, khách thực chi **790.800 đồng**. L2 ban đầu hai chiếc, đã chấp nhận trả một nên còn một chiếc có thể được xét trả theo các điều kiện còn lại; không tự hứa chắc chiếc đó luôn đủ điều kiện. Chỉ tăng phần tồn bán được khi có bằng chứng hàng đã nhận, kiểm tra và cho phép nhập lại bán; trạng thái hoàn tiền đơn lẻ không đủ.

**Bài 4:**

- Tiền trước giảm là 220.000 + 2 × 280.000 = **780.000 đồng**. P-AO10 giảm 22.000, nền xét V-60 còn 758.000 nên mã hợp lệ. Tiền hàng sau V-60 là **698.000 đồng**, dưới ngưỡng 700.000; F-SHIP50 bằng không. Một kiện từ mỗi kho có phí 70.000, tổng phải trả là **768.000 đồng**, không phải 718.000 đồng. Dùng nền trước V-60 để xét hỗ trợ giao sẽ làm sai điều kiện.
- Hai nhánh được chấp nhận: R-A giữ đủ một áo ở K-HN và hai bình ở K-HCM, R-B không được chấp nhận; hoặc R-B giữ đủ, R-A không được chấp nhận. Không được để cả hai đơn cùng cam kết bán chiếc áo cuối hoặc cùng sử dụng hai bình cuối. Một lần thử chỉ giữ được áo hoặc chỉ giữ được bình chưa phải giao dịch được chấp nhận; phải hoàn tác phần riêng của lần thử thiếu, không giải phóng giữ của bên thắng.
- **AC1 — Giữ đủ:** Given ảnh chụp đầu ca và hai yêu cầu trên, When chốt đặt hàng, Then không quá một giỏ được chấp nhận và giỏ đó phải có cả một áo lẫn hai bình; không dùng tổng tồn ba chiếc để thay kiểm tra từng SKU/kho. Tổng giữ mới không vượt một AO-DEN-M và hai BINH-DO.
- **AC2 — Giữ thiếu:** Given một lần thử đã giữ một phần nhưng không lấy được phần còn lại, When xác định không thể đáp ứng toàn giỏ, Then không báo thành công, không khởi tạo thu tiền cho lần thử đó và giải phóng đúng phần giữ của nó. Sau khi bên thắng giữ đủ, lượng khả dụng của hai SKU trong ca bằng không; không cộng lại giữ của bên thắng khi xử lý lỗi của bên thua.
- **AC3 — Gửi lại:** Given R-A đã được tiếp nhận, When A gửi lại cùng mã/cùng nội dung, Then trả cùng giao dịch/kết quả hoặc tiến độ hiện tại dù R-A thắng, thua hay còn xử lý. Không tạo đơn, bộ giữ, lượt tiêu thụ mã hay khoản thu thứ hai do gửi lại.
- **AC4 — Nội dung xung đột:** Given R-A gắn với giỏ hai bình, When A dùng lại R-A với một bình, Then phát hiện khác nội dung và không sửa âm thầm giỏ gốc. Nếu khách xác nhận một yêu cầu mới, phải tính lại tồn, điều kiện ưu đãi, kiện và tiền; không dùng kết quả 768.000 đồng của giỏ cũ.
- Giữ đủ chỉ chứng minh tài nguyên đã được dành cho giao dịch; chưa chứng minh thu thành công 768.000 đồng. Cần kết quả thanh toán hợp lệ gắn giao dịch gốc; nếu kết quả chưa rõ thì theo dõi xác minh, không báo đã thu hoặc tạo một lần thu mới không kiểm soát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổ hợp “Đen, L” không được kinh doanh phải khác với một SKU hợp lệ đang hết hàng?
2. Hai kho cộng lại còn đủ tồn vật lý có bảo đảm chốt được đơn đến một địa chỉ cụ thể không? Cần kiểm tra thêm những gì?
3. Vì sao khoản giảm đơn cần được phân bổ về dòng ngay cả khi màn hình thanh toán chỉ hiển thị một tổng phải trả?
4. Khi một chiếc đã giữ được xuất giao, vì sao không được tiếp tục trừ khả dụng thêm một lần nữa?
5. Vì sao sửa giỏ trước chốt và trả một phần sau chốt không nhất thiết áp dụng cùng cách kiểm tra lại ngưỡng ưu đãi?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. **Không được kinh doanh là thiếu một biến thể bán được trong danh mục; hết hàng là biến thể có tồn tại nhưng hiện không có nguồn khả dụng.** Cách thể hiện và xử lý khác nhau: không tự sinh AO-DEN-L từ tích các thuộc tính, trong khi một SKU đang hết hàng vẫn có danh tính, giá và lịch sử riêng để tra cứu.
2. **Không.** Phải xét đúng SKU, phần đã giữ/cách ly, kho có phục vụ địa chỉ và có được phép cấp hàng không, cùng chính sách tách dòng và chấp nhận toàn giỏ. Một chiếc ở kho không phục vụ được khách không thay thế cho một chiếc khả dụng tại kho đủ điều kiện.
3. **Hậu mãi xảy ra theo dòng và phần lượng.** Phân bổ giúp tính được tiền khách thực trả cho món bị hủy/trả và truy lại ưu đãi đã chốt; nếu chỉ lưu tổng giảm thì nhiều cách chia có thể tạo các khoản hoàn khác nhau. Tổng phân bổ vẫn phải khớp khoản giảm và quy tắc làm tròn phải ổn định.
4. **Chiếc đó đã rời khả dụng từ lúc giữ.** Khi xuất giao, tồn vật lý giảm một và phần giữ của chính chiếc đó giảm một; theo công thức của bộ mẫu, hai tác động bù nhau ở khả dụng. Trừ thêm khả dụng sẽ làm mất một chiếc không có thật và có thể khiến hệ thống báo thiếu sai.
5. **Trước chốt, bộ mẫu xét lại giỏ hiện hành để khách chấp nhận số tiền đúng; sau chốt, quyền lợi dựa trên điều kiện đã được xác nhận.** Ca trả một phần của bài này giữ nguyên phân bổ và không thu hồi ưu đãi của hàng giữ lại. Một chính sách thực tế khác có thể quy định khác, nhưng phải được chốt và truy vết, không lấy mặc định của màn hình giỏ áp ngược cho đơn cũ.

</details>

## Checklist nghiệm thu

- [ ] Danh sách SKU chỉ chứa các tổ hợp được kinh doanh; tổ hợp không tồn tại không dùng tồn của biến thể khác.
- [ ] Giá, đơn vị số lượng và thuộc tính được chốt theo từng SKU/dòng, không chỉ theo sản phẩm cha.
- [ ] Mỗi SKU có tồn theo đúng hai kho, nêu rõ phần đã giữ và cách ly không giao nhau để tính khả dụng.
- [ ] Kho được chọn có phục vụ địa chỉ; quy tắc ưu tiên và quyền tách dòng/kiện có kết quả mong đợi cụ thể.
- [ ] Giữ thành công phải đủ toàn giỏ; thất bại giải phóng đúng giữ tạm của lần thử, bảo toàn giữ của đơn khác.
- [ ] Thứ tự tính ưu đãi, nền xét ngưỡng và quy tắc thay thế V-60/V-15 được kiểm tra, không cộng hai mã.
- [ ] Tổng giảm phân bổ đến dòng/đơn vị và kiện khớp khoản giảm đã chốt, kể cả khi phải phân bổ đồng lẻ.
- [ ] Hỗ trợ phí giao không nhân theo số kiện và không lẫn với khoản giảm tiền hàng.
- [ ] Ca tồn cuối và gửi lại cùng mã không tạo cam kết, giữ hàng, lượt ưu đãi hay khoản thu trùng; khác nội dung phải bị phát hiện.
- [ ] Giao từng phần, trả từng phần và hoàn tiền được đối chiếu theo đúng lượng và tiền còn có thể xử lý, không tự nhập lại tồn bán được chỉ vì đã hoàn tiền.

## Ghi nhớ khi bàn giao bộ mẫu

Cửa hàng mẫu có giá trị khi người khác có thể lấy cùng dữ liệu đầu vào và giải thích được cùng kết quả: chọn đúng SKU, giữ đúng kho, tính đúng các lớp ưu đãi và hoàn đúng phần khách đã trả. Danh mục, tồn và mã giảm không phải ba bộ cấu hình độc lập; chúng gặp nhau ở dòng giỏ và dòng đơn hàng.

Giữ riêng hai loại thay đổi: giỏ chưa chốt được tính lại theo điều kiện hiện hành, còn đơn đã chốt phải truy được điều kiện khách đã xác nhận. Với mỗi sự kiện phía sau, đối chiếu cả hàng, tiền và quyền lợi thay vì chỉ đổi một trạng thái tổng. Khi bộ mẫu giải được tồn cuối, gửi lại yêu cầu và trả một phần mà không phá các tổng đối soát, nó mới đủ tốt để làm nền cho những bài phân tích nghiệp vụ tiếp theo.

## Tài liệu tham khảo

1. [Shopify Help Center — Using SKUs to manage inventory](https://help.shopify.com/en/manual/products/details/sku). Tra cứu định danh sản phẩm/biến thể và việc dùng cùng SKU ở nhiều địa điểm nhưng quản lý lượng tồn riêng; đối chiếu danh mục mẫu, không coi quy ước mã của bài là cấu hình bắt buộc của Shopify.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states). Đối chiếu tồn tại kho với phần có thể bán, đã cam kết và không được bán, cùng thông tin trạng thái theo địa điểm; dùng để kiểm tra vì sao tồn vật lý không đồng nghĩa khả dụng.
3. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra cứu các lớp giảm sản phẩm, giảm đơn và giảm phí giao, điều kiện cho phép kết hợp và thứ tự tính. Các mã, ngưỡng, mức trần, quy tắc chọn mã và chính sách hoàn trong Mây Shop là giả định của bài, không khẳng định Shopify mặc định thực hiện đúng toàn bộ bộ quy tắc này.
