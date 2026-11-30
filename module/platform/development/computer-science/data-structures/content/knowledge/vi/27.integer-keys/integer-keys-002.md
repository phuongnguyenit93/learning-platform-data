# Bảng địa chỉ trực tiếp cho miền khóa nhỏ

Khi khóa là số nguyên và miền giá trị có giới hạn nhỏ, ta có thể dùng chính khóa làm chỉ số của một mảng để lưu trạng thái hoặc dữ liệu đi kèm. Cách tổ chức này gọi là **bảng địa chỉ trực tiếp** (direct-address table). Mỗi khóa có một ô riêng, vì vậy việc tìm, thêm hoặc xóa theo khóa chỉ cần truy cập trực tiếp vào ô tương ứng.

Bảng địa chỉ trực tiếp rất đơn giản và có thời gian thao tác hằng số trong mô hình truy cập mảng, nhưng số ô phụ thuộc vào toàn bộ miền khóa có thể có, không chỉ số khóa thực sự đang được lưu. Vì vậy, cấu trúc này phù hợp khi miền khóa nhỏ và tương đối dày; nó có thể lãng phí bộ nhớ nghiêm trọng khi các khóa thưa hoặc nằm trong một khoảng số nguyên rất rộng.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Bảng địa chỉ trực tiếp là một ứng dụng của mảng: dùng phép ánh xạ đơn giản để đổi bộ nhớ theo miền khóa lấy thao tác truy cập nhanh và có chi phí dự đoán được.

## 1. Miền khóa và ý tưởng địa chỉ trực tiếp

Gọi **U** là tập tất cả khóa hợp lệ mà hệ thống có thể nhận. Nếu khóa là số nguyên trong khoảng từ 0 đến U - 1, ta có thể cấp phát một mảng có U ô:

~~~text
table[0 ... U - 1]
~~~

Khóa x được lưu tại ô table[x]. Khi cần tìm khóa x, chương trình đọc đúng ô đó. Khi thêm, chương trình ghi vào ô đó; khi xóa, chương trình đánh dấu ô là trống.

Không cần hàm băm để tìm vị trí và cũng không có va chạm giữa hai khóa hợp lệ: hai khóa nguyên khác nhau luôn có chỉ số mảng khác nhau. Đây là điểm khác biệt căn bản so với bảng băm, nơi nhiều khóa có thể ánh xạ vào cùng một vị trí và cần cơ chế xử lý va chạm.

### 1.1. Miền khóa tổng quát

Khóa không nhất thiết bắt đầu từ 0. Nếu khóa nằm trong đoạn nguyên đóng [L, H], số vị trí cần cấp phát là:

~~~text
U = H - L + 1
index(x) = x - L
~~~

Ví dụ, nếu khóa hợp lệ từ 100 đến 105, mảng có 6 ô. Khóa 100 được lưu ở chỉ số 0, khóa 101 ở chỉ số 1, ..., khóa 105 ở chỉ số 5. Phép trừ L chuyển miền khóa thực tế về miền chỉ số bắt đầu từ 0.

Điều kiện trước khi truy cập là L ≤ x ≤ H. Khóa ngoài miền phải được từ chối, xử lý ở một cấu trúc khác hoặc làm thay đổi miền đã cấp phát theo chính sách rõ ràng. Không được dùng chỉ số âm hoặc vượt kích thước mảng.

### 1.2. Một ô đại diện cho một khóa

Mỗi ô có ý nghĩa gắn với đúng một khóa. Nếu cần lưu giá trị đi kèm, ô chứa giá trị đó; nếu chỉ cần ghi nhận sự tồn tại, ô có thể là một bit hoặc một giá trị Boolean.

Ví dụ:

| Khóa | Chỉ số mảng | Giá trị lưu |
|---:|---:|---|
| 100 | 0 | "An" |
| 102 | 2 | "Bình" |
| 105 | 5 | "Chi" |

Các ô ứng với khóa 101, 103 và 104 đang trống. Không cần tìm kiếm tuần tự để biết khóa 102 có tồn tại hay không: chỉ cần đọc ô số 2.

## 2. Cài đặt như một tập hợp

Nếu mục tiêu chỉ là kiểm tra một số nguyên đã xuất hiện hay chưa, mỗi ô có thể là một bit:

- 0 nghĩa là khóa chưa có trong tập.
- 1 nghĩa là khóa đã có trong tập.

Với miền khóa [L, H], các thao tác được mô tả như sau:

~~~text
create_set(L, H):
    U = H - L + 1
    present = array_of_false(U)

add(x):
    require L <= x <= H
    present[x - L] = true

contains(x):
    if x < L or x > H:
        return false
    return present[x - L]

remove(x):
    require L <= x <= H
    present[x - L] = false
~~~

Thao tác add có tính lặp an toàn: thêm một khóa đã có vẫn giữ ô ở trạng thái true. Thao tác remove cũng có thể gọi nhiều lần; xóa một khóa vốn không tồn tại không làm thay đổi trạng thái tập hợp.

### 2.1. Ví dụ từng bước

Xét miền khóa từ 0 đến 9. Ban đầu tất cả ô đều bằng false. Lần lượt thêm các khóa 2, 5 và 8:

| Chỉ số / khóa | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| Ban đầu | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Sau add(2), add(5), add(8) | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 |

Kết quả:

- contains(5) trả về true vì ô số 5 đang bật.
- contains(4) trả về false vì ô số 4 đang tắt.
- remove(5) đặt ô số 5 về 0; sau đó contains(5) trả về false.

Mỗi thao tác chỉ truy cập một vị trí, bất kể tập đang chứa 3 khóa hay 9 khóa.

## 3. Cài đặt như một ánh xạ khóa - giá trị

Nếu mỗi khóa gắn với một bản ghi, bảng địa chỉ trực tiếp có thể dùng một mảng các ô chứa giá trị:

~~~text
create_map(L, H):
    U = H - L + 1
    values = array_of_empty(U)

put(x, value):
    require L <= x <= H
    values[x - L] = value

get(x):
    if x < L or x > H:
        return NOT_FOUND
    if values[x - L] is EMPTY:
        return NOT_FOUND
    return values[x - L]

delete(x):
    require L <= x <= H
    values[x - L] = EMPTY
~~~

Ở đây, EMPTY là dấu hiệu cho biết ô chưa có giá trị. Nếu mọi giá trị hợp lệ đều có thể là null hoặc một giá trị đặc biệt, không được dùng chính giá trị đó làm dấu trống. Hãy lưu thêm một mảng Boolean hoặc bitmap để phân biệt ô trống với ô đang chứa một giá trị hợp lệ.

### 3.1. Cập nhật một khóa đã có

Trong ánh xạ, put(x, value) thường ghi đè giá trị cũ tại khóa x. Nếu nghiệp vụ muốn giữ nhiều bản ghi có cùng khóa, ô có thể chứa một danh sách hoặc bộ đếm thay vì một giá trị đơn. Bảng địa chỉ trực tiếp vẫn đảm nhiệm việc định vị theo khóa; cấu trúc bên trong ô phụ trách cách lưu nhiều giá trị.

Ví dụ, nếu khóa là mã trạng thái từ 0 đến 5, mỗi ô có thể lưu số lượng sự kiện của trạng thái đó. Khi nhận sự kiện có trạng thái x, chương trình tăng counter[x]. Cần xác định rõ bộ đếm có thể tràn hay không và chính sách xử lý khi vượt giới hạn.

## 4. Bất biến cần giữ

Bảng địa chỉ trực tiếp đơn giản nhưng vẫn cần bảo vệ một số điều kiện:

1. **Ánh xạ ổn định:** một khóa hợp lệ luôn ánh xạ tới đúng chỉ số x - L trong suốt vòng đời của bảng.
2. **Chỉ số hợp lệ:** mọi thao tác đọc hoặc ghi đều kiểm tra miền khóa trước khi truy cập mảng.
3. **Một ô cho một khóa:** ô tại chỉ số x - L chỉ chứa trạng thái hoặc giá trị gắn với khóa x.
4. **Trạng thái trống rõ ràng:** chương trình phân biệt được ô chưa có dữ liệu với ô chứa một giá trị hợp lệ.
5. **Cập nhật nhất quán:** thêm, ghi đè và xóa đều dùng cùng quy tắc ánh xạ và dấu hiệu trống.

Nếu L hoặc H thay đổi, vị trí của khóa trong mảng có thể thay đổi. Vì vậy, thay đổi miền khóa thường cần tạo bảng mới và chuyển dữ liệu theo ánh xạ mới; không nên chỉ sửa L rồi tiếp tục dùng mảng cũ.

### 4.1. Khóa âm và miền có độ lệch

Với khóa nguyên âm, chẳng hạn từ -20 đến 20, công thức index(x) = x - L vẫn hoạt động:

| Khóa x | Chỉ số x - (-20) |
|---:|---:|
| -20 | 0 |
| -1 | 19 |
| 0 | 20 |
| 7 | 27 |
| 20 | 40 |

Mảng cần 41 ô. Điều quan trọng là tính chỉ số bằng kiểu số đủ rộng để phép trừ và phép tính H - L + 1 không bị tràn trước khi kiểm tra giới hạn.

## 5. Độ phức tạp thời gian và bộ nhớ

Gọi U = H - L + 1 là kích thước miền khóa, n là số khóa đang được lưu và B là số bit dùng cho mỗi ô:

| Thao tác | Độ phức tạp | Giải thích |
|---|---:|---|
| Khởi tạo bảng | O(U) | Tạo và khởi tạo U ô |
| contains / get | O(1) | Tính chỉ số rồi đọc một ô |
| add / put | O(1) | Tính chỉ số rồi ghi một ô |
| remove / delete | O(1) | Tính chỉ số rồi đánh dấu ô trống |
| Duyệt toàn bộ miền | O(U) | Kiểm tra từng ô |
| Bộ nhớ | O(U) ô | Dành chỗ cho mọi khóa trong miền, kể cả khóa chưa được lưu |

Thời gian O(1) của thao tác là thời gian truy cập mảng theo mô hình thông thường và giả định phép tính chỉ số là hằng số. Nếu ô chứa danh sách nhiều giá trị, thao tác bên trong danh sách có thể phát sinh thêm chi phí.

Nếu chỉ cần membership, bitmap dùng xấp xỉ U bit thay vì U ô Boolean hoặc U tham chiếu. Với một mảng giá trị, bộ nhớ xấp xỉ U × kích thước mỗi ô, chưa tính chi phí quản lý và căn chỉnh của ngôn ngữ hoặc môi trường chạy.

Điểm cần chú ý là bộ nhớ phụ thuộc U, không phải n. Nếu chỉ có 100 khóa nhưng miền có một tỷ giá trị, một bảng trực tiếp có thể phải dành chỗ cho một tỷ ô. Khi U lớn hơn rất nhiều so với n, cấu trúc thưa thường hợp lý hơn.

## 6. Khi nào bảng địa chỉ trực tiếp hiệu quả?

Bảng địa chỉ trực tiếp phù hợp khi:

- Khóa là số nguyên hoặc có thể ánh xạ một cách tự nhiên sang số nguyên.
- Miền khóa nhỏ, biết trước hoặc có giới hạn rõ ràng.
- Phần lớn miền được sử dụng, hoặc chi phí dành chỗ cho các ô trống vẫn chấp nhận được.
- Ứng dụng cần thao tác tìm, thêm và xóa có độ trễ thấp, dễ dự đoán.
- Không cần lưu khóa trong từng ô vì chỉ số đã thể hiện khóa.

Các ví dụ thực tế:

- Lưu trạng thái cho mã lỗi trong một miền mã nhỏ.
- Theo dõi các ngày trong một khoảng lịch cố định bằng chỉ số ngày.
- Đánh dấu các mã sản phẩm liên tục trong một lô nhỏ.
- Đếm số lần xuất hiện của các giá trị điểm thi từ 0 đến 100.
- Duy trì tập các trạng thái giao thức có số lượng mã hữu hạn.

Ví dụ với điểm thi nguyên từ 0 đến 100, có thể tạo mảng 101 bộ đếm. Khi nhận điểm s, tăng counts[s]. Để tìm số thí sinh đạt điểm 90, đọc trực tiếp counts[90]. Nếu muốn liệt kê tất cả mức điểm có người đạt, duyệt 101 ô.

## 7. Khi nào nên chọn cấu trúc khác?

Nếu miền khóa rất rộng nhưng chỉ có ít khóa thực sự xuất hiện, bảng địa chỉ trực tiếp lãng phí bộ nhớ. Một số lựa chọn khác:

| Cấu trúc | Bộ nhớ điển hình | Tìm kiếm | Khi phù hợp |
|---|---|---|---|
| Bảng địa chỉ trực tiếp | O(U) | O(1) worst-case | Miền khóa nhỏ, dày |
| Hash map | O(n) kỳ vọng | O(1) trung bình/kỳ vọng | Khóa thưa, miền lớn hoặc không liên tục |
| Cây tìm kiếm cân bằng | O(n) | O(log n) | Cần thứ tự khóa và duyệt theo khoảng |
| Mảng đã sắp xếp | O(n) | O(log n) | Dữ liệu ít thay đổi, cần tìm kiếm có thứ tự |
| Bitmap | O(U) bit | O(1) | Chỉ cần membership trên miền nhỏ hoặc vừa |

### 7.1. Miền lớn và thưa

Giả sử khóa là mã giao dịch nguyên nằm trong khoảng từ 1 đến 10^12, nhưng chỉ có vài chục nghìn mã đang hoạt động. Cấp phát một ô cho mỗi giá trị trong miền là không khả thi. Hash map lưu các khóa thực sự có mặt và thường có bộ nhớ theo n. Cây cân bằng cũng chỉ lưu các nút đang tồn tại và còn hỗ trợ truy vấn theo thứ tự.

### 7.2. Nén tọa độ

Nếu tập khóa tĩnh và đã biết trước, có thể sắp xếp các khóa khác nhau rồi ánh xạ chúng thành chỉ số liên tiếp từ 0 đến n - 1. Kỹ thuật này gọi là **nén tọa độ** (coordinate compression).

Ví dụ, tập khóa {-1000000, 7, 900000000} được ánh xạ thành:

| Khóa gốc | Chỉ số nén |
|---:|---:|
| -1000000 | 0 |
| 7 | 1 |
| 900000000 | 2 |

Sau bước ánh xạ, có thể dùng mảng nhỏ ba ô để lưu dữ liệu. Tuy nhiên, hệ thống vẫn cần một cơ chế tìm khóa gốc tương ứng với chỉ số nén. Nếu dùng tìm kiếm nhị phân trên danh sách đã sắp xếp, việc tra khóa tốn O(log n); nếu dùng bảng băm cho ánh xạ, thời gian tra cứu là O(1) kỳ vọng và cần bộ nhớ phụ. Khi khóa mới xuất hiện ngoài tập đã nén, cần xây dựng lại hoặc dùng cấu trúc bổ sung.

Nén tọa độ khác với bảng địa chỉ trực tiếp ở cách tạo miền chỉ số: direct addressing dùng toàn bộ miền giá trị có thể có, còn coordinate compression chỉ cấp chỉ số cho các khóa phân biệt đã biết.

## 8. So sánh với bảng băm

Cả bảng địa chỉ trực tiếp và bảng băm đều hỗ trợ tìm khóa nhanh, nhưng cơ chế định vị khác nhau:

- Bảng địa chỉ trực tiếp dùng phép tính chỉ số xác định, không có va chạm giữa khóa khác nhau trong miền.
- Bảng băm tính hàm băm từ khóa, có thể xảy ra va chạm và cần chaining hoặc open addressing.
- Bảng trực tiếp dành bộ nhớ theo U; bảng băm thường dành bộ nhớ theo số khóa n cùng hệ số tải.
- Bảng trực tiếp có thời gian truy cập O(1) worst-case trong mô hình mảng; bảng băm thường có O(1) kỳ vọng hoặc trung bình và có thể suy giảm trong trường hợp xấu tùy triển khai.

Nếu khóa là số nguyên liên tục trong miền nhỏ, dùng bảng trực tiếp thường đơn giản hơn việc thiết kế hàm băm. Nếu khóa là chuỗi, UUID hoặc số nguyên có miền rất lớn và thưa, bảng băm linh hoạt hơn.

## 9. Các lỗi triển khai thường gặp

### Truy cập ngoài miền

Không kiểm tra khóa trước khi dùng làm chỉ số có thể gây lỗi truy cập bộ nhớ hoặc ghi nhầm vùng nhớ. Luôn kiểm tra L ≤ x ≤ H trước phép truy cập.

### Tính kích thước miền bị tràn

Biểu thức H - L + 1 có thể tràn kiểu số nguyên nếu L và H nằm gần giới hạn kiểu dữ liệu. Hãy tính bằng kiểu đủ rộng, kiểm tra U có thể cấp phát và từ chối cấu hình vượt khả năng bộ nhớ.

### Dùng một giá trị hợp lệ làm dấu trống

Nếu -1 là một giá trị có thể lưu, không thể dùng -1 để đại diện ô trống. Dùng bitmap trạng thái hoặc một kiểu dữ liệu có trạng thái optional rõ ràng.

### Nhầm số ô với số phần tử

Mảng có U ô không có nghĩa là tập hiện có U phần tử. Số phần tử thực tế là số ô đang được đánh dấu có dữ liệu. Nếu cần lấy số phần tử trong O(1), có thể duy trì một biến count và cập nhật nó chỉ khi trạng thái hiện diện của ô thay đổi.

### Duyệt miền quá rộng

Tìm kiếm một khóa là O(1), nhưng liệt kê toàn bộ khóa hiện có bằng cách quét mảng vẫn tốn O(U). Nếu cần liệt kê thường xuyên và U lớn hơn nhiều so với n, hãy lưu thêm danh sách các chỉ số đang hoạt động hoặc chọn cấu trúc thưa; chi phí bộ nhớ và cập nhật phụ sẽ tăng.

### Thay đổi miền mà không chuyển dữ liệu

Nếu mở rộng miền bằng cách cấp phát mảng mới, cần sao chép ô theo đúng ánh xạ mới. Chỉ thay cận L hoặc H trong metadata sẽ khiến dữ liệu cũ bị đọc nhầm vị trí.

## 10. Ghi nhớ

Bảng địa chỉ trực tiếp ánh xạ khóa vào một ô mảng bằng phép tính chỉ số, thường là index(x) = x - L. Khi miền khóa [L, H] nhỏ, thao tác tìm, thêm, cập nhật và xóa đều có thời gian O(1) trong mô hình truy cập mảng. Cấu trúc không có va chạm giữa các khóa hợp lệ và rất dễ cài đặt.

Đổi lại, bộ nhớ là O(U) với U = H - L + 1, kể cả các khóa chưa từng xuất hiện. Vì vậy, hãy đánh giá độ rộng miền và mật độ khóa trước khi chọn. Miền nhỏ, dày phù hợp với bảng trực tiếp; miền lớn, thưa thường phù hợp với hash map hoặc cây; tập khóa tĩnh, thưa có thể được nén tọa độ để dùng mảng nhỏ hơn.
