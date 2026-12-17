# Mô phỏng đồ thị liên kết và trực giác của PageRank trên một website nhỏ

PageRank là một mô hình phân tích liên kết dùng để ước lượng mức độ quan trọng tương đối của các trang dựa trên cấu trúc liên kết giữa chúng. Ý tưởng cốt lõi là một trang nhận được liên kết từ những trang khác có thể nhận một phần giá trị từ các trang đó; liên kết từ một trang đang có nhiều giá trị thường đóng góp nhiều hơn liên kết từ một trang ít giá trị. Giá trị được chia sẻ qua các liên kết đi ra, sau đó tiếp tục lan truyền qua đồ thị.

Trong SEO, PageRank giúp hình thành trực giác về cách liên kết nội bộ và liên kết bên ngoài tạo ra mối quan hệ giữa các trang. Bài học này mô phỏng một website nhỏ bằng đồ thị có hướng, tính điểm qua nhiều vòng và giải thích cách đọc kết quả. Phép tính là mô hình học tập để hiểu nguyên lý; nó không tái tạo đầy đủ thuật toán xếp hạng đang được một công cụ tìm kiếm thương mại sử dụng.

## 1. Đồ thị liên kết là gì?

Đồ thị liên kết mô tả website bằng các **nút** và **cạnh có hướng**:

- **Nút (node):** một trang hoặc URL trong phạm vi mô hình.
- **Cạnh có hướng (directed edge):** một liên kết từ trang nguồn đến trang đích.
- **Bậc ra (out-degree):** số liên kết đi ra được tính trong mô hình từ một nút.
- **Bậc vào (in-degree):** số liên kết đi vào một nút.

Ví dụ, nếu trang A có liên kết đến B và C, ta biểu diễn A → B và A → C. Hướng của cạnh quan trọng: A liên kết đến B không có nghĩa B liên kết ngược lại A.

```mermaid
flowchart LR
    A[Trang A] --> B[Trang B]
    A --> C[Trang C]
    B --> C
    C --> A
```

Trong website thực tế, nút có thể đại diện cho URL chuẩn, còn cạnh là liên kết HTML có thể khám phá. Một website lớn có thể có hàng nghìn hoặc hàng triệu nút. Để học nguyên lý, ta chỉ cần vài trang và một số liên kết rõ ràng.

### 1.1. Ví dụ về ý nghĩa của cấu trúc liên kết

Giả sử ba trang có vai trò như sau:

| Nút | Trang | Liên kết đi ra |
| --- | --- | --- |
| A | Trang chủ | Bài hướng dẫn B và trang sản phẩm C |
| B | Bài hướng dẫn | Trang sản phẩm C |
| C | Trang sản phẩm | Trang chủ A |

Từ bảng này:

- A có hai liên kết đi ra: đến B và C.
- B có một liên kết đi ra: đến C.
- C có một liên kết đi ra: đến A.
- C nhận liên kết từ cả A và B.
- A nhận liên kết từ C; B chỉ nhận liên kết từ A.

Số liên kết trỏ đến một trang cho biết bậc vào, nhưng PageRank còn xét giá trị của các trang nguồn và số liên kết đi ra của chúng. Vì vậy, không thể chỉ đếm liên kết rồi kết luận trang có bậc vào cao nhất luôn có PageRank cao nhất.

## 2. Trực giác của PageRank: mô hình người lướt web ngẫu nhiên

Một cách giải thích trực quan là tưởng tượng có một người đang lướt website:

1. Người đó đang ở một trang bất kỳ.
2. Với xác suất `d`, họ tiếp tục đi theo một liên kết đi ra trên trang hiện tại.
3. Với xác suất `1 - d`, họ bỏ đường đi hiện tại và chuyển ngẫu nhiên đến một trang trong tập website.
4. Quá trình tiếp tục trong thời gian dài.

PageRank mô tả xác suất tương đối người lướt web có mặt ở từng trang khi quá trình đạt trạng thái ổn định. Trang có xác suất cao hơn được xem là quan trọng hơn trong mô hình liên kết này.

Tham số `d` được gọi là *damping factor* (hệ số giảm chấn). Ví dụ kinh điển thường dùng `d = 0,85` để minh họa: 85% xác suất dành cho việc đi theo liên kết và 15% dành cho việc chuyển đến một trang bất kỳ. Đây là tham số của ví dụ mô phỏng, không phải khẳng định về giá trị hoặc cách triển khai trong hệ thống xếp hạng hiện tại của Google.

### 2.1. Vì sao cần bước chuyển ngẫu nhiên?

Nếu chỉ đi theo liên kết, người lướt có thể mắc kẹt ở một nhóm trang, đi theo vòng lặp vô hạn hoặc dừng tại trang không có liên kết đi ra. Thành phần chuyển ngẫu nhiên giúp mô hình tiếp tục có khả năng đến các trang khác và tạo điều kiện để phép lặp hội tụ trong các điều kiện phù hợp.

Thành phần này còn có ý nghĩa thực tế: một trang không nhất thiết phải nhận liên kết trực tiếp từ mọi trang khác mới có cơ hội nhận một phần xác suất trong mô hình. Tuy nhiên, phần xác suất chuyển ngẫu nhiên không thay thế giá trị của cấu trúc liên kết có ý nghĩa.

## 3. Công thức PageRank cơ bản

Với đồ thị có `N` trang, PageRank của trang `i` ở vòng tiếp theo được tính theo công thức:

\[
PR_{t+1}(i) = \frac{1-d}{N} + d\sum_{j\rightarrow i}\frac{PR_t(j)}{L(j)}
\]

Trong đó:

- `PR_{t+1}(i)`: điểm PageRank của trang `i` ở vòng mới.
- `PR_t(j)`: điểm PageRank hiện tại của trang nguồn `j`.
- `d`: hệ số giảm chấn, thường lấy 0,85 trong ví dụ kinh điển.
- `N`: tổng số trang trong đồ thị.
- `j → i`: các trang `j` có liên kết đi đến trang `i`.
- `L(j)`: số liên kết đi ra được tính từ trang `j`.

Công thức trên giả định các trang có ít nhất một liên kết đi ra. Khi một trang không có liên kết đi ra, ta gọi đó là **nút cụt (dangling node)**. Một cách xử lý phổ biến trong mô hình PageRank là phân phối đều điểm của các nút cụt cho toàn bộ `N` trang ở vòng tiếp theo:

\[
PR_{t+1}(i) = \frac{1-d}{N} + d\left(\sum_{j\rightarrow i}\frac{PR_t(j)}{L(j)} + \frac{D_t}{N}\right)
\]

Trong đó `D_t` là tổng PageRank ở vòng `t` của tất cả nút không có liên kết đi ra. Ví dụ chính ở bài này không có nút cụt nên không cần cộng thành phần `D_t/N`.

### 3.1. Hiểu từng phần của công thức

**Phần chuyển ngẫu nhiên:**

\[
\frac{1-d}{N}
\]

Nếu `d = 0,85` và có ba trang, mỗi trang nhận phần cơ bản:

\[
\frac{1-0,85}{3}=0,05
\]

**Phần giá trị truyền qua liên kết:**

\[
d\sum_{j\rightarrow i}\frac{PR_t(j)}{L(j)}
\]

Mỗi trang nguồn chia phần PageRank dành cho việc đi theo liên kết cho các đích của nó. Trong mô hình đơn giản, các liên kết đi ra được chia đều. Nếu trang nguồn có hai liên kết đi ra, mỗi đích nhận một nửa phần giá trị được truyền qua liên kết đó; nếu có một liên kết đi ra, đích nhận toàn bộ phần này.

Một trang có nhiều liên kết đi ra vì thế phân tán phần giá trị của nó trên nhiều đích. Điều này không có nghĩa cần giảm liên kết để giữ PageRank. Liên kết phải giúp người dùng khám phá thông tin liên quan; cấu trúc tốt là cấu trúc hỗ trợ mục tiêu của trang và hành trình đọc.

## 4. Mô phỏng PageRank trên website ba trang

Ta sử dụng đồ thị ở phần đầu:

```mermaid
flowchart LR
    A["A · Trang chủ"] --> B["B · Bài hướng dẫn"]
    A --> C["C · Trang sản phẩm"]
    B --> C
    C --> A
```

Đây là mô hình khép kín chỉ xét ba trang A, B và C cùng các liên kết giữa chúng. Các liên kết đi ra khỏi phạm vi ba trang không được tính trong ví dụ này.

Thông tin đầu vào:

| Tham số | Giá trị |
| --- | ---: |
| Số trang `N` | 3 |
| Hệ số giảm chấn `d` | 0,85 |
| Phần chuyển ngẫu nhiên mỗi trang `(1 - d)/N` | 0,05 |
| Liên kết của A | B, C |
| Liên kết của B | C |
| Liên kết của C | A |

### 4.1. Khởi tạo điểm ban đầu

Khi chưa có thông tin nào về mức độ quan trọng, ta phân phối đều tổng điểm 1 cho ba trang:

\[
PR_0(A)=PR_0(B)=PR_0(C)=\frac{1}{3}\approx0,3333
\]

Tổng điểm bằng 1 vì PageRank trong mô hình được chuẩn hóa như một phân phối xác suất.

### 4.2. Tính vòng lặp thứ nhất

**Trang A** chỉ nhận liên kết từ C. C có một liên kết đi ra, nên A nhận toàn bộ phần giá trị truyền từ C:

\[
PR_1(A)=0,05+0,85\times\frac{0,3333}{1}\approx0,3333
\]

**Trang B** chỉ nhận liên kết từ A. A có hai liên kết đi ra, nên B nhận một nửa phần giá trị truyền từ A:

\[
PR_1(B)=0,05+0,85\times\frac{0,3333}{2}\approx0,1917
\]

**Trang C** nhận liên kết từ A và B. A chia điểm cho hai đích; B chỉ có một đích là C:

\[
PR_1(C)=0,05+0,85\times\left(\frac{0,3333}{2}+\frac{0,3333}{1}\right)\approx0,4750
\]

Kết quả vòng đầu:

| Trang | PageRank vòng 0 | PageRank vòng 1 |
| --- | ---: | ---: |
| A · Trang chủ | 0,3333 | 0,3333 |
| B · Bài hướng dẫn | 0,3333 | 0,1917 |
| C · Trang sản phẩm | 0,3333 | 0,4750 |
| **Tổng** | **1,0000** | **1,0000** |

C có điểm cao nhất sau vòng đầu vì nhận giá trị từ cả A lẫn B. B nhận ít hơn vì chỉ có một nguồn liên kết và A phải chia phần giá trị của mình cho hai trang.

### 4.3. Tính các vòng tiếp theo

Ta dùng điểm ở vòng 1 làm đầu vào cho vòng 2:

\[
PR_2(A)=0,05+0,85\times0,4750=0,45375
\]

\[
PR_2(B)=0,05+0,85\times\frac{0,3333}{2}\approx0,19167
\]

\[
PR_2(C)=0,05+0,85\times\left(\frac{0,3333}{2}+0,19167\right)\approx0,35458
\]

Tiếp tục cập nhật điểm mới cho đến khi thay đổi giữa hai vòng liên tiếp đủ nhỏ. Bảng dưới đây làm tròn bốn chữ số thập phân:

| Vòng lặp | A · Trang chủ | B · Bài hướng dẫn | C · Trang sản phẩm | Tổng xấp xỉ |
| ---: | ---: | ---: | ---: | ---: |
| 0 · Khởi tạo | 0,3333 | 0,3333 | 0,3333 | 1,0000 |
| 1 | 0,3333 | 0,1917 | 0,4750 | 1,0000 |
| 2 | 0,4538 | 0,1917 | 0,3546 | 1,0000 |
| 3 | 0,3514 | 0,2428 | 0,4058 | 1,0000 |
| Hội tụ | 0,3878 | 0,2148 | 0,3974 | 1,0000 |

Các tổng trong bảng được tính từ giá trị chưa làm tròn. Khi cộng những điểm riêng đã làm tròn đến bốn chữ số thập phân, kết quả có thể lệch khoảng 0,0001.

Giá trị hội tụ gần đúng của mô hình là:

\[
PR(A)\approx0,3878,\quad PR(B)\approx0,2148,\quad PR(C)\approx0,3974
\]

Có thể kiểm tra kết quả bằng cách thay các giá trị hội tụ vào công thức:

\[
PR(A)\approx0,05+0,85\times PR(C)\approx0,3878
\]

\[
PR(B)\approx0,05+0,85\times\frac{PR(A)}{2}\approx0,2148
\]

\[
PR(C)\approx0,05+0,85\times\left(\frac{PR(A)}{2}+PR(B)\right)\approx0,3974
\]

Tổng ba điểm vẫn xấp xỉ 1. Sai số nhỏ ở các bảng là do làm tròn số để dễ đọc.

## 5. Đọc kết quả mô phỏng

Trong ví dụ, C có PageRank cao nhất, A gần sát phía sau và B thấp nhất. Có thể giải thích kết quả qua đường đi của liên kết:

- C nhận giá trị từ hai nguồn A và B.
- C còn liên kết trở lại A, vì vậy một phần giá trị tiếp tục quay về trang chủ.
- B chỉ nhận giá trị từ A, trong khi A phải chia phần truyền đi cho cả B và C.
- B vẫn có vai trò trong hệ thống vì nó dẫn người đọc từ nội dung hướng dẫn đến trang sản phẩm.

Điểm số cho biết vai trò tương đối trong đồ thị đã mô hình hóa. Nó không cho biết trang nào hữu ích nhất với người dùng, trang nào tạo doanh thu cao nhất hoặc trang nào chắc chắn xếp hạng cao hơn cho mọi truy vấn.

### 5.1. PageRank khác với việc đếm số liên kết

Hãy so sánh hai trường hợp:

| Trường hợp | Đếm liên kết đơn giản | Cách PageRank nhìn nhận |
| --- | --- | --- |
| Trang X nhận 10 liên kết từ các trang ít giá trị | Có 10 liên kết đến | Giá trị nhận được phụ thuộc điểm của từng trang nguồn và số liên kết đi ra của chúng. |
| Trang Y nhận 2 liên kết từ hai trang có điểm cao | Chỉ có 2 liên kết đến | Hai nguồn có thể truyền nhiều giá trị hơn các nguồn trong trường hợp X. |

Đây là lý do PageRank không đơn giản là số lượng backlink. Chất lượng và vị trí của trang nguồn trong đồ thị, cùng cách trang đó phân phối liên kết đi ra, ảnh hưởng đến kết quả mô hình.

### 5.2. Liên kết không chỉ truyền giá trị mà còn tạo đường đi

Một liên kết có thể giúp:

- Người dùng khám phá nội dung có liên quan.
- Crawler phát hiện URL mới và hiểu một phần cấu trúc website.
- Công cụ tìm kiếm nhận biết quan hệ giữa các trang và chủ đề.
- Người đọc chuyển từ nội dung giải thích sang trang giải pháp hoặc tài liệu tiếp theo.

Do đó, khi thiết kế liên kết nội bộ, hãy đặt câu hỏi trang đích có thực sự hữu ích ở vị trí đó không. Không nên thêm liên kết chỉ để thay đổi điểm số mô phỏng.

## 6. Ảnh hưởng của thay đổi cấu trúc liên kết

Đồ thị nhỏ giúp quan sát tác động khi thêm hoặc bỏ một cạnh.

### 6.1. Thêm liên kết từ B đến A

Nếu bài hướng dẫn B có thêm liên kết đến trang chủ A, B sẽ có hai liên kết đi ra thay vì một. Phần PageRank mà B truyền cho C giảm từ toàn bộ phần chia sẻ qua liên kết xuống một nửa; phần còn lại được chuyển đến A. Điều này có thể làm thay đổi thứ tự và tỷ lệ PageRank giữa A, B và C sau khi tính lại.

Trong website thực tế, việc thêm liên kết B → A chỉ hợp lý nếu trang chủ hoặc trang giới thiệu thật sự là điểm đến phù hợp với ngữ cảnh. Không nên thêm liên kết một cách máy móc để điều chỉnh mô hình.

### 6.2. Bỏ liên kết từ C đến A

Nếu bỏ liên kết duy nhất của C, C trở thành nút cụt. Khi đó mô hình phải xử lý điểm của C theo quy tắc nút cụt, chẳng hạn phân phối đều điểm đó cho toàn bộ các trang. Nếu không xử lý, tổng PageRank có thể không còn được bảo toàn qua các vòng lặp.

Trong SEO, bỏ liên kết có thể làm mất một đường khám phá và điều hướng có ích. Trước khi gỡ liên kết, hãy xem xét liệu người dùng có cần đường dẫn đó, trang đích có còn tồn tại và có trang thay thế phù hợp hay không.

### 6.3. Thêm nhiều liên kết từ một trang

Trong mô hình chia đều cơ bản, khi trang nguồn có nhiều liên kết đi ra hơn, phần PageRank của trang đó được phân bổ cho nhiều đích hơn. Tuy nhiên, đây không phải lý do để cố tình giảm số liên kết. Một trang hướng dẫn có thể cần liên kết đến nhiều tài liệu tham khảo để giải thích đầy đủ chủ đề; lợi ích cho người dùng và cấu trúc thông tin phải được đặt lên trước việc tối ưu điểm số lý thuyết.

## 7. Áp dụng trực giác PageRank vào liên kết nội bộ

PageRank thường được nhắc đến khi phân tích liên kết bên ngoài, nhưng tư duy đồ thị cũng hữu ích khi thiết kế liên kết nội bộ. Website có thể được mô hình hóa như một đồ thị các trang, trong đó liên kết điều hướng và liên kết trong nội dung tạo ra đường đi giữa các khu vực.

Một số nguyên tắc thực hành:

1. **Xác định URL quan trọng theo mục tiêu kinh doanh và nhu cầu người dùng.** Ví dụ: trang danh mục, trang sản phẩm, trang dịch vụ, tài liệu chuyển đổi hoặc nội dung nền tảng.
2. **Tạo đường đi rõ ràng từ trang tổng quan đến trang chuyên sâu.** Menu, breadcrumb, danh mục và liên kết trong bài có thể hỗ trợ việc khám phá.
3. **Liên kết theo ngữ cảnh.** Bài hướng dẫn nên dẫn đến trang sản phẩm khi sản phẩm thực sự giải quyết vấn đề đang được đề cập.
4. **Tránh trang mồ côi.** Các trang quan trọng cần có ít nhất một đường dẫn nội bộ hợp lý từ khu vực người dùng và crawler có thể truy cập.
5. **Dùng văn bản liên kết mô tả đúng trang đích.** Anchor text cần tự nhiên, giúp người đọc hiểu nơi họ sẽ đến.
6. **Kiểm tra đường dẫn hỏng và chuyển hướng.** Liên kết nội bộ nên trỏ thẳng đến URL chuẩn, còn hoạt động và có giá trị.
7. **Rà soát khi thay đổi kiến trúc.** Khi xóa danh mục, di chuyển trang hoặc thay đổi URL, cần cập nhật liên kết để tránh làm đứt các đường đi quan trọng.

### 7.1. Ví dụ tổ chức liên kết cho một cụm nội dung

Một website phần mềm quản lý bán hàng có thể tổ chức cụm trang như sau:

```mermaid
flowchart TD
    H[Trang chủ] --> S[Trang giải pháp quản lý bán hàng]
    S --> P[Trang sản phẩm quản lý tồn kho]
    S --> O[Trang quản lý đơn hàng]
    G[Bài hướng dẫn kiểm soát tồn kho] --> P
    G --> R[Bài hướng dẫn kiểm kê]
    R --> P
    P --> C[Đăng ký dùng thử]
    P --> K[Nghiên cứu tình huống]
    K --> P
```

Đồ thị này tạo đường đi từ trang chủ đến trang giải pháp, từ nội dung thông tin đến trang sản phẩm và từ trang sản phẩm đến hành động tiếp theo. Các liên kết có lý do về mặt nội dung và hành trình khách hàng. Nếu một liên kết không giúp người đọc hiểu thêm hoặc tiến đến bước phù hợp, cần xem lại vị trí của nó.

## 8. Giới hạn của PageRank và các hiểu nhầm thường gặp

### 8.1. PageRank không phải toàn bộ thuật toán xếp hạng

PageRank là một mô hình phân tích liên kết có ảnh hưởng lớn trong lịch sử tìm kiếm, nhưng thứ hạng trên công cụ tìm kiếm hiện đại phụ thuộc vào nhiều hệ thống và tín hiệu. Mức độ phù hợp với truy vấn, chất lượng nội dung, ngữ cảnh, tính mới, trải nghiệm, chính sách chống spam và nhiều yếu tố khác đều có thể đóng vai trò.

Một trang có điểm liên kết cao trong mô hình đơn giản vẫn có thể không phù hợp với một truy vấn cụ thể. Một trang có ít liên kết hơn vẫn có thể hữu ích hơn cho nhu cầu tìm kiếm hẹp và rõ ràng.

### 8.2. Không thể suy ra PageRank hiện tại của Google từ phép tính minh họa

Đồ thị trong bài chỉ gồm ba trang và giả định các liên kết đi ra chia đều. Hệ thống tìm kiếm thực tế có quy mô lớn, dữ liệu phức tạp, nhiều dạng liên kết, cơ chế chống spam và cách xử lý không được công khai đầy đủ. Giá trị `d = 0,85` được dùng để minh họa mô hình kinh điển; không nên xem đó là tham số chắc chắn của hệ thống hiện tại.

### 8.3. Không phải mọi liên kết đều có giá trị như nhau trong thực tế

Mô hình cơ bản không thể hiện đầy đủ ngữ cảnh đặt liên kết, chất lượng nội dung, thuộc tính liên kết, mức độ liên quan hoặc các chính sách chống thao túng. Một liên kết có thể tồn tại trong HTML nhưng không nhất thiết được xử lý giống mọi liên kết khác.

Không nên mua bán liên kết, tạo mạng lưới liên kết tự động hoặc trao đổi liên kết quy mô lớn nhằm thao túng thứ hạng. Hãy tập trung tạo nội dung và tài sản có giá trị để các nguồn liên quan có lý do giới thiệu tự nhiên.

### 8.4. PageRank không phải chỉ số công khai để theo dõi hàng ngày

Không có một con số PageRank nội bộ hiện tại của Google mà chủ website có thể đọc trực tiếp qua báo cáo SEO thông thường. Các chỉ số của công cụ bên thứ ba như Domain Authority, Domain Rating hoặc URL Rating là mô hình riêng của nhà cung cấp, không phải PageRank chính thức của Google. Không nên thay thế khái niệm này bằng một chỉ số bên thứ ba rồi xem chúng là tương đương.

## 9. Cách thực hiện một bài mô phỏng nhỏ

Khi tự mô phỏng đồ thị liên kết cho website, có thể làm theo quy trình sau:

1. **Chọn phạm vi.** Chọn một nhóm URL có quan hệ rõ ràng, chẳng hạn trang chủ, trang danh mục, bài hướng dẫn và trang sản phẩm.
2. **Chuẩn hóa nút.** Quyết định mỗi nút đại diện cho URL chuẩn nào; tránh coi các biến thể tham số hoặc URL trùng lặp là những trang độc lập nếu chúng thực chất cùng một nội dung.
3. **Liệt kê cạnh.** Ghi từng liên kết có hướng từ trang nguồn đến trang đích.
4. **Đếm bậc ra.** Với mỗi trang, đếm số liên kết đi ra được tính trong mô hình.
5. **Chọn tham số và điểm ban đầu.** Ví dụ `d = 0,85`, phân phối đều tổng điểm 1 cho `N` trang.
6. **Tính vòng lặp.** Dùng công thức để cập nhật đồng thời điểm của tất cả trang từ điểm ở vòng trước.
7. **Kiểm tra tổng điểm.** Với mô hình được chuẩn hóa và xử lý nút cụt đúng cách, tổng điểm sau mỗi vòng phải xấp xỉ 1.
8. **Dừng khi hội tụ.** Có thể chọn ngưỡng sai khác nhỏ, ví dụ điểm của mỗi trang thay đổi dưới 0,0001 giữa hai vòng liên tiếp.
9. **Diễn giải kết quả.** Xem trang nào nhận giá trị từ nguồn nào, đường đi nào quan trọng và thay đổi cấu trúc nào có lý do thực tế.
10. **Đối chiếu trải nghiệm.** Kiểm tra các liên kết có hữu ích với người dùng, có thể truy cập và phản ánh đúng cấu trúc thông tin không.

Nếu dùng bảng tính hoặc chương trình để tính, mỗi vòng phải lấy toàn bộ điểm của vòng trước làm đầu vào. Không cập nhật nối tiếp từng trang ngay trên cùng một cột điểm vì điều đó có thể khiến một số trang dùng điểm mới trong khi trang khác vẫn dùng điểm cũ, làm sai phép lặp đồng thời.

## 10. Bài tập tự kiểm tra

### Bài tập 1: Đọc đồ thị

Một website có bốn trang:

- A liên kết đến B và C.
- B liên kết đến C và D.
- C liên kết đến D.
- D liên kết đến A.

Hãy xác định bậc ra của từng trang và liệt kê các trang trỏ đến C.

**Gợi ý đối chiếu:** A và B mỗi trang có bậc ra bằng 2; C và D mỗi trang có bậc ra bằng 1. C nhận liên kết từ A và B.

### Bài tập 2: Phân phối giá trị qua liên kết

Giả sử PageRank hiện tại của A là 0,40 và A có hai liên kết đi ra đến B và C. Với cách chia đều trong mô hình cơ bản, mỗi đích nhận bao nhiêu phần PageRank từ A trước khi áp dụng hệ số giảm chấn?

**Gợi ý đối chiếu:** Mỗi đích nhận `0,40/2 = 0,20`. Nếu tính phần truyền qua liên kết với `d = 0,85`, mỗi đích nhận `0,85 × 0,20 = 0,17`, chưa tính phần chuyển ngẫu nhiên.

### Bài tập 3: Đánh giá một đề xuất SEO

Một nhóm đề xuất thêm 20 liên kết từ mọi bài viết đến trang sản phẩm chỉ để tăng PageRank. Hãy nêu ít nhất ba câu hỏi cần trả lời trước khi triển khai.

**Gợi ý đối chiếu:** Các liên kết có phù hợp ngữ cảnh không? Trang sản phẩm có thực sự là bước tiếp theo hữu ích cho độc giả của từng bài không? Menu, liên kết hiện có và cấu trúc cụm nội dung đã đủ rõ chưa? Việc thêm liên kết có làm nội dung rối hoặc tạo mẫu liên kết thiếu tự nhiên không?

## 11. Checklist khi đọc hoặc thiết kế đồ thị liên kết

- [ ] Nút đại diện cho URL chuẩn và phạm vi mô hình được xác định rõ.
- [ ] Cạnh có hướng được ghi đúng từ trang nguồn đến trang đích.
- [ ] Bậc ra của từng trang được đếm nhất quán.
- [ ] Điểm khởi tạo được phân phối đều và tổng bằng 1.
- [ ] Hệ số giảm chấn được ghi rõ là giả định của mô phỏng.
- [ ] Giá trị truyền qua liên kết được chia theo số liên kết đi ra.
- [ ] Nút cụt được xử lý để không làm thất thoát tổng điểm.
- [ ] Các vòng lặp sử dụng đồng nhất điểm của vòng trước.
- [ ] Tổng điểm được kiểm tra sau mỗi vòng và sai số làm tròn được ghi nhận.
- [ ] Kết quả được diễn giải như một mô hình liên kết, không phải dự báo chắc chắn thứ hạng.
- [ ] Liên kết được đề xuất vì có ích cho người dùng và kiến trúc thông tin.

## Kết luận

PageRank mô hình hóa tầm quan trọng tương đối của các trang thông qua đồ thị liên kết và ý tưởng người lướt web ngẫu nhiên. Một trang nhận giá trị từ các trang trỏ đến nó; mỗi trang nguồn phân phối phần giá trị qua các liên kết đi ra; hệ số giảm chấn bổ sung khả năng chuyển đến trang bất kỳ. Bằng cách khởi tạo điểm, tính lặp và kiểm tra hội tụ, ta có thể quan sát ảnh hưởng của cấu trúc liên kết trên một website nhỏ. Trong thực hành SEO, trực giác này hỗ trợ thiết kế liên kết nội bộ và đánh giá hệ sinh thái liên kết, đồng thời cần được đặt trong bối cảnh rộng hơn của chất lượng nội dung, ý định tìm kiếm và các hệ thống xếp hạng hiện đại.
