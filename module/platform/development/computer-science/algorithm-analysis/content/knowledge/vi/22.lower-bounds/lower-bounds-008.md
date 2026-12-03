# Phương pháp đối thủ và trì hoãn thông tin

Để chứng minh một thuật toán cần ít nhất một lượng công việc nhất định, ta có thể xây dựng một đối thủ (adversary) trả lời các câu hỏi hoặc tiết lộ dữ liệu theo cách khiến thuật toán chưa thể kết luận sớm. Đối thủ không nhất thiết làm thay đổi đầu vào tùy ý sau mỗi bước. Một chứng minh hợp lệ phải bảo đảm mọi câu trả lời đã đưa ra vẫn tương thích với ít nhất một đầu vào hợp lệ, và thuật toán chưa thể dừng khi các đầu vào còn phù hợp đòi hỏi những kết quả khác nhau.

Ý tưởng này được gọi là trì hoãn thông tin: đối thủ giữ lại phần thông tin quyết định cho đến khi thuật toán đã thực hiện đủ phép kiểm tra hoặc phép so sánh. Bằng cách theo dõi tập các đầu vào còn có thể xảy ra sau mỗi bước, ta chứng minh rằng một số thao tác là bắt buộc trong trường hợp xấu nhất.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, cận dưới cho biết giới hạn mà mọi thuật toán trong một mô hình tính toán phải trả. Bài này trình bày phương pháp đối thủ, bất biến nhất quán, tập ứng viên còn phù hợp và cách trì hoãn thông tin; sau đó áp dụng cho tìm kiếm tuyến tính, sắp xếp dựa trên so sánh và tìm phần tử lớn nhất, đồng thời phân biệt đối thủ thích nghi, đối thủ cố định và cận cho thuật toán ngẫu nhiên.

## 1. Cận dưới và câu hỏi mà thuật toán phải trả lời

Cận dưới mô tả lượng tài nguyên tối thiểu cần thiết để giải một bài toán trong một mô hình tính toán cụ thể. Tài nguyên có thể là số phép so sánh, số lần truy cập ô nhớ, số truy vấn, số phép toán hoặc thời gian.

Một cận dưới `Ω(f(n))` cho biết khi kích thước đầu vào là `n` đủ lớn, mọi thuật toán đúng trong mô hình đã nêu đều cần ít nhất một lượng công việc tỷ lệ với `f(n)` trong trường hợp được xét. Cận dưới luôn gắn với mô hình: cận cho thuật toán chỉ dùng so sánh không tự động áp dụng cho thuật toán được phép khai thác cấu trúc bit hoặc miền giá trị hữu hạn.

Phương pháp đối thủ đặt ra câu hỏi: nếu thuật toán chỉ biết những gì đã được tiết lộ qua các thao tác trước, liệu nó đã có đủ thông tin để đưa ra đáp án đúng chưa? Nếu còn nhiều đầu vào phù hợp với lịch sử quan sát nhưng yêu cầu đáp án khác nhau, thuật toán buộc phải tiếp tục.

## 2. Tập đầu vào còn phù hợp với transcript

Giả sử bài toán có một tập đầu vào hợp lệ `I`. Sau `t` thao tác, thuật toán đã quan sát một transcript `τ_t`: các câu trả lời, kết quả so sánh hoặc dữ liệu đã đọc.

Đặt `S_t` là tập các đầu vào trong `I` tương thích với toàn bộ transcript đó. Khi thuật toán bắt đầu, `S_0=I`. Mỗi câu trả lời của đối thủ thu hẹp tập ứng viên:

`S_0 ⊇ S_1 ⊇ S_2 ⊇ ... ⊇ S_t`.

Đối thủ phải duy trì hai điều kiện:

1. **Nhất quán:** `S_t` không rỗng; luôn tồn tại ít nhất một đầu vào thật có thể tạo ra mọi câu trả lời đã thấy.
2. **Chưa đủ thông tin:** nếu các đầu vào trong `S_t` cho đáp án đúng khác nhau, thuật toán chưa thể dừng và trả lời đúng cho tất cả chúng.

Khi `S_t` chỉ còn các đầu vào có cùng đáp án, thuật toán có thể đã có đủ thông tin để kết luận. Chứng minh cận dưới tìm cách chỉ ra rằng điều này không thể xảy ra trước khi thực hiện một số lượng thao tác tối thiểu.

Đối thủ có thể chọn câu trả lời sau khi biết câu hỏi hiện tại của thuật toán. Tuy nhiên, các câu trả lời không được mâu thuẫn với nhau. Một cách chứng minh thường dùng là duy trì một bất biến về thứ tự, giá trị hoặc trạng thái của các phần tử để bảo đảm luôn còn một đầu vào hoàn chỉnh phù hợp.

## 3. Trì hoãn thông tin bằng cách giữ nhiều khả năng

Trì hoãn thông tin không có nghĩa là đối thủ luôn trả lời không hoặc luôn chọn nhánh bất lợi một cách tùy tiện. Đối thủ chọn câu trả lời sao cho còn nhiều khả năng chưa bị loại bỏ, nhưng phải bảo đảm những khả năng đó có thể cùng tồn tại trong một đầu vào hợp lệ.

Ví dụ, trong bài toán tìm một giá trị `x` trong mảng chưa sắp xếp, khi thuật toán đọc một ô, đối thủ có thể trả lời rằng ô đó khác `x` nếu vẫn còn một vị trí chưa đọc có thể chứa `x`. Sau khi thuật toán đã đọc gần hết mảng mà chưa gặp `x`, vị trí cuối cùng vẫn có thể chứa `x` hoặc không. Hai trường hợp yêu cầu hai đáp án khác nhau, nên thuật toán phải kiểm tra vị trí cuối.

Nguyên tắc chung:

- Xác định điều gì khiến hai đầu vào đòi hỏi đáp án khác nhau.
- Chỉ tiết lộ đủ thông tin để trả lời thao tác hiện tại.
- Giữ lại một hoặc nhiều đầu vào hoàn chỉnh phù hợp với mọi câu trả lời đã đưa ra.
- Chỉ cho phép thuật toán kết thúc khi transcript đã phân biệt được các đầu vào có đáp án khác nhau.

## 4. Ví dụ 1: tìm kiếm trong mảng chưa sắp xếp cần Ω(n)

Xét bài toán quyết định: mảng `A` có chứa khóa `x` hay không? Thuật toán được phép đọc từng phần tử và phải trả lời đúng với mọi mảng độ dài `n`.

Đối thủ trả lời cho mỗi ô được đọc rằng giá trị ở ô đó khác `x`. Sau khi thuật toán đọc `n-1` ô, vẫn còn hai đầu vào tương thích với transcript:

- Đầu vào thứ nhất: ô cuối cùng cũng khác `x`, nên đáp án là không có `x`.
- Đầu vào thứ hai: ô cuối cùng bằng `x`, nên đáp án là có `x`.

Hai đầu vào chỉ khác ở ô chưa đọc và yêu cầu hai đáp án khác nhau. Vì vậy, thuật toán chưa thể kết luận đúng sau `n-1` lần đọc; nó phải đọc ô cuối cùng.

Do đó, trong mô hình chỉ đọc từng ô để kiểm tra sự hiện diện, trường hợp xấu nhất cần `n` lần kiểm tra, tức cận dưới `Ω(n)`. Tìm kiếm tuyến tính đạt `O(n)`, nên cận này là chặt cho mô hình đó.

Đối thủ ở đây không cần thay đổi mảng sau mỗi lần đọc. Có thể xem nó đang giữ hai ứng viên đầu vào cố định cho đến khi thuật toán đọc vị trí cuối. Cách nhìn này giúp tránh nhầm lẫn giữa chiến lược đối thủ thích nghi và một đầu vào thật được chọn trước.

## 5. Ví dụ 2: sắp xếp dựa trên so sánh cần Ω(n log n)

Xét việc sắp xếp `n` khóa phân biệt bằng thuật toán chỉ được hỏi kết quả so sánh giữa hai khóa. Mỗi phép so sánh trả về một trong hai kết quả: nhỏ hơn hoặc lớn hơn.

Một thuật toán sắp xếp đúng phải phân biệt được mọi thứ tự đầu vào có thể có. Có `n!` hoán vị của `n` khóa phân biệt, và mỗi hoán vị là một trường hợp có thứ tự kết quả khác nhau.

Ta biểu diễn thuật toán bằng cây quyết định:

- Mỗi nút trong là một phép so sánh.
- Mỗi cạnh đi ra là một kết quả so sánh có thể xảy ra.
- Mỗi lá biểu diễn một kết luận về thứ tự các khóa.

Vì mỗi phép so sánh có tối đa hai kết quả, cây có độ sâu tối đa `d` có nhiều nhất `2^d` lá. Muốn phân biệt `n!` thứ tự, cần:

\[
2^d\ge n!.
\]

Suy ra:

\[
d\ge\log_2(n!).
\]

Theo công thức Stirling, `log2(n!) = Θ(n log n)`. Vì vậy mọi thuật toán sắp xếp dựa trên so sánh đều cần `Ω(n log n)` phép so sánh trong trường hợp xấu nhất.

Phương pháp đối thủ có thể được hiểu là trả lời mỗi phép so sánh theo một quan hệ thứ tự bộ phận vẫn còn có thể mở rộng thành một thứ tự toàn phần. Khi thuật toán dừng, quan hệ đã biết phải xác định duy nhất thứ tự cần xuất ra. Cây quyết định là cách đếm thông tin tương đương: mỗi phép so sánh cung cấp tối đa một bit phân biệt.

Cận này chỉ áp dụng cho mô hình comparison sort. Counting sort hoặc Radix sort có thể nhanh hơn trên một số miền khóa vì chúng khai thác thông tin ngoài phép so sánh hai khóa.

## 6. Ví dụ 3: tìm phần tử lớn nhất cần ít nhất n-1 phép so sánh

Xét `n` phần tử phân biệt và mục tiêu là xác định phần tử lớn nhất. Ban đầu, mọi phần tử đều có thể là cực đại.

Mỗi phép so sánh giữa hai phần tử cho biết phần tử nhỏ hơn không thể là cực đại. Một phép so sánh loại được nhiều nhất một ứng viên khỏi tập các phần tử có thể lớn nhất.

Để xác định duy nhất phần tử lớn nhất, phải loại ít nhất `n-1` phần tử khỏi tập ứng viên. Vì vậy cần ít nhất `n-1` phép so sánh.

Đối thủ có thể duy trì một tập các ứng viên chưa từng thua phép so sánh. Sau mỗi phép so sánh, nó bảo đảm kết quả trả về phù hợp với một thứ tự toàn phần trong đó một ứng viên còn lại có thể là lớn nhất. Nếu thuật toán dừng khi vẫn còn hai ứng viên chưa bị loại, tồn tại hai cách hoàn tất thứ tự phù hợp với transcript nhưng có phần tử lớn nhất khác nhau.

Thuật toán quét tuyến tính, so sánh phần tử hiện tại với cực đại tạm thời, dùng đúng `n-1` phép so sánh. Vì thế cận dưới `Ω(n)` là chặt.

## 7. Bất biến nhất quán là phần cốt lõi của chứng minh

Một chứng minh đối thủ thuyết phục không chỉ mô tả cách trả lời từng câu hỏi. Nó cần nêu bất biến giúp chứng minh rằng các câu trả lời luôn có thể cùng xuất phát từ một đầu vào.

Một khuôn mẫu thường dùng:

1. **Khởi tạo:** xác định tập ứng viên ban đầu `S_0` và chứng minh nó không rỗng.
2. **Duy trì:** với mọi thao tác tiếp theo của thuật toán, chọn câu trả lời sao cho tập mới `S_t` vẫn không rỗng.
3. **Chứng minh chưa thể dừng:** cho đến ngưỡng cần thiết, chứng minh `S_t` còn chứa hai đầu vào có đáp án khác nhau.
4. **Kết luận chi phí:** thuật toán phải thực hiện ít nhất số thao tác đã chỉ ra trước khi có thể dừng đúng.

Trong bài toán so sánh, bất biến có thể là một quan hệ thứ tự bộ phận không chứa chu trình. Trong tìm kiếm, bất biến có thể là còn một vị trí chưa kiểm tra có thể chứa khóa. Trong bài toán tìm cực đại, bất biến là còn nhiều ứng viên chưa từng thua.

## 8. Đối thủ thích nghi và đầu vào cố định

**Đối thủ thích nghi (adaptive adversary)** chọn câu trả lời tiếp theo dựa trên các câu hỏi hoặc hành động thuật toán đã thực hiện. Cách này thuận tiện để mô tả chiến lược trì hoãn thông tin.

**Đối thủ cố định (oblivious adversary)** chọn một đầu vào hoàn chỉnh trước khi thuật toán chạy và không thay đổi đầu vào theo các lựa chọn ngẫu nhiên của thuật toán.

Với thuật toán tất định, nếu chiến lược thích nghi luôn duy trì được một đầu vào hoàn chỉnh nhất quán, ta có thể chọn đầu vào đó làm trường hợp xấu nhất sau khi mô phỏng thuật toán. Với thuật toán ngẫu nhiên, cần cẩn thận hơn: đầu vào không được phép phụ thuộc vào các bit ngẫu nhiên nếu mô hình đang xét là đối thủ cố định.

Vì vậy, khi công bố một cận dưới bằng phương pháp đối thủ, cần ghi rõ đối thủ có được quan sát kết quả ngẫu nhiên hay không. Cận dưới trong mô hình đối thủ thích nghi có thể mạnh hơn và không tự động chứng minh cùng một cận trong mô hình đối thủ cố định.

## 9. Liên hệ với nguyên lý Yao cho thuật toán ngẫu nhiên

Để chứng minh cận dưới cho thuật toán ngẫu nhiên trước đối thủ cố định, một phương pháp phổ biến là nguyên lý minimax của Yao.

Ý tưởng là chọn một phân phối `D` trên các đầu vào hợp lệ, rồi chứng minh mọi thuật toán tất định đều có chi phí kỳ vọng ít nhất `L` khi đầu vào lấy theo `D`. Khi đó, mọi thuật toán ngẫu nhiên đều có trường hợp đầu vào cố định mà chi phí kỳ vọng theo bit ngẫu nhiên ít nhất ở mức `L`, theo dạng phát biểu minimax phù hợp.

Điểm quan trọng là thứ tự lượng từ:

- Với một thuật toán tất định bất kỳ, lấy kỳ vọng chi phí trên đầu vào `x` được rút từ `D`.
- Chứng minh cận dưới cho mọi thuật toán tất định.
- Từ đó suy ra cận cho thuật toán ngẫu nhiên trong mô hình đối thủ cố định.

Yao không có nghĩa là ta có thể dùng bất kỳ đối thủ thích nghi nào rồi kết luận ngay cho thuật toán ngẫu nhiên. Cần xây dựng phân phối đầu vào và chứng minh cận kỳ vọng cho mọi thuật toán tất định dưới phân phối đó.

## 10. Khi nào phương pháp đối thủ hữu ích?

Phương pháp này đặc biệt phù hợp khi:

- Thuật toán chỉ có thể thu thập thông tin qua truy vấn, phép so sánh hoặc đọc từng phần đầu vào.
- Có thể duy trì nhiều đầu vào còn phù hợp với lịch sử quan sát.
- Một câu trả lời sớm sẽ làm lộ thông tin quyết định, nên đối thủ có thể trì hoãn việc phân biệt các ứng viên.
- Ta muốn chứng minh cận dưới trường hợp xấu nhất hoặc số truy vấn tối thiểu.

Đối thủ không phải lúc nào cũng là cách chứng minh ngắn nhất. Đếm lá cây quyết định, đếm thông tin, bất biến cấu trúc, quy nạp hoặc quy giản từ bài toán khác có thể phù hợp hơn. Các cách này có thể được xem như những hình thức khác nhau của cùng câu hỏi: thuật toán cần thu thập bao nhiêu thông tin để phân biệt các trường hợp đầu vào?

## 11. Những lỗi thường gặp

**Trả lời tùy ý làm tập ứng viên rỗng.** Mỗi câu trả lời phải tương thích với ít nhất một đầu vào hoàn chỉnh.

**Cho rằng đối thủ được thay đổi đầu vào sau mỗi bước.** Đối thủ chỉ được trì hoãn thông tin; transcript cuối cùng phải phù hợp với một đầu vào hợp lệ theo mô hình.

**Dừng khi vẫn còn các đầu vào cho đáp án khác nhau.** Nếu thuật toán phải đúng với mọi đầu vào, nó chưa có đủ thông tin để kết luận.

**Nhầm cận của mô hình so sánh với mọi thuật toán sắp xếp.** Cận `Ω(n log n)` áp dụng cho comparison sort; thuật toán khai thác miền khóa có thể nằm ngoài mô hình.

**Nhầm đối thủ thích nghi với đối thủ cố định.** Hai mô hình có thứ tự chọn đầu vào và quan sát ngẫu nhiên khác nhau.

**Dùng cận đối thủ thích nghi để kết luận cho thuật toán ngẫu nhiên.** Cần xác định mô hình đối thủ hoặc dùng phân phối đầu vào theo nguyên lý Yao.

**Không nêu tài nguyên đang đếm.** Một chứng minh cận số phép so sánh không tự động là cận số lần truy cập bộ nhớ hoặc thời gian thực.

## 12. Quy trình xây dựng chứng minh bằng đối thủ

Khi cần chứng minh một cận dưới, hãy thực hiện:

1. **Chọn mô hình:** xác định thuật toán được phép làm gì và tài nguyên nào được đếm.
2. **Xác định các đầu vào phân biệt:** liệt kê những trường hợp có thể yêu cầu đáp án khác nhau.
3. **Mô tả transcript:** xác định thuật toán quan sát được gì sau mỗi thao tác.
4. **Duy trì tập ứng viên:** định nghĩa `S_t` và bất biến bảo đảm tập này không rỗng.
5. **Thiết kế câu trả lời:** chọn câu trả lời làm giảm thông tin vừa đủ nhưng vẫn giữ tính nhất quán.
6. **Chứng minh chưa thể dừng:** chỉ ra hai đầu vào trong `S_t` có đáp án khác nhau trước ngưỡng cần thiết.
7. **Đếm thao tác bắt buộc:** suy ra số truy vấn, phép đọc hoặc phép so sánh tối thiểu.
8. **Nêu phạm vi áp dụng:** worst-case hay expected; đối thủ thích nghi hay cố định; mô hình so sánh hay mô hình mạnh hơn.
9. **So sánh với thuật toán đạt cận:** nếu có thuật toán dùng `O(f(n))`, kết hợp với cận dưới `Ω(f(n))` để kết luận tối ưu tiệm cận trong mô hình.

Phương pháp đối thủ chứng minh cận dưới bằng cách kiểm soát lượng thông tin thuật toán có thể nhận sau mỗi thao tác. Đối thủ giữ cho nhiều đầu vào còn phù hợp, trì hoãn việc phân biệt các trường hợp có đáp án khác nhau và chỉ duy trì những câu trả lời nhất quán với một đầu vào hợp lệ. Khi áp dụng đúng mô hình, cách lập luận này cho các cận như `Ω(n)` cho tìm kiếm chưa sắp xếp, `Ω(n log n)` cho sắp xếp dựa trên so sánh và `Ω(n-1)` cho tìm phần tử lớn nhất.
