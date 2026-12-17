# Xử lý thông tin sản phẩm không nhất quán giữa danh sách và trang chi tiết

> Trọng tâm là bảo đảm khách nhìn thấy và chấp nhận cùng một mặt hàng, cùng điều kiện thương mại khi đi từ danh sách sang trang chi tiết rồi đặt mua. Nguyên tắc cốt lõi: không chọn màn hình nào “thắng” chỉ vì nó nằm sau; phải đối chiếu đúng biến thể, nhà bán, quy cách, ngữ cảnh và phiên bản, sau đó bảo vệ điều kiện đã được chấp nhận trên từng dòng đơn.

## Mục tiêu học tập

- Phân biệt chênh lệch hiển thị hợp lệ theo ngữ cảnh với mâu thuẫn có thể khiến khách mua sai hàng hoặc sai giá.
- Xác định phạm vi dữ liệu cần đối chiếu từ thẻ sản phẩm, trang chi tiết, dòng giỏ đến bản chốt đơn.
- Thiết kế kết quả nghiệp vụ khi giá, ưu đãi, hình ảnh, khả dụng hoặc điều kiện hậu mãi giữa hai bề mặt không khớp.
- Tính lại tiền phải trả và hoàn một phần từ các điều kiện đã chốt, không lấy dữ liệu danh mục hiện tại thay lịch sử mua.
- Viết tiêu chí nghiệm thu cho dữ liệu cũ, tranh chiếc cuối, yêu cầu gửi lại và thay đổi điều kiện trước khi khách xác nhận.

## 1. Mâu thuẫn nào cần xử lý trong giao dịch?

Danh sách giúp khách lựa chọn; trang chi tiết giúp khách kiểm tra lựa chọn; giỏ và bước chốt chuyển lựa chọn thành một giao dịch cụ thể. Cả ba có thể hiển thị ít hoặc nhiều thông tin khác nhau, nhưng không được làm khách tưởng mình đang mua một cấu hình trong khi dòng đặt hàng lại mang cấu hình khác.

Ví dụ, danh sách ghi “Bình 500 ml, xanh, 180.000 đồng” nhưng trang chi tiết tự chọn bình 750 ml, đỏ, 250.000 đồng. Mỗi mức giá có thể đúng cho một biến thể, nhưng luồng chuyển tiếp đang sai nếu không giữ lựa chọn hoặc không cho khách nhận biết việc đổi lựa chọn. Ngược lại, danh sách ghi rõ “Từ 180.000 đồng” cho cả nhóm và trang chi tiết hiện 250.000 đồng sau khi khách chủ động chọn 750 ml có thể hoàn toàn hợp lệ.

### 1.1. Ba câu hỏi trước khi gọi là không nhất quán

1. **Có đang nói về cùng đối tượng không?** Cùng sản phẩm cha chưa đủ. Cần cùng biến thể, nhà bán/chào bán và đơn vị bán.
2. **Có cùng điều kiện không?** Khách vãng lai và khách có hợp đồng, khu vực giao khác nhau, thời điểm khác nhau hoặc lượng mua khác nhau có thể có giá và khả năng đáp ứng khác nhau.
3. **Thông tin có cùng ý nghĩa không?** “Giá từ”, “giá mỗi chiếc khi mua hộp”, “còn trong mạng lưới kho” và “lượng đã dành riêng cho khách” không thể dùng thay nhau.

Chỉ khi đã làm rõ ba câu này mới kết luận một giá trị bị cũ, tính sai, gắn sai phạm vi hoặc trình bày gây hiểu nhầm. Không đóng lỗi bằng cách làm hai con số giống nhau trong khi hai nơi vẫn mô tả hai phạm vi khác nhau.

### 1.2. Phân biệt khác biệt hợp lệ và lỗi

| Quan sát | Có thể hợp lệ khi nào? | Dấu hiệu phải xử lý |
|---|---|---|
| Danh sách 180.000, chi tiết 250.000 | Danh sách ghi khoảng giá; khách đã chọn biến thể có giá 250.000 | Cả hai đều ghi cùng biến thể nhưng không có giải thích cho chênh lệch |
| Danh sách “còn hàng”, chi tiết không giao được | Danh sách nói toàn mạng lưới; khu vực vừa chọn không có phương án đáp ứng và phạm vi được công bố rõ | Thẻ sản phẩm cam kết giao tới địa chỉ đã biết nhưng chi tiết dùng cùng địa chỉ lại từ chối |
| Giá trước và sau đăng nhập khác nhau | Điều kiện giá thành viên có thật, khách đủ điều kiện và được thông báo | Giữ giá thành viên cho người không đủ quyền, hoặc âm thầm tăng giá khi xác nhận |
| Ảnh trên danh sách khác ảnh chi tiết | Ảnh nhóm có nhãn minh họa; cấu hình chọn được thể hiện rõ bằng ảnh hoặc mô tả đúng | Ảnh và nhãn khiến khách hiểu có phụ kiện mà dòng mua không bao gồm |
| Chính sách đổi trả khác nhau | Danh sách chỉ tóm tắt và chỉ rõ ngoại lệ; chính sách đúng của mặt hàng được xem trước khi mua | Danh sách nói “đổi trả mọi sản phẩm” nhưng chi tiết có ngoại lệ trái với lời hứa đó |
| Còn hàng lúc xem, hết khi chốt | Chưa có giữ chỗ và có giao dịch khác giữ trước | Hệ thống vẫn tạo cam kết thành công cho hai khách mua cùng chiếc cuối |

Bài học tập trung vào phân tích nghiệp vụ thương mại điện tử. Không lặp lại kỹ thuật khảo sát, quản lý yêu cầu hay cách lập sơ đồ BA chung; sản phẩm bàn giao ở đây là các quy tắc và kết quả có thể kiểm chứng trên hàng, tiền và quyền lợi khách hàng.

## 2. Xác định đơn vị đối chiếu thay vì chỉ so tên sản phẩm

Một thẻ sản phẩm có thể đại diện cho nhiều biến thể hoặc nhiều chào bán. Trang chi tiết có thể đổi lựa chọn mặc định khi địa chỉ, tài khoản hoặc nhà bán thay đổi. Vì vậy, tên hiển thị không phải khóa đủ tin cậy để nối hai bề mặt.

### 2.1. Bộ nhận diện cho một lựa chọn mua

| Nhóm | Thông tin cần phân biệt | Tác dụng nghiệp vụ |
|---|---|---|
| Hàng được chọn | Định danh sản phẩm, biến thể và các thuộc tính tạo biến thể | Ngăn chọn xanh 500 ml nhưng giữ hàng đỏ 750 ml |
| Cách bán | Chiếc/hộp/bộ, số thành phần, lượng đặt và bước số lượng | Ngăn nhầm giá mỗi chiếc với giá một hộp hoặc giữ sai lượng cơ sở |
| Bên bán | Nhà bán, mã chào bán và tình trạng chào bán | Ngăn dùng giá của A, tồn của B và chính sách hậu mãi của C |
| Ngữ cảnh | Tiền tệ, kênh, loại khách, nơi nhận, thời điểm, lượng mua | Giải thích sự khác biệt có căn cứ; không gán điều kiện này sang ngữ cảnh khác |
| Điều kiện tiền | Giá gốc, ưu đãi đủ điều kiện, nền tính, phí đã biết và phí chưa xác định | Phân biệt giá quảng bá với tổng tiền của một lần mua |
| Độ mới và hiệu lực | Phiên bản hoặc mốc đánh giá có ý nghĩa, thời hạn kết quả nếu áp dụng | Xác định bản nào được dùng khi chấp nhận, không chỉ bản nào tải về sau |

Không bắt buộc hệ thống triển khai mọi thông tin thành một cấu trúc kỹ thuật duy nhất. Điều bắt buộc là có thể truy vết: **khách đã thấy điều kiện gì cho lựa chọn nào, hệ thống đã xác minh điều kiện nào và khách đã đồng ý bản nào**.

### 2.2. Cần định nghĩa quy tắc tổng hợp của danh sách

Nếu danh sách gom nhiều chào bán, cần nói rõ giá thấp nhất được chọn từ tập nào: đang mở bán, giao được tới nơi nhận hiện tại, đúng tiền tệ, đúng nhóm khách và đúng lượng mua hay chưa. Không lấy giá của một chào bán đã đóng để làm “giá từ” nếu cách trình bày khiến khách hiểu vẫn mua được mức đó.

Tương tự, “còn 3” phải có phạm vi: 3 chiếc của biến thể đang chọn, 3 của cả nhóm, hay 3 tại một kho. Số khả dụng là kết quả theo điều kiện bán, không nhất thiết bằng tồn vật lý. Hàng đã được giữ hợp lệ, hàng cách ly hoặc nguồn không được phép phân bổ không được hứa thêm chỉ vì còn trong kho.

Ví dụ, sản phẩm cha có 2 bình xanh 500 ml và 1 bình đỏ 750 ml. Nếu thẻ đang hiển thị cấu hình xanh 500 ml thì ghi “Còn 3 chiếc” là sai phạm vi. Đổi nhãn thành “Nhóm sản phẩm còn hàng” có thể giải quyết phần diễn đạt, nhưng khi chọn xanh 500 ml vẫn phải kiểm chứng lượng của đúng biến thể đó.

### 2.3. Bản hiển thị, bản tính và bản chốt có vai trò riêng

- **Bản hiển thị:** bằng chứng thông tin khách được cung cấp; có thể là tóm tắt hoặc ước tính có ghi rõ.
- **Bản tính giao dịch:** kết quả kiểm tra cho giỏ, lượng, khách và nơi nhận cụ thể; có thể còn phải xác nhận lại khi điều kiện thay đổi.
- **Bản chốt dòng đơn:** căn cứ điều kiện đã được chấp nhận; lưu hoặc tham chiếu bền vững tới giá, ưu đãi phân bổ, quy cách và chính sách liên quan.

Hai trang có thể được đồng bộ lại sau khi phát hiện lỗi nhưng việc đó không tự sửa điều kiện của đơn đã tạo. Không dùng “giờ trang chi tiết hiển thị đúng rồi” để kết luận đã xử lý xong khách từng bị thu sai tiền hoặc đơn vẫn mang cấu hình sai.

## 3. Phân loại nguyên nhân và chọn nguồn theo từng sự thật

### 3.1. Các nhóm cần kiểm tra

| Nhóm nguyên nhân | Ví dụ quan sát được | Câu hỏi nghiệp vụ cần trả lời |
|---|---|---|
| Sai nhận diện | Liên kết từ thẻ 500 ml mở mặc định 750 ml | Có bảo toàn lựa chọn không? Nếu không còn lựa chọn cũ, khách được thông báo thế nào? |
| Sai ngữ cảnh | Danh sách dùng giá thành viên, chi tiết dùng giá vãng lai | Đang áp dụng cho chủ thể nào? Khách có được biết điều kiện hưởng giá không? |
| Sai hiệu lực | Một nơi còn ưu đãi đã hết, nơi kia đã tính chương trình mới | Mốc bắt đầu/kết thúc và điểm chốt quyền ưu đãi là gì? |
| Dữ liệu đến khác thứ tự | Phản hồi cũ của biến thể trước ghi đè lựa chọn mới | Kết quả có còn thuộc lựa chọn và ngữ cảnh hiện tại không? |
| Tổng hợp sai | Giá thấp nhất lấy từ chào bán ngừng bán | Tập nguồn và điều kiện loại bỏ được định nghĩa thế nào? |
| Cách diễn đạt sai | Ghi “giá 50.000” nhưng phải mua hộp 10 chiếc | Đơn vị tiền và lượng tối thiểu được khách hiểu trước khi thao tác không? |
| Lỗi nghiệp vụ thật | Cùng điều kiện nhưng hai bộ tính ưu đãi cho hai số tiền | Bộ quy tắc nào được phê duyệt? Đơn đã phát sinh cần xử lý quyền lợi ra sao? |

Lỗi bộ nhớ đệm hoặc đồng bộ là giải thích kỹ thuật, chưa phải kết quả nghiệp vụ. BA phải chỉ ra trong thời gian thông tin chưa khớp, điều gì vẫn được phép làm, điều gì phải dừng và khách được biết gì.

### 3.2. Không có quy tắc “luôn lấy trang chi tiết”

Nguồn chuẩn được xác định theo loại sự thật và thời điểm quyết định:

- Quy cách và cấu hình dựa vào định nghĩa mặt hàng có hiệu lực, không dựa vào câu quảng cáo tự do.
- Giá và quyền dùng ưu đãi dựa vào bộ quy tắc đã được phê duyệt cho ngữ cảnh giao dịch; không tự chọn giá cao hơn hay thấp hơn để kết thúc đối chiếu.
- Khả năng cam kết hàng dựa vào kết quả kiểm tra và giữ đúng tài nguyên tại mốc chốt, không dựa vào huy hiệu “còn hàng” trước đó.
- Điều kiện đơn đã được chấp nhận dựa vào hồ sơ giao dịch gốc, không dựa vào danh mục đang thay đổi.
- Trạng thái tiền dựa vào kết quả thu hoặc hoàn được xác nhận của đúng giao dịch, không dựa vào trang quay về hoặc email đã gửi.

Một nguồn có thể đúng về danh tính nhưng chưa có thông tin mới về tồn. Nếu nguồn cần thiết lỗi hoặc kết quả chưa rõ, kết quả phù hợp là **chưa xác minh được**, không phải mặc định còn hàng, hết hàng hoặc miễn phí.

### 3.3. Kiểm tra trước và sau điểm chấp nhận

Trước điểm chấp nhận, thay đổi điều kiện có thể dẫn tới tính lại và xin xác nhận. Sau điểm chấp nhận, thay đổi là xử lý cam kết đã phát sinh: giữ nguyên, xin thỏa thuận thay thế, hủy theo quy tắc hoặc xử lý quyền lợi tương ứng. Không được gọi cả hai là “refresh giá”.

Nếu cửa hàng đã hứa giữ một mức giá trong một khoảng thời gian, cần kiểm tra giao dịch có nằm trong phạm vi lời hứa đó không. Nếu chưa có chính sách cho việc đã chấp nhận giá sai, phải đưa vụ việc tới người có quyền quyết định, theo dõi việc còn mở và không tự tăng thu, giảm hoàn hay kết luận khách mất quyền. Ví dụ trong bài chỉ sử dụng chính sách giả định rõ ràng, không đặt ra quy định pháp lý chung.

## 4. Hợp đồng xử lý từ danh sách đến chốt đơn

### 4.1. Khi chuyển từ thẻ sản phẩm sang trang chi tiết

Lựa chọn được giữ nếu vẫn tồn tại và còn phù hợp. Trang chi tiết phải làm rõ cấu hình, nhà bán, quy cách, giá và điều kiện của lựa chọn đó. Nếu không thể tiếp tục lựa chọn cũ, không âm thầm thay bằng mặt hàng khác chỉ vì cùng tên sản phẩm cha.

Khi hai nơi không khớp, xử lý theo bảng quyết định thay vì một thông báo “đã cập nhật” chung chung:

| Điều kiện | Kết quả đối với lựa chọn | Kết quả đối với tiền/hàng | Thông tin cho khách |
|---|---|---|---|
| Khác nhãn nhưng cùng định danh/quy cách, không đổi điều kiện | Có thể chuẩn hóa nhãn | Không tự tạo giỏ, giữ hay khoản thu mới | Hiển thị đúng lựa chọn, không giả vờ đây là mặt hàng mới |
| Khác giá hoặc quyền ưu đãi trước chấp nhận | Giữ lựa chọn, đưa bản tính mới | Chưa thu theo bản cũ; chưa khẳng định giữ hàng nếu chưa có giữ | Chỉ rõ điều kiện thay đổi và tổng tiền mới trước xác nhận |
| Khác biến thể/nhà bán/đơn vị bán | Chặn tiến hành như cùng lựa chọn | Không dùng chung tồn, giá hay chính sách | Yêu cầu chọn hoặc xác nhận đúng đối tượng |
| Khác lượng khả dụng, chưa giữ hàng | Kiểm lại lượng yêu cầu | Chỉ nhận lượng có thể cam kết theo chính sách | Báo thiếu, cho sửa hoặc dừng; không tự thay quy cách |
| Nguồn giá/tồn chưa có kết quả rõ | Chưa đủ cơ sở chấp nhận | Không suy thành công hay khởi tạo thu mới tùy ý | Cho biết đang xác minh, có cách tiếp tục đúng yêu cầu cũ |
| Thông tin danh mục mới khác đơn đã chốt | Không sửa lịch sử mua | Hậu mãi dùng bản chốt của đúng dòng | Tách thông tin hiện tại khỏi điều kiện áp dụng cho đơn cũ |

Không phải mọi chênh lệch đều cần một cửa sổ xác nhận riêng. Một cách diễn đạt đúng ngay ở nơi khách xem có thể đủ khi không làm thay đổi lựa chọn hoặc nghĩa vụ. Nhưng không được dùng thao tác kỹ thuật cập nhật trang làm bằng chứng rằng khách đã đồng ý một tổng tiền cao hơn hoặc một nhà bán khác.

### 4.2. Tính lại ở cấp giỏ, giữ căn cứ ở cấp dòng

Khi giá của một dòng thay đổi, tổng giỏ và quyền dùng ưu đãi toàn giỏ có thể đổi theo. Cần kiểm tra ít nhất: điều kiện khách, tập dòng đủ điều kiện, ngưỡng giá trị, cách cộng dồn, trần giảm, phí giao và cách phân bổ phần giảm toàn giỏ về dòng/đơn vị.

Ví dụ, một dòng hết hàng bị bỏ khỏi giỏ có thể khiến các dòng còn lại mất mã toàn đơn. Không được chỉ trừ tiền dòng bị bỏ rồi giữ nguyên mọi ưu đãi. Cũng không tự bỏ dòng và thu tổng mới mà chưa có lựa chọn hoặc xác nhận theo chính sách đã công bố.

Bản chốt cần giải thích được: số tiền dòng trước giảm, giảm trực tiếp, giảm toàn giỏ phân bổ, tiền hàng khách trả, phí riêng và lượng giữ tương ứng. Đây là căn cứ để hoàn đúng một phần thay vì chia đều tổng thu cho số món.

### 4.3. Kết quả cũ không được ghi đè lựa chọn mới

Khách chọn xanh rồi chọn đỏ; kết quả của xanh đến sau đỏ. Kết quả xanh vẫn có thể là một bản ghi hợp lệ của lần xem trước, nhưng không còn quyền thay đổi phần giá/ảnh/khả dụng đang trình bày cho lựa chọn đỏ. Cần kiểm tra sự tương ứng với lựa chọn và ngữ cảnh hiện tại.

Một bộ dữ liệu mới hơn theo giờ nhận không tự mới hơn theo hiệu lực. Bản giá có hiệu lực từ ngày mai không được dùng hôm nay chỉ vì tải về sau. Ngược lại, thông tin cũ về tồn không được làm hồi sinh một giữ chỗ đã hết hoặc một chiếc đã được khách khác giữ.

### 4.4. Tồn cuối và yêu cầu gửi lại

Danh sách và chi tiết cùng hiển thị còn một chiếc vẫn không tạo quyền giữ cho hai khách. Tại mốc giữ theo chính sách, chỉ một yêu cầu được phân bổ chiếc cuối. Bên không giữ được nhận kết quả không đáp ứng; nếu đã phát sinh tiền thì phải theo dõi nhánh tiền tương ứng, không chỉ đổi huy hiệu sang hết hàng.

Gửi lại cùng mã và cùng nội dung phải nối về giao dịch/kết quả cũ, không tạo thêm đơn, giữ thêm hoặc thu thêm tiền. Cùng mã nhưng nội dung đã đổi phải được phát hiện xung đột. Một lần xem lại chi tiết không phải một yêu cầu mua mới và cũng không phải một lần xác nhận giá mới.

```mermaid
flowchart TD
    A["Khách chọn thẻ sản phẩm"] --> B["Giữ đúng biến thể chào bán và ngữ cảnh"]
    B --> C["Đối chiếu thông tin chi tiết với lựa chọn"]
    C --> D{"Có mâu thuẫn ảnh hưởng giao dịch?"}
    D -->|"Có"| E["Xác minh theo nguồn và hiệu lực của từng dữ kiện"]
    E --> F{"Đã có kết quả đủ rõ?"}
    F -->|"Chưa"| G["Giữ trạng thái cần xác minh không suy đoán thành công"]
    F -->|"Có"| H["Đưa điều kiện và bản tính thay đổi cho khách"]
    D -->|"Không"| I["Kiểm lại giỏ và tài nguyên tại điểm chốt"]
    H --> I
    I --> J{"Khách chấp nhận và giữ đủ theo chính sách?"}
    J -->|"Không"| K["Cho sửa hoặc dừng xử lý phần giữ và tiền đã phát sinh"]
    J -->|"Có"| L["Lưu dòng đơn cùng điều kiện đã chốt"]
    L --> M["Theo dõi giao hàng trả một phần và hoàn theo bản gốc"]
```

## 5. Ví dụ hoàn chỉnh: chi tiết hiển thị ưu đãi cũ nhưng giỏ phải chốt điều kiện đúng

Toàn bộ tên, số liệu, mốc giờ và chính sách dưới đây là giả định học tập. Không dùng tình huống này để kết luận cửa hàng thực tế được tự thay đổi giá đã cam kết.

### 5.1. Dữ kiện và mâu thuẫn quan sát được

Cửa hàng Mây bán trực tiếp, dùng đồng Việt Nam. Khách vãng lai chọn chào bán A cho bình xanh 500 ml và mua thêm một túi giữ nhiệt. Không có thuế hoặc khoản phụ thu nào ngoài các giá và phí đã nêu.

| Dòng dự kiến | Lựa chọn chính xác | Lượng | Giá trước giảm | Nguồn khả dụng tại lúc kiểm tra |
|---|---|---:|---:|---|
| L1 | B500-X, bình xanh 500 ml, 1 chiếc/đơn vị bán, chào bán A | 2 | 200.000/chiếc | Kho HN 1 chiếc, kho HCM 1 chiếc |
| L2 | TUI-X, túi giữ nhiệt, 1 chiếc/đơn vị bán, cùng cửa hàng | 1 | 400.000/chiếc | Kho HN 1 chiếc |

Biến thể bình đỏ 750 ml là mặt hàng khác, còn một chiếc. Nó không được dùng để bù lượng bình xanh 500 ml thiếu.

Tại 09:00, thẻ danh sách đã hiện B500-X giá sau giảm 180.000 đồng/chiếc nhưng huy hiệu lại ghi “Còn 3” do cộng cả bình đỏ 750 ml. Trang chi tiết giữ đúng B500-X nhưng còn hiển thị giá 150.000 đồng/chiếc từ chương trình cũ đã hết; phần khả dụng của nó ghi đúng hai chiếc B500-X. Cả hai nơi đều nói về cùng khách, tiền tệ và chào bán, nên giá 180.000/150.000 không thể giải thích bằng khác nhóm khách.

Bộ quy tắc hiện hành của ví dụ:

- Chương trình D5 giảm 10% tiền bình B500-X; chương trình D4 giảm 25% đã hết hiệu lực trước 09:00.
- Túi không có giảm trực tiếp.
- Mã C10 giảm thêm 10% tiền hàng sau giảm trực tiếp, chỉ khi số tiền đó từ 700.000 đồng trở lên. Mọi dòng trong giỏ này đủ điều kiện; không có trần và không có mã khác cộng dồn.
- Phí giao tổng 30.000 đồng, không nằm trong nền tính C10; khách biết tổng phí dù hàng có thể chia hai kiện.
- Chính sách chốt là toàn giỏ hoặc không: chỉ chấp nhận khi giữ đủ hai bình và một túi. Trước đó, giá hiển thị không phải một giữ chỗ hay một cam kết giữ giá riêng.
- Quyền trả trong nhánh hậu mãi được giả định đã thỏa mãn. Khi chấp nhận trả một bình, hoàn tiền hàng thực trả đã phân bổ cho bình đó; không tính lại ưu đãi của hàng giữ lại, không hoàn phí giao trong nhánh này và không phát hành lại mã.

### 5.2. Sản phẩm đầu ra: bảng xử lý mâu thuẫn

| Vấn đề | Kết quả xác minh | Quy tắc phải thể hiện |
|---|---|---|
| Chi tiết còn giá 150.000 | D4 không còn áp dụng, D5 cho kết quả 180.000 | Không thu theo hai giá khác nhau; hiển thị rõ giá hiện hành và bản tính trước xác nhận |
| Danh sách ghi còn 3 | Có 2 bình B500-X và 1 biến thể khác | Không nhận đơn 3 B500-X; sửa phạm vi huy hiệu và giữ theo đúng biến thể/kho |
| Giỏ từng được tính từ trang cũ | Nội dung cũ chưa được chấp nhận thành đơn | Gắn bản tính mới với đúng giỏ, cho khách thấy thay đổi; không coi tải lại là đồng ý |
| Mua một phần thay vì toàn giỏ | Chưa được cho phép trong chính sách ví dụ | Nếu không giữ đủ, không tự bỏ dòng rồi chốt phần còn lại |
| Hậu mãi khi trang đã đổi giá tiếp | Điều kiện đơn gốc đã được chốt | Hoàn theo dòng gốc, không lấy giá mới của trang chi tiết |

Nếu lấy nhầm giá 150.000, bản tính theo các quy tắc khác sẽ cho tiền hàng 700.000, C10 giảm 70.000, cộng giao thành 660.000 đồng. Đây là **kết quả sai phát sinh từ dữ kiện hết hiệu lực**, không phải số tiền được phép mặc nhiên thu. Chênh lệch 54.000 đồng với bản đúng phải được làm rõ trước khi khách chấp nhận; không giấu trong một nhãn “giá đã cập nhật”.

### 5.3. Bản tính được khách chấp nhận

| Thành phần | L1: 2 bình B500-X | L2: 1 túi TUI-X | Tổng |
|---|---:|---:|---:|
| Tiền hàng trước giảm | 400.000 | 400.000 | 800.000 |
| Giảm trực tiếp D5 | 40.000 | 0 | 40.000 |
| Nền tính C10 | 360.000 | 400.000 | 760.000 |
| C10 phân bổ theo tỷ lệ nền tính | 36.000 | 40.000 | 76.000 |
| Tiền hàng khách trả | 324.000 | 360.000 | 684.000 |
| Phí giao riêng của đơn | | | 30.000 |
| **Tổng phải trả** | | | **714.000** |

Ngưỡng C10 đạt vì 760.000 ≥ 700.000. Mỗi bình cùng điều kiện nhận 20.000 giảm trực tiếp và 18.000 giảm C10, nên thực trả **162.000 đồng/bình**. Không có chênh lệch làm tròn trong ca này.

### 5.4. Nhật ký đầu-cuối có thể dùng để nghiệm thu

| Mốc | Kết quả phải ghi nhận | Điều không được suy ra |
|---|---|---|
| Khách mở từ thẻ B500-X | Giữ nhận diện bình xanh 500 ml và chào bán A | Không tự đổi sang bình đỏ 750 ml để khớp tồn tổng |
| Phát hiện giá cũ và huy hiệu sai phạm vi | Xác minh D5 và lượng B500-X; đưa bản 714.000 đồng cho giỏ hai dòng | Chưa coi khách đồng ý số tiền mới |
| Khách xác nhận bản đúng | Ghi nhận đúng hai bình, một túi, các ưu đãi và phí | Chưa thông báo thu thành công hoặc đã giao |
| Yêu cầu R-MAY-01 được chấp nhận | Giữ 1 B500-X ở HN, 1 ở HCM, 1 túi ở HN; chốt một đơn O-MAY-01 | Không tạo hai dòng mua bình chỉ để nhân đôi giảm khi chia kho |
| R-MAY-01 được gửi lại cùng nội dung | Trả lại đơn/kết quả của yêu cầu gốc | Không giữ thêm, không tạo đơn thứ hai và không khởi tạo thu mới |
| Thu tiền có xác nhận | Ghi đã thu 714.000 theo giao dịch đúng đơn | Không coi hai kiện đều đã giao chỉ vì đã thu |
| Giao đủ hàng | Ghi bằng chứng theo phần lượng của từng dòng/kiện | Không xóa lịch sử chia kho hoặc gộp nhầm biến thể |
| Chấp nhận trả 1 trong 2 bình | Xác định đúng đơn vị/phần lượng L1, quyền hoàn 162.000 | Không hoàn giá hiện tại 200.000 hay giá lỗi 150.000 |
| Đang xử lý hoàn | Dành phần lượng và khoản 162.000 cho nghĩa vụ đang mở | Chưa báo khách đã nhận tiền; không cấp thêm quyền hoàn cùng phần lượng |
| Hoàn thành có xác nhận | Tổng hoàn thành công 162.000; tiền thu ròng 552.000 | Không coi một lần tin hoàn gửi lại là lần hoàn thứ hai |

Đối soát sau hoàn: **714.000 − 162.000 = 552.000 đồng**, bằng 162.000 cho bình giữ lại + 360.000 cho túi + 30.000 phí giao. Màn hình sản phẩm về sau có thể đổi giá hoặc hết hàng, nhưng các số của O-MAY-01 không đổi theo.

### 5.5. Vì sao chọn những quyết định này?

1. **Đối chiếu tới biến thể và chào bán** sửa được cả giá lẫn phạm vi tồn; việc chỉ làm giá hai trang giống nhau vẫn để lọt đơn mua nhầm biến thể.
2. **Tính lại toàn giỏ** kiểm được ngưỡng C10 và phần giảm của từng dòng, không giả định mỗi thay đổi chỉ ảnh hưởng dòng vừa xem.
3. **Tách xác minh, chấp nhận và thực hiện** giúp khách không bị thu giá mới chỉ vì hệ thống tìm được dữ kiện mới; việc giữ hàng và thu tiền vẫn có bằng chứng riêng.
4. **Giữ phân bổ trên dòng** giải thích được số hoàn 162.000 và không lẫn phí giao với tiền hàng.
5. **Theo dõi phần lượng và tiền đang xử lý** ngăn yêu cầu hậu mãi khác mã hoặc tin lặp làm hoàn vượt dù tổng hoàn đã thành công tạm thời vẫn còn bằng không.

### 5.6. Các nhánh ngoại lệ độc lập

- **Nhánh A: khách không đồng ý bản 714.000.** Cho khách sửa hoặc dừng trước chấp nhận. Không có căn cứ khởi tạo thu hay giữ tài nguyên mới ngoài chính sách đã công bố. Không biến sự im lặng thành xác nhận.
- **Nhánh B: chỉ còn một bình khi giữ.** Theo chính sách toàn giỏ, không báo chấp nhận hai bình. Giải phóng phần giữ tạm cần hoàn tác, giữ liên kết các tác vụ còn mở; không tự dùng bình đỏ. Nếu tiền đã phát sinh, xử lý theo kết quả thực tế của giao dịch tiền, không chỉ trả thông báo hết hàng.
- **Nhánh C: nguồn giá không phản hồi.** Hiển thị chưa xác minh được; không lấy 150.000 hoặc 180.000 chỉ vì muốn cho đi tiếp. Yêu cầu đang có phải được theo dõi tới kết quả, không tạo mua mới mỗi lần khách thử lại.
- **Nhánh D: đơn đã chốt với điều kiện khác do lỗi trước đó.** Không sửa O-MAY-01 bằng dữ liệu hiện tại và không tự thu thêm 54.000. Phân loại theo hồ sơ thật, chuyển người có quyền quyết định phương án, lưu kết quả thỏa thuận và xử lý phần hàng/tiền liên quan. Nhánh này không được cộng với luồng chốt đúng ở trên.

## 6. Tiêu chí nghiệm thu tại những điểm dễ sai

Các tiêu chí sau dựa trên chính sách giả định của ví dụ. Chúng kiểm kết quả nghiệp vụ, không bắt buộc một kiến trúc triển khai cụ thể.

### AC1 — Giữ lựa chọn khi mở trang chi tiết

**Given** khách chọn thẻ B500-X của A, **When** mở chi tiết, **Then** cấu hình và chào bán vẫn là B500-X/A; nếu lựa chọn không còn được cung cấp, trang nêu rõ và không âm thầm chọn B750 khác giá/quy cách. Lựa chọn thay thế chỉ trở thành lựa chọn mua khi có hành vi xác nhận phù hợp.

### AC2 — Không trộn giá và ưu đãi khác hiệu lực

**Given** D4 đã hết và D5 đang hiệu lực, **When** đối chiếu cùng B500-X trong cùng ngữ cảnh, **Then** bản tính dùng D5 một cách nhất quán. Giá 150.000 không được giữ ở tiền đơn trong khi phần giải thích ghi giảm 10% từ 200.000; khách thấy điều kiện và số tiền đúng trước chấp nhận.

### AC3 — Một nguồn cũ không ghi đè cấu hình mới

**Given** khách đã chuyển sang B750 và đã nhận dữ liệu phù hợp, **When** phản hồi B500-X tới muộn, **Then** không đổi ảnh, giá hoặc khả dụng đang gắn với B750. Nếu khách chọn lại B500-X thì vẫn cần đánh giá theo ngữ cảnh hiện tại, không coi bản tới muộn là đã xác minh cho lần mới.

### AC4 — Số tồn toàn nhóm không dùng để chốt biến thể

**Given** nhóm còn 3 nhưng B500-X chỉ có 2 khả dụng, **When** khách yêu cầu 3 B500-X, **Then** không chấp nhận 3 bằng cách cộng bình đỏ. Kết quả thiếu hàng chỉ rõ lựa chọn/lượng bị ảnh hưởng, không tự giảm lượng và coi khách đã đồng ý.

### AC5 — Chiếc cuối chỉ có một giữ hợp lệ

**Given** B500-X còn đúng 1 chiếc khả dụng và chưa có giữ cho hai khách K1/K2, **When** hai yêu cầu độc lập tranh chiếc đó, **Then** tổng giữ hợp lệ không vượt 1; yêu cầu không giữ được không được báo đã chấp nhận chiếc đó. Không giả định khách xuất hiện trước trong đề là khách thắng xử lý.

### AC6 — Gửi lại không biến việc đối chiếu thành mua thêm

**Given** R-MAY-01 đã được tiếp nhận, **When** gửi lại cùng mã và cùng nội dung, **Then** nối về kết quả gốc, không tạo thêm đơn/giữ/thu. Cùng mã nhưng đổi thành một bình hoặc đổi chào bán phải được phát hiện khác nội dung, không âm thầm sửa giao dịch gốc.

### AC7 — Thay đổi tổng tiền cần được khách nhận biết

**Given** khách nhìn thấy bản dự kiến 660.000 do dữ liệu sai nhưng chưa chấp nhận giao dịch, **When** bản đúng thành 714.000, **Then** khách được cung cấp số tiền và điều kiện mới trước xác nhận; không đánh dấu khách đã đồng ý chỉ vì trang tự tải lại. Khách dừng thì không phát sinh thu mới cho bản chưa được đồng ý.

### AC8 — Hoàn một phần không phụ thuộc trang hiện tại

**Given** O-MAY-01 đã thu 714.000 và chấp nhận trả một bình, **When** xử lý hậu mãi dù giá/nhãn trang đã đổi, **Then** quyền hoàn nhánh này là 162.000. Phần lượng đã dành cho hoàn đang xử lý không được cấp thêm lần nữa; chỉ sau xác nhận hoàn thành mới cộng 162.000 vào tổng hoàn thành công.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong giao dịch | Cách sửa cụ thể |
|---|---|---|
| Luôn tin trang chi tiết vì “gần đặt hàng hơn” | Có thể dùng chính dữ liệu cũ của trang chi tiết để thu tiền | Xác định nguồn, ngữ cảnh và hiệu lực cho từng dữ kiện; giữ trạng thái chưa rõ khi thiếu bằng chứng |
| So bằng tên sản phẩm | Trộn dung tích, quy cách, nhà bán hoặc biến thể | Nối bằng định danh phù hợp; mang cấu hình và chào bán qua luồng |
| Ép mọi giá trên danh sách thành một giá cố định | Mất ý nghĩa khoảng giá hoặc áp giá không dành cho khách đó | Định nghĩa tập tính và nhãn giá; sau chọn phải thể hiện giá của đúng lựa chọn |
| Gộp tồn nhiều biến thể để làm huy hiệu “còn X” cho biến thể đang chọn | Hứa bán hàng không tồn tại trong cấu hình khách mua | Tổng hợp có nhãn đúng phạm vi và giữ theo tài nguyên thực sự của dòng |
| Chỉ sửa tổng tiền mà không lưu phân bổ giảm | Không tính đúng quyền hoàn cho một đơn vị | Giữ giá và từng phần giảm trên dòng/đơn vị theo quy tắc làm tròn đã xác nhận |
| Dữ liệu mới tới thì luôn ghi đè toàn bộ trang | Phản hồi lựa chọn cũ làm ảnh–giá–tồn lệch cấu hình mới | Kiểm tra kết quả còn tương ứng với lựa chọn/ngữ cảnh hiện tại |
| Hết hàng thì bỏ dòng rồi chốt giỏ còn lại | Mất ngưỡng ưu đãi và thay đổi ý định mua mà khách không biết | Theo chính sách chốt; tính lại toàn giỏ và xin lựa chọn hoặc xác nhận phù hợp |
| Sửa danh mục hiện tại rồi coi khách cũ đã được xử lý | Đơn cũ vẫn sai tiền hoặc bị mất căn cứ đổi trả | Tách sửa hiển thị cho mua mới với đối soát quyền lợi của từng giao dịch đã phát sinh |
| Chỉ chống lặp theo mã tin hoàn | Hai yêu cầu khác mã vẫn có thể nhận hoàn cho cùng một bình | Kiểm soát đúng nghĩa vụ, phần lượng và tiền còn có thể hoàn, gồm phần đang xử lý |

## Bài thực hành

Bốn bài dưới là các tình huống độc lập. Mọi giá đã là số tiền dùng để tính trong bài; không bổ sung thuế, phí hoặc chính sách ngoài dữ kiện. Hãy trình bày kết quả ở cấp lựa chọn, dòng hàng, lượng và tiền, không chỉ viết “đồng bộ lại dữ liệu”.

### Bài 1 — Khác ngữ cảnh hay sai dữ liệu?

Một thẻ ghi “Từ 90.000 đồng/chiếc”. Nó đại diện cho hai biến thể S và L đang mở bán; S giá 90.000, L giá 120.000 cho khách vãng lai. Trang chi tiết giữ L do khách vừa chọn L, ghi 120.000 và đúng quy cách một chiếc.

Ở một lần xem khác, thẻ ghi cụ thể “L, 120.000 đồng/chiếc, nhà bán A”; chi tiết vẫn L/A nhưng ghi 100.000 vì còn áp chương trình đã hết. Nguồn quy tắc đã xác minh cho cùng thời điểm và khách là 120.000. Khách chưa chấp nhận đặt.

Yêu cầu: phân loại hai lần xem; nêu thông tin phải kiểm trước khi kết luận; viết kết quả xử lý cho lần thứ hai và điều không được tự suy về việc giữ hàng hoặc thu tiền.

### Bài 2 — Sửa giá trước chốt rồi trả một phần

Giỏ gồm 2 cốc C giá gốc 200.000 đồng/chiếc và 1 khay K giá 300.000 đồng. Chương trình hiện hành giảm 10% riêng tiền cốc. Mã G giảm tiếp 10% trên toàn bộ tiền hàng sau giảm riêng nếu số tiền đó từ 600.000 đồng trở lên, không có trần. Mọi dòng đều đủ điều kiện G. Phí giao 20.000 đồng không được giảm.

Trang chi tiết cũ hiện cốc 160.000/chiếc; nguồn hiện hành đã xác minh giá cốc sau giảm riêng là 180.000. Khách xem bản tính đúng rồi mới chấp nhận; giữ đủ hàng, thu tiền và giao thành công. Sau đó được chấp nhận trả 1 cốc. Không tính lại ưu đãi của hàng giữ lại, không hoàn phí giao và không cấp lại mã trong ca này.

Yêu cầu: tính tổng phải trả đúng, phần G của mỗi dòng, số hoàn một cốc và tiền thu ròng sau hoàn; giải thích vì sao không hoàn theo 160.000 hoặc chia đôi tổng thu. Nêu trạng thái nên thể hiện khi mới gửi yêu cầu hoàn mà chưa có kết quả cuối.

### Bài 3 — Chiếc cuối và bản tính không còn phù hợp

Một chào bán áo xanh M còn đúng 1 chiếc khả dụng, giá 300.000 đồng, không có giữ trước. Áo đỏ L là biến thể khác, còn 5 chiếc. Danh sách sai phạm vi ghi “Áo xanh M còn 6”; chi tiết ghi áo xanh M còn 1. Không có giảm giá hay phí giao. Hai khách A và B đều gửi yêu cầu mua 1 áo xanh M với mã riêng R-A và R-B. Chính sách chỉ chấp nhận sau khi giữ được hàng; chỉ khởi tạo thu khi đã chấp nhận.

A chưa nhận phản hồi nên gửi lại R-A cùng nội dung. Sau đó A dùng lại R-A nhưng đổi sang áo đỏ L. Một phản hồi xem áo xanh M cũ cũng tới sau khi A đã chủ động chọn áo đỏ L trên trang.

Yêu cầu: viết hai nhánh kết quả hợp lệ theo bên thắng giữ chiếc cuối; nêu ba bất biến cần bảo vệ; mô tả xử lý hai lần gửi lại của A và phản hồi xem cũ; nêu vì sao chưa thể kết luận đã thu 300.000 chỉ từ việc có mã đơn.

### Bài 4 — Giá hiện tại và hai hồ sơ trả cùng một phần lượng

Một đơn đã được khách chấp nhận, thu đủ và giao đủ gồm 2 bình xanh 500 ml giá gốc 250.000 đồng/chiếc và 1 khay giá 300.000 đồng. Bình được giảm riêng 10%; khay không giảm riêng. Mã P giảm tiếp 10% toàn bộ tiền hàng sau giảm riêng khi đạt 700.000 đồng, không có trần; mọi dòng đều đủ điều kiện. Phí giao 25.000 đồng không được giảm. Không có khoản thu khác hoặc chênh lệch làm tròn.

Một tháng sau, danh sách ghi rõ “Từ 210.000 đồng” cho cả nhóm, trong đó bình nhỏ 350 ml giá 210.000; trang chi tiết đang chọn đúng bình xanh 500 ml, nhà bán cũ, giá hiện tại 290.000 và không có P. Lịch sử đơn vẫn ghi điều kiện đã chốt ở lần mua. Khách được chấp nhận trả đúng 1 bình xanh 500 ml; không tính lại ưu đãi hàng giữ lại, không hoàn phí giao, không cấp lại mã.

Hồ sơ trả T1 đã dành phần lượng một bình đó và đang chờ kết quả hoàn tiền. T2 có mã khác nhưng mô tả chính chiếc đã trả trong T1, không phải chiếc thứ hai. Chưa có xác nhận hoàn thành công cho T1.

Yêu cầu: phân loại việc giá trên danh sách, chi tiết và đơn cũ khác nhau; tính tổng đã thu, tiền của mỗi dòng sau phân bổ P và quyền hoàn một bình; nêu xử lý T2, số hoàn thành công tại lúc đang chờ và tiền thu ròng sau khi T1 được xác nhận hoàn đủ. Giải thích vì sao mã hồ sơ khác không tạo thêm quyền hoàn.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** Lần đầu có thể hợp lệ: “Từ” nói tập hai biến thể, khách đã chọn L và đang xem đúng giá của L. Cần kiểm phạm vi tập giá, tiền tệ, loại khách, thời điểm, đơn vị và chào bán trước khi nói có lỗi. Lần thứ hai là mâu thuẫn cùng phạm vi do hiệu lực ưu đãi sai; phải đưa giá 120.000 cùng điều kiện đúng cho khách trước khi chấp nhận. Chưa có dữ kiện giữ hàng hoặc thu, nên không được báo đã dành hàng, đã thu hay tự tạo một đơn mới để sửa giá.

**Bài 2.** Tiền cốc trước giảm là 400.000; giảm riêng 40.000, còn 360.000. Cộng khay 300.000 tạo nền G **660.000**, đạt ngưỡng 600.000. G giảm **66.000**, phân bổ 36.000 cho cốc và 30.000 cho khay. Tiền hàng thực trả: cốc 324.000, khay 270.000; tổng cộng phí giao là **614.000 đồng**. Mỗi cốc thực trả **162.000**, nên quyền hoàn một cốc là **162.000**. Sau khi hoàn thành, thu ròng **452.000** = 162.000 cốc giữ lại + 270.000 khay + 20.000 giao. Giá 160.000 là dữ liệu cũ chưa được chấp nhận; chia đôi 614.000 còn gộp cả khay và phí giao vào một cốc. Khi hoàn chưa có kết quả cuối, theo dõi đang xử lý 162.000 và phần lượng liên quan; không cộng vào hoàn thành công hay báo khách đã nhận tiền.

**Bài 3.** Nếu R-A thắng thì A được giữ chiếc xanh M, R-B bị từ chối vì không đáp ứng; nếu R-B thắng thì ngược lại. Không có nhánh cả hai giữ thành công cùng chiếc đó. Ba bất biến: (1) tổng giữ hợp lệ áo xanh M không vượt 1; (2) yêu cầu chấp nhận phải tham chiếu đúng biến thể, không dùng 5 áo đỏ để bù; (3) một yêu cầu gốc không tạo thêm đơn, giữ hoặc lần khởi tạo thu chỉ vì gửi lại. R-A cùng nội dung nối về kết quả/tiến độ cũ, cả khi thành công hoặc đã bị từ chối. R-A đổi sang đỏ L là khác nội dung: phát hiện xung đột, không sửa yêu cầu gốc âm thầm; khách cần một ý định mới đúng quy tắc nếu muốn mua khác. Phản hồi xem xanh M không được ghi đè dữ liệu đỏ L đang được chọn. Có mã đơn hoặc đã chấp nhận chỉ nói trạng thái nghiệp vụ đó; thu tiền phải có bằng chứng riêng, nên đề chưa đủ căn cứ kết luận đã thu 300.000.

**Bài 4.** Giá “Từ 210.000” có phạm vi cả nhóm, còn 290.000 thuộc đúng bình 500 ml đang chọn; không có mâu thuẫn chỉ từ hai con số này nếu tập giá và nhãn được trình bày đúng. Giá của đơn cũ thuộc lần mua đã chốt, nên không bị thay bởi bảng giá hay ưu đãi của tháng sau. Tiền bình sau giảm riêng là 2 × 250.000 × 90% = **450.000**; cộng khay tạo nền P **750.000**, đạt ngưỡng 700.000. P giảm **75.000**, phân bổ 45.000 cho bình và 30.000 cho khay. Tiền hàng thực trả của hai dòng là **405.000** và **270.000**; tổng đã thu gồm phí giao là **700.000 đồng**. Mỗi bình thực trả **202.500**, cũng là quyền hoàn một bình trong ca này; không dùng giá hiện tại 290.000 hay giá của bình nhỏ 210.000.

T2 phải được nhận diện là cùng nghĩa vụ/phần lượng đang mở và nối về hồ sơ T1 hoặc được từ chối là trùng, không dành thêm một bình hay thêm 202.500. Hai bình từng được mua không chứng minh có hai bình đã được chấp nhận trả. Trong khi chờ, tổng hoàn thành công vẫn là **0**, khoản đang xử lý là **202.500** và tiền đã thu trừ hoàn thành công vẫn là **700.000**; con số này không xóa nghĩa vụ hoàn đang mở. Sau xác nhận T1 hoàn đủ, tổng hoàn thành công là **202.500**, thu ròng **497.500** = 202.500 cho bình giữ lại + 270.000 cho khay + 25.000 phí giao. Mã yêu cầu chỉ giúp nhận diện luồng xử lý; quyền hoàn gắn với phần lượng và tiền của giao dịch gốc, nên đổi mã không nhân đôi quyền đó.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao “trang chi tiết nằm gần nút mua hơn” không đủ để chọn nó làm nguồn giá chuẩn? Cần xác minh thêm những gì khi hai nơi cùng nói về một biến thể?
2. Danh sách ghi “còn 8” cho cả nhóm gồm 2 áo xanh M và 6 áo đỏ L. Muốn nhận mua 3 áo xanh M cần kết quả gì, và việc sửa nhãn tồn giải quyết được phần nào?
3. Vì sao tải lại trang để hiển thị tổng tiền cao hơn chưa chứng minh khách đã chấp nhận? Phân biệt xử lý trước và sau khi đơn đã chốt.
4. Một dòng bị bỏ khỏi giỏ có thể làm thay đổi quyền hưởng ưu đãi của các dòng khác thế nào? Vì sao chỉ trừ tiền dòng bị bỏ là chưa đủ?
5. Khách đổi biến thể trong lúc một yêu cầu xem cũ chưa trả về. Cần bảo vệ điều gì khi phản hồi cũ tới, và vì sao thời điểm nhận muộn hơn không làm nó trở thành dữ liệu đúng cho lựa chọn mới?
6. Vì sao phải theo dõi cả phần lượng và tiền hoàn đang xử lý, dù tổng hoàn thành công vẫn bằng không? Một thông báo hoàn gửi lại có được tạo nghĩa vụ hoàn mới không?

<details>
<summary>Đáp án và lý do cho sáu câu hỏi tự kiểm tra</summary>

1. Vị trí màn hình không chứng minh dữ liệu còn hiệu lực; chi tiết cũng có thể dùng bộ nhớ đệm hoặc ưu đãi đã hết. Cần đối chiếu biến thể, chào bán, quy cách, lượng, nhóm khách, tiền tệ, nơi nhận và mốc hiệu lực; sau đó dùng nguồn được phê duyệt cho dữ kiện giá/ưu đãi đó. Chưa xác minh được thì giữ kết quả chưa rõ, không tự chọn số thấp hay cao hơn.
2. Không được nhận 3 áo xanh M chỉ từ tổng 8: phải kiểm tra và giữ được đúng 3 đơn vị xanh M theo chính sách chốt. Với dữ kiện chỉ có 2 khả dụng, không thể báo đáp ứng 3 nếu không có nguồn bổ sung được phép cam kết. Sửa nhãn thành tồn toàn nhóm giải quyết việc gây hiểu nhầm ở hiển thị, không sinh thêm tồn xanh M hay thay thế việc giữ hàng.
3. Tải lại là cập nhật thông tin, không phải hành vi đồng ý nghĩa vụ tiền mới. Trước chốt, đưa bản tính đúng và điều kiện thay đổi cho khách lựa chọn hoặc xác nhận; không thu theo bản chưa được chấp nhận. Sau chốt, bảo vệ hồ sơ cam kết và xử lý thay đổi theo chính sách/thỏa thuận có thẩm quyền, không tự ghi đè giá đơn hoặc thu bù.
4. Bỏ dòng có thể làm nền tính rơi dưới ngưỡng, thay đổi tập dòng đủ điều kiện, mức giảm, trần hoặc phân bổ giảm của toàn giỏ. Vì vậy phải đánh giá lại đầy đủ quy tắc cho giỏ mới và cho khách biết kết quả trước khi chấp nhận; không coi thao tác tự bỏ dòng là đồng ý mua phần còn lại với điều kiện khác.
5. Giữ ảnh, giá, quy cách và khả dụng tương ứng với biến thể/ngữ cảnh khách đang chọn. Phản hồi cũ chỉ thuộc lần xem cũ; thứ tự đến không thay đổi đối tượng mà nó mô tả. Không dùng nó ghi đè lựa chọn mới, và nếu khách chọn lại biến thể cũ vẫn phải đánh giá sự phù hợp, hiệu lực cho lần chọn hiện tại.
6. Nghĩa vụ đã được dành cho phần lượng đó vẫn có thể dẫn tới hoàn thành sau này; bỏ qua nó sẽ cho hai hồ sơ cùng tiêu một quyền hoàn và hoàn vượt. Phải quản lý phần lượng, số tiền đã hoàn và đang xử lý của đúng dòng/đơn. Tin gửi lại nối về kết quả cũ; không tạo thêm nghĩa vụ hay khoản hoàn chỉ vì nhận lại thông báo hoặc đổi mã yêu cầu.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu được đúng biến thể, chào bán, quy cách và lượng từ thẻ sản phẩm sang trang chi tiết rồi tới dòng giỏ.
- [ ] Nêu rõ phạm vi “giá từ”, giá một đơn vị và huy hiệu khả dụng; không trộn tồn của biến thể khác vào cam kết dòng mua.
- [ ] Phân biệt được khác biệt hợp lệ theo ngữ cảnh với dữ liệu sai hoặc hết hiệu lực bằng dữ kiện kiểm chứng được.
- [ ] Xác định nguồn và hiệu lực riêng cho giá, ưu đãi, khả dụng và điều kiện hậu mãi; có kết quả chưa xác minh được khi nguồn cần thiết chưa rõ.
- [ ] Không để phản hồi cũ đổi ảnh, giá hoặc lượng của lựa chọn mới; kiểm thử cả trường hợp khách chuyển lại lựa chọn cũ.
- [ ] Tính lại quyền dùng ưu đãi, ngưỡng, phần giảm, phí và tổng tiền của toàn giỏ khi một dòng thay đổi hoặc bị loại.
- [ ] Truy được phần giảm phân bổ và tiền thực trả trên dòng/đơn vị để tính hoàn một phần, không chia đều tổng thu tùy ý.
- [ ] Đưa điều kiện thay đổi và bản tính mới cho khách trước chấp nhận; không lấy việc tải lại trang làm bằng chứng đồng ý.
- [ ] Kiểm thử hai khách tranh chiếc cuối: tổng giữ hợp lệ không vượt khả dụng và bên không giữ được không nhận cam kết thành công.
- [ ] Kiểm thử gửi lại cùng mã/cùng nội dung và cùng mã/khác nội dung, bảo đảm không nhân đôi đơn, giữ hàng hoặc lần khởi tạo thu.
- [ ] Giữ nguyên căn cứ đơn đã chốt khi danh mục đổi; tách sửa hiển thị mua mới với xử lý quyền lợi giao dịch cũ.
- [ ] Đối soát được lượng trả, tiền hoàn đang xử lý và đã thành công; chặn hồ sơ khác mã dùng lại cùng phần lượng, chỉ báo hoàn xong khi có xác nhận.

## Ghi nhớ khi bàn giao yêu cầu

Không nhất quán giữa danh sách và chi tiết là vấn đề của ý nghĩa và cam kết, không chỉ vấn đề hai màn hình khác chữ. Trước hết phải chứng minh đang đối chiếu đúng mặt hàng, cách bán, bên bán và điều kiện. Sau đó mới quyết định dữ liệu nào sai, dữ liệu nào chỉ thiếu nhãn phạm vi, điều gì cần tính lại và mốc nào cần khách xác nhận.

Kết quả bàn giao tốt nối được bốn việc: thông tin khách được cung cấp, bản tính khách đã chấp nhận, tài nguyên thực sự được giữ và quyền lợi của từng dòng khi giao/hủy/trả. Sửa hiển thị cho lượt mua mới không được làm mất lịch sử của lượt mua cũ. Khi thông tin hoặc tiền chưa rõ, phải giữ vụ việc có đường tiếp tục theo giao dịch gốc thay vì tạo giao dịch mới hoặc tuyên bố thành công cho dễ đóng luồng.

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây cung cấp ví dụ mô hình dữ liệu của một nền tảng, không thay thế chính sách kinh doanh phải được xác nhận cho hệ thống đang phân tích. Các tỷ lệ giảm, ngưỡng, cách phân bổ và quyền trả trong bài là giả định học tập, không phải quy định mặc định của nền tảng.

- [Shopify Storefront API — ProductVariant](https://shopify.dev/docs/api/storefront/latest/objects/ProductVariant): đối chiếu định danh biến thể, tùy chọn, giá và khả năng bán ở đúng phạm vi mặt hàng được chọn.
- [Shopify Storefront API — Cart](https://shopify.dev/docs/api/storefront/latest/objects/Cart): tham khảo mối liên hệ giữa các dòng giỏ, thông tin người mua, ưu đãi và chi phí ước tính có thể thay đổi tại bước thanh toán; giúp tách bản xem giỏ khỏi kết quả giao dịch cuối.
- [Shopify GraphQL Admin API — RefundLineItem](https://shopify.dev/docs/api/admin-graphql/latest/objects/RefundLineItem): tham khảo việc gắn dòng hoàn với dòng đơn gốc, số lượng, giá trị và thông tin nhập lại kho; không dùng riêng sự tồn tại của bản ghi dòng hoàn để khẳng định tiền đã về khách.
