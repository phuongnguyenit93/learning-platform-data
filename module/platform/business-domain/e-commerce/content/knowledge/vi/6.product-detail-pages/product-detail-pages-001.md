# Xác định thông tin phải có trên trang chi tiết sản phẩm

> Trọng tâm của trang chi tiết sản phẩm là giúp khách biết chính xác mình đang cân nhắc mua thứ gì, với điều kiện nào và sẽ được thực hiện cam kết ra sao. Nguyên tắc cốt lõi: nội dung đang hiển thị phải gắn đúng sản phẩm, biến thể, quy cách và bên chào bán; xem thấy giá hoặc còn hàng chưa đồng nghĩa với đã chốt giá, giữ hàng hay được nhận đơn.

## Mục tiêu học tập

- Phân lớp thông tin của sản phẩm, biến thể, chào bán và ngữ cảnh mua để không hiển thị một lời hứa chung cho các lựa chọn khác nhau.
- Xác định dữ liệu tối thiểu giúp khách chọn đúng mặt hàng bán được, đơn vị mua, mức giá áp dụng và điều kiện nhận hàng.
- Chuyển thông tin về giá, ưu đãi, khả dụng và hậu mãi thành quy tắc có thể kiểm chứng ở từng điểm chốt.
- Viết tiêu chí nghiệm thu cho trang chi tiết khi khách đổi lựa chọn, tranh mua chiếc cuối, gửi lại yêu cầu và trả một phần đơn đã có ưu đãi.
- Đối chiếu nội dung trước mua với bản chốt dòng đơn để tính được tiền phải trả và quyền được hoàn mà không lấy dữ liệu hiện tại thay cho lịch sử.

## 1. Trang chi tiết đang hỗ trợ quyết định nào?

Trang chi tiết sản phẩm không chỉ là một bản mô tả có ảnh và nút mua. Khách thường cần trả lời năm câu hỏi: **đây có đúng thứ tôi cần không; tôi đang chọn đúng phiên bản nào; tôi phải trả theo điều kiện nào; có thể nhận ở đâu và khi nào; nếu không đáp ứng đúng cam kết thì xử lý thế nào?**

Các câu hỏi ấy cần dữ liệu có ý nghĩa nghiệp vụ, không chỉ cần nhiều trường. Với áo, khách phải phân biệt bảng cỡ tham khảo với cỡ đang chọn. Với hộp sáu chiếc, khách phải biết giá đang tính cho cả hộp hay cho một chiếc. Với sản phẩm số, khách cần biết mình mua một tệp, một quyền truy cập có thời hạn hay một suất hữu hạn. Với sàn, thương hiệu trên ảnh chưa cho biết nhà bán nào đang nhận cam kết giao hàng.

Bài này tập trung vào nội dung và hành vi bán hàng trên trang chi tiết. Không nhắc lại kỹ thuật BA tổng quát; cũng không biến mọi mô tả thành thiết kế cơ sở dữ liệu hoặc yêu cầu một bố cục giao diện cố định. Một cửa hàng có thể trình bày theo nhiều cách, nhưng không được làm mất các khác biệt quyết định giá, hàng và quyền lợi của khách.

### 1.1. Thông tin bắt buộc theo giao dịch, không phải mọi trường đều bắt buộc cho mọi sản phẩm

Một thông tin trở thành bắt buộc khi thiếu nó khiến khách không thể xác định đối tượng mua, chi phí hoặc điều kiện thực hiện có ảnh hưởng đáng kể. Ví dụ, dung tích là thông tin nhận diện thiết yếu của bình; số vị trí khắc tên là điều kiện của dịch vụ cá nhân hóa; địa chỉ nhận cần để tính khả năng giao nhưng không nhất thiết phải thu đầy đủ ngay khi khách mới đọc thông số.

| Quyết định của khách | Thông tin phải đủ để ra quyết định | Dấu hiệu đặc tả còn thiếu |
|---|---|---|
| Mặt hàng có phù hợp nhu cầu? | Công dụng, thông số quyết định, giới hạn sử dụng, thành phần đi kèm | Ảnh có nhiều phụ kiện nhưng không nói phụ kiện nào được bán kèm |
| Chọn lựa chọn nào? | Biến thể hợp lệ, quy cách, đơn vị bán và khác biệt giữa lựa chọn | Màu đã đổi nhưng giá và ảnh vẫn thuộc màu trước |
| Có thể mua với điều kiện nào? | Giá theo lựa chọn, điều kiện ưu đãi, khoản cộng đã biết và phần còn phải xác định | Một mức giảm được thể hiện như chắc chắn dù cần mã hoặc ngưỡng giỏ |
| Có thể nhận theo mong muốn? | Cách nhận, điều kiện khu vực, trạng thái khả dụng và căn cứ dự kiến giao | “Còn hàng” được hiểu là giao được mọi địa chỉ |
| Khi có vấn đề sẽ làm gì? | Bên chịu trách nhiệm, phạm vi hủy/đổi/trả và căn cứ hoàn tiền | Chỉ có khẩu hiệu “đổi trả dễ dàng”, không biết điều kiện của loại hàng đang chọn |

Không đánh đồng **đầy đủ nội dung** với **bắt khách đọc hết mọi nội dung trước khi thao tác**. Những điều kiện làm thay đổi đối tượng mua hoặc tổng phải trả cần xuất hiện đúng lúc khách chọn và xác nhận. Thông số dài, hướng dẫn hoặc chính sách chi tiết có thể có phần mở rộng, miễn là thông tin tóm tắt không mâu thuẫn hoặc che điều kiện trọng yếu.

### 1.2. Tách ba mức chắc chắn

1. **Thông tin mô tả:** giải thích sản phẩm hoặc quy cách, chẳng hạn dung tích 500 ml và hộp có hai bình. Thông tin này vẫn cần đúng phạm vi, nhưng không phải kết quả giữ hàng.
2. **Kết quả theo điều kiện hiện tại:** giá của lựa chọn đang xem, dự kiến giao theo khu vực đã chọn, ưu đãi có thể áp dụng khi đạt ngưỡng. Kết quả có thể phải tính lại trước khi chốt.
3. **Điều kiện đã được khách chấp nhận và hệ thống xác nhận:** thuộc về bản chốt giao dịch cụ thể. Phải giữ được bằng chứng để thực hiện đơn, giải quyết trả hàng và giải thích tiền hoàn.

Một trang có thể nói “dự kiến giao trong hai ngày làm việc khi địa chỉ thuộc khu vực A” mà chưa cam kết lịch giao của một đơn chưa được chấp nhận. Nhưng không được dùng chữ “dự kiến” để che việc giá hiển thị thuộc biến thể khác hoặc một khoản phụ thu đã biết nhưng bị giấu.

## 2. Đặt thông tin vào đúng lớp

### 2.1. Sản phẩm, biến thể, chào bán và lần mua

Một sản phẩm có thể có nhiều biến thể; cùng biến thể có thể được nhiều nhà bán chào bán; mỗi lần mua lại có địa chỉ, số lượng, mã ưu đãi hoặc phương thức trả khác nhau. Nếu dùng một khối dữ liệu chung cho cả bốn lớp, trang rất dễ trông nhất quán nhưng phát ra cam kết sai.

| Lớp thông tin | Ví dụ đúng phạm vi | Không được suy ra |
|---|---|---|
| Sản phẩm gốc | Dòng bình giữ nhiệt Mây; mục đích sử dụng; hướng dẫn vệ sinh chung | Mọi dung tích có cùng khối lượng hoặc cùng thời gian giữ nhiệt |
| Biến thể/mặt hàng bán được | Bình xanh 500 ml, hộp hai chiếc; kích thước của đúng lựa chọn | Bình 750 ml còn hàng nên bình 500 ml cũng mua được |
| Chào bán của bên bán | Cửa hàng Sen bán hộp hai chiếc với giá 400.000 đồng; điều kiện trả của chào bán | Nhà bán khác phải giữ nguyên giá và chính sách của Sen |
| Ngữ cảnh xem/mua | Mua hai hộp, địa chỉ thuộc vùng A; mã hiện tại còn hợp lệ | Khách khác hoặc giỏ khác chắc chắn nhận cùng tổng tiền |
| Dòng giao dịch đã chốt | Chào bán, lựa chọn, quy cách, đơn giá, ưu đãi phân bổ, điều kiện đã chấp nhận | Dữ liệu hiện tại của trang được quyền ghi lại lịch sử đơn cũ |

Ở cửa hàng bán trực tiếp, lớp chào bán có thể chỉ có một bên và không cần làm khách chọn nhà bán. Vẫn phải biết ai chịu trách nhiệm và phạm vi của giá/chính sách. Không bỏ khái niệm chỉ vì giao diện không có nút lựa chọn tương ứng.

### 2.2. Xác định đơn vị bán và nội dung nhận được

Cần phân biệt ít nhất ba lượng: **số đơn vị bán khách chọn**, **số thành phần thực tế phải giao** và **lượng nguồn hàng phải giữ**. Một hộp có hai bình, khách chọn số lượng 2 nghĩa là mua hai hộp, nhận bốn bình. Nếu cửa hàng lắp hộp từ bình rời, lượng phải giữ là bốn bình đúng biến thể; nếu là hộp đóng sẵn có nguồn riêng thì giữ hai hộp theo mô hình đã chọn, không trừ cả hộp lẫn bình rời.

Trang nên làm rõ:

- Tên lựa chọn có chứa đơn vị nhận diện cần thiết, ví dụ “Xanh · 500 ml · Hộp 2 chiếc”.
- Giá chính tính cho đơn vị nào và bộ điều khiển số lượng tăng đơn vị nào.
- Thành phần nào nằm trong giá: bình, nắp, phụ kiện, bao bì, dịch vụ hoặc quyền số.
- Đơn vị so sánh nếu có, chẳng hạn giá tương đương mỗi chiếc; không dùng giá so sánh thay cho giá khách phải trả khi mua cả hộp.
- Hạn chế về số lượng tối thiểu, bước số lượng, tổng mức mua nếu có; nêu cả điều kiện trước khi khách thêm một lượng không thể mua.

Nếu ảnh có dây đeo dùng để minh họa nhưng dây đeo bán riêng, phải phân biệt được ảnh minh họa với nội dung hàng nhận. Chú thích “hình mang tính minh họa” chung chung không sửa được một mô tả thành phần vốn gây hiểu rằng dây đã nằm trong gói.

### 2.3. Nhận diện ổn định và thông tin có thể thay đổi

Mã nội bộ không nhất thiết phải phơi ra mọi nơi cho khách, nhưng BA cần chỉ ra dữ liệu nào nối lựa chọn trên trang với dòng giỏ và dòng đơn. Tên “bình xanh” không đủ nếu có hai dung tích; đường dẫn trang cũng không đủ nếu cùng trang đổi được nhiều lựa chọn.

Bản chốt phải giải thích được khách mua đúng phiên bản nào dù sau đó tên sản phẩm, ảnh, nội dung hộp hoặc danh mục thay đổi. Không lấy ảnh mới của một mẫu thay thế để làm bằng chứng mẫu cũ được giao đúng. Việc sửa thông tin sai cần có quy trình xử lý riêng, không phải ghi đè im lặng bản mô tả lịch sử.

## 3. Những nhóm thông tin cần đặc tả trên trang

### 3.1. Nhận diện và mức độ phù hợp

Trang cần đủ thông tin để tránh khách mua nhầm ngay từ đầu. Tập thông số cốt lõi khác nhau theo loại hàng; mục tiêu không phải làm mọi sản phẩm có cùng bảng thông số.

| Nhóm | Câu hỏi kiểm chứng | Ví dụ với bình và ví dụ đối chiếu |
|---|---|---|
| Tên và loại | Khách có biết loại hàng thực sự được bán không? | Bình giữ nhiệt, không phải nắp thay thế; giấy phép phần mềm, không phải thiết bị |
| Thuộc tính quyết định | Thuộc tính nào làm lựa chọn không thể thay thế tự động? | Dung tích, màu, chất liệu tiếp xúc; với áo là cỡ và kiểu dáng |
| Thành phần giao | Khách nhận những gì trong một đơn vị bán? | Hai bình và hai nắp, không gồm dây đeo trong ảnh |
| Tương thích/giới hạn | Trường hợp nào không đáp ứng nhu cầu phổ biến? | Không dùng trong lò vi sóng; phụ kiện chỉ tương thích mẫu đã nêu |
| Chứng cứ minh họa | Ảnh hoặc tài liệu thuộc đúng lựa chọn nào? | Ảnh xanh 500 ml; không gắn ảnh 750 ml mà không có giải thích |
| Hướng dẫn trước mua | Khách cần biết gì để chọn đúng ngay? | Cách đo cỡ; yêu cầu thiết bị để dùng quyền số; dữ liệu phải cung cấp khi khắc tên |

Các phát biểu như “chống nước”, “dùng mọi thiết bị” hoặc “phù hợp mọi lứa tuổi” đều có thể tạo kỳ vọng rộng hơn thông số thực. Nếu cửa hàng sử dụng chúng, phải có phạm vi và căn cứ nội dung đã được xác nhận, không để BA tự viết lời quảng cáo như một sự thật kỹ thuật.

### 3.2. Giá, tiền tệ và phần chi phí chưa xác định

Giá cần đi cùng **lựa chọn**, **đơn vị tính**, **tiền tệ** và **điều kiện áp dụng**. Nếu trang chỉ biết giá tiền hàng, phải phân biệt nó với tổng phải trả gồm giao nhận và khoản cộng khác. Nếu giá trong ví dụ đã bao gồm mọi khoản thuế hoặc phí liên quan tới hàng, phải nói rõ giả định; không tự cộng hoặc bỏ một nghĩa vụ thực tế chưa được xác nhận.

Một đặc tả đủ dùng nên trả lời:

1. Giá đang hiển thị là giá cố định của mặt hàng hay giá “từ” của một tập lựa chọn?
2. Khách đã chọn đủ thuộc tính để xác định giá chưa? Nếu chưa, nút mua cho phép đi tiếp tới kết quả nào?
3. Phí giao, phí dịch vụ, phí cá nhân hóa hoặc khoản thu theo phương thức trả được biết ở thời điểm nào?
4. Khi số lượng hoặc khu vực đổi, bộ thông tin nào phải được tính lại cùng nhau?
5. Nếu điều kiện đổi trước khi chốt, khách được xem chênh lệch và xác nhận lại thế nào?

Không cần tính tổng cuối cùng khi thiếu địa chỉ hoặc thành phần chưa chọn, nhưng phải thể hiện phần nào chưa xác định và vì sao. Không gọi một con số ước tính là “tổng thanh toán” rồi thêm một khoản đã biết ở bước sau mà không cho khách xem lại.

### 3.3. Ưu đãi: quyền được dùng khác với cách quảng bá

“Giảm 10%” không đủ làm quy tắc. Cần xác định ít nhất đối tượng hàng đủ điều kiện, đối tượng khách, ngưỡng, thứ tự tính, giới hạn mức giảm và quan hệ kết hợp với ưu đãi khác. Trang chi tiết có thể chỉ hiển thị tóm tắt, nhưng nội dung tóm tắt phải đúng với bộ điều kiện mà hệ thống kiểm ở giỏ/chốt đơn.

| Nội dung quảng bá | Thông tin cần bổ sung hoặc giới hạn | Kết quả nghiệm thu cần quan sát |
|---|---|---|
| “Giảm 10%” | Chỉ màu xanh 500 ml; phải nhập mã; mức trần theo đơn nếu có | Đổi sang dung tích khác không giữ nhãn giảm như chắc chắn được áp |
| “Mua hai được ưu đãi” | Hai chiếc hay hai hộp? Có cộng các biến thể? | Số lượng 1 hộp hai chiếc không bị kiểm như 1 chiếc nếu chính sách tính theo chiếc |
| “Miễn phí giao” | Khu vực, phương án giao và ngưỡng tính sau hay trước giảm | Khu vực không hỗ trợ không được hiện như có thể nhận miễn phí |
| “Ưu đãi thành viên” | Điều kiện tài khoản đủ quyền và thời điểm xác minh | Khách vãng lai được biết điều kiện, không tự nhận mức giá chưa xác minh |

Trong thiết kế nội dung, không nhất thiết đưa mọi luật kỹ thuật lên trang. Tuy nhiên, khách phải tìm được điều kiện ảnh hưởng trực tiếp tới quyết định mua. Một đường dẫn điều kiện chi tiết không cho phép dòng tóm tắt khẳng định sai phạm vi.

### 3.4. Khả dụng và giao nhận

“Còn hàng” có thể nói rằng cửa hàng đang có lượng khả dụng cho một biến thể ở một phạm vi nguồn cụ thể. Nó không tự chứng minh đủ số lượng khách chọn, giao được khu vực hiện tại hoặc hàng đã được dành riêng. Nếu cửa hàng chỉ kiểm tra lại lượng khi chốt, phải tránh cách hiển thị khiến khách hiểu rằng thêm giỏ là đã giữ.

Phân biệt các trường hợp:

- Tổ hợp không tồn tại: không cho khách chốt một cấu hình chưa từng được cung ứng.
- Biến thể có tồn tại nhưng chưa mở bán: có thể hiển thị thông tin theo chính sách, song không tự biến thành đặt trước.
- Đang mở bán nhưng thiếu lượng: trả đúng lý do theo số lượng và cách nhận; không lấy tồn của cỡ khác bù im lặng.
- Nhận đặt trước: trình bày điều kiện riêng về cam kết, lịch dự kiến, tiền cần thu và xử lý nếu không đáp ứng.
- Phụ thuộc địa chỉ: phân biệt “chưa biết có thể giao” với “đã xác minh không hỗ trợ giao”.

Thông tin giao nhận cần nêu cách nhận phù hợp, phần chi phí đã biết, điều kiện để có dự kiến thời gian và phạm vi của dự kiến ấy. Nếu đơn chia kiện, một mốc dự kiến chung không nên khiến khách nghĩ mọi dòng chắc chắn tới cùng lúc. Trên trang chi tiết của một mặt hàng, vẫn có thể nói về khả năng chia giao của lượng mua hoặc điều kiện nguồn nếu điều đó thực sự ảnh hưởng cam kết.

### 3.5. Bên bán và điều kiện sau mua

Khách phải biết bên nào nhận bán và đầu mối nào xử lý khi cần hỗ trợ. Với sàn, logo thương hiệu không phải tên nhà bán. Đổi nhà bán có thể đổi giá, nguồn giữ, thời gian giao và chính sách, nên phải cập nhật cả nhóm thông tin liên quan trước khi khách tiếp tục.

Nội dung sau mua nên giúp trả lời các câu hỏi cụ thể, thay vì chỉ đặt một nhãn chung:

- Khi nào có thể hủy hoặc thay đổi trước khi thực hiện?
- Những điều kiện nào khiến hàng được xét đổi/trả và hàng nào có chính sách khác?
- Trả cả hộp/bộ hay có thể trả một thành phần, khi nào cần đánh giá trước?
- Tiền hoàn dựa vào phần thực trả đã phân bổ thế nào; phí nào được xét riêng?
- Việc gửi yêu cầu, được chấp thuận và hoàn thành hoàn tiền khác nhau ở đâu?

Trang không phải nơi công bố số tiền hoàn của một đơn chưa có, nhưng phải tránh tạo lời hứa “hoàn nguyên giá niêm yết” trái với chính sách phân bổ giảm giá. Khi chính sách là giả định cho bài học, cần nói rõ; không trình bày nó như một quy định chung của mọi cửa hàng.

## 4. Giữ các nhóm thông tin nhất quán khi khách thao tác

### 4.1. Một lựa chọn phải tạo một bộ thông tin có cùng ngữ cảnh

Khi khách đổi từ xanh 500 ml sang đen 750 ml, không chỉ đổi tên lựa chọn. Giá, ảnh, lượng khả dụng, quy cách, ưu đãi và khả năng giao phải thuộc lựa chọn mới. Có thể tải chúng không đồng thời ở mức kỹ thuật, nhưng trạng thái khách được phép xác nhận không được ghép kết quả của hai lựa chọn.

Ví dụ, khách chọn A rồi nhanh chóng chọn B; phản hồi của B tới trước, phản hồi A tới sau. Kết quả đến sau không được ghi giá A lên trạng thái đang chọn B. Một nhãn “đang kiểm tra lại” với nút mua phù hợp có giá trị hơn một trang có đủ con số nhưng không biết các con số thuộc lựa chọn nào.

### 4.2. Thêm giỏ, mua ngay và gửi lại

Cần phân biệt ý nghĩa của từng hành động:

- **Chọn biến thể:** xác định mặt hàng khách đang xem; chưa tạo giữ hàng.
- **Thêm giỏ:** ghi lựa chọn và số lượng theo quy tắc giỏ; không tự hứa giá/tồn cố định nếu mô hình không có bảo đảm ấy.
- **Mua ngay:** đi vào một luồng xác nhận điều kiện; không được hiểu là đã thu tiền chỉ vì khách rời trang chi tiết.
- **Xác nhận đặt:** xử lý theo bản lựa chọn, điều kiện và mã yêu cầu cụ thể; kiểm tra điểm chốt hàng/tiền theo thiết kế.
- **Gửi lại cùng yêu cầu:** tra lại kết quả hoặc tiến độ của giao dịch gốc, không nhân lượng giữ hoặc khoản thu.

Trang cần diễn đạt đúng kết quả mà hành động đã thực hiện. “Đã thêm vào giỏ” khác “Đã giữ hàng”; “Đã nhận yêu cầu” khác “Đã chấp nhận đơn”. Tại thời điểm chưa rõ thanh toán, không đổi một lỗi tải trang thành khuyến khích khách tạo một khoản trả độc lập mới.

```mermaid
flowchart TD
    A["Khách mở trang chi tiết"] --> B["Nhận diện sản phẩm và bên chào bán"]
    B --> C["Chọn đủ biến thể, quy cách và lượng"]
    C --> D["Lấy bộ giá, ảnh và điều kiện cùng ngữ cảnh"]
    D --> E{"Đủ thông tin để tiếp tục?"}
    E -->|Chưa| F["Nêu phần thiếu hoặc lựa chọn không hỗ trợ"]
    E -->|Đủ| G["Khách thêm giỏ hoặc sang bước xác nhận"]
    G --> H["Kiểm lại điều kiện tại điểm chốt đã quy định"]
    H --> I{"Có thay đổi ảnh hưởng giao dịch?"}
    I -->|Có| J["Trình bày điều kiện mới để khách xác nhận"]
    J --> C
    I -->|Không| K["Chấp nhận đúng dòng, giữ hàng và xử lý tiền theo luồng"]
    K --> L["Lưu căn cứ đã chốt để thực hiện và hậu mãi"]
```

Sơ đồ mô tả các cổng nghiệp vụ, không áp đặt rằng mọi cửa hàng phải giữ hàng sau thu tiền hay phải tạo đơn trước thanh toán. Điểm chốt cụ thể phải được nêu trong chính sách của hệ thống; điều không thay đổi là kết quả phải có bằng chứng và không được nhân tác động vì gửi lại.

## 5. Ví dụ hoàn chỉnh: trang bình có hai quy cách và một ưu đãi theo giỏ

### 5.1. Dữ kiện và chính sách giả định

Cửa hàng Sen bán bình giữ nhiệt dòng Mây. Toàn bộ con số dưới đây là dữ kiện học tập độc lập, không đại diện cho chính sách của một nền tảng hoặc nghĩa vụ pháp lý chung.

| Mã mặt hàng bán | Lựa chọn và quy cách | Giá một đơn vị bán | Thành phần nhận được | Lượng khả dụng trước ca |
|---|---|---:|---|---:|
| MAY-X500-H2 | Xanh, 500 ml, hộp 2 chiếc | 400.000 đồng/hộp | 2 bình xanh 500 ml, mỗi bình có nắp | Nguồn bình rời: kho Bắc 3 chiếc, kho Nam 2 chiếc |
| MAY-D750-C1 | Đen, 750 ml, chiếc | 300.000 đồng/chiếc | 1 bình đen 750 ml và nắp | Kho Bắc còn đúng 1 chiếc |

Quy tắc được xác nhận cho ví dụ:

- Hộp xanh được lắp từ bình rời cùng biến thể; chọn 1 hộp giữ 2 chiếc nguồn. Không có nguồn hộp đóng sẵn để trừ thêm.
- Trang có ảnh xanh 500 ml và đen 750 ml riêng. Ảnh minh họa có dây đeo nhưng **dây không nằm trong nội dung bán**; trang ghi rõ điều này tại phần thành phần.
- Mã XANH10 giảm 10% tiền hàng của bình xanh; không áp cho bình đen. Mã được áp trước ưu đãi giỏ.
- Nếu tiền hàng sau XANH10 đạt ít nhất 1.000.000 đồng, cửa hàng giảm thêm 60.000 đồng cho tiền hàng, phân bổ theo giá trị sau giảm riêng. Cả hai mặt hàng đều đủ điều kiện cho bước giảm thêm này. Không giảm trên phí giao.
- Địa chỉ thuộc vùng A được giao với phí 40.000 đồng cho ca này. Dự kiến hai ngày làm việc sau khi đơn được chấp nhận; hai kho có thể giao thành hai kiện, không khẳng định tới cùng lúc.
- Giá tiền hàng trong ví dụ đã là giá cần dùng để tính; không có khoản thuế, phí hay phụ thu khác ngoài phí giao đã nêu.
- Chỉ chấp nhận toàn giỏ khi giữ đủ lượng. Yêu cầu chốt có mã chống trùng gắn với khách và nội dung; cùng mã nhưng khác nội dung phải báo xung đột.
- Khi một bình xanh đủ điều kiện trả đã được cửa hàng chấp thuận, hoàn đúng phần tiền hàng thực trả phân bổ của bình ấy. Không tính lại ưu đãi trên hàng còn giữ, không hoàn phí giao trong nhánh trả một phần này. Đây là quyền trả một thành phần được quy định riêng, không tự suy từ việc hệ thống có thể chia tiền theo chiếc.

### 5.2. Trang phải cho khách biết gì trước khi thêm giỏ?

| Điểm khách đang xem | Nội dung có thể xác định | Nội dung cần giới hạn rõ |
|---|---|---|
| Chưa chọn quy cách | Dòng Mây có lựa chọn bình xanh hộp hai và bình đen bán chiếc | Không lấy giá 300.000 đồng của chiếc đen làm giá chắc chắn của mọi lựa chọn |
| Chọn xanh 500 ml hộp hai | 400.000 đồng/hộp; số lượng 1 là hai bình; không kèm dây; mã XANH10 có điều kiện | Xem còn hàng chưa phải đã giữ hai bình; ưu đãi 60.000 đồng chưa chắc đạt nếu chưa biết giỏ |
| Chọn đen 750 ml chiếc | 300.000 đồng/chiếc; không được XANH10; ảnh và dung tích đúng lựa chọn | Không giữ nhãn giảm 10% của lựa chọn xanh; chiếc cuối có thể bị khách khác giữ trước |
| Chọn vùng A | Phí giao và dự kiến của vùng A theo dữ kiện | Chưa gọi là thời điểm nhận đã được bảo đảm của đơn; chưa có đơn được chấp nhận |

Nếu trang chỉ thể hiện “giảm thêm 60.000 đồng” mà không có ngưỡng sau giảm riêng, khách mua một hộp xanh sẽ hiểu sai. Với một hộp, tiền sau XANH10 là 360.000 đồng, không đạt 1.000.000 đồng; khoản giảm thêm không được trình bày như đã áp dụng.

### 5.3. Khách chốt hai dòng và bản tính phải lưu

Khách chọn **2 hộp xanh** và **1 chiếc đen**, giao vùng A. Hai hộp xanh tương ứng bốn bình, không phải hai bình.

| Dòng | Lượng bán | Lượng thành phần | Trước giảm | XANH10 | Sau giảm riêng | Giảm giỏ phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|---:|---:|
| L1: MAY-X500-H2 | 2 hộp | 4 bình | 800.000 | 80.000 | 720.000 | 42.353 | 677.647 |
| L2: MAY-D750-C1 | 1 chiếc | 1 bình | 300.000 | 0 | 300.000 | 17.647 | 282.353 |
| **Tổng** | | **5 bình** | **1.100.000** | **80.000** | **1.020.000** | **60.000** | **960.000** |

Ngưỡng giảm giỏ được kiểm trên 1.020.000 đồng, nên đạt. Phân bổ 60.000 theo tỷ lệ 720.000:300.000; quy tắc của ca này là làm tròn tới đồng bằng phần nguyên trước, rồi cấp đồng còn dư theo phần lẻ lớn nhất, hòa thì theo thứ tự dòng cố định. Kết quả L1 nhận 42.353 đồng, L2 nhận 17.647 đồng; tổng phân bổ đúng 60.000 đồng.

Cộng phí giao 40.000 đồng, số tiền khách xác nhận trả là **1.000.000 đồng**. Bản chốt ghi cả mã mặt hàng bán, quy cách, lượng thành phần, giá, hai lớp giảm, căn cứ phân bổ và điều kiện trả. Không chỉ lưu một trường tổng 1.000.000 đồng rồi khi hoàn tìm lại giá hiện tại trên trang.

Để tính hậu mãi tới từng bình xanh, ca này tiếp tục phân bổ 677.647 đồng cho bốn bình bằng cùng nguyên tắc làm tròn có thứ tự ổn định: ba đơn vị có tiền hàng thực trả 169.412 đồng, một đơn vị 169.411 đồng. Các vị trí được cố định trong bản chốt. Không cần gắn số sê-ri vật lý chỉ để phân bổ, nhưng khi xử lý một phần phải biết đơn vị/phần lượng nào đã được dành cho yêu cầu trước đó, tránh hoàn cả bốn lần theo mức cao nhất.

### 5.4. Nhật ký đầu-cuối và kết quả quan sát được

| Mốc | Điều xảy ra | Kết quả và căn cứ cần giữ |
|---|---|---|
| T1 | Khách chọn hộp xanh, số lượng 2 | Trang thể hiện 2 hộp = 4 bình, đúng ảnh và phần không kèm dây |
| T2 | Khách thêm một chiếc đen, chọn vùng A | Bản tính đủ hai dòng và phí giao; ưu đãi kiểm theo toàn giỏ, không chỉ trang một sản phẩm |
| T3 | Khách xác nhận yêu cầu R-SEN-01 | R-SEN-01 gắn đúng nội dung và bản tính 1.000.000 đồng |
| T4 | Giữ đủ lượng theo chính sách toàn giỏ | L1 giữ 3 bình xanh ở Bắc và 1 ở Nam; L2 giữ chiếc đen cuối ở Bắc. Còn 1 bình xanh khả dụng ở Nam, không còn chiếc đen khả dụng |
| T5 | Thu tiền được xác nhận thành công | Ghi đã thu 1.000.000 đồng theo đúng giao dịch; chưa coi hàng đã giao |
| T6 | Phản hồi tới trình duyệt bị mất, khách gửi lại R-SEN-01 | Trả cùng đơn/tiến độ, không giữ thêm 4 bình xanh hoặc thu thêm 1.000.000 đồng |
| T7 | Hai kho thực hiện giao, khách nhận đủ | Ghi các phần lượng theo kiện và nguồn; tổng giao đủ 4 xanh và 1 đen, không dùng một kiện xong thay cho mọi phần |
| T8 | Tên hiển thị của dòng Mây và ảnh trang được cập nhật | Đơn vẫn tra được đúng lựa chọn và điều kiện đã chốt; dữ liệu mới không sửa giá hoặc thành phần của giao dịch cũ |
| T9 | Khách yêu cầu trả một bình xanh; cửa hàng chấp thuận đơn vị được phân bổ 169.412 đồng | Dành đúng một phần lượng và số tiền cho yêu cầu hoàn H-SEN-01; không mở trả chiếc đen |
| T10 | Gửi hoàn 169.412 đồng, chưa có kết quả cuối | Hiển thị đang hoàn; tiền thu ròng thành công vẫn 1.000.000 đồng, nghĩa vụ hoàn còn mở 169.412 đồng |
| T11 | Có bằng chứng hoàn H-SEN-01 thành công | Tổng hoàn thành công 169.412 đồng; tiền thu ròng còn **830.588 đồng**; yêu cầu gửi lại không tạo khoản hoàn mới |

Kiểm tra cuối luồng: tiền hàng xanh còn giữ là `677.647 − 169.412 = 508.235 đồng`; cộng tiền chiếc đen 282.353 và phí giao 40.000 được **830.588 đồng**. Không hoàn 200.000 đồng theo một nửa giá hộp ban đầu, cũng không hoàn theo giá hiện tại sau khi trang đổi nội dung.

### 5.5. Vì sao cần các quyết định thiết kế này?

1. **Gắn giá và lượng với quy cách bán:** ngăn khách hiểu một hộp là một bình và ngăn hệ thống giữ thiếu nguồn khi khách mua hai hộp.
2. **Tách ưu đãi trang khỏi kết quả giỏ:** trang chỉ biết một phần điều kiện; ưu đãi ngưỡng phải dựa trên giỏ thực và thứ tự đã công bố.
3. **Giữ bản chốt theo dòng và phần lượng:** cho phép giải thích tiền hoàn tới đồng dù một lớp giảm toàn giỏ phải làm tròn.
4. **Tách nội dung đang xem khỏi cam kết đã phát sinh:** chỉnh ảnh hoặc tên để bán mới không làm mất căn cứ của đơn cũ.
5. **Tách hàng, tiền và thông báo:** kết quả thu thành công không đồng nghĩa giao xong; màn hình mất phản hồi không đồng nghĩa giao dịch chưa xảy ra.

### 5.6. Các nhánh ngoại lệ độc lập

- **Chiếc đen cuối bị khách khác giữ trước T4:** theo chính sách toàn giỏ, R-SEN-01 không được báo chấp nhận thành công. Nếu đã giữ xanh một phần, phải giải phóng theo quy trình của chính phân bổ ấy. Khách muốn mua riêng hai hộp xanh cần thấy bản tính mới: 720.000 đồng tiền hàng sau XANH10, không đạt ngưỡng giảm thêm; cộng phí giao 40.000 thành 760.000 đồng. Không dùng bản 1.000.000 đồng hoặc giữ giảm giỏ cũ cho lựa chọn đã đổi.
- **Phản hồi giá của xanh tới sau khi đã chọn đen:** giữ bộ thông tin đen đang chọn; kết quả xanh về muộn không được làm đen nhận mã XANH10 hoặc ảnh xanh. Nút xác nhận không được dựa trên dữ liệu trộn.
- **Cùng R-SEN-01 nhưng đổi L1 thành một hộp:** đây là nội dung khác, không phải bản gửi lại hợp lệ. Phải báo xung đột và cho khách theo luồng sửa/tạo ý định mới; không âm thầm thay bản chốt của yêu cầu gốc.
- **Yêu cầu trả mới trong lúc H-SEN-01 đang xử lý:** tính lượng còn có thể xét trả bằng lượng đủ điều kiện trừ lượng đã trả và lượng đang dành cho yêu cầu còn hiệu lực. Không tạo hai khoản hoàn cho cùng bình chỉ vì mã yêu cầu khác; cũng không khóa quyền trả của toàn bộ ba bình còn lại nếu chúng vẫn đủ điều kiện.

## 6. Tiêu chí nghiệm thu theo thông tin và hành vi

Tiêu chí phải kiểm được bằng lựa chọn, dữ kiện và kết quả cụ thể. “Trang đầy đủ, rõ ràng” không đủ để phát hiện ghép sai giá hoặc hoàn tiền theo quy cách mới.

### AC1 — Giá và đơn vị bán không tách rời

**Given** khách đang chọn MAY-X500-H2, **When** số lượng hiển thị là 2, **Then** khách thấy hai hộp gồm bốn bình; giá tính 400.000 đồng/hộp trước ưu đãi. Không biểu diễn 800.000 đồng như giá của hai bình lẻ.

### AC2 — Đổi lựa chọn thay cả bộ thông tin

**Given** khách đang xem xanh 500 ml và đã nhận nhãn XANH10, **When** chuyển sang đen 750 ml, **Then** ảnh, dung tích, giá, đơn vị và điều kiện ưu đãi thuộc đen; phản hồi xanh về sau không được ghi đè bộ thông tin này.

### AC3 — Ưu đãi theo giỏ phải có điều kiện đúng

**Given** khách mới chọn một hộp xanh và chưa có hàng khác, **When** xem thông tin giảm thêm 60.000 đồng, **Then** trang nêu rõ ngưỡng 1.000.000 đồng sau giảm riêng, không hiển thị như khoản đã được áp cho hộp hiện tại. Bản tính một hộp sau XANH10 là 360.000 đồng tiền hàng, chưa gồm phí giao.

### AC4 — Xem còn hàng không giữ chiếc cuối

**Given** hai khách cùng xem chiếc đen cuối và chưa ai có giữ hợp lệ, **When** cả hai gửi yêu cầu mua, **Then** tổng lượng giữ hợp lệ cho chiếc ấy không vượt 1. Khách không giữ được nhận kết quả theo chính sách giỏ, không nhận lời hứa thành công chỉ vì trước đó trang hiện còn hàng.

### AC5 — Gửi lại không tăng tác động

**Given** R-SEN-01 đã được tiếp nhận với cùng khách, hai dòng và bản tính đã chấp nhận, **When** trình duyệt gửi lại cùng nội dung, **Then** hệ thống trả giao dịch/tiến độ gốc, không tạo đơn, giữ hoặc khoản thu độc lập. Cùng mã khác nội dung phải có kết quả xung đột rõ.

### AC6 — Phần chưa biết được nói đúng trạng thái

**Given** chưa chọn khu vực nhận, **When** trang chỉ có giá tiền hàng, **Then** không gọi đó là tổng cuối cùng có giao hàng; khách biết cần xác định khu vực để xem điều kiện liên quan. Chọn vùng A phải cho xem phí 40.000 đồng và dự kiến đúng phạm vi trước khi xác nhận.

### AC7 — Thay nội dung không sửa điều kiện đã chốt

**Given** đơn ở ví dụ đã được chấp nhận và sau đó trang đổi tên, ảnh hoặc giá, **When** khách tra lịch sử hay gửi yêu cầu trả, **Then** dòng đơn vẫn xác định được biến thể, quy cách, lượng, giá và ưu đãi của giao dịch gốc. Không dùng dữ liệu bán mới thay căn cứ hoàn.

### AC8 — Hoàn một phần đúng lượng và trạng thái tiền

**Given** một bình xanh của đơn ví dụ đã được chấp thuận với tiền thực trả phân bổ 169.412 đồng, **When** H-SEN-01 mới được gửi mà chưa có kết quả cuối, **Then** thông báo là đang hoàn, không phải đã nhận tiền. Sau xác nhận thành công, tổng hoàn đúng 169.412 đồng và không tăng khi cùng thông báo hoặc yêu cầu được gửi lại.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa trong bản đặc tả |
|---|---|---|
| Chỉ lập danh sách tên, ảnh, giá và nút mua | Thiếu đơn vị bán, thành phần hoặc điều kiện; trang nhìn đủ nhưng khách mua nhầm | Bắt đầu từ năm quyết định của khách; nối mỗi nhóm nội dung với phạm vi và kết quả cần kiểm |
| Giá thấp nhất được đặt cạnh mọi lựa chọn như giá cố định | Khách chọn hộp hoặc dung tích khác vẫn kỳ vọng mức thấp | Phân biệt giá “từ”, khoảng và giá của lựa chọn đủ thuộc tính; cập nhật đồng bộ |
| Dùng một ảnh và một bộ thông số cho mọi biến thể | Khách thấy ảnh mẫu khác với món được đưa vào đơn | Nêu phạm vi ảnh/thông số; ảnh dự phòng phải được đánh dấu đúng ý nghĩa, không dùng nó chứng minh màu hoặc kích thước |
| Hiện nhãn ưu đãi mà bỏ ngưỡng hoặc đơn vị tính | Khách tưởng một hộp đủ “mua hai”, hoặc giảm thêm đã chắc chắn | Chốt đơn vị đếm, ngưỡng, thứ tự và phạm vi; làm nội dung tóm tắt không mâu thuẫn luật giỏ |
| Cộng tồn khác biến thể hoặc khác quyền bán để hiện còn hàng | Khách được hứa một cấu hình không thể giao | Gắn kiểm khả dụng với mặt hàng bán và nguồn được phép; không thay cấu hình im lặng |
| Thông báo thêm giỏ giống như đã giữ/đã mua | Khách hiểu sai điểm chốt; tranh chiếc cuối trở thành khiếu nại | Mô tả đúng tác động mỗi nút và trạng thái; kiểm lại tại cổng chấp nhận theo mô hình |
| Chỉ liên kết đơn tới trang hiện tại | Khi ngừng hoặc đổi sản phẩm, không giải thích được khách từng mua gì | Giữ nhận diện và điều kiện đã chốt của dòng; vẫn kiểm soát ai được tra cứu lịch sử |
| Cho rằng chia được tiền nghĩa là được trả lẻ mọi bộ | Hoàn cho thành phần không có quyền trả hoặc làm sai cả bộ | Tách khả năng phân bổ với chính sách xét trả; ghi rõ điều kiện của gói/cá nhân hóa |
| Xử lý lỗi hiển thị bằng tạo yêu cầu thu/hoàn mới | Một giao dịch phát sinh tác động tài chính nhiều lần | Theo dõi kết quả gốc theo mã nghiệp vụ, phân biệt chưa rõ với thất bại đã xác nhận |

## Bài thực hành

### Bài 1 — Sửa một khối thông tin gây hiểu nhầm

Một trang bán hộp ba cốc hiện tiêu đề “Cốc gốm trắng”, ảnh gồm ba cốc và một thìa, giá “90.000 đồng”, ô số lượng có giá trị 2, nút ghi “Giữ ngay”. Dữ kiện thật: 90.000 đồng là giá **một hộp ba cốc**, thìa bán riêng; thêm giỏ chưa giữ hàng, tồn chỉ được giữ tại lúc cửa hàng chấp nhận chốt. Còn tối đa hai hộp có thể cung ứng từ sáu cốc rời; không có hộp đóng sẵn.

Hãy viết lại một khối nội dung ngắn gồm tên lựa chọn, giá và đơn vị, lượng khách nhận, thành phần không kèm, ý nghĩa của nút. Nêu số cốc nguồn cần giữ nếu yêu cầu mua 2 hộp được chấp nhận; chỉ ra điều gì chưa được suy ra khi khách mới xem trang.

### Bài 2 — Từ thông tin trang đến tiền hoàn theo dòng

Cửa hàng bán ba chiếc khăn cùng loại, giá 120.000 đồng/chiếc. Mã KHAN10 giảm 10% cho khăn; không có ưu đãi khác. Phí giao 20.000 đồng. Khách đã chấp nhận và thanh toán đủ; ba khăn được giao. Chính sách giả định: cho trả một khăn đủ điều kiện, không thu hồi giảm trên khăn còn giữ và không hoàn phí giao trong nhánh này. Giá khăn trên trang hiện tại đã đổi thành 130.000 đồng/chiếc.

Hãy lập bản tiền theo dòng, tính tổng ban đầu, tiền hoàn một khăn và tiền thu ròng sau hoàn thành công. Nêu dữ liệu nào phải lấy từ giao dịch đã chốt, thông báo nào đúng khi khoản hoàn mới đang xử lý, và vì sao giá hiện tại không quyết định số hoàn.

### Bài 3 — Trang còn hàng, giỏ đổi và yêu cầu gửi lại

Trang có hai mặt hàng: A giá 250.000 đồng/chiếc và B giá 300.000 đồng/chiếc. A còn ba chiếc, B còn đúng một chiếc; không có giữ trước. Mã giảm 50.000 đồng cho giỏ có tiền hàng trước giảm từ 500.000 đồng; không giảm phí giao 25.000 đồng. Khách K1 chấp nhận giỏ một A và một B. Khách K2 có yêu cầu độc lập mua B; chính sách là chỉ nhận toàn giỏ khi giữ đủ. R1 là mã yêu cầu của K1, gắn nội dung giỏ và khách; không có khoản tiền phát sinh trước kết quả giữ.

Hãy mô tả hai nhánh khi K1 hoặc K2 giữ được B trước. Nếu K1 không giữ được B và muốn mua riêng A, tính bản tiền cần xác nhận lại. Viết một tiêu chí Given–When–Then cho việc K1 gửi lại R1 cùng nội dung, và một tiêu chí cho việc dùng R1 nhưng bỏ B. Không coi thứ tự tên trong đề là thứ tự xử lý thực tế.

### Bài 4 — Bàn giao nội dung trang khi giá bán mới và khoản hoàn cùng đang mở

Cửa hàng Gốm bán hai lựa chọn trên cùng trang: `COC-X-H2` là hộp hai cốc xanh, giá 360.000 đồng/hộp; `COC-D-C1` là một cốc đen, giá 250.000 đồng/chiếc. Ảnh của hộp xanh có khay gỗ để minh họa nhưng khay bán riêng. Chỉ hộp xanh được mã giảm 10% tiền hàng; không có khoản giảm khác. Phí giao đã xác nhận của đơn O-GOM là 30.000 đồng. Mọi giá đã là giá dùng để tính, không cộng khoản nào khác trong bài.

Khách đã mua, thanh toán đủ và nhận **hai hộp xanh**, tổng cộng bốn cốc. Chính sách của đơn cho trả từng cốc đủ điều kiện, giữ giảm giá của hàng còn lại và không hoàn phí giao trong nhánh này. Yêu cầu H1 dành đúng một cốc, đã được chấp thuận và gửi hoàn nhưng **chưa có bằng chứng hoàn thành**; chưa có khoản hoàn thành công khác. Hệ thống lưu tiền thực trả phân bổ đều cho bốn cốc.

Sau đó, giá bán mới của hộp xanh trên trang tăng lên 400.000 đồng. Một khách khác chọn xanh rồi chuyển sang đen; phản hồi giá/ảnh của xanh về muộn sau khi phản hồi đen đã tới. Bản chào bán hiện hành vẫn ghi hộp xanh gồm hai cốc và khay bán riêng. Các sự kiện của khách đang xem trang không thay đổi đơn O-GOM.

Hãy bàn giao: (a) một bảng nội dung khách xem lựa chọn đen phải thấy, phần không được ghép từ xanh và ý nghĩa của nút thêm giỏ; (b) bảng đối soát tiền O-GOM trước và sau khi H1 được xác nhận hoàn thành, tách số đã hoàn với nghĩa vụ đang mở; (c) căn cứ lịch sử cần giữ để việc sửa trang không đổi quyền trả; (d) ba tiêu chí Given–When–Then cho phản hồi muộn, tra đơn cũ và gửi lại H1. Không lấy giá mới 400.000 đồng hoặc giá cốc đen để tính hoàn cốc xanh đã mua.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.** Có thể viết: “Cốc gốm trắng — Hộp 3 chiếc. 90.000 đồng/hộp. Số lượng 2 hộp = 6 cốc; không kèm thìa trong ảnh. Thêm vào giỏ để tiếp tục; giá và khả năng đáp ứng được kiểm tra theo luồng chốt, thêm giỏ chưa giữ hàng.” Khi chấp nhận 2 hộp cần giữ sáu cốc rời đúng loại, không giữ thêm hai hộp từ một nguồn không tồn tại. Xem trang chưa tạo cam kết mua, giữ, thu tiền hoặc bằng chứng giao hàng. Nút “Giữ ngay” không phù hợp tác động thêm giỏ đã nêu; phải đổi nhãn hoặc đổi mô hình có chủ đích, không chỉ đổi lời giải thích ở chỗ khó thấy.

**Bài 2.** Trước giảm là `3 × 120.000 = 360.000 đồng`; giảm 36.000, tiền hàng còn 324.000; cộng phí giao, tổng đã thu **344.000 đồng**. Mỗi khăn có tiền hàng thực trả 108.000, nên tiền hoàn là **108.000 đồng**; sau hoàn thành công tiền thu ròng **236.000 đồng** = 216.000 của hai khăn còn giữ + 20.000 phí giao. Cần dùng giá, lượng, ưu đãi và chính sách của dòng đã chốt cùng lịch sử phần đã hoặc đang được trả/hoàn. Khi chưa có kết quả hoàn cuối, thông báo đang hoàn 108.000 đồng, không khẳng định khách đã nhận tiền; tổng hoàn thành công chưa tăng chỉ vì lệnh đã gửi. Giá 130.000 trên trang phục vụ bán mới, không sửa căn cứ giao dịch cũ.

**Bài 3.** Nếu K1 giữ được B cùng A thì giỏ đủ điều kiện: tiền hàng 550.000, giảm 50.000, cộng giao 25.000 thành **525.000 đồng**; K2 không được giữ cùng chiếc B. Nếu K2 giữ được B trước thì K1 không được chấp nhận toàn giỏ; mọi phần A đã giữ cho R1 phải được giải phóng theo nhánh thất bại, không tạo thu tiền theo dữ kiện. K1 chọn mua riêng A phải xem lại giỏ: 250.000 không đạt ngưỡng 500.000, cộng 25.000 giao thành **275.000 đồng**. Đây là xác nhận nội dung mới, không sử dụng ưu đãi cũ.

- **Given** R1 đã được tiếp nhận cho K1 với một A và một B, **When** K1 gửi lại R1 cùng nội dung do mất phản hồi, **Then** trả giao dịch/kết quả hoặc tiến độ gốc, không giữ hay thu thêm. Áp dụng cả nhánh thành công, đang xử lý và nhánh bị từ chối; gửi lại không tạo cơ hội mới để tranh B.
- **Given** R1 đã gắn với giỏ A+B, **When** K1 gửi R1 nhưng chỉ còn A, **Then** trả xung đột nội dung, không âm thầm sửa bản gốc hoặc tạo đơn mới dưới cùng nhận diện. Khách phải đi theo luồng sửa/xác nhận ý định mới và được kiểm điều kiện mới.

**Bài 4.** Bảng nội dung tối thiểu của lựa chọn đang xem:

| Nhóm thông tin | Nội dung đúng cho cốc đen | Không được ghép từ hộp xanh |
|---|---|---|
| Nhận diện và quy cách | `COC-D-C1`, đen, bán một chiếc; số lượng 1 là một cốc | Tên hộp hai, lượng nhận hai chiếc hoặc ảnh xanh |
| Giá và ưu đãi | 250.000 đồng/chiếc; không được mã giảm 10% của hộp xanh | Giá 360.000/400.000 đồng theo hộp hoặc nhãn đã giảm 10% |
| Ảnh và thành phần | Ảnh đúng cốc đen; nêu thành phần của chào bán đen theo dữ liệu đã xác nhận | Suy ra khay đi kèm từ ảnh minh họa của một lựa chọn khác |
| Khả dụng, giao và hành động | Kiểm theo lượng, cách nhận và nguồn của cốc đen; phần chưa biết phải được nói rõ; thêm giỏ mới ghi lựa chọn | Lấy tồn xanh bù đen, lấy phí giao của O-GOM cho khách khác hoặc nói đã giữ hàng khi mới thêm giỏ |

Không tự bịa ảnh, tồn hay phí giao của khách đang xem. Nếu chưa có kết quả cùng ngữ cảnh, trang cần thể hiện đang xác định và chỉ cho xác nhận theo điều kiện mà hệ thống đã kiểm được.

Với O-GOM: tiền trước giảm `2 × 360.000 = 720.000 đồng`, giảm 72.000, tiền hàng thực trả **648.000 đồng**; cộng giao thành **678.000 đồng đã thu**. Một cốc được phân bổ `648.000 / 4 = 162.000 đồng`. Giá bán mới không sửa bản chốt này.

| Điểm đối soát | Tổng thu thành công | Tổng hoàn thành công | Nghĩa vụ H1 còn mở | Tiền thu ròng thành công |
|---|---:|---:|---:|---:|
| H1 đã gửi, chưa có kết quả cuối | 678.000 | 0 | 162.000 | 678.000 |
| H1 đã xác nhận hoàn thành | 678.000 | 162.000 | 0 | 516.000 |

Sau hoàn, `3 × 162.000 + 30.000 = 516.000 đồng`. Phải giữ nhận diện hộp/biến thể, quy cách hai cốc tại lúc mua, lượng hai hộp/bốn cốc, giá và giảm đã chốt, điều kiện trả lẻ, phân bổ mỗi cốc, phần lượng dành cho H1 cùng trạng thái tiền. Trong lúc H1 còn hiệu lực, phần cốc ấy không được dành thêm cho yêu cầu khác; ba cốc còn lại không mất quyền được xét trả nếu vẫn thỏa điều kiện.

1. **Given** cốc đen đang được chọn và bộ thông tin đen đã tới, **When** phản hồi xanh cũ về muộn, **Then** giữ đúng ngữ cảnh đen; không ghép giá/ảnh/ưu đãi xanh vào trạng thái cho phép xác nhận. Nếu thiếu dữ liệu, báo phần chưa xác định thay vì tự dùng dữ liệu cũ.
2. **Given** O-GOM đã chốt hai hộp theo giá 360.000 đồng/hộp và phân bổ nêu trên, **When** trang bán mới tăng giá lên 400.000 đồng, **Then** tra đơn và xét H1 vẫn dùng quy cách, giá, ưu đãi cùng chính sách gốc; số hoàn của H1 vẫn là 162.000 đồng.
3. **Given** H1 đã được tiếp nhận cho một cốc, **When** cùng yêu cầu hoặc kết quả hoàn bị gửi lại, **Then** nối về H1 và không tạo khoản hoàn thứ hai. Chỉ khi có bằng chứng thành công mới tăng tổng hoàn một lần; chưa rõ thì giữ nghĩa vụ mở và theo dõi giao dịch gốc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng một nhãn giá thấp nhất của sản phẩm gốc làm giá chắc chắn cho mọi quy cách trên cùng trang?
2. Một ảnh cho thấy phụ kiện có đủ làm căn cứ kết luận phụ kiện nằm trong đơn vị bán không? Cần nối ảnh với dữ liệu nào?
3. Vì sao trang đã hiện còn hàng nhưng khách vẫn có thể không được chấp nhận chiếc cuối khi chốt?
4. Vì sao phân bổ được tiền một bộ tới từng thành phần chưa đủ để hứa cho khách được trả lẻ mọi thành phần?
5. Khi tên và ảnh bán mới thay đổi, vì sao cần giữ bản chốt dòng thay vì chỉ lưu đường dẫn trang trong lịch sử đơn?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Giá thấp nhất có thể thuộc một lựa chọn, một đơn vị hoặc một điều kiện khác.** Phải gắn giá với đủ biến thể, quy cách và ngữ cảnh áp dụng. Nếu chưa chọn đủ, có thể trình bày giá “từ” hoặc phần chưa xác định, nhưng không dùng nó như tổng tiền đã chốt.
2. **Chưa đủ.** Ảnh có thể minh họa cách sử dụng hoặc phụ kiện bán riêng. Cần nối ảnh với đúng lựa chọn và danh sách thành phần nhận được; điều kiện không kèm phải hiện đúng lúc để khách không quyết định trên một gói hàng tưởng tượng.
3. **Kiểm khả dụng và giữ tài nguyên là hai kết quả khác nhau.** Giữa lúc xem và chốt, yêu cầu khác có thể giữ chiếc ấy trước. Hệ thống phải kiểm và bảo vệ lượng giữ tại điểm chấp nhận theo chính sách; không biến kết quả xem trước thành lời hứa tồn không có căn cứ.
4. **Phép chia tiền chỉ giúp đối soát, không tạo quyền thương mại mới.** Quyền trả còn phụ thuộc chính sách đã chấp nhận, loại hàng và điều kiện xét trả. Bản nội dung phải phân biệt bộ bắt buộc trả đủ với trường hợp cho trả lẻ, rồi mới dùng phân bổ để tính số được hoàn.
5. **Đường dẫn thường đưa tới nội dung đang bán, không chứng minh điều kiện khách đã mua.** Bản chốt giữ được mặt hàng, quy cách, giá, ưu đãi và chính sách của giao dịch để thực hiện hoặc hậu mãi đúng. Việc đổi tên/ảnh cho bán mới không được ghi lại cam kết cũ.

</details>

## Checklist nghiệm thu

- [ ] Tên và thông số cốt lõi xác định đúng mặt hàng, biến thể và quy cách đang được chọn.
- [ ] Giá có đơn vị bán, tiền tệ và phạm vi; giá “từ” không bị thể hiện thành giá chắc chắn của mọi lựa chọn.
- [ ] Số lượng chọn được quy đổi rõ thành phần lượng khách nhận và nguồn cần giữ, không trừ lặp hai loại nguồn.
- [ ] Ảnh, thành phần kèm và phụ kiện bán riêng thống nhất; ảnh dự phòng không tạo lời hứa sai về cấu hình.
- [ ] Ưu đãi có phạm vi và điều kiện trọng yếu đúng; nhãn trên trang không thay kết quả xét toàn giỏ.
- [ ] Phí và điều kiện giao đã biết được thể hiện, phần chưa biết được nói rõ trước khi khách xác nhận.
- [ ] Đổi lựa chọn hoặc nhận phản hồi muộn không ghép giá, ảnh, tồn và ưu đãi của hai ngữ cảnh khác nhau.
- [ ] Ca hai khách tranh chiếc cuối không cho tổng lượng giữ hợp lệ vượt nguồn khả dụng; thêm giỏ được mô tả đúng tác động.
- [ ] Gửi lại cùng yêu cầu không tạo đơn, giữ hàng, thu hoặc hoàn trùng; cùng mã khác nội dung có kết quả xung đột.
- [ ] Lịch sử dòng giữ quy cách, giá, phân bổ và chính sách gốc; sửa nội dung bán mới không đổi căn cứ của đơn cũ.
- [ ] Trả một phần kiểm đúng quyền, lượng đã hoặc đang xử lý và tiền phân bổ; thông báo đang hoàn khác với hoàn thành.

## Ghi nhớ khi bàn giao yêu cầu trang chi tiết

Một trang chi tiết tốt phải cho khách nhận diện đúng mặt hàng bán được, hiểu điều kiện tiền và cách nhận, đồng thời không nói quá mức bằng chứng hiện có. Với BA, sản phẩm bàn giao không chỉ là tên các vùng nội dung: phải có phạm vi dữ liệu, điều kiện cập nhật và kết quả ở những thời điểm khách đổi lựa chọn hoặc gửi yêu cầu.

Hãy luôn nối bốn câu hỏi: **khách đang xem lựa chọn nào; nhóm thông tin nào thuộc lựa chọn ấy; điều gì đã được chốt trong giao dịch; sau này dùng căn cứ nào để thực hiện và hoàn đúng phần hàng?** Tách được bốn câu hỏi này sẽ giúp tránh các lỗi mà một trang đẹp nhưng chỉ lưu tổng tiền không thể giải quyết: giá của biến thể trước bị ghép vào biến thể sau, “còn hàng” thành lời giữ hàng, gửi lại tạo thu trùng và trả một phần bị tính theo giá mới.

## Tài liệu tham khảo

1. [Shopify Help Center — Product details](https://help.shopify.com/en/manual/products/details/index). Tra cứu các nhóm mô tả, nhận diện, tổ chức và giá sản phẩm; dùng để rà thông tin cần cho khách hiểu đối tượng mua, không coi mọi trường quản trị là bắt buộc trên mọi trang bán.
2. [Shopify Help Center — Editing variants for an existing product](https://help.shopify.com/en/manual/products/variants/edit-variants). Đối chiếu thông tin giá, tồn, giao và hình ảnh ở cấp biến thể; tham khảo vì sao dữ liệu lựa chọn phải đúng phạm vi thay vì dùng một bộ chung cho mọi tổ hợp.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn bộ/một phần, lượng hàng, phí giao và việc nhập lại tồn; dùng để phân biệt quyền xét trả với thao tác hoàn và các tác động liên quan. Các chính sách và công thức trong bài là giả định đã nêu của cửa hàng mẫu, không phải mặc định của Shopify.
