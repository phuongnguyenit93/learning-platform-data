# Luồng thông thường, luồng thay thế và tình huống không hợp lệ

## Mục tiêu học tập

Một yêu cầu như “khách hàng có thể đặt hàng” thường mô tả mục tiêu nghiệp vụ, nhưng chưa nói hết những con đường mà người dùng và hệ thống có thể đi qua. Khách hàng có thể dùng địa chỉ đã lưu, nhập địa chỉ mới, áp dụng mã giảm giá, chọn nhận tại cửa hàng hoặc thanh toán bằng phương thức khác. Họ cũng có thể gửi giỏ hàng rỗng, nhập mã hết hạn, gặp tình trạng hết hàng hoặc bị mất kết nối khi thanh toán.

Nếu chỉ kiểm thử con đường thuận lợi nhất, nhiều hành vi quan trọng sẽ không được xác minh. Nếu gom mọi tình huống thành một danh sách lỗi mà không phân biệt mục đích và kết quả, nhóm khó hiểu điều gì là một biến thể hợp lệ của nghiệp vụ và điều gì là điều kiện phải bị từ chối.

Sau bài học, người học có thể:

- Phân biệt **luồng thông thường**, **luồng thay thế** và **tình huống không hợp lệ/luồng ngoại lệ** trong một yêu cầu nghiệp vụ.
- Đọc một luồng nghiệp vụ, xác định điểm bắt đầu, điều kiện rẽ nhánh, điểm quay lại, kết quả cuối và trạng thái cần bảo toàn.
- Chuyển yêu cầu và các nhánh luồng thành kịch bản, điều kiện, dữ liệu, kết quả mong đợi và ca kiểm thử có thể truy vết.
- Thiết kế kiểm thử cho cả đường đi thành công, biến thể hợp lệ, dữ liệu bị từ chối và lỗi phát sinh trong quá trình xử lý.
- Nhận ra các chỗ đặc tả còn mơ hồ, đặc biệt là khi hệ thống gặp lỗi phụ thuộc, thao tác lặp hoặc kết quả giao dịch chưa xác định.

## 1. Vì sao cần mô tả nhiều luồng?

Hãy xem yêu cầu ngắn: “Khách hàng đã đăng nhập có thể đặt hàng từ giỏ hàng”. Một ca kiểm thử chỉ tạo một đơn với dữ liệu hoàn chỉnh có thể chứng minh một đường đi hoạt động. Nó chưa trả lời:

- Khách hàng dùng địa chỉ giao hàng đã lưu có đặt được không?
- Khách hàng muốn nhận hàng tại cửa hàng thì tổng tiền và trạng thái đơn thay đổi ra sao?
- Mã giảm giá hợp lệ được áp dụng thế nào? Mã hết hạn phải được xử lý ra sao?
- Nếu một sản phẩm vừa hết hàng trước khi xác nhận đơn, hệ thống phản hồi thế nào?
- Nếu cổng thanh toán không phản hồi, hệ thống có tạo giao dịch hoặc đơn trùng khi khách hàng thử lại không?
- Nếu người dùng gửi biểu mẫu hai lần, trạng thái cuối cùng có nhất quán không?

Những câu hỏi này dẫn đến ba nhóm luồng cần được làm rõ:

1. **Luồng thông thường (normal flow / main success scenario):** con đường tiêu biểu để đạt mục tiêu nghiệp vụ khi các điều kiện dự kiến đều thỏa mãn.
2. **Luồng thay thế (alternative flow):** một con đường khác được nghiệp vụ cho phép, thường bắt đầu từ một lựa chọn hoặc điều kiện rẽ nhánh; có thể quay lại luồng chính và vẫn đạt mục tiêu.
3. **Tình huống không hợp lệ hoặc luồng ngoại lệ (invalid / exception flow):** đầu vào, trạng thái hoặc sự cố khiến một bước không thể tiếp tục theo cách bình thường. Hệ thống phải từ chối, thông báo, phục hồi, hủy hoặc xử lý theo quy tắc đã xác định.

Ba nhóm này không phải ba mức độ nghiêm trọng. Một luồng thay thế có thể là hoạt động rất phổ biến, chẳng hạn nhận hàng tại cửa hàng. Một luồng ngoại lệ có thể được xử lý êm và không gây hỏng hệ thống. Điểm phân biệt là **điều kiện kích hoạt và kết quả nghiệp vụ được mong đợi**.

## 2. Hiểu đúng từng loại luồng

### 2.1. Luồng thông thường

Luồng thông thường mô tả các bước tiêu biểu từ khi tác nhân bắt đầu một mục tiêu đến khi mục tiêu đạt kết quả mong đợi. Nó thường được viết dưới dạng các bước có thứ tự, xen kẽ hành động của người dùng và phản hồi của hệ thống.

Một luồng thông thường tốt cần nêu được:

- **Tác nhân:** ai hoặc hệ thống nào khởi tạo tương tác.
- **Tiền điều kiện (precondition):** trạng thái cần có trước khi luồng bắt đầu.
- **Các bước:** hành động và phản hồi theo thứ tự.
- **Hậu điều kiện (postcondition):** trạng thái cần có khi luồng hoàn tất.
- **Kết quả có thể quan sát:** thông báo, dữ liệu, trạng thái hoặc sự kiện xác nhận mục tiêu đã đạt.

Ví dụ: khách hàng đã đăng nhập, giỏ hàng có sản phẩm còn hàng, địa chỉ giao hợp lệ, thanh toán được chấp nhận; hệ thống tạo một đơn hàng đã xác nhận và hiển thị mã đơn.

Luồng thông thường là điểm xuất phát để thiết kế kiểm thử, nhưng không phải toàn bộ phạm vi. Nếu chỉ kiểm tra luồng này, nhóm có thể bỏ qua những nhánh quan trọng có điều kiện khác.

### 2.2. Luồng thay thế

Luồng thay thế mô tả một cách thực hiện khác nhưng vẫn được nghiệp vụ cho phép. Nó thường được kích hoạt tại một bước cụ thể trong luồng thông thường.

Ví dụ:

- Ở bước chọn địa chỉ, khách hàng chọn địa chỉ đã lưu thay vì nhập địa chỉ mới.
- Ở bước nhận hàng, khách hàng chọn nhận tại cửa hàng thay vì giao tận nơi.
- Ở bước tính tiền, khách hàng áp dụng một mã khuyến mãi hợp lệ.
- Ở bước thanh toán, khách hàng chọn một phương thức thanh toán khác được hỗ trợ.

Luồng thay thế thường có một trong ba cách kết thúc:

1. **Quay lại luồng chính:** nhánh hoàn tất một lựa chọn rồi tiếp tục ở bước sau. Ví dụ, áp dụng mã giảm giá xong quay lại bước xem tổng tiền.
2. **Đi đến một kết quả thành công khác:** mục tiêu vẫn đạt nhưng hậu điều kiện khác. Ví dụ, đơn được tạo với phương thức nhận tại cửa hàng nên không có phí giao hàng.
3. **Dừng có chủ đích theo lựa chọn người dùng:** ví dụ người dùng hủy việc đặt hàng trước khi xác nhận. Đây là một kết quả được hệ thống hỗ trợ, không nhất thiết là lỗi.

Một luồng thay thế không mặc nhiên là “luồng lỗi”. Nó là một phần của hành vi được yêu cầu. Vì thế cần xác định kết quả mong đợi, dữ liệu và trạng thái sau nhánh như đối với luồng thông thường.

### 2.3. Tình huống không hợp lệ và luồng ngoại lệ

Tình huống không hợp lệ xuất hiện khi đầu vào hoặc trạng thái không đáp ứng quy tắc nghiệp vụ hay ràng buộc dữ liệu. Ví dụ: giỏ hàng rỗng, địa chỉ không được hỗ trợ, mã giảm giá hết hạn hoặc số lượng đặt vượt quá giới hạn.

Luồng ngoại lệ rộng hơn: nó có thể xuất hiện do hệ thống hoặc phụ thuộc gặp sự cố, ngay cả khi người dùng đã cung cấp dữ liệu hợp lệ. Ví dụ: dịch vụ tồn kho timeout, cơ sở dữ liệu không khả dụng hoặc cổng thanh toán không trả lời.

Hệ thống có thể phản ứng theo nhiều cách tùy quy tắc:

- Từ chối thao tác và giải thích điều kiện cần sửa.
- Cho phép người dùng sửa dữ liệu rồi tiếp tục.
- Giữ trạng thái hiện tại và cho phép thử lại.
- Hủy phần việc đã thực hiện và giải phóng tài nguyên đã giữ.
- Chuyển giao dịch sang trạng thái chờ xác minh nếu chưa biết kết quả cuối cùng.
- Ghi nhận lỗi để vận hành điều tra mà không tiết lộ thông tin nội bộ cho người dùng.

Không nên tự suy ra chính sách từ thông báo trên giao diện. Yêu cầu cần chỉ rõ điều gì xảy ra với đơn hàng, tồn kho, thanh toán và dữ liệu khi một bước thất bại.

### 2.4. Bảng so sánh

| Tiêu chí | Luồng thông thường | Luồng thay thế | Tình huống không hợp lệ / ngoại lệ |
| --- | --- | --- | --- |
| Điều kiện kích hoạt | Điều kiện tiêu biểu đều thỏa mãn | Một lựa chọn hoặc điều kiện hợp lệ khác | Vi phạm quy tắc, thiếu điều kiện hoặc xảy ra sự cố |
| Mục đích | Đạt mục tiêu theo con đường chính | Đạt mục tiêu bằng con đường được cho phép khác | Từ chối, dừng, phục hồi hoặc xử lý an toàn |
| Kết quả | Thường thành công theo hậu điều kiện chính | Có thể thành công hoặc hủy có chủ đích | Có thể bị từ chối, bị chặn, chờ xử lý hoặc phục hồi |
| Ví dụ | Giao hàng và thanh toán thành công | Nhận tại cửa hàng; dùng mã hợp lệ | Mã hết hạn; hết hàng; thanh toán timeout |
| Kiểm thử cần chú ý | Các bước chính và hậu điều kiện | Điểm rẽ nhánh, điểm quay lại và kết quả riêng | Điều kiện từ chối, thông báo, trạng thái và tác động phụ |

## 3. Ví dụ xuyên suốt: đặt hàng trực tuyến

Để minh họa, ta dùng một quy tắc nghiệp vụ giả định. Đây là ví dụ học tập; trong dự án thật, các chính sách về giữ hàng, thời hạn thanh toán, hoàn tiền và hủy đơn phải được xác nhận từ yêu cầu của sản phẩm.

**Mục tiêu:** khách hàng đặt được sản phẩm trong giỏ hàng và nhận xác nhận về đơn.

**Tiền điều kiện của luồng thông thường:**

- Khách hàng đã đăng nhập.
- Giỏ hàng có ít nhất một sản phẩm.
- Sản phẩm và giá đang có hiệu lực.
- Có phương thức nhận hàng hợp lệ.
- Môi trường có thể liên hệ các dịch vụ cần thiết.

**Luồng thông thường — giao hàng và thanh toán thành công:**

| Bước | Tác nhân / hệ thống | Hành động |
| --- | --- | --- |
| 1 | Khách hàng | Mở giỏ hàng và chọn tiếp tục đặt hàng. |
| 2 | Hệ thống | Kiểm tra giỏ hàng, giá và khả năng cung cấp sản phẩm. |
| 3 | Khách hàng | Chọn hoặc nhập địa chỉ giao hàng. |
| 4 | Hệ thống | Xác minh địa chỉ có thể giao và tính phí giao hàng. |
| 5 | Khách hàng | Chọn phương thức thanh toán được hỗ trợ. |
| 6 | Hệ thống | Hiển thị tổng tiền cuối cùng và các khoản phí/giảm giá. |
| 7 | Khách hàng | Xem lại thông tin và xác nhận đặt hàng. |
| 8 | Hệ thống | Kiểm tra lại điều kiện quan trọng, tạo đơn ở trạng thái phù hợp và giữ hàng theo chính sách. |
| 9 | Hệ thống / nhà cung cấp thanh toán | Thực hiện yêu cầu thanh toán và nhận kết quả chấp nhận. |
| 10 | Hệ thống | Ghi nhận kết quả, cập nhật đơn theo quy tắc và hiển thị mã đơn cùng xác nhận. |

**Hậu điều kiện minh họa:** có đúng một đơn hàng được tạo cho lần xác nhận; tổng tiền và phương thức nhận hàng được lưu chính xác; trạng thái đơn phản ánh kết quả thanh toán; tồn kho và giao dịch thanh toán nhất quán theo chính sách đã thống nhất.

Không nên viết hậu điều kiện chỉ là “hiển thị thông báo thành công”. Thông báo là một đầu ra; trạng thái dữ liệu và tác động nghiệp vụ mới quyết định hệ thống đã hoàn tất đúng hay chưa.

## 4. Xây dựng các luồng thay thế từ điểm rẽ nhánh

Mỗi nhánh thay thế nên chỉ rõ **bắt đầu ở bước nào, điều kiện nào kích hoạt, các bước riêng, nơi quay lại hoặc kết quả kết thúc**. Ví dụ dưới đây tiếp tục dùng quy trình đặt hàng.

### A1 — Dùng địa chỉ đã lưu

- **Bắt đầu tại bước 3** của luồng thông thường.
- Khách hàng chọn một địa chỉ đã lưu.
- Hệ thống tải địa chỉ và kiểm tra địa chỉ còn hợp lệ, thuộc vùng phục vụ.
- Nếu hợp lệ, hệ thống tiếp tục tại bước 4 để tính phí giao hàng.
- Nếu địa chỉ không còn được hỗ trợ, chuyển sang luồng xử lý địa chỉ không hợp lệ (E2).

Đây là luồng thay thế hợp lệ khi địa chỉ được chấp nhận. Không cần tạo một quy trình đặt hàng hoàn toàn mới; chỉ cần mô tả phần khác biệt và điểm quay lại.

### A2 — Áp dụng mã giảm giá hợp lệ

- **Bắt đầu tại bước 6**, trước khi khách hàng xác nhận tổng tiền.
- Khách hàng nhập mã khuyến mãi.
- Hệ thống kiểm tra thời hạn, điều kiện áp dụng, sản phẩm đủ điều kiện và giới hạn sử dụng.
- Nếu hợp lệ, hệ thống tính lại giảm giá và tổng tiền, hiển thị các khoản tiền sau điều chỉnh.
- Quay lại bước 6 để khách hàng xem tổng tiền mới rồi tiếp tục bước 7.

Điều cần kiểm tra là tổng tiền được tính lại đúng, mã được áp dụng đúng một lần và khách hàng có cơ hội xác nhận số tiền mới. Một thông báo “đã áp dụng mã” không đủ nếu giá trị phải thanh toán vẫn sai.

### A3 — Nhận hàng tại cửa hàng

- **Bắt đầu tại bước 3 hoặc bước 4**, tùy thiết kế màn hình.
- Khách hàng chọn phương thức nhận tại cửa hàng.
- Hệ thống hiển thị các điểm nhận hàng khả dụng.
- Khách hàng chọn một điểm nhận; hệ thống kiểm tra điểm đó có thể phục vụ đơn.
- Phí giao hàng được thay bằng chính sách phí nhận hàng tương ứng (ví dụ 0 VND theo quy tắc giả định).
- Tiếp tục tại bước 5 để chọn phương thức thanh toán.

Nhánh này vẫn là luồng thành công, nhưng dữ liệu đơn và hậu điều kiện khác: đơn phải lưu đúng điểm nhận, không tạo yêu cầu giao đến địa chỉ nhà nếu quy tắc nhận tại cửa hàng không cần giao tận nơi.

### A4 — Chọn phương thức thanh toán khác

- **Bắt đầu tại bước 5**.
- Khách hàng chọn một phương thức khác trong danh sách được hỗ trợ.
- Hệ thống kiểm tra phương thức có khả dụng với đơn và khu vực hiện tại.
- Nếu được hỗ trợ, hệ thống tiếp tục theo bước 6 với các quy tắc phí hoặc xác thực riêng của phương thức đó.

Không nên chỉ kiểm tra rằng phương thức xuất hiện trong danh sách. Cần kiểm tra phương thức đó có thể được dùng trong đúng điều kiện và có tạo ra trạng thái giao dịch đúng hay không.

## 5. Xác định tình huống không hợp lệ và luồng ngoại lệ

Một luồng ngoại lệ tốt không dừng ở câu “hiển thị lỗi”. Nó mô tả điều kiện phát sinh, phản hồi, trạng thái sau xử lý và cách tiếp tục nếu có thể.

### E1 — Giỏ hàng rỗng hoặc đã hết hiệu lực

- **Phát hiện tại bước 2:** giỏ hàng không còn sản phẩm hoặc phiên giỏ hàng đã hết hạn.
- Hệ thống không tạo đơn hàng.
- Hệ thống thông báo giỏ hàng cần được cập nhật và đưa người dùng về nơi có thể xem lại sản phẩm.
- Kết quả mong đợi: không có đơn hàng mới, không giữ tồn kho và không phát sinh giao dịch thanh toán.

### E2 — Địa chỉ không hợp lệ hoặc ngoài vùng phục vụ

- **Phát hiện tại bước 4:** địa chỉ thiếu trường bắt buộc, sai định dạng hoặc nằm ngoài khu vực giao hàng.
- Hệ thống nêu trường cần sửa hoặc thông báo khu vực chưa được phục vụ.
- Người dùng có thể nhập địa chỉ khác hoặc chọn phương thức nhận hàng khác nếu nghiệp vụ cho phép.
- Kết quả mong đợi: không xác nhận đơn với phí giao hàng không hợp lệ.

### E3 — Mã giảm giá không hợp lệ

- **Phát hiện tại nhánh A2:** mã không tồn tại, hết hạn, vượt giới hạn hoặc không áp dụng cho sản phẩm.
- Hệ thống từ chối mã và giải thích ở mức người dùng có thể hành động.
- Quy tắc cần xác định: giữ nguyên giỏ hàng và tổng tiền trước giảm giá; người dùng có thể sửa mã, bỏ mã hoặc tiếp tục không dùng mã.
- Kết quả mong đợi: mã bị từ chối không làm thay đổi tổng tiền sai hoặc tạo giảm giá ngoài chính sách.

Một mã không hợp lệ thường là lỗi dữ liệu đầu vào nhưng không nhất thiết làm hỏng toàn bộ quy trình đặt hàng. Người dùng có thể tiếp tục mà không có mã. Vì vậy đây có thể là một nhánh từ chối có khả năng phục hồi, thay vì kết thúc mọi luồng đặt hàng.

### E4 — Sản phẩm hết hàng trước khi xác nhận

- **Phát hiện tại bước 2 hoặc bước 8:** sản phẩm vừa hết hàng hoặc số lượng còn lại thấp hơn số lượng đặt.
- Hệ thống không xác nhận số lượng vượt quá khả năng cung cấp.
- Hệ thống thông báo sản phẩm/số lượng cần điều chỉnh và cập nhật giỏ hàng theo quy tắc.
- Kết quả mong đợi: không tạo đơn đã xác nhận cho số lượng không thể cung cấp; không giữ tồn kho âm.

Điểm quan trọng là kiểm tra lại tồn kho ở thời điểm thích hợp. Một lần hiển thị “còn hàng” trước đó không đảm bảo hàng vẫn còn khi khách hàng xác nhận.

### E5 — Thanh toán bị từ chối

- **Phát hiện tại bước 9:** nhà cung cấp trả về kết quả từ chối rõ ràng.
- Hệ thống không đánh dấu đơn là đã thanh toán.
- Hệ thống thông báo phương thức thanh toán không thành công và hướng dẫn chọn phương thức khác hoặc thử lại theo chính sách.
- Hệ thống xử lý phần tồn kho đã giữ theo quy tắc đã xác nhận: tiếp tục giữ trong thời hạn cho phép hoặc giải phóng.
- Kết quả mong đợi: không có trạng thái đơn “đã thanh toán” khi giao dịch bị từ chối; không ghi nhận thu tiền thành công.

### E6 — Cổng thanh toán timeout hoặc phản hồi không xác định

- **Phát hiện tại bước 9:** hệ thống không nhận được phản hồi đúng hạn.
- Không thể mặc định rằng thanh toán thất bại: nhà cung cấp có thể đã xử lý giao dịch nhưng phản hồi bị mất trên đường truyền.
- Hệ thống cần tra cứu trạng thái giao dịch bằng mã tham chiếu hoặc khóa idempotency theo thiết kế.
- Trong lúc chưa biết kết quả, đơn có thể ở trạng thái chờ xác minh; hệ thống không được tạo một lần thu tiền mới chỉ vì người dùng nhấn lại.
- Kết quả mong đợi: trạng thái cuối cùng phản ánh giao dịch thực tế; thao tác lặp không tạo thanh toán hoặc đơn hàng trùng.

Đây là ví dụ cho thấy “lỗi kỹ thuật” cần được mô tả như một luồng nghiệp vụ. Nếu yêu cầu chỉ ghi “khi timeout thì báo lỗi”, nhóm chưa biết đơn hàng có tồn tại không, tồn kho có bị giữ không và khách hàng có thể thử lại an toàn hay không.

### E7 — Người dùng gửi yêu cầu nhiều lần

- **Phát hiện khi gửi xác nhận lặp:** người dùng nhấn nút nhiều lần, trình duyệt gửi lại request hoặc mạng khiến client retry.
- Hệ thống dùng cơ chế chống xử lý trùng phù hợp, ví dụ khóa idempotency hoặc mã yêu cầu duy nhất.
- Kết quả mong đợi: cùng một thao tác logic không tạo nhiều đơn hoặc nhiều giao dịch thu tiền.

Không nên giả định nút bị vô hiệu hóa trên giao diện là đủ. Request có thể được gửi từ nhiều tab, client khác hoặc retry ở tầng mạng.

### E8 — Phiên đăng nhập hết hạn trong lúc đặt hàng

- **Phát hiện trước bước xác nhận hoặc khi gửi yêu cầu:** phiên không còn hợp lệ.
- Hệ thống yêu cầu xác thực lại theo chính sách.
- Sau khi xác thực lại, dữ liệu giỏ hàng và thông tin người dùng được xử lý theo quy tắc lưu giữ phiên.
- Kết quả mong đợi: yêu cầu không được thực hiện dưới danh tính không còn được xác thực; không tạo đơn ngoài ý muốn.

## 6. Sơ đồ tổng quan các nhánh

Sơ đồ dưới đây giản lược luồng đặt hàng và chỉ thể hiện một số điểm rẽ nhánh quan trọng. Các nhánh A là biến thể hợp lệ; các nhánh E mô tả điều kiện bị từ chối hoặc sự cố cần xử lý.

```mermaid
flowchart TD
    S([Bắt đầu]) --> C[Kiểm tra giỏ hàng]
    C -->|Có hàng và còn hiệu lực| A[Chọn cách nhận hàng]
    C -->|Giỏ rỗng / hết hạn| E1[Thông báo, không tạo đơn]
    A -->|Giao hàng| D[Kiểm tra địa chỉ]
    A -->|Nhận tại cửa hàng - A3| P[Chọn điểm nhận]
    D -->|Địa chỉ hợp lệ| F[Tính phí và tổng tiền]
    D -->|Ngoài vùng / sai dữ liệu - E2| E2[Cho sửa địa chỉ]
    P --> F
    F --> V{Mã giảm giá?}
    V -->|Không dùng| T[Chọn thanh toán]
    V -->|Mã hợp lệ - A2| R[Tính lại tổng tiền]
    R --> T
    V -->|Mã không hợp lệ - E3| X[Thông báo, giữ tổng tiền đúng]
    X --> T
    T --> Q{Kết quả thanh toán}
    Q -->|Chấp nhận| OK[Đơn được xác nhận]
    Q -->|Từ chối - E5| NO[Không ghi nhận đã thanh toán]
    Q -->|Timeout - E6| WAIT[Chờ xác minh giao dịch]
    OK --> FIN([Kết thúc])
    E1 --> FIN
    NO --> FIN
    WAIT --> FIN
```

Sơ đồ không thay thế đặc tả chi tiết. Khi viết test case, vẫn cần ghi rõ bước nào kiểm tra lại dữ liệu, nhánh nào quay về luồng chính và trạng thái nào phải được giữ hoặc hoàn tác.

## 7. Từ mô tả luồng sang kịch bản kiểm thử

Một cách thực tế là lập bảng các luồng trước, sau đó chuyển từng luồng thành một hoặc nhiều kịch bản. Mỗi kịch bản cần có điều kiện kích hoạt, dữ liệu, hành động và kết quả mong đợi.

| Mã kịch bản | Luồng / điều kiện | Kết quả mong đợi chính |
| --- | --- | --- |
| SC-01 | Luồng thông thường: giao hàng, thanh toán thành công | Một đơn được xác nhận; tổng tiền và trạng thái chính xác |
| SC-02 | A1: chọn địa chỉ đã lưu hợp lệ | Địa chỉ đúng được dùng; tiếp tục tính phí và đặt hàng |
| SC-03 | A2: mã giảm giá hợp lệ | Mức giảm và tổng tiền được tính đúng; người dùng xác nhận số tiền mới |
| SC-04 | A3: nhận tại cửa hàng | Lưu đúng điểm nhận; áp dụng đúng chính sách phí |
| SC-05 | A4: phương thức thanh toán khác | Phương thức được chấp nhận trong điều kiện phù hợp |
| SC-06 | E1: giỏ hàng rỗng | Không tạo đơn, không giữ hàng, không thanh toán |
| SC-07 | E2: địa chỉ ngoài vùng phục vụ | Không xác nhận giao hàng; cho phép sửa hoặc chọn cách nhận khác nếu có |
| SC-08 | E3: mã giảm giá hết hạn | Từ chối mã; tổng tiền không bị giảm sai |
| SC-09 | E4: hàng hết trước khi xác nhận | Không xác nhận vượt số lượng; không giữ tồn kho âm |
| SC-10 | E5: thanh toán bị từ chối | Không đánh dấu đã thanh toán; xử lý giữ hàng theo chính sách |
| SC-11 | E6: thanh toán timeout | Không thu tiền trùng; trạng thái chờ được xử lý và đối soát |
| SC-12 | E7: gửi xác nhận lặp | Một thao tác logic chỉ tạo tối đa một đơn/giao dịch |
| SC-13 | E8: phiên hết hạn | Yêu cầu chưa xác thực bị từ chối; dữ liệu được giữ theo quy tắc |

Không phải mỗi nhánh luôn tương ứng đúng một test case. Một nhánh có thể cần nhiều ca với dữ liệu biên hoặc vai trò khác nhau. Ngược lại, một ca có thể kiểm tra nhiều bước của cùng một đường đi nếu mục tiêu và kết quả vẫn rõ ràng.

### 7.1. Đánh dấu điểm bắt đầu và điểm quay lại

Khi luồng thay thế bắt đầu ở một bước giữa luồng chính, ghi tham chiếu rõ ràng, ví dụ “A2 bắt đầu tại bước 6, sau khi áp dụng mã hợp lệ quay lại bước 6 để xác nhận tổng tiền”. Điều này giúp người viết test case không vô tình bỏ qua các bước trước hoặc sau nhánh.

Nếu một nhánh kết thúc sớm, hãy ghi hậu điều kiện của nó. Ví dụ, khi giỏ hàng rỗng, không chỉ kiểm tra thông báo mà còn xác minh không có đơn mới hoặc giao dịch thanh toán.

### 7.2. Phân biệt dữ liệu không hợp lệ với lỗi hệ thống

Một mã giảm giá hết hạn là đầu vào không đáp ứng quy tắc nghiệp vụ. Cổng thanh toán timeout là sự cố giao tiếp. Cả hai đều có thể làm nhánh chính không tiếp tục, nhưng cách kiểm tra khác nhau:

- Với dữ liệu không hợp lệ, xác minh quy tắc kiểm tra, thông báo, khả năng sửa dữ liệu và việc không tạo tác động trái phép.
- Với sự cố hệ thống, xác minh timeout, retry, trạng thái chưa xác định, ghi log, phục hồi và tính nhất quán của giao dịch.

Gộp hai loại này vào một ca “đặt hàng thất bại” sẽ làm mất thông tin quan trọng về nguyên nhân và cách hệ thống cần phản ứng.

## 8. Kỹ thuật thiết kế kiểm thử hữu ích cho các nhánh

### 8.1. Phân vùng tương đương

Chia dữ liệu thành các nhóm được xử lý theo cùng một quy tắc, rồi chọn đại diện cho mỗi nhóm. Ví dụ với mã giảm giá:

| Nhóm dữ liệu | Ví dụ | Kỳ vọng |
| --- | --- | --- |
| Mã tồn tại, còn hạn, đủ điều kiện | `SALE10` hợp lệ với sản phẩm trong giỏ | Được áp dụng đúng mức giảm |
| Mã không tồn tại | `UNKNOWN` | Bị từ chối; không thay đổi tổng tiền |
| Mã hết hạn | Mã có ngày hết hạn trước ngày hiện tại | Bị từ chối |
| Mã chưa đến thời gian hiệu lực | Mã chỉ có hiệu lực từ ngày mai | Bị từ chối hoặc thông báo chưa đến hạn theo yêu cầu |
| Mã đúng nhưng sản phẩm không đủ điều kiện | Mã chỉ áp dụng cho nhóm hàng khác | Bị từ chối cho sản phẩm đó |

Các nhóm trên chỉ là ví dụ. Quy tắc thực tế có thể cho phép mã chưa đến hạn được lưu trước hoặc hiển thị lý do khác; expected result phải lấy từ yêu cầu đã thống nhất.

### 8.2. Giá trị biên

Luồng thường có điều kiện ngưỡng: số lượng tối thiểu, giá trị đơn tối thiểu để miễn phí giao hàng, giới hạn số lần dùng mã hoặc thời điểm hết hạn. Hãy kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng.

Ví dụ, mã giảm giá yêu cầu đơn hàng từ 500.000 VND:

| Giá trị đơn | Kỳ vọng nếu điều kiện là “từ 500.000 VND trở lên” |
| ---: | --- |
| 499.999 VND | Không đủ điều kiện |
| 500.000 VND | Đủ điều kiện |
| 500.001 VND | Đủ điều kiện |

Đối với thời gian, kiểm tra ngay trước, đúng thời điểm và ngay sau thời điểm hết hạn theo múi giờ và quy tắc thời gian đã xác định. Không dùng đồng hồ của máy kiểm thử một cách ngầm định nếu hệ thống áp dụng múi giờ khác.

### 8.3. Bảng quyết định

Khi kết quả phụ thuộc vào nhiều điều kiện, bảng quyết định giúp tránh bỏ sót tổ hợp. Ví dụ rút gọn cho việc áp dụng mã:

| Điều kiện / quy tắc | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Mã tồn tại | Có | Có | Không | Có |
| Mã còn hạn | Có | Không | — | Có |
| Đơn đủ điều kiện | Có | — | — | Không |
| Áp dụng giảm giá | Có | Không | Không | Không |
| Tổng tiền được giảm | Có | Không | Không | Không |
| Hiển thị lý do từ chối | — | Hết hạn | Không tồn tại | Không đủ điều kiện |

Ký hiệu `—` nghĩa là điều kiện không cần xét để quyết định trong quy tắc đó. Khi xây dựng bảng thực tế, cần thêm các điều kiện như giới hạn lượt dùng, người dùng đủ điều kiện, sản phẩm bị loại trừ và khả năng cộng dồn mã nếu nghiệp vụ có quy định.

### 8.4. Kiểm thử chuyển trạng thái

Các nhánh nghiệp vụ thường làm thay đổi trạng thái. Hãy xác định trạng thái trước, sự kiện kích hoạt và trạng thái sau.

| Trạng thái hiện tại | Sự kiện / điều kiện | Trạng thái tiếp theo mong đợi |
| --- | --- | --- |
| Giỏ hàng đang hoạt động | Khách hàng xác nhận đơn hợp lệ | Đơn được tạo ở trạng thái chờ xử lý/thanh toán theo thiết kế |
| Đơn chờ thanh toán | Nhà cung cấp xác nhận thanh toán | Đơn chuyển sang trạng thái đã thanh toán/xác nhận theo quy tắc |
| Đơn chờ thanh toán | Nhà cung cấp từ chối | Đơn giữ trạng thái chờ hoặc chuyển sang thất bại/hủy theo chính sách |
| Đơn chờ thanh toán | Không nhận được phản hồi | Đơn chuyển sang trạng thái chờ xác minh hoặc trạng thái được quy định |
| Đơn đã thanh toán | Client gửi lại cùng yêu cầu | Không tạo giao dịch hoặc đơn mới |

Không nên tự đặt tên trạng thái cho sản phẩm thật. Bảng này là cách diễn đạt logic cần được xác nhận. Đặc biệt, `timeout` không nhất thiết tương đương `declined`; hệ thống có thể chưa biết nhà cung cấp đã xử lý hay chưa.

### 8.5. Bao phủ nhánh và đường đi

Một cách đánh giá mức độ bao phủ là xem các nhánh được yêu cầu đã có ca kiểm thử hay chưa. Ví dụ, nếu luồng đặt hàng có các nhánh giao hàng, nhận tại cửa hàng, mã hợp lệ, mã không hợp lệ, thanh toán chấp nhận, từ chối và timeout, cần có cách chứng minh mỗi nhánh quan trọng đã được thực hiện hoặc được ghi rõ chưa thể thực hiện.

Bao phủ nhánh không đồng nghĩa với kiểm tra mọi tổ hợp có thể. Nếu có 5 điều kiện độc lập, số tổ hợp có thể tăng rất nhanh. Hãy ưu tiên tổ hợp dựa trên rủi ro, quy tắc nghiệp vụ và khả năng tương tác giữa các điều kiện. Ghi rõ các tổ hợp bị loại trừ và lý do.

## 9. Viết một ca kiểm thử từ luồng

Một ca kiểm thử có thể dùng cấu trúc sau:

```text
Test ID:
Tên ca kiểm thử:
Yêu cầu / tiêu chí liên quan:
Luồng: Main / Alternative A# / Exception E#
Điều kiện tiên quyết:
Dữ liệu kiểm thử:
Các bước thực hiện:
Kết quả mong đợi ở từng bước quan trọng:
Hậu điều kiện / trạng thái dữ liệu:
Bằng chứng cần thu thập:
```

Ví dụ:

```text
Test ID: ORDER-E6-01
Tên: Không tạo giao dịch thu tiền trùng khi phản hồi thanh toán timeout
Yêu cầu: Sau timeout, hệ thống phải xác minh trạng thái giao dịch trước khi thử thu tiền lại.
Luồng: Exception E6 tại bước 9
Điều kiện tiên quyết:
- Khách hàng đã đăng nhập và có giỏ hàng hợp lệ.
- Nhà cung cấp thanh toán test có thể mô phỏng đã nhận yêu cầu nhưng phản hồi bị timeout.
Dữ liệu:
- Mã giỏ hàng và mã yêu cầu duy nhất.
- Số tiền thanh toán đã xác định.
Bước thực hiện:
1. Xác nhận đặt hàng và gửi yêu cầu thanh toán.
2. Mô phỏng timeout sau khi nhà cung cấp đã ghi nhận yêu cầu.
3. Gửi lại cùng yêu cầu hoặc làm mới trang theo cách người dùng có thể thực hiện.
4. Kiểm tra trạng thái giao dịch và đơn hàng.
Kết quả mong đợi:
- Hệ thống không gửi một giao dịch thu tiền mới cho cùng thao tác logic.
- Đơn ở trạng thái chờ xác minh cho đến khi có kết quả đáng tin cậy.
- Sau đối soát, trạng thái đơn phản ánh đúng kết quả từ nhà cung cấp.
Hậu điều kiện:
- Tối đa một giao dịch thu tiền cho cùng mã yêu cầu.
Bằng chứng:
- Mã đơn, mã giao dịch, log correlation và số lần gửi yêu cầu.
```

Ví dụ này cần môi trường giả lập có thể điều khiển thời điểm mất phản hồi. Không nên thực hiện thử nghiệm tạo giao dịch thật chỉ để mô phỏng timeout. Dữ liệu và bằng chứng phải được tạo trong môi trường test được phép.

## 10. Tiêu chí chấp nhận cho các luồng

Tiêu chí chấp nhận (*acceptance criteria*) mô tả điều kiện có thể quan sát để xác định một yêu cầu đã được đáp ứng. Tiêu chí nên bao phủ luồng chính và các nhánh quan trọng, không chỉ nêu một kết quả chung như “đặt hàng thành công”.

Ví dụ theo cấu trúc Given–When–Then:

**Luồng thông thường**

```text
Given khách hàng đã đăng nhập, giỏ hàng có sản phẩm còn hàng
And địa chỉ giao thuộc vùng phục vụ
And phương thức thanh toán được hỗ trợ
When khách hàng xác nhận đơn và thanh toán được chấp nhận
Then hệ thống tạo đúng một đơn hàng
And tổng tiền, địa chỉ và phương thức thanh toán được lưu chính xác
And đơn có trạng thái phản ánh thanh toán thành công
And khách hàng nhận được mã đơn
```

**Luồng thay thế — nhận tại cửa hàng**

```text
Given khách hàng có giỏ hàng hợp lệ
And có ít nhất một điểm nhận hàng khả dụng
When khách hàng chọn nhận tại cửa hàng và xác nhận đơn
Then đơn lưu đúng điểm nhận
And hệ thống áp dụng chính sách phí nhận hàng
And không tạo yêu cầu giao tận địa chỉ nhà
```

**Tình huống không hợp lệ — mã giảm giá hết hạn**

```text
Given khách hàng có giỏ hàng hợp lệ
And mã giảm giá đã hết hạn
When khách hàng áp dụng mã
Then hệ thống từ chối mã và hiển thị thông tin phù hợp
And tổng tiền không bị giảm
And khách hàng có thể tiếp tục mà không dùng mã nếu chính sách cho phép
```

**Ngoại lệ — thanh toán timeout**

```text
Given đơn đang chờ thanh toán
And nhà cung cấp đã nhận yêu cầu nhưng phản hồi không đến đúng hạn
When hệ thống xử lý timeout và khách hàng thử lại cùng thao tác
Then hệ thống tra cứu trạng thái giao dịch theo mã tham chiếu
And không tạo giao dịch thu tiền trùng
And đơn giữ trạng thái chờ cho đến khi kết quả được xác minh
```

Các ví dụ trên giả định chính sách cụ thể để minh họa. Nếu sản phẩm có chính sách khác, cần cập nhật tiêu chí trước khi viết test case. Given–When–Then là cách diễn đạt tiêu chí; bản thân định dạng này không đảm bảo yêu cầu đã đủ rõ.

## 11. Những lỗi thường gặp khi mô tả luồng

| Lỗi mô tả | Vì sao gây khó cho kiểm thử | Cách cải thiện |
| --- | --- | --- |
| Chỉ mô tả luồng thông thường | Bỏ sót biến thể hợp lệ và lỗi quan trọng | Liệt kê điểm rẽ nhánh, điều kiện và ngoại lệ |
| Gọi mọi nhánh khác luồng chính là lỗi | Có thể từ chối nhầm một lựa chọn nghiệp vụ hợp lệ | Xác định nhánh có được nghiệp vụ cho phép hay phải bị từ chối |
| Viết “hệ thống báo lỗi” | Không biết thông báo gì, trạng thái nào và có phục hồi được không | Mô tả phản hồi, trạng thái, tác động phụ và bước tiếp theo |
| Không đánh số hoặc tham chiếu bước | Không biết nhánh bắt đầu và quay lại ở đâu | Ghi rõ bước nguồn, điểm nhập lại và kết thúc |
| Không ghi hậu điều kiện | Chỉ kiểm tra giao diện, bỏ qua dữ liệu và giao dịch | Xác định trạng thái sau mỗi kết quả |
| Không phân biệt từ chối thanh toán với timeout | Có thể đánh dấu sai đơn hoặc thu tiền trùng | Mô tả riêng kết quả rõ ràng và kết quả chưa xác định |
| Không kiểm tra thao tác lặp | Có thể tạo đơn hoặc giao dịch trùng | Kiểm tra idempotency, retry và trạng thái cuối |
| Dùng tiêu chí “hoạt động đúng” | Không thể xác định PASS/FAIL | Viết điều kiện có thể quan sát và đo lường |
| Để giả định ẩn trong test data | Người khác không tái hiện được kết quả | Ghi tiền điều kiện, dữ liệu và chính sách liên quan |

## 12. Checklist rà soát trước khi tạo test case

Với mỗi yêu cầu nghiệp vụ, hãy rà soát:

1. **Mục tiêu:** Luồng đang phục vụ mục tiêu nào của người dùng hoặc hệ thống?
2. **Luồng chính:** Đã mô tả con đường tiêu biểu từ tiền điều kiện đến hậu điều kiện chưa?
3. **Điểm rẽ nhánh:** Mỗi lựa chọn hoặc điều kiện quan trọng đã có nhánh riêng chưa?
4. **Tính hợp lệ:** Nhánh nào được nghiệp vụ cho phép; đầu vào nào phải bị từ chối?
5. **Ngoại lệ:** Đã xét lỗi phụ thuộc, timeout, mất kết nối, hết phiên và thao tác lặp chưa?
6. **Tham chiếu bước:** Mỗi nhánh có điểm bắt đầu, điểm quay lại hoặc điểm kết thúc rõ chưa?
7. **Kết quả:** Đã xác định thông báo, trạng thái, dữ liệu và tác động phụ mong đợi chưa?
8. **Khả năng phục hồi:** Người dùng có thể sửa dữ liệu, thử lại, hủy hoặc tiếp tục bằng cách khác không?
9. **Tính nhất quán:** Đơn hàng, tồn kho, thanh toán và thông báo có thể được kiểm tra độc lập không?
10. **Truy vết:** Mỗi kịch bản có liên kết đến yêu cầu hoặc tiêu chí chấp nhận tương ứng không?
11. **Ưu tiên:** Nhánh nào có rủi ro cao hoặc tác động lớn cần được kiểm tra trước?

Không nhất thiết phải mô tả mọi tổ hợp hiếm thành một luồng riêng. Hãy chọn nhánh dựa trên quy tắc nghiệp vụ, rủi ro, tần suất sử dụng và tác động khi xảy ra sai lệch. Nếu một quy tắc chưa được xác nhận, đánh dấu là câu hỏi cần làm rõ thay vì tự biến giả định thành expected result.

## 13. Bài tập tự kiểm tra

Một cửa hàng trực tuyến có yêu cầu: khách hàng có thể mua sản phẩm còn hàng, chọn giao hàng hoặc nhận tại cửa hàng và thanh toán bằng phương thức được hỗ trợ. Mã giảm giá chỉ được áp dụng khi còn hiệu lực và đơn đáp ứng điều kiện. Nếu thanh toán bị từ chối, đơn không được đánh dấu đã thanh toán.

Hãy phân loại các tình huống sau thành **luồng thông thường**, **luồng thay thế**, **tình huống không hợp lệ** hoặc **luồng ngoại lệ**. Sau đó nêu một kết quả mong đợi cần kiểm tra.

**Tình huống A.** Khách hàng dùng địa chỉ nhà đã lưu, giỏ hàng hợp lệ và thanh toán thành công.

**Tình huống B.** Khách hàng chọn nhận tại cửa hàng thay vì giao tận nhà; điểm nhận còn khả dụng.

**Tình huống C.** Khách hàng nhập mã giảm giá đã hết hạn, hệ thống từ chối mã và vẫn cho phép đặt hàng với giá gốc.

**Tình huống D.** Sản phẩm hết hàng sau khi khách hàng mở giỏ nhưng trước khi xác nhận đơn.

**Tình huống E.** Nhà cung cấp thanh toán đã nhận giao dịch nhưng phản hồi bị timeout.

**Tình huống F.** Khách hàng nhấn xác nhận hai lần do trang phản hồi chậm.

<details>
<summary>Gợi ý đáp án</summary>

- **A — Luồng thông thường** nếu đây là con đường tiêu biểu đã được đặc tả. Kết quả: một đơn được xác nhận với địa chỉ đã lưu và dữ liệu thanh toán chính xác.
- **B — Luồng thay thế.** Đây là lựa chọn nghiệp vụ hợp lệ. Kết quả: đơn lưu đúng điểm nhận và áp dụng chính sách phí tương ứng.
- **C — Tình huống không hợp lệ có khả năng phục hồi.** Mã bị từ chối nhưng quy trình mua hàng có thể tiếp tục. Kết quả: tổng tiền không bị giảm và người dùng được thông báo phù hợp.
- **D — Tình huống không hợp lệ do trạng thái nghiệp vụ thay đổi.** Kết quả: không xác nhận số lượng không còn hàng và không giữ tồn kho âm.
- **E — Luồng ngoại lệ kỹ thuật với kết quả chưa xác định.** Kết quả: hệ thống xác minh giao dịch, không thu tiền trùng và giữ trạng thái phù hợp trong lúc chờ.
- **F — Luồng ngoại lệ/điều kiện cạnh tranh cần kiểm tra.** Kết quả: cùng một thao tác logic không tạo hai đơn hoặc hai giao dịch.

</details>

## Ghi nhớ

Luồng thông thường mô tả con đường tiêu biểu để đạt mục tiêu. Luồng thay thế mô tả những cách khác vẫn được nghiệp vụ cho phép. Tình huống không hợp lệ và luồng ngoại lệ mô tả điều kiện bị từ chối hoặc sự cố mà hệ thống phải xử lý có kiểm soát. Khi viết yêu cầu, hãy chỉ rõ **điều kiện kích hoạt, bước bắt đầu, điểm quay lại hoặc kết thúc, kết quả mong đợi và trạng thái sau xử lý**. Khi chuyển các luồng thành test case, hãy kiểm tra cả hành vi nhìn thấy được lẫn dữ liệu và tác động nghiệp vụ để kết luận có căn cứ.
