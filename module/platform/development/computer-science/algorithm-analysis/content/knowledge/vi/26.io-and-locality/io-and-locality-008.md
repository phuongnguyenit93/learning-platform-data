# Bố trí dữ liệu liên tiếp, theo khối và theo cấu trúc đệ quy

Hiệu năng của một thuật toán phụ thuộc vào thứ tự truy cập dữ liệu và cách dữ liệu được đặt trong bộ nhớ. Hai thuật toán thực hiện cùng số phép tính có thể có thời gian rất khác nhau nếu một thuật toán đọc các phần tử liên tiếp còn thuật toán kia liên tục nhảy giữa những vùng nhớ xa nhau. **Bố trí dữ liệu** (data layout) quyết định những phần tử nào nằm gần nhau, được chuyển cùng một khối và có thể được tái sử dụng trong cache.

Ba cách bố trí thường gặp là liên tiếp, theo khối và theo cấu trúc đệ quy. Bố trí liên tiếp phù hợp với quét tuần tự; bố trí theo khối gom những phần tử thường được dùng cùng nhau; bố trí đệ quy chia dữ liệu thành các vùng lồng nhau để khai thác nhiều cấp bộ nhớ mà không nhất thiết phải biết kích thước cache. Bài học này liên hệ các cách bố trí đó với số lần truyền khối và ví dụ trên mảng, ma trận, bản ghi và cây tìm kiếm.

## 1. Vì sao vị trí dữ liệu ảnh hưởng đến thời gian chạy?

CPU thường truy cập dữ liệu qua nhiều cấp bộ nhớ. Khi chương trình cần một địa chỉ chưa có trong cache, hệ thống phải lấy một dòng cache hoặc một khối dữ liệu từ cấp bộ nhớ thấp hơn. Vì thế, một lần đọc một phần tử có thể kéo theo việc chuyển cả nhóm phần tử lân cận.

Trong mô hình I/O ngoài (external-memory model), ta thường dùng hai tham số:

- \(M\): dung lượng bộ nhớ nhanh, tính bằng số từ máy có thể giữ cùng lúc.
- \(B\): số từ máy được chuyển trong một lần truyền khối giữa bộ nhớ chậm và bộ nhớ nhanh.

Chi phí I/O được đo bằng số khối được đọc hoặc ghi. Với một mảng gồm \(N\) phần tử liên tiếp, quét từ đầu đến cuối cần:

\[
\Theta\left(1+\frac{N}{B}\right)
\]

lần truyền khối. Một lần lấy khối có thể phục vụ nhiều lần đọc tiếp theo, nên truy cập tuần tự tận dụng được tính cục bộ không gian.

Nếu thuật toán truy cập các phần tử ở những khối khác nhau theo thứ tự khó dự đoán, mỗi lần truy cập có thể gây một lần nạp khối riêng. Khi đó, cùng \(N\) lần đọc có thể cần gần \(\Theta(N)\) lần truyền thay vì \(\Theta(N/B)\).

## 2. Bố trí liên tiếp

Trong bố trí liên tiếp, các phần tử được lưu cạnh nhau trong không gian địa chỉ. Với mảng một chiều có phần tử kích thước \(s\) byte, địa chỉ phần tử thứ \(i\) có dạng:

\[
\operatorname{addr}(A[i])=\operatorname{base}(A)+i\cdot s.
\]

Địa chỉ được tính trực tiếp từ chỉ số, không cần lần theo con trỏ. Khi duyệt \(A[0],A[1],\ldots,A[N-1]\), phần tử tiếp theo thường nằm ngay trong dòng cache hiện tại hoặc dòng kế tiếp.

### 2.1. Quét tuần tự và truy cập theo bước nhảy

Ví dụ quét tuần tự:

~~~text
sum = 0
for i = 0 .. N-1:
    sum += A[i]
~~~

Nếu một khối chứa \(B\) phần tử, chương trình có thể dùng gần như toàn bộ các phần tử trong khối trước khi chuyển sang khối tiếp theo. Số I/O là \(\Theta(1+N/B)\).

Ngược lại, nếu chương trình đọc \(A[0],A[B],A[2B],\ldots\), mỗi lần đọc có thể chạm một khối mới. Khi khoảng cách đủ lớn để các địa chỉ rơi vào những khối khác nhau, số I/O có thể tăng lên \(\Theta(N)\) cho \(N\) lần truy cập. Đây là lý do truy cập theo bước nhảy lớn thường kém hiệu quả hơn quét tuần tự.

### 2.2. Bố trí mảng cấu trúc và cấu trúc mảng

Với dữ liệu gồm nhiều trường, có hai cách tổ chức phổ biến:

- **Array of Structures (AoS):** lưu liên tiếp các bản ghi, mỗi bản ghi chứa tất cả trường của một đối tượng.
- **Structure of Arrays (SoA):** lưu riêng từng trường thành một mảng liên tiếp.

Giả sử mỗi điểm có tọa độ \(x,y,z\). AoS đặt \((x_i,y_i,z_i)\) cạnh nhau; cách này thuận tiện khi xử lý toàn bộ một điểm. SoA đặt mọi \(x_i\) liên tiếp, rồi mọi \(y_i\), rồi mọi \(z_i\); cách này thuận lợi khi một vòng lặp chỉ cần xử lý tọa độ \(x\) của nhiều điểm.

Không có cách bố trí tốt nhất cho mọi tác vụ. Hãy chọn theo nhóm trường mà thuật toán thường truy cập cùng nhau.

## 3. Bố trí ma trận theo hàng và theo cột

Ma trận hai chiều cũng phải được ánh xạ thành một vùng nhớ một chiều. Với ma trận \(r\times c\), hai quy ước phổ biến là:

- **Row-major:** các phần tử trên cùng một hàng nằm liên tiếp.
- **Column-major:** các phần tử trên cùng một cột nằm liên tiếp.

Với row-major, chỉ số phần tử có thể ánh xạ theo:

\[
\operatorname{offset}(A[i,j])=i\cdot c+j.
\]

Với column-major:

\[
\operatorname{offset}(A[i,j])=j\cdot r+i.
\]

Nếu ma trận được lưu row-major, vòng lặp tăng \(j\) ở vòng trong sẽ đọc các phần tử liên tiếp:

~~~text
for i = 0 .. r-1:
    for j = 0 .. c-1:
        use A[i][j]
~~~

Đảo thứ tự hai vòng lặp khiến mỗi bước ở vòng trong nhảy khoảng \(c\) phần tử. Khi hàng dài hơn nhiều so với số phần tử trong một khối cache, cách duyệt theo cột có thể gây nhiều lần nạp khối hơn đáng kể.

Điều này không có nghĩa row-major luôn tốt hơn column-major. Với dữ liệu lưu column-major, duyệt cột liên tiếp mới là cách tận dụng locality. Thuật toán nên phối hợp thứ tự vòng lặp với quy ước bố trí dữ liệu.

## 4. Bố trí theo khối

Bố trí theo khối (blocked layout) chia dữ liệu thành các nhóm có kích thước phù hợp với đơn vị truyền hoặc vùng cache. Thay vì chỉ lưu một chuỗi dài, ta tổ chức các phần tử thành các block, tile hoặc chunk. Mục tiêu là những phần tử được dùng gần nhau về thời gian cũng nằm gần nhau trong bộ nhớ.

### 4.1. Mảng chia thành chunk

Một dãy động có thể được chia thành nhiều chunk, mỗi chunk chứa một số phần tử liên tiếp. Khi xử lý một đoạn, chương trình làm việc trên một chunk trước khi chuyển sang chunk khác. Cách này hữu ích khi:

- Dữ liệu tăng dần và không muốn mỗi lần mở rộng phải di chuyển toàn bộ mảng.
- Các thao tác thường tập trung vào một đoạn hoặc một nhóm phần tử.
- Muốn giảm số lần cấp phát nhỏ và cải thiện locality so với cấu trúc liên kết có các nút phân tán.

Kích thước chunk quá nhỏ làm tăng chi phí quản lý và số lần chuyển vùng nhớ. Chunk quá lớn có thể làm lãng phí cache khi chỉ một phần nhỏ được sử dụng.

### 4.2. Ma trận chia thành tile

Với ma trận, ta chia các hàng và cột thành những tile kích thước \(t\times t\). Mỗi tile gom một vùng con mà thuật toán có thể xử lý nhiều lần trước khi chuyển sang vùng khác.

Một vòng lặp duyệt tile có dạng:

~~~text
for ii = 0 .. n-1 step t:
    for jj = 0 .. n-1 step t:
        process tile A[ii:ii+t, jj:jj+t]
~~~

Nếu một tile chiếm \(t^2\) phần tử, ta chọn \(t\) sao cho các tile đang hoạt động cùng dữ liệu phụ trợ vừa trong bộ nhớ nhanh. Nếu mỗi phần tử dùng một từ máy, một tile cần khoảng \(t^2\) từ; trong thực tế phải dành chỗ cho nhiều tile, biến tạm và ngăn xếp.

### 4.3. Ví dụ nhân ma trận có blocking

Khi nhân \(C=A\cdot B\), mỗi phần tử \(C[i,j]\) dùng nhiều phần tử của hàng \(A[i,*]\) và cột \(B[*,j]\). Nếu xử lý từng phép nhân mà không giữ dữ liệu trong cache, các hàng và cột có thể phải được nạp lại nhiều lần.

Phiên bản chia khối tổ chức phép tính theo ba chỉ số tile:

~~~text
for ii = 0 .. n-1 step t:
    for jj = 0 .. n-1 step t:
        for kk = 0 .. n-1 step t:
            for i in tile(ii):
                for k in tile(kk):
                    x = A[i][k]
                    for j in tile(jj):
                        C[i][j] += x * B[k][j]
~~~

Trong một lượt xử lý, chương trình tái sử dụng tile của \(A\), \(B\) và \(C\) nhiều lần. Nếu ba tile hoạt động cùng lúc vừa trong cache, dữ liệu được nạp một lần rồi dùng cho nhiều phép tính.

Trong mô hình I/O lý tưởng, với ma trận vuông kích thước \(n\times n\), bộ nhớ nhanh chứa \(M\) từ và khối có \(B\) từ, chọn tile có cạnh cỡ \(\sqrt M\) cho cận I/O điển hình:

\[
O\left(\frac{n^3}{B\sqrt M}+\frac{n^2}{B}\right),
\]

với điều kiện bộ nhớ đủ chứa một số tile cùng lúc. Cận này cho thấy bố trí và tái sử dụng theo khối có thể giảm đáng kể số lần chuyển dữ liệu so với cách tính không kiểm soát locality.

## 5. Bố trí theo cấu trúc đệ quy

Bố trí đệ quy (recursive layout) chia dữ liệu thành các vùng con, rồi tiếp tục chia từng vùng cho đến khi đạt kích thước cơ sở. Các vùng con được đặt liên tiếp theo thứ tự đệ quy. Nhờ đó, những phần tử thuộc cùng một vùng con ở nhiều mức phân hoạch có xu hướng nằm gần nhau.

Với ma trận vuông, có thể chia ma trận thành bốn góc phần tư:

\[
A=
\begin{bmatrix}
A_{00}&A_{01}\\
A_{10}&A_{11}
\end{bmatrix}.
\]

Ta lưu \(A_{00}\), rồi \(A_{01}\), \(A_{10}\), \(A_{11}\), mỗi vùng lại được bố trí theo cùng quy tắc. Khi vùng con đủ nhỏ, lưu các phần tử của nó liên tiếp theo hàng.

~~~text
Place(region):
    if region is small:
        store region contiguously
        return

    split region into four subregions
    Place(top-left)
    Place(top-right)
    Place(bottom-left)
    Place(bottom-right)
~~~

Một thuật toán truy cập đệ quy phù hợp với cách bố trí này có thể xử lý trọn một vùng con trước khi chuyển sang vùng khác. Khi vùng con vừa trong cache, phần dữ liệu đó được tái sử dụng mà không cần lập trình viên chọn một kích thước tile cố định.

### 5.1. Bố trí đệ quy và cache-oblivious

Một bố trí hoặc thuật toán **cache-oblivious** không cần biết trước dung lượng cache \(M\) hay kích thước khối \(B\). Thay vì chọn một tile cố định, nó chia bài toán đệ quy cho đến khi các vùng con đủ nhỏ để nằm trong một cấp bộ nhớ nào đó.

Trong mô hình ideal-cache, các phân tích cache-oblivious thường dùng giả thiết tall-cache, chẳng hạn \(M=\Omega(B^2)\), để chứng minh cận I/O cho một số bài toán. Một bố trí đệ quy tốt có thể tận dụng nhiều cấp cache mà không phải cấu hình riêng cho từng cấp.

Ví dụ khác là bố trí van Emde Boas cho cây tìm kiếm nhị phân. Cây được chia đệ quy thành phần trên và các cụm con, sau đó các cụm được lưu theo thứ tự đệ quy. Một đường tìm kiếm đi qua các vùng nhỏ dần, giúp gom những nút thường được thăm cùng nhau vào ít khối hơn so với một số bố trí cây đơn giản.

Cache-oblivious không đồng nghĩa với không có chi phí phụ. Tính chỉ số, chia vùng và điều khiển đệ quy vẫn tốn CPU; bố trí đệ quy cũng có thể làm việc tính địa chỉ phức tạp hơn so với mảng phẳng.

## 6. So sánh ba cách bố trí

| Cách bố trí | Cách tổ chức | Phù hợp khi | Hạn chế chính |
|---|---|---|---|
| Liên tiếp | Phần tử nằm cạnh nhau theo một thứ tự | Quét tuần tự, xử lý một chiều, duyệt trường liên tục | Truy cập theo bước nhảy hoặc mẫu nhiều chiều có thể kém locality |
| Theo khối | Gom phần tử thành chunk hoặc tile | Tái sử dụng một vùng dữ liệu, ma trận, trang dữ liệu | Cần chọn kích thước khối và quản lý ranh giới |
| Đệ quy | Chia vùng thành các vùng con lồng nhau | Thuật toán chia để trị, nhiều cấp cache, cây tìm kiếm | Cấu trúc và phép tính địa chỉ phức tạp hơn |

Ba cách này không loại trừ nhau. Một hệ thống có thể lưu các tile liên tiếp, rồi sắp xếp các tile theo thứ tự đệ quy. Bên trong mỗi tile, phần tử vẫn được lưu row-major. Thiết kế tốt thường kết hợp nhiều cấp: thứ tự đệ quy giữa các vùng lớn, block ở cấp trung gian và mảng liên tiếp ở vùng cơ sở.

## 7. Chọn cách bố trí theo mẫu truy cập

Khi thiết kế cấu trúc dữ liệu, hãy bắt đầu từ các thao tác thường xuyên nhất:

- Nếu thường đọc toàn bộ phần tử theo thứ tự, ưu tiên mảng liên tiếp.
- Nếu một nhóm phần tử được đọc và ghi lặp lại cùng nhau, gom chúng vào một block.
- Nếu thuật toán xử lý các vùng con lồng nhau hoặc cần hoạt động tốt trên nhiều cấp cache, cân nhắc bố trí đệ quy.
- Nếu chỉ một số trường của bản ghi được quét qua hàng triệu đối tượng, cân nhắc SoA.
- Nếu truy vấn tìm kiếm đi theo đường từ gốc xuống cây, cân nhắc bố trí cây gom các nút trên đường tìm kiếm vào ít khối.

Không nên chọn bố trí chỉ dựa trên một thao tác đơn lẻ. Ví dụ, SoA có thể giúp quét một trường nhưng làm việc lấy toàn bộ một đối tượng phức tạp hơn. Tương tự, tile lớn có thể tăng tái sử dụng nhưng làm giảm số tile có thể giữ trong cache.

## 8. Những yếu tố thực tế cần tính đến

Phân tích theo khối là mô hình hữu ích, nhưng triển khai thực tế còn phụ thuộc:

1. **Căn chỉnh (alignment):** vùng dữ liệu nên được căn theo ranh giới dòng cache hoặc trang nhớ khi điều đó có ích.
2. **Kích thước phần tử:** một block chứa số phần tử khác nhau tùy kích thước kiểu dữ liệu.
3. **Nhiều cấp cache:** block phù hợp với L1 có thể không phù hợp với L2 hoặc cache cuối.
4. **Tiền nạp (prefetch):** truy cập tuần tự giúp phần cứng dự đoán và nạp dữ liệu trước; truy cập nhảy khó dự đoán hơn.
5. **Bộ nhớ ảo và trang:** locality kém có thể làm tăng cả cache miss lẫn page fault khi dữ liệu lớn.
6. **Chi phí quản lý:** chunk, tile và vùng đệ quy cần metadata, tính chỉ số hoặc xử lý phần biên.

Vì vậy, cận I/O giải thích xu hướng và giới hạn thuật toán, còn benchmark trên phần cứng mục tiêu giúp đo tác động của cache, TLB, prefetch và compiler.

## 9. Cách phân tích một bố trí dữ liệu

Khi so sánh hai cách bố trí, có thể thực hiện theo trình tự:

1. Xác định số phần tử, kích thước mỗi phần tử và thứ tự truy cập thực tế.
2. Xác định \(B\), số phần tử mỗi khối, và \(M\), dung lượng vùng nhớ nhanh theo mô hình đang dùng.
3. Đếm số khối khác nhau cần chạm khi quét hoặc xử lý một vùng.
4. Xác định dữ liệu nào được tái sử dụng trước khi bị đẩy khỏi cache.
5. Với bố trí theo khối, kiểm tra tổng kích thước các tile hoạt động cùng lúc có vừa bộ nhớ nhanh không.
6. Với bố trí đệ quy, tìm kích thước mức đệ quy tại đó một vùng con vừa cache và tính số lần nạp vùng.
7. Đo thực nghiệm theo cùng dữ liệu, cùng thứ tự thao tác và cùng môi trường để kiểm tra cận lý thuyết.

Bố trí liên tiếp khai thác việc chuyển cả dòng dữ liệu; bố trí theo khối khai thác tái sử dụng trong một vùng; bố trí đệ quy tạo các vùng lồng nhau để tận dụng nhiều cấp bộ nhớ. Chọn đúng cách bố trí giúp giảm số lần truyền dữ liệu và cải thiện locality mà không cần thay đổi bản chất phép tính của thuật toán.
