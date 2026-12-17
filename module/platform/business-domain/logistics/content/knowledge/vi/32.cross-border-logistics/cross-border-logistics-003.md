# Chuẩn bị dữ liệu hàng hóa và chứng từ theo yêu cầu của luồng vận chuyển

> **Trọng tâm bài học:** Thiết kế bộ dữ liệu và chứng từ truy được từ dòng hàng đến kiện, phạm vi xuất và từng chặng bàn giao, thay vì chỉ kiểm tra có đủ tệp đính kèm. **Nguyên tắc cốt lõi:** Chỉ sử dụng phiên bản đã được xác nhận cho đúng phạm vi hàng; trạng thái hồ sơ, chuyển giao vật lý, kết quả giao và tiền COD phải được kiểm chứng bằng các bằng chứng riêng.

## Mục tiêu học tập

- Phân biệt phạm vi dữ liệu của đơn hàng, kiện hàng, vận đơn, lần giao và bộ chứng từ để không tổng hợp sai tiến độ.
- Lập ma trận trường dữ liệu, tài liệu, điều kiện áp dụng, người xác nhận và mốc chặn thao tác cho một dịch vụ giả định.
- Kiểm chứng tập mã kiện, số lượng, đơn vị, khối lượng, trị giá và phiên bản giữa hàng thực tế với bộ hồ sơ.
- Thiết kế quy tắc cổng bàn giao và xử lý thay đổi phạm vi mà không xóa lịch sử hoặc tự tạo dữ liệu khai báo.
- Viết tiêu chí nghiệm thu cho quét trùng, phản hồi đến muộn, mất kết nối, giao một phần và lệch thu hộ.

Một kiện đã được đóng gói đúng vẫn có thể phải nằm lại kho nếu mô tả hàng quá chung, số lượng trên bảng kê khác hóa đơn hoặc đối tác chưa nhận được bộ chứng từ đang có hiệu lực. Ngược lại, bộ chứng từ đầy đủ không chứng minh rằng kho đã nhận đủ hàng hoặc người nhận đã nhận hàng.

Trong nghiệp vụ logistics xuyên biên giới, chuẩn bị dữ liệu là làm cho **hàng thực tế, dữ liệu vận chuyển và chứng từ tham chiếu cùng một phạm vi hàng, cùng phiên bản và đúng điểm bàn giao**. Người phân tích nghiệp vụ cần xác định dữ liệu nào phải có, ai xác nhận, khi nào phải khóa và thiếu hoặc sai dữ liệu thì tác động đến thao tác kho, điều phối, giao nhận và đối soát ra sao.

Bài học chỉ xét hàng hóa thông thường, không nguy hiểm, với tuyến và quy tắc giả định. Danh mục chứng từ dưới đây là ví dụ thiết kế nghiệp vụ, không phải danh mục bắt buộc của một quốc gia hay tư vấn pháp lý hiện hành. Yêu cầu thực tế phải được chủ quy trình và đầu mối có thẩm quyền xác nhận cho từng dịch vụ, tuyến và thời điểm áp dụng. Không tự tạo thông tin nguồn gốc, trị giá hay xác nhận để làm cho hồ sơ có vẻ hợp lệ.

## 1. Xác định đúng đối tượng mà bộ dữ liệu mô tả

### 1.1. Tách đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong luồng | Dữ liệu điển hình | Không được suy diễn |
|---|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách hàng | Mã đơn, người đặt, dòng hàng, số lượng, số tiền phải thu theo thỏa thuận | Một đơn không nhất thiết đi trong một kiện hoặc một chuyến |
| Dòng hàng | Một mặt hàng trong đơn hoặc trong phạm vi xuất hàng | Mã hàng, mô tả, số lượng, đơn vị, trị giá được xác nhận | Mã hàng nội bộ không thay thế mô tả hàng trên chứng từ |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn nhãn, quét và bàn giao | Mã kiện, thành phần hàng, khối lượng, kích thước, niêm phong nếu có | Quét được nhãn không chứng minh nội dung bên trong đúng |
| Vận đơn | Hồ sơ vận chuyển theo dịch vụ được chọn | Mã vận đơn, bên gửi/nhận, số kiện liên kết, chặng và đối tác | Có mã vận đơn không đồng nghĩa đã xuất kho hoặc đã giao |
| Lần giao | Một lần nhân viên thực hiện giao tại điểm nhận | Mã lần giao, thời điểm, kiện được giao, kết quả, bằng chứng, tiền thực thu | Một lần giao thất bại không làm mất hiệu lực tất cả chứng từ hàng hóa |
| Bộ chứng từ | Nhóm tài liệu có phiên bản cho một phạm vi hàng | Hóa đơn, bảng kê đóng gói, chứng từ vận chuyển và tài liệu có điều kiện | Có đủ tên tệp không đồng nghĩa dữ liệu khớp nhau |

Quan hệ phải thể hiện được tới mức dòng hàng trong kiện: `đơn hàng → dòng hàng → phân bổ vào kiện → liên kết vận đơn/chặng`. Với tuyến có đổi đối tác, bảng liên kết còn cần mã vận đơn của từng đối tác và thời gian liên kết có hiệu lực. Không ghi đè mã cũ đến mức mất dấu bàn giao trước.

Ví dụ, một đơn có tám cốc được chia thành hai kiện. Hóa đơn ghi tám cốc; bảng kê đóng gói chỉ rõ kiện nào có năm cốc, kiện nào có ba cốc. Vận đơn của một chặng có thể bao phủ cả hai kiện. Nếu chỉ giao được một kiện, trạng thái của đơn, hai kiện, vận đơn và hai lần giao phải được tính riêng theo quy tắc tổng hợp đã thống nhất.

### 1.2. Xác định phạm vi hàng trước khi chọn chứng từ

Mỗi bộ chứng từ cần có `scope_id`, tức mã phạm vi hàng mà bộ đó mô tả. Phạm vi này có thể là một đợt xuất hàng của đơn, bao gồm danh sách kiện và số lượng từng dòng hàng. Tên gọi trong hệ thống có thể khác, nhưng phải trả lời được:

- Bộ này mô tả toàn bộ đơn hay chỉ phần đang được xuất?
- Có những kiện nào, chứa những dòng hàng nào và bao nhiêu đơn vị?
- Áp dụng cho chặng nào và bên nào sẽ nhận dữ liệu?
- Khi tách kiện, ghép kiện hoặc thay đổi lượng xuất, bộ cũ có còn dùng được không?

Không dùng số lượng còn lại trong đơn để điền tự động vào chứng từ của đợt xuất hiện tại nếu chưa có xác nhận đóng gói.

## 2. Chuyển yêu cầu của tuyến thành ma trận dữ liệu và chứng từ

Điểm khởi đầu không phải một biểu mẫu dùng chung cho mọi tuyến. Cần chốt hồ sơ dịch vụ gồm điểm đi/đến, phương thức vận chuyển, chặng trung chuyển, đối tác, loại hàng, bên lập chứng từ, bên kiểm tra và các mốc nhận hàng. Các điều kiện thương mại chỉ đưa vào hệ thống theo thông tin đã được xác nhận.

Một ma trận yêu cầu hữu ích có cấu trúc sau:

| Thuộc tính của yêu cầu | Nội dung phải xác định |
|---|---|
| Mã và phiên bản quy tắc | Ví dụ `REQ-OD-07/v3`, người phê duyệt và khoảng hiệu lực |
| Điều kiện áp dụng | Tuyến giả định O–D, dịch vụ S, loại hàng và đối tác cụ thể |
| Trường hoặc chứng từ cần có | Mô tả hàng, khối lượng cả bì, hóa đơn, bảng kê đóng gói… |
| Mức bắt buộc | Luôn bắt buộc, bắt buộc khi có điều kiện, hoặc tùy chọn |
| Điều kiện kiểm tra | Không rỗng, đúng đơn vị, đối chiếu tổng, có người xác nhận |
| Mốc hoàn thành | Trước tạo nhãn, trước khóa bảng kê xuất, trước bàn giao cho đối tác… |
| Người chịu trách nhiệm | Bên cung cấp nguồn, người kiểm tra và người được phê duyệt sửa |
| Hệ quả nếu không đạt | Chặn thao tác nào, giữ những kiện nào, ai xử lý tiếp |
| Bằng chứng đáp ứng | Phiên bản tệp, bản ghi xác nhận, phản hồi tiếp nhận của đối tác |

Ví dụ giả định: dịch vụ S trên tuyến O–D yêu cầu mô tả chi tiết từng dòng hàng, hóa đơn và bảng kê đóng gói trước khi khóa bảng kê xuất. Tài liệu xác nhận xuất xứ chỉ được yêu cầu khi điều kiện đã được đầu mối phụ trách đánh dấu áp dụng. Không được hiểu rằng mọi lô trên mọi tuyến đều cần tài liệu này, cũng không được mặc định bỏ qua khi chưa biết điều kiện có áp dụng hay không.

Với một điều kiện chưa rõ, trạng thái đúng là **chưa xác định yêu cầu**, kèm người cần xác nhận. Không coi giá trị rỗng là “không áp dụng”. Nếu thay đối tác, đổi tuyến hoặc đổi dịch vụ, phải đánh giá lại ma trận; không chỉ thay tên đối tác trên bản in.

## 3. Bộ dữ liệu hàng hóa cần làm rõ

### 3.1. Nhận diện, mô tả và lượng hàng

| Nhóm dữ liệu | Quy tắc nghiệp vụ cần thống nhất | Nguồn xác nhận phù hợp |
|---|---|---|
| Mã định danh | Mã đơn, dòng hàng, kiện, phạm vi xuất và vận đơn phải liên kết được; mã kiện không được tái sử dụng tùy tiện | Hệ thống quản lý đơn và kho |
| Mô tả hàng | Nêu tên hàng, chất liệu, công dụng và đặc tính liên quan đến xử lý; tránh chỉ ghi “hàng mẫu”, “phụ kiện” | Chủ hàng hoặc bên cung cấp thông tin hàng |
| Số lượng và đơn vị | Phân biệt chiếc, bộ, hộp bán hàng và kiện vận chuyển; có quy tắc quy đổi được xác nhận | Đơn hàng và xác nhận đóng gói |
| Phân bổ hàng vào kiện | Ghi rõ mỗi dòng hàng có bao nhiêu đơn vị ở từng kiện; tổng phân bổ không vượt lượng được phép xuất | Nhân viên đóng gói, kiểm đếm |
| Nguồn gốc và phân loại khi áp dụng | Lưu nguồn chứng minh và người xác nhận; không tự suy từ nơi gửi hàng hoặc mã hàng nội bộ | Chủ hàng và đầu mối chuyên trách có thẩm quyền |
| Trị giá và tiền tệ | Gắn với dòng hàng, phạm vi và mục đích sử dụng; tách khỏi phí vận chuyển hoặc tiền COD nếu không cùng bản chất | Hóa đơn và dữ liệu thương mại đã xác nhận |

Nếu một hộp bán hàng chứa sáu chiếc, cần lưu cả cách quy đổi lẫn đơn vị trên chứng từ. Không cộng “hai hộp” với “ba chiếc” thành “năm đơn vị” trước khi quy về đơn vị thống nhất.

Nếu cần trường phân loại chuyên ngành hoặc mã phân loại theo yêu cầu của tuyến, BA xác định cách tiếp nhận, kiểm tra sự hiện diện, quản lý nguồn xác nhận và chuyển việc cho đầu mối phụ trách. Không thiết kế cơ chế tự điền một mã phỏng đoán chỉ để vượt qua kiểm tra bắt buộc.

### 3.2. Dữ liệu vật lý của kiện

Cần phân biệt khối lượng tịnh của hàng, khối lượng cả bì của kiện và khối lượng dùng tính cước. Chúng phục vụ các quyết định khác nhau và không được dùng thay cho nhau chỉ vì cùng đơn vị kg.

- Khối lượng cả bì dùng trong bài là số cân thực tế sau đóng gói, có thiết bị hoặc nguồn nhập, người thao tác và thời điểm đo.
- Kích thước ghi rõ thứ tự dài × rộng × cao và đơn vị. Nếu đo lại sau đóng gói, đánh dấu số đo nào còn hiệu lực.
- Nếu có cách tính cước theo thể tích, công thức và quy tắc làm tròn phải đến từ cấu hình dịch vụ đã phê duyệt, không mặc định một hệ số chung.
- Hệ thống phải giữ số đo gốc và cách chuyển đơn vị. Việc hiển thị làm tròn không được âm thầm thay đổi dữ liệu gốc.
- Bất thường như khối lượng cả bì nhỏ hơn khối lượng tịnh phải tạo lỗi cần xử lý, không tự đổi chỗ hai giá trị.

Cần chốt sai số hoặc dung sai cho từng phép đối chiếu với chủ quy trình. Nếu chưa có dung sai, hệ thống không được tự chọn một ngưỡng rồi coi chênh lệch là đạt.

### 3.3. Các bên, địa chỉ và trách nhiệm tiền

Người gửi hàng vật lý, bên bán, bên nhận, người liên hệ giao hàng và bên trả cước có thể khác nhau. Mỗi vai trò phải được gắn đúng mục đích, không sao chép một tên vào tất cả trường cho tiện.

Địa chỉ cần đủ thành phần cho dịch vụ đã chọn, giữ cả nội dung gốc và phần đã chuẩn hóa. Nếu đối tác yêu cầu tên hàng hoặc địa chỉ ở một ngôn ngữ khác, phải xác định bên duyệt nội dung tương ứng. Dịch mô tả không được làm thay đổi bản chất hàng hay số lượng.

Tiền COD là khoản thu hộ theo thỏa thuận giao nhận. Trị giá hàng trên hóa đơn, phí vận chuyển và số tiền COD có thể khác nhau. Mỗi khoản phải có số tiền, tiền tệ, nguồn xác nhận và phạm vi áp dụng. Không lấy trị giá hóa đơn nhân một tỷ giá mặc định để tạo ra số tiền phải thu.

## 4. Chuẩn bị và đối chiếu bộ chứng từ

Các loại tài liệu dưới đây chỉ minh họa vai trò nghiệp vụ. Tên và biểu mẫu thực tế theo quy tắc được xác nhận của dịch vụ.

| Tài liệu | Mô tả điều gì | Đối chiếu chính | Điều chưa được chứng minh chỉ bằng tài liệu này |
|---|---|---|---|
| Hóa đơn thương mại | Các bên và nội dung hàng giao dịch trong phạm vi được lập | Dòng hàng, số lượng, đơn giá, tổng trị giá, tiền tệ | Kho đã nhận đủ kiện hoặc người nhận đã nhận đủ hàng |
| Bảng kê đóng gói | Cách hàng được phân bổ vào kiện | Mã kiện, lượng hàng trong từng kiện, số kiện, khối lượng và đơn vị | Tiền đã được thanh toán |
| Chứng từ vận chuyển/vận đơn | Phạm vi vận chuyển và quan hệ với bên vận chuyển | Mã tham chiếu, bên nhận, số kiện, chặng và dịch vụ | Mọi điều kiện kiểm tra hàng hóa đã được hoàn tất |
| Tài liệu có điều kiện | Thông tin bổ sung theo yêu cầu đã xác nhận của tuyến hoặc hàng | Điều kiện áp dụng, phạm vi hàng, nguồn phát hành, hiệu lực | Có thể dùng thay cho một tài liệu khác chỉ vì cùng là tệp PDF |
| Bảng kê bàn giao | Các kiện được giao và nhận tại một mốc vận hành | Danh sách mã kiện, số lượng quét thực tế, bên giao/nhận, ngoại lệ | Sự kiện giao hàng cuối đã xảy ra |

### Đối chiếu theo quan hệ, không chỉ theo tổng

Một bộ hồ sơ có thể cùng ghi “hai kiện” mà vẫn sai: bảng kê chứa K1 và K2, còn bảng kê bàn giao lại chứa K1 và K3. Vì vậy, đối chiếu phải có cả mã định danh và giá trị tổng hợp.

Các bất biến hữu ích trong phạm vi đã khóa:

```text
Tập mã kiện trên bộ hồ sơ = tập mã kiện của phạm vi xuất đã xác nhận.
Với từng dòng hàng: tổng lượng phân bổ vào các kiện = lượng xuất trên hồ sơ.
Tổng trị giá dòng hàng = tổng trị giá hóa đơn theo quy tắc làm tròn đã chọn.
Tổng khối lượng cả bì từng kiện = tổng khối lượng cả bì của phạm vi xuất.
Phiên bản chứng từ được bàn giao = phiên bản đã được duyệt cho phạm vi đó.
```

Các phép bằng nhau chỉ so sánh những đại lượng có cùng đơn vị, cùng tiền tệ và cùng ý nghĩa. Không so tổng khối lượng tịnh với tổng khối lượng cả bì. Trường hợp giao diện bên ngoài có quy tắc làm tròn khác phải có quy tắc đối chiếu riêng và lưu được chênh lệch, không sửa số đo thực tế cho khớp bản in.

## 5. Luồng chuẩn bị từ tiếp nhận đến bàn giao

```mermaid
flowchart TD
    A["Tiếp nhận nguồn và yêu cầu tuyến có phiên bản"] --> B["Xác nhận hàng, phân bổ dòng hàng vào kiện"]
    B --> C["Lập bộ hồ sơ cho phạm vi xuất"]
    C --> D{"Dữ liệu và chứng từ khớp?"}
    D -->|Không| E["Giữ phạm vi liên quan, giao người bổ sung"]
    E --> C
    D -->|Có| F["Duyệt hồ sơ và kiểm tra phản hồi đối tác"]
    F --> G{"Cổng xuất đủ điều kiện?"}
    G -->|Chưa| E
    G -->|Đủ| H["Khóa tập kiện và phiên bản hồ sơ"]
    H --> I["Quét và xác nhận bàn giao vật lý"]
    I --> J["Theo dõi giao từng kiện, bằng chứng và COD"]
    H --> K["Thay đổi trọng yếu: mở sửa đổi, giữ lịch sử"]
    K --> C
```

Nhánh sửa đổi chỉ tái kiểm tra phần bị ảnh hưởng theo ma trận thay đổi. Một bản hồ sơ mới được duyệt không tự hợp thức hóa sự kiện bàn giao ngoài quy trình đã xảy ra trước đó.

### Bước 1: Tiếp nhận dữ liệu nguồn

Gắn dữ liệu hàng với đơn và phiên bản yêu cầu tuyến. Phân biệt trường do chủ hàng khai, trường do kho đo và trường do đối tác phản hồi. Trường chưa xác minh cần có nhãn rõ; không biến dữ liệu dự kiến thành dữ liệu đã kiểm tra.

### Bước 2: Xác nhận hàng và đóng gói

Kho ghi nhận kiện thực tế, phân bổ dòng hàng, số đo và dấu vết đóng gói. Quét mã dùng để nhận diện kiện và ghi sự kiện, không tự chứng minh độ chính xác của khai báo hàng.

Nếu phát sinh chia kiện hoặc đóng lại, cập nhật quan hệ kiện cũ–mới và phạm vi hồ sơ bị ảnh hưởng. Nhãn cũ phải được xử lý theo quy trình để không còn hai mã đang hiệu lực cho cùng một đơn vị vật lý ngoài ý muốn.

### Bước 3: Lập bản nháp và chạy kiểm tra

Tạo bộ chứng từ từ một ảnh chụp dữ liệu có phiên bản. Kiểm tra dữ liệu bắt buộc, điều kiện áp dụng, tổng lượng, tập mã kiện, trị giá, khối lượng và thông tin người nhận. Mỗi lỗi cần nêu rõ trường sai, phạm vi bị chặn và người cần xử lý.

### Bước 4: Duyệt và xác định đủ điều kiện bàn giao

Người được phân quyền xác nhận bộ hồ sơ đúng với phạm vi hàng. Nếu đối tác yêu cầu tiếp nhận dữ liệu trước, ghi nhận trạng thái phản hồi tương ứng. Phản hồi “đã nhận dữ liệu” không tự đồng nghĩa “đã chấp nhận nghiệp vụ” nếu giao diện phân biệt hai bước này.

### Bước 5: Khóa bộ xuất và bàn giao vật lý

Khóa tập kiện, phiên bản hồ sơ và phiên bản quy tắc được sử dụng. Tại cửa xuất, chỉ đưa vào bảng kê những kiện thuộc phạm vi đã duyệt và được quét theo quy tắc bàn giao. Kết quả bàn giao ghi cả phần được nhận và phần bị từ chối, kèm người chịu trách nhiệm tiếp theo.

### Bước 6: Xử lý thay đổi và theo dõi các chặng sau

Thay đổi lượng hàng, cấu trúc kiện, địa chỉ hoặc dữ liệu hàng trọng yếu sau khi duyệt phải đi qua luồng sửa đổi. Đánh giá hồ sơ nào bị ảnh hưởng, ai phải xác nhận lại và đối tác nào đã nhận bản cũ. Không chỉ sửa dữ liệu trong hệ thống rồi bỏ mặc chứng từ đã chuyển đi.

Bằng chứng giao hàng và bảng kê COD ở chặng cuối không thay thế chứng từ chuẩn bị ban đầu. Chúng bổ sung bằng chứng thực hiện và giúp xác định phần hàng, trách nhiệm và tiền còn đang mở.

## 6. Trạng thái phải tách theo chứng từ, vật lý và tiền

Một trạng thái chung kiểu “đã xử lý” thường che mất nguyên nhân chờ. Có thể dùng các chiều trạng thái minh họa sau:

| Chiều theo dõi | Trạng thái minh họa | Sự kiện làm thay đổi |
|---|---|---|
| Bộ hồ sơ | Nháp, thiếu dữ liệu, chờ duyệt, hợp lệ cho phạm vi, cần sửa đổi | Kiểm tra, phê duyệt, phát sinh thay đổi trọng yếu |
| Kiện vật lý | Đã đóng gói, đang giữ, đủ điều kiện xuất, đã bàn giao, đang giao, đã giao, đang hoàn | Quét nhận, quyết định giữ, bàn giao có xác nhận, kết quả giao |
| Tiếp nhận của đối tác | Chưa gửi, đang chờ, đã nhận kỹ thuật, chấp nhận nghiệp vụ, từ chối | Phản hồi gắn với đúng mã yêu cầu và phiên bản |
| COD | Chưa đến hạn thu, phải thu, đã ghi nhận thu, chờ nộp, chênh lệch, đã đối soát | Bằng chứng thu, nộp tiền, đối chiếu bảng kê |

Đủ hồ sơ chỉ là một điều kiện để kiện đủ điều kiện xuất. Kiện còn có thể bị giữ do kiểm đếm hoặc thiếu xác nhận bàn giao. Ngược lại, một sự kiện xuất kho đến sớm hơn phản hồi hồ sơ không được dùng để tự tạo ra phê duyệt hồ sơ còn thiếu.

Quy tắc cổng xuất giả định:

```text
Cho phép ghi nhận bàn giao mới khi:
- kiện thuộc phạm vi xuất đã khóa;
- hồ sơ áp dụng cho phạm vi đó đã được duyệt và chưa bị thay thế;
- các điều kiện tiếp nhận trước của đối tác đã đạt, nếu dịch vụ yêu cầu;
- không còn quyết định giữ có hiệu lực;
- người bàn giao có quyền và sự kiện có bằng chứng theo quy trình.
```

Nếu sự kiện thực tế đã xảy ra ngoài quy trình, phải ghi nhận ngoại lệ trung thực để điều tra, không xóa sự kiện hoặc đổi lùi thời điểm nhằm làm lịch sử trông hợp lệ.

## 7. Phiên bản, nguồn xác nhận và dữ liệu đến không đúng thứ tự

Mỗi bản hồ sơ nên gắn mã bộ, phiên bản, phạm vi kiện, thời điểm tạo, người duyệt, nguồn dữ liệu và phiên bản quy tắc áp dụng. Một bản cũ đã chuyển đối tác không bị xóa; bản mới liên kết rõ bản được thay thế và lý do sửa.

Những thay đổi như sửa số lượng xuất hoặc khối lượng cả bì có thể làm mất hiệu lực kiểm tra trước đó. Phạm vi cần duyệt lại phải do bảng quy tắc thay đổi quyết định, không coi mọi chỉnh sửa đều vô hại, cũng không bắt dừng tất cả kiện không liên quan.

### Nhật ký sự kiện tối thiểu

Một sự kiện quét hoặc cập nhật chứng từ cần nhận diện được:

- Mã sự kiện ổn định khi gửi lại; nguồn gửi và mã thiết bị hoặc hệ thống.
- Mã đối tượng bị tác động: kiện, bộ hồ sơ, phiên bản hoặc lần giao.
- Loại sự kiện, người thực hiện, nơi thao tác và kết quả.
- Thời điểm thực hiện và thời điểm hệ thống nhận, có múi giờ.
- Phiên bản/phạm vi dữ liệu mà thao tác dựa vào và mã tham chiếu bằng chứng.

**Quét trùng:** gửi lại cùng một sự kiện không tăng số kiện, không tạo thêm lần bàn giao và không cộng thêm tiền. Hai lần quét khác mã nhưng cùng kiện và cùng nghiệp vụ vẫn cần quy tắc phát hiện xung đột; không thể chỉ dựa vào mã sự kiện để coi cả hai đều hợp lệ.

**Đến sai thứ tự:** phản hồi từ chối cho phiên bản 1 đến sau khi phiên bản 2 đã được chấp nhận phải được lưu vào lịch sử phiên bản 1. Không để phản hồi cũ ghi đè trạng thái phiên bản 2. Nếu chưa xác định được phản hồi thuộc phiên bản nào, đưa vào hàng chờ xử lý thay vì đoán.

**Mất kết nối:** ứng dụng có thể lưu thao tác cục bộ nếu quy trình cho phép, nhưng phải thể hiện “chưa đồng bộ” và kiểm tra lại khi nhận. Việc lưu được thao tác không tạo quyền vượt cổng xuất. Nếu dịch vụ có phương án ngoại tuyến được phê duyệt, phải nêu rõ bằng chứng, quyền thực hiện và điều kiện đối chiếu sau đó. Không mặc định “sẽ đồng bộ sau” là đủ điều kiện bàn giao.

**Xung đột sau đồng bộ:** nếu thiết bị dùng bộ hồ sơ đã bị thay thế, sự kiện được giữ để đối chiếu với thực tế. Hệ thống có thể ghi nhận ngoại lệ bàn giao nhưng không tự đánh dấu bộ cũ là bản đang có hiệu lực.

## 8. Sản phẩm mẫu: hai kiện cốc trên tuyến giả định O–D

### 8.1. Dữ liệu gốc đã xác nhận

Dịch vụ S vận chuyển cốc gốm tráng men mới dùng trong gia đình, là hàng thông thường không nguy hiểm. O và D là hai vùng giả định, không đại diện cho quy định của địa điểm thật. Quy tắc đào tạo `REQ-OD-07/v3` yêu cầu hóa đơn, bảng kê đóng gói và dữ liệu vận đơn được duyệt trước bàn giao; trong tình huống này không có tài liệu bổ sung có điều kiện nào được xác định là áp dụng.

Đơn `ORD-081` có tám cốc, đơn giá trên hóa đơn là 12 USD/cốc. Bộ hồ sơ `DOC-081/v1` mô tả phạm vi xuất `SCOPE-081-A`, gồm hai kiện. Vận đơn chặng `WB-081` liên kết cả hai kiện.

| Thuộc tính | Kiện `K-081-1` | Kiện `K-081-2` | Tổng trong phạm vi |
|---|---:|---:|---:|
| Số cốc | 5 chiếc | 3 chiếc | 8 chiếc |
| Khối lượng tịnh | 1,50 kg | 0,90 kg | 2,40 kg |
| Khối lượng cả bì | 2,00 kg | 1,30 kg | 3,30 kg |
| Trị giá hàng phân bổ | 60 USD | 36 USD | 96 USD |
| COD được phân bổ theo thỏa thuận | 1.500 DCU | 900 DCU | 2.400 DCU |

DCU là đơn vị tiền giả định của tình huống. Khoản COD 2.400 DCU được xác nhận độc lập theo thỏa thuận thu hộ, không phải kết quả quy đổi từ 96 USD. Mô hình đào tạo này cho phép thu theo từng kiện đúng khoản phân bổ, không cho thu phần của kiện chưa giao. Đây là giả định của ca học tập, không phải quy tắc chung cho mọi dịch vụ COD.

Bộ dữ liệu đủ để đối chiếu:

- Hóa đơn: tám cốc × 12 USD = 96 USD.
- Bảng kê đóng gói: K-081-1 có năm cốc; K-081-2 có ba cốc; tổng hai kiện.
- Dữ liệu vận đơn: tập kiện gồm K-081-1, K-081-2; khối lượng cả bì 3,30 kg.
- Bảng phân bổ thu hộ: 1.500 + 900 = 2.400 DCU, liên kết từng kiện.

Nếu vận đơn ghi 2,40 kg, cần xác minh đó là trường nào. Nếu là trường khối lượng cả bì thì sai; không sửa bảng kê xuống 2,40 kg để làm khớp.

### 8.2. Nhánh A: thay đổi phạm vi trước bàn giao

Nhánh A độc lập với nhánh B bên dưới. Giả sử K-081-2 bị giữ tại kho vì phải xác minh lại nội dung đóng gói. Chưa có kiện nào được bàn giao. Chủ quy trình cho phép xuất riêng K-081-1 sau khi lập lại bộ hồ sơ cho phần hàng thực xuất.

Cần thực hiện:

1. Ghi quyết định giữ K-081-2, lý do và người xử lý. Đơn vẫn có tám cốc; ba cốc chưa xuất không biến mất khỏi đơn.
2. Đánh dấu `DOC-081/v1` cần sửa đổi, vì bản này mô tả hai kiện. Không chỉ sửa số kiện trên vận đơn trong khi giữ nguyên hồ sơ cũ.
3. Tạo phạm vi xuất mới chỉ gồm K-081-1, với năm cốc, 2,00 kg cả bì và 60 USD trị giá hàng. Theo giả định của nhánh này, lập bộ chứng từ mới cho phạm vi đó và duyệt lại.
4. Cập nhật liên kết vận đơn theo quy trình được đối tác chấp thuận, lưu lịch sử thay thế và phản hồi cho bản mới. Không tự coi bản gửi cũ đã được đối tác hủy.
5. Chỉ bàn giao K-081-1 khi phạm vi mới đạt cổng xuất. K-081-2 vẫn bị giữ, và phần thu hộ chưa gắn với kiện đã giao vẫn chưa được ghi nhận là thực thu.

Nếu dịch vụ không cho phép xuất một phần hoặc chưa xác định được cách sửa chứng từ, phải giữ phạm vi liên quan và yêu cầu đầu mối phụ trách giải quyết. Không tự chia hồ sơ để vượt hạn chế của dịch vụ.

### 8.3. Nhánh B: xuất đủ nhưng giao một phần

Nhánh B bắt đầu lại từ dữ liệu gốc: cả hai kiện đã được bàn giao hợp lệ theo `DOC-081/v1` và đi cùng phạm vi hai kiện. Tại đích:

- Lần giao `ATT-1` giao thành công K-081-1, có bằng chứng nhận năm cốc trong kiện này; thực thu 1.500 DCU.
- Lần giao `ATT-2` cho K-081-2 không thành công; không có bằng chứng giao thành công và không thu tiền.
- Lần giao lại `ATT-3` giao thành công K-081-2, có bằng chứng phù hợp. Khoản phải thu là 900 DCU nhưng ghi nhận thực thu ban đầu là 850 DCU.

Sau ATT-1, đơn được phản ánh là giao một phần; K-081-2 chưa giao. Tổng đã ghi nhận thu là 1.500 DCU, phần phải thu khi giao kiện còn lại là 900 DCU. Không ghi đơn “giao đủ” chỉ vì vận đơn có một lần giao thành công.

Sau ATT-3, nếu bằng chứng nhận hàng hợp lệ thì hai kiện có thể đều ở trạng thái đã giao, nhưng COD còn chênh 50 DCU: `2.400 − (1.500 + 850) = 50`. Không đổi 850 thành 900 bằng cách sao chép số tiền kế hoạch. Bảng kê đối soát phải giữ số phải thu, số thực thu, số đã nộp nếu có và nguyên nhân chênh lệch. Trong tình huống này chưa có dữ liệu nộp tiền nên chưa được kết luận đã nộp đủ.

Kết quả lần giao ATT-3 được gửi bằng sự kiện `EV-ATT-3`; mã lần giao và mã sự kiện là hai trường riêng. Nếu sự kiện này được gửi lại do mất kết nối, số thực thu vẫn là 850 DCU, không thành 1.700 DCU. Việc bổ sung hoặc sửa tiền sau xác minh phải có giao dịch điều chỉnh liên kết bản ghi gốc, lý do và người được quyền phê duyệt.

Giao một phần tại đích không tự động biến hóa đơn tám cốc thành hóa đơn năm cốc, vì hồ sơ xuất ban đầu vẫn phản ánh tám cốc đã xuất. Nếu phát sinh hoàn hàng hoặc điều chỉnh thương mại, xử lý theo quy trình riêng đã được xác nhận, không âm thầm sửa hồ sơ lịch sử.

### 8.4. Bộ quy tắc và kết quả đầu ra của nhánh B

Bảng sau là sản phẩm yêu cầu nghiệp vụ có thể giao cho nhóm kho, giao nhận và kiểm thử. Mọi dòng đều gắn với `SCOPE-081-A`, trừ khi có một phạm vi thay thế đã được duyệt riêng; không cộng số liệu của nhánh A vào nhánh B.

| Quy tắc | Điều kiện hoặc sự kiện | Kết quả bắt buộc và bằng chứng kiểm tra |
|---|---|---|
| R-01 — Hoàn tất hồ sơ | Tập kiện là K-081-1, K-081-2; phân bổ 5 + 3 cốc; tổng 96 USD và 3,30 kg cả bì; người có quyền duyệt | DOC-081/v1 hợp lệ cho hai kiện theo REQ-OD-07/v3; lưu nguồn từng dữ liệu và người duyệt; chưa tự ghi nhận xuất kho |
| R-02 — Bàn giao đủ | R-01 đạt, không có quyết định giữ, các điều kiện đối tác đạt và bên nhận xác nhận đúng hai kiện | Bảng kê bàn giao có hai mã kiện, phiên bản DOC-081/v1, người giao/nhận và bằng chứng; trạng thái vật lý chuyển đã bàn giao đúng phạm vi |
| R-03 — Giao một phần | ATT-1 có bằng chứng hợp lệ cho K-081-1; ATT-2 thất bại với K-081-2 | K-081-1 đã giao; K-081-2 chưa giao; đơn giao một phần; ghi thực thu 1.500 DCU, không tạo khoản thu cho ATT-2 |
| R-04 — Giao đủ, thiếu thu | ATT-3 có bằng chứng cho K-081-2, thực thu 850 DCU so với phải thu 900 DCU | Hai kiện đã giao; đơn giao đủ hàng; tổng thực thu 2.350 DCU; mở chênh lệch thiếu thu 50 DCU, chưa kết luận đã nộp tiền |
| R-05 — Gửi lại sự kiện | Nhận lại EV-ATT-3 cùng mã sự kiện và cùng nội dung | Giữ một tác động giao của ATT-3 và một ghi nhận thu 850 DCU; lưu dấu nhận lại để tra cứu; không tăng tổng thực thu |
| R-06 — Nội dung xung đột | Nhận lại cùng mã sự kiện EV-ATT-3 nhưng đổi thực thu từ 850 thành 900 DCU | Không ghi đè hoặc cộng tiền tự động; giữ dữ liệu gốc, mở xác minh và chỉ sửa bằng điều chỉnh được phê duyệt liên kết bản gốc |

Đầu ra sau toàn bộ nhánh B gồm hồ sơ xuất tám cốc còn truy vết được; hai kiện đã có bằng chứng giao; ba lần giao độc lập; thực thu 2.350 DCU; thiếu thu 50 DCU; dữ liệu nộp tiền chưa có. Trường nộp tiền phải thể hiện **chưa có bằng chứng**, không mặc định bằng 0 hoặc bằng số thực thu. Các ca AC-01, AC-06 và AC-09 đến AC-11 ở mục 10 kiểm tra các quy tắc này trên cả dữ liệu chi tiết và kết quả tổng hợp.

Ba lựa chọn thiết kế quan trọng:

1. **Khóa theo phạm vi hàng, không theo toàn bộ đơn:** đơn còn tám cốc nhưng một đợt xuất có thể chỉ chứa năm cốc. Liên kết phạm vi tránh lập hóa đơn hoặc bảng kê cho lượng hàng chưa xuất khi nhánh A xảy ra.
2. **Tách bằng chứng hàng và tiền:** bằng chứng giao đúng kiện có thể xác nhận hàng đã giao, nhưng không chứng minh đã thu đủ hoặc đã nộp tiền. Vì vậy R-04 giữ kết quả giao đủ đồng thời mở chênh lệch COD.
3. **Giữ phiên bản và sự kiện gốc:** mã sự kiện ổn định giúp xử lý gửi lại; liên kết phiên bản giúp phản hồi cũ không ghi đè bản mới. Nội dung khác nhau dưới cùng mã phải được xác minh, không xử lý như một lần gửi lại bình thường.

## 9. Quy tắc ngoại lệ cần thể hiện trong yêu cầu nghiệp vụ

| Tình huống | Xử lý dữ liệu và hồ sơ | Tác động vận hành |
|---|---|---|
| Mô tả hàng quá chung hoặc chưa có nguồn xác nhận | Trả yêu cầu bổ sung tới đúng người khai; lưu lý do chưa đạt | Chặn phê duyệt hồ sơ liên quan, không tự chế mô tả |
| Không biết tài liệu có điều kiện có áp dụng không | Gắn trạng thái chờ xác nhận yêu cầu | Chưa được coi bộ hồ sơ là đủ điều kiện |
| Tổng lượng đúng nhưng sai tập mã kiện | So khớp từng mã và quan hệ dòng hàng–kiện | Giữ những kiện/phạm vi bị ảnh hưởng để kiểm đếm |
| Số cân thay đổi sau đóng gói lại | Lưu số đo mới, thay phiên bản và xác định hồ sơ phải lập lại | Không bàn giao dựa trên phiên bản chưa cập nhật |
| Đối tác báo nhận dữ liệu nhưng chưa chấp nhận | Giữ hai trạng thái phản hồi riêng | Tiếp tục chờ nếu cổng xuất yêu cầu chấp nhận nghiệp vụ |
| Phản hồi cũ đến muộn | Gắn đúng phiên bản, giữ lịch sử và đánh giá xung đột | Không làm lùi trạng thái bản mới một cách máy móc |
| Quét nhãn hai lần tại cửa xuất | Không tăng số kiện; giữ sự kiện trùng để tra cứu | Không tạo thêm dòng bàn giao hoặc tính hai lần phí theo số kiện |
| Bằng chứng giao hàng không chỉ rõ kiện | Chưa đủ căn cứ tổng hợp giao đủ nếu có nhiều kiện | Chờ xác minh phạm vi đã nhận, không suy từ tên người nhận |
| COD khác kế hoạch | Ghi đúng thực thu và mở chênh lệch theo tiền tệ | Phân công đối soát; không đóng nghĩa vụ tiền chỉ vì hàng đã giao |
| Bản hồ sơ gửi sai người nhận hoặc thừa dữ liệu | Ghi nhận sự cố và thực hiện quy trình xử lý được phân quyền | Không tiếp tục phát tán bản sai để giữ tiến độ |

Quyền truy cập cần theo vai trò và phạm vi công việc. Đối tác chặng chỉ nhận các trường và tài liệu cần thiết theo thỏa thuận; không mặc định chia sẻ toàn bộ đơn hàng, dữ liệu người mua hoặc bảng thu hộ nội bộ. Trong dữ liệu đào tạo và kiểm thử, dùng định danh giả và bằng chứng giả lập được ghi nhãn rõ.

## 10. Tiêu chí nghiệm thu bám vào kho và giao nhận

Các ví dụ dưới đây dùng quy tắc và dữ liệu giả định của bài. Mỗi ca kiểm thử cần kiểm tra cả kết quả hiển thị lẫn nhật ký và phần dữ liệu không được phép thay đổi.

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Bộ gốc đủ hai kiện, dữ liệu khớp, người có quyền duyệt | Hồ sơ được duyệt đúng phạm vi; lưu người duyệt, phiên bản và quy tắc; chưa tự đổi kiện thành đã xuất |
| AC-02 | Thiếu nguồn xác nhận cho trường bắt buộc rồi yêu cầu khóa bộ xuất | Báo rõ trường thiếu và đầu mối bổ sung; không tạo trạng thái đủ điều kiện bằng dữ liệu tự điền |
| AC-03 | Bảng kê chứa K-081-1, K-081-2 nhưng dữ liệu vận đơn chứa K-081-1, K-081-3 | Chặn do sai tập kiện dù số kiện đều bằng hai |
| AC-04 | Bản đã duyệt bị thay số lượng hoặc khối lượng có ảnh hưởng | Mở yêu cầu sửa đổi, giữ bản cũ; bản mới chưa duyệt không được dùng tại cổng xuất |
| AC-05 | Nhánh A được cho phép xuất một phần, hồ sơ mới được duyệt | Chỉ K-081-1 nằm trong bảng kê thực xuất; lượng chưa xuất vẫn được theo dõi ở đơn; hồ sơ hai kiện không bị sửa mất lịch sử |
| AC-06 | Gửi lại cùng sự kiện quét bàn giao ba lần | Một tác động bàn giao cho kiện; tổng số kiện không tăng; có thể tra cứu các lần nhận lại |
| AC-07 | Nhận phản hồi từ chối v1 sau khi v2 đã được chấp nhận | Lưu phản hồi ở v1; trạng thái v2 không bị ghi đè; xung đột liên phiên bản được xử lý theo quy tắc |
| AC-08 | Thiết bị mất kết nối, dùng phiên bản đã bị thay thế rồi đồng bộ | Hiển thị chờ đồng bộ trước đó; khi nhận, giữ dấu thời gian thực hiện/nhận và đánh dấu xung đột; không tự phê duyệt lại bản cũ |
| AC-09 | Nhánh B sau ATT-1 và ATT-2 | Một kiện đã giao, một kiện chưa giao, đơn giao một phần; thực thu 1.500 DCU; không nhân đôi tiền do hai lần giao |
| AC-10 | Nhánh B sau ATT-3, có bằng chứng giao kiện thứ hai và thực thu 850 DCU | Hàng có thể giao đủ nhưng còn chênh COD 50 DCU; chưa kết luận nộp tiền; gửi lại ATT-3 không cộng thêm 850 DCU |
| AC-11 | Một bằng chứng chỉ tham chiếu đơn, không xác định kiện trong đơn nhiều kiện | Không tự xác nhận mọi kiện đã giao; tạo công việc xác minh đúng phạm vi bằng chứng |
| AC-12 | Người không có quyền sửa trị giá hoặc tải chứng từ của phạm vi khác | Từ chối thao tác theo phân quyền; không lộ nội dung hồ sơ ngoài phạm vi; có dấu vết theo chính sách |

Không dùng một thông báo “thành công” làm đủ bằng chứng nghiệm thu. Với AC-06, chẳng hạn, phải kiểm tra số dòng bàn giao có hiệu lực, tập mã kiện, tổng khối lượng và lịch sử sự kiện. Với AC-10, cần đối chiếu cả bằng chứng giao hàng lẫn sổ thu hộ, không chỉ nhìn trạng thái vận đơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Có đủ ba tệp nên đánh dấu hồ sơ hợp lệ | Chỉ kiểm tra hiện diện, bỏ qua nội dung và phạm vi; kho có thể xuất hàng theo bản nháp sai | Sai: “Có hóa đơn là đạt”. Đúng: kiểm tra mã phạm vi, phiên bản, tập kiện, lượng hàng, nguồn xác nhận và người duyệt trước khi cho qua cổng xuất |
| Hai bảng đều ghi hai kiện nên coi là khớp | So tổng thay vì so định danh; K-081-3 có thể thay nhầm K-081-2 | So tập mã kiện và phân bổ từng dòng hàng; chặn phạm vi có mã thiếu/thừa dù tổng bằng nhau |
| Đổi số cân trong bản đã gửi để khớp bản in | Không quản lý phiên bản hoặc nhầm tịnh với cả bì; người nhận giữ bản khác với kho | Giữ số đo gốc, đúng loại và đơn vị; tạo sửa đổi liên kết bản cũ, duyệt và theo dõi phản hồi cho bản thay thế |
| Điều kiện chứng từ còn trống được coi là không áp dụng | Nhầm thiếu dữ liệu với một quyết định đã xác nhận; hồ sơ được giải phóng quá sớm | Dùng ba trạng thái áp dụng, không áp dụng, chưa xác định; lưu người xác nhận và chặn phê duyệt khi điều kiện bắt buộc chưa rõ |
| Mỗi lượt gửi lại quét là thêm một lượt bàn giao | Thiếu chống ghi trùng và kiểm tra nghiệp vụ; tổng kiện hoặc phí theo kiện bị tăng | Khử trùng theo nguồn và mã sự kiện, kiểm tra thêm kiện–nghiệp vụ–phạm vi; cùng mã khác nội dung phải mở xung đột, không cộng dồn |
| Phản hồi đến cuối cùng luôn ghi đè trạng thái hiện tại | Dùng thời điểm nhận thay cho quan hệ phiên bản; bản mới bị từ chối bởi phản hồi dành cho bản cũ | Gắn phản hồi vào mã yêu cầu và phiên bản; chưa xác định được phiên bản thì chờ xác minh, không tự đoán |
| Giao đủ nên điền thực thu bằng COD kế hoạch | Trộn tiến độ hàng với tiền; che thiếu thu và nhầm đã thu với đã nộp | Sai: ATT-3 tự điền 900 DCU. Đúng: giữ 850 DCU, mở thiếu thu 50 DCU và chỉ kết luận nộp tiền khi có bằng chứng nộp |

## Bài thực hành

Các bài độc lập, chỉ dùng hàng thông thường không nguy hiểm. Không cộng dữ kiện giữa các bài hoặc vào ORD-081. Dữ liệu, tiền tệ và quy tắc đều là giả định đào tạo.

### Bài 1 — Đối chiếu phạm vi và điều kiện bàn giao

Đây là ca độc lập, không cộng vào ORD-081. Đơn `ORD-092` có mười quyển sổ giấy mới, hàng thông thường không nguy hiểm, đơn giá 4 USD/quyển. Phạm vi xuất có kiện A chứa sáu quyển và kiện B chứa bốn quyển. Cả bì thực đo: A là 1,80 kg; B là 1,20 kg. Quy tắc giả định yêu cầu hóa đơn, bảng kê và dữ liệu vận đơn cùng phản ánh phạm vi xuất đã duyệt trước khi bàn giao.

Bản nháp hiện có:

- Hóa đơn: mười quyển, tổng 40 USD.
- Bảng kê: A có sáu quyển, B có ba quyển.
- Vận đơn: hai kiện A và B, tổng cả bì 3,00 kg.
- B đã bị giữ do cần xác minh số lượng thực tế; chưa có quyết định cho phép xuất một phần.
- Thiết bị gửi hai lần cùng mã sự kiện “quét A tại cửa xuất”; chưa có xác nhận bên nhận bàn giao.

Hãy xác định: bộ nháp đã khớp chưa, có được xuất riêng A không, hai sự kiện quét có chứng minh đã bàn giao hai kiện không, và cần thông tin nào trước khi lập lại hồ sơ?

Đầu ra: bảng bốn dòng tương ứng bốn câu hỏi, mỗi dòng nêu kết luận, dữ liệu làm căn cứ và việc cần xác minh; nếu lập phạm vi mới chỉ A sau khi được phép, tính lượng, trị giá và cả bì của phạm vi đó.

### Bài 2 — Chuẩn hóa đơn vị mà không đổi bản chất dữ liệu

Đơn ORD-093 gồm 12 quyển sổ giấy mới, đơn giá 2 USD/quyển. Kho đã xác nhận C chứa một hộp bán hàng, mỗi hộp sáu quyển; D chứa sáu quyển rời. Cả bì đo sau đóng gói của C là 2,10 kg và D là 2,30 kg. Hóa đơn ghi 12 quyển, 24 USD. Bảng kê nháp ghi C = 1, D = 6, cùng đơn vị “quyển”, tổng 7 quyển. Nguồn cân xuất ra tổng `4 400 g`; vận đơn nháp đưa số quy đổi 4,40 kg vào trường tịnh, để trống trường cả bì. Quy tắc dịch vụ yêu cầu cả bì và lượng theo quyển; chưa có số đo tịnh được xác nhận.

Đầu ra: bảng kê C/D và tổng đã chuẩn hóa; bảng đối chiếu hóa đơn–bảng kê–vận đơn; hai kiểm tra chặn bản nháp hiện tại; cách lưu nguồn và trường tịnh chưa xác định. Không tự bịa số đo còn thiếu.

### Bài 3 — Đồng bộ trễ và xung đột phiên bản

DOC-094/v1 cho kiện K-094 đã bị thay thế bởi v2; v2 đã được duyệt và đối tác chấp nhận nghiệp vụ. Thiết bị mất kết nối vẫn tham chiếu v1, ghi sự kiện U-094 thông báo đã bàn giao K-094 nhưng không có xác nhận bên nhận; thực tế bàn giao đang chờ xác minh. Khi có mạng, cùng sự kiện và cùng nội dung được gửi ba lần. Một phản hồi từ chối v1 đến sau phản hồi chấp nhận v2. Dịch vụ không có phương án bàn giao ngoại tuyến được phê duyệt.

Đầu ra: kết quả xử lý từng loại bản ghi, trạng thái được giữ nguyên, trạng thái chưa được kết luận và công việc xác minh cần mở. Liệt kê tối thiểu sáu trường nhật ký cần lưu để đối chiếu, không xóa sự kiện chỉ vì sai quy trình.

### Bài 4 — Thiết kế đầu ra nghiệm thu hàng và COD

Đơn ORD-095 gồm sáu quyển lịch giấy mới, đơn giá 5 USD/quyển. P chứa ba quyển, cả bì 1,10 kg; Q chứa ba quyển, cả bì 1,20 kg. Hồ sơ v1 đúng phạm vi hai kiện đã được duyệt và cả hai đã được bàn giao hợp lệ. COD thỏa thuận là 300 DCU mỗi kiện; thu theo kiện đã giao, không thu trước phần chưa giao. ATT-951 giao P thành công, bằng chứng chỉ rõ P, thu 300 DCU. ATT-952 giao Q thất bại, thu 0. ATT-953 giao Q thành công với bằng chứng phù hợp, thực thu 280 DCU; bản ghi ATT-953 được gửi lại nguyên trạng. Chưa có dữ liệu nộp tiền hoặc hoàn hàng.

Đầu ra: bản tổng hợp hồ sơ xuất và bảng trạng thái sau ATT-951/952, sau ATT-953, sau gửi lại; số phải thu, thực thu và chênh lệch; ít nhất ba tiêu chí Given–When–Then cho giao một phần, thiếu thu và gửi trùng. Nêu những dữ liệu lịch sử không được tự sửa.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1 — Phạm vi và bàn giao**

1. Bộ nháp chưa khớp vì bảng kê chỉ phân bổ chín quyển, trong khi hóa đơn là mười. Tổng khối lượng 3,00 kg đúng về phép cộng nhưng không khắc phục sai số lượng.
2. Chưa được tự xuất riêng A: cần xác minh phạm vi hàng thực tế và có quyết định cho phép xuất một phần theo dịch vụ. Không sửa số lượng của B từ ba lên bốn chỉ vì đơn có mười quyển.
3. Hai lần gửi cùng mã sự kiện không tạo hai kiện hay hai lần bàn giao. Chúng chỉ thể hiện gửi lại một sự kiện; quét A cũng chưa thay thế xác nhận nhận bàn giao đang thiếu.
4. Cần kết quả kiểm đếm B, cách xử lý quyết định giữ, quyền cho phép xuất một phần, phạm vi hàng được xác nhận và yêu cầu sửa hoặc thay thế hồ sơ đã được duyệt/gửi nếu có. Nếu chỉ A được xuất sau phê duyệt, phạm vi mới là sáu quyển, trị giá 24 USD và cả bì 1,80 kg; bốn quyển còn lại vẫn phải được theo dõi. Các số này là kết quả theo giả định cho phép xuất A, không phải lý do để tự cho phép xuất.

**Bài 2 — Chuẩn hóa đơn vị**

| Nội dung | Kết quả đúng | Giải thích |
|---|---|---|
| Kiện C | 1 hộp × 6 = 6 quyển; cả bì 2,10 kg | Quy đổi theo nguồn kho đã xác nhận, vẫn lưu số lượng và đơn vị gốc |
| Kiện D | 6 quyển; cả bì 2,30 kg | Không cần quy đổi số lượng |
| Tổng phạm vi | 12 quyển, 24 USD; cả bì 4,40 kg = 4 400 g | Khớp hóa đơn sau sửa bảng kê; chỉ cộng cùng đại lượng |
| Vận đơn | Điền 4,40 kg vào cả bì; tịnh để chưa xác định | Đổi g sang kg không biến cả bì thành tịnh; chưa có nguồn để lập số tịnh |

Hai kiểm tra chặn bản nháp: phân bổ hiện tại 7 quyển không khớp hóa đơn 12 quyển; trường cả bì bắt buộc còn trống dù có nguồn cân. Giữ nguồn quy đổi hộp–quyển, bản ghi cân, đơn vị gốc, người xác nhận và phiên bản sửa. Bản nháp đã sửa chỉ được dùng sau kiểm tra và duyệt; không tự điền tịnh bằng cả bì để làm đầy dữ liệu.

**Bài 3 — Đồng bộ trễ**

- Nhận U-094 ba lần nhưng chỉ một sự kiện nghiệp vụ được xem xét, kèm dấu vết ba lần tiếp nhận; không tạo ba dòng bàn giao có hiệu lực. Cùng nội dung không phải ba lần chuyển hàng.
- Lưu U-094 như ngoại lệ cần xác minh: tham chiếu v1 đã thay thế, thiếu xác nhận bên nhận và không có quyền bàn giao ngoại tuyến. Không dùng v2 để phê duyệt hồi tố; cũng không xóa thông tin rằng thiết bị đã báo sự kiện thực tế.
- Lưu phản hồi từ chối tại v1; v2 vẫn được duyệt và chấp nhận nghiệp vụ. Phản hồi đến muộn không thuộc v2 nên không làm lùi trạng thái của v2.
- Chưa kết luận K-094 đã bàn giao hợp lệ. Giao người có trách nhiệm xác minh vị trí kiện, xác nhận bên nhận, thời điểm thực tế và bộ hồ sơ đã dùng; nếu có bàn giao ngoài quy trình, ghi rõ ngoại lệ và xử lý theo quyền hạn.
- Nhật ký lưu ít nhất: mã sự kiện U-094, nguồn/thiết bị, mã kiện, loại thao tác, người thao tác, địa điểm, thời điểm thực hiện có múi giờ, thời điểm nhận có múi giờ, phiên bản v1 và tham chiếu bằng chứng còn thiếu. Hai mốc thời gian giúp phân biệt trễ đồng bộ với thời điểm thực tế.

**Bài 4 — Đầu ra nghiệm thu**

Hồ sơ xuất giữ sáu quyển × 5 USD = 30 USD, hai kiện P/Q, cả bì 2,30 kg và phiên bản v1. Không tự rút hồ sơ xuống ba quyển khi mới giao được P, vì cả hai kiện đã xuất hợp lệ.

| Mốc | Hàng và lần giao | COD phải thu theo kết quả giao | Thực thu lũy kế | Chênh lệch thiếu thu |
|---|---|---:|---:|---:|
| Sau ATT-951/952 | P đã giao; Q chưa giao; đơn giao một phần, hai lần giao | 300 DCU; 300 DCU của Q chưa đến lần thu thành công | 300 DCU | 0 DCU trên phần đã giao |
| Sau ATT-953 | P/Q đã giao; đơn giao đủ; ba lần giao | 600 DCU | 580 DCU | 20 DCU |
| Sau gửi lại ATT-953 | Không thêm lần giao, không thêm kiện | 600 DCU | 580 DCU | 20 DCU |

Nghĩa vụ COD theo toàn đơn vẫn là 600 DCU từ đầu, nhưng phần đến hạn thu gắn kết quả giao như quy tắc đề bài. Nộp tiền ở mọi mốc là chưa có dữ liệu, không kết luận đã nộp hay thiếu nộp.

1. **Given** P/Q đã xuất hợp lệ, **When** ATT-951 thành công và ATT-952 thất bại, **Then** chỉ P đã giao, đơn giao một phần và thực thu 300 DCU; bằng chứng P không xác nhận giao Q.
2. **Given** Q phải thu 300 DCU, **When** ATT-953 giao thành công và ghi nhận 280 DCU, **Then** Q đã giao, mở thiếu thu 20 DCU và giữ thực thu 280 DCU của lần này; không lấy kế hoạch thay số tiền thực tế.
3. **Given** ATT-953 đã được áp dụng, **When** cùng bản ghi được gửi lại, **Then** số lần giao có hiệu lực vẫn ba và tổng thực thu vẫn 580 DCU; giữ dấu nhận lại để tra cứu.

Không sửa hồ sơ xuất v1, bằng chứng từng lần giao, số tiền thực thu gốc hoặc thời điểm lịch sử để làm khớp tổng. Điều chỉnh sau xác minh phải có bản ghi liên kết và người phê duyệt, vì cần truy vết cả dữ kiện gốc lẫn quyết định sửa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có đủ tên tệp đính kèm chưa đủ để kết luận hồ sơ đủ điều kiện bàn giao?
2. Phạm vi xuất khác toàn bộ đơn hàng ở điểm nào, và vì sao cần liên kết tới dòng hàng trong từng kiện?
3. “Không áp dụng” khác “chưa xác định” đối với chứng từ có điều kiện như thế nào?
4. Vì sao phản hồi “đã nhận dữ liệu” của đối tác không nhất thiết cho phép xuất kho?
5. Điều gì xảy ra nếu cùng mã sự kiện được gửi lại nhưng số tiền bên trong khác bản đầu?
6. Bằng chứng giao đủ hàng, số tiền đã thu và số tiền đã nộp cho bên nhận đối soát chứng minh ba việc gì khác nhau?

<details>
<summary>Mở đáp án tự kiểm tra 1–6</summary>

1. Tên tệp chỉ chứng minh hiện diện. Cần kiểm tra nội dung, phạm vi kiện, nguồn, phiên bản và phê duyệt; một bộ đủ tệp vẫn có thể mô tả sai lượng hàng đang chờ xuất.
2. Đơn biểu thị nhu cầu thương mại, còn phạm vi xuất chỉ mô tả lượng được xác nhận cho một đợt. Liên kết tới dòng hàng trong kiện giúp biết phần nào đã xuất/giao hoặc còn giữ khi tách chuyến, thay vì suy từ tổng đơn.
3. Không áp dụng là kết luận đã được người có trách nhiệm xác nhận theo quy tắc; chưa xác định là thiếu quyết định. Trạng thái thứ hai phải chờ làm rõ nếu ảnh hưởng điều kiện xuất, không được mặc định bỏ tài liệu.
4. Đó có thể chỉ là tiếp nhận kỹ thuật. Nếu dịch vụ yêu cầu chấp nhận nghiệp vụ, phải có phản hồi đúng loại, đúng yêu cầu và đúng phiên bản, cùng các điều kiện vật lý khác của cổng xuất.
5. Đây là xung đột dữ liệu, không phải một lần gửi lại giống hệt. Giữ bản gốc, mở xác minh, không cộng thêm hoặc ghi đè tiền; thay đổi hợp lệ đi bằng điều chỉnh có liên kết và phê duyệt.
6. Bằng chứng giao xác nhận phần hàng người nhận đã nhận; bản ghi thu xác nhận tiền thực nhận theo lần thu; bằng chứng nộp xác nhận tiền chuyển cho đầu mối đối soát. Có bằng chứng ở một bước không tự chứng minh bước khác đã hoàn tất.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bộ hồ sơ có mã phạm vi, tập kiện và phân bổ dòng hàng đối chiếu được với hàng đã xác nhận tại kho.
- [ ] Ma trận yêu cầu ghi tuyến/dịch vụ giả định, phiên bản hiệu lực, mốc hoàn thành, người xác nhận và thao tác bị chặn khi thiếu.
- [ ] Điều kiện chứng từ phân biệt rõ áp dụng, không áp dụng và chưa xác định; quyết định có nguồn và người chịu trách nhiệm.
- [ ] Kiểm tra cả tập mã kiện lẫn tổng lượng; số lượng chỉ được cộng sau khi chuẩn hóa đơn vị có nguồn xác nhận.
- [ ] Khối lượng tịnh, cả bì và tính cước có trường riêng; không tự sửa số đo hoặc chọn dung sai để làm khớp chứng từ.
- [ ] Thay đổi trọng yếu sau duyệt tạo sửa đổi có liên kết bản cũ và đánh giá lại điều kiện đối tác cho phần bị ảnh hưởng.
- [ ] Cổng xuất không chỉ dựa vào hồ sơ: kiểm tra quyết định giữ, quyền thao tác, phiên bản và xác nhận bàn giao theo quy trình.
- [ ] Kiểm thử gửi lại cùng sự kiện không tăng kiện, lần bàn giao hoặc tiền; cùng mã khác nội dung mở xung đột.
- [ ] Kiểm thử phản hồi cũ đến muộn và thiết bị ngoại tuyến không ghi đè phiên bản mới, không tự cấp quyền hồi tố hoặc xóa dấu vết thực tế.
- [ ] Kiểm thử giao một phần bằng bằng chứng chỉ rõ kiện; tổng hợp đơn/vận đơn không tự đổi tất cả kiện thành đã giao.
- [ ] Bảng COD tách phải thu, thực thu, đã nộp và chênh lệch theo tiền tệ; thiếu bằng chứng nộp không bị tự điền số.
- [ ] Chỉ chia sẻ trường và chứng từ đúng vai trò, đúng phạm vi được phép; dữ liệu học tập dùng định danh giả, không khai báo sai để vượt kiểm soát.

## Kết luận

Bộ dữ liệu hàng hóa và chứng từ có giá trị vận hành khi truy được từ từng dòng hàng đến từng kiện, đúng phạm vi vận chuyển và đúng phiên bản được chấp thuận. Trước mỗi điểm bàn giao, cần biết hồ sơ nào đang có hiệu lực, hàng nào thực sự được giao nhận và ai xử lý phần còn thiếu.

Các ranh giới quan trọng là: đủ hồ sơ khác với đã bàn giao, đã bàn giao khác với đã giao người nhận, và giao đủ hàng khác với đã đối soát đủ tiền. Giữ các ranh giới này trong dữ liệu, nhật ký quét, bằng chứng giao hàng và bảng kê COD giúp kho và giao nhận xử lý đúng cả khi tách chuyến, giao một phần, quét trùng, cập nhật đến muộn hoặc mất kết nối.

## Tài liệu tham khảo

- [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): Tra cứu UN Layout Key, các khuyến nghị và mô hình dữ liệu tham chiếu về thương mại, vận chuyển để thiết kế trường dữ liệu và quan hệ giữa chứng từ; không dùng như danh mục chứng từ bắt buộc của mọi tuyến.
- [World Customs Organization — WCO Data Model](https://www.wcoomd.org/): Từ cổng chính thức, tra cứu WCO Data Model để tham khảo cách chuẩn hóa dữ liệu hàng hóa, bên tham gia và thông điệp; không suy ra nghĩa vụ khai báo hiện hành cho tuyến O–D giả định.
- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình dữ liệu sự kiện và trao đổi khả năng truy vết, hỗ trợ xác định đối tượng, thời gian, địa điểm và ngữ cảnh quét; một sự kiện quét vẫn không thay thế phê duyệt hồ sơ hay bằng chứng thu tiền.
