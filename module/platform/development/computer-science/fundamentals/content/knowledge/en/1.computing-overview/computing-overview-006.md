# Các hướng ứng dụng: xử lý dữ liệu, đồ họa, trí tuệ nhân tạo và hệ nhúng

Khoa học máy tính không chỉ là học một ngôn ngữ lập trình. Từ cùng những nền tảng như **biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp**, người ta xây dựng được hệ thống phân tích dữ liệu, phần mềm đồ họa, ứng dụng trí tuệ nhân tạo (AI) và thiết bị nhúng. Bốn hướng này khác nhau về loại đầu vào, kết quả mong đợi và giới hạn vận hành, nhưng đều phải trả lời những câu hỏi chung: **Dữ liệu được mã hóa như thế nào? Chương trình biến đổi dữ liệu ra sao? Kết quả đúng đến mức nào? Cần bao nhiêu thời gian, bộ nhớ và năng lượng?**

Bài học thuộc chương **Tổng quan ngành** của nền tảng **COMPUTER_SCIENCE_FUNDAMENTALS**, nhằm xây dựng bức tranh tổng thể trước khi đi sâu vào lập trình, thuật toán, hệ điều hành, mạng máy tính và cơ sở dữ liệu.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt mục tiêu, dữ liệu đầu vào/đầu ra và sản phẩm tiêu biểu của bốn hướng ứng dụng.
2. Giải thích vai trò của biểu diễn dữ liệu, thuật toán, cấu trúc dữ liệu và độ phức tạp trong từng hướng.
3. Đọc và phân tích các ví dụ đơn giản về xử lý dữ liệu, biểu diễn điểm ảnh, phân loại bằng AI và điều khiển thiết bị nhúng.
4. Nhận ra những ràng buộc thực tế như độ trễ, thông lượng, bộ nhớ, mức tiêu thụ điện, độ chính xác và tính an toàn.
5. Mô tả cách hệ điều hành, mạng và cơ sở dữ liệu kết nối các thành phần thành một ứng dụng hoàn chỉnh.

## 2. Một nền tảng, bốn hướng ứng dụng

| Hướng ứng dụng | Dữ liệu thường gặp | Kết quả chính | Câu hỏi kỹ thuật tiêu biểu |
| --- | --- | --- | --- |
| **Xử lý dữ liệu** | Bản ghi giao dịch, nhật ký, số đo cảm biến, văn bản | Dữ liệu đã làm sạch, báo cáo, chỉ số, truy vấn | Làm sao xử lý hàng triệu bản ghi mà vẫn đúng và tiết kiệm tài nguyên? |
| **Đồ họa máy tính** | Điểm, đường, lưới tam giác, ảnh, màu, ánh sáng | Hình ảnh 2D/3D, hoạt ảnh, giao diện | Làm sao biến mô hình số thành các điểm ảnh được hiển thị kịp thời? |
| **Trí tuệ nhân tạo** | Ví dụ đã gắn nhãn, ảnh, âm thanh, chuỗi số liệu, văn bản | Dự đoán, phân loại, gợi ý, sinh nội dung | Làm sao học quy luật từ dữ liệu và kiểm chứng khả năng tổng quát hóa? |
| **Hệ nhúng** | Tín hiệu cảm biến, trạng thái công tắc, gói tin | Lệnh điều khiển, số đo, phản hồi vật lý | Làm sao phản ứng ổn định với tài nguyên ít và thời hạn thời gian cụ thể? |

Bốn hướng **không loại trừ nhau**. Một hệ thống giám sát nhà máy có thể thu thập số đo từ vi điều khiển, xử lý và lưu chúng trong cơ sở dữ liệu, hiển thị biểu đồ rồi dùng AI phát hiện dấu hiệu bất thường.

### 2.1. Các khái niệm nền tảng xuất hiện ở cả bốn hướng

- **Biểu diễn thông tin:** Máy tính lưu mọi thứ dưới dạng bit. Số đo có thể là số nguyên hoặc số thực; chữ là chuỗi ký tự được mã hóa; ảnh là ma trận điểm ảnh; mô hình 3D là tập tọa độ và thuộc tính; mô hình AI có thể gồm các tham số số.
- **Thuật toán và logic:** Mỗi chương trình tuân theo một chuỗi bước và các điều kiện. Lọc dữ liệu, tô màu một vùng ảnh, tìm điểm dữ liệu gần nhất hay bật quạt theo ngưỡng đều là thuật toán.
- **Cấu trúc dữ liệu:** Mảng phù hợp với dãy điểm ảnh hoặc số đo; bảng băm giúp tra cứu nhanh theo mã thiết bị; hàng đợi đệm các sự kiện; đồ thị mô tả mạng kết nối hoặc quan hệ giữa các đối tượng.
- **Độ phức tạp:** Một thuật toán đúng nhưng tiêu tốn quá nhiều thời gian hoặc bộ nhớ vẫn có thể không dùng được trong thực tế. Ký hiệu **O(n)** mô tả tốc độ tăng chi phí khi quy mô đầu vào tăng, chứ không trực tiếp cho biết chương trình chạy bao nhiêu mili giây.
- **Các lớp hệ thống:** Hệ điều hành quản lý tiến trình, bộ nhớ và thiết bị; mạng chuyển dữ liệu giữa máy; cơ sở dữ liệu lưu trữ và cung cấp truy vấn. Chương trình phải phối hợp được với các lớp này để hoạt động ngoài ví dụ trong sách.

## 3. Hướng thứ nhất: xử lý dữ liệu

### 3.1. Xử lý dữ liệu giải quyết vấn đề gì?

Dữ liệu thô thường lộn xộn: có bản ghi trùng, trường bị thiếu, đơn vị đo không thống nhất hoặc sự kiện đến không đúng thứ tự. **Xử lý dữ liệu** biến những đầu vào như vậy thành thông tin đáng tin cậy để tìm kiếm, tổng hợp và ra quyết định.

Ví dụ, một cửa hàng muốn biết doanh thu theo ngày; một bệnh viện cần thống kê số lượt khám; một ứng dụng cần phát hiện lỗi từ nhật ký hệ thống. Những tác vụ này có chung quy trình:

1. **Thu thập (ingest):** Nhận dữ liệu từ tệp, biểu mẫu, cơ sở dữ liệu, API hoặc luồng sự kiện.
2. **Kiểm tra và làm sạch:** Xác thực kiểu dữ liệu, đơn vị, miền giá trị; xử lý giá trị thiếu và bản ghi trùng theo quy tắc đã định.
3. **Biến đổi:** Chuẩn hóa định dạng, tính trường mới, nối các nguồn dữ liệu, lọc và nhóm bản ghi.
4. **Lưu trữ và truy vấn:** Chọn cấu trúc lưu phù hợp để tìm kiếm, tổng hợp và cập nhật.
5. **Sử dụng kết quả:** Tạo báo cáo, bảng điều khiển, cảnh báo hoặc dữ liệu đầu vào cho mô hình AI.

Dữ liệu có thể được xử lý theo **lô (batch)**, chẳng hạn tạo báo cáo cuối ngày, hoặc theo **luồng (stream)** khi cần phản ứng gần thời gian thực. Xử lý theo luồng đòi hỏi thêm cách đối phó với sự kiện đến muộn, gửi lặp và mất kết nối.

### 3.2. Ví dụ: đọc từng số đo thay vì giữ toàn bộ trong bộ nhớ

Giả sử thiết bị gửi một chuỗi nhiệt độ theo độ C; một số mẫu bị thiếu hoặc không phải số hữu hạn. Ta cần đếm mẫu hợp lệ, tính trung bình và tìm giá trị lớn nhất.

~~~python
from math import isfinite

def thong_ke_nhiet_do(cac_mau):
    so_mau = 0
    tong = 0.0
    lon_nhat = None

    for gia_tri in cac_mau:
        if (isinstance(gia_tri, bool)
                or not isinstance(gia_tri, (int, float))
                or not isfinite(gia_tri)):
            continue

        so_mau += 1
        tong += gia_tri
        if lon_nhat is None or gia_tri > lon_nhat:
            lon_nhat = gia_tri

    return {
        "so_mau_hop_le": so_mau,
        "trung_binh_c": tong / so_mau if so_mau else None,
        "lon_nhat_c": lon_nhat,
    }

mau = [24.5, None, 25.0, float("nan"), 26.5]
print(thong_ke_nhiet_do(mau))
# {'so_mau_hop_le': 3, 'trung_binh_c': 25.333333333333332,
#  'lon_nhat_c': 26.5}
~~~

Chương trình duyệt từng giá trị đúng một lần: với **n** mẫu, thời gian là **O(n)**; phần bộ nhớ dùng thêm để tính thống kê là **O(1)**. Đầu vào có thể là một bộ phát sinh giá trị đọc từ tệp hoặc mạng, nên không nhất thiết phải nạp tất cả mẫu vào RAM. Với bài toán nhóm theo **k** thiết bị, bảng băm lưu tổng và số mẫu của mỗi thiết bị thường cần thêm **O(k)** bộ nhớ.

Ví dụ này minh họa **xử lý theo quy tắc xác định trước**, chưa phải AI: ta tự chỉ định giá trị nào hợp lệ và công thức tính kết quả.

### 3.3. Lựa chọn cấu trúc dữ liệu và cơ sở dữ liệu

Giả sử cần tìm bản ghi theo mã thiết bị:

- Duyệt tuyến tính một danh sách **n** phần tử thường tốn **O(n)**.
- Tra cứu bảng băm theo khóa thường tốn **O(1) trung bình**, nhưng có chi phí bộ nhớ và khả năng va chạm khóa.
- Trong cơ sở dữ liệu, **chỉ mục (index)** giúp tăng tốc nhiều truy vấn, đổi lại tốn dung lượng và công sức duy trì khi ghi dữ liệu.
- Nếu cần sắp xếp toàn bộ **n** bản ghi, nhiều thuật toán sắp xếp so sánh hiệu quả có độ phức tạp **O(n log n)**.

Không phải dữ liệu nào cũng nên lưu trong một bảng quan hệ duy nhất. Cần dựa trên cấu trúc bản ghi, kiểu truy vấn, tần suất ghi, yêu cầu nhất quán và lượng dữ liệu. Ngoài thuật toán, hệ thống còn phải giải quyết quyền truy cập, sao lưu, khôi phục và vòng đời dữ liệu.

### 3.4. Các lỗi thường làm sai kết quả

- **Sai đơn vị:** Cộng trực tiếp nhiệt độ °C với °F cho ra kết quả vô nghĩa.
- **Lặp sự kiện:** Một gói tin được gửi lại có thể khiến hệ thống cộng doanh thu hai lần nếu không có mã sự kiện để chống trùng.
- **Sai thời gian:** Giờ địa phương và UTC bị trộn có thể tạo báo cáo sai ngày; thứ tự nhận không luôn bằng thứ tự sự kiện phát sinh.
- **Sai phạm vi thống kê:** Trung bình của những giá trị trung bình theo nhóm thường không bằng trung bình toàn bộ dữ liệu nếu kích thước nhóm khác nhau.
- **Thiếu kiểm soát quyền:** Dữ liệu cá nhân hoặc dữ liệu vận hành nhạy cảm cần giới hạn người và dịch vụ được truy cập.

**Điểm cốt lõi:** Dữ liệu có ích khi người xây dựng hiểu cả thuật toán biến đổi lẫn ý nghĩa của bản ghi.

## 4. Hướng thứ hai: đồ họa máy tính

### 4.1. Máy tính tạo hình ảnh bằng cách nào?

Trong đồ họa, chương trình biến một **mô tả cảnh** thành ảnh mà màn hình có thể hiển thị. Đối tượng có thể là hình 2D, mô hình 3D, chữ, ánh sáng hoặc thành phần giao diện.

Hai cách mô tả phổ biến:

- **Đồ họa vector:** Lưu điểm, đoạn thẳng, đường cong và hình học. Có thể thay đổi kích thước mà vẫn tính lại đường nét mịn; thường dùng trong biểu tượng, bản vẽ và chữ.
- **Đồ họa raster:** Lưu ảnh thành lưới điểm ảnh (**pixel**). Ảnh chụp và bộ đệm khung hình thuộc dạng này; phóng lớn quá mức có thể làm lộ từng điểm ảnh.

Một điểm ảnh có thể lưu các kênh màu đỏ, xanh lá, xanh dương (**RGB**). Nếu dùng 8 bit cho mỗi kênh, ảnh **1920 × 1080** có khoảng **2,07 triệu pixel**; riêng ba kênh màu cần **1920 × 1080 × 3 = 6.220.800 byte**, tức khoảng **6,22 MB** (hay **5,93 MiB**), chưa kể bộ nhớ cho alpha, chiều sâu, nhiều bộ đệm và cấu trúc phụ trợ.

### 4.2. Từ tọa độ đến điểm ảnh

Với đồ họa 2D, ta xác định tọa độ của điểm, chuyển tọa độ sang vị trí trong ảnh, sau đó tô pixel thích hợp. Cần hiểu rõ **gốc tọa độ**: hệ tọa độ toán học thường đặt trục y tăng lên trên, còn mảng ảnh thường được lưu từ hàng trên cùng xuống dưới.

Ví dụ sau biểu diễn ba điểm trên một lưới ký tự. Nó là phiên bản tối giản của thao tác raster hóa:

~~~python
rong, cao = 12, 6
khung = [["."] * rong for _ in range(cao)]
cac_diem = [(1, 1), (3, 4), (8, 2)]

for x, y in cac_diem:
    if 0 <= x < rong and 0 <= y < cao:
        khung[cao - 1 - y][x] = "*"

for hang in khung:
    print("".join(hang))
~~~

Biểu thức **cao − 1 − y** đổi tọa độ y hướng lên thành chỉ số hàng hướng xuống. Việc tạo mảng lưới chiếm **O(W × H)** thời gian và bộ nhớ với chiều rộng **W**, chiều cao **H**; đặt **p** điểm vào mảng tốn thêm **O(p)** thời gian. Trong ứng dụng thật, thuật toán vẽ đoạn thẳng, tô tam giác và cắt hình sẽ xử lý nhiều điểm ảnh hơn.

### 4.3. Đồ họa 3D và GPU

Một quy trình dựng hình 3D điển hình gồm:

1. **Mô hình hóa:** Biểu diễn vật thể bằng đỉnh, cạnh, tam giác, vật liệu.
2. **Biến đổi tọa độ:** Dịch chuyển, xoay, co giãn vật thể; xác định vị trí máy ảnh.
3. **Phép chiếu:** Biến vị trí trong không gian 3D thành vị trí trên mặt phẳng 2D.
4. **Raster hóa:** Xác định những pixel được các tam giác bao phủ.
5. **Tô bóng và kiểm tra độ sâu:** Tính màu dựa trên vật liệu, ánh sáng và phần bị che khuất.
6. **Hiển thị:** Ghi kết quả vào bộ đệm khung hình để đưa lên màn hình.

**GPU** phù hợp với nhiều phép tính song song trên đỉnh và pixel; **CPU** thường phối hợp điều khiển chương trình, chuẩn bị dữ liệu và thực hiện các tác vụ khác. GPU không tự động làm mọi thuật toán nhanh hơn: hiệu quả còn phụ thuộc việc chia nhỏ công việc, cách truy cập bộ nhớ và chi phí truyền dữ liệu.

Nếu muốn hiển thị **60 khung hình/giây**, thời gian trung bình dành cho mỗi khung chỉ khoảng **16,7 ms**. Đây là ngân sách cho toàn bộ công việc tạo khung hình, không riêng một phép vẽ. Trễ một vài khung có thể tạo cảm giác giật ngay cả khi hình ảnh cuối cùng vẫn đúng.

### 4.4. Đồ họa hiện diện ở đâu?

Ngoài trò chơi và phim hoạt hình, đồ họa còn hỗ trợ trực quan hóa dữ liệu, bản đồ, mô phỏng khoa học, công cụ thiết kế, giao diện y tế và thực tế ảo. Một biểu đồ dữ liệu được vẽ ra là giao điểm giữa **xử lý dữ liệu** và **đồ họa**: phép tổng hợp phải đúng, còn thang đo và cách trình bày không được gây hiểu lầm.

## 5. Hướng thứ ba: trí tuệ nhân tạo

### 5.1. Từ quy tắc do người viết đến mô hình học từ dữ liệu

Trong nhiều chương trình thông thường, người lập trình định nghĩa trực tiếp quy tắc: nếu nhiệt độ vượt ngưỡng, phát cảnh báo. Trong **học máy (machine learning)**, chương trình xây dựng hoặc điều chỉnh một mô hình dựa trên ví dụ, rồi dùng mô hình đó để suy ra kết quả cho dữ liệu mới.

Một số loại bài toán:

- **Phân loại:** Xác định email là thư rác hay thư thường; dự đoán một thiết bị có dấu hiệu bất thường hay không.
- **Hồi quy:** Ước lượng một đại lượng liên tục, ví dụ nhu cầu điện năng trong giờ tiếp theo.
- **Phân cụm:** Nhóm các đối tượng có đặc điểm giống nhau khi chưa có nhãn sẵn.
- **Xử lý ngôn ngữ, thị giác và sinh nội dung:** Phân tích văn bản, phát hiện vật thể trong ảnh, tạo câu trả lời hoặc hình ảnh.

AI là phạm vi rộng hơn học máy; không phải mọi hệ thống AI đều phải sử dụng mạng nơ-ron, và không phải mọi vấn đề đều cần AI. Một phép so sánh ngưỡng đơn giản có thể đáng tin cậy và dễ kiểm chứng hơn mô hình phức tạp khi yêu cầu đủ rõ.

### 5.2. Quy trình xây dựng mô hình

1. **Xác định bài toán và nhãn:** Cần dự đoán điều gì? Có thể đo lường đúng/sai ra sao?
2. **Thu thập và chuẩn bị dữ liệu:** Làm sạch, xử lý thiếu, chọn đặc trưng (feature) và chuẩn hóa nếu cần.
3. **Chia tập dữ liệu:** Dùng tập huấn luyện để xây dựng mô hình; tập xác thực để chọn cấu hình; tập kiểm thử độc lập để đánh giá cuối cùng.
4. **Huấn luyện hoặc khớp mô hình:** Tìm quy luật hoặc tham số từ dữ liệu huấn luyện.
5. **Đánh giá:** Chọn thước đo phù hợp với rủi ro của bài toán và so sánh với cách làm đơn giản.
6. **Triển khai và giám sát:** Chạy suy luận (**inference**) trên dữ liệu mới; theo dõi hiệu suất, thay đổi phân phối dữ liệu và lỗi thực tế.

Chia dữ liệu **theo thời gian** có thể cần thiết cho bài toán dự báo chuỗi thời gian. Nếu các mẫu gần như trùng nhau từ cùng một thiết bị xuất hiện ở cả tập huấn luyện và tập kiểm thử, kết quả đánh giá có thể quá lạc quan do **rò rỉ dữ liệu (data leakage)**.

### 5.3. Ví dụ: bộ phân loại láng giềng gần nhất

Giả sử mỗi thiết bị được biểu diễn bằng hai đặc trưng đã đưa về cùng miền tỷ lệ từ 0 đến 1: nhiệt độ chuẩn hóa và độ rung chuẩn hóa. Thuật toán **1-nearest neighbor (1-NN)** gán nhãn của ví dụ huấn luyện gần nhất cho mẫu mới.

~~~python
# Mỗi mẫu: ((nhiệt độ chuẩn hóa, độ rung chuẩn hóa), nhãn)
du_lieu_mau = [
    ((0.24, 0.30), "binh_thuong"),
    ((0.29, 0.34), "binh_thuong"),
    ((0.72, 0.84), "can_kiem_tra"),
    ((0.76, 0.80), "can_kiem_tra"),
]

def phan_loai(mau_moi):
    gan_nhat = min(
        du_lieu_mau,
        key=lambda item: sum(
            (a - b) ** 2 for a, b in zip(mau_moi, item[0])
        ),
    )
    return gan_nhat[1]

print(phan_loai((0.74, 0.82)))  # can_kiem_tra
~~~

Hàm so sánh **bình phương khoảng cách Euclid**; không cần lấy căn bậc hai vì thứ tự khoảng cách không đổi. Với **n** mẫu huấn luyện, mỗi mẫu có **d** đặc trưng, một lần dự đoán bằng cách duyệt tất cả mẫu cần khoảng **O(n × d)** thời gian. Lưu các mẫu cần khoảng **O(n × d)** bộ nhớ. Ví dụ chỉ nhằm giải thích cơ chế; bốn mẫu tự tạo **không chứng minh** mô hình có khả năng phát hiện hỏng hóc ngoài thực tế.

Khoảng cách phụ thuộc mạnh vào thang đo của đặc trưng. Vì thế cần tính các tham số chuẩn hóa **chỉ từ dữ liệu huấn luyện**, rồi áp dụng nhất quán cho tập kiểm thử và dữ liệu mới. Trong ứng dụng lớn, người ta cân nhắc mô hình khác hoặc cấu trúc lập chỉ mục để tối ưu tốc độ dự đoán.

### 5.4. Đánh giá AI: nhìn xa hơn tỷ lệ đúng

Với bài toán phát hiện sự cố, có bốn trường hợp:

| Thực tế | Dự đoán | Tên gọi |
| --- | --- | --- |
| Có sự cố | Có sự cố | Dương tính đúng (**TP**) |
| Bình thường | Có sự cố | Dương tính giả (**FP**) |
| Có sự cố | Bình thường | Âm tính giả (**FN**) |
| Bình thường | Bình thường | Âm tính đúng (**TN**) |

**Precision = TP / (TP + FP)** trả lời: trong những cảnh báo được phát ra, tỷ lệ cảnh báo đúng là bao nhiêu? **Recall = TP / (TP + FN)** trả lời: trong những sự cố thật, hệ thống tìm ra được bao nhiêu? Nếu mẫu dương tính hiếm, chỉ số **accuracy** (tổng dự đoán đúng chia tổng số dự đoán) có thể cao nhưng che giấu việc bỏ sót phần lớn sự cố. Khi mẫu số bằng 0, chỉ số tương ứng cần được quy ước cách xử lý; không thể tự coi là 100%.

Đánh giá AI còn bao gồm độ trễ khi suy luận, bộ nhớ, chi phí tính toán, độ ổn định trước dữ liệu thay đổi, khả năng giải thích và tác động của dự đoán sai. Với dữ liệu nhạy cảm, phải kiểm soát quyền truy cập, thời gian lưu và cách sử dụng dữ liệu.

## 6. Hướng thứ tư: hệ nhúng

### 6.1. Phần mềm tác động lên thế giới vật lý

**Hệ nhúng (embedded system)** là hệ thống tính toán được thiết kế để thực hiện chức năng cụ thể trong một thiết bị hoặc máy lớn hơn. Ví dụ: bộ điều khiển quạt, đồng hồ thông minh, cảm biến môi trường, thiết bị y tế, bộ điều khiển động cơ, thiết bị mạng và điện tử trên xe.

Thành phần thường gặp gồm:

- **Bộ xử lý/vi điều khiển:** Chạy chương trình điều khiển, thường tích hợp bộ nhớ và chân giao tiếp.
- **Cảm biến:** Đo nhiệt độ, ánh sáng, áp suất, gia tốc hoặc trạng thái vật lý.
- **Bộ chấp hành (actuator):** Bật rơ-le, điều chỉnh động cơ, phát âm thanh hoặc thay đổi một cơ cấu.
- **Giao tiếp:** GPIO, ADC, PWM, UART, SPI, I²C hoặc giao thức mạng, tùy phần cứng.
- **Firmware:** Phần mềm chạy trên thiết bị, có thể dùng vòng lặp chính, ngắt hoặc hệ điều hành thời gian thực (**RTOS**).

Khác với chương trình phân tích chạy trên máy chủ, nhiều thiết bị nhúng có RAM nhỏ, CPU hạn chế, điện năng thấp và phải vận hành liên tục. **Tính đúng về thời gian** có thể quan trọng ngang tính đúng của kết quả: một lệnh xử lý quá trễ có thể không còn hữu ích.

### 6.2. Ví dụ: điều khiển quạt với hai ngưỡng

Giả sử bộ điều khiển đọc nhiệt độ linh kiện mỗi **100 ms**. Quạt bật từ **70 °C** trở lên và chỉ tắt khi nhiệt độ xuống **65 °C** hoặc thấp hơn. Khoảng chênh giữa hai ngưỡng gọi là **hysteresis**, giúp tránh bật/tắt liên tục khi nhiệt độ dao động gần một ngưỡng.

~~~cpp
#include <math.h>

// Hàm do thư viện/driver của phần cứng cung cấp.
float read_temperature_c();
void set_fan(bool enabled);

const unsigned long SAMPLE_PERIOD_MS = 100;
unsigned long last_sample_ms = 0;
bool fan_on = false;

void loop() {  // Vòng lặp kiểu Arduino, mã minh họa
    unsigned long now = millis();

    if (now - last_sample_ms < SAMPLE_PERIOD_MS) {
        return;
    }
    last_sample_ms = now;

    float temperature = read_temperature_c();

    if (!isfinite(temperature)) {
        // Chính sách dự phòng minh họa: vẫn chạy quạt nếu mất cảm biến.
        fan_on = true;
    } else if (!fan_on && temperature >= 70.0f) {
        fan_on = true;
    } else if (fan_on && temperature <= 65.0f) {
        fan_on = false;
    }

    set_fan(fan_on);
}
~~~

Mã dùng đồng hồ mili giây để tránh chờ chặn bằng một lệnh ngủ dài, nhờ đó vòng lặp có thể xử lý tác vụ khác. Với số phép toán cố định, phần xử lý **mỗi lần lấy mẫu** có chi phí **O(1)**. Tuy nhiên, ký hiệu O(1) **không bảo đảm** thời hạn 100 ms: thời gian thực còn phụ thuộc driver, ngắt, lịch chạy và các tác vụ cạnh tranh. Trên hệ thống thực, phải đo **thời gian xử lý tệ nhất** cùng độ dao động thời gian lấy mẫu.

Các ngưỡng, chu kỳ và chính sách khi cảm biến lỗi chỉ mang tính minh họa. Thiết bị thực tế phải xác định trạng thái an toàn theo đặc tính phần cứng, kiểm thử trường hợp cảm biến hỏng và xem xét bộ giám sát treo (**watchdog**), giới hạn nguồn, chống nhiễu và cơ chế khởi động lại.

### 6.3. Khác biệt giữa yêu cầu thời gian thực và tốc độ cao

- **Độ trễ (latency):** Mất bao lâu từ khi sự kiện xảy ra đến khi hệ thống phản ứng.
- **Thông lượng (throughput):** Xử lý được bao nhiêu mẫu hay tác vụ trong một đơn vị thời gian.
- **Tính dự đoán được:** Có thể bảo đảm hoặc giới hạn trên thời gian phản ứng đến mức nào.

Một máy chủ xử lý hàng triệu bản ghi mỗi giây có thể có thông lượng cao nhưng đôi lúc phản hồi chậm. Một bộ điều khiển đơn giản xử lý rất ít dữ liệu vẫn có thể cần thời hạn nghiêm ngặt. Những hệ thống có yêu cầu thời hạn cứng cần thiết kế và kiểm chứng thời gian thực phù hợp, chứ không chỉ chọn CPU nhanh hơn.

## 7. Một ứng dụng kết hợp cả bốn hướng: giám sát thiết bị công nghiệp

Xét một hệ thống theo dõi nhiệt độ và độ rung của động cơ để hỗ trợ bảo trì. Nó có thể được xây dựng theo luồng sau:

~~~mermaid
flowchart LR
    S["Cảm biến nhiệt độ, độ rung"] --> E["Thiết bị nhúng: lấy mẫu và kiểm tra"]
    E --> N["Mạng và hàng đợi sự kiện"]
    N --> D["Xử lý dữ liệu và cơ sở dữ liệu"]
    D --> G["Đồ họa: biểu đồ vận hành"]
    D --> A["AI: đánh giá dấu hiệu bất thường"]
    A --> C["Cảnh báo cho người vận hành"]
    E --> P["Bảo vệ cục bộ theo quy tắc an toàn"]
~~~

Một bản ghi truyền qua hệ thống có thể có cấu trúc:

~~~json
{
  "event_id": "motor-17-000042",
  "device_id": "motor-17",
  "sampled_at": "2026-11-29T08:00:00Z",
  "temperature_c": 63.2,
  "vibration_rms_mm_s": 4.1
}
~~~

Ở đây, **event_id** giúp nhận diện bản ghi trùng; **sampled_at** ghi thời điểm đo theo UTC; các tên trường nêu rõ đơn vị. Dữ liệu vẫn phải được kiểm tra khi nhận vì một bản ghi có cú pháp JSON hợp lệ chưa chắc có giá trị hợp lý.

| Thành phần | Vai trò trong hệ thống | Vấn đề phải giải quyết |
| --- | --- | --- |
| **Hệ nhúng** | Đọc cảm biến, đóng dấu thời điểm, phát bản ghi, điều khiển bảo vệ tại chỗ | Mất cảm biến, giới hạn RAM/điện, đúng thời hạn |
| **Xử lý dữ liệu** | Chống trùng, lưu lịch sử, tính trung bình theo phút, tìm xu hướng | Chất lượng dữ liệu, sự kiện đến muộn, truy vấn hiệu quả |
| **Đồ họa** | Vẽ đường nhiệt độ, dải cảnh báo, lịch sử biến động | Thang đo trung thực, cập nhật mượt, người dùng đọc được |
| **AI** | Nhận diện mẫu biến động bất thường, hỗ trợ ưu tiên kiểm tra | Dữ liệu huấn luyện, báo động giả, bỏ sót, suy giảm chất lượng |

**Kết nối với các môn cơ sở:**

- **Hệ điều hành:** Máy chủ cần tiến trình nhận sự kiện, lập lịch xử lý, quản lý bộ nhớ và ghi log; thiết bị nhúng có thể dùng RTOS hoặc vòng lặp.
- **Mạng máy tính:** Gói tin có thể trễ, đến lặp, sai thứ tự hoặc mất hoàn toàn. Cần thiết kế cơ chế gửi lại, xác thực thiết bị và kịch bản hoạt động khi mất mạng.
- **Cơ sở dữ liệu:** Lưu bản ghi theo mã thiết bị và thời gian; chọn chỉ mục theo truy vấn chính, đồng thời kiểm soát sao lưu và lưu giữ.
- **Thuật toán và cấu trúc dữ liệu:** Hàng đợi đệm bản tin, bảng băm chống trùng, cửa sổ thời gian tính thống kê, đồ thị biểu diễn luồng xử lý.
- **An toàn hệ thống:** Điều khiển bảo vệ cục bộ phải có logic đáng tin cậy ngay cả khi mạng hoặc AI không hoạt động; cảnh báo AI cung cấp thông tin hỗ trợ người vận hành.

Bài toán này cho thấy các thành phần phải có **hợp đồng dữ liệu** nhất quán: mã định danh, thời điểm, đơn vị, giá trị hợp lệ và cách diễn giải lỗi. Nếu phần lấy mẫu ghi nhiệt độ ở °F còn phần xử lý tưởng là °C, thì dù thuật toán, biểu đồ và mô hình AI đều chạy thành công, toàn bộ kết luận có thể sai.

## 8. Chọn cách tiếp cận dựa trên ràng buộc

Không có một công nghệ tối ưu cho mọi trường hợp. Trước khi thiết kế, cần hỏi:

| Ràng buộc | Câu hỏi cần trả lời | Ví dụ đánh đổi |
| --- | --- | --- |
| **Đúng đắn** | Kết quả có diễn đạt đúng ý nghĩa dữ liệu không? | Tính trung bình đúng đơn vị và xử lý trường hợp không có mẫu hợp lệ |
| **Độ trễ** | Phản hồi tối đa được phép chậm bao lâu? | Điều khiển thiết bị cần phản hồi nhanh hơn báo cáo cuối ngày |
| **Thông lượng** | Số lượng sự kiện/khung hình/yêu cầu mỗi giây? | Xử lý theo lô có thể hiệu quả hơn cho thống kê định kỳ |
| **Bộ nhớ và lưu trữ** | Có thể giữ bao nhiêu dữ liệu đồng thời? | Tính trung bình theo luồng thay vì nạp mọi bản ghi |
| **Độ chính xác của dự đoán** | Sai kiểu nào gây hậu quả lớn hơn? | Phát hiện sự cố có thể ưu tiên giảm bỏ sót |
| **Điện năng và phần cứng** | Chương trình chạy trên máy chủ, GPU hay vi điều khiển? | Mô hình lớn có thể khó phù hợp thiết bị dùng pin |
| **Độ tin cậy và bảo mật** | Hệ thống phản ứng thế nào khi mất mạng, dữ liệu lỗi hay bị truy cập trái phép? | Bảo vệ cục bộ tiếp tục hoạt động dù không gửi được dữ liệu |

Một quy trình thiết kế cơ bản là **hiểu vấn đề → mô hình hóa dữ liệu → chọn thuật toán/cấu trúc dữ liệu → ước lượng chi phí → triển khai → đo lường và kiểm thử**. Độ phức tạp Big-O giúp nhận diện khả năng mở rộng; phép đo thực tế mới cho biết hệ thống có đáp ứng phần cứng và thời hạn cụ thể hay không.

## 9. Câu hỏi tự kiểm tra và bài tập vận dụng

**Câu 1.** Một công ty muốn tạo báo cáo doanh thu theo tháng từ các giao dịch. Đây chủ yếu thuộc hướng nào? Nếu muốn hiển thị biểu đồ, cần thêm hướng nào?

**Câu 2.** Vì sao không nên tính trung bình nhiệt độ bằng cách cộng mọi giá trị trong một tệp mà chưa kiểm tra kiểu dữ liệu và đơn vị?

**Câu 3.** Ảnh raster 100 × 100 pixel lưu RGB 8 bit/kênh cần bao nhiêu byte cho riêng các kênh màu, chưa kể phần phụ trợ?

**Câu 4.** Trong bài toán phát hiện hỏng hóc hiếm gặp, mô hình dự đoán mọi thiết bị đều bình thường có thể đạt accuracy cao không? Chỉ số nào cần xem thêm?

**Câu 5.** Tại sao vòng lặp điều khiển có độ phức tạp O(1) vẫn chưa chứng minh hệ thống nhúng đáp ứng thời hạn thực?

**Bài tập nhỏ.** Thiết kế trên giấy một hệ thống tưới cây tự động. Mô tả ít nhất một dữ liệu đầu vào và đầu ra của từng hướng (xử lý dữ liệu, đồ họa, AI nếu thực sự cần, hệ nhúng). Chỉ ra thao tác nào phải hoạt động khi mất mạng và đề xuất một phép đo để kiểm thử độ tin cậy.

### Gợi ý đáp án

1. **Xử lý dữ liệu** để tổng hợp giao dịch; **đồ họa** để trực quan hóa báo cáo.
2. Vì dữ liệu có thể thiếu, không hợp lệ, trùng hoặc ở đơn vị khác nhau; phép tính chạy được chưa có nghĩa kết quả đúng.
3. **100 × 100 × 3 = 30.000 byte**, xấp xỉ 30 KB theo hệ thập phân.
4. **Có**, nếu phần lớn thiết bị thật sự bình thường. Cần xem **recall**, **precision** và ma trận nhầm lẫn theo chi phí của hai loại sai lầm.
5. Vì O(1) nói về chi phí tăng theo kích thước đầu vào, không giới hạn tuyệt đối thời gian thực thi; driver, ngắt và lịch chạy có thể làm trễ phản hồi.

Với bài tập tưới cây, một giải pháp hợp lý có thể dùng hệ nhúng đo độ ẩm và điều khiển bơm theo ngưỡng an toàn; lưu lịch sử số đo để thống kê; vẽ biểu đồ độ ẩm theo ngày; chỉ bổ sung AI dự báo nhu cầu tưới khi có đủ dữ liệu, tiêu chí đánh giá và lợi ích rõ ràng. Việc ngăn bơm chạy quá lâu nên được thực hiện cục bộ, không phụ thuộc kết nối mạng hay dự đoán của AI.

## 10. Điều cần ghi nhớ

- **Xử lý dữ liệu** biến các bản ghi thành thông tin có cấu trúc và kiểm chứng được.
- **Đồ họa** biến mô hình số thành hình ảnh, phải quan tâm tọa độ, điểm ảnh và tốc độ dựng hình.
- **AI** dùng dữ liệu và mô hình để dự đoán hoặc suy luận; chất lượng phải được đánh giá trên dữ liệu phù hợp, không chỉ dựa trên ví dụ huấn luyện.
- **Hệ nhúng** kết nối tính toán với cảm biến và cơ cấu vật lý, nên cần quan tâm thời gian phản hồi, giới hạn tài nguyên và trạng thái an toàn.
- **Tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp** là nền móng chung. Hệ điều hành, mạng và cơ sở dữ liệu giúp các hướng ứng dụng kết hợp thành hệ thống thực tế.

Nắm chắc phần nền tảng này giúp người học không chỉ chọn được một lĩnh vực để khám phá tiếp, mà còn hiểu **vì sao** các lĩnh vực khác nhau dùng những giải pháp kỹ thuật khác nhau để giải quyết cùng một vấn đề.
