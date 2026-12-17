# Xác định hành vi khi không có kết quả hoặc bộ lọc loại hết sản phẩm

> **Trọng tâm:** Đặc tả trạng thái tìm kiếm rỗng và hành động phục hồi mà không làm sai điều kiện mua của khách. **Nguyên tắc cốt lõi:** Chỉ kết luận bằng không khi đã xét đúng phạm vi và đủ dữ kiện; mọi thay đổi bộ lọc, cam kết tồn và quyền lợi tiền phải có quyết định đúng giai đoạn.

## Mục tiêu học tập

- Phân biệt tập rỗng thực với lỗi, thiếu ngữ cảnh, điều kiện không hợp lệ và dữ liệu chưa đầy đủ.
- Thiết kế thông điệp và phương án phục hồi ghi rõ điều kiện thay đổi, điều kiện giữ lại và đơn vị đếm.
- Kiểm chứng hội điều kiện trên cùng biến thể, quyền công bố và tính hợp lệ của số đếm phục hồi.
- Xử lý phản hồi đảo thứ tự và chuyển từ trang kết quả cũ sang yêu cầu hiện hành mà không tạo kết luận giả.
- Đối chiếu giữ tồn, gửi lại yêu cầu và hoàn một phần sau khi khách chủ động phục hồi rồi đặt hàng.

Một trang tìm kiếm trống không phải lúc nào cũng nói rằng cửa hàng không có món khách cần. Khách có thể gõ một mã không tồn tại, chọn các bộ lọc không cùng thỏa trên một biến thể, tìm đúng lúc dữ liệu đang được cập nhật hoặc gặp lỗi truy vấn. Cách xử lý các tình huống này quyết định khách có hiểu điều gì xảy ra, có tìm được lựa chọn phù hợp và có mua đúng điều mình đã đồng ý hay không.

Bài học tập trung vào đặc tả hành vi nghiệp vụ khi tập kết quả bằng không. Đầu ra là cách phân loại trạng thái, giải thích đúng phạm vi, giữ lại ý định mua, đề xuất bước tiếp theo và kiểm chứng tác động tới giỏ hàng. Không biến bài toán thành việc chọn công nghệ tìm kiếm, cũng không lặp lại phương pháp BA tổng quát.

## 1. “Không có kết quả” là một kết luận có điều kiện

### 1.1. Kết luận phải gắn với lần tìm cụ thể

Không nên đặc tả một thông điệp duy nhất “Không có sản phẩm” cho mọi màn hình trống. Một kết luận có nghĩa cần trả lời được:

- Đang tìm trong ngành hàng, gian hàng hoặc kênh bán nào?
- Từ khóa và bộ lọc nào thực sự đã được áp dụng?
- Đơn vị đối chiếu là sản phẩm hay biến thể có thể mua?
- Địa chỉ, số lượng và điều kiện người mua nào đã biết?
- Dữ liệu có được xử lý thành công và đủ để kết luận không?

Ví dụ, “Chưa có giày chạy bộ màu đen, cỡ 39, giá không quá 650.000đ có thể mua cho địa chỉ đã chọn” hẹp và chính xác hơn “Cửa hàng hết giày”. Thông điệp ngắn trên giao diện có thể chỉ nói “Chưa có sản phẩm phù hợp”, nhưng phần điều kiện đang áp dụng và bước tiếp theo phải giúp khách hiểu kết luận này.

Kết quả bằng không ở một lần tìm không chứng minh toàn bộ kho bằng không, không chứng minh mặt hàng vĩnh viễn ngừng bán và không chứng minh mọi địa chỉ khác cũng không mua được.

### 1.2. Tách các trạng thái nhìn giống nhau

| Trạng thái | Điều đã biết | Hành vi phù hợp |
|---|---|---|
| Chưa bắt đầu tìm | Chưa có yêu cầu đủ điều kiện thực hiện | Gợi ý cách tìm hoặc hiển thị nội dung khám phá; không báo tìm thất bại |
| Đang xử lý | Chưa có kết quả cuối của yêu cầu hiện hành | Báo đang tải theo ngữ cảnh; không kết luận bằng không |
| Tìm thành công, không khớp | Đã xử lý đủ điều kiện hiện hành, số kết quả bằng không | Giữ truy vấn, giải thích phạm vi và đề xuất hành động có kiểm chứng |
| Không đủ ngữ cảnh | Thiếu dữ kiện cần để xét một điều kiện, như nơi nhận | Yêu cầu bổ sung dữ kiện; không tự kết luận không phục vụ |
| Bộ lọc không hợp lệ | Giá tối thiểu lớn hơn tối đa hoặc giá trị không còn được hỗ trợ | Chỉ rõ điều kiện cần sửa; không mô tả như danh mục không có hàng |
| Lỗi hoặc hết thời gian chờ | Không có bằng chứng xử lý thành công | Thông báo chưa kiểm tra được, cho thử lại; không gắn nhãn “hết hàng” |
| Kết quả chỉ là một phần | Chưa kiểm tra đủ phạm vi đã hứa | Nêu hạn chế hoặc chưa cho kết luận bằng không; không dùng số 0 như kết quả đầy đủ |

Một yêu cầu không hợp lệ không trở thành hợp lệ bằng cách âm thầm đảo hai giá trị giá. Một lỗi dịch vụ cũng không được “chữa” bằng cách hiển thị hàng tài trợ như thể đã khớp yêu cầu.

## 2. Xác định tập được phép tìm trước khi giải thích tập rỗng

### 2.1. Ba lớp điều kiện khác nhau

Để tránh đề xuất không phù hợp, phân biệt ba lớp:

1. **Phạm vi bắt buộc của cửa hàng:** hàng được công bố cho đúng đối tượng, kênh, thị trường; các chặn bắt buộc đang có hiệu lực. Khách không thể bỏ lớp này bằng nút xóa bộ lọc.
2. **Điều kiện khách chọn:** từ khóa, màu, cỡ, giá, thương hiệu, cách sắp xếp. Một số điều kiện là nhu cầu bắt buộc của khách, dù giao diện vẫn có thể cho họ chủ động đổi.
3. **Ngữ cảnh và khả năng giao dịch:** số lượng muốn mua, địa chỉ, điều kiện giao, tồn khả dụng, quyền hưởng giá hoặc ưu đãi. Chỉ được dùng kết luận đã có dữ kiện và đúng thời điểm xét.

Danh sách sản phẩm hiển thị để khám phá có thể bao gồm hàng hết tồn theo chính sách công bố của cửa hàng. Nhưng nếu khách đang chọn “có thể mua ngay”, tập dùng để đếm và gợi ý phải tuân điều kiện đó. Không thay đổi định nghĩa giữa tiêu đề kết quả và thông điệp trống.

Sản phẩm bị ẩn do chưa được công bố không được xuất hiện trong gợi ý, số đếm, tên bộ lọc hoặc thông báo “có một món bị ẩn”. Một dòng không phục vụ địa chỉ hiện tại cũng không trở thành có thể mua chỉ vì khách bấm “xem tất cả”.

### 2.2. Kiểm tra trên cùng một biến thể

Giả sử một mẫu giày có biến thể đen cỡ 38 và trắng cỡ 39. Sản phẩm cha có cả thuộc tính “đen” và “39”, nhưng không có biến thể đen cỡ 39. Truy vấn kết hợp hai điều kiện phải rỗng đối với mẫu này nếu ý nghĩa là mua một đôi thỏa cả hai.

Nếu hệ thống ghép thuộc tính ở cấp sản phẩm cha để lấp chỗ trống, khách sẽ thấy kết quả không mua được. Đặc tả cần nói rõ:

- Các điều kiện màu, cỡ, giá và khả dụng cùng áp dụng trên một biến thể thật.
- Sau khi tìm được các biến thể khớp mới gom thành thẻ sản phẩm nếu cần.
- Giá, ảnh và lựa chọn mở chi tiết phải bám một biến thể khớp; không lấy giá rẻ nhất của biến thể không thỏa điều kiện.
- Số đếm “sản phẩm” và số đếm “biến thể” phải dùng nhãn riêng, không đổi đơn vị khi giải thích.

### 2.3. Số lượng và giá có thể làm tập trở thành rỗng

Một biến thể còn một đôi không thỏa điều kiện mua hai đôi. Giá hiển thị cho hội viên cũng không phải giá chắc chắn của khách chưa đủ quyền. Nếu bộ lọc là “tổng tiền hàng không quá 1.000.000đ cho hai sản phẩm”, việc so sánh với đơn giá không trả lời đúng nhu cầu.

Đặc tả cần chốt đối tượng của bộ lọc giá: đơn giá biến thể, tổng tiền hàng theo số lượng, hay tổng phải trả gồm phí đã biết. Nếu phí giao chưa xác định, không tuyên bố ngân sách toàn đơn đã đạt. Khi một mã giảm chưa đủ ngưỡng hoặc chưa đủ quyền, không dùng giá sau mã để khẳng định có kết quả nằm trong ngân sách.

## 3. Lưu “hợp đồng tìm kiếm” của từng lần yêu cầu

Một trạng thái rỗng cần gắn với các dữ kiện có thể tái hiện. Có thể mô tả hồ sơ nghiệp vụ như sau, không bắt buộc đây là cấu trúc kỹ thuật triển khai:

| Nhóm | Nội dung cần biết |
|---|---|
| Yêu cầu của khách | Chuỗi đã nhập, từ khóa đã áp dụng, bộ lọc đã chọn và số lượng |
| Phạm vi | Ngành hàng, gian hàng, kênh hoặc thị trường hiện hành |
| Ngữ cảnh | Địa chỉ đã chọn hoặc trạng thái chưa chọn, quyền khách hàng cần dùng |
| Cách hiểu | Quy tắc AND/OR, cấp sản phẩm/biến thể, đơn vị tiền và biên so sánh |
| Kết quả xử lý | Thành công/không đủ ngữ cảnh/lỗi, số kết quả và đơn vị đếm |
| Độ mới | Phiên bản yêu cầu và thời điểm đánh giá phù hợp với chính sách |
| Bước phục hồi | Điều kiện nào sẽ đổi, điều kiện nào giữ nguyên, tác động dự kiến |

Cần tách chuỗi khách gõ khỏi chuỗi hệ thống đã áp dụng. Nếu khách gõ sai tên và cửa hàng đưa gợi ý sửa, nhãn “Kết quả cho …” chỉ được đổi khi chính sách sửa đã được thông báo rõ. Với mã SKU chính xác, mặc định không đổi thành mã gần giống rồi coi là cùng một món.

Khi khách bấm quay lại hoặc mở đường dẫn đã lưu, giao diện nên khôi phục điều kiện có thể khôi phục, rồi xét lại tính hợp lệ hiện tại. Giá trị bộ lọc đã bị bỏ không được âm thầm biến thành “không chọn”. Cần chỉ rõ giá trị không còn dùng được và cách sửa mà không làm mất các điều kiện còn hợp lệ.

## 4. Chẩn đoán nguyên nhân ở mức có bằng chứng

### 4.1. Không suy nguyên nhân từ số 0 đơn độc

Kết quả rỗng có thể do từ khóa không khớp, một bộ lọc quá hẹp, nhiều bộ lọc xung đột hoặc các mặt hàng khớp đã không còn mua được. Chỉ có số 0 thì chưa đủ nói “do màu đen”.

Có thể kiểm tra có kiểm soát các tập đối chiếu trong cùng phạm vi được phép công bố:

- Giữ điều kiện bắt buộc và từ khóa, tạm bỏ các bộ lọc khách chọn để biết có hàng khớp nền không.
- Giữ các điều kiện khác, xét từng bộ lọc được phép thay đổi để biết bỏ riêng nó có tạo kết quả không.
- Kiểm tra các điều kiện thiếu dữ kiện hoặc không hợp lệ trước khi kết luận về danh mục.
- Không dùng kết quả đối chiếu này để tự thay yêu cầu hiện hành của khách.

Phép đối chiếu là cơ sở cho đề xuất, không phải quyền mở rộng tìm kiếm không giới hạn. Nếu chi phí hoặc dữ liệu chỉ cho biết chung rằng không có tổ hợp phù hợp, thông điệp trung thực “Thử thay đổi một điều kiện” tốt hơn một giải thích sai có vẻ chính xác.

### 4.2. Nhiều bộ lọc có thể cùng cần thay đổi

Giả sử toàn bộ hàng màu đen đều ngoài ngân sách, còn toàn bộ hàng trong ngân sách đều không có cỡ khách cần. Bỏ riêng một bộ lọc có thể vẫn bằng không. Khi đó không được hứa “xóa bộ lọc này sẽ có hàng”.

Một đề xuất thay đổi hai điều kiện phải nêu cả hai: “Bỏ yêu cầu màu đen và nâng trần giá lên 700.000đ”. Không dùng một nút mơ hồ “Tìm rộng hơn” để bỏ thêm cỡ hoặc chuyển ngành hàng ngoài ý muốn.

Điều kiện liên quan sức khỏe, an toàn, khả năng tương thích hoặc vừa vặn không nên là phương án nới mặc định chỉ vì tạo nhiều kết quả. Với cỡ giày, việc có đôi cỡ khác không có nghĩa là đôi đó phù hợp. Hệ thống có thể cho khách tự sửa bộ lọc cỡ, nhưng không khẳng định cỡ khác là thay thế tương đương.

### 4.3. “Không có hàng” và “chưa có dữ liệu” phải khác nhau

Nếu thuộc tính độ rộng chân chưa được khai báo, không thể kết luận sản phẩm không phù hợp chân bè. Đồng thời cũng không thể đưa vào tập “đã xác nhận phù hợp”. Tùy chính sách, có thể có nhóm riêng “cần kiểm tra thêm”, nhưng phải tách khỏi kết quả đáp ứng đủ điều kiện.

Tương tự, chưa biết nơi nhận không đồng nghĩa không giao được. Khi địa chỉ là dữ kiện bắt buộc để kết luận, yêu cầu khách chọn địa chỉ hoặc nói rõ hiện chỉ xét các điều kiện sản phẩm. Không tự dùng địa chỉ gần đúng rồi trình bày như cam kết giao hàng.

## 5. Thiết kế hành động phục hồi có thể dự đoán

### 5.1. Giữ nguyên những gì khách đã nhập

Màn hình rỗng cần giữ ô tìm, từ khóa và các bộ lọc đang áp dụng. Các thẻ điều kiện cho phép bỏ riêng từng điều kiện là một cách tốt để khách hiểu mình sẽ thay đổi điều gì. Xóa toàn bộ chỉ nên là một hành động riêng, có tên đúng phạm vi.

Nút “Xóa bộ lọc” không được tự xóa từ khóa nếu định nghĩa bộ lọc không bao gồm từ khóa. Nút “Tìm lại từ đầu” có thể xóa cả hai, nhưng cần mô tả đúng. Cả hai không xóa địa chỉ hoặc đổi tài khoản một cách ngầm định. Phạm vi công bố và chặn bắt buộc vẫn còn hiệu lực.

Nếu đang ở trang thứ năm rồi thay bộ lọc, cần bắt đầu lại vị trí kết quả thích hợp của tập mới. Không hiển thị màn hình rỗng chỉ vì giữ số trang ngoài phạm vi, trong khi trang đầu vẫn có hàng.

### 5.2. Bảng hành động gợi ý

| Tình huống đã kiểm chứng | Hành động | Điều phải giữ rõ |
|---|---|---|
| Bỏ một thương hiệu tạo kết quả | “Xem các thương hiệu khác” | Loại riêng bộ lọc thương hiệu; giữ cỡ, giá và ngữ cảnh |
| Nâng trần giá tới một mức cụ thể tạo kết quả | “Xem lựa chọn đến 700.000đ” | Nêu trần mới trước khi áp dụng; không tự thêm vào giỏ |
| Tên có gợi ý chính tả hợp lý | Hiển thị gợi ý truy vấn | Phân biệt chuỗi gốc với chuỗi được đề xuất |
| Mã chính xác không tồn tại trong phạm vi công bố | Cho sửa mã hoặc tìm theo tên | Không gắn nhãn mã gần giống là đúng mã |
| Từ khóa và ngành hàng không khớp | Cho khách đổi phạm vi rõ ràng | Không đổi sang ngành khác khi khách chưa chọn |
| Hàng khớp đang hết tồn nhưng được phép công bố | Cho xem trạng thái hoặc đăng ký nhận tin nếu có chức năng | Không nói chắc ngày về hàng; việc đăng ký là lựa chọn riêng |
| Thiếu địa chỉ để xét mua | Cho bổ sung địa chỉ | Không tự khẳng định không giao được |
| Truy vấn lỗi | Cho thử lại đúng yêu cầu | Không xóa điều kiện để che lỗi |

Đề xuất có số đếm phải ghi đúng đơn vị và điều kiện đối chiếu. Nếu số đếm chưa được cập nhật theo lần tìm hiện tại, có thể bỏ số đếm hoặc nêu đang kiểm tra; không dùng số cũ để tạo kỳ vọng sai.

### 5.3. Tách kết quả chính khỏi nội dung khám phá

Có thể đưa danh mục phổ biến, hàng gần nhu cầu hoặc nội dung hướng dẫn bên dưới trạng thái rỗng. Nhưng nhãn phải làm rõ đây không phải kết quả thỏa bộ điều kiện hiện hành. Mỗi lựa chọn gần đúng cần nêu khác biệt quan trọng: khác màu, cao hơn ngân sách hoặc chưa xác nhận hạn nhận.

Sản phẩm tài trợ không được lấp vào số đếm “0 sản phẩm phù hợp” và khiến trang trông như truy vấn đã thành công. Quyền xem, quyền mua và các chặn bắt buộc vẫn áp dụng cho nội dung khám phá. Không đề xuất qua gian hàng khác nếu phạm vi đó chưa được cho phép hoặc không giải thích sự thay đổi.

## 6. Số đếm bộ lọc phải có ngữ nghĩa nhất quán

Một bộ lọc có thể hiện số lượng theo hai cách hợp lệ, nhưng không được trộn:

- **Số đếm trong tập hiện hành:** có bao nhiêu kết quả hiện tại mang giá trị đó. Khi tập hiện hành bằng không, mọi giá trị đều có thể bằng không.
- **Số đếm nếu thay riêng bộ lọc này:** giữ các nhóm điều kiện khác, bỏ lựa chọn hiện tại của nhóm đang xét rồi đếm theo từng giá trị. Cách này giúp khách biết chuyển sang giá trị nào có thể phục hồi kết quả.

Nếu các lựa chọn trong một nhóm dùng OR, nhấp thêm “trắng” khi đã chọn “đen” có thể mở rộng màu. Nếu nhóm dùng AND, hành động đó có ý nghĩa khác và có thể không thực tế cho thuộc tính một giá trị. Bài đặc tả cần chốt chính sách thay giá trị hay thêm giá trị, không để bộ phận phát triển tự suy đoán từ hình dạng hộp chọn.

Với số đếm phục hồi, cần ghi rõ đang **thay** màu đen bằng trắng hay **thêm** trắng vào tập đen hoặc trắng. Hai cách có thể cho cùng số đếm ở một bộ dữ liệu nhưng khác kết quả khi hàng màu đen xuất hiện trở lại.

Một giá trị đang được chọn mà có số đếm 0 vẫn phải thấy được và bỏ được. Nếu tự ẩn toàn bộ lựa chọn 0, khách có thể không còn cách hiểu tại sao danh sách trống. Các giá trị chưa chọn bằng 0 có thể bị vô hiệu hóa theo thiết kế, nhưng không được dùng trạng thái đó để chặn khách tháo lựa chọn hiện tại.

## 7. Sản phẩm mẫu: phục hồi tìm giày từ tập rỗng tới sau mua

### 7.1. Dữ kiện và quy ước

Cửa hàng phục vụ khách đang chọn địa chỉ Hà Nội, mua một đôi giày chạy bộ nữ. Phạm vi là gian hàng chính thức hiện tại. Giá dưới đây là giá tiền hàng một đôi khách này được dùng, chưa có phí giao hoặc ưu đãi có điều kiện. Cửa hàng đang bật “có thể mua ngay”; điều kiện này yêu cầu đủ tồn khả dụng cho số lượng và phục vụ địa chỉ đã chọn.

| Biến thể | Sản phẩm | Màu | Cỡ | Giá tiền hàng | Tồn khả dụng | Điều kiện công bố/phục vụ |
|---|---|---|---|---:|---:|---|
| S1 | RUN-01 | Đen | 38 | 600.000đ | 1 | Công khai, phục vụ Hà Nội |
| S2 | RUN-01 | Trắng | 39 | 620.000đ | 3 | Công khai, phục vụ Hà Nội |
| S3 | RUN-02 | Đen | 39 | 700.000đ | 1 | Công khai, phục vụ Hà Nội |
| S4 | RUN-03 | Đen | 39 | 900.000đ | 2 | Công khai, phục vụ Hà Nội |
| S5 | RUN-04 | Đen | 39 | 650.000đ | 0 | Công khai, được xem nhưng chưa mua ngay |
| S6 | RUN-05 | Đen | 39 | 550.000đ | 2 | Chưa công bố cho khách này |
| S7 | RUN-06 | Đen | 39 | 580.000đ | 3 | Không phục vụ địa chỉ Hà Nội |

Bảng là dữ liệu nội bộ của bài tập. Giao diện công khai không được để lộ S6 hoặc dùng S6 trong bất kỳ số đếm nào gửi cho khách. S7 không thuộc kết quả có thể mua theo địa chỉ hiện hành. S5 chỉ được xuất hiện ở một nhóm xem hàng hết tồn tách biệt nếu khách chủ động đổi chế độ; không nằm trong số đếm mua ngay.

Khách nhập nhu cầu giày chạy bộ, chọn màu đen, cỡ 39 và trần giá 650.000đ, bao gồm đúng giá bằng trần. Các điều kiện phải cùng đúng trên một biến thể. Số kết quả chính được đếm theo sản phẩm; với dữ liệu này, mỗi phương án dưới đây có thể nêu thêm SKU khớp để tránh nhập nhằng.

### 7.2. Giải thích vì sao bằng không

Tập biến thể có thể mua ngay trước khi áp dụng màu, cỡ và giá là S1, S2, S3, S4. Trong đó:

- S1 đúng màu và giá nhưng sai cỡ.
- S2 đúng cỡ và giá nhưng sai màu.
- S3 đúng màu và cỡ nhưng vượt trần 50.000đ.
- S4 đúng màu và cỡ nhưng vượt trần 250.000đ.

RUN-01 không được coi là khớp chỉ vì S1 có màu đen và S2 có cỡ 39. Không có biến thể nào thỏa cả ba điều kiện. S5 có giá đúng bằng trần nhưng tồn bằng không; S6 và S7 không được dùng để làm tập có thể mua trông có hàng.

Thông điệp có thể là: “Chưa có giày phù hợp với các điều kiện đã chọn. Bạn có thể đổi màu hoặc xem mức giá cao hơn.” Bên cạnh đó vẫn hiển thị các thẻ “Đen”, “Cỡ 39”, “Đến 650.000đ”, “Có thể mua ngay” và địa chỉ đang dùng. Không nói “không còn cỡ 39” vì S2, S3 và S4 chứng minh phát biểu đó quá rộng.

### 7.3. Các phương án phục hồi và số đếm

Mỗi dòng dưới đây là phép đối chiếu độc lập, không cộng dồn thay đổi giữa các dòng:

| Thay đổi so với yêu cầu gốc | Biến thể khớp | Số sản phẩm | Cách trình bày |
|---|---|---:|---|
| Chỉ thay màu đen bằng trắng | S2 | 1 | “Xem 1 lựa chọn màu trắng”, vẫn cỡ 39 và không quá 650.000đ |
| Chỉ nâng trần giá lên 700.000đ | S3 | 1 | “Xem 1 lựa chọn đến 700.000đ”, giữ màu đen và cỡ 39 |
| Chỉ bỏ trần giá | S3, S4 | 2 | “Xem 2 lựa chọn không giới hạn giá”, không nói cả hai dưới 700.000đ |
| Chỉ bỏ cỡ 39 | S1 | 1 | Có thể cho khách tự sửa cỡ, nhưng không khuyến nghị cỡ 38 như lựa chọn vừa chân |
| Chỉ tắt chế độ mua ngay, giữ công bố và địa chỉ | S5 | 1 | Hàng chưa mua được; phải ghi hết tồn, không gắn nút mua như hàng sẵn |
| Chỉ xóa các bộ lọc màu, cỡ và giá | S1, S2, S3, S4 | 3 | RUN-01 gộp hai biến thể thành một sản phẩm; không báo 4 sản phẩm |

Điểm cuối cho thấy số biến thể và số sản phẩm khác nhau. Cần tránh một nút ghi “4 sản phẩm” khi trang đích chỉ có ba thẻ. Số đếm 3 sản phẩm là đúng nếu chính sách gom theo sản phẩm; 4 chỉ đúng khi nhãn là “4 biến thể”.

### 7.4. Từ phục hồi tìm kiếm tới giỏ hàng

Khách chọn phương án nâng trần lên 700.000đ. Chỉ lúc đó bộ lọc giá đổi; phiên bản yêu cầu mới tìm được S3. Thẻ hiển thị S3 đen cỡ 39 giá 700.000đ. Hệ thống không tự thêm S3 vào giỏ và không bỏ bộ lọc cỡ.

Khách sau đó chủ động thêm S3 và một phụ kiện P giá 300.000đ. Phụ kiện đủ tồn. Giỏ có một S3 và một P, tổng tiền hàng 1.000.000đ. Chính sách mẫu cho phép mã giảm 100.000đ khi tiền hàng từ 900.000đ, phân bổ theo giá trị dòng; khách đủ quyền và đã xác nhận mã. Trong ca này không có thuế hay phí giao tách riêng.

| Dòng | Tiền hàng trước giảm | Giảm phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|
| S3, một đôi | 700.000đ | 70.000đ | 630.000đ |
| P, một món | 300.000đ | 30.000đ | 270.000đ |
| Tổng | 1.000.000đ | 100.000đ | 900.000đ |

Kết quả tìm phù hợp ngân sách một đôi không có nghĩa toàn giỏ chỉ trả 700.000đ. Khi thêm P và áp mã, phải trình bày lại tổng 900.000đ để khách xác nhận giao dịch. Các lần tìm lại sau đó không tự sửa giá hoặc mã của giao dịch đã được chấp nhận. Trước điểm cam kết, nếu phải đánh giá lại giá hoặc ưu đãi, hệ thống trình bày tổng mới và chỉ tiếp tục sau xác nhận phù hợp của khách.

### 7.5. Nhánh chiếc cuối và yêu cầu gửi lại

S3 chỉ còn một đôi. Nếu khách K1 và K2 đều nhìn thấy S3 sau khi nới giá, hai kết quả tìm đều có thể phản ánh đúng dữ liệu ở thời điểm xem, nhưng không cấp hai quyền mua cho cùng một đôi.

Tại điểm chấp nhận đơn và giữ tồn có thẩm quyền, chỉ một yêu cầu được giữ S3. Yêu cầu thua không bị thu tiền mới cho S3 và nhận thông điệp theo trạng thái thực tế: mặt hàng vừa không còn mua được với số lượng này. Không trả về câu “không có kết quả tìm kiếm” để che một thất bại ở bước giữ tồn.

Nếu chính sách cho phép khách thua mua riêng P, phải tính lại giỏ: P 300.000đ không đạt ngưỡng mã 900.000đ, nên tiền hàng là 300.000đ, không phải 270.000đ. Chỉ tiếp tục đặt phần còn lại sau khi khách xác nhận giá mới. Nếu chính sách đặt nguyên giỏ, không nhận phần P và không để giữ tạm treo. Hai chính sách là lựa chọn thiết kế phải chốt, không được thực hiện đồng thời.

Với yêu cầu K1 đã được chấp nhận thành đơn D1, gửi lại cùng mã yêu cầu và cùng nội dung phải trả về kết quả của D1, không tạo đơn thứ hai, không giữ thêm một S3 và không thu thêm 900.000đ. Dùng lại mã đó với nội dung khác, như tăng S3 thành hai đôi, phải được phát hiện là xung đột; không coi là yêu cầu tìm mới hay giao dịch mới hợp lệ.

### 7.6. Nhánh trả một phần sau giao

Giả sử D1 đã thanh toán 900.000đ và giao đủ hai dòng. Sau đó S3 được chấp nhận trả theo chính sách mẫu; P được khách giữ lại. Chính sách mẫu bảo lưu ưu đãi của phần còn giữ khi hoàn dòng đã trả, không truy thu lại vì giá trị còn lại dưới ngưỡng.

Nghĩa vụ hoàn tiền hàng S3 là 630.000đ, dựa trên thực trả đã phân bổ cho S3. P tiếp tục mang thực trả 270.000đ. Kiểm tra: 630.000đ hoàn cộng 270.000đ khách giữ bằng 900.000đ đã thu. Giá S3 hiện tại đổi thành 750.000đ hoặc một lần tìm lại không có kết quả không làm khoản hoàn thành 700.000đ hay 750.000đ.

Phải phân biệt “được chấp thuận hoàn 630.000đ”, “đang xử lý hoàn” và “đã hoàn thành công”. Sự kiện hoặc thao tác gửi lại không tạo thêm một nghĩa vụ hoàn cùng phần hàng. Hàng trả cũng không tự trở thành hàng có thể mua trong tìm kiếm trước khi qua kiểm tra và cập nhật trạng thái phù hợp.

### 7.7. Bản bàn giao đầu-cuối và lý do thiết kế

Bộ dữ liệu S1–S7 và phụ kiện P ở trên là dữ liệu giả định để nghiệm thu, không phải chính sách mặc định của một nền tảng. Chốt cho bản bàn giao này: kết quả gom theo sản phẩm, thao tác đổi màu là **thay màu**, cửa hàng chỉ đặt phần còn lại khi khách xác nhận mới. Dùng Q1 cho yêu cầu gốc trần 650.000đ, Q2 cho yêu cầu được khách chọn nâng lên 700.000đ, R1 cho lần đặt S3 + P, và RF1 cho nghĩa vụ hoàn S3. Các ca tranh tồn và tiền là nhánh kiểm thử của cùng quy tắc; không cộng tồn hoặc khoản thu giữa các ca độc lập.

| Quy tắc | Given — đầu vào | When — hành động/sự kiện | Then — đầu ra và bằng chứng |
|---|---|---|---|
| E-01 | Q1 hợp lệ, đã xét đủ, đúng Hà Nội và chế độ mua ngay | Tìm đen, cỡ 39, giá không quá 650.000đ | 0 sản phẩm; giữ điều kiện; có hai đề xuất riêng đổi trắng hoặc nâng trần. S6 không có trong phản hồi hoặc số đếm công khai |
| E-02 | Q1 đang là yêu cầu hiện hành | Khách chọn nâng trần đến 700.000đ | Tạo Q2 chỉ đổi trần; hiển thị 1 sản phẩm RUN-02, biến thể S3 giá 700.000đ; không thêm giỏ, không giữ tồn |
| E-03 | Q2 đã có S3 | Q1 trả chậm số 0 | Không đổi Q2, số đếm, các thẻ điều kiện hoặc thông điệp; lưu được quan hệ phản hồi với yêu cầu để tái hiện |
| E-04 | Khách chủ động thêm một S3 và một P, đủ quyền mã, chưa có đơn | Xác nhận tổng và điểm cam kết chấp nhận R1 | Một D1 giữ đúng một S3; tổng 900.000đ, phân bổ 630.000đ cho S3 và 270.000đ cho P; khoản thu chỉ theo trạng thái thanh toán thực |
| E-05 | R1 đã được chấp nhận thành D1 | Gửi lại R1 cùng nội dung; hoặc đổi nội dung nhưng giữ mã R1 | Cùng nội dung trả D1, không thêm đơn/giữ/thu. Khác nội dung bị nhận diện xung đột, không tạo quyền mua thứ hai |
| E-06 | D1 đã thu đủ 900.000đ, giao đủ; chấp thuận trả S3 theo chính sách bảo lưu ưu đãi | Lập RF1 và nhận kết quả hoàn | Một nghĩa vụ 630.000đ; chỉ ghi đã hoàn sau xác nhận thành công. P giữ 270.000đ; 630.000đ + 270.000đ = 900.000đ. Sự kiện lặp không nhân khoản hoàn |

**Bốn điểm phân tích thiết kế:**

1. **Tách chẩn đoán khỏi quyền tự sửa:** E-01 có thể tính thử phương án để đưa gợi ý, nhưng E-02 chỉ đổi điều kiện sau lựa chọn của khách. Nhờ đó cửa hàng không che tập rỗng bằng một sản phẩm sai cỡ hoặc vượt ngân sách.
2. **Chốt hợp đồng đếm trước giao diện:** Q2 có một sản phẩm và một biến thể; phép xóa ba bộ lọc của mục 7.3 có ba sản phẩm nhưng bốn biến thể. Dùng cùng đơn vị cho nhãn, số đếm và trang đích tránh kỳ vọng sai.
3. **Giữ hai mốc quyết định độc lập:** Q2 là kết quả khám phá, R1 mới là cam kết giữ tồn. Nếu S3 vừa hết, không sửa lịch sử Q2 thành lỗi tìm kiếm; phải xử lý thất bại tại đúng điểm đặt hàng và không thu tiền mới cho phần không nhận.
4. **Đóng băng phân bổ đã chấp nhận, không đóng băng mọi giỏ cũ:** E-06 dùng tiền lịch sử của D1; giỏ chưa được chấp nhận có thể phải tính lại khi mất dòng hoặc mã. Vì vậy P trước cam kết có thể là 300.000đ, còn P được giữ sau hoàn S3 vẫn là 270.000đ theo chính sách mẫu.

**Nhánh ngoại lệ cần giao kèm:** Nếu K2 đã thấy Q2 nhưng S3 vừa được K1 giữ, K2 nhận thông báo S3 không còn đủ cho một đôi. Không tự tạo đơn P. Khi K2 chọn tiếp tục chỉ với P, trình bày lại 300.000đ, báo mất điều kiện mã và chờ xác nhận mới. Nếu K2 quay lại tìm, yêu cầu mới có thể rỗng trong chế độ mua ngay; đề xuất nâng trần hoặc đổi màu phải được tính lại theo tồn hiện hành, không tiếp tục hứa “1 lựa chọn” từ Q2 cũ.

## 8. Luồng quyết định và thay đổi trạng thái

```mermaid
flowchart TD
    A["Nhận yêu cầu tìm hiện hành"] --> B{"Điều kiện hợp lệ và đủ ngữ cảnh?"}
    B -- "Không" --> C["Giữ dữ kiện, chỉ rõ phần cần sửa hoặc bổ sung"]
    B -- "Có" --> D["Xét phạm vi công bố và cùng biến thể"]
    D --> E{"Xử lý thành công, đủ phạm vi?"}
    E -- "Không" --> F["Báo chưa kiểm tra được; thử lại đúng yêu cầu"]
    E -- "Có" --> G{"Có kết quả khớp?"}
    G -- "Có" --> H["Hiển thị đúng biến thể, giá và ngữ cảnh"]
    G -- "Không" --> I["Giữ điều kiện; giải thích tập rỗng"]
    I --> J["Đề xuất thay đổi có kiểm chứng và nêu khác biệt"]
    J --> K{"Khách chọn thay đổi?"}
    K -- "Không" --> L["Giữ yêu cầu gốc, không thêm giỏ"]
    K -- "Có" --> M["Tạo phiên bản yêu cầu mới với thay đổi rõ ràng"]
    M --> A
    H --> N["Khách chủ động thêm giỏ; kiểm lại quyền mua tại điểm cam kết"]
```

Phản hồi cũ không được ghi đè trạng thái mới. Ví dụ, yêu cầu Q1 có trần 650.000đ trả chậm với số 0, trong khi Q2 nâng trần 700.000đ đã trả S3. Q1 đến sau không được làm trang Q2 trống trở lại. Ngược lại, nếu Q2 thất bại, không lấy tập Q1 và ghi nhãn như thể đó là kết quả thành công của Q2.

Có thể giữ kết quả cũ trong lúc tải để giảm gián đoạn nếu giao diện phân biệt rõ đó là dữ liệu trước. Không để nút mua và nhãn “phù hợp bộ lọc mới” khiến khách tưởng dữ liệu cũ đã được xác nhận theo yêu cầu mới.

## 9. Tiêu chí nghiệm thu có thể quan sát

1. **Tổ hợp không cùng thỏa:** Cho RUN-01 chỉ có S1 đen 38 và S2 trắng 39. Khi tìm đen 39, RUN-01 không xuất hiện như một sản phẩm khớp; không ghép màu từ S1 với cỡ từ S2.
2. **Trần giá bao gồm dấu bằng:** Với yêu cầu đến 650.000đ, giá đúng 650.000đ đạt điều kiện giá. S5 vẫn không thuộc tập mua ngay vì tồn bằng không, không bị giải thích sai là vượt giá.
3. **Giữ truy vấn rỗng:** Khi yêu cầu gốc của mục 7 trả số 0, ô tìm, màu đen, cỡ 39, trần 650.000đ và địa chỉ Hà Nội vẫn còn; khách có thể bỏ riêng từng bộ lọc.
4. **Thay đổi có xác nhận:** Khi khách chọn “đến 700.000đ”, chỉ trần giá thay đổi; tập mới có S3, không tự thêm vào giỏ và không đổi cỡ.
5. **Số đếm cùng đơn vị:** Khi xóa màu, cỡ và giá nhưng giữ mua ngay, kết quả là ba sản phẩm hoặc bốn biến thể tùy nhãn đã chốt; không báo bốn sản phẩm.
6. **Không lộ hàng bị ẩn:** S6 không xuất hiện qua kết quả chính, gợi ý, số đếm phục hồi hay thông báo nguyên nhân; bỏ toàn bộ bộ lọc không thay quyền công bố.
7. **Hết tồn khác không khớp:** Khi chủ động chuyển sang xem hàng hết tồn và S5 được hiển thị, thẻ ghi trạng thái chưa mua được; không hứa có thể giữ một đôi.
8. **Lỗi không thành số 0:** Khi xử lý Q2 lỗi hoặc chỉ trả dữ liệu một phần, không hiển thị thông điệp “không có hàng phù hợp” như một kết luận đầy đủ; thử lại giữ các điều kiện Q2.
9. **Thiếu địa chỉ:** Nếu chưa có địa chỉ mà mua ngay cần xét nơi nhận, giao diện yêu cầu chọn địa chỉ hoặc ghi rõ chưa đánh giá phần này; không tự coi mọi hàng là không giao được.
10. **Phản hồi đảo thứ tự:** Khi Q2 đã trở thành yêu cầu hiện hành, phản hồi Q1 đến muộn không đổi điều kiện, số đếm hoặc thông điệp của Q2.
11. **Đổi bộ lọc từ trang sau:** Khi sửa bộ lọc ở trang thứ năm, tập mới bắt đầu ở vị trí hợp lệ; không hiển thị rỗng chỉ vì số trang cũ vượt giới hạn mới.
12. **Hai khách tranh S3:** Hai khách thấy cùng S3 nhưng chỉ có một quyền giữ tồn được chấp nhận; yêu cầu thua không tạo khoản thu cho S3, không khiến tồn khả dụng âm do hai cam kết.
13. **Gửi lại yêu cầu đặt:** Cùng mã và nội dung của D1 trả về đúng D1, không nhân đôi giữ tồn hoặc khoản thu; khác nội dung với mã cũ được xử lý xung đột.
14. **Mua phần còn lại:** Nếu khách thua chọn chỉ P trước khi có cam kết toàn giỏ, giao diện báo tiền hàng 300.000đ và mã không còn đủ ngưỡng; không thu 270.000đ theo giỏ cũ.
15. **Hoàn lịch sử:** Với D1 đã nhận đủ tiền và trả S3 như mục 7.6, chỉ có một nghĩa vụ hoàn 630.000đ, phần giữ 270.000đ không đổi; thay đổi giá tìm hoặc sự kiện lặp không tăng khoản hoàn.
16. **Thông điệp truy cập được:** Trạng thái rỗng, lỗi và số kết quả mới có nội dung chữ rõ ràng, không chỉ dựa vào màu hoặc hình minh họa; khách vẫn thao tác được ô tìm và bộ lọc theo thiết kế truy cập của sản phẩm.

Bằng chứng nghiệm thu nên có đầu vào, ngữ cảnh, phiên bản yêu cầu, tập biến thể khớp, cách gom sản phẩm và tác động giao dịch. Một ảnh chụp trang trống không chứng minh đã loại đúng hàng bị ẩn hoặc không xảy ra giữ tồn trùng.

## 10. Gói đầu ra cần bàn giao

Một đặc tả hoàn chỉnh cho chủ đề này nên có:

- Danh mục trạng thái phân biệt chưa tìm, đang xử lý, rỗng thực, thiếu ngữ cảnh, điều kiện sai và lỗi.
- Định nghĩa tập được phép tìm, cấp biến thể, đơn vị đếm và điều kiện khả dụng.
- Quy tắc giữ truy vấn, sửa từng điều kiện, xóa lọc và khôi phục vị trí kết quả.
- Bộ thông điệp và hành động phục hồi, kèm điều kiện giữ lại và khác biệt của lựa chọn gần đúng.
- Bộ dữ liệu chứng minh các ca không cùng biến thể, giá bằng biên, hàng bị ẩn, hết tồn và địa chỉ không phục vụ.
- Quy tắc phiên bản yêu cầu để phản hồi chậm không phá trạng thái hiện hành.
- Tiêu chí nối từ khám phá sang giỏ và điểm cam kết: không hứa giữ tồn từ tìm kiếm, không tạo giao dịch khi chỉ đổi bộ lọc.
- Ca tiền rõ ràng khi giỏ thay đổi trước xác nhận và khi trả một phần sau xác nhận; giá tìm hiện tại không sửa quyền lợi lịch sử.

Không cần ghi mọi nguyên nhân nội bộ ra cho khách. Cần đủ dấu vết để nhóm vận hành tái hiện kết quả mà không ghi dư thông tin tài khoản, địa chỉ đầy đủ hoặc truy vấn nhạy cảm không phục vụ mục tiêu kiểm chứng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng “Không có sản phẩm” cho cả lỗi truy vấn | Khách hiểu sai khả năng đáp ứng; vận hành khó phát hiện lỗi | Tách kết quả thành công bằng không, thiếu dữ kiện và lỗi xử lý |
| Tự bỏ bộ lọc để trang không trống | Khách thấy hàng sai cỡ hoặc vượt ngân sách mà không biết | Đề xuất thay đổi cụ thể, chỉ áp dụng khi khách chọn |
| Đếm mọi biến thể rồi ghi “sản phẩm” | Số đếm dẫn tới trang có ít thẻ hơn và gây hiểu nhầm | Chốt đơn vị, gom đúng sản phẩm và kiểm tra mỗi nhãn |
| Ghép màu ở biến thể này với cỡ ở biến thể khác | Có kết quả trên danh sách nhưng không mua được cấu hình đó | Đánh giá hội điều kiện trên cùng biến thể |
| Xóa cả địa chỉ hoặc quyền mua khi bấm xóa lọc | Đề xuất hàng không phục vụ hoặc không được phép xem | Tách bộ lọc tùy chọn khỏi ngữ cảnh và ràng buộc bắt buộc |
| Đề xuất hàng gần đúng như hàng tương đương | Khách có thể mua sai loại, sai cỡ hoặc vượt trần | Ghi rõ khác biệt, không mặc định nới điều kiện vừa vặn/tương thích |
| Để phản hồi cũ ghi đè yêu cầu mới | Trang trống hoặc có hàng không đúng điều kiện đang thấy | Chỉ áp dụng kết quả thuộc phiên bản yêu cầu hiện hành |
| Dùng kết quả tìm để bảo đảm tồn và giá giao dịch | Bán vượt chiếc cuối, áp mã sai hoặc hoàn theo giá hiện tại | Kiểm tra ở điểm cam kết; lưu giá và phân bổ tiền của giao dịch đã chấp nhận |

## Bài thực hành

### Bài 1. Viết trạng thái rỗng có thể phục hồi

Dữ kiện độc lập của bài: khách mua một đôi giày tại Hà Nội, chọn đen, cỡ 39, giá không quá 650.000đ và chế độ mua ngay. Chỉ có các lựa chọn sau; tất cả giá là tiền hàng của khách, không phí/thuế tách riêng. Các điều kiện phải cùng thỏa trên một biến thể; kết quả đếm theo sản phẩm.

| SKU — sản phẩm | Màu/cỡ | Giá | Khả dụng với khách hiện tại |
|---|---|---:|---|
| S1 — RUN-01 | Đen/38 | 600.000đ | 1 đôi, công khai, giao Hà Nội |
| S2 — RUN-01 | Trắng/39 | 620.000đ | 3 đôi, công khai, giao Hà Nội |
| S3 — RUN-02 | Đen/39 | 700.000đ | 1 đôi, công khai, giao Hà Nội |
| S4 — RUN-03 | Đen/39 | 900.000đ | 2 đôi, công khai, giao Hà Nội |
| S5 — RUN-04 | Đen/39 | 650.000đ | Hết tồn, chỉ được xem khi khách tắt mua ngay |
| S6 — RUN-05 | Đen/39 | 550.000đ | 2 đôi, chưa công bố cho khách |
| S7 — RUN-06 | Đen/39 | 580.000đ | 3 đôi, không phục vụ Hà Nội |

Đầu ra cần có:

1. Viết thông điệp kết quả rỗng, không suy rộng thành hết toàn bộ giày.
2. Nêu hai hành động phục hồi mà mỗi hành động chỉ thay một điều kiện và có kết quả chắc theo dữ liệu mẫu.
3. Với mỗi hành động, ghi SKU, số sản phẩm và điều kiện còn giữ.
4. Giải thích tại sao không dùng S1, S5 hoặc S6 làm hàng thay thế mua ngay mặc định.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Có thể viết “Chưa có giày phù hợp các điều kiện đã chọn. Bạn có thể đổi màu hoặc xem mức giá cao hơn”, kèm các thẻ điều kiện gốc. Không nói cỡ 39 hết hàng ở cả cửa hàng.
2. Thay màu đen bằng trắng, hoặc nâng trần từ 650.000đ lên 700.000đ. Mỗi hành động là một phương án riêng và cần khách chọn.
3. Đổi trắng cho S2, một sản phẩm RUN-01; vẫn cỡ 39, trần 650.000đ, mua ngay và Hà Nội. Nâng trần cho S3, một sản phẩm RUN-02; vẫn đen, cỡ 39, mua ngay và Hà Nội.
4. S1 sai cỡ nên không được coi là vừa chân; S5 hết tồn nên không mua ngay được; S6 chưa công bố nên không được lộ hoặc dùng trong gợi ý. Cũng không lấy S7 làm lựa chọn phục vụ Hà Nội.

</details>

### Bài 2. Phân biệt rỗng, lỗi và phản hồi cũ

Giữ cùng một hợp đồng tìm: đen, cỡ 39, mua một đôi tại Hà Nội, chế độ mua ngay, kết quả theo sản phẩm. S3 là biến thể đen cỡ 39 giá 700.000đ được phép công bố và đủ tồn. Xét ba ca độc lập:

- Ca A: yêu cầu đã được xử lý đầy đủ, hợp lệ, số kết quả bằng không.
- Ca B: yêu cầu cùng điều kiện bị hết thời gian chờ, chưa biết số kết quả thực.
- Ca C: Q1 ở trần 650.000đ được gửi trước; Q2 ở trần 700.000đ được gửi sau và đã hiển thị S3; phản hồi Q1 bằng không mới đến.

Đầu ra gồm bốn phần đánh số: (1) trạng thái, hành động và dữ kiện giữ cho A; (2) các nội dung tương tự cho B; (3) các nội dung tương tự cho C; (4) một tiêu chí Given–When–Then cho C. Các ca không nối tiếp giao dịch và không cộng dồn số lượng.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Ca A hiển thị không có kết quả phù hợp trong phạm vi hiện hành; giữ toàn bộ điều kiện và đưa đề xuất thay đổi đã kiểm chứng.
2. Ca B hiển thị chưa kiểm tra được hoặc lỗi tạm thời; cho thử lại đúng yêu cầu, không gắn nhãn hết hàng, không tự bỏ bộ lọc.
3. Ca C giữ giao diện Q2, trần 700.000đ và S3; Q1 không được ghi đè vì không còn là yêu cầu hiện hành. Nếu Q2 chỉ mới bắt đầu, trạng thái đang tải cũng phải gắn Q2, không giả kết quả Q1 là của Q2.
4. Given Q2 là yêu cầu hiện hành và đã có kết quả S3; When phản hồi thành công bằng không của Q1 đến muộn; Then điều kiện và kết quả hiển thị vẫn thuộc Q2, không xuất hiện thông điệp rỗng của Q1.

</details>

### Bài 3. Kiểm chứng giỏ sau hành động phục hồi

Khách nâng trần giá và chọn S3 giá 700.000đ, thêm P giá 300.000đ. Mã giảm 100.000đ cho tiền hàng từ 900.000đ, phân bổ theo tỷ lệ tiền hàng; khách đủ quyền. Không thuế/phí giao tách riêng. S3 còn một đôi, P đủ tồn. Chính sách cho mua phần còn lại chỉ sau xác nhận mới. Xét các nhánh độc lập:

1. Hai khách đặt cùng lúc từ giỏ riêng cùng nội dung. Nêu bất biến tồn và cách xử lý khách không giữ được S3.
2. K1 đã thành D1 và trả 900.000đ. K1 gửi lại cùng mã yêu cầu và nội dung. Nêu điều gì không được phát sinh thêm.
3. D1 giao đủ, sau đó chấp nhận trả S3; P giữ lại và ưu đãi phần giữ được bảo lưu. Tính khoản hoàn, phần tiền giữ và đối chiếu tổng.
4. Giá tìm S3 hiện tại là 750.000đ. Nêu vì sao không dùng giá này để hoàn.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Tối đa một đôi S3 được cam kết cho hai khách cộng lại. Khách thua không bị thu mới cho S3. Nếu muốn chỉ P, tiền hàng P là 300.000đ vì không đạt ngưỡng mã; phải xác nhận lại, không giữ mức 270.000đ của giỏ đầy đủ. Không mặc định đặt P hộ khách.
2. Trả lại kết quả D1; không sinh đơn mới, giữ tồn mới hay thêm khoản thu 900.000đ. Khác nội dung với cùng mã phải được nhận diện xung đột.
3. S3 nhận 70.000đ giảm, thực trả 630.000đ; P nhận 30.000đ giảm, thực trả 270.000đ. Hoàn S3 630.000đ, giữ P 270.000đ; tổng bằng 900.000đ đã thu. Lặp sự kiện hoàn không được làm tổng hoàn thành 1.260.000đ.
4. Khoản hoàn bám giao dịch đã xác nhận và phần tiền của dòng được trả. Giá hiện tại thuộc một bối cảnh tìm mới, không thay phân bổ giảm và tiền thực trả lịch sử. Chấp thuận hoàn chưa phải bằng chứng hoàn thành công.

</details>

### Bài 4. Thiết kế phục hồi khi phải đổi hai điều kiện

Cửa hàng bình giữ nhiệt có dữ liệu độc lập dưới đây, giá tiền hàng cho một bình; khách chọn địa chỉ Đà Nẵng, số lượng một, màu xanh, dung tích đúng 750 ml, trần 300.000đ, chế độ mua ngay. Hàng công khai trong bảng đều phục vụ Đà Nẵng. Không có ưu đãi, phí hoặc thuế tách riêng trong bài. Màu và dung tích là một giá trị của mỗi biến thể; khách coi 750 ml là nhu cầu bắt buộc, không được tự nới. Kết quả gom theo sản phẩm.

| SKU | Sản phẩm | Màu | Dung tích | Giá | Tồn/quyền công bố |
|---|---|---|---:|---:|---|
| C1 | TH-01 | Xanh | 500 ml | 250.000đ | 2, công khai |
| C2 | TH-01 | Trắng | 750 ml | 350.000đ | 2, công khai |
| C3 | TH-02 | Trắng | 750 ml | 360.000đ | 1, công khai |
| C4 | TH-03 | Xanh | 750 ml | 290.000đ | 0, công khai |
| C5 | TH-04 | Xanh | 750 ml | 280.000đ | 4, chưa công bố cho khách |

Yêu cầu bàn giao:

1. Chứng minh kết quả gốc bằng không; xét riêng việc chỉ đổi xanh sang trắng và chỉ nâng trần lên 360.000đ, giữ các điều kiện khác. Có được hứa một trong hai thay đổi riêng sẽ có hàng không?
2. Viết một phương án phục hồi hai thay đổi có kiểm chứng, nêu đúng số sản phẩm/SKU và các điều kiện giữ lại. Nêu vì sao không đề xuất C1 hoặc để lộ C5.
3. Viết ba tiêu chí Given–When–Then: chưa bấm đề xuất, đã bấm đề xuất, và phản hồi gốc đến sau phản hồi mới. Mọi hành động tìm không được tự giữ tồn hoặc tạo đơn.
4. Khi C3 vừa hết tồn sau khi đề xuất được hiển thị nhưng trước khi khách bấm, nêu kết quả đánh giá lại và cách xử lý số đếm cũ.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Gốc bằng không: C1 sai dung tích, C2/C3 sai màu và vượt giá, C4 hết tồn, C5 ngoài phạm vi công bố. Chỉ đổi trắng vẫn vượt 300.000đ; chỉ nâng giá vẫn không có xanh 750 ml mua ngay. Cả hai phép đổi riêng vẫn bằng không, nên không được gắn lời hứa có hàng cho từng nút.
2. Đề xuất “Đổi sang trắng và xem mức giá đến 360.000đ”: giữ 750 ml, một bình, mua ngay, Đà Nẵng và quyền công bố. Tập mới C2/C3 là hai sản phẩm TH-01/TH-02, không phải một hoặc ba. C1 không đáp ứng nhu cầu dung tích; C5 không được đưa vào số đếm hay giải thích công khai dù giá thấp.
3. Given yêu cầu gốc đang rỗng; When chưa chọn đề xuất; Then vẫn xanh, trần 300.000đ và số 0, không có giao dịch mới. Given khách chọn đề xuất hai thay đổi; When đánh giá yêu cầu mới thành công với dữ liệu ban đầu; Then hiển thị C2/C3, màu trắng và trần 360.000đ, giữ mọi điều kiện còn lại, không tự giữ tồn/đặt hàng. Given yêu cầu mới đang hiện hành; When phản hồi gốc bằng không đến muộn; Then không ghi đè tập mới hoặc thẻ điều kiện.
4. Khi khách bấm, đánh giá yêu cầu mới theo dữ liệu hiện hành: chỉ C2 còn mua ngay, nên một sản phẩm. C3 không được coi còn hàng dựa trên số đếm cũ; có thể báo số lựa chọn vừa thay đổi và vẫn giữ màu trắng/750 ml/trần 360.000đ. Nếu phản hồi đánh giá mới lỗi thì báo chưa kiểm tra được, không gọi kết quả là 0 hoặc lấy “2” cũ làm số hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số 0 khi hết thời gian chờ không chứng minh danh mục không có hàng?
2. Nút “Xóa bộ lọc” có được đồng thời bỏ quyền công bố và đổi địa chỉ không? Vì sao?
3. Hai biến thể riêng có đủ màu và cỡ cần tìm có bảo đảm sản phẩm cha phù hợp không?
4. Số đếm phục hồi theo “thay màu” khác gì “thêm màu” và cần ghi rõ điều gì?
5. Tại sao một phương án tạo nhiều kết quả hơn chưa chắc là phương án nên đưa mặc định?
6. Sau khi phục hồi tìm kiếm, giá mới và số 0 của lần tìm hiện tại có thay được khoản hoàn dòng đơn đã chấp nhận không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hết thời gian chờ nghĩa là chưa có bằng chứng xử lý đủ. Chỉ được kết luận rỗng khi yêu cầu hợp lệ đã được đánh giá thành công trong toàn phạm vi đã hứa; lỗi phải cho thử lại và giữ điều kiện.
2. Không. Bộ lọc khách chọn khác với phạm vi bắt buộc và ngữ cảnh mua. Bỏ quyền công bố có thể lộ hàng ngoài phạm vi; đổi nơi nhận làm thay kết luận khả năng giao mà khách không biết.
3. Không. Cần ít nhất một biến thể thật thỏa đồng thời các điều kiện mua; ghép màu của SKU này và cỡ của SKU khác tạo cấu hình không tồn tại.
4. “Thay” bỏ lựa chọn cũ trong nhóm; “thêm” giữ lựa chọn cũ và kết hợp theo OR/AND đã định nghĩa. Nhãn cần nêu phép đổi, điều kiện còn giữ và đơn vị đếm để khách dự đoán trang đích.
5. Nó có thể bỏ điều kiện vừa vặn, an toàn, tương thích hoặc ngân sách quan trọng. Cần nêu khác biệt và để khách chủ động chọn; lượng kết quả không thay cho mức phù hợp.
6. Không. Khoản hoàn bám số lượng được trả và tiền thực trả phân bổ lịch sử của dòng đơn; giá hoặc khả dụng hiện tại thuộc bối cảnh khác. Phải theo dõi một nghĩa vụ hoàn tới kết quả thực, không hoàn lặp khi nhận lại sự kiện.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được chưa tìm, đang tải, rỗng thực, thiếu ngữ cảnh, bộ lọc sai, lỗi và dữ liệu chỉ một phần bằng dữ liệu kiểm thử riêng.
- [ ] Quyền công bố và chặn bắt buộc áp dụng cả kết quả chính, nội dung khám phá, gợi ý và số đếm; không có dấu vết công khai của SKU bị ẩn.
- [ ] Màu, cỡ, giá, số lượng và khả năng mua được kiểm trên cùng biến thể thật trước khi gom sản phẩm.
- [ ] Mọi nhãn số đếm thống nhất đơn vị sản phẩm/biến thể và đúng hợp đồng thay hoặc thêm lựa chọn.
- [ ] Tập rỗng giữ truy vấn, bộ lọc đang chọn và ngữ cảnh; giá trị đang chọn có số 0 vẫn tháo được.
- [ ] Đề xuất một hay nhiều thay đổi ghi rõ toàn bộ thay đổi, giữ nhu cầu bắt buộc và chỉ áp dụng sau lựa chọn chủ động.
- [ ] Ca bằng trần giá, khoảng giá sai và chưa biết địa chỉ không bị quy về cùng thông báo hết hàng.
- [ ] Thay bộ lọc ở trang sau khôi phục vị trí hợp lệ; phản hồi cũ không ghi đè yêu cầu hiện hành.
- [ ] Kiểm thử bàn phím và công nghệ hỗ trợ xác nhận thông điệp rỗng/lỗi/số kết quả được nhận biết, không chỉ hiển thị bằng hình hoặc màu.
- [ ] Đổi bộ lọc không tự thêm giỏ, giữ tồn hoặc tạo đơn; tranh chiếc cuối và gửi lại yêu cầu không nhân cam kết hoặc tiền.
- [ ] Mất dòng trước cam kết tính lại mã/tổng và chờ xác nhận mới; hoàn sau cam kết bám phân bổ lịch sử, không dùng giá tìm hiện tại.
- [ ] Phương án và số đếm được đánh giá lại theo yêu cầu mới; bằng chứng tái hiện đủ phiên bản/ngữ cảnh mà không lưu dư dữ liệu cá nhân.

## Kết luận

Kết quả rỗng hữu ích khi nó nói đúng điều chưa tìm thấy và cho khách một bước tiếp theo có thể dự đoán. Nhiệm vụ của phân tích nghiệp vụ không phải làm mọi trang đều có hàng, mà là bảo vệ ý định mua trong quá trình phục hồi: không ghép sai biến thể, không tự nới điều kiện, không lộ hàng ngoài phạm vi và không biến dữ liệu tìm thành cam kết tồn hay tiền. Khi khách chủ động thay điều kiện và tiến tới đặt hàng, từng dòng giỏ vẫn phải được xét quyền mua, giá thực trả, giữ tồn và quyền hoàn theo đúng giai đoạn của giao dịch.

## Tài liệu tham khảo

- [Shopify Developers — Storefront filtering](https://shopify.dev/docs/storefronts/themes/navigation-search/filtering/storefront-filtering): Tra cứu phạm vi bộ lọc sản phẩm/biến thể và cách biểu diễn các điều kiện lọc; dùng để đối chiếu hợp đồng, không suy ra mọi nền tảng có cùng chính sách.
- [Shopify Help Center — Adding filters with Shopify Search & Discovery](https://help.shopify.com/en/manual/online-store/storefront-search/search-and-discovery-filters): Tra cứu lựa chọn bộ lọc, cách kết hợp giá trị và những giới hạn cần biết khi nghiệm thu trải nghiệm lọc.
- [Shopify Developers — Storefront search](https://shopify.dev/docs/storefronts/themes/navigation-search/search): Tra cứu phạm vi kết quả tìm và tùy chọn đối với hàng không khả dụng; tách chính sách khám phá khỏi quyền mua ở điểm cam kết.
- [W3C WAI — Understanding SC 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG21/Understanding/status-messages.html): Tra cứu yêu cầu để công nghệ hỗ trợ nhận biết thông báo đang tìm, số kết quả và không có kết quả khi nội dung cập nhật mà không đổi tiêu điểm.
