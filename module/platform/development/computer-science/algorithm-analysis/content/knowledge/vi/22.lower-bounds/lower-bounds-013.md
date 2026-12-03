# Vì sao đổi mô hình có thể vượt qua một cận dưới cũ

Một cận dưới độ phức tạp luôn gắn với một bài toán và một mô hình tính toán cụ thể. Nó phát biểu rằng mọi thuật toán thuộc mô hình đó, khi giải đúng đặc tả đã cho, phải thực hiện ít nhất một lượng công việc nhất định trong trường hợp hoặc phân bố được nêu rõ.

Vì vậy, khi một thuật toán mới chạy nhanh hơn cận dưới quen thuộc, điều đó không nhất thiết là mâu thuẫn. Có thể thuật toán mới sử dụng phép toán mà mô hình cũ không cho phép, khai thác miền dữ liệu hẹp hơn, nhận thêm thông tin về phân bố đầu vào, dùng nhiều bộ xử lý, tính chi phí theo đơn vị khác hoặc giải một yêu cầu đầu ra khác.

Ví dụ kinh điển là sắp xếp. Sắp xếp bằng so sánh cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất. Counting sort có thể chạy \(O(n+K)\), và là tuyến tính khi miền khóa \(K=O(n)\). Counting sort không bác bỏ cận dưới cũ: nó dùng giá trị nguyên làm chỉ số và đếm trực tiếp, một thao tác nằm ngoài mô hình chỉ cho phép so sánh.

## 1. Cận dưới luôn có điều kiện

Một phát biểu cận dưới nên được đọc cùng ít nhất các thành phần sau:

- **Bài toán:** cần tính hoặc xuất ra điều gì?
- **Đặc tả đầu vào:** dữ liệu có dạng nào, miền giá trị ra sao, có bảo đảm hay tiền xử lý gì?
- **Mô hình tính toán:** thuật toán được phép dùng những phép toán nào?
- **Thước đo chi phí:** đếm phép so sánh, phép toán word-RAM, bit, lần truy cập bộ nhớ, lần đọc khối hay thời gian song song?
- **Loại bảo đảm:** trường hợp xấu nhất, trung bình theo phân bố nào, kỳ vọng theo lựa chọn ngẫu nhiên hay khấu hao trên một chuỗi thao tác?

Có thể ký hiệu một phát biểu cận dưới là:

\[
T_{\mathcal M,\mathcal I,\mathcal C}(n)=\Omega(f(n))
\]

Trong đó \(\mathcal M\) là mô hình, \(\mathcal I\) là tập đầu vào hợp lệ và \(\mathcal C\) là thước đo chi phí. Nếu đổi một trong các thành phần này, kết luận cũ có thể không còn áp dụng.

Cận dưới không phải lời khẳng định rằng mọi chương trình giải bài toán đều chậm như nhau trên mọi máy. Nó giới hạn những thuật toán thỏa đúng các giả định của chứng minh.

## 2. Cận dưới được chứng minh từ đâu?

Có nhiều cách chứng minh cận dưới. Mỗi cách dựa trên một giới hạn khác nhau của mô hình.

### 2.1. Đếm thông tin trong cây quyết định

Trong mô hình so sánh, thuật toán chỉ biết quan hệ giữa các khóa thông qua kết quả so sánh. Mỗi kết quả giúp loại bỏ một số khả năng về thứ tự dữ liệu.

Nếu có \(N\) khả năng đầu vào cần phân biệt và mỗi phép so sánh chỉ có một số hữu hạn kết quả, cây quyết định phải có đủ lá để đại diện cho các khả năng đó. Với phép so sánh hai khóa phân biệt, mỗi nút có tối đa hai nhánh.

Nếu cây có chiều cao \(h\), nó có tối đa \(2^h\) lá. Muốn phân biệt \(N\) khả năng:

\[
2^h\geq N
\]

Suy ra:

\[
h\geq\log_2 N
\]

Đây là lập luận thông tin: thuật toán phải thu thập đủ thông tin để xác định đáp án.

### 2.2. Lập luận đối kháng

Một đối kháng tưởng tượng trả lời các truy vấn của thuật toán sao cho sau mỗi bước vẫn còn nhiều đầu vào phù hợp với những câu trả lời đã nhận. Nếu thuật toán dừng quá sớm, có thể tồn tại hai đầu vào mà nó chưa phân biệt được nhưng đáp án đúng khác nhau.

Do đó thuật toán phải tiếp tục hỏi hoặc thực hiện thao tác cho đến khi đối kháng không còn khả năng giữ lại hai đáp án khác nhau.

### 2.3. Quy dẫn từ bài toán khác

Nếu có thể biến mọi trường hợp của bài toán \(B\) thành một trường hợp của bài toán \(A\) với chi phí chuyển đổi nhỏ, thì thuật toán giải \(A\) quá nhanh có thể được dùng để giải \(B\) quá nhanh. Nếu \(B\) đã có cận dưới, ta suy ra cận dưới cho \(A\).

Cả ba cách đều phụ thuộc vào những gì mô hình cho phép quan sát hoặc thực hiện. Khi mô hình thay đổi, cây quyết định, đối kháng hoặc phép quy dẫn có thể cần xây dựng lại.

## 3. Ví dụ nền tảng: sắp xếp bằng so sánh

Giả sử có \(n\) khóa phân biệt và thuật toán chỉ được hỏi khóa nào nhỏ hơn khóa nào. Để sắp xếp đúng, thuật toán phải phân biệt mọi thứ tự có thể của \(n\) khóa.

Có:

\[
n!
\]

thứ tự khác nhau. Cây quyết định của thuật toán phải có ít nhất \(n!\) lá. Vì mỗi phép so sánh giữa hai khóa phân biệt có hai kết quả, chiều cao \(h\) thỏa:

\[
2^h\geq n!
\]

Do đó:

\[
h\geq\log_2(n!)
\]

Dùng xấp xỉ Stirling:

\[
\log_2(n!)=\Theta(n\log n)
\]

Suy ra mọi thuật toán sắp xếp dựa trên so sánh đều cần:

\[
T(n)=\Omega(n\log n)
\]

phép so sánh trong trường hợp xấu nhất.

Merge sort và heapsort đạt \(O(n\log n)\), nên chúng tối ưu về bậc tiệm cận trong mô hình so sánh. Cận này không nói rằng mọi thuật toán sắp xếp, với mọi kiểu khóa và mọi phép toán, đều cần \(n\log n\) thời gian.

## 4. Counting sort vượt qua cận cũ bằng cách đổi mô hình

Giả sử khóa là số nguyên trong đoạn từ 0 đến \(K\). Counting sort tạo một mảng đếm có \(K+1\) ô. Với mỗi khóa \(x\), thuật toán tăng bộ đếm tại vị trí \(x\), sau đó xuất các khóa theo thứ tự giá trị.

Pseudocode giản lược:

    function countingSort(A, K):
        count = array of K + 1 zeros

        for x in A:
            count[x]++

        output = empty array
        for value = 0 to K:
            repeat count[value] times:
                output.append(value)

        return output

Thời gian là:

\[
T(n,K)=O(n+K)
\]

và bộ nhớ phụ là \(O(n+K)\) nếu cần mảng đầu ra, hoặc có thể giảm tùy biến thể và yêu cầu ổn định.

Nếu \(K=O(n)\), thời gian là \(O(n)\), nhỏ hơn \(n\log n\). Vì sao điều này không mâu thuẫn với cận dưới sắp xếp?

- Cận dưới \(\Omega(n\log n)\) giả định thuật toán chỉ được dùng phép so sánh để tìm thứ tự.
- Counting sort dùng giá trị số nguyên làm chỉ số mảng và truy cập trực tiếp bộ đếm.
- Bài toán được giới hạn vào miền khóa hữu hạn, có thể nhỏ so với số thứ tự đầu vào tùy ý.
- Thuật toán dùng thêm bộ nhớ phụ tỷ lệ với miền khóa.

Mô hình và đặc tả đầu vào đã thay đổi, nên cận dưới so sánh không còn chặn thuật toán này.

## 5. Radix sort và thông tin nằm trong biểu diễn khóa

Radix sort sắp xếp khóa theo từng chữ số hoặc từng nhóm bit. Mỗi lượt dùng một thuật toán ổn định để sắp theo chữ số hiện tại.

Nếu mỗi khóa có \(d\) chữ số trong cơ số \(R\), một cách triển khai bằng counting sort cho mỗi lượt có thời gian:

\[
T(n,d,R)=O(d(n+R))
\]

Khi số lượt \(d\) và miền chữ số \(R\) phù hợp với kích thước đầu vào, thuật toán có thể gần tuyến tính.

Điểm quan trọng là thuật toán khai thác cấu trúc biểu diễn của khóa. Mô hình so sánh coi khóa như các đối tượng chỉ có thể so sánh thứ tự; radix sort đọc trực tiếp các phần chữ số. Vì vậy, kết quả của nó không phủ định cận dưới cho mô hình so sánh.

Khi đánh giá radix sort, vẫn phải tính số bit của khóa, số lượt, kích thước bảng đếm, chi phí truy cập bộ nhớ và yêu cầu ổn định. Nếu khóa dài tùy ý, số lượt không còn là hằng số.

## 6. Ví dụ tìm kiếm: so sánh, địa chỉ trực tiếp và băm

Giả sử cần kiểm tra một khóa \(x\) có thuộc tập \(S\) gồm \(n\) phần tử hay không.

Nếu lưu tập đã sắp xếp trong mảng, tìm kiếm nhị phân cần \(O(\log n)\) phép so sánh. Trong mô hình so sánh, cận \(\Omega(\log n)\) là hợp lý vì mỗi câu trả lời chỉ loại bỏ một phần các vị trí hoặc khoảng chèn có thể.

Nếu khóa là số nguyên thuộc một vũ trụ nhỏ \(\{0,\ldots,U-1\}\), có thể tạo bảng boolean:

    present = array of U false values

    for x in S:
        present[x] = true

    answer = present[target]

Sau khi bảng đã được xây dựng, truy vấn là \(O(1)\). Nhưng chi phí tiền xử lý là \(O(n+U)\) và bộ nhớ là \(O(U)\). Cách này dùng phép lập chỉ mục theo giá trị, không chỉ dùng so sánh.

Một lựa chọn khác là hash set. Với hàm băm và cách xử lý va chạm phù hợp, thêm và tìm kiếm có thời gian \(O(1)\) kỳ vọng trong mô hình thông thường; trường hợp xấu nhất có thể lớn hơn. Đây là cận kỳ vọng dựa trên giả định về băm và phân bố khóa, không phải bảo đảm worst-case \(O(1)\) cho mọi đầu vào.

Bởi vậy, khi nói một cấu trúc tìm kiếm “vượt qua” \(\Omega(\log n)\), cần hỏi cận cũ đếm phép so sánh hay thời gian, bảng đã được tiền xử lý chưa, vũ trụ khóa lớn bao nhiêu và đang dùng cận kỳ vọng hay xấu nhất.

## 7. Đổi phân bố đầu vào: bucket sort

Một cận worst-case và một kết quả kỳ vọng theo phân bố đầu vào là hai phát biểu khác nhau.

Giả sử \(n\) khóa độc lập, phân bố đều trên đoạn \([0,1)\). Bucket sort chia đoạn thành \(n\) bucket, đưa mỗi khóa vào bucket tương ứng rồi sắp xếp riêng từng bucket.

Với phân bố đều, số phần tử kỳ vọng trong mỗi bucket xấp xỉ 1. Tổng chi phí phân phối phần tử là \(O(n)\); tổng số phép so sánh nội bộ trong các bucket có kỳ vọng \(O(n)\). Vì vậy thời gian kỳ vọng là \(O(n)\) với mô hình và cách sắp xếp bucket phù hợp.

Tuy nhiên, nếu mọi phần tử rơi vào cùng một bucket, chi phí có thể tăng đến \(O(n^2)\) khi dùng insertion sort trong bucket đó.

Kết quả kỳ vọng tuyến tính không bác bỏ cận dưới worst-case của sắp xếp bằng so sánh. Nó khai thác giả định đầu vào độc lập và phân bố đều; khi giả định không đúng, bảo đảm có thể biến mất.

## 8. Ngẫu nhiên hóa không tự động xóa cận dưới

Ngẫu nhiên hóa có thể tránh đầu vào xấu được chọn trước cho một thuật toán xác định. Quicksort chọn pivot ngẫu nhiên có số phép so sánh kỳ vọng \(O(n\log n)\), trong khi một cách chọn pivot cố định có thể rơi vào trường hợp xấu \(O(n^2)\).

Nhưng nếu quicksort vẫn chỉ so sánh khóa và phải sắp xếp đúng, nó không vượt qua cận dưới \(\Omega(n\log n)\) của mô hình so sánh. Ngẫu nhiên hóa cải thiện cách phân bố chi phí giữa các lần chạy; nó không làm biến mất lượng thông tin tối thiểu cần để xác định thứ tự.

Khi phân tích thuật toán ngẫu nhiên, cần phân biệt:

- **Worst-case theo đầu vào và lựa chọn ngẫu nhiên:** xét đầu vào khó nhất, rồi tính kỳ vọng theo ngẫu nhiên.
- **Average-case theo đầu vào:** lấy trung bình theo một phân bố đầu vào đã nêu.
- **Worst-case trên cả hai:** xét lựa chọn ngẫu nhiên bất lợi nhất, thường cho bảo đảm mạnh hơn nhưng có thể lỏng.

Một cận dưới cho thuật toán ngẫu nhiên cũng có thể tồn tại. Muốn tuyên bố ngẫu nhiên hóa vượt qua cận cũ, phải chỉ ra cận cũ chỉ áp dụng cho thuật toán xác định hoặc cho một loại bảo đảm khác.

## 9. Đổi yêu cầu đầu ra cũng đổi bài toán

Cận dưới của một bài toán không tự động áp dụng cho bài toán gần giống nó.

Sắp xếp yêu cầu xuất toàn bộ \(n\) phần tử theo thứ tự. Bài toán chọn phần tử nhỏ thứ \(k\) chỉ yêu cầu xác định một phần tử có hạng \(k\). Chọn phần tử thứ \(k\) có thể giải trong \(O(n)\) thời gian worst-case bằng thuật toán chọn tuyến tính; điều này không mâu thuẫn với cận \(\Omega(n\log n)\) của sắp xếp vì đầu ra chứa ít thông tin hơn.

Tương tự, một thuật toán xấp xỉ có thể trả lời gần đúng với sai số cho phép, trong khi thuật toán chính xác phải trả lời tuyệt đối đúng. Cận dưới cho bài toán chính xác có thể không áp dụng cho bài toán xấp xỉ.

Khi thay đổi đặc tả, cần ghi rõ:

- Kết quả có phải chính xác tuyệt đối không?
- Sai số tối đa được phép là bao nhiêu?
- Có được phép trả lời với xác suất sai nhỏ không?
- Cần xuất toàn bộ cấu trúc hay chỉ một giá trị tóm tắt?
- Có yêu cầu xử lý mọi đầu vào hợp lệ không?

## 10. Tính chi phí tiền xử lý và số truy vấn

Một cấu trúc dữ liệu có thể trả lời truy vấn rất nhanh sau khi đã được xây dựng. Nếu bỏ qua tiền xử lý, so sánh hai phương án sẽ không công bằng.

Giả sử có \(n\) khóa và \(q\) truy vấn:

- Sắp xếp một lần rồi dùng tìm kiếm nhị phân: \(O(n\log n+q\log n)\).
- Xây hash set rồi tìm theo kỳ vọng: \(O(n+q)\) kỳ vọng trong mô hình băm phù hợp.
- Tìm tuyến tính trực tiếp cho từng truy vấn: \(O(qn)\).

Nếu chỉ có một truy vấn, tiền xử lý có thể không đáng giá. Nếu có nhiều truy vấn trên tập dữ liệu ít thay đổi, chi phí xây dựng có thể được phân bổ trên nhiều truy vấn.

Một cận dưới cho truy vấn riêng lẻ trong mô hình so sánh không nhất thiết là cận dưới cho toàn bộ hệ thống có tiền xử lý và nhiều truy vấn. Cần xác định chi phí nào được tính một lần, chi phí nào lặp lại và cấu trúc có được giữ giữa các truy vấn hay không.

## 11. Đổi mô hình RAM sang mô hình bit

Trong word-RAM, một từ máy có \(w\) bit và các phép toán trên một từ được giả định có chi phí \(O(1)\). Nếu khóa vừa trong một từ, so sánh hoặc truy cập chỉ số có thể được tính là một thao tác.

Trong mô hình bit, chi phí phụ thuộc số bit của dữ liệu. So sánh hai số nguyên \(b\)-bit có thể cần \(O(b)\) thao tác bit trong trường hợp xấu nhất; cộng hai số \(b\)-bit cũng không mặc nhiên là \(O(1)\).

Vì vậy, một thuật toán có \(O(n\log n)\) phép toán word-RAM có thể cần thêm hệ số phụ thuộc độ dài khóa khi đo theo bit. Ngược lại, một thuật toán dùng phép toán trên từ máy có thể tận dụng nhiều bit cùng lúc mà mô hình so sánh trừu tượng không biểu diễn.

Khi đổi mô hình, phải tính cả độ dài biểu diễn đầu vào. Nếu \(n\) số nguyên mỗi số có \(b\) bit, kích thước đầu vào theo bit là \(\Theta(nb)\), không chỉ là \(n\).

## 12. Đổi mô hình tuần tự sang mô hình song song

Cận dưới thời gian tuần tự không đồng nghĩa với cận dưới thời gian thực thi song song. Với \(P\) bộ xử lý, nếu thuật toán có tổng công việc \(W\) và đường găng (span) \(S\), thời gian chạy song song bị chặn dưới bởi:

\[
T_P\geq \max\left(\frac WP,S\right)
\]

Một thuật toán có công việc \(\Theta(n\log n)\) vẫn có thể giảm thời gian thực hiện bằng cách phân chia công việc cho nhiều bộ xử lý. Tuy nhiên, tổng công việc không tự giảm; còn có chi phí đồng bộ, truyền dữ liệu và lập lịch.

Do đó, khi so sánh với một cận dưới cũ, cần xác định cận đó nói về tổng số phép toán hay thời gian trôi qua. Đổi từ tuần tự sang song song có thể vượt qua một cận về thời gian tuần tự, nhưng không nhất thiết vượt qua cận về tổng công việc.

## 13. Đổi mô hình RAM sang mô hình I/O

Khi dữ liệu lớn hơn bộ nhớ chính, thời gian đọc và ghi khối dữ liệu có thể quan trọng hơn số phép toán CPU. Mô hình I/O thường dùng:

- \(N\): số phần tử dữ liệu.
- \(B\): số phần tử trong một khối truyền.
- \(M\): dung lượng bộ nhớ chính tính theo phần tử.

Một thuật toán quét tuần tự có thể đọc \(N\) phần tử trong khoảng \(O(N/B)\) lần truyền khối, thay vì tính mỗi lần đọc phần tử là một thao tác độc lập. Ngược lại, truy cập ngẫu nhiên nhiều lần có thể gây nhiều I/O hơn dù số phép toán RAM nhỏ.

Trong mô hình I/O, sắp xếp ngoài bộ nhớ theo so sánh có cận dưới chuẩn:

\[
\Omega\left(\frac NB\log_{M/B}\frac NB\right)
\]

dưới các giả định chuẩn của mô hình ngoài bộ nhớ. Đây là cận theo số lần truyền khối, không phải cận số phép so sánh CPU. Một thuật toán tối ưu I/O có thể giảm số lần đọc đĩa mà vẫn thực hiện nhiều phép toán trong RAM.

## 14. Bảng tổng hợp các cách đổi giả định

| Cận dưới cũ | Giả định của cận | Thay đổi có thể làm thuật toán nhanh hơn | Chi phí hoặc giới hạn mới |
|---|---|---|---|
| Sắp xếp \(\Omega(n\log n)\) | Chỉ so sánh khóa, worst-case | Counting sort trên khóa nguyên miền nhỏ | Bộ nhớ \(O(n+K)\), phụ thuộc miền khóa |
| Tìm kiếm \(\Omega(\log n)\) | Chỉ so sánh trong mảng đã sắp xếp | Direct addressing hoặc hash set | Vũ trụ khóa, bộ nhớ, kỳ vọng băm |
| Sắp xếp worst-case \(\Omega(n\log n)\) | Mọi hoán vị đều có thể xảy ra | Bucket sort dưới phân bố đều | Chỉ kỳ vọng tuyến tính; worst-case vẫn có thể \(O(n^2)\) |
| Thời gian tuần tự | Một bộ xử lý | Chạy song song trên \(P\) bộ xử lý | Tổng work, span, đồng bộ và truyền dữ liệu |
| Số thao tác RAM | Truy cập bộ nhớ chính được tính đồng đều | Tổ chức truy cập theo khối | Phải tính số I/O và kích thước khối |
| Bài toán chính xác | Phải trả đáp án chính xác | Thuật toán xấp xỉ hoặc sketch | Có sai số hoặc xác suất lỗi được cho phép |

Bảng cho thấy một kết quả nhanh hơn thường đi kèm một giả định mới, một thước đo mới hoặc một khoản chi phí khác. Cần kiểm tra toàn bộ điều kiện trước khi kết luận thuật toán mới thực sự tốt hơn.

## 15. Những lỗi thường gặp khi đọc cận dưới

**Xem cận dưới là giới hạn cho mọi mô hình.** Cận so sánh không tự động áp dụng cho thuật toán dùng phép toán số học, bảng tra hoặc truy cập theo chữ số.

**Bỏ qua miền giá trị.** Thuật toán tuyến tính trên khóa nguyên miền nhỏ có thể không khả thi khi miền khóa quá lớn.

**So sánh worst-case với expected.** Một kết quả kỳ vọng nhanh hơn không bác bỏ cận worst-case.

**Bỏ qua chi phí tiền xử lý.** Truy vấn \(O(1)\) sau khi xây bảng có thể cần chi phí xây dựng và bộ nhớ đáng kể.

**Đổi đơn vị chi phí giữa chừng.** Số phép so sánh, số phép toán bit, số lần I/O và thời gian song song là các thước đo khác nhau.

**Bỏ qua bộ nhớ phụ.** Một thuật toán nhanh hơn có thể cần bảng kích thước \(K\), chỉ mục lớn hoặc nhiều bản ghi trung gian.

**Nhầm bài toán với yêu cầu đầu ra.** Cận của sắp xếp không phải cận của chọn phần tử thứ \(k\); cận của đáp án chính xác không tự động áp dụng cho đáp án xấp xỉ.

**Cho rằng ngẫu nhiên hóa luôn đánh bại worst-case.** Random pivot cải thiện kỳ vọng nhưng không xóa cận dưới của mô hình so sánh.

## 16. Quy trình đánh giá một tuyên bố vượt cận dưới

Khi gặp một thuật toán được cho là nhanh hơn cận dưới quen thuộc, hãy kiểm tra theo trình tự:

1. **Viết chính xác cận cũ.** Cận nói về bài toán nào, kích thước nào và loại bảo đảm nào?
2. **Xác định mô hình cũ.** Những phép toán nào được phép và những phép toán nào bị cấm?
3. **So sánh đặc tả đầu vào.** Thuật toán mới có giả định miền giá trị nhỏ, dữ liệu đã sắp xếp hoặc phân bố cụ thể không?
4. **So sánh đầu ra.** Thuật toán mới có trả kết quả chính xác và đầy đủ như bài toán cũ không?
5. **So sánh thước đo.** Cả hai đang đếm phép so sánh, thời gian, bit, I/O hay thời gian song song?
6. **Tính đủ tiền xử lý.** Cộng chi phí xây cấu trúc, lập bảng, xáo trộn hoặc đọc dữ liệu ban đầu.
7. **Tính bộ nhớ và tài nguyên.** Ghi rõ không gian phụ, số bộ xử lý, dung lượng RAM và kích thước từ máy.
8. **Nêu loại bảo đảm.** Phân biệt worst-case, average-case, expected và amortized.
9. **Kiểm tra trường hợp bất lợi.** Xem thuật toán mới có suy giảm khi giả định đầu vào hoặc bộ sinh ngẫu nhiên không đúng không.
10. **Viết lại kết luận có điều kiện.** Nêu rõ thuật toán nhanh hơn trong mô hình và phạm vi đầu vào nào.

## 17. Bài tập tự luyện

1. Phát biểu cận dưới \(\Omega(n\log n)\) của sắp xếp bằng so sánh. Giả định nào tạo ra cây quyết định có ít nhất \(n!\) lá?
2. Counting sort có thể chạy \(O(n)\) khi nào? Vì sao kết quả đó không mâu thuẫn với cận dưới của comparison sort?
3. Một bảng direct addressing cho truy vấn \(O(1)\). Hãy tính chi phí tiền xử lý và bộ nhớ theo kích thước vũ trụ khóa \(U\).
4. Bucket sort chạy kỳ vọng tuyến tính dưới giả định nào? Hãy mô tả một đầu vào làm nó suy giảm về bậc hai.
5. Vì sao chọn pivot ngẫu nhiên không giúp quicksort vượt cận dưới so sánh \(\Omega(n\log n)\)?
6. Một thuật toán chọn phần tử nhỏ thứ \(k\) chạy \(O(n)\). Vì sao điều này không bác bỏ cận dưới sắp xếp?
7. Một phép toán word-RAM được tính \(O(1)\). Trong mô hình bit, cần biết thêm thông tin nào để tính chi phí?
8. Nếu tăng số bộ xử lý từ 1 lên \(P\), cận nào liên quan đến tổng work và cận nào liên quan đến thời gian song song?
9. Vì sao một thuật toán ít phép toán RAM vẫn có thể chậm khi chạy trên dữ liệu ngoài bộ nhớ?
10. Khi một bài báo tuyên bố vượt qua cận dưới cũ, hãy lập danh sách các giả định cần kiểm tra trước khi chấp nhận tuyên bố đó.

Cận dưới mô tả giới hạn của một bài toán trong một mô hình và một thước đo cụ thể. Khi đổi phép toán được phép, miền giá trị, phân bố đầu vào, đặc tả đầu ra, số bộ xử lý hoặc đơn vị chi phí, thuật toán có thể nhanh hơn mà không mâu thuẫn với chứng minh cũ. Để đánh giá đúng một cải tiến, cần nêu rõ điều kiện mới và tính cả những tài nguyên mà mô hình cũ chưa đo.
