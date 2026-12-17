# Xác định thời điểm giữ giá khi thêm giỏ, chốt đơn hoặc thu tiền

> **Trọng tâm:** Đặc tả sự kiện, phạm vi và hạn của quyền giữ giá để khách biết bộ tiền nào còn được dùng từ giỏ tới bước trả tiền. **Nguyên tắc cốt lõi:** Tách quyền giá khỏi giữ tồn và kết quả thanh toán; giao dịch đã được nhận giữ căn cứ tiền riêng, kể cả khi báo giá hết hạn, yêu cầu được gửi lại hoặc khách trả một phần.

## Mục tiêu học tập

- Phân biệt giá hiển thị, báo giá có hạn, giá đơn được chấp nhận và kết quả thu tiền.
- Thiết kế hợp đồng giữ giá ở giỏ, lúc nhận đơn hoặc bước trả tiền với phạm vi dòng, lượng, ưu đãi và phí rõ ràng.
- Xác định kết quả tại biên hiệu lực, khi sửa giỏ và khi có yêu cầu gửi lại hoặc tranh lượng cuối.
- Tính tổng phải trả và khoản hoàn từng phần bằng căn cứ giá, phân bổ ưu đãi và chính sách đã chấp nhận.
- Viết tiêu chí nghiệm thu chứng minh giá không bị đổi ngược, tiền không bị thu/hoàn lặp và giao diện không hứa vượt quyền đã có.

## 1. Giữ giá là giữ một cam kết cụ thể

Khách thêm hai chiếc áo vào giỏ lúc 09:55, xem lại giỏ lúc 10:04 và trả tiền lúc 10:12. Trong thời gian đó, cửa hàng có thể đổi bảng giá, chương trình ưu đãi có thể kết thúc và chiếc cuối có thể được người khác mua. Câu hỏi “lấy giá lúc nào?” chưa đủ để quyết định hệ thống phải làm gì. Người phân tích cần chỉ rõ **sự kiện nào tạo quyền dùng giá, giữ những thành phần nào, trong bao lâu, cho lượng nào và điều gì làm quyền đó hết hiệu lực**.

Bài học tập trung vào chính sách giá của thương mại điện tử, không đi vào thiết kế bộ máy thanh toán. Thanh toán và vận chuyển được xét tại những điểm làm thay đổi số phải thu, quyền tiếp tục thực hiện đơn hoặc số tiền phải hoàn. Mọi mức giá, giờ, quy tắc ưu đãi và chính sách hoàn trong bài là dữ kiện của cửa hàng giả định, không phải mặc định của một nền tảng hay kết luận pháp lý.

Một thiết kế đạt yêu cầu phải giúp nhóm phát triển và kiểm thử trả lời được:

- Con số trong giỏ là giá tham khảo hiện tại hay báo giá còn được giữ?
- Đặt hàng đã tạo cam kết giá chưa, hay mới tạo một bản nháp?
- Gửi yêu cầu thanh toán, ghi nhận tiền thành công và hết hạn giữ đơn khác nhau thế nào?
- Khi giá đổi, khách phải xác nhận điều gì trước khi phát sinh cam kết mới?
- Khi hủy hoặc trả một phần, phải dựa vào giá nào của lượng hàng nào?

**Giữ giá không đồng nghĩa giữ tồn.** Một báo giá có thể còn hạn nhưng hàng đã hết. Ngược lại, hàng có thể đang được giữ cho khách nhưng quyền dùng ưu đãi đã hết theo chính sách được công bố. Chỉ khi đặc tả kết nối hai quyền này một cách rõ ràng, hệ thống mới biết nên tiếp tục, báo lại giá hay kết thúc yêu cầu.

## 2. Tách giá hiển thị, báo giá và tiền của giao dịch

### 2.1. Bốn kết quả dễ bị gọi chung là “giá đã chốt”

| Kết quả | Ý nghĩa nghiệp vụ | Chưa tự có nghĩa là |
|---|---|---|
| Giá hiển thị | Con số được trả về cho một lựa chọn bán trong ngữ cảnh đang xem | Cửa hàng cam kết giữ số đó tới lúc thanh toán |
| Báo giá có hạn | Quyền dùng một bộ giá và điều kiện xác định đến một mốc hoặc sự kiện | Đã giữ hàng, đã có đơn được nhận hoặc đã thu tiền |
| Giá đơn được chấp nhận | Các thành phần tiền đã được cửa hàng và khách xác nhận cho lượng hàng cụ thể | Đã nhận đủ tiền hay đã giao hàng |
| Tiền đã thu được ghi nhận | Kết quả nhận tiền được đối chiếu với giao dịch thanh toán | Được phép tính lại giá đơn theo giờ nhận thông báo |

Một giỏ lưu giá cũ để khách thấy thay đổi không nhất thiết là giỏ được giữ giá. Nếu cửa hàng không có chính sách báo giá có hạn, số cũ là dấu vết để so sánh, không phải một quyền mua. Ngược lại, nếu hệ thống thực sự phát hành báo giá, một tác vụ cập nhật giá danh mục không được âm thầm xóa quyền còn hiệu lực đó.

### 2.2. Con số tổng phải có phạm vi

“Giữ tổng 930.000đ” cần được diễn giải thành các thành phần. Giá đơn vị của áo, tiền ưu đãi, phí giao và nguồn thanh toán không phải cùng một loại dữ liệu.

| Thành phần | Câu hỏi cần chốt | Ví dụ về thay đổi làm phải xét lại |
|---|---|---|
| Giá từng biến thể/chào bán | Giữ đơn giá hay giữ tổng tiền của đúng lượng? | Khách chọn cỡ khác hoặc đổi nhà bán |
| Ưu đãi theo dòng | Có giữ quyền dùng và lượng được hưởng không? | Thay số lượng, thay nhóm khách |
| Ưu đãi giỏ | Giữ số giảm, quy tắc tính hay cả điều kiện đã thỏa? | Bỏ dòng khiến giỏ dưới ngưỡng |
| Phí giao | Giữ cho địa chỉ và phương án giao nào? | Đổi địa chỉ, đổi sang giao nhanh |
| Thuế/phụ phí | Bao gồm trong giá hay còn xác định theo ngữ cảnh? | Thay nơi nhận hoặc loại dịch vụ |
| Nguồn thanh toán | Là cách trả số phải trả, hay một ưu đãi giảm giá thực sự? | Chọn nguồn trả khác hoặc mất điều kiện ưu đãi phương thức |

Không gọi một khoản trừ từ số dư trả trước là “giảm giá” chỉ vì khoản cần trả thêm giảm xuống. Quyền hoàn tiền cần biết cả số phải trả của hàng và nguồn tiền đã dùng. Trong các ca tính số ở bài này, chỉ có một nguồn tiền và không có thuế/phụ phí tách riêng để giữ phép đối chiếu rõ ràng.

## 3. Ba mốc giữ giá và những hợp đồng phù hợp

### 3.1. Giữ khi thêm giỏ

Chính sách này có thể hữu ích khi cửa hàng muốn khách có một khoảng thời gian hoàn tất việc mua ở giá đã thấy. Tuy nhiên, sự kiện “thêm giỏ” phải được xác định rõ: nhấn nút trên trình duyệt không đủ; cần kết quả được nguồn có thẩm quyền chấp nhận và trả về mã báo giá cùng hạn dùng.

Cần chọn một trong hai cách, hoặc mô tả rõ cách kết hợp:

1. **Báo giá theo từng dòng/lượng:** Mỗi dòng có giá và hạn riêng. Giỏ có thể chứa các quyền giữ giá hết hạn khác nhau. Thêm dòng mới không tự kéo dài dòng cũ.
2. **Báo giá theo phiên bản giỏ:** Một báo giá bao trùm đúng danh sách dòng, lượng và điều kiện. Đổi giỏ tạo phiên bản mới; báo giá cũ không được dùng cho nội dung mới.

Nếu giỏ có ưu đãi theo tổng giá trị, giữ giá từng dòng không tự trả lời được quyền dùng ưu đãi giỏ. Cửa hàng phải quy định phần nào giữ riêng, phần nào tính lại. Không thể vừa hứa giữ toàn bộ tổng tiền, vừa âm thầm loại mã giảm do chương trình hiện tại đã đổi.

Những ràng buộc cần bàn giao gồm hạn báo giá, số lần gia hạn, điều kiện đổi lượng, quyền của khách chưa đăng nhập và cách xử lý giỏ trên hai thiết bị. Đây là chính sách của quyền giá, không phải lý do để bỏ kiểm tra quyền mua, tồn và phạm vi giao tại điểm nhận đơn.

### 3.2. Giữ khi chốt đơn

Giỏ được tính lại theo ngữ cảnh hiện hành trước khi khách xác nhận. Khi nguồn có thẩm quyền chấp nhận yêu cầu đặt hàng, đơn lưu bộ tiền đã chốt và căn cứ áp dụng. Đây là lựa chọn dễ giải thích nếu cửa hàng muốn giỏ linh hoạt nhưng giữ ổn định nghĩa vụ tiền sau khi đã nhận đơn.

“Chốt đơn” không nên chỉ là nhấn nút, tạo số nháp hoặc gửi email. Cần đặt tên cho một kết quả quan sát được, chẳng hạn **ĐƠN_ĐÃ_CHẤP_NHẬN**. Sự kiện đó kết nối:

- Đúng phiên bản giỏ và lựa chọn bán.
- Giá, ưu đãi và phí mà khách vừa đồng ý.
- Kết quả kiểm tra điều kiện bán.
- Lượng giữ/phân bổ tồn theo chính sách.
- Hạn hoàn tất thanh toán nếu đơn chưa trả tiền.

Một đơn đã được nhận nhưng tiền chưa về không được coi như một giỏ tự do tính lại. Nếu chính sách cho phép hết hạn hủy đơn, phải thực hiện chuyển trạng thái hết hạn một cách rõ ràng. Không sửa số phải thu của chính đơn đó chỉ vì bảng giá mới bắt đầu.

### 3.3. Giữ tại bước thu tiền

Tên gọi này thường che giấu hai cách hiểu rất khác nhau:

- **Chốt giá trước khi chấp nhận chỉ thị thanh toán:** Hệ thống làm mới báo giá ở màn trả tiền, nhận xác nhận của khách, kiểm tra quyền mua và giữ lượng cần thiết rồi tạo giao dịch thanh toán theo đúng số tiền đó.
- **Chờ có thông báo tiền thành công mới chọn giá:** Cách này để kết quả xử lý tiền quyết định lại số phải thu sau khi một khoản tiền đã được gửi đi. Nếu số tiền đã chuyển khác giá vừa tính, hệ thống có thể phát sinh đòi thêm hoặc hoàn chênh ngoài ý định của khách.

Bài này dùng cách thứ nhất khi minh họa “giữ ở bước thu tiền”. **Không dùng giờ nhận thông báo tiền làm giờ chọn giá cho một giao dịch đã được phát lệnh.** Sau khi số tiền của lần thanh toán được xác nhận, một thông báo đến muộn chỉ cập nhật sự thật về tiền và quyền tiếp tục theo trạng thái đơn; nó không tạo một cơ hội định giá mới.

Nếu hệ thống có bước tạm giữ hạn mức hoặc xác nhận khả năng trả tiền trước thu thực tế, người phân tích vẫn phải tách chúng khỏi quyền giá. Không mặc nhiên xem một dấu hiệu thanh toán thành công ở giao diện là bằng chứng đã thu, hoặc mặc nhiên cho rằng một giao dịch đang xử lý có thể bị sửa số tiền.

### 3.4. So sánh theo hệ quả cho khách

| Mốc | Khách có thể kỳ vọng điều gì nếu hợp đồng đúng? | Chi phí/rủi ro nghiệp vụ cần kiểm soát |
|---|---|---|
| Thêm giỏ có báo giá | Có thời gian hoàn tất theo báo giá trong phạm vi đã nêu | Giữ quyền giá cho giỏ bỏ quên; báo giá bị tái dùng sai lượng; ưu đãi giỏ phức tạp |
| Chấp nhận đơn | Trước đặt có thể đổi; sau nhận đơn số phải trả ổn định theo hợp đồng | Cần xử lý đơn chưa trả tiền, hết hạn và tiền đến muộn rõ ràng |
| Xác nhận ở bước trả tiền | Giá dự kiến có thể đổi đến ngay trước thanh toán, nhưng khách được xem lại | Khách dễ bất ngờ nếu màn đặt hàng đã nói như giá được giữ; phải tách bản nháp khỏi đơn nhận thật |

Không có lựa chọn tốt nhất cho mọi cửa hàng. Điều quan trọng là lời hứa trên giao diện, sự kiện có thẩm quyền và số tiền đi vào giao dịch phải cùng mô tả một chính sách.

## 4. Mô hình thông tin của quyền giữ giá

Một quyền giữ giá cần đủ dữ liệu để quyết định mà không suy lại từ giao diện hiện tại.

| Nhóm thông tin | Nội dung tối thiểu | Lỗi tránh được |
|---|---|---|
| Định danh | Mã báo giá, phiên bản, trạng thái | Dùng nhầm báo giá cũ hoặc xử lý lặp thành hai quyền |
| Chủ thể và ngữ cảnh | Khách/phiên được phép dùng, kênh, tiền tệ, địa chỉ hoặc vùng giao liên quan | Chuyển giá nhóm riêng cho người không đủ quyền |
| Phạm vi hàng | Biến thể, chào bán, nhà bán, đơn vị, lượng | Dùng giá của một chiếc cho lượng tăng thêm hoặc nhà bán khác |
| Phạm vi tiền | Đơn giá, giảm theo dòng, phân bổ giảm giỏ, phí, tổng phải trả | Chỉ giữ tổng rồi không tính được tiền từng phần |
| Căn cứ | Phiên bản giá, quy tắc ưu đãi, bằng chứng điều kiện đã dùng | Không giải thích được vì sao khách được hưởng mức đó |
| Hiệu lực | Mốc bắt đầu/kết thúc, múi giờ, điểm xét hạn | Trình duyệt và máy chủ hiểu dấu bằng khác nhau |
| Điều kiện làm mất hiệu lực | Thay lượng, địa chỉ, nhóm khách, phương án giao theo chính sách | Một sửa đổi nhỏ kéo theo tái định giá không được giải thích |
| Sử dụng và liên kết | Chưa dùng/đã đổi thành đơn/đã hết hạn, đơn và lần thanh toán liên quan | Dùng một báo giá nhiều lần hoặc phục hồi báo giá đã tiêu dùng |
| Chống lặp | Mã ý định, nội dung tương ứng, kết quả đã chấp nhận | Gửi lại tạo đơn hoặc khoản thu mới |

Báo giá có thể chỉ giữ đơn giá, không giữ ưu đãi; cũng có thể giữ cả bộ tiền. Cả hai đều có thể được mô hình hóa, nhưng tên trường phải nói được điều đó. Một trường `locked=true` không đủ mô tả giới hạn của cam kết.

Sau khi báo giá được dùng để tạo đơn đã chấp nhận, dữ liệu tiền của đơn phải được bảo toàn như một ảnh chụp giao dịch. Báo giá gốc có thể hết hạn sau đó; hết hạn ấy không tự xóa cam kết đã chuyển vào đơn.

## 5. Hạn giữ giá và thứ tự quyết định

### 5.1. Quy định dấu bằng và điểm xét

Giả sử báo giá Q1 có hiệu lực từ 09:55 đến trước 10:05, theo giờ cửa hàng UTC+07:00 trong ngày giao dịch giả định. Viết rõ khoảng **[09:55, 10:05)**: tại đúng 10:05 thì Q1 không còn dùng cho một lần chấp nhận mới.

Cần chốt hạn được kiểm tại đâu. Trong chính sách minh họa, hạn được xét tại **điểm nguồn có thẩm quyền chấp nhận quyền dùng Q1**, không phải lúc khách bấm nút, không phải lúc yêu cầu vào một máy trung gian và không phải lúc email xác nhận đến. Nếu yêu cầu vào trước hạn nhưng chỉ được xét sau hạn, nó phải nhận kết quả theo quy tắc điểm xét đã công bố.

Cửa hàng có thể chọn một cơ chế khác để ghi nhận việc đến đúng hạn. Nếu vậy, sự kiện ghi nhận đó phải có bằng chứng và quy tắc xử lý hàng đợi, không thể suy từ đồng hồ của thiết bị khách.

### 5.2. Hạn giá, hạn tồn và hạn thanh toán là ba mốc

| Quyền/mốc | Ví dụ | Khi hết hạn |
|---|---|---|
| Báo giá giỏ | Q1 dùng trước 10:05 | Không nhận giao dịch mới bằng Q1; có thể phát báo giá mới |
| Giữ tồn của đơn | Đơn được nhận 10:04, giữ đến trước 10:19 | Xử lý hết hạn đơn/giữ theo chính sách, không tự thu thêm vì giá mới |
| Hoàn tất thanh toán | Cùng đơn yêu cầu hoàn tất trước 10:19 | Cần kết quả rõ cho tiền đến sát hạn hoặc sau hủy |

Hạn tồn và hạn thanh toán có thể bằng nhau theo chính sách mẫu, nhưng vẫn là hai khái niệm. Đơn đã trả đủ trong hạn và được chuyển sang thực hiện không bị tác vụ quét “giữ tạm hết hạn” hủy lại chỉ vì mốc 10:19 đã qua.

### 5.3. Gia hạn là quyền mới, không phải sửa đồng hồ cũ

Nếu cho gia hạn, cần xác định ai được gia hạn, tối đa bao nhiêu, còn giữ bộ tiền cũ hay phát báo giá mới và có cần kiểm lại tồn/ưu đãi. Gửi lại yêu cầu do mạng lỗi không phải sự kiện gia hạn.

Một kết quả hết hạn không nên được đảo bằng thông báo cũ đến muộn. Các quyết định hết hạn, nhận đơn và nhận tiền cần có thứ tự có thẩm quyền và tham chiếu để phân xử, kể cả khi các tác vụ không chạy cùng một lúc.

## 6. Đổi giỏ không có cùng ý nghĩa với sửa đơn đã nhận

### 6.1. Bảng ảnh hưởng của thay đổi

| Thay đổi | Trước khi nhận đơn | Sau khi nhận đơn |
|---|---|---|
| Tăng lượng cùng biến thể | Xét quyền giá của lượng tăng; có thể phát báo giá mới cho cả giỏ | Là yêu cầu sửa giao dịch; không tự mở rộng cam kết cũ |
| Giảm lượng/bỏ dòng | Xét lại ngưỡng, ưu đãi và phí của giỏ mới theo hợp đồng | Là hủy/sửa một phần với chính sách riêng, lưu dấu vết tiền gốc |
| Đổi biến thể/nhà bán | Đề xuất bán khác, không tự kế thừa báo giá cũ | Không coi là cùng dòng chỉ vì tên sản phẩm giống nhau |
| Đổi địa chỉ/phương án giao | Kiểm lại khả năng giao và phần tiền bị ảnh hưởng | Xác định sửa đơn có được phép không, phần phí nào thay đổi và ai xác nhận |
| Khách đổi nhóm hoặc đăng nhập | Xét lại quyền dùng giá theo điều kiện của báo giá | Không tự định giá lại phần đã chấp nhận nếu chính sách không tạo giao dịch sửa |
| Giá danh mục thay đổi | Tùy quyền báo giá còn hiệu lực hay không | Không sửa tiền gốc chỉ do bảng giá hiện tại đổi |

Một chính sách có thể giữ đơn giá cũ cho lượng đã báo giá và dùng giá mới cho lượng tăng. Khi đó phải có cách biểu diễn hai phần có căn cứ giá khác nhau, dù cùng biến thể. Không gộp chúng rồi làm mất thông tin cần tính hoàn. Nếu hệ thống chỉ hỗ trợ một đơn giá cho mỗi dòng, đây là giới hạn phải đưa vào quyết định chính sách hoặc quy tắc tách dòng, không phải lý do tự lấy giá trung bình không công bố.

### 6.2. Khi cần xác nhận lại

Phản hồi tính lại nên trình bày dòng nào đổi, lý do, tiền ưu đãi/phí đổi ra sao và tổng mới. Khách cần có khả năng tiếp tục với báo giá mới hoặc quay lại giỏ. Không tạo đơn ở tổng mới chỉ vì khách từng xác nhận tổng cũ.

Ngay cả khi tổng giảm, cửa hàng cần quy định kết quả giảm giá được tự áp hay phải xem lại; không dùng phép giảm tổng để che đổi nhà bán, giảm lượng hoặc đổi biến thể. “Không thu quá số cũ” không đồng nghĩa “được phép thay mọi điều kiện còn lại”.

## 7. Sản phẩm mẫu: một giỏ đi qua ba mốc giá

### 7.1. Dữ kiện độc lập cho ba phương án

Cửa hàng Mây bán hai biến thể A và B, cùng nhà bán, cùng tiền tệ VND. Giỏ gồm **hai A và một B**. Khách đủ quyền dùng mã M10: giảm 10% tiền hàng của giỏ từ 900.000đ, tối đa 120.000đ; giảm được phân bổ theo giá trị hàng từng dòng. Mã có hiệu lực từ 09:00 đến trước 11:00 và được phép dùng cho các món trong giỏ. Phí giao cố định 30.000đ cho địa chỉ đang chọn; không có thuế/phí tách riêng, điểm thưởng hay nguồn trả khác.

Các mức giá dưới đây áp dụng tại nguồn có thẩm quyền. Tất cả giờ cùng ngày giao dịch giả định, UTC+07:00.

| Khoảng hiệu lực | Phiên bản | Đơn giá A | Đơn giá B | Tiền hàng 2 A + 1 B | Giảm M10 | Tiền hàng sau giảm | Tổng kèm giao |
|---|---|---:|---:|---:|---:|---:|---:|
| Trước 10:00 | V1 | 300.000đ | 400.000đ | 1.000.000đ | 100.000đ | 900.000đ | 930.000đ |
| Từ 10:00 đến trước 10:10 | V2 | 330.000đ | 440.000đ | 1.100.000đ | 110.000đ | 990.000đ | 1.020.000đ |
| Từ 10:10 trở đi | V3 | 360.000đ | 480.000đ | 1.200.000đ | 120.000đ | 1.080.000đ | 1.110.000đ |

Ba phương án dưới đây là **ba nhánh độc lập**, không phải ba đơn của cùng khách cộng dồn. Mỗi nhánh giả định đủ hai A và một B tại điểm nhận giao dịch, trừ các ngoại lệ được nêu riêng. 09:55 khách thêm giỏ, 10:04 yêu cầu tiếp tục đặt, 10:12 mở thao tác trả tiền. Các lần chấp nhận và kết quả tiền được mô tả riêng, không dùng giờ mở màn hình thay kết quả có thẩm quyền.

### 7.2. Phương án G: giữ ở giỏ bằng một báo giá toàn giỏ

Lúc 09:55, nguồn có thẩm quyền phát Q1 cho đúng phiên bản giỏ, địa chỉ và phương án giao, giữ cả bộ tiền V1, quyền M10 và phí 30.000đ đến trước 10:05. Q1 chưa giữ tồn. Mọi sửa nội dung giỏ trong ca này làm Q1 không còn áp dụng cho phiên bản mới.

Lúc 10:04, yêu cầu R1 dùng Q1 được xét hợp lệ và đơn O1 được chấp nhận, giữ đủ hàng đến trước 10:19. **Tổng đã nhận là 930.000đ**, không lấy V2. Q1 được đánh dấu đã chuyển thành O1, không dùng tiếp cho một đơn khác.

Lúc 10:12, khách trả tiền cho O1; kết quả nhận đủ 930.000đ được ghi lúc 10:13, trong hạn. V3 đang áp dụng cho đơn mới nhưng không đổi tiền của O1. Sau ghi nhận đủ tiền, giữ tạm được chuyển sang lượng phân bổ cho thực hiện; tác vụ 10:19 không hủy O1 như đơn chưa trả tiền.

Nếu khách chỉ đặt lúc đúng 10:05, Q1 không còn dùng để nhận đơn mới. Hệ thống trình báo giá V2 là 1.020.000đ và chờ xác nhận mới; không tạo đơn thay khách. Nếu lúc 10:04 hàng đã hết, Q1 còn hạn cũng không tạo quyền có hàng: phản hồi phải nêu không thể nhận đủ lượng, không tự đổi sang nhà bán khác để giữ con số 930.000đ.

### 7.3. Phương án D: chỉ giữ khi chấp nhận đơn

09:55 giỏ hiện 930.000đ nhưng ghi rõ sẽ kiểm tra lại trước xác nhận; không có quyền Q1. Lúc 10:04, nguồn giá hiện hành là V2, tổng mới 1.020.000đ. Cửa hàng trình thay đổi để khách xem và xác nhận. Giả sử khách xác nhận và yêu cầu R2 được chấp nhận lúc 10:04:30, vẫn trong V2, đủ hàng.

O2 lưu **1.020.000đ**, trong đó A thực trả tổng 594.000đ, B thực trả 396.000đ, giao 30.000đ. Hàng được giữ đến trước 10:19:30 theo chính sách 15 phút từ lúc nhận. 10:12 khách bắt đầu trả tiền, 10:13 nhận đủ 1.020.000đ. V3 không thay thế giá V2 của O2.

Nếu cửa hàng không ghi nhận một sự kiện khách đồng ý tổng mới, việc nhấn Đặt ở giỏ 930.000đ không đủ bằng chứng để thu 1.020.000đ. Nếu giá lại đổi trước khi yêu cầu được nhận, phải giải quyết theo hợp đồng báo giá vừa xác nhận và hạn dùng của nó, không mặc nhiên cho mọi bước chuẩn bị là đã chốt.

### 7.4. Phương án T: kiểm tra và chốt ở bước trả tiền

09:55 hiển thị 930.000đ; 10:04 tạo bản nháp D3 với dự kiến 1.020.000đ, chưa nhận đơn, chưa giữ giá và chưa giữ tồn. Giao diện không được gọi D3 là đơn được cam kết giao ở giá đó.

10:12 khách mở trả tiền, nguồn hiện hành là V3. Hệ thống trình **1.110.000đ**, nói rõ tăng 90.000đ so với dự kiến D3 và chờ khách đồng ý. Giả sử 10:13 khách xác nhận báo giá mới Q3 còn hiệu lực trong thời gian kiểm tra; nguồn có thẩm quyền xác nhận đủ hàng, giữ lượng và nhận giao dịch O3 theo đúng Q3. Sau đó chỉ thị thanh toán được tạo cho 1.110.000đ; kết quả nhận đủ đến 10:14.

Giá O3 được xác lập ở bước chấp nhận giao dịch trả tiền với Q3, **không được đợi đến 10:14 rồi tính thêm lần nữa**. Nếu khách không đồng ý 1.110.000đ, kết quả là chưa mua, không phải khoản nợ 90.000đ. Nếu chỉ thị đã gửi mà kết quả chưa rõ, xử lý theo trạng thái đang xác minh; không tạo một lần thu mới với giá hiện tại.

### 7.5. So sánh đầu ra và dấu vết cần đọc được

| Nhánh độc lập | Sự kiện tạo cam kết giá | Bộ giá | Tổng đã chấp nhận | Bằng chứng trọng tâm |
|---|---|---|---:|---|
| G | Q1 được dùng hợp lệ để nhận O1 lúc 10:04 | V1 theo quyền còn hạn | 930.000đ | Q1, nội dung giỏ, hạn, R1, O1 và việc Q1 đã dùng |
| D | Khách đồng ý tổng mới, R2 được nhận lúc 10:04:30 | V2 | 1.020.000đ | Thay đổi 930.000đ → 1.020.000đ, xác nhận mới, giá đơn |
| T | Q3 được xác nhận và O3 được nhận ở bước trả tiền lúc 10:13 | V3 | 1.110.000đ | D3 chỉ là dự kiến, Q3, xác nhận mới, lượng giữ và chỉ thị tiền |

Cùng một giỏ và bảng giá có thể dẫn tới ba số đúng khác nhau vì ba hợp đồng khác nhau. Kiểm thử không chỉ so tổng; phải xác nhận số đó xuất phát từ quyền giá nào và được khách đồng ý tại sự kiện nào.

### 7.6. Bộ quy tắc bàn giao đầu-cuối cho nhánh G

Bảng sau dùng đúng dữ kiện nhánh G, nối từ báo giá tới một A được trả sau giao. Mỗi phép thử có thể dựng lại từ tiền điều kiện; không cộng nhánh hết hạn vào nhánh đã trả đủ. RF1 là mã nghĩa vụ hoàn một A của O1, không phải khoản hoàn bổ sung ngoài mục 9.1.

| Quy tắc | Cho trước | Khi | Kết quả và bằng chứng phải có |
|---|---|---|---|
| KG-01 — Phát quyền | Giỏ phiên bản G1 có hai A và một B; đúng khách, địa chỉ, M10 hợp lệ lúc 09:55 | Phát Q1 giữ trọn bộ tiền tới trước 10:05 | Q1 lưu V1, A 600.000đ trước giảm/540.000đ sau giảm, B 400.000đ/360.000đ, giao 30.000đ, tổng 930.000đ; chưa có lượng tồn bị giữ chỉ do phát Q1 |
| KG-02 — Chấp nhận | Q1 khớp G1 và còn quyền dùng tại 10:04; đủ điều kiện bán và lượng | Nhận R1 có xác nhận bộ tiền Q1 | Tạo đúng O1 tổng 930.000đ, giữ hai A/một B tới trước 10:19; đánh dấu Q1 đã dùng cho O1; lưu xác nhận, căn cứ tiền và lượng |
| KG-03 — Gửi lại | R1 đã tạo O1; Q1 đã dùng và đồng hồ sang 10:06 | Nhận lại đúng R1/cùng nội dung | Trả O1 với trạng thái hiện tại và tổng cũ; không tạo đơn, giữ tồn, gia hạn hoặc chỉ thị thu thứ hai; đổi nội dung với R1 thì báo xung đột |
| KG-04 — Hoàn tất tiền | O1 còn quyền thanh toán; chỉ thị gắn O1 là 930.000đ | Nguồn có thẩm quyền ghi đủ tiền lúc 10:13 | Ghi một khoản thu 930.000đ, chuyển lượng giữ sang phân bổ thực hiện; tác vụ 10:19 không hủy lại O1; V3 không được sửa tổng hoặc tạo khoản đòi chênh |
| KG-05 — Trả đúng phần | O1 đã giao đủ; chấp thuận trả một A theo chính sách mục 9.1, chưa hoàn trước đó | Lập RF1 cho đúng dòng A và lượng một | Một nghĩa vụ 270.000đ, phần giữ gồm một A 270.000đ, B 360.000đ và giao 30.000đ; trạng thái chưa được gọi đã hoàn khi mới gửi yêu cầu |
| KG-06 — Kết quả hoàn | RF1 đang chờ và nhận xác nhận thành công 270.000đ | Ghi kết quả, rồi nhận lại cùng thông báo | Hoàn lũy kế một lần 270.000đ, tổng giữ 660.000đ; đối chiếu 270.000đ + 660.000đ = 930.000đ; lượng trả và nghĩa vụ không bị nhân đôi |

### 7.7. Vì sao chọn thiết kế này và xử lý ngoại lệ?

1. **Quyền có phạm vi thay cho cờ khóa:** Q1 gắn G1 và các thành phần tiền nên việc tăng lượng hay đổi địa chỉ có thể kiểm tra được. Nếu chỉ lưu tổng 930.000đ, không thể chứng minh phần thay đổi còn thuộc lời hứa cũ hay không.
2. **Tiêu dùng báo giá và xử lý lặp là hai việc:** Q1 không tạo đơn mới sau khi đã dùng, nhưng R1 vẫn tìm lại được O1. Nhờ vậy, chặn tái dùng quyền không làm khách bị từ chối sai khi chỉ gửi lại vì mất phản hồi.
3. **Chốt giá trước chỉ thị thu:** O1 và chỉ thị cùng 930.000đ tránh việc tiền đã chuyển rồi mới chọn V3. Hệ thống xử lý tiền đến muộn theo trạng thái và thứ tự có thẩm quyền, không chữa bằng cách nâng số phải trả.
4. **Lưu phân bổ ngay ở giao dịch:** A được hoàn 270.000đ từ phần thực trả, không lấy giá hiện hành hoặc tính lại ngưỡng mã. Bằng chứng ở cấp dòng/lượng giữ được phép đối chiếu khi lần lượt trả nhiều phần.

**Ngoại lệ cần nghiệm thu:** Tại đúng 10:05, một ý định mới dùng Q1 không được nhận theo V1; trình V2 1.020.000đ và chờ đồng ý. Đây không phải nhánh gửi lại R1 đã thành công. Nếu Q1 vẫn còn hạn nhưng thiếu một A tại 10:04, chính sách nguyên giỏ không nhận O1 và không phát chỉ thị thu; mọi giữ tạm của lần thử phải được kết thúc. Nếu O1 đã hủy lúc 10:19 rồi mới có tiền thực đến, dùng nhánh tiền đến muộn ở mục 8.3, không ghép nó với KG-04 đã trả đủ trong hạn.

## 8. Hết hạn, tranh chiếc cuối và yêu cầu gửi lại

### 8.1. Tranh tồn không được phá quyền giá

Nhánh ngoại lệ của phương án G: chỉ còn một A, trong khi hai khách đều có báo giá Q riêng còn hạn để mua một A. Mỗi báo giá giữ quyền giá, không giữ tồn. Khi cùng đặt, nguồn quyết định chỉ được chấp nhận tổng lượng A không vượt một. Khách thắng có đơn ở giá báo hợp lệ; khách còn lại không có thêm đơn được cam kết và không bị thu vì kết quả thua.

Nếu việc nhận giỏ là nguyên giỏ, thất bại ở A phải kết thúc các giữ tạm cho B của lần thử, không để B bị treo vô thời hạn. Nếu cho mua phần còn lại, phải trình một giỏ mới với giá, ưu đãi và phí tương ứng. Không bỏ A rồi tự thu tiền B ở tổng khác.

Giá vừa hết hạn và tồn vừa có người giữ là hai lý do khác nhau. Thứ tự giải thích có thể được quy định để khách hiểu, nhưng không được vì chọn thông báo “giá đã đổi” mà bỏ qua kiểm tra tồn hoặc ngược lại.

### 8.2. Một ý định mua, một kết quả có thẩm quyền

R1 đã tạo O1 theo Q1 trước hạn. Khách không thấy phản hồi nên gửi lại R1 lúc 10:06, khi Q1 đã hết hạn. Nếu cùng định danh và cùng nội dung, hệ thống trả về kết quả O1 cùng trạng thái hiện tại; không báo giá mới cho ý định đã được nhận, không tạo O1 thứ hai, không kéo dài hạn giữ và không thu thêm.

Nếu cùng mã R1 nhưng đổi lượng từ hai A thành ba A, đó là nội dung xung đột. Không coi lượng tăng là một phần của quyền cũ. Phản hồi cần hướng khách sang một yêu cầu thay đổi/mua mới theo chính sách, không âm thầm gắn thêm vào O1.

Nếu lần đầu chưa có kết quả có thẩm quyền hoặc kết quả đang xác minh, cần tìm lại kết quả theo mã ý định trước khi quyết định thử mới. Việc hệ thống trung gian hết thời gian chờ không chứng minh nguồn chính chưa nhận đơn.

### 8.3. Tiền đến muộn

Giả sử O1 chưa được xác nhận trả đủ đến 10:19. Tại 10:19, quyết định hết hạn đã hủy O1 và giải phóng lượng giữ. 10:20 có bằng chứng một khoản tiền 930.000đ liên quan O1 đã được nhận. Chính sách mẫu không tự phục hồi đơn; bộ phận xử lý ghi tiền đến muộn, lập nghĩa vụ hoàn đủ 930.000đ theo cùng giao dịch và theo dõi tới kết quả. Không lấy V3 để đòi thêm 180.000đ rồi ép phục hồi O1.

Nếu kết quả nhận tiền thực tế được nguồn có thẩm quyền ghi nhận trước quyết định hết hạn, chỉ thông báo tới thành phần khác sau 10:19, thứ tự xử lý có thể dẫn tới O1 được tiếp tục. Cần phân biệt **thời điểm sự thật được xác lập** với **thời điểm một nơi nhận thông báo**; nguồn đối soát và quy tắc phân xử phải được đặc tả. Không kết luận chỉ từ giờ một màn hình đổi nhãn.

## 9. Hủy hoặc trả một phần: giữ căn cứ giá của đúng giao dịch

### 9.1. Đối chiếu nhánh G sau khi đã giao

Dùng riêng O1 của phương án G: đã thu 930.000đ, giao đủ hai A và một B. Giảm M10 100.000đ được phân bổ 60.000đ cho dòng hai A và 40.000đ cho B. A thực trả 540.000đ cho hai chiếc, tức 270.000đ mỗi chiếc; B thực trả 360.000đ. Phí giao 30.000đ không hoàn trong chính sách trả hàng mẫu này. Cửa hàng bảo lưu ưu đãi của phần khách giữ sau trả, không xét lại ngưỡng 900.000đ.

Khách được chấp thuận trả **một A**, chưa có khoản hoàn trước đó:

| Đại lượng | Giá trị |
|---|---:|
| Thực trả của lượng A được trả | 270.000đ |
| Nghĩa vụ hoàn tiền hàng | 270.000đ |
| Một A giữ lại | 270.000đ |
| B giữ lại | 360.000đ |
| Phí giao giữ lại | 30.000đ |
| Tổng giữ lại sau hoàn | 660.000đ |
| Hoàn + giữ | 270.000đ + 660.000đ = 930.000đ |

Không hoàn 300.000đ vì đó là giá bán trước ưu đãi; không hoàn 360.000đ vì đó là đơn giá A hiện hành V3 trước giảm; không tính lại giỏ một A + một B theo giá mới. Khoản hoàn gắn với O1, dòng A, lượng một và phân bổ gốc.

Lập yêu cầu hoàn chưa có nghĩa đã hoàn. Khi có kết quả thành công 270.000đ, hệ thống ghi hoàn lũy kế tương ứng. Thông báo thành công gửi lại không tạo thêm 270.000đ. Nếu kết quả chưa rõ, cần đối soát cùng tham chiếu, không tạo khoản hoàn độc lập cho cùng nghĩa vụ chỉ vì đã chờ lâu.

### 9.2. Vì sao bỏ dòng trước chốt cho kết quả khác?

Nhánh độc lập: giỏ V1 chưa được nhận đơn và khách bỏ B. Giỏ còn hai A, tiền hàng 600.000đ, dưới ngưỡng M10 900.000đ nên không được giảm; tổng với giao 30.000đ là **630.000đ** nếu đúng thời điểm còn dùng V1 và không có quyền giữ ưu đãi cho phiên bản giỏ mới. Cần khách xác nhận tổng của giỏ mới.

Con số này không mâu thuẫn với việc O1 trả B được hoàn 360.000đ và giữ hai A thực trả 540.000đ cộng phí giao 30.000đ. Một bên là tính lại giỏ chưa cam kết; bên kia là xử lý quyền của giao dịch đã chấp nhận theo chính sách bảo lưu ưu đãi. Người phân tích phải ghi chính sách ở từng giai đoạn, không dùng một hàm “tính lại tổng hiện tại” cho cả hai.

### 9.3. Hủy trước giao cần quyết định phí riêng

Nếu một dòng không giao được, khoản phải hoàn có thể gồm tiền hàng và phần phí liên quan theo chính sách hủy được phê duyệt. Không sao chép giả định “phí giao không hoàn khi khách trả hàng sau giao” sang ca cửa hàng hủy trước giao. Cần nêu đủ lý do hủy, phần đã thực hiện, phí đã thu và quyền của phần đơn còn lại trước khi tính.

Trong mọi trường hợp, lưu tiền gốc không có nghĩa bỏ qua các điều chỉnh hợp lệ sau mua. Nghĩa vụ bồi hoàn hoặc điều chỉnh được duyệt cần có chứng từ và tham chiếu riêng; không sửa ngược nguồn giá gốc để làm cho tổng mới trông như đã tồn tại từ đầu.

## 10. Sơ đồ quyết định từ báo giá tới tiền của đơn

Sơ đồ minh họa một hợp đồng chấp nhận đơn dùng báo giá có hạn. Giữ giá có thể được phát ở giỏ hoặc ngay trước bước trả tiền, nhưng đường kiểm tra quyền, tồn và xác nhận phải rõ ràng.

```mermaid
flowchart TD
    A["Nhận mã ý định và phiên bản giỏ"] --> B{"Đã có kết quả cùng nội dung?"}
    B -->|"Có"| C["Trả kết quả cũ và trạng thái hiện tại; không gia hạn"]
    B -->|"Mã cũ khác nội dung"| D["Báo xung đột; không tạo cam kết mới"]
    B -->|"Chưa"| E{"Báo giá còn quyền dùng tại điểm xét?"}
    E -->|"Không"| F["Tính báo giá mới và chờ khách xác nhận"]
    F --> E
    E -->|"Có"| G{"Điều kiện bán và lượng giữ đều đạt?"}
    G -->|"Không"| H["Không nhận đơn; xử lý giữ tạm và thông báo"]
    G -->|"Có"| I["Nhận đơn; lưu tiền gốc; tiêu dùng quyền báo giá"]
    I --> J["Phát chỉ thị thanh toán theo số tiền đã chốt"]
    J --> K{"Kết quả tiền và thứ tự hết hạn?"}
    K -->|"Tiền hợp lệ trước kết thúc quyền"| L["Ghi đã thu; chuyển sang thực hiện"]
    K -->|"Chưa rõ"| M["Xác minh cùng tham chiếu; không thu mới"]
    K -->|"Tiền sau quyết định hủy"| N["Không tự phục hồi; xử lý nghĩa vụ tiền đến muộn"]
    L --> O["Hủy hoặc trả được chấp thuận: tính từ lượng và tiền gốc"]
```

Một lần kiểm tra tồn đơn giản rồi mới ghi giữ ở bước khác không đủ chứng minh không bán vượt. Điều kiện “lượng giữ đều đạt” ở đây là **kết quả chấp nhận có kiểm soát cạnh tranh**, không phải một ảnh chụp tồn trước đó. Tương tự, phát chỉ thị thanh toán không đảm bảo bên ngoài hoàn tất; kết quả cần được nhận và đối soát theo định danh giao dịch.

## 11. Tiêu chí nghiệm thu theo kết quả quan sát được

| Mã | Cho trước | Khi | Kết quả bắt buộc |
|---|---|---|---|
| GG-01 | Phương án G, Q1 đầy đủ và còn hạn | R1 được nhận lúc 10:04 | O1 tổng 930.000đ, có đúng dòng/lượng và căn cứ V1 |
| GG-02 | Q1 kết thúc trước 10:05 | Yêu cầu mới được xét đúng 10:05 | Không nhận theo Q1; trình V2 1.020.000đ, chưa tạo đơn mới |
| GG-03 | Q1 còn hạn nhưng chỉ có một A, giỏ cần hai | Thử đặt nguyên giỏ | Không nhận thiếu lượng; không thu, không để giữ B treo |
| GG-04 | Phương án D, giỏ cũ 930.000đ | Nguồn trả V2 và khách chưa xác nhận lại | Chưa được thu hay nhận đơn ở 1.020.000đ |
| GG-05 | Khách đã đồng ý V2, R2 được nhận | V3 bắt đầu trước lúc trả tiền | O2 vẫn 1.020.000đ trong quyền thanh toán đã quy định |
| GG-06 | Phương án T chỉ có D3 dự kiến | 10:12 mở bước trả tiền | Trình 1.110.000đ và chờ đồng ý; D3 không được hiện như đơn đã cam kết |
| GG-07 | Q3 đã được đồng ý, chỉ thị thu 1.110.000đ đã nhận | Giá hiện hành lại đổi trước thông báo tiền | Đối chiếu tiền theo chỉ thị và O3, không chọn lại giá |
| GG-08 | R1 đã tạo O1 trước hạn | Gửi lại R1 cùng nội dung lúc 10:06 | Trả O1, không nhân đôi đơn/giữ/thu và không gia hạn |
| GG-09 | R1 đã có kết quả cho hai A | Dùng R1 với ba A | Phát hiện xung đột; không nhận lượng tăng theo Q1 |
| GG-10 | Báo giá gắn phiên bản giỏ cũ | Khách bỏ B trước nhận đơn | Tạo kết quả giá cho giỏ mới theo hợp đồng; không giữ nhầm giảm giỏ cũ |
| GG-11 | Đổi địa chỉ làm phí hoặc khả năng giao đổi | Khách tiếp tục | Xét lại đúng phạm vi, trình phần tiền thay đổi và yêu cầu xác nhận cần thiết |
| GG-12 | Hai khách có báo giá còn hạn, chỉ một A | Cùng mua một A | Chỉ tối đa một A được chấp nhận; báo giá không biến thành giữ tồn kép |
| GG-13 | O1 được trả đủ và chuyển thực hiện trước 10:19 | Tác vụ hết hạn giữ tạm chạy | Không hủy O1 hay giải phóng hàng đã phân bổ cho thực hiện |
| GG-14 | Quyết định hủy O1 đã có hiệu lực trước nhận tiền | Tiền 930.000đ được ghi đến muộn | Không tự phục hồi/đòi chênh; theo dõi nghĩa vụ hoàn tiền đến muộn đúng một lần |
| GG-15 | O1 đã giao đủ, điều kiện trả một A được chấp thuận | Tạo yêu cầu hoàn | Nghĩa vụ 270.000đ, không ghi đã hoàn trước kết quả thực tế |
| GG-16 | Khoản hoàn GG-15 thành công | Nhận lại cùng kết quả | Lũy kế hoàn vẫn 270.000đ; tổng giữ 660.000đ; không trả lượng hoặc tiền lần hai |
| GG-17 | Màn giỏ dùng đồng hồ khách sai | Khách đặt gần hết hạn | Quyết định theo mốc có thẩm quyền; giao diện cập nhật giải thích phù hợp |
| GG-18 | Q1 đã được chuyển thành O1 | Cố dùng Q1 cho mã mua mới | Không tạo đơn thứ hai bằng quyền đã tiêu dùng; không nhầm với gửi lại R1 |

Mỗi ca cần đọc được mã giỏ/phiên bản, báo giá, sự kiện xác nhận, đơn, lượng giữ, tiền dự kiến/đã thu/đã hoàn và tham chiếu xử lý lặp. Chỉ ảnh chụp tổng tiền không đủ phân biệt một lần định giá đúng với một lần tạo cam kết sai.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Giữ một cờ “đã khóa giá” mà không có phạm vi | Không biết lượng tăng hoặc phí giao có được giữ không | Mô tả thành phần tiền, dòng/lượng, ngữ cảnh và điều kiện mất hiệu lực |
| Cho rằng lưu giá trong giỏ là đã phát báo giá | Khách và hệ thống hiểu quyền giá khác nhau | Phân biệt lưu dấu giá cũ với quyền báo giá có định danh/hạn |
| Dùng giờ nhấn nút để xét hạn | Thiết bị sai giờ hoặc yêu cầu chậm vượt mốc | Chốt điểm xét có thẩm quyền và dấu bằng của khoảng |
| Dùng giờ nhận thông báo tiền để tính giá | Thu thiếu/thừa hoặc đòi thêm sau một lần trả hợp lệ | Gắn chỉ thị tiền với báo giá/đơn đã nhận; thông báo chỉ đối chiếu kết quả |
| Giữ giá đồng nghĩa giữ tồn | Nhiều người đều có báo giá cho chiếc cuối | Quản lý hai quyền độc lập và kiểm soát lượng tại điểm nhận |
| Gửi lại làm gia hạn hoặc tính lại đơn đã nhận | Khách được giữ vô hạn hoặc bị đổi giá của cùng ý định | Trả lại kết quả theo mã/nội dung; gia hạn là quyết định riêng |
| Bỏ một dòng nhưng giữ nguyên ưu đãi giỏ trước mua | Áp sai ngưỡng và sai số phải trả | Tính lại phiên bản giỏ đúng hợp đồng, chờ xác nhận tổng mới |
| Tính lại đơn đã nhận bằng hàm giá hiện hành | Mất cam kết và không đối chiếu được tiền từng phần | Bảo toàn tiền gốc, biểu diễn yêu cầu sửa và điều chỉnh riêng |
| Hết hạn báo giá làm hủy luôn đơn đã chuyển từ báo giá đó | Đơn đã hợp lệ bị mất quyền sau đó | Tách báo giá đã dùng khỏi quyền thanh toán/thực hiện của đơn |
| Tiền chưa rõ kết quả thì tạo lần thu mới | Có thể thu trùng dù lần cũ đã thành công | Xác minh cùng ý định/tham chiếu trước khi quyết định thử mới |
| Hoàn theo đơn giá niêm yết hoặc giá hôm nay | Hoàn sai số thực trả của lượng hàng được trả | Dùng phân bổ lịch sử, lượng đã hoàn và kết quả hoàn thực tế |
| Sao chép chính sách phí giữa mọi kiểu hủy/trả | Hoàn thiếu hoặc thừa phí không có căn cứ | Gắn chính sách phí với lý do, phần đã thực hiện và lượng bị ảnh hưởng |

## Bài thực hành

### Bài 1. Chọn đúng thời điểm, không chỉ chọn đúng bảng giá

Giỏ gồm hai A và một B, cùng nhà bán và VND; không thuế/phí tách riêng hoặc nguồn trả khác. V1 trước 10:00 có A 300.000đ/B 400.000đ; V2 từ 10:00 đến trước 10:10 có A 330.000đ/B 440.000đ; V3 từ 10:10 có A 360.000đ/B 480.000đ. Khách đủ quyền M10 giảm 10% tiền hàng từ 900.000đ, trần 120.000đ, hiệu lực tới trước 11:00; giao cố định 30.000đ. Q1 của phương án G giữ toàn bộ giá V1, M10 và phí cho đúng giỏ tới trước 10:05, không giữ tồn. Phương án D không phát Q1, chỉ giữ khi nhận đơn; phương án T chỉ tạo nháp trước bước trả tiền. Đơn được nhận có 15 phút hoàn tất thanh toán; đủ hàng tại điểm nhận trong từng câu. Giờ cùng ngày giả định, UTC+07:00. Coi mỗi câu là ca độc lập và nêu cả số tiền lẫn bằng chứng quyền áp dụng:

1. Q1 của phương án G giữ cả bộ tiền tới trước 10:05. R1 được nhận lúc 10:04. Khách trả tiền lúc 10:12, đủ tiền được ghi 10:13. Tổng nào phải được giữ và vì sao V3 không áp vào O1?
2. Không có Q1; phương án D chỉ giữ khi nhận đơn. 10:04 hệ thống trả tổng V2 nhưng khách chưa đồng ý. Có được tạo đơn phải thu 1.020.000đ không? Cần bằng chứng gì để đi tiếp?
3. Phương án T tạo bản nháp 10:04 rồi mở trả tiền 10:12. Khách không đồng ý tổng V3. Trạng thái giao dịch và số tiền được phép thu là gì?
4. Báo giá Q1 được xét đúng 10:05 cho một ý định mua hoàn toàn mới. Kết quả khác gì gửi lại R1 lúc 10:05 nếu R1 đã được nhận trước đó?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. O1 giữ tổng 930.000đ của V1, gồm hàng sau giảm 900.000đ và giao 30.000đ. Q1 đã được dùng hợp lệ để nhận O1 lúc 10:04; sau đó áp quyền thanh toán của O1. V3 chỉ là giá cho giao dịch mới, không định lại O1 khi thu hoặc nhận thông báo tiền.
2. Chưa được. Khách mới xác nhận ý định ở tổng cũ, chưa có bằng chứng đồng ý 1.020.000đ. Cần trình bộ tiền V2 cho đúng giỏ, nhận xác nhận tương ứng và có kết quả chấp nhận có thẩm quyền trong quyền báo giá còn dùng được, cùng kiểm tra điều kiện và lượng.
3. D3 vẫn là nháp/chưa nhận giao dịch trả tiền theo giả định; không có nghĩa vụ trả chênh. Không phát chỉ thị thu 1.110.000đ hoặc tự thu 1.020.000đ. Có thể giữ giỏ để khách sửa hoặc thoát, theo chính sách không tạo cam kết mới.
4. Ý định mới không dùng được Q1 tại cận phải 10:05, nên cần báo giá mới và xác nhận mới. Gửi lại đúng R1/cùng nội dung trả kết quả O1 đã có với trạng thái hiện tại, không định giá lại và không gia hạn. Nếu cùng mã khác nội dung thì trả xung đột, không áp như một trong hai ca trên.

</details>

### Bài 2. Tăng lượng và tiền của phần trả

Một cửa hàng khác phát báo giá Q8 cho **hai C, giá bán 200.000đ/chiếc**, giữ đến trước 14:10. Chính sách giữ đơn giá cho đúng hai chiếc đã báo; lượng thêm dùng giá hiện hành và phải tách phần có căn cứ giá khác. 14:05 khách thêm một C, giá hiện hành 220.000đ. Cửa hàng cho phép dùng chung một mã giảm 10% toàn bộ tiền hàng nếu từ 600.000đ, không trần; không phí giao, không thuế tách riêng. Báo giá ban đầu chỉ giữ đơn giá hai C, không giữ quyền ưu đãi giỏ. Đủ hàng và khách đồng ý tổng mới trước khi đơn được nhận lúc 14:06.

1. Tính tiền hàng trước giảm, mức giảm, tiền thực trả của hai phần C và tổng phải trả.
2. Vì sao không được ghi cả ba C thành một dòng giá 200.000đ hoặc một dòng giá 220.000đ?
3. Sau giao, khách được chấp thuận trả một chiếc thuộc phần Q8; cửa hàng bảo lưu ưu đãi phần giữ. Chưa có hoàn trước đó. Tính nghĩa vụ hoàn và tổng giữ lại.
4. Nếu kết quả hoàn thành công được gửi hai lần, cần quan sát điều gì để chứng minh không hoàn trùng?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Tiền hàng hai C theo Q8 là 400.000đ, C thêm là 220.000đ; tổng 620.000đ. Mã giảm 62.000đ, phân bổ 40.000đ cho hai C cũ và 22.000đ cho C thêm vì cùng tỷ lệ 10%. Hai C cũ thực trả 360.000đ, tức 180.000đ/chiếc; C thêm thực trả 198.000đ; tổng phải trả 558.000đ. Quyền mã được xét trên giỏ mới 620.000đ trước nhận đơn, không suy từ việc Q8 giữ đơn giá.
2. Cả hai đều làm sai căn cứ của ít nhất một phần: dùng 200.000đ cho ba chiếc mở rộng quyền giữ giá, dùng 220.000đ cho cả ba xóa quyền còn hạn của hai chiếc. Có thể tách dòng hoặc có cấu trúc phân đoạn lượng theo giá, nhưng phải giữ được định danh của phần mua để hủy/trả đúng.
3. Hoàn 180.000đ cho một chiếc thuộc Q8. Phần giữ gồm một C cũ 180.000đ và C thêm 198.000đ, tổng 378.000đ. Hoàn 180.000đ cộng giữ 378.000đ bằng thu 558.000đ. Không xét lại ngưỡng 600.000đ theo chính sách sau mua đã cho.
4. Có một nghĩa vụ cho đúng dòng/phần Q8 và lượng một, một kết quả thành công 180.000đ, hoàn lũy kế 180.000đ; thông báo thứ hai cùng tham chiếu không tăng tiền hoặc lượng trả. Không chỉ kiểm số dòng thông báo vì hai thông báo có thể cùng mô tả một kết quả tiền.

</details>

### Bài 3. Phân xử quyền giá, chiếc cuối và tiền đến muộn

Một biến thể X giá trong báo giá là 500.000đ/chiếc, không ưu đãi/phí/thuế tách riêng. QK của khách K và QL của khách L đều còn hạn tới trước 16:05, mỗi báo giá cho một X, không giữ tồn. Tồn được bán chỉ một X. 16:04 hai khách cùng yêu cầu mua. K được nguồn có thẩm quyền nhận thành O9 và giữ X tới trước 16:14; L bị từ chối do không đủ lượng. Chính sách không nhận đơn thiếu lượng. K không có kết quả tiền trước quyết định hủy O9 lúc 16:14. Sau đó 16:15 nguồn đối soát ghi nhận khoản thu 500.000đ gắn O9; chính sách không tự phục hồi đơn đã hủy, hoàn đủ tiền đến muộn. Mọi câu tiếp theo dùng đúng diễn biến này.

1. Nêu kết quả phải có cho K, L và tồn ngay sau 16:04. Vì sao báo giá còn hạn của L không thay đổi kết quả?
2. L gửi lại đúng mã yêu cầu bị từ chối, cùng nội dung lúc 16:04:30. Có được tự biến thành đơn mới nếu chưa có một ý định mua mới không?
3. K gửi lại mã đặt đã tạo O9 lúc 16:06. Giá hiện hành X là 550.000đ. Có tạo đơn mới hay nâng tổng O9 không?
4. Nêu các trạng thái lượng và tiền cần có từ 16:14 tới khi khoản hoàn 500.000đ thực sự được xác nhận thành công. Nếu thông báo tiền đến lặp thì điều gì không được tăng?
5. Viết một tiêu chí nghiệm thu phân biệt “đã lập yêu cầu hoàn” với “đã hoàn”.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. K có đúng O9 tổng 500.000đ, một X được giữ; L không có đơn được nhận, không giữ thêm X và không có chỉ thị thu do lần thử thua. Tổng lượng giữ không vượt một. QL chỉ giữ quyền giá, không tạo thêm tồn hoặc quyền chen vào lượng K đã giữ.
2. Không. Gửi lại cùng ý định trả kết quả từ chối đã có theo hợp đồng xử lý lặp, không tự coi là mua mới. Nếu cửa hàng cho khách thử mua lại khi có hàng, cần một ý định mới, kiểm lại quyền báo giá và điều kiện hiện hành; không dùng gửi lại để tạo cam kết không được xác nhận.
3. Trả O9 với trạng thái hiện tại và tổng gốc 500.000đ; không tạo đơn mới, không tăng thành 550.000đ và không gia hạn giữ đến 16:16. QK hết hạn dùng mới lúc 16:05 không xóa kết quả O9 đã nhận trước đó.
4. 16:14 O9 đã hủy, giữ X được giải phóng theo chính sách tồn; không mặc định nó vẫn dành cho K. 16:15 ghi nhận một khoản thu thực 500.000đ, tạo một nghĩa vụ hoàn đủ và một luồng yêu cầu hoàn có tham chiếu; không phục hồi O9 và không đòi thêm 50.000đ. Trước xác nhận hoàn chỉ được thể hiện phải hoàn/đang xử lý hoặc chưa rõ tương ứng. Sau xác nhận thành công, ghi hoàn lũy kế 500.000đ, thu ròng 0đ cho O9. Thông báo thu lặp không tăng số khoản thu được ghi nhận hoặc tạo nghĩa vụ hoàn thứ hai cho cùng khoản tiền; thông báo hoàn lặp không tăng hoàn lũy kế.
5. Cho O9 đã hủy và tiền đến muộn 500.000đ đã đối soát, khi chỉ mới nhận kết quả tiếp nhận yêu cầu hoàn nhưng chưa có bằng chứng hoàn thành công, hệ thống hiển thị đang xử lý 500.000đ, không hiển thị đã hoàn; khi nhận đúng kết quả thành công, mới ghi đã hoàn 500.000đ và gửi lại kết quả đó không làm thay đổi tổng.

</details>

### Bài 4. Thiết kế quyền giá khi đổi địa chỉ và thay phiên bản giỏ

Cửa hàng Gió phát Q20 lúc 18:00 cho phiên bản giỏ G20: hai D, đơn giá 400.000đ/chiếc, không ưu đãi hoặc thuế/phụ phí tách riêng, giao thường tới địa chỉ H là 20.000đ. Q20 giữ cả tổng 820.000đ tới trước 18:10, không giữ tồn; mọi thay đổi địa chỉ làm quyền cũ không còn áp dụng cho phiên bản mới. 18:04 giá D hiện hành tăng thành 450.000đ. 18:05 khách đổi sang địa chỉ J có giao thường 40.000đ, tạo G21. Cửa hàng yêu cầu khách đồng ý bộ tiền mới; không tự áp tổng khác dù khách đã bấm đặt ở G20. Nguồn xác nhận địa chỉ J đủ điều kiện giao và đủ hai D. Báo giá mới Q21, nếu khách chấp nhận, giữ tổng mới đến trước 18:12. Yêu cầu đặt được chấp nhận tạo O20 lúc 18:06, giữ hàng và hạn trả tiền tới trước 18:21; sau khi nhận đủ tiền trong hạn, giá không đổi nữa. Nếu sau giao khách được chấp thuận trả một D, cửa hàng bảo lưu giá đơn và không hoàn phí giao. Chưa có hoàn trước đó; chỉ một nguồn tiền. Mọi mốc cùng ngày giả định UTC+07:00.

Các ca chưa đồng ý, phản hồi cũ và hủy trước tiền đến là nhánh kiểm thử độc lập, không cộng dồn với nhánh đã nhận đơn, trả đủ và giao đủ.

1. Tính bộ tiền G21/Q21. Nêu vì sao không được dùng Q20 để nhận G21, cũng không được lấy 820.000đ rồi chỉ cộng thêm 20.000đ phí.
2. Viết hai tiêu chí Given–When–Then: một ca phản hồi G20 cũ đến sau khi đã có G21; một ca khách chưa đồng ý Q21 nhưng tác vụ đặt cố nhận đơn.
3. Khách đã đồng ý Q21 và O20 đã được nhận; gửi lại cùng mã/cùng nội dung lúc 18:13, khi Q21 hết hạn dùng mới và D đã tăng thành 500.000đ. Nêu tổng O20, hạn trả tiền và các tác động không được phát sinh.
4. O20 đã trả đủ, giao đủ, khách được chấp thuận trả một D. Tính nghĩa vụ hoàn, tổng giữ lại; nêu kết quả nếu xác nhận hoàn bị gửi hai lần. Nếu thay vào đó O20 chưa trả tiền và bị hủy trước khi có tiền đến, dữ liệu nào cần dùng trước khi quyết định tiếp tục hay hoàn?

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. G21 có tiền hàng 2 × 450.000đ = 900.000đ, giao 40.000đ, tổng Q21 940.000đ. Địa chỉ đổi làm Q20 không áp dụng G21 theo hợp đồng; cả bộ tiền được báo lại ở giá hiện hành. Tổng 840.000đ là giữ đơn giá cũ ngoài phạm vi cho phép. Chính sách khác có thể chỉ tính lại phí, nhưng không phải dữ kiện của bài này.
2. **Ca phản hồi cũ:** Cho G21 đang được xem, khi phản hồi cho G20 tới muộn, giao diện không ghi đè địa chỉ, tổng và quyền giá G21; phản hồi gắn đúng phiên bản để bỏ qua hoặc hiển thị lịch sử. **Ca thiếu đồng ý:** Cho Q21 là 940.000đ nhưng chỉ có xác nhận G20 820.000đ, khi yêu cầu đặt G21 được xét, không nhận O20 và không phát chỉ thị thu; cần xác nhận Q21 hợp lệ trước. Cả hai bảo vệ đúng nội dung đã đồng ý, không chỉ đúng con số cuối màn hình.
3. Trả đúng O20 tổng 940.000đ, giữ hạn trước 18:21 và trạng thái hiện tại; không chuyển sang giá 500.000đ, không tạo đơn/chỉ thị thu hoặc giữ tồn mới, không kéo hạn sang 18:28. Q21 hết quyền tạo giao dịch mới không xóa giá O20 đã nhận lúc 18:06. Cùng mã khác nội dung phải bị nhận diện xung đột.
4. Hoàn tiền hàng 450.000đ, giữ một D 450.000đ và phí 40.000đ, tổng giữ 490.000đ; 450.000đ + 490.000đ = 940.000đ. Chỉ ghi đã hoàn sau bằng chứng thành công; thông báo thứ hai cùng kết quả không tăng hoàn lũy kế hoặc lượng trả. Nhánh chưa trả rồi hủy là độc lập: cần thứ tự quyết định hủy/hết hạn, bằng chứng khoản thu thực, tham chiếu O20/chỉ thị, chính sách tiền đến muộn và hoàn đã xử lý; không tự phục hồi vì Q21 từng tồn tại, cũng không lấy khoản hoàn 450.000đ của nhánh đã giao để áp cho cả khoản tiền đến sau hủy.

</details>

## Câu hỏi tự kiểm tra

1. Một giá được lưu ở giỏ khác quyền dùng báo giá có hạn ở điểm nào?
2. Tại sao giữ giá toàn bộ giỏ không tự chứng minh khách sẽ mua được chiếc cuối?
3. Nếu thông báo tiền tới sau hạn nhưng sự thật thu tiền được ghi trước quyết định hết hạn, có được kết luận ngay là tiền đến muộn sau hủy không?
4. Tại sao báo giá đã hết hạn vẫn có thể là căn cứ đúng của một đơn được nhận trước đó?
5. Khi giảm lượng trước nhận đơn và khi trả lượng sau giao, điều kiện mã giảm có nhất thiết được xét lại giống nhau không?
6. Một mã chống lặp của khoản thu có thay thế được mã nghĩa vụ hoàn và thông tin dòng/lượng trả không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Giá lưu có thể chỉ là lịch sử hiển thị. Quyền báo giá phải có phạm vi, chủ thể, nội dung tiền, hiệu lực và quy tắc sử dụng; chỉ dữ liệu đó mới cho biết có được chấp nhận theo mức cũ hay phải báo lại.
2. Báo giá ràng buộc tiền, không tạo thêm hàng. Nguồn chấp nhận phải kiểm soát cạnh tranh lượng và điều kiện bán; tổng lượng nhận của các yêu cầu không vượt tồn được bán, dù mọi báo giá đều còn hạn.
3. Không. Phải đối chiếu thời điểm sự thật có thẩm quyền và thứ tự các quyết định, không dùng riêng giờ một thành phần nhận thông báo. Nếu quyền đã được đáp ứng trước kết thúc, đơn có thể được tiếp tục theo hợp đồng; nếu đã hủy trước tiền thực đến thì xử lý nhánh khác.
4. Hạn dùng mới kết thúc quyền tạo cam kết từ báo giá, không tự đảo một cam kết đã được nhận hợp lệ. Đơn có giá, hạn thanh toán và trạng thái thực hiện riêng; không dùng hạn cũ để tính lại hoặc hủy sai đơn đã trả đủ.
5. Không nhất thiết. Giỏ mới trước cam kết thường xét lại ngưỡng theo hợp đồng; giao dịch đã mua xử lý trả theo chính sách đã chấp nhận và phân bổ lịch sử. Phải nêu chính sách, không mặc định bảo lưu hay thu hồi ưu đãi cho mọi cửa hàng.
6. Không. Nó giúp nhận diện lặp của đúng thao tác thu, không xác định quyền hoàn phần nào. Hoàn cần liên kết khoản tiền gốc, nghĩa vụ, dòng/lượng, hoàn lũy kế và tham chiếu kết quả riêng để vừa không trùng vừa không hoàn sai phần.

</details>

## Checklist nghiệm thu

- [ ] Gọi tên riêng giá hiển thị, quyền báo giá, giá đơn nhận và kết quả tiền; mỗi trạng thái có bằng chứng quan sát được.
- [ ] Quyền giữ xác định khách/phiên, kênh, tiền tệ, biến thể/chào bán, lượng và phiên bản giỏ được phép dùng.
- [ ] Phạm vi đơn giá, ưu đãi, phí và thuế/phụ phí được nêu rõ; không chỉ lưu cờ khóa hoặc tổng tiền.
- [ ] Hạn giá, hạn giữ tồn và hạn trả tiền có điểm xét, múi giờ, dấu bằng và quy tắc phân xử độc lập.
- [ ] Có ca quyền báo giá còn hạn nhưng thiếu tồn; chấp nhận cạnh tranh không vượt lượng, thất bại nguyên giỏ không để giữ tạm treo.
- [ ] Sửa lượng, biến thể, nhà bán, địa chỉ hoặc điều kiện khách làm đúng phần quyền mất hiệu lực; tổng mới cần đúng xác nhận.
- [ ] Phản hồi cũ không ghi đè phiên bản giỏ đang xem hoặc biến xác nhận cũ thành đồng ý giao dịch mới.
- [ ] Báo giá đã dùng không tạo đơn thứ hai; gửi lại cùng ý định trả kết quả cũ, khác nội dung báo xung đột, không tự gia hạn.
- [ ] Chỉ thị thanh toán dùng số tiền đã chốt; thông báo tiền không lựa lại bảng giá và trạng thái chưa rõ không tự tạo lần thu mới.
- [ ] Đơn trả đủ trong hạn không bị hủy bởi tác vụ hết giữ tạm; tiền sau quyết định hủy có nghĩa vụ và theo dõi riêng, không tự phục hồi.
- [ ] Hủy/trả từng phần bám dòng, lượng, phân bổ gốc và chính sách phí đúng giai đoạn; tổng hoàn cộng phần giữ đối chiếu được với tiền đã thu.
- [ ] Ghi đã hoàn chỉ sau bằng chứng kết quả; thông báo lặp không tăng hoàn lũy kế hoặc lượng trả, vẫn truy được cùng nghĩa vụ.

## Kết luận

Thời điểm giữ giá không nên được chọn bằng tên một nút. Nó là một hợp đồng nối báo giá, đúng nội dung khách đồng ý, kết quả chấp nhận hàng và số tiền của một giao dịch. Giữ ở giỏ cần quyền có hạn; giữ khi nhận đơn cần sự kiện chấp nhận rõ; giữ ở bước trả tiền vẫn phải chốt số tiền trước chỉ thị thu và không định giá lại theo giờ nhận thông báo.

Gói bàn giao nên gồm ma trận ba mốc, phạm vi từng thành phần tiền, quy tắc hiệu lực và sửa giỏ, bảng quyết định cho tranh tồn/gửi lại/tiền đến muộn, cùng phép đối chiếu hủy trả theo từng dòng và lượng. Khi các bằng chứng đó nhất quán, khách hiểu mình được giữ mức giá nào, còn nhóm thực hiện biết chính xác điều gì không được thay đổi trong một ý định mua đã được nhận.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu mô hình và giới hạn của một nền tảng cụ thể; ba phương án và chính sách tiền trong bài vẫn là hợp đồng giả định, không được coi là mặc định chung.

1. [commercetools — Carts and Orders APIs overview](https://docs.commercetools.com/api/carts-orders-apis-overview): Tra cứu cập nhật giỏ, chiến lược đóng băng và mối liên hệ giữa giỏ, đơn, điều chỉnh và thanh toán; dùng để hỏi rõ thành phần nào thực sự được giữ.
2. [Shopify — Creating draft orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/create-orders/create-draft): Tra cứu các mục khóa/mở giá sản phẩm và đặt trước tồn trong đơn nháp; đối chiếu quyền giá với quyền hàng thay vì suy từ tên “đơn nháp”.
3. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cứu nhận diện yêu cầu gửi lại, đối chiếu nội dung và giới hạn lưu kết quả; không thay cơ chế chống lặp nghiệp vụ bằng giả định một khóa ngoài tồn tại vô hạn.
4. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu phân biệt hủy và hoàn khoản tiền, hoàn từng phần, giới hạn tổng và tình trạng xử lý; làm căn cứ tách nghĩa vụ hoàn khỏi kết quả đã hoàn.
