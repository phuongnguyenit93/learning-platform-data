# Sắp xếp backlog theo giá trị, rủi ro và phụ thuộc giữa các hạng mục

## 1. Mục tiêu và quyết định cần hỗ trợ

Khi mọi hạng mục đều được gọi là ưu tiên cao, backlog chưa cho biết nên đầu tư vào đâu tiếp theo. Khi chỉ xếp theo số điểm, nhóm có thể chọn một tính năng hấp dẫn nhưng chưa có dữ kiện, người nhận việc hoặc điều kiện để sử dụng. Một thứ tự có ích cần giải thích được kết quả mong muốn, rủi ro đang xử lý, phụ thuộc phải giải quyết và lý do công việc phía trên đáng được xem xét trước.

Sau bài này, bạn có thể:

- liên kết hạng mục với giá trị cụ thể, người hưởng lợi và bằng chứng;
- phân biệt điều kiện bắt buộc, rủi ro đã biết và bất định cần học;
- phát hiện, kiểm tra và biểu diễn phụ thuộc;
- dùng ước lượng và chấm điểm có giới hạn thay vì tạo độ chính xác giả;
- đề xuất thứ tự khả thi, giải thích đánh đổi và điều kiện thay đổi;
- tách thứ tự backlog khỏi kế hoạch sprint, thứ tự lập trình và thứ tự xử lý nghiệp vụ;
- cập nhật backlog khi có kết quả, lỗi hoặc dữ kiện mới.

**Quy ước:** các hạng mục, mã, đơn vị, công sức, thang điểm và báo cáo bổ sung trong bài là giả lập hoặc đề xuất học tập. Chúng không phải dữ kiện của một dự án thật hay tiêu chuẩn mặc định. Các dữ kiện bắt buộc của tình huống được nêu rõ tại mục 4. Khi áp dụng, cần thay giả định bằng nguồn đã xác minh và quyết định trong phạm vi được giao.

## 2. Bốn loại thứ tự thường bị nhầm

| Loại thứ tự | Câu hỏi | Không tự có nghĩa là |
|---|---|---|
| Thứ tự backlog | hạng mục nào được xem xét/đầu tư trước để tiến tới mục tiêu? | mọi item phía trên đã sẵn sàng, đã cam kết ngày hoặc sẽ được làm ngay |
| Lựa chọn và kế hoạch trong kỳ làm việc | với mục tiêu, năng lực và chất lượng, nhóm có thể làm gì, theo cách nào? | chép máy móc N item đầu mà không trao đổi |
| Thứ tự task kỹ thuật | các bước xây, kiểm tra và tích hợp được thực hiện thế nào? | mỗi task hoàn thành đều là một bản được dùng độc lập |
| Thứ tự xử lý nghiệp vụ | một hồ sơ phải qua điều kiện nào trước khi có hành động tiếp? | người lập backlog được tùy ý đảo các bước bằng điểm ưu tiên |

Ví dụ, task lập trình bảng ngưỡng có thể được làm trước adapter dữ liệu trong môi trường phát triển. Nhưng khi xử lý phiếu thật, tiền và chứng từ vẫn phải đạt trước chọn cấp. Thứ tự coding không cho phép phát hành luồng bỏ điều kiện.

Trong Scrum, Product Owner chịu trách nhiệm quản lý Product Backlog, gồm thứ tự và sự minh bạch; có thể giao người khác làm một phần công việc nhưng vẫn giữ trách nhiệm. Developers thực hiện ước lượng kích thước và cùng trao đổi về khả năng lựa chọn công việc. BA có thể cung cấp phân tích, không tự thay các trách nhiệm đó. Xem [Scrum Guide 2020 — Product Owner và Product Backlog](https://scrumguides.org/scrum-guide.html).

Nếu tổ chức không dùng Scrum, cần chỉ rõ ai có quyền sắp thứ tự, ai cung cấp dữ kiện, ai xác nhận điều kiện và ai lập kế hoạch thực hiện. Không suy quyền từ chức danh BA hoặc từ người nói nhiều nhất trong buổi họp.

## 3. Giá trị, rủi ro và phụ thuộc là ba góc nhìn bổ sung

### 3.1. Giá trị: có ích cho ai, thông qua cơ chế nào?

Giá trị không chỉ là doanh thu. Trong một quy trình nội bộ, có thể là:

- người nộp hoàn thành công việc và hiểu kết quả;
- giảm thao tác lặp hoặc chờ có căn cứ;
- giảm sai cấp, làm rõ trách nhiệm và khả năng truy vết;
- tạo dữ liệu để quyết định thay vì đoán;
- tạo khả năng phục vụ thêm một nhóm có nhu cầu được xác nhận;
- đáp ứng một điều kiện bắt buộc của phạm vi sử dụng.

Với mỗi hạng mục, hỏi “sau khi có nó, ai làm được gì khác, bằng cách nào, đo hoặc quan sát ở đâu?”. “Có dashboard” là đầu ra. “Người điều phối phát hiện hồ sơ chờ bất thường đủ sớm để xử lý” mới là kết quả cần kiểm chứng. Nếu báo cáo hiện có đã hỗ trợ tốt quyết định đó, giá trị tăng thêm của dashboard có thể khác với dự đoán ban đầu.

Không cộng trùng giá trị. Nếu hai giải pháp cùng tiết kiệm một thao tác trên cùng tập phiếu, không cộng cả hai khoản tiết kiệm như thể độc lập. Ghi rõ phạm vi, cơ chế và giả định về hành vi sử dụng.

### 3.2. Rủi ro: điều gì có thể làm mất kết quả hoặc gây tác động sai?

Phân biệt:

1. **Điều kiện đã rõ:** ví dụ thiếu chứng từ phải trả bổ sung trước chọn cấp. Đây không phải giả thuyết để thử xem bỏ qua có được không.
2. **Rủi ro đã nhận diện:** ví dụ nguồn trạng thái có thể chậm cập nhật; nếu dùng dữ liệu cũ có thể định tuyến sai.
3. **Bất định:** ví dụ chưa biết trường dữ liệu có nghĩa đã xác minh hay chỉ có tệp. Cần học trước khi dựa vào nó.

Một hạng mục giảm rủi ro có thể là xác minh nguồn, làm thử kỹ thuật có mục tiêu, sửa lỗi, thêm đối soát hoặc đổi phạm vi. Nó cần nêu rủi ro nào, bằng chứng nào và quyết định nào sẽ thay đổi. Không đặt tên “spike” rồi nghiên cứu mở không có điểm dừng.

Đánh giá rủi ro đề xuất nên ghi hệ quả, khả năng hoặc mức chưa biết, phạm vi ảnh hưởng, khả năng phát hiện/khôi phục và căn cứ. Có thể dùng mô tả định tính khi chưa có xác suất đáng tin. Không tự nhân vài mức số rồi gọi là giá trị thiệt hại bằng tiền.

### 3.3. Phụ thuộc: điều gì cần có để đạt kết quả của hạng mục?

Một phụ thuộc có ý nghĩa khi thiếu nó thì không thể thực hiện hoặc sử dụng kết quả như dự kiến. Ví dụ cần danh mục và người xác minh trước khi kết luận đủ chứng từ; cần mã và mốc trước khi đối soát đúng báo cáo.

Các loại thường gặp:

| Loại | Ví dụ giả lập | Cách kiểm tra |
|---|---|---|
| Nghiệp vụ | ý nghĩa đủ chứng từ, quy tắc xử lý gửi lại | nguồn, người xác nhận và tình huống cụ thể |
| Dữ liệu | nguồn tiền, trạng thái xác minh, định danh | hợp đồng, mẫu, chất lượng và ngoại lệ |
| Kỹ thuật | dịch vụ, adapter, môi trường hoặc cơ chế ghi log | thử thực thi, phiên bản và giao diện |
| Tổ chức/vận hành | người nhận việc, lịch, công suất hỗ trợ | phân công và bằng chứng sẵn sàng |
| Bên ngoài | bên nguồn thay hợp đồng, cung cấp bằng chứng | người chịu trách nhiệm, mốc có căn cứ và phương án nếu trễ |
| Đo lường | mốc gốc trước khi đánh giá thay đổi | định nghĩa, dữ liệu và khả năng đối soát |

Đừng đánh dấu mọi liên quan là phụ thuộc cứng. Dashboard nâng cao có thể liên quan đến pilot nhưng chưa chặn pilot nếu báo cáo tối thiểu đã đủ. Ngược lại, dữ liệu hàng đợi có thể chặn chính câu hỏi đo chờ. BA cần giải thích mối liên hệ với kết quả.

## 4. Tình huống phiếu và ranh giới không được chấm điểm bù

### 4.1. Dữ kiện bắt buộc

Dữ liệu giả lập dùng trong bài:

1. Trước tiên, số tiền phải là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn tiền lẻ để đi tiếp. Cấp duyệt khác cá nhân được giao, phê duyệt cuối cùng hoặc thanh toán.

Bài đề xuất trạng thái chứng từ chưa rõ thì xác minh, chưa chọn cấp; cách này cần được người sở hữu xác nhận khi dùng thật. `FULL` trong các ví dụ nghĩa là đã xác minh đủ theo danh mục áp dụng, không chỉ có tệp. Không tự ánh xạ lỗi nguồn hoặc `null` thành đủ/thiếu mà thiếu hợp đồng.

### 4.2. Phân biệt điều kiện sử dụng và ứng viên cải tiến

| Nhóm | Ví dụ | Cách xử lý khi sắp backlog |
|---|---|---|
| Điều kiện bắt buộc của luồng được sử dụng | tiền → chứng từ → cấp đúng, người nhận việc và quyền phù hợp | phải bảo toàn trong phạm vi; nếu chưa có thì chưa dùng phần phụ thuộc hoặc chọn phương án thay thế phù hợp |
| Khả năng quan sát bắt buộc theo mục tiêu | cấp lần đầu, hàng đợi, bắt đầu xử lý và trạng thái để đo | đưa vào lát nếu cần đánh giá chờ/sai cấp; có thể dùng báo cáo tối thiểu |
| Ứng viên tăng giá trị | dashboard nâng cao, nhắc bổ sung, thêm đơn vị/kênh | so kết quả tăng thêm, rủi ro, phụ thuộc, công sức và bằng chứng |
| Công việc học | xác minh nghĩa trạng thái, thử hợp đồng API | chọn theo quyết định bị chặn và tác động của bất định, giới hạn phạm vi học |

Một tính năng giá trị cao không bù cho việc bỏ kiểm tra tiền. “Bắt buộc” cũng cần gắn với nguồn và phạm vi, không phải nhãn mọi bên tự gắn để vượt nhau. Nếu một điều kiện chỉ cần khi mở API, chưa chắc phải xây ngay khi MVP thực sự chỉ có biểu mẫu và API chưa nhận hồ sơ trong phạm vi mới.

Nếu API vẫn là đường nhận phiếu đang dùng cho phạm vi này, không thể ghi “API để sau” để bỏ điều kiện. Cần rõ kênh nào xử lý bằng cơ chế nào, ai chịu trách nhiệm, làm sao tránh đường bỏ qua và hồ sơ mất/trùng.

### 4.3. Lát theo hành trình thay vì các bản thiếu điều kiện

Một lát đề xuất: một đơn vị A, một loại phiếu, một danh mục đã rõ, biểu mẫu; kiểm tra tiền, xác minh chứng từ, trả bổ sung/gửi lại, chọn cấp, có người nhận và log tối thiểu. Có thể có công việc thủ công nếu đã xác nhận trách nhiệm, công suất, quyền và ghi vết.

Không đưa vào sử dụng bản chỉ chọn cấp rồi hẹn sprint sau kiểm tra tiền/chứng từ. Có thể xây các task theo thứ tự kỹ thuật thích hợp, nhưng phần dùng thật cần hành trình đủ điều kiện. Độ nhỏ của lát đến từ giảm chiều rộng loại/đơn vị/kênh, không từ bỏ quy tắc đối với phiếu được nhận.

BPMN có thể giúp nhìn người, luồng bổ sung và bàn giao; DMN/bảng quyết định giúp làm rõ điều kiện cấp. Mô hình là đầu vào cho trao đổi và kiểm chứng, chưa tự đảm bảo các kênh và tác vụ thật thực hiện đúng.

## 5. Chuẩn bị hạng mục để so sánh có nghĩa

### 5.1. Thẻ backlog đề xuất

Không cần mọi item có cùng độ chi tiết. Những item gần quyết định đầu tư cần đủ rõ hơn để không xếp thứ tự trên các tên gọi mơ hồ.

```text
itemId và kết quả cần đạt:
Người dùng/nhóm chịu tác động, vấn đề và nguồn:
Phạm vi, phần loại trừ và hành trình liên quan:
Giá trị tăng thêm, cơ chế và cách quan sát:
Điều kiện bắt buộc áp dụng, nguồn/phiên bản:
Rủi ro hoặc bất định và bằng chứng:
Phụ thuộc: cứng/mềm, nội bộ/bên ngoài, AND/OR:
Ước lượng công sức/kích thước, phạm vi và mức chắc chắn:
Thời hạn hoặc chi phí trì hoãn nếu có căn cứ:
Lựa chọn thay thế / cách chia nhỏ:
Điều kiện kiểm tra kết quả và dữ liệu cần giữ:
Người cung cấp dữ kiện, xác nhận và quyết định:
Lý do thứ tự, giả định và thời điểm/sự kiện xem lại:
```

Phần “AND/OR” có nghĩa: phải đủ tất cả điều kiện hay có các phương án thay thế. Ví dụ có thể cần nguồn đã xác minh **hoặc** bước người xác minh phù hợp; không tự coi phải xây cả hai trước mọi phiên bản.

### 5.2. Làm rõ trước khi gắn điểm

Một item “Tối ưu phê duyệt” quá rộng để so với “nhắc bổ sung”. Cần biết nó thay đổi điều gì, phạm vi, điều kiện và mức công việc. Một việc giảm chờ do thiếu người duyệt khác việc giảm lỗi chọn cấp do dữ kiện sai; gộp cả hai làm khó đánh giá cơ chế giá trị.

Nếu item quá lớn, chia theo kết quả hoặc phép học có thể kiểm tra. Nếu chưa biết nguồn dữ liệu, có thể tách một việc xác minh có câu hỏi và đầu ra quyết định rõ. Không tách task theo cách làm mất điều kiện sử dụng của hành trình cuối.

Nếu chưa có ước lượng đáng tin, ghi khoảng hoặc mức chưa biết, làm rõ phần ảnh hưởng lớn nhất. Không ép người xây cho một con số chính xác chỉ để bảng tính xếp hạng đẹp.
## 6. Một trình tự sắp xếp backlog có thể giải thích

### 6.1. Bắt đầu từ mục tiêu và phạm vi quyết định

Quy trình đề xuất:

```text
Mục tiêu/kết quả và phạm vi
→ điều kiện bắt buộc, nguồn và phần đang vi phạm
→ giá trị tăng thêm, rủi ro và bất định
→ phụ thuộc, lựa chọn thay thế, năng lực
→ chia nhỏ hoặc làm rõ nơi cần
→ so các ứng viên phù hợp
→ đề xuất thứ tự và lý do
→ quyết định, phản hồi và xem lại
```

Ví dụ mục tiêu giả lập: “Tại A, loại phiếu qua biểu mẫu được tiếp nhận đúng, tới đúng cấp khi đủ điều kiện và có dữ liệu đo chờ/sai cấp”. Một tính năng mở loại phiếu khác có thể hữu ích nhưng không trực tiếp hoàn thành mục tiêu này. Cần nói rõ đó là đánh đổi hoặc mục tiêu khác, không chỉ so điểm tên tính năng.

### 6.2. Xử lý điều kiện bắt buộc theo phần sử dụng

Hỏi các điều kiện cần cho lát dự định dùng đã có chưa. Nếu chưa, có thể:

- đưa công việc cần thiết vào lát;
- dùng phương án thay thế có trách nhiệm và đủ chất lượng;
- thu hẹp phạm vi mà không bỏ điều kiện của phần vẫn nhận;
- chưa đưa phần phụ thuộc vào sử dụng trong khi làm rõ.

Không đồng nghĩa phải xây trước mọi điều kiện có thể xuất hiện ở tương lai. Điều kiện và phạm vi đi cùng nhau. Việc sửa một vi phạm đang gây tác động thật còn cần xử lý theo mức ảnh hưởng và trách nhiệm vận hành; không chỉ xếp xuống cạnh tính năng trang trí để chờ điểm.

### 6.3. Chọn nơi giảm bất định có ích

Ưu tiên việc học khi câu trả lời có thể đổi đáng kể lựa chọn, công sức hoặc tính khả thi. Đề xuất nêu:

- quyết định nào đang bị chặn;
- nếu đoán sai sẽ ảnh hưởng gì;
- cách học nào nhỏ nhất phù hợp;
- bằng chứng và giới hạn;
- điểm dừng hoặc điều kiện phải xem lại.

Ví dụ xác minh nghĩa `FULL` có thể chặn toàn luồng, trong khi nghiên cứu hệ biểu đồ tương lai chưa chặn mục tiêu hiện tại. Nhưng nếu nghĩa đã được chứng minh rõ, không lặp lại nghiên cứu chỉ vì nó từng quan trọng. Cập nhật trạng thái tri thức cùng bằng chứng.

### 6.4. So ứng viên và chọn thứ tự khả thi

Với các ứng viên đã rõ và phù hợp, xem giá trị tăng thêm, tính cấp bách có căn cứ, mức giảm rủi ro, công sức, khả năng chia nhỏ và điều kiện sẵn sàng. Có thể dùng bảng định tính hoặc công thức đơn giản đã thỏa thuận. Kết quả là đầu vào trao đổi, không phải quyền tự động thay quyết định.

Một item giá trị cao nhưng bị chặn vẫn có thể ở gần đầu backlog để làm rõ ưu tiên và phụ thuộc. Ghi trạng thái bị chặn và việc giải chặn. Không đánh dấu nó sẵn sàng hoặc âm thầm bỏ qua mãi. Nhóm có thể chọn việc khả thi khác trong khi xử lý phụ thuộc, với lý do rõ.

Thứ tự cũng phải xét khả năng hoàn thành kết quả, không chỉ làm nhiều việc bận rộn. Mở quá nhiều item cùng phụ thuộc một người xác minh có thể tăng công việc dở dang mà chưa tạo thêm hành trình dùng được.

### 6.5. Ghi lý do và điều kiện xem lại

Một dòng lý do tốt có thể là:

> “Đưa việc xác minh nguồn trạng thái lên trước quyết định xây lát phiếu vì chưa biết trường hiện tại có nghĩa đã xác minh. Câu trả lời quyết định lựa chọn nguồn hoặc bước thủ công. Sau khi rõ, cập nhật ước lượng và thứ tự các item phụ thuộc.”

Một dòng “ưu tiên 1 vì stakeholder yêu cầu” chưa thể hiện cơ chế giá trị, điều kiện hoặc đánh đổi. Nếu thực sự có mệnh lệnh/quyền quyết định, ghi nguồn đó và tác động dự kiến, không tạo điểm để che lý do.

## 7. Dùng điểm số và công sức mà không tạo độ chính xác giả

### 7.1. Chấm điểm là một mô hình lựa chọn

Trước khi dùng công thức, thống nhất:

- mục tiêu và tập ứng viên đang so;
- các tiêu chí có nghĩa gì, thang điểm có neo bằng ví dụ nào;
- yếu tố nào là điều kiện loại trừ thay vì tiêu chí được bù;
- công sức tính trong cùng phạm vi và cùng đơn vị nào;
- dữ kiện, giả định và mức chắc chắn của mỗi đầu vào;
- cách xử lý kết quả gần nhau hoặc thay đổi theo ước lượng.

Không trộn doanh thu đồng/năm, số người và mức cảm tính trực tiếp vào một tổng số mà không có mô hình chuyển đổi được giải thích. Không so story points của hai nhóm như cùng một đơn vị năng suất. Không biến điểm “chưa rõ” thành 0 rồi kết luận item không có giá trị.

### 7.2. Ví dụ giả lập với hai cải tiến tùy chọn

Giả sử lát phiếu bắt buộc đã có đường báo cáo tối thiểu hoạt động; mục tiêu tiếp theo là hỗ trợ người dùng và điều phối. Hai ứng viên tùy chọn đã được xác nhận không chặn điều kiện sử dụng hiện tại:

- `O1`: nhắc người nộp bổ sung theo trạng thái đã rõ, chưa tự động quyết định đủ.
- `O2`: dashboard tương tác trên dữ liệu gốc đã có, có khả năng mở rộng cách xem.

Đề xuất học tập dùng điểm tổng `S = V + U + R`, trong đó `V` là lợi ích tăng thêm, `U` là tính cấp bách có căn cứ và `R` là mức giảm rủi ro vận hành còn lại; mỗi tiêu chí 0–3 với mô tả được nhóm thống nhất. Đây là thang **đề xuất**, không là phương pháp bắt buộc hay phép tính tiền. Nó chỉ áp dụng cho hai ứng viên tùy chọn trong ví dụ, không dùng để bù quy tắc bắt buộc.

Một bộ điểm/công sức **hoàn toàn giả lập**:

| Ứng viên | V | U | R | S | Công sức tương đương giả định | S/công sức trung tâm |
|---|---:|---:|---:|---:|---|---:|
| O1 | 3 | 2 | 1 | 6 | khoảng 2–4 ngày-người, trung tâm 3 | 2.0 |
| O2 | 2 | 1 | 1 | 4 | khoảng 4–6 ngày-người, trung tâm 5 | 0.8 |

Với đúng giả định này, O1 là ứng viên đáng xem xét trước. Khoảng tỷ số tương ứng là O1 từ `6/4=1.5` tới `6/2=3.0`; O2 từ `4/6≈0.67` tới `4/4=1.0`. Khoảng đó giúp thấy ảnh hưởng của công sức trong mô hình, chưa chứng minh lợi ích thực hoặc ngày hoàn thành.

Các điểm vẫn phải có căn cứ. Nếu chưa biết nhắc có gây phiền hoặc có giúp bổ sung đúng không, ghi giả thuyết và chọn thử phù hợp. Ngày-người là công sức giả định, không tự bằng ngày lịch: phụ thuộc, người sẵn có và thời gian chờ có thể khác. Không suy từ tỷ số ra năng suất chắc chắn.

Nếu phát hiện dữ liệu gốc chưa đủ để báo cáo chờ, điều kiện đầu ví dụ không còn đúng. Cần tách công việc dữ liệu bắt buộc khỏi phần trình bày tùy chọn và xét lại thứ tự; không giữ điểm cũ để bảo vệ quyết định.

### 7.3. Kiểm tra độ nhạy và tránh bù trừ sai

Khi hai item gần điểm nhau, hỏi đầu vào nào có thể đổi thứ tự. Nếu đổi một giả định nhỏ là kết quả đảo, có thể chọn làm rõ phần đó, thử lát nhỏ, hoặc đưa quyết định về mục tiêu/phụ thuộc có ý nghĩa hơn. Không thêm chữ số thập phân để tạo cảm giác chắc chắn.

Cũng cần xem trùng lặp: “giảm chờ”, “tăng năng suất” và “giảm công sức” có thể mô tả cùng một lợi ích. Nếu chấm cả ba mà không tách cơ chế, một item được nhân lợi ích nhiều lần.

Các điều kiện tiền/chứng từ/ngưỡng không nằm trong một điểm chất lượng có thể bị lợi ích khác bù. Tương tự, hồ sơ nhà cung cấp chưa chứng minh đủ điều kiện phải bị loại trước chấm theo tình huống riêng tại mục 11. Điểm cao không biến một ứng viên không đủ điều kiện thành đủ.

## 8. Phân tích phụ thuộc để có thứ tự thực hiện khả thi

### 8.1. Viết phụ thuộc thành một mệnh đề có thể kiểm tra

Thay “B phụ thuộc A”, ghi rõ:

> “Để đưa kết quả B vào sử dụng trong phạm vi X, cần đầu ra Y của A, được xác nhận bằng Z. Có/không có phương án thay thế. Nếu A trễ, lựa chọn là …”

Ví dụ: để định tuyến phiếu theo chứng từ qua API, cần dữ kiện xác minh đủ nghĩa hoặc một bước người xác minh phù hợp. Cần chứng minh nghĩa trạng thái, trách nhiệm và luồng lỗi. Không nhất thiết phải xây một dịch vụ mới nếu nguồn hiện tại đã đủ và có bằng chứng.

Phân biệt phụ thuộc của **việc xây** và của **việc sử dụng**. Có thể lập trình một thành phần bằng dữ liệu mô phỏng trong lúc nguồn thật chưa xong. Điều đó không giải quyết điều kiện tích hợp/sử dụng của hành trình.

### 8.2. Sơ đồ phụ thuộc giả lập

Sơ đồ dưới biểu diễn điều kiện của kế hoạch đề xuất, không phải BPMN hay thứ tự chạy từng phiếu:

```mermaid
flowchart LR
    A[Q1: Xác nhận nghĩa chứng từ và nguồn] --> B[Chọn phương án nguồn hoặc xác minh thủ công]
    B --> C[S1: Lát biểu mẫu hoàn chỉnh tại A]
    D[M1: Định nghĩa mốc, tập đo và khóa] --> C
    C --> E[O1: Nhắc bổ sung theo trạng thái]
    C --> F[O2: Dashboard nâng cao]
    C --> G[S2: Mở đơn vị B]
    H[Xác nhận khác biệt và năng lực của B] --> G
    C --> I[S3: Mở kênh API trong kế hoạch này]
    J[Hợp đồng API, gửi lại và trách nhiệm nguồn] --> I
```

Các mũi tên tới một ô là điều kiện cần cùng có trong phương án này. “Nguồn hoặc xác minh thủ công” là lựa chọn OR cần được quyết định, không tự phải làm cả hai. Việc S3 đi sau S1 là phương án triển khai giả lập, không quy luật mọi dự án. Nếu API là kênh bắt buộc ngay từ mục tiêu đầu, cần đổi lát và phụ thuộc tương ứng.

Dashboard cần dữ liệu đúng; nếu dữ liệu có sẵn ngoài S1, kiểm tra có thể dùng nguồn đó thay vì giữ một mũi tên không còn cần. Một sơ đồ chỉ có ích khi phản ánh quan hệ đã được xác minh, không khi trở thành lý do giữ kế hoạch cũ.

### 8.3. Phụ thuộc cứng, mềm và do thiết kế tạo ra

| Tình huống | Cách xử lý đề xuất |
|---|---|
| Điều kiện cứng trong phạm vi | giữ và bố trí giải quyết; chưa dùng phần phụ thuộc nếu chưa đạt |
| Thứ tự thuận tiện nhưng có thể đổi | ghi lý do, chi phí đổi và cân nhắc khi cần |
| Phụ thuộc do một lựa chọn thiết kế | xem có lát, hợp đồng hoặc phương án khác giảm phụ thuộc không |
| Phụ thuộc bên ngoài chưa có mốc đáng tin | ghi bất định, người theo dõi, lựa chọn nếu trễ; không tạo ngày chắc chắn giả |
| Phụ thuộc chỉ vì “luôn làm vậy” | yêu cầu mô tả đầu ra cần thiết và kiểm chứng lại |

Không bỏ một phụ thuộc bắt buộc chỉ vì nó bất tiện. Nhưng cũng không chấp nhận mọi phát biểu phụ thuộc mà thiếu bằng chứng. Một bước thủ công có thể giảm chờ tích hợp cho phạm vi nhỏ nếu thực sự phù hợp; nó chuyển một phần phụ thuộc sang người/công suất/kiểm soát, không làm chúng biến mất.

### 8.4. Chu trình phụ thuộc và cách chia lại

Nếu nhóm ghi A phải xong B, B lại phải xong A, trước hết kiểm tra đang nói về toàn bộ hạng mục hay một phần đầu ra. Có thể hợp đồng cần được thống nhất cùng nhau, sau đó hai bên xây bằng giao diện đã thỏa thuận và tích hợp dần.

Đề xuất xử lý:

1. Chỉ rõ đầu ra tối thiểu mỗi bên thật sự cần.
2. Tách quyết định/hợp đồng chung khỏi phần triển khai.
3. Chọn lát tích hợp nhỏ có kết quả kiểm tra được.
4. Giữ điều kiện chất lượng và trách nhiệm cho phần dùng thật.

Dữ liệu giả hoặc mock giúp xây/thử một phần, chưa chứng minh nguồn thật. Không xóa vòng phụ thuộc trên sơ đồ mà bỏ việc kiểm tra tích hợp.

### 8.5. Thứ tự thỏa phụ thuộc chưa phải thứ tự tối ưu

Một danh sách trong đó điều kiện đứng trước hạng mục phụ thuộc chỉ chứng minh quan hệ thứ tự được tôn trọng. Nó chưa cho biết giá trị, rủi ro, năng lực hoặc thời gian chờ đã được chọn tốt nhất.

Có thể có nhiều thứ tự khả thi. Nhóm cần so chúng với mục tiêu: làm rõ bất định nào sớm, tạo lát dùng được nào, giảm công việc dở dang và tiếp nhận được bằng năng lực nào. Hạng mục nền tảng chưa có người dùng trực tiếp vẫn có thể quan trọng vì mở khả năng cho lát giá trị; cần nêu rõ lát nào và vì sao cần ngay.
## 9. Thực hành sắp một backlog giả lập

### 9.1. Dữ liệu đầu vào và giả định

Giả lập mục tiêu trước mắt là lát phiếu tại đơn vị A qua biểu mẫu, một loại phiếu và danh mục chứng từ được xác nhận. Mục tiêu không bao gồm mở đồng thời mọi kênh/đơn vị. Các kênh hiện hành ngoài phạm vi mới vẫn cần luồng xử lý có trách nhiệm; bài không giả định được bỏ mặc chúng.

Chưa có bằng chứng trường chứng từ hiện tại nghĩa là đã xác minh. Chưa có đường cơ sở và định nghĩa mốc chung. Nhu cầu B/API có được nêu, nhưng chưa đủ dữ kiện để kết luận thứ tự giữa chúng. Các điều này đều là giả định bổ sung để luyện sắp backlog.

| ID | Hạng mục và kết quả | Giá trị/rủi ro | Phụ thuộc và điểm cần làm rõ |
|---|---|---|---|
| Q1 | Xác minh nghĩa chứng từ, nguồn và người chịu trách nhiệm | tránh chọn cấp từ dữ kiện sai; chọn phương án khả thi | cần nghiệp vụ và bên nguồn; đầu ra là kết luận có bằng chứng, không nhất thiết code |
| M1 | Định nghĩa mốc chờ, tập sai cấp và khóa đối soát; thu đường cơ sở nếu có nguồn phù hợp | tránh xây luồng rồi không thể đánh giá | cần vận hành/dữ liệu và kiểm tra nguồn; không tự coi dữ liệu cũ đủ |
| S1 | Lát biểu mẫu tại A hoàn chỉnh theo tiền → chứng từ → cấp, bổ sung, người nhận việc và log | tạo hành trình dùng được trong phạm vi | phụ thuộc Q1, M1 và điều kiện vận hành; gồm các task cần thiết, không là một màn hình riêng |
| O1 | Nhắc bổ sung theo trạng thái đã rõ | giả thuyết giảm bỏ quên/hỗ trợ | cần trạng thái và định danh; có thể thử thông báo trước; chưa tự chứng minh giảm chờ |
| O2 | Dashboard tương tác nâng cao | hỗ trợ xem/điều phối nếu có nhu cầu tăng thêm | cần dữ liệu đúng; báo cáo tối thiểu đã thuộc S1 |
| S2 | Thêm đơn vị B | phục vụ nhóm mới nếu nhu cầu và giá trị được xác minh | xác minh danh mục, vai trò, hỗ trợ và công suất B; không mặc định giống A |
| S3 | Thêm API cho phạm vi đã chọn | phục vụ kênh tích hợp | cần hợp đồng, định danh/gửi lại, lỗi, nguồn chứng từ và đối soát xuyên kênh |
| O3 | Thêm loại phiếu khác | mở rộng kết quả cho nhu cầu mới | cần danh mục/quy tắc/ngoại lệ và năng lực tương ứng |

### 9.2. Một thứ tự đề xuất có điều kiện

Một phương án hợp lý với giả định hiện tại:

1. Đưa Q1 và M1 lên đầu để làm rõ các điều kiện của S1; có thể thực hiện song hành phần độc lập, tránh đợi nhau không cần thiết.
2. Làm S1 thành lát hoàn chỉnh có kết quả và bằng chứng. Trong lúc xây, các phát hiện mới cập nhật lại Q1/M1 và ca, không bị đẩy sang một nơi không liên quan.
3. Sau bằng chứng từ S1, xem O1 so với O2 và các bước mở rộng. Nếu giữ đúng giả định điểm/công sức ở mục 7, O1 là ứng viên xem trước O2, chưa phải cam kết ngày hoặc kết quả.
4. Làm rõ giá trị, khác biệt và phụ thuộc của S2/S3 trước khi quyết định thứ tự đầu tư. Có thể đặt chúng trong backlog cùng nhãn cần làm rõ; không tạo thứ tự chắc chắn giả.
5. O3 được xem theo mục tiêu và dữ kiện mới, không tự làm chỉ vì tên “giai đoạn sau”.

Đây là phương án đề xuất, không đáp án duy nhất. Nếu nhu cầu API là điều kiện cốt lõi của kết quả đầu, S1 phải đổi phạm vi chứ không giữ bảng này. Nếu ở A đã có đủ nguồn và định nghĩa mốc, Q1/M1 có thể là xác minh ngắn thay vì dự án lớn. Nếu một lỗi thật đang gây tác động, thứ tự cũng cần xét xử lý phần ảnh hưởng ngay theo quyền.

### 9.3. Những thứ tự trông gọn nhưng không giải quyết mục tiêu

- “O2 trước vì nhìn thấy được, log để sau”: mất khả năng đo nếu dữ liệu chưa giữ từ đầu; dashboard không tạo lại lịch sử chưa từng ghi.
- “Chọn cấp trước, tiền/chứng từ ở đợt sau”: bỏ điều kiện của phiếu được dùng thật.
- “S3 trước vì số người dùng lớn nhất”: chưa xét nguồn, gửi lại, rủi ro và phạm vi; số người chưa đủ chứng minh giá trị tăng thêm.
- “Q1 phải nghiên cứu mọi loại chứng từ tương lai”: mở rộng việc học quá mức cần cho S1.
- “Tất cả làm song song để nhanh”: có thể tăng công việc dở dang, tranh người và chưa hoàn tất lát nào.

Một thứ tự tốt đi kèm lý do, trạng thái sẵn sàng, phụ thuộc, người nhận và điều kiện xem lại. Nó không cần giả định mọi việc đã được ước lượng chính xác ngay từ đầu.

## 10. Dùng phản hồi để cập nhật thứ tự

### 10.1. Ba mức phản hồi khác nhau

| Phản hồi | Ví dụ | Tác động đề xuất |
|---|---|---|
| Vi phạm chuẩn đã rõ | đúng 20 triệu và đủ chứng từ bị đưa trưởng bộ phận | xử lý lỗi, đối soát phần ảnh hưởng và kiểm tra lại; không chỉ chờ điểm tính năng |
| Thiếu bằng chứng hoặc dữ liệu | không giữ được cấp lần đầu | bổ sung khả năng quan sát/đối soát; chưa khẳng định tỷ lệ toàn tập |
| Nhu cầu/cơ hội mới | muốn thêm bộ lọc dashboard | so giá trị tăng thêm, phạm vi và công sức với các ứng viên khác |

Không gọi mọi thứ là lỗi, cũng không đổi lỗi so với chuẩn thành “yêu cầu mới” để đẩy trách nhiệm. Giữ dữ kiện, phiên bản và chuẩn áp dụng để phân loại.

### 10.2. Chờ, sai cấp và log thiếu trong quyết định backlog

Định nghĩa đề xuất:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi hàng đợi mở = mốc báo cáo − vào hàng đợi cấp duyệt
Sai cấp lần đầu = phiếu hợp lệ/đủ chứng từ chọn sai cấp lần đầu
                 / phiếu hợp lệ/đủ chứng từ đã định tuyến lần đầu
```

Hàng đợi cấp duyệt bắt đầu sau khi đủ điều kiện tiền/chứng từ. Bắt đầu xử lý khác phê duyệt xong. Nếu đo chờ bổ sung/tiếp nhận, cần chỉ số riêng có mốc rõ.

Ví dụ chờ **độc lập và giả lập**, cùng ngày/múi giờ: W1 vào 08:00, bắt đầu 08:30 nên chờ đã kết thúc 30 phút. W2 vào 08:10, xác nhận vẫn chờ tại 11:00 nên tuổi mở 170 phút; chờ đã kết thúc chưa có. Không ghi W2 bằng 0 hoặc trộn 170 vào trung bình các ca đã bắt đầu. Nếu cả mốc và trạng thái đều thiếu, ghi chưa rõ, không tự gọi còn mở.

Một tập phiếu khác **hoàn toàn giả lập**:

| Nhóm trong 100 phiếu duy nhất tại lần tiếp nhận đang xét | Số phiếu | Bằng chứng giả lập |
|---|---:|---|
| Sai tiền | 10 | bị chặn trước cấp |
| Tiền hợp lệ thiếu chứng từ | 20 | trả bổ sung trước cấp |
| Hợp lệ đủ chứng từ | 70 | 68 có log cấp lần đầu, 2 thiếu log |
| Trong 68 đủ log | — | 67 đúng, 1 sai cấp |

Sai cấp **quan sát được** là `1/68 × 100% ≈ 1.47%`. Độ bao phủ log là `68/70 × 100% ≈ 97.14%`. Chưa biết tỷ lệ toàn bộ 70; không dùng `1/70` như hai phiếu thiếu log đều đúng. Cũng không chia lỗi này cho 100. Sai tiền/thiếu chứng từ vẫn được chọn cấp là vi phạm tiếp nhận riêng nếu có; không giấu khỏi báo cáo vì chúng ngoài mẫu số đủ điều kiện.

Nếu mẫu số không có phiếu, ghi chưa có dữ liệu phù hợp, không phải 0%. Sửa cấp sau không xóa cấp lần đầu; đổi cấp vì dữ kiện nghiệp vụ thay đổi cần được phân biệt với sai trên cùng dữ kiện bằng lịch sử.

### 10.3. Chuyển phản hồi thành công việc cụ thể

Với tập giả lập trên, đề xuất:

- xác minh ca sai: dữ kiện, phiên bản, kênh, cấp/tác vụ thực tế, nguyên nhân và phạm vi ảnh hưởng;
- đối soát hai phiếu thiếu log, xác định trạng thái/cấp thực và lý do dữ liệu thiếu;
- sửa phần cần thiết, bổ sung ca và kiểm tra lại phần bị ảnh hưởng;
- xem điều kiện mở rộng sau bằng chứng, không tự coi tỷ lệ nhỏ là được phép vi phạm;
- xử lý hồ sơ đang mở theo trách nhiệm/quyền vận hành, không suy ra phải tự động tắt hoặc tiếp tục mọi thứ.

Các việc này có thể đổi thứ tự trước O1/O2 hoặc S2/S3. Cần chỉ rõ phần lỗi và sự liên quan; không tự trì hoãn vô hạn mọi việc không ảnh hưởng. Nếu nguồn lỗi chưa rõ, việc học có mục tiêu có thể là bước đầu, nhưng không dùng nó thay hành động cần thiết đối với tác động đang xảy ra.

Một hàm chọn cấp PASS chưa chứng minh toàn luồng đúng. Ngược lại, chưa được đổ lỗi cho bảng ngưỡng khi chưa có bằng chứng. Thứ tự backlog cần bám vào việc sửa kết quả người dùng nhận được.

### 10.4. Đổi thứ tự có kiểm soát và thông tin cho bên liên quan

Bản ghi thay đổi đề xuất:

```text
Thời điểm/phiên bản:
Bằng chứng mới, nguồn và giới hạn:
Hạng mục lên/xuống/đổi phạm vi hoặc bị loại:
Lý do theo mục tiêu, điều kiện, rủi ro và phụ thuộc:
Ảnh hưởng tới công việc đang làm và dự báo:
Người quyết định trong quyền và bên cần biết:
Hành động tiếp theo, người nhận và điểm xem lại:
```

Trong Scrum, học thêm có thể dẫn tới làm rõ và thương lượng phạm vi với Product Owner, trong khi giữ Sprint Goal và chất lượng. Thứ tự Product Backlog không phải lý do để tự đưa mọi item mới vào công việc đang chạy. Xem [Scrum Guide 2020 — The Sprint](https://scrumguides.org/scrum-guide.html#the-sprint).

Dự báo ngày cần cập nhật theo phạm vi và phụ thuộc thực, không giữ một lịch cũ rồi âm thầm bỏ việc bắt buộc. Nếu có hạn thực sự, ghi nguồn và tác động của trì hoãn; chọn lại phạm vi/nguồn lực trong quyền phù hợp, không làm thấp chuẩn của phiếu vẫn được nhận.

## 11. Áp dụng cách sắp xếp vào bốn tình huống độc lập

Các tình huống sau độc lập với nhau và với các tập phiếu. Các mã, cơ chế và phương án chia nhỏ bổ sung là giả lập/đề xuất; không ghép dữ liệu hoặc dùng điểm một bài làm kết quả bài khác.

### 11.1. Hoàn tiền: chống gửi trùng là điều kiện của kênh có gửi lại

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000` đồng; yêu cầu thứ hai gửi trùng. Kết quả mong đợi là đã hoàn `500000`, còn lại `400000` đồng. Lần gửi lại không tạo ý định hoàn thứ ba.

Nếu phạm vi nhận gửi lại, item nhận diện cùng yêu cầu/kết quả không phải cải tiến tùy chọn được đẩy xuống chỉ vì dashboard điểm cao hơn. Cần làm rõ khóa gắn với ý định, trạng thái chưa rõ, thời gian/phạm vi lưu và cách xử lý cùng khóa khác nội dung. Cùng số tiền chưa đủ chứng minh cùng một yêu cầu.

Một lát nhỏ có thể giới hạn một kênh/đơn vị tiền; vẫn phải kiểm tra lần đầu, gửi lại và tác động thực thi. Nếu đồng thời thuộc phạm vi thì xét cạnh tranh xử lý. Có thể tách việc học hợp đồng trước nếu chưa rõ, nhưng không phát hành một đường hoàn thêm ngoài ý định. Đây là phân tích học tập, không thực hiện hoàn tiền thật.

### 11.2. Fit-Gap: chỉ hai phương án CRM

Bài Fit-Gap có **hai phương án CRM**, có thể đặt tên giả lập `CRM-A`, `CRM-B`. Backlog phân tích có thể gồm làm rõ cùng tập nhu cầu, chuẩn đánh giá, thu bằng chứng và kiểm chứng các khoảng trống có tác động lớn tới lựa chọn.

Không bắt buộc đánh giá mọi chi tiết tương lai trước quyết định tiếp theo. Có thể chọn hành trình/tích hợp quan trọng cho câu hỏi đang xét, ghi giới hạn. Nhưng không chọn vài chức năng thuận lợi rồi kết luận phù hợp toàn bộ CRM. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; ưu tiên việc thu bằng chứng có thể đổi lựa chọn.

Hai phương án CRM không phải ba hồ sơ nhà cung cấp ở ca dưới.

### 11.3. Nhà cung cấp: ba hồ sơ riêng, điều kiện trước chấm

Có **ba hồ sơ độc lập với bài Fit-Gap**. Phải loại bên chưa chứng minh đủ điều kiện trước khi chấm điểm.

Giả lập `NCC-1` và `NCC-3` đã chứng minh đạt tập điều kiện bắt buộc; `NCC-2` chưa chứng minh một điều kiện. Theo ràng buộc bài, `NCC-2` bị loại khỏi tập chấm ở lần xét này. Không cho 0 một tiêu chí rồi để giá hoặc điểm khác bù. Chưa có trọng số/điểm nên chưa xếp `NCC-1` và `NCC-3`.

Backlog công cụ/quy trình lựa chọn phải giữ bước xét đủ điều kiện và bằng chứng trước bước tính điểm. Có thể làm phần giao diện tính điểm song hành trong môi trường phát triển, nhưng khi sử dụng không được chấm hồ sơ chưa qua bước lọc. Nếu được phép bổ sung/xét lại, cần điều kiện và lịch sử nhất quán, không tự viết đè kết quả cũ.

Trạng thái chưa chứng minh tại một lần xét không chứng minh nhà cung cấp đó mãi mãi không thể đáp ứng. Ghi đúng lý do và phạm vi kết luận.

### 11.4. API giao hàng: khóa, thứ tự và đối soát là phần của hành trình

Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát bằng mã vận đơn và mã sự kiện. Ví dụ bổ sung giả lập: nguồn xác nhận thứ tự nghiệp vụ cho `WB001` là `E1 → E2 → E3`, trong khi đích nhận:

```text
(WB001, E1), (WB001, E3), (WB001, E3), (WB001, E2)
```

Có bốn lần nhận và ba khóa sự kiện duy nhất theo cặp `(mã vận đơn, mã sự kiện)`. `E3` lặp, `E2` muộn. Thứ tự nghiệp vụ đã được giả định từ nguồn; không suy từ tên mã hoặc thứ tự mạng.

Nếu backlog chỉ xây cập nhật trạng thái rồi để chống trùng/đối soát ở tương lai, hành trình đang nhận các trường hợp này có thể không đủ. Cần xét ngay hợp đồng, ngữ nghĩa, lưu vết nhận, nhận diện trùng, áp dụng trạng thái và trách nhiệm đối soát. Lưu bốn lần nhận phục vụ điều tra có thể đi cùng một tác động cho cùng sự kiện theo thiết kế được xác nhận.

Cùng khóa khác nội dung cần xử lý xung đột theo hợp đồng. Không tự cập nhật lùi trạng thái vì sự kiện cũ đến sau; cách áp dụng phụ thuộc nghĩa sự kiện, đồng thời vẫn xét thông tin cần cho lịch sử.

Sau khi mới nhận `E1, E3, E3`, chưa thấy `E2` chưa đủ gọi thất lạc. Cần nguồn kỳ vọng và thời hạn đối soát đã thỏa thuận để nghi thiếu. Sau cả chuỗi, `E2` đã đến. Mã sự kiện rỗng trong một bản nhận là lỗi dữ liệu khác với sự kiện không đến.

Có thể giảm phạm vi sang một nguồn API để học và dùng trước, nhưng vẫn cần điều kiện của nguồn đó. Thêm nguồn mới làm phát sinh việc xác minh lại hợp đồng, thứ tự, khóa và trách nhiệm; không suy từ một vận đơn rằng mọi nguồn đã được kiểm tra.
## 12. Bài tập thực hành

Làm các đề dưới đây trước khi xem mục 13. Các cấu hình, điểm và số liệu bổ sung tiếp tục là giả lập, không là ngưỡng triển khai hoặc đánh giá bắt buộc ngoài bài học.

### Bài 1 — Phân biệt ưu tiên với điều kiện

Nhóm dự định dùng luồng phiếu thật và đưa ra thứ tự:

1. Dashboard đẹp, vì được 9 điểm giá trị.
2. Bảng chọn cấp theo tiền, được 8 điểm.
3. Kiểm tra chứng từ, được 5 điểm.
4. Kiểm tra tiền nguyên dương, được 3 điểm.
5. Ghi log cấp lần đầu/hàng đợi/bắt đầu xử lý, được 2 điểm, để sau pilot.

Hãy:

- chỉ ra điều gì sai khi lấy điểm để quyết định bản nào được dùng;
- viết lại một lát tối thiểu có thể sử dụng cho một đơn vị/loại phiếu/kênh, giữ đúng quy tắc;
- chọn phần có thể để sau và phần đo lường cần có từ đầu nếu mục tiêu là đánh giá chờ/sai cấp;
- giải thích vì sao lập trình bảng chọn cấp trước không nhất thiết sai, nhưng đưa riêng nó vào dùng thật theo kế hoạch trên lại không đáp ứng đề bài.

### Bài 2 — Thẻ item và phụ thuộc thật

Giả lập hạng mục “Mở API tiếp nhận phiếu”. Nguồn có trường `hasAttachment`, chưa có bằng chứng nó nghĩa đã xác minh đủ. API có thể gửi lại khi chưa nhận phản hồi. Danh mục chứng từ và người nhận việc của đơn vị được chọn chưa được xác nhận đầy đủ.

Viết thẻ item ngắn có kết quả, giá trị, rủi ro, phụ thuộc, phần chưa rõ và bằng chứng cần. Phân biệt phụ thuộc xây với phụ thuộc sử dụng. Nêu ít nhất hai lựa chọn để xử lý thiếu nguồn xác minh mà không tự coi có tệp là đủ.

Nếu có đề xuất mock dữ liệu để làm tiếp, nêu rõ mock giúp gì và chưa chứng minh gì. Nếu thu hẹp kênh/phạm vi, cần nói ai xử lý hồ sơ ngoài phần mới.

### Bài 3 — Chấm điểm và kiểm tra giả định

Dùng riêng hai ứng viên tùy chọn sau, với giả định dữ liệu/báo cáo tối thiểu đã hoạt động và không có điều kiện bắt buộc nào bị bỏ:

| Item | V | U | R | Công sức giả lập |
|---|---:|---:|---:|---|
| O1 nhắc bổ sung | 3 | 2 | 1 | 2–4 ngày-người, trung tâm 3 |
| O2 dashboard nâng cao | 2 | 1 | 1 | 4–6 ngày-người, trung tâm 5 |

Với mô hình đề xuất `S=V+U+R`:

1. Tính tỷ số trung tâm và khoảng tỷ số theo công sức.
2. Nêu kết luận lựa chọn có thể đưa ra và những điều chưa thể kết luận.
3. Nêu ba đầu vào/giả định cần có căn cứ.
4. Nếu phát hiện chưa có mốc vào hàng đợi, giải thích cần tách công việc nào và vì sao không giữ nguyên bảng điểm để lùi nó xuống.

Không dùng thang này để cho phép bỏ tiền/chứng từ/ngưỡng hoặc chấm hồ sơ nhà cung cấp chưa đủ điều kiện.

### Bài 4 — Đề xuất thứ tự có phụ thuộc

Dùng các item giả lập tại mục 9: Q1, M1, S1, O1, O2, S2, S3, O3. Mục tiêu hiện tại là biểu mẫu tại A, một loại phiếu; chưa có bằng chứng nghĩa trạng thái chứng từ và mốc đo. Nhu cầu B/API có được nêu nhưng chưa đủ căn cứ so giá trị giữa chúng.

Hãy:

- đề xuất thứ tự hoặc nhóm công việc, có lý do theo mục tiêu, rủi ro và phụ thuộc;
- nêu phần có thể làm song hành và phần cần đủ điều kiện trước sử dụng;
- viết một quan hệ phụ thuộc theo mẫu “để B dùng được, cần đầu ra Y của A, bằng chứng Z”;
- nêu một phương án OR thay vì bắt buộc xây mọi giải pháp;
- giải thích vì sao chưa cần tạo ngày chắc chắn cho S2/S3 hoặc xếp toàn bộ theo ý thích;
- nêu một dữ kiện mới có thể làm đổi thứ tự hợp lý.

### Bài 5 — Cập nhật backlog từ kết quả có log thiếu

Tập giả lập 100 phiếu duy nhất tại lần tiếp nhận đang xét: 10 sai tiền được chặn, 20 tiền hợp lệ thiếu chứng từ trả bổ sung, 70 hợp lệ đủ chứng từ. Trong 70, có 68 log cấp lần đầu: 67 đúng, 1 sai. Hai phiếu thiếu log chưa xác định cấp thực.

Một ví dụ chờ độc lập, cùng ngày/múi giờ: W1 vào hàng đợi 08:00, bắt đầu 08:30; W2 vào 08:10 và được xác nhận vẫn chờ lúc báo cáo 11:00.

Hãy:

1. Tính tỷ lệ sai cấp quan sát được và độ bao phủ log, nêu mẫu số.
2. Giải thích vì sao chưa báo tỷ lệ toàn 70 và vì sao không chia lỗi này cho 100.
3. Tính đại lượng chờ phù hợp cho W1/W2; giải thích vì sao không lấy trung bình `(30+0)/2`.
4. Đề xuất các item/hành động mới, căn cứ thứ tự so với dashboard nâng cao và bằng chứng để xem lại. Không tự tạo tỷ lệ sai được phép hoặc kết luận nguyên nhân trước khi điều tra.

### Bài 6 — Sắp xếp trong các ca độc lập

| Ca | Dữ kiện | Yêu cầu |
|---|---|---|
| Hoàn tiền | đơn hàng 900000 đồng; hai lần hoàn 300000 và 200000, yêu cầu thứ hai gửi trùng | tính kết quả mong đợi; chỉ ra điều kiện không thể để sau nếu nhận gửi lại, đề xuất cách giảm phạm vi |
| Fit-Gap | hai phương án CRM, chưa có bằng chứng đáp ứng | đề xuất việc học/kiểm chứng cần trước quyết định; nêu giới hạn kết luận |
| Nhà cung cấp | ba hồ sơ riêng; giả lập hai đã chứng minh đủ điều kiện, một chưa chứng minh | xác định tập được chấm, thứ tự lọc/chấm và lý do điểm không bù |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | đếm lần nhận/khóa duy nhất; phân biệt trùng/muộn, điều kiện nghi thất lạc; đề xuất hạng mục cần trước mở rộng nguồn |

Với mỗi ca, phân biệt một task có thể xây sớm trong môi trường phát triển với điều kiện phải đạt khi sử dụng kết quả. Không ghép hai phương án CRM với ba hồ sơ nhà cung cấp.

## 13. Tự đối chiếu

### Bài 1

Điểm giá trị không cho phép bù hoặc đảo điều kiện nghiệp vụ. Lát dùng thật phải kiểm tra tiền nguyên dương trước; tiền hợp lệ thiếu chứng từ trả bổ sung, chưa có cấp; đủ điều kiện mới chọn trưởng bộ phận dưới 20 triệu hoặc giám đốc từ 20 triệu. Cần người nhận việc, trạng thái, gửi lại, hỗ trợ và điều kiện chất lượng phù hợp.

Một phạm vi nhỏ có thể giới hạn một đơn vị, loại phiếu, danh mục và biểu mẫu. Có thể dùng người xác minh nếu trách nhiệm/công suất/quyền/ghi vết đủ. Dashboard tương tác và thêm loại/kênh có thể để sau khi không chặn kết quả hiện tại. Dữ liệu mốc và cấp lần đầu cần giữ từ đầu nếu phải đo chờ/sai cấp; hình thức trình bày nâng cao có thể lùi.

Lập trình bảng ngưỡng trước là lựa chọn task kỹ thuật có thể phù hợp khi dùng dữ liệu thử và chưa nhận công việc thật. Việc đưa một phần đó vào sử dụng mà bỏ điều kiện tiền/chứng từ là vấn đề khác. Thứ tự backlog hay coding không sửa thứ tự xử lý của phiếu.

### Bài 2

Kết quả cần là tiếp nhận qua API và đưa phiếu đủ điều kiện tới đúng cấp, với phản hồi, định danh và dấu vết. Giá trị cần gắn nhu cầu sử dụng API, không chỉ “có endpoint”. Rủi ro gồm dùng dữ kiện chứng từ sai nghĩa, tạo tác vụ trùng khi gửi lại, chưa có người nhận và không đối soát được.

Phụ thuộc cần làm rõ gồm danh mục, nguồn/ý nghĩa xác minh, hợp đồng tiền/trạng thái/lỗi, định danh cùng yêu cầu, trách nhiệm nguồn–đích và vận hành. Có thể chọn nguồn đã đủ nghĩa hoặc bước người xác minh phù hợp; cả hai cần bằng chứng/trách nhiệm. Nếu đổi/thu hẹp kênh thì có quyết định và luồng chịu trách nhiệm cho hồ sơ ngoài phần mới, không tự bỏ chúng.

Mock cho phép xây/thử giao diện thành phần theo hợp đồng dự kiến; chưa chứng minh nguồn thật, luồng lỗi thật hoặc hành vi tích hợp. Có thể làm phần độc lập nhưng chưa dùng giả định chưa rõ để chọn cấp. Bằng chứng sử dụng cần qua chính kênh, gồm sai tiền, thiếu/đủ/chưa rõ chứng từ, ngưỡng, gửi lại, lỗi và tác vụ.

### Bài 3

- O1: `S=6`; tỷ số trung tâm `6/3=2.0`; khoảng `6/4=1.5` tới `6/2=3.0`.
- O2: `S=4`; tỷ số trung tâm `4/5=0.8`; khoảng `4/6≈0.67` tới `4/4=1.0`.

Theo mô hình và đúng giả định, O1 đáng xem trước O2. Chưa chứng minh lợi ích thực, khả năng hoàn thành vào một ngày hoặc rằng luôn nên chọn O1 ở mọi mục tiêu. Cần căn cứ về người dùng/nhu cầu, cơ chế lợi ích, tính cấp bách, giảm rủi ro, phạm vi công sức và mức chắc chắn; tránh đếm cùng lợi ích nhiều lần.

Ngày-người là công sức, không tự bằng ngày lịch. Nếu đầu vào chỉ là dự đoán thì giữ nhãn dự đoán, chọn cách học phù hợp.

Thiếu mốc hàng đợi làm giả định dữ liệu tối thiểu không còn đúng. Tách công việc định nghĩa/ghi/đối soát mốc cần cho mục tiêu đo ra khỏi dashboard trình bày. Xét nó như điều kiện của phép đo, không lùi chỉ vì điểm trình bày tùy chọn cao hơn. Xem phạm vi ảnh hưởng và dữ liệu có thể khôi phục; không tạo lại lịch sử bằng cách đoán.

### Bài 4

Một phương án là Q1/M1 được xem trước và có thể làm song hành phần độc lập; sau đó S1 hoàn chỉnh. O1/O2 được so sau khi có trạng thái và dữ liệu đúng, dựa vào kết quả và giả định còn phù hợp. S2/S3 cần làm rõ giá trị/khác biệt để quyết định đầu tư; O3 theo mục tiêu và dữ kiện tiếp.

Phụ thuộc ví dụ: “Để S1 định tuyến dựa trên chứng từ trong phạm vi A, cần nghĩa trạng thái và phương án xác minh được Q1 làm rõ, bằng chứng là hợp đồng/nguồn, người trách nhiệm và ca có tệp nhưng chưa đủ”. Phương án OR có thể là dữ kiện xác minh từ nguồn đủ nghĩa hoặc người xác minh phù hợp; không tự phải xây cả hai.

Có thể lập trình/thử thành phần theo hợp đồng mô phỏng trong khi nguồn hoàn thiện, nhưng trước sử dụng cần tích hợp, ca và trách nhiệm thật của phạm vi. Không chỉ lấy một thứ tự thỏa mũi tên làm bằng chứng tối ưu.

Chưa đủ căn cứ S2/S3 nên chưa tạo cam kết ngày hoặc thứ tự chắc chắn giả. Có thể ghi vị trí dự kiến, trạng thái cần làm rõ, người theo dõi và điều kiện xem lại. Nếu API là điều kiện của giá trị đầu hoặc có nguồn đã đủ nghĩa, thứ tự/phạm vi có thể đổi. Nếu có lỗi đang gây tác động thật, cũng cần xét xử lý phần ảnh hưởng trước cải tiến tùy chọn.

### Bài 5

Sai cấp quan sát được: `1/68 × 100% ≈ 1.47%`; độ bao phủ log: `68/70 × 100% ≈ 97.14%`. Hai phiếu thiếu log chưa được coi đúng. Chỉ số sai cấp này xét phiếu đủ điều kiện đã định tuyến; 10/20 ca tiếp nhận nằm ở các kết quả riêng. Vi phạm tiếp nhận nếu có phải được báo riêng.

W1 có chờ đã kết thúc 30 phút. W2 có tuổi mở 170 phút tại 11:00, chờ đã kết thúc chưa có. Gán W2 bằng 0 làm sai phép đo; trộn tuổi mở với chờ đã kết thúc cũng không phù hợp. Báo số ca đã bắt đầu, còn mở, chưa rõ cùng định nghĩa và thời điểm.

Đề xuất việc xác minh ca sai/phần ảnh hưởng, đối soát hai log thiếu, xử lý nguyên nhân, bổ sung ca và kiểm tra lại. Chưa có dữ kiện để kết luận nguyên nhân là bảng ngưỡng hay nguồn. Những việc ảnh hưởng điều kiện bắt buộc và khả năng đánh giá cần được xét trước dashboard nâng cao; vẫn phân định phần không liên quan để không dừng vô hạn mọi việc.

Người có trách nhiệm quyết định xử lý hồ sơ đang mở và giới hạn sử dụng; không tự suy phải tắt hoặc tiếp tục tất cả. Bằng chứng xem lại gồm kết quả đối soát, ca/phiên bản bị ảnh hưởng, khắc phục, kiểm tra lại và độ bao phủ log đủ cho kết luận đang cần.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | hai lần hoàn tổng 500000, còn 400000 đồng. Nếu nhận gửi lại, cần nhận diện cùng ý định và kết quả, không hoàn thêm vì lần gửi thứ hai lặp. Có thể giảm còn một kênh nhưng giữ điều kiện của kênh đó. Có thể xây giao diện sớm bằng dữ liệu thử; trước dùng phải chứng minh xử lý lần đầu/gửi lại và trạng thái chưa rõ phù hợp. |
| Fit-Gap | chỉ hai CRM; làm rõ cùng nhu cầu/chuẩn rồi thu bằng chứng khoảng trống quan trọng, có thể thử một hành trình/tích hợp đủ trả lời câu hỏi. Chưa có dữ liệu thì chưa chọn bên thắng; một phần thử không chứng minh toàn bộ CRM. Có thể tạo mẫu bảng đánh giá trước; khi dùng để lựa chọn cần dữ liệu có căn cứ, không điền đoán. |
| Nhà cung cấp | tại lần xét giả lập chỉ hai hồ sơ đã chứng minh đủ được chấm; hồ sơ chưa chứng minh bị loại trước. Điểm/giá không bù điều kiện. Chưa có điểm/trọng số thì chưa xếp hai bên còn lại. Có thể xây thành phần tính điểm sớm trong môi trường phát triển; sử dụng phải có bước lọc, bằng chứng và lịch sử. |
| API giao hàng | 4 lần nhận, 3 khóa duy nhất theo vận đơn + sự kiện; E3 trùng, E2 muộn theo giả định nguồn. Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần kỳ vọng và thời hạn đối soát thỏa thuận. Trước thêm nguồn, xác minh hợp đồng, thứ tự, khóa, ngữ nghĩa, lỗi và trách nhiệm. Có thể dựng adapter bằng mock; trước dùng phải có kiểm tra xuyên nguồn/đích, không coi mock là chứng minh tích hợp. |

## 14. Những lỗi thường gặp khi sắp backlog

| Lỗi | Cách điều chỉnh |
|---|---|
| Mọi thứ đều “must-have” | yêu cầu nguồn, phạm vi và điều kiện sử dụng; tách mong muốn khỏi điều kiện bắt buộc |
| Chỉ theo người yêu cầu có vị trí cao | làm rõ quyền quyết định, kết quả, bằng chứng và đánh đổi |
| Lấy điểm cao để bỏ tiền/chứng từ/ngưỡng | dùng điều kiện bắt buộc trước phép so các ứng viên phù hợp |
| Giá trị chỉ là tên tính năng | mô tả người hưởng lợi, cơ chế, kết quả và cách quan sát |
| Giảm rủi ro chỉ là một nhãn để vượt hàng | nêu hệ quả, mức chưa biết, bằng chứng và quyết định sẽ đổi |
| Ước lượng chính xác giả hoặc trộn đơn vị | dùng phạm vi/khoảng/mức chắc chắn; so công sức cùng nghĩa |
| Tính cùng một lợi ích nhiều lần | kiểm tra cơ chế, tập người/phiếu và phần giá trị trùng |
| Mọi liên quan đều là phụ thuộc cứng | chỉ rõ đầu ra thật sự cần, bằng chứng và lựa chọn thay thế |
| Item bị chặn biến mất khỏi thảo luận | ghi người giải chặn, hành động, bất định và điều kiện xem lại |
| Chia kỹ thuật rồi dùng các bản thiếu quy tắc | giữ lát hành trình đủ điều kiện; phân biệt xây với sử dụng |
| Thiếu log được coi đúng, ca mở được ghi chờ 0 | báo độ bao phủ, số chưa biết và tuổi mở riêng |
| Giữ nguyên thứ tự bất chấp bằng chứng mới | cập nhật lý do, phạm vi, dự báo và thông tin cho người liên quan |

Một backlog có thứ tự tốt cho phép người đọc hiểu vì sao hạng mục này được xem trước, điều gì cần có để kết quả dùng được và bằng chứng nào sẽ làm nhóm đổi quyết định. BA giúp làm rõ các mối nối đó để cuộc trao đổi đi từ nhãn ưu tiên sang lựa chọn cụ thể, khả thi và có trách nhiệm.
