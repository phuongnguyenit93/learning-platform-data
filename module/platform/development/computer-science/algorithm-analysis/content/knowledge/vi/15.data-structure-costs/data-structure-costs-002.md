# Chi phí thao tác khi đã biết vị trí khác với phải tìm vị trí

Khi phân tích một thao tác trên cấu trúc dữ liệu, cần hỏi rõ chương trình đã biết vị trí của phần tử hay chưa. Đọc phần tử tại một chỉ số mảng đã có thường mất thời gian hằng số. Nhưng nếu chỉ biết giá trị cần tìm và phải duyệt để xác định vị trí, chi phí có thể tăng tuyến tính theo số phần tử. Tương tự, chèn một nút vào danh sách liên kết sau khi đã có tham chiếu đến nút trước có thể rất rẻ, trong khi tìm nút trước đó có thể phải duyệt gần như toàn bộ danh sách.

Vì vậy, phát biểu “chèn vào danh sách liên kết là \(O(1)\)” hoặc “truy cập mảng là \(O(1)\)” thường chưa đủ thông tin. Cần mô tả đầu vào của thao tác: đã có chỉ số, con trỏ, iterator, khóa, hay chỉ có giá trị cần tìm? Chi phí tìm vị trí và chi phí thay đổi cấu trúc là hai thành phần riêng, và tổng thời gian phải tính cả hai.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta dùng mô hình chi phí để đánh giá thuật toán theo quy mô đầu vào, bao gồm số phép toán, bộ nhớ, cấp phát và I/O. Bài học này phân biệt chi phí định vị với chi phí thao tác tại vị trí đã biết, so sánh mảng, danh sách liên kết, bảng băm và cây tìm kiếm, đồng thời chỉ ra các trường hợp iterator hoặc tham chiếu bị vô hiệu hóa, chi phí khấu hao và ảnh hưởng của cache.

## 1. Hai câu hỏi khác nhau trong một thao tác

Giả sử cần xóa một phần tử khỏi tập dữ liệu có \(n\) phần tử. Có thể tách công việc thành:

1. **Định vị:** tìm phần tử hoặc vị trí cần tác động.
2. **Thực hiện:** xóa phần tử khi đã có đủ thông tin về vị trí.

Ta có mô hình:

\[
T_{\mathrm{total}}(n)
=T_{\mathrm{locate}}(n)+T_{\mathrm{operate}}(n).
\]

Nếu vị trí đã được cung cấp, thành phần định vị có thể bằng 0 hoặc chỉ là chi phí xử lý một handle. Nếu chỉ biết khóa hoặc giá trị, thuật toán phải tìm vị trí bằng cách duyệt, tìm kiếm nhị phân, tra bảng băm hoặc đi qua cây.

Ví dụ:

- Mảng: đọc phần tử tại chỉ số \(i\) đã biết là \(O(1)\); tìm phần tử có giá trị \(x\) trong mảng chưa sắp xếp thường là \(O(n)\).
- Danh sách liên kết đơn: xóa nút sau nút \(p\) đã biết có thể là \(O(1)\); tìm nút có giá trị \(x\) thường là \(O(n)\).
- Cây tìm kiếm cân bằng: tìm khóa \(x\) thường là \(O(\log n)\); khi đã có tham chiếu đến một nút, đọc trường dữ liệu của nút đó là \(O(1)\).

Một API có thể gộp hai phần vào một lời gọi. Khi phân tích, ta vẫn nên tách chúng để hiểu chi phí thực sự.

## 2. “Biết vị trí” nghĩa là biết điều gì?

Vị trí có thể được biểu diễn theo nhiều cách:

- **Chỉ số:** vị trí số nguyên trong mảng hoặc vector.
- **Con trỏ/tham chiếu:** handle trỏ trực tiếp đến một nút hoặc đối tượng.
- **Iterator:** đối tượng đại diện cho vị trí trong một cấu trúc dữ liệu.
- **Khóa:** giá trị dùng để tìm phần tử trong bảng băm hoặc cây tìm kiếm.
- **Vị trí tương đối:** chẳng hạn biết nút đứng trước, nút đứng sau hoặc biết đoạn cần thao tác.

Không phải mọi dạng thông tin đều tương đương. Biết khóa không có nghĩa là đã biết địa chỉ phần tử. Biết iterator cũng không đảm bảo iterator còn hợp lệ sau khi cấu trúc bị sửa đổi. Biết chỉ số không có nghĩa thao tác chèn tại chỉ số đó là hằng số, vì các phần tử phía sau có thể phải dịch chuyển.

Trước khi gán độ phức tạp, hãy viết rõ tiền điều kiện của thao tác. Ví dụ:

- “Xóa phần tử tại chỉ số \(i\) của mảng động”.
- “Xóa nút \(p\) trong danh sách liên kết đôi khi đã có tham chiếu trực tiếp đến \(p\)”.
- “Xóa phần tử có khóa \(k\) khỏi cây tìm kiếm cân bằng”.
- “Chèn phần tử mới sau nút \(p\) đã biết trong danh sách liên kết đơn”.

Các mô tả này dẫn đến những phân tích khác nhau.

## 3. Mảng: truy cập theo chỉ số và tìm kiếm theo giá trị

Mảng lưu các phần tử trong một vùng nhớ liên tiếp. Với phần tử có kích thước cố định \(w\), địa chỉ phần tử thứ \(i\) có thể được tính từ địa chỉ đầu:

\[
\operatorname{addr}(A[i])=\operatorname{base}(A)+i\cdot w.
\]

Vì phép tính địa chỉ cần số phép toán hằng số, truy cập phần tử tại chỉ số đã biết là \(O(1)\).

~~~text
value = A[i]       // i đã biết
~~~

Nhưng nếu chỉ biết giá trị \(x\) và cần tìm chỉ số đầu tiên có \(A[i]=x\) trong mảng chưa sắp xếp, ta thường phải kiểm tra lần lượt:

~~~text
find(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Trường hợp xấu nhất phải kiểm tra \(n\) phần tử, nên thời gian là \(O(n)\). Nếu phần tử có thể không tồn tại, thuật toán vẫn phải quét hết mảng để kết luận không tìm thấy.

Hai thao tác đều dùng mảng, nhưng có độ phức tạp khác nhau vì thông tin đầu vào khác nhau.

## 4. Tìm kiếm nhị phân: vị trí chưa biết nhưng dữ liệu có thứ tự

Nếu mảng đã được sắp xếp theo khóa và có thể truy cập ngẫu nhiên, ta có thể tìm kiếm nhị phân:

~~~text
binarySearch(A, x):
    low = 0
    high = n - 1
    while low <= high:
        mid = floor((low + high) / 2)
        if A[mid] == x:
            return mid
        if A[mid] < x:
            low = mid + 1
        else:
            high = mid - 1
    return NOT_FOUND
~~~

Mỗi bước loại bỏ khoảng một nửa phần tử còn có thể chứa khóa. Số bước là \(O(\log n)\). Phép truy cập \(A[mid]\) là \(O(1)\) vì mảng hỗ trợ truy cập theo chỉ số.

Nếu cần chèn một phần tử vào đúng vị trí để giữ mảng có thứ tự, tìm vị trí có thể mất \(O(\log n)\), nhưng dịch chuyển các phần tử để mở chỗ vẫn có thể mất \(O(n)\). Tổng chi phí là:

\[
O(\log n)+O(n)=O(n).
\]

Tìm vị trí nhanh không đồng nghĩa thay đổi cấu trúc nhanh.

## 5. Mảng động: đã biết chỉ số vẫn có thể phải dịch chuyển

Trong mảng động, truy cập theo chỉ số thường là \(O(1)\) như mảng cố định. Tuy nhiên, chèn hoặc xóa ở giữa đòi hỏi bảo toàn thứ tự các phần tử:

- Chèn tại chỉ số \(i\): dịch các phần tử từ \(i\) trở đi sang phải.
- Xóa tại chỉ số \(i\): dịch các phần tử phía sau sang trái.

Trong trường hợp xấu nhất, số phần tử phải dịch là \(n-1\), nên thao tác chèn hoặc xóa tại một vị trí đã biết có chi phí \(O(n)\).

~~~text
removeAt(A, i):
    for j = i to n - 2:
        A[j] = A[j + 1]
    n = n - 1
~~~

Nếu chỉ cần xóa mà không cần giữ thứ tự, có thể thay phần tử ở vị trí \(i\) bằng phần tử cuối rồi giảm kích thước. Khi đó xóa tại chỉ số đã biết có thể là \(O(1)\), với điều kiện phần tử cuối có thể chuyển vào vị trí đó và thứ tự không phải là một phần của hợp đồng.

Như vậy, ngay cả khi vị trí đã biết, chi phí còn phụ thuộc yêu cầu duy trì bất biến của cấu trúc dữ liệu.

## 6. Danh sách liên kết đơn: thao tác tại nút đã biết

Danh sách liên kết đơn gồm các nút; mỗi nút chứa dữ liệu và tham chiếu đến nút kế tiếp. Để đến nút ở vị trí thứ \(i\), thường phải bắt đầu từ đầu danh sách và đi qua \(i\) liên kết.

~~~text
nodeAt(head, i):
    current = head
    repeat i times:
        current = current.next
    return current
~~~

Do đó, truy cập theo vị trí số nguyên \(i\) là \(O(n)\) trong trường hợp xấu nhất. Danh sách liên kết đơn không hỗ trợ truy cập ngẫu nhiên như mảng.

Nhưng nếu đã có tham chiếu trực tiếp đến nút \(p\), việc đọc dữ liệu tại nút đó là \(O(1)\). Nếu muốn chèn nút mới ngay sau \(p\):

~~~text
insertAfter(p, newNode):
    newNode.next = p.next
    p.next = newNode
~~~

Chỉ cần cập nhật một số liên kết, nên thao tác là \(O(1)\), giả sử cấp phát nút mới có chi phí hằng số theo mô hình.

Nếu chỉ biết giá trị cần tìm, ta phải duyệt danh sách để lấy tham chiếu \(p\), thường mất \(O(n)\). Tổng tìm rồi chèn là \(O(n)+O(1)=O(n)\).

## 7. Xóa trong danh sách liên kết đơn cần biết nút trước

Trong danh sách liên kết đơn, mỗi nút chỉ trỏ đến nút tiếp theo. Để xóa nút \(q\), cần thay liên kết của nút trước \(p\) để bỏ qua \(q\):

~~~text
removeAfter(p):
    q = p.next
    if q is not null:
        p.next = q.next
        release(q)
~~~

Nếu đã có tham chiếu đến nút trước \(p\), thao tác nối lại liên kết là \(O(1)\).

Nếu chỉ có tham chiếu đến nút \(q\) cần xóa mà không có nút trước, danh sách liên kết đơn nói chung không thể xóa \(q\) bằng cách cập nhật liên kết trước nó vì không có con trỏ ngược. Một kỹ thuật sao chép dữ liệu từ nút kế tiếp rồi bỏ nút kế tiếp có thể áp dụng trong một số điều kiện, nhưng không dùng được với nút cuối, có thể phá vỡ danh tính đối tượng và không phù hợp nếu dữ liệu bất biến hoặc có tham chiếu bên ngoài. Không nên xem đó là phép xóa tổng quát.

Nếu chỉ biết khóa của \(q\), ta phải tìm cả nút và nút trước nó trong một lần duyệt. Chi phí định vị \(O(n)\), sau đó cập nhật liên kết \(O(1)\), tổng là \(O(n)\).

## 8. Danh sách liên kết đôi: tham chiếu trực tiếp hữu ích hơn

Danh sách liên kết đôi lưu cả liên kết trước và sau. Mỗi nút có thể được nối lại từ hai phía:

~~~text
removeNode(p):
    if p.prev is not null:
        p.prev.next = p.next
    else:
        head = p.next

    if p.next is not null:
        p.next.prev = p.prev
    else:
        tail = p.prev
~~~

Nếu đã có tham chiếu trực tiếp đến nút \(p\), có thể xóa nó trong \(O(1)\), vì nút chứa đủ thông tin về hai nút lân cận.

Nếu chỉ biết chỉ số hoặc khóa, vẫn cần tìm nút trước khi xóa. Duyệt danh sách tốn \(O(n)\). Biết tham chiếu đến nút giúp loại bỏ chi phí tìm kiếm, nhưng không biến thao tác tìm theo khóa thành hằng số.

Danh sách liên kết đôi dùng thêm một liên kết cho mỗi nút, tức thêm \(O(n)\) bộ nhớ tổng thể so với danh sách liên kết đơn. Đổi lại, nó hỗ trợ xóa và chèn tại nút đã biết thuận tiện hơn.

## 9. Chèn đầu, chèn cuối và chèn giữa

Chi phí danh sách liên kết phụ thuộc vị trí đã có và thông tin cấu trúc được lưu:

| Thao tác | Thông tin vị trí có sẵn | Chi phí cập nhật điển hình |
|---|---|---:|
| Chèn đầu danh sách đơn | Biết head | \(O(1)\) |
| Chèn sau nút \(p\) trong danh sách đơn | Có tham chiếu \(p\) | \(O(1)\) |
| Chèn cuối danh sách đơn | Có tail | \(O(1)\) |
| Chèn cuối danh sách đơn | Chỉ có head, không có tail | \(O(n)\) để tìm cuối |
| Chèn trước nút \(q\) trong danh sách đơn | Chỉ có tham chiếu \(q\) | \(O(n)\) để tìm nút trước |
| Chèn hoặc xóa nút trong danh sách đôi | Có tham chiếu trực tiếp nút | \(O(1)\) |
| Chèn theo khóa có thứ tự | Chỉ có khóa mới | Thường \(O(n)\) để tìm vị trí trong danh sách |

Các chi phí trong bảng giả định cấp phát hoặc giải phóng một nút có chi phí hằng số. Nếu thao tác cần tìm theo khóa, phải cộng chi phí duyệt hoặc tìm kiếm.

## 10. Cây tìm kiếm: biết khóa và biết nút là hai tình huống

Trong cây tìm kiếm nhị phân, các khóa ở cây con trái nhỏ hơn khóa tại nút, còn các khóa ở cây con phải lớn hơn theo quy ước của cấu trúc.

Nếu chỉ biết khóa \(k\), thuật toán phải đi từ gốc, so sánh khóa và chọn nhánh. Với cây cân bằng, chiều cao là \(O(\log n)\), nên tìm kiếm, chèn hoặc xóa theo khóa thường có thời gian \(O(\log n)\).

Nếu cây không cân bằng, chiều cao có thể là \(O(n)\), khiến các thao tác đó suy giảm thành \(O(n)\).

Nếu đã có tham chiếu trực tiếp đến một nút, đọc hoặc cập nhật trường dữ liệu của nút là \(O(1)\). Nhưng xóa nút khỏi cây vẫn có thể cần xử lý con, tìm nút kế tiếp hoặc tiền nhiệm, nối lại các nhánh và cân bằng lại cây. Trong cây cân bằng, phần cập nhật cấu trúc sau khi biết nút thường vẫn có thể tốn \(O(\log n)\) trong trường hợp xấu nhất.

Do đó, biết nút có thể loại bỏ bước tìm kiếm theo khóa, nhưng không nhất thiết làm mọi thao tác cấu trúc trên cây thành \(O(1)\).

## 11. Bảng băm: có khóa vẫn phải tính vị trí trong bảng

Với bảng băm, chương trình nhận khóa \(k\), tính hàm băm \(h(k)\) để xác định vị trí hoặc nhóm chứa phần tử. Sau đó phải xử lý va chạm và xác minh khóa.

Tra cứu bảng băm thường có thời gian kỳ vọng \(O(1)\) khi hàm băm phân bố tốt và hệ số tải được kiểm soát. Tuy nhiên, trong trường hợp xấu nhất nhiều khóa có thể va chạm vào cùng một vùng, khiến tra cứu tốn \(O(n)\).

Biết khóa không giống biết trực tiếp ô chứa phần tử. Khóa chỉ giúp tính vị trí băm; va chạm có thể khiến một vị trí chứa nhiều ứng viên.

Nếu đã có iterator hoặc tham chiếu hợp lệ đến phần tử trong một cấu trúc băm, đọc dữ liệu qua handle thường là \(O(1)\). Nhưng chèn hoặc xóa vẫn có thể cần cập nhật bucket, danh sách va chạm, bộ đếm và đôi khi tái băm toàn bộ bảng.

## 12. Tổng chi phí của “tìm rồi thao tác”

Một số ví dụ tổng hợp:

| Cấu trúc | Tìm vị trí theo khóa | Cập nhật khi vị trí đã biết | Tổng tìm rồi cập nhật |
|---|---:|---:|---:|
| Mảng chưa sắp xếp, xóa giữ thứ tự | \(O(n)\) | \(O(n)\) dịch phần tử | \(O(n)\) |
| Mảng đã sắp xếp, chèn giữ thứ tự | \(O(\log n)\) | \(O(n)\) dịch phần tử | \(O(n)\) |
| Danh sách đơn, chèn sau nút | \(O(n)\) | \(O(1)\) nếu có nút trước | \(O(n)\) |
| Danh sách đôi, xóa nút | \(O(n)\) nếu tìm theo khóa | \(O(1)\) nếu có nút | \(O(n)\) |
| Cây tìm kiếm cân bằng, xóa theo khóa | \(O(\log n)\) | Cập nhật và cân bằng có thể \(O(\log n)\) | \(O(\log n)\) |
| Bảng băm, cập nhật theo khóa | Kỳ vọng \(O(1)\), xấu nhất \(O(n)\) | Thường kỳ vọng \(O(1)\), có thể tái băm | Kỳ vọng \(O(1)\), xấu nhất \(O(n)\) |

Các con số là mô hình điển hình, không phải cam kết cho mọi thư viện. Ví dụ, một mảng có thể dùng chỉ mục phụ để tìm theo khóa nhanh hơn; một danh sách có thể lưu thêm bảng băm từ khóa đến nút. Khi có chỉ mục phụ, cần tính cả chi phí xây dựng, cập nhật và bộ nhớ của chỉ mục đó.

## 13. Chỉ mục phụ thay đổi bài toán định vị

Nếu ứng dụng thường xuyên tìm phần tử theo một thuộc tính, ta có thể duy trì chỉ mục phụ:

- Bảng băm ánh xạ khóa sang tham chiếu nút.
- Cây cân bằng ánh xạ khóa sang vị trí hoặc iterator.
- Mảng chỉ mục đã sắp xếp để tìm kiếm nhị phân.
- Bảng tra cứu trực tiếp nếu miền khóa nhỏ và dày.

Ví dụ, một danh sách liên kết đôi hỗ trợ chèn và xóa tại nút đã biết trong \(O(1)\). Nếu thêm bảng băm từ ID sang tham chiếu nút, tìm nút theo ID có thời gian kỳ vọng \(O(1)\), rồi xóa nút trong \(O(1)\). Tổng kỳ vọng vẫn \(O(1)\), với điều kiện bảng băm được duy trì chính xác.

Nhưng chỉ mục phụ có chi phí:

- Thêm \(O(n)\) bộ nhớ để lưu các mục chỉ mục.
- Khi chèn, xóa hoặc đổi khóa, phải cập nhật cả cấu trúc chính và chỉ mục.
- Nếu cập nhật không nguyên tử hoặc thất bại giữa chừng, hai cấu trúc có thể không nhất quán.
- Nếu khóa không duy nhất, chỉ mục phải lưu nhiều vị trí cho cùng một khóa.

Tối ưu thao tác truy vấn thường đánh đổi bằng chi phí cập nhật và bộ nhớ. Phân tích phải tính toàn bộ vòng đời dữ liệu.

## 14. Iterator và tham chiếu có thể bị vô hiệu hóa

Một tham chiếu trực tiếp chỉ giúp thao tác rẻ nếu nó còn hợp lệ và vẫn trỏ đến phần tử dự định.

Ví dụ:

- Mảng động có thể cấp phát lại vùng nhớ khi vượt sức chứa; con trỏ và iterator cũ có thể không còn hợp lệ.
- Chèn hoặc xóa trong vector có thể làm dịch chuyển các phần tử; iterator tại hoặc sau vị trí thay đổi có thể bị vô hiệu hóa theo quy tắc của thư viện.
- Danh sách liên kết thường giữ địa chỉ các nút khác ổn định khi chèn một nút, nhưng xóa một nút làm tham chiếu đến chính nút đó mất hiệu lực.
- Cây và bảng băm có quy tắc riêng về iterator khi tái cân bằng hoặc tái băm; cần xem hợp đồng API cụ thể.

Nếu cần dùng một iterator sau thao tác thay đổi cấu trúc, phải kiểm tra quy tắc hiệu lực của iterator. Việc lưu một con trỏ cũ rồi giả định thao tác tiếp theo là \(O(1)\) có thể dẫn đến truy cập bộ nhớ không hợp lệ hoặc sai đối tượng.

## 15. Chi phí khấu hao của thao tác cập nhật

Một thao tác đơn lẻ đôi khi có chi phí lớn hơn hằng số, nhưng chuỗi nhiều thao tác có chi phí trung bình khấu hao nhỏ.

Ví dụ, thêm phần tử vào cuối mảng động:

- Nếu còn chỗ, ghi phần tử mới tốn \(O(1)\).
- Nếu hết chỗ, cấp phát vùng lớn hơn và sao chép \(n\) phần tử có thể tốn \(O(n)\).

Nếu sức chứa tăng theo cấp số nhân, tổng số phần tử phải sao chép qua \(m\) lần thêm là:

\[
1+2+4+\cdots+2^k=O(2^k).
\]

Với \(m=\Theta(2^k)\) phần tử đã thêm, tổng chi phí là \(O(m)\), nên chi phí khấu hao mỗi lần thêm là \(O(1)\).

Điều này không có nghĩa mọi lần thêm đều chắc chắn là \(O(1)\). Một lần thêm kích hoạt mở rộng vẫn có thể là \(O(n)\); kết quả khấu hao nói về tổng chi phí của một chuỗi thao tác.

Tương tự, nếu một thao tác định vị cần quét danh sách, chi phí quét không biến mất chỉ vì thao tác cập nhật tại nút là \(O(1)\). Cần phân biệt chi phí định vị, chi phí cập nhật và chi phí khấu hao của các thao tác lặp lại.

## 16. Bộ nhớ và tính cục bộ của dữ liệu

Hai cấu trúc có cùng bậc thời gian trong mô hình phép toán có thể có thời gian thực khác nhau do cách bố trí bộ nhớ:

- Mảng lưu liên tiếp, nên duyệt tuần tự thường tận dụng cache và tiền nạp dữ liệu tốt.
- Danh sách liên kết có các nút phân tán, mỗi bước duyệt phụ thuộc vào con trỏ tiếp theo; truy cập có thể gây nhiều cache miss.
- Cây tìm kiếm cần đi theo nhánh dựa trên so sánh; các nút có thể nằm rải rác trong bộ nhớ.
- Bảng băm có thể có truy cập trung bình nhanh nhưng hiệu năng phụ thuộc hàm băm, hệ số tải và bố trí bucket.

Nếu phân tích ở mức RAM đơn giản, ta thường tính một lần truy cập bộ nhớ là \(O(1)\). Trong mô hình cache hoặc I/O, cần phân biệt truy cập liên tiếp với truy cập ngẫu nhiên và tính số khối dữ liệu được chuyển.

Vì thế, một thuật toán duyệt mảng \(O(n)\) có thể nhanh hơn một thuật toán duyệt danh sách \(O(n)\) với cùng số phần tử, dù cả hai cùng bậc tiệm cận. Đây là khác biệt về hằng số và mô hình bộ nhớ, không phải mâu thuẫn với ký pháp \(O(n)\).

## 17. Chi phí theo vị trí: đầu, giữa và cuối

Vị trí cụ thể cũng ảnh hưởng số phần tử phải di chuyển hoặc số liên kết phải cập nhật.

Với mảng:

- Chèn cuối khi còn dung lượng: \(O(1)\) cho một thao tác.
- Chèn đầu: \(O(n)\) vì phải dịch toàn bộ phần tử.
- Xóa cuối: \(O(1)\) nếu chỉ giảm kích thước.
- Xóa đầu: \(O(n)\) nếu phải dịch các phần tử còn lại.

Với danh sách liên kết đơn:

- Chèn đầu: \(O(1)\).
- Xóa đầu: \(O(1)\).
- Chèn cuối: \(O(1)\) nếu có con trỏ tail, nếu không có thể là \(O(n)\).
- Xóa cuối: thường \(O(n)\), vì cần tìm nút đứng trước tail.

Với danh sách liên kết đôi có head và tail:

- Chèn hoặc xóa ở đầu và cuối có thể \(O(1)\).
- Chèn hoặc xóa tại một nút bất kỳ có thể \(O(1)\) nếu đã có tham chiếu hợp lệ đến nút.
- Tìm nút theo chỉ số hoặc khóa vẫn thường là \(O(n)\).

Do đó, cần nêu cả cấu trúc lẫn vị trí và thông tin có sẵn.

## 18. Ví dụ tổng hợp: xóa một bản ghi theo mã

Giả sử hệ thống lưu \(n\) bản ghi có mã duy nhất và cần xóa bản ghi có mã \(x\).

**Phương án A: mảng chưa sắp xếp**

1. Duyệt mảng để tìm mã \(x\): \(O(n)\).
2. Nếu cần giữ thứ tự, dịch các phần tử phía sau: \(O(n)\).
3. Tổng thời gian: \(O(n)\).

Nếu không cần giữ thứ tự, có thể thay bản ghi tìm được bằng bản ghi cuối: bước cập nhật \(O(1)\), nhưng tìm kiếm vẫn \(O(n)\).

**Phương án B: danh sách liên kết đôi**

1. Duyệt danh sách để tìm mã \(x\): \(O(n)\).
2. Khi có tham chiếu đến nút, nối lại hai liên kết lân cận: \(O(1)\).
3. Tổng thời gian: \(O(n)\).

Nếu hệ thống duy trì bảng băm từ mã sang tham chiếu nút, bước tìm có thể kỳ vọng \(O(1)\), rồi xóa nút \(O(1)\). Đổi lại, mỗi lần chèn, xóa hoặc đổi mã phải cập nhật bảng băm và danh sách.

**Phương án C: cây tìm kiếm cân bằng**

1. Tìm mã \(x\): \(O(\log n)\).
2. Xóa nút và cân bằng lại: \(O(\log n)\).
3. Tổng thời gian: \(O(\log n)\) trong trường hợp xấu nhất với cây cân bằng phù hợp.

Việc chọn cấu trúc phụ thuộc workload: tỷ lệ truy vấn, chèn, xóa, yêu cầu thứ tự, bộ nhớ và tính ổn định của tham chiếu.

## 19. Xác định độ phức tạp của một API

Khi đọc tài liệu API, hãy phân tích theo câu hỏi:

1. Đầu vào là chỉ số, iterator, con trỏ, khóa hay giá trị?
2. API có phải tìm phần tử trước khi thực hiện thao tác không?
3. Cấu trúc dữ liệu có hỗ trợ truy cập ngẫu nhiên không?
4. Cập nhật có phải dịch chuyển phần tử hoặc nối lại nhiều liên kết không?
5. Có cần giữ thứ tự, tính duy nhất hoặc bất biến nào không?
6. Có cấp phát, mở rộng hoặc tái băm không?
7. Tham chiếu/iterator đầu vào có còn hợp lệ không?
8. Chi phí được công bố là worst-case, expected hay amortized?
9. Nếu API trả về iterator mới, việc tạo nó có chi phí gì và hiệu lực trong bao lâu?
10. Có chỉ mục phụ được duy trì để giảm chi phí tìm kiếm không?

Ví dụ, một API có tên remove(key) thường bao gồm tìm theo khóa và xóa. Một API remove(iterator) có thể bỏ qua bước tìm kiếm. Nhưng hợp đồng cụ thể vẫn quyết định chi phí; không nên suy ra chỉ từ tên hàm.

## 20. Phân biệt worst-case, expected và amortized

Ba loại bảo đảm thường xuất hiện trong mô tả thao tác:

- **Worst-case:** chi phí lớn nhất trên mọi đầu vào hợp lệ có kích thước \(n\).
- **Expected:** chi phí kỳ vọng theo một mô hình xác suất, chẳng hạn phân bố khóa hoặc lựa chọn ngẫu nhiên.
- **Amortized:** chi phí trung bình trên một chuỗi thao tác, không yêu cầu giả định xác suất.

Ví dụ:

- Tìm trong mảng chưa sắp xếp có worst-case \(O(n)\).
- Tra cứu bảng băm thường có expected \(O(1)\) dưới giả định hàm băm và hệ số tải phù hợp; worst-case có thể \(O(n)\).
- Thêm vào cuối mảng động có amortized \(O(1)\), nhưng một lần mở rộng có thể \(O(n)\).

Không nên gọi chi phí khấu hao là chi phí kỳ vọng. Một bảo đảm dựa trên tổng chuỗi thao tác khác với một kết quả dựa trên xác suất.

## 21. Quy trình phân tích “đã biết vị trí” và “phải tìm vị trí”

Với một thao tác bất kỳ, có thể áp dụng quy trình:

1. **Mô tả yêu cầu.** Cần đọc, cập nhật, chèn hay xóa phần tử?
2. **Xác định thông tin đầu vào.** Có chỉ số, tham chiếu, iterator, khóa hay chỉ có giá trị?
3. **Tính chi phí định vị.** Duyệt tuyến tính, tìm kiếm nhị phân, tra băm, đi qua cây hay không cần tìm?
4. **Tính chi phí cập nhật.** Có phải dịch phần tử, đổi liên kết, cân bằng cây, cập nhật chỉ mục hoặc cấp phát?
5. **Cộng hai thành phần.** Dùng \(T_{\mathrm{locate}}+T_{\mathrm{operate}}\).
6. **Xác định trường hợp phân tích.** Worst-case, expected hay amortized?
7. **Xét bất biến dữ liệu.** Có phải giữ thứ tự, tính duy nhất hoặc tính nhất quán của nhiều chỉ mục?
8. **Xét hiệu lực handle.** Iterator hoặc tham chiếu có bị vô hiệu hóa sau thay đổi không?
9. **Tính bộ nhớ phụ.** Chỉ mục, nút, bucket hoặc vùng mở rộng cần bao nhiêu bộ nhớ?
10. **Đối chiếu workload.** Tần suất tìm, đọc, chèn, xóa và duyệt có phù hợp với cấu trúc đã chọn không?

## 22. Những lỗi thường gặp

- **Chỉ phân tích bước cập nhật.** Chèn sau nút đã biết có thể \(O(1)\), nhưng tìm nút theo khóa trước đó có thể \(O(n)\).
- **Nhầm biết khóa với biết vị trí.** Khóa trong bảng băm vẫn cần tính hash và xử lý va chạm.
- **Cho rằng biết chỉ số thì chèn mảng là \(O(1)\).** Chèn giữa mảng có thể phải dịch \(O(n)\) phần tử.
- **Cho rằng danh sách liên kết truy cập theo chỉ số là \(O(1)\).** Phải đi qua các nút từ đầu hoặc từ đầu gần nhất.
- **Quên điều kiện của thao tác xóa danh sách đơn.** Xóa nút đã biết thường cần nút đứng trước; danh sách đôi lưu liên kết ngược.
- **Coi tìm kiếm nhị phân trên danh sách liên kết là \(O(\log n)\).** Việc lấy phần tử giữa không phải \(O(1)\), nên không có lợi thế như trên mảng.
- **Bỏ qua cân bằng cây.** Cây tìm kiếm không cân bằng có thể cao \(O(n)\).
- **Đồng nhất expected với amortized.** Một bên dựa trên mô hình xác suất, bên kia dựa trên tổng chi phí chuỗi thao tác.
- **Bỏ qua tái cấp phát và tái băm.** Một thao tác riêng lẻ có thể tốn \(O(n)\) dù chi phí khấu hao là \(O(1)\).
- **Dùng iterator đã hết hiệu lực.** Tham chiếu cũ không còn đại diện cho vị trí hợp lệ sau một số thay đổi cấu trúc.
- **Chỉ đếm phép toán mà quên locality.** Truy cập con trỏ ngẫu nhiên có thể chậm hơn duyệt mảng liên tục ở cùng bậc \(O(n)\).
- **Bỏ qua chi phí duy trì chỉ mục phụ.** Tìm kiếm nhanh hơn thường phải trả bằng bộ nhớ và cập nhật bổ sung.

## 23. Tự kiểm tra

**Câu 1.** Vì sao đọc mảng tại chỉ số đã biết là \(O(1)\), nhưng tìm giá trị trong mảng chưa sắp xếp là \(O(n)\)?

**Đáp án:** Chỉ số cho phép tính trực tiếp địa chỉ phần tử; tìm theo giá trị phải kiểm tra lần lượt tối đa \(n\) phần tử.

**Câu 2.** Chèn sau nút đã biết trong danh sách liên kết đơn có chi phí bao nhiêu? Nếu phải tìm nút theo khóa thì sao?

**Đáp án:** Cập nhật liên kết sau nút đã biết là \(O(1)\). Tìm nút theo khóa thường \(O(n)\), nên tổng tìm rồi chèn là \(O(n)\).

**Câu 3.** Vì sao xóa tại chỉ số đã biết trong mảng vẫn có thể là \(O(n)\)?

**Đáp án:** Nếu phải giữ thứ tự, các phần tử phía sau cần dịch sang trái; trong trường hợp xấu nhất có gần \(n\) phần tử phải dịch.

**Câu 4.** Trong danh sách liên kết đơn, tại sao xóa nút đã biết vẫn thường cần biết nút trước?

**Đáp án:** Nút trước giữ liên kết trỏ đến nút cần xóa. Không có liên kết ngược nên chỉ có tham chiếu đến nút đích không đủ để cập nhật danh sách tổng quát.

**Câu 5.** Tra cứu bảng băm theo khóa có phải worst-case \(O(1)\) không?

**Đáp án:** Không. Thời gian kỳ vọng thường \(O(1)\) khi phân bố băm và hệ số tải phù hợp, nhưng worst-case có thể \(O(n)\) do va chạm.

**Câu 6.** Chi phí khấu hao \(O(1)\) cho thao tác thêm vào mảng động có nghĩa mọi lần thêm đều \(O(1)\) không?

**Đáp án:** Không. Một lần thêm kích hoạt mở rộng có thể \(O(n)\); \(O(1)\) khấu hao mô tả chi phí trung bình trên một chuỗi thao tác.

---

Chi phí của một thao tác phụ thuộc cả cấu trúc dữ liệu lẫn thông tin vị trí có sẵn. Hãy tách thời gian định vị khỏi thời gian cập nhật, xác định rõ chỉ số, khóa, iterator hay tham chiếu được cung cấp, rồi tính cả việc dịch chuyển, nối liên kết, cân bằng, cấp phát và duy trì chỉ mục. Cách phân tích này tránh những kết luận thiếu điều kiện như “chèn danh sách là hằng số” và giúp chọn cấu trúc dữ liệu phù hợp với tần suất truy vấn cùng cập nhật thực tế.
