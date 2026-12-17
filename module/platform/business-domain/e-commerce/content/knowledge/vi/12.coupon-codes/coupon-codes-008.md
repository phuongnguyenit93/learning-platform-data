# Thiết kế phản hồi khi mã sai, không thuộc khách hoặc đã hết lượt

> **Trọng tâm bài học:** Thiết kế phản hồi mã ưu đãi từ quyết định quyền dùng, phạm vi công bố và bản tính của đúng giỏ hoặc đơn, thay vì chỉ chọn một câu báo lỗi. **Nguyên tắc cốt lõi:** Không hứa quyền chưa cam kết, không tiết lộ mã riêng của người khác và không thay số tiền khách đã xác nhận khi xử lý hết lượt, gửi lại hoặc trả một phần.

## Mục tiêu học tập

- Phân biệt mã sai định dạng, không xác minh được quyền, không thuộc khách, hết lượt và chưa có kết quả đáng tin cậy.
- Thiết kế ma trận kết luận, thông điệp và hành động theo chủ thể đã xác minh, không làm lộ mã cá nhân hoặc đơn của người khác.
- Tính lại tiền từng dòng và tổng xác nhận khi mất mã trước mua; tính hoàn một phần theo phân bổ đã cam kết sau mua.
- Kiểm chứng phản hồi khi hai yêu cầu tranh lượt hoặc tồn cuối, ý định đặt được gửi lại và phản hồi cũ đến sau khi đổi giỏ hoặc tài khoản.
- Xây dựng tiêu chí nghiệm thu quan sát được cho thông điệp, quyền giữ, số tiền và bằng chứng hoàn, bao gồm khả năng tiếp cận thông báo.

## 1. Phản hồi mã là lời giải thích về một quyền mua cụ thể

Khách nhập một mã và thấy “Không áp dụng được” có thể đang gặp các tình huống rất khác nhau: gõ sai ký tự, chưa đăng nhập đúng tài khoản, không sở hữu quyền dùng, mã chỉ còn trên một đơn đang chờ trả tiền, hoặc chiến dịch thật sự không còn lượt. Nếu tất cả được trả về như một lỗi nhập liệu, khách sẽ thử lại việc không thể giải quyết vấn đề. Nếu thông báo quá chi tiết, cửa hàng có thể làm lộ mã cá nhân, người được cấp hoặc lịch sử mua của người khác.

Bài học này tập trung vào phản hồi nghiệp vụ ở giỏ và điểm nhận đơn. Mục tiêu không phải tìm câu chữ “dễ chịu” cho mọi lỗi, mà là bảo đảm cùng một quyết định được giải thích đúng cho khách, chăm sóc khách hàng và bộ kiểm thử, trong phạm vi mỗi bên được phép thấy.

Một phản hồi đạt yêu cầu phải trả lời được năm câu hỏi:

1. Mã đã được tiếp nhận hay đã thật sự được áp dụng vào bản tính nào?
2. Kết luận là không hợp lệ, không có quyền, hết tài nguyên hay chưa xác định?
3. Những thông tin nào có thể công bố cho chủ thể đang thao tác?
4. Khách có thể sửa điều gì, và hành động đó có bảo đảm được giảm hay chỉ tạo một lần đánh giá mới?
5. Giá từng dòng, tổng giỏ và quyền giữ đang tồn tại bị ảnh hưởng ra sao?

Các mã, khách, chính sách và số tiền trong bài đều là dữ liệu giả định để thiết kế và nghiệm thu. Không suy các quy tắc này thành mặc định của một nền tảng bán hàng cụ thể.

### 1.1. Bốn điều không được đánh đồng

| Điều quan sát được | Không được tự suy ra |
|---|---|
| Chuỗi mã có đúng định dạng | Mã có tồn tại hoặc khách có quyền dùng |
| Giỏ xem trước có giảm tiền | Lượt mã, ngân sách và tồn đã được giữ |
| Một lần đặt bị mất phản hồi | Đơn chưa được nhận hoặc lượt mã chưa bị dùng |
| Hủy hay trả một phần đơn | Khách tự động được cấp lại nguyên lượt mã |

Cửa hàng cần một hợp đồng nhất quán giữa **kết luận quyền**, **thông điệp**, **hành động** và **tác động tiền**. Chỉ thay câu chữ mà để tổng giỏ tiếp tục mang khoản giảm đã mất quyền vẫn là phản hồi sai.

## 2. Mô hình hóa kết quả trước khi chọn câu thông báo

### 2.1. Tách các lớp đánh giá

Luồng đánh giá tối thiểu có thể gồm các lớp sau. Đây là thứ tự giải thích logic, không bắt buộc mọi triển khai phải gọi từng dịch vụ theo đúng thứ tự kỹ thuật đó.

| Lớp | Câu hỏi nghiệp vụ | Ví dụ kết quả nội bộ |
|---|---|---|
| Tiếp nhận | Chuỗi có thể được xử lý không? | Trống, sai định dạng, được tiếp nhận |
| Nhận diện | Có xác định được một mã/phiên bản đang được quản lý không? | Không tìm thấy, mã đã được thay, xác định được |
| Quyền xem và dùng | Người mua hiện tại có được biết và dùng quyền này không? | Cần xác minh, không thuộc chủ thể, đúng chủ thể |
| Điều kiện giao dịch | Kênh, thời gian, tập hàng và cơ sở tiền có đạt không? | Đạt, không đạt, thiếu dữ kiện |
| Tài nguyên | Lượt theo mã/khách/chiến dịch, quỹ và hàng có đủ không? | Còn, đang giữ, hết, chưa xác định |
| Cam kết | Lần đặt có nhận được đúng các quyền bắt buộc không? | Được nhận, bị từ chối, kết quả chưa rõ |

“Đã hết lượt” chỉ được dùng khi có bằng chứng đủ thẩm quyền cho **đúng phạm vi giới hạn**. Mã còn lượt toàn cục nhưng khách đã dùng hết quyền cá nhân không phải cùng một kết luận với chiến dịch hết lượt. Hai trường hợp có thể được rút gọn thành câu công khai tương tự, nhưng hồ sơ nghiệp vụ không được mất sự phân biệt đó.

### 2.2. Bộ trạng thái kết luận

Một bộ trạng thái dùng trong tài liệu phân tích có thể gồm:

- **Được áp dụng xem trước:** bản tính giỏ hiện hành có giảm; chưa có cam kết giữ nếu chính sách không nói khác.
- **Không đạt điều kiện:** đã đủ dữ kiện để từ chối trong ngữ cảnh này.
- **Cần bổ sung dữ kiện:** thiếu thông tin người mua, địa chỉ hoặc phương thức cần xác minh.
- **Tạm chưa kiểm tra được:** nguồn có thẩm quyền chưa cho kết quả đáng tin cậy.
- **Đang gắn với giao dịch đã có:** không tiếp tục như một lần dùng mới; cần nối tới đúng đơn/quyền hiện hữu.
- **Đã cam kết:** đơn cụ thể đã nhận quyền, giá và phân bổ tương ứng.

Không dùng một trạng thái “mã lỗi” để đại diện cả lỗi chuỗi, hết lượt và mất kết nối. Việc gộp khiến giao diện chọn sai hành động và vận hành không tìm được chủ thể chịu trách nhiệm.

### 2.3. Hồ sơ kết quả nghiệp vụ

Không cần đưa mọi trường nội bộ cho khách. Tuy nhiên, nhóm triển khai cần hiểu các phần thông tin sau:

| Nhóm thông tin | Nội dung cần chốt |
|---|---|
| Đối tượng | Mã/quyền được cấp, chương trình, người mua, giỏ và phiên bản giỏ |
| Quyết định | Mức kết luận; những điều kiện đã đạt, không đạt hoặc chưa kiểm được |
| Bằng chứng | Nguồn và phiên bản quy tắc; mốc đánh giá; phạm vi lượt/quỹ đã xét |
| Công bố | Nhóm thông điệp an toàn, chi tiết được phép thấy, hành động tiếp theo |
| Tiền | Dòng đủ điều kiện, cơ sở tính, khoản giảm, phân bổ, phí và tổng xác nhận |
| Cam kết | Có giữ quyền không; mã đơn/quyền giữ đã biết; hạn giữ nếu có |
| Chống lặp | Ý định đặt và nội dung; liên kết tới kết quả cũ hoặc tình trạng chưa rõ |

Phản hồi phải chỉ rõ nó thuộc bản giỏ nào. Một câu đúng cho giỏ năm phút trước có thể trở thành sai sau khi khách đổi tài khoản, bỏ hàng hoặc chọn nhà bán khác.

## 3. Thiết kế phản hồi khi mã sai hoặc không nhận diện được

### 3.1. Hợp đồng chuẩn hóa phải hẹp và rõ

Trong tình huống mẫu, cửa hàng quy định mã gồm 4–20 ký tự ASCII viết hoa, chữ số hoặc dấu gạch nối. Khi nhập, chỉ bỏ khoảng trắng ở hai đầu và đổi chữ ASCII thường thành hoa. Dấu gạch nối được giữ nguyên; khoảng trắng ở giữa không bị xóa; không tự bỏ dấu tiếng Việt; không tự thay các ký tự nhìn giống nhau.

| Đầu vào mẫu | Sau chuẩn hóa | Cách xử lý |
|---|---|---|
| ` moc100 ` | `MOC100` | Tiếp nhận, chuyển đánh giá quyền và giỏ |
| `moc-100` | `MOC-100` | Là một chuỗi khác `MOC100`; chỉ dùng nếu được quản lý như vậy |
| `MOC 100` | Giữ khoảng trắng giữa | Báo định dạng chưa đúng theo hợp đồng mẫu |
| `MỘC100` | Không tự đổi thành `MOC100` | Báo định dạng chưa đúng; không áp thay mã |
| Chuỗi trống | Trống | Yêu cầu nhập mã; không gọi đây là mã hết lượt |

Đây là giả định cho ví dụ, không phải đề xuất rằng mọi cửa hàng phải có cùng tập ký tự. Điều quan trọng là giao diện, bước xác minh và công cụ hỗ trợ phải dùng cùng cách hiểu. Một mã bị tự sửa thành mã khác có thể làm tiêu tốn quyền cá nhân mà khách không chọn.

### 3.2. Tách lỗi nhập có thể sửa khỏi kết luận tồn tại

Với chuỗi trống hoặc sai định dạng công khai, có thể nói rõ quy tắc nhập: “Nhập mã gồm chữ, số hoặc dấu gạch nối, không có khoảng trắng ở giữa.” Không nói “Mã này không tồn tại” khi hệ thống mới chỉ kiểm định dạng.

Với chuỗi đúng định dạng nhưng không xác nhận được quyền dùng, thông điệp cần theo chính sách công bố. Đối với mã cá nhân hoặc mã không công khai, không trả các gợi ý như “Mã đúng phải là MOC101” hay cho biết tên người đã nhận mã. Có thể dùng câu: **“Không thể áp dụng mã này cho tài khoản và giỏ hiện tại. Kiểm tra lại mã hoặc xem các ưu đãi của bạn.”**

Câu chung không có nghĩa nội bộ bỏ mất nguyên nhân. Hồ sơ hỗ trợ có thể ghi “không tìm thấy mã” hoặc “không thuộc chủ thể” theo quyền truy cập. Khách chỉ thấy phần phù hợp với phạm vi đã xác minh.

### 3.3. Không tự mua tiếp khi mã bị từ chối

Khi mã không áp dụng, bản tính hiện hành phải bỏ khoản giảm không có căn cứ. Nếu khách đang ở giỏ, hiển thị tiền mới và giữ quyền lựa chọn tiếp tục hoặc sửa mã. Nếu khách vừa bấm xác nhận một tổng có giảm, không nhận luôn đơn theo tổng cao hơn chỉ vì đã hiện một dòng lỗi.

Ví dụ giỏ A + B có tiền hàng 1.000.000đ, dự kiến giảm 100.000đ và phí giao 30.000đ. Khi mã không được chấp nhận:

- Tiền hàng không giảm: 1.000.000đ.
- Khoản giảm của mã: 0đ.
- Tổng phải trả mới: 1.030.000đ.
- Không thu theo tổng mới nếu khách chỉ từng xác nhận 930.000đ.

Giữ chuỗi mã trong ô để khách sửa là lựa chọn trải nghiệm; giữ **khoản giảm đã mất căn cứ** trong tổng tiền lại là lỗi nghiệp vụ.

## 4. Thiết kế phản hồi khi mã không thuộc khách

### 4.1. Người biết mã không nhất thiết là người có quyền

Quyền mã cá nhân trong bài gắn với **người mua đã xác minh**, không gắn với người nhập chuỗi, thiết bị, địa chỉ nhận hay chủ thẻ trả tiền. Khách có thể mua tặng người khác hoặc được người khác trả hộ; điều này không tự chuyển quyền mã.

Cần chốt rõ chủ thể mà chương trình dùng để xét quyền. Nếu một chương trình dành cho người nhận thay vì người mua, phải có hợp đồng và bằng chứng riêng; không suy từ nhãn “cá nhân”.

### 4.2. Ba ngữ cảnh không được gộp

| Ngữ cảnh | Kết luận thích hợp | Hành động được đề xuất |
|---|---|---|
| Chưa đăng nhập; mã cần người mua xác minh | Chưa xác định quyền | Đăng nhập hoặc chọn đúng tài khoản, rồi đánh giá lại |
| Đã xác minh nhưng không sở hữu quyền | Không áp dụng cho chủ thể hiện tại | Xem ưu đãi của mình, bỏ mã hoặc nhập mã khác |
| Đã đổi tài khoản nhưng phản hồi của tài khoản trước đến muộn | Phản hồi không còn thuộc ngữ cảnh | Không cập nhật giảm/tổng từ phản hồi cũ; đánh giá lại ngữ cảnh mới |

“Đăng nhập để kiểm tra ưu đãi của bạn” khác với “Đăng nhập là chắc chắn dùng được mã”. Câu thứ hai hứa một kết quả chưa được xác minh.

### 4.3. Mức chi tiết theo quyền công bố

- **Chưa xác minh:** không cho biết mã cá nhân tồn tại, được cấp cho ai, đã dùng hay còn giữ trên đơn nào.
- **Đã xác minh nhưng không sở hữu:** không hiển thị tên, số điện thoại, email hoặc đơn của chủ thể khác. Câu chung phải không xác nhận mã thuộc ai.
- **Chủ sở hữu đang xem mục ưu đãi của mình:** có thể giải thích quyền này dành cho tài khoản hiện tại, điều kiện áp dụng và lịch sử của chính họ nếu sản phẩm cho phép xem.
- **Nhân viên hỗ trợ:** chỉ thấy mức bằng chứng phù hợp với vai trò được cấp; không cần sao chép dữ liệu nhận dạng người khác vào thông điệp để khách chụp màn hình.

Ngay cả câu “Mã này đang được một khách khác sử dụng” cũng có thể xác nhận trạng thái của một mã riêng tư. Với mã không công khai, nên trả nhóm phản hồi không tiết lộ quyền của chủ thể khác.

### 4.4. Không khắc phục bằng đổi chủ hộ khách

Không tự gắn mã sang tài khoản đang thao tác, không đề xuất tạo tài khoản mới để lấy lại lượt và không dùng việc cùng địa chỉ như bằng chứng quyền. Các hành động đó thay đổi quy tắc chương trình thay vì giải thích đúng quyết định.

Nếu hỗ trợ được phép chuyển quyền trong một quy trình riêng, phản hồi chỉ dẫn đến quy trình đó; không coi cuộc trao đổi hỗ trợ là đã chuyển thành công. Chỉ đánh giá lại mã sau khi có quyết định được ghi nhận.

## 5. Thiết kế phản hồi khi đã hết lượt hoặc đang bị giữ

### 5.1. “Hết lượt” phải có phạm vi

Một lần mua có thể chịu đồng thời nhiều giới hạn: toàn mã, theo khách, theo chiến dịch, theo ngày và theo quyền được cấp. Mọi giới hạn bắt buộc phải cùng còn chỗ. Thông báo “mã vẫn còn lượt” không đủ khi khách đã dùng hết lượt cá nhân.

| Nguyên nhân nội bộ | Khi nào có thể nói cụ thể cho khách? | Hướng phản hồi |
|---|---|---|
| Mã công khai hết lượt toàn cục | Chương trình/mã đã được công bố và bằng chứng có thẩm quyền | “Mã đã hết lượt sử dụng cho đơn mới.” |
| Khách đã dùng hết quyền của chính mình | Chủ thể đã xác minh và được phép xem quyền/lịch sử đó | “Bạn đã dùng hết lượt của ưu đãi này.” |
| Quyền đang giữ trên đơn của chính khách | Đã xác minh quan hệ với đơn, quyền xem đơn được bảo đảm | “Ưu đãi đang gắn với một đơn chờ xử lý của bạn.” |
| Chiến dịch hết chỗ nhưng từng mã còn | Phạm vi công bố cho phép; không lộ trạng thái mã riêng | “Chương trình hiện không còn lượt cho đơn mới.” |
| Nguồn giới hạn chưa trả kết quả | Chưa đủ bằng chứng kết luận | “Chưa kiểm tra được quyền dùng mã. Thử kiểm tra lại.” |

Trong câu cho khách có thể không cần nói tên mọi bộ đếm. Nhưng vận hành phải biết giới hạn nào chặn để không cấp lại quyền sai phạm vi.

### 5.2. Đang giữ khác với đã tiêu dùng vĩnh viễn

Trong chính sách mẫu, lượt đang giữ và lượt đã dùng đều làm giảm phần còn có thể nhận mới. Tuy vậy, khi một đơn chờ trả tiền hết hạn, lượt giữ có thể được giải phóng theo quy tắc. Không nên nói “bạn đã sử dụng” nếu mới là quyền đang gắn với đơn chưa hoàn tất.

Nếu đó là đơn của chính khách và được phép mở, cung cấp hành động **Xem đơn đang xử lý**. Không khuyên hủy đơn chỉ để lấy lại mã nếu chưa biết chính sách khôi phục, hạn chương trình và tồn hiện tại. Có thể nói rõ: “Việc hủy không bảo đảm mã sẽ còn dùng được cho một đơn khác.”

Không hiển thị thời điểm chắc chắn có lượt lại nếu hệ thống chỉ biết một hạn giữ dự kiến. Đơn có thể thanh toán thành công trước hạn; giải phóng có thể còn chờ phân xử kết quả tiền. Hạn giữ là căn cứ xử lý, không phải lời hứa rằng người chờ sẽ được nhận lượt.

### 5.3. Khách đã có cam kết không trở thành người mua mới

Chương trình hết lượt cho đơn mới không tự xóa ưu đãi của đơn đã được chấp nhận đúng quyền. Khi khách gửi lại cùng yêu cầu đặt hoặc mở lại đơn của mình, hệ thống phải tìm kết quả đã có trước khi xử lý như một lần dùng mới.

Ví dụ K01 đã được nhận đơn D1 với mã MOC100. Sau đó chiến dịch báo còn 0 lượt. K01 gửi lại cùng mã yêu cầu R1, cùng nội dung:

- Trả về đúng D1 và tình trạng hiện tại phù hợp.
- Không trả “mã hết lượt, vui lòng đặt lại” như thể D1 chưa tồn tại.
- Không tạo D2, giữ thêm hàng, tiêu thêm lượt hoặc thu thêm tiền.
- Nếu R1 được gửi lại với lượng khác, xử lý xung đột; không gán lượng tăng vào cam kết cũ.

## 6. Chọn lý do chính, câu chữ và hành động nhất quán

### 6.1. Nguyên tắc ưu tiên

Cần tách thứ tự đánh giá, thứ tự chọn thông báo và quyền công bố. Một trình tự nghiệp vụ minh họa:

1. Loại phản hồi không còn thuộc giỏ/tài khoản/ý định hiện tại.
2. Nếu đang nối lại một lần đặt chưa rõ hoặc đã có kết quả, xử lý tình trạng lần đặt đó; không đánh giá như lần dùng mới.
3. Chọn những nguyên nhân có đủ bằng chứng và được phép công bố.
4. Với mã riêng tư không xác minh được quyền, dùng nhóm thông điệp an toàn thống nhất, không liệt kê trạng thái của mã.
5. Với mã công khai hoặc quyền của chính khách, ưu tiên lý do có tác động quyết định và hành động hữu ích theo chính sách đã chốt.
6. Nếu thiếu bằng chứng bắt buộc mà chưa có căn cứ từ chối đủ chắc, nêu cần bổ sung hoặc tạm chưa kiểm tra được; không suy thành hết lượt.

Một điều kiện đã chắc chắn không đạt có thể đủ từ chối mà không đợi mọi nguồn khác. Nhưng không được nói đã kiểm tra tất cả điều kiện hoặc xếp hạng các nguyên nhân chưa được đánh giá. Nếu nguồn quyền bị lỗi, không dùng dữ kiện cũ để kết luận mới rằng khách không sở hữu mã.

### 6.2. Bảng câu chữ mẫu

| Mã nhóm phản hồi trong đặc tả | Câu khách có thể thấy | Hành động | Điều không được hứa |
|---|---|---|---|
| Cần nhập | “Nhập mã ưu đãi để kiểm tra.” | Nhập mã | Chưa hứa có giảm |
| Sai định dạng | “Mã chưa đúng định dạng. Kiểm tra chữ, số và dấu gạch nối.” | Sửa mã | Không xác nhận mã gần đúng nào tồn tại |
| Không thể xác nhận quyền công khai | “Không thể áp dụng mã này cho tài khoản và giỏ hiện tại.” | Kiểm tra lại, xem ưu đãi của bạn | Không nói mã thuộc ai |
| Cần người mua xác minh | “Đăng nhập để kiểm tra các ưu đãi của bạn.” | Đăng nhập | Không nói đăng nhập là chắc được dùng |
| Hết lượt công khai | “Mã đã hết lượt sử dụng cho đơn mới.” | Bỏ mã, xem chương trình khác | Không hứa thử nhiều lần sẽ có lượt |
| Hết lượt cá nhân đã xác minh | “Bạn đã dùng hết lượt của ưu đãi này.” | Xem lịch sử được phép, chọn mã khác | Không gợi ý đổi tài khoản để vượt hạn |
| Đang gắn đơn của mình | “Ưu đãi đang gắn với một đơn chờ xử lý của bạn.” | Xem đơn | Không hứa hủy là được mã lại |
| Chưa đủ ngưỡng đủ quyền công bố | “Tiền hàng đủ điều kiện là 800.000đ, cần từ 900.000đ.” | Xem dòng được tính, thay giỏ chủ động | Không nói thêm 100.000đ bất kỳ sẽ đủ |
| Chưa kiểm tra được | “Chưa kiểm tra được quyền dùng mã. Chưa xác nhận khoản giảm này.” | Kiểm tra lại | Không khẳng định mã sai hoặc hết lượt |
| Mất lượt tại cam kết | “Không còn giữ được ưu đãi cho lần đặt này. Xem lại tổng trước khi tiếp tục.” | Xem tổng mới | Không tự nhận đơn giá cao hơn |

Các nhóm phản hồi có thể được bản địa hóa và rút gọn theo màn hình, nhưng ý nghĩa nghiệp vụ và điều kiện chọn nhóm phải giữ nguyên. Không dùng màu đỏ như tín hiệu duy nhất: phải có nội dung cho biết điều gì cần sửa hoặc kiểm tra.

### 6.3. Tránh phản hồi đổ lỗi cho khách

“Tài khoản của bạn gian lận”, “Bạn đã dùng mã ở nơi khác” hay “Bạn nhập sai” không phù hợp khi hệ thống chỉ có bằng chứng rằng quyền chưa xác minh hoặc giới hạn bị chặn. Mô tả sự kiện có thật: không áp dụng, đang kiểm tra hoặc quyền đang gắn với đơn được phép xem.

Chính sách an toàn công bố không buộc câu chữ mơ hồ tuyệt đối. Với thông tin của chính khách đã xác minh, một thông điệp chính xác và một hành động phù hợp thường hữu ích hơn câu chung không hướng đi. Phân tích cần quyết định rõ ranh giới ấy thay vì giao cho từng màn hình tự chọn.

### 6.4. Phản hồi phải nhận biết được, không chỉ nhìn thấy được

Lỗi định dạng cần gắn với ô mã và mô tả bằng chữ, không chỉ tô đỏ. Đây là điểm tra cứu trực tiếp từ [W3C, giải thích WCAG 2.2 SC 3.3.1](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html): khi phát hiện lỗi nhập, cần nhận diện mục lỗi và mô tả lỗi cho người dùng bằng văn bản.

Với thông báo động như “Đang kiểm tra”, “Chưa xác nhận khoản giảm” hoặc “Tổng mới là 1.030.000đ”, nghiệm thu phải kiểm tra cả người dùng công nghệ hỗ trợ có nhận được thông tin khi trang không chuyển ngữ cảnh. [W3C, giải thích WCAG 2.2 SC 4.1.3](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) nêu cách trạng thái được xác định qua vai trò hoặc thuộc tính để có thể được thông báo mà không cần nhận tiêu điểm.

Trong đặc tả mẫu, kiểm thử thao tác bằng bàn phím và trình đọc màn hình phải nhận ra ô cần sửa, kết luận hiện hành và tổng mới; thông báo cũ của mã X không được đọc như kết quả mới của Y. Quy tắc loại phản hồi cũ là yêu cầu nghiệp vụ của bài, không phải một quy tắc về mã ưu đãi được WCAG quy định sẵn.

## 7. Giữ thông điệp, khoản giảm và phiên bản giỏ đồng bộ

### 7.1. Trạng thái thông điệp phải khớp bản tính

Khi mã không còn áp dụng, không để đồng thời xuất hiện “Mã không hợp lệ” và dòng giảm 100.000đ được tính vào tổng có thể chốt. Trong khi kiểm tra lại, có thể giữ bản cũ để tham khảo nhưng phải phân biệt rõ với bản có thể xác nhận. Không cho khách chốt một khoản giảm đang chưa có căn cứ.

Mỗi kết quả phải nối tới ít nhất:

- Người mua hiện tại và trạng thái xác minh quyền.
- Phiên bản giỏ, địa chỉ/kênh/phương thức ảnh hưởng quyền.
- Lựa chọn mã hiện tại và phiên bản lựa chọn đó.
- Bản tính tiền được sinh từ cùng bộ đầu vào.
- Loại tác vụ: xem trước, giữ quyền, nhận đơn hay truy lại kết quả.

Khách có thể nhập mã X, bỏ X, rồi nhập Y trong lúc phản hồi X còn đang đến. Kết quả X không được tự xuất hiện trở lại hoặc ghi đè tiền của Y. Tương tự, đổi tài khoản tạo ngữ cảnh mới; một phản hồi quyền của người trước không áp vào người sau.

### 7.2. Thay đổi nào cần xác nhận lại?

Không chỉ tổng tăng mới cần lưu ý. Cùng tổng 930.000đ nhưng hệ thống đã đổi từ mã công khai sang một lượt mã cá nhân hiếm, hoặc đổi nhà bán/biến thể để giữ giảm, cũng có thể làm thay đổi lựa chọn và quyền hoàn của khách. Không tự thay mã hoặc chủ thể bán chỉ vì số cuối không đổi.

Với chính sách mẫu, trước nhận đơn:

- Thay số tiền hoặc quyền mã đã được khách chọn tạo bản xác nhận mới.
- Bỏ mã không đủ quyền làm mất khoản giảm, không xóa hàng khỏi giỏ.
- Chuyển sang mua không mã chỉ sau lựa chọn rõ ràng của khách.
- Nếu điểm nhận đơn từ chối vì lượt đã mất, không tự thử một mã khác để nhận đơn.

Sau nhận đơn, hiển thị lại đơn D1 phải dùng lịch sử đã nhận. Việc giỏ mua mới không còn áp được MOC100 không làm thay đổi giá của D1.

### 7.3. Phản hồi cũ không được dùng để khôi phục quyền

Một chuỗi minh họa độc lập:

| Thứ tự | Thao tác | Kết quả đúng |
|---|---|---|
| 1 | Giỏ v10 gửi kiểm mã X | Đang đánh giá v10/X |
| 2 | Khách bỏ một A, tạo v11 | Tổng và quyền cần đánh giá v11 |
| 3 | Khách bỏ X, chọn Y, tạo lựa chọn mã m3 | Không còn chờ X như lựa chọn hiện tại |
| 4 | Kết quả v10/X báo đủ điều kiện | Bỏ qua đối với trạng thái hiện hành; không phục hồi X |
| 5 | Kết quả v11/Y chưa kiểm tra được lượt | Hiển thị trạng thái chưa rõ cho v11/Y; không giữ giảm của X |

Bản xem trước đúng tại thời điểm trả về vẫn không thay thế phân xử có thẩm quyền ở điểm nhận đơn. Thông điệp “vừa áp dụng thành công” cần được định nghĩa là áp vào bản tính xem trước hay đã nhận quyền thật.

## 8. Sản phẩm mẫu: một mã cá nhân, một lượt cuối và hai dòng đơn

### 8.1. Dữ kiện cố định

Cửa hàng Mộc có người mua K01 đã xác minh. K02 là người mua khác đã xác minh. Mã **MOC100** không công khai, cấp riêng cho K01, không chuyển nhượng, chỉ dùng một lần cho một lần mua được chấp nhận. Chương trình giới hạn một lượt toàn chiến dịch; còn quỹ giảm 100.000đ. Mã giảm cố định 100.000đ khi tiền hàng đủ điều kiện của nhà bán S1 từ 900.000đ, phân bổ theo tiền hàng của các dòng S1. Không cộng cùng mã khác.

Cửa sổ nhận quyền mới là từ 09:00 đến trước 10:00 theo cùng múi giờ vận hành mẫu. Đơn được nhận trước 10:00 giữ quyền trả tiền đến trước 10:10. Dữ kiện này chỉ áp dụng cho ca mẫu, không đặt thành thời hạn chung cho mọi mã.

| Dòng | Nhà bán | Lượng | Giá bán/chiếc | Tiền hàng | Tồn khả dụng trước nhận |
|---|---|---:|---:|---:|---:|
| A — áo đen M | S1 | 2 | 300.000đ | 600.000đ | 2 |
| B — túi vải | S1 | 1 | 400.000đ | 400.000đ | Đủ một |
| **Tổng** | | | | **1.000.000đ** | |

Phí giao cố định 30.000đ, không được mã giảm và không hoàn trong nhánh trả hàng mẫu. Giá đã là tiền hàng dùng cho toàn bộ phép tính, không cộng khoản thuế riêng. Toàn bộ được thanh toán bằng một nguồn thẻ; không có số dư, điểm hay thẻ quà tặng. Chính sách mẫu bảo lưu ưu đãi phần hàng giữ lại khi trả một phần sau mua.

### 8.2. Các lần kiểm tra trước nhận

Các nhánh dưới đây là kiểm tra độc lập trước lúc K01 được nhận D1. Không cộng chúng thành nhiều lượt đã dùng.

| Nhánh | Đầu vào | Quyết định nội bộ | Phản hồi công khai |
|---|---|---|---|
| N1 | K01 nhập ` MOC100 ` với giỏ gốc | Chuẩn hóa; đúng chủ; giỏ và tài nguyên đủ cho xem trước | Hiển thị giảm 100.000đ trên đúng bản giỏ; nêu chưa tạo giữ nếu xem trước không giữ |
| N2 | K02 nhập MOC100 | Không thuộc chủ thể | Nhóm “không thể áp dụng cho tài khoản và giỏ hiện tại”; không nêu K01 hoặc số lượt của MOC100 |
| N3 | K02 nhập mã riêng không tồn tại `ABC999` | Không nhận diện được quyền | Cùng nhóm thông điệp an toàn như N2; không xác nhận khác biệt tồn tại |
| N4 | K01 nhập `MOC 100` | Không đạt định dạng công khai | Yêu cầu kiểm tra định dạng, không gọi là đã hết lượt |
| N5 | K01 giảm A từ hai còn một | Tiền S1 còn 700.000đ, không đạt ngưỡng | Nêu cơ sở 700.000đ và ngưỡng 900.000đ trong phạm vi quyền của K01; giảm bằng 0 |
| N6 | K01 đủ giỏ nhưng nguồn giới hạn không cho kết quả | Chưa xác định tài nguyên | Nêu chưa kiểm tra được; không khẳng định mã hết lượt và không nhận đơn với khoản giảm chưa được bảo đảm |

Ở N5, một A 300.000đ cộng B 400.000đ bằng 700.000đ. Phần thiếu là 200.000đ của **hàng S1 đủ điều kiện**, không phải bất kỳ hàng nào trong cửa hàng. Nếu khách thêm C của S2 giá 200.000đ trong một nhánh riêng, tổng hàng có thể thành 900.000đ nhưng cơ sở mã vẫn 700.000đ, nên không được áp MOC100.

### 8.3. Chấp nhận và số tiền được cam kết

K01 gửi ý định R1 cho giỏ gốc lúc 09:59. Điểm nhận đơn xác minh đúng K01, phiên bản giỏ và mã, còn một lượt cùng quỹ 100.000đ, giữ được hai A và một B, rồi nhận đơn D1. Từ đó lượt/quỹ đã gắn với D1; không còn lượt cho đơn mới.

| Thành phần | A | B | Tổng |
|---|---:|---:|---:|
| Tiền hàng nền | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm mã theo tỷ trọng 60%/40% | 60.000đ | 40.000đ | 100.000đ |
| Thực trả tiền hàng | 540.000đ | 360.000đ | 900.000đ |
| Phí giao | Không phân bổ trong ca này | Không phân bổ trong ca này | 30.000đ |
| **Nghĩa vụ phải trả của D1** | | | **930.000đ** |

Mỗi A có thực trả tiền hàng 270.000đ. Không dùng giá tham chiếu hoặc tổng hiển thị mới để tính hoàn một chiếc sau này.

Sau khi D1 đã được nhận:

- Một lần mua mới cùng K01 không còn quyền một lần; phần được công bố cho K01 có thể giải thích quyền đang gắn với D1, nếu người này được phép xem D1.
- K02 vẫn không được thấy MOC100 có thật hay đang gắn với D1 chỉ vì nhập được chuỗi.
- R1 cùng nội dung gửi lại trả về D1; không hiển thị lỗi hết lượt của đơn mới.
- R1 đổi thành ba A là xung đột nội dung, không được coi ba A thuộc quyền cũ và cũng không được giữ thêm hàng.
- Khách khác tranh lượng A cuối không được tạo tổng cam kết vượt hai A đã có. Phản hồi tồn phải theo đúng quyền công bố, không tiết lộ nội dung D1.

### 8.4. Tiền và phản hồi sau khi chương trình đóng

D1 được xác nhận thu 930.000đ lúc 10:05, trong hạn trước 10:10. Giờ nhận quyền mới đã qua nhưng D1 có cam kết đúng từ trước. Chuyển quyền giữ sang quyền đã dùng không trừ thêm một lượt hoặc thêm 100.000đ quỹ.

Nếu K01 mở D1, không báo “Mã hết hạn nên bạn cần trả thêm 100.000đ”. Đơn cũ vẫn có tiền hàng 900.000đ và phí giao 30.000đ. Một giỏ mua mới lúc 10:05 lại phải xét theo điều kiện nhận mới và có thể không được mã. Hai màn hình không mâu thuẫn vì đang nói về hai giao dịch khác nhau.

Nếu kết quả thu R1 bị gửi lại, không sinh khoản thu mới. Nếu trạng thái thu còn chưa rõ, phản hồi là đang kiểm tra thanh toán của D1, không hướng khách tạo ý định đặt mới chỉ để thử mã lại.

### 8.5. Trả một phần và giới hạn câu trả lời

D1 được giao đủ. Khách K01 được chấp thuận trả một A theo chính sách mẫu. Chưa có khoản hoàn nào trước đó.

- Lượng trả: một A, gắn dòng A của D1.
- Quyền hoàn tiền hàng: 270.000đ.
- Tiền hàng giữ lại: một A 270.000đ + B 360.000đ = 630.000đ.
- Phí giao giữ lại: 30.000đ.
- Khi RF1 được xác nhận thành công: đã hoàn 270.000đ, thu ròng còn 660.000đ.
- Đối chiếu: 270.000đ đã hoàn + 660.000đ còn giữ = 930.000đ đã thu.

Một khoản hoàn đang xử lý phải có trạng thái riêng; chỉ xác nhận “đã hoàn” khi có bằng chứng thành công phù hợp. Thông báo thành công của RF1 đến hai lần không làm tổng hoàn thành 540.000đ. Quyền tiền đang được RF1 xử lý không được cấp tiếp cho một nghĩa vụ trùng khác.

Chính sách mẫu không trả lại lượt MOC100 khi trả một phần. Câu phản hồi có thể là: “Khoản hoàn của một áo là 270.000đ theo số tiền đã thanh toán. Việc trả một phần không cấp lại lượt mã trong chính sách của đơn này.” Không tính lại giỏ còn một A và một B thành 700.000đ rồi truy thu ưu đãi cũ để giảm số hoàn.

### 8.6. Nhánh hết hạn và tiền đến muộn, độc lập với D1

Xét một nhánh khác O-LATE chưa trả tiền trước 10:10. Giả định quy tắc mẫu chọn thời điểm xác nhận thu có thẩm quyền trước 10:10; ở đúng 10:10 chưa có xác nhận, quyền chờ hết hạn và đơn bị kết thúc theo quy trình mẫu. Một khoản 930.000đ sau đó vẫn đến.

Hệ thống phải ghi nhận tiền thực đã đến, không tự phục hồi đơn, không tự nhận đơn mới hoặc hứa đã giao được hàng. Theo chính sách mẫu, theo dõi nghĩa vụ hoàn khoản thu muộn 930.000đ tới kết quả; không tuyên bố đã hoàn ngay khi mới lập yêu cầu.

Lượt giữ có thể được giải phóng theo quyết định hết hạn nhưng chương trình đã đóng cho đơn mới, nên không hứa “bây giờ bạn dùng lại mã được”. Tiền đến muộn và khôi phục lượt là hai vòng đời độc lập. Nhánh này không cộng khoản thu/hoàn vào D1.

### 8.7. Bản bàn giao hoàn chỉnh từ đầu vào đến bằng chứng

Sản phẩm của ca Mộc là bộ quy tắc P01–P12 ở mục 10, bản phân bổ D1 ở mục 8.3 và các chuyển tiếp nghiệm thu dưới đây. Mỗi chuyển tiếp lưu liên kết tới chủ thể được phép xem, giỏ/phiên bản, ý định, quyết định quyền và bằng chứng tiền; bản công khai chỉ chọn dữ kiện đã được phép công bố. Các hàng là các nhánh hoặc mốc tương ứng, không cộng nhánh từ chối hay O-LATE vào số dư D1.

| Quy tắc nghiệm thu | Given — dữ kiện đã biết | When — sự kiện | Then — đầu ra hoàn chỉnh và bằng chứng |
|---|---|---|---|
| G01 — nhập sai | K01 nhập MOC 100 theo hợp đồng không cho khoảng trắng giữa | Khách kiểm mã | Báo lỗi định dạng ở ô mã; không tự sửa thành MOC100; không tạo giữ, lượt dùng hoặc nghĩa vụ thu |
| G02 — bảo vệ quyền riêng | K02 không sở hữu MOC100; ABC999 là chuỗi không có quyền được nhận diện | K02 thử từng chuỗi trong hai ca độc lập | Cùng nhóm không thể áp dụng cho tài khoản/giỏ hiện tại; không lộ K01, D1 hay lượt; hồ sơ nội bộ giữ riêng nguyên nhân và phạm vi người được xem |
| G03 — nhận quyền cuối | K01 có giỏ gốc 1.000.000đ, R1 chưa được xử lý; còn một lượt, quỹ 100.000đ, hai A và một B | Điểm nhận lúc 09:59 xác minh và giữ đủ các quyền bắt buộc | Nhận duy nhất D1: A giảm 60.000đ, B giảm 40.000đ, hàng thực trả 900.000đ, phí 30.000đ; giữ hai A, một B và gắn đúng một lượt/quỹ 100.000đ; lưu R1 cùng nội dung đã nhận |
| G04 — truy lại | D1 đã nhận nhưng phản hồi tới K01 bị mất; chương trình không còn lượt mới | R1 cùng nội dung được gửi lại | Trả đúng D1 và trạng thái hiện tại; không tạo D2, không tăng giữ/lượt/thu; nếu chưa truy được kết quả có thẩm quyền thì nêu đang kiểm tra cùng R1 |
| G05 — hết giờ nhận mới | D1 được nhận lúc 09:59 và có hạn trả tiền trước 10:10 | Có bằng chứng thu 930.000đ lúc 10:05 | Chuyển D1 sang đã trả theo quy tắc mẫu, không tính lại mã bằng giờ nhận mới và không trừ lượt/quỹ lần nữa; kết quả thu lặp không tạo thêm khoản thu |
| G06 — hoàn một phần | D1 đã thu, giao đủ; chấp thuận trả một A, không có hoàn trước | RF1 được yêu cầu rồi được xác nhận thành công | Khi yêu cầu: hiện đang xử lý 270.000đ; khi thành công: đã hoàn 270.000đ, còn giữ 660.000đ; RF1 lặp không tăng lũy kế và không khôi phục lượt theo chính sách mẫu |

**Nhánh ngoại lệ bắt buộc:** nếu điểm nhận G03 không giữ được một quyền bắt buộc, không phát sinh một D1 được chấp nhận như hàng G03. Phải thể hiện từ chối hoặc kết quả chưa rõ tùy bằng chứng, kết thúc/bù giữ trung gian theo quy tắc và trình bản tính mới cho khách lựa chọn; không thu 1.030.000đ thay cho 930.000đ mà khách đã xác nhận. Nhánh O-LATE ở mục 8.6 có hồ sơ riêng và nghĩa vụ hoàn khoản thu muộn riêng, không làm thay đổi bảng đối chiếu D1.

### 8.8. Bốn quyết định thiết kế và lý do

1. **Tách quyết định nội bộ khỏi câu công khai:** G02 vẫn lưu nguyên nhân khác nhau để hỗ trợ đúng, nhưng dùng một nhóm phản hồi cho người không có quyền. Cách này không hy sinh khả năng đối soát để đổi lấy một câu an toàn.
2. **Xem trước không tạo cam kết ngầm:** chỉ G03 có bằng chứng gắn lượt, quỹ và tồn vào đơn. Nhờ vậy giao diện không hứa cùng lượt cuối cho hai lần mua; trường hợp giữ dở phải được xử lý chứ không che bằng câu lỗi.
3. **R1 xác định một ý định và nội dung đã nhận:** G04 nối lại kết quả thay vì xin một lượt mới. Nội dung thay đổi phải bị phân biệt, vì ba A không thể được thêm vào cam kết hai A bằng hành vi gửi lại.
4. **Tiền lịch sử và phục hồi quyền là hai quyết định:** G05 và G06 dùng phân bổ D1; giờ chương trình đóng không sửa giá đã nhận, còn hoàn 270.000đ không tự tạo lượt mã. Lý do hoàn và bằng chứng tiền được lưu cùng dòng/lượng để chăm sóc khách hàng giải thích đúng.

## 9. Luồng quyết định và các ca khó ở điểm cam kết

```mermaid
flowchart TD
    A["Nhận chuỗi và ngữ cảnh giỏ hiện tại"] --> B{"Thuộc phản hồi hoặc ý định đang xét?"}
    B -- "Không" --> C["Không ghi đè giỏ hoặc kết quả mới"]
    B -- "Có" --> D{"Đang truy lại lần đặt đã gửi?"}
    D -- "Có" --> E["Nối đơn hoặc trạng thái chưa rõ; không dùng mã lần mới"]
    D -- "Không" --> F{"Chuỗi đạt quy tắc nhập?"}
    F -- "Không" --> G["Nêu lỗi nhập có thể sửa; không tạo quyền"]
    F -- "Có" --> H{"Có căn cứ và quyền công bố kết luận?"}
    H -- "Chưa đủ" --> I["Nêu cần dữ kiện hoặc chưa kiểm tra được"]
    H -- "Không có quyền mã riêng" --> J["Thông điệp an toàn, không lộ chủ thể hay lịch sử"]
    H -- "Đủ quyền xét" --> K{"Điều kiện và tài nguyên cho đúng lần mua?"}
    K -- "Không đạt" --> L["Giải thích phạm vi được phép; bỏ giảm không có căn cứ"]
    K -- "Đạt" --> M["Xem trước đúng bản tính; nhận đơn chỉ khi giữ được quyền và tồn"]
    M --> N["Lưu tiền và lượt của đơn; sau mua dùng lịch sử"]
```

### 9.1. Hai yêu cầu cùng tranh lượt cuối

Hai bản xem trước có thể cùng hiển thị giảm hợp lệ tại hai thời điểm gần nhau. Không hứa với cả hai rằng nút áp mã đã bảo đảm lượt. Ở điểm nhận quyền, chỉ lượng được phép mới được cam kết. Bên không giữ được lượt nhận phản hồi mất ưu đãi và bản tính mới; không tự thu tổng cao hơn và không để giữ hàng tạm treo ngoài chính sách.

Nếu một yêu cầu đã giữ được mã nhưng không giữ đủ hàng, phải có kết quả kết thúc hoặc bù trừ quyền đã giữ theo quy tắc nhất quán. Một câu “hết hàng” không đủ chứng minh lượt mã đã được trả lại. Hồ sơ phải cho thấy quyền nào đã được giữ, quyền nào kết thúc và kết quả đã rõ hay còn chờ.

### 9.2. Timeout sau khi gửi đặt

Không biến “chưa biết đã nhận đơn chưa” thành “mã đã hết lượt”. Hành động phù hợp là kiểm tra trạng thái cùng ý định hoặc mở đơn đã xác minh, không gửi ý định mới vô hạn. Nếu đã có D1, trả D1. Nếu có bằng chứng từ chối không tạo cam kết, có thể cho khách chọn lại với ngữ cảnh mới.

### 9.3. Hủy, trả và cấp lại quyền

Ba quyết định cần tách:

1. Hủy hoặc kết thúc phần hàng nào?
2. Còn nghĩa vụ thu/hoàn bao nhiêu tiền, theo dòng và phần lượng nào?
3. Lượt mã/quỹ có được khôi phục, khi nào và trong phạm vi nào?

Một khoản hoàn 270.000đ không có nghĩa quỹ giảm được cộng 270.000đ. Nếu chính sách có khôi phục phần ngân sách tài trợ thì phải căn cứ khoản tài trợ của phần hàng đó, không dùng tiền khách được hoàn. Cũng không suy một phần tiền hoàn thành một phần lượt cá nhân khi lượt đang đếm nguyên lần mua.

## 10. Bảng quyết định và tiêu chí nghiệm thu

### 10.1. Bảng quyết định phản hồi

| Quy tắc | Dữ kiện có thẩm quyền | Phản hồi và tác động bắt buộc |
|---|---|---|
| P01 | Chuỗi trống hoặc sai định dạng công khai | Chỉ dẫn nhập; không xác nhận tồn tại mã; không tạo giữ/thu |
| P02 | Mã riêng không nhận diện hoặc không thuộc chủ thể | Nhóm thông điệp an toàn theo chính sách; không tiết lộ chủ, lượt, đơn |
| P03 | Mã cần người mua xác minh nhưng khách chưa đăng nhập | Mời xác minh quyền; không hứa sẽ áp thành công |
| P04 | Đúng chủ nhưng giỏ chưa đạt cơ sở | Nêu phạm vi và tiền được phép thấy; bỏ giảm không có căn cứ; xác nhận lại tổng nếu cần |
| P05 | Mã công khai hết lượt mới, kết quả đủ chắc | Nói hết lượt cho đơn mới; không hứa có lượt lại |
| P06 | Lượt đang gắn đơn của chính khách, có quyền xem | Nối tới đơn; không coi là một lượt mới hoặc ép hủy để thử lại |
| P07 | Nguồn quyền/tài nguyên chưa có kết quả đáng tin | Nêu chưa xác định; không gọi mã sai/hết lượt; không nhận tổng có giảm chưa bảo đảm |
| P08 | Gửi lại cùng ý định và nội dung đã nhận | Trả đúng đơn; giữ nguyên cam kết, không tăng giữ/lượt/thu |
| P09 | Cùng ý định nhưng nội dung khác | Phản hồi xung đột phù hợp; không nối lượng tăng vào đơn cũ |
| P10 | Mất lượt hoặc tồn ở điểm nhận | Nêu kết quả hiện hành an toàn; chưa nhận/thu đơn theo tổng mới khi chưa xác nhận |
| P11 | Phản hồi cũ khác giỏ/tài khoản/lựa chọn mã | Không cập nhật thông điệp hoặc tiền của ngữ cảnh hiện tại |
| P12 | Đơn được nhận trước hết hạn, sau đó trả một phần | Bám tiền/quyền lịch sử, chính sách khôi phục và kết quả hoàn thực tế |

### 10.2. Bộ tiêu chí nghiệm thu có thể quan sát

1. **Định dạng:** Với `MOC 100`, hệ thống chỉ dẫn lỗi khoảng trắng giữa theo hợp đồng mẫu; không báo mã đã dùng hoặc tự đổi thành MOC100.
2. **Chuẩn hóa:** Với ` moc100 `, cùng người mua và giỏ, kết quả giống MOC100; không phát sinh hai quyền vì khác cách viết.
3. **Không lộ mã riêng:** K02 thử mã riêng không tồn tại và mã riêng thuộc K01 nhận cùng nhóm phản hồi công khai đã chốt; không thấy tên, lịch sử hoặc số lượt của K01.
4. **Chưa đăng nhập:** Mã yêu cầu xác minh người mua không được kết luận là không thuộc khách chỉ vì còn ở chế độ chưa xác minh.
5. **Đúng chủ không đồng nghĩa đúng giỏ:** K01 với một A và một B có cơ sở 700.000đ, không được giảm MOC100; hiển thị đúng phạm vi thiếu 200.000đ.
6. **Sai chủ thể góp ngưỡng:** Thêm C của S2 giá 200.000đ vào ca trên không làm cơ sở mã S1 đạt 900.000đ, dù tổng hàng toàn giỏ bằng 900.000đ.
7. **Chưa rõ tài nguyên:** Nguồn lượt không trả kết quả tạo trạng thái chưa kiểm tra được, không tạo kết luận hết lượt hoặc giảm chắc chắn.
8. **Tiền khớp thông điệp:** Khi mã bị loại, tổng xác nhận không còn khoản giảm đó; bản cũ chỉ được giữ tham khảo nếu được phân biệt rõ và không thể chốt nhầm.
9. **Đổi tài khoản:** Phản hồi cho K01 đến sau khi đã chuyển K02 không áp giảm hoặc lộ chi tiết của K01 trong ngữ cảnh K02.
10. **Đổi lựa chọn mã:** Kết quả X đến sau khi khách đã bỏ X và chọn Y không phục hồi X hoặc ghi đè tổng Y.
11. **Lượt cuối:** Hai yêu cầu cạnh tranh cùng giới hạn một lượt không tạo hai cam kết mã; bên không giữ được quyền không bị thu theo tổng không mã chưa xác nhận.
12. **Tồn cuối:** Tổng A được cam kết không vượt hai chiếc trong dữ kiện mẫu; giữ mã không thành đơn do thiếu hàng phải có dấu vết kết thúc/bù quyền đúng một lần.
13. **Gửi lại:** R1 cùng nội dung sau khi D1 đã nhận trả D1, không bị xử lý như lần dùng mới dù chiến dịch còn 0 lượt.
14. **Xung đột:** R1 đổi lượng không tăng lượng giữ, quyền mã hoặc tiền của D1; có kết quả xung đột được giải thích phù hợp.
15. **Qua giờ đóng:** D1 nhận lúc 09:59 và thu xác nhận lúc 10:05 vẫn giữ cam kết mẫu, không bị truy thu 100.000đ vì chương trình hết giờ nhận mới.
16. **Tiền đến muộn:** Nhánh O-LATE ghi thu thực 930.000đ sau kết thúc nhưng không phục hồi đơn; theo dõi nghĩa vụ hoàn, không tuyên bố hoàn xong khi mới yêu cầu.
17. **Hoàn một phần:** D1 trả một A tạo quyền hoàn 270.000đ; khi xác nhận thành công, tổng hoàn 270.000đ và phần giữ 660.000đ đối chiếu với thu 930.000đ.
18. **Kết quả lặp và lượt mã:** Kết quả RF1 lặp không tăng hoàn lũy kế và không cấp lại lượt MOC100, theo đúng chính sách của D1.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả có thể quan sát | Cách sửa trong đặc tả |
|---|---|---|
| Mọi lỗi đều ghi “mã sai” | Khách sửa chuỗi dù thật ra thiếu quyền hoặc đang có đơn | Phân loại kết luận và hành động theo bằng chứng |
| Nêu tên chủ mã để giải thích không thuộc khách | Lộ thông tin và xác nhận mã riêng có thật | Lọc quyền công bố trước chọn thông điệp |
| Chưa đăng nhập được coi là không có quyền | Từ chối quá sớm hoặc hướng dẫn sai | Tách chưa xác minh khỏi đã xác minh không sở hữu |
| Timeout bộ đếm nghĩa là hết lượt | Từ chối sai, không biết cần kiểm tra lại | Tách chưa xác định khỏi kết luận không còn |
| Đang giữ trên đơn nghĩa là đã dùng vĩnh viễn | Ép khách đặt mới hoặc hủy sai | Nối đúng đơn và phân biệt giữ/đã dùng |
| Nút Áp dụng được hiểu là giữ chắc mã và tồn | Hai khách cùng được hứa phần cuối | Nêu mức cam kết và phân xử tại điểm nhận |
| Chỉ hiện lỗi nhưng giữ nguyên giảm trong tổng | Có thể thu thiếu hoặc bất ngờ tăng tiền | Cùng phiên bản cho thông điệp, phân bổ và tổng xác nhận |
| Bị mất mã thì tự đặt theo giá không giảm | Thu cao hơn tổng khách đã chấp thuận | Cho khách xác nhận lại thay đổi trước nhận đơn |
| Mã hết lượt làm lần gửi lại cũng thất bại | Khách tạo thêm đơn và lệnh tiền | Truy kết quả cùng ý định trước xét lần dùng mới |
| Phản hồi chậm được áp vào tài khoản/giỏ mới | Sai quyền, sai tiền hoặc lộ dữ kiện cũ | Gắn phiên bản giỏ, chủ thể và lựa chọn mã |
| Hoàn theo giá mới hoặc chạy lại ngưỡng giỏ còn lại | Hoàn thiếu/thừa, thu hồi ưu đãi ngoài cam kết | Bám dòng/lượng và phân bổ lịch sử của đơn |
| Gửi lệnh hoàn là đã hoàn, trả hàng là được mã lại | Báo sai và nhân quyền khi sự kiện lặp | Tách nghĩa vụ/kết quả tiền khỏi khôi phục lượt/quỹ |

## Bài thực hành

### Bài 1. Cùng một câu báo lỗi có đang làm lộ quyền không?

Cửa hàng nhận mã gồm 4–20 ký tự ASCII viết hoa, chữ số hoặc dấu gạch nối; chỉ bỏ khoảng trắng hai đầu và đổi chữ ASCII thường thành hoa, không tự xóa khoảng trắng giữa hay thay ký tự khác. Mã **RIENG50** không công khai, gắn với người mua P01 đã xác minh; mã **CHUNG50** là mã công khai. Khách P02 đã xác minh không sở hữu RIENG50. Chuỗi **ZZZ999** không tồn tại. Nguồn giới hạn xác nhận CHUNG50 đã hết lượt cho đơn mới. Một người chưa đăng nhập thử RIENG50 nhưng chưa có bằng chứng về người mua.

1. Chọn nhóm phản hồi cho P02 nhập RIENG50 và ZZZ999. Có nên nêu sự khác nhau về tồn tại không?
2. Người chưa đăng nhập có được kết luận là “mã không thuộc bạn” không?
3. Với CHUNG50, có thể nói hết lượt không? Có hứa giờ có lượt lại không?
4. Với ` RIENG50 ` và `RIENG 50`, đâu là kết quả chuẩn hóa/định dạng?
5. Nhân viên thấy nguyên nhân nội bộ khác nhau có nghĩa mọi nguyên nhân đều được hiện cho khách không?

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. Dùng nhóm không thể áp dụng cho tài khoản và giỏ hiện tại theo chính sách mã riêng. Không xác nhận RIENG50 tồn tại, thuộc P01 hoặc còn lượt nào, trong khi ZZZ999 không tồn tại. Nội bộ vẫn lưu nguyên nhân riêng để hỗ trợ.
2. Không. Đây là thiếu xác minh chủ thể. Mời đăng nhập để kiểm tra quyền, không hứa đăng nhập sẽ áp thành công.
3. Có thể nói mã công khai đã hết lượt cho đơn mới vì đủ bằng chứng và được phép công bố. Không có dữ kiện bảo đảm tái cấp nên không hứa thời điểm có lượt lại.
4. Chuỗi có khoảng trắng ở hai đầu chuẩn hóa thành RIENG50 rồi đi tiếp đánh giá quyền. Khoảng trắng ở giữa không bị tự xóa nên RIENG 50 không đạt định dạng mẫu.
5. Không. Quyền xem phục vụ hỗ trợ khác với quyền công bố cho khách; cần chọn chi tiết phù hợp với vai trò và chủ thể.

</details>

### Bài 2. Giỏ mất mã trước mua khác với trả hàng sau mua

Hai nhánh độc lập cùng bắt đầu với hai A giá 300.000đ/chiếc và một B giá 400.000đ, đều của S1. Mã giảm cố định 100.000đ khi tiền hàng S1 từ 900.000đ, phân bổ theo tỷ trọng tiền hàng. Phí giao cố định 30.000đ. Không thuế riêng hay nguồn tiền khác. Trả một phần sau mua bảo lưu ưu đãi của hàng giữ lại; phí giao không hoàn; không trả lại lượt mã.

- Nhánh G: khách chưa được nhận đơn, bỏ một A rồi muốn tiếp tục.
- Nhánh O: đơn đã nhận, thu đủ, giao đủ; khách được chấp thuận trả một A; chưa có hoàn trước đó.

1. Tính khoản giảm và tổng mới của G. Khách từng xác nhận tổng có mã thì có được tự thu tổng G mới không?
2. Tính phân bổ giảm và thực trả của từng dòng ở đơn gốc O.
3. Tính nghĩa vụ hoàn một A, phần tiền còn giữ và phép đối chiếu khi hoàn thành công.
4. Sau gửi yêu cầu hoàn nhưng chưa có kết quả, nên thông báo gì?
5. Kết quả hoàn lặp hai lần và khách muốn lấy lại mã được xử lý thế nào theo giả định?

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. G còn 700.000đ hàng S1, dưới ngưỡng 900.000đ nên giảm bằng 0. Tổng mới 730.000đ gồm phí 30.000đ. Dù số này thấp hơn tổng gốc, nó là giỏ/điều kiện mua mới; không tự nhận hoặc thu bằng sự chấp thuận cho bản cũ. Hiển thị thay đổi và lấy lựa chọn tiếp tục phù hợp.
2. Đơn O gốc có hàng 1.000.000đ. Giảm A 60.000đ, B 40.000đ; A thực trả 540.000đ cho hai chiếc, B 360.000đ; cộng phí 30.000đ thành 930.000đ đã thu.
3. Một A được hoàn 270.000đ. Còn một A 270.000đ, B 360.000đ và phí 30.000đ: phần giữ 660.000đ. Hoàn 270.000đ + giữ 660.000đ = thu 930.000đ. Không chạy lại điều kiện mã bằng giỏ còn 700.000đ.
4. Nêu nghĩa vụ/số tiền hoàn 270.000đ đang được xử lý hoặc chờ kết quả, có tham chiếu nếu giao diện cho phép; chưa nói đã hoàn thành công.
5. Một nghĩa vụ và một kết quả thành công chỉ ghi một lần, tổng hoàn không tăng thêm. Chính sách đã nêu không trả lại lượt khi trả một phần nên không tự cấp lại mã.

</details>

### Bài 3. Lượt cuối, phản hồi muộn và ý định gửi lại

Chương trình công khai **CUOI100** còn đúng một lượt, quỹ 100.000đ. Hai người K1 và K2 đều có giỏ hai dòng A hai chiếc x 300.000đ và B một chiếc x 400.000đ; mã giảm 100.000đ trên tiền hàng đủ điều kiện từ 900.000đ. Phí giao 30.000đ, không thuế riêng. Tồn A khả dụng chỉ còn hai, B đủ. Hai bên chỉ xem trước, chưa giữ lượt/tồn. K1 gửi R1 và được nhận D1 với đúng hai A, một B, lượt mã và tổng 930.000đ. Phản hồi D1 tới K1 bị mất. K2 gửi ý định R2 sau đó. Cùng lúc, ở một ca giao diện riêng, K1 đã bỏ mã X rồi chọn Y nhưng phản hồi cũ của X mới tới.

1. R2 được phép tạo thêm D2 cùng mã và cùng lượng A không? Phản hồi cần tránh hành động gì?
2. K1 gửi lại R1 cùng nội dung sau khi chương trình hết lượt: trả D1 hay báo mã hết lượt?
3. Nếu R1 gửi lại với ba A thì có dùng quyền của D1 cho phần tăng không?
4. Khi chưa tìm được kết quả R1 đáng tin cậy, nên hướng khách tạo một ý định mới hay kiểm tra cùng ý định?
5. Kết quả X tới muộn có được phục hồi X và tổng cũ không?
6. Nếu sau giao đủ, D1 được chấp thuận trả một A theo chính sách bảo lưu và không hoàn phí, số tiền nào là căn cứ? Giả định chưa có hoàn trước đó và không khôi phục lượt khi trả một phần.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. Không. D1 đã chiếm lượt cuối và hai A cuối. R2 phải nhận kết quả hiện hành phù hợp quyền công bố, không tự tạo D2, không giữ âm tài nguyên và không thu theo tổng không mã khi khách chưa xác nhận thay đổi. Nếu có giữ tạm trung gian thì phải kết thúc/bù đúng một lần theo chính sách.
2. Trả D1 với tình trạng hiện tại phù hợp. R1 là cùng giao dịch đã nhận, không phải một lượt mới cần có suất còn lại.
3. Không. Nội dung khác tạo xung đột; không tăng giữ, lượng đơn, quyền mã hoặc tiền của D1 bằng mã yêu cầu cũ.
4. Kiểm tra/nối cùng ý định. Chưa biết kết quả không chứng minh chưa có đơn; tạo mới có nguy cơ nhân cam kết hoặc tiền.
5. Không. Phản hồi X không còn thuộc lựa chọn mã hiện tại. Giữ Y và bản tính hiện hành, không phục hồi giảm hay chi tiết quyền của X.
6. Dùng phân bổ lịch sử: giảm A 60.000đ, B 40.000đ; thực trả mỗi A 270.000đ. Quyền hoàn một A 270.000đ, phần giữ gồm một A, B và phí bằng 660.000đ. Không dùng giá mới hay xét lại ngưỡng; chỉ ghi đã hoàn sau kết quả thành công, không khôi phục lượt.

</details>

### Bài 4. Bàn giao phản hồi cho một mã cá nhân qua toàn bộ đơn

Một cửa hàng có mã riêng **RIENG80**, chỉ cấp cho người mua M11 đã xác minh, không chuyển nhượng, một lượt. Còn đúng một lượt toàn chương trình và quỹ giảm 80.000đ. Mã giảm cố định 80.000đ cho hàng S7 từ 800.000đ, phân bổ theo tiền hàng; không cộng mã khác. Giỏ v4 của M11 có hai A giá 250.000đ/chiếc và một B giá 500.000đ, đều thuộc S7. Tồn khả dụng đúng hai A và một B. Phí giao 20.000đ không giảm, không hoàn; không thuế riêng, toàn bộ trả qua một nguồn thẻ. Xem trước không giữ. Nhận quyền mới trước 11:00; đơn được nhận đúng hạn giữ quyền trả tiền đến trước 11:10.

M11 gửi W1 lúc 10:59, điểm nhận xác minh và giữ đủ quyền, nhận đơn E1 nhưng phản hồi bị mất. W1 cùng nội dung được gửi lại lúc 11:02; bằng chứng thu đủ tiền có lúc 11:05. Sau giao đủ, M11 được chấp thuận trả B, chưa có hoàn trước; chính sách bảo lưu giảm phần giữ lại và không khôi phục lượt khi trả một phần. M22 đã xác minh nhưng không sở hữu mã. Một ca giao diện độc lập có phản hồi v4/M11 đến sau khi đã chuyển sang M22 và giỏ mới.

1. Viết phản hồi công khai cho M22 nhập RIENG80 và một chuỗi đúng định dạng không tồn tại, cùng nguyên nhân nội bộ cần phân biệt.
2. Tính phân bổ giảm, tiền thực trả mỗi A, tiền B và tổng E1. Nêu mức cam kết trước và sau nhận đơn.
3. Viết đầu ra cho W1 gửi lại lúc 11:02 và kết quả thu lúc 11:05; có xét hết lượt như giao dịch mới hay truy thu ưu đãi không?
4. Viết đầu ra cho phản hồi cũ v4/M11 đến trong ngữ cảnh M22; chỉ rõ tiền và chi tiết quyền có được cập nhật không.
5. Tính hoàn B, phần tiền còn giữ và phép đối chiếu; viết hai thông báo riêng cho đang xử lý và hoàn thành công, nêu cách xử lý kết quả lặp.
6. Lập ít nhất ba tiêu chí Given–When–Then cho quyền công bố, chống dùng lặp và hoàn tiền. Nêu bằng chứng cần lưu mà khách M22 không được xem.

<details>
<summary>Hướng tự đối chiếu bài 4</summary>

1. Hai ca của M22 dùng cùng nhóm “Không thể áp dụng mã này cho tài khoản và giỏ hiện tại”, không nêu M11, lượt hoặc E1. Nội bộ phân biệt không thuộc chủ thể với không nhận diện được quyền để hỗ trợ có căn cứ; khác nguyên nhân không cho phép tiết lộ khác nhau.
2. Tiền A là 500.000đ và B 500.000đ, tổng 1.000.000đ; mỗi dòng nhận giảm 40.000đ. A thực trả 460.000đ cho hai chiếc, tức 230.000đ/chiếc; B thực trả 460.000đ. Hàng thực trả 920.000đ cộng phí 20.000đ thành 940.000đ. Xem trước chưa giữ; sau nhận E1 mới có bằng chứng gắn một lượt, quỹ 80.000đ, hai A và một B.
3. W1 cùng nội dung trả E1, không tạo đơn hay xin lượt mới. Thu được xác nhận lúc 11:05 nằm trong hạn trước 11:10 nên E1 giữ tổng 940.000đ, không truy thu 80.000đ vì giờ nhận quyền mới đã đóng. Không trừ lượt/quỹ lần nữa và không thu thêm khi phản hồi lặp.
4. Loại kết quả khỏi trạng thái hiện hành vì sai chủ thể và phiên bản. Không cập nhật khoản giảm, tổng hoặc chi tiết quyền của M11 sang M22; đánh giá lại ngữ cảnh M22 nếu cần. Không lấy thông điệp cũ làm lời giải thích cho giỏ mới.
5. Quyền hoàn B bằng thực trả lịch sử 460.000đ. Còn giữ A 460.000đ và phí 20.000đ, tổng 480.000đ; 460.000đ hoàn + 480.000đ giữ = 940.000đ thu. Có thể nói “Đang xử lý hoàn 460.000đ cho sản phẩm B” khi mới yêu cầu, rồi “Đã hoàn 460.000đ” sau bằng chứng thành công. Một kết quả lặp không làm tổng hoàn thành 920.000đ; trả B không cấp lại lượt RIENG80 theo chính sách.
6. Ví dụ: **Given** M22 không sở hữu mã, **When** thử mã riêng và chuỗi không tồn tại, **Then** cùng nhóm phản hồi, không lộ E1. **Given** E1 đã nhận W1, **When** gửi lại cùng nội dung, **Then** trả E1 và không tăng cam kết. **Given** B được chấp thuận trả, **When** kết quả hoàn thành công đến hai lần, **Then** tổng hoàn chỉ 460.000đ. Lưu chủ thể/phiên bản giỏ, nội dung W1, quyết định nhận, phân bổ E1 và nghĩa vụ/kết quả hoàn để chứng minh từng tiêu chí; M22 không được thấy hồ sơ E1 của M11.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chuỗi đúng định dạng” không chứng minh người nhập được quyền biết mã có thật?
2. Giới hạn toàn chiến dịch còn lượt nhưng giới hạn của khách bằng không thì có được thông báo “mã vẫn dùng được” không?
3. Vì sao hạn giữ dự kiến không phải lời hứa rằng người đang chờ sẽ được cấp lượt?
4. Khi mã bị loại nhưng tổng cuối không đổi do một ưu đãi khác, vì sao vẫn cần kiểm tra sự chấp thuận của khách?
5. Khác biệt giữa “đang kiểm tra kết quả lần đặt” và “mã hết lượt cho lần mua mới” quyết định hành động tiếp theo thế nào?
6. Một thông báo đúng bằng chữ trên màn hình có thể còn thiếu gì khi người dùng không nhìn thấy thay đổi động?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Định dạng chỉ kiểm tra quy tắc chuỗi công khai; quyền biết và dùng phụ thuộc chủ thể đã xác minh cùng chính sách công bố. Tiết lộ tồn tại mã riêng chỉ từ chuỗi đúng có thể làm lộ quyền của người khác.
2. Không. Mọi giới hạn bắt buộc phải cùng đạt. Phản hồi cho chính khách đã xác minh có thể giải thích hết lượt cá nhân, nhưng không dùng số lượt toàn chiến dịch để hứa một giao dịch không được nhận.
3. Quyền có thể chuyển thành đã dùng nếu đơn thanh toán thành công; giải phóng cũng có thể còn chờ phân xử. Ngay cả khi giải phóng, chương trình có thể đã đóng hoặc người khác nhận trước, nên không hứa kết quả chưa được cam kết.
4. Tổng không đổi không chứng minh quyền không đổi. Một lượt cá nhân, nguồn ưu đãi hoặc quyền hoàn khác có thể bị tiêu dùng; không tự thay mã chỉ để giữ con số cuối mà bỏ qua lựa chọn đã xác nhận.
5. Kết quả lần đặt chưa rõ cần truy cùng ý định để tránh nhân đơn/tiền; kết luận hết lượt mới chỉ áp cho một lần dùng mới có bằng chứng đủ chắc. Dùng nhầm hành động tạo ý định mới có thể nhân cam kết đã tồn tại.
6. Cần kiểm tra công nghệ hỗ trợ có nhận diện được ô lỗi và nhận thông báo trạng thái khi không chuyển tiêu điểm hay ngữ cảnh. Đồng thời thông báo được đọc phải thuộc ngữ cảnh hiện hành, không là kết quả cũ của tài khoản hoặc mã trước.

</details>

## Checklist nghiệm thu

- [ ] Có hợp đồng chuẩn hóa cụ thể; ca khoảng trắng đầu/cuối và khoảng trắng giữa cho kết quả đúng, không tự thay thành mã khác.
- [ ] Phân biệt sai định dạng, chưa xác minh, không thuộc khách, hết lượt, đang giữ và chưa kiểm tra được bằng bằng chứng nội bộ.
- [ ] Ma trận công bố chặn tên chủ mã, lịch sử, đơn và lượt riêng đối với người không có quyền; đã thử cả mã có thật lẫn không tồn tại.
- [ ] Mỗi nhóm phản hồi có hành động hữu ích và không hứa đăng nhập, hủy đơn hoặc thử lại sẽ chắc chắn có quyền.
- [ ] Thông điệp, phân bổ giảm và tổng xác nhận dùng cùng chủ thể, phiên bản giỏ và lựa chọn mã; phản hồi cũ không ghi đè.
- [ ] Mất mã trước nhận đơn làm bỏ giảm đúng dòng và tính lại tổng; không tự nhận/thu bằng tổng mới chưa được khách chọn.
- [ ] Ca hai yêu cầu tranh lượt/tồn cuối không cam kết quá giới hạn; quyền giữ trung gian có kết quả kết thúc/bù hoặc trạng thái chờ rõ ràng.
- [ ] Cùng ý định/cùng nội dung trả đúng kết quả cũ; cùng ý định/khác nội dung không tăng hàng, lượt hay tiền của đơn.
- [ ] Đơn đã nhận được hiển thị theo cam kết lịch sử; hết giờ nhận mới không tự xóa quyền trả tiền còn hiệu lực của đơn đó.
- [ ] Hoàn một phần bám dòng/lượng và phân bổ lịch sử; đã đối chiếu thu, hoàn và phần giữ, chặn ghi nhận lặp và tách khôi phục lượt.
- [ ] Ca thu muộn sau kết thúc ghi nhận tiền thực cùng nghĩa vụ hoàn riêng; không tự phục hồi đơn hoặc nói đã hoàn khi mới yêu cầu.
- [ ] Thử bàn phím và trình đọc màn hình nhận được ô cần sửa, trạng thái hiện hành và thay đổi tổng; không chỉ dùng màu hay đọc lại phản hồi đã lỗi thời.

## 11. Kết luận và gói bàn giao

Một phản hồi đúng về mã ưu đãi cần bảo vệ cả quyết định quyền, thông tin của người khác và số tiền khách đang xác nhận. “Sai mã”, “không thuộc khách”, “hết lượt”, “đang giữ” và “chưa kiểm tra được” có thể cần các câu công khai khác nhau hoặc được gộp có chủ đích, nhưng không được bị gộp mù trong mô hình nghiệp vụ.

Gói bàn giao của bài nên có: hợp đồng chuẩn hóa chuỗi; mô hình kết luận và mức cam kết; ma trận quyền công bố; bảng lựa chọn lý do/thông điệp/hành động; quy tắc phiên bản giỏ và mã; tiền từng dòng và tổng khi mất mã; đường nối lại ý định cũ; chính sách khôi phục lượt tách khỏi hoàn tiền; cùng bộ bằng chứng cho ca chủ thể sai, lượt cuối và trả một phần. Khi các phần đó thống nhất, câu báo lỗi ngắn trên giao diện mới thực sự có ý nghĩa và không làm sai quyền lợi của khách.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khả năng cấu hình ưu đãi và yêu cầu trình bày phản hồi; chúng không thay thế chính sách nghiệp vụ của cửa hàng Mộc. Chuẩn hóa chuỗi, cơ chế giữ, thời điểm nhận quyền, phân bổ và khôi phục lượt trong các ca là giả định được nêu riêng trong bài, không phải mặc định chung của các nền tảng.

1. [Shopify Help Center — Discount codes](https://help.shopify.com/en/manual/discounts/discount-methods/discount-codes): Tra cứu các trục ngày hiệu lực, số lần dùng, mức tiền tối thiểu, tập hàng và kết hợp ưu đãi để tránh gộp mọi từ chối thành lỗi nhập mã.
2. [Stripe Docs — Add discounts, Full page](https://docs.stripe.com/payments/checkout/discounts?ui=full-page): Tra cứu phân biệt coupon và promotion code, giới hạn khách đủ điều kiện, mức tiền tối thiểu, thời hạn và giới hạn lượt ở các phạm vi khác nhau.
3. [W3C WAI — Understanding WCAG 2.2 SC 3.3.1: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html): Tra cứu yêu cầu nhận diện mục nhập sai và mô tả lỗi bằng chữ; dùng cho ô nhập mã sai định dạng, không suy lỗi quyền thành lỗi nhập.
4. [W3C WAI — Understanding WCAG 2.2 SC 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): Tra cứu cách thông báo trạng thái động được công nghệ hỗ trợ nhận biết khi không đổi ngữ cảnh, dùng cho trạng thái kiểm mã và kết quả cập nhật tổng.
