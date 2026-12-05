# Mô hình chỉ dựa trên phép so sánh

Khi phân tích một thuật toán, ta cần chọn rõ loại tài nguyên sẽ đếm. Với thuật toán sắp xếp hoặc tìm kiếm, một cách tiếp cận hữu ích là xem **phép so sánh giữa hai khóa** là thao tác cơ bản và đếm số lần thuật toán thực hiện thao tác đó. Mô hình này được gọi là *mô hình chỉ dựa trên phép so sánh* (comparison model).

Trong mô hình này, thuật toán chỉ biết quan hệ thứ tự giữa các khóa thông qua những phép so sánh như \(a<b\), \(a=b\) hoặc \(a>b\). Nó không được khai thác trực tiếp cách mã hóa hay giá trị số của khóa để suy ra thứ tự. Nhờ giới hạn thông tin đó, ta có thể chứng minh những cận dưới áp dụng cho cả một nhóm thuật toán, thay vì chỉ phân tích một cách cài đặt cụ thể.

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung vào phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ xây dựng mô hình, biểu diễn thuật toán bằng cây quyết định, chứng minh cận dưới cho sắp xếp và tìm kiếm, rồi đối chiếu các cận đó với thuật toán đạt được chúng.

## 1. Mô hình chỉ dựa trên phép so sánh là gì?

Giả sử đầu vào gồm \(n\) khóa:

\[
x_1,x_2,\ldots,x_n.
\]

Ta giả định các khóa thuộc một miền có thứ tự toàn phần. Thuật toán có thể chọn hai khóa và gọi phép so sánh:

\[
\operatorname{compare}(x_i,x_j).
\]

Kết quả cho biết một trong ba quan hệ:

- \(x_i<x_j\);
- \(x_i=x_j\);
- \(x_i>x_j\).

Thuật toán dùng kết quả đó để quyết định phép so sánh tiếp theo, cập nhật trạng thái và cuối cùng đưa ra kết quả. Với đầu vào gồm các khóa đôi một khác nhau, kết quả bằng nhau không thể xảy ra; mỗi phép so sánh khi đó có hai khả năng là nhỏ hơn hoặc lớn hơn.

**Chi phí chính của mô hình là số phép so sánh khóa.** Ta thường xét số phép so sánh trong trường hợp xấu nhất, tức số phép so sánh lớn nhất trên mọi đầu vào có kích thước \(n\). Có thể nghiên cứu số phép so sánh trung bình nếu đã nêu rõ phân phối đầu vào.

### Những gì mô hình tính và không tính

| Thành phần | Cách xử lý trong mô hình |
|---|---|
| So sánh hai khóa | Được đếm; đây là thao tác cung cấp thông tin về thứ tự |
| Cập nhật chỉ số, biến điều khiển | Thường được xem là chi phí phụ không phải mục tiêu của mô hình |
| Đổi chỗ hoặc di chuyển phần tử | Không được phản ánh trực tiếp bởi số phép so sánh; cần mô hình chi phí khác nếu thao tác này đáng kể |
| Phép toán số học trên giá trị khóa | Không được dùng để suy ra thứ tự nếu muốn giữ đúng mô hình so sánh |
| Bộ nhớ và truy cập dữ liệu | Không được đo trực tiếp; cần phân tích riêng |
| Thời gian thực tế | Chỉ được xấp xỉ qua số phép so sánh khi chi phí mỗi phép so sánh tương đối ổn định và các chi phí khác không chi phối |

Ví dụ, nếu khóa là các đối tượng chỉ cho phép gọi hàm so sánh, mô hình này mô tả tự nhiên lượng thông tin thuật toán nhận được. Nếu khóa là số nguyên nhỏ và thuật toán có thể dùng giá trị khóa làm chỉ số mảng, thuật toán có thể khai thác thêm thông tin ngoài mô hình.

Giả định phép so sánh có chi phí hằng số cũng cần được hiểu đúng. So sánh hai số nguyên có độ rộng cố định thường được xem là thao tác hằng số trong mô hình máy thông dụng. So sánh hai chuỗi có độ dài thay đổi có thể phải đọc nhiều ký tự; khi đó, đếm số lần gọi phép so sánh chưa phản ánh đầy đủ số ký tự được xử lý.

## 2. Vì sao có thể dùng cây quyết định?

Một thuật toán so sánh có tính thích nghi: kết quả của phép so sánh hiện tại quyết định phép so sánh tiếp theo. Ta biểu diễn quá trình này bằng **cây quyết định**.

- Mỗi nút trong biểu diễn một phép so sánh giữa hai khóa.
- Mỗi nhánh biểu diễn một kết quả có thể có của phép so sánh.
- Mỗi lá biểu diễn một kết luận mà thuật toán đưa ra sau chuỗi kết quả đã nhận.

Với phép so sánh ba kết quả, một nút có tối đa ba nhánh. Khi đầu vào gồm các khóa đôi một khác nhau, nhánh bằng nhau không xuất hiện trên các đầu vào đang xét, nên mỗi nút trên những đường đi đó có tối đa hai nhánh.

Đường đi từ gốc đến một lá ghi lại toàn bộ thông tin mà thuật toán thu được cho một trường hợp đầu vào. Độ dài đường đi chính là số phép so sánh đã thực hiện trên trường hợp đó. Vì vậy, độ sâu lớn nhất của cây quyết định bằng số phép so sánh trong trường hợp xấu nhất.

~~~text
              [So sánh x1 với x2]
                  /          \
                <              >
              /                  \
       [So sánh tiếp]       [So sánh tiếp]
           /   \                /   \
         ...   ...            ...   ...
           \   /                \   /
             [Lá]                [Lá]
~~~

Sơ đồ chỉ minh họa cấu trúc phân nhánh. Trong một thuật toán thực tế, phép so sánh tại nút tiếp theo có thể khác nhau tùy nhánh đã đi qua.

### Cận dưới từ số lá

Giả sử cây quyết định có tối đa \(r\) nhánh tại mỗi nút và độ sâu lớn nhất là \(h\). Khi đó, số lá tối đa không vượt quá:

\[
r^h.
\]

Nếu bài toán buộc thuật toán phải phân biệt ít nhất \(L\) kết quả khác nhau, cây cần ít nhất \(L\) lá. Do đó:

\[
r^h\geq L
\quad\Longrightarrow\quad
h\geq \log_r L.
\]

Đây là nguyên tắc cơ bản để chứng minh cận dưới số phép so sánh. Ta cần xác định chính xác bài toán có bao nhiêu kết quả khác nhau phải được phân biệt, sau đó dùng số nhánh của cây để suy ra độ sâu tối thiểu.

Cận dưới này không phụ thuộc vào cách thuật toán chọn phép so sánh. Nó áp dụng cho mọi thuật toán tuân theo mô hình đã nêu.

## 3. Cận dưới cho bài toán sắp xếp

Xét bài toán sắp xếp \(n\) khóa đôi một khác nhau theo thứ tự tăng dần. Thuật toán phải trả về thứ tự đúng của các phần tử, bất kể thứ tự ban đầu của chúng.

Có:

\[
n!=n(n-1)(n-2)\cdots 2\cdot 1
\]

thứ tự đầu vào có thể có. Vì các khóa đều khác nhau, mỗi thứ tự đầu vào yêu cầu một hoán vị kết quả tương ứng. Một lá của cây quyết định không thể đại diện cho hai thứ tự đầu vào khác nhau nếu thuật toán phải sắp xếp đúng cả hai: sau cùng một chuỗi kết quả so sánh, thuật toán sẽ đưa ra cùng một thứ tự phần tử, và thứ tự đó không thể đồng thời đúng cho hai hoán vị đầu vào khác nhau.

Vì vậy, cây quyết định phải có ít nhất \(n!\) lá.

Trên đầu vào gồm các khóa khác nhau, mỗi phép so sánh có hai kết quả có thể xảy ra. Nếu độ sâu lớn nhất là \(h\), cây nhị phân có nhiều nhất \(2^h\) lá. Suy ra:

\[
2^h\geq n!,
\]

hay:

\[
h\geq \log_2(n!).
\]

Dùng công thức xấp xỉ Stirling:

\[
n!\approx \sqrt{2\pi n}\left(\frac{n}{e}\right)^n,
\]

ta nhận được:

\[
\log_2(n!)=\Theta(n\log n).
\]

Do đó, mọi thuật toán sắp xếp chỉ dựa trên phép so sánh đều cần:

\[
\boxed{\Omega(n\log n)}
\]

phép so sánh trong trường hợp xấu nhất.

Kết luận này rất mạnh: nếu một thuật toán sắp xếp tổng quát chỉ lấy thông tin thứ tự từ phép so sánh khóa, không thể có bảo đảm trường hợp xấu nhất \(o(n\log n)\) trên mọi đầu vào gồm các khóa phân biệt.

### Vì sao cận dưới không phải là cận trên?

Cận dưới \(\Omega(n\log n)\) nói rằng thuật toán không thể dùng ít hơn mức tăng trưởng đó trong trường hợp xấu nhất. Nó không tự chứng minh rằng một thuật toán cụ thể thực hiện \(O(n\log n)\) phép so sánh.

Để chứng minh một thuật toán đạt mức tối ưu tiệm cận, ta cần cả hai phía:

\[
\Omega(n\log n)
\quad\text{và}\quad
O(n\log n).
\]

Khi hai cận khớp nhau, số phép so sánh có bậc:

\[
\Theta(n\log n).
\]

## 4. Thuật toán sắp xếp đạt cận dưới

Sắp xếp trộn (merge sort) là ví dụ tiêu biểu. Thuật toán chia mảng thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn hai nửa đã có thứ tự.

Trong bước trộn hai dãy đã sắp xếp có tổng cộng \(n\) phần tử, ta có thể chọn phần tử nhỏ hơn ở đầu hai dãy để đưa vào kết quả. Mỗi lần so sánh loại bỏ ít nhất một phần tử khỏi đầu một dãy. Vì vậy, bước trộn cần không quá \(n-1\) phép so sánh khi cả hai dãy đều không rỗng.

Với \(n\) là lũy thừa của hai, số phép so sánh \(C(n)\) thỏa mãn cận:

\[
C(n)\leq 2C(n/2)+(n-1),
\]

với \(C(1)=0\).

Ở mỗi mức đệ quy, tổng số phần tử được trộn là \(n\), nên số phép so sánh tại một mức không vượt quá \(n\). Số mức chia đôi là \(\log_2 n\). Vì thế:

\[
C(n)=O(n\log n).
\]

Kết hợp với cận dưới đã chứng minh cho mọi thuật toán sắp xếp dựa trên so sánh:

\[
C(n)=\Theta(n\log n)
\]

trong trường hợp xấu nhất. Sắp xếp trộn vì vậy đạt cận dưới tiệm cận về số phép so sánh trong mô hình này.

Heap sort cũng có cận trường hợp xấu nhất \(O(n\log n)\) phép so sánh, nên cũng đạt mức tối ưu tiệm cận theo tiêu chí này. Các thuật toán khác có thể có hành vi khác nhau theo trường hợp đầu vào; chẳng hạn quicksort thường có thời gian kỳ vọng \(O(n\log n)\) dưới giả thiết chọn chốt thích hợp, nhưng trường hợp xấu nhất của cách cài đặt cơ bản có thể là \(O(n^2)\).

### Điều cận dưới cho ta biết khi chọn thuật toán

Nếu mục tiêu là sắp xếp tổng quát các khóa chỉ có quan hệ thứ tự, việc tìm một thuật toán có số phép so sánh trường hợp xấu nhất \(O(n\log n)\) đã đạt đúng bậc tiệm cận tốt nhất có thể. Khi đó, các yếu tố khác như bộ nhớ phụ, tính ổn định, khả năng truy cập tuần tự và hằng số thực thi có thể quyết định lựa chọn giữa các thuật toán cùng bậc.

## 5. Cận dưới cho tìm kiếm trong mảng đã sắp xếp

Xét một mảng gồm \(n\) khóa đã được sắp xếp tăng dần. Ta cần tìm vị trí của khóa truy vấn \(x\), hoặc xác định vị trí mà \(x\) nên được chèn nếu nó không có trong mảng.

Có \(n\) khả năng tìm thấy khóa tại một trong các vị trí và \(n+1\) khoảng có thể chèn khóa khi không tìm thấy. Tổng cộng có:

\[
n+(n+1)=2n+1
\]

kết quả cần phân biệt.

Một phép so sánh giữa \(x\) và phần tử mảng có tối đa ba kết quả: nhỏ hơn, bằng hoặc lớn hơn. Vì vậy, cây quyết định có tối đa ba nhánh tại mỗi nút. Nếu độ sâu lớn nhất là \(h\), số lá không vượt quá \(3^h\). Do phải phân biệt \(2n+1\) kết quả:

\[
3^h\geq 2n+1,
\]

suy ra:

\[
h\geq \log_3(2n+1)=\Omega(\log n).
\]

Do đó, thuật toán so sánh tổng quát cần ít nhất \(\Omega(\log n)\) phép so sánh trong trường hợp xấu nhất để xác định chỉ số tìm thấy hoặc vị trí chèn.

Tìm kiếm nhị phân đạt cận trên \(O(\log n)\): mỗi phép so sánh loại bỏ khoảng một nửa vùng còn có thể chứa kết quả. Kết hợp hai phía, số phép so sánh trong trường hợp xấu nhất là:

\[
\boxed{\Theta(\log n).}
\]

Cận dưới trên gắn với yêu cầu xác định chính xác vị trí hoặc khoảng chèn. Nếu đề bài chỉ yêu cầu một kết quả đơn giản hơn, chẳng hạn chỉ trả lời có hay không, cần phát biểu lại các kết quả đầu ra phải phân biệt và xây dựng cận phù hợp với yêu cầu đó.

## 6. Một ví dụ cận dưới đơn giản: tìm phần tử lớn nhất

Với \(n\) phần tử có giá trị đôi một khác nhau và chưa có thứ tự, muốn tìm phần tử lớn nhất bằng so sánh, ta cần ít nhất \(n-1\) phép so sánh.

Lý do là mỗi phần tử không phải lớn nhất phải thua ít nhất một phép so sánh. Nếu một phần tử chưa từng thua phép so sánh nào, nó vẫn có thể là phần tử lớn nhất. Mỗi phép so sánh chỉ có thể làm một trong hai phần tử trở thành ứng viên đã thua. Vì có \(n-1\) phần tử phải bị loại khỏi khả năng là lớn nhất, cần ít nhất \(n-1\) phép so sánh.

Thuật toán duyệt tuyến tính đạt đúng \(n-1\) phép so sánh: giữ một ứng viên lớn nhất hiện tại, rồi so sánh ứng viên với từng phần tử còn lại.

Vì vậy, số phép so sánh tối ưu cho bài toán này là:

\[
\boxed{n-1=\Theta(n).}
\]

Ví dụ này cho thấy không phải bài toán nào cũng có cận dưới \(n\log n\). Cận dưới phụ thuộc vào lượng thông tin mà bài toán yêu cầu thuật toán xác định.

## 7. Vì sao counting sort không mâu thuẫn với cận dưới sắp xếp?

Có thể bạn đã gặp counting sort, radix sort hoặc bucket sort và thấy một số cách cài đặt có thời gian tuyến tính dưới những giả thiết thích hợp. Điều đó không mâu thuẫn với cận dưới \(\Omega(n\log n)\), vì cận dưới vừa chứng minh chỉ áp dụng cho **thuật toán sắp xếp dựa hoàn toàn trên phép so sánh**.

Counting sort khai thác trực tiếp giá trị khóa nguyên trong một miền nhỏ để đếm số lần xuất hiện. Thuật toán có thể dùng khóa làm chỉ số trong mảng đếm, nhờ đó thu được thông tin mà mô hình so sánh không cho phép sử dụng.

Ví dụ, nếu \(n\) số nguyên nằm trong miền từ \(0\) đến \(k\), counting sort có thể chạy trong:

\[
O(n+k)
\]

thời gian và dùng \(O(n+k)\) bộ nhớ theo cách cài đặt ổn định phổ biến. Khi \(k=O(n)\), thời gian là \(O(n)\). Thuật toán đạt mức này nhờ giả thiết miền khóa bị giới hạn và nhờ thao tác truy cập theo giá trị khóa.

| Thuật toán | Thông tin được khai thác | Cận thời gian tiêu biểu |
|---|---|---|
| Merge sort | Chỉ quan hệ so sánh giữa khóa | \(O(n\log n)\) |
| Heap sort | Chỉ quan hệ so sánh giữa khóa | \(O(n\log n)\) trong trường hợp xấu nhất |
| Counting sort | Giá trị khóa nguyên trong miền nhỏ | \(O(n+k)\) |
| Radix sort | Các chữ số hoặc nhóm bit của khóa theo cơ số đã chọn | Phụ thuộc số lượt xử lý và kích thước mỗi chữ số |

Khi so sánh các thuật toán, hãy kiểm tra giả thiết về miền khóa, kiểu dữ liệu và thao tác được phép. Một thuật toán nhanh hơn có thể đang giải bài toán với điều kiện đầu vào mạnh hơn hoặc đang dùng một mô hình tính toán khác.

## 8. Khi nào mô hình so sánh hữu ích và khi nào chưa đủ?

Mô hình so sánh đặc biệt hữu ích khi:

- Các khóa là đối tượng tổng quát, chỉ có thể so sánh thứ tự.
- Ta cần cận dưới áp dụng cho mọi thuật toán sắp xếp hoặc tìm kiếm dựa trên thứ tự.
- Muốn biết một thuật toán đã đạt mức tối ưu tiệm cận về số phép so sánh hay chưa.
- Muốn tách giới hạn do lượng thông tin đầu vào cung cấp khỏi chi tiết của một cách cài đặt.

Mô hình này chưa đủ khi chi phí chính nằm ở thao tác khác:

- **Khóa có độ dài thay đổi:** so sánh chuỗi hoặc số nguyên lớn có thể tốn thời gian phụ thuộc độ dài.
- **Miền khóa bị giới hạn:** thuật toán có thể khai thác trực tiếp giá trị khóa bằng bảng đếm hoặc truy cập chỉ số.
- **Dữ liệu không nằm trọn trong bộ nhớ:** số lần đọc và ghi khối dữ liệu có thể quan trọng hơn số phép so sánh.
- **Bộ nhớ và di chuyển dữ liệu:** hai thuật toán cùng số phép so sánh có thể khác nhau về số lần đổi chỗ, cấp phát và truy cập bộ nhớ.
- **Tính song song:** số phép so sánh tổng cộng không cho biết đầy đủ độ dài đường găng hoặc mức giao tiếp giữa các bộ xử lý.

Vì vậy, mô hình so sánh là một công cụ phân tích có chủ đích. Nó giúp trả lời một câu hỏi chính xác về số lần thuật toán cần thu thập thông tin thứ tự. Để đánh giá thời gian chạy thực tế, ta có thể cần thêm mô hình RAM, mô hình I/O, mô hình song song và phép đo thực nghiệm.

## 9. Quy trình áp dụng mô hình so sánh

Khi cần phân tích một thuật toán, hãy thực hiện theo trình tự sau:

1. **Xác định khóa và thứ tự:** phần tử nào được so sánh, quan hệ thứ tự nào được giả định và khóa có thể trùng nhau hay không?
2. **Xác định đầu ra:** thuật toán phải sắp xếp toàn bộ phần tử, tìm chỉ số, xác định vị trí chèn hay chỉ trả lời có/không?
3. **Xác định thao tác được phép:** thông tin về khóa chỉ đến từ phép so sánh hay thuật toán còn được dùng giá trị khóa để tính toán?
4. **Chọn thước đo:** số phép so sánh trường hợp xấu nhất, trung bình hay một đại lượng khác?
5. **Phân tích thuật toán cụ thể:** đếm số phép so sánh để có cận trên.
6. **Tìm cận dưới:** dùng số kết quả cần phân biệt và số nhánh của cây quyết định, hoặc lập luận loại trừ ứng viên.
7. **Đối chiếu hai cận:** nếu cận trên và cận dưới cùng bậc, thuật toán đạt tối ưu tiệm cận theo mô hình.
8. **Kiểm tra giới hạn mô hình:** xem khóa, bộ nhớ, I/O và môi trường chạy có yêu cầu mô hình khác hay không.

Khi trình bày kết quả, luôn nêu rõ cận đang áp dụng cho bài toán nào, mô hình nào, loại đầu vào nào và trường hợp phân tích nào. Một cận dưới cho sắp xếp so sánh không tự động áp dụng cho mọi thuật toán sắp xếp trên mọi miền dữ liệu.

## 10. Bài tập tự kiểm tra

### Bài 1 — Cây quyết định

Một thuật toán so sánh có cây quyết định nhị phân với độ sâu lớn nhất là \(h\). Tối đa bao nhiêu kết quả đầu ra khác nhau có thể được phân biệt?

**Gợi ý:** Một cây nhị phân độ sâu \(h\) có nhiều nhất \(2^h\) lá.

### Bài 2 — Cận dưới sắp xếp

Vì sao sắp xếp \(n\) khóa phân biệt bằng so sánh cần ít nhất \(\log_2(n!)\) phép so sánh trong trường hợp xấu nhất? Hãy giải thích vai trò của số hoán vị đầu vào và số lá của cây quyết định.

**Gợi ý:** Mỗi hoán vị yêu cầu một thứ tự đầu ra riêng; cây nhị phân có độ sâu \(h\) có nhiều nhất \(2^h\) lá.

### Bài 3 — Đạt cận dưới

Merge sort có truy hồi số phép so sánh:

\[
C(n)\leq 2C(n/2)+n-1.
\]

Giải thích vì sao truy hồi này cho cận trên \(O(n\log n)\), rồi kết hợp với cận dưới sắp xếp so sánh để kết luận bậc tối ưu.

**Gợi ý:** Mỗi mức đệ quy có tổng kích thước các đoạn là \(n\), và có \(O(\log n)\) mức.

### Bài 4 — Tìm kiếm

Một mảng đã sắp xếp có \(n\) phần tử phân biệt. Nếu thuật toán phải trả về chỉ số của phần tử tìm thấy hoặc vị trí chèn khi không tìm thấy, hãy đếm số kết quả có thể có và suy ra cận dưới số phép so sánh.

**Gợi ý:** Có \(n\) vị trí tìm thấy và \(n+1\) khoảng chèn. Một phép so sánh có tối đa ba kết quả.

### Bài 5 — Nhận diện mô hình

Counting sort có thể chạy trong \(O(n+k)\) khi khóa là số nguyên trong miền từ \(0\) đến \(k\). Vì sao kết quả này không vi phạm cận dưới \(\Omega(n\log n)\) của sắp xếp so sánh?

**Gợi ý:** Counting sort khai thác giá trị khóa để truy cập mảng đếm, không chỉ nhận thông tin thứ tự từ phép so sánh.

### Bài 6 — Giới hạn của thước đo

Hai thuật toán sắp xếp có cùng số phép so sánh nhưng thời gian chạy thực tế khác nhau. Hãy nêu ba nguyên nhân có thể giải thích sự khác biệt.

**Gợi ý:** Xét số lần đổi chỗ, truy cập bộ nhớ, bộ nhớ đệm, cấp phát, kích thước khóa và chi phí thực hiện mỗi phép so sánh.

## 11. Tiêu chí hoàn thành bài học

Bạn đã nắm được mô hình chỉ dựa trên phép so sánh khi có thể:

- Phát biểu được thao tác cơ bản và giả định của mô hình.
- Phân biệt số phép so sánh với tổng thời gian chạy và bộ nhớ sử dụng.
- Biểu diễn một thuật toán so sánh bằng cây quyết định.
- Giải thích cách số lá và số nhánh tạo ra cận dưới.
- Chứng minh cận dưới \(\Omega(n\log n)\) cho sắp xếp so sánh.
- Giải thích vì sao merge sort và heap sort đạt bậc tối ưu về số phép so sánh trong trường hợp xấu nhất.
- Xây dựng cận dưới cho tìm kiếm vị trí hoặc tìm phần tử lớn nhất.
- Nhận ra các thuật toán khai thác miền khóa như counting sort nằm ngoài mô hình so sánh.
- Chọn mô hình bổ sung khi chi phí I/O, bộ nhớ, độ dài khóa hoặc tính song song trở nên quan trọng.

Mô hình chỉ dựa trên phép so sánh giúp ta hiểu giới hạn thông tin mà thuật toán cần thu thập để đưa ra kết quả đúng. Cây quyết định biến giới hạn đó thành một lập luận định lượng: số kết quả cần phân biệt càng nhiều thì đường đi trong cây càng phải sâu. Khi một thuật toán có cận trên khớp với cận dưới, ta có thể kết luận nó tối ưu tiệm cận theo mô hình và giả thiết đã xác định.
