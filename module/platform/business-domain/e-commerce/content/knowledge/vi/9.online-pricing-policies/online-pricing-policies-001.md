# Phân biệt giá niêm yết, giá bán, giá tham chiếu và giá phải trả

> **Trọng tâm:** Phân biệt vai trò của giá niêm yết, giá bán, giá tham chiếu và giá phải trả trên đúng lựa chọn bán và giao dịch. **Nguyên tắc cốt lõi:** Con số dùng để so sánh không tự trở thành số phải thu; tiền của từng phần đơn phải truy được từ giá áp dụng, ưu đãi phân bổ và cam kết gốc.

## Mục tiêu học tập

Sau bài học, người học cần làm được những việc sau:

- Gọi đúng giá niêm yết, giá bán, giá tham chiếu và giá phải trả, không dùng một trường `price` để thay cho cả bốn ý nghĩa.
- Chỉ ra giá thuộc sản phẩm, biến thể, đề xuất bán của nhà bán, dòng hàng hay toàn bộ giỏ; nêu được số lượng, đơn vị tiền và ngữ cảnh áp dụng.
- Giải thích một tổng thanh toán bằng các thành phần truy được về nguồn, không trừ trùng ưu đãi hoặc cộng trùng chi phí.
- Phân biệt giá khách vừa nhìn thấy với giá đã được hệ thống cam kết; xác định cách xử lý khi dữ kiện thay đổi trước và sau điểm chấp nhận đơn.
- Tính phân bổ ưu đãi và khoản hoàn cho một phần đơn theo giao dịch gốc; viết được tiêu chí kiểm chứng cho tranh tồn và yêu cầu gửi lại.

## 1. Bối cảnh và đầu ra phân tích

Một thẻ sản phẩm có thể hiển thị ba con số, còn trang thanh toán xuất hiện thêm một tổng khác. Nếu tất cả cùng được gọi là “giá”, đội phát triển có thể lấy nhầm giá gạch ngang để thu tiền, áp mã giảm hai lần hoặc hoàn theo giá mới thay vì số khách đã trả. Người phân tích nghiệp vụ cần đặt tên, xác định phạm vi và nối được từng con số từ một biến thể đến từng dòng giỏ, đơn hàng và khoản hoàn.

Bài học tập trung vào ý nghĩa và hợp đồng nghiệp vụ của bốn loại giá trong thương mại điện tử. Các số liệu, mốc thời gian và chính sách bên dưới là giả định của cửa hàng dùng để học; chúng không phải quy định pháp luật hoặc mặc định của một nền tảng cụ thể. Thuế, vận chuyển và thanh toán chỉ được xét ở nơi chúng thay đổi tổng tiền, cam kết đơn hoặc quyền lợi khách hàng.

Đầu ra không chỉ là bản vẽ giao diện. Một đặc tả đủ dùng cần có từ điển giá, bảng điều kiện áp dụng, phép đối chiếu tiền, điểm cam kết và bộ tình huống biên. Các thành phần này phải cho cùng kết quả khi dùng cùng đầu vào.

## 2. Bốn loại giá trả lời bốn câu hỏi khác nhau

### 2.1. Giá niêm yết: mức giá công bố của đúng đối tượng bán

Trong bài này, **giá niêm yết** là mức giá được cửa hàng công bố cho một đơn vị của biến thể hoặc đề xuất bán trong một phạm vi xác định, trước các điều chỉnh thương mại đang xét. Phạm vi phải gồm nhà bán, kênh, thị trường, tiền tệ, đơn vị bán và khoảng hiệu lực nếu có.

Không mặc định giá niêm yết luôn là giá nhà sản xuất đề xuất, giá đã từng bán hoặc giá sẽ thu ở thanh toán. Nếu cửa hàng dùng một thuật ngữ khác, chẳng hạn “giá chuẩn” hay “giá công bố”, BA cần ghi nghĩa nghiệp vụ của thuật ngữ đó thay vì suy diễn từ tên trường.

Ví dụ: biến thể áo đỏ cỡ M của nhà bán S1 có giá niêm yết 350.000đ/chiếc trên kênh trực tuyến. Biến thể cỡ L của S1 hoặc cùng cỡ M do S2 bán có thể có mức khác. Lấy một con số chung ở sản phẩm cha rồi gắn lên mọi lựa chọn bán là một giả định phải kiểm chứng, không phải quy tắc hiển nhiên.

### 2.2. Giá bán: mức dùng để tính tiền hàng trước các điều chỉnh ở bước sau

**Giá bán** trong hợp đồng của bài là đơn giá hàng hóa thực sự áp dụng cho đề xuất bán, trong ngữ cảnh đã xác định, sau các điều chỉnh ở cấp đơn giá nhưng trước ưu đãi cấp giỏ và những thành phần thanh toán tách riêng. Nếu một ưu đãi đã được gộp vào giá bán, không được trừ nó lần nữa ở giỏ.

Giá bán có thể bằng giá niêm yết. Nó cũng có thể thấp hơn do một chương trình giảm trực tiếp, hoặc khác giữa nhóm khách, kênh và bậc số lượng theo chính sách. Không phải cứ thấp hơn là “khuyến mãi”: có thể đó là giá hợp đồng cho một nhóm khách, giá theo gói hoặc giá bán thường xuyên của kênh đó.

Ví dụ: áo đỏ M có giá niêm yết 350.000đ nhưng giá bán đang áp dụng là 300.000đ/chiếc. Giỏ mua hai chiếc có tiền hàng dòng bằng 600.000đ trước mã giảm cấp giỏ. Chênh lệch 50.000đ/chiếc đã nằm trong đơn giá 300.000đ; hệ thống không trừ thêm 100.000đ cho dòng hai chiếc vì cùng chương trình ấy.

### 2.3. Giá tham chiếu: căn cứ so sánh, không phải lệnh thu tiền

**Giá tham chiếu** là mức được chọn làm cơ sở giải thích một phép so sánh. Nó có thể trùng giá niêm yết, nhưng hai khái niệm không đồng nghĩa. Giá tham chiếu còn có thể là một mức lịch sử, mức đề xuất của nhà sản xuất hoặc căn cứ khác mà cửa hàng có bằng chứng và quyền sử dụng trong ngữ cảnh đó.

Hồ sơ tham chiếu cần trả lời: đang so với loại giá nào, của ai, cho đúng biến thể và đơn vị nào, ở thị trường nào, theo dữ liệu nào và còn được phép công bố hay không. Chỉ có số `350000` mà không có ý nghĩa và căn cứ thì chưa đủ để gạch ngang hoặc viết “tiết kiệm 50.000đ”.

Cửa hàng trong bài chỉ hiển thị so sánh khi căn cứ đã được xác nhận phù hợp theo chính sách công bố của mình. Bài không tự đặt một khoảng lịch sử hoặc tiêu chuẩn pháp lý chung cho mọi thị trường. Khi căn cứ thiếu hoặc không tương thích, không hiển thị thông điệp so sánh; giá bán vẫn có thể tồn tại độc lập nếu dữ liệu bán hợp lệ.

Không suy ngược rằng một mức tham chiếu cao luôn là giá khách từng trả, hoặc rằng không có tham chiếu thì không được bán. Căn cứ của thông điệp tiết kiệm khác với căn cứ của nghĩa vụ trả tiền.

### 2.4. Giá phải trả: tổng nghĩa vụ trong một giao dịch cụ thể

**Giá phải trả** trả lời khách phải thanh toán bao nhiêu cho lựa chọn mua hiện tại. Ở cấp dòng, đó có thể là tiền hàng của dòng sau các ưu đãi phân bổ. Ở cấp đơn, đó là tổng tiền của các dòng cộng hoặc trừ những thành phần khác được định nghĩa trong hợp đồng giá.

Phải ghi rõ đang nói **tiền hàng phải trả** hay **tổng thanh toán**. Một dòng thực trả 270.000đ không tự nói rằng phí giao cho dòng đó bằng không. Tương tự, tổng hàng 900.000đ không được gắn nhãn “tổng phải trả” nếu còn 30.000đ vận chuyển chưa cộng.

Giá phải trả thường phụ thuộc nhiều dữ kiện hơn giá bán: số lượng, tổ hợp dòng, quyền dùng mã, địa chỉ, phương thức giao, thuế theo chính sách và các chi phí được công bố. Một con số ở trang chi tiết có thể chỉ là ước tính theo dữ kiện đang biết.

| Khái niệm | Câu hỏi chính | Phạm vi điển hình | Có tự tạo nghĩa vụ thu tiền không? |
|---|---|---|---|
| Giá niêm yết | Cửa hàng công bố mức nào cho đối tượng bán này? | Đơn vị biến thể hoặc đề xuất bán | Không; còn phải xác định mức áp dụng và giao dịch |
| Giá bán | Đơn giá hàng hóa nào áp dụng trong ngữ cảnh đang xét? | Đơn vị biến thể, nhà bán, nhóm khách, bậc số lượng | Chưa; cần số lượng, điều chỉnh tiếp theo và chấp nhận đơn |
| Giá tham chiếu | Đang dùng mức nào để so sánh và dựa vào đâu? | Cùng đối tượng và cơ sở so sánh đã kiểm chứng | Không; chỉ là căn cứ thông điệp so sánh |
| Giá phải trả | Giao dịch hoặc dòng này tạo nghĩa vụ bao nhiêu? | Dòng giỏ, đơn hoặc tổng thanh toán | Có thể là ước tính hoặc cam kết; phải nêu trạng thái |

**Điểm chốt:** không chọn loại giá bằng độ lớn của con số. Hai loại có thể bằng nhau, và một loại có thể vắng mặt. Ý nghĩa do vai trò nghiệp vụ và ngữ cảnh quyết định.

## 3. Đặt đúng cấp và cơ sở so sánh

### 3.1. Sản phẩm không phải lúc nào cũng là đơn vị bán

Một sản phẩm cha có ba dung lượng, nhiều màu và nhiều nhà bán có thể chứa nhiều mức giá. Trước khi hiển thị “từ 300.000đ”, cần xác định tập lựa chọn được dùng để lấy mức thấp nhất và quyền mua tương ứng. Nếu giá thấp nhất thuộc biến thể hết quyền bán hoặc một thị trường khác, thông điệp dễ dẫn khách đến một lựa chọn không mua được.

Khi khách chọn áo đỏ M, giá, hình, tồn và hành động thêm giỏ phải cùng chỉ đến lựa chọn đó. Không lấy giá tham chiếu của áo đen L để tính mức giảm cho áo đỏ M. Nếu hai nhà bán có tiền tệ, quy cách hoặc chi phí khác nhau, không coi những con số chưa chuẩn hóa là có thể so sánh trực tiếp.

### 3.2. Đơn vị bán khác đơn vị chuẩn hóa

Một gói 500g bán 80.000đ có đơn giá chuẩn hóa 160.000đ/kg. Khách mua một gói vẫn trả tiền hàng 80.000đ, không phải 160.000đ. Đơn giá chuẩn hóa giúp so sánh nhưng không thay đơn giá thu tiền.

Khi so sánh giá niêm yết, giá bán và tham chiếu, ba số cần cùng cơ sở: một gói với một gói, không phải một gói với một kg. Nếu giao diện hiển thị cả hai, nhãn và đơn vị phải khác nhau rõ ràng. Bậc giá theo lượng cũng cần chỉ lượng tính theo gói, chiếc, trọng lượng hay tiền hàng.

### 3.3. Thuế, phí và tiền tệ phải thống nhất

Bài không áp đặt mô hình thuế cho mọi cửa hàng. Hợp đồng giá phải nêu số hiển thị đã gồm thuế hay chưa, thành phần nào được tính sau và khi nào có đủ dữ kiện. Nếu giá bán đã gồm một thành phần, tổng cuối không cộng lại thành phần đó.

Không cộng trực tiếp các số thuộc hai tiền tệ. Nếu quy trình có đổi tiền, cần tách giá hiển thị quy đổi, tỷ giá dùng cho xác nhận và đơn vị thanh toán thực tế. Người học không cần thiết kế hệ thống ngoại hối trong bài này; điều bắt buộc là không làm phép cộng hoặc so sánh trên những cơ sở khác nhau rồi gọi kết quả là tổng đã chốt.

| Chiều ngữ cảnh | Ví dụ khác biệt có thể làm đổi kết quả | Quyết định cần ghi trong đặc tả |
|---|---|---|
| Biến thể, nhà bán | Cùng tên nhưng khác cấu hình hoặc đề xuất bán | ID dùng để lấy giá và thêm dòng |
| Đơn vị và số lượng | Chiếc so với hộp 6 chiếc; bậc từ 3 hộp | Đơn vị tính giá và điều kiện đạt bậc |
| Người mua, kênh | Giá thành viên chỉ cho người đã xác thực | Điều kiện áp dụng và thời điểm kiểm lại |
| Tiền tệ, thuế | Số đã gồm thuế khác số chưa gồm | Nhãn, phép tính và cơ sở làm tròn |
| Thời điểm, hiệu lực | Chương trình kết thúc giữa hai lần xem | Mốc xét và thời hạn giữ giá nếu có |
| Giao nhận | Địa chỉ mới làm đổi phí hoặc quyền dùng hỗ trợ | Khi nào tổng là ước tính, khi nào đủ xác nhận |

## 4. Xây từ điển giá có thể bàn giao

Không cần quy định một schema kỹ thuật duy nhất, nhưng BA phải xác định dữ kiện để đội phát triển không phải đoán. Có thể bàn giao bảng sau cho từng nguồn giá và thành phần tiền:

| Nhóm dữ kiện | Nội dung tối thiểu | Vì sao cần |
|---|---|---|
| Đối tượng | Sản phẩm, biến thể, đề xuất bán, nhà bán, đơn vị | Ngăn lấy giá của lựa chọn khác |
| Phạm vi | Kênh, thị trường, tiền tệ, nhóm khách, số lượng | Giải thích ai thực sự được áp dụng |
| Loại giá | Niêm yết, bán hoặc tham chiếu; tên nghiệp vụ rõ | Không dùng nhầm vai trò của cùng con số |
| Hiệu lực | Bắt đầu, kết thúc, múi giờ, dấu bằng ở biên | Tránh hai nơi quyết định khác nhau tại mốc chuyển |
| Cấu thành | Điều chỉnh đã nằm trong đơn giá, phần tính sau | Ngăn ưu đãi hoặc thuế/phí bị tính hai lần |
| Tham chiếu | Loại căn cứ, phạm vi, nguồn, trạng thái được công bố | Kiểm chứng lời giải thích tiết kiệm |
| Trạng thái tính | Ước tính, đã đánh giá đủ, đã được khách xác nhận, đã cam kết | Không biến ảnh chụp màn hình thành cam kết tiền |
| Dấu vết giao dịch | Phiên bản giá/chính sách, phân bổ dòng, tổng đã chốt | Đối soát thu tiền và hoàn một phần |

Có thể có nhiều ứng viên giá bán, nhưng kết quả phải giải thích được ứng viên nào thắng. Ví dụ: nếu giá thành viên 290.000đ và giá chiến dịch 300.000đ cùng khả dụng, cửa hàng cần chốt chọn mức nào và hai quyền có được cộng dồn không. Không mặc định “luôn lấy thấp nhất”, cũng không mặc định hai chương trình phải cộng dồn.

Khi không xác định được giá bán có thẩm quyền, kết quả là chưa đủ dữ kiện để tạo nghĩa vụ mới. Không dùng giá niêm yết, giá tham chiếu hoặc số mặc định bằng không để lấp chỗ trống. Một giá bán bằng không hợp lệ phải có chính sách rõ; nó khác dữ liệu thiếu bị đọc thành số không.

## 5. Từ đơn giá đến tổng phải trả

### 5.1. Công thức phải có thứ tự và định nghĩa

Trong mô hình đơn giản dùng cho các ví dụ chính của bài, tiền tệ là VND, giá bán đã gồm các thành phần thuế áp dụng cho tiền hàng và không có thuế tính thêm. Không có phụ phí khác ngoài phí giao đã nêu. Mã giảm cấp giỏ được trừ sau tiền hàng theo giá bán; mọi phép tính dùng số nguyên đồng.

Với các giả định đó:

```text
Tiền hàng trước mã giỏ = tổng của (số lượng dòng × giá bán áp dụng)
Tiền hàng sau mã giỏ   = tiền hàng trước mã giỏ − giảm giá cấp giỏ hợp lệ
Tổng phải trả         = tiền hàng sau mã giỏ + phí giao sau hỗ trợ hợp lệ
```

Đây là công thức cho chính sách mẫu, không phải thứ tự bắt buộc của mọi nền tảng. Nếu cửa hàng có ưu đãi cấp dòng, thuế tính riêng, phụ phí, tiền đặt cọc hoặc trợ giá nhiều nguồn, cần mở rộng từ điển và thứ tự tính tương ứng. Điều không được đổi là khả năng đối chiếu từng thành phần và không tính trùng.

### 5.2. Giảm trực tiếp đã nằm trong giá bán

Một A có niêm yết 350.000đ, giá bán 300.000đ. Với hai A, tiền hàng trước mã giỏ là 600.000đ. Nếu mã giỏ được phân bổ giảm thêm 60.000đ cho dòng đó, tiền hàng phải trả của dòng là 540.000đ.

Phép tính sai thường gặp là `2 × 300.000 − 2 × 50.000 − 60.000 = 440.000đ`. Nó trừ hai lần chênh lệch từ niêm yết xuống giá bán. Phải lưu rõ 50.000đ/chiếc là giải thích của giá bán, không phải khoản giảm còn chờ áp dụng.

### 5.3. Một mã tồn tại không có nghĩa giỏ được dùng

Quyền dùng mã có thể phụ thuộc người mua, phạm vi dòng, ngưỡng tiền, số lượng còn lại, thời gian hoặc việc kết hợp với quyền khác. Nếu giá ở kết quả tìm kiếm giả định mã 100.000đ nhưng giỏ hiện tại chưa đạt ngưỡng, không gọi mức sau mã ấy là giá chắc chắn phải trả.

Cửa hàng cần phân biệt ba thông điệp: giá bán hiện hành; giá có điều kiện kèm điều kiện công khai; tổng của giỏ đã đủ dữ kiện. Khi khách bỏ một dòng trước xác nhận, phải xét lại ngưỡng theo đúng cơ sở tiền được chính sách quy định. Không suy rằng bỏ món nào cũng chỉ giảm tổng bằng giá thực trả lịch sử của món đó, vì giỏ chưa thành giao dịch có thể mất quyền ưu đãi.

### 5.4. Phương tiện thanh toán không tự là giảm giá

Nếu tổng phải trả là 930.000đ và khách dùng 30.000đ số dư ví cùng 900.000đ từ thẻ, nghĩa vụ vẫn là 930.000đ; 900.000đ là phần còn cần thu từ thẻ. Không hiển thị giao dịch chỉ có giá 900.000đ rồi quên giá trị ví đã sử dụng.

Ngược lại, nếu một chương trình tặng giảm giá 30.000đ do cửa hàng tài trợ và được áp vào giá, khoản đó có thể giảm nghĩa vụ theo chính sách. Hai cách đều làm số tiền rút từ thẻ ít đi nhưng có bản chất khác. Khi đổi trả, việc phục hồi giá trị đã dùng và hoàn về nguồn nào phải tuân chính sách của đúng loại quyền, không được suy từ một nhãn chung “ví/điểm”.

## 6. Tính và giải thích mức tiết kiệm đúng căn cứ

Giả sử căn cứ tham chiếu 350.000đ/chiếc được cửa hàng xác nhận phù hợp cho A đang bán 300.000đ/chiếc. Chênh lệch trực tiếp là 50.000đ/chiếc. Tỷ lệ trên căn cứ ấy là `50.000 / 350.000 × 100`, xấp xỉ 14,2857%. Nếu giao diện làm tròn thành 14,3%, cần ghi quy tắc làm tròn nhãn; số hiển thị xấp xỉ không thay phép tính tiền hàng.

Không tính tỷ lệ bằng cách chia 50.000 cho giá bán 300.000 rồi công bố như tỷ lệ giảm trên giá tham chiếu. Không cộng tỷ lệ giảm trực tiếp với tỷ lệ mã giỏ nếu chúng có cơ sở hoặc thứ tự khác nhau. Muốn công bố tiết kiệm toàn giỏ phải so hai tổng tương thích và giải thích những quyền đã được áp thực tế.

Với giỏ hai A và một B trong ví dụ chính:

- Tổng theo giá niêm yết đồng thời được dùng làm tham chiếu hợp lệ của ca là `2 × 350.000 + 450.000 = 1.150.000đ`.
- Tổng theo giá bán là `2 × 300.000 + 400.000 = 1.000.000đ`.
- Sau mã giỏ 100.000đ, tiền hàng thực trả là 900.000đ.
- Tiết kiệm tiền hàng so với căn cứ đã nêu là 250.000đ, gồm 150.000đ chênh lệch đã nằm trong giá bán và 100.000đ mã giỏ; không phải 400.000đ.

Phí giao 30.000đ không nằm trong mức tham chiếu tiền hàng 1.150.000đ. Nếu so tổng hàng với tổng hàng cộng giao mà không ghi rõ cơ sở, thông điệp dễ sai. Khi mã giỏ chưa được xác nhận quyền hoặc phần tham chiếu của B chưa đủ căn cứ, không giữ nguyên thông điệp tiết kiệm toàn giỏ như thể đủ dữ kiện.

Một phép so sánh hợp lệ về mặt phép tính vẫn cần đúng điều kiện công bố của cửa hàng và thị trường. BA phải chỉ ra ai xác nhận căn cứ, khi nào cần làm mới và cách xử lý khi căn cứ không còn hợp lệ; không tự tạo một mức cao hơn chỉ để có nhãn giảm sâu.

## 7. Điểm chấp nhận giá và thay đổi trong hành trình mua

### 7.1. Phân biệt ước tính, xác nhận của khách và cam kết của hệ thống

Khách xem sản phẩm chưa làm phát sinh giữ tồn. Khách nhấn nút đặt hàng cũng chưa đủ để nói đơn đã được chấp nhận nếu hệ thống còn kiểm tra có thẩm quyền. Cần mô tả rõ điểm quyết định nơi giá, quyền ưu đãi, lượng hàng và tổng tiền được chấp nhận nhất quán.

Chính sách mẫu của bài: hệ thống tạo đơn chờ thanh toán khi đã kiểm tra các điều kiện và giữ đủ hàng, lưu tổng đã được khách xác nhận và thời hạn thanh toán 10 phút. Trong thời hạn đó, đơn được thanh toán theo tổng đã cam kết; chương trình cho người mua mới thay đổi không tự sửa tổng của đơn này. Đây là quyền có hạn của đơn đã được chấp nhận, không phải quyền của mọi giỏ đã mở trước đó.

### 7.2. Trước chấp nhận: thay đổi tổng phải được trình bày lại

Nếu giá A đổi từ 300.000đ lên 320.000đ trước điểm chấp nhận, hệ thống đánh giá lại theo chính sách. Khi tổng khác số khách vừa xác nhận, không âm thầm thu mức mới. Cần trả kết quả yêu cầu xác nhận lại, chỉ rõ dòng hoặc quyền thay đổi, tổng mới và những bước khách còn phải làm.

Không chỉ kiểm tra tổng. Một dòng tăng, dòng khác giảm khiến tổng bằng nhau vẫn có thể thay đổi quyền lợi khi hoàn một phần. Nếu cấu thành mà khách cần xác nhận thay đổi, chính sách phải quyết định cách lấy lại xác nhận chứ không bỏ qua vì tổng cộng trùng nhau.

### 7.3. Sau chấp nhận: thay giá công bố không ghi đè giao dịch gốc

Giá mới trên danh mục áp dụng theo phạm vi của quyết định giá mới. Nó không tự điều chỉnh tiền của đơn đã cam kết hoặc đã trả. Nếu cửa hàng có chính sách bảo vệ giá hoặc điều chỉnh sau mua, đó là một quyền riêng, có điều kiện và dấu vết riêng; không thể hiện bằng việc ghi đè giá gốc.

Khi hết hạn giữ mà chưa có thanh toán hợp lệ, đơn theo chính sách mẫu không tiếp tục giữ quyền mua. Khách muốn đặt lại phải qua giá và tồn hiện tại. Nếu một kết quả thu tiền đến sau khi đơn đã hết quyền, cần ghi nhận tiền thực tế, đối soát và xử lý nghĩa vụ hoàn theo luồng ngoại lệ; không tự phục hồi đơn hoặc chiếm lại hàng đã bán cho người khác.

```mermaid
flowchart TD
    A["Xác định biến thể, nhà bán và ngữ cảnh"] --> B["Lấy giá bán và căn cứ tham chiếu độc lập"]
    B --> C["Tính dòng, quyền ưu đãi và phí theo dữ kiện đủ"]
    C --> D["Hiển thị cấu thành và tổng để khách xác nhận"]
    D --> E["Kiểm tra có thẩm quyền tại điểm nhận đơn"]
    E --> F{"Giá, quyền và lượng còn khớp?"}
    F -- "Không" --> G["Báo thay đổi; không tự thu tổng mới"]
    G --> D
    F -- "Có" --> H["Chấp nhận nhất quán; giữ tồn và lưu phân bổ"]
    H --> I["Thu đúng tổng cam kết trong quyền còn hiệu lực"]
    I --> J["Ghi nhận kết quả tiền; không nhân đôi khi gửi lại"]
    J --> K["Hủy hoặc trả một phần theo chính sách của đơn"]
    K --> L["Tính nghĩa vụ hoàn từ dòng và phân bổ gốc"]
```

Sơ đồ nêu quan hệ nghiệp vụ, không buộc công nghệ triển khai. Điểm quan trọng ở H là không để hai tiến trình cùng chấp nhận một quyền tồn hoặc dùng các phiên bản giá, ưu đãi không tương thích rồi mới phát hiện sau khi đã thu tiền.

## 8. Sản phẩm mẫu: giỏ hai dòng, bốn loại giá và trả một phần

### 8.1. Dữ kiện và chính sách đầu vào

Cửa hàng Mộc bán bằng VND, một nhà bán, một địa chỉ giao đã đủ dữ kiện. Giá bán đã gồm thành phần thuế của tiền hàng; không có thuế tính thêm hoặc phí khác. Căn cứ tham chiếu của cả A và B đã được cửa hàng xác nhận phù hợp, cùng đơn vị với giá bán và trong ca này bằng giá niêm yết.

| Lựa chọn bán | Số lượng khách chọn | Giá niêm yết/đơn vị | Giá bán/đơn vị | Giá tham chiếu/đơn vị |
|---|---|---|---|---|
| A đỏ, cỡ M | 2 chiếc | 350.000đ | 300.000đ | 350.000đ |
| B đen, cỡ L | 1 chiếc | 450.000đ | 400.000đ | 450.000đ |

Mã G100 giảm 100.000đ tiền hàng khi tổng theo giá bán của các dòng đủ điều kiện từ 900.000đ trở lên. Cả hai dòng đều đủ điều kiện; khách đã có quyền dùng mã và lượt dùng còn được chấp nhận. Không có ưu đãi khác. Phân bổ mã theo tỷ trọng tiền hàng trước mã, không vượt tiền hàng của dòng. Phí giao là 30.000đ, không được hỗ trợ trong ca này.

Tại điểm chấp nhận, A còn đủ hai chiếc và B còn một chiếc cuối. Đơn chờ thanh toán giữ hàng 10 phút theo mục 7. Khách thanh toán bằng một khoản thu thành công đúng 930.000đ trong hạn, không có số dư ví. Sau giao, một chiếc A được chấp thuận trả; chính sách mẫu hoàn tiền hàng thực trả của lượng trả, bảo lưu ưu đãi phần khách giữ, không hoàn phí giao 30.000đ. Không có khoản hoàn trước đó và không thu phí xử lý trả.

### 8.2. Bảng tiền phải khớp từ giỏ đến đơn

| Thành phần | Dòng A: 2 chiếc | Dòng B: 1 chiếc | Toàn giỏ/đơn |
|---|---|---|---|
| Tiền theo niêm yết và tham chiếu của ca | 700.000đ | 450.000đ | 1.150.000đ |
| Tiền hàng theo giá bán | 600.000đ | 400.000đ | 1.000.000đ |
| Chênh lệch trực tiếp đã nằm trong giá bán | 100.000đ | 50.000đ | 150.000đ |
| Phân bổ mã G100 | 60.000đ | 40.000đ | 100.000đ |
| Tiền hàng sau mã | 540.000đ | 360.000đ | 900.000đ |
| Phí giao tách riêng | Không phân bổ trong ca | Không phân bổ trong ca | 30.000đ |
| Tổng phải trả đã chốt | Không gộp nhầm phí vào đơn giá | Không gộp nhầm phí vào đơn giá | 930.000đ |

Tỷ trọng A là 60%, B là 40%. Hai chiếc A giống nhau trong ca được phân bổ đều, mỗi chiếc giảm 30.000đ từ mã giỏ và có tiền hàng thực trả 270.000đ. B có thực trả 360.000đ. Tổng giảm từ mã phân bổ đúng 100.000đ, không thiếu hoặc thừa đồng nào.

Ở thanh toán, có thể hiển thị giá niêm yết và so sánh để giải thích, nhưng khoản cần thu phải được lấy từ tổng đã chốt 930.000đ. Không lấy 1.150.000đ làm số cần thu, không trừ thêm 150.000đ lần nữa và không bỏ phí giao.

### 8.3. Khách bỏ B trước khi đơn được nhận

Đây là nhánh độc lập với đơn đã thanh toán, không cộng dồn vào ca trả hàng bên dưới. Khi giỏ chỉ còn hai A, tiền hàng theo giá bán là 600.000đ, dưới ngưỡng 900.000đ; G100 không còn áp dụng. Giả định phí giao vẫn là 30.000đ, tổng mới là 630.000đ.

Không lấy `930.000 − 360.000 = 570.000đ` làm tổng của giỏ mới. 360.000đ là giá trị phân bổ của B trong một cấu hình có mã hợp lệ; khi cấu hình thay đổi trước cam kết, quyền mã phải được xét lại. Giao diện cần giải thích việc mất mã và lấy xác nhận cho 630.000đ trước tạo đơn mới.

### 8.4. Khách trả một A sau khi đã mua

Đây là diễn biến của đơn gốc đã thu 930.000đ, không phải giỏ bị bỏ B ở mục 8.3. Một A có tiền hàng thực trả 270.000đ. Theo chính sách bảo lưu ưu đãi cho phần giữ lại, nghĩa vụ hoàn tiền hàng là 270.000đ, không phải 300.000đ, 350.000đ hoặc một số tính lại từ giá hiện tại.

Sau khi bên thanh toán xác nhận khoản hoàn thành công:

| Phép đối chiếu | Giá trị |
|---|---|
| Đã thu cho đơn gốc | 930.000đ |
| Đã hoàn thành công cho một A | 270.000đ |
| Thu ròng còn lại | 660.000đ |
| Tiền hàng khách giữ: một A và một B | 270.000đ + 360.000đ = 630.000đ |
| Phí giao không hoàn theo giả định | 30.000đ |
| Đối chiếu phần giữ cộng phí | 630.000đ + 30.000đ = 660.000đ |

Khoản hoàn được theo dõi bằng lượng A trả, dòng gốc, phân bổ gốc và mã nghĩa vụ hoàn. Khi mới chấp thuận trả hoặc vừa gửi yêu cầu hoàn, không hiển thị “đã hoàn 270.000đ” nếu chưa có kết quả thực tế. Một thông báo thành công bị gửi hai lần không tạo thêm khoản hoàn thứ hai.

Nếu giá bán A sau đó giảm xuống 250.000đ hoặc giá tham chiếu bị thay, khoản hoàn của ca vẫn là 270.000đ vì quyền dựa vào giao dịch gốc và chính sách đã nêu. Không đánh giá lại G100 bằng phần hàng còn giữ rồi truy thu ưu đãi khi bài đã giả định bảo lưu.

### 8.5. Vì sao cần giữ các con số riêng?

Giá niêm yết và căn cứ tham chiếu giúp giải thích thông điệp; giá bán giúp tái tạo tiền hàng trước mã; phân bổ thực trả giúp xử lý một phần; tổng thanh toán giúp đối chiếu tiền thu. Gộp chúng thành một số duy nhất làm mất ít nhất một trong các khả năng đó.

Trong ca này, phí giao không được phân bổ vào dòng nên không tự chia 30.000đ theo tỷ trọng rồi hoàn một phần phí khi trả A. Nếu một cửa hàng chọn chính sách khác, phải đặc tả cách phân bổ và quyền hoàn riêng; không thể suy nó từ phân bổ mã giảm tiền hàng.

### 8.6. Gói quyết định đầu-cuối để bàn giao và kiểm thử

Dùng đúng dữ kiện mục 8.1–8.4. Ký hiệu R1 là yêu cầu đặt nguyên giỏ, O1 là đơn của yêu cầu thắng, P1 là khoản thu thực và RF1 là nghĩa vụ hoàn một A. Các mã chỉ để nối bằng chứng trong ca, không phải yêu cầu dùng một schema hoặc nhà cung cấp cụ thể. Bảng dưới cùng bảng tiền mục 8.2 là sản phẩm bàn giao: mỗi quy tắc nêu điểm quyết định, kết quả và điều cần đối chiếu.

| Quy tắc | Given — Đầu vào hoặc trạng thái | When — Sự kiện | Then — Kết quả và bằng chứng phải có |
|---|---|---|---|
| PR-01 — Giải thích giá | Đúng hai A và một B, căn cứ tham chiếu đã hợp lệ | Khách xem cấu thành giỏ trước cam kết | Hiện tiền hàng theo giá bán 1.000.000đ, G100 100.000đ, tiền hàng sau mã 900.000đ, giao 30.000đ và tổng 930.000đ. Tham chiếu hàng 1.150.000đ chỉ giải thích tiết kiệm hàng 250.000đ |
| PR-02 — Cam kết | Khách xác nhận đúng phiên bản giỏ 930.000đ; điều kiện và lượng tại điểm nhận vẫn hợp lệ | R1 thắng điểm chấp nhận | Tạo một O1 giữ hai A và một B trong 10 phút; lưu đơn giá bán, phân bổ G100 60.000đ/40.000đ, thực trả A 540.000đ/B 360.000đ, phí giao riêng và căn cứ giá đã dùng |
| PR-03 — Mất phản hồi | R1 đã tạo O1 nhưng khách chưa nhận phản hồi | R1 cùng nội dung được gửi lại | Trả đúng O1 và trạng thái hiện tại; không giữ thêm, không tạo đơn thứ hai, không kéo dài thời hạn. Cùng mã nhưng đổi nội dung phải bị phát hiện xung đột |
| PR-04 — Thu tiền | O1 còn quyền thanh toán theo tổng đã chốt | P1 thành công đúng 930.000đ trong hạn; cùng thông báo được gửi lại | Chỉ ghi một khoản thu thực 930.000đ. Giá hoặc tham chiếu danh mục thay sau cam kết không đổi nghĩa vụ O1; bản ghi tiền có tham chiếu đối chiếu được |
| PR-05 — Trả đúng phần | O1 giao đủ; một A được chấp thuận trả; chưa có hoàn trước đó | Lập RF1 cho lượng trả một A | Nghĩa vụ tiền hàng 270.000đ, phí giao không hoàn theo chính sách ca. Gắn RF1 với dòng/lượng gốc và phân bổ đã chốt; chưa có xác nhận tiền thì chỉ báo phải hoàn hoặc đang xử lý |
| PR-06 — Kết quả hoàn | RF1 đang chờ kết quả của bên thanh toán | Nhận xác nhận thành công 270.000đ, kể cả thông báo lặp | Lũy kế hoàn của ca là 270.000đ một lần, thu ròng 660.000đ. Tiền hàng giữ 630.000đ cộng giao 30.000đ đối chiếu đúng 660.000đ; không tính lại mã bằng danh mục hiện tại |

Ca chiếc B cuối có hai kết quả đầu vào khác nhau: R1 thắng PR-02 hoặc lần thử thua do không giữ được B. Lần thua không đi tiếp PR-04, không thu 930.000đ và không tự biến thành đơn chỉ có A. Nếu khách chọn phương án chỉ A, đó là cấu hình cần xét lại mã và xác nhận tổng 630.000đ ở mục 8.3, không phải chỉnh ngầm O1.

### 8.7. Vì sao chọn thiết kế này và xử lý ngoại lệ

- **Tách bốn vai trò thay vì đặt bốn nhãn cho cùng một trường:** Tham chiếu của A và B dùng để kiểm chứng thông điệp; giá bán dùng tính tiền hàng. Vì thế thiếu bằng chứng so sánh có thể làm mất nhãn tiết kiệm mà không tự làm đổi giá thu hợp lệ.
- **Giữ tổng hàng, phí và nguồn thanh toán riêng:** 900.000đ giải thích tiền hàng, 930.000đ giải thích nghĩa vụ cả đơn. Việc tách giúp kiểm được phí không hoàn và tránh coi một phương tiện thanh toán là ưu đãi giảm tiền.
- **Lưu phân bổ tại cam kết:** Phần mã 60.000đ/40.000đ và 30.000đ cho mỗi A làm căn cứ trả một chiếc. Nếu chỉ lưu tổng 930.000đ, hệ thống không thể suy đúng quyền hoàn khi giá mới đã khác hoặc khách giữ một phần đơn.
- **Tách ý định, nghĩa vụ và kết quả tiền:** R1 nối về một O1; RF1 nối về một phần lượng trả; tham chiếu P1 và kết quả hoàn chứng minh tiền thực. Nhờ đó phản hồi lặp không bị diễn giải thành lần mua hoặc lần hoàn mới.

**Ngoại lệ tiền đến sau mất quyền:** Nhánh độc lập này thay giả định P1 thành công trong hạn: O1 hết hạn chờ và lượng giữ được giải phóng, sau đó mới phát hiện một khoản thu thực 930.000đ. Theo chính sách mẫu, không phục hồi O1 hoặc chiếm lại B. Cần đối soát cùng tham chiếu khoản thu, ghi nghĩa vụ xử lý/hoàn toàn bộ 930.000đ của khoản thu cho đơn đã hết quyền; chưa có kết quả thì không báo đã hoàn. Đây không phải RF1 trả một A sau giao, nên không cộng 930.000đ với 270.000đ của nhánh mua thành công. Đặc tả phải nêu đầu mối tiếp nhận, trạng thái chờ xác minh và bằng chứng đóng nghĩa vụ, thay vì chỉ hiện một thông báo lỗi cho khách.

## 9. Biên tính toán, tranh tồn và yêu cầu gửi lại

### 9.1. Làm tròn phân bổ nhưng vẫn bảo toàn tổng

Một mã giỏ 10.000đ áp cho ba dòng có tiền hàng bằng nhau không thể chia thành ba khoản nguyên đồng hoàn toàn bằng nhau. Một chính sách mẫu có thể tính tỷ trọng, lấy phần nguyên rồi phân bổ đồng dư theo thứ tự ổn định của dòng. Khi đó ba khoản là 3.334đ, 3.333đ và 3.333đ nếu dòng đầu được nhận đồng dư.

BA cần ghi cách chọn dòng nhận phần dư, cấp làm tròn và cách phân bổ xuống từng đơn vị khi một dòng có nhiều chiếc. Không làm tròn mỗi màn hình theo cách riêng. Tổng phân bổ phải bằng khoản giảm thực tế; không dòng nào âm chỉ vì nhận phần dư vượt khả năng hấp thụ. Khi hoàn từng lượng, dùng số đã phân bổ và quy tắc lượng của giao dịch, không chia lại toàn giỏ mỗi lần trả.

Cũng cần kiểm thử mã lớn hơn tiền hàng được phép giảm, số lượng tăng qua bậc giá, một dòng bị loại khỏi phạm vi mã và dòng có giá bằng không theo chương trình hợp lệ. Chính sách phải chốt chặn, giới hạn khoản giảm hay cách xử lý khác; không cho tổng âm trôi sang bước thu tiền mà chưa có nghĩa nghiệp vụ rõ.

### 9.2. Giá đúng không bảo đảm còn hàng

Hai khách có thể cùng nhìn thấy B giá bán 400.000đ khi chỉ còn một chiếc. Việc mỗi giỏ tính tiền đúng không tạo ra hai quyền mua. Tại điểm chấp nhận, chỉ tối đa một khách được giữ chiếc đó; khách còn lại nhận kết quả không thể chấp nhận lượng yêu cầu.

Theo chính sách mẫu, nếu giỏ nhiều dòng có bất kỳ dòng nào không giữ đủ, lần đặt nguyên giỏ không được chấp nhận, không thu tiền và các giữ tạm phát sinh từ lần thử được giải phóng đúng một lần. Khách có thể chủ động chọn mua phần còn lại; khi đó hệ thống lập cấu hình mới, xét lại G100, tính tổng và lấy xác nhận. Không tự bỏ B rồi tạo đơn A giá 630.000đ thay khách chỉ vì ít tiền hơn.

### 9.3. Mã chống lặp gắn với cùng ý định và nội dung

Nếu yêu cầu R1 đã tạo đơn O1 và giữ đúng hai A, một B, gửi lại R1 cùng nội dung phải trả về O1 và trạng thái hiện tại thích hợp. Không nhân đôi đơn, giữ thêm B, thu thêm 930.000đ hoặc khởi động lại hạn giữ 10 phút. Tổng của O1 là tổng đã chấp nhận, không phải tổng mới tính bằng giá danh mục vừa thay.

Nếu khách dùng lại R1 nhưng đổi lượng A hoặc địa chỉ làm thay đổi giá, phải nhận diện xung đột nội dung. Chính sách có thể yêu cầu một lần xác nhận và mã yêu cầu mới; không âm thầm ghép nội dung mới vào đơn đã chấp nhận hoặc coi đó là lần gửi lại vô hại.

Chống lặp khoản thu và khoản hoàn cũng phải nối đến nghĩa vụ gốc. Khi kết quả bên ngoài chưa rõ, cần kiểm tra/đối soát mã tham chiếu và giới hạn nghĩa vụ còn mở; không tạo giao dịch mới chỉ vì khách hoặc nhân viên nhấn lại.

### 9.4. Khi giá hoặc căn cứ tham chiếu bị lỗi

Thiếu giá bán có thẩm quyền không được thay bằng giá tham chiếu để nhận đơn. Thiếu căn cứ tham chiếu không nhất thiết làm mất giá bán: có thể bỏ thông điệp so sánh trong khi vẫn bán theo mức hợp lệ. Hai loại lỗi có phạm vi tác động khác nhau.

Với đơn đã nhận, việc phát hiện lỗi dữ liệu cần luồng quyết định của cửa hàng cho cam kết cũ, giao tiếp và tiền đã thu. Bài không giả định cửa hàng luôn có quyền thu bổ sung hay luôn phải giao bằng mọi giá. Điều BA cần giữ là không âm thầm sửa giá gốc, không gọi một khoản dự kiến là đã thu và không dùng việc đổi nhãn tham chiếu để che khuất thay đổi quyền lợi.

## 10. Tiêu chí nghiệm thu có thể quan sát

1. **Đúng biến thể:** Cho A đỏ M có giá bán 300.000đ và A đen L giá bán 330.000đ. Khi chọn đỏ M, dòng giỏ và chi tiết dùng 300.000đ; không lấy giá hoặc tham chiếu từ đen L.
2. **Hai vai trò bằng nhau:** Cho giá niêm yết và giá bán đều 300.000đ. Khi hiển thị, không tự tạo nhãn giảm chỉ vì tồn tại hai trường; quyền công bố so sánh phải theo căn cứ thật.
3. **Không trừ giảm trực tiếp hai lần:** Cho hai A của mục 8 và mã phân bổ 60.000đ. Khi tính dòng, kết quả là 540.000đ, không phải 440.000đ.
4. **Tham chiếu thiếu:** Cho giá bán hợp lệ nhưng căn cứ tham chiếu chưa được xác nhận công bố. Khi xem, không có mức tiết kiệm dựa trên căn cứ ấy; số thu vẫn lấy từ giá bán và các điều kiện hợp lệ.
5. **Phân biệt tổng hàng và thanh toán:** Cho giỏ đủ G100 và phí giao 30.000đ. Khi xác nhận, tiền hàng là 900.000đ và tổng phải trả là 930.000đ, nhãn không đánh đồng hai số.
6. **Ngưỡng mã:** Cho mã giảm từ 900.000đ theo giá bán. Khi tổng tiền hàng đúng 900.000đ, mã đủ điều kiện về ngưỡng; ở 899.999đ thì không, với các điều kiện khác giữ nguyên và hợp lệ.
7. **Bỏ dòng trước chấp nhận:** Cho giỏ gốc mục 8, chưa được nhận. Khi khách bỏ B, mã không còn đủ ngưỡng và tổng mới là 630.000đ; không tạo đơn trước xác nhận mới.
8. **Cơ sở tiết kiệm:** Cho tham chiếu hợp lệ toàn giỏ 1.150.000đ và tiền hàng sau mã 900.000đ. Khi công bố tiết kiệm tiền hàng, số là 250.000đ, không cộng trùng phần giảm đã nằm trong đơn giá.
9. **Làm tròn bảo toàn tổng:** Cho mã 10.000đ chia ba dòng bằng nhau theo quy tắc mục 9.1. Khi tính lại cùng đầu vào, phân bổ ổn định 3.334đ, 3.333đ, 3.333đ và tổng đúng 10.000đ.
10. **Giá đổi trước nhận:** Cho khách vừa xác nhận tổng cũ và giá áp dụng thay trước điểm chấp nhận. Khi quyết định, hệ thống trả thay đổi cần xác nhận; không tự thu tổng mới dù đã đủ tồn.
11. **Quyền giá của đơn còn hạn:** Cho O1 đã được chấp nhận theo tổng 930.000đ và giữ hàng còn hiệu lực. Khi giá công bố đổi, tổng cần thu của O1 vẫn theo cam kết của chính sách mẫu, không bị ghi đè.
12. **Chiếc cuối:** Cho hai yêu cầu độc lập cùng tranh một B. Khi xử lý, tối đa một lượng B được chấp nhận; lần thua không bị thu tiền, không để giữ tạm của các dòng khác treo và không tự tạo giỏ thay thế.
13. **Gửi lại:** Cho R1 đã tạo O1. Khi gửi lại cùng mã và nội dung, trả O1, không thêm giữ hoặc khoản thu; hạn giữ không tự gia hạn. Cùng mã nhưng đổi nội dung được phát hiện xung đột.
14. **Hoàn một phần:** Cho đơn gốc đã thu 930.000đ, một A được chấp nhận trả và đã có kết quả hoàn thành công. Khi đối soát, hoàn tiền hàng là 270.000đ, thu ròng 660.000đ và phần giữ cộng phí cũng 660.000đ.
15. **Kết quả hoàn lặp:** Cho nghĩa vụ hoàn một A ở ca gốc. Khi nhận hai lần cùng kết quả thành công, lũy kế hoàn vẫn 270.000đ; không phát sinh nghĩa vụ thứ hai hoặc phục hồi lượng đã trả.
16. **Thanh toán phối hợp nguồn:** Cho tổng 930.000đ và 30.000đ ví được dùng như phương tiện thanh toán. Khi tính phần thu thẻ, số là 900.000đ nhưng tổng giá trị thanh toán vẫn 930.000đ; không ghi 30.000đ thành giảm giá.

Các tiêu chí về tiền cần bằng chứng là dòng, phân bổ và giao dịch, không chỉ ảnh chụp thông báo. Các tiêu chí về tranh tồn cần đối chiếu tổng lượng được chấp nhận, không chỉ kiểm thử hai yêu cầu riêng lẻ lúc chưa có cạnh tranh.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả có thể quan sát | Cách làm đúng |
|---|---|---|
| Dùng một trường “giá” cho mọi ngữ cảnh | Màn hình và khoản thu diễn giải cùng con số khác nhau | Định nghĩa vai trò, cấp và trạng thái của từng giá |
| Mặc định giá niêm yết luôn là giá tham chiếu hợp lệ | Có nhãn tiết kiệm không đủ căn cứ hoặc sai đối tượng | Lưu và xác nhận căn cứ so sánh độc lập |
| Trừ lại giảm trực tiếp đã nằm trong giá bán | Giá phải trả thấp hơn chính sách, đối soát lệch | Ghi rõ điều chỉnh đã bao hàm và thứ tự tính |
| Gắn giá sau mã có điều kiện thành giá chắc chắn | Khách không đủ quyền bị thay tổng ở bước cuối | Công bố điều kiện và kiểm tra đúng giỏ/người mua |
| Lấy giá thấp nhất của biến thể khác | Khách chọn đúng màu/cỡ nhưng không mua được mức đã hứa | Giá đại diện và giá dòng cùng bám lựa chọn bán |
| Gọi phần còn thu từ thẻ là tổng giá trị đơn | Bỏ sót giá trị ví/nguồn thanh toán khác | Tách nghĩa vụ, nguồn trả và số còn cần thu |
| Dùng giá hiện tại để hoàn giao dịch cũ | Hoàn sai thực trả hoặc truy thu ưu đãi không theo chính sách | Dùng phân bổ lịch sử và quyền của giao dịch gốc |
| Lấy giá trị B đã phân bổ để trừ khỏi giỏ chưa chốt | Vẫn cho G100 dù giỏ mới mất ngưỡng | Tính lại quyền trước cam kết; không trộn với sau mua |
| Cho rằng giá được xác nhận đồng nghĩa còn tồn | Nhận vượt chiếc cuối hoặc thu cho yêu cầu thua | Chấp nhận nhất quán giá, quyền và lượng hàng |
| Gửi lại thì tính lại hoặc tạo yêu cầu tiền mới | Đổi tổng đơn cũ, nhân đôi giữ, thu hoặc hoàn | Nối cùng ý định/nội dung đến kết quả và nghĩa vụ gốc |

## Bài thực hành

Các bài bên dưới độc lập với nhau và với ca xuyên suốt, trừ dữ kiện được nhắc lại rõ ràng. Không cộng dồn tiền hoặc lượng giữa các bài. Tất cả dùng VND nguyên đồng, giá bán đã gồm thành phần thuế tiền hàng và không tính thêm thuế.

### Bài 1. Gọi đúng tên và đối chiếu tiền

Một đề xuất bán C có giá niêm yết 500.000đ/chiếc, giá bán 450.000đ/chiếc. Căn cứ tham chiếu phù hợp đã xác nhận của C là 480.000đ/chiếc, không phải giá niêm yết. Khách mua hai C, đủ quyền dùng mã cấp giỏ giảm 60.000đ, không có ưu đãi khác. Phí giao 20.000đ. Cửa hàng phân bổ mã đều cho hai chiếc và cho phép công bố chênh lệch giữa tham chiếu với giá bán của ca này.

1. Tính tiền hàng trước mã, sau mã và tổng phải trả.
2. Với nhãn so sánh trực tiếp ở đơn vị, căn cứ là số nào và chênh lệch là bao nhiêu? Vì sao không mặc định dùng 500.000đ?
3. Khách trả 40.000đ từ ví như phương tiện thanh toán, phần còn lại bằng thẻ. Tính phần thẻ và tổng giá trị thanh toán.
4. Nêu hai phép tính sai do trừ trùng hoặc nhầm vai trò cần đưa vào kiểm thử.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. Tiền hàng trước mã là `2 × 450.000 = 900.000đ`; sau mã là 840.000đ; cộng phí giao 20.000đ được tổng 860.000đ. Mỗi C có tiền hàng thực trả sau phân bổ 420.000đ, chưa gồm khoản phí tách riêng.
2. Nhãn đã được phép trong đề dùng tham chiếu 480.000đ, so với giá bán 450.000đ nên chênh lệch trực tiếp 30.000đ/chiếc. Giá niêm yết 500.000đ vẫn là dữ kiện công bố riêng nhưng không tự trở thành căn cứ của chính nhãn này. Nếu muốn so với loại căn cứ khác, cần xác nhận chính sách và đổi lời giải thích tương ứng.
3. Tổng giá trị thanh toán là 860.000đ, gồm ví 40.000đ và thẻ 820.000đ. Giá trị ví không phải giảm giá theo dữ kiện đề.
4. Ví dụ sai thứ nhất: lấy 900.000đ rồi trừ thêm hai lần chênh lệch 50.000đ giữa niêm yết và giá bán, sau đó mới trừ mã; phần giảm trực tiếp đã bị trừ hai lần. Ví dụ sai thứ hai: dùng tham chiếu 480.000đ làm giá thu, khiến tiền hàng trước mã thành 960.000đ. Một ca sai khác là gọi riêng 820.000đ thu từ thẻ là tổng đơn rồi bỏ sót ví.

</details>

### Bài 2. Cùng số tiền nhưng khác thời điểm quyết định

Hai D giá bán 200.000đ/chiếc và một E giá bán 300.000đ tạo tiền hàng 700.000đ. Mã G70 giảm 70.000đ khi tiền hàng theo giá bán từ 600.000đ; cả D và E đủ điều kiện, phân bổ theo tỷ trọng tiền hàng. Phí giao 25.000đ, không được hoàn trong bài. Sau chấp nhận đơn, chính sách bảo lưu ưu đãi cho phần giữ khi khách trả hợp lệ. Không có khoản hoàn trước.

1. Tính tổng gốc và phân bổ mã cho dòng hai D, dòng E, rồi cho một chiếc D.
2. Nhánh A: trước chấp nhận, khách bỏ E; giả định giá D và phí giao giữ nguyên. Tính tổng cần xác nhận mới.
3. Nhánh B độc lập: đơn gốc đã thu thành công, giao xong và chấp nhận trả E. Tính tiền hoàn, thu ròng và đối chiếu phần giữ cộng phí.
4. Sau mua, giá E đổi thành 250.000đ. Điều đó có làm thay khoản hoàn trong nhánh B không? Nêu căn cứ.

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. Tổng gốc là `700.000 − 70.000 + 25.000 = 655.000đ`. Dòng D có tỷ trọng 400.000/700.000, nhận giảm 40.000đ; E nhận 30.000đ. Tiền hàng D sau mã là 360.000đ, một D là 180.000đ; E là 270.000đ.
2. Giỏ chỉ còn hai D có tiền hàng 400.000đ, dưới ngưỡng 600.000đ nên không dùng G70. Tổng mới là 425.000đ. Phải trình bày mất mã và lấy xác nhận cho cấu hình mới; không lấy 655.000đ trừ 270.000đ để ra 385.000đ.
3. Theo chính sách của đơn đã mua, E được hoàn 270.000đ. Thu ròng là `655.000 − 270.000 = 385.000đ`. Phần khách giữ là hai D thực trả 360.000đ cộng 25.000đ phí giao, cũng bằng 385.000đ. Không thu hồi 40.000đ mã đã phân bổ cho D vì bài đã chốt bảo lưu.
4. Không đổi khoản hoàn 270.000đ. Mức 250.000đ là giá bán hiện tại của một đề xuất mới; quyền hoàn ở nhánh B bám E của giao dịch gốc, phân bổ 30.000đ và chính sách bảo lưu đã nêu.

</details>

### Bài 3. Đặc tả chiếc cuối, gửi lại và giá đổi

Một F còn đúng một chiếc khả dụng, giá bán 500.000đ, tham chiếu hợp lệ 550.000đ; không có mã, phí hoặc thuế tính thêm. Chính sách mẫu chỉ cam kết giá khi chấp nhận đơn và giữ đủ tồn, thời hạn thanh toán 10 phút. Hai khách K1 và K2 cùng xác nhận màn hình 500.000đ. Giả định K1 thắng điểm chấp nhận bằng yêu cầu R1 và được tạo O1, K2 thua do hết tồn. Trước khi K1 trả tiền nhưng trong hạn giữ, giá công bố cho yêu cầu mới đổi thành 520.000đ. Sau đó R1 được gửi lại đúng nội dung; một thông báo thu tiền thành công cho O1 cũng bị chuyển đến hai lần. Tiền thực chỉ thu một lần 500.000đ.

1. Viết kết quả tiền và tồn cho K1, K2, gồm trường hợp phản hồi đầu cho K1 bị mất.
2. O1 phải thu theo mức nào khi giá công bố đổi? Phân biệt với một yêu cầu mới được chấp nhận sau đổi giá và còn đủ tồn.
3. Nếu R1 được dùng lại với số lượng hai, hệ thống cần phân biệt điều gì?
4. Viết ít nhất ba tiêu chí Given–When–Then kiểm chứng không thu trùng, không vượt tồn và không ghi đè giá gốc.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. O1 giữ đúng một F và có tổng cam kết 500.000đ; K2 không có lượng được chấp nhận hoặc khoản cần thu. K2 không được tự chuyển thành đơn chờ hàng nếu chưa có lựa chọn và chính sách tương ứng. Khi phản hồi K1 mất, gửi lại R1 cùng nội dung tìm về O1; không giữ thêm và không tạo đơn mới.
2. O1 trong hạn có quyền giá 500.000đ theo dữ kiện bài, không bị đổi thành 520.000đ. Một yêu cầu mới sau đổi giá, nếu có tồn hợp lệ trở lại và được khách xác nhận, phải qua chính sách hiện hành 520.000đ; không lấy giá cũ từ một ảnh màn hình để tạo cam kết.
3. Cùng mã nhưng đổi số lượng là xung đột nội dung, không phải lần gửi lại của cùng ý định đã chấp nhận. Không tăng O1 lên hai, không thu thêm và không vượt tồn. Cần phản hồi xung đột và quy trình xác nhận/yêu cầu mới theo chính sách.
4. **Tồn:** Given chỉ có một F và hai lần thử độc lập; When quyết định chấp nhận cạnh tranh; Then tổng lượng được chấp nhận tối đa một và lần thua không thu tiền. **Gửi lại:** Given R1 đã tạo O1 nhưng phản hồi mất; When gửi lại cùng R1/nội dung; Then trả O1, giữ vẫn một, hạn không kéo dài. **Giá:** Given O1 chốt 500.000đ còn hạn; When danh mục đổi 520.000đ; Then tổng O1 và lệnh thu hợp lệ vẫn 500.000đ. **Thông báo tiền:** Given một khoản thu thực 500.000đ; When nhận hai lần cùng tham chiếu thành công; Then chỉ một khoản thu được ghi cho nghĩa vụ O1, không cộng thành 1.000.000đ.

</details>

### Bài 4. Thiết kế hợp đồng giá cho biến thể và hai thời điểm đổi giỏ

Một sản phẩm cha G có hai biến thể do S1 bán: G-ĐỎ có niêm yết 270.000đ, bán 240.000đ và tham chiếu 300.000đ đã được xác nhận phù hợp; G-XANH có niêm yết 200.000đ, bán 180.000đ và số tham chiếu 185.000đ chưa có căn cứ được phép công bố. S1 còn bán H với niêm yết và tham chiếu hợp lệ 150.000đ, giá bán 120.000đ. Tất cả tính theo một chiếc, cùng tiền tệ và đã gồm thuế; không có thuế tính thêm. Hàng đủ bán tại điểm chấp nhận.

Giỏ khách đã chọn hai G-ĐỎ và một H. Mã G60 giảm 60.000đ nếu tiền hàng theo giá bán từ 600.000đ, cả hai dòng đủ phạm vi và khách đủ quyền; không có ưu đãi khác. Mã phân bổ theo tỷ trọng tiền hàng, hai chiếc giống nhau chia đều. Phí giao 20.000đ không đổi và không hoàn. Khách dùng ví như phương tiện thanh toán 40.000đ, phần còn lại từ thẻ. Sau mua, chính sách bảo lưu ưu đãi của phần giữ; tiền hoàn dựa vào lượng và phân bổ lịch sử. Đơn gốc đã thu đủ, giao xong và chưa hoàn trước đó trong nhánh sau mua.

1. Lập bốn dòng từ điển giá cho G-ĐỎ, ghi số, vai trò và điều kiện áp dụng. Có được lấy giá bán 180.000đ của G-XANH hoặc số tham chiếu 185.000đ chưa có căn cứ để mô tả khoản khách trả cho G-ĐỎ không?
2. Tính tiền hàng trước mã, phân bổ G60 cho hai dòng, tiền hàng sau mã, tổng phải trả và phần cần thu từ thẻ. Nêu căn cứ và mức chênh lệch trực tiếp của G-ĐỎ nếu hiển thị so sánh giá bán với tham chiếu.
3. Nhánh A độc lập: trước chấp nhận, khách bỏ H, giá và phí giữ nguyên. Tính tổng mới cần xác nhận và giải thích vì sao không trừ thực trả H của giỏ cũ ra khỏi tổng cũ.
4. Nhánh B độc lập: sau mua đơn gốc, một G-ĐỎ được chấp thuận trả; giá bán danh mục của G-ĐỎ lúc này là 210.000đ. Tính nghĩa vụ hoàn và số thu ròng sau khi hoàn thành công, đối chiếu với phần giữ cộng phí. Không cần tự chọn nguồn hoàn ví/thẻ khi đề chưa có chính sách nguồn hoàn.
5. Viết ba tiêu chí Given–When–Then chặn lấy giá biến thể khác, trừ trùng điều chỉnh và ghi hoàn thành công trước bằng chứng. Mỗi tiêu chí phải nêu được số tiền hoặc trạng thái đối chứng.

<details>
<summary>Hướng tự đối chiếu bài 4</summary>

1. Có thể ghi: niêm yết G-ĐỎ 270.000đ/chiếc là mức công bố đúng S1 và biến thể; giá bán 240.000đ/chiếc là đơn giá áp dụng trước G60; tham chiếu 300.000đ/chiếc là căn cứ so sánh đã được xác nhận; tiền hàng phải trả của một G-ĐỎ trong giỏ đủ G60 là 216.000đ sau phân bổ, không gồm phí giao. Số 180.000đ thuộc biến thể khác; 185.000đ vừa thuộc lựa chọn khác vừa chưa có căn cứ công bố, nên không số nào thay giá hoặc chứng cứ của G-ĐỎ.
2. Tiền hàng trước mã là hai G-ĐỎ 480.000đ cộng H 120.000đ, bằng 600.000đ nên đạt đúng biên ngưỡng. G-ĐỎ chiếm 80%, nhận giảm 48.000đ; H nhận 12.000đ. Thực trả dòng G-ĐỎ là 432.000đ, một chiếc 216.000đ; H là 108.000đ. Tiền hàng sau mã 540.000đ, cộng giao thành 560.000đ. Ví 40.000đ làm phần thẻ còn 520.000đ nhưng không đổi tổng thanh toán 560.000đ. So với tham chiếu 300.000đ, giá bán 240.000đ thấp hơn trực tiếp 60.000đ/chiếc, bằng 20%; không gọi chênh lệch 30.000đ từ niêm yết là cùng phép so sánh.
3. Giỏ hai G-ĐỎ có tiền hàng 480.000đ, mất G60 vì dưới 600.000đ. Tổng mới 500.000đ gồm phí; cần khách xác nhận trước nhận đơn. Phép trừ 560.000đ − 108.000đ = 452.000đ sai cho nhánh này vì đã giữ lại ưu đãi của cấu hình giỏ không còn hợp lệ.
4. Hoàn một G-ĐỎ là 216.000đ theo phân bổ giao dịch, không phải giá mới 210.000đ, giá bán gốc 240.000đ hoặc tham chiếu 300.000đ. Sau xác nhận hoàn thành công, thu ròng 560.000đ − 216.000đ = 344.000đ. Phần giữ là một G-ĐỎ 216.000đ cộng H 108.000đ và phí 20.000đ, cũng bằng 344.000đ. Không xét lại G60 bằng phần giữ sau mua vì chính sách đã bảo lưu. Phân chia tiền hoàn về ví/thẻ là quyết định khác còn thiếu dữ kiện, không làm đổi nghĩa vụ tổng 216.000đ.
5. **Đúng biến thể:** Given khách chọn hai G-ĐỎ; When tính giỏ; Then đơn giá trước mã 240.000đ và tiền hàng dòng 480.000đ, không lấy 180.000đ của G-XANH. **Không trừ trùng:** Given giỏ gốc đủ G60; When tính giá phải trả; Then tổng 560.000đ, không trừ thêm hai lần 30.000đ chênh lệch niêm yết–bán để thành 500.000đ. **Đúng trạng thái hoàn:** Given chỉ mới chấp thuận trả một G-ĐỎ; When chưa có kết quả tiền; Then ghi phải hoàn/đang xử lý 216.000đ, chưa ghi đã hoàn; nhận lặp cùng kết quả thành công sau đó vẫn chỉ ghi một khoản hoàn 216.000đ.

</details>

## Câu hỏi tự kiểm tra

1. Hai trường giá niêm yết và giá bán có cùng số tiền thì có thể tự động hiển thị nhãn giảm giá không? Vì sao?
2. Thiếu bằng chứng cho giá tham chiếu khác với thiếu giá bán có thẩm quyền ở điểm nào trong quyền tiếp tục mua?
3. Vì sao không so một giá theo gói với một giá theo kilôgam rồi gọi chênh lệch là mức giảm trực tiếp?
4. Tổng thanh toán không đổi nhưng cấu thành thực trả của hai dòng đã thay trước chấp nhận thì có được bỏ qua xác nhận lại chỉ vì tổng bằng nhau không?
5. Số tiền cần thu từ thẻ thấp hơn tổng đơn có đủ chứng minh khách được giảm giá không? Cần dữ kiện nào để phân biệt?
6. Vì sao quy tắc làm tròn và phân bổ phải được giữ cùng giao dịch khi xử lý nhiều lần trả từng lượng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không. Hai vai trò có thể bằng nhau; nhãn giảm cần căn cứ so sánh phù hợp và chênh lệch thực theo chính sách công bố, không chỉ dựa vào sự tồn tại của hai trường.
2. Thiếu căn cứ tham chiếu có thể chỉ khiến bỏ so sánh, trong khi mức bán hợp lệ vẫn dùng cho giao dịch. Thiếu giá bán có thẩm quyền thì chưa có căn cứ tạo nghĩa vụ tiền mới; không được lấy tham chiếu hoặc số không để thay.
3. Hai số khác đơn vị và quy cách nên không cùng cơ sở. Cần so cùng gói hoặc chuẩn hóa về cùng đơn vị có nhãn rõ; giá chuẩn hóa giúp so sánh nhưng không thay số phải trả cho một gói.
4. Không được mặc định bỏ qua. Cấu thành có thể đổi quyền hoàn từng dòng dù tổng trùng; chính sách phải xác định thay đổi nào cần xác nhận và giữ phiên bản giá tương ứng trước cam kết.
5. Không. Cần biết có ví, thẻ quà tặng hoặc phương tiện trả khác không và khoản nào thực sự là ưu đãi làm giảm nghĩa vụ. Thanh toán phối hợp chỉ phân chia cách đáp ứng cùng tổng, không tự tạo khoản giảm.
6. Vì tổng phân bổ và quyền của từng lượng phải bảo toàn theo giao dịch gốc. Chia lại theo giỏ còn giữ mỗi lần có thể di chuyển đồng dư hoặc ưu đãi, làm tổng hoàn sai; cần bám lượng đã hoàn, phân bổ gốc và nghĩa vụ còn mở.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa riêng bốn loại giá theo vai trò; kiểm được trường hợp các số bằng nhau hoặc thiếu một căn cứ tham chiếu.
- [ ] Mỗi số có đúng biến thể, nhà bán, kênh, đơn vị bán, tiền tệ và phạm vi người mua; giá thấp của lựa chọn khác không lọt vào dòng đã chọn.
- [ ] Căn cứ tham chiếu có nguồn và quyền công bố; thiếu căn cứ không sinh nhãn tiết kiệm giả hoặc tự thay giá bán.
- [ ] Phép so sánh dùng cùng đơn vị và cơ sở thuế/phí; nhãn tiền hàng, giá chuẩn hóa và tổng thanh toán không đánh đồng.
- [ ] Thứ tự tính chỉ trừ mỗi điều chỉnh một lần; kiểm thử độc lập tiền trước mã, khoản giảm và tổng cộng phí.
- [ ] Quyền dùng mã được kiểm theo đúng dòng, người mua, ngưỡng và thời điểm; có ca đúng biên và bỏ dòng trước cam kết.
- [ ] Phân bổ xuống dòng/lượng bảo toàn tổng, không âm, ổn định khi cùng đầu vào và có quy tắc cho đồng dư nguyên đồng.
- [ ] Xác nhận của khách nối với cấu thành được chấp nhận; thay dòng, quyền hoặc tổng trước cam kết được xử lý theo chính sách, không thu ngầm.
- [ ] Ca tranh chiếc cuối chứng minh chỉ một lượng được chấp nhận; lần thua không thu tiền hoặc tự chuyển sang giỏ khác.
- [ ] Cùng yêu cầu/nội dung trả cùng đơn và trạng thái hiện tại; đổi nội dung được nhận diện, không nhân đôi giữ hoặc kéo dài hạn.
- [ ] Giá công bố mới không ghi đè cam kết còn hiệu lực; tiền đến sau mất quyền có đối soát riêng, không tự phục hồi đơn.
- [ ] Khoản hoàn bám dòng, lượng và phân bổ lịch sử; đã hoàn cần bằng chứng, sự kiện lặp không tăng lũy kế; tổng giữ cộng phí khớp thu ròng.

## Kết luận

Bốn loại giá không phải bốn tên gọi cho một con số. Niêm yết mô tả mức công bố, bán xác định đơn giá áp dụng, tham chiếu làm căn cứ so sánh, còn phải trả là kết quả của một giao dịch có đủ ngữ cảnh. Một phép phân tích tốt giữ chúng tách biệt nhưng nối được bằng bằng chứng.

Để bàn giao, cần có từ điển loại giá và cấp áp dụng; hợp đồng nguồn và điều kiện giá bán; căn cứ công bố so sánh; thứ tự tính tổng và phân bổ; điểm cam kết; cùng bộ ca cho đổi giá, mất ưu đãi, tranh chiếc cuối, gửi lại và trả một phần. Khi từng dòng giải thích được tiền đã chốt và quyền còn lại, giao diện, thu tiền và hoàn tiền mới có cơ sở cùng kể một câu chuyện đúng.

## Tài liệu tham khảo

Các nguồn sau là ví dụ chính thống để tra nghĩa trường và cách tách thành phần giá của một nền tảng. Không suy rằng toàn bộ thuật ngữ, ngưỡng G100/G60, thời hạn giữ hoặc chính sách bảo lưu/hoàn của tình huống là mặc định Shopify hay quy định pháp luật chung.

1. [Shopify Help Center — Setting sale prices for products](https://help.shopify.com/en/manual/products/details/product-pricing/sale-pricing): Tra sự khác nhau giữa mức bán, trường so sánh và giảm giá, cùng phạm vi hiển thị theo biến thể; không dùng tên trường thay cho định nghĩa nghiệp vụ đã chốt.
2. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount): Tra phạm vi dòng, điều kiện tối thiểu, phân bổ giảm và sự khác nhau giữa quyền giảm với thẻ quà tặng/số dư được dùng để thanh toán.
3. [Shopify GraphQL Admin API — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation): Tra số giảm thực tế phân bổ ở một dòng và liên kết tới quyền giảm nguồn; đối chiếu với việc chỉ lưu quy tắc hoặc tổng giảm.
4. [Shopify GraphQL Admin API — Order](https://shopify.dev/docs/api/admin-graphql/latest/objects/Order): Tra các nhóm tiền hàng, giảm giá, giao, thuế, tổng gốc/hiện tại, đã thu và đã hoàn để xây từ điển tiền có ngữ nghĩa riêng.
