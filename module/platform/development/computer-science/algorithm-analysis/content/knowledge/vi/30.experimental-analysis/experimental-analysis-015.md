# Trình bày môi trường, số mẫu, sai số và những giả định chưa kiểm chứng

Một kết quả benchmark chỉ có ý nghĩa khi người đọc biết thuật toán được chạy trong điều kiện nào, trên dữ liệu nào, bao nhiêu lần và độ bất định của phép đo ra sao. Một con số như “thuật toán B nhanh hơn 20%” chưa đủ để đánh giá nếu không biết máy, phiên bản trình biên dịch, cách tạo dữ liệu, số lần đo, cách tổng hợp kết quả và những yếu tố có thể làm lệch phép đo.

Phân tích thực nghiệm bổ sung bằng chứng cho phân tích lý thuyết. Nó giúp kiểm tra hằng số ẩn, ảnh hưởng của bộ nhớ đệm, chi phí I/O, số luồng và hành vi trên workload thật. Tuy nhiên, số đo chỉ mô tả các lần chạy đã quan sát dưới một môi trường và một cách lấy mẫu cụ thể. Nó không tự chứng minh cận tiệm cận, không đại diện cho mọi máy hoặc mọi dữ liệu, và không loại bỏ các giả định chưa được kiểm tra.

Bài học này hướng dẫn cách báo cáo một thí nghiệm thuật toán sao cho người khác có thể hiểu, đánh giá và tái lập. Trọng tâm gồm mô tả môi trường, xác định workload, chọn số mẫu, tách warm-up khỏi phép đo, lượng hóa sai số, xử lý nguồn nhiễu và công khai các giả định còn chưa kiểm chứng.

Sau bài học, người học có thể:

- Ghi lại môi trường phần cứng, phần mềm và cấu hình chạy đủ để giải thích kết quả.
- Mô tả dữ liệu thử nghiệm, kích thước đầu vào, phân phối và cách tạo mẫu.
- Phân biệt lần chạy độc lập, lần lặp trong cùng tiến trình và mẫu warm-up.
- Chọn số mẫu theo độ biến thiên và độ chính xác mong muốn.
- Báo cáo trung bình, trung vị, độ lệch chuẩn, sai số chuẩn và khoảng tin cậy đúng ngữ cảnh.
- Nhận diện sai số ngẫu nhiên, sai lệch hệ thống và nguồn nhiễu.
- Trình bày giả định đã kiểm tra, chưa kiểm tra và ảnh hưởng nếu giả định sai.
- Viết báo cáo benchmark có thể được người khác tái lập và kiểm tra.

## 1. Một kết quả thực nghiệm cần trả lời điều gì?

Khi công bố một kết quả đo thuật toán, người đọc cần trả lời được sáu câu hỏi:

1. **Đo cái gì?** Thời gian tường, thời gian CPU, thông lượng, độ trễ, bộ nhớ đỉnh, số phép I/O hay năng lượng?
2. **Chạy ở đâu?** CPU, RAM, hệ điều hành, trình biên dịch, runtime, thư viện và cấu hình nào?
3. **Chạy trên dữ liệu nào?** Kích thước, phân phối, nguồn, cách sinh, seed và trạng thái dữ liệu ra sao?
4. **Đo bao nhiêu lần?** Bao nhiêu warm-up, bao nhiêu lần đo, mỗi lần có độc lập không?
5. **Kết quả bất định bao nhiêu?** Có độ phân tán, khoảng tin cậy, sai số hoặc giới hạn phép đo nào?
6. **Còn giả định nào chưa kiểm chứng?** Điều kiện nào được giữ cố định, điều kiện nào chỉ được tin là đúng?

Nếu thiếu các thông tin này, kết quả có thể vẫn hữu ích nội bộ nhưng người khác khó biết kết luận có thể áp dụng ở đâu. Một báo cáo tốt không cần liệt kê mọi chi tiết không liên quan; nó cần công khai những chi tiết có thể ảnh hưởng đến phép đo hoặc cách diễn giải.

## 2. Mô tả môi trường phần cứng

Hiệu năng thuật toán phụ thuộc vào tài nguyên và kiến trúc máy. Báo cáo nên ghi các thông tin sau khi chúng có liên quan:

| Thành phần | Thông tin nên ghi | Vì sao quan trọng |
|---|---|---|
| CPU | Nhà sản xuất, model, kiến trúc, số lõi vật lý và luồng | Tốc độ, tập lệnh, mức song song |
| Xung nhịp | Cấu hình governor hoặc chế độ nguồn nếu biết | Xung nhịp có thể thay đổi theo tải và nhiệt |
| Bộ nhớ | Dung lượng RAM, loại hoặc tốc độ nếu liên quan | Giới hạn dữ liệu và băng thông bộ nhớ |
| Cache | Kích thước cache nếu phép đo nhạy với locality | Có thể giải thích bước nhảy hiệu năng |
| Lưu trữ | Loại ổ, hệ thống tệp, cấu hình nếu đo I/O | Ảnh hưởng độ trễ và thông lượng đọc ghi |
| GPU hoặc thiết bị tăng tốc | Model, driver, số thiết bị | Cần thiết khi workload chạy trên accelerator |
| Hệ thống chạy | Máy vật lý, VM, container, máy chia sẻ | Ảo hóa và chia sẻ tài nguyên có thể tạo nhiễu |

Không nhất thiết phải đưa mọi thông số vào mọi bài. Với benchmark CPU thuần, model CPU, số lõi, RAM và trạng thái máy thường quan trọng hơn chi tiết ổ lưu trữ. Với benchmark đọc tệp, loại ổ và hệ thống tệp có thể là yếu tố quyết định.

Cần nói rõ máy có dành riêng cho thí nghiệm hay không. Nếu chạy trên máy dùng chung, hãy nêu điều đó và mô tả cách hạn chế tác vụ nền. Nếu dùng container, ghi giới hạn CPU/RAM và cấu hình quota; container không tự động bảo đảm tài nguyên vật lý hoàn toàn riêng biệt.

## 3. Mô tả môi trường phần mềm và cách biên dịch

Cùng một mã nguồn có thể tạo ra hiệu năng khác nhau khi dùng trình biên dịch, runtime hoặc thư viện khác nhau.

Báo cáo nên ghi:

- Hệ điều hành và phiên bản, kernel nếu liên quan.
- Trình biên dịch hoặc thông dịch, phiên bản chính xác.
- Cờ biên dịch và cấu hình tối ưu hóa, ví dụ build debug hay release.
- Phiên bản runtime, thư viện chuẩn và thư viện phụ thuộc.
- Cấu hình luồng, số worker, affinity hoặc giới hạn song song.
- Cách khởi chạy, biến môi trường và tham số chương trình có ảnh hưởng.
- Commit hoặc phiên bản mã nguồn được đo; mã benchmark và script chạy nếu có.
- Cách cài đặt, build và chuẩn bị dữ liệu.

Không nên chỉ ghi “biên dịch với tối ưu hóa”. Hãy nêu cờ thực tế, chẳng hạn **-O2** hoặc **-O3**, cùng phiên bản compiler. Cờ tối ưu hóa có thể thay đổi vectorization, inline, loại bỏ mã không dùng và cách sắp xếp phép toán.

Với runtime có JIT hoặc garbage collector, cần ghi phiên bản runtime, cấu hình heap nếu đã thay đổi, cơ chế thu gom rác và cách xử lý giai đoạn khởi động. Với ngôn ngữ thông dịch, phiên bản interpreter và các extension có thể ảnh hưởng đáng kể.

## 4. Định nghĩa workload và dữ liệu thử nghiệm

Một thuật toán không chạy trên “kích thước \(n\)” trừu tượng; nó chạy trên một instance có cấu trúc cụ thể. Hai đầu vào cùng \(n\) có thể tạo thời gian rất khác nhau.

Báo cáo nên nêu:

- Số lượng phần tử, số đỉnh/cạnh, số bit hoặc kích thước biểu diễn.
- Phân phối giá trị: đều, lệch, ngẫu nhiên, có cụm hoặc theo dữ liệu thực.
- Thứ tự đầu vào: đã sắp xếp, đảo ngược, gần sắp xếp hoặc xáo trộn.
- Tỷ lệ trùng, mật độ đồ thị, độ dài chuỗi hoặc đặc điểm cấu trúc có liên quan.
- Nguồn dữ liệu, phiên bản, ngày thu thập và bước tiền xử lý.
- Seed của bộ sinh ngẫu nhiên nếu có thể tái tạo.
- Cách chọn các kích thước \(n\), số lượng instance ở mỗi kích thước và lý do chọn.

Nên có nhiều kích thước đầu vào để quan sát xu hướng tăng trưởng, đặc biệt khi mục tiêu là so sánh với mô hình \(O(n)\), \(O(n\log n)\) hoặc \(O(n^2)\). Nhưng không nên chỉ chọn dữ liệu thuận lợi cho thuật toán đang được đề xuất. Hãy xác định workload đại diện và workload biên trước khi chạy.

Nếu dùng dữ liệu tổng hợp, mô tả bộ sinh và seed. Nếu dùng dữ liệu thực, ghi nguồn và quy tắc ẩn danh hoặc lọc nếu có. Không cần đưa dữ liệu nhạy cảm vào báo cáo; cần mô tả đủ đặc điểm để người khác tạo một workload tương đương.

## 5. Xác định đại lượng cần đo

Không có một chỉ số hiệu năng phù hợp cho mọi thuật toán.

| Đại lượng | Ý nghĩa | Khi nên dùng |
|---|---|---|
| Wall-clock time | Thời gian thực trôi qua từ đầu đến cuối | Người dùng chờ bao lâu |
| CPU time | Thời gian CPU thực sự được tiến trình sử dụng | So sánh lượng công việc tính toán |
| Latency | Thời gian hoàn tất một yêu cầu | API, truy vấn, thao tác tương tác |
| Throughput | Số yêu cầu hoặc đơn vị công việc mỗi giây | Xử lý hàng loạt, server |
| Peak memory | Bộ nhớ cực đại trong một lần chạy | Giới hạn RAM, tránh OOM |
| Allocation hoặc GC | Lượng cấp phát và chi phí thu gom | Runtime có quản lý bộ nhớ |
| I/O volume | Số byte đọc/ghi hoặc số thao tác I/O | Thuật toán bị giới hạn bởi lưu trữ |
| Energy | Năng lượng tiêu thụ trong khoảng đo | Thiết bị nhúng, trung tâm dữ liệu |

Phải định nghĩa ranh giới phép đo. Ví dụ, thời gian có bao gồm đọc tệp, phân tích cú pháp, cấp phát bộ nhớ, khởi tạo cấu trúc, ghi kết quả và giải phóng tài nguyên không? Nếu chỉ đo phần lõi thuật toán, hãy nói rõ; nếu đo trải nghiệm đầu cuối, hãy tính cả các bước người dùng thực sự phải chờ.

Với hệ thống xử lý yêu cầu, latency và throughput là hai đại lượng khác nhau. Một hệ thống có thể tăng throughput bằng batching nhưng làm latency của từng yêu cầu tăng. Báo cáo nên chọn chỉ số gắn với mục tiêu sử dụng.

## 6. Thiết kế một lần đo và phân biệt warm-up

Một lần đo cần có cấu trúc rõ ràng:

1. Chuẩn bị dữ liệu và trạng thái cần thiết.
2. Khởi tạo hoặc reset chương trình theo quy tắc đã định.
3. Bắt đầu đồng hồ ở ranh giới đã công bố.
4. Chạy workload.
5. Dừng đồng hồ và ghi kết quả.
6. Xác minh kết quả tính toán đúng.
7. Ghi lại metadata của lần chạy.

**Warm-up** là các lần chạy trước phép đo chính thức để hệ thống đạt trạng thái ổn định. Warm-up đặc biệt quan trọng với JIT, cache, bộ cấp phát bộ nhớ và runtime có cơ chế khởi tạo lười.

Không được âm thầm bỏ các lần chạy chậm đầu tiên. Hãy công bố số lần warm-up và lý do. Nếu muốn đo trải nghiệm khởi động lạnh (cold start), warm-up không phù hợp vì nó loại bỏ chính phần chi phí cần đo. Có thể cần hai thí nghiệm riêng:

- **Cold-start benchmark:** mỗi lần bắt đầu trong trạng thái mới hoặc được reset theo quy trình xác định.
- **Steady-state benchmark:** chạy warm-up trước, sau đó đo trạng thái đã ổn định.

Với cache, cần nói rõ đo cache nóng hay cache lạnh. Không phải lúc nào cũng có thể xóa sạch mọi tầng cache; nếu chỉ làm mới một vùng dữ liệu hoặc khởi động tiến trình mới, hãy mô tả chính xác thao tác đó thay vì gọi chung là “cold cache”.

## 7. Số mẫu và tính độc lập

Một phép đo đơn lẻ không cho biết độ biến thiên. Nên lặp lại benchmark để ước lượng phân phối thời gian hoặc chỉ số cần đo.

Cần phân biệt:

- **Một lần chạy độc lập:** khởi chạy tiến trình hoặc tái tạo trạng thái theo quy trình đã định.
- **Một lần lặp bên trong tiến trình:** thực hiện lại thao tác nhiều lần trong cùng tiến trình.
- **Một mẫu dữ liệu:** một instance được chọn từ workload.
- **Một mẫu đo:** một giá trị quan sát được của chỉ số hiệu năng.

Lặp 1.000 lần trong cùng một tiến trình không nhất thiết tương đương 1.000 lần chạy độc lập. Các lần đo có thể chia sẻ cache, trạng thái heap, kết nối, tiến trình nền hoặc cùng điều kiện nhiệt. Nếu các quan sát phụ thuộc nhau, công thức sai số chuẩn dựa trên giả định độc lập có thể đánh giá thấp độ bất định.

Không có quy tắc “30 mẫu là đủ” cho mọi benchmark. Số mẫu phụ thuộc độ biến thiên, phân phối, mức sai số chấp nhận được, chi phí chạy và mục tiêu so sánh. Cách thực tế là:

1. Chạy thử pilot với số mẫu ban đầu.
2. Ước lượng độ lệch chuẩn hoặc độ phân tán phù hợp.
3. Chọn độ rộng khoảng tin cậy mong muốn.
4. Ước lượng số mẫu cần thiết.
5. Chạy thí nghiệm chính theo kế hoạch đã định.
6. Báo cáo số mẫu hợp lệ và số mẫu bị loại cùng lý do.

Không nên tiếp tục đo cho đến khi kết quả “đẹp” hoặc dừng ngay khi có ý nghĩa thống kê mà không công bố quy tắc dừng. Việc xem kết quả liên tục rồi chọn thời điểm dừng có thể làm sai mức tin cậy danh nghĩa.

## 8. Trung bình, trung vị và độ phân tán

Giả sử có \(n\) phép đo độc lập \(x_1,\ldots,x_n\).

**Trung bình mẫu:**

\[
\bar{x}=\frac1n\sum_{i=1}^{n}x_i.
\]

Trung bình dùng mọi giá trị và phù hợp khi quan tâm kỳ vọng hoặc phân phối không có đuôi quá nặng. Nó nhạy với các giá trị cực lớn.

**Trung vị mẫu** là giá trị ở giữa sau khi sắp xếp các quan sát. Trung vị ít bị ảnh hưởng bởi một số lần chạy bất thường, thường hữu ích khi thời gian đo lệch phải hoặc có outlier.

**Phương sai mẫu:**

\[
s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2.
\]

**Độ lệch chuẩn mẫu:**

\[
s=\sqrt{s^2}.
\]

Độ lệch chuẩn có cùng đơn vị với đại lượng đo và mô tả mức phân tán của các lần quan sát quanh trung bình.

**Sai số chuẩn của trung bình:**

\[
SE(\bar{x})=\frac{s}{\sqrt n}.
\]

Sai số chuẩn mô tả độ biến thiên của ước lượng trung bình qua các mẫu lặp; nó không phải độ lệch chuẩn của từng lần chạy. Tăng số mẫu độc lập thường làm sai số chuẩn giảm theo \(1/\sqrt n\), nếu các giả định thống kê phù hợp.

Có thể báo cáo thêm khoảng tứ phân vị (IQR), phân vị 10/90 hoặc 5/95 và biểu đồ phân phối. Với latency, p50, p95 và p99 thường cung cấp thông tin mà trung bình không thể hiện.

## 9. Khoảng tin cậy cho trung bình

Khi các mẫu độc lập và phân phối của trung bình có thể được xấp xỉ phù hợp, khoảng tin cậy hai phía mức \(1-\alpha\) cho trung bình có dạng:

\[
\boxed{
\bar{x}\pm t_{n-1,\,1-\alpha/2}\frac{s}{\sqrt n}.
}
\]

Trong đó \(t_{n-1,\,1-\alpha/2}\) là phân vị của phân phối Student với \(n-1\) bậc tự do. Khi mẫu lớn và điều kiện xấp xỉ chuẩn phù hợp, có thể dùng phân vị chuẩn \(z_{1-\alpha/2}\).

Ví dụ, với khoảng tin cậy 95%, \(\alpha=0.05\). Khoảng tin cậy mô tả độ bất định của ước lượng trung bình theo phương pháp lấy mẫu; nó không có nghĩa 95% các lần chạy nằm trong khoảng đó.

Nếu phân phối thời gian rất lệch, có đuôi nặng hoặc số mẫu nhỏ, khoảng tin cậy dựa trên giả định chuẩn có thể không đáng tin. Khi đó có thể:

- Báo cáo trung vị và IQR.
- Dùng bootstrap để ước lượng khoảng tin cậy cho trung vị hoặc chênh lệch.
- Tăng số mẫu độc lập.
- Dùng phương pháp thống kê phù hợp với cấu trúc phụ thuộc.
- Trình bày toàn bộ phân phối hoặc các phân vị thay vì chỉ một số trung bình.

Bootstrap cũng cần dữ liệu đại diện và giả định lấy mẫu phù hợp. Nếu các quan sát có tương quan theo thời gian, lấy mẫu lại từng quan sát riêng lẻ có thể phá vỡ cấu trúc đó; có thể cần bootstrap theo block hoặc theo đơn vị chạy độc lập.

## 10. Chọn số mẫu theo độ chính xác mong muốn

Giả sử mục tiêu là ước lượng trung bình với nửa độ rộng khoảng tin cậy không vượt quá \(h\). Dùng độ lệch chuẩn pilot \(s\), một ước lượng ban đầu cho số mẫu là:

\[
n\approx\left(\frac{z_{1-\alpha/2}s}{h}\right)^2.
\]

Ví dụ, muốn khoảng tin cậy 95% có nửa độ rộng khoảng \(0.1\) ms, và pilot cho độ lệch chuẩn khoảng \(0.2\) ms:

\[
n\approx\left(\frac{1.96\cdot0.2}{0.1}\right)^2
\approx15.37.
\]

Có thể bắt đầu lập kế hoạch với khoảng 16 mẫu độc lập. Vì mẫu nhỏ cần dùng phân vị Student lớn hơn 1.96, nên cần tính lại bằng \(t\) hoặc chạy pilot bổ sung trước khi chốt số mẫu.

Công thức trên là ước lượng cho trung bình dưới giả định phù hợp; nó không tự áp dụng cho trung vị, phân vị p99 hoặc dữ liệu phụ thuộc. Với so sánh hai thuật toán theo cặp, nên lập kế hoạch dựa trên độ lệch chuẩn của **chênh lệch theo cặp**, không dựa riêng vào độ lệch chuẩn của từng thuật toán.

Khi chi phí đo rất cao, hãy công bố độ chính xác mục tiêu và giới hạn số mẫu. Nếu không đạt mục tiêu, báo khoảng tin cậy thực tế và nói rõ kết luận còn thiếu chính xác.

## 11. So sánh hai thuật toán: thiết kế theo cặp

Khi so sánh thuật toán A và B trên cùng workload, có thể đo cả hai trên cùng một instance hoặc cùng một seed. Với mỗi cặp \(i\), đặt:

\[
d_i=T_{A,i}-T_{B,i}.
\]

Nếu \(d_i>0\), B nhanh hơn A trên cặp đó. Ước lượng chênh lệch trung bình:

\[
\bar d=\frac1n\sum_{i=1}^{n}d_i.
\]

Độ lệch chuẩn của chênh lệch là:

\[
s_d=\sqrt{\frac1{n-1}\sum_{i=1}^{n}(d_i-\bar d)^2}.
\]

Khoảng tin cậy cho chênh lệch trung bình:

\[
\bar d\pm t_{n-1,\,1-\alpha/2}\frac{s_d}{\sqrt n}.
\]

Thiết kế theo cặp có thể giảm nhiễu do instance khó/dễ khác nhau, vì A và B được so sánh trên cùng đầu vào. Tuy nhiên, thứ tự chạy vẫn có thể tạo hiệu ứng cache hoặc nhiệt. Có thể ngẫu nhiên hóa thứ tự A/B trong từng cặp hoặc luân phiên theo kế hoạch đã công bố.

Nếu so sánh tỷ lệ thời gian, có thể phân tích log-ratio:

\[
r_i=\log\left(\frac{T_{A,i}}{T_{B,i}}\right).
\]

Giá trị \(r_i>0\) nghĩa A chậm hơn B. Lấy trung bình trên log-ratio rồi biến đổi ngược giúp diễn giải theo tỷ lệ nhân. Phải nêu rõ cách tính phần trăm cải thiện; “nhanh hơn 20%” có thể được hiểu khác nhau nếu không nói mẫu số là thuật toán nào.

## 12. Ví dụ tính chênh lệch và khoảng tin cậy

Giả sử ta đo thời gian A trừ thời gian B trên 7 cặp workload giống nhau. Chênh lệch quan sát (ms) là:

| Cặp | \(d_i=T_A-T_B\) |
|---:|---:|
| 1 | 0.8 |
| 2 | 1.1 |
| 3 | 0.9 |
| 4 | 1.0 |
| 5 | 0.7 |
| 6 | 1.2 |
| 7 | 0.8 |

Trung bình chênh lệch:

\[
\bar d=\frac{6.5}{7}\approx0.929\text{ ms}.
\]

Độ lệch chuẩn mẫu xấp xỉ:

\[
s_d\approx0.180\text{ ms}.
\]

Sai số chuẩn:

\[
SE=\frac{0.180}{\sqrt7}\approx0.068\text{ ms}.
\]

Với 6 bậc tự do, phân vị \(t\) cho khoảng tin cậy hai phía 95% xấp xỉ 2.447. Khoảng tin cậy là:

\[
0.929\pm2.447\cdot0.068
\approx[0.762,1.095]\text{ ms}.
\]

Trong ví dụ minh họa này, khoảng tin cậy dương cho thấy chênh lệch trung bình quan sát theo thiết kế cặp nghiêng về B nhanh hơn A. Tuy nhiên, chỉ có 7 cặp và kết luận còn phụ thuộc giả định về tính độc lập giữa các cặp, quy trình lấy mẫu và workload. Không thể suy rộng sang mọi đầu vào hoặc mọi máy chỉ từ bảng số liệu này.

## 13. Sai số và nguồn nhiễu

Cần phân biệt ít nhất bốn loại vấn đề.

### 13.1. Biến thiên ngẫu nhiên

Đây là dao động giữa các lần đo do lịch CPU, tác vụ nền, cache, nhiệt độ, cấp phát bộ nhớ, mạng hoặc các yếu tố khó kiểm soát. Lặp lại và báo cáo phân phối giúp ước lượng mức biến thiên này.

### 13.2. Sai lệch hệ thống

Sai lệch hệ thống làm các phép đo lệch theo một hướng. Ví dụ:

- Đồng hồ có độ phân giải không đủ cho đoạn mã quá ngắn.
- Bắt đầu đồng hồ sau khi thuật toán đã thực hiện một phần công việc.
- Đo A có tính chi phí khởi tạo nhưng đo B thì không.
- Dữ liệu của một thuật toán luôn nằm trong cache còn thuật toán kia luôn đọc từ bộ nhớ.
- Trình biên dịch loại bỏ phần tính toán vì kết quả không được sử dụng.
- Đầu vào benchmark không đại diện cho workload thật.

Tăng số mẫu không tự loại bỏ sai lệch hệ thống. Nếu đồng hồ luôn bỏ sót một phần công việc, đo nhiều lần vẫn cho kết quả sai có vẻ ổn định.

### 13.3. Sai số lấy mẫu

Chỉ quan sát một số instance hoặc lần chạy trong một quần thể lớn hơn sẽ tạo sai số lấy mẫu. Khoảng tin cậy và thiết kế lấy mẫu phù hợp giúp lượng hóa phần bất định này.

### 13.4. Sai số mô hình và giả định

Mô hình có thể bỏ qua chi phí I/O, garbage collection, contention, dữ liệu đầu vào lệch hoặc sự thay đổi khi chạy ở quy mô lớn. Đây không chỉ là dao động trong phép đo; đó là giới hạn của cách ta mô tả hệ thống.

Bảng nguồn nhiễu và cách xử lý:

| Nguồn nhiễu | Tác động có thể có | Cách kiểm soát hoặc báo cáo |
|---|---|---|
| Tiến trình nền | Cạnh tranh CPU và bộ nhớ | Máy nhàn rỗi, ghi nhận tải nền |
| Thay đổi xung nhịp | Thời gian dao động | Ghi chế độ nguồn, nhiệt và điều kiện chạy |
| JIT/khởi tạo runtime | Lần đầu chậm hơn | Tách cold start và steady state |
| Cache | Kết quả phụ thuộc thứ tự | Quy định trạng thái cache, ngẫu nhiên hóa thứ tự |
| Garbage collection | Một số lần chạy có độ trễ lớn | Ghi runtime và sự kiện GC |
| Độ phân giải timer | Đoạn quá ngắn bị lượng tử hóa | Đo nhiều thao tác trong một khoảng đủ dài |
| I/O và mạng | Độ trễ biến động | Đo riêng hoặc cố định môi trường dịch vụ |
| Tối ưu hóa compiler | Mã có thể bị biến đổi hoặc loại bỏ | Dùng kết quả đầu ra, kiểm tra build và flags |
| Thermal throttling | Tốc độ giảm khi máy nóng | Theo dõi nhiệt, nghỉ giữa các batch |
| Chia sẻ tài nguyên | Nhiễu không dự đoán được | Ghi quota, affinity và trạng thái máy |

## 14. Outlier và quy tắc loại mẫu

Outlier là quan sát khác biệt đáng kể so với phần còn lại. Không nên tự động xóa một giá trị chỉ vì nó làm kết quả xấu đi.

Một lần chạy chậm có thể là:

- Một sự cố đo lường thực sự, như tiến trình khác chiếm CPU.
- Một hành vi hợp lệ của thuật toán, như cache miss hoặc GC.
- Một trường hợp đầu vào khó mà workload cần đại diện.
- Một lỗi hệ thống hoặc lỗi chương trình.

Quy tắc xử lý phải được xác định trước hoặc giải thích sau khi có bằng chứng độc lập. Nếu loại mẫu, hãy báo số lượng, tiêu chí và lý do. Nên trình bày cả kết quả có và không có các mẫu bị loại nếu việc loại bỏ có ảnh hưởng đáng kể.

Với phân phối lệch, trung vị và IQR thường mô tả trung tâm và độ phân tán tốt hơn trung bình và độ lệch chuẩn. Tuy nhiên, nếu mục tiêu là kỳ vọng thời gian người dùng thực sự phải trả, trung bình vẫn có ý nghĩa; không nên thay bằng trung vị chỉ vì trung vị đẹp hơn.

## 15. Giả định đã kiểm chứng và chưa kiểm chứng

Một báo cáo tốt phải phân biệt **điều đã quan sát**, **điều đã kiểm tra** và **điều đang giả định**.

Ví dụ:

| Giả định | Trạng thái | Bằng chứng hoặc bước kiểm tra | Ảnh hưởng nếu sai |
|---|---|---|---|
| Cả hai thuật toán nhận cùng dữ liệu | Đã kiểm tra | Hash và seed giống nhau | So sánh không công bằng |
| Máy không chạy tác vụ nặng khác | Kiểm tra một phần | Ghi tải CPU trước và trong phép đo | Thời gian có thể bị nhiễu |
| Cache ở trạng thái nóng | Đã quy định | Warm-up và tái sử dụng dữ liệu | Kết quả cold-start khác |
| Workload đại diện cho production | Chưa kiểm chứng | Chưa có phân phối production để đối chiếu | Không thể khẳng định hiệu năng production |
| Kích thước dữ liệu đủ lớn để thấy xu hướng | Chưa kiểm chứng | Chỉ đo đến một ngưỡng bộ nhớ | Chưa thấy hành vi ở quy mô lớn |
| Compiler không loại bỏ công việc | Kiểm tra một phần | Kết quả được xác minh và quan sát mã sinh | Thời gian có thể thấp giả tạo |
| Các lần đo độc lập | Chưa kiểm chứng | Chưa kiểm tra tự tương quan | Khoảng tin cậy có thể quá hẹp |

Có thể dùng các trạng thái như:

- **Đã kiểm chứng:** có phép kiểm tra hoặc bằng chứng trực tiếp.
- **Kiểm tra một phần:** có bằng chứng nhưng chưa bao phủ mọi trường hợp.
- **Chưa kiểm chứng:** đang được dùng như giả định.
- **Không áp dụng:** không ảnh hưởng đến thí nghiệm này, kèm lý do ngắn nếu dễ gây thắc mắc.

Không nên viết “máy không có nhiễu” nếu chỉ đơn giản là không nhìn thấy tác vụ nền. Hãy viết “không ghi nhận tác vụ nền đáng kể trong các lần quan sát” và mô tả cách quan sát. Ngôn ngữ chính xác giúp người đọc đánh giá mức độ chắc chắn.

## 16. Kiểm tra xu hướng tăng trưởng và giới hạn suy luận

Khi đo nhiều kích thước đầu vào, có thể vẽ thời gian theo \(n\) hoặc theo \(\log n\), rồi so sánh với mô hình lý thuyết. Ví dụ:

- Tuyến tính: \(T(n)\approx an+b\).
- \(n\log n\): \(T(n)\approx an\log n+b\).
- Bậc hai: \(T(n)\approx an^2+bn+c\).

Đồ thị log-log có thể giúp quan sát số mũ hiệu dụng trong một miền kích thước:

\[
p_{\text{eff}}\approx
\frac{\log T(n_2)-\log T(n_1)}
{\log n_2-\log n_1}.
\]

Đây là độ dốc quan sát giữa hai điểm, không phải chứng minh thuật toán có độ phức tạp \(\Theta(n^{p_{\text{eff}}})\). Hằng số ẩn, cache, cấp phát, I/O và miền dữ liệu hữu hạn có thể làm độ dốc thay đổi.

Nếu thời gian đo gần như cố định ở kích thước nhỏ, overhead khởi tạo có thể che khuất phần chi phí phụ thuộc \(n\). Ở kích thước lớn, thuật toán có thể chuyển từ cache sang RAM hoặc từ RAM sang lưu trữ, làm đường cong đổi dạng. Hãy mô tả miền kích thước đã đo và tránh ngoại suy quá xa ngoài miền đó.

Thực nghiệm có thể phát hiện một giả định lý thuyết hoặc triển khai không phù hợp. Nhưng quan sát \(T(n)\) gần \(n\log n\) ở một số điểm không chứng minh cận tiệm cận \(O(n\log n)\) cho mọi đầu vào.

## 17. Báo cáo kết quả so sánh công bằng

Khi so sánh nhiều thuật toán, hãy giữ các yếu tố sau nhất quán hoặc ghi rõ khác biệt:

- Cùng định nghĩa đầu vào và cùng tập instance.
- Cùng tiêu chí đúng đắn và xác minh kết quả.
- Cùng ranh giới tính thời gian.
- Cùng compiler/runtime hoặc giải thích vì sao cần cấu hình khác.
- Cùng tài nguyên CPU, bộ nhớ và giới hạn luồng nếu mục tiêu là so sánh thuật toán.
- Cùng chính sách warm-up, trạng thái cache và reset.
- Thứ tự chạy được ngẫu nhiên hóa hoặc cân bằng.
- Cùng phương pháp thống kê và quy tắc xử lý outlier.

Nếu một thuật toán dùng nhiều luồng hơn, không nên gọi kết quả là so sánh tốc độ thuật toán thuần túy mà không nêu khác biệt tài nguyên. Có thể báo cáo cả cấu hình đơn luồng và cấu hình tối ưu theo từng thuật toán, miễn là mô tả rõ hai câu hỏi khác nhau.

Nếu một thuật toán có tiền xử lý đắt nhưng truy vấn nhanh, hãy đo riêng thời gian tiền xử lý, thời gian truy vấn và tổng chi phí theo số truy vấn. Cách so sánh này giúp người đọc biết điểm hòa vốn khi dùng thuật toán trong thực tế.

## 18. Mẫu cấu trúc báo cáo thực nghiệm

Một báo cáo ngắn có thể dùng cấu trúc sau:

### Mục tiêu và giả thuyết

Nêu câu hỏi cần trả lời, thuật toán được so sánh và dự đoán ban đầu. Ví dụ: “Trên workload có \(n\) phần tử, phiên bản B giảm thời gian xử lý so với A khi \(n\) vượt ngưỡng nào?”

### Môi trường

Ghi CPU, RAM, hệ điều hành, compiler/runtime, flags, thư viện, số luồng, container/VM và trạng thái máy.

### Workload

Ghi nguồn dữ liệu, phân phối, kích thước, seed, cách tiền xử lý và lý do chọn các trường hợp.

### Phương pháp đo

Ghi chỉ số, ranh giới phép đo, timer, warm-up, số lần chạy, cách reset và cách ngẫu nhiên hóa thứ tự.

### Kết quả

Báo số mẫu hợp lệ, trung bình hoặc trung vị, độ phân tán, khoảng tin cậy và các phân vị cần thiết. Đính kèm bảng hoặc đồ thị có đơn vị, trục và chú thích rõ.

### Sai số và giới hạn

Nêu nguồn nhiễu, mẫu bị loại, độ phân giải timer, giới hạn tài nguyên và những giả định chưa kiểm chứng.

### Khả năng tái lập

Ghi phiên bản mã nguồn, script, lệnh chạy, seed, cấu hình build và cách lấy dữ liệu hoặc tạo workload.

### Diễn giải

Trả lời câu hỏi ban đầu trong phạm vi dữ liệu đã đo. Phân biệt kết quả quan sát với suy luận về quy mô lớn hoặc môi trường khác.

## 19. Ví dụ báo cáo rút gọn

Giả sử mục tiêu là so sánh hai cách sắp xếp trên mảng số nguyên. Một báo cáo có thể ghi:

> **Mục tiêu:** so sánh thời gian sắp xếp của A và B trên mảng số nguyên có kích thước từ \(10^4\) đến \(10^6\).
>
> **Môi trường:** CPU model X, 8 lõi vật lý, RAM 16 GB, hệ điều hành phiên bản Y, compiler phiên bản Z với build release và cờ tối ưu hóa đã ghi trong script. Chương trình chạy trên máy vật lý, không giới hạn container.
>
> **Workload:** mảng được sinh bằng bộ sinh giả ngẫu nhiên với seed được lưu cho từng instance; thử ba phân phối gồm đều, gần sắp xếp và nhiều giá trị trùng. Cả A và B nhận cùng bản sao của từng instance.
>
> **Phương pháp:** 5 lần warm-up cho mỗi cấu hình; 30 cặp đo chính thức cho mỗi kích thước và phân phối. Thứ tự A/B được hoán đổi theo cặp. Đo wall-clock time của phần sắp xếp, không tính thời gian sinh mảng; kết quả được kiểm tra bằng thứ tự không giảm.
>
> **Thống kê:** báo trung vị, IQR và khoảng tin cậy bootstrap cho chênh lệch theo cặp. Không loại mẫu chỉ vì thời gian lớn; một mẫu chỉ bị loại nếu log xác nhận chương trình gặp lỗi đo đã định nghĩa trước.
>
> **Giới hạn:** workload tổng hợp chưa được đối chiếu với phân phối dữ liệu production; kết quả chỉ phản ánh máy và compiler đã nêu.

Đây là cấu trúc minh họa, không phải bộ tham số bắt buộc. Số lần warm-up và 30 cặp đo cần được giải thích bằng độ biến thiên và độ chính xác mục tiêu của thí nghiệm thực tế.

## 20. Những lỗi thường gặp

**Chỉ công bố một con số trung bình.** Không có số mẫu và độ phân tán thì người đọc không biết kết quả ổn định đến đâu.

**Không ghi cấu hình compiler hoặc runtime.** Người khác có thể không tái tạo được cùng chương trình thực thi.

**Gộp warm-up vào phép đo steady-state.** Kết quả có thể bị chi phối bởi khởi tạo JIT, cache hoặc runtime.

**Loại outlier sau khi nhìn thấy kết quả.** Quy tắc loại mẫu cần có lý do độc lập và phải được báo cáo.

**Xem mọi lần lặp trong cùng tiến trình là độc lập.** Cache và trạng thái tiến trình có thể tạo tương quan giữa các quan sát.

**Dùng sai số chuẩn thay cho độ lệch chuẩn.** \(s\) mô tả độ phân tán các lần chạy; \(s/\sqrt n\) mô tả độ bất định của trung bình mẫu dưới giả định độc lập.

**Nói khoảng tin cậy 95% chứa 95% lần chạy.** Khoảng tin cậy cho tham số ước lượng không phải khoảng chứa phần lớn quan sát.

**Chọn số mẫu tùy ý.** Số mẫu nên gắn với độ biến thiên, độ rộng khoảng tin cậy mong muốn và chi phí đo.

**Chỉ thử một kích thước đầu vào.** Một điểm đo không cho biết xu hướng tăng trưởng hoặc điểm chuyển chế độ cache/bộ nhớ.

**Khẳng định kết quả áp dụng cho production từ dữ liệu tổng hợp.** Cần đối chiếu phân phối workload thực hoặc công khai giới hạn.

**Bỏ qua sai lệch hệ thống.** Lặp nhiều lần không sửa được timer sai, ranh giới đo không công bằng hoặc công việc bị compiler loại bỏ.

**Không ghi giả định chưa kiểm chứng.** Người đọc có thể hiểu nhầm một điều chưa xác nhận thành sự thật đã đo.

## 21. Quy trình chuẩn bị và công bố benchmark

1. **Đặt câu hỏi đo.** Chọn chỉ số gắn với mục tiêu: latency, throughput, thời gian CPU, bộ nhớ hay I/O.
2. **Chốt giả thuyết và baseline.** Xác định thuật toán đối chứng, biến thể và tiêu chí so sánh.
3. **Mô tả môi trường.** Ghi phần cứng, hệ điều hành, compiler/runtime, flags và tài nguyên được cấp.
4. **Xác định workload.** Chọn nguồn dữ liệu, phân phối, kích thước, seed và trường hợp biên.
5. **Chốt ranh giới phép đo.** Quyết định tính hay không tính parsing, khởi tạo, I/O và hậu xử lý.
6. **Chạy pilot.** Ước lượng độ biến thiên và phát hiện lỗi quy trình.
7. **Lập kế hoạch số mẫu.** Chọn độ chính xác hoặc độ rộng khoảng tin cậy mong muốn; xác định quy tắc dừng.
8. **Tách warm-up và đo chính thức.** Ghi rõ số lần và trạng thái cache/runtime.
9. **Ngẫu nhiên hóa hoặc ghép cặp.** Giảm ảnh hưởng thứ tự và khác biệt workload.
10. **Thu thập và xác minh.** Lưu raw data, log, seed, kết quả đúng đắn và metadata.
11. **Phân tích sai số.** Tính độ phân tán, khoảng tin cậy, kiểm tra tương quan và xem xét nguồn nhiễu.
12. **Công khai giả định.** Đánh dấu điều đã kiểm chứng, kiểm tra một phần và chưa kiểm chứng.
13. **Báo cáo trong phạm vi đo.** Nêu giới hạn về máy, dữ liệu, cỡ mẫu và miền kích thước.
14. **Lưu tài nguyên tái lập.** Giữ mã nguồn, script, cấu hình, dữ liệu hoặc hướng dẫn tạo lại dữ liệu.

## 22. Tự kiểm tra cách hiểu

**Tình huống 1.** Vì sao kết quả “B nhanh hơn A 20%” chưa đủ? Vì thiếu môi trường, workload, số mẫu, cách đo, độ bất định và định nghĩa phần trăm.

**Tình huống 2.** Warm-up có nên được tính vào benchmark cold-start không? Có, nếu mục tiêu là đo thời gian từ lúc khởi động đến khi sẵn sàng; với steady-state thì thường tách warm-up khỏi mẫu chính thức.

**Tình huống 3.** Độ lệch chuẩn và sai số chuẩn khác nhau thế nào? Độ lệch chuẩn mô tả độ phân tán các quan sát; sai số chuẩn mô tả độ bất định của ước lượng trung bình.

**Tình huống 4.** Có quy tắc 30 mẫu áp dụng cho mọi benchmark không? Không. Số mẫu phụ thuộc độ biến thiên, phân phối và độ chính xác mong muốn.

**Tình huống 5.** Vì sao đo A và B trên cùng instance có thể hữu ích? Thiết kế theo cặp kiểm soát phần biến thiên do instance dễ hoặc khó khác nhau.

**Tình huống 6.** Tăng số mẫu có loại bỏ sai lệch timer không? Không. Sai lệch hệ thống vẫn tồn tại dù lặp lại nhiều lần.

**Tình huống 7.** Khoảng tin cậy 95% có nghĩa 95% lần chạy nằm trong khoảng không? Không. Nó mô tả độ bất định của ước lượng tham số theo phương pháp lấy mẫu đã dùng.

**Tình huống 8.** Vì sao cần ghi workload và seed? Để xác định dữ liệu đã đo và cho phép tạo lại cùng instance hoặc một workload tương đương.

**Tình huống 9.** Khi nào nên báo p95 thay vì chỉ trung bình? Khi độ trễ đuôi quan trọng, chẳng hạn hệ thống tương tác hoặc dịch vụ xử lý yêu cầu.

**Tình huống 10.** Một giả định chưa kiểm chứng nên được trình bày thế nào? Ghi rõ trạng thái, bằng chứng còn thiếu và ảnh hưởng có thể có nếu giả định sai.

## Kết luận

Một báo cáo thực nghiệm đáng tin cậy phải cho biết môi trường, workload, đại lượng đo, số mẫu, warm-up, phương pháp thống kê, nguồn sai số và giới hạn suy luận. Số mẫu cần được chọn theo độ biến thiên và độ chính xác mong muốn; trung bình, trung vị, độ lệch chuẩn, sai số chuẩn và khoảng tin cậy trả lời các câu hỏi khác nhau. Lặp lại phép đo giúp lượng hóa biến thiên ngẫu nhiên nhưng không sửa được sai lệch hệ thống hoặc giả định sai. Khi công khai cả những giả định chưa kiểm chứng và lưu lại script, seed, cấu hình, người khác có thể đánh giá phạm vi áp dụng và tái lập thí nghiệm thay vì chỉ tin vào một con số benchmark.