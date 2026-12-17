# Quản lý việc tạm ngừng bán do dữ liệu, chất lượng hoặc nhà bán

> **Trọng tâm:** Xác định lệnh tạm ngừng bán tác động tới đề xuất bán, giữ tồn, từng dòng đơn và khoản tiền nào, thay vì chỉ đổi trạng thái hiển thị. **Nguyên tắc cốt lõi:** Giữ riêng từng nguyên nhân chặn và từng cam kết đã nhận; gỡ một lệnh không tự mở bán lại, hủy đơn hay hoàn tiền.

## Mục tiêu học tập

- Phân biệt việc không hiển thị với việc không được đặt mua, không được giữ tồn và không được xuất hàng.
- Mô tả một lệnh tạm ngừng có nguyên nhân, phạm vi, thời điểm hiệu lực và điều kiện kết thúc rõ ràng.
- Xử lý trường hợp một dòng hàng bị chặn trong giỏ hỗn hợp nhiều sản phẩm, nhiều nhà bán.
- Xác định cách đối xử với yêu cầu đặt hàng gửi lại, giữ tồn đang còn hiệu lực, tiền đã thu và đơn đã giao một phần.
- Viết tiêu chí nghiệm thu để lệnh mở bán lại không vô tình xóa chặn do nguyên nhân khác.

Một sản phẩm đang hiển thị, còn tồn kho và có giá không đồng nghĩa với việc vẫn được phép bán. Giá có thể đến từ nguồn dữ liệu lỗi, một lô hàng có thể đang chờ kiểm tra chất lượng, hoặc nhà bán có thể mất quyền nhận đơn mới. Nếu chỉ dùng một nút “Ẩn sản phẩm”, hệ thống dễ chặn sai phạm vi, vẫn cho thanh toán từ giỏ hàng cũ hoặc mở bán lại khi một nguyên nhân khác chưa được xử lý.

Bài học này tập trung vào cách xác định phạm vi tạm ngừng bán, quyền mua của khách và cách xử lý các dòng đơn đã tồn tại. Các chính sách và số liệu bên dưới là tình huống giả định dùng để học phân tích nghiệp vụ thương mại điện tử, không phải quy định chung của mọi sàn.

## 1. Bối cảnh và ranh giới bài toán

Không trình bày lại quy trình thu thập yêu cầu, cách vẽ sơ đồ BA hay cấu trúc tài liệu yêu cầu tổng quát. Trọng tâm là những quyết định làm thay đổi quyền bán, trạng thái dòng đơn và quyền lợi của khách.

### 1.1. Ba câu hỏi không được gộp thành một

| Câu hỏi | Đối tượng quyết định | Ví dụ |
|---|---|---|
| Khách có thể mua mới không? | Đề xuất bán cụ thể của nhà bán, biến thể, kênh, khu vực | Chặn nhận đơn mới cho biến thể màu đỏ của nhà bán S1 |
| Đơn đã nhận có được tiếp tục không? | Từng dòng đơn, lô thực tế, mốc thanh toán và giao hàng | Dòng đã trả tiền nhưng chưa xuất kho phải chờ kiểm tra chất lượng |
| Khách được nhận lại bao nhiêu tiền? | Các khoản thực thu, giảm giá phân bổ, số lượng hủy hoặc trả | Hoàn một đơn vị theo giá thực trả của dòng, không theo giá đang hiển thị |

Một lệnh tạm ngừng bán có thể trả lời câu hỏi thứ nhất. Hai câu hỏi sau cần chính sách riêng, không tự suy ra từ một cờ `is_active`.

## 2. Phân biệt nguyên nhân và phạm vi tác động

### 2.1. Nguyên nhân phải dẫn tới hành động cụ thể

| Nhóm nguyên nhân | Dấu hiệu giả định | Quyết định nghiệp vụ có thể cần | Điều kiện xem xét gỡ chặn |
|---|---|---|---|
| Dữ liệu | Giá sai đơn vị tiền, cấu hình biến thể thiếu thuộc tính bắt buộc, nguồn đồng bộ mất tính tin cậy | Chặn mua đúng đề xuất bán hoặc biến thể có dữ liệu lỗi; không mặc định chặn toàn bộ danh mục | Dữ liệu đã sửa tại nguồn có thẩm quyền, qua kiểm tra và xuất bản thành công |
| Chất lượng | Một lô đang chờ xác minh, tài liệu kiểm tra không đạt, phản ánh cần điều tra | Chặn mua mới; có thể giữ riêng lượng hàng và chặn xuất các dòng liên quan theo quyết định được duyệt | Có kết luận cho đúng lô hoặc phạm vi, xử lý lượng bị giữ và có người phê duyệt |
| Nhà bán | Nhà bán chủ động nghỉ, tạm dừng vận hành, bị hạn chế nhận đơn | Chặn đề xuất bán của nhà bán trong phạm vi được quyết định; xác định trách nhiệm với đơn đang mở | Nhà bán đủ điều kiện trở lại, cấu hình vận hành được kiểm tra và lệnh hạn chế được gỡ |

Không dùng “dữ liệu đã cập nhật” thay cho bằng chứng “lỗi đã hết”. Một bản đồng bộ thành công vẫn có thể chứa giá sai. Tương tự, nhà bán đã bật trạng thái hoạt động không có quyền tự gỡ một lệnh chặn chất lượng của nền tảng.

### 2.2. Đề xuất bán khác với sản phẩm

Một sản phẩm có thể do nhiều nhà bán cung cấp. Trong bài này, **đề xuất bán** là tổ hợp xác định người bán, biến thể hàng hóa và điều kiện chào bán. Ví dụ:

- Sản phẩm: bình giữ nhiệt T.
- Biến thể: dung tích 750 ml, màu xanh.
- Đề xuất bán O1: nhà bán S1 bán biến thể đó trên kênh web.
- Đề xuất bán O2: nhà bán S2 bán cùng biến thể trên kênh web.

Dữ liệu giá của O1 bị sai không mặc định làm O2 mất quyền bán. Ngược lại, một kết luận chất lượng áp dụng cho toàn bộ biến thể có thể chặn cả O1 và O2. Phạm vi phải được lưu rõ, không suy từ tên thông báo.

### 2.3. Những chiều phạm vi cần cân nhắc

- Sản phẩm, biến thể hoặc một đề xuất bán cụ thể.
- Nhà bán hoặc cửa hàng của nhà bán.
- Lô hàng, kho hoặc nguồn cung được xác định.
- Kênh bán và thị trường áp dụng.
- Khoảng hiệu lực và loại hành động bị cấm.

Chỉ đưa một chiều vào mô hình khi hệ thống có khả năng thực thi đáng tin cậy. Nếu chưa biết một đơn vị hàng thuộc lô nào trước khi xuất, không thể hứa “chỉ chặn mua lô lỗi” mà vẫn cho toàn bộ tồn tổng tiếp tục bán. Khi đó phải chọn phạm vi rộng hơn, tách tồn khả dụng hoặc đưa đơn vào chờ phân bổ theo chính sách đã duyệt.

### 2.4. Chặn giao dịch và cách hiển thị là hai quyết định

Các lựa chọn hiển thị có thể là ẩn khỏi tìm kiếm, giữ trang chi tiết nhưng vô hiệu nút mua, hoặc hiển thị các nhà bán thay thế. Dù chọn cách nào, máy chủ vẫn phải từ chối giao dịch không đủ điều kiện.

Một liên kết cũ, giỏ hàng đã lưu hoặc ứng dụng chưa làm mới không được trở thành đường mua hàng vượt chặn. Việc gợi ý nhà bán thay thế cũng không có nghĩa tự đổi nhà bán trong giỏ: giá, phí giao hàng và điều kiện đổi trả có thể khác nên khách phải chủ động chọn.

## 3. Mô hình lệnh chặn: giữ nguyên từng nguyên nhân

### 3.1. Không quản lý bằng một cờ bật/tắt duy nhất

Giả sử O1 đồng thời có:

- B1: chặn do giá chưa xác minh.
- B2: chặn do nhà bán tạm ngừng nhận đơn.

Sửa giá và đóng B1 không làm O1 được mua lại, vì B2 vẫn hiệu lực. Quyền mua được tính từ các điều kiện hiện hành:

```text
Được nhận mua mới
= đủ điều kiện niêm yết cơ bản
  VÀ không có lệnh chặn mua mới đang hiệu lực trong phạm vi khớp
  VÀ thỏa các điều kiện mua khác của đề xuất bán.

Lượng có thể giữ cho mua mới
= lượng tồn được phép bán sau cách ly và các giữ chỗ hợp lệ.
```

“Tồn lớn hơn 0” không thể thay thế kiểm tra quyền bán. Ngược lại, hết lệnh chặn cũng không tạo thêm tồn hoặc bảo đảm sản phẩm sẽ được hiển thị nếu còn thiếu dữ liệu khác.

### 3.2. Thông tin tối thiểu của một lệnh chặn

| Trường | Ý nghĩa nghiệp vụ |
|---|---|
| Mã lệnh | Định danh duy nhất để theo dõi và gỡ đúng nguyên nhân |
| Nhóm nguyên nhân và mã chi tiết | Tách dữ liệu, chất lượng, nhà bán; không dùng ghi chú tự do làm logic xử lý |
| Phạm vi | Danh sách hoặc điều kiện đối tượng chịu tác động, được xác định không mơ hồ |
| Hành động bị chặn | Mua mới, giữ tồn mới, thu tiền mới hoặc xuất hàng, tùy quyết định |
| Hiệu lực | Mốc bắt đầu và trạng thái hiện hành; nếu có ngày kết thúc phải nói rõ đó là lịch xem xét hay tự hết hạn |
| Chính sách đơn tồn tại | Tiếp tục, chờ xử lý hoặc đề nghị hủy theo từng mốc của dòng đơn |
| Người tạo và người duyệt | Phân biệt người báo lỗi với người có quyền áp dụng quyết định |
| Bằng chứng và điều kiện gỡ | Căn cứ tạo lệnh, yêu cầu xử lý và người có quyền đóng lệnh |
| Phiên bản | Phân biệt thay đổi mới với thông tin đồng bộ đến muộn |
| Thông báo công khai | Câu chữ dành cho khách, tách khỏi dữ liệu điều tra hoặc hạn chế nội bộ |

Nếu có lịch hết hạn tự động, chỉ cho phép với loại chặn đã được chính sách cho phép. Một ngày “dự kiến kiểm tra xong” không được tự động gỡ chặn chất lượng.

### 3.3. Vòng đời một lệnh, không phải vòng đời toàn sản phẩm

```mermaid
stateDiagram-v2
    state "Chờ duyệt" as Proposed
    state "Đang chặn" as Effective
    state "Không áp dụng" as Rejected
    state "Đang xét gỡ" as UnderReview
    state "Đã đóng" as Closed
    [*] --> Proposed: Ghi nhận nguyên nhân
    Proposed --> Effective: Đủ quyền và duyệt phạm vi
    Proposed --> Rejected: Không đủ căn cứ
    Effective --> UnderReview: Có bằng chứng khắc phục
    UnderReview --> Effective: Chưa đủ điều kiện gỡ
    UnderReview --> Closed: Người có quyền chấp thuận
    Closed --> [*]
    Rejected --> [*]
```

Trong lúc `UnderReview`, lệnh vẫn chặn. Đóng một lệnh không đóng các lệnh còn lại. Nếu phát hiện lại vấn đề sau khi đã đóng, tạo một lệnh mới có liên hệ với lệnh trước, thay vì xóa lịch sử rồi bật lại một cờ không rõ nguồn gốc.

## 4. Áp dụng chặn tại các điểm phát sinh cam kết

### 4.1. Ma trận xử lý theo hành trình mua

| Điểm xử lý | Hành vi khi mua mới đã bị chặn |
|---|---|
| Trang chi tiết, tìm kiếm | Hiển thị theo chính sách; không cho nút mua khả dụng chỉ vì bản sao dữ liệu còn cũ |
| Thêm vào giỏ | Từ chối thêm mới hoặc thêm ở trạng thái không thể thanh toán, theo một quy tắc thống nhất |
| Mở giỏ đã lưu | Giữ thông tin dòng để khách hiểu thay đổi, đánh dấu không thể mua; không âm thầm thay bằng hàng khác |
| Tính lại tổng tiền | Loại dòng không mua khỏi phương án thanh toán được chọn; tính lại ưu đãi, phí và điều kiện tối thiểu |
| Tạo giữ tồn | Kiểm tra lại quyền bán; không sinh giữ mới cho phạm vi bị chặn |
| Xác nhận đặt hàng | Dùng trạng thái có thẩm quyền tại điểm chốt; không chỉ tin kết quả kiểm tra lúc thêm giỏ |
| Gửi lại yêu cầu cũ | Trả kết quả đã có nếu lần trước đã tạo đơn; không tạo đơn hoặc trừ tồn lần hai |
| Thu tiền sau khi tạo đơn | Theo chính sách đối với đơn đã tồn tại và hiệu lực chặn thu tiền, không tự đồng nhất với chặn mua mới |
| Xuất hàng | Kiểm tra chính sách thực hiện đơn và phạm vi lô, không dùng trang sản phẩm làm nguồn quyết định |

Nếu giỏ có nhiều dòng, có thể cho khách thanh toán phần còn hợp lệ. Nhưng phải trình bày lại tổng tiền và xin xác nhận khi đề xuất giao dịch thay đổi. Hệ thống không tự tính giá tăng rồi gửi yêu cầu thu tiền theo tổng mới mà khách chưa chấp thuận.

### 4.2. Thay đổi quyền dùng ưu đãi là thay đổi giao dịch

Giả định giỏ ban đầu có dòng A 300.000 đồng và B 250.000 đồng; mã giảm 50.000 đồng áp dụng khi tổng hàng đủ 500.000 đồng. Phí giao hàng của phần A là 20.000 đồng. Đây là các chính sách riêng của ví dụ.

Khi B bị chặn trước đặt hàng:

- B không được đưa vào tổng dùng xét ngưỡng của giao dịch chỉ mua A.
- A còn 300.000 đồng nên mã không còn đủ điều kiện.
- Tổng đề nghị mới là 320.000 đồng, gồm hàng 300.000 đồng và phí 20.000 đồng.
- Giao diện phải nói rõ B không thể mua và ưu đãi không còn áp dụng, không chỉ hiển thị một tổng tiền mới.
- Khách có thể chấp thuận mua A hoặc dừng. Chưa có đơn đã xác nhận nên không gọi việc loại B là “hoàn tiền”.

Không dùng cơ chế tính lại giỏ này để sửa lại giá của đơn đã xác nhận. Quy tắc ưu đãi trước đặt hàng và phân bổ hoàn tiền sau đặt hàng là hai bài toán khác nhau.

### 4.3. Giữ tồn không đồng nghĩa quyền mua vô thời hạn

Bài học dùng chính sách giả định: giữ tồn trong bước thanh toán chỉ là giữ tạm, chưa phải đơn được chấp nhận. Nếu lệnh chặn có hiệu lực trước lúc chốt đơn, giữ tạm đó không cho phép vượt chặn.

Cần chỉ rõ cách kết thúc giữ tạm:

1. Đánh dấu yêu cầu thanh toán không còn đủ điều kiện.
2. Giải phóng đúng lượng đã giữ, đúng một lần.
3. Nếu hàng bị cách ly chất lượng, lượng được trả về tồn vật lý nhưng không trở thành tồn được phép bán.
4. Nếu có tiền đã thu ngoài dự kiến hoặc kết quả thu tiền chưa rõ, chuyển sang đối soát và xử lý hoàn/giải tỏa theo kết quả thực tế.

Lệnh giải phóng gửi lại hoặc tác vụ hết hạn chạy đồng thời không được cộng tồn hai lần. Số lượng giữ chỗ phải gắn với mã giữ và trạng thái kết thúc, không chỉ là thao tác cộng trừ số tổng.

### 4.4. Xung đột giữa đặt hàng và tạm ngừng bán

Cần chọn một **điểm chốt có thẩm quyền** để xác định yêu cầu nào có trước. Không lấy thời điểm khách bấm nút trên thiết bị hay thời điểm trang web nhận được thông báo làm căn cứ cuối cùng.

Ví dụ quy tắc:

- Nếu lệnh chặn được ghi nhận có hiệu lực trước điểm chốt đơn, yêu cầu mua mới bị từ chối.
- Nếu đơn đã được chấp nhận trước điểm đó, xử lý theo chính sách đơn tồn tại ghi trên lệnh chặn.
- Kiểm tra đủ điều kiện và chấp nhận đơn phải được ràng buộc để lệnh chặn không chen vào giữa rồi vẫn tạo đơn mới trái quy tắc.

Một cách triển khai là kiểm tra và ghi nhận theo phiên bản quyền bán tại một dịch vụ quyết định có thẩm quyền, với cơ chế tuần tự hóa hoặc giao dịch phù hợp. Nếu chỉ kiểm tra rồi tạo đơn ở hai hệ thống độc lập, số phiên bản trong yêu cầu tự nó không tạo ra bảo đảm nhất quán. BA phải yêu cầu đội kỹ thuật chứng minh điểm chốt và hành vi khi phiên bản đổi.

Nếu kiến trúc chỉ cập nhật chặn bất đồng bộ, cần công khai khoảng trễ được chấp nhận, cách phát hiện các đơn lọt trong khoảng trễ và cơ chế giữ xử lý sau đó. Không viết tiêu chí “chặn tức thời trên toàn bộ hệ thống” khi không có cơ chế thực hiện được. Khi nguồn quyết định không truy cập được, ví dụ này chọn từ chối tạm thời giao dịch mới có liên quan thay vì mặc định cho mua.

## 5. Xử lý dòng đơn đã tồn tại

### 5.1. Bảng quyết định không phụ thuộc một trạng thái chung của đơn

Một đơn có thể vừa có dòng đã giao, vừa có dòng đang giữ kho. Vì vậy quyết định phải theo dòng và lượng còn lại, sau đó mới tổng hợp trạng thái đơn.

| Tình trạng dòng | Lỗi dữ liệu giá | Kiểm tra chất lượng có yêu cầu giữ xuất | Nhà bán nghỉ nhận đơn mới |
|---|---|---|---|
| Chỉ có trong giỏ | Chặn mua và yêu cầu làm mới điều kiện | Chặn mua | Chặn mua của nhà bán đó |
| Giữ tạm, chưa chấp nhận đơn | Không chốt theo dữ liệu lỗi | Kết thúc giữ theo chính sách, không đưa hàng cách ly ra bán | Không chốt nếu lệnh đã hiệu lực |
| Đã nhận đơn, chưa thu tiền | Áp dụng chính sách giá đã cam kết; đưa vào xử lý nếu có tranh chấp, không tự đổi giá | Giữ xuất; việc tiếp tục thu tiền cần quyết định rõ | Có thể tiếp tục nếu nhà bán còn khả năng hoàn tất |
| Đã thu tiền, chưa xuất | Không tự thu thêm phần chênh | Giữ xuất, đánh giá tiếp tục hay hủy và hoàn; không thu lại | Xác minh khả năng giao và thời hạn giải quyết |
| Đã bàn giao vận chuyển | Không kéo trạng thái về giỏ | Theo quy trình xử lý chất lượng và phối hợp giao nhận được phê duyệt | Không tự hủy khi nhà bán nghỉ nhận đơn mới |
| Đã giao hoặc đang đổi trả | Giữ giá trị giao dịch gốc | Tiếp nhận yêu cầu và xử lý đúng phạm vi chất lượng | Không tước quyền hỗ trợ chỉ vì nhà bán đã bị khóa nhận đơn |

Bảng trên minh họa hướng phân tích, không thay quyết định cho từng sự cố. Phải bổ sung mốc thời hạn, người chịu trách nhiệm, cách thông báo và phương án khi chưa có kết luận. Tránh để trạng thái “chờ kiểm tra” tồn tại vô hạn trong khi khách đã trả tiền.

### 5.2. Phân biệt tạm ngừng với hủy và thu hồi

- **Tạm ngừng nhận mua mới:** ngăn phát sinh giao dịch mới trong phạm vi.
- **Giữ thực hiện đơn:** tạm dừng một hành động như xuất kho cho dòng đã nhận.
- **Hủy dòng:** kết thúc cam kết giao lượng được hủy, điều chỉnh giữ tồn và tiền theo chính sách.
- **Xử lý hàng đã giao:** một quy trình riêng khi phạm vi sự cố có bao gồm hàng khách đã nhận.

Không đổi tất cả đơn sang `CANCELLED` chỉ để phản ánh sản phẩm ngừng bán. Cũng không xem việc ẩn sản phẩm là đã hoàn tất xử lý chất lượng của hàng đang trên đường hoặc đã giao.

### 5.3. Tiền thanh toán chưa rõ kết quả

Giả định lệnh chặn được áp dụng trong lúc kết quả thanh toán đang về:

- Trước hết xác định lần đặt hàng đã tạo ra đơn được chấp nhận hay chưa.
- Kết quả thanh toán thành công không tự tạo quyền bán cho một dòng chưa từng được chấp nhận.
- Nếu đơn tồn tại và chính sách cho tiếp tục, cập nhật thanh toán vào đúng đơn đó, không tạo bản sao.
- Nếu không có đơn hợp lệ nhưng tiền thực sự đã thu, ghi nhận nghĩa vụ hoàn theo khoản đã thu và theo dõi đến kết quả cuối cùng.
- Nếu mới là khoản giữ tiền, cần xử lý giải tỏa hoặc theo dõi hết hiệu lực theo phương thức thanh toán; không ghi “đã hoàn tiền” như thể đã có khoản thu.
- Nếu kết quả còn không rõ, đối soát bằng mã giao dịch. Không vừa tạo giao dịch mới vừa giả định giao dịch cũ thất bại.

Đóng lệnh chặn bán không tự đóng các việc thanh toán đang đối soát.

## 6. Sản phẩm mẫu: chặn một lô trong đơn nhiều dòng

### 6.1. Dữ kiện trước sự cố

Một đơn đã được chấp nhận và thu đủ tiền, gồm:

| Dòng | Nhà bán | Số lượng | Giá đơn vị | Thành tiền gốc | Giảm giá đã phân bổ | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|---:|
| A | S1 | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| B | S2 | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng | | 3 | | 800.000 | 80.000 | 720.000 |

Phí giao hàng đã thu là 30.000 đồng. Tổng khách đã trả: **750.000 đồng**.

Giả định bổ sung:

- Hai đơn vị A được phân bổ vào lô L1 và đều chưa xuất; B cũng chưa xuất.
- L1 bị chặn mua và giữ xuất để kiểm tra chất lượng.
- Kết luận sau đó cho phép giao một đơn vị A đã được xác nhận đạt, còn một đơn vị phải hủy. Phạm vi lệnh được cập nhật theo bằng chứng đủ nhận diện từng lượng hàng; không coi toàn bộ L1 mặc nhiên đạt.
- Chính sách tình huống: phần giữ lại vẫn được hưởng giảm giá đã phân bổ; không thu hồi ưu đãi do bên bán không thể giao đủ. Phí 30.000 đồng không hoàn khi phần đơn còn lại vẫn được giao theo dịch vụ đã chọn. Nếu hủy toàn bộ trước giao thì hoàn cả tiền hàng và phí.
- Tiền giảm trên hai đơn vị A được phân bổ đều, mỗi đơn vị 30.000 đồng. Không có thuế hay khoản thu riêng khác trong ví dụ.

### 6.2. Quyết định và số tiền

Đơn vị A bị hủy có giá thực trả:

```text
300.000 - 30.000 = 270.000 đồng
```

Sau khi hủy một đơn vị A:

- Hoàn 270.000 đồng cho đúng khoản đã thu; không tính theo giá mới của A.
- Một đơn vị A còn lại giữ giá thực trả 270.000 đồng.
- B giữ giá thực trả 180.000 đồng.
- Phí giao vẫn là 30.000 đồng theo giả định.
- Giá trị phần giữ lại là 480.000 đồng; cộng hoàn 270.000 đồng bằng 750.000 đồng đã thu.
- Lượng A bị hủy kết thúc giữ cho đơn, nhưng nếu vẫn thuộc lượng cách ly thì không tăng tồn bán được.

Nếu sau đó khách trả B và chính sách đã chấp thuận hoàn toàn bộ tiền hàng của B, phần hoàn thêm là **180.000 đồng**. Khi đó tổng tiền hàng đã hoàn là 450.000 đồng, phần thực trả còn giữ là 270.000 đồng của A cộng 30.000 đồng phí, tức 300.000 đồng. Tổng hoàn và phần giữ lại vẫn bằng 750.000 đồng.

Không dùng trạng thái tạm ngừng để áp thêm việc mất ưu đãi, không tự hoàn nhiều hơn tiền thực thu và không làm mất quyền yêu cầu đổi trả của phần hàng còn lại.

### 6.3. Nếu không thể nhận diện đơn vị đủ điều kiện

Nếu hệ thống chỉ biết “L1 bị giữ” mà không có cách xác định đơn vị A nào đã đạt, chưa được cho xuất một đơn vị dựa trên lời ghi chú chung. Cần kết quả phân loại có thể kiểm chứng hoặc nguồn hàng đủ điều kiện thay thế theo chính sách. Thay lô không được tự làm đổi biến thể, nhà bán, giá hay cam kết với khách mà không xử lý điều kiện liên quan.

### 6.4. Bộ quy tắc đầu ra để bàn giao và kiểm thử

Bộ quy tắc này dùng nguyên dữ kiện A/B ở trên. Lệnh Q1 áp dụng cho L1; kết quả phân loại cho phép nhận diện một đơn vị A đạt và một đơn vị chưa được phép giao. Đội vận hành chịu trách nhiệm cập nhật kết luận và thông báo khách tại hạn nội bộ được ghi trong hồ sơ xử lý; khi chưa có kết luận, không ghi đã hủy hay đã hoàn.

| Mã | Điều kiện đầu vào | Kết quả cần quan sát và lưu |
|---|---|---|
| R1 | Q1 có hiệu lực khi đơn đã thu 750.000 đồng, cả hai A chưa xuất | Chặn mua mới từ lượng bị ảnh hưởng và giữ xuất đúng hai A; B của S2 được xử lý riêng, không bị hủy theo A. Lưu mã Q1 và hai lượng bị giữ |
| R2 | Có bằng chứng phân loại đủ nhận diện một A đạt, một A không giao được | Chỉ lượng A đạt được bỏ giữ xuất; quyết định hủy gắn với đúng một A còn lại. Không đóng Q1 cho toàn L1 bằng một ghi chú chung |
| R3 | Hủy một A đã được duyệt, chưa có nghĩa vụ hoàn tương ứng | Tạo một nghĩa vụ hoàn 270.000 đồng, gắn đơn/dòng/lượng hủy và khoản thu gốc; phần giữ lại 480.000 đồng; không thay giá B hoặc thu hồi giảm giá |
| R4 | Yêu cầu hủy hoặc thông báo thanh toán được gửi lại | Tìm cùng quyết định/nghĩa vụ đã xử lý, trả trạng thái hiện tại; không cộng lại tồn và không tạo nghĩa vụ hoàn mới cho cùng lượng hủy |
| R5 | Bên thanh toán xác nhận khoản hoàn R3 thành công | Ghi đã hoàn 270.000 đồng kèm tham chiếu thực tế. Trước bằng chứng này chỉ ghi phải hoàn hoặc đang hoàn; nếu kết quả chưa rõ thì đối soát khoản cũ |
| R6 | Sau đó B được trả và chấp thuận hoàn tiền hàng | Nghĩa vụ hoàn bổ sung đúng 180.000 đồng, độc lập với R3; sau khi cả hai khoản hoàn thành công, tổng hoàn 450.000 đồng, phần còn giữ 300.000 đồng |
| R7 | Đóng Q1 sau khắc phục nhưng còn lệnh chặn nhà bán khớp S1 | Tính lại toàn bộ điều kiện; S1 vẫn không nhận đơn mới. Các khoản hoàn và yêu cầu trả hàng vẫn tiếp tục, không tự khôi phục A đã hủy |

Ba quyết định thiết kế cần giải thích khi bàn giao:

1. **Tách lệnh, dòng và số lượng:** Q1 tác động L1 nhưng không sở hữu toàn bộ đơn. Bảng theo lượng tránh hủy cả B hoặc cho xuất toàn bộ A sau một kết luận chỉ áp dụng một đơn vị.
2. **Chốt phân bổ tiền từ giao dịch gốc:** 60.000 đồng giảm giá của hai A được chia đều từ trước; hoàn một A là 270.000 đồng. Giữ bản chụp này để thay đổi giá hay ngưỡng mã giảm sau sự cố không làm sai quyền lợi đã cam kết.
3. **Tách quyết định hủy khỏi kết quả tiền:** Một lượng hủy có một nghĩa vụ hoàn theo chính sách; nhiều lần gửi xử lý không sinh thêm nghĩa vụ. Mã theo dõi phải nối được tiền gốc, tiền đang hoàn và bằng chứng hoàn thành, không coi mã HTTP thành công là tiền đã về khách.

**Nhánh ngoại lệ:** Nếu không nhận diện được lượng A đạt như mục 6.3, R2 chưa đủ điều kiện. Cả lượng liên quan vẫn giữ xuất; vận hành phải có quyết định nguồn hàng hợp lệ hoặc hủy theo chính sách trong hạn đã hẹn, không tự chọn một A để giao. Nếu khoản hoàn R3 chưa rõ kết quả, R5 chưa được đánh dấu hoàn thành và không tạo khoản hoàn thứ hai chỉ để thử lại.

## 7. Nhà bán tạm ngừng nhưng trách nhiệm không biến mất

Trạng thái nhà bán cần tách ít nhất các quyền có ý nghĩa khác nhau:

- Tạo và sửa đề xuất bán.
- Nhận đơn mới.
- Xử lý các đơn đã nhận.
- Tiếp nhận đổi trả và phối hợp hoàn tiền.
- Nhận hoặc đối soát khoản thanh toán của nhà bán.

Ví dụ nhà bán chủ động nghỉ một tuần: có thể không nhận đơn mới nhưng vẫn phải giao đơn đã nhận và trả lời yêu cầu đổi trả. Ngược lại, một lệnh hạn chế nghiêm trọng có thể yêu cầu đội vận hành xử lý thay, không cho nhà bán tự xuất hàng.

Không coi “khóa quyền đăng nhập nhà bán” là một thiết kế hoàn chỉnh. Nếu thao tác đó cũng khóa luôn màn hình đổi trả thì cần phương án thay thế để yêu cầu của khách không bị treo. Việc tạm giữ thanh toán cho nhà bán, nếu có, là quyết định tài chính riêng; không được đồng nhất với hoàn tiền cho khách đã hoàn tất.

Cần quy định đầu mối theo từng tình trạng:

| Việc đang mở | Điều phải chốt |
|---|---|
| Đơn sắp đến hạn giao | Ai quyết định tiếp tục, đổi nguồn phù hợp hay hủy; mốc thông báo khách |
| Tiền đã thu, chưa giao | Ai chịu trách nhiệm đối soát và hoàn khi hủy |
| Hàng đã gửi trả | Nơi tiếp nhận, cách xác nhận nhận hàng và người phê duyệt kết quả |
| Đơn đang có khiếu nại | Đầu mối xử lý tiếp tục, không đóng khiếu nại chỉ vì nhà bán bị khóa |

## 8. Mở bán lại là một quyết định mới có điều kiện

### 8.1. Điều kiện trước khi đóng lệnh

Với mỗi lệnh, xác nhận:

1. Nguyên nhân đã được khắc phục đúng phạm vi, không chỉ thay một nhãn trạng thái.
2. Bằng chứng còn phù hợp với dữ liệu và lượng hàng hiện hành.
3. Người đóng lệnh có đúng quyền; nhà bán không tự đóng lệnh do nền tảng ban hành nếu chưa được ủy quyền.
4. Không còn thiếu dữ liệu cần thiết để tính giá, xác định biến thể và thực hiện giao dịch.
5. Tồn cách ly, tồn khả dụng và giữ chỗ đã được xử lý đúng; không tái tạo giữ chỗ đã hết hạn.
6. Những đơn cũ đang giữ, hủy hoặc hoàn tiền có hướng xử lý riêng.

Sau khi đóng, tính lại quyền bán từ **tất cả lệnh còn hiệu lực**. Chỉ phục hồi quyền mua khi mọi điều kiện liên quan đều đạt.

### 8.2. Chống cập nhật cũ làm sống lại quyền bán

Giả sử hệ thống lần lượt có:

```text
Phiên bản 41: O1 được bán.
Phiên bản 42: B1 chặn O1 do dữ liệu.
Phiên bản 43: B2 chặn toàn nhà bán S1.
Phiên bản 44: B1 đã đóng; B2 vẫn hiệu lực.
```

Nếu thông điệp phiên bản 41 đến chậm sau phiên bản 44, không được đưa O1 về trạng thái bán được. Phiên bản 44 cũng không được diễn giải thành “đóng mọi lệnh”. Mỗi thông điệp phải chỉ rõ thay đổi nào và phạm vi nào; phía tiếp nhận bỏ qua thông điệp cũ theo quy tắc phiên bản đã thống nhất.

Sau mở lại, khách phải làm mới giao dịch: kiểm tra giá, quyền ưu đãi, tồn và phí hiện hành. Không tự gửi lại yêu cầu đặt hàng đã bị từ chối, không thu tiền tự động chỉ vì sản phẩm có thể bán trở lại. Một đơn đã hủy hoặc khoản hoàn đã xác nhận không được “khôi phục” bằng cách bật sản phẩm.

## 9. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây dùng chính sách minh họa của bài, đặc biệt điểm chốt ở mục 4 và chính sách tiền ở mục 6.

### AC1. Chặn đúng nhà bán, không chặn đối thủ cùng sản phẩm

- **Cho trước:** O1 thuộc S1 và O2 thuộc S2 cùng bán một biến thể; chỉ O1 có lỗi giá.
- **Khi:** lệnh chặn mua O1 có hiệu lực.
- **Thì:** không tạo giữ hoặc đơn mua mới từ O1; O2 vẫn được kiểm tra theo điều kiện riêng. Giỏ O1 không tự đổi sang O2.

### AC2. Giỏ đã lưu không vượt chặn

- **Cho trước:** khách đã thêm A vào giỏ trước lệnh chặn.
- **Khi:** khách mở giỏ và xác nhận mua sau lúc chặn có hiệu lực.
- **Thì:** A hiện không thể mua; máy chủ từ chối phần giao dịch A kể cả giao diện chưa làm mới. Không phát sinh khoản thu mới cho phần bị từ chối.

### AC3. Ưu đãi và tổng tiền được xác nhận lại

- **Cho trước:** A 300.000 đồng, B 250.000 đồng; mã 50.000 đồng cần ngưỡng 500.000 đồng; phí mua riêng A 20.000 đồng.
- **Khi:** B bị chặn và khách chọn chỉ mua A.
- **Thì:** đề xuất tổng mới là 320.000 đồng, mã bị loại có lý do; chỉ gửi giao dịch khi khách đã xác nhận tổng mới.

### AC4. Hai khách mua sản phẩm cuối trong lúc chặn

- **Cho trước:** chỉ còn một đơn vị được phép bán; hai yêu cầu mua cạnh tranh với một lệnh chặn.
- **Khi:** điểm chốt có thẩm quyền xử lý các thao tác.
- **Thì:** không có hơn một đơn được chấp nhận cho đơn vị đó. Yêu cầu có điểm chốt sau lệnh chặn bị từ chối. Nếu một đơn được nhận trước lệnh chặn, nó chuyển qua chính sách đơn tồn tại chứ không tạo thêm một bản sao khi khách thử lại.

### AC5. Gửi lại yêu cầu đã tạo đơn

- **Cho trước:** yêu cầu K đã tạo đơn D trước khi lệnh chặn hiệu lực; khách chưa nhận phản hồi.
- **Khi:** cùng khách gửi lại K sau khi chặn.
- **Thì:** trả lại kết quả D cùng trạng thái hiện tại; không tạo D2, không giữ tồn hoặc thu tiền lần hai. Nếu tái sử dụng K với nội dung khác, trả lỗi xung đột thay vì coi là một giao dịch mới hợp lệ.

### AC6. Giữ tồn kết thúc đúng một lần

- **Cho trước:** một giữ tạm chưa tạo đơn bị kết thúc bởi lệnh chặn chất lượng.
- **Khi:** tác vụ hết hạn và thông điệp giải phóng được chạy lại.
- **Thì:** lượng giữ được giải phóng một lần; lượng bị cách ly không tăng tồn được bán; lịch sử liên kết cùng mã giữ.

### AC7. Đơn một phần và hoàn tiền không lấy giá hiện hành

- **Cho trước:** đơn A/B có tổng thu 750.000 đồng như mục 6; giá A ngoài thị trường đã đổi.
- **Khi:** hủy một đơn vị A theo chính sách minh họa.
- **Thì:** khoản hoàn là 270.000 đồng; phần giữ lại là 480.000 đồng. B không bị hủy và giảm giá đã phân bổ cho phần giữ lại không bị truy thu.

### AC8. Đóng một lệnh không mở lại khi còn lệnh khác

- **Cho trước:** B1 chặn do dữ liệu và B2 chặn nhà bán cùng khớp O1.
- **Khi:** người có quyền đóng B1.
- **Thì:** O1 vẫn không được mua vì B2; màn hình quản trị thể hiện B2 là nguyên nhân còn lại.

### AC9. Thông điệp mở cũ không thắng chặn mới

- **Cho trước:** bên nhận đã xử lý phiên bản 44 còn B2 hiệu lực.
- **Khi:** thông điệp phiên bản 41 cho bán đến muộn hoặc được gửi lại.
- **Thì:** quyền mua không thay đổi; có dấu vết bỏ qua thông điệp cũ, không âm thầm phục hồi trạng thái.

### AC10. Mở bán lại không tự khôi phục giao dịch cũ

- **Cho trước:** một giỏ từng bị từ chối, một đơn đã hủy và một khoản hoàn đang xử lý.
- **Khi:** mọi lệnh chặn của sản phẩm được đóng.
- **Thì:** giỏ phải kiểm tra lại điều kiện khi khách chủ động mua; đơn không tự sống lại; khoản hoàn tiếp tục theo tiến trình riêng.

### AC11. Nhà bán mất quyền nhận đơn nhưng khách vẫn được hỗ trợ

- **Cho trước:** S1 bị khóa nhận đơn mới và có một yêu cầu trả hàng đang mở.
- **Khi:** khách kiểm tra yêu cầu trả hàng.
- **Thì:** yêu cầu còn được theo dõi và có đầu mối xử lý; không trả lời “sản phẩm không tồn tại” chỉ vì đề xuất bán đã ẩn.

## 10. Dấu vết vận hành cần trả lời được câu hỏi gì?

Không chỉ lưu “ai bấm nút”. Cần nối được lệnh chặn với hậu quả giao dịch:

- Tại sao dòng này không thể mua, lệnh nào đang hiệu lực và phiên bản nào được dùng ở điểm chốt?
- Bao nhiêu giữ tạm đã kết thúc, bao nhiêu lượng chuyển sang cách ly, có thao tác giải phóng gửi lại hay không?
- Đơn nào đã được nhận trước chặn, dòng nào đang giữ xuất và ai chịu trách nhiệm xử lý tiếp?
- Khoản nào đã thu, đang giữ tiền, phải hoàn, đang hoàn và đã hoàn? Trạng thái nào có bằng chứng từ hệ thống thanh toán?
- Lệnh nào đã đóng, ai duyệt, bằng chứng gì và còn nguyên nhân nào ngăn mở lại?

Các số theo dõi hữu ích gồm số giao dịch bị chặn theo nguyên nhân, lượng đơn tồn tại chưa có quyết định quá hạn nội bộ, lượng giữ không được kết thúc đúng hạn, số cập nhật cũ bị bỏ qua và số khoản hoàn chưa có kết quả cuối. Số lượt bị chặn cao không tự chứng minh hệ thống có lỗi; có thể là lệnh chặn đang hoạt động đúng. Cần đối chiếu với phạm vi và mục tiêu của lệnh.

Thông báo cho khách nên nói điều khách cần quyết định: dòng nào chưa mua được, tổng tiền có đổi không, đơn cũ đang được xử lý thế nào và mốc cập nhật dự kiến nếu đã có. Không đưa tên người điều tra, dữ liệu nhạy cảm của nhà bán hoặc kết luận chất lượng chưa được xác minh vào lý do công khai.

## Bài thực hành

Các bài dưới đây độc lập; không cộng tồn hoặc khoản tiền giữa các bài. Mọi chính sách nêu trong đề chỉ áp dụng cho bài tương ứng.

### Bài 1. Chọn phạm vi chặn, không thay nhà bán

**Đầu vào:** Sản phẩm M có biến thể đỏ và xanh. Nhà bán S1 bán cả hai; S2 bán biến thể đỏ. Chỉ giá của đề xuất S1–đỏ bị lỗi. Chưa có đơn, chưa có giữ tồn hoặc tiền đã thu. Đề xuất S1–xanh và S2–đỏ đều đủ điều kiện khác. Khách có giỏ gồm một S1–đỏ và một S1–xanh; trang tìm kiếm vẫn hiển thị dữ liệu cũ.

**Yêu cầu đầu ra:** Viết phạm vi và hành động của lệnh; lập bảng được/không được nhận mua cho ba đề xuất. Nêu cách xử lý giỏ và ít nhất một tiêu chí nghiệm thu chứng minh việc ẩn trang không phải biện pháp chặn duy nhất. Không tự chọn chính sách ưu đãi hoặc phí chưa có trong đề.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

Lệnh D1 chặn mua mới và giữ tồn mới cho đúng S1–đỏ do lỗi giá; không phải toàn sản phẩm M. S1–đỏ không được nhận mua; S1–xanh và S2–đỏ vẫn được đánh giá theo điều kiện riêng, ở đề này đều được mua. Giỏ giữ dấu dòng S1–đỏ nhưng đánh dấu không thể thanh toán; cho khách chủ động chọn phần hợp lệ, tính lại tổng và xác nhận nếu giao dịch thay đổi. Không thay S1–đỏ bằng S2–đỏ vì nhà bán và điều kiện giao dịch không còn giống nhau.

Tiêu chí mẫu: **Cho trước** D1 đã hiệu lực và giao diện còn bản cũ, **khi** khách gửi xác nhận mua S1–đỏ, **thì** máy chủ từ chối đúng dòng, không tạo giữ mới, đơn mới hoặc khoản thu cho dòng bị từ chối. Kiểm thử riêng S1–xanh để chứng minh chặn không lan sai phạm vi. Chưa có giao dịch thu tiền nên không gọi thao tác loại dòng là hoàn tiền.

</details>

### Bài 2. Phân biệt tiền đã thu, giữ xuất và hủy toàn bộ

**Đầu vào:** Đơn F đã nhận và thực thu 456.000 đồng: một P giá gốc 480.000 đồng, giảm giá 48.000 đồng, phí giao 24.000 đồng; chưa xuất, không có thuế tách riêng. Lệnh Q giữ xuất P do chất lượng, chưa có quyết định hủy. Sau đó quyết định H chấp thuận hủy toàn bộ trước giao, hoàn toàn bộ tiền hàng thực trả và phí; chỉ có một khoản thu, chưa có khoản hoàn. Yêu cầu H bị gửi lại hai lần và thông báo kết quả thu tiền cũ đến muộn.

**Yêu cầu đầu ra:** Ghi trạng thái thực hiện và tiền trước H; tính nghĩa vụ hoàn sau H; nêu kết quả khi H được gửi lại, khi kết quả hoàn chưa rõ và khi có bằng chứng hoàn thành. Chỉ ra có được đưa hàng về tồn bán được hay không.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

Trước H, dòng đang giữ xuất nhưng đơn chưa hủy; khoản thu 456.000 đồng vẫn là khoản thu gốc, chưa có căn cứ nói đã hoàn. Sau H, tiền hàng thực trả là 432.000 đồng; cộng phí 24.000 đồng thành nghĩa vụ hoàn 456.000 đồng. Gắn H với một lượng P và một nghĩa vụ hoàn; các lần gửi lại trả kết quả hiện tại, không tạo nghĩa vụ hay khoản thu thứ hai. Thông báo khoản thu cũ chỉ đối chiếu vào khoản thu đã có, không phục hồi đơn đã hủy.

Nếu hoàn chưa rõ, giữ trạng thái đang đối soát và tra giao dịch cũ; không giả định thất bại rồi lập một khoản hoàn độc lập. Chỉ ghi đã hoàn khi có bằng chứng kết quả cuối tương ứng. Kết thúc giữ của đơn không đồng nghĩa hàng P đủ chất lượng: nếu Q còn áp dụng, lượng trả về vẫn không được bán. Tổng hoàn thành công và phần giá trị giữ lại phải bằng 456.000 đồng; khi hoàn toàn bộ thành công, phần giữ lại bằng 0.

</details>

### Bài 3. Kết hợp dữ liệu, nhà bán và giao dịch cũ

Cửa hàng S3 có đề xuất bán C và D. Các dữ kiện sau độc lập với ví dụ A/B:

- C có giá 240.000 đồng/đơn vị, tồn được phép bán ban đầu là 2; không có tồn cách ly.
- Khách K1 giữ tạm 1 C nhưng chưa tạo đơn. Sau giữ, còn 1 C được phép giữ mới.
- Đơn E của khách K2 đã được chấp nhận, đã thu tiền: 1 D giá 360.000 đồng, giảm 36.000 đồng, phí giao 20.000 đồng. Đơn chưa xuất.
- Lệnh X chặn mua mới C do dữ liệu biến thể thiếu thông tin bắt buộc. Chính sách áp dụng cho cả giữ tạm chưa tạo đơn.
- Sau đó, lệnh Y chặn toàn S3 nhận đơn mới do nhà bán tạm nghỉ. Nhà bán vẫn được thực hiện đơn đã nhận và xử lý đổi trả.
- Nhân viên sửa dữ liệu C và được duyệt đóng X; Y chưa đóng.
- K1 gửi lại cùng yêu cầu cũ, nhưng yêu cầu đó chưa từng tạo đơn. K2 đề nghị hủy toàn bộ E trước xuất và được chấp nhận. Chính sách tình huống hoàn toàn bộ tiền hàng thực trả và phí giao khi hủy toàn bộ trước xuất.

Hãy trả lời:

1. Khi X có hiệu lực, giữ của K1 và tồn được phép giữ mới thay đổi thế nào?
2. Sau khi X đóng, C có mua được không? D có nhận đơn mới được không?
3. Gửi lại yêu cầu K1 có thể tạo đơn bằng giữ cũ không?
4. Y có tự làm hủy E không? Nếu K2 hủy theo quyết định riêng, hoàn bao nhiêu?
5. Nêu hai điều kiện cần kiểm tra trước khi S3 mở lại bán và một việc không được tự động thực hiện khi mở lại.

<details>
<summary>Đáp án gợi ý Bài 3 — khớp các yêu cầu 1–5</summary>

1. X kết thúc giữ tạm 1 C đúng một lần. Vì không có chặn chất lượng hay cách ly trong đề, tồn vật lý chưa cam kết trở về 2; nhưng lượng có thể giữ mới để bán C vẫn là 0 do X đang chặn. Phải phân biệt lượng hàng chưa cam kết với lượng được phép bán.
2. C chưa mua được vì Y còn hiệu lực. D cũng không nhận đơn mới do Y áp dụng toàn S3. Đóng X không đóng Y.
3. Không. Y đang chặn, giữ cũ đã kết thúc và chưa có đơn để trả lại như một kết quả thành công. Có thể trả kết quả thất bại đã ghi nhận cho cùng mã yêu cầu theo hợp đồng chống trùng; muốn thử giao dịch mới sau mở lại phải làm mới điều kiện và dùng cơ chế yêu cầu mới được quy định. Không tái tạo giữ cũ chỉ vì khách bấm lại.
4. Y chỉ chặn nhận đơn mới nên không tự hủy E. Khi hủy E được chấp thuận theo chính sách riêng, tiền hoàn là `360.000 - 36.000 + 20.000 = 344.000 đồng`, bằng toàn bộ tiền đã thu trong đề. Cần theo dõi đến kết quả hoàn cuối, không coi việc chấp nhận hủy là đã hoàn xong.
5. Ví dụ: xác nhận Y đã được người có quyền đóng và không còn lệnh chặn khác; kiểm tra dữ liệu hiện hành, tồn bán được và khả năng giao. Không tự khôi phục E đã hủy hoặc tự đặt lại C cho K1.

</details>

### Bài 4. Đặc tả cuộc đua đặt hàng, chặn bán và mở lại

**Đầu vào:** Đề xuất T có đúng một đơn vị đủ điều kiện. Điểm chốt có thẩm quyền đã ghi thứ tự: 701 nhận yêu cầu K1 mua một T và tạo đơn D1, giữ đúng một T; 702 lệnh Z chặn mua mới T do dữ liệu; 703 nhận yêu cầu K2 mua một T. D1 đã thực thu 300.000 đồng. Chính sách Z cho tiếp tục các đơn đã nhận trước chặn và không chặn xuất. K1 gửi lại cùng mã, cùng nội dung ở thứ tự 704. Ở thứ tự 705, thêm lệnh V chặn nhà bán nhận đơn mới; 706 đóng Z nhưng V còn hiệu lực. Thông điệp cho bán phiên bản cũ đến sau 706. Không có yêu cầu hủy hoặc trả hàng.

**Yêu cầu đầu ra:** Viết bảng kết quả D1/K2/gửi lại K1/mở lại và bốn tiêu chí Given–When–Then. Nêu cách xử lý khi đổi nội dung nhưng giữ mã K1. Chứng minh không bán quá một, không thu hoặc giữ trùng và không mở sai khi còn V.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

| Đối tượng | Kết quả và lý do |
|---|---|
| D1 | Đã nhận ở 701 trước Z nên tiếp tục theo chính sách, giữ một T và ghi một khoản thu 300.000 đồng; không tự hủy |
| K2 | Bị từ chối ở 703 vì Z đã hiệu lực; không được giữ hoặc thu mới, dù trang còn hiển thị T |
| Gửi lại K1 | Trả D1 và trạng thái thực tế; không thêm đơn, giữ hoặc khoản thu. Cùng mã nhưng đổi số lượng là xung đột nội dung, không chấp nhận phần tăng |
| Sau 706 | V vẫn chặn nhà bán; đóng Z không đủ mở bán. Thông điệp cũ không được ghi đè phiên bản hiện hành. D1 không bị đánh giá lại thành đơn mới |

Bốn tiêu chí mẫu:

1. **Cho trước** chỉ một T và D1 đã chốt 701, **khi** yêu cầu khác cạnh tranh sau đó, **thì** tổng lượng được nhận/giữ cho cùng đơn vị không vượt một; khi có Z, yêu cầu mới sau 702 còn phải bị chặn quyền bán.
2. **Cho trước** K1 đã tạo D1 và đã thu tiền, **khi** nhận lại cùng mã/nội dung, **thì** trả D1, số đơn và tổng thu vẫn là một đơn/300.000 đồng, lượng giữ vẫn một.
3. **Cho trước** Z không chặn thực hiện đơn đã nhận, **khi** xử lý D1 sau 702, **thì** tiếp tục thực hiện theo cam kết, không coi K1 gửi lại là lần mua mới và không sinh nghĩa vụ hoàn khi chưa có căn cứ hủy.
4. **Cho trước** V còn hiệu lực ở 706, **khi** đóng Z và nhận thông điệp cho bán cũ, **thì** T vẫn không nhận mua mới; lưu nguyên nhân V và dấu vết bỏ qua phiên bản cũ. Giao dịch tương lai sau khi mọi chặn đã gỡ phải do khách chủ động xác nhận theo điều kiện mới.

</details>

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Hệ quả hoặc nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Chỉ ẩn sản phẩm để tạm ngừng bán | Giỏ đã lưu hoặc đường gọi đặt hàng vẫn nhận giao dịch vì không có kiểm soát tại điểm chốt | Gắn lệnh chặn vào quyết định máy chủ; kiểm thử xác nhận mua bằng giao diện cũ và yêu cầu không tạo giữ/thu mới |
| Chặn toàn sản phẩm dù chỉ giá một đề xuất bị lỗi | Nhà bán hoặc biến thể không liên quan bị mất quyền bán, phạm vi không khớp bằng chứng | Chọn rõ nhà bán, biến thể, kênh và hành động; thử đối chứng một đề xuất không thuộc phạm vi |
| Một cờ bật/tắt thay mọi nguyên nhân | Sửa dữ liệu hoặc nhà bán hoạt động lại vô tình gỡ cả chặn chất lượng độc lập | Lưu từng mã lệnh; đóng đúng mã và tính lại mọi lệnh còn hiệu lực trước khi kết luận được mua |
| Cứ có giữ tạm thì được chốt đơn sau chặn | Nhầm giữ tồn với đơn đã cam kết làm giao dịch vượt mốc hiệu lực | Nêu rõ điểm chấp nhận, chính sách đơn cũ và thứ tự có thẩm quyền; kết thúc giữ chưa thành đơn đúng một lần |
| Giải phóng giữ là cộng ngay vào tồn bán được | Hàng vẫn cách ly hoặc đề xuất vẫn bị chặn nhưng lại được đặt mua | Kết thúc quyền giữ riêng với trạng thái chất lượng; chỉ đưa vào lượng được bán khi đủ cả điều kiện tồn và quyền bán |
| Đổi toàn đơn sang hủy khi một lô bị giữ xuất | Hủy sai dòng B, mất cam kết của hàng đã giao; chưa có quyết định hủy nhưng đã ghi hoàn | Ra quyết định theo dòng/lượng, phân biệt giữ xuất–hủy–nghĩa vụ hoàn–kết quả tiền; có hạn xử lý và đầu mối |
| Hoàn theo giá niêm yết hiện tại hoặc truy thu mã giảm | Làm sai số thực trả, có thể hoàn vượt thu hoặc giảm quyền lợi phần giữ lại | Dùng phân bổ tiền gốc của lượng được hủy/trả, chính sách phí và tổng đã hoàn; đối chiếu tổng hoàn cộng phần giữ lại |
| Mở bán lại rồi đóng cả sự cố | Đơn giữ xuất, khoản hoàn, yêu cầu đổi trả bị bỏ quên; đơn đã hủy có thể sống lại | Theo dõi các vòng đời độc lập tới kết quả, không phục hồi giao dịch cũ; kiểm tra phiên bản và buộc xác nhận giao dịch mới |

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái không hiển thị chưa chứng minh rằng một đề xuất bán không thể được đặt mua?
2. Lệnh chặn mua mới khác lệnh giữ xuất ở điểm nào khi xét một đơn đã được chấp nhận?
3. Vì sao đóng một lệnh dữ liệu chưa đủ cho phép nhà bán nhận đơn trở lại?
4. Giải phóng một giữ tồn có thể không làm tăng tồn được phép bán trong hai trường hợp nào?
5. Thông báo thanh toán thành công đến sau lệnh chặn có tự tạo quyền bán hoặc tự làm đơn cũ sống lại không? Vì sao?
6. Vì sao cần phân biệt nghĩa vụ hoàn, đang hoàn và đã hoàn khi giải quyết sự cố chất lượng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra — 1–6</summary>

1. Hiển thị là quyết định kênh; liên kết, giỏ cũ hoặc yêu cầu trực tiếp vẫn có thể tồn tại. Phải kiểm tra quyền bán tại điểm cam kết trên máy chủ, không lấy màn hình làm bằng chứng duy nhất.
2. Chặn mua mới ngăn nhận cam kết mới; giữ xuất ngăn thực hiện một phần cam kết đã có. Đơn cũ có thể được tiếp tục, giữ xử lý hoặc hủy theo chính sách riêng, không suy từ một nhãn sản phẩm.
3. Có thể còn chặn chất lượng, chặn nhà bán hoặc thiếu điều kiện cơ bản khác. Mỗi lệnh giữ nguyên lý do/phạm vi; quyền mua chỉ phục hồi sau khi tính lại tất cả điều kiện liên quan.
4. Hàng được giải phóng vẫn thuộc lượng cách ly chất lượng; hoặc hàng vật lý đã sẵn nhưng đề xuất vẫn bị lệnh chặn mua. Kết thúc quyền giữ không tạo bằng chứng hàng đạt chất lượng hay đề xuất được bán.
5. Không. Trước hết đối chiếu giao dịch vào đơn đã chấp nhận hoặc khoản tiền thực thu. Tiền đến không thay điểm chốt đơn; tiền thu cho giao dịch không có đơn hợp lệ cần xử lý nghĩa vụ riêng, đơn đã hủy không tự phục hồi.
6. Quyết định phải hoàn xác lập trách nhiệm nhưng chưa chứng minh tiền đã xử lý; đang hoàn có thể chờ kết quả. Chỉ bằng chứng hoàn thành mới cho phép ghi đã hoàn, nhờ đó không thông báo sai hoặc gửi lại tạo hoàn trùng khi kết quả còn chưa rõ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lệnh có mã, nguyên nhân, phạm vi, hành động bị chặn, hiệu lực, người duyệt và điều kiện gỡ kiểm chứng được.
- [ ] Kiểm thử đề xuất ngoài phạm vi để chứng minh chặn không lan sang biến thể hoặc nhà bán không liên quan.
- [ ] Giỏ cũ và yêu cầu đặt hàng qua dữ liệu giao diện cũ không vượt kiểm tra có thẩm quyền tại điểm chốt.
- [ ] Chính sách phân biệt giữ tạm chưa thành đơn với đơn đã nhận trước chặn; cuộc đua đặt hàng/chặn có thứ tự quyết định rõ.
- [ ] Hai khách tranh đơn vị cuối không tạo lượng cam kết vượt tồn; gửi lại cùng mã/nội dung không tạo đơn, giữ hoặc thu trùng.
- [ ] Kết thúc giữ đúng một lần; hàng cách ly không quay về lượng được bán chỉ vì quyền giữ của đơn chấm dứt.
- [ ] Giỏ chỉ mua phần hợp lệ có tổng, ưu đãi và phí được tính lại và được khách xác nhận trước giao dịch thay đổi.
- [ ] Quyết định đơn tồn tại theo dòng và số lượng; trạng thái giữ xuất không tự biến thành hủy hoặc đã hoàn.
- [ ] Hoàn từng phần bám tiền thực trả và giảm giá phân bổ gốc; tổng đã hoàn cộng phần còn giữ đối chiếu được với tiền thực thu.
- [ ] Khoản hoàn chưa rõ kết quả có tham chiếu và đối soát; một nghĩa vụ không sinh hoàn trùng do gửi lại.
- [ ] Đóng một lệnh khi còn lệnh khác không mở bán; thông điệp cũ không thắng phiên bản hiện hành, đơn đã hủy không tự sống lại.
- [ ] Nhà bán mất quyền nhận đơn vẫn có đầu mối cho đơn, đổi trả và khoản tiền đang mở; mọi việc giữ xử lý có hạn cập nhật và người chịu trách nhiệm.

## Kết luận

Thiết kế tốt giữ được ba sự thật độc lập: hàng nào được phép bán mới, cam kết nào còn phải thực hiện và khoản tiền nào còn thuộc về khách. Lệnh chặn phải nối được cả ba mà không xóa lịch sử hoặc làm thay đổi giao dịch ngoài phạm vi đã được quyết định.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khái niệm và hành vi sản phẩm thực tế; bộ lệnh, điểm chốt, chính sách ưu đãi/phí và ví dụ tiền trong bài là thiết kế giả định, không phải mô tả sẵn có của các nền tảng này.

1. [Shopify Help Center — Product status and availability](https://help.shopify.com/en/manual/products/product-status): Tra cách phân biệt trạng thái sản phẩm, khả năng có mặt trên kênh và việc không hiển thị; tránh đồng nhất khả năng tìm thấy với quyền giao dịch.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Đối chiếu tồn thực có, tồn khả dụng, lượng cam kết và lượng không khả dụng như hàng chờ kiểm tra chất lượng.
3. [Stripe — Partial refunds: A guide for businesses](https://stripe.com/resources/more/partial-refunds): Tra quan hệ giữa hoàn một phần với giao dịch gốc và việc cần xác định chính sách hoàn phí riêng.
4. [Stripe Help & Support — Understanding refund statuses](https://support.stripe.com/questions/understanding-refund-statuses?locale=en-GB): Tra ý nghĩa trạng thái của một khoản hoàn để phân biệt việc khởi tạo xử lý với kết quả cần theo dõi.
