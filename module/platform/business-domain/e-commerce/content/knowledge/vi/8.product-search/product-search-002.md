# Xác định cách tìm theo tên, mã, thương hiệu và thuộc tính

> **Trọng tâm:** Đặc tả riêng cách khớp tên, mã, thương hiệu và thuộc tính rồi kết hợp chúng thành một tập kết quả giải thích được. **Nguyên tắc cốt lõi:** Mọi điều kiện bắt buộc phải cùng thỏa trên đúng đối tượng và đúng biến thể; khớp tìm kiếm không thay thế quyền xem, quyền mua hay dữ liệu giao dịch đã chốt.

## Mục tiêu học tập

- Phân biệt mã gốc, SKU, tên và ID thương hiệu để chọn đúng cấp khớp và cấp trả kết quả.
- Xây dựng quy tắc chuẩn hóa theo từng loại trường mà không làm mất cấu trúc mã hoặc ý nghĩa đơn vị.
- Kiểm chứng tổ hợp AND/OR trên cùng một biến thể, bao gồm giá, tồn và phạm vi công bố.
- Thiết kế kết quả rỗng, xung đột mã/bộ lọc và gợi ý gần mà không tự đổi điều kiện khách đã chọn.
- Lập bảng quyết định và tiêu chí nghiệm thu nối tìm kiếm với giỏ/đơn, bảo vệ chiếc cuối và khoản hoàn theo từng dòng.

Một ô tìm kiếm không có nghĩa là chỉ có một cách hiểu nhu cầu mua hàng. Khách nhập “áo thun atlas đen L” đang kết hợp tên loại hàng, thương hiệu và hai thuộc tính; khách dán “AT-TS-001-BLK-L” lại đang chỉ một biến thể cụ thể. Nếu hai yêu cầu này cùng được xử lý như một chuỗi từ bất kỳ, cửa hàng có thể trả đúng tên sản phẩm nhưng sai cỡ, hoặc hiển thị mã gần giống thay cho mặt hàng khách đã xác định.

Bài này xây dựng quy tắc nghiệp vụ cho bốn đường tìm: theo tên, mã, thương hiệu và thuộc tính. Trọng tâm là diễn giải đầu vào, xác định đơn vị kết quả và chứng minh vì sao một sản phẩm/biến thể được đưa vào danh sách. Không đi sâu vào lựa chọn công nghệ lập chỉ mục, thuật toán học máy hay cách triển khai bộ máy tìm kiếm. Những chính sách, mã và số tiền bên dưới là dữ liệu giả định để học; không phải quy định mặc định của một nền tảng thương mại điện tử.

## 1. Phân biệt bốn ý định trước khi viết quy tắc

| Đường tìm | Khách thường biết gì? | Đầu vào ví dụ | Cam kết cần có ở kết quả |
|---|---|---|---|
| Tên | Loại hàng, công dụng hoặc một phần tên | `áo thun`, `áo chạy bộ` | Kết quả có liên quan về tên/ngữ nghĩa đã được duyệt; không chỉ tình cờ chứa một từ trong mô tả |
| Mã | Định danh của sản phẩm hoặc biến thể | `AT-TS-001`, `AT-TS-001-BLK-L` | Mã khớp được giải thích rõ và dẫn tới đúng cấp định danh |
| Thương hiệu | Nhà sản xuất/nhãn hàng muốn mua | `Atlas` | Dùng quan hệ thương hiệu được quản lý, không suy từ chữ Atlas xuất hiện ở mô tả |
| Thuộc tính | Điều kiện cần của hàng muốn mua | màu đen, cỡ L, dung tích 750 ml | Có một biến thể hợp lệ thỏa đồng thời tổ hợp điều kiện, không ghép thuộc tính từ các biến thể khác nhau |

Cần phân biệt **điều kiện bắt buộc** với **tín hiệu liên quan**. Khi khách chọn bộ lọc cỡ L, kết quả chỉ có cỡ M không thể trở thành hợp lệ vì tên của nó rất gần. Khi khách chọn thương hiệu Atlas, một sản phẩm Aster có mô tả “dùng cùng phụ kiện Atlas” không thỏa điều kiện thương hiệu.

Không mặc định rằng mọi chuỗi đều có một cách hiểu duy nhất. `M` có thể là cỡ áo, ký tự trong mã hoặc một phần tên. `750` có thể là dung tích, giá trị trong mã hay một con số trong tên. Giao diện nên cho khách nhìn thấy các điều kiện đã nhận diện và chỉnh lại; hệ thống không được âm thầm biến suy đoán yếu thành bộ lọc bắt buộc rồi khiến khách không tìm thấy hàng.

### 1.1. Đặc tả đầu ra thay vì chỉ ghi “hỗ trợ tìm kiếm”

Một yêu cầu đủ dùng cần trả lời được:

- Tìm trong những trường nào và ở cấp sản phẩm hay biến thể?
- Điều kiện nào phải khớp chính xác, điều kiện nào được khớp gần?
- Cách xử lý dấu tiếng Việt, ký tự phân cách và số 0 đầu mã là gì?
- Khi đồng thời có tên, thương hiệu và thuộc tính, các điều kiện kết hợp ra sao?
- Một thẻ kết quả đại diện cho những biến thể nào và mở ra lựa chọn nào?
- Khi chỉ mục cũ, hết hàng hoặc thay đổi giá, khách được thông báo và kiểm tra lại ở đâu?

“Có sản phẩm này trong kết quả” chưa phải tiêu chí nghiệm thu đủ. Cần biết có đúng biến thể, đúng phạm vi nhìn thấy, đúng giá được trình bày và không tạo nhầm quyền mua hay không.

## 2. Chọn đơn vị tìm và đơn vị trả kết quả

### 2.1. Sản phẩm, biến thể và quyền được mua

Trong mô hình của cửa hàng giả định:

- **Sản phẩm gốc** gom nội dung chung: tên, thương hiệu, ngành hàng, mô tả.
- **Biến thể** là tổ hợp bán được: một mã SKU, màu/cỡ hoặc dung tích, giá và lượng có thể bán theo ngữ cảnh.
- **Thẻ kết quả** thường gom theo sản phẩm gốc để khách không gặp nhiều thẻ gần như giống nhau. Tuy vậy, điều kiện tìm màu/cỡ phải được kiểm ở cấp biến thể trước khi gom thẻ.
- **Quyền mua** còn phụ thuộc kênh, địa chỉ, người mua và thời điểm. Thấy kết quả không đồng nghĩa đã giữ hàng hoặc được chấp nhận đơn.

Có thể chọn giao diện trả thẳng biến thể cho tìm mã SKU. Dù giao diện trả thẻ sản phẩm hay dòng biến thể, phải giữ được liên kết tới biến thể đã khớp. Không đưa khách tới trang có cỡ mặc định khác rồi gọi đó là tìm đúng mã.

### 2.2. Bộ dữ liệu xuyên suốt

Cửa hàng bán trực tuyến tại một khu vực đã chọn. Giá là giá tiền hàng trước mã giảm; không có thuế tách riêng hoặc phí giao trong các phép tính của bài. Tồn khả dụng chỉ là ảnh chụp tại thời điểm lập tình huống, chưa có giao dịch giữ mới. `P106` không được công bố trên kênh khách đang dùng.

| Sản phẩm gốc | Tên | Thương hiệu | Mã biến thể | Thuộc tính | Giá | Tồn khả dụng | Công bố |
|---|---|---|---|---|---:|---:|---|
| P101, mã gốc `AT-TS-001` | Áo thun cotton cổ tròn | Atlas, `BR-AT` | `AT-TS-001-BLK-M` | đen, M, cotton | 300.000đ | 0 | Có |
| P101, mã gốc `AT-TS-001` | Áo thun cotton cổ tròn | Atlas, `BR-AT` | `AT-TS-001-BLK-L` | đen, L, cotton | 300.000đ | 1 | Có |
| P101, mã gốc `AT-TS-001` | Áo thun cotton cổ tròn | Atlas, `BR-AT` | `AT-TS-001-WHT-M` | trắng, M, cotton | 300.000đ | 2 | Có |
| P102, mã gốc `AT-RN-002` | Áo chạy bộ thoáng khí | Atlas, `BR-AT` | `AT-RN-002-BLK-M` | đen, M, polyester | 280.000đ | 3 | Có |
| P103, mã gốc `AS-TS-003` | Áo thun cơ bản | Aster, `BR-AS` | `AS-TS-003-BLK-L` | đen, L, cotton | 200.000đ | 4 | Có |
| P104, mã gốc `AT-BT-004` | Bình giữ nhiệt 750 ml | Atlas, `BR-AT` | `AT-BT-004-BLK-750` | đen, 750 ml, thép không gỉ | 350.000đ | 0 | Có |
| P105, mã gốc `BS-JK-005` | Áo khoác đi mưa | Bắc Sơn, `BR-BS` | `BS-JK-005-RED-M` | đỏ, M, polyester | 600.000đ | 2 | Có |
| P106, mã gốc `AT-LAB-006` | Áo mẫu nội bộ | Atlas, `BR-AT` | `AT-LAB-006-BLK-L` | đen, L, cotton | 100.000đ | 5 | Không |

Bộ lọc **chỉ còn hàng** trong ví dụ có nghĩa: tồn khả dụng lớn hơn 0 và biến thể hiện đủ điều kiện bán trong ngữ cảnh đang xét. Nếu chưa bật bộ lọc này, sản phẩm công bố nhưng hết hàng có thể xuất hiện với nhãn hết hàng; hành động mua không được trình bày như còn thực hiện được. Chính sách hiển thị hàng hết tồn có thể khác giữa các cửa hàng, nhưng phải được chốt trước khi kiểm thử.

### 2.3. Các trường cần quản lý

| Nhóm dữ liệu | Trường cần định nghĩa | Lỗi nghiệp vụ nếu bỏ qua |
|---|---|---|
| Định danh | ID sản phẩm, ID biến thể, mã gốc, SKU, mã khác nếu có | Khớp mã gốc nhưng đưa nhầm cỡ; trộn hai loại mã |
| Văn bản | Tên hiển thị, tên chuẩn hóa phục vụ tìm, từ đồng nghĩa được duyệt | Bỏ sót tên không dấu hoặc mở rộng nghĩa quá rộng |
| Thương hiệu | ID thương hiệu, tên chính thức, bí danh hợp lệ | Khớp nhãn hàng qua đoạn quảng cáo không đáng tin cậy |
| Thuộc tính | Mã thuộc tính, kiểu dữ liệu, đơn vị, giá trị chuẩn, phạm vi ngành hàng | So dung tích với cỡ áo hoặc “L” với lít |
| Phạm vi | Kênh công bố, ngành hàng, ngữ cảnh được xem/bán | Tìm đúng mã nhưng lộ hàng nội bộ |
| Thương mại | Giá áp dụng, điều kiện giá, tồn khả dụng, điều kiện mua | Thẻ hiển thị giá/thông tin của biến thể không khớp |
| Độ mới | Thời điểm/phiên bản dữ liệu tìm và kết quả kiểm tra gần nhất | Không giải thích được vì sao tìm thấy nhưng không mua được |

Đây là hợp đồng dữ liệu nghiệp vụ, không phải yêu cầu bắt buộc phải thiết kế đúng các bảng cơ sở dữ liệu như trên.

## 3. Tìm theo tên: mở rộng có kiểm soát

### 3.1. Những phép chuẩn hóa có mục đích khác nhau

Cửa hàng giả định chấp nhận tìm tên không phân biệt chữ hoa/thường, khoảng trắng dư và dấu tiếng Việt. Vì vậy ` AO   THUN ` có thể khớp “Áo thun”. Tên hiển thị vẫn giữ nguyên chính tả; không thay tên sản phẩm bằng phiên bản không dấu.

Các phép chuẩn hóa không được dùng chung máy móc cho mọi trường:

- Bỏ dấu hỗ trợ tên, nhưng có thể khiến hai tên riêng gần nhau hơn. Xếp hạng nên ưu tiên tên khớp đúng trước; đừng khẳng định hai thực thể là một chỉ vì cùng bản không dấu.
- Dấu gạch nối có thể là phân cách trong văn bản nhưng là một phần cấu trúc của mã. Tìm tên không được quyết định quy tắc đối với SKU.
- Ký hiệu `M`, `L`, `ml`, `l` cần được hiểu trong thuộc tính/đơn vị đã xác định. Đổi toàn bộ về chữ thường không đủ để biết “L” đang là cỡ hay lít.
- Viết tắt hoặc tên gọi địa phương cần một danh sách được quản lý theo ngành hàng. Không tự coi mọi từ gần nghĩa là sản phẩm thay thế.

### 3.2. Phạm vi khớp và cách giải thích

Với truy vấn `áo thun`, ưu tiên tên chính thức có cụm đó hoặc tên tương đương đã được cửa hàng duyệt. `P101` và `P103` phù hợp. `P102` mang tên “Áo chạy bộ thoáng khí”; không tự đưa vào nhóm khớp chính xác “áo thun” chỉ vì cùng là áo. Nếu cửa hàng muốn coi áo chạy bộ là một nhóm con liên quan, phải ghi rõ đó là mở rộng và phân biệt kết quả mở rộng khỏi kết quả khớp trực tiếp.

Có thể cho tìm trong tên và từ khóa tìm đã duyệt. Không nên để mọi nội dung mô tả, đánh giá khách hàng hoặc nội dung do người bán tùy ý nhập trở thành bằng chứng ngang hàng với tên chính thức. Chỉ cần chèn tên đối thủ trong mô tả là chiếm kết quả thương hiệu thì cam kết tìm kiếm đã sai.

Quy tắc khớp nhiều từ cũng cần chốt. Trong mẫu này, sau khi tách các điều kiện có cấu trúc đã được xác nhận, các từ tên còn lại đều phải được giải thích bằng tên/từ khóa được duyệt. Không mặc định `áo bình` trả toàn bộ áo cộng toàn bộ bình. Nếu nới điều kiện, giao diện phải nói đang gợi ý liên quan, không đổi nghĩa truy vấn âm thầm.

### 3.3. Sai chính tả và gợi ý sửa

Sửa lỗi nhẹ có thể giúp khách tìm hàng, nhưng là chính sách riêng:

1. Thử khớp theo quy tắc tên hiện hành.
2. Nếu không có kết quả, gợi ý cách viết gần và cho biết đã sửa gì.
3. Cho phép khách quay về tìm nguyên văn.
4. Không sửa một mã xác định thành mã khác rồi trả kết quả như đúng định danh.

Một gợi ý “Bạn có muốn tìm áo thun?” không tạo quyền thay mặt khách chọn sản phẩm, màu, cỡ hay thêm vào giỏ.

## 4. Tìm theo mã: xác định chính xác cấp định danh

### 4.1. Mã gốc không phải SKU

Nhập `AT-TS-001` tìm sản phẩm P101, có ba biến thể trong dữ liệu. Nhập `AT-TS-001-BLK-L` xác định biến thể đen, L. Khi khớp SKU, kết quả cần thể hiện đen/L đã được chọn hoặc tô rõ là biến thể khớp; nếu chuyển tới trang sản phẩm, vẫn phải mang lựa chọn đó sang trang.

Một mã vạch hoặc mã nhà cung cấp, nếu được hỗ trợ, phải có loại mã và phạm vi riêng. Không gán một chuỗi số cho SKU chỉ vì nó “trông giống mã”. Khi nhiều loại định danh nhận cùng một chuỗi, cần quy tắc phân giải minh bạch hoặc cho khách chọn đúng đối tượng, không chọn ngẫu nhiên dòng đầu.

### 4.2. Quy tắc chuẩn hóa mã được chốt trong ví dụ

- Bỏ khoảng trắng ở đầu/cuối.
- Không phân biệt hoa/thường đối với các mã chữ-số do cửa hàng quản lý này.
- Giữ ký tự gạch nối và số 0; không xóa dấu phân cách ở giữa, không cắt số 0 đầu.
- Không bỏ khoảng trắng ở giữa để biến mã sai thành một mã khác.
- Không tự thay `O` bằng `0`, `I` bằng `1` hoặc sửa lỗi gần giống.

Do đó ` at-ts-001-blk-l ` khớp SKU đen/L, còn `ATTS001BLKL` không phải khớp chính xác trong chính sách mẫu. Nếu doanh nghiệp có nguồn quét mã thường bỏ gạch nối, phải thêm dạng mã tương đương được phê duyệt, kiểm tra va chạm rồi mới chấp nhận. Không giải quyết bằng cách xóa mọi dấu trên tất cả mã.

### 4.3. Khớp chính xác, tiền tố và mã không tồn tại

| Đầu vào | Diễn giải trong mẫu | Kết quả mong đợi |
|---|---|---|
| `AT-TS-001-BLK-L` | SKU chính xác | Đúng P101, đen/L; không thay bằng M |
| `AT-TS-001` | Mã gốc chính xác | P101 và các lựa chọn biến thể hợp lệ |
| `AT-TS-001-BLK` | Chưa là mã đầy đủ | Có thể gợi ý hai SKU bắt đầu bằng chuỗi này nếu tính năng gợi ý mã được bật; từng SKU phải có nhãn, không nhận là exact match |
| `AT-TS-001-BLK-XL` | Mã không tồn tại | Thông báo không có mã phù hợp; không tự trả cỡ L như đúng yêu cầu |
| `AT-LAB-006-BLK-L` | Mã thật nhưng không công bố | Không trả hàng nội bộ hoặc chi tiết tồn/giá; không tiết lộ “có nhưng bị ẩn” cho khách không có quyền |

Ưu tiên khớp mã không đồng nghĩa được bỏ qua bộ lọc hay phạm vi. Nếu khách dán SKU Atlas nhưng đang chọn thương hiệu Aster, giao diện có thể báo các điều kiện không cùng khớp và mời bỏ bộ lọc. Không trả SKU đó trong tập kết quả vẫn gắn nhãn đang lọc Aster.

## 5. Tìm theo thương hiệu: dùng thực thể, không chỉ dùng chuỗi

Thương hiệu cần ID ổn định. “Bắc Sơn”, “Bac Son” và một bí danh được duyệt có thể quy về `BR-BS`; đổi cách viết hiển thị không nên làm mất liên kết sản phẩm với thương hiệu. Atlas (`BR-AT`) và Aster (`BR-AS`) là hai thương hiệu độc lập, không phải lỗi chính tả của nhau.

### 5.1. Chốt cách xử lý tên và bí danh

Với mẫu này:

- Chọn thương hiệu từ bộ lọc là điều kiện bắt buộc theo ID.
- Gõ `Atlas` trong ô chung được nhận diện thành đề xuất thương hiệu; khi áp dụng điều kiện, giao diện hiện thẻ `Thương hiệu: Atlas` để khách bỏ được.
- Tìm không dấu `Bac Son` có thể đề xuất Bắc Sơn. Khi dùng thành điều kiện, lọc theo `BR-BS`, không theo mọi nội dung chứa “Bac Son”.
- Chỉ bí danh được quản lý mới tạo quan hệ tương đương. Người bán không thể thêm “Atlas” vào trường từ khóa rồi trở thành hàng thương hiệu Atlas.
- Nếu một chuỗi vừa là nhãn hàng vừa là một phần tên sản phẩm của nhãn khác, không âm thầm áp bộ lọc. Cho chọn “thương hiệu Atlas” hoặc “tìm văn bản Atlas”, tùy chính sách giao diện.

Đối với bộ lọc nhiều thương hiệu, mẫu này cho phép OR trong cùng nhóm: chọn Atlas và Aster nghĩa là thuộc một trong hai thương hiệu. Nó không có nghĩa sản phẩm phải đồng thời thuộc cả hai.

### 5.2. Nhận diện không phải tự nới phạm vi

Nếu khách đã chọn Bắc Sơn rồi nhập “áo thun”, không có sản phẩm thỏa cả hai trong dữ liệu mẫu. Kết quả chính phải rỗng. Có thể gợi ý bỏ Bắc Sơn hoặc xem áo khoác Bắc Sơn, nhưng hai gợi ý là hai thay đổi truy vấn khác nhau; khách cần chủ động chọn.

Gộp các sản phẩm “có thương hiệu gần giống” vào danh sách đang lọc Bắc Sơn sẽ làm số lượng kết quả không còn kiểm chứng được và dễ dẫn tới mua nhầm.

## 6. Tìm theo thuộc tính: đúng kiểu, đúng phạm vi, đúng một biến thể

### 6.1. Giá trị thuộc tính phải có nghĩa trong ngành hàng

Thuộc tính có thể là tập giá trị lựa chọn (màu), hệ cỡ (M/L), số có đơn vị (750 ml), cờ có/không hoặc khoảng (dung tích từ 500 đến 1.000 ml). Không gom tất cả thành văn bản rồi so chuỗi.

| Thuộc tính | Quy tắc mẫu | Điểm cần tránh |
|---|---|---|
| Màu | Giá trị chuẩn `BLACK`, hiển thị “đen”; “black” là bí danh đã duyệt | Không suy từ ảnh chụp hoặc chữ “đen” ở đoạn hướng dẫn bảo quản |
| Cỡ áo | Giá trị thuộc hệ cỡ của ngành hàng; `L` là một giá trị | Không khẳng định L của hai thương hiệu có cùng số đo; bảng cỡ vẫn cần xem riêng |
| Dung tích | Lưu giá trị và đơn vị; chuẩn so sánh ml | `0,75 l` và `750 ml` tương đương sau chuyển đổi đã xác nhận, không phải tìm chứa số 750 |
| Chất liệu | Tập giá trị chuẩn, có quy định với vải pha | Không coi “cotton feel” tự động là cotton 100% |
| Giá | Khoảng bao gồm biên theo giá được định nghĩa | Không lọc bằng giá của biến thể khác hoặc giá chỉ áp dụng cho khách chưa đủ điều kiện |

Nếu cho nhập số theo dấu phẩy thập phân tiếng Việt, cần chốt `0,75 l` là 750 ml, không phải 75 l. Không bỏ dấu phẩy bằng một quy tắc dọn chuỗi chung. Ngược lại, `750` đơn lẻ trong ô tìm chung chưa đủ để kết luận khách muốn dung tích 750 ml nếu chưa có ngữ cảnh ngành hàng.

### 6.2. Một biến thể phải thỏa mọi điều kiện liên quan

Giả sử khách chọn trắng và L. P101 có biến thể trắng/M và đen/L nhưng **không có trắng/L**. Không được kết luận P101 thỏa vì tập màu của sản phẩm chứa trắng và tập cỡ chứa L. Hai giá trị đó thuộc hai dòng khác nhau.

Điều kiện đúng là: tồn tại ít nhất một biến thể có đồng thời màu trắng và cỡ L, đồng thời thỏa phạm vi và các điều kiện bắt buộc khác. Với dữ liệu mẫu, kết quả cho trắng/L rỗng.

Khi chỉ chọn đen và L, P101 và P103 thỏa. Nếu chọn thêm Atlas, chỉ P101 thỏa. Nếu đồng thời bật chỉ còn hàng, biến thể `AT-TS-001-BLK-L` còn một nên P101 vẫn thỏa ở ảnh chụp này.

### 6.3. Quy tắc AND/OR phải nhìn thấy được

Mẫu này dùng:

- OR giữa nhiều giá trị trong cùng thuộc tính: màu đen **hoặc** trắng.
- AND giữa các nhóm khác nhau: (đen **hoặc** trắng) **và** L **và** Atlas.
- AND với điều kiện còn hàng và phạm vi công bố.
- Khi hai nguồn nhập cùng đặt điều kiện cho một thuộc tính theo cách mâu thuẫn, không tự bỏ một nguồn. Giao diện báo xung đột hoặc yêu cầu khách thay điều kiện.

Ví dụ chọn đen/trắng cùng cỡ L, thương hiệu Atlas vẫn chỉ khớp biến thể đen/L của P101. Không hiển thị hình trắng/M như minh họa cho biến thể khớp rồi để khách nghĩ trắng/L đang có.

### 6.4. Giá và số lượng trên thẻ phải bám tập biến thể khớp

Nếu thẻ sản phẩm dùng “giá từ”, phải nói rõ giá từ những biến thể nào. Khi khách lọc L, giá của M rẻ hơn không được làm thẻ mang nhãn như L có giá đó. Có thể hiển thị “giá từ trong toàn bộ sản phẩm” riêng, nhưng không nên dùng làm mức giá áp dụng cho lựa chọn đã lọc.

Tương tự, P101 có tổng tồn ba đơn vị trong ví dụ nhưng chỉ có một chiếc đen/L. Nhãn “còn 3” trên kết quả tìm đen/L dễ khiến khách đặt hai chiếc rồi bị từ chối. Thông tin còn hàng phải bám biến thể hoặc được ghi rõ đang tổng hợp, không ngụ ý tồn có thể mua của tổ hợp đã chọn.

Số đếm bộ lọc cũng cần chọn đơn vị nhất quán. Mẫu này đếm **sản phẩm gốc có ít nhất một biến thể thỏa**, không đếm số biến thể và không đếm số chiếc tồn. P101 xuất hiện một lần dù hai biến thể cùng thỏa một truy vấn rộng.

## 7. Kết hợp bốn đường tìm thành một hợp đồng kết quả

### 7.1. Trình tự nghiệp vụ đề xuất

```mermaid
flowchart TD
    A["Khách nhập từ khóa và chọn bộ lọc"] --> B["Chuẩn hóa theo từng loại trường"]
    B --> C["Nhận diện mã hoặc đề xuất cách hiểu"]
    C --> D["Xác nhận điều kiện cấu trúc đang áp dụng"]
    D --> E["Giới hạn trong hàng được công bố và ngữ cảnh được xem"]
    E --> F["Tìm tập biến thể thỏa mọi điều kiện bắt buộc"]
    F --> G{"Có biến thể khớp?"}
    G -- "Có" --> H["Gom thẻ sản phẩm và giữ dấu vết biến thể khớp"]
    H --> I["Hiển thị lý do khớp, giá và tình trạng phù hợp"]
    G -- "Không" --> J["Giữ nguyên điều kiện và đề xuất thay đổi rõ ràng"]
    I --> K["Kiểm tra lại biến thể khi thêm giỏ và chấp nhận đơn"]
```

Đây là thứ tự lập luận cho yêu cầu nghiệp vụ, không áp đặt thứ tự thực thi nội bộ của một công cụ tìm kiếm. Phạm vi công bố và quyền xem luôn là ràng buộc, kể cả trường hợp mã khớp chính xác.

### 7.2. Bảng truy vấn và kết quả mong đợi

Chỉ các điều kiện đã nêu ở mỗi dòng được áp dụng. Nếu không ghi “chỉ còn hàng”, mẫu cho phép hàng công bố hết tồn xuất hiện kèm nhãn hết hàng.

| Mã ca | Từ khóa/điều kiện đã áp dụng | Sản phẩm trả về | Dấu vết khớp bắt buộc |
|---|---|---|---|
| Q01 | `ao thun` theo tên | P101, P103 | Khớp tên không dấu; P106 không được xuất hiện |
| Q02 | SKU `AT-TS-001-BLK-L` | P101 | Biến thể đen/L được chỉ rõ, giá 300.000đ, tồn ảnh chụp một |
| Q03 | Mã gốc `AT-TS-001` | P101 | Không giả định khách đã chọn màu/cỡ |
| Q04 | Atlas + đen + L + chỉ còn hàng | P101 | Chỉ biến thể đen/L thỏa, không gom thêm đen/M |
| Q05 | Trắng + L | Không có | Không ghép trắng/M với đen/L của P101 |
| Q06 | `áo thun` + Bắc Sơn | Không có | Không tự thay thương hiệu hoặc loại áo |
| Q07 | Atlas + ngành bình + dung tích 750 ml | P104 | Nhãn hết hàng; không cho hành động mua như còn tồn |
| Q08 | Điều kiện Q07 + chỉ còn hàng | Không có | Hết tồn bị loại theo bộ lọc, không đổi thành bình dung tích khác |
| Q09 | SKU `AT-TS-001-BLK-L` + Aster | Không có | Báo điều kiện không cùng khớp; không bỏ bộ lọc Aster âm thầm |
| Q10 | Atlas hoặc Aster + đen + L + chỉ còn hàng | P101, P103 | Mỗi sản phẩm một thẻ; giữ hai SKU khớp riêng |
| Q11 | SKU `AT-LAB-006-BLK-L` | Không có | Không tiết lộ dữ liệu mặt hàng chưa công bố |
| Q12 | `AT-TS-001-BLK-XL` | Không có mã chính xác | Không đánh tráo sang cỡ L; gợi ý gần phải tách riêng |

Kết quả rỗng không tự là lỗi hệ thống. Nó có thể chứng minh các điều kiện đã được giữ đúng. Chỉ nên gọi là lỗi khi có dữ liệu đủ điều kiện nhưng quy tắc tìm không đưa được vào kết quả, hoặc khi trạng thái hiển thị không khớp hợp đồng đã chốt.

### 7.3. Những thông tin cần giữ khi khách chuyển màn hình

Từ tìm kiếm sang chi tiết rồi thêm giỏ, ít nhất phải giữ được:

- Sản phẩm và biến thể đã khớp, nếu đã xác định được biến thể.
- Các điều kiện khách đã chọn và điều kiện nào chỉ là gợi ý.
- Ngữ cảnh giá/phạm vi như khu vực hoặc kênh đang áp dụng.
- Trạng thái hàng ở lần đọc mới nhất và kết quả kiểm tra lại.

Không dùng tên hiển thị làm khóa của dòng giỏ. Tên có thể đổi và nhiều sản phẩm có thể trùng tên. Dòng giỏ phải chỉ đúng biến thể và lựa chọn cụ thể, nếu không toàn bộ công sức tìm đúng SKU sẽ mất ở bước mua.

## 8. Kết quả tìm không phải cam kết tồn, giá hay ưu đãi

### 8.1. Phân biệt dữ liệu chỉ mục và quyết định giao dịch

Tại 09:00, khách A và B cùng nhìn thấy P101 đen/L còn một chiếc. Thời điểm đó cả hai trang tìm đều có thể đúng. Khi A được chấp nhận giữ chiếc cuối, B không được tiếp tục tạo một quyền giữ thứ hai dựa vào ảnh chụp cũ.

Quy tắc nghiệm thu cần bảo vệ số lượng ở điểm quyết định giao dịch, không yêu cầu trang tìm tự đóng vai trò khóa tồn. Khách B được báo biến thể vừa hết và có thể chọn biến thể khác; không tự đổi từ L sang M. Trong dữ liệu mẫu, M đen cũng hết; đổi sang trắng/M càng phải là lựa chọn mới của khách.

Nếu khách A gửi lại cùng một yêu cầu đặt hàng sau khi mạng chậm, hệ thống trả kết quả của cùng yêu cầu đã xử lý, không giữ thêm chiếc và không thu thêm tiền. Tìm thấy cùng SKU nhiều lần không tạo ra nhiều hàng để phân bổ.

### 8.2. Tách giá hiển thị và tiền phải trả của giỏ

Dữ liệu mẫu có giá tiền hàng P101 đen/L là 300.000đ và P103 đen/L là 200.000đ. Một ưu đãi giả định giảm 100.000đ cho giỏ có tiền hàng từ 500.000đ, áp dụng một lần và phân bổ theo giá trị dòng. Trong ca này khách đủ điều kiện; không có ưu đãi khác, thuế tách hay phí giao.

- Chỉ tìm và mua P101: tiền hàng 300.000đ, chưa đạt ngưỡng; không thể gọi 240.000đ là giá chắc chắn của SKU cho mọi khách.
- Giỏ một P101 và một P103: 500.000đ, giảm 100.000đ, tổng trả 400.000đ.
- Phân bổ giảm cho P101 là 60.000đ, P103 là 40.000đ; thực trả từng dòng lần lượt 240.000đ và 160.000đ.

Có thể hiển thị gợi ý “ưu đãi khi đủ điều kiện”, nhưng phải chỉ rõ điều kiện. Giá sau ưu đãi giỏ không nên trở thành trường tên/thuộc tính tĩnh khiến tìm giá tối đa 250.000đ trả P101 như chắc chắn mua được với giá đó. Nếu có tính năng lọc theo giá sau ưu đãi, phải định nghĩa ngữ cảnh giỏ và điều kiện tính; bài này dùng giá tiền hàng trước mã giảm để lọc.

### 8.3. Không lấy dữ liệu tìm hiện tại để tính hoàn tiền cũ

Sau khi đơn trên đã được chấp nhận và trả tiền, giả sử khách trả toàn bộ một dòng P101 đủ điều kiện hoàn. Chính sách ca học bảo lưu ưu đãi của hàng còn giữ, không có phí hoàn và chưa hoàn tiền lần nào. Khoản hoàn tiền hàng P101 là 240.000đ theo phân bổ lúc chấp nhận đơn, không phải 300.000đ trên trang tìm và cũng không phải một giá mới sau khi danh mục thay đổi.

P103 vẫn có thực trả 160.000đ; không tự truy thu ưu đãi của nó trong chính sách đã nêu. Nếu yêu cầu hoàn bị gửi lại, cùng nghĩa vụ hoàn chỉ được xử lý một lần. Thanh toán và vận chuyển chỉ cần được kéo vào đặc tả khi chúng làm thay đổi khả năng thực hiện, trạng thái đơn hoặc quyền lợi tiền của khách, không biến bài tìm kiếm thành bài triển khai cổng thanh toán.

### 8.4. Sửa tên, sửa mã và ngừng bán

Đổi tên không làm đổi định danh dòng giỏ/đơn. Sửa một mã cần chính sách giữ mã cũ làm bí danh hay ngừng nhận mã cũ; không mặc nhiên chuyển mọi mã cũ sang một sản phẩm mới. Nếu mã được tái sử dụng cho mặt hàng khác, phải có quy tắc phân biệt dữ liệu lịch sử, tránh đường dẫn tìm cũ khiến khách đặt nhầm.

Mặt hàng ngừng nhận đơn có thể còn ở ảnh chụp tìm chưa cập nhật. Khi thêm giỏ/chấp nhận đơn, cần kiểm tra trạng thái hiện hành và thông báo đúng phần bị ảnh hưởng. Không khôi phục quyền mua chỉ vì mã vẫn tìm thấy. Ngược lại, không tự hủy cả đơn đã được chấp nhận chỉ vì tên hàng vừa biến mất khỏi danh sách tìm.

## 9. Sản phẩm mẫu: bộ quy tắc tìm kiếm và nghiệm thu đầu-cuối

### 9.1. Bảng quyết định tối thiểu

| Quy tắc | Điều kiện | Kết quả có thể quan sát |
|---|---|---|
| R01 — Khớp tên | Tên/từ khóa hợp lệ thỏa truy vấn sau chuẩn hóa đã chốt | Thẻ có tên đúng và lý do khớp, không sửa tên gốc |
| R02 — Khớp SKU | Mã SKU chính xác và biến thể được phép hiển thị | Đúng biến thể; giữ màu/cỡ khi mở chi tiết |
| R03 — Khớp mã gốc | Mã gốc chính xác, sản phẩm được công bố | Thẻ sản phẩm; vẫn cần chọn biến thể nếu chưa có lựa chọn |
| R04 — Thương hiệu | ID thương hiệu thuộc tập khách chọn | Không dùng tên trong mô tả làm thay thế ID |
| R05 — Tổ hợp thuộc tính | Một biến thể thỏa đồng thời mọi nhóm điều kiện | Chỉ lấy biến thể đó làm cơ sở giá/tồn/ảnh liên quan |
| R06 — Phạm vi | Sản phẩm không công bố hoặc không được xem trong ngữ cảnh | Không trả trong danh sách, gợi ý mã hoặc số đếm dành cho khách này |
| R07 — Không khớp | Không có biến thể nào thỏa | Giữ điều kiện; gợi ý nới riêng, không trộn vào kết quả chính |
| R08 — Dữ liệu thay đổi | Kết quả tìm còn hàng nhưng kiểm tra giao dịch đã hết | Không nhận vượt tồn, không thay biến thể; báo kết quả kiểm tra mới |
| R09 — Giá/ưu đãi | Mức giá có điều kiện giỏ không áp cho mọi truy vấn | Trình bày điều kiện; tiền chốt và phân bổ lưu ở giao dịch |

Quyết định thiết kế quan trọng thứ nhất là kiểm điều kiện thuộc tính tại biến thể trước khi gom thẻ, vì khách mua một tổ hợp thật chứ không mua tập giá trị rời. Quyết định thứ hai là tách khớp định danh khỏi gợi ý gần, vì sai một ký tự mã có thể là một mặt hàng khác. Quyết định thứ ba là giữ ràng buộc phạm vi ngay cả khi mã chính xác, vì biết mã không phải quyền xem hay mua. Quyết định thứ tư là kiểm tra lại ở điểm chấp nhận giao dịch, vì dữ liệu tìm vốn có thể cũ mà vẫn phải bảo vệ chiếc cuối.

### 9.2. Tiêu chí nghiệm thu dạng Given–When–Then

1. **Tên không dấu:** Cho dữ liệu mẫu và không có bộ lọc, khi khách tìm ` AO THUN `, thì tập khớp tên gồm P101 và P103, không có P106; tên hiển thị vẫn có dấu.
2. **Đúng SKU:** Cho SKU đen/L được công bố, khi khách tìm `at-ts-001-blk-l` và mở kết quả, thì lựa chọn đen/L được giữ, không mặc định M.
3. **Không tự sửa mã:** Cho không tồn tại SKU `AT-TS-001-BLK-XL`, khi tìm mã này, thì không có kết quả khớp chính xác; cỡ L chỉ có thể là gợi ý được ghi nhãn riêng.
4. **Thương hiệu thật:** Cho P103 là Aster, khi lọc Atlas, thì P103 không xuất hiện dù một nội dung quảng cáo có nhắc Atlas.
5. **Không ghép biến thể:** Cho P101 chỉ có ba biến thể như bảng, khi chọn trắng/L, thì P101 không được tính là khớp.
6. **Nhiều nhóm điều kiện:** Cho chọn Atlas hoặc Aster, đen, L và chỉ còn hàng, khi tìm, thì có đúng hai thẻ P101/P103; từng thẻ tham chiếu đúng SKU L đen.
7. **Xung đột mã với bộ lọc:** Cho đang chọn Aster, khi nhập SKU Atlas, thì kết quả chính rỗng và bộ lọc không bị xóa âm thầm.
8. **Hết hàng có nhãn:** Cho P104 còn được công bố nhưng tồn bằng 0, khi tìm bình 750 ml không bật chỉ còn hàng, thì P104 có nhãn hết hàng; bật chỉ còn hàng thì nó bị loại.
9. **Không lộ hàng ẩn:** Cho P106 chưa công bố trên kênh, khi khách tìm mã đầy đủ, thì không trả tên, giá, tồn hoặc gợi ý xác nhận sự tồn tại của P106.
10. **Chiếc cuối:** Cho A/B cùng thấy một P101 đen/L, khi A được chấp nhận giữ trước, thì B không được nhận quyền giữ/đơn cho đơn vị thứ hai dựa trên dữ liệu tìm cũ.
11. **Gửi lại:** Cho yêu cầu đặt của A đã được xử lý thành công, khi gửi lại cùng mã yêu cầu và nội dung, thì không tạo thêm đơn, quyền giữ hoặc khoản thu.
12. **Đúng cơ sở giá:** Cho tìm theo giá tiền hàng tối đa 250.000đ, khi chưa có giỏ đủ ưu đãi, thì P101 giá 300.000đ không được trả như mặt hàng thỏa khoảng giá nhờ một ưu đãi giả định.
13. **Hoàn theo lịch sử:** Cho đơn giỏ hai dòng đã trả 400.000đ như mục 8.2, khi hoàn dòng P101 theo chính sách bảo lưu ưu đãi, thì hoàn tiền hàng 240.000đ; việc đổi giá trên trang tìm không làm thay kết quả.

Các tiêu chí này kiểm khả năng quan sát của sản phẩm. Chúng chưa yêu cầu một công cụ tìm kiếm cụ thể, nhưng đủ để phát hiện sai nghĩa truy vấn, sai biến thể, sai phạm vi và sai quyền lợi tiền.

### 9.3. Kịch bản đầu-cuối và nhánh ngoại lệ

Dùng nguyên tám biến thể tại mục 2.2 và chính sách giá tại mục 8.2. Khách A đã xác nhận các thẻ điều kiện: tên “áo thun”, thương hiệu Atlas hoặc Aster, màu đen, cỡ L, chỉ còn hàng. Bảng Q10 cho đúng hai thẻ P101/P103, mỗi thẻ chỉ giữ SKU đen/L đã khớp; ảnh, giá và lựa chọn khi mở chi tiết không lấy từ biến thể khác. Phần bàn giao cho phát triển/kiểm thử gồm bảng R01–R09, Q01–Q12, 13 tiêu chí tại mục 9.2 và dấu vết sau:

| Bước | Đầu vào/điều kiện | Đầu ra và bằng chứng cần đối chiếu |
|---|---|---|
| Diễn giải | Các điều kiện được khách xác nhận; kênh công bố hiện hành | Giữ riêng tên, tập ID BR-AT/BR-AS, màu BLACK, cỡ L; không coi thương hiệu là một từ trong mô tả |
| Khớp/gom | Dữ liệu ở mục 2.2 chưa đổi | Hai thẻ P101/P103, tham chiếu lần lượt AT-TS-001-BLK-L và AS-TS-003-BLK-L; tổng số sản phẩm bằng hai |
| Chọn mua | A chọn một chiếc của mỗi SKU | Hai dòng giỏ định danh bằng biến thể, giá trước ưu đãi 300.000đ/200.000đ; không coi lọc tìm là một lần giữ tồn |
| Chấp nhận | Tồn được kiểm tra còn đủ; A đủ điều kiện mã ở mục 8.2 | Một đơn được chấp nhận, giữ đúng một P101 và một P103; phân bổ giảm 60.000đ/40.000đ, thực trả 240.000đ/160.000đ |
| Gửi lại | A gửi lại cùng mã yêu cầu và cùng nội dung | Trả đơn cũ; không thêm đơn, lượng giữ hoặc khoản thu |
| Hoàn một phần đơn | Đơn đã trả 400.000đ; sau giao, A được chấp nhận trả dòng P101 theo mục 8.3 | Một nghĩa vụ hoàn tiền hàng 240.000đ, P103 giữ thực trả 160.000đ; lịch sử đơn là căn cứ, không phải giá tìm hiện tại |

**Nhánh ngoại lệ:** B nhìn cùng ảnh chụp P101 còn một nhưng đặt sau khi A đã giữ hợp lệ chiếc cuối. Kiểm tra giao dịch từ chối giữ mới của B, chỉ rõ SKU vừa hết và không đổi sang M/trắng. Khách B chỉ mua P103 nếu chủ động chọn và xác nhận giỏ mới. Nếu giỏ mới chỉ có một P103 giá 200.000đ, chưa đạt ngưỡng 500.000đ nên không tự thừa hưởng giá 160.000đ từ giỏ của A. Đây là giao dịch khác, không cộng dồn quyền ưu đãi giữa hai khách.

Bốn điểm thiết kế ngay trước mục 9.2 giải thích vì sao phải kiểm cùng biến thể, tách exact match/gợi ý, giữ phạm vi và kiểm lại tại giao dịch. Kịch bản trên thể hiện các quyết định đó bằng kết quả có thể đối chiếu từ truy vấn tới hoàn tiền; không yêu cầu một công nghệ tìm kiếm cụ thể.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Xóa mọi dấu và ký tự phân cách ở cả tên lẫn SKU | Quy tắc dành cho tên làm biến đổi định danh; hai mã khác nhau có thể va chạm | Chuẩn hóa theo trường. Tên được tìm không dấu; SKU mẫu chỉ trim ngoài và không phân biệt hoa/thường, vẫn giữ gạch nối/số 0 |
| Dùng chữ Atlas trong mô tả để vượt bộ lọc thương hiệu | Nội dung quảng cáo bị coi là quan hệ thương hiệu, làm P103 Aster thành hàng Atlas | Lọc BR-AT qua ID/bí danh được duyệt; đưa trường hợp mô tả nhắc đối thủ vào kiểm thử âm |
| Trả P101 cho trắng/L vì mỗi giá trị tồn tại ở một biến thể | Gom lên sản phẩm trước khi kiểm tổ hợp tạo ra biến thể không bán được | Kiểm tồn tại một SKU thỏa đồng thời trắng và L rồi mới gom; P101 phải bị loại trong dữ liệu mẫu |
| Ưu tiên SKU nên âm thầm bỏ thương hiệu khách đã lọc | Khớp định danh bị hiểu thành quyền bỏ ràng buộc, làm nhãn truy vấn và kết quả mâu thuẫn | SKU Atlas + Aster trả tập chính rỗng; chỉ gợi ý bỏ Aster để khách tự xác nhận |
| Hiển thị “còn 3” cho truy vấn P101 đen/L hoặc giá của cỡ khác | Tổng hợp sai cấp dữ liệu, khiến khách đặt số lượng/mức giá không có thật | Tính giá/tồn từ tập SKU khớp; đen/L chỉ có một trong ảnh chụp, giữ lựa chọn khi mở chi tiết |
| Lộ mã hàng ẩn trong gợi ý hoặc số đếm dù kết quả chính đã lọc | Kiểm quyền chỉ ở danh sách cuối, để kênh phụ xác nhận sự tồn tại của hàng nội bộ | Áp phạm vi cho cả kết quả, gợi ý và số đếm; kiểm Q11 ở mọi bề mặt, không trả tên/giá/tồn P106 |
| Dùng ảnh chụp tìm để giữ hàng hoặc tính lại hoàn tiền | Trộn lớp khám phá với giao dịch; có thể bán vượt chiếc cuối hoặc hoàn sai số đã trả | Kiểm tồn/điều kiện tại chấp nhận đơn; xử lý gửi lại theo giao dịch cũ; hoàn P101 240.000đ theo lịch sử phân bổ, không theo giá tìm |

## Bài thực hành

### Bài 1. Lập bảng kết quả cho truy vấn hỗn hợp

Dùng nguyên dữ liệu tại mục 2.2. Không có thay đổi tồn hay giá. Hãy ghi tập sản phẩm gốc và các biến thể khớp cho bốn truy vấn:

1. Thương hiệu Atlas; màu đen; cỡ M; bật chỉ còn hàng.
2. Tên `áo thun`; màu trắng; cỡ L; không bật chỉ còn hàng.
3. Mã gốc `AT-TS-001`; màu trắng; cỡ M; bật chỉ còn hàng.
4. SKU `AT-TS-001-BLK-L`; thương hiệu Aster.

Với mỗi truy vấn rỗng, giải thích điều kiện nào không đồng thời thỏa. Không nới điều kiện để “có hàng cho khách”.

<details>
<summary>Đối chiếu bài 1</summary>

1. P102, biến thể `AT-RN-002-BLK-M`: Atlas, đen/M, tồn ba. P101 đen/M tồn 0 nên không qua chỉ còn hàng; P106 bị chặn công bố dù còn tồn.
2. Không có. P101 có trắng/M, không có trắng/L; P103 chỉ có đen/L. Không ghép trắng của một biến thể với L của biến thể khác.
3. P101 với `AT-TS-001-WHT-M`, tồn hai. Mã gốc xác định sản phẩm, các bộ lọc tiếp tục chọn đúng biến thể trong sản phẩm đó.
4. Không có. SKU thuộc Atlas, trong khi thương hiệu bắt buộc là Aster. Có thể đề nghị bỏ bộ lọc, nhưng không tự bỏ và nhận là đã thỏa truy vấn cũ.

</details>

### Bài 2. Phát hiện đặc tả khiến mua nhầm

Một nhóm viết yêu cầu: “Đổi tất cả đầu vào thành chữ thường, xóa dấu và ký tự đặc biệt. Tìm chuỗi ở tên, mã và mô tả. Sản phẩm có đủ các giá trị bộ lọc ở bất kỳ biến thể nào thì được trả. Nếu không có kết quả, tự bỏ bộ lọc thương hiệu và cỡ.”

Hãy chỉ ra ít nhất bốn lỗi, đưa ví dụ từ dữ liệu mẫu và thay bằng quy tắc có thể kiểm thử. Nêu cách xử lý riêng khi khách nhập SKU gần giống nhưng không tồn tại.

<details>
<summary>Đối chiếu bài 2</summary>

- Chuẩn hóa chung làm mất cấu trúc mã. Thay bằng chuẩn hóa theo loại trường; mẫu giữ gạch nối và số 0 trong SKU.
- Tìm thương hiệu qua mô tả dễ trả sai nhãn hàng. Thay bằng lọc ID thương hiệu/bí danh được duyệt.
- Ghép thuộc tính từ các biến thể trả sai trắng/L cho P101. Thay bằng điều kiện tồn tại một biến thể thỏa toàn bộ tổ hợp.
- Tự bỏ cỡ và thương hiệu thay đổi ý định mua. Thay bằng kết quả rỗng có các lựa chọn nới riêng để khách xác nhận.
- Đưa tất cả trường vào một phép khớp không phân biệt mã gốc/SKU và tên. Thay bằng nhãn loại khớp, giữ lựa chọn biến thể nếu mã đã xác định nó.
- Mã gần nhưng không tồn tại phải được báo không có khớp chính xác; nếu có gợi ý, tách danh sách, không tự đổi từ XL sang L.

Một tiêu chí kiểm thử tốt: cho P101 có trắng/M và đen/L nhưng không có trắng/L; khi chọn trắng/L thì không được trả P101, bất kể số từ khớp tên nhiều đến đâu.

</details>

### Bài 3. Dữ liệu tìm cũ và tiền của từng dòng

Tại thời điểm T0, A/B cùng thấy P101 đen/L còn một chiếc. A gửi yêu cầu đặt một P101 giá 300.000đ và một P103 giá 200.000đ, được chấp nhận giữ và thanh toán thành công. A đủ điều kiện ưu đãi giỏ từ 500.000đ giảm 100.000đ; ưu đãi phân bổ theo giá trị dòng, không có phí giao, thuế riêng hay ưu đãi khác. Sau đó B gửi yêu cầu đặt P101 theo kết quả tìm cũ; A đồng thời gửi lại yêu cầu đặt cũ do không thấy phản hồi. Sau giao hàng, A trả toàn bộ dòng P101; chính sách bảo lưu ưu đãi của P103, không có phí hoàn và chưa hoàn trước đó.

Hãy xác định: B có được chấp nhận chiếc cuối không; A gửi lại gây ra bao nhiêu giao dịch mới; thực trả của từng dòng và khoản hoàn P101 là bao nhiêu; giá hiện tại trên tìm kiếm có làm thay đổi khoản hoàn không. Viết hai tiêu chí nghiệm thu để phân biệt kết quả tìm với quyền giao dịch.

<details>
<summary>Đối chiếu bài 3</summary>

B không được chấp nhận một đơn vị P101 đen/L nữa vì chiếc duy nhất đã được giữ hợp lệ cho A. Trang tìm cũ phải dẫn đến thông báo kiểm tra mới, không thay cỡ hoặc màu. A gửi lại cùng mã yêu cầu và cùng nội dung nhận kết quả đã xử lý, không tạo thêm đơn, giữ tồn hay khoản thu.

Giảm giá phân bổ: P101 nhận 100.000 × 300.000 / 500.000 = 60.000đ; P103 nhận 40.000đ. Thực trả P101 240.000đ, P103 160.000đ; tổng 400.000đ. Hoàn toàn bộ dòng P101 theo chính sách đầu bài là 240.000đ. Không dùng giá tìm hiện tại hay khôi phục giá gốc 300.000đ để tính lại.

Tiêu chí thứ nhất: cho một đơn vị khả dụng và hai khách nhìn cùng kết quả, khi một yêu cầu đã được chấp nhận giữ, yêu cầu còn lại không được làm tổng giữ vượt một. Tiêu chí thứ hai: cho một yêu cầu đã có kết quả, khi gửi lại cùng mã/nội dung, trả cùng kết quả và không tăng số đơn, lượng giữ hoặc tiền thu. Có thể thêm tiêu chí thứ ba: sau đổi giá danh mục, khoản hoàn vẫn đối chiếu phân bổ lưu tại đơn được chấp nhận.

</details>

### Bài 4. Thiết kế tìm dung tích với mã và bộ lọc xung đột

Dữ liệu độc lập: sản phẩm N10 “Bình Aurora”, thương hiệu BR-AU, có ba SKU công bố trên cùng kênh: N10-BLK-750 (đen, 750 ml, 350.000đ, tồn 0); N10-BLK-1000 (đen, 1.000 ml, 400.000đ, tồn 2); N10-SLV-750 (bạc, 750 ml, 360.000đ, tồn 1). Không có sản phẩm/biến thể khác. Mọi biến thể có tồn dương đều đủ điều kiện bán. Chính sách: dung tích đổi về ml, biên “không quá” được lấy bằng; OR trong cùng nhóm màu, AND giữa các nhóm; đếm theo sản phẩm gốc; SKU chính xác không được bỏ bộ lọc khác. Không dùng ưu đãi để lọc giá.

Hãy lập bảng SKU khớp, số thẻ và nhãn tồn cho bốn truy vấn: (a) đen + không quá 0,75 l + chỉ còn hàng; (b) như a nhưng tắt chỉ còn hàng; (c) đen hoặc bạc + không quá 750 ml + chỉ còn hàng; (d) SKU N10-BLK-1000 + không quá 750 ml. Sau đó viết ba Given–When–Then kiểm biên 750 ml, chống ghép biến thể và không tự bỏ bộ lọc khi SKU xung đột. Nêu nội dung thẻ/giải thích rỗng tương ứng; không tạo mã mới hay gợi ý có sẵn hàng khác ngoài dữ kiện.

<details>
<summary>Đối chiếu bài 4</summary>

- **a:** Không SKU khớp, số thẻ bằng 0. 0,75 l = 750 ml; SKU đen/750 hết tồn, đen/1.000 vượt dung tích. Không lấy tồn của 1.000 ml để cho 750 ml qua bộ lọc.
- **b:** N10-BLK-750 khớp, một thẻ N10; nhãn hết hàng, giá 350.000đ, không trình bày như mua được ngay. Tắt lọc tồn không làm SKU tự có tồn.
- **c:** Chỉ N10-SLV-750 khớp, một thẻ N10; biến thể bạc/750, giá 360.000đ, còn một trong ảnh chụp. Hai màu là OR, nhưng dung tích và còn hàng vẫn cùng áp trên một SKU.
- **d:** Không SKU khớp, số thẻ bằng 0. SKU xác định biến thể 1.000 ml nhưng bộ lọc giới hạn 750 ml; cần giải thích các điều kiện không cùng thỏa, không bỏ bộ lọc hoặc đổi sang N10-BLK-750 âm thầm.
- **Ba tiêu chí mẫu:** (1) Cho N10-BLK-750 và tắt chỉ còn hàng, khi lọc không quá 0,75 l thì 750 ml được lấy vì bằng biên, vẫn có nhãn hết hàng. (2) Cho chỉ SKU 1.000 ml đen còn hàng trong nhóm đen, khi lọc đen/750 ml và chỉ còn hàng thì tập rỗng; không ghép dung tích của SKU hết tồn với tồn của SKU khác. (3) Cho mã N10-BLK-1000 và giới hạn 750 ml, khi tìm thì mã và bộ lọc giữ nguyên, tập chính rỗng; chỉ sau khách xác nhận thay giới hạn mới đánh giá truy vấn mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khớp tên không dấu không cho phép xóa gạch nối và số 0 của SKU?
2. Mã gốc và SKU khác nhau ở cam kết chọn biến thể như thế nào?
3. OR giữa hai màu có làm mất điều kiện AND với cỡ và tồn không? Vì sao?
4. Vì sao số thẻ kết quả, số biến thể và số chiếc còn hàng không thể dùng thay nhau?
5. Điều gì xảy ra nếu exact match được phép bỏ phạm vi công bố hoặc tự xóa bộ lọc thương hiệu?
6. Vì sao hai khách cùng thấy chiếc cuối không nhất thiết là lỗi tìm kiếm, nhưng hai quyền giữ cho chiếc đó lại là lỗi giao dịch?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Chuẩn hóa phụ thuộc loại trường.** Bỏ dấu ở tên hỗ trợ cách gõ; ký tự và số 0 của mã có thể thuộc định danh. Xóa chung gây va chạm hoặc trỏ nhầm hàng, nên phải có chính sách riêng và kiểm tra dạng mã tương đương.
2. **Mã gốc xác định sản phẩm; SKU xác định biến thể.** Tìm mã gốc còn có thể cần chọn màu/cỡ. Tìm SKU phải giữ lựa chọn đã khớp khi sang trang chi tiết/giỏ, nếu không kết quả đúng mã vẫn có thể dẫn tới mua sai.
3. **Không.** Chỉ hai lựa chọn trong cùng nhóm màu kết hợp OR; các nhóm cỡ, tồn và phạm vi vẫn AND. Một SKU thật phải thỏa toàn bộ tổ hợp; lấy màu và cỡ từ các SKU khác nhau không đủ.
4. **Chúng đo ba đối tượng khác nhau.** Một sản phẩm có nhiều SKU, mỗi SKU có số chiếc riêng. Nếu quy ước đếm theo sản phẩm, một thẻ có hai SKU khớp vẫn đếm một; không suy số lượng mua được từ số thẻ.
5. **Có thể lộ hàng và đổi ý định mua.** Biết mã không tạo quyền xem; SKU Atlas cũng không thỏa bộ lọc Aster. Phải giữ phạm vi và bộ lọc, trả rỗng/gợi ý thay đổi rõ ràng thay vì ghi nhận một kết quả sai nghĩa.
6. **Ảnh chụp có thể đúng khi cả hai đọc trước lúc giữ.** Kiểm tra giao dịch mới chịu trách nhiệm không vượt tồn. Sau khi một yêu cầu giữ hợp lệ thành công, yêu cầu thứ hai phải được đánh giá lại; trang tìm cũ không cấp thêm hàng hoặc quyền giữ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đường tìm có trường dữ liệu, cấp khớp và loại kết quả được định nghĩa riêng.
- [ ] Chuẩn hóa tên, mã và số có đơn vị có ca kiểm thử riêng, giữ số 0/gạch nối đúng chính sách mã.
- [ ] Mã gốc, exact SKU và gợi ý tiền tố/khớp gần không bị gắn chung nhãn khớp chính xác.
- [ ] Thương hiệu được xác định bằng ID/bí danh quản lý; mô tả nhắc nhãn khác không vượt bộ lọc.
- [ ] Tổ hợp thuộc tính, giá và tồn cùng thỏa trên ít nhất một biến thể thật trước khi gom thẻ.
- [ ] Quy tắc AND/OR và cách xử lý điều kiện xung đột hiển thị đúng trên truy vấn đã áp dụng.
- [ ] Kết quả, gợi ý và số đếm đều loại hàng không công bố; không tiết lộ P106 qua kênh phụ.
- [ ] Giá, nhãn tồn, ảnh và lựa chọn mở chi tiết bám tập biến thể khớp, không lấy từ SKU khác.
- [ ] Kết quả rỗng giữ điều kiện; gợi ý nới được tách riêng và chỉ áp sau khách xác nhận.
- [ ] Kiểm thử chiếc cuối và gửi lại chứng minh không tạo thêm quyền giữ, đơn hoặc khoản thu.
- [ ] Phép tính giỏ và hoàn một phần đối chiếu phân bổ lịch sử; giá tìm hiện tại không sửa khoản hoàn.
- [ ] Bộ kiểm thử bao gồm bằng biên dung tích, hết tồn, SKU không tồn tại và SKU xung đột bộ lọc.

## Kết luận

Tìm theo tên giúp khách diễn đạt nhu cầu; tìm theo mã xác định đối tượng; thương hiệu và thuộc tính giới hạn tập hàng đúng ý định. Bốn đường này phải kết hợp mà không mất ràng buộc. Một kết quả chỉ đáng tin khi có biến thể thật thỏa tổ hợp, đúng phạm vi công bố và có cách giải thích khớp rõ ràng. Khi khách tiếp tục mua, giỏ và đơn phải kiểm tra lại tồn, giá và quyền ưu đãi; khi hoàn tiền, dùng dữ liệu từng dòng đã được chấp nhận thay vì ảnh chụp tìm kiếm hiện tại.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khái niệm và hành vi nền tảng thực tế. Quy tắc mẫu về chuẩn hóa, AND/OR, mã gốc và thương hiệu trong bài là chính sách của cửa hàng giả định, không phải lời khẳng định mọi nền tảng đều áp dụng y hệt.

1. [Shopify Help Center — Search behavior in your online store](https://help.shopify.com/en/manual/online-store/storefront-search/search-behavior): Tra cứu phạm vi tìm, tìm SKU/mã vạch và hành vi kết quả để đặt câu hỏi nghiệp vụ khi cấu hình tìm kiếm.
2. [Shopify Help Center — Predictive search](https://help.shopify.com/en/manual/online-store/storefront-search/predictive-search): Đối chiếu gợi ý khi gõ và xử lý mã; phân biệt bề mặt gợi ý với tập kết quả tìm đầy đủ.
3. [Shopify Help Center — Adding filters with Shopify Search & Discovery](https://help.shopify.com/en/manual/online-store/storefront-search/search-and-discovery-filters): Tra cứu nhóm bộ lọc, dữ liệu lọc và giá trị không có kết quả để xây dựng tiêu chí kiểm thử phù hợp nền tảng.
4. [Shopify Help Center — Managing searchability](https://help.shopify.com/en/manual/online-store/storefront-search/managing-searchability): Đối chiếu công bố và khả năng xuất hiện trong tìm kiếm; dùng để rà phạm vi trên danh sách, gợi ý và các điểm hiển thị khác.
