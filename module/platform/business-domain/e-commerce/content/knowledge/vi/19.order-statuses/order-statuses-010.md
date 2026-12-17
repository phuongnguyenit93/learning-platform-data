# Nhận diện tổ hợp trạng thái mâu thuẫn như đã hủy nhưng vẫn đang giao

> **Trọng tâm bài học:** Phân loại tổ hợp trạng thái bằng phạm vi dòng, phần số lượng, cam kết, bằng chứng thực tế và nghĩa vụ tiền đang mở. **Nguyên tắc cốt lõi:** Không xóa một sự thật để làm hai nhãn hết trái nhau; chỉ chặn đúng tác động chưa hợp lệ và giải quyết ngoại lệ bằng bằng chứng cùng trách nhiệm rõ ràng.

## Mục tiêu học tập

- Phân biệt tổ hợp hợp lệ do khác trục hoặc phạm vi với bản chiếu chậm, thiếu bằng chứng và xung đột cam kết–thực tế.
- Xác định đúng đơn, dòng, phần số lượng, kiện, phiên bản và thời điểm trước khi kết luận hai trạng thái mâu thuẫn.
- Kiểm chứng các bất biến lượng, giữ tồn, quyền hoàn và nguồn thu để phát hiện tác động vượt quyền hoặc bị tính lặp.
- Thiết kế hồ sơ ngoại lệ có bằng chứng, phạm vi chặn, người chịu trách nhiệm và điều kiện kết thúc riêng cho hàng và tiền.
- Viết tiêu chí nghiệm thu cho hủy cạnh tranh bàn giao, thông báo cũ, hoàn chưa rõ và khoản thu muộn sau tranh chấp sản phẩm cuối.

## 1. Vì sao một tổ hợp nhãn chưa đủ để kết luận có lỗi?

Nhân viên thấy đơn có hai nhãn **Đã hủy** và **Đang giao**, rồi yêu cầu lập trình viên “không cho lưu hai trạng thái này cùng lúc”. Cách sửa đó có thể che mất vấn đề thay vì giải quyết nó. Một dòng đã hủy còn dòng khác đang giao là tình huống bình thường của hủy một phần. Một yêu cầu hủy đang chờ cũng có thể tồn tại khi kiện vẫn di chuyển. Ngược lại, cùng một đơn vị hàng đã được chấp thuận hủy nhưng thực tế vẫn rời kho là một ngoại lệ cần xử lý, không được xóa bằng cách bỏ một trong hai sự thật.

Bài học này tập trung vào **nhận diện, giải thích và đặc tả cách xử lý tổ hợp trạng thái mâu thuẫn** trong thương mại điện tử. Mục tiêu không phải tìm một nhãn duy nhất “đúng nhất”, mà là trả lời được:

- Hai trạng thái đang nói về cùng đối tượng và cùng phần số lượng không?
- Chúng mô tả yêu cầu, quyết định, việc đã thực hiện hay kết quả giao dịch?
- Chúng có cùng mốc hiệu lực và cùng phiên bản cam kết không?
- Có bất biến nghiệp vụ nào thực sự bị vi phạm không?
- Nếu thực tế đã trái cam kết, phải giữ bằng chứng nào và giải quyết nghĩa vụ nào?

Một nguyên tắc quan trọng là **không coi dữ liệu gọn gàng hơn là dữ liệu đúng hơn**. Xóa sự kiện đã giao để hợp thức hóa nhãn hủy có thể làm mất dấu hàng. Đổi khoản hoàn đang chờ thành thất bại chỉ để hết cảnh báo có thể khiến hoàn hai lần. Đổi giá trị đơn về số mong muốn có thể phá quyền lợi đã chốt của khách.

Các mã đơn, số tiền, chính sách và mốc trong bài là dữ liệu giả định dùng để phân tích. Chúng không đại diện cho quy tắc bắt buộc của một nền tảng hay một nhà bán cụ thể.

## 2. Tách bốn trục và ba lớp ý nghĩa trước khi đối chiếu

### 2.1. Bốn trục trạng thái của đơn hàng

Một đơn không có một sự thật duy nhất. Ít nhất cần phân biệt các trục sau để không áp dụng nhầm quy tắc.

| Trục | Câu hỏi nghiệp vụ | Ví dụ trạng thái hoặc chỉ tiêu | Điều không được suy ra chỉ từ trục này |
| :--- | :--- | :--- | :--- |
| Thương mại | Nhà bán còn cam kết cung cấp phần nào? | Mới, đã xác nhận, hủy một phần, đã hủy toàn bộ | Đã trả tiền, đã thu hồi được kiện |
| Thanh toán | Đã thu, đang xử lý, phải hoàn và đã hoàn bao nhiêu? | Chưa thu, thu đủ, hoàn một phần đang chờ | Đã giao hàng hoặc đã nhận hàng trả |
| Thực hiện | Phần hàng nào đang ở đâu, đã làm đến bước nào? | Đang chuẩn bị, bàn giao, đang giao, giao thành công | Yêu cầu hủy đã được chấp nhận hoặc khách được hoàn bao nhiêu |
| Hậu mãi | Quyền trả, việc nhận hàng và nghĩa vụ xử lý đang ra sao? | Chờ duyệt trả, đang lấy trả, đã nhận, đang xử lý hoàn | Hàng đã đủ điều kiện bán lại hoặc tiền đã về khách |

“Hủy” trong trục thương mại không đồng nghĩa với “hoàn thành công” trong trục tiền. “Đã nhận hàng trả” trong trục hậu mãi không phủ nhận sự kiện giao thành công trước đó. “Giao thất bại” không có nghĩa đã hoàn tiền, cũng không mặc nhiên xóa nghĩa vụ giao lại.

### 2.2. Ba lớp cần giữ khác nhau

| Lớp | Ví dụ | Giá trị làm bằng chứng | Rủi ro khi gộp |
| :--- | :--- | :--- | :--- |
| Yêu cầu hoặc ý định | Khách bấm hủy A-U2 | Có người muốn hủy trong phạm vi xác định | Hiển thị “đã hủy” khi chưa kiểm tra khả năng |
| Quyết định nghiệp vụ | Nhà bán chấp thuận hủy A-U2 | Cam kết hủy có hiệu lực theo chính sách | Coi quyết định như bằng chứng hàng đã bị chặn ở mọi đối tác |
| Sự kiện thực hiện hoặc kết quả | Kiện chứa A-U2 thực tế rời kho | Sự thật vật lý hoặc tài chính đã được xác minh | Bỏ sự kiện vì nó không hợp với nhãn đang hiển thị |

Một dòng `cancel_status = ACCEPTED` và một sự kiện bàn giao thực tế không nên bị trộn vào một trường rồi chọn giá trị ghi sau. Khi cả hai có hiệu lực cho cùng đơn vị, hệ thống cần mô tả được **cam kết đang bị vi phạm**, kèm hồ sơ giải quyết ngoại lệ.

### 2.3. Tên trạng thái không phải hợp đồng ý nghĩa

Hai nhà bán có thể cùng dùng nhãn “Đã hoàn tất” nhưng cửa hoàn tất khác nhau. Một nơi chỉ đóng cam kết giao; nơi khác yêu cầu mọi khoản hoàn do hủy đã thành công. Tương tự, “Đang giao” có thể là đã tạo vận đơn, đã bàn giao thực tế hoặc đã tới chặng cuối.

Trước khi lập bảng tổ hợp cấm, BA phải yêu cầu định nghĩa:

1. Nhãn áp dụng cho đối tượng nào.
2. Sự kiện hoặc quyết định nào làm nhãn có hiệu lực.
3. Điều kiện để chuyển vào và ra.
4. Nguồn xác nhận và bằng chứng cần giữ.
5. Số lượng, giá trị tiền và phạm vi được nhãn bao phủ.
6. Mức độ chắc chắn: tạm tính, đã xác nhận hay đang tranh chấp dữ liệu.

Nếu “Đang giao” chỉ là nhãn tổng hợp từ một kiện của phần không hủy, không thể dùng nó để kết luận toàn bộ đơn đã hủy vẫn được giao.

## 3. Chuẩn hóa đơn vị đối chiếu: đối tượng, lượng, phiên bản và thời điểm

### 3.1. Đối chiếu đúng hạt dữ liệu

Một tổ hợp phải được xét ít nhất theo bộ khóa nghiệp vụ:

```text
đơn hàng
+ dòng gốc
+ phần số lượng hoặc đơn vị quyền lợi
+ nhóm thực hiện / kiện nếu có
+ phiên bản cam kết liên quan
+ mốc hiệu lực được hỏi
```

Không nhất thiết mọi sản phẩm vật lý đều có số sê-ri. Với hàng đồng nhất, có thể dùng phân bổ số lượng và quy tắc gán nguồn ổn định. Nhưng nếu hệ thống không chỉ ra phần nào đã hủy, phần nào đã bàn giao thì không đủ căn cứ để kết luận hai nhãn liên quan đến cùng một phần.

Ví dụ dòng L-A có ba áo: một chiếc hủy, hai chiếc đang giao. Cặp nhãn **Hủy một phần / Đang giao** là hợp lệ ở cấp dòng. Chỉ có mâu thuẫn nếu phân bổ giao đã sử dụng cả chiếc đã hủy mà không có một quyết định điều chỉnh được chấp thuận hoặc một ngoại lệ được nhận diện.

### 3.2. Phân biệt các mốc thời gian

| Mốc | Câu hỏi nó trả lời | Ví dụ |
| :--- | :--- | :--- |
| Phát sinh thực tế | Việc xảy ra khi nào? | Kiện rời kho lúc 09:02 |
| Quyết định hiệu lực | Cam kết được chấp nhận khi nào? | Chấp thuận hủy lúc 09:03 |
| Ghi nhận tại hệ thống | Hệ thống biết việc đó khi nào? | Nhận thông báo bàn giao lúc 09:05 |
| Bản chiếu cập nhật | Màn hình hoặc báo cáo phản ánh đến đâu? | Màn hình cập nhật lúc 09:06 |

Thứ tự nhận không luôn là thứ tự nghiệp vụ. Sự kiện nhận lúc 09:05 có thể chứng minh việc đã xảy ra trước quyết định lúc 09:03. Tuy nhiên, không được tin vô điều kiện mọi dấu thời gian từ bên ngoài. Cần xác minh nguồn, tham chiếu kiện, ý nghĩa mốc và khả năng đó là thông báo trùng hoặc đính chính.

Một quy tắc quan trọng khác: **sự kiện đến muộn không tự viết lại cam kết đã thông báo cho khách**. Nếu nhà bán đã chấp thuận hủy dựa trên dữ liệu chưa đủ, việc nhận bằng chứng bàn giao sau đó cần mở ngoại lệ thực hiện và giải quyết cam kết, không lặng lẽ đổi khách từ “đã hủy” sang “phải nhận và trả tiền”.

### 3.3. Phiên bản tổng hợp phải đủ mới và nhất quán

Hai ô trên màn hình có thể được tính từ hai phiên bản khác nhau: nhãn thương mại đã đọc quyết định hủy v8, còn nhãn thực hiện vẫn là bản chiếu v6. Đây có thể là chậm cập nhật, chưa chắc là mâu thuẫn thật.

Đặc tả nên cho biết mỗi bản tổng hợp được tạo từ những quyết định và sự kiện nào, hoặc ít nhất có mốc bao phủ đủ để so sánh. Không yêu cầu người vận hành phải đọc chi tiết kỹ thuật; giao diện có thể hiển thị “Đang cập nhật tình trạng giao hàng” và cho người có quyền xem bằng chứng nguồn.

Nếu chưa có căn cứ xác định cùng phạm vi hoặc cùng phiên bản, kết luận đúng là **chưa đủ bằng chứng**, không phải “hợp lệ” và cũng không phải “chắc chắn gian lận”.

## 4. Phân loại tổ hợp: hợp lệ, trễ, thiếu bằng chứng hay vi phạm thật

Một hệ thống chỉ có hai kết quả `OK` và `ERROR` thường buộc người vận hành chọn sai. Bảng phân loại sau tạo cơ sở cho hành động phù hợp.

| Loại | Dấu hiệu | Kết luận | Hành động nghiệp vụ |
| :--- | :--- | :--- | :--- |
| Hợp lệ do khác phạm vi | Dòng A hủy, dòng B đang giao | Không mâu thuẫn | Hiển thị đúng “hủy một phần”; giữ chi tiết từng dòng |
| Hợp lệ do khác trục | Đã hủy toàn bộ nhưng hoàn tiền đang chờ | Có thể hợp lệ theo chính sách | Giữ nghĩa vụ hoàn và theo dõi; không nói tiền đã về |
| Hợp lệ do khác giai đoạn | Đã giao trước đây, hiện đang trả | Không mâu thuẫn | Giữ lịch sử giao và hồ sơ trả liên kết |
| Sai nhãn hoặc sai tổng hợp | Còn lượng giao hiệu lực nhưng đầu đơn ghi hủy toàn bộ | Mâu thuẫn dữ liệu tổng hợp | Sửa quy tắc tổng hợp từ dữ liệu nguồn đã xác minh |
| Chậm hoặc lệch phiên bản | Hai bản chiếu chưa bao phủ cùng sự kiện | Chưa kết luận vi phạm thực tế | Đánh dấu đang cập nhật, đối chiếu và cập nhật lại |
| Thiếu bằng chứng | Có mã giao nhưng chưa biết kiện chứa đơn vị nào | Chưa đủ căn cứ | Chặn kết luận và hành động nhạy cảm; giao người xác minh |
| Vi phạm logic có thể ngăn | Gán bàn giao mới vào phần đã hủy hiệu lực | Thao tác dự kiến không hợp lệ | Từ chối thao tác mới, trả lý do và phạm vi |
| Ngoại lệ thực tế đã xảy ra | Phần đã hủy vẫn thực sự rời kho | Xung đột cam kết–thực tế | Giữ cả hai bằng chứng, mở hồ sơ xử lý và bảo vệ tiền/quyền |
| Vi phạm tiền hoặc lượng | Hoàn vượt quyền, tổng phân bổ giao vượt lượng | Sai lệch cần cô lập | Chặn tác động tăng thêm; đối soát nguồn và xử lý điều chỉnh có kiểm soát |

Phân loại có thể thay đổi khi có bằng chứng mới. Một thông báo “đang giao” ban đầu là thiếu căn cứ, sau xác minh có thể trở thành thông báo tạo nhãn chứ chưa bàn giao; cũng có thể trở thành ngoại lệ vật lý thật. Lịch sử kết luận cần cho thấy đã biết gì ở từng thời điểm và vì sao đổi kết luận.

Không dùng thời gian chờ như bằng chứng thay thế. Hết năm phút không tự biến khoản hoàn chưa rõ kết quả thành thất bại. Hết một giờ không tự chứng minh kiện không rời kho. Thời gian chỉ kích hoạt việc kiểm tra hoặc nâng mức xử lý theo chính sách đã định.

## 5. Xây dựng các bất biến theo phạm vi thay vì một danh sách nhãn cấm

### 5.1. Bất biến lượng ở thời điểm cam kết

Với một dòng có `Q_chap_nhan` đơn vị và chính sách không cho hủy sau bàn giao, có thể dùng:

```text
Q_cam_ket_con_lai = Q_chap_nhan - Q_huy_hieu_luc
0 <= Q_huy_hieu_luc <= Q_chap_nhan
0 <= Q_giao_moi_duoc_phep <= Q_cam_ket_con_lai - Q_da_phan_bo_thuc_hien_hieu_luc
```

Cần nói rõ `Q_da_phan_bo_thuc_hien_hieu_luc` bao gồm gì: chuẩn bị, chờ bàn giao hay đã bàn giao; các phần không được đếm trùng. Công thức không thể dùng nếu các đại lượng chồng lấn hoặc không cùng phiên bản.

Ở cấp đơn vị quyền lợi, một thao tác **mới** không được vừa chốt hủy trước giao vừa chốt bàn giao cho cùng phần dưới cùng một phiên bản quyết định. Khi cạnh tranh, chỉ một quyết định được cấp quyền trong luồng bình thường; bên còn lại nhận kết quả đã thay đổi điều kiện.

Nếu đã phát hiện hàng thực tế rời kho trái điều kiện, không ép dữ liệu thực tế vào công thức bằng cách xóa hàng đã giao. Phương trình phân biệt hai lớp:

- **Lượng được phép thực hiện** theo cam kết hiện hành.
- **Lượng thực tế đã thực hiện** theo bằng chứng.

Chênh lệch giữa chúng là đối tượng xử lý ngoại lệ. Hệ thống có thể tiếp nhận bằng chứng thực tế để không mất dấu hàng, đồng thời không cấp thêm quyền giao hoặc thu tiền.

### 5.2. Bất biến tiền và quyền lợi

Đối với từng khoản thu gốc và từng quyền hoàn:

```text
hoàn đã thành công + hoàn đang chiếm hạn mức <= trần hoàn hợp lệ của khoản thu gốc

hoàn thành công cho quyền R + phần đang chiếm quyền R <= tổng giá trị được duyệt còn hiệu lực của quyền R
```

Trong công thức trên, vế phải là trần tổng, chưa trừ phần hoàn thành công đã xuất hiện ở vế trái. Trần khoản thu căn cứ vào khoản thu thật và các ràng buộc nguồn tiền đã xác định; trần quyền hoàn là tổng được phê duyệt, không phải số dư còn lại sau khi đã hoàn. Khi dùng cách biểu diễn số dư còn lại đã trừ lịch sử, chỉ so phần chiếm hạn mức mới với số dư đó. Không trừ khoản hoàn thành công hai lần hoặc trộn hai cách.

Các bất biến giúp phát hiện “đã hủy nhưng còn thu thêm tự động” trong chính sách không cho thu thêm phần đã hủy. Nhưng **đã hủy / đã thu tiền** không nhất thiết mâu thuẫn: tiền có thể đã thu trước khi hủy và đang chờ hoàn. Cần kiểm tra thời điểm, số tiền, quyền hoàn và kết quả giao dịch.

Không tính tiền hoàn theo giá danh mục hôm nay. Khi một chiếc áo đã hưởng phần giảm riêng, giá trị hủy hoặc trả phải theo tiền thực trả và chính sách áp dụng cho đơn. Một nhãn sai không trao quyền tính lại ưu đãi của mọi dòng.

### 5.3. Bất biến giữ chỗ và trả hàng

- Tổng lượng giữ hiệu lực của các đơn không được vượt lượng dành bán trong cùng phạm vi tồn và cùng cơ chế cấp quyền.
- Hủy đã có hiệu lực giải phóng đúng phần giữ có thể giải phóng, không tăng tồn hai lần khi thông báo hủy gửi lại.
- Xác nhận giao và xác nhận nhận trả là các sự thật nối tiếp, không ghi đè nhau.
- Tổng lượng trả đã dùng hoặc đang dành không vượt lượng đủ quyền trả còn lại.
- Hàng nhận trả chưa kiểm tra không tự tăng tồn bán được; phải tách nhận vật lý, kết quả chất lượng và nhập khả dụng.

Ví dụ một chiếc cuối đã được giữ cho đơn O-A, O-B nhận thông báo thu muộn dù không giữ được. Nhãn “đã thanh toán” của O-B không cấp quyền cho hệ thống tự lấy phần giữ của O-A. Cần xử lý ngoại lệ tiền của O-B theo cam kết và chính sách, không sửa tồn để làm màn hình trông hợp lệ.

### 5.4. Bất biến tổng hợp

Nhãn tổng đơn phải được suy từ phần lượng và nghĩa vụ liên quan, không lấy trạng thái của dòng được cập nhật cuối.

| Nhãn dự kiến | Điều kiện phải khai báo | Kiểm tra mâu thuẫn điển hình |
| :--- | :--- | :--- |
| Hủy toàn bộ | Mọi phần cam kết bị hủy hợp lệ; các ngoại lệ thực hiện được thể hiện riêng | Còn phần cung cấp bình thường nhưng vẫn ghi hủy toàn bộ |
| Giao một phần | Có lượng giao thành công và còn lượng chưa kết thúc thực hiện | Lượng “còn phải giao” tính cả phần đã hủy |
| Giao đủ | Phần cam kết phải giao đã giao đủ theo chính sách | Lấy tổng đã giao của hai kiện trùng làm đủ lượng |
| Kết thúc xử lý | Cửa kết thúc đã định và không còn nghĩa vụ thuộc cửa đó | Còn hoàn do hủy đang chờ nhưng cửa kết thúc yêu cầu hoàn xong |

Một nhà bán vẫn có thể coi cam kết thương mại đã đóng trong khi hậu mãi còn mở. Khi đó nhãn tổng phải nói rõ lớp nghĩa; không dùng chữ “mọi việc đã xong” nếu còn nghĩa vụ mà khách cần biết.

## 6. Ma trận các cặp trạng thái dễ bị hiểu nhầm

Bảng này là mẫu phân tích, không phải danh sách cấm áp dụng nguyên xi cho mọi nhà bán.

| Tổ hợp nhìn thấy | Câu hỏi cần kiểm tra | Khi có thể hợp lệ | Khi là vấn đề cần xử lý |
| :--- | :--- | :--- | :--- |
| Đã hủy / Đang giao | Hủy yêu cầu hay hủy được chấp thuận? Cùng dòng, lượng, kiện không? | Hủy một phần khác; hoặc yêu cầu chưa được chấp nhận | Phần hủy hiệu lực vẫn được cấp giao mới hoặc thực tế đi trái cam kết |
| Đã hủy / Đã thanh toán | Tiền thu trước hay sau hủy? Có nghĩa vụ hoàn không? | Thu trước, hoàn đang xử lý có hạn mức và người phụ trách | Thu thêm trái cam kết, mất quyền hoàn hoặc báo đã hoàn khi chưa có kết quả |
| Đã giao / Đang trả | Đây là lịch sử giao hay trạng thái hiện hành của hồ sơ trả? | Hậu mãi của hàng từng giao | Xóa giao lịch sử hoặc tạo lại nhu cầu giao cùng phần hàng |
| Đã hoàn tiền / Đang giao | Hoàn vì giảm giá, hủy hay trả? Hoàn bao nhiêu, phạm vi nào? | Hoàn chênh lệch giá; hoàn một dòng khác | Hoàn do hủy toàn phần nhưng vẫn giao bình thường không có hồ sơ ngoại lệ |
| Giao thất bại / Đã thanh toán | Thất bại lần thử hay toàn cam kết? Trả trước hay COD? | Trả trước, đang hẹn giao lại | Tự coi COD đã thu từ thông báo thất bại hoặc đóng nghĩa vụ vô căn cứ |
| Hết thời gian thanh toán / Thu thành công | Kết quả thu thuộc lần thử nào, tiền đến lúc nào? | Một ngoại lệ thu muộn đang giải quyết | Tự phục hồi quyền giữ hàng đã cấp cho đơn khác |
| Đã hoàn tất / Chờ hoàn tiền | Cửa hoàn tất bao gồm khoản hoàn này không? | Đóng giao, hậu mãi được theo dõi riêng theo định nghĩa | Cửa hoàn tất yêu cầu hết nghĩa vụ tiền nhưng vẫn còn hoàn do hủy |
| Đã nhận trả / Đã nhập bán lại | Đã kiểm tra chất lượng và có quyết định nhập chưa? | Kiểm tra đạt, có chứng từ nhập | Chỉ nhận vật lý mà tự tăng tồn bán |
| Chưa thanh toán / Đã giao | COD, công nợ hay trả trước? | COD chưa đối soát hoặc bán công nợ được duyệt | Luồng trả trước bỏ qua cửa tiền hoặc mất liên kết khoản thu |
| Hai khoản hoàn thành công / Một yêu cầu trả | Hai giao dịch thật hay hai thông báo của một giao dịch? Có nhiều nguồn thu không? | Một quyền hoàn được chia đúng hai nguồn thu | Đếm lặp cùng giao dịch hoặc hai khoản dùng cùng quyền vượt giá trị |

Mỗi dòng ma trận nên chỉ ra **bằng chứng quyết định**, không dừng ở câu “tùy nghiệp vụ”. Ví dụ, với “chưa thanh toán / đã giao”, bằng chứng là điều khoản COD hoặc công nợ có hiệu lực, đối tượng phải thu và trạng thái thu hộ; không phải một ghi chú tự do “khách quen”.

## 7. Quy trình phát hiện và giải quyết có kiểm soát

Sơ đồ sau mô tả luồng quyết định của người phân tích và hệ thống. Kết quả “không có tác động mới” không có nghĩa xóa thông báo; vẫn cần giữ dấu vết và căn cứ phân loại. Nhánh ngoại lệ giữ được cả cam kết với khách lẫn sự thật đã xảy ra.

```mermaid
flowchart TD
    A["Phát hiện tổ hợp nhãn đáng nghi"] --> B["Xác định dòng, lượng, kiện và định nghĩa nhãn"]
    B --> C{"Đủ bằng chứng cùng phạm vi và phiên bản?"}
    C -- "Chưa" --> D["Chờ xác minh, hạn chế kết luận và thao tác nhạy cảm"]
    D --> B
    C -- "Đủ" --> E{"Khác trục hợp lệ hoặc chỉ sai bản tổng hợp?"}
    E -- "Có" --> F["Giữ nguồn đúng, làm rõ nhãn hoặc cập nhật bản chiếu"]
    E -- "Không" --> G{"Tác động trái cam kết đã thực sự xảy ra?"}
    G -- "Chưa" --> H["Từ chối thao tác mới đúng phần vi phạm"]
    G -- "Đã xảy ra" --> I["Giữ hai bằng chứng, mở ngoại lệ hàng và tiền"]
    I --> J["Chặn tác động tăng thêm, đối chiếu và giao người xử lý"]
    J --> K{"Đủ bằng chứng kết thúc hoặc chuyển tiếp nghĩa vụ?"}
    K -- "Chưa" --> J
    K -- "Đủ" --> L["Đóng đúng phạm vi, giữ lịch sử và kiểm tra chống lặp"]
```

### 7.1. Bước 1: Định danh tổ hợp đáng nghi

Ghi nhận mã đơn, dòng, lượng, kiện, hai nhãn, nguồn xuất hiện, mốc xem và câu hỏi cần trả lời. Không gộp nhiều đơn chỉ vì có cùng chữ “hủy”. Một mã ngoại lệ nên liên kết được với phạm vi gây nghi ngờ và tránh tạo thêm hồ sơ khi cùng bằng chứng được nhận lại.

### 7.2. Bước 2: Kiểm tra ngữ nghĩa và phạm vi giao nhau

Lấy định nghĩa nhãn, quyết định hủy và phân bổ thực hiện. Nếu hai phạm vi không giao nhau, đây là nhu cầu hiển thị hoặc tổng hợp, không phải thao tác giao trái hủy. Nếu chưa biết thành phần kiện, dừng kết luận và yêu cầu đối chiếu chứng từ.

Với lượng thay vì đơn vị riêng, cần kiểm tra mức giao nhau có thể chứng minh. Không tự chọn một cách gán thuận tiện để che sai lệch; quy tắc gán phải ổn định và phù hợp chứng từ nguồn.

### 7.3. Bước 3: Đối chiếu bằng chứng và phiên bản

Phân biệt sự kiện tạo nhãn vận đơn với bàn giao vật lý. Kiểm tra thông báo trùng, tham chiếu đã dùng, phiên bản cũ và đính chính có căn cứ. Kiểm tra bản chiếu đang đọc đã bao phủ các quyết định hiệu lực hay chưa.

Một thông báo cũ “đang giao” không được làm lùi hàng đã giao thành công. Nhưng một bằng chứng mới chứng minh lần “giao thành công” trước đó là ghi nhầm cần có luồng đính chính, không bị loại chỉ vì thời điểm phát sinh cũ hơn.

### 7.4. Bước 4: Chặn tác động làm tăng thiệt hại

Nếu đủ căn cứ có xung đột, tạm ngăn đúng thao tác nhạy cảm trong phạm vi liên quan, chẳng hạn:

- Không tạo thêm lệnh xuất hoặc nhãn thay thế cho phần đã hủy.
- Không thu thêm tiền chỉ vì nhận sự kiện giao.
- Không lập một khoản hoàn mới khi kết quả cũ còn chưa rõ.
- Không giải phóng hoặc tăng tồn thêm lần nữa.

Không khóa toàn bộ tài khoản khách hoặc mọi dòng không liên quan nếu chưa có lý do. Chặn phải có phạm vi, điều kiện gỡ, người xử lý và tác động được mô tả; nếu không, cảnh báo dễ biến thành một trạng thái treo vô thời hạn.

### 7.5. Bước 5: Chọn phương án theo sự thật đã xác minh

| Kết quả xác minh | Cách xử lý phù hợp | Điều không được làm |
| :--- | :--- | :--- |
| Nhãn tổng hợp sai, dữ liệu nguồn đúng | Tính lại bản tổng hợp; kiểm tra ảnh hưởng màn hình và báo cáo | Sửa dữ liệu nguồn đúng để khớp nhãn sai |
| Thông báo chỉ là tạo vận đơn | Giữ đúng nghĩa tạo nhãn; xác minh nhãn ngừng dùng nếu đã hủy | Ghi là đã giao vật lý chỉ từ mã vận đơn |
| Thông báo trùng hoặc cũ | Ghi nhận đã nhận nhưng không phát sinh tác động lặp | Cộng thêm giao, thu, hoàn hoặc giải phóng giữ |
| Hàng thực tế đi trái cam kết hủy | Mở việc dừng/thu hồi theo khả năng, giữ cam kết và nghĩa vụ tiền; cập nhật khách qua luồng được phép | Xóa hủy đã thông báo hoặc tự buộc khách nhận hàng |
| Chưa biết tiền hoàn thành công hay chưa | Đối chiếu giao dịch cũ; giữ hạn mức cần thiết | Đánh thất bại tùy ý và tạo giao dịch mới |
| Sai phân bổ tiền hoặc lượng | Lập điều chỉnh có căn cứ, liên kết trước–sau, kiểm tra lại tổng | Sửa tay số tổng mà không thay phần phân bổ liên quan |

### 7.6. Bước 6: Đóng ngoại lệ bằng tiêu chí rõ ràng

“Đã xem” không phải kết thúc xử lý. Một ngoại lệ chỉ nên đóng khi:

1. Nguyên nhân và phạm vi ảnh hưởng đã đủ căn cứ.
2. Cam kết còn hiệu lực đã được xác định, không mâu thuẫn với điều đã chấp thuận cho khách.
3. Hàng và tiền đã đối chiếu hoặc có hồ sơ nghĩa vụ tiếp tục chịu trách nhiệm rõ ràng.
4. Thao tác chặn được gỡ đúng phạm vi khi đủ điều kiện.
5. Bản chiếu, thông tin cho khách và lịch sử nội bộ không còn dẫn đến hành động sai.
6. Việc nhận lại cùng sự kiện không mở lại hoặc tái tạo tác động nếu không có bằng chứng mới.

Nếu đóng một hồ sơ kỹ thuật nhưng vẫn còn khoản hoàn đang chờ, phải thể hiện rõ nghĩa vụ nằm ở hồ sơ thanh toán nào; không dùng đóng hồ sơ để làm biến mất khoản đó.

## 8. Ví dụ hoàn chỉnh: đã chấp thuận hủy nhưng nhận bằng chứng bàn giao muộn

### 8.1. Dữ kiện và chính sách của đơn O-1010

Nhà bán chấp nhận đơn có hai dòng. Giá bên dưới đã bao gồm các thành phần cần dùng trong ca; không có khoản thuế riêng phải cộng thêm.

| Dòng | Số lượng | Đơn giá trước giảm | Giảm phân bổ | Tiền hàng thực trả | Đơn vị logic |
| :--- | ---: | ---: | ---: | ---: | :--- |
| L-A: áo | 2 | 300.000 | 60.000 cho cả dòng | 540.000 | A-U1, A-U2, mỗi đơn vị 270.000 |
| L-B: bình | 1 | 200.000 | 20.000 | 180.000 | B-U1, giá trị 180.000 |
| Phí giao toàn đơn | — | — | — | 30.000 | SHIP-1 |
| Tổng phải trả | — | — | — | 750.000 | 540.000 + 180.000 + 30.000 |

Khoản thu C-1010 đã thành công 750.000 đồng. Chính sách giả định cho ca:

- Hủy trước bàn giao được chấp nhận cho từng phần số lượng còn đủ điều kiện.
- Khi chấp thuận hủy A-U2, quyền hoàn là 270.000 đồng; không tính lại ưu đãi của phần giữ và không hoàn phí giao.
- Nếu nhà bán đã chấp thuận hủy rồi phát hiện hàng đi ngoài kiểm soát, nhà bán giữ cam kết hủy và chịu trách nhiệm xử lý hàng. Không tự thu lại 270.000 đồng hoặc phục hồi cam kết mua của khách.
- Phần không hủy A-U1 và B-U1 vẫn được thực hiện bình thường.
- Giao dịch hoàn được phát sinh một lần theo quyền hoàn, dù có nhiều lần nhận thông báo.
- Nếu bình B-U1 sau đó được chấp thuận trả đủ điều kiện, hoàn giá trị hàng thực trả 180.000 đồng; không hoàn phí giao và không tính lại ưu đãi của phần giữ trong nhánh đó.

Đây là chính sách tình huống, không suy ra rằng mọi cửa hàng buộc có cách giải quyết giống hệt.

### 8.2. Diễn biến được biết ở từng thời điểm

| Mốc | Sự thật hoặc quyết định | Hệ thống biết lúc đó | Hệ quả |
| :--- | :--- | :--- | :--- |
| 08:50 | C-1010 thu thành công 750.000 | Có bằng chứng khoản thu | Có tiền thật, không phải chỉ giữ hạn mức thẻ |
| 09:00 | Kiện P-1 chứa A-U1 và B-U1; P-2 chứa A-U2 | Biết phân bổ kiện | Mỗi đơn vị thuộc một phần thực hiện |
| 09:02 | P-2 thực tế được bàn giao do luồng kho chưa cập nhật kịp | Chưa nhận thông báo bàn giao | Thực tế đã khác dữ liệu được dùng để quyết định |
| 09:03 | Chấp thuận yêu cầu hủy X-1010 cho A-U2 theo bản kiểm tra hiện có | Đã có quyết định hủy và thông báo chấp thuận | Tạo quyền hoàn R-1010 = 270.000; cấm cấp thêm thực hiện bình thường cho A-U2 |
| 09:04 | Lệnh RF-1010 chờ kết quả | Biết hoàn đang xử lý | Chiếm hạn mức 270.000, chưa coi khách đã nhận tiền |
| 09:05 | Nhận thông báo EVT-P2-1, xác minh P-2 bàn giao thực tế lúc 09:02 | Cả hủy hiệu lực và thực tế bàn giao đều có bằng chứng | Mở ngoại lệ E-1010; không xóa một bên |
| 09:06 | Yêu cầu chặn/thu hồi P-2 được tiếp nhận, chưa có kết quả | Biết có công việc đang chờ | Không ghi “đã thu hồi”, không tăng tồn |
| 09:20 | RF-1010 thành công 270.000 | Có mã giao dịch hoàn | Thu ròng 480.000; hạn mức chờ của lệnh bằng 0 |
| Sau đó | P-1 giao thành công; P-2 được trả về kho và kiểm tra đạt | Có chứng từ giao, nhận hồi và chất lượng riêng | Hoàn thành phần giao hiệu lực; nhập lại đúng một áo từ P-2 |

Mốc 09:02 của sự kiện bàn giao chỉ được dùng sau khi đối chiếu nguồn và ý nghĩa. Không chọn mốc thuận tiện nhất giữa các hệ thống để kết luận nhân viên hoặc khách có lỗi.

### 8.3. Tổ hợp nào là mâu thuẫn?

Ở cấp đầu đơn, “hủy một phần / đang giao một phần” là đúng: A-U2 hủy, A-U1 và B-U1 vẫn đi. Tuy nhiên, với **chính A-U2**, tồn tại quyết định hủy đã được chấp thuận và bằng chứng P-2 đã rời kho. Đây là ngoại lệ cam kết–thực tế, dù bàn giao thực tế xảy ra trước nhưng được biết sau.

Hệ thống không được xử lý bằng một trong các cách sau:

- Sửa quyết định X-1010 thành “khách chưa từng được chấp thuận hủy”.
- Bỏ EVT-P2-1 để số lượng trông khớp với lượng được phép giao.
- Tạo lại một đơn mua A-U2 rồi dùng đó để thu khách.
- Coi đã gửi yêu cầu thu hồi là đã nhận lại một áo và tăng tồn bán.
- Hoàn thêm 270.000 khi nhận lại thông báo của RF-1010 hoặc gửi lại yêu cầu hủy.

Cách mô tả đúng cần có hai lớp: **cam kết A-U2 đã hủy** và **thực tế P-2 đã bàn giao, đang xử lý thu hồi**. Chúng cùng tồn tại để làm rõ việc cần giải quyết, không phải tổ hợp bình thường được phép tiếp tục xử lý tự động.

### 8.4. Bản bàn giao trạng thái và công việc

| Phạm vi | Cam kết hiện hành | Thực tế xác minh tại 09:06 | Nghĩa vụ/công việc còn lại | Tác động bị chặn |
| :--- | :--- | :--- | :--- | :--- |
| A-U1 trong P-1 | Cung cấp 1 áo, giá trị 270.000 | Đang thực hiện bình thường | Giao theo cam kết | Không phát sinh thêm chỉ vì ngoại lệ P-2 |
| B-U1 trong P-1 | Cung cấp 1 bình, giá trị 180.000 | Đang thực hiện bình thường | Giao theo cam kết | Không đổi giá hoặc ưu đãi |
| A-U2 trong P-2 | Đã hủy; quyền hoàn 270.000 | Đã bàn giao, yêu cầu thu hồi đang chờ | Theo dõi hàng; hoàn RF-1010; xác nhận nhận hồi và chất lượng khi có | Không giao mới, thu thêm hoặc hoàn trùng cho cùng quyền |
| Phí SHIP-1 | Giữ 30.000 theo chính sách ca | Chưa có thay đổi được chấp thuận | Giải thích phí cùng phần còn giao | Không nhân phí theo số kiện hoặc phí thu hồi nội bộ |
| C-1010/RF-1010 | Đã thu 750.000; hoàn đang chờ 270.000 | Chưa có kết quả hoàn cuối ở 09:06 | Đối chiếu giao dịch đã tạo | Không coi hoàn thất bại chỉ vì kiện còn đi |

Một bản ghi ngoại lệ phục vụ bàn giao có thể trình bày như sau. Đây là mô hình thông tin nghiệp vụ, không phải yêu cầu phải dùng đúng cấu trúc lưu trữ này.

```json
{
  "exception_id": "E-1010",
  "order_id": "O-1010",
  "scope": {
    "line_id": "L-A",
    "quantity": 1,
    "allocation_unit": "A-U2",
    "parcel_id": "P-2"
  },
  "classification": "CANCEL_COMMITMENT_VS_PHYSICAL_HANDOVER",
  "evidence": {
    "cancel_decision": "X-1010",
    "handover_event": "EVT-P2-1",
    "refund_entitlement": "R-1010",
    "refund_operation": "RF-1010"
  },
  "commercial_outcome": "CANCELLATION_REMAINS_ACCEPTED",
  "physical_outcome": "HANDED_OVER_RECALL_PENDING",
  "next_work": [
    "confirm_recall_result",
    "reconcile_existing_refund",
    "record_return_receipt_and_quality_if_received"
  ],
  "restrictions": [
    "no_new_fulfillment_for_A-U2",
    "no_new_customer_charge_for_A-U2",
    "no_duplicate_refund_for_R-1010"
  ],
  "resolution": "OPEN"
}
```

Không lưu số thẻ, mật khẩu hoặc toàn bộ hồ sơ cá nhân vào bản ghi ngoại lệ chỉ vì cần truy vết. Tham chiếu đúng giao dịch và quyền xem phù hợp là đủ cho phần lớn việc đối chiếu này.

### 8.5. Đối chiếu tiền và lượng cuối ca

Khi RF-1010 đã thành công:

```text
Tiền thu thành công                 = 750.000
Tiền hoàn thành công cho A-U2       = 270.000
Thu ròng                            = 480.000
Giá trị phần khách giữ               = 270.000 + 180.000 = 450.000
Phí giao không hoàn                  = 30.000
Giá trị phần giữ + phí               = 480.000
```

Đối chiếu L-A phải giữ riêng:

- Lượng chấp nhận ban đầu: 2.
- Lượng hủy theo cam kết: 1, thuộc A-U2.
- Lượng giao hiệu lực cho khách: 1, thuộc A-U1.
- Lượng bàn giao thực tế ra khỏi kho: 2, trong hai kiện khác nhau.
- Lượng nhận thu hồi do ngoại lệ: 1, thuộc P-2/A-U2.
- Lượng đủ điều kiện nhập bán lại sau kiểm tra: 1.

Không có mâu thuẫn khi giữ “đã bàn giao thực tế 2” và “cam kết giao còn 1” nếu hồ sơ chỉ rõ một phần bàn giao ngoài cam kết đã được thu hồi. Mâu thuẫn nằm ở việc để chênh lệch đó không được nhận diện hoặc vẫn cấp quyền xử lý tiếp như đơn bình thường.

### 8.6. Bốn quyết định thiết kế đáng chú ý

1. **Tách ý nghĩa chấp thuận và sự thật vật lý.** Nhờ vậy hệ thống không buộc xóa cam kết với khách hoặc làm mất dấu kiện. Hồ sơ thể hiện được cả nghĩa vụ lẫn sai lệch thực hiện.
2. **Gắn ngoại lệ đến đơn vị A-U2 và P-2.** Phần P-1 không bị khóa vô cớ; tiền và lượng không được điều chỉnh lan sang bình hoặc chiếc áo khách vẫn mua.
3. **Giữ một quyền hoàn và một lệnh đang xử lý.** Thông báo kiện đi muộn hoặc yêu cầu hủy gửi lại không tạo tiền hoàn mới. Nguồn hoàn vẫn là khoản thu C-1010 với giá trị đã chốt.
4. **Tách thu hồi, nhận kho và khả dụng bán.** Yêu cầu dừng kiện không làm hàng xuất hiện trong kho. Chỉ chứng từ thực tế và quyết định chất lượng mới cho nhập đúng phần được phép.

### 8.7. Nhánh ngoại lệ nếu thu hồi không thành công

Giả sử P-2 không dừng được và khách đã nhận cả A-U2. Theo chính sách đã công bố của ca, cam kết hủy và quyền hoàn 270.000 vẫn được giữ. Nhà bán phải tạo công việc xử lý hàng giao ngoài cam kết theo cách được khách chấp thuận nếu cần phối hợp lấy lại; không tự trừ tiền, tự đánh dấu khách đã mua lại hoặc tự chuyển A-U2 sang bán thành công.

Lúc này không đóng E-1010 chỉ vì RF-1010 đã xong. Phần tiền có thể đã giải quyết, còn phần hàng vẫn mở. Cần xác định trách nhiệm, phương án hàng và bằng chứng kết thúc riêng. Nếu sau đó khách chủ động đồng ý một giao dịch mới, đó phải là một quyết định rõ ràng có phạm vi và sự chấp thuận, không phải tác dụng phụ của thông báo vận chuyển.

## 9. Dữ liệu tối thiểu để truy ngược một tổ hợp đáng nghi

Không cần sao chép mọi trường của đơn vào một hồ sơ cảnh báo. Cần đủ dữ liệu để giải thích kết luận và thao tác tiếp theo.

| Nhóm | Thông tin cần giữ hoặc tham chiếu | Câu hỏi được giải đáp |
| :--- | :--- | :--- |
| Phạm vi | Mã đơn, dòng gốc, lượng, phân bổ, kiện | Hai trạng thái có nói về cùng phần không? |
| Định nghĩa | Trục, ý nghĩa nhãn, phiên bản quy tắc | Trạng thái này chứng minh điều gì? |
| Quyết định | Mã yêu cầu, quyết định, phiên bản nền, hiệu lực | Ai đã chấp thuận hoặc từ chối điều gì? |
| Bằng chứng | Sự kiện nguồn, tham chiếu thực hiện, thời điểm phát sinh/nhận | Thực tế gì đã được xác minh? |
| Giá trị | Giá và giảm đã chốt, phân bổ, phí, quyền hoàn | Vì sao số tiền điều chỉnh là như vậy? |
| Tác động | Lần áp dụng, lượng/tiền đã dùng, kết quả | Đã thực hiện tác động này trước đây chưa? |
| Kết luận | Loại mâu thuẫn, căn cứ, người/nhóm phụ trách | Vì sao có ngoại lệ và ai giải quyết? |
| Biện pháp | Chặn gì, việc gì tiếp theo, điều kiện gỡ | Làm sao tránh phát sinh thêm thiệt hại? |
| Kết thúc | Bằng chứng giải quyết, nghĩa vụ chuyển tiếp | Hồ sơ đã thực sự hết việc hay chỉ bị đóng nhãn? |

Cần cho phép liên kết nhiều thông báo với một tác động, và một quyết định với nhiều công việc thực hiện. Một yêu cầu hủy có thể dẫn đến giải phóng giữ, hoàn tiền và dừng nhãn; không được coi ba việc này đều đã xong chỉ vì quyết định hủy thành công.

Một ghi chú “đã xử lý” không thay thế quan hệ trên. Nó không cho biết đã hoàn khoản nào, hàng đã về chưa và việc chặn được gỡ dựa trên căn cứ nào.

## 10. Hiển thị cho khách và cho vận hành mà không nói sai

### 10.1. Thông tin cho khách

Khách cần biết quyết định và việc phải làm, không phải tên trạng thái nội bộ. Với O-1010, tại 09:06 có thể hiển thị theo ý nghĩa:

> Một áo đã được chấp thuận hủy. Khoản hoàn 270.000 đồng đang xử lý. Kiện của phần này đã được bàn giao trước khi tình trạng được cập nhật; cửa hàng đang xử lý thu hồi. Phần áo và bình còn lại tiếp tục giao theo đơn.

Đây là nội dung minh họa đặc tả, không phải tin nhắn tự động phải gửi ngay. Kênh thông báo, người được phép phát hành và cách cập nhật tiếp theo cần được quyết định trong quy trình riêng.

Không nói “hủy thành công, bạn không cần quan tâm gì nữa” nếu khách có thể vẫn nhận kiện và cần được hướng dẫn. Cũng không nói “đơn đã giao nên hủy thất bại” khi cửa hàng đã chấp thuận hủy và giữ cam kết đó.

### 10.2. Thông tin cho vận hành

Màn hình vận hành nên cho thấy:

- Phần bị ảnh hưởng và phần không bị ảnh hưởng.
- Hai bằng chứng tạo xung đột, không chỉ hai nhãn.
- Trạng thái hiện tại của từng công việc: dừng kiện, thu hồi, hoàn tiền, nhận kho.
- Số lượng và giá trị còn mở, người hoặc nhóm chịu trách nhiệm.
- Những hành động hiện bị chặn và điều kiện được phép tiếp tục.
- Lịch sử phân loại lại nếu có bằng chứng mới.

Cảnh báo đỏ không phải giải pháp nếu nhân viên không biết bước tiếp theo. Ngược lại, chỉ ẩn nhãn khỏi khách không giải quyết nguy cơ kho tiếp tục giao hoặc bộ phận tiền hoàn lại lần nữa.

### 10.3. Các nhãn nên tránh

| Nhãn quá đơn giản | Vấn đề | Cách diễn đạt chính xác hơn |
| :--- | :--- | :--- |
| Đã hủy | Không rõ yêu cầu hay quyết định, toàn bộ hay một phần | Đã chấp thuận hủy 1/2 áo; xem tiến độ hoàn |
| Đã hoàn | Không rõ hoàn tiền, hoàn hàng hay trạng thái chờ | Hoàn tiền 270.000 đang xử lý / đã thành công |
| Đã xử lý | Không biết việc nào kết thúc | Đã chặn nhãn; đang chờ xác nhận thu hồi |
| Đơn lỗi | Không biết phần nào và ai chịu trách nhiệm | Phát hiện bàn giao đối với A-U2 đã được chấp thuận hủy; đang đối chiếu |
| Trạng thái mới nhất | Có thể chỉ là thông báo đến sau | Trạng thái hiệu lực theo bằng chứng đã xác minh đến mốc hiển thị |

## 11. Tiêu chí nghiệm thu cho việc nhận diện và xử lý

Các ca sau cần dữ liệu có phạm vi rõ. Không chỉ kiểm tra màu hoặc chữ nhãn.

### Nhóm A — Không cảnh báo sai

1. **Cho trước** dòng L-A hủy 1/3 và chỉ 2/3 còn lại đang giao, **khi** tổng hợp đơn, **thì** hiển thị hủy một phần và giao phần còn lại, không mở ngoại lệ giao trái hủy.
2. **Cho trước** khoản thu thành công trước hủy và lệnh hoàn hợp lệ đang chờ, **khi** xem đơn đã hủy, **thì** không coi tiền chưa về là bằng chứng quyết định hủy chưa có hiệu lực; vẫn hiển thị nghĩa vụ hoàn đang mở.
3. **Cho trước** hàng đã giao rồi phát sinh trả hợp lệ, **khi** nhận hàng trả, **thì** giữ lịch sử giao và hồ sơ trả, không tạo nhu cầu giao lại do giảm số đã giao lịch sử.

### Nhóm B — Nhận diện đúng phạm vi vi phạm

4. **Cho trước** A-U2 đã hủy hiệu lực và không có quyền thực hiện mới, **khi** nhân viên định tạo bàn giao mới cho A-U2, **thì** từ chối thao tác cho đúng phần đó, không khóa A-U1 hoặc B-U1.
5. **Cho trước** quyết định hủy X-1010 và bằng chứng P-2 thực tế rời kho đã xác minh, **khi** đối chiếu cùng A-U2, **thì** tạo một E-1010, giữ cả hai bằng chứng và mở công việc thu hồi; không ghi đè hủy.
6. **Cho trước** một mã vận đơn nhưng không có phân bổ hàng hoặc bằng chứng bàn giao, **khi** hệ thống thấy nhãn “đang giao”, **thì** kết luận chưa đủ căn cứ về giao trái hủy, không tự thu tiền hoặc tăng lượng thực giao.

### Nhóm C — Lặp, đến muộn và xung đột

7. **Cho trước** E-1010 đã được tạo từ EVT-P2-1, **khi** nhận lại cùng sự kiện, **thì** không tạo E-1010 thứ hai, không nhân công việc và không phát sinh thêm thu/hoàn.
8. **Cho trước** RF-1010 đang chờ 270.000, **khi** yêu cầu hủy X-1010 gửi lại với cùng phạm vi và nội dung, **thì** trả kết quả đã có và giữ một quyền/lệnh hoàn; không đổi khóa để né trạng thái chưa rõ.
9. **Cho trước** P-1 đã giao thành công, **khi** nhận thông báo “đang giao” cũ đã được nhận diện, **thì** lịch sử giao không lùi; thông báo vẫn có dấu vết nhận và xử lý.
10. **Cho trước** có đính chính được xác minh rằng một lần giao trước đó ghi sai, **khi** chấp thuận điều chỉnh, **thì** lưu bằng chứng trước–sau và đánh giá nghĩa vụ liên quan; không loại đính chính chỉ vì thời điểm phát sinh cũ.

### Nhóm D — Bảo toàn tiền và hàng

11. **Cho trước** RF-1010 đã thành công, **khi** nhận lại thông báo thành công với cùng giao dịch, **thì** tổng hoàn vẫn 270.000 và thu ròng 480.000; không dùng số thông báo làm số khoản hoàn.
12. **Cho trước** mới chỉ tiếp nhận yêu cầu thu hồi P-2, **khi** xem tồn khả dụng, **thì** chưa tăng thêm một áo; chỉ nhận thực tế và kiểm tra đạt mới cho nhập theo ca.
13. **Cho trước** P-2 thu hồi không thành công, **khi** xử lý E-1010, **thì** không tự thu lại 270.000 hoặc biến A-U2 thành giao dịch bán mới; phần hàng còn mở tiếp tục có trách nhiệm xử lý.
14. **Cho trước** khách trả bình B-U1 sau khi P-1 giao, **khi** xác lập quyền hoàn mới, **thì** dùng giá trị 180.000 theo phân bổ gốc và chính sách giả định, không hoàn 200.000 theo giá trước giảm hoặc cộng quyền hủy A-U2 lần nữa.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Hướng sửa cụ thể |
| :--- | :--- | :--- |
| Cấm mọi cặp “hủy / giao” ở cấp đầu đơn | Chặn cả hủy một phần hợp lệ | Xét phần lượng giao nhau và nhãn hủy một phần |
| Chỉ giữ trạng thái được ghi sau cùng | Thông báo cũ có thể làm lùi kết quả hoặc xóa cam kết | Dựa vào ý nghĩa sự kiện, phiên bản và bằng chứng; giữ lịch sử |
| Lấy yêu cầu hủy làm hủy thành công | Giải phóng tồn hoặc hoàn tiền trước quyết định | Tách nhận yêu cầu, chấp thuận, tác động và kết quả |
| Bỏ sự kiện thực tế vì nó “không được phép” | Không tìm được kiện và không đối soát được hàng | Tiếp nhận sự thật vào hồ sơ ngoại lệ, không cấp thêm quyền bình thường |
| Dùng nhãn giao để thu khách lại sau hủy | Tăng nghĩa vụ không có chấp thuận | Tách sự thật thực hiện với cam kết tiền; dùng chính sách xử lý ngoại lệ |
| Coi yêu cầu dừng kiện là đã thu hồi | Tăng tồn khi hàng vẫn ngoài kho | Tách lệnh, xác nhận tiếp nhận, kết quả thu hồi, nhận kho và chất lượng |
| Đánh hoàn chưa rõ là thất bại rồi tạo mới | Hai giao dịch có thể cùng thành công | Đối chiếu giao dịch cũ; giữ hạn mức và quyền đang dùng |
| Sửa số tổng để khớp báo cáo | Phần lượng hoặc phân bổ tiền vẫn sai, không truy nguồn được | Điều chỉnh theo chứng từ, kiểm tra cả nguồn và tổng hợp |
| Khóa toàn bộ đơn khi chỉ một phần có ngoại lệ | Chậm giao phần hợp lệ và gây thêm chi phí | Hạn chế theo dòng/lượng/kiện, nêu rõ cửa gỡ |
| Đóng cảnh báo sau khi nhân viên ghi chú | Nghĩa vụ hàng hoặc tiền bị bỏ quên | Đóng theo bằng chứng giải quyết hoặc hồ sơ nghĩa vụ chuyển tiếp |

Một câu hỏi rà soát hiệu quả là: **Nếu bỏ hết nhãn, các bảng lượng, tiền, quyết định và bằng chứng có còn kể cùng một câu chuyện không?** Nếu không, đổi tên nhãn chưa đủ.

## Bài thực hành

Bốn tình huống dưới đây độc lập, đi từ phân loại phạm vi đến thiết kế kiểm soát tổng hợp. Không cộng dữ kiện hoặc nghĩa vụ tiền giữa các bài; tự viết đầu ra trước khi mở phần đối chiếu.

### Bài 1. Một phần hủy, phần khác đang giao

Đơn O-A có L1 gồm ba quyển sách, mỗi quyển thực trả 90.000 đồng; phí giao không hoàn 20.000 đồng. Một quyển được hủy trước bàn giao, hai quyển còn lại nằm trong P-A đang giao. Tổng đã thu là 290.000 đồng, một khoản hoàn 90.000 đang chờ. Màn hình đầu đơn ghi “Đã hủy / Đang giao”.

Yêu cầu:

1. Xác định tổ hợp nào hợp lệ và phần nào là lỗi hiển thị.
2. Tính nghĩa vụ hoàn và thu ròng sau khi hoàn thành công.
3. Đề xuất thông tin cần hiển thị để không khiến khách nghĩ cả đơn đã hủy.
4. Nêu một ca kiểm thử bảo đảm không nhân phí theo số kiện.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Hủy một quyển và giao hai quyển là hợp lệ vì phạm vi không trùng. Nhãn “Đã hủy” không nêu một phần có thể làm người đọc hiểu nhầm hủy toàn bộ; nên ghi hủy 1/3 sách và tiếp tục giao 2/3.

Nghĩa vụ hoàn là 90.000 đồng. Sau khi khoản hoàn thành công, thu ròng bằng 290.000 − 90.000 = 200.000 đồng, đúng bằng hai sách thực trả 180.000 cộng phí giao 20.000. Ở thời điểm lệnh đang chờ, không nói đã hoàn thành công hoặc khách đã nhận 90.000.

Ca kiểm thử có thể tách hai sách còn lại sang hai kiện và xác nhận phí khách phải trả vẫn là 20.000 theo cam kết; không tự cộng thành 40.000. Phí vận hành phát sinh nội bộ không đồng nhất với nghĩa vụ thanh toán của khách.

</details>

### Bài 2. Thông báo đến sau chưa chắc là sự thật mới

P-B đã có bằng chứng giao thành công cho hai đơn vị của L2. Sau đó hệ thống nhận một thông báo khác, ghi “đang giao”, thời điểm phát sinh trước lần giao thành công. Cùng lúc, nhân viên phát hiện một thông báo đính chính có chữ ký nguồn hợp lệ cho biết lần giao thành công trước đó gắn nhầm P-C, chưa xác minh xong.

Yêu cầu:

1. Phân biệt hai loại thông báo đến sau.
2. Nêu hành động được phép ngay với thông báo cũ.
3. Nêu điều chưa được kết luận khi đính chính chưa xác minh xong.
4. Chỉ ra dữ liệu và người chịu trách nhiệm cần có trước điều chỉnh.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Thông báo “đang giao” cũ là cập nhật trung gian đã bị vượt qua; không được làm lùi trạng thái hiệu lực chỉ vì nhận sau. Có thể ghi nhận đã nhận, đối chiếu tham chiếu và không tạo tác động mới.

Thông báo đính chính là một tuyên bố mới về độ đúng của bằng chứng cũ, không phải cùng loại với cập nhật trung gian. Chữ ký hợp lệ chứng minh nguồn, chưa tự chứng minh mọi nội dung đúng phạm vi. Khi chưa xác minh P-B/P-C và nguồn giao, không tự xóa kết quả giao, tự yêu cầu khách trả tiền lại hoặc tạo giao lại.

Cần liên kết hai kiện, dòng/lượng, bằng chứng giao ban đầu, nội dung đính chính, các mốc và công việc xác minh do nhóm có thẩm quyền chịu trách nhiệm. Nếu chấp thuận điều chỉnh, giữ lịch sử trước–sau và đánh giá lại nghĩa vụ liên quan. Không dùng một quy tắc “bỏ mọi sự kiện có thời gian cũ” để loại cả đính chính có căn cứ.

</details>

### Bài 3. Hủy hiệu lực, kiện vẫn đi và tiền hoàn chưa rõ

Đơn O-C có một sản phẩm thực trả 450.000 đồng và phí 25.000 đồng. Đã thu 475.000. Chính sách ca chấp thuận hủy toàn bộ gồm cả phí, quyền hoàn R-C là 475.000. Nhà bán giữ cam kết hủy dù phát hiện bàn giao ngoài kiểm soát. Lệnh RF-C đang chưa rõ kết quả. Có bằng chứng kiện thật sự đang di chuyển; yêu cầu dừng mới được tiếp nhận.

Yêu cầu:

1. Lập bảng cam kết, thực tế và nghĩa vụ còn mở.
2. Quyết định có lập lệnh hoàn mới ngay không và giải thích.
3. Quyết định có tăng tồn khả dụng hoặc thu khách lại không.
4. Viết ba điều kiện đóng ngoại lệ, phân biệt phần hàng và phần tiền.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Cam kết thương mại là hủy toàn bộ, quyền hoàn 475.000 theo chính sách ca. Thực tế là hàng ngoài kho, chưa biết dừng thành công không. Phần tiền là một lệnh RF-C chưa rõ kết quả, chưa được coi thành công và cũng chưa được coi thất bại cuối cùng.

Không lập lệnh hoàn độc lập ngay. Cần đối chiếu RF-C và bảo vệ hạn mức của R-C; nếu RF-C thành công muộn trong khi lệnh mới cũng thành công thì có thể trả hai lần cùng quyền. Chỉ khi có căn cứ kết thúc lần cũ và quy tắc thử lại rõ mới xét lần thay thế liên kết cùng nghĩa vụ.

Không tăng tồn vì mới nhận yêu cầu dừng. Không thu khách lại theo nhãn giao vì chính sách ca giữ hủy. Sau hoàn thành công, thu ròng phải là 0; chi phí thu hồi hàng không tự chuyển thành nghĩa vụ mới của khách.

Điều kiện đóng gồm: có kết quả tiền cuối hoặc hồ sơ nghĩa vụ tiền tiếp tục được theo dõi rõ; có kết quả hàng và quyết định xử lý đã chấp thuận; bản chiếu và tác động lặp đã kiểm tra. Nếu hoàn xong nhưng hàng còn ngoài kiểm soát, phần hàng vẫn mở, không đóng toàn bộ ngoại lệ bằng một ghi chú “đã hoàn”.

</details>

### Bài 4. Thiết kế kiểm soát khi tranh chấp sản phẩm cuối

Tồn dành bán của SKU-Z còn một chiếc. Đơn O-D đã giữ hợp lệ chiếc cuối và thu thành công 360.000 đồng. O-E không giữ được, nhưng một giao dịch của O-E vẫn báo thu thành công muộn 360.000. O-E đang hiển thị “Đã hủy do hết hạn / Đã thanh toán”. Chính sách giả định: không lấy hàng từ O-D; khi không còn khả năng thực hiện cho O-E thì giữ kết quả không nhận đơn và hoàn đủ khoản thu muộn, không có phí riêng.

Yêu cầu:

1. Phân loại tổ hợp trên, không gắn nhãn gian lận khi chưa có căn cứ.
2. Liệt kê tác động được phép và không được phép đối với giữ tồn, tạo đơn, tiền thu và tiền hoàn.
3. Viết bốn ca Given–When–Then về nhận lặp giao dịch thu, hoàn đang chờ, nhãn đầu đơn và bảo vệ quyền giữ O-D.
4. Nêu các tham chiếu cần có để không gộp nhầm hai giao dịch thật khác nhau chỉ vì trùng số tiền.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Đây là ngoại lệ thu tiền muộn ở một yêu cầu không được nhận thực hiện, không phải lý do tự phục hồi quyền mua. “Đã thanh toán” có thể mô tả khoản thu thật, còn nhãn “đã hủy” cần chỉ rõ không còn cam kết cung cấp; giữa chúng phải có nghĩa vụ hoàn 360.000 đang được xử lý.

O-D giữ một chiếc hợp lệ, không bị chiếm lại. O-E không tạo giữ thứ hai, không tự tạo đơn thay thế, không tính lại ưu đãi hoặc coi khoản thu là quyền ưu tiên. Phải ghi nhận đúng giao dịch thu thật, xác lập một quyền hoàn theo chính sách và theo dõi lần hoàn đã tạo.

Bốn ca minh họa:

- **Cho trước** cùng mã giao dịch thu của O-E đã được ghi nhận, **khi** nhận lại thông báo khác cho đúng giao dịch đó, **thì** tổng thu O-E vẫn 360.000, không thành 720.000 và không tạo quyền hoàn thứ hai.
- **Cho trước** lệnh hoàn cho quyền 360.000 còn chờ, **khi** người vận hành gửi lại thao tác hoàn cùng phạm vi, **thì** trả kết quả đang xử lý và không tạo khoản hoàn độc lập khác.
- **Cho trước** yêu cầu O-E không được nhận và thu muộn đang chờ hoàn, **khi** khách xem kết quả, **thì** thông tin nêu không cung cấp được hàng và hoàn 360.000 đang xử lý, không hứa ngày giao hoặc nói tiền đã về.
- **Cho trước** O-D đang giữ chiếc duy nhất, **khi** khoản thu muộn O-E được xác minh, **thì** tổng giữ vẫn là một cho O-D; không dùng cập nhật thanh toán để chuyển chủ thể giữ.

Cần tham chiếu yêu cầu/đơn, tài khoản thanh toán, giao dịch nguồn, lần thử, nguồn cung cấp và phạm vi quyền hoàn. Mã thông báo không đủ nếu đối tác phát nhiều thông báo cho một giao dịch; số tiền cũng không đủ vì hai giao dịch thật có thể cùng 360.000. Nếu xác minh có hai khoản thu thật, phải ghi đủ và giải quyết từng khoản theo chính sách, không xóa một khoản như thông báo trùng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể cấm mọi tổ hợp “đã hủy / đang giao” chỉ ở cấp đầu đơn?
2. Chữ ký nguồn hợp lệ của một thông báo đính chính có đủ để xóa ngay bằng chứng giao trước đó không? Còn phải xác minh điều gì?
3. Khác biệt giữa chặn một bàn giao mới trái điều kiện và tiếp nhận bằng chứng bàn giao đã xảy ra là gì?
4. Vì sao trần hoàn theo khoản thu gốc và trần hoàn theo quyền được duyệt phải cùng được kiểm tra?
5. Khoản hoàn thành công có đủ để đóng toàn bộ ngoại lệ giao hàng trái hủy không? Vì sao?
6. Khi hai ô trạng thái được tạo từ hai phiên bản khác nhau, phải làm gì trước khi kết luận có vi phạm thực tế?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Hai nhãn có thể thuộc các phần không giao nhau: hủy một áo nhưng tiếp tục giao bình là hợp lệ. Phải đối chiếu dòng, phần số lượng và kiện rồi mới xét bất biến; cấm ở đầu đơn sẽ chặn cả phần cung cấp còn hiệu lực.
2. Chưa đủ. Xác thực nguồn không tự chứng minh nội dung đã gắn đúng kiện, dòng, lượng và bằng chứng gốc. Cần xác minh phạm vi, lý do đính chính và thẩm quyền chấp thuận điều chỉnh; giữ quan hệ trước–sau thay vì xóa lịch sử.
3. Bàn giao mới là tác động dự kiến mà hệ thống có thể từ chối để bảo vệ cam kết. Bằng chứng đã xảy ra là sự thật cần lưu để tìm và xử lý hàng; tiếp nhận nó không cấp thêm quyền giao, không hủy ngầm quyết định với khách và không tự tạo khoản thu.
4. Khoản thu đủ tiền không chứng minh khách có quyền được hoàn toàn bộ khoản đó; quyền được duyệt cũng không cho phép hoàn vượt nguồn thu hợp lệ. Kiểm tra cả hai, gồm phần đang chiếm hạn mức, ngăn dùng một quyền hoặc một nguồn tiền hai lần.
5. Không. Tiền có thể đã giải quyết trong khi kiện còn ngoài kiểm soát hoặc chưa có quyết định xử lý hàng. Chỉ đóng phần tiền khi đủ bằng chứng; phần hàng phải có kết quả hoặc hồ sơ nghĩa vụ chuyển tiếp với người phụ trách và điều kiện kết thúc rõ ràng.
6. Xác định các quyết định và sự kiện mà từng ô đã bao phủ, đối chiếu dữ liệu nguồn rồi cập nhật bản tổng hợp nhất quán. Trong lúc chưa đủ căn cứ, thể hiện đang cập nhật hoặc cần xác minh; không sửa nguồn đúng, thu lại hay hoàn thêm chỉ để hai nhãn trông khớp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhãn được định nghĩa theo đối tượng, trục, sự kiện có hiệu lực và điều nó không chứng minh.
- [ ] Hai trạng thái được đối chiếu trên cùng dòng, phần số lượng, kiện, phiên bản và mốc đang hỏi trước khi kết luận mâu thuẫn.
- [ ] Ma trận có kết quả riêng cho khác phạm vi hợp lệ, khác trục hợp lệ, chậm bản chiếu, thiếu bằng chứng và xung đột thật.
- [ ] Phân biệt tạo nhãn vận đơn, yêu cầu dừng, bàn giao thực tế, thu hồi, nhận kho và kiểm tra đủ điều kiện nhập bán.
- [ ] Thao tác mới không được vừa chấp thuận hủy vừa cấp bàn giao cho cùng phần; trường hợp thực tế trái cam kết có hồ sơ ngoại lệ riêng.
- [ ] Giá trị hủy hoặc trả được truy về phân bổ giá đã chốt; không tự tính lại giá hiện tại, ưu đãi phần giữ hoặc nhân phí theo kiện.
- [ ] Mọi lệnh hoàn kiểm tra cả nguồn thu và quyền được duyệt, gồm khoản đang chờ hoặc chưa rõ; không mở lần hoàn độc lập để né đối chiếu.
- [ ] Gửi lại cùng yêu cầu hoặc nhận lại cùng giao dịch không tăng lượng giữ, xuất, giao, nhận hồi, tiền thu hoặc tiền hoàn.
- [ ] Thông báo cũ không làm lùi sự thật đã xác nhận; đính chính có căn cứ đi qua xác minh và lưu lịch sử trước–sau.
- [ ] Ngoại lệ chỉ chặn đúng phạm vi có rủi ro, có người xử lý và điều kiện gỡ; phần hợp lệ của đơn vẫn được thực hiện.
- [ ] Khoản thu muộn của bên không giữ được sản phẩm cuối không chiếm hàng đã giữ cho bên khác hoặc tự phục hồi quyền mua.
- [ ] Đóng hồ sơ phải chỉ ra kết quả hàng, tiền và nghĩa vụ chuyển tiếp; bản hiển thị theo quyền không chứa dữ liệu cá nhân hoặc thông tin thanh toán thừa.

## 12. Kết luận để đưa vào đặc tả

Một tổ hợp trạng thái chỉ đáng tin khi người đọc biết nó nói về **đối tượng nào, lượng nào, sự thật loại nào, phiên bản nào và mốc nào**. Những cặp nhãn có vẻ trái nhau có thể là hủy một phần hợp lệ, hậu mãi nối tiếp giao, chậm bản chiếu, thiếu bằng chứng hoặc một sai lệch thật giữa cam kết và thực tế.

Bản đặc tả tốt không chỉ liệt kê nhãn cấm. Nó chỉ ra bất biến cần bảo vệ, bằng chứng để phân loại, tác động phải chặn, phạm vi người chịu trách nhiệm và điều kiện kết thúc. Đặc biệt, khi hàng hoặc tiền đã thực sự di chuyển trái cam kết, hệ thống phải lưu được sự thật đó và tổ chức việc giải quyết; không ép thế giới thật biến mất chỉ để sơ đồ trạng thái trông đẹp.

Khi rà một tổ hợp như “đã hủy nhưng vẫn đang giao”, hãy đi từ dòng và phần số lượng đến quyết định hủy, phân bổ kiện, bằng chứng thực tế, quyền hoàn và lịch sử tác động. Nếu chuỗi đó giải thích được và các nghĩa vụ còn mở có nơi xử lý rõ ràng, trạng thái mới giúp vận hành. Nếu không, thay một chữ trên màn hình chưa phải sửa xong vấn đề.

## Tài liệu tham khảo

1. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status): Tra sự phân biệt order, payment, fulfillment và return status để đối chiếu vì sao nhiều trục có thể cùng tồn tại; không coi nhãn của Shopify là quy tắc chung cho mọi nhà bán.
2. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn toàn phần hoặc một phần, giới hạn theo khoản thu và các kết quả hoàn đang chờ/thất bại; dùng để phân biệt quyền hoàn nghiệp vụ với kết quả tiền thực tế, không suy chính sách hủy hay phân bổ ưu đãi từ nhà cung cấp.
3. [Shopify Developers — Verify webhook deliveries](https://shopify.dev/docs/apps/build/webhooks/verify-deliveries): Tra xác minh nguồn và nhận diện thông báo trùng; đối chiếu lớp an toàn tiếp nhận với bước xác minh phạm vi, phiên bản và quyết định áp dụng tác động nghiệp vụ.
