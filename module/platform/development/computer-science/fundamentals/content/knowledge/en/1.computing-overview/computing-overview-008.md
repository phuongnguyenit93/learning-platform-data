# Cách học bằng mô hình, ví dụ, phản ví dụ, thí nghiệm và giải thích kết quả

> **Chương:** Tổng quan ngành  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — nền tảng khoa học máy tính từ tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp đến cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và trong bài toán thực tế.

Một người học khoa học máy tính không chỉ cần biết *một chương trình cho ra kết quả gì*, mà còn phải giải thích được *vì sao*, *khi nào kết quả còn đúng* và *bằng chứng nào hỗ trợ kết luận ấy*. Cách học hiệu quả là liên tục nối năm hoạt động: **dựng mô hình → thử bằng ví dụ → tìm phản ví dụ → thiết kế thí nghiệm → giải thích và sửa mô hình**.

Sau bài này, bạn có thể:

1. Biến một nhận định kỹ thuật mơ hồ thành mô hình có giả định, đầu vào và dự đoán kiểm tra được.
2. Chọn ví dụ đại diện, ca biên và phản ví dụ để kiểm tra hiểu biết.
3. Thiết kế thí nghiệm đơn giản, biết giữ các yếu tố cần so sánh ở trạng thái tương đương.
4. Phân biệt kết quả quan sát được, cách giải thích kết quả và điều chưa thể kết luận.
5. Áp dụng quy trình này khi học biểu diễn dữ liệu, thuật toán, độ phức tạp, hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Bắt đầu từ một câu hỏi có thể kiểm tra

Xét nhận định: “Tìm kiếm nhị phân nhanh hơn tìm kiếm tuyến tính”. Nghe có vẻ hợp lý, nhưng câu này bỏ qua nhiều điều: danh sách có được sắp xếp chưa, “nhanh” đo bằng gì, dữ liệu lớn đến đâu, có phải trả chi phí sắp xếp hay không?

Một nhận định hữu ích hơn là:

> Với một dãy **đã sắp xếp**, mỗi lần kiểm tra một phần tử được tính là một lượt xét, và cần tìm một giá trị **không có trong dãy**, số lượt xét của tìm kiếm tuyến tính tăng theo số phần tử, còn tìm kiếm nhị phân tăng chậm hơn nhiều khi kích thước dãy tăng.

Nhận định mới có **đối tượng**, **điều kiện**, **thước đo** và **dự đoán**. Ta có thể viết mã kiểm tra, tìm trường hợp làm nó thất bại, rồi đối chiếu kết quả với lý thuyết.

Một vòng học có thể lặp lại nhiều lần:

~~~text
Câu hỏi
   ↓
Mô hình + giả định
   ↓
Dự đoán có thể bác bỏ
   ↓
Ví dụ + phản ví dụ + thí nghiệm
   ↓
Quan sát và giải thích
   ↓
Giữ, thu hẹp hoặc sửa mô hình → đặt câu hỏi tiếp
~~~

Điều quan trọng là **không nhầm mô hình với chính hệ thống**: mô hình cố ý lược bỏ chi tiết để ta hiểu một khía cạnh của hệ thống.

## 2. Học bằng mô hình: chọn phần cần giữ lại

### 2.1. Mô hình gồm những gì?

Trong khoa học máy tính, mô hình là cách biểu diễn có chọn lọc một hệ thống hoặc vấn đề. Nó có thể là sơ đồ, quy tắc logic, cấu trúc dữ liệu, mã giả, công thức chi phí hay một chương trình mô phỏng. Mô hình tốt không nhất thiết giống thực tế ở mọi chi tiết; nó phải **đủ chính xác cho câu hỏi đang xét**.

Khi gặp một khái niệm mới, hãy viết ra năm thành phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ: tìm kiếm nhị phân |
|---|---|---|
| Đầu vào | Hệ thống nhận gì? | Dãy số và giá trị cần tìm |
| Giả định | Điều gì phải đúng từ trước? | Dãy được sắp xếp tăng dần |
| Quy tắc | Hệ thống biến đổi trạng thái thế nào? | So sánh phần tử giữa, loại nửa khoảng tìm kiếm |
| Đầu ra | Kết quả được định nghĩa ra sao? | Một vị trí hợp lệ hoặc −1 nếu không thấy |
| Phạm vi | Mô hình bỏ qua hoặc chưa bảo đảm điều gì? | Chi phí sắp xếp, bộ nhớ đệm, thời gian thực trên máy |

Nếu thiếu giả định, bạn có thể áp dụng một thuật toán đúng vào dữ liệu không phù hợp. Nếu thiếu định nghĩa đầu ra, bạn khó biết một ví dụ đã “đúng” hay chưa. Nếu thiếu phạm vi, bạn dễ biến một kết luận trong mô hình thành lời khẳng định quá mức về thực tế.

### 2.2. Từ thao tác đến dự đoán

Tìm kiếm tuyến tính xét lần lượt các phần tử. Nếu giá trị không xuất hiện trong dãy gồm *n* phần tử, nó cần xét **n** phần tử.

Tìm kiếm nhị phân trên dãy tăng dần so sánh giá trị cần tìm với phần tử ở giữa. Nếu giá trị cần tìm lớn hơn phần tử giữa, nửa bên trái không thể chứa nó; nếu nhỏ hơn, nửa bên phải không thể chứa nó. Sau mỗi bước, khoảng cần xét còn khoảng một nửa. Sau *k* bước, quy mô còn xấp xỉ *n / 2^k*. Đây là lý do số bước tăng theo **log₂(n)**, thay vì tăng tuyến tính theo *n*.

Đó là **mô hình chi phí theo số lượt xét phần tử**. Nó hữu ích khi học độ phức tạp thuật toán, nhưng chưa nói chính xác số mili giây chương trình sẽ chạy. Trên máy thật còn có chi phí gọi hàm, truy cập bộ nhớ, dự đoán nhánh, trình thông dịch, tải hệ điều hành và nhiều yếu tố khác.

### 2.3. Mỗi câu hỏi cần một mức trừu tượng thích hợp

| Cần tìm hiểu | Mô hình thích hợp | Chi tiết tạm bỏ qua |
|---|---|---|
| Thông tin được lưu ra sao? | Bit, byte, bảng mã, biểu diễn số | Công nghệ vật lý của ô nhớ |
| Thuật toán có đúng không? | Trạng thái, tiền điều kiện, bất biến vòng lặp | Độ trễ của từng lệnh CPU |
| Thuật toán tăng chi phí thế nào? | Số phép toán theo kích thước đầu vào | Nhiễu thời gian đo trên một máy |
| Chương trình chạy đồng thời ra sao? | Tiến trình/luồng, lịch thực thi, vùng dữ liệu dùng chung | Từng chu kỳ CPU |
| Gửi dữ liệu qua mạng mất bao lâu? | Độ trễ, băng thông, lượng dữ liệu | Chi tiết từng linh kiện mạng |
| Truy vấn cơ sở dữ liệu chậm vì sao? | Số bản ghi đọc, chỉ mục, kế hoạch thực thi | Cách mọi khối dữ liệu nằm trên đĩa |

**Nguyên tắc chọn mô hình:** bắt đầu bằng mô hình đơn giản nhất trả lời được câu hỏi, ghi rõ giả định, rồi bổ sung chi tiết khi quan sát không còn khớp dự đoán.

## 3. Học bằng ví dụ: kiểm tra cả điều bình thường lẫn ca biên

Ví dụ có tác dụng biến quy tắc trừu tượng thành một chuỗi bước cụ thể. Tuy nhiên, một ví dụ “đẹp” hiếm khi đủ để xác nhận bạn đã hiểu quy tắc.

Với dãy đã sắp xếp **[1, 3, 5, 7, 9]**, tìm số **7** bằng tìm kiếm nhị phân:

1. Khoảng ban đầu là các vị trí 0–4; phần tử giữa ở vị trí 2 có giá trị 5.
2. Vì 7 > 5, chỉ giữ khoảng 3–4.
3. Phần tử giữa của khoảng mới ở vị trí 3 có giá trị 7; trả về vị trí 3.

Ta chỉ xét hai phần tử, nhưng chưa nên kết luận “luôn chỉ cần hai bước”. Thử thêm nhiều loại đầu vào:

| Ca thử | Đầu vào minh họa | Điều cần quan sát |
|---|---|---|
| Bình thường | [1, 3, 5, 7, 9], tìm 7 | Tìm thấy một vị trí đúng |
| Không tồn tại | [1, 3, 5, 7, 9], tìm 4 | Trả −1 sau khi thu hẹp hết khoảng |
| Rỗng | [], tìm 3 | Trả −1, không truy cập phần tử |
| Một phần tử | [5], tìm 5 hoặc 2 | Có kết quả đúng trong cả hai tình huống |
| Giá trị biên | [1, 3, 5, 7, 9], tìm 1 hoặc 9 | Không bỏ sót đầu hoặc cuối dãy |
| Trùng lặp | [1, 3, 3, 3, 9], tìm 3 | Trả về **một** vị trí chứa 3; chưa mặc định vị trí đầu tiên |
| Vi phạm giả định | [9, 1, 7, 3, 5], tìm 9 | Thuật toán không còn được bảo đảm đúng |

Các ca thử có mục đích khác nhau. **Ví dụ bình thường** giúp hình dung cơ chế. **Ca biên** kiểm tra hành vi ở ranh giới như dãy rỗng hoặc một phần tử. **Đầu vào không hợp lệ** giúp nhận diện tiền điều kiện. **Dữ liệu đối kháng** cố tình đặt thuật toán vào tình huống khó để lộ lỗi hoặc điểm yếu.

Khi tự học, đừng chỉ chạy ví dụ có sẵn. Hãy **dự đoán kết quả trước khi chạy**, ghi lý do, rồi tìm sự khác biệt giữa dự đoán và quan sát. Sự khác biệt thường chỉ ra phần hiểu biết còn thiếu.

## 4. Học bằng phản ví dụ: bác bỏ một khẳng định quá rộng

**Phản ví dụ** là trường hợp cụ thể cho thấy một phát biểu tổng quát không đúng trong phạm vi nó tuyên bố. Một phản ví dụ hợp lệ đủ để bác bỏ câu “luôn luôn”, nhưng không đủ để xác nhận một quy luật mới sẽ đúng trong mọi trường hợp.

Lấy dãy **[9, 1, 7, 3, 5]** và tìm **9**:

- Bước 1: xét phần tử giữa là 7; vì 9 > 7, thuật toán bỏ các vị trí 0–2.
- Bước 2: xét phần tử ở vị trí 3 là 3; tiếp tục tìm bên phải.
- Bước 3: xét phần tử ở vị trí 4 là 5; tiếp tục tìm bên phải rồi kết luận không thấy.
- Trong khi đó, 9 thực sự nằm ở vị trí 0.

Trường hợp này **bác bỏ** phát biểu “cứ dùng tìm kiếm nhị phân thì tìm đúng trên mọi dãy”. Nó **không bác bỏ** phát biểu đã nêu đúng phạm vi: “tìm kiếm nhị phân hoạt động đúng trên dãy đã sắp xếp theo cùng thứ tự so sánh”.

Một số bẫy lập luận thường gặp:

| Phát biểu quá rộng | Phản ví dụ hoặc giới hạn | Cách sửa phát biểu |
|---|---|---|
| “Tìm kiếm nhị phân luôn nhanh hơn tuyến tính.” | Dãy rất nhỏ; chi phí chuẩn bị/sắp xếp có thể lớn hơn lợi ích | So sánh dưới cùng điều kiện và thước đo; tính cả chi phí chuẩn bị |
| “Một ký tự luôn chiếm một byte.” | Chữ “á” mã hóa UTF-8 thường chiếm 2 byte; nhiều emoji chiếm 4 byte | Phân biệt ký tự, điểm mã Unicode và byte của một bảng mã cụ thể |
| “Hai luồng luôn in theo thứ tự đã khởi chạy.” | Hệ điều hành có thể xếp lịch theo các thứ tự khác nhau | Chỉ bảo đảm thứ tự nếu có cơ chế đồng bộ phù hợp |
| “Có chỉ mục thì mọi truy vấn cơ sở dữ liệu đều nhanh hơn.” | Bảng nhỏ hoặc truy vấn đọc phần lớn bản ghi có thể phù hợp hơn với quét bảng | Xem kế hoạch thực thi, độ chọn lọc và chi phí truy cập |

Một cách tạo phản ví dụ có hệ thống là hỏi: “Điều gì xảy ra nếu đầu vào rỗng?”, “Nếu mọi phần tử giống nhau?”, “Nếu đảo thứ tự?”, “Nếu dữ liệu lớn gấp 1.000 lần?”, “Nếu hai thao tác diễn ra cùng lúc?”, “Nếu giả định ít được nhắc đến không còn đúng?”.

**Phân biệt lỗi và điều kiện không hợp lệ:** nếu thuật toán được mô tả chỉ nhận dãy đã sắp xếp, đầu vào chưa sắp xếp minh họa lý do cần tiền điều kiện; nó chưa phải bằng chứng thuật toán sai trên đầu vào hợp lệ.

## 5. Học bằng thí nghiệm: tạo bằng chứng có thể tái lập

### 5.1. Xây dựng một thí nghiệm nhỏ

Ta kiểm tra dự đoán: “Khi số phần tử tăng gấp đôi và giá trị cần tìm không có trong dãy, số lượt xét của tìm kiếm nhị phân tăng khoảng một lượt; tìm kiếm tuyến tính cần xét thêm nhiều phần tử tương ứng với độ tăng kích thước”.

Thiết kế thí nghiệm:

- **Biến chủ động thay đổi:** kích thước dãy *n* (8, 16, 32, 64).
- **Biến đo:** số lần thuật toán **xét một phần tử**; đây không phải tổng số phép so sánh mức máy.
- **Yếu tố giữ cố định:** các dãy đều là số nguyên tăng dần từ 0 đến *n − 1*; giá trị tìm bằng *n* nên chắc chắn không xuất hiện; dùng cùng định nghĩa một lượt xét.
- **Giả thuyết:** tìm kiếm tuyến tính xét đúng *n* phần tử; tìm kiếm nhị phân tăng lượt xét chậm hơn nhiều.

Chạy mã Python 3 sau. Hai hàm trả về bộ đôi **(vị trí, số lượt xét)**; vị trí −1 có nghĩa là không tìm thấy.

~~~python
def linear_search(items, target):
    inspections = 0
    for index, value in enumerate(items):
        inspections += 1
        if value == target:
            return index, inspections
    return -1, inspections


def binary_search(items, target):
    # Điều kiện: items đã được sắp xếp tăng dần.
    left, right = 0, len(items) - 1
    inspections = 0
    while left <= right:
        middle = (left + right) // 2
        inspections += 1
        if items[middle] == target:
            return middle, inspections
        if items[middle] < target:
            left = middle + 1
        else:
            right = middle - 1
    return -1, inspections


print("n | tuyen_tinh | nhi_phan")
for n in (8, 16, 32, 64):
    items = list(range(n))
    target = n  # Không thuộc items.
    linear_count = linear_search(items, target)[1]
    binary_count = binary_search(items, target)[1]
    print(n, linear_count, binary_count, sep=" | ")
~~~

Đầu ra dự kiến:

~~~text
n | tuyen_tinh | nhi_phan
8 | 8 | 4
16 | 16 | 5
32 | 32 | 6
64 | 64 | 7
~~~

Đây là thí nghiệm **đếm bước xác định**: với đúng dữ liệu và thuật toán trên, kết quả không phụ thuộc tốc độ CPU. Bạn có thể kiểm tra từng bước bằng tay. Khi *n* tăng từ 8 lên 64, số lượt xét của tìm kiếm tuyến tính tăng từ 8 lên 64, còn tìm kiếm nhị phân từ 4 lên 7. Mẫu quan sát phù hợp với phân tích O(n) và O(log n) cho trường hợp đang xét.

Lưu ý rằng ký hiệu **O(...)** mô tả giới hạn tăng trưởng theo kích thước đầu vào dưới một mô hình chi phí, không phải công thức dự đoán số mili giây thực thi. Từ bảng trên, ta **không** được kết luận tìm kiếm nhị phân “nhanh hơn đúng 64/7 lần” trên mọi máy: ta chỉ đo lượt xét phần tử, và chỉ đo một loại trường hợp.

### 5.2. Cố tình thay đổi một giả định

Sau khi thí nghiệm hợp lệ hoạt động như dự đoán, hãy thử dữ liệu chưa sắp xếp:

~~~python
items = [9, 1, 7, 3, 5]
print(linear_search(items, 9))  # (0, 1)
print(binary_search(items, 9))  # (-1, 3)
~~~

Quan sát này không cho thấy một lỗi ngẫu nhiên. Nó phù hợp với **cơ chế**: quy tắc loại nửa dãy chỉ hợp lệ khi các phần tử có thứ tự. Thay đổi tiền điều kiện làm đứt chuỗi lập luận bảo đảm tính đúng đắn.

### 5.3. Khi nào nên đo thời gian thật?

Đếm bước giúp học thuật toán; đo thời gian giúp đánh giá chương trình trên thiết bị và tập dữ liệu cụ thể. Nếu chuyển sang đo thời gian, hãy:

1. Định nghĩa chính xác **công việc cần đo**: chỉ tra cứu hay gồm cả tạo dữ liệu và sắp xếp?
2. Dùng dữ liệu đầu vào có cùng ý nghĩa và độ khó; kiểm tra các hàm trả kết quả đúng trước khi đo.
3. Chạy nhiều lần, ghi phân bố kết quả và dùng số đo tóm tắt như trung vị; không phụ thuộc một lần bấm đồng hồ.
4. Kiểm soát hoặc ghi nhận các yếu tố như phần mềm chạy nền, tải CPU, bộ nhớ đệm, phiên bản ngôn ngữ và cấu hình máy.
5. Mô tả phạm vi áp dụng: các kết quả đo trên một máy, một kích thước và một loại dữ liệu **không tự động** đúng cho mọi môi trường.

Nếu thử tìm một giá trị trong tập dữ liệu mới chỉ **một lần**, chi phí sắp xếp trước khi tìm kiếm nhị phân có thể không đáng. Nếu cần **rất nhiều lần tra cứu** trên dữ liệu đã sắp xếp, đánh đổi có thể khác. Bởi vậy, quyết định kỹ thuật cần tính cả chi phí chuẩn bị, chi phí cập nhật dữ liệu và số lần truy vấn.

## 6. Học bằng giải thích: từ quan sát đến cơ chế

Một báo cáo thí nghiệm tốt trả lời ít nhất bốn câu hỏi:

1. **Quan sát:** đo hoặc thấy chính xác điều gì? Ví dụ: với dãy 64 phần tử và mục tiêu không tồn tại, hàm tuyến tính xét 64 phần tử, hàm nhị phân xét 7 phần tử.
2. **Cơ chế:** vì sao có sự khác biệt? Thuật toán tuyến tính không loại bỏ nhiều ứng viên mỗi bước; thuật toán nhị phân loại gần một nửa nhờ tính có thứ tự.
3. **Giới hạn kết luận:** kết quả chỉ áp dụng trong điều kiện nào? Hai hàm Python trên, các dãy tăng dần, các mục tiêu không tồn tại, thước đo là lượt xét.
4. **Dự đoán tiếp theo:** nếu tăng lên 128 phần tử thì sẽ thế nào? Dự đoán 128 lượt với tuyến tính và 8 lượt với nhị phân trong cách tạo dữ liệu này; có thể kiểm tra bằng cách thêm 128 vào vòng lặp.

Đừng đồng nhất ba tầng sau:

| Tầng | Ví dụ | Không nên suy ra ngay |
|---|---|---|
| **Dữ liệu quan sát** | Chương trình báo 7 lượt xét khi n = 64 | “Mọi đầu vào đều cần 7 lượt” |
| **Giải thích theo mô hình** | Thu hẹp khoảng tìm kiếm khoảng một nửa mỗi bước | “Thời gian thực chạy giảm đúng theo tỷ lệ ấy” |
| **Kết luận khái quát** | Trường hợp xấu nhất trên dãy đã sắp xếp tăng theo O(log n) | “Nhị phân luôn là lựa chọn tốt nhất cho mọi dữ liệu” |

Nếu quan sát không khớp dự đoán, hãy lần lượt kiểm tra: (a) mã có đúng thuật toán dự định không; (b) đầu vào có thỏa tiền điều kiện không; (c) đơn vị đo có nhất quán không; (d) có yếu tố chưa được đưa vào mô hình không; (e) giả thuyết ban đầu có quá rộng không. **Đừng sửa lời giải thích chỉ để khớp một con số**; hãy tìm cơ chế và kiểm tra bằng thí nghiệm mới.

Kết quả “không khác biệt đáng kể” cũng có giá trị. Có thể hai cách làm gần như tương đương ở kích thước nhỏ, sai số đo che khuất khác biệt hoặc giả thuyết cần điều chỉnh. Hãy báo cáo cả kết quả trái kỳ vọng thay vì chỉ chọn các lần thử ủng hộ dự đoán.

## 7. Kết nối phương pháp với các mảng nền tảng khoa học máy tính

Năm hoạt động này không chỉ dùng cho thuật toán. Chúng giúp đặt câu hỏi tốt hơn ở hầu hết chủ đề của COMPUTER_SCIENCE_FUNDAMENTALS.

### 7.1. Biểu diễn thông tin: “một ký tự bằng một byte?”

**Mô hình sai quá mức:** cứ có một ký tự hiển thị thì tốn một byte.  
**Mô hình phù hợp hơn:** byte là đơn vị lưu trữ 8 bit; một chuỗi ký tự cần được mã hóa theo quy tắc như UTF-8, và số byte tùy vào điểm mã Unicode cũng như cách biểu diễn chuỗi.

Ví dụ trong Python 3:

~~~python
for text in ("A", "á", "🙂"):
    print(text, len(text), len(text.encode("utf-8")))
~~~

Kết quả tương ứng là **1, 2 và 4 byte UTF-8**, dù mỗi chuỗi trong ví dụ gồm một điểm mã Unicode theo cách Python đếm độ dài. Một ký tự *nhìn giống nhau* còn có thể được biểu diễn bằng nhiều điểm mã, chẳng hạn chữ “á” viết sẵn hoặc chữ “a” cộng dấu sắc kết hợp. Vì thế, cần tách ba khái niệm: **ký tự nhìn thấy**, **điểm mã Unicode** và **số byte sau mã hóa**.

**Phản ví dụ** ở đây không làm UTF-8 “không nhất quán”; nó bác bỏ giả định sai rằng ký tự hiển thị, điểm mã và byte luôn tương ứng một–một. Cách kiểm tra là mã hóa các trường hợp khác nhau và đối chiếu đúng đơn vị đo.

### 7.2. Logic và tính đúng đắn: thử nghiệm chưa thay thế chứng minh

Giả sử một hàm tìm kiếm trả về vị trí *i* khi tìm thấy *x*. Ta cần một điều kiện hậu nghiệm rõ ràng: nếu trả về vị trí không âm, chỉ số ấy phải nằm trong dãy và phần tử ở đó phải bằng *x*; nếu trả về −1, *x* không được xuất hiện trong dãy **hợp lệ**.

Một số ví dụ chạy đúng giúp phát hiện lỗi, nhưng không chứng minh hàm đúng với mọi đầu vào. Để tăng mức tin cậy, hãy kết hợp:

- **Tiền điều kiện:** dãy đã sắp xếp tăng dần.
- **Bất biến vòng lặp:** nếu *x* tồn tại mà chưa tìm thấy, nó vẫn nằm trong khoảng chỉ số từ *left* đến *right*.
- **Tiến triển:** mỗi vòng lặp làm khoảng tìm kiếm nhỏ lại.
- **Kết thúc:** khi khoảng rỗng, không còn vị trí hợp lệ chứa *x*; khi phần tử giữa bằng *x*, trả về vị trí phù hợp.

Lối giải thích này nối mô hình logic với mã chạy thực tế. Nếu thiếu bất biến hoặc chưa chứng minh việc loại nửa khoảng là an toàn, vài lần chạy thành công vẫn chưa đủ để khẳng định tính đúng đắn tổng quát.

### 7.3. Cấu trúc dữ liệu và độ phức tạp: hỏi “trong điều kiện nào?”

Danh sách, tập hợp, bảng băm và cây tìm kiếm phù hợp với các thao tác khác nhau. Ví dụ, tra cứu phần tử trong một cấu trúc dựa trên băm thường có chi phí kỳ vọng gần O(1) dưới các giả định về phân phối băm và cách cài đặt; nhưng va chạm, chi phí tính hàm băm, bộ nhớ và đặc tính dữ liệu có thể ảnh hưởng hiệu năng.

Khi thấy một bảng so sánh độ phức tạp, hãy hỏi: thao tác đang xét là gì, trường hợp trung bình hay xấu nhất, yêu cầu lưu trữ bao nhiêu, xây dựng cấu trúc có tốn công không? Một phản ví dụ hữu ích là trường hợp cấu trúc “nhanh hơn” khi tra cứu nhưng chậm hơn khi phải liên tục cập nhật hoặc khởi tạo lại.

### 7.4. Hệ điều hành: mô hình tuần tự và thực thi đồng thời

Chương trình đơn luồng dễ được mô hình hóa thành chuỗi lệnh. Khi có nhiều luồng/tiến trình, lịch thực thi có thể xen kẽ; cùng một đoạn chương trình thiếu đồng bộ có thể cho kết quả khác nhau giữa các lần chạy. Hãy dựng bảng các bước đọc/ghi trên biến dùng chung, thử các cách xen kẽ và tìm phản ví dụ cho giả định “lệnh khởi chạy trước luôn hoàn thành trước”.

Nếu hai luồng cùng thực hiện thao tác “đọc giá trị hiện tại rồi ghi giá trị cộng một”, kết quả cuối có thể thiếu một lần tăng khi cả hai đọc cùng giá trị ban đầu và việc cập nhật không được đồng bộ. Mô hình lịch thực thi giải thích cơ chế tốt hơn việc chỉ chạy lại chương trình nhiều lần và hy vọng tái hiện lỗi.

### 7.5. Mạng máy tính: phân biệt độ trễ và thông lượng

Một mô hình ban đầu cho thời gian truyền khối dữ liệu có thể là **thời gian ≈ độ trễ khởi đầu + kích thước dữ liệu / tốc độ truyền hiệu dụng**. Mô hình này giúp dự đoán: dữ liệu lớn hơn thường cần nhiều thời gian truyền hơn; đường truyền có độ trễ cao vẫn có thể gây chậm khi trao đổi nhiều thông điệp nhỏ.

Thử phản ví dụ “mạng có băng thông cao thì mọi yêu cầu đều hoàn thành nhanh”: một yêu cầu rất nhỏ vẫn có thể chậm vì độ trễ khứ hồi, thiết lập kết nối, xử lý máy chủ, xếp hàng hoặc truyền lại gói. Thí nghiệm cần giữ kích thước yêu cầu tương đương, phân biệt thời gian phía máy khách với thời gian phía máy chủ, và ghi nhận điều kiện mạng. Mô hình đơn giản hữu dụng nhưng cần mở rộng khi xuất hiện các tác động này.

### 7.6. Cơ sở dữ liệu: chỉ mục là một giả thuyết cần đo

Giả thuyết “thêm chỉ mục sẽ làm truy vấn nhanh hơn” cần được thu hẹp theo loại truy vấn và dữ liệu. Hãy tạo câu hỏi như: “Với bảng lớn, truy vấn lọc một số rất ít bản ghi theo cột được đánh chỉ mục có giảm số bản ghi cần đọc không?”.

Ví dụ minh họa: so sánh kế hoạch thực thi của truy vấn lọc theo một giá trị hiếm trước và sau khi tạo chỉ mục; giữ dữ liệu và câu truy vấn tương đương; quan sát số hàng/khối được đọc và thời gian thực tế. Sau đó thử truy vấn trả về hầu hết bản ghi: hệ quản trị có thể chọn quét toàn bảng vì dùng chỉ mục không còn lợi. Đây là cách chuyển nhận định “chỉ mục tốt” thành hiểu biết có **điều kiện và đánh đổi**.

## 8. Một quy trình học có thể dùng cho bất kỳ bài nào

Hãy tạo một trang ghi chép ngắn cho mỗi khái niệm. Có thể dùng khuôn sau:

| Mục ghi chép | Nội dung cần có |
|---|---|
| Câu hỏi | Một vấn đề cụ thể, không quá rộng |
| Mô hình | Đầu vào, đầu ra, giả định, quy tắc vận hành |
| Dự đoán | Một kết quả quan sát/đo được trước khi chạy thử |
| Ví dụ | Một trường hợp bình thường và ít nhất một ca biên |
| Phản ví dụ | Trường hợp bác bỏ phiên bản quá rộng của nhận định hoặc làm rõ tiền điều kiện |
| Thí nghiệm | Biến thay đổi, biến đo, yếu tố giữ cố định, cách tái lập |
| Kết quả | Dữ liệu thật, kể cả những giá trị trái dự đoán |
| Giải thích | Cơ chế, giới hạn, câu hỏi tiếp theo và điều chỉnh mô hình |

### Phân biệt các loại bằng chứng

- **Ví dụ đúng:** chứng tỏ ý tưởng hoạt động trong trường hợp đã thử, giúp học cách vận hành.
- **Phản ví dụ hợp lệ:** đủ để bác bỏ một khẳng định “đúng với mọi trường hợp”.
- **Thí nghiệm lặp lại được:** cho bằng chứng thực nghiệm trong điều kiện kiểm soát, hỗ trợ đánh giá hiệu năng và hành vi.
- **Lập luận/chứng minh:** có thể bảo đảm một tính chất cho cả lớp đầu vào thỏa các giả định, nếu các bước lập luận hợp lệ.
- **Đo đạc trên hệ thống thật:** cần để đánh giá các yếu tố mô hình trừu tượng đã bỏ qua; không nên thay thế việc xác minh tính đúng đắn.

Một thói quen hữu ích là luôn viết hai câu sau kết quả: **“Dữ liệu cho thấy…”** và **“Điều đó phù hợp với cơ chế… trong điều kiện…”**. Sau đó thêm câu **“Chưa thể suy ra…”** để tránh kết luận quá mức.

## 9. Tự luyện: dự đoán trước, giải thích sau

**Bài 1 — Ca biên.** Với dãy rỗng và hàm tìm kiếm nhị phân ở mục 5, đầu ra là gì? Vòng lặp chạy mấy lần? Vì sao không phát sinh lỗi truy cập phần tử?

**Bài 2 — Phản ví dụ hay lỗi thuật toán?** Một người dùng tìm kiếm nhị phân với dãy [4, 1, 8, 2], nhận −1 khi tìm 4, rồi kết luận “tìm kiếm nhị phân không đúng”. Lập luận có thiếu điều kiện nào? Hãy sửa phát biểu.

**Bài 3 — Thiết kế thí nghiệm.** Bạn muốn biết tìm kiếm nhị phân có tiết kiệm thời gian cho ứng dụng thường xuyên tra cứu khách hàng hay không. Hãy nêu ít nhất ba biến/yếu tố cần ghi nhận ngoài số phần tử.

**Bài 4 — Giải thích kết quả.** Hai thuật toán có số lượt xét rất khác nhau, nhưng thời gian chạy đo được gần bằng nhau với dãy 16 phần tử. Có mâu thuẫn với mô hình O(n) và O(log n) không? Nêu ít nhất hai khả năng.

**Bài 5 — Chuyển miền kiến thức.** Một truy vấn SQL chạy nhanh trên bảng 100 hàng, nhưng chậm trên bảng 10 triệu hàng. Hãy viết một giả thuyết có thể thử, một phép đo và một yếu tố phải giữ tương đương.

### Gợi ý tự kiểm tra

1. Trả về **(−1, 0)**; ngay từ đầu *left = 0* và *right = −1* nên điều kiện vòng lặp sai.
2. Dãy chưa sắp xếp; phát biểu đúng là thuật toán chỉ được bảo đảm trên đầu vào thỏa tiền điều kiện sắp xếp phù hợp.
3. Có thể ghi nhận số lần tra cứu, dữ liệu đã được sắp xếp hay chưa, tần suất thêm/xóa, chi phí chuẩn bị, phân bố mục tiêu có/không tồn tại, cấu hình máy và cách đo.
4. Không mâu thuẫn: ký hiệu O mô tả xu hướng khi kích thước tăng, còn đầu vào nhỏ dễ bị chi phối bởi chi phí cố định, bộ nhớ đệm hoặc nhiễu của phép đo thời gian.
5. Ví dụ giả thuyết: với điều kiện lọc trả rất ít hàng, chỉ mục trên cột lọc sẽ giảm công việc đọc trên bảng lớn; đo kế hoạch thực thi và số hàng/khối đọc, giữ dữ liệu, câu truy vấn và môi trường so sánh phù hợp.

## 10. Kiểm tra chất lượng một kết luận kỹ thuật

Trước khi cho rằng mình đã hiểu một chủ đề, hãy tự hỏi:

- [ ] Tôi mô tả được khái niệm bằng mô hình ngắn gọn, có đầu vào, đầu ra và giả định.
- [ ] Tôi tự bước qua được một ví dụ bình thường mà không nhìn đáp án.
- [ ] Tôi đã thử dãy rỗng, trường hợp biên hoặc trường hợp bất lợi phù hợp với chủ đề.
- [ ] Tôi biết một phản ví dụ bác bỏ **phát biểu quá rộng** nhưng không đánh tráo điều kiện của phát biểu chính xác.
- [ ] Tôi nêu được biến đo, biến thay đổi và các yếu tố cần giữ cố định trong thí nghiệm.
- [ ] Tôi phân biệt được tính đúng đắn của thuật toán, độ phức tạp tiệm cận và thời gian chạy thực tế.
- [ ] Tôi giải thích kết quả bằng cơ chế, đồng thời chỉ ra điều chưa được chứng minh.
- [ ] Tôi biết phải sửa mô hình hoặc đặt thí nghiệm tiếp theo thế nào khi gặp dữ liệu trái dự đoán.

**Ý tưởng cốt lõi:** học khoa học máy tính là luyện khả năng đưa ra mô hình có điều kiện, dự đoán từ mô hình đó, tìm bằng chứng có thể kiểm tra và dùng kết quả để cải thiện cách hiểu. Kỹ năng ấy đi cùng bạn từ bài tập về bit và thuật toán cho đến lúc phân tích chương trình chạy trên hệ điều hành, qua mạng và truy cập cơ sở dữ liệu ngoài đời.
