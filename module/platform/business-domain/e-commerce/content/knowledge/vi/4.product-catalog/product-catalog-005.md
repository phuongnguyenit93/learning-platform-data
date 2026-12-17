# Phân biệt thương hiệu, bộ sưu tập, nhãn và danh mục

> Trọng tâm là dùng đúng lớp phân loại để khách tìm đúng hàng và hệ thống áp đúng điều kiện mua ở từng dòng giỏ. Nguyên tắc cốt lõi: một nhãn hiển thị hay một trang tập hợp sản phẩm không tự tạo quyền giảm giá, không giữ tồn và không được dùng để tính lại quyền hoàn của đơn đã chốt.

## Mục tiêu học tập

- Phân biệt thương hiệu, bộ sưu tập, nhãn và danh mục bằng câu hỏi nghiệp vụ mà mỗi lớp trả lời.
- Mô tả một sản phẩm thuộc nhiều nhóm mà không tạo bản sao SKU, tồn kho hoặc dòng tính tiền.
- Chuyển điều kiện phân loại thành quy tắc ưu đãi có phạm vi, thứ tự và căn cứ kiểm chứng rõ ràng.
- Xác định cách xử lý khi phân loại thay đổi trước chốt đơn hoặc sau khi khách đã mua.
- Viết tiêu chí nghiệm thu cho giỏ có nhóm chồng lấn, tranh chiếc cuối, yêu cầu gửi lại và trả một phần.

## 1. Bốn lớp phân loại trả lời bốn câu hỏi khác nhau

Trong bài này, cửa hàng chọn một mô hình phân loại cụ thể để phân tích. Tên trường trên từng nền tảng có thể khác; không được suy rằng hai trường cùng tên luôn có cùng ý nghĩa. Trước khi dùng phân loại làm căn cứ giá hay vận hành, phải chốt cách hiểu của chính cửa hàng.

| Lớp | Câu hỏi chính | Ví dụ | Không được suy ra chỉ từ lớp này |
|---|---|---|---|
| Thương hiệu | Sản phẩm mang thương hiệu nào? | Cốc mang thương hiệu Mộc | Ai là bên bán của giao dịch, kho nào có hàng hoặc ai xử lý khoản hoàn |
| Danh mục | Đây là loại sản phẩm gì trong hệ phân loại được quản lý? | Nhà cửa → Đồ dùng uống → Cốc | Mọi sản phẩm trong nhánh đều có cùng giá, điều kiện giao hoặc quyền khuyến mãi |
| Bộ sưu tập | Cửa hàng muốn tập hợp những sản phẩm nào cho một mục đích trưng bày hoặc mua sắm? | Quà mang theo, Góc làm việc nhỏ | Có sẵn tồn, được giảm giá hay được mua chung theo một đơn vị gói |
| Nhãn | Sản phẩm được gắn những dấu phân loại bổ sung nào? | `de-vo`, `qua-tang`, `mau-moi` | Một thuộc tính đã được xác minh, một quyền lợi chắc chắn hoặc một chỉ dẫn giao nhận hoàn chỉnh |

Một cốc có thể đồng thời mang thương hiệu Mộc, nằm trong danh mục Cốc, xuất hiện ở bộ sưu tập Quà mang theo và mang nhãn `de-vo`. Đó là nhiều góc nhìn lên cùng đối tượng hàng hóa, không phải bốn sản phẩm khác nhau.

**Đơn vị tính tiền và giữ hàng vẫn phải rõ:** khách chọn biến thể cốc xanh 350 ml, số lượng 2. Giỏ cần nối về đúng mặt hàng bán được và đúng SKU đáp ứng. Việc sản phẩm xuất hiện trên bốn trang không tạo thêm bốn nguồn tồn hay bốn dòng phải mua.

## 2. Thương hiệu không đồng nghĩa với nhà bán hoặc nhà cung cấp

Thương hiệu mô tả danh tính thương mại được thể hiện trên sản phẩm. Trong mô hình giả định của bài, thương hiệu được quản lý bằng mã ổn định, tên hiển thị và trạng thái cho phép sử dụng. Một thương hiệu có thể có nhiều dòng sản phẩm và nhiều cách viết tên; đổi tên hiển thị không được âm thầm biến thành một thương hiệu mới.

Cần tách ít nhất ba quan hệ:

| Quan hệ | Ý nghĩa trong giao dịch | Ví dụ |
|---|---|---|
| Sản phẩm – thương hiệu | Thuộc tính nhận diện sản phẩm | Bình nước mang thương hiệu Lộ |
| Chào bán – nhà bán | Chủ thể đưa ra điều kiện bán và nhận nghĩa vụ theo mô hình | Cửa hàng An bán bình Lộ với giá 500.000 đồng |
| Nguồn hàng – nhà cung cấp | Nguồn cung ứng cho bên bán | Nhà phân phối H cung cấp bình cho cửa hàng An |

Nếu có nhiều nhà bán cùng bán một thương hiệu trên sàn, không được gộp mọi chào bán chỉ vì trùng thương hiệu. Giá, phí giao, lượng khả dụng, trách nhiệm đổi trả hoặc nguồn tài trợ ưu đãi có thể khác. Ngược lại, một cửa hàng bán nhiều thương hiệu chưa đủ căn cứ kết luận đó là sàn nhiều nhà bán.

### 2.1. Những quyết định phải đặc tả

- **Sản phẩm không có thương hiệu:** cho phép để chưa xác định, dùng nhóm không thương hiệu hay không cho xuất bản? Không tự điền tên nhà bán để đủ trường.
- **Nhiều thương hiệu hoặc đồng thương hiệu:** nếu cửa hàng có nhu cầu này, xác định quan hệ chính/phụ và cách điều kiện khuyến mãi tham chiếu. Không coi tên trên bao bì là một danh sách thương hiệu hợp lệ chưa được quản trị.
- **Tên thay đổi:** mã thương hiệu nào được giữ, bộ lọc nào đổi nhãn, các đơn cũ hiển thị và truy vết ra sao?
- **Quyền ưu đãi theo thương hiệu:** điều kiện áp vào sản phẩm, biến thể hay chào bán nào? Có loại trừ hàng đặt trước, hàng từ một nhà bán hoặc biến thể cụ thể không?

Ví dụ, “giảm 10% thương hiệu Mộc” phải được giải thành một điều kiện chính thức có mã chương trình, thời hạn, tập sản phẩm/biến thể đủ điều kiện và điều kiện kết hợp. Một dòng chữ “Mộc” nhập tự do ở nội dung mô tả không phải bằng chứng đủ để cấp giảm giá.

## 3. Danh mục tạo cấu trúc ổn định để khách tìm và so sánh hàng

Danh mục là hệ phân loại có quản lý. Trong mô hình của bài, mỗi sản phẩm có một danh mục chính ở mức cụ thể phù hợp, và có thể có những quan hệ điều hướng phụ nếu cửa hàng cho phép. Hệ thống không bắt buộc phải dùng đúng mô hình một danh mục chính này; điều quan trọng là quy tắc phải được chốt, không để người nhập tự chọn tùy ý từng lần.

### 3.1. Danh mục chính và đường điều hướng không nhất thiết là một

Một bình giữ nhiệt có thể được tìm qua nhánh “Đồ dùng uống”, đồng thời được giới thiệu trong khu “Đi làm”. Nếu “Đi làm” là mục đích mua sắm, cửa hàng có thể chọn biểu diễn bằng bộ sưu tập thay vì thêm một danh mục ngang hàng trộn với loại sản phẩm.

Cần thống nhất:

1. Tiêu chí chia nhánh là loại hàng, công dụng, đối tượng dùng hay một trục khác.
2. Sản phẩm được gắn ở lá hay được phép gắn ở nhiều mức.
3. Khi chọn danh mục cha trong bộ lọc, có lấy các sản phẩm thuộc danh mục con không.
4. Nếu sản phẩm nằm ở nhiều nhánh điều hướng, kết quả có được loại trùng theo đúng đối tượng bán không.
5. Ai được đổi cấu trúc và việc đổi có tác động tới quy tắc giá, biểu mẫu thuộc tính, tìm kiếm hoặc báo cáo nào.

**Không đếm trùng khi mở rộng nhánh:** nếu chương trình áp cho toàn nhánh Đồ dùng uống, một SKU vừa được gắn vào nhánh cha vừa vào nhánh con không được giảm hai lần vì xuất hiện hai lần trong kết quả truy vấn. Cần chốt tập đủ điều kiện trước, rồi áp quy tắc giảm theo đơn vị dòng/đơn vị hàng của chương trình.

### 3.2. Danh mục không thay thế thuộc tính cần kiểm chứng

Danh mục Cốc có thể dẫn tới bộ thông tin cần khai báo như dung tích hoặc chất liệu theo thiết kế cửa hàng. Nhưng gắn sản phẩm vào Cốc không tự chứng minh rằng sản phẩm an toàn với máy rửa chén hoặc chịu được nước nóng ở mọi mức. Những thông tin làm thay đổi quyết định mua phải có trường, nguồn và quy tắc xác nhận phù hợp; không suy diễn từ tên nhánh.

Tương tự, danh mục Hàng số không tự quyết định mọi mặt hàng trong nhánh đều không giới hạn số lượng. Kho mã, suất tham dự hoặc quyền sử dụng vẫn có thể hữu hạn. Phân loại hỗ trợ tìm ra câu hỏi cần hỏi, không thay thế câu trả lời về tài nguyên phải giữ.

## 4. Bộ sưu tập phục vụ trưng bày, không tự trở thành một gói hàng

Bộ sưu tập tập hợp sản phẩm theo một chủ đích: mùa, dịp tặng, phong cách hoặc một chiến dịch giới thiệu. Một sản phẩm có thể thuộc nhiều bộ sưu tập; một bộ sưu tập có thể chứa nhiều danh mục và thương hiệu.

Hai cơ chế thường gặp có thể được chọn trong yêu cầu:

| Cơ chế thành viên | Cách xác định | Điểm cần kiểm chứng |
|---|---|---|
| Chọn thủ công | Người quản trị thêm/bỏ sản phẩm theo danh sách | Lưu ai thay đổi, hiệu lực và việc bỏ sản phẩm có ảnh hưởng tới chương trình đang chạy không |
| Theo điều kiện | Tập thành viên tính từ quy tắc đã chốt | Điều kiện AND/OR, phạm vi sản phẩm/biến thể, thời điểm đánh giá và độ trễ cập nhật |

Trong bài, “bộ sưu tập theo điều kiện” không mặc định cập nhật tức thì ở mọi màn hình. Đặc tả phải nêu sự khác nhau giữa kết quả hiển thị đã lập chỉ mục và dữ liệu đủ thẩm quyền để chốt giao dịch. Nếu trang bộ sưu tập chưa kịp đổi sau một thay đổi, hệ thống vẫn phải kiểm tra điều kiện mua theo nguồn chính thức trước khi đưa ra cam kết cuối.

### 4.1. Bộ sưu tập khác gói bán như thế nào?

- Bộ sưu tập “Đi picnic” giới thiệu cốc, bình và túi. Khách có thể mua riêng một chiếc cốc.
- Gói bán “Bộ picnic 3 món” là một đơn vị thương mại có quy tắc giá, thành phần và đáp ứng riêng.
- Đưa ba sản phẩm vào cùng bộ sưu tập không tự tạo giá gói, buộc mua cả ba hoặc giữ đồng thời cả ba món.
- Nếu người dùng nhấn “Mua cả bộ”, phải xác định đây là thao tác thêm nhiều dòng độc lập hay mua một gói có cấu trúc. Quy tắc hủy, trả một phần và phân bổ tiền có thể khác.

### 4.2. Tên bộ sưu tập không phải hợp đồng ưu đãi

Tên “Ưu đãi cuối tuần” không đủ để xác định tỷ lệ giảm. Trên thực tế của mô hình giả định, một bộ sưu tập có thể chỉ giới thiệu sản phẩm, còn chương trình giảm giá phải được khai báo riêng. Nếu chương trình tham chiếu tập thành viên của bộ sưu tập, cần chỉ rõ:

- Dùng tập thành viên được chốt cho chiến dịch hay tập hiện hành tại lúc đặt.
- Áp cho mọi biến thể hay chỉ một số biến thể đủ điều kiện.
- Có loại trừ chào bán, nhà bán, loại khách, địa chỉ giao hoặc phương thức trả tiền không.
- Có được cộng với giảm thương hiệu, mã đơn hoặc giá hợp đồng không.
- Khách phải xác nhận lại thế nào nếu tập thành viên làm tổng tiền thay đổi trước chốt.

Không nên dùng một trang trưng bày dễ chỉnh sửa làm “quy tắc ngầm” mà người quản trị không biết sẽ làm thay đổi giá phải trả.

## 5. Nhãn linh hoạt nhưng dễ trở thành một nguồn quy tắc không kiểm soát

Nhãn thường là dấu phân loại bổ sung, có thể nhiều giá trị trên một sản phẩm và không nhất thiết có cấu trúc cây. Cửa hàng có thể chọn danh sách nhãn được kiểm soát hoặc cho nhập tự do. Hai lựa chọn này tạo rủi ro khác nhau, nên phải được mô tả rõ.

| Nhu cầu | Dùng nhãn có thể phù hợp khi | Nên tách sang dữ liệu hoặc quy tắc riêng khi |
|---|---|---|
| Tập hợp nhanh hàng mới | Nhãn có mục đích biên tập, người có quyền duy trì và hạn dùng rõ | “Mới” ảnh hưởng điều kiện giá hoặc cần một ngày hiệu lực có thể kiểm chứng |
| Gợi ý quà tặng | Là một gợi ý tìm kiếm, không cam kết tính năng | “Quà tặng” đồng thời mang nghĩa sản phẩm tặng kèm miễn phí trong một chương trình |
| Nhận diện dễ vỡ | Dùng làm tín hiệu hỗ trợ biên tập | Vận chuyển, đóng gói hoặc quyền bồi hoàn phụ thuộc vào thuộc tính cần quản trị chặt |
| Chọn ưu đãi theo tập hàng | Nhãn là đầu vào được kiểm soát của một quy tắc đã phê duyệt | Bất kỳ ai sửa nhãn cũng có thể cấp quyền giảm ngoài ý muốn |

### 5.1. Ba vấn đề phải xử lý riêng

**Từ vựng:** `qua-tang`, `quà tặng`, `QuaTang` là ba giá trị hay cùng một khái niệm? Nếu cần chuẩn hóa, phải chốt mã/giá trị chuẩn, cách xử lý giá trị cũ và hiển thị. Không để giao diện tự coi giống còn bộ máy giá coi khác.

**Phạm vi:** nhãn nằm ở sản phẩm cha có truyền cho mọi biến thể không? Ví dụ cốc xanh đủ điều kiện nhưng cốc đỏ bị loại trừ thì nhãn ở cha không thể tự thay thế điều kiện biến thể. Không nhân bản sản phẩm chỉ để né bài toán phạm vi nếu có thể mô tả đúng quan hệ.

**Quyền thay đổi:** ai được gắn nhãn biên tập, ai được sửa điều kiện chiến dịch? Nếu dùng cùng một nhãn cho hai mục đích, một thao tác “dọn nhãn tìm kiếm” có thể vô tình làm thay đổi giá. Tách quyền và có kiểm chứng tác động giúp tránh việc này.

Nhãn `het-hang` nhập tay cũng không nên là nguồn chuẩn để giữ tồn. Lượng khả dụng phải được xác định từ tài nguyên thực tế theo chính sách bán; trạng thái hiển thị có thể là dữ liệu dẫn xuất. Một mặt hàng vẫn có nhãn “còn hàng” không được cam kết bán thêm chiếc đã được người khác giữ.

## 6. Nối bốn lớp phân loại với giỏ hàng và giao dịch đã chốt

### 6.1. Phân loại có thể thay đổi, SKU và cam kết không được tự đổi theo

Trong mô hình của bài, sản phẩm được nhận diện bằng mã ổn định; biến thể/SKU bán được được nhận diện riêng. Quan hệ phân loại hiện tại dùng cho tìm kiếm và các lần đánh giá mới. Đơn đã chốt phải giữ được căn cứ giải thích điều kiện đã áp, đặc biệt các khoản giảm phân bổ theo dòng.

Không có yêu cầu phải sao chép nguyên toàn bộ cây danh mục hoặc mọi nhãn của danh mục vào từng đơn. Cần giữ **đủ căn cứ** để tái hiện và kiểm chứng quyết định thương mại, chẳng hạn mã chương trình, phiên bản quy tắc, tập điều kiện hoặc bằng chứng phân loại tại lúc chốt, giá gốc và giảm trên từng phần lượng. Cách lưu cụ thể do kiến trúc lựa chọn; yêu cầu nghiệp vụ là không phụ thuộc một tập phân loại đã bị sửa mà mất khả năng giải thích đơn cũ.

### 6.2. Thời điểm đánh giá phải được nêu thành quy tắc

| Thời điểm | Việc được làm | Điều không được làm ngầm |
|---|---|---|
| Khách xem danh sách | Cho biết thông tin và điều kiện ở thời điểm hiển thị | Tuyên bố đã giữ hàng chỉ vì đã mở trang hoặc nhìn thấy nhãn |
| Thêm vào giỏ | Ghi đúng SKU/lượng, có thể tính tiền tạm theo chính sách | Tạo bản sao SKU vì thêm từ hai bộ sưu tập khác nhau |
| Chốt đơn | Kiểm tra quyền dùng ưu đãi, giá và tài nguyên theo quy tắc hiện hành hoặc phần đã được bảo đảm hợp lệ | Thu theo tổng mới mà khách chưa chấp nhận khi điều kiện thay đổi |
| Đơn đã chấp nhận | Tiếp tục theo điều kiện đã chốt, xử lý ngoại lệ có truy vết | Đổi giá cũ chỉ vì sản phẩm chuyển danh mục hoặc bị bỏ khỏi bộ sưu tập |
| Trả một phần | Tính quyền hoàn của phần lượng được duyệt theo điều kiện đã chốt | Lấy tỷ lệ khuyến mãi hiện tại hoặc nhãn hiện tại để viết lại khoản khách từng trả |

```mermaid
flowchart TD
    A["Khách tìm hàng theo thương hiệu hoặc danh mục"] --> B["Xem bộ sưu tập và nhãn giới thiệu"]
    B --> C["Chọn đúng SKU và số lượng vào giỏ"]
    C --> D["Đánh giá điều kiện giá và ưu đãi theo phạm vi"]
    D --> E{"Điều kiện hoặc tổng tiền có thay đổi?"}
    E -->|Có| F["Giải thích thay đổi và lấy xác nhận mới"]
    F --> D
    E -->|Không hoặc đã xác nhận| G["Kiểm tra và giữ tài nguyên theo quy tắc"]
    G --> H{"Giữ đủ theo chính sách chốt?"}
    H -->|Không| I["Báo không đáp ứng và xử lý phần giữ cần hoàn tác"]
    H -->|Có| J["Chốt dòng và căn cứ ưu đãi của giao dịch"]
    J --> K["Theo dõi thu tiền và đáp ứng riêng"]
    K --> L["Xét trả một phần theo điều kiện đã chốt"]
    L --> M["Hoàn đúng phần tiền còn được phép hoàn"]
```

Luồng thể hiện thứ tự kiểm chứng của cửa hàng giả định, không áp đặt rằng mọi nền tảng phải dùng đúng một cơ chế giữ tiền hoặc một mốc giữ hàng. Khi thanh toán và giữ hàng không hoàn tất đồng thời, phải có nhánh kết quả chưa rõ và xử lý bù, không lấy nhãn của danh mục làm bằng chứng giao dịch thành công.

## 7. Ví dụ hoàn chỉnh: giỏ nhiều nhóm nhưng chỉ một lần tính cho mỗi đơn vị

### 7.1. Dữ kiện của cửa hàng Gió

Cửa hàng Gió bán trực tiếp cho khách cuối. Giá và các khoản tiền trong ví dụ là giả định để học; không có thuế hay phụ phí nào khác ngoài phí giao được nêu. Mọi phép tính dùng đồng Việt Nam và đã cho số tiền nguyên, không phát sinh chênh lệch làm tròn.

| Mã sản phẩm và SKU được chọn | Thương hiệu | Danh mục chính | Bộ sưu tập Quà mang theo | Nhãn có liên quan | Giá/đơn vị |
|---|---|---|---|---|---:|
| SP-COC, SKU COC-X350 | Mộc, mã BR-MOC | Nhà cửa → Đồ dùng uống → Cốc | Có | `de-vo`, `qua-tang` | 200.000 |
| SP-BINH, SKU BINH-B500 | Lộ, mã BR-LO | Thể thao → Bình nước | Có | `qua-tang` | 500.000 |
| SP-TRA, SKU TRA-H100 | Vườn, mã BR-VUON | Thực phẩm → Trà | Không | `qua-tang` | 100.000 |

Các biến thể khác của cốc không được tự thêm vào giỏ. Trà có nhãn `qua-tang` nhưng không thuộc bộ sưu tập Quà mang theo trong dữ kiện này. Không suy tập thành viên từ nghĩa gần giống của tên.

Cửa hàng chốt các quy tắc sau:

- P-MOC giảm 10% tiền hàng thuộc thương hiệu BR-MOC; ba SKU trong bài không có điều kiện khách hoặc biến thể bị loại trừ thêm.
- P-QUA giảm 5% tiền hàng thuộc tập thành viên của bộ sưu tập Quà mang theo sau khi đã trừ P-MOC, nếu có. Cửa hàng cho phép kết hợp hai chương trình theo đúng thứ tự này.
- Tập thành viên được kiểm tra theo nguồn chính thức khi khách gửi chốt; không chỉ theo trang danh sách đã được lưu trước đó.
- Không có mức mua tối thiểu, không có mức giảm tối đa, không áp mã khác và phí giao không nằm trong nền tính giảm.
- Sau khi đơn được chấp nhận, không tính lại ưu đãi của hàng giữ lại khi khách được duyệt trả một phần; hoàn tiền hàng thực trả của đúng phần lượng. Phí giao ban đầu không hoàn trong nhánh trả một phần dưới đây.
- Giá, giảm theo chương trình và căn cứ đủ điều kiện được giữ để giải thích đơn. Sửa phân loại sau đó không sửa bản chốt cũ.

Giỏ gồm 2 COC-X350, 1 BINH-B500 và 1 TRA-H100. Phí giao là 30.000 đồng. Kho có 2 cốc xanh khả dụng, 1 bình khả dụng và đủ trà; trong luồng chính, cả giỏ giữ được đủ. Chính sách là chỉ chấp nhận đơn khi giữ đủ toàn giỏ.

### 7.2. Bản tính tiền theo từng dòng

| Dòng | Số lượng | Trước giảm | P-MOC | Nền P-QUA | P-QUA | Tiền hàng khách trả |
|---|---:|---:|---:|---:|---:|---:|
| L1: COC-X350 | 2 | 400.000 | 40.000 | 360.000 | 18.000 | 342.000 |
| L2: BINH-B500 | 1 | 500.000 | 0 | 500.000 | 25.000 | 475.000 |
| L3: TRA-H100 | 1 | 100.000 | 0 | Không đủ điều kiện | 0 | 100.000 |
| **Tổng tiền hàng** | **4** | **1.000.000** | **40.000** | | **43.000** | **917.000** |

Tổng khách phải trả là **947.000 đồng** = 917.000 tiền hàng + 30.000 phí giao. Không cộng P-MOC và P-QUA thành 15% trên 400.000 đồng của cốc: theo thứ tự giả định, cốc giảm 40.000 + 18.000 = 58.000 đồng, không phải 60.000 đồng.

Hai cốc có cùng giá và điều kiện nên mỗi cốc nhận 20.000 đồng giảm P-MOC và 9.000 đồng giảm P-QUA. Tiền hàng thực trả mỗi cốc là **171.000 đồng**. Nếu cần chia một khoản lẻ giữa các đơn vị trong ca khác, cửa hàng phải chốt cách phân bổ sao cho tổng phần đơn vị bằng đúng phần dòng, và các lần hoàn cộng lại không vượt quyền hoàn của dòng.

### 7.3. Nhật ký đầu-cuối và kết quả bàn giao

| Mốc | Kết quả nghiệp vụ cần kiểm chứng | Ý nghĩa của phân loại |
|---|---|---|
| E1: khách xem trang Quà mang theo | Cốc và bình có thể xuất hiện; khách chưa mua | Tập hợp hàng để tìm, chưa giữ tồn |
| E2: khách thêm cốc từ trang thương hiệu rồi sửa số lượng từ trang bộ sưu tập | Giỏ có đúng L1 với lượng cuối là 2 theo thao tác khách xác nhận | Nguồn trang không tạo SKU hay dòng giảm độc lập |
| E3: khách xác nhận giỏ | L1/L2/L3 và tổng 947.000 đồng được thể hiện rõ | Trà không được hưởng P-QUA dù có nhãn `qua-tang` |
| E4: tiếp nhận yêu cầu R-G1 | Kiểm tra giá, điều kiện và giữ 2 cốc, 1 bình, 1 trà; tạo một kết quả đặt theo chính sách | Không giữ một lần cho thương hiệu rồi giữ thêm lần cho bộ sưu tập |
| E5: xác nhận thu tiền hợp lệ | Ghi nhận đã thu 947.000 đồng theo giao dịch gốc | Có ưu đãi không chứng minh đã thu; thu không chứng minh đã giao |
| E6: thực hiện giao | Ghi nhận đúng SKU và phần lượng đã giao | Dữ liệu kho không được thay bằng bộ đếm thành viên bộ sưu tập |
| E7: biên tập bỏ SP-COC khỏi Quà mang theo | Lần mua mới được đánh giá theo quy tắc mới khi có hiệu lực; đơn đã chốt giữ căn cứ cũ | Không mất quyền hoàn 171.000 của cốc chỉ vì không còn trong tập hiện tại |
| E8: khách trả 1 cốc, yêu cầu đã được duyệt | L1 ghi được trả 1 trong 2; L2/L3 không bị trả | Quyền dựa vào đúng phần lượng và chính sách cũ |
| E9: hoàn tiền thành công | Hoàn 171.000 một lần; tiền thu ròng còn 776.000 đồng | Không dùng giảm giá hiện hành để đổi số tiền hoàn |

Đối soát cuối luồng: **776.000 đồng** = 171.000 tiền cốc giữ lại + 475.000 tiền bình + 100.000 tiền trà + 30.000 phí giao. Không đổi lượng đặt ban đầu của L1 từ 2 thành 1 để làm như chiếc đã trả chưa từng được mua. Phần lượng đặt, giao, trả và còn có thể trả phải phân biệt được.

Đối với nhãn `de-vo`, kho có thể tra cứu làm tín hiệu đóng gói theo cấu hình của cửa hàng. Nhưng quyền được hoàn 171.000 đồng trong ca này không phát sinh chỉ vì sản phẩm mang nhãn đó. Nếu có chính sách bồi hoàn do hư hỏng, cần xác định riêng căn cứ, phạm vi và thẩm quyền duyệt.

### 7.4. Bốn quyết định thiết kế cần giải thích

1. **Phân loại không làm nhân bản đối tượng bán:** một SKU xuất hiện ở nhiều nơi vẫn phải đi về đúng lượng lựa chọn. Điều này ngăn trùng giữ tồn hoặc cộng giảm hai lần ngoài ý muốn.
2. **Chương trình tham chiếu rõ phạm vi và thứ tự:** thương hiệu là điều kiện của P-MOC; tập thành viên là điều kiện của P-QUA; nhãn `qua-tang` không phải điều kiện của hai chương trình. Nhờ vậy kiểm thử có thể giải thích vì sao trà không giảm.
3. **Bản chốt được bảo toàn sau chỉnh sửa danh mục:** số tiền khách đã chấp nhận và ưu đãi của từng phần lượng không phụ thuộc bảng phân loại hiện tại đã thay đổi.
4. **Hàng, tiền và hậu mãi có bằng chứng riêng:** giữ chiếc bình cuối không đồng nghĩa thu tiền; bỏ sản phẩm khỏi bộ sưu tập không giải phóng phần giữ của đơn đã được chấp nhận; chấp nhận trả không đồng nghĩa ngân hàng đã hoàn xong.

### 7.5. Các nhánh ngoại lệ độc lập

**Nhánh A — Cốc bị bỏ khỏi bộ sưu tập trước chốt:** giả định P-MOC vẫn hiệu lực, cốc không còn được P-QUA nhưng bình vẫn có. Tổng tiền hàng mới là 360.000 + 475.000 + 100.000 = **935.000 đồng**; cộng giao thành **965.000 đồng**, tăng 18.000 so với bản cũ. Hệ thống phải báo rõ và lấy xác nhận phù hợp, không thu 965.000 từ sự đồng ý với 947.000. Khi khách xác nhận lại mới kiểm chứng và chốt theo bộ điều kiện mới.

**Nhánh B — Hai khách tranh chiếc bình cuối:** hai giỏ đều nhìn thấy bình trong Quà mang theo, nhưng chỉ một yêu cầu giữ được chiếc bình khả dụng. Yêu cầu còn lại không được chấp nhận đủ giỏ theo chính sách toàn giỏ; cần giải phóng phần cốc/trà đã giữ cho yêu cầu thất bại. Việc trang bộ sưu tập còn hiển thị bình không tạo quyền ưu tiên hoặc tăng thêm tồn.

**Nhánh C — Khách gửi lại R-G1 sau mất phản hồi:** cùng chủ thể, cùng nội dung được nhận diện trong đúng phạm vi chống trùng thì nối về giao dịch và kết quả gốc. Không đánh giá lại thành một giao dịch mới chỉ vì giữa hai lần gửi, bộ sưu tập đã thay đổi. Nếu khách muốn đổi giỏ, phải đi theo quy tắc thay đổi/yêu cầu mới; không dùng lại mã cũ với nội dung khác để sửa ngầm cam kết.

**Nhánh D — Hoàn tiền chưa rõ kết quả:** đã có nghĩa vụ hoàn 171.000 đồng nhưng chưa nhận được xác nhận hoàn thành thì ghi đang xử lý/xác minh. Sự kiện lặp không tạo nghĩa vụ hoàn thứ hai. Nếu khách yêu cầu trả chiếc cốc còn lại, phải tính cả phần lượng/tiền đang dành cho yêu cầu trước, không chỉ các lần đã hoàn xong, để không dùng lại cùng một phần lượng.

Không cộng dồn bốn nhánh trên vào kết quả 776.000 đồng của luồng chính. Mỗi nhánh thay đổi điều kiện đầu vào hoặc trạng thái, nên phải có bản đối soát riêng.

## 8. Tiêu chí nghiệm thu có thể kiểm chứng

### AC1 — Một SKU có nhiều đường tìm nhưng không nhiều bản tồn

**Given** COC-X350 xuất hiện trong trang thương hiệu Mộc, danh mục Cốc và hai bộ sưu tập, **When** khách chỉnh giỏ để chọn tổng 2 chiếc, **Then** lượng thương mại cuối là 2 theo quy tắc thao tác giỏ, và phần giữ của giao dịch không bị nhân lên theo số trang nguồn. Phải phân biệt thao tác cộng số lượng với thao tác đặt số lượng; không mặc định mọi lần bấm đều có cùng ngữ nghĩa.

### AC2 — Nhãn gần nghĩa không tự cấp ưu đãi

**Given** TRA-H100 có nhãn `qua-tang` nhưng không thuộc tập chính thức của P-QUA, **When** giỏ được tính, **Then** trà không nhận P-QUA; hệ thống không dùng sự gần nghĩa của nhãn và tên bộ sưu tập thay cho điều kiện đã khai báo.

### AC3 — Chồng nhóm không giảm lặp

**Given** một SKU thuộc hai nhánh được mở rộng từ cùng phạm vi danh mục của một chương trình, **When** chương trình được đánh giá, **Then** SKU chỉ được xét một lần cho cùng quyền lợi ở mỗi phần lượng, trừ khi hợp đồng chương trình cho phép một cách tính khác đã được chốt rõ. Không nhân quyền lợi theo số bản ghi quan hệ trùng.

### AC4 — Tổng thay đổi trước chốt phải được xác nhận

**Given** khách đã xem tổng 947.000 đồng nhưng cốc mất điều kiện P-QUA trước chốt trong nhánh A, **When** hệ thống kiểm tra lại, **Then** hiển thị tổng 965.000 và chênh lệch 18.000 cùng lựa chọn của khách; không báo giữ nguyên giá rồi thu số tiền mới.

### AC5 — Đổi tên thương hiệu không đổi lịch sử quyền lợi

**Given** BR-MOC được đổi tên hiển thị sau khi đơn ở luồng chính đã được chấp nhận, **When** nhân viên kiểm tra bản tính và yêu cầu trả 1 cốc, **Then** truy vết được căn cứ P-MOC/P-QUA đã chốt và tiền thực trả 171.000 đồng; không mất liên kết chỉ vì chuỗi tên cũ không còn khớp.

### AC6 — Tập thành viên không cấp quyền giữ chiếc cuối

**Given** bình cuối vẫn được hiển thị trong bộ sưu tập và hai khách yêu cầu mua cùng lúc, **When** giữ hàng, **Then** tổng lượng giữ hợp lệ cho chiếc đó không vượt 1. Yêu cầu thua nhận kết quả không đáp ứng và phần giữ khác được xử lý đúng chính sách toàn giỏ.

### AC7 — Gửi lại không tính lại đơn thành một lần mua khác

**Given** R-G1 đã được tiếp nhận với đúng chủ thể và nội dung chốt, **When** cùng yêu cầu được gửi lại sau một lần chỉnh bộ sưu tập, **Then** trả kết quả/tiến độ gốc, không tạo thêm đơn, giữ thêm hàng hoặc thu thêm tiền. Cùng mã nhưng nội dung khác phải bị phát hiện xung đột theo quy tắc.

### AC8 — Hoàn một phần dùng căn cứ cũ và đúng lượng

**Given** đơn đã thu 947.000 đồng, cốc bị bỏ khỏi bộ sưu tập sau chốt và 1 cốc được duyệt trả, **When** xử lý hoàn, **Then** nghĩa vụ hoàn của phần đó là 171.000, không phải 180.000 theo giá sau P-MOC hiện tại; gửi lại không hoàn thêm và các dòng bình/trà giữ nguyên quyền lợi đã chốt.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả với giỏ, hàng hoặc tiền | Cách sửa cụ thể |
|---|---|---|
| Ghi tên nhà bán vào trường thương hiệu cho mọi sản phẩm | Bộ lọc và điều kiện giảm theo thương hiệu trả sai tập hàng | Tách sản phẩm–thương hiệu khỏi chào bán–nhà bán và nguồn hàng–nhà cung cấp |
| Dùng một cây chứa lẫn loại hàng, mùa, thương hiệu và trạng thái bán | Khó mở rộng nhánh, dễ tính ưu đãi hoặc đếm báo cáo trùng | Chốt trục danh mục; đưa nhu cầu trưng bày linh hoạt sang bộ sưu tập/nhãn phù hợp |
| Coi mọi sản phẩm trong bộ sưu tập là một gói giá chung | Mất quyền mua riêng, không rõ thành phần và tiền hoàn một phần | Xác định đây là tập trưng bày, thao tác thêm nhiều dòng hay đơn vị gói bán thực sự |
| Dựa vào nhãn trên màn hình để quyết định được giảm | Nhãn lỗi thời hoặc bị biên tập làm cấp giảm sai | Dùng chương trình chính thức với phạm vi, loại trừ và thời điểm kiểm tra rõ |
| Nhân mức giảm theo số danh mục hoặc bộ sưu tập chứa sản phẩm | Một đơn vị hàng nhận cùng quyền lợi nhiều lần ngoài chính sách | Khử trùng đối tượng đủ điều kiện và chốt quy tắc cộng/trừ chương trình |
| Xem hết hàng như một nhãn nhập tay | Vẫn nhận cam kết chiếc cuối dù tài nguyên đã được giữ | Tính khả dụng từ nguồn hàng và phần giữ theo đúng SKU; nhãn chỉ hỗ trợ hiển thị nếu cần |
| Tính lại đơn cũ bằng phân loại hiện tại | Tiền hoàn và lịch sử ưu đãi thay đổi theo thao tác biên tập | Giữ đủ căn cứ bản chốt và tính hậu mãi từ dòng/đơn vị đã mua |
| Cho thay tên hoặc xóa mã phân loại mà không xét nơi tham chiếu | Chiến dịch mất điều kiện, bộ lọc hoặc bằng chứng của đơn bị đứt | Dùng mã ổn định, kiểm soát hiệu lực và quan hệ phụ thuộc; không suy chỉ từ chuỗi tên |

## Bài thực hành

### Bài 1 — Chọn đúng lớp mà không tạo bản sao hàng

Cửa hàng có áo A mang thương hiệu Bắc, SKU AO-X-M cho cỡ M màu xanh. Áo thuộc danh mục Thời trang → Áo; được giới thiệu trong “Đi làm gọn nhẹ” và “Quà sinh nhật”. Nhãn bổ sung là `chat-lieu-mem`. Khách vào từ trang thương hiệu rồi quay lại từ Quà sinh nhật. Sau các thao tác, màn hình xác nhận khách muốn mua tổng 2 chiếc AO-X-M.

Hãy lập bảng bốn lớp phân loại, xác định đối tượng bán cần giữ và nêu ba điều không được suy ra từ việc áo xuất hiện trong hai bộ sưu tập. Không tự đặt chính sách giảm giá khi đề chưa có chương trình.

### Bài 2 — Phân biệt thành viên với quyền dùng ưu đãi

Giỏ độc lập có 2 cốc X giá 150.000 đồng/chiếc và 1 trà Y giá 100.000 đồng. X mang thương hiệu A và thuộc bộ sưu tập S. Y chỉ có nhãn `thuoc-S`, không thuộc S chính thức. Chương trình B giảm 10% tiền hàng thương hiệu A; chương trình C giảm 5% phần tiền hàng thuộc S sau B, cho phép cộng theo thứ tự B rồi C. Không có ngưỡng, trần, thuế hay giảm khác. Phí giao 20.000 đồng không được giảm. Khi được duyệt trả một phần, hoàn đúng tiền hàng thực trả, không tính lại phần giữ và không hoàn phí giao.

Tính tổng phải trả, số tiền được hoàn khi trả 1 cốc X, tiền thực chi còn lại và giải thích vì sao Y không được C. Nêu dữ liệu nào phải giữ để kết quả vẫn kiểm chứng được nếu X bị bỏ khỏi S sau chốt.

### Bài 3 — Thiết kế thay đổi trước chốt, tranh tồn và gửi lại

Bình Z giá 400.000 đồng thuộc bộ sưu tập M tại lần khách K1 xem trang, khi đó chương trình P giảm 10% cho thành viên M. Không có phí hay khoản khác. Chính sách không bảo đảm giá từ lúc xem trang; đánh giá lại khi gửi chốt và yêu cầu khách xác nhận nếu tiền đổi. Trước khi K1 xác nhận đặt, Z bị bỏ khỏi M theo nguồn chính thức; tồn khả dụng chỉ còn 1 chiếc. Khách K2 cũng muốn mua đúng Z theo điều kiện mới. Không có giữ hàng từ trước. Chỉ yêu cầu giữ hàng thành công mới được phép khởi tạo thu tiền. Mỗi ý định đặt có mã và nội dung riêng; gửi lại cùng mã/cùng nội dung phải quay về giao dịch gốc.

Hãy viết kết quả cho: (a) bản giá K1 phải được thông báo; (b) hai nhánh hợp lệ khi K1/K2 tranh chiếc cuối; (c) K1 gửi lại cùng yêu cầu đã được tiếp nhận sau mất phản hồi; (d) nhân viên thêm Z trở lại M sau khi một đơn đã được chấp nhận ở giá mới. Nêu ít nhất ba bất biến về hàng, tiền và lịch sử điều kiện.

### Bài 4 — Bàn giao khi tập ưu đãi đổi nhưng trang trưng bày chưa cập nhật

Đây là ca độc lập. Giỏ gồm 2 LY-T giá 180.000 đồng/chiếc, thương hiệu Sao, danh mục Cốc; và 1 BUT-N giá 100.000 đồng, thương hiệu Nét, danh mục Bút. LY-T đang thuộc bộ sưu tập Đi học; BUT-N chỉ mang nhãn `di-hoc`, không thuộc bộ sưu tập chính thức. Chương trình S giảm 10% cho thương hiệu Sao; chương trình D giảm tiếp 5% phần tiền hàng thuộc Đi học sau S. Hai chương trình được phép kết hợp theo thứ tự đó, không ngưỡng, trần, thuế hay giảm khác. Phí giao 20.000 đồng không được giảm.

Khách đã xem bản tính theo dữ kiện trên. Trước khi gửi chốt, người có thẩm quyền bỏ LY-T khỏi Đi học, hiệu lực ngay theo nguồn chính thức; trang bộ sưu tập chưa cập nhật. Chính sách không bảo đảm giá từ lúc xem. Khách sau đó xác nhận bản tính mới và đơn được chấp nhận, thu đủ, giao đủ. Người biên tập thêm LY-T trở lại Đi học sau chốt. Cuối cùng, khách được duyệt trả 1 LY-T; nghĩa vụ hoàn đã khởi tạo nhưng chưa có kết quả thành công. Khi trả một phần, không tính lại ưu đãi của hàng giữ lại và không hoàn phí giao. Yêu cầu hoàn gắn đúng đơn vị hàng và mã xử lý; những lần gửi lại không tạo nghĩa vụ mới.

Hãy bàn giao: (a) bảng bốn lớp phân loại và nguồn xác định quyền ưu đãi, không tự suy dữ kiện nhãn còn thiếu; (b) bản tính khách đã xem, bản phải xác nhận mới, và số hoàn cho 1 LY-T theo đơn đã chốt; (c) bảng lượng/tiền khi hoàn còn chờ và tác động của việc thêm lại bộ sưu tập; (d) ba tiêu chí Given–When–Then cho trang cũ, gửi lại chốt và hoàn lặp. Giả định yêu cầu trả một chiếc là hợp lệ, không có yêu cầu trả nào trước đó.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** Bảng bốn lớp:

| Lớp | Giá trị của áo A | Ý nghĩa trong ca này |
|---|---|---|
| Thương hiệu | Bắc | Nhận diện sản phẩm, chưa xác định nhà bán hay chương trình giảm |
| Danh mục | Thời trang → Áo | Loại hàng trong cấu trúc quản lý |
| Bộ sưu tập | Đi làm gọn nhẹ; Quà sinh nhật | Hai tập trưng bày cùng sản phẩm |
| Nhãn | `chat-lieu-mem` | Dấu phân loại bổ sung, không tự là một quyền lợi |

Đối tượng bán là AO-X-M với tổng lượng 2 đã được khách xác nhận theo dữ kiện. Không suy có hai SKU, hai nguồn tồn hoặc được giảm hai lần. Cũng không suy việc mở hai trang là hai lần đặt; nguồn điều hướng khác nhau không thay bằng chứng về ý định mua và nội dung giỏ.

**Bài 2:** Tiền cốc trước giảm 300.000, B giảm 30.000, còn 270.000; C giảm 13.500, tiền cốc thực trả **256.500 đồng**, mỗi chiếc **128.250 đồng**. Y trả 100.000 vì nhãn không thuộc điều kiện thành viên đã khai báo. Tổng phải trả **376.500 đồng** = 256.500 + 100.000 + 20.000. Hoàn 1 X là **128.250 đồng**; thực chi còn **248.250 đồng** = cốc giữ 128.250 + trà 100.000 + giao 20.000. Giữ mã SKU, lượng, giá đã chốt, mã/phiên bản điều kiện của B/C hoặc bằng chứng đủ điều kiện, giảm từng dòng/đơn vị và lịch sử trả/hoàn liên quan. Không chỉ lưu tổng đơn rồi truy ngược danh mục hiện tại.

**Bài 3:**

- (a) Giá cũ khách từng xem là 360.000 đồng; giá mới là **400.000 đồng**, tăng 40.000. Phải lấy xác nhận theo chính sách, chưa có thì không coi K1 đã đồng ý mức mới. Trang cũ không bảo đảm ưu đãi trong dữ kiện này.
- (b) Sau khi các yêu cầu có đủ xác nhận hợp lệ, K1 giữ chiếc cuối thì K2 không được giữ; hoặc K2 giữ thì K1 không được giữ. Không có nhánh cả hai cùng giữ thành công, và không khẳng định K1 thắng chỉ vì đề nhắc trước. Chỉ bên giữ thành công mới được khởi tạo thu một lần theo giao dịch của mình.
- (c) Trả kết quả/tiến độ gốc của cùng chủ thể và nội dung, cả khi đã bị từ chối hoặc đang xác minh. Không tự tạo cơ hội mua mới, đơn mới hoặc một lần thu mới sau mỗi lần gửi lại. Nếu nội dung khác thì xử lý xung đột, không sửa ngầm yêu cầu gốc.
- (d) Tập mới có thể ảnh hưởng các lần mua mới theo chương trình còn hiệu lực; không tự giảm lại đơn đã chấp nhận 400.000 hoặc tự hoàn 40.000 khi đề chưa có chính sách điều chỉnh giá sau mua.
- Các bất biến: tổng giữ hợp lệ không vượt 1 chiếc; không thu vì một trang trưng bày vẫn nói còn ưu đãi; cùng yêu cầu không nhân đơn/giữ/thu; bản giá và điều kiện đã chấp nhận vẫn truy vết được sau chỉnh tập; thao tác biên tập không tự là một khoản hoàn tiền.

**Bài 4:** Bảng phân loại tại lần xem đầu tiên:

| SKU | Thương hiệu | Danh mục | Bộ sưu tập Đi học | Nhãn theo dữ kiện |
|---|---|---|---|---|
| LY-T | Sao | Cốc | Có; bị loại trước chốt, thêm lại sau chốt | Chưa được nêu, không tự điền |
| BUT-N | Nét | Bút | Không | `di-hoc` |

S dùng quan hệ thương hiệu; D dùng tập thành viên chính thức có hiệu lực, không dựa vào tên nhãn hay trang lưu cũ. Việc thêm lại LY-T sau chốt phục vụ đánh giá các lần mua mới, không viết lại bản tiền đơn đã chấp nhận.

| Mốc/phạm vi | Tiền hàng LY-T | Tiền BUT-N | Phí giao | Kết quả cần giữ |
|---|---:|---:|---:|---|
| Bản khách đã xem | 360.000 − 36.000 − 16.200 = 307.800 | 100.000 | 20.000 | Tổng 427.800, chưa được bảo đảm theo đề |
| Bản xác nhận mới sau khi LY-T ra khỏi Đi học | 360.000 − 36.000 = 324.000 | 100.000 | 20.000 | Tổng 444.000; tăng 16.200, cần xác nhận mới |
| Đã thu và giao đủ theo bản mới | 324.000 cho 2 chiếc | 100.000 | 20.000 | Tổng đã thu 444.000; mỗi LY-T thực trả 162.000 |
| Duyệt trả 1 LY-T, hoàn còn chờ | 1 chiếc/162.000 dành cho yêu cầu đang xử lý | Không đổi | Không hoàn | Nghĩa vụ hoàn 162.000; hoàn thành công hiện là 0 |
| Khi có xác nhận hoàn thành cho đúng nghĩa vụ | Còn 1 chiếc giữ lại/162.000 | 100.000 | 20.000 | Thu ròng 282.000 = 444.000 − 162.000 |

Tại mốc hoàn chờ, thu ròng theo các giao dịch thành công vẫn là **444.000 đồng**, không được báo khách đã nhận lại 162.000. Lượng đặt/giao gốc vẫn là 2; 1 chiếc đã dành cho yêu cầu trả và chiếc còn lại chưa bị yêu cầu này sử dụng. Một yêu cầu trả mới cho chiếc còn lại phải xét riêng theo chính sách, không bị chặn mọi hậu mãi chỉ vì dòng đã có một khoản chờ. Không dùng giá có D là 153.900 đồng/chiếc để hoàn đơn đã chốt không có D.

Ba tiêu chí có thể viết:

1. **Given** trang cũ còn LY-T trong Đi học nhưng nguồn chính thức đã loại với hiệu lực trước chốt, **When** kiểm tra giao dịch, **Then** đưa tổng 444.000, chênh 16.200 và lý do mất D cho khách xác nhận; không thu theo sự đồng ý với 427.800.
2. **Given** yêu cầu chốt đã được tiếp nhận với đúng chủ thể, nội dung và bản xác nhận 444.000, **When** gửi lại cùng yêu cầu sau khi LY-T được thêm lại, **Then** nối về kết quả/tiến độ gốc, không tạo đơn mới hoặc đổi bản tiền thành 427.800. Nội dung khác phải đi theo kiểm tra xung đột.
3. **Given** 1 LY-T và 162.000 đã dành cho nghĩa vụ hoàn đang xử lý, **When** nhận lại cùng yêu cầu hoặc cùng kết quả xử lý, **Then** không dành thêm cùng chiếc, không tạo hoàn thứ hai; chỉ ghi hoàn thành khi có bằng chứng và vẫn phân biệt quyền đối với chiếc còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thương hiệu xuất hiện trên sản phẩm không đủ để kết luận ai là bên chịu cam kết bán của một dòng đơn trên sàn?
2. Vì sao một bộ sưu tập chứa ba sản phẩm chưa đồng nghĩa có một gói bán ba món với quyền trả chung?
3. Nhãn nhập tự do và điều kiện thành viên chính thức khác nhau ở đâu khi xác định quyền dùng ưu đãi?
4. Nếu một SKU được tìm thấy qua cả nhánh danh mục cha lẫn nhánh con, vì sao phải tách việc khử trùng tập hàng khỏi quy tắc kết hợp nhiều chương trình?
5. Vì sao chỉ lưu mã danh mục hiện tại không đủ để giải thích tiền hoàn của một giao dịch đã mua từ trước?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Thương hiệu nhận diện sản phẩm, còn bên bán gắn với chào bán và mô hình trách nhiệm đã xác nhận.** Nhiều bên có thể cùng bán một thương hiệu với giá, nguồn hàng và điều kiện hậu mãi khác nhau. Phải truy về bên bán của dòng đã chốt, không suy từ logo sản phẩm.
2. **Bộ sưu tập tổ chức việc tìm hàng; gói bán tạo một đơn vị thương mại và nghĩa vụ đáp ứng riêng.** Cần xác nhận khách mua từng dòng hay một gói có thành phần, giá và chính sách trả. Chỉ cùng xuất hiện trên một trang không làm mất quyền mua riêng hoặc tự tạo công thức hoàn gói.
3. **Nhãn chỉ trở thành căn cứ thương mại khi chương trình chính thức chỉ rõ cách dùng và kiểm soát nó.** Tên gần giống hoặc chữ đang hiện trên màn hình không chứng minh đủ điều kiện. Cần kiểm tra mã điều kiện, phạm vi, hiệu lực và nguồn có thẩm quyền; không phủ nhận mọi cách dùng nhãn có quản trị, nhưng cũng không tự cấp ưu đãi từ một dấu biên tập.
4. **Hai quan hệ phân loại có thể dẫn tới cùng một đối tượng, không phải hai lần hưởng cùng quyền lợi.** Khử trùng ngăn một chương trình giảm hai lần vì truy vấn lặp. Kết hợp hai chương trình là quyết định khác, phải dựa vào chính sách thứ tự và loại trừ đã được chốt, không dựa vào số đường tìm thấy SKU.
5. **Quan hệ hiện tại có thể đã đổi, trong khi tiền của đơn cũ dựa vào điều kiện khách đã chấp nhận.** Cần đủ căn cứ về phiên bản/chương trình, giá và ưu đãi phân bổ của đúng dòng/đơn vị cùng lịch sử trả, hoàn. Không nhất thiết sao chép mọi phân loại, nhưng phải kiểm chứng được quyết định cũ mà không tính lại từ tập hiện tại.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lớp thương hiệu, danh mục, bộ sưu tập và nhãn trả lời một câu hỏi nghiệp vụ rõ; không dùng tên gần giống làm bằng chứng tương đương.
- [ ] Quan hệ thương hiệu được tách khỏi nhà bán/chào bán và nhà cung cấp của giao dịch.
- [ ] Mã sản phẩm, SKU và lượng mua không bị nhân theo số trang, danh mục hoặc bộ sưu tập chứa hàng.
- [ ] Điều kiện mở rộng nhánh cha/con và cách khử trùng được kiểm chứng bằng một SKU thuộc các nhánh chồng nhau.
- [ ] Quy tắc bộ sưu tập thủ công/theo điều kiện có nguồn, phạm vi và thời điểm hiệu lực; độ trễ hiển thị không cấp quyền mua ngoài điều kiện chính thức.
- [ ] Nhãn được dùng cho giá hoặc vận hành có từ vựng, quyền thay đổi và quan hệ với chương trình đã xác nhận, không thay tồn kho bằng nhãn nhập tay.
- [ ] Mỗi chương trình có tập đủ điều kiện, thứ tự kết hợp, loại trừ và phân bổ giảm theo dòng/đơn vị; tổng khớp bản tiền khách xác nhận.
- [ ] Thay đổi phân loại trước chốt làm đổi tiền có nhánh thông báo và xác nhận lại; không thu tổng mới từ đồng ý với tổng cũ.
- [ ] Tranh chiếc cuối và gửi lại được kiểm chứng không sinh giữ, đơn hoặc khoản thu trùng chỉ vì cùng SKU có nhiều đường phân loại.
- [ ] Bản chốt và quyền hoàn theo phần lượng được bảo toàn sau sửa phân loại; tính cả lượng/tiền đang xử lý để không hoàn vượt hoặc dùng lại cùng đơn vị.

## 9. Ghi nhớ khi bàn giao quy tắc danh mục

Thương hiệu, danh mục, bộ sưu tập và nhãn đều giúp tổ chức sản phẩm nhưng không thể dùng thay nhau mà không làm đổi ý nghĩa. Khi một lớp được dùng cho giá hoặc ưu đãi, phải chỉ rõ phạm vi đối tượng, tập điều kiện, thời điểm kiểm tra, quyền thay đổi và quan hệ với chương trình khác.

Sản phẩm có thể xuất hiện trong nhiều nhóm, nhưng dòng đơn vẫn phải xác định đúng mặt hàng bán được, lượng cam kết, số tiền thực trả và phần quyền lợi còn lại. Tìm hàng theo nhóm là đầu hành trình; giữ đúng hàng, chốt đúng điều kiện và hoàn đúng từng phần mới chứng minh thiết kế không làm sai giao dịch.

## Tài liệu tham khảo

1. [Shopify Help Center — Product types](https://help.shopify.com/en/manual/products/details/product-type). Tra cứu phân biệt danh mục chuẩn và loại sản phẩm tùy biến trong một nền tảng cụ thể; không đồng nhất tên trường nền tảng với mọi mô hình phân loại của cửa hàng.
2. [Shopify Help Center — How collection conditions work](https://help.shopify.com/en/manual/products/collections/conditions). Tra cứu điều kiện tập hợp theo danh mục, loại, nhãn và các dữ liệu sản phẩm/biến thể; dùng để xác định phạm vi, cách kết hợp điều kiện và rủi ro tập thành viên khác kỳ vọng.
3. [Shopify Help Center — Product tag formats](https://help.shopify.com/en/manual/products/details/tags). Tra cứu quy ước nhãn nhất quán để tổ chức và tìm sản phẩm; đối chiếu vì sao chuẩn hóa nhãn cần được chốt thay vì tự coi các chuỗi gần nghĩa là cùng điều kiện thương mại.
