# Xác định thời điểm cần giữ tồn trong hành trình mua

> **Trọng tâm bài học:** Chọn mốc cấp, chuyển và kết thúc quyền giữ cho đúng phiên bản mua, phần số lượng và lời hứa với khách. **Nguyên tắc cốt lõi:** Chỉ báo đã giữ khi có bằng chứng quyền hiệu lực; chấp nhận đơn chuyển quyền sang nghĩa vụ giao, không cấp thêm hoặc tự giải phóng theo hạn checkout cũ.

## Mục tiêu học tập

- Phân biệt thông tin tồn, kiểm tra tồn, quyền giữ tạm và nguồn bảo vệ đơn bằng bằng chứng của từng mốc.
- Lựa chọn thời điểm giữ phù hợp với lời hứa, độ khan hiếm và cách xử lý tiền của một mô hình bán cụ thể.
- Đặc tả phạm vi, phiên bản, thời hạn, gia hạn và cửa chuyển quyền từ checkout sang đơn.
- Đối chiếu lượng giữ, lượng xuất, hàng trả và tiền khi có gửi lại, tranh hàng cuối hoặc thu đến muộn.
- Viết tiêu chí nghiệm thu chứng minh một quyền không bị cấp trùng, kết thúc sai hoặc dùng cho cấu hình mua đã thay đổi.

## 1. Bắt đầu từ lời hứa với khách, không bắt đầu từ nút “đặt hàng”

Một trang chi tiết sản phẩm hiện “còn 1” cho nhiều người cùng xem không có nghĩa mỗi người đã có quyền mua chiếc đó. Ngược lại, nếu hệ thống đã nói “đã giữ cho bạn đến 10:12” nhưng vẫn cho người khác dùng cùng chiếc hàng, vấn đề không còn là thông tin hiển thị chậm: cửa hàng đã tạo hai lời hứa không thể cùng thực hiện.

Bài toán của người phân tích nghiệp vụ là xác định **sự kiện nào bắt đầu bảo vệ hàng cho một ý định mua, bảo vệ trong phạm vi nào, đến khi nào và chuyển tiếp ra sao khi khách đặt thành công hoặc bỏ dở**. Chọn một mốc duy nhất mà không xác định những điều còn lại thường chỉ chuyển lỗi từ bán vượt tồn sang giữ hàng vô ích.

Trong bài này, các mã, thời điểm, số tiền và thời hạn đều là dữ kiện giả định để thiết kế và nghiệm thu, không phải quy tắc bắt buộc cho mọi nền tảng.

Cần tách bốn mức lời hứa:

| Mức | Hệ thống đang nói gì? | Có bảo vệ nguồn hàng cho người mua cụ thể không? |
| :--- | :--- | :--- |
| Thông tin tham khảo | Theo dữ liệu hiện có, sản phẩm có thể mua | Chưa; người khác có thể mua trước |
| Báo giá/giỏ đã tính | Với cấu hình này, giá dự kiến là bao nhiêu | Không mặc nhiên; tính giá không tạo hàng |
| Giữ tạm | Một lượng hàng đang được dành cho lần xác nhận này đến điều kiện kết thúc đã nêu | Có, trong phạm vi và hiệu lực của quyền giữ |
| Cam kết đơn đã chấp nhận | Cửa hàng nhận nghĩa vụ giao phần hàng cụ thể | Phải có căn cứ thực hiện phù hợp mô hình bán; không được tự mất chỉ vì bộ đếm checkout cũ hết |

Với hàng có sẵn và không cho bán vượt tồn, thời điểm bảo vệ nguồn phải đủ sớm để không chấp nhận hai đơn cùng dùng một đơn vị cuối. Nhưng “đủ sớm” không mặc nhiên là lúc thêm vào giỏ. Cửa hàng còn phải cân bằng quyền lợi khách, tỷ lệ bỏ dở, độ khan hiếm, chi phí xử lý thanh toán và khả năng khách giữ nhiều giỏ cùng lúc.

Đầu ra của bài không phải danh sách tên trạng thái. Đó là một **chính sách mốc giữ tồn có thể kiểm chứng**, gắn với dòng giỏ, dòng đơn, lượng hàng và quyết định hiệu lực.

## 2. Phân biệt ảnh chụp tồn, quyền giữ, phân bổ và xuất kho

### 2.1. Những khái niệm gần nhau nhưng không thay thế nhau

| Khái niệm | Câu hỏi giải quyết | Không được suy ra điều gì? |
| :--- | :--- | :--- |
| Ảnh chụp tồn | Tại mốc dữ liệu, nguồn báo còn bao nhiêu? | Chưa chứng minh hàng vẫn còn khi khách xác nhận |
| Kiểm tra tồn | Theo phạm vi và quy tắc đang xét, yêu cầu có thể đáp ứng không? | Kiểm tra thành công chưa chắc đã dành quyền cho ai |
| Quyền giữ tạm | Phần số lượng nào đã bị loại khỏi nguồn có thể cấp cho người khác? | Chưa nhất thiết có đơn được chấp nhận hoặc đã thu tiền |
| Bảo vệ cam kết đơn | Phần nghĩa vụ đã nhận còn được bảo đảm bởi nguồn nào? | Không đồng nghĩa đã lấy hàng vật lý |
| Gán kho/lô/vị trí | Nguồn cụ thể nào sẽ thực hiện quyền đã có? | Không được tạo thêm lượng giữ thứ hai cho cùng nghĩa vụ |
| Lấy, đóng gói, xuất hàng | Công việc vật lý nào đã diễn ra? | Không thay thế điều kiện chấp nhận đơn hoặc kết quả thanh toán |

Một quyền giữ có thể được xác định ở cấp mã hàng trong một nhóm kho dùng chung, rồi sau đó mới gán xuống kho và lô cụ thể. Chính sách phải nêu nguồn có thể cấp quyền ở mức đó và cách bảo đảm phương án giao thực sự khả thi. Không được lấy tổng 1 ở hai “kho ảo” cùng trỏ một chiếc hàng rồi coi là có 2.

### 2.2. Phân biệt hai vòng đời

**Vòng đời ý định mua** có thể đi qua đang sửa giỏ, đang xác nhận, đang chờ kết quả, đã được chấp nhận hoặc bị từ chối. **Vòng đời quyền giữ** có thể là đang hiệu lực, đã chuyển sang bảo vệ đơn, đã giải phóng hoặc đã tiêu dùng bởi xuất hàng.

Hai vòng đời liên quan nhưng không bằng nhau:

- Khách đóng trình duyệt không chứng minh ý định đã bị từ chối, nhất là khi thanh toán hoặc tạo đơn vẫn đang xử lý.
- Thanh toán thất bại ở một lần thử không chứng minh khách đã từ bỏ ý định; có thể còn quyền giữ và được phép thử lại trong hạn.
- Một quyền giữ checkout hết hạn không cho phép xóa cam kết đã được chấp nhận trước đó.
- Chuyển quyền từ checkout sang đơn không có nghĩa trả lượng hàng về nguồn chung rồi giành lại một lần nữa.
- Xuất hàng có thể giảm tồn vật lý đồng thời kết thúc phần quyền giữ tương ứng; nếu giảm tồn vật lý nhưng vẫn trừ phần quyền đã tiêu dùng khỏi nguồn bán, khả dụng sẽ bị giảm hai lần.

### 2.3. Mẫu số lượng tối thiểu

Trong mô hình giả định chỉ bán hàng đang có, tại cùng phạm vi mã hàng–nguồn–chất lượng–mốc hiệu lực:

```text
Khả dụng cấp mới = Hàng đủ điều kiện bán đang có
                   - Quyền giữ tạm còn hiệu lực
                   - Phần hàng bảo vệ đơn đã chấp nhận chưa xuất
                   - Lượng dự phòng chưa được trừ ở thành phần khác
```

Đây là cách phân loại nghiệp vụ, không phải công thức để áp vào mọi trường tồn của hệ thống. Nếu một nguồn đã cung cấp số khả dụng ròng sau giữ và dự phòng, trừ lại các thành phần sẽ sai. Các tập số lượng phải không chồng lấn, và một quyền chuyển từ tạm sang cam kết chỉ đổi nhóm, không tăng tổng hàng đã dành.

## 3. Lập bản đồ các mốc trong hành trình mua

Trước khi chọn mốc, cần đi theo hành trình khách và ghi lại **lời hứa đã hiển thị, dữ kiện còn thay đổi và chi phí nếu không còn hàng**.

| Mốc | Dữ kiện thường đã biết | Dữ kiện còn có thể thay đổi | Câu hỏi quyết định giữ |
| :--- | :--- | :--- | :--- |
| Xem sản phẩm | Mã hàng, biến thể đang xem | Số lượng, người mua, điểm giao | Có đủ lý do bảo vệ quyền cho một lượt xem không? |
| Thêm vào giỏ | Dòng và lượng khách quan tâm | Khách có thể rời đi, đổi biến thể hoặc mở nhiều giỏ | Giỏ có là một lời hứa giữ hàng được công bố không? |
| Mở checkout | Giỏ tương đối rõ | Địa chỉ, kho phục vụ, ưu đãi, phương thức giao | Đã xác định được tập nguồn và giá trị hàng cần giữ chưa? |
| Hoàn tất kiểm tra checkout | Mã, lượng, phương án giao, báo giá và các quyền đã tính | Khách có thể sửa hoặc bỏ thanh toán | Có cấp một quyền giữ ngắn cho bản xác nhận này không? |
| Bấm xác nhận mua | Ý định mua và phiên bản dữ kiện xác nhận | Kết quả tiền hoặc chấp nhận có thể chưa rõ | Nếu chưa giữ, kiểm tra và cấp quyền có nằm trong cửa chấp nhận không? |
| Bắt đầu thanh toán | Lần thử tiền được liên kết | Có thể thất bại, bị bỏ dở hoặc nhận kết quả chậm | Quyền hàng còn hiệu lực suốt khoảng chờ nào? |
| Có bằng chứng tiền phù hợp | Kết quả tiền ở mức chính sách yêu cầu | Đơn có thể chưa được chấp nhận | Có đủ hàng hiệu lực để nhận cam kết, nếu không thì bù thế nào? |
| Đơn được chấp nhận | Nghĩa vụ theo dòng đã hình thành | Có thể hủy, đổi hoặc phát sinh ngoại lệ sau đó | Quyền tạm đã được chuyển an toàn sang bảo vệ cam kết chưa? |
| Kho chuẩn bị/xuất | Nguồn thực hiện cụ thể hơn | Có thể phát hiện hỏng, thiếu hoặc lỗi chất lượng | Đang tiêu dùng quyền sẵn có hay mới bắt đầu dành hàng quá muộn? |

Một mốc giao diện không phải luôn là một mốc nghiệp vụ duy nhất. Nút “Thanh toán” có thể vừa gửi yêu cầu xác nhận giỏ, vừa khởi tạo phiên tiền. BA phải chỉ rõ **quyết định nào có hiệu lực trước**, không suy từ vị trí nút hoặc thứ tự màn hình xuất hiện.

Có thể dùng bản đồ sau để thảo luận, nhưng mỗi mũi tên phải có điều kiện và kết quả theo chính sách:

```mermaid
flowchart TD
    A["Xem hàng và giỏ tham khảo"] --> B["Checkout đủ dữ kiện và phương án giao"]
    B --> C{"Chính sách có giữ trước thanh toán?"}
    C -- "Có" --> D["Cấp quyền cho phiên bản mua và hạn cụ thể"]
    D --> E["Xác nhận mua và theo dõi bằng chứng tiền"]
    C -- "Không" --> E
    E --> F{"Cửa chấp nhận có đủ quyền hàng và điều kiện tiền?"}
    F -- "Chưa rõ" --> G["Đối chiếu cùng hồ sơ và chặn tác động trùng"]
    G --> F
    F -- "Đủ" --> H["Chuyển hoặc cấp quyền bảo vệ đúng một đơn"]
    H --> I["Xuất hoặc hủy đúng phần nghĩa vụ"]
    F -- "Không đạt" --> J["Dừng hoặc xin khách xác nhận phương án mới"]
    J --> K["Giải phóng đúng quyền còn thuộc lần mua"]
    K --> L{"Đã phát sinh tiền cần xử lý?"}
    L -- "Có" --> M["Theo dõi nghĩa vụ hoàn và kết quả giao dịch"]
    L -- "Không" --> N["Kết thúc không tạo cam kết hàng giả"]
```

Sơ đồ là bản đồ quyết định, không yêu cầu mọi nguồn xử lý trong một giao dịch kỹ thuật. Nhánh chưa rõ quay về đối chiếu **cùng hồ sơ**, không khởi động một ý định mua mới; nhánh thất bại cũng chỉ giải phóng phần quyền thực sự còn thuộc lần mua đó.

## 4. So sánh các chính sách thời điểm giữ

### 4.1. Giữ ngay khi thêm vào giỏ

Phù hợp khi hành động thêm giỏ thực sự được dùng để cấp quyền ưu tiên hữu hạn và cửa hàng chấp nhận chi phí giữ sớm. Lợi ích là giảm tình huống khách theo đuổi một món nhưng mất hàng ở cuối hành trình. Đổi lại, giỏ bỏ dở có thể làm hàng bị khóa bởi những người chưa có cam kết mua.

Muốn dùng mô hình này, phải trả lời ít nhất:

- Một người được giữ bao nhiêu đơn vị và bao nhiêu giỏ? Khách chưa đăng nhập được nhận diện và giới hạn theo cách nào được chấp nhận?
- Mở lại giỏ, làm mới trang hay thay một ghi chú có kéo dài hạn không?
- Khi đổi số lượng từ 1 lên 3, hệ thống giữ thêm 2 hay hủy quyền cũ và tìm lại 3?
- Đồng bộ giỏ giữa hai thiết bị có vô tình tạo hai quyền không?
- Hết hạn thì giỏ còn giữ dòng và báo giá ở mức nào? Thông báo phải nói rõ hàng không còn được dành.

Không chọn mô hình chỉ vì “thêm giỏ cũng là ý định mua”. Ý định quan tâm và quyết định nhận quyền khan hiếm có mức cam kết khác nhau.

### 4.2. Giữ khi checkout đã đủ dữ kiện

Đây là một lựa chọn thường dễ giải thích trong bài toán thiết kế: khách hoàn tất đủ thông tin để xác định phạm vi phục vụ, hệ thống cấp quyền giữ ngắn trước giai đoạn thanh toán. Không được coi đó là chuẩn chung của mọi nhà bán.

Điểm cần chốt là thế nào là “đủ dữ kiện”. Nếu kho có thể phục vụ phụ thuộc địa chỉ và phương thức giao, giữ ở kho trước khi có địa chỉ có thể không bảo vệ được phương án cuối. Nếu ưu đãi có hạn mức, giữ hàng không tự giữ luôn quyền dùng mã. Người mua có thể có hàng nhưng không còn đủ điều kiện mua theo tổng tiền họ vừa nhìn thấy.

Mô hình nên ghi rõ:

1. Sự kiện cấp quyền gắn với phiên bản checkout đã qua những phép kiểm tra nào.
2. Hạn giữ bắt đầu từ lúc cấp quyền thành công, không từ lúc trang bắt đầu tải.
3. Điều kiện làm quyền cũ không còn phù hợp, như đổi biến thể, kho, số lượng hoặc kiểu giao.
4. Cửa xác nhận lại khi cần giá hoặc quyền lợi khác.
5. Cách xử lý yêu cầu cấp quyền đang chờ mà khách bấm tiếp.

### 4.3. Chỉ cấp quyền tại cửa chấp nhận đơn

Giỏ và checkout chỉ là tham khảo; khi khách xác nhận, hệ thống đồng thời ra quyết định liệu có thể dành nguồn và nhận nghĩa vụ theo chính sách. Lợi ích là giảm lượng giữ cho người bỏ dở. Chi phí là khách có thể mất món cuối ở bước muộn hơn.

“Đồng thời” ở đây nghĩa là **không để hai quyết định nghiệp vụ hiệu lực cùng dựa vào một đơn vị khả dụng đã dùng**, không bắt buộc BA chọn một kỹ thuật cơ sở dữ liệu cụ thể. Đầu ra nghiệm thu phải chứng minh chỉ một quyết định thắng và quyết định còn lại có kết quả rõ.

Đặc biệt phải thiết kế nhánh tiền:

- Nếu yêu cầu tiền được khởi tạo trước, bằng chứng nào cho phép nhận đơn và phần nào vẫn có thể hủy?
- Nếu đã thu thành công nhưng không nhận được hàng, có nghĩa vụ hoàn nào, nguồn nào và hạn mức nào phải theo dõi?
- Nếu nhận đơn trước rồi mới thu, nguồn hàng được bảo vệ đến khi nào khi tiền chưa xong?

Không được để mặc hệ thống “thu trước rồi tính sau” mà không công bố nhánh không nhận đơn.

### 4.4. Giữ khi kho bắt đầu chuẩn bị

Mốc này có thể là **gán nguồn vật lý**, không nhất thiết là lần đầu bảo vệ nghĩa vụ. Nếu đơn hàng có sẵn đã được chấp nhận chắc chắn từ trước nhưng chưa có cơ chế nào bảo vệ nguồn, hai đơn có thể cùng được hứa một chiếc cuối rồi mới phát hiện thiếu ở kho.

Chỉ chọn cách nhận nghĩa vụ chưa bảo đảm bằng tồn hiện tại khi mô hình kinh doanh cho phép, chẳng hạn nhận chờ hoặc giao từ nguồn tương lai có điều kiện. Khi đó phải nói thật về thời hạn, khả năng đáp ứng, quyền hủy và tiền. Không dùng nhãn “giữ ở kho” để che một mô hình bán vượt tồn không được công bố.

## 5. Chốt chính sách theo sản phẩm, khách và phương thức trả tiền

Không cần ép mọi loại hàng vào cùng một mốc. Cần một bộ điều kiện đủ rõ để không có hai màn hình tự áp dụng hai chính sách cho cùng lần mua.

### 5.1. Ma trận quyết định minh họa

Các dòng dưới đây là những phương án để lựa chọn, không được cộng chồng thành nhiều lượt giữ:

| Nhóm bán | Rủi ro nổi bật | Mốc có thể chọn | Điều kiện không được bỏ |
| :--- | :--- | :--- | :--- |
| Hàng thông thường, bỏ giỏ cao | Giữ sớm làm khóa nguồn cho người chưa mua | Cửa chấp nhận hoặc checkout đủ điều kiện | Phản hồi rõ nếu mất hàng; bảo vệ quyết định chấp nhận |
| Hàng khan hiếm, thời gian thanh toán đáng kể | Khách mất hàng khi đang trả tiền | Giữ tạm trước thanh toán trong hạn công bố | Hạn rõ, chống làm mới vô hạn, xử lý tiền đến muộn |
| Đơn COD | Bỏ đơn hoặc không xác nhận | Từ lúc nhận đơn có điều kiện hoặc sau xác minh theo chính sách | Chưa thu tiền không có nghĩa không cần bảo vệ hàng đã hứa |
| Đặt trước/nhận chờ | Nhầm nguồn tương lai với hàng vật lý | Cấp quyền trên đợt/hạn mức tương lai khi nhận cam kết | Nêu điều kiện nguồn, lịch hứa, xử lý thiếu/chậm; không tăng tồn đang có giả |
| Hàng cấu hình/đặt làm | Hàng bán cuối chưa tồn tại | Giữ cấu phần hoặc năng lực theo ranh giới cam kết được chọn | Không hứa “đã giữ thành phẩm” nếu chỉ có khả năng sản xuất |
| Nhiều kho, không cho chia một dòng | Đủ tổng nhưng không có một kho đủ | Chỉ giữ khi có phương án một nguồn hợp lệ | Kiểm tra khả thi trước ưu tiên kho gần/rẻ |

### 5.2. Phương thức tiền ảnh hưởng thời hạn, không tự quyết định quyền hàng

Trả bằng thẻ, chuyển khoản, ví hoặc COD có thể có thời gian chờ và mức chắc chắn khác nhau theo hợp đồng thực tế. Chính sách phải gắn mốc với **bằng chứng tiền cụ thể**, không chỉ tên phương thức.

Ví dụ, “đã mở phiên trả tiền” không đồng nghĩa đã thu; “đã xác thực người trả” không đồng nghĩa giao dịch thành công; “đã giao COD” không tự chứng minh đã thu hộ. Khi cần phân biệt giữ hạn mức và thu thành công, mô tả riêng từng mức thay vì gọi chung là “paid”.

Một phép kiểm tra đúng cho BA là hỏi: **Nếu tiền tới ngay trước hoặc sau hạn giữ một khoảng rất ngắn, ai có quyền với hàng, ai có quyền nhận tiền và khách sẽ được báo gì?** Nếu câu trả lời chỉ là “cứ dựa vào thời gian thanh toán”, đặc tả còn thiếu nguồn thời gian, bằng chứng và cách xử lý quyền đã cấp cho người khác.

### 5.3. Chỉ thay chính sách ở ranh giới được kiểm soát

Nếu cửa hàng đổi chính sách giữ từ lúc checkout sang lúc nhận đơn, quyền đang còn hạn không được mất âm thầm. Cần phiên bản chính sách, phạm vi áp dụng cho lần mua mới hay cả lần đang chạy, cách chuyển tiếp và thông báo. Không áp thời hạn mới cho quyền cũ chỉ vì màn hình đọc cấu hình mới nhất.

## 6. Định nghĩa một quyền giữ có thể bàn giao

### 6.1. Hợp đồng tối thiểu

| Nhóm dữ liệu | Cần thể hiện | Ý nghĩa cho mốc giữ |
| :--- | :--- | :--- |
| Chủ thể và phạm vi | Người có quyền, cửa hàng/kênh, lần xác nhận mua | Không để một khách dùng hoặc xem quyền của khách khác |
| Căn cứ | Phiên bản giỏ/checkout, chính sách giữ | Biết đã giữ cho cấu hình nào, theo điều kiện nào |
| Đích hàng | Dòng, biến thể, đơn vị tính, lượng | Không giữ 1 sản phẩm ở cấp tên chung rồi giao nhầm biến thể |
| Nguồn | Nguồn cấp quyền hoặc tập nguồn hợp lệ | Có thể chứng minh nguồn không bị dùng hai lần |
| Thời gian | Lúc có hiệu lực, hạn, quy tắc gia hạn | Tránh lấy thời gian mở trang làm thời gian cấp quyền |
| Kết quả | Có hiệu lực, không đủ nguồn, chờ xác minh hoặc đã kết thúc | Không biểu diễn “đang xử lý” thành “đã giữ” |
| Chuyển tiếp | Đơn/dòng đích, lượng chuyển và bằng chứng | Giữ được liên hệ khi cam kết hình thành |
| Kết thúc | Lý do, phạm vi, quyết định giải phóng/tiêu dùng | Không chỉ cập nhật con số khả dụng không có nguồn gốc |

Không phải bài học này yêu cầu một bảng dữ liệu với đúng tên trường như trên. Điều bắt buộc là các câu hỏi nghiệp vụ đó phải có lời giải có thể kiểm tra bằng hồ sơ hoặc quan sát kết quả.

### 6.2. Tách dòng, lượng và phiên bản

Giả sử quyền H1 giữ 2 áo size M và 1 bình cho checkout v7. Khách đổi thành 1 áo size L và 1 bình ở v8. Không được coi H1 vẫn bảo vệ toàn bộ v8 chỉ vì tổng số dòng không đổi.

Có thể chọn một trong các chính sách chỉnh sửa được kiểm soát:

- **Điều chỉnh chênh lệch:** chỉ giải phóng phần M không còn cần và cấp quyền phần L theo kiểm tra hiện tại; bình vẫn được bảo vệ nếu điều kiện nguồn không đổi.
- **Cấp phương án thay thế rồi chuyển:** xác nhận toàn bộ phương án mới, sau đó kết thúc phương án cũ theo một quyết định không làm nhân đôi quyền.
- **Bỏ quyền cũ rồi xin lại:** có thể làm khách mất cả phần bình từng được giữ; nếu chọn phải nói rõ hệ quả trước khi họ đổi, không giả vờ mọi quyền cũ vẫn còn.

BA phải chỉ rõ khi điều chỉnh thất bại thì giữ phương án cũ, hủy toàn bộ hay yêu cầu khách chọn lại. Không để mỗi nguồn hàng tự trả lời khiến bản checkout vừa không đúng phương án cũ vừa chưa đủ phương án mới.

### 6.3. Giữ hàng và giữ ưu đãi là hai tài nguyên

Với mã giảm giá còn một lượt, giữ được hàng không chứng minh còn quyền dùng mã. Nếu tổng phải trả chỉ hợp lệ khi có mã, cửa chấp nhận phải kiểm chứng cả nguồn hàng lẫn quyền ưu đãi theo chính sách.

Nếu một trong hai không đạt, các phương án hợp lệ gồm chờ khách xác nhận lại mức giá khác, chọn cấu hình khác hoặc dừng và giải phóng phần đã giữ. Không được tự chấp nhận giá cao hơn, và không được giữ vô hạn hàng trong khi quyền dùng mã đã mất mà khách không biết.

## 7. Hạn giữ, gia hạn và kết thúc phải có ý nghĩa nghiệp vụ

### 7.1. Chọn hạn từ hành trình thực tế

Thời hạn phải đủ cho việc khách được yêu cầu làm, nhưng không dài đến mức làm mất cơ hội bán quá mức chấp nhận. Khi chốt, cần dữ liệu hoặc giả định kiểm chứng về:

- Thời gian khách nhập thông tin, đổi kênh thanh toán hoặc hoàn tất xác thực.
- Khoảng chậm khi lấy kết quả từ nguồn tiền và nguồn giữ.
- Rủi ro giữ hàng cuối bởi nhiều lần mua bỏ dở.
- Phần quyền phải được tiếp tục bảo vệ khi kết quả còn chưa rõ.
- Hành vi được coi là chủ động tiếp tục và giới hạn gia hạn.

Không suy một con số cố định từ nhà cung cấp rồi coi đó là chính sách thương mại. Thời hạn lưu khóa chống trùng, thời hạn phiên trả tiền và thời hạn quyền giữ tồn là ba thứ khác nhau; hết một loại không tự xóa hai loại còn lại.

### 7.2. Quy tắc ví dụ về hiệu lực

Một nhà bán giả định cấp giữ tại nguồn lúc 10:02, hạn tuyệt đối 10:12. Hệ thống quy định quyền có thể dùng để chấp nhận khi **thời điểm quyết định hiệu lực nhỏ hơn 10:12**; từ 10:12 trở đi, quyền tạm không còn đủ căn cứ nhận cam kết mới. Đây là quy ước của ví dụ, cần thống nhất khi nghiệm thu ranh giới.

Thông báo giải phóng có thể đến chậm hơn. Điều đó không tự cho quyền tạm hết hạn được sử dụng tiếp, nhưng cũng không cho phép một bản xử lý chậm giải phóng phần đã được chuyển sang đơn hợp lệ trước hạn. Cần kiểm tra **quyết định và phiên bản hiện tại**, không chỉ thấy đồng hồ cũ đã đến giờ.

Màn hình đếm ngược là lời giải thích cho khách, không là nguồn quyết định. Nếu điện thoại lệch giờ, quyền ở nguồn vẫn phải theo quy tắc đã công bố.

### 7.3. Khi đang thanh toán gần hết hạn

Có ba cách xử lý hợp lệ về mặt thiết kế nếu được đặc tả đầy đủ:

1. Không cho bắt đầu một thao tác cần thời gian dài khi quyền còn quá ngắn; yêu cầu làm mới phương án trước và nói rõ hệ quả.
2. Gia hạn có kiểm soát từ một sự kiện đã xác minh, có giới hạn và kết quả gia hạn rõ.
3. Không gia hạn, nhưng có luồng tiền muộn và phục hồi/hoàn phù hợp; không hứa chắc hàng trong toàn bộ giai đoạn chờ.

Không dùng cách “mỗi tín hiệu từ trình duyệt lại cộng thêm hạn” khi không có giới hạn. Đó có thể biến một quyền giữ ngắn thành khóa nguồn vô thời hạn. Ngược lại, không giải phóng chỉ vì khách không còn gửi tín hiệu nếu một quá trình đã được nhà bán nhận vẫn chưa xác định xong.

## 8. Ví dụ hoàn chỉnh: giữ trước thanh toán và chuyển sang cam kết đơn

### 8.1. Dữ kiện và chính sách đã chọn

Cửa hàng giả định bán hàng có sẵn, không nhận chờ trong ca này. Không giữ khi xem sản phẩm hoặc thêm giỏ. Khi checkout đủ phương án giao, khách được cấp một quyền giữ 10 phút cho bản xác nhận đó. Các dòng phải cùng đủ thì mới cấp kết quả “giữ thành công”; thất bại toàn phương án không được để lại quyền giữ mồ côi.

| Dòng | Hàng | Lượng | Giá một đơn vị | Tiền trước giảm |
| :--- | :--- | :---: | ---: | ---: |
| L1 | Áo M | 2 | 300.000 | 600.000 |
| L2 | Bình B | 1 | 200.000 | 200.000 |
| Tổng hàng | | 3 | | 800.000 |

Các giả định bổ sung:

- Giảm cấp đơn 80.000 đồng, phân bổ theo giá hàng: L1 nhận 60.000, L2 nhận 20.000.
- Tiền hàng thực trả là 720.000; phí giao một lần cho toàn đơn là 30.000; tổng 750.000.
- Mỗi áo có quyền tiền 270.000; bình có quyền tiền 180.000. Hai áo đồng nhất và việc phân bổ chia đều không có số lẻ trong ca này.
- Nguồn đủ điều kiện bán ban đầu có 6 áo M và 1 bình B; không có quyền giữ khác hoặc dự phòng chưa trừ.
- Khách A và B cùng nhìn thấy bình cuối. A được cấp quyền H-A lúc 10:02, hạn 10:12. B chưa có quyền giữ.
- A thanh toán theo phương thức mà ca này yêu cầu bằng chứng đã thu thành công trước khi nhận đơn. Khoản thu CH-A có giá trị 750.000; việc thu và nhận đơn không bị giả định là cùng một hành động.
- Nếu thu thành công nhưng chưa nhận được đơn, hồ sơ phải phục hồi theo cùng danh tính; nếu không thể nhận cam kết hợp lệ, ghi nghĩa vụ trả lại tiền theo nguồn thu, không tự tạo đơn thiếu hàng.

### 8.2. Nhật ký quyết định

| Mốc | Sự kiện/bằng chứng | Kết quả hàng phải giữ đúng | Kết quả đơn/tiền |
| :--- | :--- | :--- | :--- |
| 10:00 | A và B xem bình | Khả dụng vẫn 1; không tạo hai quyền từ lượt xem | Chưa nhận đơn |
| 10:01 | A thêm 2 áo và 1 bình vào giỏ | Khả dụng áo 6, bình 1 | Giá dự kiến chưa phải cam kết hàng |
| 10:02 | Checkout v7 của A đủ điều kiện; H-A cấp thành công | Giữ tạm áo 2, bình 1; khả dụng áo 4, bình 0 | Chưa chấp nhận đơn; hiển thị đúng hạn 10:12 |
| 10:03 | B xác nhận phương án cũng cần bình B | Không cấp bình thứ hai; nếu toàn phương án thất bại thì không để lại giữ áo của B | B nhận kết quả không đủ hàng và các lựa chọn cần xác nhận riêng |
| 10:06 | CH-A được xác minh thu thành công 750.000 | H-A vẫn còn hiệu lực, chưa cộng giữ mới | Hồ sơ A có tiền, chưa được suy thành “đơn đã nhận” chỉ từ thông báo tiền |
| 10:07 | Cửa chấp nhận xác minh H-A, v7, quyền giá/ưu đãi và CH-A | Lượng 2 áo + 1 bình chuyển từ giữ tạm sang bảo vệ đơn O-2201 | Chấp nhận đúng một O-2201 tổng 750.000 |
| 10:08 | A gửi lại cùng xác nhận vì không thấy phản hồi | Không tạo H-A thứ hai; không tăng giữ ở O-2201 | Trả kết quả liên kết O-2201, không tạo đơn hoặc khoản thu nghiệp vụ mới |
| 10:12 | Tác vụ xử lý hạn của giữ tạm H-A chạy | Không trả hàng của O-2201 về nguồn vì quyền đã chuyển hợp lệ | Đơn vẫn được bảo vệ, không tự hủy chỉ do hạn checkout cũ |
| Sau đó | Kho xuất hai áo và bình trong hai lần giao | Tiêu dùng đúng phần quyền theo từng lần xuất | Không tính thêm phí chỉ vì kho tách giao |

Tại mốc 10:07, tổng lượng được dành không đổi. Trước đó có 2 áo + 1 bình giữ tạm; sau đó có 2 áo + 1 bình bảo vệ đơn. Nếu báo cáo cùng cộng cả hai nhóm, đó là lỗi chuyển tiếp dù màn hình đầu đơn chỉ có một O-2201.

### 8.3. Đối chiếu hàng qua hai lần giao và một lần trả

Kho giao F1 gồm một áo và bình; F2 gồm áo còn lại. Khách sau đó trả một áo của F2. Chính sách ca này hoàn theo phân bổ lúc đặt, không hoàn phí giao và không xét lại mã cho phần giữ. Áo trả đã được kiểm tra đạt bán lại.

| Mốc | Áo vật lý theo phân loại | Áo bảo vệ đơn chưa xuất | Áo khả dụng cấp mới | Bình vật lý đủ điều kiện | Bình bảo vệ đơn chưa xuất | Bình khả dụng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Trước H-A | 6 | 0 | 6 | 1 | 0 | 1 |
| Sau nhận O-2201 | 6 | 2 | 4 | 1 | 1 | 0 |
| Xuất F1: 1 áo + 1 bình | 5 | 1 | 4 | 0 | 0 | 0 |
| Xuất F2: 1 áo | 4 | 0 | 4 | 0 | 0 | 0 |
| Nhận trả, chưa kiểm tra | 4 đạt + 1 chờ kiểm | 0 | 4 | 0 | 0 | 0 |
| Kiểm tra áo trả đạt bán lại | 5 | 0 | 5 | 0 | 0 | 0 |

Không cộng lại giữ tạm H-A ở các mốc sau nhận đơn. Cũng không khôi phục một quyền giữ giao hàng cũ chỉ vì nhận lại áo; hàng trả đi qua đánh giá chất lượng và quyết định nguồn bán mới.

Đối chiếu tiền:

```text
Hàng: 800.000 - 80.000 = 720.000
Tổng đã thu: 720.000 + 30.000 = 750.000
Hoàn một áo: 300.000 - 30.000 giảm đã phân bổ = 270.000
Thu ròng sau hoàn thành công: 750.000 - 270.000 = 480.000
Hàng khách giữ: áo 270.000 + bình 180.000 = 450.000
Hàng giữ cộng phí không hoàn: 450.000 + 30.000 = 480.000
```

Tiền hoàn 270.000 không phải căn cứ để tăng tồn. Nếu áo trả không đạt bán lại, tiền vẫn được hoàn theo giả định quyền lợi của ca, còn khả dụng áo sau trả vẫn 4; một áo nằm ở trạng thái không được bán. Phải tách nhánh chất lượng khỏi quyết định tiền.

### 8.4. Nhánh hết hạn và tiền đến muộn

Xét một **nhánh thay thế**, không cộng vào ca thành công trên: A không nhận được quyết định chấp nhận trước 10:12; H-A hết hiệu lực và chưa từng chuyển sang O-2201. Sau đó B nhận quyền hợp lệ cho bình cuối. Đến 10:13, nguồn tiền mới xác nhận một khoản thu của A thành công.

Kết quả phải thể hiện:

- Không tự phục hồi H-A để lấy bình đang thuộc quyền B.
- Không tạo đơn A được chấp nhận đủ hàng chỉ vì đã có tiền.
- Tách “tiền đã thu” khỏi “đơn đã được nhận”; hồ sơ A còn nghĩa vụ xử lý tiền hoặc phương án mới được khách đồng ý.
- Nếu không còn phương án được A chấp thuận, ghi đúng nghĩa vụ hoàn 750.000 liên kết khoản thu, theo dõi đang chờ/thành công và không tạo hai khoản hoàn khi nhận thông báo tiền lặp.
- Áo của A cũng được giải phóng đúng quyền nếu không nhận đơn, nhưng không giải phóng quyền của một ý định khác chỉ vì cùng mã hàng.

Nếu dữ liệu cho thấy đơn A đã được chấp nhận hợp lệ lúc 10:11 nhưng phản hồi bị mất, đó không phải nhánh hết hạn trên. Phải khôi phục bằng chứng O-2201 và bảo vệ quyền của A; một tác vụ quá hạn không được tước quyền đã chuyển. Hai nhánh có cùng màn hình “khách đang chờ” nhưng kết quả nghiệp vụ khác hẳn.

### 8.5. Bản bàn giao và lý do chọn thiết kế

Hồ sơ của ca chính cần cho người triển khai và người kiểm thử lần được từ lời hứa về đúng tác động:

| Điểm quyết định | Căn cứ và phạm vi | Kết quả bàn giao có thể kiểm chứng |
| :--- | :--- | :--- |
| Cấp giữ | Checkout v7, 2 áo M và 1 bình B, H-A hiệu lực từ 10:02 đến trước 10:12 | Một quyền đúng phương án; khả dụng 4 áo và 0 bình; chưa có cam kết đơn |
| Chấp nhận | H-A chưa hết, CH-A thu 750.000 đã xác minh, giá và quyền ưu đãi còn hợp lệ | Một O-2201 nhận 2 áo và 1 bình; lượng tạm chuyển thành bảo vệ đơn, không tăng tổng đã dành |
| Phát lại và hạn cũ | Cùng xác nhận lúc 10:08; tác vụ H-A cũ lúc 10:12 | Cùng O-2201, không thêm giữ/đơn/thu; hạn checkout không giải phóng lượng bảo vệ đơn |
| Thực hiện | F1 xuất 1 áo + 1 bình, F2 xuất 1 áo, từng chứng từ chỉ áp dụng một lần | Sau F2 vật lý còn 4 áo, không còn quyền chưa xuất; hai lần giao không nhân phí 30.000 |
| Hậu mãi | Trả áo thuộc F2, quyền tiền 270.000; bằng chứng chất lượng riêng | Hoàn thành công còn thu ròng 480.000; khả dụng áo là 4 khi chờ kiểm và 5 nếu đạt bán lại |
| Ngoại lệ thay thế | Không chấp nhận trước hạn, B nhận bình hợp lệ, A có thu 750.000 đến muộn | Không tước quyền B; một nghĩa vụ hoàn 750.000 nếu không có phương án mới được A đồng ý |

Bốn lựa chọn thiết kế giải thích vì sao các kết quả trên đi cùng nhau:

1. **Cấp ở checkout đủ điều kiện, không ở lượt xem:** lúc này phạm vi hàng và phương án phục vụ đã rõ hơn; thời hạn hữu hạn tránh biến giỏ bỏ dở thành khóa nguồn vô hạn. Đây là lựa chọn của ca, không phải mặc định cho mọi cửa hàng.
2. **Gắn H-A với v7 và chuyển quyền thay vì cấp chồng:** sửa biến thể hoặc lượng phải qua điều chỉnh có kiểm soát; tạo đơn chỉ đổi chủ thể nghĩa vụ nên không giữ thêm 2 áo và 1 bình lần nữa.
3. **Đánh giá hạn tại quyết định có thẩm quyền:** nguồn và phiên bản cho biết chấp nhận hay hết hạn đã thắng; bộ đếm hoặc thông báo đến sau không được tước quyền đã chuyển hợp lệ.
4. **Tách bằng chứng tiền, xuất và chất lượng:** thu muộn không tạo thêm bình, xuất có chứng từ tiêu dùng đúng quyền, hoàn tiền không tự chứng minh áo đã về và bán lại được. Nhờ vậy cả nhánh thành công lẫn thất bại đều đối chiếu được lượng và tiền.

## 9. Gửi lại, cạnh tranh và sự kiện đến sai thứ tự

### 9.1. Một lần mua, một tác động hàng

Cùng lần xác nhận, cùng nội dung gửi lại không được tạo thêm quyền giữ, gia hạn vô điều kiện hoặc tạo đơn mới. Phải đối chiếu ít nhất các sổ riêng:

| Sổ/bằng chứng | Điều cần chứng minh |
| :--- | :--- |
| Ý định xác nhận | Các lần truyền cùng trỏ một quyết định mua |
| Quyền hàng | Chỉ một tổng lượng hiệu lực đúng cấu hình |
| Quyền ưu đãi | Không trừ hạn mức hai lần nếu ca yêu cầu giữ mã |
| Đơn | Đúng một đơn được chấp nhận cho lần xác nhận đó |
| Tiền | Không có thêm tác động nghiệp vụ do phát lại; phát hiện riêng khoản thu thật thứ hai nếu có |

Một đơn duy nhất chưa đủ chứng minh giữ tồn đúng. Có thể có một O-2201 nhưng hai quyền H1/H2 vẫn khóa tổng 4 áo và 2 bình. Ngược lại, không được gộp hai lần mua mới thực sự chỉ vì cùng khách, cùng giỏ hoặc cùng số tiền; lần mua mới cần danh tính mới và kiểm tra nguồn hiện tại.

### 9.2. Hết hạn cạnh tranh với chấp nhận

Với cùng phần hàng, đặc tả phải chọn được một quyết định hiệu lực:

- **Chấp nhận thắng hợp lệ:** quyền đã được chuyển sang đơn; xử lý hết hạn cũ không có tác động giải phóng.
- **Hết hạn thắng:** quyền tạm không còn cho phép nhận cam kết; muốn tiếp tục phải kiểm chứng nguồn và quyền mới, không ép kết quả thành công cũ.
- **Chưa rõ quyết định nào hiệu lực:** giữ hồ sơ cần xác minh, chặn tác động tài nguyên mới không an toàn; không dùng nhãn “thất bại” cho tiện để chạy lại từ đầu.

Thời gian nguồn báo về, thời gian nhận thông báo và thời gian quyết định có hiệu lực phải được phân biệt. Không phải mọi hệ thống đối tác đều cung cấp cùng loại dấu thời gian; nếu hợp đồng không đủ bằng chứng để phân xử thì phải thể hiện ngoại lệ, không tự bịa thứ tự.

### 9.3. Không cho bản tin cũ giải phóng quyền mới

Ví dụ A có quyền H-A phiên 1, đổi phương án và nhận phiên 2. Một thông báo hết hạn phiên 1 đến sau không được giải phóng lượng đang bảo vệ phiên 2. Cần kiểm tra đúng danh tính quyền, phiên bản và phần số lượng.

Tương tự, thông báo hủy của checkout trước đó không được hủy đơn đã chấp nhận nếu đó không phải một yêu cầu hủy đơn hợp lệ. Đổi ranh giới từ trước chấp nhận sang sau chấp nhận đồng nghĩa điều kiện và hệ quả đã khác.

## 10. Các trường hợp biên phải quyết định trước khi triển khai

| Tình huống | Quy tắc cần chốt | Kết quả không được chấp nhận |
| :--- | :--- | :--- |
| Giỏ có một dòng không đủ | Giữ từng dòng hay toàn phương án; phần thành công có được bảo vệ trong lúc khách chọn lại không? | Báo giữ thành công cả giỏ dù thiếu một dòng |
| Khách giảm số lượng | Lượng giảm được giải phóng từ quyền nào, có thay hạn phần còn lại không? | Xóa toàn quyền rồi tự làm mất phần còn cần mà không báo |
| Khách tăng lượng | Kiểm tra và cấp thêm theo nguồn hiện tại; thất bại xử lý thế nào? | Tự coi quyền cũ bao phủ cả lượng tăng |
| Đổi địa chỉ/kênh giao | Phương án nguồn cũ có còn đủ điều kiện không, chuyển quyền ra sao? | Giữ ở nguồn không giao được nhưng vẫn hứa chắc |
| Một dòng chia nhiều kho | Có được chia không, mỗi phần bao nhiêu, phí và lịch nào đã được xác nhận? | Đủ tổng là chấp nhận bất kể chính sách giao |
| Combo chia sẻ cấu phần | Giữ cấu phần hay thành phẩm, có dùng chung nguồn với hàng bán lẻ không? | Mỗi dạng bán tự giữ “món cuối” độc lập |
| Mã ưu đãi hết lượt trong lúc chờ | Có quyền mã đã bảo vệ chưa; cần xin xác nhận lại giá không? | Tự tăng tiền phải trả rồi giữ hàng theo giá mới |
| Kho phát hiện hàng hỏng sau nhận đơn | Chuyển ngoại lệ thực hiện; nguồn thay thế/quyền hủy theo chính sách | Lặng lẽ xóa giữ của đơn và báo hết hạn checkout |
| Khách chưa đăng nhập đổi thiết bị | Cách chứng minh quyền tiếp tục đúng lần mua | Cấp hai quyền hoặc tiết lộ đơn từ một mã đoán được |
| Nguồn giữ gián đoạn | Có được nhận đơn có điều kiện không; lời hứa và giới hạn rủi ro nào? | Dùng tồn cache làm bằng chứng giữ thành công |
| Cần can thiệp thủ công | Ai được giải phóng, đổi nguồn; kiểm tra nghĩa vụ nào trước khi làm? | Nhân viên giải phóng chỉ vì “chờ lâu” khi đơn đã nhận |
| Tồn trở lại do hàng trả | Khi nào chất lượng cho phép nguồn bán tăng, có tự cấp quyền cho khách chờ không? | Hoàn tiền hoặc đăng ký trả tự tăng khả dụng |

Các câu hỏi này phải được giải theo chủ đề mốc giữ, không biến bài thành thiết kế toàn bộ kho hoặc cổng tiền. BA cần đủ hệ quả liên quan để không chốt một mốc chỉ đúng ở màn hình mà sai ở số lượng và quyền lợi.

## 11. Đặc tả hiển thị và hỗ trợ vận hành

### 11.1. Khách phải hiểu mình đang có quyền gì

Một thông điệp nên chứa đúng mức chắc chắn và hành động tiếp theo:

| Trạng thái thật | Cách diễn đạt phù hợp với ví dụ | Cách diễn đạt gây hiểu nhầm |
| :--- | :--- | :--- |
| Chỉ xem/giỏ tham khảo | “Hàng được kiểm tra lại khi xác nhận; giỏ chưa giữ hàng.” | “Đã có hàng của bạn” |
| Giữ đã cấp | “Đã giữ 2 áo M và 1 bình cho lần xác nhận này đến 10:12.” | Bộ đếm chạy dù chưa nhận kết quả cấp quyền |
| Cấp giữ còn chờ xác minh | “Đang kiểm tra quyền hàng, chưa xác nhận giữ thành công.” | “Còn hàng, cứ trả tiền” |
| Quyền đã hết, chưa có đơn | “Quyền giữ trước đã hết; kiểm tra lại phương án trước khi tiếp tục.” | Giữ nút mua như thể quyền cũ còn nguyên |
| Đã nhận đơn | “Đơn O-2201 đã được chấp nhận; theo dõi tiến độ đơn.” | Tiếp tục cảnh báo đơn sẽ mất vì bộ đếm checkout cũ |
| Có tiền, chưa xác định đơn | “Đang đối chiếu giao dịch của lần xác nhận này; không tạo lần mua mới để thử lại.” | “Đặt thất bại” khi chưa có bằng chứng cuối |

Khi chỉ một phần phương án thay đổi, thông điệp phải nêu phần đó. “Giỏ đã đổi” không đủ nếu khách cần biết chiếc bình mất quyền còn áo vẫn được giữ đến mốc nào.

### 11.2. Nhân viên cần xem được mối liên hệ

Màn hình hỗ trợ nên trả lời theo một lần xác nhận:

- Quyền nào đã được cấp, lượng bao nhiêu, nguồn và hạn nào?
- Quyền đang tạm, đã chuyển sang đơn, đã giải phóng hay đã tiêu dùng?
- Có quyết định nhận đơn, hủy hoặc ngoại lệ nào đang hiệu lực?
- Kết quả tiền nào đã được xác minh và nghĩa vụ tiền nào còn mở?
- Những lần gửi lại có tạo thêm tác động không?
- Thao tác tiếp theo nào được phép, cần phê duyệt hoặc bị chặn?

Không nhất thiết hiển thị toàn bộ dữ liệu khách và thanh toán cho mọi người. Nhân viên kho cần phạm vi hàng và việc chuẩn bị; người đối soát tiền cần chứng từ tiền. Mã tham chiếu giúp truy vết không phải lý do công khai thông tin nhạy cảm hoặc cho phép bỏ qua quyền truy cập.

### 11.3. Thay đổi mốc phải có dấu vết quyết định

Khi rút ngắn hạn, gia hạn, chuyển nguồn hoặc giải phóng thủ công, cần lưu ai hoặc quy tắc nào quyết định, căn cứ, phần lượng, trước/sau và phạm vi ảnh hưởng. Nếu khách đã có cam kết, việc đổi nguồn không tự cho phép đổi giá, giảm lượng hoặc lùi thời hạn giao mà không qua chính sách tương ứng.

## 12. Bộ tiêu chí nghiệm thu cho chính sách mốc giữ

Các tiêu chí sau dùng dữ kiện O-2201 và các nhánh đã tách. Chúng kiểm tra kết quả nghiệp vụ, không bắt buộc một cách cài đặt.

| Mã | Cho trước / Khi | Kết quả phải quan sát được |
| :--- | :--- | :--- |
| AC01 | A và B chỉ xem bình cuối, chưa ai có quyền | Cả hai lượt xem không làm khả dụng giảm và không tạo hai quyền giữ |
| AC02 | A thêm giỏ theo chính sách không giữ ở giỏ | Giỏ lưu nhu cầu; khả dụng bình vẫn 1; khách không được thông báo đã giữ |
| AC03 | Checkout v7 của A đủ điều kiện và H-A cấp thành công lúc 10:02 | Giữ đúng 2 áo + 1 bình, hạn 10:12; khả dụng 4 áo, 0 bình |
| AC04 | B yêu cầu toàn phương án có bình sau H-A | B không có bình thứ hai; phương án thất bại không để lại giữ áo mồ côi |
| AC05 | A gửi lại cùng yêu cầu cấp quyền và nội dung | Tổng lượng H-A không tăng; hạn không tự kéo dài nếu chính sách không cho phép |
| AC06 | A đổi biến thể dưới cùng danh tính bản xác nhận cũ | Hệ thống không coi quyền M cũ bảo vệ L mới; trả xung đột hoặc luồng chỉnh sửa đúng quy tắc |
| AC07 | CH-A đã thu, chưa có bằng chứng chấp nhận | Hiển thị tách tiền và đơn; không tự tạo kết quả đơn thành công từ thông báo tiền |
| AC08 | Cửa chấp nhận ra quyết định hợp lệ trước hạn | O-2201 được bảo vệ 2 áo + 1 bình; quyền tạm và quyền đơn không bị cộng đôi |
| AC09 | A gửi lại sau nhận đơn vì mất phản hồi | Kết quả trỏ O-2201, không thêm đơn, quyền giữ, lượt mã hoặc lần thu nghiệp vụ |
| AC10 | Hết hạn cũ chạy sau khi quyền đã chuyển | Không giải phóng hàng thuộc O-2201; quyết định cũ không ghi đè phiên bản mới |
| AC11 | Quyền tạm hết trước khi có quyết định nhận đơn | Không dùng quyền hết hiệu lực để nhận cam kết; kiểm chứng nguồn mới theo chính sách |
| AC12 | B đã nhận quyền sau hết hạn, tiền A mới được xác minh | Không tước quyền B; hồ sơ A có nhánh xử lý tiền và không hứa đủ hàng giả |
| AC13 | Một lần xuất F1 có 1 áo và 1 bình, thông báo gửi lại | Vật lý và quyền chưa xuất chỉ giảm đúng một lần theo chứng từ nguồn |
| AC14 | Khách trả áo và đã được hoàn 270.000, hàng chưa kiểm tra | Chưa tăng khả dụng; tiền hoàn không thay bằng chứng chất lượng |
| AC15 | Áo trả được xác nhận đạt bán lại | Khả dụng áo tăng đúng 1, không khôi phục quyền giao cũ; thu ròng vẫn 480.000 |
| AC16 | Nguồn cấp quyền chưa trả kết quả chắc chắn | Không báo “đã giữ”; có đường tra cứu cùng hồ sơ và giới hạn thao tác tránh tác động trùng |

Có thể bổ sung các kiểm tra biên đúng tại 10:12, lệch giờ thiết bị, thông báo cũ, can thiệp thủ công và chỉnh sửa giỏ trong lúc cấp quyền đang chạy. Điều quan trọng là mỗi phép thử có dữ kiện đủ để biết quyết định nào hợp lệ, không chỉ mong một nhãn giao diện.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Gọi kiểm tra tồn thành “giữ hàng” | Khách tin có quyền nhưng người khác vẫn lấy được món cuối | Tách kết quả kiểm tra và kết quả cấp quyền; chỉ thông báo giữ khi có bằng chứng hiệu lực |
| Mọi lượt thêm giỏ tự giữ vô hạn | Hàng bị khóa bởi người bỏ dở | Chọn mốc có chủ đích, thời hạn và giới hạn; không để hoạt động giao diện gia hạn vô điều kiện |
| Chỉ giữ khi kho lấy hàng dù đã hứa chắc trước đó | Nhiều đơn hợp lệ tranh cùng nguồn | Bảo vệ nghĩa vụ tại hoặc trước cửa chấp nhận, hoặc công bố rõ mô hình nhận chờ có điều kiện |
| Giữ theo tên sản phẩm không theo biến thể | Có áo nhưng sai size khách đã chốt | Gắn quyền với dòng, biến thể, lượng và đơn vị tính cụ thể |
| Gán kho rồi trừ thêm một lượt giữ | Tổng dành vượt nghĩa vụ thật, nguồn bán bị thiếu giả | Gán nguồn là cụ thể hóa/chuyển quyền, kiểm chứng không cộng cha và con |
| Lấy giờ đếm ngược trên điện thoại làm quyết định | Thiết bị lệch giờ gây tranh chấp quyền | Nêu nguồn và quy ước hiệu lực; UI chỉ phản ánh kết quả đã xác minh |
| Hết hạn checkout giải phóng cả đơn đã nhận | Đơn đang chờ giao mất nguồn bất ngờ | Kiểm tra trạng thái chuyển và phiên bản trước khi giải phóng |
| Cứ có tiền là tạo đơn dù đã hết quyền | Bán vượt tồn hoặc tước quyền người mua sau | Tách quyết định tiền và đơn, có nhánh phục hồi/bù theo bằng chứng |
| Giữ được hàng thì coi ưu đãi cũng chắc chắn | Khách bị tăng tiền hoặc mất quyền ở cuối bước | Kiểm chứng và bảo vệ riêng hạn mức ưu đãi khi tổng giá phụ thuộc nó |
| Một đơn là đủ chứng minh chống trùng | Hai quyền giữ có thể còn song song dưới một đơn | Đối chiếu riêng ý định, quyền hàng, mã, đơn và tiền |
| Đóng trình duyệt là giải phóng ngay | Một luồng tiền đang chạy có thể mất hàng trước khi được xử lý | Kết thúc theo sự kiện có thẩm quyền và quy tắc hiệu lực, không chỉ sự im lặng của khách |
| Hoàn tiền xong là cộng hàng bán lại | Hàng chưa về hoặc còn lỗi được bán tiếp | Tách cho phép trả, nhận thực tế, chất lượng, nhập bán và tiền |

Không chỉ sửa câu chữ ở màn hình. Mỗi lỗi cần một tiêu chí và bằng chứng tại nơi quyết định quyền hiệu lực, nếu không các kênh khác vẫn có thể lặp lại cùng sai sót.

## Bài thực hành

### Bài 1. Chọn mốc cho một hàng thông thường

**Dữ kiện:** Cửa hàng không giữ ở giỏ. Mã C có 5 chiếc đủ điều kiện; khách A thêm 3 vào giỏ lúc 09:00 nhưng chưa mở checkout. Lúc 09:05, B đã được chấp nhận mua 4 và chưa xuất. Không có dự phòng hoặc quyền khác. A mở checkout lúc 09:06 và yêu cầu đủ 3, không đồng ý nhận một phần.

**Yêu cầu:** Tính khả dụng từng mốc; xác định A có quyền đòi 3 chiếc vì đã thêm giỏ trước không; đề xuất kết quả checkout và một câu thông báo đúng mức cam kết.

<details>
<summary>Tự đối chiếu bài 1</summary>

Lúc 09:00, khả dụng vẫn 5 vì giỏ không cấp quyền. Sau khi B được nhận và bảo vệ 4, khả dụng còn 1. A không có quyền ưu tiên 3 chỉ từ thời gian thêm giỏ. Checkout của A phải báo không đủ toàn phương án, không cấp giữ thành công cho 3 và không tự hạ thành 1. Có thể đề nghị A chọn lại: “Giỏ trước chưa giữ hàng. Hiện chỉ có thể kiểm tra phương án tối đa 1 chiếc; hãy xác nhận lại số lượng nếu muốn tiếp tục.” Lời đề nghị không tự trở thành quyền giữ 1; nếu A đồng ý, cần cửa kiểm chứng/cấp quyền theo chính sách hiện tại.

</details>

### Bài 2. Hết hạn và tiền đến sau

**Dữ kiện:** A có quyền tạm 1 bình từ 14:00 đến trước 14:10. Chưa có quyết định chấp nhận đơn. Quyền hết hiệu lực, sau đó B nhận hợp lệ bình đó. Tới 14:11, nguồn tiền xác nhận đã thu 200.000 đồng của A. Các thông báo cùng khoản thu đến ba lần. Nhà bán không nhận chờ; A không chọn sản phẩm thay thế.

**Yêu cầu:** Nêu quyền hàng của A và B; số tiền nghĩa vụ phải trả lại A; tác động của ba thông báo; phân biệt với trường hợp có bằng chứng đơn A đã được chấp nhận lúc 14:09.

<details>
<summary>Tự đối chiếu bài 2</summary>

Ở nhánh đã cho, A không còn quyền hàng; B có quyền hợp lệ và không bị tước. A có một khoản thu thành công 200.000 nhưng không có đơn được nhận. Không có phương án được A đồng ý thì ghi một nghĩa vụ hoàn 200.000 liên kết khoản thu, theo dõi các lần thử và kết quả, không tạo ba nghĩa vụ vì có ba thông báo. Khi khoản hoàn đang chờ, phải bảo vệ hạn mức tương ứng và không tạo mã mới để hoàn thêm chỉ do nhận lặp.

Nếu có bằng chứng đơn A được chấp nhận hợp lệ lúc 14:09, quyền đã chuyển trước hạn. Tác vụ hết hạn không được giải phóng phần đó; việc B được cấp cùng bình là ngoại lệ phải điều tra, không được lấy thông báo muộn của A làm lý do xóa cam kết A. Phải đối chiếu quyết định, phiên bản và nguồn để xử lý, không giả định chỉ khách nhìn thấy phản hồi mới có quyền.

</details>

### Bài 3. Điều chỉnh checkout và giữ từng phần

**Dữ kiện:** H3 đang giữ 2 áo M và 1 bình cho checkout v3, còn hạn đến 16:20. Vào 16:15 khách muốn 3 áo M và giữ nguyên bình. Nguồn chỉ còn cấp thêm được 0 áo. Chính sách đã công bố: điều chỉnh tăng thất bại thì giữ nguyên phương án cũ đến hạn cũ; không tự gia hạn và không nhận số lượng thiếu. Cùng yêu cầu tăng được gửi lại hai lần. Khách chưa xác nhận mua phương án cũ.

**Yêu cầu:** Lập kết quả quyền sau các lần gửi; đề xuất thông báo; xác định có được ghi đơn 3 áo, đơn 2 áo hoặc tăng hạn đến 16:25 không.

<details>
<summary>Tự đối chiếu bài 3</summary>

H3 vẫn giữ 2 áo M và 1 bình cho v3 đến 16:20. Không có thêm quyền cho áo thứ ba; các bản gửi lại cùng nội dung không thay đổi kết quả và không kéo dài hạn. Thông báo cần nêu “Không tăng thêm được áo. Phương án cũ 2 áo M và 1 bình vẫn được giữ đến 16:20; bạn cần xác nhận nếu muốn mua phương án này.” Không được ghi đơn 3 áo vì thiếu quyền; cũng không tự ghi đơn 2 áo vì khách chưa chấp nhận phương án cũ sau phản hồi. Không có căn cứ tăng hạn đến 16:25. Nếu khách quay lại sau 16:20, phải kiểm chứng lại, không dùng H3 đã hết để hứa hàng.

</details>

### Bài 4. Bàn giao mốc giữ cho đơn có ưu đãi và hậu mãi

**Dữ kiện:** Cửa hàng cấp giữ tại checkout đủ điều kiện, thời hạn tuyệt đối 12 phút. Phiên PI-44 cần 2 áo giá 250.000 một chiếc và 1 bình giá 100.000. Giảm cấp đơn 60.000 phân bổ theo giá hàng: 50.000 cho hai áo, 10.000 cho bình. Phí giao 20.000 cho toàn đơn; không hoàn phí và không xét lại ưu đãi khi trả một phần. Hàng ban đầu: 4 áo đạt bán và 1 bình; không có quyền khác. PI-44 được giữ lúc 11:00, thu thành công trước hạn, được nhận đơn lúc 11:08; phản hồi nhận đơn bị mất và khách gửi lại lúc 11:09. Hai lần giao lần lượt mang một áo + bình, rồi áo còn lại. Khách trả một áo của lần giao sau; áo trả chưa kiểm tra.

**Yêu cầu:** Viết chính sách ngắn cho lúc xem/giỏ/checkout/nhận đơn/xuất/trả; đối chiếu hàng và tiền; nêu kết quả khi tác vụ hạn 11:12 chạy; viết ba tiêu chí bảo vệ trước gửi lại, hết hạn cũ và tăng tồn sai từ hoàn tiền.

<details>
<summary>Tự đối chiếu bài 4</summary>

**Chính sách:** Xem và giỏ chưa cấp quyền. Checkout đủ điều kiện cấp một quyền cho đúng phiên bản và nguồn, có hạn đến trước 11:12. Tại 11:08 kiểm chứng quyền và tiền để nhận một đơn, chuyển quyền tạm sang bảo vệ nghĩa vụ mà không trả về nguồn chung. Xuất từng phần tiêu dùng quyền tương ứng cùng biến động vật lý; nhận trả chưa kiểm tra không tạo nguồn bán mới. Một quyền ưu đãi nếu có hạn mức phải được kiểm chứng riêng, không suy từ quyền hàng.

**Tiền:** Hàng trước giảm 600.000; sau giảm 540.000; tổng thu 560.000. Mỗi áo thực trả 225.000, bình 90.000. Hoàn một áo theo chính sách là 225.000; sau hoàn thành công thu ròng 335.000, bằng áo khách giữ 225.000 + bình 90.000 + phí 20.000. Gửi lại lúc 11:09 không tạo thêm đơn, giữ, lượt ưu đãi hoặc tác động thu.

| Mốc | Áo vật lý theo phân loại | Quyền áo chưa xuất | Áo khả dụng | Bình vật lý đạt | Quyền bình chưa xuất | Bình khả dụng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ban đầu | 4 | 0 | 4 | 1 | 0 | 1 |
| Sau giữ/nhận đơn | 4 | 2 | 2 | 1 | 1 | 0 |
| Sau giao đầu | 3 | 1 | 2 | 0 | 0 | 0 |
| Sau giao sau | 2 | 0 | 2 | 0 | 0 | 0 |
| Sau nhận trả chưa kiểm | 2 đạt + 1 chờ kiểm | 0 | 2 | 0 | 0 | 0 |

Tác vụ 11:12 không giải phóng hàng đang bảo vệ đơn vì quyền đã chuyển. Ba tiêu chí có thể viết:

1. Cho trước lần mua PI-44 đã có đơn được chấp nhận nhưng phản hồi mất, khi phát lại đúng xác nhận lúc 11:09, thì kết quả vẫn liên kết một đơn và tổng quyền không tăng.
2. Cho trước quyền đã chuyển lúc 11:08, khi xử lý hạn checkout 11:12, thì lượng bảo vệ đơn không giảm và không cấp lại chiếc bình cho khách khác.
3. Cho trước nhận lại một áo chưa có kết quả chất lượng và khoản hoàn 225.000 đã thành công, khi tính nguồn bán, thì khả dụng áo vẫn 2; chỉ quyết định đạt bán lại sau đó mới cho tăng đúng 1.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phép kiểm tra tồn thành công không đủ để hiển thị “đã giữ cho bạn”?
2. Trong mô hình bán hàng có sẵn không nhận chờ, giữ lần đầu khi kho chuẩn bị có thể quá muộn trong trường hợp nào?
3. Khi quyền giữ tạm chuyển sang bảo vệ đơn, vì sao khả dụng không được giảm thêm cùng số lượng một lần nữa?
4. Quyền tạm hết hạn, khách có tiền đã thu và chưa có quyết định nhận đơn: vì sao không được tự phục hồi quyền chỉ từ bằng chứng tiền?
5. Một lần thử thanh toán thất bại có luôn cho phép giải phóng giữ ngay không? Cần kiểm tra gì?
6. Vì sao nhận lại một đơn vị hàng và hoàn thành công tiền của đơn vị đó vẫn có thể chưa làm khả dụng tăng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Kiểm tra chỉ đánh giá điều kiện tại một mốc; nó chưa loại phần hàng khỏi nguồn có thể cấp cho người khác. Chỉ kết quả cấp quyền có hiệu lực, đúng cấu hình, phạm vi và hạn mới là căn cứ thông báo giữ.
2. Khi cửa hàng đã nhận nghĩa vụ giao chắc chắn trước đó mà chưa có bảo vệ nguồn tương đương. Nhiều đơn có thể cùng được hứa một món cuối; gán kho lúc chuẩn bị không sửa được cam kết đã vượt nguồn. Nếu nhận chờ được phép thì phải đặc tả đó là mô hình khác, không gọi là đã bảo đảm hàng sẵn.
3. Cùng phần hàng đã bị loại khỏi nguồn cấp mới từ lúc giữ tạm. Chuyển sang đơn chỉ chuyển nhóm hoặc chủ thể bảo vệ; trừ thêm sẽ đếm cả quyền cũ và quyền mới, tạo thiếu hàng giả.
4. Tiền chứng minh một sự thật tài chính, không cấp lại nguồn có thể đã thuộc người khác. Phải xác minh quyết định cũ và quyền hiện tại; nếu không thể nhận cam kết hợp lệ, xử lý phương án mới được khách chấp thuận hoặc nghĩa vụ hoàn theo nguồn thu, không tước quyền đã cấp hợp lệ cho người khác.
5. Không luôn. Cần phân biệt lần thử với ý định mua, quyền còn hạn, quyết định nhận đơn đã có hay chưa và chính sách cho thử tiền lại. Giải phóng chỉ vì một lần thử thất bại có thể tước hàng của một hồ sơ vẫn được phép tiếp tục hoặc của đơn đã nhận.
6. Nhận trả, quyết định chất lượng và kết quả tiền là các bằng chứng khác nhau. Hàng có thể còn chờ kiểm hoặc hỏng; chỉ phần được xác nhận đủ điều kiện bán mới tăng nguồn cấp mới, và không khôi phục nghĩa vụ giao cũ đã hoàn thành.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mốc xem, giỏ, checkout và xác nhận nêu đúng lời hứa, phân biệt tham khảo với quyền đã cấp.
- [ ] Sự kiện cấp quyền chỉ ra chủ thể, bản xác nhận, biến thể, lượng, đơn vị tính và nguồn đủ điều kiện.
- [ ] Không báo “đã giữ” nếu kết quả nguồn còn chưa rõ; có cách tra cứu cùng hồ sơ thay vì tạo tác động mới.
- [ ] Hạn bắt đầu từ lúc cấp quyền, có nguồn thời gian và quy ước ranh giới rõ; thao tác giao diện không gia hạn vô hạn.
- [ ] Chỉnh sửa dòng, lượng, địa chỉ hoặc cách giao xác định phần giữ còn hợp lệ và kết quả nếu điều chỉnh thất bại.
- [ ] Cửa chấp nhận kiểm chứng quyền hàng, giá/quyền ưu đãi và mức bằng chứng tiền đúng chính sách của ca.
- [ ] Chuyển quyền tạm sang đơn không trả về nguồn chung hoặc cộng chồng quyền; tổng đã dành bảo toàn.
- [ ] Ca tranh đơn vị cuối có đúng một quyền hiệu lực; phương án thất bại không để lại phần giữ mồ côi.
- [ ] Gửi lại cùng xác nhận không thêm đơn, giữ, lượt mã, thu hoặc gia hạn ngoài chính sách; mua mới thực sự được phân biệt.
- [ ] Hết hạn và chấp nhận cạnh tranh có kết quả hiệu lực kiểm chứng được; bản tin cũ không giải phóng quyền phiên mới hoặc đơn đã nhận.
- [ ] Tiền đến muộn được đối chiếu riêng, không tước nguồn của khách khác; nghĩa vụ hoàn và khoản hoàn đang chờ không bị tạo trùng.
- [ ] Xuất, hủy và nhận trả tác động đúng phần; chỉ chất lượng đạt bán lại mới tăng khả dụng, tiền hoàn không thay bằng chứng hàng.

## Bản bàn giao ngắn cần có

Một đặc tả mốc giữ đủ dùng phải nêu được: lời hứa ở từng bước; sự kiện cấp quyền và dữ kiện phải có; phạm vi dòng–lượng–nguồn; thời hạn và gia hạn; cửa chuyển sang cam kết đơn; các sự kiện giải phóng/tiêu dùng; nguyên tắc gửi lại và cạnh tranh; xử lý tiền không đi cùng kết quả đơn; nội dung khách nhìn thấy; bằng chứng để nhân viên hỗ trợ và kiểm thử phân xử.

Câu chốt của bài là: **giữ tồn phải bắt đầu ở mốc phù hợp với lời hứa, và phải kết thúc theo đúng quyền đã có hiệu lực**. Giữ thật sớm nhưng không giải phóng đúng sẽ làm mất cơ hội bán. Giữ quá muộn sau khi đã hứa chắc sẽ tạo thiếu hàng. Không thể chọn mốc đúng nếu bỏ qua dòng hàng, phiên bản mua, thời hạn, ưu đãi, tiền và cách quyền được chuyển thành nghĩa vụ giao.

## Tài liệu tham khảo

1. [commercetools — Reserve stock on Cart](https://docs.commercetools.com/guides/reserve-stock-on-cart): Tra mô hình giữ trên giỏ, thời hạn và kết quả thay đổi quyền để đối chiếu một lựa chọn giữ trước đơn. Không lấy thời hạn hay cấu hình sản phẩm làm chính sách chung của nhà bán.
2. [Adobe Commerce — Source algorithms and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/selection-reservations): Tra sự khác nhau giữa giữ ở cấp nguồn bán, gán nguồn thực hiện và biến động khi đơn được xử lý; dùng để đặt câu hỏi tránh cộng chồng giữ với xuất vật lý.
3. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra cách phân biệt hàng đang có, còn bán được, đã dành và không được bán. Tên trạng thái của nền tảng không thay thế hợp đồng quyền giữ và lời hứa đã chọn trong bài.
