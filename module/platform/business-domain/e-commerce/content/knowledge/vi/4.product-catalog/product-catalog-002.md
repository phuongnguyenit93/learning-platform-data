# Thiết kế cây ngành hàng phục vụ mua sắm và quản trị

> Cây ngành hàng cần giúp khách tìm đúng mặt hàng, đồng thời giúp cửa hàng gán và kiểm soát đúng quy tắc cho các dòng bán. Nguyên tắc cốt lõi là tách việc một sản phẩm xuất hiện ở nhiều lối mua sắm khỏi định danh hàng, tồn kho và căn cứ giá đã chốt: đổi chỗ trên cây không được tự tạo hàng mới hoặc tính lại quyền hoàn của đơn cũ.

## Mục tiêu học tập

- Phân biệt phân loại quản trị, cấu trúc điều hướng mua sắm, bộ sưu tập và bộ lọc trong một danh mục thương mại điện tử.
- Thiết kế quy tắc gán sản phẩm, quan hệ cha–con và hiệu lực xuất bản mà không tạo nhánh mồ côi hoặc đếm trùng hàng.
- Xác định cây ngành hàng tác động đến quyền dùng ưu đãi ở cấp dòng như thế nào, kể cả khi sản phẩm xuất hiện ở nhiều trang.
- Viết tiêu chí nghiệm thu khi chuyển ngành hàng, tranh mua đơn vị cuối, gửi lại yêu cầu đặt và hoàn một phần sau thay đổi danh mục.
- Kiểm chứng một cây mẫu bằng hành trình tìm hàng, bản tính tiền và dấu vết giao dịch thay vì chỉ nhìn sơ đồ đẹp.

## 1. Xác định hai công việc mà cây phải phục vụ

Khách cần một cách đi từ nhu cầu đến tập lựa chọn đủ nhỏ để so sánh và mua. Bộ phận quản trị cần một cách tổ chức danh mục để phân công chăm sóc nội dung, chọn thuộc tính phù hợp và áp dụng chính sách có phạm vi. Hai công việc này liên quan nhưng không bắt buộc dùng đúng một cây duy nhất.

Ví dụ, cửa hàng bán một bình giữ nhiệt. Nhân viên có thể quản trị mặt hàng đó trong nhánh `Đồ gia dụng > Đồ uống > Bình giữ nhiệt`, còn khách có thể tìm thấy nó qua `Đồ dùng đi làm`, `Dã ngoại` hoặc `Quà tặng`. Các lối đi đó không tạo ra ba bình giữ nhiệt khác nhau.

Trước khi vẽ nhánh, cần trả lời cụ thể:

1. Khách đang phân nhóm theo loại hàng, mục đích sử dụng hay dịp mua? Có đủ sản phẩm và nội dung để một nhánh riêng giúp quyết định tốt hơn không?
2. Nhân viên cần nhóm nào để quy định bộ thuộc tính và chịu trách nhiệm nội dung? Một sản phẩm được phép có bao nhiêu phân loại chính?
3. Quy tắc giá, ưu đãi hoặc hạn chế bán có tham chiếu ngành hàng không? Nếu có, tham chiếu bằng mã nào và tại thời điểm nào?
4. Khách đã đặt hàng rồi thì thay đổi cây còn được tác động tới phần nào? Thông tin nào phải giữ theo giao dịch gốc?

Sản phẩm bàn giao cho bài học này gồm: một cây phân loại quản trị, các lối điều hướng khách dùng, quy tắc ánh xạ sản phẩm vào hai lớp đó, cùng tiêu chí cho những thay đổi có ảnh hưởng giao dịch. Không cần trình bày lại quy trình phân tích nghiệp vụ chung.

### 1.1. Bốn cấu trúc dễ bị gọi chung là “danh mục”

| Cấu trúc | Câu hỏi nó giải quyết | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| Phân loại quản trị | Mặt hàng thuộc loại nào để quản lý nội dung và quy tắc? | Đồ uống > Bình giữ nhiệt | Không suy ra còn hàng hay đã đủ điều kiện giảm giá chỉ từ tên nhánh |
| Điều hướng cửa hàng | Khách đi theo lối nào để tìm được hàng? | Đi làm > Đồ uống mang theo | Không tạo SKU hoặc nguồn tồn mới khi thêm một lối tìm |
| Bộ sưu tập theo chiến dịch | Cửa hàng muốn giới thiệu tập hàng nào trong một dịp? | Quà tặng cuối năm | Không mặc nhiên trở thành ngành hàng chính hoặc điều kiện ưu đãi |
| Bộ lọc/thuộc tính | Trong tập hàng đã chọn, khách muốn thu hẹp theo đặc điểm nào? | Dung tích 500 ml, màu đỏ, vật liệu thép | Không tạo ngành hàng con cho mọi tổ hợp thuộc tính |

Một hệ thống có thể dùng chung đối tượng kỹ thuật cho vài cấu trúc. BA vẫn phải phân biệt ý nghĩa và quyền tác động của chúng. Nếu cùng một nút vừa làm menu vừa làm phạm vi ưu đãi, sự thay đổi menu có thể làm đổi giá. Điều đó phải là thiết kế được chấp nhận, không phải tác dụng phụ bị bỏ quên.

### 1.2. “Cây” và “nhiều lối vào” có thể cùng tồn tại

Một cây chặt chẽ yêu cầu mỗi nút con có một nút cha trong cùng cây. Một sản phẩm vẫn có thể được tham chiếu từ nhiều nút mua sắm. Nếu một nút điều hướng được dùng lại ở nhiều nơi, cần gọi đúng đó là liên kết hoặc một cấu trúc điều hướng có nhiều quan hệ, không ép nó vào quy tắc cây một cha rồi phát sinh vòng lặp khó kiểm soát.

Thiết kế mẫu trong bài sử dụng **một phân loại quản trị chính trên mỗi sản phẩm** và **nhiều vị trí giới thiệu trên cửa hàng**. Đây là chính sách của ví dụ để dễ kiểm chứng. Nền tảng cho phép nhiều phân loại quản trị vẫn cần quy tắc ưu tiên, loại trừ và khử trùng khi áp chính sách; không được mặc định cộng quyền lợi theo số nhánh.

## 2. Chọn đơn vị phân loại và độ sâu có ý nghĩa

### 2.1. Phân loại sản phẩm, giữ hàng theo đơn vị bán

Phải chỉ rõ quan hệ giữa sản phẩm trình bày, biến thể có thể chọn và SKU được thực hiện. Ví dụ, sản phẩm “Cốc Mây” có hai biến thể đỏ và xanh, mỗi biến thể có mã hàng riêng. Cây có thể phân loại sản phẩm “Cốc Mây” một lần, rồi các biến thể kế thừa phân loại cho việc duyệt hàng. Tuy nhiên, một dòng đặt phải giữ đúng màu và đúng SKU, không giữ chung một lượng “Cốc thuộc ngành Đồ uống”.

Nếu một biến thể thực sự khác bản chất đến mức cần bộ thuộc tính hoặc hạn chế bán khác, cần quyết định tách sản phẩm hay cho phép ngoại lệ phân loại. Không tự mở ngoại lệ chỉ để đặt nó vào một menu quảng bá khác.

| Quyết định | Phạm vi phù hợp trong mô hình mẫu | Ví dụ kiểm chứng |
|---|---|---|
| Nhánh quản trị chính | Sản phẩm | Cốc Mây thuộc Cốc và ly, không phải mỗi màu thuộc một ngành |
| Vị trí trên trang mua sắm | Tham chiếu sản phẩm hoặc tập lựa chọn | Cùng Cốc Mây có trong Đồ uống và Quà tặng |
| Giá và điều kiện mua | Mặt hàng/chào bán, biến thể và bối cảnh khách | Cốc đỏ có giá và quyền dùng mã được kiểm tra khi chốt |
| Giữ hàng | SKU, kho và phân bổ cụ thể | Giữ một cốc đỏ tại kho Hà Nội |
| Trả và hoàn | Dòng đơn, phần lượng và thành phần tiền đã chốt | Trả một trong hai cốc đỏ, không hoàn cả nhánh Đồ uống |

### 2.2. Mỗi tầng cần giúp ra quyết định

Độ sâu không nên được chọn chỉ bằng quy tắc “mọi cây đều có ba tầng”. Một nhánh có thể cần thêm một tầng nếu khách thực sự phân biệt các loại hàng ở đó; nhánh khác ít sản phẩm có thể dừng sớm hơn. Cần kiểm tra khả năng tìm hàng và chi phí bảo trì thay vì cân bằng số tầng cho đẹp.

Một tầng hữu ích khi tên nhóm đủ rõ, các nhóm cùng cấp có tiêu chí phân biệt và nhánh giúp khách thu hẹp lựa chọn. `Đồ uống > Cốc và ly > Màu đỏ > 500 ml > Dưới 200.000` thường trộn loại hàng với thuộc tính thay đổi. Màu, dung tích và khoảng giá nên được xem xét làm bộ lọc, trừ khi có lý do thương mại cụ thể và quy tắc bảo trì rõ.

Nhánh `Khác` có thể dùng trong giai đoạn tiếp nhận nội bộ, nhưng không nên trở thành chỗ đổ lâu dài của hàng đã xuất bản. Cần chủ sở hữu, điều kiện xử lý và kết quả khi chưa có ngành phù hợp. Không tự đưa mọi mặt hàng chưa được phân loại ra cửa hàng dưới một nhánh khó hiểu.

### 2.3. Tên nhánh cần ổn định về nghĩa

Tên hiển thị dùng ngôn ngữ mà khách hoặc nhân viên hiểu; mã định danh phục vụ quan hệ và truy vết. Hai nhánh có thể cùng tên ở hai ngữ cảnh nhưng vẫn phải có mã khác nhau. Đổi tên “Đồ uống” thành “Dụng cụ uống” không được biến mã ngành cũ thành một ngành khác.

Không dùng nguyên đường dẫn chữ như `gia-dung/do-uong/coc` làm định danh duy nhất cho chính sách tài chính. Đường dẫn có thể đổi khi chuyển cha hoặc sửa cách diễn đạt. Nếu nó còn được dùng làm địa chỉ trang, cần có quy tắc chuyển hướng và xử lý liên kết cũ riêng, không lẫn với việc xác định ưu đãi của dòng đơn.

## 3. Đặc tả quan hệ, thuộc tính và hiệu lực của cây

### 3.1. Bộ thông tin quản trị tối thiểu

Bảng dưới mô tả ý nghĩa nghiệp vụ, không bắt buộc một lược đồ cơ sở dữ liệu cụ thể.

| Thông tin | Mục đích | Điều kiện cần rõ |
|---|---|---|
| Mã nút ổn định | Tham chiếu và truy vết | Không tái dùng cho một ngành có nghĩa khác |
| Tên và mô tả phạm vi | Giúp chọn đúng ngành | Nêu gồm/không gồm loại hàng nào nếu dễ nhầm |
| Mã cha trong cùng cây | Xác định đường phân cấp | Không trỏ chính nó, không tạo chu trình, không trỏ nút không tồn tại |
| Thứ tự hiển thị | Tổ chức menu | Không đồng nhất với độ ưu tiên của ưu đãi |
| Trạng thái và hiệu lực | Phân biệt bản nháp, đang dùng và lưu trữ | Có quy tắc cho cha chưa xuất bản nhưng con muốn hiển thị |
| Loại nút hoặc quyền gán hàng | Chặn gán sai cấp nếu cửa hàng yêu cầu | Ví dụ chỉ gán sản phẩm vào nút lá quản trị |
| Phạm vi thuộc tính | Xác định thông tin cần có cho mặt hàng | Kế thừa hoặc ghi đè phải có thứ tự rõ |
| Chủ sở hữu nội dung | Biết ai xử lý ngành và hàng bị bỏ sót | Quyền sửa nội dung khác quyền duyệt thay đổi giá/khuyến mãi |
| Phiên bản/bản hiệu lực | Đối chiếu thay đổi và giao dịch | Biết bản phân loại nào được dùng khi đánh giá quyền ưu đãi |

Trong mô hình mẫu, nút cha quản trị dùng để tổng hợp, sản phẩm được gán vào nút lá. Nếu một nút lá có hàng rồi được tách thành các nút con, phải có quy tắc chuyển các sản phẩm hiện có trước khi áp điều kiện “chỉ gán vào lá”. Không âm thầm làm hàng đang bán trở thành sai cấu trúc mà vẫn báo xuất bản thành công.

### 3.2. Các bất biến của cây

- Mỗi mã nút có tối đa một cha trong cây đang xét; nút gốc không có cha.
- Không có chu trình, kể cả chuyển cả một nhánh xuống một nút con của chính nó.
- Mọi quan hệ cha–con đều cùng phạm vi cây và phiên bản được phép tham chiếu.
- Mọi sản phẩm được xuất bản có phân loại hợp lệ theo chính sách cửa hàng; ngoại lệ phải được nhận diện, không tự gán đoán.
- Đếm hàng ở nút cha dựa trên tập hàng phân biệt trong phạm vi đã định, không cộng lặp cùng sản phẩm xuất hiện ở nhiều vị trí mua sắm.
- Một thay đổi tên, thứ tự hoặc vị trí giới thiệu không tự thay mã SKU, số tồn, số lượng đặt hoặc tiền hoàn.

Các bất biến này phải được kiểm tra trên kết quả thay đổi tổng thể. Nếu thao tác chuyển nhánh gồm nhiều bước, không cho khách nhìn thấy một trạng thái trung gian trong đó một nửa sản phẩm mất cha hoặc được áp hai bộ quy tắc không tương thích.

### 3.3. Trạng thái nút và trạng thái bán là hai quyết định

Ẩn một nhánh khỏi menu có thể chỉ là thay đổi điều hướng, hoặc có thể là ngừng bán toàn bộ hàng trong nhánh nếu cửa hàng quy định như vậy. Hai cách tạo kết quả khác nhau cho khách đã có giỏ và người đang mở đường dẫn trực tiếp.

Chính sách mẫu của bài:

- Nhánh mua sắm bị ẩn không còn là lối duyệt công khai.
- Ẩn nhánh **không tự ngừng bán** sản phẩm vẫn có hiệu lực bán. Khách có đường dẫn hợp lệ hoặc giỏ cũ vẫn phải được kiểm tra điều kiện bán hiện tại khi chốt.
- Muốn ngừng bán phải dùng quyết định trạng thái bán của sản phẩm/chào bán. Giỏ chưa chốt phải nhận kết quả thay đổi rõ; đơn đã chấp nhận phải đi theo quy trình thực hiện hoặc xử lý không đáp ứng cam kết.
- Lưu trữ nút quản trị có sản phẩm đang gán hoặc còn nút con bị chặn cho đến khi có phương án chuyển hợp lệ. Không xóa cứng mã mà giao dịch hoặc chính sách lịch sử còn cần truy vết.

Nếu dự án chọn chính sách khác, cần mô tả lại các ca này và các thông báo cho khách tương ứng. Không để trạng thái `Ẩn` mang nhiều nghĩa tùy màn hình.

## 4. Tách ngành hàng khỏi những chiều mua sắm khác

### 4.1. Bộ sưu tập không được nhân bản mặt hàng

Cửa hàng có thể giới thiệu một bình giữ nhiệt trong ba trang. Mỗi vị trí phải tham chiếu cùng sản phẩm và cùng lựa chọn bán, hoặc chỉ rõ chào bán khác nếu thực sự có bên bán/điều kiện khác. Thêm bình từ trang Đồ uống rồi thêm tiếp từ trang Quà tặng phải xử lý theo quy tắc dòng giỏ đã chọn: cộng lượng hoặc cập nhật lựa chọn, không tự tạo một định danh hàng mới để dùng được ưu đãi thêm lần nữa.

Cần phân biệt hai phép đếm:

- **Số vị trí giới thiệu:** một sản phẩm có thể tạo nhiều lượt xuất hiện.
- **Số sản phẩm/SKU phân biệt:** dùng để đánh giá độ phủ danh mục hoặc lượng hàng thực, phải nêu rõ đơn vị đếm.

Số lượng khả dụng vẫn đến từ đúng nguồn hàng. Hai trang cùng ghi “còn 1” không phải có hai chiếc để cam kết bán.

### 4.2. Thuộc tính và bộ lọc có phạm vi

Nhóm cốc có thể cần dung tích, vật liệu và khả năng dùng với máy rửa. Nhóm đĩa cần đường kính và vật liệu. Thuộc tính “dung tích” không nên xuất hiện như điều kiện bắt buộc không có nghĩa cho mọi mặt hàng ở toàn ngành Gia dụng.

Khi chuyển ngành, cần xác định:

1. Thuộc tính nào còn hợp lệ hoặc được giữ làm thông tin lịch sử?
2. Thuộc tính mới nào bắt buộc trước khi mặt hàng tiếp tục xuất bản?
3. Bộ lọc hiện có trên trang đích có thể dùng giá trị đó không, hay cần chuẩn hóa đơn vị?
4. Các lựa chọn khách đã chốt còn được giải thích bằng bản thông tin cũ ra sao?

Ví dụ, chuyển một bình sang nhánh mới không được làm mất “màu đỏ” trên dòng đơn cũ. Nhưng giá trị thuộc tính không phù hợp trên bản danh mục mới cần được xử lý trước xuất bản, thay vì tự bịa một giá trị mặc định để qua kiểm tra.

### 4.3. Nhãn nhà bán, thương hiệu và kho không nên bị trộn vào cây loại hàng

Thương hiệu giúp khách chọn theo hãng; nhà bán xác định chào bán và trách nhiệm; kho xác định phạm vi thực hiện. Nếu mọi kho hoặc nhà bán đều được tạo thành ngành con, một sản phẩm có thể phải nhân bản cấu trúc chỉ để tồn tại ở nhiều nơi. Khi đó chuyển hàng giữa kho dễ bị hiểu nhầm thành chuyển ngành và thay quyền dùng mã.

Có thể cung cấp bộ lọc nhà bán, trang thương hiệu hoặc khu vực mua hàng riêng. Các lối đó vẫn phải nối về đúng chào bán và SKU trên dòng giỏ, có chính sách cho vùng giao và nguồn tồn cụ thể.

## 5. Làm rõ tác động của ngành hàng tới giá và quyền lợi

### 5.1. Viết điều kiện ưu đãi bằng phạm vi xác định

Quy tắc “giảm 10% Đồ uống” còn thiếu ít nhất các quyết định sau:

| Câu hỏi | Lựa chọn mẫu trong bài |
|---|---|
| Tham chiếu tên hay mã? | Mã quản trị `CAT-DRINK`, không dựa vào tên menu |
| Có gồm con/cháu? | Có, toàn bộ hậu duệ có hiệu lực của bản phân loại đang được dùng |
| Sản phẩm ở thêm bộ sưu tập Quà tặng có thêm lượt giảm? | Không; mỗi dòng/đơn vị đủ điều kiện chỉ được tính một lần cho quy tắc đó |
| Có ngoại lệ? | Phải có danh sách loại trừ hoặc điều kiện cụ thể nếu kinh doanh yêu cầu; ví dụ chính không có loại trừ |
| Thời điểm đánh giá? | Kiểm tra lại khi khách xác nhận chốt; giữ căn cứ kết quả trên giao dịch đã chấp nhận |
| Có cộng mã toàn giỏ? | Có trong ví dụ, nhưng theo thứ tự và nền tính đã công bố |
| Đổi phân loại sau khi đặt có tính lại ưu đãi đơn cũ? | Không, trừ khi có một nghiệp vụ điều chỉnh riêng được chấp nhận |

Nếu một mặt hàng có thể khớp hai ngành được khuyến mãi, cần biết đó là hai quy tắc cộng dồn, lựa chọn tốt hơn hay một quyền lợi dùng một lần. Không lấy số quan hệ gán ngành làm số lần được giảm.

### 5.2. Khi cây thay đổi trong lúc khách đang chốt

Một giỏ vừa hiển thị tổng tiền theo bản cây cũ không bảo đảm tổng đó vẫn có thể được chấp nhận sau thay đổi. Phải chốt chính sách: bảo đảm báo giá trong thời hạn xác định hay tính lại theo bản có hiệu lực tại lúc xác nhận. Trong bài, bản tính được kiểm tra lại trước khi chấp nhận; chênh lệch phải được khách thấy và xác nhận, không âm thầm thu số tiền mới.

```mermaid
flowchart TD
    A["Nhân viên đề nghị thay đổi cây"] --> B["Xác định nút, sản phẩm và phiên bản bị ảnh hưởng"]
    B --> C["Kiểm tra cha con, thuộc tính và phạm vi chính sách"]
    C --> D{"Cấu trúc và điều kiện xuất bản hợp lệ?"}
    D -->|Không| E["Từ chối hoặc giữ bản nháp kèm lý do"]
    D -->|Có| F["Duyệt và đưa bản mới vào hiệu lực"]
    F --> G["Giỏ chưa chốt được đánh giá lại khi xác nhận"]
    G --> H{"Giá hoặc điều kiện đã thay đổi?"}
    H -->|Có| I["Khách xem và xác nhận bộ điều kiện mới"]
    H -->|Không| J["Kiểm tra và giữ đúng SKU tại kho"]
    I --> J
    J --> K["Chấp nhận dòng đơn với căn cứ giá đã chốt"]
    K --> L["Thực hiện và hậu mãi theo giao dịch gốc"]
```

Sơ đồ chỉ ra cổng quyết định nghiệp vụ, không yêu cầu một trình tự triển khai kỹ thuật duy nhất. Nếu có bảo đảm báo giá, nhánh đánh giá lại phải tôn trọng hiệu lực bảo đảm đó thay vì luôn thay bằng bản cây mới.

### 5.3. Ngành hàng không phải khóa giữ tồn

Khi hai khách mua bình cuối từ hai trang ngành khác nhau, cả hai yêu cầu phải tranh cùng tài nguyên SKU/kho theo quy tắc giữ hàng. Thêm một nhánh hoặc đổi một sản phẩm sang nhánh mới không được tăng lượng khả dụng. Khi khách gửi lại cùng yêu cầu đặt, kết quả phải nối về giao dịch gốc, không đánh giá nó thành một lần mua độc lập chỉ vì đường dẫn trang đã khác.

Giữ hàng thất bại có thể làm thay đổi giỏ, mức miễn phí giao hoặc ngưỡng ưu đãi. Cần đưa ra kết quả chốt toàn giỏ hay chốt một phần theo chính sách. Không coi việc danh mục còn hiển thị sản phẩm là bằng chứng đã giữ được hàng cho đơn này.

### 5.4. Căn cứ hậu mãi phải theo dòng đã chốt

Để giải thích tiền hoàn khi sản phẩm đổi ngành, giao dịch cần truy được đúng phiên bản chính sách, mặt hàng, lượng và phần ưu đãi đã phân bổ. Không bắt buộc sao chép toàn cây vào mỗi đơn, nhưng phải đủ chứng cứ xác định vì sao dòng được hoặc không được hưởng ưu đãi tại lúc chốt.

Khi trả một phần, dùng tiền thực trả của phần lượng được chấp nhận theo chính sách. Kiểm tra cả lượng và tiền đã dành cho yêu cầu trả/hoàn đang xử lý, không chỉ những lần đã hoàn tất. Việc một danh mục mới hiển thị sản phẩm dưới tên ngành khác không cấp thêm quyền trả, không xóa khoản hoàn đang chờ và không cho phép hoàn lặp một đơn vị hàng.

## 6. Ví dụ hoàn chỉnh: một cây quản trị, nhiều lối mua và một lần trả

### 6.1. Dữ kiện cửa hàng Mộc

Các dữ kiện và chính sách dưới đây là giả định phục vụ học tập. Giá đã là mức phải trả cho ví dụ, không cộng thêm thuế hoặc khoản phí ngoài những khoản nêu rõ.

**Cây quản trị bản V7:**

```text
CAT-HOME: Đồ gia dụng
├── CAT-DRINK: Đồ uống
│   ├── CAT-CUP: Cốc và ly
│   └── CAT-BOTTLE: Bình giữ nhiệt
└── CAT-TABLE: Đồ dùng bàn ăn
    └── CAT-PLATE: Đĩa
```

Mỗi sản phẩm có đúng một ngành quản trị chính ở nút lá. Mỗi nút cha chỉ tổng hợp phạm vi; không giữ hàng hoặc có giá bán riêng.

| Sản phẩm | SKU bán trong ca | Ngành chính | Vị trí giới thiệu trên cửa hàng | Giá/đơn vị | Khả dụng trước ca |
|---|---|---|---|---:|---:|
| Cốc Mây đỏ | CUP-RED | CAT-CUP | Đồ uống; Quà tặng | 200.000 | 5 chiếc ở K-HN |
| Bình giữ nhiệt An | BOTTLE-AN | CAT-BOTTLE | Đồ uống; Đi làm | 300.000 | 1 chiếc ở K-HN |
| Đĩa Gốm trắng | PLATE-WHITE | CAT-PLATE | Bàn ăn; Quà tặng | 250.000 | 3 chiếc ở K-HCM |

Các vị trí Quà tặng và Đi làm là lối giới thiệu, không thay ngành chính. Nếu trang Quà tặng có cả cốc và đĩa, bộ lọc hoặc nội dung cần giúp khách phân biệt loại hàng; không gán tất cả thành cùng một loại quản trị.

**Chính sách tính tiền của ca thành công:**

- Quy tắc P-DRINK giảm 10% tiền hàng có ngành chính thuộc `CAT-DRINK` hoặc hậu duệ tại lúc chốt. Trong V7, cốc và bình đều đủ điều kiện; đĩa không đủ điều kiện.
- Mã CART10 giảm tiếp 10% toàn bộ tiền hàng sau P-DRINK nếu nền đó đạt ít nhất 800.000 đồng. Cho phép cộng theo đúng thứ tự này, không áp lên phí giao.
- Phí giao cho hai kho là 40.000 đồng tổng cộng. Không hoàn phí giao trong nhánh trả sau giao của ví dụ.
- Không tính lại ưu đãi của phần hàng còn giữ khi chấp nhận trả một phần trong ca này; không phát hành lại mã.
- Một lần chốt có thể tạo nhiều phần thực hiện theo kho, nhưng chỉ một giao dịch đặt gốc cho cùng mã yêu cầu và cùng nội dung.

### 6.2. Bản tính của giỏ đã chốt

Khách chọn 2 cốc đỏ, 1 bình và 1 đĩa. Việc cốc có trong hai vị trí mua sắm không làm số lượng 2 trở thành 4.

| Dòng | Tiền hàng trước giảm | Giảm P-DRINK | Sau giảm ngành | Giảm CART10 phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| L1: 2 CUP-RED | 400.000 | 40.000 | 360.000 | 36.000 | 324.000 |
| L2: 1 BOTTLE-AN | 300.000 | 30.000 | 270.000 | 27.000 | 243.000 |
| L3: 1 PLATE-WHITE | 250.000 | 0 | 250.000 | 25.000 | 225.000 |
| **Tổng** | **950.000** | **70.000** | **880.000** | **88.000** | **792.000** |

Nền sau giảm ngành 880.000 đồng đạt ngưỡng 800.000, nên CART10 hợp lệ. Tổng phải trả là **832.000 đồng**, gồm 792.000 tiền hàng và 40.000 phí giao. Mỗi cốc có 20.000 giảm ngành và 18.000 giảm CART10, còn **162.000 đồng tiền hàng thực trả**.

Đầu ra tối thiểu của hồ sơ giá:

| Thành phần | Kết quả cần truy được |
|---|---|
| Bản phân loại đã đánh giá | V7; L1 thuộc CAT-CUP, L2 thuộc CAT-BOTTLE, L3 thuộc CAT-PLATE |
| Phạm vi ưu đãi ngành | P-DRINK gồm hậu duệ CAT-DRINK; L1/L2 khớp một lần, L3 không khớp |
| Mã toàn giỏ | CART10, nền 880.000, giảm 88.000, phân bổ 36.000/27.000/25.000 |
| Phí không thuộc nền giảm | 40.000 đồng |
| Sản phẩm được giữ | 2 CUP-RED và 1 BOTTLE-AN ở K-HN; 1 PLATE-WHITE ở K-HCM |
| Căn cứ hoàn từng cốc | 162.000 đồng trên một đơn vị L1 theo chính sách đã chốt |

### 6.3. Nhật ký đầu-cuối và thay đổi danh mục sau mua

| Mốc | Kết quả nghiệp vụ | Bằng chứng/phạm vi cần giữ |
|---|---|---|
| M1: duyệt hàng | Khách thấy cốc qua Quà tặng, bình qua Đi làm, đĩa qua Bàn ăn | Các vị trí cùng tham chiếu đúng sản phẩm/SKU, không tự tạo dòng tài chính mới |
| M2: xác nhận giỏ | Khách chấp nhận ba dòng và tổng 832.000 đồng | Bản giỏ, bản tính V7 và điều kiện của hai ưu đãi |
| M3: giữ hàng | Giữ được 2 cốc, chiếc bình cuối và 1 đĩa | Phân bổ đúng SKU/kho, không giữ theo tên trang |
| M4: tạo đơn và thu tiền | Một đơn gốc được chấp nhận, đã thu 832.000 đồng sau xác nhận tiền hợp lệ | Mã yêu cầu đặt R-MOC và giao dịch thu, có xử lý gửi lại |
| M5: giao hàng | K-HN và K-HCM giao đúng phần lượng, khách nhận đủ | Dòng và số lượng trong từng phần thực hiện; không suy đủ đơn từ một kiện |
| M6: sửa danh mục | V8 chuyển bình sang nhánh quản trị mới, ngoài CAT-DRINK; cửa hàng đổi tên một menu | Bản cây mới có hiệu lực cho giao dịch mới, giữ được liên hệ lịch sử của đơn V7 |
| M7: nhận trả | Khách được chấp nhận trả 1 trong 2 cốc đỏ | L1, phần lượng 1, căn cứ tiền hàng 162.000 đồng; không đổi L2/L3 |
| M8: thực hiện hoàn | Hoàn 162.000 đồng đúng một lần, chỉ ghi đã hoàn khi có xác nhận | Mã yêu cầu trả/hoàn và khoản thu gốc; gửi lại không tạo lần hoàn mới |

Sau khi hoàn thành, thực chi của khách là **670.000 đồng**. Đối chiếu độc lập: cốc giữ lại 162.000 + bình 243.000 + đĩa 225.000 + phí giao 40.000 = 670.000 đồng.

V8 không biến tiền bình của đơn cũ từ 243.000 thành một giá khác. Bài này cũng không coi khoản thu ròng là doanh thu kế toán: nó chỉ đối chiếu tiền khách đã trả và đã được hoàn trong phạm vi tình huống.

### 6.4. Những lựa chọn thiết kế cần giải thích khi bàn giao

1. **Một phân loại quản trị chính, nhiều vị trí mua sắm:** nhân viên biết nơi chịu trách nhiệm sản phẩm, khách vẫn có nhiều lối tìm. Tập quan hệ giới thiệu không làm nhân SKU hoặc quyền hưởng P-DRINK.
2. **Mã nút tách khỏi tên và đường dẫn:** đổi tên hoặc chuyển cha vẫn xác định được bản phân loại đã dùng. Không phải duy trì nguyên cấu trúc menu cũ chỉ để tính một khoản hoàn.
3. **Đánh giá ưu đãi ở cấp dòng và lưu kết quả phân bổ:** hồ sơ giải thích được vì sao L3 không có giảm ngành nhưng có giảm toàn giỏ, và vì sao một cốc hoàn 162.000 đồng.
4. **Giữ tồn theo SKU/kho:** chiếc bình hiện ở hai trang vẫn chỉ có một lượng khả dụng. Danh mục giúp tìm hàng nhưng không phải sổ phân bổ hàng.
5. **Phân biệt bản trước chốt và bản sau chốt:** giỏ chưa được chấp nhận phải xử lý thay đổi điều kiện; đơn đã chấp nhận giữ đúng cam kết và hậu mãi gốc.

### 6.5. Các nhánh ngoại lệ độc lập

**Nhánh A: cây đổi trước khi khách xác nhận.** Nếu V8 đã có hiệu lực và bình không còn thuộc phạm vi P-DRINK, cùng giỏ sẽ chỉ giảm ngành cho cốc 40.000 đồng. Nền sau giảm ngành là 910.000; CART10 giảm 91.000; tiền hàng còn 819.000; cộng phí giao 40.000 thành **859.000 đồng**. Theo chính sách tính lại trước chốt của ca, khách phải xem và xác nhận tổng mới, tăng 27.000 đồng. Không sử dụng sự đồng ý với 832.000 làm quyền thu 859.000.

**Nhánh B: hai người mua chiếc bình cuối.** Một người vào từ Đồ uống, người kia vào từ Đi làm. Chỉ một phân bổ có thể giữ bình. Nếu giỏ được chốt toàn bộ hoặc không, người thua phải nhận kết quả không đáp ứng; phần cốc/đĩa đã giữ tạm phải xử lý giải phóng đúng quy tắc. Không tạo thêm bình do hai lối điều hướng.

**Nhánh C: chuyển nhánh gây chu trình hoặc thiếu thuộc tính.** Đề nghị chuyển CAT-DRINK xuống CAT-CUP bị từ chối vì CAT-CUP đang là hậu duệ. Đề nghị chuyển sản phẩm sang ngành mới cần một thuộc tính bắt buộc chưa có phải ở trạng thái chưa đủ điều kiện xuất bản theo chính sách; không tự điền một giá trị không có bằng chứng.

**Nhánh D: nhận lặp yêu cầu hoàn.** Một cốc đã được dành cho yêu cầu trả/hoàn đang xử lý không thể đồng thời được cấp quyền hoàn thêm cho cùng đơn vị chỉ vì yêu cầu mới mang mã khác. Hệ thống phải đối chiếu phần lượng và tiền còn có thể xử lý. Kết quả nhận lại của cùng yêu cầu không tăng số tiền hoàn.

Các nhánh là ca kiểm thử riêng. Không cộng kết quả 859.000 của nhánh A vào luồng đã thu 832.000, cũng không tự cho khách hưởng đồng thời cả hai bản điều kiện.

## 7. Tiêu chí nghiệm thu cho cây và tác động giao dịch

### AC1: chặn vòng lặp khi chuyển nhánh

**Given** CAT-CUP đang là con của CAT-DRINK, **When** người có quyền đề nghị đặt CAT-DRINK dưới CAT-CUP, **Then** thay đổi bị từ chối với lý do cấu trúc; bản đang xuất bản và các quan hệ sản phẩm vẫn nguyên vẹn, không áp một phần thao tác.

### AC2: một sản phẩm ở nhiều trang vẫn là một phạm vi hàng

**Given** BOTTLE-AN chỉ còn 1 chiếc khả dụng tại K-HN nhưng có trên hai trang, **When** hai khách gửi yêu cầu mua độc lập, **Then** tổng giữ hợp lệ không vượt 1; trang giới thiệu không tạo thêm nguồn tồn và kết quả giữ thất bại được phản ánh đúng cho giỏ liên quan.

### AC3: ưu đãi không bị nhân theo số vị trí xuất hiện

**Given** CUP-RED nằm trong ngành CAT-CUP và được giới thiệu ở Quà tặng, **When** tính P-DRINK cho dòng 2 cốc giá 400.000, **Then** giảm ngành là 40.000 đồng một lần, không phải 80.000; vị trí Quà tặng không tạo thêm một bản sao của dòng.

### AC4: thay đổi cây trước chốt được xác nhận lại

**Given** khách xem tổng 832.000 theo V7 nhưng chưa được chấp nhận đơn, **When** V8 loại bình khỏi phạm vi P-DRINK và tính lại theo chính sách ví dụ, **Then** bản tính mới là 859.000; khách nhận lý do thay đổi và phải xác nhận điều kiện mới trước khi phát sinh cam kết theo mức tiền đó.

### AC5: thay đổi cây sau chốt không sửa tiền hoàn cũ

**Given** đơn đã thu 832.000 theo V7 và đã giao đủ, **When** cây chuyển sang V8 rồi khách được chấp nhận trả một cốc, **Then** tiền hàng hoàn là 162.000 đồng theo phân bổ đã chốt; không dùng giá hoặc quan hệ ngành hiện tại để tính lại quyền lợi của đơn.

### AC6: ẩn menu có hiệu lực đúng phạm vi

**Given** cửa hàng áp chính sách ẩn nhánh không tự ngừng bán, **When** ẩn một nhánh giới thiệu chứa cốc, **Then** khách không duyệt qua nhánh đó nữa; sản phẩm vẫn giữ trạng thái bán hiện tại, và giỏ cũ được kiểm tra điều kiện bán khi xác nhận thay vì tự bị hủy chỉ vì menu đổi.

### AC7: gửi lại yêu cầu đặt sau đổi đường dẫn

**Given** R-MOC đã tạo đơn theo V7, **When** khách mở lại cùng sản phẩm qua đường dẫn khác rồi gửi lại R-MOC với nội dung giao dịch không đổi, **Then** hệ thống trả giao dịch/kết quả gốc; không tạo thêm đơn, giữ thêm chiếc bình hoặc thu thêm 832.000. Cùng mã nhưng nội dung thay đổi phải được nhận diện là xung đột, không âm thầm sửa đơn gốc.

### AC8: gán lại ngành không làm mất lịch sử hoặc bỏ sót hàng

**Given** một ngành lá đang có sản phẩm và cần tách thành hai ngành con, **When** áp quy tắc mới chỉ cho phép gán hàng vào lá, **Then** xuất bản chỉ thành công sau khi toàn bộ sản phẩm liên quan có ánh xạ hợp lệ hoặc ngoại lệ được phép; không mất sản phẩm khỏi phạm vi quản trị và vẫn truy được phân loại của giao dịch trước đó.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong mua sắm và quản trị | Cách sửa cụ thể |
|---|---|---|
| Tạo ngành con cho mọi màu, cỡ, kho và khoảng giá | Cây phình nhanh, khách đi quá nhiều tầng, cùng hàng bị quản lý nhiều bản | Tách loại hàng khỏi thuộc tính lọc, nguồn thực hiện và các lối giới thiệu |
| Dùng tên hoặc chuỗi đường dẫn làm khóa của ưu đãi | Đổi tên/chuyển nhánh có thể đổi quyền giảm sai hoặc không giải thích được đơn cũ | Tham chiếu mã ổn định, phiên bản và lưu căn cứ đánh giá theo dòng |
| Cộng số sản phẩm của mọi nút con mà không khử trùng | Một hàng nhiều vị trí bị đếm nhiều lần, báo cáo độ phủ sai | Chọn rõ đơn vị đếm và tổng hợp tập sản phẩm/SKU phân biệt |
| Tạo bản sao SKU để sản phẩm xuất hiện trên một menu khác | Tồn và giữ hàng bị chia sai, có thể bán vượt chiếc cuối | Dùng quan hệ giới thiệu đến cùng định danh bán được và nguồn tồn |
| Chuyển sản phẩm sang ngành mới rồi áp lại ưu đãi cho toàn bộ đơn cũ | Hoàn thiếu hoặc quá tiền thực trả, thay đổi cam kết đã chấp nhận | Đối chiếu bản chốt giá và phân bổ lịch sử; điều chỉnh riêng nếu có nghiệp vụ được phép |
| Cho nút con xuất bản dưới cha chưa hợp lệ mà không có chính sách | Có trang có URL nhưng khách không tìm được hoặc nhánh hiển thị nửa vời | Quy định hiệu lực cha–con và kiểm tra kết quả xuất bản toàn nhánh |
| Dùng một trạng thái Ẩn để vừa gỡ menu vừa hủy bán | Giỏ đang mua và đơn đã chốt bị tác động ngoài ý muốn | Tách hiển thị điều hướng, hiệu lực bán và xử lý nghĩa vụ của đơn |
| Giao nhân viên sửa cây nhưng không xem phạm vi khuyến mãi kế thừa | Thay đổi nội dung gây đổi tiền khách trả mà không được duyệt | Có xem trước hàng/quy tắc bị ảnh hưởng và quyền phê duyệt phù hợp trước hiệu lực |

Khi rà một lỗi, phải chỉ ra dòng hoặc phần lượng nào có thể sai và tiền/hàng/quyền lợi bị ảnh hưởng. Nhận xét chung như “cây khó dùng” chưa đủ để bàn giao điều kiện nghiệm thu.

## Bài thực hành

### Bài 1: tách loại hàng khỏi lối tìm

Cửa hàng có sản phẩm “Bình Giữ 500” gồm hai màu dùng hai SKU, thuộc loại bình giữ nhiệt. Khách cần tìm qua Đồ uống, Đi làm và Quà tặng; nhân viên còn muốn lọc theo kho, màu và dung tích. Chính sách quản trị là một ngành chính ở nút lá cho mỗi sản phẩm. Hãy đề xuất: một đường phân loại chính, ba vị trí giới thiệu phù hợp và các thuộc tính/bộ lọc cần tách ra. Nêu đơn vị giữ hàng khi hai khách tranh chiếc màu xanh cuối cùng.

### Bài 2: tính tiền khi khớp nhiều trang

Giỏ có 3 cốc X giá 150.000 đồng/chiếc và 1 đĩa Y giá 200.000 đồng. Cốc thuộc hậu duệ CAT-DRINK, đồng thời có trong bộ sưu tập Quà tặng; đĩa chỉ thuộc Bàn ăn. P-DRINK giảm 10% tiền cốc một lần. Mã ORDER5 giảm tiếp 5% tiền hàng sau P-DRINK nếu nền đạt ít nhất 600.000 đồng. Phí giao 25.000 đồng không được giảm; cho phép cộng hai ưu đãi theo thứ tự đã nêu. Các cốc cùng điều kiện nên chia đều phần giảm của dòng. Hãy tính tổng phải trả và tiền hàng được hoàn khi trả đúng một cốc sau khi đã giao, giả định không thu hồi ưu đãi của hàng giữ lại và không hoàn phí giao.

### Bài 3: viết kết quả khi chuyển ngành ở hai thời điểm

Dòng Z giá 400.000 đồng đã hiển thị tổng 380.000 đồng gồm giảm ngành 40.000 và phí giao 20.000. Cửa hàng không bảo đảm báo giá trước chấp nhận đơn. Sau đó Z chuyển ra khỏi phạm vi ưu đãi, giá niêm yết và phí giao không đổi. Xét hai ca độc lập: A chưa gửi xác nhận chốt; B đã được chấp nhận và đã thu 380.000 trước thay đổi, nay đủ điều kiện hủy toàn bộ trước giao. Với B, chính sách hoàn đủ tiền đã thu khi hủy trước giao. Hãy chỉ ra tổng cần xác nhận ở A, khoản hoàn ở B, chứng cứ cần lưu và một tiêu chí chống tạo lại đơn khi khách gửi lại yêu cầu cũ.

### Bài 4: bàn giao cây mới khi một khoản hoàn còn đang xử lý

Trong bản V10, cây quản trị là `CAT-ROOT > CAT-DRINK > CAT-CUP`; `CAT-GIFT` là một nhánh khác trực tiếp dưới gốc, nằm ngoài CAT-DRINK. Sản phẩm cốc C có một SKU C-RED, được gán chính vào CAT-CUP và được giới thiệu thêm ở trang Quà tặng. C có giá 200.000 đồng/chiếc. Quy tắc P10 giảm 10% tiền hàng thuộc hậu duệ CAT-DRINK, tính một lần, không có ưu đãi khác. Phí giao 20.000 đồng không giảm. Một đơn O-C đã được chấp nhận và đã thu đủ tiền cho 2 cốc theo V10, sau đó khách nhận đủ hàng.

Bản V11 chuyển CAT-CUP sang dưới CAT-GIFT và đã có hiệu lực cho giao dịch mới. Chính sách cửa hàng không tính lại ưu đãi của đơn đã chốt; khi chấp nhận trả sau giao, hoàn tiền hàng thực trả của đơn vị, không hoàn phí giao. R1 đã được duyệt trả đúng chiếc cốc thứ nhất và đã dành phần lượng cùng khoản hoàn của chiếc đó, nhưng cổng tiền chưa xác nhận hoàn xong. Khách gửi R1 lần nữa, rồi gửi R2 có mã khác nhưng vẫn chỉ đích danh chiếc thứ nhất. Chiếc thứ hai chưa nằm trong yêu cầu trả nào. Xét riêng đề nghị chuyển CAT-GIFT xuống dưới CAT-CUP sau khi V11 đã có hiệu lực.

Hãy bàn giao: (a) bảng tiền của đơn O-C và của một giỏ mới cũng mua 2 cốc sau V11; (b) phần lượng và tiền còn mở khi R1 đang chờ, kết quả khi R1 được xác nhận hoàn thành, cùng cách xử lý hai lần gửi thêm; (c) kết quả đề nghị chuyển nhánh và lý do; (d) ba tiêu chí Given–When–Then cho xuất bản cây, hoàn chồng phần lượng và gửi lại yêu cầu đặt gốc. Không cộng giỏ mới vào đơn O-C và không coi số tiền đang chờ là đã hoàn.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.** Đường chính có thể là `Gia dụng > Đồ uống > Bình giữ nhiệt`; các vị trí Đồ uống, Đi làm, Quà tặng tham chiếu cùng sản phẩm. Màu và dung tích là thuộc tính lựa chọn/lọc; kho là nguồn thực hiện hoặc điều kiện khả dụng theo thiết kế, không cần tạo ngành cho mỗi kho. Giữ hàng phải gắn SKU màu xanh và kho được chọn. Hai trang hiển thị cùng chiếc cuối không tạo hai lượng khả dụng. Lựa chọn tên cây khác vẫn hợp lệ nếu giữ đúng sự tách biệt và quy tắc một phân loại chính.

**Bài 2.** Tiền trước giảm là `3 × 150.000 + 200.000 = 650.000`. Giảm ngành cho cốc 45.000, nền tiếp theo **605.000 đồng**, đạt ngưỡng 600.000. ORDER5 giảm 30.250; tiền hàng còn **574.750**; tổng phải trả gồm phí giao là **599.750 đồng**. Sau giảm ngành, mỗi cốc có nền 135.000; giảm ORDER5 là 6.750 trên mỗi cốc, nên tiền hàng thực trả mỗi cốc là **128.250 đồng**. Đĩa giảm ORDER5 10.000, còn 190.000; đối chiếu `3 × 128.250 + 190.000 + 25.000 = 599.750`. Hoàn một cốc 128.250, không phải 150.000 hay một phần ba tổng đơn. Bộ sưu tập Quà tặng không tạo lượt P-DRINK thứ hai.

**Bài 3.** Ca A có tổng mới **420.000 đồng** = 400.000 + 20.000; khách phải được xem và xác nhận, không thu số mới dựa trên bản xem cũ 380.000. Ca B hoàn đủ **380.000 đồng** theo chính sách hủy trước giao đã nêu; chuyển ngành sau chốt không biến khoản đã thu thành 420.000 hoặc tiền hàng hoàn thành 400.000 cộng thêm ngoài mức đã thu. Cần giữ bản tính, ngành/chính sách đã đánh giá, thời điểm chấp nhận, giao dịch thu và yêu cầu hủy/hoàn. Tiêu chí gửi lại: cùng mã yêu cầu đã được tiếp nhận và cùng nội dung phải trả giao dịch/kết quả gốc, không sinh đơn, lượng giữ hoặc lần thu/hoàn độc lập; cùng mã khác nội dung phải báo xung đột theo hợp đồng nghiệp vụ.

**Bài 4.** Bảng tiền cần tách hai bối cảnh:

| Phạm vi | Giá trước giảm | P10 | Phí giao | Tổng phải trả/đã thu |
|---|---:|---:|---:|---:|
| O-C chấp nhận theo V10 | 400.000 | 40.000 | 20.000 | Đã thu 380.000 |
| Giỏ mới đánh giá theo V11 | 400.000 | 0 | 20.000 | Cần xác nhận 420.000, chưa có bằng chứng thu |

CAT-CUP ở V11 không còn là hậu duệ CAT-DRINK nên giỏ mới mất P10. Trang Quà tặng chỉ là vị trí giới thiệu, không cấp lại ưu đãi. O-C vẫn có tiền hàng thực trả **180.000 đồng/cốc** theo bản chốt V10.

Khi R1 đang xử lý: 1 cốc đã dành cho yêu cầu trả, **180.000 đồng đang chờ hoàn**, hoàn thành công 0, tiền thu ròng hiện tại vẫn **380.000 đồng**. Chiếc còn lại chưa được dành cho yêu cầu nào; nếu sau này đáp ứng điều kiện trả thì còn tối đa 1 cốc và 180.000 đồng tiền hàng có thể xem xét riêng. Không hiểu “còn có thể xem xét” là đã duyệt trả chiếc thứ hai. Sau xác nhận R1 hoàn thành một lần, tổng đã hoàn là **180.000**, tiền thu ròng còn **200.000 đồng** = 180.000 tiền cốc giữ lại + 20.000 phí giao. Khoản chờ của R1 về 0.

Gửi lại R1 trả tiến độ/kết quả hiện có, không tạo khoản hoàn mới. R2 khác mã nhưng cùng chiếc đã dành cho R1 phải được nhận diện chồng phạm vi và không cấp thêm lượng hoặc tiền; không cấm khách tạo một yêu cầu hợp lệ riêng cho chiếc thứ hai chỉ vì dòng đã có một lần hoàn. Đề nghị đặt CAT-GIFT dưới CAT-CUP bị từ chối vì ở V11 CAT-CUP đang là con của CAT-GIFT: nó tạo chu trình, không phải một cách bổ sung lối mua sắm.

Ba tiêu chí có thể dùng:

1. **Given** CAT-CUP là con CAT-GIFT ở V11, **When** đề nghị đặt CAT-GIFT dưới CAT-CUP, **Then** từ chối thay đổi tổng thể; V11 và quan hệ sản phẩm vẫn hợp lệ, không xuất bản nửa thao tác.
2. **Given** R1 đã dành chiếc thứ nhất và 180.000 đồng nhưng chưa hoàn xong, **When** R1 gửi lại hoặc R2 xin hoàn cùng chiếc, **Then** chỉ một nghĩa vụ hoàn cho phần lượng đó tồn tại; không báo đã hoàn khi chưa có xác nhận và không trừ nhầm quyền của chiếc thứ hai.
3. **Given** yêu cầu đặt gốc đã được chấp nhận theo V10, **When** gửi lại cùng mã/cùng nội dung nghiệp vụ qua đường dẫn của V11, **Then** trả O-C cùng tiến độ gốc, không thu 420.000 hay tạo thêm đơn/giữ hàng; thay nội dung với cùng mã phải được phát hiện là xung đột thay vì sửa O-C.

</details>

## Câu hỏi tự kiểm tra

1. Chính sách một ngành quản trị chính trên mỗi sản phẩm trong bài có phải quy luật bắt buộc cho mọi nền tảng không? Nếu cho phép nhiều ngành, cần bổ sung quyết định gì trước khi áp ưu đãi?
2. Vì sao tổng số hàng của nút cha không thể luôn tính bằng cách cộng số lượt xuất hiện trên mọi trang con?
3. Ẩn một nhánh khỏi menu khác gì với ngừng bán một chào bán? Giỏ cũ cần được kiểm tra điều gì thay vì tự hủy?
4. Nếu mã CAT-CUP không đổi nhưng quan hệ cha thay đổi, vì sao chỉ giữ mã ngành vẫn có thể chưa đủ để giải thích ưu đãi của một đơn cũ?
5. Khi sản phẩm chuyển ngành nhưng thiếu thuộc tính bắt buộc ở ngành đích, vì sao không được tự điền giá trị đoán để xuất bản cho kịp?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Không.** Đó là chính sách của mô hình mẫu. Một hệ thống cho phép nhiều phân loại cần xác định ngành nào dùng cho quy tắc, quan hệ kế thừa, cách ưu tiên/cộng hoặc loại trừ ưu đãi và cách khử trùng. Số quan hệ ngành không tự trở thành số lượt được giảm.
2. **Một sản phẩm có thể xuất hiện nhiều lần nhưng vẫn là một lựa chọn bán và một nguồn hàng.** Phải chọn đơn vị đếm như sản phẩm hay SKU rồi tổng hợp tập định danh phân biệt. Lượt giới thiệu có thể được đếm riêng, nhưng không dùng thay số hàng khả dụng hoặc số sản phẩm quản trị.
3. **Ẩn menu đổi khả năng duyệt qua lối đó; ngừng bán đổi điều kiện nhận giao dịch mới.** Theo chính sách bài học, giỏ cũ vẫn cần kiểm tra hiệu lực bán, giá, ưu đãi và lượng khả dụng khi xác nhận. Ẩn một liên kết không đủ căn cứ hủy đơn đã chấp nhận hoặc xóa nghĩa vụ đang thực hiện.
4. **Quan hệ hậu duệ và hiệu lực có thể đã khác.** Cần truy được bản phân loại hoặc chứng cứ đánh giá tại thời điểm chốt, quy tắc đã áp và tiền phân bổ cho dòng. Mã ổn định giúp nối lịch sử nhưng không tự lưu lại mọi ngữ nghĩa của cây qua thời gian.
5. **Dữ liệu đoán làm sai thông tin khách dựa vào để mua và có thể làm sai bộ lọc/chính sách.** Giữ bản nháp hoặc chặn xuất bản theo quy tắc, chỉ rõ thiếu gì và ai bổ sung bằng chứng. Không biến việc qua kiểm tra hình thức thành xác nhận rằng sản phẩm thực sự có đặc tính đó.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt cây quản trị, menu, bộ sưu tập và thuộc tính lọc bằng phạm vi cụ thể, không dùng một nhãn chung để suy mọi tác động.
- [ ] Mỗi nút có mã ổn định, nghĩa rõ và cha hợp lệ; thử chuyển một nhánh xuống hậu duệ phải bị chặn mà không xuất bản một phần.
- [ ] Quy tắc gán sản phẩm vào ngành chính/nút lá và kết quả khi tách ngành đang có hàng đã được mô tả đủ để kiểm tra.
- [ ] Sản phẩm hiện ở nhiều vị trí vẫn nối cùng lựa chọn bán và SKU; đếm sản phẩm/SKU được khử trùng theo đơn vị đã chọn.
- [ ] Thuộc tính theo ngành có điều kiện hiệu lực; thiếu dữ liệu bắt buộc không được điền đoán hoặc làm mất dấu biến thể của đơn cũ.
- [ ] Phân biệt ẩn menu với ngừng bán và nêu kết quả riêng cho khách mở đường dẫn trực tiếp, giỏ chưa chốt và đơn đã chấp nhận.
- [ ] Quy tắc ưu đãi chỉ rõ mã ngành, phạm vi hậu duệ, thời điểm đánh giá, ngoại lệ, thứ tự cộng và cách khử trùng trên dòng.
- [ ] Có đối chiếu tiền trước/sau chuyển ngành trước chốt; khách xác nhận lại điều kiện thay đổi theo đúng chính sách báo giá.
- [ ] Giữ chiếc cuối theo đúng SKU/kho và xử lý gửi lại không nhân đơn, lượng giữ hay khoản thu dù đường dẫn danh mục thay đổi.
- [ ] Đơn cũ truy được phân loại và phân bổ đã chốt; thử hoàn một phần sau đổi cây phải ra đúng tiền của phần lượng đó.
- [ ] Đối chiếu cả lượng/tiền đang xử lý trả hoặc hoàn, không chỉ khoản đã thành công; yêu cầu khác mã không được hoàn chồng cùng đơn vị.

## 8. Ghi nhớ khi bàn giao cây ngành hàng

Một cây dùng được cần trả lời được ba điều: khách tìm thấy đúng gì, nhân viên quản lý mặt hàng ở đâu, và một thay đổi cấu trúc có làm đổi quyền lợi giao dịch hay không. Mỗi nút phải có nghĩa rõ, quan hệ hợp lệ và quy tắc hiệu lực; mỗi mặt hàng vẫn phải giữ định danh và phạm vi thực hiện riêng.

Trước khi chấp nhận thiết kế, hãy đi thử một giỏ có hàng xuất hiện ở nhiều trang, một chiếc cuối, một mã áp theo ngành và một lần trả một phần sau chuyển ngành. Nếu vẫn nối được lựa chọn của khách tới đúng SKU, lượng giữ, tiền đã chốt và khoản có thể hoàn mà không đếm trùng, cây đã phục vụ cả mua sắm lẫn quản trị ở mức nghiệp vụ cần thiết.


## Tài liệu tham khảo

1. [commercetools — Categories](https://docs.commercetools.com/api/projects/categories). Tra cứu định danh, quan hệ cha và tổ tiên của ngành hàng cùng các thao tác thay đổi; đối chiếu cách mô hình hóa cây phục vụ duyệt sản phẩm. Đây là ví dụ nền tảng, không thay chính sách một ngành chính của bài.
2. [Shopify Help Center — Collections](https://help.shopify.com/en/manual/products/collections). Tra cứu nhóm sản phẩm để khách tìm theo chủ đề, điều kiện và liên kết từ menu; dùng để phân biệt tập giới thiệu với định danh bán và nguồn tồn.
3. [Shopify Help Center — Shopify's Standard Product Taxonomy](https://help.shopify.com/en/manual/products/details/product-category). Tra cứu phân loại chuẩn, khác biệt với product type và thuộc tính theo ngành; dùng để rà việc chọn ngành có nghĩa và bảo toàn dữ liệu khi thay đổi phân loại, không suy mọi nền tảng đều có cùng mô hình.
