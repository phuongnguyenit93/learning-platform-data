# Quản lý đơn vị tính và quy cách bán theo chiếc, bộ hoặc khối lượng

> Trọng tâm là giữ nhất quán điều khách chọn mua, lượng tài nguyên cửa hàng phải giữ và căn cứ tính giá hoặc hoàn tiền trên từng dòng đơn. Nguyên tắc cốt lõi: đơn vị bán, đơn vị quản lý tồn, đơn vị đo thực tế và đơn vị được phép trả có thể khác nhau; phải có quy tắc chuyển đổi và bằng chứng cho từng quan hệ, không chỉ đổi nhãn trên màn hình.

## Mục tiêu học tập

- Phân biệt đơn vị bán, quy cách đóng gói, đơn vị tồn và đơn vị tính tiền của một chào bán thương mại điện tử.
- Tính lượng giữ đúng khi cùng một nguồn hàng được bán theo chiếc hoặc theo bộ, không tạo thêm tồn từ phép đổi đơn vị.
- Đặc tả lượng yêu cầu, lượng cân thực tế, sai số được chấp nhận và số tiền phải trả cho hàng bán theo khối lượng.
- Phân bổ ưu đãi và xác định tiền hoàn của phần lượng đã giao, kể cả khi chỉ trả một thành phần của bộ.
- Viết tiêu chí nghiệm thu cho bước số lượng, tranh lượng cuối, thay đổi quy cách và yêu cầu gửi lại mà không giữ hàng hoặc thu tiền trùng.

## 1. Một con số số lượng chưa mô tả đủ dòng hàng

Nhãn “Số lượng: 2” có thể là hai chiếc cốc, hai bộ gồm bốn chiếc hoặc hai kilôgam cà phê. Nếu bản ghi không chỉ rõ đơn vị và phiên bản quy cách, hệ thống không thể chắc chắn phải giao bao nhiêu, giữ nguồn hàng nào hoặc hoàn bao nhiêu khi khách trả một phần.

Trong phân tích danh mục, cần xác định các khái niệm sau cho từng chào bán:

| Khái niệm | Câu hỏi nghiệp vụ | Ví dụ |
|---|---|---|
| Đơn vị bán | Khách tăng một đơn vị trên giỏ thì nhận thêm cam kết gì? | 1 chiếc, 1 bộ hai cốc, 0,500 kg cà phê |
| Quy cách bán | Một đơn vị bán chứa gì, có cố định không? | Một bộ gồm đúng hai cốc cùng SKU và một hộp giấy |
| Đơn vị tồn | Kho dùng đơn vị nào để kiểm lượng và ghi biến động? | Chiếc cốc; gam cà phê |
| Đơn vị định giá | Đơn giá công bố áp cho đơn vị nào? | 120.000 đồng/chiếc; 220.000 đồng/bộ; 200.000 đồng/kg |
| Đơn vị thực hiện | Bằng chứng giao ghi nhận phần nào đã đáp ứng? | 2 chiếc trong bộ; 512 g đã cân và giao |
| Đơn vị trả/hoàn | Phần lượng nào được chấp nhận trả và phân bổ giá trị thế nào? | 1 chiếc thuộc bộ; 100 g thuộc dòng đã cân |

Đơn vị tính là cách biểu diễn đại lượng. Quy cách bán là một cam kết thương mại, có thể bao gồm thành phần, số lượng, bao bì và điều kiện giao. Hai bộ đều chứa hai cốc nhưng khác phụ kiện hoặc quyền ưu đãi có thể là hai chào bán khác nhau, dù cùng lấy cốc từ một SKU tồn.

Ba thông tin thường bị đánh đồng cần tách riêng:

1. **Đơn vị bán không quyết định duy nhất giá.** Bộ hai cốc giá 220.000 đồng không bắt buộc bằng hai lần giá chiếc 120.000 đồng.
2. **Đơn vị bán không tự sinh một kho hàng mới.** Bộ ghép từ cốc rời phải dùng chung lượng cốc, không có thêm một sổ tồn độc lập chỉ vì có thêm trang sản phẩm.
3. **Cho trả một phần không đồng nghĩa cho mua lẻ phần đó.** Cửa hàng có thể chỉ bán nguyên bộ nhưng chấp nhận trả một thành phần bị lỗi theo chính sách. Đây là hai quyết định khác nhau.

Các tình huống và con số trong bài là dữ liệu giả định để học phân tích nghiệp vụ. Chính sách cân, giao, trả và thanh toán phải được xác nhận cho cửa hàng cụ thể, không suy ra từ tên đơn vị.

## 2. Chốt quan hệ giữa đơn vị bán và nguồn hàng

### 2.1. Bán theo chiếc: không cho lượng phân số nếu hàng không chia được

Với một chiếc cốc, số lượng đặt có thể bị ràng buộc là số nguyên dương. Lượng `1,5 chiếc` không trở thành hợp lệ chỉ vì một ô số trên giao diện nhận được dấu thập phân.

Cần làm rõ số lượng tối thiểu, tối đa và bước tăng. Ví dụ:

| Quy tắc của chào bán | Hợp lệ | Không hợp lệ |
|---|---|---|
| Cốc rời: tối thiểu 1 chiếc, bước 1 | 1; 2; 3 chiếc | 0; 1,5 chiếc |
| Bộ hai cốc: tối thiểu 1 bộ, bước 1 | 1; 2 bộ | 0,5 bộ |
| Thùng 12 chai: tối thiểu 2 thùng, bước 1 thùng | 2; 3 thùng | 1 thùng, dù bằng 12 chai |

Bước tăng là điều kiện của **lượng được đặt**, không chỉ cấu hình nút cộng/trừ. Yêu cầu nhập tay, khách đổi thiết bị hoặc yêu cầu cũ gửi lại cũng phải được kiểm tra cùng quy tắc.

### 2.2. Bộ ghép theo đơn: chuyển lượng bán sang lượng thành phần

Giả sử `BO-COC-2` gồm hai chiếc `COC-TRANG`. Bộ được ghép lúc chuẩn bị hàng, chưa đóng sẵn trong kho. Một giỏ có:

- L1: 2 bộ `BO-COC-2`;
- L2: 1 chiếc `COC-TRANG`.

Lượng cốc cần giữ là `2 bộ × 2 chiếc/bộ + 1 chiếc = 5 chiếc`.

Không giữ “2 bộ” trên một sổ rồi giữ thêm 4 chiếc trên sổ cốc, nếu cả hai thực ra đại diện cho cùng một nguồn vật lý. Cũng không giữ 3 chiếc do cộng trực tiếp `2 + 1` mà bỏ đơn vị.

Nếu bộ có thêm thành phần hữu hạn khác, điều kiện đáp ứng phải xét đủ mọi thành phần. Ví dụ mỗi bộ cần hai cốc và một hộp quà: có 10 cốc nhưng chỉ một hộp thì tối đa chỉ có một bộ theo quy cách đó, trừ khi khách chấp nhận một quy cách thay thế có xác nhận rõ ràng.

### 2.3. Bộ đóng sẵn: không dùng hai lần hàng đã chuyển vào bộ

Bộ đóng sẵn có thể được kho quản lý như SKU riêng. Khi đóng một bộ từ hai cốc rời, phải có biến động chuyển đổi hợp lệ: giảm nguồn cốc rời và tăng nguồn bộ, cùng bằng chứng thành phần. Không vừa giữ bộ đóng sẵn vừa coi hai cốc trong đó là còn có thể bán rời.

Ngược lại, tháo bộ không phải thao tác đổi nhãn. Cần điều kiện cho phép tháo, lượng thực thu hồi, tình trạng bao bì và kiểm tra chất lượng. Một bộ khách trả lại có cốc vỡ không được chuyển thành hai chiếc tốt.

Vì vậy cần chọn rõ một mô hình cho từng chào bán:

| Mô hình | Nguồn giữ khi nhận đơn | Rủi ro cần chặn |
|---|---|---|
| Bộ ghép theo đơn | Thành phần thực tế theo quy cách | Hai chào bán cùng hứa phần thành phần cuối |
| Bộ đóng sẵn | SKU bộ hiện có | Vẫn bán rời thành phần đã nằm trong bộ |
| Bộ có tùy chọn | Tập thành phần khách đã chọn và được xác nhận | Dùng quy cách mặc định thay cho lựa chọn đã chốt |

### 2.4. Không đổi đơn vị bằng cách sửa một hệ số đang dùng trong lịch sử

Đơn cũ bán một bộ hai cốc phải giữ quy cách hai cốc, kể cả khi danh mục hôm nay đổi sang bộ ba cốc. Giá, lượng giữ, lượng giao và tiền hoàn của đơn cũ không được tự tính lại theo hệ số mới.

Trên dòng đã chốt cần truy được ít nhất: định danh chào bán/biến thể, đơn vị bán, lượng đặt, nội dung quy cách đã chấp nhận, quan hệ với nguồn tồn, giá và ưu đãi đã phân bổ. Đây là yêu cầu về bằng chứng nghiệp vụ, không bắt buộc một thiết kế cơ sở dữ liệu cụ thể.

## 3. Bán theo khối lượng: phân biệt lượng chọn và lượng cân

### 3.1. Dùng một đơn vị nền để so sánh lượng của cùng nguồn hàng

Nếu cà phê được bán theo kg nhưng kho ghi theo g, phép đổi trong ví dụ là `1 kg = 1.000 g`. Lựa chọn 0,500 kg tương đương 500 g. Không được giữ 500 kg vì chỉ bỏ dấu phẩy hoặc giữ 0,5 g vì dùng con số mà không đổi đơn vị.

Có thể chọn gam nguyên làm đơn vị nền khi nghiệp vụ chỉ đo tới gam. Khi đó:

- 0,500 kg được chuẩn hóa thành 500 g;
- 0,050 kg là bước chọn 50 g;
- 0,512 kg cân thực là 512 g;
- 100 g trả lại được đối chiếu với 512 g đã giao, không với “0,512” không có đơn vị.

Đơn vị nền phải đủ chính xác cho mặt hàng và thiết bị được dùng. Nếu cần đo nhỏ hơn gam thì chọn độ chia phù hợp và ghi rõ quy tắc; không tự làm tròn mất lượng trước khi kiểm tồn.

Khối lượng tịnh của hàng, khối lượng cả bao bì và khối lượng dùng tính phí vận chuyển là các đại lượng khác nhau. Ví dụ túi cà phê có 512 g hàng và 18 g bao bì không có nghĩa khách phải trả giá cà phê cho 530 g. Nếu giá dựa vào lượng tịnh, bằng chứng cân phải xác định lượng tịnh đó.

### 3.2. Quy tắc chọn lượng khác với độ chính xác cân

Giả định cửa hàng cho chọn cà phê từ 250 g, tăng theo bước 50 g. Một khách chọn 500 g. Khi cân, cửa hàng có thể đo được 512 g nếu chính sách sai số cho phép.

| Thành phần quy tắc | Ý nghĩa của ví dụ |
|---|---|
| Lượng tối thiểu được chọn | 250 g |
| Bước lượng được chọn | 50 g |
| Lượng khách yêu cầu | 500 g |
| Độ chia ghi nhận thực tế | 1 g |
| Sai số cho lần cân 500 g | Tối đa ±20 g, sau khi khách đã chấp nhận chính sách |
| Khoảng lượng cân được chấp nhận | Từ 480 g đến 520 g, tính cả hai đầu |

512 g không cần là bội số của 50 g vì 50 g là bước **đặt lượng**, còn 1 g là độ chia **ghi lượng cân**. Nhưng nếu khách gửi một yêu cầu chọn 512 g trong danh mục chỉ cho bước 50 g thì yêu cầu chọn đó không hợp lệ.

Không mặc định mọi hàng cân đều có sai số hoặc cửa hàng được tự đổi tiền trong sai số. Cần xác định riêng:

- Cửa hàng cam kết giao đúng lượng hay cho một khoảng?
- Sai số là số tuyệt đối hay tỷ lệ, áp cho dòng, mỗi gói hay tổng đơn?
- Giá tính trên lượng yêu cầu hay lượng cân thực tế?
- Có mức tiền tối đa được khách chấp nhận không?
- Nếu vượt khoảng, thiếu lượng hoặc khách không đồng ý thì xử lý thế nào?

### 3.3. Hai cách tính tiền không được trộn trong cùng một chào bán

**Hàng đóng gói cố định:** một túi cà phê 250 g bán 60.000 đồng/túi. Khách mua hai túi thì giá dựa trên hai đơn vị túi. Không tự biến dòng thành một giao dịch cân 0,500 kg rồi cộng thêm tiền vì cân cả bao bì thấy 0,530 kg.

**Hàng cân thực tế:** cà phê rời bán 200.000 đồng/kg, giá cuối theo lượng tịnh được cân và được chấp nhận. Lượng khách chọn có thể dùng để lập giá tạm tính; lượng cân là căn cứ giá cuối theo chính sách.

Hai chào bán có thể cùng tên nguyên liệu nhưng khác quy cách, nguồn tồn, độ chia và điều kiện trả. Không gộp dòng chỉ vì tên sản phẩm giống nhau.

### 3.4. Giữ lượng theo rủi ro đã được chấp nhận

Nếu một dòng yêu cầu 500 g và được phép giao tối đa 520 g, chỉ giữ 500 g nhưng đồng thời cam kết có thể giao 520 g sẽ bỏ trống 20 g cần bảo vệ. Phương án minh họa của bài là giữ tối đa 520 g, sau cân dùng 512 g và nhả 8 g dư.

Đây là lựa chọn của ví dụ, không phải bắt buộc cho mọi hệ thống. Một cửa hàng có thể chỉ cam kết chính xác 500 g hoặc dùng chính sách khác. Điều quan trọng là lượng được hứa không vượt tài nguyên thực sự được bảo vệ; phải ghi được lượng yêu cầu, lượng giữ và lượng thực hiện riêng.

| Mốc | Yêu cầu | Giữ cho dòng | Cân/giao | Phần phải giải phóng |
|---|---:|---:|---:|---:|
| Khách xác nhận dòng | 500 g | Chưa giữ | Chưa có | Chưa có |
| Giữ thành công | 500 g | 520 g | Chưa có | Chưa quyết định |
| Cân đạt điều kiện | 500 g | 520 g trước khi chốt tác động kho | 512 g | 8 g dư |
| Hoàn tất xuất lượng đã cân | Lịch sử vẫn 500 g | 0 g giữ cho dòng này | 512 g đã xuất | 8 g đã nhả |

Không cộng 8 g vào khả dụng hai lần khi thông báo cân được gửi lại. Cũng không trừ kho 520 g rồi trừ thêm 512 g vì hiểu một lần giữ và một lần xuất là hai lần tiêu dùng độc lập.

## 4. Giá, ưu đãi và làm tròn phải biết đơn vị đang xét

### 4.1. Đặt công thức ở đúng đơn vị định giá

Với giá 200.000 đồng/kg và lượng 512 g, tiền trước ưu đãi là:

`512 / 1.000 × 200.000 = 102.400 đồng`.

Nếu mỗi bộ có hai cốc và giá công bố là 220.000 đồng/bộ, một bộ có tiền trước ưu đãi 220.000 đồng. Việc quy đổi thành hai chiếc để giữ tồn không có nghĩa lấy giá bán rời 120.000 đồng/chiếc thay vào công thức giá bộ.

Nên trình bày bản tính ở hai chiều có thể đối chiếu:

- **Chiều thương mại:** lượng và đơn vị khách mua, đơn giá của chào bán, ưu đãi, tiền phải trả.
- **Chiều nguồn hàng:** lượng và đơn vị nền cần giữ hoặc đã giao, theo thành phần và nguồn.

Một bộ hai chiếc và một chiếc rời có thể dùng chung nguồn 3 chiếc nhưng vẫn là hai dòng thương mại với điều kiện giá khác nhau.

### 4.2. Điều kiện ưu đãi phải nói rõ lượng nào được đếm

“Giảm khi mua từ 3” chưa đủ để thực hiện. Phải biết 3 chiếc, 3 bộ, 3 dòng hay 3 đơn vị thành phần. Tương tự, “mua từ 1 kg” phải xác định có được cộng hai chào bán khác nhau, có loại trừ bao bì và có xét lượng yêu cầu hay lượng cân thực hay không.

| Cách mô tả thiếu | Quy tắc rõ hơn cho một chính sách giả định |
|---|---|
| Mua 3 được giảm | Mua ít nhất 3 chiếc cốc bán rời của nhóm A; bộ không góp lượng vào ngưỡng này |
| Đủ 1 kg được miễn phí giao | Tổng lượng tịnh cà phê được chọn trong giỏ đạt 1.000 g; chính sách giữ điều kiện này khi cân trong khoảng đã chấp nhận |
| Bộ cũng được giảm | Mã được áp trên giá bộ; không áp thêm một lần cho từng thành phần của cùng bộ |
| Trả bớt thì tính lại mã | Nêu cụ thể có thu hồi ưu đãi hay không, áp cho phần nào và được thể hiện ra sao trước khi mua |

Nếu chính sách dùng lượng cân thực cho ngưỡng, tình huống chọn 1.000 g nhưng cân 990 g phải có kết quả được công bố trước: giữ quyền, tính lại sau khách xác nhận hay không cho hoàn tất. Không chọn nhánh có lợi cho cửa hàng sau khi đã thu tiền mà không có căn cứ chính sách.

### 4.3. Tách làm tròn tiền khỏi làm tròn lượng

Một bản tính cần chỉ rõ độ chính xác lượng, thời điểm làm tròn tiền và cách phân bổ phần chênh lệch. Ví dụ giá hoặc ưu đãi có thể tạo phân số đồng trong khi giao dịch chỉ thanh toán theo đồng nguyên.

Các bất biến cần giữ:

- Tổng ưu đãi phân bổ bằng ưu đãi được áp, không thiếu hoặc thừa do làm tròn từng phần độc lập.
- Tổng tiền các dòng và thành phần phí bằng tổng thanh toán đã chốt.
- Tổng tiền hoàn được phép không vượt phần tiền đã trả tương ứng, có xét cả khoản hoàn đang xử lý.
- Lượng trả không vượt phần đã giao còn đủ điều kiện, có xét lượng đã dành cho yêu cầu đang mở.

Không giải quyết chênh lệch một đồng bằng cách sửa khối lượng cân. Nếu phải phân bổ ưu đãi giữa những đơn vị của cùng dòng, quy tắc nhận phần lẻ cần ổn định để hoàn nhiều lần không sinh tiền thừa. Các số của ví dụ tiếp theo chia hết, nhằm tập trung vào mối quan hệ đơn vị chứ không che một chính sách làm tròn chưa có.

## 5. Ví dụ hoàn chỉnh: mua bộ, chiếc rời và cà phê cân thực

### 5.1. Bối cảnh và chính sách đã chấp nhận

Cửa hàng Mộc có hai nguồn hàng liên quan:

| Nguồn | Lượng vật lý | Đã giữ cho giao dịch khác | Cách ly, không bán | Khả dụng trước đơn |
|---|---:|---:|---:|---:|
| Cốc trắng COC-TRANG | 11 chiếc | 3 chiếc | 1 chiếc | 7 chiếc |
| Cà phê rời CF-RANG | 12.600 g | 2.000 g | 600 g | 10.000 g |

Bộ hai cốc được ghép theo đơn từ COC-TRANG; hộp giấy trong ca này có đủ và không phải ràng buộc lượng. Không tồn tại kho bộ độc lập. Cà phê cân thực có giá theo kg nhưng kho quản lý theo g.

Chính sách của ca học tập:

1. Mã giảm 10% tiền hàng áp cho cả ba dòng, không áp phí giao và không có trần. Không có ưu đãi khác hoặc khoản thuế/phí cần cộng thêm ngoài số liệu đề bài.
2. Mua một bộ phải nguyên bộ hai cốc; mua cốc rời phải nguyên chiếc. Cà phê chọn từ 250 g, bước 50 g; dòng này yêu cầu 500 g, cho phép cân trong khoảng 480–520 g.
3. Tiền cà phê cuối cùng tính theo lượng tịnh thực cân. Khách thấy tổng tạm tính và chấp thuận trước mức tối đa; chỉ thu giá cuối sau cân khi đủ điều kiện. Giả định phương án thanh toán của ca hỗ trợ luồng đó; nếu không hỗ trợ, phải có bước xác nhận/thu phù hợp thay vì mặc định dùng được.
4. Phí giao cố định 25.000 đồng. Không thu hồi ưu đãi của phần giữ lại trong các nhánh trả của ví dụ; không hoàn phí giao ban đầu khi hàng đã giao theo cam kết.
5. Theo chính sách ca này, có thể chấp nhận trả một cốc thuộc bộ và một phần cà phê sau khi đã xác minh đủ điều kiện. Giá hoàn lấy từ phần tiền đã phân bổ, không từ giá niêm yết hiện tại. Hàng nhận trả đi vào kiểm tra/cách ly, chưa tự tăng khả dụng.

Đây không phải tuyên bố mọi hàng cân hoặc bộ đều được trả từng phần. Quyền trả trong ví dụ là dữ kiện đã cho để kiểm chứng cách quản lý lượng và tiền.

### 5.2. Giỏ khách xác nhận và bản tính tạm

| Dòng | Lựa chọn mua | Đơn giá | Tiền hàng tạm tính | Giảm 10% | Tiền hàng sau giảm |
|---|---|---:|---:|---:|---:|
| L1 | 1 bộ hai cốc | 220.000/bộ | 220.000 | 22.000 | 198.000 |
| L2 | 1 cốc rời | 120.000/chiếc | 120.000 | 12.000 | 108.000 |
| L3 | 500 g cà phê | 200.000/kg | 100.000 | 10.000 | 90.000 |
| **Tổng tiền hàng** | | | **440.000** | **44.000** | **396.000** |

Cộng phí giao 25.000 đồng, tổng tạm tính là **421.000 đồng**.

Nếu cà phê cân tối đa 520 g, tiền cà phê trước giảm là 104.000 đồng; cả giỏ trước giảm là 444.000 đồng. Tổng tối đa theo ca là `444.000 × 90% + 25.000 = 424.600 đồng`. Đây là mức khách đã được thấy và chấp thuận; không phải một khoản thu thứ hai.

### 5.3. Giữ nguồn và cân thực tế

Dòng L1 giữ 2 chiếc cốc, L2 giữ 1 chiếc: tổng giữ mới là 3 chiếc. Nguồn cốc còn khả dụng `7 − 3 = 4 chiếc`. Dòng L3 giữ 520 g theo mức tối đa được bảo vệ; nguồn cà phê còn khả dụng `10.000 − 520 = 9.480 g` trong khi đang giữ.

Cân tịnh cho L3 được **512 g**, trong khoảng đã chấp nhận. Không sửa lượng khách yêu cầu 500 g thành 512 g để xóa khác biệt. Hồ sơ giữ ba dữ kiện riêng: yêu cầu 500 g, đã giữ tối đa 520 g, cân đạt 512 g.

Khi thực hiện xuất hàng:

- Cốc vật lý giảm từ 11 xuống 8 chiếc; phần giữ mới 3 chiếc của đơn này được tiêu thụ/đóng. Giữ của các đơn khác vẫn 3 chiếc, cách ly vẫn 1 chiếc; khả dụng là `8 − 3 − 1 = 4 chiếc`.
- Cà phê vật lý giảm 512 g, còn 12.088 g; giữ của các đơn khác vẫn 2.000 g, cách ly vẫn 600 g. Lượng giữ của L3 kết thúc và 8 g dự phòng không dùng được nhả. Khả dụng là `12.088 − 2.000 − 600 = 9.488 g`.

Sự khác nhau giữa 9.480 g lúc giữ và 9.488 g sau hoàn tất là đúng 8 g dự phòng đã không dùng. Không trừ thêm 520 g khỏi 9.488 g một lần nữa.

### 5.4. Chốt tiền, giao và hoàn một phần

| Dòng | Lượng thương mại cuối | Tiền trước giảm | Giảm phân bổ | Khách trả cho hàng |
|---|---|---:|---:|---:|
| L1 | 1 bộ, gồm 2 cốc | 220.000 | 22.000 | 198.000 |
| L2 | 1 chiếc | 120.000 | 12.000 | 108.000 |
| L3 | 512 g, tương đương 0,512 kg | 102.400 | 10.240 | 92.160 |
| **Tổng hàng** | | **442.400** | **44.240** | **398.160** |

Cộng phí giao 25.000 đồng, số tiền được thu là **423.160 đồng**, không vượt trần 424.600 đồng. Chỉ sau xác nhận thu hợp lệ mới thể hiện đã thu; bản tính giá cuối không phải bằng chứng tiền đã vào.

Giả định hàng được giao đủ. Sau đó hai phần trả thuộc hai dòng khác nhau của cùng đơn đều đã được chấp nhận; trong luồng này tính cả hai, không phải hai phương án thay thế:

| Phần được trả | Căn cứ | Tiền được hoàn |
|---|---|---:|
| 1 cốc thuộc bộ L1 | 198.000 chia đều cho 2 cốc theo chính sách ca | 99.000 |
| 100 g cà phê của L3 | 92.160 / 512 g × 100 g | 18.000 |
| Phí giao | Không hoàn theo dữ kiện | 0 |
| **Tổng** | | **117.000** |

Nếu cả hai khoản đã hoàn thành, thu ròng còn `423.160 − 117.000 = 306.160 đồng`.

Kiểm tra từ phần khách giữ lại: cốc còn lại của bộ 99.000 + cốc rời 108.000 + cà phê còn 412 g × 180 đồng/g = 74.160 + phí giao 25.000, tổng **306.160 đồng**.

Không lấy giá cốc rời 120.000 hoặc nửa giá bộ trước giảm là 110.000 làm tiền hoàn cho một cốc của L1. Không đổi 100 g thành 0,100 “chiếc” và không lấy lượng yêu cầu 500 g làm mẫu số cho khoản tiền hình thành từ 512 g đã giao. Nếu khoản hoàn 99.000 đang chờ kết quả, phải giữ đúng nghĩa vụ đó ở trạng thái đang xử lý, không tuyên bố thu ròng đã giảm vì mới gửi yêu cầu.

### 5.5. Nhật ký kết quả cần bàn giao

| Mốc | Bằng chứng lượng/quy cách | Bằng chứng tiền và quyền lợi |
|---|---|---|
| Chấp nhận giỏ | 1 bộ hai cốc, 1 chiếc rời, yêu cầu 500 g | Tổng tạm 421.000; điều kiện cân và trần 424.600 đã chấp nhận |
| Giữ hàng | 3 chiếc và 520 g được giữ một lần | Chưa suy ra đã thu hoặc đã giao |
| Cân đạt | 512 g tịnh, liên kết đúng L3 và lần thực hiện | Bản giá cuối 423.160; không sửa giá bộ/chiếc |
| Thu thành công | Giữ còn đủ điều kiện cho việc giao | Xác nhận đúng khoản 423.160 theo giao dịch gốc |
| Giao đủ | 2 cốc trong L1, 1 cốc L2, 512 g L3 | Tiền hàng thực trả gắn với từng dòng và phần lượng |
| Chấp nhận trả | 1 cốc L1 và 100 g L3, không tác động nhầm L2 | Hai nghĩa vụ hoàn tổng 117.000; lượng/tiền đang xử lý được dành đúng phạm vi |
| Hoàn thành hoàn | Không tự tăng hàng sẵn bán | Tổng đã hoàn 117.000, thu ròng 306.160; không tạo lại khi nhận tin lặp |

Bốn quyết định phân tích quan trọng:

1. **Giữ chung theo thành phần nhưng giá theo chào bán.** Điều này vừa chống bán vượt cốc vừa giữ đúng lợi ích giá bộ.
2. **Bảo toàn ba lượng của hàng cân.** Lượng yêu cầu giải thích ý định mua; lượng giữ bảo vệ năng lực; lượng cân là căn cứ thực hiện/giá cuối của ca.
3. **Phân bổ tiền trước hậu mãi.** Quyền hoàn của một cốc trong bộ và 100 g cà phê có thể đối chiếu mà không suy lại từ danh mục hiện tại.
4. **Tách thay đổi hàng khỏi thay đổi tiền.** Nhận hàng trả chưa chắc có hàng tốt để bán lại; gửi yêu cầu hoàn chưa chắc khách đã nhận tiền.

### 5.6. Ngoại lệ phải có kết quả rõ

- **Cân ra 524 g:** vượt mức 520 g đã chấp nhận. Không thu theo giá 524 g hoặc tự sửa trần. Cần điều chỉnh lượng thực hiện về điều kiện hợp lệ nếu có thể, hoặc trình phương án mới cho khách chấp nhận và kiểm lại nguồn/tiền. Giữ cũ không bảo đảm thêm 4 g.
- **Chỉ còn 1 chiếc cốc:** không thể nhận 1 bộ hai cốc bằng cách báo có 1 “đơn vị” rồi thay thế thiếu một thành phần. Có thể đề xuất mua một chiếc rời với giá/điều kiện khác, nhưng phải là lựa chọn khách chấp nhận.
- **Lần cân bị gửi lại:** cùng bằng chứng cân chỉ tạo một tác động xuất 512 g và một lần nhả 8 g. Không có lần giữ hoặc khoản thu mới chỉ vì thông báo lặp.
- **Xin trả thêm 500 g khi đã trả 100 g:** phần đã giao còn chưa trả tối đa 412 g, chưa xét các yêu cầu đang mở khác. Không duyệt 500 g dựa vào tổng yêu cầu đặt cũ hay tạo hoàn vượt tiền L3.

```mermaid
flowchart TD
    A["Khách chọn chào bán và lượng có đơn vị"] --> B["Kiểm tra tối thiểu, bước lượng và quy cách"]
    B --> C["Chốt giá, ưu đãi và điều kiện lượng thực tế"]
    C --> D["Quy đổi sang tài nguyên cần giữ"]
    D --> E{"Đủ nguồn theo đúng phạm vi?"}
    E -->|Không| F["Báo thiếu hoặc đề xuất thay đổi để khách xác nhận"]
    E -->|Có| G["Giữ thành phần hoặc lượng tối đa một lần"]
    G --> H["Cân hoặc chuẩn bị và ghi bằng chứng thực hiện"]
    H --> I{"Đạt điều kiện khách đã chấp nhận?"}
    I -->|Không| F
    I -->|Có| J["Chốt tiền, xử lý thanh toán và giao đúng lượng"]
    J --> K["Đối chiếu phần lượng đủ điều kiện hậu mãi"]
    K --> L["Hoàn theo phân bổ gốc, không lặp nghĩa vụ"]
```

## 6. Tiêu chí nghiệm thu theo lượng, tiền và phạm vi

### AC1 — Bước lượng áp dụng ở mọi kênh gửi yêu cầu

**Given** cốc rời chỉ bán nguyên chiếc, **When** khách gửi lượng 1,5 qua nhập tay hoặc yêu cầu tự gửi, **Then** hệ thống không chấp nhận dòng đó; không giữ hàng hay tự làm tròn thành 2 chiếc mà không hỏi khách.

### AC2 — Bộ và chiếc tranh chung nguồn cuối

**Given** còn 2 chiếc cốc khả dụng, chưa có giữ trước, một khách mua 1 bộ hai cốc và một khách khác mua 1 chiếc rời, **When** hai yêu cầu được xử lý đồng thời, **Then** tổng giữ không vượt 2 chiếc. Nếu bộ thắng giữ thì chiếc bị từ chối; nếu chiếc thắng trước thì bộ không đủ nguồn. Không mặc định yêu cầu nào thắng chỉ từ thứ tự nêu tên.

### AC3 — Đơn vị hiển thị khác đơn vị kho nhưng cùng một lượng

**Given** khách chọn 0,500 kg, đơn vị nền là g và sai số tối đa 20 g, **When** nhận giữ theo chính sách ca, **Then** lượng yêu cầu là 500 g và lượng giữ tối đa là 520 g; không giữ 0,500 g hoặc 500 kg.

### AC4 — Bước chọn khác lượng cân hợp lệ

**Given** bước chọn 50 g và lượng yêu cầu 500 g, **When** cân tịnh 512 g, **Then** không từ chối chỉ vì 512 không chia hết cho 50. Phải kiểm khoảng 480–520 g và điều kiện giá đã chấp nhận; khách nhập chọn 512 g từ đầu vẫn bị kiểm theo bước chọn.

### AC5 — Giá cuối ngoài điều kiện không được thu ngầm

**Given** khách đã chấp nhận ca 500 g với lượng tối đa 520 g và tổng tối đa 424.600 đồng, **When** cân 524 g, **Then** không tự khởi tạo khoản thu cao hơn dựa vào chấp nhận cũ. Phải xử lý điều chỉnh/xác nhận lại và nguồn hàng theo nhánh ngoại lệ.

### AC6 — Chuyển quy cách không làm đổi đơn cũ

**Given** đơn gốc đã chốt bộ hai cốc, **When** danh mục đổi sang bộ ba cốc, **Then** lượng đã hứa và căn cứ hoàn của đơn gốc vẫn theo hai cốc. Dòng đặt mới chỉ dùng quy cách mới sau khi khách được thấy điều kiện phù hợp.

### AC7 — Gửi lại không giữ, cân hay thu trùng

**Given** mã đặt R1 đã được nhận với cùng khách và cùng nội dung, **When** nhận lại R1 hoặc cùng bằng chứng cân, **Then** nối về kết quả ban đầu; không cộng thêm 3 chiếc, không xuất thêm 512 g và không tạo khoản thu thứ hai. Nếu cùng R1 nhưng nội dung đổi từ một bộ thành hai bộ, phải phát hiện xung đột thay vì sửa im lặng.

### AC8 — Hoàn phải dùng lượng đã giao và phần tiền đã chốt

**Given** L1 của ví dụ đã giao 2 cốc với 198.000 tiền hàng thực trả, **When** chấp nhận trả đúng 1 cốc, **Then** quyền hoàn là 99.000 đồng theo ca và không tác động cốc rời L2. Yêu cầu gửi lại hoặc yêu cầu khác mã nhưng trùng đúng đơn vị đã dành cho lần trả đang xử lý không được hoàn thêm cùng phần lượng.

### AC9 — Nhả dự phòng và nhận hàng trả không sinh tồn ảo

**Given** dòng cà phê giữ 520 g, thực xuất 512 g, **When** kết thúc thực hiện và nhận lại cùng thông báo, **Then** chỉ 8 g dự phòng được nhả một lần. Hàng trả 100 g chỉ trở thành khả dụng nếu đã qua điều kiện kiểm tra và phân loại được phép bán lại, không phải ngay khi gửi yêu cầu hoàn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một trường lượng không đi kèm đơn vị | Hiểu 500 g thành 500 kg hoặc hai bộ thành hai chiếc | Gắn đơn vị với mọi lượng; chuẩn hóa trước so sánh và ghi lại dạng đã chấp nhận |
| Cộng trực tiếp lượng bộ và lượng chiếc | Giữ thiếu thành phần, hứa giao vượt nguồn | Quy đổi từng dòng về lượng thành phần trước khi tổng hợp cùng nguồn |
| Tạo kho bộ độc lập dù chỉ ghép từ cốc rời | Cùng chiếc cuối được bán qua hai chào bán | Chọn mô hình bộ ghép hoặc bộ đóng sẵn, có biến động nguồn phù hợp |
| Lấy giá chiếc nhân hệ số để thay giá bộ đã công bố | Khách bị tính khác chào bán, hoàn sai giá đã mua | Tách quy đổi lượng với quy tắc giá, giữ bản giá/quy cách của dòng gốc |
| Ép lượng cân vào bước lượng khách chọn | Từ chối bằng chứng cân hợp lệ hoặc sửa lượng cân giả | Đặc tả riêng bước đặt, độ chia đo và khoảng sai số |
| Dùng lượng đã yêu cầu thay cho lượng đã giao khi hoàn | Hoàn vượt lượng hoặc dùng sai mẫu số phân bổ | Truy đúng lần giao, lượng đã thực hiện, phần đang trả và phần còn đủ điều kiện |
| Cân cả bao bì rồi tính toàn bộ theo giá hàng tịnh | Khách trả tiền hàng cho bao bì trái dữ kiện giá | Chốt rõ khối lượng tịnh, cách xác định bao bì và căn cứ định giá |
| Giữ rồi xuất đều trừ khỏi khả dụng như hai lần độc lập | Hàng thực còn nhưng bị báo hết, khó đối soát | Mô tả chuyển trạng thái của cùng phân bổ, không cộng/trừ mù theo tên sự kiện |
| Đổi hệ số quy cách trên danh mục rồi tính lại lịch sử | Đơn cũ đổi lượng cam kết và mất căn cứ hậu mãi | Giữ phiên bản điều kiện đã chốt, chỉ thay đổi đơn bằng quy trình có bằng chứng |

## Bài thực hành

### Bài 1 — Cùng nguồn, hai đơn vị bán

Kho có 9 chiếc ly vật lý, đã giữ cho đơn khác 2 chiếc, cách ly 1 chiếc. Bộ `BO-LY-3` được ghép theo đơn từ đúng 3 chiếc ly, không có thành phần hữu hạn khác. Một giỏ muốn mua 1 bộ và 2 chiếc rời; không có giữ trước cho giỏ này.

Hãy xác định lượng khả dụng, lượng cần giữ và lượng còn lại nếu giữ thành công. Sau đó xét một ca độc lập: hai yêu cầu cùng lúc, một yêu cầu mua 2 bộ và một yêu cầu mua 1 chiếc. Nêu những kết quả hợp lệ, không mặc định thứ tự ai thắng. Giải thích tại sao không được cộng “2 bộ + 1 chiếc = 3” để kiểm tồn.

### Bài 2 — Lượng chọn, lượng cân và tiền cuối

Hạt điều rời bán 320.000 đồng/kg. Khách chọn 0,750 kg; bước chọn là 50 g, lượng cân được chấp nhận trong khoảng 730–770 g, giá tính theo lượng cân tịnh. Có mã giảm 5% tiền hàng, không có ngưỡng/trần hoặc ưu đãi khác; phí giao cố định 20.000 đồng. Ca này cho giữ tối đa 770 g và chỉ thu giá cuối trong điều kiện đã chấp nhận.

Cân thực tế là 742 g. Hãy tính lượng dự phòng được nhả, tiền hàng trước và sau giảm, tổng cuối và tổng tối đa. Nêu kết quả nếu cân 778 g thay vì 742 g; không tự giả định khách chấp nhận mọi mức vượt.

### Bài 3 — Trả một phần nhưng không đổi đơn vị gốc

Một bộ gồm 4 khăn giống nhau có giá 360.000 đồng/bộ. Khách mua 1 bộ, được giảm 10% đúng dòng này và trả phí giao 25.000 đồng. Không có khoản thuế/phí khác; đã thu đủ và giao đủ 4 khăn. Chính sách giả định cho trả từng chiếc, phân bổ đều ưu đãi; không tính lại ưu đãi cho khăn giữ lại và không hoàn phí giao.

Yêu cầu T1 cho 1 khăn đã được chấp nhận, khoản hoàn đang xử lý nhưng chưa có kết quả thành công. Khách gửi lại T1, đồng thời gửi T2 muốn trả thêm 4 khăn của cùng bộ.

Hãy tính quyền hoàn của T1, số lượng tối đa còn có thể xét cho T2 và tiền thu ròng sau khi T1 hoàn thành. Mô tả kết quả cho bản gửi lại T1; phân biệt tiền đã hoàn với tiền đang được dành cho khoản hoàn chờ. Không xóa giữ phần lượng của T1 chỉ để duyệt thêm T2.

### Bài 4 — Bàn giao đơn hỗn hợp có lượng cân và hoàn lệch tiến độ

Cửa hàng giao cùng một đơn gồm L1: 1 bộ hai cốc giống nhau, giá 180.000 đồng/bộ; L2: cà phê rời 300.000 đồng/kg, khách yêu cầu 1.000 g. Cả hai dòng được giảm 10%, không ngưỡng/trần và không có khoản thuế/phí khác ngoài phí giao 20.000 đồng. Bộ ghép theo đơn từ nguồn cốc rời; đơn vị tồn cà phê là g. Bước chọn cà phê là 50 g, được cân từ 980 đến 1.020 g; giữ tối đa 1.020 g và tính tiền theo lượng tịnh thực cân trong khoảng khách đã chấp nhận.

Giữ thành công 2 cốc và 1.020 g, sau đó cân 980 g, thu đủ giá cuối và giao đủ. Chính sách cho trả từng cốc của bộ với phân bổ đều; cho trả từng gam cà phê đã giao sau khi được duyệt; không thu hồi ưu đãi còn lại, không hoàn phí giao. Yêu cầu R1 cho 1 cốc đã được chấp nhận, khoản hoàn còn chờ; R2 cho 200 g cà phê đã được chấp nhận và hoàn thành. Hàng nhận trả vào cách ly, chưa có kết quả kiểm chất lượng. Danh mục mới đổi quy cách bộ thành ba cốc nhưng không có thỏa thuận sửa đơn gốc.

Hãy bàn giao: (a) bảng lượng yêu cầu–giữ–giao và phần dự phòng nhả; (b) bảng tiền cuối, đã hoàn, còn chờ và thu ròng theo bằng chứng hiện tại; (c) lượng tối đa còn có thể xét trả của từng dòng, tính cả R1 đang mở; (d) ba tiêu chí Given–When–Then cho thông báo cân lặp, yêu cầu khác mã trùng phần cốc R1 và việc danh mục đổi quy cách. Không coi khoản còn chờ là tiền đã hoàn hoặc hàng trả là hàng sẵn bán.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Khả dụng là `9 − 2 − 1 = 6 chiếc`. Giỏ cần `1 × 3 + 2 = 5 chiếc`, còn 1 chiếc nếu giữ thành công. Ở ca tranh độc lập, 2 bộ cần 6 chiếc: nếu yêu cầu này giữ trước thì yêu cầu một chiếc không còn nguồn; nếu một chiếc được giữ trước thì còn 5, không đủ hai bộ. Không có nhánh cả hai yêu cầu đều giữ thành công vì cần tổng 7 chiếc mà chỉ có 6. Hai bộ và một chiếc không cùng đơn vị nên phép cộng 2 + 1 không có ý nghĩa kiểm tồn.

**Bài 2:** Giữ 770 g, dùng 742 g nên nhả `28 g` một lần. Tiền trước giảm là `742 / 1.000 × 320.000 = 237.440 đồng`; giảm 11.872, tiền hàng còn **225.568 đồng**. Tổng thu cuối là **245.568 đồng**. Với 770 g, tiền trước giảm 246.400, sau giảm 234.080; tổng tối đa **254.080 đồng**. 742 g vẫn có thể hợp lệ dù không là bội số 50 vì đó là lượng cân. Cân 778 g vượt khoảng đã chấp nhận và vượt nguồn tối đa đã giữ cho dòng; phải điều chỉnh hoặc xin xác nhận phương án mới cùng kiểm lại nguồn/tiền, không dùng sự đồng ý cũ để thu ngầm.

**Bài 3:** Tiền hàng thực trả là `360.000 × 90% = 324.000 đồng`, mỗi khăn được phân bổ **81.000 đồng**. Tổng đã thu 349.000 đồng. T1 có quyền hoàn 81.000 nhưng khi còn đang xử lý thì chưa ghi đã hoàn thành; phải dành 1 khăn và phần tiền đó cho nghĩa vụ T1. Gửi lại T1 nối về nghĩa vụ đang xử lý, không tạo khoản 81.000 mới. T2 chỉ còn tối đa **3 khăn** để xét theo dữ kiện, nên yêu cầu thêm 4 không được chấp nhận nguyên vẹn. Sau khi T1 hoàn thành, thu ròng là `349.000 − 81.000 = 268.000 đồng`, bằng 3 khăn giữ lại × 81.000 + 25.000 phí giao. Mã yêu cầu mới không biến cùng bộ thành thêm lượng đã giao.

**Bài 4:** Bộ của đơn gốc vẫn gồm hai cốc. Dòng cà phê giữ ba lượng riêng: yêu cầu 1.000 g, giữ 1.020 g, giao 980 g; dự phòng nhả `1.020 − 980 = 40 g` một lần. Cốc dùng 2 chiếc để đáp ứng một bộ, không trừ thêm một “bộ” khỏi cùng nguồn cốc. Bảng tiền đối chiếu:

| Thành phần | Căn cứ | Số tiền |
|---|---|---:|
| L1 sau giảm | 180.000 × 90% | 162.000 |
| L2 trước giảm | 980 / 1.000 × 300.000 | 294.000 |
| L2 sau giảm | 294.000 × 90% | 264.600 |
| Tổng đã thu | 162.000 + 264.600 + 20.000 | **446.600** |
| R1 đang chờ | 162.000 / 2 cốc × 1 cốc | **81.000** |
| R2 đã hoàn thành | 264.600 / 980 g × 200 g | **54.000** |
| Thu ròng hiện tại | 446.600 − 54.000 | **392.600** |
| Thu ròng nếu R1 cũng hoàn thành | 446.600 − 54.000 − 81.000 | **311.600** |

L1 còn tối đa 1 cốc để xét yêu cầu trả mới vì cốc của R1 đã được dành cho hồ sơ đang mở. L2 còn tối đa `980 − 200 = 780 g`; không dùng 1.000 g yêu cầu hoặc 1.020 g đã giữ làm lượng đã giao. Theo chính sách đã cho, giá trị hàng khách giữ sau cả hai khoản hoàn là `81.000 + 780 × 270 = 291.600 đồng`; cộng phí giao 20.000 bằng 311.600 đồng. Con số dự kiến này không thay thế thu ròng hiện tại khi R1 chưa hoàn thành. Hàng nhận trả vẫn cách ly, không tăng khả dụng.

Ba tiêu chí có thể kiểm thử:

1. **Given** bằng chứng cân W1 đã ghi 980 g và nhả 40 g, **When** W1 được gửi lại với cùng nội dung, **Then** chỉ còn một lần thực hiện 980 g, một lần nhả 40 g và khoản thu gốc 446.600 đồng; không xuất hoặc thu thêm.
2. **Given** R1 đã dành một cốc và 81.000 đồng cho hoàn đang chờ, **When** yêu cầu mới R3 nhắm đúng cốc đó, **Then** không dành hoặc hoàn thêm cùng phần lượng; nối về hồ sơ liên quan hoặc báo xung đột theo quy tắc, còn cốc thứ hai vẫn được xét riêng nếu đủ điều kiện.
3. **Given** đơn đã chốt bộ hai cốc, **When** danh mục mới bán bộ ba cốc, **Then** lượng giao và căn cứ R1 vẫn theo bộ hai cốc với 81.000 đồng/cốc; không sửa lịch sử hoặc dùng hệ số ba để tính lại hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bộ ghép dùng chung SKU cốc có thể có giá khác hai chiếc rời nhưng không có thêm nguồn cốc độc lập?
2. Bước chọn 50 g và độ chia cân 1 g kiểm soát hai quyết định khác nhau thế nào?
3. Vì sao giá tham chiếu “đồng/kg” để so sánh các túi đóng sẵn không tự cho phép cửa hàng thu thêm theo lượng cân thực tế?
4. Khi khoản hoàn của một phần bộ còn đang xử lý, vì sao phải kiểm cả lượng lẫn tiền đã dành cho hồ sơ đó khi xét yêu cầu mới?
5. Vì sao không thể sửa khối lượng giao để bù chênh lệch làm tròn ưu đãi một đồng?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Giá là điều kiện của chào bán, còn nguồn hàng là tài nguyên thực tế.** Lợi ích giá bộ không tạo ra cốc mới. Phải quy đổi bộ sang thành phần để giữ chung nguồn, đồng thời giữ riêng giá và phân bổ tiền của dòng bộ khi tính hoàn.
2. **Bước chọn giới hạn yêu cầu được nhận; độ chia cân giới hạn bằng chứng đo có thể ghi.** Khách yêu cầu 512 g có thể sai bước đặt, nhưng cân 512 g từ một yêu cầu 500 g vẫn có thể hợp lệ nếu nằm trong khoảng đã chấp nhận. Không ép phép đo thành bội số bước chọn để làm đẹp dữ liệu.
3. **Giá tham chiếu phục vụ so sánh, không thay đổi đơn vị bán hoặc hợp đồng định giá.** Một túi cố định có giá theo túi dù hiển thị thêm giá/kg. Chỉ chào bán và chính sách đã được khách chấp nhận mới quyết định có dùng lượng cân làm giá cuối; không suy quyền thu thêm từ nhãn giá tham chiếu.
4. **Hai yêu cầu khác mã có thể cùng nhắm vào một phần hàng và một phần giá trị đã giao.** Nếu chỉ trừ các lần hoàn thành, hồ sơ mới có thể chiếm lại lượng và tiền đang xử lý, dẫn tới hoàn vượt. Cần giới hạn còn có thể xét theo cả hai chiều mà không khóa nhầm phần hàng khác còn đủ điều kiện.
5. **Lượng là bằng chứng hàng hóa, tiền là kết quả của quy tắc tính/phân bổ.** Sửa lượng để khớp tiền làm sai giữ tồn, giao và quyền trả. Phải áp quy tắc làm tròn tiền ổn định, giữ tổng phân bổ bằng khoản giảm và giữ nguyên phép đo thực tế.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lượng của dòng đi kèm đơn vị; có quy tắc đổi về đơn vị nền trước khi so nguồn hoặc tổng hợp.
- [ ] Đơn vị bán, tồn, định giá, thực hiện và trả được phân biệt khi chúng không trùng nhau.
- [ ] Lượng tối thiểu và bước chọn được kiểm ở mọi đường gửi yêu cầu, không chỉ nút tăng/giảm trên giao diện.
- [ ] Bộ ghép có quan hệ thành phần đúng phiên bản và dùng chung nguồn; bộ đóng sẵn không bán lại thành phần đã chuyển vào bộ.
- [ ] Lượng yêu cầu, lượng giữ, lượng cân tịnh và lượng đã giao được giữ riêng, không ghi đè để che sai biệt.
- [ ] Sai số cân, độ chia đo, căn cứ giá cuối và trần tiền khách đã chấp nhận có kết quả rõ cả trong lẫn ngoài khoảng.
- [ ] Ưu đãi nêu đúng đơn vị được đếm; tổng phân bổ và tổng tiền được đối chiếu mà không sửa lượng để bù làm tròn.
- [ ] Ca tranh nguồn cuối giữa bộ và chiếc không cho tổng giữ vượt lượng thành phần khả dụng.
- [ ] Thông báo đặt/cân/giao lặp không tạo giữ, xuất, nhả dự phòng hoặc thu tiền trùng.
- [ ] Tiền hoàn truy theo giá và quy cách đã chốt, tính cả lượng và tiền của các yêu cầu hậu mãi đang mở.
- [ ] Kết quả nhận hàng trả và kết quả hoàn tiền có bằng chứng riêng; hàng cách ly không tự tăng khả dụng, khoản chờ không ghi thành đã hoàn.

## 7. Ghi nhớ khi bàn giao danh mục và quy cách

Một chào bán có đơn vị rõ phải cho phép trả lời liền mạch bốn câu hỏi: khách mua gì, kho giữ bao nhiêu, giá được tính trên đại lượng nào và hậu mãi có thể tác động phần nào. Không thể giải quyết việc này chỉ bằng một danh sách đơn vị tính dùng chung.

Với chiếc hoặc bộ, phải bảo vệ phần hàng không chia được, quan hệ thành phần và phiên bản quy cách. Với hàng cân, phải tách lượng khách chọn, lượng được giữ, lượng thực cân và phần đã giao; sai số đo và quyền thay đổi tiền phải được mô tả chứ không để người thực hiện tự quyết.

Bản chốt theo dòng nối được lượng với giá, ưu đãi và bằng chứng thực hiện sẽ giúp xử lý đúng cả chiếc cuối, yêu cầu gửi lại và trả một phần. Nếu kết quả chỉ đúng ở tổng đơn nhưng không đối soát được thành phần hoặc từng gam đã giao, quy cách bán vẫn chưa được mô tả đủ để triển khai an toàn.

## Tài liệu tham khảo

1. [Shopify Help Center — Displaying unit prices for products](https://help.shopify.com/en/manual/products/details/product-pricing/unit-pricing). Tra cứu tổng lượng, đơn vị đo và đơn vị tham chiếu khi hiển thị giá so sánh; phân biệt giá tham chiếu với giá theo đơn vị bán và chính sách chốt tiền của hàng cân.
2. [Shopify Help Center — Eligibility and considerations for using product bundles](https://help.shopify.com/en/manual/products/bundles/eligibility-and-considerations). Tra cứu lượng thành phần, khả dụng của bộ và cách xử lý trả thành phần; dùng làm ví dụ nền tảng, không thay thế quy cách bộ hoặc chính sách trả giả định của bài.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn một phần, thành phần phí và lựa chọn nhập lại tồn; đối chiếu vì sao quyết định tiền và quyết định hàng có thể được xử lý riêng.
