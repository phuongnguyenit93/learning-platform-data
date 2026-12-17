# Xử lý quà hết hàng, quà thay thế và quyền chọn quà của khách

> **Trọng tâm bài học:** Tách quyền nhận quà, lựa chọn được khách chấp thuận và khả năng thực hiện để xử lý thiếu quà đúng từng mốc của đơn. **Nguyên tắc cốt lõi:** Hết quà không tự xóa cam kết đã xác nhận, không cho phép tự thay món, nhân thêm suất hay khấu trừ giá tham khảo vào tiền hoàn.

## Mục tiêu học tập

- Phân biệt quyền nhận quà, lựa chọn đang hiệu lực, giữ tồn và nghĩa vụ giao còn mở trên cùng một đơn.
- Thiết kế quy tắc hết quà trước và sau xác nhận, bao gồm phương án thay, chờ hoặc chủ động bỏ quà.
- Kiểm chứng món cuối và yêu cầu gửi lại để không vượt tồn, không mất quyền và không tạo hai lựa chọn hiệu lực.
- Tính số tiền phải trả và được hoàn khi trả một phần, phân biệt quà 0 đồng với thành phần có tiền trong combo.
- Viết dữ liệu và tiêu chí nghiệm thu cho sự đồng ý thay quà, giao tách kiện, thông báo lặp và thanh toán đến muộn.

Một giỏ hàng hiển thị “được tặng quà” chưa có nghĩa món quà đã được giữ cho khách. Từ lúc xem giỏ đến lúc xác nhận đơn, sản phẩm quà có thể hết ở kho phục vụ, khách có thể sửa giỏ làm mất điều kiện nhận quà, hoặc nhiều người cùng chọn món quà cuối cùng. Nếu hệ thống chỉ coi quà là một dòng giá 0, nhân viên dễ tự đổi sang món khác, đơn có thể giao thiếu mà không ghi nhận nghĩa vụ còn lại, còn khách không biết mình đã đồng ý điều gì.

Bài này thuộc chương **Combo và quà tặng** của nghiệp vụ thương mại điện tử. Trọng tâm là xác định và bảo toàn quyền lợi của khách khi quà không còn đáp ứng được, từ giỏ hàng, giữ tồn, đặt hàng đến giao quà và xử lý phần đơn bị trả lại. Các quy tắc dưới đây là thiết kế nghiệp vụ minh họa, không phải chính sách mặc định của mọi nhà bán hoặc kết luận pháp lý về khuyến mãi.

## 1. Ba đối tượng phải tách riêng: quyền nhận quà, lựa chọn và hàng để giao

Cần phân biệt ba câu hỏi:

1. **Khách có quyền nhận quà không?** Được quyết định bởi điều kiện chương trình và dữ liệu mua hàng đủ điều kiện.
2. **Khách được nhận món nào?** Được quyết định bởi tập lựa chọn và sự đồng ý có hiệu lực của khách.
3. **Có món đó để giao không?** Được quyết định bởi tồn khả dụng tại nơi có thể thực hiện đơn và việc giữ tồn thành công.

Ba câu trả lời không thay thế cho nhau. Còn tồn không làm một khách không đủ điều kiện trở thành đủ điều kiện. Khách đã chọn một món không chứng minh tồn đã được giữ. Ngược lại, đã giữ một món không cho phép đổi nó sang món khác chỉ vì nhà bán thấy thuận tiện.

| Đối tượng | Nội dung cần quản lý | Ví dụ |
|---|---|---|
| Quyền nhận quà | Nguồn phát sinh, điều kiện, số suất, mốc xác lập, phiên bản chính sách | Đơn đủ điều kiện nhận 1 suất quà trong chương trình GIFT-DEC |
| Lựa chọn quà | Mã quà, phiên bản lựa chọn, phạm vi đồng ý thay thế | Khách chọn túi T; không chấp nhận tự đổi sang bình N |
| Dòng quà | Mặt hàng thực tế, số lượng, giá khách trả, liên kết quyền nhận quà | Dòng G1, SKU T, số lượng 1, giá trả 0 đồng |
| Giữ tồn quà | Kho thực hiện, số lượng, thời điểm hết hạn, trạng thái giữ | Giữ 1 túi T tại kho K1 đến mốc xác nhận |
| Nghĩa vụ thực hiện | Đang chờ chọn, đã giữ, chờ giao bù, đã giao hoặc đã giải quyết | Khách đã nhận hàng mua nhưng chưa nhận quà |

Trong bài này, **quà tặng giá 0 đồng** là món không thu thêm tiền từ khách khi thỏa điều kiện. Không đánh đồng nó với một thành phần có giá trị thanh toán đã phân bổ trong combo. Nếu một bộ bán với giá chung được phân bổ thành các phần có tiền, phải dùng quy tắc định giá và hoàn tiền của bộ đó; không áp dụng máy móc công thức hoàn của quà 0 đồng.

### Một quyền có thể đổi cách thực hiện nhưng không được bị nhân đôi

Đơn có một suất quà có thể lần lượt được thực hiện bằng túi T rồi đổi sang bình N, nhưng vẫn là **cùng một quyền**. Không tạo thêm một suất quà mới mỗi lần đổi lựa chọn. Tương tự, việc quà được đóng thành kiện riêng không tạo ra đơn mua mới có quyền hưởng quà thêm lần nữa.

Dấu vết nên cho phép trả lời: quyền nào phát sinh từ giỏ hoặc đơn nào, ai đã chọn món gì, có giữ tồn nào, lần đổi nào giải phóng món cũ, và cuối cùng quyền đó được giải quyết ra sao.

## 2. Chốt chính sách trước khi mô tả màn hình chọn quà

Câu “hết quà thì thay bằng quà tương đương” chưa đủ để vận hành. Người phân tích cần làm rõ ít nhất các quyết định sau bằng ngôn ngữ có thể kiểm chứng.

| Điểm quyết định | Câu hỏi cần chốt | Hệ quả nếu bỏ trống |
|---|---|---|
| Điều kiện phát sinh | Xét trước hay sau giảm giá? Tính những dòng nào? | Giỏ đủ ngưỡng ở màn hình này nhưng không đủ ở màn hình khác |
| Số suất | Một suất mỗi đơn, mỗi tài khoản hay mỗi đơn vị hàng? Có trần không? | Thêm số lượng hàng tạo thêm quà ngoài dự kiến |
| Mốc cam kết | Chỉ giới thiệu, đang giữ tạm, hay đã xác nhận quyền trong đơn? | Nhà bán coi là “còn thì tặng”, khách coi là đã được hứa |
| Đối tượng quyền chọn | Khách chọn chính xác SKU, chọn nhóm hay ủy quyền một tập thay thế? | Mọi thay đổi đều bị gộp thành “đã đồng ý” |
| Tình huống hết hàng | Trước đặt hàng, sau giữ tồn, hay sau xác nhận đơn? | Hết hàng ở mọi thời điểm đều bị xử lý như nhau |
| Phương án thay thế | Có tập quà được phép thay, đơn vị, số lượng và điều kiện tương thích không? | Tự suy “giá niêm yết ngang nhau” là đủ |
| Thời hạn | Khách phải chọn đến khi nào? Quyền đã xác nhận tồn tại đến khi nào? | Bộ đếm ngắn ở giỏ âm thầm xóa quyền trên đơn |
| Không phản hồi | Chờ, giao riêng, khách bỏ quà, hay hủy theo yêu cầu? | Im lặng bị coi là đồng ý đổi quà |
| Tách giao | Có giao hàng mua trước không? Ai chịu phí giao quà bổ sung? | Khách bị thu thêm phí vì lỗi thiếu quà |
| Hủy, trả hàng | Khi nào quyền mất? Quà đã giao xử lý thế nào? | Hoàn tiền bị trừ một khoản chưa từng thanh toán |

### Bộ quy tắc dùng xuyên suốt ví dụ

Nhà bán minh họa triển khai chương trình `GIFT-DEC`, phiên bản `v3`, với các điều kiện công khai giả định sau:

- Mỗi đơn có **giá trị hàng mua đủ điều kiện từ 500.000 đồng** được một suất quà. Một đơn chỉ có tối đa một suất.
- Giá trị xét ngưỡng là tiền của các dòng hàng mua thuộc chương trình sau giảm giá được phân bổ cho chúng. Không cộng phí vận chuyển, không cộng quà, không cộng giá niêm yết của quà. Các số tiền trong ví dụ là số cuối cùng đã xác định cho khách, không tính lại thuế riêng.
- Khách được chọn túi `T` hoặc bình `N`. Tập món đang chọn được phải có tồn khả dụng và có thể giao đến địa chỉ của đơn.
- Việc đặt hàng chỉ xác nhận có quà nếu lựa chọn hợp lệ và giữ tồn quà thành công. Khi không giữ được quà trước xác nhận, khách phải được biết và chọn hướng tiếp tục. Hệ thống không mặc định đổi hoặc bỏ quà.
- Có thể xác nhận đơn **không nhận quà** nếu khách chủ động đồng ý. Số tiền hàng mua không đổi và lựa chọn này được ghi nhận.
- Sau khi đơn đã được xác nhận kèm quà, nếu phát sinh thiếu quà do sai lệch tồn, quyền không tự biến mất. Khách được chọn món thay thế đang đáp ứng được, chờ phương án giao quà gốc có cam kết cụ thể, hoặc từ bỏ quà một cách rõ ràng. Yêu cầu hủy hàng mua được giải quyết theo chính sách hủy đơn áp dụng cho đơn đó.
- Nếu giao quà bổ sung vì lỗi thiếu quà sau xác nhận, nhà bán chịu phí tăng thêm; không tự ghi thêm khoản phải trả của khách.
- Trong ví dụ trả hàng, quyền được xét lại trên hàng mua còn giữ. Nếu mất ngưỡng khi quà chưa giao, hủy phần quà chưa giao; nếu quà đã giao, nhà bán không khấu trừ giá niêm yết quà vào hoàn tiền. Có thể đề nghị khách gửi lại quà theo thỏa thuận riêng, nhưng không tự biến yêu cầu đó thành khoản nợ.

Bộ quy tắc này cố ý không quy định rằng mọi chương trình đều phải giống nhau. Nếu nhà bán chọn mô hình khác, tài liệu phải ghi rõ khác ở đâu và thông tin nào đã được công bố, chấp thuận. Không để nhân viên tự chọn mô hình xử lý khi đang gặp một khách cụ thể.

## 3. Phát hiện “hết quà” ở đúng phạm vi

“Tồn hệ thống còn 10” không nhất thiết có nghĩa giỏ hiện tại chọn được 10 món. Số quà khả dụng phải xét đúng SKU, kho, kênh, địa chỉ giao, số lượng đã giữ và các hạn chế thực hiện liên quan.

Một cách diễn đạt nghiệp vụ đơn giản cho một SKU tại kho là:

```text
Số có thể giữ cho yêu cầu này
= số được phép bán/tặng tại kho
- số đã giữ còn hiệu lực
- số phải loại khỏi nguồn đáp ứng theo quy tắc tồn của hệ thống
```

Các thành phần phải không chồng lấn. Nếu “số được phép bán/tặng” đã trừ hàng lỗi hoặc tồn an toàn thì không trừ chúng lần nữa. Nếu cùng một SKU vừa được bán vừa được tặng từ một nguồn chung, cả hai luồng phải cạnh tranh trên cùng số khả dụng, trừ khi có phân bổ kho quà riêng được quản lý rõ ràng.

### Bốn thời điểm thiếu quà có cách xử lý khác nhau

| Thời điểm phát hiện | Quyền và tồn khi đó | Cách xử lý phù hợp |
|---|---|---|
| Xem sản phẩm, chưa có giỏ hợp lệ | Chưa có quyền xác nhận, chưa giữ | Hiển thị điều kiện và giới hạn; không hứa món chắc chắn còn |
| Giỏ đủ điều kiện, chưa đặt hàng | Có kết quả xét điều kiện nhưng chưa chắc giữ | Cho chọn từ tập hiện đáp ứng được; kiểm tra lại khi đặt |
| Đang xác nhận, giữ quà thất bại | Chưa được báo đơn đã có quà | Trả kết quả xung đột; giữ nguyên ý định mua, yêu cầu quyết định nếu quyền lợi thay đổi |
| Đã xác nhận có quà rồi kho báo thiếu | Đã có cam kết trên đơn | Mở tình huống thực hiện thiếu; bảo toàn quyền, đề xuất phương án và ghi nhận sự đồng ý |

Không dùng một thông báo chung “quà đã hết” để che đi việc nhà bán không thực hiện được điều đã xác nhận. Ở tình huống cuối, thông tin phải cho biết món đã cam kết, phần đang thiếu, phương án hiện có và ảnh hưởng đến lịch giao hoặc tiền phải trả.

### Quà còn toàn mạng lưới nhưng không giao được

Kho K2 còn bình N nhưng không phục vụ địa chỉ hiện tại không làm N trở thành lựa chọn hợp lệ. Có thể mở chuyển kho nếu nhà bán hỗ trợ, nhưng khi đó phải tính khả năng đáp ứng, thời hạn và chi phí thực sự. Không gắn nhãn “còn hàng, giao ngay” chỉ vì tìm thấy số tồn ở một nơi khác.

Nếu thay đổi địa chỉ làm mất khả năng giao quà, hệ thống phải xét lại lựa chọn. Không tự đổi địa chỉ, không ép khách nhận tại cửa hàng, và không đổi sang quà khác mà không có quyền.

## 4. Quyền chọn quà phải là một quyết định thực sự

Một danh sách hai món nhưng luôn tự chọn món nhà bán muốn đẩy đi không phải quyền chọn nếu khách chưa được biết. Ngược lại, không phải chương trình nào cũng cần khách chọn từng SKU. Có thể có ba mô hình rõ ràng:

| Mô hình | Khách đồng ý điều gì? | Hệ thống được phép làm gì? |
|---|---|---|
| Chọn chính xác | Chọn túi T, một chiếc | Chỉ giữ và giao T; món khác cần quyết định mới |
| Chọn một món rồi ủy quyền tập thay | Ưu tiên T, nếu hết có thể nhận N theo điều kiện đã nêu | Dùng N khi đúng điều kiện, lưu căn cứ đồng ý |
| Chấp nhận quà bất kỳ trong nhóm xác định | Một món trong tập T/N với số lượng, đặc tính được mô tả | Chọn trong tập được chấp thuận, không mở rộng ra ngoài tập |

Phạm vi ủy quyền phải cụ thể và có phiên bản. “Đồng ý điều khoản” chung không nên được dùng như bằng chứng rằng khách đã cho phép mọi loại thay thế, mọi số lượng, mọi thời điểm. Nếu chương trình dùng quà ngẫu nhiên đã được công bố rõ, cần phân biệt đó là lựa chọn nhóm ngay từ đầu, không phải đổi món sau khi khách đã chọn chính xác.

### Những thông tin cần xuất hiện trước khi chốt lựa chọn

- Tên, hình hoặc đặc điểm đủ nhận diện món quà; biến thể nếu màu, dung tích hay kích cỡ ảnh hưởng lựa chọn.
- Số lượng được nhận và số suất còn được chọn trong đơn.
- Giá phải trả cho quà, kể cả khi bằng 0; tác động đến tiền hàng và phí giao nếu có.
- Món nào đang tạm giữ, mốc hết hạn của giữ tạm và việc cần làm để xác nhận.
- Điều kiện thay thế, giao sau hoặc từ bỏ quà; không che chúng dưới nút tiếp tục có nghĩa mơ hồ.
- Với món thay thế sau xác nhận: lịch giao dự kiến, phí tăng thêm do bên nào chịu và phần đơn nào bị ảnh hưởng.

Các nút hành động nên phản ánh quyết định: **“Đổi sang bình N”**, **“Chờ túi T theo phương án này”**, **“Tiếp tục đơn và không nhận quà”**. Không dùng cùng một nhãn “Đồng ý” cho cả đồng ý nhận quà thay và đồng ý bỏ quà.

### Không có phản hồi không phải là một lựa chọn mới

Nếu khách chưa trả lời đề xuất thay thế, trạng thái phải là chờ quyết định hoặc xử lý theo phương án mặc định đã được khách chấp thuận từ trước. Không ghi “khách chọn N” chỉ vì hết thời hạn thông báo. Nếu cần đóng một tình huống quá hạn, phải có quy tắc đã công bố về hậu quả, đồng thời giữ dấu vết rằng đây là quá hạn, không phải một lần chọn chủ động.

Thời hạn giữ tồn và thời hạn giải quyết quyền là hai đồng hồ khác nhau. Hết 15 phút giữ tạm có thể giải phóng tồn trước xác nhận. Nó không tự xóa quyền quà mà đơn đã xác nhận trước đó, trừ khi một điều kiện khác hợp lệ của chính sách thật sự áp dụng.

## 5. Thiết kế thay quà: tương thích trước, giá niêm yết sau

Quà thay có giá niêm yết cao hơn không đương nhiên phù hợp. Khách có thể cần túi để mang đồ nhưng không dùng bình, hoặc món thay đòi hỏi mua thêm vật tư. Phân tích thay thế cần xét nhu cầu và các điều kiện sử dụng, không chỉ một con số quảng cáo.

| Tiêu chí | Ví dụ câu hỏi kiểm tra |
|---|---|
| Nhận diện | Đúng mã hàng, biến thể, quy cách và số lượng nào? |
| Phạm vi chấp thuận | Món này thuộc tập thay đã được khách đồng ý hay cần xin quyết định mới? |
| Khả năng sử dụng | Có điều kiện tương thích, kích thước hoặc phụ kiện ảnh hưởng việc dùng không? |
| Khả năng thực hiện | Kho nào giữ được, giao đến đâu, khi nào dự kiến nhận? |
| Chi phí của khách | Có phát sinh tiền hàng, phí giao, công lắp hay nghĩa vụ mua thêm không? |
| Quyền lợi đi kèm | Chính sách hỗ trợ, đổi lỗi hoặc nội dung cam kết có thay đổi không? |
| Ảnh hưởng đơn | Có cần đợi cả đơn, tách kiện hay đổi lịch của hàng mua không? |

Một bảng thay thế có kiểm soát có thể như sau:

| Quà gốc | Phương án | Điều kiện áp dụng minh họa | Cần khách quyết định mới? |
|---|---|---|---|
| T, 1 chiếc | N, 1 chiếc | N có tồn tại kho phục vụ, không thu thêm, lịch giao được hiển thị | Có, nếu khách chỉ chọn T |
| T, 1 chiếc | T, 1 chiếc giao sau | Có kế hoạch bổ sung đáng tin cậy và mốc giao được chấp nhận | Có nếu khác cam kết giao ban đầu |
| T, 1 chiếc | Mã giảm giá lần mua sau | Chỉ là đề xuất khác bản chất, có điều kiện sử dụng riêng | Có, không coi mặc nhiên tương đương |
| T, 1 chiếc | Không nhận quà | Khách chủ động từ bỏ suất quà của đơn | Có |
| T, 1 chiếc | Món bất kỳ ngoài danh sách | Không có căn cứ cho phép | Không được tự thực hiện |

Không đổi quà vật lý thành điểm, mã giảm giá, tiền trong ví hay khoản khấu trừ của đơn chỉ bằng cách sửa tên dòng quà. Đó là loại quyền lợi khác, cần quy tắc phát hành, giá trị, hạn sử dụng và sự đồng ý phù hợp. Phân tích bài này chỉ yêu cầu nhận ra ranh giới đó, không tự mở thêm một chương trình bồi hoàn.

### Đổi lựa chọn không được làm khách giữ hai món cùng lúc vô hạn

Nếu đang giữ T và khách muốn đổi sang N, xử lý phải có kết quả nhất quán:

1. Kiểm tra quyền còn hiệu lực, yêu cầu đổi dựa trên đúng phiên bản lựa chọn hiện tại.
2. Xác nhận N được phép chọn và có thể giữ.
3. Chuyển quyền sang lựa chọn N theo một thao tác nghiệp vụ được kiểm soát; giữ N thành công và giải phóng T gắn với cùng lần đổi.
4. Nếu không hoàn tất, khôi phục hoặc giữ nguyên trạng thái cũ theo kết quả rõ ràng; không báo đã đổi khi N chưa được giữ.
5. Sau khi hoàn tất, chỉ một lựa chọn là đang hiệu lực. Nếu hệ thống cần một khoảng giữ chồng trong xử lý nội bộ, khoảng này phải bị giới hạn và không được dùng như hai suất quà của khách.

Không nhất thiết ép một công nghệ giao dịch cụ thể vào tài liệu nghiệp vụ. Điều cần nghiệm thu là không mất quyền, không xác nhận quá tồn, không để giữ treo và có kết quả có thể truy vết khi một bước thất bại.

## 6. Ví dụ hoàn chỉnh: từ chọn món cuối đến giải quyết thiếu quà

Giỏ C-101 có hai dòng hàng mua. Các khoản giảm giá đã được chốt và phân bổ về dòng như bảng dưới; không có ưu đãi nào khác trong ví dụ.

| Dòng | Hàng mua | Thành tiền trước giảm | Giảm giá phân bổ | Khách trả | Tính ngưỡng quà |
|---|---|---:|---:|---:|---:|
| L1 | Bộ chăm sóc da A, 1 bộ | 450.000 | 30.000 | 420.000 | 420.000 |
| L2 | Kem chống nắng B, 1 sản phẩm | 200.000 | 20.000 | 180.000 | 180.000 |
| G1 | Túi T, 1 chiếc | Không dùng để cộng tiền | 0 | 0 | 0 |
| S1 | Phí giao hàng | 25.000 | 0 | 25.000 | 0 |
| **Tổng** | | | | **625.000** | **600.000** |

Giỏ đủ ngưỡng 500.000 đồng và được đúng một suất. Nếu nơi bán ghi giá tham khảo của túi là 90.000 đồng thì số đó không được cộng vào giá trị xét ngưỡng, không làm tổng thu thành 715.000 đồng, và cũng không phải số tiền được hoàn nếu khách không nhận túi.

### Trước xác nhận: hai khách chọn món cuối

Tại kho K1, T có đúng một chiếc có thể giữ; N có ba chiếc. Cả C-101 và C-102 đều thấy T trên màn hình trước khi gửi yêu cầu đặt hàng.

```mermaid
sequenceDiagram
    participant A as Khách A
    participant H as Xử lý đặt hàng
    participant K as Giữ tồn quà
    participant B as Khách B
    participant Q as Quyền nhận quà
    A->>H: Đặt C-101, chọn T, khóa yêu cầu A1
    B->>H: Đặt C-102, chọn T, khóa yêu cầu B1
    H->>Q: Kiểm tra một suất và phiên bản lựa chọn
    Q-->>H: Quyền hợp lệ, chưa có kết quả xử lý trùng
    H->>K: Thử giữ T cho một quyền quà
    K-->>H: Một yêu cầu giữ thành công
    H->>Q: Gắn đúng giữ thành công với một quyền
    H-->>A: Kết quả của A1 theo lần giữ thực tế
    H-->>B: Kết quả của B1 theo lần giữ thực tế
    Note over A,B: Chỉ người giữ thành công được xác nhận T
```

Sơ đồ không ấn định A luôn thắng. Bên nào giữ tồn hợp lệ trước theo cơ chế cạnh tranh của hệ thống thì nhận kết quả thành công. Bên còn lại phải nhận thông tin T không còn giữ được và danh sách lựa chọn mới. Không được xác nhận T cho cả hai rồi chờ kho tự đổi quà của một khách.

Giả sử A giữ được T. Với B, hệ thống có thể đưa ra:

- Chọn N nếu N còn và B đồng ý.
- Tiếp tục không quà nếu chương trình cho phép và B chủ động chọn.
- Quay lại giỏ hoặc dừng đặt hàng để cân nhắc.

Nếu B đổi sang N, tiền hàng mua của B không tự tăng. Nếu hệ thống đã khóa giá hoặc giữ hàng mua, cần cho biết hiệu lực còn lại và kiểm tra lại trước xác nhận; không kéo dài vô hạn các giữ chỗ chỉ vì đang chờ chọn quà.

### Khách sửa giỏ khi đang chọn

Đây là nhánh thay thế độc lập từ giỏ ban đầu, không cộng tiếp vào nhánh A xác nhận đơn và nhận quà ở sản phẩm mẫu bên dưới.

C-101 bỏ L2. Giá trị xét ngưỡng còn 420.000 đồng nên không còn suất quà theo chương trình. Trước khi xác nhận:

- Xóa hiệu lực của lựa chọn quà trên phiên bản giỏ mới và giải phóng giữ T nếu có.
- Hiển thị rõ lý do mất quyền và tổng tiền mới: 420.000 + 25.000 = 445.000 đồng, nếu phí giao vẫn giữ như giả định.
- Không dùng kết quả “đủ 600.000 đồng” từ giỏ cũ để gắn quà vào giỏ mới.
- Không lấy giá niêm yết 90.000 đồng của quà để bù phần thiếu của ngưỡng.

Nếu giá hoặc giảm giá thay đổi trong lúc này, phải xét lại từ dữ liệu dòng đã tính mới. Điều kiện dùng ưu đãi và quyền chọn quà phải cùng tham chiếu một phiên bản giỏ, không lấy tổng cũ ghép với dòng mới.

### Gửi lại yêu cầu không tạo thêm quà

A nhấn đặt hàng, mạng chậm, rồi gửi lại cùng khóa yêu cầu `A1`. Hệ thống phải trả cùng kết quả nghiệp vụ đã được xác lập cho `A1`, hoặc cho biết yêu cầu đang được xử lý, không tạo đơn và giữ quà lần hai.

Nếu A muốn đổi từ T sang N, đó là một ý định mới có phiên bản lựa chọn mới, không được tái dùng `A1` như thể chỉ là gửi lại. Nếu cùng khóa mà nội dung khác, hệ thống phải phát hiện xung đột thay vì âm thầm chọn một trong hai nội dung. Khóa gửi lại không thay thế cho kiểm tra điều kiện hoặc kiểm soát phiên bản giỏ.

### Sản phẩm mẫu đầu-cuối: hồ sơ xử lý của O-101

Tiếp nối **nhánh A giữ được T**, giả sử giữ hàng mua và các điều kiện đặt khác đều thành công, khách thanh toán đủ 625.000 đồng và đơn O-101 được xác nhận. Khi soạn hàng, kho phát hiện chính T đã giữ bị lỗi. Từ đây dùng một hồ sơ E-101 xuyên suốt, không chạy lại việc cấp quà như một đơn mua mới.

| Bước | Quyết định và dữ kiện đầu vào | Đầu ra cần lưu và cho khách thấy |
|---|---|---|
| 1. Xác nhận | C-101 có 600.000 đồng hàng hợp lệ; A1 giữ được T | O-101; E-101 một suất; G1 là T số lượng 1, khách trả 0; tổng 625.000 đồng; chính sách v3 |
| 2. Phát hiện thiếu | T đã giữ bị lỗi; N còn 3 chiếc có thể giữ ở K1 | E-101 chuyển chờ giải quyết; giữ T không còn dùng để cam kết, đơn vị lỗi bị loại khỏi nguồn khả dụng; không xóa E-101 |
| 3. Đề xuất | N một chiếc, giao sau hàng mua hai ngày, không thu thêm | Đề xuất phiên bản 4; đồng ý giao hàng mua trước không thay cho đồng ý N; chưa ghi N là lựa chọn hiệu lực |
| 4. Chấp thuận và giữ | Khách đồng ý đúng đề xuất 4; N vẫn giữ được | Quyết định D-101-2; lựa chọn phiên bản 2; G1 chuyển sang N nhưng giữ lịch sử T; giữ H-N-101 một N; N còn 2 khả dụng |
| 5. Giao hàng mua | Khách nhận A và B trước; quà chưa giao | Hàng mua đã giao; nghĩa vụ quà còn mở; khoản đã thu vẫn 625.000 đồng, không thu cước giao bù từ khách |
| 6. Giao nốt quà | Một N được giao thành công, có ánh xạ về G1/E-101 | Ghi giao một đơn vị trên cùng suất; đóng nghĩa vụ khi không còn thiếu; thông báo lặp không cộng thành hai N |

Đây là đầu ra nghiệp vụ hoàn chỉnh để người thiết kế màn hình, xử lý đơn và kho cùng đối chiếu. Mã giữ chỉ có ý nghĩa khi giữ thực sự còn hiệu lực; nếu N cũng hết trước bước 4, không ghi bước 4 thành công. E-101 tiếp tục chờ giải quyết, đề xuất cũ phải được làm mới hoặc rút lại và khách được biết phương án hiện tại. Không âm thầm mở rộng đồng ý N sang món X.

**Bốn lý do thiết kế:**

1. **Giữ nguyên mã quyền E-101** để thay cách thực hiện chứ không cấp thêm lợi ích. Điều này chặn lỗi có hai suất khi lịch sử chứa cả T lẫn N.
2. **Tách đồng ý thay món khỏi đồng ý tách giao** vì hai quyết định tác động khác nhau; phiên bản đề xuất ngăn áp dụng câu trả lời cũ vào món hoặc lịch giao mới.
3. **Giữ tồn trước khi báo thay thành công** để lựa chọn và khả năng giao không mâu thuẫn, đồng thời không đưa T lỗi trở lại nguồn bán được.
4. **Đóng theo dòng và số lượng, không theo thu tiền hay kiện hàng mua** để quà không biến mất khỏi việc cần làm; phí giao bù là chi phí nhà bán trong chính sách ví dụ, không phải khoản phải thu mới.

**Tiêu chí nghiệm thu Given–When–Then của sản phẩm mẫu:**

| Mã | Given — điều kiện đã có | When — hành động/sự kiện | Then — kết quả kiểm chứng |
|---|---|---|---|
| GWT-1 | Một T khả dụng; hai giỏ khác nhau đều đủ ngưỡng | Cùng yêu cầu đặt với lựa chọn T | Tối đa một giữ T hiệu lực; bên thua có lựa chọn mới, không bị tự đổi N |
| GWT-2 | A1 đã tạo O-101/E-101 | Cùng khóa và nội dung gửi lại | Trả kết quả gốc hoặc đang xử lý; không thêm đơn, suất hay giữ |
| GWT-3 | E-101 xác nhận T, kho báo T lỗi | Khách chỉ đồng ý nhận hàng mua trước | E-101 còn mở; N vẫn là đề xuất; tiền không tăng |
| GWT-4 | Khách chấp thuận đề xuất 4; N còn giữ được | Áp dụng quyết định D-101-2 | Một N gắn cùng E-101, một lựa chọn hiệu lực, lưu lịch sử T và căn cứ đồng ý |
| GWT-5 | Khách mở đề xuất 4 nhưng N vừa hết | Khách gửi chấp thuận | Không báo thay thành công; bảo toàn quyền và xin quyết định trên phương án còn đáp ứng |
| GWT-6 | Đã giao hàng mua, quà chưa giao | Kiện hàng mua báo thành công lần nữa | Không đóng G1/E-101, không cộng số quà đã giao, không thu thêm |

Nhánh trả một phần ở mục 9 là **ca thay thế độc lập** khi cần xét lại quyền; không cộng tiền hoàn của các ca đó vào nhánh O-101 đã hoàn tất bên trên. Nhánh thanh toán đến sau hết giữ ở mục 7 cũng không được ghép với giả định đã thanh toán và giữ còn hiệu lực của bước 1.

## 7. Sau xác nhận: thiếu quà là một phần thực hiện đơn còn mở

Giả sử đơn O-101 được xác nhận kèm T, hàng mua và quà đã có giữ tồn. Lúc soạn hàng phát hiện T bị lỗi không thể giao. Đây là sai lệch thực hiện sau cam kết, không còn là tranh chấp ai chọn món cuối ở giỏ.

Một cách biểu diễn quyền quà như sau:

```mermaid
stateDiagram-v2
    [*] --> DuDieuKien: Giỏ thỏa điều kiện
    DuDieuKien --> ChoChon: Cần khách chọn món
    ChoChon --> DangGiu: Chọn hợp lệ và giữ thành công
    DangGiu --> DaXacNhan: Xác nhận đơn kèm quà
    DangGiu --> ChoChon: Giữ tạm hết hạn trước xác nhận
    ChoChon --> MatDieuKien: Giỏ mới không đủ điều kiện
    DaXacNhan --> ChoXuLyThieu: Quà cam kết không thực hiện được
    ChoXuLyThieu --> DaXacNhan: Chấp thuận phương án và bảo đảm thực hiện
    DaXacNhan --> DaGiao: Giao quà thành công
    ChoXuLyThieu --> TuBo: Khách đồng ý không nhận quà
    DaXacNhan --> HuyQuyen: Hủy hợp lệ trước giao
    DaGiao --> [*]
    TuBo --> [*]
    HuyQuyen --> [*]
    MatDieuKien --> [*]
```

Đây là trạng thái nghiệp vụ của **quyền quà**, không phải toàn bộ trạng thái đơn hàng. Đơn hàng mua có thể đã giao, trong khi quyền quà vẫn ở `ChoXuLyThieu`. Cũng không hiểu mũi tên trở lại `DaXacNhan` là đặt lại đơn: nó chỉ nói phương án thực hiện quyền đã được thống nhất lại.

### Một hồ sơ xử lý thiếu cần ghi gì?

- Đơn, dòng quà và quyền bị ảnh hưởng; số lượng thiếu, không chỉ cờ “thiếu quà”.
- Thời điểm phát hiện và căn cứ thực hiện: thiếu thật, hàng lỗi hay không thể giao.
- Món gốc đã cam kết, các món thay hiện có và phiên bản đề xuất.
- Quyết định của khách, phạm vi đồng ý, thời điểm và kênh ghi nhận.
- Giữ tồn hoặc kế hoạch thực hiện mới; ai chịu chi phí giao bổ sung.
- Trạng thái riêng của hàng mua và quà, phần việc còn mở, mốc cần xử lý tiếp.

Không cần đưa toàn bộ dữ liệu riêng tư của khách vào nhật ký này. Chỉ ghi thông tin cần thiết để xử lý và chứng minh quyết định, có phân quyền phù hợp.

### Giao hàng mua trước không có nghĩa quà đã hoàn thành

Nếu khách đồng ý nhận hàng mua trước, hệ thống có thể tách kiện. Khi kiện hàng mua giao thành công:

- Không tự đánh dấu dòng T đã giao theo trạng thái chung của kiện hàng mua.
- Không đóng hồ sơ thiếu quà chỉ vì tổng tiền đơn đã thu đủ.
- Phần quà giao sau phải liên kết O-101 và quyền cũ, không chạy lại chương trình để tạo quà mới.
- Phí phát sinh do lỗi thiếu quà là chi phí nhà bán theo bộ quy tắc minh họa; không phát sinh khoản thu mới từ khách.

Nếu món thay cũng hết trước khi khách chấp nhận, không ghi lựa chọn là thành công. Cần làm mới đề xuất hoặc thông báo không còn đáp ứng được, tránh chuỗi “đã chọn nhưng lại hết” không có điểm kết thúc.

### Thanh toán thất bại, chờ xác nhận và thông báo đến muộn

Cần định nghĩa việc thanh toán ảnh hưởng mốc xác nhận và hiệu lực giữ tồn ra sao. Ví dụ, một đơn chờ thanh toán có thể đang giữ tạm trong thời hạn công bố. Khi hết hạn và giữ đã được giải phóng, thông báo thanh toán thành công đến muộn không được tự coi T vẫn còn được giữ.

Hệ thống phải xác minh tiền đã thu và trạng thái đơn hiện tại, sau đó thử đáp ứng lại hoặc đưa vào xử lý ngoại lệ. Nếu không thể đáp ứng, cần phương án rõ ràng cho đơn và khoản tiền đã thu theo chính sách tương ứng; không vừa giữ tiền ở trạng thái mơ hồ vừa ghi đã xác nhận quà không tồn tại. Thông báo lặp của cùng giao dịch không được cộng thêm một quyền quà hoặc sinh thêm lần giữ.

Với đơn trả tiền khi nhận hàng, không nên chờ đến lúc thu tiền tại cửa mới xét quyền từ đầu nếu trước đó đơn đã được xác nhận kèm quà. Mốc xác nhận và nghĩa vụ của từng phương thức phải được nêu riêng.

## 8. Dữ liệu tối thiểu để không mất dấu quyền lợi

Không nhất thiết xây hệ thống lớn mới quản lý được quà. Tuy nhiên, chỉ lưu tên quà trong ghi chú đơn là không đủ cho đổi lựa chọn, chống gửi lặp và đối soát phần chưa giao.

Ví dụ dữ liệu nghiệp vụ rút gọn sau khi khách đồng ý đổi quà trên đơn đã xác nhận:

```json
{
  "orderId": "O-101",
  "entitlementId": "E-101",
  "promotionId": "GIFT-DEC",
  "policyVersion": "v3",
  "qualifyingAmountAtConfirmation": 600000,
  "currency": "VND",
  "grantQuantity": 1,
  "giftLineId": "G1",
  "originalGiftSku": "T",
  "currentGiftSku": "N",
  "currentGiftQuantity": 1,
  "customerPayableForGift": 0,
  "selectionVersion": 2,
  "replacementConsent": {
    "decisionId": "D-101-2",
    "proposalVersion": 4,
    "decision": "ACCEPT_N",
    "additionalCustomerCharge": 0
  },
  "reservationRef": "H-N-101",
  "fulfillmentState": "RESERVED_FOR_REPLACEMENT",
  "resolutionState": "OPEN_UNTIL_FULFILLED"
}
```

Đây là ví dụ trường dữ liệu, không phải hợp đồng API hoàn chỉnh. Bản ghi thật còn cần thời điểm, chủ thể thực hiện và liên kết đến bằng chứng đồng ý theo thiết kế hệ thống. Không lưu khóa gửi lại hoặc mã giữ chỉ ở màn hình mà không liên kết với kết quả nghiệp vụ.

### Các quan hệ quan trọng

- Một quyền liên kết với nguồn phát sinh và phiên bản chính sách đã áp dụng. Chính sách hôm nay thay đổi không được âm thầm viết lại lịch sử của O-101.
- Một dòng quà đang hiệu lực liên kết đúng một phương án thực hiện của quyền. Nếu một suất gồm nhiều đơn vị, phải nêu rõ số đơn vị cam kết và số còn thiếu.
- Mỗi lần đổi giữ lịch sử món cũ, món mới và lý do. Không ghi đè đến mức không biết T đã được hứa ban đầu.
- Giữ tồn có kết quả và vòng đời riêng. Dòng quà không được coi là đã giữ chỉ vì có mã tham chiếu nhưng giữ đã hết hạn.
- Xác nhận giao cần theo từng dòng, số lượng hoặc kiện có ánh xạ dòng. Không lấy trạng thái đã thu tiền làm bằng chứng đã giao quà.
- Một sự kiện xử lý gửi lặp phải dẫn đến một kết quả ổn định, không thêm số suất, lần hoàn tiền hay chi phí phát sinh.

### Các bất biến nghiệp vụ cần giữ

```text
Số suất quà được dùng hiệu lực <= số suất được cấp còn hiệu lực.
Số lượng xác nhận có thể giao không vượt nguồn đáp ứng đã bảo đảm.
Một quyền không đồng thời có hai lựa chọn đang hiệu lực cho cùng một suất.
Đổi quà không tự làm tăng số tiền khách phải trả.
Không xóa quyền đã xác nhận chỉ vì SKU gốc tạm hết.
Không coi quà đã giao khi chỉ hàng mua hoặc thanh toán đã hoàn tất.
Không hoàn/khấu trừ tiền quà theo giá tham khảo nếu khách chưa trả khoản đó.
```

Bất biến thứ hai cần phân biệt giữ tạm và phương án giao sau được chấp thuận. Khi bán theo cam kết bổ sung tương lai, “đã bảo đảm” phải được định nghĩa bằng cơ chế cam kết cung ứng và thời hạn của mô hình đó, không giả vờ rằng đang có tồn vật lý. Nếu hệ thống chỉ hỗ trợ giao từ tồn hiện có, không được dùng một ghi chú “sẽ bổ sung” để vượt ràng buộc giữ tồn.

## 9. Hủy đơn, trả một phần và số tiền được hoàn

Quà thiếu hoặc mất điều kiện không cho phép tự tính lại mọi thứ theo bảng giá hiện tại. Tiền hoàn phải xuất phát từ tiền khách thực trả cho phần được hoàn và chính sách liên quan đã áp dụng cho đơn, có chống hoàn trùng. Giá tham khảo của quà không phải tiền khách đã trả.

### Ca A: hủy toàn bộ trước giao

O-101 đã thanh toán 625.000 đồng, gồm 600.000 tiền hàng và 25.000 phí giao. Giả sử theo chính sách minh họa, hủy toàn bộ trước khi thực hiện giao được hoàn cả tiền hàng lẫn phí giao:

```text
Tiền hoàn hàng mua = 420.000 + 180.000 = 600.000 đồng
Tiền hoàn phí giao = 25.000 đồng
Tiền hoàn dòng quà = 0 đồng
Tổng hoàn = 625.000 đồng
```

Hủy quyền quà và giải phóng giữ còn hiệu lực đúng một lần. Nếu quà có giữ nhưng không có hàng mua giữ tương ứng sau hủy, phải có xử lý giải phóng, không để kho bị khóa bởi một đơn đã đóng.

Con số 25.000 được hoàn ở đây là giả định chính sách của ca này, không phải quy tắc chung rằng mọi phí giao của mọi đơn hủy đều phải được hoàn.

### Ca B: trả riêng B khi quà chưa giao

Khách đã nhận hàng mua, trả lại toàn bộ B. A được giữ lại. Theo dữ liệu dòng lúc xác nhận, tiền khách trả cho B là 180.000 đồng; giả sử phí giao ban đầu không hoàn trong ca trả một phần này và không có khoản phí trả hàng nào khác.

```text
Tiền hoàn B = 180.000 đồng
Giá trị hàng đủ điều kiện còn giữ = 600.000 - 180.000 = 420.000 đồng
420.000 < 500.000 nên quyền quà mất theo chính sách ví dụ.
```

Do quà chưa giao, hủy phần quà còn mở và giải phóng giữ nếu có. Hoàn 180.000 đồng, không phải 180.000 - 90.000 = 90.000 đồng. Sau ca này, tiền hàng mua khách giữ thực tế là 420.000 đồng và phí giao giữ nguyên 25.000 đồng theo giả định.

Nếu việc trả mới được yêu cầu nhưng chưa được chấp nhận, cần nêu mốc nào làm thay đổi quyền. Không hủy quà ngay chỉ vì một yêu cầu trả nhầm chưa được xác nhận, nếu chính sách chọn mốc chấp nhận trả hoặc hoàn tất kiểm nhận.

### Ca C: trả riêng B khi quà đã giao

Giá trị còn giữ vẫn là 420.000 đồng và tiền hoàn B vẫn là 180.000 đồng theo bộ quy tắc đang dùng. Có thể mở một việc đề nghị trả quà theo thỏa thuận, nhưng không tự trừ 90.000 đồng giá tham khảo hoặc tạo khoản phải thu 90.000 đồng.

Nếu nhà bán muốn mô hình thu hồi quyền lợi bằng tiền trong một chương trình khác, phải thiết kế chính sách, căn cứ đồng ý, cách tính và việc rà soát tính hợp lệ riêng trước khi triển khai. Không suy ra mô hình đó từ riêng điều kiện “đủ 500.000 đồng được quà”.

### Ca D: quà thiếu nhưng hàng mua không bị trả

Khách vẫn giữ A và B, O-101 còn đủ 600.000 đồng giá trị xét ngưỡng. Thiếu T không làm khách mất quyền. Chấp thuận N thì thực hiện cùng quyền bằng N; từ bỏ quà thì lưu quyết định từ bỏ. Dòng quà 0 đồng không tạo ra khoản hoàn tiền mặt 90.000 đồng chỉ vì T có giá tham khảo như vậy.

Nhà bán có thể đề xuất một quyền lợi bù khác, nhưng đó là quyết định bổ sung được cho phép và chấp thuận, không phải một phép hoàn tự suy ra từ giá niêm yết.

### Ca E: quà thay có quy cách khác

Khách được đề xuất hai chai nhỏ N1 thay cho một bình N và đồng ý. Nếu chính sách cho phép, quyền vẫn là một suất nhưng phần thực hiện là hai đơn vị N1. Khi chỉ giao một chai, không được đánh dấu hoàn thành một suất. Cần theo dõi còn thiếu một chai và xử lý tiếp theo phương án đã thống nhất.

## 10. Bảng tình huống để chuyển thành tiêu chí nghiệm thu

Các tiêu chí dưới đây dựa trên chính sách ví dụ, không tự mở thêm quyền thay quà mặc định. Mỗi kết quả cần kiểm tra cả thứ khách thấy lẫn trạng thái tồn và quyền ở phía xử lý.

| Ca | Dữ kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| 1. Không đủ ngưỡng | Giỏ còn 420.000 đồng hàng đủ điều kiện | Không cấp suất, không giữ quà; thông báo đúng số tiền xét |
| 2. Đủ ngưỡng | Giỏ có 600.000 đồng hàng hợp lệ, chọn T còn tồn | Cấp một suất; chỉ xác nhận T sau khi giữ thành công |
| 3. Phí giao bù ngưỡng | Hàng 480.000, phí giao 30.000 | Không đủ ngưỡng 500.000 theo quy tắc không tính phí giao |
| 4. Món cuối đồng thời | Hai quyền khác nhau cùng giữ một T còn lại | Tối đa một giữ thành công; yêu cầu kia không bị tự chuyển sang N |
| 5. Đọc tồn cũ | T còn khi mở giỏ nhưng hết khi đặt | Không xác nhận có T; nêu lựa chọn mới và yêu cầu quyết định nếu thay quyền lợi |
| 6. Gửi lại đặt hàng | Cùng nội dung và khóa A1 gửi ba lần | Một đơn, một quyền, một kết quả giữ có hiệu lực |
| 7. Cùng khóa khác nội dung | A1 ban đầu chọn T, lần gửi sau chọn N | Báo xung đột hoặc trả kết quả gốc có giải thích; không tạo lựa chọn mới âm thầm |
| 8. Giỏ đổi khi màn hình cũ còn mở | Bị bỏ khỏi giỏ rồi màn hình cũ xác nhận quà | Phát hiện phiên bản cũ; xét lại, không giữ quà theo ngưỡng đã mất |
| 9. Đổi T sang N thất bại | Đang giữ T, N bị người khác giữ hết | Không báo đổi thành công; trạng thái cũ hoặc ngoại lệ rõ ràng; không mất dấu T |
| 10. Đổi thành công rồi gửi lặp | Cùng yêu cầu đổi được gửi lại | Không giữ thêm N, không giải phóng T lần nữa gây sai số tồn |
| 11. Thiếu sau xác nhận | Kho không giao được T đã cam kết | Quyền chuyển chờ giải quyết, không bị xóa; có phương án và dấu vết quyết định |
| 12. Không đồng ý thay | Khách đã chọn T, chưa đồng ý N | Không soạn hoặc giao N như thể khách đã chọn |
| 13. Ủy quyền có giới hạn | Khách chỉ cho thay T bằng N, hệ thống đề xuất X | Không tự đổi sang X; yêu cầu quyết định mới |
| 14. Tách giao | Hàng mua đã giao, quà chưa giao | Đơn có thể hoàn tất phần hàng mua nhưng nghĩa vụ quà vẫn mở; không thu thêm phí do thiếu |
| 15. Thu tiền lặp | Nhận lại cùng xác nhận thanh toán | Không thêm quyền, giữ tồn hoặc quà; kết quả tiền nhất quán |
| 16. Tiền đến sau hết giữ | Giữ hết hạn rồi mới nhận xác nhận thanh toán | Xác minh và xử lý ngoại lệ; không hứa tồn cũ vẫn còn |
| 17. Trả B trước giao quà | Đã chấp nhận trả B, còn A 420.000 | Hoàn 180.000 theo giả định; hủy quà chưa giao; giải phóng giữ |
| 18. Trả B sau giao quà | A còn 420.000, quà đã giao | Không tự trừ giá quà vào 180.000 tiền hoàn; lưu xử lý quà riêng |
| 19. Chọn bỏ quà | Khách chủ động tiếp tục không quà | Lưu quyết định; tổng thu hàng không tăng, quyền không bị tái cấp do gửi lặp |
| 20. Giao thiếu quy cách thay | Hai N1 thay một N nhưng mới giao một N1 | Chưa hoàn thành phần quà; còn nghĩa vụ một N1 |

### Ví dụ tiêu chí viết thành hành vi đầy đủ

```text
Cho biết:
- Đơn O-101 đã xác nhận quyền E-101 nhận 1 túi T.
- Khách chỉ chấp nhận T, chưa ủy quyền thay thế.
- Kho báo T không còn đáp ứng được; N còn 2 chiếc có thể giao.

Khi:
- Nhân viên đề xuất đổi sang N nhưng khách chưa trả lời.

Thì:
- E-101 ở trạng thái chờ giải quyết, chưa phải đã hoàn thành.
- Không được phát sinh một dòng N đang hiệu lực với lý do khách đã chọn.
- Nếu được giữ tạm N cho đề xuất, giữ đó phải có hạn và không tạo thêm suất quà.
- Tổng tiền khách phải trả không tăng.
- Kết quả giao hàng mua không được tự đánh dấu quà đã giao.
```

Đối với ca đồng thời và gửi lặp, chỉ chụp màn hình đúng một lần là chưa đủ. Phải quan sát kết quả cuối của các yêu cầu liên quan, số giữ còn hiệu lực, số suất đã dùng và trạng thái của dòng quà. Đây là điều kiện nghiệm thu nghiệp vụ, không phải yêu cầu dùng một công cụ kỹ thuật cụ thể.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Giá 0 nên thiếu quà cũng đóng đơn hoàn toàn | Bỏ qua việc khách có thể mua vì quà; nghĩa vụ giao còn thiếu bị chôn trong ghi chú | Lưu E-101, số lượng thiếu và trạng thái giải quyết riêng; chỉ đóng khi giao đủ hoặc có quyết định giải quyết hợp lệ |
| Tự thay vì món mới có giá niêm yết cao hơn | Giá không chứng minh tương thích, khả năng giao hay sự đồng ý; khách có thể nhận món không dùng được hoặc phải chờ thêm | Đưa đề xuất nêu đúng món, số lượng, lịch, phí và ghi sự chấp thuận trong phạm vi cụ thể trước khi chuyển lựa chọn |
| Hễ hết tồn là xóa quyền | Đánh đồng lựa chọn chưa giữ ở giỏ với cam kết đã xác nhận; đơn cũ mất lợi ích mà không có quyết định | Trước xác nhận làm mới lựa chọn; sau xác nhận mở xử lý thiếu, giữ quyền và dấu vết phương án |
| Mỗi lần đổi món cấp một suất mới | Trộn lịch sử lựa chọn với quyền hiện tại; có thể giữ hoặc giao cả T lẫn N cho một suất | Dùng cùng mã quyền, chỉ một lựa chọn hiệu lực, đối soát số đã giao và giải phóng giữ cũ có kiểm soát |
| Hoàn bằng bảng giá ngày trả hoặc trừ giá quà | Hoàn B theo 200.000 đồng trước giảm gây hoàn vượt cơ sở; trừ 90.000 đồng giá tham khảo T gây thiếu hoàn | Dùng 180.000 đồng B đã trả trong ví dụ; xử lý quà theo chính sách riêng, không tự biến giá tham khảo thành khoản nợ |
| Đã thu tiền nên quà cũng đã giao | Trạng thái tiền không chứng minh thực hiện; ngược lại đơn COD chưa thu tiền vẫn có thể đã xác nhận quà | Quản lý mốc xác nhận và từng dòng/số lượng; thông báo thanh toán không thay chứng từ giao G1 |
| Thu thêm cước khi giao quà bù do lỗi thiếu | Nhầm chi phí vận hành nhà bán với nghĩa vụ khách; số phải trả bị tăng trái chính sách ví dụ | Ghi chi phí giao bổ sung phía nhà bán, giữ tổng khách trả 625.000 đồng nếu hàng mua không đổi |
| Áp dụng chính sách mới lên đơn cũ | Đổi ngưỡng 500.000 lên 700.000 đồng làm O-101 mất quyền dù đã xác nhận theo v3 | Lưu phiên bản v3 và dữ kiện xác nhận; chỉ xét lại khi có sự kiện được chính sách ban đầu quy định, như trả hàng được chấp nhận |

## Bài thực hành

Các bài sau độc lập, trừ khi nói rõ dùng tiếp dữ kiện. Không cộng số tiền hoàn hoặc tồn kho của bài này vào bài khác. Mọi con số là dữ liệu giả định phục vụ học tập.

### Bài 1. Đề xuất thay quà không phải đã đổi thành công

Đơn Z đã xác nhận một T nhưng kho phát hiện T lỗi. Hàng mua đã thanh toán và khách muốn nhận sớm. Nhà bán đề xuất một N, giao sau hàng mua hai ngày, không thu phí thêm. Khách đồng ý giao hàng mua trước nhưng chưa trả lời về N. Một nhân viên định ghi “đã đồng ý thay N” vì khách đã chấp nhận tách giao.

Hãy nêu:

1. Hai quyết định nào đang bị gộp nhầm?
2. Dòng quà và quyền nhận quà phải ở trạng thái nào?
3. Những thông tin nào phải được khách xác nhận để chuyển sang phương án N?
4. Khi kiện hàng mua giao xong, có được đóng phần quà không?

<details>
<summary>Tự đối chiếu bài 1</summary>

Đồng ý giao hàng mua trước khác với đồng ý đổi T sang N. Quyền quà vẫn còn mở ở tình trạng cần giải quyết; T là món gốc đã cam kết, N mới là đề xuất, chưa phải lựa chọn có hiệu lực dựa trên sự đồng ý của khách.

Cần xác nhận đúng món, số lượng, thời gian giao dự kiến, không thu thêm và phạm vi ảnh hưởng đến đơn của đề xuất cụ thể. Bản ghi phải liên kết với phiên bản đề xuất được chấp nhận, không suy từ một câu trả lời về việc tách giao. Kiện hàng mua giao xong không chứng minh quà đã giao và không đủ để đóng nghĩa vụ quà.

</details>

### Bài 2. Chọn món cuối và gửi lại yêu cầu

Chương trình cho một suất khi hàng đủ điều kiện từ 500.000 đồng sau giảm. Cả giỏ X và Y đều có 540.000 đồng hàng hợp lệ; phí giao 20.000 đồng. Khách chọn chính xác túi T, không cho phép tự thay. Kho còn T: 1; N: 2. Hai giỏ đặt đồng thời, X giữ T thành công. Y nhận lỗi không giữ được T rồi bấm lại cùng yêu cầu đặt cũ hai lần.

Hãy xác định:

1. X và Y được xác nhận những gì trước khi Y có quyết định mới?
2. Có được tự chuyển Y sang N không?
3. Các lần gửi lại của Y được phép tạo thêm bao nhiêu đơn hoặc suất quà?
4. Khi Y chủ động chọn N bằng yêu cầu mới hợp lệ, tổng tiền phải trả là bao nhiêu và cần kiểm tra lại gì?

<details>
<summary>Tự đối chiếu bài 2</summary>

X có thể được xác nhận kèm một T nếu các điều kiện đặt hàng khác đều thành công. Y chưa được xác nhận có T; kết quả thất bại giữ T phải được giữ nhất quán cho lần gửi lại cùng ý định, không tự trở thành một lần chọn N. Nếu nghiệp vụ chưa xác nhận đơn khi thiếu lựa chọn quà như bộ quy tắc của bài, không được tạo đơn xác nhận có quà cho Y ở thời điểm đó.

Không tự chuyển N vì Y chỉ chọn T. Các lần gửi lại không tạo thêm đơn, suất hoặc giữ tồn mới ngoài kết quả được phép của cùng yêu cầu. Khi Y thực sự chọn N, cần kiểm tra phiên bản giỏ, giá, điều kiện quyền, phạm vi lựa chọn, hiệu lực giữ hàng mua nếu có và tồn N tại lúc giữ. Nếu mọi giá trị vẫn như đề, tổng tiền là 540.000 + 20.000 = 560.000 đồng, gồm quà 0 đồng.

</details>

### Bài 3. Trả một phần và quà giá 0

Đơn W có A: 360.000 đồng đã trả, B: 210.000 đồng đã trả và phí giao: 20.000 đồng. Ngưỡng quà 500.000 đồng, mỗi đơn một suất. Quà T có giá khách trả là 0, giá tham khảo 80.000 đồng. Khách trả B được chấp nhận. Dùng chính sách của ví dụ chính: phí giao không hoàn ở ca trả một phần; không có phí khác; mất ngưỡng thì hủy quà chưa giao; nếu quà đã giao không tự trừ giá quà vào hoàn tiền.

Tính và giải thích riêng hai trường hợp:

- W1: T chưa giao và đang có giữ tồn.
- W2: T đã giao, B vẫn là phần trả duy nhất.

<details>
<summary>Tự đối chiếu bài 3</summary>

Giá trị đủ điều kiện ban đầu là 360.000 + 210.000 = 570.000 đồng. Tổng đã thu là 590.000 đồng. Sau khi trả B, hàng còn giữ là 360.000 đồng, thấp hơn 500.000 đồng.

W1: hoàn 210.000 đồng cho B; phí giao 20.000 đồng không hoàn theo giả định. Hủy phần quà chưa giao, giải phóng giữ còn hiệu lực và ghi lý do mất điều kiện sau trả hàng. Không khấu trừ 80.000 đồng. Tổng tiền còn giữ sau hoàn là 380.000 đồng, gồm A và phí giao.

W2: cũng hoàn 210.000 đồng. Việc T đã giao được xử lý riêng theo chính sách và thỏa thuận, không biến giá tham khảo 80.000 đồng thành khoản nợ hoặc làm tiền hoàn còn 130.000 đồng. Không hoàn thêm 80.000 đồng cho dòng quà vì khách không trả khoản đó. Hai trường hợp là hai ca độc lập, không cộng thành hoàn 420.000 đồng trên cùng một đơn.

</details>

### Bài 4. Thay quy cách và giao thiếu

Khách có một suất nhận một bình N. Sau xác nhận, hai bên đồng ý thay bằng hai chai N1, quà vẫn 0 đồng, nhà bán chịu mọi phí giao tăng thêm. Kho giao một N1 cùng hàng mua; N1 còn lại chưa giao. Sau đó bộ phận chăm sóc nhận lại thông báo “đã giao hàng thành công” của chính kiện đầu tiên.

Hãy xác định số suất đã cấp, số đơn vị đã giao, số đơn vị còn thiếu và tác dụng của thông báo lặp. Sau đó thiết kế bảng theo dõi tối thiểu cho quyền, phương án thay, hai đơn vị phải giao và mã sự kiện; viết bốn tiêu chí Given–When–Then cho nhận đề xuất nhưng chưa đồng ý, mới giao một N1, thông báo lặp và giao nốt đơn vị còn lại. Không tự thay N1 thiếu bằng mặt hàng khác.

<details>
<summary>Tự đối chiếu bài 4</summary>

Vẫn chỉ có một suất quà. Phương án thực hiện được chấp thuận gồm hai đơn vị N1. Đã giao một, còn thiếu một; quyền chưa hoàn thành phần thực hiện. Thông báo lặp của kiện đã xử lý không được cộng số đã giao thành hai hoặc đóng quyền. Phải căn cứ mã sự kiện, kiện và ánh xạ dòng/số lượng thực tế, không chỉ trạng thái chung “thành công”.

Bảng theo dõi tối thiểu có `quyền = một suất`, `phương án được chấp thuận = hai N1`, `món gốc = một N`, `đã giao = một N1`, `còn thiếu = một N1`, `trạng thái = còn mở`, cùng mã đề xuất/đồng ý và danh sách sự kiện giao đã xử lý. Không chỉ lưu một cờ “đã giao”. Bốn GWT gợi ý:

| Given | When | Then |
|---|---|---|
| Chỉ có đề xuất hai N1, chưa có đồng ý | Nhân viên soạn quà thay | Không xác nhận đổi chỉ từ đề xuất; phải có chấp thuận đúng phương án |
| Đã chấp thuận hai N1 | Nhận sự kiện giao một N1 | Đã giao 1, còn thiếu 1, nghĩa vụ còn mở |
| Sự kiện kiện đầu đã được xử lý | Cùng sự kiện đến lại | Số đã giao vẫn 1, còn thiếu vẫn 1, không thêm phí |
| Còn thiếu một N1 và có sự kiện mới hợp lệ | Giao nốt một N1 | Tổng đã giao 2, còn thiếu 0, đóng phần thực hiện của cùng một suất |

Thiết kế tách suất khỏi đơn vị vì một suất có thể đòi hai đơn vị vật lý; tách sự kiện mới khỏi gửi lại để không biến một lần giao thành hai lần.


</details>

## Câu hỏi tự kiểm tra

1. Vì sao khách đủ ngưỡng và đã chọn T vẫn chưa chứng minh T đã được giữ?
2. Hết quà trước xác nhận và thiếu quà sau xác nhận khác nhau ở nghĩa vụ nào?
3. Khi nào sự im lặng có thể được dùng như căn cứ tự đổi từ T sang N trong ví dụ của bài?
4. Vì sao cùng mã yêu cầu nhưng đổi nội dung từ T sang N không phải lần gửi lại thông thường?
5. Giữ tạm hết hạn khác gì quyền quà đã xác nhận, nhất là khi thanh toán đến muộn?
6. Tại sao quà có giá tham khảo 90.000 đồng không tự tạo khoản hoàn hoặc khoản khấu trừ 90.000 đồng?
7. Một suất đổi thành hai N1 thì cần điều kiện gì để coi nghĩa vụ quà đã hoàn thành?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Điều kiện xác định quyền, lựa chọn xác định ý định còn giữ tồn xác định nguồn đáp ứng đã dành cho yêu cầu. Ba việc độc lập; nhiều khách có thể cùng nhìn thấy một T nhưng tối đa một người giữ được món cuối.
2. Trước xác nhận phải thông báo không giữ được và lấy quyết định mới nếu quyền lợi thay đổi. Sau xác nhận là xử lý nghĩa vụ đã cam kết; không tự xóa quyền chỉ vì kho thiếu.
3. Không có căn cứ đó trong ví dụ, vì khách chọn chính xác T và chưa ủy quyền thay. Hết thời gian phản hồi không biến thành đồng ý N; nếu chương trình khác có ủy quyền thì chỉ làm trong phạm vi đã được chấp thuận từ trước.
4. Khóa cũ đại diện một ý định có nội dung xác định. Đổi SKU là quyết định mới cần phiên bản và yêu cầu mới; xử lý như gửi lại sẽ làm kết quả không ổn định hoặc ghi đè lựa chọn mà không có dấu vết.
5. Giữ tạm kiểm soát tài nguyên đến mốc hết hạn; quyền đã xác nhận ghi nhận cam kết trên đơn. Tiền đến sau khi giải phóng giữ phải được xác minh và xử lý trên tồn hiện tại, không tự hồi sinh tồn cũ hay xóa lịch sử quyền.
6. Giá tham khảo không phải khoản khách đã trả cho dòng quà. Tiền hoàn dùng cơ sở thanh toán của phần được hoàn và chính sách đã áp dụng; quyền lợi bù hoặc thu hồi bằng tiền cần thiết kế, căn cứ và chấp thuận riêng, không suy tự động từ giá niêm yết.
7. Phương án hai N1 phải được chấp thuận, cả hai đơn vị được giao hoặc có cách giải quyết khác hợp lệ cho phần thiếu. Cần ánh xạ sự kiện không trùng theo dòng và số lượng; một thông báo kiện hàng thành công không đủ chứng minh giao hai N1.

</details>

## Checklist nghiệm thu

- [ ] Quy tắc xác định dòng và số tiền xét ngưỡng, số suất tối đa, mốc xác lập và phiên bản chính sách được ghi rõ.
- [ ] Phân biệt kết quả đủ điều kiện, lựa chọn có hiệu lực, giữ tồn và nghĩa vụ còn thiếu; quà 0 đồng không bị nhầm với phần tiền trong combo.
- [ ] Hai khách tranh món cuối chỉ có tối đa một giữ thành công; bên còn lại không bị tự đổi hoặc bỏ quà.
- [ ] Cùng khóa/cùng nội dung trả kết quả nhất quán; cùng khóa/khác nội dung phát hiện xung đột, không phát sinh thêm quyền hoặc giữ.
- [ ] Thay quà có đúng mã, quy cách, số lượng, lịch giao, phí và căn cứ khách chấp thuận đúng phiên bản đề xuất.
- [ ] Đồng ý tách giao không bị coi là đồng ý thay; im lặng không bị ghi như lựa chọn chủ động.
- [ ] Chỉ báo đổi thành công khi phương án đáp ứng được; lỗi giữa chừng không làm mất dấu giữ cũ, giữ treo hoặc hai lựa chọn hiệu lực.
- [ ] Thiếu sau xác nhận giữ hồ sơ xử lý còn mở; hàng mua đã giao hoặc đã thu đủ tiền không tự đóng phần quà.
- [ ] Giao quà bù theo chính sách ví dụ không tăng tiền khách trả; thay đổi chi phí không bị âm thầm chuyển thành khoản phải thu.
- [ ] Trả một phần dùng tiền đã trả của dòng, xét lại quyền theo mốc chính sách và không tự trừ giá tham khảo quà.
- [ ] Thông báo thanh toán đến muộn hoặc lặp không tự khôi phục tồn cũ, tạo suất hay giữ mới ngoài kết quả hợp lệ.
- [ ] Số suất tách khỏi số đơn vị phải giao; giao thiếu và sự kiện lặp được đối soát đến từng dòng/số lượng trước khi đóng quyền.

## Kết luận: quản lý lời hứa, không chỉ thêm một SKU giá 0

Một thiết kế quà tặng đáng tin cậy phải giữ được bốn điều cùng lúc:

- **Đúng điều kiện:** biết dòng nào và số tiền nào tạo ra bao nhiêu suất, trên phiên bản giỏ hoặc đơn nào.
- **Đúng lựa chọn:** biết khách đã chọn hoặc ủy quyền gì; hết hàng không mở rộng quyền thay thế của nhà bán.
- **Đúng thực hiện:** giữ tồn có kiểm soát, không xác nhận hai khách cho một món cuối, không nhân quà do gửi lại, không đóng nghĩa vụ khi mới giao hàng mua.
- **Đúng tiền:** quà 0 đồng không tự tạo tiền phải thu hay tiền hoàn theo giá tham khảo; trả một phần dùng cơ sở thanh toán của dòng và chính sách đã áp dụng.

Khi quà hết, câu hỏi không chỉ là “thay món nào?”. Cần trả lời đầy đủ: **quyền nào đang còn hiệu lực, khách đã đồng ý phương án nào, tồn nào bảo đảm được, phần nào còn phải giao và tiền của khách thay đổi thế nào**. Đó là điểm phân biệt giữa một dòng quảng cáo tặng quà và một quy trình thương mại điện tử có thể vận hành, đối soát và nghiệm thu.

## Tài liệu tham khảo

Các nguồn dưới đây để đối chiếu cơ chế nền tảng, không biến bộ quy tắc minh họa thành hành vi mặc định hay kết luận pháp lý. Khi triển khai phải xác nhận đúng phiên bản, cấu hình và chính sách của nhà bán.

1. [Shopify Help Center — Buy X get Y discounts](https://help.shopify.com/en/manual/discounts/discount-types/buy-x-get-y). Tra cứu tách nhóm hàng mua/hàng được giảm, số lượng và giới hạn mỗi đơn; Shopify yêu cầu khách thêm hàng nhận quà vào giỏ, không mặc định tự thêm. Cách tính ngưỡng của nền tảng cần đọc riêng, không chép giả định sau giảm của bài sang cấu hình thật.
2. [commercetools — Cart Discounts, CartDiscountValueGiftLineItem](https://docs.commercetools.com/api/projects/cartDiscounts). Tra cứu biểu diễn dòng quà có tổng tiền 0 và liên kết giảm giá; có giá sản phẩm không đồng nghĩa khách đã trả giá ấy cho dòng quà. Dùng để phân biệt giá tham khảo với tiền phải thu.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn bộ, hoàn một phần, phí giao và nhập lại tồn như các quyết định cần phân biệt. Dùng để rà soát việc trả hàng, hoàn tiền và trạng thái tồn không bị gộp thành một hành động ngầm.
