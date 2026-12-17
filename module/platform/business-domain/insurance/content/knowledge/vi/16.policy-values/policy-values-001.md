# Phân biệt phí bảo hiểm với giá trị tài khoản và giá trị hoàn lại

> **Trọng tâm:** Phí bảo hiểm trả lời nghĩa vụ đóng tiền và việc thực hiện nghĩa vụ đó, giá trị tài khoản mô tả một giá trị tại thời điểm xác định, còn giá trị hoàn lại gắn với căn cứ chấm dứt và cách tính của sản phẩm. BA bảo hiểm phải nối được ba lớp mà không biến tổng tiền khách đã chuyển thành số dư được rút, không lấy số dư tài khoản làm hạn mức bồi thường và không gọi một báo giá là tiền đã thanh toán.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt phí theo thỏa thuận, phí đã ghi nhận, tiền đang chờ xử lý, giá trị tài khoản và giá trị hoàn lại.
2. Giải thích chênh lệch giữa phí đóng và số dư bằng các thành phần truy vết được, thay vì gọi toàn bộ chênh lệch là lỗ đầu tư.
3. Nhận diện trường hợp sản phẩm không có tài khoản tích lũy hoặc không có giá trị hoàn lại; không ép mọi hợp đồng vào cùng công thức.
4. Xác định đúng bên mua, người được bảo hiểm, người thụ hưởng, người nộp tiền và người có quyền nhận khoản chi tương ứng.
5. Đặc tả ảnh chụp giá trị theo ngày, phiên bản điều khoản, trạng thái định giá và các khoản khấu trừ đã hoặc chưa được phản ánh.
6. Tách yêu cầu tra cứu, yêu cầu chấm dứt, quyết định được duyệt, lệnh thanh toán và bằng chứng tiền đã đến đúng người.
7. Kiểm tra hồ sơ bổ sung, hồ sơ trùng và nhiều yêu cầu cùng sử dụng hạn mức quyền lợi mà không nhầm với sổ giá trị tài khoản.

## 1. Phạm vi: cùng đơn vị đồng nhưng không cùng ý nghĩa

Một khách hàng hỏi: “Tôi đóng hơn một trăm triệu rồi, sao tài khoản chỉ còn chín mươi triệu, mà hủy lại nhận ít hơn nữa?” Câu hỏi không được giải bằng một trường `balance` hoặc một phép lấy tổng thu trừ tổng chi chung chung. Người trả lời cần biết khách đang nói về tiền đã chuyển, phí đã được nhận diện, giá trị tích lũy hay khoản có thể thanh toán khi thực hiện một quyền trong hợp đồng.

Bài này tập trung vào **phân tích nghiệp vụ giá trị hợp đồng**, chủ yếu ở bảo hiểm nhân thọ có yếu tố tích lũy hoặc đầu tư. Đây không phải hướng dẫn lựa chọn sản phẩm, dự báo sinh lời, tính dự phòng của doanh nghiệp hay xác định giá trị doanh nghiệp bảo hiểm. Những nội dung BA nền tảng không được lặp lại; thay vào đó, mỗi mô hình dưới đây gắn với tiền, quyền và bằng chứng của hợp đồng bảo hiểm.

Cơ sở thuật ngữ: khoản 28 Điều 4 Luật Kinh doanh bảo hiểm xác định phí theo pháp luật hoặc thỏa thuận hợp đồng; các khoản 24–26 phân biệt bên mua, người được bảo hiểm và người thụ hưởng. Vì vậy, một người chuyển tiền không mặc nhiên có mọi quyền của bên mua. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH năm 2026, Điều 4](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=5).

**Quy ước đọc bài:** toàn bộ mã hợp đồng, số tiền, mức phí, lịch và giới hạn trong các tình huống đều là **giả lập phục vụ học tập**. Không lấy chúng làm biểu phí hay điều kiện của doanh nghiệp được dẫn nguồn. Phần dẫn nguồn chỉ minh họa ranh giới pháp lý hoặc cơ chế sản phẩm được chỉ rõ.

### 1.1. Bắt đầu từ câu hỏi, không bắt đầu từ ô số dư

| Khách hàng hoặc bộ phận vận hành hỏi | Đối tượng cần tìm | Chưa được kết luận |
|---|---|---|
| Kỳ tới tôi phải đóng bao nhiêu? | Nghĩa vụ phí và lịch đến hạn | Đây là số được rút |
| Tôi đã đóng bao nhiêu? | Phạm vi phí ghi nhận, kỳ và các điều chỉnh | Toàn bộ tiền vào đều đã thành phí |
| Khoản chuyển hôm qua ở đâu? | Giao dịch tiền và kết quả nhận diện | Khoản ấy đã được mua đơn vị quỹ |
| Hôm nay tài khoản bao nhiêu? | Ảnh chụp giá trị với mốc định giá | Số này được đảm bảo cho ngày mai |
| Nếu chấm dứt thì được bao nhiêu? | Báo giá hoàn lại có điều kiện | Hợp đồng đã bị chấm dứt |
| Đã được duyệt, sao tôi chưa nhận? | Khoản phải trả và các lần thanh toán | Duyệt bằng đã chi |
| Tôi được bồi thường tối đa bao nhiêu? | Quyền lợi và hạn mức còn lại | Lấy giá trị tài khoản làm câu trả lời |

Một câu trả lời tốt nêu được **số tiền gì, của ai, theo phạm vi nào, tại lúc nào và ở trạng thái nào**. Nếu thiếu một trong các yếu tố này, hai báo cáo có thể cùng đúng về số học nhưng bị dùng như thể đang đo cùng đại lượng.

## 2. Bản đồ các đại lượng cần giữ riêng

### 2.1. Phí là nghĩa vụ, phí đã đóng là kết quả thực hiện trong một phạm vi

**Phí theo thỏa thuận** có thể được mô tả theo kỳ, theo năm hoặc theo một lần. **Phí đến hạn** là phần nghĩa vụ cần xử lý tại một mốc. **Phí đã ghi nhận** là phần có bằng chứng và được gắn đúng hợp đồng, loại phí, kỳ và quy tắc áp dụng. Không cộng một mức phí quy năm với tổng tiền thực nhận nhiều năm rồi gắn nhãn “tổng phí”.

Ví dụ giả lập: phí cơ bản 30.000.000 đồng/năm, phí bổ trợ 4.000.000 đồng/năm. Nếu khách mới hoàn tất một kỳ quý theo lịch được chấp nhận, không được tự ghi đã đóng 34.000.000 đồng vì đây là mức cả năm. Ngược lại, không tự lấy 34.000.000 chia bốn nếu sản phẩm quy định hệ số kỳ khác.

Để báo cáo tổng phí đã đóng, đặc tả phải chốt các thành phần:

- Chỉ phí cơ bản hay cả phí bổ trợ và phí đóng thêm?
- Tính đến thời điểm nào, có bao gồm kỳ chưa đến hạn được trả trước không?
- Khoản thu bị đảo hoặc hoàn nhầm có được loại khỏi tổng nào?
- Phần tiền chưa nhận diện có ở ngoài chỉ tiêu không?
- “Đã đóng” đang nói theo bằng chứng thanh toán hợp lệ hay theo bước phân bổ nào của sản phẩm?

Không có một nhãn đủ dùng cho mọi báo cáo. Một chỉ tiêu có tên rõ như **tổng phí cơ bản đã ghi nhận lũy kế đến ngày T** dễ kiểm soát hơn “tiền của khách”.

### 2.2. Giá trị tài khoản là một giá trị tại mốc, không phải tổng thu

Ở sản phẩm có cơ chế tài khoản, giá trị này có thể thay đổi bởi phần phí được phân bổ, các khoản khấu trừ, kết quả đầu tư hoặc lãi ghi nhận, rút tiền và các điều chỉnh có căn cứ. Cách phân tài khoản và cách định giá phải lấy từ đúng sản phẩm.

Giá trị tài khoản **không nhất thiết có trên mọi hợp đồng**. Một sản phẩm có bảng giá trị hoàn lại cũng không bắt buộc có một tài khoản đầu tư tách riêng để khách xem từng ngày. BA phải biểu diễn “không áp dụng” khác với “bằng 0”, “chưa tính được” và “chưa có dữ liệu”.

| Trạng thái | Ý nghĩa nghiệp vụ | Cách hiển thị phù hợp |
|---|---|---|
| Không áp dụng | Sản phẩm không quản lý đại lượng đó | Nêu rõ không có cơ chế tương ứng |
| Có áp dụng, bằng 0 | Đã tính theo quy tắc và kết quả bằng 0 | Hiển thị 0 kèm ngày, không giấu nguyên nhân |
| Chưa định giá | Đang chờ dữ liệu hoặc kỳ định giá | Hiển thị đang chờ và mốc cuối đã xác nhận |
| Không đủ dữ liệu | Thiếu căn cứ để tính | Nêu dữ liệu thiếu; không giả thành 0 |
| Giá trị ước tính | Dùng giả định phục vụ tham khảo | Gắn giả định, giới hạn sử dụng và thời hạn |

### 2.3. Giá trị hoàn lại không đồng nhất với số có thể rút ngay

Giá trị hoàn lại gắn với cơ chế chấm dứt trước hạn hoặc trường hợp tương ứng do điều khoản quy định. Khoản hoàn trả phí trong thời gian cân nhắc, tiền hoàn do nộp nhầm và quyền lợi đáo hạn là **những căn cứ khác**; không đổi tên tất cả thành giá trị hoàn lại chỉ vì đều có tiền chi ra.

Nội dung giải thích thuật ngữ của Sun Life cũng lưu ý không phải sản phẩm nào có giá trị hoàn lại và cách tính có thể khác nhau. Với hồ sơ thật, bài giới thiệu chỉ giúp hỏi đúng câu hỏi; bộ điều khoản của hợp đồng mới là căn cứ xác định quyền. [Sun Life — Hiểu nhanh về mệnh giá bảo hiểm và phí bảo hiểm, phần giá trị tài khoản và hoàn lại](https://www.sunlife.com.vn/vn/ca-nhan/lam-sao-quan-ly-tai-chinh-hieu-qua/thong-tin-thi-truong/ban-co-the-duoc-bao-ve-o-muc-nao/).

**Không được đánh đồng ba mức:** có giá trị tính toán, đủ điều kiện thực hiện quyền, và đã được thanh toán. Một báo giá 84.700.000 đồng chưa tạo bằng chứng khách đã nhận khoản này; cũng chưa tự cho phép người đang tra cứu chấm dứt hợp đồng.

### 2.4. Bảng phân biệt dùng cho từ điển nghiệp vụ

| Đại lượng | Đo điều gì? | Kiểu thời gian | Có thể thay cho đại lượng nào? |
|---|---|---|---|
| Phí quy năm | Mức phí quy đổi theo quy tắc | Theo phiên bản thỏa thuận | Không thay tổng thực đóng |
| Phí đến hạn | Nghĩa vụ của kỳ xác định | Mốc đến hạn và kỳ được đáp ứng | Không thay nợ được khấu trừ khi chi |
| Phí đã ghi nhận lũy kế | Các khoản thực hiện nghĩa vụ trong phạm vi | Lũy kế đến mốc chốt | Không thay giá trị tài khoản |
| Tiền chờ xử lý | Tiền có thật chưa được xử lý đúng đích | Theo nguồn thu và trạng thái | Không tự thành giá trị hoàn lại |
| Giá trị tài khoản | Giá trị các cấu phần tài khoản | Tại ngày định giá, phiên bản sổ | Không thay hạn mức quyền lợi |
| Giá trị hoàn lại báo giá | Kết quả nếu thực hiện căn cứ chấm dứt đã mô tả | Mốc tính và giả định | Không thay khoản phải trả cuối cùng |
| Khoản hoàn lại được duyệt | Nghĩa vụ chi được xác nhận | Quyết định cụ thể | Không thay tiền đã đến người nhận |
| Tiền đã chi đối soát | Dòng tiền ra có bằng chứng cuối | Theo lần thanh toán | Không tự thay lịch sử phí đã đóng |
| Số tiền bảo hiểm | Tham số cam kết bảo hiểm | Theo phiên bản quyền lợi | Không phải số dư tiền mặt |
| Hạn mức còn lại | Khả năng chi thêm trong phạm vi giới hạn | Theo người, quyền lợi, kỳ và sự kiện | Không phải tài khoản tích lũy |

## 3. Chủ thể, quyền tra cứu và quyền nhận tiền

Bên mua thường là đầu mối thực hiện quyền đối với hợp đồng, nhưng từng hành động vẫn phải kiểm tra điều khoản, thẩm quyền và tình trạng pháp lý. Người được bảo hiểm là người có tính mạng, sức khỏe hoặc lợi ích được bảo vệ; người thụ hưởng được chỉ định nhận tiền bảo hiểm theo phạm vi tương ứng. Người nộp tiền thực tế có thể là một người khác. Người được ủy quyền làm thủ tục hoặc tài khoản ngân hàng nhận tiền cũng không tự trở thành chủ thể có quyền sở hữu mọi khoản giá trị.

| Vai trò trong hồ sơ | Được xác minh để làm gì? | Sai suy luận cần chặn |
|---|---|---|
| Bên mua hiện tại | Tra cứu, yêu cầu giao dịch trong phạm vi quyền | Lấy tên bên mua hiện tại để ghi đè toàn bộ lịch sử |
| Người được bảo hiểm | Xác định quyền lợi và sự kiện của đúng người | Cho rằng người này đương nhiên nhận mọi khoản giải ước |
| Người thụ hưởng | Xác định quyền nhận quyền lợi được chỉ định | Cho rút tài khoản chỉ vì có tên ở chỉ định tử vong |
| Người chuyển tiền | Đối chiếu nguồn thu và xử lý nộp nhầm | Cấp quyền chấm dứt hợp đồng |
| Người nhận thay hợp lệ | Thực hiện chỉ dẫn chi đã được xác thực | Thay người có quyền bằng tên chủ tài khoản nhận |
| Nhân viên vận hành | Thực hiện tác nghiệp được phân quyền | Cho phép tự sửa số dư để khớp lời khách |

Ví dụ: chị Mai là bên mua, anh Nam là người được bảo hiểm, con Linh là người thụ hưởng quyền lợi tử vong. Việc Linh được chỉ định không đủ để Linh yêu cầu nhận giá trị hoàn lại khi Mai muốn kết thúc hợp đồng. Phải đi theo đúng căn cứ giao dịch, không chọn người nhận bằng một trường “người hưởng” dùng chung.

Nếu bên mua đã thay đổi qua chuyển giao, ảnh chụp lịch sử cần giữ người có quyền tại từng thời điểm. Khi có sự kiện hoặc tranh chấp, không suy ra người nhận chỉ từ dữ liệu hiện tại. Bài này không giải quyết toàn bộ thừa kế hay đại diện; trường hợp chưa xác định đủ quyền phải chuyển đúng bộ phận thay vì tự phát minh thứ tự nhận.

## 4. Từ tiền khách chuyển đến phí và phần được đưa vào tài khoản

### 4.1. Các bước có thể xảy ra ở những thời điểm khác nhau

Một dòng tiền có thể trải qua: nhận tiền, đối soát nguồn, nhận diện hợp đồng, xác định loại phí, chấp nhận giao dịch, phân bổ vào tài khoản và mua đơn vị quỹ hoặc ghi tăng giá trị theo cơ chế sản phẩm. Một số sản phẩm hoặc kênh gộp bước; điều đó không làm mất các câu hỏi kiểm soát.

**Chưa mua đơn vị quỹ** không nhất thiết có nghĩa **chưa đóng phí**. Ngược lại, tiền có trong ngân hàng nhưng chưa biết thuộc hợp đồng nào cũng không được tự đưa vào phí đã ghi nhận của một hợp đồng ngẫu nhiên. Định nghĩa chỉ tiêu phải theo quy tắc và bằng chứng thực tế, không chỉ theo tên trạng thái của phần mềm.

Một bản ghi nối nguồn tiền với phí tối thiểu trả lời:

```text
Nguồn thu: R-1601-17, số tiền thực nhận 5.000.000 đồng
Trạng thái nhận diện: chưa xác định được hợp đồng đích
Phí đã ghi nhận từ nguồn này: 0 đồng
Tiền còn chờ xử lý của nguồn: 5.000.000 đồng
Giá trị đã phân bổ vào tài khoản hợp đồng từ nguồn: 0 đồng
Căn cứ: thông tin chuyển tiền chưa đủ, đang xác minh với người nộp
```

Đây là ví dụ về **chưa đủ căn cứ ghi nhận phí**, không phải quy tắc rằng mọi khoản chờ định giá đều ở ngoài phí đã đóng. Sau khi xác minh đủ và chấp nhận giao dịch, chỉ tiêu phí có thể tăng trước khi kết quả đầu tư được hoàn tất, nếu sản phẩm quy định như vậy. Hai mốc phải được giữ riêng.

### 4.2. Phân bổ không đồng nghĩa đưa toàn bộ phí vào đầu tư

Với một mô hình giả lập có phí cơ bản, phí đóng thêm và bổ trợ thu riêng:

```text
Tiền đã được xác định đúng loại phí
  = phí cơ bản + phí đóng thêm + phí bổ trợ thu riêng

Phần đưa vào tài khoản trong lần phân bổ
  = phần phí thuộc cơ chế tài khoản - khoản khấu trừ trước phân bổ hợp lệ
```

Không lấy công thức này làm quy tắc phổ quát. Có sản phẩm thu phí bổ trợ theo cách khác; phí quản lý hoặc phí rủi ro có thể được phản ánh tại những điểm khác nhau. BA phải đánh dấu mỗi khoản đã đi qua **đâu** và được phản ánh vào **đại lượng nào**.

| Khoản mục giả lập | Tác động ở bước nào? | Điều phải giải thích |
|---|---|---|
| Phí cơ bản | Thực hiện nghĩa vụ, rồi phân bổ theo quy tắc | Phần nào được đưa vào tài khoản |
| Phí đóng thêm | Giao dịch riêng với điều kiện riêng | Không mặc nhiên bù mọi kỳ phí đến hạn |
| Phí bổ trợ thu riêng | Thanh toán quyền lợi bổ trợ của kỳ | Không tự thành tài khoản tiết kiệm |
| Phí trước phân bổ | Giảm phần được phân bổ | Không trừ lần nữa khi đối chiếu số dư đã phản ánh |
| Khoản khấu trừ sau phân bổ | Ghi giảm tài khoản hoặc tạo nợ đúng cơ chế | Phần đã thu và chưa thu phải tách |
| Tiền nộp nhầm | Chờ xác minh/chuyển/hoàn theo căn cứ | Không tạo thêm quyền lợi hoặc đơn vị quỹ |

### 4.3. Phí đóng thêm không phải nút xóa nghĩa vụ phí

Nếu khách chuyển khoản với ý định đóng thêm đầu tư nhưng đang thiếu phí cơ bản, cách xử lý phải theo chỉ dẫn hợp lệ và điều kiện sản phẩm. Không tự ưu tiên đầu tư để báo giá trị tài khoản đẹp hơn, cũng không tự chuyển mọi khoản đóng thêm sang phí cơ bản khi không có căn cứ.

Đặc tả cần lưu **ý định của người có quyền**, **quy tắc cho phép** và **kết quả thực hiện** như ba thông tin riêng. Nếu chưa thống nhất được đích sử dụng, chuyển trạng thái cần xác minh; không đồng thời đưa cùng phần tiền vào hai tài khoản để chờ chọn sau.

## 5. Giá trị tài khoản: theo dõi biến động mà không cộng trừ trùng

### 5.1. Phương trình cầu nối phải có phạm vi rõ

Với mô hình tài khoản bằng tiền giả lập, trong một khoảng có cùng đơn vị tiền và phạm vi tài khoản:

```text
Giá trị cuối kỳ
  = giá trị đầu kỳ
  + phần phân bổ mới
  + lãi/kết quả đầu tư đã được ghi nhận trong phạm vi
  + khoản thưởng đã đủ điều kiện và đã ghi tăng
  - khoản khấu trừ đã thực hiện
  - giá trị rút đã ghi giảm
  + điều chỉnh ròng có căn cứ
```

Đây là **phương trình giải thích số dư của mô hình**, không phải cam kết tăng trưởng. Với mô hình có đơn vị quỹ, cần diễn giải số lượng đơn vị và giá tại mỗi mốc; không cộng thêm một dòng lợi nhuận lần nữa nếu biến động giá đã nằm trong giá trị thị trường cuối kỳ.

Nếu cộng tất cả tài khoản con, giao dịch chuyển nội bộ giữa chúng phải triệt tiêu ở tổng hợp đồng. Nếu báo cáo từng tài khoản, chuyển ra và chuyển vào vẫn phải hiển thị. Chênh lệch do phạm vi không phải là tiền bị mất.

### 5.2. Đơn vị quỹ và giá định giá là hai chiều khác nhau

Ví dụ độc lập `VD-Q-01`, không cộng với ca chính ở mục 9:

| Quỹ giả lập | Số đơn vị tại mốc T | Giá một đơn vị T | Giá trị T |
|---|---:|---:|---:|
| A | 1.000 | 12.000 | 12.000.000 |
| B | 500 | 20.000 | 10.000.000 |
| Tổng | Không cộng số đơn vị khác quỹ | Không bình quân giá tùy ý | **22.000.000** |

Ở mốc T+1, không có mua/bán hay thu phí bằng hủy đơn vị; giá A là 11.400 và B là 20.600. Giá trị mới là 11.400.000 + 10.300.000 = **21.700.000 đồng**. Số đơn vị không đổi nhưng giá trị giảm 300.000 đồng. Đây không phải một lần hoàn phí 300.000, không làm phí lịch sử tự giảm, và cũng không chứng minh phí rủi ro của kỳ là 300.000.

Một ví dụ cơ chế thực tế: Điều 13, 19, 22 và 30 của sản phẩm Manulife Liên kết đơn vị — Đóng phí định kỳ, phiên bản 7, phân biệt phân bổ sau phí ban đầu, định giá theo đơn vị quỹ và xác định hoàn lại. Giá quỹ đã phản ánh phí quản lý quỹ; công thức chấm dứt còn có cấu phần tri ân nếu đủ điều kiện. Vì vậy, không áp một biểu thức rút gọn cho mọi thế hệ hợp đồng. [Điều khoản sản phẩm, phiên bản 7 năm 2026](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-phu-quy/XanhPhuQuy_TnC.pdf#page=10).

### 5.3. Phân loại khoản giảm trước khi giải thích với khách

| Khoản làm giảm hoặc chênh lệch | Có phải lỗ đầu tư không? | Bằng chứng cần xem |
|---|---|---|
| Phí được giữ lại trước phân bổ | Không | Quy tắc phí, giao dịch phân bổ |
| Phí rủi ro đã khấu trừ | Không | Kỳ, người, quyền lợi và bảng phí áp dụng |
| Phí quản lý đã khấu trừ | Không | Giao dịch và phiên bản biểu phí |
| Biến động giá quỹ | Có thể là kết quả đầu tư âm | Số đơn vị, giá và ngày định giá |
| Tiền khách đã rút | Không | Yêu cầu, ghi giảm và bằng chứng chi |
| Tiền chưa được nhận diện | Không phải biến động tài khoản hiện có | Sổ nguồn thu đang chờ |
| Chuyển giữa tài khoản con | Không tự tạo lỗ tổng hợp đồng | Hai vế chuyển có liên kết |
| Điều chỉnh sai đã được đảo | Không tự là phí mới | Giao dịch gốc, đảo và thay thế |

Không trả lời “do phí” khi chưa chỉ ra phí gì; cũng không trả lời “do thị trường” để che một lần ghi giảm trùng. Mục tiêu của cầu nối là biến chênh lệch thành các thành phần **kiểm chứng được**, chứ không chọn lời giải thích thuận tiện.

### 5.4. Không gộp điều kiện nhận thưởng với tài sản đã sẵn có

Một khoản thưởng dự kiến còn điều kiện không được cộng vào số dư đã xác nhận chỉ vì xuất hiện trong minh họa. Cần biết khoản ấy đã được ghi tăng tài khoản hay được trả riêng khi đủ điều kiện. Nếu đã nằm trong tài khoản thì không cộng lại lúc tính hoàn; nếu là quyền lợi riêng chưa đủ điều kiện thì không hứa sẽ nhận.

Đối với màn hình có cả minh họa và số thực tế, dùng nhãn, cột và mô tả khác nhau. “Theo giả định X tại cuối năm Y” không được rút gọn thành “số tiền hiện có”. Một thay đổi giả định không phải giao dịch làm biến động sổ thực tế.

## 6. Giá trị hoàn lại: đúng căn cứ, đúng mốc và đúng quy ước khấu trừ

### 6.1. Không chọn công thức trước khi phân loại quyền

| Yêu cầu | Phải xác định trước | Không được làm |
|---|---|---|
| Hỏi nếu chấm dứt hôm nay | Loại báo giá, mốc giả định và điều khoản | Đóng hợp đồng ngay khi tra cứu |
| Yêu cầu chấm dứt trước hạn | Người có quyền, hồ sơ hợp lệ, mốc chấm dứt và định giá | Chọn ngày thanh toán làm ngày hết bảo hiểm |
| Từ chối tiếp tục trong thời gian cân nhắc | Phạm vi pháp luật, ngày nhận hợp đồng và điều kiện | Dùng biểu phí giải ước thay cho căn cứ này |
| Hoàn tiền nộp nhầm | Nguồn tiền và quyền nhận hoàn | Rút từ giá trị tài khoản không liên quan |
| Rút một phần | Điều kiện rút, số tối đa, ảnh hưởng sau rút | Coi giá trị hoàn lại toàn bộ là hạn mức rút từng lần |
| Đáo hạn | Điều khoản quyền lợi đáo hạn | Dùng báo giá chấm dứt sớm để thay |
| Quyền lợi sự kiện | Sự kiện, hiệu lực, phạm vi và công thức quyền lợi | Trả đúng tài khoản rồi cho rằng hết trách nhiệm |

Điều 35 thuộc phần hợp đồng nhân thọ và sức khỏe quy định quyền cân nhắc đối với hợp đồng thời hạn trên một năm: mốc 21 ngày gắn với ngày nhận hợp đồng và căn cứ hoàn riêng. Điều 37 khoản 4 cũng đặt giới hạn với việc tự khấu trừ phí từ giá trị hoàn lại khi thiếu sự đồng ý, đồng thời loại trừ bảo hiểm nhóm khỏi quy định đó. BA không được suy từ “có giá trị” thành “được tự lấy để đóng phí”. [Luật Kinh doanh bảo hiểm, Điều 35 và 37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=20).

**Mốc định giá cần tách theo cơ chế sản phẩm:** khoản 4 Điều 103 và khoản 4 Điều 105 của bản hợp nhất 61/2026/VBHN-NĐ-BTC quy định khác nhau:

| Cơ chế | Mốc tài khoản để xác định giá trị hoàn lại |
|---|---|
| Liên kết chung | Tại ngày hợp đồng chấm dứt; trừ phí chấm dứt trước hạn áp dụng. [Điều 103(4)](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/10/61-vbhn-btc.signed.pdf#page=101) |
| Liên kết đơn vị | Dùng lần định giá tiếp sau ngày bên mua đề nghị chấm dứt; trừ phí chấm dứt trước hạn áp dụng. [Điều 105(4)](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/10/61-vbhn-btc.signed.pdf#page=102) |

Không thay cả hai mốc bằng ngày chi tiền. Đây là căn cứ phân biệt khi chấm dứt toàn bộ, không tự áp cho rút một phần hoặc tạm ứng; ca GT-2024.1 dưới đây vẫn là mô hình giả lập riêng.

### 6.2. Một công thức mô hình, không phải công thức luật cho mọi sản phẩm

Chỉ với sản phẩm giả lập `GT-2024.1` trong ca chính, quy tắc được cho đầy đủ như sau:

```text
Giá trị hoàn lại theo mô hình GT-2024.1
  = tổng giá trị tài khoản tại mốc tính được phép
  - phí chấm dứt chưa nằm trong giá trị tài khoản
  - khoản phải thanh toán hợp lệ chưa được phản ánh giảm
  + quyền lợi riêng được trả cùng đợt, nếu đủ điều kiện và chưa được cộng
```

Quy tắc còn xác định đối tượng được nhận, cách làm tròn, mốc chấm dứt và xử lý dữ liệu đến sau. Không suy ra các quyền đó chỉ từ biểu thức. Với sản phẩm khác, một cấu phần có thể không tồn tại hoặc nằm ở nơi khác; phải ánh xạ lại trước khi tính.

Nếu kết quả tính ra âm hoặc trái miền giá trị cho phép, không tự tạo khoản khách phải trả thêm, không tự áp hàm đưa về 0 rồi đóng hồ sơ. Đó là dấu hiệu cần đối chiếu điều khoản, dữ liệu và quy tắc xử lý; nghĩa vụ nợ và nghĩa vụ chi phải được kết luận theo căn cứ riêng.

### 6.3. Đã trừ ở đâu thì không trừ lần hai

Giả sử tài khoản đầu tháng có 92.000.000 đồng; phí đã thực sự ghi giảm 2.000.000, nên số dư đang hiển thị là 90.000.000. Nếu báo giá lấy 90.000.000 làm đầu vào, không trừ lại 2.000.000 dưới nhãn “phí đã thu trong năm”. Một khoản khác 800.000 còn nợ chỉ được trừ nếu hợp lệ, chưa nằm trong số dư và được phép xử lý ở bước này.

BA cần yêu cầu mỗi dòng khấu trừ trả lời đủ bốn câu:

1. Đây là nghĩa vụ nào, của kỳ nào và theo điều khoản nào?
2. Đã thu, đã ghi giảm, đang giữ chỗ hay mới dự kiến?
3. Đã được tính vào số đầu vào của báo giá chưa?
4. Có xuất hiện dưới mã khác trong một dòng khấu trừ khác không?

Một tổng nợ không có liên kết đến nguồn và trạng thái không đủ để kiểm soát trừ hai lần. Tương tự, kỳ phí tương lai chưa đến hạn không tự thành khoản nợ được khấu trừ chỉ vì đã nằm trên lịch dự kiến.

### 6.4. Không biến công thức hoàn lại thành công thức quyền lợi tử vong

Một sản phẩm có thể quy định quyền lợi rủi ro theo số tiền bảo hiểm, giá trị tài khoản, lựa chọn kế hoạch hoặc các điều kiện khác. Không tự cộng số tiền bảo hiểm với tài khoản, cũng không tự lấy số lớn hơn của hai số này nếu điều khoản không nói vậy.

Số tiền bảo hiểm 1 tỷ, tài khoản 90 triệu và báo giá hoàn lại 84,7 triệu là ba thông tin khác nhau. Sự tồn tại của cả ba không cho phép kết luận sẽ trả 1,1747 tỷ hoặc chỉ trả 84,7 triệu khi có sự kiện. Phải chuyển đúng ảnh chụp và điều khoản cho luồng giải quyết quyền lợi.

## 7. Thời gian, phiên bản và luồng xử lý

### 7.1. Các mốc không được dùng thay cho nhau

| Mốc | Câu hỏi được trả lời | Nguy cơ khi ghi đè |
|---|---|---|
| Ngày nhận tiền | Dòng tiền vào có từ khi nào? | Lấy ngày này làm ngày mua quỹ mặc định |
| Ngày chấp nhận giao dịch phí | Khi nào đủ điều kiện ghi nhận theo quy tắc? | Bỏ mất khoảng chờ xử lý |
| Ngày định giá | Giá nào dùng cho tài khoản? | Dùng giá mới cho ảnh chụp cũ |
| Thời điểm lập báo giá | Ai đã biết gì khi trả lời? | Không tái lập được lời giải thích đã gửi |
| Ngày nhận đủ yêu cầu hợp lệ | Mốc nào khởi động quyền theo điều khoản? | Lấy ngày nhân viên bấm duyệt thay thế |
| Mốc chấm dứt có hiệu lực | Trách nhiệm bảo hiểm dừng từ đâu? | Đồng nhất ngày chi tiền với ngày dừng |
| Ngày quyết định cuối | Khi nào khoản phải trả được xác nhận? | Coi dự tính là nghĩa vụ đã chốt |
| Ngày đối soát thanh toán | Khi nào xác nhận tiền ra đúng đích? | Coi gửi lệnh là khách đã nhận |
| Ngày xảy ra sự kiện | Chọn phiên bản bảo hiểm nào? | Dùng trạng thái hiện tại để từ chối quá khứ |

Cùng ngày dương lịch vẫn có thể khác thứ tự sự kiện. Nếu điều khoản hoặc vận hành cần đến giờ, múi giờ và thời điểm chốt, phải lưu đủ. Không thêm độ chính xác giả khi nguồn chỉ có ngày; trường hợp thứ tự chưa rõ cần xác minh và lưu giới hạn bằng chứng.

### 7.2. Luồng nghiệp vụ có cổng kiểm soát

```mermaid
flowchart TD
    A["Tiếp nhận câu hỏi hoặc yêu cầu"] --> B["Xác minh người và quyền"]
    B --> C{"Đủ thẩm quyền?"}
    C -- "Chưa" --> D["Bổ sung hoặc chuyển xác minh"]
    C -- "Đủ" --> E["Chọn sản phẩm và phiên bản"]
    E --> F{"Tra cứu hay thực hiện quyền?"}
    F -- "Tra cứu" --> G["Chọn mốc và loại giá trị"]
    F -- "Thực hiện" --> H["Xác định căn cứ và hồ sơ hợp lệ"]
    G --> I["Đối chiếu thu phí và sổ tài khoản"]
    H --> I
    I --> J{"Dữ liệu đủ và nhất quán?"}
    J -- "Chưa" --> D
    J -- "Đủ" --> K["Tính và lưu các cấu phần"]
    K --> L["Kiểm tra trừ trùng và quyền nhận"]
    L --> M{"Có yêu cầu thực hiện hợp lệ?"}
    M -- "Không" --> N["Gửi báo giá có điều kiện"]
    M -- "Có" --> O["Duyệt và giữ nguồn theo căn cứ"]
    O --> P["Chi trả và đối soát từng lần"]
    N --> Q["Lưu bằng chứng và trạng thái kết thúc"]
    P --> Q
```

Sơ đồ không mặc định mọi giao dịch thực hiện đều phải chấm dứt hợp đồng; nút H phân loại trước. Với yêu cầu chấm dứt, cập nhật mốc trách nhiệm theo quy tắc đã xác định, không chờ đến nút P mới suy ra. Nếu còn công việc mở, nút Q ghi bàn giao, người phụ trách và trạng thái; không đánh dấu toàn bộ đã thanh toán chỉ vì báo giá đã gửi.

### 7.3. Bản báo giá là một tài liệu có phiên bản

Một báo giá tối thiểu có mã, phạm vi, ngày tính, đầu vào, quy tắc, người nhận và mục đích sử dụng. Nếu có thay đổi dữ liệu sau đó, tạo bản mới liên kết bản cũ. Không sửa âm thầm con số đã gửi để lịch sử trông như chưa từng khác.

```text
Báo giá Q-1601-01
Mục đích: giải thích số liệu nếu chấm dứt theo giả định, không phải yêu cầu chấm dứt
Hợp đồng: HD-1601; bộ quy tắc giả lập GT-2024.1
Mốc tài khoản: 15/12/2026, dữ liệu đã chốt cho phạm vi báo giá
Giá trị tài khoản: 90.000.000 đồng
Phí chấm dứt giả lập: 4.500.000 đồng
Khoản phải thanh toán hợp lệ chưa phản ánh: 800.000 đồng
Quyền lợi riêng đủ điều kiện cộng: 0 đồng
Giá trị hoàn lại báo giá: 84.700.000 đồng
Khoản tiền nhận chưa nhận diện: 5.000.000 đồng, theo dõi ngoài báo giá
Trạng thái hợp đồng: không thay đổi bởi việc lập báo giá
```

Cụm “dữ liệu đã chốt” ở đây chỉ nói bộ số liệu của báo giá được đóng phiên bản; không cam kết mức ấy có hiệu lực vô thời hạn hoặc ngăn các nghiệp vụ khác. Nếu chốt thật theo mốc khác, phải tính lại và đối chiếu phần thay đổi.

## 8. Dữ liệu tối thiểu và các bất biến nghiệp vụ

### 8.1. Bốn nhóm dữ liệu cần liên kết nhưng không trộn

| Nhóm | Dữ liệu cốt lõi | Câu hỏi kiểm tra |
|---|---|---|
| Hợp đồng và quyền | Sản phẩm, thế hệ điều khoản, bên mua, người được bảo hiểm, chỉ định, hiệu lực | Ai được hỏi và được nhận khoản nào? |
| Thu phí | Nguồn thu, loại phí, kỳ, số tiền, nhận diện, đảo/hoàn | Tiền nào đã trở thành phí của hợp đồng? |
| Tài khoản | Tài khoản con/quỹ, đơn vị, giá, phân bổ, khấu trừ, rút, điều chỉnh | Tại sao có số dư hiện tại? |
| Định giá và chi trả | Báo giá, công thức, nợ, quyết định, giữ chỗ, lệnh chi, đối soát | Từ con số tính đến khoản thực nhận còn bước nào? |

Hồ sơ quyền lợi cần một sổ giới hạn riêng với người, quyền lợi, kỳ, sự kiện, số đã sử dụng và số đang giữ chỗ. Có liên kết đến cùng hợp đồng không có nghĩa được dùng chung trường số dư.

### 8.2. Bất biến phải kiểm chứng trên dữ liệu thật

- Một phần nguồn thu chỉ được sử dụng một lần; nhiều bản tin không tạo nhiều khoản tiền thật.
- Tổng phân bổ, tiền hoàn đã thực hiện và phần còn chờ của một nguồn phải giải thích được số thực nhận theo quy ước đã chọn.
- Giao dịch đảo phải liên kết giao dịch gốc; không xóa lịch sử để đạt số dư mong muốn.
- Cầu nối tài khoản phải đối chiếu trong cùng tiền tệ, phạm vi và mốc; không cộng giá trị cuối ngày với dòng giao dịch đã nằm trong đó.
- Một khoản khấu trừ đã phản ánh vào tài khoản không được đưa lại vào nợ phải trừ của cùng phép tính.
- Khoản thưởng chỉ được tính ở một nơi và khi đúng điều kiện; dự kiến không tự thành đã được hưởng.
- Cùng một báo giá không thể vừa dùng giá quỹ ngày T vừa gắn nhãn toàn bộ dữ liệu ngày T+2 mà không giải thích.
- Tra cứu hoặc báo giá không tự tạo quyền chi tiền hay kết thúc hiệu lực.
- Quyền lợi tại sự kiện phải dùng phiên bản và phạm vi có hiệu lực tương ứng, không dùng số tài khoản hiện tại để thay.
- Cập nhật giá trị, nộp thêm hoặc đổi người nhận tiền không tự tạo lại hạn mức bảo hiểm đã dùng.

### 8.3. Đối chiếu số học không thay thế kiểm tra tính hợp lệ

Hai phân bổ sai hợp đồng có thể bù nhau để tổng tiền toàn hệ thống vẫn cân. Một dòng nợ không hợp lệ cũng có thể được trừ khiến công thức “đúng” về số học. Vì thế, kiểm tra cần có cả **đúng nguồn, đúng quyền, đúng điều khoản, đúng thời điểm** và **đúng tổng**.

Khi dữ liệu không khớp, ghi rõ lớp sai lệch: nguồn thu, phân bổ phí, biến động tài khoản, báo giá hay thanh toán. Chỉ sửa đúng lớp có bằng chứng. Không dùng bút toán tài khoản giả để che một khoản tiền ngân hàng chưa tới.

## 9. Ví dụ hoàn chỉnh: đóng 122 triệu, tài khoản 90 triệu, báo giá 84,7 triệu

### 9.1. Dữ kiện và phạm vi ca chính

Ca `PV-1601` là sản phẩm giả lập có tài khoản bằng tiền; **không phải Manulife phiên bản 7 hoặc sản phẩm Sun Life**. Hợp đồng HD-1601 bắt đầu từ năm 2024, áp dụng GT-2024.1. Bên mua Mai, người được bảo hiểm Nam, người thụ hưởng tử vong Linh. Bổ trợ sức khỏe thu phí riêng, không tích lũy tài khoản theo quy tắc giả lập.

Ngày 16/12/2026, Mai chỉ hỏi giải thích số liệu và muốn biết nếu chấm dứt theo bộ số liệu ngày 15/12 sẽ được bao nhiêu. Mai **chưa gửi yêu cầu chấm dứt**. Bộ số liệu đã đối chiếu tại mốc này:

| Cấu phần lũy kế từ đầu hợp đồng | Tài khoản cơ bản | Tài khoản đóng thêm | Ngoài tài khoản |
|---|---:|---:|---:|
| Phí đã ghi nhận | 90.000.000 | 20.000.000 | Phí bổ trợ 12.000.000 |
| Khấu trừ trước phân bổ đã thực hiện | 9.000.000 | 400.000 | Không tính lại vào tài khoản |
| Phí rủi ro đã ghi giảm | 8.400.000 | 0 | Đã phản ánh |
| Phí quản lý đã ghi giảm | 1.200.000 | 0 | Đã phản ánh |
| Lãi/kết quả được ghi tăng ròng | 4.000.000 | 1.000.000 | Không có khoản thưởng riêng |
| Giá trị rút trước đây đã ghi giảm và đã chi | 2.000.000 | 4.000.000 | Không phải tiền đang chờ chi |

Có thêm một khoản tiền thật 5.000.000 đồng nhận ngày 16/12 từ nguồn R-1601-17 nhưng thiếu thông tin nhận diện. Theo giả định, khoản này **chưa đủ căn cứ ghi nhận vào phí HD-1601**, chưa nằm trong hai tài khoản và được theo dõi ở hàng chờ. Việc khách tự cộng tất cả chuyển khoản không làm nguồn ấy tự thuộc hợp đồng.

Quy tắc báo giá giả lập: phí chấm dứt 4.500.000 đồng, không nằm trong số dư tài khoản; khoản phải thanh toán hợp lệ 800.000 đồng đã được xác minh là chưa ghi giảm tài khoản; không có quyền lợi riêng đủ điều kiện cộng thêm. Kỳ phí tương lai 34.000.000 đồng đến hạn 01/01/2027 chưa được coi là khoản nợ để trừ trong báo giá này.

### 9.2. Cầu nối từ phí đến tài khoản

```text
Tài khoản cơ bản
 = 90.000.000 - 9.000.000 - 8.400.000 - 1.200.000
   + 4.000.000 - 2.000.000
 = 73.400.000 đồng

Tài khoản đóng thêm
 = 20.000.000 - 400.000 + 1.000.000 - 4.000.000
 = 16.600.000 đồng

Tổng giá trị tài khoản
 = 73.400.000 + 16.600.000
 = 90.000.000 đồng
```

Hai kết quả không được cộng với 12.000.000 phí bổ trợ như thể bổ trợ là một tài khoản thứ ba. Phí bổ trợ của ca đã thanh toán cho cơ chế bảo vệ tương ứng; quy tắc không hứa khoản tích lũy từ phần đó.

Kiểm tra cầu nối toàn bộ phạm vi tài khoản:

```text
Phí thuộc cơ chế tài khoản                      110.000.000
Cộng kết quả ghi tăng ròng                        5.000.000
Tổng cần giải thích                             115.000.000

Khấu trừ trước phân bổ                            9.400.000
Phí rủi ro đã ghi giảm                            8.400.000
Phí quản lý đã ghi giảm                           1.200.000
Giá trị rút đã ghi giảm                           6.000.000
Giá trị tài khoản còn lại                        90.000.000
Tổng các đích giải thích                         115.000.000
```

Nếu đối chiếu cả 122.000.000 đồng phí ghi nhận, phải thêm 12.000.000 đồng bổ trợ vào đúng phạm vi hai vế: 122.000.000 + 5.000.000 = 127.000.000; vế giải thích là 115.000.000 của cơ chế tài khoản cộng 12.000.000 bổ trợ. **127.000.000 trong phép đối chiếu này không phải cùng chỉ tiêu với 127.000.000 khách nói đã chuyển.** Hai số bằng nhau chỉ là trùng hợp: số thứ nhất cộng kết quả đầu tư, số thứ hai cộng nguồn 5.000.000 đang chờ. Không ghép hai phép đo chỉ vì cùng số.

### 9.3. Cầu nối từ tài khoản đến báo giá hoàn lại

| Thành phần báo giá Q-1601-01 | Số tiền | Vì sao chỉ tính một lần? |
|---|---:|---|
| Tài khoản tại mốc đã chọn | 90.000.000 | Đã bao gồm các khấu trừ và rút lịch sử |
| Trừ phí chấm dứt giả lập | 4.500.000 | Chưa nằm trong tài khoản |
| Trừ nghĩa vụ hợp lệ còn phải thanh toán | 800.000 | Đã xác minh chưa phản ánh ở dòng khác |
| Cộng quyền lợi riêng đủ điều kiện | 0 | Không có khoản được hưởng theo ca |
| **Giá trị hoàn lại báo giá** | **84.700.000** | Không phải bằng chứng đã chi |

Không trừ tiếp 9.400.000 phí trước phân bổ, 9.600.000 phí rủi ro và quản lý đã ghi giảm, hoặc 6.000.000 đã rút. Nếu trừ lại, báo giá thấp sai dù bảng có đủ nhãn nghe hợp lý.

Nguồn 5.000.000 đang chờ phải được xác minh và xử lý riêng. Nếu sau đó được xác định là nộp nhầm và duyệt hoàn, khoản hoàn nguồn thu ấy không làm tăng giá trị hoàn lại 84.700.000 lên 89.700.000; đó là **hai nghĩa vụ chi có căn cứ khác nhau**. Có thể trình bày tổng dự kiến nhận theo từng khoản, nhưng không đổi tên tổng thành giá trị hoàn lại.

### 9.4. Kết quả trả lời và bản ghi bàn giao

Cách trả lời phù hợp cho Mai:

> Đến mốc đối chiếu, hợp đồng đã ghi nhận 122.000.000 đồng phí gồm cơ bản, đóng thêm và bổ trợ. Giá trị hai tài khoản là 90.000.000 đồng; bảng đính kèm giải thích phần được phân bổ, các khấu trừ, kết quả ghi tăng và khoản đã rút. Với giả định chấm dứt theo bộ số liệu này, báo giá hoàn lại là 84.700.000 đồng. Khoản chuyển 5.000.000 đồng ngày 16/12 còn đang xác minh riêng; việc lập báo giá không làm hợp đồng chấm dứt.

Bản ghi bàn giao cần có:

| Nội dung | Kết quả ca chính |
|---|---|
| Quyền người hỏi | Mai được xác minh là bên mua hiện tại |
| Ý định | Giải thích và tra cứu; không có chỉ dẫn thực hiện chấm dứt |
| Phí ghi nhận | 122.000.000 đồng theo phạm vi đã nêu |
| Tài khoản | 90.000.000 đồng tại ảnh chụp ngày 15/12 |
| Báo giá | Q-1601-01, 84.700.000 đồng, có giả định và đầu vào |
| Tiền chờ | R-1601-17, 5.000.000 đồng, có người phụ trách xác minh |
| Khoản đã chi do báo giá | 0 đồng |
| Hiệu lực | Không thay đổi bởi thao tác tra cứu |
| Chuyển tiếp | Khi có yêu cầu thực hiện, kiểm tra lại hồ sơ và mốc định giá |

### 9.5. Ba quyết định thiết kế và lý do

**Quyết định 1 — Tách chỉ tiêu phí, tài khoản và tiền đang chờ.** Nếu chỉ có trường “tổng tiền”, khoản chưa nhận diện sẽ làm cả tài khoản và quyền hoàn tăng sai. Tách lớp giúp trả lời đúng tiền đang ở đâu mà không cần sửa lịch sử đóng phí.

**Quyết định 2 — Lưu từng cấu phần và cờ đã phản ánh vào đầu vào.** Chỉ lưu kết quả 84.700.000 khiến không phát hiện được một khoản phí bị trừ hai lần. Lưu nguồn, mốc và trạng thái cho phép người kiểm tra tái lập kết quả, đồng thời không phải tin một tổng nợ không rõ thành phần.

**Quyết định 3 — Tách báo giá khỏi giao dịch thực hiện quyền.** Mai có thể muốn tìm hiểu trước khi quyết định; tạo báo giá không được âm thầm kết thúc bảo hiểm. Luồng thực hiện cần xác thực ý định, căn cứ, mốc hiệu lực và quyền nhận, còn dữ liệu đã gửi phải giữ phiên bản.

### 9.6. Ba ngoại lệ độc lập của ca, không cộng vào nhau

**Ngoại lệ A — Khách quay lại vào ngày khác.** Giả sử ở một lần tra cứu độc lập, tài khoản tại mốc được phép mới là 90.600.000 đồng; các khoản được phép trừ vẫn 4.500.000 và 800.000, không có cấu phần khác. Báo giá mới là **85.300.000 đồng**. Giữ Q-1601-01 làm lịch sử và tạo Q-1601-02; không sửa bản cũ thành 85.300.000. Sự khác biệt 600.000 không chứng minh bản trước sai vì mốc đo khác nhau.

**Ngoại lệ B — Bản tin thu gửi lại hai lần.** Nguồn R-1601-17 có một giao dịch ngân hàng thật 5.000.000 nhưng có hai bản tin cùng tham chiếu. Chỉ ghi nhận một nguồn tiền; không cộng thành 10.000.000 và không đầu tư thêm lần hai. Nếu là hai giao dịch thật khác nhau, phải đối soát từng giao dịch, không tự xóa một khoản chỉ vì số tiền trùng.

**Ngoại lệ C — Người thụ hưởng yêu cầu nhận giải ước.** Linh dùng ảnh chụp thông tin chỉ định tử vong để yêu cầu chuyển 84.700.000 vào tài khoản của mình. Chưa có căn cứ đủ quyền nhận khoản này; dừng bước chi, xác minh đúng người có quyền và chỉ dẫn hợp lệ. Không đổi vai trò của Linh thành bên mua và không coi việc giữ bước chi là lý do xóa quyền lợi bảo hiểm của Nam.

## 10. Liên hệ hồ sơ quyền lợi: sổ hạn mức không phải sổ tài khoản

Để thấy vì sao không được dùng một số dư chung, xét nhánh quyền lợi sức khỏe **độc lập với việc giải ước**, trên cùng HD-1601. Bộ quyền lợi giả lập H-2026.1 có hiệu lực tại các sự kiện dưới đây: hạn mức năm 120.000.000 cho Nam; khấu trừ 2.000.000 cho mỗi sự kiện, không áp lại khi bổ sung cùng sự kiện; không có đồng chi trả hoặc hạn mức con khác trong ví dụ. Mức đủ điều kiện nêu dưới đây đã loại chi phí ngoài phạm vi.

| Hồ sơ | Dữ kiện và trạng thái | Kết quả theo quy tắc giả lập |
|---|---|---|
| C1, sự kiện 20/11 | Chi phí đủ điều kiện ban đầu 32.000.000 | 32.000.000 - 2.000.000 = 30.000.000 đã chi |
| C2, sự kiện 10/12 | Chi phí đủ điều kiện 70.000.000 | Được duyệt 68.000.000, giữ chỗ, chưa chi |
| C1 bổ sung | Thêm 8.000.000 hợp lệ của cùng sự kiện | Lũy kế 40.000.000 - 2.000.000 = 38.000.000; trả thêm 8.000.000 |
| C3, sự kiện 12/12 | Chi phí đủ điều kiện 25.000.000 | Theo sự kiện là 23.000.000 nhưng bị chặn bởi phần năm còn lại |

Sau khi C1 bổ sung được trả, tổng đã chi cho C1 là 38.000.000; C2 còn giữ chỗ 68.000.000. Phần năm chưa bị sử dụng hoặc cam kết là:

```text
120.000.000 - 38.000.000 - 68.000.000 = 14.000.000 đồng
C3 được duyệt thêm không vượt 14.000.000 trong bộ dữ kiện này.
Sau khi giữ chỗ C3: đã chi 38.000.000 + giữ chỗ 82.000.000 = 120.000.000.
```

Nếu bản bổ sung C1 được gửi lại, không trả thêm 8.000.000 lần nữa. Nếu C2 bị giảm hoặc từ chối sau xác minh có căn cứ, cập nhật đúng phần giữ chỗ và đánh giá lại hồ sơ liên quan; không mặc định mọi tiền đã chi đều có thể thu hồi. Quy tắc ưu tiên giữa hồ sơ và điều kiện phê duyệt phải rõ trước khi xử lý đồng thời.

Giá trị tài khoản 90.000.000 và báo giá 84.700.000 **không tham gia** công thức hạn mức này. Không giới hạn C2 xuống tài khoản còn lại, không trừ 38.000.000 khỏi tài khoản khi điều khoản giả lập không quy định, và không làm hạn mức năm trở về 120.000.000 khi khách nộp thêm tiền. Đối với sản phẩm thật có tương tác giữa tài khoản và quyền lợi, phải đặc tả tương tác theo điều khoản chứ không giả định luôn độc lập.

Khi hợp đồng thực sự bị chấm dứt sau này, hồ sơ đến sau nhưng liên quan sự kiện trước mốc chấm dứt vẫn cần được xét theo căn cứ và phiên bản có hiệu lực tại sự kiện. Không tự trả hay từ chối chỉ từ trạng thái hiện tại. Cần phân biệt mốc quyết định phạm vi bảo hiểm với mốc định giá tài khoản dùng trong công thức quyền lợi nếu sản phẩm quy định khác nhau.

## 11. Ngoại lệ vận hành và thông báo dễ gây hiểu nhầm

### 11.1. Tiền đã nhận nhưng tài khoản chưa đổi

Trước hết xác định tiền chưa nhận diện, phí đã chấp nhận nhưng chưa tới ngày phân bổ, hay phân bổ đã xong nhưng màn hình chưa cập nhật. Mỗi trường hợp có người xử lý và bằng chứng khác. Không gửi lời khẳng định “tiền thất lạc” hoặc “đã được đầu tư” nếu chưa biết đang ở lớp nào.

Thông báo nên nêu khoản tiền, trạng thái hiện tại, việc còn thiếu và mốc kiểm tra tiếp. Nếu thời điểm định giá phụ thuộc quy tắc hoặc dữ liệu chưa tới, nói rõ đang chờ; không hứa dùng giá của ngày khách chuyển khi điều khoản dùng mốc khác.

### 11.2. Tài khoản có giá trị nhưng chưa được phép rút toàn bộ

Có giá trị không đồng nghĩa mọi quyền rút đều mở. Một báo giá chấm dứt toàn bộ không phải hạn mức rút từng phần; điều kiện duy trì hợp đồng sau rút cũng là một câu hỏi khác. Không cho phép giao dịch chỉ vì phép so sánh số yêu cầu nhỏ hơn số dư trả về đúng.

Nếu đang có yêu cầu rút, chuyển quỹ hoặc chấm dứt dùng cùng nguồn, cần đánh giá tại điểm chốt và ngăn hai phương án cùng thực hiện trên một phần giá trị. Giữ chỗ phải có căn cứ, thời hạn và đường giải phóng; không dùng một cờ khóa vô thời hạn cho mọi nghiệp vụ của khách.

### 11.3. Đã duyệt hoàn lại nhưng thanh toán mất phản hồi

Ví dụ độc lập: khoản được duyệt 84.700.000 chia thành lần chi 50.000.000 đã đối soát và 34.700.000 đang chờ kết quả. Không báo đã trả đủ, không phát lệnh mới 34.700.000 khi chưa tra soát lệnh cũ. Nếu lệnh cũ thất bại cuối cùng mới đánh giá điều kiện phát lại; mọi lần gửi phải liên kết cùng nghĩa vụ chi.

Số tiền còn chờ chi không được cộng ngược vào giá trị tài khoản nếu giao dịch đã ghi giảm hợp lệ và chưa có điều chỉnh theo căn cứ. Nếu tiền quay lại, ghi nhận sự kiện trả về và trạng thái nghĩa vụ; không chỉ sửa nhãn thanh toán thành thất bại rồi mất dấu nguồn.

### 11.4. Dữ liệu lịch sử được điều chỉnh sau khi đã gửi báo giá

Giả sử phát hiện một lần rút đã ghi giảm hai lần. Phải kiểm chứng giao dịch gốc, bước ghi giảm và thanh toán; sau đó điều chỉnh có phê duyệt, lập ảnh chụp mới và đánh giá báo giá nào bị ảnh hưởng. Không tăng số dư trực tiếp bằng tay mà không có quan hệ với lỗi nguồn.

Nếu chỉ sai cách hiển thị nhưng sổ tính đúng, sửa lớp hiển thị, không tạo bút toán bù. Nếu báo giá đã dẫn tới thanh toán, cần xem xét tác động tài chính riêng; một bản báo giá mới không tự tạo quyền thu hồi tiền khách đã nhận.

### 11.5. Ngừng đóng phí không đồng nghĩa giữ nguyên giá trị mãi

Cần xem nghĩa vụ đóng phí, cách duy trì hiệu lực, khoản khấu trừ và điều kiện đặc thù của sản phẩm. Không suy từ việc đã đóng nhiều năm rằng hợp đồng tự miễn mọi phí tiếp theo; cũng không suy từ một kỳ chưa đóng rằng mọi quyền lợi lập tức mất.

Trả lời bằng trạng thái hợp đồng đã xác minh và các điều kiện áp dụng; không dùng giá trị hoàn lại để tự động đóng phí trái căn cứ. Những mô phỏng duy trì cần nêu rõ giả định, không đưa thành ngày chắc chắn mất hiệu lực nếu kết quả đầu tư hay khoản khấu trừ tương lai chưa xác định.

## 12. Tiêu chí nghiệm thu minh họa

Các tiêu chí dưới đây dành cho hệ thống xử lý mô hình giả lập của bài, không tự thay điều khoản sản phẩm thật.

**AC1 — Không nhầm phí quy năm với tổng đã đóng**
- Given: hợp đồng có phí quy năm và các kỳ đã thanh toán được quản lý riêng.
- When: người dùng xem tổng phí thực hiện đến mốc T.
- Then: chỉ cộng giao dịch thuộc phạm vi được công bố, không lấy mức quy năm nhân tuổi hợp đồng mà bỏ thực tế thu/đảo.

**AC2 — Tiền chưa nhận diện đứng ngoài tài khoản**
- Given: nguồn R-1601-17 thực nhận 5.000.000 chưa xác định hợp đồng.
- When: tra cứu HD-1601.
- Then: không cộng nguồn này vào phí đã ghi nhận hay giá trị tài khoản của HD-1601; hàng chờ vẫn giữ đủ nguồn tiền.

**AC3 — Phí đã nhận khác giao dịch đầu tư chờ định giá**
- Given: sản phẩm cho phép ghi nhận phí hợp lệ trước khi hoàn tất mua đơn vị quỹ.
- When: giao dịch đang chờ giá.
- Then: hai trạng thái được hiển thị riêng; không tự đảo phí chỉ vì chưa có số đơn vị cuối.

**AC4 — Cầu nối tài khoản tái lập được**
- Given: đủ các đầu vào của PV-1601 tại mốc 15/12.
- When: tính hai tài khoản.
- Then: kết quả là 73.400.000 và 16.600.000; tổng 90.000.000, không cộng phí bổ trợ 12.000.000 vào số dư.

**AC5 — Không trừ lại phí đã phản ánh**
- Given: giá trị 90.000.000 đã gồm các khấu trừ và rút lịch sử.
- When: lập Q-1601-01.
- Then: chỉ trừ 4.500.000 và 800.000 theo giả định; kết quả 84.700.000, không trừ lại các dòng đã nằm trong đầu vào.

**AC6 — Không dùng kỳ tương lai như nợ hiện tại**
- Given: kỳ 34.000.000 đến hạn 01/01/2027 và không thuộc nợ phải xử lý trong báo giá ca chính.
- When: lập báo giá ngày 16/12/2026.
- Then: không khấu trừ kỳ đó chỉ vì đã có trên lịch.

**AC7 — Tra cứu không kết thúc hợp đồng**
- Given: Mai chỉ được xác nhận đã yêu cầu báo giá.
- When: báo giá được gửi.
- Then: không tạo lệnh chi hoặc thay đổi hiệu lực; lưu mục đích và bằng chứng đã gửi.

**AC8 — Báo giá mới không sửa âm thầm bản cũ**
- Given: ảnh chụp khác cho tài khoản 90.600.000 và các cấu phần còn lại như ngoại lệ A.
- When: lập bản mới.
- Then: tạo Q-1601-02 bằng 85.300.000, liên kết Q-1601-01 và nêu thay đổi mốc.

**AC9 — Nhiều bản tin không thành nhiều tiền**
- Given: hai bản tin trỏ cùng một giao dịch ngân hàng thực 5.000.000.
- When: tiếp nhận lần hai.
- Then: không nhân đôi nguồn thu, phí hoặc đơn vị quỹ; vẫn giữ bằng chứng bản tin lặp.

**AC10 — Quyền nhận không lấy từ chỉ định sai phạm vi**
- Given: Linh chỉ có chỉ định hưởng quyền lợi tử vong, chưa có căn cứ khác cho giao dịch giải ước.
- When: yêu cầu nhận khoản hoàn lại.
- Then: không chi theo chỉ định ấy; chuyển xác minh quyền, không tự sửa chủ thể hợp đồng.

**AC11 — Một phần tài khoản không được dùng đồng thời hai lần**
- Given: yêu cầu rút và yêu cầu chấm dứt cùng dùng một phần giá trị, chưa chốt.
- When: cả hai tiến tới bước thực hiện.
- Then: kiểm tra lại phiên bản và quyền sử dụng ngay tại điểm chốt; không để cả hai cùng thành công với cùng phần giá trị.

**AC12 — Duyệt và trả đủ là hai trạng thái**
- Given: đã chi đối soát 50.000.000 trong tổng nghĩa vụ 84.700.000; lệnh 34.700.000 chưa rõ kết quả.
- When: hiển thị trạng thái và người dùng thử gửi lại.
- Then: nêu rõ còn chờ 34.700.000 và tra soát lệnh cũ trước; không báo trả đủ hoặc chi lặp.

**AC13 — Bổ sung cùng sự kiện không áp lại khấu trừ**
- Given: C1 đã trả 30.000.000 trên chi phí 32.000.000, bổ sung hợp lệ 8.000.000 cùng sự kiện.
- When: xét lũy kế theo H-2026.1 và còn đủ hạn mức.
- Then: tổng được hưởng là 38.000.000, chỉ trả thêm 8.000.000; bản bổ sung gửi lại không tạo lần trả mới.

**AC14 — Tài khoản không thay hạn mức quyền lợi**
- Given: sau bổ sung C1 đã chi 38.000.000, C2 giữ chỗ 68.000.000, hạn mức 120.000.000.
- When: xét C3 có kết quả theo sự kiện 23.000.000.
- Then: phần khả dụng là 14.000.000 theo giả định; không dùng tài khoản 90.000.000, không reset hạn mức do nộp thêm hoặc lập báo giá.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong nghiệp vụ | Cách sửa có thể kiểm tra |
|---|---|---|
| Gọi mọi khoản khách chuyển là phí đã đóng | Ghi nhận sai hợp đồng và quyền | Tách nguồn thu, nhận diện và phí đã chấp nhận |
| Lấy phí quy năm nhân số năm làm thực đóng | Sai khi thiếu kỳ, đổi lịch hoặc đảo thu | Cộng giao dịch hợp lệ theo kỳ và phạm vi |
| Cho toàn bộ phí bổ trợ vào tài khoản | Hứa khoản tích lũy không có trong điều khoản | Ánh xạ cơ chế từng loại phí trước khi tổng hợp |
| Coi phí trừ trước phân bổ là lỗ đầu tư | Giải thích sai nguyên nhân chênh lệch | Dùng cầu nối phân bổ–khấu trừ–kết quả–rút |
| Trừ phí quản lý quỹ lần nữa khi giá đã phản ánh | Làm giảm tài khoản hoặc báo giá sai | Xác định giá ròng hay gộp và vị trí phản ánh phí |
| Dùng một công thức hoàn lại cho mọi sản phẩm | Bỏ điều kiện, quyền lợi hoặc khoản khấu trừ riêng | Chọn đúng bộ quy tắc và miền áp dụng |
| Trừ nợ đã nằm trong số dư | Khách nhận thiếu | Gắn dòng nợ với trạng thái đã phản ánh vào đầu vào |
| Cộng thưởng minh họa vào tiền sẵn có | Tạo cam kết vượt quyền được hưởng | Tách dự kiến, đủ điều kiện và đã ghi tăng |
| Tra cứu báo giá đồng thời chấm dứt hợp đồng | Mất bảo vệ ngoài ý định khách | Yêu cầu chỉ dẫn thực hiện riêng, lưu bằng chứng |
| Chọn người thụ hưởng làm người nhận mọi khoản | Chi sai chủ thể | Xác định quyền nhận theo đúng căn cứ giao dịch |
| Coi duyệt hoặc gửi lệnh là đã trả | Báo sai trạng thái, dễ chi lặp | Theo dõi từng lần chi và bằng chứng đối soát |
| Dùng tài khoản làm quỹ bồi thường còn lại | Từ chối hoặc trả sai quyền lợi | Duy trì sổ hạn mức theo quyền lợi, người, kỳ, sự kiện |
| Hồ sơ bổ sung bị coi là sự kiện mới | Áp khấu trừ lại hoặc trả trùng | Gắn chứng từ vào hồ sơ gốc và tính lũy kế |
| Dùng số dư hiện tại để xét sự kiện quá khứ | Chọn sai phiên bản hoặc thời điểm | Giữ ảnh chụp lịch sử và quy tắc mốc sự kiện |

## 14. Bài thực hành

Mỗi bài độc lập. Chỉ dùng dữ kiện được cho; các quy tắc đều giả lập, không cộng kết quả giữa các bài.

### Bài 1 — Cầu nối ba loại số tiền

Hợp đồng EX-PV1 có phí cơ bản đã ghi nhận 60.000.000, đóng thêm 10.000.000 và phí bổ trợ thu riêng 6.000.000. Quy tắc giả lập không tích lũy từ bổ trợ. Phí trước phân bổ của hai khoản thuộc tài khoản là 6.000.000 và 200.000. Đã ghi giảm tài khoản phí rủi ro/quản lý tổng 4.800.000, đã ghi tăng kết quả ròng 2.000.000 và đã rút 3.000.000. Phí chấm dứt chưa phản ánh 2.500.000, nợ hợp lệ chưa phản ánh 500.000, không có thưởng riêng.

Hãy xác định tổng phí đã ghi nhận, giá trị tài khoản và báo giá hoàn lại. Giải thích vì sao không lấy tổng phí nhân một tỷ lệ cố định để thay.

<details>
<summary>Đáp án và lập luận bài 1</summary>

- Tổng phí theo phạm vi đã cho: 60.000.000 + 10.000.000 + 6.000.000 = **76.000.000 đồng**.
- Phân bổ vào tài khoản: 70.000.000 - 6.000.000 - 200.000 = **63.800.000 đồng**.
- Tài khoản: 63.800.000 - 4.800.000 + 2.000.000 - 3.000.000 = **58.000.000 đồng**.
- Báo giá: 58.000.000 - 2.500.000 - 500.000 = **55.000.000 đồng**.

Không trừ lại 4.800.000 hoặc 3.000.000 vì đã phản ánh trong 58.000.000. Phí bổ trợ 6.000.000 được tính trong tổng phí nhưng không tạo tài khoản theo dữ kiện. Tỷ lệ hoàn trên tổng phí tình cờ tính được không phải quy tắc để áp cho hợp đồng khác.

</details>

### Bài 2 — Giá quỹ đổi nhưng lịch sử phí không đổi

EX-PV2 có 800 đơn vị A và 600 đơn vị B. Tại T, giá A 15.000, B 10.000. Tại T+1, giá A 14.000, B 10.500; không có mua/bán trong khoảng này. Giá được cho là giá đã phản ánh phí quản lý quỹ; không có khoản phí đó cần trừ thêm. Tổng phí lịch sử đã ghi nhận là 25.000.000. Nếu báo giá giả lập ở T+1 trừ 1.000.000 phí chấm dứt, không có nợ và không có khoản cộng, kết quả thế nào?

<details>
<summary>Đáp án và lập luận bài 2</summary>

Giá trị T = 800 × 15.000 + 600 × 10.000 = **18.000.000 đồng**. Giá trị T+1 = 800 × 14.000 + 600 × 10.500 = 11.200.000 + 6.300.000 = **17.500.000 đồng**. Biến động giá trị là âm 500.000, số đơn vị không đổi.

Báo giá giả lập T+1 = 17.500.000 - 1.000.000 = **16.500.000 đồng**. Không trừ phí quản lý quỹ lần nữa, không sửa tổng phí lịch sử 25.000.000 thành 24.500.000. So sánh với phí đóng chỉ cho thấy hai đại lượng khác nhau; chưa đủ để gán toàn bộ chênh lệch cho đầu tư.

</details>

### Bài 3 — Tiền chờ và phí chờ định giá không giống nhau

EX-PV3 có hai nguồn thực nhận riêng: R1 4.000.000 chưa xác định được hợp đồng; R2 7.000.000 đã chấp nhận là phí đóng thêm của EX-PV3 theo quy tắc, đang chờ ngày định giá mua đơn vị. Hệ thống nhận lại hai bản tin của R2 nhưng ngân hàng xác nhận chỉ có một giao dịch R2. Nhân viên đề xuất cộng 18.000.000 vào tài khoản rồi sửa sau.

Chỉ ra cách phân loại và hành động đúng. Có thể kết luận ngay EX-PV3 chưa đóng phí R2 không?

<details>
<summary>Đáp án và lập luận bài 3</summary>

R1 theo dõi ngoài phí và tài khoản của EX-PV3 khi chưa đủ căn cứ nhận diện. R2 có một khoản thực nhận **7.000.000**, không phải 14.000.000; phí đã được chấp nhận theo dữ kiện nhưng kết quả mua đơn vị còn chờ. Không cộng 18.000.000 vào tài khoản và không tạo số đơn vị khi chưa có kết quả định giá hợp lệ.

Không kết luận chưa đóng R2 chỉ vì chưa có đơn vị quỹ; phải dùng định nghĩa ghi nhận phí của sản phẩm. Giữ thông tin loại phí, mốc chấp nhận, mốc định giá còn chờ và bản tin lặp. Tổng hai nguồn tiền thật là 11.000.000 nhưng không phải toàn bộ đã thuộc tài khoản EX-PV3.

</details>

### Bài 4 — Báo giá, người có quyền và tiền đã trả

EX-PV4 có báo giá tham khảo 42.000.000 cho bên mua Hà; người được bảo hiểm Minh, người thụ hưởng tử vong An. Hà chưa yêu cầu chấm dứt. An đề nghị nhận tiền vào tài khoản của mình. Xét riêng một nhánh độc lập sau đó: giả sử giao dịch thực hiện đã có đầy đủ căn cứ, nghĩa vụ được duyệt cuối cùng 41.600.000, lần chi 25.000.000 đã đối soát, lần chi 16.600.000 mất phản hồi.

Nêu kết luận ở thời điểm chỉ có báo giá và cách xử lý nhánh thanh toán độc lập.

<details>
<summary>Đáp án và lập luận bài 4</summary>

Ở thời điểm báo giá, không kết thúc hợp đồng hoặc chi cho An chỉ từ chỉ định tử vong; xác minh đúng quyền và ý định thực hiện. Báo giá 42.000.000 không chứng minh đã phát sinh khoản phải trả cuối cùng hay đã chi.

Ở nhánh thực hiện độc lập, nghĩa vụ cuối cùng là **41.600.000**, đã trả xác nhận **25.000.000**, còn lệnh **16.600.000** chưa rõ kết quả. Tra soát lệnh ấy trước khi phát lại; không báo đã trả đủ, không tạo khoản chi 42.000.000 và không cộng thêm 400.000 chỉ để bằng báo giá tham khảo. Lưu mốc và căn cứ của quyết định cuối cùng khác với báo giá.

</details>

### Bài 5 — Bổ sung và hai hồ sơ cùng hạn mức

EX-PV5 có bổ trợ giả lập với hạn mức năm 100.000.000, khấu trừ 1.000.000 mỗi sự kiện, không áp lại cho chứng từ bổ sung cùng sự kiện. C1 có chi phí đủ điều kiện 26.000.000 và đã trả 25.000.000. C2 khác sự kiện, chi phí 51.000.000, đã duyệt và giữ chỗ 50.000.000 chưa chi. C1 bổ sung hợp lệ 10.000.000 đến trước C3. C3 là sự kiện mới có chi phí đủ điều kiện 31.000.000. Không có giới hạn khác. Giá trị tài khoản hiện tại là 18.000.000; việc nộp thêm 5.000.000 không làm thay đổi bộ quyền lợi.

Tính khoản bổ sung C1, phần khả dụng trước C3 và số tối đa cho C3. Nếu C1 bổ sung được gửi lại, có thay đổi không?

<details>
<summary>Đáp án và lập luận bài 5</summary>

C1 lũy kế đủ điều kiện 36.000.000, trừ khấu trừ một lần 1.000.000 thành 35.000.000. Đã trả 25.000.000 nên trả thêm **10.000.000**. Sau đó đã chi C1 35.000.000 và giữ chỗ C2 50.000.000, phần năm còn khả dụng **15.000.000**.

C3 theo sự kiện là 31.000.000 - 1.000.000 = 30.000.000, nhưng chỉ được duyệt thêm tối đa **15.000.000** trong giả định này. Không dùng tài khoản 18.000.000 để thay giới hạn, không làm hạn mức thành 105.000.000 do nộp thêm tiền. Bản bổ sung C1 gửi lại không tạo sự kiện mới, không trả thêm lần nữa và không áp khấu trừ lại.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao hai chỉ tiêu cùng mang đơn vị đồng vẫn không được dùng thay nhau?
2. Vì sao phí đã được chấp nhận nhưng chưa mua đơn vị quỹ khác tiền chưa nhận diện hợp đồng?
3. Cần biết điều gì để xác định khoản khấu trừ có bị tính hai lần không?
4. Vì sao “không áp dụng”, “bằng 0” và “chưa định giá” phải có trạng thái riêng?
5. Một báo giá hoàn lại cần thông tin gì để không trở thành cam kết thanh toán vô điều kiện?
6. Vì sao người thụ hưởng tử vong không tự được nhận khoản chấm dứt trước hạn?
7. Khi khách ngừng đóng phí, tại sao không được tự lấy giá trị hoàn lại để đóng thay hoặc kết luận mất hiệu lực ngay?
8. Hồ sơ bổ sung và hạn mức dùng chung liên quan thế nào với giá trị tài khoản?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Chúng đo nghĩa vụ, dòng tiền, số dư hoặc quyền khác nhau, với phạm vi và mốc khác nhau. Số bằng nhau không chứng minh nghĩa giống nhau.
2. Trường hợp đầu đã đáp ứng căn cứ ghi nhận phí theo giả định, chỉ còn bước đầu tư; trường hợp sau chưa đủ căn cứ gắn vào hợp đồng. Không dùng một nhãn chờ cho cả hai để suy ra cùng kết luận.
3. Phải biết nguồn nghĩa vụ, kỳ, điều khoản, trạng thái đã thu/ghi giảm và việc khoản ấy đã nằm trong đầu vào báo giá hay chưa; đồng thời nhận diện mã khác của cùng khoản.
4. Chúng lần lượt nói về mô hình sản phẩm, kết quả tính và trạng thái dữ liệu. Gộp thành 0 làm khách hiểu sai và làm mất cảnh báo xử lý.
5. Mục đích, người có quyền, hợp đồng/phiên bản, mốc tài khoản, giả định, các khoản cộng trừ, trạng thái và điều kiện phải tính lại. Báo giá không tự tạo yêu cầu thực hiện.
6. Quyền nhận theo căn cứ giao dịch; chỉ định cho quyền lợi tử vong không tự trao quyền giải ước khi người được bảo hiểm còn sống. Phải kiểm tra đúng bên mua và chỉ dẫn hợp lệ.
7. Cần kiểm tra quy tắc duy trì, khấu trừ, gia hạn, sự đồng ý và tình trạng hợp đồng. Có giá trị không đồng nghĩa được tự sử dụng; thiếu một kỳ không tự trả lời toàn bộ hiệu lực.
8. Hồ sơ phải tính lũy kế theo sự kiện và giới hạn đúng người/quyền lợi/kỳ. Tài khoản không tự là quỹ hạn mức; chỉ liên kết tính toán khi điều khoản cụ thể quy định tương tác.

</details>

## 16. Checklist nghiệm thu

- [ ] Chỉ tiêu phí ghi rõ loại phí, kỳ, phạm vi và mốc lũy kế.
- [ ] Mức phí quy năm không bị dùng thay thực tế đóng.
- [ ] Tiền chưa nhận diện và phí chờ định giá được phân biệt.
- [ ] Vai trò bên mua, người được bảo hiểm, người thụ hưởng và người nộp được giữ riêng.
- [ ] Quyền tra cứu, quyền yêu cầu và quyền nhận được kiểm tra cho từng giao dịch.
- [ ] Xác định sản phẩm có hay không có cơ chế tài khoản và giá trị hoàn lại.
- [ ] Không áp dụng, 0, ước tính và thiếu dữ liệu có trạng thái khác nhau.
- [ ] Cầu nối tài khoản có nguồn cho phân bổ, khấu trừ, kết quả, rút và điều chỉnh.
- [ ] Tài khoản con/quỹ được tổng hợp cùng tiền tệ, mốc và phạm vi.
- [ ] Số đơn vị và giá định giá truy vết được khi có cơ chế quỹ.
- [ ] Khoản đã phản ánh vào giá hoặc số dư không bị trừ thêm lần nữa.
- [ ] Khoản thưởng dự kiến, đủ điều kiện và đã ghi tăng không bị gộp.
- [ ] Căn cứ hoàn lại được tách khỏi cân nhắc, nộp nhầm, rút phần và đáo hạn.
- [ ] Báo giá có mã, phiên bản, giả định và điều kiện sử dụng rõ ràng.
- [ ] Tra cứu không tự tạo giao dịch chấm dứt hoặc lệnh thanh toán.
- [ ] Mốc chấm dứt, định giá, duyệt và đối soát chi không bị dùng thay nhau.
- [ ] Xử lý yêu cầu lặp và giao dịch đồng thời không dùng cùng nguồn hai lần.
- [ ] Hồ sơ quyền lợi dùng phiên bản có hiệu lực tại sự kiện và mốc định giá đúng quy tắc.
- [ ] Bổ sung, trùng, khấu trừ và hạn mức dùng chung được tính trên sổ quyền lợi phù hợp.
- [ ] Đầu ra nêu rõ phần đã chốt, phần đang chờ và người tiếp nhận việc còn mở.

## 17. Kết luận

Một thiết kế giá trị hợp đồng đáng tin không chỉ trả ra ba con số. Nó giải thích được phí nào đã được ghi nhận, phần nào đi vào tài khoản, số dư đã phản ánh khoản gì và điều kiện nào biến một kết quả tính thành khoản có thể thanh toán. Tách lớp như vậy vừa giúp khách hiểu chênh lệch, vừa chặn lỗi trừ hai lần, chi sai người và giải ước ngoài ý định.

Luôn giữ riêng trách nhiệm bảo hiểm: phiên bản có hiệu lực tại sự kiện, quyền lợi, mức khấu trừ và hạn mức còn lại không được suy từ tài khoản hiện tại. Khi chưa đủ bằng chứng, kết quả đúng là chỉ ra điều còn thiếu và giữ luồng xử lý rõ ràng, không phải tạo một số 0 hoặc một cam kết hoàn tiền cho nhanh.

## 18. Tài liệu tham khảo

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đối chiếu Điều 4 về thuật ngữ, Điều 35 về thời gian cân nhắc và Điều 37 về đóng phí nhân thọ; áp dụng đúng phạm vi từng quy định.
2. [Manulife — Quy tắc, điều kiện và điều khoản sản phẩm Liên kết đơn vị — Đóng phí định kỳ, phiên bản 7, ban hành năm 2026](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-phu-quy/XanhPhuQuy_TnC.pdf). Tham khảo Điều 13, 19, 22, 30 và phụ lục thuật ngữ để thấy cơ chế phân bổ, giá quỹ và cấu phần hoàn lại theo một sản phẩm cụ thể; không sao chép điều kiện sang ca giả lập.
3. [Sun Life Việt Nam — Hiểu nhanh về mệnh giá bảo hiểm và phí bảo hiểm](https://www.sunlife.com.vn/vn/ca-nhan/lam-sao-quan-ly-tai-chinh-hieu-qua/thong-tin-thi-truong/ban-co-the-duoc-bao-ve-o-muc-nao/). Nguồn giải thích thuật ngữ; không thay thế điều khoản xác lập quyền của một hợp đồng cụ thể.

4. [Bộ Tài chính — Bản hợp nhất 61/2026/VBHN-NĐ-BTC ngày 29/10/2026 về Nghị định hướng dẫn Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/10/61-vbhn-btc.signed.pdf). Tra Điều 103(4), 105(4) để phân biệt mốc tài khoản và phí chấm dứt trước hạn của hai cơ chế liên kết đầu tư.

Các nguồn được mở kiểm tra ngày 17/12/2026. Số liệu và quy tắc học tập trong bài được xây dựng riêng, không phải bảng minh họa thương mại, dự báo đầu tư hoặc biểu phí của các nguồn trên.
