# Phân tích quy tắc chất lượng, mã tham chiếu và dữ liệu chủ

Một quy tắc đúng vẫn có thể tạo kết quả sai nếu dữ liệu dùng để áp dụng không đáng tin. Phiếu thuộc đúng cấp trưởng bộ phận nhưng nguồn vai trò trả về hai người; cùng mã bộ phận lại được các hệ thống hiểu khác; hai nhân viên trùng tên bị gộp thành một. BA cần làm rõ **nghĩa dữ liệu, mã dùng chung, đối tượng chủ và quy tắc kiểm tra theo bối cảnh**.

Trong module BUSINESS_ANALYSIS, công việc này nối mô hình thông tin với BPMN, DMN, đặc tả, nghiệm thu và đối soát SQL. Nó cũng hỗ trợ phân định trách nhiệm giữa hệ thống: nguồn nào sở hữu định nghĩa, nguồn nào tạo/cập nhật dữ kiện, ai xử lý sai lệch và bên dùng được phép kết luận gì khi dữ liệu chưa đủ.

Sau bài học, bạn có thể:

- Phân biệt dữ liệu chủ, dữ liệu tham chiếu, dữ liệu giao dịch và siêu dữ liệu.
- Xác định mã, phạm vi duy nhất, quan hệ ánh xạ và thời gian hiệu lực.
- Viết quy tắc chất lượng có đối tượng, điều kiện, phép kiểm tra và trách nhiệm.
- Phân biệt dữ liệu hợp lệ về cấu trúc với dữ liệu đúng nghĩa và đủ cho quyết định.
- Kiểm tra nguồn vai trò và sự kiện gửi trùng mà không tự gộp hoặc sửa dữ liệu thiếu căn cứ.

## 1. Bốn nhóm dữ liệu có vai trò khác nhau

| Nhóm | Cách hiểu trong bài | Ví dụ |
|---|---|---|
| **Dữ liệu chủ — Master data** | Thông tin về các đối tượng cốt lõi được dùng trong nhiều hoạt động | Nhân viên, khách hàng, sản phẩm, bộ phận |
| **Dữ liệu tham chiếu — Reference data** | Tập mã và ý nghĩa dùng để phân loại, diễn giải hoặc kiểm tra dữ liệu | Mã vai trò, loại chứng từ, trạng thái nghiệp vụ |
| **Dữ liệu giao dịch/sự kiện** | Thông tin về việc đã phát sinh hoặc đang được xử lý | Phiếu chi, lượt giao, yêu cầu hoàn, giao dịch hoàn, sự kiện giao hàng |
| **Siêu dữ liệu — Metadata** | Thông tin mô tả dữ liệu và cách quản lý | Định nghĩa trường, đơn vị, nguồn, phiên bản, công thức và thời hạn áp dụng |

Ranh giới giữa dữ liệu chủ và tham chiếu có thể khác theo phạm vi tổ chức. Cần thống nhất trách nhiệm và ý nghĩa, không mất thời gian tranh luận nhãn nếu các câu hỏi quan trọng vẫn chưa rõ.

Dữ liệu chủ thường có giá trị dùng chung và vòng đời riêng, nhưng không có nghĩa ít thay đổi hoặc luôn đúng. Một bộ phận có thể đổi tên, một người đổi vai trò, một sản phẩm kết thúc bán. Dữ liệu tham chiếu cũng có thể thêm, ngừng hoặc thay nghĩa theo quyết định có hiệu lực.

### Danh mục vai trò có nhiều lớp

Mã `TBP` nghĩa là trưởng bộ phận là dữ liệu tham chiếu. Hồ sơ người U01 là dữ liệu chủ. Việc U01 giữ vai trò TBP của D01 trong một khoảng thời gian là quan hệ phân công có hiệu lực. Không gộp tất cả vào một trường “người duyệt” rồi mất nguồn và thời điểm.

Phân công có thể được quản lý trong cùng hệ thống dữ liệu chủ hoặc nguồn khác theo kiến trúc thực tế. BA cần xác định đối tượng, quan hệ và chủ nguồn, không tự quyết định một nền tảng quản lý phải chứa mọi thứ.

## 2. Chất lượng phải gắn với việc sử dụng

Một trường có thể đúng kiểu nhưng sai nghĩa. Một mã có trong danh mục chưa chắc còn hiệu lực. Một bản ghi hoàn toàn đầy đủ chưa chắc thuộc đúng khách hàng hoặc đúng thời điểm.

| Chiều chất lượng | Câu hỏi | Ví dụ phép kiểm tra |
|---|---|---|
| Đầy đủ | Có dữ liệu cần cho quyết định không? | Phiếu đủ điều kiện có mã bộ phận nếu nguồn người nhận cần mã đó |
| Hợp lệ | Giá trị theo đúng kiểu, miền và định dạng đã xác nhận không? | Số tiền là số nguyên dương; mã vai trò thuộc danh mục |
| Duy nhất | Có cùng một định danh hoặc quan hệ bị ghi nhiều lần trái quy tắc không? | Hai phân công cùng bộ phận/vai trò có hiệu lực chồng lấn khi chỉ được có một |
| Nhất quán | Các trường và nguồn có cùng nghĩa, quan hệ không mâu thuẫn không? | Mã người trong phân công tồn tại trong nguồn nhân viên |
| Chính xác | Dữ liệu phản ánh đúng thực tế được nguồn có thẩm quyền xác nhận không? | Người được ghi giữ vai trò đúng với quyết định phân công |
| Kịp thời | Dữ liệu có sẵn/cập nhật đủ đúng lúc cho tác vụ không? | Thay đổi người giữ vai trò đã được phản ánh trước lần giao liên quan |
| Toàn vẹn quan hệ | Tham chiếu và liên hệ có đúng đối tượng/phạm vi không? | Mã yêu cầu được nối với đúng mã đơn, không chỉ dựa vào phần mã trùng |

Các chiều có thể giao nhau. Một phát hiện nên nêu quy tắc cụ thể và tác động thay vì chỉ gắn nhãn “dữ liệu kém”.

### Không đánh đồng hợp lệ và chính xác

Mã nhân viên tồn tại trong danh mục chứng minh tham chiếu hợp lệ, chưa chứng minh người đó đúng vai trò của phiếu tại thời điểm giao. Muốn xác nhận chính xác cần nguồn phân công, hiệu lực và phạm vi.

Tương tự, có tệp chứng từ không tự là đủ hồ sơ. Cần danh mục và điều kiện được xác nhận. Từ điển phải phân biệt sự hiện diện kỹ thuật với kết quả đánh giá nghiệp vụ.

## 3. Phân tích mã tham chiếu

Với mỗi tập mã cần làm rõ:

| Thành phần | Câu hỏi |
|---|---|
| Mã và nhãn | Giá trị nào được lưu/trao đổi, nhãn nào hiển thị và có thể đổi? |
| Nghĩa | Mỗi mã nói về đối tượng, loại hoặc trạng thái gì? |
| Phạm vi | Mã duy nhất toàn tổ chức, trong một nguồn hay dưới đối tượng cha? |
| Quan hệ | Có phân cấp, nhóm hoặc ánh xạ sang hệ thống khác không? |
| Hiệu lực | Khi nào được dùng, khi nào ngừng và dữ liệu cũ được diễn giải ra sao? |
| Chủ sở hữu | Ai có quyền thêm, sửa nghĩa, ngừng hoặc xác nhận mã? |
| Ngoại lệ | Mã lạ, thiếu hoặc chưa đồng bộ được xử lý thế nào? |
| Phiên bản/giao tiếp | Bên nhận biết phiên bản và thay đổi bằng cách nào? |

### Mã khác nhãn

Hai nguồn có thể cùng dùng nhãn “Trưởng bộ phận” nhưng mã khác. Cùng một mã cũng có thể khác nghĩa nếu phạm vi không thống nhất. Cần ánh xạ có nguồn, không nối bằng nhãn vì nhìn giống nhau.

Tên bộ phận thay đổi chưa tự tạo bộ phận mới. Ngược lại, hai bộ phận có tên giống hoặc gần nhau chưa tự là một. Định danh, quan hệ và quyết định tổ chức là căn cứ, không chỉ chuỗi tên.

### Không tái sử dụng mã mà mất nghĩa lịch sử

Nếu một mã cũ được dùng lại cho đối tượng khác, dữ liệu lịch sử có thể bị nối sai. Cần xác định chính sách định danh và hiệu lực từ chủ nguồn. Bài không áp một quy tắc lưu vĩnh viễn hoặc cấm mọi tái sử dụng cho mọi hệ thống; cần phân tích tác động và cách giữ nghĩa theo phạm vi.

## 4. Phân tích dữ liệu chủ và nguồn có trách nhiệm

### 4.1. Mỗi thuộc tính có thể có nguồn khác nhau

Không chỉ ghi “hệ thống nhân sự là nguồn chuẩn” rồi coi mọi trường đều đủ và đúng. Cần biết nguồn tạo định danh, nguồn xác nhận tên, nguồn phân công vai trò và cách bên dùng cập nhật.

Một bảng trách nhiệm có thể gồm:

| Nội dung | Vai trò cần xác nhận |
|---|---|
| Định nghĩa và mã dùng chung | Chủ nghiệp vụ của khái niệm/danh mục |
| Tạo và sửa bản ghi | Người/nguồn được giao quyền cập nhật |
| Kiểm tra tham chiếu và chất lượng | Chủ dữ liệu phối hợp người hiểu nguồn và bên dùng |
| Phân công vai trò có hiệu lực | Người có thẩm quyền về phân công theo tổ chức |
| Đồng bộ sang nguồn khác | Chủ giao tiếp và bên vận hành liên quan |
| Xử lý dữ liệu xung đột | Vai trò có thể xác nhận thực tế và quyết định cách sửa |
| Chấp nhận dữ liệu cho tác vụ | Chủ quy trình/chủ chỉ số cùng bên dùng theo phạm vi |

Tên vai trò cụ thể phải được xác nhận. Một ma trận do BA soạn chưa tự giao trách nhiệm cho nhóm chưa tham gia.

### 4.2. Định danh và gộp bản ghi

Khi có nhiều nguồn, hỏi mã nào ổn định, phạm vi duy nhất, cách ánh xạ và căn cứ xác định cùng đối tượng. Hai người trùng tên hoặc liên hệ giống nhau có thể vẫn khác người; một người đổi tên không tự thành người mới.

Không tự gộp khách hàng/nhân viên chỉ bằng tên gần giống. Có thể ghi ứng viên trùng và bằng chứng cần kiểm tra; quyết định gộp, giữ riêng hoặc ánh xạ phải có quy tắc, nguồn và trách nhiệm. Cần biết những giao dịch/quyền nào bị ảnh hưởng khi thay liên hệ.

### 4.3. Nguồn được chọn chưa có nghĩa đã đạt chất lượng

Một quyết định dùng danh mục hiện có là ràng buộc lựa chọn trong phạm vi. Tính đầy đủ, hiệu lực hoặc khả năng đáp ứng của danh mục vẫn cần kiểm tra. Nếu phát hiện khoảng thiếu, trình tác động và hướng xử lý; không tự chọn người hoặc nguồn khác để né câu hỏi.

## 5. Viết quy tắc chất lượng có thể kiểm chứng

Cấu trúc gợi ý:

> Đối với **đối tượng và phạm vi**, khi **điều kiện áp dụng**, trường/quan hệ **phải đáp ứng phép kiểm tra**, theo **nguồn**, nếu không đạt thì **ghi nhận và xử lý theo trách nhiệm/hành vi được xác nhận**.

| Thuộc tính quy tắc | Nội dung |
|---|---|
| Mã và mục đích | Quy tắc bảo vệ quyết định hoặc kết quả nào? |
| Dữ liệu/phạm vi | Nguồn, đối tượng, kỳ và phiên bản nào? |
| Điều kiện | Khi nào kiểm tra, có nhóm không áp dụng không? |
| Phép kiểm tra | Kiểu, miền, tham chiếu, duy nhất, quan hệ thời gian hoặc đối chiếu |
| Kết quả | Đạt, không đạt hoặc chưa đủ dữ liệu để kết luận |
| Tác động | Lỗi làm sai hành vi, chỉ số hoặc bàn giao nào? |
| Trách nhiệm | Ai điều tra, sửa, xác nhận và thông báo? |
| Hành vi tiếp | Chặn, trả, chờ, đối soát hoặc lựa chọn đã được xác nhận; chưa biết phải ghi câu hỏi |
| Bằng chứng | Mã bản ghi, nguồn, thời điểm, quy tắc và phép tính tái lập |

Không đặt cùng một mức xử lý cho mọi lỗi. Thiếu nhãn hiển thị và thiếu người có thẩm quyền có thể ảnh hưởng khác nhau. Phải xác nhận mức quan trọng dựa trên tác vụ, không chỉ số dòng lỗi.

### Đạt phép kiểm tra không đủ chứng minh mọi mặt đúng

Một mã thuộc danh mục chỉ đạt kiểm tra miền; một quan hệ không chồng lấn chỉ đạt điều kiện số lượng đã nêu. Nó vẫn có thể chứa người không đúng thực tế. Báo rõ loại bằng chứng và giới hạn.

### Không sửa im lặng để dữ liệu vượt kiểm tra

Không làm tròn số tiền sai, gán giám đốc cho mã vai trò thiếu, chọn ngẫu nhiên một phân công chồng lấn hoặc coi chứng từ chưa biết là đủ. Những cách đó có thể làm bảng hết lỗi kỹ thuật nhưng đổi nghĩa nghiệp vụ.

Chuẩn hóa khoảng trắng hoặc định dạng cũng cần biết có làm đổi định danh hay nội dung không. Ghi quy tắc chuyển đổi và giữ khả năng truy lại theo nhu cầu, tránh mặc định mọi phép “làm sạch” đều vô hại.

## 6. Thời gian hiệu lực là một phần của quan hệ

Một người có thể giữ vai trò ở các khoảng khác nhau. Khi giao phiếu, cần biết dùng thời điểm nào và phân công nào có hiệu lực. Chỉ nhìn danh mục hiện tại chưa đủ giải thích một lượt giao trong quá khứ.

Trong thực hành, dùng khoảng **[từ, đến)**: bao gồm mốc từ, không bao gồm mốc đến. Ví dụ, phân công kết thúc 01/03 không còn hiệu lực đúng 01/03; một phân công khác bắt đầu 01/03 có thể tiếp nối mà không chồng lấn.

Đây là quy ước giả lập của bài; nguồn thật phải xác nhận múi giờ, mức chính xác và nghĩa mốc. Không tự dùng ngày cập nhật bản ghi thay ngày hiệu lực của phân công.

### Kiểm tra chồng lấn khác kiểm tra trùng toàn dòng

Hai phân công khác mã vẫn có thể cùng hiệu lực cho một bộ phận/vai trò. Nếu quy tắc chỉ cho một người nhận tại một thời điểm, đó là xung đột số lượng dù không có dòng nào giống hệt.

Ngược lại, nếu nghiệp vụ thật cho nhiều người hợp lệ, hai dòng không tự là lỗi. Phải có quy tắc số lượng và cách phân công công việc; đừng áp điều kiện duy nhất chỉ vì thuận tiện cho lập trình.

## 7. Thực hành A: danh mục và nguồn người giữ vai trò

### Quy tắc nghiệp vụ bắt buộc

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** thuộc trưởng bộ phận.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ chưa được chọn cấp. Bài chưa cung cấp danh mục chứng từ, ủy quyền hoặc hành vi khi nguồn người nhận xung đột.

### Dữ kiện bổ sung riêng cho bài

Các nguồn dưới đây **giả lập** để luyện chất lượng dữ liệu, không tự thêm thẩm quyền nghiệp vụ ngoài quy tắc đã cho:

- Danh mục bộ phận có D01 và D02.
- Danh mục vai trò có `TBP = Trưởng bộ phận`, `GD = Giám đốc`.
- Nguồn nhân viên có U01, U02, U03 và U04. U03 và U04 đều có nhãn tên “Trần Minh” nhưng được nguồn xác nhận là **hai người khác nhau**.
- Trong phạm vi bài, mỗi cặp bộ phận/vai trò phải xác định được đúng một người nhận có hiệu lực tại thời điểm giao. Đây là giả định quản lý phân công của bài, không phải quy tắc phổ quát cho mọi tổ chức.
- Khoảng hiệu lực theo [từ, đến), các ngày dùng cùng múi giờ. Thời điểm cần tra là **15/02/2026**.

Nguồn phân công:

| Mã phân công | Bộ phận | Vai trò | Người | Từ | Đến |
|---|---|---|---|---|---|
| A01 | D01 | TBP | U01 | 01/01/2026 | 01/01/2027 |
| A02 | D01 | GD | U02 | 01/01/2026 | 01/01/2027 |
| A03 | D02 | TBP | U03 | 01/01/2026 | 01/03/2026 |
| A04 | D02 | TBP | U04 | 01/02/2026 | 01/01/2027 |
| A05 | D02 | GD | U02 | 01/01/2026 | 01/01/2027 |
| A06 | D99 | TBP | U01 | 01/01/2026 | 01/01/2027 |

Các phiếu cần xét tại mốc trên:

| Phiếu | Bộ phận | Số tiền, đồng | Chứng từ |
|---|---|---:|---|
| P01 | D01 | 19.000.000 | Đủ |
| P02 | D01 | 20.000.000 | Đủ |
| P03 | D02 | 19.000.000 | Đủ |
| P04 | D02 | 25.000.000 | Thiếu |
| P05 | D01 | 0 | Đủ |

Trạng thái chứng từ ở mẫu được cho sẵn. Bài chưa có sự kiện giao thực tế hoặc dấu thời gian bắt đầu xử lý, nên chưa đủ để tính hai chỉ số vận hành.

### Nhiệm vụ

1. Phân loại nguồn chủ, tham chiếu, quan hệ phân công và dữ liệu phiếu.
2. Viết ít nhất năm quy tắc chất lượng cùng phép kiểm tra, tác động và vai trò cần xác nhận.
3. Chỉ ra mã không hợp lệ và quan hệ chồng lấn tại 15/02/2026.
4. Xác định cấp chuẩn/người nhận có thể suy ra cho P01–P05; tách điều biết được với điều chưa đủ căn cứ.
5. Giải thích vì sao không gộp U03/U04 hoặc chọn dòng cập nhật sau khi gặp xung đột.
6. Nêu việc xử lý và dữ liệu cần thêm để hoàn thiện giao/đối soát; không tự đặt ủy quyền.
7. Thử lại quan hệ D02–TBP đúng 01/03/2026 theo quy ước hiệu lực của bài.

## 8. Tự đối chiếu A

### 8.1. Loại dữ liệu và quy tắc kiểm tra

Bộ phận, nhân viên là dữ liệu chủ trong phạm vi bài; mã vai trò là tham chiếu; phân công liên kết người–bộ phận–vai trò–hiệu lực; phiếu là dữ liệu nghiệp vụ phát sinh. Quy ước ngày, định nghĩa mã và quy tắc kiểm tra thuộc siêu dữ liệu/nguồn đặc tả.

| Mã quy tắc | Phép kiểm tra | Tác động và trách nhiệm cần xác nhận |
|---|---|---|
| DQ01 | Mã bộ phận của phân công thuộc danh mục áp dụng | A06 tham chiếu D99 chưa có; chủ bộ phận/chủ nguồn kiểm tra căn cứ |
| DQ02 | Mã vai trò thuộc tập TBP/GD trong phạm vi | Mã lạ không tự được ánh xạ theo nhãn; chủ danh mục xác nhận |
| DQ03 | Mã người tồn tại ở nguồn nhân viên | Kiểm tra liên hệ, chưa chứng minh người đúng vai trò; chủ nguồn liên quan |
| DQ04 | Mốc từ nhỏ hơn mốc đến theo quy ước | Khoảng sai không cho kết luận hiệu lực; chủ phân công xử lý |
| DQ05 | Không có hai người nhận cùng cặp bộ phận/vai trò đồng thời có hiệu lực khi quy tắc yêu cầu đúng một | A03/A04 chồng lấn; người có quyền phân công phải xác nhận |
| DQ06 | Với phiếu đủ điều kiện cần giao, tìm được đúng một phân công phù hợp tại mốc tra | Không có/nhiều kết quả là khoảng thiếu hành vi cần làm rõ; không chọn ngẫu nhiên |
| DQ07 | Đầu vào tiền là số nguyên dương trước chứng từ/chọn cấp | P05 không đạt; người sở hữu quy tắc và nhóm thực hiện kiểm tra đúng nhánh |

Không dùng DQ06 để chọn cấp cho P04/P05. Các phiếu đó chưa vượt điều kiện nghiệp vụ trước phân cấp, dù có thể kiểm tra nguồn danh mục như một hoạt động chất lượng độc lập.

### 8.2. Phát hiện tại mốc tra

A06 có mã D99 không thuộc danh mục đã cho. Không tự đổi thành D01 vì cùng người U01 hoặc vì tên gần nghĩa; cần nguồn xác nhận.

A03 và A04 cùng hiệu lực cho D02–TBP tại 15/02/2026. Đó là xung đột theo giả định đúng một người nhận của bài. Hai dòng khác mã, người và khoảng thời gian, nên kiểm tra trùng toàn dòng sẽ không phát hiện đầy đủ.

U03/U04 trùng tên nhưng đã được xác nhận là hai người. Gộp họ sẽ làm mất định danh và che xung đột. Chọn dòng đến sau hoặc người có mã lớn hơn cũng chưa có căn cứ nghiệp vụ.

### 8.3. Kết quả phiếu

| Phiếu | Kết quả cốt lõi | Phần người nhận |
|---|---|---|
| P01 | Hợp lệ, đủ hồ sơ; cấp TBP | Nguồn mẫu cho đúng một U01 theo A01 |
| P02 | Hợp lệ, đủ hồ sơ; cấp GD | Nguồn mẫu cho đúng một U02 theo A02 |
| P03 | Hợp lệ, đủ hồ sơ; cấp TBP | Có U03 và U04 cùng hiệu lực; chưa xác định được một người theo quy tắc, cần xử lý xung đột |
| P04 | Tiền hợp lệ nhưng thiếu hồ sơ; trả lại trước chọn cấp | Chưa chọn/nghiên cứu người nhận để giao như thể đã đủ điều kiện |
| P05 | Tiền 0 không hợp lệ; chưa chuyển duyệt | Chưa chọn cấp/người từ đầu vào sai |

P03 cho thấy **biết cấp chuẩn** khác **biết người nhận phù hợp**. Xung đột nguồn không cho phép chuyển sang giám đốc, bỏ chứng từ hoặc tự tạo người thay. Bài chưa chốt trạng thái vận hành khi xung đột, nên phải làm rõ trước khi hoàn thiện phần giao; không ghi giao đã thành công.

Đúng 01/03/2026, A03 đã hết hiệu lực do mốc đến không bao gồm ngày đó, A04 vẫn còn. Theo nguồn mẫu, D02–TBP chỉ còn U04 tại mốc này. Không dùng kết quả hiện tại đó để sửa lịch sử 15/02 như thể lúc đó chưa có xung đột.

### 8.4. Việc tiếp theo và giới hạn

Cần xác nhận nguồn chính của phân công, người có quyền sửa, bản hiệu lực và cách giải quyết chồng lấn. Cần hành vi cho trường hợp không có/nhiều kết quả hoặc nguồn không phản hồi, cùng trách nhiệm và bằng chứng. Không mặc định “không phản hồi” nghĩa là không có người.

Để đo chờ/sai cấp, cần cấp giao đầu thực tế và nguồn giao/bắt đầu, định danh phiếu/lượt, dữ kiện thời điểm và chất lượng lịch sử. Chưa có trong mẫu nên không thể tính chỉ số chỉ từ danh mục và cấp chuẩn.

## 9. Giữ nghĩa của phép đo chất lượng và vận hành

Nếu báo tỷ lệ lỗi dữ liệu, nêu quy tắc, phạm vi và mẫu số. Sáu phân công có một dòng sai mã và một cặp chồng lấn không tự cho cùng một tỷ lệ lỗi, vì một đơn vị là dòng, một đơn vị là cặp/quan hệ theo thời gian. Cũng có thể một dòng vi phạm nhiều quy tắc; không cộng số vi phạm rồi gọi là số dòng sai.

Đối với phiếu chi, định nghĩa làm việc:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Nếu mẫu số bằng 0, báo chưa có dữ liệu để tính. Một phiếu tính một lần cho chỉ số giao đầu; giao lại/bản ghi trùng không tạo phiếu mới.

Nguồn phân công xung đột có thể ảnh hưởng người nhận, nhưng chưa tự chứng minh đã giao sai **cấp**. Cần tách kiểm tra cấp với kiểm tra cá nhân/thẩm quyền khi có nhu cầu. Không gọi mọi lỗi danh mục là một phiếu sai cấp hoặc gán thời gian chờ bằng 0 khi thiếu mốc.

## 10. Thực hành B: mã tham chiếu sự kiện và nhận trùng

### Đề bài

Tình huống độc lập với A. Trong bộ dữ liệu giao hàng giả lập, cặp **mã vận đơn–mã sự kiện** nhận diện một sự kiện nghiệp vụ. Mã sự kiện không duy nhất toàn tập. Thời điểm nghiệp vụ và nhận cùng ngày/múi giờ, chốt lúc **12:00**.

Nguồn được xác nhận có:

| Vận đơn | Mã sự kiện | Loại sự kiện | Thời điểm nghiệp vụ |
|---|---|---|---|
| V01 | E01 | Nhận hàng từ người gửi | 09:00 |
| V01 | E02 | Giao thành công | 11:00 |
| V02 | E01 | Nhận hàng từ người gửi | 09:10 |

Nhật ký đích đến mốc chốt:

| Lần nhận | Vận đơn | Sự kiện | Thời điểm nhận |
|---|---|---|---|
| L1 | V01 | E02 | 11:02 |
| L2 | V01 | E02 | 11:03 |
| L3 | V01 | E01 | 11:04 |

Hai lần V01–E02 có nội dung nhất quán. Chưa có độ trễ cho phép hoặc kết quả điều tra truyền lại để kết luận thất lạc vĩnh viễn.

Hãy xác định: khóa, mã phân loại, bản tin trùng, thứ tự và sự kiện thiếu ở đích; viết ba quy tắc chất lượng; giải thích vì sao số dòng bằng nhau hoặc chỉ đối chiếu E01/E02 chưa đủ.

### Tự đối chiếu B

Cặp V01–E02 nhận hai lần; V01 nhận E02 trước E01 dù nghiệp vụ E01 xảy ra trước. V02–E01 chưa có ở đích đến 12:00. Nguồn có ba khóa khác nhau, đích chỉ hai dù đều có ba dòng.

“Mã sự kiện” E01/E02 là phần định danh trong phạm vi vận đơn, khác “loại sự kiện” nhận hàng/giao thành công là giá trị phân loại. Nhiều sự kiện có thể cùng loại theo một vòng đời được xác nhận; không dùng nhãn loại làm khóa duy nhất.

Ba quy tắc có thể là: đủ cặp định danh; các lần nhận cùng khóa giữ nội dung nhất quán hoặc được ghi nhận xung đột; mọi khóa nguồn thuộc kỳ đối soát được kiểm tra có/chưa có tại đích. Thêm kiểm tra riêng về loại mã và thời điểm nếu có nguồn tham chiếu phù hợp.

Không xóa mọi lần nhận lặp như thể chúng không có giá trị dấu vết. Cần phân biệt nhật ký lần nhận với đối tượng sự kiện được xử lý một lần theo quy tắc, đồng thời kiểm tra không thông báo khách hai lần chỉ vì nhận lại. Hành vi cụ thể và nơi giữ nhật ký cần đặc tả theo phạm vi.

Kết luận là chưa ghi nhận V02–E01 ở đích tại mốc chốt, chưa đủ nói nó mất vĩnh viễn hoặc V02 đã giao thất bại. Cần nguồn gửi/nhận, độ trễ, cơ chế thử lại và trách nhiệm đối soát. Không dùng E01 đến sau làm căn cứ tự lùi trạng thái V01.

## 11. Đưa quy tắc chất lượng vào vòng đời thay đổi

Có thể tổ chức công việc:

1. Xác định nhu cầu dùng dữ liệu và quyết định được hỗ trợ.
2. Thống nhất khái niệm, mã, khóa, nguồn và hiệu lực.
3. Viết quy tắc chất lượng cùng mẫu số/đơn vị nếu đo.
4. Kiểm tra mẫu hoặc phạm vi nguồn được phép dùng, giữ mã bản ghi lỗi.
5. Phân biệt lỗi dữ liệu, ánh xạ, quy tắc hoặc thiếu nguồn.
6. Xác nhận trách nhiệm và cách xử lý, không sửa suy đoán.
7. Kiểm chứng lại chính trường hợp đã sai và các phần phụ thuộc.
8. Theo dõi theo cùng định nghĩa, nguồn và phạm vi sau thay đổi.

Một thay đổi danh mục có thể ảnh hưởng BPMN, DMN, nguồn giao người nhận, báo cáo và ca nghiệm thu. Cần truy vết tới nơi dùng, không chỉ sửa một tệp rồi coi toàn bộ nguồn đã đồng bộ.

Bài Fit-Gap của module so sánh hai phương án CRM, còn lựa chọn nhà cung cấp dùng ba hồ sơ độc lập và loại bên chưa chứng minh đủ điều kiện trước chấm điểm. Dữ liệu chủ/tham chiếu giúp mô tả nhu cầu và bằng chứng, nhưng không tự chứng minh một sản phẩm hoặc bên cung cấp đáp ứng nếu chưa kiểm tra đúng bộ dữ kiện.

## 12. Kiểm tra trước khi bàn giao

- Đã phân biệt đối tượng chủ, mã phân loại, quan hệ có hiệu lực và giao dịch chưa?
- Mã/nhãn có nghĩa, phạm vi duy nhất, nguồn và ánh xạ rõ không?
- Lịch sử và thời điểm hiệu lực có được tách khỏi ngày cập nhật không?
- Quy tắc chất lượng có điều kiện, phép kiểm tra, đơn vị và trách nhiệm không?
- Đạt kiểm tra kiểu/tham chiếu có bị nhầm là đúng thực tế hoặc đủ điều kiện nghiệp vụ không?
- Có tự gộp người, chọn bản ghi hoặc đổi giá trị để che lỗi không?
- Chưa biết/không có/lỗi nguồn có được phân biệt không?
- Mẫu số tỷ lệ lỗi, phiếu và sự kiện có bị trộn hoặc đếm lặp không?
- Ca sai có được sửa và kiểm chứng lại bằng đúng định danh/nguồn không?

Phân tích dữ liệu chủ, tham chiếu và chất lượng giúp BA xác định đúng điều kiện để một quyết định có căn cứ. Khi mã, hiệu lực, trách nhiệm và phép kiểm tra rõ, nhóm có thể dùng dữ liệu chung mà vẫn nhận ra khoảng thiếu trước khi nó tạo kết quả nghiệp vụ sai.