# Xác định mã bán cho sản phẩm đóng gói sẵn và bộ tự chọn

> Mã khách mua phải chỉ rõ cửa hàng đang cam kết giao một gói cố định hay thực hiện một cấu hình do khách chọn. Nguyên tắc cốt lõi là tách mã bán, cấu thành được chấp nhận và nguồn tồn thực sự: một dòng “bộ quà” không cho phép giữ thiếu thành phần, trừ tồn hai lần hoặc hoàn tiền theo cấu hình hiện tại thay vì đơn cũ.

## Mục tiêu học tập

- Phân biệt mã bán của gói đã đóng sẵn với mã định nghĩa bộ tự chọn và mã hàng thành phần.
- Xác định những lựa chọn tạo thành một cấu hình mua khác nhau mà không sinh mã hàng vô hạn.
- Mô tả ánh xạ từ dòng bộ sang phần lượng cần giữ, giao, trả và hoàn theo từng mô hình.
- Tính tiền thực trả, tiền hoàn một phần và viết tiêu chí nghiệm thu cho chiếc cuối, yêu cầu gửi lại hoặc cấu thành thay đổi.

## 1. Câu hỏi đầu tiên: cửa hàng đang bán một vật phẩm đã có hay một cam kết lắp bộ?

Tên “combo”, “set” hay “bộ quà” chưa đủ để chọn cách quản lý mã bán. Hai sản phẩm có ảnh bìa giống nhau có thể có cách giữ hàng và hậu mãi hoàn toàn khác nhau.

**Sản phẩm đóng gói sẵn** đã được tạo thành một đơn vị có thể nhận diện và kiểm đếm trước khi khách mua. Ví dụ, hộp P đã có một cốc và hai túi trà, được niêm phong và có mã hộp. Khi bán, cửa hàng có thể giữ một hộp P từ nguồn tồn của hộp. Các thành phần đã rời nguồn hàng rời khi đóng hộp, không tiếp tục được coi là ba món rời sẵn bán.

**Bộ tự chọn** là một cách bán cho phép khách lựa chọn thành phần theo quy tắc. Ví dụ, khách chọn hai cốc trong danh sách màu được cung ứng và một túi trà. Sau khi chốt, cửa hàng phải lấy đúng các SKU thành phần để thực hiện bộ. Không thể chỉ ghi “đã giữ một bộ” nếu chưa bảo đảm từng thành phần bắt buộc.

| Câu hỏi nghiệp vụ | Gói đóng sẵn | Bộ tự chọn lấy từ hàng rời |
|---|---|---|
| Trước khi khách mua có một đơn vị bộ đã được kiểm đếm không? | Có, hộp/gói là đơn vị tồn có thể bán | Chưa có bộ vật lý tương ứng với từng lựa chọn |
| Khách có được thay thành phần khi mua không? | Thường không; nếu cho phép thì phải mô tả luồng riêng | Có, trong tập lựa chọn và định mức đã công bố |
| Giữ hàng dựa vào đâu? | Số gói đúng mã, phiên bản và nguồn tồn | Số lượng của từng thành phần đã chọn |
| Giao một bộ nghĩa là gì? | Giao đúng một gói với cấu thành cam kết | Giao đủ phần lượng được yêu cầu bởi cấu hình |
| Trả lại một món trong bộ có mặc nhiên hợp lệ không? | Không; phụ thuộc chính sách của gói và ngoại lệ được chấp nhận | Cũng không mặc nhiên, nhưng có thể đặc tả ở cấp thành phần |

Một gói có thể được chuẩn bị sau khi khách đặt nhưng vẫn có cấu thành cố định. Khi đó cần tách hai trục: **cấu thành có cố định không** và **bộ đã có tồn riêng chưa**. Không được suy từ chữ “cố định” rằng luôn có một SKU tồn kho bộ. Trong bài này, “gói đóng sẵn” là gói đã có tồn riêng; bộ tự chọn được lắp từ hàng rời. Những cách triển khai khác phải được mô tả bằng cùng các câu hỏi, không ép vào tên gọi.

## 2. Tách các lớp mã để mỗi mã trả lời đúng một việc

### 2.1. Mã sản phẩm, mã bán và mã tồn không phải cùng một vai trò

Một bản thiết kế có thể dùng chung một định danh cho vài vai trò khi chúng thực sự trùng nhau, nhưng vẫn phải mô tả ý nghĩa riêng của từng vai trò.

| Lớp nhận diện | Câu hỏi được trả lời | Ví dụ giả định |
|---|---|---|
| Sản phẩm giới thiệu | Khách đang xem nhóm sản phẩm nào? | `QUA-TRA` |
| Mặt hàng/chào bán được chọn mua | Khách mua cách bán nào, trong điều kiện nào? | `HOP-P-V1`, `BO-T-V2` |
| Mã hàng kiểm đếm | Nguồn tồn thực sự có thể giữ và giao là gì? | `PACK-P-01`, `COC-XANH`, `COC-TRANG`, `TRA-100` |
| Phiên bản cấu thành | Hộp hoặc bộ này được cam kết gồm những gì? | P phiên bản 1, T phiên bản 2 |
| Cấu hình cụ thể trên dòng | Khách đã chọn màu, phần lượng và lựa chọn nào? | Một cốc xanh, một cốc trắng, một trà 100 g |
| Dòng đơn | Quyền và phần lượng nào của một giao dịch đang được xử lý? | `O-501/L2` |

`BO-T-V2` có thể là mã định nghĩa cách bán và bộ quy tắc lựa chọn, không nhất thiết là một đống tồn vật lý mang mã đó. Cấu hình được chấp nhận trên dòng sẽ chỉ đến các mã thành phần thật. Ngược lại, `PACK-P-01` trong ví dụ có tồn riêng vì hộp đã đóng và kiểm đếm.

Không lấy mã dòng đơn làm SKU. Mã dòng giúp phân biệt hai lần mua có giá, cấu hình hoặc người nhận khác nhau; nó không tự tạo một loại hàng mới để quản lý tồn.

### 2.2. Khi nào cần một mã bán khác?

Tạo hoặc phân biệt mã bán khi sự khác biệt làm thay đổi đối tượng khách chấp nhận mua, chẳng hạn:

- Hộp hai túi trà khác hộp ba túi trà về định mức giao.
- Hộp niêm phong khác bộ lấy hàng rời về cách đáp ứng hoặc chính sách đã công bố.
- Gói tiêu chuẩn khác gói có phụ kiện bắt buộc hoặc quyền sử dụng đi kèm.
- Cùng kiểu hộp nhưng có dung lượng hay phiên bản thành phần không thể thay thế mà vẫn giữ nguyên cam kết.

Không tạo SKU mới chỉ vì thay ảnh chiến dịch, tên bộ sưu tập hoặc thông điệp tiếp thị khi hàng cần giao không thay đổi. Cũng không tự tạo một SKU kho mới cho mọi câu lời chúc khách nhập. Lời chúc có thể là cấu hình dịch vụ trên dòng và một nghĩa vụ thực hiện, không phải một loại tồn vật lý.

Nếu thay đổi thành phần của hộp nhưng giữ nguyên tên hiển thị, vẫn cần cách nhận diện phiên bản đúng. Không được dùng tên “Hộp quà mùa đông” làm khóa duy nhất rồi sửa nội dung phía sau, khiến đơn cũ không còn biết đã mua loại nào.

## 3. Mã bộ tự chọn phải đi cùng hợp đồng lựa chọn

Một mã bộ tự chọn chỉ có ý nghĩa khi các lựa chọn hợp lệ được xác định đủ để tính giá và thực hiện đơn.

### 3.1. Mô tả nhóm lựa chọn và định mức

Ví dụ định nghĩa `BO-T-V2`:

| Nhóm | Lượng phải chọn cho một bộ | Lựa chọn hợp lệ | Ràng buộc |
|---|---:|---|---|
| Cốc | 2 chiếc | `COC-XANH`, `COC-TRANG` | Được chọn hai chiếc cùng màu hoặc mỗi màu một chiếc |
| Trà | 1 túi | `TRA-100` | Đúng quy cách túi 100 g, không thay bằng hộp khác |
| Thiệp | 0 hoặc 1 tấm | Thiệp tiêu chuẩn | Miễn phí trong ví dụ; không có giới hạn nguồn trong ca học tập |

Bộ mua số lượng 3 với cấu hình một cốc xanh, một cốc trắng, một trà cho mỗi bộ tạo nghĩa vụ giao **3 cốc xanh + 3 cốc trắng + 3 túi trà**, không phải chỉ ba món. Phải phân biệt lượng bộ, lượng lựa chọn trong một bộ và lượng thành phần tổng.

Quy tắc có thể yêu cầu chọn đúng, ít nhất hoặc tối đa một số lượng. Cần ghi rõ giới hạn áp dụng **trên một bộ** hay **trên cả dòng**, vì hai cách hiểu tạo kết quả khác nhau khi khách mua nhiều bộ.

### 3.2. Định danh cấu hình mà không tạo tích tổ hợp giả

Cấu hình nên giữ được:

- Mã định nghĩa bộ và phiên bản quy tắc.
- Từng mã thành phần, đơn vị và số lượng trong một bộ.
- Lựa chọn có ảnh hưởng đến đáp ứng, như gói quà, lời khắc hoặc tài khoản nhận quyền nếu có.
- Những điều kiện được khách chấp nhận cho cấu hình này.

Đổi thứ tự hiển thị “xanh rồi trắng” thành “trắng rồi xanh” không nhất thiết là cấu hình khác nếu hai cốc không có vị trí chức năng. Phải có quy tắc chuẩn hóa để không nhân dòng, giá hoặc giữ hàng chỉ vì thứ tự gửi dữ liệu khác nhau.

Ngược lại, một cốc xanh + một trắng không được gộp thành hai cốc xanh vì cùng sản phẩm cha. Với gói có vị trí như “món chính” và “món tặng”, việc đảo vị trí có thể đổi ưu đãi hoặc nghĩa vụ giao; khi đó vị trí là một phần của cấu hình.

Cấu hình giống nhau chưa đủ để tự gộp hai dòng. Còn phải xét chào bán, điều kiện giá, cá nhân hóa, người nhận và phạm vi giao dịch. Hai bộ cùng thành phần nhưng một bộ có lời khắc riêng có thể phải theo dõi thành hai dòng thực hiện.

### 3.3. Ba loại lựa chọn không được đánh đồng

1. **Tổ hợp hợp lệ nhưng hiện thiếu hàng:** bộ xanh–trắng được định nghĩa nhưng cốc trắng hết khả dụng. Giữ ý nghĩa cấu hình, báo chưa thể đáp ứng theo quy tắc; không biến nó thành cấu hình chưa từng tồn tại.
2. **Tổ hợp không cung ứng:** khách yêu cầu cốc đỏ trong khi bộ chỉ cho xanh/trắng. Không được chấp nhận chỉ vì kho có một mã cốc đỏ bán lẻ.
3. **Lựa chọn đủ hàng nhưng vi phạm định mức:** chọn ba cốc và không chọn trà. Hệ thống cần báo điều kiện lựa chọn chưa đạt, không âm thầm bỏ cốc dư hoặc thêm trà mặc định mà khách chưa xác nhận.

## 4. Từ mã bán đến lượng cần giữ: chỉ có một nguồn cho mỗi đơn vị hàng

### 4.1. Gói đóng sẵn có tồn riêng

Giả định một hộp `PACK-P-01` đã gồm một cốc xanh và hai túi trà. Tại thời điểm đóng hộp, các thành phần đã được chuyển khỏi nguồn hàng rời sang nguồn hộp theo một nghiệp vụ có kiểm soát. Khi bán một hộp:

- Giữ một hộp `PACK-P-01` ở kho được chọn.
- Không giữ thêm một cốc và hai trà từ nguồn hàng rời.
- Cấu thành vẫn phải tra được để giải thích nội dung bán, kiểm nhận hoặc xử lý lỗi.

Nếu cửa hàng quyết định mở hộp để bán rời, đó là **một nghiệp vụ tháo gói**. Cần xác nhận hộp chưa thuộc giữ/cam kết khác, cập nhật nguồn hộp và kiểm nhận thành phần trước khi tăng hàng rời khả dụng. Đổi trạng thái “hộp không bán nữa” không tự chứng minh rằng các món bên trong đã được lấy ra, đủ chất lượng và sẵn bán.

### 4.2. Bộ tự chọn lấy từ hàng rời

Một bộ cấu hình xanh–trắng–trà cần giữ một cốc xanh, một trắng và một trà. Kết quả chấp nhận bộ phải phụ thuộc vào đủ những phần bắt buộc đó.

| Thành phần cho một bộ | Nhu cầu giữ | Nếu không đủ |
|---|---:|---|
| `COC-XANH` | 1 chiếc | Không thể chấp nhận cấu hình này theo chính sách chốt đủ bộ |
| `COC-TRANG` | 1 chiếc | Không thay bằng xanh dù còn xanh, trừ khi khách đồng ý cấu hình mới |
| `TRA-100` | 1 túi | Không báo “đủ hai cốc nên bộ thành công” |

Nếu hai khách tranh chiếc cốc trắng cuối, chỉ một cấu hình có thể giữ nó tại cùng thời điểm. Giới hạn phải được kiểm soát ở nguồn cốc trắng thực, không ở bộ đếm ước lượng “còn 10 bộ quà” tách rời.

Với một cấu hình cố định, lượng bộ có thể đáp ứng được chặn bởi thành phần khan hiếm: nếu một bộ cần hai cốc xanh và có 5 chiếc khả dụng thì cốc xanh chỉ cho phép tối đa 2 bộ. Nhưng với bộ có lựa chọn thay thế, không được tính sức chứa từng cấu hình rồi cộng lại, vì các cấu hình có thể dùng chung một túi trà cuối.

### 4.3. Bán lẻ và bán theo bộ cùng dùng một nguồn

Một cốc xanh vừa có thể được mua lẻ vừa là thành phần bộ. Hai đường bán cùng cạnh tranh lượng thực tế của `COC-XANH`. Không sao chép tồn cốc sang một nguồn “cốc cho combo” chỉ để màn hình combo hiện còn hàng, trừ khi doanh nghiệp thật sự có phân bổ riêng được kiểm đếm và quản lý.

Đối với nhiều kho, lưu phần lượng được giữ ở từng kho và quy tắc giao đủ bộ. Có thể cho phép chia thành phần qua hai kiện; cũng có thể yêu cầu lắp tại một kho trước khi giao. Cả hai đều cần quy tắc rõ, không được suy ra rằng tổng tồn toàn hệ thống đủ là mọi lời hứa về ngày giao đều thực hiện được.

```mermaid
flowchart TD
    A["Khách chọn cách bán và số lượng"] --> B{"Gói có tồn riêng hay bộ lắp từ hàng rời?"}
    B -->|"Gói đóng sẵn"| C["Xác định mã gói và phiên bản cấu thành"]
    B -->|"Bộ tự chọn"| D["Kiểm tra lựa chọn và định mức trên một bộ"]
    D --> E["Chốt cấu hình và lượng cần của từng SKU"]
    C --> F["Kiểm tra giá, ưu đãi và nguồn gói"]
    E --> G["Kiểm tra giá, ưu đãi và nguồn thành phần"]
    F --> H["Giữ đúng lượng gói, không giữ kép hàng rời"]
    G --> I["Giữ đủ các thành phần dùng chung nguồn"]
    H --> J{"Đủ nguồn theo chính sách chốt?"}
    I --> J
    J -->|"Không"| K["Xử lý phần giữ chưa hoàn tất và báo lựa chọn mới"]
    J -->|"Có"| L["Chấp nhận dòng bộ cùng cấu hình và bản tiền"]
    L --> M["Theo dõi thu tiền và thực hiện đúng phần lượng"]
    M --> N["Xét trả và hoàn theo cam kết đã chốt"]
```

Sơ đồ biểu diễn hai cách ánh xạ nguồn, không quy định mọi nền tảng phải thu tiền theo cùng thứ tự. Nếu doanh nghiệp có bước giữ tiền trước giữ hàng, cần thêm nhánh xử lý thất bại tương ứng; không để một chiều đã thành công che mất chiều còn thiếu.

## 5. Giá bán, ưu đãi và hậu mãi phải bám cấu hình đã chốt

### 5.1. Chọn một cách tính giá có thể giải thích

Có thể gặp ba cách bán:

| Cách tính | Ví dụ | Điều BA phải làm rõ |
|---|---|---|
| Giá cố định cho bộ | Hộp P có giá 300.000 đồng | Những lựa chọn nào đã bao gồm, lựa chọn nào có phụ thu |
| Tổng giá thành phần | Hai cốc và một trà cộng thành 340.000 đồng | Dùng giá nào và tại thời điểm nào cho từng lựa chọn |
| Giá nền và điều chỉnh | Giá bộ tiêu chuẩn, thêm tiền nếu chọn loại cao cấp | Điều kiện phụ thu, phạm vi giảm và cách phân bổ |

Tên “giảm giá bộ” không chỉ ra khoản giảm thuộc dòng cha hay các thành phần. Nếu một bộ đã có giá thấp hơn tổng bán lẻ, khoản chênh lệch này không được tự cộng thêm lần nữa như một mã giảm giá độc lập.

Bản chốt cần có giá của dòng, phụ thu, ưu đãi và phần phân bổ có liên quan. Không cộng tiền ở cả dòng cha lẫn các dòng thành phần trình bày chi tiết. Có thể hiển thị tổng tiền ở dòng bộ và thông tin cấu thành bên dưới, nhưng phải có quy tắc đâu là thành phần thực sự được cộng vào tổng.

### 5.2. Phân bổ tiền không tự tạo quyền trả một phần

Phân bổ giúp giải thích và kiểm soát tiền theo phần lượng. Nó **không có nghĩa** khách luôn được tháo hộp và trả từng món. Quyền được trả phải xét chính sách đã chốt và quyết định chấp nhận cụ thể.

Nếu cho trả thành phần trong bộ tự chọn, cần chốt:

- Đơn vị được trả là cả bộ, một thành phần hay một phần lượng của thành phần.
- Điều kiện chất lượng, phụ thuộc giữa các thành phần và bằng chứng đã giao.
- Có thu hồi ưu đãi của phần giữ lại không; nếu có thì công thức và điều kiện phải được công bố, không tự đoán.
- Phí giao, phí gói quà hoặc dịch vụ cá nhân hóa được xử lý thế nào.
- Phần lượng, số tiền đã hoàn và phần đang dành cho yêu cầu được chấp nhận nhưng chưa hoàn tất.

Cần một cách phân bổ làm tròn xác định. Ví dụ chia theo tỷ trọng, làm tròn tới đồng và phân phần dư theo quy tắc cố định để tổng phần phân bổ bằng đúng số giảm đã chốt. Không làm tròn độc lập từng phần rồi chấp nhận tổng vượt tiền thu. Ví dụ chính dưới đây dùng số chia hết để tập trung vào nhận diện mã bán.

### 5.3. Giữ lịch sử ngay cả khi định nghĩa bộ thay đổi

Cửa hàng có thể đổi bộ T từ trà 100 g sang trà 150 g cho đơn mua mới. Đơn đã chốt vẫn phải giữ cấu hình, giá, định mức và chính sách của phiên bản khách mua. Khi trả trà 100 g của đơn cũ, không dùng giá trà 150 g hiện tại để tính hoàn.

Không chỉ lưu một liên kết tới định nghĩa bộ có thể bị sửa. Cần giữ đủ dấu dữ liệu của cam kết đã chấp nhận và quan hệ tới lịch sử thay đổi. Dữ liệu hiện tại phục vụ bán mới; dữ liệu chốt đơn giải thích giao dịch cũ.

## 6. Ví dụ hoàn chỉnh: một hộp đóng sẵn và một bộ tự chọn trong cùng đơn

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc cung ứng các mã sau, số tiền bằng đồng Việt Nam. Giá nêu là giá dùng cho phép tính của bài; không cộng thêm thuế hay phí khác ngoài phí giao đã cho.

| Mã bán/định nghĩa | Cấu thành cam kết | Cách lấy nguồn | Giá trước ưu đãi |
|---|---|---|---:|
| `HOP-P-V1` | 1 cốc xanh + 2 túi trà 100 g, hộp đã niêm phong | 1 `PACK-P-01` | 300.000 |
| `BO-T-V2` | Khách chọn đúng 2 cốc xanh/trắng + 1 trà 100 g | SKU rời theo cấu hình | Tổng giá thành phần |

Giá bán lẻ dùng cho bộ tự chọn: cốc xanh 120.000/chiếc, cốc trắng 120.000/chiếc, trà 100 g 100.000/túi. Một cấu hình có một xanh + một trắng + một trà có giá 340.000 đồng.

Nguồn khả dụng đầu ca:

| Nguồn kiểm đếm | Khả dụng | Ghi chú |
|---|---:|---|
| `PACK-P-01` | 1 hộp | Thành phần bên trong đã tách khỏi hàng rời từ trước |
| `COC-XANH` rời | 2 chiếc | Dùng chung cho bán lẻ và bộ tự chọn |
| `COC-TRANG` rời | 1 chiếc | Chiếc trắng cuối |
| `TRA-100` rời | 3 túi | Không bao gồm hai túi đã nằm trong hộp P |

Chính sách của riêng ví dụ:

- Mua một hộp P và một bộ T; bộ T được chọn một cốc xanh, một trắng và một trà.
- Mã giảm toàn bộ tiền hàng 10%, áp dụng cả hai dòng; phí giao 30.000 không được giảm.
- Chỉ chấp nhận đơn khi giữ đủ cả hộp và các thành phần của bộ T; phần giữ phải được hoàn tác nếu không thể hoàn tất theo chính sách.
- Hộp P trả theo nguyên hộp đủ điều kiện, không mặc nhiên nhận trả một túi trà đã tháo. Phần phân bổ nội bộ của hộp nếu cần phân tích là cốc 120.000, mỗi trà 90.000 trước ưu đãi; đây là giả định chính sách, không suy từ giá bán lẻ.
- Bộ T được phép trả từng thành phần đủ điều kiện; không tính lại ưu đãi của phần giữ lại và không hoàn phí giao trong nhánh trả một trà.
- Khách đã trả trước toàn bộ. Yêu cầu gửi lại phải theo dõi giao dịch gốc, không tạo đơn/giữ/thu/hoàn thứ hai.

### 6.2. Bản chốt tiền theo dòng và thành phần

| Phạm vi | Trước giảm | Giảm 10% | Khách trả tiền hàng |
|---|---:|---:|---:|
| L1: 1 `HOP-P-V1` | 300.000 | 30.000 | 270.000 |
| L2: cốc xanh trong T | 120.000 | 12.000 | 108.000 |
| L2: cốc trắng trong T | 120.000 | 12.000 | 108.000 |
| L2: trà 100 g trong T | 100.000 | 10.000 | 90.000 |
| **Tổng tiền hàng** | **640.000** | **64.000** | **576.000** |
| Phí giao riêng | 30.000 | 0 | 30.000 |
| **Tổng phải trả** | | | **606.000** |

L2 là một dòng bộ có tổng 306.000 đồng tiền hàng. Ba dòng chi tiết trên chỉ giải thích phân bổ trong L2; không cộng thêm một lần 306.000 nữa vào đơn. Phần giảm L1 và L2 cộng thành 64.000 đúng bằng ưu đãi toàn đơn.

### 6.3. Bản chốt cấu hình và lượng giữ

| Dòng thương mại | Nội dung đã chấp nhận | Nguồn và lượng giữ | Khả dụng còn lại sau khi giữ cả đơn |
|---|---|---|---|
| L1 | Hộp P phiên bản 1, số lượng 1 | 1 hộp `PACK-P-01` | Hộp còn 0 |
| L2 | Bộ T phiên bản 2, một xanh + một trắng + một trà, số lượng bộ 1 | 1 xanh rời + 1 trắng rời + 1 trà rời | Xanh còn 1, trắng còn 0, trà còn 2 |

Không trừ thêm cốc xanh và hai trà của L1 từ hàng rời. Nếu trừ như vậy, kho rời sẽ mất hàng dù những món trong hộp đã được chuyển nguồn từ trước. Không giữ một “bộ T” ảo rồi quên giữ cốc trắng cuối.

### 6.4. Nhật ký đầu-cuối và sản phẩm bàn giao

| Mốc | Sự kiện và kết quả cần có | Bằng chứng để kiểm tra |
|---|---|---|
| E1 | Khách chọn hai cách bán và cấu hình T | Mã P/T, phiên bản, lựa chọn và lượng bộ rõ ràng |
| E2 | Hệ thống tính và khách xác nhận tổng 606.000 | Giá và phân bổ đúng bảng 6.2, phí giao riêng |
| E3 | Yêu cầu R-501 giữ đủ các nguồn | Một hộp, một xanh, một trắng, một trà; không giữ kép |
| E4 | Chấp nhận O-501 gồm L1 và L2 | Các dòng nối đúng yêu cầu và cấu hình đã chấp nhận |
| E5 | Xác nhận đã thu 606.000 | Kết quả thu cuối hợp lệ, gắn với O-501 |
| E6 | Kho giao hộp P và đủ ba thành phần của T | Lượng giao nối đúng dòng và thành phần, không chỉ ghi “hai kiện” |
| E7 | Khách yêu cầu trả trà của L2, cửa hàng chấp nhận | Đúng trà của T, lượng 1; không phải trà nằm trong hộp P |
| E8 | Duyệt hoàn 90.000, gửi một yêu cầu hoàn | Phần thực trả 90.000, không theo giá trà hiện tại hoặc 1/3 tổng đơn |
| E9 | Xác nhận hoàn thành 90.000 | Tổng thu ròng 516.000; R-501 và khoản hoàn không có tác động lặp |

Kết quả cuối của nhánh này:

- Hộp P giữ nguyên nghĩa vụ và kết quả đã giao; không có yêu cầu trả hộp trong nhánh chính.
- L2 đã trả một trà, khách giữ hai cốc với tiền hàng 216.000 đồng.
- Thực chi còn lại **516.000 = 270.000 hộp P + 216.000 hai cốc + 30.000 phí giao**.
- Hàng trả được kiểm nhận theo tình trạng. Hoàn tiền không tự cộng ngay một túi trà vào tồn sẵn bán.

Sản phẩm BA bàn giao không chỉ là phép tính: gồm bảng mã/cấu thành/nguồn, định nghĩa cấu hình, bản phân bổ tiền, nhật ký trạng thái và điều kiện trả. Từ đó đội kiểm thử có thể quan sát được sai ở đâu nếu đơn báo đã giữ nhưng cốc trắng vẫn được hứa cho người khác.

### 6.5. Vì sao chọn những quyết định này?

1. **Tách hộp đã đóng khỏi hàng rời:** tránh dùng cùng vật phẩm cho hai nguồn khả dụng hoặc trừ thêm lần nữa khi bán hộp.
2. **Giữ cấu hình T theo thành phần:** lượng “một bộ” được kiểm chứng bằng ba nhu cầu thật, đặc biệt cốc trắng cuối.
3. **Phân bổ tiền tới phần có thể trả:** số hoàn 90.000 có căn cứ, nhưng không mở quyền trả từng món trong hộp P ngoài chính sách.
4. **Giữ phiên bản của P và T:** việc đổi cấu thành ngày mai không làm thay nội dung đơn O-501 hoặc căn cứ hoàn hôm nay.
5. **Tách lượng đã trả, tiền đang hoàn và tiền hoàn xong:** yêu cầu mới phải trừ phần lượng đã dành cho hồ sơ đang xử lý, không đợi tiền về khách mới kiểm soát trùng.

### 6.6. Các nhánh ngoại lệ độc lập

**Cốc trắng bị giữ trước bởi khách khác.** R-501 chưa có đủ cấu hình T. Theo chính sách chốt đủ đơn, không báo O-501 thành công bằng cách thay trắng bằng xanh. Phần hộp hoặc thành phần đã giữ phải được xử lý hoàn tác; khách có thể xác nhận một cấu hình mới, với giá và khả năng đáp ứng mới.

**Cùng R-501 gửi lại sau khi mất phản hồi.** Trả kết quả/tiến độ giao dịch ban đầu. Cùng mã nhưng đổi T thành hai cốc xanh là nội dung khác, phải phát hiện xung đột; không sửa âm thầm cấu hình gốc.

**Bộ T thay trà 100 g bằng trà 150 g cho bán mới.** O-501 vẫn giữ T phiên bản 2 và trà 100 g. Không tự sửa lịch sử giao; ca trả vẫn xét 90.000 đã phân bổ cho trà cũ.

**Khách trả nguyên hộp P thay vì trà của T.** Đây là nhánh độc lập: giả định hộp P đủ điều kiện trả nguyên hộp và không có lần hoàn trước, số hoàn tiền hàng là 270.000; thực chi còn 336.000 = 306.000 bộ T + 30.000 phí giao. Không cộng kết quả này với nhánh đã trả trà, trừ khi một tình huống mới thực sự có cả hai yêu cầu và đã đối soát lượng/tiền.

## 7. Tiêu chí nghiệm thu trọng yếu

### AC1 — Không dùng tên bộ thay cho lựa chọn đã chấp nhận

**Given** khách chọn T gồm một cốc xanh, một trắng và một trà, **When** đơn được chấp nhận, **Then** dòng giữ đúng mã thành phần, lượng trên một bộ và phiên bản; đổi tên hiển thị sau đó không biến cấu hình thành hai cốc xanh.

### AC2 — Không trừ hai lần khi hộp đã có nguồn riêng

**Given** hộp P đã được đóng và có 1 hộp khả dụng, hàng rời được kiểm đếm riêng, **When** bán một P, **Then** giữ đúng một hộp, không đồng thời giữ thêm cấu thành từ hàng rời.

### AC3 — Hai cách bán cùng cạnh tranh cốc trắng cuối

**Given** cốc trắng rời chỉ còn một chiếc, một khách mua lẻ và một khách chọn bộ cần chiếc đó, **When** hai yêu cầu cạnh tranh, **Then** tổng giữ hợp lệ không vượt một chiếc. Yêu cầu không giữ được phải nhận kết quả thiếu tương ứng, không báo thành công chỉ vì định nghĩa bộ còn hoạt động.

### AC4 — Không nhận bộ thiếu phần bắt buộc

**Given** T cần đủ hai cốc và một trà, **When** khách chỉ chọn một cốc và một trà, **Then** hệ thống yêu cầu hoàn thiện lựa chọn hoặc từ chối theo quy tắc, không tự tạo một bộ khác chưa được xác nhận.

### AC5 — Tổng tiền không cộng kép dòng cha và chi tiết

**Given** bản chốt O-501, **When** tính tổng, **Then** tiền hàng là 576.000 và tổng thu dự kiến 606.000; 306.000 của T không được cộng thêm bên cạnh ba phần 108.000, 108.000, 90.000.

### AC6 — Trả đúng một thành phần, đúng lượng còn quyền xử lý

**Given** T đã giao đủ và trà của L2 được chấp nhận trả, **When** hoàn theo nhánh chính, **Then** hoàn 90.000 tiền hàng, giữ nguyên hộp P và hai cốc T, không hoàn phí giao. Yêu cầu thứ hai cho đúng túi trà đã dành cho hồ sơ đang xử lý không tạo thêm một quyền hoàn.

### AC7 — Gửi lại không nhân đơn, lượng giữ hoặc tiền

**Given** R-501 cùng nội dung đã được tiếp nhận, **When** gửi lại do mất kết nối, **Then** theo dõi cùng giao dịch gốc. Thông báo thu/hoàn lặp không cộng thêm vào số đã thu/đã hoàn. Nếu kết quả chưa rõ, giữ trạng thái xác minh thay vì tự tạo giao dịch tiền mới.

### AC8 — Định nghĩa mới không sửa đơn cũ

**Given** T phiên bản 2 trên O-501 đã chốt, **When** cửa hàng sửa lựa chọn T cho bán mới, **Then** trang chi tiết đơn và hậu mãi vẫn truy ra đúng thành phần, đơn vị và giá đã chấp nhận. Quyền truy cập dữ liệu vẫn theo người có thẩm quyền, không công khai lịch sử chỉ vì sản phẩm đã dừng bán.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
|---|---|---|
| Mọi thứ có chữ “bộ” dùng chung một SKU tồn | Không biết giữ hộp hay hàng rời, báo đủ dù thiếu thành phần | Xác định cách hình thành và nguồn kiểm đếm của từng cách bán |
| Sinh mã kho cho mọi tổ hợp chọn và mọi lời chúc | Nổ số mã, nhiều cấu hình ảo chưa từng có tồn riêng | Dùng định nghĩa bộ, cấu hình dòng và mã thành phần theo ý nghĩa thực |
| Lưu mỗi tên “bộ tiêu chuẩn” trên đơn | Sửa định nghĩa làm mất nội dung đã mua | Giữ phiên bản, cấu thành và dấu dữ liệu chốt |
| Cộng khả dụng của hai cấu hình dùng cùng trà cuối | Hứa bán vượt nguồn chung | Kiểm soát cùng nguồn thành phần và lượng giữ thực |
| Bán hộp rồi lại trừ hàng rời lần nữa | Giảm tồn sai, chặn đơn hợp lệ | Quy định thời điểm chuyển nguồn lúc đóng hộp và chỉ trừ đúng nguồn khi bán |
| Trả một thành phần thì hoàn tỷ lệ tùy ý của tổng đơn | Trộn phí giao, ưu đãi và dòng khác | Dùng phân bổ phần lượng và chính sách đã chốt |
| Hoàn tiền là cộng ngay thành phần vào sẵn bán | Hàng mở, lỗi hoặc thiếu vẫn được hứa bán | Tách hoàn tiền, nhận trả, kiểm nhận và khả năng tái bán |
| Tự thay mã thành phần khi bộ thiếu hàng | Giao sai lựa chọn dù tổng giá giống nhau | Xin khách xác nhận cấu hình thay thế theo luồng đã thiết kế |

## Bài thực hành

### Bài 1 — Chọn mã và nguồn đúng cho hai cách bán

Cửa hàng có túi quà Q đóng sẵn gồm hai bút và một sổ; còn 4 túi Q đã đóng. Ngoài ra, kho rời có 5 bút và 2 sổ, các con số này không gồm thành phần bên trong Q. Bộ tự chọn R cho chọn đúng hai bút cùng hoặc khác màu trong các màu hợp lệ và một sổ, lấy từ nguồn rời. Giả định cả năm bút đang có đều là lựa chọn hợp lệ và không có ràng buộc kho khác.

Hãy xác định các lớp mã cần phân biệt, nguồn giữ khi mua một Q và một R, lượng nguồn còn lại. Giải thích vì sao không thể chỉ nói cửa hàng còn “6 bộ” bằng cách cộng 4 túi đóng sẵn và số R có thể tạo mà quên phân biệt cách bán.

### Bài 2 — Tính hoàn trong một bộ có giá và ưu đãi riêng

Một bộ tự chọn đã chốt có hai ly giống nhau, giá dùng để phân bổ 150.000/ly và một trà giá phân bổ 200.000. Giá bộ trước mã là 500.000; mã giảm 10% toàn bộ tiền hàng, phí giao 25.000 không giảm. Khách trả trước đủ. Chính sách cho trả riêng từng thành phần, không thu hồi ưu đãi phần giữ lại, không hoàn phí giao; cả bộ đã giao. Cửa hàng chấp nhận trả đúng một ly và đã gửi yêu cầu hoàn, nhưng chưa có kết quả cuối.

Hãy tính tổng đã thu, tiền hoàn được duyệt, tiền thu ròng ở thời điểm chưa hoàn thành và sau khi hoàn thành. Xác định cách xử lý nếu khách gửi thêm yêu cầu khác mã nhưng cũng nhằm đúng chiếc ly đang được xử lý trả; không giả định rằng khác mã luôn là phần hàng khác.

### Bài 3 — Đặc tả chiếc cuối khi hai cấu hình dùng chung nguồn

Bộ S cần một cốc và một túi trà. Khách A chọn cốc xanh, khách B chọn cốc trắng. Còn 1 xanh, 1 trắng nhưng chỉ còn 1 túi trà rời. Không có nguồn dự phòng. Hai khách gửi hai yêu cầu độc lập cùng lúc; chỉ khởi tạo thu tiền sau khi giữ đủ cấu hình. Khách A gửi lại cùng yêu cầu sau khi mất phản hồi. Một yêu cầu giữ thành công rồi thu tiền chưa rõ kết quả.

Viết ba bất biến về lượng giữ, số kết quả bộ thành công và tác động tiền khi gửi lại. Nêu cách phản hồi cho yêu cầu chưa đủ trà và cách theo dõi yêu cầu có kết quả tiền chưa rõ. Không mặc định A thắng vì được nêu trước trong đề.

### Bài 4 — Bàn giao hai cách bán khi cấu thành đổi và một phần đang được hoàn

Cửa hàng bán túi Q đã đóng sẵn gồm ba bút và một sổ A5, giá một túi 180.000 đồng. Q có đúng một túi khả dụng; thành phần trong túi đã tách khỏi hàng rời. Bộ tự chọn R phiên bản 1 yêu cầu đúng hai bút và một sổ A5; bút xanh và đen đều giá 40.000/chiếc, sổ A5 giá 80.000/quyển. Nguồn rời có hai bút xanh, một bút đen và hai sổ A5. Không có giới hạn kho khác.

Khách mua một Q và một R với cấu hình một bút xanh, một bút đen, một sổ A5. Giảm 10% cho toàn bộ tiền hàng của cả hai dòng; phí giao 24.000 không giảm. Hệ thống chỉ chấp nhận khi giữ đủ toàn đơn; khách đã trả đủ và nhận đủ hàng. Theo chính sách đã chốt, Q chỉ nhận trả nguyên túi đủ điều kiện; R cho trả riêng thành phần đủ điều kiện, không tính lại ưu đãi của phần giữ và không hoàn phí giao.

Sau giao hàng, cửa hàng sửa R cho bán mới thành phiên bản 2 dùng sổ A6. Khách được chấp nhận trả bút đen của R phiên bản 1; yêu cầu hoàn đã gửi nhưng chưa có kết quả cuối, chưa có khoản hoàn nào thành công. Một yêu cầu khác mã lại đòi hoàn đúng bút đen đó, đồng thời khách đề nghị trả riêng sổ bên trong Q. Không có quyết định ngoại lệ cho Q.

Hãy bàn giao: (a) bảng mã bán, cấu hình và nguồn giữ của hai dòng, kèm lượng khả dụng ngay sau lần giữ ban đầu; (b) bản tiền từng dòng/thành phần, tiền thu ròng và nghĩa vụ hoàn ở thời điểm hiện tại, rồi số tiền sau khi khoản hoàn bút đen thành công; (c) kết quả xử lý hai đề nghị mới; (d) ba tiêu chí Given–When–Then bảo vệ nguồn, phiên bản và phần lượng hậu mãi. Không lấy việc thay định nghĩa R làm bằng chứng rằng Q đã được tháo gói hoặc đơn cũ đã nhận sổ A6.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.** Cần phân biệt cách bán Q với R, SKU túi đóng sẵn, SKU bút/sổ rời và cấu hình cụ thể của R. Mua một Q giữ một túi, không trừ thêm hai bút và một sổ rời; mua một R giữ hai bút và một sổ rời theo lựa chọn. Sau giữ cả hai: túi Q còn **3**, bút rời còn **3**, sổ rời còn **1**. Từ nguồn rời ban đầu có thể tạo tối đa 2 R theo lượng tổng giả định, nhưng đó không phải 2 đơn vị Q tương đương. Khách chọn R có quyền chọn bút theo quy tắc; Q có cấu thành đã đóng. Tổng cộng để báo cáo nhu cầu có thể có ý nghĩa riêng, nhưng không dùng “6 bộ” làm lượng bán được của từng chào bán hoặc thay thế cam kết giữa Q/R.

**Bài 2.** Tiền hàng sau mã là **450.000**, cộng phí giao thành **475.000 đồng đã thu**. Mỗi ly thực trả **135.000**, trà thực trả **180.000**. Khoản hoàn được duyệt cho một ly là **135.000**. Khi chưa xác nhận hoàn thành và chưa có lần hoàn khác, tiền thu ròng theo giao dịch thành công vẫn là **475.000**, đồng thời có nghĩa vụ hoàn đang xử lý 135.000; không báo đã hoàn. Sau hoàn thành, thu ròng là **340.000 = 135.000 ly còn giữ + 180.000 trà + 25.000 phí giao**. Hồ sơ khác mã nhưng cùng chiếc ly phải được nhận diện chồng phần lượng; không cấp thêm khoản hoàn cho đơn vị đã được dành cho hồ sơ trước. Nếu khách thật sự trả chiếc ly còn lại, phải chứng minh đó là phần lượng khác còn đủ điều kiện.

**Bài 3.** Tổng lượng trà giữ hợp lệ không vượt **1**; số bộ được chấp nhận thành công không vượt **1** tại thời điểm hai yêu cầu cùng cạnh tranh nguồn đó; lần gửi lại không tạo thêm đơn, giữ hoặc khoản thu độc lập. Có thể A thắng hoặc B thắng, nhưng không có nhánh cả hai cùng giữ đủ. Yêu cầu thua nhận kết quả thiếu trà của cấu hình, không bị tự đổi thành bộ chỉ có cốc. Nếu đã giữ riêng một cốc trong lúc thử nhưng không hoàn tất bộ, cần xử lý giải phóng đúng phần chưa được cam kết. Yêu cầu có tiền chưa rõ tiếp tục xác minh theo giao dịch gốc, không lấy việc rời trang làm bằng chứng thu thất bại hoặc tạo một khoản thu mới. Nếu cùng mã gửi lại nhưng nội dung chọn khác, xử lý xung đột thay vì âm thầm đổi cấu hình cũ.

**Bài 4.** Bảng nguồn phải tách dòng túi đã đóng khỏi dòng lắp từ hàng rời:

| Phạm vi | Mã/cấu hình đã chấp nhận | Nguồn giữ ban đầu | Khả dụng ngay sau giữ cả đơn |
|---|---|---|---|
| Dòng Q | Một túi Q gồm ba bút và một sổ A5 | Một túi Q đã đóng | Q còn 0 túi; không trừ thêm thành phần rời cho Q |
| Dòng R | R phiên bản 1: một bút xanh + một bút đen + một sổ A5 | Một xanh rời + một đen rời + một A5 rời | Xanh còn 1, đen còn 0, A5 còn 1 |

Các số khả dụng trên là ảnh chụp **ngay sau giữ ban đầu**, không phải số tồn sau giao/nhận trả. Bút đã gửi trả cũng chưa được tự cộng vào nguồn sẵn bán nếu thiếu kết quả kiểm nhận.

Tiền Q trước giảm 180.000, giảm 18.000, thực trả **162.000 đồng**. R trước giảm `40.000 + 40.000 + 80.000 = 160.000`, giảm 16.000, thực trả **144.000**, gồm bút xanh 36.000, bút đen 36.000 và sổ A5 72.000. Tổng thu là **330.000 = 162.000 + 144.000 + 24.000**; không cộng lại các phần của R bên cạnh 144.000.

| Thời điểm | Tổng thu thành công | Hoàn thành công | Hoàn đang xử lý | Thu ròng theo giao dịch thành công |
|---|---:|---:|---:|---:|
| Hiện tại theo đề | 330.000 | 0 | 36.000 cho đúng bút đen của R | 330.000 |
| Sau khi khoản hoàn đó thành công | 330.000 | 36.000 | 0 cho khoản đó | 294.000 |

Sau hoàn thành, **294.000 = 162.000 của Q + 108.000 của R còn giữ + 24.000 phí giao**. Phần R còn giữ là bút xanh 36.000 và sổ A5 72.000, không phải sổ A6 của phiên bản bán mới. Yêu cầu khác mã nhưng cùng bút đen phải được nối/đánh dấu chồng phần lượng và không khởi tạo một nghĩa vụ hoàn thứ hai. Yêu cầu trả riêng sổ trong Q chưa đủ điều kiện theo chính sách đã chốt; phân bổ nội bộ hoặc việc R cho trả từng phần không tự cấp quyền đó cho Q. Có thể giải thích lựa chọn trả nguyên Q theo chính sách, nhưng đề chưa có yêu cầu nguyên túi được chấp nhận nên không tự cộng thêm một khoản hoàn.

Ba tiêu chí nghiệm thu mẫu:

1. **Given** Q có nguồn túi đã đóng và thành phần đã tách khỏi hàng rời, **When** giữ một Q cùng một R, **Then** nguồn Q giảm một túi và nguồn rời chỉ giữ một xanh, một đen, một A5 cho R; không giữ thêm ba bút và một sổ cho Q.
2. **Given** R phiên bản 1 đã được chấp nhận và giao A5, **When** định nghĩa bán mới chuyển sang A6, **Then** hồ sơ đơn, phần lượng trả và căn cứ tiền vẫn theo R phiên bản 1; thay đổi này không tạo tháo gói Q hoặc thay hàng lịch sử.
3. **Given** bút đen của R đã dành cho hồ sơ trả và khoản hoàn 36.000 đang xử lý, **When** nhận yêu cầu khác mã cho đúng bút đó hoặc nhận lại thông báo hoàn, **Then** không dành lại phần lượng và không hoàn thêm; chỉ khi có bằng chứng hoàn thành mới ghi tổng hoàn 36.000 và thu ròng 294.000.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã định nghĩa bộ có thể cần thiết dù không có tồn vật lý mang chính mã đó?
2. Hai cấu hình đều còn mua được riêng lẻ có đủ căn cứ để cộng số lượng khả dụng của chúng thành tổng số bộ không? Khi nào phép cộng đó sai?
3. Vì sao có bảng phân bổ tiền tới từng thành phần không đồng nghĩa khách được quyền trả lẻ mọi thành phần?
4. Khi khách mua ba bộ, mỗi bộ cần hai cốc, vì sao không được lấy số lượng dòng bằng 3 để giữ ba cốc?
5. Nếu hộp đã đóng ngừng bán, vì sao không thể lập tức tăng hàng rời theo cấu thành của hộp?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Mã định nghĩa nhận diện cách bán và hợp đồng lựa chọn.** Nó nối quy tắc, phiên bản và cấu hình khách đã chấp nhận, còn phần lượng cần giữ có thể thuộc các SKU thành phần. Tạo thêm một tồn bộ ảo không làm các thành phần tự có hàng.
2. **Không đủ.** Nếu hai cấu hình cùng dùng một thành phần, chẳng hạn túi trà cuối, sức chứa tính riêng đang tái sử dụng cùng một đơn vị nguồn. Phải kiểm tra nhu cầu chung hoặc phân bổ thực tế; chỉ cộng khi các nguồn và điều kiện thực sự độc lập, không bị đếm trùng.
3. **Phân bổ trả lời câu hỏi về tiền, chính sách trả trả lời câu hỏi về quyền.** Gói niêm phong có thể chỉ nhận trả nguyên gói dù có phân bổ nội bộ; bộ khác có thể cho trả từng món. Cần đối chiếu cam kết và quyết định đủ điều kiện trước khi dùng số phân bổ để tính hoàn.
4. **Đơn vị bán khác đơn vị thành phần.** Ba bộ nhân hai cốc tạo nhu cầu sáu cốc, rồi còn phải chia theo đúng lựa chọn màu/cấu hình. Giữ ba cốc sẽ làm đơn được chấp nhận dù thiếu một nửa nghĩa vụ giao.
5. **Ngừng bán là thay đổi khả năng nhận giao dịch mới, không phải bằng chứng tháo gói.** Phải kiểm tra hộp có đang thuộc giữ/cam kết nào không, thực hiện tháo và kiểm nhận đúng phần lượng trước khi cập nhật nguồn rời; nếu không, cùng vật phẩm có thể vừa nằm trong hộp vừa được hứa bán lẻ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi cách bán xác định được cấu thành cố định hay do khách chọn và đã có nguồn tồn riêng hay chưa.
- [ ] Phân biệt mã định nghĩa/mã bán, SKU kiểm đếm và mã dòng đơn; không dùng tên hiển thị thay định danh.
- [ ] Quy tắc lựa chọn nêu đủ thành phần hợp lệ, định mức trên một bộ và tổng nhu cầu khi mua nhiều bộ.
- [ ] Hai cấu hình tương đương có quy tắc chuẩn hóa, nhưng không gộp mất cá nhân hóa hoặc điều kiện giao khác nhau.
- [ ] Bán hộp có nguồn riêng không giữ kép thành phần rời; tháo gói có kiểm soát nguồn và phần lượng.
- [ ] Bán lẻ và bộ tự chọn dùng chung thành phần không thể cùng giữ vượt chiếc cuối.
- [ ] Chính sách kho, chia kiện hoặc lắp đủ tại một kho được nêu rõ trước khi nhận cam kết giao.
- [ ] Tổng dòng bộ, chi tiết thành phần, ưu đãi và phí đối soát được; không cộng cha và con hai lần.
- [ ] Quyền trả nguyên bộ/từng món được xác định riêng với phân bổ tiền, dùng đúng phiên bản đã chốt.
- [ ] Lượng và tiền đã dành cho hồ sơ hậu mãi đang xử lý được tính khi xét yêu cầu tiếp theo; thông báo lặp không hoàn thêm.
- [ ] Gửi lại cùng yêu cầu/cùng nội dung theo giao dịch gốc; thay nội dung cấu hình bị phát hiện xung đột và kết quả tiền chưa rõ được giữ để xác minh.

## 8. Ghi nhớ khi bàn giao yêu cầu

Một mã bán tốt phải giúp các bên trả lời nhất quán: khách đã chọn cách bán nào, cấu thành nào đã được chấp nhận, lượng nào cần giữ và phần tiền nào thuộc quyền hậu mãi của giao dịch. Hộp đã đóng có thể có tồn riêng; bộ tự chọn thường cần đi tới mã thành phần. Không chọn mô hình chỉ theo tên “combo” hay theo số dòng có trên giao diện.

Luôn kiểm thử từ giỏ và dòng đơn qua giữ hàng, thu tiền, thực hiện, trả và hoàn. Đặc biệt xem lại nguồn dùng chung, cấu hình đổi phiên bản, yêu cầu gửi lại và phần hoàn đang xử lý. Nếu một thiết kế tính được tổng tiền nhưng không xác định được đang giữ chiếc cốc nào hoặc đang hoàn cho túi trà nào, định danh mã bán và cấu thành của nó vẫn chưa đủ để bảo vệ cam kết với khách.

## Tài liệu tham khảo

1. [Shopify Help Center — Eligibility and considerations for using product bundles](https://help.shopify.com/en/manual/products/bundles/eligibility-and-considerations). Tra cứu cách phân biệt fixed, multipack, mix-and-match và tính khả dụng dựa trên thành phần. Đây là cách triển khai cụ thể của Shopify, không đồng nhất mọi fixed bundle với hộp vật lý đã có tồn riêng trong bài.
2. [Shopify Developers — About product bundles](https://shopify.dev/docs/apps/build/product-merchandising/bundles). Đối chiếu quan hệ giữa bộ, sản phẩm/biến thể và các thành phần trên giỏ hoặc đơn; dùng để kiểm tra việc nhóm hiển thị không làm mất nghĩa vụ ở cấp thành phần.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn phần, hoàn một phần, phí giao và lựa chọn nhập lại tồn. Dùng để tách tác động tiền khỏi hàng trả và kiểm nhận; chính sách giả định từng bộ trong bài vẫn là căn cứ riêng của các phép tính.
