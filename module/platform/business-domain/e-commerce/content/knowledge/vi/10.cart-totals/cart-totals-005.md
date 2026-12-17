# Phân tích làm tròn ở đơn giá, dòng hàng và toàn giỏ

> **Trọng tâm:** Xác định cấp làm tròn, bước tiền và nơi nhận phần dư từ đơn giá đến từng dòng và toàn giỏ. **Nguyên tắc cốt lõi:** Tổng đã cam kết phải được bảo toàn bằng phân bổ ổn định; một lần gửi lại hay trả thêm một chiếc không được tạo lại phần tiền đã dùng.

## Mục tiêu học tập

- Phân biệt giá nguồn, giá hiển thị và số tiền giao dịch để không dùng số rút gọn làm căn cứ thu hoặc hoàn.
- Tính và đối chiếu kết quả của chính sách làm tròn ở đơn giá, dòng và toàn giỏ, gồm trường hợp đúng giữa hai bước tiền.
- Thiết kế quy tắc gộp dòng, phân bổ phần dư và xử lý đồng hạng không phụ thuộc thứ tự hiển thị.
- Lập bộ quy tắc từ nhận đơn đến hoàn từng phần, bảo toàn tổng và quyền tiền đang chờ xử lý.
- Kiểm chứng ca đổi giỏ, tranh tồn cuối và yêu cầu gửi lại bằng các giá trị tiền cùng phiên bản có thể tái hiện.

## 1. Làm tròn quyết định số tiền nào được cam kết

Ba chiếc hàng có cùng đơn giá hiển thị không phải lúc nào cũng cho tổng bằng ba lần con số trên màn hình. Giá nguồn có thể có độ chính xác cao hơn đồng tiền được thu; ưu đãi có thể tạo phần lẻ; một khoản thuế giả định có thể được tính theo dòng hoặc toàn đơn. Nếu đội phân tích chỉ viết “làm tròn hai chữ số” thì chưa trả lời được **làm tròn khoản nào, ở đâu, khi nào và ai chịu phần chênh**.

Sai một đồng không chỉ là vấn đề trình bày. Cùng một giỏ có thể hiện một tổng, tạo đơn với tổng khác và thu tiền theo tổng thứ ba. Khi khách trả một trong hai chiếc, hệ thống có thể không biết chiếc đó mang bao nhiêu phần giảm giá hoặc đã hoàn hết phần dư chưa. Một thao tác gửi lại cũng có thể khiến khoản chênh được cộng thêm lần nữa.

Bài học này đi từ đơn giá đến từng dòng và toàn giỏ để xác định một hợp đồng tính tiền kiểm chứng được. Trọng tâm là phân tích nghiệp vụ thương mại điện tử, không phải lựa chọn kiểu dữ liệu hay xây thư viện số học.

Đầu ra người phân tích cần bàn giao gồm:

- Từ điển các khoản tiền và cấp được phép làm tròn của từng khoản.
- Quy tắc xử lý giá trị đúng giữa hai mức, đơn vị tiền nhỏ nhất và phần dư.
- Thứ tự xác định giá, tính dòng, phân bổ ưu đãi, cộng phí và chốt tổng.
- Bộ ví dụ có kết quả chính xác, kể cả trường hợp nhiều cách làm tròn cho kết quả khác nhau.
- Quy tắc bảo toàn tiền sau khi đơn được chấp nhận, hủy hoặc trả từng phần và nhận lại cùng một yêu cầu.

Một chính sách cụ thể có thể hợp lệ trong bài toán này nhưng không phù hợp cửa hàng khác. Các mức thuế, đồng tiền, ngưỡng giảm và quy tắc tiền trong các ví dụ dưới đây là **giả định học tập**, không phải khẳng định về pháp luật hoặc mặc định của một nền tảng.

## 2. Phân biệt độ chính xác, đơn vị tiền và cách hiển thị

### 2.1. Có ít nhất bốn lớp số

| Lớp | Câu hỏi cần trả lời | Ví dụ giả định | Điều không được suy ra |
|---|---|---|---|
| Giá nguồn | Giá được ban hành với độ chính xác nào? | 3.333,5đ cho một đơn vị hàng | Chắc chắn sẽ thu nửa đồng |
| Kết quả tính chưa làm tròn | Phép tính tạo ra giá trị gì trước khi đưa về đơn vị tiền hợp lệ? | Ba đơn vị thành 10.000,5đ | Khách phải trả đúng giá trị chưa làm tròn |
| Giá trị giao dịch | Số nào được chấp nhận để thu, ghi nhận hoặc hoàn? | Dòng hàng được chốt 10.001đ | Mọi đơn vị trong dòng đều phải có cùng phần tiền nguyên đồng |
| Cách hiển thị | Giao diện rút gọn số thế nào và ghi nhãn gì? | “3.334đ/chiếc; tiền hàng 10.001đ” kèm giải thích tính theo dòng | Lấy con số đơn giá rút gọn nhân lượng sẽ khôi phục được tổng |

Cửa hàng cần tránh cách hiển thị khiến khách phải tự giải thích một phép nhân có vẻ sai. Có thể hiển thị đơn giá với độ chính xác nguồn, hoặc chọn hợp đồng đơn giá giao dịch đã làm tròn trước khi nhân. Nếu chọn cách rút gọn đơn giá chỉ để xem, cần ghi rõ cơ sở tính tiền theo dòng và cho khách thấy tổng chính xác trước xác nhận.

### 2.2. Một số thập phân không có nghĩa khi thiếu đơn vị

Với mỗi khoản phải biết mã tiền tệ và bước tiền hợp lệ. Trong ví dụ VND của bài này, giao dịch chỉ dùng số nguyên đồng; trong ví dụ USD, bước tiền là 0,01 USD. Đây là cấu hình của tình huống, không phải quy tắc “mọi đồng tiền đều có hai chữ số”.

Ngoài bước tiền của thanh toán có thể còn có bước làm tròn cho một phương thức thu cụ thể. Ví dụ giả định một quầy tiền mặt chỉ thanh toán theo bội số 500đ không cho phép đội triển khai tự áp quy tắc đó cho mọi đơn trực tuyến. Phải xác định phương thức nào áp dụng, chênh lệch thể hiện ra sao và việc đổi phương thức có cần khách xác nhận tổng mới hay không.

Lượng mua cũng cần có đơn vị. Ba chiếc, 0,75 kg và ba thùng sáu chiếc không tạo cùng phép tính. Không được làm tròn lượng mua theo bước tiền. Nếu bán theo cân, cần chốt nguồn lượng thực tế và thời điểm khách chấp nhận tiền; đó là một quyết định khác với làm tròn số tiền của lượng đã biết.

### 2.3. Chuẩn hóa cách ghi trong ví dụ

Các bảng tiền VND dưới đây dùng dấu chấm ngăn nhóm nghìn, dấu phẩy biểu thị phần thập phân. Ví dụ 10.000,5đ nghĩa là mười nghìn phẩy năm đồng. Các ví dụ USD cũng dùng dấu phẩy thập phân: 1,005 USD.

Trong đặc tả bàn giao, đội dự án nên có một cách biểu diễn giá trị không mơ hồ khi trao đổi giữa màn hình, tài liệu và công cụ kiểm thử. Đổi dấu phân cách theo ngôn ngữ không được đổi giá trị tiền.

## 3. Chọn phương pháp làm tròn và điểm thực hiện

### 3.1. Gọi tên phương pháp chưa đủ

Giả sử bước tiền là 0,01. Có thể chọn các quy tắc khác nhau:

| Giá trị dương chưa làm tròn | Gần nhất, đúng giữa thì tăng độ lớn | Gần nhất, đúng giữa thì chọn chữ số cuối chẵn | Cắt bỏ phần vượt bước tiền |
|---|---:|---:|---:|
| 2,344 | 2,34 | 2,34 | 2,34 |
| 2,345 | 2,35 | 2,34 | 2,34 |
| 2,355 | 2,36 | 2,36 | 2,35 |
| 2,346 | 2,35 | 2,35 | 2,34 |

Cụm “làm tròn bình thường” không thể phân xử dòng 2,345. Với một bước khác 0,01, phải xét vị trí tương ứng của bước đó, không chỉ chữ số thứ ba sau dấu phẩy.

Đối với số âm, từ “lên” có thể được hiểu là tăng giá trị đại số hoặc tăng độ lớn. Đặc tả phải tránh từ đơn độc này. Quan trọng hơn, **hoàn tiền không mặc nhiên bằng lấy số nguồn âm rồi chạy lại quy tắc làm tròn hiện hành**. Khi giao dịch gốc đã được chốt và phân bổ, số hoàn của phần trả cần bám phần tiền lịch sử còn được hoàn.

### 3.2. Hợp đồng tối thiểu cho một khoản tiền

| Thuộc tính | Ví dụ cần chốt |
|---|---|
| Khoản được làm tròn | Tiền hàng trước giảm của một dòng |
| Đầu vào | Giá nguồn nhân lượng của cùng SKU, chào bán và cơ sở giá |
| Đơn vị kết quả | Nguyên đồng VND |
| Phương pháp | Gần nhất, đúng nửa đồng thì tăng độ lớn với số tiền dương |
| Thời điểm | Sau nhân lượng, trước phân bổ mã giảm toàn giỏ |
| Phạm vi cộng gộp | Một dòng đã gộp theo cùng điều kiện bán; không tự gộp khác nhà bán |
| Phần dư | Phân bổ theo quy tắc riêng khi cần chia tiền đã chốt |
| Phiên bản | Chính sách RND-01 áp dụng cho báo giá và đơn được chấp nhận |

Một tên phương pháp không thay thế cho bảy thuộc tính còn lại. Ngược lại, không cần tạo một luật chung cưỡng ép mọi khoản tiền làm tròn ở cùng cấp: tiền hàng, thuế, phí giao và tiền hoàn có thể có cấp tính khác nhau, miễn hợp đồng tổng được xác định và đối chiếu được.

### 3.3. Điểm đúng giữa phải là dữ kiện kiểm thử độc lập

Ca 2,345 phải được hiểu theo giá trị thập phân chính xác trong hợp đồng. Nếu công cụ hiển thị một xấp xỉ nhỏ hơn hoặc lớn hơn số đó, không được sửa kỳ vọng nghiệp vụ để hợp thức hóa sai lệch công cụ. Nhóm phát triển có thể chọn cách biểu diễn phù hợp, còn người phân tích cung cấp đầu vào, quy tắc và kết quả cần đạt ở đúng biên.

## 4. Làm tròn ở đơn giá hay ở dòng hàng?

### 4.1. Cùng dữ kiện, hai hợp đồng khác nhau

Một SKU có giá nguồn 0,335 USD/chiếc, khách mua ba chiếc. Bước tiền được thu là 0,01 USD; các số dương dùng quy tắc gần nhất, đúng giữa thì tăng độ lớn.

| Chính sách | Các bước | Tiền hàng |
|---|---|---:|
| U — chốt đơn giá trước | 0,335 → 0,34; rồi nhân 3 | 1,02 USD |
| L — chốt dòng sau nhân | 0,335 × 3 = 1,005; rồi làm tròn | 1,01 USD |

Không có phép biến đổi đại số nào cho phép xem hai hợp đồng này là cùng một kết quả. Cả hai có thể được lựa chọn trong một chính sách học tập, nhưng không được dùng U ở trang giỏ và L ở bước tạo đơn.

Với giá nguồn 3.333,5đ và lượng ba:

- Chốt đơn giá thành 3.334đ rồi nhân cho ba: 10.002đ.
- Nhân giá nguồn thành 10.000,5đ rồi chốt dòng: 10.001đ.

Nếu đội kinh doanh yêu cầu mỗi chiếc luôn có một đơn giá giao dịch nguyên đồng như nhau, phải chọn một hợp đồng phù hợp với yêu cầu đó. Không được vừa hứa mỗi chiếc 3.334đ vừa coi dòng ba chiếc 10.001đ là phép nhân thông thường không cần giải thích.

### 4.2. Dòng hàng không phải chỉ là tên sản phẩm

Cần quyết định khi nào các mục được gộp thành một dòng trước tính tiền. Cùng SKU nhưng khác nhà bán, giá đã chốt, lô có chính sách giá khác hoặc quyền ưu đãi khác có thể phải giữ riêng. Tách hoặc gộp dòng làm thay đổi số lần làm tròn.

Ví dụ giả định giá nguồn mỗi chiếc là 0,335 USD:

- Hai mục lượng 1 và 2, tính độc lập theo dòng: 0,34 + 0,67 = 1,01 USD.
- Ba mục riêng, mỗi mục lượng 1: 0,34 × 3 = 1,02 USD.

Nếu khách chỉ kéo một sản phẩm vào giỏ ba lần mà được tạo ba dòng tương đương nhằm tăng hoặc giảm tổng, hệ thống đang để cấu trúc giao diện quyết định tiền. Chính sách nên xác định khóa gộp và mốc gộp trước tính. Nếu các dòng thực sự khác điều kiện giao dịch, việc tính riêng có thể đúng, nhưng cần có bằng chứng về sự khác nhau đó.

### 4.3. Đơn giá bình quân không thay thế giá trị giao dịch

Một dòng ba chiếc được chốt 1,00 USD không thể chia thành ba phần bằng nhau đều biểu diễn bằng cent. 0,33 + 0,33 + 0,33 chỉ bằng 0,99 USD; 0,34 × 3 lại thành 1,02 USD.

Có thể hiển thị đơn giá bình quân 0,3333… USD để phân tích, nhưng khi hủy hoặc trả một chiếc cần có cách phân bổ tiền hợp lệ. Không được lấy bình quân đã rút gọn trên màn hình làm nguồn tiền hoàn.

## 5. Cấp thành phần và toàn giỏ tạo ra những chênh lệch nào?

### 5.1. Tổng các dòng đã chốt khác tổng nguồn rồi mới làm tròn

Giả sử ba dòng độc lập đều có tiền hàng chưa làm tròn là 3.333,5đ:

- Làm tròn từng dòng: 3.334 × 3 = 10.002đ.
- Cộng nguồn trước: 10.000,5đ; rồi làm tròn một lần: 10.001đ.

Nếu chọn chính sách dòng, tổng tiền hàng toàn giỏ là tổng ba giá trị dòng đã chốt. Không được âm thầm thay nó bằng kết quả cấp giỏ chỉ vì kết quả đó ít hơn một đồng. Nếu chọn chính sách giỏ, cần phân bổ tổng đã chốt về dòng để những nghiệp vụ sau có nguồn tiền rõ ràng.

### 5.2. Thuế là một thành phần có hợp đồng riêng

Ví dụ hoàn toàn giả định: ba dòng có cơ sở tính thuế 0,05 USD mỗi dòng và thuế suất mẫu 10%; các số dương làm tròn gần nhất, đúng giữa tăng độ lớn.

| Cách tính mẫu | Tính toán | Tổng thuế |
|---|---|---:|
| Theo dòng | Mỗi dòng 0,005 → 0,01; cộng ba dòng | 0,03 USD |
| Theo nhóm cơ sở cùng thuế suất | (0,05 + 0,05 + 0,05) × 10% = 0,015 → 0,02 | 0,02 USD |

Bài học không chọn thay nghĩa vụ thuế thực tế của cửa hàng. Người phân tích phải lấy chính sách được chủ thể có thẩm quyền phê duyệt, nêu cấp tính, nhóm gộp và cách phân bổ. Không được sửa một dòng thuế để tổng “đẹp” mà không lưu quy tắc và không biết dòng nào chịu chênh.

Với giá đã gồm thuế, tách phần thuế khỏi giá đã chốt không đồng nghĩa cộng thêm thuế một lần nữa. Cơ sở giá phải được xác định trước khi thiết kế làm tròn.

### 5.3. Phí và giảm giá không được trộn thành một con số vô danh

Phí giao có thể được chốt theo nhóm giao; mã giảm có thể áp trên một tập dòng; điểm hoặc phiếu quà tặng có thể là nguồn thanh toán chứ không phải giảm giá. Chúng cần được tính ở đúng vai trò trước khi cộng vào tổng.

Công thức khái quát chỉ có ích khi từng ký hiệu đã có nghĩa:

```text
Tiền phải trả = tổng tiền hàng sau giảm đã chốt
              + thuế phải cộng thêm theo cơ sở giá
              + phí hợp lệ đã chốt
              + điều chỉnh làm tròn được chính sách cho phép
```

Không cộng riêng phần thuế vốn đã nằm trong tiền hàng. Không lấy khoản tiền còn thu qua thẻ sau dùng phiếu quà tặng gọi là “giá hàng sau giảm”. Không tự tạo dòng “phụ thu làm tròn” để bù mọi sai lệch do các nơi tính khác nhau.

Nếu chính sách có một điều chỉnh làm tròn cấp thanh toán, khoản đó phải có tên, dấu, phạm vi, lý do, giới hạn và quy tắc xử lý khi hoàn. Nếu không có chính sách ấy, điều chỉnh phải bằng không và sai lệch cần được tìm nguyên nhân.

## 6. Phân bổ phần dư để bảo toàn tổng đã chốt

### 6.1. Làm tròn và phân bổ là hai quyết định khác nhau

Làm tròn đưa một kết quả về bước tiền hợp lệ. Phân bổ chia một tổng đã xác định cho các đối tượng. Nếu chia 100đ giảm giá cho ba dòng bằng nhau, không thể chỉ làm tròn riêng 33,333…đ thành 33đ rồi để mất 1đ.

Một quy tắc phân bổ mẫu theo phần dư lớn nhất:

1. Chốt tổng cần phân bổ và tập đối tượng đủ điều kiện.
2. Xác định trọng số của từng đối tượng từ cùng một cơ sở đã công bố.
3. Tính phần lý thuyết với đủ độ chính xác.
4. Gán phần nguyên theo bước tiền sao cho chưa vượt tổng cần phân bổ.
5. Phân các đơn vị tiền còn lại cho các phần dư lớn nhất; nếu bằng nhau, dùng khóa ổn định đã chọn.
6. Kiểm tra tổng phân bổ đúng tổng gốc và không đối tượng nào bị vượt quyền.

Trong ví dụ 100đ, ba dòng có khóa ổn định D1, D2, D3 và cùng trọng số. Kết quả là D1 nhận 34đ, D2 nhận 33đ, D3 nhận 33đ theo thứ tự khóa mẫu. Đổi vị trí hiển thị không được đổi người nhận đồng dư. “Dòng cuối nhận phần dư” cũng có thể là một chính sách, nhưng “cuối” phải được định nghĩa bằng dữ liệu ổn định, không tùy thứ tự trang hoặc thời điểm phản hồi.

### 6.2. Trọng số và giới hạn phải thuộc cùng một hợp đồng

Trọng số có thể là tiền hàng trước giảm, sau giảm cấp dòng hoặc một tiêu chí được phê duyệt khác. Không tự mặc định trọng số luôn bằng giá niêm yết. Dòng bị loại khỏi mã không được nhận phần giảm của mã đó.

Nếu tổng giảm lớn hơn số tiền đủ điều kiện, cần một luật về mức giảm tối đa và kết quả không âm. Phân bổ phần dư không tạo quyền giảm vượt tiền hàng. Nếu có nhiều ưu đãi, phải xác định thứ tự và cơ sở của lần phân bổ sau; không dùng nhầm trọng số trước một lần giảm vốn phải được trừ trước.

### 6.3. Chia tiền trong cùng một dòng để hoàn từng phần

Dòng hai chiếc có thực trả 4.137đ cần được chia thành hai phần tiền nguyên đồng, chẳng hạn 2.069đ và 2.068đ. Hai chiếc vật lý giống nhau không tự có mã sê-ri khác nhau; đây có thể chỉ là hai **suất phân bổ tiền** của dòng, được định danh ổn định cho mục đích lượng và hoàn.

Chính sách phải nói cách chọn suất khi trả một chiếc, hoặc cách tính hoàn lũy kế để phần cuối nhận đúng phần dư. Ví dụ mẫu chọn suất chưa dùng có số thứ tự nhỏ nhất theo danh sách cố định. Hai lần trả liên tiếp được chấp thuận sẽ lần lượt có giá trị 2.069đ và 2.068đ. Nếu xử lý một lần trả cả hai, tổng là 4.137đ.

Không được chạy lại phép chia rồi chọn 2.069đ cho cả hai lần. Không được giải phóng quyền tiền của một suất đang có yêu cầu hoàn chưa rõ kết quả rồi cấp thêm cho yêu cầu khác. Tổng đã hoàn cộng nghĩa vụ đang xử lý cho cùng lượng không được vượt quyền hoàn lịch sử được cấp cho lượng đó.

## 7. Sản phẩm mẫu: từ đơn giá có phần lẻ đến hoàn từng chiếc

### 7.1. Dữ kiện và chính sách giả định

Cửa hàng có hai chào bán cùng người bán, cùng tiền tệ VND:

| Dòng | Lượng khách chọn | Giá nguồn mỗi chiếc | Tiền nguồn sau nhân |
|---|---:|---:|---:|
| A | 3 chiếc | 3.333,5đ | 10.000,5đ |
| B | 2 chiếc | 2.222,5đ | 4.445đ |

Chính sách RND-01 của ca này quy định:

- Tiền hàng được làm tròn **theo dòng sau nhân lượng**, nguyên đồng; số dương đúng nửa đồng thì tăng độ lớn.
- Giá nguồn được phép có phần lẻ; đơn giá nguồn không bị sửa thành đơn giá giao dịch trước phép nhân.
- Mã CART1000 giảm 1.000đ khi tổng tiền hàng trước giảm **đã làm tròn theo dòng** đạt ít nhất 14.000đ. Cả A và B đủ điều kiện và được phép kết hợp mã với giá nguồn.
- Khoản giảm được phân bổ tỷ lệ theo tiền hàng trước giảm đã làm tròn; dùng phần dư lớn nhất, đồng hạng theo khóa dòng ổn định.
- Không có thuế tách riêng hoặc khoản thuế cần cộng thêm trong ca; phí giao nguồn là 555,5đ cho cả đơn, được làm tròn thành 556đ.
- Đơn chỉ được nhận khi giữ đủ toàn bộ lượng khách đã xác nhận. Không tự giảm lượng hoặc đặt phần còn lại.
- Khách trả đủ một lần bằng một nguồn tiền. Sau giao, cho phép trả từng chiếc được chấp thuận; bảo lưu ưu đãi của hàng giữ lại và không hoàn phí giao trong ca mẫu.
- Suất phân bổ trong dòng được đánh số ổn định; khi trả một chiếc không có định danh vật lý, chọn suất chưa dùng có số nhỏ nhất. Cùng một suất không thể vừa được hoàn xong vừa được cấp cho yêu cầu mới.

Đây là một ca độc lập, không trộn tiền với các ví dụ USD hoặc ví dụ thuế ở phần trước.

### 7.2. Tính tiền đúng tại các cấp

| Bước | A | B | Tổng |
|---|---:|---:|---:|
| Tiền nguồn của dòng | 10.000,5đ | 4.445đ | 14.445,5đ |
| Tiền hàng chốt theo dòng | 10.001đ | 4.445đ | 14.446đ |
| Phần giảm lý thuyết | Khoảng 692,302367đ | Khoảng 307,697633đ | 1.000đ |
| Phần nguyên phân trước | 692đ | 307đ | 999đ |
| Đồng dư được phân thêm | 0đ | 1đ | 1đ |
| Giảm cuối cùng | 692đ | 308đ | 1.000đ |
| Tiền hàng thực trả | 9.309đ | 4.137đ | 13.446đ |

B nhận đồng dư vì phần dư của B lớn hơn, không phải vì B rẻ hơn hay đứng sau trên màn hình. A có ba suất thực trả 3.103đ; B có hai suất 2.069đ và 2.068đ theo chính sách đã chọn.

```text
Tổng hàng chốt:                  14.446đ
Trừ CART1000:                    1.000đ
Tiền hàng sau giảm:             13.446đ
Cộng phí giao đã chốt:             556đ
Tổng khách xác nhận và phải trả:14.002đ
```

Không làm tròn tổng nguồn 14.445,5đ rồi phân bổ ngược thay cho tiền dòng đã chốt. Trong ca này phép làm tròn tổng nguồn cũng tình cờ ra 14.446đ; điều đó không chứng minh hai chính sách luôn tương đương. Cần giữ các ca phản ví dụ ở mục 5.

### 7.3. Những bằng chứng của đơn đã nhận

Tại điểm chấp nhận O1, hệ thống cần giữ được:

- Dòng, lượng, SKU/chào bán, tiền tệ và giá nguồn đã dùng.
- Tiền hàng chốt 10.001đ và 4.445đ; tổng cơ sở xét mã 14.446đ.
- Quyền dùng CART1000, tổng giảm 1.000đ, phân bổ 692đ/308đ và phương pháp chia phần dư.
- Tiền hàng thực trả 9.309đ/4.137đ; lịch hoặc quy tắc suất phân bổ của từng dòng.
- Phí giao 556đ, tổng 14.002đ, phiên bản RND-01 và bằng chứng khách xác nhận.
- Mã yêu cầu nhận đơn, tham chiếu giữ tồn và khoản thu thực tế khi thanh toán thành công.

Chỉ lưu tổng 14.002đ không đủ giải thích tiền của một chiếc B. Chỉ lưu đơn giá hiển thị cũng không đủ khôi phục phần giảm và đồng dư.

### 7.4. Hai lần trả kế tiếp trong cùng đơn O1

Sau khi O1 đã được thu đủ và giao đủ, khách được chấp thuận trả một B. Theo quy tắc suất, yêu cầu RT1 dùng B-1, có quyền hoàn 2.069đ. Khi bên thanh toán chưa xác nhận, ghi nhận nghĩa vụ hoặc đang xử lý; không báo khách đã nhận tiền.

Sau xác nhận RT1 thành công:

| Thành phần đối chiếu | Giá trị |
|---|---:|
| Tiền hàng A giữ lại | 9.309đ |
| Tiền hàng của B-2 còn giữ | 2.068đ |
| Phí giao không hoàn | 556đ |
| Đã hoàn B-1 | 2.069đ |
| Tổng đối chiếu | 14.002đ |

Một yêu cầu RT2 khác sau đó trả nốt B-2 chỉ được hoàn 2.068đ. Khi cả hai thành công, tổng hoàn B là 4.137đ; A cộng phí còn giữ là 9.865đ; 4.137 + 9.865 = 14.002đ.

Callback thành công của RT1 đến lại không làm phát sinh 2.069đ lần nữa. Yêu cầu RT2 đến trong lúc RT1 chưa rõ kết quả phải nhận ra B-1 đã được dành cho RT1; không chiếm lại cùng quyền tiền bằng một mã khác.

### 7.5. Một biến thể trước chấp nhận, không phải hoàn tiền

Xét **nhánh giỏ độc lập trước nhận đơn**, chưa tạo O1 và chưa thu tiền. Khách bỏ một B:

- A vẫn ba chiếc: tiền hàng chốt 10.001đ.
- B còn một chiếc: 2.222,5đ → 2.223đ.
- Tổng tiền hàng mới là 12.224đ, dưới ngưỡng 14.000đ nên không có CART1000.
- Phí vẫn 556đ theo giả định nhánh này; tổng mới là 12.780đ.

Phải trình bày tổng và việc mất mã để khách xác nhận. Đây không phải lấy tổng 14.002đ trừ “tiền hoàn” 2.069đ. Giao dịch cũ chưa tồn tại; cơ sở, lượng và quyền ưu đãi của giỏ mới đều cần tính lại. Ngược lại, trả một B sau khi O1 đã mua không được dùng phép tính giỏ mới 12.780đ để truy thu phần ưu đãi đã cam kết.

### 7.6. Gói quy tắc đầu-cuối để bàn giao

Bảng dưới là sản phẩm đặc tả cho cùng ca O1, không phải các phép tính độc lập cộng thêm vào O1. Dữ kiện tiền và chính sách đầu vào giữ nguyên ở mục 7.1; mỗi dòng chỉ rõ điểm quyết định và bằng chứng cần nghiệm thu.

| Mã quy tắc | Cho trước và khi nào | Kết quả đầu ra phải quan sát được |
|---|---|---|
| RND-AC1 | Giỏ A3/B2 đã có giá nguồn, quyền CART1000 và đủ tồn; khách xác nhận phiên bản V1 | Báo giá có dòng 10.001đ/4.445đ, giảm 692đ/308đ, phí 556đ và tổng 14.002đ. Chỉ nhận O1 cùng V1 khi giữ đủ cả A3/B2; lưu RND-01 và bằng chứng chấp nhận |
| RND-AC2 | O1 đã được nhận; bên thanh toán xác nhận thu đủ 14.002đ | Ghi một khoản thu thực tế theo tham chiếu. Gửi lại yêu cầu nhận đơn hoặc kết quả thu không tạo thêm đơn, giữ tồn, phân bổ phần dư hay khoản thu |
| RND-AC3 | O1 đã giao đủ; một B được chấp thuận trả, chưa có lần trả trước | Dành suất B-1 và nghĩa vụ RT1 2.069đ. Trước kết quả tiền chỉ ghi phải hoàn hoặc đang hoàn, không ghi đã hoàn |
| RND-AC4 | RT1 đang chờ rồi nhận thành công hai lần cùng tham chiếu | Lũy kế hoàn chỉ 2.069đ; B-1 đã dùng. B-2 giữ quyền 2.068đ; A, B-2 và phí còn 11.933đ. Tổng hoàn cộng phần giữ vẫn 14.002đ |
| RND-AC5 | Sau RT1 thành công, yêu cầu khác trả nốt B còn lại được chấp thuận | RT2 dùng B-2, hoàn thêm 2.068đ theo cùng phân bổ lịch sử. Sau xác nhận thành công: hoàn B 4.137đ, giữ A và phí 9.865đ; đổi luật hiện hành không chia lại đồng dư |
| RND-AC6 | Nhánh độc lập chưa nhận đơn; bỏ một B rồi phản hồi V1 về muộn | Báo giá mới 12.780đ, không có CART1000; cần khách xác nhận phiên bản mới. Không áp lại 14.002đ của V1 và không gọi chênh lệch trước mua là khoản hoàn |

**Vì sao chọn thiết kế này?**

1. **Giữ cấp dòng làm căn cứ tổng:** A và B được chốt riêng trước xét mã, nên mọi nơi nhận đơn đối chiếu được 14.446đ cơ sở; không đổi chính sách chỉ vì một ví dụ cấp giỏ tình cờ cho cùng số.
2. **Tách phân bổ mã khỏi làm tròn giá:** 1.000đ là tổng giảm đã xác định; 692đ/308đ là cách chia bảo toàn tổng. Nếu làm tròn độc lập từng phần rồi chấp nhận thiếu/thừa, quyền giảm không còn bằng mã đã hứa.
3. **Gắn tiền vào suất ổn định:** B-1/B-2 không phải hai giá bán khác nhau mà là bằng chứng chia 4.137đ thành các phần tiền hợp lệ. Cách đó giúp hai lần trả cộng đúng tổng và không phụ thuộc sắp xếp trên màn hình.
4. **Tách nghĩa vụ khỏi kết quả tiền:** Giữ phần tiền đang dành cho RT1 ngăn yêu cầu khác chiếm lại cùng suất trong lúc timeout; kết quả gửi lặp chỉ cập nhật cùng nghĩa vụ, không sinh thêm quyền hoàn.

**Nhánh ngoại lệ cần giao cùng đặc tả:** Nếu RT1 chưa rõ kết quả mà một yêu cầu mới cũng nhắm B-1, giữ trạng thái chờ cùng tham chiếu để đối soát, không cấp B-1 lần nữa. Một yêu cầu thật sự nhắm B-2 chỉ được dùng quyền riêng 2.068đ sau khi kiểm đủ lượng còn được trả; không chọn 2.069đ chỉ vì phép chia lại thuận tiện. Ở nhánh độc lập trước nhận đơn, nếu tranh tồn khiến không giữ đủ B2, không nhận O1 theo tổng cũ và không tự bỏ B: trả kết quả thiếu hàng; nếu khách chọn giỏ khác thì tính lại và xác nhận tổng của giỏ đó.

## 8. Đặt đúng luồng và thời điểm tái tính

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ngữ cảnh mua"] --> B["Kiểm tra giá nguồn, lượng và cơ sở tiền"]
    B --> C{"Đủ dữ kiện có thẩm quyền?"}
    C -- "Không" --> D["Giữ trạng thái chưa thể chốt; không biến thiếu giá thành 0"]
    C -- "Có" --> E["Gộp đúng dòng, tính nguồn và làm tròn theo hợp đồng"]
    E --> F["Xét quyền ưu đãi và phân bổ tổng giảm, phần dư"]
    F --> G["Chốt thuế hoặc phí đúng cơ sở và cộng tổng"]
    G --> H["Trình bày tổng cùng phiên bản để khách xác nhận"]
    H --> I{"Điểm nhận đơn: cùng phiên bản và đủ tồn?"}
    I -- "Không" --> J["Không nhận theo tổng cũ; trả kết quả hoặc báo giá mới"]
    I -- "Có" --> K["Nhận một đơn và lưu căn cứ tiền lịch sử"]
    K --> L["Ghi khoản thu có tham chiếu; không nhân đôi khi gửi lại"]
    L --> M["Hủy hoặc trả phần được chấp thuận: dùng phân bổ gốc"]
    M --> N["Đối chiếu nghĩa vụ, kết quả hoàn và quyền tiền còn lại"]
```

Một phản hồi tính tiền đến muộn cho phiên bản giỏ cũ không được ghi đè tổng của lượng mới. Thay địa chỉ, phương thức giao, người bán, nhóm khách hoặc phương thức trả tiền có thể làm đổi thành phần cần tính; chính sách xác định thay đổi nào buộc lập báo giá mới.

Nếu hệ thống giữ giá bằng một báo giá có hạn, phải định nghĩa rõ phạm vi giữ cả đơn giá hay cả tổng, ưu đãi và phí nào. Giữ một giá nguồn không tự giữ quyền mã giảm hoặc lượng tồn. Hết hạn báo giá cũng không được tự sửa tiền của đơn đã được nhận hợp lệ trước đó.

Khi cần điều chỉnh đơn đã nhận, phải có một nghiệp vụ thay đổi được cho phép, lưu chênh lệch và sự chấp thuận cần thiết. Không chạy lại toàn giỏ bằng chính sách mới rồi ghi đè lịch sử để làm cho tiền đang thu “khớp” giao diện.

## 9. Tranh chiếc cuối và gửi lại có thể phá bảo toàn tiền thế nào?

### 9.1. Tổng đúng không bảo đảm quyền mua đúng

Trong nhánh kiểm thử độc lập, tồn B chỉ còn một chiếc, hai khách cùng chọn một B với cùng báo giá. Điểm nhận đơn phải bảo đảm tổng lượng nhận không vượt một chiếc. Khách thua không được có một khoản thu mới chỉ vì báo giá hợp lệ về số học.

Nếu chính sách toàn giỏ yêu cầu đủ mọi dòng, thiếu B khiến lần nhận giỏ đó không thành công. Không tự bỏ B, giữ mã giảm cũ rồi thu tiền A theo một tổng chưa được xác nhận. Nếu cửa hàng cho mua phần còn lại, cần bước chọn và xác nhận một giỏ mới, với mã và làm tròn theo đúng lượng mới.

### 9.2. Cùng ý định không được tạo thêm một phân bổ độc lập

Một yêu cầu nhận đơn thành công rồi bị mất phản hồi có thể được gửi lại. Cùng mã và cùng nội dung phải nối về O1, cùng lượng giữ và cùng căn cứ tiền, không sinh O2 với phân bổ phần dư mới. Nếu giá nguồn hoặc chính sách hiện hành đổi trong lúc gửi lại, đó không phải lý do để đổi tổng của giao dịch đã thành công.

Cùng mã nhưng nội dung đổi lượng hoặc địa chỉ phải được nhận diện xung đột, không coi là tiếp tục an toàn của lần cũ. Nếu lần trước chưa có kết quả cuối, cần xác minh trạng thái thay vì đồng thời tạo hai giao dịch theo hai tổng.

### 9.3. Chống lặp ở nghĩa vụ hoàn, không chỉ ở thông báo kết quả

Có thể nhận hai thông báo thành công cùng tham chiếu hoặc nhận hai yêu cầu khác mã nhưng cùng nhắm một lượng B. Vì vậy cần bảo vệ cả lượng còn được trả, suất tiền đã dành, nghĩa vụ hoàn và kết quả thực tế.

Khi một yêu cầu hoàn chưa rõ thành công hay thất bại, không tạo thêm yêu cầu mới cho cùng nghĩa vụ chỉ để thử lại bằng một mã khác. Phải nối đúng tham chiếu và đối soát. Phần dư không được dùng như khoản “bù” sau mỗi lần thử.

## 10. Mô hình thông tin và bảng quyết định để bàn giao

### 10.1. Lưu đủ để giải thích, không nhất thiết lưu mọi bước trung gian

| Nhóm thông tin | Dữ liệu cần truy được | Lý do |
|---|---|---|
| Ngữ cảnh | Tiền tệ, bước tiền, cơ sở thuế, chào bán, lượng, phiên bản giỏ | Không tính đúng số cho sai đối tượng |
| Giá | Nguồn giá, độ chính xác nguồn, thời điểm/phiên bản áp dụng | Giải thích đơn giá có phần lẻ hoặc giá đổi |
| Chính sách làm tròn | Phương pháp, cấp, thứ tự, phiên bản | Tái hiện được kết quả đúng tại biên |
| Dòng tiền hàng | Nguồn sau nhân, tiền chốt, tổng giảm và thực trả | Đối chiếu từ giá đến tiền dòng |
| Phân bổ | Tập đủ điều kiện, trọng số, khóa đồng hạng, phần được gán | Giải thích đồng dư và không đổi theo sắp xếp |
| Tổng | Tiền hàng, thuế cộng thêm nếu có, phí, điều chỉnh hợp lệ, tổng xác nhận | Khách và bên thu tiền cùng hiểu một tổng |
| Sau mua | Lượng được trả, phần tiền còn lại, nghĩa vụ/kết quả hoàn và tham chiếu | Không hoàn vượt, không dùng lại phần đã dành |

Đội dự án có thể chọn lưu kết quả cần thiết cộng phiên bản bất biến để tái hiện, hoặc lưu một bản phân bổ đủ chi tiết. Quyết định tối thiểu là sau này vẫn chứng minh được số đã cam kết và quyền còn lại, kể cả khi bảng giá hoặc thuật toán hiện hành thay đổi.

### 10.2. Bảng quyết định mẫu

| Tình huống | Kết quả cần có | Kết quả bị cấm |
|---|---|---|
| Giá nguồn có phần lẻ, chính sách chốt theo dòng | Nhân lượng rồi làm tròn một lần ở dòng | Làm tròn đơn giá vì màn hình chỉ hiện nguyên đồng |
| Hai mục giỏ tương đương về điều kiện bán | Gộp theo khóa đã định trước khi tính | Khách thay tổng chỉ bằng tách thao tác thêm giỏ |
| Tổng giảm 100đ chia ba trọng số bằng nhau | 34/33/33 theo khóa ổn định mẫu | 33/33/33 hoặc chọn phần dư theo vị trí hiển thị |
| Nguồn giá chưa rõ | Báo chưa thể chốt và nêu dữ kiện cần có | Lấy 0 rồi tính một đơn hợp lệ |
| Tổng đổi trước nhận đơn | Lập phiên bản và lấy xác nhận phù hợp | Thu theo tổng mới dù khách chỉ xác nhận tổng cũ |
| Cùng yêu cầu nhận đơn thành công gửi lại | Trả cùng giao dịch, không tạo thêm tiền hoặc giữ | Tính lại và nhận thêm một đơn |
| Trả B-1 của O1 | Nghĩa vụ 2.069đ theo phân bổ gốc | Hoàn 2.223đ từ giá nguồn một chiếc đã làm tròn |
| RT1 chưa rõ kết quả, RT2 nhắm cùng suất | Phát hiện quyền đã dành và phối hợp xử lý | Lập hai nghĩa vụ độc lập cho cùng lượng |
| Trả nốt B-2 sau RT1 thành công | Nghĩa vụ 2.068đ, tổng B đúng 4.137đ | Lặp 2.069đ và hoàn thừa một đồng |
| Giá hoặc luật mới có hiệu lực sau O1 | Dùng cho giao dịch mới theo phạm vi | Sửa thực trả lịch sử hoặc phân bổ lại tiền đã hoàn |

## 11. Tiêu chí nghiệm thu và bằng chứng quan sát

Các ca không nói là tiếp nối phải được khởi tạo độc lập. Bộ kiểm thử cần kiểm cả từng khoản lẫn tổng, không chỉ so một số ở nút thanh toán.

| Mã | Cho trước và hành động | Kết quả quan sát được |
|---|---|---|
| LT-01 | Giá nguồn 0,335 USD, lượng ba; chọn chính sách U ở mục 4 | Dòng 1,02 USD; không xuất hiện kết quả 1,01 của chính sách L |
| LT-02 | Cùng dữ kiện, ca độc lập chọn L | Dòng 1,01 USD; giao diện và đơn dùng cùng hợp đồng |
| LT-03 | Giá trị chính xác 2,345 và bước 0,01 | Hai phương pháp ở mục 3 cho đúng 2,35 và 2,34 tương ứng |
| LT-04 | Ba dòng 3.333,5đ, hợp đồng theo dòng | Tổng 10.002đ; không tự đổi thành 10.001đ cấp giỏ |
| LT-05 | Một SKU được thêm nhiều lần với điều kiện bán giống nhau | Khóa gộp tạo cùng tiền như một lần thêm đủ lượng; khác người bán không bị gộp sai |
| LT-06 | 100đ chia ba dòng bằng nhau rồi khách đổi thứ tự hiển thị | Phân bổ vẫn 34/33/33 theo cùng khóa, tổng đúng 100đ |
| LT-07 | Giỏ A3/B2 của mục 7, đủ tồn và quyền mã | Tiền dòng 10.001/4.445, giảm 692/308, phí 556, tổng 14.002đ |
| LT-08 | Dùng cơ sở xét mã là tiền dòng đã chốt; ca độc lập chỉ có một dòng với tiền nguồn 9.999,5đ chốt thành 10.000đ, ngưỡng 10.000đ | Đủ ngưỡng theo chính sách của ca; nếu một chính sách khác xét nguồn thì phải có ca và nhãn riêng |
| LT-09 | Nhánh giỏ chưa nhận bỏ một B | Hàng 12.224đ, không có mã, tổng 12.780đ; không coi chênh lệch là tiền hoàn |
| LT-10 | Phản hồi A3/B2 đến sau khi đã chọn A3/B1 | Không ghi đè tổng mới bằng 14.002đ của phiên bản cũ |
| LT-11 | Hai khách tranh một B còn lại | Chỉ tối đa một lượng B được nhận; bên thua không có khoản thu mới hoặc đơn tự bỏ B |
| LT-12 | O1 thành công, gửi lại cùng mã/nội dung sau khi chính sách đổi | Trả cùng O1 và tổng lịch sử; không phát sinh giữ, đơn hoặc thu mới |
| LT-13 | Gửi cùng mã nhận đơn nhưng sửa lượng | Phản hồi xung đột có thể nhận diện; không cập nhật âm thầm đơn cũ |
| LT-14 | O1 đã thu và giao đủ; chấp thuận trả B-1 | Nghĩa vụ 2.069đ; chưa có xác nhận không ghi đã hoàn |
| LT-15 | Nhận xác nhận RT1 thành công hai lần | Lũy kế chỉ 2.069đ một lần, B-1 không được cấp lại |
| LT-16 | RT2 trả nốt B-2 sau RT1 thành công | Hoàn thêm 2.068đ; tổng B 4.137đ, giữ A và phí 9.865đ |
| LT-17 | Hai yêu cầu cùng nhắm một suất trong lúc kết quả tiền chưa rõ | Không vượt lượng hoặc quyền tiền; trạng thái chờ và tham chiếu đối soát rõ |
| LT-18 | Đổi luật làm tròn hoặc giá hôm nay rồi mở O1 để trả hàng | Kết quả hoàn vẫn bám RND-01/phân bổ lịch sử, không chia lại nguồn theo luật mới |

Bằng chứng nên gồm phiên bản giỏ/đơn, cấu hình chính sách của ca, các thành phần tiền, phân bổ phần dư và các tham chiếu giao dịch. Không cần ghi dư thông tin cá nhân của khách chỉ để chứng minh một phép tính.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong nghiệp vụ | Cách sửa |
|---|---|---|
| Chỉ ghi “làm tròn hai số” | Không biết đúng giữa, sai bước tiền hoặc sai cấp | Viết hợp đồng cho từng khoản và ca đúng biên |
| Dùng đơn giá hiển thị làm giá nguồn | Tổng đổi vì rút gọn giao diện | Tách nguồn, kết quả giao dịch và cách hiển thị |
| Làm tròn lại ở mọi màn hình | Một tổng bị biến đổi nhiều lần | Dùng căn cứ tiền có phiên bản, chỉ tính lại khi nghiệp vụ yêu cầu |
| Để số lần bấm thêm giỏ quyết định số dòng | Tách/gộp tùy ý làm đổi tổng | Xác định khóa gộp theo điều kiện bán trước tính |
| Cộng nguồn toàn giỏ dù đã chọn tiền theo dòng | Tổng dòng không bằng tổng thu | Chọn rõ cấp tổng có thẩm quyền và phân bổ ngược nếu cần |
| Mỗi phần giảm tự làm tròn độc lập | Tổng giảm thiếu hoặc thừa so với mã | Chốt tổng rồi phân bổ phần dư có bảo toàn |
| Dùng dòng cuối màn hình nhận dư | Đổi sắp xếp làm đổi tiền hoặc hoàn | Chọn khóa ổn định và lưu kết quả lịch sử |
| Thấy chênh một đồng thì thêm phụ phí | Che lỗi tính và tạo khoản thu chưa được chấp nhận | Chỉ dùng điều chỉnh khi có chính sách hợp lệ, nêu rõ thành phần |
| Cộng thuế lên giá vốn đã gồm thuế | Thu tiền hai lần một thành phần | Xác định cơ sở giá và quan hệ giữa phần thuế với tổng |
| Hoàn theo bình quân đã rút gọn | Nhiều lần trả không cộng về tổng gốc | Dùng suất phân bổ hoặc quy tắc lũy kế giữ phần dư |
| Coi timeout hoàn là thất bại chắc chắn | Tạo lần hoàn mới và hoàn vượt tiền | Giữ quyền của nghĩa vụ chưa rõ, nối tham chiếu và đối soát |
| Tính lại giỏ hiện hành khi trả đơn cũ | Thu hồi ưu đãi hoặc đổi tiền lịch sử | Tách trước/sau cam kết; dùng căn cứ đã nhận cho phần trả |

## Bài thực hành

### Bài 1. Cùng một nguồn, ba cách cộng

Một cửa hàng giả định thu USD theo bước 0,01; số dương dùng gần nhất, đúng giữa tăng độ lớn. Hai dòng độc lập D1 và D2 đều có giá nguồn 0,335 USD/chiếc, mỗi dòng lượng ba. D1 và D2 thuộc hai chào bán khác nhau nên không được gộp. Không có thuế cộng thêm, ưu đãi hoặc phí.

1. Tính tổng khi chốt đơn giá trước nhân.
2. Tính tổng khi chốt từng dòng sau nhân.
3. Tính tổng khi cộng cả hai giá trị dòng nguồn rồi mới làm tròn cấp đơn.
4. Viết hai câu đặc tả giúp tránh dùng lẫn ba kết quả. Nếu chỉ hiển thị đơn giá 0,34 USD, cần xử lý kỳ vọng nào?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Đơn giá mỗi chào bán chốt 0,34; mỗi dòng 1,02; tổng 2,04 USD.
2. Mỗi dòng nguồn 1,005 chốt 1,01; tổng 2,02 USD.
3. Tổng nguồn 1,005 + 1,005 = 2,010; chốt 2,01 USD. Nếu chọn hợp đồng này, cần quy tắc phân bổ 2,01 về hai dòng để hủy/hoàn; không tự cho mỗi dòng 1,01 rồi vẫn thu tổng 2,01 mà không giải thích chênh.
4. Ví dụ câu thứ nhất: “Tiền hàng chốt theo từng dòng sau khi nhân giá nguồn với lượng; tổng hàng là tổng tiền dòng đã chốt, không chốt lại từ tổng nguồn.” Câu thứ hai: “Giá hiển thị không thay giá nguồn và mọi bước tạo đơn phải dùng cùng phiên bản chính sách.” Chỉ hiện 0,34 dễ khiến khách hiểu ba chiếc thành 1,02; cần hiển thị cơ sở giá đủ chính xác hoặc giải thích tiền dòng theo hợp đồng, không gọi giá rút gọn là đơn giá giao dịch cố định nếu không đúng.

</details>

### Bài 2. Một đồng dư và ba lần trả

Ca độc lập dùng VND, nguyên đồng. Ba dòng X, Y, Z có tiền hàng chốt trước giảm bằng nhau, mỗi dòng 100đ; mỗi dòng một chiếc. Một mã giảm đúng 100đ áp cả ba. Phân bổ theo phần dư lớn nhất; đồng hạng theo khóa X, Y, Z. Không có thuế/phí. Khách đã trả đủ, nhận đủ; chính sách cho trả từng chiếc, bảo lưu ưu đãi của hàng giữ lại. Không có yêu cầu hoàn nào trước đó.

1. Phân bổ 100đ giảm và tính thực trả từng dòng, tổng khách đã trả.
2. Khách trả lần lượt Y, X rồi Z, mỗi lần đều được chấp thuận. Xác định quyền hoàn từng lần và lũy kế.
3. Sau lần Y thành công, giao diện đổi thứ tự thành Z, X, Y và chính sách phân bổ hiện hành đổi. Có chia lại phân bổ của đơn này không?
4. Kết quả hoàn Y được gửi lại hai lần hoặc timeout sau lúc gửi yêu cầu. Hai tình huống cần được phân biệt thế nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Mỗi phần lý thuyết giảm 33,333…đ. Phân phần nguyên 33/33/33 còn 1đ, X nhận dư. Giảm X/Y/Z là 34/33/33đ; thực trả 66/67/67đ; tổng trả 200đ.
2. Y hoàn 67đ, lũy kế 67đ; X hoàn 66đ, lũy kế 133đ; Z hoàn 67đ, lũy kế 200đ. Mỗi lần cần kết quả tiền xác nhận để ghi đã hoàn. Cả ba không thể đều được hoàn 67đ vì sẽ thành 201đ.
3. Không. Phân bổ lịch sử và khóa của giao dịch đã nhận là căn cứ. Đổi vị trí xem hoặc luật cho giao dịch mới không chuyển đồng dư của X sang Z.
4. Thông báo cùng kết quả Y lặp không tạo khoản hoàn mới; lũy kế giữ 67đ nếu đã thành công. Timeout chỉ nói chưa rõ kết quả, không khẳng định thất bại. Phải giữ quyền tiền cho cùng nghĩa vụ, xác minh bằng tham chiếu, không lập nghĩa vụ mới cho Y chỉ vì chưa nhận phản hồi.

</details>

### Bài 3. Tách giỏ mới, đơn cũ và chiếc cuối

Ca độc lập dùng VND, nguyên đồng; số tiền dương gần nhất và đúng nửa đồng thì tăng độ lớn. Giá nguồn A là 3.333,5đ/chiếc, B là 2.222,5đ/chiếc; nhân lượng rồi chốt từng dòng. Giỏ ban đầu A3/B2 có tiền dòng 10.001đ/4.445đ. CART1000 giảm 1.000đ nếu tổng tiền dòng trước giảm đã chốt đạt 14.000đ; cả hai dòng đủ điều kiện, phân bổ theo tỷ lệ tiền dòng và phần dư lớn nhất. Kết quả gốc giảm A/B là 692đ/308đ; thực trả A/B là 9.309đ/4.137đ. Không có thuế cộng thêm; phí giao 556đ không hoàn. Đơn O1 được nhận theo chính sách RND-01, thu một lần 14.002đ và giao đủ; sau mua bảo lưu ưu đãi hàng giữ. Ba suất A đều 3.103đ; hai suất B-1/B-2 là 2.069đ/2.068đ, dùng suất chưa dùng có số nhỏ nhất khi trả. Mỗi câu là một nhánh độc lập trừ câu nêu rõ tiếp nối; nhánh chưa nhận đơn chưa thu tiền.

1. Chưa nhận đơn, khách đổi A từ ba còn hai chiếc, B giữ hai chiếc. Phí vẫn 556đ, ngưỡng mã vẫn 14.000đ. Tính tổng mới và bước xác nhận cần có.
2. O1 đã trả 14.002đ và giao đủ. Khách được chấp thuận trả một B, rồi sau lần hoàn thứ nhất thành công trả nốt B còn lại. Tính hai khoản hoàn và khoản giữ cuối cùng.
3. Trong nhánh trước nhận, tồn B chỉ còn một và hai khách cùng mua một B; thiết kế hai tiêu chí nghiệm thu về cam kết hàng và tiền. Không cần tính tổng giỏ cho nhánh này.
4. Với O1 đã thành công, giá và quy tắc làm tròn hiện hành thay đổi; cùng mã nhận O1 được gửi lại. Kết quả nào chứng minh không tạo lại giao dịch? Nếu cùng mã nhưng sửa lượng thì sao?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. A nguồn 3.333,5 × 2 = 6.667đ, không có phần lẻ sau nhân; B 4.445đ. Tổng hàng 11.112đ, dưới 14.000 nên không có CART1000. Cộng phí 556 thành 11.668đ. Lập phiên bản giỏ mới, giải thích mất mã và lấy xác nhận tổng mới trước nhận; không dùng phân bổ của O1.
2. B-1 hoàn 2.069đ; B-2 hoàn 2.068đ. Tổng hoàn 4.137đ; A cùng phí giữ 9.865đ. Hai phần cộng về 14.002đ. Mỗi nghĩa vụ gắn lượng/suất và tham chiếu, kết quả lặp không làm tăng lũy kế.
3. Tiêu chí thứ nhất: khi hai yêu cầu tranh một B, chỉ tối đa một chiếc được nhận và tổng lượng giữ hợp lệ không vượt một. Tiêu chí thứ hai: yêu cầu thua không sinh khoản thu mới; nếu muốn mua giỏ khác thì phải có tổng/ưu đãi tính theo giỏ đó và xác nhận mới, không tự bỏ B rồi thu một số chưa được chấp thuận.
4. Cùng mã/nội dung phải trả cùng O1, tổng 14.002đ và cùng lịch sử phân bổ; không có đơn, lượng giữ hay khoản thu thứ hai. Sửa lượng bằng mã cũ là xung đột nội dung; không coi đó là lần gửi lại an toàn và không âm thầm sửa O1. Luật mới chỉ phục vụ giao dịch mới trong phạm vi của nó.

</details>

### Bài 4. Thiết kế hợp đồng khi ngưỡng và đồng dư cùng nằm ở biên

Ca độc lập dùng VND, nguyên đồng; mọi số dương làm tròn gần nhất, đúng nửa đồng thì tăng độ lớn. Một người bán có C giá nguồn 1.499,75đ/chiếc, lượng hai; D giá nguồn 1.000,4đ/chiếc, lượng một. Chính sách chốt từng dòng sau nhân, gộp các mục cùng điều kiện trước tính. Mã M101 giảm 101đ nếu tổng tiền dòng trước giảm đã chốt đạt ít nhất 4.000đ; cả hai dòng được áp, chia theo tỷ lệ tiền chốt và phần dư lớn nhất, đồng hạng theo khóa C rồi D. Không có thuế cộng thêm. Phí nguồn 100,5đ được chốt riêng; không có điều chỉnh làm tròn cấp thanh toán. Khi trả sau giao, bảo lưu ưu đãi hàng giữ, không hoàn phí, dùng phân bổ lịch sử và suất chưa dùng có số nhỏ nhất. Một nguồn tiền trả đủ đơn; chưa có khoản hoàn trước đó.

1. Lập bảng giá nguồn, tiền dòng chốt, cơ sở xét mã, phân bổ 101đ, tiền sau giảm và tổng xác nhận. Giải thích dòng nhận đồng dư.
2. Đề xuất suất thực trả của C và một phép đối chiếu khi một C được trả sau giao, gồm khoản hoàn, tiền còn giữ và trạng thái khi chưa có kết quả tiền.
3. Trong nhánh độc lập chưa nhận đơn, bỏ một C, giữ nguyên D và phí. Tính lại tổng; giải thích vì sao không trừ tiền hoàn ở câu 2 khỏi tổng gốc.
4. Viết hai ca Given–When–Then: đổi vị trí dòng trên màn hình; hai yêu cầu khác mã cùng nhắm một suất C khi hoàn chưa rõ kết quả. Nêu bằng chứng chứng minh tổng và quyền tiền được bảo toàn.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. C nguồn 1.499,75 × 2 = 2.999,5đ, chốt 3.000đ; D nguồn 1.000,4đ, chốt 1.000đ. Cơ sở 4.000đ đạt ngưỡng bằng biên. Giảm lý thuyết C/D là 75,75đ/25,25đ; phần nguyên 75đ/25đ còn 1đ, C nhận đồng dư vì 0,75 lớn hơn 0,25. Giảm cuối 76đ/25đ, tổng đúng 101đ. Thực trả C/D 2.924đ/975đ, hàng sau giảm 3.899đ. Phí 100,5đ chốt 101đ; tổng xác nhận 4.000đ. Tổng bằng cơ sở xét mã chỉ là trùng hợp vì phí bằng khoản giảm, không cho phép dùng tổng sau phí làm cơ sở.
2. C chia thành C-1/C-2, mỗi suất 1.462đ vì 2.924 chia đều được. Trả C-1 có nghĩa vụ 1.462đ; trước xác nhận tiền chỉ ghi đang xử lý. Sau thành công, còn C-2 1.462đ + D 975đ + phí 101đ = 2.538đ. Hoàn 1.462đ cộng giữ 2.538đ bằng 4.000đ; D vẫn giữ phân bổ giảm gốc 25đ.
3. C một chiếc nguồn 1.499,75đ chốt 1.500đ, D 1.000đ; cơ sở 2.500đ không đạt ngưỡng nên không có M101. Phí 101đ, tổng mới 2.601đ, cần xác nhận trước nhận. Nhánh này chưa mua, lượng và quyền mã thay đổi; không có nghĩa vụ hoàn lịch sử. Lấy 4.000 trừ 1.462 thành 2.538đ là dùng sai phân bổ sau mua cho giỏ mới.
4. Ca thứ nhất: Cho giỏ C2/D1 và chính sách nêu trên, khi đổi vị trí D lên trước C thì giảm vẫn C 76đ/D 25đ và tổng 4.000đ; bằng chứng là cùng khóa dòng, phiên bản và bảng phân bổ. Ca thứ hai: Cho C-1 đã dành cho RF1 1.462đ, kết quả chưa rõ, khi RF2 khác mã cũng nhắm C-1 thì không phát sinh nghĩa vụ tiền độc lập lần hai; giữ tham chiếu RF1 để đối soát. Bằng chứng gồm suất được dành, lượng trả, nghĩa vụ đang mở và khoản hoàn lũy kế; đổi mã yêu cầu không tạo thêm lượng hay tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ghi “giá nguồn có bốn chữ số thập phân, thu hai chữ số” vẫn chưa đủ để tính dòng ba chiếc?
2. Khi ba dòng có cùng giá trị nguồn, tại sao tổng các dòng đã làm tròn có thể khác tổng nguồn rồi mới làm tròn?
3. Vì sao khóa đồng hạng của phần dư không nên dựa vào vị trí cuối trên giao diện?
4. Nếu chỉ đổi cách hiển thị đơn giá thành ít chữ số hơn, có được tính lại thực trả của đơn đã nhận không?
5. Tại sao không nên đồng nhất làm tròn tiền hàng và làm tròn thuế thành một bước chung?
6. Hai lần trả hết một dòng phải bảo toàn điều gì khi một nghĩa vụ hoàn đang chờ kết quả?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Còn thiếu cấp làm tròn, phương pháp đúng giữa, khóa gộp và thứ tự với ưu đãi. Chốt từng đơn vị trước nhân có thể ra số khác chốt dòng sau nhân, dù cùng độ chính xác nguồn và bước tiền.
2. Làm tròn không bảo toàn phép cộng ở mọi trường hợp: mỗi dòng có thể nhận một phần tăng/giảm riêng, còn tổng nguồn chỉ được điều chỉnh một lần. Vì thế cần chọn cấp có thẩm quyền và kiểm bằng ca phản ví dụ.
3. Sắp xếp, phân trang hoặc phản hồi đến muộn có thể đổi vị trí mà không đổi giao dịch. Khóa ổn định bảo đảm cùng một tổng được chia như nhau và không chuyển đồng dư của đơn cũ giữa các đối tượng.
4. Không. Giá xem rút gọn không thay đổi giá nguồn và phân bổ lịch sử đã chấp nhận. Nếu muốn điều chỉnh giao dịch phải có nghiệp vụ được cho phép, không coi đổi định dạng là quyền sửa tiền.
5. Cơ sở giá, nhóm thuế và cấp tính có thể khác nhau; giá đã gồm thuế cũng không được cộng lại phần thuế. Phải chốt hợp đồng từng thành phần để tổng có thể đối chiếu, không dùng một luật chung che các giả định thiếu.
6. Tổng các phần hoàn được chấp thuận cho toàn lượng phải khớp quyền hoàn lịch sử, có xét phần phí/thuế được hoàn theo chính sách. Phần đang dành cho nghĩa vụ chưa rõ không được cấp lại; kết quả lặp chỉ cập nhật cùng nghĩa vụ, không cộng thêm tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi khoản ghi rõ tiền tệ, bước tiền, độ chính xác nguồn và phân biệt số xem với số được thu.
- [ ] Chốt phương pháp đúng giữa và cấp làm tròn bằng dữ kiện biên có kết quả chính xác.
- [ ] Có ca đối chứng chốt đơn giá, chốt dòng và chốt giỏ; không trộn hợp đồng giữa báo giá và nhận đơn.
- [ ] Khóa gộp phân biệt điều kiện chào bán; nhiều lần thêm cùng hàng không tự tạo thêm lần làm tròn.
- [ ] Cơ sở xét ngưỡng ưu đãi nêu rõ nguồn hay tiền đã chốt, trước hay sau giảm; có ca đúng bằng ngưỡng.
- [ ] Tổng giảm được chốt trước phân bổ; phần dư, đồng hạng và giới hạn không âm giữ đúng tổng và đúng tập đủ quyền.
- [ ] Thuế, phí và điều chỉnh thanh toán có hợp đồng riêng; không cộng thuế đã gồm hoặc tự thêm phụ phí để bù lỗi.
- [ ] Đổi thứ tự hiển thị không đổi phân bổ; phản hồi giỏ cũ không ghi đè tổng của phiên bản mới.
- [ ] Tranh tồn cuối có cả nhánh thắng và thua; không thu hoặc tự sửa lượng/tổng chưa được xác nhận cho bên thua.
- [ ] Gửi lại yêu cầu thành công trả cùng đơn và căn cứ tiền; cùng mã đổi nội dung bị nhận diện xung đột.
- [ ] Suất tiền hoặc quy tắc hoàn lũy kế bảo toàn phần dư; nhiều lần trả không vượt quyền lịch sử và đối chiếu được phần giữ.
- [ ] Nghĩa vụ hoàn đang chờ có tham chiếu và quyền tiền được dành; kết quả lặp không tạo thêm khoản hoàn hay cấp lại cùng suất.

## Kết luận

Một hợp đồng làm tròn tốt cho biết tiền được chốt ở cấp nào và phần chênh được giữ ở đâu. Đơn giá nguồn, số hiển thị, tiền dòng và tổng thu không được dùng thay thế nhau chỉ vì cùng có nhãn “giá”. Khi tổng đã được chấp nhận, phân bổ lịch sử phải đủ để hủy hoặc trả đúng phần, giữ đúng đồng dư và ngăn gửi lại làm phát sinh thêm nghĩa vụ tiền. Bộ dữ liệu tại biên cùng các phép đối chiếu từ dòng tới tổng là cách biến quy tắc đó thành một gói bàn giao có thể nghiệm thu.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu thuật ngữ và cơ chế thực tế; RND-01, ngưỡng mã, thuế và phân bổ trong bài là chính sách giả định để học, không phải mặc định áp cho mọi nền tảng hoặc quy định thuế hiện hành.

1. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts): Tra cứu các trường và chế độ làm tròn giá, làm tròn thuế, cấp tính thuế và thành phần tiền của giỏ; dùng để nhận diện các quyết định cần đặc tả riêng.
2. [Stripe — Supported currencies](https://docs.stripe.com/currencies): Tra cứu đơn vị tiền nhỏ nhất, cách biểu diễn số tiền và ngoại lệ theo tiền tệ của bên thanh toán; không giả định mọi đồng tiền đều thu hai chữ số.
3. [Shopify — Managing Basic Tax settings, Tax rounding](https://help.shopify.com/en/manual/taxes/registration/manage): Đối chiếu ví dụ làm tròn thuế theo dòng và cấp hóa đơn; dùng để thấy cùng dữ kiện có thể chênh khi cấp tính khác nhau, không suy ra nghĩa vụ thuế cho cửa hàng mẫu.
4. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn từng phần và trạng thái hoàn đang xử lý; phân biệt yêu cầu được tạo với kết quả tiền để bảo vệ phần dư và quyền hoàn của giao dịch gốc.
