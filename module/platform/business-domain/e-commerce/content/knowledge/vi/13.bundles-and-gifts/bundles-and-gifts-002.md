# Xác định giá bán và thành phần của một bộ sản phẩm

> **Trọng tâm bài học:** Xác định một bộ sản phẩm bằng cấu hình đã chọn, mô hình giá và nghĩa vụ hàng trên từng thành phần, không chỉ bằng tên bộ và một giá tổng. **Nguyên tắc cốt lõi:** Một khoản tiền chỉ được cộng một lần, một đơn vị tồn chỉ được cam kết một lần và quyền hoàn phải dựa trên phân bổ lịch sử của đúng phần hàng đã bán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bộ ảo, bộ đóng sẵn và bộ tự chọn để xác định đúng đơn vị bán, lựa chọn hợp lệ và đơn vị tiêu hao tồn.
- Lập quy tắc giá cố định, phụ thu, nền xét ưu đãi và dòng nhận giảm cho một cấu hình cụ thể.
- Tính phân bổ giá bộ, giảm giá cấp giỏ và phần dư đến từng đơn vị để đối chiếu tổng phải trả và quyền hoàn.
- Xây dựng tiêu chí nghiệm thu khi bộ dùng chung tồn với hàng lẻ, nhiều khách tranh hàng cuối hoặc khách gửi lại yêu cầu.
- Kiểm chứng việc giữ cấu hình lịch sử, tách giao và trả một phần mà không tự đổi giá hay phát sinh thu/hoàn trùng.

Một bộ sản phẩm được bán như một lựa chọn, nhưng thường phải được giữ tồn, giao hàng và xử lý đổi trả theo nhiều SKU thực tế. Nếu chỉ lưu tên bộ cùng một giá tổng, hệ thống có thể hiển thị đúng ở trang sản phẩm nhưng vẫn thu sai tiền khi áp mã giảm giá, nhận đơn vượt tồn hoặc không biết hoàn bao nhiêu khi khách trả một thành phần.

Trong bài này, “bộ sản phẩm” là một đề nghị bán gồm các thành phần xác định được. Bài toán không dừng ở việc cộng giá. Cần nối được bốn câu trả lời: khách mua đúng những gì, phải trả bao nhiêu, kho phải dành những đơn vị nào và quyền hoàn tiền nằm ở đâu. Các tình huống và số tiền dưới đây là dữ liệu giả định phục vụ học tập; chính sách của cửa hàng phải được chốt rõ thay vì mặc nhiên coi một cách xử lý là quy tắc chung của mọi sàn.

## 1. Nhìn bộ sản phẩm như một cam kết thương mại

### 1.1. Một tên bán hàng chưa đủ xác định thành phần

“Bộ chăm sóc tại nhà” có thể chỉ là tên giới thiệu ba sản phẩm liên quan. Cũng tên đó có thể là một bộ đóng hộp có SKU riêng, hoặc một combo ảo được kho nhặt từ ba SKU đang bán lẻ. Ba cách tổ chức này dẫn đến các nghĩa vụ khác nhau.

| Cách bán | Khách đang chấp nhận điều gì? | Điểm cần xác định trước khi tính giá |
|---|---|---|
| Gợi ý mua cùng | Các dòng độc lập, có thể bỏ từng dòng | Việc mua cùng có tạo quyền giảm giá không? |
| Bộ cố định | Một thành phần và định lượng đã định sẵn | Thành phần nào bắt buộc, được bán hoặc trả tách không? |
| Bộ tự chọn | Một cấu hình hợp lệ do khách chọn | Mỗi nhóm chọn bao nhiêu, biến thể nào làm tăng giá? |
| Bộ đóng gói sẵn | Một đơn vị tồn kho riêng đại diện hàng đã đóng bộ | Kho xuất SKU bộ hay xuất các SKU con? |
| Sản phẩm chính kèm quà | Một quyền mua và một quyền nhận lợi ích kèm điều kiện | Quà có giá phải trả bằng 0 hay khách phải trả thêm? |

Không gắn nhãn “quà” cho một món có tính tiền chỉ vì muốn trình bày hấp dẫn. Không gắn nhãn “combo” rồi để hệ thống tự suy ra rằng mọi dòng đều được hưởng cùng mức giảm. Tên hiển thị, cấu trúc hàng và cách tính tiền là ba phần liên quan nhưng không thay thế nhau.

### 1.2. Phân biệt bộ thương mại với đơn vị xuất kho

Một combo ảo gồm 2 chai A và 1 túi B có thể không có hàng tồn riêng. Khả năng bán của nó phụ thuộc vào A và B. Ngược lại, một hộp đã đóng sẵn có mã KIT-PACK có thể được quản lý như một đơn vị kho; danh sách A, B trong hộp mô tả nội dung, không đồng nghĩa tự động trừ thêm tồn A, B khi xuất KIT-PACK.

Phải chọn một cách ghi nhận tiêu hao tồn phù hợp với quy trình kho:

- **Bộ ảo:** bán một bộ, giữ và xuất số lượng của từng SKU thành phần.
- **Bộ đóng sẵn:** bán một bộ, giữ và xuất SKU đóng sẵn. Hoạt động đóng bộ trước đó chịu trách nhiệm chuyển tồn thành phần sang tồn bộ.
- **Có thể tháo/đóng bộ theo đơn:** cần nghiệp vụ chuyển đổi tồn riêng. Không được vừa trừ bộ, vừa trừ các thành phần cho cùng một lần xuất.

Trong các ví dụ chính, bộ là **combo ảo**, thành phần lấy từ cùng một người bán và cùng nguồn tồn được phép phục vụ đơn.

## 2. Mô tả thành phần đủ chính xác để khách chọn và kho thực hiện

### 2.1. Định danh bộ, phiên bản và cấu hình đã chọn

Cần phân biệt ba khái niệm:

1. **Mã bộ:** nhận diện đề nghị bán, chẳng hạn KIT-AB.
2. **Phiên bản thành phần:** V3 quy định 2 A và 1 B. V4 có thể đổi thành 1 A và 1 B.
3. **Cấu hình khách chọn:** với bộ tự chọn, ghi đúng các lựa chọn trong những nhóm mà phiên bản đó cho phép.

Nếu chỉ lưu KIT-AB, đơn cũ có thể bị hiểu lại theo V4 sau khi cửa hàng đổi cấu hình. Vì vậy, đơn được chấp nhận phải giữ ảnh chụp thành phần, số lượng, biến thể và điều kiện giá đã chốt. Mã tham chiếu giúp truy vết; ảnh chụp giúp thực hiện cam kết khi dữ liệu danh mục thay đổi.

Một dòng thành phần tối thiểu phải giải được các câu hỏi sau:

| Dữ liệu nghiệp vụ | Ví dụ | Vì sao cần |
|---|---|---|
| Mã vai trò thành phần | MAIN-A, ACCESSORY-B | Phân biệt vị trí khi cùng SKU xuất hiện ở nhiều vai trò |
| SKU thực tế và biến thể | A-500ML, màu trắng | Chọn đúng hàng, không chỉ đúng tên sản phẩm |
| Đề nghị bán/người bán | A do S1 bán | Cùng SKU không có nghĩa cùng giá, chủ thể bán hoặc kho |
| Đơn vị tính | Chai, túi, chiếc | Không nhầm một chai với một thùng |
| Số lượng trên một bộ | 2 A, 1 B | Tính lượng cần giữ cho nhiều bộ |
| Tính bắt buộc | Bắt buộc hoặc tùy chọn | Xác định bộ thiếu thành phần có còn hợp lệ không |
| Nhóm lựa chọn và giới hạn | Chọn đúng 1 trong B, B2 | Không để vừa thiếu vừa chọn thừa |
| Quy tắc phụ thu | B2 cộng thêm 20.000đ/bộ | Tách giá sản phẩm thay thế khỏi khoản tăng phải trả |
| Cách đáp ứng tồn | Dùng tồn SKU con | Tránh ghi giảm tồn hai lần |

Đối với bộ có sản phẩm kích cỡ hoặc màu sắc khác nhau, “một áo bất kỳ” không đủ để chấp nhận đặt hàng nếu kho cần biết chính xác SKU mới giữ được tồn. Cấu hình chưa đủ lựa chọn chỉ là một bản nháp, chưa phải bộ có thể mua.

### 2.2. Quy tắc cho bộ tự chọn

Ví dụ bộ gồm:

- Nhóm nền: đúng 2 chai A, không đổi.
- Nhóm phụ kiện: chọn đúng 1 trong B hoặc B2.
- Nhóm bổ sung: chọn từ 0 đến 2 chiếc C, mỗi chiếc cộng thêm mức giá đã công bố.

Một cấu hình hợp lệ cần thỏa đồng thời giới hạn nhóm, số lượng từng SKU, điều kiện tương thích và điều kiện bán của người bán. Chọn B và B2 cùng lúc là không hợp lệ dù hai món đều còn hàng. Chọn 2 C không được hiểu thành 2 bộ. Chuyển từ B sang B2 phải thay lựa chọn trong cùng nhóm, không thêm một dòng B2 mà giữ nguyên B một cách vô hình.

Các khoản tính tiền phải nói rõ áp dụng **trên một bộ** hay **trên từng đơn vị bổ sung**. Với 3 bộ cùng chọn B2, phụ thu 20.000đ/bộ tạo thêm 60.000đ. Nếu mỗi bộ chọn 2 C thì tổng nhu cầu C là 6, không phải 2.

### 2.3. Khi một SKU xuất hiện nhiều lần

Giả sử một bộ có vai trò “chai sử dụng chính” cần 2 A và vai trò “chai mang theo” cần 1 A, cùng SKU và cùng đơn vị kho. Nhu cầu thực tế là 3 A/bộ. Kiểm tra riêng từng vai trò trên cùng số tồn sẽ đếm khả năng đáp ứng hai lần.

Cần giữ cả hai góc nhìn:

- Cấu trúc vai trò để giải thích cho khách và kiểm tra lựa chọn.
- Nhu cầu đã gộp theo SKU, nguồn tồn và đơn vị tính để kiểm tra, giữ và xuất hàng.

Nếu cho phép bộ chứa bộ khác, việc quy về nhu cầu SKU cuối cùng phải rõ phiên bản và hệ số nhân, không có vòng lặp. Một đơn vị vật lý chỉ được tính tiêu hao một lần. Không nên mở bán cấu hình lồng nhau khi hệ thống chưa giải được quy tắc này.

## 3. Chọn mô hình giá thay vì để giá phát sinh ngầm

### 3.1. Ba mô hình phổ biến

| Mô hình | Cách hiểu | Ví dụ | Rủi ro phải khóa |
|---|---|---|---|
| Giá bộ cố định | Giá bán xuất phát từ cấu hình bộ | KIT-AB có giá 900.000đ | Không cộng lại giá bán lẻ thành phần vào giá bộ |
| Tổng giá lựa chọn | Cộng các đơn vị thực tế được chọn | 2 A và 1 B bằng tổng giá hiện hành của chúng | Thay lựa chọn có thể đổi giá; phải xác định thời điểm chốt |
| Tổng giá rồi giảm theo quy tắc | Tính giá nền thành phần, sau đó áp ưu đãi bộ | Giảm 10% trên các thành phần đủ điều kiện | Phân biệt giảm nội bộ bộ với mã giảm cả giỏ |

Một bộ có thể có giá nền cố định và phụ thu theo lựa chọn. Điều đó không làm nó thành mô hình “cộng toàn bộ giá lẻ”. Chẳng hạn KIT-AB có giá 900.000đ; đổi B sang B2 có phụ thu 20.000đ. Tổng mới là 920.000đ, **không phải** 900.000đ cộng 420.000đ là giá tham chiếu của B2.

Với mô hình tổng giá rồi giảm, cần chỉ rõ món nào được đưa vào nền giảm. Một phụ kiện ngoài danh sách có thể làm tăng số tiền giỏ nhưng không được hưởng phần trăm giảm dành cho bộ. Không dùng tên nhóm giao diện làm căn cứ duy nhất để xác định quyền lợi.

### 3.2. Ngữ cảnh áp dụng giá

Giá không chỉ có một con số. Quy tắc phải xác định được:

- Đồng tiền và đơn vị nhỏ nhất được lưu/tính.
- Giá theo kênh, người bán, nhóm khách hoặc khu vực nào.
- Khoảng hiệu lực và sự kiện làm giá được chốt.
- Giá đã bao gồm hay chưa bao gồm phần thuế phải trình bày.
- Phụ thu có cộng trước hay sau ưu đãi nào.
- Thay số lượng bộ có kích hoạt bậc giá không.
- Thành phần không khả dụng có làm cả bộ ngừng bán hay mở một lựa chọn khác.

Không cần đưa mọi trường hợp vào một công thức duy nhất. Điều quan trọng là một cấu hình và một ngữ cảnh mua hợp lệ chỉ cho ra một kết quả có thể giải thích được. Giá ở trang giới thiệu có thể là giá “từ”, nhưng trước khi khách xác nhận mua phải có giá đúng với cấu hình cụ thể.

### 3.3. Giá tham chiếu không phải khoản thu thứ hai

Giá lẻ tham chiếu thường phục vụ so sánh hoặc làm trọng số phân bổ. Nó không tự động trở thành khoản phải thu của từng thành phần sau khi đã tính giá bộ.

Ví dụ 2 A có giá tham chiếu tổng 600.000đ, B có giá tham chiếu 400.000đ. Tổng tham chiếu 1.000.000đ và giá bộ 900.000đ tạo chênh lệch 100.000đ trong tình huống này. Tuy nhiên, bảng tham chiếu không tự chứng minh các SKU luôn được bán lẻ tại mức giá đó; cũng không thay thế việc kiểm tra cách công bố ưu đãi của đơn vị kinh doanh.

Đối với phân tích đơn hàng, cần ghi rõ giá trị nào là tham chiếu, giá trị nào là giá bán và giá trị nào là số tiền đã phân bổ. Giao diện nên tránh đặt cả ba dưới cùng nhãn “đơn giá”.

## 4. Tách dòng thương mại khỏi sổ tiền của thành phần

### 4.1. Một khoản phải trả chỉ được cộng một lần

Có hai cách tổ chức hợp lệ nếu được thực hiện nhất quán:

- Dòng cha giữ số tiền thu của bộ; dòng con giữ cấu trúc thực hiện và phần phân bổ phục vụ đối soát, không cộng lại vào tổng.
- Dòng cha chỉ nhóm hiển thị; các dòng con giữ số tiền thu sau phân bổ và được cộng vào tổng.

Không được lấy tổng cả dòng cha lẫn các dòng con. Khi xuất dữ liệu sang thanh toán, báo cáo hoặc hệ thống xử lý trả hàng, vai trò tiền tệ của từng dòng phải đi theo dữ liệu, không dựa vào suy đoán rằng “dòng có cha thì bỏ qua”.

Các quan hệ cần giữ được:

```text
Tiền hàng của bộ sau mọi giảm giá
    = tổng tiền hàng đã phân bổ cho các thành phần của bộ

Tổng tiền hàng của đơn
    = tổng tiền hàng các dòng chịu tiền, mỗi khoản chỉ tính một lần

Tổng khách phải trả
    = tiền hàng sau giảm + các khoản phí phải thu + thuế tách riêng nếu có
      - các khoản giảm được áp dụng ngoài tiền hàng theo chính sách
```

Đây là quan hệ đối chiếu, không phải yêu cầu mọi cửa hàng có cùng cách tách thuế/phí. Trong ví dụ tính toán chính, giá tiền hàng không tách thuế thêm và phí vận chuyển được trình bày riêng.

### 4.2. Vì sao bộ cố định vẫn cần phân bổ tiền

Dù khách mua “một bộ”, cửa hàng có thể phải:

- Hủy một thành phần trước khi giao theo phương án khách đồng ý.
- Cho trả riêng một thành phần sau khi nhận hàng.
- Giao nhiều kiện, theo dõi phần chưa hoàn thành.
- Đối soát giảm giá và nghĩa vụ tiền trên từng dòng hàng.

Không có phân bổ, hai nhân viên có thể cùng nhận một yêu cầu trả B nhưng đưa ra hai số hoàn khác nhau: giá lẻ của B hoặc một phần ba giá bộ. Cả hai đều thiếu căn cứ nếu chính sách đã chốt một phương pháp khác.

Phương pháp phân bổ phải được chốt ở cấp nghiệp vụ. Ví dụ: theo tỷ trọng giá tham chiếu tại thời điểm chốt; theo mức giá thành phần đã thỏa thuận; hoặc một bảng phân bổ riêng của bộ. Trọng số cần hợp lệ và không âm. Nếu mọi trọng số bằng 0, phải có quy tắc dự phòng được phê duyệt hoặc từ chối chốt giá; không chia ngầm cho 0 hay tự gán hết tiền cho món đầu tiên.

Giá vốn là một khái niệm khác. Dùng giá vốn làm trọng số có thể là lựa chọn nội bộ, nhưng không được vô tình thay bằng giá vốn chỉ vì hệ thống đang có sẵn trường này. Kết quả phân bổ tác động trực tiếp đến quyền lợi hoàn tiền nên phải nhất quán với chính sách đã công bố.

### 4.3. Đơn vị tiền nhỏ nhất và phần dư

Giả sử tiền lưu theo đồng nguyên. Khi phân bổ một khoản giảm, phép chia có thể tạo phần lẻ. Một cách xác định được kết quả là:

1. Tính tỷ trọng chính xác cho các dòng đủ điều kiện.
2. Lấy phần nguyên xuống của từng phần giảm.
3. Lấy khoản giảm cần chia trừ tổng đã lấy để biết còn bao nhiêu đồng.
4. Phân từng đồng còn lại theo phần dư lớn nhất; nếu bằng nhau dùng thứ tự ổn định đã quy định.

Cần bảo đảm khoản giảm không vượt số tiền đủ điều kiện của dòng. Nếu có mức trần theo dòng, phải phân phần còn lại sang các dòng còn khả năng nhận giảm theo quy tắc đã chốt; không để tiền dòng âm.

Dữ liệu đã chốt phải lưu kết quả phân bổ thực tế. Lúc hoàn tiền, không chạy lại tỷ trọng bằng giá tham chiếu hiện tại. Một thay đổi nhỏ ở giá danh mục không được làm đổi số tiền của đơn lịch sử.

## 5. Xác định quyền dùng ưu đãi trên đúng nền tiền

### 5.1. Tách ba câu hỏi hay bị trộn lẫn

Với mỗi ưu đãi, cần chỉ ra:

- **Điều kiện xét:** giỏ, bộ hay dòng nào được dùng để kiểm tra ngưỡng?
- **Đối tượng nhận:** giảm cho bộ, thành phần đủ điều kiện, hay một dòng ngoài bộ?
- **Nền phân bổ:** số tiền trước hay sau khoản giảm nào được dùng làm trọng số?

Một bộ có thể giúp giỏ đạt ngưỡng nhưng không được nhận mã giảm; hoặc bộ được nhận giảm trong khi món quà bằng 0 không đóng góp vào ngưỡng. Những lựa chọn này đều phải thể hiện thành quy tắc, không thể chỉ ghi “áp dụng cho combo”.

Bảng quy tắc nhỏ sau minh họa một chính sách giả định:

| Khoản | Tham gia xét ngưỡng mã giảm? | Nhận phần giảm của mã? |
|---|---:|---:|
| KIT-AB sau giảm nội bộ bộ | Có | Có |
| Phụ kiện C mua độc lập | Có | Có |
| Phí vận chuyển | Không | Không |
| Quà có giá phải trả bằng 0 | Không | Không |

“Không nhận mã” không đồng nghĩa “không tính vào ngưỡng”. Phải xác định riêng hai cột này cho đúng chương trình.

### 5.2. Thứ tự tính tiền phải có nghĩa nghiệp vụ

Một chuỗi có thể dùng trong tình huống bài học:

```text
Xác nhận cấu hình → giá bộ/phụ thu hợp lệ → giảm nội bộ bộ
→ xét ngưỡng mã ở cấp giỏ → phân bổ giảm cấp giỏ
→ tính các khoản phí theo chính sách → chốt số phải trả
```

Không được đồng thời gọi 900.000đ là giá bán cố định và tiếp tục trừ 100.000đ “giảm combo” lần nữa nếu 900.000đ đã là kết quả giảm từ tham chiếu 1.000.000đ. Tương tự, không dùng giá tham chiếu 1.000.000đ để xét ngưỡng nếu chính sách nói phải xét sau giảm nội bộ bộ.

### 5.3. Giá bằng 0 khác với chưa xác định được giá

Một thành phần có thể được phân bổ 0đ do chính sách, hoặc là quà thực sự bằng 0đ. Dữ liệu vẫn cần SKU, số lượng và nguyên nhân không thu tiền để giữ tồn và xử lý quyền nhận hàng.

Ngược lại, thiếu nguồn giá, sai đồng tiền hoặc không tìm được cấu hình giá là lỗi xác định giá, không phải quyền nhận miễn phí. Bộ có một thành phần chưa có giá không được mặc nhiên tiếp tục với giá 0 để “đủ màn hình”.

Nếu bộ có thành phần khác cách tính thuế hoặc khác chủ thể bán, cần bổ sung quy tắc tách khoản thu và phân bổ theo quy định áp dụng. Không suy rằng một giá bộ chung cho phép dồn mọi nghĩa vụ vào một dòng bất kỳ. Bài này không đưa ra mức thuế hay hướng dẫn pháp lý; ví dụ số học chỉ dùng một người bán, một đồng tiền và không tách thuế thêm.

## 6. Ví dụ hoàn chỉnh: từ cấu hình bộ đến số phải trả

### 6.1. Dữ kiện đã chốt

Cửa hàng Mộc bán bộ ảo KIT-AB phiên bản V3. Tất cả hàng do người bán S1 cung cấp, cùng nguồn tồn phục vụ đơn. Tiền được tính theo đồng nguyên, không cộng thêm thuế trong phép tính sau.

| Mục | Số lượng | Giá tham chiếu mỗi đơn vị | Tổng tham chiếu |
|---|---:|---:|---:|
| A trong một bộ | 2 | 300.000đ | 600.000đ |
| B trong một bộ | 1 | 400.000đ | 400.000đ |
| Tổng thành phần bộ | | | 1.000.000đ |

Các điều kiện khác:

- Giá bán cố định một KIT-AB là **900.000đ**.
- Phân bổ giá và giảm giá nội bộ bộ theo tỷ trọng tham chiếu A:B là 600.000:400.000.
- Khách mua **1 KIT-AB và 1 C độc lập**, C giá 200.000đ.
- Mã giảm cấp giỏ giảm 100.000đ khi tiền hàng sau giảm nội bộ bộ, trước mã cấp giỏ, đạt ít nhất 1.000.000đ.
- Cả bộ và C đều được nhận mã; phân bổ theo tiền hàng trước mã.
- Phần giảm của bộ tiếp tục được chia cho A và B theo số tiền sau giảm nội bộ bộ.
- Làm tròn khoản giảm bằng phương pháp phần dư lớn nhất; khóa thứ tự giải quyết hòa theo mã dòng ổn định.
- Phí vận chuyển là 30.000đ, không nhận giảm của mã. Trong tình huống trả hàng sau giao thành công, chính sách giả định giữ nguyên phí này.

### 6.2. Bước 1: phân bổ giá bán của bộ

Giảm nội bộ bộ là 1.000.000 − 900.000 = 100.000đ. A nhận 60% và B nhận 40% khoản giảm.

| Dòng thành phần | Trước giảm nội bộ | Giảm nội bộ | Sau giảm nội bộ |
|---|---:|---:|---:|
| 2 A | 600.000đ | 60.000đ | 540.000đ |
| 1 B | 400.000đ | 40.000đ | 360.000đ |
| Tổng bộ | 1.000.000đ | 100.000đ | 900.000đ |

540.000đ và 360.000đ là phần tiền của bộ được gán cho các thành phần, không phải một khoản cộng thêm ngoài 900.000đ.

### 6.3. Bước 2: xét ngưỡng và phân bổ mã cấp giỏ

Tiền xét ngưỡng là 900.000 + 200.000 = **1.100.000đ**, đủ điều kiện. Không đưa phí vận chuyển 30.000đ vào phép xét.

Phần giảm chưa làm tròn:

```text
KIT-AB: 100.000 × 900.000 / 1.100.000 = 81.818 + 2/11đ
C:      100.000 × 200.000 / 1.100.000 = 18.181 + 9/11đ
```

Lấy phần nguyên được 99.999đ. C có phần dư lớn hơn, nhận 1đ còn lại.

| Dòng thương mại | Trước mã cấp giỏ | Giảm được phân bổ | Sau mã cấp giỏ |
|---|---:|---:|---:|
| KIT-AB | 900.000đ | 81.818đ | 818.182đ |
| C | 200.000đ | 18.182đ | 181.818đ |
| Tổng tiền hàng | 1.100.000đ | 100.000đ | 1.000.000đ |

Mã giảm không “ăn mất” hoặc sinh thêm 1đ. Tổng phần giảm phải đúng 100.000đ, không chỉ xấp xỉ đúng trên màn hình.

### 6.4. Bước 3: đưa phần giảm của bộ về thành phần

Phần giảm cấp giỏ dành cho bộ là 81.818đ. Dùng tỷ trọng 540.000:360.000:

```text
2 A: 81.818 × 540.000 / 900.000 = 49.090,8đ
1 B: 81.818 × 360.000 / 900.000 = 32.727,2đ
```

Sau lấy phần nguyên, còn 1đ. Dòng 2 A nhận đồng còn lại vì có phần dư lớn hơn.

| Thành phần | Sau giảm nội bộ | Giảm cấp giỏ | Tiền hàng cuối cùng |
|---|---:|---:|---:|
| 2 A | 540.000đ | 49.091đ | 490.909đ |
| 1 B | 360.000đ | 32.727đ | 327.273đ |
| Tổng bộ | 900.000đ | 81.818đ | 818.182đ |

Nếu cho phép trả từng chai A, tiếp tục chia 490.909đ thành hai phần tiền đơn vị ổn định: A-1 là **245.455đ**, A-2 là **245.454đ**. Đây là vị trí phân bổ tiền của hai đơn vị giống nhau, không bắt buộc chai hàng có số sê-ri tương ứng. Khi nhận trả một chai không phân biệt được, chính sách chọn vị trí còn quyền hoàn phải xác định được và áp dụng nhất quán.

Không hoàn “đơn giá trung bình làm tròn 245.455đ” hai lần, vì như vậy tổng A được hoàn sẽ thành 490.910đ, cao hơn phần tiền A thực có 1đ.

### 6.5. Bước 4: đối chiếu số phải trả

```text
Tiền hàng cuối cùng = 490.909 + 327.273 + 181.818 = 1.000.000đ
Phí vận chuyển      = 30.000đ
Khách phải trả      = 1.030.000đ
```

Nếu giao diện hiện dòng bộ 818.182đ và mở rộng ra A, B, các dòng con phải được thể hiện như phân tích của dòng bộ. Không cộng 818.182đ thêm lần nữa vào tổng đã cộng A và B.

Cần lưu được chuỗi từ tham chiếu đến giá bộ, giảm cấp giỏ, phân bổ cuối và phí. Chỉ lưu “discount = 200.000đ” ở cấp đơn sẽ không đủ giải thích 100.000đ giảm nội bộ bộ và 100.000đ mã giỏ thuộc về những phần hàng nào.

### 6.6. Sản phẩm đầu ra: đặc tả chấp nhận một bộ đã bán

Bộ quy tắc sau nối các bước tính tiền trên với giữ hàng, giao và hoàn tiền. Đây là sản phẩm đặc tả cho tình huống Mộc, không phải chính sách mặc định của các nền tảng được dẫn ở cuối bài.

**Phạm vi đã chốt:** một người bán S1, một nguồn tồn, VND nguyên, bộ ảo V3, chỉ chấp nhận toàn bộ giỏ khi giữ đủ hàng. Gọi ý định mua là I-MOC-01; trước khi nhận đơn có A = 3, B = 2, C = 1. Ở thiết kế mẫu này, chỉ yêu cầu thu tiền sau khi đã cam kết đủ hàng. Trong nhánh thành công, giữ hàng còn hiệu lực khi thanh toán được xác nhận; sau đó các thành phần được xuất và giao đủ theo nghĩa vụ đã chốt. Trả thành phần được phép, giữ ưu đãi của phần còn lại và không hoàn phí 30.000đ sau giao thành công.

| Thành phần của đặc tả | Giá trị hoặc quy tắc nghiệm thu |
|---|---|
| Cam kết thương mại | 1 KIT-AB/V3 = 2 A + 1 B, kèm 1 C mua độc lập; không cho tự thay B bằng B2 |
| Nền giá và ưu đãi | Bộ 900.000đ, C 200.000đ; xét ngưỡng trên 1.100.000đ; giảm giỏ 100.000đ; phí riêng 30.000đ |
| Dòng được cộng vào tiền hàng | A-1 = 245.455đ, A-2 = 245.454đ, B = 327.273đ, C = 181.818đ; dòng cha chỉ nhóm hiển thị |
| Tổng chốt | Tiền hàng 1.000.000đ; phải trả 1.030.000đ; mọi dòng thuộc cùng ảnh chụp giá đã xác nhận |
| Nghĩa vụ tồn | Giữ 2 A + 1 B + 1 C; khả dụng sau giữ là A = 1, B = 1, C = 0; không tạo thêm tồn cho KIT-AB |
| Dấu vết tối thiểu | I-MOC-01 gắn nội dung đã xác nhận, mã đơn duy nhất, phiên bản và ảnh chụp lựa chọn/giá, phân bổ từng cấp, giữ hàng, trạng thái giao và sổ quyền hoàn |
| Quyền hoàn tiền hàng | Quyền gốc của vị trí bằng phần tiền lịch sử đã phân bổ cho đơn vị được chấp nhận trả; tổng đang hoàn còn hiệu lực và hoàn thành công không vượt quyền gốc. Quyền còn có thể dành cho yêu cầu mới bằng quyền gốc trừ hai khoản đó |

**Chuỗi Given–When–Then để nghiệm thu đầu-cuối:** mỗi hàng dùng kết quả của hàng trước trên nhánh thành công; hai hàng ngoại lệ cuối là các nhánh độc lập, không cộng dồn tồn với nhánh chính.

| Mã | Given — dữ kiện và trạng thái | When — sự kiện | Then — kết quả quan sát được |
|---|---|---|---|
| M1 | Giỏ có 1 KIT-AB/V3 và 1 C, giá/ưu đãi như trên | Khách xác nhận I-MOC-01 | Chốt cấu hình 2 A + 1 B và C, tổng 1.030.000đ; phần mã của bộ 81.818đ và của C 18.182đ |
| M2 | I-MOC-01 chưa được chấp nhận; còn A = 3, B = 2, C = 1 | Cam kết đủ hàng thành công | Một đơn giữ 2 A + 1 B + 1 C, khả dụng còn 1/1/0; lưu ảnh chụp và phân bổ nêu trên |
| M3 | Đơn M2 đã giữ đủ, thanh toán còn chờ; nội dung không đổi | Khách gửi lại I-MOC-01 rồi thanh toán xác nhận đủ 1.030.000đ | Trả cùng đơn; không giữ hay thu thêm; chỉ cập nhật nghĩa vụ tiền theo một giao dịch đã được xác nhận, không nhân theo số lần nhận thông báo |
| M4 | Thanh toán thành công, đang thực hiện đơn | Giao 2 A trước rồi giao B và C sau | Sau kiện đầu vẫn còn nợ B/C; chỉ khi giao đủ mới hoàn tất nghĩa vụ giao; không mất giá bộ do tách kiện |
| M5 | Khách nhận đủ và được chấp nhận trả A-1 | Yêu cầu hoàn tiền được tạo rồi xác nhận thành công | Dành rồi hoàn đúng 245.455đ, giữ lại 784.545đ gồm phí; gửi lại yêu cầu hay thông báo không hoàn thêm; tồn chỉ được phép bán lại sau kiểm tra hàng nhận về |
| E1 | Nhánh độc lập: tồn chỉ còn A = 2, B = 1, C = 1; hai ý định cùng muốn giỏ trên | Hai yêu cầu cạnh tranh cam kết hàng | Tối đa một giỏ giữ đủ; giỏ còn lại không được báo thành công toàn bộ, không thu cho một cam kết chưa hình thành và phải giải phóng mọi phần giữ tạm không còn hiệu lực |
| E2 | Nhánh độc lập: I-MOC-01 đã chấp nhận với B | Yêu cầu dùng lại I-MOC-01 nhưng gửi B2, hoặc danh mục chuyển V4 | Nội dung mới bị báo xung đột; V4 không sửa đơn cũ; thay thế chỉ diễn ra qua phương án được khách xác nhận và kiểm tra lại tiền/tồn |

### 6.7. Vì sao chọn thiết kế này và xử lý ngoại lệ thế nào?

1. **Giữ cả dòng bộ lẫn phân bổ đơn vị:** dòng bộ mô tả lựa chọn mua, còn các vị trí tiền xác định quyền hoàn. Đặt cờ dòng chịu tiền trong đặc tả để cùng một báo cáo không cộng cả cha lẫn con.
2. **Lưu kết quả làm tròn thay vì chỉ công thức:** A-1/A-2 chênh 1đ là có chủ đích. Lưu vị trí và phần tiền giúp hai lần trả cộng đúng 490.909đ, kể cả khi giá tham chiếu A sau này thay đổi.
3. **Gộp nhu cầu SKU trước khi cam kết:** KIT-AB không có một kho ảo độc lập với A, B. Gộp cả C lẻ giúp quy tắc chấp nhận toàn giỏ không bỏ sót món ngoài bộ khi các khách cạnh tranh tồn.
4. **Tách ý định mua, giữ hàng, tiền và giao:** cùng một yêu cầu gửi lại không phải một lần mua mới; tiền đã thu không chứng minh còn hàng; giao một kiện không chứng minh giao đủ bộ. Vì vậy mỗi sự kiện phải cập nhật đúng nghĩa vụ và chỉ một lần.

**Ngoại lệ thanh toán đến muộn:** nếu giữ hàng đã hết hiệu lực và phần tồn đã được bán cho người khác, không biến thanh toán thành công muộn thành quyền lấy lại hàng đó. Đưa đơn vào trạng thái cần xử lý/đối soát, kiểm tra khả năng cam kết lại đúng cấu hình hoặc đưa ra phương án hủy và giải quyết tiền theo điều kiện đã chốt; không báo đã hoàn khi mới có yêu cầu hoàn. Thời hạn xử lý và nơi khách theo dõi phải được ghi trong quy tắc vận hành, không để trạng thái chờ vô hạn. Nhánh này không thay đổi các con số phân bổ của đơn gốc.

## 7. Xác định khả năng bán và lượng phải giữ từ thành phần

### 7.1. Công suất bộ chỉ là kết quả của một ảnh chụp tồn

Với một nguồn tồn và cấu hình cố định, nếu bộ cần qᵢ đơn vị SKU i, khả năng lập bộ tại thời điểm kiểm tra là giá trị nhỏ nhất của phần nguyên tồn khả dụng chia qᵢ. Tồn khả dụng ở đây đã loại lượng không được phép hứa bán cho giỏ đang xét.

Ví dụ kho có A = 3, B = 2:

```text
Theo A: floor(3 / 2) = 1 bộ
Theo B: floor(2 / 1) = 2 bộ
Khả năng đáp ứng KIT-AB tại lúc kiểm tra = 1 bộ
```

Không lấy 3 + 2 = 5 rồi kết luận bán được 5 bộ. Không lấy tồn A chia cho số loại thành phần. Khi một SKU nằm ở nhiều vai trò trong bộ, phải gộp nhu cầu cùng SKU trước khi chia.

Con số “còn 1 bộ” trên màn hình chưa phải cam kết giữ hàng. Một khách mua lẻ A hoặc một bộ khác dùng A có thể cạnh tranh cùng nguồn tồn trước khi yêu cầu này được chấp nhận.

### 7.2. Bộ và hàng lẻ chia sẻ cùng nghĩa vụ tồn

Ở tình huống chính, trước nhận đơn kho có A = 3, B = 2, C = 1. Chấp nhận đơn 1 KIT-AB + 1 C phải dành đồng thời:

| SKU | Nhu cầu của đơn | Khả dụng trước giữ | Khả dụng sau giữ |
|---|---:|---:|---:|
| A | 2 | 3 | 1 |
| B | 1 | 2 | 1 |
| C | 1 | 1 | 0 |

Khách thứ hai muốn mua một KIT-AB không thể được chấp nhận từ phần tồn còn lại vì chỉ còn 1 A. Việc còn B không làm bộ trở nên đầy đủ. Một khách mua lẻ 1 A có thể vẫn được đáp ứng nếu không có ràng buộc khác.

Cần nghiệm thu theo tổng giữ hàng của **mọi kênh và hình thức bán cùng dùng nguồn tồn**, không chỉ trong danh sách các combo. Nếu bộ và hàng lẻ dùng hai con số độc lập nhưng đại diện cùng hàng vật lý, hệ thống sẽ tạo lời hứa trùng nhau.

### 7.3. Cam kết đủ bộ, không tạo đơn thành công nửa vời

Nếu chính sách chỉ bán bộ đầy đủ, việc chấp nhận phải có kết quả nghiệp vụ rõ:

- Đủ các thành phần: ghi nhận toàn bộ nghĩa vụ cần đáp ứng.
- Không đủ một thành phần: không để khách nhận thông báo đã mua thành công toàn bộ bộ. Phần giữ tạm của các thành phần khác phải được giải phóng khi yêu cầu thất bại, không trở thành giữ hàng mồ côi.

Đây là yêu cầu nhất quán của nghiệp vụ; cách khóa, giao dịch hay phối hợp giữa các dịch vụ là quyết định triển khai. Không cần giả định tất cả diễn ra trong một cơ sở dữ liệu, nhưng phải xác định trạng thái xử lý tạm, giới hạn chờ và kết quả khách được nhìn thấy.

Nếu cho phép đặt trước, giao thiếu hoặc tách một thành phần thành đơn riêng, đó phải là phương án được công bố và được khách chấp nhận. Không tự đổi “một bộ đủ hàng” thành “A giao ngay, B chưa biết lúc nào có” sau khi thanh toán mà vẫn coi là cùng cam kết ban đầu.

## 8. Chốt cấu hình và giá ở thời điểm nào?

### 8.1. Từ giỏ nháp đến đơn đã được chấp nhận

Một cấu hình trong giỏ có thể cần định giá lại khi khách đổi lựa chọn, số lượng, địa chỉ làm đổi điều kiện phục vụ hoặc khi ưu đãi hết hiệu lực. Cần phân biệt:

| Giai đoạn | Được thay đổi gì? | Khách cần biết gì? |
|---|---|---|
| Xem bộ | Giá giới thiệu có thể phụ thuộc cấu hình | Giá “từ” hoặc cấu hình đang dùng để minh họa |
| Giỏ chưa chốt | Có thể kiểm tra lại giá, điều kiện và khả dụng | Chênh lệch giá, thành phần thiếu, ưu đãi thay đổi |
| Xác nhận mua | Khách chấp nhận một cấu hình và số phải trả cụ thể | Phiên bản, lựa chọn, số lượng, khoản thu cuối cùng |
| Đơn được chấp nhận | Giữ ảnh chụp cam kết | Không bị thay bởi danh mục/giá mới |
| Thay đổi sau chấp nhận | Theo quy trình sửa/hủy/đổi có dấu vết | Cái gì thay đổi và ảnh hưởng tiền/quyền lợi ra sao |

Không có quy tắc chung rằng thêm vào giỏ luôn khóa giá. Nếu cửa hàng bảo đảm giá trong một khoảng thời gian, phải xác định hiệu lực của báo giá, điều kiện giữ giá và cách xử lý khi hết hạn. Nếu không bảo đảm, hệ thống cần yêu cầu khách xác nhận lại khi có thay đổi có ý nghĩa, trước khi thu theo giá mới.

### 8.2. Cùng tổng tiền chưa có nghĩa cùng cấu hình

B hết hàng và B2 có cùng giá không cho phép tự đổi hàng. Khách có thể chọn B vì kích cỡ, tương thích hoặc chất liệu. So sánh chỉ `total_amount` sẽ bỏ qua sự thay đổi nghĩa vụ giao hàng.

Để biết yêu cầu có còn là cùng một ý định mua hay không, cần đối chiếu cấu hình, phiên bản, lựa chọn, số lượng và điều kiện giá có liên quan, không chỉ tổng tiền. Mọi phương án thay thế phải tạo cấu hình cụ thể, kiểm tra lại tồn và cho khách chấp nhận ảnh hưởng tương ứng.

### 8.3. Hai nhánh thay đổi giỏ độc lập

**Nhánh A — bỏ C trước khi chấp nhận đơn:** KIT-AB còn 900.000đ, thấp hơn ngưỡng 1.000.000đ. Mã giảm 100.000đ không còn hợp lệ. Nếu phí vẫn là 30.000đ như giả định, số phải trả mới là **930.000đ**. Không giữ nguyên phần giảm 81.818đ của bộ chỉ vì trước đó mã từng hợp lệ trong giỏ cũ.

**Nhánh B — chọn B2 thay B:** giả sử phiên bản cho phép B2, giá tham chiếu B2 là 420.000đ nhưng phụ thu cố định là 20.000đ/bộ. Giá bộ trở thành **920.000đ trước mã cấp giỏ**. Phải kiểm tra lại ngưỡng, phân bổ và tồn theo cấu hình mới. Không lấy các phần tiền đã tính cho B trong cấu hình cũ để làm quyền hoàn của B2.

Hai nhánh trên là các thay đổi trước khi chốt. Chúng không phải lý do tính lại giá của đơn gốc sau khi đã giao và khách trả một phần.

## 9. Luồng nghiệp vụ khi khách đặt bộ

```mermaid
flowchart TD
    A["Khách chọn cấu hình và số lượng bộ"] --> B{"Thành phần và lựa chọn hợp lệ?"}
    B -- Không --> C["Chỉ rõ lựa chọn cần sửa"]
    B -- Có --> D["Tính giá và quyền dùng ưu đãi trên giỏ"]
    D --> E["Hiển thị cấu hình và tổng tiền để xác nhận"]
    E --> F["Nhận yêu cầu mua với định danh ý định"]
    F --> G{"Yêu cầu này đã được xử lý?"}
    G -- Có cùng nội dung --> H["Trả lại kết quả đã ghi nhận"]
    G -- Nội dung khác --> I["Từ chối nhập nhằng và yêu cầu xác nhận mới"]
    G -- Chưa --> J["Kiểm tra hiệu lực giá và giữ đủ thành phần"]
    J --> K{"Cam kết được đúng cấu hình và giá?"}
    K -- Không --> L["Không chấp nhận bộ cũ; giải phóng giữ tạm và báo phương án"]
    K -- Có --> M["Chấp nhận đơn và lưu ảnh chụp cùng phân bổ"]
    M --> N["Tiếp tục thanh toán và thực hiện theo trạng thái được phép"]
```

Sơ đồ không ấn định mọi cửa hàng phải thu tiền trước hay sau giữ tồn. Dù chọn thứ tự nào, phải xử lý được trường hợp thanh toán báo thành công trong khi cam kết đủ bộ chưa hình thành: đơn cần trạng thái đang đối soát hoặc không thể đáp ứng và một nghĩa vụ giải quyết tiền rõ ràng, không được tự động báo có hàng khi chưa giữ được.

### 9.1. Nhiều khách tranh phần hàng cuối

Khi chỉ còn đủ 1 bộ, hai khách có thể đều đã nhìn thấy “còn hàng”. Yêu cầu nghiệm thu không phải cả hai giao diện luôn hiển thị cùng một số, mà là chỉ những đơn được đáp ứng bởi tồn thực sự mới được chấp nhận.

Sau khi một ý định mua giữ thành công 2 A và 1 B cuối cùng, ý định còn lại phải nhận kết quả không đủ hàng hoặc phương án khác cần xác nhận. Không chấp nhận cả hai rồi hy vọng có khách hủy. Không biến thành phần có sẵn thành một đơn bán lẻ không được yêu cầu.

Nếu thời hạn giữ hàng hết trước khi thanh toán được xác nhận, việc giải phóng và nhận thông tin thanh toán muộn phải có quy tắc xử lý. Một thông báo trả tiền muộn không tự khôi phục quyền lấy các đơn vị đã bán cho người khác.

### 9.2. Khách gửi lại yêu cầu đặt hàng

Mạng chậm có thể khiến khách nhấn lại. Với cùng định danh ý định và cùng nội dung đã chốt, gửi lại không được tạo bộ thứ hai, giữ tồn lần hai hoặc thu tiền lần hai. Nếu kết quả còn đang xử lý, trả trạng thái đó và đường theo dõi, không diễn giải thành một giao dịch mới.

Nếu khách dùng cùng định danh nhưng đổi B thành B2 hoặc tăng từ 1 lên 2 bộ, không được trả thành công cho cấu hình cũ như thể đã mua cấu hình mới. Cần chỉ rõ xung đột và yêu cầu một ý định mới hoặc quy trình sửa được hỗ trợ.

Khách chủ động muốn mua thêm một bộ sau khi đơn đầu đã được chấp nhận là một ý định mới, vẫn phải kiểm tra tồn và giá. Chống lặp không có nghĩa cấm khách mua cùng mặt hàng hai lần.

## 10. Khi bộ bị tách giao, hủy một phần hoặc trả một phần

### 10.1. Tách kiện không tự làm đổi giá bộ

A và B có thể đi hai kiện. Phí, lịch giao và trạng thái của từng phần cần theo dõi, nhưng không vì tách kiện mà tự cộng giá lẻ trở lại. Dòng bộ chỉ hoàn thành về giao hàng khi các nghĩa vụ thành phần đã hoàn thành hoặc được kết thúc bằng một phương án sửa/hủy được chấp thuận.

Nhận 2 A nhưng chưa nhận B không có nghĩa khách đã nhận “một bộ”. Trạng thái tổng hợp phải phản ánh phần còn nợ. Nếu B thất lạc, cần xử lý nghĩa vụ với B và quyền của khách theo chính sách thay vì đánh dấu cả bộ hoàn thành từ kiện đầu.

Trước khi hủy, phải phân biệt số lượng chưa giao, đã giao, đang trả và đã trả. Một đơn vị đã giao không thể được giải phóng về kho bán ngay bằng thao tác hủy; hàng thực nhận lại còn cần qua điều kiện kiểm tra trước khi trở thành tồn khả dụng.

### 10.2. Chọn chính sách trả thành phần một cách tường minh

Có ít nhất ba dạng chính sách khác nhau:

| Chính sách | Ý nghĩa nghiệp vụ | Điều không được tự suy ra |
|---|---|---|
| Chỉ nhận trả cả bộ | Yêu cầu trả phải đủ tập thành phần theo điều kiện công bố | Không có nghĩa được xóa mọi quyền xử lý lỗi hàng |
| Cho trả thành phần, giữ ưu đãi phần giữ lại | Hoàn theo phân bổ lịch sử của phần được chấp nhận trả | Không tính lại giá lẻ phần khách còn giữ |
| Cho trả thành phần, có điều chỉnh ưu đãi | Khoản hoàn chịu công thức điều chỉnh đã công bố | Không được tự tạo mức thu hồi giảm giá sau khi khách đã mua |

Bài toán phải tách việc đủ điều kiện trả khỏi cách tính tiền. Một yêu cầu đủ điều kiện không mặc nhiên đã được hoàn tiền, và một phép tính ra số tiền không chứng minh hàng đủ điều kiện trả. Với chính sách có điều chỉnh, phải chỉ rõ cách tính, giới hạn không hoàn âm, xử lý số đã hoàn trước và cách khách nhìn thấy khoản điều chỉnh. Không gọi mọi khoản khấu trừ là “phí” khi bản chất là điều chỉnh ưu đãi.

### 10.3. Hoàn một chai A trong tình huống chính

Giả sử khách đã trả đủ 1.030.000đ, nhận đủ hàng. Chính sách giả định cho phép trả riêng thành phần, **giữ ưu đãi của các món còn lại**, hoàn theo phân bổ lịch sử và không hoàn phí vận chuyển sau giao thành công.

Khách được chấp nhận trả 1 A; quy tắc chọn vị trí tiền còn quyền hoàn lấy A-1 trước:

| Khoản | Số tiền |
|---|---:|
| Hoàn cho A-1 | 245.455đ |
| Tiền hàng giữ lại: A-2 + B + C | 754.545đ |
| Phí vận chuyển giữ lại | 30.000đ |
| Tổng giữ lại sau khi hoàn thành công | 784.545đ |

Đối chiếu: **245.455 + 784.545 = 1.030.000đ**.

Không hoàn 300.000đ là giá tham chiếu của A. Không chia 900.000đ cho ba món rồi hoàn 300.000đ. Không bỏ qua phần mã cấp giỏ và hoàn 270.000đ là tiền một A trước mã. Cũng không tính lại mã vì tiền hàng còn giữ thấp hơn ngưỡng 1.000.000đ: chính sách của đơn gốc trong ví dụ đã nói giữ ưu đãi của phần giữ lại.

Nếu khách trả tiếp A-2, quyền hoàn tương ứng là 245.454đ. Nếu sau đó trả cả B và C, tổng tiền hàng được hoàn tối đa theo tình huống là:

```text
245.455 + 245.454 + 327.273 + 181.818 = 1.000.000đ
```

Phí 30.000đ không tự đi theo phép cộng này. Nếu một tình huống khác phát sinh quyền hoàn phí, đó phải là khoản được xác định riêng theo chính sách áp dụng, không thêm vào tiền một thành phần bằng cách chia tùy tiện.

### 10.4. Phân biệt quyền hoàn, yêu cầu hoàn và hoàn đã thành công

Một dòng đã được chấp nhận trả có thể tạo quyền hoàn; yêu cầu gửi sang bên thanh toán có thể đang chờ, thất bại hoặc thành công. Cần tránh cả hai lỗi:

- Báo “đã hoàn” ngay khi mới gửi yêu cầu.
- Gửi lại sau một lần chờ lâu và tạo hai khoản hoàn cho cùng một đơn vị.

Với mỗi đơn vị hoặc phần số lượng, số đã hoàn thành công cộng số đang được dành cho yêu cầu hoàn còn hiệu lực không được vượt quyền hoàn hiện có. Khi yêu cầu thất bại chắc chắn, phần quyền đã dành được xử lý lại theo trạng thái đúng; khi chưa biết kết quả, cần đối soát trước khi tạo yêu cầu mới có thể trùng.

Thông báo xác nhận gửi lại từ thanh toán không làm tăng quyền hoàn hay giảm tồn thêm lần nữa. Tiền hoàn, lượng hàng trả và lượng hàng được nhập lại để bán là ba đại lượng cần liên kết nhưng không được dùng thay cho nhau.

## 11. Dữ liệu cần giữ để giải thích một bộ đã bán

Không nhất thiết ép tất cả vào một bảng, nhưng hệ thống phải trả lời được các nhóm câu hỏi sau sau khi đơn đã chốt:

| Nhóm thông tin | Nội dung cần truy lại | Kết quả cần phục vụ |
|---|---|---|
| Cam kết bộ | Mã bộ, phiên bản, cấu hình, số lượng bộ | Biết khách đã mua bộ nào, không dùng cấu hình mới |
| Thành phần thực | SKU/biến thể, người bán, đơn vị, lượng trên bộ và tổng lượng | Giữ đúng hàng, giao đúng hàng, kiểm tra trả đúng phần |
| Cấu trúc tiền | Dòng chịu tiền, dòng nhóm, tiền tham chiếu, giá bộ, phụ thu | Không cộng cha và con hai lần |
| Ưu đãi | Quy tắc đã áp dụng, nền xét ngưỡng, dòng nhận giảm | Giải thích vì sao đủ điều kiện và giảm bao nhiêu |
| Phân bổ | Tiền từng cấp và từng đơn vị, thứ tự xử lý phần dư | Tính hoàn đúng cả đồng cuối cùng |
| Tồn và thực hiện | Lượng giữ, đã xuất, đã giao, giải phóng, đã nhận trả | Không bán vượt, không kết luận giao đủ khi còn thiếu |
| Tiền và quyền lợi | Số phải trả, đã thu, nghĩa vụ hoàn, đang hoàn, đã hoàn | Không thu/hoàn trùng, không báo sai trạng thái |
| Ý định và thay đổi | Định danh chống lặp, dấu vết xác nhận lại, phương án thay thế | Phân biệt gửi lại với một lần mua mới |

Mã chương trình hay mã phiên bản không đủ nếu nội dung tham chiếu có thể sửa tại chỗ. Phải có cách tái dựng đúng điều kiện đã chấp nhận bằng phiên bản bất biến hoặc ảnh chụp phù hợp. Đồng thời, không cần mang dữ liệu cá nhân không liên quan vào cấu trúc bộ; mục tiêu là chứng minh nghĩa vụ hàng và tiền, không thu thập thêm thông tin khách.

## 12. Các tình huống nghiệm thu quyết định tính đúng của bộ

Các tình huống sau sử dụng dữ kiện của KIT-AB, trừ khi có ghi rõ một nhánh độc lập. Kết quả mong đợi tập trung vào cam kết hàng, số tiền và quyền lợi, không phụ thuộc công nghệ triển khai.

| Tình huống | Kết quả cần quan sát |
|---|---|
| Chọn bộ V3 tiêu chuẩn | Thành phần là 2 A + 1 B; không thiếu, không thêm C vào bộ |
| Đặt 2 bộ khi đủ tồn | Nhu cầu là 4 A + 2 B; số lượng ở dòng cha không làm nhân thêm lần nữa ở kho |
| Nhóm B/B2 yêu cầu đúng một lựa chọn nhưng khách chọn cả hai | Cấu hình bị từ chối trước khi chốt giá; không thu phụ thu cho cấu hình không hợp lệ |
| Chọn B2 với phụ thu 20.000đ | Giá bộ trước ưu đãi giỏ là 920.000đ, không phải 1.320.000đ |
| Bộ có giá cố định 900.000đ, giá tham chiếu 1.000.000đ | Không giảm nội bộ thêm 100.000đ lần thứ hai |
| Giỏ có KIT-AB và C theo đề | Tiền xét ngưỡng 1.100.000đ; giảm 100.000đ; phải trả 1.030.000đ gồm vận chuyển |
| Phân bổ mã cấp giỏ | Bộ nhận 81.818đ, C nhận 18.182đ; tổng chính xác 100.000đ |
| Phân bổ cuối vào thành phần | A có 490.909đ, B có 327.273đ; cộng đúng 818.182đ của bộ |
| Hiện bộ cùng các dòng con | Tổng đơn không cộng lặp 818.182đ của dòng cha |
| Bỏ C trước chấp nhận, phí không đổi | Mã mất hiệu lực; phải xác nhận tổng mới 930.000đ |
| Chỉ còn A = 3, B = 2 | Khả năng lập bộ tại lần kiểm tra là 1, không phải 2 |
| Hai khách cùng yêu cầu phần tồn chỉ đủ một bộ | Tối đa một ý định được cam kết đủ hàng; bên còn lại có kết quả rõ và không giữ mồ côi |
| Khách mua lẻ A cạnh tranh với khách mua bộ | Tổng nghĩa vụ A không vượt tồn nguồn dùng chung; không có kho combo ảo độc lập để bán trùng |
| B thiếu trong lúc chốt | Không chấp nhận toàn bộ bộ như thể đủ hàng; không tự chuyển sang chỉ bán A |
| Gửi lại cùng ý định và cùng nội dung | Một đơn/cam kết hàng, không giữ hoặc thu thêm; trả trạng thái đã có hoặc đang xử lý |
| Cùng ý định nhưng đổi B sang B2 | Báo xung đột, không dùng thành công cấu hình cũ để xác nhận cấu hình mới |
| Đổi giá hoặc thành phần danh mục sau chấp nhận | Đơn gốc vẫn có 2 A + 1 B và phân bổ đã chốt; không bị đổi theo dữ liệu mới |
| A giao trước, B chưa giao | Bộ còn nghĩa vụ chưa hoàn thành; không tự mất giá combo vì tách kiện |
| Trả A-1 đúng chính sách ví dụ | Quyền hoàn 245.455đ; không tính lại giá lẻ hoặc thu hồi mã giỏ |
| Trả tiếp A-2 | Quyền hoàn 245.454đ; tổng hai chai không vượt 490.909đ |
| Yêu cầu hoàn A-1 đang chờ rồi được gửi lại | Không dành hoặc hoàn thêm 245.455đ cho cùng đơn vị |
| Thông báo hoàn thành công được gửi trùng | Số đã hoàn tăng một lần, trạng thái nhất quán; không nhập tồn thêm lần nữa |
| Thành phần chưa xác định được giá | Chặn chốt giá hoặc xử lý lỗi rõ; không biến thành miễn phí |
| Bộ đóng sẵn được quản lý bằng SKU bộ | Xuất đúng một loại nghĩa vụ tồn theo chính sách, không trừ thêm SKU con cho cùng lần xuất |

Các lỗi thường xuất hiện ở ranh giới: giữa dòng cha với dòng con, giỏ chưa chốt với đơn lịch sử, phần được giảm với phần dùng để xét ngưỡng, lượng đã trả với tiền đang hoàn. Một tổng tiền đúng ở trường hợp mua một bộ không đủ chứng minh thiết kế đúng ở các ranh giới này.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cộng tiền dòng bộ rồi cộng tiếp A, B | Không phân biệt dòng nhóm với dòng chịu tiền; khách bị thu hai lần cho cùng hàng | Chốt một mô hình cộng tổng. Ví dụ bộ 818.182đ chỉ được cộng ở cha **hoặc** ở các con có tổng 818.182đ, không ở cả hai |
| Thấy chênh 100.000đ giữa tham chiếu và giá cố định rồi giảm tiếp 100.000đ | Nhầm khoản mô tả lợi ích với một bước giảm chưa thực hiện; giá bộ từ 900.000đ thành 800.000đ ngoài chủ đích | Ghi rõ nguồn giá và từng bước giảm; với giá bộ cố định 900.000đ trong ví dụ, 100.000đ chênh lệch đã nằm trong giá, không là lần trừ tiếp theo |
| Dùng giá tham chiếu hoặc phí để đạt ngưỡng mã, rồi giảm cả các dòng không đủ quyền | Trộn điều kiện xét với đối tượng nhận; giỏ có thể hưởng mã không hợp lệ hoặc giảm nhầm món quà | Lập riêng nền xét ngưỡng, danh sách nhận giảm và nền phân bổ. KIT-AB + C xét 1.100.000đ, không phải 1.130.000đ có phí |
| Kiểm tra từng vai trò A riêng hoặc cho bộ ảo một con số tồn tách khỏi A bán lẻ | Cùng hàng vật lý bị đếm nhiều lần; mỗi cấu hình nhìn riêng đều đủ nhưng tổng cam kết vượt kho | Gộp theo SKU, nguồn tồn và đơn vị tính cho cả bộ lẫn dòng lẻ, rồi nghiệm thu cạnh tranh; chỉ cam kết thành công khi đủ mọi thành phần theo chính sách |
| Coi cùng mã bộ hoặc cùng tổng tiền là cùng cấu hình | Phiên bản mới hoặc món thay thế có thể khác công dụng dù không đổi tổng; kho giao sai cam kết | Lưu phiên bản và lựa chọn cụ thể; so sánh nội dung ý định, không chỉ tổng. B → B2 cần xác nhận và kiểm tra lại, không sửa đơn cũ tại chỗ |
| Hoàn theo giá danh mục hôm nay hoặc dùng một đơn giá trung bình đã làm tròn cho mọi đơn vị | Đơn lịch sử bị định giá lại, sinh hoặc mất đồng cuối; tổng hoàn có thể vượt tiền thành phần thực có | Lưu phân bổ tiền đơn vị và số còn quyền. Với hai A, hoàn lần lượt 245.455đ và 245.454đ theo vị trí còn quyền, không hoàn 245.455đ hai lần |
| Thiếu giá thành phần nhưng gán 0 để qua bước chốt | Nhầm lỗi dữ liệu với quyền miễn phí; bộ có thể được bán sai giá và không giải thích được ưu đãi | Tách giá 0 có lý do khỏi giá chưa xác định. Chặn cấu hình lỗi và sửa nguồn giá; món quà 0đ vẫn phải có SKU, số lượng và nghĩa vụ tồn |
| Khách nhấn lại hoặc bên thanh toán báo lại thì tạo thêm giữ hàng/thu/hoàn | Dùng số lần nhận thông báo làm số lần phát sinh nghĩa vụ; có thể lấy hai suất tồn hoặc hoàn hai lần | Liên kết định danh ý định, nội dung và kết quả; kiểm soát chuyển trạng thái tiền. Khi hoàn đang chưa rõ kết quả, đối soát yêu cầu cũ trước khi tạo yêu cầu có nguy cơ trùng |

## Bài thực hành

Bốn bài thực hành dưới đây độc lập với nhau và với tình huống chính. Không cộng dồn hàng tồn, giảm giá hoặc tiền hoàn giữa các bài.

### Bài 1 — Tính giá và giữ tồn cho nhiều bộ

Một bộ R gồm 2 X và 1 Y, là combo ảo. Giá cố định R là 450.000đ/bộ, không có mã giảm và không tính phí trong bài này. Một giỏ mua 2 R cùng 1 X lẻ giá 180.000đ. Mọi hàng dùng cùng nguồn tồn, khả dụng lúc xử lý là X = 5, Y = 2. Cửa hàng chỉ chấp nhận toàn bộ giỏ khi giữ đủ hàng; không tự bán một phần.

1. Tiền hàng của giỏ là bao nhiêu? Có được cộng giá tham chiếu X, Y trong R vào giá R nữa không?
2. Nhu cầu giữ tồn theo SKU là bao nhiêu, giỏ có đủ hàng không?
3. Sau khi giỏ được giữ thành công, có thể tiếp tục chấp nhận một khách khác mua R từ cùng nguồn tồn không?
4. Nếu ngay trước lúc chấp nhận có khách khác lấy mất 1 X, giỏ ban đầu phải nhận kết quả gì?

<details>
<summary>Đối chiếu bài 1</summary>

1. Tiền hàng là 2 × 450.000 + 180.000 = **1.080.000đ**. Không cộng giá tham chiếu thành phần vào giá R đã tính.
2. Hai R cần 4 X + 2 Y; cộng 1 X lẻ thành **5 X + 2 Y**. Đủ đúng tồn đã cho.
3. Sau giữ còn X = 0, Y = 0 nên không chấp nhận thêm R từ nguồn đó.
4. Khi X chỉ còn 4, toàn bộ giỏ cần 5 X không được chấp nhận theo chính sách đã nêu. Không tự bỏ X lẻ, không tự giảm số R, không để lại lượng giữ của Y sau khi xác định giỏ thất bại. Nếu muốn đưa ra một giỏ thay thế, phải để khách xác nhận ý định mới và giá tương ứng.

</details>

### Bài 2 — Phần dư và quyền hoàn từng đơn vị

Một bộ Q gồm 3 đơn vị P giống nhau. Giá bộ đã chốt là 100.000đ, không có phí, thuế tách riêng hay giảm giá khác. Chính sách cho phép trả từng P, giữ giá phần còn lại; số tiền đơn vị được chia bằng nhau theo đồng nguyên, đồng dư gán cho vị trí P-1 trước rồi đến P-2, P-3. Khách đã thanh toán đủ và nhận cả bộ.

1. Gán tiền cho từng vị trí đơn vị như thế nào?
2. Khách trả một P và được ghi nhận vào vị trí P-1; số hoàn là bao nhiêu?
3. Nếu trả tiếp hai P còn lại, tổng hoàn cả bộ là bao nhiêu?
4. Vì sao không được hoàn ba lần cùng số tiền đã làm tròn từ 100.000 / 3?

<details>
<summary>Đối chiếu bài 2</summary>

1. Phần nguyên mỗi vị trí là 33.333đ, còn 1đ. Kết quả: **P-1 = 33.334đ; P-2 = 33.333đ; P-3 = 33.333đ**.
2. Quyền hoàn là **33.334đ**. Chỉ báo đã hoàn khi có kết quả hoàn thành công; trong lúc chờ phải giữ liên kết với đúng quyền này.
3. Tổng là **100.000đ**, không hơn không kém. Sau khi hoàn P-1, quyền còn lại là 66.666đ.
4. Làm tròn cùng một đơn giá cho mọi lần hoàn có thể bỏ mất hoặc sinh thêm tiền. Quyền hoàn phải dùng các phần đã gán và số lượng còn quyền, không chia lại phần tổng ban đầu một cách độc lập cho từng lần.

</details>

### Bài 3 — Thay lựa chọn, thay phiên bản và gửi lại

Bộ S phiên bản V1 gồm 1 M và đúng 1 lựa chọn giữa N, N2. Giá nền với N là 700.000đ; N2 phụ thu 50.000đ/bộ. Không có ưu đãi hay phí khác. Khách xác nhận 1 S có N2 với tổng 750.000đ, yêu cầu mang định danh I-77 và đã được chấp nhận, giữ đủ M và N2. Sau đó danh mục chuyển sang V2 gồm 2 M + 1 N với giá 800.000đ.

1. I-77 được gửi lại không đổi nội dung phải tạo thêm đơn và giữ thêm hàng không?
2. Đơn đã chấp nhận có tự đổi thành 2 M + 1 N theo V2 không?
3. Một yêu cầu khác dùng lại I-77 nhưng đổi sang N phải được xử lý ra sao?
4. Nếu N2 của đơn đã chấp nhận không thể giao vì hư hỏng, có được tự giao N do rẻ hơn không?

<details>
<summary>Đối chiếu bài 3</summary>

1. Không. Trả kết quả của ý định đã ghi nhận, không giữ thêm M, N2 hoặc phát sinh thêm khoản thu.
2. Không. Đơn vẫn giữ cam kết **V1, 1 M + 1 N2, 750.000đ** và các điều kiện đã chốt.
3. Nội dung không khớp ý định cũ; cần báo xung đột, không dùng kết quả thành công của N2 để xác nhận N. Khách cần một ý định mới hoặc quy trình sửa đơn được hỗ trợ, với việc xử lý cam kết cũ rõ ràng để tránh có hai đơn ngoài ý muốn.
4. Không. Cần phương án khắc phục cụ thể: tìm nguồn đáp ứng được phép, thay thế có xác nhận, hoặc hủy/hoàn theo điều kiện áp dụng. Rẻ hơn không chứng minh khách chấp nhận món khác; bất kỳ điều chỉnh tiền nào cũng phải gắn với phương án đã thống nhất.

</details>

### Bài 4 — Tổng hợp cam kết hàng, tiền và trả một phần

Bộ ảo T gồm 1 U và 2 V. Giá tham chiếu U = 400.000đ, V = 100.000đ/đơn vị; giá bán cố định T = 540.000đ. Phân bổ theo tỷ trọng tham chiếu. Giỏ mua 1 T cùng 1 W lẻ giá 160.000đ; mã giảm 70.000đ nếu tiền hàng sau giảm nội bộ bộ, trước mã đạt ít nhất 650.000đ. T và W đều được nhận mã, phân bổ theo tiền trước mã; phần giảm của T tiếp tục chia theo tiền thành phần sau giảm nội bộ. Tiền VND nguyên, phí 40.000đ không nhận giảm; không cộng thêm thuế. Khả dụng là U = 1, V = 2, W = 1. Chỉ chấp nhận toàn giỏ khi giữ đủ hàng.

Khách dùng ý định I-T-08; chính sách sau giao cho phép trả từng đơn vị, giữ ưu đãi phần còn lại, hoàn theo phân bổ lịch sử và không hoàn phí. Sau khi đơn thanh toán đủ và giao đủ, giá tham chiếu V tăng lên 150.000đ. Khách được chấp nhận trả đúng 1 V; hàng nhận lại chưa được kiểm tra để đưa vào tồn bán.

1. Tính số phải trả và phần tiền cuối cùng của U, mỗi V, W. Chỉ ra phép cộng đối chiếu tiền hàng và phí.
2. Xác định nhu cầu giữ theo SKU và kết quả nếu hai khách cùng muốn toàn giỏ trên từ lượng tồn đã cho.
3. Viết kết quả nghiệm thu khi khách gửi lại I-T-08 không đổi nội dung; đối chiếu với trường hợp dùng lại I-T-08 nhưng tăng thành 2 T.
4. Xác định quyền hoàn 1 V, cách xử lý gửi lại khi yêu cầu hoàn đang chờ và khi thông báo hoàn thành công bị lặp. Có được dùng giá V mới hoặc tự cộng 1 V vào tồn khả dụng ngay không?

<details>
<summary>Đối chiếu bài 4</summary>

1. T có tỷ trọng U:hai V = 400.000:200.000 nên sau giảm nội bộ U = 360.000đ, mỗi V = 90.000đ. Tiền xét ngưỡng là 540.000 + 160.000 = 700.000đ, đủ ngưỡng; mã 70.000đ tương ứng 10% nền nhận giảm. T nhận 54.000đ, W nhận 16.000đ; trong T, U nhận giảm 36.000đ, mỗi V nhận 9.000đ. Tiền cuối: **U = 324.000đ; mỗi V = 81.000đ; W = 144.000đ**. Đối chiếu 324.000 + 81.000 + 81.000 + 144.000 = 630.000đ tiền hàng; cộng 40.000đ phí thành **670.000đ**. Không giảm thêm 60.000đ chênh giữa tham chiếu và giá bộ lần nữa.
2. Một giỏ cần **1 U + 2 V + 1 W**, vừa đúng khả dụng. Tối đa một ý định giữ đủ; ý định còn lại không được chấp nhận toàn giỏ và không để lại giữ tạm mồ côi. Kết quả này phải đúng dù hai khách cùng nhìn thấy còn hàng trước lúc chốt.
3. Gửi lại không đổi nội dung phải trả cùng đơn/trạng thái đã có và không giữ hoặc thu thêm. Gửi cùng I-T-08 nhưng đổi 2 T là xung đột nội dung, không được trả thành công của đơn 1 T như thể đã mua 2 T; cần ý định mới hoặc quy trình sửa có xác nhận và kiểm tra lại giá/tồn. Thực tế tồn còn lại sau đơn đầu không đủ thêm một T.
4. Quyền hoàn một V là **81.000đ**, không phải giá tham chiếu mới 150.000đ hay giá trước mã 90.000đ. Khi yêu cầu còn chờ, dành đúng 81.000đ và tra cứu yêu cầu đó, không tạo khoản hoàn thứ hai. Khi thông báo thành công lặp, số hoàn thành công vẫn chỉ 81.000đ; tiền giữ lại là 670.000 − 81.000 = **589.000đ**, gồm phí. Đơn vị V còn lại vẫn có quyền 81.000đ chưa dùng. Nhận hàng trả, xác nhận tiền và cho phép bán lại là các trạng thái riêng, nên chưa kiểm tra hàng thì chưa được cộng nó vào tồn khả dụng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bộ ảo và bộ đóng sẵn có thể cùng nội dung A/B nhưng không cùng cách tiêu hao tồn?
2. Một dòng được tính vào ngưỡng mã có bắt buộc nhận một phần giảm không? Cần lưu hai quyết định này như thế nào?
3. Vì sao hai cấu hình cùng tổng tiền vẫn có thể là hai nội dung ý định khác nhau?
4. Nếu một thành phần có giá phải trả 0đ, có thể bỏ qua nó khi giữ tồn và theo dõi giao hàng không? Giá chưa tìm thấy có tương đương 0đ không?
5. Khi đã giao cả bộ rồi mới trả một thành phần, vì sao không tự chạy lại điều kiện mã trên phần hàng còn giữ?
6. Thanh toán đã xác nhận thành công có đủ để báo “đơn đã được cam kết đủ bộ” không, và thông báo hoàn thành công lặp có làm tăng quyền hoàn không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Không cùng đối tượng giữ/xuất.** Bộ ảo tiêu hao SKU thành phần; bộ đóng sẵn tiêu hao SKU bộ đã hình thành qua nghiệp vụ đóng gói trước đó. Trừ cả hai trong cùng lần xuất sẽ ghi giảm trùng một lượng hàng vật lý.
2. **Không bắt buộc.** Nền xét ngưỡng và đối tượng nhận giảm là hai quy tắc khác nhau. Phải lưu điều kiện đã áp dụng và kết quả phân bổ để giải thích tại sao một dòng giúp đủ ngưỡng nhưng không được giảm, thay vì suy từ nhãn “combo”.
3. **Cấu hình xác định nghĩa vụ hàng, tổng tiền chỉ xác định một kết quả tiền.** Đổi B sang B2 có thể không đổi tổng nhưng đổi vật khách đã chọn, nên phải đối chiếu phiên bản, lựa chọn, số lượng và điều kiện giá khi nhận lại cùng định danh ý định.
4. **Không được bỏ qua hàng 0đ.** Quà hay thành phần không thu tiền vẫn cần SKU, số lượng và quyền nhận hàng. Thiếu giá là lỗi xác định giá, không là một quyền miễn phí; phải chặn hoặc giải quyết lỗi trước khi chốt.
5. **Vì giỏ chưa chốt khác đơn đã bán.** Phần trả phải theo chính sách được chấp nhận lúc mua: có nơi giữ ưu đãi, có nơi có công thức điều chỉnh đã công bố. Chạy lại mã bằng dữ liệu hiện tại có thể thay đổi quyền lợi ngoài cam kết và bỏ qua khoản đã hoàn trước.
6. **Không đủ, và không tăng.** Tiền đã thu không bảo đảm giữ được mọi thành phần; cần trạng thái giải quyết nếu tiền đến muộn sau hết giữ. Thông báo hoàn lặp chỉ xác nhận lại cùng một kết quả, không tạo thêm quyền hoàn hay thêm một đơn vị hàng trả.

</details>

## Checklist nghiệm thu

- [ ] Xác định bộ ảo hay bộ đóng sẵn và chứng minh mỗi lần xuất chỉ tiêu hao đúng một lớp tồn.
- [ ] Lưu được mã bộ, phiên bản, SKU/biến thể, đơn vị tính, số lượng và lựa chọn cụ thể của đơn được chấp nhận.
- [ ] Chặn cấu hình thiếu/thừa lựa chọn bắt buộc và yêu cầu xác nhận khi thay thành phần, dù tổng tiền không đổi.
- [ ] Chỉ rõ giá cố định hay giá cộng thành phần, phụ thu trên bộ hay trên đơn vị; không giảm lại khoản đã nằm trong giá.
- [ ] Tách nền xét ngưỡng, đối tượng nhận mã và nền phân bổ; kiểm chứng riêng dòng ngoài bộ, phí và hàng 0đ.
- [ ] Đối chiếu tổng phân bổ từng cấp và tổng phần tiền đơn vị bằng đúng tiền hàng; không cộng cha/con hai lần hoặc làm tiền dòng âm.
- [ ] Gộp nhu cầu cùng SKU/nguồn tồn/đơn vị tính của bộ và hàng lẻ; kiểm thử tranh hàng cuối bảo đảm tổng cam kết không vượt khả dụng.
- [ ] Chứng minh thiếu một thành phần không tạo thành công nửa bộ ngoài ý khách và mọi giữ tạm hết hiệu lực được giải phóng.
- [ ] Kiểm thử cùng ý định/cùng nội dung trả cùng kết quả; cùng ý định/khác nội dung bị báo xung đột, không giữ hoặc thu thêm.
- [ ] Đổi giá, thành phần danh mục và tách kiện sau chấp nhận không tự sửa cam kết hoặc đánh dấu hoàn thành khi còn nợ thành phần.
- [ ] Thử trả từng đơn vị đến hết bộ; tổng đang hoàn còn hiệu lực cộng hoàn thành công không vượt quyền lịch sử, kể cả đồng dư và thông báo lặp.
- [ ] Tách trạng thái tiền, lượng hàng nhận trả và tồn được bán lại; có kết quả rõ cho thanh toán đến muộn và không báo đã hoàn khi còn chờ.

## Kết luận

Một bộ sản phẩm được xác định đúng khi cấu hình thương mại, nghĩa vụ tồn và cấu trúc tiền cùng chỉ về một cam kết. Giá tổng giúp khách quyết định mua; thành phần cụ thể giúp kho thực hiện; phân bổ lịch sử giúp giải thích tiền và xử lý trả một phần. Giữ ba lớp này nối được với từng dòng đơn hàng sẽ tránh được các lỗi quan trọng nhất: cộng tiền hai lần, hứa cùng phần tồn cho nhiều khách, xử lý yêu cầu gửi lại như lần mua mới và hoàn theo giá không thuộc đơn đã bán.

## Tài liệu tham khảo

Các nguồn sau minh họa cách những nền tảng cụ thể biểu diễn thành phần và giá bộ; chúng không thay thế việc chốt chính sách ưu đãi, giữ hàng hay trả hàng của cửa hàng trong bài.

1. [Shopify Developer — Add a product fixed bundle](https://shopify.dev/docs/apps/build/product-merchandising/bundles/add-product-fixed-bundle): tra quan hệ bộ/thành phần và cách giá dòng cha độc lập với tồn của biến thể thành phần ở mô hình fixed bundle.
2. [WooCommerce Product Bundles — Store Owner’s Guide](https://woocommerce.com/document/bundles/bundles-configuration/): tra cấu trúc dòng cha/con trong giỏ, giá nền của bộ và tùy chọn giữ giá riêng của từng thành phần.
3. [Adobe Commerce — Bundle product](https://experienceleague.adobe.com/en/docs/commerce-admin/catalog/products/types/product-create-bundle): tra cấu hình lựa chọn và phân biệt giá bộ cố định với giá động tính từ các sản phẩm được chọn.
