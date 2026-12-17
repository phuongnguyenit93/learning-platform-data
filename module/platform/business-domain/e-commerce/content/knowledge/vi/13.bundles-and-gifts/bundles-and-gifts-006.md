# Xác định cách thể hiện combo và quà trên giỏ, đơn và chứng từ

> **Trọng tâm bài học:** Thiết kế cách thể hiện combo và quà trên giỏ, đơn và từng chứng từ để người mua, kho và bộ phận đối soát đọc được cùng một giao dịch. **Nguyên tắc cốt lõi:** Chỉ cộng tiền một lần, chỉ giao đúng lượng vật lý và giữ nguyên nguồn quyền lợi cùng giá trị lịch sử qua giao tách kiện, gửi lại yêu cầu và trả một phần.

## Mục tiêu học tập

- Phân biệt dòng nhóm combo ảo, dòng có tiền và dòng vật lý để xác định đúng quy tắc cộng tiền, xuất kho.
- Thiết kế thông tin cấu hình, giá phân bổ, nguồn quà và trạng thái phù hợp cho giỏ, đơn, phiếu kiện và tài liệu tiền.
- Tính tổng phải trả và tiền hoàn từng thành phần, đối chiếu cùng kết quả giữa chế độ tổng nhóm và chế độ chi tiết.
- Kiểm chứng các bất biến tiền, lượng và quyền lợi khi giao tách, tranh chấp món cuối hoặc gửi lại cùng yêu cầu.
- Viết tiêu chí nghiệm thu cho ảnh chụp đơn lịch sử, quà chưa giao và trạng thái hoàn chưa hoàn thành.

## 1. Một quyền lợi, nhiều cách nhìn nhưng chỉ một sự thật nghiệp vụ

Một khách hàng mua combo bình nước và chổi vệ sinh, nhận thêm túi đựng miễn phí. Trên giỏ, họ cần biết mình sẽ nhận gì và trả bao nhiêu. Trên đơn, họ cần biết cửa hàng đã chấp nhận quyền lợi nào. Khi nhận hàng, họ cần phân biệt món còn chờ giao với món bị thiếu. Khi trả một chiếc bình, họ cần hiểu vì sao số tiền hoàn không bằng giá bán lẻ đang thấy trên trang sản phẩm.

Đó không chỉ là vấn đề đặt tên dòng hàng. Nếu combo được trình bày như một sản phẩm duy nhất nhưng kho lại giao ba món, người mua khó đối chiếu. Nếu quà chỉ xuất hiện trong một câu quảng cáo, bộ phận đóng gói có thể không biết phải xuất thêm túi. Nếu chứng từ cộng cả tổng combo lẫn các thành phần, khách có thể tưởng bị thu hai lần. Nếu dòng quà chỉ mang giá trị bằng không mà không có nguồn quyền lợi, một lần mở lại đơn có thể làm mất lý do món đó được tặng.

Trong phạm vi phân tích nghiệp vụ thương mại điện tử, bài học này xác định cách giữ nhất quán ba lớp thông tin:

- **Lớp thương mại:** khách mua gói gì, được ưu đãi gì, tổng tiền là bao nhiêu.
- **Lớp thực hiện:** kho giữ và giao SKU nào, số lượng bao nhiêu, nằm trong kiện nào.
- **Lớp đối soát:** số tiền đã chấp nhận, đã thu, đã điều chỉnh và thực sự hoàn cho từng dòng.

Không bắt mọi màn hình và chứng từ có hình thức giống hệt nhau. Cần làm cho người đọc luôn truy ngược được về cùng giao dịch, đồng thời không nhầm dòng dùng để nhóm với dòng có tiền hoặc dòng xuất kho.

> Quy ước của bài: “chứng từ” bao gồm bản xác nhận đơn, phiếu đóng gói, tài liệu thu tiền và tài liệu điều chỉnh/hoàn tiền theo mục đích nghiệp vụ. Các mẫu minh họa không phải mẫu hóa đơn hay hướng dẫn xác định nghĩa vụ thuế. Hệ thống phát hành chứng từ chính thức phải có bộ quy tắc riêng được bộ phận có trách nhiệm xác nhận.

## 2. Phân biệt đối tượng trước khi chọn cách hiển thị

### 2.1. Combo không phải lúc nào cũng là một SKU xuất kho

Có ít nhất ba trường hợp cần phân biệt:

| Dạng bán | Khách nhìn thấy | Đối tượng kho thực hiện | Điểm cần thể hiện |
|---|---|---|---|
| Bộ đóng sẵn có SKU riêng | Một bộ với cấu hình đã đóng gói | SKU của bộ | Thành phần có thể chỉ là thông tin mô tả; không xuất thêm các SKU con nếu kho không quản lý như vậy |
| Combo ảo từ nhiều SKU | Một đề nghị mua chung | Từng SKU thành phần | Dòng nhóm thể hiện giá combo; dòng con thể hiện đúng số lượng giao và phần tiền cần đối soát |
| Gói cho khách lựa chọn | Một gói nhưng khách chọn màu, cỡ hoặc món | Các biến thể thực tế đã chọn | Phải giữ lựa chọn trên từng dòng; tên gói không thay thế được biến thể |

Bài này dùng **combo ảo**. Dòng cha dùng để nhóm thương mại, không phải một món xuất kho. Nếu mô hình thực tế là bộ đóng sẵn, không được áp nguyên quy tắc xuất kho của ví dụ này.

### 2.2. Quà là dòng hàng có nguồn quyền lợi, không chỉ là dòng giá bằng không

Dòng có số tiền phải trả bằng không chưa đủ để kết luận là quà. Đó có thể là món bị giảm toàn bộ giá, món thay thế bảo hành, mẫu dùng thử hoặc điều chỉnh dịch vụ. Dòng quà cần thể hiện được:

- Loại quyền lợi: quà kèm combo, quà theo đơn hoặc quà từ chương trình khác.
- Chương trình và lần phát sinh quyền lợi đã tạo ra nó.
- SKU, biến thể, số lượng thực nhận và trạng thái thực hiện.
- Số tiền khách phải trả cho quà theo thỏa thuận được chấp nhận.
- Phạm vi ràng buộc: quà đi cùng combo nào hoặc đi cùng cả đơn.

Một món được tặng có thể có giá tham khảo, nhưng **giá tham khảo không phải khoản khách đã trả**. Món quà 60.000 đồng, khách trả 0 đồng, không tạo ra khoản hoàn tiền mặt 60.000 đồng khi khách gửi lại món đó.

### 2.3. Dòng nhóm, dòng tính tiền và dòng vật lý

Ba vai trò có thể trùng nhau hoặc tách rời. Đặc tả nên gọi tên rõ từng vai trò thay vì dùng một cột “sản phẩm” cho tất cả.

| Vai trò dòng | Có thể hiển thị tên? | Được cộng vào tiền đơn? | Được cộng vào yêu cầu xuất kho? |
|---|---:|---:|---:|
| Cha combo ảo dùng để nhóm | Có | Chỉ khi là chế độ tổng hợp, không cộng lại dòng con | Không |
| Thành phần combo có phân bổ tiền | Có | Có trong chế độ chi tiết, không cộng lại dòng cha | Có |
| Quà vật lý | Có | Có với khoản phải trả thực tế bằng 0 trong ví dụ | Có |
| Ghi chú quyền lợi/chương trình | Có | Không | Không |

Có thể chọn cách hiển thị tiền ở cha hoặc ở con cho một bề mặt cụ thể. Điều không được phép là cộng cả hai. Một dòng không hiện giá trên phiếu đóng gói vẫn cần giữ liên kết đến dòng đơn gốc để phục vụ khiếu nại và đổi trả.

## 3. Bộ dữ kiện chung cho các ví dụ

### 3.1. Chính sách giả định được chấp nhận trong bài

Cửa hàng bán combo **Bộ chăm bình** gồm hai bình nước và một chổi vệ sinh. Đây là combo ảo từ các SKU đang bán rời. Các số tiền dưới đây đều là số tiền dùng cho việc tính khoản phải trả trong tình huống học tập, không tách thêm thuế.

| Mục | Dữ kiện |
|---|---|
| Mã nhóm combo trên đơn | CG-01 |
| Bình nước xanh, SKU BINH-X | 2 chiếc; giá bán rời tham khảo 200.000 đồng/chiếc |
| Chổi vệ sinh, SKU CHOI-01 | 1 chiếc; giá bán rời tham khảo 150.000 đồng/chiếc |
| Giá combo trước mã giảm thêm | 400.000 đồng; so với tổng giá rời 550.000 đồng |
| Phân bổ 400.000 đồng cho thành phần | Hai bình: 150.000 đồng/chiếc; một chổi: 100.000 đồng |
| Khăn lau mua rời, SKU KHAN-01 | 1 chiếc, 120.000 đồng |
| Mã giảm thêm SAVE10 | Giảm 10% trên 520.000 đồng hàng trả tiền, cho phép dùng với combo này |
| Quà | 1 túi đựng SKU TUI-Q, gắn với quyền lợi của CG-01, khách trả 0 đồng |
| Giá tham khảo của túi | 60.000 đồng, chỉ phục vụ thông tin quà |
| Phí giao hàng | 30.000 đồng; không thuộc cơ sở giảm của SAVE10 |

Chính sách phân bổ giá combo ở trên là dữ kiện đã chọn cho ví dụ, không phải công thức mặc định bắt buộc cho mọi cửa hàng. Với bộ dữ kiện này, ưu đãi combo được phân bổ trước, mã giảm thêm được phân bổ sau trên phần tiền còn lại của từng món.

Chính sách hậu mãi giả định cho ví dụ trả một bình:

1. Combo này cho phép trả một phần theo từng thành phần đủ điều kiện.
2. Phần tiền hoàn của hàng đã nhận căn cứ vào giá trị lịch sử sau ưu đãi được phân bổ cho lượng hàng trả được chấp nhận.
3. Trả một bình không làm tính lại giá các món giữ lại và không thu hồi quà đã được chấp nhận khi đặt đơn.
4. Phí giao hàng 30.000 đồng không hoàn trong ca trả một phần đang xét.
5. Việc trả quà riêng không phát sinh tiền hoàn vì khách chưa trả tiền cho quà.

Các quy tắc này phải được xác nhận cho chương trình thật. Nếu doanh nghiệp yêu cầu thu hồi quà hoặc có cách xử lý trọn bộ khác, giao diện và điều kiện được khách chấp nhận phải phản ánh chính sách ấy; không tự đặt một khoản khấu trừ bằng giá bán tham khảo của quà.

### 3.2. Tính một lần để dùng xuyên suốt

| Dòng kinh tế | Số lượng | Giá trị sau giá combo/trước mã | Giảm thêm SAVE10 | Hàng phải trả sau mọi ưu đãi |
|---|---:|---:|---:|---:|
| Bình thuộc CG-01 | 2 | 300.000 | 30.000 | 270.000 |
| Chổi thuộc CG-01 | 1 | 100.000 | 10.000 | 90.000 |
| Khăn mua rời | 1 | 120.000 | 12.000 | 108.000 |
| Túi quà của CG-01 | 1 | 0 | 0 | 0 |
| **Tổng hàng** | | **520.000** | **52.000** | **468.000** |

Tổng phải trả bằng 468.000 + 30.000 = **498.000 đồng**. Hai bình giống nhau được phân bổ đều, mỗi bình có giá trị sau mọi ưu đãi là 135.000 đồng. Tổng combo sau mã là 270.000 + 90.000 = **360.000 đồng**.

Giảm do mua combo là 550.000 − 400.000 = 150.000 đồng. Giảm thêm SAVE10 là 52.000 đồng. Nếu màn hình muốn nêu tổng lợi ích về giá hàng mua, có thể tách hai khoản này thành 202.000 đồng, nhưng không cộng giá tham khảo của quà vào khoản giảm tiền đã thực hiện. Một lời quảng bá “tổng giá trị nhận thêm” phải được đặt nhãn khác, có cơ sở riêng và không tham gia phép cộng tiền đơn.

## 4. Chọn cấu trúc dòng và khóa liên kết

### 4.1. Bộ dữ liệu đủ để trình bày nhất quán

Không cần đưa toàn bộ trường dữ liệu nội bộ lên màn hình. Tuy nhiên, quyết định nghiệp vụ phải nêu những mối liên kết mà các bề mặt sử dụng.

| Thông tin | Ví dụ | Vì sao cần giữ |
|---|---|---|
| Định danh dòng đơn | OL-01 | Nhận diện dòng khi giao một phần, trả hàng hoặc điều chỉnh |
| Định danh nhóm combo | CG-01 | Phân biệt nhiều lần mua cùng một combo trong cùng đơn |
| Vai trò dòng | Thành phần combo/quà/hàng mua rời | Xác định cách cộng tiền, xuất kho và trình bày |
| SKU và biến thể được chấp nhận | BINH-X, màu xanh | Tránh tên hiện tại thay thế món thực sự đã mua |
| Số lượng và đơn vị | 2 chiếc | Đối soát đặt, giữ, giao, hủy và trả |
| Tên hiển thị tại thời điểm chấp nhận | Bộ chăm bình | Đơn cũ không đổi tên theo danh mục mới |
| Giá trị tiền đã phân bổ | 135.000 đồng/bình sau ưu đãi | Tạo cơ sở đối chiếu khi trả một phần |
| Nguồn ưu đãi | SAVE10; quà của chương trình QT-01 | Giải thích quyền lợi và tránh sinh lặp |
| Phiên bản điều kiện áp dụng | QT-01 phiên bản đã chấp nhận | Phân biệt chính sách lịch sử với chính sách đang chạy |
| Liên kết giao/hoàn/chứng từ | Dòng giao hoặc hoàn tham chiếu OL-01 | Theo dõi nhiều lần thực hiện trên một dòng gốc |

Mã SKU không thay thế được định danh dòng đơn. Cùng một SKU có thể xuất hiện trong combo, mua rời và làm quà; gộp cả ba theo SKU sẽ làm mất nguồn giá và quyền lợi. Tương tự, tên combo không đủ để phân biệt hai nhóm có cấu hình khác nhau.

### 4.2. Không để phép nhóm che mất cấu hình

Nếu khách mua hai nhóm combo với hai màu khác nhau, có thể hiển thị hai nhóm riêng hoặc một nhóm có cấu hình con tách bạch. Không gộp thành “Bộ chăm bình × 2” rồi bỏ thông tin mỗi bộ gồm màu gì. Khi một bộ được tặng túi và bộ còn lại không đủ điều kiện, phải xác định túi thuộc lần hưởng nào.

Ví dụ định danh cho đơn đang xét:

```text
CG-01  Bộ chăm bình                         [dòng nhóm, không xuất kho]
  OL-01  BINH-X   Bình nước xanh × 2         [thành phần, có tiền]
  OL-02  CHOI-01  Chổi vệ sinh × 1           [thành phần, có tiền]
  OL-04  TUI-Q    Túi đựng × 1               [quà, tiền phải trả = 0]
OL-03  KHAN-01    Khăn lau × 1               [mua rời, có tiền]
```

Nhánh quà có thể được đặt gần nhóm combo để dễ đọc, nhưng định danh quyền lợi của nó vẫn độc lập. Trên phiếu giao, một dòng quà có thể ở kiện khác với các món của combo. Vị trí thụt đầu dòng không tự quyết định món đó đã được giao hay chưa.

### 4.3. Giữ ảnh chụp giao dịch, không cố định mọi thứ quá sớm

Giỏ là đề nghị đang được tính, còn đơn đã được chấp nhận là cam kết có lịch sử. Vì vậy cần tách:

- **Trong giỏ:** giá, tồn và quà có thể cần kiểm tra lại; thông báo thể hiện rõ trạng thái dự kiến nếu chưa có cam kết giữ.
- **Khi chấp nhận đơn:** ghi nhận cấu hình, tiền, nguồn ưu đãi và chính sách đã được khách chấp nhận; quyền lợi được cam kết theo quy tắc của luồng đặt hàng.
- **Sau khi chấp nhận:** theo dõi bằng các sự kiện giao, hủy, trả và hoàn, không thay lịch sử bằng giá hoặc chương trình hiện tại.

Một tài liệu tái phát hành có thể cập nhật trạng thái mới, nhưng vẫn phải phân biệt thông tin gốc với điều chỉnh. Không thay tên quà cũ thành quà thay thế rồi xóa dấu vết thay thế đã được khách đồng ý.

## 5. Thể hiện trên giỏ hàng: dễ mua nhưng không tạo cam kết giả

### 5.1. Những câu hỏi khách cần trả lời được

Một cụm combo trong giỏ nên cho phép xác định ngay: có bao nhiêu bộ, bên trong là món gì, biến thể nào, món nào là quà, giá combo có bao gồm các món con hay không, mã giảm thêm đã dùng được chưa và tổng hiện tại là bao nhiêu.

Ví dụ một cách trình bày theo tổng nhóm:

```text
BỘ CHĂM BÌNH × 1                           400.000 đ
Giá mua rời tham khảo: 550.000 đ
  2 × Bình nước xanh                       Đã gồm trong giá combo
  1 × Chổi vệ sinh                         Đã gồm trong giá combo
  🎁 1 × Túi đựng                          Miễn phí: 0 đ
     Quà kèm Bộ chăm bình, cần xác nhận lại khi đặt hàng

Khăn lau × 1                               120.000 đ
Tạm tính hàng                              520.000 đ
SAVE10                                     -52.000 đ
Phí giao hàng                               30.000 đ
Tổng dự kiến                               498.000 đ
```

Biểu tượng quà là yếu tố hỗ trợ, không thay thế nhãn bằng chữ. Khi in đen trắng hoặc đọc bằng công cụ hỗ trợ, người dùng vẫn phải hiểu túi là quà, số lượng một và khách không trả tiền.

Nếu giỏ đã giữ chắc quà theo một cam kết có thời hạn, thay câu “cần xác nhận lại” bằng nội dung đúng với thời hạn và điều kiện giữ. Không hiển thị đồng thời “quà đã được giữ” và “quà tùy tồn” mà không giải thích chúng áp dụng ở giai đoạn nào.

### 5.2. Giá ở cha hoặc con phải có quy tắc tổng hợp

Hai chế độ có thể cùng hợp lệ:

| Chế độ | Cách thể hiện | Điều kiện không gây hiểu nhầm |
|---|---|---|
| Tổng nhóm | Cha 400.000; con ghi “đã gồm” | Không để người đọc tưởng mỗi con phải cộng thêm giá rời |
| Chi tiết phân bổ | Cha là tiêu đề; con tổng 300.000 và 100.000 | Ghi rõ đây là giá trị phân bổ trong combo, không phải giá bán rời được chào độc lập |

Nếu nhấn mở chi tiết, tổng dự kiến vẫn là 498.000 đồng. Chuyển cách xem không được làm số tiền phải trả thay đổi. Khoản giảm thêm ở cấp đơn có thể hiển thị ở phần tổng, nhưng trang giải thích hoặc trang trả hàng phải truy được mức phân bổ tới từng thành phần.

### 5.3. Sửa giỏ cần thể hiện tác động trước khi xác nhận lại

| Hành động trong giỏ | Thay đổi cần xem xét | Nội dung phải làm rõ |
|---|---|---|
| Tăng từ một lên hai combo | Tiền, lượng SKU con, suất quà | Quà theo bộ hay giới hạn theo đơn; không mặc định quà cũng tăng gấp đôi |
| Giảm số lượng combo về không | Xóa nhóm, xét lại quà và mã giảm | Quà gắn duy nhất với nhóm không được nằm lại như hàng miễn phí độc lập |
| Đổi màu bình | Tồn biến thể, cấu hình hợp lệ, giá | Giữ quyền lợi chỉ khi cấu hình mới đáp ứng điều kiện |
| Xóa một thành phần | Có thể phá cấu trúc combo | Chặn sửa lẻ hoặc chuyển sang mua rời có giải thích và tổng mới, tùy chính sách |
| Thêm khăn để đạt ngưỡng ưu đãi khác | Cơ sở tính quyền lợi | Phân biệt ưu đãi nào đến từ combo, ưu đãi nào đến từ tổng đơn |
| Quà hết tồn trước đặt đơn | Cam kết quà chưa được xác nhận | Không âm thầm xóa; thông báo lựa chọn còn được phép và tổng điều kiện hiện hành |

Không cho khách sửa số lượng quà như hàng bán rời nếu chương trình không cho phép. Nếu có lựa chọn “không nhận quà”, phải nêu rõ bỏ quà không tạo giảm tiền tương ứng với giá tham khảo.

### 5.4. Điểm chốt trước đặt hàng

Nếu lần kiểm tra cuối làm thay đổi giá, cấu hình hoặc quyền lợi đã nhìn thấy, cần đưa khách về một trạng thái có thể nhận biết và xác nhận lại theo quy tắc đặt hàng. Không gửi đơn với quà khác rồi lấy thông báo sau đặt hàng thay cho sự đồng ý khi thay thế là thay đổi đáng kể.

Trong ca tranh chấp quà cuối cùng, quy tắc hệ thống quyết định ai được nhận quà; màn hình phải phản ánh kết quả thực tế. Một huy hiệu “còn quà” không chứng minh quà đã được giữ cho khách đó.

## 6. Thể hiện trên đơn: lưu cam kết và trạng thái từng thành phần

### 6.1. Bản xác nhận đơn khác bản giỏ

Sau khi đơn được chấp nhận với quyền lợi đã xác nhận, dòng quà nên đổi sang ngôn ngữ của cam kết, ví dụ “Túi đựng miễn phí kèm CG-01, đã xác nhận trong đơn”. Không tiếp tục để “quà có thể thay đổi tùy chương trình hiện tại” làm phủ định quyền lợi đã ghi nhận.

Phần đầu đơn có thể tóm tắt:

- Một Bộ chăm bình gồm hai bình xanh, một chổi và một túi quà.
- Một khăn lau mua rời.
- Tiền hàng sau ưu đãi 468.000 đồng; giao hàng 30.000 đồng; phải trả 498.000 đồng.
- Trạng thái thanh toán độc lập: chưa thanh toán, đang xác minh hoặc đã ghi nhận thu theo sự kiện thực tế.

“Đơn đã xác nhận” không đồng nghĩa “đã thanh toán”. “Đã thanh toán” không đồng nghĩa mọi món, kể cả quà, đã được giao.

### 6.2. Trạng thái tổng hợp không được xóa trạng thái con

```mermaid
flowchart TD
    A["Đơn được chấp nhận với cấu hình và quyền lợi đã chốt"]
    A --> B["Nhóm combo CG-01"]
    B --> C["Bình xanh: đặt 2"]
    B --> D["Chổi: đặt 1"]
    B --> E["Túi quà: đặt 1, khách trả 0"]
    A --> F["Khăn mua rời: đặt 1"]
    C --> G["Theo dõi lượng giao, hủy và trả của từng dòng"]
    D --> G
    E --> G
    F --> G
    G --> H["Tóm tắt toàn đơn nhưng giữ chi tiết phần còn mở"]
```

Giả sử kiện A đã giao hai bình, một chổi và một khăn; kiện B chứa túi quà còn chờ giao. Đơn không nên hiện “đã hoàn tất giao tất cả” chỉ vì toàn bộ hàng có tiền đã giao. Cách hiển thị hợp lý là “Hàng mua đã giao; túi quà đang chờ giao”, kèm trạng thái tổng hợp theo định nghĩa của doanh nghiệp.

Nếu khách đồng ý không nhận quà nữa, trạng thái quà là được miễn thực hiện hoặc hủy theo thỏa thuận đã ghi nhận, không phải đã giao. Tài liệu cần phân biệt hai kết quả đó để xử lý câu hỏi “tôi chưa nhận quà”.

### 6.3. Các bất biến số lượng

Đối với mỗi dòng, cần tách số lượng đã chấp nhận, đã hủy, đã giao, đã trả được chấp nhận và còn chờ giao. Không trừ hàng trả khỏi “đã từng giao” làm mất lịch sử giao.

Ví dụ trước khi có hàng trả:

```text
Số lượng đã chấp nhận = Số lượng đã hủy + Đã giao lũy kế + Còn chờ giao
```

Công thức này dùng khi các nhóm lượng được định nghĩa loại trừ nhau và “đã giao” là lượng giao thành công lũy kế của đơn đang xét. Hàng đã giao rồi trả được theo dõi ở một trục khác. Lượng trả được chấp nhận không vượt lượng đã giao đủ điều kiện chưa được trả trước đó.

Dòng nhóm CG-01 không tạo thêm lượng kho. Đơn ví dụ có hai bình, một chổi, một khăn và một túi cần thực hiện, không có thêm một đơn vị “combo ảo” để nhặt hàng. Nếu dùng số “mặt hàng” ở tiêu đề, phải định nghĩa đó là số dòng, số bộ hay tổng đơn vị; không để chỉ số ấy dẫn dắt sai việc nhận hàng.

## 7. Chứng từ: chọn nội dung theo mục đích, giữ liên kết về đơn

### 7.1. Ma trận các bề mặt cần đặc tả

| Bề mặt | Người đọc chính | Nội dung trọng tâm | Cần tránh |
|---|---|---|---|
| Giỏ | Người mua | Cấu hình, quyền lợi dự kiến, giá và tổng hiện tại | Biến quà dự kiến thành lời hứa đã giữ |
| Xác nhận đơn | Người mua, chăm sóc khách | Cam kết đã nhận, tổng tiền, trạng thái thanh toán | Giá chương trình hiện tại thay giá lịch sử |
| Phiếu lấy/đóng gói | Kho | SKU, biến thể, lượng cần nhặt, quà và nhóm liên quan | Nhặt cả cha ảo lẫn con; bỏ quà vì giá bằng 0 |
| Phiếu giao theo kiện | Người nhận, đơn vị thực hiện | Những gì nằm trong kiện cụ thể | Liệt kê toàn đơn làm người nhận tưởng kiện thiếu món |
| Tài liệu thu tiền | Khách, đối soát | Khoản phải thu và khoản đã thu được xác nhận | Dùng trạng thái đặt hàng làm bằng chứng đã thu |
| Chứng từ chính thức về giao dịch | Người mua, bộ phận chứng từ | Nội dung và số tiền theo mô hình phát hành được xác nhận | Tự suy quy tắc phát hành từ cách UI nhóm dòng |
| Yêu cầu trả/hoàn | Khách, chăm sóc khách | Dòng gốc, lượng xin trả, số tiền dự kiến và lý do | Hứa tiền hoàn cuối cùng khi chưa duyệt hoặc chưa chi trả |
| Xác nhận hoàn thành hoàn tiền | Khách, đối soát | Số tiền đã hoàn thành, lần hoàn và dòng được hoàn | Gộp hoàn đang xử lý vào hoàn thành công |

Không cần đưa giá lên mọi tài liệu. Phiếu quà tặng dành cho người nhận có thể ẩn giá, nhưng vẫn thể hiện các món và quyền đổi trả được phép. Việc ẩn giá khỏi người nhận không làm biến mất dữ liệu giá trị phân bổ ở hệ thống phục vụ người mua và đối soát.

### 7.2. Phiếu đóng gói của combo ảo

Phiếu cho kiện A của ví dụ có thể như sau:

```text
ĐƠN DH-1001 / KIỆN A
Nhóm tham chiếu: CG-01 — Bộ chăm bình
[ ] BINH-X   Bình nước xanh                 2 chiếc
[ ] CHOI-01  Chổi vệ sinh                   1 chiếc
[ ] KHAN-01  Khăn lau                       1 chiếc

Không nằm trong kiện A:
TUI-Q  Túi đựng miễn phí: 1 chiếc, dự kiến giao ở kiện B.
```

Phiếu kiện B chỉ kê một túi quà thuộc CG-01 là hàng trong kiện. Ghi chú về kiện khác không được tính vào số lượng kiểm đếm của kiện hiện tại. Phiếu tổng đơn có thể hiển thị đủ mọi món, nhưng phải được gọi tên rõ là phiếu tổng, không dùng lẫn với danh sách của từng kiện.

Phiếu kho nội bộ và phiếu gửi khách có thể cần các mức chi tiết khác nhau. Không đưa giá mua, ghi chú nội bộ hoặc thông tin không cần thiết lên bản giao cho người nhận chỉ vì cùng dùng một nguồn dữ liệu.

### 7.3. Tài liệu tiền: chọn một cách cộng

Có thể hiển thị chứng từ tóm tắt theo nhóm:

| Diễn giải | Số tiền |
|---|---:|
| Bộ chăm bình, trước SAVE10 | 400.000 |
| Khăn lau, trước SAVE10 | 120.000 |
| SAVE10 | -52.000 |
| Túi đựng tặng kèm, khách trả | 0 |
| Giao hàng | 30.000 |
| **Phải trả** | **498.000** |

Hoặc hiển thị bảng chi tiết sau phân bổ:

| Diễn giải | Số lượng | Đơn giá phân bổ sau ưu đãi | Thành tiền |
|---|---:|---:|---:|
| Bình xanh trong CG-01 | 2 | 135.000 | 270.000 |
| Chổi trong CG-01 | 1 | 90.000 | 90.000 |
| Khăn mua rời | 1 | 108.000 | 108.000 |
| Túi tặng kèm CG-01 | 1 | 0 | 0 |
| Giao hàng | | | 30.000 |
| **Phải trả** | | | **498.000** |

Bảng thứ hai đã trừ SAVE10 vào từng dòng, vì vậy không được trừ thêm 52.000 ở cuối. Dòng “CG-01: 360.000” nếu xuất hiện ở bảng chi tiết phải là chú thích tổng phụ, không là một dòng tính tiền cộng thêm.

Đây là các cách trình bày để kiểm tra yêu cầu. Mẫu phát hành chính thức có thể dùng cấu trúc khác, nhưng ánh xạ phải bảo toàn tổng tiền và giải thích được quà, ưu đãi, lượng hàng cùng điều chỉnh. Không kết luận rằng quà không cần thể hiện trên chứng từ chỉ vì khách trả bằng không.

### 7.4. Giữ khả năng tra ngược khi nhiều chứng từ

Một dòng đơn có thể được giao trong hai kiện và xuất hiện trên nhiều tài liệu. Mỗi tài liệu cần có định danh, loại, thời điểm/trạng thái nghiệp vụ và phạm vi lượng hàng hoặc khoản tiền mà nó phản ánh. Không lấy tổng của mọi bản in cộng lại thành giá trị đơn nếu có bản sao hoặc tài liệu thay thế.

Dòng hoàn phải tham chiếu được về dòng bán đã được chấp nhận. Khi cần điều chỉnh chứng từ, thể hiện quan hệ với tài liệu gốc và trạng thái điều chỉnh theo quy trình được xác nhận, không sửa âm thầm bản lịch sử để nó trông như chưa từng phát sinh thay đổi.

## 8. Hủy một phần, trả một phần và quà tặng

### 8.1. Phân biệt sửa giỏ, hủy đơn và trả hàng

| Thời điểm | Câu hỏi nghiệp vụ chính | Cơ sở hiển thị tiền |
|---|---|---|
| Trước chấp nhận đơn | Cấu hình mới còn là combo không? Còn được quà không? | Kết quả tính lại được khách nhìn thấy và chấp nhận |
| Sau chấp nhận, trước giao | Cho hủy lẻ thành phần không? Có cần xin hủy cả nhóm? | Chính sách hủy đã chấp nhận và phần tiền lịch sử liên quan |
| Sau giao | Món nào được trả? Lượng nào được chấp nhận? | Phân bổ lịch sử và chính sách trả đã chấp nhận |

Không lấy quy tắc sửa giỏ áp vào đơn đã chấp nhận. Trong giỏ, bỏ một bình có thể làm mất giá combo và sinh một báo giá mới. Khi đã giao và cho phép trả lẻ như ví dụ, không được tự biến các món còn giữ thành hàng mua rời theo giá hiện tại.

### 8.2. Trả một bình trong ví dụ

Khách nhận đủ hàng mua và túi quà, sau đó được duyệt trả một trong hai bình. Phần tiền hàng lịch sử của một bình là **135.000 đồng**. Với chính sách giả định đã nêu, số tiền hoàn được duyệt là 135.000 đồng; không tính thêm giá tham khảo túi, không trả lại tiền mã giảm mà khách chưa từng trả.

| Đối tượng sau khi chấp nhận trả một bình | Giá trị |
|---|---:|
| Một bình trả, tiền hoàn được duyệt | 135.000 |
| Một bình còn giữ | 135.000 |
| Một chổi còn giữ | 90.000 |
| Một khăn còn giữ | 108.000 |
| Quà được giữ theo chính sách | 0 |
| Tổng hàng còn giữ | 333.000 |
| Phí giao hàng không hoàn trong ca này | 30.000 |

Đối chiếu tiền hàng: 135.000 + 333.000 = **468.000 đồng**. Đối chiếu tổng ban đầu: 135.000 + 333.000 + 30.000 = **498.000 đồng**.

Nếu đã thu thành công 498.000 đồng và khoản hoàn 135.000 đồng đã thực sự hoàn thành, số tiền thu ròng còn lại là 363.000 đồng. Khi mới duyệt hoặc mới gửi lệnh hoàn, phải hiển thị “được duyệt hoàn 135.000 đồng” hoặc “đang hoàn”, chưa được nói “đã hoàn thành”.

```mermaid
flowchart LR
    A["Khách chọn 1 bình từ OL-01"] --> B["Kiểm tra lượng đủ điều kiện chưa trả"]
    B --> C["Hiển thị tiền dự kiến 135.000 và chính sách quà"]
    C --> D["Chấp nhận trả 1 bình"]
    D --> E["Hoàn được duyệt 135.000"]
    E --> F["Đang xử lý hoàn"]
    F --> G["Hoàn tiền thành công được xác nhận"]
    F --> H["Hoàn lỗi hoặc cần xử lý tiếp"]
```

### 8.3. Quà không sinh khoản hoàn tiền giả

Một số tình huống cần đặc tả riêng:

- **Khách trả túi quà:** ghi nhận hàng quà được thu hồi và xử lý lượng hàng theo quy trình; tiền hoàn của riêng dòng túi bằng 0 trong ví dụ.
- **Khách chưa nhận túi:** ghi nhận quyền lợi còn thiếu, không tự đóng đơn quà đã giao; giải pháp giao bù, thay thế hoặc miễn thực hiện phải theo thỏa thuận phù hợp.
- **Chính sách khác yêu cầu trả quà khi trả toàn bộ:** nêu việc cần gửi lại quà và cách xử lý ngoại lệ. Không mặc định được trừ 60.000 đồng chỉ vì đó là giá tham khảo.
- **Cho phép đổi quà sang món khác:** giữ lịch sử món ban đầu, món thay thế, lượng và sự đồng ý khi cần; không đổi bằng cách sửa ngược đơn gốc.

Cách “xóa dòng quà để tổng đơn sạch hơn” làm mất bằng chứng quyền lợi và không giải quyết được việc kho đã xuất một vật phẩm. Dòng giá bằng không vẫn có thể cần đủ lịch sử giao, trả và thay thế.

### 8.4. Phân bổ và làm tròn cần truy ra từng lượng trả

Bộ số liệu chính không có phần lẻ. Với trường hợp giá trị sau ưu đãi của hai món là 99.999 đồng, không thể hiển thị hai đơn vị đều 50.000 đồng rồi vẫn công bố tổng 99.999 đồng. Cần có quy tắc phân bổ đơn vị tiền nhỏ nhất và giữ lại kết quả để các lần hoàn không vượt phần đã trả.

Ví dụ chính sách đã chọn có thể phân bổ hai đơn vị thành 50.000 và 49.999 đồng. Màn hình trả phải giải thích lượng chọn và phần tiền tương ứng, hoặc áp dụng quy tắc phân bổ theo lần trả được xác nhận, miễn toàn bộ quá trình bảo toàn tổng và không hoàn lặp. Không tự chọn phương án làm tròn khác nhau giữa trang đơn, chứng từ và màn hình duyệt hoàn.

## 9. Ngoại lệ làm lộ sai lệch giữa các bề mặt

### 9.1. Cạnh tranh món cuối và quà cuối

Hai người cùng đặt một combo còn cần chiếc chổi cuối. Giỏ của cả hai có thể từng hiển thị cấu hình hợp lệ. Chỉ đơn được xác nhận đủ điều kiện thực hiện mới được hiện toàn bộ quyền lợi đã cam kết theo quy tắc giữ tồn và chấp nhận của hệ thống.

Nếu giữ từng thành phần nhưng một thành phần thất bại, không được để đơn trông như combo trọn vẹn đã được nhận trong khi chưa có phương án được khách đồng ý. Với quà cuối, quyết định có chặn cả đơn, cho khách tiếp tục không quà hay cho chọn quà thay thế là một quy tắc riêng. Cách hiển thị phải theo quyết định ấy, không tự lựa chọn bằng cách bỏ dòng quà.

### 9.2. Gửi lại yêu cầu đặt hàng

Khách bấm đặt hàng, mất kết nối rồi gửi lại cùng yêu cầu. Nếu đó là gửi lại cùng ý định đặt hàng, kết quả cần dẫn về cùng một đơn đã được chấp nhận, không sinh thêm combo, thêm suất quà, thêm giữ tồn hoặc thêm khoản thu.

Định danh nhóm combo và nguồn quyền lợi giúp phân biệt một lần hưởng được hiển thị lại với một lần hưởng mới. Hai lần tải trang xác nhận không phải hai lần phát quà. Ngược lại, một lần mua mới hợp lệ phải có định danh giao dịch mới; không gộp nó với đơn cũ chỉ vì SKU và số lượng trùng nhau.

### 9.3. Tên, giá hoặc chương trình đã đổi

Sau khi đơn DH-1001 được chấp nhận, giá combo có thể tăng, túi có thể bị ngừng tặng và SKU có thể đổi tên. Khi mở lại đơn, khách vẫn phải thấy cấu hình và tiền của DH-1001. Có thể bổ sung ghi chú về mặt hàng hiện tại nếu hữu ích, nhưng không thay thế ảnh chụp giao dịch cũ.

Màn hình trả hàng của DH-1001 vẫn dùng phần tiền 135.000 đồng cho một bình trong điều kiện ví dụ, không lấy giá đang bán hôm nay. Tương tự, không mất liên kết quà chỉ vì chương trình hiện tại đã hết hiệu lực.

### 9.4. Thông báo thanh toán và giao hàng đến khác thứ tự

Có thể xảy ra tình huống hệ thống đã nhận xác nhận đơn nhưng chưa xác minh tiền thu, hoặc kiện đã giao trong khi trang đơn chưa nhận cập nhật mới. Giao diện cần thể hiện trạng thái đang xử lý hoặc mốc thông tin phù hợp, không suy diễn trạng thái còn thiếu từ trạng thái đã biết.

Một thông báo thanh toán được gửi lặp không làm số tiền đã thu tăng thêm. Một thông báo giao lặp cho cùng lần giao không làm lượng đã giao tăng gấp đôi. Chứng từ và trang đơn phải sử dụng cùng các sự kiện hợp lệ đã được nhận diện, thay vì đếm số thông báo.

## 10. Ma trận quyết định để hoàn thiện yêu cầu

Trước khi chốt mẫu trình bày, cần có câu trả lời theo từng chương trình và từng loại combo.

| Quyết định | Phương án cần phân biệt | Tác động lên cách thể hiện |
|---|---|---|
| Combo là hàng đóng sẵn hay nhóm ảo? | Một SKU kho / nhiều SKU thành phần | Dòng nào là hàng xuất kho; có được hiển thị con như lượng cần giao không |
| Đơn vị số lượng ở cha là gì? | Số bộ / số lựa chọn / chỉ là tiêu đề | Nhân lượng con đúng; không cộng sai số món |
| Dòng nào giữ tiền chính? | Tổng nhóm / chi tiết thành phần | Chọn công thức tổng hợp; đặt nhãn tổng phụ |
| Có cần phân bổ cho từng thành phần không? | Có trả lẻ, hủy lẻ hoặc đối soát chi tiết | Giữ giá trị phân bổ và phần giảm trên dòng lịch sử |
| Quà theo bộ hay theo đơn? | Mỗi bộ một quà / tối đa một quà mỗi đơn | Tăng combo không nhất thiết tăng quà |
| Quà được cam kết ở đâu? | Giỏ có giữ thời hạn / khi chấp nhận đơn | Ngôn ngữ dự kiến, giữ chỗ và đã xác nhận |
| Khách có được bỏ hoặc đổi quà? | Không / chọn từ danh sách / từ chối nhận | Điều khiển được phép, tiền không tự biến thành giảm thêm |
| Được hủy/trả một thành phần không? | Trọn bộ / từng phần / tùy nhóm | Màn hình chọn lượng, phần tiền và thông báo ràng buộc |
| Trả một phần có thu hồi quà không? | Giữ quà / cần trả quà / xử lý ngoại lệ | Thông tin trước mua và hướng dẫn sau bán phải nhất quán |
| Có giao quà riêng không? | Cùng kiện / tách kiện | Trạng thái quà và danh sách theo kiện |
| Giá nào xuất hiện trên tài liệu? | Ẩn giá / giá trước ưu đãi / giá sau phân bổ | Không trừ ưu đãi hai lần, không lộ giá không cần thiết |
| Khi sửa hoặc tái phát hành tài liệu? | Bản sao / tài liệu mới / điều chỉnh | Giữ tham chiếu và tránh cộng lặp giá trị |

Một quyết định còn mở cần được ghi nhận là chưa chốt, không giấu trong mẫu giao diện. Ví dụ, màn hình “hoàn cả combo” ngầm quyết định không cho trả lẻ; đó là chính sách kinh doanh, không chỉ là tiện ích thiết kế.

### Bộ kiểm tra nhất quán theo ba trục

**Trục tiền:** mọi cách xem cùng một trạng thái giao dịch phải đối chiếu được với 498.000 đồng ban đầu trong ví dụ; sau hoàn thành một bình là 135.000 đồng hoàn và 363.000 đồng thu ròng. Không biến giảm giá thành tiền đã thu hoặc tiền đã hoàn.

**Trục lượng:** phiếu kho, phiếu giao và đơn cùng nhận diện hai bình, một chổi, một khăn, một túi. Không có lượng xuất kho thêm cho cha combo ảo. Hàng trả được ghi nhận riêng, không làm biến mất lượng từng giao.

**Trục quyền lợi:** túi luôn truy được về CG-01 và chính sách đã chấp nhận. Hết chương trình, tải lại trang hoặc giao tách kiện không tự làm mất hoặc nhân đôi quyền lợi ấy.

## 11. Tiêu chí nghiệm thu theo dữ kiện nhìn thấy được

Các tiêu chí dưới đây là yêu cầu có thể kiểm chứng bằng tình huống nghiệp vụ, không phải báo cáo rằng hệ thống đã được chạy thử.

| Mã | Điều kiện / thao tác | Kết quả quan sát được |
|---|---|---|
| AC-01 | Thêm một Bộ chăm bình và một khăn theo dữ kiện mục 3 | Giỏ liệt kê hai bình xanh, một chổi, một khăn và một túi quà; tổng dự kiến 498.000 đồng |
| AC-02 | Mở/đóng chi tiết combo | Tổng tiền không đổi; dòng con ghi đã gồm hoặc giá trị phân bổ, không cộng thêm cả giá cha lẫn con |
| AC-03 | Đọc dòng túi quà ở chế độ không có biểu tượng | Vẫn thấy tên, lượng một, nhãn quà, khoản khách trả 0 và nguồn quyền lợi |
| AC-04 | Xem bảng chi tiết sau phân bổ | Hai bình 270.000, chổi 90.000, khăn 108.000, quà 0; không trừ SAVE10 lần nữa |
| AC-05 | Xóa combo trước khi đặt và không còn nguồn hưởng quà khác | Quà của nhóm bị loại khỏi đề nghị; các ưu đãi liên quan được xét lại và tổng mới được trình bày |
| AC-06 | Tăng số combo trong chương trình giới hạn một quà mỗi đơn | Số quà không tự tăng theo số combo; thông báo hạn mức không mâu thuẫn với danh sách dòng |
| AC-07 | Đổi biến thể làm combo không hợp lệ trước khi chấp nhận | Không giữ nguyên thông điệp giá/quà như cấu hình cũ; có kết quả tính lại và bước xác nhận phù hợp |
| AC-08 | Đơn được chấp nhận với túi quà | Bản xác nhận thể hiện quà đã được chấp nhận, không tiếp tục gắn nhãn chỉ dự kiến của giỏ |
| AC-09 | Hai khách cùng cần chiếc chổi cuối | Không có hai cam kết thực hiện mâu thuẫn với lượng khả dụng; bên không được chấp nhận nhận kết quả rõ ràng, không bị đổi combo âm thầm |
| AC-10 | Hai khách cùng cần túi quà cuối | Kết quả quyền lợi tuân theo chính sách đã chọn; không đồng thời hiện “đã xác nhận quà” cho hai đơn khi chỉ đủ cam kết một suất |
| AC-11 | Gửi lại cùng yêu cầu đặt do mất kết nối | Hiển thị lại cùng kết quả đơn; không sinh thêm nhóm, quà, giữ tồn hoặc thu tiền cho cùng ý định |
| AC-12 | In phiếu đóng gói combo ảo | Yêu cầu nhặt hai BINH-X, một CHOI-01, một KHAN-01, một TUI-Q; không nhặt thêm một SKU cha không tồn tại |
| AC-13 | In phiếu kiện A không có túi | Phiếu chỉ kê hàng thực nằm trong A; túi được ghi rõ còn ở kiện khác hoặc chưa giao, không tính vào lượng của A |
| AC-14 | Hàng mua đã giao, túi còn chờ giao | Trang đơn không tuyên bố mọi món đã giao; khách nhìn thấy quyền lợi quà còn mở |
| AC-15 | Thanh toán chưa được xác nhận thu | Tài liệu và trang đơn không ghi đã thu 498.000 chỉ vì đơn đã được chấp nhận |
| AC-16 | Giá, tên và chương trình hiện tại thay đổi | Đơn DH-1001 vẫn giữ cấu hình, phân bổ và quyền lợi lịch sử đã chấp nhận |
| AC-17 | Khách chọn trả một bình đủ điều kiện | Tiền hàng hoàn dự kiến 135.000 đồng, quà và phí giao hàng được giải thích đúng chính sách giả định |
| AC-18 | Một lần trả một bình được chấp nhận | Lượng trả trên dòng OL-01 là một; các dòng chổi, khăn và quyền lợi quà không bị xóa |
| AC-19 | Khoản hoàn mới được duyệt/chưa chi trả xong | Hiển thị trạng thái dự kiến, được duyệt hoặc đang hoàn; chưa hiển thị hoàn thành công |
| AC-20 | Hoàn 135.000 được xác nhận thành công | Thu ròng 363.000; tiền hàng còn giữ 333.000 và phí không hoàn 30.000 đối chiếu được |
| AC-21 | Trả riêng túi quà trong ví dụ | Có ghi nhận lượng thu hồi nếu được tiếp nhận, nhưng tiền hoàn của dòng túi là 0 |
| AC-22 | Thông báo giao hoặc hoàn được gửi lặp cùng sự kiện | Không tăng lặp lượng đã giao, đã trả hoặc tiền hoàn; mỗi tài liệu vẫn dẫn về đúng lần xử lý |
| AC-23 | Mua rời thêm đúng SKU BINH-X ngoài combo | Dòng mua rời không bị gộp mất giá/nguồn quyền lợi với dòng thuộc CG-01 |
| AC-24 | Phát hành bản sao hoặc tài liệu điều chỉnh | Bản sao không thành khoản bán mới; tài liệu điều chỉnh có quan hệ với giao dịch gốc và không xóa lịch sử |

Với chính sách thật khác ví dụ, thay kết quả tiền và quyền lợi cho phù hợp, nhưng vẫn giữ mục đích kiểm tra: cùng một giao dịch phải đối soát được giữa giỏ, đơn và tài liệu theo từng trạng thái.

## Ví dụ hoàn chỉnh: đặc tả một giao dịch qua giỏ, đơn và chứng từ

### Kịch bản và sản phẩm đầu ra

Dùng duy nhất dữ kiện DH-1001 ở mục 3: khách chọn một CG-01, một khăn, mã SAVE10 và một túi quà; cửa hàng chấp nhận cấu hình sau khi kiểm tra đủ hàng và quyền lợi. Đơn thu trước 498.000 đồng, giao hàng mua ở kiện A, giao túi ở kiện B; sau khi đã nhận đủ, khách được chấp nhận trả một bình. Đây là **mẫu đặc tả nghiệp vụ**, không phải kết quả chạy hệ thống hay mẫu chứng từ pháp lý.

Bộ đầu ra dưới đây có thể dùng cùng các bảng chi tiết ở mục 5–8 để duyệt yêu cầu:

| Mốc / tài liệu | Nội dung bắt buộc và phép đối chiếu | Tham chiếu / trạng thái |
|---|---|---|
| Giỏ trước chấp nhận | CG-01 gồm 2 BINH-X, 1 CHOI-01; quà 1 TUI-Q; mua rời 1 KHAN-01. Giá combo 400.000 + khăn 120.000 − SAVE10 52.000 + giao 30.000 = 498.000 đồng | Quà còn dự kiến nếu chưa cam kết giữ; không gọi là đã giao hoặc đã thu |
| Xác nhận DH-1001 | Chốt cấu hình, phân bổ và chính sách ở mục 3. Combo sau mã 360.000, khăn 108.000, quà 0, phí 30.000; tổng 498.000 | CG-01; OL-01/02/03/04; quyền quà QT-01 đã được chấp nhận |
| Dữ liệu dòng để đối soát | OL-01: 2 bình, tổng 270.000; OL-02: 1 chổi 90.000; OL-03: 1 khăn 108.000; OL-04: 1 túi 0 | Dòng cha CG-01 chỉ nhóm, không phát sinh thêm lượng kho hoặc khoản tiền |
| Xác nhận thu tiền | Ghi nhận một khoản thu thành công 498.000; thông báo lặp cùng khoản thu không tạo dòng thu mới | Định danh lần thu độc lập với định danh đơn và lần giao |
| Phiếu kiện A | Nhặt/giao 2 BINH-X + 1 CHOI-01 + 1 KHAN-01, tổng 4 đơn vị vật lý; túi chỉ là ghi chú ngoài kiện | Lượng A liên kết OL-01/02/03; OL-04 còn chờ giao |
| Phiếu kiện B | Nhặt/giao 1 TUI-Q; không in lại hàng của A như hàng nằm trong B | OL-04, CG-01, quyền quà QT-01; sau xác nhận giao B, quà mới hoàn tất thực hiện |
| Yêu cầu trả RT-01 | Xin trả 1 đơn vị của OL-01; kiểm tra lượng đã giao và chưa trả. Tiền dự kiến 135.000, không hoàn phí và không thu hồi quà theo chính sách này | Duyệt trả không tự đồng nghĩa đã trả tiền cho khách |
| Xác nhận hoàn RF-01 | Chỉ ghi hoàn thành khi có xác nhận hợp lệ 135.000; tổng thu ròng 363.000 = hàng còn giữ 333.000 + phí 30.000 | RF-01 tham chiếu RT-01 và OL-01; giữ lịch sử giao 2 bình, trả được chấp nhận 1 bình |

Các mốc của bảng không bắt buộc dùng chung một mẫu in. Mỗi mẫu chỉ lấy trường phù hợp với người nhận, nhưng phải giữ định danh và cách tính của cùng giao dịch. Phạm vi người nhận cũng cần nêu rõ: phiếu giao khách không mang giá vốn hoặc ghi chú nội bộ.

### Vì sao chọn cách thiết kế này?

1. **Tách nhóm thương mại khỏi hàng thực hiện:** người mua vẫn nhận biết một combo, trong khi kho biết chính xác 2 bình và 1 chổi. Nhờ vậy không xuất thêm một cha ảo hoặc bỏ quên quà tiền 0.
2. **Giữ phân bổ tại đơn đã chấp nhận:** 135.000 đồng/bình là cơ sở của ca trả, không phụ thuộc giá đang bán. Hai cách xem tiền đều đối chiếu về 498.000, tránh cộng cha/con hoặc giảm SAVE10 lần hai.
3. **Đặt lượng theo từng kiện:** người nhận nhìn phiếu A không tưởng thiếu túi trong A; bộ phận chăm sóc khách vẫn thấy nghĩa vụ quà còn mở đến khi B được giao hoặc có thỏa thuận xử lý khác.
4. **Tách định danh lần đặt, lần thu, lần giao và lần hoàn:** tải lại trang hay thông báo gửi lặp chỉ cập nhật đúng lần xử lý. Điều này ngăn nhân đôi tiền hoặc lượng mà vẫn giữ được các lần mua mới, giao tách và hoàn từng phần hợp lệ.

### Bộ tiêu chí Given–When–Then và nhánh biên

| Mã | Given — điều kiện đã có | When — sự kiện | Then — kết quả cần thấy |
|---|---|---|---|
| GWT-01 | Giỏ theo mục 3 đang ở chế độ tổng nhóm, tổng 498.000 | Khách mở chi tiết thành phần | Tổng vẫn 498.000; giá trị 360.000 của combo chỉ là tổng phụ khi các con đã được cộng |
| GWT-02 | DH-1001 đã chấp nhận, hệ thống chỉ ghi nhận một lần thu | Khách gửi lại cùng ý định đặt do mất kết nối | Dẫn về DH-1001, cùng CG-01 và một quyền quà; không tạo thêm đơn, giữ tồn hoặc khoản thu |
| GWT-03 | Kiện A đã giao, B chưa giao | Khách xem đơn và phiếu A | A chỉ có 4 đơn vị thực nằm trong kiện; đơn thể hiện túi còn chờ, không ghi đã giao đủ |
| GWT-04 | Khách đã nhận đủ và được duyệt trả 1 bình, RF-01 đang xử lý | Khách mở trang trả hàng | Hiện được duyệt/đang hoàn 135.000, chưa ghi đã hoàn; quà giữ lại theo chính sách đã chốt |
| GWT-05 | RF-01 hoàn thành 135.000 đã được xác nhận | Cùng xác nhận RF-01 đến lần nữa | Vẫn một khoản hoàn 135.000, thu ròng 363.000; không xóa lịch sử 2 bình đã giao |
| GWT-06 | Hai giỏ cùng nhìn thấy chiếc chổi cuối, chưa đơn nào được cam kết | Một yêu cầu được chấp nhận trước theo quy tắc giữ tồn | Chỉ một cam kết đủ cấu hình; giỏ còn lại nhận lý do chưa thể chấp nhận và lựa chọn hợp lệ, không âm thầm thiếu chổi |

**Ngoại lệ quà cuối trước chấp nhận:** nếu một giỏ khác đã giữ túi cuối, không được ghi QT-01 đã cam kết trên DH-1001 rồi xóa dòng quà. Trong nhánh giả định được chọn cho bài, luồng dừng chấp nhận và đưa lại đề nghị để khách quyết định theo lựa chọn được chương trình cho phép; nếu đổi hoặc bỏ quà thì lưu sự đồng ý và ảnh chụp cuối cùng trước chấp nhận. Không áp nhánh này cho đơn đã được cam kết quà: thiếu sau chấp nhận là nghĩa vụ còn mở, cần theo mục 7–9.

**Ngoại lệ cập nhật đến muộn:** một xác nhận thu xuất hiện sau khi thời hạn giữ hàng đã hết không tự cho phép hiển thị combo đã sẵn sàng giao. Phải đối chiếu lần thu với đơn và hiệu lực cam kết thực hiện; trạng thái cần xử lý tiền/thiếu hàng phải hiện riêng theo quy trình đã xác nhận, không giữ lại hàng lần hai hoặc tự nhận đã hoàn cho khách.

## Lỗi thường gặp và cách sửa

| Lỗi / cách làm sai | Biểu hiện cần phát hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa yêu cầu cụ thể |
|---|---|---|---|
| Cộng cha và con | Mở chi tiết làm tổng tăng từ 498.000 lên 858.000 | Cùng 360.000 của combo được tính hai lần | Chọn tổng nhóm hoặc chi tiết; trong chi tiết, CG-01 là tiêu đề/tổng phụ không cộng |
| Quà chỉ là câu quảng cáo | Kho không có dòng TUI-Q để nhặt | Quyền lợi không chuyển thành nghĩa vụ thực hiện nên khách nhận thiếu | Tạo dòng quà có SKU, lượng, nguồn quyền lợi và trạng thái, dù khoản phải trả 0 |
| Gộp mọi dòng cùng SKU | Bình mua rời và bình thuộc combo thành một dòng | Mất nguồn giá, nhóm và cơ sở hoàn từng lượng | Giữ định danh dòng/nhóm riêng; chỉ gộp hiển thị nếu vẫn truy được phân bổ và lượng gốc |
| Đổi tên theo danh mục hiện tại | Đơn cũ mang tên combo hoặc quà mới | Ảnh chụp giao dịch bị thay thế, khách không đối chiếu được món đã mua | Giữ tên, biến thể và điều kiện đã chấp nhận; thông tin mới là lớp bổ sung riêng |
| Hiển thị giá tham khảo như tiền trả | Túi hiện 60.000 trong tổng hàng hoặc đề nghị hoàn | Trộn giá trị quảng bá với khoản tiền đã trả, sinh thu/hoàn giả | Ghi rõ tham khảo 60.000, khách trả 0; không cộng vào tổng hay hoàn riêng 60.000 |
| Trừ mã giảm hai lần | Con đã giảm nhưng cuối đơn lại trừ 52.000 | Không phân biệt giá trước và sau phân bổ nên tổng hụt | Gắn nhãn nền tiền; với các dòng 270.000/90.000/108.000 không trừ SAVE10 lần nữa |
| Kết luận giao xong theo hàng có tiền | Túi còn thiếu nhưng đơn ghi đã giao hết | Tổng hợp bỏ qua dòng vật lý có tiền 0, đóng mất nghĩa vụ | Dùng cả các dòng cần thực hiện; ghi hàng mua đã giao, quà chờ giao hoặc kết quả thỏa thuận khác |
| Đưa toàn đơn vào mọi kiện | Phiếu A liệt kê túi nằm ở B như món trong A | Người nhận tưởng thiếu hàng, lượng giao có thể bị đếm lặp | Tách phiếu tổng và phiếu kiện; ghi lượng trong kiện, món ngoài kiện chỉ là chú thích |
| Dùng giá hôm nay để hoàn | Một bình hoàn theo giá mới thay vì 135.000 | Không dùng phân bổ lịch sử, làm lệch tiền đã trả | Tham chiếu dòng OL-01 và lượng đủ điều kiện; giải thích tiền lịch sử được duyệt |
| Trả lẻ làm tính lại âm thầm | Chổi giữ lại tăng về giá rời 150.000 | Áp quy tắc sửa giỏ vào cam kết đã giao, trái chính sách ví dụ | Chốt riêng chính sách hủy/trả; ca này giữ chổi 90.000, không tự tăng giá hoặc thu hồi quà |
| Gửi lại sinh thêm quà | Một lần hưởng có hai dòng quà hoặc hai giữ tồn | Đếm số lượt bấm/thông báo thay vì cùng ý định và quyền lợi | Nhận diện yêu cầu lặp, trả lại cùng đơn và cùng nguồn hưởng; lần mua mới vẫn có định danh mới |
| Đánh đồng duyệt hoàn với đã hoàn | Báo khách đã nhận tiền ngay khi gửi lệnh | Trạng thái tiền không có xác nhận hoàn thành, khó xử lý hoàn lỗi | Tách dự kiến, được duyệt, đang hoàn và hoàn thành; chỉ cộng thành công RF-01 một lần |

Một mẫu đẹp nhưng không giải thích được các sai lệch này chưa phải yêu cầu hoàn chỉnh. Người phân tích cần đưa ra quyết định cụ thể về tiền, lượng và quyền lợi, thay vì chỉ yêu cầu “hiển thị đúng combo và quà”.

## Bài thực hành

### Bài tập 1 — Phát hiện cộng tiền hai lần

Đơn theo mục 3 có bản xem chi tiết ghi: “Bộ chăm bình 360.000”, “hai bình 270.000”, “chổi 90.000”, “khăn 108.000”, “túi quà 0”, “phí giao hàng 30.000”. Hệ thống cộng mọi dòng thành 858.000 đồng.

Hãy xác định dòng nào được cộng, dòng nào chỉ là tổng phụ, tổng đúng là bao nhiêu và phải gắn nhãn thế nào để người mua hiểu giá trị 360.000 đồng.

<details>
<summary>Tự đối chiếu bài 1</summary>

Bảng đang cộng cả 360.000 của nhóm lẫn 270.000 + 90.000 của thành phần. Với chế độ chi tiết, “Bộ chăm bình: tổng sau ưu đãi 360.000 đồng” là tiêu đề hoặc tổng phụ không cộng thêm. Chỉ cộng 270.000 + 90.000 + 108.000 + 0 + 30.000 = 498.000 đồng. Các giá thành phần là giá trị phân bổ sau ưu đãi, không phải giá bán rời. Không trừ thêm SAVE10 vì đã phân bổ vào các giá trị đang hiển thị.

</details>

### Bài tập 2 — Quà nằm ở kiện sau

Một đơn có đúng cấu hình và số tiền ở mục 3. Kiện A đã giao hai bình, một chổi và một khăn. Túi quà đã được xác nhận nhưng kiện B chưa bàn giao cho người nhận. Trang đơn ghi “Đã giao đủ 5 sản phẩm”; phiếu A ghi cả một túi quà; phần chăm sóc khách không còn dòng quà vì số tiền bằng 0.

Hãy chỉ ra ba vấn đề cần sửa. Liệt kê hàng nằm trong kiện A và quyền lợi còn mở. Có cần đổi số tiền phải trả chỉ để thể hiện việc tách kiện không?

<details>
<summary>Tự đối chiếu bài 2</summary>

Thứ nhất, thông báo đã giao đủ là sai vì một túi còn chờ. Cần thể hiện hàng mua đã giao và túi quà còn mở; chỉ số số món cũng phải được định nghĩa rõ. Thứ hai, phiếu A chỉ ghi hai bình, một chổi, một khăn trong lượng của A; túi chỉ có thể ở ghi chú chưa nằm trong kiện A. Thứ ba, màn hình chăm sóc khách phải giữ dòng quà cùng nguồn quyền lợi, lượng và trạng thái dù tiền bằng 0. Tách kiện không tự thay đổi khoản phải trả 498.000 đồng của đơn đã chấp nhận; khoản phí mới nếu có phải có căn cứ và thỏa thuận riêng, không tự cộng vì quà được giao sau.

</details>

### Bài tập 3 — Một lần trả, hai thông báo hoàn

Khách đã trả đủ 498.000 đồng và nhận đủ hàng theo mục 3. Một bình được duyệt trả; các món còn lại và quà được giữ theo chính sách giả định. Hệ thống gửi lệnh hoàn 135.000 đồng. Sau đó có hai thông báo cùng tham chiếu một lần hoàn thành công. Trang đơn định ghi “đã hoàn 270.000 đồng”; một nhân viên đề nghị tính lại chổi còn giữ theo giá rời 150.000 đồng.

Hãy xác định số tiền hoàn thành công, số tiền thu ròng, giá trị hàng còn giữ, cách xử lý hai thông báo và cơ sở từ chối hay chấp nhận đề nghị tính lại chổi.

<details>
<summary>Tự đối chiếu bài 3</summary>

Hai thông báo cùng một lần hoàn không tạo hai khoản hoàn. Tiền hoàn thành công là 135.000 đồng sau khi đã có xác nhận hợp lệ; tiền thu ròng là 498.000 − 135.000 = 363.000 đồng. Hàng còn giữ có giá trị lịch sử 135.000 + 90.000 + 108.000 = 333.000 đồng; cộng phí giao hàng không hoàn 30.000 đồng được 363.000 đồng. Trước khi xác nhận hoàn thành, chỉ ghi được duyệt hoặc đang hoàn. Theo chính sách giả định, không tính lại chổi về giá rời vì đã cho phép trả lẻ theo phân bổ lịch sử và không định giá lại phần giữ. Quà giữ lại không làm phát sinh khoản thu hồi 60.000 đồng. Các phương án khác chỉ được dùng nếu có chính sách và thỏa thuận phù hợp, không do nhân viên tự thay cơ sở tính của đơn đã chấp nhận.

</details>

### Bài tập 4 — Thiết kế bộ đầu ra cho combo khác

Ca này độc lập với DH-1001. Combo CG-02 gồm 2 bút B1 và 1 vở V1, giá 500.000 đồng, phân bổ trước mã: mỗi bút 150.000, vở 200.000. Khách mua thêm một sách S1 giá 100.000. Mã giảm 10% áp dụng toàn bộ hàng trả tiền; một dấu sách M1 được tặng theo CG-02, giá tham khảo 20.000 nhưng khách trả 0. Phí giao 20.000 không được giảm. Hệ thống chấp nhận đơn và thu đủ một lần sau khi xác nhận đủ hàng/quà.

Kiện X giao hai bút và sách; kiện Y giao vở và dấu sách. Sau khi nhận đủ, khách được duyệt trả 1 bút, không tính lại phần giữ, không thu hồi quà, không hoàn phí. Thông báo xác nhận cùng lần hoàn gửi đến hai lần. Xét thêm nhánh **độc lập trước chấp nhận**: có hai giỏ tranh quà cuối; nếu không giữ được quà thì hệ thống dừng nhận đơn để khách xác nhận đề nghị mới, không tự xóa quà.

Yêu cầu:

1. Lập bảng tiền theo dòng sau mã, tổng hàng, phí và tổng phải trả; quy định dòng cha có cộng tiền không.
2. Viết nội dung phiếu X/Y và câu trạng thái khi X đã giao, Y chưa giao; giữ nguồn quyền lợi quà.
3. Viết 3 tiêu chí Given–When–Then: gửi lại cùng yêu cầu đặt, tranh quà cuối trước chấp nhận và xác nhận hoàn lặp.
4. Tính tiền hoàn thành công, tiền hàng còn giữ và thu ròng sau một lần hoàn; nêu trạng thái trước khi có xác nhận thành công.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Hai bút trước mã 300.000, giảm 30.000, còn 270.000 (135.000/bút); vở 200.000 − 20.000 = 180.000; sách 100.000 − 10.000 = 90.000; dấu sách 0. Tổng hàng 540.000, phí 20.000, phải trả 560.000 đồng. CG-02 chỉ nhóm khi đã cộng các con, không cộng lại 450.000 của combo sau mã và không trừ thêm 60.000 giảm mã.
2. X kê B1 × 2 và S1 × 1, tổng 3 đơn vị. Y kê V1 × 1 và M1 × 1, tổng 2 đơn vị; quà có nguồn hưởng CG-02 và tiền 0. Khi chỉ X đã giao, ghi “Hai bút và sách đã giao; vở và dấu sách còn chờ giao ở Y”, không ghi giao đủ. Giá trị đơn không đổi chỉ vì tách kiện.
3. GWT gửi lại: Given đơn đã chấp nhận cho cùng ý định, When gửi lại yêu cầu đặt, Then về cùng đơn/CG-02 và một suất quà, không thêm thu hoặc giữ tồn. GWT quà cuối: Given hai giỏ thấy một quà chưa được cam kết, When giỏ thứ nhất được giữ trước, Then giỏ sau dừng chấp nhận và cần xác nhận đề nghị mới; không ghi quà đã nhận cho cả hai. GWT hoàn: Given một lần hoàn bút đã thành công 135.000, When cùng xác nhận đến lại, Then tổng hoàn vẫn 135.000 vì chỉ có một lần hoàn.
4. Hoàn thành công 135.000, hàng còn giữ 135.000 + 180.000 + 90.000 = 405.000; thu ròng 560.000 − 135.000 = 425.000 = 405.000 + 20.000 phí. Quà được giữ với tiền 0, không khấu trừ 20.000 tham khảo. Khi chưa có xác nhận, chỉ ghi được duyệt hoặc đang hoàn 135.000, không ghi đã hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên combo và mã SKU không đủ để nhận diện một dòng được trả hàng?
2. Một dòng có tiền phải trả bằng 0 có luôn là quà và có thể bỏ khỏi phiếu kho không?
3. Có cần để giỏ, xác nhận đơn và phiếu kiện có cùng hình thức mới bảo đảm nhất quán không?
4. Vì sao không lấy lượng đã giao trừ hàng trả rồi ghi đè thành lượng “đã giao” mới?
5. Nếu giá chương trình hiện tại đổi, thông tin nào của đơn cũ phải được giữ và giá nào dùng cho hoàn?
6. Bản sao chứng từ và thông báo hoàn lặp khác gì với một lần giao hoặc hoàn bổ sung hợp lệ?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Tên có thể thay đổi hoặc trùng; cùng SKU còn có thể là mua rời, thành phần nhiều nhóm hoặc quà. Cần định danh dòng gốc, nhóm/nguồn hưởng và phân bổ lịch sử để biết đúng lượng cùng giá trị được trả.
2. Không. Tiền 0 còn có thể do giảm toàn bộ, thay bảo hành hoặc mẫu thử; quà cần nguồn quyền lợi rõ. Nếu là món vật lý phải giao thì vẫn cần lượng và thông tin thực hiện trên phiếu phù hợp, không bỏ vì không thu tiền.
3. Không. Giỏ nêu đề nghị, xác nhận đơn nêu cam kết, phiếu kiện nêu hàng trong kiện. Chúng được khác hình thức và mức chi tiết nhưng phải truy về cùng dòng gốc, bảo toàn tiền/lượng/quyền lợi trong cùng trạng thái.
4. Vì làm mất lịch sử đã từng giao và có thể khiến đơn tưởng cần giao lại. Giữ lượng giao thành công lũy kế; theo dõi trả được chấp nhận ở trục riêng và giới hạn lượng trả theo lượng đủ điều kiện chưa trả.
5. Giữ cấu hình, biến thể, tên hiển thị, giá/phân bổ, nguồn ưu đãi và điều kiện đã chấp nhận. Ca hoàn dùng lịch sử của đúng dòng và chính sách trả đã chốt, không dùng giá đang bán để viết lại đơn cũ.
6. Bản sao vẫn phản ánh cùng giao dịch; cùng thông báo RF-01 không sinh tiền mới. Lần bổ sung hợp lệ có định danh và phạm vi lượng/tiền riêng, tham chiếu dòng gốc và không vượt phần còn được giao/hoàn; không thể phân biệt chỉ bằng số lần nhận tin.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được combo đóng sẵn với combo ảo; cha ảo không tạo thêm yêu cầu xuất kho.
- [ ] Mọi thành phần có SKU/biến thể, lượng và định danh dòng/nhóm đủ truy ngược.
- [ ] Dòng quà có nguồn hưởng, lượng, tiền khách trả và trạng thái, không chỉ biểu tượng hoặc quảng cáo.
- [ ] Tổng nhóm và chi tiết phân bổ cho cùng trạng thái đều ra cùng khoản phải trả, không cộng cha/con hoặc giảm hai lần.
- [ ] Nhãn giá tham khảo của quà không tham gia tổng thu hoặc tiền hoàn giả.
- [ ] Giỏ nêu đúng quyền lợi dự kiến/giữ có hạn; xác nhận đơn chỉ ghi cam kết thực sự đã nhận.
- [ ] Phiếu từng kiện kê đúng lượng trong kiện và phân biệt rõ ghi chú về món nằm ngoài kiện.
- [ ] Trạng thái toàn đơn không che quà còn chờ và không suy đã thu từ việc đã chấp nhận đơn.
- [ ] Cùng ý định đặt hoặc cùng thông báo giao/thu/hoàn lặp không nhân đôi đơn, quyền lợi, lượng hay tiền.
- [ ] Có kết quả rõ ràng cho khách không giữ được thành phần/quà cuối trước chấp nhận, không thay cấu hình âm thầm.
- [ ] Trả từng phần dùng phân bổ lịch sử và lượng đủ điều kiện; giữ lịch sử giao, chính sách quà và phí.
- [ ] Tiền hoàn dự kiến/được duyệt/đang xử lý/thành công tách biệt; bản sao và điều chỉnh chứng từ có tham chiếu gốc.

## Kết luận

Thể hiện combo và quà là việc thiết kế một cách đọc nhất quán của cùng giao dịch. Giỏ giải thích đề nghị và điều kiện còn phải kiểm tra; đơn ghi nhận cấu hình, tiền và quyền lợi đã chấp nhận; mỗi chứng từ chỉ phản ánh đúng phạm vi hàng hoặc tiền mà nó phục vụ.

Điểm quyết định không nằm ở việc cha hay con được in đậm. Cần nhận diện rõ dòng nhóm, dòng có tiền, dòng vật lý; giữ liên kết của quà với nguồn hưởng; bảo toàn số lượng và giá trị phân bổ qua giao tách, gửi lại, hủy và trả một phần. Khi khách hỏi “tôi đã mua gì, được tặng gì, còn thiếu gì và được hoàn bao nhiêu”, mọi bề mặt phải dẫn tới cùng một câu trả lời có thể đối chiếu.

## Tài liệu tham khảo

Các nguồn dưới đây minh họa cách một nền tảng tổ chức nhóm combo, dòng thành phần và phiếu kiện. Quy tắc QT-01, phân bổ số tiền và chính sách hoàn trong bài là giả định học tập đã nêu, không phải chính sách mặc định bắt buộc của các nền tảng.

1. [Shopify Developers — About product bundles](https://shopify.dev/docs/apps/build/product-merchandising/bundles). Tra mục vòng đời combo để đối chiếu cách giỏ, thanh toán và dòng đơn biểu diễn nhóm/thành phần, gồm tham chiếu thành phần về cha.
2. [WooCommerce — Product Bundles: Data Structures and Storage](https://woocommerce.com/document/bundles/bundles-data-structures-storage/). Tra phần Cart & Order Item Data để xem quan hệ dòng chứa/dòng thành phần được lưu từ giỏ sang đơn; dùng làm ví dụ khi yêu cầu không gộp mất nguồn nhóm.
3. [Shopify Help Center — Customizing packing slips](https://help.shopify.com/en/manual/fulfillment/managing-orders/printing-orders/customizing-packing-slips). Tra nội dung mặc định của phiếu: tên, biến thể, SKU và lượng trong chuyến so với tổng lượng đơn; hỗ trợ phân biệt phạm vi phiếu kiện với phiếu tổng.
