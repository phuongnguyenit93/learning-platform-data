# Đối chiếu số lượng đặt, giữ, xuất, giao và trả theo từng dòng hàng

Một đơn hàng có thể xuất hiện ở CRM, bán hàng, kho, cổng thanh toán và ERP nhưng mỗi hệ thống chỉ nắm một phần sự thật. “Đã thanh toán”, “đã xuất kho” và “khách đã nhận” không phải ba cách gọi của cùng một trạng thái. BA cần làm rõ từng đại lượng, nguồn chứng minh và cách nối chúng về đúng dòng hàng trước khi thiết kế báo cáo hay tiêu chí nghiệm thu.

Bài này tập trung vào số lượng. Các số tiền chỉ dùng để chỉ ra rằng luồng tiền không thay thế bằng chứng luồng hàng.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Lập bảng đối chiếu ở cấp dòng hàng thay vì chỉ gắn một nhãn trạng thái cho cả đơn.
- Phân biệt số giữ đang hiệu lực với số xuất, giao và trả lũy kế.
- Giải thích một chênh lệch là sai số thật, dữ liệu đến trễ hay chưa đủ bằng chứng.
- Viết quy tắc xử lý sự kiện trùng, thiếu và sai thứ tự mà không làm phát sinh thêm hàng hoặc giao dịch.
- Chuyển kết quả đối chiếu thành yêu cầu có thể kiểm thử và phân công người xử lý.

## 2. Thống nhất từ điển số lượng trước khi nối hệ thống

### 2.1. Chọn đúng hạt dữ liệu

Hạt dữ liệu là đơn vị mà một dòng kết quả biểu diễn. Với bài này, hạt tối thiểu là **đơn hàng + dòng hàng**. Nếu giao nhiều đợt hoặc qua nhiều kho, cần lưu chi tiết đợt xuất, kho và kiện hàng bên dưới rồi tổng hợp về dòng hàng.

Không dùng riêng mã hàng làm khóa: hai khách cùng mua hàng X không có nghĩa là hai giao dịch thuộc cùng một đơn. Không dùng riêng mã khách: một khách có thể có nhiều đơn và nhiều lần trả.

Đơn vị tính cũng phải thống nhất. “Hai bộ X” không được cộng trực tiếp với “hai chiếc linh kiện X”. Nếu nguồn dùng đơn vị khác, hợp đồng dữ liệu phải chỉ rõ hệ số quy đổi và phiên bản áp dụng.

### 2.2. Tách số lũy kế khỏi số dư

Trong mô hình đơn giản của bài, hàng được tính theo bộ và không cho giao vượt số lượng đã đặt sau hủy.

| Ký hiệu | Đại lượng | Cách hiểu | Nguồn bằng chứng chính |
|---|---|---|---|
| O | Số lượng đặt | Số lượng được chấp nhận trên dòng đơn | Bán hàng, phiên bản dòng đơn |
| C | Số lượng hủy | Phần chưa xuất đã được hủy hợp lệ, lũy kế | Bán hàng, quyết định hủy |
| H | Số lượng đang giữ | Số giữ còn hiệu lực tại thời điểm đối chiếu | Kho, phiếu giữ và lịch sử giải phóng |
| X | Số lượng đã xuất | Hàng thực rời kho cho dòng đơn, lũy kế | Kho, phiếu xuất đã xác nhận |
| G | Số lượng đã giao | Hàng khách đã xác nhận nhận, lũy kế | Bằng chứng giao/nhận được chấp nhận |
| T | Số lượng đã nhận trả | Hàng trả đã thực nhận, lũy kế | Kho, phiếu nhận trả |
| I | Số lượng trả nhập lại tồn đạt | Phần hàng trả đã kiểm đạt và nhập tồn bán được | Kho, kết quả kiểm và bút toán nhập |
| V | Tồn vật lý thuộc phạm vi đang xét | Hàng thực có trong kho; cần phân biệt đạt và không đạt | Sổ kho và kiểm kê |
| A | Tồn khả dụng | Tồn đạt có thể phân bổ cho yêu cầu mới | Kho, sau khi trừ giữ và các khoản chặn khác |

**H là số dư tại một thời điểm; X, G, T và I là các số lũy kế.** Sau khi xuất hai bộ, H có thể về 0 nhưng X vẫn bằng 2. Sau khi khách trả một bộ, G vẫn bằng 2 vì việc giao hai bộ đã xảy ra; T tăng lên 1.

“Khách yêu cầu trả”, “kho đã nhận trả” và “hàng trả bán lại được” là ba mốc khác nhau. Yêu cầu trả chưa làm tăng T; nhận trả chưa đương nhiên làm tăng I. Nếu hàng trả phải cách ly thì V có thể tăng nhưng tồn đạt và A chưa tăng.

### 2.3. Không ép mọi hệ thống làm chủ cùng một số

- Bán hàng làm chủ nghĩa vụ đặt, hủy và quyết định xử lý với khách.
- Kho làm chủ giữ, thực xuất, thực nhận trả và kết quả kiểm hàng.
- Nguồn xác nhận giao làm chủ bằng chứng khách đã nhận. Cần thống nhất ai có quyền xác nhận và bằng chứng nào được chấp nhận.
- CRM có thể hiển thị tiến độ để hỗ trợ khách, nhưng một nhãn “hoàn tất” không thay thế phiếu kho hay bằng chứng giao.
- Cổng thanh toán xác nhận thu, hoàn tiền. ERP quản lý chứng từ và công nợ; không suy ra số hàng thực nhận từ số tiền đã hạch toán.

Đây là phân định trách nhiệm theo dữ kiện của tình huống, không phải khẳng định rằng mọi doanh nghiệp đều triển khai hệ thống giống nhau.

## 3. Dựng sổ đối chiếu có thể truy vết

### 3.1. Bảng nối mã là điều kiện để cộng đúng

Một dòng bán hàng có thể nối tới nhiều phiếu xuất, nhiều kiện và nhiều phiếu trả. Mỗi dòng chi tiết của chứng từ cần chỉ ra nó thuộc dòng bán hàng nào và số lượng tương ứng.

| Dữ liệu cần nối | Khóa tối thiểu nên có | Cần tránh |
|---|---|---|
| Dòng đơn | Mã đơn, mã dòng, mã hàng, đơn vị | Nối chỉ bằng tên hàng |
| Giữ hàng | Mã giữ, dòng giữ, dòng đơn, kho | Cộng mọi lần chụp số giữ như giao dịch mới |
| Xuất hàng | Mã phiếu xuất, dòng phiếu, dòng đơn | Đếm cả phiếu nháp và phiếu đã xác nhận |
| Giao hàng | Mã vận đơn/kiện, mã sự kiện, dòng đơn và lượng phân bổ | Gán toàn bộ lượng của vận đơn cho mọi dòng đơn |
| Nhận trả và nhập lại | Mã nhận trả, dòng trả, dòng đơn gốc, kết quả kiểm | Nhập lại ngay khi khách mới yêu cầu trả |

Khi một vận đơn chứa nhiều dòng, cần bảng phân bổ số lượng theo dòng. Khi một phiếu có nhiều phiên bản, phải xác định phiên bản có hiệu lực và cách biểu diễn điều chỉnh. Không cộng cả phiên bản cũ lẫn phiên bản thay thế.

Nếu nối trực tiếp hai tập chi tiết “nhiều phiếu xuất” và “nhiều phiếu trả”, kết quả có thể nhân bản các dòng. Cách an toàn là tổng hợp riêng từng nguồn về cùng hạt dữ liệu rồi mới nối, đồng thời giữ đường dẫn tới chi tiết để điều tra.

### 3.2. Hợp đồng dữ liệu tối thiểu

Mỗi bản ghi nên mang: hệ thống nguồn, mã chứng từ hoặc sự kiện, mã đơn và dòng, loại nghiệp vụ, số lượng, đơn vị, trạng thái hiệu lực, thời điểm nghiệp vụ, thời điểm nhận dữ liệu và mã tham chiếu giao dịch gốc.

Hai thời điểm giải quyết hai câu hỏi khác nhau:

- **Thời điểm nghiệp vụ:** việc xuất/giao/nhận trả thực sự xảy ra khi nào?
- **Thời điểm nhận dữ liệu:** tại lúc lập báo cáo, bên nhận đã biết việc đó chưa?

Báo cáo “tính đến 11:02 theo dữ liệu đã nhận lúc 11:02” khác báo cáo dựng lại lịch sử sau khi mọi sự kiện đến đủ. Ghi rõ cách chốt thời điểm để không gọi một sự kiện đến trễ là hành vi sửa số liệu vô cớ.

### 3.3. Sự kiện trùng, sai thứ tự và thất lạc

Đối với API giao hàng, đối chiếu theo **mã vận đơn và mã sự kiện** trong phạm vi nguồn đã thống nhất:

1. Cùng sự kiện được gửi lại thì lưu dấu lần nhận lại nhưng không tăng số giao lần nữa.
2. Một vận đơn có nhiều sự kiện khác nhau là bình thường. Không loại tất cả sự kiện sau chỉ vì cùng mã vận đơn.
3. Không lấy “bản tin đến cuối cùng” làm trạng thái nghiệp vụ cuối cùng. Kiểm tra mốc nghiệp vụ, phiên bản và quan hệ chuyển trạng thái.
4. Nếu thiếu bằng chứng giao, đánh dấu “chưa xác minh” hoặc “thiếu sự kiện”, không tự biến nó thành “giao 0 bộ” hay “đã giao đủ”.
5. Nếu cùng mã sự kiện nhưng nội dung khác nhau, giữ bằng chứng và đưa vào hàng chờ điều tra thay vì âm thầm ghi đè.

BA phải xác định nguồn truy vấn bù, người xử lý và hạn xử lý. Việc chưa nhận bản tin không phải bằng chứng rằng giao hàng chưa xảy ra. Truy vấn hoặc phát lại sự kiện cũng không được tạo một lệnh giao hàng mới.

## 4. Các phép đối chiếu và giới hạn áp dụng

### 4.1. Công thức theo dòng hàng

Với mô hình không giao vượt, không đổi hàng tự động và C chỉ áp dụng cho phần chưa xuất:

- **Còn phải xuất = O − C − X.**
- **Đã xuất nhưng chưa có xác nhận giao = X − G.**
- **Khách đang giữ ròng = G − T**, khi mọi lượng trả đã nhận đều thuộc hàng từng giao cho khách.
- **Giữ chưa đáp ứng = max(0, O − C − X − H)** là lượng còn thiếu phân bổ, không mặc nhiên là lỗi.
- Trong cùng dòng: **0 ≤ H ≤ O − C − X**, **0 ≤ G ≤ X**, **0 ≤ I ≤ T ≤ G** sau khi đối chiếu đủ bằng chứng.

Đây là các ràng buộc kiểm tra cho mô hình đã nêu. Nếu dữ liệu đến lệch thứ tự làm G tạm lớn hơn X, không xóa bằng chứng giao để ép công thức đúng. Giữ nguyên bản ghi, đánh dấu thiếu phiếu xuất hoặc sai liên kết và xử lý nguyên nhân.

Hàng trả không tự làm tăng “còn phải xuất”. Nếu khách yêu cầu đổi hàng, cần một quyết định đổi và nghĩa vụ giao thay thế được định danh riêng, tránh vừa hoàn tiền vừa tự sinh giao lại.

### 4.2. Công thức tồn kho

Trong ca chỉ có một kho, không có tồn chặn khác:

**A = tồn đạt vật lý − H.**

Giữ hàng làm giảm A nhưng không làm giảm tồn vật lý. Khi xuất từ lượng đã giữ, kho đồng thời giảm tồn vật lý và giải trừ phần giữ tương ứng. Không trừ giữ thêm lần nữa sau khi đã xuất.

Nếu đầu kỳ có 3 bộ đạt và không có vận động nào ngoài đơn đang xét:

**Tồn đạt cuối kỳ = 3 − X + I.**

Công thức này chỉ đúng trong phạm vi giả định đó. Khi có đơn khác, nhập mua hoặc điều chỉnh kiểm kê, phải tính toàn bộ vận động kho liên quan; không dùng X của một dòng đơn để suy ra tồn toàn kho.

### 4.3. Chênh lệch phải kèm kết luận xử lý

| Dấu hiệu | Có thể là gì? | Hướng xử lý |
|---|---|---|
| O lớn hơn X, H bằng 0 | Chưa phân bổ hoặc giữ đã hết hạn | Kiểm tra nghĩa vụ còn hiệu lực và chính sách bán |
| X lớn hơn G | Đang vận chuyển hoặc thiếu xác nhận giao | Đối chiếu thời gian nghiệp vụ và bằng chứng giao |
| T lớn hơn I | Hàng trả đang kiểm hoặc không đạt | Tra phiếu kiểm; không tự tăng tồn khả dụng |
| G lớn hơn X | Thiếu dữ liệu xuất, sai liên kết hoặc đếm trùng | Khoanh vùng dòng và chứng từ; không sửa nguồn tùy tiện |
| CRM báo hoàn tất, kho còn giữ | Trạng thái suy diễn hoặc đồng bộ thiếu | Dùng dữ kiện theo từng nguồn để điều tra |

Báo cáo nên có cột lượng chênh, loại chênh, bằng chứng còn thiếu, người phụ trách, thời hạn và trạng thái xử lý. Một con số đỏ mà không có nơi tiếp nhận chưa phải yêu cầu nghiệp vụ hoàn chỉnh.

## 5. Thực hành: đối chiếu dòng L1 của DH42

### 5.1. Dữ kiện để tự làm

Tất cả mốc dưới đây cùng ngày, giờ Việt Nam. Cửa hàng bán hai bộ X, mỗi bộ 450.000 đồng; bỏ qua phí, thuế, chiết khấu. Nhánh chính không có vận động kho khác.

| Mốc | Dữ kiện liên quan |
|---|---|
| 08:55 | CRM có khách KH8 và cơ hội CH42 đã được chấp nhận |
| 09:00 | Bán hàng tạo DH42 từ CH42, dòng L1 đặt 2 bộ, hạn giữ đến 09:15 |
| 09:01 | Kho có 3 bộ đạt, GH42 giữ 2 bộ cho DH42 |
| 09:05–09:06 | Cổng xác nhận GD42 thu 900.000 đồng qua E7; E7 được gửi lại lúc 09:06 |
| 10:00–11:00 | Kho xuất 2 bộ cho L1 bằng PX42; khách xác nhận nhận đủ lúc 11:00 |
| 11:02 | ERP lập HD42 và PT42, ghi phải thu 900.000 đồng và đối trừ số đã thu |
| 15:00 | Bán hàng có TR42: khách trả 1 bộ; kho tiếp nhận NK42, kiểm đạt rồi nhập lại |
| 15:30 | ERP lập DC42 giảm nghĩa vụ 450.000 đồng; cổng HT42 xác nhận hoàn đủ 450.000 đồng |

Quyền thao tác: mỗi yêu cầu hoàn phải có người duyệt khác người đề nghị; kho xác nhận thực nhận; kế toán đối soát độc lập; người bán không có quyền tự ghi giao dịch cổng.

**Bài làm cần nộp:**

1. Bảng nối mã về DH42/L1, ghi rõ thông tin nào chưa được cung cấp.
2. Bảng O, C, H, X, G, T, I, tồn đạt và khả dụng tại 09:06, 11:02, 15:30.
3. Các số “còn phải xuất”, “đã xuất chưa xác nhận giao” và “khách giữ ròng”.
4. Giải thích vì sao E7 gửi lại không làm tăng bất kỳ số lượng hàng nào; vì sao nhận trả một bộ không biến G thành 1.
5. Một tiêu chí nghiệm thu cho việc nhập lại hàng trả và một tiêu chí cho sự kiện gửi trùng.

### 5.2. Tự đối chiếu: bảng nối mã

| Lớp dữ liệu | Mã trong đề | Ý nghĩa khi đối chiếu |
|---|---|---|
| Nguồn cơ hội | KH8, CH42 | Chỉ ra xuất xứ của DH42, không phải bằng chứng kho |
| Dòng nghĩa vụ | DH42/L1 | Gốc để gom số lượng 2 bộ X |
| Giữ và xuất | GH42, PX42 | Giữ 2 rồi xuất 2 cho cùng dòng L1 |
| Trả và nhận lại | TR42, NK42 | Yêu cầu trả 1 và thực nhận, kiểm đạt 1 |
| Thanh toán | GD42/E7, HT42 | Một khoản thu 900.000, một khoản hoàn 450.000 |
| ERP | HD42, PT42, DC42 | Chứng từ phải thu, đối trừ và điều chỉnh |

Đề đã mô tả quan hệ nghiệp vụ để giải bài, nhưng chưa cho mã chi tiết dòng trên các phiếu, mã vận đơn hay mã sự kiện giao hàng. Trong đặc tả triển khai cần bổ sung các khóa này; không tự coi PX42 là mã vận đơn. Với đề hiện tại, G = 2 được chứng minh bằng xác nhận của khách lúc 11:00, không phải bằng một API giao hàng giả định.

### 5.3. Tự đối chiếu: số lượng tại ba mốc

Không có hủy ở nhánh chính nên C = 0. Sau xuất, lượng giữ tương ứng đã được giải trừ.

| Mốc | O | C | H | X | G | T | I | Tồn đạt | A |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 09:06 | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 3 | 1 |
| 11:02 | 2 | 0 | 0 | 2 | 2 | 0 | 0 | 1 | 1 |
| 15:30 | 2 | 0 | 0 | 2 | 2 | 1 | 1 | 2 | 2 |

Tại 09:06, chưa có xuất hay giao theo lịch sử đề bài, nên X và G bằng 0 có căn cứ. Điều này khác tình huống tích hợp không biết G vì đang thiếu bản tin.

| Mốc | Còn phải xuất O − C − X | Đã xuất chưa xác nhận giao X − G | Khách giữ ròng G − T |
|---|---:|---:|---:|
| 09:06 | 2 | 0 | 0 |
| 11:02 | 0 | 0 | 2 |
| 15:30 | 0 | 0 | 1 |

Giải thích:

- **09:06:** giữ 2 không làm tồn vật lý từ 3 xuống 1. Chỉ khả dụng giảm còn 1. Hai lần nhận E7 vẫn là một sự kiện thu, không sinh thêm phiếu thu hay tạo thêm lượng giữ.
- **11:02:** xuất 2 làm tồn còn 1, giải trừ giữ về 0. X = G = 2 vì đã có cả bằng chứng xuất và nhận đủ. ERP có công nợ sau đối trừ bằng 0, nhưng kết luận giao đủ dựa trên bằng chứng giao.
- **15:30:** G vẫn là 2, T = I = 1. Tồn đạt tăng từ 1 lên 2. Khách giữ ròng 1 bộ, tiền thu ròng 450.000 đồng và công nợ bằng 0. Các số này khớp trong ca đơn giản đã bỏ qua phí, thuế, chiết khấu; không dùng chúng để suy diễn số lượng trong ca khác.

## 6. Nhánh độc lập: thu tiền sau khi quyền giữ đã hết

### 6.1. Đề bài

Bắt đầu lại từ 09:01, không nối tiếp kết quả trả hàng của nhánh chính. Không có E7 trước hạn. Lúc 09:15 kho giải phóng giữ; 09:16 hàng đã bán hết cho người khác; 09:18 mới nhận được kết quả thu 900.000 đồng. Chính sách không bán âm và không chờ bổ sung hàng.

Hãy xác định lượng có thể xuất cho DH42, người xác minh khoản thu và bằng chứng cần có để đóng hồ sơ.

### 6.2. Tự đối chiếu và hướng xử lý

- H của DH42 về 0 tại 09:15. Lúc 09:18 không còn hàng khả dụng để thực hiện DH42 theo chính sách đã cho. X = G = T = I = 0 đối với dòng L1 trong nhánh này.
- O vẫn là 2 trong lịch sử. Chưa được coi C = 2 chỉ vì hết giữ; phải có quyết định hủy được ghi nhận tại bán hàng. Khi hủy đủ 2 được xác nhận, O − C − X = 0.
- Việc “bán hết cho người khác” không cung cấp đủ phiếu xuất của những đơn đó để suy ra chính xác tồn vật lý toàn kho. Chỉ kết luận không còn lượng khả dụng phục vụ DH42; không nhập bừa V = 0 vào sổ kho.
- Bộ phận được phân quyền tra giao dịch tại cổng xác minh mã giao dịch, trạng thái thu, số tiền và liên kết với DH42; kế toán đối soát độc lập. Người bán không tự ghi thêm giao dịch thu để làm số khớp.
- Bán hàng ghi nhận đơn không thể thực hiện, xử lý hủy theo quyền hạn và thông báo cho khách rằng khoản thu đã được xác minh nhưng không thể giao hàng. Tạo đề nghị hoàn đủ 900.000 đồng với mã riêng; người duyệt phải khác người đề nghị.
- Theo dõi đến xác nhận hoàn cuối tại cổng và đối chiếu ERP. Trước xác nhận đó, hồ sơ vẫn còn khoản chờ hoàn; chỉ kết luận tiền ròng bằng 0 sau khi hoàn được xác nhận.

Thông tin hoàn tiền đang chờ trên CRM không phải căn cứ tạo lệnh hoàn thứ hai. Tra đúng giao dịch hoàn đã có và chuyển dòng chờ cho kế toán theo dõi.

Nhánh này chỉ ra một yêu cầu quan trọng: **thu tiền thành công không tự khôi phục quyền giữ đã hết hạn**. Việc phân bổ lại phải có kiểm tra tồn và chính sách, không chỉ đổi nhãn đơn sang “đã trả tiền”.

## 7. Chuyển kết luận thành yêu cầu và nghiệm thu

### 7.1. Mẫu yêu cầu ngắn

> Hệ thống phải cho phép đối chiếu từng dòng đơn theo thời điểm chốt, thể hiện số đặt, hủy, giữ hiệu lực, xuất, giao, nhận trả và trả nhập tồn đạt. Mỗi số tổng phải truy được về chứng từ nguồn. Dữ liệu thiếu hoặc chưa xác minh phải được phân biệt với số 0.

Để triển khai được, bổ sung đơn vị, quy tắc phiên bản, thời hạn đồng bộ và người xử lý cho từng nguồn. Trong BPMN, thể hiện bước giữ, hết hạn giữ, xuất, xác nhận giao và nhận trả ở đúng vai trò. Nếu dùng bảng quyết định, tách điều kiện “có nghĩa vụ còn hiệu lực”, “còn tồn khả dụng” và “đã thu tiền”; không gộp thành một nhãn “đơn hợp lệ”.

### 7.2. Bộ tiêu chí nghiệm thu mẫu

| Tình huống | Kết quả cần quan sát |
|---|---|
| Giữ 2 bộ từ 3 bộ đạt | H = 2, tồn đạt = 3, A = 1; có liên kết GH42 → DH42/L1 |
| Xuất đủ 2 bộ đang giữ | X tăng lên 2, H về 0, tồn đạt về 1; không trừ giữ lần hai |
| Khách mới yêu cầu trả 1 bộ | Có yêu cầu trả, nhưng T và I chưa tăng nếu kho chưa thực nhận |
| Kho nhận và kiểm đạt NK42 một bộ | T = I = 1, tồn đạt tăng một lần; G giữ nguyên 2 |
| Nhận lại E7 | Không tạo khoản thu thứ hai, không tăng O, H, X hoặc G |
| Nhận lại cùng sự kiện giao | G không tăng lần hai; tra được lần nhận trùng |
| Nhận sự kiện giao trước dữ liệu xuất | Giữ bằng chứng, đánh dấu thiếu liên kết/dữ liệu xuất; không tự xóa hay tự tạo phiếu nguồn |
| Thiếu bản tin giao | Hiển thị chưa xác minh, có hàng chờ và nguồn đối soát bù; không tự kết luận giao đủ |
| Có kết quả thu sau khi hết giữ và hết hàng | Không xuất âm, không tự phục hồi GH42; mở xử lý hủy/hoàn có kiểm soát |
| Người đề nghị tự duyệt hoàn | Bị từ chối; lịch sử vẫn ghi được người đề nghị và người duyệt hợp lệ khác nhau |

Mỗi ca kiểm thử cần chỉ rõ dữ liệu trước, sự kiện tác động, số liệu sau và chứng từ chứng minh. Không chỉ kiểm tra màu hoặc tên trạng thái trên màn hình.

### 7.3. Đo chất lượng sau thay đổi

Ba chỉ số đủ để bắt đầu:

1. **Tỷ lệ dòng lệch số lượng:** số dòng có chênh lệch chưa giải thích được chia cho số dòng đủ điều kiện đối chiếu trong kỳ. Tách dòng đang trong thời hạn đồng bộ khỏi lỗi quá hạn.
2. **Thời gian chờ giải quyết chênh lệch:** từ lúc ghi nhận chênh lệch đến khi có bằng chứng đóng hồ sơ. Báo cả tuổi các dòng chưa đóng, tránh chỉ đo những ca giải quyết nhanh.
3. **Tỷ lệ tác động nghiệp vụ trùng:** số sự kiện nguồn gây cập nhật lượng hoặc giao dịch lặp chia cho số sự kiện nghiệp vụ duy nhất đã xử lý. Việc nguồn gửi lại nhiều không tự đồng nghĩa hệ thống đã đếm trùng.

Chốt trước thời hạn cho phép, mẫu số và người chịu trách nhiệm. So sánh cùng phạm vi trước và sau thay đổi để đánh giá giá trị, thay vì chỉ đếm số báo cáo mới.

## 8. Checklist trước khi bàn giao

- [ ] Mỗi số lượng có định nghĩa, đơn vị, nguồn chứng minh và thời điểm chốt.
- [ ] Bảng nối mã đi được từ chứng từ giữ, xuất, giao, trả về đúng dòng đơn.
- [ ] Số dư giữ không bị cộng như số lũy kế; hàng trả không bị trừ mất lịch sử đã giao.
- [ ] Tồn vật lý, tồn đạt và khả dụng được phân biệt.
- [ ] Sự kiện gửi trùng không gây tác động lặp; sự kiện thiếu không bị đổi thành số 0.
- [ ] Có cách đối soát sự kiện giao sai thứ tự theo mã vận đơn và mã sự kiện.
- [ ] Chênh lệch có người tiếp nhận, bằng chứng và hạn xử lý.
- [ ] Kho xác nhận thực nhận, người đề nghị không tự duyệt hoàn, kế toán đối soát độc lập.
- [ ] Nhánh thu muộn được kiểm thử riêng, không cộng vào nhánh giao và trả bình thường.

**Điểm cốt lõi:** đối chiếu tốt không làm mọi cột bằng nhau. Nó giải thích vì sao mỗi cột có giá trị đó, ai làm chủ bằng chứng và khi nào một chênh lệch cần hành động.

