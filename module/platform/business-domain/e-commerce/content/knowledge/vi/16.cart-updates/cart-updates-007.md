# Xử lý thay đổi thuộc tính hoặc cấu hình của một dòng có sẵn

> **Trọng tâm bài học:** Thay đúng phần lượng và cấu hình của dòng hiện hữu, rồi xác nhận lại cấu trúc dòng, tiền và nguồn bị tác động trên một phiên bản nhất quán. **Nguyên tắc cốt lõi:** Sửa không phải thêm hàng; một phôi, một ý định và một quyền hoàn chỉ được ghi nhận một lần, còn bản đơn đã chốt không bị thao tác giỏ hiện tại viết lại.

## Mục tiêu học tập

- Phân loại trường mô tả, biến thể và cấu hình thực hiện để xác định điều được sửa và điều phải kiểm tra lại.
- Thiết kế hợp đồng sửa một phần lượng, cập nhật trường hoặc thay toàn cấu hình, kèm quan hệ tách–gộp và kết quả gửi lại.
- Tính lại nền mã, phân bổ đến đồng, phí dịch vụ và tiền hoàn của đúng đơn vị sau sửa.
- Kiểm chứng thay giữ với nguồn vật lý dùng chung, năng lực dịch vụ, hạn cũ và trạng thái chưa biết kết quả.
- Xây dựng tiêu chí nghiệm thu cho bản cũ, món cuối, thu muộn và nhiều hồ sơ cùng nhắm một đơn vị đã sửa.

## 1. Sửa một dòng là sửa điều khách muốn nhận, không chỉ sửa nhãn hiển thị

Khách đang có hai bình nước màu đen trong giỏ và muốn đổi một bình thành màu trắng có khắc tên. Một giao diện cho phép mở hộp chọn màu, nhập tên rồi bấm “Lưu” có vẻ đã giải quyết được nhu cầu. Nhưng sau thao tác đó, cửa hàng phải biết khách muốn đổi một hay cả hai bình, giữ hay bỏ cấu hình khắc tên cũ, có đồng ý phần tiền tăng thêm không và dòng nào sẽ được dùng để giải thích một lần trả hàng sau này.

Nếu chỉ thay chữ “đen” thành “trắng” trên cùng dòng số lượng hai, kho có thể giao sai một chiếc. Nếu xóa dòng cũ trước rồi mới thử thêm dòng mới, khách có thể mất lượng đang được giữ mà vẫn không mua được cấu hình thay thế. Nếu bấm lưu lần nữa tạo thêm một bình, lỗi nằm ở ý nghĩa của thao tác chứ không phải ở màu hiển thị.

Bài học tập trung vào **thay đổi có chủ đích trên một dòng giỏ hiện hữu**. Đầu ra cần xác định được:

- Phần số lượng và các thuộc tính mà khách muốn thay đổi.
- Cấu hình sau sửa có phải một hàng bán hợp lệ, còn được cung cấp và có thể thực hiện không.
- Dòng nào giữ định danh, dòng nào tách hoặc nhập, và vì sao.
- Giá, ưu đãi, quà, phí, tồn giữ và sự đồng ý phải được xét lại ở phạm vi nào.
- Kết quả của yêu cầu gửi lại, bản cũ và lần thay cấu hình không thực hiện được.

Không coi một nhãn “đã cập nhật” là bằng chứng đầy đủ. Cần nhìn thấy giỏ sau sửa, chênh lệch tiền, trạng thái cam kết và lý do dòng được tách hoặc gộp. Khi đã có đơn được chấp nhận, thay đổi cấu hình là nghiệp vụ sửa đơn riêng, không còn là một thao tác giỏ có thể âm thầm áp lại vào lịch sử.

## 2. Phân loại thuộc tính theo tác động nghiệp vụ trước khi cho phép sửa

Không phải trường có hình thức giống nhau đều có cùng quyền thay đổi. Cần phân biệt sản phẩm gốc, biến thể, chào bán, cấu hình được thực hiện và thông tin mô tả. Cùng chữ “màu” có thể là biến thể vật lý của bình, màu mực dùng để in tên hoặc một ghi chú không được cửa hàng cam kết. Ba trường hợp phải dẫn đến ba cách kiểm tra khác nhau.

| Loại dữ kiện | Ví dụ | Tác động cần phân tích khi sửa |
| --- | --- | --- |
| Biến thể vật lý | Bình đen sang bình trắng; áo M sang L | Đổi mã hàng giữ hoặc giao; kiểm tra giá và nguồn tồn của biến thể mới |
| Tùy chọn thực hiện | Không khắc sang khắc tên; chọn vị trí khắc | Có thể thêm phí, thời gian xử lý, năng lực dịch vụ và điều kiện chấp nhận trả |
| Nội dung cá nhân hóa | “AN” sang “BÌNH” trên bình được khắc | Đổi nội dung cửa hàng phải thực hiện; cần bản xem và sự xác nhận đúng nội dung |
| Cấu phần bộ | Thay một bình trong bộ bằng dung tích khác | Kiểm tra cấu hình bộ, định mức, giá bộ và liên kết thành phần; không xử lý như hàng lẻ độc lập |
| Chào bán và điều kiện mua | Cùng bình nhưng đổi nhà bán hoặc từ hàng có sẵn sang đặt trước | Có thể thay bên có nghĩa vụ, nguồn hàng, thời gian giao, chính sách và tập ưu đãi |
| Thông tin tham khảo | Đổi tên người mua tự đặt cho một danh sách | Chỉ ảnh hưởng cách nhìn nếu không được sử dụng để thực hiện hàng hoặc tính quyền |
| Giá trị do hệ thống tính | Đơn giá, lượng có thể mua, tiền giảm, hạn giữ | Không phải thuộc tính khách tùy ý sửa; phải được tính hoặc xác nhận từ căn cứ hợp lệ |

Ví dụ “ghi chú: khắc AN” không được dùng để thay cho tùy chọn khắc tên có cấu trúc nếu cửa hàng cần thu thêm 40.000đ và bố trí công việc khắc. Ngược lại, không được suy ra khách đã mua dịch vụ chỉ vì một ô ghi chú có từ “khắc”. Phải chỉ rõ trường nào là yêu cầu được chấp nhận và trường nào chỉ là lời nhắn cần xem xét.

### 2.1. Cấu hình hiển thị và cấu hình hiệu lực

Một bản nháp khách đang chọn trong hộp sửa chưa phải cấu hình hiệu lực của giỏ. Ví dụ khách chọn màu trắng rồi gõ tên nhưng chưa bấm lưu, dòng giỏ vẫn là bình đen. Nếu yêu cầu kiểm tra giá chưa trả về, cần phân biệt “đang tính” với “đã chấp nhận”. Không dùng một thuộc tính đã đổi cục bộ để bắt đầu giữ hàng hoặc thu tiền khi các thuộc tính khác còn thuộc bản cũ.

Cấu hình hiệu lực cần có đủ mã giá trị, nhãn giải thích và phiên bản danh mục hoặc quy tắc cần thiết. Nhãn “Trắng” hiện tại có thể bị đổi tên sau này; mã cấu hình và nội dung đã chấp nhận phải còn cho biết lúc đó khách mua gì. Tuy nhiên, giữ được nhãn lịch sử không chứng minh cấu hình ấy vẫn được bán cho một lần đặt mới.

### 2.2. Thuộc tính không còn được hỗ trợ

Nếu danh mục bỏ tùy chọn khắc ở nắp bình, giỏ cũ vẫn có thể giữ lựa chọn đó để giải thích. Khi khách sửa màu, cần kiểm tra lại tổ hợp mới có còn hỗ trợ khắc ở nắp không. Không tự chuyển sang khắc ở thân chỉ vì vị trí này còn hoạt động. Các kết quả hợp lệ là giữ nguyên cấu hình cũ theo một cam kết bảo lưu có căn cứ, đề nghị cấu hình khác để khách chọn hoặc chặn thay đổi có giải thích. Không có một mặc định “gần giống” nào thay được sự đồng ý về sản phẩm cá nhân hóa.

## 3. Xác định chính xác phạm vi sửa và ý nghĩa của nút lưu

Một yêu cầu sửa phải trả lời bốn câu hỏi độc lập: sửa dòng nào, sửa bao nhiêu đơn vị, sửa trường gì và khách đã nhìn thấy bản nào. Thiếu một câu trả lời có thể làm hệ thống áp dụng đúng phép tính lên sai phần hàng.

### 3.1. Sửa toàn dòng hay một phần số lượng

Với dòng L-A có hai bình đen, giao diện có thể cung cấp một trong hai chính sách:

1. **Sửa toàn dòng:** cấu hình mới áp dụng cho cả hai bình. Khách phải thấy rõ “Áp dụng cho 2 sản phẩm”.
2. **Sửa một phần lượng:** khách chọn một trong hai bình để đổi. Kết quả thường là một bình đen ở L-A và một bình trắng ở dòng mới L-B.

Không cho phép một dòng duy nhất ghi màu “đen/trắng”, lượng hai, nhưng không xác định mỗi màu bao nhiêu. Một dòng có thể có các đơn vị phân bổ riêng để đối soát tiền, nhưng nếu hai đơn vị mang cấu hình phải thực hiện khác nhau, mô hình cần thể hiện đủ để kho và khách không phải đoán.

Nếu khách muốn thay tên khắc của một chiếc trong ba chiếc cùng khắc “AN”, thao tác cần chỉ rõ phần lượng một và nội dung mới. Không lấy ngẫu nhiên một đơn vị đã có lịch sử thực hiện hoặc đang ở một giao dịch khác. Ở giỏ chưa cam kết, đơn vị có thể được định danh khi tách; ở đơn đã xác nhận phải theo quy trình sửa đơn của chính đơn vị đó.

### 3.2. Thay toàn bộ cấu hình hay cập nhật trường được chỉ định

Hai cách diễn đạt này không tương đương:

- “Thay cấu hình bằng: màu trắng, không khắc” là thay toàn bộ cấu hình hiệu lực.
- “Chỉ đổi màu sang trắng, giữ khắc tên AN ở thân” là cập nhật một phần với các giá trị còn lại được bảo toàn nếu tương thích.

Nếu thao tác chỉ gửi màu trắng, trường khắc tên bị thiếu không tự có nghĩa là bỏ khắc. Nếu thao tác thay toàn bộ cấu hình mà thiếu trường bắt buộc, phải yêu cầu bổ sung thay vì giữ một giá trị ẩn từ bản trước. Phải ghi rõ sự khác nhau giữa không gửi trường, giá trị rỗng được cho phép và chủ động xóa giá trị.

Một mô tả nghiệp vụ đủ rõ có thể là: “Sửa 1 trong 2 bình của L-A; chỉ đổi màu và dịch vụ; kết quả là trắng, khắc AN ở thân; dòng còn lại vẫn đen, không khắc; báo giá mới cần khách đồng ý trước chấp nhận đơn.” Đây là hợp đồng hành vi, không phải yêu cầu triển khai một giao thức cụ thể.

### 3.3. Thao tác lưu không được tự đổi số lượng

Đổi cấu hình không phải lệnh thêm hàng. Nếu khách sửa một bình đen thành một bình trắng, tổng lượng bình vẫn hai. Nếu cấu hình mới yêu cầu mua theo hộp hai chiếc, cần giải thích đơn vị mua mới và đề nghị lượng phù hợp để khách xác nhận. Không tự làm tròn lên vì quy cách mới rồi coi đó là cùng thao tác ban đầu.

Tương tự, nếu dòng mới sẽ gộp vào một dòng tương đương, kết quả phải nêu rõ tổng lượng sau gộp. Một thông báo “đã đổi màu” không đủ khi thực tế một dòng biến mất và dòng kia tăng từ một lên hai.

## 4. Quyết định giữ dòng, tách dòng hoặc gộp vào dòng khác

Định danh dòng phục vụ theo dõi ý định, thao tác sửa và quan hệ giữa các đối tượng. Nó không được chọn chỉ để giao diện ít dòng hơn. Có thể thiết kế nhiều mô hình, nhưng mỗi mô hình phải giữ được ý nghĩa trước và sau sửa, không làm mất dữ liệu mà bước đặt hàng hoặc hoàn tiền cần dùng.

### 4.1. Một quy tắc tách–gộp có thể kiểm chứng

Trong các ví dụ của bài, áp dụng chính sách sau cho giỏ chưa cam kết:

- Nếu sửa thuộc tính tham khảo không đổi hàng, giá, điều kiện hay thực hiện, giữ mã dòng và tăng phiên bản nội dung.
- Nếu sửa cấu hình của toàn lượng và cấu hình sau sửa khác cam kết mua, thay bản nội dung của dòng hoặc tạo dòng mới theo quy ước đã công bố; luôn lưu liên hệ lần sửa. Không suy từ mã dòng rằng giá hay lựa chọn không đổi.
- Nếu chỉ sửa một phần lượng, phần còn lại giữ dòng cũ; phần đổi thành một dòng có cấu hình đồng nhất. Ghi lượng chuyển từ dòng nguồn.
- Nếu cấu hình đích tương đương hoàn toàn một dòng còn có thể gộp, gộp lượng theo quy tắc và lưu dòng đích cuối cùng.
- Không gộp các dòng chỉ vì cùng SKU nếu khác nhà bán, nội dung khắc, quy cách, thời điểm giao, quyền lợi đã bảo lưu hoặc nghĩa vụ đã chốt.

Quy tắc này không bắt buộc mọi hệ thống dùng cùng một cách sinh mã. Điều bắt buộc là không có hai kết quả trái nghĩa cho cùng một thao tác và không để nút sửa trên bản cũ vô tình áp lên dòng đã chuyển sang ý định khác.

| Trước sửa | Khách yêu cầu | Kết quả cần nhìn thấy |
| --- | --- | --- |
| L-A: đen, không khắc, lượng 2 | Đổi 1 sang trắng khắc AN | L-A còn đen × 1; L-B trắng khắc AN × 1; tổng bình vẫn 2 |
| L-B: trắng khắc AN × 1; L-C: trắng khắc BÌNH × 1 | Đổi tên của L-B thành BÌNH | Có thể gộp thành trắng khắc BÌNH × 2 nếu mọi điều kiện còn lại tương đương |
| Hai dòng cùng màu và tên nhưng khác nhà bán | Đổi nhãn lưu của một dòng | Vẫn hai nghĩa vụ nhà bán, không tự gộp |
| L-A có một phần đã chuyển sang đơn | Sửa trên tab giỏ cũ | Đối chiếu phần còn trong giỏ; không sửa ngược phần của đơn |

### 4.2. Dòng đích có thể đã tồn tại

Giả sử giỏ đã có một bình trắng không khắc. Khách đổi một bình đen thành trắng nhưng chọn khắc AN. Không được gộp với bình trắng không khắc, vì một đơn vị có thêm nghĩa vụ dịch vụ và điều kiện xử lý khác. Nếu khách bỏ khắc một cách rõ ràng, hai dòng trắng có thể đủ điều kiện gộp, nhưng giá và hạn mức phải được tính trên lượng mới; không cộng nguyên hai kết quả tiền cũ.

### 4.3. Không đánh mất vết phần lượng bị đổi

Sau tách, cần biết một đơn vị rời L-A do yêu cầu sửa E-09, đi vào L-B, không phải khách đã xóa một chiếc rồi thêm một chiếc độc lập. Liên hệ này giúp giải thích tổng lượng, xử lý yêu cầu gửi lại và trả lời tab cũ. Nó không cho phép dùng giá cũ của L-A làm giá hoàn cho L-B sau khi khách đã chấp nhận một phân bổ mới.

## 5. Kiểm tra tính hợp lệ của cấu hình mới theo đúng thứ tự phụ thuộc

Không nên báo giá cho một tổ hợp mà cửa hàng không thể cung cấp, rồi mới báo hết hàng sau khi khách đã đồng ý. Ngược lại, kiểm tra “còn hàng” ở đầu cũng không đảm bảo đến lúc chấp nhận vẫn đủ hàng. Cần phân biệt kiểm tra để đề nghị một phương án và phân xử để cam kết phương án ấy.

Một chuỗi quyết định có thể gồm:

1. Đối chiếu chủ thể, dòng nguồn, lượng còn sửa và phiên bản giỏ.
2. Xác định thuộc tính nào khách thật sự thay; chuẩn hóa giá trị theo quy tắc của loại cấu hình.
3. Kiểm tra tổ hợp biến thể, tùy chọn và nội dung có được bán cùng nhau không.
4. Xác định nhà bán, đơn vị mua, nguồn hàng và năng lực dịch vụ chịu tác động.
5. Kiểm tra giới hạn lượng, khả năng giao, thời gian dự kiến và điều kiện của bộ/quà.
6. Tính lại tiền và quyền; so sánh với bản trước; thu sự đồng ý cần thiết.
7. Ở mốc cam kết, xác nhận lại phiên bản và đủ nguồn lực, rồi áp dụng kết quả nhất quán.

Không mặc định “xác thực” chỉ là kiểm tra kiểu chữ hay độ dài. Tên khắc có thể hợp lệ về số ký tự nhưng không phù hợp kích thước vùng khắc đã chọn. Một kích cỡ có thể bán ở nhà bán này nhưng không có ở nhà bán khác. Một bộ có thể chỉ cho đổi sang danh sách thành phần cụ thể, dù SKU khách muốn chọn đang được bán lẻ.

### 5.1. Chuẩn hóa không làm thay đổi ý định

Có thể bỏ khoảng trắng ở đầu hoặc cuối nếu quy tắc nhập liệu đã nói rõ. Không tự đổi “An” thành “AN”, bỏ dấu trong “BÌNH” hoặc gộp nhiều dòng của một nội dung khắc nếu cách trình bày đó là phần khách mong muốn nhận. Khi chuẩn hóa có thể làm thay đổi kết quả thực hiện, cho khách xem lại và xác nhận bản sau chuẩn hóa.

Các tùy chọn có thứ tự hay không cũng phải được quy định. Một danh sách phụ kiện được chọn theo tập có thể không phân biệt thứ tự; hai dòng khắc trên sản phẩm thì có thể phân biệt dòng trên và dòng dưới. So sánh bằng nhãn hiển thị không đủ để quyết định tương đương.

### 5.2. Thiếu khả năng thực hiện không được biến thành thay thế tự động

Nếu màu trắng còn hàng nhưng ca khắc không còn chỗ trước ngày giao khách chọn, cần báo đúng nguyên nhân. Có thể đề nghị trắng không khắc, đổi ngày giao hoặc giữ cấu hình đen cũ. Mỗi phương án thay đổi cam kết khác nhau và phải được khách chọn. Không báo chung “hết hàng” nếu nó khiến khách tưởng màu trắng không còn ở mọi phương án.

Nếu nguồn dữ liệu giá, hàng hoặc cấu hình chưa phản hồi, kết quả là chưa xác định hoặc đang kiểm tra, không phải cấu hình cũ đã bị xóa và cũng không phải cấu hình mới đã được nhận. Trong thời gian chưa rõ, chặn việc gửi một lệnh mới có thể nhân tác động của cùng ý định.

## 6. Tính lại tiền và quyền trên cả phần bị tác động, không chỉ trên ô thuộc tính

Một thay đổi màu có thể làm đổi giá biến thể; thêm khắc có thể thêm dịch vụ; đổi cấu hình làm tổng hàng vượt hoặc rơi khỏi ngưỡng mã; tách dòng làm phát sinh phần dư khi phân bổ. Vì thế, chênh lệch tiền không nhất thiết bằng chênh lệch đơn giá nhân lượng đổi.

### 6.1. Tách các lớp tiền

Cần phân biệt tối thiểu:

- Tiền hàng theo biến thể và lượng đã chọn.
- Phí cấu hình hoặc dịch vụ gắn với đơn vị nào.
- Khoản giảm ở cấp dòng, bộ, nhà bán hoặc giỏ.
- Nền xét ngưỡng và tập dòng thật sự nhận giảm.
- Phí giao và khoản hỗ trợ phí.
- Nguồn thanh toán hoặc điểm đổi nếu có, không nhập chúng vào giá gốc của biến thể.

Ví dụ dịch vụ khắc 40.000đ có thể được cửa hàng quy định không tham gia ngưỡng mã và không nhận phân bổ giảm. Nếu chính sách khác cho phép cả phí khắc nhận giảm thì phải đổi nền, tập phân bổ và kết quả. Không dùng một con số “tổng dòng” cho mọi mục đích mà không nêu nó đang gồm những gì.

### 6.2. Phạm vi tính lại

Sửa L-A có thể kéo theo L-B mới, mã toàn giỏ và quà nhận theo lượng bình. Vì vậy, xác định tập phụ thuộc thay vì chỉ cập nhật L-A. Ngược lại, không được lấy thay đổi L-A để xóa mã của nhà bán khác không liên quan nếu chính sách không có quan hệ chéo.

Quà theo số lượng có thể không đổi khi tổng số bình vẫn hai, nhưng quà theo màu, dung tích hay mức tiền có thể đổi. Một quà cũ đã được giữ không tự chuyển sang cấu hình mới khi cấu hình mới không còn đủ điều kiện. Chọn bỏ một cấu phần bắt buộc của bộ có thể phải xử lý cả bộ, không tách thành một món giá rẻ ngoài quy tắc.

### 6.3. Cùng tổng vẫn cần xem cấu hình và phân bổ

Hai màu có thể cùng giá, nhưng một màu giao ngay, một màu đặt trước. Hai cấu hình có thể cùng tổng nhờ một mã khác bù phần phí khắc, nhưng tiền từng đơn vị và điều kiện hoàn khác nhau. Vì vậy, không dùng điều kiện “tổng không đổi” để bỏ qua xác nhận về hàng, lịch giao hoặc nội dung cá nhân hóa.

Bản so sánh nên nêu rõ phần lượng đổi, thuộc tính trước/sau, các khoản tiền thay đổi, lý do quyền lợi đổi và hành động tiếp theo. Chỉ báo “tăng 60.000đ” mà không nói tăng cho một hay hai chiếc dễ khiến khách chấp thuận sai phạm vi.

### 6.4. Làm tròn phải ổn định theo đơn vị được chốt

Khi mã cấp giỏ được phân bổ theo tỷ trọng, tách một dòng có thể làm phát sinh phần lẻ. Cần chốt cách lấy phần nguyên và cấp phần dư theo định danh ổn định; tổng phần giảm phải bằng khoản giảm thực được cấp. Không cấp phần dư theo vị trí dòng trên màn hình vì đổi sắp xếp không được làm tiền hoàn của một đơn vị đã chốt đổi theo.

Ở giỏ chưa chấp nhận, tính lại có thể tạo bản phân bổ mới. Ở đơn đã chấp nhận, bản phân bổ ấy là căn cứ lịch sử; không tính lại theo giá danh mục khi khách trả hàng trừ khi có một chính sách điều chỉnh nghĩa vụ được xác định riêng.

## 7. Ví dụ hoàn chỉnh: đổi một bình đen thành bình trắng có khắc tên

Các con số dưới đây là dữ kiện giả định để phân tích. Không suy rộng chính sách cửa hàng này cho mọi sản phẩm cá nhân hóa hoặc mọi nhà bán.

### 7.1. Giỏ trước thay đổi

Giỏ G-17, phiên bản v7, của khách K-17 có:

| Dòng | Cấu hình | Lượng | Đơn giá hàng | Tiền hàng |
| --- | --- | --- | --- | --- |
| L-A | Bình K750 đen, không khắc, nhà bán An | 2 chiếc | 300.000đ | 600.000đ |
| L-T | Túi T, nhà bán An | 1 chiếc | 400.000đ | 400.000đ |

Mã C100 giảm 100.000đ khi tiền hàng hợp lệ ít nhất 900.000đ. Chỉ tiền bình và túi xét ngưỡng, nhận giảm; phí khắc không tham gia cả hai phép tính. Khoản giảm được phân bổ theo tỷ trọng tiền hàng đến từng chiếc, lấy phần nguyên rồi cấp đồng còn lại theo phần lẻ giảm dần; khi hòa dùng thứ tự định danh đơn vị đã lưu. Phí giao cố định 30.000đ trong ca này, không nhận giảm. Giỏ chưa giữ hàng, chưa trừ lượt mã và chưa thu tiền.

Tổng hàng 1.000.000đ nên mã có hiệu lực. Hai bình nhận tổng 60.000đ giảm, mỗi chiếc 30.000đ, tiền ròng mỗi bình 270.000đ; túi nhận 40.000đ giảm, tiền ròng 360.000đ. Giỏ phải trả dự kiến 930.000đ, gồm tiền hàng ròng 900.000đ và phí giao 30.000đ.

### 7.2. Yêu cầu E-09

Khách chọn sửa **một trong hai bình** của L-A, đổi thành màu trắng và mua dịch vụ khắc “AN” ở thân. Bình trắng giá hàng 320.000đ, phí khắc 40.000đ cho một chiếc. Tổ hợp trắng–khắc thân được cung cấp, ngày giao không đổi và phí giao của phương án này vẫn 30.000đ. Không thêm hoặc bớt bình hay túi.

Giỏ sau sửa cần gồm:

- L-A: một bình đen không khắc, giữ đúng phần lượng còn lại.
- L-B: một bình trắng khắc AN ở thân, có liên hệ chuyển một chiếc từ L-A bởi E-09.
- L-T: một túi T, không bị mất chỉ vì khách sửa bình.

Nền mã mới là 300.000 + 320.000 + 400.000 = 1.020.000đ, vẫn đủ ngưỡng. Tiền trước giảm, tính cả khắc, là 1.060.000đ. Tổng mới 1.060.000 − 100.000 + 30.000 = **990.000đ**, tăng 60.000đ so với bản v7: tăng 20.000đ ở hàng bình và thêm 40.000đ dịch vụ.

### 7.3. Phân bổ đến đồng trên bản mới

| Đơn vị | Nền nhận giảm | Giảm lý tưởng | Phần giảm được chốt | Tiền hàng ròng | Phí khắc | Tổng ròng đơn vị |
| --- | --- | --- | --- | --- | --- | --- |
| A-1, bình đen | 300.000đ | 29.411,7647…đ | 29.412đ | 270.588đ | 0đ | 270.588đ |
| B-1, bình trắng | 320.000đ | 31.372,5490…đ | 31.372đ | 288.628đ | 40.000đ | 328.628đ |
| T-1, túi | 400.000đ | 39.215,6862…đ | 39.216đ | 360.784đ | 0đ | 360.784đ |
| Tổng | 1.020.000đ | 100.000đ | 100.000đ | 920.000đ | 40.000đ | 960.000đ |

Các phần nguyên của giảm là 29.411, 31.372 và 39.215đ, tổng 99.998đ. Hai đồng còn lại thuộc A-1 rồi T-1 vì phần lẻ của chúng lớn hơn B-1. Không làm tròn từng số riêng rồi chấp nhận tổng khác 100.000đ. Thêm phí giao 30.000đ vào tổng ròng đơn vị 960.000đ cho ra 990.000đ.

Khách phải được thấy bản đề nghị mới, ví dụ Q8 gắn với v8, gồm một bình đen, một bình trắng khắc AN, một túi và tổng 990.000đ. Việc bấm lưu cấu hình không mặc nhiên là đồng ý thanh toán bản Q8 nếu luồng cửa hàng tách hai bước này.

### 7.4. Hàng và năng lực khắc ở mốc chấp nhận

Trước chấp nhận, nguồn bình đen còn khả dụng hai chiếc, bình trắng còn một chiếc và năng lực khắc phù hợp còn một suất. Khách khác cũng đang xem chiếc trắng cuối. Giỏ Q8 chỉ là đề nghị; không tuyên bố chiếc trắng đã dành riêng cho K-17.

Khi khách đồng ý Q8 và gửi ý định đặt I-17, cửa hàng phải phân xử một tập gồm đen 1, trắng 1, túi 1 và một suất khắc tương ứng. Nếu I-17 thắng và các điều kiện khác đủ, ghi một đơn O-17 cùng bản hàng/tiền/cấu hình đã chấp nhận; giữ từng nguồn đúng một lần. Nếu người khác đã giữ trắng trước, không tự nhận đơn chỉ có bình đen và túi, không quay về hai bình đen và không tiếp tục thu 990.000đ cho cấu hình không đủ. Trả đề nghị điều chỉnh để khách chọn lại theo chính sách của ca.

Một lần gửi lại I-17 cùng nội dung sau khi mất phản hồi phải trả kết quả của chính ý định đó, không thêm bình, suất khắc, lượt mã hoặc đơn. Nếu cùng mã ý định nhưng nội dung thành khắc “BÌNH”, phải báo xung đột; đó không phải gửi lại cùng thao tác.

### 7.5. Sau giao và một lần trả được chấp nhận

Giả sử O-17 đã thu thành công 990.000đ, giao đúng ba đơn vị và dịch vụ khắc đã thực hiện. Sau đó B-1 có lỗi thuộc bên bán; chính sách giả định của ca cho nhận trả B-1, hoàn cả tiền hàng ròng 288.628đ và phí khắc 40.000đ; bảo lưu giá của A-1, T-1, không thu hồi mã và không hoàn phí giao 30.000đ.

Nghĩa vụ hoàn là **328.628đ**. Sau khi hoàn thành công một lần, tiền ròng cửa hàng giữ là 990.000 − 328.628 = **661.372đ**, khớp A-1 270.588 + T-1 360.784 + phí giao 30.000. Không hoàn 360.000đ chỉ vì đó là giá trắng cộng khắc trước giảm; không hoàn 270.000đ là tiền của bình đen ở bản cũ; không định giá lại bình trắng theo bảng giá hiện tại.

Khoản hoàn đang chờ vẫn chiếm hạn mức của B-1. Yêu cầu trả hoặc kết quả hoàn gửi lại không tạo quyền hoàn thứ hai. Bình trắng được nhận về phải qua quyết định kiểm tra khả năng bán; hoàn tiền không tự biến một chiếc đã khắc AN thành hàng trắng không khắc có thể hứa bán cho người khác.

### 7.6. Sản phẩm bàn giao CF-G17 và sổ quyết định đầu-cuối

Để ca trên có thể chuyển thành bộ nghiệm thu, bổ sung các mốc giả định cho **chính ca thành công**: E-09 được nhận lúc 09:00; khách đồng ý Q8 lúc 09:02; I-17 được chấp nhận lúc 09:03, với hạn chờ thu/giữ 09:18. Khoản thu 990.000đ được xác nhận lúc 09:06; hàng chuyển phục vụ rồi xuất/giao đủ lúc 10:00. Việc nhận trả B-1 diễn ra sau giao, không dùng chung diễn biến với nhánh thiếu nguồn hoặc thu muộn. Quy tắc chỉ giữ nguồn khi chấp nhận đơn, không khi lưu E-09, vẫn như mục 7.4.

**CF-G17 là bộ quyết định nghiệp vụ**, không phải định dạng API bắt buộc. Có thể giao cho nhóm sản phẩm dưới dạng bảng sau cùng bảng phân bổ mục 7.3, sổ sự kiện và bộ GWT bên dưới:

| Phần quyết định | Nội dung chốt cho ca | Điều phải ngăn |
| --- | --- | --- |
| Đối tượng và ý định sửa | K-17/G-17/v7/L-A; E-09 sửa đúng một trong hai chiếc, chỉ đổi sang trắng và thêm khắc AN ở thân | Áp cho cả dòng hoặc coi lưu lại là thêm một chiếc |
| Kết quả dòng | v8: L-A đen không khắc × 1; L-B trắng khắc AN × 1; L-T × 1; vết E-09 chuyển một chiếc từ L-A tới L-B | Mất dòng túi, nhân bình hoặc gộp trắng có khắc với trắng không khắc |
| Đồng ý mua | Q8 gắn v8, bản nội dung AN/vị trí thân và bảng tiền 990.000đ; I-17 tham chiếu đúng bản này | Trộn nhãn của nháp mới với giá của nháp cũ; đổi AN thành BÌNH dưới cùng ý định |
| Nguồn thực hiện | Khi chấp nhận: đen 1, trắng 1, túi 1 và suất khắc 1; trắng chính là phôi của món khắc | Ghi trắng 1 cộng thêm phôi trắng 1; nhận đơn khi chỉ đủ một phần |
| Cam kết lịch sử | O-17 giữ cấu hình, phí khắc, bảng giảm A-1/B-1/T-1 và chính sách trả của ca | Lấy giá danh mục hoặc nội dung giỏ hiện tại làm căn cứ hoàn |
| Nhận trả và hoàn | R17-B1 nhận đúng B-1 lỗi bên bán; RF17-B1 có quyền 328.628đ, gồm 288.628đ hàng và 40.000đ khắc | Cấp hồ sơ thứ hai cho cùng B-1; dùng giá tham khảo 360.000đ |
| Bằng chứng vận hành | Giỏ có vết tách; đơn có bản được đồng ý; phiếu khắc ghi AN ở thân; hồ sơ trả giữ kết quả kiểm nhận; tiền có mã giao dịch riêng | Dùng một nhãn “đã xử lý” thay cho cả đổi cấu hình, giao, nhận trả và hoàn tiền |

Trong sổ tiền, **N** là nghĩa vụ ròng còn lại theo quyết định đã chấp nhận, **H** là hoàn đã thành công, **P** là hoàn đang xử lý. Tiền thực giữ là thực thu trừ H, không được trừ P như thể tiền đã tới khách. Ở ca đã thu đủ, khi không có điều chỉnh khác, tiền thực giữ trừ N khớp P đang chờ.

| Mốc | Dòng, cấu hình và nguồn | Tiền, quyền và trạng thái cần đối chiếu |
| --- | --- | --- |
| CS00 — trước E-09 | v7 có đen × 2/túi × 1; chưa giữ | Dự kiến 930.000đ, chưa có thực thu hay hoàn |
| CS01 — E-09 thành công | v8 có đen × 1/trắng khắc AN × 1/túi × 1; chưa giữ nguồn | Q8 990.000đ; tăng 60.000đ, gồm 20.000đ giá hàng và 40.000đ khắc |
| CS02 — đồng ý Q8, nhận I-17 | Một O-17, giữ đen 1/trắng 1/túi 1/khắc 1 tới 09:18 trong giai đoạn chờ thu | N 990.000đ, thu 0đ; chưa có quyền thu 990.000đ cho một cấu hình khác |
| CS03 — gửi lại E-09 hoặc I-17 cùng nội dung | E-09 trả vết sửa cũ; I-17 trả O-17; không tách thêm bình và không giữ thêm | Không tạo đơn, khoản thu hoặc lượt mã mới từ việc truyền lại |
| CS04 — 09:06 thu đủ; sau đó xuất/giao | Phần giữ chuyển phục vụ; xuất đúng ba đơn vị và thực hiện khắc một lần | Thu 990.000đ; H 0đ/P 0đ; hạn chờ thu 09:18 không được giải phóng nghĩa vụ đang phục vụ |
| CS05 — nhận B-1, duyệt R17-B1 | Trắng đã khắc vào kiểm tra; không tự tăng trắng không khắc bán được; A-1/T-1 không đổi | N 661.372đ; RF17-B1 đang chờ: P 328.628đ/H 0đ; tiền thực giữ vẫn 990.000đ |
| CS06 — RF17-B1 thành công, kết quả tới lại | Một lần nhận B-1 và một quyền hoàn; lịch sử AN của O-17 không đổi | H 328.628đ/P 0đ; tiền thực giữ 661.372đ, bằng A-1 270.588 + T-1 360.784 + giao 30.000 |

**Vì sao chọn thiết kế này?**

1. **Ghi lượng chuyển và đích cuối** vì một phần L-A trở thành cấu hình khác; mã dòng đơn thuần không giải thích được chiếc nào đã đổi hoặc đã nhập vào dòng khác.
2. **Tách tiền hàng khỏi phí khắc** vì C100 loại phí khắc khỏi cả ngưỡng lẫn phân bổ. Bỏ tách sẽ làm sai tiền B-1 dù tổng giảm vẫn có thể là 100.000đ.
3. **Tách phôi vật lý khỏi suất dịch vụ** vì cùng một bình trắng là hàng sẽ giao và phôi dùng để khắc; chỉ năng lực khắc là tài nguyên khác cần cam kết riêng.
4. **Tách yêu cầu sửa, ý định đặt và nghĩa vụ hoàn** vì mỗi đối tượng có kết quả gửi lại và ranh giới riêng. Hoàn đang chờ phải chiếm quyền B-1 nhưng chưa được coi đã trả tiền cho khách.

### 7.7. Bộ Given–When–Then và các biên thay thế

| Mã | Given — căn cứ trước sự kiện | When — sự kiện | Then — kết quả kiểm chứng |
| --- | --- | --- | --- |
| CS-G1 | G-17 v7, L-A đen không khắc × 2 | Nhận E-09 đổi đúng một chiếc sang trắng khắc AN | v8 có L-A × 1/L-B × 1/L-T × 1; tổng bình 2; Q8 990.000đ, chưa giữ |
| CS-G2 | E-09 đã thành công nhưng phản hồi bị mất | Gửi lại cùng E-09, dòng, lượng và cấu hình | Trả vết sửa cũ hoặc trạng thái liên quan, không lấy chiếc còn lại của L-A để tách tiếp |
| CS-G3 | Cùng E-09 đã chốt đích AN | Nhận E-09 nhưng nội dung BÌNH | Xung đột nội dung, không ghi đè AN; sửa tiếp cần ý định mới và bản căn cứ hiện hành |
| CS-G4 | Q8/v8 đã được đồng ý, đủ cả bốn loại nguồn | I-17 được chấp nhận rồi gửi lại | Một O-17, đen 1/trắng 1/túi 1/khắc 1; bảng giảm 29.412/31.372/39.216đ không đổi |
| CS-G5 | Đã thu đủ lúc 09:06 và chuyển phục vụ O-17 | Tác vụ hạn chờ thu cũ chạy 09:18 | Không giải phóng trắng hoặc khắc của đơn đang phục vụ; không lấy lý do giỏ v8 đã cũ để đổi cấu hình |
| CS-G6 | B-1 đã nhận trả; RF17-B1 328.628đ còn chờ | Cùng R17-B1 gửi lại hoặc hồ sơ khác nhắm B-1 | Không cấp thêm quyền cho cùng đơn vị; N 661.372đ/H 0đ/P 328.628đ, tiền thực giữ 990.000đ |
| CS-G7 | RF17-B1 đang chờ đúng một nghĩa vụ | Hai thông báo thành công cùng giao dịch tới | H 328.628đ/P 0đ một lần; ròng 661.372đ; trắng đã khắc vẫn không tự thành hàng không khắc bán được |
| CS-G8 | Nhánh độc lập: chưa thu, hết giữ hợp lệ 09:18, trắng/suất khắc đã cấp cho người khác, không tiếp tục | Thực thu muộn 990.000đ tới lặp | Một thực thu và một nghĩa vụ hoàn 990.000đ; không chiếm lại nguồn hay đổi sang đen; khi hoàn xong ròng 0đ |

**Biên thiếu nguồn trước CS02:** nếu K-18 đã giữ trắng cuối trước I-17, không có O-17 thành công cho tập Q8. Không được báo đã khắc AN, tiếp tục giữ riêng đen/túi như một đơn đủ hoặc thu tiền theo Q8. Có thể trả đề nghị khác nhưng phải nói rõ đó là lựa chọn mới, không phải kết quả E-09 cũ tự thay nghĩa.

**Biên đang có giữ cũ:** mục 8 dùng hai đen và túi đã giữ đến hạn cũ, khác với CS00 chưa giữ. Nếu chỉ thiếu suất khắc mới, kết quả theo chính sách bảo toàn là giữ đen cũ đến đúng hạn cũ, không đồng thời ghi v8 đã cam kết trắng. Không cộng nguồn của nhánh này với CS02; chúng là hai phương án thay thế để kiểm tra cùng hợp đồng sửa.

## 8. Khi đã có giữ chỗ: thay cam kết phải tránh mất giữ cũ và giữ đôi

Ca G-17 ban đầu chưa giữ hàng. Phần này là **nhánh độc lập**, dùng để phân tích hệ thống có bước giữ trước khi hoàn tất đặt; không cộng lượng giữ của nhánh này vào ca chính.

Giả sử một phiên xác nhận đang giữ hai bình đen và một túi cho cấu hình cũ, còn trong hạn. Khách đề nghị đổi một bình đen thành trắng khắc AN. Có ba nhóm nguồn cần xét: phần đen một chiếc vẫn giữ, phần đen một chiếc cần bỏ và phần trắng một chiếc cùng suất khắc cần nhận thay.

### 8.1. Kết quả thành công phải là một trạng thái kinh doanh nhất quán

Sau thay thành công, khách có cam kết đen 1, trắng 1, túi 1 và khắc 1; không giữ đen 2 cộng trắng 1. Phần đen không đổi không được coi như yêu cầu mua mới tranh với chính chỗ giữ của khách. Nếu khắc dùng chiếc trắng làm phôi thì giữ vật lý là một chiếc trắng, không phải “trắng 1” cộng thêm “phôi trắng 1” cho cùng món.

Không bắt buộc đặc tả cách khóa hoặc kiểu giao dịch kỹ thuật. Nhưng cần yêu cầu kết quả quan sát được: không có thời điểm được công bố thành công mà hệ thống đã bỏ đen cũ nhưng chưa có trắng thay, hoặc đã nhận trắng mới mà vẫn cho khách dùng lại đủ hai đen cũ.

### 8.2. Nếu không lấy được nguồn mới

Nếu trắng đã hết hoặc suất khắc không còn, một chính sách có thể là **không áp dụng thay đổi**, giữ cấu hình cũ và chỗ giữ cũ đến đúng hạn cũ nếu cam kết cũ còn hợp lệ. Phải nêu rõ thất bại ở bước thay không gia hạn vô thời hạn. Một chính sách khác có thể cho bỏ giữ cũ sau khi khách đồng ý rời phương án cũ; khi đó phải cho thấy rủi ro không khôi phục được. Không mặc định hai chính sách là tương đương.

Nếu hệ thống chưa biết kết quả thay giữ, không tự khôi phục thêm hai bình đen hoặc xin giữ trắng bằng mã mới. Cần đối chiếu chính lần thay trước để xác định đang sở hữu nguồn nào. Chỉ nhãn “lỗi kết nối” không đủ kết luận thay đã thất bại.

### 8.3. Đổi nội dung khắc nhưng không đổi phôi

Đổi tên từ AN sang BÌNH trên cùng một bình trắng, cùng quy cách, cùng suất khắc có thể không cần nhận thêm tồn vật lý. Tuy vậy, phải kiểm tra nội dung mới hợp lệ, giá hoặc thời gian có thay đổi không và liệu công việc đã bắt đầu chưa. Nếu đã chuyển sang công đoạn không cho sửa, yêu cầu phải đi qua quy trình thay đổi đơn; không dùng thao tác giỏ để ghi đè phiếu việc đã được nhận.

Lúc hết hạn giữ, giải phóng đúng nguồn còn thuộc phiên bản hiện hành. Một tác vụ hết hạn của bản cũ không được giải phóng trắng mới đã chuyển sang nghĩa vụ O-17, cũng không để lại đen cũ bị giữ mãi vì dòng đã bị tách.

## 9. Xử lý đồng thời, gửi lại và bản cấu hình đã cũ

### 9.1. Hai thiết bị sửa cùng một phần lượng

Thiết bị A mở v7 và đổi một bình sang trắng khắc AN. Thiết bị B cũng mở v7 và đổi cả hai bình thành màu xanh. Nếu A được chấp nhận trước, B không được áp nguyên yêu cầu v7 lên giỏ v8 mà không đối chiếu. Kết quả phải cho B thấy trạng thái mới, phần lượng còn sửa và yêu cầu xác nhận lại theo quy tắc xung đột đã chọn.

Không nên tự diễn giải “đổi cả hai” thành “đổi một chiếc còn ở L-A” nếu người dùng chưa đồng ý cách thu hẹp phạm vi. Cũng không được dùng nguyên lượng hai để thay cả L-A và L-B, vì B chưa hề nhìn thấy cấu hình khắc AN mà A vừa tạo.

### 9.2. Một lần nhấn lưu, nhiều lần truyền

Mã yêu cầu sửa E-09 nhận diện một ý định cụ thể: dòng nguồn, phần lượng, bản căn cứ và cấu hình đích. Gửi lại nguyên nội dung phải nhận kết quả cũ hoặc trạng thái hiện tại của chính lần sửa ấy. Nếu lần đầu tách L-B rồi phản hồi mất, lần sau không tách tiếp một chiếc khác từ L-A. Nếu cùng E-09 mang cấu hình khác, không chọn im lặng nội dung nào đến sau; cần xung đột có giải thích.

Yêu cầu mới E-10 với cùng cấu hình đích có thể là ý định mới hoặc một thao tác không làm thay đổi nội dung, tùy phần lượng và trạng thái hiện tại. Không suy ra “mới” chỉ từ thời điểm nhận, và cũng không suy ra “lặp” chỉ vì khách chọn cùng màu. Một lần đổi chiếc thứ hai có thể là ý định thật sự cần thực hiện.

### 9.3. Phản hồi cũ đến sau phản hồi mới

Nếu phản hồi kiểm tra cho trắng không khắc đến sau phản hồi trắng khắc AN, không được làm màn hình hoặc giỏ quay lại cấu hình cũ. Phản hồi phải gắn với bản nháp hoặc phiên bản được kiểm tra. Khách cần biết giá đang nhìn thuộc cấu hình nào; không ghép nhãn khắc AN của bản mới với giá không khắc của bản cũ.

### 9.4. Vừa sửa vừa đặt

Cần xác định thứ tự chấp nhận. Nếu I-17 đã nhận Q8 trước, E-10 đến sau chỉ được tác động phần giỏ còn lại hoặc tạo yêu cầu sửa đơn riêng, không đổi O-17. Nếu E-10 được chấp nhận trước và làm Q8 không còn hợp lệ, I-17 phải bị chặn theo bản cũ hoặc được yêu cầu xác nhận báo giá mới. Không chấp nhận cấu hình của E-10 nhưng thu tiền theo Q8 mà khách chưa duyệt.

### 9.5. Thu tiền đến sau khi nguồn đã giải phóng

Trong nhánh độc lập, O-17 chưa thu, hết hạn hợp lệ, trắng và suất khắc đã giải phóng rồi được cấp cho khách khác. Nếu thực nhận muộn 990.000đ và chính sách không tiếp tục đơn thiếu nguồn, ghi nhận đúng một khoản thực thu cùng nghĩa vụ hoàn 990.000đ. Không hồi sinh chỗ giữ, không tự chọn bình đen thay và không bỏ qua khoản tiền vì giỏ đã đổi cấu hình.

Cần tách sự kiện tiền thực nhận khỏi một thông báo nhận lặp. Kết quả trùng của cùng khoản thu chỉ được phản ánh một lần. Nếu phát sinh một khoản thu bổ sung thực sự thì đó là sự kiện khác cần đối soát riêng, không được coi là thông báo lặp chỉ vì cùng số tiền.

## 10. Luồng quyết định, dữ liệu và đầu ra để bàn giao yêu cầu

Một mô hình quyết định có ích phải bao quát kết quả giữ nguyên khi không áp dụng được thay đổi. Không phải mọi lỗi đều dẫn tới xóa dòng hoặc hoàn tiền; ở giỏ chưa thu, phần lớn kết quả là chặn, giữ cấu hình cũ hoặc đề nghị mới.

```mermaid
flowchart TD
    A["Nhận yêu cầu sửa dòng"] --> B{"Đã có cùng ý định?"}
    B -->|"Có, cùng nội dung"| C["Trả kết quả hoặc trạng thái đã biết"]
    B -->|"Có, khác nội dung"| D["Báo xung đột, không áp thêm"]
    B -->|"Chưa"| E{"Dòng, lượng, phiên bản còn sửa?"}
    E -->|"Không"| F["Trả trạng thái mới hoặc chuyển quy trình sửa đơn"]
    E -->|"Có"| G["Kiểm tra tổ hợp, điều kiện và nguồn thực hiện"]
    G --> H{"Phương án mới hợp lệ?"}
    H -->|"Không"| I["Không áp thay, giải thích hoặc đề nghị lựa chọn"]
    H -->|"Có"| J["Tính lại tiền, quyền và cấu trúc dòng"]
    J --> K["Xác nhận đúng nội dung khi cần"]
    K --> L["Đối chiếu bản và phân xử thay giữ nếu có"]
    L --> N{"Có thể áp thay nhất quán?"}
    N -->|"Không"| I
    N -->|"Chưa rõ kết quả"| P["Đối chiếu cùng ý định, không áp thêm"]
    N -->|"Có"| O["Ghi bản mới và chuyển đúng lượng nguồn"]
    O --> M["Trả dòng trước/sau, tiền, nguồn và bước tiếp theo"]
```

Sơ đồ không ngụ ý mọi thao tác sửa đều phải giữ tồn. Bước thay giữ chỉ có tác động khi sản phẩm đã chọn có cơ chế giữ tại mốc ấy. Nếu chỉ lưu giỏ dự kiến, phải thể hiện chưa cam kết nguồn, rồi phân xử nguồn ở bước chấp nhận đơn.

### 10.1. Dữ liệu tối thiểu cần mô tả

| Nhóm dữ liệu | Nội dung cần giữ | Mục đích |
| --- | --- | --- |
| Đối tượng và căn cứ | Giỏ, dòng nguồn, phiên bản, nhà bán, phần lượng | Không áp thao tác vào nhầm dòng hoặc nhầm bản |
| Ý định sửa | Mã yêu cầu, phạm vi trường, cấu hình trước/sau | Phân biệt gửi lại, sửa mới và xung đột nội dung |
| Định danh cấu hình | Biến thể, quy cách, mã tùy chọn, nội dung cá nhân hóa được xác nhận | Giao đúng hàng và dịch vụ; không suy từ nhãn mới |
| Quan hệ dòng | Dòng tách/gộp, lượng chuyển, dòng đích cuối | Theo dõi ý định và trả lời tab đang giữ mã cũ |
| Quyền và tiền | Phiên bản quy tắc, nền xét, tập nhận giảm, phân bổ từng đơn vị, phí dịch vụ/giao | Giải thích chênh lệch và quyền hoàn sau chấp nhận |
| Nguồn và thời hạn | Nguồn hàng, lượng giữ, năng lực khắc, chủ thể giữ, hạn và trạng thái chuyển | Không giữ trùng, giải phóng sai hay lấy hàng của giao dịch khác |
| Quyết định | Thành công/chặn/chưa rõ, lý do, thời điểm, lựa chọn cần khách đồng ý | Không biến trạng thái kỹ thuật thành lời hứa nghiệp vụ |
| Liên hệ đơn | Ý định đặt, đơn, bản cấu hình và phân bổ đã chấp nhận | Tách sửa giỏ khỏi sửa đơn và hoàn đúng lịch sử |

Nội dung cá nhân hóa có thể là thông tin riêng của khách. Chỉ thu và hiển thị phần cần để thực hiện, xác nhận và giải quyết giao dịch; không lấy việc gộp dòng làm lý do mở rộng phạm vi người được xem. Thông báo lỗi cần nói được cấu hình nào chưa hợp lệ mà không hiển thị nội dung của giỏ khác đang cạnh tranh nguồn.

### 10.2. Đầu ra khách và vận hành cần thấy

Khách cần biết một hay bao nhiêu đơn vị được đổi, phần nào giữ nguyên, tổng trước/sau và bản nào còn cần đồng ý. Kho cần thấy cấu hình của từng đơn vị đã nhận, không phải toàn bộ chuỗi bản nháp. Bộ phận xử lý khắc cần đúng nội dung và vị trí của bản được chấp nhận. Đối soát cần nối được một lần sửa, một ý định đặt, một phân bổ và các khoản thu/hoàn thực tế.

Không bắt mọi vai trò đọc cùng một bảng đầy đủ. Cần cùng một sự thật nghiệp vụ, nhưng mỗi bề mặt chỉ trình bày phần phù hợp. Chẳng hạn bản giỏ có thể cho sửa nháp, bản đơn chỉ cho xem lịch sử và tạo yêu cầu thay đổi; nút “sửa” trên hai bề mặt không được tạo ảo giác cùng quyền tác động.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca sau dùng chính sách và dữ kiện mục 7, trừ khi từng dòng nêu nhánh khác. Các nhánh thiếu nguồn, có giữ trước và tiền đến muộn là độc lập, không cộng dồn vào lịch sử thu/giao/hoàn thành công của ca chính.

| Mã | Điều kiện và sự kiện | Kết quả phải quan sát được |
| --- | --- | --- |
| CFG01 | E-09 đổi 1 trong 2 bình đen sang trắng khắc AN | Một đen, một trắng khắc AN, một túi; tổng bình vẫn 2; có liên hệ lượng chuyển |
| CFG02 | Chọn đổi toàn dòng lượng 2 | Hiển thị rõ phạm vi hai đơn vị; không tự áp nghĩa “một chiếc” của CFG01 |
| CFG03 | Chỉ gửi đổi màu trong thao tác cập nhật một phần | Không tự bỏ tùy chọn được giữ; kiểm tra tương thích rồi phản ánh rõ kết quả |
| CFG04 | Thao tác thay toàn cấu hình thiếu trường bắt buộc | Không nhận cấu hình thiếu hoặc giữ ngầm giá trị ẩn; yêu cầu bổ sung |
| CFG05 | Nội dung BÌNH có dấu, vị trí thân được cho phép | Lưu và xác nhận đúng nội dung đã chấp nhận; không tự bỏ dấu hoặc đổi chữ hoa/thường |
| CFG06 | Tổ hợp trắng–khắc nắp không còn cung cấp | Giải thích tổ hợp lỗi; không tự chuyển vị trí sang thân |
| CFG07 | Đích trắng khắc AN nhưng đã có trắng không khắc | Vẫn phân biệt hai cấu hình; không gộp mất nghĩa vụ khắc |
| CFG08 | Đích tương đương hoàn toàn dòng khác và cùng điều kiện | Gộp đúng lượng, trả dòng đích cuối; tính lại giá/hạn mức trên lượng sau gộp |
| CFG09 | E-09 của ca chính đủ điều kiện | Nền mã 1.020.000đ; phí khắc 40.000đ ngoài nền; phải trả 990.000đ |
| CFG10 | Phân bổ C100 trên A-1/B-1/T-1 | Giảm lần lượt 29.412/31.372/39.216đ; tổng giảm đúng 100.000đ |
| CFG11 | Đổi thứ tự hiển thị của bản đã chốt | Không đổi chủ thể nhận phần dư và hạn mức hoàn của từng đơn vị |
| CFG12 | Cấu hình có cùng tổng nhưng đổi nội dung khắc hoặc lịch giao | Không bỏ qua bước xác nhận nội dung chỉ vì tổng tiền không đổi |
| CFG13 | Giỏ chưa có cơ chế giữ, mới lưu Q8 | Không báo đã dành riêng trắng hoặc suất khắc; chưa tiêu lượt mã |
| CFG14 | I-17 tranh trắng cuối và thắng, đủ các nguồn | Một O-17 với đen 1/trắng 1/túi 1/khắc 1; không giữ lặp phôi trắng |
| CFG15 | Khách khác giữ trắng trước I-17 | Không tự nhận phần thiếu hoặc đổi về đen; không thu cho tập không được chấp nhận |
| CFG16 | Nhánh đang giữ đen 2, thay một sang trắng thành công | Sau thay chỉ giữ đen 1/trắng 1/túi 1/khắc 1; phần cũ không đổi không tự tranh với chính mình |
| CFG17 | Nhánh thay giữ thất bại, chính sách bảo toàn giữ cũ | Giữ cũ còn đúng đến hạn cũ nếu hợp lệ; không gia hạn vô hạn, không báo cấu hình mới thành công |
| CFG18 | Phản hồi E-09 mất rồi gửi lại cùng nội dung | Trả đúng kết quả cũ; không tách thêm chiếc thứ hai hay tạo thêm suất khắc |
| CFG19 | Cùng E-09 nhưng đổi tên thành BÌNH | Xung đột nội dung; không ghi đè hoặc cộng tác động |
| CFG20 | Thiết bị khác gửi sửa từ v7 sau khi E-09 đã nhận v8 | Không áp lên phần lượng/config mới chưa được nhìn thấy; trả phiên bản và lựa chọn cần xác nhận |
| CFG21 | Phản hồi kiểm tra nháp cũ đến sau nháp mới | Không ghép nhãn mới với giá cũ hoặc làm giỏ quay lùi |
| CFG22 | O-17 đã chấp nhận, tab giỏ gửi sửa cấu hình | Không sửa lịch sử O-17; chuyển đúng quy trình sửa đơn hoặc phần giỏ còn lại |
| CFG23 | B-1 được chấp nhận trả theo ca chính; gửi lại và nhận kết quả hoàn lặp | Quyền 328.628đ, khoản đang chờ chiếm hạn mức; khi thành công chỉ ghi một lần, ròng 661.372đ |
| CFG24 | Nhánh đã hết giữ, không tiếp tục, thực thu muộn 990.000đ tới lặp | Một khoản thực thu và một nghĩa vụ hoàn 990.000đ; không hồi sinh trắng hoặc khắc, không tạo khoản hoàn trùng |

Khi nghiệm thu, ngoài ảnh màn hình cần đối chiếu lượng trước/sau, nội dung cấu hình, phiên bản, phân bổ và bằng chứng nguồn ở mốc cam kết. Một tổng đúng vẫn có thể che lỗi đổi nhầm cả dòng, một số lượng đúng vẫn có thể che lỗi nội dung khắc và một khoản hoàn đúng vẫn chưa chứng minh hàng đã quay lại khả dụng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả dễ quan sát | Cách sửa yêu cầu |
| --- | --- | --- |
| Không phân biệt sửa một chiếc với toàn lượng dòng | Hai bình cùng đổi màu dù khách chỉ chọn một | Ghi lượng sửa và phần lượng giữ nguyên; kiểm tra tổng lượng sau tách |
| Coi trường không gửi là xóa tùy chọn | Mất khắc tên hoặc mất cấu phần mà khách muốn giữ | Phân biệt cập nhật trường với thay toàn cấu hình; định nghĩa thiếu/rỗng/xóa |
| So sánh cấu hình bằng nhãn màn hình | Nhầm các giá trị đổi tên hoặc bỏ mất khác biệt có ý nghĩa | Dùng định danh và quy tắc tương đương nghiệp vụ, giữ nhãn lịch sử để giải thích |
| Gộp chỉ vì cùng SKU | Mất tên khắc, nhà bán hoặc điều kiện mua | Khóa gộp phải bao quát cam kết; khác cấu hình thực hiện thì giữ riêng |
| Xóa dòng cũ trước khi kiểm tra được cấu hình mới | Giỏ mất hàng trong khi thay thế thất bại | Mô tả kết quả không áp thay và chính sách giữ cũ; không xóa trước một cách ngầm định |
| Chỉ cộng chênh lệch đơn giá | Sai ngưỡng mã, quà, phí hoặc phần dư phân bổ | Tính lại đúng tập phụ thuộc; tách nền xét và tập nhận giảm |
| Đưa phí dịch vụ vào nền mã theo thói quen | Ca G-17 tính giảm sai từng đơn vị dù tổng giảm có thể vẫn 100.000đ | Nêu rõ phí nào xét ngưỡng, nhận giảm hay không; nghiệm thu phân bổ đến đồng |
| Cùng tổng thì bỏ qua xác nhận | Khách nhận sai tên, lịch giao hoặc điều kiện trả | So sánh cả nội dung và quyền, không chỉ tổng |
| Coi giữ phôi và giữ sản phẩm là hai vật lý riêng | Một bình trắng bị chiếm hai lần, báo hết hàng giả | Mô tả đơn vị vật lý và năng lực dịch vụ riêng; không cộng trùng cùng nguồn |
| Dùng mã yêu cầu mới khi chưa rõ lần sửa trước | Tách hoặc đổi thêm phần lượng khác | Đối chiếu ý định cũ; trạng thái chưa rõ không đồng nghĩa thất bại |
| Áp bản cũ lên giỏ đã đổi | Ghi đè lựa chọn của thiết bị khác hoặc sửa nhầm dòng đích | Đối chiếu phiên bản/phạm vi còn sửa và yêu cầu xác nhận lại |
| Dùng tác vụ hạn cũ giải phóng nguồn mới đã chuyển sang đơn | Khách có đơn nhưng mất trắng hoặc suất khắc | Liên kết thời hạn với chủ thể và phiên bản giữ hiện hành; tách các mốc |
| Hoàn theo giá bình đen trước sửa hoặc giá trắng hiện tại | Hoàn 270.000đ hoặc 360.000đ thay 328.628đ | Dùng phân bổ và chính sách của B-1 đã được chấp nhận; tách phí dịch vụ |
| Hoàn tiền là tự nhập hàng cá nhân hóa vào bán được | Bán lại nhầm bình đã khắc AN hoặc nhân tồn | Tách hoàn tiền, nhận hiện vật và quyết định chất lượng/khả năng bán |

## Bài thực hành

Các bài độc lập với nhau và với ca G-17. Hãy tự lập cấu hình, lượng và sổ tiền trước khi mở đáp án. Các chính sách đều là giả định của bài để có một kết quả xác định, không phải quy tắc mặc định cho mọi cửa hàng.

### Bài 1. Sửa một phần dòng và nhận diện hai yêu cầu khác nhau

Giỏ có L-X gồm ba áo đen cỡ M, không in, cùng nhà bán; L-Y gồm một áo đen cỡ L đã in tên AN. Khách ở bản v12 yêu cầu E-51: “Đổi 1 chiếc của L-X sang cỡ L, in AN; giữ các điều kiện khác.” Tổ hợp đích hợp lệ và tương đương hoàn toàn L-Y. Chính sách cho gộp dòng chưa cam kết khi toàn bộ hàng, cấu hình, nhà bán và điều kiện mua tương đương; không có giá hoặc quyền được bảo lưu riêng. Giỏ chưa giữ nguồn và chưa đặt đơn.

1. Viết cấu trúc dòng và tổng lượng sau khi E-51 được chấp nhận. Có bắt buộc tạo thêm một dòng hiển thị thứ ba không?
2. Phản hồi E-51 bị mất, khách gửi lại nguyên yêu cầu. Dòng và lượng phải ra sao?
3. Một thông điệp dùng lại E-51 nhưng in tên BÌNH có được coi là cập nhật mới không? Nêu kết quả cần trả.
4. Thiết bị khác còn mở v12 yêu cầu đổi cả ba áo của L-X sang trắng. Vì sao không được âm thầm đổi hai chiếc còn lại hoặc đổi cả phần đã nhập L-Y?

<details>
<summary>Đáp án đối chiếu bài 1</summary>

1. L-X còn hai áo đen M không in. L-Y tăng thành hai áo đen L in AN. Tổng vẫn bốn áo. Không bắt buộc một dòng hiển thị thứ ba vì đích tương đương L-Y; cần lưu một chiếc chuyển từ L-X vào L-Y bởi E-51 và trả định danh đích cuối. Không cộng nguyên các tổng tiền cũ nếu lượng sau gộp làm thay đổi bậc giá hoặc quyền.
2. Trả kết quả của E-51; vẫn L-X × 2, L-Y × 2. Không lấy thêm một chiếc từ L-X vì lần đầu đã tác động thành công, dù khách chưa nhận phản hồi.
3. Không. Cùng mã nhưng khác cấu hình đích là xung đột nội dung. Chưa áp thêm và chưa đổi AN thành BÌNH; khách cần một ý định mới trên bản hiện tại nếu thật sự muốn thay tiếp.
4. Yêu cầu “cả ba” dựa trên trạng thái chưa biết E-51. Tự thu hẹp còn hai có thể sai ý khách; kéo theo chiếc đã vào L-Y có thể đổi cả nội dung và quyền mà thiết bị kia chưa nhìn thấy. Phải trả trạng thái hiện hành, phạm vi mới và xin xác nhận theo quy tắc xung đột, không tự suy ra một trong hai cách.

</details>

### Bài 2. Đổi dung tích, thêm phụ kiện và hoàn đúng đơn vị đã sửa

Giỏ có hai bình dung tích 500 ml giá hàng 200.000đ/chiếc và một túi giá 200.000đ. Khách đổi một bình thành 750 ml giá hàng 250.000đ, thêm gói quà riêng 20.000đ cho chính bình đổi. Giữ một bình 500 ml không gói. Các lựa chọn mới hợp lệ. Mã M60 giảm 60.000đ khi tiền hàng bình và túi ít nhất 600.000đ; chỉ tiền hàng ấy xét ngưỡng và nhận phân bổ giảm. Gói quà không xét ngưỡng, không nhận giảm. Phí giao 15.000đ, không nhận giảm.

Giảm được phân bổ tới từng đơn vị theo tỷ trọng, lấy phần nguyên rồi cấp phần dư theo phần lẻ giảm dần. Hai đơn vị có phần lẻ bằng nhau dùng thứ tự ổn định B500-1 trước T-1. Đơn O-52 được chấp nhận, thu và giao đủ theo bản mới. Sau đó bình 750 ml lỗi bên bán; chính sách ca này nhận trả và hoàn cả tiền hàng ròng lẫn gói quà 20.000đ, bảo lưu các món còn giữ và không hoàn phí giao.

1. Tính tổng dự kiến trước sửa và sau sửa; nêu lượng từng cấu hình.
2. Lập bảng phân bổ 60.000đ trên bình 500 ml, bình 750 ml và túi, đến đồng.
3. Tính nghĩa vụ hoàn bình 750 ml và tiền ròng sau hoàn thành công. Đối chiếu với các món còn giữ và phí.
4. Khoản hoàn đang chờ thì cùng hồ sơ bị gửi lại; sau đó hai thông báo thành công cho cùng giao dịch tới. Hệ thống phải giữ và ghi các con số nào?
5. Nếu khách tự bỏ gói quà ở màn hình giỏ sau khi O-52 đã chấp nhận, quyền hoàn của O-52 có tự giảm 20.000đ không?

<details>
<summary>Đáp án đối chiếu bài 2</summary>

1. Trước sửa hàng 600.000đ, đủ M60, tổng 600.000 − 60.000 + 15.000 = 555.000đ. Sau sửa có một bình 500 ml không gói, một bình 750 ml có gói, một túi. Nền hàng 650.000đ, gói 20.000đ, tổng 650.000 − 60.000 + 20.000 + 15.000 = 625.000đ, tăng 70.000đ. Tổng bình vẫn hai.
2. Tỷ trọng 200:250:200. Giảm lý tưởng của B500-1 và T-1 mỗi đơn vị là 18.461,5384…đ; bình 750 ml là 23.076,9230…đ. Phần nguyên tổng 59.998đ; đồng đầu thuộc bình 750 ml, đồng sau thuộc B500-1 theo quy tắc hòa. Kết quả giảm: B500-1 18.462đ, B750-1 23.077đ, T-1 18.461đ, tổng 60.000đ. Tiền hàng ròng tương ứng 181.538đ, 226.923đ, 181.539đ; tổng 590.000đ. Gói quà 20.000đ gắn riêng B750-1, không bị cộng vào mẫu số phân bổ.
3. Quyền hoàn 226.923 + 20.000 = 246.923đ. Ròng sau hoàn 625.000 − 246.923 = 378.077đ, bằng bình 500 ml 181.538 + túi 181.539 + phí 15.000. Không hoàn giá hàng trước giảm 250.000đ và cũng không lấy giá bình 500 ml của bản trước sửa.
4. Khi đang chờ, một nghĩa vụ 246.923đ chiếm hạn mức của B750-1; gửi lại không tạo nghĩa vụ thứ hai. Khi xác nhận thành công tới lặp, chỉ ghi thành công lũy kế 246.923đ, chờ 0đ; ròng vẫn 378.077đ. Việc hàng trả có được bán lại không là quyết định kiểm tra khác.
5. Không. Bản giỏ hiện tại không ghi đè cấu hình, tiền gói và chính sách của O-52. Nếu sửa đơn được chấp thuận riêng, phải có bản quyết định mới và đối soát tương ứng; không tự suy từ thao tác giỏ.

</details>

### Bài 3. Thay cấu hình đang có giữ và tiền đến sau khi hết hạn

Giỏ G-63 ở bước xác nhận đang giữ hai phôi cốc trắng cho hai cốc in cùng mẫu A, một suất in cho mỗi cốc. Hạn chờ thu của phương án cũ là 16:20. Khách lúc 16:10 muốn đổi **một cốc** sang mẫu B, vẫn dùng một phôi trắng nhưng cần loại suất in B; chỉ còn một suất B đang được người khác cùng đề nghị. Giá cốc có in là 180.000đ/chiếc, không có mã; phí giao 20.000đ cho đơn hai cốc. Giá và lịch giao hai mẫu như nhau. Chính sách thay giữ của ca: chỉ nhận phương án mới khi có đủ nguồn cho nó; nếu chưa thay được thì giữ nguyên phương án cũ đến hạn cũ nếu còn hợp lệ, không gia hạn do thử đổi. Một mã yêu cầu chỉ đại diện một lần sửa và một mã ý định chỉ đại diện một lần đặt.

Có ba nhánh độc lập:

- Nhánh A: E-63 thay thành công, khách đồng ý và đơn O-63 được chấp nhận; thu đủ 380.000đ lúc 16:15, sau đó chuyển sang phục vụ giao.
- Nhánh B: E-63 không nhận được suất B, phương án cũ còn hợp lệ; chưa có đặt mới hoặc thu nào.
- Nhánh C: phương án chưa thu đến 16:20, hết hạn hợp lệ và đã giải phóng; suất B sau đó thuộc khách khác. Thực nhận muộn 380.000đ lúc 16:22. Chính sách không tiếp tục đơn sau hết hạn khi thiếu nguồn và không tự thay mẫu.

1. Ở nhánh A, sau thay cần giữ bao nhiêu phôi trắng, suất A và suất B? Vì sao không giữ ba phôi hoặc thêm một phôi “cho dịch vụ”?
2. Ở nhánh B, hiển thị cấu hình nào và giữ cũ đến khi nào? Có được báo mẫu B đã nhận chỉ vì giá không tăng không?
3. E-63 thành công nhưng phản hồi mất; gửi lại cùng nội dung phải trả gì? Cùng mã nhưng sửa cả hai cốc thành B thì sao?
4. Ở nhánh A, tác vụ hết hạn chờ thu cũ chạy lúc 16:20 có được giải phóng nguồn đang phục vụ O-63 không?
5. Ở nhánh C, ghi nhận tiền, nghĩa vụ hoàn và quyền giữ nguồn ra sao? Thông báo thu muộn tới hai lần có làm tăng gấp đôi không?
6. Viết ba kết quả nghiệm thu quan sát được, tách các nhánh thay vì cộng chúng thành cùng một lịch sử.

<details>
<summary>Đáp án đối chiếu bài 3</summary>

1. Tổng phôi vẫn hai: một cho cốc mẫu A còn lại, một cho cốc mẫu B. Suất A còn một, suất B một. Sửa hình in không thêm cốc vật lý; phôi cho món in là chính phôi được giữ cho cốc đó, không một nguồn vật lý thứ ba. Cần kiểm tra thay suất A sang B và bảo toàn phần không đổi, không tự cạnh tranh với chính hai phôi đã giữ.
2. Vẫn hai cốc mẫu A theo phương án cũ, với hạn cũ 16:20, nếu cam kết ấy còn hợp lệ. Hiển thị thay chưa được áp do thiếu suất B và cho khách lựa chọn tiếp; không tự gia hạn, xóa giữ cũ hoặc nói B thành công. Giá như nhau không thay thế quyền có suất và xác nhận nội dung.
3. Trả kết quả/thông tin hiện tại của E-63, vẫn một A và một B, không đổi chiếc thứ hai. Cùng mã mà sửa cả hai là xung đột nội dung/phạm vi; không áp. Nếu khách thật sự muốn thay tiếp phải tạo ý định mới trên trạng thái hiện tại và kiểm tra nguồn còn lại.
4. Không. O-63 đã thu đúng hạn và chuyển sang nghĩa vụ phục vụ, nên hạn chờ thu cũ không còn căn cứ giải phóng nguồn của đơn này. Không có nghĩa mọi giữ đều kéo dài vô hạn: phải có vòng đời phục vụ và các căn cứ hủy riêng, nhưng không dùng lại tác vụ hạn của giai đoạn trước.
5. Ghi một khoản thực nhận 380.000đ và một nghĩa vụ hoàn 380.000đ; khi hoàn thành công, tiền ròng của nhánh C là 0đ. Không chiếm lại suất B của khách khác, không tự đổi về A và không hồi sinh cam kết cũ. Thông báo lặp của cùng khoản thu không tăng thực thu hay nghĩa vụ hoàn; một khoản chuyển khác thực sự phải được nhận diện riêng.
6. Ví dụ: (a) nhánh A, sau E-63 và gửi lại, kiểm tra phôi 2/suất A 1/suất B 1 và một O-63; (b) nhánh B, đổi thất bại không làm đổi cấu hình hoặc hạn 16:20 của giữ cũ; (c) nhánh C, sau thu muộn lặp, không có nguồn mới được cấp, thực thu/hoàn duy nhất 380.000đ và ròng 0đ khi hoàn thành công. Không cộng khoản thu của A với khoản thu muộn của C vì chúng là các diễn biến thay thế.

</details>

### Bài 4. Thiết kế sửa một phần vào dòng đích, thay giữ và hai lần hoàn

Ca độc lập: giỏ v21 của K-84 có X gồm hai cốc trắng không khắc, 150.000đ tiền hàng mỗi chiếc; Y gồm một cốc trắng khắc AN, 180.000đ tiền hàng cộng 20.000đ khắc; Z gồm một túi 90.000đ. Các cốc dùng chung nguồn phôi trắng; mỗi cốc khắc cần thêm một suất dịch vụ, không thêm một phôi. Cấu hình Y hợp lệ. Mã M60 giảm 60.000đ nếu tổng tiền hàng cốc và túi ít nhất 600.000đ; phí khắc không xét ngưỡng, không nhận giảm. Phân bổ giảm theo tỷ trọng tiền hàng tới từng đơn vị; phí giao 20.000đ không giảm.

Bước xác nhận đang giữ ba phôi trắng, một suất khắc và một túi đến 10:20 cho phương án cũ. E-84 lúc 10:10 đổi **một chiếc X** sang cấu hình trắng khắc AN như Y; mọi điều kiện còn lại tương đương để nhập vào Y. Giữ tổng ba cốc. Chính sách thay giữ: chỉ áp thành công khi đủ nguồn mới, phần không đổi không phải xin lại như nguồn mới; thất bại thì giữ phương án cũ đến hạn cũ, không gia hạn. Ở ca thành công, đủ suất khắc bổ sung, khách đồng ý bản mới, O-84 được chấp nhận và thu đủ lúc 10:15, sau đó xuất/giao đủ.

Sau giao, hai cốc khắc được định danh Y-U1 và Y-U2. Hai hồ sơ riêng lần lượt nhận trả mỗi cốc do lỗi bên bán; chính sách cho hoàn cả tiền hàng ròng và khắc, bảo lưu món còn giữ và mã, không hoàn phí giao. R84-1 đã được gửi hoàn nhưng còn chờ; R84-2 được nhận trả khi khoản đầu chưa có kết quả. Cuối cùng khoản đầu thành công, rồi khoản sau thành công. Không có khoản thu hoặc điều chỉnh nào khác.

1. Lập cấu trúc dòng, vết chuyển và lượng từng nguồn sau thay. Nếu chỉ còn một suất khắc tổng cộng thì kết quả phải khác thế nào?
2. Tính tổng cũ, nền mã mới, bảng phân bổ theo đơn vị và tổng mới. Giải thích vì sao thêm dịch vụ không nhất thiết làm tổng tăng.
3. Xác định bản khách cần đồng ý và kết quả của E-84 gửi lại, cùng mã đổi AN thành BÌNH, hoặc tab v21 đề nghị đổi cả hai X.
4. Tính quyền hoàn Y-U1, Y-U2; lập N/H/P và tiền thực giữ ở ba mốc: cả hai chờ, chỉ khoản đầu thành công, cả hai thành công.
5. Viết bốn GWT, có một ca tranh suất khắc cuối, một ca hồ sơ thứ hai nhắm lại Y-U1 và một ca tác vụ 10:20 sau khi đã thu/phục vụ.
6. Xác định dữ kiện giao cho kho, người khắc và đối soát; nêu vì sao hoàn Y-U1 không tự tăng nguồn cốc trắng không khắc bán được.

<details>
<summary>Đáp án đối chiếu bài 4</summary>

1. X còn một cốc không khắc, Y thành hai cốc khắc AN, Z vẫn một túi; lưu E-84 chuyển một chiếc từ X vào Y. Sau thay thành công giữ **ba phôi trắng, hai suất khắc, một túi**; chỉ tăng thêm một suất khắc, không tăng phôi từ ba lên bốn. Nếu chỉ một suất khắc tổng cộng thì không đủ phương án mới: giữ cấu hình/giữ cũ ba phôi, một suất, một túi đến 10:20 nếu còn hợp lệ, báo thay chưa được áp. Không nói Y × 2 đã được cam kết.
2. Cũ: hàng 2 × 150.000 + 180.000 + 90.000 = 570.000đ, chưa đạt M60; khắc 20.000đ và giao 20.000đ, tổng **610.000đ**. Mới: hàng 150.000 + 2 × 180.000 + 90.000 = **600.000đ**, đủ M60; khắc 40.000đ, giao 20.000đ. Giảm X 15.000đ, Y-U1 18.000đ, Y-U2 18.000đ, Z 9.000đ; tổng 60.000đ không có phần dư. Ròng X 135.000đ, mỗi Y 162.000 + 20.000 = **182.000đ**, Z 81.000đ. Tổng mới **600.000đ**, giảm 10.000đ so với cũ: thêm 30.000đ tiền hàng và 20.000đ khắc nhưng phát sinh 60.000đ giảm.
3. Bản mới phải gắn v22, X × 1/Y × 2/Z × 1, AN đúng vị trí đã chọn, giảm theo đơn vị, nguồn và tổng 600.000đ; cùng tổng hay tổng thấp hơn cũng không thay sự đồng ý về cấu hình. E-84 gửi lại trả vết chuyển và kết quả cũ, không đổi chiếc X còn lại. Cùng mã đổi tên là xung đột. Tab v21 đổi cả hai X phải đối chiếu bản mới và hỏi lại phạm vi, không tự diễn giải thành đổi một chiếc hoặc kéo thêm chiếc đã vào Y.
4. Mỗi Y có quyền 182.000đ, hai quyền tổng 364.000đ. Khi cả hai hoàn chờ: N = 236.000đ, H = 0đ, P = 364.000đ, thực giữ 600.000đ. Khi khoản đầu thành công: N vẫn 236.000đ, H = 182.000đ, P = 182.000đ, thực giữ 418.000đ. Cả hai xong: N = 236.000đ, H = 364.000đ, P = 0đ, thực giữ 236.000đ = X 135.000 + Z 81.000 + giao 20.000. Một yêu cầu lặp không được tạo thêm 182.000đ; khoản đang chờ không bị bỏ khỏi hạn mức chỉ vì chưa thấy thành công.
5. Ví dụ: (a) đã có giữ cũ và suất bổ sung bị khách khác chiếm, khi E-84 đề nghị thay thì giữ cũ đến 10:20 và không công bố Y × 2 thành công; (b) E-84 đã thành công, khi gửi lại thì ba phôi/hai suất/một túi và vết X→Y không đổi; (c) R84-1 đã nhận Y-U1, khi hồ sơ khác nhắm lại Y-U1 thì không cấp thêm quyền dù RF84-1 còn chờ; Y-U2 phải là đơn vị khác có căn cứ riêng; (d) O-84 đã thu đủ 10:15 và chuyển phục vụ, khi tác vụ hạn 10:20 tới thì không giải phóng nguồn của đơn đang phục vụ. Các nhánh tranh nguồn và thành công không cộng chung.
6. Kho nhận cấu hình và lượng của bản O-84; người khắc nhận AN/vị trí trên đúng hai đơn vị Y; đối soát giữ vết E-84, bản đồng ý, bảng giảm, hai đơn vị trả và hai giao dịch hoàn riêng. Hiện vật đã khắc có đặc tính khác cốc không khắc: nhận về và hoàn tiền không chứng minh đủ điều kiện bán lại; phải có kiểm nhận/chuyển trạng thái riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chỉ đổi màu” chưa đủ nếu không biết đó là cập nhật một trường hay thay toàn cấu hình?
2. Một cấu hình mới có cùng tổng tiền với cấu hình cũ có thể vẫn cần khách xác nhận lại những gì?
3. Khi đích sửa tương đương một dòng khác, cần lưu dữ kiện nào ngoài tổng lượng sau gộp?
4. Vì sao giữ một bình trắng và một suất khắc khác với giữ hai bình trắng cho cùng món?
5. Có thể kết luận một lần thay giữ đã thất bại chỉ vì màn hình báo mất kết nối không? Tác động tới lần gửi tiếp là gì?
6. Sau khi đã hoàn B-1 của O-17, vì sao không được dùng cấu hình hoặc giá giỏ hiện tại để tái tạo quyền hoàn hay tự tăng tồn trắng không khắc?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Cập nhật một trường bảo toàn trường không bị sửa nếu còn tương thích; thay toàn cấu hình phải đủ dữ kiện bắt buộc. Không gửi không tự có nghĩa xóa, nên thiếu định nghĩa có thể làm mất tên khắc hoặc giữ tùy chọn ẩn trái ý khách.
2. Phần lượng, màu/biến thể, nội dung cá nhân hóa, vị trí thực hiện, lịch giao và điều kiện trả có thể đổi dù số phải trả bằng nhau. Khách cần đồng ý bản nội dung mới, không chỉ một con số.
3. Cần dòng nguồn, lượng chuyển, ý định sửa, phiên bản căn cứ, dòng đích cuối và quy tắc tương đương. Tổng lượng đúng không chứng minh đã đổi đúng một chiếc hay đủ căn cứ trả kết quả cho tab cũ.
4. Bình trắng là phôi vật lý của chính món được giao; suất khắc là khả năng thực hiện một công việc. Đếm phôi lần nữa sẽ làm hụt tồn giả, trong khi bỏ suất khắc lại có thể nhận việc không còn năng lực thực hiện.
5. Không. Kết quả có thể đã áp nhưng phản hồi mất; cần đối chiếu cùng ý định trước. Gửi mã mới hoặc khôi phục giữ cũ ngay có thể tách thêm chiếc hoặc nhân nguồn. Gửi lại cùng nội dung phải gắn kết quả cũ, không là một lần sửa mới.
6. O-17 đã chốt B-1 trắng khắc AN, tiền ròng hàng 288.628đ và phí khắc 40.000đ. Bản giỏ không thay được lịch sử; quyền B-1 đã xử lý không được cấp lại, còn hiện vật đã khắc phải qua kiểm nhận riêng trước quyết định bán được.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt trường tham khảo, biến thể, cấu hình thực hiện và dữ kiện do hệ thống tính; không cho khách sửa trực tiếp giá hoặc tồn.
- [ ] Mỗi yêu cầu xác định giỏ/dòng/phần lượng, bản căn cứ và rõ cập nhật trường hay thay toàn cấu hình.
- [ ] Trường không gửi, rỗng và xóa có kết quả riêng; tổ hợp thiếu/không được hỗ trợ không tự chuyển sang cấu hình gần giống.
- [ ] Tách–gộp bảo toàn lượng, lưu lượng chuyển và đích cuối; khác nhà bán/nội dung thực hiện vẫn không gộp.
- [ ] Phân bổ C100 đúng 29.412/31.372/39.216đ; khắc ngoài nền và tổng phải trả Q8 đúng 990.000đ.
- [ ] Bản được khách đồng ý gồm đúng AN/vị trí thân, phần lượng và bảng tiền; phản hồi cũ không ghép nhãn mới với giá cũ.
- [ ] Nguồn chấp nhận đen 1/trắng 1/túi 1/khắc 1; phôi trắng không bị giữ hai lần cho cùng món.
- [ ] Nhánh thay giữ thất bại bảo toàn phương án cũ đúng hạn cũ; chưa biết kết quả không bị coi như thất bại chắc chắn.
- [ ] E-09 và I-17 gửi lại không tách hay giữ thêm; cùng mã khác nội dung trả xung đột trước khi gây tác động mới.
- [ ] Tác vụ hạn chờ thu không giải phóng nghĩa vụ đã thu đúng hạn/chuyển phục vụ; thu muộn thiếu nguồn có nghĩa vụ hoàn riêng.
- [ ] B-1 hoàn đúng một lần 328.628đ; khi chờ vẫn chiếm hạn mức, thành công ròng 661.372đ và không tự nhập trắng không khắc.
- [ ] Chứng từ kho/khắc/đối soát cùng bản cam kết nhưng chỉ hiển thị nội dung cá nhân hóa cần thiết cho đúng vai trò.

## Ghi nhớ

Kết luận: xử lý đúng thay đổi cấu hình là bảo toàn ý định và ranh giới cam kết. Trước chấp nhận, khách cần một phương án hợp lệ cùng bản tiền và nguồn được giải thích rõ; sau chấp nhận, đơn phải giữ đúng cấu hình và phân bổ lịch sử. Tách/gộp dòng, gửi lại, thay giữ và trả một phần đều phải dẫn tới cùng một kết quả có thể đối chiếu về hàng, tiền và quyền lợi.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng đối chiếu khả năng và giới hạn mô hình của từng nền tảng; chính sách M60/C100, thời hạn, suất khắc và tiền hoàn trong bài là giả định nghiệp vụ của các ca, không được suy thành mặc định của các nền tảng.

1. [Shopify Developers — Ajax Cart API](https://shopify.dev/docs/api/ajax/reference/cart). Tra phần thay đổi dòng và thuộc tính: cùng biến thể có thể nằm ở nhiều dòng; bộ thuộc tính được thay toàn bộ khi cập nhật `properties`. Dùng để rà yêu cầu định danh dòng và tránh mất tùy chọn, không coi khóa dòng là định danh lịch sử bất biến.
2. [Shopify Developers — Product template: Line item properties](https://shopify.dev/docs/storefronts/themes/architecture/templates/product/overview). Tra cách thu thông tin bổ sung trên sản phẩm, gồm nội dung khắc hoặc cá nhân hóa; dùng để phân biệt lựa chọn biến thể với thuộc tính thực hiện được khách cung cấp.
3. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts). Tra hành động cập nhật, dữ liệu phiên bản và trường tùy chỉnh của dòng; dùng đối chiếu việc chọn đúng đối tượng và mô tả trường được sửa, không mặc định một nhãn giỏ mới là toàn bộ cam kết đã được giải quyết.
