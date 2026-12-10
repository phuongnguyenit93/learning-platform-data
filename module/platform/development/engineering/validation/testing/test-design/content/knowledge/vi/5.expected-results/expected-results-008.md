# Sai số, độ chính xác số học và điều kiện chấp nhận

Kết quả số trong hệ thống có thể sai dù công thức nghiệp vụ trông có vẻ đúng. Nguyên nhân có thể đến từ cách biểu diễn số trong máy tính, độ chính xác hữu hạn, phép làm tròn, thứ tự tính toán hoặc cách so sánh kết quả. Khi thiết kế kiểm thử, cần xác định rõ **giá trị nào được mong đợi, đơn vị và độ chính xác nào được áp dụng, sai lệch tối đa được chấp nhận là bao nhiêu, và cách đánh giá đạt hay không đạt**.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, kết quả mong đợi phải chuyển quy tắc nghiệp vụ thành tiêu chí có thể kiểm chứng và truy vết. Với kết quả số, tiêu chí đó có thể là bằng nhau tuyệt đối, bằng nhau sau khi làm tròn đến một số chữ số, nằm trong khoảng cho phép hoặc thỏa một quan hệ toán học. Không nên tự chọn dung sai chỉ để test case dễ đạt; dung sai phải xuất phát từ yêu cầu, hợp đồng dữ liệu, quy định nghiệp vụ hoặc đặc tính đo lường đã được xác nhận.

## 1. Phân biệt độ chính xác, độ đúng và sai số

Ba khái niệm thường bị dùng lẫn lộn:

- **Độ chính xác số học (*precision*):** mức chi tiết mà một giá trị được biểu diễn hoặc tính toán, thường liên quan đến số chữ số có nghĩa, số chữ số thập phân hoặc độ rộng kiểu dữ liệu.
- **Độ đúng (*accuracy*):** mức gần nhau giữa kết quả và giá trị tham chiếu đúng theo định nghĩa của bài toán.
- **Sai số (*error*):** độ chênh lệch giữa kết quả thu được và giá trị tham chiếu. Sai số có thể do biểu diễn, thuật toán, dữ liệu đầu vào, phép đo hoặc cách làm tròn.

Một kết quả có nhiều chữ số không đồng nghĩa với kết quả đúng. Ví dụ, hiển thị `0,3333333333` không chứng minh phép tính có độ đúng cao nếu dữ liệu đầu vào chỉ được xác định đến hai chữ số thập phân hoặc công thức tham chiếu đã sai. Ngược lại, một số tiền hiển thị `12.500 đồng` có thể hoàn toàn đúng nếu quy tắc nghiệp vụ quy định làm tròn đến đơn vị đồng.

Trước khi thiết kế test case, hãy xác định con số đang đại diện cho điều gì: tiền tệ, tỷ lệ, số lượng, điểm số, thời gian, khoảng cách hay kết quả đo. Cùng một sai lệch có thể chấp nhận được với phép đo gần đúng nhưng không chấp nhận được với số lượng bản ghi hoặc số tiền phải thu.

## 2. Các nguồn sai số thường gặp

### Biểu diễn số hữu hạn

Máy tính chỉ lưu được một số hữu hạn bit. Nhiều số thập phân hữu hạn trong cách viết thông thường không có biểu diễn nhị phân hữu hạn. Vì vậy, kiểu số dấu phẩy động (*floating point*) có thể lưu một giá trị rất gần số được nhập thay vì chính xác tuyệt đối.

Ví dụ minh họa:

```python
0.1 + 0.2 == 0.3
# Có thể cho kết quả False với số dấu phẩy động nhị phân
```

Phép cộng có thể tạo ra kết quả hiển thị gần `0.3`, nhưng phép so sánh bằng tuyệt đối vẫn thất bại vì các giá trị lưu trữ có sai lệch rất nhỏ. Đây không nhất thiết là lỗi của phép cộng; đó là đặc tính của biểu diễn số hữu hạn.

Khi kiểm thử, cần biết hợp đồng dữ liệu dùng kiểu số nguyên, số thập phân chính xác (*decimal/fixed-point*) hay dấu phẩy động. Không nên áp dụng một cách so sánh cho mọi loại số.

### Làm tròn và cắt bỏ chữ số

Khi số chữ số kết quả vượt quá độ chính xác được quy định, hệ thống phải xử lý phần dư. Các cách xử lý thường gặp gồm:

- **Làm tròn đến gần nhất:** chọn giá trị gần nhất theo quy tắc làm tròn đã công bố.
- **Làm tròn nửa lên (*half-up*):** tại điểm đúng nửa, làm tròn ra xa số 0 theo quy ước thường dùng cho số dương; cách xử lý số âm cần được nêu rõ.
- **Làm tròn nửa về số chẵn (*half-even*):** tại điểm đúng nửa, chọn kết quả có chữ số cuối cùng chẵn để giảm thiên lệch khi áp dụng lặp lại.
- **Cắt bỏ (*truncation*):** bỏ các chữ số vượt quá độ chính xác mà không làm tròn.
- **Làm tròn hướng lên hoặc hướng xuống:** chọn hướng theo quy tắc nghiệp vụ hoặc an toàn đã xác định.

Ví dụ, nếu giữ hai chữ số thập phân, giá trị `2,345` có thể thành `2,35` theo half-up nhưng thành `2,34` theo half-even. Với số âm, kết quả còn phụ thuộc định nghĩa làm tròn hướng về số 0 hay hướng ra xa số 0. Vì vậy, chỉ ghi “làm tròn hai chữ số” là chưa đủ để tạo oracle rõ ràng.

### Sai số tích lũy và thứ tự phép tính

Khi cộng nhiều số gần đúng, sai lệch nhỏ ở từng phép toán có thể tích lũy. Thứ tự tính toán cũng có thể ảnh hưởng kết quả khi dùng số dấu phẩy động, vì mỗi bước có thể làm mất một phần độ chính xác.

Ví dụ, tính tổng nhiều giao dịch, tính lãi theo từng kỳ, cộng các khoản thuế hoặc tính trung bình từ tập dữ liệu lớn có thể tạo ra chênh lệch giữa:

- Cộng tất cả giá trị rồi mới làm tròn.
- Làm tròn từng dòng rồi cộng các dòng đã làm tròn.
- Tính từng nhóm, làm tròn từng nhóm rồi cộng tổng nhóm.

Các cách này không phải lúc nào cũng cho cùng kết quả. Test case phải phản ánh đúng quy tắc nghiệp vụ về điểm làm tròn và thứ tự tổng hợp.

### Tràn số, thiếu số và miền giá trị không hợp lệ

Kiểu số có giới hạn biểu diễn. Giá trị quá lớn có thể gây tràn (*overflow*); giá trị quá nhỏ có thể bị làm tròn về 0 hoặc mất độ chính xác (*underflow*). Một số phép toán còn tạo ra giá trị không hữu hạn như `NaN` hoặc vô cực, hoặc không xác định như chia cho 0.

Các trường hợp này cần được xét khi đầu vào có thể tiến gần giới hạn kiểu dữ liệu, khi dữ liệu đến từ hệ thống ngoài hoặc khi phép tính có thể khuếch đại giá trị. Kết quả mong đợi phải quy định rõ hệ thống từ chối, báo lỗi, giới hạn giá trị hay xử lý theo một chính sách khác.

### Sai đơn vị hoặc sai tỷ lệ

Một phép tính có thể chính xác về mặt số học nhưng sai về nghiệp vụ nếu nhầm đơn vị hoặc tỷ lệ. Ví dụ:

- Dùng `5` thay cho `5%` hoặc ngược lại.
- Cộng giá trị tính bằng mili giây với giá trị tính bằng giây mà không đổi đơn vị.
- Nhầm đơn vị tiền tệ hoặc số chữ số thập phân của từng loại tiền.
- Dùng tỷ lệ phần trăm trên giá trước giảm giá trong khi quy tắc yêu cầu áp dụng trên giá sau giảm giá.

Vì vậy, dữ liệu kiểm thử và kết quả mong đợi nên ghi đơn vị, tiền tệ, cơ sở tính và quy tắc chuyển đổi. Chỉ so sánh hai con số mà không xác nhận đơn vị có thể tạo ra kết luận sai.

## 3. Chọn cách so sánh kết quả số

Không phải mọi kết quả số đều cần dung sai. Hãy chọn cách so sánh dựa trên ý nghĩa của giá trị và hợp đồng của chức năng.

### So sánh bằng tuyệt đối

So sánh bằng tuyệt đối phù hợp khi miền giá trị được biểu diễn chính xác và nghiệp vụ yêu cầu kết quả phải khớp hoàn toàn, ví dụ:

- Số lượng sản phẩm là số nguyên.
- Số bản ghi được tạo.
- Mã định danh hoặc mã trạng thái có biểu diễn số.
- Số tiền được lưu bằng đơn vị nhỏ nhất hoặc kiểu decimal với scale và quy tắc làm tròn đã xác định.

Không dùng so sánh gần đúng để che giấu sai lệch ở những giá trị phải chính xác. Nếu số lượng là `3`, kết quả `2,999999` không được xem là đạt chỉ vì chênh lệch nhỏ.

### So sánh sau khi lượng tử hóa hoặc làm tròn

Nếu hợp đồng yêu cầu kết quả được làm tròn đến một scale cụ thể, hãy áp dụng đúng quy tắc đó trước khi so sánh. *Scale* là số chữ số ở bên phải dấu thập phân được giữ lại; *precision* trong kiểu decimal thường mô tả tổng số chữ số được phép.

Ví dụ, nếu hóa đơn lưu số tiền đến hai chữ số thập phân theo quy tắc half-up, kết quả tham chiếu phải được làm tròn bằng cùng quy tắc trước khi so sánh. Cần kiểm tra cả giá trị nằm đúng điểm nửa và giá trị ngay hai phía của điểm đó.

Không nên làm tròn cả kết quả thực tế và kết quả mong đợi một cách tùy tiện ở bước so sánh nếu hợp đồng yêu cầu kiểm tra giá trị chưa làm tròn. Cần xác định rõ hệ thống phải làm tròn trong quá trình tính, lúc lưu, lúc hiển thị hay chỉ khi xuất báo cáo.

### So sánh với dung sai tuyệt đối

Dung sai tuyệt đối (*absolute tolerance*) là độ lệch tối đa cho phép theo đơn vị của đại lượng:

\[
|x_{actual}-x_{expected}| \leq \varepsilon_{abs}
\]

Ví dụ, một phép đo nhiệt độ có kết quả mong đợi `25,0 °C` và dung sai tuyệt đối `0,2 °C` được chấp nhận khi kết quả nằm trong khoảng từ `24,8 °C` đến `25,2 °C`, nếu hai đầu mút được quy định là bao gồm. Dung sai phải có cùng đơn vị với đại lượng và được xác nhận từ yêu cầu hoặc đặc tính đo lường.

### So sánh với dung sai tương đối

Dung sai tương đối (*relative tolerance*) xét độ lệch so với độ lớn của giá trị tham chiếu:

\[
\frac{|x_{actual}-x_{expected}|}{|x_{expected}|} \leq \varepsilon_{rel}
\]

Cách này hữu ích khi độ lớn kết quả thay đổi nhiều. Chẳng hạn sai lệch `0,01` có thể đáng kể với giá trị kỳ vọng `0,02` nhưng không đáng kể với `10.000`. Tuy nhiên, công thức trên không phù hợp khi giá trị tham chiếu bằng 0 hoặc rất gần 0; khi đó cần dung sai tuyệt đối hoặc quy tắc riêng.

### Kết hợp dung sai tuyệt đối và tương đối

Với một số phép tính dấu phẩy động, có thể quy định điều kiện chấp nhận kết hợp:

\[
|x_{actual}-x_{expected}| \leq
\max(\varepsilon_{abs},\;\varepsilon_{rel}\cdot|x_{expected}|)
\]

Dung sai tuyệt đối xử lý vùng gần 0; dung sai tương đối mở rộng mức chấp nhận theo độ lớn của kết quả. Đây là một mẫu so sánh kỹ thuật, không phải con số mặc định cho mọi sản phẩm. Giá trị `ε_abs` và `ε_rel` phải được xác định từ đặc tính của thuật toán và yêu cầu nghiệp vụ.

### So sánh theo khoảng hoặc bất biến

Một số kết quả được quy định bằng khoảng chấp nhận, ví dụ thời gian xử lý từ 0 đến 2 giây, hoặc tỷ lệ lỗi không vượt quá ngưỡng. Khi đó, hãy kiểm tra trực tiếp điều kiện khoảng và quy tắc bao gồm hai đầu mút.

Với thuật toán gần đúng, có thể cần kiểm tra thêm bất biến thay vì chỉ so sánh với một con số duy nhất. Ví dụ, tổng tỷ trọng phải bằng 1 trong dung sai được quy định; xác suất không âm; số lượng không âm; hoặc kết quả sau khi sắp xếp phải giữ nguyên tập phần tử. Các bất biến này bổ sung bằng chứng về tính hợp lý của kết quả.

## 4. Xác định điều kiện chấp nhận trước khi viết test case

Một điều kiện chấp nhận cho kết quả số cần mô tả tối thiểu:

1. **Giá trị tham chiếu hoặc công thức:** nguồn nào xác định kết quả đúng?
2. **Kiểu và miền giá trị:** số nguyên, decimal, floating point; giới hạn nhỏ nhất và lớn nhất là gì?
3. **Đơn vị và scale:** đồng, phần trăm, giây, mét; giữ bao nhiêu chữ số?
4. **Quy tắc làm tròn:** phương pháp nào, áp dụng ở bước nào và xử lý số âm ra sao?
5. **Cách so sánh:** bằng tuyệt đối, sau làm tròn, theo khoảng, dung sai tuyệt đối, tương đối hay kết hợp?
6. **Biên chấp nhận:** sai lệch đúng bằng dung sai có được chấp nhận không?
7. **Trường hợp đặc biệt:** giá trị 0, âm, rất lớn, rất nhỏ, không hữu hạn hoặc thiếu dữ liệu được xử lý thế nào?
8. **Tác động nghiệp vụ:** giá trị được lưu, hiển thị, tính tiếp hoặc gửi sang hệ thống khác ra sao?

Ví dụ về tiêu chí đủ rõ:

> Phí dịch vụ được tính bằng 2,5% trên giá trị hàng hóa sau giảm giá. Phép tính dùng decimal; tổng phí được làm tròn half-up đến đơn vị đồng sau khi tính trên toàn bộ hóa đơn. Kết quả lưu và trả về phải bằng chính xác số đồng đã làm tròn. Nếu giá trị đầu vào âm hoặc vượt giới hạn cấu hình, hệ thống từ chối và không ghi phí.

Tiêu chí này xác định được cơ sở tính, tỷ lệ, kiểu số, thời điểm làm tròn, scale và cách xử lý đầu vào ngoài miền. Trong hệ thống thật, giới hạn cấu hình và quy tắc làm tròn cần được tham chiếu tới yêu cầu hoặc quyết định đã phê duyệt.

## 5. Ví dụ: kiểm thử tính phí và làm tròn

Giả sử một dịch vụ tính phí bằng 2,5% trên giá trị hàng hóa. Để minh họa, quy tắc được xác nhận là dùng decimal chính xác và làm tròn half-up đến đơn vị đồng sau khi tính tổng phí trên hóa đơn. Phí được tính theo công thức:

\[
fee = round_{half\text{-}up}(subtotal \times 0.025,\; 0\text{ chữ số thập phân})
\]

Với `subtotal = 100.000 đồng`, phí trước làm tròn là `2.500 đồng`; kết quả sau làm tròn vẫn là `2.500 đồng`. Để kiểm tra quy tắc làm tròn, cần thêm giá trị tạo ra phần lẻ, ví dụ `subtotal = 100.020 đồng`, phí trước làm tròn là `2.500,5 đồng`; theo giả định half-up, kết quả là `2.501 đồng`.

### Test case minh họa

| ID | Đầu vào | Kỳ vọng | Mục tiêu |
|---|---:|---:|---|
| FEE-01 | `100000` đồng | Phí `2500` đồng | Kiểm tra phép tính cơ bản |
| FEE-02 | `100020` đồng | Phí `2501` đồng | Kiểm tra điểm đúng nửa theo half-up |
| FEE-03 | `100019` đồng | Phí `2500` đồng | Kiểm tra ngay dưới điểm làm tròn lên |
| FEE-04 | `100021` đồng | Phí `2501` đồng | Kiểm tra ngay trên điểm làm tròn lên |
| FEE-05 | `0` đồng | Phí `0` đồng nếu giá trị 0 được phép | Kiểm tra giá trị 0 |
| FEE-06 | `-100000` đồng | Từ chối; không ghi phí | Kiểm tra miền đầu vào không hợp lệ theo giả định |

Các giá trị ở bảng dựa trên quy tắc giả định vừa nêu. Nếu nghiệp vụ làm tròn từng dòng thay vì toàn hóa đơn, kết quả có thể khác. Khi đó phải tạo test case riêng với nhiều dòng hàng để xác minh điểm làm tròn và phép tổng hợp.

### Phân biệt làm tròn từng dòng và làm tròn tổng

Giả sử một hóa đơn có ba dòng, mỗi dòng có phí trước làm tròn là `0,5 đồng`. Nếu làm tròn từng dòng half-up đến đồng, mỗi dòng thành `1 đồng`, tổng là `3 đồng`. Nếu cộng trước rồi làm tròn, tổng phí là `1,5 đồng`, kết quả là `2 đồng` theo half-up. Chênh lệch này không phải lỗi làm tròn ngẫu nhiên; nó xuất phát từ hai quy tắc nghiệp vụ khác nhau.

Vì vậy, test case phải chỉ rõ:

- Phép tính áp dụng trên từng dòng, từng nhóm hay toàn hóa đơn.
- Thời điểm làm tròn và số chữ số được giữ.
- Cách cộng các giá trị đã làm tròn.
- Quy tắc phân bổ phần chênh lệch nếu tổng các dòng phải khớp tổng hóa đơn.

## 6. Thiết kế dữ liệu kiểm thử cho sai số và độ chính xác

Không chỉ chọn một giá trị thông thường. Tập dữ liệu nên bao gồm các trường hợp làm lộ rõ sai lệch ở những vị trí quan trọng của miền số.

### Các nhóm dữ liệu cần xem xét

| Nhóm | Ví dụ | Lỗi có thể phát hiện |
|---|---|---|
| Giá trị điển hình | Một số nằm giữa miền hợp lệ | Sai công thức hoặc sai đơn vị cơ bản |
| Giá trị 0 | `0`, `0.0` | Chia cho 0, nhánh đặc biệt, so sánh tương đối không xác định |
| Giá trị âm | `-1`, `-0.01` | Xử lý dấu, làm tròn số âm, miền dữ liệu không hợp lệ |
| Giá trị biên | Ngay dưới, tại và ngay trên giới hạn | Điều kiện `<`/`<=`, sai scale hoặc sai giới hạn |
| Điểm giữa khi làm tròn | `x.xx5` tại scale cần giữ | Khác biệt giữa half-up, half-even và cắt bỏ |
| Giá trị rất lớn | Gần giới hạn kiểu hoặc giới hạn nghiệp vụ | Tràn số, mất chữ số có nghĩa, vượt giới hạn |
| Giá trị rất nhỏ | Gần độ phân giải hoặc ngưỡng 0 | Underflow, mất độ chính xác, làm tròn về 0 |
| Nhiều phép tính liên tiếp | Tổng nhiều dòng, lãi qua nhiều kỳ | Sai số tích lũy và điểm làm tròn không nhất quán |
| Thứ tự phép tính khác nhau | Cộng theo thứ tự khác, nhóm khác | Sai khác do độ chính xác hữu hạn hoặc logic tổng hợp |
| Đầu vào không hữu hạn hoặc sai định dạng | `NaN`, vô cực, chuỗi không phải số | Thiếu xác thực và xử lý lỗi không an toàn |

Không phải mọi hệ thống đều nhận mọi nhóm giá trị. Chỉ đưa các trường hợp vào phạm vi khi kiểu dữ liệu và hợp đồng đầu vào cho phép hoặc khi cần kiểm tra hệ thống từ chối chúng.

### Kiểm tra nhiều độ lớn

Với thuật toán dùng số dấu phẩy động, nên kiểm tra giá trị ở nhiều độ lớn: gần 0, cỡ thông thường và gần giới hạn. Một dung sai tuyệt đối cố định có thể quá chặt ở vùng lớn hoặc quá rộng ở vùng nhỏ. Ngược lại, chỉ dùng dung sai tương đối có thể không xử lý tốt vùng gần 0.

Nếu hệ thống có đầu ra gần 0, hãy xác định ngưỡng tuyệt đối có ý nghĩa nghiệp vụ. Nếu đầu ra thay đổi theo nhiều bậc độ lớn, hãy cân nhắc tiêu chí kết hợp tuyệt đối và tương đối. Với các đại lượng có đơn vị, luôn ghi dung sai cùng đơn vị để tránh nhầm lẫn.

### Kiểm tra phép tính lặp và tính ổn định

Đối với tổng, trung bình, lãi kép, phân bổ hoặc thuật toán lặp, cần kiểm tra số bước nhỏ, số bước lớn và dữ liệu có giá trị chênh lệch độ lớn. Có thể so sánh kết quả với phép tính tham chiếu có độ chính xác cao hơn hoặc với bất biến đã được phê duyệt.

Không nên dùng lại chính hàm tính của sản phẩm làm oracle duy nhất. Nếu cả hệ thống và test oracle cùng dùng một công thức hoặc cùng một lỗi làm tròn, test có thể đạt dù kết quả sai. Nên tạo kết quả tham chiếu độc lập, dùng dữ liệu đã tính trước và được xác nhận, hoặc đối chiếu với một nguồn chuẩn đáng tin cậy.

## 7. Viết kết quả mong đợi và oracle cho giá trị số

Kết quả mong đợi cần diễn đạt cách kiểm tra rõ ràng. Một số mẫu câu hữu ích:

- “Giá trị trả về bằng chính xác `2501` đồng sau khi áp dụng quy tắc half-up đến đơn vị đồng.”
- “Sai lệch tuyệt đối giữa kết quả thực tế và tham chiếu không vượt quá `0,2 °C`; hai đầu mút được chấp nhận.”
- “Sai lệch tương đối không vượt quá `0,1%` khi giá trị tham chiếu khác 0; với giá trị tham chiếu bằng 0, sai lệch tuyệt đối không vượt quá ngưỡng đã quy định.”
- “Tổng số lượng sau phân bổ bằng chính xác số lượng đầu vào; không phát sinh hoặc mất đơn vị.”
- “Nếu đầu vào ngoài miền cho phép, hệ thống trả lỗi xác thực và không lưu bất kỳ thay đổi một phần nào.”

### Nguồn xác thực kết quả

Oracle (*test oracle*) là nguồn hoặc phương pháp dùng để xác định kết quả nào đúng. Với bài toán số, oracle có thể là:

- Công thức nghiệp vụ đã được phê duyệt và bộ dữ liệu chuẩn đã tính độc lập.
- Phép tính tham chiếu bằng kiểu decimal hoặc độ chính xác cao hơn.
- Bảng kết quả được chủ sở hữu nghiệp vụ xác nhận.
- Đặc tính đo lường hoặc giới hạn sai số do thiết bị, thuật toán hay hợp đồng quy định.
- Bất biến toán học và điều kiện miền giá trị có thể kiểm tra độc lập.

Oracle phải độc lập đủ để có khả năng phát hiện lỗi của phần mềm đang kiểm thử. Với thuật toán phức tạp, có thể kết hợp nhiều oracle: so sánh với dữ liệu chuẩn cho một số trường hợp, kiểm tra bất biến trên tập dữ liệu rộng và kiểm tra tính nhất quán khi thay đổi đầu vào.

## 8. Mẫu test case cho kết quả số

| Trường | Nội dung cần ghi |
|---|---|
| ID và yêu cầu nguồn | Mã test case và liên kết tới quy tắc nghiệp vụ |
| Đại lượng | Tên giá trị, đơn vị và ý nghĩa nghiệp vụ |
| Kiểu dữ liệu | Số nguyên, decimal, floating point hoặc kiểu đo lường |
| Tiền điều kiện | Cấu hình, tỷ lệ, dữ liệu nguồn và trạng thái liên quan |
| Đầu vào | Giá trị cụ thể, độ lớn, scale và dấu |
| Công thức tham chiếu | Cách tính độc lập hoặc nguồn oracle |
| Quy tắc làm tròn | Phương pháp, scale và thời điểm áp dụng |
| Điều kiện chấp nhận | So sánh tuyệt đối, theo khoảng, dung sai hoặc bất biến |
| Bước thực hiện | Thao tác và trình tự tính toán cần chạy |
| Kết quả mong đợi | Giá trị, đơn vị, khoảng chấp nhận và tác động dữ liệu |
| Bằng chứng | Đầu vào, đầu ra đủ độ chính xác, log, bản ghi và cấu hình |

Ví dụ ghi nhận điều kiện chấp nhận:

```text
ID: CALC-014
Yêu cầu: FEE-RULE-02
Đại lượng: Phí dịch vụ (VND)
Kiểu dữ liệu: Decimal
Đầu vào: Giá trị hàng hóa sau giảm giá = 100020 VND
Công thức tham chiếu: subtotal * 0.025
Quy tắc làm tròn: Half-up đến 0 chữ số thập phân, sau khi tính trên toàn hóa đơn
Kết quả mong đợi: 2501 VND
Điều kiện chấp nhận: Bằng tuyệt đối 2501 VND
Bằng chứng: Đầu vào, phí trước làm tròn, phí sau làm tròn và bản ghi hóa đơn
```

Với bài toán gần đúng, thay điều kiện bằng dung sai đã được phê duyệt, ví dụ `absolute_error <= 0.2 °C`. Ghi rõ phép so sánh có bao gồm điểm biên hay không.

## 9. Truy vết và ưu tiên theo rủi ro

Kết quả số thường liên quan đến nhiều quy tắc: cách tính, scale, làm tròn, giới hạn và cách hiển thị. Bảng truy vết cần nối các quy tắc đó tới test case cụ thể.

| Quy tắc nguồn | Khía cạnh cần kiểm tra | Test case minh họa | Bằng chứng |
|---|---|---|---|
| Phí bằng 2,5% giá trị sau giảm giá | Công thức và cơ sở tính | FEE-01 | Đầu vào, giá trị trước/sau làm tròn |
| Làm tròn half-up đến đơn vị đồng | Điểm giữa và hai phía điểm giữa | FEE-02, FEE-03, FEE-04 | Giá trị decimal đầu vào và kết quả |
| Giá trị hàng hóa không âm | Miền đầu vào | FEE-05, FEE-06 | Phản hồi xác thực và trạng thái lưu |
| Kết quả đo sai lệch không quá giới hạn | Dung sai và điểm biên | Nhóm test theo ngưỡng đo | Giá trị tham chiếu, thực tế, sai lệch và đơn vị |

Ưu tiên kiểm thử theo mức tác động và khả năng xảy ra của lỗi. Sai lệch ở số tiền thanh toán, thuế, số dư, hạn mức hoặc phân bổ tài nguyên thường có tác động cao. Sai số nhỏ ở kết quả đo có thể đặc biệt quan trọng nếu hệ thống điều khiển thiết bị hoặc đưa ra quyết định an toàn. Cần xem xét cả khả năng phát hiện: một sai lệch âm thầm tích lũy qua nhiều giao dịch có thể khó nhận biết hơn một lỗi hiển thị tức thời.

Với khu vực rủi ro cao, nên ưu tiên kiểm tra:

- Điểm làm tròn và cách tổng hợp nhiều dòng.
- Giá trị sát ngưỡng chấp nhận.
- Giá trị âm, 0, rất lớn hoặc rất nhỏ nếu thuộc miền đầu vào.
- Tính nhất quán giữa giá trị tính, giá trị lưu, giá trị trả về và giá trị hiển thị.
- Tính lặp lại, thử lại và tính nhất quán sau khi xử lý nhiều lần.
- Sai lệch giữa các hệ thống khi truyền số qua API, cơ sở dữ liệu hoặc tệp trao đổi.

## 10. Sai lầm thường gặp

- **So sánh dấu phẩy động bằng tuyệt đối.** Các giá trị có thể khác nhau ở phần biểu diễn rất nhỏ dù kết quả toán học mong muốn giống nhau.
- **Đặt dung sai tùy ý.** Dung sai quá rộng che giấu lỗi; dung sai quá hẹp tạo lỗi giả. Mức chấp nhận phải có nguồn gốc rõ.
- **Chỉ kiểm tra giá trị thông thường.** Bỏ qua 0, số âm, điểm làm tròn, biên và giá trị ở nhiều độ lớn.
- **Không xác định phương pháp làm tròn.** Cùng một giá trị có thể cho kết quả khác nhau theo half-up, half-even hoặc cắt bỏ.
- **Làm tròn ở sai bước.** Làm tròn từng dòng thay vì tổng, hoặc ngược lại, có thể làm thay đổi kết quả nghiệp vụ.
- **Không ghi đơn vị và scale.** Hai con số cùng giá trị chữ số có thể đại diện cho các đại lượng khác nhau.
- **Dùng cùng một logic để tính oracle.** Lỗi trong sản phẩm có thể lặp lại trong kết quả tham chiếu và không bị phát hiện.
- **Chỉ kiểm tra số hiển thị.** Giá trị lưu trữ hoặc giá trị gửi sang dịch vụ khác có thể khác với giá trị trên giao diện.
- **Không xác định điểm biên được bao gồm hay loại trừ.** Điều kiện `<=` và `<` tạo ra kết quả khác nhau tại đúng ngưỡng.

## 11. Tự rà soát trước khi chấp nhận kết quả số

Trước khi kết luận một test case số đạt, hãy xác nhận:

- Giá trị tham chiếu đến từ yêu cầu, công thức hoặc oracle đáng tin cậy.
- Kiểu số, đơn vị, scale và miền giá trị đã được xác định.
- Quy tắc làm tròn và thời điểm làm tròn đã được nêu rõ.
- Phương pháp so sánh phù hợp với ý nghĩa nghiệp vụ của đại lượng.
- Dung sai có cơ sở, đúng đơn vị và quy định rõ điểm biên.
- Đã xem xét các giá trị 0, âm, biên, điểm giữa làm tròn và nhiều độ lớn khi phù hợp.
- Kết quả được kiểm tra ở các nơi cần thiết: tính toán, lưu trữ, phản hồi và hiển thị.
- Bằng chứng đủ chi tiết để tái hiện và giải thích kết luận.
- Test case có liên kết truy vết về quy tắc và rủi ro tương ứng.

Một kết quả số chỉ có thể được đánh giá công bằng khi điều kiện chấp nhận được xác định trước và có thể quan sát. Việc mô tả rõ độ chính xác, sai số, đơn vị và quy tắc làm tròn giúp nhóm kiểm thử phân biệt lỗi thực sự với sai khác biểu diễn hợp lệ, đồng thời phát hiện những sai lệch nghiệp vụ có thể ảnh hưởng đến dữ liệu và quyết định của hệ thống.
