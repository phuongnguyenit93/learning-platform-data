# Đánh giá Data Vault và các mô hình tích hợp lịch sử khác

Một tổ chức có thể nhận dữ liệu khách hàng, đơn hàng và vận chuyển từ nhiều hệ thống, mỗi hệ thống có cách định danh và lịch thay đổi riêng. Nền tảng phải vừa giữ được thông tin đã nhận, vừa tích hợp theo ý nghĩa nghiệp vụ và tạo những sản phẩm dễ sử dụng. Nếu chỉ xây báo cáo trực tiếp từ từng nguồn, các quy tắc có thể bị lặp; nếu cố hợp nhất mọi thứ quá sớm, những khác biệt quan trọng có thể bị mất.

Data Vault là một cách tổ chức dữ liệu tích hợp lịch sử đáng xem xét trong bối cảnh đó. Nó cần được đánh giá cùng các phương án khác dựa trên nhu cầu định danh, thời gian, nguồn gốc, khả năng thay đổi và vận hành. Không có một mô hình duy nhất tự giải quyết mọi bài toán lịch sử hoặc thay thế mọi lớp phục vụ.

Trong chương kho dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Giải thích vai trò khái niệm của Hub, Link và Satellite.
- Phân biệt tích hợp bằng định danh với chọn nguồn có thẩm quyền và tính chỉ số.
- Hiểu thời gian nạp khác thời gian có hiệu lực nghiệp vụ.
- So sánh Data Vault với mô hình chuẩn hóa có lịch sử, mô hình chiều, Anchor Modeling và nhật ký sự kiện.
- Đánh giá chi phí phát triển, truy vấn, kiểm tra và tái xử lý.
- Lập một thử nghiệm kiến trúc có thể chứng minh bằng dữ liệu thực tế.

## 1. Tách bài toán tích hợp khỏi bài toán phục vụ

Có thể nhìn kiến trúc thành những trách nhiệm:

```mermaid
flowchart LR
    A[Nguồn và dữ liệu tiếp nhận] --> B[Lớp tích hợp lịch sử]
    B --> C[Quy tắc hợp nhất và diễn giải nghiệp vụ]
    C --> D[Mô hình phục vụ: fact, dimension, chỉ số]
    D --> E[SQL, BI, API và sản phẩm dữ liệu]
    F[Định danh, thời gian, lineage, quyền, chất lượng, DataOps] -.-> B
    F -.-> C
    F -.-> D
```

Lớp tích hợp lịch sử cần giữ đủ bằng chứng về đối tượng, quan hệ và bối cảnh đã nhận. Lớp diễn giải quyết định điều gì được dùng cho một mục đích. Lớp phục vụ tổ chức dữ liệu phù hợp truy vấn, quyền và độ mới của người sử dụng.

Những trách nhiệm này có thể được thực hiện trong một nền tảng kho dữ liệu hoặc lakehouse. Chúng không bắt buộc phải trở thành ba hệ thống vật lý. Tuy nhiên, cần rõ nơi lưu thông tin nguồn và nơi áp dụng một quy tắc có thể thay đổi.

Data Vault có thể tham gia cách tổ chức này; mô hình chiều cũng có thể được xây trực tiếp từ dữ liệu đã chuẩn hóa khi nhu cầu cùng khả năng vận hành cho phép. Cần so sánh các phương án trên cùng phạm vi cam kết.

## 2. Những thành phần cốt lõi của Data Vault

Ở mức khái niệm, Data Vault tách định danh nghiệp vụ, quan hệ và thuộc tính lịch sử thành những cấu trúc khác nhau. Cách phân chia Hub, Link và Satellite được trình bày trong tài liệu giới thiệu của [Data Vault Alliance](https://datavaultalliance.com/engineering/data-vault-2-0-an-introduction/).

| Cấu trúc | Vai trò khái niệm | Ví dụ |
| --- | --- | --- |
| Hub | Tập khóa nghiệp vụ của một khái niệm ở cùng grain và ý nghĩa | Khách, đơn hàng, sản phẩm |
| Link | Các quan hệ giữa những định danh theo grain đã xác định | Đơn liên quan khách nào |
| Satellite | Thuộc tính mô tả và thông tin lịch sử gắn với cấu trúc cha | Trạng thái đơn, nhóm khách theo nguồn |

Thông tin như thời điểm nạp và nguồn bản ghi giúp truy vết. Bảng không chỉ cần tên đúng mẫu; khóa, grain và ngữ nghĩa của từng cấu trúc phải đúng.

### 2.1. Hub không phải bảng khách hàng đầy đủ

Hub khách tập trung vào định danh nghiệp vụ. Tên, phân loại hoặc thuộc tính liên hệ thường nằm trong các Satellite phù hợp thiết kế.

Tách như vậy giúp thay đổi thuộc tính không phải thay toàn bộ cấu trúc định danh. Nhưng nếu định danh nghiệp vụ chưa được hiểu, một Hub vẫn có thể giữ những giá trị bị gộp hoặc tách sai.

### 2.2. Link không tự nói quan hệ đang còn hiệu lực

Một Link có thể cho biết quan hệ đã được ghi nhận. Muốn biết quan hệ có hiệu lực tại một mốc hay đã bị thay thế, cần dữ liệu và quy tắc trạng thái hoặc hiệu lực tương ứng.

Không nên thấy hai quan hệ trong lịch sử rồi mặc định chúng đều đang hoạt động. Grain quan hệ, dấu xóa, nguồn và thời gian phải được mô hình hóa rõ.

### 2.3. Satellite không chỉ là cột thuộc tính bị chia nhỏ

Cần xác định thuộc tính thuộc nguồn nào, thay đổi theo quy tắc nào, grain phiên bản và cách xử lý nhiều giá trị cùng hoạt động. Có thể tách thuộc tính theo nguồn, đặc điểm thay đổi hoặc phạm vi quản trị khi có lý do.

Tách mọi cột thành một Satellite riêng mà không có mục đích có thể tăng số đối tượng và công việc ghép lại. Gộp mọi thuộc tính từ mọi nguồn vào một Satellite duy nhất cũng có thể làm mờ nguồn gốc và quy tắc thay đổi.

## 3. Định danh là quyết định quan trọng nhất

Cùng chuỗi ID chưa chứng minh cùng thực thể; khác ID chưa chứng minh khác thực thể. Tích hợp phải dựa trên phạm vi định danh và ý nghĩa nghiệp vụ.

Một định danh thống nhất có thể xuất hiện ở nhiều hệ thống mà vẫn biểu thị cùng đối tượng. Trong trường hợp đó, tự thêm tên nguồn vào mọi khóa sẽ tách một đối tượng thành nhiều đối tượng không cần thiết. Ngược lại, các ID cục bộ trùng chuỗi cần phạm vi để tránh gộp sai. Sự tương thích về ý nghĩa và grain của business key là điểm nhấn của [tài liệu Data Vault Alliance về business key](https://datavaultalliance.com/engineering/source-system-datavault-and-business-keys/).

### 3.1. Hai tình huống khác nhau

| Tình huống | Cách xem xét |
| --- | --- |
| Mã thành viên doanh nghiệp M001 được các hệ thống sử dụng với cùng nghĩa | Có cơ sở dùng cùng định danh nghiệp vụ sau khi xác minh phạm vi |
| ID khách 1001 được mỗi ứng dụng cấp độc lập | Không được gộp chỉ vì chuỗi giống nhau; cần phạm vi hoặc ánh xạ |
| Hai ID khác nhau được xác nhận là cùng một người | Cần quy tắc ánh xạ hoặc hợp nhất có trách nhiệm và lịch sử phù hợp |
| Một mã từng được tái sử dụng cho đối tượng mới | Cần phân biệt vòng đời; mã đơn lẻ có thể không đủ |

Quyết định về khóa cần chủ sở hữu và bằng chứng. Một kỹ thuật băm không sửa được việc đã chọn sai định danh.

### 3.2. Hash key và hash diff

Một thiết kế có thể dùng hash key để tạo khóa kỹ thuật từ các thành phần định danh đã chuẩn hóa theo quy tắc. Hash diff có thể giúp phát hiện khác biệt ở một tập thuộc tính được chọn. Đây là hai mục đích khác nhau.

Cần xác định:

- Những thành phần nào được đưa vào?
- Chuỗi, số, thời gian và NULL được biểu diễn thế nào?
- Có giữ được số 0 đầu mã và phân biệt phạm vi không?
- Cách ghép có tránh mơ hồ giữa các thành phần không?
- Làm gì khi phát hiện va chạm hoặc thay đổi quy tắc chuẩn hóa?
- Có thể tạo lại khóa nhất quán trong các luồng và bộ máy không?

Không nên suy ra băm luôn bắt buộc cho mọi thiết kế hoặc tự bảo đảm duy nhất tuyệt đối. Khóa kỹ thuật là cơ chế triển khai; ngữ nghĩa business key cùng khả năng truy vết vẫn cần được giữ.

## 4. Phân biệt Raw Vault, Business Vault và lớp phục vụ

Những tên lớp có thể được tổ chức cụ thể theo phương pháp và hệ thống. Ở mức trách nhiệm, cần phân biệt:

| Trách nhiệm | Mục tiêu | Điều cần tránh |
| --- | --- | --- |
| Raw Vault | Tích hợp định danh, quan hệ và bối cảnh nguồn với khả năng truy vết lịch sử | Ghi đè bằng một lựa chọn nghiệp vụ mà không giữ bằng chứng nguồn |
| Business Vault | Bổ sung diễn giải, quy tắc và cấu trúc hỗ trợ sử dụng có quản lý | Để quy tắc nguồn có thẩm quyền hoặc phép suy diễn không được tài liệu hóa |
| Lớp phục vụ | Cung cấp fact, dimension, chỉ số hoặc giao diện phù hợp người dùng | Buộc mọi người hiểu và tự nối toàn bộ cấu trúc tích hợp |

Tài liệu chuyên môn phân biệt việc giữ bối cảnh nguồn với diễn giải nghiệp vụ ở các trách nhiệm Raw Vault, Business Vault và cung cấp thông tin. Xem [Data Vault Alliance về sản phẩm nguồn và tích hợp](https://datavaultalliance.com/news/source-aligned-data-products-what-are-we-actually-solving/).

Giữ bằng chứng không đồng nghĩa chấp nhận mọi payload hỏng như một bản ghi tích hợp hợp lệ. Vẫn cần xử lý cấu trúc, định danh, bảo mật và quy tắc kỹ thuật được xác định, đồng thời không làm mất khả năng giải thích phần bị loại hoặc biến đổi.

### 4.1. Tích hợp không tự là chọn bản ghi đúng nhất

Hai nguồn cùng nói về M001 nhưng khác nhóm khách có thể được giữ riêng theo nguồn. Muốn công bố một nhóm thống nhất, cần quy tắc: nguồn nào có thẩm quyền trong ngữ cảnh nào, thời điểm nào và khi xung đột thì xử lý ra sao.

Hợp nhất định danh và chọn một thuộc tính chủ là hai quyết định khác nhau. Không nên gọi dữ liệu “đã tích hợp” rồi để người dùng mặc định mọi mâu thuẫn đã được giải quyết.

## 5. Thời gian nạp khác thời gian hiệu lực

`load_dts` thường được dùng để ghi thời điểm nạp theo hợp đồng triển khai. Nó không tự là lúc trạng thái có hiệu lực trong nghiệp vụ.

Ví dụ giả định:

| Khách | Nhóm theo nguồn | Có hiệu lực từ | Nền tảng nạp lúc |
| --- | --- | --- | --- |
| M001 | BASIC | 01/01/2026 00:00 | 02/01/2026 09:00 |
| M001 | VIP | 01/03/2026 00:00 | 10/04/2026 09:00 |

Ngày 10/04, hệ thống mới nhận thông tin VIP có hiệu lực từ 01/03. Với câu hỏi “theo thông tin hiện biết, khách thuộc nhóm nào ngày 15/03?”, kết quả có thể là VIP. Với câu hỏi “hệ thống đã biết gì vào 01/04 về ngày 15/03?”, kết quả theo dữ liệu này là BASIC.

Chỉ giữ thời điểm nạp không tự đáp ứng mọi câu hỏi hiệu lực nghiệp vụ. Chỉ giữ hiệu lực đã sửa cũng không tự tái hiện điều hệ thống biết trước lần sửa.

### 5.1. Lịch sử quan hệ

Nếu đơn ban đầu được gắn với M001 rồi được xác nhận gắn với M002, giữ cả hai Link chỉ cho thấy hai quan hệ đã được quan sát. Muốn chọn quan hệ đúng tại mốc phải có thông tin về trạng thái, hiệu lực hoặc điều chỉnh theo nguồn.

Không nên áp dụng “Link mới nhất theo ngày nạp luôn là quan hệ đúng hôm nay” nếu nguồn có thay đổi đến muộn hoặc sửa ngược thời gian. Cần hợp đồng quan hệ cùng quy tắc thời gian phù hợp.

### 5.2. PIT và bridge không tự giải quyết ngữ nghĩa thời gian

Một cấu trúc point-in-time có thể hỗ trợ truy cập các phiên bản Satellite ở những mốc theo thiết kế; bridge có thể hỗ trợ những đường quan hệ thường dùng. Chúng là những cấu trúc hỗ trợ cần được quản lý và kiểm tra.

Việc tạo chúng không tự quyết định thời gian được hỏi là thời gian nạp hay hiệu lực nghiệp vụ. Cũng không tự cung cấp quy tắc phân bổ số liệu hoặc giải quyết định danh mâu thuẫn.

## 6. Ví dụ tích hợp đơn và khách

Tình huống sau là giả định học tập:

- Hệ thống bán hàng và vận chuyển dùng cùng mã đơn doanh nghiệp, đã xác minh cùng grain và ý nghĩa.
- Nguồn khách cung cấp mã thành viên M001 có nghĩa thống nhất trong phạm vi ví dụ.
- Nguồn bán hàng gắn đơn O1001 với M001.
- Bán hàng cung cấp trạng thái đơn; vận chuyển cung cấp những lần gửi theo định danh riêng.
- Nhóm cần giữ dữ kiện nguồn, xử lý cập nhật đến muộn và công bố bảng phân tích dễ sử dụng.

Một mô hình khái niệm có thể có:

```mermaid
flowchart TB
    HC[Hub Customer: member business key] --> LC[Link Order-Customer]
    HO[Hub Order: enterprise order key] --> LC
    HC --> SC[Satellite Customer: attributes and history]
    HO --> SO[Satellite Order: source state and history]
    HS[Hub Shipment: shipment business key] --> LS[Link Order-Shipment]
    HO --> LS
    HS --> SS[Satellite Shipment: descriptive history]
    LC --> EC[Relationship status or effectivity as required]
```

Sơ đồ minh họa vai trò và không phải một bộ quy định triển khai hoàn chỉnh. Cần xác định grain lô gửi, khóa và mối quan hệ thực tế. Nếu một nguồn chỉ có một sự kiện gửi không có định danh lô ổn định, thiết kế phải được đánh giá lại thay vì tự bịa mã.

### 6.1. Những gì được giữ lại

- Định danh đơn và khách đã được xác minh.
- Quan hệ đơn-khách theo dữ kiện có nguồn gốc.
- Thuộc tính và trạng thái được quan sát theo nguồn cùng lịch sử cần thiết.
- Quan hệ đơn-lô gửi và những mô tả liên quan.
- Thông tin để truy vết và xác định phiên bản dữ liệu đã dùng.

Một cột nguồn trên dòng Hub đầu tiên không tự là danh sách mọi hệ thống từng quan sát định danh đó. Nếu cần toàn bộ bằng chứng hiện diện theo nguồn, phải có cơ chế theo dõi tương ứng trong thiết kế.

### 6.2. Những gì vẫn phải quyết định

- Khi hai nguồn khác trạng thái, sản phẩm nào dùng nguồn nào?
- “Đã gửi” là gửi lần đầu hay đã gửi đủ đơn?
- Khi thay đổi đến muộn, kết quả đã công bố có được tính lại không?
- Báo cáo nhóm khách tại ngày mua hay nhóm hiện tại?
- Người dùng nào được xem thuộc tính chi tiết?
- Thời hạn lưu và khả năng tái xử lý được cam kết đến đâu?

Các quyết định này không biến mất khi dữ liệu đã ở Hub, Link và Satellite.

## 7. Ưu điểm tiềm năng và điều kiện đi kèm

| Lợi ích có thể có | Điều kiện cần để lợi ích xuất hiện |
| --- | --- |
| Tách định danh khỏi thuộc tính và quan hệ | Business key cùng grain phải được xác nhận |
| Giữ bối cảnh và lịch sử từ nhiều nguồn | Nạp đúng, metadata đủ và chính sách lưu phù hợp |
| Mở rộng khi thêm nguồn hoặc thuộc tính | Có quy tắc mô hình hóa, kiểm tra tương thích và trách nhiệm rõ |
| Chuẩn hóa các mẫu nạp | Có metadata, cơ chế sinh hoặc tái sử dụng được kiểm chứng |
| Xây nhiều sản phẩm từ lớp tích hợp | Có lớp diễn giải, hợp đồng và dữ liệu đủ cho nhu cầu |
| Truy vết sự khác biệt nguồn | Nguồn, phiên bản và thay đổi được bảo toàn đúng mức cần thiết |

Không nên mô tả những lợi ích này như kết quả tự động của tên mô hình. Thêm nguồn vẫn có thể cần phân tích ngữ nghĩa, thay đổi hợp đồng, ánh xạ định danh và điều chỉnh sản phẩm.

### 7.1. Chi phí và rủi ro

Số cấu trúc cùng các quan hệ có thể làm tăng công việc điều phối, quản lý metadata, kiểm tra và ghép dữ liệu. Tùy mô hình và nền tảng, truy vấn lịch sử có thể cần nhiều bước chọn phiên bản và nối.

Nhóm còn cần năng lực mô hình hóa, quy tắc nạp nhất quán, quan sát và lớp phục vụ. Công cụ sinh mã có thể giảm công việc lặp nhưng không quyết định thay nhóm về business key, hiệu lực hoặc nguồn có thẩm quyền.

Nếu mỗi bảng nguồn được chuyển máy móc thành một bộ Hub-Link-Satellite riêng mà không phân tích khái niệm, tổ chức có thể nhận một bản sao cấu trúc nguồn phức tạp hơn thay vì tích hợp nghiệp vụ hữu ích.

## 8. Phương án khác: mô hình chuẩn hóa có lịch sử

Một lớp tích hợp có thể dùng mô hình thực thể-quan hệ chuẩn hóa, cùng bảng lịch sử thuộc tính hoặc quan hệ. Ví dụ, thực thể khách, đơn và lô gửi có các phiên bản hiệu lực và metadata nguồn theo hợp đồng.

Ưu điểm tiềm năng là cách đọc gần với những khái niệm quan hệ quen thuộc và có thể gọn với phạm vi xác định. Nhưng vẫn cần thiết kế:

- Định danh xuyên nguồn.
- Lịch sử hiệu lực và ghi nhận nếu yêu cầu có hai cách nhìn.
- Quan hệ thay đổi và xóa.
- Nguồn gốc thuộc tính cùng quy tắc chọn nguồn.
- Khả năng mở rộng và chuyển đổi schema.

Chuẩn hóa không tự có nghĩa là đã giữ lịch sử. Nếu chỉ cập nhật ghi đè, mô hình vẫn mất thông tin quá khứ. Ngược lại, một mô hình chuẩn hóa có lịch sử được thiết kế tốt có thể đáp ứng yêu cầu mà không cần bổ sung toàn bộ cấu trúc Data Vault.

## 9. Phương án khác: mô hình chiều với lịch sử phù hợp

Mô hình fact-dimension tổ chức dữ liệu cho phân tích. Các chiều có phiên bản hiệu lực, fact có grain rõ và những chiều dùng chung có thể tạo khả năng tích hợp trong phạm vi được thiết kế.

Với ít nguồn, ngữ nghĩa tương đối ổn định và nhu cầu phân tích rõ, xây mô hình chiều từ lớp chuẩn hóa có thể giảm số bước phát triển. Cần đánh giá việc có giữ đủ thông tin để đổi quy tắc, thêm câu hỏi và sửa lịch sử không.

Những rủi ro cần xem gồm:

- Gộp dữ kiện nguồn quá sớm và mất khác biệt cần điều tra.
- Lặp logic tích hợp ở nhiều data mart.
- Làm thay đổi lịch sử khi chỉ nối thuộc tính hiện tại.
- Không giữ đủ mức chi tiết để tính lại chỉ số mới.
- Chọn một nguồn mà không giữ được lý do và nguồn gốc.

Mô hình chiều và Data Vault không bắt buộc loại trừ nhau. Một lớp tích hợp có thể cung cấp dữ liệu cho nhiều mô hình chiều. Điều cần chứng minh là lớp bổ sung tạo giá trị tương ứng với chi phí và công việc vận hành.

## 10. Anchor Modeling

Anchor Modeling tách định danh, thuộc tính, quan hệ và các tập giá trị theo những cấu trúc Anchor, Attribute, Tie và Knot. Thuộc tính hoặc quan hệ có thể được thiết kế để giữ thay đổi theo thời gian. Tài liệu gốc mô tả cách tổ chức này tại [Anchor Modeling Cheat Sheet](https://www.anchormodeling.com/wp-content/uploads/2010/08/AM_Cheat_Sheet.pdf).

Cách phân rã chi tiết đáng xem xét khi sự thay đổi của từng thuộc tính hoặc quan hệ là một phần quan trọng của bài toán. Cần đánh giá đồng thời khả năng tạo mô hình, quản lý nhiều cấu trúc, sinh giao diện đọc và thực thi truy vấn trên nền tảng cụ thể.

Không nên kết luận càng chuẩn hóa cao thì hiệu năng hoặc chi phí luôn tốt hơn. Những kết quả đó phụ thuộc tải, optimizer, cách tổ chức lưu trữ, giao diện và năng lực vận hành.

Nếu nhóm chưa có kinh nghiệm, một thử nghiệm cùng tập tình huống lịch sử thường có ích hơn việc chỉ so số bảng giữa hai sơ đồ.

## 11. Nhật ký sự kiện và các mô hình đọc dẫn xuất

Một hướng khác là giữ các sự kiện có định danh, thứ tự và hợp đồng, rồi dựng những mô hình đọc cho từng mục đích. Nó có thể hỗ trợ xem diễn tiến hoặc tái xử lý khi còn đủ lịch sử và quy tắc.

Cần phân biệt:

- Nhật ký sự kiện nghiệp vụ do ứng dụng thiết kế.
- CDC của cấu trúc nguồn.
- Log kỹ thuật của pipeline.

Chúng không tự thay thế nhau. Một log kỹ thuật nói tác vụ chạy thành công không phải lịch sử đầy đủ của đơn. CDC cũng không tự chứa ngữ nghĩa của mọi hành động nghiệp vụ.

Để dùng làm cơ sở tái tạo, cần trạng thái nền, phiên bản sự kiện, thông tin cần để giải mã và quy tắc xử lý được quản lý. Nếu sự kiện chỉ trỏ tới “dữ liệu hiện tại”, nội dung quá khứ có thể không còn để đọc lại.

Việc ứng dụng dùng event sourcing là một quyết định thiết kế rộng hơn cách kho dữ liệu lưu bản sao sự kiện. Không cần thay toàn bộ ứng dụng sang một cách tổ chức mới chỉ để bắt đầu giữ dữ liệu tích hợp lịch sử.

## 12. Hai chiều thời gian là yêu cầu có thể đi qua nhiều mô hình

Một tổ chức có thể cần cả thời gian hiệu lực và thời gian biết thông tin. Nhu cầu này không chỉ thuộc về một nhãn mô hình.

Ví dụ, các phương án chuẩn hóa có lịch sử, Data Vault hoặc lớp mô hình dẫn xuất đều phải giải thích cách trả lời hai mốc nếu hợp đồng yêu cầu. Không nên đánh dấu “có lịch sử” rồi coi như đã đáp ứng khả năng tái hiện mọi lần công bố.

Để xem đúng số đã công bố trước đây, còn có thể cần phiên bản logic, mốc đầu vào, dữ liệu tham chiếu và cấu hình tương ứng. Giữ nhiều phiên bản dữ liệu không tự giữ đủ những thành phần đó.

Tương tự, tính năng phiên bản bảng ở kho dữ liệu hoặc lakehouse là một cơ chế lưu trữ và phục hồi theo cửa sổ được hỗ trợ. Nó không tự là mô hình hiệu lực nghiệp vụ dài hạn.

## 13. Ma trận đánh giá phương án

| Tiêu chí | Câu hỏi cần đặt cho mọi phương án |
| --- | --- |
| Định danh | Có giữ và tích hợp đúng business key cùng phạm vi không? |
| Thay đổi nguồn | Thêm nguồn hoặc thuộc tính ảnh hưởng những cấu trúc và sản phẩm nào? |
| Lịch sử | Hỗ trợ hiệu lực, ghi nhận, quan hệ và điều chỉnh đến mức nào? |
| Nguồn gốc | Có giải thích được dữ kiện và quy tắc đã tạo đầu ra không? |
| Truy vấn | Người dùng có giao diện phù hợp, đúng grain và đủ hiệu năng không? |
| Chất lượng | Có phát hiện khóa sai, mâu thuẫn, phiên bản lặp và khoảng hiệu lực lỗi không? |
| Tái xử lý | Còn đủ dữ liệu, logic, tham chiếu và công suất không? |
| Quản trị | Có chủ sở hữu, quyền và chính sách vòng đời phù hợp không? |
| Vận hành | Nhóm có thể triển khai, quan sát, sửa và phục hồi không? |
| Chi phí | Có tính cả tích hợp, lưu giữ, mô hình phục vụ và hỗ trợ không? |

Không so một phương án chỉ có bảng báo cáo với một phương án đã gồm nguồn gốc, lịch sử hai chiều và tái xử lý rồi kết luận phương án thứ hai đắt không cần thiết. Phải xác định trước những khả năng nào thật sự nằm trong yêu cầu.

### 13.1. Những dấu hiệu khiến Data Vault đáng thử nghiệm

- Có nhiều nguồn cùng các khái niệm cần tích hợp lâu dài.
- Cần giữ bối cảnh nguồn và giải thích sự khác biệt qua thời gian.
- Nhiều sản phẩm dự kiến dùng chung lớp tích hợp.
- Những thay đổi nguồn làm công việc tích hợp lặp lại đáng kể.
- Có khả năng đầu tư vào định danh, metadata, mẫu nạp và năng lực vận hành.

### 13.2. Những dấu hiệu nên cân nhắc phương án gọn hơn

- Phạm vi nguồn và nhu cầu còn nhỏ, tương đối ổn định.
- Yêu cầu lịch sử được đáp ứng rõ bằng mô hình hiện có.
- Lợi ích của lớp tích hợp bổ sung chưa được chứng minh.
- Nguồn lực hạn chế trong khi sản phẩm cần sớm có giá trị sử dụng.

Đây là những câu hỏi định hướng, không phải điều kiện chọn tự động. Một nguồn duy nhất vẫn có thể có nhu cầu lịch sử phức tạp; nhiều nguồn cũng chưa chắc cần cùng một phương pháp cho mọi miền.

## 14. Thiết kế thử nghiệm kiến trúc

Nên chọn phạm vi nhỏ nhưng chứa những trường hợp khó đại diện:

1. Hai nguồn cùng một business key đã xác minh.
2. Hai ID cục bộ trùng chuỗi nhưng khác thực thể.
3. Một thuộc tính khác nhau giữa các nguồn.
4. Một thay đổi có hiệu lực quá khứ nhưng được nhận muộn.
5. Một quan hệ được sửa hoặc kết thúc.
6. Cùng bản ghi được gửi lại hoặc tải lại.
7. Một truy vấn hiện hành, một truy vấn theo hiệu lực và một truy vấn theo điều đã biết.
8. Một mô hình phục vụ với grain, chỉ số và quyền rõ ràng.

Cần định nghĩa trước kết quả mong đợi. Sau đó đánh giá trên toàn đường đi, không chỉ thời gian nạp lớp tích hợp:

- Thời gian hiểu và mô hình hóa dữ liệu.
- Số thao tác cần khi thêm thuộc tính hoặc nguồn.
- Khả năng giải thích từng kết quả.
- Độ phức tạp kiểm tra và xử lý lỗi.
- Hiệu năng và tài nguyên của sản phẩm phục vụ.
- Khả năng chạy lại không tạo sai lệch.
- Công việc metadata, quyền và hỗ trợ.

Không nên lấy số bảng thấp hơn làm bằng chứng duy nhất về tốt hơn, hoặc lấy tốc độ sinh nhiều bảng làm bằng chứng đã tích hợp đúng.

## 15. Triển khai bằng dbt, Spark và thực hành DataOps

Có thể dùng dbt để tổ chức các mô hình SQL, phụ thuộc, kiểm tra và tài liệu trong môi trường được hỗ trợ. Có thể dùng Spark để biến đổi khối lượng lớn hoặc xây những đầu ra phù hợp tải. Các công cụ không tự chọn business key, nguồn có thẩm quyền hoặc thời gian cần dùng.

Những yêu cầu cần được hiện thực hóa gồm:

- Metadata cấu trúc cùng grain của Hub, Link, Satellite hoặc mô hình được chọn.
- Quy tắc chuẩn hóa và tạo khóa nhất quán giữa các luồng.
- Nhận biết lần gửi lại, mâu thuẫn và những thay đổi hợp lệ.
- Cơ chế ghi, tiến độ và khôi phục phù hợp.
- Kiểm tra lịch sử, quan hệ và nguồn gốc.
- Phiên bản quy tắc diễn giải cùng lớp phục vụ.
- Lineage và thông tin lần công bố đủ cho nhu cầu truy vết.

Một mẫu nạp sinh tự động vẫn phải được kiểm tra với dữ liệu đến muộn, nhiều thay đổi trong cùng thời điểm nạp và lỗi giữa chừng. Khóa phiên bản chỉ dựa vào timestamp độ chính xác thấp có thể không phân biệt được nhiều thay đổi hợp lệ; thiết kế phải có grain và định danh đủ dùng.

Với DataOps, thay đổi mô hình cần đi cùng kiểm tra, kế hoạch chuyển đổi, quan sát và tái xử lý các đầu ra bị ảnh hưởng. Cơ chế triển khai mã không tự sửa dữ liệu lịch sử đã được tính theo quy tắc cũ.

## 16. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Data Vault tự tạo dữ liệu chủ đúng nhất | Tích hợp định danh và chọn nguồn có thẩm quyền là những quyết định cần thiết kế |
| Mỗi bảng nguồn phải có một Hub | Hub dựa trên khái niệm, business key và grain được xác nhận |
| Luôn thêm tên nguồn vào khóa để an toàn | Có thể tách sai cùng một business key; cần xét ngữ nghĩa và phạm vi |
| Hash key giải quyết định danh mơ hồ | Nó chỉ biến đổi biểu diễn đầu vào đã chọn |
| Ngày nạp là ngày có hiệu lực | Đây là các trục thời gian khác nhau |
| Có Link nghĩa là quan hệ đang hoạt động | Cần trạng thái hoặc hiệu lực tương ứng |
| Có lịch sử nghĩa là tái hiện được mọi báo cáo cũ | Còn cần logic, mốc, tham chiếu và trạng thái công bố |
| Data Vault thay thế mọi fact-dimension | Có thể dùng lớp phục vụ riêng, kể cả mô hình chiều |
| Dùng lakehouse hoặc Spark là đã có Data Vault | Công nghệ lưu và tính toán không quyết định phương pháp mô hình hóa |
| Tự động sinh mô hình loại bỏ phân tích nghiệp vụ | Vẫn phải xác định định danh, thời gian, quan hệ và trách nhiệm |

## 17. Bài tập tự đánh giá

Một doanh nghiệp có ba hệ thống cùng chứa mã hợp đồng doanh nghiệp được xác nhận cùng ý nghĩa. Mỗi hệ thống cũng có một ID dòng nội bộ riêng. Hai nguồn cung cấp phân loại khách khác nhau. Nhóm cần báo cáo hiện hành, phân tích theo phân loại tại thời điểm giao dịch và giải thích báo cáo đã công bố trước khi có một sửa đổi đến muộn. Đội ngũ hiện có một kho dữ liệu và các mô hình SQL có kiểm tra, nhưng chưa có kinh nghiệm Data Vault.

Hãy thực hiện:

1. Phân biệt business key dùng chung với ID cục bộ trong tình huống.
2. Nêu điều cần làm rõ trước khi hợp nhất phân loại khách.
3. Đề xuất hai phương án tích hợp lịch sử có thể đánh giá trên cùng yêu cầu.
4. Xác định dữ liệu thời gian và phiên bản cần có.
5. Chọn một phạm vi thử nghiệm và những bằng chứng hoàn tất.
6. Giải thích vì sao chỉ cài thêm công cụ hoặc đổi tiền tố bảng chưa đáp ứng yêu cầu.

**Gợi ý tự đối chiếu:** mã hợp đồng có cơ sở làm định danh tích hợp sau khi xác minh phạm vi, trong khi ID dòng nội bộ cần ngữ nghĩa và phạm vi nguồn phù hợp. Phân loại khách cần chủ sở hữu, nguồn có thẩm quyền, thời gian hiệu lực và chính sách xung đột. Có thể so sánh một lớp chuẩn hóa có lịch sử với một thiết kế Data Vault cùng lớp diễn giải và phục vụ, hoặc phương án khác có đầy đủ cam kết tương đương. Cần phân biệt hiệu lực với thời gian ghi nhận và giữ đủ logic cùng phụ thuộc để giải thích lần công bố cũ. Thử nghiệm nên chứa sửa muộn, quan hệ, xung đột, gửi lại và truy vấn phục vụ; đo cả tính đúng, khả năng giải thích, vận hành và chi phí trong phạm vi. Tên bảng và công cụ không tự tạo định danh đúng hoặc lịch sử đáp ứng câu hỏi.
