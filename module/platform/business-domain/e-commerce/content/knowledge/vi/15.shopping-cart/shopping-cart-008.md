# Thiết kế nhóm giỏ theo nhà bán, kho hoặc phương án giao khi cần

> **Trọng tâm bài học:** Thiết kế các cách nhìn theo nhà bán, phần lượng và phương án giao trên cùng một tập mua, để mỗi khoản giá, phí và ưu đãi có đúng phạm vi. **Nguyên tắc cốt lõi:** Một đơn vị chỉ được tính và giữ một lần; đổi nhóm không được nhân quyền hay viết lại cam kết và quyền hoàn đã chốt.

## Mục tiêu học tập

- Phân biệt nhóm nhà bán, nhóm nguồn, phương án giao, cam kết bán và kiện thực tế qua dữ kiện của một giỏ nhiều bên bán.
- Thiết kế hợp đồng nhóm có phạm vi lượng không trùng, định danh ổn định và hành động gắn đúng phiên bản khách đã thấy.
- Tính tổng theo hai cách nhìn; phân bổ mã liên nhà bán, phí và trần hỗ trợ mà không cộng trùng hoặc nhân lượt.
- Đặc tả kết quả khi đổi phương án, bỏ nhóm, tranh món cuối hoặc gửi lại một ý định chưa biết kết quả.
- Đối chiếu tiền thu, khoản hoàn đang chờ và quyền hoàn từng đơn vị sau khi vận hành tách kiện hoặc thay cách nhóm.

## 1. Nhóm giỏ để khách ra quyết định, không phải để chia nhỏ một con số

Một giỏ có năm đơn vị hàng của hai nhà bán, lấy từ ba kho và giao thành ba kiện. Có thể trình bày giỏ thành hai nhóm nhà bán hoặc ba nhóm giao. Cả hai cách nhìn đều có ích, nhưng không có nghĩa khách mua thêm hàng, được dùng thêm mã hay phải trả phí giao hai lần. Bài toán phân tích là xác định **nhóm phục vụ quyết định gì**, nhóm chứa những đơn vị nào và việc nhóm thay đổi có tác động thật đến cam kết mua hay chỉ thay cách hiển thị.

Khách thường cần trả lời ba câu khác nhau:

- Tôi đang mua của ai, mỗi bên bán chịu trách nhiệm cho món nào?
- Những món nào có thể đi cùng nhau, giao đến đâu và dự kiến nhận khi nào?
- Nếu đổi phương án giao hoặc bỏ một nhóm, giá, ưu đãi, hàng được giữ và tiền phải trả thay đổi thế nào?

Không có một khóa nhóm duy nhất trả lời đúng cả ba câu. Nhóm theo nhà bán giúp giải thích chủ thể bán và ưu đãi của nhà bán. Nhóm theo kho giúp hình dung nguồn thực hiện, khi thông tin đó cần cho quyết định của khách. Nhóm theo phương án giao giúp khách so sánh thời gian, dịch vụ, địa chỉ và phí. Một dòng thương mại có thể liên quan nhiều nguồn thực hiện, nhưng vẫn phải giữ được định danh và giá trị đã chốt của từng đơn vị.

**Ranh giới của bài:** thiết kế yêu cầu nghiệp vụ cho cách phân nhóm giỏ và sự nối tiếp sang đặt hàng, giữ tồn, giao hàng, hủy hoặc trả một phần. Không xem việc vẽ các hộp trên màn hình là quyết định về số đơn hàng, số lần thu tiền, hóa đơn hay số kiện thực tế. Những đối tượng ấy phải có quy tắc riêng và có thể liên kết với nhau.

Một thiết kế đạt yêu cầu cần bảo toàn đồng thời ba điều:

1. **Lượng:** mỗi đơn vị được chọn mua chỉ thuộc đúng phần cần cộng ở một cách nhìn; tách nhóm không nhân đôi nhu cầu tồn.
2. **Tiền:** tổng phải trả được dựng từ các dòng và khoản phí, giảm thực sự; tiêu đề nhóm không tạo thêm khoản thu hay lượt hỗ trợ.
3. **Quyền:** điều kiện của mã, quà, hỗ trợ giao và hạn mức bám đúng phạm vi đã công bố, không bám ngẫu nhiên số nhóm đang hiện.

## 2. Phân biệt các đối tượng trước khi chọn cách nhóm

### 2.1. Những đối tượng nhìn giống nhau nhưng không thay thế nhau

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ | Không được suy ra tự động |
|---|---|---|---|
| Giỏ | Tập ý định mua đang được khách lựa chọn và chỉnh sửa | C-88 chứa hàng của An và Bình | Một giỏ luôn chỉ tạo một đơn bán hoặc một kiện |
| Dòng thương mại | Một lựa chọn mua xác định hàng, nhà bán, cấu hình và điều kiện | L1: hai bình A của An | Hai đơn vị phải lấy cùng kho hoặc giao cùng kiện |
| Nhóm nhà bán | Cách gom các dòng theo bên bán đã chọn | Nhóm An chứa L1, L2 | Tất cả món của An cùng được một ưu đãi hoặc cùng nguồn tồn |
| Nhóm nguồn thực hiện | Phần lượng dự kiến hoặc đã cam kết lấy từ nguồn đủ điều kiện | Một A từ W1, một A và một B từ W2 | Mỗi nhóm kho là một đơn bán độc lập |
| Nhóm phương án giao | Phần hàng có cùng điều kiện thực hiện một lựa chọn giao | Giao tiêu chuẩn từ W2 đến địa chỉ D1 | Kho hiện tại sẽ không thay đổi trong vận hành |
| Cam kết bán | Kết quả đã chấp nhận về bên bán, hàng, lượng, tiền và điều kiện | O-An-88 và O-Binh-88 cùng giao dịch đặt I-88 | Mỗi cam kết phải thu tiền bằng một giao dịch riêng |
| Kiện hoặc lần giao thực tế | Phần hàng được bàn giao trong thực hiện đơn | Kiện K2 chứa A thứ hai và B | Số kiện thực tế phải bằng số nhóm dự kiến trên giỏ |
| Khoản thu hoặc hoàn | Sự thực hiện nghĩa vụ tiền, có trạng thái riêng | Thu 1.315.000đ cho giao dịch I-88 | Đổi trạng thái một nhóm là tiền đã thu hoặc đã hoàn |

“Nhà bán” phải là bên bán của lựa chọn mua, không phải thương hiệu sản phẩm, đơn vị vận chuyển hoặc tên cửa hàng được dùng để trang trí giao diện. Nếu một SKU được hai nhà bán chào bán, các dòng giữ nguyên nhà bán khách chọn; chuyển chúng vào cùng một nhóm hình ảnh không được biến thành lựa chọn thay nhà bán.

### 2.2. Dòng, phần lượng và nhóm hiển thị

Giả sử L1 có số lượng hai. Một chiếc dự kiến lấy W1 và một chiếc dự kiến lấy W2. Có hai cách thể hiện hợp lệ nếu thông tin tiền và lượng rõ ràng:

- Giữ L1 là một dòng ở nhóm nhà bán, bên dưới cho biết hai phần giao, mỗi phần một chiếc.
- Hiện phần L1-W1 và L1-W2 ở hai nhóm giao, mỗi phần một chiếc, cùng truy về L1 và hai đơn vị không trùng nhau.

Không được hiện L1 số lượng hai trong cả hai nhóm kho rồi cộng bốn chiếc. Cũng không được dùng tổng dòng 486.000đ ở cả hai phần giao. Nếu cần thể hiện tiền theo từng phần, phải dùng phần phân bổ tương ứng; ở ca chính mỗi chiếc là 243.000đ.

Một món không được chia nhỏ về mặt giao nhận, như một thiết bị nguyên chiếc, không thể xuất hiện với số lượng vật lý nửa chiếc ở hai nhóm. Việc chia nguồn ở mức đơn vị, bộ hoặc cấu phần phải phù hợp đúng bản chất hàng và cam kết. Bộ nguyên hộp không được mặc định tách linh kiện chỉ để làm đẹp phương án giao.

### 2.3. Nhiều cách nhìn, không nhiều bản giỏ độc lập

Nhóm nhà bán và nhóm giao có thể là hai phép nhìn trên cùng tập dòng. Khi cộng theo từng cách nhìn, tổng hàng được chọn phải bằng nhau. Không cộng tổng nhóm nhà bán với tổng nhóm giao, vì đó là hai lần trình bày cùng giá trị.

Mỗi cách nhìn cần nói rõ mình bao phủ toàn giỏ, chỉ hàng đang chọn hay cả hàng lưu lại. Dòng chưa chọn mua có thể vẫn hiện trong nhóm nhà bán, nhưng không góp vào tổng đặt, ngưỡng ưu đãi hoặc lượng xin giữ của lần đặt hiện tại. Nếu nhóm chỉ gồm dòng chưa chọn, nút “đặt nhóm này” phải cho biết thao tác sẽ chọn những gì trước khi tạo cam kết.

## 3. Chọn trục nhóm theo quyết định cần hỗ trợ

### 3.1. Khi nào nhóm theo nhà bán?

Ưu tiên trục nhà bán khi giỏ có nhiều bên bán và các khác biệt sau ảnh hưởng đến quyết định mua:

- Mã giảm của nhà bán chỉ nhận một tập dòng thuộc bên đó.
- Phí hoặc mức hỗ trợ giao được tính theo cam kết của từng bên bán.
- Điều kiện hủy, đổi trả hoặc bảo hành phải giải thích theo lựa chọn bên bán.
- Khách có thể chọn hoặc bỏ mua riêng hàng của một nhà bán.
- Hệ thống có thể chấp nhận hoặc từ chối một phần theo bên bán, nếu mô hình này đã được chọn và thông báo rõ.

Nhóm theo nhà bán thường ổn định hơn nhóm theo kho, nhưng vẫn là cách nhìn dẫn xuất. Dòng đổi nhà bán là đổi lựa chọn thương mại, cần tính lại giá, quyền và khả năng đáp ứng. Không thực hiện ngầm bằng cách kéo dòng từ hộp này sang hộp khác.

### 3.2. Khi nào cần nhóm theo kho hoặc nguồn thực hiện?

Không phải cửa hàng nào cũng nên đưa tên kho lên giỏ. Chỉ cần lộ nhóm nguồn khi nó giúp khách hiểu một khác biệt có ý nghĩa: hàng phải giao nhiều đợt, chỉ nhận tại một điểm, phạm vi phục vụ khác nhau, phí hoặc thời gian khác nhau. Nếu kho chỉ là cách cửa hàng tổ chức nội bộ và khách không có lựa chọn liên quan, có thể trình bày “đợt giao 1/đợt giao 2” thay vì buộc khách hiểu mã kho.

Nếu nhóm kho còn là dự kiến, phải nêu đúng mức cam kết. “Dự kiến lấy từ W2” khác “đã giữ đủ hàng tại W2”. Việc tạo nhóm nguồn hoặc hiển thị còn hàng không tự giữ lượng vật lý.

Cần làm rõ người mua có được chọn kho không. Nếu không, thay đổi nguồn nội bộ nhưng giữ nguyên hàng, bên bán, phí và thời hạn đã cam kết có thể không đòi hỏi khách chọn lại. Nếu đổi nguồn làm thay ngày nhận hoặc khoản phải trả, đó là thay đổi thương mại cần xử lý theo quy tắc thay phương án, không chỉ đổi nhãn nhóm.

### 3.3. Khi nào nhóm theo phương án giao?

Trục này phù hợp khi khách cần chọn giữa giao nhanh, giao tiêu chuẩn, nhận tại điểm, giao một đợt hoặc giao nhiều đợt. Khóa nhóm có thể phải xét đồng thời:

| Căn cứ | Câu hỏi cần chốt | Ví dụ không được gộp tùy tiện |
|---|---|---|
| Địa chỉ hoặc điểm nhận | Hai phần có cùng đích và người nhận cần thiết không? | Một món giao D1, món khác nhận tại điểm P2 |
| Loại dịch vụ | Những món có cùng dịch vụ đã chọn không? | Một món giao nhanh, món khác giao tiêu chuẩn |
| Khoảng hứa giao | Có thể giao cùng khoảng khách chấp nhận không? | Hàng có sẵn hôm nay và hàng đặt trước tháng sau |
| Điều kiện hàng | Có cùng yêu cầu thực hiện được hỗ trợ không? | Hàng cần điều kiện bảo quản riêng và hàng thường |
| Bên chịu trách nhiệm giao | Có được gom qua các nhà bán không? | Hai nhà bán độc lập chưa có cơ chế giao gom |
| Nguồn đủ điều kiện | Nguồn nào thực hiện được đúng lượng và dịch vụ? | Kho có hàng nhưng ngoài vùng của dịch vụ được chọn |
| Lựa chọn tách hoặc gom | Khách đang chọn ưu tiên nào? | Tự đổi từ một đợt sang nhiều đợt có thu thêm phí |

Tên nhóm cần phản ánh đúng điều khách đang quyết định. “Giao nhanh” mà chỉ một trong ba dòng có thể giao nhanh là nhãn sai phạm vi. Có thể phải chia nhóm hoặc báo dòng không đáp ứng, không để khách hiểu toàn nhóm đã có cùng lời hứa.

## 4. Viết quy tắc thành hợp đồng phân nhóm

Trước khi thiết kế thao tác, mô tả một hợp đồng nhóm đủ để hai người phân tích đưa cùng giỏ đến cùng kết quả. Hợp đồng không nhất thiết là một tài liệu kỹ thuật; có thể là bảng quyết định và ví dụ nhận diện.

### 4.1. Những điều hợp đồng phải trả lời

1. **Mục đích:** nhóm dùng để trình bày bên bán, chọn giao hay làm phạm vi tính phí?
2. **Tập đầu vào:** tất cả dòng, chỉ dòng đang chọn hay chỉ phần lượng đủ điều kiện?
3. **Căn cứ tương đương:** những thuộc tính nào phải cùng nhau để được cùng nhóm?
4. **Quan hệ với dòng:** một dòng có được chia lượng qua nhóm không, theo đơn vị nào?
5. **Phạm vi tiền và quyền:** khoản nào tính theo dòng, nhà bán, toàn giỏ, nhóm giao hoặc kiện?
6. **Mốc và phiên bản:** kết quả đang dự kiến, được báo giá hay đã chấp nhận?
7. **Cách xử lý thiếu:** chưa biết nguồn, chưa biết phí hoặc không có phương án hợp lệ được thể hiện ra sao?
8. **Hệ quả thao tác nhóm:** chọn tất cả, xóa nhóm hoặc đổi giao sẽ tác động đến những dòng, lượng, quyền nào?
9. **Quy tắc thay đổi:** trường hợp nào chỉ đổi hiển thị, trường hợp nào phải tính lại và xin chấp nhận?
10. **Đầu ra đối soát:** dùng gì để nối nhóm dự kiến với dòng đơn, phần giữ và kiện thực tế?

### 4.2. Tính ổn định của định danh

Định danh dòng thương mại phải sống qua việc nhóm được dựng lại. Nếu hệ thống đổi “Nhóm giao 2” thành “Nhóm giao 1”, thao tác xóa hoặc trả hàng không được trỏ nhầm món khác. Mã nhóm có thể thay khi thành viên hoặc phương án thay đổi, nhưng cần biết nó thuộc bản giỏ và bản phương án nào.

Không dùng vị trí trên màn hình làm căn cứ duy nhất cho hành động. “Xóa nhóm thứ hai” gửi từ tab cũ là yêu cầu thiếu chắc chắn nếu ở tab mới nhóm thứ hai đã là nhà bán khác. Ý định phải gắn với tập dòng hoặc bản nhóm được khách thấy; khi không còn khớp, trả trạng thái hiện tại và yêu cầu xác nhận lại phạm vi thích hợp.

### 4.3. Nhóm rỗng, chưa xác định và không khả thi

- Nhóm hết dòng được chọn không tự tạo khoản phí giao tối thiểu nếu không có nghĩa vụ mua nào còn lại.
- Chưa xác định kho không đồng nghĩa không thể mua; có thể là đang chờ lập phương án. Nhưng chưa đủ căn cứ để hứa một ngày giao cụ thể.
- Một phần hàng chưa xác định phương án phải hiển thị riêng hoặc có lý do rõ; không được biến mất khỏi số lượng khách định mua.
- Không có phương án hợp lệ khác với phí bằng không. Không được trình bày “0đ” ở chỗ đáng ra là “chưa tính được”.
- Nếu có hàng không thể đặt cùng các món khác theo điều kiện đã chọn, phải cho khách thấy phương án sửa, bỏ món hoặc đặt riêng; không tự tạo thêm đơn trả tiền.

## 5. Tiền, ưu đãi và phí phải bám phạm vi nghiệp vụ

### 5.1. Tách tập xét điều kiện và tập nhận giảm

Một ưu đãi có thể kiểm tra ngưỡng trên toàn bộ hàng của nhà bán nhưng chỉ giảm một số sản phẩm. Một mã toàn giỏ có thể bao phủ nhiều nhà bán nhưng loại trừ hàng đặt trước. Nhóm hiển thị không thay cho hai tập này.

Ví dụ độc lập: nhóm An gồm bình, phụ kiện và một quà 0đ. Mã An yêu cầu tiền hàng hợp lệ từ 600.000đ nhưng không áp dụng phụ kiện. Không thể lấy tổng hiển thị của nhóm làm cả nền xét lẫn nền nhận giảm mà không đọc điều kiện. Quà 0đ không tăng nền tiền; phần chưa chọn mua cũng không đóng góp chỉ vì nằm cùng hộp.

Với mã áp dụng liên nhà bán, cần phân bổ xuống dòng trước khi dựng tổng nhóm sau giảm. Nếu lấy một khoản giảm toàn giỏ rồi trừ nguyên khoản đó ở từng nhà bán, số tiền khách trả sẽ thiếu. Nếu chuyển một dòng sang nhóm giao khác, phần giảm của dòng không tự tăng hoặc mất chỉ do nhãn nhóm thay đổi.

### 5.2. Không lặp phí hoặc hỗ trợ khi tách nhóm

Phải xác định rõ phí tính trên gì: một lần đặt, một cam kết nhà bán, một dịch vụ giao hay một kiện. Tương tự, hỗ trợ giao có thể có trần theo một đơn thương mại và một lượt theo khách, chứ không theo số kiện.

Nếu một nhà bán được hỗ trợ tối đa 40.000đ cho cả cam kết, tách hàng của họ thành hai kho không sinh hai lần hỗ trợ 40.000đ. Ngược lại, nếu phí thực tế phải tính trên hai phần giao trước khi chấp nhận, không được giấu một phần vì giao diện chỉ hiện một nhà bán. Tất cả khoản khách phải trả cần có căn cứ và tổng minh bạch trước cam kết.

Sau khi đơn được chấp nhận, việc cửa hàng tự tách thêm kiện không mặc định cho phép thu thêm tiền. Phải phân biệt thay đổi vận hành do cửa hàng tổ chức với thay đổi lựa chọn được khách chấp thuận. Chính sách bài toán có thể khác, nhưng phải được nêu trước và có kết quả kiểm chứng.

### 5.3. Các tổng cần phân biệt

| Tổng | Thành phần cần biết | Chỗ dễ sai |
|---|---|---|
| Tiền hàng trước giảm | Lượng được chọn × đơn giá đúng điều kiện | Cộng dòng chưa chọn hoặc cộng lặp phần tách kho |
| Giảm theo nhà bán | Các khoản thuộc đúng bên bán và tập nhận | Áp mã An sang hàng Bình |
| Giảm toàn giỏ | Khoản hợp lệ được phân bổ xuống dòng | Trừ toàn bộ một lần ở mỗi nhóm |
| Tiền hàng sau giảm | Tổng thực trả của từng đơn vị | Lấy giá danh mục hiện tại thay bản báo giá |
| Phí giao gốc | Các khoản phí thực sự của phương án đang chọn | Cộng đồng thời hai phương án thay thế |
| Hỗ trợ giao | Khoản hỗ trợ trong đúng trần và lượt | Nhân theo số kho hoặc số kiện |
| Phí giao khách trả | Phí gốc trừ hỗ trợ đúng phạm vi | Hỗ trợ vượt phí hợp lệ hoặc bỏ phụ phí |
| Tổng cần thu thêm | Nghĩa vụ đã chốt trừ nguồn đã được ghi nhận theo chính sách | Xem số dư hay tiền đã thu là một khoản giảm giá mới |

Một tổng nhóm phục vụ trình bày cần có tên đúng. “Nhóm An: 840.000đ” trong ca chính là tiền hàng sau giảm cộng phí giao khách trả của An, không phải chỉ tiền hàng và cũng không phải một khoản cộng thêm ngoài tổng giỏ.

## 6. Ví dụ hoàn chỉnh: hai nhà bán, ba nguồn và một phương án đã chọn

### 6.1. Dữ kiện và chính sách mẫu

Đây là dữ liệu học tập tự chứa. Các số tiền là đồng, không phát sinh thêm thuế hoặc phí ngoài các khoản nêu. Toàn bộ hàng đang chọn mua, cùng địa chỉ D1, dịch vụ tiêu chuẩn. Không dùng điểm hay số dư trong ca chính.

| Dòng | Nhà bán | Hàng | Lượng | Giá một đơn vị | Tiền trước giảm |
|---|---|---|---:|---:|---:|
| L1 | An | Bình A | 2 | 300.000đ | 600.000đ |
| L2 | An | Phụ kiện B | 1 | 400.000đ | 400.000đ |
| L3 | Bình | Hộp C | 2 | 250.000đ | 500.000đ |
| **Tổng** | | | **5** | | **1.500.000đ** |

Chính sách:

1. An giảm 10% cho L1 và L2. Bình không có giảm riêng.
2. Mã toàn giỏ giảm cố định 140.000đ trên toàn bộ tiền hàng sau giảm nhà bán, nếu nền này từ 1.000.000đ. Phân bổ tỷ lệ theo nền đủ điều kiện; ca chính không có phần dư đến đồng.
3. Phương án P1 dùng W1 cho một A, W2 cho một A và một B, W3 cho hai C. Ba phần giao tương ứng có phí gốc 30.000đ, 40.000đ và 25.000đ.
4. Cam kết của An được hỗ trợ giao tối đa 40.000đ **cho cả cam kết**, không phải mỗi kho. Phân bổ hỗ trợ theo thứ tự phần giao đã chốt: 30.000đ cho phần W1, 10.000đ cho phần W2. Bình không có hỗ trợ.
5. Chỉ chấp nhận toàn bộ tập đang chọn khi giữ đủ năm đơn vị và chốt được phương án, giá, quyền. Nếu một phần không đáp ứng, không tự chấp nhận phần còn lại.
6. Sau giao đủ, cho trả từng đơn vị hợp lệ; bảo lưu giá hàng giữ lại và không hoàn phí giao đã thực hiện trong ca chính. Dùng đúng phân bổ gốc, không thu hồi mã vì giảm ngưỡng sau trả.

Quy tắc thứ năm là lựa chọn nghiệp vụ của ví dụ, không phải tính chất tất yếu của mọi marketplace. Nếu sản phẩm thật chọn chấp nhận từng nhà bán độc lập, cần thiết kế thông báo, tổng tiền, quyền liên nhà bán và kết quả chưa biết riêng; không trộn hai mô hình trong một ca.

### 6.2. Tính tiền theo dòng trước khi dựng tổng nhóm

Giảm của An:

- L1: 600.000 × 10% = 60.000đ; còn 540.000đ.
- L2: 400.000 × 10% = 40.000đ; còn 360.000đ.
- L3: 500.000đ, không giảm riêng.

Nền sau giảm nhà bán là 1.400.000đ, đủ điều kiện mã. Mã 140.000đ tương ứng 10% nền nhận giảm của ca này:

| Dòng | Sau giảm nhà bán | Phân bổ mã toàn giỏ | Tiền hàng thực trả | Phân bổ từng đơn vị |
|---|---:|---:|---:|---|
| L1 | 540.000đ | 54.000đ | 486.000đ | A-1: 243.000đ; A-2: 243.000đ |
| L2 | 360.000đ | 36.000đ | 324.000đ | B-1: 324.000đ |
| L3 | 500.000đ | 50.000đ | 450.000đ | C-1: 225.000đ; C-2: 225.000đ |
| **Tổng** | **1.400.000đ** | **140.000đ** | **1.260.000đ** | Năm đơn vị không trùng |

Nhóm nhà bán An có tiền hàng 810.000đ; nhóm Bình có 450.000đ. Hai tổng cộng đúng 1.260.000đ. Mã toàn giỏ không phải 140.000đ cho An cộng thêm 140.000đ cho Bình.

### 6.3. Dựng nhóm giao P1 và đối chiếu với nhóm nhà bán

| Phần giao | Nội dung vật lý | Tiền hàng đã phân bổ | Phí gốc | Hỗ trợ | Phí khách trả | Tổng phần |
|---|---|---:|---:|---:|---:|---:|
| G1: An, W1, tiêu chuẩn, D1 | A-1 | 243.000đ | 30.000đ | 30.000đ | 0đ | 243.000đ |
| G2: An, W2, tiêu chuẩn, D1 | A-2 và B-1 | 567.000đ | 40.000đ | 10.000đ | 30.000đ | 597.000đ |
| G3: Bình, W3, tiêu chuẩn, D1 | C-1 và C-2 | 450.000đ | 25.000đ | 0đ | 25.000đ | 475.000đ |
| **Tổng P1** | **5 đơn vị** | **1.260.000đ** | **95.000đ** | **40.000đ** | **55.000đ** | **1.315.000đ** |

Nếu xem theo nhà bán:

| Nhóm nhà bán | Tiền hàng | Phí khách trả | Tổng hiển thị đã gồm phí |
|---|---:|---:|---:|
| An | 810.000đ | 30.000đ | 840.000đ |
| Bình | 450.000đ | 25.000đ | 475.000đ |
| **Tổng giỏ** | **1.260.000đ** | **55.000đ** | **1.315.000đ** |

Tổng theo nhà bán và theo phần giao bằng nhau vì đang trình bày cùng một giao dịch dưới hai trục. Không cộng 1.315.000đ của cách nhìn nhà bán với 1.315.000đ của cách nhìn giao hàng.

L1 vẫn là lựa chọn hai A của An. Khi ở cách nhìn giao, A-1 và A-2 xuất hiện ở hai phần với giá trị mỗi phần 243.000đ. Nếu hệ thống chỉ cho hiển thị một dòng L1, cần thể hiện rõ hai phần giao bên dưới và không đánh dấu toàn bộ L1 đã giao khi mới nhận A-1.

### 6.4. Phương án thay thế không được cộng vào P1

Xét **nhánh thay thế độc lập trước chấp nhận**: cửa hàng có một phương án P2 khả thi đã được kiểm tra, chuyển một A từ W1 sang W2 trước khi xuất, cho phép giao toàn bộ hàng An một đợt muộn hơn. Khách được thông báo thời gian muộn hơn và có quyền không chọn. Giả định P2 có phí An 45.000đ, hỗ trợ An vẫn tối đa 40.000đ; phí Bình vẫn 25.000đ, tiền hàng và mã không đổi.

Khi chọn P2, phí khách trả = 5.000 + 25.000 = 30.000đ; tổng cần trả = 1.260.000 + 30.000 = 1.290.000đ. Chênh lệch so với P1 là giảm 25.000đ nhưng lời hứa giao thay đổi. Không thể cho rằng P2 đã khả thi chỉ vì W2 cần thêm một A; điều kiện chuyển nguồn, lượng và thời gian phải được xác nhận theo mô hình phục vụ.

P2 thay thế P1. Không thu phí P1 55.000đ cộng P2 30.000đ. Không chọn P2 bằng cách tự dồn các dòng vào một hộp trên màn hình rồi bỏ qua sự thiếu một A tại W2. Nếu chọn P2 làm đổi điều kiện của một ưu đãi khác, phải xét và giải thích lại ưu đãi đó, dù ví dụ này giả định chỉ đổi phí và thời gian.

### 6.5. Khi khách bỏ mua một nhóm

Nhánh độc lập từ giỏ gốc: khách bỏ chọn toàn bộ nhóm Bình, giữ L1 và L2. Nền sau giảm nhà bán của tập chọn chỉ còn 900.000đ, dưới ngưỡng 1.000.000đ, nên mã toàn giỏ không còn điều kiện. An phải trả tiền hàng 900.000đ, không phải 810.000đ. Với P1 chỉ còn G1/G2, phí khách trả 30.000đ; tổng mới là 930.000đ.

Không được giữ nguyên giá An 810.000đ chỉ vì thao tác diễn ra ở nhóm Bình. Điều kiện mã có phạm vi toàn tập hàng chọn. Cũng không được tự chọn lại Bình để giữ ngưỡng. Khách phải thấy An tăng 90.000đ tiền hàng vì mã không còn đủ điều kiện, và tổng thanh toán thực sự vẫn giảm từ 1.315.000đ xuống 930.000đ do không mua hàng Bình.

### 6.6. Sản phẩm bàn giao: bản nhóm và sổ quyết định C-88

Các bảng ở mục 6.2–6.3 là đầu ra báo giá hoàn chỉnh. Để dùng chúng làm yêu cầu nghiệm thu, bổ sung **hợp đồng C88-GR v1**: giỏ C-88 v17, báo giá Q31, phương án P1, địa chỉ D1 và tập năm đơn vị `A-1/A-2/B-1/C-1/C-2` được khách đồng ý cùng nhau. Một ý định I-88 chỉ chấp nhận toàn bộ tập đó hoặc trả kết quả chưa chấp nhận/đang giải quyết rõ ràng; không chấp nhận ngầm từng bên bán.

| Thành phần bản chốt | Kết quả cụ thể phải bàn giao | Điều kiện kiểm chứng |
|---|---|---|
| Tập dòng thương mại | L1 An A:2; L2 An B:1; L3 Bình C:2 | Không đổi bên bán, cấu hình hoặc tập chọn khi chỉ đổi trục nhìn |
| Thành viên nhóm P1 | G1 A-1; G2 A-2/B-1; G3 C-1/C-2 | Hợp ba tập có năm đơn vị; giao từng cặp rỗng; L1 có hai phần một A |
| Sổ tiền hàng | A-1/A-2 mỗi 243.000đ; B-1 324.000đ; C-1/C-2 mỗi 225.000đ | Hàng 1.260.000đ; giảm An 100.000đ và mã 140.000đ không lặp |
| Sổ phí và hỗ trợ | G1/G2/G3 phí gốc 30.000/40.000/25.000đ; hỗ trợ 30.000/10.000/0đ | Hỗ trợ An đúng trần 40.000đ; phí khách trả 55.000đ |
| Tổng cần thu | An 840.000đ, Bình 475.000đ; cùng I-88 là 1.315.000đ | Không cộng lại tổng hai nhà bán vào tổng ba nhóm giao |
| Phạm vi nguồn giữ | W1 A:1; W2 A:1/B:1; W3 C:2 | Chỉ cam kết sau khi đủ toàn bộ; phần giữ tạm thất bại phải được giải quyết |
| Chuyển sang thực hiện | O-An-88 nối A-1/A-2/B-1; O-Binh-88 nối C-1/C-2 | Các kiện mới truy về đơn vị cũ; số kiện không tạo cam kết bán mới |
| Quyền trả và hoàn | R-A2 tối đa 243.000đ, R-C1 mới tối đa 225.000đ theo ca chính | Không cấp trùng cho cùng đơn vị; hạn mức tính cả khoản đang chờ |

Sổ sau tiếp nối **một lịch sử thành công duy nhất**, không cộng P2, bỏ Bình hoặc tiền muộn vào lịch sử này. Giả định hàng được giữ trong hạn chờ thu đã công bố; thu đủ trước hạn và chuyển sang thực hiện, nên hạn chờ thu không tự giải phóng lượng đang cam kết sau khi đã thu đủ.

| Mốc | Quyết định về nhóm, lượng và quyền | Trạng thái tiền quan sát được |
|---|---|---|
| CS00 — giỏ đã tính | C-88 v17/Q31/P1 là dự kiến; năm đơn vị chưa được bảo đảm chỉ vì đã hiện nhóm | Báo 1.315.000đ; thực thu 0đ |
| CS01 — chấp nhận I-88 | Giữ đủ W1 A:1, W2 A:1/B:1, W3 C:2; tạo đúng O-An-88/O-Binh-88 và bản chốt trên | Nghĩa vụ 1.315.000đ; chưa coi là đã thu |
| CS02 — trình duyệt gửi lại I-88 | Trả đúng tập cam kết CS01 hoặc trạng thái của nó; không tái giữ, dùng mã/hỗ trợ hoặc tạo bộ đơn mới | Nghĩa vụ không tăng, không khởi tạo khoản thu thứ hai vì gửi lại |
| CS03 — thu đủ, xuất và giao | G2 có thể thành hai kiện nội bộ; vẫn chỉ A-2/B-1 đã chốt, không thêm lượng hoặc phí | Thực thu 1.315.000đ; tiền ròng cùng số đó; phí khách trả vẫn 55.000đ |
| CS04 — nhận trả A-2 hợp lệ | Chấp nhận R-A2 theo đúng An và đơn vị gốc; hàng vào kiểm tra, chưa tự khả dụng lại | Nghĩa vụ còn 1.072.000đ; hoàn đã duyệt 243.000đ, đang chờ 243.000đ; chưa ghi đã hoàn |
| CS05 — kết quả hoàn A-2 đến hai lần | Ghi một kết quả cho cùng khoản; không nhận trả hoặc cấp quyền thêm lần | Hoàn thành công 243.000đ; đang chờ 0đ; ròng 1.072.000đ |
| CS06 — chấp nhận R-C1 mới | Chỉ C-1 của Bình được trả; không chuyển quyền hoàn sang An vì cùng chuyến giao | Nghĩa vụ còn 847.000đ; hoàn tăng thêm 225.000đ đang chờ; 243.000đ trước đã xong |
| CS07 — hoàn C-1 thành công | Còn A-1/B-1/C-2; nhóm vận hành có đổi cũng không thay phân bổ gốc | Tổng hoàn 468.000đ; ròng 847.000đ = 243.000 + 324.000 + 225.000 + 55.000đ |

**Nhánh ngoại lệ độc lập trước CS01:** nếu giỏ khác giữ A cuối ở W2, không chấp nhận P1 và không tự đặt Bình riêng. Phải trả kết quả phần thiếu, trạng thái các phần giữ tạm và lựa chọn sửa. P2 chỉ là lựa chọn khác nếu thực sự đủ nguồn, đã tính 1.290.000đ và khách đồng ý lời hứa giao muộn; không phải cách hợp thức hóa P1 đang thiếu.

**Nhánh hết giữ thay cho CS03 trở đi:** áp đúng mục 10.1, chưa thu trong hạn, giữ đã giải phóng và B thuộc giao dịch khác. Khoản thực thu muộn 1.315.000đ không khôi phục P1; ghi một nghĩa vụ hoàn toàn bộ. Trong lúc khoản hoàn còn chờ, trạng thái tiền ròng thực tế chưa bằng 0đ; chỉ sau xác nhận hoàn thành công mới đối chiếu ròng 0đ. Không cộng khoản này với 468.000đ của CS07.

### 6.7. Vì sao chọn cấu trúc này?

1. **Dùng đơn vị thương mại ổn định, nhóm dẫn xuất:** A-1/A-2 sống qua chuyển trục nhà bán sang nguồn và qua tách kiện; vì vậy không nhân lượng L1 hoặc trả nhầm A chưa giao chỉ do mã nhóm đổi.
2. **Tính quyền trước khi dựng tổng trình bày:** mã 140.000đ có một tập xét và một bản phân bổ xuống đơn vị. Đổi nhóm không cấp thêm giảm; bỏ Bình trước đặt buộc xét lại ngưỡng trên tập chọn mới.
3. **Chốt phương án cùng tiền và lời hứa:** P2 rẻ hơn 25.000đ nhưng giao muộn hơn. Cùng một nút chọn phải xác nhận cả hai chênh lệch, thay vì tự chọn rẻ nhất rồi xem khách đã đồng ý.
4. **Tách nghĩa vụ khỏi thực hiện tiền và hàng:** duyệt R-A2 chưa phải hoàn xong, nhận A-2 chưa phải hàng có thể bán. Sổ riêng khiến yêu cầu lặp, kết quả muộn và hai hồ sơ nối tiếp không dùng lại hạn mức.

### 6.8. Bộ Given–When–Then bàn giao cùng bản chốt

| Mã | Given — trạng thái đầu vào | When — sự kiện | Then — đầu ra quan sát được |
|---|---|---|---|
| CS-G1 | C-88 v17/Q31/P1 có năm đơn vị, chưa chấp nhận | Chuyển nhìn từ nhà bán sang nguồn | Vẫn năm đơn vị; tổng cùng 1.315.000đ, không tạo giữ hoặc quyền mới |
| CS-G2 | CS00, khách đã đồng ý đúng Q31/P1, đủ toàn bộ hàng/quyền | Xử lý I-88 lần đầu | Một tập O-An-88/O-Binh-88; lượng giữ đúng CS01; chỉ một bản giảm và hỗ trợ |
| CS-G3 | CS01 đã chấp nhận nhưng trình duyệt mất kết quả | Gửi lại I-88 cùng nội dung | Trả cùng tập cam kết/trạng thái, không thêm giữ hay nghĩa vụ thu; nếu đổi sang P2 thì xung đột nội dung |
| CS-G4 | Nhánh độc lập: A cuối W2 thuộc giỏ khác trước chấp nhận | I-88 đề nghị P1 | Không tự đặt Bình riêng hoặc đổi nguồn; hiển thị phần thiếu và kết quả giải quyết giữ tạm |
| CS-G5 | CS03 đã thu/giao đủ, A-2 chưa bị trả | Duyệt R-A2 rồi gửi lại khi tiền đang chờ | Chỉ một quyền 243.000đ và một khoản đang xử lý; không cấp thêm cho cùng A-2 |
| CS-G6 | Khoản R-A2 đang chờ | Nhận hai thông báo thành công cùng khoản | Hoàn thành công lũy kế 243.000đ, ròng 1.072.000đ; không tăng tồn bán được chỉ từ trạng thái tiền |
| CS-G7 | CS05, C-1 của Bình đủ điều kiện trả | Hồ sơ R-C1 mới hoàn thành công | Tăng thêm 225.000đ; tổng hoàn 468.000đ và ròng 847.000đ, truy đúng Bình |
| CS-G8 | Nhánh độc lập đã hết/giải phóng giữ, thiếu B, không tiếp tục | Thực thu muộn 1.315.000đ, kết quả thu lặp | Một khoản thực thu và nghĩa vụ hoàn 1.315.000đ; không giành lại B; hoàn thành công lặp vẫn chỉ đưa ròng về 0đ một lần |

## 7. Thiết kế thao tác ở cấp nhóm mà không làm sai ý định mua

### 7.1. Chọn tất cả, bỏ chọn và trạng thái chọn một phần

Nút chọn nhóm phải áp dụng trên tập dòng xác định. Nếu một số dòng không mua được, cần phân biệt “tất cả dòng đang hiện” với “tất cả dòng đủ điều kiện”. Không âm thầm đánh dấu đã chọn món không thể giao để tổng tiền nhìn đủ nhưng đến cuối mới loại.

Nhóm có thể có trạng thái chọn một phần. Ví dụ An có L1 được chọn và L2 chưa chọn; dấu chọn nhóm không được khiến người dùng tưởng toàn bộ An đang được đặt. Nếu thao tác chọn nhóm làm thêm B vào tập xét mã, cần tính lại tổng và quyền trên bản mới, không chỉ cập nhật ô đánh dấu.

Bỏ chọn không đồng nghĩa xóa nội dung và cũng không đồng nghĩa hủy đơn đã chấp nhận. Đặc tả phải nói rõ dòng còn lưu để mua sau hay bị xóa khỏi giỏ. Sau chốt thành công, thao tác bỏ chọn ở bản giỏ cũ không được tác động đến cam kết đã chuyển sang đơn.

### 7.2. Xóa nhóm và khôi phục

Lệnh xóa nhóm An nên được hiểu là xóa đúng các dòng/đơn vị thuộc An ở bản khách đang xem. Nếu một dòng của An đã được thêm sau đó ở thiết bị khác, không được xóa luôn chỉ vì nó cùng nhà bán mà khách chưa nhìn thấy. Có thể từ chối thao tác cũ để tải lại, hoặc áp đúng phạm vi được xác nhận theo chính sách rõ ràng.

Khôi phục nhóm vừa xóa là khôi phục ý định mua, không phục hồi chắc chắn giá, tồn, lượt mã hoặc phí cũ. Cần tính lại theo quyền hiện tại và giải thích thay đổi. Nếu quà tự sinh do nhóm đủ điều kiện, khôi phục hàng mua có thể khiến quà được đề xuất lại, nhưng chưa phải đã giữ quà cuối.

### 7.3. Đổi giao, địa chỉ và phạm vi tác động

Khi khách đổi giao cho G2, xác định có tác động riêng G2 hay cả An. Nếu hỗ trợ giao có trần chung An, thay G2 có thể đổi phân bổ hỗ trợ giữa G1 và G2. Nếu đổi địa chỉ toàn giỏ, cả ba phần giao có thể phải lập lại; không coi nhóm Bình đã chốt riêng trừ khi mô hình cam kết thực sự cho phép.

Trước chấp nhận, trình bày bản so sánh tối thiểu: phần lượng nào đổi nhóm, thời gian hoặc dịch vụ nào đổi, phí gốc/hỗ trợ/phí thực trả thay bao nhiêu, quyền nào được xét lại. Cùng một tổng không bảo đảm cùng quyền: chuyển 10.000đ hỗ trợ từ một phần sang phần khác có thể ảnh hưởng cách giải thích khi hủy một phần.

### 7.4. Chuyển nhóm không phải thay bên bán miễn phí

Không có thao tác nghiệp vụ hợp lệ kiểu “kéo bình của Bình sang nhóm An” mà vẫn coi toàn bộ điều kiện cũ giữ nguyên. Nếu khách chọn chào bán khác, đó là thay lựa chọn: nhà bán, đơn giá, phạm vi mã, bảo hành, nguồn tồn và phương án giao đều có thể đổi. Cần có kết quả xác nhận theo bản mới; không giữ khóa dòng cũ rồi chỉ đổi tiêu đề nhóm.

## 8. Từ phương án dự kiến đến giữ hàng và chấp nhận đơn

### 8.1. Xác nhận đồng thời những gì?

Ở ca chính, C-88 bản v17, tập L1/L2/L3, báo giá Q31 và phương án P1 tạo thành căn cứ để khách đồng ý. Khi gửi I-88, kết quả chấp nhận phải đối chiếu cùng các căn cứ đó với khả năng đáp ứng ở mốc được chọn.

- W1 cần giữ A:1.
- W2 cần giữ A:1 và B:1.
- W3 cần giữ C:2.
- Quyền giảm, hỗ trợ và lượt dùng cần đủ theo chính sách của chúng.
- Tổng được chấp nhận là 1.315.000đ, gồm phần An 840.000đ và Bình 475.000đ.

Nếu W2 chỉ còn A:0 do giao dịch khác vừa giữ chiếc cuối, P1 không còn khả thi. Theo mô hình toàn bộ của ví dụ, không được tạo cam kết An thiếu một A hoặc tự chấp nhận Bình rồi thông báo giỏ đã mua xong. Cần đưa kết quả thất bại hoặc phương án sửa rõ ràng; mọi phần giữ tạm không còn cần phải được giải phóng đúng một lần, hoặc hiển thị đang giải quyết cho tới khi biết kết quả.

### 8.2. Dòng nhóm không làm tăng tồn khả dụng

Cùng một nguồn A tại W2 có thể phục vụ hàng bán lẻ, combo hoặc nhiều chào bán. Việc những phần ấy nằm ở nhóm khác nhau không khiến mỗi nhóm có một chiếc riêng. Điều kiện nghiệm thu phải dựa trên lượng vật lý dùng chung và định mức cần giữ, không phải số nhãn “còn 1” ở từng nhóm.

Nếu nguồn thực hiện bị thay trong lúc lập phương án, phải xác định bản nào là căn cứ cuối để giữ hàng. Không vừa giữ theo P1 vừa theo P2 rồi cộng thành lượng đã cam kết; cũng không giải phóng P1 sau khi P2 thất bại mà quên trả lại kết quả chưa đặt được.

### 8.3. Trạng thái chưa biết không phải thất bại

Khách gửi I-88, kết nối mất sau khi hệ thống đã chấp nhận O-An-88 và O-Binh-88. Khách bấm lại cùng ý định. Kết quả phải trả đúng các cam kết đã tạo hoặc trạng thái đang xác minh của chính I-88. Không dựng lại nhóm từ giỏ hiện tại rồi tạo bộ đơn thứ hai.

Cùng mã ý định nhưng tập dòng, lượng hoặc phương án khác là xung đột, không phải bản sửa tự động. Nếu khách thật sự muốn đổi P1 sang P2 sau chấp nhận, phải đi qua quy trình thay đổi đơn được hỗ trợ, với điều chỉnh tiền và cam kết rõ ràng.

Số lần gọi hoặc số nhóm không phải số lượt dùng mã. Một I-88 thành công, được gửi lại ba lần, vẫn chỉ tạo một tập cam kết, một lượng giữ và số lượt quyền theo chính sách một lần đặt tương ứng.

### 8.4. Nếu sản phẩm chọn chấp nhận từng nhà bán độc lập

Đây là phương án thiết kế khác, không áp vào số tiền ca chính. Cần chốt ít nhất:

| Quyết định | Vì sao phải rõ |
|---|---|
| Khách có đồng ý mua phần thành công khi phần khác thất bại không? | Không biến ý định mua đủ thành mua thiếu trái lựa chọn |
| Mã toàn giỏ còn điều kiện sau khi bỏ phần thất bại không? | Ngưỡng và phân bổ có thể đổi trên phần còn lại |
| Khi một phần đang chưa biết, có được chốt phần khác không? | Tránh tạo hai kết quả bất nhất cho cùng giao dịch |
| Tiền được thu theo tập nào và khi nào điều chỉnh? | Một bên bán thất bại không cho phép giữ tiền của phần đó |
| Phí/hỗ trợ được phân xử theo đơn thương mại hay lần thanh toán? | Không nhân lượt hỗ trợ theo kết quả tách |
| Khách xem và xử lý nhóm chưa thành công ở đâu? | Không xóa mất các món chưa mua khỏi giỏ |

Không chỉ thêm cờ “cho phép một phần” rồi giữ nguyên mọi phép tính cũ. Mô hình cam kết một phần cần bộ ca nghiệm thu riêng về quyền, tiền, kết quả chưa biết và lần khách mua tiếp phần còn lại.

## 9. Thay đổi nhóm sau chấp nhận, hủy và trả một phần

### 9.1. Tách thêm kiện không được viết lại bản tiền

O-An-88 đã được chấp nhận 840.000đ và thu đủ trong tổng I-88. Cửa hàng sau đó tách G2 thành hai kiện để đáp ứng vận hành. Nếu khách không đổi dịch vụ và cam kết tiền không cho phép phát sinh phí, tổng An vẫn 840.000đ; hỗ trợ vẫn 40.000đ. Hai kiện không sinh thêm hai khoản hỗ trợ và không sinh phí mới cho khách.

Giữ được liên kết từ các kiện thực tế về A-2 và B-1 là quan trọng hơn giữ nguyên mã nhóm G2. Khi một kiện đã giao và kiện kia còn chờ, trạng thái L1/L2 phải phản ánh đúng lượng thực hiện. “Nhóm G2 đang giao” không đủ làm căn cứ kết luận cả hai đơn vị đã tới khách.

Nếu đổi nguồn làm chậm hơn lời hứa đã chốt, cần theo chính sách thay đổi hoặc xử lý ngoại lệ. Không thay ngày nhận trên nhóm rồi coi khách đã chấp thuận chỉ vì tổng tiền không đổi.

### 9.2. Trả một A của phần W2

Tiếp nối ca chính đã thu 1.315.000đ và giao đủ, khách trả A-2 hợp lệ. Theo chính sách đã nêu:

- Tiền thực trả A-2 là 243.000đ.
- Quyền hoàn được duyệt là 243.000đ, không phải 300.000đ giá trước giảm hoặc 486.000đ toàn L1.
- Phí giao khách trả vẫn 55.000đ vì đã thực hiện và không hoàn trong ca này.
- Sau khoản hoàn thành công, tiền ròng là 1.315.000 − 243.000 = 1.072.000đ.

Đối chiếu phần khách giữ: A-1 243.000đ + B-1 324.000đ + C-1/C-2 450.000đ + phí 55.000đ = 1.072.000đ. Bản nhóm vận hành có thể đã thay, nhưng đơn vị A-2 và phân bổ tiền gốc vẫn truy được.

Nếu R-A2 đang xử lý và cùng yêu cầu được gửi lại, quyền hoàn không tăng thêm. Nếu thông báo thành công của khoản hoàn đến hai lần, tổng hoàn vẫn 243.000đ. Nhận hàng trả vào kho kiểm tra không đồng nghĩa lập tức tăng hàng có thể bán; kết quả kiểm nhận là trục riêng với việc chấp nhận hoàn tiền.

### 9.3. Trả tiếp một C

Sau R-A2, một hồ sơ R-C1 mới hợp lệ nhận trả C-1. Quyền hoàn tăng thêm 225.000đ. Tổng hoàn sau hai khoản thành công là 468.000đ; tiền ròng 847.000đ. Đối chiếu A-1 243.000đ + B-1 324.000đ + C-2 225.000đ + phí 55.000đ = 847.000đ.

Không chuyển phần hoàn C-1 sang An chỉ vì vận hành từng gom hàng vào một chuyến giao chung. Nhà bán của dòng và nguồn tiền thực thu được lưu riêng với đơn vị vận chuyển hoặc nhóm giao.

### 9.4. Hủy trước thu hoặc trước giao là nhánh khác

Nếu chưa thu tiền, hủy phần Bình không tạo một khoản hoàn 475.000đ chỉ vì nhóm Bình từng có tổng đó. Cần tính nghĩa vụ mới của tập còn lại theo chính sách hủy và ưu đãi đã chốt. Nếu mô hình cho phép hủy nhóm và xét lại mã như lúc giỏ, An có thể về 930.000đ; nhưng đây là nhánh chính sách khác với trả sau giao bảo lưu giá. Không áp quy tắc 930.000đ ngầm vào ca hoàn A-2.

Với COD chưa thu, giảm phần cần giao là điều chỉnh số cần thu theo phương án được chấp thuận, không phải ghi nhận đã hoàn tiền. Nếu mới thu một phần, đối chiếu số thu ròng, nghĩa vụ còn lại và các khoản hoàn đang chờ trước khi cấp thêm lệnh. Tổng giảm nghĩa vụ không luôn bằng tiền cần hoàn ngay.

### 9.5. Quà của nhà bán không phải quà của từng kho

Ví dụ độc lập: An tặng một túi G giá 0đ cho một cam kết có tiền hàng sau mọi giảm từ 800.000đ. Nếu dùng số tiền hàng An của ca chính là 810.000đ, được đúng một suất G, không phải G1 và G2 mỗi phần một suất. Phải chọn một phần giao đủ điều kiện để thực hiện G và giữ tồn G theo đúng nguồn.

Nếu G2 bị tách kiện, suất quà vẫn một. Nếu khách trả A-2 làm tiền hàng giữ lại của An thấp ngưỡng, chính sách quà cần quyết định thu hồi, cho giữ hoặc xử lý ngoại lệ; không tự trừ giá tham khảo túi vào 243.000đ tiền hoàn. Mọi điều chỉnh phải có căn cứ, phạm vi suất và lịch sử đã xử lý để không thu hồi hai lần qua hai nhóm.

## 10. Ngoại lệ, dữ liệu đối soát và luồng quyết định

### 10.1. Các thay đổi cần phân loại

| Tình huống | Điều cần giữ đúng | Kết quả không được chấp nhận |
|---|---|---|
| Tab cũ đổi G2 sau khi tab mới chọn P2 | Ý định gắn bản phương án khách đã thấy | Áp phí hoặc tập hàng G2 cũ vào nhóm P2 mới |
| Cùng nhà bán, hai địa chỉ | Lượng và phí theo từng đích, quyền theo phạm vi riêng | Gộp một nhãn rồi bỏ một địa chỉ |
| Nguồn không phục vụ giao nhanh | Phương án phải thực hiện được đúng dịch vụ | Hứa nhanh vì kho còn hàng thường |
| Chuyển nguồn nội bộ sau chấp nhận | Cam kết hàng/tiền/thời gian đã chốt | Dùng kho mới để tính lại giá khách trả |
| Dòng vừa được bỏ chọn nhưng kết quả tính phí cũ về muộn | Bản tính gắn phiên bản tập chọn | Thêm lại nhóm hoặc khoản phí đã hết phạm vi |
| Một bên bán ngừng chào bán trước chấp nhận | Không tự đổi bên bán hoặc gộp sang bên khác | Tạo đơn với nhà bán khách chưa chọn |
| Quà hết ở nhóm đang được gán | Quyền quà và khả năng giao phải phân biệt | Xóa quà khỏi bản cam kết mà không giải thích |
| Hết hạn giữ rồi tiền đến muộn | Khoản thực thu và nghĩa vụ xử lý được ghi riêng | Lấy lại hàng đã cam kết cho giao dịch khác |

Ở nhánh tiền muộn của I-88, giả định giữ đã hết và giải phóng hợp lệ; chiếc B ở W2 đã thuộc giao dịch khác, cửa hàng không có phương án thay được khách chấp thuận, nên không tiếp tục thực hiện. Nếu thực thu muộn 1.315.000đ, cần ghi khoản thực thu và một nghĩa vụ hoàn toàn bộ 1.315.000đ theo nhánh này. Không hồi sinh P1 hoặc mã hỗ trợ chỉ bằng việc nhận thông báo thu. Thông báo lặp về cùng khoản thu/hoàn không tạo thêm nghĩa vụ. Đây là nhánh thay thế, không cộng với ca đã giao rồi trả A-2.

### 10.2. Bộ dữ liệu nghiệp vụ tối thiểu

Không cần thiết kế hệ thống lưu trữ trong bài này, nhưng cần xác định dữ kiện nào phải truy lại được để giải thích kết quả:

| Nhóm dữ kiện | Nội dung cần truy vết | Dùng để trả lời |
|---|---|---|
| Ý định mua | Giỏ, phiên bản, tập chọn, dòng, lượng, bên bán, cấu hình | Khách thực sự đã đồng ý mua gì? |
| Kết quả phân nhóm | Trục nhóm, bản nhóm, thành viên và phần lượng | Vì sao L1 xuất hiện ở hai phần giao? |
| Phương án | Đích, dịch vụ, khoảng hứa, nguồn dự kiến, trạng thái khả thi | Khách chọn P1 hay P2, với lời hứa nào? |
| Báo giá | Giá và từng lớp giảm theo dòng/đơn vị, phí, hỗ trợ, tổng | Vì sao tổng là 1.315.000đ? |
| Căn cứ quyền | Chương trình, phạm vi, phiên bản, ngưỡng, trần, lượt | Vì sao An chỉ được hỗ trợ 40.000đ dù hai kho? |
| Chấp nhận | Ý định I-88, bản khách đồng ý, tập cam kết và kết quả từng phần | Bấm lại có tạo đơn khác không? |
| Giữ và thực hiện | Nhu cầu nguồn, lượng đã giữ/giải phóng/xuất/giao theo đơn vị | Phần nào thật sự đã có hàng và đã giao? |
| Thay đổi | Nguyên nhân, người quyết định, bản trước/sau, chấp thuận cần thiết | Ai đổi phương án, vì sao phí thay đổi? |
| Thu và hoàn | Nghĩa vụ, khoản thực hiện, trạng thái và nguồn liên quan | Đang chờ hay đã hoàn 243.000đ? |
| Trả hàng | Đơn vị gốc, hồ sơ, lượng đủ điều kiện, kết quả kiểm nhận | Vì sao trả A-2 không hoàn cả L1? |

Không cần đưa mã nội bộ dài hoặc vị trí kho chi tiết lên mọi màn hình khách. Có thể dùng nhãn dễ đọc, nhưng bộ phận vận hành phải đối chiếu được về cùng dữ kiện. Chứng từ liên quan đến bên bán hoặc khoản thu phải theo đúng mô hình bán và quy định áp dụng; số nhóm kho trên giỏ không tự quyết định số chứng từ.

### 10.3. Luồng quyết định khái quát

```mermaid
flowchart TD
    A["Nhận ý định với bản giỏ và tập chọn"] --> B{"Ý định đã có kết quả hoặc đang xử lý?"}
    B -- "Có" --> C["Trả đúng kết quả hoặc trạng thái cũ"]
    B -- "Chưa" --> D["Xác định dòng, nhà bán và lượng được chọn"]
    D --> E["Lập phương án giao khả thi và các nhóm dẫn xuất"]
    E --> F["Tính giảm theo phạm vi, phí và trần hỗ trợ"]
    F --> G{"Khách đã đồng ý đúng bản tiền và lời hứa?"}
    G -- "Chưa" --> H["Giải thích thay đổi và chờ lựa chọn"]
    G -- "Rồi" --> I{"Đủ hàng và quyền theo cùng phương án?"}
    I -- "Không" --> J["Không chấp nhận tập mua; giải quyết phần giữ tạm"]
    J --> H
    I -- "Có" --> K["Chấp nhận một tập cam kết và lưu phân bổ gốc"]
    K --> L["Thực hiện giao theo đơn vị, theo dõi thu riêng"]
    L --> M["Hủy hoặc trả theo bản chốt và lịch sử đã xử lý"]
```

Sơ đồ dùng mô hình chấp nhận toàn bộ của ca chính. Nhánh kiểm tra yêu cầu đã có kết quả đi trước việc lập lại nhóm để lần gửi lại không bị biến thành lần mua mới. Các trạng thái tiền đến muộn và quyền hoàn theo từng đơn vị cần đọc cùng quy tắc ở trên, không suy từ một nhãn “nhóm hoàn tất”.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca dưới dùng bộ dữ kiện mục 6, trừ khi ghi rõ nhánh độc lập. Mỗi ca cần ghi trạng thái đầu vào đủ để không cộng lẫn các lịch sử thay thế.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC01 | Nhóm toàn giỏ theo nhà bán | An có L1/L2, Bình có L3; tổng năm đơn vị, không đổi bên bán |
| AC02 | Xem cùng giỏ theo nguồn P1 | W1 A:1; W2 A:1/B:1; W3 C:2; cộng lại đúng A:2/B:1/C:2 |
| AC03 | L1 xuất hiện ở G1 và G2 | Mỗi phần một A, 243.000đ; không hiện số lượng hai hoặc 486.000đ ở cả hai phần |
| AC04 | Áp giảm An và mã toàn giỏ | Giảm An 100.000đ; mã 140.000đ được chia 54.000/36.000/50.000đ; hàng ròng 1.260.000đ |
| AC05 | Hai kho của An cùng tính hỗ trợ | Tổng hỗ trợ chỉ 40.000đ, chia 30.000/10.000đ theo bản chốt; phí khách trả An 30.000đ |
| AC06 | Đối chiếu tổng P1 hai cách nhìn | Tổng nhà bán 840.000 + 475.000 = tổng phần giao 243.000 + 597.000 + 475.000 = 1.315.000đ |
| AC07 | Chuyển cách hiển thị từ nhà bán sang phần giao | Không thay tập chọn, giá, lượt, lượng giữ hay tạo thêm khoản thu |
| AC08 | Chọn P2 khả thi trước chấp nhận, đồng ý giao muộn hơn | Phí khách trả 30.000đ; tổng 1.290.000đ; P2 thay P1, không cộng phí hai phương án |
| AC09 | Khách chưa đồng ý thời gian mới của P2 | Không tự chấp nhận P2 chỉ vì rẻ hơn; giữ trạng thái chờ lựa chọn |
| AC10 | Bỏ chọn Bình ở giỏ gốc | Nền nhận mã còn 900.000đ dưới ngưỡng; tiền hàng An 900.000đ, phí 30.000đ, tổng 930.000đ |
| AC11 | Chỉ L1 của An được chọn, L2 chưa chọn | Nhóm có trạng thái chọn một phần; L2 không đóng góp ngưỡng, tổng đặt hoặc yêu cầu giữ |
| AC12 | Tab cũ xóa nhóm sau khi thành viên thay đổi | Không xóa thêm dòng khách chưa xác nhận; trả xung đột hoặc áp phạm vi đúng chính sách bản đã thấy |
| AC13 | Chưa có phương án cho một phần hàng | Phần hàng và lý do vẫn nhìn thấy; không coi phí chưa biết là 0đ hoặc âm thầm bỏ món |
| AC14 | W2 mất chiếc A cuối trước chấp nhận I-88 | P1 thất bại theo mô hình toàn bộ; không tự đặt Bình riêng; phần giữ tạm không còn cần được giải quyết đúng một lần |
| AC15 | Hai giỏ cùng tranh một B dùng chung tại W2 | Chỉ một cam kết giữ được B cuối; khác nhóm/nhà bán trình bày không tạo thêm tồn |
| AC16 | I-88 thành công nhưng trình duyệt không nhận phản hồi, gửi lại đúng nội dung | Trả cùng tập cam kết, tổng và lượng giữ; không dùng mã hoặc hỗ trợ thêm lần |
| AC17 | Cùng I-88 gửi lại với P2 hoặc lượng khác | Nhận xung đột nội dung, không tự thay P1 đã chấp nhận hoặc tạo giao dịch thứ hai |
| AC18 | Sau chấp nhận An, cửa hàng tách G2 thành hai kiện nội bộ | Tổng An vẫn 840.000đ; hỗ trợ vẫn 40.000đ; không thu thêm phí nếu không có thay đổi được phép |
| AC19 | Mới giao A-1 của L1 | L1 giao 1/2; A-2 chưa giao; không đánh dấu toàn L1 hoàn tất chỉ vì G1 đã xong |
| AC20 | Ca chính giao/thu đủ, trả A-2 hợp lệ | Duyệt 243.000đ; sau hoàn ròng 1.072.000đ; không hoàn cả dòng hoặc giá 300.000đ |
| AC21 | Gửi lại R-A2 khi khoản hoàn đang chờ, rồi kết quả thành công đến hai lần | Một nghĩa vụ, một khoản hoàn 243.000đ; đang chờ vẫn chiếm hạn mức, không cấp lặp |
| AC22 | Sau AC20, hồ sơ mới trả C-1 hợp lệ | Hoàn tăng thêm 225.000đ; tổng hoàn 468.000đ; ròng 847.000đ; đúng bên bán Bình |
| AC23 | Nhánh độc lập hết giữ, không tiếp tục vì thiếu B, thực thu muộn 1.315.000đ | Không hồi sinh P1 hay giành lại B; ghi một nghĩa vụ hoàn toàn bộ khoản thu, thông báo lặp không nhân tiền |
| AC24 | Nhánh độc lập một suất quà An, G2 bị tách kiện | Vẫn một suất theo cam kết; không sinh quà theo số nhóm, không tự trừ giá quà khi trả hàng mua |

Ngoài các giá trị tiền, cần kiểm tra phạm vi tác động sau thao tác: món nào vẫn trong giỏ, món nào đã vào cam kết, phần lượng nào đang giữ và phiên bản nào khách đã đồng ý. Một ca chỉ đối chiếu tổng thanh toán có thể bỏ sót việc giá giữa hai đơn vị bị đổi cho nhau hoặc quyền bị dùng hai lần.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc dấu hiệu | Cách sửa yêu cầu |
|---|---|---|
| Coi một hộp giao diện là một đơn bán | Đổi bố cục làm đổi số đơn, lần thu hoặc chính sách | Định nghĩa cam kết bán riêng, nối nhóm bằng dữ liệu |
| Gộp theo thương hiệu thay bên bán | Mã, trách nhiệm và nguồn tiền bị lẫn | Dùng đúng bên bán của lựa chọn mua |
| Cộng toàn dòng ở mỗi kho liên quan | L1 hai A thành bốn A, tiền và tồn nhân đôi | Chia phần lượng không trùng, giữ liên kết về dòng |
| Dùng nhóm kho làm bằng chứng đã giữ | Nhiều khách cùng được hứa món cuối | Tách dự kiến nguồn khỏi kết quả giữ đủ lượng |
| Trừ nguyên mã toàn giỏ ở từng nhà bán | Tổng con thấp hơn tổng giảm được cấp | Phân bổ một khoản xuống đúng tập dòng |
| Nhân hỗ trợ giao theo số kiện | Tách kho tạo thêm tiền giảm ngoài trần | Gắn hỗ trợ với cam kết/lượt thực, không với hộp hiển thị |
| Đổi phương án chỉ cập nhật phí | Bỏ sót thời gian, dịch vụ hoặc phạm vi hàng | Xác nhận cả tiền và lời hứa theo cùng bản |
| Giấu phần không lập được phương án | Khách mua thiếu mà tưởng đã chốt đủ | Giữ phần thiếu nhìn thấy và yêu cầu quyết định |
| Bỏ chọn một nhóm không tính lại mã liên nhóm | Tiếp tục hưởng quyền khi nền không đủ | Tính lại trên toàn tập chọn chịu ảnh hưởng |
| Gửi lại tạo nhóm và đơn mới | Dùng quyền, giữ hàng và thu tiền hai lần | Nhận diện cùng ý định trước khi lập lại phương án |
| Tự chấp nhận nhà bán còn hàng khi mô hình yêu cầu đủ | Thay ý định mua mà khách chưa đồng ý | Ghi rõ mô hình toàn bộ hoặc một phần và nghiệm thu riêng |
| Lấy nhóm thực hiện hiện tại để hoàn tiền | Trả A-2 bị nhầm bên bán, giá hoặc lượng | Hoàn theo đơn vị và phân bổ gốc của cam kết |
| Đồng nhất xóa giỏ, hủy đơn và hoàn tiền | Xóa giao diện bị coi là tiền đã hoàn | Tách vòng đời ý định, cam kết và khoản tiền |
| Đổi nguồn nội bộ rồi thu thêm phí tự động | Khách gánh chi phí ngoài cam kết đã chốt | Phân loại thay đổi vận hành và thay đổi cần khách chấp thuận |

## Bài thực hành

### Bài 1. Hai cách nhìn trên cùng một tập hàng

Một giỏ có các dòng đã được chọn và chốt tiền hàng sau giảm như sau:

- L1: An bán hai hộp P, mỗi hộp thực trả 180.000đ.
- L2: An bán một Q, thực trả 240.000đ.
- L3: Bình bán ba R, mỗi R thực trả 120.000đ.

Phương án giao dự kiến lấy một P từ W1; một P và Q từ W2; ba R từ W3. Không có thêm giảm tiền hàng. Phí gốc W1/W2/W3 là 20.000/35.000/25.000đ. An được hỗ trợ tổng tối đa 30.000đ, phân bổ 20.000đ vào W1 rồi 10.000đ vào W2. Bình không được hỗ trợ.

Yêu cầu:

1. Lập tổng tiền hàng và lượng theo nhà bán, rồi theo phần giao; chỉ ra vị trí L1 bị chia lượng.
2. Tính phí khách trả và tổng phải trả theo hai cách nhìn mà không cộng trùng.
3. Giả sử nhân viên đề nghị cấp 30.000đ hỗ trợ cho cả W1 và W2, nêu sai lệch tiền và quy tắc bị vi phạm.
4. Nếu chỉ thay cách hiển thị từ kho sang nhà bán, nêu những dữ kiện không được đổi.

<details>
<summary>Phần tự đối chiếu bài 1</summary>

1. An có P:2/Q:1, tiền hàng 360.000 + 240.000 = 600.000đ. Bình có R:3, tiền hàng 360.000đ. Tổng sáu đơn vị, 960.000đ. Theo phần giao: W1 một P 180.000đ; W2 một P và Q 420.000đ; W3 ba R 360.000đ. Hai phần của L1 mỗi phần một P, không lặp hai P ở mỗi kho.
2. W1 khách trả phí 0đ, W2 trả 25.000đ, W3 trả 25.000đ; tổng phí 50.000đ. Tổng theo phần giao 180.000 + 445.000 + 385.000 = 1.010.000đ. Theo nhà bán An 600.000 + 25.000 = 625.000đ, Bình 360.000 + 25.000 = 385.000đ; tổng vẫn 1.010.000đ.
3. Nếu thực sự áp đủ 30.000đ cho mỗi kho thì W1 chỉ có phí hợp lệ 20.000đ, không được giảm quá phí; ngay cả chặn W1 ở 20.000đ và W2 ở 30.000đ, An cũng hưởng 50.000đ thay vì trần 30.000đ, thừa 20.000đ. Tổng bị hạ sai còn 990.000đ. Cần kiểm tra trần của cam kết An, không chỉ chặn từng phí về không âm.
4. Tập chọn, nhà bán, định danh dòng/đơn vị, tiền hàng, phân bổ hỗ trợ, phí, lượng giữ nếu đã có và trạng thái cam kết không thay chỉ vì đổi bố cục.

</details>

### Bài 2. Bỏ nhóm làm mất mã toàn giỏ

Ca này độc lập. Giỏ có An bán X giá 600.000đ và Bình bán Y giá 400.000đ, mỗi món một đơn vị, không giảm riêng nhà bán. Mã toàn giỏ giảm 100.000đ khi tiền hàng trước mã từ 900.000đ; giảm tỷ lệ trên cả X và Y. Phí giao khách trả là 30.000đ cho An, 20.000đ cho Bình. Khi còn đủ hàng, nếu sau giao khách trả một món hợp lệ thì bảo lưu phân bổ gốc và không hoàn phí giao.

Yêu cầu:

1. Tính tiền thực trả X, Y và tổng giỏ khi chọn đủ hai nhóm.
2. Trước chấp nhận, khách bỏ chọn Bình. Tính lại số phải trả và nội dung cần giải thích cho An; không giả định giữ mã.
3. Trong nhánh khác, đã chọn đủ, thu và giao đủ, sau đó trả Y. Tính tiền hoàn và tiền ròng theo chính sách đã nêu. Vì sao khác nhánh bỏ chọn trước đặt?
4. Khi yêu cầu hoàn Y đang chờ được gửi lại, kết quả tiền cần bảo toàn là gì?

<details>
<summary>Phần tự đối chiếu bài 2</summary>

1. Nền 1.000.000đ đủ ngưỡng. X nhận giảm 60.000đ, trả 540.000đ; Y nhận giảm 40.000đ, trả 360.000đ. Tiền hàng 900.000đ, phí 50.000đ, tổng 950.000đ. Nhóm An 570.000đ, Bình 380.000đ nếu tổng nhóm đã gồm phí.
2. Chỉ X còn nền 600.000đ, không đạt 900.000đ. Mã mất điều kiện, X phải trả 600.000đ và phí 30.000đ, tổng 630.000đ. Giải thích mất phần giảm X 60.000đ do tập chọn không đủ ngưỡng; không tự chọn lại Y và không chỉ trừ tổng nhóm Bình 380.000đ khỏi 950.000đ.
3. Nhánh đã chấp nhận và thực hiện đủ dùng bản phân bổ gốc theo chính sách bảo lưu. Hoàn Y 360.000đ, tiền ròng 590.000đ = X 540.000đ + phí 50.000đ. Bỏ chọn trước đặt là tính quyền cho tập mua mới; trả sau giao là xử lý một cam kết lịch sử theo chính sách riêng. Không tự xét lại mã hoặc hoàn phí nếu đề đã nói bảo lưu và không hoàn phí.
4. Một hồ sơ và nghĩa vụ hoàn 360.000đ. Đang chờ vẫn chiếm hạn mức của Y; lần gửi lại không tạo thêm khoản 360.000đ. Sau một kết quả thành công hợp lệ, tổng hoàn vẫn 360.000đ dù thông báo thành công bị lặp.

</details>

### Bài 3. Đặc tả món cuối, ba nhóm giao và kết quả chưa biết

Ca độc lập. Giỏ C-72 có An bán S:2, mỗi đơn vị thực trả 150.000đ, và Bình bán T:1, thực trả 200.000đ. Phương án H1 lấy một S từ W1, một S từ W2 và một T từ W3; phí khách trả lần lượt 10.000/20.000/25.000đ. Không có giảm bổ sung. W2 chỉ còn một S đủ điều kiện để giữ. Khách đồng ý H1 và tổng báo giá. Chính sách chỉ chấp nhận toàn bộ tập đang chọn; giữ chờ thu hết hạn sau 15 phút. Nếu không thể tiếp tục sau hết giữ và không có phương án thay được đồng ý, hoàn toàn bộ khoản thực thu muộn. Nếu đã thu/giao đủ, được trả từng đơn vị, bảo lưu giá, không hoàn phí giao.

Yêu cầu:

1. Xác định tập lượng phải giữ, tổng tiền và phạm vi cam kết; nêu khác biệt giữa ba nhóm giao và hai nhà bán.
2. Viết kết quả nghiệm thu khi giỏ khác giữ được S cuối tại W2 trước C-72. Có được tự đặt T riêng không?
3. Trong nhánh C-72 đã chấp nhận thành công nhưng mất phản hồi, mô tả gửi lại cùng ý định và gửi lại cùng mã nhưng đổi H1 sang phương án khác.
4. Tách hai nhánh: đã giao đủ rồi trả một S; hoặc hết giữ chưa giao, T đã thuộc giao dịch khác rồi mới thực thu đủ tiền. Tính nghĩa vụ hoàn của mỗi nhánh và nêu điều không được cộng lẫn.

<details>
<summary>Phần tự đối chiếu bài 3</summary>

1. Giữ W1 S:1, W2 S:1, W3 T:1; tiền hàng 500.000đ, phí 55.000đ, tổng 555.000đ. Ba phần giao nhưng hai bên bán: An hàng 300.000đ + phí 30.000đ = 330.000đ; Bình 200.000 + 25.000 = 225.000đ. Không suy ba đơn bán từ ba nhóm kho, không cộng hai cách nhìn thành 1.110.000đ.
2. Khi không giữ được S tại W2, không chấp nhận tập mua H1 theo mô hình toàn bộ. Không tự đặt T riêng hoặc tự thay kho mà không kiểm tra phương án/đồng ý cần thiết. Các phần giữ tạm đã có phải giải quyết đúng phạm vi, không phát sinh cam kết nửa vời không được thông báo.
3. Gửi lại đúng ý định/nội dung trả cùng tập cam kết và tổng 555.000đ hoặc trạng thái đang xác minh của chính ý định. Không thêm S giữ hoặc giao dịch thu. Cùng mã nhưng đổi phương án là xung đột; không tự sửa cam kết H1 và không tạo lần mua mới. Nếu muốn đổi sau chấp nhận, dùng quy trình thay đổi đơn có hỗ trợ.
4. Nhánh đã giao đủ: trả một S hoàn 150.000đ; tiền ròng 405.000đ = S còn lại 150.000 + T 200.000 + phí 55.000. Nhánh hết giữ, không thể tiếp tục: thực thu muộn 555.000đ tạo một nghĩa vụ hoàn 555.000đ, không giành lại T. Hai nhánh thay thế, không tạo tổng hoàn 705.000đ cho cùng một khoản thu 555.000đ. Trong từng nhánh, các lần gửi lại hoặc thông báo lặp không làm tăng nghĩa vụ đã có.

</details>

### Bài 4. Thiết kế bản nhóm có hai nhà bán, hai phương án và hai hồ sơ trả

Ca độc lập C-94. Lan bán P:2, giá 200.000đ/đơn vị, và Q:1 giá 300.000đ; Minh bán R:2, giá 150.000đ/đơn vị. Lan giảm 10% trên P/Q. Mã toàn giỏ giảm 93.000đ nếu tiền hàng sau giảm nhà bán từ 900.000đ; phân bổ tỷ lệ trên toàn bộ nền đó. Không có điểm, thuế hay khoản khác.

Phương án H1: W1 giao P-1, W2 giao P-2/Q-1, W3 giao R-1/R-2; phí gốc 20.000/35.000/30.000đ. Lan có trần hỗ trợ chung 30.000đ, cấp 20.000đ cho W1 rồi 10.000đ cho W2; Minh không có hỗ trợ. H2 là **phương án khả thi khác đã kiểm tra trước chấp nhận**, gom hàng Lan ở W2, giao muộn hơn một ngày; phí Lan 40.000đ, hỗ trợ chung vẫn 30.000đ; Minh không đổi. Không cộng hai phương án.

Khách ở hai tab: tab cũ thấy H1; tab mới chọn H2 nhưng chưa xác nhận, chưa có cam kết. Ở nhánh chính riêng, khách xác nhận lại H1 và đủ toàn bộ hàng/quyền, I-94 được chấp nhận, thu và giao đủ. Chính sách sau giao bảo lưu tiền hàng gốc, không hoàn phí giao. R-P2 chấp nhận trả P-2, khoản hoàn còn chờ khi khách gửi lại. Sau khi hoàn xong, hồ sơ mới R-R1 nhận trả R-1 hợp lệ. Không có quà trong bài này.

Yêu cầu:

1. Tính từng lớp giảm và tiền từng đơn vị P/Q/R; tổng hàng, phí khách trả, tổng H1 theo cả nhà bán và phần giao. Kiểm tra lượng không trùng.
2. Tính tổng H2, chênh lệch tiền/lời hứa với H1 và nêu đầu ra khi tab cũ thao tác trên bản nhóm không còn khớp lựa chọn đang xác nhận.
3. Lập sổ quyền hoàn/đang chờ/đã hoàn/ròng cho R-P2 và R-R1; nêu kết quả khi R-P2 hoặc thông báo thành công bị lặp.
4. Bàn giao tối thiểu bốn GWT về đổi trục nhìn, xác nhận phương án, thiếu P cuối tại W2 theo mô hình chỉ chấp nhận toàn bộ và hoàn đúng nhà bán sau tách kiện. Chỉ rõ bản dòng/đơn vị/nhóm cần truy lại.

<details>
<summary>Phần tự đối chiếu bài 4</summary>

1. P trước giảm 400.000đ, giảm Lan 40.000đ, còn 360.000đ; Q trước giảm 300.000đ, giảm 30.000đ, còn 270.000đ; R còn 300.000đ. Nền 930.000đ đủ ngưỡng. Mã 93.000đ chiếm 10% nền, nên P nhận 36.000đ, Q 27.000đ, R 30.000đ. P sau mã 324.000đ, mỗi P 162.000đ; Q 243.000đ; R 270.000đ, mỗi R 135.000đ. Tổng hàng 837.000đ. H1 khách trả phí W1/W2/W3 là 0/25.000/30.000đ, tổng 55.000đ. Theo nhà bán: Lan hàng 567.000 + phí 25.000 = 592.000đ; Minh 270.000 + 30.000 = 300.000đ. Theo phần giao: W1 162.000đ; W2 162.000 + 243.000 + 25.000 = 430.000đ; W3 270.000 + 30.000 = 300.000đ. Hai cách đều 892.000đ và năm đơn vị; P-1/P-2 không bị nhân lượng khi chia kho.
2. H2 phí Lan 40.000 − 30.000 = 10.000đ; phí Minh 30.000đ. Tổng H2 837.000 + 40.000 = 877.000đ, thấp hơn H1 15.000đ nhưng hàng Lan muộn hơn một ngày. Phải cho khách thấy cả hai thay đổi và chọn đúng bản trước cam kết. Tab mới chưa xác nhận không tạo đơn; tab cũ cũng không được âm thầm ghi đè H2 hoặc chấp nhận H1 theo mã nhóm đã lỗi thời. Trả bản lựa chọn hiện tại/xung đột theo chính sách, rồi lấy sự đồng ý đúng tập hàng, phương án và báo giá; không coi hai tab là hai lần mua mặc định.
3. Nhánh đã chốt H1 thu 892.000đ. Duyệt R-P2: quyền 162.000đ, đang chờ 162.000đ, đã hoàn 0đ; ròng thực tế còn 892.000đ dù nghĩa vụ hàng/phí còn 730.000đ. Gửi lại không cấp thêm. Khi hoàn thành công hai lần cùng khoản, chỉ ghi đã hoàn 162.000đ, đang chờ 0đ, ròng 730.000đ. Duyệt R-R1 mới: quyền tăng 135.000đ; đang chờ 135.000đ, đã hoàn trước 162.000đ; ròng thực tế vẫn 730.000đ đến khi tiền hoàn R-R1 thành công. Cuối cùng tổng hoàn 297.000đ, ròng 595.000đ = P-1 162.000 + Q-1 243.000 + R-2 135.000 + phí 55.000đ. Khoản R-R1 truy Minh, không chuyển về Lan chỉ vì giao chung hoặc nhãn nhóm đổi.
4. Bộ GWT hợp lệ có thể là: (a) cùng C-94/bản tiền H1, khi đổi trục nhà bán sang kho, thì năm đơn vị/tổng 892.000đ không đổi và không phát sinh giữ; (b) chưa đồng ý H2, khi H2 rẻ hơn nhưng muộn hơn, thì chờ quyết định, chưa tạo cam kết; (c) chỉ chấp nhận toàn bộ, P-2 ở W2 đã thuộc giao dịch khác, khi I-94 xin giữ H1, thì không tự đặt Minh riêng, giải quyết giữ tạm và cho chọn sửa; (d) đã thu/giao H1, khi R-P2 gửi lại hoặc tách G-W2 thành kiện khác, thì chỉ hoàn P-2 162.000đ một lần theo Lan. Bản chốt cần nối C-94/phiên bản/tập chọn/báo giá/H1/I-94 với dòng P/Q/R, năm đơn vị và nhà bán, phần nguồn W1/W2/W3, phân bổ tiền/phí/hỗ trợ, cam kết, kiện và từng hồ sơ/khoản hoàn. Không dùng số thứ tự nhóm hiện tại làm khóa hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một dòng có thể xuất hiện trong hai nhóm giao mà không có hai lần mua, và kiểm tra nào phát hiện cộng lượng trùng?
2. Khi nào thay kho chỉ là thay vận hành, khi nào cần hỏi lại khách dù tổng tiền không đổi?
3. Vì sao bỏ chọn hàng của Bình có thể làm tiền hàng An tăng, nhưng đổi từ nhìn nhà bán sang nhìn kho thì không?
4. Phí giao chưa tính được có thể trình bày là 0đ không, và cần giữ lại thông tin gì của phần chưa có phương án?
5. Một mã I-88 đã có kết quả nhưng nhóm hiện tại khác nhóm lúc khách đặt; nên dựng lại cam kết hay trả kết quả cũ, và vì sao?
6. Nhận trả A-2, duyệt hoàn A-2 và xác nhận tiền hoàn thành công khác nhau thế nào; chúng tác động ra sao đến tồn bán được và hạn mức hoàn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Dòng L1 có hai đơn vị khác nhau A-1/A-2 được chia qua hai nguồn, còn lựa chọn thương mại vẫn một dòng lượng hai. Kiểm tra hợp các tập phần lượng bằng tập chọn và giao từng cặp rỗng; tổng các phần phải bằng lượng/tiền dòng, không sao chép lượng hai vào mỗi kho.
2. Thay nguồn nội bộ giữ nguyên nhà bán, hàng, lượng, khoản trả và lời hứa được phép có thể chỉ là vận hành theo chính sách. Nếu đổi nguồn làm ngày nhận, dịch vụ, địa chỉ hoặc quyền đã chốt thay đổi, phải xử lý thay đổi và lấy chấp thuận cần thiết; tổng không đổi không chứng minh cam kết không đổi.
3. Bỏ Bình đổi tập mua xét ngưỡng của mã liên nhà bán; ca chính An còn nền 900.000đ nên mất mã. Đổi trục nhìn chỉ biểu diễn lại đúng tập đó, không tạo điều kiện thương mại mới; xét lại/ngắt quyền vì đổi bố cục là sai phạm vi.
4. Không. Chưa xác định khác với miễn phí. Vẫn cho thấy dòng/đơn vị, lượng, lựa chọn giao mong muốn và lý do chưa khả thi hoặc chưa báo được phí, cùng hành động sửa phù hợp; không giấu món hoặc cho chốt như tổng đã đầy đủ.
5. Trả đúng tập cam kết hoặc trạng thái xử lý của chính I-88 trước khi lập lại nhóm. Nhóm mới là dữ kiện hiện tại, không thay lịch sử ý định; dựng lại có thể dùng quyền, giữ hàng hoặc thu tiền hai lần. Cùng mã nhưng nội dung mới cần xử lý xung đột, không coi là gửi lại hợp lệ.
6. Nhận trả là bằng chứng hàng và kết quả kiểm nhận; duyệt hoàn xác lập quyền/nghĩa vụ và giữ hạn mức cho phần đang xử lý; xác nhận thành công mới làm tăng số đã hoàn thực tế. Không bước tiền nào tự đưa hàng chưa kiểm đạt vào tồn bán được. Khoản đang chờ vẫn chiếm hạn mức để hồ sơ lặp hoặc hồ sơ khác không cấp lại cho cùng đơn vị.

</details>

## Checklist nghiệm thu

- [ ] Xác định mục đích từng trục nhóm và phân biệt với cam kết bán, khoản thu, kiện thực tế.
- [ ] Liệt kê toàn bộ đơn vị đang chọn; kiểm tra hợp phần lượng đúng bằng tập chọn và không trùng giữa các nhóm cùng trục.
- [ ] Giữ nhà bán, cấu hình, định danh dòng/đơn vị ổn định khi chỉ đổi cách nhìn hoặc mã nhóm.
- [ ] Tính tổng theo nhà bán và theo phương án giao ra cùng một số, không cộng hai cách nhìn vào nhau.
- [ ] Tách tập xét ngưỡng và tập nhận mã; phân bổ đúng một khoản liên nhà bán xuống dòng/đơn vị.
- [ ] Kiểm tra phí gốc, trần hỗ trợ và lượt theo đúng phạm vi; tách kho/kiện không nhân giảm hoặc tự thêm phí.
- [ ] Đối chiếu thay P1/P2 trên cả tiền, tập hàng, nguồn khả thi và lời hứa; khách đồng ý đúng phiên bản.
- [ ] Thử bỏ nhóm và thao tác từ tab cũ; không xóa dòng chưa xác nhận, chọn lại hàng hoặc giữ ngưỡng sai.
- [ ] Thử tranh nguồn dùng chung cuối theo mô hình toàn bộ; kết quả giữ tạm và phần chưa mua luôn giải thích được.
- [ ] Gửi lại ý định đúng nội dung và cùng mã đổi nội dung; không nhân cam kết/giữ/quyền/thu, có nhánh xung đột rõ.
- [ ] Thử hoàn nối tiếp A-2 rồi C-1, khoản đang chờ và kết quả thành công lặp; đúng đơn vị/nhà bán và hạn mức còn lại.
- [ ] Thử hết giữ rồi thu muộn không tiếp tục; chỉ một nghĩa vụ hoàn toàn bộ, không cộng với ca đã giao hoặc giành lại hàng.

## Ghi nhớ

Nhóm giỏ có ích khi giúp khách nhìn đúng bên bán, phần hàng và phương án giao để ra quyết định. Điều quyết định tính đúng không phải số hộp trên màn hình, mà là mỗi đơn vị, mỗi khoản tiền và mỗi quyền lợi vẫn truy về cùng một cam kết khi đổi cách nhìn, tranh hàng cuối, gửi lại hoặc trả một phần.

## Tài liệu tham khảo

Các nguồn sau là mô hình tham chiếu của nền tảng, không thay chính sách giả định về An/Bình, trần hỗ trợ hoặc hoàn tiền của bài. Khi áp dụng sản phẩm thật, đối chiếu phiên bản và cấu hình đang dùng, không coi cách tính của một nền tảng là quy tắc chung cho mọi giỏ.

1. [Shopify Storefront API 2026-04 — CartDeliveryGroup](https://shopify.dev/docs/api/storefront/2026-04/objects/CartDeliveryGroup). Tra cứu quan hệ giữa nhóm giao, dòng giỏ, đích nhận và lựa chọn giao; dùng để đối chiếu vì sao nhóm dẫn xuất không thay định danh dòng thương mại.
2. [Shopify Help Center — Calculating shipping rates from different shipping profiles](https://help.shopify.com/en/manual/fulfillment/setup/shipping-profiles/combined-shipping-rates). Tra cứu cách phí kết hợp theo profile và nhóm địa điểm, bao gồm trường hợp phí cố định chỉ áp một lần; dùng để đặt câu hỏi đúng về căn cứ tính phí thay vì mặc định đếm kiện.
3. [commercetools — Shipping and Delivery APIs overview](https://docs.commercetools.com/api/shipping-delivery-apis-overview). Tra cứu quan hệ Cart/Order, thông tin giao, Delivery/Parcel và định danh; dùng để tách phương án trên giỏ khỏi thực hiện giao thực tế và theo dõi phần lượng qua nhiều nhóm.
