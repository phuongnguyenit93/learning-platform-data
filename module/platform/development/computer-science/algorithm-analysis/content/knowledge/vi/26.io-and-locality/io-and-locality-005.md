# Chi phí tìm kiếm theo trang trong cây B và B+

Khi dữ liệu lớn hơn bộ nhớ chính, chi phí quan trọng của một phép tìm kiếm thường không phải số phép so sánh mà là số trang dữ liệu phải đọc từ thiết bị lưu trữ. Một cây tìm kiếm nhị phân có thể cần nhiều lần truy cập nút rời rạc; nếu mỗi nút nằm trên một trang khác nhau, đường tìm kiếm gây ra nhiều lần đọc trang. Cây B và cây B+ giảm số lần đọc đó bằng cách đặt nhiều khóa và nhiều con trỏ con trong cùng một trang.

Cây B cho phép khóa và bản ghi hoặc con trỏ bản ghi xuất hiện ở cả nút trong lẫn nút lá. Cây B+ giữ khóa phân cách ở nút trong, còn bản ghi hoặc con trỏ đến bản ghi được lưu ở lá; các lá thường được nối với nhau để quét theo thứ tự. Vì nút trong của cây B+ không phải mang toàn bộ dữ liệu bản ghi, chúng thường có fanout lớn hơn, từ đó có thể giảm chiều cao cây. Đổi lại, tìm kiếm một khóa trong cây B+ luôn đi xuống lá để lấy bản ghi.

Để phân tích đúng, ta cần tách số lần chuyển trang (I/O) khỏi số phép so sánh CPU, tính fanout từ kích thước trang và kích thước khóa/con trỏ, rồi xét chiều cao cây, cache, tìm kiếm khoảng và cách dữ liệu bản ghi được bố trí. Bài học này xây dựng mô hình đó và dùng ví dụ số để ước lượng chi phí tìm kiếm trong cây B và B+.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích mô hình I/O ngoài bộ nhớ và vì sao trang là đơn vị chi phí.
- Phân biệt số lần đọc trang với số phép so sánh trong nút.
- Tính fanout gần đúng từ kích thước trang, khóa, con trỏ và phần tiêu đề.
- Giải thích vì sao cây B và B+ có chiều cao logarithm theo fanout.
- Phân biệt cách lưu bản ghi ở cây B và cây B+.
- Ước lượng I/O cho tìm kiếm một khóa.
- Tính chi phí quét một khoảng khóa trong cây B+.
- Phân tích ảnh hưởng của cache, buffer pool và tính cục bộ.
- Phân biệt chi phí đọc trang chỉ mục với chi phí đọc trang dữ liệu.
- Nhận biết các giả định có thể làm thay đổi cận I/O.

## 2. Mô hình I/O ngoài bộ nhớ

### 2.1. Trang là đơn vị truyền dữ liệu

Trong mô hình RAM cơ bản, ta thường đếm phép toán trên từng phần tử. Nhưng khi dữ liệu nằm trên SSD, HDD hoặc một tầng lưu trữ khác, hệ thống thường đọc và ghi theo khối hoặc trang.

Gọi:

- \(P\): kích thước một trang, tính bằng byte.
- \(M\): dung lượng bộ nhớ đệm, tính bằng số trang.
- \(N\): số bản ghi hoặc khóa được lập chỉ mục.
- \(B\): số phần tử tối đa có thể chứa trong một trang, nếu mọi phần tử có cùng kích thước.

Một lần đọc một trang từ tầng lưu trữ vào bộ nhớ được tính là một I/O đọc. Một lần ghi một trang được tính là một I/O ghi. Trong phân tích tìm kiếm chỉ đọc, ta chủ yếu đếm số trang phải đọc.

Ở đây \(P\) là kích thước trang theo byte. Trong một số tài liệu external-memory, ký hiệu \(B\) được dùng cho số phần tử mỗi block; cần kiểm tra quy ước trước khi thay ký hiệu vào công thức.

### 2.2. Vì sao không chỉ đếm phép so sánh?

Giả sử một thuật toán thực hiện 20 phép so sánh, nhưng mỗi phép so sánh cần đọc một trang khác nhau. Nó có thể gây 20 I/O.

Một thuật toán khác thực hiện 100 phép so sánh trong vài trang đã nạp vào RAM. Nó có thể chỉ gây 3 I/O.

Khi độ trễ đọc trang lớn hơn nhiều so với phép so sánh trong bộ nhớ, thuật toán thứ hai có thể nhanh hơn đáng kể dù làm nhiều phép so sánh hơn.

Do đó cần báo cáo riêng:

\[
\text{Chi phí I/O}=\text{số trang được truyền},
\]

và:

\[
\text{Chi phí CPU}=\text{số phép so sánh, tính toán và điều khiển}.
\]

### 2.3. Đọc trang và cache hit

Nếu trang cần tìm đã nằm trong buffer pool hoặc cache, thuật toán không cần đọc nó từ thiết bị lưu trữ trong lần truy cập đó. Một mô hình đơn giản phân biệt:

- Cache hit: truy cập trang đã có trong bộ nhớ.
- Cache miss: phải đọc trang từ tầng lưu trữ.
- Dirty page: trang đã bị sửa và có thể cần ghi lại khi bị đẩy khỏi cache.

Phân tích I/O lạnh thường giả định các trang trên đường tìm kiếm chưa nằm trong cache. Phân tích hệ thống thực tế cần xét xác suất hit, chính sách thay thế và tập trang được giữ thường trực.

## 3. Cây B và cây B+ lưu dữ liệu như thế nào?

### 3.1. Cây B

Cây B là cây tìm kiếm cân bằng nhiều nhánh. Một nút có thể chứa nhiều khóa đã sắp xếp và nhiều con trỏ đến nút con. Trong biến thể lưu bản ghi trực tiếp, một khóa cùng bản ghi hoặc con trỏ bản ghi có thể nằm ở nút trong hoặc nút lá.

Nếu một nút chứa các khóa:

\[
k_1<k_2<\cdots<k_r,
\]

thì nó có tối đa \(r+1\) con trỏ con. Các khoảng khóa được phân chia bởi các khóa trong nút:

- Con đầu chứa khóa nhỏ hơn \(k_1\).
- Con giữa thứ i chứa khóa giữa hai khóa phân cách liên tiếp.
- Con cuối chứa khóa lớn hơn \(k_r\).

Tìm kiếm so sánh khóa cần tìm với các khóa trong nút, rồi chọn một nhánh hoặc dừng nếu tìm thấy bản ghi ngay trong nút.

### 3.2. Cây B+

Cây B+ cũng là cây tìm kiếm cân bằng nhiều nhánh, nhưng phân tách rõ hai vai trò:

- Nút trong chứa khóa phân cách và con trỏ đến nút con.
- Nút lá chứa các khóa dữ liệu cùng bản ghi hoặc con trỏ đến bản ghi.
- Các nút lá thường liên kết tuần tự với nhau.

Một khóa phân cách trong nút trong có thể được sao chép từ khóa ở lá. Vì vậy, khóa xuất hiện ở nút trong không nhất thiết là nơi lưu bản ghi tương ứng.

Khi tìm khóa trong cây B+, thuật toán đi qua các nút trong đến một nút lá, rồi kiểm tra khóa tại lá. Ngay cả khi khóa phân cách bằng khóa truy vấn, thuật toán vẫn phải đến lá theo quy ước định tuyến của cây.

### 3.3. So sánh cấu trúc

| Đặc điểm | Cây B | Cây B+ |
|---|---|---|
| Khóa ở nút trong | Có | Có, làm khóa phân cách |
| Bản ghi dữ liệu | Có thể ở nút trong và lá | Ở lá |
| Tìm khóa thành công | Có thể dừng ở nút trong hoặc lá | Đi đến lá |
| Nút trong chứa payload bản ghi | Có thể có | Thường không |
| Fanout nút trong | Có thể thấp hơn nếu payload lớn | Thường cao hơn |
| Quét theo thứ tự | Có thể thực hiện qua phép duyệt cây | Thuận tiện nhờ liên kết lá |
| Tìm kiếm khoảng | Cần duyệt theo thứ tự trong cây | Thường hiệu quả với quét lá liên tiếp |

Các triển khai cụ thể có thể dùng biến thể về con trỏ bản ghi, khóa lặp, cách nén khóa và cách liên kết lá. Khi tính fanout, phải dùng layout thực tế của triển khai.

## 4. Tính fanout từ kích thước trang

Fanout là số nhánh con tối đa của một nút trong. Fanout càng lớn thì mỗi mức cây phân chia được càng nhiều khoảng khóa.

### 4.1. Layout nút trong của cây B

Giả sử một trang nút trong có:

- Phần tiêu đề kích thước \(H\) byte.
- Mỗi khóa chiếm \(K\) byte.
- Mỗi con trỏ bản ghi hoặc payload tham chiếu chiếm \(D\) byte.
- Mỗi con trỏ nút con chiếm \(C\) byte.

Nếu nút có r khóa và r+1 con trỏ con, một layout minh họa cần:

\[
H+r(K+D)+(r+1)C\le P.
\]

Suy ra:

\[
r(K+D+C)\le P-H-C.
\]

Số khóa tối đa gần đúng là:

\[
r_{\max}
=
\left\lfloor
\frac{P-H-C}{K+D+C}
\right\rfloor.
\]

Số con tối đa là:

\[
F_B=r_{\max}+1.
\]

Công thức chỉ là mô hình layout đơn giản. Nếu nút lưu slot array, checksum, prefix nén, con trỏ sibling hoặc metadata khác, phải đưa chúng vào H hoặc kích thước mỗi entry.

### 4.2. Layout nút trong của cây B+

Nút trong B+ chỉ cần khóa phân cách và con trỏ con trong mô hình cơ bản:

\[
H+rK+(r+1)C\le P.
\]

Do đó:

\[
r_{\max}^{+}
=
\left\lfloor
\frac{P-H-C}{K+C}
\right\rfloor,
\]

và:

\[
F_{B^+}=r_{\max}^{+}+1.
\]

Không phải lưu payload bản ghi trong nút trong nên \(F_{B^+}\) thường lớn hơn fanout nút trong của cây B có payload lớn.

### 4.3. Sức chứa lá

Với nút lá, giả sử mỗi entry gồm khóa K byte và con trỏ bản ghi R byte. Nếu trang có phần tiêu đề H và không xét overhead khác, số entry tối đa gần đúng:

\[
L=
\left\lfloor
\frac{P-H}{K+R}
\right\rfloor.
\]

Nếu bản ghi được lưu trực tiếp trong lá, thay R bằng kích thước payload bản ghi. Nếu bản ghi có độ dài biến thiên, sức chứa không còn là một số nguyên cố định; cần dùng kích thước trung bình hoặc phân tích theo byte thực tế.

### 4.4. Ví dụ tính fanout

Giả sử:

- Trang có \(P=4096\) byte.
- Header dùng \(H=64\) byte.
- Khóa phân cách có \(K=16\) byte.
- Con trỏ con có \(C=8\) byte.
- Tham chiếu bản ghi có \(D=8\) byte.

Với nút trong cây B:

\[
r_{\max}
=
\left\lfloor
\frac{4096-64-8}{16+8+8}
\right\rfloor
=
\left\lfloor\frac{4024}{32}\right\rfloor
=125.
\]

Fanout tối đa:

\[
F_B=126.
\]

Với nút trong B+:

\[
r_{\max}^{+}
=
\left\lfloor
\frac{4096-64-8}{16+8}
\right\rfloor
=
\left\lfloor\frac{4024}{24}\right\rfloor
=167.
\]

Fanout tối đa:

\[
F_{B^+}=168.
\]

Đây là ví dụ tính theo layout giả định. Cây thật có thể có fanout thấp hơn do trang không đầy, metadata, nén, khóa độ dài biến thiên hoặc chính sách phân chia.

## 5. Chiều cao cây và số trang trên đường tìm kiếm

### 5.1. Cây cân bằng

Cây B và B+ duy trì các nút lá ở cùng độ sâu. Mỗi nút trong có số con bị chặn trên bởi fanout tối đa và bị chặn dưới bởi một mức occupancy tối thiểu, ngoại trừ một số trường hợp đặc biệt ở gốc.

Gọi:

- \(F_{\max}\): fanout tối đa.
- \(F_{\min}\): fanout tối thiểu của nút trong không phải gốc.
- \(h\): số cạnh từ gốc đến lá.
- \(N\): số khóa hoặc bản ghi được lập chỉ mục.

Một cây đầy có thể chứa số lượng khóa tăng theo lũy thừa của \(F_{\max}\) theo h. Ngược lại, occupancy tối thiểu bảo đảm số khóa vẫn tăng ít nhất theo lũy thừa của \(F_{\min}\). Vì vậy:

\[
h=\Theta(\log_{F}N)
\]

khi fanout tối thiểu và tối đa cùng bậc F.

Với quy tắc chia đôi phổ biến, fanout tối thiểu là một hằng số tỷ lệ với fanout tối đa, nên có thể viết gọn:

\[
h=O(\log_F N).
\]

Ở đây F phải đại diện cho fanout thực tế hoặc mức occupancy được bảo đảm, không chỉ là fanout tối đa trong trang đầy.

### 5.2. Vì sao fanout lớn giảm chiều cao?

Mỗi mức cây nhân số khoảng khóa được phân chia. Nếu mỗi nút có khoảng 100 nhánh, chỉ vài mức có thể bao phủ hàng triệu khóa.

Cây tìm kiếm nhị phân có fanout 2 và chiều cao logarithm cơ số 2. Cây B/B+ có fanout lớn hơn nhiều, nên chiều cao theo số trang nhỏ hơn đáng kể.

Điểm cốt lõi không phải là giảm số lần so sánh xuống bằng số mức, mà là gom nhiều quyết định so sánh vào một trang đã được đọc.

### 5.3. Gốc và occupancy

Gốc thường được phép có ít con hơn các nút trong khác. Nếu cây chỉ có một nút gốc cũng là lá, chiều cao bằng 0 cạnh nhưng tìm kiếm vẫn cần đọc một trang nếu trang chưa ở cache.

Khi tính chiều cao chính xác, cần xử lý riêng:
- Cây rỗng.
- Gốc đồng thời là lá.
- Gốc có ít nhất hai con khi cây có nhiều mức.
- Mức occupancy tối thiểu của nút không phải gốc.

Với phân tích tiệm cận, các ngoại lệ này chỉ thay đổi hằng số.

## 6. Chi phí I/O của tìm kiếm một khóa

### 6.1. Tìm kiếm lạnh

Giả sử:

- Gốc chưa nằm trong buffer pool.
- Mỗi nút nằm trên một trang riêng.
- Không có trang nào trên đường tìm kiếm được cache sẵn.
- Tìm kiếm đi từ gốc xuống lá.

Nếu cây có h+1 mức trang trên đường gốc đến lá, số lần đọc trang là:

\[
\boxed{Q_{\mathrm{read}}=h+1.}
\]

Vì \(h=\Theta(\log_F N)\), ta có:

\[
\boxed{Q_{\mathrm{read}}=\Theta(\log_F N).}
\]

Đây là số I/O đọc trang cho một đường tìm kiếm lạnh trong mô hình cơ bản.

### 6.2. Cây B

Trong cây B, nếu khóa được tìm thấy ở nút trong, thuật toán có thể dừng trước khi đến lá. Nếu khóa không có trong cây, hoặc khóa nằm ở lá, đường tìm kiếm có thể đi đến lá.

Do đó:

- Tìm thành công có thể dùng ít hơn h+1 trang.
- Tìm thất bại thường cần đi đến lá để xác định khoảng chứa khóa.
- Cận xấu nhất vẫn là \(O(\log_F N)\) I/O.

### 6.3. Cây B+

Trong cây B+, bản ghi nằm ở lá. Tìm kiếm một khóa phải theo các khóa phân cách xuống lá rồi kiểm tra tại đó.

Trong trường hợp lạnh:

\[
Q_{B^+}=h+1
\]

lần đọc trang, nếu tính cả trang gốc và trang lá.

Nếu trang gốc đã được giữ trong cache, số lần đọc từ tầng lưu trữ giảm một. Nếu một số mức trên cũng được cache, ta chỉ trả I/O cho các trang bị cache miss.

### 6.4. So sánh điểm tìm kiếm

| Tình huống | Cây B | Cây B+ |
|---|---|---|
| Khóa nằm ở nút trong | Có thể dừng sớm | Không; tiếp tục xuống lá |
| Khóa nằm ở lá | Đọc theo đường đến lá | Đọc theo đường đến lá |
| Khóa không tồn tại | Thường đi đến lá | Đi đến lá |
| Cận I/O xấu nhất | \(O(\log_F N)\) | \(O(\log_F N)\) |
| Fanout nút trong | Có thể thấp hơn do payload | Thường cao hơn |

Không thể kết luận cây nào luôn dùng ít I/O hơn cho mọi truy vấn thành công. Cây B có thể dừng sớm; B+ thường có fanout lớn hơn và có lợi cho truy vấn khoảng. Cần so sánh workload và layout thực tế.

## 7. Chi phí CPU bên trong một trang

Một lần đọc trang có thể chứa hàng chục hoặc hàng trăm khóa. Sau khi trang vào RAM, thuật toán phải tìm vị trí khóa trong nút.

Nếu nút có F nhánh:

- Quét tuyến tính có thể dùng \(O(F)\) phép so sánh.
- Tìm kiếm nhị phân trong mảng khóa có thể dùng \(O(\log F)\) phép so sánh.
- Một số triển khai dùng tìm kiếm SIMD hoặc layout cache-aware để giảm hằng số.

Nếu tìm kiếm nhị phân trong mỗi nút, tổng số phép so sánh có cận:

\[
O(h\log F)=O(\log N)
\]

khi F được xem là tham số phù hợp và \(h=\Theta(\log_F N)\).

Số I/O vẫn là số trang trên đường đi, xấp xỉ h+1 khi lạnh. Vì vậy, một cây có thể giảm I/O bằng cách tăng F nhưng làm tăng số khóa cần so sánh trong từng trang. Trong thực tế, cả hai chi phí đều quan trọng, nhưng I/O thường là đại lượng chi phối khi dữ liệu không nằm trong RAM.

## 8. Tìm kiếm khoảng trong cây B+

Tìm kiếm khoảng cần lấy tất cả khóa trong đoạn:

\[
[\ell,r].
\]

Cây B+ thuận tiện vì các khóa được sắp xếp ở lá và các lá được liên kết tuần tự.

### 8.1. Tìm vị trí bắt đầu

Đầu tiên, tìm khóa đầu tiên không nhỏ hơn \(\ell\). Chi phí đi từ gốc đến lá đầu tiên là:

\[
O(\log_F N)
\]

I/O trong trường hợp lạnh.

### 8.2. Quét các lá liên tiếp

Gọi:

- \(L\): số entry tối đa hoặc sức chứa điển hình của một trang lá.
- \(k\): số khóa kết quả cần trả về.

Nếu các entry nằm liên tiếp trong các lá và mỗi lá chứa khoảng L entry, số trang lá cần quét có bậc:

\[
O\left(1+\left\lceil\frac{k}{L}\right\rceil\right).
\]

Cộng với đường tìm vị trí đầu tiên:

\[
\boxed{
Q_{\mathrm{range}}
=
O\left(
\log_F N+\left\lceil\frac{k}{L}\right\rceil
\right).
}
\]

Công thức bỏ qua một số chi tiết về offset của entry đầu tiên và phần lá cuối; chúng chỉ làm thay đổi hằng số hoặc thêm một trang.

### 8.3. Vì sao liên kết lá quan trọng?

Nếu không có liên kết lá, sau khi xử lý hết một lá, thuật toán có thể phải quay lại gốc để tìm lá kế tiếp hoặc thực hiện một phép duyệt cây phức tạp hơn.

Liên kết lá cho phép chuyển tuần tự sang trang lá kế tiếp. Điều này tạo tính cục bộ không gian và giúp đọc trước (prefetch) các trang tiếp theo.

### 8.4. Ví dụ quét khoảng

Giả sử:

- Cây có \(N=10^8\) khóa.
- Mỗi lá chứa khoảng \(L=200\) khóa.
- Truy vấn trả về \(k=10\,000\) khóa.

Số trang lá cần quét xấp xỉ:

\[
\left\lceil\frac{10\,000}{200}\right\rceil=50.
\]

Tổng chi phí còn cộng số I/O để đi từ gốc đến lá bắt đầu. Nếu cây có khoảng 4 mức trang trên đường tìm kiếm, tổng số trang chỉ mục đọc xấp xỉ 54 trong ví dụ lý tưởng.

Con số này là ước lượng theo sức chứa lá và chiều cao giả định; phân bố entry, occupancy và cache có thể làm thay đổi kết quả.

## 9. Trang chỉ mục và trang dữ liệu

Tìm được khóa trong chỉ mục chưa chắc đã hoàn tất truy vấn. Nếu lá lưu con trỏ đến bản ghi nằm trong một heap file hoặc bảng dữ liệu riêng, hệ thống còn phải đọc trang chứa bản ghi.

### 9.1. Chỉ mục clustered

Trong chỉ mục clustered, thứ tự bản ghi dữ liệu gần với thứ tự khóa chỉ mục. Các khóa gần nhau thường trỏ đến các bản ghi nằm trên một số ít trang dữ liệu liên tiếp.

Khi quét một khoảng k bản ghi, số trang dữ liệu có thể gần:

\[
O\left(\left\lceil\frac{kR}{P}\right\rceil\right)
\]

với R là kích thước trung bình bản ghi, nếu các bản ghi được đóng gói gần đầy trang và phân bố liên tục.

### 9.2. Chỉ mục unclustered

Trong chỉ mục unclustered, các bản ghi có thể nằm rải rác trên nhiều trang dữ liệu. Dù các khóa được quét tuần tự ở lá chỉ mục, mỗi con trỏ bản ghi có thể dẫn đến một trang khác nhau.

Trong trường hợp xấu nhất, k bản ghi kết quả có thể gây tới k lần đọc trang dữ liệu riêng biệt, hoặc ít hơn nếu nhiều bản ghi cùng trang hay cache giữ lại các trang.

Vì vậy, tổng I/O của truy vấn khoảng có thể gồm:

\[
Q_{\mathrm{total}}
=
Q_{\mathrm{index}}
+
Q_{\mathrm{data}}.
\]

Không nên chỉ báo cáo chi phí quét lá chỉ mục khi ứng dụng thực sự cần lấy payload của từng bản ghi.

## 10. Ảnh hưởng của cache và buffer pool

### 10.1. Gốc thường được cache

Trang gốc được truy cập trong mọi phép tìm kiếm. Vì vậy, hệ quản trị cơ sở dữ liệu thường giữ trang gốc và có thể cả một số mức trên trong buffer pool.

Nếu gốc luôn ở cache, I/O lạnh cho một tìm kiếm giảm khoảng một trang. Nếu hai mức trên đều ở cache, chỉ các mức thấp hơn mới cần đọc từ thiết bị lưu trữ.

Gọi \(c\) là số mức trên đã được cache và \(h+1\) là tổng số mức trang, một mô hình đơn giản là:

\[
Q_{\mathrm{miss}}\approx\max(0,h+1-c).
\]

Đây là mô hình theo số mức cache cố định. Trong thực tế, cache hit có thể khác nhau theo truy vấn và workload.

### 10.2. Working set

Nếu tập trang thường xuyên được truy cập vừa với buffer pool, phần lớn tìm kiếm có thể là cache hit. Nếu working set lớn hơn bộ nhớ, hệ thống phải thay thế trang và phát sinh I/O.

Do đó, cùng một cây B+ có thể có số I/O thực tế rất khác nhau tùy:

- Số người dùng đồng thời.
- Phân bố khóa truy vấn.
- Mức độ lặp lại của truy vấn.
- Kích thước buffer pool.
- Chính sách thay thế trang.
- Tình trạng cache của hệ điều hành và thiết bị.

### 10.3. Cache không làm thay đổi chiều cao cây

Chiều cao cây là thuộc tính cấu trúc. Cache làm thay đổi số lần phải đọc trang từ tầng lưu trữ trong một workload cụ thể, không làm thay đổi số mức trên đường tìm kiếm.

Vì vậy cần phân biệt:

- Số trang được truy cập logic.
- Số trang phải đọc vật lý.
- Số cache hit.
- Số I/O thực tế sau khi hệ điều hành và thiết bị gộp hoặc đọc trước.

## 11. Tính cục bộ và đọc trước

Cây B/B+ được thiết kế để mỗi nút gần bằng một trang, giúp một lần I/O đưa nhiều khóa vào RAM.

### 11.1. Tính cục bộ không gian

Các khóa trong một nút được lưu gần nhau. Sau khi đọc trang, thuật toán có thể so sánh với nhiều khóa mà không cần đọc thêm trang.

Trong B+, các lá liên tiếp chứa các khoảng khóa liên tiếp. Quét khoảng có thể tận dụng các trang gần nhau về logic và thường gần nhau trong bố trí lưu trữ.

### 11.2. Tính cục bộ thời gian

Nếu một trang được truy cập lặp lại trong khoảng thời gian ngắn, giữ nó trong buffer pool có thể tránh đọc lại từ đĩa.

Trang gốc và các nút gần gốc thường có tần suất truy cập cao hơn lá, nên có lợi khi được giữ trong cache.

### 11.3. Prefetch và I/O tuần tự

Khi quét các lá liên tiếp, hệ thống có thể yêu cầu đọc trước trang kế tiếp. Một chuỗi I/O tuần tự thường hiệu quả hơn nhiều lần đọc ngẫu nhiên nhỏ lẻ.

Tuy nhiên, liên kết lá chỉ bảo đảm thứ tự logic. Nếu các trang bị phân mảnh trên thiết bị lưu trữ, tính tuần tự vật lý có thể kém hơn. Cần xét cách hệ thống cấp phát và bảo trì trang.

## 12. Chọn kích thước trang và fanout

Tăng kích thước trang P thường cho phép chứa nhiều khóa hơn, tăng fanout và giảm chiều cao. Nhưng trang lớn hơn cũng có mặt trái.

### 12.1. Lợi ích trang lớn

- Nhiều khóa và con trỏ hơn trong mỗi nút.
- Fanout lớn hơn.
- Có thể giảm số mức cây.
- Quét tuần tự có thể đọc nhiều bản ghi hơn trong một I/O.

### 12.2. Chi phí trang lớn

- Mỗi cache miss đọc nhiều byte hơn.
- Có thể lãng phí băng thông nếu chỉ cần một khóa.
- Số trang trong buffer pool giảm nếu tổng dung lượng bộ nhớ cố định.
- Cập nhật một phần nhỏ có thể vẫn yêu cầu ghi cả trang.
- Nút lớn có thể làm tăng chi phí tìm kiếm trong trang và quản lý bộ nhớ.

Kích thước trang nên phù hợp với thiết bị, workload, kích thước khóa và dung lượng buffer pool. Không có một giá trị tối ưu cho mọi hệ thống.

### 12.3. Khóa dài và fanout

Nếu khóa tăng từ 8 byte lên 64 byte, mỗi trang chứa ít khóa hơn. Fanout giảm và cây có thể cao hơn.

Các hệ thống có thể dùng prefix compression, separator key ngắn hoặc kỹ thuật nén để tăng số entry trên trang. Nhưng nén cần chi phí giải mã và có thể ảnh hưởng việc cập nhật.

## 13. Tìm kiếm thành công, thất bại và phân bố truy vấn

### 13.1. Tìm kiếm thất bại

Tìm kiếm một khóa không tồn tại phải xác định khoảng mà khóa sẽ được chèn. Trong cây B/B+, điều này thường yêu cầu đi đến một lá thích hợp.

Vì vậy, tìm kiếm thất bại thường đi hết đường từ gốc đến lá và có cận:

\[
O(\log_F N)
\]

I/O.

### 13.2. Tìm kiếm thành công trong cây B

Trong cây B, khóa có thể được tìm thấy ở nút trong. Nếu các khóa ở gần gốc có xác suất truy vấn cao, thời gian trung bình có thể thấp hơn cận chiều cao.

Nếu truy vấn phân bố đều theo các khóa, độ sâu của khóa và occupancy từng mức quyết định số trang trung bình. Không thể suy ra chính xác chỉ từ N và fanout tối đa.

### 13.3. Tìm kiếm thành công trong cây B+

B+ luôn tìm đến lá để lấy bản ghi. Do đó, với một cây cân bằng và cùng trạng thái cache, số mức truy cập chỉ mục cho tìm kiếm thành công gần như cố định theo chiều cao.

Đây là một đặc tính thuận lợi cho việc dự đoán hiệu năng và hỗ trợ quét khoảng.

## 14. Chi phí cập nhật có liên quan đến tìm kiếm

Mặc dù trọng tâm là tìm kiếm, cần nhớ thao tác chèn và xóa cũng phải tìm trang đích trước.

### 14.1. Chèn

Một phép chèn thường:

1. Tìm lá chứa vị trí khóa mới.
2. Chèn entry nếu còn chỗ.
3. Nếu trang đầy, tách trang và cập nhật khóa phân cách ở cha.
4. Có thể tiếp tục tách lên các mức trên.

Chi phí tìm trang ban đầu là \(O(\log_F N)\) I/O. Nếu xảy ra split, có thêm I/O đọc/ghi các trang bị ảnh hưởng.

### 14.2. Xóa

Xóa cũng tìm vị trí khóa rồi loại entry. Nếu occupancy xuống dưới ngưỡng, cây có thể mượn entry từ anh em hoặc gộp trang. Những thao tác này phát sinh thêm I/O và cập nhật các nút cha.

### 14.3. Vì sao không thể dùng chi phí tìm kiếm làm toàn bộ chi phí cập nhật?

Một tìm kiếm chỉ đọc đường đi. Chèn và xóa có thể ghi nhiều trang, split hoặc merge, và cập nhật metadata. Cận I/O cập nhật cần tính riêng số trang đọc và ghi, cũng như xác suất split/merge theo workload.

## 15. Ví dụ tổng hợp: ước lượng tìm kiếm trong chỉ mục

Giả sử một bảng có \(N=50\,000\,000\) khóa. Một chỉ mục B+ dùng trang 8 KiB, khóa trung bình 12 byte, con trỏ con 8 byte và header 64 byte.

Fanout tối đa gần đúng của nút trong là:

\[
F=
1+
\left\lfloor
\frac{8192-64-8}{12+8}
\right\rfloor.
\]

Ta có:

\[
F=1+\left\lfloor\frac{8120}{20}\right\rfloor
=407.
\]

Giả sử occupancy tối thiểu của nút trong không phải gốc xấp xỉ một nửa fanout tối đa, fanout tối thiểu gần 203. Số mức cần thiết để bao phủ 50 triệu khóa ở mức đầy có thể ước lượng bằng logarit cơ số vài trăm; chiều cao thực tế phụ thuộc occupancy và phân bố.

Một tìm kiếm lạnh cần đọc một trang trên mỗi mức từ gốc đến lá. Nếu gốc và một mức trên được giữ trong cache, số I/O đọc từ thiết bị sẽ giảm tương ứng.

Nếu tìm một khoảng trả về 20.000 khóa và mỗi trang lá chứa khoảng 300 entry, số trang lá quét xấp xỉ:

\[
\left\lceil\frac{20\,000}{300}\right\rceil=67.
\]

Cộng thêm các trang trên đường tìm lá đầu tiên. Nếu cần lấy bản ghi từ bảng dữ liệu, phải cộng I/O dữ liệu; clustered index thường có locality tốt hơn unclustered index.

Đây là ước lượng từ layout đơn giản, không thay thế số đo của hệ thống thật. Kích thước khóa trung bình, độ nén, occupancy, cache và vị trí bản ghi đều ảnh hưởng kết quả.

## 16. Quy trình phân tích chi phí tìm kiếm theo trang

Khi đánh giá một chỉ mục B hoặc B+, có thể làm theo các bước:

**Bước 1: Xác định mô hình lưu trữ.**

Nêu kích thước trang P, dung lượng buffer pool và đơn vị I/O.

**Bước 2: Xác định layout nút.**

Đo kích thước header, khóa, con trỏ con, payload bản ghi và metadata.

**Bước 3: Tính fanout và sức chứa lá.**

Dùng bất đẳng thức tổng kích thước entry không vượt quá P.

**Bước 4: Xác định occupancy.**

Nêu fanout tối đa và tối thiểu được bảo đảm, xử lý riêng gốc.

**Bước 5: Ước lượng chiều cao.**

Dùng số khóa N và fanout để tính số mức trang.

**Bước 6: Xác định loại truy vấn.**

Tìm một khóa, tìm thất bại, tìm khoảng hay quét toàn bộ theo thứ tự.

**Bước 7: Đếm trang chỉ mục.**

Đếm các trang trên đường từ gốc đến lá và các lá được quét.

**Bước 8: Cộng trang dữ liệu.**

Nếu lá chỉ chứa con trỏ bản ghi, tính thêm trang dữ liệu cần đọc.

**Bước 9: Xét cache và locality.**

Phân biệt I/O lạnh, cache hit, đọc ngẫu nhiên và đọc tuần tự.

**Bước 10: Báo cáo riêng I/O và CPU.**

Nêu số trang đọc/ghi, số so sánh trong trang và các giả định.

## 17. Những lỗi thường gặp

- **Đếm số khóa như số I/O.** Một trang chứa nhiều khóa; I/O được tính theo trang.
- **Dùng fanout tối đa để khẳng định chiều cao xấu nhất.** Cần xét occupancy tối thiểu.
- **Quên trang gốc.** Một đường tìm kiếm lạnh thường phải đọc cả gốc.
- **Cho rằng B+ có thể dừng ở nút trong.** B+ lưu bản ghi ở lá nên phải đi đến lá.
- **Cho rằng cây B luôn ít I/O hơn B+.** B có thể dừng sớm nhưng fanout có thể thấp hơn.
- **Bỏ qua kích thước payload.** Bản ghi hoặc con trỏ bản ghi trong nút B làm giảm fanout.
- **Dùng cùng công thức cho mọi layout.** Header, slot array, khóa biến độ dài và nén làm thay đổi sức chứa.
- **Chỉ tính trang chỉ mục.** Truy vấn lấy bản ghi còn có thể đọc trang dữ liệu.
- **Nhầm quét lá với quét bản ghi.** Unclustered index có thể gây nhiều I/O dữ liệu ngẫu nhiên.
- **Bỏ qua cache.** Số trang được truy cập logic khác số trang phải đọc từ thiết bị.
- **Coi liên kết lá bảo đảm vị trí vật lý liền kề.** Nó bảo đảm thứ tự logic; phân mảnh vẫn có thể xảy ra.
- **Chỉ báo cáo I/O mà bỏ CPU.** Nút có fanout lớn cần tìm vị trí trong nhiều khóa.
- **Dùng cận tìm kiếm cho chèn/xóa.** Split, merge và ghi trang tạo thêm chi phí.
- **Không nêu giả định về tìm kiếm lạnh hay nóng.** Kết quả có thể khác nhiều khi buffer pool giữ các mức trên.

## 18. Bài tập tự kiểm tra

### Bài 1: Fanout cây B+

Một trang có \(P=4096\) byte, header \(H=64\), khóa \(K=16\) và con trỏ con \(C=8\) byte. Theo layout cơ bản, fanout tối đa gần đúng là bao nhiêu?

**Lời giải.**

Số khóa tối đa:

\[
r=
\left\lfloor
\frac{4096-64-8}{16+8}
\right\rfloor
=167.
\]

Fanout là:

\[
F=r+1=168.
\]

### Bài 2: I/O tìm kiếm

Một cây có 5 mức trang từ gốc đến lá. Tìm kiếm lạnh cần bao nhiêu lần đọc trang trong mô hình mỗi mức nằm trên một trang?

**Lời giải.** Cần đọc 5 trang, mỗi mức một trang. Nếu gốc đã cache thì còn 4 lần đọc từ tầng lưu trữ.

### Bài 3: Chiều cao

Vì sao tăng fanout thường làm giảm chiều cao cây?

**Lời giải.** Mỗi nút có thể phân chia tập khóa thành nhiều khoảng hơn. Số khóa được bao phủ tăng theo lũy thừa của fanout qua từng mức, nên số mức cần thiết giảm.

### Bài 4: B và B+

Khác biệt chính trong vị trí lưu bản ghi ảnh hưởng thế nào đến tìm kiếm thành công?

**Lời giải.** Cây B có thể lưu bản ghi ở nút trong nên có thể dừng sớm. Cây B+ lưu bản ghi ở lá nên phải đi đến lá. Tuy nhiên, nút trong B+ thường chứa được nhiều khóa hơn vì không mang payload bản ghi.

### Bài 5: Quét khoảng

Một lá B+ chứa khoảng 250 khóa. Truy vấn trả về 5.000 khóa liên tiếp. Cần quét xấp xỉ bao nhiêu trang lá?

**Lời giải.**

\[
\left\lceil\frac{5000}{250}\right\rceil=20
\]

trang lá, cộng trang tìm vị trí bắt đầu nếu chưa tính vào 20 trang.

### Bài 6: Clustered và unclustered

Vì sao cùng một truy vấn khoảng có thể tốn nhiều I/O dữ liệu hơn khi chỉ mục unclustered?

**Lời giải.** Các con trỏ bản ghi có thể trỏ đến các trang dữ liệu rải rác. Mỗi bản ghi có thể gây một lần đọc trang khác nhau, trong khi clustered index thường gom các bản ghi gần nhau vào ít trang hơn.

### Bài 7: Cache gốc

Một cây có 6 mức trang trên đường tìm kiếm. Nếu hai mức trên cùng đã nằm trong buffer pool, tìm kiếm lạnh ở các mức còn lại cần tối đa bao nhiêu lần đọc trang từ thiết bị?

**Lời giải.** Cần đọc 4 mức còn lại, giả sử các trang đó chưa cache.

### Bài 8: Fanout giảm

Nếu khóa trong nút tăng gấp đôi kích thước nhưng trang giữ nguyên, điều gì có thể xảy ra?

**Lời giải.** Mỗi trang chứa ít khóa và con trỏ hơn, fanout giảm. Chiều cao cây có thể tăng và mỗi tìm kiếm có thể cần thêm I/O.

### Bài 9: Trang chỉ mục và dữ liệu

Một truy vấn tìm được 100 con trỏ bản ghi ở lá chỉ mục. Có thể kết luận tổng I/O chỉ là số trang chỉ mục đã đọc không?

**Lời giải.** Không. Cần đọc thêm các trang chứa bản ghi. Số I/O phụ thuộc các bản ghi có cùng trang hay rải rác, mức cache và cách bố trí dữ liệu.

## 19. Kết luận

Cây B và B+ giảm chi phí tìm kiếm trên dữ liệu lớn bằng cách lưu nhiều khóa và con trỏ trong một trang. Kích thước trang, kích thước khóa, payload và con trỏ quyết định fanout; fanout cùng occupancy quyết định chiều cao. Trong mô hình tìm kiếm lạnh, số lần đọc trang trên đường gốc đến lá có bậc \(O(\log_F N)\).

Cây B có thể dừng ở nút trong khi tìm thấy khóa, còn cây B+ luôn đi đến lá. B+ thường có fanout nút trong lớn hơn và hỗ trợ tìm kiếm khoảng hiệu quả nhờ các lá liên kết tuần tự. Khi truy vấn cần lấy bản ghi, phải cộng chi phí đọc trang dữ liệu; clustered và unclustered index có thể tạo ra chi phí rất khác nhau.

Một phân tích đáng tin cậy phải tách I/O khỏi CPU, dùng layout trang thực tế, xét occupancy và cache, đồng thời nói rõ truy vấn là tìm một khóa hay quét một khoảng. Cận theo chiều cao là điểm bắt đầu; hiệu năng thực tế còn phụ thuộc tính cục bộ, buffer pool, phân mảnh và workload.
