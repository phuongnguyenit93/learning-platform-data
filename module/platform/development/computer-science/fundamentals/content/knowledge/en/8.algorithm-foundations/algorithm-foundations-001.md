# Thuật toán là gì và cần mô tả những thông tin nào

Khi một nền tảng học tập cần tìm bài giảng theo mã, xếp thứ tự khóa học hoặc kiểm tra điều kiện đăng ký, câu hỏi đầu tiên không nên là “viết bằng Python hay Java?”. Câu hỏi quan trọng hơn là: **bài toán yêu cầu kết quả gì, dữ liệu đầu vào là gì, và có phương pháp nào biến đầu vào thành kết quả đúng?**

**Thuật toán (algorithm)** là một phương pháp tính toán gồm các bước được mô tả đủ rõ để thực hiện theo một quy tắc, nhằm giải một lớp bài toán đã xác định. Trong trường hợp quen thuộc của thuật toán giải một bài toán hữu hạn, phương pháp cần cho biết **đầu vào, đầu ra, các bước xử lý, điều kiện kết thúc và lý do kết quả đáp ứng yêu cầu**.

Một thuật toán không nhất thiết gắn với một ngôn ngữ lập trình cụ thể. Cùng cách tìm kiếm có thể được viết bằng Python, JavaScript, C hoặc mô tả bằng mã giả. Ngược lại, mã nguồn có thể chạy được mà vẫn không phải lời giải đúng cho bài toán đang đặt ra.

Bài học này trả lời hai câu hỏi nền tảng:

1. **Khi nào một quy trình được xem là thuật toán có ý nghĩa?**
2. **Muốn người khác hiểu, kiểm chứng, triển khai và đánh giá thuật toán, cần mô tả những thông tin nào?**

## 1. Từ yêu cầu thực tế đến một phương pháp tính toán

Xét yêu cầu:

> “Khi người học nhập mã bài học, hãy tìm bài tương ứng trong danh sách và trả về vị trí của nó.”

Yêu cầu tưởng đơn giản nhưng còn nhiều điểm mơ hồ:

- Danh sách có được **sắp xếp** không?
- Mã có thể xuất hiện **nhiều lần** không? Nếu có, trả về vị trí nào?
- Vị trí được đánh số từ **0 hay 1**?
- Không tìm thấy mã thì trả gì?
- Danh sách có thể **rỗng** không?
- Mã là số nguyên, chuỗi ký tự hay một định danh có quy tắc chuẩn hóa riêng?
- Bài toán chạy với vài chục hay hàng triệu bản ghi?

Nếu hai người đưa ra các câu trả lời khác nhau, họ có thể viết hai chương trình đều đúng cú pháp nhưng cho **kết quả khác nhau trên cùng dữ liệu**. Vì vậy, trước khi trình bày thuật toán, cần làm rõ **đặc tả bài toán**.

Một cách nhìn tổng quát:

~~~text
Nhu cầu thực tế
      |
      v
Đặc tả: đầu vào, đầu ra, điều kiện đúng, giới hạn
      |
      v
Thiết kế thuật toán: các bước và cách tổ chức dữ liệu
      |
      v
Chứng minh/lập luận: đúng? dừng? chi phí bao nhiêu?
      |
      v
Triển khai bằng ngôn ngữ, thư viện, hệ thống cụ thể
      |
      v
Kiểm thử, đo đạc, theo dõi kết quả thực tế
~~~

Các bước có thể lặp lại: khi đo thấy quá chậm, ta đổi cấu trúc dữ liệu hoặc thuật toán; khi phát hiện một trường hợp biên chưa rõ, ta quay lại đặc tả.

## 2. Những đặc trưng cơ bản của thuật toán

Trong các tài liệu nhập môn, thuật toán thường được nhận diện qua **đầu vào, đầu ra, tính xác định của bước thực hiện, tính hữu hiệu và tính hữu hạn**. Cần hiểu các tiêu chí theo đúng phạm vi:

| Đặc trưng | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Đầu vào** (*input*) | Thuật toán nhận những dữ liệu nào, thuộc miền nào? | Danh sách mã và mã cần tìm. |
| **Đầu ra** (*output*) | Kết quả hoặc tác dụng được đặc tả là gì? | Chỉ số đầu tiên của mã; hoặc thông báo không tìm thấy. |
| **Bước thực hiện rõ ràng** | Ở mỗi trạng thái, biết phải thực hiện thao tác gì không? | So sánh phần tử ở giữa với mục tiêu rồi thu hẹp khoảng. |
| **Tính hữu hiệu/khả thi của thao tác** | Các bước cơ bản có thể thực hiện trong mô hình tính toán đã chọn không? | Đọc phần tử theo chỉ số, so sánh, cộng hoặc gán biến. |
| **Tính dừng cho bài toán hữu hạn** | Với mọi đầu vào hợp lệ, có kết thúc sau hữu hạn bước không? | Khoảng tìm kiếm giảm cho đến khi rỗng. |
| **Tính đúng** | Nếu kết thúc, đáp án có thỏa đặc tả không? | Trả đúng vị trí đầu tiên hoặc giá trị không tìm thấy. |

### 2.1. “Xác định” không nhất thiết nghĩa là không dùng ngẫu nhiên

Một bước được mô tả rõ có thể là “rút một giá trị ngẫu nhiên theo phân phối đã chỉ định”. **Thuật toán ngẫu nhiên** (*randomized algorithm*) vẫn là thuật toán, dù kết quả hoặc số bước có thể khác giữa các lần chạy. Khi mô tả loại thuật toán này, phải nêu **nguồn ngẫu nhiên, phân phối và loại bảo đảm** (ví dụ xác suất sai hoặc thời gian kỳ vọng).

Do đó, cần phân biệt:

- **Mô tả bước không mơ hồ**: quy tắc thực hiện đã được xác định.
- **Thuật toán tất định (deterministic)**: với cùng đầu vào và trạng thái ban đầu, các bước và kết quả là như nhau trong mô hình.
- **Thuật toán ngẫu nhiên**: một số lựa chọn phụ thuộc vào kết quả ngẫu nhiên theo quy tắc đã nêu.

### 2.2. Thuật toán hữu hạn và hệ thống hoạt động liên tục

Với bài toán kiểu “nhận một danh sách hữu hạn, trả một đáp án”, ta thường yêu cầu **kết thúc với mọi đầu vào hợp lệ**. Tuy nhiên, một bộ xử lý sự kiện mạng hoặc dịch vụ web có thể chủ ý chạy liên tục:

~~~text
while service_is_running:
    event = receive_next_event()
    handle(event)
~~~

Đây là một **vòng điều khiển dịch vụ** có thể kéo dài theo yêu cầu vận hành, không phải thuật toán giải một truy vấn đơn lẻ bắt buộc dừng toàn bộ dịch vụ. Để phân tích chính xác, ta có thể đặc tả **cách xử lý từng sự kiện**, các bảo đảm tiến triển và điều kiện ngừng dịch vụ riêng.

Không nên dùng tiêu chí “phải dừng” một cách máy móc để bác bỏ mọi quy trình xử lý dòng dữ liệu hay hệ thống tương tác.

### 2.3. Thuật toán khác công thức và một danh sách mẹo

Một **công thức** như \(S=n(n+1)/2\) mô tả quan hệ giữa các giá trị. Ta có thể thiết kế thuật toán tính \(S\) bằng công thức đó hoặc cộng dồn từng số. Cả hai đều có thể đúng nhưng khác chi phí.

Một **mẹo/heuristic** như “ưu tiên khóa học ngắn trước” có thể được hiện thực thành thuật toán rõ ràng, nhưng không tự bảo đảm tạo lộ trình học tốt nhất theo mọi tiêu chí. Muốn đánh giá, phải biết **mục tiêu tối ưu** và loại bảo đảm có hoặc không có.

Một tập lệnh mơ hồ như “tìm dữ liệu theo cách nhanh nhất” chưa đủ là mô tả thuật toán: nó không nói phải làm bước nào, thế nào là nhanh hay cách kiểm chứng.

## 3. Bài toán và thuật toán là hai đối tượng khác nhau

**Bài toán** (*problem*) mô tả quan hệ mong muốn giữa đầu vào và đầu ra. **Thuật toán** (*algorithm*) mô tả một cách cụ thể để tạo ra đầu ra ấy.

Với yêu cầu tìm kiếm chính xác:

- **Bài toán:** nhận một tập phần tử và một mục tiêu; trả lời mục tiêu có xuất hiện không, hoặc vị trí nào thỏa một quy tắc đã thống nhất.
- **Thuật toán A:** duyệt tuần tự từng phần tử.
- **Thuật toán B:** tìm nhị phân trên mảng đã sắp xếp.
- **Thuật toán C:** tra cứu qua bảng băm được xây trước.

Ba phương pháp có thể đáp ứng một đặc tả tương tự nhưng có **tiền điều kiện, cấu trúc dữ liệu và chi phí** khác nhau. Nếu danh sách chưa sắp xếp, tìm nhị phân không thể áp dụng trực tiếp mà vẫn bảo đảm đúng.

### 3.1. Yêu cầu bắt buộc và lựa chọn thiết kế

| Phát biểu | Thuộc lớp nào? | Ý nghĩa |
| --- | --- | --- |
| “Không được trả vị trí sai.” | Yêu cầu tính đúng | Mọi thuật toán hợp lệ phải thỏa. |
| “Nếu trùng mã, trả vị trí đầu tiên.” | Quy tắc đầu ra | Xác định kết quả duy nhất cần trả. |
| “Dữ liệu đầu vào đã sắp xếp tăng không giảm.” | Tiền điều kiện hoặc ràng buộc đầu vào | Cho phép một số cách giải như tìm nhị phân. |
| “Dùng tìm nhị phân.” | Lựa chọn thuật toán | Là phương án, trừ khi đã được yêu cầu riêng. |
| “Dùng mảng Python `list`.” | Lựa chọn biểu diễn/triển khai | Có thể thay nếu giữ được yêu cầu và giả thiết chi phí. |
| “Đáp ứng một ngưỡng độ trễ đo được dưới tải xác định.” | Yêu cầu chất lượng nếu đã được thống nhất | Phải kiểm thử trên điều kiện đo tương ứng. |

Đặt **phương án thiết kế** vào đặc tả như thể đó là yêu cầu có thể che khuất những lời giải tốt hơn. Ngược lại, thay đổi **quy tắc kết quả** mà không cập nhật đặc tả sẽ khiến kiểm thử và triển khai lệch nhau.

## 4. Cần mô tả những thông tin gì cho một thuật toán?

Một mô tả hữu ích cho người học, lập trình viên và người kiểm thử thường có những nhóm thông tin sau:

| Nhóm thông tin | Nội dung tối thiểu cần làm rõ |
| --- | --- |
| **1. Tên và mục tiêu** | Thuật toán giải bài toán gì; phạm vi giải quyết tới đâu? |
| **2. Đầu vào** | Số lượng, kiểu dữ liệu, cấu trúc, miền giá trị, thứ tự, dữ liệu có thể rỗng/trùng không? |
| **3. Đầu ra** | Kiểu, ý nghĩa, quy ước chỉ số/đơn vị, kết quả khi không có lời giải? |
| **4. Tiền điều kiện và ràng buộc** | Những giả định phải đúng trước khi bắt đầu, giới hạn kích thước và môi trường tính toán? |
| **5. Các bước xử lý** | Mã giả hoặc quy tắc chuyển trạng thái, vòng lặp/đệ quy, cấu trúc dữ liệu dùng? |
| **6. Tính đúng** | Hậu điều kiện, bất biến, chứng minh hoặc lập luận vì sao mọi bước bảo toàn yêu cầu? |
| **7. Tính dừng** | Độ đo tiến triển hoặc lý do số bước hữu hạn? |
| **8. Độ phức tạp** | Thời gian và bộ nhớ theo kích thước đầu vào; trường hợp tốt/xấu/trung bình nếu liên quan? |
| **9. Trường hợp biên/lỗi** | Đầu vào rỗng, trùng, ngoài miền, không tìm thấy, tràn số, lỗi I/O; cách xử lý? |
| **10. Ví dụ và cách xác minh** | Dữ liệu mẫu, vết thực thi, kiểm thử, thuộc tính cần kiểm tra và giới hạn của bằng chứng. |

Đối với một bài tập đơn giản, có thể trình bày cô đọng vài mục. Với thuật toán được dùng làm thư viện hoặc thành phần quan trọng của hệ thống, thông tin cần đầy đủ hơn, gồm **phiên bản đặc tả, giới hạn hỗ trợ, quyết định thiết kế và cách đo hiệu năng**.

### 4.1. Đầu vào phải mô tả được miền giá trị

Viết “nhập một danh sách” thường chưa đủ. Cần làm rõ:

- Danh sách chứa số nguyên, số thực hay chuỗi?
- Có giới hạn giá trị lớn nhất/nhỏ nhất không?
- Có thể chứa phần tử trùng không?
- Nếu thuật toán yêu cầu thứ tự, thứ tự là tăng **nghiêm ngặt** hay tăng **không giảm**?
- Có cho phép danh sách rỗng hoặc dữ liệu bị thay đổi trong quá trình xử lý không?

Chẳng hạn, phép so sánh các **số thực có NaN** không luôn tuân theo quan hệ thứ tự thông thường. Tìm nhị phân đòi hỏi một quan hệ so sánh nhất quán; cần loại dữ liệu không hợp lệ hoặc nêu quy tắc thứ tự cụ thể.

### 4.2. Đầu ra phải có ý nghĩa không nhập nhằng

Với bài toán tìm mã, các đầu ra dưới đây **khác nhau**:

- `True/False` cho biết có tồn tại hay không.
- Chỉ số của **một** lần xuất hiện bất kỳ.
- Chỉ số **đầu tiên** trong những lần xuất hiện.
- Toàn bộ các chỉ số khớp.
- Bản ghi đầy đủ của bài học, hoặc một lỗi nghiệp vụ.

Nếu trả chỉ số, phải nêu **đánh số từ 0 hay 1**. Nếu không tìm thấy, dùng \(-1\), `None`, một đối tượng kết quả hay ngoại lệ? Nếu đầu ra là danh sách, cần quy định **thứ tự** và có cho phép phần tử trùng không.

Một câu “trả vị trí đúng” quá mơ hồ để viết kiểm thử mạnh.

### 4.3. Tiền điều kiện khác với bước kiểm tra đầu vào

**Tiền điều kiện (precondition)** là điều phải đúng để bảo đảm của thuật toán được áp dụng. Ví dụ:

> “Dãy đã sắp xếp không giảm theo cùng quy tắc so sánh được dùng trong thuật toán.”

Đây không có nghĩa hàm bắt buộc **tự sắp xếp** dãy hoặc **tự kiểm tra toàn bộ** tính có thứ tự. Có thể chọn:

1. Ghi tiền điều kiện và để tầng gọi chịu trách nhiệm.
2. Kiểm tra tiền điều kiện tại giao diện công khai rồi trả lỗi nếu sai.
3. Thay thuật toán bằng cách không cần tiền điều kiện đó.

Mỗi phương án có chi phí và hành vi khác nhau. Nếu kiểm tra tính đã sắp xếp bằng cách duyệt cả dãy, riêng bước kiểm tra đã có thể tốn \(O(n)\), dù thuật toán tìm phía sau là \(O(\log n)\).

## 5. Ví dụ xuyên suốt: tìm vị trí đầu tiên của một mã bài học

Ta sẽ mô tả và kiểm chứng **một** thuật toán đầy đủ, sau đó dùng nó làm khuôn cho những bài toán khác.

### 5.1. Phát biểu bài toán có thể kiểm thử

**Tên:** `FIND_FIRST` — tìm vị trí đầu tiên của một giá trị trong dãy đã sắp xếp.

**Đầu vào:**

- Dãy hữu hạn \(A=[a_0,a_1,\ldots,a_{n-1}]\), với \(n\ge0\).
- Các giá trị là số nguyên và \(a_i\le a_{i+1}\) ở mọi \(0\le i<n-1\).
- Giá trị mục tiêu \(x\) là số nguyên.
- Dãy không bị thay đổi trong lúc thuật toán chạy.

**Đầu ra:** chỉ số nhỏ nhất \(i\) sao cho \(a_i=x\); nếu không tồn tại, trả \(-1\). Chỉ số bắt đầu từ **0**.

Ta có thể mô tả hậu điều kiện bằng logic:

\[
r=-1\ \Longleftrightarrow\ \forall i\in\{0,\ldots,n-1\}:a_i\ne x.
\]

Khi \(r\ne-1\), phải có:

\[
0\le r<n,\quad a_r=x,\quad
\forall j<r:\ a_j\ne x.
\]

Điều kiện “\(r\) là **nhỏ nhất**” rất quan trọng: nếu mã có nhiều bản ghi, trả một vị trí bất kỳ có thể vi phạm đặc tả dù vẫn tìm thấy mã.

### 5.2. Tư duy thiết kế

Nếu dãy đã sắp xếp, sau khi so sánh với phần tử giữa:

- Nếu phần tử giữa **nhỏ hơn** \(x\), mọi phần tử ở bên trái và tại giữa cũng nhỏ hơn \(x\); có thể loại bỏ toàn bộ phần đó.
- Nếu phần tử giữa **lớn hơn hoặc bằng** \(x\), chỉ số đầu tiên có thể nằm ở giữa hoặc bên trái; không nên bỏ vị trí giữa.

Để xử lý chính xác dữ liệu trùng, ta tìm **ranh giới trái** của các phần tử lớn hơn hoặc bằng mục tiêu, rồi kiểm tra có thật bằng \(x\) không.

### 5.3. Mã giả

Sử dụng khoảng **nửa mở** \([lo,hi)\), tức bao gồm \(lo\), không bao gồm \(hi\):

~~~text
FIND_FIRST(A, x):
    lo <- 0
    hi <- length(A)

    while lo < hi:
        mid <- lo + floor((hi - lo) / 2)

        if A[mid] < x:
            lo <- mid + 1
        else:
            hi <- mid

    if lo < length(A) and A[lo] = x:
        return lo
    return -1
~~~

Ở đây, mũi tên `<-` là thao tác gán, dấu `=` trong điều kiện cuối là **so sánh bằng** theo quy ước mã giả. Mã giả mô tả ý tưởng độc lập với cú pháp của một ngôn ngữ cụ thể.

### 5.4. Triển khai tham chiếu bằng Python

~~~python
def find_first(sorted_ids: list[int], target: int) -> int:
    """Trả chỉ số đầu tiên bằng target, hoặc -1 nếu không có.

    Tiền điều kiện: sorted_ids là dãy số nguyên đã sắp xếp
    không giảm và không bị sửa trong khi hàm đang chạy.
    """
    lo, hi = 0, len(sorted_ids)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if sorted_ids[mid] < target:
            lo = mid + 1
        else:
            hi = mid

    if lo < len(sorted_ids) and sorted_ids[lo] == target:
        return lo
    return -1


assert find_first([], 7) == -1
assert find_first([2], 2) == 0
assert find_first([2, 4, 4, 7, 11], 4) == 1
assert find_first([2, 4, 4, 7, 11], 6) == -1
assert find_first([2, 4, 4, 7, 11], 11) == 4
~~~

Hàm dùng **vòng lặp**, ba biến chỉ số và không sao chép mảng. Nó **giả định** đầu vào hợp lệ thay vì kiểm tra tính đã sắp xếp; đây là một lựa chọn giao diện cần được công bố rõ ràng.

## 6. Vết thực thi: mô tả từng bước với dữ liệu cụ thể

Vết thực thi (*execution trace*) giúp người đọc kiểm tra cách các biến đổi thay đổi theo thời gian. Với:

~~~text
A = [2, 4, 4, 7, 11]
x = 4
~~~

Ta có \(n=5\). Trình tự:

| Bước | \(lo\) trước bước | \(hi\) trước bước | \(mid\) | \(A[mid]\) | Quyết định |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 5 | 2 | 4 | \(4\ge4\), đặt \(hi=2\). |
| 2 | 0 | 2 | 1 | 4 | \(4\ge4\), đặt \(hi=1\). |
| 3 | 0 | 1 | 0 | 2 | \(2<4\), đặt \(lo=1\). |
| Kết thúc | 1 | 1 | — | — | \(A[1]=4\), trả **1**. |

Với \(x=6\), thuật toán dừng ở \(lo=3\), là vị trí có giá trị đầu tiên **lớn hơn hoặc bằng 6** (giá trị 7). Vì \(A[3]\ne6\), kết quả là \(-1\), không phải 3.

Với danh sách rỗng, \(lo=hi=0\), vòng lặp không chạy và hàm trả \(-1\). Nếu \(x\) lớn hơn mọi phần tử, \(lo\) có thể bằng \(n\); điều kiện `lo < len(A)` bảo vệ khỏi truy cập vượt chỉ số.

Vết thực thi **không phải chứng minh tổng quát**: nó mô tả một số trường hợp cụ thể, trong khi chứng minh cần bao quát mọi đầu vào hợp lệ.

## 7. Chứng minh tính đúng bằng bất biến

Để lý giải tại sao thuật toán luôn tìm đúng vị trí đầu tiên, dùng một **bất biến vòng lặp** (*loop invariant*):

1. \(0\le lo\le hi\le n\).
2. Mọi phần tử trước \(lo\) đều **nhỏ hơn** \(x\).
3. Mọi phần tử từ \(hi\) trở đi đều **lớn hơn hoặc bằng** \(x\).

Ý tưởng: khoảng \([lo,hi)\) chứa những vị trí **chưa được phân loại**. Những phần tử bên ngoài đã được phân loại theo hai phía của ranh giới.

### 7.1. Khởi tạo

Ban đầu \(lo=0,\ hi=n\). Điều kiện chỉ số đúng. Miền trước 0 và miền từ \(n\) trở đi đều rỗng, nên hai khẳng định còn lại đúng một cách rỗng. Bất biến đúng trước vòng lặp đầu tiên.

### 7.2. Duy trì

Giả sử bất biến đúng và \(lo<hi\).

**Trường hợp \(A[mid]<x\):** vì dãy sắp xếp không giảm, tất cả phần tử ở vị trí từ \(lo\) đến \(mid\) đều nhỏ hơn \(x\). Do đó, ta có thể đặt \(lo=mid+1\). Miền đã biết nhỏ hơn \(x\) được mở rộng; các điều kiện khác vẫn giữ.

**Trường hợp \(A[mid]\ge x\):** vì dãy không giảm, tất cả phần tử từ \(mid\) đến \(hi-1\) đều lớn hơn hoặc bằng \(x\). Có thể đặt \(hi=mid\) mà không bỏ lỡ chỉ số đầu tiên của một phần tử thỏa điều kiện. Bất biến được giữ.

### 7.3. Kết thúc và hậu điều kiện

Khi vòng lặp kết thúc, \(lo=hi\), vì bất biến luôn giữ \(lo\le hi\). Mọi phần tử trước chỉ số này nhỏ hơn \(x\), mọi phần tử từ đây trở đi lớn hơn hoặc bằng \(x\). Vậy \(lo\) là **vị trí đầu tiên có giá trị \(\ge x\)**, hoặc bằng \(n\) nếu không có vị trí như vậy.

Nếu \(lo<n\) và \(A[lo]=x\), đó là vị trí xuất hiện đầu tiên. Nếu điều kiện không thỏa, không có phần tử nào bằng \(x\): phía trước đều nhỏ hơn \(x\), phía sau đều lớn hơn \(x\) hoặc không tồn tại. Hàm trả đúng \(-1\).

### 7.4. Chứng minh tính dừng

Chọn độ đo tiến triển:

\[
V=hi-lo.
\]

Khi vòng lặp chạy, \(V>0\). Nếu đặt \(lo=mid+1\), đầu trái tiến ít nhất một vị trí. Nếu đặt \(hi=mid\), đầu phải lùi ít nhất một vị trí. Trong cả hai nhánh, \(V\) **giảm nghiêm ngặt** nhưng không âm.

Không thể giảm nghiêm ngặt mãi trong tập số nguyên không âm. Vì vậy, thuật toán kết thúc sau hữu hạn vòng lặp.

**Tính đúng toàn phần** kết hợp hai lập luận: *nếu kết thúc thì trả đúng* và *chắc chắn kết thúc với mọi đầu vào hợp lệ*. Đây là tiêu chí mạnh hơn việc thuật toán chạy đúng trên một vài ví dụ.

## 8. Phân tích độ phức tạp: thời gian và bộ nhớ

Kích thước đầu vào của ví dụ là \(n\), số phần tử trong dãy. Mỗi vòng lặp thực hiện một số hữu hạn phép so sánh, phép tính chỉ số và phép gán. Vì khoảng tìm kiếm bị thu hẹp khoảng một nửa mỗi vòng, số vòng tăng theo:

\[
O(\log(n+1)).
\]

Với \(n\ge1\), thường viết ngắn gọn là **\(O(\log n)\)**. Trường hợp \(n=0\) được xử lý trong thời gian hằng số. Nếu so sánh và truy cập chỉ số tốn \(O(1)\), thời gian trường hợp xấu nhất là \(O(\log(n+1))\).

Thuật toán chỉ sử dụng các biến `lo`, `hi`, `mid` và vài giá trị tạm, nên **bộ nhớ phụ** là \(O(1)\), không tính bộ nhớ đã dùng để lưu dãy đầu vào.

### 8.1. Độ phức tạp không phải số mili-giây

Ký hiệu \(O(f(n))\) mô tả một **cận trên tiệm cận** cho tốc độ tăng của chi phí, khi \(n\) đủ lớn và theo mô hình thao tác đã chọn. Nó không trực tiếp quy định thời gian chạy trên một máy cụ thể.

Ví dụ, tìm nhị phân có thể cần khoảng 20 lần thu hẹp để xử lý dãy cỡ một triệu phần tử. Nhưng mỗi lần truy cập dữ liệu trong RAM, trên đĩa hay qua mạng có chi phí rất khác nhau. Nếu so sánh hai chuỗi dài, riêng phép so sánh có thể tốn thời gian phụ thuộc độ dài chuỗi, chứ không hiển nhiên là \(O(1)\).

### 8.2. So sánh với các phương án khác

| Cách giải | Tiền điều kiện | Thời gian tra cứu điển hình | Bộ nhớ phụ cho thao tác | Điểm cần cân nhắc |
| --- | --- | --- | --- | --- |
| Duyệt tuần tự | Không cần sắp xếp | \(O(n)\) trường hợp xấu nhất | \(O(1)\) | Đơn giản; hợp với dữ liệu nhỏ hoặc rất ít truy vấn. |
| Tìm nhị phân trên mảng | Dãy đã sắp, truy cập chỉ số hiệu quả | \(O(\log n)\) trường hợp xấu nhất | \(O(1)\) nếu viết lặp | Duy trì thứ tự khi cập nhật có thể tốn chi phí. |
| Tra cứu bảng băm | Có khóa và hàm băm phù hợp | Trung bình/kỳ vọng thường \(O(1)\) | Có thêm cấu trúc tra cứu | Trường hợp xấu có thể chậm hơn; không tự giữ thứ tự. |
| Tìm trong CSDL có chỉ mục | Chỉ mục và truy vấn thích hợp | Phụ thuộc kế hoạch truy vấn và I/O | Do hệ quản trị quyết định | Bao gồm chi phí lưu trữ, mạng, buffer và giao dịch. |

Nếu dãy **chưa sắp xếp** và chỉ tìm **một lần**, việc sắp xếp trước (thường có chi phí \(O(n\log n)\)) rồi tìm nhị phân có thể kém hợp lý hơn duyệt tuần tự \(O(n)\). Nếu cần tìm nhiều lần trên dữ liệu ít thay đổi, chi phí tiền xử lý có thể được **bù lại** qua nhiều truy vấn.

### 8.3. Phân biệt các loại chi phí

- **Thời gian trường hợp xấu nhất:** cận chi phí cho mọi đầu vào hợp lệ cùng kích thước.
- **Thời gian trường hợp tốt nhất:** chi phí tối thiểu có thể xảy ra.
- **Thời gian trung bình/kỳ vọng:** phải nêu phân phối đầu vào hoặc nguồn ngẫu nhiên; không thể mặc định mọi đầu vào có xác suất như nhau.
- **Bộ nhớ phụ:** vùng lưu trữ bổ sung trong lúc chạy, không nhất thiết tính cả dữ liệu đầu vào/đầu ra.
- **Chi phí tiền xử lý:** sắp xếp, xây chỉ mục hoặc bảng băm trước khi truy vấn.
- **Chi phí thực thi hệ thống:** I/O, truyền mạng, cache, đồng thời, bộ nhớ đệm, cấp phát và thu gom rác.

Một mô tả độ phức tạp hữu ích phải nêu **đang đo cái gì**, theo **biến kích thước nào**, trong **mô hình chi phí nào**.

## 9. Cách trình bày một thuật toán

Không có một hình thức duy nhất tốt nhất cho mọi đối tượng đọc. Có thể kết hợp nhiều cách:

| Hình thức | Phù hợp để thể hiện | Giới hạn |
| --- | --- | --- |
| **Ngôn ngữ tự nhiên** | Mục tiêu, ý tưởng chính, tiền điều kiện và giải thích lựa chọn | Có thể mơ hồ nếu mô tả quá chung. |
| **Mã giả (pseudocode)** | Thứ tự bước, điều kiện, vòng lặp, đệ quy độc lập với ngôn ngữ | Phải ghi rõ quy ước chỉ số, gán, chia nguyên, xử lý lỗi. |
| **Sơ đồ luồng (flowchart)** | Các nhánh quyết định và đường đi chính | Dễ cồng kềnh với thuật toán lớn hoặc cấu trúc dữ liệu phức tạp. |
| **Bảng trạng thái** | Luật chuyển trong giao thức hoặc máy hữu hạn | Không luôn tự nhiên cho thuật toán thao tác cấu trúc dữ liệu lớn. |
| **Công thức/đặc tả logic** | Điều kiện đúng, bất biến, quan hệ đầu vào–đầu ra | Không trực tiếp chỉ ra cách tính nếu thiếu thuật toán. |
| **Mã nguồn tham chiếu** | Cách triển khai cụ thể có thể chạy/kiểm thử | Gắn với ngôn ngữ, thư viện và môi trường. |
| **Vết thực thi và ví dụ** | Diễn biến biến trạng thái trên đầu vào cụ thể | Không chứng minh được tính đúng tổng quát. |

### 9.1. Mã giả cần chính xác đến đâu?

Mã giả không nhất thiết biên dịch được, nhưng các điểm quyết định **đúng/sai** phải rõ:

- `while lo < hi` hay `while lo <= hi`?
- Khoảng là `[lo, hi)` hay `[lo, hi]`?
- `mid` làm tròn xuống, lên hay lấy số thực?
- Có bao gồm vị trí giữa trong khoảng còn xét không?
- Khi nhiều giá trị bằng nhau, trả giá trị nào?

Chẳng hạn, nếu trong tìm vị trí **đầu tiên**, ta dùng điều kiện `A[mid] <= x` ở nhánh tăng `lo`, máy sẽ bỏ qua những phần tử **bằng** mục tiêu và có thể trả vị trí sau cùng của chúng. Chỉ một dấu so sánh thay đổi có thể làm sai đặc tả.

### 9.2. Sơ đồ luồng tối giản của ví dụ

~~~text
Bắt đầu
   |
   v
lo=0, hi=n
   |
   v
lo < hi ? ------ Không ----> (lo<n và A[lo]=x?)
   |                                   | Có       | Không
  Có                                   v          v
   |                                  lo          -1
   v
mid=lo+(hi-lo)//2
   |
   v
A[mid] < x ?
  | Có                 | Không
  v                    v
lo=mid+1              hi=mid
  |                    |
  +---------+----------+
            |
            +----> quay lại kiểm tra lo < hi
~~~

Sơ đồ phù hợp để xem cấu trúc điều khiển; văn bản về tiền điều kiện và bất biến vẫn cần thiết để **hiểu lý do** thuật toán đúng.

## 10. Thuật toán, cấu trúc dữ liệu và cách biểu diễn thông tin

Thuật toán không tồn tại tách biệt hoàn toàn khỏi cách tổ chức dữ liệu. Một lời giải cần phân tích **những thao tác trên dữ liệu có chi phí gì**.

### 10.1. Mảng, danh sách liên kết và chỉ mục

Tìm nhị phân nêu trên giả định truy cập `A[mid]` hiệu quả. Với **mảng**, lấy phần tử theo chỉ số thường được mô hình hóa là \(O(1)\). Với **danh sách liên kết đơn**, muốn đến phần tử ở giữa có thể phải đi qua nhiều nút, nên chi phí và cách tổ chức thuật toán khác.

Mặt khác, trong cơ sở dữ liệu, câu truy vấn:

~~~sql
SELECT id, title
FROM lessons
WHERE code = :requested_code;
~~~

mô tả **kết quả cần lấy**. Bộ tối ưu truy vấn quyết định cách thực thi, có thể dùng chỉ mục hoặc quét bảng. Cú pháp tham số trong ví dụ chỉ mang tính minh họa và phụ thuộc driver/hệ quản trị thực tế.

Điều này không có nghĩa SQL “chính là tìm nhị phân”. Nó cho thấy một đặc tả tra cứu có thể được hiện thực bởi **nhiều thuật toán và cấu trúc lưu trữ** ở tầng dưới.

### 10.2. Kiểu dữ liệu và giới hạn biểu diễn

Trong toán học, các số nguyên có thể tăng không giới hạn. Trong chương trình, nhiều kiểu số nguyên có độ rộng cố định và có nguy cơ **tràn số**. Biểu thức tính vị trí giữa:

\[
mid=\left\lfloor\frac{lo+hi}{2}\right\rfloor
\]

có thể gặp vấn đề tràn khi cộng `lo+hi` trong một số kiểu số nguyên. Dạng:

\[
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\]

giảm nguy cơ đó khi `0 <= lo <= hi` và phép tính nằm trong miền kiểu số phù hợp. Trong Python, số nguyên thông dụng có độ chính xác mở rộng, nhưng cách viết vẫn thể hiện một thực hành kỹ thuật hữu ích.

Với mã chuỗi, phải quy định cách so sánh: phân biệt chữ hoa/thường? Có chuẩn hóa Unicode không? Một chuỗi hiển thị giống nhau có thể có **biểu diễn ký tự khác nhau**. Nếu ứng dụng và cơ sở dữ liệu dùng hai quy tắc thứ tự khác nhau, tiền điều kiện “đã sắp xếp” có thể không còn đúng đối với thuật toán.

### 10.3. Bộ nhớ chính và bộ nhớ ngoài

Lý thuyết \(O(\log n)\) đếm số lần thu hẹp khoảng trong mô hình truy cập mảng. Nếu dữ liệu nằm trên ổ đĩa, một lần truy cập trang có chi phí khác với truy cập RAM. Các cấu trúc như **B-tree/B+tree** được dùng rộng rãi trong hệ thống lưu trữ vì tổ chức dữ liệu theo khối/trang, giúp giảm số thao tác truy cập bộ nhớ ngoài trong nhiều tình huống.

Tối ưu thuật toán phải đi cùng **mô hình chi phí đúng với nơi dữ liệu thực sự nằm**.

## 11. Một thuật toán đúng trên giấy vẫn có thể sai khi chạy thực tế

Chứng minh thuật toán thường dựa trên những giả định: đầu vào hợp lệ, phép toán chính xác theo mô hình, dữ liệu không bị đổi ngoài ý muốn và mỗi bước được thực hiện đúng.

Trong chương trình thật, cần xét thêm:

| Tình huống | Ảnh hưởng | Thông tin nên ghi trong mô tả |
| --- | --- | --- |
| Dữ liệu chưa sắp xếp | Tìm nhị phân có thể trả sai | Tiền điều kiện về thứ tự và cách kiểm tra/xử lý vi phạm. |
| Dãy có phần tử trùng | Trả vị trí bất kỳ có thể sai yêu cầu | Quy tắc chọn vị trí đầu tiên/cuối cùng. |
| Dữ liệu thay đổi trong lúc tìm | Bất biến có thể không còn đúng | Yêu cầu tính ổn định/snapshot hoặc đồng bộ. |
| Phép so sánh không nhất quán | Quy tắc loại bỏ nửa khoảng không hợp lệ | Quan hệ thứ tự, xử lý NaN, chuẩn hóa mã. |
| Giới hạn kiểu số | Tràn số hoặc lỗi chỉ số | Miền giá trị và cách tính an toàn. |
| Dữ liệu được lấy qua mạng | Lỗi mạng, timeout, kết quả cũ | Chính sách lỗi, retry, nhất quán và độ trễ. |
| Yêu cầu truy cập song song | Trạng thái có thể đổi giữa đọc và ghi | Giao dịch, khóa, snapshot hoặc điều kiện nguyên tử. |

Một ví dụ khác: kiểm tra “lớp còn chỗ” rồi trừ số chỗ trong **hai thao tác riêng biệt** không đủ bảo đảm lớp không bị đăng ký vượt sức chứa khi nhiều yêu cầu đến cùng lúc. Thuật toán kiểm tra có thể đúng với một yêu cầu riêng lẻ, nhưng **đặc tả hệ thống** còn cần cơ chế giao dịch/đồng bộ phù hợp.

Vì vậy, phải phân biệt:

- **Tính đúng của thuật toán trong mô hình trừu tượng.**
- **Tính đúng của mã triển khai đối với mô hình đó.**
- **Tính đúng của toàn hệ thống dưới lỗi, tải và tương tác thực tế.**

## 12. Ví dụ thứ hai: sắp xếp thứ tự bài học theo tiên quyết

Bài toán này cho thấy khi mô tả thuật toán, ngoài đầu vào/đầu ra ta còn phải làm rõ **cấu trúc dữ liệu, nhiều kết quả hợp lệ và tình huống không có lời giải**.

Một nền tảng học tập có các quan hệ:

~~~text
Biến  -> Hàm
Hàm   -> Đệ quy
Logic -> Đệ quy
~~~

Mũi tên \(A\to B\) nghĩa là **phải học A trước B**. Ta cần sắp thứ tự học sao cho mọi điều kiện tiên quyết được thỏa.

### 12.1. Đặc tả

**Đầu vào:** đồ thị có hướng hữu hạn \(G=(V,E)\), trong đó \(V\) là tập bài học, cạnh \((u,v)\) nghĩa là \(u\) phải đứng trước \(v\).

**Đầu ra:** một dãy gồm mỗi bài đúng một lần sao cho với mọi \((u,v)\in E\), vị trí của \(u\) nhỏ hơn vị trí của \(v\). Nếu đồ thị có chu trình, trả trạng thái **không thể lập thứ tự**.

**Tiền điều kiện:** định danh bài học rõ ràng, quan hệ cạnh hợp lệ, đồ thị hữu hạn. Không giả sử đồ thị đã không có chu trình.

**Điểm đặc biệt:** có thể tồn tại **nhiều thứ tự đúng**. Trong ví dụ, “Biến, Hàm, Logic, Đệ quy” và “Logic, Biến, Hàm, Đệ quy” đều hợp lệ. Nếu hệ thống muốn cùng đầu vào luôn ra cùng thứ tự, cần thêm **quy tắc phá hòa**.

### 12.2. Ý tưởng thuật toán Kahn

Với mỗi đỉnh, tính **bậc vào** (số cạnh tiên quyết đi vào). Bài chưa xử lý có bậc vào 0 không còn tiền đề chưa hoàn tất, nên có thể đưa vào kết quả.

~~~text
TOPOLOGICAL_ORDER(V, E):
    tính indegree[v] cho mỗi v thuộc V
    ready <- các đỉnh có indegree = 0
    result <- danh sách rỗng

    while ready không rỗng:
        lấy một đỉnh u ra khỏi ready
        thêm u vào result
        for mỗi cạnh u -> v:
            giảm indegree[v] một đơn vị
            nếu indegree[v] = 0:
                thêm v vào ready

    nếu length(result) < |V|:
        return "CYCLE"
    return result
~~~

### 12.3. Vì sao thuật toán đúng?

- Mỗi đỉnh chỉ được thêm vào kết quả khi không còn cạnh đi vào từ **các đỉnh chưa xử lý**. Do đó, mọi bài tiên quyết đã đứng trước nó.
- Khi lấy một đỉnh ra, thuật toán giảm bậc vào đúng trên những đỉnh phụ thuộc. Mỗi cạnh được xem xét khi xử lý đỉnh nguồn.
- Nếu đã xử lý hết \(|V|\) đỉnh, thứ tự thu được chứa mọi bài đúng một lần và thỏa tất cả cạnh.
- Nếu còn đỉnh mà không có đỉnh bậc vào 0, đồ thị còn lại có chu trình (với đồ thị hữu hạn); không thể xếp thứ tự tô-pô cho toàn bộ đồ thị.

Với cách lưu đồ thị bằng **danh sách kề** và quản lý `ready` bằng hàng đợi, thời gian điển hình là \(O(|V|+|E|)\), vì mỗi đỉnh được thêm/lấy ra một lần và mỗi cạnh được xử lý một lần. Bộ nhớ phụ cho bậc vào, hàng đợi và kết quả là \(O(|V|)\), **không tính** cấu trúc đầu vào vốn lưu \(O(|V|+|E|)\) thông tin.

Nếu dùng hàng đợi ưu tiên để luôn chọn bài có mã nhỏ nhất, chi phí có thể tăng do thao tác trên heap. Đó là đánh đổi giữa **quy tắc đầu ra** và **hiệu năng**.

### 12.4. Bài học rút ra từ ví dụ đồ thị

Mô tả “sắp các bài học cho hợp lý” là chưa đủ. Cần định nghĩa chính xác **quan hệ tiên quyết**, **định dạng đồ thị**, **điều kiện một kết quả đúng**, **cách báo lỗi chu trình**, **khả năng nhiều đáp án** và **độ phức tạp theo cả số đỉnh lẫn số cạnh**.

Thuật toán tốt bắt đầu từ một **đặc tả đủ rõ để có thể kiểm chứng**.

## 13. Kiểm thử, chứng minh và đánh giá thuật toán

Một mô tả hoàn chỉnh thường cần cả **lập luận toán học** và **bằng chứng thực nghiệm**. Chúng giải quyết các câu hỏi khác nhau.

### 13.1. Kiểm thử theo lớp trường hợp

Với `FIND_FIRST`, nên kiểm tra ít nhất:

| Nhóm trường hợp | Dữ liệu | Kết quả |
| --- | --- | --- |
| Danh sách rỗng | `[]`, tìm `7` | `-1` |
| Một phần tử trùng mục tiêu | `[7]`, tìm `7` | `0` |
| Một phần tử không khớp | `[7]`, tìm `4` | `-1` |
| Mục tiêu ở đầu | `[2,4,7]`, tìm `2` | `0` |
| Mục tiêu ở cuối | `[2,4,7]`, tìm `7` | `2` |
| Có nhiều giá trị trùng | `[2,4,4,4,7]`, tìm `4` | `1` |
| Nhỏ hơn mọi phần tử | `[2,4,7]`, tìm `1` | `-1` |
| Lớn hơn mọi phần tử | `[2,4,7]`, tìm `9` | `-1` |
| Không có nhưng nằm giữa | `[2,4,7]`, tìm `5` | `-1` |

Các ca này kiểm tra **hành vi biên và quy tắc đầu ra**. Chúng không chứng minh hàm đúng với mọi danh sách đã sắp.

### 13.2. Kiểm thử bằng thuật toán tham chiếu

Một phương án thực tế là dùng cách **duyệt tuần tự** dễ kiểm tra làm lời giải tham chiếu, sau đó so sánh kết quả của tìm nhị phân trên nhiều dãy đã sắp.

~~~python
def first_linear(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1


sample_arrays = [
    [],
    [1],
    [1, 1, 1],
    [1, 3, 3, 5],
    [-5, -2, 0, 7, 12],
]

for values in sample_arrays:
    for target in (-6, -2, 0, 1, 2, 3, 5, 7, 13):
        assert find_first(values, target) == first_linear(values, target)
~~~

Điều này thường được gọi là **kiểm thử đối chiếu** (*differential testing*). Nó hữu ích vì hai thuật toán sử dụng cách làm khác nhau. Tuy nhiên, nếu lời giải tham chiếu sai hoặc hai cách cùng mắc một lỗi, kiểm thử đối chiếu vẫn có thể bỏ sót sai sót.

### 13.3. Kiểm thử thuộc tính và chứng minh

Một số thuộc tính đúng của `FIND_FIRST`, khi tiền điều kiện thỏa:

- Nếu hàm trả \(r\ge0\), phải có \(A[r]=x\).
- Không có vị trí nào trước \(r\) chứa \(x\).
- Nếu hàm trả \(-1\), không phần tử nào bằng \(x\).

Có thể sinh nhiều dãy đã sắp xếp và kiểm tra tự động các thuộc tính này. Đây là **property-based testing**: kiểm thử một tính chất khái quát trên nhiều dữ liệu.

**Chứng minh** ở phần 7 đi xa hơn: nó giải thích vì sao thuộc tính được bảo đảm **cho mọi dãy thỏa giả thiết trong mô hình**, chứ không chỉ những dãy được sinh ra. Trong một sản phẩm thực tế, kiểm thử còn xác minh rằng mã triển khai, dữ liệu, thư viện và môi trường thực sự phù hợp các giả thiết ấy.

### 13.4. Đánh giá thực nghiệm cần có điều kiện đo

Nếu mục tiêu là hiệu năng, cần công bố:

- Quy mô và phân phối đầu vào, tỷ lệ tìm thấy/không tìm thấy.
- Loại máy, môi trường chạy, phiên bản runtime và cấu trúc lưu trữ.
- Cách lấy mẫu, số lần đo, cách loại chi phí khởi động nếu có.
- Chỉ số cần đo: thời gian, RAM đỉnh, I/O, số lượt gọi mạng hoặc độ trễ đầu cuối.

Một báo cáo “thuật toán B nhanh hơn 10 lần” **chưa đủ ý nghĩa** nếu không biết tập dữ liệu và điều kiện đo. Phân tích \(O(\cdot)\) và phép đo bổ sung cho nhau, không thay thế nhau.

## 14. Mẫu tài liệu mô tả thuật toán có thể tái sử dụng

Mẫu sau phù hợp để viết tài liệu, chuẩn bị thuyết trình hoặc rà soát thiết kế trước khi lập trình:

~~~text
TÊN / MÃ THUẬT TOÁN:
  ...

MỤC TIÊU VÀ PHẠM VI:
  Bài toán cụ thể nào được giải?
  Điều gì nằm ngoài phạm vi?

ĐẦU VÀO:
  Kiểu, cấu trúc, kích thước và miền giá trị?
  Có thể rỗng, trùng, thiếu dữ liệu không?

ĐẦU RA:
  Kiểu, đơn vị, quy tắc chọn nếu có nhiều đáp án?
  Không có lời giải thì trả gì?

TIỀN ĐIỀU KIỆN:
  Dữ liệu có cần sắp xếp, không đổi, hợp lệ?
  Môi trường và phép toán được giả định như thế nào?

Ý TƯỞNG:
  Chia nhỏ bài toán hoặc bảo toàn thông tin nào?
  Vì sao chiến lược này phù hợp?

CẤU TRÚC DỮ LIỆU:
  Mảng, tập hợp, bảng băm, cây, hàng đợi, đồ thị...?
  Các thao tác cần có và chi phí dự kiến?

CÁC BƯỚC / MÃ GIẢ:
  ...

CHỨNG MINH TÍNH ĐÚNG:
  Bất biến hoặc giả thiết quy nạp?
  Cơ sở, bước duy trì và hậu điều kiện?

TÍNH DỪNG:
  Độ đo tiến triển nào luôn giảm?
  Mọi nhánh đều đạt cơ sở/điểm kết thúc?

ĐỘ PHỨC TẠP:
  Đặt n, m, V, E... là gì?
  Thời gian tốt/xấu/trung bình (nếu cần)?
  Bộ nhớ phụ, tiền xử lý, chi phí I/O?

ĐẦU VÀO KHÔNG HỢP LỆ / LỖI:
  Từ chối, báo lỗi, hoặc tiền điều kiện do bên gọi bảo đảm?
  Tràn số, mất kết nối, dữ liệu thay đổi đồng thời?

VÍ DỤ VÀ KIỂM THỬ:
  Vết thực thi, trường hợp biên, phản ví dụ?
  Thuộc tính kiểm thử và kết quả dự kiến?

ĐÁNH ĐỔI / THAY THẾ:
  Thuật toán nào khác có thể dùng?
  Khi nào nên đổi phương án?
~~~

Không nhất thiết mọi bài tập nhập môn đều cần một tài liệu dài như mẫu. Nhưng trước khi coi một phương án là **đủ rõ để triển khai và kiểm chứng**, ít nhất cần biết **bài toán, đầu vào/đầu ra, cách thực hiện, tính đúng, tính dừng và chi phí phù hợp**.

## 15. Những lỗi mô tả và thiết kế thuật toán thường gặp

| Lỗi | Ví dụ | Hệ quả | Cách sửa |
| --- | --- | --- | --- |
| **Mô tả bằng khẩu hiệu** | “Tìm phương án tối ưu thật nhanh.” | Không có bước làm hoặc tiêu chí đánh giá. | Định nghĩa mục tiêu, ràng buộc và thao tác cụ thể. |
| **Bỏ qua tiền điều kiện** | Tìm nhị phân trên dãy bất kỳ. | Không chứng minh được tính đúng; có thể trả sai. | Ghi điều kiện sắp xếp hoặc dùng cách khác. |
| **Đầu ra mơ hồ** | “Trả vị trí của giá trị trùng.” | Các triển khai có thể trả chỉ số khác nhau. | Quy định đầu tiên/cuối cùng/bất kỳ. |
| **Không xử lý đầu vào rỗng** | Truy cập `A[0]` khi \(n=0\). | Lỗi truy cập bộ nhớ hoặc ngoại lệ. | Kiểm tra cơ sở và hậu điều kiện. |
| **Không có tiến triển** | Vòng lặp không đổi `lo`, `hi` trong một nhánh. | Có thể lặp vô hạn. | Chọn độ đo giảm nghiêm ngặt. |
| **Nhầm kiểm thử với chứng minh** | “Đã thử 100 ví dụ nên luôn đúng.” | Không bao trùm mọi đầu vào. | Nêu bất biến, quy nạp, lập luận tổng quát. |
| **Chỉ ghi Big-O** | “Thuật toán \(O(n)\).” | Không biết \(n\) là gì, đo thời gian hay RAM. | Xác định biến và mô hình chi phí. |
| **Không tính tiền xử lý** | “Tra bảng băm \(O(1)\), nên toàn bộ bài toán \(O(1)\).” | Bỏ qua chi phí xây dựng và lưu bảng. | Tách bước chuẩn bị và từng truy vấn. |
| **Sai khác giữa toán học và kiểu máy** | Cộng hai số nguyên không xét tràn. | Phá vỡ giả thiết chứng minh. | Quy định miền/kiểu số và xử lý tràn. |
| **Không xét đồng thời** | Kiểm tra rồi cập nhật dữ liệu dùng chung không nguyên tử. | Race condition, vi phạm bất biến. | Mở rộng đặc tả sang giao dịch và trạng thái hệ thống. |
| **Mã nguồn thay thế đặc tả** | “Hàm đã viết như vậy nên đó là quy tắc.” | Không có tiêu chí độc lập để phát hiện lỗi. | Viết hợp đồng trước, dùng code như một triển khai. |

### 15.1. Đừng tối ưu một yêu cầu chưa được định nghĩa

Với bài toán tìm mã trong 30 phần tử, duyệt tuần tự có thể đủ tốt và dễ kiểm tra. Nếu mô hình hóa vội vàng thành một hệ thống phân tán nhiều dịch vụ, chi phí vận hành có thể cao hơn lợi ích đạt được.

Một thuật toán “tốt” không chỉ có hàm \(O(\cdot)\) đẹp. Nó cần **đúng với yêu cầu**, **rõ ràng với người bảo trì**, **phù hợp dữ liệu và môi trường**, và **đạt mức chi phí chấp nhận được**.

## 16. Bài tập thực hành có đáp án phân tích

### Bài 1 — Phân biệt đặc tả và thuật toán

**Đề:** Hai phát biểu sau khác nhau thế nào?

1. “Nhận danh sách số nguyên, trả số lớn nhất; danh sách phải có ít nhất một phần tử.”
2. “Khởi tạo kết quả bằng phần tử đầu; duyệt các phần tử còn lại và cập nhật khi gặp giá trị lớn hơn.”

**Gợi ý giải:** phát biểu (1) là **đặc tả bài toán** gồm đầu vào và đầu ra; (2) là **ý tưởng thuật toán duyệt tuyến tính**. Muốn đầy đủ hơn, cần nêu trường hợp danh sách rỗng (bị loại bởi tiền điều kiện), cách truy cập và lập luận rằng biến kết quả luôn là phần tử lớn nhất của tiền tố đã xét.

### Bài 2 — Viết rõ đầu vào và đầu ra

**Đề:** “Tìm kiếm khóa học theo tên” thiếu những thông tin gì?

**Gợi ý giải:** cần biết tìm chính xác hay tìm gần đúng; phân biệt hoa/thường, dấu tiếng Việt, Unicode, thứ tự kết quả, cách xếp hạng; số kết quả tối đa, phân trang, xử lý không tìm thấy và phạm vi những khóa học người dùng có quyền xem. Những yếu tố này có thể dẫn đến các thuật toán khác nhau.

### Bài 3 — Tìm lỗi trong tìm nhị phân

**Đề:** Người viết đổi điều kiện `A[mid] < x` thành `A[mid] <= x` trong thuật toán `FIND_FIRST`. Với `A=[2,4,4,7]` và `x=4`, điều gì xảy ra?

**Gợi ý giải:** vòng lặp sẽ loại bỏ cả các phần tử bằng 4, dừng tại vị trí đầu tiên **lớn hơn** 4 (vị trí 3, giá trị 7). Kiểm tra cuối không thấy bằng 4 và trả \(-1\), sai đặc tả. Cần giữ điều kiện so sánh `<` để tìm **ranh giới trái**.

### Bài 4 — Phân tích chi phí có tiền xử lý

**Đề:** Một danh sách chưa sắp xếp có \(n\) phần tử. Nếu thuật toán sắp xếp bằng cách có thời gian \(O(n\log n)\), rồi tìm nhị phân \(O(\log n)\), toàn bộ một lần tìm có cận trên thời gian nào?

**Gợi ý giải:** cộng các bước:

\[
O(n\log n)+O(\log n)=O(n\log n).
\]

Nếu chỉ có một truy vấn, duyệt tuần tự \(O(n)\) có thể phù hợp hơn. Khi có rất nhiều truy vấn và dữ liệu ít thay đổi, chi phí sắp xếp có thể được phân bổ cho nhiều lượt tìm.

### Bài 5 — Chọn bất biến

**Đề:** Hàm lặp tính tổng của một danh sách \(n\) số nguyên. Hãy đề xuất bất biến vòng lặp.

**Gợi ý giải:** sau khi xử lý \(k\) phần tử đầu, biến `total` bằng \(\sum_{i=0}^{k-1} A[i]\). Chứng minh cơ sở \(k=0\) với tổng rỗng bằng 0; bước cập nhật cộng \(A[k]\); kết thúc ở \(k=n\) cho tổng toàn danh sách. Cần xét giả thiết về cách biểu diễn số và tràn nếu chuyển sang ngôn ngữ có số nguyên cố định.

### Bài 6 — Tính đúng khác tính dừng

**Đề:** Một hàm đệ quy có trường hợp cơ sở `if n == 0: return 0`, nhưng ở nhánh còn lại gọi `f(n + 1)` với \(n>0\). Vì sao có cơ sở mà vẫn không dừng?

**Gợi ý giải:** các lời gọi \(n,n+1,n+2,\ldots\) ngày càng xa 0. Chỉ có điểm dừng **chưa đủ**; phải có **tiến triển** đến điểm dừng. Với bài toán giảm \(n\) về 0, cần gọi `f(n - 1)` hoặc thiết kế độ đo thích hợp khác.

### Bài 7 — Chọn thông số cho thuật toán trên đồ thị

**Đề:** Thuật toán sắp xếp thứ tự học theo quan hệ tiên quyết có độ phức tạp \(O(|V|+|E|)\). \(V\) và \(E\) có nghĩa gì? Vì sao không chỉ viết \(O(n)\)?

**Gợi ý giải:** \(V\) là số bài học (đỉnh), \(E\) là số quan hệ tiên quyết (cạnh). Hai đồ thị có cùng số bài nhưng số quan hệ khác nhau có thể cần lượng công việc khác nhau. Viết tách hai biến thể hiện **cấu trúc đầu vào** rõ hơn.

### Bài 8 — Đặc tả khi có nhiều đáp án đúng

**Đề:** Trong sơ đồ “Biến → Hàm → Đệ quy” và “Logic → Đệ quy”, có bắt buộc thuật toán trả cùng một thứ tự học trong mọi lần chạy không?

**Gợi ý giải:** không, nếu đặc tả chỉ yêu cầu **mọi quan hệ tiên quyết được tôn trọng**. Nhiều thứ tự là hợp lệ. Nếu sản phẩm cần kết quả ổn định, phải bổ sung **quy tắc phá hòa** như chọn mã bài nhỏ nhất trước, rồi xem xét chi phí của cơ chế sắp thứ tự ưu tiên.

## 17. Khung ghi nhớ cuối bài

Trước khi gọi một giải pháp là “thuật toán hoàn chỉnh”, hãy kiểm tra:

~~~text
[ ] Bài toán và mục tiêu đã được phát biểu chính xác.
[ ] Miền đầu vào, kiểu và cấu trúc dữ liệu đã rõ.
[ ] Đầu ra, trường hợp không có lời giải và quy tắc chọn đã rõ.
[ ] Tiền điều kiện và giới hạn được ghi riêng.
[ ] Các bước thực hiện đủ rõ để mô phỏng hoặc triển khai.
[ ] Có lập luận tính đúng dựa trên hậu điều kiện/bất biến.
[ ] Có lý do mọi nhánh cần dừng sẽ thực sự dừng.
[ ] Có phân tích thời gian và bộ nhớ theo kích thước đầu vào.
[ ] Đã xét dữ liệu rỗng, trùng, biên và đầu vào không hợp lệ.
[ ] Có ví dụ, vết thực thi và kiểm thử những thuộc tính chính.
[ ] Các giả định của môi trường thực thi được công bố.
[ ] Có thể so sánh phương án khác và nêu đánh đổi.
~~~

**Ý chính:** Thuật toán là **cách giải**, không phải toàn bộ **đề bài** và cũng không đồng nhất với **mã nguồn**. Mô tả một thuật toán tốt phải làm rõ **đầu vào → các bước → đầu ra**, đồng thời giải thích **vì sao đúng, vì sao dừng và tiêu tốn tài nguyên thế nào**. Từ một vòng lặp tìm mã bài học đến một thuật toán sắp xếp đồ thị phụ thuộc, cách suy nghĩ đó giúp kết nối logic, toán học, cấu trúc dữ liệu và độ phức tạp với hệ điều hành, cơ sở dữ liệu, mạng và những giới hạn thực tế của chương trình.
