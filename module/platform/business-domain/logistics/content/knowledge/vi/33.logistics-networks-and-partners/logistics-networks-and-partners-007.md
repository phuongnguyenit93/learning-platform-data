# Phân bổ đơn đa kênh cho nhiều kho và nhiều đơn vị giao hàng

> **Trọng tâm bài học:** Phân bổ đơn đa kênh phải ghép được kho có hàng, năng lực xử lý và dịch vụ giao giữ đúng cam kết, không chỉ chọn kho gần hoặc cước thấp. **Nguyên tắc cốt lõi:** Chỉ tối ưu trong tập phương án hợp lệ; mọi giữ chỗ, bàn giao, kết quả giao và khoản COD phải truy vết được đến đúng phần hàng và bằng chứng tương ứng.

## Mục tiêu học tập

- Phân biệt quyết định chọn kho với chọn dịch vụ giao, đồng thời liên kết đơn hàng, phần đáp ứng, kiện, vận đơn và lần giao.
- Tính tồn có thể phân bổ và kiểm tra năng lực kho, đối tác theo cùng khung thời gian và đơn vị đo.
- Lập bảng loại phương án theo ràng buộc cứng trước khi xếp hạng chi phí và số kiện.
- Thiết kế quy tắc giữ chỗ, tái phân bổ và kiểm tra lại sau đóng gói để không xuất trùng giữa các kênh.
- Kiểm chứng trạng thái giao một phần và COD từ nhật ký quét, POD và bảng kê khi có trùng lặp, sai thứ tự hoặc mất kết nối.

Một doanh nghiệp có thể nhận đơn từ sàn thương mại điện tử, website, cửa hàng và kênh bán hàng có nhân viên hỗ trợ, nhưng cùng sử dụng một mạng lưới kho và đối tác giao hàng. Bài toán không chỉ là chọn kho gần nhất rồi chọn cước rẻ nhất. Một phương án chỉ thực hiện được khi đồng thời có hàng khả dụng, năng lực xử lý tại kho, dịch vụ giao phù hợp, quyền sử dụng dịch vụ đó của kênh bán và khả năng giữ lời hứa với khách.

Bài học tập trung vào hàng hóa thông thường, không nguy hiểm. Dữ liệu theo dõi chỉ phục vụ vận hành được cho phép, với thông tin cần thiết được chia sẻ minh bạch cho bên thực hiện. Các mã, mức phí, giới hạn và thời gian dưới đây là dữ liệu giả định để phân tích nghiệp vụ, không phải chính sách thực tế của đối tác nào.

## 1. Phân bổ cái gì và ở thời điểm nào?

Cần tách hai quyết định có liên hệ nhưng không đồng nhất:

- **Phân bổ đáp ứng đơn:** chọn kho, số lượng từng dòng hàng và thời điểm xuất cho nhu cầu của đơn.
- **Phân bổ vận chuyển:** chọn dịch vụ giao hàng cho từng kiện hoặc lô kiện đã xác định, trong phạm vi phương án đáp ứng đơn.

Kho quyết định hàng có thể được chuẩn bị ở đâu. Đơn vị giao hàng quyết định kiện được tiếp nhận và giao theo dịch vụ nào. Chọn hai bên độc lập có thể tạo ra phương án không thể bàn giao, chẳng hạn kho chuẩn bị xong sau chuyến lấy hàng cuối của đối tác được chọn.

### Các đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong phân bổ | Quan hệ cần lưu |
|---|---|---|
| Đơn hàng | Cam kết thương mại với khách qua một kênh bán | Mã đơn nội bộ và mã đơn nguồn; dòng hàng, số lượng, tiền và lời hứa giao |
| Phần đáp ứng đơn | Phần số lượng được giao cho một kho xử lý | Tham chiếu đơn, kho, dòng hàng, số lượng giữ chỗ và phiên bản phân bổ |
| Kiện hàng | Đơn vị đóng gói vật lý để xuất, trung chuyển và giao | Mã kiện, nội dung thực đóng, kho xuất và quan hệ với đơn |
| Vận đơn | Hồ sơ vận chuyển do bên vận chuyển tiếp nhận | Mã vận đơn theo đối tác, dịch vụ, các kiện nằm trong phạm vi vận đơn |
| Lần giao | Một lần thực hiện việc giao đến người nhận | Mã lần giao, thời gian, kết quả, lý do và bằng chứng tương ứng |

Một đơn có thể tách thành nhiều phần đáp ứng và nhiều kiện. Một vận đơn có thể quản lý một hoặc nhiều kiện nếu dịch vụ hỗ trợ; không được mặc định mọi đối tác đều dùng quan hệ một kiện bằng một vận đơn. Giao lại là một lần giao khác, không tự động là đơn mới hoặc kiện mới.

Ở lúc chọn kho, kích thước kiện có thể mới là dự kiến. Sau đóng gói, số kiện, khối lượng hoặc kích thước thực tế có thể thay đổi. Vì vậy, kết quả phân bổ ban đầu là một **phương án có phiên bản**, cần được kiểm tra lại khi có dữ liệu thực trước khi xác nhận bàn giao.

### Các mốc quyết định

1. **Tiếp nhận đơn hợp lệ:** chuẩn hóa thông tin đủ dùng nhưng giữ nguyên mã nguồn và cam kết của kênh.
2. **Lập phương án khả thi:** đánh giá kho, cách tách và dịch vụ giao dự kiến.
3. **Giữ tài nguyên:** giữ hàng và năng lực cần thiết trong thời hạn xác định.
4. **Xác nhận xử lý:** kho nhận việc; đối tác xác nhận yêu cầu hoặc hạn mức dịch vụ theo cơ chế đã thỏa thuận.
5. **Đóng gói và tạo hồ sơ vận chuyển:** kiểm tra lại các điều kiện phụ thuộc kiện thực tế.
6. **Bàn giao thực tế:** nhật ký quét và xác nhận bàn giao xác định ai đang chịu trách nhiệm vật lý.

Có nhãn vận chuyển không đồng nghĩa đối tác đã nhận kiện. Có giữ tồn không đồng nghĩa kho đã nhặt được hàng. Mỗi mốc cần bằng chứng riêng.

## 2. Chuẩn hóa nhu cầu từ nhiều kênh mà không làm mất ràng buộc

Đơn từ các kênh khác nhau có thể dùng tên trạng thái, mã dịch vụ và cách tính phí khác nhau. Hệ thống phân bổ cần một biểu diễn nội bộ chung, đồng thời giữ phần điều kiện riêng của nguồn đơn.

| Nhóm dữ liệu | Nội dung cần cho quyết định | Sai sót nếu bỏ qua |
|---|---|---|
| Nguồn đơn | Kênh, tài khoản bán, mã đơn nguồn và phiên bản cập nhật | Nhận lại cùng thông điệp thành đơn mới |
| Hàng hóa | SKU chuẩn, đơn vị tính, số lượng còn phải đáp ứng | Coi một thùng là một sản phẩm lẻ hoặc xuất bù trùng |
| Điểm giao | Địa chỉ đã xác minh đủ mức cần thiết, vùng phục vụ | Chọn dịch vụ không nhận tuyến hoặc sai phụ phí |
| Cam kết | Hạn xuất, hạn bàn giao, khoảng giao đã hứa, múi giờ | Đạt thời gian xử lý nội bộ nhưng trễ cam kết với khách |
| Thanh toán | Trả trước/COD, số tiền còn phải thu và người chịu phí | Thu cả phần khách đã trả hoặc thu trùng giữa các kiện |
| Quy tắc kênh | Cho phép tách hay không, kho được dùng, dịch vụ bắt buộc | Phương án vận hành được nhưng vi phạm điều kiện của kênh |
| Ưu tiên | Tiêu chí ưu tiên đã được doanh nghiệp duyệt | Một kênh chiếm toàn bộ tồn hoặc năng lực mà không có chủ đích |

Khóa chống tiếp nhận trùng có thể là tổ hợp `kênh + tài khoản bán + mã đơn nguồn`, theo phạm vi duy nhất của từng nguồn. Cập nhật của đơn phải gắn phiên bản hoặc dấu hiệu thứ tự đủ tin cậy. Không lấy việc hai thông điệp đến gần nhau làm bằng chứng chúng là hai đơn khác nhau.

Không phải mọi trạng thái kênh đều cho phép xuất hàng. Ví dụ, đơn đang chờ thanh toán có thể chỉ được giữ hàng ngắn hạn; đơn thanh toán thành công mới được đưa vào hàng đợi xử lý. BA cần xác định rõ chính sách này với vận hành và thương mại, thay vì để tích hợp tự suy ra từ tên trạng thái.

**Nguyên tắc bảo toàn:** Tổng số lượng đã hủy, đã đáp ứng và còn phải đáp ứng phải khớp số lượng đặt hợp lệ sau các điều chỉnh được chấp nhận. Phần đang giữ chỗ là trạng thái bên trong của phần chưa xuất, không phải lượng được cộng thêm vào nhu cầu đơn.

## 3. Xác định khả năng đáp ứng của từng kho

### 3.1. Tồn vật lý chưa phải tồn có thể hứa giao

Một công thức nghiệp vụ đơn giản cho một SKU tại một kho là:

```text
Tồn có thể phân bổ = Tồn đủ điều kiện xuất
                    - Lượng đã giữ cho nhu cầu khác
                    - Phần đệm không được phân bổ
```

Trong công thức này, tồn đủ điều kiện xuất đã loại hàng hỏng, hàng cách ly và hàng chưa được phép xuất. Nếu nguồn dữ liệu đã trừ các lượng đó thì không trừ lần thứ hai. Định nghĩa từng trường phải gắn với nguồn và thời điểm chụp dữ liệu.

Hàng đang chuyển giữa hai kho không đồng thời là hàng sẵn sàng của cả hai. Chỉ tính hàng dự kiến về vào phương án giao tương lai nếu chính sách cho phép và thời điểm nhận, kiểm đếm, đưa vào vị trí xuất còn đáp ứng cam kết. Không trình bày nó như hàng đang sẵn có.

Tổng tồn hiển thị trên nhiều kênh là thông tin bán hàng, không thay thế việc giữ tồn tại kho. Nếu hai đơn cùng nhìn thấy hai sản phẩm cuối cùng, chỉ một thao tác giữ chỗ được phép sử dụng cùng lượng hàng đó. Khi xác nhận giữ thất bại, đơn còn lại phải được tính lại phương án, không tạo tồn âm để giữ nguyên kết quả cũ.

### 3.2. Năng lực xử lý cũng là tài nguyên hữu hạn

Kho có tồn nhưng chưa chắc xử lý kịp. Cần xét:

- Ca làm việc, thời gian ngừng nhận lệnh và lịch nghỉ.
- Năng lực nhặt, đóng gói và đưa hàng ra khu bàn giao theo khung giờ.
- Công việc đã cam kết, không chỉ đơn đã hoàn tất.
- Vật tư đóng gói hoặc thiết bị cần cho loại kiện thông thường đang xét.
- Thời gian từ lúc phát lệnh đến lúc kiện thực sự sẵn sàng cho đối tác nhận.

Đơn vị đo năng lực phải nhất quán. “Còn 20 đơn” không thể so trực tiếp với “còn 20 kiện” nếu một đơn có thể tách ba kiện. Khi chỉ có dự báo số kiện, cần lưu giả định và kiểm tra lại sau đóng gói.

### 3.3. Kho gần nhất chưa chắc là phương án tốt nhất

Một kho gần khách nhưng thiếu một dòng hàng có thể buộc tách đơn. Một kho xa hơn nhưng đủ toàn bộ hàng và còn chuyến lấy hàng có thể giao sớm hơn, ít kiện hơn và giảm rủi ro COD. Khoảng cách chỉ là một yếu tố sau khi kiểm tra tính thực hiện được.

## 4. Xây dựng tập phương án hợp lệ trước khi tối ưu

Phải phân biệt **ràng buộc cứng** và **tiêu chí lựa chọn**. Không dùng điểm giá thấp để bù cho việc không giao được đúng hạn.

### Ràng buộc cứng thường gặp

| Ràng buộc | Câu hỏi phải trả lời | Ví dụ lý do loại |
|---|---|---|
| Tồn hàng | Kho có đủ số lượng được phép dùng không? | `INSUFFICIENT_ALLOCATABLE_STOCK` |
| Tách đơn | Kênh và khách có cho phép số lần nhận hàng này không? | `SPLIT_NOT_ALLOWED` |
| Năng lực kho | Kiện có sẵn sàng trước mốc cần bàn giao không? | `WAREHOUSE_CAPACITY_EXCEEDED` |
| Phạm vi dịch vụ | Đối tác nhận từ kho này và giao được vùng này không? | `LANE_NOT_SUPPORTED` |
| Đặc điểm kiện | Khối lượng, kích thước và loại hàng có nằm trong giới hạn không? | `PACKAGE_OUT_OF_SERVICE_LIMIT` |
| COD | Dịch vụ có hỗ trợ và hạn mức có đủ không? | `COD_LIMIT_EXCEEDED` |
| Ràng buộc kênh | Được sử dụng đối tác, kho và dịch vụ này không? | `CHANNEL_SERVICE_RESTRICTED` |
| Thời gian | Dự kiến sẵn sàng, lịch lấy và thời gian giao có giữ được lời hứa không? | `PROMISE_NOT_FEASIBLE` |
| Năng lực đối tác | Còn hạn mức được xác nhận ở tuyến và khung giờ đó không? | `CARRIER_CAPACITY_EXCEEDED` |

Giờ cắt nhận phải gắn đúng mốc: giờ gửi yêu cầu lấy hàng, giờ kiện sẵn sàng hay giờ xe rời kho. BA cần xác nhận cách hiểu với đối tác. Nếu phải đặt chuyến trước 14:00 và có hàng sẵn sàng trước 15:00 thì thỏa một trong hai điều kiện là chưa đủ.

Sau khi có tập phương án hợp lệ, doanh nghiệp mới xếp hạng theo thứ tự ưu tiên được duyệt, chẳng hạn:

1. Giữ lời hứa giao với mức rủi ro chấp nhận được.
2. Hạn chế tách đơn và số lần khách phải nhận.
3. Giảm tổng chi phí thực hiện trong nhóm còn lại.
4. Cân bằng sử dụng năng lực và duy trì nguồn hàng cho nhu cầu đã được ưu tiên.

Nếu dùng điểm tổng hợp, phải quy định cách chuẩn hóa và trọng số. Cộng trực tiếp “30.000 đồng + 2 giờ + 1 kiện” không tạo thành thước đo có nghĩa. Một thứ tự ưu tiên rõ ràng thường dễ giải thích hơn một điểm số khó truy vết.

### Chi phí phải tính trên cả phương án

Chi phí so sánh có thể gồm đóng gói, vận chuyển theo từng kiện, phí thu hộ và phí dịch vụ phát sinh theo hợp đồng. Cước dự kiến cần nêu những gì đã bao gồm. Rủi ro giao lại hoặc hoàn có thể được đưa vào đánh giá nếu có dữ liệu và chính sách rõ ràng; không tự gán xác suất để làm đẹp kết quả.

Không được chỉ so cước của một kiện ở kho A với tổng chi phí hai kiện ở kho B. Cùng một phương án cần dùng cùng phạm vi chi phí và cùng mức độ chắc chắn của dữ liệu.

## 5. Luồng phân bổ và xác nhận tài nguyên

```mermaid
flowchart TD
    A[Đơn hợp lệ từ kênh] --> B[Chuẩn hóa nhu cầu và cam kết]
    B --> C[Lấy tồn và năng lực có thời điểm hiệu lực]
    C --> D[Lập phương án kho và cách tách]
    D --> E[Ghép dịch vụ giao phù hợp]
    E --> F{Có phương án hợp lệ?}
    F -- Không --> G[Chờ xử lý với lý do cụ thể]
    F -- Có --> H[Xếp hạng phương án]
    H --> I[Giữ hàng và năng lực có thời hạn]
    I --> J{Xác nhận đủ tài nguyên?}
    J -- Không --> K[Thu hồi giữ chỗ không còn dùng]
    K --> C
    J -- Có --> L[Phát lệnh xử lý tại kho]
    L --> M[Đóng gói và kiểm tra dịch vụ theo kiện thực]
    M --> N[Tạo hồ sơ vận chuyển]
    N --> O[Bàn giao có quét và bằng chứng]
```

Trong thực tế, hệ thống kho, quản lý đơn và đối tác thường không xác nhận cùng lúc. Yêu cầu nghiệp vụ cần mô tả rõ:

- Mỗi yêu cầu giữ chỗ có mã, phiên bản phương án, thời hạn và trạng thái.
- Nếu giữ hàng thành công nhưng không giữ được năng lực giao, phương án chưa được coi là xác nhận toàn bộ.
- Các giữ chỗ không còn dùng phải được giải phóng có kiểm chứng; thông điệp gửi đi không phải bằng chứng giải phóng thành công.
- Nếu chờ phản hồi quá lâu, chuyển sang trạng thái “chưa rõ kết quả” hoặc hàng đợi kiểm tra, không mặc định thất bại rồi tạo một yêu cầu tương đương mới.
- Thao tác thử lại dùng cùng định danh nghiệp vụ khi vẫn là cùng một ý định, tránh giữ hàng hoặc tạo vận đơn hai lần.

Không phải đối tác nào cũng cho giữ hạn mức qua hệ thống. Nếu chỉ có hạn mức nội bộ hoặc số liệu lịch sử, phải ghi đúng mức bảo đảm đó. Đánh giá “dự kiến còn chỗ” không được hiển thị thành “đối tác đã nhận vận chuyển”.

### Xử lý đồng thời giữa các kênh

Hai kênh có thể cùng gửi đơn khi còn một suất xử lý. Doanh nghiệp cần quy tắc xếp hàng minh bạch: thời điểm được chấp nhận, hạn giao, nhóm ưu tiên đã phê duyệt và quy tắc phá hòa. Thời điểm kênh tạo đơn và thời điểm hệ thống nội bộ nhận được đơn không luôn giống nhau; phải chọn trường nào làm căn cứ và cách xử lý đơn đến muộn.

Mỗi tài nguyên chỉ được trừ một lần theo lần giữ thành công. Nếu không, hai phương án đều có thể “hợp lệ” trên ảnh chụp ban đầu nhưng vượt năng lực ngay sau khi cùng được xác nhận.

## 6. Sản phẩm mẫu: hai kho, hai đối tác, ba đơn

Đây là một tình huống giả định độc lập. Ngày `D0` là ngày xử lý; mọi giờ trong ví dụ theo `Asia/Ho_Chi_Minh`. Ba đơn đều giao vào vùng `V1`, hạn đã hứa là 18:00 ngày `D+1`. Tại 14:00 ngày `D0`, hệ thống xét lần lượt `MP-01`, `WEB-02`, `WEB-03` theo thứ tự được chấp nhận. Không có đơn ưu tiên cao hơn chen vào trong phép tính này.

Quy ước: mỗi phương án không tách của một đơn đóng vừa một kiện chuẩn; phí bên dưới là phí trọn cho một kiện chuẩn, chưa xét các dịch vụ bổ sung vì tình huống không sử dụng chúng. Năng lực kho và đối tác trong bảng là số suất kiện **còn lại** sau các cam kết khác. Phần đệm tồn bằng 0.

### Tồn và khả năng xử lý tại 14:00

| Kho | SKU | Tồn đủ điều kiện xuất | Đã giữ cho nhu cầu khác | Có thể phân bổ |
|---|---|---:|---:|---:|
| HN | A | 5 | 3 | 2 |
| HN | B | 4 | 0 | 4 |
| BN | A | 8 | 2 | 6 |
| BN | B | 3 | 1 | 2 |

| Kho | Năng lực còn lại trong khung đang xét | Kiện dự kiến sẵn sàng nếu nhận lệnh lúc 14:00 |
|---|---:|---|
| HN | 2 kiện | 14:30 ngày D0 |
| BN | 2 kiện | 14:45 ngày D0 |

Để tách riêng bài toán phân bổ, giả định hai kho xác nhận các thời điểm sẵn sàng trên cho các suất còn lại trong bảng, không phát sinh chờ xử lý giữa những đơn của ví dụ.

### Dịch vụ giao hàng cho vùng V1

| Dịch vụ | Kho xuất | Giờ kiện phải sẵn sàng ngày D0 | Dự kiến giao | Hạn mức COD/kiện | Phí/kiện | Suất còn lại |
|---|---|---|---|---:|---:|---:|
| X-N1 | HN | 15:00 | Trước 18:00 ngày D+1 | 2.000.000 đ | 24.000 đ | 1 |
| X-N1 | BN | 16:00 | Trước 18:00 ngày D+1 | 2.000.000 đ | 30.000 đ | 1 |
| Y-N2 | HN | 14:15 | Trước 18:00 ngày D+2 | 5.000.000 đ | 18.000 đ | 3 |
| Y-N2 | BN | 15:00 | Trước 18:00 ngày D+2 | 5.000.000 đ | 22.000 đ | 3 |

Giả định cả hai dịch vụ đều đáp ứng loại kiện, được các kênh cho phép dùng và không có hạn đặt chuyến riêng ngoài các mốc đã nêu. Mọi hạn mức trong bảng được xác nhận trước lúc phát lệnh kho.

### Nhu cầu

| Đơn | Kênh | Hàng còn phải đáp ứng | Tách kho | Thanh toán |
|---|---|---|---|---|
| MP-01 | Sàn | A × 3, B × 1 | Không được tách | Trả trước |
| WEB-02 | Website | A × 2, B × 2 | Được tách nếu cần | COD 624.000 đ cho phương án một kiện từ HN |
| WEB-03 | Website | A × 1 | Được tách nếu cần | Trả trước |

### Bước 1: phân bổ MP-01

- HN không đủ A: có thể phân bổ 2 nhưng cần 3. Lấy A từ hai kho không hợp lệ vì kênh không cho tách.
- BN đủ A × 3 và B × 1, còn năng lực kho.
- X-N1 tại BN nhận kiện sẵn sàng 14:45 trước giờ 16:00 và đáp ứng hạn D+1.
- Y-N2 tại BN rẻ hơn nhưng chỉ giao D+2, nên bị loại trước bước so phí.

Chọn **BN + X-N1**, một kiện, phí 30.000 đ. Sau xác nhận giữ chỗ, BN còn A = 3, B = 1; kho còn 1 suất; X-N1 từ BN còn 0 suất.

### Bước 2: phân bổ WEB-02

- HN có A × 2 và B × 4, đủ toàn bộ nhu cầu.
- X-N1 từ HN đáp ứng giờ sẵn sàng, hạn giao và COD 624.000 đ, thấp hơn hạn mức 2.000.000 đ.
- Y-N2 từ HN vừa không đạt giờ kiện sẵn sàng 14:15, vừa không đạt ngày giao đã hứa.
- Không có lý do tách khi phương án một kho đang đáp ứng đầy đủ và phù hợp quy tắc ưu tiên hạn chế số kiện.

Chọn **HN + X-N1**, một kiện, phí 24.000 đ. Sau xác nhận, HN còn A = 0, B = 2; kho còn 1 suất; X-N1 từ HN còn 0 suất.

### Bước 3: xét WEB-03

HN hết A có thể phân bổ. BN còn A = 3 và còn suất xử lý kho, nhưng X-N1 từ BN đã hết suất. Y-N2 còn suất nhưng không đáp ứng hạn D+1.

Kết quả đúng là **chưa có phương án hợp lệ**, không phải “BN + Y-N2 vì vẫn còn hàng”. Ghi nhận lý do thiếu năng lực giao phù hợp lời hứa. Có thể tính lại khi có thêm suất X-N1 được xác nhận, hoặc xem xét đổi cam kết theo quy trình được phép. Không tự lùi ngày hứa hoặc tự đặt dịch vụ ngoài phạm vi được kênh chấp nhận.

Trong ví dụ này, WEB-03 không tạo giữ chỗ lâu dài khi chưa có phương án đủ điều kiện. Nếu quá trình kiểm tra đã tạo giữ chỗ tạm thì phải thu hồi theo đúng mã giữ chỗ. Doanh nghiệp có thể chọn chính sách giữ hàng ngắn hạn để chờ vận chuyển, nhưng phải công bố thời hạn và ảnh hưởng đến các đơn khác.

### Kết quả kiểm tra bảo toàn

| Tài nguyên | Ban đầu có thể dùng | Đã dùng cho MP-01 | Đã dùng cho WEB-02 | Còn sau hai đơn |
|---|---:|---:|---:|---:|
| HN / A | 2 | 0 | 2 | 0 |
| HN / B | 4 | 0 | 2 | 2 |
| BN / A | 6 | 3 | 0 | 3 |
| BN / B | 2 | 1 | 0 | 1 |
| Suất X-N1 từ HN | 1 | 0 | 1 | 0 |
| Suất X-N1 từ BN | 1 | 1 | 0 | 0 |

Tổng phí vận chuyển dự kiến của hai đơn đã phân bổ là 30.000 + 24.000 = **54.000 đ**. WEB-03 chưa được tính phí như một đơn đã xác nhận. Bảng cho thấy “mạng lưới còn tồn” và “đơn có phương án giao đúng hẹn” là hai kết luận khác nhau.

### Hồ sơ đầu ra và diễn biến khép kín của phương án

Hồ sơ phiên bản `PB-01` tại 14:00 D0 lưu kết quả sau. Các mã kiện và vận đơn dưới đây là mã minh họa nội bộ, không phải mã SSCC hay mã của một đối tác có thật.

| Đơn / phần đáp ứng | Kho, hàng được giữ | Kiện / vận đơn sau đóng gói | Dịch vụ, phí dự kiến | Trạng thái quyết định và COD |
|---|---|---|---|---|
| MP-01 / F-MP-01 | BN: A × 3, B × 1 | K-MP-01 / VD-MP-01 | X-N1, 30.000 đ | Xác nhận khi đủ giữ chỗ; trả trước, COD = 0 |
| WEB-02 / F-WEB-02 | HN: A × 2, B × 2 | K-WEB-02 / VD-WEB-02 | X-N1, 24.000 đ | Xác nhận khi đủ giữ chỗ; COD = 624.000 đ |
| WEB-03 / chưa phát sinh phần đáp ứng đã xác nhận | Không giữ lâu dài trong chính sách ví dụ | Không tạo kiện hoặc vận đơn | Chưa có dịch vụ hợp lệ | Chờ năng lực; lý do `CARRIER_CAPACITY_EXCEEDED` với BN + X-N1, `PROMISE_NOT_FEASIBLE` với BN + Y-N2 |

Để theo dõi đầu-cuối, bổ sung diễn biến giả định cho **chính phương án một kiện mỗi đơn này**: hai kho xác nhận giữ hàng và suất xử lý, X-N1 xác nhận hai suất tương ứng; đóng gói thực tế vẫn nằm trong giới hạn kiện chuẩn và COD. Các sự kiện sau đều có mã riêng và bằng chứng hợp lệ:

| Mốc | Sự kiện và bằng chứng | Kết quả phải ghi nhận |
|---|---|---|
| 14:50 D0 | Quét bàn giao K-WEB-02 và bảng kê hai bên xác nhận VD-WEB-02 | Một kiện từ HN đã bàn giao trước 15:00; chuyển trách nhiệm vật lý cho X-N1 |
| 15:10 D0 | Quét bàn giao K-MP-01 và bảng kê hai bên xác nhận VD-MP-01 | Một kiện từ BN đã bàn giao trước 16:00; không dùng thêm suất mới |
| 15:00 D+1 | POD của lần giao L-MP-01 xác nhận nhận đủ A × 3, B × 1 | MP-01 giao đủ đúng hẹn, không ghi thu COD vì đơn trả trước |
| 16:00 D+1 | POD của lần giao L-WEB-02 xác nhận nhận đủ A × 2, B × 2; báo thu 624.000 đ | WEB-02 giao đủ đúng hẹn; COD mới ở mức được báo đã thu |
| D+2 | Bảng kê xác nhận 624.000 đ và khoản chuyển phân bổ riêng cho VD-WEB-02 bằng 624.000 đ; giả định không có khấu trừ | COD đối chiếu khớp và đã nhận tiền; không cộng phí 24.000 đ thêm vào COD đã định |

WEB-03 vẫn là ngoại lệ chưa có phương án. Nó không được báo đã xuất theo kết quả thành công của hai đơn khác, không sinh nghĩa vụ COD và không được tự thay hạn hứa. Trạng thái này phải có người phụ trách xử lý ngoại lệ, kiểm tra lại khi năng lực thay đổi và áp dụng quy trình thông báo của kênh nếu có nguy cơ trễ.

### Ba lựa chọn thiết kế và tiêu chí nghiệm thu

1. **Lưu lý do loại trước giá:** MP-01 không dùng HN vì thiếu A và không được tách; WEB-03 không dùng Y-N2 vì trễ lời hứa. Thiết kế này giúp giải thích quyết định mà không dùng cước rẻ để che một phương án không thể thực hiện.
2. **Khóa tài nguyên theo phiên bản:** `PB-01` liên kết từng giữ chỗ với kho/SKU và suất kiện của từng tuyến. Đóng gói vẫn phải xác minh lại trước bàn giao vì thay đổi từ một thành hai kiện sẽ làm sai cả suất, phí lẫn COD nếu dùng nguyên kết quả cũ.
3. **Tách hoàn thành hàng và tiền:** POD đủ cho kết luận kết quả giao theo chính sách đã định, nhưng không chứng minh đã nhận khoản chuyển COD. Liên kết vận đơn với bảng kê và khoản chuyển giữ được dấu vết tiền mà không sửa sai trạng thái vật lý.

| Mã | Given — điều kiện | When — tác động | Then — kết quả nghiệm thu |
|---|---|---|---|
| AC-01 | Nhu cầu và tài nguyên đúng các bảng đầu vào | Xét MP-01, WEB-02 rồi WEB-03 | Chỉ hai đơn đầu được xác nhận; tồn và suất còn lại khớp bảng bảo toàn, tổng phí dự kiến 54.000 đ |
| AC-02 | K-WEB-02 có nhãn nhưng chưa có xác nhận bàn giao | Kênh hỏi trạng thái vận chuyển | Chỉ báo chuẩn bị tại kho, chưa báo đối tác đang giữ kiện |
| AC-03 | K-WEB-02 đã có POD hợp lệ lúc 16:00 D+1 | Nhận lại cùng sự kiện POD hoặc nhận sự kiện đang chuyển xảy ra trước POD | Không tăng lượng giao, không cộng COD và không kéo lùi trạng thái; vẫn lưu lịch sử tiếp nhận |
| AC-04 | Hai đơn đã giao đủ, COD WEB-02 được báo thu 624.000 đ | Chưa có khoản chuyển tương ứng | Hàng có thể đã giao đủ nhưng tiền chưa được đánh dấu đã nhận; chỉ chốt tiền sau đối chiếu phù hợp |

## 7. Tách đơn, tách kiện và tiền thu hộ

Cho phép tách đơn không có nghĩa luôn nên tách. Phương án tách cần nêu được lợi ích cụ thể, chẳng hạn giữ cam kết cho phần hàng có sẵn, và chi phí phát sinh mà bên có quyền đã chấp nhận.

Cần xác định ít nhất:

- Tối đa bao nhiêu kho, kiện hoặc đợt giao cho một đơn.
- Có cho tách số lượng của cùng một dòng hàng hay chỉ tách theo dòng.
- Có được giao một phần khi phần còn lại chưa có lịch hay không.
- Phí tăng thêm do ai chịu; có được thay đổi tổng tiền đã báo khách hay không.
- Tiền COD được chia theo kiện hoặc vận đơn nào; ai có quyền sửa khi đổi cách đóng gói.
- Trạng thái nào được gửi về kênh khi một kiện đã giao nhưng kiện khác chưa xong.

### Nhánh minh họa COD độc lập

Nhánh sau chỉ minh họa kiểm soát tiền và giao một phần, **không cộng tiếp vào các suất hoặc chi phí của tình huống ở mục 6**. Giả sử WEB-02 được phép chuyển sang hai kiện theo một phương án khác đã được duyệt. Giá A là 100.000 đ/sản phẩm, B là 200.000 đ/sản phẩm. Tổng tiền hàng là 600.000 đ; phí khách phải trả giữ nguyên 24.000 đ. Trong nhánh này, quy tắc phân chia phí thu từ khách là 12.000 đ/kiện và không có trả trước hay giảm giá.

| Kiện | Nội dung | Tiền hàng | Phần phí khách trả | COD cần thu |
|---|---|---:|---:|---:|
| P1 | A × 2 | 200.000 đ | 12.000 đ | 212.000 đ |
| P2 | B × 2 | 400.000 đ | 12.000 đ | 412.000 đ |
| Tổng | A × 2, B × 2 | 600.000 đ | 24.000 đ | 624.000 đ |

Mỗi kiện có một vận đơn trong nhánh này. Phần phí khách trả là nghĩa vụ thương mại của khách, không mặc định bằng cước doanh nghiệp trả đối tác. Khi đối chiếu chi phí vận chuyển phải dùng bảng cước và phương án riêng.

Nếu P1 giao thành công và P2 giao không thành công:

- Đơn là **giao một phần**, không phải giao thành công toàn bộ.
- P1 có bằng chứng giao hợp lệ và COD kỳ vọng 212.000 đ.
- P2 chưa tạo nghĩa vụ ghi nhận đã thu 412.000 đ nếu thực tế chưa thu.
- Giao lại P2 dùng lần giao mới của P2; không cộng thêm 412.000 đ vào tổng nghĩa vụ khách chỉ vì có thêm lần giao.
- Không chuyển toàn bộ 624.000 đ sang P1 chỉ để “thu đủ đơn” nếu không có quy tắc và phê duyệt tương ứng.

Nếu doanh nghiệp cho phép khách nhận một phần **bên trong một kiện**, cần một quy trình riêng ghi được sản phẩm và số lượng thực nhận, hàng bị từ chối, việc đóng lại hoặc hoàn phần còn lại và COD sau điều chỉnh. Không suy ra điều này từ một cờ “cho tách đơn” ở bước phân bổ.

## 8. Sự kiện vận hành: bằng chứng để giữ trạng thái đúng

Một quyết định phân bổ tốt vẫn có thể bị phá hỏng bởi sự kiện đến trùng, đến muộn hoặc mất kết nối. Phải giữ ít nhất ba lớp trạng thái tách biệt:

1. **Đáp ứng đơn:** chưa phân bổ, đã giữ chỗ, kho đang xử lý, đã xuất, đáp ứng một phần hoặc đủ.
2. **Vật lý và vận chuyển:** kiện đang ở kho, đã bàn giao, đang chuyển, đang giao, giao thành công, giao không thành công hoặc đang hoàn.
3. **Thu hộ và đối soát:** cần thu, được báo đã thu, đã đối chiếu, đã nhận tiền hoặc có chênh lệch.

Không dùng một trạng thái “hoàn tất” duy nhất để che cả ba lớp.

### Dữ liệu tối thiểu của sự kiện

Mã sự kiện, hệ thống nguồn, đối tượng và mã tương ứng, loại sự kiện, thời điểm xảy ra, thời điểm nhận, địa điểm nghiệp vụ hoặc điểm bàn giao cần thiết, bên thực hiện, phiên bản nếu nguồn có, cùng tham chiếu bằng chứng. Với giao hàng cần liên kết mã lần giao; với COD cần số tiền, đơn vị tiền và tham chiếu sổ thu hoặc bảng kê phù hợp.

Chỉ thu thập thông tin người nhận và vị trí ở mức phục vụ nhiệm vụ được phép. Theo dõi kiện không phải quyền theo dõi cá nhân ngoài quá trình thực hiện dịch vụ.

### Nhật ký của nhánh P1/P2

| Sự kiện | Thời điểm xảy ra | Thời điểm nhận | Ý nghĩa xử lý |
|---|---|---|---|
| P1 giao thành công, lần giao L1, POD hợp lệ, báo thu 212.000 đ | 10:30 D+1 | 10:50 D+1 | Ghi P1 đã giao và số báo thu; đơn vẫn chưa giao đủ |
| Lặp lại đúng mã sự kiện giao P1 | 10:30 D+1 | 10:51 D+1 | Không tăng số lượng giao hoặc tiền thu lần nữa |
| P1 đang trung chuyển | 09:00 D+1 | 11:00 D+1 | Lưu lịch sử đến muộn; không kéo P1 về đang trung chuyển |
| P2 giao không thành công, lần giao L2, chưa thu tiền | 11:15 D+1 | 11:16 D+1 | Giữ phần P2 chưa giao; lưu lý do và hướng xử lý |
| Bảng kê xác nhận thu của P1 là 212.000 đ | Cuối ngày D+1 | Ngày D+2 | Đối chiếu với số kỳ vọng và số báo thu của P1 |
| Tiền thực chuyển cho P1 là 200.000 đ | Ngày D+2 | Ngày D+2 | Phát sinh chênh lệch phải kiểm tra, không đổi trạng thái vật lý |

Giả định ở dòng cuối: không có phí khấu trừ được thỏa thuận và khoản 200.000 đ chỉ thuộc P1. Chênh lệch chưa chuyển là **212.000 − 200.000 = 12.000 đ**. Nếu hợp đồng quy định khấu trừ phí, phải tính số chuyển ròng được chấp nhận và tách khoản phí khỏi thiếu tiền; không áp dụng kết luận thiếu 12.000 đ máy móc cho hợp đồng khác.

Một quét mã trùng không phải một kiện mới. Hai sự kiện có nội dung giống nhau nhưng khác mã cũng có thể phản ánh cùng một thao tác nguồn bị gửi lại; quy tắc nhận diện cần xét đối tượng và định danh nghiệp vụ phù hợp, đồng thời không xóa nhầm hai lần giao thực sự khác nhau.

Thứ tự thời gian không đủ cho mọi trường hợp. Sự kiện “đính chính giao nhầm” xảy ra sau giao thành công có thể thay đổi kết luận nếu đến từ bên có thẩm quyền và có bằng chứng. Nó phải là hành động đính chính có lý do, không phải tùy tiện cho phép bất kỳ thông điệp muộn nào đảo trạng thái.

## 9. Khi nào được tái phân bổ?

| Mốc hiện tại | Phạm vi thay đổi có thể xem xét | Kiểm soát bắt buộc |
|---|---|---|
| Mới lập phương án, chưa giữ gì | Chọn lại kho hoặc dịch vụ | Tính lại theo tồn và năng lực hiện hành |
| Đã giữ hàng, kho chưa xử lý | Chuyển phần đáp ứng sang kho khác | Thu hồi lệnh và giữ chỗ cũ, xác nhận không còn dùng rồi mới chốt phương án mới |
| Kho đang nhặt/đóng gói | Dừng hoặc đổi theo khả năng thực tế của kho | Xác nhận lượng đã nhặt, hoàn vị trí và giới hạn can thiệp |
| Đã tạo vận đơn, chưa bàn giao | Có thể đổi đối tác theo điều kiện hủy | Xác nhận trạng thái hủy vận đơn/nhãn cũ và tránh bàn giao bằng nhãn cũ |
| Đã bàn giao cho đối tác | Không coi là đơn chưa thực hiện để phân lại | Mở nghiệp vụ chuyển tiếp, thu hồi hoặc hoàn theo quyền và bằng chứng bàn giao |
| Đã giao một phần | Chỉ xét phần còn phải đáp ứng | Không xuất lại phần đã giao; khóa quan hệ hàng và COD của phần hoàn thành |

Một phản hồi chậm không phải bằng chứng lệnh cũ chưa được thực hiện. Ví dụ, yêu cầu tạo vận đơn hết thời gian chờ nhưng đối tác đã tạo mã. Trước khi tạo lại, phải tra cứu theo tham chiếu đã gửi hoặc đưa vào kiểm tra. Nếu tạo thêm vận đơn mới ngay, cùng kiện có thể có hai nhãn còn hiệu lực và hai nghĩa vụ COD bị báo sai.

### Mất kết nối lúc bàn giao

Thiết bị có thể lưu quét ngoại tuyến, nhưng giao diện phải cho biết “đã ghi cục bộ, chờ đồng bộ” thay vì khẳng định bên kia đã xác nhận. Khi đồng bộ lại, sự kiện giữ mã ban đầu và thời điểm thực tế. Không tạo lần bàn giao mới chỉ vì gửi lại dữ liệu.

Nếu mất kết nối khiến chưa rõ kiện đang do ai giữ, tạm dừng tái phân bổ kiện đó. Đối chiếu danh sách kiện bàn giao, xác nhận hai bên và bằng chứng liên quan trước khi giải phóng hàng hoặc phát lệnh thay thế. Điều này ngăn một kiện đang đi đường bị tính như còn trong kho.

## 10. Dữ liệu và dấu vết để giải thích quyết định

Mỗi kết quả phân bổ cần trả lời được: **Vì sao đơn này được giao cho kho và dịch vụ này, trong khi phương án khác bị loại?**

Một hồ sơ quyết định hữu ích gồm:

- Mã đơn, phiên bản nhu cầu và phiên bản phương án.
- Thời điểm đánh giá và múi giờ của các mốc vận hành.
- Số lượng từng dòng được giao cho từng kho.
- Ảnh chụp hoặc tham chiếu phiên bản tồn và năng lực dùng để quyết định.
- Danh sách phương án khả thi, phương án bị loại và mã lý do đủ giải thích.
- Quy tắc ưu tiên, phiên bản bảng cước và lịch dịch vụ.
- Giữ chỗ đã tạo, hết hạn, hủy hoặc xác nhận; bên chịu trách nhiệm xử lý.
- Quan hệ từ phần đáp ứng đến kiện, vận đơn và lần giao.
- Mọi can thiệp thủ công: người có quyền, lý do, phạm vi và tác động tới cam kết/COD.

Không cần sao chép toàn bộ dữ liệu cá nhân của đơn vào nhật ký quyết định. Dùng tham chiếu với quyền truy cập phù hợp khi có thể. Khi gửi dữ liệu cho đối tác, chỉ gửi phần cần thiết của các kiện mà đối tác thực hiện, không gửi toàn bộ đơn của các kênh khác.

### Quy tắc phiên bản đáng chú ý

Nếu khách đổi địa chỉ sau khi lập phương án, dịch vụ cũ có thể không còn phục vụ được. Kết quả phân bổ của phiên bản địa chỉ trước không được tự động áp dụng cho phiên bản mới. Tương tự, việc giảm số lượng, hủy một dòng hay đổi phương thức thanh toán phải dẫn đến kiểm tra lại lượng giữ, cước và COD liên quan.

## 11. Tiêu chí nghiệm thu theo rủi ro vận hành

Các tiêu chí dưới đây mô tả kết quả cần quan sát; dữ liệu ví dụ và chính sách chính thức của doanh nghiệp sẽ quyết định ngưỡng cụ thể.

| Tình huống kiểm tra | Kết quả chấp nhận được | Bằng chứng kiểm tra |
|---|---|---|
| Gửi lại cùng đơn từ một kênh | Không sinh thêm nhu cầu, giữ tồn hay phí vận chuyển | Mã đơn nguồn, đơn nội bộ và lịch sử tiếp nhận |
| Hai kênh tranh lượng tồn cuối | Tổng lượng giữ thành công không vượt tồn có thể phân bổ; đơn thua được tính lại hoặc chờ | Nhật ký giữ chỗ và số dư tồn theo kho/SKU |
| Đơn không cho tách nhưng không kho nào đủ | Không ghép nhiều kho để lách quy tắc | Phương án bị loại và mã lý do |
| Dịch vụ rẻ nhất giao trễ cam kết | Bị loại trước khi so giá | Lịch dịch vụ, hạn đã hứa và kết quả đánh giá |
| Kho chuẩn bị sau giờ cắt nhận | Không xác nhận chuyến lấy hàng không thể đáp ứng | Thời gian sẵn sàng và mốc cắt nhận đã thống nhất |
| Đóng gói ra hai kiện thay vì một | Kiểm tra lại hạn mức, năng lực, cước và COD trước bàn giao | Số kiện thực, phiên bản phương án và hồ sơ thay đổi |
| Giữ hàng thành công nhưng xác nhận giao thất bại | Chưa coi là phân bổ hoàn chỉnh; giữ chỗ không dùng được thu hồi theo chính sách | Mã giữ chỗ, phản hồi và kết quả giải phóng |
| Tạo vận đơn bị mất phản hồi | Kiểm tra yêu cầu cũ trước khi tạo ý định mới; không còn hai nhãn có hiệu lực cho cùng phạm vi | Tham chiếu gửi, tra cứu và trạng thái vận đơn |
| Quét bàn giao bị gửi trùng | Không tăng số kiện bàn giao hoặc trừ tồn hai lần | Mã sự kiện, danh sách kiện và số lần tác động |
| Quét đang chuyển đến sau POD hợp lệ | Không làm lùi trạng thái đã giao, vẫn giữ lịch sử | Thời điểm xảy ra/nhận và trạng thái suy ra |
| Một kiện giao, một kiện giao lại | Đơn giao một phần, chỉ phần chưa giao có lần giao tiếp theo | Nội dung kiện, POD và mã lần giao |
| Gửi trùng sự kiện thu COD | Số tiền ghi nhận không tăng lần hai | Sổ thu theo kiện/vận đơn và khóa nghiệp vụ |
| COD báo thu đúng nhưng chuyển thiếu | Mở chênh lệch theo điều kiện hợp đồng; không đổi kiện thành chưa giao | Bảng kê, khoản chuyển và phép đối chiếu |
| Bàn giao ngoại tuyến chưa đồng bộ | Hiển thị chưa xác nhận đầy đủ; không tự cấp kiện thay thế | Dữ liệu cục bộ, lần đồng bộ và xác nhận bàn giao |
| Đổi kho khi lệnh cũ đang xử lý | Không có hai kho cùng xuất cho cùng lượng nhu cầu | Xác nhận dừng lệnh cũ và phiên bản phân bổ mới |

Các trường hợp này cần kiểm tra cả màn hình vận hành, kết quả gửi về kênh và dữ liệu đối chiếu. Một màn hình hiển thị đúng nhưng vẫn gửi “đã giao đủ” về sàn khi P2 chưa giao là chưa đạt.

## 12. Chỉ số để theo dõi chất lượng phân bổ

Không nên tối ưu riêng tỷ lệ phân bổ tự động nếu hệ quả là nhiều đơn bị sửa sau đó. Có thể theo dõi:

- **Tỷ lệ có phương án hợp lệ:** số đơn đủ điều kiện tìm được phương án trên tổng đơn đủ điều kiện trong kỳ; tách rõ nhóm thiếu tồn, thiếu năng lực và sai dữ liệu.
- **Tỷ lệ tái phân bổ trước xuất:** số đơn phải đổi kho/dịch vụ trước bàn giao trên số đơn đã xác nhận phân bổ; phân nhóm lý do.
- **Tỷ lệ tách và số kiện trên đơn:** giúp thấy ảnh hưởng của mạng lưới tới chi phí và trải nghiệm nhận hàng.
- **Tỷ lệ bàn giao đúng mốc:** tính trên các kiện đến hạn bàn giao trong kỳ, không chỉ các kiện đã bàn giao thành công.
- **Tỷ lệ giữ lời hứa giao:** phân tích theo cam kết và phần hàng thực giao; không coi đơn giao một phần là giao đủ đúng hạn.
- **Chi phí thực tế trên đơn đã hoàn tất:** nêu rõ có gồm giao lại, hoàn và thu hộ hay không.
- **Giữ chỗ quá hạn và chưa rõ kết quả:** số lượng, tuổi tồn và nguồn gây ra; đây là hàng/năng lực có thể đang bị khóa vô ích.
- **Chênh lệch COD chưa xử lý:** số tiền và tuổi chênh lệch theo kỳ đối soát đến hạn, tách khỏi tiền chưa tới hạn chuyển.

Mỗi chỉ số cần có mẫu số, mốc chốt dữ liệu và cách xử lý đơn hủy. Khi so các kênh, phải nhìn cả cơ cấu vùng giao, số dòng hàng và cam kết dịch vụ; không kết luận một đối tác kém chỉ vì họ nhận nhóm tuyến khó hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn cước thấp nhất rồi mới xem có giao kịp không | Trộn ràng buộc cứng với tiêu chí tối ưu, dễ xác nhận dịch vụ giao sau hạn | Loại dịch vụ không đạt hạn trước. Sai: chọn Y-N2 cho WEB-03 vì rẻ → Đúng: để chờ vì D+2 không đạt lời hứa D+1 |
| Cộng tồn nhiều kho để chấp nhận đơn không được tách | Tưởng tổng tồn mạng lưới là tồn tại một điểm xuất, dẫn đến lệnh không kho nào hoàn thành được | Kiểm tra đủ từng dòng hàng trong cùng kho khi không được tách; MP-01 không thể lấy A × 2 tại HN rồi bù A × 1 từ BN |
| Dùng hạn mức “đơn” như hạn mức “kiện” | Không quy đổi sau đóng gói; một đơn hai kiện có thể chiếm hai suất và vượt năng lực | Lưu đơn vị của hạn mức, số kiện dự kiến và thực; kiểm tra lại hai suất nếu một đơn đóng thành hai kiện |
| Hết thời gian chờ tạo vận đơn thì tạo mới ngay hoặc chuyển kho ngay | Chưa biết lệnh cũ có hiệu lực không; có thể tạo hai nhãn, giữ hàng hai lần hoặc xuất trùng | Tra cứu theo tham chiếu cũ; giữ trạng thái chưa rõ kết quả và tạm chặn phần hàng liên quan cho đến khi xác nhận hủy hoặc xác nhận thành công |
| Một kiện có POD thì báo cả đơn giao đủ | Gộp trạng thái kiện vào trạng thái đơn, khiến kênh đóng đơn và mất phần hàng còn phải giao | Tổng hợp theo nội dung thực giao: P1 đã giao, P2 chưa giao thì đơn giao một phần; lần giao mới chỉ áp dụng P2 |
| Cộng tiền theo số thông điệp hoặc lấy thông điệp đến sau ghi đè trạng thái | Không có nhận diện sự kiện và kiểm tra thời điểm/bằng chứng; quét trùng làm tăng COD, sự kiện muộn làm lùi trạng thái | Tác động một lần theo định danh nghiệp vụ; lưu cả thời điểm xảy ra và nhận. Sự kiện trung chuyển cũ không đảo POD hợp lệ; đính chính phải có thẩm quyền và lý do |
| Đánh dấu kiện chưa giao khi bảng kê hoặc khoản chuyển COD thiếu | Dùng trạng thái vật lý để xử lý vấn đề tiền, làm phát sinh giao lại hoặc xuất bù sai | Giữ kết quả POD; mở chênh lệch theo vận đơn, bảng kê, khoản chuyển và khoản khấu trừ hợp lệ. Với P1 không khấu trừ, theo dõi thiếu 12.000 đ thay vì hủy kết quả giao |

## Bài thực hành

Bốn bài dưới đây là **bốn tình huống độc lập**, không cộng tồn, suất hoặc tiền giữa các bài và không cộng vào mục 6–8. Mọi giờ dùng `Asia/Ho_Chi_Minh`; hàng đều là hàng thông thường đủ điều kiện xuất.

### Bài 1 — Loại phương án trước khi so giá

Lúc 10:00 D0, đơn `BT-01` cần A × 2, B × 1, trả trước, không được tách và phải giao trước 18:00 D+1. Tồn có thể phân bổ tại K1 là A = 1, B = 4; tại K2 là A = 3, B = 2. Mỗi kho còn một suất kiện chuẩn; hàng có thể sẵn sàng lúc 10:40 D0. Mỗi đơn này đóng vừa một kiện. Kênh cho phép mọi dịch vụ trong bảng và không có hạn đặt chuyến riêng.

| Phương án | Giờ kiện phải sẵn sàng D0 | Giao trước 18:00 | Phí trọn/kiện | Suất còn lại |
|---|---|---|---:|---:|
| K1 + S1 | 11:00 | D+1 | 18.000 đ | 1 |
| K2 + S1 | 11:00 | D+1 | 25.000 đ | 1 |
| K2 + S2 | 11:00 | D+2 | 15.000 đ | 1 |

**Đầu ra:** bảng chọn/loại ba phương án kèm lý do; phương án được chọn, phí, tồn và suất còn lại tại kho được chọn sau khi giữ thành công. Giả định các giới hạn khác đều đạt.

### Bài 2 — Hai kênh tranh lượng tồn cuối

Tại K3, SKU C có đúng một sản phẩm có thể phân bổ, kho còn hai suất và đối tác còn hai suất giao đáp ứng hạn. Hai đơn `SAN-11` và `WEB-12` đều cần C × 1, không được tách, điều kiện khác đều đạt. Thứ tự chấp nhận lần lượt là 09:00 và 09:01 D0; chính sách ưu tiên đơn được chấp nhận trước. Cả hai nhìn thấy ảnh chụp tồn = 1, nhưng giữ chỗ của SAN-11 được xác nhận trước; yêu cầu giữ của WEB-12 trả về không đủ tồn.

**Đầu ra:** bảng trạng thái hai đơn sau phản hồi; lượng giữ và tồn khả dụng cuối; trình tự xử lý WEB-12 sao cho không tạo tồn âm, không giữ thừa suất vận chuyển và không tự thay đổi lời hứa giao.

### Bài 3 — Ghép bằng chứng giao một phần, ngoại tuyến và COD

Đơn `BT-03` có hai kiện C1/C2, mỗi kiện một vận đơn; COD lần lượt 120.000 đ/180.000 đ, chưa trả trước, không cho nhận một phần bên trong kiện. Nhận các dữ kiện: C1 có POD hợp lệ của lần giao L31 và báo thu 120.000 đ; đúng mã sự kiện đó đến thêm hai lần; sự kiện đang trung chuyển C1 xảy ra trước POD nhưng đến sau POD. C2 được quét bàn giao ngoại tuyến; sau đó đồng bộ đúng mã và bảng kê hai bên xác nhận đối tác đã nhận; lần giao L32 không thành công, chưa thu tiền. Đến kỳ đối soát, bảng kê C1 xác nhận 120.000 đ nhưng khoản chuyển gắn riêng C1 chỉ 115.000 đ; không có khoản khấu trừ được chấp nhận.

**Đầu ra:** bảng trạng thái đơn, C1, C2 và trách nhiệm giữ C2; số báo thu hợp lệ, số còn phải thu khi giao thành công C2, chênh lệch đến hạn; hai quy tắc chống cập nhật sai và quyết định có được tự xuất kiện thay C2 hay không.

### Bài 4 — Thiết kế phương án tách có cổng xác nhận

Đơn `BT-04` cần D × 2, cho phép tách thành hai kiện từ hai kho, không cho xuất một phần trước khi toàn phương án được xác nhận. COD tổng 300.000 đ, phân bổ đã được duyệt là 150.000 đ/kiện; không tăng tiền khách trả. K4 và K5 mỗi kho có thể phân bổ D × 1 và còn một suất kho. Kiện K4 sẵn sàng 15:10 D0, K5 sẵn sàng 14:30 D0. Hạn hứa là 18:00 D+1. Các dịch vụ đều được kênh cho phép, cùng nhận loại kiện và còn một suất mỗi dòng; không có hạn đặt chuyến riêng.

| Phương án | Giờ kiện phải sẵn sàng D0 | Giao trước 18:00 | COD tối đa/kiện | Phí trọn/kiện |
|---|---|---|---:|---:|
| K4 + R | 15:00 | D+1 | 200.000 đ | 20.000 đ |
| K4 + T | 16:00 | D+1 | 200.000 đ | 30.000 đ |
| K5 + R | 15:00 | D+1 | 200.000 đ | 20.000 đ |

Trong lần xác nhận, cả hai kho và R đã xác nhận, còn yêu cầu giữ suất T bị hết thời gian chờ, chưa rõ T đã nhận hay chưa. Không có dịch vụ thay thế nào khác trong dữ liệu.

**Đầu ra:** ma trận hai phần đáp ứng, dịch vụ, COD và tổng phí dự kiến; quy tắc xử lý phản hồi T chưa rõ kết quả; ba tiêu chí Given–When–Then cho: hết thời gian chờ, đóng gói thay đổi số kiện và xác nhận đủ tài nguyên. Nêu rõ điều kiện được phát lệnh xuất.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **BT-01:** loại K1 + S1 vì thiếu A và không được tách; loại K2 + S2 vì giao D+2. Chọn K2 + S1, 25.000 đ. Sau giữ thành công K2 còn A = 1, B = 1, suất kho = 0 và suất S1 từ K2 = 0. K2 + S1 là phương án duy nhất qua đủ ràng buộc, không phải phương án rẻ nhất của toàn bảng.
2. **Tranh tồn:** SAN-11 giữ C × 1 thành công; WEB-12 chưa được phân bổ, cần tính lại/chờ với lý do thiếu tồn. Tổng giữ = 1, tồn khả dụng = 0. WEB-12 không được phát lệnh kho; mọi giữ suất tạm của đơn này phải được tra cứu và giải phóng có xác nhận. Chỉ thử lại trên dữ liệu hiện hành khi có thay đổi, không tạo thêm yêu cầu giữ tương đương để lách phản hồi thất bại. Quy tắc ưu tiên và giữ chỗ có kiểm soát bảo đảm hai ảnh chụp giống nhau không biến thành hai cam kết xuất.
3. **BT-03:** C1 đã giao, C2 giao không thành công và vẫn thuộc trách nhiệm đối tác sau bàn giao được xác nhận; đơn giao một phần. Báo thu hợp lệ chỉ 120.000 đ, C2 còn nghĩa vụ thu 180.000 đ nếu giao thành công theo kế hoạch không đổi; chênh lệch C1 là 120.000 − 115.000 = 5.000 đ. Sự kiện lặp chỉ tác động một lần; trung chuyển cũ được lưu lịch sử nhưng không đảo POD. Khi còn ngoại tuyến phải hiện chờ đồng bộ, sau xác nhận mới phản ánh bàn giao đã được chứng minh. Không tự xuất thay C2 vì kiện chưa bị chứng minh mất hoặc được phép thay thế; giao thất bại khác với mất kiện. Chênh tiền không làm C1 thành chưa giao.
4. **BT-04:** phần đáp ứng K4: D × 1, T, COD 150.000 đ, phí 30.000 đ; K5: D × 1, R, COD 150.000 đ, phí 20.000 đ. Tổng phí dự kiến 50.000 đ; COD vẫn 300.000 đ, không cộng thêm cước vào số đã duyệt. K4 + R bị loại vì sẵn sàng sau 15:00. Ba tiêu chí phù hợp:
   - Given T chưa rõ kết quả, When hết thời gian chờ, Then phương án chờ xác minh, chưa phát lệnh xuất; tra cứu cùng tham chiếu T, không tạo ý định mới hoặc giải phóng giữ cũ chỉ vì không có phản hồi. Gắn thời hạn kiểm tra/người phụ trách; khi quyết định hủy phải xác nhận các giữ chỗ không còn dùng đã được thu hồi.
   - Given số kiện thực khác hai kiện đã dự kiến, When kho xác nhận đóng gói, Then kiểm tra lại suất, COD từng kiện, phí và hạn hứa; không bàn giao bằng phương án cũ chưa còn hợp lệ.
   - Given T đã xác nhận thành công, mọi giữ chỗ còn hiệu lực và vẫn kịp các mốc bàn giao, When kiểm chứng đủ hàng, suất kho và suất giao cho cả hai phần, Then được phát lệnh xuất theo chính sách đề bài. Nếu T xác nhận thất bại và không có thay thế, hoặc phản hồi quá muộn để giữ hạn hứa, không chốt phương án; thu hồi giữ chỗ không dùng có kiểm chứng. Giữ được một phần tài nguyên không đồng nghĩa toàn đơn đã sẵn sàng thực hiện.

</details>

## Câu hỏi tự kiểm tra

Câu 1–4 dùng riêng dữ liệu phương án ở mục 6; câu 5–6 dùng nhánh COD độc lập ở mục 7–8. Trả lời trước khi mở gợi ý:

1. Vì sao không được chọn HN cho MP-01 dù HN gần khách hơn?
2. Nếu X-N1 từ BN được xác nhận thêm một suất lúc 14:10, WEB-03 có thể được phân bổ không? Giả định BN xác nhận vẫn chuẩn bị kịp trước 16:00, các điều kiện khác giữ nguyên và chưa có đơn khác giữ A.
3. Nếu chỉ được tăng suất Y-N2 từ BN, WEB-03 có tự trở thành hợp lệ không?
4. Vì sao đơn đã tạo nhãn nhưng chưa có quét bàn giao không được hiển thị như đối tác đã giữ kiện?
5. Trong nhánh COD ở mục 7–8, P1 được gửi lại sự kiện giao thành công ba lần, P2 chưa giao. Tổng số tiền được báo thu hợp lệ và trạng thái tổng hợp của đơn là gì?
6. Với giả định không được khấu trừ phí ở mục 8, tiền thực chuyển 200.000 đ tạo chênh lệch nào? Có được đánh dấu P1 chưa giao để xử lý chênh lệch không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. HN chỉ có thể phân bổ A × 2, thiếu một A, còn MP-01 không được tách kho. Tính gần không khắc phục thiếu hàng.
2. Có thể lập lại phương án BN + X-N1 cho A × 1: BN còn A × 3 và một suất kho; suất giao mới giải quyết điểm nghẽn. Vẫn phải giữ và xác nhận tài nguyên bằng dữ liệu hiện hành, không chỉ dựa vào bảng ban đầu. Sau xác nhận, BN còn A × 2 trong phạm vi ví dụ.
3. Không. Tăng năng lực không làm ngày giao D+2 trở thành D+1. Cần dịch vụ đạt cam kết hoặc một thay đổi cam kết được phép.
4. Nhãn là hồ sơ chuẩn bị. Quyền giữ kiện và trách nhiệm vật lý cần sự kiện bàn giao thực tế có bằng chứng.
5. Chỉ 212.000 đ của P1 được báo thu một lần; đơn vẫn giao một phần. Không nhân tiền theo số thông điệp.
6. Còn 12.000 đ chưa được chuyển theo giả định. Mở đối soát tiền; không làm sai trạng thái vật lý đã được POD hợp lệ xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đơn lưu kênh, tài khoản bán, mã đơn nguồn và phiên bản để gửi lại không sinh thêm nhu cầu.
- [ ] Tồn dùng để quyết định có thời điểm hiệu lực; phép tính không trừ hàng cách ly hoặc lượng giữ hai lần.
- [ ] Phương án không tách có đủ từng SKU trong một kho; phương án tách bảo toàn số lượng và tuân thủ số kiện/đợt được phép.
- [ ] Mọi phương án xác nhận đều qua ràng buộc kho, tuyến, COD, dịch vụ của kênh và hạn hứa trước khi so chi phí.
- [ ] Giờ cắt nhận được gắn đúng mốc và múi giờ; đơn vị năng lực thống nhất với số kiện dự kiến và thực tế.
- [ ] Mỗi giữ chỗ có mã, phiên bản và thời hạn; kiểm thử tranh tài nguyên không làm tổng giữ vượt số có thể dùng.
- [ ] Yêu cầu chưa rõ kết quả được tra cứu trước khi thử lại hoặc tái phân bổ; giữ chỗ cũ chỉ giải phóng theo kết quả có kiểm chứng.
- [ ] Đóng gói thay đổi số kiện buộc kiểm tra lại suất, giới hạn dịch vụ, phí và COD trước bàn giao.
- [ ] Nhãn chưa được coi là đã bàn giao; quét ngoại tuyến hiện chờ đồng bộ, không tự phát lệnh xuất thay khi chưa rõ bên giữ kiện.
- [ ] Quét trùng không tăng lượng hoặc tiền; cập nhật sai thứ tự không đảo POD hợp lệ, còn đính chính có thẩm quyền được lưu lý do.
- [ ] Giao một phần tổng hợp đúng về kênh; COD theo kiện/vận đơn khớp tổng nghĩa vụ, bảng kê và khoản chuyển sau khấu trừ được duyệt.
- [ ] Nhật ký đủ truy vết quyết định và trách nhiệm nhưng chỉ chia sẻ thông tin cần thiết với đối tác được phép thực hiện phần hàng đó.

## Kết luận

Phân bổ đa kênh là bài toán giữ đồng thời ba cam kết: **đúng lượng hàng, đúng năng lực thực hiện và đúng lời hứa giao**. Tồn phải được giữ theo kho; dịch vụ phải phù hợp với kiện, kênh và thời gian; quyết định phải có phiên bản và lý do. Khi đi vào thực hiện, nhật ký quét mã xác định đường đi và trách nhiệm bàn giao, POD xác nhận kết quả lần giao, còn bảng kê COD cùng khoản chuyển thực tế xác nhận dòng tiền. Giữ các lớp đó riêng nhưng liên kết được với nhau là điều kiện để phân bổ nhiều kho, nhiều đối tác mà không xuất trùng, báo giao đủ sai hoặc thu hộ sai.

## Tài liệu tham khảo

1. [Microsoft Learn — Intelligent Fulfillment Optimization architecture](https://learn.microsoft.com/en-us/dynamics365/intelligent-order-management/ifo-arch). Tra cứu mô hình nguồn đáp ứng, ràng buộc nghiệp vụ và chiến lược lựa chọn nguồn cho đơn; dùng để đối chiếu cách tách điều kiện khả thi khỏi mục tiêu tối ưu.
2. [Microsoft Learn — Set up a fulfillment source working calendar](https://learn.microsoft.com/en-us/dynamics365/intelligent-order-management/setup-fulfillment-source-calendar). Tra cứu lịch hoạt động của nguồn đáp ứng và ràng buộc thời gian kho; hỗ trợ rà lại giả định giờ làm việc khi chọn kho và chuyến lấy hàng.
3. [GS1 — EPCIS and CBV Linked Data Model](https://ref.gs1.org/epcis/). Tra cứu mô hình và ngữ nghĩa dữ liệu sự kiện chia sẻ giữa các bên; tham chiếu khi định nghĩa dấu vết nhận diện kiện, hoạt động và bằng chứng bàn giao.
4. [GS1 Vietnam — Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc). Tra cứu nhận diện đơn vị logistics qua các đối tác; phân biệt mã đơn vị vật lý với mã đơn hàng và hồ sơ vận chuyển.

Các nguồn trên hỗ trợ mô hình hóa và chuẩn hóa dữ liệu, không thay thế hợp đồng dịch vụ, chính sách kênh hoặc quy tắc COD đã được doanh nghiệp phê duyệt. Mức phí, hạn mức và giờ trong các tình huống của bài vẫn hoàn toàn là dữ liệu giả định.
