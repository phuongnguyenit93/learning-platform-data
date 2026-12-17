# Đặc tả quy tắc chuyển đổi mã, đơn vị và giá trị khuyết

Hai nguồn cùng có trường “số tiền” nhưng dùng đồng và triệu đồng; hai mã trạng thái giống nhau nhưng mang nghĩa khác; giá trị trống ở nguồn này là chưa biết, ở nguồn khác là không áp dụng. Nếu chuyển dữ liệu chỉ bằng cách đổi tên cột, giải pháp có thể chọn sai cấp duyệt hoặc tạo báo cáo không đúng dù mọi trường đều có giá trị.

BA cần đặc tả chuyển đổi theo **nghĩa, công thức, điều kiện và cách xử lý khi không chuyển được**. Trong module BUSINESS_ANALYSIS, việc này nối mô hình thông tin với quy tắc DMN, quy trình BPMN, đặc tả giao tiếp, nghiệm thu và SQL đối soát. Chuyển đổi phải giữ được ý nghĩa nghiệp vụ; không tự mặc định hoặc làm tròn để dữ liệu vượt kiểm tra.

Sau bài học, bạn có thể:

- Xây bảng ánh xạ mã có nguồn, phạm vi và hiệu lực.
- Viết công thức chuyển đơn vị với độ chính xác và điều kiện kiểm tra rõ.
- Phân biệt giá trị thiếu, 0, chưa biết và không áp dụng.
- Đặc tả kết quả khi gặp mã lạ, đơn vị thiếu hoặc đầu vào không hợp lệ.
- Kiểm chứng chuyển đổi bằng dữ liệu gốc, dữ liệu đích và quyết định nghiệp vụ liên quan.

## 1. Chuyển đổi dữ liệu là chuyển nghĩa, không chỉ chuyển kiểu

Có thể phân biệt các lớp:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Ánh xạ trường | Trường nào ở nguồn biểu diễn khái niệm nào ở đích? | `sum` của nguồn là tiền đề nghị, không phải tiền đã thanh toán |
| Chuyển mã | Mã nguồn tương ứng giá trị nghiệp vụ nào? | `C` nghĩa là đủ chứng từ trong một nguồn được xác nhận |
| Chuyển đơn vị | Cùng đại lượng được đổi thang thế nào? | Triệu đồng sang đồng nhân 1.000.000 |
| Chuyển biểu diễn | Chuỗi, số, ngày/giờ được đọc và trao đổi theo quy ước nào? | Dấu chấm là thập phân trong giao tiếp đã chọn |
| Xử lý khuyết/sai | Giá trị không có hoặc không hợp lệ tạo kết quả gì? | Thiếu số tiền không được mặc định 0 rồi coi là hợp lệ |
| Dẫn xuất nghiệp vụ | Dùng dữ kiện chuẩn hóa để xác định kết quả nào? | Chọn cấp sau khi tiền hợp lệ và hồ sơ đủ |

Cần tách các lớp để biết lỗi xảy ra ở đâu. Một mã được đọc đúng kiểu chuỗi chưa có nghĩa ánh xạ đúng; chuyển ra một số chưa có nghĩa giá trị đó hợp lệ theo nghiệp vụ.

### Không ghép chỉ vì tên gần giống

`amount` ở hai nguồn có thể là trước phí, sau phí hoặc tiền yêu cầu/tổng giao dịch. `status = SUCCESS` có thể nói đã nhận bản tin hoặc đã hoàn tất tiền. Phải thống nhất khái niệm và phạm vi trước khi định nghĩa công thức.

Một bảng ánh xạ cần liên kết glossary, từ điển dữ liệu và nguồn quy tắc. Không để người thực hiện tự chọn trường hoặc giá trị gần nghĩa khi chưa có quyết định.

## 2. Cấu trúc một quy tắc chuyển đổi

| Thuộc tính | Nội dung cần nêu |
|---|---|
| Mã quy tắc | Định danh ổn định để tham chiếu và kiểm tra |
| Mục đích | Phục vụ tác vụ, giao tiếp, báo cáo hoặc quyết định nào? |
| Nguồn/đích | Đối tượng, trường, phiên bản và phạm vi của mỗi phía |
| Nghĩa và kiểu | Khái niệm, đơn vị, biểu diễn và miền giá trị |
| Điều kiện áp dụng | Khi nào dùng phép chuyển, cần dữ kiện nào đã xác nhận? |
| Công thức/bảng mã | Quy tắc cụ thể, không chỉ ghi “theo chuẩn” |
| Giá trị thiếu/lạ/sai | Phân loại, kết quả và trách nhiệm xử lý |
| Độ chính xác | Điều kiện số lẻ, làm tròn nếu được phép, sai số và định dạng đầu ra |
| Hiệu lực | Mốc hoặc phiên bản ánh xạ áp dụng; cách xử lý lịch sử |
| Truy vết | Giữ/liên hệ được giá trị gốc, kết quả và quy tắc nào theo phạm vi? |
| Kiểm chứng | Ca bình thường, biên, thiếu, mã lạ và kết quả nghiệp vụ |
| Nguồn xác nhận | Ai sở hữu mã/đơn vị, ai chấp nhận và trạng thái hiện tại |

Không tự điền một cơ chế mặc định vào chỗ chưa có. Có thể ghi câu hỏi, tác động và phần chưa sẵn sàng thực hiện. Một bảng đầy ô nhưng sai nghĩa nguy hiểm hơn một bảng dự thảo nêu rõ giới hạn.

## 3. Đặc tả chuyển mã tham chiếu

### 3.1. Dùng bảng có phạm vi

Ví dụ giả lập cho nguồn A:

| Nguồn/phiên bản | Mã nguồn | Nghĩa đã xác nhận | Giá trị nghiệp vụ đích |
|---|---|---|---|
| A-v1 | C | Hồ sơ đã được đánh giá đủ theo danh mục áp dụng | Đủ chứng từ |
| A-v1 | T | Hồ sơ đã được đánh giá thiếu | Thiếu chứng từ |

Bảng chỉ áp dụng A-v1. Mã C ở nguồn khác không tự mang cùng nghĩa. Cũng không lấy nhãn hiển thị gần giống để thay mã lạ.

Nếu nguồn còn có “đã nhận tệp”, không được ánh xạ sang “đủ chứng từ” chỉ vì thuận tiện. Sự hiện diện của tệp khác kết quả đánh giá theo danh mục. Cần xác nhận định nghĩa và vai trò kiểm tra.

### 3.2. Kiểm tra loại quan hệ ánh xạ

| Trường hợp | Câu hỏi |
|---|---|
| Một mã nguồn sang một mã đích | Có thực sự cùng nghĩa trong phạm vi không? |
| Nhiều mã nguồn gộp một mã đích | Có mất phân biệt cần cho nghiệp vụ, lịch sử hoặc đối soát không? |
| Một mã nguồn có thể sang nhiều mã đích | Dữ kiện nào quyết định; không được chọn tùy ý |
| Không có mã tương ứng | Đây là mã chưa hỗ trợ, lỗi nguồn hay cần bổ sung danh mục? |
| Mã đổi nghĩa theo thời điểm | Phiên bản hoặc ngày hiệu lực nào xác định cách chuyển? |

Nhiều–một có thể phù hợp nếu đích chỉ cần mức tổng quát đã được xác nhận. Tuy nhiên, không giả định có thể chuyển ngược duy nhất. Nếu mất chi tiết, phải báo rõ và giữ khả năng truy lại theo nhu cầu được chọn.

### 3.3. Xử lý mã lạ có quyết định rõ

Không biến mã chưa biết thành “khác” nếu giá trị “khác” chưa có nghĩa và hành vi được xác nhận. Không chuyển một mã cấp lạ thành giám đốc hoặc một mã chứng từ lạ thành đủ.

Đặc tả cần nêu kết quả kiểm tra và phần xử lý tiếp. Nếu nghiệp vụ chưa quyết định trả, chờ hay chuyển vận hành, ghi câu hỏi chặn phần đó. Điều chắc chắn là chưa có căn cứ sử dụng mã lạ như một kết quả hợp lệ đã xác nhận.

## 4. Chuyển đơn vị với độ chính xác phù hợp

### 4.1. Công thức và đơn vị đi cùng nhau

Với dữ liệu giả lập trong bài:

```text
Số tiền, đồng = Giá trị nguồn tính theo triệu đồng × 1.000.000
```

Đây là chuyển thang cùng đơn vị tiền, không phải đổi ngoại tệ. Nếu đại lượng khác tiền, công thức có thể khác; không mặc định mọi phép chuyển đều chỉ nhân một hằng số.

Ví dụ, 19,999999 triệu đồng bằng 19.999.999 đồng; 20 triệu đồng bằng 20.000.000 đồng. Cách hiển thị dùng dấu phẩy thập phân trong câu này. Định dạng giao tiếp cụ thể được chốt riêng ở phần thực hành.

### 4.2. Kiểm tra quy tắc ở đơn vị nghiệp vụ chuẩn

Quy tắc yêu cầu số tiền là số nguyên dương tính bằng đồng. Vì vậy phải biết đơn vị nguồn, đọc đúng biểu diễn và chuyển chính xác sang đồng để kiểm tra. Giá trị 1,5 triệu đồng không bị loại chỉ vì biểu diễn theo triệu có phần thập phân: nó tương ứng 1.500.000 đồng, là số nguyên dương.

Ngược lại, 0,0000005 triệu đồng bằng 0,5 đồng, không phải số nguyên đồng. Không được làm tròn lên 1 rồi coi hợp lệ.

Việc đọc và đổi thang ở đây nhằm xác định **đầu vào tiền có hợp lệ hay không**, chưa phải chọn cấp hoặc kiểm tra hồ sơ trước tiền. Chỉ sau khi tiền đạt điều kiện mới đi tiếp theo trình tự nghiệp vụ.

### 4.3. Không dùng định dạng hiển thị để sửa dữ liệu

Làm tròn chỉ để trình bày một chỉ số khác với thay giá trị nghiệp vụ. Nếu nghiệp vụ cho phép làm tròn một đại lượng, phải có phương pháp, thời điểm và nguồn xác nhận. Với số tiền phiếu của bài, không có quyền làm tròn dữ liệu không nguyên để chuyển tiếp.

Khi thực hiện, dùng cách biểu diễn/tính toán giữ được độ chính xác theo phạm vi. Các kiểu số xấp xỉ có thể tạo sai số quanh ngưỡng; cần nhóm thực hiện xác định phương pháp phù hợp và kiểm chứng ca biên. BA không cần tự chốt loại cột vật lý nếu chưa thuộc phạm vi, nhưng phải nêu kết quả chính xác cần giữ.

### 4.4. Đơn vị thiếu không tự là đơn vị phổ biến nhất

Nếu nguồn không gửi đơn vị và giao tiếp cũng không quy định cố định, chưa đủ căn cứ biết “20” là 20 đồng hay 20 triệu. Không dựa vào độ lớn có vẻ hợp lý để đoán. Cần nguồn/phiên bản giao tiếp hoặc người có thẩm quyền xác nhận.

Một đơn vị cố định được thỏa thuận cho toàn nguồn là căn cứ hợp lệ nếu rõ phạm vi và phiên bản. Phải ghi quy tắc đó, không để nó thành tri thức truyền miệng.

## 5. Giá trị khuyết phải có nghĩa

| Tình huống | Không được tự coi là | Điều cần đặc tả |
|---|---|---|
| Thiếu số tiền | 0 hoặc một số mặc định hợp lệ | Cách nhận diện thiếu và kết quả không vượt kiểm tra tiền |
| Giá trị 0 được gửi rõ | Chưa biết | Giá trị có thật nhưng không hợp lệ theo số nguyên dương |
| Chưa kiểm tra chứng từ | Đủ hoặc thiếu | Trạng thái chưa xác định, nguồn và hành vi cần quyết định |
| Chưa chọn cấp do điều kiện không đạt | Giám đốc mặc định | Không áp dụng kết quả phân cấp ở nhánh đó, lý do cần giữ |
| Chưa bắt đầu xử lý | Chờ bằng 0 | Tuổi chờ tại mốc chốt nếu có đủ căn cứ |
| Thiếu ghi nhận mốc | Công việc chưa xảy ra | Vấn đề nguồn cần đối soát, không suy ra trạng thái nghiệp vụ |
| Chuỗi “NULL”, “N/A” hoặc khoảng trắng | Cùng nghĩa ở mọi nguồn | Quy ước nguồn và phép chuyển cụ thể |

Một cơ chế mặc định có thể hợp lệ nếu được nghiệp vụ xác nhận và không vi phạm quy tắc, nhưng phải biết khi nào áp dụng và dấu vết nào cho biết giá trị được suy ra. Không lấy nhu cầu “không để trống” làm lý do tự tạo thông tin.

### Phân biệt chuẩn hóa biểu diễn và thay nghĩa

Cắt khoảng trắng quanh một mã có thể được phép nếu nguồn xác nhận khoảng trắng không có nghĩa. Đổi chữ hoa/thường có thể làm đổi định danh nếu nguồn phân biệt. Chuyển chuỗi “0” thành giá trị thiếu làm mất khác biệt giữa không cung cấp và cung cấp số 0.

Mỗi phép chuẩn hóa ảnh hưởng quan hệ hoặc quyết định cần có quy tắc. Không dùng một hàm “làm sạch chung” cho mọi trường rồi mặc định nghĩa được giữ.

## 6. Trình tự chuyển đổi và kiểm tra nghiệp vụ

Tình huống phiếu đề nghị chi có quy tắc bắt buộc:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân đồng không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ trả lại, chưa chọn cấp. Danh mục chứng từ, vai trò kiểm tra, nguồn người giữ chức danh và ủy quyền chưa được cho.

Một trình tự logic cho giao tiếp có đơn vị nguồn:

```text
Nhận dữ liệu gốc và phiên bản nguồn
  → Kiểm tra biểu diễn tiền và căn cứ đơn vị
  → Chuyển chính xác sang đồng để đánh giá số nguyên dương
      Không xác định/không đạt: chưa chuyển sang quyết định chứng từ/cấp
      Đạt: diễn giải kết quả chứng từ theo ánh xạ đã xác nhận
          Thiếu: trả lại bổ sung, chưa chọn cấp
          Đủ: áp ngưỡng 20.000.000 đồng
          Chưa xác định: chưa đủ căn cứ chọn cấp; cần hành vi được xác nhận
```

Bước kiểm tra số tiền không được bỏ qua vì nguồn gửi mã “đủ”. Mã chứng từ hợp lệ cũng không biến số tiền sai thành đúng. Nếu đơn vị hoặc biểu diễn chưa biết, chưa thể khẳng định đã có giá trị tiền hợp lệ.

Nhánh chưa xác định chứng từ không tự đồng nhất nhánh thiếu. Bài chỉ xác định chưa có căn cứ chọn cấp; trạng thái, phản hồi và trách nhiệm cụ thể cần làm rõ nếu đưa vào thực hiện.

## 7. Thực hành: chuyển dữ liệu theo triệu đồng, mã nguồn và giá trị thiếu

### Quy ước nguồn giả lập

Bộ dữ liệu dưới đây **bổ sung riêng cho bài**, không áp cho mọi giao tiếp:

- Phiên bản nguồn là A-v1.
- `raw_amount` là chuỗi số thập phân chính xác, dùng **dấu chấm làm dấu thập phân**, không có dấu phân nhóm, không có ký hiệu tiền. Ký hiệu `∅` trong bảng nghĩa là trường không được cung cấp, không phải chuỗi gửi thật.
- `DONG`: số đo đã tính bằng đồng; `TRIEU_DONG`: nhân chính xác 1.000.000 để sang đồng. Mã khác hoặc thiếu chưa có quy tắc đơn vị để dùng.
- Mã chứng từ `C`: đã được nguồn đánh giá đủ; `T`: đã được nguồn đánh giá thiếu. Mã khác hoặc thiếu chưa được xác nhận nghĩa; không mặc định đủ/thiếu.
- Không làm tròn số tiền để vượt kiểm tra. Các ca không xác định được tiền không được coi là đã đủ điều kiện.

Bài chưa đặt cách phản hồi chi tiết cho mã lạ hoặc thiếu đơn vị. Hãy nêu khoảng thiếu và vai trò cần xác nhận, không tự chọn giám đốc hoặc coi là đủ hồ sơ.

### Đề bài

| Mã bản ghi | raw_amount | unit_code | docs_code |
|---|---|---|---|
| M01 | 19.999999 | TRIEU_DONG | C |
| M02 | 20 | TRIEU_DONG | C |
| M03 | 25 | TRIEU_DONG | T |
| M04 | 0 | DONG | C |
| M05 | 20000000.5 | DONG | C |
| M06 | ∅ | DONG | C |
| M07 | 20 | ∅ | C |
| M08 | 20 | TRIEU_DONG | X |
| M09 | 0.0000005 | TRIEU_DONG | C |
| M10 | 20000000 | DONG | C |

Hãy thực hiện trước khi xem phần đối chiếu:

1. Lập quy tắc cho ánh xạ đơn vị, mã chứng từ, giá trị thiếu và đánh giá số tiền.
2. Với từng bản ghi, xác định số tiền đồng nếu có căn cứ, kết quả kiểm tra và cấp chuẩn hoặc lý do chưa chọn cấp.
3. Chỉ ra hai cặp giá trị biểu diễn khác nhau nhưng cùng giá trị tiền; giữ riêng định danh bản ghi, không tự gộp phiếu.
4. Giải thích lỗi của các đề nghị: thiếu đơn vị mặc định triệu đồng; mã chứng từ lạ mặc định đủ; số không nguyên làm tròn; thiếu tiền điền 0 rồi cho đi tiếp.
5. Viết ca nghiệm thu cho dưới ngưỡng, đúng ngưỡng, thiếu chứng từ trên ngưỡng, phần lẻ đồng và mã lạ.
6. Nêu bằng chứng đối soát cần lưu/liên hệ theo phạm vi, cùng trách nhiệm giải quyết những phần chưa có quy tắc.

## 8. Tự đối chiếu: quy tắc và kết quả

### 8.1. Bảng chuyển đổi mẫu

| Mã quy tắc | Điều kiện | Kết quả |
|---|---|---|
| MAP-UNIT-01 | unit_code = DONG, biểu diễn tiền đúng quy ước | Giá trị đồng bằng giá trị số nguồn |
| MAP-UNIT-02 | unit_code = TRIEU_DONG, biểu diễn tiền đúng quy ước | Giá trị đồng bằng nguồn × 1.000.000, không làm tròn ngầm |
| MAP-UNIT-03 | Đơn vị thiếu/lạ hoặc biểu diễn không đọc được theo giao tiếp | Chưa xác định được tiền hợp lệ; không tự đoán đơn vị/giá trị |
| VALIDATE-AMOUNT | Đã xác định chính xác giá trị đồng | Chỉ đạt khi là số nguyên lớn hơn 0; đây là điều kiện trước chứng từ/phân cấp |
| MAP-DOC-01 | Tiền đã hợp lệ, docs_code = C hoặc T theo A-v1 | C là đủ, T là thiếu; thiếu trả lại trước chọn cấp |
| MAP-DOC-02 | Tiền hợp lệ nhưng docs_code thiếu/lạ | Chưa xác định đủ/thiếu; chưa đủ căn cứ chọn cấp, hành vi chi tiết cần xác nhận |
| SELECT-ROLE | Tiền hợp lệ và chứng từ đủ | Dưới 20.000.000: trưởng bộ phận; từ 20.000.000: giám đốc |

Các phép chuyển cơ bản có thể được kiểm tra độc lập ở mức dữ liệu. Thứ tự quyết định nghiệp vụ vẫn phải giữ: không áp ngưỡng hoặc nhánh chứng từ để chuyển phiếu trước khi tiền hợp lệ.

### 8.2. Kết quả từng dòng

| Bản ghi | Giá trị đồng có căn cứ | Kết quả |
|---|---:|---|
| M01 | 19.999.999 | Nguyên dương, C là đủ; trưởng bộ phận |
| M02 | 20.000.000 | Nguyên dương, đủ; giám đốc |
| M03 | 25.000.000 | Nguyên dương nhưng thiếu chứng từ; trả lại, chưa chọn cấp |
| M04 | 0 | Không nguyên dương; chưa chuyển duyệt |
| M05 | 20.000.000,5 | Không phải số nguyên đồng; chưa chuyển duyệt, không làm tròn |
| M06 | Chưa có | Thiếu tiền; không vượt kiểm tra đầu tiên |
| M07 | Chưa xác định | Thiếu đơn vị và không có quy ước cố định cho dòng này; chưa biết tiền là bao nhiêu |
| M08 | 20.000.000 | Tiền hợp lệ nhưng mã X chưa rõ nghĩa chứng từ; chưa đủ căn cứ chọn cấp |
| M09 | 0,5 | Không nguyên đồng; chưa chuyển duyệt |
| M10 | 20.000.000 | Nguyên dương, đủ; giám đốc |

Cột giá trị đồng ở đây trình bày theo cách viết tiếng Việt, còn dữ liệu nguồn dùng dấu chấm thập phân như quy ước. M05 chứa phần nửa đồng, không phải hai trăm triệu hoặc một chuỗi có dấu phân nhóm.

M02 và M10 biểu diễn cùng giá trị tiền, cùng kết quả cấp, nhưng không tự là cùng phiếu hoặc cùng yêu cầu. M05 và M09 cùng thuộc loại không nguyên đồng chứ không cùng giá trị. M02 và M08 cũng có cùng số tiền nhưng điều kiện chứng từ khác trạng thái, nên chưa có cùng kết quả phân cấp. Những cặp này giúp kiểm tra việc giữ nghĩa qua từng lớp.

M04 là giá trị 0 được cung cấp, khác M06 thiếu. Cả hai chưa vượt điều kiện số nguyên dương, nhưng dữ kiện lỗi khác nhau và có thể cần phản hồi khác sau khi được xác nhận.

### 8.3. Kiểm tra đề nghị sai

Thiếu đơn vị mà đoán triệu đồng có thể đổi giá trị và cấp mà không có căn cứ. Mã X mặc định đủ bỏ mất trạng thái chưa biết. Làm tròn M05/M09 biến đầu vào sai thành hợp lệ. Điền 0 cho M06 rồi cho đi tiếp vừa làm mất nghĩa thiếu vừa vi phạm số nguyên dương.

Nếu một giá trị mặc định hoặc ánh xạ mới cần được bổ sung thật, phải có nguồn, phạm vi, hiệu lực và ca kiểm tra. Không tự chọn chỉ vì muốn mọi dòng có kết quả.

### 8.4. Ca nghiệm thu và bằng chứng

| Ca | Bằng chứng chấp nhận |
|---|---|
| M01 | Chuyển chính xác thành 19.999.999 đồng; đủ hồ sơ thì cấp trưởng bộ phận |
| M02/M10 | Hai biểu diễn đều thành 20 triệu; đủ hồ sơ thì giám đốc |
| M03 | Tiền đúng nhưng hồ sơ thiếu; trả lại trước chọn cấp |
| M05/M09 | Không tạo số tiền hợp lệ bằng làm tròn; chưa chuyển duyệt |
| M07 | Không đoán đơn vị và không phân cấp từ giá trị chưa xác định |
| M08 | Không chuyển X thành đủ; chưa tạo kết quả cấp như thể điều kiện đã đạt |

Cần liên hệ được mã bản ghi, giá trị gốc, nguồn/phiên bản, quy tắc áp dụng, kết quả và lý do chưa chuyển nếu có. Việc giữ cụ thể trường nào, ở đâu và trong bao lâu phải theo mục đích/trách nhiệm đã xác nhận; không tự sao mọi hồ sơ gốc vô thời hạn.

Người sở hữu giao tiếp xác nhận biểu diễn/đơn vị; người quản lý danh mục xác nhận mã và hiệu lực; chủ quy trình/quy tắc xác nhận hành vi; nhóm dữ liệu/thực hiện kiểm tra phép chuyển và đối soát. Tên người cụ thể cùng mốc còn cần thống nhất trong nhiệm vụ thực tế.

## 9. Đối soát chuyển đổi theo định danh và loại kết quả

Không chỉ so tổng số dòng nguồn và đích. Một quy trình có thể phân loại dòng thành đã chuyển hợp lệ, không hợp lệ, chưa có ánh xạ hoặc chờ xác nhận. Phải biết mỗi loại nằm ở đâu và có bị bỏ im lặng không.

Một cách kiểm tra gồm:

1. Đủ danh sách mã bản ghi trong phạm vi và mốc đã chọn.
2. Mỗi bản ghi có kết quả/loại xử lý rõ, không bị gộp nhầm hoặc mất.
3. Các phép chuyển áp đúng nguồn/phiên bản và giữ độ chính xác.
4. Những dòng không chuyển được có lý do, vai trò và việc tiếp theo.
5. Quyết định nghiệp vụ dùng dữ liệu sau chuyển đúng điều kiện.
6. Các phép tổng hợp chỉ cộng những đại lượng cùng nghĩa và đơn vị.

Tổng tiền trước–sau có thể hỗ trợ nếu cùng đơn vị, tập hợp và ý nghĩa. Nó chưa chứng minh mã/đối tượng đúng: hai dòng sai trái chiều có thể bù nhau; một yêu cầu gửi trùng có thể làm tổng tăng. Cần kiểm tra cả từng định danh và quy tắc.

### Ví dụ độc lập về nhận diện yêu cầu

Đơn giả lập 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Việc chuẩn hóa mã không được làm lần gửi lại thành một yêu cầu mới, hoặc gộp hai yêu cầu độc lập vì có cùng giá trị tiền.

Nếu sổ đã đối soát đầy đủ xác nhận đúng hai giao dịch thành công, không có khoản/điều chỉnh khác, tổng hoàn là 500.000 đồng; phần giá trị đơn chưa hoàn theo phép trừ là 400.000 đồng. Nhật ký ba lần nhận không tự chứng minh ba giao dịch. Bảng chuyển đổi phải giữ định danh và quan hệ để đối soát đúng kết quả, không cộng mọi dòng nhận.

## 10. Chuyển đổi thời điểm và mã sự kiện

Với giao tiếp giao hàng, cần giữ cặp **mã vận đơn–mã sự kiện** khi đó là khóa nghiệp vụ được xác nhận. Không bỏ mã vận đơn hoặc dùng riêng nhãn loại sự kiện để gộp dữ liệu.

Thời điểm nghiệp vụ, gửi, nhận và cập nhật khác nhau. Nếu chuyển múi giờ hoặc biểu diễn thời gian, phải nêu nguồn mốc, thông tin múi giờ/độ lệch, độ chính xác và cách xử lý thiếu. Không tự gán múi giờ hiện tại cho mọi bản ghi cũ nếu nguồn chưa quy định.

Sự kiện đến sau chưa chắc xảy ra sau. Một bản tin trùng có thể có nhiều mốc nhận nhưng vẫn cùng sự kiện. Chuyển đổi không được ghi đè mốc nghiệp vụ bằng mốc nhận cuối rồi làm lùi trạng thái hoặc phát thông báo giao hàng thêm lần nữa.

Sự kiện chưa có ở đích tại thời điểm chốt cần được phân biệt với đã thất lạc hoặc chưa xảy ra ở nguồn. Chưa có độ trễ/cơ chế thử lại và bằng chứng phù hợp thì chưa thể kết luận nguyên nhân. Đây là phần đặc tả/đối soát độc lập với phép tính tiền trong bài.

## 11. Giữ định nghĩa phép đo sau chuyển đổi

Với phiếu chi, định nghĩa làm việc:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu; lịch sử/gửi trùng không tạo phiếu mới.

Nếu một nguồn đo thời gian bằng giây và đích bằng phút, chuyển đơn vị theo công thức rõ nhưng không làm đổi sự kiện. Không lấy thời điểm kết thúc thay bắt đầu, hoặc mặc định mốc thiếu bằng thời điểm giao để chờ thành 0. Bộ dữ liệu M01–M10 chỉ có đầu vào/quy tắc, chưa có sự kiện giao/bắt đầu nên không tính được hai chỉ số thực tế từ bảng đó.

SQL có thể đối chiếu mã, giá trị và loại xử lý sau khi định nghĩa đủ rõ. Một truy vấn chạy thành công không xác nhận mọi dòng chuyển đúng hoặc các dòng chưa có ánh xạ đã được xử lý theo nghiệp vụ.

## 12. Duy trì phiên bản và kiểm tra tác động

Khi nguồn bổ sung mã, đổi đơn vị hoặc thay cách biểu diễn giá trị thiếu, cần xác nhận hiệu lực và kiểm tra các nơi sử dụng. Một ánh xạ đúng với A-v1 chưa tự áp cho A-v2.

Có thể giữ các quan hệ:

```text
Nguồn/phiên bản và định nghĩa trường
  → Quy tắc chuyển mã/đơn vị/giá trị thiếu
      → Trường đích và quy tắc nghiệp vụ
          → Ca nghiệm thu, đối soát và báo cáo liên quan
```

Nếu thay công thức hoặc ánh xạ làm đổi kết quả lịch sử, phải biết có xử lý lại dữ liệu không, ai xác nhận và so sánh trước–sau còn cùng nghĩa không. Không chạy chuyển lại toàn bộ chỉ vì bảng mã đã được sửa nếu chưa có quyết định phạm vi.

### Kiểm tra trước khi bàn giao

- Nguồn/đích có cùng khái niệm, phạm vi và phiên bản không?
- Mã được ánh xạ theo nghĩa và hiệu lực, tránh theo tên gần giống không?
- Đơn vị, công thức, biểu diễn và độ chính xác đã được tách rõ chưa?
- Có phép làm tròn/mặc định nào đang thay dữ liệu sai thành hợp lệ không?
- Thiếu, 0, chưa biết, không áp dụng và lỗi nguồn có bị gộp không?
- Mã/đơn vị lạ có kết quả rõ và câu hỏi chặn phần chưa quyết định không?
- Định danh và quan hệ có được giữ để tránh gộp nhầm/đếm trùng không?
- Các ca biên và hành vi sau chuyển có đúng thứ tự nghiệp vụ không?
- Đối soát có kiểm tra từng mã, loại xử lý và phép tính, tránh chỉ tổng dòng không?
- Phần lưu dữ liệu gốc, trách nhiệm, phiên bản và xử lý lại có nguồn xác nhận không?

Đặc tả chuyển đổi dùng được cho biết không chỉ giá trị đích được tính ra sao, mà còn khi nào được phép tạo nó và khi nào chưa đủ căn cứ. Khi giữ đúng nghĩa, đơn vị, định danh và trạng thái thiếu, BA giúp dữ liệu đi qua các nguồn mà vẫn hỗ trợ quyết định nghiệp vụ đúng.