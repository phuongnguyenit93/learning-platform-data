# Thể hiện độ bất định và tránh độ chính xác giả trong bảng chấm điểm

> **Trọng tâm bài học:** Trình bày điểm ưu tiên cùng bằng chứng, khoảng bất định và giả định có thể đảo thứ hạng. **Nguyên tắc cốt lõi:** Chỉ cam kết ở mức bằng chứng cho phép; chữ số thập phân và hệ số tin cậy không thay thế được việc kiểm chứng đầu vào hay điều kiện xem lại quyết định.

## Mục tiêu học tập

- Phân biệt ước lượng, khoảng kịch bản, khoảng tin cậy thống kê và độ chính xác giả.
- Thiết kế bảng ưu tiên có cùng mục tiêu, đối tượng, cửa sổ thời gian và đơn vị đo.
- Tính điểm theo kịch bản và xác định ngưỡng đầu vào làm đảo lựa chọn.
- Phát hiện dữ liệu thiếu, mẫu số không hợp lệ và việc tính trùng bất định trong bảng điểm.
- Viết ghi chú quyết định có hành động, người phụ trách, trường hợp ngoại lệ và điều kiện xem lại.

Một bảng ưu tiên có thể tính đúng mọi công thức nhưng vẫn khiến đội sản phẩm quyết định sai. Nguyên nhân thường không nằm ở phép nhân, mà ở việc các giả định yếu được trình bày như những sự thật chính xác. Điểm `31,47` dễ tạo cảm giác đáng tin hơn `29,82`, dù cả hai đều được tính từ ước lượng về người dùng, tác động và công sức chưa được kiểm chứng.

Trong quản lý sản phẩm, bảng chấm điểm giúp làm rõ lập luận khi chọn vấn đề, kiểm chứng giả thuyết, ưu tiên tính năng và lập lộ trình. Nó không thay thế việc hiểu người dùng hay biến tương lai thành điều chắc chắn. Cách dùng tốt là thể hiện cả **ước lượng, mức độ đáng tin, độ nhạy và điều kiện đổi quyết định**.

## 1. Độ bất định nằm ở đâu trong một điểm số?

Cần phân biệt ba thứ:

- **Ước lượng:** nhận định hiện tại về một đại lượng chưa biết, chẳng hạn tính năng cần khoảng ba người-tuần để hoàn thành.
- **Độ bất định:** mức chưa biết quanh nhận định đó. Công sức có thể lớn hơn vì chưa kiểm tra hệ thống cũ; tác động có thể nhỏ hơn vì bằng chứng đến từ một phân khúc khác.
- **Độ chính xác giả:** cách trình bày khiến người đọc tin rằng ta biết chi tiết hơn mức bằng chứng cho phép. Ví dụ, ghi công sức `3,17 người-tuần` khi đội mới thảo luận sơ bộ.

Kết quả thực tế còn có biến động tự nhiên: lưu lượng mỗi tuần khác nhau, người dùng phản ứng khác nhau, các nhóm khách hàng có hành vi khác nhau. Thu thập thêm dữ liệu có thể làm giảm phần thiếu hiểu biết, nhưng không loại bỏ mọi biến động. Vì thế, “có nhiều dữ liệu” không đồng nghĩa với “đã biết chắc tác động của tính năng mới”.

### Những nguồn bất định thường gặp

| Thành phần | Câu hỏi chưa chắc | Hậu quả nếu che giấu |
|---|---|---|
| Phạm vi tiếp cận | Có bao nhiêu người dùng thật sự đủ điều kiện thấy thay đổi? | Dùng tổng số tài khoản làm reach và phóng đại giá trị |
| Vấn đề người dùng | Vấn đề có đủ thường xuyên, đủ nghiêm trọng không? | Ưu tiên yêu cầu nổi bật nhưng ít đại diện |
| Tác động | Giải pháp có thay đổi hành vi mong muốn không? | Đồng nhất sự yêu thích trong phỏng vấn với chuyển đổi thực tế |
| Công sức | Đã tính tích hợp, kiểm thử, đo lường và triển khai chưa? | Mẫu số quá thấp làm điểm hấp dẫn giả tạo |
| Thời gian | Khi nào giá trị xuất hiện, có bỏ lỡ thời điểm quan trọng không? | So sánh lợi ích ngắn hạn với lợi ích dài hạn như nhau |
| Phụ thuộc | Cần đội khác, dữ liệu hoặc nền tảng nào sẵn sàng? | Một hạng mục có điểm cao nhưng không thể bắt đầu |
| Mô hình chấm điểm | Thang đo và trọng số có phản ánh mục tiêu không? | Tối ưu một công thức không còn phù hợp chiến lược |

Không nên dồn tất cả các câu hỏi trên vào một cột “confidence: 80%” rồi coi như đã xử lý xong.

## 2. Xác định ý nghĩa của bảng trước khi tính

Một bảng ưu tiên chỉ có ý nghĩa khi các hạng mục được so sánh trên cùng một cơ sở. Trước khi nhập điểm, hãy thống nhất:

1. **Quyết định cần đưa ra:** chọn hạng mục để làm ngay, chọn giả thuyết để nghiên cứu hay phân bổ năng lực cho một quý?
2. **Mục tiêu:** thay đổi chỉ số hay kết quả người dùng nào? Cải thiện số lượt nhấp không tự động đồng nghĩa với tăng giá trị sử dụng.
3. **Đối tượng và cửa sổ thời gian:** người dùng nào, trong bao lâu, ở thị trường nào?
4. **Đơn vị:** số người, điểm phần trăm, người-tuần, tiền hay mức đánh giá tương đối?
5. **Điều kiện loại trừ và ràng buộc:** các yêu cầu bắt buộc, giới hạn năng lực, phụ thuộc và ngưỡng rủi ro nào không được đánh đổi bằng một điểm tổng cao?
6. **Quy tắc quyết định:** khi nào coi hai lựa chọn gần như ngang nhau; ai chịu trách nhiệm chốt; khi nào xem lại?

Các hạng mục bắt buộc để duy trì vận hành hoặc đáp ứng một cam kết đã được xác nhận cần được nhận diện riêng. Không nên cố nâng điểm “tác động” của chúng cho tới khi chúng thắng các sáng kiến tăng trưởng. Bảng điểm dùng để hỗ trợ lựa chọn trong phạm vi có thể đánh đổi, không che giấu những nghĩa vụ đã có.

### Ví dụ về hợp đồng đo lường

> Đội sẽ so sánh ba thay đổi nhằm tăng số người dùng hoàn tất bước kích hoạt. Reach là số người dùng duy nhất đủ điều kiện trong một cửa sổ 28 ngày sau khi triển khai đầy đủ. Tác động là mức tăng tuyệt đối của tỷ lệ kích hoạt. Công sức gồm xây dựng, kiểm thử, đo lường và triển khai, tính bằng người-tuần. Mọi lợi ích và công sức ngoài phạm vi này được ghi riêng trước khi quyết định.

Thống nhất như vậy tránh việc một hạng mục dùng lượng người dùng cả năm, hạng mục khác dùng một tháng, rồi cả hai cùng xuất hiện trong một bảng xếp hạng.

### Luồng từ bằng chứng đến cam kết

```mermaid
flowchart TD
    A["Chốt mục tiêu, đơn vị và cửa sổ đo"] --> B["Ghi bằng chứng và bất định của đầu vào"]
    B --> C{"Đầu vào đủ và hợp lệ?"}
    C -->|Không| D["Học thêm đúng phần còn thiếu"]
    D --> B
    C -->|Có| E["Tính điểm, dựng kịch bản và thử độ nhạy"]
    E --> F{"Lựa chọn bền và rủi ro chấp nhận được?"}
    F -->|Có| G["Chọn phạm vi triển khai phù hợp"]
    F -->|Không| H{"Học thêm có thể đổi hành động với chi phí hợp lý?"}
    H -->|Có| D
    H -->|Không| I["Giảm cam kết, hoãn hoặc xét phương án khác"]
    G --> J["Ghi quyết định và điều kiện xem lại"]
    I --> J
    J --> K["Đo kết quả và cập nhật phiên bản bằng chứng"]
    K --> B
```

Sơ đồ không yêu cầu thu thập dữ liệu đến khi hết bất định. Nhánh học thêm chỉ hợp lý khi thông tin có thể đổi hành động; nhánh triển khai vẫn phải giữ ràng buộc và khả năng xem lại.

## 3. Tách con số khỏi bằng chứng tạo ra con số

Một giá trị trong bảng nên truy ngược được về nguồn và giả định. “Tác động: 3” không cho biết đó là kết quả thử nghiệm, đánh giá chuyên gia hay mong muốn của người đề xuất.

Với từng đầu vào quan trọng, nên lưu:

- Ước lượng trung tâm và khoảng hoặc các kịch bản hợp lý.
- Nguồn bằng chứng, ngày thu thập và nhóm người dùng liên quan.
- Cách suy ra ước lượng, nhất là các bước ngoại suy.
- Giả định chưa kiểm chứng có thể làm kết quả thay đổi lớn.
- Người chịu trách nhiệm và thời điểm xem lại.

Ví dụ:

| Đầu vào | Ước lượng đang dùng | Căn cứ | Điều chưa biết |
|---|---|---|---|
| Reach | Khoảng 4.000 người/28 ngày | Nhật ký sản phẩm đã lọc điều kiện hiển thị | Chiến dịch thu hút mới có làm đổi cơ cấu người dùng không? |
| Tác động | Tăng khoảng 2,5 điểm phần trăm | Quan sát điểm rơi trong luồng và thử nghiệm mẫu tương tác | Thay đổi có tạo hiệu quả trên sản phẩm thật không? |
| Công sức | Khoảng 4 người-tuần | Phân rã công việc cùng kỹ thuật và thiết kế | Chưa xác minh một tích hợp cũ |

Dữ liệu đo được cũng có giới hạn. Nhật ký sai sự kiện, mẫu chỉ gồm người dùng tích cực hoặc kết quả cũ từ phân khúc khác đều có thể tạo ấn tượng chắc chắn sai. Độ tin cậy phải gắn với **đúng kết luận đang sử dụng**, không chỉ với việc “có báo cáo”.

### Đặt nhãn độ tin cậy có neo nghĩa

Nếu cần nhãn ngắn để quét bảng, có thể dùng một quy ước nội bộ như sau:

| Nhãn | Ý nghĩa thực hành | Không được suy diễn |
|---|---|---|
| Khá vững | Có bằng chứng hành vi trực tiếp, liên quan rõ đến đối tượng và kết quả đang xét; vẫn còn giới hạn đã ghi | Không có nghĩa hiệu quả tương lai được bảo đảm |
| Có cơ sở | Có tín hiệu liên quan nhưng còn ngoại suy về giải pháp, phân khúc hoặc bối cảnh | Không tương đương một xác suất thành công cố định |
| Giả thuyết | Chủ yếu dựa trên suy luận, ý kiến hoặc bằng chứng gián tiếp | Không có nghĩa ý tưởng không đáng làm |
| Chưa rõ | Thiếu đầu vào để ước lượng có ý nghĩa | Không được thay bằng số 0 rồi âm thầm xếp cuối |

Đây là nhãn do đội quy định, không phải chuẩn xác suất thống kê. Nếu reach rất chắc nhưng tác động rất yếu, hãy ghi điều đó thay vì lấy trung bình thành “độ tin cậy trung bình” và làm mất thông tin cần thiết.

## 4. Biểu diễn khoảng và kịch bản cho đúng

Không phải mọi khoảng số đều có cùng ý nghĩa. Phải ghi rõ khoảng đó là gì.

### 4.1. Khoảng ước lượng của đội

Ví dụ: công sức khoảng 3–6 người-tuần sau buổi phân rã công việc. Đây có thể là phạm vi hợp lý theo hiểu biết hiện tại. Nó **không tự động là khoảng tin cậy 95%**, cũng không có nghĩa mọi giá trị trong khoảng đều có khả năng như nhau.

Nếu đội không có cơ sở cho một cận, hãy ghi “chưa xác định cận trên do phụ thuộc X” thay vì sáng tác một khoảng đẹp. Một điểm số “chưa đủ dữ liệu” có ích hơn một điểm hoàn chỉnh nhưng gây hiểu nhầm.

### 4.2. Kịch bản bất lợi, cơ sở và thuận lợi

Kịch bản giúp diễn đạt các điều kiện có thể đi cùng nhau:

- **Bất lợi:** tác động thấp, triển khai gặp thêm công việc; điều gì khiến chúng xảy ra?
- **Cơ sở:** bộ giả định đội đang dùng để lập kế hoạch.
- **Thuận lợi:** tác động tốt hơn hoặc triển khai đơn giản hơn; cần điều gì đúng?

Kịch bản cơ sở không mặc nhiên là giá trị kỳ vọng, và không nên gọi là “có xác suất cao nhất” nếu chưa có căn cứ. Ba kịch bản cũng không mặc nhiên có xác suất bằng nhau.

### 4.3. Khoảng thống kê từ nghiên cứu hoặc thử nghiệm

Nếu một thử nghiệm có khoảng bất định được tính bằng phương pháp thống kê, cần giữ nguyên cách diễn giải phù hợp với phương pháp đó, cỡ mẫu, đối tượng, chỉ số và giới hạn áp dụng. Không đổi tên khoảng ước lượng chủ quan thành khoảng thống kê chỉ để tăng sức thuyết phục.

Một khoảng thống kê của tác động đo trong thử nghiệm cũng không bao phủ mọi bất định khi triển khai rộng: người dùng khác, mùa vụ khác, vận hành khác hoặc tác động suy giảm theo thời gian vẫn cần được cân nhắc riêng.

### 4.4. Phụ thuộc giữa các đầu vào

Giả sử mở rộng đến nhóm người dùng ít quan tâm sẽ tăng reach nhưng làm giảm tác động trung bình. Ghép “reach cao nhất” với “tác động cao nhất” có thể tạo một tổ hợp không thực tế.

Tương tự, thêm kiểm thử có thể làm công sức tăng nhưng giảm rủi ro triển khai. Không nên giả định các biến độc lập chỉ vì chúng nằm ở các cột khác nhau. Khi dùng kịch bản, hãy kiểm tra các đầu vào trong cùng một dòng có thể đồng thời xảy ra không. Khi mô phỏng, mối phụ thuộc cũng phải được mô hình hóa nếu nó ảnh hưởng đáng kể đến quyết định.

## 5. Sản phẩm mẫu: cùng điểm trung tâm, khác độ chắc chắn

Các số dưới đây hoàn toàn là dữ liệu giả định để học cách quyết định, không phải dự báo cho một sản phẩm cụ thể.

Đội muốn tăng số người dùng hoàn tất kích hoạt, đang cân nhắc ba thay đổi:

- **A — Rút gọn biểu mẫu:** bỏ bớt trường ở bước đầu.
- **B — Hướng dẫn theo ngữ cảnh:** giải thích ngay tại bước người dùng thường mắc kẹt.
- **C — Nhắc hoàn tất:** nhắc người dùng quay lại luồng đang bỏ dở.

Để minh họa, đội sử dụng một chỉ số đơn giản:

```text
Số kích hoạt tăng thêm trong 28 ngày = R × Δp
Điểm hiệu quả S = (R × Δp) / E

R: người dùng duy nhất đủ điều kiện trong 28 ngày
Δp: mức tăng tuyệt đối của tỷ lệ kích hoạt, viết dưới dạng thập phân
E: công sức triển khai, đơn vị người-tuần
S: số kích hoạt tăng thêm trong cửa sổ 28 ngày trên mỗi người-tuần triển khai
```

Tăng **2,5 điểm phần trăm** tương ứng `Δp = 0,025`. Nếu tỷ lệ ban đầu là 20%, mức mới sẽ là 22,5%, không phải 20,5%. Cần phân biệt mức tăng tuyệt đối theo điểm phần trăm với phần trăm tăng tương đối.

Đây là thước đo hiệu quả triển khai cho một mục tiêu hẹp, không phải lợi nhuận hay toàn bộ giá trị sản phẩm. Nó chưa thể hiện lợi ích dài hạn, chi phí duy trì hay khác biệt về mức độ hài lòng. Những yếu tố này phải được đưa vào phạm vi đánh giá nếu có khả năng làm đổi lựa chọn. Cũng không được cộng lợi ích của A, B và C như các kết quả độc lập: người dùng và tác động có thể chồng lấn.

### 5.1. Nếu chỉ nhìn ước lượng cơ sở

| Hạng mục | R | Δp cơ sở | E | Kích hoạt tăng thêm | S |
|---|---:|---:|---:|---:|---:|
| A | 4.000 | 2,5 điểm % | 4 | 100 | 25 |
| B | 2.500 | 3,0 điểm % | 3 | 75 | 25 |
| C | 6.000 | 1,0 điểm % | 2 | 60 | 30 |

C đứng đầu theo ước lượng cơ sở. Tuy nhiên, “30 lớn hơn 25” chỉ là kết quả của một bộ giả định. Nó chưa đủ để nói C chắc chắn đáng làm nhất.

Giả sử bằng chứng hiện tại như sau:

| Hạng mục | Bằng chứng chính | Bất định đáng chú ý |
|---|---|---|
| A | Nhật ký cho thấy nhiều người dừng ở biểu mẫu; mẫu tương tác cho thấy dễ hoàn thành hơn | Chưa xác định phần bỏ cuộc thật sự do số trường; tích hợp có thể phát sinh việc |
| B | Có thử nghiệm trước ở phân khúc tương tự và phân tích hành vi hiện tại | Cần kiểm tra mức phù hợp của kết quả cũ với nhóm được triển khai lần này |
| C | Một số người dùng nói họ muốn được nhắc; chưa đo tác động hành vi | Người quay lại có thể vốn đã tự quay lại; có nguy cơ gây phiền và tăng tắt thông báo |

Bằng chứng này không được dùng để tuyên bố B chắc thắng. Nó cho thấy phần nào cần thận trọng và cần học thêm trước khi cam kết.

### 5.2. Mở rộng sang các kịch bản

Đội tạm lập các bộ giả định sau. Các cận được dùng để khảo sát độ nhạy, **không phải khoảng tin cậy, không phải giới hạn chắc chắn của tương lai**. Trước khi sử dụng thực tế, đội phải giải thích vì sao mỗi tổ hợp có thể cùng xảy ra.

| Hạng mục | Bất lợi: R; Δp; E | Cơ sở: R; Δp; E | Thuận lợi: R; Δp; E |
|---|---|---|---|
| A | 3.500; 1,0 điểm %; 6 | 4.000; 2,5 điểm %; 4 | 4.500; 4,0 điểm %; 3 |
| B | 2.300; 2,0 điểm %; 4 | 2.500; 3,0 điểm %; 3 | 2.700; 4,0 điểm %; 2,5 |
| C | 5.500; 0,3 điểm %; 3 | 6.000; 1,0 điểm %; 2 | 6.500; 1,5 điểm %; 1,5 |

Tính cùng một công thức cho từng kịch bản:

| Hạng mục | S bất lợi | S cơ sở | S thuận lợi | Cách đọc |
|---|---:|---:|---:|---|
| A | khoảng 6 | 25 | 60 | Độ dao động lớn do cả tác động và tích hợp |
| B | khoảng 12 | 25 | khoảng 43 | Ít biến động hơn trong các kịch bản đang xét |
| C | khoảng 6 | 30 | 65 | Dẫn đầu ở cơ sở nhưng rất nhạy với giả định tác động |

Ví dụ, điểm bất lợi của A là `3.500 × 0,01 / 6 ≈ 5,83`, được hiển thị thành khoảng 6. Số lẻ vẫn có thể giữ trong phép tính để tránh sai số tích lũy, nhưng không cần đưa lên bảng ra quyết định nếu đầu vào chỉ là ước lượng thô.

Từ bảng này có thể kết luận:

- C dẫn đầu theo kịch bản cơ sở, không dẫn đầu chắc chắn trong mọi tình huống.
- A và B bằng điểm cơ sở nhưng có hồ sơ bất định khác nhau.
- Những kết quả có thể xảy ra chồng lấn đáng kể; thứ hạng từ một bộ số không nên được biến ngay thành lịch cam kết cứng.
- B có kết quả bất lợi cao hơn trong các kịch bản đã dựng. Điều đó có thể phù hợp với đội ít khả năng chịu kết quả thấp, nhưng không chứng minh B tốt hơn dưới mọi phân bố kết quả.

Không thể đọc “C có khoảng 6–65” thành “xác suất C thắng B là X%”. Muốn nói về xác suất, cần mô hình xác suất phù hợp và giả định được giải thích. Khoảng rộng hơn cũng không tự nó có nghĩa một lựa chọn tệ hơn; nó có thể phản ánh cơ hội mới cần được khám phá.

### 5.3. Đầu ra hoàn chỉnh: phiếu quyết định có điều kiện

Tiếp tục đúng kịch bản giả định A, B, C ở trên. Đội có một buổi lập kế hoạch sau năm ngày làm việc và chưa có ước lượng đáng tin cho tác động hành vi của C. Đội chọn **làm rõ C trước khi cam kết xây đầy đủ**, không chọn “triển khai C vì điểm 30”. Phiếu dưới đây là sản phẩm có thể mang vào buổi lập kế hoạch; các ngưỡng là quy tắc minh họa của ca học tập, không phải chuẩn áp dụng cho mọi sản phẩm.

| Trường | Nội dung đã chốt cho lần ra quyết định này |
|---|---|
| Câu hỏi | Có nên cam kết xây đầy đủ C thay cho B để tăng kích hoạt trong cửa sổ 28 ngày? A vẫn được giữ trong danh sách, chưa bị loại vì điểm cơ sở bằng B. |
| Bản ước lượng gốc | A: 25; B: 25; C: 30. Đây là điểm hiệu quả cơ sở, không phải xác suất thắng; ba bộ kịch bản ở mục 5.2 được lưu cùng phiếu. |
| Hành động hiện tại | Chỉ dành tối đa 0,5 người-tuần để kiểm tra dữ liệu và khảo sát kỹ thuật C trong năm ngày; chưa xây đầy đủ và chưa gửi lời nhắc cho người dùng. |
| Phân công | Người phân tích kiểm tra reach đủ điều kiện và khả năng đo kích hoạt tăng thêm; kỹ thuật phân rã công sức gồm đo lường, kiểm thử và triển khai; người phụ trách sản phẩm tổng hợp và chốt ở buổi lập kế hoạch. |
| Câu hỏi có thể đảo lựa chọn | Với các đầu vào khác giữ cơ sở, C cần tác động lớn hơn khoảng 0,83 điểm phần trăm hoặc công sức dưới 2,4 người-tuần để vượt B. Đây là hai phép thử một biến riêng, không được ghép thành một bảo đảm đồng thời. |
| Ràng buộc không đổi bằng điểm | Không gửi tới người chưa đồng ý nhận hoặc đã hủy nhận; không triển khai rộng khi chưa xác minh cơ chế chọn đúng đối tượng và hủy nhận. Kế hoạch thử hành vi còn phải chốt chỉ số bảo vệ và quy tắc dừng trước khi chạy. |
| Điều kiện xem lại | Sau năm ngày hoặc sớm hơn nếu phát hiện E không hợp lệ, reach sai đối tượng hay không đáp ứng ràng buộc gửi nhận; cập nhật cả đầu vào C và bằng chứng mới của A, B trước khi so sánh lại. |

Bảng quyết định tiếp theo được đọc từ trên xuống, lấy dòng đầu tiên phù hợp. Nó ngăn điểm cao vượt qua kiểm tra dữ liệu hoặc ràng buộc:

| Điều kiện tại buổi xem lại | Quyết định và đầu ra cần lưu |
|---|---|
| Có đầu vào bắt buộc bị thiếu, E bằng 0/âm hoặc chưa rõ phạm vi công sức | Ghi “chưa tính được”, trả đầu vào cho chủ trì xác minh; không thay ô trống bằng 0 và không xếp hạng C bằng công thức lỗi. |
| Không chứng minh được khả năng tuân thủ ràng buộc gửi nhận | Không triển khai C; ghi việc cần khắc phục. Điểm hiệu quả không được bù trừ vi phạm này. |
| Đầu vào hợp lệ nhưng tác động vẫn chỉ là ý kiến người dùng | Chưa cam kết đầy đủ; chỉ đề xuất thử hành vi nếu câu hỏi quyết định có thể đo được với nguồn lực cho phép. Nếu không, xét giảm phạm vi hoặc xét A/B. |
| Có bằng chứng tác động phù hợp, công sức đã làm rõ và tính lại cho thấy C có lợi thế đủ bền | Dùng **toàn bộ** đầu vào mới của các lựa chọn và các kịch bản đã kiểm tra để đề xuất phạm vi cam kết cùng kế hoạch đo; chỉ cam kết khi đạt ràng buộc. |
| Đầu vào hợp lệ nhưng tính lại cho thấy C không còn lợi thế, lợi thế không bền hoặc các lựa chọn gần ngang | Xét A/B, giảm phạm vi hoặc dùng tiêu chí phụ công khai như khả năng đảo ngược; không tự động chọn B chỉ vì B từng có điểm 25. Lưu lý do và điều kiện xem lại mới. |

**Phân tích thiết kế:**

1. Giữ điểm gốc, ngày xem lại và phạm vi đo cùng nhau để không viết lại lịch sử sau khi biết kết quả; thay đổi giả định phải tạo bản cập nhật có lý do.
2. Tách ngân sách học thêm khỏi cam kết xây dựng để một ý tưởng ít bằng chứng vẫn có cơ hội được kiểm chứng mà không chiếm toàn bộ lộ trình.
3. Đặt kiểm tra dữ liệu và ràng buộc trước so điểm vì mẫu số sai hoặc gửi sai đối tượng không thể được sửa bằng một điểm tổng cao.
4. Tính lại tất cả đầu vào khi có phát hiện mới vì hai ngưỡng một biến chỉ đúng khi những biến còn lại được giữ nguyên.

**Nhánh ngoại lệ:** Kỹ thuật phát hiện C cần 3 người-tuần. Nếu tạm giữ R = 6.000 và Δp = 0,01, S của C còn 20, thấp hơn B cơ sở 25; phiếu chuyển sang xét A/B hoặc giảm phạm vi C. Nếu giảm phạm vi làm reach còn 3.000 thì phải ước lượng lại tác động và công sức cho chính phạm vi mới, không giữ lợi ích cũ rồi chỉ hạ mẫu số. Nếu sau năm ngày tác động vẫn chưa rõ, đội ghi kết quả “chưa đủ bằng chứng” và quyết định bước tiếp theo, không tự gia hạn ngân sách học thêm.

## 6. Phân tích độ nhạy: điều gì đủ sức đảo quyết định?

Phân tích độ nhạy không nhằm tạo thêm nhiều biểu đồ. Nó tìm ra giả định cần được kiểm chứng vì có thể làm thay đổi lựa chọn.

### 6.1. Thay đổi từng đầu vào quan trọng

Giữ các giá trị khác tại mức cơ sở, rồi thay đổi một đầu vào trong khoảng hợp lý. Ví dụ với C:

| Δp của C | Công thức | S của C | So với B cơ sở = 25 |
|---|---|---:|---|
| 0,3 điểm % | 6.000 × 0,003 / 2 | 9 | Thấp hơn |
| 0,8 điểm % | 6.000 × 0,008 / 2 | 24 | Gần ngang, hơi thấp hơn |
| 1,0 điểm % | 6.000 × 0,01 / 2 | 30 | Cao hơn |
| 1,5 điểm % | 6.000 × 0,015 / 2 | 45 | Cao hơn |

Đây là phân tích một biến, khác với bảng kịch bản trước đó vì bảng kịch bản thay đổi đồng thời R, Δp và E. Phải nói rõ khác biệt để người đọc không tưởng các con số mâu thuẫn.

Với công thức dạng tích và thương, các thay đổi tỷ lệ bằng nhau ở đầu vào có ảnh hưởng tỷ lệ tương ứng đến điểm khi các biến còn lại cố định. Vì vậy, biến cần học thêm không chỉ là biến “nhân vào công thức”, mà là biến có khoảng bất định đáng kể, có khả năng đổi quyết định và có thể được nghiên cứu với chi phí hợp lý.

### 6.2. Tìm ngưỡng hòa vốn giữa hai lựa chọn

Giữ reach và công sức của C ở cơ sở. Để C vượt điểm 25 của B:

```text
6.000 × Δp_C / 2 > 25
Δp_C > 50 / 6.000
Δp_C > khoảng 0,00833
```

Nghĩa là C cần tăng tỷ lệ kích hoạt **hơn khoảng 0,83 điểm phần trăm** để vượt B theo chỉ số này, với các giả định khác giữ nguyên.

Một ngưỡng khác: nếu tác động C đúng là 1,0 điểm phần trăm và reach là 6.000, C chỉ vượt B khi:

```text
60 / E_C > 25
E_C < 2,4 người-tuần
```

Nếu phát hiện C cần ba người-tuần, điểm cơ sở mới của C là 20, không còn 30. Vì vậy, xác minh công sức có thể quan trọng ngang với kiểm chứng tác động.

Các ngưỡng trên là điều kiện **cục bộ** so với B đang được giữ ở cơ sở. Nếu ước lượng của B hoặc mục tiêu sản phẩm thay đổi, cần tính lại. Ngưỡng không phải lời bảo đảm về kết quả thực tế.

### 6.3. Kiểm tra cả trọng số và thang điểm

Trong bảng đa tiêu chí, thứ hạng còn phụ thuộc vào cách chọn trọng số. Nếu A thắng khi “giá trị người dùng” có trọng số 40%, nhưng B thắng ngay khi giảm còn 35%, quyết định nhạy với đánh giá chiến lược của đội.

Không cần tìm một bộ trọng số làm ý tưởng yêu thích thắng. Hãy công khai vùng trọng số hợp lý và xem lựa chọn có bền trong vùng đó không. Nếu các bên không đồng ý về mục tiêu, đó là vấn đề cần thảo luận, không phải lỗi có thể chữa bằng thêm chữ số thập phân.

## 7. Dùng độ tin cậy mà không tạo thêm ảo giác

Một số khung ưu tiên, chẳng hạn RICE, đưa confidence vào công thức:

```text
Điểm RICE = Reach × Impact × Confidence / Effort
```

Trong cách dùng này, các thành phần là quy ước hỗ trợ so sánh của đội. Một hệ số confidence chủ quan `0,8` không tự động có nghĩa “80% xác suất thành công”, và điểm RICE không tự động là giá trị kỳ vọng có đơn vị kinh tế. Đặc biệt, Impact thường là thang đánh giá tương đối chứ không phải tác động đã đo theo một đơn vị vật lý rõ ràng.

Có hai cách trình bày cần phân biệt:

- **Giữ confidence riêng:** thể hiện điểm theo các giả định và đặt bằng chứng bên cạnh. Cách này giúp thấy ý tưởng tiềm năng cao nhưng chưa rõ, để quyết định có nên nghiên cứu.
- **Dùng confidence như hệ số điều chỉnh:** phù hợp nếu đội có quy ước rõ và hiểu tác dụng của nó. Nên cho xem cả điểm trước và sau điều chỉnh, cùng lý do chọn hệ số.

Không trộn hai cách một cách vô thức. Nếu đã giảm tác động xuống kịch bản bất lợi vì bằng chứng yếu, rồi nhân thêm confidence thấp cũng vì chính sự thiếu bằng chứng đó, đội có thể phạt cùng một bất định hai lần. Ngược lại, bỏ confidence khỏi công thức không có nghĩa bỏ qua độ tin cậy; nó vẫn phải xuất hiện trong lập luận quyết định.

Nếu có một mô hình xác suất được xây dựng đúng, có thể tính kỳ vọng từ các kết quả và xác suất của chúng. Nhưng không nên gán các xác suất đẹp như 20%–60%–20% chỉ để hoàn thành bảng. “Chưa biết” là một kết quả hợp lệ của quá trình đánh giá. Có thể tra định nghĩa các thành phần và lưu ý không máy móc theo thứ hạng trong [hướng dẫn RICE gốc của Intercom](https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers).

## 8. Từ điểm số sang quyết định sản phẩm

Có thể phân loại quyết định bằng hai câu hỏi: lựa chọn có thay đổi nhiều dưới các giả định hợp lý không, và tổn thất nếu sai có chấp nhận được không?

| Tình huống | Hướng xử lý thường phù hợp |
|---|---|
| Lựa chọn khá bền, chi phí và rủi ro trong giới hạn | Triển khai phạm vi phù hợp, vẫn đo kết quả |
| Lựa chọn rất nhạy, có thể kiểm chứng đầu vào quan trọng với chi phí thấp | Nghiên cứu hoặc thử nghiệm trước phần cam kết lớn |
| Lựa chọn rất nhạy nhưng dễ đảo ngược, tổn thất nhỏ | Thử có giới hạn và đặt điều kiện tiếp tục/dừng |
| Lựa chọn rất nhạy, khó đảo ngược hoặc tổn thất lớn | Chưa cam kết lớn; giảm phạm vi, làm rõ bằng chứng hoặc đổi phương án |
| Các phương án gần ngang nhau theo độ phân giải hiện có | Ghi nhận ngang nhau, dùng tiêu chí phụ công khai thay vì ép một thứ hạng |

Đây là hướng dẫn lập luận, không phải thuật toán tự động. Một thử nghiệm cũng tiêu tốn thời gian và có chi phí cơ hội.

### Chọn câu hỏi nghiên cứu có giá trị quyết định

Với C trong ví dụ, câu hỏi có ích hơn “người dùng có thích lời nhắc không?” là:

> Khi giữ đúng đối tượng, phạm vi và công sức dự kiến, lời nhắc có tạo thêm đủ số lượt kích hoạt so với việc không nhắc để vượt ngưỡng ra quyết định, đồng thời không làm xấu các chỉ số bảo vệ không?

Có thể cần:

- Kiểm tra dữ liệu để xác định số người thật sự đủ điều kiện và chưa tự quay lại.
- Khảo sát kỹ thuật ngắn để xác minh công sức và phụ thuộc.
- Thử nghiệm hành vi có nhóm so sánh phù hợp nếu lưu lượng, thời gian và điều kiện triển khai cho phép.
- Theo dõi chỉ số bảo vệ như tắt thông báo, khiếu nại hoặc bỏ dùng; ngưỡng cụ thể phải được thống nhất trước.

Một thử nghiệm thiết kế chỉ để phát hiện “khác 0” có thể chưa trả lời được liệu tác động có vượt ngưỡng khoảng 0,83 điểm phần trăm hay không. Cần xác định độ chính xác, cỡ mẫu và thời gian phù hợp với câu hỏi quyết định. Không hứa thử vài ngày là đủ; không dừng tùy tiện ngay khi bảng kết quả có vẻ thuận lợi. Nếu dùng cách theo dõi tuần tự, phải có phương pháp và quy tắc dừng phù hợp từ trước.

### Không phải bất định nào cũng đáng nghiên cứu

Nghiên cứu thêm có giá trị khi kết quả của nó có khả năng làm đổi lựa chọn và lợi ích của việc tránh quyết định sai đủ lớn so với chi phí nghiên cứu, trì hoãn và vận hành. Nếu biết thêm cũng không thay đổi hành động, việc nghiên cứu đó không phải ưu tiên chỉ vì một ô trong bảng còn mờ.

Nếu chưa có cơ sở để tính giá trị của thông tin thành tiền, có thể hỏi thực dụng:

1. Điều gì có thể khiến đội đổi từ C sang B?
2. Đầu vào nào quyết định việc đó?
3. Có cách học đủ để hành động mà không phải xây toàn bộ C không?
4. Nếu kết quả vẫn chưa rõ, đội sẽ làm gì?

## 9. Ghi lại quyết định, không chỉ giữ bảng xếp hạng

Bảng điểm nên đi kèm một ghi chú quyết định ngắn. Ghi chú giúp người đọc hiểu vì sao thứ tự trong lộ trình không nhất thiết trùng cột điểm.

Ví dụ một quyết định **có điều kiện**, không phải kết luận bắt buộc từ số liệu trên:

> C dẫn đầu theo ước lượng cơ sở nhưng tác động và công sức chưa đủ vững. Đội chưa cam kết triển khai đầy đủ C. Trước buổi lập kế hoạch kế tiếp, người phụ trách sản phẩm xác minh reach và khả năng đo tác động; kỹ thuật làm rõ công sức. Nếu chưa có căn cứ phù hợp với ngưỡng tác động và giới hạn công sức, đội xem xét B như phương án thay thế. Quyết định cuối cùng còn phải đáp ứng chỉ số bảo vệ và năng lực triển khai.

Ghi chú tốt cần nêu rõ:

- Điều đã quyết định và điều chưa quyết định.
- Cơ sở chính, bất định có thể đảo lựa chọn và tiêu chí bảo vệ.
- Người phụ trách đầu việc tiếp theo.
- Điều kiện hoặc thời điểm xem lại, thay vì “khi có thêm dữ liệu”.

Không âm thầm sửa điểm cũ sau khi biết kết quả. Giữ bản ước lượng tại thời điểm quyết định, rồi ghi giá trị mới và lý do thay đổi. Nhờ vậy đội phân biệt được sai số dự báo, thay đổi hoàn cảnh và sai sót trong cách lập luận.

### Mẫu bảng có thể áp dụng

| Hạng mục | Kết quả nhắm tới | Ước lượng và khoảng/kịch bản | Căn cứ, ngày, đối tượng | Giả định nhạy nhất | Bước tiếp theo | Chủ trì, điều kiện xem lại |
|---|---|---|---|---|---|---|
| Tên sáng kiến | Chỉ số, đơn vị, thời hạn | Ghi rõ khoảng chủ quan hay thống kê; công thức nếu có | Nguồn cụ thể, giới hạn ngoại suy | Điều gì đủ làm đổi lựa chọn? | Làm, thử, nghiên cứu, hoãn hoặc loại | Ai làm; khi nào hoặc khi điều kiện nào xảy ra |

Với bảng lớn, có thể để bảng chính gọn và nối tới ghi chú bằng chứng của từng hạng mục. Tuy nhiên, nhãn bất định quan trọng phải nhìn thấy ngay tại nơi người ra quyết định xem điểm, không bị giấu hoàn toàn ở tài liệu phụ.

## Lỗi thường gặp và cách sửa

### Dùng quá nhiều số lẻ

`31,472` thường không có ý nghĩa hơn “khoảng 30” khi reach được làm tròn đến hàng nghìn và công sức mới được đoán sơ bộ. Quy tắc hiển thị nên phù hợp với chất lượng đầu vào. Không có một số chữ số thập phân cố định đúng cho mọi bảng.

**Sai → Đúng:** Báo “C thắng 0,003 điểm” để chốt lịch → giữ số chưa làm tròn trong phép tính, hiển thị mức xấp xỉ phù hợp đầu vào và kiểm tra độ nhạy trước khi phân biệt hai lựa chọn. Nếu không, đội có thể cam kết chỉ vì sai khác không có ý nghĩa thực tế.

### Cộng và nhân thang thứ bậc như đại lượng đo chính xác

Điểm tác động từ 1 đến 5 có thể chỉ biểu diễn thứ tự. Không có gì bảo đảm mức 4 tạo ra giá trị gấp đôi mức 2, hoặc khoảng cách từ 1 lên 2 bằng từ 4 lên 5. Vẫn có thể dùng thang này như công cụ thảo luận nếu có neo nghĩa, nhưng cần thừa nhận tổng điểm là quy ước, không phải phép đo khách quan.

**Sai → Đúng:** Ghi mức tác động 4 là gấp đôi mức 2 mà chưa định nghĩa thang → ghi ví dụ neo nghĩa cho từng mức, kiểm tra xem quan hệ số học có được biện minh không và gọi tổng điểm là quy ước khi chưa có phép đo định lượng. Nếu không, công thức khuếch đại một khác biệt do người chấm tự đặt ra.

### Tạo trọng số chi tiết hơn khả năng phân biệt

Trọng số 23,7% và 24,1% có thể chỉ phản ánh việc chỉnh bảng cho vừa ý. Hãy dùng một số ít tiêu chí không trùng lặp, giải thích vì sao trọng số phù hợp mục tiêu và kiểm tra độ nhạy.

**Sai → Đúng:** Chỉnh trọng số tới 23,7% chỉ để A đứng đầu → thống nhất trước một vùng trọng số có lý do, thử các giá trị trong vùng và ghi nhận nơi thứ hạng đổi. Nếu chỉ một điều chỉnh rất nhỏ đã đảo lựa chọn, báo quyết định nhạy thay vì chốt chắc chắn.

### Chuẩn hóa theo các lựa chọn đang có mà không nói rõ

Nếu quy điểm bằng giá trị lớn nhất và nhỏ nhất trong danh sách, chỉ cần thêm một sáng kiến cực lớn là điểm của các sáng kiến cũ có thể đổi dù dữ kiện của chúng không đổi. Khi phù hợp, dùng các mốc đánh giá cố định theo mục tiêu; nếu dùng chuẩn hóa phụ thuộc danh sách, phải hiểu và ghi lại ảnh hưởng của nó.

**Sai → Đúng:** Thêm sáng kiến D rồi so điểm mới của A với điểm cũ của B → tính lại toàn bộ điểm chuẩn hóa trên cùng một tập lựa chọn và lưu phiên bản, hoặc dùng mốc cố định có lý do. Nếu không, sự thay đổi thứ hạng có thể đến từ cách quy đổi chứ không phải giá trị sản phẩm.

### Điền số 0 cho dữ liệu thiếu

“Chưa biết tác động” khác với “tác động bằng 0”. Một hạng mục thiếu bằng chứng nên được gắn nhãn và đưa ra quyết định nghiên cứu, tạm hoãn hoặc loại bỏ có lý do, thay vì bị chìm xuống cuối bảng vì ô trống bị biến thành 0.

**Sai → Đúng:** Tác động chưa có dữ liệu = 0 → ghi “chưa rõ”, chỉ định người xác minh và tách quyết định học thêm khỏi xếp hạng triển khai. Chỉ điền 0 khi có căn cứ cho tác động bằng 0; nếu không sẽ loại nhầm một cơ hội chưa được nghiên cứu.

### Cộng trùng lợi ích hoặc tiêu chí

“Giá trị người dùng”, “tăng sử dụng” và “tăng giữ chân” có thể phản ánh cùng một chuỗi tác động. Chấm cả ba mà không xem quan hệ có thể làm một lợi ích được tính nhiều lần. Tương tự, tổng tác động của hai tính năng cùng nhắm một nhóm không nhất thiết bằng tổng hai dự báo riêng.

**Sai → Đúng:** Cộng dự báo thêm 100 lượt kích hoạt của A với 60 của C thành 160 mà không xét giao nhau → kiểm tra tập người dùng và chuỗi tác động, ước lượng tác động tăng thêm của phương án kết hợp hoặc báo chưa thể cộng. Cộng cơ học làm phồng giá trị của cả danh mục.

### Cho rằng khoảng chồng lấn có nghĩa không thể quyết định

Khoảng chồng lấn cho biết bảng hiện tại không tạo ra thứ hạng chắc chắn, chứ không bắt buộc đội ngừng mọi việc. Có thể quyết định bằng khả năng đảo ngược, giới hạn tổn thất, phụ thuộc, mục tiêu học hỏi hoặc lựa chọn thử nghiệm rẻ hơn. Điều quan trọng là ghi đúng lý do đó, không giả vờ điểm số đã giải quyết sự ngang nhau.

**Sai → Đúng:** Hoãn vô hạn vì hai khoảng chồng lấn → ghi nhận chưa phân biệt được bằng điểm, rồi chọn thử giới hạn hoặc tiêu chí phụ đã công khai nếu rủi ro cho phép. Nếu quyết định khó đảo ngược, giảm phạm vi hoặc học thêm có mục đích thay vì ép bảng sinh ra người thắng.

### Mô phỏng nhiều lần để che chất lượng giả định

Mô phỏng có thể giúp truyền độ bất định qua công thức, nhưng không tự tạo bằng chứng. Kết quả phụ thuộc vào phân bố đầu vào, quan hệ giữa các biến và cấu trúc mô hình. Không nên báo “xác suất đứng đầu 72%” nếu con số chủ yếu đến từ các phân bố được chọn tùy ý. Khi dùng, phải ghi rõ đó là xác suất theo mô hình và kiểm tra độ nhạy với các giả định mô hình.

**Sai → Đúng:** Chạy nhiều vòng rồi ghi “C có 72% xác suất tốt nhất” mà không công khai phân bố → nêu đây là kết quả theo mô hình, giải thích phân bố và phụ thuộc, thử giả định thay thế; nếu chưa biện minh được mô hình thì quay về kịch bản định tính hoặc khoảng chủ quan. Tăng số vòng chỉ giảm nhiễu tính toán, không sửa được giả định thiếu căn cứ.

## Bài thực hành

Sáu bài dưới đây độc lập và tăng dần từ tính toán đến thiết kế quyết định. Mọi số liệu là giả định; không cộng dồn thay đổi giữa các bài. Dùng `S = R × Δp / E`, trong đó R là người dùng đủ điều kiện/28 ngày, Δp là mức tăng tuyệt đối dạng thập phân và E là người-tuần.

1. **Tính lại khi công sức tăng.** C có R = 6.000, Δp = 0,01; E ban đầu là 2 nhưng được điều chỉnh thành 3. B có điểm cơ sở 25. Tính S mới của C, ghi thay đổi thứ hạng và viết một câu kết luận không biến điểm thành sự chắc chắn.
2. **Đổi đúng đơn vị tác động.** B có R = 2.500, E = 3 và Δp tăng từ 3,0 lên 3,8 điểm phần trăm. C giữ điểm cơ sở 30. Tính điểm mới của B, chọn cách hiển thị phù hợp dữ liệu ước lượng và nêu điều chưa được chứng minh từ chênh lệch điểm.
3. **Xử lý dữ liệu thiếu và biên mẫu số.** D có R = 1.000, E = 2 nhưng tác động chưa rõ. Epsilon có R = 800, Δp = 0,02 và ô công sức bằng 0 vì chưa ai ước lượng. Lập bảng hai dòng gồm điểm hiển thị, lỗi cần xử lý và người/đầu việc cần xác minh. Không được tự điền dữ kiện còn thiếu.
4. **Kiểm tra tổ hợp kịch bản.** F có hai phương án tiếp cận: nhóm hẹp R = 2.000, Δp = 0,03, E = 2; nhóm rộng R = 5.000, Δp = 0,008, E = 3. Hãy tính hai điểm, giải thích vì sao không được ghép R = 5.000 với Δp = 0,03 chỉ để tạo kịch bản thuận lợi, rồi viết một dòng nhãn bất định đúng nghĩa cho bảng.
5. **Chọn việc học thêm.** C có R = 6.000, Δp = 0,01, E = 2 và B có S = 25. Công sức C có thể lên tới 3; tác động hiện mới dựa vào lời nói người dùng. Đội chỉ đủ sức làm một đầu việc kiểm chứng trước buổi lập kế hoạch. Đề xuất đầu việc, đầu vào cần làm rõ, ngưỡng khiến đổi hành động và một điều kiện khiến đầu việc đó không đáng làm.
6. **Tổng hợp phiếu quyết định.** G có S cơ sở 28 với kịch bản bất lợi 10, thuận lợi 50; H có S cơ sở 26 với kịch bản bất lợi 22, thuận lợi 31. Đây chỉ là ba kịch bản chủ quan; G còn phụ thuộc tích hợp chưa khảo sát, H không có phụ thuộc đó. Đội chưa chấp nhận một cam kết khó đảo ngược và sẽ họp lại sau năm ngày làm việc. Viết ghi chú tối đa năm câu, có hành động hiện tại, chủ trì, giả định chưa kiểm chứng, điều kiện xem lại và nhánh nếu bằng chứng vẫn chưa đủ; không suy ra xác suất từ ba điểm.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. `6.000 × 0,01 / 3 = 20`, thấp hơn B cơ sở 25; thứ tự cơ sở đổi từ C trên B sang C dưới B. Có thể viết: “Với E mới bằng 3 và các đầu vào khác giữ nguyên, C kém B theo thước đo hiện tại; cần đọc kết quả cùng bất định của cả hai.” Câu này không gọi B chắc chắn tốt hơn vì các đầu vào vẫn là ước lượng.
2. Đổi 3,8 điểm phần trăm thành `0,038`: `2.500 × 0,038 / 3 ≈ 31,67`, hiển thị khoảng 32 theo cách làm tròn của bảng. B vượt C cơ sở 30 nhưng chênh lệch đó không chứng minh B chắc thắng; tác động, reach và công sức của cả hai vẫn có thể thay đổi. Giữ giá trị chưa làm tròn trong phép tính để tránh sai số tích lũy.
3. Dữ liệu thiếu không phải tác động 0 và mẫu số 0 không tạo “điểm vô hạn” hợp lệ; cả hai chưa được xếp hạng bằng công thức này. Bảng xử lý có thể ghi:

   | Hạng mục | Điểm hiển thị | Lỗi cần xử lý | Người và đầu việc xác minh |
   |---|---|---|---|
   | D | Chưa tính được | Thiếu Δp | Người phụ trách sản phẩm và phân tích xác minh căn cứ tác động |
   | Epsilon | Chưa tính được | E bằng 0 do chưa ước lượng | Kỹ thuật phân rã và ước lượng công sức gồm đo lường, kiểm thử, triển khai |

4. Nhóm hẹp: `2.000 × 0,03 / 2 = 30`; nhóm rộng: `5.000 × 0,008 / 3 ≈ 13,33`, có thể hiển thị khoảng 13. Hai cặp R và Δp thuộc hai phạm vi khác nhau; ghép cận có thể tạo một nhóm người dùng không tồn tại. Nhãn phù hợp: “Hai kịch bản phạm vi giả định, chưa gán xác suất; R và Δp được giữ theo từng nhóm, không phải khoảng tin cậy.”
5. Có thể chọn khảo sát kỹ thuật để xác minh E vì khi R và Δp giữ cơ sở, C chỉ vượt B nếu `E < 2,4`. Nếu E = 3, S còn 20 và đội chuyển sang xét phương án khác hoặc giảm phạm vi, đồng thời không quên tác động vẫn yếu. Cũng có thể chọn nghiên cứu hành vi quanh ngưỡng tác động lớn hơn khoảng 0,83 điểm phần trăm khi E = 2 nếu đo được. Việc học thêm không đáng làm nếu quá chậm, quá tốn, không đủ độ phân giải quanh ngưỡng hoặc dù kết quả nào đội cũng hành động như cũ; khi đó nên giảm cam kết thay vì hứa nghiên cứu sẽ giải quyết hết.
6. Một đáp án năm câu: “Đội chưa cam kết xây đầy đủ G chỉ vì điểm cơ sở 28 cao hơn H là 26. Trong năm ngày làm việc, kỹ thuật khảo sát tích hợp G và người phụ trách sản phẩm kiểm tra căn cứ tác động cùng các ràng buộc của cả hai lựa chọn. Các kịch bản 10–28–50 và 22–26–31 là giả định, chưa cho biết xác suất phương án nào thắng. Ở cuộc họp sau năm ngày, chủ trì sản phẩm dùng đầu vào cập nhật để so lại và chỉ đề xuất cam kết nếu mức rủi ro, phụ thuộc và khả năng đảo ngược đã được chấp thuận. Nếu bằng chứng vẫn thiếu, đội thu hẹp phạm vi học thêm hoặc hoãn cam kết lớn, ghi rõ chi phí cơ hội thay vì ép bảng xếp hạng.” Đáp án đạt vì phân biệt hành động hiện tại với kết luận chưa thể đưa ra, có người phụ trách, mốc xem lại và nhánh chưa rõ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khoảng điểm 6–65 dựng từ các kịch bản không tự động là khoảng tin cậy 95%?
2. C có điểm cơ sở 30, A và B đều 25. Vì sao chưa thể kết luận C chắc chắn tốt hơn? Nêu hai đầu vào còn bất định.
3. Confidence bằng 80% trong một quy ước RICE có mặc nhiên là xác suất thành công 80% không? Vì sao?
4. Phân tích một biến khác bảng kịch bản đồng thời thay nhiều biến ở điểm nào? Khi nào ngưỡng vừa tính phải được tính lại?
5. Vì sao các khoảng chồng lấn không bắt buộc đội dừng mọi hành động, và cũng không đủ để nói hai lựa chọn tương đương thống kê?
6. Điều gì sai khi hạ tác động vì ít bằng chứng rồi lại nhân confidence thấp cũng chỉ vì cùng lý do đó? Cần công khai điều gì nếu vẫn dùng cả hai?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Các cận đến từ giả định của đội, chưa phải thủ tục thống kê có mức bao phủ xác định. Với cách diễn giải tần suất, mức tin cậy 95% nói về tỷ lệ các khoảng bao phủ tham số khi lặp lại quy trình lấy mẫu trong các điều kiện của phương pháp, không biến ba kịch bản thành xác suất. Có thể tra cách diễn giải này trong [NIST: What are confidence intervals?](https://www.itl.nist.gov/div898/handbook/prc/section1/prc14.htm).
2. Điểm 30 phụ thuộc vào R = 6.000, Δp = 0,01 và E = 2. Ví dụ tác động chưa được kiểm chứng bằng hành vi và công sức có thể tăng; các kịch bản cho thấy thứ hạng có thể đảo. Điểm cơ sở chỉ mô tả một bộ giả định chứ không phủ mọi kết quả tương lai.
3. Không. Đó có thể chỉ là hệ số do đội quy ước để phản ánh mức hỗ trợ của bằng chứng; muốn diễn giải thành xác suất phải xác định sự kiện, mô hình và căn cứ hiệu chỉnh phù hợp. Vì vậy không đổi nhãn “confidence 80%” thành lời hứa tám trong mười sáng kiến sẽ thành công.
4. Phân tích một biến giữ các đầu vào khác cố định để tìm tác động riêng hoặc ngưỡng cục bộ; kịch bản thay một bộ đầu vào có quan hệ. Khi phạm vi, đối thủ so sánh hoặc đầu vào được giữ cố định thay đổi, ngưỡng cũ phải tính lại vì điều kiện suy ra nó đã khác.
5. Các khoảng chủ quan có thể chồng lấn nhưng đội vẫn có thể thử giới hạn, chọn theo khả năng đảo ngược hoặc học thêm với chi phí hợp lý. Chúng không tự có ý nghĩa kiểm định thống kê; kết luận tương đương cần câu hỏi, biên tương đương và phương pháp phù hợp, không chỉ nhìn hai cận trên bảng.
6. Có nguy cơ phạt cùng một bất định hai lần và làm chìm ý tưởng thiếu bằng chứng một cách khó thấy. Nếu dùng cả hai, phải giải thích từng điều chỉnh đang đại diện cho điều gì, tránh trùng lặp và cho xem kết quả trước/sau; nếu không phân biệt được thì chọn một cách thể hiện rõ ràng hơn.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ quyết định cần đưa ra, mục tiêu sản phẩm, phân khúc và cửa sổ thời gian dùng chung.
- [ ] Chỉ dùng reach đủ điều kiện; phân biệt mức tăng điểm phần trăm với phần trăm tăng tương đối.
- [ ] Kiểm tra E dương, cùng đơn vị và đã gồm xây dựng, đo lường, kiểm thử, triển khai; dữ liệu thiếu được gắn nhãn thay vì thay bằng 0.
- [ ] Mỗi đầu vào chính có căn cứ, thời điểm, giới hạn ngoại suy và người chịu trách nhiệm xác minh.
- [ ] Ghi rõ loại khoảng hoặc kịch bản; không gắn “95%”, xác suất thắng hay kỳ vọng khi chưa có mô hình tương ứng.
- [ ] Kiểm tra các giá trị trong từng kịch bản có thể đồng thời xảy ra; không ghép cận thuận lợi tùy tiện hay cộng trùng tác động.
- [ ] Tính lại ngưỡng đảo lựa chọn và kiểm tra độ nhạy của các biến, thang điểm hoặc trọng số quan trọng.
- [ ] Quy tắc làm tròn phù hợp chất lượng đầu vào; không ép thứ hạng bằng các số lẻ không có ý nghĩa và không phạt trùng bất định.
- [ ] Tách điều kiện loại trừ và chỉ số bảo vệ khỏi điểm tổng; có hành động cho trường hợp vi phạm hoặc bằng chứng chưa đủ.
- [ ] Phiếu quyết định giữ bản ước lượng gốc, nêu hành động, chủ trì, phạm vi cam kết và mốc/điều kiện xem lại có thể kiểm tra.

## Kết luận

Bảng chấm điểm hữu ích không phải vì nó cho ra một thứ tự thật đẹp, mà vì nó làm rõ **đội đang tin điều gì và điều gì có thể khiến đội đổi ý**. Hãy thống nhất đơn vị và mục tiêu, giữ dấu vết bằng chứng, thể hiện khoảng hoặc kịch bản đúng nghĩa, kiểm tra độ nhạy và ghi lại điều kiện hành động. Khi các lựa chọn gần ngang nhau, thừa nhận độ phân giải hiện tại thường tốt hơn việc thêm số lẻ để tạo một người thắng giả tạo.

## Tài liệu tham khảo

- [Intercom — RICE: Simple prioritization for product managers](https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers)
  - Tra định nghĩa reach, impact, confidence, effort và cách dùng điểm như hỗ trợ quyết định thay vì quy tắc xếp lịch cứng.
- [NIST/SEMATECH e-Handbook — What are confidence intervals?](https://www.itl.nist.gov/div898/handbook/prc/section1/prc14.htm)
  - Tra ý nghĩa mức tin cậy và điều kiện diễn giải khoảng thống kê; đối chiếu để không gọi khoảng chủ quan là khoảng tin cậy.
- [HM Treasury — Use of Multi-Criteria Decision Analysis in options appraisal of economic cases](https://www.gov.uk/government/publications/green-book-supplementary-guidance-multi-criteria-decision-analysis/use-of-multi-criteria-decision-analysis-in-options-appraisal-of-economic-cases)
  - Tra mục 4.5 về kiểm tra độ nhạy của thứ hạng khi điểm và trọng số thay đổi. Đây là hướng dẫn trong bối cảnh thẩm định chính sách; bài học chỉ vận dụng nguyên tắc minh bạch giả định, không tuyên bố bảng ưu tiên đơn giản tương đương một quy trình MCDA đầy đủ.
