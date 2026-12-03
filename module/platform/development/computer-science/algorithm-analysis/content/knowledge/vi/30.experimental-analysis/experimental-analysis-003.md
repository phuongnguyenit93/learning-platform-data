# Dữ liệu ngẫu nhiên, đã có thứ tự, lệch và đối kháng

Kết quả đo thực nghiệm của một thuật toán phụ thuộc không chỉ vào kích thước đầu vào mà còn vào cấu trúc và cách dữ liệu được tạo ra. Hai tập dữ liệu có cùng \(n\) phần tử có thể làm một thuật toán chạy rất khác nhau: mảng đã sắp xếp có thể giúp Insertion Sort chạy gần tuyến tính, trong khi mảng đảo ngược có thể khiến thuật toán thực hiện nhiều lần dịch chuyển; dữ liệu có phân phối lệch có thể tạo điểm nóng trong bảng băm hoặc cây tìm kiếm; dữ liệu đối kháng có thể kích hoạt trường hợp xấu của một cách cài đặt cụ thể.

Vì vậy, một thí nghiệm đáng tin cậy cần xác định rõ lớp dữ liệu được dùng: ngẫu nhiên, đã có thứ tự, gần có thứ tự, lệch hoặc được thiết kế để gây bất lợi. Không có một bộ dữ liệu duy nhất đại diện cho mọi workload.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Phân tích thực nghiệm**. Nội dung trình bày các phân phối đầu vào thường gặp, cách đo cấu trúc dữ liệu, cách xây dựng bộ benchmark và cách báo cáo kết quả có thể tái lập.

## 1. Kích thước đầu vào chưa mô tả hết workload

Trong phân tích tiệm cận, ta thường ký hiệu kích thước đầu vào là \(n\). Nhưng \(n\) chỉ cho biết lượng dữ liệu, không cho biết dữ liệu có đặc điểm gì.

Ví dụ, bốn mảng sau đều có 8 phần tử:

- Tăng dần: \([1,2,3,4,5,6,7,8]\).
- Giảm dần: \([8,7,6,5,4,3,2,1]\).
- Ngẫu nhiên: \([4,1,7,3,8,2,6,5]\).
- Nhiều phần tử trùng: \([2,2,2,2,5,5,5,5]\).

Một thuật toán có thể có cùng bậc worst-case trên cả bốn mảng nhưng thời gian thực tế, số lần ghi, số nhánh sai dự đoán hoặc mức sử dụng cache có thể khác nhau.

Khi thiết kế thí nghiệm, cần mô tả workload bằng nhiều thuộc tính:

- Kích thước \(n\).
- Miền giá trị và kiểu dữ liệu.
- Tỉ lệ phần tử trùng lặp.
- Mức độ có thứ tự.
- Mức độ lệch của tần suất.
- Cấu trúc đồ thị hoặc chuỗi nếu đầu vào không phải mảng.
- Quy tắc sinh dữ liệu và seed ngẫu nhiên.

## 2. Dữ liệu ngẫu nhiên

Dữ liệu ngẫu nhiên được sinh theo một phân phối xác suất xác định. Cụm từ “dữ liệu ngẫu nhiên” chưa đủ chính xác nếu không nói rõ phân phối.

Một số kiểu thường dùng:

### Giá trị phân phối đều

Mỗi giá trị trong miền được chọn với xác suất như nhau. Ví dụ, sinh \(n\) số nguyên độc lập đều trong đoạn \([0,M)\).

Phân phối đều phù hợp để kiểm tra workload không có giá trị nào nổi trội, nhưng vẫn cần nêu \(M\). Nếu \(M\) nhỏ so với \(n\), dữ liệu có nhiều phần tử trùng; nếu \(M\) lớn, khả năng trùng có thể thấp hơn.

### Hoán vị ngẫu nhiên

Sinh một hoán vị đều của \(n\) phần tử phân biệt. Mỗi thứ tự có xác suất như nhau.

Đây là cách tạo mảng ngẫu nhiên không trùng khóa và thường dùng để đo thuật toán sắp xếp hoặc tìm kiếm trên dữ liệu không có thứ tự ban đầu.

### Phân phối chuẩn hoặc phân phối có hình dạng khác

Giá trị có thể được lấy từ phân phối chuẩn, phân phối mũ hoặc một phân phối liên tục khác rồi chuyển thành miền dữ liệu phù hợp.

Các phân phối này tạo mật độ giá trị khác nhau. Khi làm tròn thành số nguyên, chúng có thể sinh nhiều giá trị gần trung tâm và ít giá trị ở hai đầu.

### Lưu ý về seed

Bộ sinh giả ngẫu nhiên dùng seed để tạo chuỗi có thể tái lập. Khi báo cáo benchmark, cần ghi:

- Thuật toán hoặc thư viện sinh dữ liệu.
- Seed.
- Tham số phân phối.
- Miền giá trị.
- Số lần sinh độc lập.

Một seed cố định giúp tái tạo đúng một bộ dữ liệu, nhưng không đủ để đại diện cho mọi mẫu ngẫu nhiên. Nên thử nhiều seed độc lập và báo cáo độ biến thiên.

## 3. Dữ liệu đã có thứ tự

Dữ liệu đã có thứ tự là đầu vào đã được sắp xếp theo tiêu chí mà thuật toán quan tâm.

Các dạng cơ bản:

- Tăng dần.
- Giảm dần.
- Đã sắp xếp theo khóa chính nhưng có nhiều khóa bằng nhau.
- Đã sắp xếp theo một thuộc tính khác với thuộc tính thuật toán dùng.

Đầu vào có thứ tự là trường hợp quan trọng vì nhiều thuật toán thích nghi (adaptive algorithms) có thể tận dụng cấu trúc này.

### Ví dụ với Insertion Sort

Insertion Sort xây dựng một prefix đã sắp xếp và chèn từng phần tử tiếp theo vào đúng vị trí.

- Với mảng tăng dần, mỗi phần tử mới thường chỉ cần một lần so sánh với phần tử trước; thời gian best-case là \(\Theta(n)\).
- Với mảng giảm dần, mỗi phần tử mới phải dịch qua gần toàn bộ prefix; thời gian worst-case là \(\Theta(n^2)\).

Nếu chỉ benchmark trên mảng ngẫu nhiên, ta sẽ không nhìn thấy đầy đủ khả năng thích nghi ở best-case hoặc chi phí khi dữ liệu có thứ tự ngược.

## 4. Dữ liệu gần có thứ tự

Dữ liệu gần có thứ tự (nearly sorted) nằm giữa hai trường hợp tăng dần và ngẫu nhiên hoàn toàn. Đây là workload phổ biến khi dữ liệu được cập nhật từng phần hoặc chỉ có một số ít phần tử bị thay đổi vị trí.

Có nhiều cách tạo dữ liệu gần có thứ tự:

- Bắt đầu từ mảng tăng dần rồi hoán đổi một số cặp phần tử.
- Chọn ngẫu nhiên một số vị trí rồi dịch chuyển phần tử.
- Tạo các đoạn tăng dần nhỏ rồi ghép lại.
- Thực hiện một số thao tác cập nhật trên dữ liệu đã sắp xếp.

### Đo mức độ có thứ tự bằng số nghịch thế

Một nghịch thế (inversion) là cặp chỉ số \(i<j\) nhưng \(A[i]>A[j]\).

Số nghịch thế:

\[
Inv(A)=
|\{(i,j):i<j,\ A[i]>A[j]\}|
\]

Với \(n\) phần tử phân biệt:

- Mảng tăng dần có \(Inv(A)=0\).
- Mảng giảm dần có \(Inv(A)=\binom n2\).
- Mảng ngẫu nhiên đều có số nghịch thế kỳ vọng \(\binom n2/2\).

Có thể chuẩn hóa mức độ lộn xộn:

\[
D(A)=\frac{Inv(A)}{\binom n2}
\]

với \(n\geq2\). Giá trị gần 0 cho biết mảng gần tăng dần; giá trị gần 1 cho biết mảng gần giảm dần.

Số nghịch thế không phải thước đo duy nhất. Số đoạn đơn điệu, khoảng cách vị trí của phần tử so với vị trí đã sắp xếp hoặc số lần đảo cục bộ cũng có thể phù hợp với thuật toán đang nghiên cứu.

## 5. Dữ liệu lệch

Dữ liệu lệch (skewed data) có tần suất hoặc mật độ phân bố không đồng đều. Một số giá trị, khóa hoặc thực thể xuất hiện thường xuyên hơn hẳn phần còn lại.

Ví dụ:

- Một vài khóa chiếm phần lớn truy vấn trong bảng băm.
- Một số trang được truy cập liên tục trong hệ thống cache.
- Một số đỉnh trong đồ thị có bậc rất cao, còn phần lớn đỉnh có bậc thấp.
- Một số giá trị xuất hiện hàng nghìn lần trong khi nhiều giá trị khác chỉ xuất hiện một lần.

### Phân phối Zipf

Một mô hình lệch phổ biến là Zipf. Nếu các giá trị được xếp hạng \(r=1,2,\ldots\), xác suất xuất hiện có dạng tỉ lệ:

\[
P(r)\propto\frac{1}{r^s}
\]

với \(s>0\) là tham số độ lệch.

- \(s\) nhỏ: tần suất phân bố tương đối đều hơn.
- \(s\) lớn: một số ít giá trị đầu bảng chiếm phần lớn lượt xuất hiện.

Zipf thường dùng để mô phỏng truy vấn có điểm nóng, dữ liệu phổ biến và workload truy cập không đồng đều.

### Vì sao dữ liệu lệch quan trọng?

Dữ liệu lệch có thể ảnh hưởng:

- Độ dài chuỗi va chạm trong bảng băm.
- Độ sâu cây tìm kiếm nếu cấu trúc không cân bằng.
- Hiệu quả cache do một số mục được truy cập lặp lại.
- Khả năng song song hóa khi một số phân vùng nhận nhiều việc hơn.
- Độ cân bằng tải giữa các worker hoặc máy chủ.

Khi benchmark, cần ghi rõ tham số lệch, tỉ lệ khóa phổ biến và số lượng giá trị phân biệt. Chỉ nói “dữ liệu có nhiều phần tử trùng” chưa mô tả đầy đủ mức độ lệch.

## 6. Dữ liệu đối kháng

Dữ liệu đối kháng (adversarial input) được thiết kế có chủ đích để làm thuật toán hoặc một cách cài đặt hoạt động kém.

Nó khác với dữ liệu ngẫu nhiên: mục tiêu không phải đại diện cho một phân phối phổ biến mà là kích hoạt điểm yếu cụ thể.

### Ví dụ: Quicksort chọn pivot ở đầu mảng

Nếu Quicksort luôn chọn phần tử đầu tiên làm pivot và đầu vào đã tăng dần, mỗi lần phân hoạch có thể tạo một phần rất nhỏ và một phần gần như còn nguyên.

Khi đó số phép so sánh có dạng:

\[
(n-1)+(n-2)+\cdots+1
=\Theta(n^2)
\]

Đầu vào giảm dần cũng có thể gây tình huống xấu tùy cách phân hoạch và quy tắc xử lý phần tử bằng nhau.

Một Quicksort dùng pivot ngẫu nhiên có hành vi khác trên cùng đầu vào, vì lựa chọn pivot không còn cố định theo vị trí đầu tiên.

### Ví dụ: dữ liệu làm lệch cây tìm kiếm không cân bằng

Nếu lần lượt chèn các khóa theo thứ tự tăng dần vào một cây tìm kiếm nhị phân không tự cân bằng, cây có thể trở thành một chuỗi gần giống danh sách liên kết. Chiều cao tăng lên \(O(n)\), khiến thao tác tìm kiếm có thể tốn \(O(n)\).

Một cây tự cân bằng có cơ chế điều chỉnh cấu trúc sẽ có hành vi khác trên cùng chuỗi chèn.

### Đối kháng phụ thuộc thuật toán

Một bộ dữ liệu chỉ đối kháng đối với một thuật toán hoặc một họ cách cài đặt cụ thể. Khi thuật toán thay đổi pivot, cấu trúc dữ liệu, seed hoặc chiến lược phân hoạch, bộ dữ liệu đó có thể không còn là trường hợp xấu.

Vì vậy, phải ghi rõ giả định về thuật toán khi mô tả một bộ dữ liệu là đối kháng.

## 7. Ma trận workload cho benchmark

Một bộ benchmark nên có nhiều lớp đầu vào để tránh kết luận từ một trường hợp đơn lẻ.

| Lớp dữ liệu | Cách tạo | Đặc điểm cần kiểm tra |
|---|---|---|
| Ngẫu nhiên đều | Sinh giá trị đều hoặc hoán vị đều | Hành vi trên thứ tự không có cấu trúc rõ |
| Đã tăng dần | Sắp xếp trước | Khả năng tận dụng thứ tự có sẵn |
| Đã giảm dần | Đảo thứ tự | Trường hợp bất lợi cho một số thuật toán |
| Gần có thứ tự | Hoán đổi hoặc dịch một số phần tử | Mức thích nghi theo số nghịch thế |
| Nhiều giá trị trùng | Miền khóa nhỏ | Xử lý phần tử bằng nhau |
| Lệch/Zipf | Sinh theo phân phối có điểm nóng | Va chạm, tải không đều, cache locality |
| Đối kháng | Cấu trúc dữ liệu được thiết kế theo thuật toán | Trường hợp xấu hoặc nhánh khó |

Ngoài loại dữ liệu, nên thử nhiều kích thước \(n\). Một thuật toán có thể tốt với \(n\) nhỏ nhưng tăng chi phí nhanh khi \(n\) lớn.

## 8. Ví dụ thiết kế thí nghiệm cho thuật toán sắp xếp

Giả sử muốn so sánh Insertion Sort, Merge Sort và Quicksort.

Có thể xây dựng các nhóm:

1. Hoán vị ngẫu nhiên của \(n\) khóa phân biệt.
2. Mảng tăng dần.
3. Mảng giảm dần.
4. Mảng gần tăng dần với số nghịch thế được kiểm soát.
5. Mảng có nhiều khóa trùng.
6. Mảng đối kháng cho quy tắc chọn pivot cụ thể của Quicksort.

Với mỗi nhóm:

- Giữ cùng kích thước \(n\) khi so sánh các thuật toán.
- Dùng nhiều seed cho dữ liệu ngẫu nhiên.
- Kiểm tra kết quả sau sắp xếp bằng cùng một tiêu chí.
- Đo thời gian, số phép so sánh, số lần ghi và bộ nhớ nếu phù hợp.
- Báo cáo trung vị và các phân vị để thấy độ biến thiên.

Kết quả có thể cho thấy Insertion Sort vượt trội trên mảng gần tăng dần nhưng chậm trên mảng đảo ngược; Merge Sort có thời gian ổn định hơn giữa các lớp dữ liệu; Quicksort phụ thuộc vào chiến lược chọn pivot.

Không nên gộp tất cả lớp dữ liệu thành một con số trung bình duy nhất nếu workload thực tế có cấu trúc rõ ràng.

## 9. Phân biệt dữ liệu ngẫu nhiên và thuật toán ngẫu nhiên

Hai khái niệm này thường bị nhầm:

- **Dữ liệu ngẫu nhiên:** đầu vào được sinh theo một phân phối xác suất.
- **Thuật toán ngẫu nhiên:** thuật toán sử dụng các lựa chọn ngẫu nhiên trong quá trình chạy.

Có thể có bốn cách kết hợp:

| Đầu vào | Thuật toán | Ví dụ |
|---|---|---|
| Cố định | Xác định | Quicksort pivot đầu trên mảng tăng dần |
| Ngẫu nhiên | Xác định | Merge Sort trên hoán vị ngẫu nhiên |
| Cố định | Ngẫu nhiên | Quicksort pivot ngẫu nhiên trên một mảng đã biết |
| Ngẫu nhiên | Ngẫu nhiên | Thuật toán random pivot trên dữ liệu được sinh ngẫu nhiên |

Khi đo thuật toán ngẫu nhiên trên dữ liệu cố định, cần chạy nhiều seed ngẫu nhiên nội bộ. Khi đo thuật toán xác định trên dữ liệu ngẫu nhiên, cần sinh nhiều instance độc lập.

Nếu cả hai nguồn ngẫu nhiên cùng tồn tại, nên thay đổi và báo cáo seed của từng nguồn riêng.

## 10. Quy trình xây dựng benchmark có thể tái lập

Một quy trình thực nghiệm:

1. **Đặt câu hỏi:** muốn kiểm tra tính thích nghi, khả năng chịu lệch hay độ bền trước đầu vào đối kháng?
2. **Xác định tham số:** kích thước \(n\), miền giá trị, số khóa phân biệt, độ lệch hoặc số nghịch thế.
3. **Chọn bộ sinh:** ghi rõ thuật toán sinh, phân phối, seed và cách chuyển đổi dữ liệu.
4. **Xác minh dữ liệu:** kiểm tra số phần tử, thứ tự, tần suất và các thuộc tính dự kiến.
5. **Giữ điều kiện chạy thống nhất:** cùng phần cứng, phiên bản phần mềm, cờ biên dịch và cấu hình.
6. **Đo nhiều lần:** thực hiện warm-up nếu có JIT hoặc cache, lặp lại và ghi nhận phân phối thời gian.
7. **Tách chi phí:** xác định thời gian sinh dữ liệu, tiền xử lý và chạy thuật toán có được tính hay không.
8. **Kiểm tra kết quả:** xác nhận thuật toán trả về kết quả đúng.
9. **Báo cáo đầy đủ:** công bố tham số, seed, kích thước, số lần chạy và thống kê.

Một benchmark chỉ tái lập được khi người khác có thể tạo lại dữ liệu và điều kiện đo đủ gần với thí nghiệm ban đầu.

## 11. Chọn chỉ số để giải thích ảnh hưởng của dữ liệu

Thời gian chạy là chỉ số quan trọng nhưng không phải chỉ số duy nhất.

Tùy thuật toán, có thể đo:

- Thời gian thực thi.
- Số phép so sánh.
- Số lần ghi hoặc di chuyển phần tử.
- Số lần cấp phát và dung lượng bộ nhớ đỉnh.
- Số lần truy cập bộ nhớ hoặc cache miss.
- Độ dài chuỗi va chạm hoặc chiều cao cây.
- Số lần phân hoạch mất cân bằng.
- Thông lượng và độ trễ theo phân vị.

Ví dụ, trên dữ liệu lệch cho bảng băm, thời gian tổng có thể tăng vì một số bucket nhận nhiều khóa. Đo chiều dài bucket hoặc số phép so sánh trong mỗi bucket giúp giải thích nguyên nhân thay vì chỉ ghi nhận thời gian lớn hơn.

## 12. Tránh các sai lệch khi đo

Một số yếu tố có thể làm kết quả không phản ánh thuật toán:

- Sinh dữ liệu ngay trong vùng đo thời gian của một thuật toán nhưng lại loại khỏi vùng đo của thuật toán khác.
- Chỉ dùng một seed hoặc một instance.
- Không chạy warm-up với môi trường có JIT.
- Đo lẫn chi phí đọc file, ghi file hoặc in kết quả khi mục tiêu chỉ là đo phần tính toán.
- Dùng các bộ dữ liệu khác nhau cho các thuật toán đang so sánh.
- Không kiểm tra đầu ra, khiến một thuật toán nhanh hơn vì bỏ qua công việc bắt buộc.
- Chỉ báo cáo trung bình mà bỏ qua các lần chạy rất chậm.
- Không ghi phiên bản compiler, runtime hoặc cấu hình máy.

Nếu I/O là một phần của workload thực tế, cần đo nó; nếu không, phải tách rõ khỏi thời gian thuật toán. Điều quan trọng là cùng một quy tắc đo được áp dụng cho mọi phương án.

## 13. Liên hệ giữa phân phối đầu vào và độ phức tạp

Độ phức tạp worst-case mô tả cận trên trên lớp đầu vào được xét. Benchmark theo phân phối giúp quan sát hành vi trên các workload cụ thể.

Một thuật toán có worst-case \(\Theta(n^2)\) vẫn có thể chạy gần tuyến tính trên một lớp đầu vào đặc biệt. Ngược lại, một thuật toán có kỳ vọng tốt trên dữ liệu ngẫu nhiên có thể suy giảm mạnh trên dữ liệu lệch hoặc đối kháng.

Khi diễn giải kết quả, cần phân biệt:

- Cận worst-case: bảo đảm trên mọi đầu vào trong lớp.
- Average-case: kỳ vọng theo một phân phối đầu vào đã nêu.
- Expected cost của thuật toán ngẫu nhiên: kỳ vọng theo ngẫu nhiên nội bộ, có thể kết hợp với phân phối đầu vào.
- Thực nghiệm: kết quả đo trên một tập dữ liệu hữu hạn.

Một bộ benchmark phong phú giúp kiểm tra giả định của phân tích lý thuyết và tìm ra workload mà thuật toán cần cải thiện.

## 14. Những nhầm lẫn thường gặp

- **Gọi mọi dữ liệu sinh ngẫu nhiên là phân phối đều:** cần ghi rõ phân phối và miền giá trị.
- **Dùng một hoán vị ngẫu nhiên để đại diện cho mọi workload:** còn có dữ liệu có thứ tự, gần có thứ tự, lệch và đối kháng.
- **Không đo mức độ có thứ tự:** hai mảng cùng kích thước có thể có số nghịch thế rất khác.
- **Nhầm dữ liệu lệch với dữ liệu có nhiều giá trị trùng:** độ lệch còn mô tả mức tập trung tần suất.
- **Gọi một đầu vào là đối kháng mà không nêu thuật toán:** trường hợp xấu phụ thuộc cách cài đặt và giả định cụ thể.
- **Nhầm random input với randomized algorithm:** đây là hai nguồn ngẫu nhiên khác nhau.
- **Chỉ báo cáo thời gian trung bình:** trung vị và phân vị cao có thể cho thấy độ trễ bất thường.
- **Không tách chi phí sinh dữ liệu:** có thể làm sai kết quả so sánh.
- **Dùng kết quả benchmark để khẳng định worst-case:** thí nghiệm hữu hạn không thay thế chứng minh.
- **Không lưu seed và tham số:** người khác không thể tái lập dữ liệu.

## 15. Tự kiểm tra

**Câu 1.** Vì sao cùng kích thước \(n\) nhưng hai đầu vào có thể tạo thời gian chạy khác nhau?

Đáp án: vì thứ tự, tần suất, số phần tử trùng và cấu trúc dữ liệu có thể ảnh hưởng số phép toán và hành vi bộ nhớ.

**Câu 2.** Hoán vị ngẫu nhiên khác sinh các khóa ngẫu nhiên có lặp ở điểm nào?

Đáp án: hoán vị ngẫu nhiên thường giữ các phần tử phân biệt và chỉ thay đổi thứ tự; sinh khóa ngẫu nhiên có thể tạo giá trị trùng.

**Câu 3.** Số nghịch thế đo điều gì?

Đáp án: số cặp \(i<j\) mà \(A[i]>A[j]\), dùng để định lượng mức độ lộn xộn so với thứ tự tăng dần.

**Câu 4.** Vì sao dữ liệu Zipf được xem là lệch?

Đáp án: xác suất xuất hiện giảm theo thứ hạng, khiến một số ít giá trị phổ biến chiếm phần lớn lượt xuất hiện.

**Câu 5.** Một đầu vào đối kháng có ý nghĩa độc lập với thuật toán không?

Đáp án: không; nó được thiết kế để gây bất lợi cho một thuật toán hoặc cách cài đặt cụ thể.

**Câu 6.** Random input và randomized algorithm khác nhau thế nào?

Đáp án: random input là dữ liệu được sinh ngẫu nhiên; randomized algorithm dùng ngẫu nhiên nội bộ khi thực thi.

**Câu 7.** Vì sao cần nhiều seed và nhiều lần chạy?

Đáp án: để đo biến thiên giữa các mẫu dữ liệu và các lần chạy, tránh kết luận từ một trường hợp riêng lẻ.

**Câu 8.** Benchmark có chứng minh được worst-case complexity không?

Đáp án: không. Benchmark cung cấp bằng chứng thực nghiệm trên các đầu vào đã thử; worst-case cần lập luận hoặc chứng minh cho toàn bộ lớp đầu vào.

## 16. Kết nối với phân tích thuật toán

Phân phối đầu vào quyết định thuật toán được quan sát trong điều kiện nào. Dữ liệu ngẫu nhiên, đã có thứ tự, gần có thứ tự, lệch và đối kháng giúp kiểm tra những khía cạnh khác nhau của hiệu năng.

Một thí nghiệm tốt không chỉ tăng \(n\), mà còn kiểm soát cấu trúc dữ liệu, phân phối, seed và cách đo. Khi kết hợp benchmark tái lập được với phân tích worst-case và average-case, ta có thể giải thích vì sao một thuật toán hoạt động tốt trên workload này nhưng suy giảm trên workload khác, đồng thời xác định rõ giới hạn của kết luận thực nghiệm.
