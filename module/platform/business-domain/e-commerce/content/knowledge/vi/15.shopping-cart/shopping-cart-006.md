# Phân biệt giỏ thường, mua ngay và danh sách lưu mua sau

> **Trọng tâm bài học:** Phân biệt ba nguồn ý định để chọn đúng tập hàng tính tiền, chuyển hoặc lưu đúng lượng và chốt đúng cam kết của mỗi lượt mua. **Nguyên tắc cốt lõi:** Phạm vi độc lập không nhân nguồn tồn hay quyền hữu hạn; sau chấp nhận, tiền hoàn và nghĩa vụ giao phải bám đúng đơn cùng bản phân bổ, không bám nơi món hàng đang hiển thị.

## Mục tiêu học tập

- Phân biệt giỏ thường, Mua ngay và lưu mua sau qua phạm vi tính tiền, tác động nguồn và mức cam kết.
- Chọn và đặc tả một phương án Mua ngay, nêu rõ quy tắc giữ hoặc dọn giỏ cũ và cách xử lý cùng SKU.
- Tính ngưỡng, phân bổ giảm đến từng đơn vị và số hoàn khi một sản phẩm được mua qua hai phạm vi khác nhau.
- Thiết kế kết quả chuyển giữa lưu và giỏ theo phiên bản, gồm gửi lại, cấu hình ngừng bán và thao tác chưa rõ kết quả.
- Kiểm chứng cạnh tranh hàng hoặc quyền cuối qua nhiều luồng, phân biệt hoàn hàng đã giao với hoàn toàn bộ khoản thu muộn không thể thực hiện.

## 1. Ba cách tiếp tục mua sắm biểu diễn ba ý định khác nhau

Khách đã có hai chiếc bình và một túi trong giỏ, nhưng khi xem một chiếc áo họ bấm **Mua ngay**. Họ muốn thanh toán chiếc áo, không nhất thiết muốn mua cả giỏ cũ. Ở lần truy cập khác, khách chuyển túi sang **Lưu mua sau** để cân nhắc thêm. Họ chưa hủy một đơn đã được cửa hàng chấp nhận, cũng chưa yêu cầu cửa hàng giữ túi cho mình.

Nếu ba cách này chỉ được phân biệt bằng đường dẫn màn hình, hệ thống rất dễ lấy nhầm tập hàng tính tiền, nhân đôi yêu cầu đặt, hoặc thông báo một quyền lợi không thuộc giao dịch khách đang mua. Phân tích nghiệp vụ cần bắt đầu từ câu hỏi: **khách đang lưu điều gì, muốn thanh toán phần nào, và cửa hàng đã cam kết điều gì?**

- **Giỏ thường** là tập ý định mua đang được khách tổ chức: thêm hàng, sửa lượng, chọn một phần để thanh toán, áp ưu đãi dự kiến và tiếp tục mua sắm.
- **Mua ngay** là cách bắt đầu một lượt mua cho một phạm vi đã xác định từ hành động hiện tại, thường là sản phẩm/cấu hình đang xem. Nó rút ngắn bước chọn hàng nhưng không bỏ kiểm tra giá, quyền ưu đãi, tồn hoặc chấp thuận của khách.
- **Danh sách lưu mua sau** là tập ghi nhớ để cân nhắc quay lại. Một mục được lưu không tự tham gia tổng phải trả, ngưỡng ưu đãi, giữ hàng hoặc nghĩa vụ giao.

Đây là ba khái niệm nghiệp vụ, không bắt buộc là ba kho dữ liệu tách biệt. Một giải pháp có thể dùng cùng cấu trúc nội bộ, nhưng phải thể hiện được các ranh giới và kết quả trong bài. Cũng không mặc định mọi trang thương mại điện tử đều dùng cùng một chính sách Mua ngay.

**Phạm vi của bài:** hàng vật lý, giỏ có thể chứa nhiều dòng và quyền lợi tính theo giỏ hoặc dòng. Thanh toán và giao hàng chỉ được xét ở nơi làm thay đổi cam kết, quyền lợi, tồn hoặc tiền hoàn. Các quy tắc mẫu được nêu rõ để người học thay bằng chính sách thực của sản phẩm, không phải khẳng định về một nền tảng cụ thể.

### 1.1. Một sản phẩm có thể xuất hiện ở cả ba nơi

Bình A xuất hiện trong giỏ với lượng 2, trong danh sách lưu với lượng mong muốn 1 và trong một lượt Mua ngay mới với lượng 1 không có nghĩa khách đã đặt 4 chiếc. Trước khi một yêu cầu mua được chấp nhận, đó là các ý định khác nhau.

Ngược lại, nếu hai lượt mua độc lập đều được khách xác nhận và cửa hàng chấp nhận đủ nguồn lực, chúng có thể tạo hai nghĩa vụ thật. Không được cho rằng “cùng SKU thì chắc là thao tác lặp” rồi âm thầm bỏ một đơn; cũng không được biến một lần bấm gửi lại thành một đơn thứ hai.

### 1.2. Tên nút không quyết định mức cam kết

Một giỏ thường có thể có cơ chế giữ ngắn hạn, trong khi Mua ngay của sản phẩm khác chỉ tạo báo giá. Hàng được lưu có thể hiển thị “còn hàng” nhưng không được giữ. Vì vậy, trạng thái nguồn ý định phải tách khỏi trạng thái giữ và trạng thái đơn:

| Câu hỏi | Ví dụ về kết quả cần biết |
|---|---|
| Ý định đến từ đâu? | Giỏ thường, Mua ngay, mục lưu được chuyển sang giỏ |
| Khách đã chọn mua phần nào? | Dòng L1 lượng 2; không gồm các mục chỉ lưu |
| Bản tiền nào đã được đồng ý? | Báo giá Q17 với dòng và phân bổ xác định |
| Hàng/quyền đã giữ chưa? | B:1 được giữ cho I-BN01 đến hạn nêu rõ |
| Đơn đã được chấp nhận chưa? | O-BN01 đã chấp nhận, không còn chỉ là giỏ |
| Tiền đã thu hoặc hoàn chưa? | Thu 420.000đ thành công; hoàn hàng 400.000đ đang chờ |

Không dùng một nhãn “đã chọn” để trả lời tất cả những câu hỏi này.

## 2. So sánh theo hành vi và cam kết, không theo vị trí trên giao diện

Bảng dưới sử dụng **chính sách mẫu**: giỏ không giữ hàng khi chỉ lưu nội dung; Mua ngay tạo một phạm vi thanh toán độc lập; danh sách lưu chỉ ghi nhớ. Điểm giữ và điểm chấp nhận cụ thể sẽ được chốt ở mục 5 và mục 9.

| Khía cạnh | Giỏ thường | Mua ngay | Lưu mua sau |
|---|---|---|---|
| Mục đích trực tiếp | Tổ chức và chọn tập hàng sẽ mua | Bắt đầu mua đúng hàng/cấu hình vừa chọn | Ghi nhớ để quay lại cân nhắc |
| Phạm vi mặc định trong bài | Các dòng được chọn của giỏ hiện tại | Hàng, cấu hình, lượng của hành động Mua ngay | Không có tập thanh toán |
| Có thể chứa nhiều mặt hàng? | Có | Có thể là một dòng, một bộ hoặc nhiều thành phần phụ thuộc | Có |
| Giá trên màn hình | Dự kiến theo bản giỏ và điều kiện hiện tại | Báo giá riêng cho phạm vi Mua ngay | Giá tham khảo tại lúc xem, nếu có |
| Tham gia ngưỡng ưu đãi | Chỉ phần được chọn theo chính sách | Chỉ phạm vi mua của lượt này theo chính sách | Không |
| Tự giữ tồn khi xuất hiện? | Không trong chính sách mẫu | Không chỉ vì mở luồng; giữ khi đạt mốc quy định | Không |
| Tác động đến giỏ cũ | Sửa chính tập ý định đó | Không tự sửa/xóa/chọn lại giỏ cũ | Chỉ thay đổi giỏ khi có thao tác chuyển rõ ràng |
| Kết quả nếu khách rời màn hình | Nội dung còn theo vòng đời giỏ | Lượt mua có thể còn nháp/hết hạn; không mặc định đã hủy đơn | Mục vẫn được ghi nhớ theo chính sách lưu |
| Sau khi chấp nhận đặt hàng | Chuyển phạm vi đã mua sang cam kết đơn | Tạo cam kết đơn của lượt Mua ngay | Không có đơn nếu chưa chuyển và đặt |
| Căn cứ hoàn hàng | Dòng đơn, phân bổ, nguồn thu và chính sách đã chốt | Cùng nguyên tắc như giỏ thường | Không có tiền hoàn chỉ vì xóa mục lưu |

Các khác biệt này kéo theo hai nguyên tắc vận hành:

1. **Phạm vi thanh toán phải nhìn thấy và xác nhận được.** Khách cần biết nút tiếp tục đang mua một món hay cả tập đã chọn.
2. **Sự tiện lợi của luồng không làm giảm nghĩa vụ kiểm tra.** Mua ngay vẫn phải kiểm tra biến thể, lượng, vùng giao, giá, mã, điểm và khả năng đáp ứng tại mốc chấp nhận.

### 2.1. Ba cách triển khai Mua ngay cần phân biệt trước khi chọn

| Phương án sản phẩm | Hệ quả cần đặc tả | Rủi ro nếu không nói rõ |
|---|---|---|
| Phạm vi riêng, không chạm giỏ cũ | Lượt mua có định danh riêng; giỏ cũ giữ nguyên | Cùng SKU ở giỏ cũ có thể còn lại sau khi mua, cần giải thích |
| Thêm vào giỏ rồi chỉ thanh toán phần vừa thêm | Theo dõi chính xác phần lượng được mua và phần để lại | Chọn nhầm cả lượng cũ khi gộp dòng |
| Thêm vào giỏ và thanh toán toàn bộ phần đang chọn | Phải hiển thị rõ tổng tập hàng trước xác nhận | Khách tưởng mua một món nhưng thanh toán cả giỏ |

Bài dùng phương án đầu tiên để minh họa. Nếu sản phẩm chọn phương án khác, phải thay đồng bộ quy tắc lượng, giá, giữ, chuyển trạng thái và thông báo. Không chỉ đổi lời trên nút.

## 3. Định danh đúng đối tượng để không trộn ba sổ ý định

Có thể mô tả nghiệp vụ qua bốn lớp:

- **Bản giỏ:** thuộc chủ thể nào, gồm các dòng nào, bản nội dung số mấy, còn được sửa/chốt hay không.
- **Lượt mua:** khách đang yêu cầu mua phạm vi nào, bắt đầu từ nguồn nào, dựa trên bản tiền nào.
- **Mục lưu:** khách muốn ghi nhớ chào bán/cấu hình nào; chưa tạo quyền mua.
- **Dòng đơn:** cam kết đã được chấp nhận, giữ dữ kiện tiền/lượng/quyền để thực hiện và xử lý sau bán.

Không bắt buộc mỗi lớp là một bảng riêng. Điều bắt buộc là truy vết được chúng mà không suy từ SKU đơn thuần.

### 3.1. Bộ thông tin phân biệt tối thiểu

| Đối tượng | Dữ kiện cần giữ theo nghiệp vụ | Không được suy ra từ |
|---|---|---|
| Dòng giỏ | Mã dòng, chào bán, nhà bán, biến thể/cấu hình, đơn vị, lượng, chọn mua, phiên bản | Tên sản phẩm trên màn hình |
| Lượt Mua ngay | Mã lượt, nguồn Mua ngay, hàng/cấu hình/lượng, chủ thể, báo giá, trạng thái | Giỏ thường đang có SKU gì |
| Mục lưu | Mã mục, hàng/cấu hình tham chiếu, lựa chọn lưu, chủ thể, khả năng chuyển mua | Một dòng có giá 0 hoặc lượng 0 |
| Yêu cầu chuyển | Mã hành động, nguồn/đích, lượng chuyển, bản nguồn dự kiến, kết quả | Thứ tự các phản hồi đến màn hình |
| Cam kết đơn | Liên kết ý định/bản đã chấp nhận, lượng từng đơn vị, phân bổ giá và quyền | Giá hoặc hạng khách ở hiện tại |

**Chào bán** gồm không chỉ mã hàng mà còn bên bán và điều kiện thương mại. Cùng một SKU có thể được bán bởi hai bên, có khắc tên hoặc không, bán lẻ hoặc nằm trong combo. Chuyển từ mục lưu vào giỏ không được làm mất những khác biệt có nghĩa này.

### 3.2. Giữ liên kết nguồn mà không để nguồn điều khiển ngược đơn

Dòng đơn có thể nhớ “đến từ Mua ngay” để giải thích hành trình, nhưng quyền hoàn không được phụ thuộc vào việc mục lưu còn tồn tại hay không. Xóa một mục lưu không xóa dòng đơn. Giỏ hết hạn sau khi đặt thành công không làm đơn mất căn cứ.

Nếu giỏ thường được dọn phần đã mua, kết quả cần tách:

- Đơn đã được chấp nhận với phạm vi xác định.
- Giỏ sau dọn có bản mới và phần lượng còn lại.
- Việc dọn giỏ thất bại là lỗi cập nhật ý định, không phải bằng chứng đơn chưa tạo.

## 4. Giỏ thường: lưu nhiều ý định, chỉ mua đúng phần đã chọn

Giỏ thường thích hợp khi khách cần so sánh, mua nhiều món, chỉnh lượng và quan sát quyền lợi thay đổi. Tuy nhiên, “có trong giỏ” và “đang tham gia lần thanh toán này” là hai tập khác nhau.

### 4.1. Tách lượng lưu, lượng được chọn và lượng được chấp nhận

Ví dụ dòng A có lượng lưu 3. Giao diện có thể cho chọn cả dòng hoặc chọn riêng lượng 2; sản phẩm phải quyết định cách nào được hỗ trợ. Trong cả hai trường hợp, tổng cần thu không được vô tình bao gồm phần để lại.

| Tập lượng | Ý nghĩa | Khi nào được thay đổi? |
|---|---|---|
| Lượng lưu trong giỏ | Mong muốn đang được giữ lại để khách tổ chức | Khi thêm, sửa, chuyển lưu, xóa hoặc dọn phần đã mua |
| Lượng trong phạm vi mua | Phần khách đang yêu cầu báo giá/đặt | Khi khách chọn lại hoặc chấp thuận phạm vi mới |
| Lượng được giữ | Phần nguồn lực tạm cam kết cho lượt mua | Theo kết quả giữ, thay đổi, hết hạn hoặc chuyển sang thực hiện đơn |
| Lượng đơn đã chấp nhận | Nghĩa vụ mua bán thực sự | Theo quy trình sửa/hủy đơn, không theo sửa giỏ cũ |

Nếu sản phẩm chỉ hỗ trợ chọn cả dòng, việc “mua 2 trong 3” có thể cần sửa lượng hoặc tách dòng theo thao tác rõ ràng. Không giả định có chọn lượng một phần khi giao diện và nghiệp vụ chưa hỗ trợ.

### 4.2. Tính ưu đãi trên phần được chọn

Giỏ có 1.000.000đ hàng được lưu nhưng chỉ 600.000đ được chọn không tự đủ ngưỡng mã 900.000đ. Mục lưu mua sau cũng không được cộng vào để đạt ngưỡng. Phải nói rõ nền xét gồm dòng nào, trước/sau khoản giảm nào và có tính phí giao không.

Nếu khách bỏ chọn B làm mất mã hoặc quà, cần trả kết quả mới với nguyên nhân. Không giữ hình “được tặng quà” của giỏ cũ rồi mới bỏ quà sau khi khách xác nhận.

### 4.3. Sau khi đặt, dọn đúng phần đã mua

Trong phương án mua một phần giỏ:

- Chỉ loại phần lượng đã chuyển thành cam kết theo chính sách dọn giỏ.
- Giữ nguyên dòng không chọn hoặc phần lượng chưa mua.
- Không dùng phản hồi đặt cũ để xóa lượng khách vừa thêm ở một tab khác.
- Gửi lại cùng yêu cầu đặt không dọn giỏ lần hai.
- Khi một đơn bị hủy sau đó, không tự phục hồi toàn bộ giỏ cũ nếu khách chưa yêu cầu.

Khôi phục ý định mua sau hủy đơn, nếu có, là một hành động mới có kiểm tra giá, quyền và khả năng mua hiện tại.

## 5. Mua ngay: rút ngắn hành trình, không rút ngắn điều kiện chấp nhận

Trong chính sách mẫu, bấm Mua ngay tạo một lượt mua độc lập cho cấu hình và lượng đang xem. Khách vẫn phải thấy và xác nhận phạm vi, tiền, nơi giao cùng các thay đổi quan trọng trước khi đặt.

### 5.1. Những câu hỏi phải chốt cho từng sản phẩm

1. Mua ngay tạo mới hay tiếp tục một lượt chưa kết thúc?
2. Cấu hình nào bắt buộc hoàn thiện trước khi đi tiếp?
3. Số lượng mặc định lấy ở trang sản phẩm hay có thể nhập riêng?
4. Có dùng được mã, điểm và quyền theo hạng không? Nếu được, điều kiện xét trên tập nào?
5. Hàng hoặc lượt quyền bắt đầu được giữ tại mốc nào? Giữ đến khi nào?
6. Quay lại trang sản phẩm có hủy giữ hay không? Đóng tab có phải sự kiện hủy đáng tin không?
7. Sau thành công, giỏ cũ giữ nguyên, được đề nghị dọn, hay được dọn theo chính sách đã thông báo?
8. Khi không rõ kết quả đặt, khách tiếp tục tra cứu lượt cũ bằng cách nào?

Không dùng “luồng nhanh” để mặc định bỏ địa chỉ hoặc điều kiện giao có tác động đến tiền và khả năng phục vụ.

### 5.2. Không mượn quyền của giỏ thường

Một mã đã áp cho giỏ thường không tự trở thành quyền của Mua ngay. Có thể hệ thống đề xuất cùng mã, nhưng phải xét lại đối tượng, thời điểm, nền nhận giảm và lượt còn lại cho phạm vi mới.

Tương tự:

- Điểm đang giữ ở lượt mua giỏ thường không đồng thời khả dụng cho Mua ngay.
- Một quà dự kiến trên giỏ thường không đi theo Mua ngay nếu lượt mới chưa đủ điều kiện.
- Phí giao của Mua ngay không được cộng chung với đơn giỏ thường chỉ vì cùng người mua; việc gộp thực hiện đơn, nếu hỗ trợ, cần quy tắc riêng không làm đổi tiền đã chốt tùy tiện.
- Một món trong combo không được Mua ngay với giá thành phần của combo nếu không có chào bán độc lập cho điều kiện đó.

### 5.3. Không âm thầm phá giỏ cũ

Khách có A:2 và B:1 trong giỏ, rồi Mua ngay B:1. Trong phương án độc lập, hành động này không thay giỏ thành chỉ còn B và cũng không tự xóa B ở giỏ cũ.

Có thể đề nghị “B đã mua, bạn có muốn bỏ B khỏi giỏ đang lưu không?”. Nếu người mua đồng ý, đó là một sửa giỏ có phạm vi và phiên bản, không phải một lần mua khác. Nếu họ không đồng ý, dòng B có thể còn ở giỏ như một ý định tương lai nhưng phải phản ánh khả năng mua hiện tại.

### 5.4. Nút thanh toán nhanh và việc chấp nhận đơn

Một phương thức cho phép xác nhận thanh toán nhanh không đồng nghĩa cửa hàng đã có đủ hàng hay quyền ưu đãi. Phải phân biệt:

- Báo giá đã được tính.
- Khách đã đồng ý báo giá.
- Nguồn lực đã được giữ hoặc đủ điều kiện cam kết.
- Đơn đã được chấp nhận.
- Tiền đã được xác nhận thu.

Thứ tự triển khai có thể khác, nhưng kết quả không được hứa giao khi thiếu nguồn lực mà không có chính sách xử lý đã nêu. Khi tiền đến sau khi giữ hết hạn, phải xử lý theo trạng thái thật của lượt mua, không lấy hàng đã thuộc giao dịch khác.

## 6. Lưu mua sau: chuyển sự chú ý, không chuyển cam kết mua bán

Danh sách lưu hỗ trợ khách nhớ một món chưa muốn mua. Giá trị chính là bảo toàn lựa chọn có ích để quay lại, không phải giữ giá hoặc giữ tồn.

### 6.1. Lưu gì và không hứa gì?

Một mục lưu nên giúp khách nhận ra đúng hàng, nhà bán, biến thể và cấu hình. Tùy sản phẩm, lượng mong muốn, ghi chú hoặc ngày lưu có thể có ý nghĩa. Nhưng cần phân biệt:

- **Thông tin ghi nhớ:** “màu đen, 750 ml, từng muốn mua 2”.
- **Thông tin hiện tại:** còn chào bán không, giá đang hiển thị, lựa chọn còn hợp lệ không.
- **Cam kết:** chưa có nếu chỉ lưu; không hứa giao và không bảo lưu mã.

Nếu chào bán đã ngừng, có thể giữ mục kèm lý do không thể chuyển mua. Không tự thay nhà bán hoặc màu gần giống rồi coi là món khách từng chọn.

### 6.2. “Chuyển sang lưu” là chuyển hay sao chép?

Sản phẩm phải chọn và gọi đúng:

| Hành động | Kết quả nguồn | Kết quả đích | Điều cần tránh |
|---|---|---|---|
| Chuyển toàn bộ dòng sang lưu | Dòng/ý định ở giỏ không còn tham gia | Có một mục lưu tương ứng | Vẫn cộng tiền của dòng cũ |
| Lưu một bản để nhớ | Giỏ giữ nguyên | Tạo hoặc hợp nhất mục lưu theo quy tắc | Giao diện khiến khách tưởng đã bỏ khỏi lần mua |
| Chuyển một phần lượng | Giỏ giảm đúng lượng chuyển | Lưu đúng cấu hình và lượng mong muốn | Tự chuyển cả dòng khi khách chỉ chọn một phần |
| Chuyển từ lưu vào giỏ | Kiểm tra và thêm/gộp theo quy tắc giỏ | Mục lưu được giữ hoặc bỏ theo chính sách | Xóa mục lưu trước khi thêm giỏ thành công |

Trong bài, thao tác **Chuyển sang lưu** loại toàn bộ dòng khỏi giỏ và chỉ hoàn tất khi kết quả đích được xác nhận. Thao tác **Đưa vào giỏ** chỉ bỏ mục lưu sau khi thêm giỏ thành công. Nếu giỏ đã có dòng tương đương, cần quy tắc gộp lượng rõ ràng; không cộng lượng chỉ vì gửi lại cùng yêu cầu.

### 6.3. Chuyển một dòng đang thuộc lượt thanh toán mở

Nếu khách chuyển B sang lưu trong khi một lượt mua giỏ cũ đang mở, có hai phương án chính:

- **Lượt mở bám bản giỏ:** việc chuyển làm bản phạm vi cũ lỗi thời; phải cập nhật hoặc yêu cầu xác nhận lại trước chấp nhận.
- **Lượt mở có bản chụp độc lập:** chuyển giỏ không tự sửa lượt đó; phải hiển thị rõ khách còn một lượt mua với B và cho phép bỏ/hủy theo quy tắc riêng.

Không kết hợp hai phương án tùy màn hình. Trong chính sách mẫu của bài, trước khi chấp nhận, lượt thanh toán giỏ bám bản giỏ; thay đổi phạm vi làm báo giá cũ không còn được dùng để đặt.

Sau khi đơn đã được chấp nhận, chuyển hoặc xóa mục trong giỏ/lưu không phải yêu cầu hủy đơn. Khách cần thực hiện hành động hủy/sửa đơn riêng.

### 6.4. Khôi phục không phải quay ngược thời gian

Đưa một mục lưu trở lại giỏ phải xét:

- Chào bán, nhà bán, cấu hình còn mua được hay không.
- Số lượng hợp lệ và lượng giỏ hiện có.
- Giá, quyền ưu đãi, phí và điều kiện giao hiện tại.
- Phiên bản giỏ đang nhận thay đổi.
- Kết quả của chính yêu cầu chuyển nếu bị gửi lại.

Thông điệp đúng là “Đã thêm vào giỏ theo điều kiện hiện tại”, không phải “Khôi phục mọi quyền lợi cũ”. Nếu giá thay đổi, cần chỉ ra chênh lệch có ý nghĩa trước lúc khách chấp nhận mua.

## 7. Ví dụ hoàn chỉnh: cùng một khách, ba phạm vi và một chiếc túi cuối

### 7.1. Dữ kiện và chính sách mẫu

Khách K có giỏ thường G10:

| Dòng | Hàng | Lượng trong giỏ | Giá trước mã | Đang chọn mua |
|---|---|---:|---:|---|
| L-A | Bình A | 2 chiếc | 300.000đ/chiếc, tổng 600.000đ | Có |
| L-B | Túi B | 1 chiếc | 400.000đ | Có |

Danh sách lưu S10 có áo C:1, giá hiện xem 250.000đ, và bình A:1 theo cùng cấu hình với L-A. Hai mục này **không tham gia** G10.

Quy tắc của ví dụ:

1. Mã M100 giảm 100.000đ khi tiền hàng được chọn trước mã đạt 900.000đ. Chỉ hàng A và B trong cùng phạm vi mua được nhận; không tính phí giao hay mục lưu.
2. Khoản giảm được chia theo tiền trước mã của A và B; phần A tiếp tục chia đều cho hai chiếc.
3. Quà G giá 0 đồng dành cho phạm vi có tiền hàng trước mã từ 900.000đ, một quà cho một đơn đủ điều kiện. Giả sử quà còn đủ.
4. Phí giao giỏ G10 là 30.000đ. Lượt Mua ngay chỉ B có phí giao 20.000đ.
5. Mua ngay độc lập với G10; không tự chuyển mã, điểm, quà hoặc dọn giỏ cũ.
6. Giỏ và mục lưu không giữ tồn. Khi chấp nhận đặt, phải cam kết đủ hàng/quà trong phạm vi; nếu không đủ thì không chấp nhận âm thầm một phần.
7. B chỉ còn **một chiếc khả dụng**. A và C đủ cho ví dụ.
8. Trong ca trả hàng, đã thu/giao đủ; bảo lưu giá của món còn giữ, B đủ điều kiện trả, phí giao của đơn đã thực hiện không hoàn. Các giả định này chỉ áp dụng cho ca đã nêu.

### 7.2. Nhánh R: khách đặt giỏ thường trước

Đây là nhánh thay thế độc lập với nhánh N ở dưới.

G10 có tiền hàng 1.000.000đ, đủ M100 và quà G:

| Phần tiền | Trước mã | Phân bổ giảm | Tiền hàng thực trả |
|---|---:|---:|---:|
| A, hai chiếc | 600.000đ | 60.000đ | 540.000đ |
| Mỗi chiếc A | 300.000đ | 30.000đ | 270.000đ |
| B | 400.000đ | 40.000đ | 360.000đ |
| Tổng hàng | 1.000.000đ | 100.000đ | 900.000đ |
| Quà G | 0đ | 0đ | 0đ |

Tổng cần thu là **900.000 + 30.000 = 930.000đ**. Mục C và A trong S10 không tăng nền xét mã, không tăng số quà và không tăng lượng giữ.

Nếu đơn giỏ được chấp nhận trước, nó cam kết A:2/B:1/G:1. Một lượt Mua ngay B tạo sau đó không còn chiếc B nào để cam kết. Lượt đó phải báo không thể mua theo lượng yêu cầu hoặc đề xuất phương án mới để khách quyết định; không được nhận thêm tiền và hứa giao một chiếc B thứ hai.

Nếu sau thu/giao đủ khách trả B theo chính sách bảo lưu của ca này, phần tiền hàng được hoàn là **360.000đ**, không phải giá lẻ 400.000đ. Quyền quà sau trả phải được quyết định riêng theo chính sách đã chốt; không tự lấy giá tham khảo G trừ vào hoàn.

### 7.3. Nhánh N: khách Mua ngay B trước

Nhánh này bắt đầu lại từ dữ kiện mục 7.1, không cộng thêm đơn R.

Khách bấm Mua ngay B:1, tạo lượt I-BN01. Phạm vi của lượt chỉ có B:1:

- Tiền hàng trước mã: 400.000đ.
- Không đủ ngưỡng M100: giảm 0đ, dù G10 đang có 1.000.000đ.
- Không đủ ngưỡng quà G.
- Phí giao: 20.000đ.
- Tổng cần thu: **420.000đ**.
- Khi chấp nhận thành O-BN01, cam kết B:1 duy nhất cho lượt này.

Sau đó G10 vẫn lưu A:2/B:1. Nó không được tiếp tục hiển thị B “đã giữ cho bạn” chỉ vì cùng khách có O-BN01. Khi xét mua G10, B không còn khả dụng. Khách phải thấy dòng bị ảnh hưởng và quyết định sửa phạm vi.

Nếu khách chọn **chuyển B của G10 sang lưu**, G10 còn A:2:

- Tiền hàng 600.000đ, không đủ M100.
- Không có quà G.
- Tổng cần thu theo phí giao mẫu của giỏ là **630.000đ**.
- S10 có thêm mục B tương ứng, nhưng mục đó không có hàng giữ.
- Giá trị đã chốt của O-BN01 vẫn 420.000đ; sửa G10 không sửa đơn này.

Giả sử O-BN01 được thu/giao đủ rồi khách trả B theo giả định mục 7.1. Quyền hoàn hàng của đơn này là **400.000đ**, khác 360.000đ của nhánh R. Cùng SKU nhưng khác phạm vi mua và bản phân bổ lịch sử nên số hoàn hợp lệ khác nhau. Xóa B khỏi S10 không làm mất quyền hoàn 400.000đ.

### 7.4. Nhánh S: đưa A từ lưu vào giỏ

Đây là một ca độc lập: G10 ban đầu còn A:2/B:1 và B vẫn còn khả dụng. Khách chọn Đưa vào giỏ mục A:1 trong S10, cùng chào bán/cấu hình với L-A.

Nếu quy tắc cho gộp, giỏ mới có A:3/B:1, tiền trước mã là 1.300.000đ. Chỉ một lần chuyển được cộng thêm một chiếc A. Không lấy giá 300.000đ đã lưu làm một giá được bảo đảm; trong ca này giả sử giá hiện tại chưa đổi.

M100 chia 100.000đ theo tỷ trọng 900.000:400.000. Nếu dùng phần nguyên trước, phần dư lớn hơn nhận đồng còn lại:

| Dòng | Giảm lý tưởng | Giảm chốt | Tiền hàng sau mã |
|---|---:|---:|---:|
| A, ba chiếc | 69.230,769…đ | 69.231đ | 830.769đ |
| B | 30.769,230…đ | 30.769đ | 369.231đ |
| Tổng | 100.000đ | 100.000đ | 1.200.000đ |

Ở A, chia đều 69.231đ cho ba đơn vị được 23.077đ giảm/chiếc; mỗi A thực trả 276.923đ. Tổng cần thu là **1.230.000đ** nếu phí giao vẫn 30.000đ và quyền quà vẫn như giả định. Hai tab gửi lại cùng mã chuyển không được làm A thành lượng 4.

Không dùng số hoàn của nhánh R hay N cho nhánh S. Mỗi cam kết cần sổ phân bổ riêng.

### 7.5. Sản phẩm bàn giao: một hồ sơ đầu-cuối của nhánh N

Bảng sau triển khai riêng nhánh N thành kết quả có thể bàn giao cho thiết kế và kiểm thử. Dùng đúng K/G10/S10/I-BN01/O-BN01; không cộng đơn 930.000đ của nhánh R hoặc 1.230.000đ của nhánh S. Bản giỏ đầu vào là G10-v1, gồm A:2/B:1 đang chọn. Khách đồng ý Q-BN01 cho riêng B:1 với tổng 420.000đ. Không có giữ khi chỉ xem giỏ hoặc danh sách lưu.

Chốt bổ sung cho ca N: chấp nhận lúc 10:00 chuyển B:1 vào nghĩa vụ giữ của O-BN01, chờ thu đến trước 10:15; nếu thu đủ được xác nhận trong hạn thì chuyển sang nghĩa vụ thực hiện, không giải phóng hàng chỉ vì đồng hồ chờ thu cũ đến hạn. Mọi mốc dưới cùng một ngày, UTC+7. Trong ca trả B, hàng được nhận vào khu kiểm tra, chưa tự làm khả dụng để bán lại; phí đã thực hiện không hoàn.

| Mốc | Sự kiện và bản quyết định | Nguồn ý định và cam kết hàng | Kết quả tiền của riêng O-BN01 |
|---|---|---|---|
| CS00, 09:58 | Xem G10-v1 và S10; mở I-BN01 | G10 A:2/B:1; S10 C:1/A:1; chưa giữ B cho nguồn nào | Q-BN01 gồm B 400.000đ + phí 20.000đ, không M100/G; chưa thu |
| CS01, 10:00 | Chấp nhận I-BN01/Q-BN01 thành O-BN01 | B:1 được cam kết một lần; G10 và S10 giữ nguyên; B khả dụng còn 0 | Nghĩa vụ thu 420.000đ; chưa gọi là đã thu |
| CS02, 10:01 | Mất phản hồi, gửi lại I-BN01 cùng nội dung | Trả O-BN01 và trạng thái thật, không tạo đơn hay giữ B lần hai | Vẫn một nghĩa vụ thu, không phát sinh thu lặp |
| CS03, 10:02 | Xác nhận thực thu đủ trong hạn | B tiếp tục dành cho thực hiện O-BN01; hạn chờ thu 10:15 không còn là lệnh giải phóng | Thu thành công 420.000đ, hoàn 0đ |
| CS04, 10:05 | Khách chuyển B khỏi G10 sang lưu bằng CH-B01; phản hồi mất rồi gửi lại | G10-v2 chỉ còn A:2; S10 có thêm đúng một mục B; O-BN01 không đổi | Giỏ v2 dự kiến 630.000đ, không mã/quà, nhưng chưa có đơn/thu cho giỏ; không cộng vào tiền O-BN01 |
| CS05, 10:08 rồi 10:30 | Tab cũ chốt G10-v1 bị từ chối; sau đó O-BN01 xuất và giao B | Không tạo cam kết giỏ lỗi thời; B đã xuất không còn giữ chờ thu; S10 vẫn chỉ ghi nhớ | Không thu thêm cho tab cũ; O-BN01 vẫn thu 420.000đ |
| CS06, sau giao | R-BN01 nhận và chấp nhận trả đúng B; gửi HT-BN01, khách gửi lại hồ sơ từ trang giỏ | Nhận B vào khu kiểm tra một lần; G10-v2 và mục B lưu không tự xóa; một quyền trả của đúng đơn | Duyệt 400.000đ, đang xử lý 400.000đ, thành công 0đ; hạn mức mới cho cùng quyền còn 0đ |
| CS07, kết quả hoàn | HT-BN01 được xác nhận thành công hai lần | Không nhận trả thêm B hoặc mở lại quyền; không tự thêm hàng vào giỏ | Thành công lũy kế 400.000đ, đang xử lý 0đ, ròng 20.000đ = phí giao đã thực hiện |

**Bộ quyết định tối thiểu để bàn giao:** (1) I-BN01 chỉ chứa B:1 với đúng chào bán/cấu hình; (2) Q-BN01 không dùng A ở G10 hay C/A ở S10 để đạt ngưỡng; (3) O-BN01 giữ liên kết một ý định, một bản tiền và một đơn vị B; (4) CH-B01 ghi nguồn G10-v1, đích S10, lượng chuyển B:1 và kết quả G10-v2; (5) R-BN01/HT-BN01 liên kết đúng đơn vị B của O-BN01 với căn cứ 400.000đ, nguồn thu và trạng thái hoàn. Đây là dữ kiện nghiệp vụ cần có, không buộc một thiết kế bảng hay cấu trúc API cụ thể.

Bất biến của ca: G10-v2 có tổng dự kiến 630.000đ không có nghĩa tổng thu khách đã thành 1.050.000đ. Chỉ O-BN01 được chấp nhận và thu trong lịch sử này. Sau CS07, 420.000 − 400.000 = 20.000đ; không dùng giá hoàn 360.000đ của nhánh R và không trừ giá tham khảo của một quà chưa từng được cấp cho N.

### 7.6. Bốn lý do thiết kế và nhánh biên cần giữ riêng

1. **Tách nguồn khỏi phạm vi:** ghi nguồn Mua ngay nhưng chốt riêng B:1, vì tên hành trình không cho phép lấy thêm hàng giỏ hoặc dùng ngưỡng của mục lưu. Nhờ đó Q-BN01 có 420.000đ giải thích được.
2. **Dùng bản nguồn cho thao tác chuyển:** CH-B01 trả G10-v2 ổn định khi gửi lại, vì phản hồi mất không phải thêm một mục B hoặc xóa tiếp A. Tab dùng v1 phải cập nhật trước đặt.
3. **Phân xử nguồn lực xuyên luồng:** G10 còn B trên màn hình không tạo B thứ hai. Cam kết I-BN01 thắng hàng cuối phải làm lượt mua từ giỏ thấy thiếu, dù hai lượt cùng khách.
4. **Giữ căn cứ sau bán ở đơn:** R-BN01 dùng 400.000đ của đơn N, vì xóa mục lưu, sửa G10 hoặc giá hiện tại không thay đổi số khách đã trả cho đơn vị đó; khoản hoàn đang chờ vẫn chiếm hạn mức.

**Nhánh biên L, thay CS03 trở đi:** không có xác nhận thu trước 10:15, không gia hạn, B được giải phóng đúng một lần rồi thuộc một đơn khác. Lúc 10:18 có khoản thực thu muộn 420.000đ, thông báo được nhận lặp. Theo chính sách không tiếp tục khi mất hàng, chỉ ghi một khoản thu và một nghĩa vụ hoàn đủ 420.000đ. Khi còn chờ thì chưa gọi đã hoàn; sau xác nhận thành công, ròng 0đ. Không giữ phí 20.000đ như CS07, vì L chưa giao hàng. Không cộng tồn, tiền hoặc kết quả L vào lịch sử N thành công ở trên.

### 7.7. Tiêu chí Given–When–Then của sản phẩm mẫu

| Mã | Given | When | Then |
|---|---|---|---|
| CS-G1 | G10-v1 có A:2/B:1; S10 có C:1/A:1 | Mở Mua ngay B:1 | Q-BN01 chỉ B, không M100/G, tổng 420.000đ; giỏ/lưu không đổi |
| CS-G2 | B cuối khả dụng, khách đồng ý Q-BN01 | Chấp nhận I-BN01 rồi gửi lại cùng nội dung | Một O-BN01, một B cam kết, một nghĩa vụ thu 420.000đ |
| CS-G3 | O-BN01 được thu đủ lúc 10:02, trước hạn 10:15 | Đồng hồ chờ thu cũ đến hạn | Không giải phóng B đang dành thực hiện chỉ vì hạn chờ thu cũ |
| CS-G4 | CS03 đã xảy ra, CH-B01 chưa làm | Chuyển B ở G10 sang lưu, rồi gửi lại CH-B01 | G10-v2 A:2 dự kiến 630.000đ; một mục B lưu; O-BN01 vẫn 420.000đ |
| CS-G5 | G10 đã là v2 nhưng tab khác giữ v1 | Gửi đặt giỏ theo v1 | Không nhận đơn A/B mới; trả thay đổi phạm vi cần xác nhận, không mượn B của O-BN01 |
| CS-G6 | N đã thu/giao đủ và chấp nhận R-BN01, HT-BN01 còn chờ | Cùng hồ sơ gửi từ màn hình giỏ hoặc đơn | Trả một hồ sơ; đang xử lý 400.000đ vẫn chiếm hạn mức, không phát sinh khoản thứ hai |
| CS-G7 | HT-BN01 đang chờ | Nhận hai thông báo thành công cùng giao dịch | Thành công 400.000đ một lần, ròng 20.000đ; không tự dọn giỏ/lưu hoặc tăng tồn bán được |
| CS-G8 | Nhánh L đã hết giữ và B thuộc đơn khác | Xác nhận thực thu muộn 420.000đ tới lặp | Không hồi sinh B; một nghĩa vụ hoàn 420.000đ, cuối cùng ròng 0đ khi hoàn đã thành công |

## 8. Giá, ưu đãi và tiền hoàn phải theo đúng phạm vi mua

### 8.1. Nền xét và tập nhận giảm không luôn giống nhau

Trong bài, M100 xét và giảm cho A/B. Sản phẩm thực có thể cho C tham gia ngưỡng nhưng không nhận giảm, hoặc loại một nhà bán. Do đó, đặc tả mỗi lượt mua nên chỉ ra ít nhất:

1. Tập hàng tham gia lần mua.
2. Tập hàng đóng góp vào điều kiện.
3. Tập hàng được nhận từng khoản giảm/quà.
4. Thứ tự áp các lớp giá và cách làm tròn.
5. Mốc dữ liệu được chốt.
6. Tác động khi sửa phạm vi, hủy hoặc trả một phần.

Không dùng một trường “tổng giỏ” mơ hồ cho cả tổng lưu, tổng chọn và tổng đã chấp nhận.

### 8.2. Các quyền hữu hạn có thể dùng chung qua các luồng

Giỏ thường và Mua ngay độc lập về phạm vi không có nghĩa độc lập về nguồn quyền. Khách có 5.000 điểm khả dụng hoặc một lượt mã theo tài khoản thì mọi lượt mua liên quan phải cùng tôn trọng nguồn đó.

Ví dụ hai lượt đều muốn đổi 4.000 trong tổng 5.000 điểm. Không được cho cả hai giữ 4.000 chỉ vì một lượt có nguồn giỏ và một lượt có nguồn Mua ngay. Kết quả có thể là một lượt giữ thành công, lượt còn lại phải nhận báo giá mới hoặc không tiếp tục với cấu hình quyền cũ. Không được tự thêm tiền mặt thay điểm mà chưa cho khách thấy và đồng ý.

### 8.3. Dòng lưu không tạo “tiền ảo” để đủ ưu đãi

Ba cách sai cần loại khỏi yêu cầu:

- Cộng mục lưu vào ngưỡng nhưng không thu tiền mục đó.
- Dùng tổng giỏ cũ để áp mã cho một món Mua ngay.
- Giữ quà của bản giỏ đủ ngưỡng sau khi chuyển món điều kiện sang lưu.

Cách đúng là tính lại kết quả cho phạm vi đang mua và giải thích quyền nào đã thay đổi. Nếu có chương trình xuyên nhiều đơn, đó là chính sách tích lũy riêng, phải nêu sự kiện ghi nhận và hoàn đảo; không tự suy từ việc khách có nhiều ý định.

### 8.4. Hoàn theo đơn, không theo nơi khách đang để món hàng

Sau mua, cùng B có thể còn trong giỏ, còn ở danh sách lưu, hoặc đã biến mất khỏi cả hai. Điều đó không quyết định số được hoàn. Căn cứ là:

- Đơn và đơn vị được chấp nhận trả.
- Tiền thực trả phân bổ cho đơn vị đó.
- Chính sách bảo lưu hoặc điều chỉnh quyền lợi đã chốt.
- Phần đã hoàn thành công và phần đang xử lý chiếm hạn mức.
- Nguồn thu thực và cách hoàn phù hợp.

Với O-BN01 đã thu 420.000đ, duyệt hoàn B 400.000đ thì khi hoàn đang chờ, không được mở thêm một khoản 400.000đ chỉ vì yêu cầu xuất phát từ màn hình giỏ thay vì màn hình đơn. Hai thông báo thành công cùng khoản hoàn chỉ làm hoàn lũy kế thành 400.000đ một lần; tiền ròng còn 20.000đ theo giả định phí không hoàn.

## 9. Tồn cuối, đồng thời và yêu cầu gửi lại phải nhìn xuyên nguồn ý định

### 9.1. Một đơn vị vật lý chỉ thuộc một cam kết tại một thời điểm

Giỏ thường và Mua ngay có thể cùng hiển thị B:1 nhưng chỉ một chiếc B khả dụng. Bên thắng là kết quả phân xử nguồn lực theo mốc đã quy định, không phải màn hình có nút “nhanh” hơn.

Các kết quả cần quan sát:

- Lượt nào giữ/cam kết được B:1.
- Lượt thua không tăng lượng giữ hoặc tạo nghĩa vụ đủ hàng giả.
- Nếu giữ một phần tài nguyên thất bại, phần đã giữ được giải quyết nhất quán theo chính sách.
- Danh sách lưu không chiếm B chỉ vì có mục B.
- Khi hết hạn, chỉ giải phóng phần còn giữ của chính lượt đó, không cộng ngược lượng đã xuất hoặc đang thuộc đơn khác.

### 9.2. Tách nhận diện ý định khỏi nhận diện yêu cầu lặp

| Tình huống | Cách hiểu nghiệp vụ | Kết quả đúng |
|---|---|---|
| Bấm lại do mất phản hồi, cùng mã lượt và cùng nội dung | Gửi lại chính yêu cầu cũ | Trả kết quả/trạng thái cũ, không thêm đơn/giữ/thu |
| Bấm Mua ngay lần mới có xác nhận mới | Có thể là ý định mua mới | Kiểm tra nguồn lực như giao dịch mới; không tự bỏ vì cùng SKU |
| Cùng mã yêu cầu nhưng đổi cấu hình hoặc lượng | Nội dung không còn tương ứng ý định cũ | Báo xung đột, không âm thầm coi là cùng kết quả |
| Đưa mục lưu vào giỏ, phản hồi mất, gửi lại | Một lần chuyển đang được tra lại | Không cộng lượng thêm lần nữa |
| Gửi sửa giỏ cũ sau khi đơn đã chấp nhận | Sửa nguồn ý định, không sửa đơn | Trả trạng thái phù hợp; không tạo lần đặt mới |

Không lấy thời điểm bấm nút hoặc SKU làm khóa duy nhất của ý định. Một ý định có thể nhận nhiều yêu cầu gửi lại; một SKU có thể thuộc nhiều ý định được khách chủ động tạo.

### 9.3. Hai tab và bản giỏ lỗi thời

Tab một chuyển B sang lưu, tạo G10 bản mới chỉ còn A. Tab hai vẫn giữ báo giá có A/B và M100. Với chính sách bám bản giỏ trong bài, tab hai phải được yêu cầu cập nhật/xác nhận lại, không chấp nhận bản cũ chỉ vì tổng trên màn hình trông hợp lý.

Nếu đồng thời có lượt Mua ngay độc lập, sửa G10 không tự đóng lượt đó. Cần cho khách phân biệt “giỏ vừa thay đổi” với “lượt Mua ngay của B vẫn đang mở”.

### 9.4. Tiền đến muộn không hồi sinh ý định đã hết quyền thực hiện

Giả sử I-BN01 hết hạn giữ, B được giải phóng rồi thuộc đơn khác. Sau đó có xác nhận thực thu 420.000đ cho I-BN01. Không được:

- Cướp lại B từ đơn khác.
- Xem mục B trong danh sách lưu là nguồn hàng thay thế.
- Tự mở một đơn giỏ thường để hợp thức hóa khoản thu.
- Coi thông báo lặp là khoản thu mới.

Theo nhánh mẫu **không thực hiện tiếp khi đã mất hàng**, ghi nhận khoản tiền thực thu muộn và hoàn đủ 420.000đ một lần theo nghĩa vụ riêng. Phí giao 20.000đ không được giữ lại như nhánh đã giao hàng, vì ở đây không thực hiện giao. Khi hoàn chưa có kết quả phải thể hiện đang chờ; không báo đã hoàn chỉ vì đã gửi yêu cầu.

## 10. Luồng quyết định và dữ liệu để người mua, vận hành cùng đối chiếu

### 10.1. Sơ đồ phân luồng theo ý định

```mermaid
flowchart TD
    A["Khách chọn hành động với hàng cụ thể"] --> R{"Yêu cầu có kết quả hoặc đang xử lý?"}
    R -->|"Cùng mã và nội dung"| T["Trả đúng kết quả cũ, không tạo tác động mới"]
    R -->|"Cùng mã nhưng khác nội dung"| X["Báo xung đột, không tạo tác động mới"]
    R -->|"Ý định hoặc thao tác mới"| B{"Nguồn ý định nào?"}
    B -->|"Giỏ thường"| C["Lấy đúng bản giỏ và phần chọn mua"]
    B -->|"Mua ngay"| D["Tạo hoặc tra lượt mua độc lập"]
    B -->|"Lưu mua sau"| E["Lưu hoặc chuyển theo phạm vi đã chọn"]
    E --> F["Không thu tiền, không hứa giữ hàng"]
    C --> G["Kiểm tra cấu hình, lượng, giá và quyền"]
    D --> G
    G --> H{"Bản phạm vi và tiền còn hợp lệ?"}
    H -->|"Không"| I["Hiển thị thay đổi và chờ quyết định mới"]
    H -->|"Có"| J["Phân xử hàng và quyền hữu hạn"]
    J --> K{"Đủ điều kiện chấp nhận?"}
    K -->|"Không"| I
    K -->|"Có"| L["Chấp nhận một cam kết cho một ý định"]
    L --> M["Theo dõi thu, giao, hủy hoặc trả trên đơn"]
```

Đường E–F không dẫn thẳng đến chấp nhận đơn. Muốn mua từ danh sách lưu, khách cần hành động đưa vào giỏ hoặc Mua ngay theo phương án được hỗ trợ, rồi đi qua kiểm tra tương ứng.

Sơ đồ cũng không ngụ ý mỗi lần mở màn hình phải tạo ý định mới. Nếu khách đang tra một kết quả chưa rõ, bước D phải nhận ra và trả trạng thái chính lượt cũ.

### 10.2. Sổ quyết định tối thiểu

| Nhóm dữ kiện | Cần trả lời được | Ví dụ trong ca N |
|---|---|---|
| Nguồn và định danh | Đang xét ý định nào, không phải chỉ SKU nào? | I-BN01 từ Mua ngay, khác G10 |
| Phạm vi | Hàng/cấu hình/nhà bán/lượng nào đang mua? | B:1, không có A/C |
| Bản tiền và quyền | Vì sao có/không có mã, quà, điểm? | 400.000đ dưới ngưỡng M100/G |
| Chấp thuận | Khách đã đồng ý bản nào? | Q-BN01, tổng 420.000đ |
| Cam kết nguồn lực | B được giữ cho ai, lượng nào và đến mốc nào? | B:1 của I-BN01 trước chuyển thực hiện |
| Kết quả đặt | Đơn nào gắn với ý định? | Một O-BN01 |
| Tác động nguồn | Giỏ và danh sách lưu có đổi không? | G10 giữ nguyên đến khi khách chuyển B |
| Thu và hoàn | Tiền thực đã đi đến đâu? | Thu 420.000đ; hoàn hàng 400.000đ khi đủ điều kiện |
| Dấu vết lặp | Yêu cầu nào đang tra lại kết quả? | Gửi lại cùng I-BN01 không tạo mới |
| Giải thích ngoại lệ | Khách phải quyết định gì tiếp? | B hết ở G10; bỏ/chuyển lưu hoặc chờ điều kiện mới |

Chỉ thu và giữ dữ kiện cần giải thích hành vi này. Không cần gom thêm lịch sử không liên quan của khách để phân biệt ba nguồn ý định.

### 10.3. Thông điệp nên nói đến phạm vi và kết quả

| Tình trạng | Thông điệp có ích | Thông điệp dễ gây hiểu nhầm |
|---|---|---|
| Mở Mua ngay B | “Bạn đang mua 1 túi B. Giỏ hiện tại không thay đổi.” | “Tiếp tục với giỏ hàng” khi không rõ giỏ nào |
| Chuyển B sang lưu | “Đã chuyển B khỏi giỏ; mã M100 không còn đủ điều kiện.” | “Đã lưu” nhưng tổng cũ vẫn còn |
| Đưa mục lưu vào giỏ thất bại | “Chưa thêm được cấu hình này. Mục vẫn được lưu.” | “Đã chuyển” rồi món biến mất |
| B hết sau khi mua ở luồng khác | “B trong giỏ chưa được giữ và hiện không đủ hàng.” | “Bạn đã có B trong giỏ nên vẫn mua được” |
| Không rõ kết quả đặt | “Đang kiểm tra lượt mua này; chưa cần đặt lại.” | “Thử mua lại” tạo một ý định mới không cảnh báo |
| Tiền muộn cần hoàn | “Đã nhận tiền nhưng không thể thực hiện; khoản hoàn đang xử lý.” | “Đơn thành công” hoặc “đã hoàn” khi chưa có xác nhận |

Không để thông điệp thành cam kết vượt kết quả thật. Nếu chỉ kiểm tra thấy hàng khả dụng tại lúc xem, không gọi là “đã giữ”.

## 11. Tiêu chí nghiệm thu theo kết quả nhìn thấy được

Các tiêu chí sau dùng chính sách mẫu đã nêu. Một bộ yêu cầu thực cần thay dữ kiện và lựa chọn thiết kế, nhưng phải giữ tính kiểm chứng theo phạm vi, lượng, tiền và quyền.

| Mã | Given / Khi có dữ kiện | When / Hành động hoặc sự kiện | Then / Kết quả phải quan sát được |
|---|---|---|---|
| AC01 | G10 có A:2/B:1, S10 có C:1/A:1 | Xem tổng giỏ được chọn | Tổng hàng 1.000.000đ; không cộng C/A trong S10 |
| AC02 | G10 đủ M100 như mục 7.1 | Tính báo giá giỏ | A giảm 60.000đ, B giảm 40.000đ, hàng thực trả 900.000đ |
| AC03 | Cùng dữ kiện AC02, phí 30.000đ | Khách xem phạm vi trước xác nhận | Thu 930.000đ, gồm A:2/B:1/G:1; mục lưu không tham gia |
| AC04 | G10 còn nguyên | Bấm Mua ngay B:1 | Tạo/tiếp tục phạm vi riêng chỉ B:1; G10 không bị thay bằng chỉ B |
| AC05 | I-BN01 chỉ B:1, giá 400.000đ | Đề xuất dùng M100 | Không đủ ngưỡng; không mượn 600.000đ A từ G10 |
| AC06 | I-BN01 như AC05, phí 20.000đ | Xem báo giá Mua ngay | Tổng 420.000đ, không quà G; phạm vi được trình bày rõ |
| AC07 | B chỉ còn 1, hai lượt tranh cùng nguồn | I-BN01 được chấp nhận trước | Chỉ một B được cam kết cho I-BN01; G10 chưa có B giữ |
| AC08 | O-BN01 đã cam kết B, G10 vẫn lưu B | Khách muốn chốt G10 | Thấy thiếu B; không được chấp nhận đủ A/B theo báo giá cũ |
| AC09 | G10 như AC08, khách chọn chuyển toàn bộ B sang lưu | Thao tác chuyển thành công | G10 còn A:2, tổng 630.000đ theo giả định; không M100/G |
| AC10 | AC09 đã thành công nhưng phản hồi bị mất | Gửi lại cùng mã chuyển | Không tạo mục trùng hoặc tiếp tục trừ lượng giỏ lần nữa |
| AC11 | G10 A:2/B:1 và S10 A:1 tương đương | Đưa A từ lưu vào giỏ thành công | A thành 3, không thành 4 khi gửi lại; xử lý mục lưu đúng chính sách |
| AC12 | Giỏ A:3/B:1 của nhánh S | Phân bổ M100 | Giảm A 69.231đ, B 30.769đ; tổng giảm đúng 100.000đ |
| AC13 | Mục lưu có biến thể đã ngừng bán | Đưa vào giỏ | Không tự đổi màu/nhà bán; mục vẫn còn để khách quyết định |
| AC14 | Tab một chuyển B sang lưu, tab hai giữ báo giá cũ của G10 | Tab hai gửi chốt bản cũ | Không đặt với phạm vi lỗi thời; trả thay đổi cần xác nhận |
| AC15 | O-BN01 đã được chấp nhận | Khách xóa B khỏi giỏ hoặc S10 | Đơn không tự hủy, không tự giảm giá trị hoặc lượng |
| AC16 | G10 và I-BN01 là hai phạm vi, cùng nguồn điểm 5.000 | Cả hai muốn giữ 4.000 điểm | Tổng giữ không vượt 5.000; lượt không đủ phải có kết quả rõ |
| AC17 | Yêu cầu I-BN01 mất phản hồi, có thể đã tạo O-BN01 | Gửi lại cùng nội dung/mã ý định | Trả cùng đơn/trạng thái; không thêm giữ, thu hoặc đơn |
| AC18 | Cùng mã yêu cầu I-BN01 nhưng nội dung đổi B:1 thành B:2 | Gửi lại | Báo xung đột nội dung; không coi là một yêu cầu tương đương |
| AC19 | Khách chủ động tạo ý định B mới khác I-BN01 | Xác nhận một lần mua mới | Xét nguồn lực như ý định mới; không tự bỏ chỉ vì cùng SKU |
| AC20 | Nhánh N đã thu/giao đủ, B được chấp nhận trả, phí không hoàn | Tính hoàn hàng | 400.000đ theo O-BN01, không lấy 360.000đ của nhánh R |
| AC21 | Hoàn 400.000đ của AC20 đang chờ | Gửi yêu cầu qua một màn hình khác | Không tạo nghĩa vụ thứ hai; khoản chờ vẫn chiếm hạn mức |
| AC22 | Khoản hoàn AC20 được xác nhận thành công hai lần | Nhận thông báo lặp | Tổng hoàn 400.000đ một lần; tiền ròng 20.000đ |
| AC23 | I-BN01 hết giữ, B thuộc giao dịch khác, thực thu muộn 420.000đ | Xử lý nhánh không thực hiện tiếp | Không lấy lại B; hoàn đủ 420.000đ một nghĩa vụ, không giữ phí giao |
| AC24 | Giỏ thường mua một phần và đồng thời có lượng mới được thêm | Dọn phần mua thành công | Chỉ dọn đúng phần đã chuyển cam kết theo bản liên quan; không xóa ý định mới |

**Điểm nghiệm thu quan trọng:** AC20 và AC23 là hai ca khác nhau. Ca đã giao có giả định phí không hoàn nên giữ 20.000đ; ca không thực hiện vì hết hàng sau giữ hết hạn phải hoàn toàn bộ 420.000đ theo nhánh mẫu. Không cộng hoặc trộn kết quả của hai ca.

## Lỗi thường gặp và cách sửa

| Sai lầm | Biểu hiện hoặc hệ quả | Cách sửa yêu cầu |
|---|---|---|
| Coi Mua ngay là “đặt toàn bộ giỏ” mà không nói rõ | Khách bị thu thêm các món cũ ngoài ý định hiện tại | Chốt phương án Mua ngay và hiển thị tập hàng trước xác nhận |
| Mua ngay xóa giỏ cũ để dễ triển khai | Mất lượng, cấu hình hoặc lựa chọn khách đang cân nhắc | Tách phạm vi mua và hành động dọn/chuyển giỏ |
| Cộng mục lưu vào ngưỡng mã | Món không mua giúp tạo khoản giảm không hợp lệ | Xác định tập được chọn, tập xét và tập nhận riêng |
| Mặc định lưu mua sau có giữ hàng | Khách được hứa món cuối dù chưa có giữ | Ghi rõ mức cam kết và mốc giữ; hiển thị khả năng hiện tại trung thực |
| Tái dùng mã/quà của giỏ cũ cho Mua ngay | I-BN01 được giảm M100 dù chỉ có 400.000đ | Xét lại từng quyền theo phạm vi mới và nguồn lượt chung |
| Tự thay cấu hình ngừng bán khi chuyển từ lưu | Màu/nhà bán khác bị thêm mà khách không biết | Giữ mục cũ, giải thích không mua được và chờ lựa chọn mới |
| Xóa mục lưu trước khi thêm giỏ thành công | Khách mất dấu món nhưng giỏ không có hàng | Chỉ hoàn tất chuyển khi kết quả đích rõ, xử lý gửi lại ổn định |
| Dùng SKU làm căn cứ chống lặp duy nhất | Một lần mua mới bị bỏ hoặc một lần gửi lại tạo thêm đơn | Nhận diện ý định/yêu cầu, phạm vi và nội dung tương ứng |
| Nhân đôi nguồn điểm theo luồng | Giỏ và Mua ngay cùng tiêu quá điểm khả dụng | Phân xử quyền hữu hạn xuyên tất cả lượt mua của chủ thể |
| Sửa giỏ sau đặt để ngầm hủy đơn | Kho vẫn giao nhưng màn hình giỏ tưởng đã bỏ | Tách sửa ý định khỏi sửa/hủy cam kết đơn |
| Dọn giỏ theo ảnh chụp cũ không đối chiếu phiên bản | Xóa cả lượng khách vừa thêm từ tab khác | Dọn đúng phần đã mua và xử lý xung đột bản nguồn |
| Hoàn theo giá đang hiện ở danh sách lưu | Cùng B bị hoàn 400.000đ thay vì 360.000đ của đơn giỏ | Dùng phân bổ lịch sử của đúng đơn/đơn vị được trả |
| Tiền đến muộn làm sống lại giữ đã hết | Một chiếc B bị hứa cho hai người | Kiểm tra trạng thái thực; nhánh không thực hiện hoàn tiền một lần |
| Đóng tab được coi là hủy chắc chắn | Giữ không giải phóng đúng hạn hoặc đơn bị hủy nhầm | Dùng sự kiện/hạn nghiệp vụ đáng tin; cho phép tra kết quả lượt cũ |

Các bảng so sánh, trạng thái và tiêu chí phải cùng dùng một phương án sản phẩm. Nếu đội sản phẩm đổi từ Mua ngay độc lập sang dùng giỏ hiện tại, cần cập nhật cả lượng còn lại, chống lặp, dọn giỏ, tính tiền và cách giải thích, không chỉ màn hình đầu.

## Bài thực hành

Bốn bài dưới đây là các ca **độc lập**, không cộng tồn, tiền, điểm hoặc quyền của bài trước vào bài sau. Hãy lập phạm vi, kết quả tiền và tác động nguồn trước khi mở phần đối chiếu.

### Bài 1. Một số tiền quảng bá, hai tập mua khác nhau

Giỏ G-A có P:2, mỗi P 200.000đ, và Q:1 giá 350.000đ; tất cả đang chọn. Danh sách lưu có R:1 giá 300.000đ. Mã K75 giảm 75.000đ khi tiền hàng trong cùng phạm vi trước mã đạt 700.000đ, P/Q cùng nhận giảm theo tỷ lệ; R không tham gia khi chỉ lưu. Phí giao giỏ 25.000đ.

Mua ngay độc lập chỉ Q:1 có phí giao 15.000đ. Không có giảm khác, không quà, không giữ hàng chỉ vì hiển thị. Giả sử các mặt hàng đủ khả dụng. Khi trả hàng sau đã thu/giao đủ, bảo lưu giá các món giữ và không hoàn phí giao đã thực hiện.

Yêu cầu:

1. Lập tập tham gia và tổng cần thu nếu khách đặt giỏ G-A.
2. Tính phân bổ K75 cho hai P và Q.
3. Tính báo giá nếu khách chỉ Mua ngay Q; giải thích vì sao mục R lưu và P ở giỏ không giúp lượt này đủ ngưỡng.
4. So sánh số hoàn cho một Q giữa hai phương án đã thu/giao đủ.
5. Nêu tác động lên G-A khi Mua ngay Q thành công theo chính sách độc lập.

<details>
<summary>Phần tự đối chiếu bài 1</summary>

1. G-A có P:2/Q:1, tiền hàng 750.000đ; R không tham gia. Đủ K75, hàng thực trả 675.000đ, cộng phí 25.000đ thành **700.000đ**.
2. P tổng 400.000đ chiếm 400/750 nên giảm 40.000đ; mỗi P giảm 20.000đ và thực trả 180.000đ. Q giảm 35.000đ, thực trả **315.000đ**. Tổng giảm 75.000đ; tổng hàng sau mã 360.000 + 315.000 = 675.000đ.
3. Mua ngay chỉ Q:1 là 350.000đ, chưa đạt 700.000đ. Không có K75; tổng thu **365.000đ** gồm phí 15.000đ. P không nằm trong phạm vi lượt này; R chỉ là mục lưu. Không cộng hai nguồn đó vào ngưỡng.
4. Q của đơn giỏ được hoàn hàng **315.000đ**; Q của đơn Mua ngay được hoàn hàng **350.000đ**. Trong giả định của bài, phí đã giao không hoàn. Giá SKU giống nhau không thay thế phân bổ riêng của mỗi đơn.
5. G-A không tự bị xóa Q hoặc đổi lựa chọn. Có thể đề nghị khách dọn Q bằng hành động riêng. Dòng Q còn trong G-A phải xét khả năng mua hiện tại nếu khách đặt tiếp; không coi Q đó đã giữ theo đơn Mua ngay.

</details>

### Bài 2. Chuyển mục lưu, tab cũ và chiếc hàng cuối

Giỏ G-B bản 5 có M:1 giá 500.000đ và N:1 giá 300.000đ, đang chọn cả hai. Mã K80 giảm 80.000đ khi tiền hàng được chọn trước mã đạt 800.000đ; M/N nhận theo tỷ lệ. Phí giao giỏ 20.000đ, không có quà.

N còn một chiếc khả dụng. Lượt Mua ngay I-N của cùng khách chỉ N:1, phí 10.000đ, không đủ K80. Khi chấp nhận đặt phải cam kết đủ hàng. Mua ngay độc lập và không sửa G-B. Lượt mua giỏ trước chấp nhận phải dùng đúng bản giỏ hiện tại.

Diễn biến:

- I-N được chấp nhận trước và cam kết N:1.
- Khách ở tab một chuyển toàn bộ N từ G-B sang lưu, tạo giỏ bản 6.
- Phản hồi chuyển bị mất; tab một gửi lại cùng mã chuyển.
- Tab hai gửi yêu cầu đặt theo báo giá của giỏ bản 5.
- Sau đó khách cố đưa N từ lưu về giỏ; giả sử giá không đổi nhưng N vẫn không khả dụng.

Yêu cầu:

1. Tính tổng cần thu của I-N và của G-B bản 6.
2. Nêu kết quả của yêu cầu chuyển gửi lại và yêu cầu đặt từ tab hai.
3. Phân biệt “thêm một dòng chưa mua được vào giỏ” với “chấp nhận mua N”; đề xuất cách xử lý lần Đưa vào giỏ phù hợp và không làm mất mục lưu.
4. Nêu hai tiêu chí để chứng minh không có giữ/đơn N thứ hai.
5. Nếu O-N sau đó được hủy hợp lệ, có tự hủy mục lưu hoặc tự đặt lại G-B không?

<details>
<summary>Phần tự đối chiếu bài 2</summary>

1. I-N chỉ có N 300.000đ, không đủ K80; thu **310.000đ**. G-B bản 6 chỉ có M 500.000đ, không đủ ngưỡng; thu dự kiến **520.000đ**. Báo giá cũ bản 5 từng là 800.000 − 80.000 + 20.000 = 740.000đ không còn là căn cứ đặt giỏ bản 6.
2. Gửi lại cùng chuyển trả kết quả đã chuyển, không tạo mục N thứ hai hay giảm M. Tab hai phải nhận kết quả bản phạm vi đã thay đổi và cần cập nhật/xác nhận lại; không được đặt cả M/N từ báo giá cũ.
3. Sản phẩm có thể cho thêm dòng nhưng đánh dấu chưa mua được, hoặc chặn chuyển khi không đủ điều kiện. Phải chọn rõ. Một phương án ở đây là không hoàn tất Đưa vào giỏ vì N không khả dụng, giữ nguyên mục lưu và giải thích. Nếu hỗ trợ thêm dòng không mua được, vẫn không được tuyên bố đã giữ/đã đặt; việc giữ hay bỏ mục lưu phải theo chính sách được hiển thị, không để mục biến mất mà không có kết quả hữu ích.
4. Ví dụ: sau mọi lần gửi lại, tổng lượng N đang cam kết vẫn bằng 1 của I-N; không có cam kết N trên giỏ bản 6 hoặc yêu cầu tab cũ. Đồng thời một mã ý định I-N chỉ gắn một O-N, các yêu cầu gửi lại trả cùng kết quả và không tạo thêm khoản thu.
5. Không. Hủy O-N là thay đổi cam kết đơn; mục lưu vẫn là ghi nhớ. Nếu N được giải phóng hợp lệ thì khả năng mua hiện tại có thể đổi, nhưng đặt lại cần một ý định mới và chấp thuận thích hợp. Không tự tạo đơn hoặc dọn mục lưu vì một sự kiện hủy.

</details>

### Bài 3. Mua ngay hết hạn, tiền đến muộn và quyền hoàn không được nhân đôi

Giỏ G-C có X:2 với giá 240.000đ/chiếc. Danh sách lưu có Y:1. Khách bắt đầu Mua ngay Y:1 giá 360.000đ, phí giao 18.000đ, không mã/quà/điểm. Lượt I-Y có hạn chờ thu/giữ kết thúc lúc 10:15; tại mốc hết hạn hợp lệ, nếu chưa xác nhận thu và không có điều kiện gia hạn thì giải phóng phần còn giữ. Y là món cuối.

Hai nhánh sau độc lập:

- **Nhánh L:** I-Y chưa thu khi hết hạn. Y được giải phóng và cam kết cho khách khác. Lúc 10:18 xác nhận thực thu 378.000đ của I-Y đến, rồi cùng thông báo đến lần nữa. Chính sách nhánh này không thực hiện tiếp khi mất hàng và hoàn toàn bộ khoản thu muộn.
- **Nhánh D:** I-Y được thu trong hạn, chấp nhận và giao đủ. Khách sau đó được nhận trả Y, bảo lưu các khoản không liên quan và phí giao đã thực hiện không hoàn. Lệnh hoàn Y còn chờ khi khách gửi lại qua trang giỏ.

Yêu cầu:

1. Cho biết G-C và mục lưu Y có thay đổi tự động ở mỗi nhánh không.
2. Ở nhánh L, quyết định về hàng, đơn và tiền; nêu trạng thái khi đã gửi hoàn nhưng chưa được xác nhận.
3. Ở nhánh D, tính quyền hoàn và tiền ròng sau hoàn thành công.
4. Nêu cách tránh tạo hai khoản hoàn trong từng nhánh khi thông báo/yêu cầu lặp.
5. Viết ba tiêu chí Given–When–Then để phân biệt hai nhánh và không lấy dữ kiện của nguồn giỏ/lưu thay cho cam kết.

<details>
<summary>Phần tự đối chiếu bài 3</summary>

1. Mua ngay độc lập nên G-C vẫn có X:2. Mục lưu Y không tự bị xóa/hủy hoặc biến thành quyền giữ. Sau khi Y đã được giao hay không còn hàng, thông tin khả năng mua hiện tại có thể đổi; đó không phải sửa lịch sử cam kết hoặc tự xóa ghi nhớ.
2. Nhánh L không lấy Y của khách khác, không dùng mục lưu để “phục hồi” giữ và không tạo đơn giỏ mới. Ghi nhận thực thu muộn **378.000đ**, cấp một nghĩa vụ hoàn đủ **378.000đ**. Khi đã gửi hoàn nhưng chưa có kết quả thì trạng thái là đang xử lý, không phải đã hoàn; tiền thực giữ vẫn cần được theo dõi cho đến xác nhận thành công. Sau hoàn đủ thành công, tiền ròng của nhánh này là 0đ.
3. Nhánh D có quyền hoàn hàng **360.000đ**. Sau hoàn thành công, tiền ròng 378.000 − 360.000 = **18.000đ** theo giả định phí đã thực hiện không hoàn. Không dùng 378.000đ của nhánh không thực hiện cho ca đã giao.
4. Mỗi khoản thu và nghĩa vụ hoàn gắn đúng I-Y/đơn/hồ sơ liên quan. Thông báo thực thu lặp ở L không tạo thu hay nghĩa vụ hoàn thứ hai. Yêu cầu hoàn gửi lại ở D trả hồ sơ đang chờ; phần chờ chiếm hạn mức. Kết quả thành công gửi lặp chỉ cập nhật khoản hoàn đó một lần. Yêu cầu từ màn hình khác không có nghĩa là một quyền hoàn mới.
5. Có thể đặc tả: (a) Given I-Y hết giữ và Y đã thuộc khách khác, When thực thu muộn 378.000đ được xác nhận lặp, Then không cam kết Y và chỉ có một nghĩa vụ hoàn 378.000đ; (b) Given nhánh D đã giao và Y đủ điều kiện trả, When duyệt hoàn, Then hoàn hàng 360.000đ và giữ phí 18.000đ theo chính sách; (c) Given hồ sơ D đang chờ, When yêu cầu cùng hồ sơ xuất phát từ trang giỏ trong khi mục Y còn lưu, Then trả trạng thái hồ sơ đó, không sinh khoản hoàn khác, không đổi lượng X:2 hoặc biến mục Y thành hàng đã giữ.

</details>

### Bài 4. Thiết kế hai lượt cùng món cuối và hoàn theo đúng nguồn ý định

Ca độc lập. Giỏ G-Z bản 4 có R:2 giá 150.001đ/chiếc và S:1 giá 400.001đ, chọn toàn bộ. Danh sách lưu W-Z có một R cùng cấu hình với giá cũ 140.000đ và một U đã ngừng bán. Mã D70 giảm 70.000đ khi nền hàng được chọn trong một phạm vi đạt 700.000đ; R/S nhận giảm theo tỷ lệ tiền trước mã. Chia phần nguyên xuống dòng trước, đồng dư thuộc dòng có phần lẻ lớn hơn; chia tiếp đều xuống hai R. Phí giao giỏ 25.000đ; không giảm khác, không điểm/quà.

Mua ngay độc lập I-ZN chỉ S:1, phí 15.000đ. Áp D70 phải xét lại trên phạm vi đó. S chỉ còn một chiếc, R đủ; chỉ chấp nhận khi đủ hàng. I-ZC đặt từ G-Z-v4 được chấp nhận trước I-ZN. Sau đó, khách thêm mới R:1 vào giỏ; thao tác này không nằm trong cam kết của I-ZC. Chính sách dọn giỏ chỉ loại phần đã được mua của bản v4 và giữ ý định mới. Thử chuyển U từ W-Z vào giỏ bị chặn vì ngừng bán và phải giữ lại mục ghi nhớ.

Hai nhánh xử lý tiền sau đây độc lập: **C** là O-ZC của I-ZC được thu/giao đủ, nhận và duyệt trả đúng S, bảo lưu giá R cùng phí đã thực hiện; lệnh hoàn S đang chờ khi có hồ sơ thứ hai cho cùng đơn vị rồi kết quả thành công tới hai lần. **N** là I-ZN không được tiếp tục do S đã thuộc O-ZC, nhưng thực nhận muộn đúng số Q-ZN; chính sách hoàn toàn bộ khi không thực hiện và không tạo đơn thay thế. N tách riêng từ sau mốc I-ZC cam kết S, không dùng kết quả nhận trả hoặc tồn sau trả của C.

Yêu cầu:

1. Lập bảng phạm vi/nguồn và báo giá cho I-ZC/I-ZN; tính giảm từng dòng và từng R đến đồng. Nêu tác động của hai mục W-Z.
2. Lập kết quả giữ hàng và dọn giỏ sau chấp nhận I-ZC, có xét R:1 mới. Mô tả gửi lại cùng ý định, cùng chuyển U và tab đặt theo v4 đã tiêu dùng.
3. Ở C, tính hạn mức hoàn S khi đang chờ, kết quả hồ sơ cạnh tranh, hoàn lũy kế và ròng sau hai thông báo thành công.
4. Ở N, tính khoản phải hoàn khi đã thực nhận muộn; nêu vì sao không dùng số hoàn của C, không lấy lại S và không đổi W-Z.
5. Viết bộ đầu ra bàn giao và ít nhất ba GWT, phủ nguồn ý định, chuyển thất bại và hồ sơ hoàn cạnh tranh.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. I-ZC chỉ mua R:2/S:1 của G-Z-v4: tiền trước mã 700.003đ, đạt D70. Giảm lý tưởng của R có phần nguyên 30.000đ, S 39.999đ; đồng còn lại thuộc S vì phần lẻ S lớn hơn. Chốt R giảm tổng 30.000đ, S 40.000đ, tổng 70.000đ. Mỗi R giảm 15.000đ, trả 135.001đ; hai R trả 270.002đ, S trả 360.001đ. Hàng sau mã 630.003đ, cộng phí thành **655.003đ**. I-ZN chỉ S 400.001đ, dưới ngưỡng nên giảm 0đ, tổng **415.001đ**. R và U ở W-Z không thuộc tập mua; giá R cũ 140.000đ không là giá được bảo lưu cho một lần chuyển mới.
2. Một cam kết của I-ZC giữ R:2/S:1, S khả dụng còn 0; I-ZN không được hứa S thứ hai. Gửi lại I-ZC chỉ trả O-ZC, không thêm giữ/thu hoặc dọn giỏ lần hai. Chỉ dọn đúng R:2/S:1 của v4; R:1 vừa thêm vẫn ở giỏ theo bản mới và chưa được mua/giữ. U không chuyển được nên W-Z giữ U, không sinh dòng thay thế. Gửi lại cùng thao tác U trả cùng kết quả thất bại hay trạng thái cần cập nhật, không xóa ghi nhớ; lần thử mới có định danh mới vẫn phải kiểm tra điều kiện hiện tại. Tab cũ không được biến bản v4 đã được mua thành một cam kết khác; mua tiếp cần phạm vi và sự đồng ý mới.
3. Quyền hoàn S là **360.001đ**, không phải 400.001đ. Khi lệnh đầu đang xử lý 360.001đ, hạn mức mới cho cùng đơn vị là 0đ; hồ sơ thứ hai phải liên kết/đối chiếu hồ sơ đang mở, không cấp thêm tiền. Hai thông báo cùng khoản hoàn chỉ ghi thành công lũy kế 360.001đ một lần. Ròng **655.003 − 360.001 = 295.002đ**, khớp hai R 270.002đ + phí 25.000đ. Không tự tăng tồn bán được trước kiểm nhận.
4. N ghi đúng một khoản thực thu muộn **415.001đ** và một nghĩa vụ hoàn đủ **415.001đ**; khi chưa xác nhận thì còn đang xử lý, sau hoàn thành công ròng 0đ. Không dùng 360.001đ của C hoặc chỉ hoàn 400.001đ, vì N không thực hiện giao nên không giữ phí 15.000đ. S đã thuộc O-ZC, W-Z chỉ là ghi nhớ, không là nguồn S hay lý do sửa O-ZC. Không cộng tiền/hoàn N vào sổ C.
5. Bộ đầu ra gồm bảng tập mua/tập xét/tập nhận, Q-ZC và Q-ZN, liên kết I–O, bản nguồn v4 và phần dọn thực tế, kết quả chuyển U, sổ giữ S, hai sổ tiền C/N độc lập, đơn vị S được trả và hồ sơ/lệnh hoàn. Ví dụ GWT: (a) Given I-ZC đã cam kết S cuối, When gửi lại I-ZC hoặc chấp nhận I-ZN, Then I-ZC chỉ trả một O-ZC và I-ZN không được giữ S; (b) Given U ngừng bán và còn W-Z, When chuyển U rồi gửi lại, Then giỏ không có U thay thế, W-Z vẫn giữ mục và lý do; (c) Given hoàn S 360.001đ đang chờ, When có hồ sơ khác cùng đơn vị và thông báo thành công lặp, Then không cấp khoản thứ hai, tổng hoàn vẫn 360.001đ, ròng 295.002đ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một SKU xuất hiện trong giỏ và Mua ngay không đủ để kết luận khách mua hai lần hoặc chỉ gửi lại một lần?
2. Mua ngay độc lập về phạm vi có nghĩa điểm, lượt mã và tồn được tách thành hai nguồn độc lập không? Vì sao?
3. Một món được lưu còn giá cũ và cấu hình cũ. Điều gì phải được kiểm tra khi đưa về giỏ, và lúc nào mới được bỏ mục lưu theo chính sách bài?
4. Vì sao chuyển B khỏi giỏ trước chấp nhận và xóa mục B sau chấp nhận đơn không có cùng tác động?
5. Cùng B giá trước mã 400.000đ, vì sao nhánh R hoàn 360.000đ, N đã giao hoàn 400.000đ, còn nhánh N thu muộn không thực hiện lại hoàn 420.000đ?
6. Khi báo giá mới có tổng tình cờ bằng tổng cũ nhưng tập hàng hoặc phân bổ đã thay đổi, có được coi sự đồng ý bản cũ là đủ không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. SKU cho biết hàng, không cho biết ý định và nội dung đã xác nhận. Phải tra mã lượt/yêu cầu, phạm vi, cấu hình và kết quả; cùng ý định gửi lại không tác động thêm, còn lần mua mới có chấp thuận mới phải được xét như ý định mới.
2. Không. Chúng độc lập về tập hàng đang tính tiền, nhưng có thể cùng tranh một chiếc hàng hoặc một nguồn điểm/lượt theo khách. Phân xử từng nguồn dùng chung ngăn tổng cam kết vượt khả dụng.
3. Kiểm tra chào bán, nhà bán, cấu hình, lượng, giá/quyền hiện tại và bản giỏ nhận. Mục lưu không bảo đảm giá/tồn. Theo chính sách chuyển trong bài, chỉ bỏ mục sau khi thêm vào giỏ thành công; chặn chuyển phải giữ lại ghi nhớ và lý do.
4. Trước chấp nhận, lượt thanh toán bám bản giỏ nên chuyển B làm báo giá cũ lỗi thời và cần cập nhật. Sau chấp nhận, đơn đã có cam kết riêng; xóa nguồn ý định không là yêu cầu hủy đơn hoặc sửa quyền hoàn.
5. R có M100 phân bổ 40.000đ cho B nên B thực trả 360.000đ. N chỉ B không đủ mã nên B thực trả 400.000đ, phí đã giao 20.000đ không hoàn trong ca đó. Nhánh thu muộn không giao phải hoàn toàn bộ 420.000đ theo chính sách đã chọn; ba nhánh không được cộng hoặc dùng thay nhau.
6. Không. Tổng bằng nhau không chứng minh cùng nghĩa vụ: biến thể, nhà bán, lượng, điều kiện, quà hoặc phân bổ hoàn có thể khác. Cần đối chiếu nội dung và chấp thuận đúng bản phạm vi/tiền theo quy tắc thay đổi đã chốt.

</details>

## Checklist nghiệm thu

- [ ] Chốt một phương án Mua ngay và mô tả rõ phạm vi mua, tác động lên giỏ cũ và thời điểm chấp nhận.
- [ ] Với cùng SKU ở ba nguồn, truy vết được ý định, chào bán, cấu hình, lượng và đơn liên quan mà không suy từ tên màn hình.
- [ ] Tách lượng lưu, lượng chọn mua, lượng giữ và lượng đơn; không tính mục chỉ lưu vào tiền hoặc ngưỡng.
- [ ] Tính lại mã, điểm, quà và phí theo đúng tập xét/tập nhận của mỗi lượt, có bản khách đồng ý.
- [ ] Kiểm tra phân bổ giảm khớp tổng và gắn đến đơn vị, gồm phần dư một đồng và số hoàn theo đúng đơn.
- [ ] Chuyển lưu/đưa vào giỏ chỉ hoàn tất đúng một lần; chuyển thất bại không xóa ghi nhớ hoặc tự thay cấu hình.
- [ ] Tab cũ và phản hồi đến muộn không ghi đè phạm vi mới; bản giỏ đã mua không được chốt thêm như một ý định cũ.
- [ ] Dọn giỏ chỉ loại phần đã mua theo bản liên quan, giữ lượng khách vừa thêm và không dọn lần hai khi gửi lại.
- [ ] Hàng, điểm và lượt hữu hạn được phân xử xuyên giỏ/Mua ngay, tổng cam kết không vượt nguồn chung.
- [ ] Thu đủ trong hạn chuyển sang nghĩa vụ thực hiện; hạn chờ thu cũ không giải phóng hàng đã thuộc cam kết đang thực hiện.
- [ ] Tách hoàn hàng đã giao khỏi hoàn toàn bộ khoản thu muộn không thực hiện; khoản đang xử lý chiếm hạn mức và thông báo lặp không tạo tiền mới.
- [ ] Xóa giỏ/mục lưu không tự hủy đơn; đầu ra giải thích được trạng thái thật của giữ, giao, thu và hoàn.

## Kết luận

Giỏ thường tổ chức phần đang cân nhắc mua, Mua ngay xác định một lượt mua theo phạm vi rõ ràng, còn lưu mua sau giữ lại sự quan tâm. Phân biệt đúng ba ý định giúp khách không mua nhầm tập hàng, không hưởng nhầm ưu đãi và không làm sai lượng giữ hoặc tiền hoàn. Khi đã chuyển thành đơn, mọi cam kết và xử lý sau bán phải dựa trên đúng bản đã chấp nhận, không dựa vào việc món hàng hiện còn ở màn hình nào.

## Tài liệu tham khảo

Các tài liệu sau dùng để đối chiếu cách mô tả sản phẩm và cấu trúc dữ kiện; các mức giá, ngưỡng, chính sách giữ/hoàn và ba nhánh trong bài là giả định học tập, không phải chính sách mặc định của các nền tảng.

1. [Shopify Help Center — Accelerated checkout buttons](https://help.shopify.com/en/manual/online-store/dynamic-checkout). Tra cứu cách đi từ trang sản phẩm vào thanh toán nhanh và giới hạn phạm vi lựa chọn của tính năng Shopify; dùng để phân biệt hành trình nhanh với giỏ thường, không suy mọi phương án Mua ngay đều giống nhau.
2. [commercetools — Carts](https://docs.commercetools.com/api/projects/carts). Tra cứu giỏ, dòng hàng, phiên bản và thao tác tính lại theo giá/giảm hiện tại; hỗ trợ đối chiếu bản giỏ với bản đã được chấp nhận, không lấy dữ liệu hiện tại viết lại đơn cũ.
3. [commercetools — Shopping Lists](https://docs.commercetools.com/api/projects/shoppingLists). Tra cứu danh sách có thể dùng cho lưu mua sau, dòng hàng và dữ kiện tham chiếu; đối chiếu đối tượng ghi nhớ với tập hàng trong một giao dịch mua.
