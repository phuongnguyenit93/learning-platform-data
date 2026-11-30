# Hợp nhất cấu trúc xác suất và điều kiện tương thích tham số

Trong hệ thống phân tán, dữ liệu thường được chia thành nhiều shard, worker hoặc khoảng thời gian. Mỗi phần xử lý dữ liệu cục bộ và tạo một cấu trúc xác suất để tiết kiệm bộ nhớ: Bloom filter cho membership, HyperLogLog cho số phần tử phân biệt, Count-Min Sketch cho tần suất, hoặc MinHash/KMV cho mẫu đại diện tập hợp. Muốn có kết quả toàn cục, ta cần **hợp nhất (merge)** các cấu trúc cục bộ.

Không phải hai cấu trúc cùng tên là có thể ghép tùy ý. Phép merge chỉ đúng khi chúng dùng cùng ngữ nghĩa dữ liệu, cách chuẩn hóa khóa, hàm băm, seed và các tham số cấu trúc tương thích. Ngay cả khi tương thích, ý nghĩa phép merge cũng khác nhau: Bloom filter và HyperLogLog thường biểu diễn hợp của tập; Count-Min Sketch cộng tần suất; reservoir sample cần biết kích thước các luồng dữ liệu. Dùng nhầm phép hợp nhất có thể làm sai kết quả mà không gây lỗi chương trình.

Bài thuộc chương **Cấu trúc xác suất** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **hợp nhất cấu trúc xác suất và điều kiện tương thích tham số**, từ hợp Bloom filter, HyperLogLog, Count-Min Sketch, KMV/MinHash đến lấy mẫu reservoir.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao hệ thống phân tán cần hợp nhất các cấu trúc xác suất cục bộ.
2. Phân biệt hợp tập hợp, cộng tần suất, hợp chữ ký và hợp mẫu.
3. Xác định các điều kiện tương thích trước khi merge.
4. Giải thích phép OR bit của Bloom filter và giới hạn khi tham số khác nhau.
5. Hợp nhất HyperLogLog bằng phép lấy max từng register.
6. Hợp nhất Count-Min Sketch bằng phép cộng từng counter và hiểu ảnh hưởng của dữ liệu trùng.
7. Hợp nhất KMV/MinHash khi hash và kích thước chữ ký tương thích.
8. Giải thích vì sao reservoir sample cần metadata kích thước nguồn.
9. Phân biệt phép merge giao hoán, kết hợp và lũy đẳng.
10. Thiết kế metadata phiên bản để ngăn merge các cấu trúc không tương thích.
11. Xử lý khác biệt precision, width, depth, số hash và định dạng lưu trữ.
12. Chọn chiến lược hợp nhất phù hợp với ngữ nghĩa và workload.

## 2. Merge giải quyết bài toán gì?

Giả sử dữ liệu được chia thành hai phân vùng:

```text
Worker A xử lý tập dữ liệu A  --->  Sketch A
Worker B xử lý tập dữ liệu B  --->  Sketch B
                                      |
                                      v
                                Merge(A, B)
                                      |
                                      v
                               Sketch toàn cục
```

Ta muốn kết quả toàn cục gần tương đương với việc xây một cấu trúc xác suất từ dữ liệu hợp nhất, nhưng không phải truyền toàn bộ bản ghi thô qua mạng.

Ví dụ:

- Hai Bloom filter có thể được OR để biểu diễn hợp các phần tử đã thấy.
- Hai HyperLogLog có thể lấy max từng register để ước lượng cardinality của hợp.
- Hai Count-Min Sketch có thể cộng từng counter để biểu diễn tổng tần suất.
- Hai KMV sketch có thể gộp các hash mẫu rồi giữ lại k giá trị nhỏ nhất.

Điểm quan trọng là **phép merge phải phản ánh đúng phép toán trên dữ liệu gốc**. “Ghép hai mảng” không phải một định nghĩa ngữ nghĩa đủ rõ.

## 3. Bốn loại ngữ nghĩa hợp nhất

Trước khi viết code, hãy xác định dữ liệu đích cần biểu diễn:

| Ngữ nghĩa | Câu hỏi ở dữ liệu gốc | Ví dụ cấu trúc | Phép hợp nhất |
|---|---|---|---|
| Hợp tập hợp | Phần tử có xuất hiện ở ít nhất một nguồn? | Bloom filter, KMV | OR hoặc hợp mẫu hash |
| Cardinality của hợp | Có bao nhiêu phần tử phân biệt trong hợp? | HyperLogLog | Max register |
| Cộng tần suất | Tổng số lần xuất hiện của mỗi khóa là bao nhiêu? | Count-Min Sketch | Cộng counter |
| Hợp mẫu/chữ ký | Mẫu đại diện hoặc chữ ký của hợp là gì? | MinHash, reservoir | Min theo thành phần hoặc merge có trọng số |

Các phép toán này không thể thay thế lẫn nhau. Ví dụ, số phần tử phân biệt của hai tập có thể nhỏ hơn tổng cardinality nếu hai tập giao nhau:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Do đó, cộng hai ước lượng cardinality riêng lẻ không nói chung cho ra cardinality của hợp.

## 4. Hợp nhất không đồng nghĩa với nối dữ liệu

Một cấu trúc xác suất thường là một biểu diễn nén, mất một phần thông tin. Ta không thể tùy ý nối các byte của hai cấu trúc rồi xem kết quả là cấu trúc đại diện cho dữ liệu hợp nhất.

Phép merge đúng phải:

1. Dùng cùng định nghĩa phần tử và cùng miền dữ liệu.
2. Áp dụng đúng phép toán đã được cấu trúc hỗ trợ.
3. Duy trì bất biến nội tại của cấu trúc sau khi hợp nhất.
4. Giữ nguyên hoặc cập nhật metadata và ước lượng sai số.

Nếu một cấu trúc không có phép merge chính xác theo ngữ nghĩa mong muốn, cách an toàn có thể là gửi dữ liệu gốc để xây lại, hoặc chọn một cấu trúc khác có tính mergeable.

## 5. Hợp đồng tương thích chung

Trước khi merge hai cấu trúc, hãy kiểm tra các nhóm metadata sau.

**Định danh thuật toán**

- Cùng loại cấu trúc: Bloom filter không thể merge trực tiếp với HyperLogLog.
- Cùng biến thể và quy ước nội bộ.
- Cùng phiên bản định dạng hoặc có bộ chuyển đổi phiên bản đã xác định.

**Ngữ nghĩa dữ liệu**

- Cùng kiểu khóa và cách canonicalize.
- Cùng quy tắc mã hóa byte.
- Cùng ý nghĩa thời gian, tenant, namespace hoặc domain.
- Cùng cách xử lý giá trị null, chữ hoa/thường và Unicode.

**Hash**

- Cùng thuật toán hash và phiên bản.
- Cùng seed hoặc bộ khóa hash.
- Cùng domain separation và thứ tự các hash theo chiều/hàng.
- Cùng phép ánh xạ hash sang chỉ số.

**Tham số cấu trúc**

- Cùng số bit, số hash, precision, width, depth hoặc kích thước mẫu, tùy loại.
- Cùng cách làm tròn và quy ước chỉ số.
- Cùng kiểu counter/register và quy tắc overflow.

**Lịch sử và trạng thái**

- Biết mỗi sketch biểu diễn một partition rời nhau hay hai snapshot có phần dữ liệu chồng lấn.
- Biết cấu trúc có hỗ trợ merge lặp lại hay không.
- Biết metadata số phần tử, trọng số hoặc thời gian cần cho phép merge.

## 6. Hash và chuẩn hóa khóa là điều kiện nền tảng

Giả sử worker A chuẩn hóa khóa thành chữ thường trước khi băm, còn worker B giữ nguyên chữ hoa. Cùng một khóa logic có thể tạo ra hash khác nhau:

```text
"User-42" --canonicalize lowercase--> "user-42" --hash--> hA
"User-42" --keep original---------> "User-42" --hash--> hB
```

Khi merge các cấu trúc dựa trên hash, hai worker không còn nói về cùng một biểu diễn của phần tử.

Một hash specification nên ghi rõ:

- Tên thuật toán và phiên bản.
- Seed hoặc key.
- Encoding (ví dụ UTF-8).
- Canonicalization/version của khóa.
- Domain separation, ví dụ hash cho row 0 và row 1 có thể dùng namespace khác nhau.
- Cách lấy modulo hoặc bit prefix.

Không nên chỉ ghi chuỗi tên hash nếu nó không xác định đầy đủ seed, encoding và quy tắc xử lý khóa.

## 7. Tham số hình dạng phải tương thích

Ngay cả khi hash giống nhau, kích thước cấu trúc khác nhau vẫn có thể làm phép merge trực tiếp sai.

| Cấu trúc | Tham số hình dạng thường phải khớp |
|---|---|
| Bloom filter | m bit, k vị trí/hash, hash specification |
| HyperLogLog | precision p, số register 2^p, hash specification và rank convention |
| Count-Min Sketch | width w, depth d, hash seed/row mapping, kiểu counter |
| KMV | số mẫu k, hash range/normalization và quy tắc giữ bottom-k |
| MinHash | số thành phần, thứ tự permutation/hash seed và quy ước signature |
| Reservoir sample | kích thước mẫu, thuật toán lấy mẫu, số phần tử nguồn và metadata trọng số |

Không nên dùng phép ép kiểu để “làm cho hai mảng bằng kích thước”. Cần một phép chuyển đổi được chứng minh bảo toàn ý nghĩa hoặc phải xây lại sketch.

## 8. Bloom filter: merge bằng bitwise OR

Bloom filter có mảng m bit. Mỗi phần tử bật k bit tương ứng. Nếu hai filter cùng m, k và hash specification, hợp tập hợp được biểu diễn bằng phép OR:

\[
\boxed{B_{A\cup B}[i]=B_A[i]\lor B_B[i].}
\]

Tại mỗi vị trí:

- Nếu một filter có bit 1, phần tử tương ứng đã có thể bật vị trí đó.
- OR giữ bit 1 nếu ít nhất một nguồn đã bật.

Sau merge, nếu một phần tử thuộc A hoặc B, tất cả vị trí hash của nó đều đã bật trong filter tương ứng và tiếp tục bật trong kết quả. Vì vậy phép OR giữ tính chất không false-negative của Bloom filter chuẩn cho hợp dữ liệu, với điều kiện các filter đầu vào đúng và tương thích.

False positive vẫn có thể xảy ra, và FPR của filter hợp thường lớn hơn từng filter thành phần.

## 9. Điều kiện tương thích khi merge Bloom filter

Hai Bloom filter chỉ có thể OR trực tiếp nếu cùng:

1. m: số bit và layout của bit array.
2. k: số vị trí hash cho mỗi khóa.
3. Hash algorithm, seed và phiên bản.
4. Quy tắc canonicalize/serialize khóa.
5. Quy tắc sinh vị trí, bao gồm thứ tự hash và modulo.

Ví dụ không tương thích:

- Filter A có m=1,000,000, filter B có m=2,000,000.
- Cùng m nhưng khác k.
- Cùng m,k nhưng dùng seed khác.
- Một worker băm UTF-8, worker khác băm UTF-16.

Trong các trường hợp này, OR từng byte có thể chạy được ở cấp máy, nhưng không còn đảm bảo biểu diễn đúng hợp tập hợp.

## 10. FPR sau khi hợp nhất Bloom filter

Nếu hợp có n_U phần tử phân biệt và filter có m bit, k vị trí hash, FPR xấp xỉ:

\[
p_U\approx\left(1-e^{-kn_U/m}\right)^k.
\]

Nếu A và B rời nhau thì n_U=n_A+n_B. Nếu có phần tử trùng:

\[
n_U=|A\cup B|<n_A+n_B.
\]

Không thể chỉ cộng số lần insert của hai worker để suy ra số phần tử phân biệt của hợp nếu dữ liệu có thể trùng.

Ta cũng có thể đo occupancy thực tế q bằng tỷ lệ bit 1 trong filter đã merge và ước lượng:

\[
\hat p\approx q^k.
\]

Đây là ước lượng dưới giả định hash truy vấn phân phối đều và độc lập đủ tốt. Nó hữu ích cho giám sát, nhưng không thay thế kiểm thử FPR trên tập truy vấn vắng mặt đại diện.

## 11. HyperLogLog: merge bằng max từng register

HyperLogLog (HLL) ước lượng số phần tử phân biệt. Hash của phần tử được tách thành:

- Một phần bit chọn register.
- Phần bit còn lại dùng để tính rank, thường dựa trên vị trí bit 1 đầu tiên.

Mỗi register lưu rank lớn nhất từng quan sát. Khi hợp nhất hai HLL tương thích:

\[
\boxed{M_{A\cup B}[j]=\max(M_A[j],M_B[j]).}
\]

Mỗi phần tử của A hoặc B đã cập nhật register tương ứng trong sketch nguồn. Lấy max bảo toàn giá trị lớn nhất mà bất kỳ nguồn nào quan sát được. Kết quả tương đương register state khi xử lý hợp dữ liệu, miễn là hash và quy ước register giống nhau.

Phép max từng register có tính giao hoán, kết hợp và lũy đẳng:

\[
\max(a,b)=\max(b,a),\qquad
\max(\max(a,b),c)=\max(a,\max(b,c)),
\]

\[
\max(a,a)=a.
\]

Do đó có thể merge theo cây nhiều tầng và retry cùng một shard mà không làm register tăng thêm.

## 12. Precision của HyperLogLog

HLL có precision p, số register:

\[
m=2^p.
\]

Precision cao hơn dùng nhiều register hơn và thường có sai số tương đối thấp hơn. Với HLL chuẩn, sai số chuẩn tương đối xấp xỉ:

\[
\frac{1.04}{\sqrt{m}}.
\]

Để merge trực tiếp, hai HLL phải có cùng precision và cùng hash/rank convention.

Một số thư viện hỗ trợ **downsample** HLL precision cao về precision thấp bằng thuật toán folding register. Đây là phép chuyển đổi có quy tắc, không phải lấy tùy tiện một nửa register. Không thể khôi phục thông tin đã mất để nâng HLL precision thấp lên precision cao. Chỉ dùng downsample khi thư viện xác nhận hỗ trợ và hai sketch có hash specification tương thích.

## 13. Count-Min Sketch: merge bằng cộng counter

Count-Min Sketch (CMS) ước lượng tần suất của khóa. Cấu trúc là ma trận d × w; mỗi hàng có hàm băm riêng. Khi cập nhật khóa x với trọng số c, ta tăng một counter ở mỗi hàng.

Nếu hai sketch có cùng w, d và hash của từng hàng, có thể merge bằng cộng từng ô:

\[
\boxed{C_{A+B}[r][j]=C_A[r][j]+C_B[r][j].}
\]

Phép cộng biểu diễn tổng vector tần suất của hai luồng:

\[
f_{A+B}(x)=f_A(x)+f_B(x).
\]

Điều này đúng khi ta muốn cộng đóng góp của hai nguồn. Nếu hai nguồn là hai snapshot có chứa cùng sự kiện, phép cộng sẽ đếm các sự kiện trùng hai lần.

Khác với Bloom OR và HLL max, CMS addition **không lũy đẳng**:

\[
C+C=2C\ne C.
\]

Retry merge cùng một shard mà không có cơ chế deduplicate có thể làm tần suất bị nhân đôi.

## 14. Điều kiện tương thích và sai số của Count-Min Sketch

Hai CMS cần cùng:

- Width w và depth d.
- Hash function/seed của từng hàng, đúng thứ tự hàng.
- Quy tắc canonicalize khóa.
- Kiểu counter và chính sách overflow.
- Quy ước update, ví dụ chỉ tăng hay có hỗ trợ update âm.

Với CMS chuẩn cho tần suất không âm, cách chọn tham số thường dùng:

\[
w=\left\lceil\frac{e}{\varepsilon}\right\rceil,\qquad
d=\left\lceil\ln\frac{1}{\delta}\right\rceil.
\]

Sai số cộng thêm của ước lượng thường được chặn bởi ε ||f||_1 với xác suất ít nhất 1-δ, theo giả định của phân tích CMS chuẩn.

Khi merge hai CMS tương thích, ma trận counter được cộng và tổng trọng số ||f||_1 cũng cộng. Không được cộng sketch có seed hàng khác nhau vì một ô ở hàng 0 của hai ma trận khi đó không đại diện cho cùng nhóm hash.

## 15. KMV: hợp các hash nhỏ nhất

KMV (k-minimum values) ánh xạ phần tử qua một hash chuẩn hóa vào khoảng [0,1) rồi lưu k giá trị hash nhỏ nhất phân biệt. Mẫu bottom-k này đại diện cho tập dữ liệu.

Để merge hai KMV có cùng hash specification và cùng k:

1. Lấy hợp các giá trị hash đang lưu.
2. Loại hash trùng.
3. Sắp xếp tăng dần.
4. Giữ lại k giá trị nhỏ nhất.

\[
KMV_k(A\cup B)=bottom_k(KMV_k(A)\cup KMV_k(B)).
\]

Vì mẫu bottom-k của hợp chỉ có thể lấy từ mẫu bottom-k của từng tập con, phép merge này bảo toàn mẫu cần thiết cho hợp. Nếu hai nguồn có cùng phần tử, hash trùng được loại bỏ nên merge có tính lũy đẳng.

Nếu hai sketch có kích thước mẫu khác nhau, có thể hạ mục tiêu về k không lớn hơn kích thước mẫu nhỏ hơn bằng cách cắt bottom-k. Không thể khôi phục các hash đã bị loại để tăng kích thước mẫu.

## 16. MinHash: merge chữ ký bằng phép min

MinHash tạo chữ ký gồm s thành phần, mỗi thành phần là giá trị nhỏ nhất theo một hàm băm/permutation tương ứng:

\[
sig_j(A)=\min_{x\in A}h_j(x).
\]

Chữ ký của hợp:

\[
\boxed{sig_j(A\cup B)=\min(sig_j(A),sig_j(B)).}
\]

Vì vậy, hai MinHash có cùng số thành phần, cùng thứ tự hash/permutation và cùng quy ước mã hóa có thể merge bằng phép min từng thành phần.

MinHash thường dùng để ước lượng Jaccard similarity:

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}.
\]

Merge chữ ký tạo chữ ký của hợp; nó không tự tạo ra chữ ký giao hoặc cho biết chính xác phần tử chung. Muốn ước lượng similarity, cần giữ các chữ ký riêng tương thích để so sánh.

## 17. Reservoir sampling: vì sao cần kích thước nguồn?

Reservoir sampling giữ một mẫu ngẫu nhiên kích thước k từ luồng dữ liệu có N phần tử, sao cho mọi phần tử có xác suất bằng nhau được chọn.

Giả sử worker A có N_A phần tử và worker B có N_B phần tử; mỗi worker giữ một reservoir riêng. Không thể luôn nối hai reservoir rồi chọn ngẫu nhiên k phần tử từ tổng 2k, vì cách đó cho hai nguồn trọng số bằng nhau dù kích thước nguồn có thể rất khác.

Ví dụ A có 1 triệu bản ghi, B có 100 bản ghi. Mẫu hợp phải chứa phần lớn mẫu từ A, nhưng thao tác chọn đều từ hai reservoir cùng kích thước có thể cho B ảnh hưởng quá lớn.

Một cách merge chính xác khi biết N_A, N_B và cả hai reservoir là mẫu đều:

1. Chọn số phần tử lấy từ A theo phân phối siêu bội:

\[
X_A\sim Hypergeometric(N_A,N_B,k).
\]

Ở đây tổng thể có N_A+N_B phần tử, trong đó N_A phần tử thuộc A; ta rút k phần tử và X_A là số phần tử được rút từ A.

2. Lấy ngẫu nhiên X_A phần tử từ reservoir A.
3. Lấy k-X_A phần tử từ reservoir B.
4. Hợp hai phần đã chọn thành reservoir toàn cục.

Phương pháp này cần xử lý riêng khi tổng số phần tử nhỏ hơn k, hoặc một nguồn có ít hơn số mẫu cần lấy. Cũng cần dùng thuật toán reservoir có tính mergeable đã được xác định; không phải mọi mẫu ngẫu nhiên đều có thể merge chỉ từ danh sách mẫu.

## 18. Cuckoo filter và các cấu trúc không có phép OR đơn giản

Cuckoo filter lưu fingerprint trong bucket và dùng quy tắc vị trí thay thế khi bucket đầy. Hai filter không thể hợp nhất bằng OR như Bloom filter: cùng một ô có thể chứa fingerprint khác, và việc đặt các fingerprint vào bucket còn phụ thuộc quy tắc relocation.

Muốn hợp nhất hai tập dữ liệu:

- Nếu còn dữ liệu gốc, tạo filter mới rồi chèn lại các phần tử.
- Nếu chỉ có fingerprint, cần thuật toán hợp nhất được thiết kế riêng cho biến thể và phải kiểm soát trùng lặp, bucket overflow, fingerprint collision.
- Không tự ghép mảng bucket hoặc ghi đè slot.

Bài học chung: một cấu trúc có thể hỗ trợ membership và vẫn không có phép merge trực tiếp an toàn.

## 19. Tính chất đại số của phép merge

Ba tính chất hữu ích khi xây hệ thống phân tán:

- **Giao hoán (commutative):** thứ tự merge không làm đổi kết quả.
- **Kết hợp (associative):** có thể nhóm các lần merge theo cây.
- **Lũy đẳng (idempotent):** merge cùng một đầu vào nhiều lần không làm đổi kết quả sau lần đầu.

| Cấu trúc | Phép merge | Giao hoán | Kết hợp | Lũy đẳng |
|---|---|---:|---:|---:|
| Bloom filter | OR bit | Có | Có | Có |
| HyperLogLog | Max register | Có | Có | Có |
| Count-Min Sketch | Cộng counter | Có | Có | Không |
| KMV | Hợp hash rồi bottom-k | Có | Có | Có |
| MinHash | Min từng thành phần | Có | Có | Có |
| Reservoir sample | Merge có trọng số/ngẫu nhiên | Tùy thuật toán và quy tắc tie | Tùy thuật toán | Không nên giả định |

Giao hoán và kết hợp giúp phân tán merge theo nhiều tầng. Lũy đẳng rất quan trọng với retry trong hệ thống message delivery at-least-once. Nếu phép merge không lũy đẳng như CMS, cần deduplicate shard/batch bằng ID hoặc dùng checkpoint giao dịch để tránh cộng hai lần.

## 20. Dữ liệu phân vùng rời nhau và snapshot chồng lấn

Một câu hỏi phải trả lời trước khi merge là: hai sketch biểu diễn dữ liệu rời nhau hay snapshot có phần giao?

| Tình huống | Bloom OR | HLL max | CMS cộng |
|---|---|---|---|
| Hai partition rời nhau | Hợp tập hợp đúng theo cấu trúc | Cardinality hợp đúng theo cấu trúc | Tổng tần suất đúng |
| Hai snapshot chồng lấn | Hợp membership vẫn đúng | Cardinality hợp vẫn đúng | Phần giao bị đếm lặp |
| Merge lặp cùng shard | Không đổi sau lần đầu | Không đổi sau lần đầu | Counter tăng lặp |

Với Bloom/HLL, merge biểu diễn hợp nên phần tử trùng không bị đếm như phần tử mới ở ngữ nghĩa tập hợp. Với CMS, phép cộng biểu diễn tổng sự kiện; nếu cần hợp các bản ghi duy nhất, phải deduplicate hoặc dùng một cấu trúc có semantics set.

## 21. Khác tham số: chuyển đổi hay xây lại?

Khi tham số khác nhau, hãy phân loại:

**Có phép chuyển đổi được định nghĩa**

- Một số HLL precision cao có thể downsample về precision thấp bằng folding đúng chuẩn.
- KMV bottom-k lớn hơn có thể cắt về k nhỏ hơn nếu hash universe giống nhau.
- Một số định dạng sketch có công cụ nâng cấp/đổi phiên bản chính thức.

**Không thể khôi phục thông tin đã mất**

- HLL precision thấp không thể nâng thành precision cao với độ chính xác tương đương dữ liệu gốc.
- KMV mẫu nhỏ không thể tạo lại bottom-k lớn hơn.
- Bloom filter không thể giảm FPR đã mất chỉ bằng cách đổi m hoặc k; nó không giữ danh sách khóa để băm lại.
- CMS width/depth nhỏ không thể được mở rộng chính xác thành ma trận lớn hơn nếu không có dữ liệu gốc hoặc thông tin bổ sung.

**Không có phép chuyển đổi an toàn chung**

- Bloom filters khác m, k hoặc hash seed không được OR trực tiếp.
- CMS khác row seeds không được cộng từng ô.
- MinHash khác permutation không được min từng thành phần.

Khi không có converter được tài liệu hóa, hãy từ chối merge thay vì tự phỏng đoán cách chuyển đổi.

## 22. Metadata nên lưu cùng mỗi sketch

Một định dạng sketch có thể mang metadata như:

```json
{
  "kind": "bloom",
  "format_version": 2,
  "hash_spec": {
    "algorithm": "blake2b-128",
    "seed_id": "membership-v3",
    "encoding": "utf-8",
    "canonicalization": "user-key-v2"
  },
  "parameters": {
    "m_bits": 9585058,
    "k": 7
  },
  "semantics": "set-membership",
  "source": {
    "partition_id": "shard-17",
    "epoch": 42
  }
}
```

Đây là minh họa metadata, không phải schema bắt buộc cho mọi thư viện. Tùy cấu trúc, cần thêm precision, width/depth, row seeds, counter width, sample size, total weight, estimator version hoặc số phần tử nguồn.

Metadata không nên chứa seed bí mật ở dạng rõ nếu seed là khóa bảo mật; có thể lưu ID tham chiếu tới secret/config đã quản lý. Nhưng ID phải phân giải được về cùng cấu hình khi merge.

## 23. Kiểm tra tương thích trước khi merge

Một API merge nên kiểm tra điều kiện tương thích trước khi thay đổi trạng thái:

```text
MERGE(left, right):
    if left.kind != right.kind:
        reject "different sketch kinds"

    if left.format_version is unsupported:
        reject "unsupported version"

    if left.semantics != right.semantics:
        reject "different data semantics"

    if left.hash_spec != right.hash_spec:
        reject "incompatible hashing"

    if not PARAMETERS_COMPATIBLE(left, right):
        reject "incompatible parameters"

    validate source/epoch and duplicate policy
    result = TYPE_SPECIFIC_MERGE(left, right)
    validate result invariants
    return result
```

Nên kiểm tra toàn bộ metadata trước, rồi mới tạo kết quả mới. Tránh sửa left từng phần rồi phát hiện giữa chừng rằng right không tương thích.

## 24. Python minh họa: ba phép merge khác nhau

Đoạn code sau tập trung vào semantics và guard tham số. Nó dùng integer để biểu diễn Bloom bitset, list register cho HLL và ma trận số nguyên cho Count-Min Sketch. Việc tạo hash và cập nhật dữ liệu được lược giản để làm nổi bật phép merge.

```python
class IncompatibleSketch(ValueError):
    pass


class BloomBits:
    def __init__(self, m, k, hash_spec, bits=0):
        if m <= 0 or k <= 0 or bits < 0 or bits.bit_length() > m:
            raise ValueError("invalid Bloom bitset parameters")
        self.m = m
        self.k = k
        self.hash_spec = hash_spec
        self.bits = bits

    def merge(self, other):
        if not isinstance(other, BloomBits):
            raise IncompatibleSketch("expected another BloomBits")
        if (self.m, self.k, self.hash_spec) != (
            other.m, other.k, other.hash_spec
        ):
            raise IncompatibleSketch("Bloom parameters do not match")
        return BloomBits(
            self.m, self.k, self.hash_spec, self.bits | other.bits
        )


class HLLRegisters:
    def __init__(self, precision, hash_spec, registers):
        if precision < 0:
            raise ValueError("precision must be non-negative")
        self.precision = precision
        self.hash_spec = hash_spec
        self.registers = list(registers)
        if len(self.registers) != 1 << precision:
            raise ValueError("register count must equal 2**precision")

    def merge(self, other):
        if not isinstance(other, HLLRegisters):
            raise IncompatibleSketch("expected another HLLRegisters")
        if (self.precision, self.hash_spec) != (
            other.precision, other.hash_spec
        ):
            raise IncompatibleSketch("HLL precision/hash do not match")
        merged = [
            max(a, b)
            for a, b in zip(self.registers, other.registers)
        ]
        return HLLRegisters(self.precision, self.hash_spec, merged)


class CountMin:
    def __init__(self, width, depth, row_hash_spec, table=None):
        if width <= 0 or depth <= 0:
            raise ValueError("width and depth must be positive")
        self.width = width
        self.depth = depth
        self.row_hash_spec = tuple(row_hash_spec)
        if len(self.row_hash_spec) != depth:
            raise ValueError("one hash specification is required per row")
        self.table = (
            [[0] * width for _ in range(depth)]
            if table is None else [list(row) for row in table]
        )
        if len(self.table) != depth or any(
            len(row) != width for row in self.table
        ):
            raise ValueError("table shape does not match width/depth")

    def merge(self, other):
        if not isinstance(other, CountMin):
            raise IncompatibleSketch("expected another CountMin")
        if (self.width, self.depth, self.row_hash_spec) != (
            other.width, other.depth, other.row_hash_spec
        ):
            raise IncompatibleSketch("Count-Min parameters do not match")
        merged = [
            [a + b for a, b in zip(row_a, row_b)]
            for row_a, row_b in zip(self.table, other.table)
        ]
        return CountMin(
            self.width, self.depth, self.row_hash_spec, merged
        )
```

Ba ví dụ cho thấy cùng tên gọi “merge” nhưng toán tử khác nhau:

- Bloom: OR để biểu diễn hợp membership.
- HLL: max để biểu diễn register state của hợp.
- CMS: cộng để biểu diễn tổng tần suất.

Trong hệ thống thật, cần bổ sung kiểm tra format version, hash normalization, counter overflow, dữ liệu nguồn trùng và giới hạn giá trị đầu vào. hash_spec ở ví dụ phải là metadata đã chuẩn hóa, không chỉ là nhãn tùy ý.

## 25. Ví dụ kiểm tra merge và retry

```python
bloom_a = BloomBits(1024, 4, "hash-v1", bits=0b0011)
bloom_b = BloomBits(1024, 4, "hash-v1", bits=0b1100)
merged_bloom = bloom_a.merge(bloom_b)
print(bin(merged_bloom.bits))
# 0b1111

hll_a = HLLRegisters(precision=2, hash_spec="hash-v1",
                     registers=[1, 0, 3, 2])
hll_b = HLLRegisters(precision=2, hash_spec="hash-v1",
                     registers=[0, 2, 1, 4])
merged_hll = hll_a.merge(hll_b)
print(merged_hll.registers)
# [1, 2, 3, 4]

cms_a = CountMin(2, 2, ("row-0", "row-1"),
                 [[1, 2], [3, 4]])
cms_b = CountMin(2, 2, ("row-0", "row-1"),
                 [[5, 6], [7, 8]])
merged_cms = cms_a.merge(cms_b)
print(merged_cms.table)
# [[6, 8], [10, 12]]
```

Merge Bloom hoặc HLL với cùng đầu vào lần nữa không đổi kết quả. Merge CMS lần nữa sẽ cộng thêm các counter lần nữa. Điều này cần được phản ánh trong chính sách retry của pipeline.

## 26. Merge phân cấp trong hệ thống phân tán

Với nhiều worker, có thể merge theo cây:

```text
       Sketch toàn cục
          /      \
       Merge    Merge
       /  \      /  \
      A    B    C    D
```

Nếu phép merge kết hợp, kết quả không phụ thuộc cách nhóm. Nếu còn giao hoán, thứ tự đến của worker cũng không quan trọng. Bloom OR, HLL max và CMS addition có hai tính chất này khi tham số tương thích.

Tuy nhiên, retry vẫn cần xét tính lũy đẳng. Với Bloom/HLL, merge lại cùng sketch không đổi trạng thái. Với CMS, phải:

- Gắn partition_id và epoch cho mỗi sketch.
- Ghi nhận batch đã được áp dụng.
- Dùng transaction/checkpoint hoặc deduplication key.
- Tránh cộng lại dữ liệu khi consumer nhận message lặp.

## 27. Phiên bản hóa và nâng cấp cấu trúc

Khi triển khai lâu dài, một worker có thể chạy phiên bản thư viện mới trong khi worker khác vẫn dùng phiên bản cũ. Ngay cả khi tên cấu trúc giống nhau, quy ước hash, register encoding hoặc estimator có thể thay đổi.

Nên phân biệt:

- **Format version:** cách serialize byte.
- **Algorithm version:** quy tắc cập nhật/merge nội tại.
- **Hash specification version:** thuật toán, seed, encoding, canonicalization.
- **Estimator version:** cách chuyển trạng thái sketch thành số ước lượng.

Hai sketch có thể merge state tương thích nhưng dùng estimator khác; khi đó dữ liệu hợp nhất có thể hợp lệ nhưng kết quả hiển thị khác. Ngược lại, hai sketch có format byte giống nhau nhưng hash seed khác thì không tương thích về semantics.

Nâng cấp an toàn thường gồm đọc phiên bản cũ, chuyển đổi bằng converter chính thức, kiểm tra invariant, rồi mới cho phép merge với phiên bản mới.

## 28. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| OR Bloom filter khác m hoặc k | Có thể tạo false negative hoặc sai membership | Yêu cầu cấu hình hash và kích thước giống nhau |
| Merge cùng kích thước nhưng khác seed | Cùng khóa ánh xạ tới bit khác nhau | So sánh hash specification |
| Cộng cardinality HLL của hai shard | Đếm trùng phần giao | Merge register bằng max |
| Cộng CMS từ hai snapshot chồng lấn | Đếm sự kiện lặp hai lần | Xác định semantics và deduplicate |
| Retry CMS merge mà không idempotency key | Counter bị cộng lặp | Theo dõi partition/epoch đã áp dụng |
| Lấy max CMS counter thay vì cộng | Mất đóng góp của một nguồn | Dùng phép cộng cho tổng tần suất |
| Cộng register HLL | Phá semantics cardinality | Dùng max từng register |
| MinHash khác permutation | Các thành phần không còn tương ứng | Kiểm tra thứ tự hash/permutation |
| Ghép reservoir đều từ hai shard khác kích thước | Mẫu thiên lệch về shard nhỏ | Dùng merge có trọng số và biết N_i |
| Nâng precision từ sketch nhỏ | Tạo thông tin không tồn tại | Rebuild hoặc chấp nhận precision thấp |
| Bỏ qua canonicalization | Khóa logic giống nhau hash khác nhau | Chuẩn hóa thống nhất trước khi hash |
| Chỉ kiểm tra class name | Bỏ sót version/shape/hash mismatch | Kiểm tra metadata đầy đủ |
| Sửa một phía trước khi xác minh tương thích | Trạng thái dở dang khi merge thất bại | Validate trước, tạo kết quả mới |
| Cho rằng mọi sketch đều mergeable | Kết quả có thể không có ý nghĩa | Kiểm tra hợp đồng merge của từng thuật toán |

## 29. Bài tập vận dụng

**Bài 1 — Ngữ nghĩa.** Vì sao hợp nhất hai cấu trúc xác suất cần biết phép toán trên dữ liệu gốc?

**Gợi ý:** Hợp tập hợp, cardinality, tổng tần suất và mẫu có semantics khác nhau.

**Bài 2 — Bloom.** Hai Bloom filter có cùng m,k nhưng khác seed có thể OR trực tiếp không?

**Gợi ý:** Không; cùng khóa có thể được ánh xạ tới các vị trí khác nhau.

**Bài 3 — HLL.** Phép toán nào được áp dụng cho register cùng chỉ số khi merge?

**Gợi ý:** Lấy max.

**Bài 4 — Count-Min.** Vì sao CMS merge bằng phép cộng không lũy đẳng?

**Gợi ý:** Cộng cùng ma trận lần nữa làm counter tăng gấp đôi.

**Bài 5 — Overlap.** Hai HLL biểu diễn hai snapshot có phần giao có thể merge để ước lượng cardinality hợp không?

**Gợi ý:** Có; phép max register biểu diễn hợp và xử lý phần tử trùng tự nhiên.

**Bài 6 — KMV.** Hai bottom-k sketch tương thích được merge như thế nào?

**Gợi ý:** Hợp hash, loại trùng và giữ k giá trị nhỏ nhất.

**Bài 7 — MinHash.** Điều kiện nào cần giống nhau để lấy min từng thành phần?

**Gợi ý:** Cùng số thành phần, hash/permutation và thứ tự thành phần.

**Bài 8 — Reservoir.** Vì sao cần biết số phần tử của từng nguồn khi merge reservoir?

**Gợi ý:** Để phân bổ số mẫu theo kích thước nguồn thay vì cho mỗi shard trọng số ngang nhau.

**Bài 9 — Precision.** HLL precision thấp có thể nâng thành precision cao bằng cách nhân bản register không?

**Gợi ý:** Không; dữ liệu chi tiết đã mất.

**Bài 10 — Metadata.** Hãy liệt kê ít nhất bốn trường cần kiểm tra trước khi merge.

**Gợi ý:** Kind/version, hash spec, seed, dimensions, precision, semantics.

**Bài 11 — Retry.** Với pipeline at-least-once, cấu trúc nào trong bảng có thể merge lặp an toàn theo toán tử chuẩn?

**Gợi ý:** Bloom OR, HLL max, KMV union và MinHash min có tính lũy đẳng; CMS addition thì không.

**Bài 12 — Chọn cấu trúc.** Cần hợp số phần tử phân biệt từ nhiều shard có overlap. Nên dùng cấu trúc nào trong các ví dụ?

**Gợi ý:** HyperLogLog và merge bằng max register.

## 30. Checklist trước khi hợp nhất

Trước mỗi thao tác merge, hãy kiểm tra:

1. **Kind:** hai đối tượng có cùng loại và biến thể sketch?
2. **Semantics:** cần hợp tập hợp, cộng tần suất, cardinality hay hợp mẫu?
3. **Version:** format, algorithm và estimator version có tương thích?
4. **Canonicalization:** khóa được chuẩn hóa giống nhau?
5. **Encoding:** byte encoding và serialization giống nhau?
6. **Hash:** thuật toán, seed, key và domain separation có giống?
7. **Shape:** m, k, precision, width, depth hoặc sample size có tương thích?
8. **Indexing:** thứ tự hàng/register và modulo/index convention có giống?
9. **Counters:** kiểu số, signedness và overflow policy có tương thích?
10. **Overlap:** nguồn là partition rời nhau hay snapshot chồng lấn?
11. **Idempotency:** merge lặp có làm thay đổi kết quả?
12. **Metadata:** có partition ID, epoch, source size hoặc total weight cần thiết?
13. **Conversion:** khác tham số có converter được tài liệu hóa?
14. **Validation:** kết quả sau merge có giữ invariant?
15. **Retry:** pipeline có deduplicate batch khi phép merge không lũy đẳng?
16. **Fallback:** nếu không tương thích, có thể rebuild từ dữ liệu gốc không?

## 31. Tổng kết

**Hợp nhất cấu trúc xác suất chỉ đúng khi phép merge phản ánh đúng ngữ nghĩa dữ liệu và các tham số của hai cấu trúc tương thích.** Bloom filter dùng OR bit để biểu diễn hợp membership; HyperLogLog dùng max từng register để ước lượng cardinality hợp; Count-Min Sketch cộng counter để biểu diễn tổng tần suất; KMV hợp các hash nhỏ nhất; MinHash lấy min từng thành phần; reservoir sample cần merge có trọng số dựa trên kích thước nguồn.

Trước khi merge, hãy xác minh loại thuật toán, phiên bản, canonicalization, encoding, hash/seed, dimensions, precision, thứ tự hàng/register và metadata nguồn. Cần đặc biệt phân biệt snapshot chồng lấn với partition rời nhau: Bloom/HLL biểu diễn hợp nên xử lý phần tử trùng tự nhiên, còn CMS addition có thể đếm lặp. Cũng cần phân biệt tính giao hoán, kết hợp và lũy đẳng để thiết kế retry và merge phân cấp.

Nếu tham số không tương thích, chỉ chuyển đổi khi có thuật toán được xác định và bảo toàn semantics; nếu không, từ chối merge hoặc xây lại từ dữ liệu gốc. **Metadata tương thích là một phần của cấu trúc xác suất, không phải thông tin phụ có thể bỏ qua.**
