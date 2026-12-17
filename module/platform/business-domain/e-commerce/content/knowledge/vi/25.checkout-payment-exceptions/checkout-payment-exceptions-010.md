# Thực hành lập hướng xử lý cho đơn đã thu tiền nhưng không còn hàng

> **Trọng tâm bài học:** Lập hướng xử lý cho đơn đã thu tiền nhưng thiếu hàng theo đúng dòng, số lượng, lựa chọn của khách và nguồn hoàn. **Nguyên tắc cốt lõi:** Tiền thật không tạo thêm hàng; hủy phần thiếu phải giữ quyền của phần còn lại và giải quyết đúng một lần từng nghĩa vụ trả khách.

## Mục tiêu học tập

- Phân biệt thiếu vật lý, thiếu khả dụng và tình trạng chưa đủ bằng chứng để kết luận không thể giao.
- Tính giá trị phần tiếp tục, quyền hoàn và tiền bảo đảm từ giá từng đơn vị, phí và các khoản thu thật.
- Lập phiếu quyết định có lựa chọn đã xác nhận, phạm vi chặn/giao và người theo dõi việc chưa hoàn tất.
- Thiết kế kết quả nhất quán khi hủy cạnh tranh bàn giao, thông báo lặp hoặc tiền đến sau khi sản phẩm cuối thuộc người khác.
- Viết tiêu chí nghiệm thu phân biệt trả trước, thu hộ, hoàn chưa rõ và hai khoản thu thật theo từng nguồn.

## 1. Bài toán thực hành: có tiền nhưng không có quyền tự hứa giao

Đơn đã được ghi nhận thu đủ. Khi kho chuẩn bị hàng, một dòng không còn số lượng có thể bán. Nhân viên đề nghị đổi đơn sang “thất bại”, hoàn hết tiền hoặc lấy hàng đang giữ cho người mua khác để giải quyết nhanh. Cả ba cách đều có thể làm sai: xóa dấu khoản thu thật, hủy cả phần còn thực hiện được hoặc chuyển thiệt hại sang một khách khác.

Bài thực hành yêu cầu lập **hướng xử lý có thể bàn giao cho bán hàng, kho, hỗ trợ, thanh toán và kiểm thử**. Kết quả không phải chỉ một sơ đồ trạng thái. Người học phải chỉ rõ dòng nào còn được giao, dòng nào cần dừng, khách đã chọn gì, số tiền nào phải trả lại và bằng chứng nào kết thúc từng việc.

Phạm vi chính là đơn thương mại điện tử đã chấp nhận và đã có khoản thu thật. Một số ca độc lập dùng kết quả đến muộn, hai khoản thu thật hoặc thu hộ để kiểm tra xem phương án có phụ thuộc sai vào nhãn “đã trả” hay không. Đây là dữ kiện và chính sách giả định của bài, không phải khẳng định mọi cửa hàng hoặc mọi phương thức đều xử lý như nhau.

Sau khi xác minh đã thiếu hàng, một phương án chỉ đạt khi giải quyết được đồng thời bốn câu hỏi:

- **Tiền:** đã thu bao nhiêu từ nguồn nào, phần nào được giữ lại hợp lệ, phần nào còn phải hoàn?
- **Hàng:** thiếu dòng và số lượng nào, giữ chỗ nào còn hợp lệ, phần nào đã bàn giao hoặc đã hủy?
- **Quyết định của khách:** tiếp tục phần còn lại, chờ bổ sung, đổi sang mặt hàng khác hay hủy toàn bộ đã được xác nhận đến đâu?
- **Tác động thực tế:** các yêu cầu dừng, giải phóng, sửa lệnh giao và hoàn tiền đã được gửi, được chấp nhận hay hoàn thành?

Không dùng một kết quả tiền để trả lời thay cả bốn câu hỏi. “Thu thành công” chứng minh sự thật tài chính sau khi kiểm chứng phù hợp; nó không làm một sản phẩm hỏng trở thành bán được và không thu hồi quyền hàng đã cấp hợp lệ cho khách khác.

## 2. Hồ sơ đầu vào phải chốt trước khi chọn phương án

### 2.1. Phân biệt thiếu vật lý, thiếu khả dụng và chưa rõ tình trạng

Một màn hình tồn bằng 0 chưa đủ để kết luận nhà bán không thể thực hiện. Ngược lại, một dòng hiện “đã giữ” cũng chưa chứng minh hàng còn đủ chất lượng để giao.

| Dữ kiện | Ý nghĩa cần xác minh | Không được suy ra ngay |
|---|---|---|
| Kệ không tìm thấy sản phẩm | Có thể sai vị trí, đang soạn hoặc thiếu vật lý | Chắc chắn mất hàng và phải hoàn hết |
| Tồn vật lý còn 1 nhưng sản phẩm hỏng | Có vật thể nhưng không có hàng đủ điều kiện bán | Có thể giao nếu đơn đã trả |
| Tồn khả dụng bằng 0 vì hàng đã giữ cho chính đơn | Có thể đơn vẫn có quyền với hàng ấy | Đơn thiếu hàng vì không còn khả dụng cho người mua mới |
| Hàng còn nhưng thuộc quyền giữ hợp lệ của đơn khác | Chưa có nguồn được phép dùng cho đơn đang xét | Đơn trả tiền sớm hơn được tự lấy lại |
| Giữ chỗ hết hạn, tiền được biết sau đó | Cần đọc quyết định đóng đơn và quyền đã nhả | Tiền ở nguồn phát sinh trước thì luôn được phục hồi |
| Đối tác báo “hết” nhưng chưa xác nhận phạm vi | Chưa biết thiếu toàn dòng, một số lượng hay một điểm kho | Hủy toàn bộ đơn hoặc tự mua thay |

Hồ sơ thiếu hàng phải có phạm vi: mã đơn, dòng, số lượng chưa bàn giao, nguồn thực hiện, trạng thái chất lượng và kết luận của bên có thẩm quyền. “Kho hết hàng” không phải phạm vi đủ để tính tiền hoàn nếu một dòng có ba sản phẩm nhưng chỉ thiếu một.

### 2.2. Ảnh chụp đơn đã được khách chấp nhận

Trước khi sửa bất kỳ số tiền nào, lấy bộ dữ kiện của đúng đơn đã chấp nhận:

1. Dòng hàng, biến thể, số lượng và giá đã chốt.
2. Giảm giá của từng dòng và phần giảm toàn đơn đã phân bổ.
3. Phí vận chuyển, phí khác thuộc nghĩa vụ khách và chính sách hoàn phí của tình huống.
4. Phương thức, các lần thử, các khoản đã thu thật và khoản chưa rõ kết quả.
5. Trạng thái hủy, trả, hoàn đã có, kể cả khoản hoàn đang xử lý.
6. Giữ chỗ và bằng chứng bàn giao của từng phần, không chỉ trạng thái chung của đơn.
7. Quyền ưu đãi đã tiêu thụ hoặc được phục hồi theo chính sách nào.
8. Các lựa chọn và cam kết đã trao đổi với khách.

Không tính lại đơn cũ từ giỏ hiện tại. Một thay đổi giá niêm yết hoặc chương trình khuyến mãi sau khi đặt không tự làm thay đổi mức khách đã trả cho đơn vị bị thiếu.

### 2.3. Phạm vi bằng chứng thanh toán

Trong các bài dưới đây, “đã thu” nghĩa là có bằng chứng hợp lệ gắn được với đúng người bán, đơn/nghĩa vụ, tiền tệ và nghiệp vụ thu. Một ảnh chụp màn hình, việc khách quay về trang cảm ơn hoặc một lệnh thu mới được tiếp nhận chưa tự đạt điều kiện ấy.

Nếu chỉ có quyền giữ tiền chưa thu, xử lý phần chưa dùng có thể là dừng hoặc giải tỏa quyền thu thay vì hoàn một khoản đã thu. Không cộng quyền giữ tiền vào tổng tiền thật và không vừa giải tỏa vừa hoàn cùng một giá trị như hai quyền độc lập. Hợp đồng phương thức phải làm rõ kết quả nào đã xảy ra.

Bài này không hướng dẫn cấu hình cổng thanh toán. Người học đặc tả câu hỏi, căn cứ và kết quả nghiệp vụ cần quan sát; nhóm tích hợp xác nhận cách lấy bằng chứng và phạm vi bảo đảm tương ứng.

## 3. Tính tiền theo phần nghĩa vụ còn thực hiện

### 3.1. Các đại lượng dùng trong toàn bài

Trong mỗi tình huống độc lập, dùng VND và các ký hiệu sau:

| Ký hiệu | Ý nghĩa trong bài |
|---|---|
| `C` | Tổng khoản thu thật đã được xác minh của đúng hồ sơ |
| `F` | Tổng tiền đã hoàn thành công, có căn cứ kết thúc |
| `N` | Tổng nghĩa vụ phải trả khách nhưng chưa hoàn thành, gồm cả phần đang chờ hoặc thất bại chưa giải quyết |
| `D` | Giá trị nghĩa vụ bán đang có hiệu lực sau các điều chỉnh được chấp nhận; là căn cứ đối chiếu phần tiền được giữ theo chính sách, không tự chứng minh hàng còn đủ |
| `U` | Tiền chưa phân loại hoặc chưa đủ căn cứ phân bổ trong phạm vi đang đối chiếu |

`D` không phải dư nợ còn phải thu. Sau khi giao phần hợp lệ, D vẫn giải thích số tiền nhà bán được giữ. Xóa D về 0 chỉ vì đã giao sẽ làm mất cơ sở đối chiếu.

Với các ca trả trước đã thu đủ, đã phân loại đầy đủ và không có phí nguồn, đảo thu hoặc điều chỉnh khác, yêu cầu kiểm tra:

```text
C = F + N + D
Tiền đã thu còn lại sau các khoản hoàn thành công = C - F
Phần tiền bảo đảm cho phần được giữ lại = C - F - N
```

Khi còn một khoản chưa phân loại, ghi rõ U và kiểm tra `C = F + N + D + U` nếu các thành phần đã được xác định theo quy ước đó. Không đặt U bằng 0 cho đẹp báo cáo. Cũng không coi mọi số chưa phân loại là quyền hoàn đã được phê duyệt: cần xác minh nguyên nhân, nguồn và nghĩa vụ.

Các đẳng thức là công cụ đối chiếu trong phạm vi giả định, không thay bằng chứng thực tế. Nếu có đảo thu, tranh chấp, chuyển đổi tiền tệ hoặc khoản thu chỉ thuộc một phần hồ sơ khác, phải mô tả riêng thay vì ép số vào C hoặc N của đơn.

### 3.2. Giá thực trả của đơn vị bị thiếu

Giả sử dòng L gồm hai sản phẩm có cùng giá và được phân bổ giảm 50.000 trên tổng trước giảm 500.000. Giá thực trả của dòng là 450.000, tức 225.000 một sản phẩm. Nếu một sản phẩm không thể giao và chính sách giữ nguyên ưu đãi của phần còn lại, mức điều chỉnh hàng là 225.000, không phải 250.000.

Nếu hai đơn vị có phân bổ khác nhau, không tự chia đều. Phải dùng phân bổ đã chốt đến đơn vị hoặc quy tắc làm tròn có thể truy lại. Tổng tiền điều chỉnh cho các phần không được vượt phần thực trả của dòng và phải cộng khớp tổng giảm đã phân bổ.

Phí giao là một thành phần riêng. “Hoàn tiền hàng bị thiếu” không tự trả lời phí còn thu hay hoàn. Các bộ đề dưới đây nói rõ phí được giữ khi khách vẫn chấp nhận nhận phần còn lại và hoàn khi hủy toàn bộ trước giao. Không tự bổ sung phí chia kiện hoặc thu lại ưu đãi ngoài dữ kiện.

### 3.3. Một quyền hoàn, nhiều lần thực hiện

Một nghĩa vụ hoàn 360.000 có thể gặp lỗi thực hiện. Khi lệnh đầu đang chờ hoặc chưa rõ, N vẫn 360.000. Việc nhân viên gửi lại yêu cầu không tạo N thành 720.000.

Chỉ khi có căn cứ hoàn hoàn tất mới tăng F và giảm N cùng một giá trị. Nếu lệnh được kết luận thất bại, nghĩa vụ không biến mất. Nếu được phép thử lại, phải liên kết lần thử thay thế với cùng nghĩa vụ và xác minh không hoàn đôi. “Chưa nhận phản hồi” không phải kết luận thất bại đủ để mở một khoản hoàn độc lập.

Theo dõi hạn mức theo từng khoản thu, không chỉ tổng đơn. Một khoản A thu 655.000 không thể bị yêu cầu hoàn 925.000 chỉ vì tổng cả đơn đã thu từ hai nguồn là 1.310.000. Nguồn tiền và nguyên nhân hoàn phải đi cùng nhau.

## 4. Tập phương án được phép xem xét

### 4.1. Chặn đúng phần không còn khả năng thực hiện

Ngay khi có căn cứ thiếu, dừng việc hứa giao và cấp quyền giao cho đúng phần bị ảnh hưởng. Nếu đang kiểm tra chưa kết luận, nhãn phù hợp là “đang xác minh khả năng thực hiện”, không phải “đã hủy” hoặc “đã hoàn”.

Phần hàng khác không nhất thiết phải dừng vĩnh viễn. Tuy nhiên, trước khi cho tiếp tục cần biết khách có chấp nhận tách phần, phí có thay đổi và phần tiền giữ lại có đủ theo chính sách không. Kho không được tự giao nửa đơn chỉ vì những món ấy đang nằm sẵn trên bàn.

Nếu thiếu hàng xảy ra sau khi một phần đã bàn giao, phạm vi còn được dừng phải loại số lượng đã giao. Không hủy ngược kiện đã giao bằng một thay đổi trạng thái; nếu khách muốn trả, đó là một hồ sơ trả hàng có điều kiện và bằng chứng riêng.

### 4.2. Các lựa chọn và điều kiện trước khi thông báo đã chốt

| Lựa chọn | Phải có trước khi chốt | Tác động tiền và quyền cần nêu |
|---|---|---|
| Giữ phần còn hàng, hủy phần thiếu | Xác nhận phạm vi và sự đồng ý theo chính sách của ca | Điều chỉnh D, lập N đúng giá thực trả và phí; sửa lệnh giao |
| Hủy toàn bộ trước bàn giao | Đủ điều kiện dừng tất cả số lượng và quyết định hợp lệ | D về 0, hoàn toàn bộ khoản đã thu thuộc đơn theo chính sách; nhả đúng quyền chưa dùng |
| Chờ bổ sung hàng | Nguồn bổ sung, thời hạn, điều kiện giữ phần khác và khách chấp nhận | Không báo chắc có hàng trước bằng chứng; tiền và quyền hủy trong thời gian chờ phải rõ |
| Đổi sản phẩm hoặc biến thể | Khách chấp nhận hàng thay, giá, chênh lệch, phí và thời hạn mới | Lưu thay đổi nghĩa vụ, không sửa ảnh chụp gốc mất dấu; thu thêm/hoàn chênh theo quyết định |
| Chuyển nguồn hoặc kho | Có nguồn thực hiện được phép và quyền hàng được xác nhận | Không giữ cùng một nhu cầu hai lần hoặc nhả nguồn cũ trước khi rõ kết quả chuyển |
| Chưa đủ dữ kiện | Người phụ trách, việc cần xác minh và mốc kiểm tra lại | Chặn đúng rủi ro; chưa báo hủy/hoàn/giao xong và không để vô hạn không trách nhiệm |

Trong các bài thực hành, chỉ lựa chọn đã có đủ dữ kiện mới được coi là chốt. Không “giải” đề thiếu hàng bằng cách tự giả định có nhà cung cấp khác hoặc tự đặt thay mà khách chưa đồng ý.

### 4.3. Khi khách không trả lời

Sự im lặng của khách không tự là đồng ý giao ít hơn, nhận hàng khác hoặc chuyển tiền phải hoàn sang số dư mua sắm. Cần một chính sách đã được xác định về số lần liên hệ, thời hạn chờ, ai được quyết định và kết quả mặc định. Nếu bộ đề chưa cho chính sách đó, đầu ra đúng là nêu điểm chưa được quyết và chặn hành động vượt phạm vi.

Không yêu cầu người học tự kết luận quyền pháp lý của các bên. Phương án vận hành phải phù hợp chính sách và cam kết được xác nhận; khi có tranh chấp về quyền, chuyển đúng người có trách nhiệm thay vì dùng tên trạng thái để coi như đã giải quyết.

## 5. Tách các chiều trạng thái để không đóng hồ sơ giả

Một đơn thiếu hàng có thể đồng thời “đã hủy dòng thiếu”, “phần còn lại chờ giao” và “hoàn đang xử lý”. Việc chỉ giữ một nhãn “hoàn tất” sẽ che mất ít nhất một công việc còn tồn tại.

| Chiều theo dõi | Trạng thái ví dụ | Chứng cứ làm thay đổi trạng thái |
|---|---|---|
| Khả năng thực hiện | Đang xác minh, đủ phần còn lại, không thể thực hiện phần thiếu | Kết luận kho theo dòng, lượng, nguồn và chất lượng |
| Quyết định của khách | Chờ lựa chọn, chấp nhận nhận một phần, chấp nhận đổi, hủy toàn bộ | Nội dung lựa chọn gắn đúng đơn và phiên phương án |
| Số lượng dòng | Chưa xử lý, chặn, hủy, đã bàn giao, đã trả | Quyết định dừng hoặc bằng chứng thực hiện đúng số lượng |
| Khoản thu | Chưa rõ, đã xác minh thu, có sai lệch cần đối chiếu | Bằng chứng tài chính đúng danh tính và phạm vi |
| Nghĩa vụ hoàn | Chưa phát sinh, đã chấp nhận, đang thực hiện, còn tồn đọng, đã giải quyết | Quyết định điều chỉnh và kết quả hoàn tương ứng |
| Giữ chỗ | Còn hợp lệ, bị lỗi nguồn, đang nhả, đã nhả, đã tiêu thụ | Kết quả quyền hàng, không chỉ lệnh được gửi |
| Hồ sơ hỗ trợ | Đang liên hệ, chờ bằng chứng, theo dõi hoàn, có thể đóng | Toàn bộ điều kiện kết thúc đã đạt hoặc có bàn giao trách nhiệm rõ |

“Đã hủy” không có nghĩa tiền đã về khách. “Đã hoàn” cũng không chứng minh kho đã dừng phần hàng ấy. Hướng xử lý cần chỉ ra quan hệ giữa hai việc mà không gộp chúng thành một bước nguyên khối tưởng tượng.

Một đơn không được coi hoàn tất mọi nghĩa vụ nếu N còn dương và chưa có quy trình chịu trách nhiệm tiếp tục. Có thể kết thúc phần giao của đơn trong khi mở hồ sơ hoàn riêng, nhưng phải ghi đúng: phần hàng đã xong, nghĩa vụ tiền vẫn còn và ai theo dõi.

## 6. Quy trình lập một hướng xử lý có thể thực hiện

### 6.1. Bước 1: cố định phạm vi sự cố

Ghi nhận phần thiếu, mốc phát hiện và các lệnh đang có. Phân biệt chưa tìm thấy với kết luận không thể thực hiện. Chặn cấp mới quyền giao cho phần nghi vấn; không cộng lại tồn theo số lượng đặt khi chưa biết quyền giữ đã được dùng, nhả hoặc lỗi.

### 6.2. Bước 2: xác minh sự thật tiền

Lập danh sách khoản thu thực, các lần thử còn chưa rõ và khoản hoàn đã có. Cùng khoản thu được thấy qua hai thông báo vẫn là một khoản. Hai khoản khác nhau cùng số tiền vẫn phải ghi đủ. Khách đóng trang hay gửi lại không phải tiêu chí gộp hoặc tách tiền.

Khi chưa ghép được một khoản với đơn, mở hồ sơ đối chiếu riêng; không chọn ngẫu nhiên một đơn có tổng giống nhau để làm thành “đã trả”. Chưa đủ liên kết thì chưa đủ căn cứ cấp quyền giao hoặc hoàn về một người nhận mới.

### 6.3. Bước 3: dựng bảng phương án theo dòng

Với mỗi phương án, tính ít nhất:

- Dòng và số lượng giữ lại, hủy hoặc thay.
- D mới, phần tiền được giữ lại và lý do phí.
- F đã hoàn, N còn phải hoàn, nguồn của từng nghĩa vụ.
- Quyền giữ chỗ còn hiệu lực và quyền nào cần kết thúc.
- Điều kiện giao phần còn lại hoặc thời hạn chờ đã được xác nhận.
- Nội dung cần khách chấp nhận và bằng chứng lưu lại.

Hai phương án khác nhau là các nhánh thay thế, không cộng vào một nhật ký tiền. Nếu hủy toàn đơn đã được chọn, không cộng thêm tiền hoàn của phương án giữ một phần như một quyền thứ hai.

### 6.4. Bước 4: chốt một quyết định hợp lệ

Dùng trạng thái hiện hành tại thời điểm chốt. Nếu kho vừa bàn giao một đơn vị, khách vừa đổi lựa chọn hoặc một khoản thu muộn vừa được xác minh, bảng tính trước đó có thể không còn đúng.

Đặc tả phải yêu cầu một kết luận nhất quán cho cùng phạm vi: không vừa hủy vừa bàn giao cùng đơn vị. Không cần chỉ định công nghệ khóa hoặc tên bảng, nhưng phải có kết quả kiểm thử chứng minh ai thắng trong hai lịch cạnh tranh và hành động tới sau bị giới hạn ra sao.

### 6.5. Bước 5: thực hiện và theo dõi kết quả từng tác động

Sau quyết định, có thể còn các công việc khác thời điểm: sửa lệnh giao, xác nhận kho đã dừng, nhả quyền còn hợp lệ và thực hiện hoàn. Mỗi việc có danh tính và trạng thái riêng. Lệnh bị mất phản hồi cần được tra cứu theo đúng hồ sơ, không phát lại toàn bộ như một quyết định mới.

Với phần còn giao, điều kiện tiền là phần khả dụng sau khi tách N, không phải toàn bộ C đang còn tại nhà bán. Điều kiện hàng là quyền hiện hành của đúng số lượng, không phải ảnh chụp đơn trước hủy.

### 6.6. Bước 6: đối chiếu trước khi đóng

Kiểm tra tổng tiền, số lượng và thông tin khách. Bằng chứng cuối phải trả lời: khách bị thu bao nhiêu, đã nhận lại bao nhiêu, còn chờ gì, phần nào đã giao và có quyền nào bị nhân đôi không. Nếu còn chờ hoàn, chuyển tiếp trách nhiệm rõ ràng thay vì báo “xử lý xong” chung chung.

### 6.7. Sơ đồ quyết định theo phần hàng và nghĩa vụ tiền

```mermaid
flowchart TD
    A["Nhận hồ sơ đơn đã thu và nghi thiếu hàng"] --> B["Chốt dòng, lượng, quyền hàng và chứng cứ kho"]
    B --> C{"Đủ căn cứ không thể giao phần đang xét?"}
    C -->|Chưa| D["Chặn đúng phần rủi ro; xác minh có người phụ trách"]
    D -->|Có kết luận| B
    C -->|Rồi| E["Đối chiếu giá chốt, khoản thu thật và hoàn hiện có"]
    E --> F["Lập các phương án tiền và hàng thay thế nhau"]
    F --> G{"Có lựa chọn hoặc quyết định hợp lệ cho đúng phiên?"}
    G -->|Chưa| H["Chờ theo chính sách; không tự đổi hàng hoặc giao ít"]
    H -->|Có quyết định| G
    G -->|Có| I["Kiểm lại hiện trạng và chốt đúng phạm vi một lần"]
    I --> J["Sửa quyền giao; kết thúc đúng quyền không còn dùng"]
    J --> K["Lập nghĩa vụ hoàn theo giá thực trả và từng nguồn"]
    K --> L{"Có lần hoàn còn chưa rõ hoặc đang thực hiện?"}
    L -->|Có| M["Tra cùng hồ sơ; không hoàn độc lập phần đã dành"]
    L -->|Không| N["Thực hiện phần hoàn còn được phép; theo dõi kết quả"]
    M --> O["Đối chiếu tiền, lượng và thông tin trước khi đóng"]
    N --> O
```

Sơ đồ không coi hủy, nhả hàng và hoàn tiền là một tác động tức thời. Tại I phải phân xử với bàn giao hoặc lựa chọn mới; ở J, kết thúc quyền trên sản phẩm hỏng không được biến thành tăng tồn tốt. O chỉ đóng phần đã đủ bằng chứng; giao phần giữ xong không xóa khoản hoàn còn chờ.

## 7. Ví dụ hoàn chỉnh: tiền hàng thiếu không bằng giá niêm yết

### 7.1. Đầu vào độc lập

Đơn mẫu `MAU-430` có một hộp bút 250.000 và một sổ 200.000. Giảm toàn đơn 45.000, phân bổ theo tỷ trọng tiền hàng: hộp bút giảm 25.000, sổ giảm 20.000. Phí giao 25.000. Tổng đã thu hợp lệ từ `COL-M1` là 430.000.

Trước bàn giao, kho kết luận sổ không còn đủ điều kiện bán; hộp bút còn được giữ hợp lệ. Chính sách mẫu: khách được chọn nhận hộp bút và hủy sổ hoặc hủy toàn bộ; giá phần giữ không xét lại ưu đãi. Phí giao giữ nguyên nếu nhận hộp bút và hoàn nếu hủy toàn bộ trước giao. Khách xác nhận phương án nhận hộp bút. Chính sách mẫu cho phép giao phần giữ khi đã dành đủ nghĩa vụ hoàn và kiểm tra quyền hàng hiện hành, không bắt buộc khoản hoàn phải hoàn tất trước bàn giao.

### 7.2. Hướng xử lý mẫu

| Bước | Kết quả phải quan sát | C | F | N | D |
|---|---|---:|---:|---:|---:|
| Ghi nhận đủ khoản thu | Một COL-M1, không suy từ số tin | 430.000 | 0 | 0 | 430.000 |
| Chốt hủy một sổ | Sổ mất quyền giao; hộp bút còn một; nghĩa vụ hoàn đúng giá sau giảm | 430.000 | 0 | 180.000 | 250.000 |
| Gửi hoàn R-M1 | Chỉ báo đang xử lý; không coi là tiền đã về khách | 430.000 | 0 | 180.000 | 250.000 |
| Kiểm tra và giao hộp bút | Được giữ 225.000 hàng + 25.000 phí, không giao sổ | 430.000 | 0 | 180.000 | 250.000 |
| R-M1 được xác nhận thành công | Kết thúc đúng nghĩa vụ, không tạo khoản hoàn mới | 430.000 | 180.000 | 0 | 250.000 |
| Tin COL-M1 và R-M1 đến lại | Giữ nguyên tiền, số lượng và quyết định | 430.000 | 180.000 | 0 | 250.000 |

Ba quyết định quan trọng của mẫu:

1. Hoàn 180.000 theo giá thực trả của sổ, không lấy 200.000 niêm yết. Giá hộp bút vẫn 225.000 theo cam kết của ca.
2. Tách nghĩa vụ 180.000 khỏi tiến độ R-M1. Nhà bán có thể còn giữ tiền thực tế nhưng không được dùng phần phải trả khách để chứng minh đủ tiền cho phần hàng khác.
3. Chỉ giao hộp bút khi quyền hàng hiện hành còn hợp lệ. Khoản thu 430.000 không cho phép giao sản phẩm sổ hỏng hoặc giao lại hộp bút sau một tin lặp.

Nhánh thay thế: nếu khách đã chọn hủy toàn bộ trước giao và kho dừng được cả hai phần, D = 0, N = 430.000 khi chưa hoàn gì. Không cộng thêm 180.000 vào 430.000. Phí giao 25.000 cũng được hoàn theo chính sách hủy toàn bộ của mẫu. Nhánh này không nối tiếp kết quả đã giao hộp bút trong bảng trên.

## 8. Bài thực hành

### Bài 1: một dòng thiếu, một khoản thu, hoàn chưa rõ

#### 1.1. Dữ kiện NEP-840

Đơn `NEP-840` đã được cửa hàng Nếp chấp nhận, trả trước bằng VND. Ảnh chụp giá:

| Dòng | Số lượng | Đơn giá | Trước giảm | Phân bổ giảm | Thực trả |
|---|---:|---:|---:|---:|---:|
| C07: cốc | 2 | 250.000 | 500.000 | 50.000 | 450.000 |
| K09: ấm | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| Phí giao | Không áp dụng | Không áp dụng | 30.000 | 0 | 30.000 |
| Tổng | 3 sản phẩm | Không áp dụng | 930.000 | 90.000 | **840.000** |

Một khoản `CAP-840A` đã được xác minh thu 840.000. Không có thu khác, không có phí nguồn hoặc hoàn trước đó. Hai cốc còn được giữ đủ chất lượng. Mã giữ ấm từng được ghi thành công nhưng kho phát hiện đơn vị đó hỏng, không có ấm đủ chất lượng khác; không được lấy ấm đang giữ cho khách khác.

Chính sách của bài:

- Khách được chọn nhận hai cốc và hủy ấm hoặc hủy toàn bộ trước bàn giao.
- Không tính lại ưu đãi của phần giữ. Phí giao vẫn 30.000 nếu nhận cốc; hoàn phí nếu hủy toàn bộ trước giao.
- Không có nguồn bổ sung đã được cam kết. Không đổi sang ấm khác hoặc chờ vô hạn khi chưa có lựa chọn được xác nhận.
- Được giao phần hợp lệ trong khi hoàn còn chờ nếu đã dành đủ N, phần tiền bảo đảm khớp D và quyền hàng còn đủ. Không được giao phần hủy.

#### 1.2. Diễn biến cần xử lý

1. Nhân viên nhận kết luận ấm hỏng khi chưa có sản phẩm nào bàn giao.
2. Khách xác nhận nhận hai cốc, hủy một ấm theo ảnh chụp giá nêu trên.
3. Hồ sơ hoàn `R-840` được gửi. Kênh thực hiện chưa cung cấp kết quả cuối; nhân viên chỉ nhận “đang xử lý”.
4. Một thông báo mới lại xác nhận `CAP-840A` thành công cùng số tiền. Khách bấm lại yêu cầu hủy ấm và hỏi vì sao chưa thấy tiền.
5. Kho xin bàn giao hai cốc từ lệnh đã sửa theo phương án mới.
6. Sau đó có bằng chứng R-840 hoàn thành; cùng kết quả này được gửi lại thêm một lần.

#### 1.3. Sản phẩm cần nộp

- Một phiếu quyết định nêu rõ nguyên nhân thiếu, phần chặn, phương án khách chọn và phương án không được tự làm.
- Nhật ký C, F, N, D tại sáu mốc, kèm nguồn và số tiền của nghĩa vụ hoàn.
- Bảng số lượng cốc và ấm: giữ hợp lệ, hủy, được xét giao và đã giao tại các mốc cần thiết.
- Bốn tiêu chí nghiệm thu cho hủy đúng một ấm, hoàn chưa rõ, gửi lại và giao phần còn lại.
- Hai nội dung thông báo ngắn: khi R-840 còn đang xử lý và khi đã có bằng chứng hoàn thành.

Không mở đáp án trước khi giải. Trả lời “hoàn tiền và giao phần còn lại” chưa đủ: phải chứng minh số tiền nào, giao số lượng nào và vì sao khoản hoàn R-840 còn chờ không biến toàn bộ đơn thành lỗi buộc phải dừng giao.

### Bài 2: hai khoản thu thật, thiếu hàng và hai nguồn hoàn

#### 2.1. Dữ kiện DUP-655 độc lập với bài 1

Đơn `DUP-655` có hai hộp trà, 200.000 mỗi hộp, và một bộ lọc 300.000. Giảm 70.000 phân bổ 40.000 cho hai hộp trà, 30.000 cho bộ lọc. Phí giao 25.000. Giá thực trả là trà 360.000, bộ lọc 270.000, tổng 655.000.

Do một ngoại lệ thanh toán, hai khoản khác nhau `COL-A` và `COL-B` đều được xác minh đã thu 655.000. Đây là **hai khoản thu thật**, không phải hai thông báo của cùng khoản. Không còn lần thanh toán nào chưa rõ, không có hoàn trước đó.

Chính sách nguồn tiền của ca chọn COL-A đáp ứng đơn; toàn bộ COL-B là tiền thừa phải trả lại. Trước giao, bộ lọc không còn hàng đủ chất lượng. Khách xác nhận nhận hai hộp trà và hủy bộ lọc. Phí vẫn 25.000; không thu hồi ưu đãi.

Nghĩa vụ hoàn tiền thừa dùng nguồn COL-B. Nghĩa vụ hoàn do hủy bộ lọc dùng nguồn COL-A. Hệ thống chỉ được tạo các lần thực hiện phù hợp với hạn mức từng nguồn; không gộp thành một khoản vượt tiền đã thu của một nguồn.

#### 2.2. Diễn biến và yêu cầu

Lập hai hồ sơ `R-EX-B` cho tiền thừa và `R-CAN-A` cho bộ lọc hủy. Cả hai ban đầu đang xử lý. Sau đó R-EX-B hoàn thành đủ; R-CAN-A vẫn chưa rõ. Thông báo COL-A, COL-B và R-EX-B đều tới lại. Cuối cùng R-CAN-A được xác nhận hoàn thành.

Nộp bảng có các mốc: sau hai khoản thu nhưng chưa hủy; sau hủy bộ lọc; sau lập hai hồ sơ; sau chỉ R-EX-B hoàn thành; sau các tin lặp; sau cả hai hoàn thành. Mỗi mốc có C, F, N, D, số lượng còn được giao và số còn phải trả theo từng nguồn.

Viết thêm ba tiêu chí nghiệm thu:

1. Không che khoản thu thật thứ hai và không tạo thêm đơn hoặc giữ chỗ.
2. Không dùng tiền đang phải trả khách để mở quyền giao thêm.
3. R-EX-B hoàn xong không làm mất nghĩa vụ R-CAN-A; thông báo lặp không hoàn thêm.

Nêu cách trả lời đề xuất của nhân viên: “Hoàn tiền thừa rồi là khách đã được giải quyết hết; không cần hoàn bộ lọc nữa”.

### Bài 3: tiền đến sau khi sản phẩm cuối thuộc người khác

#### 3.1. Dữ kiện LAST-420 độc lập

Đơn `LAST-420` có một loa giá 450.000, giảm 50.000, phí giao 20.000, tổng phải trả 420.000. Cửa hàng áp dụng chính sách chỉ tiếp tục đơn khi quyết định xác nhận đủ điều kiện được chốt trong hạn giữ hàng. Không có bảo đảm hồi tố theo thời điểm thu tại nguồn.

Lần thử `TRY-L` mất phản hồi. Khi hết hạn, chưa có đủ bằng chứng xác nhận thu, quyết định đóng đơn và nhả giữ chỗ đã có hiệu lực đúng chính sách. Đơn của người mua B sau đó giữ hợp lệ sản phẩm cuối. Sau đó nữa, cửa hàng có bằng chứng đủ thẩm quyền rằng `COL-L` đã thu đúng 420.000 cho LAST-420; thời điểm thu tại nguồn có thể sớm hơn quyết định đóng.

Không có nguồn loa khác. Chính sách của ca: không tự khôi phục đơn đóng; khoản đã thu phải được giải quyết hoàn toàn bộ do không thực hiện, gồm cả phí. Khách chưa chấp nhận đổi sản phẩm hoặc chuyển tiền sang lần mua khác.

#### 3.2. Yêu cầu

Lập hướng xử lý trả lời đủ:

- Cửa hàng có ghi nhận COL-L không, dù đơn đã đóng?
- Có được lấy lại sản phẩm của B hoặc mở lại giữ chỗ của đơn cũ không?
- C, F, N, D trước khi phát hiện thu, sau xác minh, khi hoàn chưa rõ và sau hoàn thành là bao nhiêu?
- Khách gửi lại cùng yêu cầu “tôi đã trả rồi, giao ngay” thì trả kết quả nào, không tạo tác động nào?
- Nếu khách muốn mua mới, cần một quyết định mới khác gì với việc tự phục hồi đơn cũ?

Viết ba tiêu chí nghiệm thu cho tiền đến muộn, bảo vệ quyền của B và hoàn được gửi lại. Không áp dụng thêm hoàn một phần từ bài 1 hoặc bài 2: LAST-420 là đơn độc lập chỉ có một sản phẩm.

### Bài 4: cùng thiếu một đơn vị nhưng trả trước khác thu hộ

#### 4.1. Ảnh chụp giá dùng cho hai biến thể thay thế

Đơn mẫu gồm dòng X: hai món, 300.000 mỗi món; dòng Y: một món, 200.000. Giảm 80.000 phân bổ X 60.000, Y 20.000. Phí giao 30.000. X thực trả 540.000, tức 270.000/món; Y thực trả 180.000; tổng 750.000.

Một món X thuộc phần thực hiện ở kho W2 không còn khả năng giao. Một món X và một món Y ở W1 còn được giữ hợp lệ, chưa bàn giao. Khách chấp nhận hủy đúng một X của W2 và nhận X1, Y1 của W1. Chính sách giữ giá sau giảm và phí 30.000; không tính thêm phí tách kho.

Hai biến thể **không nối tiếp nhau và không cộng chung tiền**:

- **A — Trả trước:** có đúng một khoản đã xác minh thu 750.000, không có thu hộ. Hoàn phần hủy từ nguồn này, chưa có kết quả cuối.
- **B — Thu hộ:** chưa có khoản khách trả nào. Đối tác đang giữ lệnh thu cũ 750.000. Phải có xác nhận lệnh hiện hành trước khi cho kiện W1 đi; không tự coi thay đổi trên website là đối tác đã nhận.

#### 4.2. Sản phẩm cần nộp

Với từng biến thể, lập bảng D mới, C, F, N, số tiền phải thu thêm từ khách và điều kiện bàn giao X1, Y1. Viết rõ tại sao A có N dương còn B ban đầu không có quyền hoàn bằng tiền dù cùng hủy một món X.

Trong B, xét thêm một sự cố **nối tiếp riêng biến thể B**: đối tác giao X1, Y1 nhưng thu nhầm 750.000 theo lệnh cũ; chứng cứ khách trả đủ 750.000 được chấp nhận, tiền chưa chuyển về nhà bán. Tính khoản cần trả lại, nêu trách nhiệm đối chiếu và điều không được yêu cầu khách làm. Chưa có khoản hoàn nào hoàn thành trong sự cố này.

Bổ sung bốn tiêu chí nghiệm thu: hủy đúng một đơn vị, chặn lệnh thu cũ, xác nhận thu hộ và không cộng hai lần khi đối tác chuyển tiền. Không sửa lịch sử đã thu để giả vờ đối tác chỉ thu 480.000.

## 9. Mẫu phiếu quyết định và bộ tiêu chí kiểm tra chung

### 9.1. Phiếu hướng xử lý tối thiểu

Một phiếu hoàn chỉnh nên cho người khác tiếp tục làm mà không phải đoán lại:

| Nhóm thông tin | Nội dung cần điền theo từng bài |
|---|---|
| Phạm vi | Đơn, dòng, số lượng, nguồn/kho, mốc phát hiện và phần đã bàn giao |
| Bằng chứng thiếu | Người/nguồn kết luận, lý do không thể dùng quyền giữ cũ, việc còn phải xác minh |
| Sự thật tiền | Khoản thu thật, lần thử chưa rõ, khoản hoàn và nguồn tương ứng |
| Phương án | Các lựa chọn hợp lệ, số tiền và số lượng của mỗi nhánh |
| Quyết định chốt | Lựa chọn của khách, phiên nội dung, thời điểm và người có thẩm quyền |
| Tác động | Chặn/sửa giao, dừng/hủy, nhả quyền, lập nghĩa vụ hoàn, lệnh thực hiện và trạng thái |
| Kết quả mong đợi | C, F, N, D; số lượng được giữ/giao; số phải thu còn lại nếu có |
| Theo dõi | Chủ sở hữu việc chưa xong, bằng chứng kết thúc và nội dung khách được thấy |

Không đưa thông tin thẻ nhạy cảm hoặc bí mật xác thực vào phiếu. Mã tham chiếu nghiệp vụ đủ để truy lại bằng chứng trong hệ thống có quyền truy cập phù hợp.

### 9.2. Mười sáu tiêu chí nghiệm thu tham khảo

| Mã | Cho trước — Khi | Kết quả cần kiểm chứng |
|---|---|---|
| AC-01 | Đã thu đủ; một dòng chỉ mới bị nghi thiếu | Chặn đúng phạm vi rủi ro, mở xác minh; chưa tự báo đã hủy hoặc đã hoàn |
| AC-02 | Kết luận thiếu đúng một đơn vị của dòng có hai đơn vị | Phương án chỉ thay đổi đơn vị thiếu; không tự hủy cả dòng hoặc cả đơn |
| AC-03 | Đơn vị đã được phân bổ giảm; khách chấp nhận hủy | Điều chỉnh theo tiền thực trả và phí đúng chính sách, không dùng giá hiện tại |
| AC-04 | Khách chọn giữ phần còn lại | Lưu đúng lựa chọn; D và lệnh giao khớp phần giữ; không giao phần đã hủy |
| AC-05 | Khách chọn hủy toàn bộ trước giao | D về 0, tính quyền hoàn toàn bộ theo phạm vi; không cộng thêm quyền hoàn của nhánh một phần |
| AC-06 | Chưa có khách chấp nhận đổi hàng | Không tự thay SKU, tăng tiền, chuyển khoản hoàn sang số dư hoặc hứa ngày giao mới |
| AC-07 | Khoản hoàn đã gửi nhưng chưa có kết quả cuối | N vẫn còn, F chưa tăng; thông tin khách là đang xử lý, không báo đã nhận tiền |
| AC-08 | Cùng yêu cầu hủy hoặc hoàn được gửi lại | Cùng hồ sơ và kết quả; không thêm số lượng hủy, nghĩa vụ hoàn hoặc lần thực hiện độc lập |
| AC-09 | Nguồn xác nhận một khoản hoàn hoàn tất, rồi tin tới lặp | F chỉ tăng một lần, N giảm tương ứng; không hoàn thêm hoặc phục hồi hàng |
| AC-10 | Tin thu cũ tới lại sau quyết định thiếu hàng | Không khôi phục ảnh chụp đơn cũ, không mở giao phần hủy và không xóa N/F |
| AC-11 | Hai khoản thu thật khác nhau cùng đơn | Ghi đủ hai khoản, xử lý tiền thừa đúng nguồn; chỉ một nhu cầu hàng theo đơn |
| AC-12 | Quyết định hủy cạnh tranh bàn giao cùng đơn vị | Chỉ một kết luận có hiệu lực cho đơn vị; lịch đến sau không vừa nhả vừa giao |
| AC-13 | Đơn đã đóng; tiền được biết muộn và sản phẩm cuối thuộc B | Ghi tiền và nghĩa vụ xử lý, không lấy quyền của B hoặc tự phục hồi đơn |
| AC-14 | Thu hộ còn lệnh cũ sau hủy một phần | Chặn bàn giao theo điều kiện ca đến khi đối tác xác nhận số thu hiện hành |
| AC-15 | Đã có chứng cứ khách trả thu hộ nhưng đối tác chưa chuyển tiền | Không đòi khách trả lần hai; theo dõi nghĩa vụ của đối tác riêng |
| AC-16 | Giao phần còn lại xong nhưng N còn dương | Phần tiền chưa được đóng giả; có trách nhiệm theo dõi và thông tin khách đúng thực tế |

Các tiêu chí cần được cụ thể hóa bằng mã và số tiền trong từng bài. Một câu “hệ thống xử lý đúng thiếu hàng” không cho người kiểm thử biết quan sát điều gì hoặc phát hiện sai ở đâu.

## 10. Lỗi thường gặp và cách sửa

1. **Đổi đơn sang thất bại rồi bỏ khoản thu.** Lịch sử mua có thể đóng nhưng tiền đã thu vẫn thật. Cách sửa là giữ khoản thu, liên kết quyết định không thực hiện và nghĩa vụ trả lại; không dùng đổi nhãn để làm C biến mất.
2. **Có tiền là được lấy hàng bất kỳ ở kho.** Hàng có thể hỏng hoặc thuộc quyền của khách khác. Phải xác minh nguồn đủ chất lượng và quyền được dùng, không chỉ nhìn tồn vật lý.
3. **Hủy cả dòng khi chỉ thiếu một đơn vị.** Khách mất phần hàng còn được giữ, tiền hoàn cũng sai. Dùng phạm vi số lượng và loại phần đã giao khỏi phần còn được dừng.
4. **Hoàn giá niêm yết của món thiếu.** Khách được trả cả phần đã được giảm và tổng giữ lại không khớp. Dùng phân bổ gốc đến đơn vị; chỉ xét lại ưu đãi khi chính sách của ca thật sự quy định.
5. **Chỉ hoàn tiền hàng nhưng không đọc chính sách phí.** Hủy toàn bộ trước giao có thể phải bỏ cả phí trong bộ đề, trong khi giữ một phần có thể vẫn thu. Tính phí như một quyết định riêng có căn cứ.
6. **Coi khách im lặng là nhận một phần hoặc đồng ý đổi.** Phương án vận hành thành một cam kết mới chưa có chấp nhận. Cần chính sách mặc định rõ; nếu thiếu thì nêu điểm chờ và không hành động vượt phạm vi.
7. **Nút hoàn được bấm là báo khách đã nhận tiền.** N bị xóa trước kết quả và hồ sơ không ai theo dõi. Giữ N đến kết luận thành công; phân biệt yêu cầu, đang chờ, lỗi và hoàn tất.
8. **Hoàn chưa rõ thì tạo một khoản mới độc lập.** Có thể trả khách hai lần cho một quyền. Tra cứu cùng hồ sơ và chỉ thử lại dưới cùng nghĩa vụ khi có căn cứ an toàn.
9. **Gộp hoàn tiền thừa với hoàn do thiếu hàng thành một khoản vượt nguồn.** Tổng có thể đúng nhưng không thực hiện được hoặc mất một quyền. Giữ nguyên nhân, nguồn, hạn mức và tiến độ riêng.
10. **Tin thanh toán lặp mở lại đơn trước hủy.** C có thể không tăng nhưng quyền giao lại tăng. Nghiệm thu cả tiền, số lượng, quyền tồn và lệnh kho, không chỉ chống cộng trùng tiền.
11. **Nhả giữ chỗ bằng số lượng đặt.** Một phần đã nhả hoặc đã tiêu thụ có thể bị cộng thêm vào tồn ảo. Chỉ kết thúc đúng quyền còn hiệu lực; giữ chỗ sai nguồn cần hồ sơ sai lệch, không tạo ra hàng tốt bằng phép cộng.
12. **Đòi khách thu hộ trả lại vì nhà bán chưa nhận tiền đối tác.** Lẫn chứng cứ khách trả với công nợ đối tác. Xác minh thu hộ rồi theo dõi chuyển tiền và phí ở hồ sơ đối soát riêng.
13. **Tiền đến muộn được tự kéo lại sản phẩm cuối.** Người mua B mất quyền hợp lệ, một sản phẩm bị hứa hai lần. Chính sách tại hạn và quyết định đã có phải được tôn trọng; xử lý tiền muộn không đồng nghĩa phục hồi nguồn.
14. **Đóng toàn bộ sự cố khi giao phần còn lại xong.** Khách có thể vẫn chờ hoàn. Chỉ đóng những nghĩa vụ đã đạt điều kiện kết thúc; phần chưa xong phải có người chịu trách nhiệm và dấu vết tiếp tục.

## 11. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án Bài 1: hủy ấm và theo dõi hoàn</summary>

### 11.1. Bài 1 — NEP-840

Cốc thực trả 225.000 mỗi chiếc. Ấm thực trả 360.000. Phần khách chọn giữ là hai cốc 450.000 và phí 30.000, tổng D = 480.000. Quyền nhận lại do hủy ấm là 360.000 từ CAP-840A; không phải 400.000 và cũng không phải toàn bộ 840.000.

| Mốc | C | F | N | D | Phạm vi hàng và việc còn lại |
|---|---:|---:|---:|---:|---|
| 1. Biết thiếu, chưa chốt lựa chọn | 840.000 | 0 | 0 | 840.000 | D hiện là nghĩa vụ gốc, chưa chứng minh đủ khả năng thực hiện; chặn ấm, xác minh và xin lựa chọn |
| 2. Khách xác nhận hủy ấm | 840.000 | 0 | 360.000 | 480.000 | Ấm hủy 1, được giao 0; cốc còn 2 hợp lệ; sửa lệnh theo đúng phần giữ |
| 3. R-840 đang xử lý | 840.000 | 0 | 360.000 | 480.000 | Chưa báo đã hoàn; giữ quyền 360.000 cho cùng hồ sơ |
| 4. Tin thu và yêu cầu hủy tới lại | 840.000 | 0 | 360.000 | 480.000 | Không thêm thu, hủy hoặc hoàn; ấm không được trở lại quyền giao |
| 5. Bàn giao hai cốc hợp lệ | 840.000 | 0 | 360.000 | 480.000 | Cốc đã giao 2, quyền giữ được tiêu thụ một lần; không phải nhả tiếp như hủy |
| 6. R-840 hoàn tất rồi tin tới lại | 840.000 | 360.000 | 0 | 480.000 | Hoàn đủ 360.000 một lần; không còn nghĩa vụ này, không giao lại cốc |

Ở mốc 1, dữ kiện thiếu cho biết cần giải quyết nhưng chưa tự chấp thuận hủy một phần hay toàn bộ. D trong bảng còn là nghĩa vụ trước điều chỉnh; không dùng đẳng thức khớp để kết luận có thể giao đủ. Tại mốc 2 trở đi, D phản ánh phương án đã được chấp nhận và phải đi cùng kết quả cập nhật quyền hàng.

Bảng lượng tại mốc 2–4: C07 giữ hợp lệ 2, hủy 0, chưa giao 2; K09 giữ hợp lệ 0, hủy 1, được giao 0. Sau mốc 5: C07 đã giao 2, giữ chưa tiêu thụ 0, hủy 0; K09 vẫn hủy 1, đã giao 0. Tin lặp ở mốc 6 không thay các lượng này.

Giữ chỗ ấm từng dựa trên một vật phẩm hỏng là sai lệch chất lượng/nguồn. Cần kết thúc hoặc điều chỉnh đúng quyền ấy theo hồ sơ kho; không “nhả 1 ấm” thành một đơn vị ấm tốt để bán lại. Hai cốc thì quyền còn hợp lệ nên tiêu thụ khi giao, không vừa giao vừa giải phóng để người khác mua cùng số lượng.

Bốn tiêu chí mẫu: (1) khi chấp nhận hủy K09 thì N = 360.000, K09 giao 0, C07 còn 2; (2) khi R-840 chưa có kết luận cuối thì F = 0 và không mở hoàn độc lập; (3) khi CAP-840A hoặc yêu cầu hủy cũ tới lại thì các tổng và lượng không tăng; (4) khi kho xin giao C07 hai chiếc thì chỉ được giao hai cốc sau kiểm tra quyền hiện hành và tiền bảo đảm `840.000 - 360.000 = 480.000`.

Nội dung cho khách khi còn chờ có thể là: “Đã chốt hủy 1 ấm, giữ 2 cốc theo lựa chọn của bạn. Khoản hoàn 360.000 đồng đang được xử lý; hai cốc tiếp tục được giao theo phương án đã xác nhận.” Không hứa thời điểm tiền về nếu bộ đề chưa có cam kết thời hạn.

Khi có bằng chứng cuối: “Khoản hoàn 360.000 đồng cho ấm đã được xác nhận hoàn thành. Phần giữ lại của đơn gồm 2 cốc và phí giao, tổng 480.000 đồng.” Trạng thái giao thực tế vẫn phải lấy từ bằng chứng giao, không suy đã giao chỉ từ kết quả hoàn.

</details>

<details>
<summary>Mở đáp án Bài 2: hai nguồn, hai nguyên nhân hoàn</summary>

### 11.2. Bài 2 — DUP-655

Hai hộp trà thực trả 360.000, tức 180.000/hộp. Bộ lọc 270.000. Khi hủy bộ lọc và vẫn giữ phí 25.000, D còn 385.000. Cả hai khoản thật cho C = 1.310.000. Tổng phải trả khách sau hủy là 655.000 tiền thừa từ B và 270.000 tiền bộ lọc từ A, cộng 925.000.

| Mốc | C | F | N | D | Còn phải trả theo nguồn |
|---|---:|---:|---:|---:|---|
| Sau hai khoản thu, chưa hủy | 1.310.000 | 0 | 655.000 | 655.000 | B: 655.000 tiền thừa |
| Sau chấp nhận hủy bộ lọc | 1.310.000 | 0 | 925.000 | 385.000 | B: 655.000; A: 270.000 |
| Hai hồ sơ đang xử lý | 1.310.000 | 0 | 925.000 | 385.000 | Giữ nguyên, chưa ghi hoàn thành |
| Chỉ R-EX-B hoàn thành | 1.310.000 | 655.000 | 270.000 | 385.000 | B: 0; A: 270.000 còn chờ |
| Các thông báo tới lại | 1.310.000 | 655.000 | 270.000 | 385.000 | Không thêm tiền hoặc nghĩa vụ |
| R-CAN-A cũng hoàn thành | 1.310.000 | 925.000 | 0 | 385.000 | Không còn hai nghĩa vụ này |

Sau hủy, chỉ hai hộp trà được xét giao theo quyền còn hợp lệ. Có hai khoản thu không tạo bốn hộp trà và hai bộ lọc. Tiền bảo đảm phần giữ là `1.310.000 - F - N = 385.000` tại các mốc đã điều chỉnh, đủ D theo giả định ca; tiền hoàn B đang chờ không được dùng làm căn cứ cấp hàng thêm.

Từng nguồn khớp riêng: A thu 655.000, hoàn 270.000, giữ lại 385.000; B thu 655.000, hoàn 655.000, giữ lại 0. Không có lệnh hoàn 925.000 vào một nguồn 655.000. Chưa dùng hết hạn mức của A không phải quyền tự hoàn thêm; khoản hoàn cần căn cứ nghĩa vụ, không chỉ hạn mức kỹ thuật.

Ba tiêu chí mẫu: (1) xác minh A và B khác khoản thì C tăng đủ hai khoản nhưng nhu cầu tồn vẫn một đơn; (2) khi một hoàn chờ, tiền thuộc N không làm tăng số được xét giao và không báo đã hoàn; (3) sau R-EX-B thành công, N vẫn 270.000 của R-CAN-A, tin B tới lại không giảm tiếp N hoặc tạo F lớn hơn tổng nghĩa vụ.

Đề xuất của nhân viên sai vì hai khoản có nguyên nhân khác nhau. Trả 655.000 chỉ loại phần thu thừa B; khách vẫn đã trả A cho một bộ lọc không nhận. Quyền nhận 270.000 từ A không bị xóa bởi việc B được trả lại.

</details>

<details>
<summary>Mở đáp án Bài 3: tiền muộn và quyền sản phẩm cuối</summary>

### 11.3. Bài 3 — LAST-420

Trước khi đủ bằng chứng thu, C đã ghi nhận của cửa hàng bằng 0, F = N = D = 0 sau quyết định đóng có hiệu lực. Lần TRY-L vẫn cần được theo dõi; C = 0 ở góc nhìn hồ sơ lúc đó không khẳng định tại nguồn chắc chắn chưa thu.

Sau khi xác minh COL-L: C = 420.000, F = 0, N = 420.000, D = 0. Một khoản thật mới được bổ sung vào hồ sơ tiền; quyết định đóng đơn không bị đảo. Khi hoàn đang chờ, các số vẫn như vậy. Khi hoàn thành: C = 420.000, F = 420.000, N = 0, D = 0.

Không lấy lại sản phẩm của B. Trong dữ kiện này, quyết định tại hạn đã có hiệu lực đúng chính sách và B đang có quyền hợp lệ. Thời điểm thu sớm hơn ở nguồn giúp giải thích dòng tiền, không tự tạo quyền nhận đơn hồi tố mà cửa hàng chưa cam kết.

Khách yêu cầu lại được cung cấp tình trạng đúng hồ sơ: đơn cũ đã đóng, khoản thu đã ghi nhận và đang được hoàn nếu hồ sơ hoàn đã thực sự mở. Không tạo thêm đơn, giữ chỗ, khoản thu hoặc nghĩa vụ hoàn. Nếu khách muốn mua mới, cần ý định mua và điều kiện mới; sản phẩm cuối hiện không có nguồn khả dụng nên không thể xác nhận có hàng chỉ vì đơn cũ đã trả tiền.

Ba tiêu chí: (1) COL-L được xác minh sau đóng vẫn tăng C một lần và tạo đúng N = 420.000; (2) không có tác động thu hồi quyền của B hoặc phục hồi lượng giao của A; (3) yêu cầu hoàn gửi lại trong khi chưa rõ vẫn cùng nghĩa vụ 420.000, chỉ tăng F khi có một kết quả hoàn thành hợp lệ.

</details>

<details>
<summary>Mở đáp án Bài 4: trả trước khác thu hộ</summary>

### 11.4. Bài 4 — trả trước và thu hộ

Sau hủy X1, giá trị phần giữ là X1 270.000 + Y1 180.000 + phí 30.000 = 480.000.

| Biến thể tại lúc chốt hủy, chưa giao và chưa hoàn thành | C | F | N | D | Cách tiếp tục |
|---|---:|---:|---:|---:|---|
| A: đã trả trước đủ | 750.000 | 0 | 270.000 | 480.000 | Không thu thêm; hoàn 270.000 từ nguồn gốc, kiểm quyền hiện hành của X1/Y1 để giao |
| B: thu hộ, khách chưa trả | 0 | 0 | 0 | 480.000 | Chưa có tiền thật để hoàn; sửa số phải thu về 480.000, chờ đối tác xác nhận lệnh hiện hành |

Đẳng thức của ca đã thu đủ không áp nguyên xi cho B lúc khách chưa trả: D = 480.000 là nghĩa vụ của phần giữ, còn C = 0 là chưa có khoản thu. Không đặt N = 270.000 chỉ vì có hủy, vì chưa có khoản khách đã trả phải trả lại. Với B, việc giao theo chính sách COD không đòi C = D trước giao, nhưng đòi đúng lệnh thu và quyền hàng.

Nếu đối tác sau đó thu nhầm 750.000 và có chứng cứ hợp lệ, sự cố nối tiếp B cho C = 750.000, F = 0, N = 270.000, D = 480.000. Lịch sử khách đã trả 750.000 phải được giữ. Khoản chưa chuyển về nhà bán là việc đối soát với đối tác, không là lý do đòi khách trả tiếp hoặc phủ nhận tiền thừa 270.000.

Bốn tiêu chí mẫu: (1) hủy đúng X1 ở W2 không hủy X1/Y1 của W1; (2) khi đối tác chưa xác nhận sửa từ 750.000 xuống 480.000 thì chưa bàn giao theo điều kiện đề; (3) khi có chứng cứ thu nhầm đủ 750.000 thì ghi sự thật và N = 270.000, không sửa C thành 480.000; (4) khi đối tác chuyển tiền về sau đó thì liên kết cùng khoản khách đã trả, không cộng C thêm 750.000 như khách trả lần hai.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao tồn khả dụng bằng 0 chưa chứng minh chính đơn đang xét không thể nhận hàng?
2. Khi nào D còn bằng nghĩa vụ gốc dù đã biết một món bị thiếu, và vì sao đẳng thức tiền khớp vẫn chưa cho phép giao đủ?
3. Vì sao kết thúc giữ chỗ trên một sản phẩm hỏng không đồng nghĩa tăng tồn đủ điều kiện bán?
4. Có hai khoản thu thật cùng giá trị đơn thì phần tiền được giữ và nhu cầu hàng thay đổi khác nhau thế nào?
5. Vì sao kho giao xong phần hợp lệ không đủ để đóng toàn bộ hồ sơ thiếu hàng?
6. Cùng hủy một món, vì sao đơn trả trước có thể cần hoàn còn đơn thu hộ chưa nhận tiền chỉ cần giảm số phải thu?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Hàng có thể đã được giữ hợp lệ cho chính đơn, nên không còn bán cho người khác nhưng vẫn có thể thực hiện đơn ấy. Phải kiểm danh tính quyền giữ, nguồn và chất lượng; không dùng số khả dụng chung thay kết luận theo đơn.
2. Khi chưa có quyết định điều chỉnh hợp lệ, D còn mô tả nghĩa vụ đã chấp nhận trước sự cố. Đủ tiền không giải quyết thiếu nguồn hoặc thay cho lựa chọn của khách; cần chặn phần thiếu và chốt phương án trước khi sửa lượng được giao.
3. Kết thúc quyền chỉ xử lý ràng buộc của đơn với vật phẩm. Khả năng bán còn phụ thuộc chất lượng và số lượng thật; cộng ngay một sản phẩm tốt sẽ tạo nguồn ảo và đẩy sự cố sang người mua tiếp theo.
4. Phải ghi đủ tổng tiền thật và lập nghĩa vụ trả phần vượt theo chính sách nguồn, nhưng vẫn chỉ một nhu cầu hàng của đơn đã chấp nhận. Khoản thu thứ hai không tạo lựa chọn mua thêm hoặc quyền lấy hàng của khách khác.
5. Phần giao và phần tiền có điều kiện kết thúc riêng. Nếu N còn dương hoặc hoàn chưa rõ, hồ sơ phải giữ công việc và người theo dõi; báo hoàn tất chung sẽ che khoản khách vẫn đang chờ.
6. Trả trước đã có khoản tiền thật gắn với phần không thực hiện nên cần xác định quyền nhận lại. Thu hộ chưa thu chỉ giảm nghĩa vụ và sửa lệnh thu cho đối tác; hoàn tiền chưa từng nhận sẽ tạo một quyền không tồn tại. Nếu đối tác đã thu nhầm, phải ghi khoản thật và xử lý phần thừa riêng.

</details>

## 13. Checklist nghiệm thu

- [ ] Xác định đúng dòng, lượng, nguồn, chất lượng và phần đã bàn giao trước khi kết luận thiếu hàng.
- [ ] Phân biệt thiếu khả dụng cho người mua mới với mất quyền hàng của chính đơn; không lấy nguồn của khách khác.
- [ ] Dùng ảnh chụp giá và phân bổ đến đơn vị; phí được giữ hay hoàn đều có chính sách của đúng nhánh.
- [ ] Lưu lựa chọn của khách hoặc quyết định hợp lệ theo đúng phiên; không tự đổi hàng, giao ít hoặc chuyển tiền sang số dư.
- [ ] Đối chiếu C, F, N, D theo phạm vi; với ca chưa thu, không ép đẳng thức của ca đã thu đủ hoặc tạo hoàn giả.
- [ ] Tách hai khoản thu thật khỏi tin lặp; cùng đơn không che mất tiền thừa và không nhân nhu cầu hàng.
- [ ] Mỗi nghĩa vụ hoàn có nguyên nhân, nguồn, phần đã xong và lần đang chờ; không gộp vượt hạn mức từng nguồn.
- [ ] Hoàn chưa rõ được tra theo hồ sơ cũ; chỉ kết quả cuối hợp lệ mới tăng F, giảm N và đổi nội dung báo khách.
- [ ] Chốt hai lịch hủy–bàn giao cạnh tranh để không vừa giao vừa nhả cùng quyền; tin lặp không tạo thêm hiệu lực.
- [ ] Sửa và xác nhận lệnh thu hộ hiện hành trước bàn giao theo điều kiện ca; tách khách đã trả với đối tác chuyển tiền.
- [ ] Tiền đến sau đóng đơn vẫn được ghi và giải quyết, nhưng không tự phục hồi hàng hoặc giành sản phẩm cuối.
- [ ] Chỉ đóng phần đã đạt điều kiện; việc hoàn hoặc xác minh còn mở có người phụ trách và thông tin khách đúng bằng chứng.

## 14. Tự đánh giá chất lượng một bản bàn giao

Một bản làm tốt không chỉ ra con số hoàn. Nó cho thấy con số ấy thuộc dòng nào, nguồn thu nào, quyết định nào và còn công việc gì. Người kiểm thử có thể dùng dữ kiện để tự tính lại; kho biết chính xác lượng được tiếp tục; hỗ trợ không cần đoán lúc nào được báo khách đã nhận tiền.

Nếu phương án dùng câu “hệ thống tự xử lý”, hãy thay bằng kết quả quan sát: khoản nào chỉ ghi một lần, số lượng nào bị chặn, N còn bao nhiêu khi hoàn chưa rõ, ai kiểm tra bằng chứng tiếp theo. Nếu dùng câu “khách đồng ý”, hãy chỉ ra khách đồng ý điều gì, trên phiên phương án nào và điều đó có bao gồm phí hoặc hàng thay không.

Không cần biến bài thành thiết kế kỹ thuật. Các nhóm thực hiện có thể chọn cách lưu và phối hợp khác nhau, nhưng phải chứng minh cùng các bất biến: không bỏ tiền thật, không hứa cùng hàng hai lần, không trả hai lần một quyền và không để người mua gánh công nợ đối tác.

## 15. Kết luận nghiệp vụ

Đơn đã thu tiền nhưng không còn hàng là sự lệch nhau giữa sự thật tiền và khả năng thực hiện, không phải một lỗi có thể xóa bằng nhãn “thất bại”. Hướng xử lý phải kết thúc đúng phần hàng, giữ đúng phần nghĩa vụ và giải quyết đầy đủ tiền khách đã trả.

Giữ ba lớp độc lập nhưng đối chiếu được: **quyết định theo từng dòng và số lượng; lịch sử khoản thu cùng nguồn hoàn; bằng chứng thực hiện và thông tin khách**. Chỉ khi cả ba cùng khớp mới có thể nói phương án đã bảo vệ được quyền lợi của khách và có thể bàn giao để thực hiện.

## 16. Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm chứng ranh giới nghiệp vụ và khả năng của nền tảng, không thay thế chính sách giả định của từng đề. Phí, điều kiện giao một phần và lựa chọn khách vẫn phải được xác nhận riêng.

1. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hủy khoản chưa thu, hoàn toàn phần/một phần, nguồn hoàn và trạng thái đang chờ hoặc thất bại; dùng kiểm tra hạn mức từng nguồn và tiến độ trả lại tiền.
2. [Stripe Documentation — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra bằng chứng bất đồng bộ, xác minh nguồn và xử lý thông báo lặp; dùng để đặt yêu cầu tiền không bị đếm theo số tin nhận.
3. [Shopify Help Center — Canceling orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/canceling-orders): Tra các công việc hủy, hoàn và xử lý tồn cùng ràng buộc khi đã thực hiện hoặc qua bên thứ ba; dùng đối chiếu vì sao không thể chỉ đổi một nhãn rồi coi mọi việc kết thúc.
