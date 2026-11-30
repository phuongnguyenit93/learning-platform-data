# Mối liên hệ giữa toán học, thuật toán, ngôn ngữ và hệ thống máy tính

Một ứng dụng có thể hiển thị danh sách khóa học, tìm kiếm bài giảng và ghi nhận lượt đăng ký chỉ sau vài thao tác. Đằng sau trải nghiệm đó là nhiều lớp kiến thức liên kết với nhau: **toán học** giúp phát biểu vấn đề và chứng minh tính đúng đắn; **thuật toán** xác định cách giải; **ngôn ngữ lập trình** mô tả lời giải để máy thực hiện; còn **hệ thống máy tính** cung cấp bộ xử lý, bộ nhớ, lưu trữ, mạng và các cơ chế phối hợp để chương trình vận hành.

Nhìn được mối liên hệ này là một năng lực nền tảng của khoa học máy tính. Khi chương trình trả kết quả sai, chạy chậm hoặc hoạt động không ổn định, ta cần biết vấn đề xuất phát từ mô hình, cách giải, cách viết chương trình hay môi trường thực thi.

## 1. Bốn góc nhìn trên cùng một bài toán

Giả sử một nền tảng học tập cần cho người dùng tìm bài học theo mã và đăng ký một lớp còn chỗ. Cùng một yêu cầu có thể được nhìn dưới bốn góc độ:

| Góc nhìn | Câu hỏi cốt lõi | Ví dụ trên nền tảng học tập |
| --- | --- | --- |
| Toán học và logic | Điều kiện nào xác định một kết quả đúng? Những tính chất nào luôn phải giữ? | Mã bài học cần khớp với mã tìm kiếm; số chỗ còn lại không được âm. |
| Thuật toán và cấu trúc dữ liệu | Cần thực hiện những bước nào? Tốn bao nhiêu thời gian và bộ nhớ? | Tìm tuần tự, tìm nhị phân hoặc tra cứu qua chỉ mục. |
| Ngôn ngữ và chương trình | Biểu diễn các bước, dữ liệu và ràng buộc đó thế nào? | Viết hàm Python, câu truy vấn SQL, kiểu dữ liệu và kiểm tra đầu vào. |
| Hệ thống máy tính | Chương trình thực sự chạy ở đâu, truy cập gì và tương tác ra sao? | CPU xử lý lệnh, RAM giữ dữ liệu, hệ điều hành quản lý tiến trình, cơ sở dữ liệu lưu trữ và mạng truyền yêu cầu. |

Có thể hình dung dòng chuyển đổi từ yêu cầu tới kết quả như sau:

~~~text
Yêu cầu thực tế và điều kiện nghiệp vụ
          |
          v
Mô hình toán học: dữ liệu, quan hệ, điều kiện đúng, bất biến
          |
          v
Thuật toán: các bước, cấu trúc dữ liệu, tính đúng, độ phức tạp
          |
          v
Chương trình: cú pháp, kiểu, thao tác, thư viện, truy vấn
          |
          v
Hệ thống: môi trường chạy, CPU, RAM, lưu trữ, mạng, CSDL
          |
          v
Kết quả quan sát được: giá trị trả về, thời gian chờ, dữ liệu đã lưu
~~~

Đây là **sơ đồ tư duy**, không phải chuỗi cứng nhắc. Toán học cũng xuất hiện trong thiết kế ngôn ngữ, giao thức mạng và cơ sở dữ liệu; hệ thống thực tế lại đặt ra giới hạn khiến ta phải điều chỉnh thuật toán. Một chương trình tốt thường được hình thành qua nhiều vòng đi từ mô hình xuống triển khai rồi kiểm tra ngược bằng dữ liệu thực tế.

## 2. Toán học cung cấp ngôn ngữ để mô tả và suy luận

Máy tính xử lý các biểu diễn hữu hạn của thông tin. Muốn giải một bài toán bằng máy, trước hết phải diễn tả rõ **đầu vào**, **đầu ra**, **ràng buộc** và ý nghĩa của từ “đúng”.

### 2.1. Logic, tập hợp và quan hệ

Logic giúp biến yêu cầu ngôn ngữ tự nhiên thành các mệnh đề có thể kiểm tra. Ví dụ, điều kiện *được phép đăng ký lớp* có thể được mô tả sơ bộ:

~~~text
duoc_dang_ky = da_dang_nhap AND du_dieu_kien AND con_cho
~~~

Phép **AND** yêu cầu cả ba điều kiện đúng; **OR** chỉ cần một điều kiện đúng; **NOT** phủ định một mệnh đề. Đây là các phép toán cơ bản của logic Boole, được dùng trong biểu thức điều kiện, lọc dữ liệu, kiểm tra quyền truy cập và mạch số.

Tập hợp và quan hệ mô tả cách các đối tượng liên kết với nhau. Với một hệ thống học tập, ta có thể xem:

- `Users` là tập người học, `Courses` là tập khóa học.
- `Enrollments` là quan hệ gồm các cặp (người học, khóa học) đã đăng ký.
- Một cặp chỉ nên xuất hiện một lần nếu quy định là mỗi người đăng ký một khóa học tối đa một lần.

Ràng buộc cuối cùng có thể trở thành khóa duy nhất trên hai cột `user_id` và `course_id` trong cơ sở dữ liệu. Như vậy, một phát biểu mang tính toán học dẫn tới một cơ chế kiểm soát dữ liệu rất cụ thể.

### 2.2. Hàm, số học, đồ thị và xác suất

Các nhánh toán học khác nhau giúp giải các nhóm vấn đề khác nhau:

| Công cụ toán học | Ý tưởng chính | Ứng dụng điển hình |
| --- | --- | --- |
| Hàm và ánh xạ | Gắn đầu vào với đầu ra theo quy tắc | Biến đổi dữ liệu, tính điểm, xây API. |
| Logic và chứng minh | Suy ra kết luận từ giả thiết | Kiểm chứng điều kiện, bất biến và thuật toán. |
| Tổ hợp và đếm | Phân tích số khả năng có thể xảy ra | Sinh lịch, liệt kê cấu hình, đánh giá không gian tìm kiếm. |
| Đồ thị | Mô tả đỉnh và cạnh liên kết | Mạng máy tính, đường đi ngắn nhất, phụ thuộc giữa bài học. |
| Xác suất và thống kê | Phân tích sự không chắc chắn và dữ liệu quan sát | Mô phỏng tải, kiểm thử ngẫu nhiên, phân tích sản phẩm. |
| Đại số Boole và số học nhị phân | Biểu diễn phép toán bằng bit và giá trị logic | Mạch logic, phép toán bit, biểu diễn dữ liệu trong máy. |

Ví dụ, lộ trình học với các quan hệ “phải học A trước B” có thể được biểu diễn bằng **đồ thị có hướng**. Nếu đồ thị không có chu trình, một thuật toán sắp xếp tô-pô có thể tạo thứ tự học thỏa các điều kiện tiên quyết. Nếu A yêu cầu B, B yêu cầu C, nhưng C lại yêu cầu A, đồ thị có chu trình và không tồn tại thứ tự tuyến tính thỏa toàn bộ quan hệ đó.

### 2.3. Đặc tả và bất biến

**Đặc tả** trả lời chương trình cần làm gì; **bất biến** là tính chất phải được duy trì trong các trạng thái hợp lệ. Hai khái niệm này tạo cầu nối giữa toán học và thiết kế thuật toán.

Giả sử một lớp có sức chứa `C`, số học viên đã đăng ký là `B` và số chỗ còn lại là `A`. Những bất biến hợp lý là:

~~~text
C = A + B
C >= 0
0 <= A <= C
0 <= B <= C
~~~

Nếu một thao tác đăng ký thành công, về mặt trạng thái cần chuyển từ `(A, B)` sang `(A - 1, B + 1)` và chỉ cho phép khi `A > 0`. Nếu triển khai tạo được `A = -1`, việc vi phạm bất biến cho thấy hệ thống sai dù mỗi lệnh riêng lẻ có thể đúng cú pháp.

Lưu ý: kiểm tra `A > 0` tại một thời điểm **chưa đủ** để bảo vệ bất biến khi có nhiều yêu cầu đồng thời. Cần đến cơ chế giao dịch và đồng bộ của hệ thống, sẽ bàn ở phần sau.

## 3. Thuật toán biến đặc tả thành các bước hữu hạn

Một thuật toán là mô tả phương pháp giải gồm các bước xác định. Để đánh giá một thuật toán, cần xem xét ít nhất bốn điểm:

1. **Điều kiện đầu vào (tiền điều kiện):** thuật toán được phép giả định gì?
2. **Kết quả cần có (hậu điều kiện):** sau khi kết thúc, điều gì phải đúng?
3. **Tính dừng:** các bước có tiến tới kết thúc không?
4. **Chi phí:** thuật toán tiêu thụ bao nhiêu thời gian và bộ nhớ khi dữ liệu lớn dần?

Một thuật toán có thể đúng về kết quả nhưng không đủ nhanh cho quy mô thực tế. Ngược lại, chạy nhanh không bù đắp được việc cho ra kết quả sai.

### 3.1. Ví dụ xuyên suốt: tìm một mã trong danh sách đã sắp xếp

Xét danh sách mã bài học dạng số:

~~~text
[4, 7, 7, 12, 19]
~~~

Yêu cầu: tìm **vị trí xuất hiện đầu tiên** của mã `x`, trả về `-1` nếu không tồn tại. Giả sử danh sách đã được sắp theo thứ tự không giảm và có thể truy cập phần tử theo chỉ số với thời gian hằng số, như mảng hoặc `list` của Python.

**Cách 1: tìm tuần tự.** Bắt đầu từ chỉ số 0, kiểm tra từng phần tử cho đến khi tìm thấy hoặc hết danh sách. Không cần dữ liệu sắp xếp; trong trường hợp xấu nhất cần kiểm tra `n` phần tử, tương ứng độ phức tạp thời gian `O(n)`.

**Cách 2: tìm nhị phân.** Vì danh sách đã sắp xếp, so sánh với phần tử giữa giúp loại bỏ khoảng một nửa miền có thể chứa đáp án ở mỗi vòng lặp. Với ví dụ trên, mã 7 có vị trí đầu tiên là 1; mã 8 không tồn tại.

Một cách viết dùng khoảng nửa mở `[lo, hi)` là:

~~~python
def find_first(sorted_ids, target):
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


assert find_first([4, 7, 7, 12, 19], 7) == 1
assert find_first([4, 7, 7, 12, 19], 8) == -1
assert find_first([], 7) == -1
~~~

Đây là biến thể **lower bound**: sau vòng lặp, `lo` là vị trí đầu tiên có giá trị lớn hơn hoặc bằng `target`, hoặc là độ dài danh sách nếu không có phần tử như vậy. Phép so sánh cuối cùng phân biệt “có phần tử bằng mục tiêu” với “chỉ có chỗ có thể chèn mục tiêu”.

### 3.2. Vì sao thuật toán tìm nhị phân đúng?

Có thể kiểm tra bằng một **bất biến vòng lặp**:

- Tất cả phần tử ở vị trí trước `lo` đều **nhỏ hơn** `target`.
- Tất cả phần tử từ `hi` trở đi đều **lớn hơn hoặc bằng** `target`.
- Nếu còn một vị trí có thể là vị trí đầu tiên thỏa điều kiện, nó nằm trong `[lo, hi)`.

Ban đầu `lo = 0` và `hi = n`, nên hai miền ngoài khoảng đều rỗng: bất biến đúng.

Ở mỗi vòng, nếu `a[mid] < target`, do danh sách được sắp xếp, mọi vị trí từ `lo` đến `mid` cũng nhỏ hơn `target`. Có thể chuyển `lo` thành `mid + 1` mà không mất đáp án. Ngược lại, nếu `a[mid] >= target`, vị trí đầu tiên thỏa điều kiện không thể ở sau `mid`, nên gán `hi = mid`. Bất biến được duy trì.

Mỗi vòng làm ngắn khoảng tìm kiếm và khi `lo < hi` thì độ dài khoảng giảm ít nhất một, vì vậy vòng lặp dừng. Khi `lo = hi`, khoảng chưa phân loại đã rỗng; từ bất biến suy ra đó chính là vị trí đầu tiên có giá trị lớn hơn hoặc bằng mục tiêu. Việc so sánh bằng ở cuối xác định có tìm thấy mã hay không.

Đây là mẫu suy luận quen thuộc: **tiền điều kiện → bất biến → tính dừng → hậu điều kiện**. Lập luận cho phép tin vào thuật toán trên mọi đầu vào đáp ứng giả thiết, thay vì chỉ thử vài bộ dữ liệu.

### 3.3. Độ phức tạp và cấu trúc dữ liệu

Với `n` phần tử, tìm tuần tự có độ phức tạp thời gian trường hợp xấu nhất là `O(n)`, trong khi tìm nhị phân là `O(log n)`. Với khoảng một triệu phần tử, số lần thu hẹp khoảng của tìm nhị phân chỉ khoảng 20; đây là ước lượng theo số bước so sánh, không phải cam kết thời gian xử lý thực tế. Cả hai cách viết lặp trên đều chỉ cần một lượng bộ nhớ phụ `O(1)`.

Ký hiệu `O(·)` mô tả cách mức tiêu thụ tài nguyên tăng theo kích thước đầu vào, thường là **giới hạn trên tiệm cận**. Nó không trực tiếp cho biết số mili-giây chạy trên một máy cụ thể. Muốn đánh giá toàn diện còn phải xét tiền xử lý, cách lưu dữ liệu, chi phí truyền qua mạng và khả năng truy cập bộ nhớ.

| Cách tổ chức và tìm | Điều kiện | Chi phí tìm kiếm thường được phân tích | Đánh đổi đáng chú ý |
| --- | --- | --- | --- |
| Duyệt tuần tự mảng | Không cần sắp xếp | `O(n)` trường hợp xấu nhất | Đơn giản, phù hợp tập nhỏ hoặc truy vấn một lần. |
| Tìm nhị phân trên mảng | Đã sắp xếp; truy cập chỉ số hiệu quả | `O(log n)` trường hợp xấu nhất | Phải duy trì thứ tự; chèn vào mảng có thể tốn công dịch phần tử. |
| Bảng băm | Có hàm băm và cách xử lý va chạm | Trung bình hoặc kỳ vọng thường là `O(1)` cho tra cứu chính xác | Không tự bảo đảm thứ tự; trường hợp xấu có thể tốn hơn. |
| Cây tìm kiếm cân bằng | Giữ bất biến sắp xếp và cân bằng | `O(log n)` cho tra cứu | Phải duy trì cấu trúc khi thêm, xóa. |

Tiền điều kiện rất quan trọng: áp dụng tìm nhị phân trực tiếp trên danh sách chưa sắp xếp có thể trả kết quả sai. Nếu dữ liệu nằm trong **danh sách liên kết**, việc lấy phần tử ở giữa không còn là thao tác `O(1)` như với mảng, nên phân tích chi phí cũng thay đổi. Thuật toán và cấu trúc dữ liệu cần được chọn cùng nhau.

## 4. Ngôn ngữ lập trình biến thuật toán thành chương trình thực thi được

Toán học và mã giả cho phép diễn đạt ý tưởng; ngôn ngữ lập trình đặt ra một **cú pháp** và **ngữ nghĩa** cụ thể để biểu diễn thao tác. Đối với chương trình thực tế, cần quan tâm cả những chi tiết mà mô hình toán học có thể bỏ qua: kiểu giá trị, phạm vi biến, ngoại lệ, giới hạn số, quản lý bộ nhớ và tác dụng phụ.

### 4.1. Cùng một ý tưởng, nhiều mức diễn đạt

Đặc tả trừu tượng cho bài toán tìm kiếm có thể viết:

~~~text
Đầu vào: dãy A đã sắp không giảm, mục tiêu x.
Đầu ra: chỉ số nhỏ nhất i sao cho A[i] = x; nếu không có, trả -1.
~~~

Hàm `find_first` ở phần trước là một **cách triển khai** của đặc tả đó bằng Python. Trong cơ sở dữ liệu quan hệ, yêu cầu “tìm khóa học có mã bằng giá trị được cung cấp” có thể được biểu đạt **khai báo** bằng SQL:

~~~sql
SELECT id, title
FROM courses
WHERE code = :requested_code;
~~~

Ở đây, dấu `:requested_code` biểu thị một tham số theo quy ước của một số thư viện truy vấn; cú pháp tham số thực tế phụ thuộc hệ quản trị và driver. SQL mô tả dữ liệu cần lấy, còn bộ tối ưu truy vấn của cơ sở dữ liệu có thể chọn quét bảng hoặc dùng chỉ mục. Viết câu SQL đó **không đồng nghĩa** với việc ứng dụng trực tiếp chạy hàm tìm nhị phân Python.

Khả năng làm việc ở nhiều mức trừu tượng là giá trị quan trọng của ngôn ngữ. Người viết chương trình không cần tự điều khiển từng lệnh CPU để xây API, nhưng vẫn phải hiểu khi nào các trừu tượng tác động tới tính đúng và hiệu năng.

### 4.2. Cú pháp đúng chưa bảo đảm thuật toán đúng

Một chương trình có thể:

- **Sai cú pháp:** trình phân tích cú pháp không hiểu đoạn mã.
- **Sai kiểu hoặc cách dùng giá trị:** thao tác không hợp lệ với kiểu dữ liệu; thời điểm phát hiện tùy ngôn ngữ và công cụ.
- **Lỗi khi chạy:** truy cập chỉ số không tồn tại, chia cho 0 hoặc không kết nối được dịch vụ.
- **Sai logic:** chạy được nhưng trả sai kết quả vì điều kiện, giả thiết hoặc thao tác không phù hợp.
- **Sai trong tương tác hệ thống:** hai yêu cầu đồng thời làm hỏng dữ liệu dù từng yêu cầu riêng lẻ có vẻ đúng.

Ví dụ, điều kiện `sorted_ids[mid] <= target` thay cho `sorted_ids[mid] < target` trong nhánh đầu của hàm tìm vị trí đầu tiên vẫn là Python hợp lệ, nhưng sẽ dịch vị trí tìm kiếm qua **sau** các phần tử bằng mục tiêu, làm sai đặc tả “đầu tiên”.

Kiểm tra kiểu, unit test, kiểm thử thuộc tính và phân tích tĩnh là các kỹ thuật hỗ trợ. Tuy nhiên, không một kỹ thuật đơn lẻ nào tự bảo đảm toàn bộ tính đúng của hệ thống.

### 4.3. Mã nguồn đi tới CPU bằng cách nào?

Các môi trường ngôn ngữ có các chiến lược triển khai khác nhau:

~~~text
Mã nguồn
   |
   +--> Biên dịch trước --> mã máy / tệp thực thi
   |
   +--> Biên dịch thành mã trung gian --> máy ảo hoặc runtime thực thi
   |
   +--> Thông dịch hoặc kết hợp biên dịch tức thời (JIT)
                                      |
                                      v
                       Lệnh máy chạy trên CPU
~~~

Ví dụ, trình biên dịch C thường tạo mã máy cho một kiến trúc cụ thể; CPython thường biên dịch mã Python thành bytecode rồi thực thi bằng máy ảo Python; nhiều động cơ JavaScript kết hợp thông dịch và biên dịch JIT. Các cách tổ chức này có thể thay đổi theo phiên bản và môi trường, nên không nên đồng nhất một ngôn ngữ với chỉ một cơ chế thực thi.

Ngay cả khi viết ở ngôn ngữ bậc cao, phép cộng, truy cập mảng và gọi hàm cuối cùng vẫn được thực hiện nhờ các lệnh máy, bộ nhớ và dịch vụ của hệ điều hành.

### 4.4. Biểu diễn số: khi toán học gặp giới hạn phần cứng

Trong toán học, số nguyên và số thực thường được xem là các đối tượng trừu tượng. Trong máy tính, phần lớn giá trị được mã hóa bằng một số bit hữu hạn:

- Số nguyên có thể bị giới hạn bởi độ rộng kiểu; một số ngôn ngữ hoặc kiểu số nguyên hỗ trợ độ chính xác tùy ý.
- Số dấu phẩy động nhị phân chỉ biểu diễn chính xác một tập con các số thực. Những số thập phân quen thuộc như 0,1 thường không có biểu diễn nhị phân hữu hạn.
- Ký tự Unicode không đồng nghĩa với một byte; khi dùng UTF-8, một ký tự có thể cần nhiều byte và một ký tự hiển thị có thể gồm nhiều mã Unicode.

Ví dụ Python:

~~~python
total = 0.1 + 0.2
print(total)         # Thông thường: 0.30000000000000004
print(total == 0.3)  # False
~~~

Đây không phải lỗi cộng đại số. Nguyên nhân là các giá trị được làm tròn khi biểu diễn bằng số dấu phẩy động nhị phân. Với tiền tệ hoặc những dữ liệu cần quy tắc làm tròn thập phân, có thể dùng số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal phù hợp; với tính toán khoa học, thường dùng sai số cho phép và phân tích ổn định số thay vì so sánh chính xác mọi kết quả số thực.

Điểm cốt lõi là **chọn mô hình dữ liệu phù hợp với đặc tả**. Bỏ qua cách biểu diễn thông tin có thể khiến một thuật toán đúng trên giấy hoạt động khác mong đợi trong chương trình.

## 5. Hệ thống máy tính hiện thực hóa và giới hạn lời giải

Một chương trình không chạy trong môi trường trừu tượng vô hạn. Nó cần bộ nhớ, thời gian xử lý và các dịch vụ có trạng thái. Với ứng dụng thực tế, dữ liệu thường phân tán qua trình duyệt, máy chủ và cơ sở dữ liệu.

### 5.1. Từ một yêu cầu tìm kiếm tới kết quả hiển thị

Giả sử người học nhập mã khóa học trên giao diện web:

~~~text
Trình duyệt
   | 1. Gửi yêu cầu HTTPS
   v
Máy chủ ứng dụng
   | 2. Xác thực, kiểm tra và chuẩn hóa dữ liệu đầu vào
   | 3. Thực hiện logic nghiệp vụ, gửi truy vấn có tham số
   v
Cơ sở dữ liệu
   | 4. Chọn kế hoạch truy vấn, đọc trang dữ liệu / chỉ mục
   | 5. Trả những bản ghi phù hợp
   v
Máy chủ ứng dụng
   | 6. Tạo phản hồi theo giao thức API
   v
Trình duyệt
      7. Nhận phản hồi và hiển thị kết quả
~~~

Trong mỗi công đoạn, nhiều thành phần hệ thống cùng tham gia:

| Thành phần | Vai trò liên quan |
| --- | --- |
| CPU | Thực thi các lệnh máy từ chương trình hoặc runtime. |
| RAM và bộ nhớ đệm CPU | Giữ dữ liệu đang xử lý; ảnh hưởng độ trễ truy cập và tính cục bộ. |
| Hệ điều hành | Quản lý tiến trình, luồng, bộ nhớ ảo, tệp và hoạt động vào/ra. |
| Lưu trữ lâu dài | Giữ cơ sở dữ liệu và tệp qua các lần khởi động, với đặc tính độ trễ khác RAM. |
| Mạng và giao thức | Chuyển thông điệp giữa các tiến trình/máy; có độ trễ, giới hạn băng thông và khả năng lỗi. |
| Hệ quản trị cơ sở dữ liệu | Lập kế hoạch truy vấn, duy trì chỉ mục, kiểm soát đồng thời và hỗ trợ giao dịch. |

Hàm tìm nhị phân phân tích ở phần 3 chỉ mô tả một thao tác trên dãy đã có sẵn trong bộ nhớ. Một lượt tìm kiếm qua API còn chịu chi phí chuyển yêu cầu, xác thực, lấy dữ liệu từ đĩa, chờ cơ sở dữ liệu và dựng giao diện. Vì vậy, tối ưu một vòng lặp chưa chắc cải thiện đáng kể thời gian người dùng nhìn thấy.

### 5.2. Chỉ mục cơ sở dữ liệu liên hệ với cấu trúc dữ liệu như thế nào?

Với bảng hàng triệu khóa học, duyệt toàn bộ các dòng cho mỗi lần tìm mã có thể tốn kém. Hệ quản trị cơ sở dữ liệu thường cung cấp **chỉ mục** để tăng tốc các kiểu truy vấn phù hợp.

Nhiều hệ quản trị dùng họ cấu trúc **B-tree/B+tree** cho chỉ mục. Cây được tổ chức theo thứ tự và thường có nhiều nhánh tại mỗi nút để giảm số lần truy cập trang lưu trữ. Với truy vấn bằng hoặc theo khoảng trên cột có chỉ mục thích hợp, công cụ có thể tìm dữ liệu mà không quét mọi dòng. Chi phí thực tế còn tùy độ chọn lọc, kích thước dữ liệu, bộ nhớ đệm và kế hoạch truy vấn.

Đây là cách một khái niệm toán học về thứ tự và một ý tưởng thuật toán tìm kiếm được hiện thực hóa thành cấu trúc dữ liệu tối ưu cho hệ thống lưu trữ. Tuy nhiên, việc **có chỉ mục không bảo đảm** mọi truy vấn đều dùng nó: chẳng hạn điều kiện lọc không phù hợp với chỉ mục hoặc kế hoạch quét bảng có chi phí thấp hơn.

### 5.3. Đồng thời: khi một bất biến cần được bảo vệ ở tầng hệ thống

Quay lại bài toán đăng ký lớp, giả sử còn đúng **1 chỗ**. Hai người dùng gửi yêu cầu gần như cùng lúc. Nếu cả hai tiến trình đều:

~~~text
1. Đọc seats_remaining = 1
2. Kiểm tra 1 > 0
3. Tính và lưu seats_remaining = 0
4. Ghi nhận đăng ký thành công
~~~

thì cả hai có thể cùng cho rằng mình đã giữ được chỗ cuối cùng. Đây là **race condition**: kết quả phụ thuộc cách các thao tác của những yêu cầu khác nhau xen kẽ.

Một hướng triển khai trên cơ sở dữ liệu quan hệ là cập nhật có điều kiện trong một giao dịch:

~~~sql
BEGIN;

UPDATE course_sessions
SET seats_remaining = seats_remaining - 1
WHERE id = :session_id
  AND seats_remaining > 0;

-- Ứng dụng kiểm tra số dòng bị cập nhật.
-- Nếu đúng 1 dòng: ghi bản ghi đăng ký trong CÙNG giao dịch rồi COMMIT.
-- Nếu 0 dòng hoặc lỗi: ROLLBACK.
~~~

Ví dụ mang tính nguyên tắc; cú pháp tham số, cách lấy số dòng ảnh hưởng và chi tiết đồng thời phụ thuộc hệ quản trị và thư viện truy cập. Trong một hệ quản trị hỗ trợ khóa/giao dịch tương ứng, cập nhật có điều kiện trên cùng bản ghi giúp tuần tự hóa việc tranh chấp chỗ và bảo vệ điều kiện `seats_remaining > 0` tại thời điểm cập nhật. Ràng buộc duy nhất cho cặp (người học, lớp) còn giúp ngăn một người ghi đăng ký trùng.

Nếu lưu giảm số chỗ nhưng không lưu bản ghi đăng ký trong cùng giao dịch, hai phần của trạng thái `A + B = C` có thể mất nhất quán. Vì vậy, thiết kế phải xét **tính nguyên tử** của toàn bộ thay đổi nghiệp vụ, chứ không chỉ tính nguyên tử của một phép trừ.

Trong hệ thống qua mạng, còn có tình huống máy chủ đã ghi thành công nhưng phản hồi bị mất và phía gọi gửi lại yêu cầu. Để tránh đăng ký hai lần, có thể kết hợp khóa duy nhất, mã yêu cầu duy nhất và cơ chế xử lý lặp an toàn (*idempotency*) phù hợp. Đây là ví dụ rõ ràng cho việc một bất biến toán học cần hỗ trợ từ thuật toán, ngôn ngữ truy vấn, giao dịch và giao thức.

## 6. Tư duy tính toán kết nối cả bốn lớp

Khi gặp bài toán mới, có thể dùng một quy trình suy luận nhất quán.

### Bước 1. Phân rã vấn đề và nêu rõ điều kiện đúng

Chia yêu cầu thành các thao tác có thể kiểm tra. Với tính năng tìm khóa học, cần phân biệt “tìm theo **mã chính xác**” và “tìm **văn bản gần giống**”. Hai dạng này có đặc tả và cách tối ưu khác nhau. Xác định dữ liệu có thể trống, trùng mã, phân biệt chữ hoa/chữ thường hoặc chứa dấu tiếng Việt không.

### Bước 2. Chọn mô hình dữ liệu và thuật toán

Nếu danh sách nhỏ và thay đổi liên tục, duyệt tuần tự có thể đủ tốt. Nếu dữ liệu đã sắp xếp nằm trong mảng, tìm nhị phân là một lựa chọn. Nếu truy vấn diễn ra trên cơ sở dữ liệu, nên xét chỉ mục và kế hoạch truy vấn; nếu cần tìm toàn văn tiếng Việt, có thể cần cơ chế tìm kiếm chuyên dụng và quy tắc chuẩn hóa phù hợp.

### Bước 3. Triển khai bằng ngôn ngữ và giao diện thích hợp

Chọn kiểu dữ liệu, hàm, hợp đồng API, truy vấn có tham số, quy tắc xử lý lỗi. Kiểm tra cả dữ liệu bình thường lẫn biên: danh sách rỗng, phần tử đầu/cuối, giá trị trùng, mã không tồn tại. Câu truy vấn có tham số cũng giúp tách giá trị đầu vào khỏi cấu trúc lệnh SQL.

### Bước 4. Kiểm chứng tính đúng và các bất biến

Với thuật toán thuần túy, có thể dựa trên tiền điều kiện, bất biến, chứng minh và kiểm thử. Với dữ liệu dùng chung, phải kiểm tra thêm giao dịch, đồng thời, lỗi mạng và xử lý lặp. Đừng chỉ hỏi “hàm này có đúng không?”, mà còn hỏi “hai người gọi hàm cùng lúc có làm hệ thống sai không?”.

### Bước 5. Đo hiệu năng tại nút thắt thực tế

Độ phức tạp tiệm cận cho biết xu hướng tăng trưởng; phép đo cho biết các chi phí thực sự xuất hiện. Với một yêu cầu web, có thể lập mô hình gần đúng:

~~~text
T_phản_hồi ≈ T_truyền_yêu_cầu + T_xử_lý_ứng_dụng
            + T_truy_vấn_dữ_liệu + T_truyền_phản_hồi
~~~

Mô hình này đơn giản hóa các bước có thể chồng lấp và chưa tính đầy đủ thời gian kết xuất giao diện. Nó vẫn hữu ích để xác định nên tối ưu thuật toán, chỉ mục, truy vấn lặp, kích thước dữ liệu truyền hay độ trễ mạng trước tiên.

## 7. Một số liên hệ dễ bị bỏ sót

### 7.1. Độ phức tạp không đồng nghĩa tốc độ tuyệt đối

`O(log n)` tăng chậm hơn `O(n)` khi `n` lớn, nhưng thuật toán có hằng số chi phí cao, truy cập bộ nhớ kém hoặc giao tiếp qua mạng nhiều lần vẫn có thể chậm trên dữ liệu thực. Vì vậy, vừa phải phân tích toán học, vừa đo đạc trên môi trường đại diện.

### 7.2. Mô hình dữ liệu quyết định điều gì có thể được chứng minh

Nếu nói “mỗi học viên đăng ký tối đa một lần” nhưng hệ thống không có định danh học viên ổn định hoặc không xác định thế nào là một lần đăng ký, bài toán còn mơ hồ. Đặc tả rõ ràng, khóa dữ liệu thích hợp và xử lý nhất quán quan trọng ngang với lựa chọn thuật toán.

### 7.3. Ngôn ngữ hỗ trợ trừu tượng, nhưng không xóa giới hạn của máy

Viết một dòng SQL hoặc gọi một hàm thư viện có thể ẩn nhiều thao tác. Điều đó tăng năng suất, song chi phí tính toán, biểu diễn bit, thứ tự thực thi và lỗi I/O vẫn tồn tại. Hiểu lớp bên dưới giúp sử dụng trừu tượng đúng chỗ.

### 7.4. Một kết quả đúng tại một thời điểm chưa đủ cho hệ thống có trạng thái

Hàm tìm kiếm chỉ đọc một mảng bất biến có thể kiểm tra gần như độc lập. Trái lại, đăng ký lớp, chuyển tiền hay cập nhật tồn kho đòi hỏi tính đúng **qua nhiều bước và nhiều yêu cầu đồng thời**. Khi đó phải xét thêm giao dịch, cô lập, cơ chế thử lại và khả năng hệ thống gặp lỗi giữa chừng.

## 8. Tự đối chiếu hiểu biết qua ba tình huống

**Tình huống A — tìm kiếm.** Một hàm tìm nhị phân chạy trên danh sách `[12, 4, 7, 19]` và đôi khi không thấy mã 7. Lỗi nằm ở đâu?

*Phân tích:* tiền điều kiện về thứ tự chưa được đáp ứng. Có thể sắp xếp dữ liệu trước khi tìm, chọn tìm tuần tự hoặc dùng cấu trúc tra cứu khác. Sắp xếp chỉ để thực hiện một truy vấn cũng có chi phí; cần cân nhắc số lần tra cứu.

**Tình huống B — số thực.** Một hệ thống tính học phí bằng số dấu phẩy động rồi dùng so sánh bằng tuyệt đối để xác nhận tổng tiền. Kết quả đôi khi không khớp.

*Phân tích:* mô hình số trong chương trình không biểu diễn chính xác mọi giá trị thập phân. Với tiền tệ, cần quy tắc đơn vị, làm tròn và kiểu số phù hợp, chẳng hạn số nguyên theo đơn vị tiền nhỏ nhất hoặc kiểu decimal.

**Tình huống C — đăng ký lớp.** Phần mềm đã kiểm tra `seats_remaining > 0` trước khi giảm chỗ, nhưng lớp vẫn bị đăng ký quá sức chứa khi nhiều người truy cập.

*Phân tích:* điều kiện đúng tại thời điểm đọc không bảo đảm vẫn đúng tại thời điểm ghi. Cần đặt kiểm tra và cập nhật vào cơ chế nguyên tử, bảo vệ các dữ liệu liên quan trong cùng giao dịch và xử lý lặp yêu cầu khi xảy ra lỗi mạng.

## 9. Kết nối các khái niệm

| Nếu đang học… | Hãy liên hệ với… | Câu hỏi nên tự đặt |
| --- | --- | --- |
| Logic mệnh đề và tập hợp | Điều kiện trong mã, ràng buộc dữ liệu, phân quyền | Điều kiện đúng được phát biểu rõ và được kiểm tra ở đâu? |
| Chứng minh quy nạp và bất biến | Vòng lặp, đệ quy, giao dịch | Tính chất nào đúng ban đầu, duy trì sau mỗi bước và đúng khi kết thúc? |
| Hàm, đồ thị và tổ hợp | Thuật toán duyệt, xếp lịch, mạng và quan hệ phụ thuộc | Mô hình nào biểu diễn vấn đề tự nhiên nhất? |
| Phân tích `O(n)` và `O(log n)` | Mảng, bảng băm, cây tìm kiếm, chỉ mục | Chi phí tăng thế nào khi dữ liệu lớn hơn, và còn chi phí hệ thống nào? |
| Kiểu và biểu diễn dữ liệu | Bit, số dấu phẩy động, Unicode, lưu trữ | Giá trị trong máy có bảo toàn ý nghĩa toán học mình cần không? |
| Ngôn ngữ và runtime | Trình biên dịch, máy ảo, CPU, hệ điều hành | Ai thực thi lệnh, ai quản lý bộ nhớ, ai thực hiện I/O? |
| Tính đúng khi có trạng thái | Cơ sở dữ liệu, giao dịch, mạng, xử lý đồng thời | Khi có lỗi hoặc nhiều yêu cầu đến cùng lúc, bất biến còn được giữ không? |

Điểm nối sâu nhất giữa các lĩnh vực là **tư duy về tính đúng dưới các ràng buộc**. Toán học diễn tả điều gì phải đúng; thuật toán xây dựng con đường tới kết quả; ngôn ngữ biến con đường đó thành chương trình; hệ thống máy tính thực thi nó bằng tài nguyên hữu hạn và trong các tình huống thực tế. Học khoa học máy tính là học cách chuyển đổi và kiểm tra qua lại giữa các lớp ấy, từ một phép so sánh trong vòng lặp đến một dịch vụ có nhiều người dùng đồng thời.
