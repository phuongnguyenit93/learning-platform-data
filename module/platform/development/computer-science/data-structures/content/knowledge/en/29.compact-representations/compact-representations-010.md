# Ma trận thưa bằng bộ ba tọa độ, CSR và CSC

**Ma trận thưa** (sparse matrix) là ma trận mà phần lớn phần tử bằng 0. Nếu lưu cả ma trận bằng mảng hai chiều, ta phải dành chỗ cho mọi ô dù phần lớn không mang thông tin. Các biểu diễn gọn chỉ lưu những phần tử khác 0 cùng vị trí của chúng. Ba cách thường gặp là **bộ ba tọa độ (COO/triplet)**, **Compressed Sparse Row (CSR)** và **Compressed Sparse Column (CSC)**. COO thuận tiện để nhập và xây dựng dữ liệu; CSR nén theo hàng nên đọc hàng và nhân ma trận với vector hiệu quả; CSC nén theo cột nên truy cập và xử lý từng cột thuận tiện.

Bài thuộc chương **Biểu diễn gọn** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời phân tích bất biến cùng chi phí thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Ta sẽ biểu diễn cùng một ma trận bằng COO, CSR và CSC, kiểm tra các bất biến của mảng chỉ số, chuyển đổi giữa các định dạng, cài đặt phép nhân ma trận-vector và phân tích khi nào nên chọn từng định dạng.

## 1. Vì sao cần biểu diễn ma trận thưa?

Xét ma trận A có m hàng và n cột. Ma trận có tổng cộng m × n vị trí, nhưng chỉ có z phần tử khác 0, với z thường nhỏ hơn rất nhiều so với m × n.

Ví dụ, ma trận 10.000 × 10.000 có 100 triệu vị trí. Nếu chỉ có 200.000 phần tử khác 0, lưu toàn bộ ma trận sẽ dành phần lớn bộ nhớ cho số 0. Biểu diễn thưa chỉ cần lưu giá trị khác 0 và thông tin vị trí.

Các lĩnh vực thường gặp ma trận thưa:
- Đồ thị: ma trận kề của đồ thị lớn nhưng ít cạnh.
- Học máy: ma trận đặc trưng mà mỗi mẫu chỉ có một số thuộc tính khác 0.
- Hệ phương trình tuyến tính: ma trận hệ số thưa.
- Xử lý ảnh và khoa học: dữ liệu lưới hoặc mô phỏng có nhiều vùng bằng 0.
- Hệ gợi ý: ma trận người dùng–sản phẩm có ít đánh giá so với tổng số cặp.

## 2. Dense matrix và sparse matrix

**Dense representation** lưu mọi phần tử theo thứ tự hàng/cột, kể cả số 0. Nếu mỗi giá trị dùng b byte, bộ nhớ dữ liệu là:

\[
M_{\text{dense}}=mnb.
\]

**Sparse representation** chỉ lưu z phần tử khác 0 và metadata để xác định vị trí. Bộ nhớ phụ thuộc z, số hàng/cột và độ rộng kiểu chỉ số.

| Đặc điểm | Dense | Sparse |
| --- | --- | --- |
| Số giá trị lưu | m × n | z phần tử khác 0 |
| Truy cập một ô | O(1) | Tùy định dạng và chỉ mục |
| Duyệt mọi ô | O(mn) | Không cần duyệt các số 0 |
| Duyệt phần tử khác 0 | O(mn) | O(z) |
| Phù hợp | Ma trận dày | Ma trận có nhiều số 0 |

Sparse không phải lúc nào cũng nhỏ hơn. Nếu z gần m × n, metadata chỉ số làm sparse representation tốn hơn dense. Quyết định phải dựa trên mật độ, kiểu chỉ số, kiểu giá trị và các phép toán thường dùng.

## 3. Ký hiệu và quy ước

Trong bài này:

- m: số hàng.
- n: số cột.
- z: số phần tử khác 0 được lưu.
- A[i,j]: phần tử ở hàng i, cột j.
- Chỉ số hàng và cột dùng **0-based indexing** trong ví dụ.
- Một ma trận canonical không lưu phần tử có giá trị bằng 0 và không có hai bản ghi trùng cùng tọa độ.

Một số thư viện cho phép lưu explicit zero hoặc duplicate coordinates. Tuy nhiên, chuẩn hóa ma trận trước khi tính toán giúp cấu trúc dễ kiểm tra hơn: gộp các bản ghi cùng tọa độ theo phép cộng, sau đó bỏ kết quả bằng 0.

## 4. Bộ ba tọa độ (COO hoặc triplet)

COO lưu mỗi phần tử khác 0 thành một bộ ba:

\[
(row,\ col,\ value).
\]

Ví dụ bản ghi (2, 4, 7) nghĩa là A[2,4] = 7.

Một ma trận có z phần tử khác 0 được lưu bằng ba mảng có cùng độ dài:
- **rows[k]**: chỉ số hàng của phần tử thứ k.
- **cols[k]**: chỉ số cột của phần tử thứ k.
- **values[k]**: giá trị của phần tử thứ k.

~~~text
Ma trận A:
0  4  0  0
0  0  7  0
3  0  0  0

COO:
rows   = [0, 1, 2]
cols   = [1, 2, 0]
values = [4, 7, 3]
~~~

Mỗi vị trí k trong ba mảng cùng mô tả một phần tử. Không bắt buộc COO phải được sắp xếp, nhưng sắp xếp theo (row, col) sẽ giúp chuyển sang CSR và xử lý duplicate thuận tiện hơn.

## 5. Ưu và nhược điểm của COO

COO đơn giản vì mỗi phần tử lưu trực tiếp cả hàng, cột và giá trị.

Ưu điểm:
- Dễ xây dựng khi dữ liệu đầu vào đến dưới dạng các tọa độ.
- Thêm bản ghi thuận tiện bằng cách append vào ba mảng.
- Dễ đọc, debug và trao đổi dữ liệu giữa các bước.
- Dễ sắp xếp hoặc gộp các tọa độ trùng.

Nhược điểm:
- Mỗi phần tử phải lưu cả row index và column index.
- Muốn lấy nhanh một hàng hoặc cột thường phải quét nhiều hoặc toàn bộ z bản ghi nếu không có chỉ mục phụ.
- Duplicate coordinates và explicit zeros cần được chuẩn hóa trước một số phép toán.
- Không tối ưu cho các vòng lặp lặp đi lặp lại theo từng hàng hoặc cột.

COO thường là định dạng nhập liệu hoặc định dạng trung gian để xây CSR/CSC.

## 6. Ví dụ một ma trận ở dạng COO

Xét ma trận 5 × 6:

~~~text
A =
[ 0  4  0  0  0  0 ]
[ 0  0  0  7  0  0 ]
[ 3  0  0  0  0  0 ]
[ 0  0  0  0  0  2 ]
[ 0  0  5  0  0  0 ]
~~~

Năm tọa độ khác 0:

| k | row | col | value |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 1 | 4 |
| 1 | 1 | 3 | 7 |
| 2 | 2 | 0 | 3 |
| 3 | 3 | 5 | 2 |
| 4 | 4 | 2 | 5 |

Do đó:

~~~python
rows   = [0, 1, 2, 3, 4]
cols   = [1, 3, 0, 5, 2]
values = [4, 7, 3, 2, 5]
~~~

Ta có m = 5, n = 6 và z = 5. Dense representation phải lưu 30 giá trị; COO lưu 5 giá trị cùng 10 chỉ số.

## 7. CSR: Compressed Sparse Row

**CSR** nén các tọa độ theo hàng. Nó dùng ba mảng:

- **values**: các giá trị khác 0, xếp liên tiếp theo từng hàng.
- **col_idx**: cột tương ứng với từng giá trị.
- **row_ptr**: vị trí bắt đầu của mỗi hàng trong values và col_idx.

Hàng i chiếm đoạn:

\[
row\_ptr[i]\le k<row\_ptr[i+1].
\]

Độ dài hàng i là:

\[
row\_ptr[i+1]-row\_ptr[i].
\]

row_ptr có m+1 phần tử. Phần tử cuối row_ptr[m] bằng z.

## 8. CSR của ví dụ 5 × 6

Với ma trận ở mục trước, các giá trị đã được nhóm theo hàng:

~~~text
values  = [4, 7, 3, 2, 5]
col_idx = [1, 3, 0, 5, 2]
row_ptr = [0, 1, 2, 3, 4, 5]
~~~

Diễn giải:

| Hàng i | Bắt đầu | Kết thúc (không gồm) | Các cột | Giá trị |
| ---: | ---: | ---: | --- | --- |
| 0 | 0 | 1 | [1] | [4] |
| 1 | 1 | 2 | [3] | [7] |
| 2 | 2 | 3 | [0] | [3] |
| 3 | 3 | 4 | [5] | [2] |
| 4 | 4 | 5 | [2] | [5] |

Ví dụ hàng 3 dùng đoạn values[3:4], nên có một phần tử: cột 5, giá trị 2. Hàng rỗng được biểu diễn bằng hai con trỏ liên tiếp bằng nhau.

## 9. Bất biến của CSR

CSR canonical phải thỏa các điều kiện:

1. len(values) = len(col_idx) = z.
2. len(row_ptr) = m + 1.
3. row_ptr[0] = 0.
4. row_ptr không giảm: row_ptr[i] <= row_ptr[i+1].
5. row_ptr[m] = z.
6. Mọi col_idx[k] nằm trong [0,n).
7. Trong từng hàng, col_idx thường được sắp xếp tăng dần để có dạng canonical.
8. Mỗi tọa độ (row, col) xuất hiện tối đa một lần.
9. Không lưu explicit zero nếu dùng quy ước canonical.

Điều kiện 4 cho phép hàng rỗng. Ví dụ row_ptr = [0, 2, 2, 4] nghĩa là hàng 1 không có phần tử khác 0.

Các bất biến này giúp phát hiện lỗi lệch mảng, sai con trỏ và truy cập ngoài miền.

## 10. Vì sao CSR hiệu quả cho thao tác theo hàng?

CSR lưu toàn bộ phần tử của một hàng thành một đoạn liên tiếp. Vì vậy:
- Duyệt các phần tử khác 0 của một hàng chỉ cần đọc đoạn tương ứng.
- Tính tổng hàng hoặc nhân hàng với vector có thể thực hiện tuần tự.
- Tính A × x không cần kiểm tra các ô bằng 0.

Với vector x có n phần tử, kết quả y có m phần tử:

\[
y_i=\sum_{k=row\_ptr[i]}^{row\_ptr[i+1]-1}
values[k]\cdot x[col\_idx[k]].
\]

Toàn bộ phép nhân ma trận-vector duyệt mỗi phần tử khác 0 một lần, nên tốn O(m+z) thời gian nếu tính cả khởi tạo kết quả, hoặc O(z) sau khi mảng kết quả đã sẵn sàng.

## 11. CSC: Compressed Sparse Column

**CSC** tương tự CSR nhưng nén theo cột. Nó cũng dùng ba mảng:

- **values**: các giá trị khác 0, xếp liên tiếp theo từng cột.
- **row_idx**: chỉ số hàng của mỗi giá trị.
- **col_ptr**: vị trí bắt đầu của mỗi cột.

Cột j chiếm đoạn:

\[
col\_ptr[j]\le k<col\_ptr[j+1].
\]

Độ dài cột j là col_ptr[j+1] - col_ptr[j]. col_ptr có n+1 phần tử và col_ptr[n] = z.

CSC là biểu diễn theo cột, vì vậy thao tác duyệt một cột hiệu quả tương tự cách CSR duyệt một hàng.

## 12. CSC của ví dụ 5 × 6

Nhóm các phần tử khác 0 theo cột:

~~~text
values  = [3, 4, 5, 7, 2]
row_idx = [2, 0, 4, 1, 3]
col_ptr = [0, 1, 2, 3, 4, 4, 5]
~~~

Diễn giải:

| Cột j | Bắt đầu | Kết thúc (không gồm) | Các hàng | Giá trị |
| ---: | ---: | ---: | --- | --- |
| 0 | 0 | 1 | [2] | [3] |
| 1 | 1 | 2 | [0] | [4] |
| 2 | 2 | 3 | [4] | [5] |
| 3 | 3 | 4 | [1] | [7] |
| 4 | 4 | 4 | [] | [] |
| 5 | 4 | 5 | [3] | [2] |

Cột 4 không có phần tử khác 0, nên col_ptr[4] == col_ptr[5] == 4. Các hàng trong từng cột thường được sắp xếp tăng dần.

## 13. Bất biến của CSC và phép nhân vector

CSC có các bất biến đối xứng với CSR:

1. len(values) = len(row_idx) = z.
2. len(col_ptr) = n + 1.
3. col_ptr[0] = 0.
4. col_ptr không giảm.
5. col_ptr[n] = z.
6. Mọi row_idx[k] nằm trong [0,m).
7. Chỉ số hàng trong mỗi cột thường tăng dần.
8. Không có tọa độ trùng hoặc explicit zero trong dạng canonical.

Với vector x có m phần tử, phép nhân y = xᵀA tạo vector kết quả có n phần tử:

\[
y_j=\sum_{k=col\_ptr[j]}^{col\_ptr[j+1]-1}
values[k]\cdot x[row\_idx[k]].
\]

Mỗi phần tử khác 0 được duyệt một lần, nên chi phí O(n+z), hoặc O(z) nếu output đã được khởi tạo.

## 14. So sánh COO, CSR và CSC

| Tiêu chí | COO/triplet | CSR | CSC |
| --- | --- | --- | --- |
| Nhóm theo | Không bắt buộc; thường lưu từng tọa độ | Hàng | Cột |
| Mảng chỉ số | rows, cols | col_idx, row_ptr | row_idx, col_ptr |
| Số mảng chính | 3 | 3 | 3 |
| Kích thước pointer | Không có | m+1 | n+1 |
| Duyệt hàng | Cần quét hoặc chỉ mục phụ | Rất thuận tiện | Không thuận tiện bằng |
| Duyệt cột | Cần quét hoặc chỉ mục phụ | Không thuận tiện bằng | Rất thuận tiện |
| Xây dựng từ triplet | Trực tiếp | Cần nhóm/sắp xếp theo hàng | Cần nhóm/sắp xếp theo cột |
| Ứng dụng điển hình | Nhập và xây dữ liệu | Row operations, A×x | Column operations, xᵀA |

CSR và CSC lưu cùng số giá trị z và cùng số chỉ số phụ cho mỗi phần tử. Khác biệt chủ yếu là chiều nén và kích thước mảng pointer: CSR có m+1 phần tử, CSC có n+1 phần tử.

## 15. Chuyển COO sang CSR

Để chuyển triplet sang CSR canonical:

1. Kiểm tra tọa độ nằm trong miền ma trận.
2. Gộp các bản ghi trùng tọa độ bằng cách cộng giá trị.
3. Loại tọa độ có tổng bằng 0 nếu dùng canonical format.
4. Sắp xếp theo (row, col).
5. Đếm số phần tử khác 0 của mỗi hàng vào row_ptr[row+1].
6. Tính prefix sum để tạo vị trí bắt đầu của từng hàng.
7. Ghi col_idx và values theo thứ tự đã sắp xếp.

Sau bước prefix sum, row_ptr[i] là tổng số phần tử thuộc các hàng trước i. Vì triplet đã được sắp theo row rồi col, các chỉ số cột trong mỗi hàng cũng có thứ tự tăng dần.

## 16. Chuyển CSR sang CSC

Có thể tạo CSC trực tiếp từ COO, hoặc chuyển từ CSR bằng counting theo cột:

1. Tạo col_ptr có n+1 phần tử, ban đầu bằng 0.
2. Với mỗi col_idx[k], tăng bộ đếm ở col_ptr[col_idx[k]+1].
3. Tính prefix sum của col_ptr.
4. Tạo mảng row_idx và values_csc có z phần tử.
5. Duyệt từng hàng CSR. Với mỗi phần tử ở cột c, lấy vị trí ghi kế tiếp của cột từ con trỏ tạm.
6. Ghi hàng r vào row_idx, giá trị vào values_csc, rồi tăng con trỏ tạm.

Nếu duyệt hàng theo thứ tự tăng dần, các row_idx trong từng cột CSC sẽ được ghi theo thứ tự tăng dần. Chuyển đổi này tốn O(m+n+z) thời gian và O(m+n+z) bộ nhớ cho các mảng đầu ra/con trỏ tạm.

## 17. Độ phức tạp của các thao tác thường gặp

Gọi z là số phần tử khác 0:

| Thao tác | COO | CSR | CSC |
| --- | --- | --- | --- |
| Thêm triplet ở cuối | O(1) khấu hao | Không thuận tiện; có thể phải dịch/đóng gói lại | Không thuận tiện; có thể phải dịch/đóng gói lại |
| Duyệt mọi phần tử khác 0 | O(z) | O(m+z) | O(n+z) |
| Duyệt một hàng | O(z) nếu quét | O(1 + số phần tử hàng) để định vị và duyệt | Thường cần quét |
| Duyệt một cột | O(z) nếu quét | Thường cần quét | O(1 + số phần tử cột) để định vị và duyệt |
| Nhân A×x | O(z+m) sau khi cộng theo hàng | O(z+m) | Có thể O(z+m) nhưng truy cập theo cột; cách tích lũy khác |
| Nhân xᵀA | O(z+n) sau khi cộng theo cột | Có thể O(z+n) nhưng truy cập theo hàng | O(z+n) |
| Chuyển sang định dạng khác | Cần nhóm/sắp xếp | O(m+n+z) sang CSC | O(m+n+z) sang CSR |

Các cận duyệt một hàng/cột giả định đã biết chỉ số và pointer hợp lệ. Tìm tọa độ tùy ý trong CSR/CSC không tự động là O(1); nếu chỉ số trong đoạn được sắp xếp, có thể binary search trong O(log d), với d là số phần tử khác 0 của hàng/cột đó.

## 18. Chi phí bộ nhớ và điểm hòa vốn

Giả sử:
- Mỗi giá trị dùng b_v byte.
- Mỗi chỉ số dùng b_i byte.
- z là số phần tử khác 0.

Bộ nhớ dữ liệu gần đúng:

\[
M_{\text{COO}}=z(b_v+2b_i).
\]

\[
M_{\text{CSR}}=z(b_v+b_i)+(m+1)b_i.
\]

\[
M_{\text{CSC}}=z(b_v+b_i)+(n+1)b_i.
\]

Dense cần:

\[
M_{\text{dense}}=mn b_v.
\]

Ví dụ giá trị 8 byte và chỉ số 4 byte:
- COO dùng khoảng 16z byte.
- CSR dùng khoảng 12z + 4(m+1) byte.
- CSC dùng khoảng 12z + 4(n+1) byte.
- Dense dùng 8mn byte.

Đây là ước lượng phần payload; chưa tính object overhead, alignment, allocator hoặc metadata của thư viện. Nếu dùng index 64-bit, b_i tăng từ 4 lên 8 byte. Với ma trận rất nhỏ hoặc gần dense, sparse có thể không tiết kiệm hơn.

## 19. Cài đặt Python: chuẩn hóa COO, tạo CSR/CSC và nhân vector

Ví dụ dưới đây dùng tuple (rows, cols, values) cho COO và tuple (values, indices, pointer) cho CSR/CSC. Hàm chuẩn hóa gộp duplicate coordinates bằng phép cộng và bỏ các tổng bằng 0.

~~~python
def coo_to_csr(n_rows, n_cols, triplets):
    if n_rows < 0 or n_cols < 0:
        raise ValueError("Kích thước ma trận không hợp lệ")

    accumulated = {}
    for row, col, value in triplets:
        if type(row) is not int or type(col) is not int:
            raise TypeError("Chỉ số hàng/cột phải là số nguyên")
        if not 0 <= row < n_rows or not 0 <= col < n_cols:
            raise IndexError("Tọa độ nằm ngoài ma trận")
        accumulated[(row, col)] = accumulated.get((row, col), 0) + value

    # Canonical: mỗi tọa độ một lần, không lưu explicit zero.
    entries = [
        (row, col, value)
        for (row, col), value in accumulated.items()
        if value != 0
    ]
    entries.sort(key=lambda item: (item[0], item[1]))

    values = []
    col_idx = []
    row_ptr = [0] * (n_rows + 1)

    for row, col, value in entries:
        values.append(value)
        col_idx.append(col)
        row_ptr[row + 1] += 1

    for row in range(n_rows):
        row_ptr[row + 1] += row_ptr[row]

    return values, col_idx, row_ptr


def csr_matvec(n_rows, n_cols, values, col_idx, row_ptr, vector):
    if len(vector) != n_cols:
        raise ValueError("Vector phải có n_cols phần tử")
    if len(values) != len(col_idx) or len(row_ptr) != n_rows + 1:
        raise ValueError("Các mảng CSR không nhất quán")

    result = [0] * n_rows
    for row in range(n_rows):
        total = 0
        for k in range(row_ptr[row], row_ptr[row + 1]):
            total += values[k] * vector[col_idx[k]]
        result[row] = total
    return result


def csr_to_csc(n_rows, n_cols, values, col_idx, row_ptr):
    z = len(values)
    if len(col_idx) != z or len(row_ptr) != n_rows + 1:
        raise ValueError("Các mảng CSR không nhất quán")

    col_ptr = [0] * (n_cols + 1)
    for col in col_idx:
        if not 0 <= col < n_cols:
            raise IndexError("col_idx nằm ngoài miền")
        col_ptr[col + 1] += 1

    for col in range(n_cols):
        col_ptr[col + 1] += col_ptr[col]

    next_position = col_ptr[:-1].copy()
    row_idx = [0] * z
    csc_values = [0] * z

    for row in range(n_rows):
        for k in range(row_ptr[row], row_ptr[row + 1]):
            col = col_idx[k]
            dest = next_position[col]
            row_idx[dest] = row
            csc_values[dest] = values[k]
            next_position[col] += 1

    return csc_values, row_idx, col_ptr


triplets = [
    (0, 1, 4),
    (1, 3, 7),
    (2, 0, 3),
    (3, 5, 2),
    (4, 2, 5),
    (0, 1, 0),  # Explicit zero bị bỏ.
]

values, col_idx, row_ptr = coo_to_csr(5, 6, triplets)
assert values == [4, 7, 3, 2, 5]
assert col_idx == [1, 3, 0, 5, 2]
assert row_ptr == [0, 1, 2, 3, 4, 5]

result = csr_matvec(
    5, 6,
    values, col_idx, row_ptr,
    [1, 2, 3, 4, 5, 6],
)
assert result == [8, 28, 3, 12, 15]

csc_values, row_idx, col_ptr = csr_to_csc(
    5, 6, values, col_idx, row_ptr
)
assert csc_values == [3, 4, 5, 7, 2]
assert row_idx == [2, 0, 4, 1, 3]
assert col_ptr == [0, 1, 2, 3, 4, 4, 5]
~~~

Trong hàm chuyển CSR sang CSC, duyệt hàng tăng dần nên chỉ số hàng trong mỗi cột cũng tăng dần. Nếu đầu vào CSR chưa canonical, cần chuẩn hóa hoặc sắp xếp trước khi dựa vào invariant thứ tự này.

## 20. Lỗi thường gặp, lựa chọn định dạng và câu hỏi tự kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nhầm số hàng m với số cột n | Cấp phát pointer sai kích thước | CSR có m+1 pointer; CSC có n+1 |
| Quên pointer cuối bằng z | Đọc thiếu hoặc vượt mảng | Kiểm tra row_ptr[m] == z, col_ptr[n] == z |
| Cho rằng pointer luôn tăng nghiêm ngặt | Không xử lý được hàng/cột rỗng | Pointer chỉ cần không giảm |
| Không gộp tọa độ trùng | Một ô có nhiều bản ghi, phép toán dễ đếm sai | Cộng duplicate theo quy ước |
| Giữ explicit zero ngoài ý muốn | Tăng z và chi phí không cần thiết | Loại zero sau khi gộp nếu semantics cho phép |
| Dùng CSR cho thao tác cột dày đặc | Phải quét nhiều hàng | Chọn CSC hoặc thêm chỉ mục cột |
| Dùng CSC cho thao tác hàng dày đặc | Truy cập hàng kém thuận tiện | Chọn CSR |
| Nghĩ thêm phần tử vào CSR luôn O(1) | Có thể phải dịch và xây lại mảng | Dùng COO để nhập rồi chuyển |
| Bỏ qua kiểu chỉ số | Tràn index khi ma trận lớn | Chọn 32-bit/64-bit theo z, m, n |
| Nghĩ sparse luôn nhỏ hơn dense | Metadata có thể vượt phần tiết kiệm | Tính bộ nhớ thực tế và mật độ |

**Quy trình chọn:**
1. Đếm m, n và z; tính mật độ z/(m*n) nếu tích m×n không tràn.
2. Xác định thao tác chính: nhập dữ liệu, duyệt hàng, duyệt cột, nhân vector hay cập nhật.
3. Dùng COO khi dữ liệu đến dưới dạng tọa độ hoặc còn đang xây dựng.
4. Chuyển sang CSR nếu phần lớn phép toán duyệt hàng hoặc tính A×x.
5. Chuyển sang CSC nếu phần lớn phép toán duyệt cột hoặc tính xᵀA.
6. Chọn độ rộng chỉ số đủ biểu diễn chỉ số hàng, cột và tổng z.
7. Chuẩn hóa duplicate và explicit zero theo semantics của bài toán.
8. Đo bộ nhớ và thời gian trên workload thật; nếu ma trận dày, cân nhắc dense.

**Câu hỏi tự kiểm tra:**
1. Khi nào ma trận được gọi là thưa?
2. COO lưu thông tin của một phần tử khác 0 bằng những trường nào?
3. CSR dùng ba mảng nào và một hàng được xác định ra sao?
4. Vì sao row_ptr có m+1 phần tử?
5. CSC khác CSR ở chiều nén và mảng pointer như thế nào?
6. Vì sao pointer có thể chứa hai giá trị liên tiếp bằng nhau?
7. Tại sao CSR thuận tiện cho A×x?
8. Tại sao CSC thuận tiện cho xᵀA?
9. Chuyển COO sang CSR cần những bước nào?
10. Chuyển CSR sang CSC có thể thực hiện trong O(m+n+z) như thế nào?
11. Vì sao cần gộp duplicate coordinates?
12. Khi nào explicit zero có thể được loại bỏ?
13. Bộ nhớ COO, CSR, CSC phụ thuộc m, n, z và độ rộng chỉ số ra sao?
14. Vì sao sparse representation có thể tốn hơn dense với ma trận ít thưa?
15. Nếu workload vừa duyệt hàng vừa duyệt cột nhiều, nên cân nhắc lựa chọn nào?

**Ghi nhớ:** COO lưu trực tiếp (row, col, value) và thuận tiện để xây dựng; CSR nhóm phần tử theo hàng với row_ptr, col_idx, values; CSC nhóm theo cột với col_ptr, row_idx, values. CSR phù hợp cho row traversal và A×x, CSC phù hợp cho column traversal và xᵀA. Cả hai dùng O(z+m) hoặc O(z+n) bộ nhớ chỉ số/giá trị, trong khi COO dùng O(z) bộ ba. Hãy kiểm tra pointer, miền chỉ số, duplicate coordinates và explicit zeros trước khi tính toán, đồng thời so sánh chi phí thực tế với dense matrix.

