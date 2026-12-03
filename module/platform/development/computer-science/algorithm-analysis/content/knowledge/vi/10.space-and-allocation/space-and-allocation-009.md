# Thuật toán tại chỗ và quy ước cho bộ nhớ ngăn xếp

Hai thuật toán có cùng độ phức tạp thời gian vẫn có thể cần lượng bộ nhớ rất khác nhau. Một thuật toán đảo ngược mảng bằng cách đổi chỗ hai đầu chỉ cần vài biến phụ; một thuật toán tạo mảng mới để chứa kết quả cần thêm bộ nhớ tỷ lệ với số phần tử. Nếu dùng đệ quy, chương trình còn cần bộ nhớ cho các lời gọi hàm đang hoạt động trên ngăn xếp.

Để phân tích không gian chính xác, cần xác định phần bộ nhớ nào được tính: dữ liệu đầu vào, kết quả đầu ra, vùng nhớ phụ trên heap hay các khung gọi hàm trên stack. Bài học này giải thích thuật toán tại chỗ (in-place), cách tính bộ nhớ phụ và các quy ước thường gặp khi báo cáo bộ nhớ ngăn xếp.

## 1. Các thành phần của bộ nhớ khi thuật toán chạy

Khi một thuật toán xử lý đầu vào, bộ nhớ sử dụng có thể gồm nhiều phần:

- **Bộ nhớ đầu vào:** vùng lưu dữ liệu mà thuật toán nhận được, chẳng hạn mảng ban đầu.
- **Bộ nhớ đầu ra:** vùng lưu kết quả được tạo ra, nếu kết quả không ghi đè lên đầu vào.
- **Bộ nhớ phụ:** vùng nhớ thêm để phục vụ tính toán, chẳng hạn mảng tạm, bảng băm, hàng đợi hoặc các biến trung gian.
- **Bộ nhớ ngăn xếp (call stack):** vùng lưu thông tin của các lời gọi hàm đang hoạt động, gồm tham số, biến cục bộ, địa chỉ quay về và thông tin điều khiển khác.

Khi nói độ phức tạp không gian, cần nêu quy ước có tính đầu vào và đầu ra hay không. Trong phân tích thuật toán, người ta thường báo cáo **không gian phụ (auxiliary space)**, tức bộ nhớ bổ sung ngoài vùng chứa đầu vào. Đầu ra thường được tính riêng, đặc biệt khi kích thước kết quả bắt buộc phụ thuộc vào đầu vào.

Ví dụ, thuật toán đọc mảng \(n\) số nguyên và tạo một mảng kết quả mới có \(n\) phần tử:

- Bộ nhớ đầu vào: \(\Theta(n)\) phần tử.
- Bộ nhớ đầu ra: \(\Theta(n)\) phần tử.
- Bộ nhớ phụ ngoài đầu vào và đầu ra: có thể là \(\Theta(1)\), nếu chỉ dùng vài biến.

Nếu báo cáo tổng bộ nhớ của chương trình, cả ba phần cần được tính. Nếu báo cáo không gian phụ, cần ghi rõ đầu vào và đầu ra đã được loại khỏi phép đếm.

## 2. Thuật toán tại chỗ là gì?

Thuật toán tại chỗ thực hiện công việc chủ yếu ngay trên cấu trúc dữ liệu đầu vào và chỉ dùng một lượng bộ nhớ phụ nhỏ. Theo quy ước chặt thường dùng trong phân tích thuật toán, một thuật toán tại chỗ dùng \(O(1)\) bộ nhớ phụ, không tính vùng chứa đầu vào.

Ví dụ, đảo ngược một mảng bằng cách đổi chỗ phần tử ở hai đầu:

    left = 0
    right = n - 1
    while left < right:
        swap(array[left], array[right])
        left = left + 1
        right = right - 1

Thuật toán chỉ dùng hai chỉ số và một biến tạm cho phép đổi chỗ. Số biến không phụ thuộc \(n\), nên không gian phụ là \(\Theta(1)\). Dữ liệu đầu vào bị thay đổi trực tiếp; mảng sau khi chạy chứa thứ tự đảo ngược.

Một số ví dụ thường gặp:

| Thuật toán hoặc thao tác | Không gian phụ điển hình | Ghi chú |
|---|---:|---|
| Đổi chỗ hai phần tử | \(\Theta(1)\) | Dùng một biến tạm hoặc phép đổi chỗ của ngôn ngữ |
| Đảo mảng tại chỗ | \(\Theta(1)\) | Dùng hai chỉ số và một biến tạm |
| Selection sort | \(\Theta(1)\) | Sắp xếp trực tiếp trong mảng |
| Insertion sort | \(\Theta(1)\) | Dịch phần tử và chèn khóa vào mảng đầu vào |
| Heap sort trên mảng | \(\Theta(1)\) | Cài đặt lặp có thể dùng bộ nhớ phụ hằng số |
| Merge sort trên mảng | \(\Theta(n)\) | Thường cần vùng đệm để trộn |

Thuật toán tại chỗ có thể tiết kiệm bộ nhớ và giảm cấp phát, nhưng thường sửa đổi đầu vào. Nếu chương trình cần giữ nguyên dữ liệu ban đầu, phải sao chép trước hoặc chọn một thuật toán không sửa đầu vào; bản sao đó cần được tính vào bộ nhớ.

## 3. “Tại chỗ” có những quy ước nào?

Trong tài liệu và sách giáo khoa, thuật ngữ in-place đôi khi được dùng theo các mức độ chặt khác nhau. Vì vậy, chỉ viết “thuật toán tại chỗ” có thể chưa đủ để người đọc biết bộ nhớ nào đã được tính.

**Quy ước chặt:** thuật toán dùng \(O(1)\) bộ nhớ phụ. Nếu đệ quy tạo ra \(O(\log n)\) khung gọi hàm, thuật toán không đạt quy ước chặt này khi stack được tính vào bộ nhớ phụ.

**Quy ước rộng:** một số tài liệu vẫn gọi thuật toán là tại chỗ khi vùng dữ liệu chính được sửa trực tiếp và phần bộ nhớ phụ nhỏ hơn đáng kể so với đầu vào, chẳng hạn chỉ dùng \(O(\log n)\) stack cho đệ quy. Theo cách dùng này, cần nói rõ phần stack được tính riêng.

Hai cách gọi không nhất thiết mâu thuẫn; chúng dùng tiêu chí khác nhau. Khi viết báo cáo, hãy ưu tiên nêu trực tiếp cận không gian phụ và cận stack, ví dụ: “Thuật toán sửa mảng tại chỗ, dùng \(O(1)\) biến phụ và \(O(\log n)\) bộ nhớ stack trong trường hợp trung bình.” Câu này cụ thể hơn một nhãn duy nhất.

## 4. Bộ nhớ ngăn xếp và khung gọi hàm

Mỗi khi một hàm được gọi, môi trường thực thi cần lưu thông tin để hàm có thể tiếp tục và trả kết quả đúng. Phần thông tin này thường được tổ chức thành một **khung gọi hàm** (stack frame hoặc activation record).

Một khung gọi có thể chứa:

- Tham số hoặc cách tham chiếu đến tham số.
- Biến cục bộ cần tồn tại trong lời gọi đó.
- Địa chỉ lệnh cần tiếp tục sau khi hàm trả về.
- Thanh ghi cần lưu và khôi phục.
- Thông tin quản lý ngoại lệ, căn chỉnh và dữ liệu điều khiển khác tùy nền tảng.

Trong mô hình phân tích đơn giản, giả sử mỗi lời gọi hàm cần một lượng stack bị chặn bởi hằng số. Nếu tại một thời điểm có \(d\) lời gọi đang hoạt động, bộ nhớ stack là:

\[
S_{\text{stack}}(n)=\Theta(d)
\]

Ở đây \(d\) là độ sâu lời gọi đồng thời lớn nhất, không phải tổng số lần hàm được gọi trong toàn bộ quá trình chạy. Các lời gọi đã trả về thường giải phóng khung gọi của chúng; do đó, gọi một hàm tuần tự một triệu lần không nhất thiết cần stack một triệu khung.

Kích thước khung gọi thực tế phụ thuộc trình biên dịch, kiến trúc, tối ưu hóa và quy ước gọi hàm. Phân tích tiệm cận thường giả định mỗi khung có kích thước \(O(1)\). Nếu một hàm tạo mảng cục bộ kích thước phụ thuộc \(n\), phần mảng đó phải được tính riêng và có thể làm kích thước mỗi khung tăng theo \(n\).

## 5. Đệ quy làm tăng bộ nhớ stack như thế nào?

Trong đệ quy, một hàm gọi lại chính nó trước khi lời gọi hiện tại hoàn tất. Các lời gọi chưa trả về cùng tồn tại trên stack. Vì vậy, không gian stack thường phụ thuộc vào độ sâu đệ quy lớn nhất.

### Ví dụ: giai thừa đệ quy

    function factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Với đầu vào \(n\), lời gọi factorial(n) tạo chuỗi lời gọi đến factorial(n-1), rồi tiếp tục cho đến điều kiện dừng. Độ sâu stack tỷ lệ với \(n\):

\[
S_{\text{stack}}(n)=\Theta(n)
\]

Mỗi khung gọi chỉ cần một lượng bộ nhớ hằng số cho tham số và thông tin điều khiển. Nhưng có khoảng \(n\) khung cùng tồn tại trước khi các lời gọi bắt đầu trả về.

### Ví dụ: tìm kiếm nhị phân đệ quy

    function binary_search(array, low, high, target):
        if low > high:
            return NOT_FOUND
        mid = floor((low + high) / 2)
        if array[mid] == target:
            return mid
        if array[mid] < target:
            return binary_search(array, mid + 1, high, target)
        return binary_search(array, low, mid - 1, target)

Mỗi lời gọi giảm phạm vi còn khoảng một nửa. Vì vậy, độ sâu đệ quy tối đa là \(O(\log n)\), và bộ nhớ stack cũng là \(O(\log n)\). Nếu chuyển sang cài đặt lặp với low, high, mid, thuật toán chỉ cần \(O(1)\) bộ nhớ phụ.

### Tổng số lời gọi và độ sâu stack là hai đại lượng khác nhau

Một thuật toán đệ quy có thể thực hiện rất nhiều lời gọi nhưng chỉ giữ một số lượng khung gọi nhỏ tại cùng thời điểm. Ví dụ, duyệt đệ quy một cây theo kiểu xử lý xong cây con trái rồi mới xử lý cây con phải có thể có tổng số lời gọi \(\Theta(n)\), nhưng stack phụ thuộc chiều cao cây \(h\), tức \(O(h)\). Với cây cân bằng, \(h=O(\log n)\); với cây lệch thành một danh sách, \(h=O(n)\).

Khi phân tích stack, hãy hỏi “có bao nhiêu lời gọi đang chờ cùng lúc?” thay vì chỉ đếm “hàm được gọi bao nhiêu lần?”.

## 6. Đệ quy nhiều nhánh và cây lời gọi

Một hàm có thể gọi đệ quy trên nhiều bài toán con. Số lời gọi tổng cộng có thể lớn, nhưng stack phụ thuộc vào các nhánh còn đang hoạt động đồng thời theo thứ tự thực thi.

Ví dụ, Fibonacci đệ quy trực tiếp:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Hàm thực hiện số lời gọi tăng theo hàm mũ, nhưng độ sâu stack lớn nhất chỉ là \(\Theta(n)\), vì một đường đi từ lời gọi gốc đến lời gọi sâu nhất giảm đối số mỗi lần một đơn vị. Các lời gọi fib(n-2) được thực hiện sau khi fib(n-1) đã trả về trong cách đánh giá biểu thức tuần tự thông thường; chúng không đồng thời giữ toàn bộ hai cây lời gọi.

Vì thế:

- Thời gian của Fibonacci đệ quy trực tiếp là tăng theo hàm mũ.
- Bộ nhớ stack là \(\Theta(n)\).

Ghi nhớ kết quả hoặc dùng vòng lặp có thể giảm thời gian xuống \(\Theta(n)\). Cài đặt lặp chỉ cần \(O(1)\) bộ nhớ phụ nếu chỉ giữ một vài giá trị gần nhất.

## 7. Ví dụ quan trọng: Quicksort và stack đệ quy

Quicksort thường được mô tả là sắp xếp tại chỗ vì thao tác phân hoạch có thể đổi chỗ phần tử trực tiếp trong mảng, không cần một mảng phụ kích thước \(n\). Tuy nhiên, cách cài đặt đệ quy còn dùng stack để lưu các lời gọi chưa hoàn tất.

Nếu mỗi lần phân hoạch chia mảng tương đối cân bằng, độ sâu đệ quy là \(O(\log n)\), nên stack là \(O(\log n)\). Nếu pivot liên tục tạo ra một phần gần \(n-1\) phần tử và một phần rỗng, độ sâu có thể là \(O(n)\), dẫn đến stack \(O(n)\) với cách gọi đệ quy ngây thơ.

| Trường hợp Quicksort | Độ sâu lời gọi điển hình | Bộ nhớ stack |
|---|---:|---:|
| Phân hoạch cân bằng | \(O(\log n)\) | \(O(\log n)\) |
| Phân hoạch lệch liên tục | \(O(n)\) | \(O(n)\) |

Do đó, khi nói Quicksort tại chỗ, cần tách hai nhận xét: phân hoạch sửa mảng trực tiếp và bộ nhớ stack phụ thuộc cách tổ chức đệ quy.

### Giới hạn stack bằng cách đệ quy nhánh nhỏ hơn

Có thể giảm độ sâu stack bằng cách luôn gọi đệ quy trên phân đoạn nhỏ hơn, rồi dùng vòng lặp để tiếp tục xử lý phân đoạn lớn hơn:

    function quicksort(low, high):
        while low < high:
            pivot = partition(low, high)
            if pivot - low < high - pivot:
                quicksort(low, pivot - 1)
                low = pivot + 1
            else:
                quicksort(pivot + 1, high)
                high = pivot - 1

Phân đoạn được gọi đệ quy luôn có kích thước không vượt quá khoảng một nửa phân đoạn hiện tại. Vì vậy, độ sâu stack được chặn bởi \(O(\log n)\), kể cả khi các phân hoạch tổng thể lệch. Thời gian Quicksort vẫn có thể là \(O(n^2)\) trong trường hợp xấu nhất; kỹ thuật này giới hạn stack chứ không tự cải thiện cận thời gian.

## 8. Phân biệt stack, heap và bộ nhớ phụ

Stack và heap là hai vùng cấp phát có vai trò khác nhau trong nhiều môi trường chạy:

| Vùng nhớ | Thường dùng cho | Điều cần lưu ý khi phân tích |
|---|---|---|
| Stack | Khung gọi hàm, tham số, biến cục bộ có thời gian sống gắn với lời gọi | Đệ quy sâu làm tăng số khung đang hoạt động |
| Heap | Đối tượng và vùng nhớ được cấp phát động | Tính tổng dung lượng còn được giữ hoặc mức sử dụng cực đại |
| Vùng dữ liệu đầu vào | Mảng, chuỗi hoặc cấu trúc được cung cấp cho thuật toán | Thường được loại khỏi không gian phụ, nhưng cần nêu quy ước |
| Vùng dữ liệu đầu ra | Kết quả được tạo riêng | Thường báo cáo riêng hoặc cộng vào tổng bộ nhớ |

Không nên mặc định mọi biến cục bộ luôn nằm trên stack. Trình biên dịch có thể giữ biến trong thanh ghi, tối ưu bỏ biến hoặc cấp phát đối tượng ở nơi khác. Đối với phân tích thuật toán, ta dùng mô hình trừu tượng: mỗi lời gọi đang hoạt động có một lượng thông tin điều khiển và dữ liệu cục bộ cần thiết. Đối với đo bộ nhớ thực tế, cần quan sát hành vi của môi trường chạy.

Một mảng được cấp phát động trên heap vẫn là bộ nhớ phụ nếu thuật toán tạo nó để xử lý. Ngược lại, vùng đầu vào ban đầu thường không được tính trong không gian phụ. Vị trí vật lý của vùng nhớ không quyết định nó có được tính hay không; vai trò của vùng nhớ trong thuật toán mới là điều quan trọng.

## 9. Cách báo cáo độ phức tạp không gian

Một báo cáo rõ ràng nên tách ít nhất các thành phần sau:

1. **Không gian đầu vào:** kích thước dữ liệu đã có.
2. **Không gian đầu ra:** dung lượng kết quả được tạo riêng.
3. **Bộ nhớ phụ ngoài stack:** mảng tạm, bảng băm, hàng đợi, cây hoặc cấu trúc hỗ trợ.
4. **Bộ nhớ stack:** độ sâu gọi hàm lớn nhất nhân với kích thước mỗi khung theo mô hình.
5. **Tổng không gian phụ:** kết hợp các vùng nhớ phụ đang cùng tồn tại tại thời điểm đỉnh.

Ví dụ, một thuật toán đệ quy xử lý mảng có thể dùng mảng phụ \(O(n)\) và stack \(O(\log n)\). Tổng không gian phụ là:

\[
S(n)=O(n)+O(\log n)=O(n)
\]

Nếu chỉ ghi \(O(n)\), thông tin tổng thể là đúng nhưng không cho biết stack riêng. Trong một bài toán có giới hạn stack nghiêm ngặt, cần báo cáo riêng cả hai thành phần.

Không gian phụ thường được đo theo lượng bộ nhớ cực đại cùng tồn tại tại một thời điểm, không phải tổng số byte đã cấp phát trong toàn bộ thời gian chạy. Một vùng nhớ được cấp phát rồi giải phóng trước khi vùng khác được tạo có thể không cộng dồn vào mức sử dụng cực đại.

## 10. Ví dụ so sánh các cách cài đặt

Xét bài toán tính tổng các phần tử của mảng \(n\) số nguyên máy.

### Cách lặp

    function sum_iterative(array, n):
        total = 0
        for i = 0 to n - 1:
            total = total + array[i]
        return total

Thuật toán dùng biến total và chỉ số i, nên không gian phụ là \(\Theta(1)\). Thời gian là \(\Theta(n)\).

### Cách đệ quy tuyến tính

    function sum_recursive(array, n):
        if n == 0:
            return 0
        return array[n - 1] + sum_recursive(array, n - 1)

Mỗi lời gọi xử lý một phần tử rồi gọi tiếp với \(n-1\). Có \(n+1\) khung gọi cùng tồn tại ở thời điểm sâu nhất, nên stack là \(\Theta(n)\). Thời gian vẫn là \(\Theta(n)\).

| Cách cài đặt | Thời gian | Bộ nhớ phụ ngoài stack và đầu vào | Stack |
|---|---:|---:|---:|
| Lặp | \(\Theta(n)\) | \(\Theta(1)\) | \(\Theta(1)\) cho khung gọi của hàm bên ngoài |
| Đệ quy tuyến tính | \(\Theta(n)\) | \(\Theta(1)\) | \(\Theta(n)\), gồm các biến cục bộ của từng khung |

Hai cách cài đặt có cùng thời gian tiệm cận nhưng khác đáng kể về stack. Nếu đầu vào rất lớn hoặc giới hạn stack thấp, cách lặp thường an toàn hơn.

## 11. Đệ quy đuôi và tối ưu hóa của trình biên dịch

Một lời gọi là **đệ quy đuôi** (tail recursion) khi lời gọi đệ quy là thao tác cuối cùng của hàm và hàm không cần tiếp tục tính toán sau khi lời gọi đó trả về.

Ví dụ:

    function factorial_tail(n, acc):
        if n <= 1:
            return acc
        return factorial_tail(n - 1, n * acc)

Một trình biên dịch hoặc môi trường chạy có hỗ trợ tối ưu hóa lời gọi đuôi (tail-call optimization) có thể tái sử dụng khung gọi hiện tại thay vì thêm khung mới. Khi tối ưu được áp dụng, stack có thể là \(O(1)\).

Tuy nhiên, không phải ngôn ngữ hay môi trường chạy nào cũng bảo đảm tối ưu này. Không nên tự động kết luận đệ quy đuôi dùng \(O(1)\) stack nếu chưa biết quy ước của nền tảng. Khi phân tích độc lập với ngôn ngữ, hãy tính độ sâu đệ quy như stack thông thường, trừ khi mô hình nêu rõ có tối ưu lời gọi đuôi.

## 12. Tràn ngăn xếp và giới hạn thực thi

Stack thường có giới hạn dung lượng. Nếu độ sâu đệ quy quá lớn, chương trình có thể gặp lỗi stack overflow hoặc lỗi tương đương. Điều này thường xảy ra khi:

- Đệ quy tuyến tính trên đầu vào rất lớn.
- Cấu trúc cây hoặc đồ thị có chiều sâu lớn.
- Trường hợp xấu nhất của thuật toán tạo chuỗi lời gọi dài.
- Mỗi khung gọi chứa nhiều biến cục bộ hoặc vùng dữ liệu lớn.

Một thuật toán có thời gian hợp lý vẫn có thể thất bại do stack. Ví dụ, duyệt cây nhị phân cân bằng có chiều sâu \(O(\log n)\), nhưng cây lệch có thể có chiều sâu \(O(n)\). Nếu cây do dữ liệu bên ngoài kiểm soát, cần cân nhắc trường hợp lệch khi chọn đệ quy.

Các cách giảm rủi ro gồm dùng vòng lặp, dùng stack tường minh trên heap với giới hạn được quản lý, cân bằng cấu trúc dữ liệu hoặc giới hạn độ sâu. Dùng stack tường minh không làm mất chi phí bộ nhớ; nó chỉ chuyển vùng lưu trạng thái từ stack của chương trình sang cấu trúc dữ liệu khác.

## 13. Quy trình phân tích thuật toán tại chỗ và bộ nhớ stack

Khi đánh giá không gian của một thuật toán, hãy làm theo các bước:

1. **Xác định đầu vào và đầu ra:** phần nào đã được cấp trước, phần nào được tạo mới?
2. **Chọn quy ước:** đang báo cáo tổng bộ nhớ hay không gian phụ ngoài đầu vào? Đầu ra được tính riêng hay gộp?
3. **Liệt kê vùng nhớ phụ:** mảng tạm, cấu trúc dữ liệu, đối tượng động và biến cục bộ.
4. **Phân tích stack:** xác định lời gọi hàm đang hoạt động đồng thời sâu nhất.
5. **Xét kích thước mỗi khung:** giả định hằng số hay có biến cục bộ phụ thuộc \(n\)?
6. **Tính mức sử dụng cực đại:** cộng các vùng nhớ còn sống đồng thời; tránh cộng các vùng đã giải phóng trước đó.
7. **Đánh giá tính tại chỗ:** nêu cận bộ nhớ phụ cụ thể và cách xử lý đầu vào.
8. **Nêu điều kiện xấu nhất:** đặc biệt với cây, đồ thị và Quicksort, độ sâu có thể phụ thuộc cấu trúc dữ liệu.

Ví dụ báo cáo: “Thuật toán đảo mảng sửa trực tiếp dữ liệu đầu vào, dùng \(O(1)\) biến phụ và không đệ quy, nên đạt quy ước tại chỗ chặt với không gian phụ \(\Theta(1)\).” Hoặc: “Quicksort phân hoạch tại chỗ; với phân hoạch cân bằng, stack là \(O(\log n)\), còn cách đệ quy ngây thơ có thể cần \(O(n)\) stack trong trường hợp xấu nhất.”

## 14. Bài tập tự kiểm tra

**Bài 1.** Một thuật toán đảo mảng bằng hai chỉ số trái và phải, đổi chỗ hai phần tử rồi tiến dần vào giữa. Không gian phụ là bao nhiêu?

Đáp án: \(\Theta(1)\), vì số biến phụ không phụ thuộc \(n\).

**Bài 2.** Một hàm đệ quy gọi lại chính nó với đối số \(n-1\) cho đến khi đối số bằng 0. Mỗi khung gọi dùng bộ nhớ hằng số. Stack ở độ sâu lớn nhất là bao nhiêu?

Đáp án: \(\Theta(n)\), vì có tuyến tính số lời gọi đang hoạt động cùng lúc.

**Bài 3.** Tìm kiếm nhị phân đệ quy chia phạm vi còn lại làm đôi ở mỗi bước. Stack có bậc nào?

Đáp án: \(O(\log n)\), vì độ sâu giảm theo logarit.

**Bài 4.** Một thuật toán tạo mảng phụ \(n\) phần tử và đồng thời dùng đệ quy sâu \(O(\log n)\). Tổng không gian phụ có bậc nào?

Đáp án: \(O(n)+O(\log n)=O(n)\). Có thể báo cáo riêng mảng phụ \(O(n)\) và stack \(O(\log n)\).

**Bài 5.** Một thuật toán được gọi là “tại chỗ” vì nó phân hoạch trực tiếp mảng, nhưng dùng đệ quy \(O(n)\) trong trường hợp xấu nhất. Có thể kết luận nó dùng \(O(1)\) không gian phụ theo quy ước chặt không?

Đáp án: Không. Nếu tính stack vào không gian phụ, stack \(O(n)\) khiến thuật toán không đạt tiêu chí \(O(1)\), dù thao tác phân hoạch không cần mảng phụ.

## 15. Kết luận

Thuật toán tại chỗ thường được hiểu theo quy ước chặt là dùng \(O(1)\) bộ nhớ phụ ngoài vùng chứa đầu vào. Khi phân tích, cần tách rõ đầu vào, đầu ra, bộ nhớ phụ trên heap và bộ nhớ stack. Với thuật toán đệ quy, stack phụ thuộc độ sâu lời gọi đang hoạt động lớn nhất, không phải tổng số lần hàm được gọi.

Một báo cáo không gian rõ ràng nên ghi cả không gian phụ tổng thể và thành phần stack khi chúng có ý nghĩa. Điều này giúp so sánh đúng các cách cài đặt cùng thời gian chạy, nhận diện nguy cơ tràn stack và chọn thuật toán phù hợp với giới hạn bộ nhớ của môi trường thực thi.
