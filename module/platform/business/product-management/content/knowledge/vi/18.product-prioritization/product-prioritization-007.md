# Hiểu cost of delay và sử dụng WSJF khi phù hợp bối cảnh

> **Trọng tâm bài học:** Diễn đạt giá trị bị mất khi kết quả đến muộn, rồi kết hợp tổn thất đó với thời gian thực hiện để đề xuất thứ tự công việc. **Nguyên tắc cốt lõi:** WSJF chỉ hỗ trợ quyết định trong các giả định đã công khai; hạn chót bắt buộc, phụ thuộc và bằng chứng nhu cầu phải được kiểm tra trước khi biến tỷ số thành kế hoạch.

## Mục tiêu học tập

- Phân biệt tổng giá trị, chi phí triển khai và tổn thất do trì hoãn.
- Xây dựng một ước lượng CoD có đơn vị, thời gian và giả định rõ ràng.
- Tính WSJF từ dữ liệu kinh tế hoặc dùng điểm tương đối mà không đánh đồng hai cách.
- Kiểm tra độ nhạy để xác định khi nào kết quả xếp hạng cần nhường cho ràng buộc, bằng chứng hoặc phân tích kịch bản.
- Lập bản ghi giải thích thứ tự ưu tiên, điều kiện làm thay đổi thứ tự đó và số liệu cần theo dõi sau phát hành.

## 1. Bài toán: làm trước điều gì để mất ít giá trị nhất?

Một nhóm sản phẩm thường có nhiều việc đáng làm hơn năng lực triển khai: sửa luồng thanh toán, hỗ trợ một phân khúc mới, giảm thao tác thủ công hoặc chuẩn bị cho đợt ra mắt. Câu hỏi không chỉ là “Việc nào có giá trị lớn nhất?”, mà còn là “Nếu việc này chậm thêm, chúng ta mất gì?”.

Một tính năng có tổng giá trị lớn chưa chắc phải làm trước. Nó có thể mất nhiều tháng, trong khi một cải tiến nhỏ hơn có thể ngăn tổn thất đáng kể ngay trong tuần tới. Ngược lại, việc ngắn nhất cũng chưa chắc nên được chọn nếu trì hoãn một việc khác sẽ làm mất một cơ hội không thể lấy lại.

**Cost of delay**, viết tắt là **CoD**, giúp diễn đạt cái giá của việc chậm tạo ra một kết quả. **Weighted Shortest Job First**, viết tắt là **WSJF**, dùng thông tin đó cùng thời gian thực hiện để hỗ trợ sắp xếp thứ tự công việc. Trong quản lý sản phẩm, hai khái niệm này nối vấn đề của người dùng với quyết định ưu tiên, phạm vi phát hành và lộ trình. Chúng không thay thế việc kiểm chứng nhu cầu hoặc quyết định chiến lược.

## 2. Cost of delay thực sự đo điều gì?

### 2.1. Giá trị bị mất vì kết quả đến muộn

Giả sử cùng một cải tiến được đưa vào sử dụng ở hai thời điểm khác nhau. Mọi yếu tố khác được giữ tương đương. CoD của khoảng trì hoãn là chênh lệch giá trị kỳ vọng giữa hai phương án đó:

```text
CoD của việc chậm thêm Δt = V(t) − V(t + Δt)

V(t): giá trị kỳ vọng nếu kết quả bắt đầu tạo tác động tại thời điểm t
Δt: khoảng thời gian trì hoãn đang xét
```

Nếu trong một khoảng ngắn, mỗi tuần chậm đều làm mất xấp xỉ cùng lượng giá trị, có thể dùng một tốc độ tổn thất:

```text
Tốc độ CoD = giá trị kỳ vọng mất đi / đơn vị thời gian
CoD trong khoảng trì hoãn ≈ tốc độ CoD × thời gian trì hoãn
```

Ví dụ, một công cụ tự phục vụ có thể giảm chi phí xử lý hỗ trợ khoảng 12 triệu đồng mỗi tuần sau khi được áp dụng. Nếu triển khai chậm ba tuần và tác động tương đối ổn định, tổn thất do trì hoãn xấp xỉ 36 triệu đồng. Đây là **ước lượng so với phương án triển khai sớm hơn**, không phải một khoản tiền phạt chắc chắn xuất hiện trong sổ kế toán.

Mốc kết thúc phải là lúc kết quả thực sự có thể tạo giá trị. “Lập trình xong” chưa đủ nếu còn chờ tích hợp, cấp phép, triển khai, đào tạo hoặc khách hàng chuyển sang sử dụng. Với phát hành theo giai đoạn, giá trị có thể xuất hiện dần thay vì xuất hiện toàn bộ ở một ngày duy nhất.

### 2.2. Ba đại lượng không được trộn lẫn

| Đại lượng | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Tổng giá trị kỳ vọng | Nếu làm, kết quả này có thể tạo ra bao nhiêu giá trị trong kỳ đánh giá? | Lợi ích kỳ vọng trong 12 tháng |
| Chi phí triển khai | Phải đầu tư bao nhiêu để tạo và duy trì kết quả? | Công phát triển, chi phí vận hành, hỗ trợ |
| Cost of delay | Nếu kết quả đến muộn hơn một khoảng thời gian, mất thêm bao nhiêu? | Mất lợi nhuận đóng góp hoặc tiếp tục tốn chi phí mỗi tuần |

Một khoản chi phí phát triển cao không tự động làm CoD cao. Một tính năng quan trọng về chiến lược cũng không tự động mất giá trị nhanh khi bị lùi một tuần. Ngược lại, một sửa lỗi nhỏ có thể có CoD rất cao nếu người dùng liên tục không hoàn thành được tác vụ cốt lõi.

Khi so sánh phương án, thống nhất việc giá trị được đo trước hay sau những chi phí nào. Không lấy lợi ích ròng đã trừ một khoản chi phí rồi trừ chính khoản đó lần nữa. Nếu chi phí triển khai thay đổi theo ngày bắt đầu, cần đưa thay đổi đó vào mô hình kinh tế thay vì ngầm cho rằng chi phí luôn như nhau.

### 2.3. Giá trị không chỉ là doanh thu

CoD có thể đến từ:

- **Lợi nhuận đóng góp bị bỏ lỡ:** người dùng chưa hoàn thành giao dịch hoặc chưa tiếp cận một sản phẩm phù hợp.
- **Chi phí đang tiếp tục phát sinh:** xử lý thủ công, hỗ trợ, hạ tầng hoặc sửa dữ liệu.
- **Tổn hại trải nghiệm và giữ chân:** người dùng phải làm lại, bỏ dở hoặc rời đi.
- **Rủi ro:** tiếp tục phơi nhiễm trước một sự cố hoặc chưa đáp ứng yêu cầu bắt buộc.
- **Cơ hội bị đóng lại:** mùa mua sắm, tích hợp với đối tác hoặc một đợt ra mắt có thời hạn.
- **Học hỏi bị chậm:** chưa có bằng chứng để dừng hoặc thay đổi một khoản đầu tư lớn.

Không phải tác động nào cũng quy đổi tiền một cách có trách nhiệm. Có thể ghi nhận chỉ số phi tiền tệ, mức độ chắc chắn và một ràng buộc riêng. Không cần gán giá tiền tùy tiện cho quyền riêng tư, an toàn hoặc nghĩa vụ bắt buộc chỉ để tất cả cùng lọt vào một bảng điểm.

## 3. CoD thay đổi theo thời gian

Câu “Việc này rất gấp” chưa nói được sự khẩn cấp tăng ra sao. Cần hỏi: chậm từ tuần này sang tuần sau khác gì chậm từ tháng sau sang tháng kế tiếp?

| Dạng tác động của trì hoãn | Đặc điểm | Hệ quả cho ưu tiên |
|---|---|---|
| Tổn thất tương đối đều | Mỗi tuần tiếp tục phát sinh một lượng chi phí hoặc bỏ lỡ lợi ích gần giống nhau | Có thể dùng tốc độ CoD ổn định trong một khoảng ngắn |
| Có mốc thời hạn | Trễ qua một mốc làm mất hợp đồng, lỡ sự kiện hoặc phát sinh hậu quả lớn | Phân tích ngày cần hoàn thành và khả năng đáp ứng, không chỉ lấy điểm trung bình |
| Cửa sổ cơ hội thu hẹp | Nhu cầu có tính mùa vụ hoặc giá trị giảm dần khi thị trường thay đổi | Ước lượng giá trị còn lại ở từng ngày phát hành |
| Tổn thất tăng dần | Nợ vận hành, người dùng bị ảnh hưởng hoặc rủi ro tích lũy theo thời gian | Cập nhật CoD, không giữ nguyên một con số suốt nhiều quý |

Ví dụ giả định: chức năng xuất báo cáo phục vụ một đợt kiểm toán có hạn sử dụng khác với một cải tiến tiết kiệm đều hai giờ làm việc mỗi ngày. Với báo cáo, chậm một ngày trước mốc có thể còn chấp nhận được; chậm qua mốc lại gây hậu quả hoàn toàn khác. Một tốc độ CoD trung bình cho cả quý có thể che khuất khác biệt này.

Với công việc có hạn chót:

1. Phân biệt **ngày mong muốn** với **hạn chót có hậu quả thật**.
2. Ghi nguồn xác nhận hạn chót và hậu quả khi trễ.
3. Ước lượng khoảng thời gian hoàn thành, kể cả kiểm thử và phát hành.
4. Tính thời điểm bắt đầu đủ sớm theo mức bất định và mức chấp nhận rủi ro.
5. Nếu không còn khả năng đạt hạn, quyết định giảm phạm vi, đổi phương án hoặc xử lý hậu quả. Không tiếp tục cộng điểm “khẩn cấp” để che đi một kế hoạch bất khả thi.

CoD có thể nhỏ hoặc bằng không trong một số khoảng. Trong vài trường hợp, chờ có chủ đích còn tạo lợi ích, chẳng hạn có thêm bằng chứng quan trọng trước một quyết định khó đảo ngược. Khi đó, cần so sánh cả giá trị của thông tin và tổn thất do chờ, thay vì giả định rằng làm ngay luôn tốt hơn.

## 4. Ước lượng CoD từ vấn đề của người dùng

### 4.1. Đi từ cơ chế tác động đến con số

Một ước lượng có thể kiểm tra thường có bốn lớp:

```text
Vấn đề đang xảy ra
→ hành vi hoặc chi phí có thể thay đổi
→ mức tác động kỳ vọng trong một đơn vị thời gian
→ bằng chứng, giả định và khoảng bất định
```

Ví dụ giả định về luồng thanh toán:

- Có 2.000 lượt bắt đầu thanh toán mỗi tuần thuộc phạm vi được cải tiến.
- Nhóm kỳ vọng tăng tỷ lệ hoàn thành thêm 2 điểm phần trăm, không phải tăng tương đối 2%.
- Lợi nhuận đóng góp trung bình là 150.000 đồng trên mỗi đơn hàng tăng thêm.
- Giả định lưu lượng và tác động giữ tương đối ổn định trong bốn tuần sắp tới.

```text
Đơn hàng tăng thêm kỳ vọng mỗi tuần = 2.000 × 0,02 = 40
Tốc độ CoD ước lượng = 40 × 150.000 = 6.000.000 đồng/tuần
Chậm bốn tuần ≈ 24.000.000 đồng lợi nhuận đóng góp bị bỏ lỡ
```

Con số 2 điểm phần trăm cần có cơ sở: thí nghiệm trước đó, một nhóm người dùng tương đồng hoặc dữ liệu xác định ma sát có thể xử lý. Không được lấy tỷ lệ bỏ dở hiện tại rồi giả định sẽ khôi phục toàn bộ bằng một thay đổi giao diện.

Nếu lợi nhuận đóng góp đã phản ánh chi phí biến đổi, không trừ những chi phí đó lần nữa. Nếu các đơn hàng chỉ dịch chuyển từ kênh khác sang, cần tính phần tăng thêm thực sự, không tính toàn bộ doanh thu của kênh mới.

### 4.2. Dùng khoảng ước lượng, không che sự thiếu chắc chắn

Thay vì khẳng định chính xác 6 triệu đồng/tuần, nhóm có thể lập ba kịch bản:

| Kịch bản | Mức tăng tỷ lệ hoàn thành | Tốc độ CoD ước lượng |
|---|---:|---:|
| Thấp | 1 điểm phần trăm | 3 triệu đồng/tuần |
| Cơ sở | 2 điểm phần trăm | 6 triệu đồng/tuần |
| Cao | 3 điểm phần trăm | 9 triệu đồng/tuần |

Đây là các kịch bản để thảo luận, không mặc nhiên là các phân vị thống kê. Chỉ gọi là “khoảng tin cậy” khi có phương pháp thống kê phù hợp và đủ dữ liệu.

Với rủi ro, có thể dùng tổn thất kỳ vọng để hỗ trợ quyết định:

```text
Tổn thất kỳ vọng trong một khoảng thời gian
= xác suất xảy ra trong khoảng đó × mức thiệt hại nếu xảy ra
```

Chỉ phần rủi ro được công việc thực sự làm giảm mới là lợi ích của công việc. Một thay đổi giảm 30% mức phơi nhiễm không được nhận toàn bộ giá trị của việc loại bỏ rủi ro. Tổn thất kỳ vọng cũng không đủ để quyết định các trường hợp có hậu quả nghiêm trọng hoặc nghĩa vụ bắt buộc; những trường hợp đó cần ràng buộc và người có trách nhiệm quyết định.

### 4.3. Một phiếu CoD tối thiểu

Trước buổi ưu tiên, người phụ trách sản phẩm nên ghi được:

- Vấn đề, nhóm người dùng và kết quả mong muốn.
- Mốc bắt đầu so sánh, khoảng trì hoãn đang xét và thời điểm giá trị bắt đầu xuất hiện.
- Cách tính, đơn vị, nguồn dữ liệu và ngày cập nhật.
- Kịch bản thấp, cơ sở, cao; giả định có ảnh hưởng lớn nhất.
- Điều gì đã biết, điều gì chỉ là giả thuyết và bằng chứng nào còn thiếu.
- Hạn chót, phụ thuộc hoặc ràng buộc không thể đánh đổi bằng điểm số.

Mục tiêu không phải biến buổi ưu tiên thành bài toán kế toán quá chi tiết. Mục tiêu là làm lộ khác biệt có thể thay đổi quyết định. Nếu các bên không thống nhất về con số, hãy tìm giả định gây khác biệt thay vì lấy trung bình ý kiến một cách máy móc.

## 5. WSJF: kết hợp cái giá của việc chậm với thời gian thực hiện

### 5.1. Công thức kinh tế

Với các công việc có thể so sánh trên cùng một nguồn lực giới hạn:

```text
WSJF = tốc độ cost of delay / thời gian thực hiện công việc

Sắp xếp theo WSJF giảm dần.
```

Nếu CoD được trình bày là tổn thất trong một khoảng chuẩn, chẳng hạn “tổn thất khi chậm một tuần”, mọi công việc phải dùng cùng khoảng chuẩn đó. Không trộn “tổn thất mỗi tuần” của một việc với “tổng lợi ích một năm” của việc khác.

Tên gọi có chữ “shortest” nhưng WSJF không đơn giản là chọn việc ngắn nhất. Một việc dài vẫn có thể đứng trước nếu tổn thất do chậm đủ lớn. Tỷ số cũng không phải lợi tức đầu tư, lợi nhuận hàng tuần hay tỷ lệ chắc chắn thành công; nó là chỉ báo để so sánh thứ tự trong một mô hình cụ thể.

### 5.2. Vì sao tỷ số này có ý nghĩa?

Xét hai công việc A và B. Tốc độ CoD lần lượt là `cA`, `cB`; thời gian thực hiện là `pA`, `pB`. Cả hai sẵn sàng bắt đầu, độc lập và phải đi qua cùng một nhóm chỉ làm một việc tại một thời điểm.

- Nếu A trước B, phần tổn thất do B phải chờ A là `cB × pA`.
- Nếu B trước A, phần tổn thất do A phải chờ B là `cA × pB`.

Chọn A trước có lợi hơn khi:

```text
cB × pA < cA × pB
Tương đương: cA / pA > cB / pB
```

Đó là trực giác kinh tế của WSJF: không chỉ hỏi một việc mất bao lâu, mà còn hỏi việc đó sẽ khiến những việc khác phải chờ với cái giá nào.

Kết quả này dựa trên các giả định quan trọng: tốc độ CoD tương đối ổn định, thời gian thực hiện đủ xác định, công việc độc lập, cùng sẵn sàng, một nguồn lực thực hiện tuần tự và giá trị chủ yếu xuất hiện khi hoàn thành. Khi có nhiều nhóm song song, phụ thuộc phức tạp, hạn chót hoặc lợi ích xuất hiện dần, bảng tỷ số chỉ là một đầu vào, không còn là lời giải tối ưu đầy đủ.

### 5.3. Mẫu số nên là gì?

Trong mô hình kinh tế trên, mẫu số là thời gian công việc chiếm dụng năng lực đang giới hạn dòng giao hàng. Trong thực tế, cần làm rõ:

- Đang xếp hàng cho cùng một nhóm, cùng một chuyên môn hiếm hay nhiều nguồn lực khác nhau?
- Ước lượng có bao gồm tích hợp, kiểm thử và những việc cần thiết để phát hành không?
- Có chờ một bên ngoài mà làm sớm hơn cũng không rút ngắn được không?
- Công việc có thể chia nhỏ để một phần kết quả tạo giá trị sớm hơn không?

Story point hoặc kích thước tương đối chỉ là đại diện cho thời gian trong những điều kiện phù hợp, thường trong cùng một nhóm có cách ước lượng nhất quán. Không lấy 5 điểm của nhóm A so với 5 điểm của nhóm B như thể đó là cùng số ngày. Cũng không cộng thời gian chờ do chính hàng ưu tiên tạo ra vào mẫu số rồi dùng nó để xếp lại hàng một cách vòng tròn.

Nếu phần chờ bên ngoài làm thay đổi ngày có giá trị, hãy thể hiện rõ trên lịch và phân tích kịch bản. Nếu một chuyên môn là nút thắt thật, việc tối ưu năng lực của chuyên môn đó quan trọng hơn một tỷ số dựa trên tổng công của tất cả các vai trò.

**Điều kiện dữ liệu:** Mẫu số phải lớn hơn 0. Một hạng mục có thời gian bằng 0 cần được kiểm tra lại: nó đã hoàn thành, thiếu ước lượng hay còn công phát hành chưa tính? Không chia cho 0 hoặc tự thay bằng một số cực nhỏ để đẩy hạng mục lên đầu. Thời gian âm là dữ liệu không hợp lệ; CoD bằng 0 cần được giải thích bằng khoảng thời gian đang xét, không tự kết luận công việc vô giá trị.

## 6. Sản phẩm mẫu: quyết định thứ tự để giảm tổn thất do trì hoãn

Các số dưới đây hoàn toàn giả định. Một nhóm sản phẩm chỉ có thể triển khai lần lượt một công việc tại một thời điểm. Ba việc đều đã đủ bằng chứng để làm, sẵn sàng bắt đầu và không phụ thuộc nhau. Giá trị bắt đầu khi từng việc hoàn thành.

| Công việc | Tốc độ CoD | Thời gian thực hiện | WSJF |
|---|---:|---:|---:|
| A: giảm lỗi ở luồng đặt hàng | 60 triệu đồng/tuần | 3 tuần | 20 |
| B: tự động hóa xử lý yêu cầu hỗ trợ | 24 triệu đồng/tuần | 1 tuần | 24 |
| C: giảm chi phí đối soát | 18 triệu đồng/tuần | 2 tuần | 9 |

Theo tỷ số, thứ tự đề xuất là **B → A → C**. A có tốc độ CoD lớn nhất nhưng không đứng đầu, vì thực hiện B trước chỉ làm A chờ một tuần, trong khi thực hiện A trước khiến B chờ ba tuần.

Để kiểm tra, đặt tuần 0 làm mốc so sánh. Dùng mô hình tổn thất tích lũy đến lúc mỗi việc hoàn thành:

```text
Tổn thất của một việc = tốc độ CoD × thời điểm hoàn thành tính từ tuần 0
```

| Thứ tự | Thời điểm A hoàn thành | Thời điểm B hoàn thành | Thời điểm C hoàn thành | Tổng tổn thất |
|---|---:|---:|---:|---:|
| B → A → C | Tuần 4 | Tuần 1 | Tuần 6 | 60×4 + 24×1 + 18×6 = 372 triệu đồng |
| A → B → C | Tuần 3 | Tuần 4 | Tuần 6 | 60×3 + 24×4 + 18×6 = 384 triệu đồng |

Trong mô hình này, B trước A giảm tổn thất 12 triệu đồng so với A trước B. Cả hai lịch vẫn hoàn thành toàn bộ sau sáu tuần; khác biệt nằm ở thời điểm từng kết quả bắt đầu tạo giá trị.

Nếu chỉ tính phần chờ trước khi bắt đầu, tổng tương ứng là 132 và 144 triệu đồng. Chênh lệch vẫn là 12 triệu đồng vì phần tổn thất trong thời gian xử lý của mỗi việc là hằng số ở cả hai lịch. Phải chọn một cách tính và trình bày nhất quán, không cộng hai loại tổng này với nhau.

Kết luận chỉ có hiệu lực trong các giả định đã nêu. Nếu B cần một tích hợp chưa sẵn sàng, nếu A có hạn chót trước tuần 4 hoặc nếu A đang gây sự cố nghiêm trọng, cần phân tích lại. Không dùng kết quả 372 triệu đồng để tuyên bố đây là lịch tốt nhất cho mọi tình huống.

### 6.1. Đầu ra hoàn chỉnh: bản ghi quyết định ưu tiên

Trong tình huống giả định này, nhóm phục vụ người đặt hàng và nhân viên vận hành. Mục tiêu là giảm tổng tổn thất trong sáu tuần, không phải tối đa hóa số lượng tính năng được khởi động. Phạm vi A là sửa lỗi đặt hàng, B là tự động hóa yêu cầu hỗ trợ đủ điều kiện, C là cải tiến đối soát; thời gian ở bảng trên đã bao gồm kiểm thử và phát hành từng phạm vi.

| Trường quyết định | Nội dung đã chốt trong kịch bản cơ sở |
|---|---|
| Mốc và nguồn dữ liệu | Tuần 0; bộ dữ liệu giả định A/B/C của bài học, không phải số liệu doanh nghiệp thực |
| Ràng buộc nguồn lực | Một nhóm, một việc đang thực hiện; không có hạn chót cứng hay phụ thuộc giữa ba việc |
| Mô hình so sánh | CoD ổn định trong sáu tuần; tính tổn thất đến khi từng việc hoàn thành; không cộng lại tổng tổn thất chờ trước khi bắt đầu |
| Thứ tự thực hiện | B từ tuần 0 đến 1; A từ tuần 1 đến 4; C từ tuần 4 đến 6 |
| Lý do | Tỷ số B = 24, A = 20, C = 9; lịch B → A → C có tổng 372 triệu đồng, thấp hơn A → B → C đúng 12 triệu đồng trong mô hình |
| Phân công kiểm chứng | Người phụ trách sản phẩm xác nhận giả thuyết tác động; trưởng nhóm triển khai xác nhận thời gian và sẵn sàng; vận hành xác nhận phạm vi hỗ trợ/đối soát |
| Điều kiện mở lại quyết định | B được ước lượng lại quá 1,2 tuần; xuất hiện phụ thuộc chưa sẵn sàng; A có hạn hoàn thành trước tuần 4; hoặc cơ chế tạo giá trị thay đổi |
| Kế hoạch đo | Theo dõi lỗi đặt hàng của A, tỷ lệ yêu cầu đủ điều kiện được tự phục vụ và chi phí xử lý của B, thời gian/chi phí đối soát của C; so sánh với mức nền cùng phạm vi trước phát hành |
| Thời điểm rà soát | Kiểm tra lại trước khi bắt đầu mỗi việc; sau hai tuần sử dụng của từng cải tiến, đối chiếu tác động và thời gian thực tế với giả định, chưa tuyên bố nhân quả chỉ từ số trước/sau |

Bốn lựa chọn thiết kế cần giải thích được:

1. **Xếp B trước A dù A có CoD lớn hơn:** B ngắn nên giải phóng năng lực sớm; phép so sánh lịch cho thấy lợi ích của quyết định thay vì chỉ dựa vào nhãn “nhanh thắng”.
2. **Lấy thời điểm có thể sử dụng làm mốc hoàn thành:** nếu bỏ công phát hành ra ngoài mẫu số, nhóm sẽ đánh giá sai ngày giá trị bắt đầu và có thể đảo thứ tự không đúng.
3. **Tách gợi ý toán học khỏi điều kiện thực thi:** bản ghi lưu cả ràng buộc và tín hiệu mở lại quyết định, vì tỷ số không chứng minh nhu cầu và không bảo đảm một lịch luôn khả thi.
4. **Đo đúng cơ chế đã ước lượng:** chỉ số lỗi, chi phí xử lý và đối soát giúp kiểm tra ba nguồn CoD khác nhau; không lấy số lượt mở tính năng thay thế mọi kết quả.

### 6.2. Nhánh ngoại lệ và điều kiện nghiệm thu

Các dòng dưới là **các kịch bản thay thế độc lập**, đều bắt đầu lại tại tuần 0, không cộng dồn thay đổi:

| Given: điều kiện đầu vào | When: thay đổi cần xử lý | Then: đầu ra quyết định được chấp nhận |
|---|---|---|
| Giữ nguyên dữ liệu và giả định cơ sở | Nhóm chốt thứ tự | Chọn B → A → C; ghi hoàn thành ở tuần 1, 4, 6 và tổng tổn thất 372 triệu đồng |
| Chỉ thời gian B tăng thành 1,5 tuần | Nhóm tính lại trước khi bắt đầu | WSJF B = 16, nên chọn A → B → C; A xong tuần 3, B tuần 4,5, C tuần 6,5; tổng = 60×3 + 24×4,5 + 18×6,5 = 405 triệu đồng nếu CoD vẫn ổn định đến tuần 6,5 |
| Giữ thời gian cơ sở, nhưng A bắt buộc xong cuối tuần 3 | Nhóm kiểm tra hạn chót đã xác nhận | Chọn A → B → C, tổng 384 triệu đồng; loại lịch B → A → C vì A xong tuần 4, dù tổng cơ sở thấp hơn |
| B chưa có tích hợp cần thiết và chưa rõ ngày sẵn sàng | Nhóm kiểm tra khả năng bắt đầu | Không khởi động B chỉ vì tỷ số cao; ghi vướng mắc, xác minh ngày tích hợp và lập lại lịch khả thi, chưa công bố tổng tổn thất mới khi thiếu dữ liệu |

Ở nhánh B mất 1,5 tuần, phép so sánh bổ sung là B → A → C sẽ có tổng 24×1,5 + 60×4,5 + 18×6,5 = 423 triệu đồng. Lịch A → B → C giảm 18 triệu đồng so với lịch đó. Việc kéo kỳ đánh giá qua tuần 6 phải được công khai; nếu CoD thay đổi sau tuần 6 thì phải tính theo giai đoạn thay vì dùng ngay tổng 405 triệu đồng.

## 7. WSJF bằng điểm tương đối: hữu ích nhưng không phải phép đo tiền

Khi dữ liệu kinh tế chưa đủ, một cách chấm điểm tương đối thường dùng là:

```text
CoD tương đối = Giá trị kinh doanh/người dùng
              + Độ nhạy theo thời gian
              + Giảm rủi ro hoặc mở ra cơ hội

WSJF tương đối = CoD tương đối / Kích thước công việc tương đối
```

Ba thành phần giúp buổi trao đổi không chỉ xoay quanh doanh thu trước mắt:

- **Giá trị kinh doanh/người dùng:** mức đóng góp vào kết quả đã chọn, chẳng hạn tăng hoàn thành tác vụ hoặc giảm chi phí.
- **Độ nhạy theo thời gian:** giá trị bị giảm hoặc hậu quả tăng nhanh ra sao nếu chờ.
- **Giảm rủi ro/mở cơ hội:** mức giảm bất định, giảm phơi nhiễm hoặc tạo khả năng thực hiện bước quan trọng tiếp theo.

Đây là mô hình quy ước. Những điểm như 3, 5, 8 không phải đồng tiền và không có tỷ lệ chính xác như số đo vật lý. Việc cộng rồi chia điểm có ích như một cách cấu trúc thảo luận, nhưng không mang đầy đủ bảo đảm kinh tế của tỷ số CoD thực trên thời gian thực.

### 7.1. Ví dụ chấm tương đối

Giả sử cùng một nhóm so sánh ba hạng mục trong cùng mục tiêu quý. Nhóm chọn một hạng mục tham chiếu và thống nhất thang điểm tương đối trước khi chấm.

| Hạng mục | Giá trị | Nhạy theo thời gian | Giảm rủi ro/mở cơ hội | Tổng CoD tương đối | Kích thước | WSJF tương đối |
|---|---:|---:|---:|---:|---:|---:|
| Hướng dẫn thiết lập ban đầu | 8 | 3 | 2 | 13 | 8 | 1,63 |
| Điều chỉnh quy trình đối tác trước đợt ra mắt | 5 | 8 | 3 | 16 | 3 | 5,33 |
| Công cụ kiểm tra chất lượng dữ liệu | 3 | 2 | 8 | 13 | 5 | 2,60 |

Thứ tự gợi ý là điều chỉnh quy trình đối tác, công cụ kiểm tra dữ liệu, rồi hướng dẫn thiết lập. Đây là ba hạng mục khác với ví dụ kinh tế ở phần trước. Không thể lấy điểm 5,33 để kết luận hạng mục đầu tạo ra 5,33 triệu đồng hay có giá trị kinh tế chính xác gấp một số lần hạng mục khác.

### 7.2. Những quy ước cần thống nhất

1. **Cùng mục tiêu và khoảng thời gian.** Không chấm một hạng mục theo mục tiêu tăng trưởng tháng này và hạng mục khác theo toàn bộ lợi ích ba năm mà không điều chỉnh.
2. **Cùng mốc tham chiếu.** Dùng các ví dụ cụ thể cho mức thấp, trung bình, cao; không để mỗi người tự mang một thang điểm riêng.
3. **Không đếm trùng một tác động.** Nếu mất lợi nhuận do lỡ mùa vụ đã được tính trong một mô hình CoD bằng tiền, không cộng thêm chính tổn thất đó lần nữa dưới nhãn “khẩn cấp”. Trong bảng tương đối cũng phải giải thích khác biệt giữa các thành phần.
4. **Điểm phải đi cùng lý do.** Ghi bằng chứng và giả định, không chỉ giữ lại một ô số.
5. **Thảo luận chênh lệch trước khi chốt.** Nếu một người cho 2 và người khác cho 8, cần làm rõ họ đang nghĩ đến nhóm người dùng, hạn chót hoặc phạm vi nào.
6. **Không tạo độ chính xác giả.** Điểm gần nhau thường có nghĩa là hai lựa chọn khó phân biệt, không phải một lời hứa rằng 2,61 chắc chắn hơn 2,60.

Đừng đưa quá nhiều tiêu chí vào tử số chỉ để phản ánh mọi mong muốn. Khi mỗi hạng mục đều được chấm cao ở nhiều cột, bảng điểm mất khả năng phân biệt và dễ trở thành công cụ hợp thức hóa ý kiến có sẵn.

## 8. Khi nào nên và không nên dùng WSJF?

### 8.1. Bối cảnh phù hợp

WSJF hữu ích khi:

- Đã xác định mục tiêu sản phẩm và có một tập ứng viên hợp lý để so sánh.
- Cần quyết định thứ tự trong một hàng công việc có năng lực giới hạn.
- Các hạng mục có phạm vi tương đối rõ, có thể tạo ra kết quả khi hoàn thành.
- Thời gian và tổn thất do chậm có thể ước lượng đủ để thấy khác biệt.
- Nhóm sẵn sàng sửa thứ tự khi có bằng chứng hoặc năng lực thay đổi.

Một ứng dụng điển hình là chọn vài hạng mục tiếp theo cho cùng một nhóm sau khi đã kiểm tra điều kiện sẵn sàng. WSJF cũng có thể làm lộ cơ hội chia nhỏ một sáng kiến hoặc cho thấy cần thu thập dữ liệu nào trước quyết định.

### 8.2. Bối cảnh cần phương pháp bổ sung hoặc quyết định khác

| Bối cảnh | Vì sao không thể chỉ nhìn tỷ số? | Cách xử lý |
|---|---|---|
| Sự cố đang diễn ra hoặc nghĩa vụ bắt buộc | Không phải mọi hậu quả đều được phép đổi lấy điểm giá trị cao hơn | Áp dụng cơ chế xử lý sự cố, ràng buộc và người chịu trách nhiệm phù hợp |
| Chưa biết người dùng có cần giải pháp không | Điểm giá trị cao có thể chỉ là kỳ vọng chưa kiểm chứng | Thu hẹp giả thuyết, thực hiện nghiên cứu hoặc thử nghiệm có giới hạn |
| Nhiều phụ thuộc | Hạng mục điểm cao có thể chưa thể bắt đầu hoặc chưa tạo giá trị độc lập | Lập sơ đồ phụ thuộc, so sánh gói khả thi và bước mở khóa |
| Hạn chót hoặc cửa sổ cơ hội hẹp | CoD không ổn định theo thời gian | Phân tích lịch hoàn thành, phạm vi tối thiểu và kịch bản trễ |
| Nhiều nhóm có chuyên môn khác nhau | Không tồn tại một hàng tuần tự và một mẫu số chung đơn giản | Phân bổ năng lực theo ràng buộc nguồn lực, rồi ưu tiên trong từng dòng công việc |
| Quyết định danh mục dài hạn | Tỷ số có thể thiên về lợi ích sớm và việc nhỏ | Giữ các định hướng chiến lược và mức đầu tư danh mục trước khi xếp thứ tự thực thi |

WSJF không quyết định thị trường mục tiêu, định vị sản phẩm hoặc mục tiêu chiến lược thay cho người quản lý sản phẩm. Một danh sách việc nhỏ có tỷ số cao vẫn có thể dẫn sản phẩm đi sai hướng.

## 9. Đưa WSJF vào một quy trình ưu tiên có trách nhiệm

Sơ đồ thể hiện một vòng quyết định có nhánh xử lý ràng buộc, không phải đường tắt từ điểm số đến cam kết giao hàng:

```mermaid
flowchart TD
    A["Chốt vấn đề và kết quả cần tối ưu"] --> B["Kiểm tra hạn chót, an toàn và phụ thuộc"]
    B --> C{"Có ràng buộc chặn lịch?"}
    C -->|Có| D["Xác minh ràng buộc và lập phương án khả thi"]
    C -->|Không| E["Ước lượng CoD và thời gian cùng phạm vi"]
    D --> E
    E --> F["Tính WSJF và thứ tự đề xuất"]
    F --> G["Kiểm tra độ nhạy và ngày tạo giá trị"]
    G --> H{"Dữ liệu đủ để chốt?"}
    H -->|Chưa| I["Thu hẹp phạm vi hoặc bổ sung bằng chứng"]
    I --> E
    H -->|Đủ| J["Ghi quyết định và triển khai có giới hạn việc dở dang"]
    J --> K["Đo kết quả và cập nhật giả định"]
    K --> B
```

### Bước 1: Chốt kết quả cần tối ưu

Nêu vấn đề người dùng, chỉ số kết quả và ràng buộc. Ví dụ: giảm tỷ lệ bỏ dở thiết lập của nhóm khách hàng mới mà không làm tăng đáng kể yêu cầu hỗ trợ. Việc xác định mục tiêu giúp loại những ứng viên có vẻ hấp dẫn nhưng không phục vụ hướng sản phẩm hiện tại.

### Bước 2: Tách ràng buộc khỏi ứng viên có thể đánh đổi

Đánh dấu việc bắt buộc, sự cố và hạn chót đã được xác nhận. Quyết định phần năng lực cần dành cho chúng và công khai ảnh hưởng đến các việc còn lại. Không chấm “999 điểm” cho việc bắt buộc rồi giả vờ rằng cả bảng vẫn là một phép so sánh bình thường.

### Bước 3: Làm rõ phạm vi và điều kiện tạo giá trị

Mô tả một lát cắt có thể phát hành, đối tượng sử dụng và điều kiện nghiệm thu kết quả. Các hạng mục đưa vào so sánh không cần có cùng kích thước, nhưng phải có phạm vi và giá trị gắn với chính kích thước được ước lượng.

Nếu tách một sáng kiến thành thử nghiệm cho một phân khúc, chỉ tính lợi ích của thử nghiệm hoặc giá trị học hỏi hợp lý của nó. Không giữ toàn bộ lợi ích của sáng kiến lớn ở tử số rồi dùng thời gian của lát cắt nhỏ ở mẫu số.

### Bước 4: Ước lượng CoD và thời gian cùng người có thông tin

Người phụ trách sản phẩm làm rõ kết quả và bằng chứng; nhóm kỹ thuật làm rõ kích thước, rủi ro và phụ thuộc; bộ phận vận hành hoặc kinh doanh xác nhận các giả định liên quan. Mỗi người cung cấp thông tin thuộc chuyên môn của mình, không biến buổi chấm thành cuộc thương lượng để thắng điểm.

Ghi cả khoảng bất định. Với dữ liệu yếu, một hoạt động kiểm chứng ngắn có thể đáng làm hơn việc tranh luận thêm về một điểm số thiếu cơ sở.

### Bước 5: Tính thứ tự rồi thử làm nó thay đổi

Xếp theo tỷ số, sau đó hỏi:

- Nếu tác động thấp hơn dự kiến, thứ tự có đổi không?
- Nếu hạng mục đầu mất lâu gấp đôi, điều gì xảy ra?
- Nếu hạn chót hoặc phụ thuộc không đúng như giả định, lịch có còn khả thi không?
- Các công việc đứng sát nhau có thực sự phân biệt được bằng dữ liệu hiện có không?

Mục đích là biết quyết định có bền vững hay đang phụ thuộc vào một giả định mong manh.

### Bước 6: Chuyển thành kế hoạch có thể thực hiện

Kiểm tra năng lực thực tế, giảm việc đang làm dở và xác định hạng mục tiếp theo thực sự sẵn sàng. Không coi việc đứng đầu bảng là lý do tự động ngắt mọi công việc đang gần hoàn thành. Khi cân nhắc chuyển việc, tính phần thời gian còn lại, chi phí chuyển ngữ cảnh và ảnh hưởng đến ngày tạo giá trị; không tiếp tục chỉ vì đã tốn nhiều công trong quá khứ.

Lộ trình nên truyền đạt kết quả, thứ tự dự kiến và điều kiện thay đổi, không biến thứ tự WSJF thành cam kết ngày giao hàng chưa được kiểm tra.

### Bước 7: Đo và cập nhật

Sau phát hành, kiểm tra cả mức sử dụng, thay đổi hành vi và kết quả kinh doanh phù hợp. Nếu có thể, dùng thiết kế thử nghiệm hoặc phương án so sánh để tránh quy toàn bộ thay đổi sau phát hành cho tính năng mới.

So sánh tác động và thời gian thực tế với giả định ban đầu để cải thiện cách ước lượng. Cập nhật khi có tín hiệu quan trọng như thay đổi hạn chót, lưu lượng, phạm vi hoặc năng lực; không chấm lại toàn bộ mỗi ngày chỉ để phản ứng với dao động nhỏ.

## 10. Kiểm tra độ nhạy, phụ thuộc và việc chia nhỏ

### 10.1. Một thay đổi nhỏ có thể làm đảo thứ tự

Quay lại ví dụ A và B: A có CoD 60 triệu đồng/tuần, thời gian 3 tuần, WSJF bằng 20. B có CoD 24 triệu đồng/tuần và thời gian 1 tuần, WSJF bằng 24.

Nếu B thực tế cần 1,5 tuần thì WSJF của B còn 16, thấp hơn A. Với CoD giữ nguyên, hai việc hòa nhau khi:

```text
24 / thời gian của B = 20
Thời gian của B = 1,2 tuần
```

Vậy câu hỏi quan trọng không phải “B có điểm 24 hay 23,8?”, mà là “B có thực sự hoàn thành để tạo giá trị trong khoảng không quá 1,2 tuần không?”. Nếu ước lượng của B trải từ một đến hai tuần, cần làm rõ một phụ thuộc có thể hữu ích hơn việc tiếp tục làm đẹp bảng điểm.

Khi các khoảng hợp lý đều cho cùng thứ tự, quyết định tương đối vững. Khi thứ tự đổi qua nhiều kịch bản, có thể chọn theo mục tiêu chiến lược, độ đảo ngược hoặc đầu tư một bước học hỏi nhỏ. Ghi rõ vì sao, không ép bảng số đưa ra sự chắc chắn không tồn tại.

### 10.2. Hạng mục mở khóa không được chấm như một việc độc lập giả tạo

Giả sử nền tảng dữ liệu E cần hoàn thành trước tính năng F. E chưa tạo đủ giá trị người dùng khi đứng riêng. Nếu chỉ chấm giá trị trực tiếp của E, nó có thể luôn đứng cuối dù đang mở khóa F.

Có thể:

- So sánh gói E + F với các phương án khác bằng tổng thời gian và luồng giá trị của gói.
- Chia E thành phần nhỏ đủ mở khóa một lát cắt của F.
- Phân tích riêng bước mở khóa theo giá trị của lựa chọn mà nó tạo ra, có xét khả năng thật sự thực hiện F.

Không cộng toàn bộ giá trị của F cho E rồi tiếp tục cộng toàn bộ giá trị đó cho F khi tính tổng danh mục. Cũng không cộng cơ học các điểm WSJF của từng hạng mục để tuyên bố một gói có WSJF bằng tổng các tỷ số.

### 10.3. Việc nhỏ chỉ tốt nếu tạo được giá trị nhỏ thật

Chia nhỏ giúp giá trị đến sớm và giảm rủi ro, nhưng cắt một công việc thành các đầu việc kỹ thuật không tự động tạo ra các đơn vị ưu tiên độc lập. “Tạo bảng”, “viết API” và “làm màn hình” có thể vẫn chưa tạo được kết quả riêng cho người dùng.

Một lát cắt hợp lý có thể là phục vụ một nhóm người dùng nhỏ, một loại giao dịch hoặc một kịch bản quan trọng từ đầu đến cuối. Ước lượng lại giá trị, thời gian và việc còn lại sau mỗi lần cắt, thay vì chỉ giảm mẫu số để làm tỷ số đẹp hơn.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Lấy doanh thu cả năm làm CoD một tuần | Phóng đại tổn thất do chậm | Tính chênh lệch giữa hai thời điểm phát hành trong cùng kỳ so sánh |
| Coi mọi thời hạn do nội bộ mong muốn là hạn chót cứng | Mọi việc đều có vẻ khẩn cấp | Xác nhận hậu quả và ai chịu trách nhiệm về mốc đó |
| So sánh story point giữa nhiều nhóm | Mẫu số không cùng đơn vị | So sánh trong nhóm hoặc mô hình hóa thời gian và nguồn lực thực tế |
| Đếm một lợi ích ở nhiều cột | Hạng mục được ưu tiên sai vì cộng trùng | Viết cơ chế tác động và rà phần giao nhau |
| Giữ nguyên điểm khi phạm vi thay đổi | Tử số và mẫu số không còn tương ứng | Ước lượng lại chính lát cắt sắp làm |
| Coi điểm cao là nhu cầu đã được kiểm chứng | Xây nhanh một giải pháp không ai cần | Tách bằng chứng khỏi kỳ vọng, kiểm chứng giả thuyết rủi ro nhất |
| Luôn ưu tiên việc nhỏ | Bỏ đói đầu tư nền tảng hoặc chiến lược | Thiết lập phân bổ đầu tư và xử lý phụ thuộc trước khi xếp việc |
| Xếp hạng xong là mở tất cả công việc | Việc dở dang tăng, giá trị đến muộn | Giữ giới hạn công việc đang làm và quyết định thứ tự bắt đầu thực tế |
| Đổi điểm để bảo vệ đề xuất của một bên | Bảng điểm tạo cảm giác khách quan giả | Lưu nguồn bằng chứng, chấm độc lập trước khi thảo luận và ghi quyết định cuối |
| Không đo sau phát hành | Lặp lại sai lệch ước lượng | Đối chiếu tác động, ngày tạo giá trị và bài học cho lần ưu tiên tiếp theo |

## Bài thực hành

Mọi dữ liệu trong bốn bài dưới đây là giả định độc lập. Không gộp các danh mục, đơn vị hoặc thay đổi giữa các bài.

### Bài 1. Ước lượng tổn thất của một khoảng chờ

Một luồng đăng ký có 1.500 lượt bắt đầu mỗi tuần. Một thử nghiệm nhỏ gợi ý cải tiến có thể tăng tỷ lệ hoàn tất thêm 4 điểm phần trăm; mỗi lượt hoàn tất tăng thêm tạo 80.000 đồng lợi nhuận đóng góp. Giả sử lưu lượng và tác động ổn định trong ba tuần, không có dịch chuyển từ kênh khác. Chi phí triển khai là khoản chi cố định 20 triệu đồng, như nhau dù bắt đầu sớm hay muộn.

**Đầu ra:** Tính số lượt hoàn tất tăng thêm mỗi tuần, tốc độ CoD và tổn thất khi chậm ba tuần. Giải thích có trừ 20 triệu đồng khỏi CoD mỗi tuần không và nêu một giả định cần kiểm chứng.

### Bài 2. Xếp lịch và xử lý hạn chót cứng

Một nhóm quản lý sản phẩm có ba ứng viên độc lập, cùng sẵn sàng. Nhóm làm tuần tự, không chia nhỏ, không có hạn chót cứng. CoD ổn định và giá trị xuất hiện khi hoàn thành. Các số là dữ liệu giả định cho bài học.

| Hạng mục | CoD ước lượng | Thời gian thực hiện |
|---|---:|---:|
| X: giảm thao tác thủ công | 30 triệu đồng/tuần | 3 tuần |
| Y: cải thiện xác nhận giao dịch | 18 triệu đồng/tuần | 1 tuần |
| Z: cải thiện tự phục vụ | 24 triệu đồng/tuần | 2 tuần |

Hãy:

1. Tính WSJF và đề xuất thứ tự.
2. Tính tổng tổn thất đến thời điểm hoàn thành từng việc với thứ tự đó, lấy tuần 0 làm mốc.
3. So sánh với thứ tự chọn theo CoD lớn nhất trước.
4. Giả sử Z phải hoàn thành không muộn hơn cuối tuần 2 do một cam kết bắt buộc đã xác nhận. Kế hoạch nào còn khả thi trong các giả định hiện tại?
5. Nêu ít nhất hai giả định cần kiểm tra trước khi áp dụng thứ tự cho công việc thật.

**Đầu ra:** Một bảng WSJF, hai lịch cơ sở được so sánh, lịch đáp ứng hạn chót và ít nhất hai giả định cần xác nhận. Hạn chót ở câu 4 là kịch bản thay thế, không thay đổi số liệu dùng cho câu 1–3.

### Bài 3. Ưu tiên khi có bước mở khóa không tạo giá trị riêng

Nhóm làm tuần tự từ tuần 0, không ngắt việc, không có hạn chót; giá trị chỉ xuất hiện khi tính năng tương ứng hoàn thành. Hạng mục nền tảng E cần 1 tuần và không có CoD trực tiếp; tính năng F cần 2 tuần sau E và có CoD 30 triệu đồng/tuần. Cải tiến H độc lập, cần 1 tuần và có CoD 12 triệu đồng/tuần. CoD ổn định trong bốn tuần. Bảng nháp nhập nhầm thời gian E thành 0.

**Đầu ra:** Chỉ ra lỗi dữ liệu cần sửa trước khi chia tỷ số. So sánh hai lịch khả thi H → E → F và E → F → H bằng thời điểm hoàn thành và tổng tổn thất. Giải thích vì sao không vừa cộng toàn bộ CoD của F cho E, vừa tiếp tục tính đủ CoD đó cho F trong cùng tổng danh mục.

### Bài 4. Thiết kế bản ghi ưu tiên bằng điểm tương đối

Một nhóm muốn tăng tỷ lệ người dùng tìm được kết quả hữu ích, đồng thời không tăng cảnh báo gây phiền. Nhóm thống nhất cùng thang điểm tham chiếu, cùng kỳ đánh giá và ba hạng mục đều sẵn sàng, không có hạn chót bắt buộc hay phụ thuộc. Các giá trị sau là điểm tương đối, không phải tiền hoặc tuần:

| Hạng mục | Giá trị người dùng/kinh doanh | Nhạy theo thời gian | Giảm rủi ro/mở cơ hội | Kích thước |
|---|---:|---:|---:|---:|
| P: cải thiện kết quả tìm kiếm | 8 | 3 | 1 | 5 |
| Q: loại cảnh báo trùng | 3 | 5 | 5 | 3 |
| R: bổ sung biểu đồ phân tích | 5 | 2 | 1 | 5 |

Nhóm chưa chắc kích thước Q; kịch bản lớn là 8 thay vì 3. Điểm giá trị của R mới là giả thuyết, chưa có bằng chứng người dùng sử dụng biểu đồ.

**Đầu ra:** Tính WSJF cho cả kịch bản cơ sở và Q = 8. Viết bản ghi gồm mục tiêu, thứ tự đề xuất, lý do không coi điểm là tiền, rủi ro bằng chứng của R, hành động làm rõ kích thước Q và điều kiện xem lại quyết định. Không đổi kích thước tương đối thành ngày giao hàng khi chưa có dữ liệu.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Số lượt hoàn tất tăng thêm = 1.500×0,04 = 60 lượt/tuần. Tốc độ CoD = 60×80.000 = 4.800.000 đồng/tuần; chậm ba tuần mất xấp xỉ 14.400.000 đồng. Không trừ khoản triển khai cố định 20 triệu đồng mỗi tuần: khoản đó không thay đổi giữa hai phương án ngày bắt đầu và không phải tổn thất do chậm. Nó vẫn cần được xem trong quyết định có nên đầu tư. Cần kiểm chứng mức tăng 4 điểm phần trăm có áp dụng cho toàn bộ 1.500 lượt hay chỉ cho nhóm thử nghiệm; nếu tác động không khái quát được thì CoD đang bị phóng đại.

**Bài 2.**

**Không có hạn chót:**

```text
WSJF(X) = 30 / 3 = 10
WSJF(Y) = 18 / 1 = 18
WSJF(Z) = 24 / 2 = 12

Thứ tự WSJF: Y → Z → X
Y hoàn thành tuần 1; Z tuần 3; X tuần 6.
Tổng tổn thất = 18×1 + 24×3 + 30×6 = 270 triệu đồng.
```

Chọn CoD lớn nhất trước cho thứ tự X → Z → Y. X hoàn thành tuần 3, Z tuần 5 và Y tuần 6:

```text
Tổng tổn thất = 30×3 + 24×5 + 18×6 = 318 triệu đồng.
Chênh lệch = 318 − 270 = 48 triệu đồng.
```

**Có ràng buộc Z hoàn thành hết tuần 2:** Z phải bắt đầu ở tuần 0 và đi trước. Trong phần còn lại, Y có tỷ số cao hơn X, nên một lịch khả thi là Z → Y → X. Z hoàn thành tuần 2, Y tuần 3, X tuần 6.

```text
Tổng tổn thất trong mô hình CoD ổn định
= 24×2 + 18×3 + 30×6
= 282 triệu đồng.
```

Lịch Y → Z → X có tổng 270 triệu đồng nhưng vi phạm ràng buộc nên không phải phương án được phép chọn. Tổng 282 triệu đồng không bao gồm một khoản phạt trễ hạn vì lịch này không trễ và đề bài không cung cấp khoản phạt. Nếu muốn thay hạn cứng bằng một hậu quả kinh tế có thể đánh đổi, phải có mô hình và thẩm quyền quyết định khác, không tự bịa tiền phạt.

Các giả định cần kiểm tra có thể gồm: thời gian có bao gồm triển khai không; từng cải tiến có đủ bằng chứng tác động không; các việc có dùng chung nguồn lực hay phụ thuộc nhau không; CoD có ổn định trong sáu tuần không; giá trị có thực sự chỉ xuất hiện khi hoàn thành không.

**Bài 3.** Sửa thời gian E từ 0 thành 1 tuần theo dữ kiện đã xác nhận, không chia cho 0 hoặc gán WSJF vô hạn. Kết quả hai lịch:

| Lịch | E hoàn thành | F hoàn thành | H hoàn thành | Tổng tổn thất |
|---|---:|---:|---:|---:|
| H → E → F | Tuần 2 | Tuần 4 | Tuần 1 | 30×4 + 12×1 = 132 triệu đồng |
| E → F → H | Tuần 1 | Tuần 3 | Tuần 4 | 30×3 + 12×4 = 138 triệu đồng |

Chọn H → E → F trong hai lịch được yêu cầu vì tổng tổn thất thấp hơn 6 triệu đồng. Có thể nhìn gói E + F là 3 tuần với CoD 30, tỷ số 10, còn H có tỷ số 12; không cần giả vờ E tự tạo giá trị trực tiếp. Lịch xen E → H → F cũng khả thi nhưng cho tổng 12×2 + 30×4 = 144 triệu đồng. Giá trị F chỉ được tính một lần tại thời điểm F dùng được; cộng đủ giá trị ấy cho cả E lẫn F sẽ đếm trùng một kết quả.

**Bài 4.** Tổng CoD tương đối của P là 12, Q là 13, R là 8. Cơ sở: P = 12/5 = 2,40; Q = 13/3 ≈ 4,33; R = 8/5 = 1,60, gợi ý Q → P → R. Khi kích thước Q = 8, Q = 13/8 = 1,625, nên thứ tự số học là P → Q → R. Không làm tròn Q thành 1,6 trước khi so sánh; đồng thời thừa nhận Q và R lúc này rất sát nhau trên một thang quy ước.

Bản ghi mẫu: “Mục tiêu là tăng tìm kiếm hữu ích, giữ mức cảnh báo gây phiền không tăng. Thứ tự cơ sở Q → P → R chỉ là đề xuất; nếu Q có kích thước 8 thì xem P trước Q. Điểm là quy ước tương đối, không quy ra lợi nhuận hoặc ngày hoàn thành. Trước khi bắt đầu, nhóm kỹ thuật làm rõ nguồn phát cảnh báo và phạm vi loại trùng để xác nhận kích thước Q; người phụ trách sản phẩm kiểm chứng nhu cầu phân tích của R bằng nghiên cứu người dùng có phạm vi. R chưa tự động được cam kết xây chỉ vì có điểm. Xem lại khi kích thước Q đổi, bằng chứng của R thay đổi, hoặc trước khi kéo việc tiếp theo vào thực hiện.” Cách ghi này giữ được điều kiện thay đổi và trách nhiệm kiểm chứng thay vì khóa thứ tự bằng số thập phân.

</details>

## Câu hỏi tự kiểm tra

1. Một hạng mục tốn nhiều tiền triển khai có nhất thiết có CoD cao không? Vì sao?
2. Có thể so trực tiếp CoD 2 triệu đồng/ngày với 8 triệu đồng/tuần không? Cần làm rõ điều gì trước?
3. Vì sao WSJF cao không chứng minh rằng người dùng cần giải pháp được đề xuất?
4. Nếu hai hạng mục có cùng tỷ số trong các giả định cơ sở, có nên tự cộng điểm lẻ để tạo thứ tự duy nhất không?
5. Nếu phần lớn thời gian là chờ một đối tác bên ngoài, vì sao không chỉ cộng mọi thời gian chờ vào mẫu số rồi bỏ qua lịch thực tế?
6. Điều gì thay đổi khi một phần giá trị xuất hiện trước khi toàn bộ sáng kiến hoàn thành?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Chi phí triển khai là khoản đầu tư để tạo kết quả; CoD mô tả giá trị mất thêm khi kết quả đến muộn. Việc đắt nhưng chưa nhạy thời gian vẫn có thể có CoD thấp trong khoảng đang xét.
2. **Không so trực tiếp hai con số 2 và 8.** Phải thống nhất khoảng thời gian, phạm vi và lịch ngày có tác động. Nếu có tác động đủ bảy ngày/tuần thì 2 triệu/ngày tương đương 14 triệu/tuần; nếu chỉ năm ngày làm việc thì là 10 triệu/tuần. Không tự chọn lịch quy đổi khi chưa biết cơ chế tạo giá trị.
3. **Điểm chỉ phản ánh các đầu vào và giả định được đưa vào.** Một giả thuyết nhu cầu sai vẫn có thể được chấm giá trị cao và kích thước thấp. Phải có bằng chứng về vấn đề, hành vi và mức tác động phù hợp trước khi xem bảng ưu tiên là cơ sở đầu tư.
4. **Không tạo độ chính xác giả.** Với CoD ổn định và các giả định tuần tự đúng, hai việc hòa tỷ số có thể đổi chỗ mà không đổi tổng tổn thất của cặp. Kiểm tra bất định, phụ thuộc, mục tiêu và độ đảo ngược rồi ghi lý do chọn, thay vì sửa điểm để ép kết luận.
5. **Thời gian lịch đến khi có giá trị khác thời gian chiếm dụng năng lực giới hạn.** Chờ đối tác có thể làm hạng mục chưa sẵn sàng hoặc cho phép nhóm làm việc khác trong lúc chờ. Cần thể hiện ngày sẵn sàng và phụ thuộc trên lịch, tránh đưa cả thời gian chờ do thứ tự ưu tiên vào mẫu số theo vòng tròn.
6. **Mô hình giá trị chỉ xuất hiện lúc hoàn thành không còn mô tả đủ.** Có thể chia thành lát cắt tạo giá trị độc lập rồi ước lượng từng lát, hoặc mô hình hóa luồng lợi ích theo giai đoạn. Không lấy toàn bộ giá trị sáng kiến chia cho thời gian của lát cắt đầu tiên.

</details>

## Checklist nghiệm thu

- [ ] Ghi được vấn đề người dùng, kết quả cần tối ưu và phạm vi danh mục đang so sánh.
- [ ] Mỗi CoD có đơn vị và khoảng thời gian; phân biệt tốc độ tổn thất với tổng tổn thất trong kỳ.
- [ ] Ghi nguồn, thời điểm cập nhật và giả định tác động; đánh dấu rõ dữ liệu giả định hoặc chưa kiểm chứng.
- [ ] Tử số và mẫu số cùng nói về một lát cắt có thể tạo giá trị; thời gian lớn hơn 0 và gồm công cần thiết để phát hành.
- [ ] Các hạng mục dùng cùng nguồn lực giới hạn hoặc đã được tách thành hàng khả thi theo nguồn lực.
- [ ] Hạn chót bắt buộc và hậu quả được xác nhận riêng; không để tỷ số cao hợp thức hóa lịch vi phạm.
- [ ] Phụ thuộc và ngày sẵn sàng được thể hiện; giá trị mở khóa không bị tính hai lần trong tổng danh mục.
- [ ] Đã thử ít nhất một kịch bản thay đổi tác động hoặc thời gian và ghi điều kiện làm đảo thứ tự.
- [ ] Bản ghi lưu thứ tự được chọn, lý do khác thứ tự số học nếu có và người xác nhận các đầu vào.
- [ ] Có chỉ số theo đúng cơ chế tạo giá trị và thời điểm đối chiếu tác động/thời gian sau phát hành.

## 11. Mẫu ghi quyết định và điểm cần nhớ

Một bản ghi ngắn đủ dùng có thể theo cấu trúc:

```text
Mục tiêu và nhóm người dùng:
Ngày quyết định và người chịu trách nhiệm:
Các ràng buộc không thể đánh đổi:
Ứng viên, phạm vi có thể phát hành và phụ thuộc:
Cách ước lượng CoD, đơn vị, nguồn dữ liệu, khoảng bất định:
Thời gian/kích thước, nguồn lực giới hạn và giả định:
Thứ tự WSJF gợi ý:
Thứ tự được chọn và lý do nếu khác gợi ý:
Điều kiện hoặc bằng chứng sẽ làm đổi quyết định:
Chỉ số sau phát hành và thời điểm xem lại:
```

Trước khi chốt, kiểm tra ba câu:

1. **Chậm điều gì, trong bao lâu, làm mất giá trị nào?** Nếu không trả lời được, CoD còn là nhãn “quan trọng”, chưa phải cơ sở ưu tiên.
2. **Tử số và mẫu số có nói về cùng một phạm vi, cùng bối cảnh không?** Nếu không, tỷ số không có ý nghĩa so sánh.
3. **Nếu bỏ bảng điểm đi, chúng ta có giải thích được quyết định không?** Nếu không, bảng điểm đang thay thế trách nhiệm thay vì hỗ trợ trách nhiệm.

CoD làm rõ cái giá của việc chờ. WSJF giúp cân nhắc cái giá đó cùng thời gian cần để tạo kết quả. Dùng đúng bối cảnh, chúng giúp nhóm đưa giá trị đến sớm hơn và giải thích rõ đánh đổi. Dùng sai bối cảnh, chúng chỉ biến giả định yếu thành những con số trông rất chính xác.

## Tài liệu tham khảo

1. [Scaled Agile Framework: Weighted Shortest Job First](https://framework.scaledagile.com/wsjf/)
   Tra cứu định nghĩa WSJF trong SAFe và các thành phần điểm CoD tương đối; phần nội dung mở rộng có thể yêu cầu đăng nhập.
2. [Black Swan Farming: Cost of Delay](https://blackswanfarming.com/cost-of-delay)
   Tra cứu cách kết hợp giá trị với tính khẩn cấp và vai trò của CoD trong quyết định thứ tự lẫn đánh đổi sản phẩm.
3. [Black Swan Farming: Four steps to Quantifying Cost of Delay](https://blackswanfarming.com/four-steps-to-quantifying-cost-of-delay)
   Tra cứu cách ước lượng theo dạng tác động của thời gian, đặc biệt phân biệt tốc độ CoD với tổn thất tích lũy và kiểm tra đơn vị đo.
