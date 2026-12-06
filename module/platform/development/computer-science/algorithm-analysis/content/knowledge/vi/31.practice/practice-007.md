# Phân tích một thuật toán có thư viện, sao chép và cấp phát ẩn

Khi phân tích một thuật toán được cài đặt bằng thư viện, chi phí không chỉ nằm trong những vòng lặp mà người viết nhìn thấy. Một lời gọi API có thể duyệt toàn bộ cấu trúc dữ liệu, sao chép một vùng nhớ, chuyển đổi kiểu, tạo đối tượng tạm, mở rộng dung lượng container hoặc gọi một hàm so sánh nhiều lần. Những thao tác này có thể làm thay đổi cả thời gian chạy lẫn bộ nhớ cực đại.

Muốn đánh giá đúng, cần xem thuật toán như một chuỗi thao tác qua nhiều lớp: mã ứng dụng, API thư viện, cấu trúc dữ liệu, runtime và bộ cấp phát. Mỗi lớp có thể thêm chi phí cố định hoặc chi phí phụ thuộc kích thước dữ liệu. Phân tích phải xác định kích thước thực sự được xử lý ở mỗi lời gọi, ngữ nghĩa sở hữu và sao chép của API, vòng đời đối tượng tạm, cùng các bảo đảm độ phức tạp mà thư viện công bố.

Bài học thuộc chương **Thực hành tổng hợp** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Phân rã chi phí của một thuật toán thành chi phí ứng dụng, thư viện, runtime và bộ cấp phát.
- Đọc hợp đồng API để xác định thao tác có sao chép, tạo view hay chỉ chuyển tham chiếu.
- Nhận diện sao chép ngầm do truyền tham trị, slicing, chuyển kiểu, serialization và nối chuỗi.
- Phân tích chi phí tăng dung lượng container và phân biệt chi phí khấu hao với chi phí của một lần gọi.
- Tính tổng chi phí khi một thao tác thư viện được gọi trong vòng lặp hoặc đệ quy.
- Ước lượng tổng lượng cấp phát, bộ nhớ sống cực đại và bộ nhớ phụ.
- Dùng profiler, allocation trace và benchmark đối chứng để kiểm tra mô hình.

## 1. Vì sao mã ngắn có thể tốn nhiều chi phí?

Một dòng mã có thể che giấu một vòng lặp hoặc một lần cấp phát lớn. Ví dụ:

~~~text
result = sort(records)
~~~

Để phân tích dòng này, cần biết:

- Hàm sort có sắp xếp tại chỗ hay tạo bản sao?
- Thuật toán sắp xếp có bảo đảm thời gian nào?
- Có cần vùng nhớ phụ không?
- Bộ so sánh được gọi bao nhiêu lần?
- Một lần so sánh có chi phí hằng số hay phụ thuộc độ dài khóa?
- Có chuyển đổi hoặc chuẩn hóa dữ liệu trước khi so sánh không?

Tương tự, một lời gọi:

~~~text
part = data[left:right]
process(part)
~~~

có thể truyền một view nhẹ hoặc tạo một bản sao của toàn bộ đoạn dữ liệu. Hai cách có thể cho cùng kết quả logic nhưng có chi phí thời gian và bộ nhớ khác nhau.

Số dòng mã, số toán tử hoặc số lời gọi hàm không phải thước đo đáng tin cậy cho độ phức tạp. Cần truy tìm công việc thực sự mà mỗi thao tác thực hiện.

## 2. Mô hình chi phí qua nhiều lớp

Có thể phân tích một lần chạy bằng cách chia thành các nhóm:

\[
T(n)=T_{\mathrm{app}}(n)
+T_{\mathrm{library}}(n)
+T_{\mathrm{runtime}}(n)
+T_{\mathrm{memory}}(n)
+T_{\mathrm{I/O}}(n)
\]

Trong đó:

- \(T_{\mathrm{app}}\): vòng lặp, nhánh, tính toán và điều phối do mã ứng dụng thực hiện.
- \(T_{\mathrm{library}}\): duyệt dữ liệu, so sánh, sao chép hoặc biến đổi do thư viện thực hiện.
- \(T_{\mathrm{runtime}}\): dispatch, boxing, quản lý đối tượng, garbage collection hoặc cơ chế runtime khác.
- \(T_{\mathrm{memory}}\): cấp phát, giải phóng, khởi tạo, di chuyển dữ liệu và tác động của cache.
- \(T_{\mathrm{I/O}}\): đọc, ghi, serialization và truyền dữ liệu.

Đây là cách phân loại để lập mô hình. Trong chương trình thật, một số chi phí chồng lấp nhau; chẳng hạn CPU có thể tính toán trong khi thiết bị I/O hoạt động. Khi đo thời gian tường, không phải lúc nào cũng cộng trực tiếp các thành phần độc lập như trên.

Một API có thể có chi phí cố định nhỏ nhưng chi phí theo dữ liệu lớn:

\[
T_{\mathrm{call}}(m)=c_0+c_1m
\]

với \(m\) là số phần tử hoặc số byte mà API xử lý. Nếu API được gọi \(n\) lần với \(m=\Theta(n)\), tổng chi phí có thể là \(\Theta(n^2)\), dù mỗi lời gọi nhìn riêng chỉ là một dòng.

## 3. Đọc hợp đồng API trước khi phân tích

Tài liệu API và hợp đồng thư viện cần trả lời những câu hỏi:

1. Đầu vào được nhận theo tham chiếu, theo giá trị hay qua một handle?
2. Hàm có tạo bản sao hay chỉ giữ tham chiếu?
3. Kết quả là dữ liệu mới, view hay iterator?
4. Hàm có sửa đổi đầu vào không?
5. Có thể cấp phát lại hoặc mở rộng container không?
6. Độ phức tạp được bảo đảm là worst-case, expected hay amortized?
7. Có điều kiện nào làm thuật toán đổi nhánh hoặc đổi cách triển khai?
8. Hàm có thể gọi callback, comparator hoặc user-defined conversion không?

Không nên suy ra ngữ nghĩa chỉ từ tên hàm. Tên như **subarray**, **slice**, **copy**, **span**, **view** hoặc **toList** có thể có ý nghĩa khác nhau giữa các thư viện. Hãy đọc tài liệu của đúng phiên bản và kiểu dữ liệu đang dùng.

### 3.1. View và copy

Một view biểu diễn một vùng hoặc đoạn dữ liệu hiện có mà không nhất thiết nhân bản payload. Tạo view thường có chi phí hằng số hoặc phụ thuộc số chiều/metadata, nhưng truy cập qua view vẫn có thể chịu chi phí kiểm tra biên hoặc tính địa chỉ.

Một copy tạo vùng lưu trữ mới và sao chép các phần tử. Nếu đoạn có \(m\) phần tử, chi phí thường ít nhất là:

\[
T_{\mathrm{copy}}(m)=\Theta(m)
\]

với dữ liệu có kích thước cố định mỗi phần tử. Bộ nhớ mới cũng là \(\Theta(m)\), chưa tính overhead của allocator.

View có thể giữ tham chiếu đến một đối tượng lớn hơn cần thiết. Ví dụ, một view nhỏ trỏ vào một mảng rất lớn có thể khiến mảng gốc vẫn sống. Do đó view giảm copy nhưng không luôn giảm peak live memory.

## 4. Truyền tham số và ngữ nghĩa sao chép

Cách truyền tham số phụ thuộc ngôn ngữ và kiểu dữ liệu:

- **Truyền tham chiếu:** hàm nhận quyền truy cập đến đối tượng hiện có; không nhất thiết sao chép payload.
- **Truyền giá trị:** giá trị tham số được tạo riêng. Nếu giá trị là một container sở hữu dữ liệu, thao tác này có thể sao chép nhiều phần tử.
- **Chuyển quyền sở hữu hoặc move:** có thể chuyển handle/buffer mà không sao chép payload, nhưng chi phí phụ thuộc kiểu và hợp đồng.
- **Clone/deep copy:** tạo bản sao nông hoặc sâu theo định nghĩa của API.

Không thể suy ra chi phí chỉ từ cụm từ “truyền giá trị”. Ví dụ, trong Java, một tham chiếu đối tượng được truyền bằng giá trị nhưng đối tượng không tự động được sao chép. Trong C++, truyền một vector theo giá trị thường sao chép các phần tử nếu không được move hoặc tối ưu theo cách khác. Trong Python, phép gán tên biến thường tạo thêm tham chiếu, còn slicing một list tạo list mới chứa các tham chiếu phần tử.

### 4.1. Ví dụ truyền container theo giá trị

~~~text
function summarize(items):
    total = 0
    for x in items:
        total += x
    return total

summarize(large_vector)
~~~

Nếu lời gọi tạo bản sao sâu hoặc bản sao container có \(n\) phần tử:

\[
T(n)=\Theta(n)\text{ cho copy}+\Theta(n)\text{ cho scan}
=\Theta(n)
\]

Bậc thời gian vẫn là tuyến tính, nhưng hằng số và lượng cấp phát tăng đáng kể. Nếu hàm được gọi \(n\) lần trên container kích thước \(n\), phần copy có thể làm tổng chi phí thành \(\Theta(n^2)\).

### 4.2. Copy nông và copy sâu

Copy nông thường tạo container mới nhưng giữ lại các tham chiếu đến phần tử hoặc đối tượng con. Copy sâu đệ quy tạo bản sao của các đối tượng con theo quy tắc thư viện.

Nếu container có \(n\) phần tử, copy nông thường tốn \(\Theta(n)\) để sao chép các slot hoặc tham chiếu. Copy sâu có thể tốn nhiều hơn:

\[
T_{\mathrm{deep}}=
\Theta(\text{số đối tượng và tổng kích thước dữ liệu được duyệt})
\]

Nếu đồ thị đối tượng có chia sẻ hoặc chu trình, chi phí còn phụ thuộc cách triển khai xử lý danh tính và tham chiếu đã gặp.

## 5. Slicing và sao chép đoạn dữ liệu

Một thao tác lấy đoạn có thể tạo view hoặc copy:

~~~text
for i = 0 to n - 1:
    process(data[i:n])
~~~

Giả sử mỗi slicing sao chép \(m=n-i\) phần tử:

\[
\sum_{i=0}^{n-1}(n-i)
=n+(n-1)+\cdots+1
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Ngay cả khi process chỉ làm công việc hằng số trên mỗi đoạn, tổng chi phí tạo các bản sao vẫn là \(\Theta(n^2)\).

Nếu slicing tạo view, riêng chi phí tạo view có thể là \(\Theta(n)\) cho toàn vòng lặp. Tuy nhiên, nếu process duyệt từng đoạn, chi phí duyệt vẫn có thể là \(\Theta(n^2)\). Phải phân tích cả thao tác tạo đoạn lẫn thao tác sử dụng đoạn.

## 6. Chuyển đổi kiểu và biểu diễn dữ liệu

Một lời gọi chuyển đổi có thể chỉ thay cách diễn giải dữ liệu, hoặc tạo một vùng lưu trữ mới.

Ví dụ:

- Chuyển số nguyên sang số thực.
- Chuyển chuỗi UTF-8 sang chuỗi UTF-16.
- Chuyển mảng số nguyên thành danh sách đối tượng.
- Chuyển cấu trúc dữ liệu thành JSON.
- Chuyển dữ liệu giữa CPU và GPU.
- Chuyển dữ liệu giữa kiểu dữ liệu của thư viện và kiểu dữ liệu của FFI.

Nếu cần duyệt \(n\) phần tử và tạo biểu diễn mới cho mỗi phần tử, chi phí thường là \(\Theta(n)\). Nếu kích thước biểu diễn phụ thuộc nội dung, cần dùng tổng số byte thực tế:

\[
T_{\mathrm{convert}}=\Theta\left(\sum_{i=1}^{n}s_i\right)
\]

với \(s_i\) là kích thước dữ liệu cần đọc/ghi hoặc chuyển đổi cho phần tử thứ \(i\).

Không phải mọi cast đều copy. Một phép ép kiểu có thể chỉ thay đổi kiểu nhìn thấy ở thời điểm biên dịch; một phép chuyển đổi định dạng có thể phải duyệt và ghi lại toàn bộ dữ liệu. Cần xem hợp đồng và cách triển khai cụ thể.

## 7. Nối chuỗi và đối tượng bất biến

Với kiểu chuỗi bất biến, phép nối có thể tạo chuỗi mới. Nếu mỗi lần nối phải sao chép toàn bộ nội dung cũ cùng phần mới, việc nối lặp:

~~~text
s = ""
for piece in pieces:
    s = s + piece
~~~

có thể sao chép tổng số ký tự:

\[
1+2+\cdots+n=\Theta(n^2)
\]

trong trường hợp mỗi piece có độ dài hằng số.

Một builder hoặc buffer có thể gom các phần trước rồi tạo chuỗi cuối cùng một lần. Khi tổng độ dài đầu ra là \(N\), chi phí có thể gần:

\[
T(N)=\Theta(N)
\]

và bộ nhớ tạm cũng thường là \(\Theta(N)\). Chi tiết phụ thuộc API: builder có thể tăng dung lượng theo cấp số nhân, còn bước chuyển thành chuỗi cuối có thể cần thêm một bản sao.

## 8. Container tăng dung lượng và chi phí khấu hao

Container dạng mảng động thường giữ:

- size: số phần tử đang chứa.
- capacity: số phần tử có thể chứa trước khi cần tăng vùng lưu trữ.

Khi thêm phần tử và capacity đã đầy, container có thể cấp phát vùng lớn hơn, di chuyển hoặc sao chép các phần tử cũ, rồi giải phóng vùng cũ.

Nếu capacity tăng theo cấp số nhân, chẳng hạn nhân với một hệ số \(\gamma>1\), một lần append thông thường có chi phí khấu hao \(O(1)\), dù một lần tăng dung lượng riêng lẻ có thể tốn \(\Theta(n)\).

Với \(n\) lần thêm:

\[
T_{\mathrm{append\ sequence}}(n)=\Theta(n)
\]

trong mô hình tăng dung lượng hình học và chi phí di chuyển mỗi phần tử là hằng số.

### 8.1. Peak trong lúc tăng dung lượng

Giả sử vùng cũ có capacity \(c\), vùng mới có capacity \(2c\). Trong lúc cấp phát vùng mới và di chuyển phần tử, cả hai vùng có thể cùng tồn tại:

\[
M_{\mathrm{temporary}}\approx c+2c=3c
\]

Sau khi giải phóng vùng cũ, vùng lưu trữ còn lại có dung lượng \(2c\). Do đó peak tạm thời có thể lớn hơn bộ nhớ container sau khi append hoàn tất.

Con số cụ thể phụ thuộc allocator, kiểu phần tử, khả năng mở rộng tại chỗ và cách container thực hiện move/copy. Nhưng khi phân tích peak, không được chỉ tính capacity cuối cùng.

### 8.2. Reserve và preallocation

Nếu biết trước số phần tử gần đúng, reserve hoặc preallocate có thể giảm số lần tăng dung lượng và di chuyển dữ liệu.

Đánh đổi:

- Giảm allocation event và chi phí reallocation.
- Có thể giữ vùng nhớ lớn hơn mức sử dụng thực tế.
- Nếu dự đoán sai, reserve quá lớn làm tăng peak hoặc lãng phí bộ nhớ.

## 9. Iterator, generator và materialization

Một iterator hoặc generator thường tạo ra giá trị từng phần khi được tiêu thụ. Nó có thể tránh lưu toàn bộ kết quả trung gian:

~~~text
values = map(transform, source)
for value in values:
    consume(value)
~~~

Nếu map là lazy, các phần tử được tạo khi vòng lặp yêu cầu. Bộ nhớ phụ có thể chỉ gồm trạng thái iterator và phần tử hiện tại, ngoài bộ nhớ của nguồn và consumer.

Ngược lại, materialization chuyển toàn bộ kết quả thành container:

~~~text
values = list(map(transform, source))
~~~

Nếu có \(n\) kết quả, container mới thường cần \(\Theta(n)\) bộ nhớ và quá trình tạo có \(\Theta(n)\) công việc.

Lazy evaluation không bảo đảm luôn nhanh hơn. Nó có thể:

- Tạo thêm chi phí dispatch cho mỗi phần tử.
- Làm khó tối ưu vector hóa hoặc truy cập tuần tự.
- Giữ nguồn dữ liệu sống lâu hơn.
- Lặp lại phép tính nếu iterator bị tiêu thụ nhiều lần hoặc pipeline được dựng lại.

Phải kiểm tra pipeline có được tiêu thụ một lần hay nhiều lần, và các phép biến đổi có được cache hay thực hiện lại.

## 10. Serialization và sao chép qua ranh giới

Khi gửi dữ liệu qua mạng, ghi tệp hoặc gọi một tiến trình khác, dữ liệu thường cần được tuần tự hóa (serialization):

1. Duyệt cấu trúc đối tượng.
2. Mã hóa trường và kiểu dữ liệu.
3. Tạo buffer hoặc chuỗi byte.
4. Truyền hoặc ghi buffer.
5. Ở đầu nhận, phân tích và tạo lại cấu trúc đối tượng.

Nếu tổng kích thước biểu diễn là \(S\) byte, chi phí mã hóa và giải mã thường ít nhất tỷ lệ với lượng dữ liệu cần đọc/ghi:

\[
T_{\mathrm{serialize}}=\Theta(S)
\]

Trong thực tế còn có chi phí cấp phát buffer, metadata, nén, kiểm tra schema và truyền I/O.

Nếu hệ thống tạo đồng thời cả đối tượng gốc, buffer đã mã hóa và đối tượng đã giải mã, peak memory có thể gần tổng kích thước của các biểu diễn đang sống. Zero-copy hoặc streaming có thể giảm một số bản sao nhưng đòi hỏi quản lý vòng đời và định dạng phù hợp.

## 11. Callback, comparator và hàm người dùng

Một API thư viện có thể gọi lại hàm do ứng dụng cung cấp. Ví dụ, sort gọi comparator nhiều lần:

~~~text
sort(items, compare)
~~~

Nếu sort thực hiện \(O(n\log n)\) lần so sánh và mỗi lần compare tốn \(C(n)\), tổng chi phí có dạng:

\[
T(n)=O(n\log n\cdot C(n))
\]

Nếu comparator chỉ so sánh hai số nguyên cố định, \(C(n)=O(1)\). Nếu comparator chuẩn hóa hai chuỗi có độ dài trung bình \(m\), chi phí có thể là \(O(m)\) mỗi lần nếu không cache kết quả.

Tương tự:

- Hash map gọi hash function và equality comparator.
- Bộ lọc gọi predicate cho từng phần tử.
- Serializer gọi getter hoặc converter cho từng trường.
- Parser gọi callback cho từng token.

Khi thư viện công bố số lần callback, phải nhân với chi phí của callback. Không được mặc định hàm do người dùng cung cấp là hằng số.

## 12. Đệ quy và bản sao tham số

Một hàm đệ quy có thể tạo bản sao dữ liệu ở mỗi mức:

~~~text
function solve(items):
    if size(items) <= 1:
        return items
    left = copy(first_half(items))
    right = copy(second_half(items))
    return combine(solve(left), solve(right))
~~~

Nếu mỗi mức sao chép tổng cộng \(\Theta(n)\) phần tử qua các nhánh, hệ thức truy hồi có thể là:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n)
\]

Nếu việc chia đôi chỉ tạo view hoặc truyền chỉ số biên, chi phí chia có thể giảm, nhưng thuật toán vẫn có chi phí combine riêng.

Bộ nhớ cần xét theo thời gian sống của các nhánh. Nếu hai nửa cùng được giữ trong lúc lời gọi con chạy, tổng vùng dữ liệu sống ở một mức có thể là \(\Theta(n)\). Stack đệ quy có thêm \(\Theta(\log n)\) khung nếu độ sâu là logarithmic. Nếu mỗi lời gọi tạo bản sao mà caller vẫn giữ bản sao cho đến khi cả hai con hoàn tất, peak có thể khác với trường hợp truyền view.

## 13. Tính tổng chi phí của lời gọi thư viện trong vòng lặp

Giả sử vòng lặp chạy \(n\) lần và mỗi lần gọi API với đầu vào có kích thước \(m_i\). Nếu API có chi phí:

\[
T_{\mathrm{API}}(m)=\Theta(m)
\]

thì tổng:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}m_i\right)
\]

Không thể tự động kết luận \(\Theta(n^2)\) nếu chưa biết các \(m_i\).

Ba ví dụ:

### Trường hợp A: kích thước không đổi

\[
m_i=\Theta(1)
\quad\Rightarrow\quad
T(n)=\Theta(n)
\]

### Trường hợp B: kích thước tăng theo i

\[
m_i=i
\quad\Rightarrow\quad
T(n)=\sum_{i=1}^{n}i=\Theta(n^2)
\]

### Trường hợp C: kích thước giảm dần

\[
m_i=n-i+1
\quad\Rightarrow\quad
T(n)=\Theta(n^2)
\]

Việc gọi một hàm tuyến tính \(n\) lần không tự nói lên tổng chi phí; cần biết kích thước dữ liệu mỗi lần gọi.

## 14. Bảng kiểm tra các thao tác có thể ẩn chi phí

| Thao tác | Chi phí thường gặp | Câu hỏi cần xác minh |
|---|---|---|
| Truyền container theo giá trị | Copy \(\Theta(n)\) | Có sao chép payload không? |
| Slicing | Copy \(\Theta(m)\) hoặc view \(O(1)\) | Kết quả có vùng nhớ riêng không? |
| Clone sâu | Theo tổng kích thước đồ thị đối tượng | Có duyệt đệ quy đối tượng con không? |
| Chuyển định dạng | Theo số byte/phần tử | Có tạo buffer mới không? |
| Nối chuỗi bất biến lặp lại | Có thể \(\Theta(n^2)\) | Có sao chép nội dung cũ mỗi lần không? |
| Append vào mảng động | \(O(1)\) khấu hao, có lần \(\Theta(n)\) | Chính sách tăng capacity là gì? |
| Materialize iterator | Thường \(\Theta(n)\) thời gian và bộ nhớ | Có cần giữ toàn bộ kết quả không? |
| Serialization | Theo kích thước biểu diễn | Có bản sao trung gian hoặc nén không? |
| Sort với comparator | \(O(n\log n)\) lần gọi trong mô hình thông dụng | Comparator tốn bao nhiêu? |
| Hash map | Phụ thuộc hash, equality và phân bố | Hash có hằng số không, có collision không? |
| Đệ quy chia mảng | Phụ thuộc copy hay view | Bản sao sống trong bao lâu? |
| Chuyển CPU/GPU | Theo byte truyền và đồng bộ | Có copy qua bus và chờ kernel không? |

Các bậc trong bảng là mô hình phổ biến, không thay thế hợp đồng của API cụ thể. Worst-case, expected và amortized có thể khác nhau.

## 15. Phân tích thời gian và bộ nhớ riêng biệt

Một thao tác copy \(m\) phần tử thường có:

\[
T_{\mathrm{copy}}(m)=\Theta(m)
\]

và tạo vùng mới:

\[
M_{\mathrm{new}}(m)=\Theta(m)
\]

Nhưng không nên kết luận peak memory tăng đúng \(m\) trong mọi trường hợp. Cần xét:

- Vùng cũ có còn sống không?
- Copy có ghi đè tại chỗ không?
- Allocator có thể tái sử dụng vùng cũ không?
- Có nhiều copy cùng tồn tại không?
- Đối tượng được giữ bởi cache, closure, iterator hoặc caller không?

Tổng lượng cấp phát có thể cộng qua các sự kiện:

\[
A(n)=\sum_i s_i
\]

Peak live memory là:

\[
L_{\max}(n)=\max_t\sum_{i\text{ còn sống tại }t}s_i
\]

Hai đại lượng này khác nhau. Một thuật toán có thể cấp phát tổng cộng \(\Theta(n^2)\) byte nhưng chỉ giữ \(\Theta(n)\) byte đồng thời nếu mỗi buffer được giải phóng trước lần kế tiếp.

## 16. Ví dụ tổng hợp: xử lý danh sách bản ghi

Xét đoạn mã giả:

~~~text
function report(records):
    output = []
    for record in records:
        normalized = normalize(copy(record))
        output.append(format(normalized))
    return sort(output, compare_by_key)
~~~

Giả sử có \(n\) bản ghi, mỗi bản ghi có kích thước payload trung bình \(s\), và kết quả định dạng có kích thước trung bình \(r\).

### 16.1. Phân tích từng thao tác

1. Tạo list output: ban đầu có thể chỉ tạo metadata và capacity nhỏ.
2. Duyệt records: có \(n\) lượt.
3. copy(record): nếu deep copy toàn bộ bản ghi, tổng chi phí có thể tỷ lệ với tổng kích thước đối tượng.
4. normalize: có thể duyệt và tạo chuỗi hoặc cấu trúc mới.
5. format: thường tạo một biểu diễn mới có tổng kích thước khoảng \(nr\).
6. append: chi phí khấu hao \(O(1)\) mỗi phần tử, nhưng có các lần tăng capacity.
7. sort: số lần so sánh thường ở bậc \(O(n\log n)\); comparator có thể đọc khóa hoặc chuẩn hóa chuỗi.

Nếu copy và normalize mỗi bản ghi có chi phí \(\Theta(s)\), còn format tạo \(r\) byte:

\[
T_{\mathrm{map}}(n)=\Theta(n(s+r))
\]

Nếu comparator có chi phí \(\Theta(r)\) và sort dùng \(O(n\log n)\) lần so sánh:

\[
T_{\mathrm{sort}}(n)=O(nr\log n)
\]

Tổng thời gian theo mô hình này:

\[
T(n)=O(ns+nr+nr\log n)
=O(nr\log n+ns)
\]

Nếu \(s,r\) là hằng số độc lập với \(n\), kết quả là \(O(n\log n)\). Nếu kích thước bản ghi hoặc chuỗi tăng theo \(n\), phải giữ các tham số đó trong biểu thức.

### 16.2. Phân tích peak memory

Trong lúc vòng lặp chạy, có thể đồng thời tồn tại:

- Danh sách records đầu vào.
- Bản copy và bản normalize của bản ghi hiện tại.
- Các chuỗi đã format nằm trong output.
- Buffer phụ của sort.

Nếu output giữ toàn bộ \(n\) chuỗi, phần này là \(\Theta(nr)\). Nếu sort cần buffer phụ tuyến tính theo số phần tử hoặc tổng byte, peak có thể tăng thêm một lượng cùng bậc. Nếu copy sâu chỉ sống trong một lượt, nó có thể chỉ thêm \(\Theta(s)\) tại một thời điểm; nếu các bản copy bị giữ trong output hoặc cache, tổng live memory có thể lớn hơn.

Do đó, cần vẽ vòng đời đối tượng hoặc chụp heap snapshot để xác định vùng nào chồng lấp, thay vì cộng mọi allocation volume thành peak.

## 17. Đọc tài liệu thư viện và phân biệt loại bảo đảm

Tài liệu thư viện có thể mô tả:

- **Worst-case:** cận đúng cho mọi đầu vào hợp lệ.
- **Expected:** cận kỳ vọng theo giả định xác suất hoặc phân bố.
- **Amortized:** cận trung bình trên một chuỗi thao tác, không nhất thiết mỗi thao tác đều rẻ.
- **Implementation-specific:** chi phí phụ thuộc phiên bản hoặc cách triển khai, không phải bảo đảm chung của API.

Ví dụ, append vào mảng động có thể \(O(1)\) amortized nhưng một lần append làm tăng capacity tốn \(O(n)\). Hash table có thể có thao tác trung bình gần \(O(1)\) dưới giả định phân bố hash phù hợp, trong khi worst-case có thể lớn hơn nhiều.

Không nên chuyển một bảo đảm expected thành worst-case, hoặc chuyển một kết quả amortized thành cận cho từng thao tác riêng lẻ.

## 18. Kiểm tra thư viện có tạo bản sao hay không

Có thể kết hợp nhiều cách:

1. Đọc tài liệu API và phần mô tả ownership/view/copy.
2. Xem chữ ký kiểu và hợp đồng trả về.
3. Kiểm tra mã nguồn thư viện nếu được phép và có sẵn.
4. Dùng allocation profiler để tìm call stack cấp phát.
5. So sánh allocation count/bytes khi kích thước đầu vào thay đổi.
6. Thiết kế đầu vào mà số byte được sao chép dự đoán khác nhau rõ rệt.
7. Đo peak live memory để xác nhận các vùng có chồng lấp.

Không nên kết luận “không có copy” chỉ vì thời gian benchmark nhỏ. Copy có thể được tối ưu, dữ liệu có thể nằm trong cache hoặc kích thước thử quá nhỏ để thấy khác biệt.

### 18.1. Phân biệt copy với view bằng thí nghiệm

Giả sử API nhận một đoạn dài \(m\):

- Nếu tạo copy, allocation volume có thể tăng gần tuyến tính theo \(m\).
- Nếu tạo view, allocation volume có thể gần hằng số theo \(m\), chỉ gồm metadata.

Có thể đo nhiều giá trị \(m\), dùng profiler và so sánh xu hướng. Tuy nhiên, phải kiểm soát việc API có lazy materialization hay không; một view có thể chỉ cấp phát dữ liệu khi được tiêu thụ.

## 19. Công cụ và phương pháp đo

Các công cụ hữu ích:

- **CPU profiler:** xác định hàm thư viện và callback tiêu tốn CPU.
- **Allocation profiler:** ghi số lần cấp phát, tổng byte và call stack.
- **Heap profiler:** theo dõi đối tượng sống, retained size và đường tham chiếu giữ đối tượng.
- **Trace runtime:** quan sát GC, JIT, thread scheduling và các sự kiện runtime.
- **I/O profiler:** đo số byte, số lần đọc/ghi và thời gian chờ.
- **Benchmark harness:** kiểm soát đầu vào, warm-up, số lần lặp và thống kê.

Mỗi công cụ có overhead và cách định nghĩa metric riêng. Khi so sánh hai phiên bản, cần dùng cùng công cụ, cùng cấu hình và cùng phạm vi đo.

## 20. Thiết kế benchmark để tìm chi phí ẩn

Một benchmark hữu ích nên:

1. Xác định thao tác nghi ngờ: copy, conversion, allocation, sort, serialization hay growth.
2. Tạo đầu vào có kích thước và phân bố đã biết.
3. Giữ compiler, runtime, phần cứng và cấu hình cố định.
4. Đo baseline không gọi API nghi ngờ nếu có thể.
5. Đo phiên bản có API và ghi cả thời gian lẫn allocation bytes.
6. Tăng kích thước đầu vào theo dãy có quy luật.
7. Lặp đủ số lần và ngẫu nhiên hóa thứ tự chạy.
8. Dùng profiler để tìm call stack tạo allocation.
9. So sánh tổng allocation với peak live memory.
10. Đối chiếu xu hướng đo được với mô hình dự đoán.

Ví dụ, để kiểm tra slicing có copy:

- Chạy một phiên bản tạo đoạn rồi bỏ qua.
- Chạy một phiên bản tạo view tương đương nếu API hỗ trợ.
- Thay đổi độ dài đoạn \(m\).
- Đo allocation volume và thời gian.
- Xác minh kết quả không bị loại bỏ bởi compiler hoặc runtime.

Nếu phiên bản copy có allocation tăng tuyến tính theo \(m\) còn view gần ổn định, dữ liệu phù hợp với giả thuyết. Cần kiểm tra thêm việc tiêu thụ view có gây copy trì hoãn hay không.

## 21. Quy trình phân tích một thuật toán dùng thư viện

Thực hiện theo thứ tự:

1. Viết lại luồng xử lý bằng các bước logic, không dựa vào số dòng mã.
2. Xác định kích thước dữ liệu đi vào từng API.
3. Đọc hợp đồng API để phân biệt copy, view, move, lazy và eager.
4. Ghi độ phức tạp của từng thao tác thư viện cùng loại bảo đảm.
5. Phân tích callback, comparator, hash và conversion do ứng dụng cung cấp.
6. Tính tổng chi phí theo số lần gọi và kích thước mỗi lần.
7. Phân tích container growth, buffer tạm và serialization.
8. Vẽ vòng đời vùng nhớ để xác định peak live.
9. Tách tổng allocation volume khỏi bộ nhớ sống cực đại.
10. Đưa chi phí I/O, cache và giao tiếp vào mô hình khi có liên quan.
11. Dùng profiler kiểm tra các giả định có ảnh hưởng lớn.
12. Viết lại mô hình thời gian và bộ nhớ với các tham số rõ ràng.

Một bảng chi phí giúp tránh bỏ sót:

| Bước | Số lần gọi | Kích thước mỗi lần | Chi phí thời gian | Bộ nhớ mới |
|---|---:|---:|---|---|
| Copy bản ghi | \(n\) | \(s\) | \(\Theta(ns)\) tổng | Có thể \(\Theta(s)\) live tại một lúc |
| Chuẩn hóa | \(n\) | \(s\) | Theo số byte duyệt | Tùy tạo chuỗi mới hay sửa tại chỗ |
| Format | \(n\) | \(r\) | \(\Theta(nr)\) | Output \(\Theta(nr)\) |
| Append | \(n\) | 1 phần tử | \(O(n)\) amortized tổng | Capacity có thể lớn hơn size |
| Sort | 1 | \(n\) phần tử | Theo hợp đồng sort và comparator | Có thể có buffer phụ |

Các ô trong bảng là mô hình cần xác minh theo API và kiểu dữ liệu thực tế.

## 22. Những lỗi thường gặp

- **Đếm vòng lặp ứng dụng nhưng bỏ qua vòng lặp trong thư viện.** Một lời gọi API có thể duyệt toàn bộ dữ liệu.
- **Giả định mọi tham số đều được truyền bằng tham chiếu.** Một số kiểu hoặc API tạo bản sao sâu.
- **Coi slicing luôn là view.** Nhiều cấu trúc tạo container mới cho đoạn dữ liệu.
- **Coi copy nông và copy sâu có cùng chi phí.** Copy sâu có thể duyệt toàn bộ đồ thị đối tượng.
- **Bỏ qua comparator và callback.** Chi phí của chúng được nhân với số lần thư viện gọi.
- **Nhầm \(O(1)\) amortized với \(O(1)\) worst-case cho mỗi thao tác.** Một lần tăng capacity vẫn có thể tốn tuyến tính.
- **Coi iterator luôn tiết kiệm bộ nhớ.** Materialization hoặc tiêu thụ lặp lại có thể tạo thêm dữ liệu.
- **Bỏ qua chuyển đổi định dạng.** Chuyển UTF, JSON, boxing hoặc FFI có thể duyệt và cấp phát toàn bộ dữ liệu.
- **Chỉ đo tổng allocation.** Đại lượng này không cho biết peak live memory.
- **Cộng mọi allocation để ước lượng peak.** Các vùng có thể có vòng đời không chồng lấp.
- **Bỏ qua bản sao tạm trong reallocation.** Vùng cũ và mới có thể cùng tồn tại trong lúc di chuyển.
- **Suy ra không có copy từ benchmark nhanh.** Cần kiểm tra profiler và ngữ nghĩa API.
- **Dùng bảo đảm expected như worst-case.** Phải ghi rõ loại cận trong tài liệu thư viện.
- **Không tính kích thước dữ liệu thực tế.** Một comparator xử lý chuỗi dài có chi phí khác comparator số nguyên.

## 23. Bài tập tự luyện

**Bài 1.** Một hàm tuyến tính duyệt container có \(n\) phần tử. Nếu mỗi lần gọi hàm đều tạo bản sao container và vòng lặp bên ngoài gọi hàm \(n\) lần, tổng thời gian do copy và scan có bậc nào?

**Gợi ý đáp án:** Mỗi lần copy và scan tốn \(\Theta(n)\). Có \(n\) lần gọi nên:

\[
T(n)=n\cdot\Theta(n)=\Theta(n^2)
\]

**Bài 2.** Một vòng lặp tạo các đoạn có độ dài lần lượt \(n,n-1,\ldots,1\). Nếu mỗi thao tác slicing copy toàn bộ đoạn, tổng số phần tử được sao chép là bao nhiêu theo bậc tiệm cận?

**Gợi ý đáp án:**

\[
n+(n-1)+\cdots+1
=\frac{n(n+1)}2
=\Theta(n^2)
\]

**Bài 3.** Một mảng động có capacity \(c\), khi đầy sẽ cấp phát mảng mới capacity \(2c\) rồi di chuyển phần tử. Trong lúc di chuyển, ước lượng tổng dung lượng hai vùng có thể cùng tồn tại là bao nhiêu?

**Gợi ý đáp án:** Vùng cũ có \(c\), vùng mới có \(2c\), nên tổng dung lượng tạm thời xấp xỉ \(3c\), chưa tính metadata và overhead allocator. Sau khi giải phóng vùng cũ, container còn vùng \(2c\).

**Bài 4.** Một hàm sort có \(O(n\log n)\) lần so sánh. Comparator chuẩn hóa hai chuỗi độ dài \(m\) mỗi lần và không cache kết quả. Nêu cận thời gian do so sánh và chuẩn hóa trong mô hình đơn giản.

**Gợi ý đáp án:** Mỗi lần so sánh có thể tốn \(\Theta(m)\), nên tổng chi phí là:

\[
O(n\log n\cdot m)
\]

Nếu \(m\) là hằng số, cận trở thành \(O(n\log n)\). Nếu \(m\) tăng theo \(n\), phải giữ \(m\) trong biểu thức.

## Kết luận

Phân tích một thuật toán dùng thư viện cần tính cả công việc ẩn bên trong API. Copy, slicing, chuyển đổi, nối chuỗi, materialization, serialization, comparator và tăng dung lượng container đều có thể thêm chi phí phụ thuộc kích thước dữ liệu. Hợp đồng API cho biết thao tác tạo bản sao, view hay iterator và bảo đảm là worst-case, expected hay amortized. Để tính đúng thời gian, hãy nhân chi phí mỗi lời gọi với số lần gọi và kích thước dữ liệu thực tế; để tính đúng bộ nhớ, hãy phân biệt tổng allocation volume với peak live memory và xét vòng đời các vùng tạm. Profiler và benchmark giúp kiểm tra giả định, còn kết luận tiệm cận cần dựa trên mô hình và phân tích của thuật toán cùng các thao tác thư viện.
