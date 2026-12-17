# Xác định thuộc tính chung và thuộc tính riêng theo ngành hàng

> Trọng tâm là xác định thông tin nào mô tả được nhiều ngành hàng với cùng một ý nghĩa, thông tin nào chỉ có giá trị trong một ngành hàng và thông tin nào phải gắn tới đúng biến thể khách mua. Nguyên tắc cốt lõi: không dùng một bộ trường thật dài cho mọi sản phẩm, và cũng không để thay đổi mô tả danh mục làm đổi giá, lượng giữ hay quyền hoàn của dòng đơn đã chốt.

## Mục tiêu học tập

- Phân loại thuộc tính thành phần dùng chung, phần riêng theo ngành hàng và dữ liệu không nên đặt trong bộ thuộc tính sản phẩm.
- Xác định phạm vi áp dụng, kiểu giá trị, đơn vị, điều kiện bắt buộc và mức lưu cho một thuộc tính.
- Phân biệt thuộc tính mô tả với thuộc tính tạo lựa chọn bán, rồi nối lựa chọn đó tới đúng giá, ưu đãi và nguồn tồn.
- Thiết kế quy tắc kiểm tra cho dữ liệu thiếu, không áp dụng, giá trị lạ và thay đổi ngành hàng.
- Viết tiêu chí nghiệm thu để thông tin hiện trên trang sản phẩm nhất quán với giỏ, dòng đơn và hậu mãi.

## 1. Bộ thuộc tính phải phục vụ quyết định mua và thực hiện cam kết

Thuộc tính sản phẩm không phải danh sách mọi điều hệ thống biết về một món hàng. Trong phạm vi thương mại điện tử, bộ thuộc tính giúp trả lời những câu hỏi cụ thể: khách đang chọn thứ gì, các lựa chọn khác nhau thế nào, món nào đủ điều kiện bán hoặc hưởng ưu đãi, kho phải lấy đúng biến thể nào và khi trả hàng cần đối chiếu đặc điểm nào.

Một chiếc áo cần cỡ áo; một bình giữ nhiệt cần dung tích; một tệp âm thanh cần định dạng và điều kiện sử dụng. Bắt tất cả điền `size`, `volume` và `file_format` vừa gây dữ liệu giả vừa khiến người vận hành không biết trường nào thực sự quan trọng. Ngược lại, chỉ cho nhập tên và một đoạn mô tả tự do khiến bộ lọc, kiểm tra lựa chọn và đối chiếu hàng trả không có căn cứ nhất quán.

Bài học tập trung vào đặc tả nghiệp vụ của danh mục. Không trình bày lại kỹ thuật thu thập yêu cầu BA chung, không chọn một nền tảng hay mô hình cơ sở dữ liệu bắt buộc. Tên cửa hàng, mã và chính sách dưới đây là giả định học tập. Chúng phải được coi là chính sách của từng ví dụ, không phải quy tắc mặc định của mọi ngành hàng.

### 1.1. Bắt đầu bằng ý nghĩa, không bắt đầu bằng tên trường

Hai trường cùng tên chưa chắc cùng khái niệm. `size` của áo là cỡ mặc, của vali có thể là kích thước hành lý, còn của tệp số có thể là dung lượng dữ liệu. Dùng chung một mã chỉ vì cùng có chữ “kích thước” sẽ làm sai kiểu giá trị, đơn vị và điều kiện kiểm tra.

Ngược lại, hai bộ phận có thể gọi “dung tích” và “thể tích chứa” nhưng cùng mô tả sức chứa hữu dụng của cùng loại bình với cùng cách đo. Khi đó cần thống nhất một định nghĩa và quy tắc đơn vị thay vì duy trì hai trường không rõ quan hệ.

Với mỗi thuộc tính được đề xuất, BA cần ghi được:

1. Nó mô tả đặc điểm nào và phục vụ quyết định nào?
2. Nó áp dụng cho đối tượng nào, trong ngành hàng nào?
3. Khách có được chọn giá trị đó khi mua không?
4. Thay giá trị có thể làm đổi món được giao, giá, ưu đãi hoặc nguồn hàng không?
5. Khi giá trị chưa biết hoặc không áp dụng, hệ thống phải làm gì?

Một trường không trả lời được những câu này chưa sẵn sàng để đưa vào bộ thuộc tính chính thức.

## 2. Phân biệt ba lớp: chung, riêng và dữ liệu giao dịch

### 2.1. Thuộc tính chung là hợp đồng ngữ nghĩa dùng lại được

“Chung” nghĩa là dùng cùng định nghĩa và quy tắc ở các phạm vi đã được xác nhận, không có nghĩa mọi sản phẩm phải có giá trị. Một số trường định danh và trình bày có thể dùng xuyên danh mục; một số thuộc tính chuyên môn được tái sử dụng giữa vài ngành hàng nhưng vẫn cần khai báo điều kiện áp dụng.

| Nhóm | Ví dụ | Cách đặc tả đúng | Điều không được suy ra |
|---|---|---|---|
| Định danh chung | Mã sản phẩm nội bộ, tên hiển thị | Có quy tắc nhận diện, độ ổn định và ngôn ngữ hiển thị rõ | Tên giống nhau nghĩa là cùng mặt hàng bán |
| Phân loại | Ngành hàng chuẩn | Gắn tới mã ngành hàng có kiểm soát; có quy tắc nhiều phân loại nếu cho phép | Mọi chuyên mục tiếp thị đều là ngành hàng quyết định bộ trường |
| Thông tin thương hiệu | Thương hiệu được xác nhận | Dùng mã/giá trị có kiểm soát; quy định ngành nào bắt buộc | Hàng không có thương hiệu phải nhận một thương hiệu giả |
| Thuộc tính dùng lại có điều kiện | Màu sắc, vật liệu | Dùng chung khi cùng ngữ nghĩa; mỗi ngành xác định miền giá trị và mức lưu | Màu ở mọi ngành đều tạo biến thể hoặc có cùng danh sách giá trị |
| Thông tin nội dung | Tên, mô tả ngắn, hình ảnh | Giữ vai trò trình bày và quan hệ tới đúng lựa chọn | Một ảnh đại diện chứng minh mọi biến thể có cùng màu |

Một thuộc tính có thể chung về định nghĩa nhưng riêng về ràng buộc. Ví dụ, cửa hàng thống nhất `color_code` để phân biệt màu khách nhận; ngành áo yêu cầu màu ở biến thể, còn một mẫu đồ gỗ chỉ có một màu nên giá trị có thể được kế thừa từ sản phẩm. Hai cách lưu vẫn phải thể hiện cùng ý nghĩa khi khách chọn mua.

### 2.2. Thuộc tính riêng xuất phát từ cách chọn và đáp ứng của ngành hàng

| Ngành hàng mẫu | Thuộc tính riêng đáng xem xét | Quyết định được hỗ trợ | Điểm cần chốt trước khi dùng |
|---|---|---|---|
| Áo | Hệ cỡ, cỡ áo, kiểu dáng, thành phần vải | Chọn đúng cỡ, so sánh mẫu, lấy đúng biến thể | “M” thuộc hệ cỡ nào; cỡ là lựa chọn bán hay chỉ nội dung mô tả |
| Bình giữ nhiệt | Dung tích, vật liệu thân, kiểu nắp | So sánh sức chứa, chọn bản bán, đối chiếu hàng giao | Dung tích theo đơn vị nào; một hộp chứa mấy bình; có bán riêng nắp không |
| Đèn điện | Điện áp sử dụng, công suất, kiểu đầu nối | Kiểm tra phù hợp nhu cầu và chọn bản đúng | Giá trị là định mức hay khả năng điều chỉnh; đầu nối có thay đổi vật phẩm giao không |
| Nội dung số | Định dạng, ngôn ngữ nội dung, phạm vi quyền sử dụng | Chọn bản có thể sử dụng và xác định nghĩa vụ cấp quyền | Ngôn ngữ giao diện không thay thế ngôn ngữ tệp; quyền cá nhân không đồng nghĩa quyền doanh nghiệp |

Danh sách trên là gợi ý phân tích, chưa phải bộ trường bắt buộc cho mọi cửa hàng. Một ngành hàng có thể cần thêm thông tin hoặc bỏ một trường không có tác dụng trong mô hình của mình. Khi nội dung chạm tới tiêu chuẩn an toàn, chứng nhận hoặc yêu cầu pháp lý, phải có căn cứ riêng đã được xác minh; không tự biến một nhãn tiếp thị thành chứng nhận.

### 2.3. Những giá trị không nên bị gộp vào thuộc tính mô tả

| Dữ liệu | Phạm vi nghiệp vụ phù hợp | Vì sao không coi là đặc điểm cố định của sản phẩm |
|---|---|---|
| Giá phải trả | Chào bán, bảng giá, giỏ và điều kiện đã chốt | Có thể đổi theo bên bán, tài khoản, số lượng, tiền tệ và thời điểm |
| Quyền dùng mã | Chính sách và giao dịch của chủ thể đủ điều kiện | Không phải mọi khách mua cùng sản phẩm đều được dùng |
| Lượng khả dụng | Nguồn tồn, kho, giữ chỗ và các cam kết | Hai kho có thể có lượng khác nhau; thêm vào giỏ chưa chắc giữ được hàng |
| Phí và khả năng giao | Địa chỉ, nhóm hàng, dịch vụ và điều kiện mua | Không thể có một con số cố định đúng cho mọi nơi nhận |
| Số tiền được hoàn | Dòng đơn đã chốt, phần lượng đủ điều kiện và lịch sử xử lý | Không được lấy giá danh mục hiện tại để thay thế tiền thực trả của đơn cũ |
| Trạng thái đã thanh toán/đã giao | Bằng chứng giao dịch | Không phải thuộc tính của mẫu sản phẩm và không dùng làm bộ lọc mô tả |

Các dữ liệu này vẫn cần liên kết tới sản phẩm và biến thể, nhưng không được vì cần liên kết mà trộn nguồn chuẩn của chúng vào cùng một bộ trường.

## 3. Xác định mức lưu và quan hệ giữa thuộc tính với lựa chọn bán

### 3.1. Bốn mức cần phân biệt

Một thông tin có thể thuộc mẫu sản phẩm, biến thể được bán, chào bán cụ thể hoặc dòng đơn. Không chọn mức lưu chỉ theo nơi thuận tiện nhập liệu.

| Mức | Câu hỏi trả lời | Ví dụ của cửa hàng mẫu | Rủi ro đặt sai mức |
|---|---|---|---|
| Sản phẩm | Đặc điểm nào đúng cho mọi lựa chọn trong mẫu này? | Dòng áo C01 có kiểu cổ tròn và thành phần vải giống nhau ở các cỡ | Đặt cỡ M ở sản phẩm cha khiến cỡ L thừa hưởng sai |
| Biến thể/lựa chọn bán | Khách đang chọn đúng đơn vị bán nào? | Áo đỏ cỡ M; bình xanh 750 ml | Không nối được lượng giữ tới đúng màu/cỡ/dung tích |
| Chào bán | Bên bán đang đề nghị bán lựa chọn đó theo điều kiện nào? | Cùng áo M nhưng hai nhà bán có giá và nguồn hàng khác nhau | Gộp nhầm quyền ưu đãi, tồn và trách nhiệm thực hiện |
| Dòng đơn đã chốt | Khách đã chấp nhận mô tả và điều kiện nào? | Áo đỏ M, mã biến thể, giá sau giảm và lượng 2 tại lúc đặt | Đổi danh mục làm lịch sử đơn cũ đổi theo |

Dòng đơn không nhất thiết sao chép toàn bộ hồ sơ kỹ thuật sản phẩm. Cần giữ hoặc truy xuất được phiên bản bất biến của những thông tin có ý nghĩa với cam kết đã chấp nhận: lựa chọn, đơn vị bán, số lượng, mô tả cần đối chiếu và căn cứ giá/ưu đãi. Phạm vi cụ thể phải được chốt theo nhu cầu thực hiện và hậu mãi, không mặc định sao chép mọi trường hay chỉ lưu một mã rồi tra dữ liệu hiện tại.

### 3.2. Thuộc tính tạo biến thể khác thuộc tính chỉ để mô tả

Đặt câu hỏi: **Nếu thay giá trị, khách có coi đây là món khác cần xác nhận, và kho có phải chọn tài nguyên khác để giao không?** Nếu có, thường phải thể hiện thành lựa chọn bán được nhận diện riêng trong mô hình đã chọn.

- Với áo, màu đỏ và màu xanh có thể tạo hai lựa chọn; cỡ M và L cũng vậy. Áo đỏ M phải nối đúng tới nguồn tồn của nó, không giữ áo xanh M để bù mà không có xác nhận.
- Với bình, 500 ml và 750 ml có thể là hai lựa chọn bán, dù giao diện gộp chúng trong một trang.
- “Phong cách tối giản” có thể chỉ là nhãn mô tả, không nên tự sinh SKU riêng cho mỗi nhãn.
- “Khách thích màu xanh” là sở thích của khách, không phải màu của hàng đã chốt.
- Một lựa chọn khắc tên theo yêu cầu có thể ảnh hưởng khả năng đổi trả hoặc quy trình sản xuất mà không có tồn thành phẩm riêng. Không ép mọi cấu hình thành biến thể tồn kho; cần mô tả rõ cấu hình đã chấp nhận và tài nguyên thực sự phải giữ.

Không tạo mọi tích Descartes chỉ vì đã định nghĩa nhiều thuộc tính. Nếu mẫu áo chỉ sản xuất đỏ M, đỏ L và xanh M thì tổ hợp xanh L không tự trở thành mặt hàng có thể mua. Bộ tổ hợp được phép bán là dữ liệu cần xác nhận, khác với danh sách giá trị có thể chọn của từng thuộc tính.

### 3.3. Kế thừa phải có quy tắc ưu tiên và điều kiện ghi đè

Một sản phẩm cha khai báo vật liệu có thể giúp giảm nhập lặp cho các biến thể giống nhau. Tuy nhiên, nếu một biến thể dùng vật liệu khác thì phải chốt: cho phép ghi đè có kiểm soát hay phải tách thành sản phẩm khác. Cấm vừa hiển thị vật liệu cha ở trang chi tiết vừa dùng vật liệu con cho quyết định ưu đãi mà không giải thích.

Quy tắc ví dụ của cửa hàng mẫu:

1. Giá trị ở sản phẩm cha chỉ được kế thừa khi thuộc tính cho phép và đúng phạm vi áp dụng.
2. Giá trị riêng của biến thể có ưu tiên nếu thuộc tính cho phép ghi đè; lịch sử và người xác nhận thay đổi phải truy vết được.
3. Nếu thuộc tính được khai báo “giống nhau cho mọi biến thể” nhưng có biến thể khác, không im lặng bỏ qua. Bản ghi cần được sửa hoặc chuyển cấu trúc theo chính sách.
4. Giá và tồn không kế thừa từ trường mô tả của sản phẩm cha để chốt giao dịch.
5. Thông tin đã chốt của đơn cũ không thay đổi vì cha hoặc con được sửa sau đó.

## 4. Đặc tả một thuộc tính như một hợp đồng dữ liệu có ý nghĩa

Một định nghĩa thuộc tính cần nhiều hơn `tên + kiểu text`. Bảng sau minh họa hợp đồng cho vài thuộc tính trong cửa hàng mẫu, không phải yêu cầu triển khai theo một công nghệ cụ thể.

| Thuộc tính | Ngữ nghĩa và phạm vi | Kiểu/đơn vị | Mức và tính bắt buộc | Kiểm tra quan trọng |
|---|---|---|---|---|
| `apparel_size` | Cỡ mặc của áo trong hệ cỡ của mẫu | Mã trong tập cỡ đã công bố | Biến thể; bắt buộc trước khi cho đặt áo | Không nhận “750 ml”; cỡ phải thuộc hệ áp dụng, tổ hợp phải tồn tại |
| `color_code` | Màu vật phẩm khách được giao | Mã màu có tên hiển thị | Biến thể nếu là lựa chọn; có thể kế thừa khi chỉ một màu | Không gộp hai màu khác nhau chỉ vì tên dịch trùng |
| `bottle_capacity` | Dung tích công bố của bình trong ví dụ | Số dương, đơn vị chuẩn ml | Biến thể; bắt buộc khi dung tích tạo lựa chọn bán | 0, số âm và đơn vị không hỗ trợ bị từ chối; 0,75 l có thể được chuẩn hóa thành 750 ml |
| `body_material` | Vật liệu thân, không bao gồm nắp nếu chưa nêu | Mã vật liệu hoặc cấu trúc đã định nghĩa | Mức sản phẩm/biến thể theo thực tế; áp dụng bình | Không suy vật liệu nắp từ vật liệu thân |
| `fabric_composition` | Thành phần vải được xác nhận cho mẫu áo | Danh sách vật liệu và tỷ lệ theo quy tắc cửa hàng | Mức sản phẩm nếu mọi cỡ/màu giống nhau | Phải nêu tỷ lệ là phần trăm và tổng theo quy tắc đã công bố; không lấy nhãn “cotton” thay mọi tỷ lệ |
| `content_language` | Ngôn ngữ của nội dung số được cung cấp | Mã ngôn ngữ có tên hiển thị | Bản nội dung; bắt buộc khi ảnh hưởng lựa chọn | Không lấy ngôn ngữ trang web làm giá trị mặc định không có bằng chứng |

### 4.1. Tách mã chuẩn khỏi tên hiển thị

Tên có thể được sửa để dễ đọc hoặc dịch sang ngôn ngữ khác. Mã dùng cho liên kết và quy tắc không được thay theo từng lần chỉnh chữ. Trong ví dụ, mã `RED` có thể hiển thị “Đỏ”, nhưng không được coi “Đỏ rượu” tự do nhập thêm là cùng màu khi chưa có quy tắc ánh xạ.

Một giá trị tự do có thể phù hợp cho phần mô tả dài, nhưng không nên trực tiếp làm điều kiện giảm giá, bộ lọc hay định danh biến thể khi cần kết quả nhất quán. Nếu cho phép đề xuất giá trị mới, phải có trạng thái chờ chuẩn hóa và cách ngăn nó được dùng như một giá trị đã duyệt.

### 4.2. Đơn vị chuẩn và đơn vị hiển thị không được lẫn nhau

Cửa hàng có thể hiển thị 0,75 l nhưng so sánh theo 750 ml sau chuẩn hóa. Phải chốt cách chuyển đổi, số chữ số và miền giá trị; không chỉ loại bỏ ký tự chữ rồi coi phần số còn lại là dữ liệu chuẩn. Chuỗi “750” thiếu đơn vị cần được xử lý theo hợp đồng trường, không đoán khác nhau tùy màn hình.

“Chiều dài 30 cm” và “dung tích 30 ml” là hai đại lượng khác nhau dù đều là số. Khi đặc tả nhập dữ liệu hoặc bộ lọc, cần giữ đại lượng cùng đơn vị để không có quy tắc khoảng số vô nghĩa.

### 4.3. Dữ liệu thiếu, không áp dụng và giá trị rỗng có ý nghĩa khác nhau

| Tình trạng | Ví dụ | Hành vi nghiệp vụ nên xác định |
|---|---|---|
| Chưa biết nhưng cần có | Chưa xác nhận dung tích của bình | Giữ trạng thái thiếu; nếu là thông tin bắt buộc cho bán thì chưa cho xuất bản/chốt lựa chọn đó |
| Không áp dụng | Cỡ áo đối với bình giữ nhiệt | Không yêu cầu nhập cỡ; không hiển thị “Cỡ: 0” hay dùng “Khác” để vượt kiểm tra |
| Có giá trị hợp lệ là không có | Mẫu bán không kèm dây đeo, khi đây là thuộc tính được định nghĩa | Dùng giá trị có nghĩa đã chốt; không tự đồng nhất với chưa nhập |
| Chưa duyệt | Nhân viên đề xuất vật liệu mới | Không coi là vật liệu được xác minh; có luồng duyệt hoặc sửa |
| Giá trị đã hết hiệu lực cho bán mới | Một mã cỡ không còn sử dụng | Không cho dùng mới nếu chính sách cấm, nhưng giữ khả năng đọc đơn và phiên bản cũ |

Không dùng số 0 để thay thế cho mọi thiếu hụt, không tự lấp dữ liệu mẫu vào hàng thật. Đặc biệt, một sản phẩm hiển thị được không đồng nghĩa mọi lựa chọn trong đó đã đủ điều kiện mua.

## 5. Liên kết bộ thuộc tính với giá, ưu đãi, tồn và hậu mãi

### 5.1. Quy tắc ưu đãi phải tham chiếu đúng đối tượng

Một chương trình “giảm cho áo” cần xác định ngành hàng theo phiên bản và phạm vi nào. Một chương trình “giảm cho áo đỏ M” phải biết mã biến thể và giá trị đã xác nhận, không tìm chữ “đỏ M” trong tên sản phẩm. Một bộ quà có áo và bình không tự được hưởng giảm của áo cho cả bộ nếu chính sách không nói vậy.

Cần chốt riêng:

- Thuộc tính chỉ để tìm kiếm hay tham gia điều kiện ưu đãi?
- Điều kiện xét ở dòng, toàn giỏ hay thành phần của gói?
- Khi sửa ngành hàng hoặc thuộc tính trong lúc khách chốt, có phải tính lại và xác nhận không?
- Ưu đãi đã phân bổ cho đơn cũ được giữ như thế nào khi trả một phần?

Không để nhân viên sửa ngành hàng sau bán làm thay đổi số tiền được hoàn của dòng cũ. Nếu phát hiện mô tả sai gây ảnh hưởng cam kết, cần luồng xử lý sai lệch có chủ sở hữu; không sửa lịch sử để che sai sót.

### 5.2. Lượng giữ phải theo tài nguyên thực sự được bán

Giỏ chọn áo đỏ M phải giữ nguồn áo đỏ M, không chỉ giữ sản phẩm cha “áo C01”. Bộ lọc cho biết mẫu có cỡ M nhưng không chứng minh biến thể M còn khả dụng ở kho có thể giao. Cỡ, màu và mã biến thể cần nối được tới đúng lượng hàng, còn khả dụng phải được kiểm tra theo trạng thái thực tế tại điểm chốt.

Với gói ghép, thuộc tính của gói không thay thế cấu phần cần cấp. Bán một bộ hai cốc màu khác nhau phải biết từng thành phần, lượng và nguồn tồn. Gọi bộ đó là “Màu: nhiều màu” không đủ để giữ hàng hay đối chiếu trả lại một chiếc.

### 5.3. Khi khách trả một phần, dùng bản chốt chứ không dùng danh mục đang mở

Thông tin hiện tại giúp tìm hàng đang bán; thông tin đã chốt giúp xác định điều khách đã mua. Khi trả một chiếc áo trong dòng hai chiếc, phải nối được phần lượng tới biến thể và giá đã phân bổ, đồng thời tính lượng/tiền đã hoặc đang xử lý hậu mãi để không hoàn vượt.

Cần phân biệt hai tình huống:

- Khách trả đúng áo đỏ M đã mua theo chính sách của ví dụ: xử lý lượng và tiền dựa trên dòng gốc.
- Khách nói được giao áo xanh L thay vì đỏ M: đây là sai lệch đáp ứng cần xác minh, không được tự sửa mã dòng gốc thành xanh L rồi coi như đã giao đúng.

Thay đổi danh mục không tự chứng minh khách được nhận hay mất một quyền hậu mãi. Quyền đó phụ thuộc cam kết và chính sách đã chấp nhận, bằng chứng thực tế và các quyết định được phép trong quy trình liên quan.

```mermaid
flowchart TD
    A["Xác định quyết định mua cần hỗ trợ"] --> B["Định nghĩa ý nghĩa và phạm vi thuộc tính"]
    B --> C{"Dùng chung cùng ngữ nghĩa?"}
    C -->|Có| D["Tái sử dụng định nghĩa và chốt ràng buộc ngành"]
    C -->|Không| E["Tạo định nghĩa riêng có phạm vi rõ"]
    D --> F["Chọn mức sản phẩm hoặc biến thể"]
    E --> F
    F --> G["Kiểm tra tổ hợp bán và dữ liệu bắt buộc"]
    G --> H["Tính giỏ theo đúng lựa chọn và chính sách"]
    H --> I["Giữ nguồn tồn đúng biến thể tại điểm chốt"]
    I --> J["Lưu căn cứ dòng đơn đã được chấp nhận"]
    J --> K["Đáp ứng và đối chiếu phần lượng"]
    K --> L["Hậu mãi dùng căn cứ gốc và lịch sử xử lý"]
```

## 6. Ví dụ hoàn chỉnh: bộ thuộc tính cho áo và bình trong cùng cửa hàng

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc bán hai ngành hàng. Mọi con số trong luồng chính độc lập với các nhánh ngoại lệ ở phần sau.

| Mẫu sản phẩm | Ngành chuẩn | Thuộc tính ở mức sản phẩm | Các lựa chọn bán đã xác nhận |
|---|---|---|---|
| C01 — Áo cơ bản | APPAREL | Cổ tròn; thành phần vải 95% cotton, 5% elastane theo hồ sơ mẫu | C01-RED-M, C01-RED-L, C01-BLUE-M; không có xanh L |
| B01 — Bình giữ nhiệt | BOTTLE | Vật liệu thân được xác nhận: thép không gỉ; nắp xoáy | B01-BLUE-500, B01-BLUE-750 |

Cỡ áo là thuộc tính riêng của APPAREL; dung tích là thuộc tính riêng của BOTTLE. Màu được dùng lại ở hai ngành với cùng nghĩa màu vật phẩm giao cho khách. Không gán dung tích cho áo hoặc cỡ áo cho bình.

| Lựa chọn trong giỏ | Giá trước giảm | Lượng khách chọn | Nguồn khả dụng trước giữ trong luồng chính |
|---|---:|---:|---|
| C01-RED-M — Áo đỏ M | 300.000 đồng/chiếc | 2 chiếc | Kho HN có 2 chiếc khả dụng |
| B01-BLUE-750 — Bình xanh 750 ml | 360.000 đồng/chiếc | 1 chiếc | Kho HN có 1 chiếc khả dụng |

Chính sách cho luồng chính:

1. Giảm ngành áo 10% tiền hàng trước giảm; bình không nhận lớp giảm này.
2. Giảm toàn giỏ 90.000 đồng khi tổng tiền hàng sau giảm ngành ít nhất 900.000 đồng. Cả hai dòng đủ điều kiện; phân bổ theo tiền hàng sau giảm ngành.
3. Phí giao 30.000 đồng, không tham gia nền ưu đãi.
4. Giỏ chỉ được chấp nhận khi giữ đủ cả hai dòng; không tự thay màu, cỡ hoặc dung tích.
5. Khách trả trước toàn bộ; chỉ xác nhận đã thu khi có kết quả hợp lệ.
6. Khi trả một phần sau khi nhận hàng và được chấp nhận, không tính lại ưu đãi của phần giữ lại; không hoàn phí giao trong ca này; không có phí hoặc khoản phải cộng khác.
7. Bản chốt đơn lưu đúng lựa chọn, đơn vị, số lượng, mô tả cần đối chiếu và căn cứ phân bổ tiền. Sửa danh mục sau đó không đổi bản chốt.

### 6.2. Sản phẩm đầu ra thứ nhất: bảng ràng buộc thuộc tính

| Quy tắc | Áo C01 | Bình B01 | Kết quả kiểm tra |
|---|---|---|---|
| Ngành hàng | APPAREL | BOTTLE | Bộ kiểm tra theo ngành được chọn đúng |
| Cỡ áo | Bắt buộc ở biến thể, trong hệ cỡ của C01 | Không áp dụng | Không cần nhập cỡ cho bình; áo thiếu cỡ chưa được cho đặt |
| Dung tích | Không áp dụng | Bắt buộc số dương, chuẩn ml | 750 ml và 0,75 l được đối chiếu cùng lượng khi nhập theo đơn vị được hỗ trợ |
| Màu | Bắt buộc ở lựa chọn bán | Bắt buộc ở lựa chọn bán | Màu là căn cứ lựa chọn, không chỉ nội dung mô tả |
| Tổ hợp | Chỉ ba mã đã xác nhận | Chỉ hai mã đã xác nhận | Không tạo xanh L tự động và không dùng 500 ml để giữ cho yêu cầu 750 ml |
| Thuộc tính cha | Thành phần vải, kiểu cổ | Vật liệu thân, kiểu nắp | Chỉ kế thừa khi còn đúng cho mọi lựa chọn liên quan |
| Giá và tồn | Nguồn giá/ưu đãi và kho riêng | Nguồn giá/ưu đãi và kho riêng | Không lấy giá hoặc lượng từ một trường mô tả chung |

### 6.3. Sản phẩm đầu ra thứ hai: bản tính theo dòng đã chấp nhận

Đơn vị tiền là đồng; ca này không phát sinh phần lẻ nên chưa cần phân xử chênh lệch làm tròn.

| Thành phần | Áo đỏ M, 2 chiếc | Bình xanh 750 ml, 1 chiếc | Tổng |
|---|---:|---:|---:|
| Tiền hàng trước giảm | 600.000 | 360.000 | 960.000 |
| Giảm ngành áo | 60.000 | 0 | 60.000 |
| Sau giảm ngành | 540.000 | 360.000 | 900.000 |
| Giảm giỏ phân bổ | 54.000 | 36.000 | 90.000 |
| Tiền hàng khách trả | 486.000 | 324.000 | 810.000 |

Tổng phải trả là **840.000 đồng**, gồm 810.000 tiền hàng và 30.000 phí giao. Hai chiếc áo có điều kiện giá giống nhau nên tiền hàng thực trả mỗi chiếc là **243.000 đồng**. Không chia tổng 840.000 đồng cho ba sản phẩm để tạo “đơn giá hoàn trung bình”: cách đó trộn hai mặt hàng khác nhau và phí giao.

### 6.4. Nhật ký đầu-cuối và trạng thái cần có

| Mốc | Bằng chứng hoặc quyết định | Kết quả danh mục, hàng và tiền |
|---|---|---|
| Xem lựa chọn | Khách chọn đỏ M và bình xanh 750 ml | Trang nêu đúng lựa chọn, không cho xanh L chưa tồn tại |
| Tính giỏ | Giỏ có 2 áo đỏ M và 1 bình 750 ml | Tổng 840.000 đồng theo bảng trên; chưa suy ra đã giữ hàng chỉ từ việc thêm giỏ |
| Gửi đặt | Khách chấp nhận giỏ, địa chỉ và chính sách bằng yêu cầu R-MOC-01 | Kiểm tra đúng phiên bản, tổ hợp và điều kiện giá; cùng mã/cùng nội dung nối về giao dịch gốc |
| Chấp nhận đơn | Giữ đủ 2 C01-RED-M và 1 B01-BLUE-750 ở HN | Tạo một cam kết đơn O-MOC-01; không giữ C01-RED-L hoặc bình 500 ml thay thế |
| Xác nhận tiền | Giao dịch P-MOC-01 xác nhận đã thu 840.000 đồng | Tiền đã thu 840.000; chưa đồng nghĩa đã giao hàng |
| Giao và nhận | Có bằng chứng khách nhận đủ hai áo đỏ M và một bình xanh 750 ml | Theo dõi đủ phần lượng, không thay mã dòng vì danh mục về sau đổi tên |
| Sửa danh mục | Nhân viên đổi cách viết tên “Bình giữ nhiệt xanh 750 ml” | Đơn cũ vẫn đọc được lựa chọn đã chốt và tiền gốc; không tính lại ưu đãi |
| Chấp nhận trả | Khách trả 1 trong 2 áo đỏ M, đủ điều kiện của ca | Ghi nhận đúng 1 chiếc ở dòng áo, không mở trả bình và không sửa lượng đặt gốc thành 1 |
| Gửi hoàn | Tạo nghĩa vụ hoàn 243.000 đồng cho chiếc được chấp nhận trả | Giữ trạng thái đang hoàn khi chưa có kết quả, không gọi là đã hoàn chỉ vì đã duyệt |
| Hoàn thành | Có xác nhận hoàn 243.000 đồng của đúng nghĩa vụ | Thực chi còn **597.000 đồng** = 243.000 áo giữ lại + 324.000 bình + 30.000 phí giao |

Thông báo hoàn lặp hoặc khách gửi lại cùng yêu cầu không sinh khoản hoàn thứ hai. Nếu khách tiếp tục yêu cầu trả chiếc áo còn lại, phải xét phần lượng và tiền còn đủ điều kiện, bao gồm các yêu cầu đang xử lý; không chặn mọi lần trả tiếp theo chỉ vì dòng đã từng có hoàn.

### 6.5. Vì sao bộ thiết kế này phù hợp?

- **Tách bộ trường theo ngành** làm rõ dữ liệu bắt buộc thật sự: cỡ cho áo, dung tích cho bình. Người vận hành không phải nhập giá trị giả để vượt biểu mẫu chung.
- **Giữ màu và thông số lựa chọn ở đúng biến thể** nối được ý định mua với tài nguyên kho. Chỉ một chữ “áo đỏ” không đủ phân biệt cỡ M với L.
- **Giá và ưu đãi được chốt riêng khỏi mô tả** nên đổi tên bình không làm mất điều kiện tiền của giao dịch cũ.
- **Phân bổ ưu đãi xuống dòng và đơn vị** giải thích được khoản hoàn 243.000 đồng, thay vì hoàn giá niêm yết 300.000 đồng.
- **Bản chốt giữ dấu lựa chọn** giúp phân biệt trả đúng hàng với khiếu nại giao sai biến thể; không biến sửa dữ liệu danh mục thành sửa bằng chứng đáp ứng.

### 6.6. Các nhánh ngoại lệ độc lập

**Nhánh A — Hai khách tranh áo đỏ M cuối cùng.** Ở một ca khác, HN chỉ còn 1 C01-RED-M khả dụng, không còn nguồn khác và không có giữ trước. Hai khách mỗi người đặt 1 chiếc. Chỉ một yêu cầu có thể giữ hợp lệ chiếc đó; yêu cầu còn lại không được tự đổi sang đỏ L dù sản phẩm cha vẫn “còn hàng”. Cùng mã yêu cầu được gửi lại không tạo lượng giữ thứ hai.

**Nhánh B — Khách bỏ bình trước khi chốt.** Giỏ chỉ còn hai áo: sau giảm ngành là 540.000 đồng, không đạt ngưỡng 900.000 nên mất giảm giỏ 90.000. Giả định phí giao vẫn 30.000, tổng mới là 570.000 đồng. Phải cho khách thấy và chấp nhận bản tính mới; không dùng bảng 840.000 hoặc giữ phần phân bổ của giỏ đã thay đổi.

**Nhánh C — Danh mục đổi ngành khi yêu cầu đang chốt.** Nhân viên chuyển mẫu từ ngành áo sang ngành khác nhưng chưa xác nhận đầy đủ bộ thuộc tính và tác động ưu đãi. Không được vừa lấy bộ trường cũ, vừa áp giảm ngành mới để hoàn thành giao dịch. Theo chính sách ví dụ, kiểm tra phiên bản phát hiện thay đổi và yêu cầu xác minh/tính lại trước khi khách xác nhận; không sửa đơn đã được chấp nhận trước đó.

**Nhánh D — Giao nhầm dung tích.** Dòng gốc là bình 750 ml nhưng khách có bằng chứng nhận bình 500 ml. Ghi nhận sai lệch đúng dòng và mở xử lý theo chính sách; không đổi lịch sử dòng thành 500 ml để trông như khớp. Chưa đủ dữ kiện để tự quyết khoản bồi hoàn hoặc bắt khách trả thêm.

## 7. Quản lý thay đổi bộ thuộc tính mà không làm hỏng giao dịch

### 7.1. Thêm trường bắt buộc không có nghĩa ghi giả vào dữ liệu cũ

Nếu ngành bình thêm thông tin kiểu nắp bắt buộc cho bán mới, cần xác định ngày hiệu lực, phạm vi sản phẩm bị ảnh hưởng và cách xử lý sản phẩm chưa đủ. Có thể chặn xuất bản mới hoặc chốt lựa chọn chưa đủ theo chính sách, nhưng không tự lấp “nắp xoáy” cho mọi bình và không làm đơn đã giao mất khả năng xem.

Khác biệt giữa “bắt buộc để xuất bản”, “bắt buộc để mua” và “cần khi hậu mãi” phải được diễn đạt rõ. Một bản nháp có thể được lưu để bổ sung sau, trong khi cùng bản ghi đó chưa được phép bán.

### 7.2. Đổi ngành hàng là thay hợp đồng, không chỉ đổi vị trí trên menu

Chuyên mục chiến dịch “Quà tặng mùa hè” có thể chứa áo và bình mà không đổi ngành chuẩn của chúng. Nếu dùng chuyên mục tiếp thị làm ngành quyết định thuộc tính, kéo một sản phẩm sang chiến dịch có thể làm mất cỡ hoặc dung tích. Cần phân biệt quan hệ trưng bày nhiều nơi với ngành quyết định bộ trường.

Khi thay ngành chuẩn thật sự, cần đối chiếu:

1. Thuộc tính nào giữ nguyên ý nghĩa và có thể chuyển?
2. Thuộc tính nào không còn áp dụng nhưng cần giữ lịch sử?
3. Thuộc tính mới nào còn thiếu, ảnh hưởng đến điều kiện bán nào?
4. Mã biến thể, đơn vị bán và nguồn tồn có thực sự thay đổi không?
5. Giá, ưu đãi, giỏ đang mở và đơn đã chốt được xử lý ở ranh giới nào?

Không coi xóa giá trị không còn áp dụng là giải pháp mặc định; cần bảo toàn thông tin phục vụ phiên bản cũ và truy vết đúng phạm vi.

### 7.3. Sửa dữ liệu sai cần phân biệt ảnh hưởng mô tả với cam kết

Sửa lỗi gõ “750 mll” thành “750 ml” có thể không đổi món bán nếu mã, lượng và bằng chứng kỹ thuật đã đúng. Sửa “750 ml” thành “500 ml” có thể thay đổi căn cứ khách mua và nội dung thực hiện. Không phân loại hai việc như nhau chỉ vì đều sửa cùng một trường.

Bộ bàn giao cần mô tả mức độ thay đổi, đối tượng chịu ảnh hưởng và hành vi đối với giỏ/đơn. Khi có cam kết cũ cần xử lý, giao việc có chủ sở hữu; không dùng cập nhật hàng loạt để âm thầm làm mất sai lệch của đơn.

## 8. Tiêu chí nghiệm thu theo quyết định nghiệp vụ

Các tiêu chí dưới đây áp dụng cho chính sách và dữ kiện của cửa hàng Mộc đã nêu.

### AC1 — Thuộc tính riêng chỉ bắt buộc trong đúng phạm vi

**Given** sản phẩm thuộc BOTTLE và chưa có cỡ áo, **When** người vận hành kiểm tra dữ liệu, **Then** không báo thiếu cỡ áo. **Given** một lựa chọn APPAREL cần bán nhưng thiếu cỡ, **When** cho đặt lựa chọn đó, **Then** hệ thống chặn theo điều kiện bắt buộc thay vì tự gán M.

### AC2 — Chuẩn hóa đơn vị không tạo thêm lựa chọn giả

**Given** cùng lựa chọn bình có dung tích 750 ml, **When** nguồn nhập được hỗ trợ biểu diễn 0,75 l, **Then** giá trị chuẩn tương đương 750 ml và không tự tạo một biến thể khác chỉ vì cách viết đơn vị. Nếu đơn vị không được hỗ trợ, dữ liệu phải được xử lý rõ, không đoán.

### AC3 — Tổ hợp không tồn tại không được mua

**Given** C01 chỉ có đỏ M, đỏ L và xanh M, **When** khách yêu cầu xanh L, **Then** không cho chốt tổ hợp đó và không giữ tồn của một biến thể khác. Thêm giá trị “L” vào bộ cỡ không tự cấp quyền bán mọi tổ hợp màu với L.

### AC4 — Điểm chốt giữ đúng biến thể cuối cùng

**Given** nhánh A chỉ còn một áo đỏ M, **When** hai khách đặt cùng lựa chọn, **Then** tổng lượng giữ hợp lệ tại cùng thời điểm không vượt 1. Yêu cầu không thắng nhận kết quả không đáp ứng, không dùng tồn đỏ L hoặc tồn sản phẩm cha để báo thành công.

### AC5 — Gửi lại không đổi lựa chọn hoặc nhân tác động

**Given** R-MOC-01 đã được tiếp nhận cùng nội dung, **When** khách gửi lại sau mất phản hồi, **Then** nối về kết quả hoặc tiến độ giao dịch gốc, không tạo thêm đơn, giữ hay thu. Nếu cùng mã nhưng đổi đỏ M thành đỏ L, phải phát hiện xung đột theo thiết kế, không âm thầm sửa đơn gốc.

### AC6 — Tính ưu đãi bằng dữ liệu đã được xác nhận

**Given** giỏ có hai áo đỏ M và một bình 750 ml theo luồng chính, **When** tính tiền, **Then** giảm ngành chỉ là 60.000 đồng ở áo, giảm giỏ phân bổ 54.000/36.000 đồng và tổng phải trả 840.000 đồng. Không giảm ngành áo cho bình vì hai món cùng nằm trong chuyên mục quà tặng.

### AC7 — Thay danh mục không thay khoản hoàn đã chốt

**Given** O-MOC-01 đã được chấp nhận, thu và giao đúng, **When** tên, ngành hiện tại hoặc thuộc tính trình bày được sửa sau đó và khách trả một áo đủ điều kiện, **Then** căn cứ hoàn của ca này vẫn là 243.000 đồng theo dòng gốc. Yêu cầu hoàn lặp không tăng tổng hoàn; một nghĩa vụ đang xử lý phải được tính trong lượng/tiền đã dành.

### AC8 — Giao sai không được che bằng sửa dòng gốc

**Given** đơn chốt bình 750 ml và phát sinh bằng chứng nhận 500 ml, **When** tiếp nhận khiếu nại, **Then** giữ căn cứ gốc, ghi sai lệch và phạm vi ảnh hưởng. Không tự đổi dung tích dòng gốc thành 500 ml hoặc thông báo đã giao đúng chỉ vì danh mục hiện tại có bản 500 ml.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong thương mại điện tử | Cách sửa cụ thể |
|---|---|---|
| Đưa mọi thuộc tính vào một biểu mẫu bắt buộc cho tất cả ngành | Người nhập điền cỡ giả cho bình hoặc dung tích 0 cho áo | Khai báo phạm vi áp dụng và trạng thái không áp dụng, tách điều kiện lưu nháp/xuất bản/cho mua |
| Dùng chung `size` cho cỡ mặc, chiều dài và dung lượng | Bộ lọc, nhập dữ liệu và so sánh nhận giá trị không tương thích | Định nghĩa đại lượng, hệ cỡ và đơn vị; chỉ dùng chung khi ngữ nghĩa thực sự trùng |
| Dùng chữ trong tên làm điều kiện ưu đãi | Đổi tên hoặc dịch tên làm món được/không được giảm sai | Tham chiếu mã ngành/thuộc tính/biến thể đã xác nhận theo phiên bản phù hợp |
| Tạo đủ mọi tổ hợp của các giá trị | Bán cỡ hoặc màu nhà cung cấp chưa có | Quản lý riêng tập lựa chọn bán được xác nhận; chặn tổ hợp chưa tồn tại |
| Giữ tồn theo mẫu sản phẩm thay vì lựa chọn | Khách mua đỏ M nhưng giữ được xanh L hoặc bán vượt lựa chọn cuối | Nối dòng tới tài nguyên đúng biến thể và kiểm soát giữ tại điểm chốt |
| Lấy vật liệu cha ghi đè mọi biến thể | Mô tả, ưu đãi và hàng giao không thống nhất | Chốt quy tắc kế thừa/ghi đè, phát hiện biến thể khác và xác minh phạm vi sản phẩm |
| Cập nhật danh mục rồi tính lại đơn cũ | Khách nhận khoản hoàn sai hoặc mất dấu điều đã mua | Giữ căn cứ dòng đã chốt và lịch sử phân bổ, chỉ xử lý thay đổi cam kết bằng quy trình có kiểm soát |
| Dùng “Khác”, 0 hoặc dữ liệu mẫu để vượt bắt buộc | Sản phẩm có vẻ đủ nhưng không thể đối chiếu hàng giao | Tách chưa biết/không áp dụng/chưa duyệt; không cho bán khi thiếu thông tin quyết định lựa chọn |

## Bài thực hành

### Bài 1 — Phân loại và chọn mức cho thuộc tính

Một cửa hàng bán áo A02 có hai màu đen/trắng, cỡ S/M. Thành phần vải của mọi lựa chọn đều 100% cotton theo hồ sơ mẫu. Cửa hàng chỉ bán đen S, đen M và trắng S; chưa có trắng M. Đồng thời cửa hàng bán bình B02 có hai dung tích 500/750 ml, một màu xanh và cùng kiểu nắp. Giá và tồn thay đổi theo từng lựa chọn; phí giao phụ thuộc nơi nhận.

Hãy lập bảng cho cỡ, màu, thành phần vải, dung tích, kiểu nắp, giá, tồn và phí giao. Nêu trường chung hoặc riêng theo ngành; mức phù hợp; giá trị nào có thể kế thừa; dữ liệu nào không thuộc bộ mô tả. Viết kết quả khi khách yêu cầu áo trắng M. Không tự bổ sung tổ hợp chưa được bán.

### Bài 2 — Tính tiền và hoàn theo thuộc tính đúng phạm vi

Một giỏ độc lập có 2 áo đen S, mỗi chiếc 200.000 đồng, và 1 bình 500 ml giá 300.000 đồng. Áo được giảm ngành 10%; bình không được giảm ngành. Giỏ được giảm thêm 66.000 đồng nếu tiền hàng sau giảm ngành đạt ít nhất 660.000 đồng; phân bổ theo tiền sau giảm ngành. Phí giao 20.000 đồng, không tính giảm. Không tính lại ưu đãi của phần giữ lại và không hoàn phí giao khi trả một phần trong ca này.

Hãy tính bản tiền theo dòng, tổng thu và tiền hoàn khi trả 1 áo được chấp nhận. Sau khi đơn đã giao, nhân viên đưa bình vào chuyên mục “Áo và phụ kiện” để tiếp thị. Giải thích vì sao thao tác này không làm bình trong đơn cũ được hưởng giảm ngành áo hoặc làm thay tiền hoàn.

### Bài 3 — Xử lý chiếc cuối và thay đổi dữ liệu trong lúc chốt

Bình C03 có hai lựa chọn 500 ml và 750 ml. Mỗi lựa chọn có một mã riêng. Kho còn 1 bình 750 ml và 5 bình 500 ml, không có nguồn khác. Hai khách độc lập cùng yêu cầu 1 bình 750 ml; mỗi yêu cầu có mã riêng. Khách K1 gửi lại cùng mã/cùng nội dung vì mất phản hồi. Trong lúc đó nhân viên đề nghị đổi bản 750 ml thành 0,75 l theo quy tắc chuyển đổi đã được hỗ trợ; chưa có thay đổi vật phẩm hoặc mã lựa chọn.

Hãy mô tả hai nhánh hợp lệ tùy khách nào giữ được chiếc cuối, kết quả của lần gửi lại và tác động của đổi cách biểu diễn dung tích. Nêu điều gì khác nếu nhân viên thực sự sửa dung tích cam kết từ 750 thành 500 ml. Không suy K1 chắc chắn thắng chỉ vì được nhắc trước.

### Bài 4 — Thiết kế thay đổi thuộc tính khi đơn và khoản hoàn vẫn đang mở

Một cửa hàng lưu trường tự do `generic_size` cho cả áo và bình. Trường này đang mang giá trị “M” ở áo D04 và “0,75 l” ở bình E04. Hồ sơ gốc xác nhận áo có lựa chọn D04-RED-M và D04-RED-L riêng; bình có lựa chọn E04-BLUE-750 dung tích 750 ml. Thành phần vải của mọi lựa chọn D04 giống nhau; màu tạo lựa chọn bán ở cả hai mẫu.

Đơn O-04 đã được chấp nhận, thu đủ và giao đúng: 2 áo D04-RED-M, giá 250.000 đồng/chiếc, và 1 bình E04-BLUE-750, giá 300.000 đồng. Áo được giảm ngành 10%, bình không nhận giảm ngành. Giảm giỏ 75.000 đồng áp dụng cả hai dòng khi tiền hàng sau giảm ngành đạt ít nhất 750.000 đồng, phân bổ theo tiền sau giảm ngành. Phí giao 25.000 đồng không được giảm. Khi trả một phần được duyệt, không tính lại ưu đãi phần giữ lại và không hoàn phí giao. Không có khoản khác.

Một chiếc áo của O-04 đã được chấp nhận trả bằng yêu cầu R1, khoản hoàn đã gửi nhưng chưa có kết quả cuối. Khách gửi R2 với mã mới nhưng xác nhận vẫn yêu cầu trả **chính phần lượng một chiếc đã thuộc R1**, không phải chiếc thứ hai. Đồng thời nhân viên sửa cỡ hiển thị hiện tại của D04-RED-M từ M thành L mà không có bằng chứng vật phẩm đổi, và đổi cách hiển thị bình từ “750 ml” sang “0,75 l” theo phép đổi được hỗ trợ. Không có xác nhận sửa cam kết của O-04.

Hãy bàn giao: (a) bảng thuộc tính thay thế `generic_size`, nêu ngữ nghĩa, đơn vị và mức lưu/kế thừa; (b) quyết định cho hai thay đổi danh mục và ảnh hưởng tới đơn đã chốt; (c) bảng tiền thực trả, phần đã dành cho hoàn và tiền thực thu ròng ở thời điểm hoàn còn chờ, rồi khi R1 hoàn thành; (d) ba tiêu chí Given–When–Then cho chuẩn hóa đơn vị, sai cỡ và R2. Không gộp “được duyệt”, “đang hoàn” và “đã hoàn”.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1:** Bảng phân loại có thể bàn giao như sau:

| Thông tin | Chung/riêng và phạm vi | Mức phù hợp, căn cứ kế thừa |
|---|---|---|
| Cỡ áo | Riêng ngành áo, trong hệ cỡ A02 | Ở lựa chọn bán; không kế thừa một cỡ cho mọi biến thể |
| Màu | Dùng lại định nghĩa màu vật phẩm, với phạm vi đã xác nhận | Áo ở lựa chọn đen/trắng; bình có thể kế thừa màu xanh từ B02 vì chỉ có một màu |
| Thành phần vải | Riêng ngành áo | Ở mẫu A02 và kế thừa vì mọi lựa chọn đều được xác nhận 100% cotton |
| Dung tích | Riêng ngành bình, chuẩn ml | Ở lựa chọn 500/750 ml; không áp dụng cho áo |
| Kiểu nắp | Riêng ngành bình | Ở mẫu B02 và kế thừa vì đề xác nhận hai dung tích cùng kiểu nắp |
| Giá | Không phải bộ mô tả cố định | Nguồn giá/chào bán theo lựa chọn và điều kiện giao dịch; không lấy mô tả cha để chốt |
| Tồn | Không phải bộ mô tả cố định | Nguồn tồn theo đúng lựa chọn, không dùng lượng sản phẩm cha thay mọi biến thể |
| Phí giao | Không phải bộ mô tả cố định | Tính theo nơi nhận và điều kiện giao đã chọn, không kế thừa một phí chung từ sản phẩm |

Áo trắng M chưa có trong tập bán nên không được chốt hoặc giữ một lựa chọn khác thay thế. Như vậy, bộ giá trị màu/cỡ dùng để mô tả chưa tự tạo mọi tổ hợp có thể mua.

**Bài 2:** Tiền áo trước giảm 400.000, giảm ngành 40.000, còn 360.000 đồng; bình còn 300.000 đồng. Tổng sau giảm ngành là 660.000, đạt ngưỡng. Phân bổ 66.000 theo tỷ lệ 360:300 cho áo 36.000 và bình 30.000 đồng. Khách trả tiền áo 324.000, tiền bình 270.000; cộng phí giao 20.000, tổng **614.000 đồng**. Mỗi áo có tiền thực trả 162.000 đồng, vì vậy hoàn **162.000 đồng** khi trả một áo theo chính sách. Thực chi còn **452.000 đồng** = 162.000 áo giữ lại + 270.000 bình + 20.000 phí giao. Chuyên mục tiếp thị không phải ngành chuẩn quyết định bộ trường/ưu đãi; dù ngành chuẩn hiện tại được sửa sau bán, dòng cũ vẫn dùng căn cứ đã chốt chứ không tự tính lại.

**Bài 3:** Hoặc K1 giữ chiếc 750 ml còn K2 không đáp ứng được, hoặc ngược lại. Không có nhánh cả hai đều giữ hợp lệ cùng chiếc đó; 5 bình 500 ml không phải nguồn thay thế tự động. K1 gửi lại phải nối về cùng yêu cầu/kết quả hoặc tiến độ gốc; không giữ mới hoặc thu mới, bất kể K1 thắng hay thua. Đổi biểu diễn 750 ml thành 0,75 l là tương đương theo hợp đồng đã cho, không tạo mã/lượng mới và không tự nhả/tái giữ. Sửa thành 500 ml là thay đổi ngữ nghĩa lựa chọn, cần kiểm tra phạm vi ảnh hưởng và xác nhận theo điểm chốt; không sửa ngầm điều khách đã chấp nhận hoặc lịch sử đơn đã phát sinh.

**Bài 4:** Không giữ một trường `generic_size` làm nguồn chuẩn cho hai đại lượng khác nhau. Bảng định nghĩa tối thiểu có thể là:

| Thuộc tính | Ngữ nghĩa, miền và đơn vị | Mức áp dụng và kế thừa |
|---|---|---|
| `apparel_size` | Cỡ mặc thuộc hệ cỡ D04, các mã M/L đã xác nhận; không phải số đo thể tích | Riêng ngành áo, ở biến thể; không lấy M ở cha áp cho L |
| `bottle_capacity` | Sức chứa của bình, số dương với đơn vị chuẩn ml; 0,75 l tương đương 750 ml theo phép đổi đã cho | Riêng ngành bình, ở lựa chọn E04-BLUE-750; không gán cho áo |
| `color_code` | Màu vật phẩm thực giao, mã có kiểm soát | Định nghĩa dùng lại khi cùng nghĩa, giá trị ở biến thể vì màu tạo lựa chọn trong đề |
| `fabric_composition` | Thành phần vải theo hồ sơ đã xác nhận, có cấu trúc tỷ lệ nếu hợp đồng yêu cầu | Riêng ngành áo; ở mẫu D04 và kế thừa vì đề xác nhận mọi lựa chọn giống nhau |

Sửa M thành L trên mã D04-RED-M là thay đổi ý nghĩa lựa chọn, không phải sửa nhãn tương đương. Cần giữ dấu bản trước, xác minh dữ liệu hiện tại và chặn dùng bản không nhất quán cho bán mới theo thiết kế; không tự đổi mã dòng O-04 hoặc coi khách đã nhận L. Đổi 750 ml thành 0,75 l là đổi biểu diễn tương đương, không tạo lựa chọn, nguồn tồn hay giá mới. Bản chốt O-04 vẫn đọc được áo M và bình 750 ml cùng căn cứ ưu đãi cũ; quyền hoàn không tính lại theo dữ liệu vừa sửa.

| Thành phần tiền O-04 | Áo, 2 chiếc | Bình, 1 chiếc | Tổng tiền hàng |
|---|---:|---:|---:|
| Trước giảm | 500.000 | 300.000 | 800.000 |
| Giảm ngành | 50.000 | 0 | 50.000 |
| Sau giảm ngành | 450.000 | 300.000 | 750.000 |
| Giảm giỏ phân bổ | 45.000 | 30.000 | 75.000 |
| Tiền hàng thực trả | 405.000 | 270.000 | 675.000 |

Giỏ đạt đúng ngưỡng 750.000 đồng. Tổng đã thu là **700.000 đồng** = 675.000 tiền hàng + 25.000 phí giao. Mỗi áo thực trả **202.500 đồng**. Phần lượng một áo và số tiền 202.500 đồng đã được dành cho R1; R2 không có thêm quyền đối với chính phần lượng đó dù mang mã mới. Chiếc còn lại chưa bị dùng hết quyền trả chỉ vì R1 tồn tại: nếu có yêu cầu mới thật sự dành cho chiếc thứ hai, phải xét riêng điều kiện và phần lượng còn lại.

| Điểm quan sát | Đã thu thành công | Đã hoàn thành công | Tiền thu ròng theo kết quả đã có | Nghĩa vụ hoàn còn mở |
|---|---:|---:|---:|---:|
| R1 đã gửi, chưa có kết quả cuối | 700.000 | 0 | 700.000 | 202.500 cho đúng 1 áo |
| R1 được xác nhận hoàn thành một lần | 700.000 | 202.500 | 497.500 | 0 cho R1 |

Số 497.500 đồng ở dòng cuối khớp 202.500 cho áo giữ lại + 270.000 bình + 25.000 phí giao. Không hiển thị số này như tiền đã hoàn tất khi R1 còn chờ; khoản phải hoàn và khoản đã hoàn là hai kết quả khác nhau.

Ba tiêu chí nghiệm thu có thể viết:

1. **Given** E04-BLUE-750 được xác nhận 750 ml, **When** đổi biểu diễn thành 0,75 l bằng phép đổi được hỗ trợ, **Then** giá trị chuẩn, mã lựa chọn và lượng giữ không đổi; không tạo một biến thể thứ hai.
2. **Given** O-04 đã chốt và giao D04-RED-M là M, **When** danh mục hiện tại bị sửa sang L mà chưa xác minh, **Then** giữ căn cứ dòng gốc và mở xử lý sai lệch; không đổi hàng trong lịch sử hoặc tính lại khoản hoàn 202.500 đồng.
3. **Given** R1 đã dành 1 áo và 202.500 đồng để hoàn nhưng còn chờ, **When** R2 yêu cầu lại chính phần lượng đó hoặc kết quả R1 bị gửi lặp, **Then** không dành thêm lượng, không gửi thêm khoản hoàn và không tăng số đã hoàn hai lần. Trạng thái chỉ đổi theo bằng chứng đúng nghĩa vụ R1.

</details>

## Câu hỏi tự kiểm tra

1. Khi hai ngành cùng có trường tên “kích thước”, cần kiểm tra điều gì trước khi quyết định dùng chung một định nghĩa?
2. Vì sao một thuộc tính có định nghĩa dùng chung không có nghĩa nó bắt buộc ở mọi ngành hoặc phải lưu cùng một mức?
3. Danh sách màu có đỏ/xanh và danh sách cỡ có M/L có đủ căn cứ để cho bán tổ hợp xanh L không? Vì sao?
4. Thêm một thuộc tính bắt buộc cho bán mới có nên tự lấp giá trị mẫu vào sản phẩm cũ để mọi bản ghi vượt kiểm tra không?
5. Vì sao chỉ lưu mã biến thể rồi luôn tra bộ thuộc tính hiện tại có thể không đủ để giải quyết khiếu nại giao sai hoặc hoàn một phần của đơn cũ?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Đối chiếu ngữ nghĩa và đại lượng trước tên trường.** Cỡ mặc, chiều dài và dung lượng không tương đương; còn phải xác nhận đơn vị, miền giá trị, đối tượng áp dụng và quyết định dùng giá trị đó. Dùng cùng tên cho dữ liệu khác nghĩa sẽ làm kiểm tra và bộ lọc sai.
2. **Định nghĩa và ràng buộc áp dụng là hai phần riêng.** Màu có thể cùng mô tả màu vật phẩm, nhưng ngành có nhiều màu cần giá trị ở biến thể, ngành chỉ có một màu có thể kế thừa từ mẫu; ngành không cần màu không phải nhập giả. Từng phạm vi vẫn phải được chốt rõ.
3. **Không.** Tập giá trị đơn lẻ không chứng minh tổ hợp đã được sản xuất hoặc được phép bán. Phải có lựa chọn bán được xác nhận và nối được tới nguồn hàng phù hợp; nếu không, khách có thể được hứa giao một biến thể không tồn tại.
4. **Không.** Giá trị mẫu không phải bằng chứng đặc điểm của hàng thật. Phải xác minh, bổ sung có kiểm soát và quyết định việc lưu nháp/xuất bản/chốt mua theo ngày hiệu lực, đồng thời vẫn đọc được lịch sử cũ mà không làm sai cam kết.
5. **Vì dữ liệu hiện tại có thể đã đổi ý nghĩa, nhãn hoặc phạm vi ưu đãi.** Cần lưu hoặc truy xuất được căn cứ bất biến đúng lúc chốt, cùng phân bổ tiền và lịch sử phần lượng; nếu không, sửa danh mục có thể che hàng giao sai hoặc làm khoản hoàn lệch tiền khách đã trả.

</details>

## Checklist nghiệm thu

- [ ] Mỗi thuộc tính có ngữ nghĩa, đối tượng áp dụng và quyết định mua/đáp ứng được hỗ trợ, không chỉ có tên trường.
- [ ] Tách các đại lượng hoặc hệ cỡ khác nghĩa dù chúng dùng cùng nhãn hiển thị.
- [ ] Chốt miền giá trị, đơn vị chuẩn, phép chuyển đổi được hỗ trợ và cách xử lý dữ liệu không hợp lệ.
- [ ] Quy định rõ trường riêng theo ngành, điều kiện bắt buộc và khác biệt giữa chưa biết, không áp dụng và giá trị hợp lệ là không có.
- [ ] Gán đúng mức sản phẩm, biến thể hoặc cấu hình; mô tả được điều kiện kế thừa và cách xử lý ngoại lệ ghi đè.
- [ ] Kiểm tra tập tổ hợp được phép bán, không tự sinh quyền mua từ tích các giá trị thuộc tính.
- [ ] Nối đúng lựa chọn với chào bán, nguồn tồn và điểm giữ; ca chiếc cuối không dùng tồn biến thể khác để báo thành công.
- [ ] Tách thuộc tính mô tả khỏi nguồn giá, quyền ưu đãi, lượng khả dụng và trạng thái giao dịch; kiểm tra phạm vi tính theo dòng.
- [ ] Giữ được căn cứ cam kết cũ khi sửa thuộc tính/ngành; giao sai được ghi thành sai lệch, không che bằng sửa dòng gốc.
- [ ] Tính hoàn một phần theo phân bổ đã chốt, trừ phần lượng/tiền đã hoặc đang được dành; gửi lại và thông báo lặp không hoàn trùng.
- [ ] Thay bộ trường bắt buộc có ngày hiệu lực và cách xử lý sản phẩm thiếu, không dùng dữ liệu giả để vượt kiểm tra hoặc làm mất khả năng đọc đơn cũ.

## 9. Ghi nhớ khi bàn giao bộ thuộc tính

Bộ thuộc tính tốt không phải bộ có nhiều trường nhất. Nó cho biết rõ mỗi giá trị có nghĩa gì, áp dụng ở đâu, nằm ở mức nào, được xác nhận thế nào và tác động tới quyết định mua nào. Thuộc tính chung giúp dùng lại một hợp đồng ngữ nghĩa; thuộc tính riêng giúp từng ngành nêu đúng đặc điểm; lựa chọn bán giúp nối cam kết với đúng hàng và tiền.

Điểm kiểm chứng cuối cùng nằm ở dòng đơn: có xác định được đúng biến thể, đúng đơn vị, đúng giá đã phân bổ, đúng lượng giữ và đúng phần đủ điều kiện hậu mãi hay không. Một danh mục nhìn đẹp nhưng không trả lời được khi khách tranh chiếc cuối, gửi lại yêu cầu hoặc trả một phần vẫn chưa đủ để làm nền cho giao dịch thương mại điện tử.

## Tài liệu tham khảo

1. [Shopify Help Center — Category metafields](https://help.shopify.com/en/manual/custom-data/metafields/category-metafields). Tra cứu thuộc tính gắn theo ngành chuẩn và liên kết với lựa chọn biến thể; đối chiếu vì sao cỡ áo hoặc kiểu cổ thuộc đúng phạm vi thay vì bắt mọi ngành nhập cùng bộ trường.
2. [commercetools Merchant Center — Product Types and Attributes](https://docs.commercetools.com/merchant-center/product-types). Tra cứu mức Product/Variant, điều kiện bắt buộc và tác động khi thêm thuộc tính bắt buộc vào dữ liệu hiện có; dùng như ví dụ triển khai, không coi cấu trúc nền tảng là quy tắc nghiệp vụ duy nhất.
3. [commercetools — Attribute types](https://docs.commercetools.com/learning-model-your-product-catalog/attribute-types-and-attribute-groups/attribute-types). Tra cứu phân biệt mã với nhãn, kiểu dữ liệu và ràng buộc tổ hợp giá trị; đối chiếu hợp đồng thuộc tính và điều kiện lựa chọn bán, không suy rằng khai báo giá trị tự chứng minh có hàng.
