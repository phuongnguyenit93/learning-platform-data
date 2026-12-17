# Xác định thông báo và lựa chọn của khách khi giỏ được điều chỉnh

> **Trọng tâm bài học:** Đặc tả thông báo điều chỉnh bằng chênh lệch có phạm vi, lựa chọn thật sự và sự chấp thuận đúng bản để khách quyết định mua tiếp. **Nguyên tắc cốt lõi:** Đã xem không đồng nghĩa đồng ý, đã chọn không đồng nghĩa có đơn; sau chấp nhận, tiền và quyền hoàn phải theo bản chốt chứ không theo thông báo giỏ mới.

## Mục tiêu học tập

- Phân loại thay đổi giỏ theo hậu quả đến hàng, lượng, tiền, quyền và mức can thiệp cần thiết, kể cả khi tổng không tăng.
- Thiết kế thông báo kèm hành động có đầu vào, phạm vi, kết quả và điều kiện tiếp tục rõ ràng; phân biệt xem, chọn, chấp thuận và nhận đơn.
- Tính và giải thích chênh lệch giữa các phương án trên đúng phần chọn, bảo toàn phân bổ giảm và quyền hoàn từng đơn vị.
- Xử lý bản cũ, hai thiết bị, hàng thay thế cuối và yêu cầu chưa rõ kết quả mà không tự đổi ý định hoặc nhân cam kết.
- Xây dựng bộ quyết định và tiêu chí Given–When–Then theo dõi được từ thông báo đến thu, giao và hoàn; kiểm tra thông báo bằng cả quan sát giao diện và sổ đối chiếu.

## 1. Thông báo điều chỉnh phải giúp khách ra quyết định mua tiếp

Một giỏ hàng có thể thay đổi dù khách chưa bấm thêm hoặc xóa món nào. Giá hết hiệu lực, lượng có thể mua giảm, mã không còn đủ điều kiện, quyền theo hạng đã hết kỳ hoặc phí giao đổi theo địa chỉ mới. Chỉ hiện dòng “Giỏ hàng đã được cập nhật” không giúp khách biết cửa hàng định bán gì, cần trả bao nhiêu và còn lựa chọn nào. Ngược lại, một cửa sổ dài liệt kê mọi sự kiện nội bộ có thể khiến thay đổi quan trọng bị chìm trong chi tiết.

Bài toán nghiệp vụ là chuyển thay đổi của giỏ thành một quyết định có căn cứ: **điều gì khác bản khách đang nhìn, tác động đến từng dòng và quyền lợi nào, khách có thể chọn gì, và khi nào lựa chọn ấy trở thành cam kết của đơn**. Nội dung thông báo, tập lựa chọn và hành vi sau lựa chọn phải cùng mô tả một kết quả. Không thể nói “Chỉ mua hàng còn sẵn” nhưng khi khách bấm lại tự thêm món thay thế hoặc giữ nguyên mã của toàn bộ giỏ cũ.

Cần phân biệt bốn việc thường bị gộp thành một nút “Đồng ý”:

- **Đã thấy thay đổi:** khách mở một thông báo hoặc đóng hộp thoại. Đây chưa phải đồng ý mua theo bản mới.
- **Đã chọn phương án:** khách quyết định bỏ chọn phần thiếu, chọn món thay thế hoặc đổi cách nhận. Phương án còn phải được kiểm tra và tính lại.
- **Đã chấp thuận nội dung giao dịch:** khách xác nhận đúng tập hàng, lượng, điều kiện và số tiền của một bản còn hiệu lực.
- **Cửa hàng đã chấp nhận đơn:** đủ hàng, quyền và các điều kiện đặt khác; kết quả được ghi nhận cho một ý định đặt duy nhất.

Việc mở hoặc đóng thông báo không được tự trừ điểm, dùng lượt mã, giữ hàng vô thời hạn hay tạo một đơn mới. Giá đang xem cũng không phải giá đã chốt cho một đơn được chấp nhận trước đó. Các ranh giới này phải được thể hiện nhất quán ở giỏ, màn hình thanh toán và kết quả đặt.

## 2. Xác định chính xác thay đổi, nguyên nhân và phạm vi bị ảnh hưởng

Thông báo tốt không bắt đầu từ câu chữ mà từ một bản chênh lệch có thể đối chiếu. Mỗi thay đổi cần trả lời: đối tượng nào, từ giá trị nào sang giá trị nào, theo căn cứ gì và ảnh hưởng đến quyết định nào của khách. Nếu không có dữ liệu so sánh, giao diện dễ báo “giá tăng” trong khi chỉ phí giao thay đổi, hoặc báo “hết hàng” khi thực ra kho đang chọn không phục vụ địa chỉ.

| Nhóm thay đổi | Dữ kiện cần xác định | Phạm vi thông báo và lựa chọn |
|---|---|---|
| Giá hoặc điều kiện bán | Dòng, cấu hình, giá cũ/mới, phạm vi bảo lưu nếu có | Từng dòng và tổng; giữ lựa chọn mua hoặc bỏ chọn, không tự đổi cấu hình |
| Khả năng đáp ứng | Lượng muốn mua, lượng đề nghị được, nguồn phục vụ và tính chất chỗ giữ | Dòng thiếu và phần phụ thuộc; mua lượng khác, chờ theo chính sách hoặc bỏ chọn |
| Ưu đãi | Điều kiện mất/thay đổi, tập xét ngưỡng, tập nhận giảm và số giảm | Mã, dòng nhận giảm, quà hoặc phí; không chỉ một nhãn tổng |
| Quyền khách | Nhóm/hạng/điểm tại mốc xét, điều kiện hiệu lực và hạn mức | Giải thích đúng quyền còn dùng được; không công khai dữ liệu không cần thiết |
| Giao nhận | Địa chỉ, dịch vụ, phí và lời hứa có liên quan | Nhóm giao hoặc toàn phương án; đổi cách nhận phải được tính lại |
| Cấu hình hoặc nhà bán | Thành phần mua, bên chịu nghĩa vụ, điều kiện bảo hành/trả | Cần khách chọn rõ; không coi cùng tên hoặc cùng giá là tương đương |
| Dữ liệu chưa xác định | Nguồn cần kiểm tra chưa trả kết quả hoặc đang đối chiếu | Cho biết chưa thể kết luận, không chuyển “chưa biết” thành “không được hưởng” |

**Nguyên nhân nghiệp vụ khác với lỗi xử lý.** “Bản giỏ đã thay đổi trên thiết bị khác” là xung đột phiên bản; “Mã M120 không còn đủ ngưỡng vì phần chọn chỉ còn 840.000đ” là kết quả xét quyền; “Chưa kiểm tra được mã” là chưa có kết quả. Ba trường hợp cần ba đường đi khác nhau. Không nên dùng một thông báo “Mã không hợp lệ” cho cả ba.

Phạm vi tính cũng phải được nói đúng. Nếu giỏ lưu năm dòng nhưng khách chỉ chọn hai dòng để mua, thay đổi tiền cần so sánh trên đúng phần chọn. Một món còn lưu mua sau không được bí mật đưa vào nền xét mã. Nếu thay đổi một thành phần làm bộ không còn hợp lệ, thông báo phải bao quát bộ hoặc phần số lượng bị tác động, thay vì chỉ gắn lỗi vào một SKU rồi để tổng tiền bộ không đổi.

Không nhất thiết hiển thị cho khách mã kho hoặc cấu trúc kỹ thuật. Có thể nói “Không còn đủ 2 chiếc để giao đến địa chỉ này” nếu đó là căn cứ đúng. Nhưng hồ sơ đối chiếu cần giữ phạm vi đã xét, để vận hành không giải thích thành hết hàng trên toàn hệ thống.

## 3. Phân loại mức can thiệp theo hậu quả đối với khách

Một thay đổi nhỏ về cách trình bày không cần có cùng mức chặn như việc đổi nhà bán. Ngược lại, tổng tiền giảm không có nghĩa thay đổi ít quan trọng: tổng có thể giảm vì một món đã bị loại, thời gian giao dài hơn hoặc quyền trả hàng khác. Mức can thiệp phải dựa trên hậu quả và chính sách đã công bố, không chỉ dựa vào dấu cộng/trừ của tổng tiền.

Có thể đặc tả bốn mức trong cùng một mô hình:

| Mức | Ví dụ | Hành vi được phép | Điều không được suy ra |
|---|---|---|---|
| Thông tin | Sắp lại nhóm hiển thị, không đổi tập hàng hay tiền/quyền | Cập nhật cách nhìn, giữ bản nội dung đã đồng ý nếu thật sự không đổi nghĩa | Khách đã đồng ý một nhà bán hoặc cấu hình mới |
| Cần xem lại | Giá hiện tại thay đổi trước cam kết, tổng được tính lại | Đánh dấu chênh lệch; cho khách kiểm tra bản mới trước đặt | Đóng thông báo đồng nghĩa đã chấp thuận mức thu mới |
| Cần chọn phương án | Thiếu một món, cần giảm lượng, thay món hoặc đổi nơi nhận | Giữ nguyên ý định cũ để so sánh; tạo bản đề xuất từ lựa chọn rõ ràng | Tự giảm số lượng hay tự thay món vì tổng rẻ hơn |
| Chưa thể tiếp tục | Chưa có phương án hợp lệ, thiếu kiểm tra bắt buộc hoặc đang chưa rõ kết quả đặt | Chặn việc tạo cam kết mới; cho thao tác giải quyết phù hợp | Xóa toàn bộ giỏ hoặc kết luận đơn cũ thất bại |

Các mức trên là mô hình mẫu. Người phân tích phải chốt quy tắc của sản phẩm, nhất là trường hợp giảm giá. Một dịch vụ có thể cho phép tự áp giá thấp hơn nếu không thay đổi bất kỳ nghĩa vụ, tập hàng hay quyền nào, nhưng phải lưu được căn cứ đó. Không được mở rộng quyền tự áp giá sang đổi cấu hình, đổi nguồn ưu đãi hoặc thay chính sách hoàn chỉ vì tổng không tăng.

Cần xem xét **thay đổi vật chất** đối với sự chấp thuận: tên hàng, cấu hình, số lượng, nhà bán, tiền từng dòng, tổng phải trả, nguồn quyền, phí và điều kiện giao có làm thay đổi điều mà khách định mua không? Ví dụ, hai bản đều 900.000đ nhưng một bản phân bổ A 540.000đ/B 360.000đ, bản khác A 500.000đ/B 400.000đ. Tiền hoàn khi trả B đã khác. Không được dùng “tổng không đổi” để bỏ qua việc rà lại bản nội dung.

Một lần điều chỉnh có thể đồng thời chứa thay đổi thông tin và thay đổi cần chọn. Nên đặt hành động giải quyết quan trọng lên trước, rồi cho mở chi tiết; không tạo chuỗi hộp thoại riêng lần lượt cho giá, mã và quà khiến khách đồng ý từng mảnh của những bản đã hết hiệu lực.

Thông báo quan trọng cũng cần đến được người không quan sát trực tiếp vùng vừa đổi. Khi tổng hoặc trạng thái cập nhật mà không chuyển bước, yêu cầu nghiệm thu nên xác định nội dung nào được công nghệ hỗ trợ thông báo, không chỉ đổi màu số tiền. Khách dùng bàn phím cần tới được hành động xem bản mới hoặc quay lại, không bị buộc chọn món thay mới thoát được. Đây là yêu cầu thiết kế thông báo để mọi người có thể nhận biết và quyết định; không phải lý do hiện thêm hộp thoại cho mọi thay đổi nhỏ. Các tài liệu W3C cuối bài dùng để tra cứu cách báo trạng thái và ngăn sai sót ở bước giao dịch quan trọng, không thay chính sách giá của cửa hàng.

## 4. Đặc tả hợp đồng thông báo và tập lựa chọn

Mỗi thông báo có thể coi là một đầu ra nghiệp vụ gắn với **một bản giỏ và một bản kết quả tính**. Nó không chỉ là một đoạn văn. Đặc tả cần đủ để khi khách chọn một hành động, các bộ phận hiểu hành động đó tác động đến tập hàng nào, dữ kiện nào còn cần kiểm tra và trạng thái tiếp theo là gì.

| Thành phần | Nội dung cần chốt | Ví dụ diễn đạt |
|---|---|---|
| Điều đã đổi | Những dòng và quyền bị ảnh hưởng so với bản đã hiển thị | “Giá A tăng 20.000đ/chiếc; B hiện chưa đủ hàng.” |
| Hệ quả | Lượng, tiền, mã, quà và phí thay đổi, có bản tổng hợp | “Nếu chỉ mua A và C, mã M120 và quà không còn đủ điều kiện.” |
| Mức chắc chắn | Đề xuất, kết quả đã kiểm tra hay cam kết đã chấp nhận | “Số lượng đề nghị hiện tại chưa phải chỗ giữ.” |
| Lựa chọn | Các phương án thật sự được cung cấp, không phải lời hứa giả | “Xem phần còn sẵn”, “Chọn món thay B”, “Quay lại giỏ” |
| Nội dung hành động | Bỏ chọn, xóa, giảm lượng hay chọn thay; phạm vi rõ ràng | “Chỉ mua A × 2 và C × 1” không được thực hiện như “xóa B vĩnh viễn” |
| Điều kiện tiếp tục | Bản nào cần khách đồng ý và kiểm tra nào cần hoàn tất | “Kiểm tra bản mới trước khi đặt.” |
| Kết quả khi không chọn | Lưu ý định cũ, giữ dòng bị chặn hoặc rời bước mua | Đóng thông báo để về giỏ, không tạo đơn |
| Căn cứ đối chiếu | Định danh bản, nguyên nhân, thời điểm đánh giá, lựa chọn và kết quả | Phục vụ giải thích, không bắt khách đọc mã kỹ thuật |

Tên nút phải tương ứng với hậu quả. “Tiếp tục” là nhãn quá mơ hồ nếu hệ thống sắp bỏ một món. “Chọn phần còn sẵn” chỉ tạo phương án; “Đặt theo bản này” mới là yêu cầu chấp nhận một giao dịch. Nếu bước chọn mới thay đổi giỏ mà chưa giữ hàng, cần nói rõ điều đó tại nơi người mua ra quyết định.

Không nên thiết kế phương án không thể thực hiện. “Chờ hàng” chỉ có nghĩa khi hệ thống thật sự hỗ trợ danh sách chờ, đặt trước hoặc thông báo có hàng, và từng cơ chế có điều kiện riêng. Nếu chỉ lưu món vào giỏ chưa cam kết, phải gọi đúng là lưu lại hoặc mua sau; không được làm khách hiểu đã giữ vị trí trong hàng đợi.

Một món thay thế cần hiển thị đủ khác biệt có ý nghĩa: hàng, cấu hình, lượng, nhà bán nếu khác, giá và quyền liên quan. Không dùng ảnh giống nhau, giá ngang nhau hoặc câu “tương đương” làm bằng chứng khách đã chấp thuận. Món được đề xuất có thể hết trước lúc chấp nhận; phương án cần có kết quả kiểm tra lại, không phải nút bảo đảm luôn thành công.

Khách cũng cần quyền **không tiếp tục**. Quay lại giỏ hoặc giữ nguyên dòng chưa mua là lựa chọn hợp lệ. Nếu người mua không đồng ý bản giá tăng, hệ thống không được chuyển sang một phương án thanh toán khác để thu cùng ý định mà bỏ qua sự từ chối ấy.

## 5. Tính một bản điều chỉnh nhất quán trước khi viết câu giải thích

Thông báo không được lấy giá ở một phiên bản, mã ở phiên bản khác và phí ở phương án giao trước. Tập hàng cuối cùng của phương án cần được xác định trước; sau đó tính theo thứ tự đã chốt của dịch vụ. Kết quả phải giải thích được bằng tiền và lượng của chính tập ấy.

Một chuỗi nghiệp vụ mẫu:

1. Xác định khách, giỏ, bản đang xem, phần chọn và cách nhận.
2. Kiểm tra danh tính hàng, cấu hình, trạng thái bán và lượng có thể đề nghị.
3. Nếu không đáp ứng đủ ý định, tạo các phương án mà chính sách cho phép; không âm thầm thay ý định.
4. Với từng phương án, xác định giá, các lớp giảm, điểm đổi và tập xét ngưỡng theo đúng thứ tự.
5. Tính quyền quà, phí giao và hỗ trợ phí trên đúng phạm vi.
6. Phân bổ khoản giảm đến dòng hoặc đơn vị cần phục vụ hủy/trả; làm tròn có bảo toàn tổng.
7. Tạo bản chênh lệch với bản khách đã thấy, gồm cả thay đổi không làm đổi tổng.
8. Nhận lựa chọn và sự chấp thuận cần thiết; kiểm tra bản còn hiệu lực tại mốc nhận đơn.

Nếu có nhiều phương án, mỗi phương án là một kết quả độc lập. Không cộng ưu đãi của phương án mua đủ với phí của phương án mua phần còn sẵn. Cũng không chọn giá thấp nhất của mỗi dòng từ những phương án không thể cùng thực hiện.

**Các đẳng thức cần đối chiếu** trong phạm vi tiền hàng và phí của bài:

- Tổng tiền hàng trước giảm bằng tổng giá bán của lượng được chọn, không gồm dòng chỉ lưu.
- Tổng giảm đã cấp bằng tổng phần giảm của các dòng/đơn vị nhận giảm.
- Tiền hàng ròng bằng tiền trước giảm trừ các khoản giảm được áp dụng.
- Tổng phải trả bằng tiền hàng ròng cộng phí khách chịu và các khoản được đặc tả, không cộng lại giá tham khảo của quà.
- Chênh lệch tổng phải trả bằng tổng các chênh lệch thành phần; một lợi ích bị mất không được tính hai lần.

Khi khoản giảm không chia hết đến đồng, cần quy tắc phần dư ổn định. Ví dụ một khoản 100.000đ chia đều cho ba đơn vị có cùng nền: các phần giảm có thể là 33.334đ, 33.333đ, 33.333đ theo thứ tự đơn vị đã chốt. Không hiển thị mỗi món giảm 33.333đ rồi âm thầm dùng tổng 100.000đ. Cũng không để thứ tự sắp xếp trên màn hình đổi đơn vị nhận thêm một đồng của đơn đã chấp nhận.

Thông báo cho khách không phải trình bày toàn bộ công thức ở lớp đầu, nhưng phải có đường xem chi tiết để giải thích số phải trả và quyền hoàn. Nếu một con số chỉ là ước tính chưa gồm phí, nhãn và nút tiếp tục không được làm nó trông như tổng cuối đã sẵn sàng thu.

## 6. Ví dụ hoàn chỉnh: thiếu B, đổi giá A và hai phương án tiếp tục

### 6.1. Dữ kiện và chính sách của ca chính

Cửa hàng bán hàng vật lý, giá trong ví dụ đã bao gồm các thành phần tiền hàng cần tính; không có thuế hoặc phụ phí ẩn bổ sung ngoài phí giao nêu rõ. Khách K-8 đang xem giỏ G-80, bản nội dung v10 và báo giá Q10 lúc 10:00. Thêm vào giỏ chỉ lưu ý định, chưa giữ hàng hay dùng lượt mã.

| Dòng | Lượng chọn | Giá một đơn vị ở Q10 | Tiền trước giảm |
|---|---:|---:|---:|
| L-A: bình A | 2 | 300.000đ | 600.000đ |
| L-B: túi B | 1 | 400.000đ | 400.000đ |
| L-C: cốc C | 1 | 200.000đ | 200.000đ |
| Tổng hàng | 4 | — | 1.200.000đ |

Mã M120 giảm cố định 120.000đ khi tiền hàng trước mã của **phần chọn** đạt 1.100.000đ; nhận giảm trên tất cả hàng mua trong phần chọn, phân bổ theo tỷ trọng. Quà G giá 0đ dành cho giỏ có tiền hàng sau mã từ 1.000.000đ; một đơn được một G, không cộng giá tham khảo G vào phải trả. Phí giao Q10 là 30.000đ.

Ở Q10, phần giảm A/B/C lần lượt 60.000đ/40.000đ/20.000đ. Tiền ròng A 540.000đ, B 360.000đ, C 180.000đ, tổng 1.080.000đ. Khách được đề nghị G; tổng phải trả dự kiến **1.110.000đ**. Mỗi A có tiền hàng ròng 270.000đ. Mã và G vẫn chỉ là quyền dự kiến trước khi đủ điều kiện chấp nhận.

Lúc 10:03 hệ thống đánh giá lại: giá A hiện là 320.000đ/chiếc; không còn B đề nghị được cho địa chỉ này; phí giao hiện tại 45.000đ. C vẫn 200.000đ. Không có chính sách bảo lưu Q10. Hệ thống hỗ trợ bỏ chọn B để mua phần còn sẵn hoặc cho khách chủ động chọn túi D giá 360.000đ thay B. D là SKU khác, không được tự đưa vào giỏ như đã đồng ý. Hệ thống không hỗ trợ đặt trước B trong ca này.

### 6.2. Phương án chỉ mua A và C

B vẫn được lưu với lượng mong muốn 1, trạng thái chưa thể mua; phương án P1 bỏ chọn B. P1 có A 2 × 320.000đ = 640.000đ và C 200.000đ, tổng hàng 840.000đ. M120 mất ngưỡng, giảm 0đ. G mất điều kiện vì tiền hàng sau mã còn 840.000đ. Phí giao 45.000đ. Tổng P1 là **885.000đ**.

So với Q10, P1 giảm tổng 225.000đ nhưng không phải “khách được giảm thêm 225.000đ”. Các thay đổi độc lập là A tăng 40.000đ, bỏ B giảm 400.000đ tiền trước mã, mất M120 làm tăng 120.000đ và phí tăng 15.000đ. Cộng: 40.000 − 400.000 + 120.000 + 15.000 = −225.000đ. Quà G giá 0đ bị mất không sinh một khoản tiền trừ cộng nữa.

Một thông báo phù hợp ở lớp chính:

> B hiện không còn đủ hàng để giao đến địa chỉ này. Giá A tăng từ 300.000đ lên 320.000đ/chiếc và phí giao tăng 15.000đ. Nếu chỉ mua A × 2 và C × 1, tổng mới là 885.000đ; mã M120 và quà G không còn đủ điều kiện.

Các lựa chọn thực sự có thể thực hiện: xem và chọn P1; mở danh sách món thay B; quay lại giỏ. Không có nút “Giữ B” vì ca này không hỗ trợ giữ hàng chờ nhập. Nút mua P1 phải dẫn đến xem đúng tập A/C, không được giữ dấu chọn B khiến bước cuối lại báo thiếu mà không giải thích.

### 6.3. Phương án khách chủ động chọn D thay B

Khách chọn D và chấp thuận thay SKU; hệ thống tạo P2, giỏ v12 và báo giá Q12, không ghi đè lịch sử Q10. Dùng D 360.000đ, A 640.000đ, C 200.000đ: tổng trước mã là 1.200.000đ. M120 tiếp tục đủ ngưỡng; tỷ lệ A/D/C là 640/360/200 nên phần giảm tương ứng 64.000đ/36.000đ/20.000đ.

| Dòng được chọn ở Q12 | Trước mã | Phần M120 | Tiền hàng ròng | Theo đơn vị |
|---|---:|---:|---:|---|
| A × 2 | 640.000đ | 64.000đ | 576.000đ | Mỗi A 288.000đ |
| D × 1 | 360.000đ | 36.000đ | 324.000đ | Một D 324.000đ |
| C × 1 | 200.000đ | 20.000đ | 180.000đ | Một C 180.000đ |
| Tổng hàng | 1.200.000đ | 120.000đ | 1.080.000đ | — |

P2 vẫn được đề nghị G, phí 45.000đ, tổng phải trả **1.125.000đ**. So với Q10, tổng tăng 15.000đ: A tăng 40.000đ, D thay B có giá trước mã thấp hơn 40.000đ, mã không đổi 120.000đ, phí tăng 15.000đ. D rẻ hơn B không có nghĩa tổng đơn phải giảm; thông báo cần giải thích đúng phạm vi.

Dòng B không được trở thành một D chỉ bằng cách đổi nhãn. Cần lưu rằng khách đã chọn thay B bằng D, cấu hình của D và phạm vi lượng được thay. Tùy chính sách giỏ, B có thể tiếp tục nằm ở phần mua sau hoặc được đánh dấu đã thay trong lịch sử; lựa chọn đó phải được mô tả rõ. Ca này lưu B ở phần không chọn, D là dòng được chọn mới. G vẫn là dòng quà có nguồn quyền từ Q12, không phải mặt hàng khách trả 0đ độc lập với điều kiện.

### 6.4. Từ lựa chọn đến đơn và một lần trả D

Khách xem đủ A/D/C/G và 1.125.000đ, bấm đặt theo Q12 lúc 10:06, ý định I-80. Tại mốc chấp nhận, cửa hàng kiểm tra đủ nguồn A:2, D:1, C:1 và G:1, mã/quyền còn hợp lệ; ghi một đơn O-80. Chính sách ca chính cho chờ thu và giữ đến 10:16. Khi thu đủ lúc 10:08, nghĩa vụ chuyển sang phục vụ giao; tác vụ hết chờ thu cũ không được tự giải phóng hàng đã được phục vụ hợp lệ.

Nếu mất phản hồi, gửi lại I-80 với cùng nội dung phải trả cùng O-80 và bản Q12 đã chốt, không tính lại theo Q13 của danh mục và không thêm một lần giữ. Khi giao, lượng đã xuất không còn đồng thời nằm trong giữ chưa xuất.

Sau thu và giao đủ, khách trả D vì lỗi đã được nhận và duyệt. Chính sách ca trả này bảo lưu giá ròng A/C, phí giao 45.000đ đã thực hiện không hoàn, miễn thu hồi G; đây là giả định của tình huống, không phải quy tắc mặc định cho mọi cửa hàng. Quyền hoàn D là **324.000đ** theo Q12. Không dùng 360.000đ giá trước mã, cũng không dùng 360.000đ tiền ròng B của Q10.

Hồ sơ R-D80 được gửi lại khi tiền hoàn còn chờ phải trả trạng thái cũ; 324.000đ đang xử lý chiếm hạn mức của chính đơn vị D đó. Sau hai thông báo cùng khoản hoàn thành công, tổng hoàn vẫn 324.000đ. Tiền ròng 1.125.000 − 324.000 = **801.000đ**, khớp A 576.000 + C 180.000 + phí 45.000. D nhận về khu kiểm tra chưa tự tăng khả dụng hứa bán. Thông báo của giỏ không còn quyền sửa lại cam kết tiền của O-80.

### 6.5. Hai nhánh biên độc lập

**D cuối bị người khác giữ trước 10:06:** Q12 là đề xuất không giữ hàng nên hệ thống không được chấp nhận đủ A/D/C khi thiếu D, cũng không được tự quay về P1. Cần thông báo D không còn đủ, giải thích phương án trước chưa thành đơn và cho khách chọn lại. Nếu không chấp nhận đơn, phần giữ tạm phải được giải quyết theo kết quả, không để giữ A/C và lượt mã treo vô căn cứ. Nhánh này thay ca chính từ trước chấp nhận, không cộng tồn hay tiền vào O-80 đã thành công.

**Thu muộn sau giải phóng:** nhánh khác bắt đầu khi O-80 đã được chấp nhận nhưng chưa thu trong hạn, đến 10:16 giữ hết hiệu lực hợp lệ và D sau đó thuộc giao dịch khác. Chính sách ca này không tiếp tục đơn nếu thiếu D. Khoản thực nhận 1.125.000đ lúc 10:18 không tự khôi phục chỗ giữ. Phải ghi đúng thực thu và một nghĩa vụ hoàn toàn bộ 1.125.000đ, thông báo không thể thực hiện đơn và trạng thái hoàn; không chỉ báo “Thanh toán thất bại” trong khi đã có tiền. Kết quả thu/hoàn gửi lặp không nhân tiền hay đơn. Nhánh này không cộng thêm khoản thu vào lịch sử trả D của ca chính.

### 6.6. Sản phẩm mẫu TB-G80: bộ quyết định và sổ thông báo đầu-cuối

Đầu ra dưới đây là mẫu bàn giao nghiệp vụ hoàn chỉnh cho chính G-80, không phải một giao dịch cộng thêm vào ca chính. Nó liên kết được nội dung người mua thấy với hành vi mà hệ thống phải thực hiện. Các giá, điều kiện và chính sách trả giữ nguyên ở mục 6.1–6.5.

| Thành phần TB-G80 | Giá trị hoặc quy tắc phải bàn giao | Cách đối chiếu |
|---|---|---|
| Bản trước | G-80 v10/Q10, A:2/B:1/C:1; G dự kiến; tổng 1.110.000đ | Xác định đúng bản khách đã thấy, không lấy bất kỳ bản cũ nào |
| Căn cứ điều chỉnh | 10:03: A tăng 20.000đ/chiếc, B không đủ cho địa chỉ hiện tại, phí tăng 15.000đ; không bảo lưu Q10 | Không diễn đạt thành B ngừng bán toàn hệ thống hoặc đã giữ hàng |
| Phương án P1 | A:2/C:1, B lưu không chọn; M120/G không đủ; 885.000đ | Nút “Xem phần còn sẵn” chỉ tạo/xem phương án này, không lập đơn |
| Phương án P2/Q12 | Khách chọn D thay B; A:2/D:1/C:1/G:1; 1.125.000đ; B không chọn | Giảm A/D/C 64.000/36.000/20.000đ, mỗi A ròng 288.000đ; không trộn P1 |
| Bản cần chấp thuận | Nội dung Q12 và cách nhận, phí 45.000đ, quyền G, mức chắc chắn trước nhận đơn | Sự kiện đóng thông báo hoặc đồng ý Q10 không thay sự chấp thuận Q12 |
| Phạm vi yêu cầu I-80 | Chính tập Q12 với A-1/A-2, D-1, C-1 và nguồn quyền G; một lần đặt | Cùng I-80/cùng nội dung trả kết quả cũ; đổi sang P1 là xung đột nội dung |
| Kết quả nhận đơn | 10:06 đủ hàng và quyền thì một O-80; giữ A:2/D:1/C:1/G:1 đến 10:16 theo điều kiện chờ thu | Thiếu D thì chưa nhận đủ phương án; không tự thay bằng P1 |
| Sau thu/giao | Thu đủ 1.125.000đ lúc 10:08; chuyển phục vụ rồi xuất/giao đúng lượng | Hạn chờ thu cũ không giải phóng hàng của đơn đang phục vụ; không giữ lặp lượng đã xuất |
| Chính sách trả D | R-D80 chấp nhận đúng D-1; bảo lưu A/C và phí đã giao, miễn thu hồi G có căn cứ | Quyền hoàn 324.000đ, không phải 360.000đ; D nhập khu kiểm tra |
| Tiền hoàn | Một nghĩa vụ RF-D80, theo dõi phần đang xử lý và đã hoàn | Chỉ một hoàn 324.000đ dù gửi lại hồ sơ hoặc nhận kết quả hai lần |
| Lưu dấu thông báo | Bản trước/sau, nguyên nhân, tập phương án, hành động khách, bản đồng ý và kết quả I-80 | Có thể tái dựng khách chọn D hay chỉ nhìn đề xuất; không cần lộ dữ liệu ngoài giao dịch |

**Sổ quan sát của ca thành công:** cột tiền là số đã có bằng chứng thực hiện, không phải số trên báo giá. Khoản đang hoàn là phần đã chiếm quyền nhưng chưa có xác nhận hoàn thành.

| Mốc | Thông báo và quyết định của khách | Kết quả hàng/quyền | Đối chiếu tiền |
|---|---|---|---|
| CS00: mở Q10 rồi nhận thay đổi 10:03 | Thấy nguyên nhân A/B/phí và hai đường tiếp tục; chưa chọn | Chưa có đơn, giữ hoặc lượt tiêu do chỉ mở thông báo | 1.110.000đ là tổng cũ dự kiến; thực thu 0đ |
| CS01: khách chọn D, xem Q12 | P2 nói rõ thay SKU, G còn dự kiến, phí và tổng mới | A:2/D:1/C:1, B lưu không chọn; chưa giữ chỉ vì xem Q12 | Đề nghị 1.125.000đ; thực thu 0đ |
| CS02: đồng ý Q12, I-80 được nhận 10:06 | Hiện O-80 chờ thu; gửi lại cùng I-80 trả chính O-80 | Một giữ A:2/D:1/C:1/G:1; một cam kết Q12 | Phải thu 1.125.000đ; thực thu 0đ |
| CS03: thu đủ 10:08 rồi giao đủ | Hiện đúng trạng thái thu/giao; đồng hồ cũ không báo giả hết D | Chuyển phục vụ, sau xuất không còn giữ lượng ấy | Thực thu 1.125.000đ; hoàn 0đ |
| CS04: nhận và duyệt D-1 | Thông báo quyền hoàn 324.000đ và đang xử lý, không nói đã hoàn | D-1 vào kiểm tra; A/C và G theo chính sách mục 6.4 | Đang hoàn 324.000đ; đã hoàn 0đ; còn giữ tiền thực tế 1.125.000đ, gồm khoản phải hoàn |
| CS05: cùng hồ sơ gửi lại khi chưa rõ | Trả trạng thái R-D80/RF-D80, không mời tạo hoàn mới cho cùng D | Không thêm quyền, không nhận D lần hai | Vẫn đang hoàn 324.000đ; không cấp thêm hạn mức |
| CS06: RF-D80 thành công, kết quả đến lại | Chỉ một thông báo kết quả có căn cứ, không cộng số tiền hai lần | D vẫn cần kết quả kiểm tra trước khi hứa bán lại | Đã hoàn 324.000đ, đang hoàn 0đ; ròng 801.000đ = A 576.000 + C 180.000 + phí 45.000 |

**Bộ Given–When–Then của sản phẩm mẫu:** các ca biên ghi rõ thay cho ca chính, không nối vào sổ CS00–CS06.

| Mã | Given — tiền đề | When — sự kiện | Then — kết quả nghiệm thu |
|---|---|---|---|
| CS-G1 | Q10 đã đổi, khách chưa chọn P1/P2 | Đóng thông báo hoặc chỉ mở chi tiết D | Không ghi chấp thuận Q12, không sinh I-80/O-80, không giữ D hay tiêu lượt |
| CS-G2 | P1 đang hiện, khách chủ động chọn D và đủ cấu hình | P2 được tính và hiển thị | A:2/D:1/C:1/G:1, tổng 1.125.000đ; B vẫn không chọn; phân bổ 576.000/324.000/180.000đ ròng |
| CS-G3 | Q12 hiện tại; thiết bị khác nhận lại phản hồi P1 | Phản hồi cũ 885.000đ tới muộn | Không ghép tổng P1 vào hàng P2, không tự xóa D hoặc đánh dấu đồng ý bản khác |
| CS-G4 | Đúng Q12 được đồng ý, đủ hàng/quyền 10:06 | I-80 nhận thành công nhưng trình duyệt mất phản hồi, gửi lại cùng nội dung | Một O-80 và một tập giữ; trả kết quả của I-80; đổi I-80 sang P1 phải báo xung đột |
| CS-G5 | CS03 và D-1 đủ điều kiện, chưa có quyền trả đã cấp | Chấp nhận R-D80 rồi gửi lại lúc RF-D80 còn chờ | Một quyền hoàn 324.000đ; “đang xử lý” không thành “đã hoàn” và không mở hạn mức mới |
| CS-G6 | RF-D80 đang chờ sau CS04 | Hai xác nhận cùng khoản hoàn thành công đến | Tổng hoàn 324.000đ một lần, ròng 801.000đ; không tự tăng D có thể bán |
| CS-G7 | Nhánh thay CS02: D cuối đã được giữ cho khách khác, chưa có O-80 | Khách bấm đặt Q12 | Không nhận đủ P2, không tự mua P1; giải thích D thiếu và cho chọn lại; xử lý giữ tạm theo kết quả |
| CS-G8 | Nhánh thay CS03: O-80 chưa thu, hết giữ hợp lệ 10:16, D thuộc đơn khác; không tiếp tục | Thực nhận muộn 1.125.000đ và kết quả tới lại | Một thực thu/một nghĩa vụ hoàn toàn bộ; nói rõ không thực hiện được cùng trạng thái tiền; không đổi thành P1 để giữ tiền |

### 6.7. Vì sao chọn bộ quyết định này?

1. **Lưu ý nghĩa hành động thay vì chỉ lưu câu chữ.** “Xem phần còn sẵn” khác “Đặt phần này”; liên kết bản và phạm vi cho phép kiểm tra khách có thật sự mua A/C hay đã chọn D. Câu thông báo có thể được biên tập mà không làm đổi nghĩa vụ.
2. **Tính một bản chênh lệch có số kiểm chứng.** P1 giảm 225.000đ vì bốn thành phần, P2 tăng 15.000đ dù D rẻ hơn B. Điều này tránh biến phần hàng bị loại thành “tiết kiệm” và tránh ghép phí, mã của hai phương án.
3. **Tách đề xuất, chấp thuận và kết quả nhận đơn.** D vẫn có thể hết sau lúc xem Q12. Khóa nghĩa của I-80 giúp giải quyết mất phản hồi mà không ép khách tạo đơn mới; thông báo thiếu hàng phải nói đúng mốc chưa nhận hay đã có cam kết.
4. **Theo tiếp một đơn vị đến tiền hoàn.** Gắn D-1 với 324.000đ lịch sử và RF-D80 khiến trạng thái đang chờ chiếm đúng quyền; kết quả lặp không tăng tiền. Kho nhận hàng trả và điều kiện hứa bán lại vẫn độc lập với việc thông báo hoàn thành công.

## 7. Từ lựa chọn đến chấp thuận: thiết kế những gì nút bấm thực sự làm

Lựa chọn nên được mô tả thành đầu vào và đầu ra, không phải danh sách nhãn nút. Ví dụ “Chỉ mua phần còn sẵn” cần chỉ rõ bỏ chọn B và tính lại P1, chứ không xóa B khỏi mọi thiết bị hoặc gửi ngay yêu cầu thu 885.000đ. “Thay bằng D” là chọn một sản phẩm khác; nếu D cần cấu hình, khách phải chọn cấu hình hợp lệ trước khi có bản để chấp thuận.

| Hành động | Tác động lên ý định/giỏ | Điều phải đánh giá lại | Đầu ra quan sát được |
|---|---|---|---|
| Xem chi tiết | Không thay lượng hoặc quyền | Không cần thay bản chỉ vì mở chi tiết | Bảng cũ/mới trên cùng căn cứ |
| Bỏ chọn B | B còn lưu nhưng ra khỏi phần mua | Mã, quà, phí, tổng và phần phân bổ | P1 885.000đ, B không được đưa vào yêu cầu đặt |
| Giảm lượng | Chỉ thay lượng của phạm vi đã chọn | Bậc giá, định mức bộ, giới hạn, ngưỡng và giữ nếu có | Bản mới nói rõ muốn mua và đề nghị được |
| Chọn thay D | Có lựa chọn hàng mới rõ ràng | Cấu hình, điều kiện bán, giá, tồn/quyền | Q12 có D; lịch sử lựa chọn B được giải thích |
| Đổi cách nhận | Không mặc nhiên đổi hàng | Vùng phục vụ, nguồn, giá theo kênh, ưu đãi và phí | Bản mới với đúng cách nhận |
| Lưu mua sau | Rời phần chọn theo phạm vi | Tiền phần chọn còn lại và giải phóng hợp lệ | Không còn nằm trong tổng mua hiện tại |
| Quay lại | Chưa chấp thuận giao dịch mới | Có thể giữ trạng thái cần xem lại | Không có đơn/thu/giữ mới do việc đóng thông báo |
| Đặt theo bản này | Yêu cầu chấp nhận một ý định | Bản, hàng, quyền, điều kiện tại mốc đặt | Một kết quả đơn hoặc lý do chưa chấp nhận |

Cần tách **không đồng ý** khỏi **hết thời gian**. Khách từ chối Q12 có thể tiếp tục xem Q10 để hiểu lịch sử nhưng không được đặt theo Q10 đã hết hiệu lực. Khách không làm gì không tự đồng ý sau vài giây. Đồng hồ của thông báo cũng không được đặt lại hạn giữ của một đơn đã chấp nhận.

Nếu dùng biểu thị “Tôi đã xem các thay đổi”, phải xác định đó có phải bước chấp thuận nội dung hay chỉ xác nhận đã thấy. Dù có ô chọn, nút đặt vẫn phải gắn với đúng bản, đúng tập hàng và đúng kết quả tiền. Một dấu chọn đã lưu từ Q11 không có hiệu lực cho Q12 khi D hoặc tiền ròng từng đơn vị đã khác.

Bản chấp thuận nên bao gồm căn cứ khách có thể hiểu: hàng, lượng, vai trò mua/quà, tổng và điều kiện liên quan. Không nhất thiết bắt khách đồng ý riêng từng khoản giảm nhỏ; có thể một bước cho cả bản nhất quán. Nhưng bước ấy phải cho cơ hội xem thay đổi, không che giá tăng trong một mục đóng sẵn trong khi nút chính nói “Giữ nguyên đơn”.

## 8. Nhiều thay đổi, nhiều thiết bị và yêu cầu gửi lại

Thông báo có thể đúng tại lúc tạo nhưng sai tại lúc khách bấm. Nếu hai thiết bị cùng mở giỏ, một thiết bị chọn P1 còn thiết bị kia thay D, hệ thống cần phân xử bản nội dung thay vì để hai thông báo cùng ghi đè. Một kết quả cũ đến muộn không được kéo màn hình quay lại bản đã bị thay thế.

Phân biệt ba định danh nghiệp vụ:

- **Bản giỏ:** nội dung đang được sửa, gồm phần chọn và các dòng phụ thuộc.
- **Bản báo giá/đề xuất:** kết quả tính trên đúng nội dung và điều kiện đánh giá, có mức hiệu lực rõ ràng.
- **Ý định đặt:** một yêu cầu chấp nhận cụ thể, dùng để xác định gửi lại hay một lần mua thực sự mới.

Nếu hành động còn hợp lệ trên bản mới, sản phẩm có thể cho áp lại sau kiểm tra theo quy tắc đã đặc tả. Nhưng không được tự suy ra rằng “bỏ chọn dòng 2” của màn hình cũ nay là bỏ chọn D chỉ vì D đang ở vị trí thứ hai. Định danh dòng ổn định và quan hệ thay thế phải quyết định phạm vi. Khi ý nghĩa không còn chắc chắn, trả xung đột và cho khách chọn trên bản hiện tại.

Một số tình huống cần quy định rõ:

| Tình huống | Cách xử lý có căn cứ | Cách làm sai ý định |
|---|---|---|
| Q11 đến sau Q12 | Chỉ giữ kết quả phù hợp bản hiện tại; có thể cho xem lịch sử | Đổi tổng về 885.000đ trong khi D vẫn được chọn |
| Khách bấm hai lần “Chọn P1” cùng yêu cầu | Một thay đổi phần chọn, trả cùng kết quả | Hai lần xóa/bỏ lượng hoặc hai bản ngược nhau |
| Cùng mã ý định đặt, nội dung đổi từ P1 sang P2 | Báo xung đột nội dung; ý định mới phải được xác định rõ | Sửa đơn cũ hoặc tạo đơn thứ hai một cách ngầm định |
| Đặt chưa biết kết quả | Đối chiếu chính ý định đã gửi, hiển thị đang xác nhận | Kết luận thất bại rồi khuyến khích bấm mua lại bằng mã mới |
| Thiết bị khác đã tạo O-80 | Chuyển về kết quả O-80 nếu cùng ý định; phân biệt mua thêm thật sự | Thông báo điều chỉnh rồi tự tạo O-81 từ cùng lần đặt |
| Giá/quyền đổi khi bấm đặt | Theo quy tắc bảo lưu hoặc đề nghị bản mới có đồng ý cần thiết | Thu mức mới vì khách từng bấm ở bản cũ |

Khi kết quả đặt chưa rõ, thông báo về điều chỉnh giỏ không được làm mất đường xem trạng thái đang xử lý. Một nút “Thử lại” phải được đặc tả là kiểm tra/gửi lại cùng yêu cầu, hay một ý định mua mới. Nếu nhãn không phân biệt hai việc này, người mua có thể tạo hai đơn cho một nhu cầu dù phần giao diện trông như chỉ đang sửa giỏ.

## 9. Bảo toàn tiền, quyền và tồn khi thông báo vượt qua mốc chấp nhận

Trước chấp nhận, thông báo giúp khách điều chỉnh ý định. Sau chấp nhận, một thông báo thiếu hàng hoặc đổi điều kiện là bài toán xử lý cam kết của đơn; không được dùng cơ chế “cập nhật giỏ” để đơn phương viết lại giá, nhà bán, hàng hoặc khoản hoàn. Cùng một câu “B không còn hàng” ở hai mốc có hậu quả khác nhau.

| Mốc phát hiện | Nội dung phải giải thích | Phạm vi khách có thể quyết định |
|---|---|---|
| Giỏ chưa giữ | Lượng đề nghị hiện tại, chưa bảo đảm giữ | Sửa phần chọn, chờ theo tính năng thật, thay món hoặc dừng |
| Có chỗ giữ hợp lệ trước đơn | Nguồn và lượng đang dành cho đúng ý định, hạn và điều kiện | Thay giữ theo quy tắc, không tự nhân chỗ giữ |
| Yêu cầu đặt chưa rõ kết quả | Chưa xác định được kết quả của chính lần đặt | Kiểm tra kết quả hoặc gửi lại cùng ý định; không coi là đơn thất bại |
| Đơn đã chấp nhận, chưa thu | Cam kết hiện có và điều kiện chờ thu | Thay đổi/hủy theo chính sách đơn, không chỉ sửa giỏ |
| Đã thu, không thể thực hiện | Tiền thực nhận, phần không thực hiện và các phương án hợp lệ | Chọn thay đổi có căn cứ hoặc hoàn, trạng thái từng nghĩa vụ |
| Đã giao, nhận trả một phần | Dòng/đơn vị, phân bổ lịch sử và quyền liên quan | Hồ sơ trả/hoàn, không mở lại giá giỏ hiện tại |

Không được dùng “Thông báo đã xem” làm sự kiện dùng mã hoặc trừ điểm. Nếu sản phẩm có giữ quyền hữu hạn ở một bước trước chấp nhận, phải mô tả giữ bao nhiêu, đến khi nào và kết quả khi khách bỏ phương án. Một lượt ưu đãi đã gắn với đơn được chấp nhận không được giải phóng chỉ vì khách mở giỏ trên thiết bị khác.

Tương tự, tồn hiển thị là thông tin đề nghị, không phải giữ. Khi nhiều khách cùng chọn D cuối, kiểm tra tại mốc chấp nhận phải cho kết quả chỉ một cam kết hợp lệ theo chính sách nguồn. Thông báo cho người còn lại không được nói “Đơn của bạn đã giữ D” nếu thực tế chỉ vừa hiện P2.

Khoản tiền thực nhận muộn cần một trạng thái riêng với khả năng thực hiện hàng. Có thể đã nhận tiền nhưng đơn không tiếp tục, và hoàn đang chờ. Phải diễn đạt cả hai, không giấu tiền sau nhãn “đơn hết hạn”. Khi cùng kết quả đến lại, một nghĩa vụ vẫn chỉ được thực hiện một lần. Trạng thái “đang hoàn” không bằng “đã hoàn”, nhưng cũng không cho phép phát thêm khoản hoàn đầy đủ.

## 10. Hồ sơ thông báo, sơ đồ quyết định và đầu ra bàn giao

Mục tiêu lưu dấu không phải ghi thật nhiều dữ liệu mà là tái dựng được: khách đã thấy bản nào, chọn gì, bản nào được nhận và vì sao kết quả khác. Chỉ lưu câu thông báo cuối không đủ vì câu có thể thay theo ngôn ngữ hoặc cách trình bày. Cũng không cần thu thập thông tin cá nhân ngoài phạm vi giải thích quyết định giỏ.

| Nhóm dữ liệu | Cần lưu ở mức nghiệp vụ | Câu hỏi có thể trả lời |
|---|---|---|
| Chủ thể/phạm vi | Khách hoặc phiên được phép, giỏ, bản, tập dòng/lượng chọn | Ai được thao tác và có mua nhầm phần lưu lại không? |
| Bản trước/sau | Giá, lượng, tập xét/nhận giảm, phí, quà và cấu hình liên quan | Vì sao tổng hoặc quyền hoàn đổi? |
| Căn cứ điều chỉnh | Loại nguyên nhân, phạm vi nguồn, chính sách và thời điểm đánh giá | Là hết hiệu lực, thiếu hàng hay chưa kiểm tra xong? |
| Phương án cung cấp | Nội dung chính xác của từng phương án, điều kiện và mức cam kết | Khách có thật sự được cung cấp lựa chọn ấy không? |
| Hành động khách | Hành động, bản mục tiêu, phạm vi và kết quả được chấp nhận | Khách chỉ đóng thông báo hay đã chọn thay D? |
| Chấp thuận/đặt | Bản nội dung đã đồng ý, ý định và kết quả đơn | Gửi lại có làm phát sinh đơn hay chỗ giữ mới không? |
| Theo tiếp nghĩa vụ | Giữ/chuyển/giải phóng, thu, nhận trả, hoàn và liên kết dòng đơn | Thông báo hiện tại có phản ánh đúng tiền và hàng không? |

Không được ghi “khách đồng ý tất cả thay đổi” nếu chỉ có sự kiện đóng hộp thoại. Nếu quyết định bảo lưu dựa trên chính sách, phải lưu đó là bảo lưu theo chính sách chứ không giả thành một lần khách vừa đồng ý.

```mermaid
flowchart TD
    A["Khách mở hoặc tiếp tục giỏ"] --> B{"Đã có kết quả cho ý định đặt này?"}
    B -->|"Có"| C["Trả kết quả đơn, không tạo cam kết mới"]
    B -->|"Kết quả chưa rõ"| N["Đối chiếu chính ý định đang xử lý, chưa nhận đơn mới"]
    N --> B
    B -->|"Chưa có ý định đặt"| D["Đánh giá đúng bản và phần chọn"]
    D --> E{"Có đủ kết quả kiểm tra bắt buộc?"}
    E -->|"Chưa"| F["Báo chưa xác định, chưa cho nhận đơn mới"]
    E -->|"Có"| G["Tạo chênh lệch và các phương án thật sự hợp lệ"]
    G --> H{"Khách chọn phương án nào?"}
    H -->|"Quay lại"| I["Giữ ý định chưa mua, không tự đặt"]
    H -->|"Chọn mua hoặc thay đổi"| J["Tính bản mới, giải thích tiền và quyền"]
    J --> K{"Đã đồng ý đúng bản và đủ hàng, quyền tại mốc nhận?"}
    K -->|"Chưa"| G
    K -->|"Đủ"| L["Chấp nhận một ý định, giữ đúng lượng và lưu bản chốt"]
    L --> M["Theo dõi thu, giao và hoàn theo dòng đơn lịch sử"]
```

Sơ đồ chỉ thể hiện logic nghiệp vụ, không khẳng định có thể hoàn tất kiểm tra và giữ bằng một thao tác hiển thị. Nếu yêu cầu đặt đang chưa rõ kết quả, phải đối chiếu chính yêu cầu ấy trước khi đi nhánh đánh giá để đặt mới. Trạng thái chưa rõ không được suy thành chưa có đơn.

Đầu ra bàn giao nên có: ma trận loại thay đổi–mức can thiệp; hợp đồng của từng hành động; bảng chênh lệch tiền/quyền theo phương án; quy tắc phiên bản, gửi lại và mốc cam kết; ví dụ số; tiêu chí nghiệm thu. Nội dung chữ có thể được biên tập sau, nhưng không được làm mất điều kiện làm thay đổi ý nghĩa nghiệp vụ.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca dưới đây dùng dữ kiện mục 6, trừ khi ghi nhánh độc lập. Không cộng số lượng, tiền hoặc nghĩa vụ giữa các nhánh thay thế. Bằng chứng cần xem gồm tập chọn, bản hiển thị, bản được chấp thuận, kết quả đơn và sổ tiền/giữ liên quan; không chỉ ảnh hộp thoại.

| Mã | Tình huống | Kết quả cần quan sát |
|---|---|---|
| TB01 | Mở G-80 theo Q10 rồi nhận điều chỉnh 10:03 | Thấy A đổi giá, B chưa đủ hàng, phí đổi; phân biệt ý định cũ với bản còn mua được |
| TB02 | Chưa chọn phương án sau thông báo | Chưa có đơn, chưa trừ quyền hoặc thu tiền do chỉ nhìn thông báo |
| TB03 | Chọn chỉ mua phần còn sẵn | Phần chọn A:2/C:1; B vẫn được lưu không chọn theo chính sách ca; P1 885.000đ |
| TB04 | Xem chi tiết P1 | Trước giảm 840.000đ, mã 0đ, không G, phí 45.000đ; giải thích mất ngưỡng |
| TB05 | So chênh lệch P1 với Q10 | Giảm tổng 225.000đ được giải thích bằng +40.000 −400.000 +120.000 +15.000; không gọi là giảm thêm |
| TB06 | Chưa chọn D nhưng hệ thống có đề xuất | Không tự thêm D hoặc đánh dấu khách đã đồng ý thay B |
| TB07 | Khách chọn D hợp lệ | Q12 có A:2/D:1/C:1, giảm 64.000/36.000/20.000, G:1, phí 45.000, tổng 1.125.000đ |
| TB08 | So tổng Q12 với Q10 | Tăng 15.000đ dù D rẻ hơn B; không che việc đổi SKU hoặc phí |
| TB09 | Đóng thông báo, quay lại hoặc không làm gì | Không tự đặt; không coi sự im lặng hoặc đóng hộp thoại là đồng ý Q12 |
| TB10 | Thiết bị còn Q11/P1 nhận phản hồi sau Q12 | Không trộn tổng 885.000đ với D đang chọn; bản cũ không ghi đè bản hiện tại |
| TB11 | Hai lần cùng hành động bỏ chọn B, cùng mã yêu cầu | Chỉ một thay đổi phần chọn; trả cùng kết quả, không xóa thêm dòng khác |
| TB12 | Q12 đổi cấu hình/nhà bán nhưng tổng không đổi | Cần xử lý chấp thuận theo nội dung đã đổi, không bỏ qua vì tổng bằng nhau |
| TB13 | D cuối bị giao dịch khác giữ trước chấp nhận | Không nhận đơn đủ D, không tự chuyển P1; báo cần chọn lại, xử lý giữ tạm đúng kết quả |
| TB14 | Kiểm tra mã chưa trả kết quả | Hiển thị chưa xác định; không nói M120 chắc chắn mất quyền rồi thu bản đó |
| TB15 | Khách đồng ý Q12 nhưng trước lúc nhận đã có thay đổi vật chất không được bảo lưu | Không thu/chấp nhận bản khác ngầm định; trả kết quả bản mới hoặc lý do chưa thể tiếp tục |
| TB16 | Chấp nhận I-80 lúc 10:06, nguồn/quyền đủ | Một O-80, giữ A:2/D:1/C:1/G:1 một lần và lưu đúng Q12 |
| TB17 | Mất phản hồi nhận đơn, gửi lại cùng I-80/nội dung | Trả O-80 hoặc trạng thái của chính ý định; không tạo đơn và giữ lần hai |
| TB18 | Dùng I-80 nhưng đổi nội dung sang P1 | Báo xung đột nội dung; không sửa đơn Q12 hoặc tạo đơn mới không rõ ràng |
| TB19 | Thu đủ 10:08 rồi tác vụ hết chờ thu 10:16 chạy | Không giải phóng hàng phục vụ chỉ vì đồng hồ chờ thu cũ; không gửi thông báo giả mất D |
| TB20 | Nhánh thu muộn sau giữ hết hợp lệ, D không còn | Ghi thực nhận 1.125.000đ và một nghĩa vụ hoàn tương ứng; không hồi sinh D hoặc báo chưa nhận tiền |
| TB21 | O-80 ca chính thu/giao đủ, D được nhận trả theo chính sách mục 6.4 | Duyệt hoàn 324.000đ, giữ giá A/C và phí, miễn thu hồi G có căn cứ; không lấy giá Q10 |
| TB22 | R-D80 được gửi lại khi 324.000đ đang chờ | Trả cùng hồ sơ/trạng thái; không cấp một hạn mức hoàn mới cho cùng D |
| TB23 | Hai thông báo cùng khoản hoàn D thành công | Tổng hoàn 324.000đ, tiền ròng 801.000đ một lần; nhận D chưa đồng nghĩa tăng ngay khả dụng |
| TB24 | Khách mở giỏ sau khi O-80 đã có cam kết | Thông tin giỏ mới không viết lại Q12, lịch sử lựa chọn, phân bổ hay nghĩa vụ của O-80 |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả nhìn thấy được | Hướng sửa yêu cầu |
|---|---|---|
| Chỉ nói “giỏ đã cập nhật” | Khách không biết mất món, mất mã hay tăng phí | Đặc tả chênh lệch có phạm vi và hệ quả tiền/quyền |
| Gọi mọi nguồn kiểm tra lỗi là hết quyền | Khách bị mất ưu đãi khi chưa có kết quả | Tách chưa xác định, không đủ điều kiện và lỗi phiên bản |
| Tổng giảm thì tự bỏ món | Khách trả ít hơn nhưng nhận thiếu ngoài ý muốn | Cho chọn rõ phần mua, giữ dấu vết ý định cũ |
| Nút “Tiếp tục” vừa bỏ món vừa đặt | Một hành động mang hậu quả bất ngờ | Tách chọn phương án với yêu cầu chấp nhận bản giao dịch |
| Đóng hộp thoại được coi là đồng ý | Không có bằng chứng đồng ý SKU hoặc số tiền mới | Gắn chấp thuận với hành động đúng nghĩa và bản cụ thể |
| Thay hàng cùng giá mà không hỏi | Sai cấu hình, nhà bán hoặc quyền trả | So nội dung giao dịch, không chỉ tổng |
| Thông báo từng thay đổi ở các bản khác nhau | Giá/mã/phí không thể cộng ra tổng | Tạo một bản điều chỉnh nhất quán trước khi giải thích |
| Dùng hàng không chọn để giữ ngưỡng | P1 được cấp mã/quà không có căn cứ | Tính trên đúng phần chọn, giải thích tập xét quyền |
| Hứa giữ hàng sau khi chỉ hiện phương án | Hai khách cùng hiểu có D cuối | Phân biệt lượng đề nghị với chỗ giữ và kiểm tra nhận đơn |
| Xóa B vĩnh viễn khi khách chỉ bỏ chọn | Mất ý định mua sau trên các thiết bị | Đặc tả khác nhau giữa bỏ chọn, xóa và lưu mua sau |
| Phản hồi cũ làm bật lại thông báo cũ | Tổng và lựa chọn không cùng phiên bản | Áp kết quả theo đúng bản, giữ khả năng xem lịch sử riêng |
| Đặt chưa rõ kết quả thì sinh ý định mới | Một nhu cầu có nhiều đơn và nhiều lần giữ | Đối chiếu/gửi lại cùng ý định trước khi cho mua mới |
| Báo hết hạn là chưa thu dù có tiền muộn | Khách không thấy tiền đang ở đâu | Tách thực thu, khả năng thực hiện và nghĩa vụ hoàn |
| Lấy bản giỏ mới để hoàn món đã mua | Hoàn sai giá hoặc nhân hoàn khi gửi lại | Dùng bản chốt dòng đơn, trừ phần đã/đang thực hiện |

## Bài thực hành

### Bài 1. Giảm tổng nhưng thay đổi quyền lợi

Đây là ca độc lập. Khách đang xem X × 2, giá 250.000đ/chiếc, và Y × 1 giá 300.000đ. Mã M80 giảm 80.000đ khi phần chọn trước mã từ 750.000đ; giảm trên cả X/Y theo tỷ trọng. Phí giao 20.000đ. Quà G giá 0đ cần tiền hàng sau mã từ 700.000đ. Chưa giữ hàng.

Khi kiểm tra lại, chỉ đề nghị được một X; Y vẫn đủ. Không có bảo lưu giá hoặc ngưỡng cũ. Phương án cho phép mua một X và Y, giữ một X chưa mua ở phần không chọn; phí vẫn 20.000đ. Khách chưa chọn phương án nào.

1. Tính tổng cũ, quyền G, tiền mới và quyền M80/G của phương án được đề nghị.
2. Giải thích chênh lệch tổng bằng các thành phần, không gọi toàn bộ là khoản giảm giá mới.
3. Viết thông báo ngắn có một lựa chọn tiếp tục thật sự và một lựa chọn không tiếp tục.
4. Đóng thông báo có được phép tự tạo đơn theo phương án mới không? Nêu dữ kiện phải có trước chấp nhận.

<details>
<summary>Đối chiếu bài 1</summary>

1. Cũ trước mã 800.000đ, giảm 80.000đ, hàng ròng 720.000đ nên đủ G; tổng 740.000đ. Phương án mới trước mã 250.000 + 300.000 = 550.000đ, mất M80, hàng ròng 550.000đ nên không G; tổng 570.000đ.
2. Tổng giảm 170.000đ: bỏ một X giảm 250.000đ trước mã, mất giảm M80 tăng 80.000đ, phí không đổi. Không có tiền G bị khấu trừ vì G giá 0đ.
3. Một cách viết: “Hiện chỉ đủ 1 trong 2 X. Nếu mua X × 1 và Y × 1, tổng là 570.000đ; mã M80 và quà G không còn đủ điều kiện. Bạn có thể xem phần này để đặt hoặc quay lại giỏ; X còn lại chưa được mua.” Lựa chọn xem/đồng ý bản mới phải tách khỏi việc đơn đã được nhận.
4. Không. Đóng thông báo chỉ trở về trạng thái chưa chấp thuận. Cần bản đúng tập X:1/Y:1, căn cứ quyền/phí, sự đồng ý cần thiết và kết quả đủ hàng/quyền tại mốc nhận; X không chọn không được dùng xét ngưỡng.

</details>

### Bài 2. Cùng tổng tiền nhưng tiền hoàn từng món thay đổi

Ca này độc lập. Bản Q1 có một P và một Q, trước mã lần lượt 600.000đ/400.000đ. Mã giảm 100.000đ trên cả hai theo tỷ trọng, phí 30.000đ. Trước chấp nhận, giá đổi thành P 500.000đ và Q 500.000đ ở Q2, tổng trước mã và phí không đổi. Không bảo lưu Q1. Không có quà hoặc điểm. Sau chấp nhận Q2, thu và giao đủ. Chính sách trả bảo lưu giá món giữ, phí không hoàn.

1. Tính tổng phải trả và tiền hàng ròng P/Q ở cả hai bản.
2. Vì sao không thể chỉ thông báo “Tổng không đổi” rồi coi dấu đồng ý cũ vẫn đủ cho nội dung mới?
3. Khi khách trả Q theo Q2, tính quyền hoàn và tiền ròng sau hoàn. Hồ sơ đã được duyệt, khoản hoàn đang chờ rồi cùng kết quả thành công đến hai lần; mô tả kết quả.
4. Nêu ba dữ kiện phải liên kết để nhân viên không lấy số của Q1 trả cho giao dịch Q2.

<details>
<summary>Đối chiếu bài 2</summary>

1. Q1 giảm P 60.000đ/Q 40.000đ, ròng P 540.000đ/Q 360.000đ; tổng 930.000đ. Q2 giảm mỗi món 50.000đ, ròng mỗi món 450.000đ; tổng vẫn 930.000đ.
2. Nội dung tiền theo dòng đã đổi, quyền hoàn Q tăng từ 360.000đ lên 450.000đ và P giảm tương ứng. Cần giải thích giá/phân bổ hiện tại và chấp thuận đúng Q2 theo chính sách của ca, không dùng tổng làm định danh toàn bộ nội dung.
3. Hoàn Q 450.000đ. Khi đang chờ, khoản ấy chiếm quyền hoàn Q; gửi lại không được cấp thêm. Sau hai thông báo cùng giao dịch thành công, tổng hoàn vẫn 450.000đ, ròng 480.000đ = P 450.000đ + phí 30.000đ. Việc nhận Q trả về và kết quả kiểm tra tồn là quyết định riêng.
4. Liên kết (a) bản nội dung/đồng ý Q2 với ý định và đơn được chấp nhận, (b) dòng/đơn vị Q với phân bổ 450.000đ lịch sử, (c) hồ sơ trả với nghĩa vụ hoàn và các khoản đã/đang thực hiện. Chỉ ảnh tổng 930.000đ không đủ.

</details>

### Bài 3. Hai tab, món thay cuối và một khoản thu muộn

Ca tổng hợp độc lập. Giỏ H có A × 2 giá 180.000đ/chiếc và B × 1 giá 240.000đ. Mã M60 giảm 60.000đ khi phần chọn trước mã từ 600.000đ, nhận giảm theo tỷ trọng trên hàng mua. Phí 20.000đ. Khi B hết đề nghị được, tab T1 chọn chỉ mua A; tab T2 chủ động chọn C × 1 giá 300.000đ thay B. Hệ thống dùng một bản giỏ chung; bản chọn C được chấp nhận thay đổi sau cùng là v22 và báo giá Q22. Chưa có bảo lưu hoặc giữ khi chỉ xem báo giá. Không có quà hay điểm.

Với Q22, phần giảm được làm tròn bằng cách lấy phần nguyên rồi cấp đồng dư cho phần có số lẻ lớn nhất; nếu hòa dùng thứ tự đơn vị A-1, A-2, C-1. Khách đồng ý Q22, ý định I-H; lúc 14:00 đơn O-H được chấp nhận nếu đủ A:2/C:1. Hạn chờ thu/giữ là 14:10. Xét hai nhánh độc lập: nhánh S thu đủ trong hạn và giao đủ, sau đó trả một A; nhánh L không thu trong hạn, giữ được giải phóng hợp lệ, C thuộc đơn khác rồi 14:12 mới thực nhận đủ tiền. Nhánh L không tiếp tục đơn khi thiếu C. Phí không hoàn trong nhánh trả một A, giá món giữ được bảo lưu.

1. Tính tổng bản cũ với B, phương án của T1 và Q22; giải thích vì sao T1 không được tự đặt bằng báo giá cũ sau khi v22 là bản hiện tại.
2. Tính tiền ròng theo từng đơn vị A-1/A-2/C-1 của Q22, bảo toàn tổng đến đồng.
3. Ở nhánh S, nếu trả A-1, tính quyền hoàn và tiền ròng. Cùng ý định I-H được gửi lại và kết quả hoàn tới lặp phải được giải thích thế nào?
4. Ở nhánh L, nêu nội dung thông báo phải có về hàng, tiền và lựa chọn. Có được tự lấy lại C từ đơn khác hoặc quay về phương án chỉ A để giữ tiền không?
5. Đề xuất bốn ca nghiệm thu phân biệt đúng: chọn phương án, đồng ý bản, nhận đơn và kết quả tiền.

<details>
<summary>Đối chiếu bài 3</summary>

1. Cũ có hàng 600.000đ, giảm 60.000đ, tổng 560.000đ. Chỉ A có hàng 360.000đ, mất mã, tổng 380.000đ. Q22 có hàng 660.000đ, giảm 60.000đ, tổng 620.000đ. T1 nhìn bản khác cả SKU lẫn tiền; thao tác từ bản cũ cần được phân xử, không được tạo đơn 380.000đ nhưng kèm C hoặc viết đè lựa chọn C mà không báo.
2. Theo đơn vị, phần giảm lý tưởng A-1 và A-2 đều 60.000 × 180.000 / 660.000 = 16.363,636…đ; C là 27.272,727…đ. Phần nguyên tổng 59.998đ, còn 2đ; cấp C trước rồi A-1 theo số lẻ/thứ tự hòa. Giảm A-1 16.364đ, A-2 16.363đ, C 27.273đ. Ròng A-1 163.636đ, A-2 163.637đ, C 272.727đ, tổng 600.000đ; cộng phí 20.000đ là 620.000đ.
3. Hoàn A-1 163.636đ, ròng 456.364đ = A-2 163.637 + C 272.727 + phí 20.000. I-H cùng nội dung trả O-H và bản Q22, không thêm giữ/thu. Hồ sơ hoàn đang chờ vẫn chiếm phần quyền đó; cùng thông báo thành công tới lại không tăng tổng hoàn hoặc đổi A-1 thành A-2 để lấy đồng dư.
4. Phải nói đơn không thể tiếp tục theo bản đã chấp nhận vì chỗ giữ đã hết hợp lệ và C không còn; cửa hàng đã nhận 620.000đ, có một nghĩa vụ hoàn 620.000đ với trạng thái rõ. Khách có thể xem tiến trình hoàn và tạo ý định mới sau khi chọn lại nếu muốn; không được tự tước C của đơn khác hoặc tự chuyển thành đơn chỉ A rồi giữ lại tiền. Nhánh này không cộng thêm vào hoàn A-1 của S.
5. Ví dụ: (a) chỉ bấm xem C không tạo đơn hoặc giữ C; (b) T1 gửi bản cũ sau v22 không bị diễn giải thành đã đồng ý Q22; (c) đủ A/C và Q22 được chấp thuận thì I-H nhận đúng một O-H, gửi lại không tạo đơn hai; (d) nhánh L nhận cùng khoản thu hai lần chỉ ghi một thực thu/một nghĩa vụ hoàn 620.000đ, nhánh S hoàn lặp chỉ 163.636đ cho A-1. Các ca cần xác định rõ nhánh và bản, không gộp S/L thành một lịch sử.

</details>

### Bài 4. Thiết kế thông báo thay hàng, hai khoản hoàn và bản cũ

Ca tổng hợp độc lập. Khách xem giỏ Z-28 bản v4/Q4: A × 2 giá 240.000đ/chiếc và B × 1 giá 320.000đ. M80 giảm 80.000đ khi phần chọn trước mã từ 750.000đ; nhận giảm trên tất cả hàng mua theo tỷ trọng từng đơn vị. Phí 20.000đ. Quà G giá 0đ chỉ được đề nghị nếu tiền hàng sau mã từ 750.000đ. Chưa có giữ hoặc bảo lưu.

Ở lần kiểm tra mới, A giảm còn 220.000đ/chiếc, B không còn đề nghị được, phí thành 30.000đ. Cửa hàng cho khách chọn mua chỉ A hoặc tự chọn C × 1 giá 400.000đ thay B; không có đặt trước B. Khách chủ động chọn C, tạo v6/Q6; B lưu không chọn. Các quyền được xét lại trên A:2/C:1. Phân bổ M80 lấy phần nguyên, cấp đồng dư theo phần lẻ lớn nhất; hòa thì thứ tự A-1, A-2, C-1. Phương án Q6 đề nghị đủ G, chưa giữ khi chỉ xem.

Khách đồng ý Q6 và gửi I-28; cửa hàng đủ hàng/quyền nên nhận một O-28 lúc 09:00, giữ chờ thu đến 09:12. Ca chính thu đủ 09:03 và giao đủ. Chính sách trả bảo lưu giá các món giữ, không hoàn phí đã thực hiện, miễn thu hồi G. R-A cho A-1 được duyệt, lệnh hoàn còn chờ; sau đó C-1 được nhận trả hợp lệ qua R-C khác. Xét thêm một nhánh độc lập thay ca chính: hết giữ hợp lệ trước thu, C thuộc khách khác, không tiếp tục đơn; 09:15 mới thực nhận đủ tiền.

1. Tính tổng Q4, quyền quà ban đầu, phương án chỉ A và Q6; giải thích chênh lệch Q6 so với Q4 bằng các thành phần.
2. Tính phần M80 và tiền ròng A-1/A-2/C-1 ở Q6, chỉ rõ đơn vị nhận đồng dư và kiểm tra tổng. Viết thông báo ngắn kèm hai hành động thật sự trước lúc khách chọn C.
3. Thiết kế đầu ra khi tab cũ gửi Q4 hoặc khách chỉ đóng thông báo. Nêu bản và hành động phải có để I-28 được chấp nhận; gửi lại I-28 có được làm mới hạn giữ không?
4. Tính quyền hoàn A-1 và C-1, tổng đang chờ nếu cả hai chưa rõ kết quả, cùng tiền ròng cuối khi cả hai thành công. Phân biệt hồ sơ mới nhắm cùng A-1 với hồ sơ R-C nhắm đơn vị khác; hai thông báo mỗi khoản không được tăng tổng nào?
5. Viết kết quả cho nhánh thu muộn về hàng, thực thu, nghĩa vụ hoàn và lựa chọn khách; đề xuất một Given–When–Then để không tự đổi sang phương án chỉ A hoặc giành lại C.

<details>
<summary>Đối chiếu bài 4</summary>

1. Q4 trước mã 800.000đ, giảm 80.000đ, ròng 720.000đ nên chưa đạt ngưỡng G 750.000đ; tổng 740.000đ. Chỉ A ở giá mới: 440.000đ, không M80/G, cộng phí 30.000đ thành 470.000đ. Q6 có A 440.000đ và C 400.000đ, tổng trước mã 840.000đ, giảm 80.000đ, ròng 760.000đ đủ G; phải trả 790.000đ. Chênh lệch Q6−Q4 là +50.000đ: A giảm 40.000đ, C thay B tăng 80.000đ trước mã, khoản mã không đổi, phí tăng 10.000đ. G giá 0đ không cộng tiền.
2. Mỗi A có phần giảm lý tưởng 80.000 × 220.000 / 840.000 = 20.952,380952đ; C là 38.095,238095đ. Phần nguyên tổng 79.999đ, một đồng dư thuộc A-1 vì hai A có phần lẻ lớn nhất và thứ tự hòa ưu tiên A-1. Giảm A-1/A-2/C-1 = 20.953/20.952/38.095đ; ròng 199.047/199.048/361.905đ; cộng 760.000đ, thêm phí 30.000đ đúng 790.000đ. Thông báo có thể là: “B hiện không đủ hàng; A giảm còn 220.000đ/chiếc và phí giao là 30.000đ. Chỉ mua hai A thì tổng 470.000đ, không có M80/G; nếu bạn chọn C thay B, bản đề nghị là 790.000đ và đủ M80/G, chưa giữ hàng.” Hai đường tiếp tục là “Xem phần chỉ A” hoặc “Xem C để chọn thay”; phải có thêm đường quay lại, không ép chọn C. Xem C chưa được diễn giải thành đã đặt C.
3. Q4 không được dùng thu 740.000đ cho tập A/C/G của Q6. Tab cũ phải nhận thay đổi/xung đột đúng bản, không ghi đè v6; đóng thông báo không tạo chấp thuận. I-28 cần liên kết sự đồng ý Q6 với A:2/C:1/G:1, các điều kiện và kết quả đủ nguồn tại 09:00. Cùng I-28/cùng nội dung chỉ trả O-28 hoặc trạng thái tương ứng, không thêm giữ/thu và không gia hạn từ lần gửi lại. Sau thu đủ 09:03, hạn chờ thu cũ không giải phóng lượng đang phục vụ.
4. R-A hoàn 199.047đ cho A-1; R-C hoàn 361.905đ cho C-1. Hai khoản cùng chờ chiếm tổng 560.952đ quyền hoàn; đã hoàn vẫn 0đ đến khi có xác nhận. Hồ sơ khác nhắm lại A-1 không được cấp quyền đã chiếm bởi R-A, nhưng C-1 chưa bị trả nên R-C có quyền riêng. Khi cả hai thành công, hoàn lũy kế 560.952đ, đang chờ 0đ, ròng 790.000 − 560.952 = 229.048đ = A-2 199.048 + phí 30.000. Mỗi xác nhận đến hai lần không nhân số hoàn hoặc lượng hàng nhận; không lấy 199.048đ của A-2 thay cho A-1.
5. Nhánh này không cộng vào hai hồ sơ trả của ca chính. C không còn thuộc nguồn có thể dùng cho O-28; khoản thực thu 790.000đ có một nghĩa vụ hoàn toàn bộ 790.000đ, trạng thái đang chờ/hoàn thành phải nói đúng. Khách được xem kết quả và tiến trình hoàn, quay lại chọn phương án mới nếu muốn; không giữ lại 470.000đ vì tự suy khách đồng ý chỉ A. GWT: Given O-28 hết giữ hợp lệ, C đã thuộc khách khác và không tiếp tục đơn, When cùng khoản thu 790.000đ đến hai lần lúc 09:15, Then ghi một thực thu và một nghĩa vụ hoàn 790.000đ, không phục hồi C hoặc chấp nhận đơn chỉ A dưới I-28.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đóng thông báo, chọn phương án và chấp thuận giao dịch phải có ý nghĩa khác nhau, dù giao diện có thể chỉ dùng ít bước?
2. Một tổng tiền không đổi có đủ để tiếp tục dùng dấu đồng ý của bản cũ không? Nêu một thay đổi quan trọng ngoài tổng.
3. Khác nhau thế nào giữa “mã không còn đủ điều kiện” và “chưa kiểm tra được mã” trong nội dung thông báo và quyền tiếp tục?
4. Khi D cuối hết sau lúc khách xem phương án thay thế, hệ thống có được tự quay về mua phần còn sẵn vì rẻ hơn không? Vì sao?
5. Một ý định đặt chưa rõ kết quả cần nút “Thử lại” mang nghĩa gì để không nhân đơn? Điều gì xảy ra nếu cùng mã nhưng đổi nội dung?
6. Vì sao trạng thái “đang hoàn” phải hiển thị khác “đã hoàn”, đồng thời vẫn chiếm quyền hoàn; thông báo giỏ hiện tại có được đổi giá trị hoàn D của O-80 không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Đóng chỉ cho biết hành vi xem hoặc rời thông báo; chọn mới xác định phương án cần tính; chấp thuận gắn với nội dung và điều kiện cụ thể. Gộp chúng làm khách bị mua hoặc thay SKU ngoài ý định; nhận đơn còn cần kết quả nguồn/quyền riêng.
2. Không thể chỉ dựa vào tổng. SKU, nhà bán, lượng, điều kiện giao hoặc phân bổ tiền từng đơn vị có thể khác; A 540.000/B 360.000 và A 500.000/B 400.000 có cùng tổng nhưng quyền hoàn B khác. Cần áp chính sách chấp thuận trên nội dung thực sự đổi.
3. Mất điều kiện là kết quả đã xác định có căn cứ, có thể giải thích nền xét và đưa phương án tính lại. Chưa kiểm tra được là chưa đủ kết luận, phải báo trạng thái chưa xác định và chặn cam kết mới nếu kiểm tra đó bắt buộc; không thu bản mất ưu đãi như thể đã biết chắc.
4. Không. Khách chọn hàng và quyền của phương án thay D chứ không cấp quyền tự mua A/C. Cần báo D thiếu, phân biệt chưa có đơn với cam kết đã nhận và cho chọn lại; tổng thấp hơn không bù cho thiếu hàng ngoài ý muốn.
5. Phải đối chiếu hoặc gửi lại chính ý định/cùng nội dung để lấy kết quả cũ hay trạng thái hiện tại. Nếu đổi từ P2 sang P1 dưới cùng I-80, trả xung đột nội dung; chỉ một ý định mới có căn cứ và chấp thuận phù hợp mới là một lần mua mới, không suy từ nút bấm lặp.
6. Đang hoàn chưa chứng minh tiền đã về khách nhưng nghĩa vụ ấy đã chiếm phần quyền, nên không cấp lại cho hồ sơ lặp. Khi xác nhận hoàn thành mới chuyển sổ một lần. O-80 dùng D-1 ròng 324.000đ của Q12; báo giá hoặc thông báo giỏ sau đó không được viết lại lịch sử ấy.

</details>

## Checklist nghiệm thu

- [ ] Chênh lệch gắn đúng bản giỏ, phần chọn, cấu hình và cách nhận; tách ý định cũ khỏi phương án hiện tại.
- [ ] Phân loại rõ thay đổi thông tin, cần xem lại, cần chọn và chưa thể tiếp tục; không suy từ riêng dấu tăng/giảm tổng.
- [ ] Mỗi thông báo nêu nguyên nhân có căn cứ, phạm vi, hệ quả hàng/tiền/quyền và mức chắc chắn đúng thực tế.
- [ ] Tên và hợp đồng hành động phân biệt xem, bỏ chọn, xóa, thay hàng, quay lại và đặt theo bản; đóng hoặc im lặng không tạo cam kết.
- [ ] Chỉ cung cấp phương án thật sự hỗ trợ; món thay thế không được chọn sẵn hoặc trở thành cam kết giữ khi chỉ hiển thị.
- [ ] Thông báo quan trọng và hành động giải quyết nhận biết được bằng công nghệ hỗ trợ/bàn phím; không chỉ đổi màu hoặc giấu thay đổi tiền dưới chi tiết.
- [ ] P1/P2 dùng đúng tập tính; đối chiếu P1 885.000đ và P2 1.125.000đ cùng quyền M120/G, không ghép kết quả các phương án.
- [ ] Cùng tổng nhưng khác SKU, lượng, nguồn quyền hoặc phân bổ được rà soát nội dung/chấp thuận, không tự dùng dấu đồng ý bản cũ.
- [ ] Phản hồi cũ và hai thiết bị không ghi đè bản đã thay; mỗi thao tác giữ định danh dòng và ý nghĩa lượng rõ ràng.
- [ ] Hàng cuối và kết quả đặt chưa rõ được phân xử; gửi lại cùng ý định không thêm đơn/giữ/thu, đổi nội dung cùng mã bị báo xung đột.
- [ ] Thu đủ trong hạn không bị đồng hồ cũ giải phóng; nhánh thu muộn không tiếp tục ghi đúng thực thu và một nghĩa vụ hoàn toàn bộ, không tự mua phương án khác.
- [ ] R-D80 chỉ hoàn 324.000đ một lần, ròng 801.000đ; đang chờ chiếm quyền, nhận D chưa tự tăng hứa bán và thông báo mới không sửa bản Q12.

## Ghi nhớ

Một thông báo chỉ hoàn thành nhiệm vụ khi khách hiểu được sự khác biệt và có lựa chọn thật sự, còn hệ thống thực hiện đúng lựa chọn đó trên đúng bản. Khi đi tiếp từ giỏ đến đơn, điều phải bảo toàn không phải một câu chữ đã hiển thị mà là tập hàng, tiền theo từng đơn vị, quyền lợi và kết quả duy nhất của ý định đã được chấp nhận.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cấu trúc cảnh báo, khả năng tiếp cận và bước ngăn sai sót; không được suy rằng chính sách giữ hàng, thay SKU hoặc hoàn trong ca mẫu là mặc định của nền tảng hay quy định pháp lý.

1. [Shopify Storefront API — CartWarning](https://shopify.dev/docs/api/storefront/latest/objects/CartWarning). Tra cứu cảnh báo có loại, thông điệp và đối tượng bị tác động; phân biệt cảnh báo không chặn với kết quả lỗi, không coi thay đổi giỏ hoàn tất là đơn đã được nhận.
2. [W3C WAI — Understanding SC 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html). Tra cứu cách để công nghệ hỗ trợ nhận biết thông báo trạng thái cập nhật mà không cần chuyển tiêu điểm; hữu ích khi kết quả giỏ thay đổi tại chỗ.
3. [W3C WAI — Understanding SC 3.3.4: Error Prevention](https://www.w3.org/WAI/WCAG22/Understanding/error-prevention-legal-financial-data.html). Tra cứu các cơ chế xem, xác nhận, sửa hoặc đảo quyết định quan trọng, để thiết kế điểm chấp thuận giao dịch mà không đồng nhất nó với đóng thông báo.
