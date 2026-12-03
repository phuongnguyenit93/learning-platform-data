# Phân tích một thuật toán có thư viện, sao chép và cấp phát ẩn

Khi đọc mã nguồn, ta thường nhìn thấy vài vòng lặp và một số lời gọi thư viện rồi ước lượng độ phức tạp. Nhưng một biểu thức ngắn có thể thực hiện nhiều công việc bên trong: sao chép mảng, tạo chuỗi mới, cấp phát vùng nhớ, đổi kích thước bảng băm hoặc duyệt toàn bộ một cấu trúc dữ liệu.

Muốn phân tích đúng thời gian và bộ nhớ của chương trình thực tế, cần mở rộng mô hình chi phí để tính cả các thao tác ẩn này. Bài học này xây dựng một cách phân tích từ lời gọi thư viện, ngữ nghĩa sao chép, cấp phát và ví dụ tổng hợp.

## 1. Mô hình chi phí của mã nguồn thực tế

Trong mô hình thuật toán đơn giản, ta thường đếm số phép so sánh, phép gán hoặc số lần lặp. Với chương trình sử dụng thư viện và cấu trúc dữ liệu động, có thể tách tổng chi phí thành:

\[
T_{\text{total}}=
T_{\text{logic}}+
T_{\text{library}}+
T_{\text{copy}}+
T_{\text{alloc}}+
T_{\text{runtime}}
\]

Trong đó:

- \(T_{\text{logic}}\): vòng lặp, nhánh, phép tính do mã ứng dụng thực hiện.
- \(T_{\text{library}}\): thời gian của hàm thư viện được gọi.
- \(T_{\text{copy}}\): chi phí sao chép phần tử, vùng nhớ hoặc đối tượng.
- \(T_{\text{alloc}}\): cấp phát, khởi tạo và giải phóng vùng nhớ.
- \(T_{\text{runtime}}\): thu gom rác, đồng bộ, chuyển kiểu hoặc chi phí do môi trường thực thi.

Các thành phần có thể chồng lấn tùy cách triển khai. Công thức là một bảng kiểm để tránh bỏ sót, không nhất thiết là phép cộng các bộ đếm độc lập trong mọi runtime.

Khi phân tích bộ nhớ, cần tách ít nhất hai đại lượng:

- **Bộ nhớ sống cực đại (peak live memory):** lượng dữ liệu còn được giữ đồng thời tại thời điểm cao nhất.
- **Tổng lượng cấp phát tích lũy:** tổng số byte hoặc đối tượng được tạo trong suốt lần chạy.

Hai đại lượng có thể khác nhau rất lớn. Một chương trình có thể chỉ giữ O(n) byte tại một thời điểm nhưng cấp phát tổng cộng Θ(n²) byte qua nhiều lần tạo rồi bỏ các bản sao.

## 2. Đọc hợp đồng của hàm thư viện

Không nên suy luận chi phí của một hàm chỉ từ tên gọi. Cần biết hợp đồng và cách cài đặt của API:

- Hàm có duyệt toàn bộ dữ liệu không?
- Kết quả trả về là bản sao hay một góc nhìn (view)?
- Phép truyền đối số có sao chép dữ liệu không?
- Hàm có cấp phát vùng nhớ tạm không?
- Chi phí là worst-case, expected hay amortized?
- Hàm có thay đổi dữ liệu đầu vào không?

Một số chi phí thường gặp:

| Thao tác | Chi phí thường gặp | Điều cần kiểm tra |
|---|---:|---|
| Lấy phần tử mảng theo chỉ số | O(1) | Kiểu cấu trúc và truy cập bộ nhớ |
| Cắt một đoạn mảng thành bản sao | O(k) | Số phần tử được sao chép |
| Tìm phần tử trong danh sách tuyến tính | O(n) | Có duyệt tuần tự hay không |
| Tra cứu bảng băm | O(1) kỳ vọng | Va chạm và tái băm |
| Sắp xếp n phần tử | O(n log n) | Bảo đảm của thư viện và bộ nhớ tạm |
| Nối hai chuỗi bất biến | O(tổng độ dài) | Có tạo chuỗi mới hay không |

Đây là các dạng điển hình, không phải hợp đồng chung cho mọi ngôn ngữ. Cần kiểm tra tài liệu của API và phiên bản runtime thực tế.

## 3. Sao chép nông, sao chép sâu và truyền tham chiếu

Một thao tác sao chép có thể mang nhiều ý nghĩa.

**Sao chép nông (shallow copy)** tạo vùng chứa mới nhưng các phần tử bên trong có thể vẫn trỏ đến cùng đối tượng. Nếu vùng chứa có n tham chiếu, việc sao chép thường cần O(n) thời gian và O(n) bộ nhớ cho các tham chiếu mới.

**Sao chép sâu (deep copy)** tiếp tục sao chép các đối tượng được tham chiếu. Chi phí phụ thuộc tổng kích thước của đồ thị đối tượng có thể đi tới, không chỉ số phần tử ở lớp ngoài.

**Truyền tham chiếu hoặc mượn (reference/borrow)** thường chuyển một tham chiếu hoặc quyền truy cập thay vì sao chép toàn bộ dữ liệu. Tuy nhiên, phải xét quy tắc sở hữu, vòng đời và khả năng thay đổi dữ liệu.

Ví dụ trong các ngôn ngữ:

- Trong Python, gán biến thường tạo thêm một tham chiếu đến đối tượng; slicing một list tạo list mới chứa các tham chiếu được sao chép.
- Trong C++, truyền một vector theo giá trị có thể sao chép toàn bộ phần tử; truyền bằng const reference tránh bản sao đó.
- Trong Rust, move có thể chuyển quyền sở hữu mà không sao chép toàn bộ nội dung; gọi clone có thể sao chép dữ liệu tùy kiểu.

Không được suy luận “truyền tham số” luôn là O(1) hoặc luôn là O(n). Cần xét ngữ nghĩa của ngôn ngữ và kiểu dữ liệu cụ thể.

## 4. Chi phí ẩn của slicing và tạo view

Giả sử mảng có n phần tử. Lấy một đoạn dài k có thể được cài đặt theo hai cách:

- Tạo bản sao chứa k phần tử: thời gian O(k), bộ nhớ mới O(k).
- Tạo view gồm tham chiếu đến mảng gốc cùng hai chỉ số biên: thường O(1) để tạo view, nhưng view giữ mảng gốc còn sống.

View tiết kiệm sao chép nhưng có thể kéo dài vòng đời của vùng dữ liệu lớn. Nếu chỉ giữ một đoạn nhỏ của một mảng rất lớn, mảng gốc vẫn có thể chưa được giải phóng.

Vì vậy, cần phân biệt chi phí tạo view với chi phí lưu giữ dữ liệu mà view tham chiếu. Một view không nhất thiết làm tăng bộ nhớ ngay khi tạo, nhưng có thể làm tăng peak live memory trong toàn chương trình.

## 5. Cấp phát và khởi tạo vùng nhớ

Cấp phát vùng nhớ không phải lúc nào cũng là một thao tác hằng số theo chi phí thực tế.

Ví dụ, tạo một mảng gồm n phần tử có thể bao gồm:

1. Tìm một vùng nhớ đủ lớn.
2. Cập nhật metadata của bộ cấp phát.
3. Khởi tạo các phần tử về giá trị mặc định nếu ngôn ngữ hoặc API yêu cầu.
4. Cập nhật cấu trúc quản lý đối tượng.
5. Có thể yêu cầu hệ điều hành cấp trang bộ nhớ khi vùng mới được sử dụng lần đầu.

Nếu phải khởi tạo n ô, riêng phần ghi giá trị ban đầu đã tốn O(n) thao tác. Một API cấp phát vùng nhớ chưa khởi tạo có thể có chi phí khác, nhưng chương trình phải tự bảo đảm không đọc dữ liệu chưa được khởi tạo.

Khi đo thực nghiệm, cần xác định thời gian cấp phát, khởi tạo và lần chạm bộ nhớ đầu tiên có nằm trong vùng đo hay không.

## 6. Mảng động, append và cấp phát lại

Mảng động thường tăng sức chứa khi đầy. Nếu sức chứa tăng gấp đôi, một lần append ở thời điểm đầy có thể phải:

- Cấp phát vùng mới.
- Sao chép n phần tử cũ.
- Ghi phần tử mới.
- Giải phóng hoặc bỏ vùng cũ sau khi hoàn tất.

Một lần append riêng lẻ có thể tốn O(n). Nhưng trên m lần append, tổng số phần tử được sao chép là O(m), nên chi phí append khấu hao là O(1).

Điều này nhắc ta rằng cần phân biệt:

- Chi phí của một lần cấp phát lại.
- Số lần cấp phát lại.
- Tổng số phần tử được sao chép qua toàn bộ chuỗi thao tác.
- Lượng bộ nhớ sống cực đại trong lúc vùng cũ và mới cùng tồn tại.

Nếu chỉ nhìn một lần append hoặc chỉ đếm số lời gọi append, ta có thể bỏ sót chi phí cấp phát lại.

## 7. Nối chuỗi bất biến trong vòng lặp

Một lỗi thường gặp là nối chuỗi bất biến liên tục:

~~~python
result = ""
for part in parts:
    result = result + part
~~~

Vì chuỗi bất biến, mỗi lần nối có thể tạo chuỗi mới và sao chép nội dung cũ cùng phần mới. Nếu có n phần và mỗi phần dài một ký tự, tổng số ký tự phải sao chép có thể là:

\[
1+2+\cdots+n=\frac{n(n+1)}2=\Theta(n^2)
\]

Dùng một bộ dựng chuỗi hoặc buffer có thể giảm chi phí xuống O(L), với L là tổng độ dài đầu ra:

~~~python
result = "".join(parts)
~~~

Trong ví dụ này, thao tác join có thể tính trước tổng độ dài và tạo vùng kết quả một lần. Hợp đồng cụ thể vẫn phụ thuộc ngôn ngữ và thư viện.

## 8. Nối danh sách và sao chép lặp lại

Một tình huống tương tự xảy ra khi tạo danh sách kết quả bằng phép cộng danh sách:

~~~python
result = []
for item in items:
    if keep(item):
        result = result + [item]
~~~

Phép cộng danh sách tạo danh sách mới và sao chép các phần tử hiện có. Nếu có r phần tử được giữ lại, số tham chiếu phải sao chép có thể là:

\[
0+1+2+\cdots+(r-1)=\Theta(r^2)
\]

Nếu thay bằng append:

~~~python
result = []
for item in items:
    if keep(item):
        result.append(item)
~~~

thì append trên mảng động có chi phí O(1) khấu hao, nên tổng chi phí xây dựng kết quả là O(n) kỳ vọng hoặc khấu hao, ngoài chi phí của hàm keep.

Hai đoạn mã có cùng ý tưởng logic nhưng có thể có độ phức tạp rất khác vì một đoạn tạo bản sao ở mỗi vòng.

## 9. Slicing trong thuật toán chia để trị

Xét merge sort viết bằng cách cắt mảng thành hai bản sao:

~~~python
def merge_sort(values):
    if len(values) <= 1:
        return values

    mid = len(values) // 2
    left = merge_sort(values[:mid])
    right = merge_sort(values[mid:])
    return merge(left, right)
~~~

Mỗi lời gọi tạo hai lát cắt. Ở một mức đệ quy, tổng số phần tử được sao chép trên tất cả lát cắt là O(n). Có O(log n) mức, nên tổng công việc sao chép có thể là:

\[
O(n\log n)
\]

Phần trộn cũng tốn O(n log n), do đó thời gian vẫn là O(n log n), nhưng slicing tạo thêm lượng cấp phát và sao chép đáng kể.

Có thể tránh các lát cắt bằng cách truyền chỉ số đầu và cuối vào cùng mảng, hoặc dùng một buffer phụ được cấp phát trước. Cách này giảm bản sao lặp lại và giúp kiểm soát bộ nhớ rõ hơn.

Với cách triển khai dùng slicing, tổng lượng cấp phát tích lũy có thể là O(n log n) phần tử, trong khi bộ nhớ sống cực đại có thể vẫn là O(n) nếu các vùng con được giải phóng đúng thời điểm. Không được đồng nhất hai đại lượng này.

## 10. Lời gọi thư viện nằm trong vòng lặp

Một lời gọi thư viện có thể thay đổi độ phức tạp khi đặt bên trong vòng lặp.

Ví dụ:

~~~python
for item in items:
    if item in allowed_list:
        process(item)
~~~

Nếu allowed_list có m phần tử, phép kiểm tra membership trên list có thể tốn O(m). Với n phần tử đầu vào, phần kiểm tra có thể tốn O(nm).

Nếu xây dựng một set trước:

~~~python
allowed = set(allowed_list)
for item in items:
    if item in allowed:
        process(item)
~~~

thì việc xây set thường tốn O(m) kỳ vọng, còn mỗi phép tra cứu có O(1) kỳ vọng. Tổng phần tìm kiếm có thể giảm xuống O(n + m) kỳ vọng, đổi lại cần O(m) bộ nhớ phụ.

Kết quả phụ thuộc giả định băm, chi phí hash và equality của phần tử. Nếu hash hoặc so sánh tùy biến có chi phí lớn, cần tính chi phí đó riêng.

## 11. Bảng băm, tái băm và chi phí khấu hao

Bảng băm thường cung cấp thao tác tìm, thêm và xóa O(1) kỳ vọng. Nhưng khi số phần tử tăng đến ngưỡng tải, bảng có thể phải cấp phát vùng mới và phân phối lại các phần tử.

Một lần rehash có thể tốn O(n), nhưng nếu sức chứa tăng theo cấp số nhân, tổng chi phí rehash trên một chuỗi chèn dài có thể được phân bổ khấu hao thành O(1) cho mỗi lần chèn.

Khi phân tích mã nguồn, hãy xem:

- Hệ số tải (load factor) kích hoạt rehash.
- Cách tăng sức chứa.
- Có thể reserve trước dung lượng không.
- Hash và equality có chi phí phụ thuộc kích thước khóa không.
- Thao tác chèn có thể gọi cấp phát hoặc sao chép đối tượng hay không.

Cận expected O(1) của bảng băm và cận amortized O(1) của rehash là hai bảo đảm khác nhau. Cần nêu cả hai nếu thuật toán phụ thuộc vào chúng.

## 12. Ví dụ tổng hợp: lọc, sắp xếp và loại trùng

Xét hàm nhận danh sách values, chỉ giữ những phần tử thuộc allowed, sắp xếp và loại trùng:

~~~python
def unique_allowed(values, allowed):
    result = []

    for x in values:
        if x in allowed:
            result = result + [x]

    result.sort()

    unique = []
    for x in result:
        if not unique or unique[-1] != x:
            unique.append(x)

    return unique
~~~

Gọi n là số phần tử của values, m là số phần tử của allowed và r là số phần tử được giữ lại.

Nếu allowed là list:

- Có n phép kiểm tra membership, mỗi phép có thể O(m): tổng O(nm).
- Dùng result + [x] lặp lại có thể sao chép tổng cộng Θ(r²) phần tử.
- Sắp xếp r phần tử tốn O(r log r).
- Duyệt để loại trùng tốn O(r).

Tổng thời gian có cận dạng:

\[
O(nm+r^2+r\log r)
\]

Nếu thay allowed bằng set và dùng append:

- Tạo set tốn O(m) kỳ vọng.
- Tra cứu n lần tốn O(n) kỳ vọng.
- Append r phần tử tốn O(r) khấu hao.
- Sắp xếp tốn O(r log r).
- Loại trùng tốn O(r).

Tổng thời gian trở thành:

\[
O(m+n+r\log r)
\]

theo kỳ vọng và khấu hao của các cấu trúc được dùng.

Bộ nhớ phụ gồm set O(m), danh sách kết quả O(r), và bộ nhớ tạm của sort tùy thư viện. Nếu giữ đồng thời tất cả các cấu trúc, peak memory có thể là O(m+r), ngoài vùng dữ liệu đầu vào.

## 13. Peak memory và tổng cấp phát

Hai chương trình có thể có cùng peak memory nhưng khác tổng lượng cấp phát.

Ví dụ, chương trình A cấp phát một buffer n phần tử và tái sử dụng nó trong mọi vòng. Chương trình B tạo buffer mới n phần tử trong mỗi vòng rồi bỏ buffer cũ.

Nếu mỗi vòng đều giải phóng buffer cũ trước khi tạo buffer mới, peak memory có thể là O(n) ở cả hai chương trình. Nhưng sau q vòng:

- A có thể chỉ cấp phát O(n) byte một lần.
- B có thể đã cấp phát tổng cộng O(qn) byte.

Tổng cấp phát lớn có thể làm tăng áp lực lên allocator, garbage collector và hệ thống bộ nhớ, dù peak memory không tăng tương ứng.

Khi phân tích bộ nhớ, nên báo cáo riêng:

- Peak live bytes.
- Tổng bytes được cấp phát.
- Số lần cấp phát và giải phóng.
- Số lần garbage collection hoặc thời gian thu gom.
- Bộ nhớ tạm của thư viện.

## 14. Chi phí ẩn của iterator, generator và chuyển kiểu

Một API có thể trả về iterator thay vì tạo ngay toàn bộ danh sách. Iterator giúp tránh materialize toàn bộ dữ liệu, nhưng mỗi lần next vẫn có thể thực hiện công việc như đọc, chuyển kiểu, giải mã hoặc gọi hàm.

Các điểm cần kiểm tra:

- Iterator có thực sự lazy hay đã tạo dữ liệu trước?
- Mỗi lần duyệt có tiêu thụ iterator không?
- Có thể duyệt lại hay phải tạo iterator mới?
- Hàm map/filter trả iterator hay list?
- Chuyển kiểu có tạo bản sao hoặc đối tượng mới không?
- Serialization/deserialization có xử lý toàn bộ nội dung không?

Một pipeline lazy có thể giảm bộ nhớ cực đại, nhưng không tự động giảm tổng số phép tính. Nếu cùng một iterator bị duyệt nhiều lần qua các bản sao hoặc được materialize ở giữa, chi phí có thể tăng.

## 15. Quy trình đọc mã và lập bảng chi phí

Khi phân tích một hàm có thư viện và cấp phát ẩn, hãy thực hiện:

1. **Xác định kích thước:** n, m, độ dài chuỗi, kích thước phần tử và kích thước đối tượng.
2. **Liệt kê lời gọi thư viện:** tra cứu hợp đồng thời gian, bộ nhớ và ngữ nghĩa thay đổi dữ liệu.
3. **Đánh dấu thao tác sao chép:** slicing, concat, truyền theo giá trị, clone, deep copy và chuyển đổi.
4. **Đánh dấu cấp phát:** tạo mảng, đối tượng, buffer, resize, rehash và vùng tạm.
5. **Đếm tần suất:** lời gọi nằm trong vòng lặp hoặc đệ quy bao nhiêu lần?
6. **Tính chi phí mỗi lần:** dùng worst-case, expected hoặc amortized đúng với API.
7. **Cộng chi phí:** giữ các tham số r, m hoặc kích thước phần tử nếu chúng có thể tăng.
8. **Tính bộ nhớ sống:** xác định những cấu trúc nào cùng tồn tại.
9. **Tính tổng cấp phát:** cộng các buffer được tạo qua toàn bộ lần chạy.
10. **Kiểm tra runtime:** garbage collection, allocator, lazy evaluation và chi phí đồng bộ.
11. **Đối chiếu thực nghiệm:** dùng profiler thời gian và profiler cấp phát để xác nhận giả định.

Có thể lập bảng để không bỏ sót:

| Thành phần | Số lần | Chi phí mỗi lần | Tổng |
|---|---:|---:|---:|
| Duyệt đầu vào | n | O(1) | O(n) |
| Membership trong list | n | O(m) | O(nm) |
| Nối danh sách bằng phép cộng | r | O(kích thước hiện tại) | O(r²) |
| Sắp xếp kết quả | 1 | O(r log r) | O(r log r) |
| Loại trùng sau sắp xếp | 1 lượt | O(r) | O(r) |

Bảng là mô hình ví dụ; phải thay chi phí theo đúng kiểu dữ liệu và thư viện thực tế.

## 16. Những lỗi thường gặp

- **Chỉ đếm vòng lặp ngoài:** một lời gọi thư viện trong vòng lặp có thể tốn O(n) hoặc O(n log n).
- **Coi slicing là O(1):** slicing tạo bản sao thường phải sao chép từng phần tử hoặc tham chiếu.
- **Nhầm gán tham chiếu với sao chép:** ngữ nghĩa khác nhau giữa ngôn ngữ và kiểu dữ liệu.
- **Bỏ qua phép nối bất biến:** nối chuỗi hoặc danh sách lặp lại có thể tạo tổng chi phí bậc hai.
- **Bỏ qua khởi tạo:** tạo mảng và đặt giá trị mặc định có thể tốn O(n).
- **Đếm append là O(1) worst-case:** append trên mảng động thường chỉ có O(1) khấu hao.
- **Nhầm peak memory với tổng cấp phát:** buffer tạm có thể được tạo và bỏ nhiều lần.
- **Bỏ qua rehash:** bảng băm có thể có một lần chèn O(n) khi mở rộng.
- **Không đọc hợp đồng API:** một hàm có thể trả bản sao, view, iterator hoặc dữ liệu đã materialize.
- **Không tính chi phí phần tử:** sao chép n đối tượng có kích thước biến đổi không nhất thiết chỉ tốn O(n) byte.

## 17. Ghi nhớ

Phân tích một thuật toán trong mã nguồn thực tế phải tính cả logic, lời gọi thư viện, sao chép, cấp phát, khởi tạo và chi phí runtime. Một dòng code ngắn có thể duyệt toàn bộ cấu trúc, tạo bản sao hoặc cấp phát buffer mới.

Hãy phân biệt thời gian của một thao tác với tổng chi phí của chuỗi thao tác, worst-case với expected/amortized, peak memory với tổng cấp phát. Khi chưa biết hợp đồng của API, không nên tự gán chi phí O(1); hãy kiểm tra ngữ nghĩa của thư viện và xác nhận bằng profiling khi cần.
