# Thiết kế quy tắc cộng dồn, loại trừ và thứ tự ưu tiên ưu đãi

> **Trọng tâm:** Đặc tả kế hoạch cộng dồn, loại trừ và ưu tiên trên đúng chương trình, dòng và phần lượng của một lần mua. **Nguyên tắc cốt lõi:** Tương thích không thay thế điều kiện hoặc quyền giữ; phải so kế hoạch hoàn chỉnh trên cùng ngữ cảnh và bảo toàn phân bổ đã cam kết khi xử lý từng phần đơn.

## Mục tiêu học tập

- Phân biệt quyền cộng dồn, loại trừ, phụ thuộc, thứ tự tính và chính sách chọn kế hoạch thắng.
- Thiết kế ma trận tương thích cùng giới hạn toàn tập, phạm vi dòng/lượng và quy tắc đồng hạng ổn định.
- Tính các phương án có giảm tiền hàng và giảm phí, kiểm lại đúng ngưỡng rồi giải thích kế hoạch được chọn hoặc bị loại.
- Kiểm chứng chấp nhận nhất quán khi tranh hàng, lượt mã, quà hoặc nhận lại cùng yêu cầu.
- Đối chiếu phân bổ ưu đãi lịch sử và khoản hoàn từng phần mà không chạy lại giỏ mới hay nhân đôi nghĩa vụ tiền.

## 1. Một giỏ đủ điều kiện cho nhiều ưu đãi chưa phải một kế hoạch được phép áp dụng

Khách thêm hai áo và một túi, đăng nhập thành viên, nhập mã giảm đơn rồi chọn phương thức giao. Giỏ có thể đồng thời khớp giảm trực tiếp cho áo, mã giảm tiền hàng, giảm theo tỷ lệ và miễn phí giao. Câu “khách được cộng dồn khuyến mãi” vẫn chưa trả lời được những câu quyết định số tiền phải trả: cộng những chương trình nào, lên những đơn vị hàng nào, theo thứ tự nào, với mức trần nào, và chuyện gì xảy ra nếu tổng sau giảm không còn đạt ngưỡng miễn phí giao.

Mục tiêu của bài là đặc tả **một kế hoạch ưu đãi hợp lệ cho đúng phiên bản giỏ**, thay vì một danh sách chương trình có nhãn đang hoạt động. Người phân tích cần phân biệt ít nhất bốn kết quả:

- **Có thể tham gia:** người mua, kênh, thời điểm và ngữ cảnh thuộc phạm vi chương trình.
- **Có thể tạo quyền lợi:** có tập dòng/lượng và cơ sở tiền phù hợp để tính một mức giảm hoặc một quyền nhận quà.
- **Được chọn trong kế hoạch:** quyền lợi đó có thể đi cùng các quyền lợi khác theo chính sách cộng dồn, loại trừ và ưu tiên.
- **Đã cam kết:** kế hoạch được khách xác nhận và hệ thống chấp nhận cùng các quyền cần thiết; không chỉ là một phép tính xem trước.

Một chương trình không được chọn chưa chắc là không đủ điều kiện. Nó có thể bị chương trình khác loại trừ, bị giới hạn số lượng mã, thua chính sách lựa chọn hoặc chưa xác minh được suất sử dụng. Thông điệp cho khách và bằng chứng nghiệm thu phải gọi đúng nguyên nhân.

Đầu ra cần bàn giao gồm hợp đồng kết hợp, thứ tự tính, bảng kế hoạch ứng viên, kế hoạch thắng và phân bổ tiền tới dòng/lượng. Bài tập trung vào giỏ và quyền lợi giao dịch thương mại điện tử; không thay thế điều kiện pháp lý hoặc chính sách thương mại mà từng cửa hàng phải phê duyệt.

## 2. Tách cộng dồn, loại trừ, thứ tự và mục tiêu lựa chọn

### 2.1. Cộng dồn là quyền cùng tồn tại trong một phạm vi

Hai ưu đãi cộng dồn khi chúng được phép xuất hiện trong cùng kế hoạch ở phạm vi đang xét. Điều đó không có nghĩa chúng cùng trừ lên một con số gốc. Giảm dòng có thể tính trước giảm giỏ; giảm phí chỉ tác động tới nhóm giao tương ứng. Cần ghi cả quyền cùng tồn tại và thứ tự tính của mỗi thành phần.

Ví dụ, “giảm dòng được cộng với mã giảm đơn” có thể nghĩa là giảm trực tiếp 10% trên áo trước, rồi chia khoản giảm đơn xuống phần tiền hàng còn lại đủ quyền. Nó không có nghĩa lấy 10% trên tổng đã có thuế và phí, hoặc trừ mã giảm một lần cho mỗi áo.

### 2.2. Loại trừ cần có phạm vi và lý do

Loại trừ toàn giỏ khác với không cho cùng hưởng trên một đơn vị hàng. Một số chính sách mẫu:

| Chính sách | Phạm vi kiểm tra | Hậu quả đúng |
|---|---|---|
| Mỗi đơn chỉ nhận một ưu đãi cấp đơn | Toàn lần đặt hàng | Chọn tối đa một quyền lợi cấp đơn dù chúng phủ các dòng khác nhau |
| Không giảm hai lần trên cùng một chiếc áo | Suất số lượng của SKU/chào bán | Hai chương trình vẫn có thể phục vụ những chiếc khác nhau nếu luật cho phép chia lượng |
| Ưu đãi của nhà bán S1 không kết hợp mã toàn sàn | Giỏ có phần mua từ S1 theo quy định đã chọn | Tách rõ loại trừ toàn đơn hay chỉ phần S1; không tự suy ra từ tên chương trình |
| Quà và giảm tiền cùng chương trình chỉ được chọn một | Nhóm quyền lợi của chương trình | Chọn một phương án trong nhóm; không coi quà là một khoản tiền để cộng cơ học |
| Chỉ một mã giảm phí cho mỗi nhóm giao | Nhóm đáp ứng/giao | Nhóm giao khác có thể nhận mã khác nếu chính sách cho phép |

Nếu cửa hàng chọn loại trừ ở cấp đơn, không tự chia thành nhiều đơn để né loại trừ. Tách đơn là quyết định khác, có thể đổi phí và quyền khách, không phải một bước tối ưu ngầm.

### 2.3. Thứ tự tính không phải thứ tự ưu tiên chọn

**Thứ tự tính** trả lời khoản nào làm đầu vào cho khoản nào. **Ưu tiên chọn** trả lời quyền lợi nào được bảo vệ khi các quyền lợi không thể đi chung. Một chương trình tính cuối có thể có quyền ưu tiên cao nhất; một chương trình có số ưu tiên nhỏ hơn chưa chắc được tính trước.

Cũng phải tách **thứ tự đánh giá điều kiện**. Ngưỡng mã giảm có thể dùng tiền sau giảm dòng nhưng trước giảm cấp đơn. Ngưỡng phí có thể dùng tiền sau mọi giảm tiền hàng. Hai cơ sở khác nhau vẫn hợp lệ nếu hợp đồng công bố rõ và mọi bước dùng nhất quán.

### 2.4. Mục tiêu lựa chọn phải được chọn trước

Có ít nhất ba chính sách hợp lý nhưng cho kết quả khác nhau:

1. **Tôn trọng ưu tiên kinh doanh:** bảo vệ chương trình có thứ hạng cao rồi chọn các chương trình tương thích theo quy tắc đã định.
2. **Tối thiểu tổng khách phải trả:** so các kế hoạch hợp lệ trên cùng hàng, lượng, địa chỉ và dịch vụ; tính cả phí có thể thay đổi theo ưu đãi.
3. **Khách chọn một phương án:** trình bày các phương án cùng điều kiện, không tự đổi phương án khách đã xác nhận.

Không dùng một câu chung “lấy ưu đãi tốt nhất” cho cả ba. Nếu chọn ưu tiên kinh doanh, cần chấp nhận rằng khách có thể trả nhiều hơn một kế hoạch hợp lệ khác. Nếu chọn tổng thấp nhất, không thể kết luận chỉ bằng mức giảm lớn nhất của từng chương trình riêng lẻ. Nếu quà, điểm thưởng hoặc lợi ích nhận sau không có giá trị tiền được phê duyệt để so sánh, không tự quy đổi chúng thành giảm tiền ngay.

## 3. Định danh chương trình và phần hàng được hưởng

### 3.1. Đơn vị so kết hợp phải đi cùng đơn vị tính tiền

Một dòng giỏ nên giữ được SKU, chào bán, nhà bán, đơn vị bán, số lượng và nhóm giao liên quan. Khi một dòng có ba chiếc nhưng chương trình chỉ phủ hai chiếc, cần biểu diễn được phần lượng được hưởng. Hai dòng có cùng tên hàng nhưng khác nhà bán hoặc khác giá không được gộp tùy tiện khi kiểm loại trừ.

Khi nhắc “một dòng chỉ nhận một ưu đãi”, người phân tích cần hỏi rõ: cả dòng hiển thị, một SKU trong giỏ, một chào bán hay từng đơn vị lượng? Nếu chỉ dựa vào dòng màn hình, khách có thể tách cùng SKU thành hai dòng để hưởng hai lần; ngược lại, gộp dòng có thể làm mất quyền hợp lệ của hai phần lượng.

### 3.2. Hợp đồng tối thiểu của một ứng viên

| Thành phần | Nội dung cần xác định |
|---|---|
| Định danh và phiên bản | Mã chương trình, phiên bản quy tắc và hiệu lực |
| Quyền tham gia | Khách, kênh, địa bàn, phương thức trả, trạng thái xác minh |
| Tập góp điều kiện | Dòng/lượng nào được cộng vào ngưỡng và dùng lớp tiền nào |
| Tập hưởng | Dòng/lượng, nhóm giao hoặc loại quyền lợi được nhận |
| Công thức | Số tiền, tỷ lệ, quà, mức trần, số lần áp và cách làm tròn |
| Quan hệ kết hợp | Cho phép, loại trừ, nhóm chọn một, giới hạn số chương trình hoặc số mã |
| Phụ thuộc | Phải có hoặc không được có một quyền lợi/nhóm chương trình khác |
| Ưu tiên | Giá trị, chiều so sánh, phạm vi so và cách xử lý đồng hạng |
| Tài nguyên | Suất sử dụng, ngân sách, tồn quà và mốc giữ/tiêu thụ/giải phóng |
| Vòng đời | Xem trước, chờ xác nhận, đã giữ quyền, đã áp dụng, kết thúc |
| Sau mua | Căn cứ phân bổ, hủy/trả từng phần, khôi phục lượt theo sự kiện nào |

Thiếu dữ kiện để xác minh điều kiện không được coi là đã đạt. Ví dụ chưa biết nhóm giao thì không khẳng định một mã giảm phí cụ thể sẽ được cộng. Kết quả xem trước có thể ghi “chưa xác định” cho quyền phí, đồng thời vẫn giải thích được phần tiền hàng đã biết.

### 3.3. Nhóm mã không đồng nghĩa nhóm quyền lợi

Một mã nhập tay có thể kích hoạt giảm hàng và quà; nhiều mã có thể thuộc cùng một nhóm không kết hợp. Chương trình tự động cũng không mặc nhiên đứng trên hoặc dưới mã nhập tay. Cần định nghĩa theo quyền lợi và phiên bản quy tắc, không theo vị trí khách gõ mã hoặc thứ tự hệ thống đọc danh sách.

Nếu cùng chương trình được tìm thấy từ hai nguồn, kế hoạch chỉ ghi một lần cùng quyền. Khách nhập lại cùng mã không sinh thêm ứng viên mới có thể cộng lần hai.

## 4. Biểu diễn quan hệ cộng dồn và loại trừ mà không làm mất nghĩa

### 4.1. Ma trận đối xứng cho quan hệ cùng tồn tại

Nếu nói hai chương trình không thể cùng có trong một giỏ, quan hệ này cần được hiểu hai chiều. Cấu hình A cho phép B nhưng B cấm A là xung đột cấu hình, không phải lý do để thứ tự duyệt danh sách quyết định khách được giảm bao nhiêu.

Ví dụ mẫu:

| Cặp quyền lợi | Kết hợp? | Phạm vi và điều kiện |
|---|---|---|
| Giảm dòng L với giảm cố định C | Có | C dùng tiền sau L; cùng dòng nhận phân bổ đúng một lần |
| L với giảm đơn P | Không | Loại trừ toàn giỏ theo chính sách mẫu |
| C với P | Không | Hai phương án cấp đơn thuộc cùng nhóm chọn một |
| L với giảm phí F | Có điều kiện | F phải tự đạt ngưỡng trên kế hoạch cuối |
| C với F | Có điều kiện | C có thể làm giảm cơ sở xét F |
| P với F | Có điều kiện | F không tự đạt chỉ vì P được ưu tiên |

“Có điều kiện” không nên bị rút thành `true` rồi quên bước kiểm ngưỡng. Hai chương trình được phép đi chung vẫn có thể không cùng phát sinh lợi ích ở một giỏ cụ thể.

### 4.2. Tính tương thích không có tính bắc cầu

A kết hợp được B và B kết hợp được C không suy ra A kết hợp được C. Do đó kế hoạch có ba chương trình phải thỏa mọi quan hệ cần thiết, không chỉ quan hệ với chương trình đầu tiên đã chọn.

Ngoài quan hệ cặp, có ràng buộc toàn tập như “tối đa hai mã tiền hàng”, “tổng giảm không vượt tiền đủ quyền”, “nhóm này chọn một trong ba quyền lợi”. Ba chương trình có thể hợp lệ từng cặp nhưng không hợp lệ khi chọn cả ba. Ma trận cặp không thay thế các giới hạn đó.

### 4.3. Quan hệ phụ thuộc phải được kiểm riêng

Chương trình Y có thể chỉ được nhận khi X được chọn. Đây là quan hệ có hướng, không giống tương thích. Một ứng viên Y đủ điều kiện riêng vẫn không được giữ trong kế hoạch nếu X bị loại. Nếu X thay đổi số tiền, Y phải tính lại theo đầu vào được hợp đồng quy định.

Với chính sách “mua đủ để tặng quà”, phần hàng góp điều kiện không tự trở thành hàng hưởng giảm. Nếu quà và mã giảm cùng được chọn, quà 0đ không được nhận thêm phân bổ làm thành số âm. Tồn quà cũng là quyền cần giữ, không chỉ là một cờ trên kế hoạch.

## 5. Thiết kế thứ tự tính và cơ sở ngưỡng

### 5.1. Dùng một đồ thị phụ thuộc không có vòng

Một đường tính mẫu cho tiền hàng là:

```text
Đúng chào bán và lượng
→ Chọn giá nền có quyền
→ Giảm trực tiếp ở dòng
→ Xét và tính giảm nhóm/cấp giỏ theo cơ sở đã chốt
→ Phân bổ tiền giảm xuống dòng và lượng
→ Xét ngưỡng phí, tính phí và giảm phí
→ Thuế theo hợp đồng thị trường mẫu
→ Tổng nghĩa vụ và nguồn dùng để trả
```

Đây không phải thứ tự chung bắt buộc cho mọi cửa hàng. Nếu giá đã gồm thuế hoặc ưu đãi có cơ sở khác, đường tính phải phản ánh đúng hợp đồng đó. Không được cộng thuế lần nữa chỉ vì sơ đồ đặt ô thuế sau ô giảm.

Đặc biệt, không để mã C xét ngưỡng bằng tổng sau F, trong khi F lại xét ngưỡng bằng tổng sau C, mà không có quy tắc phân xử đã được phê duyệt. Cần chọn một cơ sở độc lập hoặc một thứ tự xác định; không lặp tính đến khi ngẫu nhiên ổn rồi gọi đó là chính sách.

### 5.2. Phép giảm không thể tùy ý đổi chỗ

Với tiền hàng 1.000.000đ, hai phép tính độc lập minh họa:

- Giảm 10% trước rồi giảm cố định 100.000đ: `1.000.000 − 100.000 − 100.000 = 800.000đ`.
- Giảm cố định 100.000đ trước rồi giảm 10% phần còn lại: `(1.000.000 − 100.000) × 90% = 810.000đ`.

Cùng hai nhãn chương trình nhưng tổng khác 10.000đ. Mức trần, phạm vi đủ quyền và làm tròn còn tạo thêm khác biệt. Không dùng chữ “cộng dồn” để ngầm chọn cách giảm có lợi hơn hoặc cách thuận triển khai hơn.

### 5.3. Ngưỡng, trần và thứ tự cần có tên riêng

Mỗi chương trình nên gọi rõ lớp tiền dùng xét ngưỡng, lớp tiền dùng tính tỷ lệ và lớp tiền dùng phân bổ. Ví dụ C xét ngưỡng 900.000đ trên tiền hàng sau giảm dòng; F xét 850.000đ trên tiền hàng sau mọi giảm tiền hàng. Cơ sở của C không bị thay bằng tổng có phí và cơ sở F không bị thay bằng tiền khách còn trả qua thẻ.

Trần giảm 100.000đ toàn giỏ khác trần mỗi dòng hoặc mỗi nhà bán. Sau khi chọn tổng giảm có thẩm quyền, mới chia tổng đó xuống đúng tập hưởng. Cộng các số giảm đã tự làm tròn từng dòng rồi vượt trần là sai dù mỗi dòng riêng lẻ có vẻ hợp lý.

## 6. Chọn kế hoạch thắng và giải thích chương trình bị loại

### 6.1. Đánh giá các kế hoạch trên cùng ảnh chụp giỏ

Một phiên bản đánh giá phải cố định hàng, lượng, giá nền, danh tính/quyền khách, địa chỉ, dịch vụ giao và phiên bản chương trình liên quan. Nếu một phương án dùng giá mới còn phương án khác dùng giá cũ, so tổng không còn ý nghĩa.

Quy trình nghiệp vụ có thể được diễn đạt như sau:

1. Lập các ứng viên có căn cứ tham gia, loại ứng viên chắc chắn không đủ điều kiện và đánh dấu dữ kiện chưa xác định.
2. Sinh các tập ứng viên được phép kết hợp, có kiểm ràng buộc cặp, nhóm, phần lượng và phụ thuộc.
3. Với mỗi tập, chạy đúng thứ tự tính; loại hoặc tính lại quyền lợi không còn đạt điều kiện theo hợp đồng.
4. Tính tổng phải trả và các lợi ích không phải tiền ngay bằng nhãn riêng.
5. Chọn kế hoạch theo chính sách đã xác định; dùng quy tắc đồng hạng ổn định.
6. Trả kết quả, căn cứ và mã phiên bản để khách xem/xác nhận.

Không cần bàn giao một thuật toán kỹ thuật tối ưu cụ thể trong bài này, nhưng phải bàn giao được kết quả kỳ vọng và ràng buộc. Nếu hệ thống thực tế chỉ hỗ trợ một tập kết hợp giới hạn, cần nói đúng giới hạn; không quảng bá “luôn tốt nhất” trong mọi tổ hợp mà không có bằng chứng.

### 6.2. Chọn tham lam từng chương trình có thể sai

Ưu đãi giảm 110.000đ riêng lẻ có thể thua hai ưu đãi giảm 60.000đ và 100.000đ được cộng. Ngược lại, cặp giảm tiền hàng lớn hơn có thể làm mất miễn phí giao. Phải so tổng cuối cùng trong cùng phương án giao, không chỉ cộng mức giảm tiền hàng.

Nếu mục tiêu là ưu tiên, cần định nghĩa ưu tiên **của kế hoạch** hoặc cách bảo vệ chương trình. Ví dụ chọn tập có chương trình ưu tiên cao nhất, rồi xét tiếp thứ hạng của những chương trình còn lại theo danh sách giảm dần; dùng tổng tiền làm tiêu chí sau cùng. Không mặc nhiên cộng điểm ưu tiên, vì hai chương trình hạng thấp có thể lấn một chương trình bắt buộc bảo vệ.

### 6.3. Đồng hạng phải ổn định và công khai trong phạm vi cần thiết

Hai kế hoạch cùng tổng nhưng phân bổ khác nhau có thể cho khoản hoàn khác nhau. Đồng hạng không được giải bằng thứ tự phản hồi mạng hoặc vị trí thẻ trên màn hình. Có thể chọn theo lựa chọn rõ của khách, ưu tiên kinh doanh đã công bố hoặc khóa ổn định theo hợp đồng.

Kết quả cho khách cần nêu được chương trình đã áp và lý do chương trình khác không được chọn ở mức hữu ích: “không kết hợp với mã đang dùng”, “không còn đạt ngưỡng sau giảm” hoặc “cần xác nhận phương thức thanh toán”. Không rò dữ liệu chống gian lận nội bộ, số ngân sách nhạy cảm hoặc thông tin người mua khác để giải thích.

## 7. Sản phẩm mẫu: chọn kế hoạch từ giỏ tới hoàn một phần

### 7.1. Dữ kiện cố định

Tất cả chính sách dưới đây là giả định học tập độc lập, không phải mặc định của một nền tảng. Giá tiền hàng đã là giá cuối cho phần thuế trong ca này; không cộng thuế tách riêng. Không có số dư, thẻ quà tặng hoặc phí khác. Dịch vụ giao đã chọn có phí 30.000đ cho toàn đơn và cùng phục vụ mọi kế hoạch. Tồn A đủ hai chiếc và B đủ một chiếc, trừ nhánh tranh tồn riêng ở mục 9.

| Dòng | Hàng và phạm vi | Lượng | Giá nền | Tiền nền |
|---|---|---:|---:|---:|
| A | Áo đen M, chào bán OA của S1 | 2 chiếc | 300.000đ | 600.000đ |
| B | Túi, chào bán OB của S1 | 1 chiếc | 400.000đ | 400.000đ |
| Tổng | Một giỏ, một nhóm giao | 3 chiếc | — | 1.000.000đ |

Bốn quyền lợi cùng còn trong thời gian áp dụng và khách thuộc nhóm được tham gia:

| Mã | Quyền lợi và cơ sở | Quy tắc kết hợp |
|---|---|---|
| L | Giảm 10% tiền nền dòng A; không phủ B | Kết hợp C và F; không kết hợp P |
| C | Giảm cố định 100.000đ tiền hàng; ngưỡng 900.000đ trên tiền sau giảm dòng, trước C | Kết hợp L và F; loại trừ P; phân bổ trên A/B sau giảm dòng |
| P | Giảm 12% tiền hàng nền, tối đa 110.000đ; ngưỡng 900.000đ trên cơ sở trước P | Loại trừ cả L và C; có thể kết hợp F |
| F | Giảm toàn phí giao 30.000đ nếu tiền hàng sau mọi giảm tiền hàng từ 850.000đ | Kết hợp được L/C/P nhưng tự kiểm ngưỡng ở mỗi kế hoạch |

Cửa hàng chọn **tổng phải trả thấp nhất** cho cùng giỏ và dịch vụ. Kế hoạch không chọn lợi ích đủ điều kiện mà tổng không tốt hơn vẫn được dùng làm đối chứng. Với cùng tổng, dùng thứ tự đồng hạng cố định đã phê duyệt; ca dưới không cần tiêu chí đó để chọn người thắng.

### 7.2. Tính các phương án, không trộn cơ sở giữa chúng

| Kế hoạch | Giảm L | Giảm C | Giảm P | Tiền hàng sau giảm | F có đạt? | Phí ròng | Tổng phải trả |
|---|---:|---:|---:|---:|---|---:|---:|
| Không ưu đãi | 0đ | 0đ | 0đ | 1.000.000đ | Không chọn F | 30.000đ | 1.030.000đ |
| L + F | 60.000đ | 0đ | 0đ | 940.000đ | Có | 0đ | 940.000đ |
| C + F | 0đ | 100.000đ | 0đ | 900.000đ | Có | 0đ | 900.000đ |
| P + F | 0đ | 0đ | 110.000đ | 890.000đ | Có | 0đ | 890.000đ |
| L + C | 60.000đ | 100.000đ | 0đ | 840.000đ | Không đạt 850.000đ | 30.000đ | 870.000đ |
| L + P hoặc C + P | — | — | — | Không tính | Tập bị loại trừ | — | Không hợp lệ |

Trong kế hoạch L + C, cơ sở xét C là 940.000đ nên C đạt. Sau C, cơ sở F còn 840.000đ nên F không đạt. Không được dùng lại 940.000đ để miễn phí giao. Cũng không thể “ưu tiên F trước” để giữ phí 0đ nếu hợp đồng F dùng tiền sau mọi giảm hàng.

Kế hoạch thắng là **L + C, tổng 870.000đ**. Quyền lợi tiền ngay so với không ưu đãi là 160.000đ, gồm L 60.000đ và C 100.000đ; không có giảm phí. Kế hoạch P + F có tổng giảm 140.000đ gồm P 110.000đ và phí 30.000đ, nên khách trả 890.000đ. Chọn P chỉ vì nó có khoản giảm riêng lẻ lớn nhất sẽ làm khách trả thêm 20.000đ trong ca này.

### 7.3. Phân bổ kế hoạch thắng tới dòng và lượng

Sau L, dòng A còn 540.000đ, B còn 400.000đ; tổng cơ sở phân bổ C là 940.000đ. Quy tắc mẫu: chia tỷ trọng, lấy phần nguyên đồng rồi cấp đồng dư theo phần lẻ lớn hơn; khóa đồng hạng ổn định theo định danh dòng.

- C của A theo tỷ trọng: `100.000 × 540.000 / 940.000 = 57.446,8085…đ`.
- C của B theo tỷ trọng: `100.000 × 400.000 / 940.000 = 42.553,1914…đ`.
- Phần nguyên cộng lại 99.999đ; một đồng dư vào A. Kết quả C: A 57.447đ và B 42.553đ.

| Dòng | Tiền nền | Giảm L | Giảm C phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|
| A, 2 chiếc | 600.000đ | 60.000đ | 57.447đ | 482.553đ |
| B, 1 chiếc | 400.000đ | 0đ | 42.553đ | 357.447đ |
| Tổng hàng | 1.000.000đ | 60.000đ | 100.000đ | 840.000đ |
| Phí giao | — | — | Không thuộc tập C | 30.000đ |
| Tổng phải trả | — | — | — | 870.000đ |

Dòng A chia thành hai suất tiền hàng ổn định A-1 và A-2: A-1 nhận 241.277đ, A-2 nhận 241.276đ. Tương ứng C phân bổ 28.723đ và 28.724đ sau khi mỗi chiếc đã giảm L 30.000đ. Chọn khóa suất theo hợp đồng và lưu kết quả; không đổi suất chỉ vì màn hình sắp xếp lại.

### 7.4. Đổi giỏ trước cam kết là một lần đánh giá mới

Nhánh độc lập: khách bỏ một A trước khi được nhận đơn. Tiền nền còn 700.000đ. L giảm 30.000đ, tiền sau L là 670.000đ; C không đạt 900.000đ, P cũng không đạt, F không đạt 850.000đ. Tổng mới là **700.000đ**, gồm 670.000đ hàng và 30.000đ giao. Không giữ C 100.000đ chỉ vì giỏ trước từng đủ quyền. Cần trình bày lý do mất ưu đãi và tổng mới để khách xác nhận.

Nhánh khác độc lập: cửa hàng dùng chính sách bảo vệ ưu tiên với P cao hơn L/C, không dùng mục tiêu thấp nhất. Nếu P được bảo vệ, kế hoạch P + F là 890.000đ theo đúng hợp đồng đó. Không coi 890.000đ là lỗi tính nếu chính sách ưu tiên thực sự đã được chọn; lỗi nằm ở lời hứa “tổng thấp nhất” nếu vẫn dùng lời hứa ấy.

### 7.5. Trả một phần sau mua phải dùng kế hoạch lịch sử

Quay về đơn gốc L + C đã được nhận, thu thành công 870.000đ và giao đủ. Chính sách sau mua của ca mẫu bảo lưu giảm giá phần giữ lại, phí giao đã thực hiện không hoàn, không thu hồi lượt C do trả hàng. Không có khoản hoàn trước đó.

Khách được chấp thuận trả A-1. Nghĩa vụ hoàn tiền hàng là **241.277đ**, không phải 300.000đ, 270.000đ hoặc số tính từ giỏ một A + B hiện tại. Khi bên thanh toán xác nhận thành công, thu ròng còn `870.000 − 241.277 = 628.723đ`, khớp A-2 241.276đ + B 357.447đ + phí 30.000đ.

Nếu sau đó A-2 cũng được chấp thuận trả, nghĩa vụ bổ sung là 241.276đ; tổng hoàn hàng A đúng 482.553đ. Nếu B cũng trả hợp lệ sau đó, hoàn thêm 357.447đ; tổng hoàn hàng tối đa 840.000đ, còn phí 30.000đ theo giả định. Không đánh giá lại C và F để tự phát sinh truy thu khác.

Một yêu cầu hoàn đang chờ kết quả vẫn chiếm phần quyền tiền tương ứng. Timeout không chứng minh thất bại. Cùng nghĩa vụ và thông báo thành công gửi lại không tạo hoàn lần hai; chỉ ghi “đã hoàn” sau bằng chứng thành công phù hợp.

### 7.6. Sản phẩm bàn giao đầu-cuối

Gói bàn giao dùng dữ kiện mục 7.1, mục tiêu tổng thấp nhất và chính sách sau mua mục 7.5. Gọi bản giỏ gốc là V1, yêu cầu xác nhận là R1 và đơn được nhận là D1. Các hàng dưới là chuỗi chính, trừ khi ghi rõ nhánh độc lập. Chương trình C có một lượt hợp lệ dành cho lần chấp nhận chính; không có hoàn trước bước KH-05.

| Quy tắc | Given — trạng thái đầu | When — sự kiện | Then — kết quả và bằng chứng phải thấy |
|---|---|---|---|
| KH-01 — Lập kế hoạch | V1 gồm 2 A và 1 B, đủ dữ kiện và đúng dịch vụ 30.000đ | Đánh giá bốn quyền lợi | Chọn L + C, hàng 840.000đ, phí 30.000đ, tổng 870.000đ. Lưu đối chứng P + F 890.000đ và lý do F không đạt trong L + C; không coi mọi ứng viên là đã giữ suất |
| KH-02 — Chấp nhận | Khách xác nhận đúng V1, L + C và 870.000đ; hàng/lượt C vẫn giữ được | Xử lý R1 tại điểm chấp nhận | Có một D1 gắn V1, hai A/một B và một lượt C; lưu L 60.000đ, C 100.000đ, A 482.553đ/B 357.447đ, hai suất A cùng phí riêng. Không giữ P cho phương án không chọn |
| KH-03 — Gửi lại | R1 đã thành D1; C sau đó hết hiệu lực | Nhận lại R1 cùng nội dung | Trả D1 và trạng thái hiện tại, không tạo đơn hoặc trừ lượt/giữ thêm. R1 đổi lượng là xung đột, không phải quyền áp lại chương trình mới |
| KH-04 — Thu và thực hiện | D1 còn hợp lệ theo hợp đồng; đang chờ kết quả tiền | Bên thanh toán xác nhận thu thành công 870.000đ, rồi giao đủ hàng | Ghi một khoản thu và kết quả giao tương ứng; chương trình mới không sửa bộ tiền D1. Chưa có xác nhận thu thì không gọi đã thanh toán chỉ vì có yêu cầu thu |
| KH-05 — Trả đúng suất | D1 đã thu/giao đủ; A-1 được chấp thuận trả; phí không hoàn | Lập nghĩa vụ RF1 | RF1 là 241.277đ từ suất gốc. Giữ quyền tiền đang xử lý; không xét C/F lại theo giỏ còn một A và B, không tự khôi phục lượt C sau trả |
| KH-06 — Đối chiếu tiền | RF1 đang chờ cùng tham chiếu | Nhận thành công 241.277đ rồi nhận lại kết quả | Một khoản hoàn thành công, thu ròng 628.723đ bằng A-2 241.276đ + B 357.447đ + phí 30.000đ. Thông báo lặp không tăng hoàn lũy kế hoặc lượng trả |

Bộ quy tắc này đi cùng ma trận cặp mục 4, bảng phương án mục 7.2, phân bổ mục 7.3 và K01–K12. Khi nghiệm thu phải đối chiếu cả kế hoạch, phạm vi quyền, thành phần tiền và trạng thái thực tế, không chỉ ảnh chụp tổng 870.000đ.

### 7.7. Vì sao chọn thiết kế này và ngoại lệ cần bảo vệ?

1. **So kế hoạch thay vì chọn từng khoản giảm:** P có mức giảm riêng lớn nhất nhưng L + C cho tổng thấp hơn sau xét phí. Bảng phương án là bằng chứng lời hứa tổng thấp nhất, không phải một suy đoán từ thứ hạng chương trình.
2. **Giữ cơ sở điều kiện riêng:** C dùng 940.000đ, F dùng 840.000đ trong cùng kế hoạch L + C. Gắn tên cơ sở và phiên bản giúp tránh vòng phụ thuộc hoặc dùng tổng tạm để giữ quyền đã mất.
3. **Chỉ cam kết tài nguyên của kế hoạch được nhận:** Lượt C và hàng được bảo vệ cùng một kết quả chấp nhận. P đối chứng không chiếm suất, nên việc so sánh không làm khóa quyền của khách khác ngoài chính sách.
4. **Lưu tiền tới phần lượng:** A-1/A-2 lệch một đồng có chủ đích; lưu suất tiền ổn định giúp hai lần trả cộng đúng 482.553đ. Lịch sử này độc lập với giá và chính sách của giỏ mới.

**Ngoại lệ độc lập — C hết lượt sau xem trước:** V1 vẫn đủ hàng nhưng khách khác đã giữ lượt C cuối trước R1. Không nhận D1 theo L + C mà bỏ mất giảm C. Kết thúc giữ tạm của R1 đúng một lần; có thể đưa P + F 890.000đ làm đề nghị mới sau khi xác minh quyền của P/F, nhưng không tự thu thêm 20.000đ. Cần bản xác nhận mới gắn kế hoạch mới; nếu kết quả quyền C còn chưa rõ thì giữ trạng thái cần kiểm tra, không giả thành hết lượt hoặc đã giữ thành công. Nhánh này không cộng vào đơn D1 của chuỗi chính.

## 8. Vòng đời kế hoạch từ giỏ tới cam kết

### 8.1. Chọn được kế hoạch chưa giữ được suất

Ảnh chụp giá và điều kiện có thể tạo kết quả xem trước, nhưng suất mã cuối, ngân sách giảm, tồn hàng hoặc tồn quà vẫn có thể đổi. Cần xác định sự kiện nào giữ từng quyền, giữ bao lâu, khi nào chuyển từ giữ tạm sang đã dùng và khi nào giải phóng. Chuyển trạng thái không được trừ suất hai lần.

Ở ca mẫu, chỉ C trong kế hoạch thắng cần giữ một lượt C tại điểm chấp nhận theo giả định; P chỉ là phương án đối chứng, không được đồng thời giữ thêm lượt P. Nếu hệ thống tạm giữ nhiều ứng viên để khách lựa chọn, đó là một chính sách khác phải quy định rõ hạn và cơ chế thu hồi, không tự suy ra.

### 8.2. Mọi thay đổi ảnh hưởng quyền lợi cần được đối chiếu

Đổi lượng, SKU, chào bán, địa chỉ hoặc phương thức thanh toán có thể làm đổi tập ứng viên và tổng. Kết quả mới phải gắn với phiên bản giỏ và ngữ cảnh. Phản hồi cũ đến sau không được ghi đè kết quả của lần đổi địa chỉ mới.

Tổng không đổi chưa chắc quyền không đổi. Ví dụ giảm phí 30.000đ được thay bằng giảm hàng 30.000đ có thể đổi khoản hoàn sau mua; quà khác hoặc nhà bán khác cũng cần được trình bày. Chính sách xác nhận phải xét thành phần và quyền lợi quan trọng, không chỉ dấu bằng của tổng.

### 8.3. Luồng quyết định mẫu

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ngữ cảnh"] --> B["Lập ứng viên có bằng chứng quyền"]
    B --> C{"Dữ kiện bắt buộc đã đủ?"}
    C -- "Chưa" --> D["Nêu phần chưa xác định, không cam kết thay"]
    C -- "Đủ" --> E["Lập tập tương thích, kiểm nhóm và phụ thuộc"]
    E --> F["Tính từng tập theo đồ thị cơ sở tiền"]
    F --> G["Kiểm lại ngưỡng, trần và tập hưởng"]
    G --> H["Chọn kế hoạch theo mục tiêu và đồng hạng"]
    H --> I["Hiển thị tổng, quyền lợi và phương án bị loại"]
    I --> J{"Khách xác nhận đúng phiên bản?"}
    J -- "Chưa" --> A
    J -- "Rồi" --> K["Kiểm và giữ đồng bộ quyền hàng, mã, quà cần thiết"]
    K --> L{"Chấp nhận được kế hoạch?"}
    L -- "Không" --> M["Kết thúc giữ tạm, báo phương án mới để xác nhận"]
    L -- "Có" --> N["Lưu đơn cùng phân bổ và căn cứ lịch sử"]
    N --> O["Theo dõi thu, hủy, trả và hoàn theo từng nghĩa vụ"]
```

Luồng mẫu không bắt buộc một cơ chế kỹ thuật cụ thể. Tiêu chí nghiệp vụ là chỉ có một kết quả chấp nhận nhất quán: không được nhận đơn giá cũ rồi mới phát hiện không giữ được quyền mã đã hứa và âm thầm tăng tiền thu.

## 9. Cuộc đua, gửi lại và các nhánh không rõ kết quả

### 9.1. Hai khách tranh suất ưu đãi hoặc chiếc cuối

Nhánh độc lập với tồn đủ của ca chính: chỉ còn một B, lượng A đủ cho cả hai giỏ và một lượt C. Hai khách cùng thấy kế hoạch L + C hợp lệ. Kiểm từng giỏ riêng lẻ không chứng minh cả hai có thể được nhận. Khi chấp nhận, tổng lượng hàng và lượt đã cam kết phải không vượt nguồn còn hợp lệ.

Nếu một khách không giữ được B hoặc C, kết quả phải đúng chính sách nguyên giỏ hay cho mua phần còn lại. Chính sách nguyên giỏ mẫu không nhận đơn và không thu tiền cho giỏ thất bại; mọi giữ tạm liên quan được kết thúc đúng một lần. Nếu cho đề xuất kế hoạch khác, phải tính lại và xin xác nhận khi tổng/quyền đổi. Không tự chọn P + F 890.000đ rồi thu thêm 20.000đ so với 870.000đ khách vừa xác nhận.

### 9.2. Gửi lại cùng yêu cầu không chọn một ưu đãi mới

Mã yêu cầu cùng nội dung đã được nhận thành D1 phải trả về D1 và trạng thái hiện tại phù hợp. Không chạy lại chương trình hôm nay để thay kế hoạch, gia hạn giữ, trừ thêm suất C hoặc tạo khoản thu mới. Nếu mã cũ được gửi với lượng hoặc mã ưu đãi khác, đó là xung đột nội dung, không phải một lần gửi lại hợp lệ.

Cần tách gửi lại lần đặt hàng, gửi lại yêu cầu thanh toán và gửi lại kết quả hoàn. Mỗi nghiệp vụ có căn cứ nhận diện riêng nhưng đều bảo vệ nguyên tắc không lặp tác động cho cùng ý định và nghĩa vụ.

### 9.3. Hết hạn trước và sau cam kết là hai chuyện

Giỏ chỉ xem trước qua mốc hết hạn phải đánh giá lại theo luật hiện hành. Đơn đã được nhận trước mốc có thể tiếp tục theo quyền đã cam kết đến hạn thanh toán riêng, nếu hợp đồng cho phép. Không gọi hạn chương trình và hạn thanh toán bằng một tên rồi hủy nhầm quyền giá của đơn hợp lệ.

Nhánh tiền đến muộn độc lập: đơn chờ trả đã kết thúc đúng chính sách và giải phóng quyền trước khi nhận tiền. Ghi nhận tiền thực đến, không tự phục hồi đơn hoặc dùng chương trình mới để tạo đơn thay. Theo dõi nghĩa vụ hoàn/đối soát theo quyết định xử lý đã được phê duyệt; không báo “chưa thu” khi đã có bằng chứng tiền đến.

### 9.4. Hủy và trả không tự khôi phục mọi loại quyền

Giải phóng giữ tạm chưa tiêu thụ khác với khôi phục lượt đã dùng. Một mã một lần có thể được khôi phục khi hủy trước thực hiện nhưng không khi trả sau giao, hoặc ngược lại theo chính sách cụ thể. Cần nêu sự kiện, phạm vi, hạn chương trình và xử lý khi đã hết hiệu lực. Hoàn tiền thành công cũng không tự khiến quà/hàng trả trở lại tồn được bán khi chưa kiểm tra.

## 10. Hồ sơ quyết định và bảng phân xử để bàn giao

### 10.1. Lưu đủ để tái hiện, không chỉ lưu mã được áp

Hồ sơ của kế hoạch cần có phiên bản giỏ, ngữ cảnh áp dụng, chương trình/phiên bản thắng, các cơ sở tiền, khoản giảm và phân bổ dòng/lượng, phí ròng, tổng xác nhận, thời hạn quyền và mã liên kết cam kết. Cần biết lý do không chọn đối thủ quan trọng mà không lưu dư dữ liệu cá nhân.

Sau khi nhận đơn, lưu giá trị đã chốt, không chỉ con trỏ tới bảng luật đang có thể sửa. Việc rút một chương trình khỏi giao dịch mới không được tự viết lại phân bổ của D1. Nếu có điều chỉnh sau mua, phải có quyết định và dấu vết riêng, không sửa thầm lịch sử để hai tổng trông khớp.

### 10.2. Bảng quyết định mẫu

| Mã | Điều kiện | Kết quả nghiệp vụ cần thấy |
|---|---|---|
| K01 | Ứng viên không đủ quyền người mua | Không đưa vào kế hoạch có thể chấp nhận; nêu đúng thiếu quyền |
| K02 | Chưa xác minh địa chỉ cần cho F | F chưa xác định; không giả phí bằng không hoặc chắc chắn miễn phí |
| K03 | A cho kết hợp B, B cấm A trong cùng phạm vi | Báo xung đột cấu hình và xử lý theo chính sách lỗi đã chọn, không dùng thứ tự duyệt |
| K04 | Mọi cặp tương thích nhưng vượt giới hạn hai mã | Kế hoạch ba mã không hợp lệ |
| K05 | Quyền Y phụ thuộc X, X không được chọn | Y không nằm trong kế hoạch cuối |
| K06 | L + C đạt C nhưng làm mất F | Giữ L/C, thu phí 30.000đ; tổng 870.000đ của ca chính |
| K07 | P ưu tiên cao nhưng mục tiêu là tổng thấp nhất | Không tự ưu tiên P; so các tổng hợp lệ và chọn 870.000đ |
| K08 | Hai phương án cùng tổng nhưng phân bổ khác | Dùng quy tắc đồng hạng ổn định và lưu kế hoạch cụ thể |
| K09 | Không giữ được lượt C sau khách xác nhận | Không âm thầm tăng tiền; kết thúc quyền tạm đúng một lần và đề nghị xác nhận kế hoạch mới |
| K10 | Cùng mã yêu cầu và cùng nội dung đã nhận | Một đơn, một tập quyền đã giữ/dùng, không thu lại |
| K11 | D1 đã giao, A-1 được chấp thuận trả | Nghĩa vụ hoàn 241.277đ từ phân bổ gốc; phần giữ không bị xét lại ưu đãi |
| K12 | Hoàn chưa rõ rồi nhận kết quả lặp | Theo dõi một nghĩa vụ, không cấp lại phần quyền tiền đang xử lý và không hoàn trùng |

## 11. Tiêu chí nghiệm thu có thể quan sát

1. **Phạm vi đúng:** cùng SKU ở hai nhà bán chỉ chia quyền khi chương trình cho phép; tách/gộp dòng hiển thị không tạo thêm lần hưởng.
2. **Lượng đúng:** một chương trình phủ tối đa hai chiếc chỉ đánh dấu đúng hai suất; không dùng cả dòng ba chiếc làm ba lần trần.
3. **Tương thích hai chiều:** cấu hình bất nhất được nhận diện; đổi thứ tự trả ứng viên không đổi kế hoạch cuối trong cùng ngữ cảnh hợp lệ.
4. **Không suy bắc cầu:** ca A–B và B–C cho phép nhưng A–C cấm không tạo tập A/B/C.
5. **Giới hạn toàn tập:** ba ứng viên hợp lệ từng cặp vẫn bị kiểm giới hạn số mã, tổng giảm và nhóm chọn một.
6. **Phụ thuộc:** loại X thì quyền Y phụ thuộc X không còn được chấp nhận như quyền độc lập.
7. **Thứ tự:** ca 1.000.000đ giảm 10% rồi 100.000đ ra 800.000đ; đổi thứ tự được đặc tả riêng ra 810.000đ, không bị trộn.
8. **Cơ sở ngưỡng:** L + C dùng 940.000đ cho C và 840.000đ cho F; không miễn phí giao trong kế hoạch đó.
9. **Mục tiêu:** chính sách tổng thấp nhất chọn 870.000đ thay vì P + F 890.000đ; chính sách ưu tiên độc lập được kiểm bằng kết quả riêng đã chốt.
10. **Bảo toàn tiền:** giảm C phân bổ A 57.447đ/B 42.553đ, tiền hàng 840.000đ, tổng có phí 870.000đ; không mất đồng dư.
11. **Đổi giỏ:** bỏ một A trước nhận đơn cho tổng mới 700.000đ; không giữ lại C từ phiên bản cũ, chỉ nhận sau xác nhận đúng phiên bản.
12. **Đồng hạng:** sắp lại thẻ hoặc thay thứ tự phản hồi không đổi kế hoạch/khóa phân bổ đồng hạng đã chọn.
13. **Thiếu dữ kiện:** chưa biết quyền phương thức trả hoặc địa chỉ không bị coi là chắc chắn đủ quyền; nhãn xem trước phản ánh phần chưa biết.
14. **Tranh quyền cuối:** hai yêu cầu cùng lúc không nhận vượt hàng, lượt mã hay tồn quà; yêu cầu thất bại không bị thu như kế hoạch cũ.
15. **Gửi lại:** cùng mã/cùng nội dung trả về một đơn; cùng mã/khác nội dung bị xử lý xung đột, không tạo lượt mã/thu tiền mới.
16. **Quyền sau cam kết:** chương trình hết hạn hoặc giá hôm nay đổi không ghi đè D1 và không thay phân bổ của phần trả.
17. **Hoàn từng phần:** A-1 hoàn 241.277đ khi được chấp thuận; A-2 bổ sung 241.276đ, tổng hàng A không vượt 482.553đ; phí theo chính sách riêng.
18. **Kết quả tiền:** khi hoàn đang chờ, quyền tiền không bị dùng lại; chỉ báo đã hoàn sau bằng chứng thành công, thông báo lặp không nhân đôi lũy kế.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Gọi mọi ưu đãi khớp điều kiện là đã được áp | Hiển thị mức giảm không thể cùng nhận | Tách ứng viên, kế hoạch chọn và cam kết thực |
| Dùng một cờ “cộng dồn” cho toàn hệ thống | Không thể diễn đạt phạm vi dòng, nhóm giao hoặc loại quà | Định nghĩa quan hệ và ràng buộc theo đúng phạm vi |
| A cho phép B là đủ | Thứ tự cấu hình làm đổi tiền | Kiểm tính nhất quán của quan hệ cùng tồn tại |
| Tương thích được suy bắc cầu | Tập ba ưu đãi chứa cặp xung đột | Kiểm mọi quan hệ cần thiết và giới hạn toàn tập |
| Ưu tiên cao nghĩa là tính trước | Sai cơ sở tỷ lệ, ngưỡng và trần | Tách ưu tiên chọn khỏi đồ thị tính tiền |
| Luôn chọn khoản giảm riêng lớn nhất | Bỏ lỡ kế hoạch tổng thấp hơn | So kế hoạch hoàn chỉnh với cùng hàng/dịch vụ |
| Xét miễn phí giao trước rồi không xét lại | Giữ F dù tiền sau giảm đã dưới ngưỡng | Đặt F trên đúng cơ sở và kế hoạch cuối |
| Mỗi dòng tự làm tròn phần mã | Lệch tổng giảm hoặc vượt trần | Chọn tổng nguồn, chia phần dư ổn định |
| Giữ suất cho cả phương án không chọn | Khóa quyền của khách khác không cần thiết | Chỉ giữ quyền đúng chính sách lựa chọn và thời hạn |
| Mất mã thì tự thay phương án đắt hơn | Thu tiền vượt tổng khách đã xác nhận | Báo khác biệt và xin xác nhận mới trước cam kết đổi |
| Gửi lại thì đánh giá như mua mới | Trừ thêm lượt, giữ thêm hàng hoặc thu lần nữa | Nối cùng ý định/nội dung với kết quả đã có |
| Trả hàng thì chạy lại giỏ và báo hoàn ngay | Hoàn sai thực trả, thu hồi quyền ngoài chính sách hoặc hoàn trùng | Dùng lịch sử dòng/lượng, theo dõi nghĩa vụ và kết quả riêng |

## Bài thực hành

### Bài 1. Chọn theo tổng hay theo ưu tiên?

Một giỏ có tiền hàng 1.000.000đ, phí giao 30.000đ. L giảm 10% riêng cho phần áo 600.000đ. C giảm 100.000đ nếu tiền sau L từ 900.000đ; C cộng được L. P giảm 12% toàn hàng tối đa 110.000đ, ngưỡng 900.000đ, loại trừ L và C. F miễn 30.000đ phí khi tiền hàng sau mọi giảm từ 850.000đ; được kết hợp với cả ba. Không có thuế/phí khác hoặc nguồn thanh toán khác.

1. Lập kết quả cho L + C, P + F, C + F và L + F. Với từng kế hoạch, nêu cơ sở xét F.
2. Nếu cửa hàng hứa tổng thấp nhất, chọn gì và chênh bao nhiêu với P + F?
3. Trong một chính sách độc lập bảo vệ P trước L/C, kết quả nào được chọn? Cần thay lời hứa nào trên giao diện?
4. Có được ghép L + C + F chỉ vì cả L và C đều ghi “kết hợp F” không?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. L + C: sau L 940.000đ, C đạt và giảm còn 840.000đ; cơ sở F 840.000đ nên không miễn, tổng 870.000đ. P + F: P giảm trần 110.000đ, còn 890.000đ; F đạt, tổng 890.000đ. C + F không có L: C xét 1.000.000đ, còn 900.000đ; F đạt, tổng 900.000đ. L + F: còn 940.000đ, F đạt, tổng 940.000đ.
2. Chọn L + C, trả 870.000đ, ít hơn P + F 20.000đ. So mức giảm P 110.000đ với C 100.000đ riêng lẻ là thiếu L và tác động phí.
3. Bảo vệ P cho kế hoạch P + F, trả 890.000đ. Không gọi đây là luôn có tổng thấp nhất; cần nói đúng cách lựa chọn ưu tiên hoặc cho khách chọn trong phạm vi hệ thống hỗ trợ.
4. Không. Tương thích chỉ cho phép cùng tồn tại khi các điều kiện khác đạt. F dùng tiền sau mọi giảm hàng, trong L + C chỉ có 840.000đ nên không phát sinh quyền miễn phí.

</details>

### Bài 2. Loại trừ theo phần lượng và giới hạn toàn tập

Giỏ có ba chiếc cùng SKU/chào bán áo, mỗi chiếc 200.000đ và một túi 300.000đ; không có phí, thuế tách riêng hay nguồn thanh toán khác. X giảm 20% tối đa hai chiếc áo; Y giảm 30.000đ tối đa một chiếc áo. X và Y không được phủ cùng một chiếc nhưng được chia trên các chiếc khác nhau. Không có điều kiện ngưỡng; Z giảm thêm 40.000đ cho túi, tương thích từng cặp với X/Y. Quy tắc toàn giỏ chỉ chọn tối đa hai chương trình. Cửa hàng chọn tổng tiền thấp nhất. Khóa chiếc áo ổn định từ A-1 đến A-3, đồng hạng ưu tiên khóa nhỏ hơn.

1. Tiền giảm và tổng của X + Y là bao nhiêu? Nêu phần lượng mỗi chương trình phủ.
2. Tiền giảm và tổng của X + Z, Y + Z là bao nhiêu? Kế hoạch nào thắng?
3. Tại sao X + Y + Z không hợp lệ dù từng cặp tương thích?
4. Nếu người dùng tách ba áo thành ba dòng màn hình, quyền X/Y có tăng không?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. X phủ A-1/A-2, giảm 40.000đ mỗi chiếc, tổng X 80.000đ; Y phủ A-3 giảm 30.000đ. Tổng nền 900.000đ, giảm 110.000đ, phải trả 790.000đ. Các suất không được trùng nhau.
2. X + Z giảm 80.000đ + 40.000đ = 120.000đ, trả 780.000đ. Y + Z giảm 30.000đ + 40.000đ = 70.000đ, trả 830.000đ. X + Z thắng trong các kế hoạch được phép; áo thứ ba vẫn 200.000đ, túi còn 260.000đ.
3. Giới hạn toàn tập cho tối đa hai chương trình. Tính tương thích từng cặp không bãi bỏ ràng buộc này. Tập ba không được dùng tổng 750.000đ làm phương án cạnh tranh hợp lệ.
4. Không. Giới hạn bám SKU/chào bán và lượng trong một giỏ như đề bài, không bám số dòng trình bày. Tách hay gộp không tạo thêm số lần X/Y hoặc thêm quyền cộng dồn.

</details>

### Bài 3. Kế hoạch lịch sử, chiếc cuối và yêu cầu gửi lại

Đơn D1 gồm hai A giá nền 300.000đ/chiếc và một B 400.000đ. Kế hoạch L + C đã được nhận và thu đủ 870.000đ, gồm tiền hàng A 482.553đ, B 357.447đ, phí giao 30.000đ. Phân bổ A-1 241.277đ, A-2 241.276đ. Đơn đã giao đủ; chính sách bảo lưu ưu đãi của phần giữ, phí đã thực hiện không hoàn, không khôi phục lượt C do trả sau giao. Chưa có hoàn trước đó. Khách được chấp thuận trả A-1.

Một nhánh độc lập trước mua có hai khách cùng tranh chiếc B cuối và lượt C cuối. Cả hai xác nhận bản xem trước 870.000đ. Chính sách là nhận nguyên giỏ hoặc không nhận; không tự thay phương án khi quyền đổi. Kế hoạch đối chứng P + F có tổng 890.000đ.

1. Nghĩa vụ hoàn A-1 và số tiền còn giữ của D1 là bao nhiêu? Nếu A-2 trả tiếp hợp lệ, hoàn thêm bao nhiêu?
2. Nếu yêu cầu hoàn A-1 timeout rồi nhận xác nhận thành công hai lần, cần bảo vệ điều gì và được báo “đã hoàn” khi nào?
3. Trong nhánh tranh quyền, có được nhận cả hai đơn hoặc tự chuyển người thua sang 890.000đ không? Nêu kết quả quan sát được.
4. Yêu cầu đặt D1 gửi lại cùng mã/cùng nội dung sau lúc C hết hiệu lực được xử lý ra sao? Cùng mã nhưng đổi lượng thì sao?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Nghĩa vụ A-1 là 241.277đ theo lịch sử. Khi hoàn thành công, thu ròng 628.723đ, gồm A-2 241.276đ + B 357.447đ + phí 30.000đ. Trả A-2 tiếp hợp lệ tạo nghĩa vụ bổ sung 241.276đ; hoàn hàng A lũy kế đúng 482.553đ. Không xét lại C/F từ giỏ còn lại.
2. Giữ quyền tiền của nghĩa vụ đang xử lý, theo dõi cùng tham chiếu, không tạo nghĩa vụ mới chỉ vì timeout. Chỉ ghi đã hoàn sau bằng chứng thành công; hai thông báo cùng kết quả không tăng lượng trả hoặc lũy kế lần hai.
3. Không nhận vượt chiếc/lượt còn hợp lệ. Chỉ tối đa một giỏ được chấp nhận trong nhánh này; bên không giữ đủ quyền không có đơn được nhận hoặc khoản thu theo bản cũ. Kết thúc giữ tạm đúng một lần; có thể đề xuất P + F 890.000đ nhưng cần xác nhận mới trước nhận/thu. Không âm thầm tăng 20.000đ.
4. Trả về D1 và trạng thái phù hợp của kết quả đã có, không tạo đơn mới, gia hạn giữ, trừ lượt hoặc thu lại; C hết hiệu lực không sửa kế hoạch lịch sử. Cùng mã mà đổi lượng là xung đột nội dung và không được xem là gửi lại cùng giao dịch.

</details>

### Bài 4. Thiết kế đồng hạng khi cùng tổng nhưng khác quyền hoàn

Giỏ độc lập có hai áo A cùng chào bán, 200.000đ/chiếc, và một túi B 300.000đ; phí giao 30.000đ. Giá đã là tiền hàng cuối theo thuế giả định, không cộng thuế khác; không có nguồn thanh toán phụ. Tất cả quyền còn hiệu lực, người mua đủ điều kiện và hàng đủ cho nhánh chính.

- X giảm 20% cho tối đa một A; nếu hai A bằng giá, chọn suất định danh nhỏ hơn A-1.
- Y giảm cố định 70.000đ tiền hàng nếu tiền nền từ 600.000đ; loại trừ X và Z toàn giỏ.
- Z giảm 30.000đ riêng cho B, chỉ được chọn nếu X cũng được chọn; không có ngưỡng khác.
- F miễn 30.000đ phí nếu tiền hàng sau mọi giảm hàng từ 650.000đ. F tương thích X/Y/Z nhưng vẫn phải tự đạt ngưỡng.
- Cửa hàng chọn tổng phải trả thấp nhất. Đồng tổng dùng thứ tự kế hoạch đã phê duyệt: X + Z trước X + F trước Y; các phương án khác đồng hạng dùng khóa ổn định. Không có giới hạn khác hoặc lợi ích phi tiền.
- Sau mua bảo lưu ưu đãi phần giữ, không hoàn phí đã thực hiện. Nếu được chấp thuận trả B, dùng thực trả B của kế hoạch đã nhận; không thu hồi Z hoặc áp Y lại. Chưa có hoàn trước đó.

1. Tính tiền hàng, quyền F và tổng của X + Z, X + F, Y và F đứng riêng. Giải thích tại sao Z đứng riêng và X + Y không được dùng.
2. Theo mục tiêu và quy tắc đồng hạng, chọn kế hoạch nào? Vì sao X + Z + F không phải kế hoạch có thêm miễn phí dù từng cặp có thể kết hợp?
3. Lập phân bổ dòng/lượng và phí của phương án thắng. So khoản hoàn B với phương án X + F có cùng tổng; nếu chỉ lưu 660.000đ thì thiếu thông tin gì?
4. Nhánh độc lập trước nhận: khách bỏ một A. Tính kế hoạch mới trong cùng bộ luật, tổng mới và yêu cầu xác nhận. Không cộng nhánh này với đơn đã nhận ở câu 3.
5. Quay về đơn gốc đã thu/giao đủ: B được chấp thuận trả nhưng yêu cầu hoàn chưa rõ kết quả, rồi xác nhận thành công đến hai lần. Nêu nghĩa vụ, thu ròng sau thành công, phần quyền phải giữ lúc chờ và tác động được phép của thông báo lặp.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Nền 700.000đ. X giảm 40.000đ một A. X + Z còn hàng 630.000đ, không đạt F, cộng phí 30.000đ thành 660.000đ. X + F không có Z còn hàng 660.000đ, F đạt nên tổng 660.000đ. Y còn hàng 630.000đ, F không đạt nên tổng 660.000đ. Chỉ F: hàng 700.000đ, F đạt nên tổng 700.000đ. Z đứng riêng thiếu X bắt buộc; X + Y vi phạm loại trừ dù cả hai đều đủ điều kiện riêng.
2. Ba phương án đầu đồng tổng 660.000đ; chọn X + Z theo thứ tự kế hoạch đã phê duyệt. Trong X + Z, cơ sở F là 630.000đ, thấp hơn 650.000đ nên không phát sinh miễn phí. Tương thích cặp không làm điều kiện F tự đạt; không được dùng 660.000đ trước Z để xét F.
3. A-1 là 160.000đ, A-2 là 200.000đ; B là 270.000đ; phí 30.000đ; tổng 660.000đ. B hoàn theo kế hoạch thắng là 270.000đ. Trong X + F, B thực trả 300.000đ và phí 0đ, dù tổng vẫn 660.000đ. Chỉ lưu tổng làm mất chương trình, phần lượng hưởng, phân bổ và quyền phí nên không quyết định đúng khoản hoàn B.
4. Nền còn 500.000đ; X giảm 40.000đ áo còn lại, Z giảm B 30.000đ, hàng 430.000đ; F không đạt, phí 30.000đ, tổng X + Z là 460.000đ. Y không đạt ngưỡng 600.000đ; X một mình cho 490.000đ, chỉ F không đạt cho 530.000đ. Vì vậy X + Z vẫn thắng nhưng là bản tính mới của giỏ mới; trình bày dòng/lượng và 460.000đ để khách xác nhận trước nhận. Không giữ các suất tiền của đơn hai A để tính giỏ một A.
5. Nghĩa vụ hoàn B là 270.000đ. Lúc chưa rõ, phần quyền B đang xử lý không được dùng để lập nghĩa vụ mới hoặc hoàn thêm; theo dõi cùng tham chiếu, không gọi đã hoàn. Khi có bằng chứng thành công, thu ròng 390.000đ bằng A-1 160.000đ + A-2 200.000đ + phí 30.000đ. Xác nhận lặp không tăng hoàn lũy kế hoặc lượng trả; không hoàn thành 300.000đ chỉ vì một phương án đồng tổng khác từng có B ở mức đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một chương trình đủ điều kiện riêng vẫn có thể không được chọn trong kế hoạch cuối?
2. Tính tương thích từng cặp khác gì với phụ thuộc có hướng và giới hạn toàn tập?
3. Vì sao chương trình ưu tiên cao nhất không nhất thiết là bước tính tiền đầu tiên?
4. Hai kế hoạch cùng tổng có thể khác quyền lợi sau mua như thế nào, và cần quy tắc đồng hạng ra sao?
5. Nếu kế hoạch thay thế sau mất lượt mã có tổng không đổi, có được coi là không có thay đổi cần đối chiếu không?
6. Tại sao một yêu cầu hoàn timeout không cho phép chạy lại chương trình hiện hành rồi lập khoản hoàn mới?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Nó có thể xung đột với chương trình được chọn, vượt số mã toàn tập, thiếu chương trình bắt buộc đi kèm, thua mục tiêu lựa chọn hoặc chưa giữ được suất. Cần tách lý do không đủ điều kiện khỏi đủ điều kiện nhưng không được chọn để thông báo đúng và kiểm thử đúng.
2. Tương thích nói các quyền có thể cùng tồn tại trong phạm vi xác định; không có tính bắc cầu. Phụ thuộc nói Y cần X nên có hướng. Giới hạn toàn tập như tối đa hai mã vẫn có thể cấm ba quyền dù mọi cặp đều tương thích; phải kiểm cả ba lớp.
3. Ưu tiên quyết định chương trình được bảo vệ khi chọn; thứ tự tính phụ thuộc cơ sở tiền của công thức/ngưỡng. Đổi hai thứ này có thể thay phép tính phần trăm và quyền phí, nên phải đặc tả riêng chứ không sắp mọi thứ theo một số ưu tiên.
4. Một kế hoạch có giảm phí, kế hoạch khác giảm hàng; hoặc cùng giảm hàng nhưng chia cho dòng khác nhau. Khoản hoàn từng dòng và phí sẽ khác. Đồng hạng phải ổn định theo lựa chọn hoặc chính sách đã duyệt, không theo mạng hay vị trí hiển thị; lưu chính kế hoạch và phân bổ đã nhận.
5. Không. Phải so thành phần, phạm vi hưởng, quà, phí và điều kiện quan trọng của kế hoạch thay thế. Tổng bằng nhau chỉ là một kiểm tra; khách không được nhận quyền khác hoặc bị mất quyền hoàn mà giao diện vẫn coi là cùng bản xác nhận.
6. Timeout chỉ cho biết chưa có kết quả chắc chắn. Nghĩa vụ đang xử lý vẫn giữ phần quyền tiền; cần đối soát cùng tham chiếu và căn cứ lịch sử của đơn. Chương trình hôm nay không thay thực trả cũ, và một lần chờ không phải lý do tạo thêm khoản hoàn cho cùng phần lượng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyền lợi có mã/phiên bản và phạm vi dòng, suất lượng, nhà bán hoặc nhóm giao rõ; tách/gộp giao diện không tăng quyền.
- [ ] Tách ứng viên đủ điều kiện, kế hoạch được chọn và quyền đã cam kết; dữ kiện chưa biết không được coi là đã đạt.
- [ ] Kiểm quan hệ tương thích hai chiều, ca không bắc cầu và cấu hình bất nhất bằng dữ liệu đối chứng.
- [ ] Kiểm riêng giới hạn toàn tập, nhóm chọn một, phụ thuộc có hướng và trần tiền/phần lượng.
- [ ] Đồ thị tính không có vòng chưa phân xử; mỗi ngưỡng, tỷ lệ, trần và phân bổ dùng đúng cơ sở tiền có tên.
- [ ] So mọi phương án trong phạm vi được hỗ trợ trên cùng giỏ/ngữ cảnh/dịch vụ; chính sách ưu tiên không bị gọi nhầm là tổng thấp nhất.
- [ ] Ca mất ngưỡng phí sau giảm hàng cho kết quả đúng; không giữ miễn phí từ bước tạm hoặc từ phương án khác.
- [ ] Đồng tổng dùng quy tắc ổn định và đối chiếu thành phần/quyền; lưu đúng chương trình cùng phân bổ tới suất lượng.
- [ ] Chấp nhận đồng thời không vượt tồn, lượt mã hoặc quà; quyền của phương án không chọn không bị giữ ngoài chính sách.
- [ ] Mất quyền sau xem trước không tự đổi kế hoạch/thu thêm; phản hồi giỏ cũ không ghi đè bản mới, gửi lại không lặp đơn hoặc giữ/thu.
- [ ] Hạn chương trình, hạn giữ và hạn thanh toán được kiểm riêng; tiền đến muộn không phục hồi đơn đã kết thúc hoặc giả như chưa thu.
- [ ] Hủy/trả dùng chính sách và tiền lịch sử, bảo toàn phần dư; nghĩa vụ hoàn chưa rõ giữ quyền tiền và kết quả lặp không tăng hoàn lũy kế.

## Kết luận

Một gói quy tắc đủ dùng phải giải thích được cả chương trình được chọn lẫn chương trình bị loại; chứng minh được tổng, từng phần lượng, quyền giữ và tiền hoàn ở những nhánh khó nhất. Cộng dồn không kết thúc ở phép cộng hai mức giảm: nó kết thúc ở một giao dịch có cam kết nhất quán và có thể đối chiếu tới từng dòng.

## Tài liệu tham khảo

Các luật L/C/P/F, mục tiêu lựa chọn, thứ tự đồng hạng và chính sách bảo lưu trong bài là hợp đồng giả định để luyện phân tích. Các nguồn sau dùng đối chiếu khái niệm và giới hạn của nền tảng được nêu; không suy rằng mọi cửa hàng có cùng mặc định hoặc hỗ trợ mọi kế hoạch trong bài.

1. [Shopify — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations): Tra cứu phân lớp ưu đãi và các điều kiện cho phép kết hợp; dùng đối chiếu ma trận quyền cùng tồn tại thay vì một cờ chung.
2. [Shopify — Discount types](https://help.shopify.com/en/manual/discounts/discount-types): Phân biệt giảm số tiền/tỷ lệ, giảm phí và mua X nhận Y để không trộn loại quyền lợi khi lập kế hoạch.
3. [Shopify — Free shipping discounts](https://help.shopify.com/en/manual/discounts/discount-types/free-shipping): Đối chiếu điều kiện mua tối thiểu và tác động giá sau giảm lên quyền phí; không thay cơ sở ngưỡng giả định bằng tổng có mọi thành phần.
4. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn từng phần và trạng thái kết quả tiền để tách nghĩa vụ hoàn khỏi yêu cầu xử lý, giữ giới hạn hoàn lũy kế.
