# Xác định tổ hợp màu, cỡ và thuộc tính tạo thành một biến thể

> Trọng tâm là xác định khách đang chọn đúng một mặt hàng nào từ các thuộc tính của sản phẩm, chứ không phải sinh mọi tổ hợp có thể viết ra. Nguyên tắc cốt lõi: chỉ tổ hợp được doanh nghiệp công nhận là mặt hàng bán được mới tạo thành biến thể; biến thể hợp lệ, còn hàng, đủ điều kiện ưu đãi và được giữ chỗ là những kết quả khác nhau.

## Mục tiêu học tập

- Phân biệt thuộc tính tạo biến thể với thuộc tính mô tả chung, tùy chọn dịch vụ và điều kiện chào bán.
- Lập ma trận màu, cỡ và các trục lựa chọn để loại bỏ tổ hợp không tồn tại, không nhân bản một biến thể bằng tên gọi khác.
- Nối lựa chọn của khách với đúng biến thể, nguồn tồn và căn cứ tính tiền trên từng dòng giỏ hoặc dòng đơn.
- Mô tả tác động khi khách đổi lựa chọn, hai khách tranh biến thể cuối hoặc một yêu cầu đặt hàng được gửi lại.
- Tính tiền hoàn một phần theo biến thể và điều kiện đã chốt, không theo tên sản phẩm hoặc cấu hình danh mục hiện tại.

## 1. Biến thể trả lời câu hỏi nào trong giao dịch?

Một trang sản phẩm có thể giới thiệu “Áo thun Mây”, nhưng khách không mua một khái niệm áo chung chung. Họ chọn một chiếc có màu và cỡ cụ thể. Cửa hàng phải biết mặt hàng nào cần giữ, kho nào có thể giao, giá nào đã được khách chấp nhận và loại hàng nào được kiểm tra khi khách trả lại.

Trong bài này, **biến thể** là một cấu hình mặt hàng được nhận diện ổn định trong phạm vi sản phẩm, hình thành bởi một tổ hợp giá trị thuộc tính đã được công nhận. Ví dụ `Áo thun Mây / trắng / M` và `Áo thun Mây / đen / M` là hai biến thể. Hai chiếc cùng trắng và M có thể là hai đơn vị của cùng biến thể, không phải hai biến thể mới vì được để ở hai kho.

| Lớp thông tin | Câu hỏi nghiệp vụ | Ví dụ | Không được suy ra chỉ từ lớp này |
|---|---|---|---|
| Sản phẩm | Các mặt hàng đang được giới thiệu dưới họ sản phẩm nào? | Áo thun Mây | Kho đang có đủ mọi màu/cỡ |
| Biến thể | Cấu hình mặt hàng cụ thể khách lựa chọn là gì? | Trắng, M | Hiện còn hàng hoặc giá không thay đổi |
| Mã hàng nội bộ | Cửa hàng dùng mã nào để vận hành mặt hàng? | `MAY-TR-M` | Mã giống nhau giữa hai nhà bán chắc chắn có cùng nghĩa |
| Chào bán | Ai bán cấu hình đó, theo giá và điều kiện nào? | Cửa hàng Mộc bán biến thể trắng M | Mọi chào bán cùng biến thể có cùng ưu đãi và hậu mãi |
| Nguồn đáp ứng | Nơi nào có thể cấp lượng hàng được hứa? | Kho Hà Nội, kho Đà Nẵng | Đổi kho được phép đổi màu/cỡ |
| Dòng giao dịch | Khách mua bao nhiêu, theo điều kiện nào đã chấp nhận? | 2 chiếc trắng M, tổng tiền hàng 432.000 đồng | Đổi tên biến thể trong danh mục được phép sửa cam kết cũ |

Đừng chọn mã chỉ vì nó ngắn hoặc dễ ghép. Bắt đầu bằng các ranh giới mà doanh nghiệp cần giữ: khách có nhận ra hai cấu hình là hai lựa chọn khác nhau không; chúng có thể thay thế cho nhau khi giao không; có cần quản lý khả năng cung cấp hoặc quyền lợi riêng không. Sau đó mới xác định cách định danh.

**Giá khác nhau không phải điều kiện bắt buộc để có hai biến thể.** Trắng M và trắng L có thể cùng giá nhưng không thể dùng lẫn khi giao. Ngược lại, hai khách mua cùng trắng M với hai giá theo hợp đồng không tự tạo thành hai biến thể vật lý. Đó có thể là hai căn cứ giá cho cùng một cấu hình.

## 2. Chọn đúng thuộc tính tham gia nhận diện

### 2.1. Phân loại thuộc tính theo tác động, không theo vị trí trên màn hình

Một trường được đặt trong hộp chọn không có nghĩa nó luôn tạo biến thể. “Gói quà” có thể là một dịch vụ của dòng, “Giao nhanh” là lựa chọn đáp ứng, còn “Màu áo” là lựa chọn mặt hàng. Cần làm rõ ý nghĩa trước khi quyết định lưu thành trục biến thể.

| Thông tin | Phân loại trong mô hình giả định | Quyết định cần chốt |
|---|---|---|
| Màu trắng hoặc đen | Trục biến thể | Mỗi giá trị đại diện màu vật lý nào, có được thay thế không? |
| Cỡ S, M, L | Trục biến thể | Mã cỡ thuộc hệ cỡ nào; M của sản phẩm này có nghĩa gì? |
| Chất liệu cotton, giống nhau ở tất cả mặt hàng | Thuộc tính chung của sản phẩm | Có thật sự có lựa chọn chất liệu khác để bán trong cùng họ không? |
| Chiều dài tay của từng cỡ | Thuộc tính mô tả của biến thể | Là số đo suy từ cỡ hay một lựa chọn độc lập? |
| Kho xuất hàng | Nguồn đáp ứng | Có yêu cầu đặc biệt khiến nguồn hàng không được thay thế không? |
| Nhà bán | Phạm vi chào bán | Là nhiều bên bán cùng cấu hình hay các mặt hàng chưa được ghép đúng? |
| Gói quà | Dịch vụ bổ sung của dòng trong ví dụ | Có thu phí, có hoàn và có cần theo dõi thực hiện riêng không? |
| Nội dung in tên theo yêu cầu | Dữ liệu cá nhân hóa trong mô hình đặt làm | Có tạo mặt hàng tồn sẵn riêng hay là yêu cầu sản xuất theo dòng? |
| Hộp hai chiếc | Quy cách bán hoặc mặt hàng bán khác tùy thiết kế | Giữ hai chiếc từ nguồn chung hay một hộp đóng sẵn có tồn riêng? |

Nội dung in tên có thể không tạo một biến thể tồn kho, nhưng vẫn làm hai dòng giỏ khác nhau. Hai áo trắng M, một áo in “An” và một áo in “Bình”, không được gộp thành lượng 2 rồi mất nội dung in. **Định danh biến thể không thay thế định danh đầy đủ của dòng mua.**

Tương tự, nếu cửa hàng bán áo đã thêu sẵn nhiều họa tiết và quản lý tồn từng mẫu, họa tiết có thể là một trục biến thể. Nếu chỉ thêu sau đặt theo nội dung khách nhập, phải mô tả quy trình đặt làm và căn cứ dòng. Không áp một kết luận cho mọi loại hàng chỉ vì đều có chữ “thêu”.

### 2.2. Đặt câu hỏi kiểm chứng trước khi thêm một trục

1. Giá trị này mô tả mặt hàng khách nhận hay điều kiện thực hiện giao dịch?
2. Khách có phải chọn nó để xác định mặt hàng cụ thể không, hay hệ thống có thể suy ra từ lựa chọn khác?
3. Có được giao một giá trị khác khi không còn hàng không? Nếu không, phải giữ được sự khác biệt trong cam kết.
4. Có nguồn tồn hoặc năng lực cung ứng cần theo dõi riêng không?
5. Thuộc tính có làm thay đổi quy cách, điều kiện ưu đãi hoặc cách xác nhận hàng trả không?
6. Có giá trị chỉ được phép đi cùng một số giá trị của trục khác không?

Ví dụ, “dung tích 500 ml” không nên trở thành lựa chọn độc lập thứ hai nếu mã “Bình 500” đã xác định duy nhất dung tích. Nếu muốn khách chọn 350 ml hoặc 500 ml trong cùng họ, có thể dùng dung tích làm trục. Phải tránh hai trục khác tên nhưng cùng diễn đạt một quyết định, làm sinh tổ hợp mâu thuẫn như “Bình 500 / 350 ml”.

Các câu hỏi này là căn cứ làm rõ mô hình, không phải một công thức tự động. Sản phẩm may đo có thể dùng số đo liên tục và yêu cầu sản xuất, không cần sinh trước một biến thể cho mọi số đo khách có thể nhập.

## 3. Từ tập giá trị đến tập tổ hợp hợp lệ

### 3.1. Tích tổ hợp là danh sách ứng viên, chưa phải danh mục bán

Giả sử sản phẩm có hai màu và ba cỡ:

- Màu: trắng, đen.
- Cỡ: S, M, L.

Nếu kết hợp tự do, có `2 × 3 = 6` tổ hợp ứng viên. Tuy nhiên nhà cung cấp không sản xuất đen S. Tập biến thể hợp lệ chỉ có **5**, không phải 6. Việc có hộp chọn màu và hộp chọn cỡ không cấp quyền tự tạo mặt hàng còn thiếu.

| Màu | Cỡ S | Cỡ M | Cỡ L |
|---|---|---|---|
| Trắng | Có biến thể | Có biến thể | Có biến thể |
| Đen | Không tồn tại tổ hợp | Có biến thể | Có biến thể |

Số lượng tổ hợp ứng viên có thể dùng để phát hiện phạm vi cấu hình. Nó không thay thế bằng chứng rằng từng mặt hàng đã được công nhận. Với nhiều trục, một số kết hợp còn phụ thuộc lẫn nhau: chỉ bản lớn có phụ kiện X, chỉ chất liệu Y có màu Z. Cần thể hiện quy tắc hoặc danh sách cho phép đủ rõ để ra cùng kết quả khi kiểm tra.

### 3.2. Ba cách mô tả tập hợp và giới hạn của từng cách

| Cách mô tả | Phù hợp khi | Điểm phải kiểm soát |
|---|---|---|
| Liệt kê từng tổ hợp được phép | Danh mục nhỏ, có nhiều ngoại lệ | Không bỏ sót hoặc tạo hai bản cho cùng tổ hợp |
| Sinh từ các tập giá trị độc lập rồi áp ràng buộc | Các trục tương đối độc lập | Quy tắc loại trừ phải được kiểm tra trước khi công bố mặt hàng |
| Cấu hình theo điều kiện hoặc đặt làm | Cấu hình phụ thuộc lựa chọn trước, chưa tồn sẵn | Không giả vờ mọi kết quả là SKU có thể giao ngay |

Một bảng tổ hợp được duyệt là sản phẩm BA hoàn chỉnh cho bài toán đơn giản. Với quy tắc phức tạp, có thể cần bảng quyết định và ví dụ đối chứng. Không cần buộc mọi doanh nghiệp dùng cùng một cấu trúc dữ liệu, nhưng phải có một nguồn quyết định nhất quán cho trang sản phẩm, giỏ và chốt đơn.

### 3.3. Không nhầm “không có biến thể” với “biến thể đã hết hàng”

- **Đen S không tồn tại:** không có mặt hàng được phép bán theo cấu hình này. Không tạo dòng đặt đen S rồi chờ kho xử lý.
- **Trắng L tồn tại nhưng khả dụng bằng 0:** mặt hàng có danh tính và có thể có lịch sử bán. Kết quả nhận đặt mới phụ thuộc chính sách hết hàng hoặc đặt trước, không được sửa danh tính thành trắng M.
- **Đen L còn 1 chiếc:** là kết quả tại một thời điểm. Khách nhìn thấy còn hàng không có nghĩa chiếc đó đã được dành riêng.
- **Trắng M đã bị ngừng nhận đơn mới:** có thể vẫn phải xem được trong đơn cũ để xử lý giao và hậu mãi.

Gộp các trường hợp trên thành một nhãn “Không khả dụng” có thể đủ cho một màn hình rút gọn, nhưng không đủ cho quy tắc nghiệp vụ và kiểm thử. Lý do khác nhau dẫn đến hành động khác nhau: chọn tổ hợp khác, chờ nhập, yêu cầu đặt trước hoặc chỉ tiếp tục nghĩa vụ cũ.

## 4. Định danh tổ hợp và bảo vệ lịch sử lựa chọn

### 4.1. Giá trị chuẩn không đồng nghĩa nhãn hiển thị

“Trắng”, “TRẮNG” và “White” có thể cùng trỏ tới một giá trị màu chuẩn của sản phẩm nếu cửa hàng đã quyết định như vậy. Không tạo ba biến thể chỉ vì giao diện có nhiều cách viết. Ngược lại, “trắng ngà” không được tự gộp với “trắng” chỉ vì tên gần giống.

Trong bộ mẫu, dùng các giá trị chuẩn `WHITE`, `BLACK`, `S`, `M`, `L`. Đây là mã minh họa, không phải yêu cầu đặt tên bắt buộc. Nhãn tiếng Việt có thể đổi mà không làm đổi mặt hàng. Cỡ M luôn phải nằm trong phạm vi hệ cỡ và sản phẩm tương ứng; không coi mọi mã M trong toàn danh mục là cùng kích thước vật lý.

Một tổ hợp được so sánh theo **cặp thuộc tính–giá trị**, không theo vị trí viết tự do. `{màu=WHITE, cỡ=M}` và `{cỡ=M, màu=WHITE}` là cùng cấu hình trong mô hình này. Hai bản ghi có cùng cấu hình mà lại có mã biến thể khác nhau phải được kiểm tra để biết đó là bản trùng hay còn một khác biệt chưa được mô tả, chẳng hạn phiên bản vật lý hoặc quy cách.

### 4.2. Không dùng thay đổi danh mục để sửa cam kết cũ

Cần phân biệt:

| Thay đổi | Cách hiểu phù hợp | Tác động tới giao dịch cũ |
|---|---|---|
| Sửa nhãn “trắng” thành “trắng tiêu chuẩn” nhưng cùng mặt hàng | Thay cách mô tả | Không đổi lượng, giá đã chốt hoặc tiền hoàn |
| Sửa lỗi số đo mô tả | Điều chỉnh thông tin cần truy vết | Xem giao dịch bị ảnh hưởng và cách giải thích với khách, không âm thầm phủ lịch sử |
| Thêm màu xanh cho lô mới | Bổ sung cấu hình được công nhận | Không biến đơn trắng cũ thành đơn xanh |
| Đổi chất liệu tạo ra mặt hàng khác biệt | Thay đổi mặt hàng hoặc phiên bản vật lý | Phải có cách phân biệt đủ để giao và nhận trả đúng |
| Ngừng bán trắng L | Dừng nhận mới theo phạm vi đã chốt | Vẫn giữ căn cứ xử lý đơn và quyền lợi đã phát sinh |

Một mã từng chỉ áo trắng M không được tái sử dụng cho áo đen L rồi kỳ vọng đơn cũ vẫn đọc đúng. Dòng đơn cần giữ danh tính và dấu thông tin khách đã chấp nhận: màu, cỡ, đơn vị bán, giá và ưu đãi phân bổ. Nhãn hiện tại hỗ trợ tra cứu, không phải căn cứ duy nhất cho lịch sử.

## 5. Lựa chọn biến thể đi qua giỏ, giữ hàng và chốt đơn thế nào?

### 5.1. Từ lựa chọn chưa đủ đến một dòng có thể kiểm tra

Khách mới chọn màu trắng nhưng chưa chọn cỡ thì mới có một lựa chọn chưa hoàn chỉnh. Nếu cửa hàng đặt cỡ mặc định, phải cho khách thấy rõ cỡ nào đang được chọn và xác nhận theo thiết kế. Không để hệ thống mặc định ngầm M rồi mô tả rằng khách đã tự chọn M.

Khi chọn trắng M, một dòng giỏ cần nối được ít nhất tới:

- Sản phẩm và biến thể cụ thể, cùng các giá trị xác định mặt hàng.
- Chào bán hoặc bên bán phù hợp, đơn vị bán và số lượng.
- Tùy chọn bổ sung có ảnh hưởng tới cam kết của dòng, nếu có.
- Bản tính tiền và căn cứ đủ điều kiện ưu đãi tại thời điểm đánh giá.
- Phiên bản lựa chọn hoặc giỏ được dùng cho lần chốt này.

Tồn của sản phẩm cha không phải bằng chứng trắng M còn hàng. Tổng áo trong kho có thể lớn nhưng phần lớn là đen L. Trước khi chấp nhận giao, phải kiểm tra và giữ đúng cấu hình được khách chấp nhận tại đúng nguồn đáp ứng.

### 5.2. Đổi màu hoặc cỡ là thay đổi đầu vào giao dịch

Khi khách chuyển từ trắng M sang đen M trước chốt, phải xem lại giá, ưu đãi, khả năng đáp ứng và các dịch vụ phụ thuộc. Không chỉ thay chữ “trắng” thành “đen” trên màn hình rồi giữ nguyên mọi kết quả cũ.

Nếu đã có giữ tạm cho lựa chọn cũ, chính sách chuyển giữ phải giải thích rõ:

1. Khi nào kiểm tra và cố gắng giữ lựa chọn mới?
2. Khi nào giải phóng lượng giữ cũ?
3. Nếu không giữ được cấu hình mới, khách còn giữ cũ hay cả yêu cầu thay đổi thất bại?
4. Khách được thông báo kết quả nào, với giá và lượng nào?

Có thể lựa chọn cơ chế giữ mới trước rồi nhả cũ, hoặc nhả cũ rồi thử giữ mới, tùy ràng buộc hệ thống và chính sách. Không hứa khách chắc chắn giữ được cả hai kết quả nếu cơ chế không bảo đảm. Quan trọng là không giữ treo cả hai vô hạn hoặc dùng cấu hình cũ để giao cho yêu cầu mới mà chưa được chấp nhận.

### 5.3. Sơ đồ quyết định cho một lần chốt

```mermaid
flowchart TD
    A["Khách gửi lựa chọn màu, cỡ và lượng"] --> B["Xác định giá trị chuẩn trong đúng sản phẩm"]
    B --> C{"Tổ hợp được công nhận?"}
    C -->|Không| D["Từ chối tổ hợp, không tạo mặt hàng giả"]
    C -->|Có| E["Xác định biến thể, chào bán và tùy chọn dòng"]
    E --> F["Kiểm tra khả dụng và tính lại điều kiện tiền"]
    F --> G{"Khách đã chấp nhận đúng bản tính?"}
    G -->|Chưa| H["Hiển thị thay đổi để khách xác nhận"]
    H --> A
    G -->|Có| I["Giữ đúng biến thể theo chính sách"]
    I --> J{"Giữ đủ cho yêu cầu?"}
    J -->|Không| K["Báo thiếu, xử lý giữ và tiền liên quan"]
    J -->|Có| L["Chốt dòng đơn và tiếp tục vòng đời tiền, hàng"]
```

Các bước là quan hệ nghiệp vụ, không quy định mọi hệ thống phải gọi dịch vụ theo đúng một thứ tự kỹ thuật. Chẳng hạn khả dụng có thể được kiểm tra nhiều lần; một số phương thức tiền có bước xác thực trước. Dù tổ chức khác nhau, không được xác nhận cam kết vượt lượng hợp lệ hoặc coi một kết quả tiền là bằng chứng đã giao đúng biến thể.

### 5.4. Gửi lại yêu cầu và cấu hình đã thay đổi

Cùng một mã yêu cầu đặt, cùng chủ thể và cùng nội dung chuẩn phải nối lại giao dịch gốc, không giữ thêm hai trắng M hoặc thu thêm tiền. Nếu khách dùng lại mã đó nhưng đổi từ trắng M sang đen M, đây không còn là nội dung gửi lại tương đương. Phải trả xung đột hoặc yêu cầu xác nhận một ý định mới theo quy tắc đã thiết kế; không sửa âm thầm đơn cũ.

Không chỉ so chuỗi nhãn. Cùng một biến thể có thể hiển thị ở hai ngôn ngữ nhưng vẫn là cùng lựa chọn. Ngược lại, cùng tên “Áo M” có thể chỉ hai màu hoặc hai chào bán khác nhau. Việc đối chiếu phải dựa vào phạm vi và danh tính nghiệp vụ, đồng thời giữ nguyên dấu thông tin của bản đã chấp nhận.

## 6. Ví dụ hoàn chỉnh: năm biến thể, hai kho và một lần trả một phần

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc bán sản phẩm `P-MAY`, tên “Áo thun Mây”. Chất liệu cotton là thuộc tính chung, không có lựa chọn chất liệu khác trong sản phẩm mẫu. Màu và cỡ là hai trục biến thể. Không sản xuất đen S.

| Mã biến thể | Màu | Cỡ | Mã hàng | Đơn giá/chiếc | Khả dụng tại kho Hà Nội | Khả dụng tại kho Đà Nẵng |
|---|---|---|---|---:|---:|---:|
| V-WS | Trắng | S | MAY-TR-S | 240.000 | 1 | 0 |
| V-WM | Trắng | M | MAY-TR-M | 240.000 | 2 | 1 |
| V-WL | Trắng | L | MAY-TR-L | 240.000 | 0 | 0 |
| V-BM | Đen | M | MAY-DE-M | 260.000 | 1 | 1 |
| V-BL | Đen | L | MAY-DE-L | 260.000 | 0 | 1 |

Các lượng trên là **khả dụng trước giao dịch**, đã loại lượng không được phép nhận mới. Không cần trừ chúng thêm một lần vì bảng có ghi kho. Tình huống này không cho phép đặt trước và không cho phép bán vượt khả dụng.

Chính sách tiền và đáp ứng của ví dụ:

- Giảm 10% tiền hàng áo, áp dụng cho cả trắng và đen; không có ngưỡng, mức trần hoặc giảm khác.
- Phân bổ giảm đều trên các đơn vị cùng dòng có cùng giá và điều kiện; số liệu chọn sẵn không phát sinh phần lẻ.
- Khách chọn gói quà cho đúng một áo đen L, phí 20.000 đồng. Đây là dịch vụ của dòng, không tạo biến thể mới và không giữ thêm một chiếc áo.
- Phí giao toàn giao dịch là 30.000 đồng theo thỏa thuận mẫu, dù hàng được cấp từ hai kho. Không nhân phí theo số kho.
- Chỉ chấp nhận toàn bộ giỏ khi giữ đủ các biến thể. Chốt đơn trước, rồi mới khởi tạo thu tiền theo luồng thành công của ví dụ.
- Khi trả một phần đã được chấp nhận, không tính lại giảm của hàng giữ lại. Phí giao và dịch vụ gói quà đã thực hiện không hoàn trong nhánh trả một áo trắng bên dưới.
- Giá đã là giá dùng cho phép tính học tập; không cộng thuế hoặc phí khác. Các chính sách là giả định riêng, không phải mặc định của thị trường.

### 6.2. Sản phẩm đầu ra: ma trận cấu hình và bản chốt giỏ

Ma trận tổ hợp phải dẫn tới kết quả sau:

| Lựa chọn | Kết quả nhận diện | Kết quả nhận mới tại thời điểm mẫu |
|---|---|---|
| Trắng + M | V-WM | Có thể kiểm tra giữ tối đa lượng khả dụng 3 chiếc trước giao dịch |
| Trắng + L | V-WL | Hợp lệ nhưng không nhận đặt mới do hết hàng |
| Đen + S | Không có biến thể | Không tạo dòng đặt hoặc mã hàng cho tổ hợp này |
| Đen + L + gói quà | V-BL kèm dịch vụ | Một biến thể áo, một dịch vụ gắn đúng dòng |
| Chỉ trắng, chưa chọn cỡ | Chưa xác định đủ | Chưa thể khẳng định khách muốn V-WS, V-WM hay V-WL |

Khách An chấp nhận mua hai trắng M và một đen L có gói quà:

| Thành phần | Biến thể/phạm vi | Số lượng | Trước giảm | Giảm phân bổ | Phải trả |
|---|---|---:|---:|---:|---:|
| L1: áo trắng M | V-WM | 2 chiếc | 480.000 | 48.000 | 432.000 |
| L2: áo đen L | V-BL | 1 chiếc | 260.000 | 26.000 | 234.000 |
| Dịch vụ gói quà | Gắn L2, cho 1 chiếc | 1 dịch vụ | 20.000 | 0 | 20.000 |
| Phí giao | Toàn giao dịch | 1 khoản | 30.000 | 0 | 30.000 |
| **Tổng** | | | **790.000** | **74.000** | **716.000** |

Kiểm tra theo hai cách: `432.000 + 234.000 + 20.000 + 30.000 = 716.000`; hoặc `740.000 tiền áo − 74.000 giảm + 50.000 dịch vụ/phí = 716.000`. Mỗi trắng M có tiền hàng thực trả 216.000 đồng, đen L là 234.000 đồng. Không chia đều tổng 716.000 cho ba chiếc vì dịch vụ và phí có phạm vi khác.

### 6.3. Nhật ký đầu-cuối cần bàn giao

| Mốc | Bằng chứng hoặc hành động | Hàng và cấu hình | Tiền và cam kết |
|---|---|---|---|
| E1 | An xác nhận bản giỏ C-21 phiên bản 4 | L1 V-WM × 2; L2 V-BL × 1 kèm gói quà | Đã chấp nhận tổng 716.000 và chính sách mẫu |
| E2 | Yêu cầu R-21 giữ đủ toàn giỏ | Giữ 2 V-WM từ Hà Nội và 1 V-BL từ Đà Nẵng | Chưa có bằng chứng thu tiền |
| E3 | Tạo đơn O-21 từ R-21 | Lưu màu/cỡ, lượng, chào bán và dịch vụ đã chốt | Một cam kết theo đúng bản giỏ, không lấy danh mục hiện tại để thay |
| E4 | An gửi lại R-21 cùng nội dung do mất phản hồi | Trả kết quả O-21; không giữ thêm | Không tạo đơn hoặc yêu cầu thu mới cho cùng ý định |
| E5 | Nhận xác nhận thu PAY-21 thành công | Lượng giữ gắn với O-21 không nhân đôi | Đã thu 716.000; không suy ra đã giao |
| E6 | Hai kho hoàn tất giao; dịch vụ gói quà đã thực hiện | Xác nhận đúng 2 trắng M và 1 đen L | Hoàn tất đáp ứng theo bằng chứng của từng phần |
| E7 | Chấp nhận yêu cầu trả RET-21 cho một trắng M | Gắn L1, V-WM, lượng 1; không mở trả L2 | Quyền hoàn tiền hàng 216.000 |
| E8 | Thực hiện hoàn REF-21 thành công | Một trong hai trắng M được xử lý trả theo hồ sơ | Đã hoàn 216.000; khoản thu ròng còn 500.000 |
| E9 | Nhận lại thông báo hoàn REF-21 | Không tăng lượng trả, không đổi đen L | Giữ tổng hoàn 216.000, không tạo lần hoàn thứ hai |

Sau E2, khả dụng V-WM còn 0 tại Hà Nội và 1 tại Đà Nẵng; V-BL còn 0 tại cả hai kho. Việc xuất giao từ lượng đã giữ không được trừ lại phần khả dụng đã dành cho cùng nghĩa vụ. Hàng trả chỉ được đưa lại vào nguồn nhận mới sau khi đạt điều kiện kiểm nhận và tái bán của cửa hàng, không tự tăng khả dụng chỉ vì đã hoàn tiền.

Sau E8, đối soát tiền còn giữ: `716.000 − 216.000 = 500.000`, gồm một trắng M 216.000 + một đen L 234.000 + gói quà 20.000 + phí giao 30.000. Không được hoàn 240.000 theo giá niêm yết hoặc chia đều tổng thu cho ba chiếc để xác định tiền hoàn.

### 6.4. Vì sao mô hình này giải quyết đúng bài toán biến thể?

1. **Màu và cỡ xác định mặt hàng trước khi xét còn hàng.** Nhờ vậy đen S không bị biến thành một SKU giả, còn trắng L vẫn giữ danh tính dù hết hàng.
2. **Kho là nguồn của cùng một biến thể.** V-WM có hai nguồn nhưng chỉ một cấu hình thương mại; việc cấp từ kho khác không cho phép đổi thành V-WL.
3. **Dịch vụ bổ sung không bị nhét vào danh sách biến thể áo.** Phí gói quà có phạm vi và lịch sử thực hiện riêng, nhưng không làm tăng lượng áo giữ.
4. **Giảm giá được phân bổ theo dòng đã chốt.** Trả một chiếc trắng M giải thích được con số 216.000, không bị ảnh hưởng bởi tên màu hoặc giá hiện tại.
5. **Danh tính yêu cầu độc lập với danh tính cấu hình.** Hai yêu cầu độc lập có thể cùng mua V-BL, nhưng vẫn tranh chung một chiếc; gửi lại R-21 không tạo thêm một ý định mua.

### 6.5. Các nhánh ngoại lệ độc lập

**Nhánh A: hai khách tranh đen L cuối.** Xét lại trạng thái trước E1, chỉ có một V-BL khả dụng. Nếu khách Bình giữ được trước An, R-21 của An không được chấp nhận toàn giỏ theo chính sách mẫu. Nếu đã giữ 2 V-WM cho R-21, phải xử lý giải phóng phần đó khi kết luận thất bại. Không tự thay đen L thành đen M hoặc trắng L, không giữ chiếc đen L của Bình và không tạo khoản thu cho nhánh chưa được chấp nhận. Nếu đã có tác động tiền khác do lỗi hoặc luồng khác, phải xác minh và xử lý theo giao dịch gốc thay vì bỏ quên.

**Nhánh B: khách đổi L1 sang hai đen M trước chốt.** Giá hai đen M sau giảm là `2 × 260.000 × 90% = 468.000`, tăng 36.000 so với L1 cũ. Các thành phần còn lại giữ nguyên theo giả định, tổng mới là **752.000 đồng**. Phải kiểm tra giữ 2 V-BM từ hai kho và cho khách chấp nhận bản tính mới. Không dùng R-21 cũ như một lần gửi lại nếu nội dung đã đổi.

**Nhánh C: danh mục đổi sau khi O-21 đã chốt.** Cửa hàng đổi nhãn trắng thành “trắng tiêu chuẩn” và tăng giá bán mới lên 250.000. O-21 vẫn giữ căn cứ áo trắng M đã chấp nhận và tiền hoàn 216.000 cho một đơn vị trong nhánh đủ điều kiện. Nếu thay đổi thực sự là mặt hàng mới, cần phân biệt phiên bản thay vì chỉ đổi nhãn rồi dùng cùng mã để giao thay.

**Nhánh D: phát hiện hai mã cho cùng trắng M.** Trước khi nhận đơn mới bằng cả hai mã, phải xác minh chúng có thật sự cùng mặt hàng và cùng nguồn tồn không. Không cộng lượng của hai bản ghi nếu đó là hai cách ghi một nguồn hàng. Cũng không tự gộp lịch sử đang có giao dịch; phải có phương án nhận diện và chuyển đổi có truy vết, bảo toàn dòng cũ và các yêu cầu đang xử lý.

## 7. Tiêu chí nghiệm thu cho tổ hợp và giao dịch

Các tiêu chí dùng đúng chính sách của ví dụ; đây là bộ hành vi cần quan sát, không phải thiết kế màn hình bắt buộc.

| Mã | Given | When | Then |
|---|---|---|---|
| AC1 | P-MAY không có tổ hợp đen S | Khách chọn hoặc gửi yêu cầu đen S bằng một kênh bất kỳ | Không tạo biến thể hoặc nhận đơn giả; trả kết quả tổ hợp không hợp lệ |
| AC2 | V-WL tồn tại, khả dụng 0 và không nhận đặt trước | Khách yêu cầu mua trắng L | Nhận diện đúng V-WL nhưng từ chối nhận mới vì không đủ hàng, không đổi thành cấu hình khác |
| AC3 | Hai cách sắp thứ tự thuộc tính cùng biểu diễn trắng M | Hai kênh gửi lựa chọn tương đương | Cùng ánh xạ tới V-WM, không tạo hai biến thể hoặc hai nguồn tồn |
| AC4 | Cùng một áo có thể được cấp từ Hà Nội hoặc Đà Nẵng | Chọn phương án giao cho V-WM | Vẫn giữ đúng V-WM; không biến kho thành cỡ hoặc màu khác |
| AC5 | V-BL chỉ còn một chiếc, hai yêu cầu độc lập cùng mua | Hai yêu cầu cạnh tranh giữ | Tổng lượng giữ hợp lệ cho chiếc cuối không vượt 1; bên không giữ được không bị báo đã được cam kết chiếc đó |
| AC6 | R-21 đã được tiếp nhận với nội dung cố định | Gửi lại cùng mã/cùng nội dung hoặc cùng mã nhưng đổi màu | Trường hợp đầu nối kết quả cũ không lặp tác động; trường hợp sau bị phát hiện xung đột, không sửa đơn cũ ngầm |
| AC7 | Hai trắng M đổi thành hai đen M trước chấp nhận | Hệ thống tính lại | Tổng mới 752.000 trong nhánh giả định; cần chấp nhận bản mới và giữ đúng lượng V-BM |
| AC8 | O-21 đã thu đủ và một trắng M được chấp nhận trả | Yêu cầu hoàn và thông báo hoàn được gửi lại | Hoàn tiền hàng 216.000 một lần cho nghĩa vụ đó; L2 và căn cứ tiền của phần giữ lại không bị đổi |

Bổ sung kiểm thử cho trường hợp cùng biến thể nhưng khác dữ liệu cá nhân hóa hoặc dịch vụ. Cùng V-WM không đủ căn cứ tự gộp hai dòng nếu thao tác gộp sẽ làm mất người nhận, nội dung in hoặc nghĩa vụ riêng. Ngược lại, hai trang giới thiệu khác nhau trỏ tới cùng cấu hình không được nhân đôi khả dụng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa theo phạm vi bài |
|---|---|---|
| Sinh toàn bộ màu × cỡ rồi mặc nhiên cho bán | Nhận các tổ hợp nhà cung cấp không sản xuất | Duyệt tập hợp được phép, kiểm tra phụ thuộc và trạng thái công bố trước nhận đơn |
| Dùng cùng nhãn “hết hàng” cho cả không tồn tại và hết lượng | Khó phân biệt nên chọn lại hay chờ bổ sung; có thể tạo mặt hàng giả | Giữ lý do nghiệp vụ riêng dù giao diện trình bày rút gọn |
| Cùng giá thì gộp các cỡ làm một biến thể | Kho giao nhầm cỡ, không kiểm chứng hàng trả | Nhận diện bằng cấu hình và khả năng thay thế đã chốt, không chỉ giá |
| Gắn kho hoặc giá của từng nhóm khách vào danh tính vật lý một cách máy móc | Nhân bản mặt hàng và làm sai tổng nguồn hàng | Tách cấu hình, nguồn đáp ứng, chào bán và căn cứ giá theo mô hình thực tế |
| Lấy tên màu làm khóa duy nhất | Đổi nhãn hoặc ngôn ngữ làm đứt lịch sử, nhập hai bản trùng | Có giá trị chuẩn trong phạm vi rõ; giữ dấu thông tin của giao dịch |
| Đổi lựa chọn nhưng giữ bản tính và lượng giữ cũ | Thu sai tiền hoặc giao cấu hình khách không chấp nhận | Gắn thay đổi với phiên bản, đánh giá lại và có quy tắc chuyển giữ |
| Gói quà hoặc nội dung in bị bỏ vì không phải trục biến thể | Dòng bị gộp sai, thiếu dịch vụ hoặc in sai tên | Giữ dữ liệu cam kết ở lớp dòng/dịch vụ dù không sinh SKU tồn riêng |
| Hoàn theo giá hiện tại của biến thể | Hoàn vượt hoặc thiếu vì mất căn cứ ưu đãi | Dùng dòng đã chốt, phần lượng và phần tiền còn có thể hoàn; tính cả yêu cầu đang xử lý |

“Còn có thể hoàn” phải được kiểm soát ở cả lượng và tiền. Nếu một trắng M đang được xử lý trả trong RET-21, một yêu cầu mới khác mã không tự được chiếm lại chính đơn vị đó. Chống gửi trùng theo mã yêu cầu là cần thiết nhưng không thay thế kiểm tra phần lượng đã được dành cho các hồ sơ đang mở.

## Bài thực hành

### Bài 1 — Phân biệt ứng viên, tổ hợp hợp lệ và khả dụng

Một họ áo có màu xanh, be và cỡ S, M, L. Xanh có đủ ba cỡ; be chỉ có M và L. Tất cả áo cùng chất liệu lanh. Tại thời điểm kiểm tra, xanh L khả dụng bằng 0; các biến thể còn lại đều có 2 chiếc. Có dịch vụ thêu tên sau đặt và hai kho cùng cấp hàng.

Hãy xác định: số tổ hợp ứng viên, số biến thể hợp lệ, trạng thái của be S và xanh L; chất liệu, kho và nội dung thêu có nhất thiết là trục biến thể không. Nêu một trường hợp hai dòng cùng biến thể vẫn không được gộp chỉ bằng cộng lượng.

### Bài 2 — Tính tiền khi đổi cấu hình rồi trả một phần

Giỏ đã chốt có hai cốc đỏ 180.000 đồng/chiếc và một cốc xanh 220.000 đồng. Giảm 10% tiền cốc, không có ngưỡng hoặc trần; phí giao 25.000 đồng. Hai cốc đỏ cùng điều kiện nên giảm chia đều. Không có dịch vụ khác. Chính sách trả đã chấp thuận: không tính lại ưu đãi của hàng giữ lại, không hoàn phí giao.

Tính tổng đã thu, tiền hoàn khi trả một cốc đỏ và tiền còn giữ sau hoàn. Xét một nhánh độc lập **trước khi chốt**: khách đổi một cốc đỏ sang một cốc xanh, các điều kiện khác giữ nguyên. Tính tổng mới và nêu hai việc phải kiểm tra lại ngoài phép tính tiền. Không cộng nhánh đổi trước chốt vào nhánh trả của đơn gốc.

### Bài 3 — Viết kết quả cho chiếc cuối và yêu cầu đổi cỡ

Cửa hàng chỉ có một bình xanh 500 ml, không có bình xanh 750 ml; bình đỏ 500 ml tồn tại nhưng đang hết hàng và không được đặt trước. Khách K1 gửi yêu cầu R1 mua một xanh 500 ml; K2 gửi R2 cùng lúc cho cùng mặt hàng. Mỗi mã thuộc đúng khách và một nội dung cố định. Chỉ chấp nhận đơn khi giữ được hàng; chỉ khởi tạo thu tiền sau chấp nhận.

Viết kết quả cho bốn tình huống: (a) K1 gửi lại R1 cùng nội dung; (b) K1 dùng R1 nhưng sửa thành xanh 750 ml; (c) K2 không giữ được chiếc cuối; (d) khách khác chọn đỏ 500 ml. Nêu vì sao không thể giải quyết tất cả bằng một nhãn “không khả dụng” hoặc bằng tự đổi sang cấu hình khác.

### Bài 4 — Bàn giao tổ hợp chuẩn khi dòng cá nhân hóa đang được hoàn

Một họ cốc có ba cấu hình được công nhận: đỏ 350 ml (`V-R350`), xanh 350 ml (`V-B350`) và xanh 500 ml (`V-B500`). Đỏ 500 ml không tồn tại. Cửa hàng đã xác nhận nhãn `Đỏ`, `RED` và `red` cùng ánh xạ tới giá trị màu chuẩn `RED`; thứ tự nhập màu và dung tích không làm đổi tổ hợp. Nội dung khắc sau đặt là dữ liệu của dòng, không phải trục biến thể tồn sẵn.

Đơn O-70 đã thu đủ và giao đủ các phần sau:

| Dòng | Lựa chọn đã chốt | Giá tiền hàng trước giảm | Phí khắc đã thực hiện |
|---|---|---:|---:|
| L1 | 1 cốc đỏ 350 ml, khắc “An” | 200.000 | 15.000 |
| L2 | 1 cốc đỏ 350 ml, khắc “Bình” | 200.000 | 15.000 |
| L3 | 1 cốc xanh 350 ml, không khắc | 240.000 | 0 |

Chính sách giả định: giảm 10% tiền cốc, không giảm phí khắc; phí giao toàn đơn 20.000 đồng; không có thuế hay khoản khác. Trả một phần không tính lại ưu đãi của hàng giữ lại; phí khắc đã thực hiện và phí giao không được hoàn trong ca này. Cửa hàng đã duyệt trả đúng chiếc ở L1 và tạo REF-70 hoàn tiền hàng của L1, nhưng chưa có kết quả hoàn thành. Khách gửi yêu cầu khác mã RET-71 vẫn cho chính chiếc khắc “An”. L2 và L3 chưa có yêu cầu trả. Hiện tại danh mục đổi nhãn đỏ thành “đỏ tiêu chuẩn” nhưng giữ nguyên mặt hàng; xanh 350 ml ngừng nhận đơn mới.

Hãy bàn giao: (a) bảng ánh xạ hai cách nhập `{màu=red, dung tích=350 ml}` và `{dung tích=350 ml, màu=Đỏ}`, lựa chọn đỏ 500 ml và ba dòng đã mua; (b) bảng tổng thu, hoàn đã thành công, hoàn đang xử lý và thu ròng ở thời điểm hiện tại, rồi khi REF-70 thành công; (c) quyết định cho RET-71 và căn cứ giữ lịch sử L3; (d) ba tiêu chí Given–When–Then bảo vệ danh tính cấu hình, nội dung khắc và phần lượng đang trả. Không tự coi phê duyệt là đã hoàn tiền hoặc tăng tồn vì khách đã yêu cầu trả.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** Có `2 × 3 = 6` tổ hợp ứng viên nhưng chỉ **5 biến thể hợp lệ**. Be S không tồn tại tổ hợp, còn xanh L là biến thể hợp lệ có lượng khả dụng 0. Lanh là thuộc tính chung theo dữ kiện; kho là nguồn đáp ứng; nội dung thêu sau đặt có thể là dữ liệu cá nhân hóa của dòng, không bắt buộc tạo biến thể tồn sẵn. Cần làm rõ thêm nếu thực tế thêu sẵn thành các mặt hàng quản lý riêng. Hai áo xanh M nhưng thêu hai tên khác nhau phải giữ được nội dung riêng, không gộp lượng rồi chỉ còn một tên.

**Bài 2.** Tiền hàng trước giảm `2 × 180.000 + 220.000 = 580.000`; giảm 58.000, tiền cốc 522.000. Tổng đã thu **547.000 đồng** gồm phí giao 25.000. Một cốc đỏ thực trả `180.000 × 90% = 162.000`; hoàn **162.000**, còn **385.000 đồng** = 162.000 cho cốc đỏ giữ lại + 198.000 cho cốc xanh + 25.000 phí giao. Ở nhánh đổi độc lập, giỏ có một đỏ và hai xanh, trước giảm 620.000, sau giảm 558.000, cộng phí thành **583.000 đồng**. Phải kiểm tra tập cấu hình được bán và lượng còn có thể giữ của đúng cốc xanh; đồng thời cho khách chấp nhận bản giỏ/bản tính mới, xử lý giữ cũ nếu đã tồn tại. Không dùng tổng 583.000 để tính lại quyền hoàn của đơn gốc 547.000.

**Bài 3.** (a) R1 cùng nội dung nối lại kết quả hoặc tiến độ của R1, không tạo thêm đơn, lượng giữ hoặc thu tiền; K1 không được mặc nhiên coi là bên thắng chỉ vì được nhắc trước. (b) Cùng mã nhưng nội dung khác phải bị phát hiện xung đột, không sửa giao dịch gốc; tổ hợp xanh 750 ml cũng không hợp lệ trong danh mục mẫu. (c) Nếu R2 không giữ được chiếc cuối, không chấp nhận và không khởi tạo thu theo chính sách ca này; không lấy chiếc đang giữ của R1 để giao. (d) Đỏ 500 ml được nhận diện là cấu hình có tồn tại nhưng hết lượng và không nhận đặt trước, khác với xanh 750 ml không tồn tại. Tự thay màu/dung tích sẽ làm đổi mặt hàng khách chọn; mọi phương án khác cần điều kiện và xác nhận rõ, không phải một phép sửa tên tự động.

**Bài 4.** Bảng ánh xạ phải giữ hai mức nhận diện:

| Đầu vào hoặc dòng | Kết quả | Lý do |
|---|---|---|
| Hai cách nhập đỏ 350 ml đã nêu | Cùng `V-R350` | Giá trị chuẩn và dung tích giống nhau; thứ tự thuộc tính và nhãn tương đương không tạo biến thể mới |
| Đỏ 500 ml | Không có tổ hợp được công nhận | Không tạo mã mới hoặc giao xanh 500 ml thay cho lựa chọn này |
| L1 và L2 | Cùng `V-R350`, nhưng giữ hai nội dung dòng riêng | Một chiếc khắc “An”, một chiếc khắc “Bình”; cộng lượng rồi mất nội dung khắc sẽ làm sai cam kết và phạm vi trả |
| L3 | `V-B350` theo dấu thông tin đã chốt | Ngừng nhận mới không xóa bằng chứng đã mua, đã giao và quyền hậu mãi của dòng cũ |

Tiền hàng trước giảm là `200.000 + 200.000 + 240.000 = 640.000 đồng`; giảm 64.000 nên tiền cốc thực trả là 576.000. L1 và L2 mỗi dòng 180.000, L3 là 216.000. Cộng phí khắc 30.000 và phí giao 20.000, tổng đã thu **626.000 đồng**.

| Điểm đối soát | Tổng thu thành công | Tổng hoàn thành công | Khoản REF-70 còn đang xử lý | Thu ròng theo tiền đã hoàn thành |
|---|---:|---:|---:|---:|
| REF-70 chưa có kết quả cuối | 626.000 | 0 | 180.000 | 626.000 |
| REF-70 thành công một lần | 626.000 | 180.000 | 0 | 446.000 |

Thu ròng 446.000 được kiểm tra bằng `180.000 L2 + 216.000 L3 + 30.000 khắc + 20.000 giao`. Khi REF-70 còn chờ, không được trình bày 446.000 là kết quả tiền đã hoàn thành; đó chỉ là số dự kiến sau khi khoản hoàn này thành công. RET-71 không được dành thêm chiếc L1 hoặc tạo một khoản hoàn mới cho cùng phần lượng: cần trả thông tin hồ sơ đang xử lý hoặc xử lý xung đột theo quy tắc nhận yêu cầu. L2 vẫn là một chiếc khác, chưa bị chiếm quyền trả bởi hồ sơ L1. Không thể chặn mọi yêu cầu trên `V-R350` chỉ vì hai dòng cùng biến thể.

Ba tiêu chí có thể dùng:

1. **Given** hai kênh gửi hai cách nhập đỏ 350 ml tương đương đã được công nhận, **When** hệ thống nhận diện cấu hình, **Then** cùng ánh xạ `V-R350`, không thêm biến thể hoặc nguồn tồn riêng chỉ vì đổi nhãn/thứ tự.
2. **Given** O-70 có L1 khắc “An” và L2 khắc “Bình”, **When** nhận yêu cầu trả chiếc L1, **Then** hồ sơ gắn đúng L1 và lượng 1; không gộp mất nội dung khắc, không đánh dấu L2 đã trả và không tính hoàn theo tổng tiền hai dòng.
3. **Given** REF-70 đang xử lý 180.000 cho chiếc L1, **When** nhận RET-71 cho chính chiếc đó hoặc nhận lại kết quả REF-70, **Then** không dành/hoàn thêm cùng phần lượng; chỉ một kết quả hoàn thành làm tổng hoàn thành công tăng lên 180.000. Việc nhập lại tồn phải chờ bằng chứng kiểm nhận theo chính sách, không dựa riêng vào trạng thái hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số tổ hợp màu × cỡ chỉ là số ứng viên, không tự chứng minh số biến thể có thể bán?
2. Hai cỡ có giá bằng nhau có đủ căn cứ gộp thành một biến thể không? Khả năng thay thế khi giao có vai trò gì?
3. Vì sao đổi nhãn màu hoặc đổi thứ tự thuộc tính không nhất thiết tạo một mặt hàng mới, nhưng đổi chất liệu có thể cần phân biệt mặt hàng?
4. Khi một biến thể được cấp từ hai kho, vì sao không được tạo hai dòng tồn độc lập rồi cộng lại nếu chúng thực chất cùng tham chiếu một nguồn?
5. Hai dòng cùng biến thể nhưng có nội dung cá nhân hóa khác nhau cần giữ thông tin gì để trả một phần không ảnh hưởng dòng còn lại?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Tích tổ hợp chưa chứa quyết định được phép cung ứng.** Một số màu chỉ được làm ở một số cỡ, hoặc lựa chọn phụ thuộc trục khác. Cần tập hợp được duyệt và ràng buộc; sau đó còn kiểm tra trạng thái nhận mới, lượng khả dụng và giữ hàng riêng.
2. **Không.** Giá là điều kiện thương mại; cỡ là một phần cấu hình khách chấp nhận. Nếu giao cỡ khác không đáp ứng cam kết thì phải giữ danh tính khác, dù giá và tên họ sản phẩm trùng nhau.
3. **Phải xét mặt hàng thực tế chứ không chỉ chuỗi chữ.** Nhãn hoặc thứ tự có thể là cách thể hiện khác của cùng giá trị chuẩn. Chất liệu thay đổi có thể làm khác hàng khách nhận, cách chăm sóc hay điều kiện trả, nên cần xác minh sự khác biệt và không ghi đè cam kết cũ bằng mô tả mới.
4. **Nguồn đáp ứng không tự tạo thêm hàng.** Cần biết hai bản ghi là lượng riêng ở hai kho hay hai cách biểu diễn một lượng đã có. Nếu cùng một nguồn bị đếm hai lần, hệ thống có thể giữ vượt hàng thực sự cung cấp được dù đã nhận diện đúng biến thể.
5. **Giữ định danh dòng/phần lượng và dấu cấu hình đã chốt, cùng nội dung cá nhân hóa, giá, ưu đãi phân bổ, dịch vụ và hồ sơ trả/hoàn liên quan.** Chỉ mã biến thể không cho biết chiếc khắc tên nào đang được trả. Phạm vi đúng ngăn hồ sơ của một chiếc chiếm nhầm quyền trả hoặc hoàn tiền của chiếc khác.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ sản phẩm, các trục biến thể và phạm vi giá trị chuẩn; không dùng nhãn hiển thị làm khóa duy nhất.
- [ ] Có ma trận tổ hợp được công nhận và lý do loại trừ, không mặc nhiên bán mọi phần tử của tích tổ hợp.
- [ ] Phân biệt tổ hợp không tồn tại, biến thể hết hàng và biến thể ngừng nhận mới bằng kết quả nghiệp vụ kiểm chứng được.
- [ ] Phân loại riêng thuộc tính mô tả, nguồn kho, chào bán, quy cách và dịch vụ/cá nhân hóa trước khi quyết định sinh biến thể.
- [ ] Hai cách nhập tương đương ánh xạ cùng biến thể; hai cấu hình không thể thay thế không bị gộp chỉ vì cùng giá.
- [ ] Mỗi dòng nối được lựa chọn khách đã chấp nhận với đúng biến thể, chào bán, đơn vị và lượng; giữ nội dung cá nhân hóa riêng khi cần.
- [ ] Khi đổi màu/cỡ, kiểm tra lại điều kiện tiền và khả năng giữ; khách chấp nhận bản mới và lượng giữ cũ được xử lý rõ.
- [ ] Ca tranh biến thể cuối không cho tổng lượng giữ hợp lệ vượt khả dụng; không giao cấu hình khác thay thế ngầm.
- [ ] Gửi lại cùng mã/cùng nội dung nối giao dịch gốc; cùng mã/khác nội dung bị phát hiện xung đột, không sinh thêm cam kết hoặc khoản thu.
- [ ] Hậu mãi dùng căn cứ biến thể và phân bổ tiền đã chốt; tính cả lượng/tiền đang xử lý, không hoàn lặp hoặc làm sai dòng còn lại.
- [ ] Thay đổi tên, giá hoặc trạng thái bán hiện tại không xóa lịch sử; kết quả hoàn và kiểm nhận hàng trả được theo dõi riêng.

## 8. Ghi nhớ khi bàn giao quy tắc biến thể

Kết quả tốt của bài toán không chỉ là một danh sách màu và một danh sách cỡ. Bộ bàn giao phải giải thích được tổ hợp nào tồn tại, giá trị nào cùng nghĩa, thuộc tính nào tạo mặt hàng khác và lớp nào chỉ thay điều kiện giao dịch. Người làm giỏ, kho, thanh toán và hậu mãi phải cùng tìm ra một mặt hàng từ cùng cấu hình đã chấp nhận.

Với mỗi dòng, giữ mạch nối từ cấu hình → biến thể → chào bán → bản tiền → lượng được cam kết → bằng chứng giao và quyền trả. Tổ hợp đúng nhưng không giữ được hàng chưa phải đơn thành công. Tiền đã thu chưa chứng minh giao đúng màu/cỡ. Thay đổi danh mục hiện tại không được xóa căn cứ của đơn cũ. Chỉ khi các ranh giới này rõ, các ca chiếc cuối, yêu cầu gửi lại và trả một phần mới có thể được nghiệm thu bằng kết quả cụ thể.

## Tài liệu tham khảo

1. [Shopify Help Center — Adding variants](https://help.shopify.com/en/manual/products/variants/add-variants). Tra cứu quan hệ giữa lựa chọn màu/cỡ và biến thể, giá trị thuộc tính dùng lại và dữ liệu cá nhân hóa của dòng; dùng làm ví dụ triển khai, không coi giới hạn nền tảng là quy tắc của mọi cửa hàng.
2. [Shopify Help Center — Editing variants for an existing product](https://help.shopify.com/en/manual/products/variants/edit-variants). Đối chiếu việc quản lý giá, khả dụng theo vị trí và thay đổi thuộc tính của từng biến thể; đặt câu hỏi về hiệu lực thay đổi và cách giữ dữ liệu lịch sử khi dừng bán.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn một phần và lựa chọn nhập lại hàng như các thao tác có phạm vi riêng; dùng để rà câu hỏi về lượng, tiền hàng, phí giao và bằng chứng hậu mãi, không thay thế chính sách giả định trong bài.
