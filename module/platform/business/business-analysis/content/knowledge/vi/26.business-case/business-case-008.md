# Phân tích độ nhạy với các giả định ảnh hưởng lớn

Một kết quả NPV dương hoặc một phương án đứng đầu bảng so sánh có thể thay đổi khi lợi ích đến muộn, công sức tích hợp tăng hoặc phần tiết kiệm không trở thành tiền. Phân tích độ nhạy giúp xác định giả định nào có thể làm đổi kết luận và cần được kiểm chứng trước khi cam kết.

Trong Business Analysis, công việc này bắt đầu từ mô hình tạo giá trị và dữ liệu đầu vào. BA cần chỉ rõ mệnh đề đang được thử, phạm vi được giữ nguyên, phần tính toán bị ảnh hưởng và bằng chứng có thể làm giảm điều chưa biết. Một bảng nhiều số nhưng không cho thấy hành động tiếp theo chưa giúp người ra quyết định.

Bài dùng tình huống duyệt phiếu để minh họa. Toàn bộ dòng tiền, chi phí, lợi ích, tỷ lệ chiết khấu và biên thay đổi bổ sung là **giả định học tập**, không phải báo giá, dự báo đã được xác nhận, SLA hay mục tiêu của một tổ chức. Các phép tính hỗ trợ việc học phương pháp, không chứng minh một giải pháp đã tạo giá trị vận hành.

## 1. Phân tích độ nhạy trả lời câu hỏi nào?

Câu hỏi chính là:

> Nếu một giả định thay đổi trong phạm vi được nêu, kết quả và khuyến nghị có thay đổi không?

Có thể kiểm tra ba loại kết luận:

| Kết luận đang xét | Câu hỏi độ nhạy |
|---|---|
| Một chỉ số đạt điều kiện đã chọn | Đầu vào phải đổi bao nhiêu để chỉ số chạm ngưỡng? |
| Một phương án đang hấp dẫn hơn phương án khác | Khi nào thứ tự ưu tiên đổi nếu cùng cơ sở so sánh? |
| Một bước tiếp theo có đủ căn cứ | Điều chưa biết nào cần làm rõ trước để tránh chọn sai phạm vi? |

Phân tích độ nhạy và tính giá trị làm đổi kết luận là những cách được dùng trong thẩm định phương án. Mục đích là xem kết quả chịu ảnh hưởng thế nào khi giả định quan trọng đổi, chứ không chỉ trình bày một ước lượng trung tâm. [HM Treasury — The Green Book, mục Sensitivity analysis and switching values](https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026)

Bài áp dụng ý tưởng phương pháp vào mô hình giả lập của doanh nghiệp. Các quy định, tỷ lệ hoặc điều kiện thẩm định của một bối cảnh khác không tự trở thành yêu cầu của tình huống này.

### Phân biệt ba cách phân tích

| Cách | Điều thay đổi | Điều có thể kết luận |
|---|---|---|
| Độ nhạy từng biến | Một đầu vào, các đầu vào độc lập còn lại giữ nguyên; công thức phụ thuộc vẫn được tính lại | Kết quả nhạy thế nào với đầu vào đó trong khoảng thử |
| Kịch bản | Một tổ hợp giả định thay đổi theo cùng một câu chuyện có lý do | Kết quả của tổ hợp có điều kiện |
| Phân tích xác suất | Dùng phân phối và quan hệ phụ thuộc có căn cứ | Những kết quả xác suất trong phạm vi mô hình |

Ba hàng này không thay thế nhau. “Lợi ích thấp hơn 20%” là một kịch bản đầu vào, không có nghĩa có 20% xác suất xảy ra. Ba kịch bản thuận lợi/cơ sở/bất lợi cũng không tự có xác suất bằng nhau.

Nếu chưa có cơ sở xác suất, có thể vẫn làm tốt phân tích độ nhạy. Không cần tự gán phần trăm khả năng để tài liệu có vẻ chính xác hơn.

## 2. Giữ điều kiện bắt buộc ngoài phạm vi đánh đổi tài chính

Quy tắc duyệt phiếu đã xác nhận:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mức cải thiện bắt buộc, SLA, danh sách chứng từ hoặc tỷ lệ lợi tức được xác nhận.

Không coi R1–R4 là các biến có thể thay tùy ý để tăng lợi ích. Ví dụ, bỏ kiểm tra chứng từ để rút ngắn một bước sẽ thay đổi nghĩa vụ, không chỉ thay một tham số của cùng phương án.

Với phiếu 20 triệu hợp lệ và đủ chứng từ, cấp đúng là giám đốc. Một bảng độ nhạy tốt không làm phương án giao sai cấp trở thành phù hợp nhờ chi phí thấp.

Nếu số tiền không nguyên dương, phải dừng ở R1. Nếu tiền hợp lệ nhưng thiếu chứng từ, phải trả lại trước khi chọn cấp; phản hồi cuối “cần bổ sung” chưa chứng minh chưa chọn cấp trước đó. Với trạng thái chứng từ chưa xác minh được, cần làm rõ hợp đồng xử lý, không tự coi đủ hoặc thiếu.

Trước khi so tài chính, cần đủ bằng chứng phương án đáp ứng nghĩa vụ của phạm vi đang đánh giá. Nếu chưa đáp ứng, ghi khoảng trống và bước khắc phục/kiểm chứng; không bù bằng một NPV thuận lợi.

## 3. Lập danh mục giả định theo cơ chế tạo giá trị

Không chỉ chọn các số lớn trong bảng chi phí. Một giả định không có giá trị tiền trực tiếp vẫn có thể quyết định mô hình có đúng hay không.

| Nhóm giả định | Ví dụ cần kiểm tra | Loại ảnh hưởng |
|---|---|---|
| Quy mô | Bao nhiêu phiếu thuộc phạm vi và bao nhiêu lượt tính phí thực tế? | Lợi ích và chi phí theo khối lượng |
| Cách sử dụng | Người dùng có làm việc qua luồng đã thiết kế không? | Mức lợi ích thực hiện được |
| Dữ liệu | Có trạng thái chứng từ đáng tin cậy và đơn vị tiền đúng không? | Độ đúng và khả năng áp dụng |
| Tích hợp | Mọi kênh cần bao phủ có đi qua điều kiện trước chọn cấp không? | Tính đầy đủ của giải pháp |
| Thời điểm | Khi nào bắt đầu có lợi ích; khoản chi đến lúc nào? | Lịch dòng tiền, chờ và chuyển đổi |
| Khả năng biến thành tiền | Giờ được giải phóng có làm giảm chi hoặc tạo thu tăng thêm không? | Ý nghĩa lợi ích tài chính |
| Vận hành | Bao nhiêu giờ hỗ trợ, đối soát, thay đổi phát sinh? | Chi phí lặp lại |
| Chuyển đổi | Có giữ lịch sử, công việc mở và dữ liệu đo không? | Chi phí và tính liên tục của bằng chứng |
| Cơ sở tính | Thời gian phân tích, tỷ lệ, đơn vị và góc nhìn | Khả năng so các phương án |

Các câu trong bảng là hướng khảo sát, chưa khẳng định hệ thống thực tế có những kênh hay điều kiện đó.

### Giả định cấu trúc khác với giả định tham số

- **Tham số:** chi phí ban đầu là 120 triệu hay 144 triệu.
- **Cấu trúc:** lợi ích đang gọi là “tiết kiệm tiền” thực ra chỉ là giờ nhân sự lương cố định được giải phóng.

Tăng/giảm một con số 20% không giải quyết được sai cấu trúc. Nếu toàn bộ lợi ích chưa phải tiền, cần dựng lại mô hình tiền và báo giá trị nguồn lực riêng; không chỉ thử một khoảng quanh một con số đặt sai loại.

Tương tự, nếu một kênh bỏ qua kiểm tra, cần sửa phạm vi và cách thực hiện. Không thay tỷ lệ áp dụng để che việc quy tắc bắt buộc chưa được thực hiện.

### Một bản ghi giả định có thể dùng

```text
Mã và phát biểu:
Phương án, phạm vi và phần mô hình phụ thuộc:
Giá trị cơ sở:
Nguồn và mức bằng chứng:
Khoảng thử, lý do và đơn vị:
Quan hệ với các biến khác:
Kết luận nào có thể bị ảnh hưởng:
Cách kiểm chứng:
Trách nhiệm cần xác nhận:
Thời điểm phải biết trước bước quyết định nào:
Kết quả và hành động sau khi kiểm chứng:
```

Không tự đặt tên người phụ trách hoặc thời hạn thực tế. Nêu trách nhiệm cần dự án phân công và quyết định đang bị phụ thuộc.


## 4. Xây mô hình cơ sở có thể tính lại

### 4.1. Dữ liệu giả lập

Một phương án cải tiến duyệt phiếu P được mô hình hóa như sau:

- So với mốc hiện trạng đã chọn, chi phí và lợi ích là phần tăng thêm.
- Tại mốc 0, chi phí ban đầu/chuyển đổi I là 120 triệu đồng.
- Cuối mỗi năm 1–3 có lợi ích tiền B là 80 triệu và chi phí vận hành C là 25 triệu.
- Các khoản B là lợi ích tiền trước khi trừ riêng C, không phải lợi ích ròng đã trừ 25 triệu.
- Toàn bộ dòng tiền phát sinh cuối năm; không nội suy trong năm.
- Tỷ lệ chiết khấu r là 10%/năm, chỉ là đầu vào học tập.
- Thuế, lạm phát, tài trợ, vốn lưu động, chi phí chuyển đi hoặc giá trị còn lại chưa nằm trong mô hình đơn giản. Khi có liên quan thực tế, cần xác định và bổ sung.
- Chưa có bằng chứng vận hành để xác nhận B; đang dùng giả định để xem độ nhạy.

| Mốc | Lợi ích tiền | Chi phí tiền | Dòng tiền ròng |
|---|---:|---:|---:|
| 0 | 0 | 120 | -120 |
| Cuối năm 1 | 80 | 25 | +55 |
| Cuối năm 2 | 80 | 25 | +55 |
| Cuối năm 3 | 80 | 25 | +55 |

Đơn vị là triệu đồng. Một khoản chưa được khảo sát không tự có giá trị bằng 0 chỉ vì nó chưa có trong mô hình.

### 4.2. Công thức và kết quả cơ sở

```text
NPV = -I + (B-C)/(1+r)
         + (B-C)/(1+r)^2
         + (B-C)/(1+r)^3.
```

Đặt hệ số ba năm:

```text
A = 1/1,10 + 1/(1,10)^2 + 1/(1,10)^3
  ≈ 2,486852.

NPV = -120 + 55 × 2,486852
    ≈ 16,78 triệu đồng.
```

Bài dùng **NPV = 0** làm một ngưỡng toán học để kiểm tra độ nhạy. Đây không phải cổng quyết định duy nhất, mục tiêu lợi nhuận hay thẩm quyền phê duyệt đã được tổ chức xác nhận.

Nếu dùng ROI đơn giản cho toàn ba năm theo tổng chi phí:

```text
Tổng lợi ích = 3 × 80 = 240.
Tổng chi phí = 120 + 3 × 25 = 195.
ROI = (240 - 195)/195 × 100% ≈ 23,08%.
```

Đây là ROI của toàn giai đoạn, không phải 23,08%/năm. Phân tích bên dưới tập trung vào NPV để giữ được tác động thời điểm.

### 4.3. Khóa phiên bản cơ sở trước khi thử

Lưu một bản cơ sở, sau đó tính từng trường hợp từ bản này. Không thay lợi ích ở dòng đầu rồi quên đưa về cơ sở trước khi thử chi phí ở dòng sau.

Cần kiểm tra:

- Chi phí ban đầu có bị trừ hai lần không.
- Lợi ích đã ròng hay còn phải trừ vận hành.
- Đơn vị mọi khoản có cùng là triệu đồng không.
- Tỷ lệ 10% tương ứng kỳ năm hay kỳ khác.
- Công thức có kéo theo đúng phần phụ thuộc khi thay đầu vào.
- Kết quả hiển thị có làm tròn nhưng phép tính vẫn dùng giá trị đủ chính xác không.

Một sai công thức có thể tạo hình độ nhạy rất rõ nhưng hoàn toàn sai nghĩa.

## 5. Thử từng biến và đọc đúng mức ảnh hưởng

### 5.1. Khoảng thử minh họa

Bài chọn I, B, C tăng/giảm 20% để học cách tính. **20% không có bằng chứng là khoảng hợp lý của dự án thật.** Ở dự án thực tế, khoảng thử cần căn cứ từ báo giá, ước lượng nhiệm vụ, quan sát, dữ liệu áp dụng hoặc ý kiến chuyên môn có ghi giới hạn.

Các hàng sau chỉ thay một đầu vào; những đầu vào độc lập khác giữ nguyên cơ sở.

| Biến thử | Giá trị thấp | NPV tại thấp | Cơ sở | NPV cơ sở | Giá trị cao | NPV tại cao |
|---|---:|---:|---:|---:|---:|---:|
| I, chi phí ban đầu | 96 | 40,78 | 120 | 16,78 | 144 | -7,22 |
| B, lợi ích tiền/năm | 64 | -23,01 | 80 | 16,78 | 96 | 56,57 |
| C, vận hành/năm | 20 | 29,21 | 25 | 16,78 | 30 | 4,34 |

Tiền đều tính bằng triệu đồng. “Thấp” không tự là tốt: chi phí thấp làm NPV tăng, nhưng lợi ích thấp làm NPV giảm.

Chênh so với NPV cơ sở:

| Biến | Biên ảnh hưởng một phía trong khoảng thử |
|---|---:|
| B | Khoảng 39,79 triệu đồng |
| I | 24,00 triệu đồng |
| C | Khoảng 12,43 triệu đồng |

Trong các khoảng đã chọn, kết quả nhạy với B nhất, rồi I, rồi C. Kết luận xếp này phụ thuộc khoảng thử. Không được nói lợi ích luôn quan trọng hơn vận hành với mọi phạm vi hay phương án.

Một khoản biến động thực tế rất nhỏ có thể tạo ảnh hưởng ít hơn một khoản kém nhạy nhưng biến động lớn. Cần xem cả độ nhạy và mức chưa chắc, không chỉ một thứ hạng.

### 5.2. Độ nhạy theo tỷ lệ

Một kiểm tra toán học bổ sung, giữ dòng tiền cơ sở P:

| r/năm | NPV xấp xỉ, triệu đồng |
|---:|---:|
| 5% | 29,78 |
| 10% | 16,78 |
| 15% | 5,58 |

5% và 15% chỉ minh họa. Không dùng bảng để tự chọn tỷ lệ thấp cho kết quả đẹp. Nếu tổ chức hoặc bối cảnh thẩm định đã quy định cơ sở tỷ lệ, cần tuân theo cơ sở đó và ghi cách sử dụng phù hợp.

Dòng tiền danh nghĩa/giá thực, trước/sau thuế và cơ sở tỷ lệ phải nhất quán. Bài không đủ dữ kiện để đặt một tỷ lệ thực tế cho phương án.

### 5.3. Dùng biểu đồ khi nó làm câu hỏi rõ hơn

Có thể vẽ các thanh thể hiện phạm vi NPV từ giá trị thấp đến cao để thấy biến nào ảnh hưởng lớn trong khoảng thử. Cần ghi mức đầu vào và chiều tốt/xấu; không chỉ có tên biến.

Biểu đồ không thể hiện xác suất nếu đầu vào chỉ là mức thử. Thanh dài không có nghĩa sự kiện dễ xảy ra. Không đưa một biểu đồ trực quan vào báo cáo mà bỏ bảng và nguồn giả định của nó.

## 6. Tìm ngưỡng làm thay đổi kết luận

Thay vì chỉ thử ±20%, có thể tìm giá trị khiến NPV P bằng 0 khi các đầu vào khác giữ nguyên.

### 6.1. Lợi ích tiền tối thiểu trong mô hình

```text
0 = -120 + (B - 25) × A.

B = 25 + 120/A
  ≈ 73,25 triệu đồng/năm.
```

So với cơ sở B = 80, mức giảm khoảng:

```text
(80 - 73,253776)/80 × 100% ≈ 8,43%.
```

Ở đúng ngưỡng, NPV xấp xỉ 0; thấp hơn ngưỡng thì NPV âm theo các điều kiện đang giữ nguyên. 8,43% không phải xác suất mất lợi ích hoặc một mức sai số được phép.

### 6.2. Chi phí ban đầu tối đa theo ngưỡng NPV = 0

```text
I = (80 - 25) × A
  ≈ 136,78 triệu đồng.
```

Khoảng tăng so với 120 là 16,78 triệu, tương đương khoảng 13,98%. Đây là khoảng đệm của mô hình ở biến I, không phải một khoản dự phòng tiền đã được cấp.

Không đồng thời cho phép I tăng đến 136,78 và B giảm đến 73,25 rồi vẫn khẳng định NPV bằng 0. Mỗi ngưỡng được tính với những biến khác giữ nguyên; hai thay đổi cùng xảy ra cần tính lại.

### 6.3. Vận hành tối đa theo cùng ngưỡng

```text
C = 80 - 120/A
  ≈ 31,75 triệu đồng/năm.
```

Mức tăng so với 25 khoảng 26,98%. Ngưỡng này chưa nói chi phí thực tế khó hay dễ chạm tới; cần so với mức biến động có căn cứ và công việc bị bỏ sót.

### 6.4. Ngưỡng đổi ưu tiên giữa hai phương án có thể gần hơn

Giả định phương án Q có cùng phạm vi, cùng cơ sở 10%, cùng kỳ và đều đáp ứng nghĩa vụ; I_Q = 100, B_Q = 70/năm, C_Q = 25/năm. Đây là phương án toán học riêng, chưa được thử trên hệ thống.

```text
NPV_Q = -100 + 45 × A
      ≈ 11,91 triệu đồng.
```

Giữ Q và các biến khác của P, giải NPV_P = NPV_Q:

```text
B_P = 25 + (NPV_Q + 120)/A
    ≈ 78,04 triệu đồng/năm.
```

Chỉ cần B_P giảm khoảng 2,45% so với 80 thì hai NPV đã bằng nhau. Đây là ngưỡng khác với mức giảm 8,43% khiến P có NPV bằng 0.

Ví dụ, B_P = 76 làm NPV_P khoảng 6,83 triệu: vẫn dương nhưng thấp hơn Q khoảng 11,91 triệu trong mô hình. Một phương án có thể vẫn có giá trị tiền dương mà không còn là phương án hấp dẫn hơn lựa chọn khác.

Chưa thể kết luận Q nên được triển khai vì chưa có bằng chứng về tính phù hợp và khả năng tạo dòng tiền của cả hai. Phép tính chỉ cho thấy khoảng bằng chứng nào có thể làm đổi thứ tự so sánh.


## 7. Kiểm tra hai biến và các kịch bản có liên hệ

### 7.1. Bảng hai biến

Giữ I = 120, r = 10% và ba năm; thay B cùng C:

| B/năm \ C/năm | 20 | 25 | 30 |
|---|---:|---:|---:|
| 64 | -10,58 | -23,01 | -35,45 |
| 80 | 29,21 | 16,78 | 4,34 |
| 96 | 69,00 | 56,57 | 44,13 |

Các ô là NPV, triệu đồng. Không cộng các ô. Mỗi ô là một mô hình đầu vào riêng.

Bảng cho thấy B thấp và C cao cùng lúc làm kết quả kém hơn việc chỉ thay một biến. Nó chưa chứng minh tổ hợp nào có khả năng xảy ra hoặc có xác suất bao nhiêu.

Nếu B và C có quan hệ thực tế, cần giữ quan hệ đó. Ví dụ khối lượng tăng có thể làm cả lợi ích và chi phí theo lượt tăng; không thể luôn giữ C cố định nếu mô hình chi phí dựa trên khối lượng.

### 7.2. Ba kịch bản minh họa

| Kịch bản giả lập | I | B/năm | C/năm | NPV ở 10% |
|---|---:|---:|---:|---:|
| Thuận lợi theo giả định | 108 | 88 | 22,5 | 54,89 |
| Cơ sở | 120 | 80 | 25 | 16,78 |
| Bất lợi theo giả định | 144 | 64 | 30 | -59,45 |

Các tổ hợp chỉ dùng để luyện cách tính và đọc. Chúng không phải “tốt nhất/xấu nhất có thể xảy ra” hoặc các giới hạn đã được chứng minh. Cũng không lấy trung bình ba NPV để gọi là giá trị kỳ vọng khi chưa có xác suất và cơ sở cho các kịch bản.

Một kịch bản có ích cần câu chuyện nhất quán: vì sao tích hợp phải làm thêm, vì sao lợi ích thấp hơn, việc hỗ trợ nào làm vận hành tăng. Không chọn mọi số xấu chỉ để gọi là rủi ro hoặc mọi số đẹp chỉ để củng cố phương án.

### 7.3. Kịch bản chậm lợi ích trong cùng thời hạn ba năm

Giả định I vẫn chi tại mốc 0. Lợi ích không có trong năm 1, chỉ có 80 ở năm 2 và 3; C = 25 vẫn phát sinh cả ba năm. Không tự thêm năm 4 vào phạm vi.

| Mốc | Lợi ích | Chi phí | CF |
|---|---:|---:|---:|
| 0 | 0 | 120 | -120 |
| 1 | 0 | 25 | -25 |
| 2 | 80 | 25 | +55 |
| 3 | 80 | 25 | +55 |

```text
NPV = -120 - 25/1,10 + 55/(1,10)^2 + 55/(1,10)^3
    ≈ -55,95 triệu đồng.
```

Đây là kịch bản **chậm lợi ích trong một cửa sổ cố định**, đồng thời làm mất một năm lợi ích khỏi phạm vi. Nó khác với việc toàn bộ dòng thu và chi được dời sang sau một năm và thời gian phân tích kéo dài.

Nếu muốn so theo cùng thời gian sử dụng sau khi đưa vào hoạt động, cần xác định lịch và phạm vi mới cho mọi phương án có liên quan. Không thêm năm lợi ích cho một bên mà bỏ chi phí duy trì tương ứng hoặc giữ kỳ khác cho bên kia.

### 7.4. Không luôn cộng được ảnh hưởng từng biến

Trong mô hình P đơn giản, I, B, C đi vào công thức tuyến tính khi r cố định và cùng tác động ba năm, nên một số chênh lệch có thể cộng được đúng theo đại số.

Không suy ra mọi mô hình đều như vậy. Phí theo bậc, giới hạn khả năng đáp ứng, tỷ lệ áp dụng, thay thời điểm hoặc tương tác giữa dữ liệu và quy trình có thể làm kết quả phi tuyến. Khi nhiều biến thay đổi, tính lại toàn mô hình là cách an toàn để giữ phụ thuộc đúng.

Không giữ một kết luận ở ngưỡng cũ sau khi đổi số năm, tỷ lệ, loại lợi ích hoặc phạm vi chi phí.

## 8. Ưu tiên bằng chứng dựa trên ảnh hưởng và điều chưa chắc

Trong mô hình P, một thay đổi nhỏ của B_P có thể đổi thứ tự với Q. Nếu B chưa có căn cứ tiền rõ, cần ưu tiên kiểm chứng trước khi làm quá chi tiết những khoản ít ảnh hưởng.

Một bảng hành động có thể là:

| Giả định | Ảnh hưởng có thể thấy | Bằng chứng cần thu | Điều kiện cập nhật |
|---|---|---|---|
| B = 80 là lợi ích tiền thực sự | Chạm ngưỡng đổi ưu tiên sau giảm khoảng 2,45% khi Q giữ nguyên | Cơ chế khoản thu/chi, dữ liệu hiện trạng, cách tránh đếm trùng | Nếu chỉ là giờ nguồn lực hoặc thấp hơn dự kiến, dựng lại mô hình |
| I = 120 đã đủ phạm vi | Tăng khoảng 13,98% làm NPV bằng 0 nếu các biến khác giữ nguyên | Phân rã công việc, báo giá, tích hợp/chuyển đổi và phần loại trừ | Khi thêm phạm vi, cập nhật I và lịch |
| C = 25/năm đủ vận hành | Tăng làm giảm NPV; cần xem mức tăng có hợp lý không | Công việc hỗ trợ, đối soát, thay đổi và đơn vị tính phí | Khi tải hoặc trách nhiệm đổi, cập nhật C |
| Lợi ích bắt đầu năm 1 | Chậm trong kỳ cố định có tác động lớn | Phụ thuộc tích hợp, khả năng áp dụng, mốc cung cấp năng lực | Điều chỉnh đúng thời điểm, không chỉ tổng |
| Quy tắc được thực hiện mọi kênh | Có thể làm phương án chưa đủ điều kiện, không chỉ đổi NPV | Ca biên, thứ tự, kênh và công việc thực tế | Không chấm tài chính bù phần bắt buộc |

Những hành động trong bảng là đề xuất; trách nhiệm và thời điểm thực tế cần dự án xác nhận. Không tự tạo SLA hoặc quy trình phê duyệt.

### Độ nhạy cao không đồng nghĩa biết chắc rủi ro cao

Một biến có tác động lớn nhưng đã được cố định bằng bằng chứng đáng tin cậy có thể ít cần khảo sát hơn biến tác động vừa nhưng hoàn toàn chưa rõ. Cần xem:

- Tác động lên kết luận trong khoảng có lý do.
- Độ chắc và độ mới của bằng chứng.
- Quan hệ với điều kiện bắt buộc.
- Công sức và thời điểm có thể thu thêm bằng chứng.
- Khả năng thay đổi lựa chọn sau khi biết kết quả.

Không gọi phần “NPV có thể giảm 39,79 triệu” là tổn thất kỳ vọng. Muốn tính giá trị kỳ vọng cần mô hình xác suất phù hợp; một biên độ nhạy chưa có thông tin đó.

### Biến kết quả thành điều kiện xem xét lại

Có thể ghi một điều kiện theo mốc:

> Trước khi chốt so sánh tài chính P/Q, cần xác minh cơ sở lợi ích tiền của P vì khoảng thay đổi làm đổi thứ tự chỉ khoảng 2,45% trong mô hình. Nếu cơ sở hoặc phạm vi đổi, tính lại cả hai theo cùng căn cứ.

Đây là điều kiện của phân tích học tập, không phải quyền phê duyệt hay cam kết một dự án thật. Không biến 78,04 triệu thành mục tiêu vận hành đã được tổ chức xác nhận.

## 9. Dùng chỉ số nghiệp vụ mà không biến chúng thành lợi ích tiền giả

Với duyệt phiếu, cần đo đúng hai chỉ số được yêu cầu. Chúng có thể hỗ trợ kiểm chứng giá trị, nhưng chưa tự xác định B = 80.

Tỷ lệ sai cấp lần đầu trong bài được định nghĩa:

```text
Mẫu số:
  phiếu có tiền nguyên dương, đủ chứng từ,
  và cấp thực tế giao lần đầu đã xác minh.

Tử số:
  phiếu trong mẫu số có cấp đầu khác R3/R4.

Tỷ lệ = tử số / mẫu số × 100%.
```

Giữ lịch sử cấp đầu dù đã sửa. Báo riêng phiếu đủ điều kiện chưa rõ cấp và vi phạm chọn cấp khi tiền sai/thiếu chứng từ. Không có mẫu số thì không báo 0% như bằng chứng không có lỗi.

Khoảng chờ hoàn tất của lần giao đầu:

```text
Lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.
```

Báo riêng tuổi chờ đang mở đã xác nhận và nguồn bắt đầu chưa rõ. Không gán thiếu dữ liệu bằng 0, không mặc định thiếu mốc nghĩa là chưa bắt đầu.

Chờ ở cấp sai khác với chờ đến người có đúng thẩm quyền sau sửa. Chưa có SLA nên không tự đánh giá tuân thủ SLA. Thời gian chờ không phải công sức lao động liên tục.

Nếu một kịch bản hứa giảm chờ, cần một cơ chế tác động đúng điểm chờ. Sửa thời gian chạy bảng quyết định không tự chứng minh người nhận bắt đầu sớm hơn. Muốn chuyển thành lợi ích tiền cần cơ sở khoản thu hoặc chi thực sự thay đổi, không lấy phút chờ nhân đơn giá giờ một cách tự động.


## 10. Thực hành: chọn điều cần kiểm chứng trước

### 10.1. Đề bài

Dùng đúng mô hình P và Q của bài, cùng đơn vị triệu đồng, thời điểm cuối năm và tỷ lệ học tập 10%/năm. Không coi những giả định tài chính là bằng chứng vận hành đã được xác nhận.

Thực hiện:

1. Tính NPV cơ sở P và Q.
2. Thử từng biến I, B, C của P theo khoảng ±20%, giữ các biến khác ở cơ sở.
3. Xác định biến tạo biên ảnh hưởng lớn nhất trong các khoảng đã chọn.
4. Tìm mức B_P khiến NPV_P bằng 0 và mức B_P khiến NPV_P bằng NPV_Q.
5. Giải thích vì sao không được cộng các ngưỡng thay đổi một biến rồi coi tổng vẫn ở NPV bằng 0.
6. Tính kịch bản I = 144, B = 64, C = 30 và kịch bản chậm lợi ích trong cửa sổ ba năm.
7. Ghi ít nhất ba hành động kiểm chứng; nêu phát biểu nào cần thay nếu B chỉ là giờ nhân sự được giải phóng.
8. Viết một khuyến nghị ngắn giữ rõ giả định, giới hạn và bước còn chờ.

### 10.2. Những phát biểu cần kiểm tra

| Mã | Phát biểu giả lập |
|---|---|
| T01 | P có NPV cơ sở dương nên không cần kiểm tra lợi ích nữa |
| T02 | Lợi ích P giảm 20% nghĩa là có 20% xác suất NPV âm |
| T03 | C có biên ảnh hưởng nhỏ nhất trong khoảng thử nên không bao giờ quan trọng |
| T04 | Có thể vừa giảm B đến 73,25 vừa tăng I đến 136,78 mà P vẫn có NPV bằng 0 |
| T05 | P có thể vẫn NPV dương nhưng kém Q |
| T06 | Phải xác minh lợi ích P vì một thay đổi nhỏ hơn ngưỡng NPV bằng 0 đã có thể đổi thứ tự |
| T07 | Chậm lợi ích một năm luôn chỉ là chia NPV cơ sở thêm một lần cho 1,1 |
| T08 | Nếu cả ba kịch bản có tổng bằng nhau thì giá trị kỳ vọng là trung bình số học của ba NPV |
| T09 | Bỏ kiểm tra chứng từ là một cách tăng B mà không đổi phạm vi nghiệp vụ |
| T10 | Khoản giờ lương cố định được giải phóng cần được tách khỏi tiền chi có thể tránh được |

Các câu là nội dung cố ý viết để luyện phân tích, không phải lời trích của một cá nhân thật.

### 10.3. Tự đối chiếu số học

| Kết quả | Giá trị xấp xỉ |
|---|---:|
| NPV P cơ sở | 16,78 triệu |
| NPV Q cơ sở | 11,91 triệu |
| P với I = 96 | 40,78 triệu |
| P với I = 144 | -7,22 triệu |
| P với B = 64 | -23,01 triệu |
| P với B = 96 | 56,57 triệu |
| P với C = 20 | 29,21 triệu |
| P với C = 30 | 4,34 triệu |
| B_P để NPV P = 0 | 73,25 triệu/năm |
| B_P để NPV P = NPV Q | 78,04 triệu/năm |
| I để NPV P = 0 | 136,78 triệu |
| C để NPV P = 0 | 31,75 triệu/năm |
| Kịch bản I = 144, B = 64, C = 30 | -59,45 triệu |
| Chậm lợi ích trong cửa sổ ba năm đã mô tả | -55,95 triệu |

Giữ số chưa làm tròn khi giải phương trình. 73,25 và 78,04 là giá trị hiển thị, không phải hai ngưỡng chính xác đến từng đồng cho dự án thật.

B tạo biên ảnh hưởng NPV khoảng 39,79 triệu ở mỗi phía của cơ sở trong khoảng ±20%, lớn hơn I và C trong phép thử này. Đó là kết luận theo khoảng được chọn, không phải xếp hạng rủi ro có xác suất.

### 10.4. Tự đối chiếu phát biểu

| Mã | Kết luận | Lý do |
|---|---|---|
| T01 | Không phù hợp | NPV chỉ đúng theo giả định; lợi ích chưa có bằng chứng vẫn có thể làm đổi kết luận |
| T02 | Sai ý nghĩa | 20% là mức thay đổi đầu vào, không phải xác suất |
| T03 | Khái quát quá mức | Khoảng thử và cấu trúc có thể đổi; công việc vận hành bị bỏ sót vẫn quan trọng |
| T04 | Sai cách dùng ngưỡng | Mỗi ngưỡng giữ những biến khác ở cơ sở; tổ hợp phải tính lại |
| T05 | Phù hợp trong mô hình | B_P = 76 làm NPV P khoảng 6,83, nhỏ hơn Q khoảng 11,91 |
| T06 | Phù hợp | Ngưỡng đổi thứ tự khoảng giảm 2,45%, khác ngưỡng NPV bằng 0 khoảng giảm 8,43% |
| T07 | Sai khi nói luôn | Kịch bản bài giữ chi phí năm 1 và mất một năm lợi ích trong kỳ; không phải toàn dòng tiền cùng dời |
| T08 | Không có căn cứ | Chưa có xác suất hoặc lý do coi ba kịch bản có trọng số bằng nhau |
| T09 | Sai điều kiện bắt buộc | Vi phạm R2, thay đổi nghĩa vụ chứ không chỉ tham số |
| T10 | Phù hợp | Nguồn lực được giải phóng không tự là tiền tiết kiệm |

Không chỉnh mô hình chỉ để bảo vệ phương án đang được ưa thích. Nếu dữ liệu mới bác bỏ giả định, cập nhật đúng loại lợi ích, phạm vi và kết luận.

### 10.5. Tự đối chiếu hành động kiểm chứng

Một hồ sơ có thể chọn:

- Làm rõ B: khoản thu tăng thêm hay chi tránh được nào tạo 80 triệu/năm; có trùng lợi ích giảm làm lại và giảm giờ không?
- Kiểm kê phạm vi I: tích hợp, dữ liệu, thử nghiệm và chuyển đổi đã nằm trong 120 triệu hay còn phần chưa biết?
- Đối chiếu C: phí theo người/lượt, hỗ trợ nội bộ, sự cố và cập nhật quy tắc đã được tính nhất quán chưa?
- Xác minh thời điểm: phụ thuộc nào phải xong để có lợi ích năm 1; bằng chứng nào hỗ trợ khả năng áp dụng?
- Kiểm chứng điều kiện nghiệp vụ: ca tiền sai, thiếu chứng từ, đúng ngưỡng và cấp thực tế trên các kênh thuộc phạm vi.

Nếu B chỉ là giờ lương cố định được giải phóng, không được gọi 80 triệu là tiền tiết kiệm mà không có cơ chế chi giảm hoặc thu tăng tương ứng. Cần dựng lại mô hình tiền; có thể giữ một bảng giá trị nguồn lực riêng với cơ sở quy đổi và cách sử dụng giờ đó.

Một khuyến nghị phù hợp:

> Trong mô hình giả lập, P có NPV cao hơn Q nhưng thứ tự có thể đổi khi lợi ích P giảm khoảng 2,45%, nếu Q và các biến khác giữ nguyên. Vì B chưa có bằng chứng tiền vận hành, cần ưu tiên xác minh cơ chế lợi ích và thời điểm trước khi dùng thứ tự này cho quyết định. Cũng cần kiểm tra phạm vi chi phí và điều kiện R1–R4; chưa có căn cứ khẳng định triển khai P sẽ tạo giá trị đã tính.

## 11. Thực hành bổ sung: không làm sai dữ liệu để mô hình ít nhạy hơn

### Dữ liệu chỉ số giả lập

Các phiếu độc lập, cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00. Số tiền, chứng từ và cấp đầu đã xác minh như bảng. Đây không phải dữ liệu nguồn đã chứng minh B = 80.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp thực tế giao lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| S01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:06 |
| S02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:23 |
| S03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| S04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| S05 | 19.000.000 | Đủ | Trưởng bộ phận | 09:30 | Nguồn bắt đầu chưa xác minh |
| S06 | 0 | Thiếu | Không có; dừng ở kiểm tra tiền | — | — |
| S07 | 25.000.000 | Thiếu | Không có; trả lại trước chọn cấp, không tạo công việc duyệt | — | — |

Chưa có mốc người nhận đúng cấp bắt đầu sau sửa S02, phê duyệt cuối, SLA, công sức thao tác hoặc khoản tiền giảm thực tế. Dấu gạch không có nghĩa chờ bằng 0. Cấp đầu S05 đã rõ dù mốc bắt đầu chưa rõ.

Hãy tính chỉ số theo phần 9, rồi giải thích vì sao không thể dùng chúng để khẳng định B hoặc giảm khoảng thử của B.

### Tự đối chiếu

```text
Tập đủ điều kiện cho sai cấp: S01–S05.
S02 sai cấp lần đầu.
Tỷ lệ = 1/5 × 100% = 20%.

Chờ hoàn tất:
  S01 = 6 phút.
  S02 = 18 phút.
  S03 = 30 phút.
Trung bình = 18 phút.

S04: tuổi chờ đang mở đã xác nhận = 40 phút.
S05: bắt đầu chưa xác minh; không gán 0,
không tự coi đang mở 30 phút.
```

S06, S07 không thuộc mẫu số đủ điều kiện và đang xử lý đúng nhánh theo bằng chứng. Nếu những nhóm này bị phân cấp, báo vi phạm riêng; không bỏ qua vì chúng nằm ngoài chỉ số.

Giữ lỗi S02 dù đã sửa. Khoảng 18 phút của nó là chờ ở người nhận lần đầu, không phải thời gian đến khi giám đốc bắt đầu.

Chưa có dữ liệu để tính lợi ích tiền, mức cải thiện trước/sau hoặc công sức giảm. Không được dùng việc tính ra một trung bình để tuyên bố B đã được xác minh. Không gán S05 bằng 0 hoặc bỏ hồ sơ đang chờ chỉ để tạo số thuận lợi hơn.

## 12. Hai ví dụ độc lập về giả định cấu trúc

### Hoàn tiền có bản gửi lại

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu được thực hiện đúng một lần mỗi yêu cầu, tổng hoàn là 500.000 đồng và giá trị còn lại là 400.000 đồng.

Không coi lần nhận thứ ba là yêu cầu mới để ra tổng 700.000 đồng. Cũng chưa đủ căn cứ ghi “đã tránh mất 200.000 đồng” chỉ từ việc có bản gửi lại; cần đối soát bút toán và căn cứ mốc so sánh.

Nếu mô hình lợi ích coi mỗi bản gửi trùng đều là một khoản thất thoát, đó là giả định cấu trúc phải kiểm chứng. Thử giá trị thất thoát ±20% chưa giải quyết được việc chưa biết có tác động tiền hay không.

Nhận diện theo khóa yêu cầu nghiệp vụ cần được hợp đồng xác nhận; không dùng riêng số tiền làm khóa. Hai yêu cầu độc lập có thể cùng số tiền. Bài không tự đặt chính sách hoàn hoặc quyền hủy/bù giao dịch.

### API giao hàng đến sai thứ tự, trùng hoặc thất lạc

Dữ kiện độc lập: đối soát theo mã vận đơn và mã sự kiện. Không coi bản nhận sau cùng là sự kiện nghiệp vụ mới nhất; không có bản ghi chưa chứng minh hoạt động chưa xảy ra.

Nếu mô hình coi mỗi sự kiện nhận trùng là một thông báo khách hàng đã bị gửi hai lần, cần kiểm chứng tác động thực tế. Nếu coi mọi bản ghi thiếu là một đơn giao thất bại, cần làm rõ nguồn và nghĩa nghiệp vụ trước khi thử các tỷ lệ.

Chưa có hợp đồng trạng thái, thời hạn hoặc giá trị thiệt hại, nên không tự tạo số để tính lợi ích. Dữ liệu sự kiện, phản hồi và tác động phải được phân biệt.

Hai ví dụ độc lập này không cộng chung vào mẫu số sai cấp, phút chờ hay dòng lợi ích P của duyệt phiếu. Chúng chỉ minh họa rằng cần kiểm tra đúng cấu trúc trước khi làm độ nhạy tham số.

## 13. Báo cáo kết quả để dẫn đến hành động

Một bảng kết luận có thể giữ:

| Nội dung | Cần ghi |
|---|---|
| Mô hình cơ sở | Phương án, mốc so sánh, phạm vi, kỳ và công thức |
| Giả định trọng yếu | Giá trị, nguồn, mức bằng chứng và quan hệ với biến khác |
| Khoảng thử | Vì sao chọn; là khoảng có căn cứ hay chỉ minh họa |
| Kết quả từng biến | Thay đổi đầu vào, kết quả và giới hạn giữ nguyên |
| Kịch bản nhiều biến | Câu chuyện, quan hệ và toàn bộ dòng tiền được tính lại |
| Ngưỡng | Chạm chỉ số nào hoặc đổi ưu tiên với phương án nào |
| Chưa có căn cứ | Xác suất, khoản tiền, tình huống hoặc điều kiện chưa xác nhận |
| Hành động | Bằng chứng nào cần thu, trách nhiệm và bước quyết định còn chờ |

Giữ các phiên bản khi dữ liệu thay đổi. Nếu bổ sung chi phí chuyển đổi, không chỉ sửa tổng NPV mà phải xem lại bảng độ nhạy, ngưỡng và khuyến nghị liên quan. Nếu cơ sở lợi ích đổi từ tiền sang giờ nguồn lực, cập nhật mô hình cùng cách diễn giải.

Một kết luận đáng dùng không chỉ nói phương án nhạy hay không nhạy. Nó chỉ ra kết luận có thể đổi vì giả định nào, khoảng thay đổi có căn cứ đến đâu và nên kiểm chứng gì trước. Nhờ đó, độ nhạy trở thành công cụ quản lý điều chưa biết và lựa chọn bước tiếp theo.
