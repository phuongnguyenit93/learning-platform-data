# Đánh giá kết quả thí điểm và đề xuất điều chỉnh quy trình mua hàng

## Mục tiêu bài học

Một thí điểm chạy nhanh hơn chưa đủ để kết luận rằng quy trình mới nên được triển khai rộng. Business Analyst (BA) cần trả lời đồng thời ba câu hỏi: kết quả có đạt nhu cầu kinh doanh, quy tắc có được thực thi đúng, và tổ chức đã sẵn sàng vận hành hay chưa.

Trong dự án phê duyệt mua hàng, bài học này hướng dẫn bạn:

- Tính và diễn giải mức thay đổi của thời gian chờ, tỷ lệ sai cấp duyệt.
- Phân biệt kết quả quan sát được với giả thuyết về nguyên nhân và lợi ích dự kiến.
- Đối chiếu mô hình quy trình BPMN, bảng quyết định DMN, yêu cầu và bằng chứng nghiệm thu.
- Đề xuất điều chỉnh có người chịu trách nhiệm, điều kiện kiểm chứng và điểm ra quyết định.
- Viết báo cáo thí điểm ngắn nhưng không bỏ qua rủi ro triển khai và giới hạn của mẫu.

Sản phẩm cuối bài là một báo cáo đánh giá kèm danh sách hành động. Báo cáo cần đủ rõ để người có thẩm quyền quyết định bước tiếp theo, không chỉ trình bày hai con số đẹp.

## 1. Đánh giá trên ba lớp bằng chứng

| Lớp đánh giá | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Giá trị kinh doanh | Thời gian chờ có giảm theo mục tiêu không? Lợi ích có đáng với chi phí? | Nhật ký gửi và quyết định; thời gian thao tác chủ động; chi phí theo cùng kỳ |
| Tính đúng nghiệp vụ | Phiếu có được xử lý theo đúng thứ tự kiểm tra, đúng cấp và đúng quyền không? | Mã quy tắc, kết quả bảng quyết định, lịch sử phân công, ca biên và ca kiểm thử quyền |
| Sẵn sàng vận hành | Dữ liệu chuyển đổi có đủ và đúng? Ai xử lý ngoại lệ? Có phương án tiếp tục hoạt động khi bị chặn? | Đối soát từng mã phiếu, trạng thái, người xử lý; danh sách lỗi; phương án duy trì hệ thống cũ |

Ba lớp này không thay thế nhau. Một nhóm có thể chấp nhận kết quả kiểm thử quyền trong phạm vi đã thử nhưng vẫn chưa được chuyển dữ liệu. Tương tự, tỷ lệ sai cấp bằng không trong một mẫu nhỏ không chứng minh rằng mọi đầu vào đều an toàn.

BA chuẩn bị phân tích và kiến nghị. Chủ quy trình, người phụ trách dữ liệu và người có thẩm quyền triển khai xác nhận phần việc của mình theo phân công của dự án; BA không tự nhận quyết định thay họ.

### Dữ kiện, diễn giải và kiến nghị phải tách riêng

- **Dữ kiện:** giá trị được tính từ dữ liệu hoặc quan sát có thể kiểm tra lại.
- **Diễn giải:** ý nghĩa của dữ kiện trong phạm vi mẫu và điều kiện đã biết.
- **Giả thuyết:** giải thích cần thêm bằng chứng, chẳng hạn kiểm tra chứng từ sớm làm giảm số lần quay lại.
- **Kiến nghị:** hành động đề xuất, nêu lý do, người xác nhận và điều kiện hoàn tất.

Không viết “quy trình mới đã loại bỏ hoàn toàn lỗi” chỉ vì chưa thấy lỗi trong bốn phiếu. Có thể viết “chưa phát hiện sai cấp trong bốn phiếu thí điểm đã hoàn tất; cần tiếp tục kiểm chứng trên phạm vi rộng hơn”.

## 2. Chốt định nghĩa trước khi tính KPI

### 2.1. Thời gian chờ trung bình

Trong bài này, thời gian chờ của một phiếu được định nghĩa là khoảng từ **lần gửi đầu tiên đến quyết định cuối cùng**, bao gồm cả thời gian bổ sung chứng từ. Đây là định nghĩa dùng cho phép đo của dự án, không phải chỉ phần thời gian phiếu nằm ở người duyệt.

Với mỗi phiếu i:

- Thời gian chờ_i = thời điểm quyết định cuối_i − thời điểm gửi đầu_i.
- Thời gian chờ trung bình = tổng thời gian chờ của các phiếu trong mẫu / số phiếu trong mẫu.
- Mức giảm tương đối = (trung bình trước − trung bình thí điểm) / trung bình trước × 100%.

Cần dùng cùng đơn vị, cùng điểm bắt đầu và kết thúc ở hai giai đoạn. Không đặt lại mốc gửi khi người đề nghị bổ sung hồ sơ, vì như vậy phần thời gian phát sinh do thiếu chứng từ sẽ biến mất khỏi kết quả.

Nếu đo thực tế có phiếu chưa hoàn tất, phải báo cáo riêng số phiếu đang mở và tuổi chờ của chúng. Không âm thầm loại phiếu lâu nhất rồi so với một nhóm đã hoàn tất đầy đủ. Trong dữ liệu bài tập, tất cả phiếu của mẫu đều hoàn tất trong cùng ngày.

### 2.2. Tỷ lệ sai cấp duyệt

- Một phiếu được tính là sai cấp nếu **nơi nhận đầu tiên sau khi đủ chứng từ** không khớp cấp được xác định theo chính sách áp dụng cho phiếu.
- Tỷ lệ sai cấp = số phiếu sai cấp / số phiếu thuộc mẫu đối soát cấp duyệt × 100%.

Mẫu trong bài gồm các phiếu có số tiền hợp lệ và cuối cùng đã đủ chứng từ. Vì vậy, có thể xác định cấp đúng cho từng phiếu. Phiếu thiếu chứng từ ở lần đầu vẫn nằm trong mẫu, nhưng không được xem việc trả bổ sung là chuyển sai cấp.

Trong vận hành thực tế, phải ghi rõ cửa sổ đo, cách chọn mẫu và trường hợp không thuộc mẫu số. Việc phân tuyến đúng và việc **không cho người không đủ quyền phê duyệt** là hai kiểm tra khác nhau. Cả hai đều phải có bằng chứng.

### 2.3. Mẫu số nhỏ cần trình bày cả số lượng

Nên viết “0/4 phiếu, tương ứng 0%” thay vì chỉ viết “0%”. Khi tỷ lệ thay đổi, phân biệt:

- **Điểm phần trăm:** lấy tỷ lệ trước trừ tỷ lệ sau.
- **Phần trăm thay đổi tương đối:** lấy mức chênh chia cho tỷ lệ trước.

Tỷ lệ sai cấp là chỉ báo quan trọng nhưng không bao phủ mọi lỗi. Một phiếu có thể đến đúng cấp nhưng vẫn sai vì số tiền không hợp lệ, hồ sơ thiếu, người đề nghị tự duyệt hoặc dùng sai phiên bản chính sách.

## 3. Đề bài thực hành: đánh giá thí điểm

*Tình huống và dữ liệu dưới đây là giả lập. Hãy hoàn thành báo cáo trước khi đọc phần tự đối chiếu.*

### 3.1. Nhu cầu và quy trình

Bộ phận mua hàng đặt mục tiêu:

1. Giảm ít nhất 30% thời gian chờ trung bình.
2. Không chuyển sai cấp duyệt trong mẫu nghiệm thu.

Ở quy trình hiện tại, nhân viên gửi phiếu, bộ phận mua hàng chọn cấp duyệt thủ công, rồi người duyệt mới kiểm tra chứng từ. Phiếu thiếu được trả về và người đề nghị phải gửi lại. Quy trình mục tiêu chuyển việc kiểm tra chứng từ lên trước bước chọn cấp duyệt.

Các quy tắc phải được giữ nguyên khi đánh giá:

1. Kiểm tra số tiền trước. Thiếu số tiền, số tiền không nguyên hoặc không dương thì dừng và yêu cầu sửa số tiền, kể cả khi phiếu đồng thời thiếu chứng từ.
2. Với số tiền hợp lệ, nếu thiếu chứng từ thì trả bổ sung, chưa chuyển cho người duyệt.
3. Với phiếu đủ chứng từ và số tiền nguyên dương: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ đúng 20.000.000 đồng trở lên do giám đốc duyệt.
4. Người đề nghị không được tự duyệt. Nếu trùng vai trò, chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục giao quyền thao tác.

Trong mẫu dưới đây, các phiếu thiếu chứng từ đều đã được bổ sung trước quyết định cuối. Cột “Cấp nhận đầu tiên” được hiểu là nơi nhận đầu tiên sau khi đã đủ chứng từ. Không suy từ cột này rằng người đó chắc chắn đã thực hiện quyết định cuối.

| Giai đoạn | Phiếu | Số tiền (đồng) | Đủ chứng từ lần đầu | Gửi đầu | Quyết định cuối | Cấp nhận đầu tiên |
|---|---|---:|---|---|---|---|
| Trước | P01 | 19.999.999 | Có | 08h00 | 16h00 | Trưởng bộ phận |
| Trước | P02 | 20.000.000 | Có | 07h00 | 19h00 | Trưởng bộ phận |
| Trước | P03 | 20.000.001 | Có | 08h00 | 18h00 | Giám đốc |
| Trước | P04 | 12.000.000 | Không | 07h00 | 21h00 | Trưởng bộ phận |
| Thí điểm | P05 | 19.999.999 | Có | 08h00 | 13h00 | Trưởng bộ phận |
| Thí điểm | P06 | 20.000.000 | Có | 08h00 | 15h00 | Giám đốc |
| Thí điểm | P07 | 20.000.001 | Có | 08h00 | 14h00 | Giám đốc |
| Thí điểm | P08 | 12.000.000 | Không | 08h00 | 14h00 | Trưởng bộ phận |

### 3.2. Các kiểm tra bổ sung

Những ca dưới đây **không thuộc mẫu tính thời gian chờ**. Dùng chúng để xác định bằng chứng nghiệp vụ cần có trong báo cáo:

| Ca | Đầu vào hoặc thao tác cần kiểm tra |
|---|---|
| P09 | Số tiền 20.000.000 đồng, thiếu chứng từ |
| P10 | Đủ chứng từ, số tiền bằng 0 |
| P11 | Đủ chứng từ, 12.000.000 đồng, người đề nghị cũng là trưởng bộ phận |
| P12, lần đầu | Thiếu chứng từ và số tiền bằng 0 |
| P12, lần gửi lại thứ nhất | Chỉ sửa số tiền thành 20.000.000 đồng, vẫn thiếu chứng từ |
| P12, lần gửi cuối | Số tiền 20.000.000 đồng, đã đủ chứng từ |

Kiểm soát thay đổi chính sách dùng một bản sao áp dụng từ ngày 01/07 với ngưỡng 25.000.000 đồng; phiên bản cũ được giữ cho phiếu đã nộp trước đó. Hãy xác định cấp duyệt cho hai phiếu đủ chứng từ cùng có số tiền 22.000.000 đồng, một phiếu gửi ngày 30/06 và một phiếu gửi ngày 01/07. Đây là kiểm tra phiên bản riêng, không đổi ngưỡng của mẫu thí điểm ban đầu.

### 3.3. Điều kiện chuyển đổi dữ liệu

Ngày chuyển đổi có 12 phiếu đang chờ trên hệ thống cũ:

- Mã nguồn C01–C12; số tiền của Cnn bằng nn triệu đồng.
- Tất cả đủ chứng từ và đều chờ trưởng bộ phận duyệt.
- Bản chạy thử có 12 dòng ở hệ thống mới, nhưng C07 xuất hiện hai lần và thiếu C09.
- Các ca kiểm thử quyền duyệt đều đạt.

Bạn cần đề xuất quyết định riêng cho phạm vi UAT quyền duyệt và cho chuyển dữ liệu, không gộp thành một kết luận “đã nghiệm thu toàn bộ”.

### 3.4. Dữ kiện kinh tế để xem xét bước tiếp theo

| Phương án | Chi phí ban đầu | Chi phí mỗi năm | Bằng chứng hiện có |
|---|---:|---:|---|
| Giữ nguyên | Không phát sinh đầu tư | Không có chi phí thay đổi được cung cấp | Tiếp tục chọn cấp thủ công |
| Cấu hình giải pháp hiện có | 60 triệu đồng | 12 triệu đồng | Đã chứng minh quy tắc phân cấp trên dữ liệu thử |
| Phát triển mới | 150 triệu đồng | 24 triệu đồng | Đã chứng minh quy tắc phân cấp trên dữ liệu thử |

Giả định tiết kiệm 4 phút **thao tác chủ động** mỗi phiếu, 12.000 phiếu mỗi năm và chi phí quy đổi 120.000 đồng mỗi giờ. Xem thêm kịch bản chỉ tiết kiệm được 2 phút. Các con số này là giả định để đánh giá, chưa phải lợi ích đã đo trong thí điểm.

### 3.5. Việc cần làm

Lập báo cáo gồm:

1. Bảng tính thời gian từng phiếu, trung bình hai giai đoạn và mức giảm.
2. Bảng đối chiếu cấp đúng với cấp nhận đầu tiên, kèm tử số và mẫu số của tỷ lệ sai cấp.
3. Kết luận riêng về mục tiêu kinh doanh, tính đúng quy tắc và khả năng triển khai.
4. Tối thiểu ba hành động đề xuất, có bằng chứng cần bổ sung, người chịu trách nhiệm theo vai trò và điều kiện hoàn tất.
5. Kế hoạch đo tiếp để kiểm tra lợi ích, rủi ro và giả thuyết về nguyên nhân chậm.

Đừng bổ sung P09–P12 hay các phiếu C01–C12 vào mẫu thời gian. Chúng phục vụ những quyết định kiểm chứng khác.

## 4. Cách lập luận trước khi viết kết luận

### Bước 1: Khóa phạm vi và chất lượng dữ liệu

Kiểm tra một dòng đại diện cho một phiếu hay một lần gửi; có mã trùng hay không; thời điểm nào là lần gửi đầu và quyết định cuối. Xác định đơn vị tiền, đơn vị thời gian, phiên bản chính sách và các trường hợp ngoại lệ.

Ở vận hành thật, có thể dùng SQL để đối soát mã duy nhất, dữ liệu thiếu và lịch sử sự kiện. Tuy nhiên, tổng số dòng đúng không bảo đảm danh sách phiếu đúng. Không dùng phép đếm dòng làm bằng chứng duy nhất cho chuyển đổi.

### Bước 2: Tính kết quả, giữ dấu vết đến nguồn

Lưu kết quả theo mã phiếu trước khi tổng hợp. Mỗi nhận định phải trả lời được “từ những dòng nào, theo công thức nào?”. Người kiểm tra cần tái lập được phép tính mà không phải tin vào biểu đồ hoặc lời tóm tắt.

### Bước 3: Đối chiếu quy tắc ngoài KPI

Dùng mô hình BPMN To-Be để xem thứ tự kiểm tra và nhánh bổ sung. Dùng DMN để kiểm tra đầu ra phân tuyến. Đối chiếu yêu cầu kiểm soát quyền với lịch sử giao việc và kết quả thử quyền.

Bảng quyết định không thay thế xác thực số tiền. Bảng DMN dùng chính sách khớp Unique sau khi số tiền đã hợp lệ:

| Mã quy tắc | Đủ chứng từ | Điều kiện FEEL trên số tiền | Kết quả |
|---|---|---|---|
| BR-01 | Không | `-` | Trả bổ sung |
| BR-02 | Có | `< 20000000` | Trưởng bộ phận |
| BR-03 | Có | `>= 20000000` | Giám đốc |

Dấu `-` chấp nhận mọi giá trị hợp lệ ở cột số tiền. Ba dòng loại trừ nhau với đầu vào đã qua kiểm tra. Kiểm soát không tự duyệt phải diễn ra trước khi giao quyền thao tác, không được suy ra chỉ từ đầu ra của bảng.

Một chuỗi truy vết cần có là **BR-03 → REQ-04 → UAT-03**: phiếu đủ chứng từ đúng 20 triệu phải vào hàng chờ giám đốc, trưởng bộ phận không thể duyệt thay. Nếu một bản lỗi bỏ dấu bằng ở điều kiện này, ca biên phải phát hiện được lỗi đó.

### Bước 4: Tách quan sát với quan hệ nguyên nhân

So sánh trước và sau cho biết kết quả của hai mẫu. Chưa thể tự động quy toàn bộ chênh lệch cho một thay đổi quy trình. Cần xem số lượng phiếu, cơ cấu giá trị, thiếu chứng từ, lượng việc của người duyệt và cách chọn mẫu có tương đồng hay không.

Với dữ liệu đã cho, không có thời điểm từng bước hay số lần trả bổ sung. Vì vậy, chưa đủ căn cứ xác định chính xác phần thời gian nào giảm do kiểm tra chứng từ sớm. Đó là một giả thuyết hợp lý cần đo tiếp, không phải phát hiện đã được chứng minh.

### Bước 5: Ra kiến nghị theo điều kiện

Mỗi đề xuất nên có cấu trúc:

> Vì có bằng chứng X, đề nghị làm Y, do vai trò Z chịu trách nhiệm; chỉ coi là hoàn tất khi có bằng chứng A và được người có thẩm quyền xác nhận.

Ưu tiên chặn lỗi dữ liệu và sai quyền trước khi tối ưu tốc độ. Không đề nghị bỏ kiểm tra số tiền, bỏ kiểm tra chứng từ hoặc nới quyền duyệt chỉ để đạt KPI thời gian.

---

## 5. Tự đối chiếu: kết quả mẫu

### 5.1. Thời gian chờ

| Giai đoạn | Phiếu | Cách tính trong cùng ngày | Thời gian chờ |
|---|---|---|---:|
| Trước | P01 | 16h00 − 08h00 | 8 giờ |
| Trước | P02 | 19h00 − 07h00 | 12 giờ |
| Trước | P03 | 18h00 − 08h00 | 10 giờ |
| Trước | P04 | 21h00 − 07h00 | 14 giờ |
| Thí điểm | P05 | 13h00 − 08h00 | 5 giờ |
| Thí điểm | P06 | 15h00 − 08h00 | 7 giờ |
| Thí điểm | P07 | 14h00 − 08h00 | 6 giờ |
| Thí điểm | P08 | 14h00 − 08h00 | 6 giờ |

- Trước thay đổi: (8 + 12 + 10 + 14) / 4 = **11 giờ/phiếu**, tổng 44 giờ.
- Thí điểm: (5 + 7 + 6 + 6) / 4 = **6 giờ/phiếu**, tổng 24 giờ.
- Chênh lệch trung bình: 11 − 6 = **5 giờ/phiếu**.
- Mức giảm: (11 − 6) / 11 × 100% ≈ **45,45%**.

Theo mục tiêu đã đặt, thời gian chờ trung bình trong mẫu giảm hơn mức yêu cầu 30%. Mức giảm vượt mục tiêu khoảng 15,45 điểm phần trăm.

Không viết “mỗi phiếu giảm đúng 5 giờ” hay ghép P01 với P05 như cùng một phiếu trước và sau. Đây là chênh lệch của hai số trung bình trên hai nhóm phiếu khác nhau.

P04 và P08 đều phải bổ sung chứng từ. Thời gian của chúng vẫn tính từ lần gửi đầu, lần lượt là 14 giờ và 6 giờ. Nếu loại hai phiếu này, phép đo sẽ không còn đúng định nghĩa của bài.

### 5.2. Cấp duyệt

| Phiếu | Cấp đúng theo số tiền sau khi đủ chứng từ | Cấp nhận đầu tiên | Kết quả đối soát |
|---|---|---|---|
| P01 | Trưởng bộ phận | Trưởng bộ phận | Đúng |
| P02 | Giám đốc | Trưởng bộ phận | Sai cấp |
| P03 | Giám đốc | Giám đốc | Đúng |
| P04 | Trưởng bộ phận | Trưởng bộ phận | Đúng |
| P05 | Trưởng bộ phận | Trưởng bộ phận | Đúng |
| P06 | Giám đốc | Giám đốc | Đúng |
| P07 | Giám đốc | Giám đốc | Đúng |
| P08 | Trưởng bộ phận | Trưởng bộ phận | Đúng |

- Trước thay đổi: **1/4 = 25%**, sai ở P02.
- Thí điểm: **0/4 = 0%**, chưa phát hiện sai cấp trong mẫu.
- Tỷ lệ sai cấp giảm **25 điểm phần trăm** trong hai mẫu quan sát.

Mục tiêu không chuyển sai cấp trong mẫu được đáp ứng đối với bốn phiếu thí điểm. Kết luận không mở rộng thành bảo đảm tỷ lệ lỗi tương lai bằng không. Dữ liệu này cũng chưa tự chứng minh mọi kiểm tra quyền, chứng từ và đầu vào đã diễn ra đúng; cần bằng chứng kiểm thử riêng.

### 5.3. Kết quả mong đợi cho các ca bổ sung

| Ca | Kết quả cần quan sát | Ý nghĩa khi đánh giá |
|---|---|---|
| P09 | Trả bổ sung, chưa chuyển giám đốc | Thiếu chứng từ được xử lý trước khi chọn cấp dù số tiền đúng ngưỡng |
| P10 | Dừng ở kiểm tra số tiền, yêu cầu sửa; chưa chạy bảng DMN | Chặn số tiền không dương |
| P11 | Chờ bộ phận mua hàng xử lý ủy quyền; không cho tự duyệt | Đúng cấp chưa đủ nếu người thực hiện trùng người đề nghị |
| P12, lần đầu | Dừng ở kiểm tra số tiền, chưa chạy bảng | Ưu tiên sửa đầu vào ngay cả khi đồng thời thiếu chứng từ |
| P12, lần gửi lại thứ nhất | BR-01 trả bổ sung | Chỉ sửa tiền không làm hồ sơ thành đủ điều kiện duyệt |
| P12, lần gửi cuối | BR-03 chọn giám đốc theo ngưỡng gốc | Chỉ phân tuyến sau khi tiền hợp lệ và đủ chứng từ |

Các ca thiếu số tiền và số tiền không nguyên cũng cần có trong bộ kiểm thử vận hành. Không tự ghi chúng là “đạt” nếu chưa có kết quả thực thi.

Trong kiểm tra phiên bản riêng, phiếu đủ chứng từ 22 triệu gửi ngày 30/06 dùng ngưỡng cũ 20 triệu, nên đến giám đốc. Phiếu gửi ngày 01/07 dùng ngưỡng mới 25 triệu, nên đến trưởng bộ phận. Cần lưu phiên bản chính sách áp dụng cho từng phiếu; không áp hồi tố ngưỡng mới chỉ vì người duyệt xử lý sau ngày đổi chính sách.

Kết quả mong đợi là chuẩn để so sánh với thực tế. Nếu đề bài chưa cung cấp nhật ký thực thi một ca, báo cáo phải ghi “cần bổ sung bằng chứng”, không coi việc mô tả đúng kết quả mong đợi là ca đã chạy đạt.

### 5.4. Chuyển dữ liệu: 12 dòng vẫn chưa đạt

- Nguồn: 12 mã duy nhất C01–C12.
- Tổng tiền nguồn: (1 + 2 + … + 12) triệu = **78 triệu đồng**.
- Đích chạy thử: 12 dòng nhưng chỉ **11 mã duy nhất**.
- C07 bị lặp, C09 bị thiếu.
- Tổng tiền đích: 78 + 7 − 9 = **76 triệu đồng**.

Vì vậy, kiểm tra “đếm đủ 12 dòng” sẽ để lọt sai sót. Ngay cả tổng tiền bằng nhau cũng không đủ để kết luận nếu các sai lệch có thể bù trừ.

**Kiến nghị:** có thể ký xác nhận phạm vi UAT quyền duyệt nếu đủ hồ sơ bằng chứng cho phạm vi đó; **hoãn chuyển dữ liệu**. Nhóm kỹ thuật và người phụ trách dữ liệu cần sửa bản chuyển để mỗi mã nguồn có đúng một phiếu đích hợp lệ, khôi phục C09 và xử lý C07 bị lặp theo thủ tục đã thống nhất.

Sau khi sửa, đối soát lại đủ 12 mã duy nhất, tổng 78 triệu đồng, số tiền từng mã, trạng thái và người xử lý. Mỗi phiếu phải đủ chứng từ và tiếp tục chờ trưởng bộ phận theo dữ kiện nguồn. Chỉ xin quyết định triển khai sau khi bằng chứng đối soát đạt và được người có thẩm quyền xác nhận.

Nếu quá thời hạn chuyển đổi, duy trì hệ thống cũ làm nguồn chuẩn. Ghi lại mọi phát sinh trong thời gian chờ để chuyển bù và đối soát sau; không để hai hệ thống cùng tự xử lý một phiếu mà không có cơ chế kiểm soát.

### 5.5. Lợi ích dự kiến không phải tiền lương đã tiết kiệm

| Kịch bản | Giờ thao tác chủ động tiết kiệm/năm | Giá trị quy đổi/năm |
|---|---:|---:|
| 4 phút/phiếu | 4 × 12.000 / 60 = 800 giờ | 800 × 120.000 = 96 triệu đồng |
| 2 phút/phiếu | 2 × 12.000 / 60 = 400 giờ | 400 × 120.000 = 48 triệu đồng |

Nếu chi phí ban đầu và một năm chi phí vận hành cùng phát sinh trong năm đầu:

| Phương án thay đổi | Chi phí năm đầu | Chênh giá trị trừ chi phí, kịch bản 4 phút | Chênh giá trị trừ chi phí, kịch bản 2 phút |
|---|---:|---:|---:|
| Cấu hình | 60 + 12 = 72 triệu đồng | 96 − 72 = +24 triệu đồng | 48 − 72 = −24 triệu đồng |
| Phát triển mới | 150 + 24 = 174 triệu đồng | 96 − 174 = −78 triệu đồng | 48 − 174 = −126 triệu đồng |

Đây là so sánh đơn giản trên các khoản được cung cấp, chưa bao gồm chi phí khác hoặc giá trị chưa định lượng. Hai phương án thay đổi đều đã có bằng chứng về quy tắc phân cấp trên dữ liệu thử; không được tự gán thêm khác biệt về chức năng, độ ổn định hay năng lực triển khai nếu chưa có dữ liệu.

Trên căn cứ hiện có, **ưu tiên tiếp tục thí điểm phương án cấu hình** và đo thời gian thao tác thực tế. Lợi ích năm đầu của cấu hình nhạy với giả định tiết kiệm phút; phát triển mới chưa cho thấy lý do kinh tế đủ mạnh từ các dữ kiện này.

Không nhân 5 giờ chờ giảm bình quân với đơn giá lao động để tuyên bố tiết kiệm tiền công. Trong thời gian phiếu chờ, người dùng có thể đang làm việc khác. Ngay cả giá trị thao tác chủ động quy đổi cũng chỉ là năng lực được giải phóng, chưa chắc là giảm chi tiền thực tế.

## 6. Danh sách điều chỉnh và kế hoạch kiểm chứng

Bảng dưới đây là **đề xuất** để nhóm dự án xác nhận, không phải các hành động đã thực hiện.

| Ưu tiên | Đề xuất | Vai trò phụ trách/xác nhận | Bằng chứng hoàn tất |
|---|---|---|---|
| Chặn triển khai | Sửa chuyển đổi C07/C09 và chạy lại đối soát | Kỹ thuật chuyển đổi, người phụ trách dữ liệu, bộ phận mua hàng | Đủ mã duy nhất, đúng tiền, trạng thái và người xử lý; biên bản xác nhận |
| Bắt buộc trước khi mở rộng | Chạy và lưu bằng chứng kiểm tra số tiền, thiếu chứng từ, ngưỡng, không tự duyệt và phiên bản | Nhóm kiểm thử, BA, người xác nhận nghiệp vụ | Liên kết quy tắc → yêu cầu → ca kiểm thử → kết quả thực tế; không còn lỗi nghiêm trọng mở |
| Đo tiếp | Ghi nhận thời điểm qua từng bước, lý do trả bổ sung và phiên bản chính sách | Chủ quy trình, vận hành, nhóm hệ thống | Nhật ký đủ để tái tính KPI và phân tích điểm chờ |
| Xác thực business case | Đo phút thao tác chủ động theo cùng cách trước/sau | BA, đại diện mua hàng, tài chính | Số quan sát, cách đo, kết quả và kịch bản cập nhật được xác nhận |
| Cải tiến có kiểm chứng | Thử danh mục chứng từ bắt buộc và thông báo lỗi rõ ngay khi nộp | Bộ phận mua hàng, nhóm giải pháp | Tỷ lệ thiếu hồ sơ lần đầu và số vòng bổ sung giảm mà không bỏ kiểm soát |

Một kế hoạch đo tiếp có thể đề xuất cửa sổ bốn tuần đầu vận hành có kiểm soát, nhưng thời lượng và lượng phiếu tối thiểu phải được chủ quy trình thống nhất trước khi bắt đầu. Không coi “bốn tuần” tự nó là đủ bằng chứng.

Kế hoạch cần ghi rõ:

- **Phạm vi:** các đơn vị, loại phiếu, phiên bản quy trình; phân nhóm dưới/ngang/trên ngưỡng và đủ/thiếu chứng từ.
- **Hai KPI chính:** thời gian chờ trung bình và tỷ lệ sai cấp, giữ nguyên định nghĩa và mẫu số.
- **Dữ liệu bổ sung:** số phiếu mới, hoàn tất, còn mở; số vòng bổ sung; thời gian từng bước; phút thao tác chủ động; sự cố quyền và dữ liệu.
- **Người phụ trách:** chủ quy trình chịu trách nhiệm KPI; vận hành bảo đảm ghi nhận; BA tổng hợp và nêu giới hạn; kỹ thuật giải thích dữ liệu hệ thống; tài chính xác nhận cách quy đổi lợi ích.
- **Nhịp rà soát:** một lịch báo cáo được thống nhất, ghi rõ thời điểm chốt dữ liệu và người quyết định.
- **Điều kiện dừng hoặc hạn chế mở rộng:** phát hiện sai cấp, tự duyệt, bỏ qua xác thực đầu vào hoặc lệch dữ liệu chưa xử lý thì dừng mở rộng phần bị ảnh hưởng, bảo toàn nhật ký và xử lý nguyên nhân trước khi thử lại.
- **Điều kiện tiếp tục:** đối soát chuyển đổi đạt, bằng chứng nghiệp vụ đủ, KPI được tính lại và rủi ro còn lại được người có thẩm quyền chấp nhận.

Các ngưỡng cảnh báo khác, thời hạn sửa lỗi và quy mô mở rộng là nội dung cần phê duyệt, không phải dữ kiện đã có trong đề.

## 7. Mẫu kết luận có thể đưa vào báo cáo

> Trong mẫu giả lập gồm bốn phiếu trước thay đổi và bốn phiếu thí điểm, thời gian chờ trung bình giảm từ 11 xuống 6 giờ, tương ứng khoảng 45,45%, đáp ứng mục tiêu giảm ít nhất 30%. Tỷ lệ sai cấp giảm từ 1/4 xuống 0/4; chưa ghi nhận sai cấp trong mẫu thí điểm.
>
> Các kết quả này chưa đủ để khẳng định hiệu quả khi triển khai rộng hoặc quy toàn bộ cải thiện cho bước kiểm tra chứng từ sớm. Cần bổ sung dữ liệu từng bước, kiểm thử các trường hợp biên và đo thời gian thao tác chủ động. Giá trị quy đổi 96 triệu đồng/năm vẫn phụ thuộc giả định tiết kiệm 4 phút mỗi phiếu.
>
> Đề nghị ưu tiên tiếp tục thí điểm cấu hình giải pháp hiện có. Việc xác nhận UAT quyền duyệt phải ghi rõ phạm vi và dẫn chiếu bằng chứng. Chưa đề nghị chuyển dữ liệu: bản chạy thử lặp C07, thiếu C09, chỉ có 11 mã duy nhất và tổng 76 triệu đồng so với 78 triệu đồng nguồn. Sửa và đối soát lại trước khi xin quyết định triển khai; nếu lỡ thời hạn, giữ hệ thống cũ làm nguồn chuẩn và quản lý phát sinh cần chuyển bù.

Báo cáo hoàn chỉnh nên đính kèm bảng tính theo mã phiếu, hồ sơ kiểm thử, danh sách lỗi và người xác nhận. Có thể dùng phần này làm minh chứng năng lực BA nếu ghi đúng đây là tình huống giả lập, phân biệt sản phẩm do mình thực hiện với kết quả chưa được kiểm chứng. Không trình bày thí điểm giả lập như thành tích triển khai thật.

## 8. Tự đánh giá bài làm

Chấm mỗi tiêu chí từ 0 đến 2: 0 nếu thiếu, 1 nếu có nhưng chưa đủ bằng chứng, 2 nếu người khác kiểm tra lại được.

| Tiêu chí | Dấu hiệu đạt 2 điểm |
|---|---|
| Đúng nhu cầu, phạm vi và người quyết định | Nêu hai mục tiêu, tách đánh giá thí điểm với quyết định triển khai và chỉ rõ vai trò xác nhận |
| Nhất quán với dữ liệu và quy tắc | Tính đúng hai KPI, giữ thời gian bổ sung, không đổi ngưỡng gốc, xử lý đúng thứ tự P09–P12 và không tự duyệt |
| Truy vết đến bằng chứng | Từ nhận định tìm được phiếu, quy tắc, yêu cầu, ca kiểm thử hoặc kết quả đối soát tương ứng |
| Giải thích lựa chọn và đo tiếp | Nêu giới hạn mẫu, phân biệt chờ với thao tác, có hành động kiểm chứng và điều kiện tiếp tục/dừng |

Với mỗi tiêu chí chưa đạt tối đa, ghi một điểm cần sửa cụ thể. Bài cho phép duyệt sai thẩm quyền không được chấp nhận dù tổng điểm cao; phải sửa quy tắc và chạy lại đúng ca đã để lọt lỗi.

## Ghi nhớ

- Đạt KPI trong mẫu không đồng nghĩa sẵn sàng triển khai rộng.
- Tốc độ, đúng thẩm quyền và toàn vẹn dữ liệu phải có bằng chứng riêng.
- Giá trị tiết kiệm thời gian chờ không tự động trở thành tiền công tiết kiệm.
- Kiến nghị tốt nêu được việc cần làm, ai xác nhận, điều kiện hoàn tất và cách đo sau thay đổi.
