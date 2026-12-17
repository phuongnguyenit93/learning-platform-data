# Mô tả người dùng, bối cảnh, kết quả mong muốn và giới hạn phạm vi

> **Trọng tâm bài học:** Mô tả một yêu cầu bằng người dùng cụ thể, bối cảnh phát sinh, kết quả mong muốn và ranh giới trách nhiệm của phiên bản. **Nguyên tắc cốt lõi:** Giữ kết quả và điều kiện bảo vệ làm điểm neo khi chia backlog; phân biệt bằng chứng, giả định và quyết định để không biến một ý tưởng giải pháp thành cam kết thiếu căn cứ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả một nhóm người dùng bằng công việc, trách nhiệm và nhu cầu liên quan đến quyết định sản phẩm.
- Nêu bối cảnh đủ cụ thể để hiểu vì sao một vấn đề xảy ra và khi nào cần giải quyết.
- Viết kết quả mong muốn theo sự thay đổi có thể quan sát, thay vì chỉ liệt kê tính năng.
- Đặt ranh giới trong phạm vi, ngoài phạm vi và chưa quyết định cho một lát cắt sản phẩm.
- Phân biệt bằng chứng, giả định và quyết định đã thống nhất trong một mô tả yêu cầu.
- Chuyển mô tả tổng thể thành các mục backlog có liên kết với mục tiêu chung.

## 1. Bốn thành phần làm rõ một yêu cầu

Một yêu cầu như “làm trang theo dõi đơn hàng” có thể tạo ra nhiều cách hiểu khác nhau. Nhóm thiết kế nghĩ đến trang cho người mua, kỹ sư nghĩ đến bảng quản trị, còn bộ phận vận hành cần trả lời khách qua điện thoại. Cả ba có thể hoàn thành phần việc của mình nhưng vẫn không giải quyết cùng một vấn đề.

Trong quản lý sản phẩm, trước khi chia việc thành các mục backlog, cần làm rõ bốn thành phần:

> **Ai** đang cố làm việc gì, **trong hoàn cảnh nào**, cần đạt **kết quả gì**, và phiên bản đang bàn **sẽ xử lý đến đâu**?

Bốn thành phần này giúp nối vấn đề của người dùng với quyết định ưu tiên, thiết kế giải pháp, kiểm thử và đánh giá sau ra mắt. Chúng không thay thế nghiên cứu hay đặc tả chi tiết. Chúng tạo nền tảng để những công việc đó đi cùng một hướng.

| Thành phần | Câu hỏi chính | Thông tin cần có | Dấu hiệu còn mơ hồ |
|---|---|---|---|
| Người dùng | Ai trực tiếp cần sự thay đổi này? | Vai trò, công việc, quyền hạn, năng lực liên quan | “Mọi khách hàng”, “người dùng hệ thống” |
| Bối cảnh | Nhu cầu xuất hiện trong hoàn cảnh nào? | Tác nhân khởi phát, tình trạng hiện tại, điều kiện thực tế, bước trước và sau | Chỉ nêu tên màn hình |
| Kết quả mong muốn | Sau khi được hỗ trợ, họ làm được điều gì tốt hơn? | Trạng thái đích, tín hiệu thành công, điều kiện cần bảo vệ | “Có dashboard”, “dùng AI”, “trải nghiệm tốt hơn” |
| Giới hạn phạm vi | Phiên bản này nhận và không nhận trách nhiệm gì? | Điểm bắt đầu, điểm kết thúc, đối tượng, luồng và ngoại lệ | “Làm đầy đủ”, “hỗ trợ mọi trường hợp” |

Một mô tả có thể ngắn nhưng vẫn đủ bốn thành phần:

> Với nhân viên chăm sóc khách hàng của cửa hàng trực tuyến, khi khách gọi hỏi về một đơn đang giao, họ cần tìm được tình trạng gần nhất cùng thời điểm cập nhật để trả lời mà không phải mở nhiều hệ thống. Phiên bản thử nghiệm hỗ trợ tra cứu đơn của cửa hàng đã được cấp quyền; chưa hỗ trợ đổi địa chỉ, hoàn tiền hay tự động liên hệ đơn vị vận chuyển.

Đoạn này chưa quyết định phải có bao nhiêu màn hình hoặc dùng công nghệ nào. Tuy vậy, nó đã giúp nhóm loại bỏ nhiều cách hiểu sai.

## 2. Mô tả đúng người dùng cần phục vụ

### 2.1. Bắt đầu từ công việc, không bắt đầu từ nhân khẩu học

Tuổi, giới tính hay nơi sống chỉ có giá trị khi ảnh hưởng đến nhu cầu hoặc cách sử dụng. Với phần mềm nghiệp vụ, các thông tin thường hữu ích hơn là:

- Họ chịu trách nhiệm cho công việc nào?
- Họ làm công việc đó thường xuyên đến đâu?
- Họ có quyền xem, sửa, phê duyệt hoặc chia sẻ thông tin nào?
- Họ quen thuật ngữ và công cụ đến mức nào?
- Khi không hoàn thành công việc, ai chịu hậu quả?
- Họ đang dùng cách thay thế nào?

**Mô tả yếu:**

> Người dùng là nữ, 25–35 tuổi, sống ở thành phố, thích sự tiện lợi.

**Mô tả có ích cho quyết định:**

> Nhân viên chăm sóc khách hàng tại cửa hàng trực tuyến, nhận cuộc gọi trong ca làm việc. Họ được xem đơn của cửa hàng mình nhưng không có quyền hoàn tiền. Khi khách đang chờ, họ phải chuyển giữa trang bán hàng và trang vận chuyển để tổng hợp câu trả lời.

Mô tả thứ hai giúp nhóm quyết định nội dung cần hiển thị, phân quyền và việc gì không nên đưa vào luồng này. Nó vẫn cần được kiểm chứng bằng quan sát hoặc trao đổi với người làm công việc thực tế.

### 2.2. Tách người dùng, người mua và người chịu ảnh hưởng

Một sản phẩm có thể liên quan đến nhiều vai trò khác nhau:

| Vai trò | Quan tâm chính trong ví dụ tra cứu đơn | Ảnh hưởng đến yêu cầu |
|---|---|---|
| Người dùng trực tiếp: nhân viên chăm sóc khách hàng | Tìm đúng đơn và trả lời khách | Luồng tra cứu, khả năng hiểu trạng thái |
| Người quản lý vận hành | Chất lượng phục vụ và khối lượng xử lý | Kết quả cần theo dõi, điều kiện triển khai |
| Người quản trị tài khoản | Cấp và thu hồi quyền truy cập | Giới hạn dữ liệu theo cửa hàng |
| Người mua hàng gọi đến | Nhận thông tin chính xác, không phải hỏi lại | Chất lượng đầu ra của công việc |
| Bên cung cấp dữ liệu vận chuyển | Dữ liệu và cách diễn giải trạng thái | Phụ thuộc và giới hạn độ mới của thông tin |

Yêu cầu do quản lý đề xuất chưa chắc đã diễn đạt đúng khó khăn của người dùng trực tiếp. Ngược lại, mong muốn của một nhân viên không tự động đại diện cho toàn bộ tổ chức. Người làm sản phẩm cần ghi rõ góc nhìn nào là trọng tâm và góc nhìn nào tạo ra điều kiện ràng buộc.

### 2.3. Chọn nhóm trọng tâm theo khác biệt có ý nghĩa

Không cần tạo một nhóm riêng cho mọi đặc điểm. Hãy tách khi khác biệt đó có thể dẫn đến quyết định sản phẩm khác.

Ví dụ, nhân viên mới và nhân viên nhiều kinh nghiệm có thể cần mức giải thích trạng thái khác nhau. Người có quyền xem toàn hệ thống và người chỉ được xem một cửa hàng cần ranh giới dữ liệu khác nhau. Đây là khác biệt có tác động trực tiếp.

Nếu một yêu cầu đồng thời phục vụ nhiều nhóm, hãy chỉ rõ:

1. **Nhóm trọng tâm:** nhóm dùng để đánh giá phiên bản hiện tại có giải quyết tốt vấn đề hay không.
2. **Nhóm liên quan:** nhóm có nhu cầu cần xem xét nhưng không phải trọng tâm của lát cắt này.
3. **Nhóm chưa hỗ trợ:** nhóm nằm ngoài phiên bản đang bàn, kèm lý do và hướng xử lý nếu họ gặp tính năng.

Không dùng “người dùng phổ thông” hoặc “người dùng nâng cao” như nhãn thay thế cho mô tả cụ thể. Hai người cùng chức danh vẫn có thể làm việc trong những bối cảnh rất khác nhau.

## 3. Mô tả bối cảnh để hiểu đúng vấn đề

### 3.1. Bối cảnh là hoàn cảnh làm phát sinh nhu cầu

Tên thiết bị hay tên màn hình mới chỉ là một phần nhỏ. Một bối cảnh hữu ích thường trả lời được các câu hỏi sau:

| Khía cạnh | Câu hỏi gợi mở |
|---|---|
| Tác nhân khởi phát | Điều gì vừa xảy ra khiến người dùng cần hành động? |
| Điểm bắt đầu | Họ đang có dữ liệu, quyền truy cập và thông tin gì? |
| Công việc hiện tại | Họ đang làm việc đó theo cách nào? |
| Điều kiện sử dụng | Có áp lực thời gian, gián đoạn, mạng yếu hoặc hạn chế thiết bị không? |
| Trở ngại | Bước nào gây chậm, sai, lặp lại hoặc mất kiểm soát? |
| Hệ quả | Trở ngại ảnh hưởng đến ai và như thế nào? |
| Điểm kết thúc | Khi nào công việc được xem là xong và ai tiếp nhận tiếp theo? |

Ví dụ:

> Khi đang nói chuyện điện thoại với người mua về một đơn chưa đến, nhân viên có mã đơn do khách cung cấp và tài khoản đã đăng nhập. Họ dùng máy tính tại quầy, thường vừa nghe vừa nhập thông tin. Trạng thái bán hàng và trạng thái giao hàng ở hai nơi, có thể được cập nhật vào các thời điểm khác nhau. Sau khi tra cứu, nhân viên cần trả lời được điều đã biết và chỉ rõ điều còn phải xác minh.

Bối cảnh này gợi ra yêu cầu về độ rõ của thông tin và thời điểm cập nhật. Nó không cho phép suy luận rằng hệ thống nhất thiết phải có dữ liệu thời gian thực.

### 3.2. Mô tả cả luồng thuận lợi và tình huống gây hiểu nhầm

Nếu chỉ viết trường hợp dữ liệu đầy đủ, nhóm dễ bỏ qua phần khó nhất của công việc. Với tra cứu đơn, nên xem xét ít nhất:

- Mã đơn không tồn tại hoặc bị nhập thiếu.
- Đơn tồn tại nhưng người đang đăng nhập không có quyền truy cập.
- Chưa nhận được dữ liệu vận chuyển.
- Dữ liệu đã cũ hoặc nguồn dữ liệu tạm thời không truy cập được.
- Hai nguồn đang cho những thông tin khác nhau.

Chưa cần giải quyết chi tiết tất cả ngoại lệ trong đoạn mô tả ban đầu. Cần nhận diện chúng để biết đâu là phần bắt buộc, đâu là giới hạn và đâu là câu hỏi mở. Với người gọi đang chờ, câu trả lời “chưa có dữ liệu mới” có thể an toàn và hữu ích hơn một trạng thái cũ bị trình bày như thông tin hiện tại.

### 3.3. Không biến một quan sát thành kết luận cho mọi người

Phân biệt ba dạng phát biểu:

- **Quan sát:** “Trong buổi quan sát thử, nhân viên mở ba trang để trả lời một câu hỏi.”
- **Diễn giải:** “Việc chuyển trang có thể làm tăng thời gian tổng hợp thông tin.”
- **Giả thuyết giải pháp:** “Gom thông tin về một nơi có thể giúp họ trả lời nhanh hơn.”

Quan sát không tự chứng minh giả thuyết giải pháp. Có thể thời gian chờ đến từ việc thiếu dữ liệu, không phải số lần chuyển trang. Ghi rõ từng dạng giúp nhóm chọn cách kiểm chứng phù hợp, thay vì xây ngay một bảng tổng hợp lớn.

## 4. Viết kết quả mong muốn theo sự thay đổi của người dùng

### 4.1. Phân biệt đầu ra sản phẩm và kết quả sử dụng

**Đầu ra sản phẩm** là thứ nhóm tạo ra: màn hình, bộ lọc, báo cáo, thông báo. **Kết quả sử dụng** là sự thay đổi khi người dùng hoàn thành công việc với sản phẩm.

| Câu mô tả đầu ra | Câu mô tả kết quả rõ hơn |
|---|---|
| Có ô tìm kiếm đơn hàng | Nhân viên tìm đúng đơn được phép xem từ mã khách cung cấp |
| Có bảng tổng hợp trạng thái | Nhân viên phân biệt được tình trạng gần nhất và thông tin chưa được cập nhật |
| Có nút xuất báo cáo | Quản lý chuẩn bị được dữ liệu cần đối chiếu mà không chép lại từng dòng |
| Có cảnh báo màu đỏ | Nhân viên nhận ra trường hợp cần xác minh trước khi trả lời khách |

Đầu ra vẫn cần được đặc tả khi triển khai. Nhưng nếu chỉ nêu đầu ra, nhóm khó biết cách nào mang lại giá trị và cách nào chỉ tạo thêm thao tác.

### 4.2. Viết trạng thái đích trước, chọn chỉ số sau

Có thể bắt đầu bằng cấu trúc:

> Sau khi dùng luồng này, **[nhóm người dùng]** có thể **[hoàn thành công việc]** với **[thay đổi mong muốn]**, đồng thời không làm xấu đi **[điều kiện cần bảo vệ]**.

Ví dụ:

> Sau khi tra cứu, nhân viên có thể trả lời khách về tình trạng đã biết của đúng đơn nhanh hơn, đồng thời biết khi nào phải nói rằng thông tin còn thiếu hoặc đã cũ. Tốc độ xử lý không được đánh đổi bằng trả lời sai đơn hay để lộ dữ liệu ngoài quyền truy cập.

Sau đó mới chọn cách quan sát sự thay đổi. Không phải kết quả nào cũng cần một con số ngay từ đầu. Khi chưa có dữ liệu nền, hãy ghi “cần đo trước thử nghiệm” thay vì tự tạo ra mức cải thiện để làm yêu cầu có vẻ đầy đủ.

### 4.3. Làm rõ định nghĩa đo lường

Một mục tiêu như “giảm thời gian xử lý” chưa đủ để so sánh trước và sau. Cần làm rõ:

- Đơn vị đo là một lần tra cứu, một cuộc gọi hay một đơn hàng?
- Thời gian bắt đầu và kết thúc được xác định tại sự kiện nào?
- Chỉ xét trường hợp có dữ liệu hay cả trường hợp thiếu dữ liệu?
- Đo trên nhóm người dùng, kênh và khoảng thời gian nào?
- Dùng trung vị, tỷ lệ đạt ngưỡng hay một cách tổng hợp khác?
- Cần theo dõi điều kiện bảo vệ nào để tránh tối ưu sai?

**Ví dụ mục tiêu thử nghiệm, hoàn toàn giả định:**

| Nội dung | Định nghĩa trong ví dụ |
|---|---|
| Công việc | Tra cứu tình trạng một đơn theo mã trong cuộc gọi |
| Thước đo chính | Trung vị thời gian từ lúc bắt đầu nhập mã đến lúc nhân viên xác định được thông tin đủ để trả lời hoặc xác định cần chuyển xác minh |
| Dữ liệu nền minh họa | Trung vị 6 phút trong 20 lượt quan sát thử trước khi có luồng mới |
| Mức đích đề xuất | Không quá 3 phút trong thử nghiệm tiếp theo, chưa phải cam kết đã được kiểm chứng |
| Điều kiện bảo vệ | Kiểm tra tính đúng đơn, đúng cách diễn giải và việc tuân thủ quyền truy cập; không xem nhanh hơn là thành công nếu các điều kiện này bị vi phạm |
| Giới hạn suy luận | Mẫu quan sát nhỏ, chưa đại diện cho toàn bộ nhân viên hoặc mọi loại cuộc gọi |

Mục tiêu từ 6 phút xuống không quá 3 phút là giảm ít nhất 50% theo thước đo đã chọn. Nó không có nghĩa là mọi cuộc gọi đều giảm một nửa, cũng không chứng minh doanh thu tăng. Nhóm còn phải bảo đảm cách chọn ca quan sát trước và sau đủ tương đồng; nếu chỉ chọn ca dễ cho lần sau, kết quả so sánh sẽ gây hiểu nhầm.

### 4.4. Liên kết với mục tiêu kinh doanh mà không nhảy cóc nhân quả

Một chuỗi lập luận có thể là:

```text
Nhân viên tìm và hiểu đúng thông tin nhanh hơn
    → có khả năng rút ngắn phần tra cứu trong cuộc gọi
    → có khả năng giảm công việc lặp lại hoặc thời gian chờ
    → có thể cải thiện hiệu quả phục vụ
```

Mỗi mũi tên vẫn cần bằng chứng. Không nên viết “thêm trang tra cứu sẽ tăng doanh thu 20%” nếu chưa có căn cứ. Tách kết quả người dùng khỏi kỳ vọng kinh doanh giúp nhóm nhận ra mình đã biết gì và còn cần đo gì sau ra mắt.

## 5. Đặt giới hạn phạm vi đủ rõ để ra quyết định

### 5.1. Phạm vi là ranh giới trách nhiệm của phiên bản đang bàn

Phạm vi cần có một đơn vị rõ ràng: một thử nghiệm, một luồng, một đợt ra mắt hoặc một mục backlog. “Ngoài phạm vi” của thử nghiệm đầu tiên không nhất thiết là bị loại khỏi tầm nhìn sản phẩm.

Hãy xác định:

- **Đối tượng:** nhóm người dùng, tài khoản hoặc khu vực được hỗ trợ.
- **Điểm bắt đầu và kết thúc:** hệ thống nhận trách nhiệm từ đâu đến đâu.
- **Công việc được hỗ trợ:** người dùng hoàn thành được những việc gì.
- **Dữ liệu và điều kiện:** loại dữ liệu, quyền truy cập, kênh hoặc nguồn được dùng.
- **Ngoại lệ cần xử lý:** trường hợp không có dữ liệu, không có quyền hoặc bị gián đoạn.
- **Năng lực chưa cung cấp:** việc không nằm trong lát cắt hiện tại.
- **Phụ thuộc:** điều kiện cần từ hệ thống hoặc nhóm khác để phạm vi có thể thực hiện được.

Ranh giới quá rộng làm nhóm khó ước lượng và kiểm chứng. Ranh giới quá hẹp có thể tạo một phần chức năng chạy được nhưng người dùng không hoàn thành nổi công việc. Một lát cắt nhỏ nên đi hết một công việc có giá trị, kể cả khi chỉ phục vụ ít nhóm hoặc ít tình huống.

### 5.2. Tách trong phạm vi, ngoài phạm vi và chưa quyết định

Ba nhóm này có ý nghĩa khác nhau:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| Trong phạm vi | Phiên bản phải giải quyết | Tìm đơn theo mã trong cửa hàng được cấp quyền |
| Ngoài phạm vi | Có quyết định chưa giải quyết trong phiên bản này | Đổi địa chỉ giao hàng hoặc thực hiện hoàn tiền |
| Chưa quyết định | Cần thêm thông tin hoặc một quyết định rõ ràng | Ngưỡng thời gian nào được coi là dữ liệu cũ |

Không đẩy một vấn đề chưa hiểu sang cột “ngoài phạm vi” chỉ để làm danh sách ngắn hơn. Nếu cách xác định dữ liệu cũ quyết định nhân viên có thể trả lời an toàn hay không, đây là câu hỏi chặn cần giải quyết trước phần triển khai liên quan.

### 5.3. Viết “ngoài phạm vi” kèm cách đối xử

Câu “không hỗ trợ đơn khác cửa hàng” chưa đủ nếu hệ thống vẫn có thể tiết lộ tên khách của đơn đó. Cần nêu hành vi mong muốn ở ranh giới:

> Không cho xem dữ liệu của đơn ngoài quyền truy cập. Không dùng thông báo lỗi để làm lộ thông tin đơn hoặc khách hàng mà nhân viên không được phép biết.

Tương tự:

> Luồng không thay đổi dữ liệu đơn hàng. Nếu nhân viên cần sửa địa chỉ hoặc xử lý hoàn tiền, họ tiếp tục dùng quy trình hiện có theo quyền của mình; kết thúc tra cứu không đồng nghĩa đã xử lý xong yêu cầu đó.

Không cần đặc tả chi tiết toàn bộ hệ thống khác, nhưng phải tránh tạo ngõ cụt hoặc hiểu nhầm tại điểm bàn giao.

### 5.4. Phân biệt ràng buộc cứng và lựa chọn giải pháp

| Phát biểu | Cách phân loại hợp lý |
|---|---|
| Không hiển thị dữ liệu ngoài quyền truy cập | Điều kiện bảo vệ bắt buộc |
| Thử nghiệm chỉ dùng nguồn dữ liệu vận chuyển đang có | Giới hạn phạm vi, cần xác nhận nguồn đó đủ dùng |
| Phải có một nút màu xanh ở góc phải | Lựa chọn thiết kế, cần lý do nếu muốn khóa sớm |
| Phải cập nhật từng giây | Chưa rõ: có thể là yêu cầu độ mới hoặc chỉ là đề xuất kỹ thuật |
| Nhân viên phải biết thông tin được cập nhật lúc nào | Nhu cầu về khả năng diễn giải thông tin |

Không coi mọi phát biểu chứa từ “phải” là ràng buộc đã được chấp thuận. Hỏi nguồn gốc của ràng buộc, tác động nếu vi phạm và người có thẩm quyền quyết định.

Đồng thời, không dùng việc thu hẹp tính năng để bỏ qua bảo mật, quyền riêng tư, khả năng tiếp cận hoặc những điều kiện an toàn cần thiết cho người được hỗ trợ. Các điều kiện nền tảng đó vẫn phải được xem xét trong phạm vi tương ứng.

## 6. Từ bằng chứng đến một mô tả có thể dùng chung

Một cách làm thực tế gồm sáu bước:

```mermaid
flowchart TD
    A["Thu thập bằng chứng về công việc hiện tại"] --> B["Chọn người dùng và quyền hạn liên quan"]
    B --> C["Mô tả tác nhân, điều kiện và điểm kết thúc"]
    C --> D["Viết kết quả và điều kiện bảo vệ"]
    D --> E["Đặt trong phạm vi, ngoài phạm vi, câu hỏi mở"]
    E --> F{"Còn câu hỏi chặn hành vi?"}
    F -->|Có| G["Giao người xác minh và mốc quyết định"]
    G --> E
    F -->|Không| H["Chia backlog gắn với kết quả và tiêu chí chấp nhận"]
    H --> I["Thử lát cắt trọn vẹn với người dùng"]
    I --> J["Đối chiếu số liệu và xem lại giả định"]
    J --> A
```

Sơ đồ có vòng quay lại vì một câu hỏi chặn phải được giải quyết bằng bằng chứng hoặc quyết định có căn cứ trước khi cam kết hành vi liên quan. Sau thử nghiệm, kết quả quan sát cũng có thể buộc nhóm đổi người dùng trọng tâm hoặc lát cắt, không chỉ thêm việc vào backlog.

### Bước 1: Chọn một công việc và một nhóm trọng tâm

Tránh bắt đầu bằng một danh sách màn hình. Viết ra công việc bằng động từ: tìm, đối chiếu, xác nhận, chuẩn bị, gửi hoặc quyết định. Kiểm tra người trực tiếp làm việc đó có đúng là người đang được mô tả không.

### Bước 2: Ghi nhận cách làm hiện tại

Hỏi người dùng kể một lần gần đây họ gặp nhu cầu đó. Khi có thể, quan sát các bước và dữ liệu họ sử dụng. Tập trung vào việc đã xảy ra thay vì chỉ hỏi họ có thích một tính năng giả định không.

### Bước 3: Viết bối cảnh và kết quả đích

Nêu tác nhân khởi phát, điều kiện bắt đầu và việc được xem là hoàn thành. Nếu đang mô tả một khó khăn, ghi hệ quả có căn cứ; đừng tự suy từ “nhiều thao tác” thành “gây mất khách”.

### Bước 4: Đặt lát cắt và các điều kiện bảo vệ

Chọn nhóm, công việc và dữ liệu đủ hẹp để triển khai hoặc thử nghiệm, nhưng đủ trọn vẹn để mang lại giá trị. Liệt kê cả ngoài phạm vi và câu hỏi mở.

### Bước 5: Đánh dấu mức độ chắc chắn

Một mô tả làm việc nên cho phép người đọc phân biệt:

| Nhãn | Nội dung | Cách dùng |
|---|---|---|
| Bằng chứng | Ghi nhận từ quan sát, dữ liệu hoặc trao đổi cụ thể | Ghi nguồn, thời điểm và giới hạn mẫu khi có |
| Giả định | Điều nhóm đang tin nhưng chưa đủ bằng chứng | Nêu cách kiểm tra và hệ quả nếu sai |
| Quyết định | Lựa chọn đã được thống nhất cho phiên bản | Ghi lý do, người chịu trách nhiệm và thời điểm xem lại |
| Câu hỏi mở | Điều còn thiếu để quyết định | Gắn người tìm câu trả lời và mốc cần giải quyết |

Không biến một giả định thành bằng chứng chỉ vì nó được lặp lại trong nhiều tài liệu. Khi chưa có dữ liệu thật, một ví dụ minh họa phải được gắn nhãn là giả định.

### Bước 6: Đối chiếu với người liên quan

Nhờ người dùng kiểm tra xem mô tả có đúng công việc của họ không. Nhờ thiết kế xem bối cảnh còn bỏ sót trở ngại nào, kỹ thuật xem phụ thuộc nào chưa rõ và kiểm thử xem có nhận biết được hành vi đúng tại các ranh giới không. Người làm sản phẩm tổng hợp các góc nhìn để giữ cùng một mục tiêu, thay vì gom mọi mong muốn vào phạm vi.

## 7. Ví dụ hoàn chỉnh: tra cứu tình trạng đơn trong cuộc gọi

**Tất cả tên gọi, số liệu và quyết định trong ví dụ dưới đây là tình huống học tập giả định, không phải dữ liệu doanh nghiệp thực tế.**

### 7.1. Mô tả làm việc

**Tên công việc:** Trả lời câu hỏi về tình trạng một đơn đang giao.

**Người dùng trọng tâm:** Nhân viên chăm sóc khách hàng đã được cấp quyền xem đơn của một cửa hàng. Nhân viên không được thực hiện hoàn tiền trong luồng này. Khách mua hàng là người nhận kết quả gián tiếp, không phải người dùng trực tiếp của công cụ đang đặc tả.

**Bối cảnh:** Khách đang gọi điện và cung cấp mã đơn. Nhân viên đã đăng nhập trên máy tính, cần tổng hợp dữ liệu bán hàng và dữ liệu vận chuyển. Hiện tại họ mở các trang riêng, mất công đối chiếu và có thể nhầm thời điểm cập nhật.

**Kết quả mong muốn:** Nhân viên tìm đúng đơn được phép xem, biết tình trạng gần nhất và thời điểm cập nhật, rồi xác định được nội dung có thể trả lời hoặc việc cần chuyển xác minh. Họ không được diễn giải “chưa có dữ liệu mới” thành “đơn không có thay đổi”.

**Dữ liệu nền và mục tiêu đề xuất:** Dùng dữ liệu minh họa ở phần đo lường: trung vị 6 phút trong 20 lượt quan sát thử; đề xuất thử nghiệm mức không quá 3 phút. Trước khi dùng làm tiêu chí ra quyết định thật, cần thống nhất cách lấy mẫu và kiểm tra chất lượng câu trả lời.

### 7.2. Bảng ranh giới

| Chiều phạm vi | Trong phiên bản thử nghiệm | Ngoài phiên bản thử nghiệm hoặc điều cần làm rõ |
|---|---|---|
| Người dùng | Nhân viên đã đăng nhập và được cấp quyền | Trang tự phục vụ dành cho người mua |
| Đơn hàng | Đơn của cửa hàng được phép truy cập | Xem đơn của cửa hàng khác |
| Cách tìm | Tra cứu bằng mã đơn đầy đủ | Tìm theo số điện thoại, tên hoặc địa chỉ khách |
| Thông tin | Trạng thái từ nguồn hiện có, thời điểm cập nhật và thông tin tối thiểu để xác định đúng đơn | Tổng hợp thêm nguồn vận chuyển mới |
| Hành động | Đọc thông tin, nhận biết trường hợp cần xác minh | Sửa đơn, đổi địa chỉ, hoàn tiền, tự động liên hệ bên vận chuyển |
| Không có dữ liệu | Nêu rõ giới hạn thông tin và hướng tiếp tục theo quy trình hiện hành | Tự suy đoán trạng thái hoặc đưa ngày giao mới không có căn cứ |
| Dữ liệu cũ | Phải giúp nhân viên nhận biết độ mới | Ngưỡng “cũ” và câu chữ cần được vận hành cùng kỹ thuật thống nhất trước khi chốt hành vi tương ứng |
| Phân quyền | Kiểm tra quyền tại luồng tra cứu, không tiết lộ dữ liệu ngoài quyền | Không mở rộng quyền người dùng chỉ để thử nghiệm thuận tiện hơn |

### 7.3. Giả định và câu hỏi cần giải quyết

- **Giả định:** Phần lớn lượt thử nghiệm có mã đơn đầy đủ. Nếu sai, phạm vi tìm kiếm theo mã sẽ phục vụ quá ít trường hợp; cần đo tỷ lệ có mã trước khi chốt thử nghiệm.
- **Giả định:** Nguồn hiện có cung cấp thời điểm cập nhật có ý nghĩa. Kỹ thuật cần kiểm tra trường đó là thời điểm sự kiện vận chuyển hay thời điểm hệ thống nhận dữ liệu; hai ý nghĩa này không được dùng thay nhau.
- **Câu hỏi chặn:** Dấu hiệu nào đủ để gọi một thông tin là cũ? Người phụ trách vận hành cần quyết định cùng người hiểu khả năng nguồn dữ liệu, trước khi triển khai phần cảnh báo tương ứng.
- **Câu hỏi chặn:** Khi hai nguồn có vẻ mâu thuẫn, nhân viên cần diễn giải và chuyển xác minh như thế nào? Không tự đặt thứ tự ưu tiên nguồn chỉ vì thuận tiện cho giao diện.
- **Quyết định trong ví dụ:** Không thêm hành động thay đổi đơn vào thử nghiệm đầu tiên, vì công việc cần kiểm chứng là tra cứu và diễn giải thông tin.

Bản mô tả đã có thể hỗ trợ thảo luận và chia nhỏ công việc. Những câu hỏi chặn vẫn phải được giải quyết trước khi cam kết hành vi triển khai chịu ảnh hưởng bởi chúng; việc viết rõ câu hỏi không đồng nghĩa yêu cầu đã sẵn sàng hoàn toàn.

### 7.4. Sản phẩm đầu ra đã chốt cho một lượt thử mô phỏng

Bản mô tả ở trên cố ý giữ các câu hỏi chặn để người học thấy mức độ sẵn sàng. Để hoàn tất một kịch bản đầu-cuối, giả sử vận hành và kỹ thuật đã giải quyết chúng bằng **các quyết định học tập giả định sau**, không phải quy tắc áp dụng cho mọi hệ thống:

- Thời điểm hiển thị là thời điểm sự kiện do nguồn cung cấp, có múi giờ; không thay bằng thời điểm nhận dữ liệu. Tại lượt thử, tuổi dữ liệu bằng thời điểm tra cứu trừ thời điểm sự kiện.
- Dữ liệu có tuổi **từ 0 đến dưới 24 giờ** và không mâu thuẫn được dùng để trả lời trạng thái đã ghi nhận. Từ **24 giờ trở lên**, thiếu thời điểm, thời điểm ở tương lai hoặc hai nguồn bất đồng về cùng một sự kiện thì chuyển xác minh. Ngưỡng 24 giờ chỉ để minh họa ranh giới kiểm thử; phải kiểm chứng tính phù hợp trước khi dùng thật.
- Tình huống cần xác minh dùng hàng đợi vận hành hiện có; nhân viên ghi mã tham chiếu nội bộ của đơn được phép xem và lý do. Luồng không liên hệ đơn vị vận chuyển, không hứa ngày giao mới và không thay đổi đơn.

**Thẻ phạm vi cuối cùng: TH-DON-01, phiên bản mô phỏng 1.** Người dùng là nhân viên đã đăng nhập có quyền xem đơn của cửa hàng C1. Công việc bắt đầu khi nhận mã đơn trong cuộc gọi và kết thúc khi có câu trả lời về trạng thái đã ghi nhận hoặc đã bàn giao xác minh. Quy ước mã trong lượt thử là tiền tố DH- theo sau bởi đúng bốn chữ số. Đầu vào thử gồm mã DH-1042 thuộc C1, trạng thái “Đang giao”, thời điểm sự kiện 09:30 và thời điểm tra cứu 10:00 cùng ngày, cùng múi giờ. Không có nguồn nào bất đồng về sự kiện này. Nhân viên chỉ thấy thông tin đơn tối thiểu cần cho công việc, không cần xuất hồ sơ khách hàng.

| Điều kiện, kiểm tra theo thứ tự | Hành vi đã chốt | Điểm kết thúc |
|---|---|---|
| Chưa đăng nhập hoặc phiên hết hạn | Yêu cầu đăng nhập lại trước khi trả dữ liệu đơn | Chưa hoàn thành tra cứu; không trả thông tin từ phiên cũ |
| Mã rỗng hoặc sai cấu trúc mã mà hệ thống đang dùng | Yêu cầu sửa mã, không tự đoán đơn từ tên khách | Chờ mã hợp lệ |
| Không có đơn trong tập dữ liệu được phép xem | Thông báo chung “Không tìm thấy đơn trong phạm vi truy cập”; không phân biệt đơn không tồn tại với đơn ngoài quyền | Nhân viên kiểm tra lại mã hoặc chuyển quy trình hỗ trợ truy cập; không xác nhận đơn ngoài quyền có tồn tại |
| Có quyền, trạng thái và thời điểm hợp lệ; tuổi dữ liệu dưới 24 giờ; không có bất đồng | Hiển thị trạng thái kèm thời điểm sự kiện, diễn đạt là thông tin được ghi nhận tại thời điểm đó | Nhân viên trả lời tình trạng đã biết; với DH-1042, tuổi dữ liệu là 30 phút |
| Có quyền nhưng nguồn không truy cập được, thiếu dữ liệu, tuổi dữ liệu từ 24 giờ, thời điểm bất hợp lý hoặc có bất đồng | Nêu rõ chưa đủ thông tin để kết luận; dữ liệu cũ nếu còn hiển thị phải được gắn nhãn, không tự chọn một nguồn làm sự thật | Bàn giao hàng đợi xác minh theo lý do; không cam kết ngày giao |
| Khách muốn đổi địa chỉ hoặc hoàn tiền sau tra cứu | Nêu đây là công việc khác và chỉ đến quy trình hiện có theo quyền | Kết thúc phạm vi tra cứu, chưa được coi là đã giải quyết hoàn tiền hoặc đổi địa chỉ |

**Tiêu chí chấp nhận để bàn giao kiểm thử:**

1. **Given** nhân viên có quyền C1 và dữ liệu DH-1042 như trên, **When** tra cứu lúc 10:00, **Then** thấy “Đang giao” cùng thời điểm 09:30 và có thể trả lời đây là trạng thái được ghi nhận, không phải bảo đảm vị trí hiện tại.
2. **Given** mã có cấu trúc hợp lệ nhưng không thuộc tập đơn được xem, **When** tra cứu, **Then** chỉ nhận thông báo chung trong bảng, không có tên khách, trạng thái hay dấu hiệu phân biệt đơn ngoài quyền với đơn không tồn tại.
3. **Given** có quyền và sự kiện cách thời điểm tra cứu đúng 24 giờ, **When** xem kết quả, **Then** thông tin được đánh dấu cần xác minh và không được trình bày như trạng thái hiện thời. Đây là phép thử tại đúng ranh giới, không phải trường hợp dưới 24 giờ.
4. **Given** có quyền nhưng nguồn lỗi hoặc hai nguồn bất đồng về cùng sự kiện, **When** tra cứu, **Then** nhận lý do chưa thể kết luận và hướng bàn giao xác minh, không nhận một trạng thái do hệ thống tự suy đoán.
5. **Given** đã nhận kết quả tra cứu, **When** phát sinh yêu cầu hoàn tiền, **Then** luồng không thay đổi đơn và chỉ sang quy trình phù hợp; việc tìm được đơn không cấp thêm quyền hoàn tiền.

**Ba điểm phân tích thiết kế:**

- **Khóa công việc trước giao diện:** thẻ phạm vi nối đầu vào mã đơn với hai đầu ra có ích là trả lời có căn cứ hoặc chuyển xác minh. Vì vậy “không có dữ liệu” vẫn là một nhánh hoàn chỉnh, không phải lỗi bị bỏ lại cho nhân viên tự xử lý.
- **Giữ điều kiện bảo vệ trong lát cắt nhỏ:** quyết định không thêm nguồn mới hoặc hoàn tiền giúp giảm phạm vi; kiểm tra quyền và tránh tiết lộ sự tồn tại của đơn vẫn thuộc điều kiện nghiệm thu. Thu hẹp tính năng không làm mất trách nhiệm bảo vệ dữ liệu.
- **Biến câu hỏi mở thành quy tắc kiểm được:** định nghĩa thời điểm và ngưỡng có cả ca dưới 24 giờ lẫn đúng 24 giờ. Người kiểm thử có thể đối chiếu hành vi; người làm sản phẩm vẫn phải kiểm chứng ngưỡng này có giúp nhân viên trả lời đúng trong thực tế hay không.

Sau lượt thử, ghi thời gian từ bắt đầu nhập mã đến lúc xác định được câu trả lời hoặc nhánh xác minh theo định nghĩa ở phần đo lường. Chỉ kết luận đề xuất giảm trung vị từ 6 xuống không quá 3 phút có đạt hay không sau khi lấy mẫu so sánh phù hợp và kiểm tra chất lượng; năm tiêu chí chấp nhận trên không tự chứng minh mục tiêu kết quả đã đạt. Nhật ký đo không cần chép tên, số điện thoại hoặc nội dung cuộc gọi của khách.

## 8. Chuyển mô tả sang backlog mà không đánh mất mục tiêu

Một đoạn theo mẫu người dùng thường dùng là:

```text
Là [vai trò trong bối cảnh liên quan],
tôi muốn [khả năng hoặc công việc cần hoàn thành],
để [kết quả có giá trị].
```

Với ví dụ trên:

> Là nhân viên chăm sóc khách hàng đang trả lời cuộc gọi về một đơn đang giao, tôi muốn tra cứu bằng mã đơn và hiểu tình trạng cùng thời điểm cập nhật, để trả lời khách bằng thông tin có căn cứ hoặc nhận biết cần chuyển xác minh.

Mẫu câu này giúp tóm tắt nhu cầu, nhưng một mình nó không chứa đủ ranh giới dữ liệu, ngoại lệ và điều kiện bảo vệ. Hãy đặt liên kết hoặc nội dung bổ trợ trong backlog, thay vì cố nhồi mọi chi tiết vào một câu.

Có thể phân rã theo những khả năng quan sát được:

| Mục backlog gợi ý | Kết quả phải giữ được | Nội dung cần đi kèm |
|---|---|---|
| Tra cứu đơn theo mã trong phạm vi được cấp quyền | Tìm đúng đơn được phép xem | Mã không hợp lệ, không tìm thấy, kiểm tra quyền |
| Trình bày trạng thái và thời điểm cập nhật | Hiểu thông tin hiện có đến đâu | Ý nghĩa thời điểm, dữ liệu thiếu, nguồn mâu thuẫn |
| Hỗ trợ điểm kết thúc tra cứu | Biết trả lời gì hoặc khi nào chuyển xác minh | Quy trình tiếp tục, giới hạn hành động |
| Ghi nhận tín hiệu để đánh giá thử nghiệm | So sánh kết quả sử dụng theo định nghĩa đã thống nhất | Điểm bắt đầu/kết thúc đo, tối thiểu hóa dữ liệu thu thập |

Đây là các mục gợi ý để thảo luận, không phải cam kết rằng chúng có thể phát hành độc lập. Một lát cắt ra mắt phải ghép đủ phần cần thiết để người dùng hoàn thành công việc, có xử lý ngoại lệ và tuân thủ phân quyền. Không phát hành màn hình tra cứu trước rồi hẹn bổ sung kiểm tra quyền sau.

Các tiêu chí chấp nhận ở cấp mục backlog sẽ mô tả hành vi có thể kiểm tra. Chẳng hạn:

```text
Với nhân viên có quyền xem đơn và mã đơn hợp lệ,
khi tra cứu một đơn có dữ liệu vận chuyển,
hệ thống cho phép xác định tình trạng được ghi nhận
và thời điểm tương ứng theo định nghĩa đã thống nhất.

Với nhân viên không có quyền xem đơn,
khi thử tra cứu,
hệ thống không cung cấp thông tin đơn hoặc khách hàng ngoài quyền.
```

Tiêu chí chấp nhận kiểm tra một phần của hành vi. Chỉ số kết quả kiểm tra giá trị khi sử dụng trong thực tế. Một tính năng có thể đạt mọi tiêu chí chấp nhận mà vẫn không giúp công việc nhanh hơn, ví dụ vì nhân viên ít khi có mã đơn. Khi đó cần xem lại giả định và phạm vi, không chỉ kết luận nhóm đã giao đúng tính năng.

## 9. Giữ ranh giới rõ khi xuất hiện yêu cầu mới

Trong quá trình triển khai, có thể xuất hiện đề xuất “tiện thể cho hoàn tiền ngay trên trang này”. Đừng tự động nhận vì nó có liên quan đến đơn hàng, cũng đừng gạt bỏ chỉ vì chưa có trong danh sách ban đầu.

Hãy kiểm tra lần lượt:

1. Đề xuất phục vụ cùng người dùng và cùng bối cảnh hay mở sang công việc mới?
2. Nếu không làm đề xuất này, kết quả đã thống nhất còn đạt được không?
3. Đề xuất có bổ sung quyền hạn, dữ liệu nhạy cảm, rủi ro hoặc phụ thuộc không?
4. Có bằng chứng về mức độ cần thiết và giá trị so với phần đang làm không?
5. Nếu đưa vào bây giờ, phải bỏ, hoãn hoặc thay đổi điều gì?

Trong ví dụ, hoàn tiền là công việc có quyền hạn và trách nhiệm khác với tra cứu. Nếu chưa chứng minh nó cần thiết để trả lời tình trạng đơn, có thể ghi thành một nhu cầu riêng để đánh giá. Quyết định hoãn cần nêu lý do, không ghi “không bao giờ làm”.

Nếu phát hiện người dùng không thể hoàn thành công việc với ranh giới đã chọn, hãy điều chỉnh phạm vi có chủ đích. Chống mở rộng tùy tiện không có nghĩa là giữ nguyên một phạm vi đã được chứng minh là sai. Cập nhật mô tả, lý do, các mục backlog và điều kiện đánh giá cùng lúc để tránh tồn tại nhiều phiên bản mâu thuẫn.

## 10. Mẫu mô tả có thể áp dụng

Dùng mẫu như một khung trao đổi. Không cần biến mọi dòng thành một tài liệu dài nếu yêu cầu đơn giản.

```text
Tên công việc / yêu cầu:
Đơn vị phạm vi: [thử nghiệm / luồng / đợt ra mắt / mục backlog]

Người dùng trọng tâm:
- Vai trò, trách nhiệm, quyền hạn liên quan:
- Người liên quan nhưng không phải trọng tâm:

Bối cảnh:
- Tác nhân khởi phát:
- Thông tin và điều kiện có sẵn:
- Cách làm hiện tại, trở ngại và hệ quả:
- Điểm kết thúc công việc:

Kết quả mong muốn:
- Người dùng làm được điều gì tốt hơn:
- Tín hiệu quan sát / định nghĩa đo lường:
- Dữ liệu nền đã biết hoặc việc cần đo:
- Mức đích đề xuất và căn cứ:
- Điều kiện cần bảo vệ:

Ranh giới:
- Trong phạm vi:
- Ngoài phạm vi, lý do và cách tiếp tục:
- Ngoại lệ phải xử lý:
- Phụ thuộc và ràng buộc đã xác nhận:
- Câu hỏi chưa quyết định:

Căn cứ:
- Bằng chứng và giới hạn:
- Giả định cần kiểm chứng:
- Quyết định, người chịu trách nhiệm và thời điểm xem lại:

Liên kết triển khai:
- Các mục backlog liên quan:
- Phần chưa thể cam kết vì còn câu hỏi chặn:
```

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể (Sai → Đúng) |
|---|---|---|
| Gộp mọi vai trò thành “người dùng” | Người dùng trực tiếp, người duyệt và người quản trị có nhu cầu và quyền hạn khác nhau, khiến yêu cầu tự mâu thuẫn | “Mọi nhân viên xem mọi đơn” → chọn nhân viên chăm sóc khách hàng làm trọng tâm; nêu quyền chỉ xem đơn cửa hàng mình và tách quản trị quyền thành công việc khác |
| Mô tả bối cảnh bằng tên màn hình | Nhóm không biết tác nhân khởi phát, áp lực và lúc công việc kết thúc | “Ở trang tra cứu” → “Khi khách đang gọi và cung cấp mã, nhân viên tra cứu đến khi có câu trả lời có căn cứ hoặc chuyển xác minh” |
| Viết kết quả bằng tên tính năng | Tạo xong giao diện vẫn không biết người dùng làm việc tốt hơn ở đâu | “Có dashboard trạng thái” → “Nhân viên xác định tình trạng đã biết và nhận ra dữ liệu chưa đủ để kết luận”; sau đó mới chọn cách hiển thị |
| Tự đặt số liệu nền | Giả định lặp lại nhiều lần dễ bị coi là bằng chứng và dẫn tới cam kết sai | “Hiện mất 6 phút” khi chưa đo → ghi “chưa có dữ liệu nền, cần quan sát”; nếu dùng để học thì gắn rõ nhãn số liệu minh họa |
| Chỉ dùng một chỉ số tốc độ | Nhóm có thể bỏ bước kiểm quyền hoặc trả lời vội để đạt thời gian đẹp | “Dưới 3 phút là thành công” → so thời gian theo cùng định nghĩa, đồng thời kiểm tra đúng đơn, đúng diễn giải và không lộ dữ liệu; vi phạm điều kiện bảo vệ thì chưa đạt |
| Ghi ngoài phạm vi nhưng không nêu cách xử lý | Người dùng mắc kẹt hoặc nhận thông tin ngoài quyền ngay tại ranh giới | “Không hỗ trợ đơn C2” → không lộ dữ liệu C2, dùng phản hồi không tiết lộ sự tồn tại của đơn và hướng sang hỗ trợ truy cập hiện có |
| Dùng “chưa quyết định” như quyết định loại bỏ | Che giấu câu hỏi có thể làm thay đổi hành vi, ước lượng hoặc cam kết | “Dữ liệu cũ: bỏ qua” → giao vận hành cùng kỹ thuật chốt định nghĩa và hành vi trước khi triển khai phần cảnh báo; ghi người phụ trách và mốc trả lời |
| Chia backlog theo màn hình mà bỏ luồng trọn vẹn | Nhiều phần đã làm nhưng chưa thể tra cứu an toàn hoặc kết thúc công việc | “Xong ô nhập là phát hành” → ghép tìm đơn, kiểm quyền, diễn giải dữ liệu và bàn giao ngoại lệ thành lát cắt hoàn chỉnh trước khi ra mắt |
| Giữ phạm vi bất chấp bằng chứng mới | Hoàn thành kế hoạch nhưng không giải quyết vấn đề, chẳng hạn phần lớn cuộc gọi không có mã đơn | “Đã chốt nên không đổi” → ghi nhận tỷ lệ không có mã, đánh giá lại nhóm và cách tìm, cập nhật lý do cùng các mục backlog thay vì thêm tính năng âm thầm |

## Bài thực hành

Bốn bài dưới đây là các tình huống giả định độc lập, tăng từ mô tả cơ bản đến xử lý ranh giới và tổng hợp. Không cộng số liệu giữa các bài.

### Bài 1. Viết đủ bốn thành phần

**Đầu vào:** Nhân viên lễ tân một văn phòng dùng lịch phòng họp đã được cấp quyền xem. Khi đồng nghiệp đến quầy hỏi phòng trống cho một khung giờ, lễ tân đang phải mở từng lịch phòng. Quản lý văn phòng là người cấp quyền và quyết định bổ sung phòng mới. Phiên bản thử chỉ giúp tra cứu lịch hiện có, không đặt phòng hoặc sửa lịch.

**Đầu ra:** Viết một đoạn 4–6 câu chứa người dùng trọng tâm, tác nhân và điều kiện bắt đầu, kết quả mong muốn, ranh giới và điểm kết thúc. Thêm một câu phân biệt vai trò quản lý với người dùng trực tiếp. Không tự thêm mục tiêu thời gian khi chưa có dữ liệu.

### Bài 2. Phân loại ranh giới và xử lý ngoại lệ

**Đầu vào:** Trưởng nhóm hỗ trợ của trung tâm đào tạo đã quyết định thử công cụ chỉ đọc danh sách đăng ký theo mã lớp cho nhân viên được phân công lớp đó. Chuyển lớp và xuất danh sách liên hệ đã được quyết định để ngoài thử nghiệm. Chưa ai quyết định có cần cảnh báo khi danh sách cập nhật chậm. Hôm thử, một nhân viên tìm mã của lớp mình không phụ trách; một người khác có quyền nhưng nguồn dữ liệu đang lỗi.

**Đầu ra:** Lập bảng ba nhóm trong phạm vi, ngoài phạm vi, chưa quyết định, có ít nhất một nội dung mỗi nhóm. Viết hai tiêu chí Given–When–Then cho hai ngoại lệ và nêu ai cần phối hợp giải quyết câu hỏi chặn trước khi chốt hành vi cảnh báo. Không biến việc ngoài phạm vi thành quyền xem dữ liệu rộng hơn.

### Bài 3. Tách kết quả, số liệu và giải pháp

**Đầu vào:** Trong mẫu quan sát thử 40 yêu cầu sửa thiết bị văn phòng, 12 yêu cầu thiếu vị trí thiết bị nên điều phối viên phải hỏi lại. Nhóm chưa ghi thời gian xử lý, chưa biết mẫu đại diện đến đâu. Một bên đề nghị “cần chatbot” và tuyên bố “sẽ giảm 50% thời gian sửa”. Phiên bản đang xét phục vụ nhân viên nội bộ gửi yêu cầu, không thực hiện sửa thiết bị.

**Đầu ra:** Viết một kết quả mong muốn không khóa vào chatbot; tính tỷ lệ thiếu vị trí trong mẫu; đề xuất một chỉ số có tử số, mẫu số và điểm ghi nhận rõ ràng cùng một điều kiện bảo vệ. Phân loại hai phát biểu của bên đề nghị và nêu một phép kiểm chứng trước khi cam kết. Không suy số liệu thời gian từ tỷ lệ thiếu trường.

### Bài 4. Tổng hợp mô tả và phạm vi tiếp nhận thiết kế

Một nhóm đang xây công cụ tiếp nhận yêu cầu thiết kế nội bộ. Các dữ kiện dưới đây đều là giả định phục vụ bài tập:

- Người gửi là nhân viên marketing, thường cần banner cho một chiến dịch đã có ngày bắt đầu.
- Trưởng nhóm marketing duyệt nội dung; điều phối viên thiết kế kiểm tra đầu vào và phân công người thực hiện.
- Yêu cầu hiện được gửi qua tin nhắn. Có yêu cầu thiếu kích thước hoặc ngày cần nhận, khiến điều phối viên phải hỏi lại.
- Dữ liệu quan sát thử gồm 15 yêu cầu; 6 yêu cầu thiếu ít nhất một trong hai thông tin trên. Chưa đo thời gian xử lý và chưa biết mẫu này đại diện đến đâu.
- Phiên bản đầu dự kiến chỉ tiếp nhận yêu cầu banner tĩnh cho nhóm marketing nội bộ. Chưa có quyết định về yêu cầu video hoặc nhận yêu cầu từ đối tác.
- Một quản lý đề nghị “thêm AI tạo banner để tiết kiệm thời gian”. Chưa có bằng chứng phần tạo banner là trở ngại chính.

Hãy thực hiện:

1. Chọn người dùng trọng tâm và phân biệt họ với hai vai trò còn lại.
2. Viết bối cảnh từ lúc nhu cầu xuất hiện đến khi bàn giao được một yêu cầu đủ thông tin cho điều phối viên.
3. Viết một kết quả mong muốn không nhắc đến AI hoặc tên màn hình.
4. Đề xuất một tín hiệu đánh giá, ghi rõ điều đã biết và điều cần đo thêm.
5. Lập bảng trong phạm vi, ngoài phạm vi và chưa quyết định. Không biến dự kiến thành cam kết đã phê duyệt.
6. Nêu hai câu hỏi cần làm rõ trước khi viết tiêu chí chấp nhận.
7. Giải thích cách đối xử với đề xuất AI tạo banner.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

Nhân viên lễ tân đã được cấp quyền là người dùng trọng tâm. Khi đồng nghiệp đến hỏi phòng trống cho một khung giờ, lễ tân dùng lịch hiện có để đối chiếu thay vì mở từng lịch phòng. Kết quả mong muốn là xác định được phòng còn trống theo lịch được phép xem và thông báo được cho người hỏi. Thử nghiệm bắt đầu khi nhận khung giờ cần tìm và kết thúc khi lễ tân có câu trả lời dựa trên lịch hoặc biết chưa đủ dữ liệu để kết luận. Luồng chỉ đọc lịch, không đặt phòng hay sửa lịch. Quản lý văn phòng là người cấp quyền và quyết định nguồn lực phòng, không phải người tra cứu trực tiếp trong bối cảnh này.

Mô tả giữ cùng một công việc từ đầu đến cuối và phân biệt tra cứu với đặt phòng. Chưa có dữ liệu nên không hứa rút ngắn một tỷ lệ thời gian cụ thể hoặc bảo đảm phòng còn trống ngoài thông tin lịch.

### Bài 2

| Phân loại | Nội dung |
|---|---|
| Trong phạm vi | Nhân viên đọc danh sách theo mã lớp mình được phân công; nhận phản hồi an toàn khi không có quyền hoặc nguồn lỗi |
| Ngoài phạm vi | Chuyển lớp và xuất danh sách liên hệ; tiếp tục dùng quy trình hiện có theo quyền, không mở thêm quyền qua màn hình tra cứu |
| Chưa quyết định | Định nghĩa cập nhật chậm, mức độ ảnh hưởng và hành vi cảnh báo; không coi việc chưa chốt là được phép khẳng định danh sách luôn mới |

- **Given** nhân viên không được phân công một lớp, **When** tìm mã lớp đó, **Then** không nhận danh sách hoặc thông tin người học ngoài quyền; dùng phản hồi không làm lộ dữ liệu trái phép. Mã tồn tại không đồng nghĩa người tìm được phép xem.
- **Given** nhân viên có quyền nhưng nguồn đang lỗi, **When** tra cứu, **Then** nhận thông báo chưa thể lấy dữ liệu và hướng thử lại hoặc chuyển hỗ trợ; không hiển thị danh sách rỗng như thể lớp không có đăng ký. Lỗi nguồn khác với kết quả không có người đăng ký.

Người phụ trách hỗ trợ hoặc sản phẩm phối hợp vận hành và kỹ thuật nguồn dữ liệu để chốt định nghĩa độ mới, mốc giải quyết và phép thử. Hành vi cảnh báo chưa thể cam kết trước quyết định này vì người dùng có thể diễn giải sai dữ liệu cũ.

### Bài 3

- **Kết quả:** Nhân viên bàn giao yêu cầu có vị trí đủ để điều phối viên xác định đúng nơi cần xử lý, giảm hỏi lại vì thiếu vị trí. Chatbot chỉ là một cách hỗ trợ có thể được cân nhắc, chưa phải nhu cầu đã kiểm chứng.
- **Tính toán:** 12/40 × 100% = **30%** yêu cầu trong mẫu thiếu vị trí. Không suy ra thời gian sửa giảm 30% hay 50%, vì chưa đo thời gian và phần sửa còn phụ thuộc công việc khác.
- **Chỉ số đề xuất:** số yêu cầu nội bộ phải hỏi lại vì thiếu hoặc không xác định được vị trí ở lần kiểm tra đầu của điều phối viên, chia tổng yêu cầu nội bộ được kiểm tra lần đầu trong cùng kỳ thử nghiệm. Ghi lý do hỏi lại ngay tại lần kiểm tra đầu, một yêu cầu chỉ tính một lần dù hỏi nhiều tin. Đây là định nghĩa đề xuất; cần đo nền theo cùng định nghĩa, không mặc định 30% hiện có đã bao phủ trường hợp vị trí không rõ.
- **Điều kiện bảo vệ:** Kiểm tra vị trí có giúp tìm đúng thiết bị, không chỉ đếm ô đã điền; không thu thêm dữ liệu cá nhân không cần cho việc xác định vị trí. Nếu người gửi nhập vị trí bất kỳ để qua bước bắt buộc, tỷ lệ điền trường đẹp hơn mà công việc vẫn chưa tốt hơn.
- **Phân loại và kiểm chứng:** “Cần chatbot” là giả thuyết giải pháp; “giảm 50% thời gian sửa” là kỳ vọng chưa có bằng chứng, không phải số liệu nền hay cam kết được chấp nhận. Có thể thử mẫu tiếp nhận với nhóm người dùng, ghi nhận độ đủ dùng của vị trí, tỷ lệ hỏi lại và thời gian theo định nghĩa thống nhất trước khi quyết định có cần chatbot.

### Bài 4

**Bối cảnh mẫu:** Khi chuẩn bị một chiến dịch đã có ngày bắt đầu, nhân viên marketing cần bàn giao yêu cầu banner cho thiết kế. Họ có thông tin chiến dịch nhưng hiện gửi qua tin nhắn nên có thể bỏ sót kích thước hoặc ngày cần nhận. Luồng tiếp nhận kết thúc khi điều phối viên nhận được thông tin đủ để đánh giá và phân công, hoặc yêu cầu đã được trả lại với phần cần bổ sung rõ ràng. Cần xác nhận bước duyệt của trưởng nhóm diễn ra trước hay sau khi gửi; không tự cam kết quy trình phê duyệt chưa có dữ kiện.

**Bảng ranh giới tại thời điểm phân tích:**

| Nhóm | Nội dung từ dữ kiện | Việc cần xác nhận |
|---|---|---|
| Trong phạm vi đề xuất | Tiếp nhận yêu cầu banner tĩnh từ marketing nội bộ, giúp bàn giao thông tin đủ dùng | Người có thẩm quyền còn phải chấp thuận lát cắt và định nghĩa đủ thông tin; đây chưa phải phạm vi đã phê duyệt |
| Ngoài phạm vi đã quyết định | Chưa có danh sách loại trừ được xác nhận trong đề bài | Không được tự chuyển video hoặc đối tác vào nhóm đã loại; đề xuất xử lý chúng phải ghi rõ là đề xuất |
| Chưa quyết định | Video, yêu cầu đối tác, quy tắc duyệt, kích thước hợp lệ, ngày cần nhận quá gần và vai trò của AI | Gắn người quyết định cùng mốc cần làm rõ; nếu ảnh hưởng hành vi tiếp nhận thì phải giải quyết trước cam kết tương ứng |

- Có thể chọn **nhân viên marketing gửi yêu cầu** làm trọng tâm cho luồng tiếp nhận. Trưởng nhóm marketing là người duyệt; điều phối viên là người nhận bàn giao và cần tham gia xác định đầu vào đủ dùng. Nếu chọn điều phối viên làm trọng tâm, phải đổi công việc và bối cảnh cho nhất quán, không trộn hai luồng vào một mô tả mơ hồ.
- Kết quả có thể là “người gửi bàn giao yêu cầu banner đủ thông tin để điều phối viên đánh giá và phân công, giảm việc phải hỏi lại vì thiếu kích thước hoặc ngày cần nhận”. Cần xác nhận liệu chỉ hai thông tin đó đã đủ cho việc phân công chưa.
- Tỷ lệ thiếu ít nhất một trong hai trường trong mẫu thử là **6/15 = 40%**. Không cộng riêng số lần thiếu từng trường vì một yêu cầu có thể thiếu cả hai; cũng không suy ra 40% cho toàn bộ tổ chức từ mẫu nhỏ này.
- Có thể theo dõi tỷ lệ yêu cầu phải hỏi lại do thiếu thông tin bắt buộc, với định nghĩa thống nhất về “phải hỏi lại”, nhóm yêu cầu được tính và thời điểm ghi nhận. Chưa có căn cứ để hứa giảm một nửa thời gian xử lý.
- Phạm vi đang **đề xuất** chỉ bao gồm banner tĩnh nội bộ. Quy tắc phê duyệt, định nghĩa kích thước hợp lệ và cách xử lý ngày cần nhận quá gần vẫn cần được làm rõ. Video và yêu cầu đối tác là các điểm chưa quyết định theo dữ kiện, chưa được tự coi là đã bị loại vĩnh viễn.
- AI tạo banner có thể được ghi nhận là một ý tưởng giải pháp riêng. Cần làm rõ nó giải quyết trở ngại nào trước khi đưa vào phạm vi tiếp nhận. Chưa có bằng chứng đủ để coi đây là yêu cầu bắt buộc của phiên bản đầu.

Hai câu hỏi chặn có thể ghi cụ thể: (1) Kích thước được chấp nhận theo định dạng và đơn vị nào, ai xác nhận đủ để phân công? (2) Với ngày cần nhận quá gần, ai có quyền nhận hoặc thương lượng lại và người gửi nhận phản hồi gì? Chúng quyết định hành vi tiếp nhận, không thể thay bằng câu “kiểm tra hợp lệ” chung chung.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chức danh hoặc nhân khẩu học chưa đủ để xác định một nhóm người dùng hữu ích cho yêu cầu?
2. Tác nhân khởi phát và điểm kết thúc giúp kiểm soát phạm vi khác nhau như thế nào?
3. Tiêu chí chấp nhận đều đạt có đủ để kết luận kết quả người dùng đã tốt hơn không? Vì sao?
4. “Ngoài phạm vi” khác “chưa quyết định” ở điểm nào, và khi nào câu hỏi mở trở thành câu hỏi chặn?
5. Điều gì có thể sai nếu dùng thời điểm hệ thống nhận dữ liệu thay cho thời điểm sự kiện mà không nói rõ?
6. Khi bằng chứng mới cho thấy lát cắt hiện tại không đủ để hoàn thành công việc, nên giữ phạm vi để chống mở rộng hay xử lý thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cùng chức danh vẫn có thể làm công việc, có quyền và điều kiện sử dụng khác nhau. Cần mô tả các khác biệt có thể đổi quyết định sản phẩm; tuổi hoặc nơi sống chỉ thêm khi chúng thực sự ảnh hưởng nhu cầu hay cách dùng.
2. Tác nhân khởi phát cho biết vì sao và khi nào nhu cầu phát sinh; điểm kết thúc xác định lúc phiên bản đã hoàn thành trách nhiệm hoặc bàn giao tiếp. Có cả hai giúp tránh chỉ xây một bước giữa luồng mà người dùng vẫn mắc kẹt.
3. Chưa đủ. Tiêu chí chấp nhận kiểm tra hành vi đã đặc tả; kết quả cần quan sát việc sử dụng, thước đo và điều kiện bảo vệ. Người dùng ít khi có mã đơn thì luồng tra cứu có thể đúng đặc tả nhưng mang lại ít giá trị.
4. Ngoài phạm vi là lựa chọn đã quyết định cho một đơn vị phạm vi, còn chưa quyết định là thông tin hoặc lựa chọn còn thiếu. Một câu hỏi trở thành chặn khi câu trả lời có thể đổi hành vi cần cam kết hoặc tính an toàn, như định nghĩa dữ liệu cũ; cần giao người phụ trách và mốc trả lời.
5. Một sự kiện cũ vừa được nhận có thể bị trình bày như vừa xảy ra. Nhân viên sẽ đánh giá sai độ mới và trả lời thiếu căn cứ; vì thế phải định nghĩa rõ ý nghĩa thời điểm, kể cả khi có cả hai trường.
6. Điều chỉnh có chủ đích theo bằng chứng, không giữ một ranh giới sai và cũng không âm thầm thêm việc. Ghi thay đổi, lý do, tác động phải bỏ hoặc hoãn, rồi cập nhật mô tả, backlog và cách đánh giá cùng nhau để giữ một phiên bản thống nhất.

</details>

## Checklist nghiệm thu

- [ ] Chỉ ra người dùng trực tiếp bằng công việc và quyền hạn, phân biệt với người duyệt, người mua hoặc người chịu ảnh hưởng.
- [ ] Mô tả có tác nhân khởi phát, thông tin đầu vào, điều kiện sử dụng và điểm kết thúc hoặc bàn giao nhận biết được.
- [ ] Kết quả mô tả thay đổi khi hoàn thành công việc, không chỉ tên màn hình, tính năng hoặc công nghệ.
- [ ] Mọi số liệu nền có nguồn và giới hạn mẫu; dữ liệu minh họa, mục tiêu đề xuất và điều chưa đo được gắn nhãn riêng.
- [ ] Định nghĩa thước đo có đơn vị, thời điểm bắt đầu/kết thúc hoặc tử số/mẫu số, nhóm được tính và điều kiện so sánh.
- [ ] Có điều kiện bảo vệ tính đúng, quyền truy cập và dữ liệu cần thiết; không chấp nhận nhanh hơn bằng cách bỏ chúng.
- [ ] Bảng phạm vi tách rõ trong phạm vi, ngoài phạm vi và chưa quyết định, gắn với đúng thử nghiệm hoặc đợt ra mắt.
- [ ] Ngoại lệ thiếu dữ liệu, lỗi nguồn, dữ liệu cũ hoặc không có quyền đều có phản hồi và đường tiếp tục, không tự suy đoán hoặc lộ dữ liệu ngoài quyền.
- [ ] Câu hỏi chặn có người chịu trách nhiệm, mốc quyết định và phép kiểm tra trước khi cam kết hành vi liên quan.
- [ ] Mỗi mục backlog còn liên kết tới người dùng và kết quả; lát cắt ra mắt đi hết công việc và thay đổi phạm vi được cập nhật đồng bộ trong tài liệu liên quan.

## Tóm tắt

Một yêu cầu tốt cho biết người dùng nào cần được hỗ trợ, nhu cầu xuất hiện trong bối cảnh nào, kết quả nào được xem là có giá trị và phiên bản nhận trách nhiệm đến đâu. Hãy viết rõ điều đã có bằng chứng, điều còn giả định và điều chưa quyết định.

Trước khi đưa một mô tả vào backlog để triển khai, tự hỏi:

- Người làm công việc thực tế có nhận ra tình huống của mình trong mô tả không?
- Nhóm có phân biệt được kết quả cần đạt với giải pháp đang đề xuất không?
- Có thể kiểm tra cả trường hợp thành công lẫn ranh giới thất bại không?
- Phạm vi có đủ nhỏ để kiểm chứng và đủ trọn vẹn để tạo giá trị không?
- Những câu hỏi có thể làm thay đổi cam kết đã được nêu rõ chưa?

Khi những điểm này rõ ràng, việc ưu tiên, đặc tả chi tiết, tổ chức ra mắt và dùng số liệu để điều chỉnh sản phẩm sẽ dựa trên cùng một mục tiêu thay vì các cách hiểu riêng lẻ.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — Learning about users and their needs](https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs). Tra cứu cách nghiên cứu, mô tả và kiểm chứng nhu cầu từ góc nhìn người dùng, phân biệt vấn đề với giải pháp và nối nhu cầu với user story.
2. [GOV.UK Service Manual — Writing user stories](https://www.gov.uk/service-manual/agile-delivery/writing-user-stories). Tra cứu thành phần người dùng, nhu cầu, mục đích và tiêu chí chấp nhận để chuyển mô tả tổng thể thành các phần việc có thể thảo luận, kiểm tra.
3. [The 2020 Scrum Guide — Product Backlog và Product Goal](https://scrumguides.org/scrum-guide.html#product-backlog). Tra cứu vai trò mục tiêu sản phẩm, tính minh bạch và việc làm rõ dần các mục backlog; hướng dẫn này không bắt buộc mọi mục phải theo một mẫu user story duy nhất.
