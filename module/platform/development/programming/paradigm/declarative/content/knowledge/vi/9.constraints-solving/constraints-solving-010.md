# Diễn giải nghiệm theo nghiệp vụ và kiểm chứng lại các điều kiện

Bộ giải ràng buộc trả về một phép gán biến thỏa mô hình đã khai báo. Nhưng một phép gán chỉ trở thành quyết định có thể sử dụng khi người thiết kế hiểu nó đại diện cho điều gì trong nghiệp vụ và kiểm tra lại các điều kiện trên dữ liệu thực tế.

Ví dụ, solver có thể trả lời rằng nhân viên có mã E17 được gán vào ca S03. Kết quả đó chỉ có ý nghĩa khi hệ thống biết E17 là ai, S03 diễn ra lúc nào, nhân viên có đủ kỹ năng và có thể làm ca đó hay không, thời lượng có nằm trong giới hạn cho phép không, và lịch làm việc hiện tại có thay đổi kể từ lúc giải hay không.

Vì vậy, cần phân biệt ba câu hỏi:

- **Solver đã giải mô hình chưa?** Phép gán có thỏa các biến, miền và ràng buộc mà solver nhận được không?
- **Mô hình có phản ánh đúng nghiệp vụ không?** Các quy tắc bắt buộc, đơn vị, phạm vi và dữ liệu đầu vào đã được biểu diễn chính xác chưa?
- **Có thể sử dụng kết quả để thực hiện quyết định không?** Kết quả đã được kiểm chứng độc lập, dữ liệu còn mới, quyền hạn và các bước ghi nhận đã sẵn sàng chưa?

Bài này trình bày cách chuyển kết quả toán học thành cách diễn giải dễ hiểu, kiểm tra lại hard constraints, đánh giá mục tiêu tối ưu, xử lý kết quả vô nghiệm hoặc chưa kết luận và chuẩn bị kết quả trước khi áp dụng vào hệ thống thật.

## 1. Nghiệm toán học và quyết định nghiệp vụ

Trong một CSP, nghiệm là phép gán giá trị cho các biến sao cho miền và tất cả ràng buộc được thỏa mãn. Solver không tự biết ý nghĩa nghiệp vụ của những biến đó. Ý nghĩa đến từ mô hình mà người viết xây dựng.

Có thể hình dung chuỗi xử lý qua bốn lớp:

~~~text
Dữ liệu và quy tắc nghiệp vụ
          |
          v
Mô hình biến, miền, ràng buộc, mục tiêu
          |
          v
Solver tìm phép gán
          |
          v
Bộ kiểm chứng độc lập
          |
          v
Diễn giải và phê duyệt quyết định
          |
          v
Áp dụng vào hệ thống nghiệp vụ
~~~

Mỗi lớp có trách nhiệm riêng:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Dữ liệu đầu vào | Sự thật nào được dùng để giải? | Nhân viên, kỹ năng, ca, thời gian rảnh |
| Mô hình | Sự thật và quy tắc được biểu diễn ra sao? | Mỗi ca có một người đủ kỹ năng |
| Nghiệm | Solver đã gán giá trị nào? | E17 được gán vào S03 |
| Quyết định | Có thể chấp nhận và áp dụng kết quả không? | Lịch được kiểm tra, duyệt và ghi nhận |

Solver có thể giải chính xác một mô hình sai. Ví dụ, nếu mô hình quên ràng buộc nghỉ tối thiểu giữa hai ca, solver vẫn có thể tìm ra lịch hợp lệ theo những ràng buộc còn lại nhưng vi phạm quy định lao động. Đây là lỗi mô hình hoặc dữ liệu, không phải lỗi thuật toán tìm nghiệm.

Do đó, kiểm chứng cần xem cả phép gán lẫn hợp đồng nghiệp vụ đã tạo ra mô hình.

## 2. Diễn giải biến và giá trị về ngôn ngữ nghiệp vụ

Tên biến trong mô hình thường được tối ưu cho tính toán. Người sử dụng nghiệp vụ cần thấy tên đối tượng, đơn vị, thời gian và ý nghĩa rõ ràng.

### 2.1. Lập bảng ánh xạ giữa biến và đối tượng thật

Giả sử mô hình lập lịch có biến:

~~~text
x[employee_id, shift_id] = 1
~~~

Giá trị 1 có nghĩa nhân viên được phân vào ca tương ứng; giá trị 0 có nghĩa không được phân. Khi hiển thị kết quả, không nên chỉ đưa ra ma trận số 0 và 1. Hãy ánh xạ mã về thông tin có ý nghĩa:

| Thành phần mô hình | Ý nghĩa nghiệp vụ | Thông tin cần hiển thị |
|---|---|---|
| employee_id | Nhân viên | Mã, tên, nhóm hoặc đơn vị |
| shift_id | Ca làm | Ngày, giờ bắt đầu, giờ kết thúc, địa điểm |
| x[e,s] = 1 | Phân nhân viên e vào ca s | Một dòng phân công |
| D(e) | Các lựa chọn của nhân viên | Những ca đủ điều kiện ban đầu |
| Hard constraint | Điều kiện bắt buộc | Quy tắc và kết quả kiểm tra |
| Objective value | Giá trị hàm mục tiêu | Chi phí, thời gian hoặc điểm phạt theo đơn vị |

Ánh xạ cần dựa trên khóa định danh ổn định. Không nên dùng vị trí phần tử trong mảng làm danh tính nghiệp vụ nếu thứ tự dữ liệu có thể thay đổi. Nếu solver trả về chỉ số 0, cần có bảng ánh xạ rõ ràng từ chỉ số đó sang ID nguồn.

### 2.2. Đơn vị và quy ước phải được giữ nguyên

Một con số có thể mang ý nghĩa khác nhau nếu đơn vị không rõ. Ví dụ:

- Thời lượng 4 có thể là 4 giờ, 4 phút hoặc 4 đơn vị thời gian nội bộ.
- Chi phí 120 có thể là nghìn đồng, đồng hoặc điểm phạt.
- Mức tải 0,8 có thể là tỷ lệ 80% hoặc một hệ số chưa chuẩn hóa.
- Mốc thời gian có thể được lưu theo UTC nhưng hiển thị theo múi giờ địa phương.

Khi chuyển kết quả ra báo cáo, cần ghi đơn vị và quy ước. Với lịch biểu, cần xác định múi giờ, cách xử lý giờ chuyển mùa (nếu có), khoảng thời gian đóng hay mở ở hai đầu và cách biểu diễn ca qua nửa đêm.

Ví dụ, hai ca [08:00, 12:00) và [12:00, 16:00) không chồng lấn nếu dùng khoảng nửa kín. Nếu hệ thống hiểu cả hai đầu đều đóng, thời điểm 12:00 có thể bị coi là thuộc cả hai ca. Mô hình và bộ kiểm chứng phải dùng cùng một quy ước.

### 2.3. Phân biệt không có, chưa biết và không áp dụng

Dữ liệu thiếu không nên tự động biến thành một giá trị nghiệp vụ tùy tiện. Ví dụ, kỹ năng không có trong hồ sơ có thể có nghĩa là:

- Nhân viên chưa được đánh giá kỹ năng.
- Nguồn dữ liệu chưa đồng bộ.
- Kỹ năng đó không áp dụng cho nhân viên.
- Nhân viên không có kỹ năng.

Bốn trường hợp này có thể dẫn đến chính sách khác nhau. Nếu mô hình coi mọi trường hợp thiếu là không có kỹ năng, kết quả có thể loại một nhân viên đủ năng lực. Nếu coi thiếu là đủ kỹ năng, kết quả có thể tạo phân công không an toàn.

Trước khi giải, hãy chuẩn hóa dữ liệu và quyết định cách xử lý từng trạng thái. Khi hiển thị kết quả, ghi rõ các giả định quan trọng thay vì che chúng bằng một giá trị mặc định.

## 3. Ví dụ xuyên suốt: diễn giải lịch phân công nhân viên

Một trung tâm hỗ trợ cần bố trí nhân viên vào ba ca trong ngày. Mỗi ca cần đúng một người có kỹ năng phù hợp.

Dữ liệu đầu vào:

| Nhân viên | Kỹ năng | Ca có thể làm | Ưu tiên |
|---|---|---|---|
| Linh | Triage | S1, S2 | S1 |
| Minh | Triage | S2, S3 | S2 |
| An | Support | S3 | S3 |
| Hoa | Triage, Support | S1, S2, S3 | S1, S2 |

Các ca:

| Ca | Thời gian | Kỹ năng cần có |
|---|---|---|
| S1 | 08:00–12:00 | Triage |
| S2 | 12:00–16:00 | Triage |
| S3 | 16:00–20:00 | Support |

Mô hình dùng biến nhị phân x[e,s], bằng 1 nếu nhân viên e được phân vào ca s.

Các hard constraints có thể gồm:

1. Mỗi ca có đúng một người.
2. Người được phân phải có kỹ năng cần thiết.
3. Người được phân phải có mặt trong khoảng thời gian của ca.
4. Một nhân viên không được làm hai ca chồng lấn.
5. Tổng thời lượng của nhân viên không vượt giới hạn trong ngày.

Một phần mô hình:

~~~text
For each shift s:
    sum(x[e,s] for every employee e) = 1

For each employee e:
    sum(x[e,s] for every shift s) <= 1

If employee e lacks the required skill for shift s:
    x[e,s] = 0

If employee e is unavailable for shift s:
    x[e,s] = 0
~~~

Nếu mọi ca dài bốn giờ và mỗi nhân viên chỉ được làm tối đa bốn giờ trong ngày, giới hạn một ca mỗi người cũng bảo đảm giới hạn thời lượng trong ví dụ này. Trong mô hình thật, cần kiểm tra cả tổng giờ theo tuần, nghỉ tối thiểu, ca qua ngày và quy định riêng.

Giả sử solver trả về:

~~~text
x[Linh, S1] = 1
x[Minh, S2] = 1
x[An, S3] = 1

All other x[e,s] = 0
~~~

Diễn giải cho người quản lý:

| Thời gian | Công việc | Người phụ trách | Kiểm tra chính |
|---|---|---|---|
| 08:00–12:00 | Triage | Linh | Có kỹ năng Triage, có thể làm S1 |
| 12:00–16:00 | Triage | Minh | Có kỹ năng Triage, có thể làm S2 |
| 16:00–20:00 | Support | An | Có kỹ năng Support, có thể làm S3 |

Kết quả này dễ hiểu hơn ma trận biến vì nó cho thấy ai làm gì và vào lúc nào. Tuy vậy, bảng trình bày mới là cách diễn giải. Nó chưa thay thế bước kiểm tra độc lập.

### 3.1. Giải thích vì sao một phương án được chọn

Nếu mô hình có mục tiêu giảm mức không phù hợp với nguyện vọng, cần cho biết cách tính điểm. Ví dụ, mỗi cặp nhân viên-ca có một điểm phạt:

| Nhân viên | S1 | S2 | S3 |
|---|---:|---:|---:|
| Linh | 0 | 3 | Không hợp lệ |
| Minh | Không hợp lệ | 0 | 2 |
| An | Không hợp lệ | Không hợp lệ | 0 |
| Hoa | 1 | 1 | 2 |

Các giá trị nhỏ hơn biểu thị lựa chọn phù hợp hơn. Mục tiêu có thể là:

~~~text
minimize sum(preference_penalty[e,s] * x[e,s])
~~~

Phương án Linh–S1, Minh–S2, An–S3 có tổng điểm phạt bằng 0. Điều đó cho biết nó đạt mức ưu tiên cao nhất theo bảng điểm được cung cấp. Nó không chứng minh rằng đây là lịch tốt nhất theo mọi tiêu chí khác chưa được đưa vào mô hình.

### 3.2. Diễn giải những lựa chọn không được chọn

Giá trị x[e,s] = 0 không nhất thiết có nghĩa nhân viên không muốn hoặc không thể làm ca đó. Nó có thể bằng 0 vì:

- Không đủ kỹ năng.
- Không có mặt trong khoảng thời gian đó.
- Một ràng buộc khác đã sử dụng nhân viên vào ca khác.
- Phương án đó làm mục tiêu tổng thể kém hơn.
- Solver chọn một nghiệm khác trong số nhiều nghiệm tương đương.

Báo cáo nên phân biệt lý do bị loại do hard constraint với lý do không được chọn trong nghiệm cuối. Nếu không, người đọc có thể hiểu nhầm một lựa chọn không được sử dụng thành một lựa chọn bị cấm.

## 4. Kiểm chứng lại hard constraints độc lập

Sau khi nhận nghiệm, cần chạy một bộ kiểm tra trên phép gán cuối cùng. Bộ kiểm tra nên đọc dữ liệu nguồn và kết quả đã ánh xạ, sau đó tính lại các điều kiện quan trọng.

Không nên chỉ tin cờ trạng thái “feasible” do solver trả về. Cờ đó cho biết solver tin rằng phép gán thỏa mô hình của nó. Một validator độc lập giúp phát hiện lỗi chuyển dữ liệu, lỗi ánh xạ, thiếu ràng buộc hoặc lỗi trong phần tích hợp.

### 4.1. Kiểm tra tính đầy đủ và định danh

Trước hết, xác nhận:

- Mọi biến quyết định bắt buộc đều có giá trị theo chế độ kết quả.
- Mỗi ID nhân viên và ca đều tồn tại trong snapshot dữ liệu dùng để giải.
- Không có ID trùng hoặc ID không ánh xạ được.
- Mỗi phân công chỉ xuất hiện một lần theo khóa nghiệp vụ.
- Không có giá trị nằm ngoài miền đã xác định.

Nếu mô hình dùng biến nhị phân, kiểm tra mỗi giá trị chỉ là 0 hoặc 1. Nếu dùng biến số nguyên cho ca, kiểm tra giá trị thuộc tập ca hợp lệ của nhân viên.

### 4.2. Kiểm tra mỗi ca được đáp ứng đúng số người

Với mỗi ca, đếm số phân công:

~~~text
for each shift s:
    assigned = all employees e where x[e,s] = 1
    assert count(assigned) = required_staff(s)
~~~

Nếu quy tắc yêu cầu tối thiểu hai người, điều kiện là số người lớn hơn hoặc bằng hai. Nếu yêu cầu đúng hai người, phải kiểm tra bằng hai. Hai quy tắc này khác nhau và cần phản ánh đúng chính sách vận hành.

Nếu một ca yêu cầu nhiều kỹ năng khác nhau, chỉ đếm tổng số người là chưa đủ. Cần kiểm tra số người có từng kỹ năng hoặc xác minh tập phân công đáp ứng ma trận năng lực.

### 4.3. Kiểm tra kỹ năng và chứng nhận

Với từng phân công, đối chiếu yêu cầu của công việc với hồ sơ kỹ năng:

~~~text
for each assignment (employee e, shift s):
    required = required_skills(s)
    actual = valid_skills(e, at = shift_start(s))
    assert required is subset of actual
~~~

Cần xem xét thời hạn chứng nhận. Một nhân viên có thể từng đạt chứng nhận nhưng chứng nhận đã hết hạn vào ngày làm việc. Nếu mô hình chỉ dùng một cờ has_skill mà không kiểm tra ngày hiệu lực, kết quả có thể sai về nghiệp vụ.

Một số kỹ năng có cấp độ hoặc phạm vi áp dụng. Kiểm tra “có kỹ năng” cần xét đúng mức độ và loại chứng nhận, không chỉ so sánh tên kỹ năng.

### 4.4. Kiểm tra khả dụng và chồng lấn thời gian

Một nhân viên có thể có mặt ở một ca nhưng đã được phân vào công việc khác trong cùng thời gian. Validator cần kiểm tra khoảng thời gian thực tế:

~~~text
for each employee e:
    assignments = sort_by_start_time(assignments_of(e))

    for each adjacent pair (a, b):
        assert a.end_time <= b.start_time
~~~

Nếu có thời gian di chuyển, bàn giao hoặc nghỉ bắt buộc, điều kiện phải cộng thêm khoảng đệm. Ví dụ, nếu cần ít nhất 30 phút nghỉ giữa hai ca:

~~~text
a.end_time + 30 minutes <= b.start_time
~~~

Không nên chỉ kiểm tra hai ca có cùng mã ngày hay không. Ca qua nửa đêm cần được chuyển thành mốc thời gian đầy đủ trước khi so sánh.

### 4.5. Kiểm tra giới hạn tổng hợp

Một số ràng buộc không thể xác minh chỉ bằng từng phân công riêng lẻ. Ví dụ:

- Tổng giờ làm trong ngày hoặc tuần.
- Số ca đêm liên tiếp.
- Số lần trực cuối tuần trong một chu kỳ.
- Tổng chi phí nhân công.
- Sức chứa tài nguyên theo từng khoảng thời gian.
- Số công việc phụ thuộc đã được thực hiện trước công việc kế tiếp.

Validator cần nhóm theo đúng phạm vi của quy tắc. Nếu giới hạn giờ là theo tuần, kiểm tra riêng từng ngày sẽ không phát hiện một tuần làm quá giờ.

### 4.6. Bảng kiểm chứng theo nhóm điều kiện

| Nhóm điều kiện | Cách kiểm tra lại | Ví dụ lỗi cần phát hiện |
|---|---|---|
| Tính đầy đủ | So sánh số lượng biến và kết quả bắt buộc | Ca chưa có người |
| Định danh | Kiểm tra ID tồn tại, không trùng | Nhân viên không có trong nguồn |
| Kỹ năng | Đối chiếu kỹ năng và hạn chứng nhận | Người chưa đủ chứng nhận |
| Khả dụng | So sánh với lịch nghỉ và thời gian rảnh | Phân công vào ngày nghỉ |
| Không chồng lấn | So sánh khoảng thời gian | Hai ca cùng giờ |
| Nghỉ tối thiểu | Tính khoảng cách giữa hai ca | Thời gian nghỉ quá ngắn |
| Giới hạn tổng hợp | Cộng giờ, ca, tải hoặc chi phí | Vượt hạn mức tuần |
| Phụ thuộc | Kiểm tra thứ tự và điều kiện tiên quyết | Công việc sau chạy trước công việc trước |
| Tài nguyên | Tính tải theo từng thời điểm | Vượt sức chứa |
| Mục tiêu | Tính lại hàm mục tiêu | Báo cáo điểm sai |

Validator nên trả kết quả theo từng điều kiện, không chỉ trả một boolean chung. Khi phát hiện vi phạm, cần chỉ rõ đối tượng, thời điểm, quy tắc và giá trị liên quan.

## 5. Tách kiểm chứng nghiệm khỏi kiểm chứng mô hình

Một validator độc lập có thể xác nhận phép gán thỏa các điều kiện nghiệp vụ được mã hóa trong validator. Nhưng nếu validator và solver cùng bỏ sót một quy tắc, cả hai vẫn có thể đồng ý với một kết quả sai.

Vì vậy, cần kiểm tra hai lớp khác nhau.

### 5.1. Kiểm chứng nghiệm

Kiểm tra nghiệm cụ thể có thỏa quy tắc hay không:

- Mỗi ca có đủ người.
- Người được phân đủ kỹ năng.
- Không có ca chồng lấn.
- Tổng giờ không vượt giới hạn.
- Các phụ thuộc và thứ tự đều đúng.

Đây là kiểm tra trên một kết quả đã có.

### 5.2. Kiểm chứng mô hình

Kiểm tra mô hình có phản ánh đúng chính sách và dữ liệu hay không:

- Có quy tắc nghiệp vụ nào chưa được đưa vào?
- Một điều kiện là hard hay soft?
- Phạm vi tính giới hạn là ngày, tuần hay chu kỳ khác?
- Các đơn vị và quy ước thời gian có nhất quán không?
- Có dữ liệu thiếu hoặc đến muộn không?
- Biểu thức ràng buộc có đúng chiều không?
- Có vô tình dùng điều kiện một chiều thay cho quan hệ hai chiều?
- Có biến nào bị bỏ khỏi một ràng buộc cần áp dụng không?

Ví dụ, validator xác nhận mọi nhân viên có tối đa một ca mỗi ngày. Nhưng chính sách thật là tối đa 40 giờ mỗi tuần. Validator đã kiểm tra đúng quy tắc được viết, nhưng quy tắc đó chưa đủ để bảo đảm chính sách thật.

### 5.3. Tránh lỗi chung giữa solver và validator

Nếu solver và validator dùng chung một hàm kiểm tra nhưng hàm đó viết sai, hai bên có thể cùng chấp nhận kết quả sai. Với những điều kiện quan trọng, nên dùng cách tính độc lập hoặc một biểu diễn khác để đối chiếu.

Ví dụ, solver có thể dùng ràng buộc tuyến tính để giới hạn tổng giờ. Validator có thể lấy danh sách phân công đã xuất, tính tổng thời lượng theo nhân viên bằng một hàm độc lập rồi so sánh với giới hạn từ chính sách. Hai cách kiểm tra nên được review và kiểm thử riêng.

Đối với bài toán nhỏ, có thể liệt kê tất cả phép gán bằng một cách đơn giản, rồi so sánh tập nghiệm với solver. Đây là cách hữu ích để phát hiện lỗi mô hình và lỗi lan truyền trong phạm vi dữ liệu kiểm thử nhỏ.

## 6. Đọc kết quả tối ưu đúng cách

Một solver tối ưu thường trả về nhiều thông tin hơn phép gán. Người đọc cần phân biệt nghiệm khả thi, nghiệm tốt nhất hiện tại, trạng thái tối ưu đã được chứng minh và giới hạn tìm kiếm.

### 6.1. Feasible không đồng nghĩa với optimal

- **Feasible:** đã tìm được ít nhất một phép gán thỏa các hard constraints.
- **Optimal:** solver đã chứng minh không có nghiệm nào tốt hơn theo hàm mục tiêu đã khai báo.
- **Best known:** nghiệm tốt nhất được tìm thấy cho đến hiện tại; có thể chưa chứng minh tối ưu.
- **Infeasible:** solver đã chứng minh không tồn tại phép gán thỏa mô hình.
- **Unknown hoặc chưa kết luận:** solver dừng do giới hạn hoặc chưa đủ thông tin để kết luận.

Nếu solver bị timeout sau khi tìm được một lịch hợp lệ, lịch đó vẫn có thể sử dụng nếu chính sách cho phép, nhưng không nên báo nó là tối ưu đã được chứng minh.

### 6.2. Objective value phải có đơn vị và cách giải thích

Giả sử mục tiêu là:

~~~text
minimize:
    labor_cost
    + 5 * preference_penalty
    + 20 * overtime_penalty
~~~

Giá trị mục tiêu là tổng có trọng số của các thành phần. Nếu chỉ hiển thị “objective = 42”, người quản lý khó biết 42 đại diện cho điều gì.

Nên phân rã:

| Thành phần | Giá trị | Ý nghĩa |
|---|---:|---|
| Chi phí nhân công | 30 | Chi phí theo đơn vị tiền đã chọn |
| Điểm không phù hợp nguyện vọng | 2 | Số điểm phạt |
| Phạt làm thêm | 0 | Không phát sinh làm thêm |
| Tổng có trọng số | 40 | Giá trị solver tối thiểu hóa |

Cần ghi rõ trọng số và đơn vị. Nếu cộng tiền với điểm phạt mà không giải thích cách quy đổi, người dùng có thể hiểu nhầm objective là chi phí tiền tệ thực.

### 6.3. Weighted objective có thể che khuất đánh đổi

Một hàm mục tiêu có trọng số cho phép đánh đổi giữa nhiều tiêu chí. Ví dụ, giảm chi phí có thể làm một nhân viên nhận nhiều ca ít mong muốn hơn. Trọng số quyết định mức độ ưu tiên của các tiêu chí.

Nếu tiêu chí có thứ bậc bắt buộc, có thể dùng tối ưu từ điển (lexicographic optimization): tối ưu tiêu chí ưu tiên cao trước, sau đó mới tối ưu tiêu chí tiếp theo trong phạm vi giữ nguyên kết quả ưu tiên trước.

Ví dụ thứ tự:

1. Không vi phạm hard constraints.
2. Giảm số ca thiếu người xuống thấp nhất.
3. Giảm giờ làm thêm.
4. Giảm chi phí.
5. Tối đa hóa mức phù hợp nguyện vọng.

Nếu ca thiếu người thực ra không được phép, nó phải là hard constraint thay vì chỉ là mục tiêu. Nếu nghiệp vụ cho phép thiếu người trong trường hợp khẩn cấp, có thể mô hình hóa slack variable và phạt rất cao, nhưng kết quả cần được gắn cờ để phê duyệt.

### 6.4. Optimal chỉ có nghĩa theo mô hình và dữ liệu hiện tại

Một kết quả optimal chỉ tối ưu theo:

- Các biến và miền đã khai báo.
- Các hard constraints đã đưa vào.
- Hàm mục tiêu và trọng số đã chọn.
- Dữ liệu đầu vào tại thời điểm giải.
- Phiên bản solver và các giới hạn thực thi có liên quan.

Nó không chứng minh phương án tốt nhất cho mọi tiêu chí kinh doanh chưa được mô hình hóa. Nếu mô hình không có tiêu chí công bằng, kết quả optimal không có nghĩa lịch công bằng. Nếu dữ liệu không có thời gian di chuyển, kết quả optimal không bảo đảm nhân viên có thể di chuyển kịp giữa hai địa điểm.

## 7. Nhiều nghiệm và cách chọn phương án có thể chấp nhận

Một CSP có thể có nhiều nghiệm cùng thỏa các hard constraints. Một bài toán tối ưu cũng có thể có nhiều nghiệm cùng đạt giá trị mục tiêu tốt nhất.

Nếu chỉ yêu cầu một nghiệm, solver có thể trả về nghiệm đầu tiên tìm được. Thứ tự tìm kiếm có thể thay đổi theo phiên bản solver, chiến lược phân nhánh, thứ tự dữ liệu hoặc cấu hình chạy.

Cần quyết định nghiệp vụ muốn:

- Nhận một nghiệm hợp lệ bất kỳ.
- Nhận tất cả nghiệm trong giới hạn.
- Nhận một nghiệm tối ưu.
- Nhận một danh sách vài phương án tốt để con người lựa chọn.
- Ưu tiên ổn định so với lịch đã công bố trước đó.

### 7.1. Tie-break phải được khai báo

Nếu hai lịch có cùng chi phí, có thể thêm tiêu chí phụ như giảm thay đổi so với lịch cũ hoặc ưu tiên luân phiên cuối tuần. Tiêu chí phụ phải được mô tả rõ để người dùng hiểu tại sao solver chọn lịch A thay vì lịch B.

Không nên dùng thứ tự ID hoặc thứ tự hàng trong database làm tiêu chí phá hòa một cách vô tình. Nếu thứ tự đó không có ý nghĩa nghiệp vụ, kết quả có thể thay đổi khi dữ liệu được sắp xếp khác.

### 7.2. Tính ổn định giữa các lần giải

Khi giải lại lịch mỗi ngày, một thay đổi nhỏ trong dữ liệu có thể làm nhiều nhân viên bị đổi ca dù chỉ một ca mới được thêm. Nếu ổn định là yêu cầu, mô hình có thể thêm mục tiêu giảm số thay đổi so với lịch đã công bố.

Tuy nhiên, không nên giữ lịch cũ bằng mọi giá. Các ràng buộc an toàn, kỹ năng, nghỉ ngơi và khả dụng vẫn phải được đáp ứng. Tính ổn định thường là soft objective sau các hard constraints.

### 7.3. Công bằng cần được định nghĩa cụ thể

“Công bằng” có thể có nhiều nghĩa:

- Tổng số ca cuối tuần cân bằng.
- Giờ làm thêm phân bố đồng đều.
- Số ca đêm được luân phiên.
- Nhân viên có cùng vai trò nhận mức tải tương đương.
- Nguyện vọng cá nhân được tôn trọng theo một chính sách minh bạch.

Nếu chỉ tối thiểu hóa tổng chi phí, solver không tự hiểu công bằng. Cần chọn chỉ số, nhóm so sánh, khoảng thời gian và cách xử lý ngoại lệ trước khi đưa thành ràng buộc hoặc mục tiêu.

## 8. Khi solver báo vô nghiệm hoặc chưa kết luận

Một kết quả không có nghiệm cần được diễn giải cẩn thận. Có ít nhất ba tình huống khác nhau:

1. **Mô hình thực sự vô nghiệm:** solver đã chứng minh không có phép gán nào thỏa tất cả hard constraints.
2. **Chưa tìm được nghiệm:** solver dừng vì timeout, giới hạn nút hoặc tài nguyên; chưa thể kết luận có hay không có nghiệm.
3. **Dữ liệu hoặc mô hình không hợp lệ:** đầu vào thiếu, sai kiểu, miền rỗng ngay từ đầu hoặc quy tắc không nhất quán.

Không nên hiển thị cả ba trường hợp bằng một thông báo chung “không thể xếp lịch”.

### 8.1. Tìm nguyên nhân xung đột

Nếu solver hỗ trợ unsatisfiable core hoặc conflict explanation, có thể dùng nó để tìm một tập ràng buộc cùng gây ra mâu thuẫn. Một tập xung đột giúp người thiết kế hiểu những điều kiện nào không thể đồng thời thỏa mãn.

Ví dụ:

- Ca S1 bắt buộc có người có chứng nhận X.
- Chỉ nhân viên A có chứng nhận X còn hiệu lực.
- A không khả dụng trong thời gian S1.
- Không có nhân viên thay thế.

Những dữ kiện này có thể giải thích vì sao S1 không thể được lấp đầy.

Một unsat core không nhất thiết là tập xung đột nhỏ nhất và cũng không tự nói quy tắc nào nên thay đổi. Nó là bằng chứng kỹ thuật để hỗ trợ chẩn đoán, còn quyết định nới lỏng chính sách thuộc về người có thẩm quyền nghiệp vụ.

### 8.2. Chỉ nới lỏng điều kiện theo chính sách được duyệt

Khi bài toán vô nghiệm, không nên tự động bỏ một hard constraint chỉ để solver trả về nghiệm. Cần phân loại:

- Điều kiện pháp lý, an toàn hoặc bảo mật: không được nới tùy tiện.
- Điều kiện hợp đồng hoặc SLA: chỉ thay đổi theo quy trình phê duyệt.
- Điều kiện vận hành có ngoại lệ: có thể dùng biến slack hoặc chế độ khẩn cấp nếu chính sách cho phép.
- Sở thích cá nhân: có thể là soft constraints nếu đã được thống nhất.

Nếu dùng slack variable, kết quả cần cho biết chính xác điều kiện nào bị nới, mức độ nới và ai phê duyệt. Một nghiệm có vi phạm được chấp thuận phải được gắn trạng thái riêng, không nên báo như nghiệm hoàn toàn thỏa mọi hard constraints.

### 8.3. Unknown không phải infeasible

Nếu solver dừng vì giới hạn, có thể trả trạng thái unknown, feasible-but-not-proven-optimal hoặc best-known tùy API. Báo cáo nên kèm:

- Thời gian đã chạy.
- Giới hạn dừng.
- Đã tìm được nghiệm khả thi chưa.
- Giá trị mục tiêu tốt nhất đã tìm thấy.
- Cận tốt nhất nếu solver cung cấp.
- Khoảng cách tối ưu (optimality gap) nếu có ý nghĩa với loại bài toán.

Những thông tin này giúp người dùng quyết định có thể sử dụng nghiệm hiện tại, cần tăng thời gian giải hay cần điều chỉnh mô hình.

## 9. Kiểm tra dữ liệu có còn mới trước khi áp dụng nghiệm

Nghiệm chỉ phản ánh snapshot dữ liệu mà solver đã dùng. Trong thời gian giải, một nhân viên có thể xin nghỉ, thiết bị có thể hỏng, đơn hàng có thể bị hủy hoặc một tài nguyên có thể được đặt bởi hệ thống khác.

Đây là vấn đề stale solution và time-of-check to time-of-use (TOCTOU): điều kiện đúng lúc kiểm tra có thể không còn đúng lúc thực hiện.

### 9.1. Gắn phiên bản hoặc dấu vân tay cho dữ liệu đầu vào

Mỗi lần giải nên lưu:

- Thời điểm chụp dữ liệu.
- Phiên bản hoặc revision của các bảng nguồn.
- ID của các đối tượng liên quan.
- Phiên bản mô hình và bộ quy tắc.
- Các tham số và cấu hình solver.

Khi chuẩn bị áp dụng nghiệm, so sánh phiên bản hiện tại với snapshot. Nếu dữ liệu liên quan đã thay đổi, có thể cần kiểm chứng lại hoặc giải lại.

### 9.2. Revalidate ngay trước khi commit

Không nên chỉ kiểm tra dữ liệu một lần trước khi chạy solver. Trước khi ghi lịch hoặc đặt tài nguyên, hãy xác minh các điều kiện có thể thay đổi:

- Người được phân vẫn còn khả dụng.
- Chứng nhận vẫn có hiệu lực.
- Tài nguyên vẫn còn.
- Đối tượng chưa bị hủy hoặc thay đổi trạng thái.
- Các phụ thuộc vẫn hoàn thành.
- Không có lịch hoặc reservation mới xung đột.

Nếu có thể, dùng transaction, optimistic concurrency version hoặc thao tác cập nhật có điều kiện để việc kiểm tra và ghi nhận được bảo vệ trước thay đổi đồng thời.

### 9.3. Khi dữ liệu thay đổi, xác định phạm vi cần giải lại

Một thay đổi có thể chỉ ảnh hưởng một phần mô hình hoặc làm thay đổi toàn bộ nghiệm. Solver hỗ trợ incremental solving có thể tận dụng trạng thái trước, nhưng vẫn phải kiểm tra các ràng buộc liên quan.

Ví dụ, một nhân viên hủy ca S2 có thể chỉ ảnh hưởng các ca gần đó nếu không có ràng buộc tổng hợp theo tuần. Nhưng nếu mô hình có giới hạn số ca đêm trong cả tháng, thay đổi đó có thể ảnh hưởng nhiều ngày. Phạm vi giải lại phải dựa trên phụ thuộc trong mô hình, không chỉ dựa vào đối tượng vừa thay đổi.

## 10. Từ nghiệm đến hành động có kiểm soát

Một phép gán được kiểm chứng vẫn chưa nên tự động gây tác dụng phụ nếu hệ thống yêu cầu phê duyệt hoặc có rủi ro khi ghi nhận.

Một quy trình áp dụng kết quả có thể gồm:

1. Lưu nghiệm ở trạng thái nháp.
2. Chạy validator độc lập và lưu kết quả kiểm tra.
3. Tạo báo cáo giải thích theo nghiệp vụ.
4. Yêu cầu người có thẩm quyền phê duyệt nếu chính sách cần.
5. Revalidate dữ liệu và phiên bản trước khi commit.
6. Ghi nhận quyết định bằng transaction hoặc thao tác có điều kiện.
7. Phát sự kiện thông qua outbox hoặc cơ chế tin cậy.
8. Theo dõi kết quả và hỗ trợ rollback hoặc giải lại khi có lỗi.

### 10.1. Không trộn kết quả solver với thao tác ghi dữ liệu

Solver nên trả về dữ liệu kết quả. Một thành phần điều phối riêng chịu trách nhiệm ghi lịch, tạo reservation hoặc gửi thông báo.

Việc tách này giúp:

- Chạy thử nghiệm mà không làm thay đổi hệ thống thật.
- So sánh nhiều phương án trước khi phê duyệt.
- Kiểm thử validator mà không cần gọi dịch vụ bên ngoài.
- Kiểm soát transaction, retry và idempotency.
- Lưu dấu vết ai đã phê duyệt và ai đã áp dụng kết quả.

### 10.2. Idempotency và xử lý gửi lại

Nếu một request áp dụng lịch bị timeout, client có thể không biết lịch đã được ghi hay chưa. Một lần retry có thể tạo bản ghi trùng hoặc phát thông báo lặp nếu không có định danh ổn định.

Có thể gán decision_id hoặc application_id cho lần áp dụng. Database dùng unique constraint để ngăn cùng một quyết định được áp dụng hai lần ngoài ý muốn. Nếu cần phát sự kiện, transactional outbox giúp đồng bộ việc ghi trạng thái với việc phát thông điệp; consumer vẫn cần xử lý duplicate an toàn.

### 10.3. Ghi nhận phần thành công và phần thất bại

Trong bài toán phân tán, không phải mọi hành động đều hoàn tất cùng lúc. Một số reservation có thể thành công trong khi dịch vụ khác thất bại. Hệ thống cần trạng thái rõ ràng như:

- Draft: nghiệm mới được tạo.
- Validated: validator đã xác nhận.
- Pending approval: đang chờ phê duyệt.
- Approved: được phép áp dụng.
- Applying: đang thực hiện.
- Applied: đã ghi nhận thành công.
- Partially applied: một phần hành động thành công.
- Failed hoặc needs reconciliation: cần xử lý lỗi hoặc đối soát.

Không nên đánh dấu toàn bộ quyết định là Applied chỉ vì một phần thao tác đã hoàn thành.

## 11. Báo cáo nghiệm cần giúp người đọc hiểu và kiểm tra

Một báo cáo hữu ích không chỉ liệt kê phép gán. Nó cần cho biết nghiệm đến từ dữ liệu nào, mô hình nào, trạng thái giải ra sao và các kiểm tra nghiệp vụ đã đạt hay chưa.

Một cấu trúc báo cáo có thể gồm:

| Trường | Nội dung |
|---|---|
| solution_id | Định danh lần giải |
| created_at | Thời điểm tạo nghiệm |
| input_snapshot | Phiên bản hoặc dấu vân tay dữ liệu |
| model_version | Phiên bản mô hình và quy tắc |
| solver_status | Feasible, optimal, infeasible hoặc unknown |
| objective_value | Giá trị mục tiêu và các thành phần |
| best_bound / gap | Cận và khoảng cách tối ưu nếu có |
| assignments | Các quyết định đã ánh xạ sang đối tượng nghiệp vụ |
| hard_constraint_checks | Kết quả kiểm tra từng điều kiện bắt buộc |
| soft_constraint_scores | Các tiêu chí mềm và mức vi phạm |
| assumptions | Các giả định đầu vào quan trọng |
| approval_status | Trạng thái phê duyệt |
| application_status | Trạng thái ghi nhận vào hệ thống |

Với mỗi vi phạm hoặc cảnh báo, cần có chi tiết đủ để người đọc hành động: quy tắc nào, đối tượng nào, thời điểm nào, giá trị thực tế và giới hạn được phép.

### 11.1. Giải thích kết luận bằng bằng chứng

Một lời giải thích tốt có thể nói:

- Ca S1 được giao cho Linh vì Linh có chứng nhận Triage còn hiệu lực và khả dụng trong toàn bộ ca.
- Ca S2 được giao cho Minh vì Minh đủ kỹ năng và không có ca khác chồng lấn.
- Ca S3 được giao cho An vì An có kỹ năng Support, khả dụng và có điểm ưu tiên 0; Hoa cũng đủ kỹ năng và khả dụng nhưng có điểm phạt cao hơn cho ca này.
- Tổng số giờ của mỗi người nằm trong giới hạn đã khai báo.
- Mục tiêu đạt giá trị 0 theo bảng điểm ưu tiên.

Cần phân biệt lý do trực tiếp từ dữ liệu với suy đoán. Nếu mô hình không có quy tắc giải thích vì sao một lựa chọn bị loại, báo cáo không nên tự bịa một lý do chỉ dựa trên kết quả cuối.

### 11.2. Giải thích theo phiên bản quy tắc

Nếu chính sách thay đổi, cùng một dữ liệu có thể cho kết quả khác. Báo cáo cần lưu phiên bản quy tắc và cấu hình mục tiêu để có thể tái hiện hoặc giải thích quyết định cũ.

Khi có yêu cầu audit, cần truy ngược được:

- Dữ liệu nào được dùng.
- Quy tắc nào có hiệu lực.
- Solver trả trạng thái gì.
- Validator đã kiểm tra những gì.
- Ai đã phê duyệt.
- Hành động nào đã được áp dụng.

## 12. Kiểm thử mô hình, validator và quy trình áp dụng

Kiểm thử không nên dừng ở việc solver trả về một nghiệm. Cần có các lớp kiểm tra độc lập.

### 12.1. Kiểm thử từng hard constraint

Với mỗi điều kiện bắt buộc, tạo ít nhất:

- Một trường hợp hợp lệ.
- Một trường hợp vi phạm rõ ràng.
- Một trường hợp ở biên.
- Một trường hợp dữ liệu thiếu hoặc không xác định nếu có thể xảy ra.

Ví dụ với nghỉ tối thiểu 30 phút:

- Ca trước kết thúc 11:30, ca sau bắt đầu 12:00: hợp lệ.
- Ca trước kết thúc 11:45, ca sau bắt đầu 12:00: vi phạm.
- Ca qua nửa đêm: kiểm tra bằng mốc thời gian đầy đủ.
- Mốc thời gian thiếu múi giờ: phải bị từ chối hoặc chuẩn hóa theo hợp đồng.

### 12.2. Kiểm thử validator bằng dữ liệu độc lập

Tạo các phép gán giả lập có chủ đích:

- Thiếu một ca.
- Một ca có hai người khi chỉ cần một.
- Người không đủ kỹ năng.
- Hai ca chồng lấn.
- Vượt giới hạn giờ tuần.
- Dùng chứng nhận hết hạn.
- Dữ liệu có ID không tồn tại.

Validator phải báo đúng quy tắc và đối tượng vi phạm. Nên kiểm tra cả trường hợp một phép gán vi phạm nhiều điều kiện để bảo đảm báo cáo không dừng ở lỗi đầu tiên nếu mục tiêu là chẩn đoán đầy đủ.

### 12.3. Kiểm thử bằng brute force trên mô hình nhỏ

Với miền nhỏ, có thể liệt kê mọi phép gán bằng một chương trình đơn giản. So sánh kết quả với solver giúp phát hiện sai lệch:

- Solver báo infeasible nhưng brute force tìm thấy nghiệm.
- Solver trả nghiệm vi phạm một hard constraint.
- Tập nghiệm bị thiếu khi yêu cầu liệt kê tất cả.
- Hàm mục tiêu được tính khác nhau giữa hai cách.

Brute force không thay thế kiểm thử trên dữ liệu lớn, nhưng là oracle hữu ích cho các mô hình nhỏ.

### 12.4. Kiểm thử trạng thái dừng và tối ưu

Tạo tình huống solver dừng ở các trạng thái khác nhau:

| Tình huống | Kết quả mong đợi |
|---|---|
| Tìm được nghiệm và chứng minh tối ưu | Báo optimal |
| Tìm được nghiệm nhưng hết thời gian trước khi chứng minh | Báo feasible hoặc best-known, chưa optimal |
| Chứng minh không có nghiệm | Báo infeasible |
| Hết thời gian mà chưa có nghiệm | Báo unknown hoặc trạng thái tương đương |
| Có nhiều nghiệm cùng mục tiêu | Áp dụng tie-break đã khai báo hoặc báo nhiều phương án |

### 12.5. Kiểm thử thay đổi dữ liệu giữa solve và apply

Giả lập trường hợp:

1. Solver tạo lịch dựa trên dữ liệu snapshot V1.
2. Một nhân viên xin nghỉ và dữ liệu chuyển sang V2.
3. Hệ thống chuẩn bị áp dụng nghiệm V1.

Kết quả mong đợi là revalidation phát hiện thay đổi liên quan và ngăn áp dụng mù quáng. Hệ thống có thể yêu cầu giải lại hoặc chuyển sang quy trình phê duyệt ngoại lệ.

## 13. Những lỗi thường gặp khi diễn giải và kiểm chứng nghiệm

- **Hiển thị mã biến mà không có ánh xạ nghiệp vụ:** người dùng không hiểu quyết định đang áp dụng cho ai hoặc tài nguyên nào.
- **Nhầm feasible với optimal:** có nghiệm hợp lệ không có nghĩa đã chứng minh tối ưu.
- **Coi objective là thước đo chất lượng tuyệt đối:** kết quả chỉ tối ưu theo tiêu chí và trọng số được khai báo.
- **Không kiểm tra lại hard constraints:** lỗi ánh xạ hoặc thiếu quy tắc có thể lọt qua dù solver báo feasible.
- **Dùng chung logic kiểm tra ở solver và validator:** cùng một lỗi triển khai có thể khiến cả hai cùng chấp nhận kết quả sai.
- **Bỏ qua đơn vị và múi giờ:** thời lượng, chi phí hoặc khoảng thời gian có thể được diễn giải sai.
- **Coi một nghiệm đầu tiên là duy nhất:** solver có thể tìm thấy nhiều nghiệm khác nhau.
- **Nới hard constraint để có nghiệm mà không phê duyệt:** kết quả có thể vi phạm an toàn, pháp lý hoặc hợp đồng.
- **Dùng dữ liệu cũ để áp dụng:** điều kiện đã thay đổi sau khi giải.
- **Ghi tác dụng phụ ngay khi solver trả kết quả:** khó thử nhiều phương án, phê duyệt và retry an toàn.
- **Không lưu phiên bản dữ liệu và mô hình:** không thể giải thích hoặc tái hiện quyết định cũ.
- **Đánh dấu Applied khi mới thành công một phần:** trạng thái vận hành không phản ánh đúng kết quả thực tế.

## 14. Quy trình chuẩn từ solve đến quyết định

Có thể áp dụng trình tự sau cho hệ thống lập lịch, phân bổ tài nguyên, định tuyến hoặc lựa chọn phương án:

1. **Chụp dữ liệu đầu vào.** Xác định nguồn, phiên bản, thời điểm và các giả định.
2. **Tạo mô hình có phiên bản.** Ghi lại biến, miền, hard constraints, soft constraints và hàm mục tiêu.
3. **Chạy solver.** Lưu trạng thái giải, phép gán, objective, bound và thông tin giới hạn.
4. **Ánh xạ nghiệm.** Chuyển ID và giá trị nội bộ thành tên đối tượng, thời gian, đơn vị và hành động nghiệp vụ.
5. **Kiểm tra độc lập.** Chạy validator trên dữ liệu nguồn và phép gán đã ánh xạ; báo cáo từng điều kiện.
6. **Diễn giải đánh đổi.** Giải thích tiêu chí mục tiêu, giả định, các lựa chọn không được chọn và những điểm còn chưa chắc chắn.
7. **Phê duyệt.** Yêu cầu đúng vai trò phê duyệt khi chính sách hoặc mức rủi ro đòi hỏi.
8. **Kiểm tra dữ liệu mới nhất.** Revalidate các điều kiện có thể thay đổi kể từ lúc solve.
9. **Áp dụng có kiểm soát.** Dùng transaction, version check, idempotency và outbox phù hợp.
10. **Đối soát và lưu audit.** Ghi trạng thái thực tế, lỗi từng phần, phiên bản và bằng chứng kiểm tra.

## 15. Nguyên tắc ghi nhớ

Nghiệm của solver là một phép gán thỏa mô hình. Để biến nó thành quyết định nghiệp vụ, cần ánh xạ các biến về đối tượng thật, giữ đúng đơn vị và quy ước, kiểm tra độc lập mọi hard constraints và giải thích mục tiêu theo đúng tiêu chí đã khai báo.

Một kết quả feasible chưa chắc optimal; một kết quả optimal chỉ tối ưu trong phạm vi mô hình và dữ liệu hiện tại. Khi solver báo vô nghiệm hoặc chưa kết luận, cần phân biệt bằng chứng vô nghiệm với việc hết thời gian hoặc dữ liệu không hợp lệ. Trước khi áp dụng, hãy kiểm tra dữ liệu còn mới, quyền phê duyệt và khả năng thực thi an toàn.

**Solver tìm phép gán; validator kiểm tra điều kiện; người chịu trách nhiệm nghiệp vụ diễn giải và quyết định áp dụng.** Tách rõ ba vai trò giúp kết quả có thể giải thích, kiểm chứng, kiểm toán và sử dụng một cách đáng tin cậy.
