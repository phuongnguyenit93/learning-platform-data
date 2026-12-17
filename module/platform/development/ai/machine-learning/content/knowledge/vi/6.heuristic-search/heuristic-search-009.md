# Thuật toán di truyền với mã hóa nghiệm, chọn lọc, lai ghép và đột biến

Có những bài toán mà ta biết **một lời giải hợp lệ trông như thế nào** và **cách chấm điểm lời giải**, nhưng rất khó tìm phương án tốt nhất bằng cách thử toàn bộ. Ví dụ: lựa chọn công việc trong giới hạn ngân sách, chọn tập đặc trưng cho mô hình học máy, sắp lịch có ràng buộc hoặc thiết kế lộ trình.

**Thuật toán di truyền (Genetic Algorithm – GA)** là phương pháp tìm kiếm heuristic thuộc nhóm **thuật toán tiến hóa**. GA duy trì một *quần thể* các phương án, đánh giá chất lượng từng phương án, chọn các phương án làm cha mẹ và tạo thế hệ mới bằng **lai ghép (crossover)** và **đột biến (mutation)**. Qua nhiều thế hệ, quần thể có thể tìm ra nghiệm tốt hơn nhưng **không bảo đảm luôn đạt tối ưu toàn cục**.

Trong module **AI_MACHINE_LEARNING**, GA giúp chuyển một số bài toán thực tế thành **bài toán tìm kiếm và tối ưu hóa**, bên cạnh các hướng suy luận và học máy. Nó cũng có thể hỗ trợ chọn đặc trưng hoặc siêu tham số trước khi huấn luyện, so sánh mô hình học máy cổ điển và phân tích khả năng khái quát hóa. Cần cân nhắc GA với các thuật toán chính xác, heuristic đơn giản và phương pháp tối ưu hóa khác dựa trên mục tiêu, dữ liệu và ngân sách tính toán.

Sau bài học, bạn có thể:

- Phân biệt **không gian nghiệm, biểu diễn genotype/phenotype, hàm mục tiêu, ràng buộc và fitness**.
- Chọn cách **mã hóa chromosome** và toán tử thích hợp cho bài toán nhị phân, số nguyên, số thực hoặc hoán vị.
- Giải thích và triển khai **chọn lọc, lai ghép, đột biến và elitism**.
- Tính tay một thế hệ GA, sau đó triển khai phiên bản Python tự chứa.
- Nhận diện hội tụ sớm, xử lý nghiệm không hợp lệ và đánh giá kết quả qua nhiều seed.

## 1. Khi nào nên dùng GA?

Giả sử nhóm phát triển nội dung có nhiều hoạt động cải thiện khóa học, nhưng ngân sách chỉ đủ triển khai một số hoạt động. Mỗi hoạt động có **chi phí** và **giá trị ước lượng**. Nhóm cần chọn tổ hợp có tổng giá trị lớn nhất trong giới hạn chi phí.

Bài toán cần xác định:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Không gian nghiệm | Có những quyết định nào? | Chọn hoặc không chọn từng hoạt động |
| Ràng buộc | Điều gì khiến nghiệm không khả thi? | Tổng chi phí vượt ngân sách |
| Hàm mục tiêu | Giá trị nào muốn tối đa/giảm thiểu? | Tổng giá trị của hoạt động đã chọn |
| Hàm đánh giá | Tính chất lượng của nghiệm bằng cách nào? | Điểm fitness cho nghiệm hợp lệ |
| Đầu ra | Cần hành động dựa trên thông tin nào? | Tổ hợp hoạt động, chi phí và giá trị |

Với `n` quyết định nhị phân, không gian có `2^n` tổ hợp. Với `n` nhỏ, duyệt toàn bộ rất tốt vì có thể tìm nghiệm tối ưu chính xác. Với `n` lớn và nhiều ràng buộc, phép duyệt có thể quá tốn kém.

GA hữu ích khi **có thể mã hóa và đánh giá các nghiệm ứng viên**, nhưng chưa có phương pháp chính xác hiệu quả trong giới hạn tài nguyên. Nó không tự biết mục tiêu của tổ chức: nếu fitness được định nghĩa sai, GA có thể tối ưu rất giỏi **một đại lượng không phản ánh giá trị thật**.

### GA khác các cách tìm kiếm khác ở đâu?

| Phương pháp | Cách tìm kiếm | Đặc trưng |
| --- | --- | --- |
| Duyệt toàn bộ | Đánh giá mọi phương án | Bảo đảm tối ưu khi duyệt đủ không gian hữu hạn |
| Quy hoạch động | Khai thác bài toán con có cấu trúc | Có thể tối ưu khi mô hình và điều kiện phù hợp |
| Greedy | Chọn bước tốt nhất tại chỗ | Nhanh nhưng không luôn tối ưu |
| Hill climbing | Sửa một nghiệm hiện tại để tăng điểm | Có thể kẹt ở cực trị cục bộ |
| **GA** | Duy trì quần thể và tạo hậu duệ | Khám phá nhiều phương án, kết quả ngẫu nhiên, không bảo đảm tối ưu |
| A* / UCS | Mở rộng frontier theo chi phí/heuristic | Có điều kiện bảo đảm tối ưu trên không gian trạng thái |

GA **không đồng nghĩa học có giám sát**: thuật toán có thể tìm cách bố trí tài nguyên mà không cần cặp dữ liệu huấn luyện `(X,y)`. Nếu dùng mô hình dự đoán để ước lượng fitness, sai số của mô hình dự đoán cũng ảnh hưởng đến kết quả tối ưu.

## 2. Các thành phần và vòng đời GA

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Gene** | Một thành phần của mã hóa | Bit `0` hoặc `1` để không chọn/chọn mục |
| **Chromosome / genome** | Bộ gene của một nghiệm ứng viên | `[1, 0, 1, 0, 0]` |
| **Genotype** | Biểu diễn trong thuật toán | Chuỗi 5 bit |
| **Phenotype** | Nghiệm thực sau giải mã | Các hoạt động số 1 và 3 |
| **Individual** | Một cá thể trong quần thể | Một bộ lựa chọn |
| **Population** | Tập các cá thể cùng thế hệ | 30 bộ lựa chọn |
| **Fitness** | Chỉ số chất lượng dùng để chọn lọc | Tổng lợi ích của tổ hợp hợp lệ |
| **Generation** | Một vòng cập nhật quần thể | Quần thể mới |
| **Selection** | Chọn cha mẹ để tạo con | Tournament selection |
| **Crossover** | Kết hợp gene của cha mẹ | Lai một điểm cắt |
| **Mutation** | Thay đổi ngẫu nhiên gene | Lật bit |
| **Elitism** | Giữ một số cá thể tốt không thay đổi | Sao chép 2 cá thể tốt nhất |

Quy trình thường gặp:

```text
Khởi tạo quần thể ngẫu nhiên hoặc theo heuristic
                      |
                      v
              Tính fitness
                      |
                      v
           Lưu nghiệm tốt nhất
                      |
               Đã dừng? -------- Có ------> Xuất nghiệm tốt nhất
                      |
                     Chưa
                      v
             Giữ các cá thể elite
                      |
                      v
             Chọn cặp cha mẹ
                      |
                      v
           Lai ghép (theo xác suất)
                      |
                      v
             Đột biến từng gene
                      |
                      v
         Đánh giá và tạo thế hệ mới
                      |
                Lặp lại vòng
```

Không phải **mọi cá thể** của thế hệ mới đều tốt hơn thế hệ cũ. Lai ghép và đột biến thường sinh cả nghiệm tốt lẫn kém. Nếu fitness cố định và có elitism sao chép nguyên trạng cá thể tốt nhất, **fitness tốt nhất trong quần thể** không giảm qua các thế hệ, nhưng fitness trung bình vẫn có thể giảm.

## 3. Mã hóa nghiệm: genotype và phenotype

Mã hóa quyết định **không gian mà GA có thể tìm kiếm** và liệu các toán tử có thường xuyên tạo nghiệm hợp lệ hay không.

### 3.1. Mã hóa nhị phân

Với `n` quyết định chọn/bỏ:

\[
\mathbf{x}=(x_1,\ldots,x_n), \qquad x_i\in\{0,1\}.
\]

Ví dụ `[1, 0, 1, 0, 0]` nghĩa là chọn hai hoạt động 1 và 3.

- **Lai ghép:** trao đổi đoạn bit của hai chromosome.
- **Đột biến:** lật bit từ 0 sang 1 hoặc ngược lại.
- **Kiểm tra:** tổng chi phí, giới hạn số mục, điều kiện phụ thuộc.

Biểu diễn nhị phân phù hợp với bài toán chọn tập đặc trưng, tập hạng mục và quyết định bật/tắt.

### 3.2. Mã hóa số nguyên

Ví dụ `[2, 0, 3]` biểu diễn số nhân sự ở ba ca, với mỗi gene trong `{0,1,2,3,4,5}`. Mutation có thể tăng/giảm một đơn vị; crossover phải được kiểm tra để không phá điều kiện tổng số nhân sự hoặc ca bắt buộc.

### 3.3. Mã hóa số thực

Ví dụ `[0.15, 2.4, 0.8]` biểu diễn tham số liên tục. Một kiểu **lai ghép số học**:

\[
z_i=\alpha x_i+(1-\alpha)y_i,\qquad 0\le\alpha\le1.
\]

Đột biến có thể cộng nhiễu nhỏ vào gene, rồi xử lý miền giá trị. Nếu tham số dương thay đổi qua nhiều bậc độ lớn, mã hóa ở thang log có thể thích hợp hơn thang tuyến tính.

### 3.4. Mã hóa hoán vị

Ví dụ `[B, D, A, C]` là thứ tự thực hiện bốn công việc; mỗi công việc phải xuất hiện đúng một lần. Lai ghép một điểm thông thường trên hai hoán vị **có thể làm trùng phần tử và thiếu phần tử**.

Với hoán vị, thường sử dụng **order crossover (OX)**, **partially mapped crossover (PMX)** hoặc đột biến **swap** (đổi chỗ hai vị trí), **inversion** (đảo một đoạn). Ngay cả toán tử bảo toàn hoán vị vẫn có thể vi phạm ràng buộc thứ tự trước–sau hoặc nguồn lực của bài toán cụ thể.

| Kiểu chromosome | Ứng dụng | Mutation gợi ý | Rủi ro chính |
| --- | --- | --- | --- |
| Bit | Chọn tập mục | Bit-flip | Vượt ngân sách |
| Số nguyên | Phân bổ số lượng | Tăng/giảm trong cận | Vượt tổng nguồn lực |
| Số thực | Tham số liên tục | Nhiễu có giới hạn | Ra khỏi miền hợp lệ |
| Hoán vị | Xếp thứ tự | Swap/inversion | Trùng, thiếu hoặc sai phụ thuộc |

**Quy tắc thiết kế:** genotype phải giải mã được thành nghiệm có ý nghĩa. Nếu nhiều chromosome dẫn tới nghiệm không thực thi được, hãy cân nhắc cách mã hóa khác, phép sửa nghiệm hoặc toán tử tôn trọng ràng buộc.

## 4. Bài toán xuyên suốt: chiếc ba lô 0/1

Xét **5 hoạt động giả lập**, mỗi hoạt động có chi phí `w_i` và giá trị `v_i` theo **điểm quy ước**, chỉ để thực hành tính toán:

| Hoạt động `i` | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chi phí `w_i` | 2 | 3 | 4 | 5 | 7 |
| Giá trị `v_i` | 6 | 5 | 8 | 9 | 13 |

Ngân sách tối đa `C=10`. Đặt `x_i=1` nếu chọn hoạt động `i`:

\[
\max_{\mathbf{x}\in\{0,1\}^{5}}
 V(\mathbf{x})=\sum_{i=1}^{5}v_i x_i
\qquad\text{sao cho}\qquad
W(\mathbf{x})=\sum_{i=1}^{5}w_i x_i\le10.
\]

Để giữ phần lập trình rõ ràng, sử dụng hàm fitness:

\[
F(\mathbf{x})=
\begin{cases}
V(\mathbf{x}), & W(\mathbf{x})\le10,\\
0, & W(\mathbf{x})>10.
\end{cases}
\]

Với ví dụ này, **giá trị của mọi hoạt động đều dương**, nên nghiệm vi phạm ngân sách có fitness 0 sẽ không được ưu tiên hơn nghiệm hợp lệ có giá trị dương. Nhược điểm: các nghiệm vi phạm ít hay nhiều đều bị chấm 0; nếu đa số cá thể bất hợp lệ, chọn lọc có thể trở nên kém thông tin.

### 4.1. Giải mã các cá thể

| Cá thể | Chromosome | Hoạt động được chọn | Tổng chi phí | Tổng giá trị | Fitness |
| --- | --- | --- | ---: | ---: | ---: |
| A | `10100` | 1, 3 | 2 + 4 = 6 | 6 + 8 = 14 | 14 |
| B | `01010` | 2, 4 | 3 + 5 = 8 | 5 + 9 = 14 | 14 |
| C | `11010` | 1, 2, 4 | 2 + 3 + 5 = 10 | 6 + 5 + 9 = 20 | 20 |
| D | `00101` | 3, 5 | 4 + 7 = 11 | 8 + 13 = 21 | **0**, không hợp lệ |

D có tổng giá trị 21 nhưng **vượt ngân sách** nên không thể đưa vào thực thi. C có giá trị 20 và hợp lệ. Vì chỉ có `2^5=32` tổ hợp, ta có thể duyệt toàn bộ và xác minh rằng **20 là giá trị tối ưu** của bộ dữ liệu nhỏ này. Ở bài toán lớn, duyệt toàn bộ có thể không khả thi.

Đây là một ví dụ về lý do phải báo cáo **tính khả thi** riêng với điểm fitness: một phương án có giá trị mục tiêu cao chưa chắc được phép chọn.

## 5. Chọn lọc (selection): ai được làm cha mẹ?

Chọn lọc thường tăng cơ hội sinh sản của cá thể có fitness cao; tuy nhiên việc vẫn cho các cá thể khác một số cơ hội có thể giúp **duy trì đa dạng**. Có ba phương pháp phổ biến.

### 5.1. Roulette wheel: chọn tỷ lệ theo fitness

Với fitness không âm và tổng fitness dương:

\[
P(\text{chọn cá thể }i)=\frac{F_i}{\sum_{j=1}^{N}F_j}.
\]

Quần thể A, B, C, D ở trên có tổng fitness `14+14+20+0=48`:

| Cá thể | Xác suất trong một lần chọn |
| --- | ---: |
| A | `14/48 \(\approx 29{,}17\%\)` |
| B | `14/48 \(\approx 29{,}17\%\)` |
| C | `20/48 \(\approx 41{,}67\%\)` |
| D | 0% |

C được chọn **thường xuyên hơn**, nhưng không phải luôn được chọn. Nếu tất cả fitness bằng 0, mẫu số bằng 0 và cần quy tắc dự phòng (ví dụ chọn ngẫu nhiên đồng đều hoặc thay đổi cơ chế fitness). Nếu fitness âm hoặc thang điểm chênh lệch cực lớn, roulette trực tiếp cũng có thể không phù hợp.

### 5.2. Tournament selection: chọn lọc giải đấu

Một **giải đấu kích thước `k`** hoạt động như sau:

1. Lấy ngẫu nhiên `k` cá thể trong quần thể (có thể **lấy có hoàn lại**).
2. Chọn cá thể có fitness cao nhất trong nhóm.
3. Lặp lại để chọn người cha/mẹ tiếp theo.

Nếu giải đấu chỉ gồm A (14) và C (20), C thắng. Nếu gồm A và B cùng 14, kết quả tùy quy tắc xử lý hòa. **Kích thước giải đấu `k`** điều khiển áp lực chọn lọc: `k` lớn làm cá thể tốt dễ được chọn hơn nhưng có thể khiến quần thể mất đa dạng nhanh.

Tournament không đòi hỏi fitness không âm nên phù hợp với bài toán có thang điểm đặc biệt; mã Python ở mục 10 sử dụng phương pháp này.

### 5.3. Rank selection: chọn theo thứ hạng

Thay vì gán xác suất trực tiếp theo giá trị fitness, sắp xếp các cá thể rồi gán cơ hội theo **thứ hạng**. Cách này giảm tác động của chênh lệch fitness rất lớn nhưng cần định nghĩa cách phá hòa.

**Selection của cha mẹ và elitism không giống nhau:** chọn lọc chọn ai được tạo con; **elitism** quyết định cá thể tốt nào được giữ nguyên sang thế hệ sau.

## 6. Lai ghép (crossover): kết hợp thông tin cha mẹ

**One-point crossover** chọn một điểm cắt giữa hai gene và trao đổi hai phần đuôi.

Với A và B ở mục 4, cắt **sau bit thứ hai**:

```text
Cha A: 1 0 | 1 0 0     F(A) = 14
Cha B: 0 1 | 0 1 0     F(B) = 14
           ^
         Điểm cắt

Con 1:  1 0 | 0 1 0  => 10010
Con 2:  0 1 | 1 0 0  => 01100
```

- **Con 1 `10010`:** chọn hoạt động 1, 4, chi phí 2 + 5 = 7, giá trị 6 + 9 = **15**.
- **Con 2 `01100`:** chọn hoạt động 2, 3, chi phí 3 + 4 = 7, giá trị 5 + 8 = **13**.

Như vậy một con tốt hơn cha mẹ, con còn lại kém hơn: **lai ghép không bảo đảm cải thiện fitness**.

### Xác suất lai ghép `p_c`

Với `p_c=0{,}8`, một cách triển khai điển hình là mỗi cặp cha mẹ có **80% xác suất được lai ghép**; nếu không, hai con là bản sao cha mẹ trước khi áp dụng mutation. Tham số này là một giả định ban đầu để thử nghiệm, không có một giá trị tốt nhất cho mọi bài toán.

Các biến thể:

- **Two-point crossover:** trao đổi một đoạn nằm giữa hai điểm cắt.
- **Uniform crossover:** chọn nguồn gene của từng vị trí theo mặt nạ ngẫu nhiên.
- **Arithmetic crossover:** trộn các gene số thực.
- **OX/PMX:** phục vụ nghiệm dạng hoán vị.

Nếu hai gene có phụ thuộc nghiệp vụ, một điểm cắt tùy ý có thể phá cấu trúc tốt; cần thiết kế **biểu diễn và toán tử** cùng nhau.

## 7. Đột biến (mutation): tạo biến thiên mới

Với chromosome nhị phân, **bit-flip mutation** đảo mỗi bit độc lập theo xác suất `p_m`:

\[
x'_i=
\begin{cases}
1-x_i,&\text{với xác suất }p_m,\\
x_i,&\text{với xác suất }1-p_m.
\end{cases}
\]

Từ con 1 ở mục 6, lật bit thứ hai:

```text
Trước:  1 0 0 1 0  => 10010, chi phí 7, fitness 15
          ^
       Lật bit 2
Sau:    1 1 0 1 0  => 11010, chi phí 10, fitness 20
```

Đột biến đã tạo phương án tốt hơn. Nhưng nếu lật một bit khác, con có thể **giảm giá trị** hoặc **vượt ngân sách**. Vì vậy, sau mutation luôn cần đánh giá lại nghiệm.

Với `L` bit và xác suất lật độc lập `p_m`, số bit bị lật `K` có kỳ vọng:

\[
\mathbb{E}[K]=Lp_m.
\]

Một lựa chọn khởi đầu thường gặp là `p_m\approx 1/L`, nghĩa là **số bit lật kỳ vọng** bằng khoảng 1 mỗi cá thể. Không có nghĩa mỗi cá thể chắc chắn bị lật đúng một bit: số bit thay đổi vẫn là ngẫu nhiên.

- Mutation quá thấp: quần thể có thể đồng nhất và hội tụ sớm.
- Mutation quá cao: có thể phá nhiều cấu trúc tốt, khiến hành vi gần tìm kiếm ngẫu nhiên.
- Mutation hợp lý: tạo đủ đa dạng để khám phá nhưng vẫn giữ được thông tin tốt từ chọn lọc và lai ghép.

## 8. Xử lý ràng buộc và tính khả thi

Sau crossover/mutation, một chromosome có thể vi phạm ngân sách, giới hạn nhân sự, điều kiện thứ tự hoặc số lượng mục. Một số chiến lược:

| Cách xử lý | Mô tả | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Điểm 0 cho nghiệm vi phạm | Đặt `F=0` nếu không khả thi | Dễ cài đặt | Không phân biệt vi phạm ít và nhiều |
| Hàm phạt (penalty) | Trừ điểm theo mức vi phạm | Có thể cung cấp tín hiệu cải thiện | Cần chọn hệ số phạt |
| Repair | Sửa chromosome để thỏa ràng buộc | Dễ giữ quần thể hợp lệ | Cách sửa có thể thiên lệch lời giải |
| Toán tử bảo toàn hợp lệ | Chỉ sinh nghiệm trong miền hợp lệ | Ít đánh giá vô ích | Khó thiết kế khi ràng buộc phức tạp |

Ví dụ hàm phạt:

\[
F_\lambda(\mathbf{x})=
V(\mathbf{x})-\lambda\max(0,W(\mathbf{x})-10).
\]

Với D (`W=11`, `V=21`), chọn `\lambda=5` cho `F_\lambda(D)=21-5=16`. D **vẫn không hợp lệ**, dù có fitness dương. Không được coi việc tối ưu điểm phạt là bằng chứng ràng buộc đã được đáp ứng; trước khi xuất phương án cần kiểm tra ràng buộc riêng.

Một cách **repair** cho knapsack là bỏ lần lượt các hoạt động đã chọn theo một quy tắc xác định cho đến khi vừa ngân sách. Tuy nhiên, chọn bỏ hoạt động nào ảnh hưởng mạnh đến chất lượng lời giải. Với hoán vị, nên dùng các phép lai ghép chuyên biệt nhằm duy trì tính “mỗi phần tử một lần” thay vì sửa mọi con sai.

## 9. Elitism, thay thế quần thể và hội tụ

Nếu thế hệ sau chỉ gồm con của các phép lai ghép và đột biến, ta có thể làm mất nghiệm tốt nhất đã gặp. **Elitism** sao chép `e` cá thể có fitness cao nhất từ thế hệ hiện tại sang thế hệ kế tiếp **không biến đổi**.

Nếu fitness không đổi giữa các thế hệ, không có sai số đánh giá và elite được giữ nguyên:

\[
\max_{\mathbf{x}\in P_{t+1}}F(\mathbf{x})
\ge\max_{\mathbf{x}\in P_t}F(\mathbf{x}).
\]

Bất đẳng thức này nói **điểm tốt nhất không giảm**; nó **không chứng minh** điểm trung bình tăng hoặc GA tìm được tối ưu toàn cục. Giữ quá nhiều elite có thể làm quần thể thiếu đa dạng.

Để luôn biết phương án tốt nhất từng gặp, có thể lưu **best-so-far** ở một biến riêng. Nếu fitness dựa trên mô phỏng ngẫu nhiên hoặc thay đổi theo thời gian, kết quả so sánh cần được kiểm soát (đánh giá lại, dùng seed hay dữ liệu phù hợp); không áp dụng máy móc tính đơn điệu cho fitness thay đổi.

**Hội tụ sớm** xảy ra khi quần thể trở nên quá giống nhau và ngừng tạo cải thiện đáng kể, dù còn vùng nghiệm tốt hơn. Có thể xem xét:

- Giảm áp lực chọn lọc hoặc số elite.
- Điều chỉnh mutation hoặc bổ sung cá thể mới.
- Dùng biểu diễn/crossover phù hợp hơn với cấu trúc lời giải.
- Chạy độc lập với nhiều seed để kiểm tra khả năng mắc cực trị cục bộ.

Việc không cải thiện qua một số thế hệ **không phải bằng chứng đạt tối ưu**.

## 10. Ví dụ Python tự chứa: knapsack với tournament, crossover và mutation

Mã sau chỉ dùng thư viện chuẩn Python. Nó sử dụng đúng dữ liệu ở mục 4, giữ 2 elite, tạo những con còn lại bằng tournament selection, one-point crossover và bit-flip mutation. **Không cần tải dữ liệu từ bên ngoài.**

```python
from itertools import product
from random import Random

WEIGHTS = (2, 3, 4, 5, 7)
VALUES = (6, 5, 8, 9, 13)
CAPACITY = 10
GENE_COUNT = len(WEIGHTS)

POPULATION_SIZE = 24
GENERATIONS = 60
ELITE_COUNT = 2
TOURNAMENT_SIZE = 3
CROSSOVER_RATE = 0.80
MUTATION_RATE = 1 / GENE_COUNT


def total_weight(chromosome):
    return sum(bit * w for bit, w in zip(chromosome, WEIGHTS))


def total_value(chromosome):
    return sum(bit * v for bit, v in zip(chromosome, VALUES))


def feasible(chromosome):
    return total_weight(chromosome) <= CAPACITY


def fitness(chromosome):
    return total_value(chromosome) if feasible(chromosome) else 0


def tournament_select(population, rng):
    # Lấy có hoàn lại; cá thể có điểm cao nhất thắng giải đấu.
    contestants = [
        population[rng.randrange(len(population))]
        for _ in range(TOURNAMENT_SIZE)
    ]
    return max(contestants, key=fitness).copy()


def crossover(parent_a, parent_b, rng):
    if rng.random() >= CROSSOVER_RATE:
        return parent_a.copy(), parent_b.copy()

    cut = rng.randrange(1, GENE_COUNT)
    child_a = parent_a[:cut] + parent_b[cut:]
    child_b = parent_b[:cut] + parent_a[cut:]
    return child_a, child_b


def mutate(chromosome, rng):
    # Tạo list mới, không sửa trực tiếp cha mẹ hoặc elite.
    return [
        1 - bit if rng.random() < MUTATION_RATE else bit
        for bit in chromosome
    ]


def run_ga(seed=42):
    rng = Random(seed)
    population = [
        [rng.randrange(2) for _ in range(GENE_COUNT)]
        for _ in range(POPULATION_SIZE)
    ]

    best = max(population, key=fitness).copy()
    history = []

    for generation in range(GENERATIONS + 1):
        champion = max(population, key=fitness)
        if fitness(champion) > fitness(best):
            best = champion.copy()
        history.append(fitness(best))

        if generation == GENERATIONS:
            break

        elites = sorted(population, key=fitness, reverse=True)[:ELITE_COUNT]
        next_population = [chromosome.copy() for chromosome in elites]

        while len(next_population) < POPULATION_SIZE:
            parent_a = tournament_select(population, rng)
            parent_b = tournament_select(population, rng)
            child_a, child_b = crossover(parent_a, parent_b, rng)

            for child in (child_a, child_b):
                if len(next_population) < POPULATION_SIZE:
                    next_population.append(mutate(child, rng))

        population = next_population

    return best, history


ga_best, ga_history = run_ga(seed=42)
print(
    "GA result:", ga_best,
    "weight:", total_weight(ga_best),
    "value:", total_value(ga_best),
    "fitness:", fitness(ga_best),
)
print("Best-so-far first / last:", ga_history[0], ga_history[-1])

# Bài toán có 5 bit: so sánh với đáp án chính xác bằng duyệt toàn bộ.
candidates = [
    list(bits)
    for bits in product((0, 1), repeat=GENE_COUNT)
    if feasible(bits)
]
exact_best = max(candidates, key=total_value)
print(
    "Exact baseline:", exact_best,
    "weight:", total_weight(exact_best),
    "value:", total_value(exact_best),
)
assert total_value(exact_best) == 20
```

### 10.1. Giải thích các phần của mã

- **Khởi tạo:** mỗi gene được lấy ngẫu nhiên 0 hoặc 1, chưa bảo đảm nghiệm hợp lệ. Nghiệm vượt ngân sách được chấm fitness 0.
- **Fitness:** toàn bộ phép so sánh fitness dựa trên cùng dữ liệu, cùng điều kiện ngân sách.
- **Tournament:** lấy 3 cá thể có hoàn lại rồi chọn điểm cao nhất để tạo cha hoặc mẹ.
- **Lai ghép:** mỗi cặp có 80% xác suất đổi đoạn gene; nếu không, trả bản sao.
- **Đột biến:** mỗi bit của con có xác suất `1/5` bị lật độc lập.
- **Elitism:** giữ nguyên 2 cá thể tốt nhất trong thế hệ hiện tại; các con được thêm vào đến đủ 24 cá thể.
- **Best-so-far:** lưu **bản sao** cá thể tốt nhất từng gặp, tránh trường hợp tham chiếu list bị thay đổi.
- **Đáp án chuẩn:** duyệt đủ 32 tổ hợp để xác nhận bộ dữ liệu minh họa có nghiệm tốt nhất giá trị 20.

Trong ví dụ, việc dùng `.copy()` rất quan trọng vì chromosome là `list` có thể thay đổi. Một mutation tại chỗ trên list dùng chung có thể làm thay đổi cả cha mẹ hoặc elite mà không chủ ý.

**Không khẳng định GA luôn tìm được 20.** Kết quả GA phụ thuộc seed, khởi tạo, selection, crossover và mutation. Cùng seed và cùng cách chạy thường tái lập được cùng tiến trình; thử seed khác để xem độ ổn định. Đáp án **chính xác 20** ở đây đến từ **duyệt toàn bộ**, không đến từ một bảo đảm của GA.

### 10.2. Vì sao cần chuẩn hóa việc đánh giá?

Chỉ số `ga_history` lưu **best-so-far** nên không giảm trong ví dụ có fitness cố định. Nhưng nếu muốn phân tích đầy đủ nên lưu thêm:

- Fitness tốt nhất và trung bình của **từng thế hệ**.
- Tỷ lệ cá thể **hợp lệ**.
- Số chromosome **khác nhau** để phản ánh độ đa dạng.
- Số lần tính fitness, thời gian chạy và mức dùng bộ nhớ.
- Số thế hệ không cải thiện cùng giá trị tốt nhất qua **nhiều seed độc lập**.

Khi tăng số gene, số tổ hợp `2^n` tăng nhanh nên không thể lúc nào cũng tính nghiệm tối ưu chính xác. Khi đó dùng baseline khả thi như greedy, heuristic chuyên dụng hoặc một solver có giới hạn thời gian, với ngân sách đánh giá công bằng.

## 11. Tham số và điều kiện dừng

| Tham số | Vai trò | Điều cần theo dõi |
| --- | --- | --- |
| `population_size` | Số cá thể mỗi thế hệ | Tăng độ phủ nghiệm nhưng tốn lượt đánh giá |
| `tournament_size` | Áp lực chọn lọc | Quá lớn dễ làm giảm đa dạng |
| `crossover_rate` | Tần suất trộn gene cha mẹ | Phụ thuộc biểu diễn và giá trị kết hợp gene |
| `mutation_rate` | Tần suất đổi gene | Quá thấp dễ đứng yên, quá cao dễ phá cấu trúc tốt |
| `elite_count` | Số nghiệm tốt giữ nguyên | Bảo toàn nghiệm nhưng có thể gây hội tụ sớm |
| `max_generations` | Số vòng lặp tối đa | Chi phí tính toán |
| `stagnation_limit` | Số vòng liên tục không cải thiện trước khi dừng | Dừng sớm có thể bỏ qua cải thiện xuất hiện muộn |

Các **điều kiện dừng** có thể kết hợp:

1. Đạt ngưỡng số thế hệ hoặc **số lần đánh giá fitness**.
2. Đạt chất lượng mục tiêu được xác nhận trước.
3. Best-so-far không cải thiện trong một số thế hệ nhất định.
4. Đạt giới hạn thời gian hoặc bộ nhớ.

Nếu một lần tính fitness đòi hỏi huấn luyện mô hình học máy hoặc chạy mô phỏng tốn nhiều phút, số **fitness evaluations** là thước đo chi phí quan trọng hơn riêng số thế hệ. Dừng do không cải thiện không có nghĩa đã chứng minh tìm thấy tối ưu toàn cục.

## 12. Đánh giá hiệu quả của GA

Một nghiệm tốt trong một lần chạy chưa đủ chứng minh GA phù hợp với bài toán thực tế.

### 12.1. So sánh baseline công bằng

- Với bài toán nhỏ, sử dụng **duyệt toàn bộ** để kiểm tra tính đúng đắn của fitness và nghiệm tối ưu.
- Với bài toán lớn, so sánh với một heuristic tham lam, tìm kiếm ngẫu nhiên có kiểm soát hoặc quy trình hiện hành.
- Giữ **cùng hàm mục tiêu và ràng buộc**, cố gắng đối chiếu dưới cùng giới hạn thời gian hoặc số lần đánh giá.
- Báo cáo cả **giá trị mục tiêu**, **tính khả thi**, **chi phí tính toán** và **độ ổn định**.

### 12.2. Chạy nhiều seed độc lập

| Chỉ số | Giúp trả lời |
| --- | --- |
| Fitness tốt nhất cuối mỗi lần | Phương án cuối tốt đến đâu? |
| Trung vị, min/max và khoảng tứ phân vị qua các seed | Kết quả ổn định hay phụ thuộc may rủi? |
| Tỷ lệ đạt ngưỡng chất lượng | Có thể tin cậy khi vận hành dưới ngân sách cố định? |
| Số lượt đánh giá để đạt ngưỡng | Tốn bao nhiêu tài nguyên? |
| Tỷ lệ nghiệm hợp lệ | Phép mã hóa/toán tử có phù hợp không? |
| Đa dạng quần thể qua thế hệ | GA còn đang khám phá hay đã đồng nhất? |

Khi đã biết tối ưu toàn cục `F^*>0` cho bài toán **tối đa hóa**, khoảng cách tương đối so với tối ưu:

\[
\mathrm{gap}=\frac{F^*-F_{\mathrm{found}}}{F^*}.
\]

Ví dụ, giá trị tối ưu 20 và nghiệm GA hợp lệ đạt 19 cho gap `(20-19)/20=5\%`. Nếu chưa biết `F^*`, không được tự đặt tên “khoảng cách tối ưu” cho chênh lệch so với nghiệm tốt nhất đã quan sát.

### 12.3. Phân tích lỗi điển hình

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Hầu hết fitness bằng 0 | Quá nhiều nghiệm vi phạm; fitness thiếu phân biệt | Xem tỷ lệ hợp lệ, thử repair hoặc penalty |
| Quần thể nhanh chóng giống nhau | Chọn lọc quá mạnh, ít mutation, quá nhiều elite | Theo dõi đa dạng, điều chỉnh tham số |
| Fitness đứng yên lâu | Kẹt vùng nghiệm cục bộ hoặc toán tử không hữu ích | Chạy nhiều seed, thử toán tử và khởi tạo khác |
| Nghiệm có giá trị cao nhưng không thực thi được | Không kiểm tra ràng buộc cuối | Xác minh phenotype, báo riêng các vi phạm |
| Kết quả rất khác nhau giữa các seed | Quần thể nhỏ hoặc đánh giá ít | Đo độ ổn định; tăng ngân sách khi phù hợp |
| Chọn đặc trưng rất tốt trên validation nhưng test kém | Chọn lặp gây overfit validation hoặc leakage | Thiết kế lại validation/test, kiểm tra pipeline |
| Thời gian chạy tăng nhưng cải thiện ít | Fitness đắt, nhiều đánh giá lặp | Đếm evaluations, cache hợp lệ, so sánh phương pháp khác |

**Cache fitness** có thể giảm thời gian khi cùng chromosome lặp lại và hàm đánh giá là xác định. Nếu fitness thay đổi theo thời gian hoặc là kết quả mô phỏng ngẫu nhiên, dùng lại điểm cũ thiếu kiểm soát có thể làm sai kết quả chọn lọc.

## 13. GA để chọn đặc trưng hoặc siêu tham số cho học máy

Trong một dự án học máy cổ điển, chromosome nhị phân có thể mã hóa **tập đặc trưng được sử dụng**; chromosome hỗn hợp có thể mã hóa **siêu tham số mô hình**. Fitness khi đó có thể là F1, ROC-AUC, sai số validation hoặc điểm tổng hợp giữa chất lượng và thời gian huấn luyện.

Ví dụ chọn tập đặc trưng:

1. Mỗi bit cho biết có chọn một cột đầu vào hay không.
2. Với một chromosome, tạo pipeline tiền xử lý và mô hình dùng những cột tương ứng.
3. **Fit trên dữ liệu huấn luyện của fold**, không fit các bước tiền xử lý trước khi chia tập.
4. Đánh giá trên fold validation để tạo fitness.
5. GA lựa chọn cấu hình mới; lặp lại theo ngân sách cho trước.
6. Sau khi chọn cấu hình, dùng **tập test độc lập** chỉ để đánh giá cuối, không tiếp tục chọn cấu hình dựa trên điểm test.

Thử quá nhiều cấu hình có thể **quá khớp với validation** ngay cả khi không dùng trực tiếp tập test. Khi cần ước lượng trung thực hiệu năng của cả quá trình chọn mô hình, có thể dùng nested cross-validation hoặc một tập holdout cuối cùng phù hợp theo thời gian/nhóm. Fitness càng tốn kém, càng cần lập ngân sách đánh giá rõ.

Điểm số cao từ GA không mặc nhiên thể hiện mô hình tổng quát hóa tốt ở tương lai; phải kiểm tra **độ ổn định ngoài mẫu**, sai số theo nhóm, phân phối dữ liệu thay đổi và ràng buộc vận hành.

## 14. Những ngộ nhận cần tránh

1. **“GA luôn tốt hơn greedy hay quy hoạch động.”** Không đúng; mỗi bài toán có cấu trúc và chi phí riêng.
2. **“Tăng đủ nhiều thế hệ thì chắc chắn tìm được tối ưu.”** Không có bảo đảm chung dưới ngân sách hữu hạn.
3. **“Con của cha mẹ tốt luôn tốt hơn.”** Ví dụ ở mục 6: con thứ hai chỉ có fitness 13, thấp hơn hai cha mẹ 14.
4. **“Mutation chỉ làm hỏng nghiệm.”** Mutation có thể cải thiện, làm xấu hoặc giữ nguyên điểm.
5. **“Fitness cao nghĩa là nghiệm chắc chắn hợp lệ.”** Không đúng khi dùng penalty; phải kiểm tra ràng buộc riêng.
6. **“Elitism làm mọi cá thể tốt hơn.”** Elitism chỉ bảo toàn một số cá thể; trung bình quần thể vẫn có thể giảm.
7. **“Một seed tốt đủ chứng minh thuật toán tốt.”** GA có yếu tố ngẫu nhiên; cần xem phân phối qua nhiều seed.
8. **“Dùng test để chọn cấu hình cho đến khi điểm đẹp.”** Làm test mất vai trò đánh giá độc lập.

## 15. Bài tập thực hành

### Bài 1 — Tính fitness

Với dữ liệu 5 hoạt động ở mục 4, hãy tính chi phí, giá trị và fitness của:

- E = `10010`;
- F = `01001`;
- H = `11100`.

Trong ba nghiệm trên, nghiệm nào có fitness cao nhất? Có nghiệm nào vi phạm ngân sách?

### Bài 2 — Lai ghép và mutation

Cho A = `10100` và B = `01010`. Cắt **sau bit thứ 3**, tạo hai con. Sau đó lật **bit thứ nhất của con thứ hai**. Tính chromosome cuối, chi phí và fitness của từng con.

### Bài 3 — Selection và elitism

Bốn cá thể có fitness `[3, 5, 5, 12]`. Với roulette, xác suất chọn cá thể cuối trong một lần rút là bao nhiêu? Nếu giữ nguyên một elite, điều gì được bảo đảm về fitness tốt nhất của thế hệ kế tiếp khi fitness không đổi?

### Bài 4 — Thiết kế GA cho lịch công việc

Cần xếp lịch 6 công việc, mỗi công việc xuất hiện một lần, một số công việc phải hoàn thành trước công việc khác. Hãy đề xuất:

- Kiểu mã hóa chromosome;
- Toán tử crossover và mutation;
- Cách kiểm tra/sửa vi phạm thứ tự;
- Một baseline và chỉ số đánh giá qua nhiều seed.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:**

- E `10010`: hoạt động 1, 4; `W=2+5=7`, `V=6+9=15`, `F=15`.
- F `01001`: hoạt động 2, 5; `W=3+7=10`, `V=5+13=18`, `F=18`.
- H `11100`: hoạt động 1, 2, 3; `W=2+3+4=9`, `V=6+5+8=19`, `F=19`.

H cao nhất trong ba nghiệm, cả ba đều hợp lệ. Tuy nhiên C `11010` có fitness 20 nên H không phải tối ưu toàn cục.

**Bài 2:**

```text
Cha A: 101|00
Cha B: 010|10

Con 1: 101|10 => 10110
Con 2: 010|00 => 01000
Lật bit thứ 1 của con 2:
       11000
```

Con 1 `10110` có `W=2+4+5=11`, `V=6+8+9=23`, fitness 0 vì vượt ngân sách. Con 2 sau đột biến `11000` có `W=2+3=5`, `V=6+5=11`, fitness 11.

**Bài 3:** Tổng fitness = `3+5+5+12=25`, xác suất chọn cá thể cuối = `12/25=48\%`. Nếu elite 12 được sao chép nguyên trạng và fitness không đổi thì fitness cao nhất của thế hệ sau **ít nhất bằng 12**. Không bảo đảm fitness trung bình tăng hoặc đạt tối ưu.

**Bài 4:** Dùng **hoán vị** 6 công việc. Có thể thử OX/PMX và swap/inversion; nhưng những phép này chỉ đảm bảo tính hoán vị, chưa chắc giữ đúng phụ thuộc trước–sau. Cần kiểm tra tính hợp lệ, repair hoặc bộ giải mã tạo lịch thỏa phụ thuộc. Baseline có thể là một quy tắc xếp lịch hợp lệ hoặc duyệt toàn bộ `6!=720` hoán vị nếu số công việc thực sự nhỏ. Đo chất lượng lịch, tỷ lệ khả thi, thời gian/lượt đánh giá và độ ổn định qua nhiều seed.

</details>

## 16. Bảng kiểm trước khi dùng GA trong dự án

- [ ] Mục tiêu, ngân sách và ràng buộc đã được phát biểu rõ ràng.
- [ ] Chromosome biểu diễn đúng quyết định; giải mã được phenotype hợp lệ hoặc có cách xử lý nghiệm lỗi.
- [ ] Fitness đo mục tiêu phù hợp; không nhầm điểm phạt với giá trị thực.
- [ ] Selection, crossover và mutation được chọn đúng với kiểu gene.
- [ ] Có kiểm tra ràng buộc sau khi sinh con.
- [ ] Có lưu best-so-far hoặc elitism theo mục tiêu.
- [ ] Có ngân sách đánh giá, điều kiện dừng và theo dõi độ đa dạng quần thể.
- [ ] Có baseline, kiểm tra ví dụ nhỏ và kiểm tra tính khả thi cuối cùng.
- [ ] Có nhiều lần chạy với seed khác nhau và đánh giá độ ổn định.
- [ ] Nếu tối ưu mô hình học máy, có tách train, validation và test đúng cách.

**Ghi nhớ:** GA thực hiện vòng lặp **mã hóa nghiệm → tính fitness → chọn lọc → lai ghép → đột biến → thay thế quần thể**. Mã hóa quyết định có thể tìm những nghiệm nào; fitness xác định điều gì được coi là tốt; selection khai thác nghiệm đã biết; crossover và mutation tạo biến thiên. Khả năng giải quyết một bài toán thực tế phụ thuộc vào việc mô hình hóa đúng, xử lý ràng buộc và kiểm chứng kết quả, chứ không chỉ ở số thế hệ đã chạy.

