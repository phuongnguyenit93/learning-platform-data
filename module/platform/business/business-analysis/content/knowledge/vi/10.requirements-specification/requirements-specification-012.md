# Xây dựng glossary và thống nhất thuật ngữ nghiệp vụ

Một từ quen thuộc có thể mang nhiều nghĩa trong cùng dự án. “Hoàn tiền” có thể là yêu cầu khách gửi, thao tác đang xử lý hoặc giao dịch đã thành công. “Hợp lệ” có thể chỉ nói về số tiền hoặc bao gồm cả chứng từ. Khi những khác biệt này bị che, yêu cầu vẫn có thể dễ đọc nhưng phát triển, kiểm thử và báo cáo lại dùng những cách hiểu khác nhau.

**Glossary, hay bảng thuật ngữ nghiệp vụ**, ghi các khái niệm, định nghĩa và phạm vi dùng chung. Trong module BUSINESS_ANALYSIS, nó hỗ trợ khảo sát, BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị. Mục tiêu là thống nhất nghĩa cần cho công việc, không phải tạo danh sách mọi từ xuất hiện trong tài liệu.

Sau bài học, bạn có thể:

- Chọn thuật ngữ cần làm rõ theo ảnh hưởng đến yêu cầu và quyết định.
- Viết định nghĩa có phạm vi, ví dụ và nguồn thay vì giải thích vòng tròn.
- Xử lý tên khác nhau cho cùng khái niệm và cùng tên cho nhiều khái niệm.
- Phân biệt glossary với từ điển dữ liệu, quy tắc và danh sách trạng thái.
- Xác nhận, áp dụng và duy trì thuật ngữ trong các sản phẩm BA.

## 1. Glossary giải quyết vấn đề gì?

Bảng thuật ngữ cần giúp người đọc xác định cùng một đối tượng hoặc ý nghĩa khi sử dụng yêu cầu. Nó có thể làm rõ:

- Đối tượng nghiệp vụ như phiếu, yêu cầu, giao dịch hoặc sự kiện.
- Vai trò như người đề nghị, người nhận xử lý và cấp duyệt.
- Điều kiện như số tiền hợp lệ hoặc đủ chứng từ.
- Trạng thái và sự kiện, khi chúng dễ bị dùng lẫn.
- Chỉ số và đơn vị đếm, với liên kết tới định nghĩa đo chi tiết.
- Các tên gọi cũ, từ viết tắt hoặc cách gọi khác cần nhận biết.

Ví dụ, ba người nói “có ba lần hoàn” có thể đang đếm ba lần nhận yêu cầu, hai ý định nghiệp vụ hoặc hai giao dịch thành công. Trước khi bàn cách sửa, phải biết mỗi người đang nói về khái niệm nào.

### Glossary không tự xác nhận quy tắc đúng

Một định nghĩa được viết rõ có thể vẫn chưa có nguồn hoặc thẩm quyền. Cần ghi trạng thái: đang đề xuất, đã được xác nhận cho phạm vi nào, còn mâu thuẫn hoặc đã thay thế. Đừng coi BA đã nhập một dòng là cả tổ chức đã chấp nhận nghĩa đó.

## 2. Phân biệt với các nguồn nội dung liên quan

| Nguồn | Trọng tâm | Ví dụ |
|---|---|---|
| Glossary | Khái niệm có nghĩa gì và dùng ở phạm vi nào? | “Cấp duyệt” là vai trò nghiệp vụ có thẩm quyền với nhóm phiếu theo quy tắc |
| Từ điển dữ liệu | Trường/dữ liệu được biểu diễn và quản lý ra sao? | amount_vnd, đơn vị đồng, kiểu biểu diễn, điều kiện thiếu và nguồn |
| Bộ quy tắc | Điều kiện nào dẫn đến kết quả hoặc ràng buộc nào? | Phiếu đủ điều kiện từ 20 triệu đồng thuộc giám đốc |
| Mô hình trạng thái | Đối tượng có thể ở đâu và chuyển theo sự kiện/điều kiện nào? | Từ trạng thái cần bổ sung sang trạng thái tiếp nhận lại theo hành vi được xác nhận |
| Đặc tả chỉ số | Tập đo, công thức, mốc thời gian và nguồn là gì? | Tỷ lệ sai cấp khi giao lần đầu tính trên phiếu đủ điều kiện đã giao |
| Mô hình dữ liệu | Những đối tượng liên hệ ra sao? | Một yêu cầu có nhiều lần nhận và liên hệ giao dịch hoàn |

Có thể lưu trong cùng một kho và liên kết. Không cần chép toàn bộ quy tắc hoặc công thức dài vào mỗi định nghĩa. Ngược lại, một glossary chỉ có liên kết mà không giải thích nghĩa cơ bản có thể vẫn khó dùng.

### Tên trường không tự là định nghĩa nghiệp vụ

Một cột `status = SUCCESS` cần biết thành công của việc nhận, việc xử lý hay giao dịch cuối. Một cột `approver` có thể chứa cấp dự kiến, người được giao hoặc người đã quyết định. Phải kiểm tra nguồn và ý nghĩa trước khi đặt tương đương với thuật ngữ nghiệp vụ.

## 3. Chọn thuật ngữ theo mức ảnh hưởng

Không cần bắt đầu bằng hàng trăm mục. Ưu tiên từ có một trong các dấu hiệu:

- Hai nhóm dùng khác nghĩa hoặc dùng nhiều tên cho cùng ý.
- Quy tắc, thẩm quyền hoặc kết quả thay đổi theo cách hiểu từ đó.
- Dùng làm đơn vị đếm hoặc nguồn công thức báo cáo.
- Xuất hiện ở giao tiếp giữa các hệ thống/đối tác.
- Tên chung như “xử lý”, “hợp lệ”, “hoàn tất”, “thành công” che nhiều bước.
- Có sự khác nhau giữa lời người dùng và tên kỹ thuật.
- Cần dùng lâu dài để vận hành, kiểm thử hoặc đối soát.

Nguồn thu thập có thể là phỏng vấn, quan sát, biểu mẫu, hướng dẫn, báo cáo, dữ liệu mẫu và các mô hình được cung cấp trong nhiệm vụ. Ghi người hoặc nguồn dùng cách gọi đó, cùng trường hợp giúp hiểu nghĩa.

Đừng giả định nghĩa trong từ điển phổ thông đủ cho phạm vi nghiệp vụ. Cũng không tự chọn một nghĩa “chuẩn ngành” khi các bên chưa thống nhất bối cảnh.

## 4. Cấu trúc một mục thuật ngữ dùng được

| Thuộc tính | Nội dung |
|---|---|
| Mã | Định danh ổn định để liên kết |
| Tên ưu tiên | Cách gọi được chọn cho phạm vi |
| Định nghĩa | Khái niệm và đặc điểm phân biệt cần thiết |
| Phạm vi/bối cảnh | Đơn vị, hệ thống, loại hồ sơ hoặc quy trình áp dụng |
| Tên khác/viết tắt | Cách gọi được nhận diện, ghi rõ nếu không nên dùng trong đặc tả mới |
| Ví dụ và trường hợp phân biệt | Tình huống cho thấy thuộc hoặc khác khái niệm |
| Quan hệ | Khái niệm liên quan, quy tắc, trường dữ liệu hoặc chỉ số |
| Nguồn và người xác nhận | Căn cứ, chủ nội dung và thẩm quyền phù hợp |
| Trạng thái/hiệu lực | Đề xuất, đã xác nhận trong phạm vi, còn mâu thuẫn hoặc đã thay thế |

Không phải mục nào cũng cần một đoạn dài. Có thể nhóm các thuộc tính chung ở cấp bảng hoặc phiên bản, miễn người đọc biết phần nào áp dụng cho thuật ngữ nào.

### Ví dụ một mục khái niệm

| Trường | Nội dung minh họa |
|---|---|
| Mã | TERM-APPROVAL-LEVEL |
| Tên ưu tiên | Cấp duyệt |
| Định nghĩa | Vai trò có thẩm quyền duyệt một phiếu đủ điều kiện theo quy tắc phân cấp được áp dụng |
| Phạm vi | Tình huống phiếu đề nghị chi của bài học |
| Ví dụ | Trưởng bộ phận hoặc giám đốc theo ngưỡng tiền và điều kiện tiên quyết |
| Phân biệt | Vai trò cấp duyệt khác người cụ thể đang giữ vai trò; chọn cấp chưa chứng minh đã giao hoặc đã duyệt |
| Liên hệ | Quy tắc phân cấp, người được giao và sự kiện giao |
| Trạng thái | Định nghĩa làm việc cho bài tập; cần xác nhận khi dùng trong tổ chức thật |

Định nghĩa này không tự quy định danh mục người giữ chức danh hoặc cơ chế ủy quyền. Phần đó cần nguồn và quy tắc riêng.

## 5. Viết định nghĩa rõ và không vòng tròn

### 5.1. Nêu loại khái niệm và đặc điểm phân biệt

“Yêu cầu hoàn là yêu cầu dùng để hoàn” lặp từ mà chưa phân biệt nó với lần gửi hay giao dịch. Có thể viết: “Yêu cầu hoàn là một ý định nghiệp vụ hoàn một khoản tiền của đơn hàng, được nhận diện theo khóa đã thống nhất trong phạm vi.” Sau đó liên kết khóa, số tiền, điều kiện và vòng đời ở nguồn chi tiết.

Không nhồi mọi trường, hành vi và ngoại lệ vào một định nghĩa. Mục tiêu là người đọc biết đang nói về gì; các quy tắc và yêu cầu dùng khái niệm đó có nơi riêng.

### 5.2. Giữ điều kiện quyết định nghĩa

Nếu định nghĩa “phiếu đủ điều kiện chọn cấp” gồm tiền hợp lệ và đủ chứng từ, không rút thành “phiếu hợp lệ” mà không nêu “hợp lệ” là gì. Tên ngắn hơn không đáng nếu nó tạo hiểu nhầm.

Với “đủ chứng từ”, cần nguồn danh mục và cách xác nhận. Khi nguồn chưa có, ghi rõ chưa thể quyết định nội dung chi tiết; không tự định nghĩa “có ít nhất một tệp” để hoàn thiện bảng.

### 5.3. Tránh dùng một từ chưa định nghĩa để giải thích từ khác

“Giao đúng là giao cho người phù hợp” vẫn chưa rõ nếu “phù hợp” chưa được xác định. Có thể liên kết cấp chuẩn, nguồn người giữ vai trò và điều kiện hiệu lực; phần chưa biết phải được giữ thành câu hỏi.

Tránh chuỗi định nghĩa vòng như “đã hoàn là hoàn tất” và “hoàn tất là đã hoàn”. Dùng sự kiện hoặc căn cứ xác nhận phù hợp với đối tượng.

### 5.4. Dùng ví dụ và phản ví dụ

Ví dụ cho thấy cách dùng, không thay định nghĩa tổng quát. Một yêu cầu được gửi lại vẫn có thể là cùng yêu cầu; hai yêu cầu độc lập cùng số tiền vẫn khác yêu cầu. Các phản ví dụ này ngăn việc dùng số tiền để nhận diện trùng.

Không dùng một kịch bản đơn lẻ làm định nghĩa cho mọi nghiệp vụ nếu phạm vi rộng hơn chưa được khảo sát.

## 6. Xử lý đồng nghĩa, đồng âm và khác bối cảnh

| Tình huống | Cách xử lý |
|---|---|
| Nhiều tên cho cùng khái niệm | Chọn tên ưu tiên, giữ tên khác để tìm kiếm và nhận biết; xác nhận thật sự cùng nghĩa |
| Cùng tên cho nhiều khái niệm | Tách tên hoặc thêm bối cảnh, ví dụ lần nhận yêu cầu, yêu cầu nghiệp vụ, giao dịch hoàn |
| Một thuật ngữ có nghĩa khác theo đơn vị | Ghi phạm vi, nguồn và quan hệ; không gộp nếu khác biệt có ý nghĩa |
| Tên kỹ thuật khác tên nghiệp vụ | Lập ánh xạ với định nghĩa, nguồn và giới hạn, không chỉ ghép theo chữ giống nhau |
| Từ viết tắt nhiều nghĩa | Viết đầy đủ và phạm vi; chỉ dùng viết tắt khi người đọc tìm được nghĩa |
| Tên cũ vẫn tồn tại trong báo cáo/hồ sơ | Ghi nhận để tra cứu, liên kết tên hiện hành và mốc áp dụng nếu được xác nhận |

Mục tiêu không phải luôn ép mọi nhóm dùng một từ. Đôi khi cần giữ hai khái niệm và ánh xạ rõ. Ví dụ, trạng thái kỹ thuật “đã nhận” và trạng thái nghiệp vụ “đã hoàn thành” không nên bị gộp thành “thành công”.

### Quy trình thống nhất khi có bất đồng

1. Ghi mỗi cách hiểu cùng vai trò, nguồn và trường hợp.
2. Kiểm tra các bên đang nói cùng đối tượng, trạng thái và thời điểm không.
3. Đưa ví dụ yêu cầu họ phân loại và giải thích căn cứ.
4. Xác định cần chọn tên chung hay giữ nghĩa theo phạm vi.
5. Nhờ vai trò có thẩm quyền xác nhận nội dung thuộc trách nhiệm của họ.
6. Cập nhật nguồn chung, ánh xạ và các sản phẩm chịu ảnh hưởng.

Không bỏ phiếu theo số người để quyết định nghĩa của một trạng thái giao dịch mà chưa kiểm tra nguồn. Không để bản định nghĩa mơ hồ chỉ để mọi người có thể hiểu theo ý riêng.

## 7. Thực hành A: thuật ngữ phiếu đề nghị chi

### Dữ kiện nghiệp vụ

Dùng quy tắc giả lập bắt buộc:

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** thuộc trưởng bộ phận.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Bài chưa có danh mục chứng từ, nguồn người giữ chức danh hoặc cơ chế gửi lại. Chúng là nội dung cần xác nhận khi ảnh hưởng chi tiết đặc tả.

### Đề bài

Các nhóm đang dùng:

| Ghi nhận | Cách hiểu đang có |
|---|---|
| A01 | Người nhập gọi “phiếu hợp lệ” khi tiền lớn hơn 0, kể cả có phần thập phân |
| A02 | Người tiếp nhận dùng “hợp lệ” cho tiền nguyên dương nhưng chưa chắc đủ hồ sơ |
| A03 | Nhóm giao việc dùng “hợp lệ” để nói phiếu đủ điều kiện chọn cấp |
| A04 | “Người duyệt” trên một bản nháp có lúc là tên vai trò, có lúc là người cụ thể |
| A05 | “Đã duyệt” bị dùng cho cả đã chọn cấp, đã giao và đã quyết định chấp thuận |
| A06 | “Chờ” có lúc từ nộp đến xong, có lúc từ giao đến bắt đầu |

Hãy thực hiện:

1. Đề xuất tên và định nghĩa để tách các khái niệm có ảnh hưởng.
2. Nêu nguồn/quy tắc và phần cần xác nhận cho từng nhóm thuật ngữ.
3. Kiểm tra nghĩa với ba ca: 20.000.000,5 đồng đủ chứng từ; 20.000.000 đồng đủ chứng từ; 25.000.000 đồng thiếu chứng từ.
4. Viết ánh xạ từ cách gọi cũ “hợp lệ” sang cách gọi rõ, không tự gộp mọi nguồn.
5. Nêu cách xử lý A05 nếu chưa có quy tắc chi tiết về quyết định chấp thuận/từ chối.

Dấu phẩy trong ca đầu là dấu thập phân.

### Tự đối chiếu A

Có thể dùng các mục:

| Tên ưu tiên | Định nghĩa làm việc | Giới hạn/câu hỏi |
|---|---|---|
| Số tiền hợp lệ | Giá trị tính bằng đồng, là số nguyên lớn hơn 0 | Định dạng truyền/nhập cần đặc tả theo giao tiếp |
| Đủ chứng từ | Kết quả đánh giá hồ sơ đáp ứng danh mục và điều kiện áp dụng được xác nhận | Danh mục, người kiểm tra và cách kết luận chưa được cho |
| Phiếu đủ điều kiện chọn cấp | Phiếu có số tiền hợp lệ và đủ chứng từ sau các bước kiểm tra theo thứ tự | Khác việc đã giao hoặc đã được quyết định duyệt |
| Cấp duyệt | Vai trò có thẩm quyền theo quy tắc phân cấp | Khác cá nhân đảm nhiệm vai trò |
| Người được giao | Cá nhân nhận một lượt công việc theo nguồn vai trò và quy tắc được xác nhận | Nguồn, hiệu lực và trường hợp không xác định được cần làm rõ |
| Sự kiện giao | Dấu mốc công việc được giao theo định nghĩa được xác nhận | Cần ý nghĩa và nguồn, không chỉ dựa vào ô tên |
| Quyết định duyệt | Kết quả quyết định của vai trò có thẩm quyền trong bước duyệt | Bài chưa cung cấp vòng đời và lựa chọn chi tiết |

Không dùng A01 làm định nghĩa chuẩn: số có phần thập phân không hợp lệ. A02 có thể ánh xạ sang “số tiền hợp lệ” nếu đúng phạm vi; A03 sang “phiếu đủ điều kiện chọn cấp”. Với nguồn cũ chỉ ghi “hợp lệ” mà không rõ nghĩa, giữ câu hỏi, không tự chuyển toàn bộ.

Ca 20.000.000,5 không có số tiền hợp lệ nên chưa chuyển duyệt. Ca 20.000.000 đủ chứng từ đủ điều kiện chọn cấp giám đốc. Ca 25.000.000 thiếu chứng từ được trả lại trước chọn cấp, dù số tiền hợp lệ.

A05 phải tách các sự kiện và trạng thái có ý nghĩa khác nhau. Định nghĩa bước quyết định duyệt cần được xác nhận nếu đi vào phạm vi; chưa được phép tự gọi chọn/giao cấp là đã chấp thuận.

### Định nghĩa phép đo liên quan A06

Trong bài, dùng:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Nếu mẫu số bằng 0, báo chưa có dữ liệu để tính. Một phiếu tính một lần cho chỉ số giao đầu tiên; giao lại/bản ghi trùng không tạo phiếu mới.

Thời gian từ nộp đến hoàn tất là đại lượng khác, cần tên và định nghĩa riêng. Glossary có thể mô tả nghĩa ngắn và liên kết thẻ chỉ số gồm công thức, tập đo, nguồn, mốc chốt và dữ liệu thiếu. Không tự đặt mức mục tiêu trong định nghĩa.

## 8. Thực hành B: “một lần hoàn” là gì?

### Đề bài

Đây là tình huống độc lập với A:

- Đơn hàng `O900` trị giá **900.000 đồng**.
- Hai yêu cầu hoàn là `R01` với **300.000 đồng**, `R02` với **200.000 đồng**.
- **Yêu cầu thứ hai R02 được gửi trùng** một lần với cùng định danh/nội dung.
- Cặp `(order_id, request_id)` nhận diện yêu cầu nghiệp vụ trong bài.

Nhật ký có ba dòng nhận: R01, R02, R02 gửi lại. Sổ đã đối soát tại T0 xác nhận F01 cho R01, 300.000 đồng thành công; F02 cho R02, 200.000 đồng thành công. Mỗi mã giao dịch có một dòng; không có giao dịch, khoản đang chờ hoặc điều chỉnh khác tại T0.

Phần giá trị đơn chưa hoàn được định nghĩa bằng giá trị đơn trừ tổng hoàn thành công; không tự xác định quyền được hoàn thêm theo chính sách thực tế.

Một nhóm ghi “ba lần hoàn”, nhóm khác ghi “hai lần hoàn”, nhưng chưa nêu đơn vị. Hãy:

1. Viết các mục glossary phân biệt lần nhận, yêu cầu hoàn và giao dịch hoàn.
2. Xác định số lượng và số tiền theo đúng đơn vị.
3. Nêu vì sao số tiền không phải khóa nhận diện yêu cầu gửi trùng.
4. Viết hai câu hỏi xác nhận trạng thái “thành công” trước khi dùng nguồn thực tế.
5. Đề xuất cách đặt tên một báo cáo để người đọc hiểu đang đếm gì.

### Tự đối chiếu B

| Khái niệm | Nghĩa trong phạm vi bài | Kết quả mẫu |
|---|---|---:|
| Lần nhận yêu cầu | Một lần nguồn tiếp nhận ghi nhận bản tin/yêu cầu đến | 3 |
| Yêu cầu hoàn | Một ý định nghiệp vụ hoàn tiền của đơn, nhận diện theo cặp mã đã cho | 2 |
| Giao dịch hoàn | Một thao tác tài chính được nguồn giao dịch nhận diện và có trạng thái kết quả | 2 giao dịch thành công |
| Tiền hoàn thành công | Tổng tiền giao dịch đã được nguồn phù hợp xác nhận thành công trong phạm vi | 500.000 đồng |
| Phần giá trị đơn chưa hoàn | Giá trị đơn trừ tiền hoàn thành công theo định nghĩa bài | 400.000 đồng |

Ba lần nhận không có nghĩa ba giao dịch. Cộng 300.000 + 200.000 + 200.000 là tổng giá trị ghi trên các lần nhận, không phải tiền đã hoàn. Nếu chỉ có nhật ký mà thiếu sổ giao dịch, chưa đủ căn cứ xác nhận tiền thực chuyển.

Hai yêu cầu độc lập có thể cùng số tiền; cùng một yêu cầu gửi lại có định danh ổn định theo quy tắc bài. Vì vậy không dùng riêng số tiền hoặc `SUM(DISTINCT amount)` để loại trùng.

Cần hỏi trạng thái thành công xác nhận bước tiếp nhận hay giao dịch nghiệp vụ cuối, và nguồn có lưu nhiều phiên bản/đã đủ giao dịch ở mốc chốt không. Trong bài, các điều kiện của sổ đã được cho; trong nguồn thật phải kiểm tra trước khi tổng hợp.

Tên như “số lần nhận yêu cầu”, “số yêu cầu hoàn khác nhau” và “tiền hoàn thành công” rõ hơn một cột “số lần hoàn” dùng lẫn. Glossary liên kết tới đơn vị, khóa và thẻ chỉ số tương ứng.

## 9. Áp dụng và duy trì thuật ngữ

### 9.1. Đưa nguồn chung vào công việc

Dùng tên ưu tiên trong yêu cầu, BPMN, bảng quyết định, tiêu chí nghiệm thu và báo cáo. Ở nơi cần tên kỹ thuật, giữ ánh xạ rõ sang khái niệm nghiệp vụ. Người đọc phải tìm được định nghĩa hiện hành từ ngữ cảnh sử dụng.

Không cần thay ngay mọi tên trường hoặc dữ liệu cũ chỉ để khớp tên ưu tiên. Việc đổi giao tiếp hoặc dữ liệu là thay đổi có tác động cần đánh giá riêng. Có thể dùng ánh xạ và ghi phạm vi trong khi giữ giao tiếp đã được xác nhận.

### 9.2. Kiểm tra bằng tình huống

Đưa trường hợp cụ thể cho các vai trò xác định đối tượng, trạng thái và số đếm. Nếu khác, kiểm tra định nghĩa, điều kiện, nguồn hoặc phạm vi. “Mọi người đã đọc glossary” chưa chứng minh đang dùng cùng nghĩa.

Khi làm việc với đối tác, xác nhận cả định danh và ý nghĩa trạng thái. Trong đối soát giao hàng, “sự kiện” cần nhận diện theo mã vận đơn và mã sự kiện của tình huống; “thời điểm nhận” khác “thời điểm nghiệp vụ”. Một tên chung chưa đủ để gộp các sự kiện cùng mã ở các vận đơn khác nhau.

### 9.3. Quản lý khi nghĩa thay đổi

Với thay đổi ảnh hưởng kết quả, ghi lý do, người xác nhận, phạm vi/hiệu lực và mục được thay thế. Kiểm tra yêu cầu, mô hình, dữ liệu, phép đo và ca nghiệm thu liên quan.

Đổi tên nhưng giữ nghĩa khác với đổi nghĩa. Nếu một chỉ số thay đổi tập đo, không coi đó là chỉnh câu chữ; cần xem khả năng so sánh dữ liệu trước–sau.

## 10. Tự kiểm tra trước khi gọi thuật ngữ đã thống nhất

- Tên có chỉ một khái niệm trong phạm vi, hay đang gộp nhiều đơn vị/trạng thái?
- Định nghĩa có giải thích được mà không vòng tròn không?
- Điều kiện và phạm vi cần thiết đã được giữ chưa?
- Tên khác, tên cũ và tên kỹ thuật có ánh xạ rõ không?
- Ví dụ/phản ví dụ có phát hiện cách hiểu khác nhau không?
- Nguồn, người có quyền xác nhận và trạng thái có được ghi rõ không?
- Phần chưa có căn cứ có còn được đánh dấu, tránh tự điền nghĩa không?
- Các sản phẩm BA có cùng nguồn và có cách duy trì khi đổi không?

Glossary dùng được giúp người đọc phân biệt đúng đối tượng, sự kiện và kết quả trước khi áp quy tắc hoặc tính số liệu. Giá trị thể hiện ở yêu cầu ít phải đoán hơn, báo cáo dùng đúng đơn vị và các bên có thể kiểm tra cùng một nghĩa qua tình huống cụ thể.