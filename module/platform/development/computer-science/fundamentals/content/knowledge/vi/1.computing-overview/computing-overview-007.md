# Nền tảng chung, kiến thức tiên quyết và các hướng học chuyên sâu

> **Chương:** Tổng quan ngành  
> **Phạm vi:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế.

Khoa học máy tính (computer science) nghiên cứu cách **biểu diễn thông tin, tổ chức phép tính, tìm lời giải đúng và hiểu giới hạn của lời giải**. Lập trình là công cụ để thể hiện, thực hiện và kiểm nghiệm ý tưởng, nhưng biết cú pháp một ngôn ngữ chưa đồng nghĩa với hiểu vì sao chương trình đúng, có hiệu quả hoặc hoạt động đáng tin cậy.

Hãy xét ứng dụng quản lý thư viện: người dùng tìm sách, hệ thống lọc kết quả, hiển thị tình trạng mượn, lưu giao dịch và phản hồi. Đằng sau giao diện có dữ liệu mã hóa thành byte, thuật toán, cấu trúc dữ liệu, tiến trình trên hệ điều hành, truy vấn cơ sở dữ liệu và giao tiếp mạng. Khi hai người cùng muốn mượn một cuốn sách, ta còn cần giải quyết truy cập đồng thời và tính nhất quán. Bài học này giúp kết nối các góc nhìn ấy và nhận diện hướng học chuyên sâu tiếp theo.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mối quan hệ giữa tư duy tính toán, logic, biểu diễn dữ liệu, thuật toán, cấu trúc dữ liệu và hệ thống máy tính.
2. Xác định những kiến thức toán, lập trình và công cụ cần học ở mức nền tảng trước khi chuyên sâu.
3. Mô tả bài toán bằng đầu vào, đầu ra, điều kiện trước/sau và bất biến; bước đầu ước lượng thời gian và bộ nhớ.
4. Giải thích ở mức nhập môn việc chương trình dùng CPU, RAM, hệ điều hành, mạng và cơ sở dữ liệu.
5. So sánh các hướng chuyên sâu bằng câu hỏi trọng tâm, tiên quyết và sản phẩm thử sức.
6. Thiết kế lộ trình học dựa trên thực hành, kiểm thử và tiêu chí đánh giá.

## 2. Bản đồ kiến thức chung

Có thể nhìn một hệ thống máy tính qua chuỗi câu hỏi từ vấn đề đến cách vận hành:

~~~mermaid
flowchart TD
    A["Nhu cầu và bài toán"] --> B["Mô hình hóa, logic, tư duy tính toán"]
    B --> C["Dữ liệu, thuật toán, cấu trúc dữ liệu"]
    C --> D["Chương trình, ngôn ngữ, kiểm thử"]
    D --> E["CPU, bộ nhớ, hệ điều hành"]
    E --> F["Mạng, cơ sở dữ liệu, ứng dụng"]
    F -. "Yêu cầu và phản hồi" .-> A
~~~

Đây là **bản đồ quan hệ**, không phải chuỗi bước bắt buộc: một chương trình có thể không dùng mạng; một bài toán lý thuyết có thể không cần ứng dụng. Khi học, ta liên tục đi từ ví dụ cụ thể về nguyên lý và từ nguyên lý trở lại hệ thống.

| Mảng kiến thức | Câu hỏi cần trả lời | Ví dụ trong thư viện |
| --- | --- | --- |
| Tư duy tính toán | Chia và đơn giản hóa bài toán thế nào? | Tách tra cứu, mượn/trả, quản lý thành viên |
| Logic và toán rời rạc | Điều kiện đúng và quan hệ là gì? | Không thể mượn sách đã cho người khác mượn |
| Biểu diễn thông tin | Dữ liệu thành bit, byte, kiểu dữ liệu ra sao? | Mã sách, chuỗi Unicode, trạng thái |
| Thuật toán | Các bước giải bài cụ thể là gì? | Tìm kiếm, lọc và sắp xếp sách |
| Cấu trúc dữ liệu | Lưu thông tin thế nào để thao tác hiệu quả? | Danh sách, tập mã, bảng tra cứu |
| Lập trình và kiểm thử | Hiện thực và kiểm chứng giải pháp ra sao? | Hàm xử lý, tình huống biên, báo lỗi |
| Hệ thống | Chương trình chạy, lưu và giao tiếp thế nào? | Tiến trình, HTTP, SQL, tệp |
| Chuyên sâu | Cần tối ưu hoặc mở rộng phần nào? | Bảo mật, phân tán, dữ liệu, AI |

**Khoa học máy tính** tập trung vào nguyên lý và mô hình tính toán. **Kỹ nghệ phần mềm** áp dụng nguyên lý và phương pháp để xây dựng, vận hành, bảo trì phần mềm theo yêu cầu thực tế. **Lập trình** là hoạt động diễn đạt giải pháp bằng ngôn ngữ cụ thể; đó là kỹ năng thiết yếu nhưng không bao trùm toàn ngành.

## 3. Tư duy tính toán: bắt đầu từ vấn đề

### 3.1. Bốn thao tác nền tảng

- **Phân rã (decomposition):** chia vấn đề lớn thành phần có thể hiểu và kiểm tra độc lập, như xác thực, tra cứu, kiểm tra trạng thái và lưu lượt mượn.
- **Nhận ra mẫu (pattern recognition):** nhận thấy những vấn đề có cấu trúc giống nhau; kiểm tra sách còn trống và kiểm tra ghế còn trống đều liên quan đến cấp phát tài nguyên.
- **Trừu tượng hóa (abstraction):** chỉ giữ chi tiết liên quan đến mục tiêu hiện tại; tìm sách theo mã chưa cần dùng ảnh bìa.
- **Thiết kế thuật toán (algorithm design):** tạo quy trình hữu hạn, rõ ràng để chuyển đầu vào hợp lệ thành đầu ra mong muốn.

Nếu mô hình sai, thuật toán thực hiện nhanh vẫn giải sai bài toán. Nếu mô hình đúng mà không xét chi phí, giải pháp có thể chạy tốt với mười bản ghi nhưng chậm với một triệu bản ghi.

### 3.2. Viết hợp đồng đầu vào và đầu ra

Ví dụ: **loại mã sách trùng, giữ thứ tự lần đầu xuất hiện**.

- **Đầu vào:** một danh sách mã sách dạng chuỗi, có thể rỗng hoặc lặp.
- **Đầu ra:** danh sách chứa mỗi mã đúng một lần, theo thứ tự xuất hiện đầu tiên.
- **Điều kiện trước:** mọi phần tử là chuỗi dùng được trong một tập hợp.
- **Điều kiện sau:** không có mã lạ, không có mã trùng; thứ tự lần xuất hiện đầu tiên được giữ nguyên.

~~~python
def unique_in_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


assert unique_in_order(["CS01", "DB02", "CS01", "OS03"]) == [
    "CS01", "DB02", "OS03"
]
assert unique_in_order([]) == []
~~~

**Vì sao đúng?** Sau khi xử lý k phần tử, bất biến vòng lặp là: *result chứa đúng các mã phân biệt từ k phần tử đầu, theo thứ tự lần xuất hiện đầu tiên; seen chứa cùng tập mã*. Ban đầu bất biến đúng vì hai cấu trúc rỗng. Mỗi bước chỉ thêm mã chưa gặp vào cả hai, nên bất biến được giữ. Khi kết thúc, điều kiện sau được thỏa mãn.

**Chi phí:** nếu mỗi thao tác tra cứu/chèn vào bảng băm mất thời gian trung bình hằng số thì thời gian trung bình là **O(n)** với n mã; bộ nhớ phụ xấu nhất **O(n)**. Trường hợp va chạm băm bất lợi có thể chậm hơn, do đó O(n) ở đây là kết luận trung bình có giả định. Nếu dò từng mã trong danh sách kết quả thay vì dùng seen, chi phí xấu nhất có thể thành **O(n²)**.

Nên kiểm thử danh sách rỗng, một phần tử, tất cả giống nhau, tất cả khác nhau, mã Unicode và chuỗi rỗng. Kiểm thử hữu hạn giúp phát hiện lỗi; chứng minh đúng cho mọi đầu vào cần lập luận về bất biến và điều kiện trước.

### 3.3. Từ yêu cầu đến lời giải đáng tin

Trước khi viết code, hãy nêu rõ **dữ liệu hợp lệ là gì, kết quả đúng là gì, giả định nào được dùng và tình huống biên nào có thể phá lời giải**. Sau khi chạy thử, hãy đọc lại yêu cầu: một hàm xóa trùng nhưng đảo thứ tự vẫn có thể “chạy được” dù sai đề bài.

## 4. Biểu diễn thông tin: bit, byte và kiểu dữ liệu

Máy tính xử lý những trạng thái vật lý được mô hình hóa bằng **bit** 0 và 1. Một **byte** thường gồm 8 bit; n bit tạo được **2^n** mẫu bit. Dãy bit tự nó không mang nghĩa cố định: cùng 8 bit có thể là số nguyên, một phần của văn bản, màu sắc hoặc cờ trạng thái tùy cách diễn giải.

### 4.1. Nhị phân và miền giá trị hữu hạn

Số thập phân 13 là **1101** trong hệ nhị phân vì 13 = 8 + 4 + 1. Với 8 bit không dấu có 256 giá trị từ 0 đến 255. Với số nguyên có dấu 8 bit dùng **bù hai (two's complement)**, miền giá trị là −128 đến 127; biểu diễn của −3 là **11111101**.

Một phép cộng vượt giới hạn kiểu dữ liệu có thể dẫn đến **tràn số**; ngôn ngữ và môi trường có thể báo lỗi, tính theo modulo hoặc dùng kiểu rộng hơn. Không được mặc định mọi ngôn ngữ xử lý tràn giống nhau. Kiểu số nguyên Python thông thường có thể tăng độ rộng theo bộ nhớ, nhưng kiểu nhị phân cố định, giao thức và cơ sở dữ liệu có giới hạn riêng.

### 4.2. Văn bản Unicode và mã hóa UTF-8

**Unicode** xác định các điểm mã của ký tự. **UTF-8** mã hóa những điểm mã đó thành dãy byte có độ dài biến thiên. Do vậy số byte lưu trữ, số điểm mã và số ký tự mà con người nhìn thấy có thể khác nhau. Hai chuỗi nhìn giống nhau có thể dùng dạng Unicode dựng sẵn hoặc dạng kết hợp dấu; bài toán so khớp văn bản đôi khi cần chuẩn hóa Unicode và quy tắc so sánh theo mục đích.

Cắt tùy tiện giữa các byte của một ký tự UTF-8 nhiều byte có thể tạo chuỗi không giải mã được. Đây là một ví dụ rõ ràng về hậu quả khi nhầm lẫn **đơn vị lưu trữ** với **đơn vị ngữ nghĩa**.

### 4.3. Số thực là biểu diễn gần đúng

Nhiều kiểu số thực dùng dấu phẩy động nhị phân (thường theo IEEE 754). Số thập phân 0,1 không có biểu diễn nhị phân hữu hạn; vì thế:

~~~python
print(0.1 + 0.2 == 0.3)  # False với float Python thông thường
~~~

So sánh kết quả số học khoa học có thể cần dung sai có căn cứ. Với tiền tệ, nên cân nhắc lưu số nguyên đơn vị nhỏ nhất hoặc kiểu số thập phân kèm quy tắc làm tròn rõ ràng. Một ngưỡng sai số tùy tiện không thay thế được yêu cầu chính xác của nghiệp vụ.

### 4.4. Biểu diễn dữ liệu có cấu trúc

Một bản ghi sách có thể là đối tượng chương trình, hàng cơ sở dữ liệu hoặc thông điệp JSON:

~~~json
{
  "code": "CS01",
  "title": "Nhập môn khoa học máy tính",
  "available": true
}
~~~

JSON là định dạng trao đổi thông tin; nó không tự bảo đảm dữ liệu hợp lệ. Ta vẫn cần quy định trường bắt buộc, kiểu, miền giá trị, ý nghĩa của null, quy tắc phiên bản và cách xử lý dữ liệu không đáng tin. Cấu trúc dữ liệu chỉ có ý nghĩa nếu biết **mỗi giá trị đại diện cho điều gì và phải giữ điều kiện nào**.

## 5. Kiến thức tiên quyết: toán, logic và lập trình

Không cần giỏi toàn bộ toán cao cấp mới có thể bắt đầu khoa học máy tính. Những khái niệm **toán rời rạc, logic, hàm và khả năng chứng minh** thường hữu ích rất sớm. Xác suất, đại số tuyến tính và giải tích sẽ quan trọng hơn khi theo các hướng như học máy, đồ họa hoặc tối ưu số.

| Nền tảng | Kiến thức nên nắm | Ứng dụng |
| --- | --- | --- |
| Đại số cơ bản | Biến, hàm, lũy thừa, logarit, bất phương trình | Mô hình kích thước n, tốc độ tăng chi phí |
| Logic mệnh đề | Và, hoặc, phủ định, kéo theo, bảng chân trị | Viết điều kiện, phân tích tính đúng |
| Tập hợp và quan hệ | Phần tử, tập con, hợp/giao, ánh xạ | Tổ chức dữ liệu, khóa, quan hệ |
| Kỹ thuật đếm | Quy tắc cộng/nhân, tổ hợp, hoán vị | Đếm phương án, ước lượng không gian trạng thái |
| Đồ thị | Đỉnh, cạnh, đường đi, chu trình | Mạng, đường đi, phụ thuộc giữa nhiệm vụ |
| Chứng minh | Phản ví dụ, quy nạp, bất biến vòng lặp | Giải thích thuật toán đúng |
| Xác suất và thống kê | Biến cố, kỳ vọng, phân phối, mẫu | Dữ liệu, học máy, kiểm thử thực nghiệm |
| Đại số tuyến tính | Vector, ma trận, phép biến đổi | Đồ họa, học máy, mô phỏng |
| Giải tích và tối ưu | Đạo hàm, gradient, cực trị | Tối ưu số, học sâu, vật lý tính toán |

### 5.1. Logic, lượng từ và phản ví dụ

Gọi P(x) là “cuốn sách x có thể mượn”.

- **∀x, P(x)**: mọi cuốn sách trong phạm vi xét đều có thể mượn.
- **∃x, P(x)**: có ít nhất một cuốn sách có thể mượn.
- **¬∀x, P(x)** tương đương **∃x, ¬P(x)**: có ít nhất một cuốn sách không thể mượn.

Mệnh đề “không phải mọi cuốn sách đều có thể mượn” **không** tương đương “không cuốn sách nào có thể mượn”. Chỉ một phản ví dụ đủ bác bỏ một khẳng định phổ quát.

Hai quy tắc De Morgan thường giúp biến đổi điều kiện:

- ¬(A ∧ B) = ¬A ∨ ¬B.
- ¬(A ∨ B) = ¬A ∧ ¬B.

Đừng mặc định mọi hệ thống chỉ có logic đúng/sai: trong SQL, giá trị **NULL** tham gia logic ba giá trị, nên những biểu thức có NULL cần được hiểu theo ngữ nghĩa của SQL.

### 5.2. Đồ thị là ngôn ngữ của quan hệ

Đồ thị G = (V, E) gồm tập đỉnh V và tập cạnh E. Nếu mỗi đỉnh là một môn học, cạnh A → B có thể biểu diễn “nên biết A trước khi học B”. Cùng cấu trúc đó có thể mô tả mạng máy tính, mạng xã hội, đường đi hoặc thứ tự các tác vụ. Đồ thị có thể có hướng/vô hướng, có trọng số/không trọng số; vì thế cần định nghĩa “đường đi tốt nhất” là ít cạnh, ít thời gian hay chi phí thấp trước khi chọn thuật toán.

### 5.3. Chọn một ngôn ngữ chính để thực hành

Python, Java, JavaScript, C#, C++ hoặc một ngôn ngữ tổng quát khác đều có thể dùng để học nền tảng. Ở giai đoạn đầu, nên chọn **một ngôn ngữ** và hiểu đủ sâu:

1. Biến, kiểu dữ liệu, biểu thức, rẽ nhánh và vòng lặp.
2. Hàm, tham số, giá trị trả về, phạm vi biến và xử lý lỗi.
3. Danh sách, tập hợp, bản đồ khóa–giá trị và thao tác duyệt.
4. Đọc/ghi dữ liệu, sử dụng thư viện, chia mã thành mô-đun.
5. Viết kiểm thử, sử dụng debugger, đọc lỗi và theo dõi trạng thái.
6. Hiểu sự thay đổi được của dữ liệu, tham chiếu/giá trị và mô hình bộ nhớ ở mức ngôn ngữ đang học.

Sau này, học ngôn ngữ thứ hai nên nhằm so sánh **hệ kiểu, mô hình thực thi, quản lý bộ nhớ và thư viện**, thay vì chỉ tích lũy cú pháp.

## 6. Thuật toán, cấu trúc dữ liệu và độ phức tạp

Thuật toán là quy trình giải bài; cấu trúc dữ liệu tổ chức thông tin để thực hiện thao tác cần thiết. Không có một cấu trúc tối ưu cho mọi mục đích. Ví dụ dùng bảng băm để tìm theo mã thường nhanh hơn quét danh sách, nhưng cần thêm bộ nhớ và xử lý cách cập nhật dữ liệu.

### 6.1. Hiểu Big-O đúng ngữ cảnh

Ký hiệu **O(f(n))** mô tả một *cận trên tiệm cận* của hàm chi phí. Ký hiệu **Ω(f(n))** là cận dưới và **Θ(f(n))** là cận chặt tiệm cận. Trong bài nhập môn, “thuật toán O(n)” thường chỉ tốc độ tăng theo n; tuy nhiên, phát biểu đầy đủ phải xác định **n biểu thị gì, thao tác được đếm và trường hợp đang xét** (xấu nhất, trung bình hay tốt nhất).

| Dạng chi phí | Trực giác | Ví dụ thường gặp |
| --- | --- | --- |
| O(1) | Không tăng theo n trong mô hình đang xét | Đọc một phần tử mảng theo chỉ số |
| O(log n) | Mỗi bước giảm đáng kể phạm vi còn lại | Tìm kiếm nhị phân |
| O(n) | Xét lần lượt n phần tử | Tính tổng danh sách |
| O(n log n) | Chia bài toán qua nhiều tầng | Merge sort |
| O(n²) | Xét nhiều cặp trong n phần tử | Hai vòng lặp lồng nhau |
| O(2^n) | Xét số trường hợp tăng theo hàm mũ | Liệt kê mọi tập con |

Nếu n = 1.000.000, n² tương ứng khoảng 10^12 cặp, cho thấy chênh lệch lớn về tăng trưởng. Đây chỉ là **đếm thao tác trong mô hình**, không phải dự đoán thời gian chạy thực tế. Thời gian còn phụ thuộc hằng số ẩn, ngôn ngữ, CPU, cache, I/O và phân bố dữ liệu. O(1) cũng không có nghĩa “mất chính xác một lệnh máy”.

Ngoài thời gian, cần xét **chi phí bộ nhớ**. Một cách tra cứu dùng thêm cấu trúc chỉ mục có thể giảm thời gian nhưng tăng bộ nhớ hoặc chi phí cập nhật. Khi phân tích, cần nói rõ có tính bộ nhớ đầu vào và kết quả hay chỉ tính bộ nhớ phụ.

### 6.2. Những cấu trúc dữ liệu chủ yếu

| Cấu trúc | Điểm mạnh | Giới hạn, đánh đổi |
| --- | --- | --- |
| Mảng/danh sách kiểu mảng | Truy cập theo vị trí, duyệt tuần tự | Chèn/xóa giữa mảng thường cần dời phần tử |
| Hash set | Kiểm tra phần tử đã xuất hiện | Tra cứu trung bình nhanh; xấu nhất có thể chậm |
| Hash map/dictionary | Ánh xạ khóa đến giá trị | Tốn bộ nhớ, cần khóa hợp lệ, xử lý va chạm |
| Stack | Vào sau ra trước (LIFO) | Quay lui, đệ quy, phân tích biểu thức |
| Queue | Vào trước ra trước (FIFO) | Xử lý tác vụ, duyệt BFS |
| Tree | Phân cấp, tìm kiếm theo thứ tự | Phụ thuộc cấu trúc cây và cách cân bằng |
| Graph | Mối quan hệ nhiều–nhiều | Thuật toán tùy hướng, trọng số và chu trình |

Độ phức tạp cụ thể phụ thuộc hiện thực. Ví dụ, thêm phần tử cuối một mảng động thường có chi phí **O(1) trung bình gộp (amortized)**, nhưng lần phải cấp phát lại có thể tốn O(n).

### 6.3. Tìm kiếm nhị phân và điều kiện trước

Giả sử một danh sách số nguyên đã được sắp **không giảm**. Hàm sau trả về một vị trí chứa target, hoặc −1 nếu không tìm thấy:

~~~python
def binary_search(values: list[int], target: int) -> int:
    left, right = 0, len(values)  # khoảng [left, right)

    while left < right:
        mid = left + (right - left) // 2
        if values[mid] < target:
            left = mid + 1
        elif values[mid] > target:
            right = mid
        else:
            return mid
    return -1


assert binary_search([2, 4, 4, 9, 12], 9) == 3
assert binary_search([2, 4, 4, 9, 12], 7) == -1
~~~

Mỗi bước loại khoảng một nửa miền tìm kiếm; thời gian **O(log n)**, bộ nhớ phụ **O(1)**. Nếu có số trùng, hàm trả về *một* vị trí khớp, không bảo đảm là vị trí đầu tiên.

**Bất biến:** nếu target có trong dãy và chưa được trả về, thì một vị trí chứa target vẫn nằm trong khoảng nửa mở [left, right). Nếu dữ liệu chưa sắp theo đúng quan hệ so sánh, bất biến không còn cơ sở. Vì vậy, **tiền điều kiện là một phần của tính đúng**.

### 6.4. Các chiến lược giải bài thường gặp

- **Duyệt và tích lũy:** lọc, tính tổng, đếm, gom nhóm.
- **Chia để trị:** chia thành bài con rồi gộp lời giải, như merge sort.
- **Tham lam (greedy):** chọn bước tốt cục bộ; chỉ bảo đảm tối ưu toàn cục nếu có lập luận phù hợp.
- **Quy hoạch động:** lưu kết quả bài toán con chồng lặp để tái sử dụng.
- **Duyệt đồ thị:** DFS/BFS; với tìm đường trọng số cần chọn thuật toán theo điều kiện của cạnh.
- **Ngẫu nhiên hóa và xấp xỉ:** hữu ích khi phải cân bằng chi phí, xác suất và sai số.

Mục tiêu đầu tiên là giải thích **vì sao cách chọn dữ liệu và thuật toán phù hợp với bài toán**, thay vì học thuộc nhiều tên thuật toán.

## 7. Chương trình thực sự chạy trên máy như thế nào?

Mã nguồn thường được biên dịch, thông dịch, chạy qua máy ảo hoặc kết hợp nhiều cơ chế. Bộ xử lý **CPU** thực hiện chỉ thị; **RAM** giữ dữ liệu cần truy cập; **hệ điều hành** cung cấp tiến trình, tệp, socket và quản lý thiết bị.

~~~mermaid
flowchart LR
    A["Mã nguồn"] --> B["Compiler / runtime"]
    B --> C["Tiến trình"]
    C --> D["CPU và RAM"]
    C --> E["Dịch vụ hệ điều hành"]
    E --> F["Tệp và lưu trữ"]
    E --> G["Mạng và thiết bị"]
~~~

Sơ đồ là mô hình nhập môn: trình biên dịch tối ưu, bộ nhớ ảo, cache và máy ảo có thể thêm nhiều tầng.

### 7.1. CPU, RAM, cache và lưu trữ

- **CPU** chứa các tài nguyên như thanh ghi, bộ điều khiển và khối tính toán; nhiều lõi có thể xử lý song song trong điều kiện phù hợp.
- **RAM** chứa mã và dữ liệu khi tiến trình hoạt động; cache và tính cục bộ truy cập bộ nhớ ảnh hưởng lớn tới hiệu năng.
- **Lưu trữ bền vững** như SSD/HDD giữ dữ liệu qua lần khởi động lại thông thường; việc ghi an toàn vẫn phải xét bộ đệm, mất điện và lỗi thiết bị.
- **Bộ nhớ ảo** giúp hệ điều hành quản lý và bảo vệ không gian địa chỉ tiến trình; không có nghĩa bộ nhớ vô hạn.

Duyệt một mảng có các phần tử nằm gần nhau trong bộ nhớ có thể tận dụng cache tốt hơn việc đi qua nhiều đối tượng rời rạc, dù cùng O(n). Điều này giải thích vì sao **phân tích tiệm cận và đo đạc thực tế bổ sung cho nhau**.

### 7.2. Process, thread, concurrency và parallelism

**Process (tiến trình)** là môi trường thực thi có tài nguyên, không gian địa chỉ được quản lý. **Thread (luồng)** là dòng thực thi trong process; các thread trong cùng process thường chia sẻ bộ nhớ. **Concurrency (đồng thời)** nghĩa là nhiều tác vụ có tiến độ chồng lấp; **parallelism (song song)** nghĩa là chúng thực sự thực hiện cùng lúc trên các tài nguyên xử lý khác nhau.

Khi hai luồng cùng thay đổi dữ liệu chung mà thiếu phối hợp, **race condition** khiến kết quả tùy thứ tự thực thi. Khóa, thao tác nguyên tử, hàng đợi thông điệp hoặc dữ liệu bất biến có thể giúp kiểm soát; khóa dùng không đúng cũng có thể gây bế tắc. Một tác vụ chờ I/O mạng không nhất thiết chiếm CPU liên tục, vì hệ điều hành và runtime có thể cho tác vụ khác chạy.

## 8. Từ chương trình đến mạng và cơ sở dữ liệu

Yêu cầu tra cứu thư viện từ trình duyệt có thể đi theo luồng:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Trình duyệt
    participant S as Máy chủ
    participant D as Cơ sở dữ liệu
    U->>C: Nhập từ khóa
    C->>S: Yêu cầu HTTPS
    S->>D: Truy vấn có tham số
    D-->>S: Các bản ghi phù hợp
    S-->>C: Kết quả
    C-->>U: Hiển thị danh sách
~~~

Hệ thống thật có thể dùng thêm DNS, cân bằng tải, cache, xác thực và mã hóa; sơ đồ cố ý lược bớt để làm rõ nhiệm vụ mỗi thành phần.

### 8.1. Khái niệm mạng tối thiểu

- **IP** hỗ trợ địa chỉ và định tuyến gói; **DNS** phân giải tên miền thành thông tin phục vụ kết nối.
- **TCP** cung cấp luồng byte tin cậy, có thứ tự trong phạm vi kết nối; **UDP** cung cấp datagram với mô hình bảo đảm khác.
- **HTTP** mô tả yêu cầu và phản hồi ở tầng ứng dụng; **TLS** bảo vệ tính bí mật/toàn vẹn của kênh truyền và hỗ trợ xác thực đầu cuối.
- HTTP/1.1 và HTTP/2 thường chạy qua TCP; **HTTP/3 chạy trên QUIC/UDP**.
- Độ trễ, mất kết nối và **lỗi từng phần** tác động trực tiếp đến ứng dụng. Máy chủ có thể đã xử lý thành công nhưng phản hồi thất lạc trước khi đến người dùng.

Vì vậy, một yêu cầu **gửi một lần** không bảo đảm nghiệp vụ **thực hiện chính xác một lần**. Với thao tác mượn sách, thiết kế phải xét yêu cầu lặp, retry, ràng buộc dữ liệu, khóa định danh yêu cầu và tính **idempotent** khi phù hợp.

### 8.2. Cơ sở dữ liệu quan hệ và giao dịch

Cơ sở dữ liệu quan hệ tổ chức dữ liệu qua bảng, hàng, cột, khóa và các ràng buộc. Ví dụ SQL tương thích SQLite:

~~~sql
CREATE TABLE books (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('available', 'borrowed'))
);

SELECT code, title
FROM books
WHERE status = 'available'
ORDER BY title;
~~~

**UNIQUE** bảo vệ tính duy nhất của mã; **CHECK** giới hạn trạng thái. **Chỉ mục (index)** có thể tăng tốc một số truy vấn nhưng thêm chi phí lưu trữ và cập nhật; cần xem kiểu truy vấn, thống kê và kế hoạch thực thi.

**Giao dịch (transaction)** tổ chức các thao tác thành đơn vị có các bảo đảm ACID theo hệ quản trị và cấu hình. Khi mượn, đổi trạng thái sách và tạo bản ghi lượt mượn phải nhất quán; nếu thao tác thất bại cần rollback hoặc cơ chế xử lý tương ứng. Dưới truy cập đồng thời, mức cô lập, điều kiện cập nhật và ràng buộc quyết định liệu hai yêu cầu có thể cùng mượn một cuốn sách. Chỉ đọc trạng thái rồi cập nhật sau bằng hai bước tách rời là chưa đủ bảo đảm.

Không ghép trực tiếp chuỗi do người dùng nhập vào câu SQL. **Truy vấn có tham số** giúp tách dữ liệu khỏi cấu trúc câu lệnh. Ngoài ra còn cần quyền truy cập, sao lưu, khôi phục và giám sát.

### 8.3. An toàn thông tin là yêu cầu xuyên suốt

Dữ liệu từ biểu mẫu, API, mạng và tệp có thể sai hoặc bị cố ý thao túng. Cần kiểm tra dữ liệu đầu vào theo nghiệp vụ, phân quyền trên máy chủ, giới hạn quyền tài khoản, bảo vệ bí mật và mã hóa đường truyền. Không lưu mật khẩu dạng văn bản thuần; dùng thuật toán băm mật khẩu chuyên dụng với cấu hình phù hợp, ví dụ Argon2id, thay vì chỉ dùng một hàm băm tổng quát.

Độ tin cậy và riêng tư phải được xét xuyên qua mô hình dữ liệu, API, hệ điều hành và nghiệp vụ, không chỉ ở giao diện.

## 9. Công cụ và thói quen thực hành

Mục tiêu không phải học mọi công cụ cùng lúc mà là tự thực hiện được vòng **viết → chạy → kiểm tra → quan sát → sửa → giải thích**.

| Công cụ/kỹ năng | Việc nên tự làm được |
| --- | --- |
| Terminal, hệ thống tệp | Chạy chương trình, hiểu đường dẫn và thông báo lỗi |
| IDE hoặc trình soạn thảo | Đặt breakpoint, xem biến, tìm nơi gọi hàm |
| Git | Xem diff, tạo commit, đọc lịch sử và bảo quản thay đổi |
| Tài liệu kỹ thuật | Tìm đặc tả API, phân biệt ví dụ và bảo đảm chính thức |
| Kiểm thử | Ca thường, ca biên, ca lỗi; unit test và integration test |
| Gỡ lỗi | Tái hiện, khoanh vùng, quan sát trạng thái, kiểm chứng giả thuyết |
| Đo hiệu năng | Thiết kế dữ liệu thử phù hợp, đo nhiều lần, xác định nút thắt |
| Trình bày | Viết README về yêu cầu, cách chạy, giới hạn, quyết định thiết kế |

Quy trình gỡ lỗi hữu ích: **(1)** tái hiện lỗi với đầu vào nhỏ nhất; **(2)** ghi kết quả mong đợi và thực tế; **(3)** quan sát luồng điều khiển và dữ liệu để khoanh vùng; **(4)** sửa nguyên nhân và chạy lại kiểm thử liên quan. Lỗi “không tìm thấy sách” có thể đến từ chuẩn hóa Unicode, điều kiện lọc, dữ liệu thiếu, truy vấn SQL hay dịch vụ mạng; nên kiểm tra theo từng tầng.

## 10. Các hướng học chuyên sâu: đi từ câu hỏi đến lựa chọn

Những lĩnh vực sau **không phải các nhánh tách biệt tuyệt đối**. Một người xây hệ thống phân tán cũng cần thuật toán, cơ sở dữ liệu, mạng và bảo mật; một người làm AI vẫn cần lập trình, xử lý dữ liệu và kiểm thử. Bảng hướng dẫn tập trung vào câu hỏi, nền tảng bổ sung và một sản phẩm thử sức có thể quan sát được.

| Hướng học | Câu hỏi trọng tâm | Nên củng cố thêm | Dự án khởi đầu |
| --- | --- | --- | --- |
| Thuật toán và lý thuyết tính toán | Bài toán nào giải được, lời giải nào đúng và chi phí đến đâu? | Toán rời rạc, chứng minh, đồ thị, độ phức tạp | So sánh tìm đường trên nhiều loại đồ thị |
| Ngôn ngữ lập trình, trình biên dịch | Mã nguồn được phân tích, kiểm tra và chuyển thành hành vi thế nào? | Đệ quy, cây cú pháp, logic, hệ kiểu, kiến trúc máy | Bộ phân tích và trình thông dịch biểu thức nhỏ |
| Hệ điều hành và hệ thống | CPU, bộ nhớ, I/O, tiến trình, lỗi được quản lý ra sao? | C/C++, cấu trúc dữ liệu, kiến trúc máy, đồng thời | Mô phỏng lịch tác vụ và đo I/O |
| Mạng và hệ thống phân tán | Nhiều máy phối hợp khi có trễ, mất kết nối và lỗi từng phần thế nào? | OS, HTTP, TCP/IP, tính nhất quán, xác suất cơ bản | API có retry và kiểm soát yêu cầu lặp |
| Backend và cơ sở dữ liệu | Nghiệp vụ được lưu, truy vấn và cập nhật nhất quán thế nào? | SQL, giao dịch, cấu trúc dữ liệu, HTTP, kiểm thử | Dịch vụ quản lý thư viện có cơ sở dữ liệu |
| Kỹ nghệ dữ liệu | Thu thập, chuyển đổi và kiểm soát chất lượng dữ liệu quy mô lớn ra sao? | SQL, lập trình, thống kê, hệ thống | Pipeline nhập dữ liệu có kiểm tra |
| An toàn thông tin | Ranh giới tin cậy, lỗ hổng và cách phòng vệ ở đâu? | Hệ điều hành, mạng, lập trình, mật mã cơ bản | Ứng dụng có phân quyền và kiểm tra đầu vào |
| AI và học máy | Học quy luật từ dữ liệu, đánh giá sai số và khả năng khái quát ra sao? | Xác suất, thống kê, đại số tuyến tính, giải tích, Python | Mô hình phân loại với tập đánh giá riêng |
| Đồ họa, game và mô phỏng | Biểu diễn, biến đổi hình ảnh và chuyển động thế nào? | Hình học, ma trận, vector, thuật toán, hiệu năng | Mô phỏng chuyển động 2D |
| Tương tác người–máy (HCI) | Giao diện có dễ sử dụng, dễ tiếp cận và hiệu quả không? | Lập trình giao diện, nghiên cứu người dùng, thống kê | Prototype tìm sách kèm đánh giá người dùng |
| Hệ thống nhúng và robot | Chương trình hoạt động với giới hạn thời gian và tài nguyên ra sao? | Kiến trúc máy, C/C++, điện tử, đồng thời | Bộ đọc cảm biến có xử lý lỗi |

### 10.1. Chọn hướng theo câu hỏi mình thích

- Nếu thường hỏi **“vì sao thuật toán này đúng và có thể nhanh hơn không?”**, hãy đi sâu vào chứng minh, toán rời rạc, thuật toán và lý thuyết tính toán.
- Nếu thích **“tại sao chương trình chậm hoặc hỏng khi tải lớn?”**, hãy học OS, bộ nhớ, mạng, hiệu năng và hệ thống phân tán.
- Nếu thích **“làm sao lưu và xử lý nghiệp vụ tin cậy?”**, hãy phát triển năng lực backend, thiết kế dữ liệu và giao dịch.
- Nếu thích **“dữ liệu có thể hỗ trợ dự đoán điều gì?”**, hãy học xác suất, thống kê, đại số tuyến tính, đánh giá mô hình và AI.
- Nếu thích **“người dùng thực sự tương tác với sản phẩm thế nào?”**, hãy thử HCI, thiết kế giao diện, khả năng tiếp cận.
- Nếu thích **“phần mềm điều khiển thiết bị vật lý ra sao?”**, hãy theo hệ thống nhúng, robot và mô phỏng.

Không cần quyết định một lĩnh vực cho cả sự nghiệp ngay khi mới bắt đầu. Hãy thử **một dự án nhỏ** và tự đánh giá: mình có hứng thú với kiểu vấn đề, công cụ, bằng chứng và cách suy nghĩ đặc trưng của lĩnh vực đó không?

### 10.2. Chuẩn bị kiến thức theo mối quan hệ phụ thuộc

Một lộ trình hợp lý là học các phần **đúng mức cần thiết** trước khi chuyển tiếp. Ví dụ: trước khi học xử lý giao dịch đồng thời, nên hiểu điều kiện logic, trạng thái, SQL và tiến trình; trước khi học mạng phân tán, nên hiểu HTTP, độ trễ và lỗi mạng; trước khi đánh giá mô hình AI, nên nắm phân chia dữ liệu và thống kê.

Một ví dụ đồ thị tiên quyết giản lược:

~~~mermaid
flowchart LR
    A["Logic và lập trình"] --> B["Thuật toán và cấu trúc dữ liệu"]
    A --> C["Hệ điều hành và bộ nhớ"]
    B --> D["Cơ sở dữ liệu"]
    C --> E["Mạng"]
    D --> F["Backend và giao dịch"]
    E --> F
    E --> G["Hệ thống phân tán"]
    F --> G
    B --> H["Thống kê và xử lý dữ liệu"]
    H --> I["AI / học máy"]
~~~

Sơ đồ không thay thế chương trình đào tạo chính thức: nhiều môn có thể học song song hoặc thông qua ví dụ thực hành. Điểm quan trọng là **biết phần nào mình đang giả định đã hiểu** khi chuyển sang chủ đề khó.

## 11. Lộ trình thực hành theo năng lực

Bảng dưới đưa ra **sáu giai đoạn**, có thể tham khảo cho khoảng 12 tuần học đều. Đây chỉ là một lịch mẫu; thời gian thực tế tùy năng lực khởi đầu, mức độ phức tạp và số giờ thực hành. Tiêu chí chuyển giai đoạn là **sản phẩm có thể tự giải thích và kiểm tra**, không phải số ngày đã học.

| Giai đoạn | Trọng tâm | Bằng chứng đã nắm |
| --- | --- | --- |
| 1. Tuần 1–2 | Tư duy tính toán, biến, hàm, vòng lặp, terminal, Git | Chương trình dòng lệnh có hợp đồng đầu vào/ra |
| 2. Tuần 3–4 | Bit, Unicode, kiểu dữ liệu, logic, tập hợp, kiểm thử | Bộ xử lý dữ liệu có ca thường và ca biên |
| 3. Tuần 5–6 | Cấu trúc dữ liệu, tìm kiếm, sắp xếp, Big-O, bất biến | Hai cách giải cùng bài toán, phân tích đánh đổi |
| 4. Tuần 7–8 | Tiến trình, bộ nhớ, tệp, HTTP, SQL cơ bản | Ứng dụng dùng lưu trữ bền vững |
| 5. Tuần 9–10 | Tích hợp, API, lỗi, phân quyền, kiểm thử tích hợp | Dự án nhỏ có bộ kiểm thử và tài liệu cách chạy |
| 6. Tuần 11–12 | Khám phá một hướng chuyên sâu và học thêm tiên quyết | Bản mở rộng có giải thích quyết định thiết kế |

### 11.1. Dự án xuyên suốt: thư viện mini

Giữ một bài toán xuyên suốt nhiều giai đoạn giúp người học thấy các lớp kiến thức tác động đến nhau.

**Phiên bản 1 — trong bộ nhớ.** Quản lý danh sách sách, thêm sách, tra cứu mã, liệt kê sách còn có thể mượn. Định nghĩa mã không trùng. Viết kiểm thử cho danh sách rỗng, mã lặp, mã không tồn tại và tên có dấu.

**Phiên bản 2 — cấu trúc dữ liệu và đo lường.** So sánh tìm kiếm tuyến tính trong list với tra cứu dictionary theo mã. Tạo dữ liệu ở nhiều kích thước, đo trong cùng môi trường và lý giải sự khác biệt giữa số đo với phân tích Big-O.

**Phiên bản 3 — lưu trữ bền vững.** Chuyển sang SQLite hoặc hệ quản trị quan hệ phù hợp. Dùng khóa duy nhất, bảng lượt mượn, giao dịch và ràng buộc nghiệp vụ. Phân tích tình huống hai yêu cầu muốn mượn cùng sách.

**Phiên bản 4 — dịch vụ mạng.** Tạo API tra cứu, mượn và trả. Xử lý dữ liệu đầu vào không hợp lệ, quyền truy cập, mã trạng thái HTTP, cơ sở dữ liệu không khả dụng và phản hồi thất lạc. Thử gửi lặp yêu cầu để hiểu idempotency.

**Phiên bản 5 — khám phá chuyên ngành.** Chọn đúng một nhiệm vụ: cải thiện tìm kiếm, đo tải, phân tích lịch sử mượn, kiểm tra mô hình đe dọa hoặc thử nghiệm một giao diện dễ sử dụng hơn.

Ví dụ **tiêu chí chấp nhận** cho thao tác mượn: nếu sách tồn tại và còn available, một yêu cầu hợp lệ tạo lượt mượn và chuyển trạng thái; nếu đã borrowed, yêu cầu không được tạo lượt mượn mới; nếu lưu lỗi, hệ thống không công bố thành công khi dữ liệu chưa nhất quán. Bảo đảm các điều kiện này dưới truy cập đồng thời cần thiết kế giao dịch, ràng buộc và điều kiện cập nhật phù hợp, không chỉ kiểm tra bằng câu lệnh if.

### 11.2. Vòng học để biến kiến thức thành năng lực

1. **Đặt câu hỏi:** dùng dictionary có tìm mã sách nhanh hơn list không, và dưới điều kiện nào?
2. **Dự đoán:** nêu giả thuyết về thời gian, bộ nhớ và dữ liệu.
3. **Thực hiện:** viết hai lời giải trên dữ liệu nhỏ có thể kiểm tra bằng tay.
4. **Kiểm chứng:** thử ca biên, kiểm thử tính đúng, rồi đo hiệu năng có kiểm soát nếu cần.
5. **Giải thích:** ghi lại giả định, kết quả, giới hạn, tình huống một phương án tốt hơn.

Vòng này giúp chuyển từ **biết thuật ngữ** sang **giải thích và bảo vệ lựa chọn kỹ thuật bằng lý do**.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Biết nhiều ngôn ngữ nghĩa là giỏi khoa học máy tính.” | Cốt lõi là mô hình hóa, logic, thuật toán, dữ liệu và cách hệ thống hoạt động. |
| “Big-O thấp hơn thì luôn chạy nhanh hơn.” | Big-O nói về tăng trưởng tiệm cận dưới giả định; hằng số, kích thước n, cache và I/O vẫn quan trọng. |
| “Chạy đúng vài ví dụ là chứng minh thuật toán đúng.” | Kiểm thử hữu hạn giúp phát hiện lỗi; chứng minh đòi hỏi lập luận về mọi đầu vào hợp lệ. |
| “Một ký tự luôn chiếm một byte.” | UTF-8 dùng độ dài biến thiên; ký tự hiển thị và điểm mã cũng không luôn tương ứng một–một. |
| “Phép tính số thực luôn chính xác.” | Nhiều giá trị thập phân chỉ biểu diễn gần đúng trong số dấu phẩy động nhị phân. |
| “Dùng cơ sở dữ liệu là tự động tránh mọi lỗi cạnh tranh.” | Cần thiết kế giao dịch, mức cô lập và ràng buộc phù hợp. |
| “Gửi một yêu cầu mạng là nghiệp vụ chắc chắn diễn ra đúng một lần.” | Mạng có thể thất lạc phản hồi; ứng dụng cần xử lý retry và yêu cầu trùng. |
| “Lập trình ứng dụng không cần học hệ điều hành, mạng.” | Lỗi, độ trễ, bảo mật và hiệu năng thường phát sinh ở ranh giới giữa các tầng. |
| “Phải học hết toán nâng cao trước khi viết chương trình.” | Học toán nền tảng phục vụ vấn đề đang giải, rồi đào sâu theo hướng lựa chọn. |

## 13. Câu hỏi tự kiểm tra và đáp án định hướng

**1. Vì sao dãy bit 01000001 chưa thể khẳng định là chữ A?**  
Vì phải có quy ước diễn giải: theo ASCII/UTF-8 nó tương ứng chữ Latin A, nhưng cũng có thể là số 65 hoặc một phần dữ liệu khác.

**2. Tìm kiếm nhị phân nhanh do đâu và khi nào sai?**  
Nó loại khoảng một nửa miền mỗi bước nên O(log n); có thể sai nếu dữ liệu chưa sắp đúng hoặc quan hệ so sánh không nhất quán.

**3. Viết một bất biến cho unique_in_order.**  
Sau k vòng lặp, result chứa các mã phân biệt trong k phần tử đầu theo thứ tự lần đầu xuất hiện; seen chứa cùng tập mã.

**4. Vì sao O(n) vẫn có thể chậm khi xử lý hàng triệu bản ghi?**  
Phải kiểm tra nút thắt thực: CPU, cache, cấp phát bộ nhớ, I/O, truy vấn và mạng. Big-O không phản ánh toàn bộ hằng số và đặc điểm hệ thống.

**5. Hai người cùng mượn một cuốn sách: vì sao đọc trạng thái rồi ghi có thể sai?**  
Cả hai yêu cầu có thể cùng đọc trạng thái cũ trước khi một yêu cầu cập nhật; cần giao dịch, cập nhật có điều kiện hoặc cơ chế phối hợp phù hợp.

**6. Muốn theo AI, cần giữ nền tảng nào và bổ sung gì?**  
Vẫn cần lập trình, dữ liệu, thuật toán, cấu trúc dữ liệu và kiểm thử; bổ sung xác suất, thống kê, đại số tuyến tính, giải tích và đánh giá mô hình.

**7. Thế nào là đồng thời nhưng chưa chắc song song?**  
Một chương trình bất đồng bộ có thể luân phiên xử lý nhiều yêu cầu trong lúc chờ I/O; song song đòi hỏi những công việc thực sự thực hiện cùng thời điểm trên tài nguyên xử lý khác nhau.

**Bài tập tổng hợp:** Chọn một hệ thống quen thuộc như đăng ký môn học, đặt vé hoặc quản lý chi tiêu. Vẽ đường đi của một thao tác từ đầu vào qua thuật toán đến lưu trữ. Nêu một bất biến nghiệp vụ, hai trường hợp biên, một cấu trúc dữ liệu, một điểm có thể lỗi khi giao tiếp mạng và một hướng chuyên sâu giúp cải thiện hệ thống. Nếu giải thích được những mối nối đó, bạn đã đạt mục tiêu quan trọng nhất của bài học.

## 14. Kết nối nền tảng với con đường học sâu

Một nền tảng khoa học máy tính vững không đo bằng số thuật ngữ ghi nhớ mà bằng khả năng **diễn đạt chính xác vấn đề, chọn biểu diễn phù hợp, xây thuật toán đúng, đánh giá chi phí và giải thích giải pháp vận hành trên hệ thống thật**. Tư duy tính toán, logic, dữ liệu và độ phức tạp là ngôn ngữ chung của nhiều chuyên ngành; hệ điều hành, mạng và cơ sở dữ liệu cho thấy những ý tưởng ấy phải đối mặt với bộ nhớ hữu hạn, lỗi và truy cập đồng thời thế nào.

Khi có thể giải thích một bài toán từ yêu cầu đến chương trình và các tầng vận hành bên dưới, người học có cơ sở để chọn chuyên sâu dựa trên **câu hỏi muốn trả lời** và **sản phẩm muốn xây**, đồng thời đủ năng lực học công nghệ mới khi bối cảnh thay đổi.
