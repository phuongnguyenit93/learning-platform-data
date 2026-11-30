# Băm hoàn hảo cho tập khóa tĩnh

Một bảng băm thông thường ánh xạ khóa tới các ô trong mảng, nhưng nhiều khóa có thể cùng muốn sử dụng một ô. Khi đó, cấu trúc phải giải quyết **va chạm** bằng nối chuỗi, thăm dò hoặc một cơ chế khác. Nếu **toàn bộ tập khóa đã biết trước và không thay đổi**, ta có thể xây dựng một hàm băm được thiết kế riêng cho tập khóa ấy, sao cho **không có hai khóa trong tập cùng ánh xạ đến một ô**. Đó là ý tưởng của **băm hoàn hảo** (*perfect hashing*).

Trong chương **Biến thể bảng băm** của mô-đun cấu trúc dữ liệu, bài này đi từ định nghĩa toán học tới cách biểu diễn và xây dựng bằng **băm hoàn hảo hai mức FKS**, rồi phân tích bất biến, độ phức tạp thời gian/bộ nhớ và giới hạn thực tế. Kiến thức này liên hệ với ánh xạ, bảng băm, mảng, cây tìm kiếm và thiết kế chỉ mục dữ liệu.

Sau bài học, bạn có thể:

1. Phân biệt **băm hoàn hảo**, **băm hoàn hảo tối thiểu** và bảng băm động thông thường.
2. Giải thích tại sao tính chất “không va chạm” chỉ được bảo đảm trên **tập khóa cố định S**.
3. Xây dựng bảng băm hoàn hảo **hai mức FKS** và tra cứu trong **O(1) trường hợp xấu theo số khóa** sau khi tiền xử lý.
4. Chứng minh trực giác vì sao phương pháp FKS có thể dùng **O(n) bộ nhớ** và **O(n) thời gian xây dựng kỳ vọng** trong mô hình phù hợp.
5. Xử lý **khóa không thuộc tập**, khóa trùng ở dữ liệu đầu vào, việc thay đổi khóa và các đánh đổi với những cấu trúc khác.

## 1. Vì sao tập khóa tĩnh tạo ra một cơ hội đặc biệt?

Giả sử một hệ thống có một tập mã lệnh được định nghĩa cố định trong phiên bản phần mềm:

```text
S = {12, 22, 32, 42}

12 → xử lý lệnh A
22 → xử lý lệnh B
32 → xử lý lệnh C
42 → xử lý lệnh D
```

Chương trình cần tra cứu mã lệnh hàng triệu lần, nhưng **không thêm hoặc xóa mã lệnh khi đang chạy**. Một bảng băm thông thường vẫn có thể nhanh trung bình, song có lúc phải đi qua nhiều phần tử bị va chạm. Với tập nhỏ đã biết, ta có thể chọn cách ánh xạ đặc biệt giúp mỗi mã trong S có một vị trí riêng.

Một vài tình huống tập khóa thường gần như tĩnh:

- Từ khóa và tên toán tử của một trình biên dịch đã cố định theo phiên bản ngôn ngữ.
- Mã thông điệp hoặc opcode của một giao thức.
- Bộ nhãn, ID tài nguyên hoặc định danh cấu hình cố định khi đóng gói ứng dụng.
- Chỉ mục đọc nhiều lần trên một tập dữ liệu chỉ thay đổi giữa các đợt phát hành.

**Tĩnh không nhất thiết nghĩa là toàn bộ giá trị cũng bất biến.** Có thể giữ tập **khóa** cố định nhưng cập nhật giá trị đi kèm nếu cách bố trí và quy tắc tra cứu không thay đổi. Điều cần cho perfect hashing là các **khóa được hỗ trợ** không bị thêm, xóa hay thay đổi trong quá trình sử dụng hàm đã xây.

### Phân biệt ba yêu cầu

| Bài toán | Điều cần biết | Lựa chọn thường gặp |
| --- | --- | --- |
| Khóa thay đổi liên tục | Có thêm/xóa khóa khi chạy | Bảng băm động, cây tìm kiếm, cấu trúc chỉ mục động |
| Khóa cố định; tra cứu chính xác liên tục | Biết trước tập khóa S | Băm hoàn hảo hoặc chỉ mục chuyên dụng |
| Khóa cố định; cần ánh xạ gọn vào đúng n vị trí | Biết n khóa và muốn ít vị trí đích nhất | **Băm hoàn hảo tối thiểu** (*minimal perfect hashing*) |

Không phải tập khóa nhỏ nào cũng cần băm hoàn hảo. Với vài phần tử, một bảng tra trực tiếp, câu lệnh `switch`, mảng sắp xếp hoặc duyệt tuyến tính có thể đơn giản hơn. Việc xây một cấu trúc đặc biệt chỉ đáng giá khi lợi ích tra cứu/bộ nhớ hoặc khả năng tạo bảng tĩnh bù được chi phí tiền xử lý.

## 2. Định nghĩa chính xác: hoàn hảo trên tập S

Gọi `U` là **miền khóa có thể xuất hiện**, `S\subseteq U` là **tập n khóa phân biệt đã biết trước**, `m` là số vị trí trong bảng đích. Một hàm:

\[
h:U\rightarrow\{0,1,\ldots,m-1\}
\]

là **hàm băm hoàn hảo cho S** khi:

\[
\boxed{\forall x,y\in S,\quad x\ne y\ \Longrightarrow\ h(x)\ne h(y).}
\]

Nói cách khác, phép hạn chế `h|_S` là một **đơn ánh** (*injective mapping*): mỗi khóa trong S có địa chỉ riêng. Không có yêu cầu h phải không va chạm với **mọi khóa trong U**.

### Hệ quả cần nhớ

- Ít nhất cần **m ≥ n** vị trí đích nếu mỗi khóa chiếm một vị trí khác nhau.
- Với khóa **thuộc S**, việc biết h(x) cho ta vị trí được dành riêng cho x.
- Với khóa **không thuộc S**, h(x) **vẫn trả về một chỉ số** và hoàn toàn có thể trùng vị trí một khóa thuộc S.
- Tính hoàn hảo **không phải tính chất mật mã**: nó không bảo đảm chống đoán khóa, chống giả mạo, ẩn dữ liệu hay tránh va chạm cho tập khóa khác.

### Băm hoàn hảo tối thiểu

Nếu `m=n`, hàm băm hoàn hảo được gọi là **băm hoàn hảo tối thiểu** (*minimal perfect hash function — MPHF*). Khi đó, các giá trị `h(x)` với `x\in S` sử dụng **chính xác n chỉ số** `0..n-1`, không dư vị trí đích.

| Khái niệm | Điều kiện trên S | Số vị trí đích |
| --- | --- | --- |
| Băm thông thường | Có thể va chạm | Có thể nhỏ/lớn hơn n, tùy cách tổ chức |
| **Băm hoàn hảo** | Không va chạm giữa các khóa trong S | `m\ge n` |
| **Băm hoàn hảo tối thiểu** | Không va chạm và phủ đủ mọi vị trí từ 0 tới n−1 | `m=n` |

**Cẩn thận:** một bảng băm hoàn hảo có thể sử dụng nhiều hơn n ô để xây dựng dễ dàng và giảm va chạm khi chọn hàm. Vì vậy, **hoàn hảo không đồng nghĩa tối thiểu**. Phương pháp FKS hai mức trong bài này là **băm hoàn hảo**, nhưng các bảng phụ thường có chỗ trống; không tự động là MPHF.

## 3. Băm hoàn hảo khác bảng băm thông thường như thế nào?

Với bảng băm động, `hash(key)` thường quyết định bucket hoặc ô bắt đầu; nếu va chạm thì tiếp tục tìm bằng thăm dò hoặc nối chuỗi. Chi phí truy vấn có thể tăng theo độ dài chuỗi va chạm.

Với một hàm băm hoàn hảo đã xây cho S, mỗi khóa hợp lệ được gán tới **một ô duy nhất**, không cần duyệt nhiều phần tử để phân giải va chạm trong tập khóa đã xây.

```text
Bảng băm thông thường:
12 ─┐
22 ─┼──→ bucket 2 ──→ [12] → [22] → [32]
32 ─┘                    phải kiểm tra các phần tử va chạm

Băm hoàn hảo trên S:
12 ──────────→ slot 1
22 ──────────→ slot 6
32 ──────────→ slot 4
             mỗi khóa của S có vị trí riêng
```

Điều này không có nghĩa **mọi phép xử lý đều O(1) theo mọi đại lượng**. Nếu một khóa là chuỗi dài L ký tự, tính hàm băm hoặc so sánh khóa có thể cần O(L). Phát biểu O(1) thường giả định **khóa số nguyên/từ máy có độ dài giới hạn** và phép tính hash, kiểm tra ô, so sánh khóa có chi phí hằng trong mô hình RAM.

### Đánh đổi: thời gian xây trước cho tốc độ tra cứu

| Đặc tính | Bảng băm động thông thường | Băm hoàn hảo cho S tĩnh |
| --- | --- | --- |
| Khóa mới khi đang chạy | Thường hỗ trợ | Không bảo đảm sau khi thêm; thường phải **xây lại** |
| Va chạm của khóa đang lưu | Có thể xảy ra, cần xử lý | **Không có** trên tập khóa đã xây |
| Chi phí tra cứu | Thường O(1) trung bình/kỳ vọng, trường hợp xấu có thể lớn | Có thể O(1) **trường hợp xấu** sau tiền xử lý nếu thiết kế phù hợp |
| Chi phí chuẩn bị | Thường chèn dần từng khóa | Có bước tìm cấu hình hash thỏa điều kiện |
| Bộ nhớ | Phụ thuộc tải, bucket, con trỏ hoặc tombstone | Phụ thuộc cách biểu diễn; FKS có thể O(n) ô nhưng có chỗ trống |
| Cập nhật giá trị của khóa đã có | Thường dễ | Có thể dễ nếu giữ nguyên tập khóa và vị trí |

**Tra cứu nhanh không phải lý do duy nhất để chọn:** hiệu quả cache, cách biểu diễn khóa, mức tiêu thụ bộ nhớ, thời gian xây dựng lúc triển khai và khả năng cập nhật cũng quan trọng.

## 4. Ví dụ tính tay: tránh va chạm trên bốn khóa

Xét lại `S=\{12,22,32,42\}`, `n=4`. Ta xây một mô hình băm hai mức đơn giản để thấy ý tưởng **tách những nhóm bị va chạm**.

**Mức 1:** dùng bốn bucket và `h_1(k)=k\bmod 4`:

```text
12 % 4 = 0 ─┐
32 % 4 = 0 ─┴──→ bucket 0: [12, 32]

22 % 4 = 2 ─┐
42 % 4 = 2 ─┴──→ bucket 2: [22, 42]

bucket 1 và bucket 3 rỗng.
```

**Mức 2:** mỗi bucket có `k_i` khóa được cấp một bảng phụ `k_i^2` ô. Với hai bucket có hai khóa, mỗi bảng phụ có bốn ô. Để tính tay, chọn hàm phụ:

\[
g(k)=\left\lfloor\frac{k}{10}\right\rfloor\bmod 4.
\]

Trong bucket 0, `g(12)=1` và `g(32)=3` — khác nhau. Trong bucket 2, `g(22)=2` và `g(42)=0` — cũng khác nhau.

```text
Mức 1                            Mức 2
bucket 0 ──→ [ -- ][ 12 ][ -- ][ 32 ]
bucket 1 ──→ không có bảng phụ
bucket 2 ──→ [ 42 ][ -- ][ 22 ][ -- ]
bucket 3 ──→ không có bảng phụ

Tra cứu 22:
  h1(22)=2       → bucket 2
  g(22)=2        → ô 2 của bảng phụ
  ô đó chứa 22   → tìm thấy
```

Ở ví dụ này, số ô mức 2 là `4+4=8`, cộng bốn ô metadata/chỉ mục bucket mức 1. Nó **không tối thiểu** vì có ô trống, nhưng mỗi khóa hợp lệ được lấy bằng một chuỗi phép tính cố định.

**Tìm khóa 52 không thuộc S:** `h_1(52)=0`, `g(52)=1` và ô tương ứng trong bucket 0 chứa **12**. Nếu chỉ đọc giá trị ở ô đích mà không kiểm tra khóa, chương trình có thể **trả nhầm giá trị của 12 cho 52**. Đây là lý do nhiều bảng băm hoàn hảo vẫn phải **lưu khóa hoặc dữ liệu xác thực thành viên** để phân biệt truy vấn ngoài tập.

Hàm `g` ở đây được chọn **thủ công cho ví dụ nhỏ**, không phải một họ hàm băm tổng quát bảo đảm cho mọi bộ dữ liệu. Phần tiếp theo giới thiệu một phương pháp ngẫu nhiên có phân tích toán học rõ ràng hơn.

## 5. Phương pháp FKS hai mức: ý tưởng và bất biến

**FKS** là tên thường dùng cho phương pháp băm hoàn hảo hai mức của Fredman, Komlós và Szemerédi. Nó tận dụng một điều quan trọng: dù một vài bucket có nhiều khóa, ta có thể phân bổ **bình phương kích thước nhóm** cho bảng phụ của từng bucket; nếu chọn hàm băm phù hợp, tổng số ô phụ vẫn chỉ **O(n)**.

Giả sử S có n khóa **phân biệt**, `n>0`:

1. Chọn một hàm băm mức một `h_1` từ **họ hàm băm phổ dụng** (*universal hash family*) để phân n khóa vào **n bucket**.
2. Đếm `k_i` — số khóa thuộc bucket thứ i.
3. Nếu tổng `\sum_i k_i^2` quá lớn, chọn hàm `h_1` khác và phân lại.
4. Với mỗi bucket không rỗng, tạo một bảng phụ có **`m_i=k_i^2` ô** (bucket đơn phần tử có một ô; bucket rỗng không cần bảng phụ).
5. Chọn một hàm băm phụ `h_{2,i}` cho **riêng bucket i**. Nếu hai khóa của bucket va chạm trong bảng phụ, thử một hàm phụ khác, cho đến khi **không còn va chạm trong bucket đó**.
6. Lưu tham số `h_1`, các tham số `h_{2,i}`, bảng phụ và các khóa/giá trị cần tra cứu. Sau khi xây xong, các hàm và vị trí **không thay đổi** trong giai đoạn sử dụng tĩnh.

Sơ đồ:

```text
                         S = tập n khóa cố định
                                  │
                                  ▼
                    h1 : n bucket mức một
                   /         |          \
            bucket 0      bucket 1      bucket 2 ...
             k0 khóa       k1 khóa       k2 khóa
               │             │             │
               ▼             ▼             ▼
        bảng phụ k0²    bảng phụ k1²   bảng phụ k2²
        h2,0 riêng      h2,1 riêng      h2,2 riêng

Tra cứu x:
      bucket = h1(x)
      slot   = h2,bucket(x)
      kiểm tra ô và khóa → trả giá trị hoặc KHÔNG TÌM THẤY
```

### Tại sao cấp k² ô cho nhóm k khóa?

Với một họ hàm băm có tính chất:

\[
\Pr[h(x)=h(y)]\leq \frac{1}{m}
\quad \text{với }x\ne y
\]

khi ánh xạ vào m vị trí, xác suất một cặp khóa phân biệt trong bucket va chạm ở bảng phụ `m=k^2` ô không quá `1/k^2`.

Bucket có `\binom{k}{2}` cặp khóa khác nhau. Do đó, **số cặp va chạm kỳ vọng** nhỏ hơn:

\[
\binom{k}{2}\frac{1}{k^2}
=\frac{k-1}{2k}<\frac12 \qquad (k\ge2).
\]

Số cặp va chạm là số nguyên không âm, nên xác suất có **ít nhất một va chạm** không lớn hơn kỳ vọng đó, tức **nhỏ hơn 1/2**. Như vậy, mỗi lần chọn ngẫu nhiên một hàm phụ phù hợp có xác suất **lớn hơn 1/2** để không có va chạm. Sau trung bình ít hơn hai lần thử, ta chọn được một hàm phù hợp cho bucket đó (với các giả định mô hình).

Với `k=1`, bảng một ô hiển nhiên không va chạm; với `k=0` không cần bảng. Khóa là **tập tĩnh**, nên sau khi đã tìm được các hàm phụ, không cần giải quyết va chạm trong lúc tra cứu.

### Tiền điều kiện và bất biến sau xây dựng

| Thành phần | Bất biến |
| --- | --- |
| Tập đầu vào | n khóa **phân biệt**, thuộc miền hàm hash đã định nghĩa |
| Mức một | Mỗi khóa x được gán **đúng một** bucket `h_1(x)` |
| Bucket i | Có đúng `k_i` khóa thuộc bucket; bảng phụ có `k_i^2` ô nếu `k_i>0` |
| Mức hai | Các khóa của cùng bucket có **chỉ số khác nhau** dưới `h_{2,i}` |
| Dữ liệu tra cứu | Mỗi khóa hợp lệ nằm đúng tại `table[h_1(x)][h_{2,h_1(x)}(x)]` |
| Khóa không thuộc S | Kết quả phải được xác minh để không trả nhầm giá trị của khóa khác |
| Trong giai đoạn sử dụng | Không tự ý thêm/xóa hoặc biến đổi khóa khi chưa xây lại bảng |

**Mỗi bucket dùng một hàm phụ riêng** là chi tiết cốt lõi. Nếu ép mọi bucket dùng cùng một hàm phụ, điều kiện không va chạm trên tất cả các bucket có thể khó đạt hơn và không còn trực tiếp áp dụng lập luận xác suất độc lập theo từng nhóm ở trên.

## 6. Vì sao tổng số ô chỉ O(n)?

Việc tạo bảng `k_i^2` ô cho bucket i có vẻ lãng phí: nếu tất cả n khóa dồn vào **một bucket**, bảng phụ cần n² ô. FKS giải quyết bằng bước **chọn lại hàm mức một** cho tới khi phân bố nhóm đủ tốt.

Giả sử mức một có **n bucket**, và với mọi cặp khóa khác nhau, xác suất cùng bucket không quá `1/n`. Ta có:

\[
\sum_{i=0}^{n-1}k_i=n.
\]

Do `k_i^2=k_i+k_i(k_i-1)` nên:

\[
\sum_i k_i^2
=n+\sum_{\substack{x,y\in S\\x\ne y}}
  \mathbf{1}[h_1(x)=h_1(y)].
\]

Lấy kỳ vọng:

\[
\begin{aligned}
\mathbb E\left[\sum_i k_i^2\right]
&=n+\sum_{x\ne y}\Pr[h_1(x)=h_1(y)]\\
&\le n+\frac{n(n-1)}{n}\\
&=2n-1<2n.
\end{aligned}
\]

Nghĩa là **kỳ vọng tổng bình phương kích thước các bucket nhỏ hơn 2n**, dù một lần chọn hàm cụ thể có thể cho phân bố tệ.

### Lựa chọn mức một bằng tiêu chí rõ ràng

Ta chỉ chấp nhận `h_1` nếu:

\[
\boxed{\sum_i k_i^2\le4n.}
\]

Từ bất đẳng thức Markov và cận kỳ vọng dưới 2n, xác suất không thỏa ngưỡng 4n **nhỏ hơn 1/2**. Vì vậy, một lần chọn mức một có xác suất **ít nhất 1/2** được chấp nhận; số lần thử kỳ vọng là hằng số.

Khi mức một thỏa điều kiện, tổng số ô của các bảng phụ:

\[
\sum_i m_i=\sum_i k_i^2\le4n.
\]

Thêm **n mục metadata/bucket ở mức một**, tổng số ô và metadata tỷ lệ **O(n)**. Cận `4n` là một ngưỡng minh họa phổ biến trong phân tích FKS; không có nghĩa mọi triển khai phải dùng chính xác con số ấy.

### Ví dụ phân bố tốt và xấu

Xét `n=6`:

| Kích thước các bucket không rỗng | Tổng `\sum k_i^2` | Đánh giá với ngưỡng `4n=24` |
| --- | ---: | --- |
| 1, 1, 1, 1, 1, 1 | 6 | Rất tốt; mỗi bảng phụ một ô |
| 3, 2, 1 | 9 + 4 + 1 = 14 | Chấp nhận |
| 4, 2 | 16 + 4 = 20 | Chấp nhận |
| 5, 1 | 25 + 1 = 26 | Loại, chọn lại `h_1` |
| 6 | 36 | Loại, chọn lại `h_1` |

Điểm quan trọng không phải **mỗi bucket phải nhỏ**, mà là **tổng bình phương** phải được kiểm soát. Một vài bucket lớn vẫn chấp nhận được nếu phần còn lại đủ nhỏ.

### Chi phí xây dựng kỳ vọng

Một lần chọn hàm mức một và phân n khóa vào bucket tốn **O(n)**, cộng O(n) để tính tổng bình phương. Số lần thử mức một kỳ vọng là hằng số, nên tổng chi phí giai đoạn này **O(n) kỳ vọng**.

Với một mức một đã được chấp nhận, tổng dung lượng bảng phụ không quá 4n. Mỗi lần thử hàm phụ trong một bucket phải khởi tạo `k_i^2` ô và thử đặt `k_i` khóa; số lần thử kỳ vọng là hằng số. Tổng thời gian kỳ vọng cho mức hai vì vậy là:

\[
O\left(\sum_i k_i^2\right)=O(n).
\]

Như vậy, **tổng thời gian xây dựng kỳ vọng là O(n)**, bộ nhớ bảng thành phẩm **O(n)**, với giả định khóa và phép hash có chi phí O(1), dùng một họ hàm băm đủ tính phổ dụng và có thể thử ngẫu nhiên độc lập. **Thời gian xây dựng trường hợp xấu không bị chặn bởi O(n)**, vì có thể phải chọn lại các hàm nhiều lần; đó là lý do phân biệt *expected preprocessing* với *worst-case lookup*.

## 7. Tra cứu sau xây dựng: chỉ số cố định và xác nhận khóa

Khi bảng FKS đã xây xong, truy vấn khóa x làm việc theo các bước:

```text
lookup(x):
    nếu tập khóa S rỗng: return NOT_FOUND

    i = h1(x)
    nếu bucket i rỗng: return NOT_FOUND

    j = h2_i(x)
    candidate = secondary[i][j]

    nếu candidate là ô trống: return NOT_FOUND
    nếu candidate.key != x: return NOT_FOUND
    return candidate.value
```

Với khóa số nguyên/từ máy có độ dài cố định, sau tiền xử lý, truy vấn cần **một phép băm mức một, một phép băm mức hai và nhiều nhất một phép so sánh khóa ứng viên**. Số thao tác không phụ thuộc vào n, nên thời gian tra cứu là **O(1) trường hợp xấu**, kể cả khi truy vấn một khóa ngoài S (miễn việc kiểm tra thành viên được cài như trên).

### Không thể bỏ qua kiểm tra thành viên

Hàm băm chỉ không va chạm trên các khóa thuộc **S**. Nếu `z\notin S`, nó vẫn có thể:

- Được đưa vào một bucket rỗng: biết ngay không có.
- Đi tới ô trống của bảng phụ: biết ngay không có.
- Đi tới ô chứa khóa `x\in S`: **phải so sánh `z` với `x`**, nếu không sẽ trả nhầm.

Vì vậy, khi cài một **từ điển tra cứu chính xác** bằng perfect hashing, nên lưu đủ khóa để xác nhận hoặc có một cơ chế xác thực **không tạo dương tính giả**. Chỉ có **một chỉ số đích** mà không có thông tin xác nhận thường không đủ để trả lời chính xác truy vấn membership cho mọi khóa ngoài S.

### Chi phí phụ thuộc kiểu khóa

Nếu khóa là số nguyên máy cố định và phép hash là số phép toán hằng, mô hình O(1) theo n phù hợp. Nếu khóa là chuỗi độ dài L, đọc và xử lý toàn bộ chuỗi để tính hash có thể mất **O(L)**; so sánh khóa có thể còn tốn O(L) khi tiền tố dài giống nhau. Khi ấy phát biểu chính xác hơn là **O(1) lượt truy cập bảng nhưng có chi phí xử lý khóa**.

### Khi cập nhật giá trị nhưng không cập nhật tập khóa

Một bảng chứa `key → value` có thể thay **value** của một key đã biết tại ô được dành sẵn, mà không thay hash hay thứ tự khóa. Điều đó vẫn giữ tính hoàn hảo trên S. Nhưng nếu thay **key**, thêm key hoặc xóa key khiến tập khóa logic cần phục vụ thay đổi, phải đánh giá lại hợp đồng; cách đơn giản và an toàn là **xây bảng mới** cho tập khóa mới.

## 8. Ví dụ cài đặt FKS bằng Python trên tập khóa nguyên tĩnh

Đoạn mã dưới đây cài một **static map** hai mức bằng Python. Nó nhận một `dict` có các **khóa nguyên khác nhau** trong đoạn `[0, p)`, với `p=2^{61}-1` là một số nguyên tố. Mỗi hàm băm được tham số hóa bởi `a\ne0` và `b`:

\[
h_{a,b,m}(x)=((a x+b)\bmod p)\bmod m.
\]

Khi `a` được chọn đều trong `1..p-1` và `b` được chọn đều trong `0..p-1`, hai khóa nguyên phân biệt dưới p được đưa tới hai giá trị trung gian **phân biệt, phân bố đều**. Sau khi lấy modulo m (với `m\le p`), xác suất va chạm không vượt `1/m`. Đây là một cách tạo **họ hàm băm phổ dụng** thích hợp cho mô hình minh họa. Bản cài đặt dùng `random.Random(seed)` để có thể tái lập ví dụ, không nhằm tạo bảo đảm mật mã.

### Cài đặt

```python
import random


class StaticFKSMap:
    """Băm hoàn hảo hai mức cho dict khóa int trong [0, 2**61-1)."""

    PRIME = (1 << 61) - 1

    def __init__(self, items, seed=2026):
        # dict có mỗi khóa nhiều nhất một giá trị.
        # Bản minh họa không xử lý khóa chuỗi/đối tượng tùy ý.
        if any(type(k) is not int or not (0 <= k < self.PRIME)
               for k in items):
            raise ValueError("Khóa phải là int trong [0, PRIME)")

        self._size = len(items)
        self._outer_ab = (0, 0)
        self._secondary = []  # Mỗi mục: (a, b, list các ô)
        if self._size == 0:
            return

        rng = random.Random(seed)
        n = self._size

        # Mức 1: tìm phân bố sao cho tổng k_i^2 <= 4n.
        while True:
            a = rng.randrange(1, self.PRIME)
            b = rng.randrange(self.PRIME)
            groups = [[] for _ in range(n)]

            for key, value in items.items():
                index = self._index(key, a, b, n)
                groups[index].append((key, value))

            total_squares = sum(len(group) ** 2 for group in groups)
            if total_squares <= 4 * n:
                self._outer_ab = (a, b)
                break

        # Mức 2: mỗi group có một bảng phụ riêng k_i^2 ô.
        secondary = []
        for group in groups:
            k = len(group)
            capacity = k * k

            if capacity == 0:
                secondary.append((0, 0, []))
                continue
            if capacity > self.PRIME:
                raise ValueError("Bảng phụ vượt miền hash minh họa")

            while True:
                a = rng.randrange(1, self.PRIME)
                b = rng.randrange(self.PRIME)
                slots = [None] * capacity
                collision = False

                for key, value in group:
                    index = self._index(key, a, b, capacity)
                    if slots[index] is not None:
                        collision = True
                        break
                    slots[index] = (key, value)

                if not collision:
                    secondary.append((a, b, slots))
                    break

        self._secondary = secondary

    @classmethod
    def _index(cls, key, a, b, capacity):
        # Chỉ gọi khi capacity > 0 và key thuộc miền [0, PRIME).
        return ((a * key + b) % cls.PRIME) % capacity

    def _find_entry(self, key):
        # None được dùng làm dấu "không có cặp".
        # Mỗi ô có dữ liệu là tuple (key, value), kể cả value=None.
        if (self._size == 0 or type(key) is not int
                or not (0 <= key < self.PRIME)):
            return None

        a, b = self._outer_ab
        bucket = self._index(key, a, b, self._size)
        inner_a, inner_b, slots = self._secondary[bucket]
        if not slots:
            return None

        index = self._index(key, inner_a, inner_b, len(slots))
        entry = slots[index]
        if entry is None or entry[0] != key:
            return None
        return entry

    def contains(self, key):
        return self._find_entry(key) is not None

    def get(self, key, default=None):
        entry = self._find_entry(key)
        return default if entry is None else entry[1]

    def __len__(self):
        return self._size

    def storage_summary(self):
        secondary_slots = sum(
            len(slots) for _, _, slots in self._secondary
        )
        return {
            "keys": self._size,
            "first_level_buckets": self._size,
            "second_level_slots": secondary_slots,
        }


data = {
    12: "Lệnh A",
    22: "Lệnh B",
    32: "Lệnh C",
    42: "Lệnh D",
}

table = StaticFKSMap(data)
print(table.get(22))                    # Lệnh B
print(table.get(32))                    # Lệnh C
print(table.contains(52))               # False
print(table.get(52, "KHÔNG CÓ"))        # KHÔNG CÓ
print(len(table))                       # 4
print(table.storage_summary()["keys"]) # 4

# Invariant riêng của FKS: tổng số ô bảng phụ <= 4n.
stats = table.storage_summary()
assert stats["second_level_slots"] <= 4 * stats["keys"]

# Giá trị None vẫn có thể là dữ liệu hợp lệ.
with_none = StaticFKSMap({7: None, 19: "x"})
assert with_none.contains(7)
assert with_none.get(7, "mất") is None

empty = StaticFKSMap({})
assert not empty.contains(7)
assert empty.get(7, "không có") == "không có"
```

### Đọc mã theo bất biến, không chỉ theo cú pháp

**Bước mức một:** với n khóa, chương trình thử các cặp hệ số `(a,b)` đến khi phân bố n bucket có tổng bình phương không vượt `4n`. Các bucket chỉ là **dữ liệu tạm lúc xây dựng**; về sau chúng được thay bằng các bảng phụ đã chọn.

**Bước mức hai:** mỗi bucket k khóa tạo một bảng phụ `k²` ô. Nếu có hai khóa cho cùng index, chương trình bỏ bảng tạm và thử tham số mới. Nhờ đó, bảng đã công bố **không có va chạm giữa những khóa thuộc cùng bucket**.

**Lúc tra cứu:** không có vòng thăm dò. Chương trình lấy bucket mức một, rồi index mức hai, cuối cùng kiểm tra `entry[0] == key` để từ chối khóa ngoài S. Kiểm tra `entry is None` tách được **ô trống** khỏi **giá trị hợp lệ là None**.

**Lúc xây lỗi:** vùng dữ liệu mức hai được dựng bằng các biến cục bộ. Nếu việc cấp phát `slots` thất bại, lời gọi khởi tạo không trả một bảng hoàn chỉnh sai bất biến. Bản mẫu chưa phải thư viện xử lý mọi giới hạn hệ thống, nhưng nó cho thấy nguyên tắc **chỉ công bố cấu trúc khi đã hoàn thành bước xây dựng**.

### Giới hạn có chủ đích của ví dụ

- Chỉ nhận khóa `int` không âm nhỏ hơn PRIME; **không** tùy ý băm chuỗi thành số rồi mặc định không có va chạm giữa các chuỗi. Nếu hai chuỗi khác nhau đã bị ánh xạ thành cùng một số nguyên trong bước tiền xử lý, FKS trên những số đó **không thể khôi phục sự phân biệt**.
- Chỉ số và phép nhân được Python hỗ trợ bằng số nguyên lớn; khi chuyển sang C/C++, phải tránh **tràn số** trong `a*x+b` và `k*k`, dùng số học modulo phù hợp, kiểm tra giới hạn cấp phát.
- Việc chọn hàm dùng thử ngẫu nhiên; không có vòng giới hạn lượt thử trong bản giáo dục. Một hệ thống thực tế có thể thêm ngưỡng thử, báo lỗi/retry hoặc chọn họ hàm khác khi tài nguyên bị giới hạn.
- Đây là **bảng tĩnh**: không có `insert` hay `delete` sau khi khởi tạo. Các khóa và tham số hash đã chọn không được tự sửa.
- Hash ở ví dụ nhằm phân bố và chứng minh cấu trúc, **không phải** hàm mật mã hoặc cơ chế bảo vệ chống dữ liệu độc hại.

## 9. Băm hoàn hảo tối thiểu: nhỏ hơn không có nghĩa đơn giản hơn

Một **MPHF** ánh xạ n khóa thành **n chỉ số phân biệt** từ 0 đến n−1. Nó không dành các bảng phụ `k_i²` thưa như FKS cơ bản. Tuy nhiên, để xây được ánh xạ tối thiểu cho tập khóa cụ thể, thuật toán thường phải lưu **metadata bổ sung** giúp quyết định index (chẳng hạn thông tin trên đồ thị, các nhãn phụ, các bảng displacement hay các cấu trúc hỗ trợ truy cập).

```text
S = {cat, dog, fox, owl}

Ví dụ một MPHF có thể là:
cat → 2
dog → 0
fox → 3
owl → 1

Tập index được dùng = {0, 1, 2, 3}.
Không có hai khóa thuộc S chung index.
```

**Một MPHF không nhất thiết sắp xếp các khóa.** Thứ tự index là kết quả của thuật toán xây dựng, có thể không liên quan thứ tự từ điển, thứ tự chèn hay thứ tự tăng của ID. Nếu ứng dụng cần duyệt theo thứ tự khóa hoặc truy vấn khoảng, bản thân MPHF không cung cấp khả năng đó.

### Hai khái niệm “tối thiểu” dễ bị nhầm

| Phát biểu | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “MPHF dùng đúng n giá trị đầu ra cho n khóa trong S.” | **Đúng** | Đó là định nghĩa *minimal* theo **phạm vi địa chỉ đích**. |
| “MPHF không cần lưu bất kỳ metadata nào.” | **Sai** | Hàm phải được biểu diễn bằng dữ liệu/thuật toán; các thuật toán thực tế có chi phí metadata khác nhau. |
| “MPHF dùng ít bit nhất có thể theo mọi mô hình.” | **Sai** | *Minimal* không đồng nghĩa *minimum-space*. |
| “MPHF trả giá trị khác biệt cho mọi khóa không thuộc S.” | **Sai** | Bảo đảm không va chạm chỉ áp dụng cho các khóa trong S. |
| “MPHF tự xác thực được khóa chưa từng có.” | **Sai** | Cần lưu khóa hoặc cơ chế membership khác nếu đòi hỏi câu trả lời chính xác. |

**Bộ nhớ tính đúng nghĩa** gồm không chỉ mảng giá trị tại n vị trí, mà còn hàm/metadata mô tả cách tính index, khóa hoặc thông tin xác nhận thành viên (nếu cần), bộ nhớ đệm xây dựng, và chi phí quản lý dữ liệu. Một MPHF tiết kiệm vị trí đích không đương nhiên tiết kiệm **tổng bộ nhớ** trong mọi bài toán nhỏ.

### Dùng MPHF để truy cập bảng giá trị

Nếu tập khóa được kiểm soát, có thể xây:

```text
index = mphf(key)        // trong [0, n)
value = values[index]    // mảng dài n
```

Với khóa **được biết chắc thuộc S** do quy trình trước đó xác thực, hai bước này rất thuận tiện. Nhưng nếu client có thể gửi **bất kỳ key nào**, phải thêm kiểm tra:

```text
index = mphf(key)
if keys[index] != key:
    return NOT_FOUND
return values[index]
```

Nếu muốn chỉ giữ **fingerprint ngắn** thay khóa đầy đủ, có thể giảm bộ nhớ nhưng phải chấp nhận hoặc phân tích kỹ **nguy cơ dương tính giả**. Với yêu cầu membership **chính xác tuyệt đối**, không được thay thế tùy tiện so sánh khóa bằng dấu vân tay có khả năng va chạm.

## 10. Độ phức tạp và đánh đổi của các phương án

Đặt n là số khóa **phân biệt** trong tập cố định S. Khi nói O(1) theo n, ta giả định khóa là từ máy có độ dài giới hạn và một lần hash, so sánh khóa, đọc ô mảng có chi phí hằng. Với chuỗi hoặc khóa phức tạp, cần cộng thêm chi phí xử lý khóa.

| Cấu trúc | Xây dựng | Tra cứu khóa | Bộ nhớ cấu trúc | Thêm/xóa khóa |
| --- | --- | --- | --- | --- |
| **Mảng không sắp xếp** | O(n) để chép dữ liệu | O(n) trường hợp xấu | O(n) | Thêm cuối có thể nhanh; tìm vị trí xóa O(n) |
| **Mảng sắp xếp** | O(n log n) bằng sắp xếp so sánh thông thường | O(log n) bằng tìm nhị phân | O(n) | Chèn/xóa có thể dịch O(n) phần tử |
| **Cây tìm kiếm cân bằng** | O(n log n) khi chèn từng khóa | O(log n) trường hợp xấu | O(n) | O(log n), không tính chi phí giá trị phức tạp |
| **Bảng băm động thông thường** | O(n) trung bình/kỳ vọng trong điều kiện phù hợp | O(1) trung bình/kỳ vọng, có thể O(n) trường hợp xấu | O(n) theo kích thước bảng được quản lý hợp lý | Có hỗ trợ thay đổi tập khóa |
| **FKS hoàn hảo hai mức** | **O(n) kỳ vọng** với họ hash phổ dụng | **O(1) trường hợp xấu** sau xây | **O(n)** ô và metadata | Thường **xây lại** khi đổi tập khóa |
| **MPHF cho n khóa** | Phụ thuộc thuật toán và yêu cầu bộ nhớ | Số lần truy cập cấu trúc thường hằng đối với thuật toán phù hợp | Mảng giá trị n ô **cộng metadata và kiểm tra membership** | Thường cần xây lại khi đổi khóa |

**Đọc bảng đúng ngữ cảnh:** dòng “bảng băm động O(1) trung bình” không phải bảo đảm không có va chạm; dòng “FKS O(1) trường hợp xấu” **không bao gồm thời gian xây dựng**, không nói rằng mọi khóa chuỗi dài được đọc trong O(1) byte, và không nói bảng hỗ trợ cập nhật khóa tùy ý.

### Chi phí nào thực sự bị loại bỏ?

Với FKS đã xây, một khóa x thuộc S được tìm bằng **hai vị trí xác định**. Ta không phải duyệt qua:

- Một danh sách liên kết của bucket có nhiều khóa.
- Một chuỗi thăm dò tuyến tính/bậc hai/băm kép có độ dài phụ thuộc xung đột.
- Một đường đi qua cây tìm kiếm có chiều cao log n.

Nhưng cấu trúc vẫn có thể phải đọc metadata của bucket, tính hash theo hai mức và kiểm tra khóa ứng viên. Số truy cập không tăng theo n, chứ **không phải không tốn thời gian**.

### Không gian FKS nhìn từ ví dụ

Với n khóa, mức một có n vị trí bucket. Tiêu chí `\sum k_i^2\le4n` bảo đảm tổng sức chứa bảng phụ không quá 4n ô. Tổng số **vị trí cấu trúc** vì vậy không vượt một bội hằng của n, nhưng từng vị trí còn có thể chứa:

- Trạng thái ô trống hoặc cặp khóa–giá trị.
- Tham số hàm băm mức hai của bucket tương ứng.
- Con trỏ/offset tới bảng phụ.
- Padding, overhead cấp phát và dữ liệu đối tượng.

Vì vậy, **O(n)** là cận tăng trưởng, không phải cam kết FKS luôn ít byte hơn một bảng băm thường hay một MPHF. Với n rất nhỏ, metadata của nhiều bảng phụ có thể đáng kể.

### Xây dựng một lần, tra cứu nhiều lần

Giả sử bước xây FKS mất thời gian `B(n)`, mỗi truy vấn mất `L_{\mathrm{FKS}}`, và ứng dụng thực hiện Q truy vấn. Tổng chi phí gần đúng:

\[
T_{\mathrm{FKS}}(n,Q)=B(n)+Q\,L_{\mathrm{FKS}}.
\]

Nếu Q ít, chi phí tìm hàm băm hoàn hảo có thể không đáng so với dùng mảng sắp xếp hay bảng băm thường. Khi Q rất lớn và tập khóa không đổi, đầu tư cho bước xây có thể hợp lý. Tuy nhiên, với cấu trúc thực tế, các **hằng số ẩn** và hiệu năng cache có thể đảo chiều kết quả trên các bộ dữ liệu khác nhau; cần đo trên workload đại diện.

## 11. Hạn chế trong ứng dụng thật và quy trình lựa chọn

### 11.1. Tập khóa thay đổi thì điều gì xảy ra?

Giả sử S = {12, 22, 32, 42} đã có hàm hoàn hảo. Khi thêm khóa mới 52, không có bảo đảm `h(52)` khác mọi vị trí của bốn khóa cũ. Nếu cho phép thêm trực tiếp vào ô va chạm mà không thay cấu trúc, tính hoàn hảo của tập mới **không còn**.

Các phương án:

1. **Xây lại** hàm/table cho `S'=S\cup\{52\}`, phù hợp khi cập nhật hiếm và có thể thực hiện theo đợt.
2. Dùng một **bảng băm động nhỏ làm tầng bổ sung** cho khóa mới, rồi định kỳ hợp nhất và xây lại bảng tĩnh; khi đó toàn hệ thống không còn là một bảng hoàn hảo duy nhất.
3. Chuyển hẳn sang bảng băm động hoặc cây nếu khóa thay đổi thường xuyên.

**Xóa khóa** cũng cần đặc tả. Nếu chỉ đánh dấu “không còn hoạt động” nhưng giữ nguyên khóa và hàm, cấu trúc có thể tiếp tục tra cứu O(1) nhưng cần một bit trạng thái hoạt động. Nếu muốn loại bỏ khóa khỏi bộ xác thực hoặc thu hồi bộ nhớ hoàn toàn, có thể cần xây lại. Một số thuật toán băm động hoàn hảo chuyên biệt hỗ trợ cập nhật, nhưng nằm ngoài phạm vi phương pháp FKS tĩnh ở bài này.

### 11.2. Khóa chuỗi và bước mã hóa

Trong ví dụ Python, miền khóa là các số nguyên từ 0 tới p−1. Với khóa là chuỗi, hai chuỗi khác nhau **phải còn phân biệt** sau mọi bước chuyển đổi dùng để chọn hàm hoàn hảo. Nếu chỉ áp dụng một hàm băm 32 bit lên hàng triệu chuỗi rồi coi kết quả số nguyên ấy là khóa duy nhất, hai chuỗi khác nhau có thể có cùng mã trung gian; không thuật toán FKS nào có thể tách lại hai giá trị đầu vào đã bị đồng nhất.

Cách xử lý có thể là thiết kế một họ hàm băm hoạt động **trực tiếp trên miền chuỗi**, hoặc đưa ra một cách mã hóa không làm mất thông tin trên tập khóa đã biết, kèm **kiểm tra khóa gốc** khi cần exact lookup. Phải tính chi phí đọc byte của chuỗi và metadata lưu ký tự.

### 11.3. Khóa trùng trong đầu vào

Một tập S về mặt toán học **không chứa hai bản sao cùng khóa**. Nếu dữ liệu đến dưới dạng danh sách:

```text
(12, "A")
(22, "B")
(12, "C")
```

trước khi xây phải quyết định:

- **Map:** giữ một giá trị cho khóa 12, ví dụ giá trị cuối hoặc báo lỗi trùng.
- **Multimap:** nhóm các giá trị dưới khóa 12, rồi băm hoàn hảo trên **tập khóa phân biệt** {12,22}; giá trị của mỗi khóa có thể là một list.
- **Mỗi bản ghi là một đối tượng có ID riêng:** thay khóa bằng ID bản ghi duy nhất nếu cần phân biệt hai lần xuất hiện.

Không được tuyên bố có n=3 **khóa phân biệt** khi đầu vào thực tế chỉ có hai khóa khác nhau. Với multimap tĩnh, perfect hashing thường áp dụng cho **khóa nhóm**, còn mỗi nhóm giữ cấu trúc giá trị phù hợp.

### 11.4. Tái lập kết quả và triển khai bảng tạo sẵn

Vì FKS dùng chọn hàm ngẫu nhiên khi xây, hai lần chạy có thể chọn các tham số và layout khác nhau dù tập khóa không đổi. Điều này **không ảnh hưởng** tới kết quả tra cứu nếu các bảng được dựng đúng. Nếu muốn tạo file dữ liệu tra cứu **ổn định giữa các bản build**, có thể:

- Dùng seed/công cụ xây nhất quán và định nghĩa cách sắp thứ tự khóa đầu vào.
- Lưu lại **tham số hash, các bảng phụ và số phiên bản định dạng** cùng dữ liệu.
- Kiểm tra các bất biến, checksum hoặc test vector sau khi nạp.

Seed cố định có thể hỗ trợ tái lập, nhưng không biến hàm băm thông thường thành hàm mật mã. Khi thay mã hóa khóa, số byte dữ liệu, cách tính hash hoặc phiên bản chương trình, cần xác nhận layout cũ còn tương thích.

### 11.5. Khóa không thuộc tập: chính xác hay có xác suất?

Một MPHF hoặc FKS **không cam kết phát hiện thành viên** chỉ từ chỉ số. Có ba lựa chọn chính:

| Cách xác thực | Tính đúng đắn | Bộ nhớ / chi phí |
| --- | --- | --- |
| Lưu **khóa gốc** ở ô và so sánh | Chính xác nếu phép so sánh đúng | Tốn chỗ lưu khóa; với chuỗi có thể tốn theo độ dài |
| Sử dụng một cấu trúc membership chính xác bên ngoài | Chính xác theo hợp đồng của cấu trúc đó | Thêm cấu trúc và thao tác tra cứu |
| Chỉ lưu fingerprint ngắn | Có thể **dương tính giả** nếu fingerprint va chạm | Ít bộ nhớ hơn nhưng cần phân tích xác suất lỗi |

Không nên trộn lẫn yêu cầu “xác suất sai rất nhỏ” với yêu cầu “không bao giờ nhận nhầm khóa”, đặc biệt trong cấu hình giao thức, kiểm tra quyền truy cập hay dữ liệu cần tính toàn vẹn cao.

### 11.6. Khi nào nên, không nên chọn?

| Yêu cầu thực tế | Khuyến nghị |
| --- | --- |
| Khóa cố định, tra cứu cực nhiều lần, chấp nhận bước xây riêng | Cân nhắc perfect hashing hoặc MPHF; đo cả build và lookup |
| Số lượng khóa ít, danh sách rất đơn giản | Duyệt tuyến tính, mảng sắp xếp hoặc switch có thể đủ tốt |
| Tập khóa cập nhật thường xuyên | Hash map động hoặc cây cân bằng thích hợp hơn |
| Cần **duyệt theo thứ tự** hoặc truy vấn khoảng | Mảng sắp xếp, cây cân bằng hoặc chỉ mục thứ tự phù hợp |
| Cần vị trí đích gọn đúng n ô | Cân nhắc MPHF, nhưng đếm cả metadata và kiểm tra khóa |
| Cần đáp ứng thời gian tra cứu tồi nhất có thể dự đoán | FKS sau tiền xử lý là một lựa chọn mạnh khi giả định khóa cố định được đáp ứng |
| Không thể có bước xây hoặc không thể dự trù bộ nhớ lúc build | Phân tích kỹ chi phí tiền xử lý, hoặc dùng cấu trúc đơn giản hơn |

## 12. Quy trình kiểm tra một bộ băm hoàn hảo

**Đừng chỉ kiểm tra số cặp va chạm bằng 0 rồi kết luận toàn bộ API đúng.** Nên xác minh cả việc tra cứu khóa ngoài tập, khóa/giá trị đặc biệt và sự nhất quán của metadata.

### Checklist cho giai đoạn xây

1. **Đầu vào có n khóa phân biệt thật không?** Nếu có trùng, phải áp dụng chính sách trước khi chọn hàm.
2. **Họ hàm băm có phù hợp miền khóa không?** Với FKS, cần cận xác suất va chạm đủ mạnh và tham số nằm trong miền hợp lệ.
3. **Mỗi bucket có đúng k_i khóa không?** Tổng k_i phải bằng n.
4. **Mức một có thỏa tổng bình phương?** Nếu chọn ngưỡng 4n, phải kiểm tra `sum(k_i²) ≤ 4n`.
5. **Bảng phụ đúng kích thước?** Với k_i>0, có k_i² ô; với bucket rỗng không được tính hash modulo 0.
6. **Không còn va chạm nội bộ?** Kiểm tra mỗi khóa của bucket đi tới một vị trí riêng.
7. **Metadata và slot đã sẵn sàng trước khi công bố?** Nếu lỗi cấp phát, không dùng bảng xây dở.

### Checklist cho giai đoạn tra cứu

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Mọi khóa thuộc S | Tìm đúng giá trị; không có hai khóa trùng một ô phụ |
| Khóa không thuộc S, rơi vào bucket rỗng | Trả NOT_FOUND |
| Khóa không thuộc S, rơi vào ô phụ trống | Trả NOT_FOUND |
| Khóa không thuộc S, trùng **địa chỉ ô** với khóa của S | **So sánh khóa rồi trả NOT_FOUND** |
| Giá trị lưu là 0, False hoặc None | Vẫn được xem là giá trị hợp lệ nếu khóa tồn tại |
| Tập khóa rỗng | Trả NOT_FOUND mà không modulo 0 |
| Chỉ một khóa | Tìm đúng khóa, mọi khóa khác bị từ chối |
| Khóa nhỏ nhất/lớn nhất trong miền đã quy định | Hash và so sánh đúng, không tràn số |
| Cập nhật value nhưng không đổi key | Tra cứu trả value mới mà không thay hàm hash |

### Đếm số ô và tính toàn vẹn

Với FKS theo ngưỡng `4n`, có thể kiểm tra:

\[
\begin{aligned}
\sum_i k_i &= n,\\
\sum_i k_i^2 &\le 4n,\\
\#\{\text{ô chứa khóa hợp lệ}\} &= n.
\end{aligned}
\]

Đồng thời với mỗi khóa x thuộc S, kiểm tra đúng bất biến:

\[
\operatorname{secondary}[h_1(x)]
\bigl[h_{2,h_1(x)}(x)\bigr].key=x.
\]

Một cách kiểm thử mạnh hơn là so sánh nhiều truy vấn với **map tham chiếu**: mọi khóa hợp lệ trả đúng giá trị, còn các khóa ngoài tập được lấy mẫu đại diện thì bị từ chối. Đây là cách tìm lỗi triển khai; **chứng minh hàm hoàn hảo trên S** vẫn phải dựa vào việc xác minh **toàn bộ n khóa** khi xây.

## 13. Bài tập tự kiểm tra

### Bài 1 — Kiểm tra định nghĩa

Cho `S=\{4,8,12\}` và `h(x)=x\bmod5`. Hàm h có hoàn hảo trên S không? Có tối thiểu không?

**Đáp án:** `h(4)=4`, `h(8)=3`, `h(12)=2` — ba giá trị khác nhau, nên h **hoàn hảo trên S**. Nhưng m=5 trong khi n=3 nên **không tối thiểu**.

### Bài 2 — Tính chuỗi vị trí trong ví dụ hai mức

Với `S=\{12,22,32,42\}`, mức một `h_1(x)=x\bmod4`, mức hai `g(x)=\lfloor x/10\rfloor\bmod4`, hãy xác định bảng phụ và ô chứa khóa 42.

**Đáp án:** `h_1(42)=2`, `g(42)=4\bmod4=0`. Khóa 42 nằm trong **bucket 2, ô phụ 0**. Cùng bucket đó có khóa 22 ở ô phụ 2.

### Bài 3 — Khóa ngoài tập

Trong ví dụ bài 2, khóa 52 không thuộc S nhưng cũng đi tới một ô có dữ liệu. Vì sao chỉ đọc giá trị theo chỉ số là chưa đủ?

**Đáp án:** `h_1(52)=0` và `g(52)=1`, trùng ô có khóa 12. Nếu không so sánh khóa ứng viên, hệ thống có thể **trả nhầm giá trị 12 cho truy vấn 52**.

### Bài 4 — Tính số ô FKS

Một tập n=6 khóa được phân vào các bucket có kích thước 3, 2, 1, các bucket còn lại rỗng. Tổng số ô phụ là bao nhiêu? Có thỏa điều kiện ≤4n không?

**Đáp án:** `3²+2²+1²=9+4+1=14` ô, nhỏ hơn `4n=24`. Cấu hình mức một được chấp nhận theo tiêu chí này.

### Bài 5 — Loại một phân bố xấu

Vẫn n=6, một hàm mức một đưa năm khóa vào bucket 0 và một khóa vào bucket 1. Có nên nhận nó nếu đang dùng ngưỡng 4n?

**Đáp án:** Không. Tổng bình phương là `5²+1²=26>24`; cần chọn hàm mức một khác.

### Bài 6 — Vì sao bảng phụ k² ô?

Với một bucket k=4 khóa, bảng phụ được cấp bao nhiêu ô theo FKS? Số cặp khóa phân biệt có khả năng va chạm là bao nhiêu? Cận số cặp va chạm kỳ vọng bằng bao nhiêu nếu xác suất mỗi cặp va chạm ≤1/m?

**Đáp án:** Cấp `m=4²=16` ô. Có `\binom{4}{2}=6` cặp; kỳ vọng số cặp va chạm không quá `6/16=3/8<1/2`. Do đó mỗi lần chọn hàm phụ có xác suất thành công hơn 1/2 theo lập luận đã nêu.

### Bài 7 — Phân biệt thời gian

Phát biểu “FKS có thời gian O(1) trường hợp xấu” cần được hiểu cho **giai đoạn nào**? Có đúng là toàn bộ quá trình xây và tra cứu chỉ cần O(1) thời gian không?

**Đáp án:** Đó là **mỗi phép tra cứu sau khi đã xây xong**, với khóa máy và phép hash/so sánh hằng. **Xây dựng** cần xét n khóa và có chi phí **O(n) kỳ vọng**, không phải O(1); số lần thử ngẫu nhiên có thể lớn trong trường hợp xấu.

### Bài 8 — MPHF và bộ nhớ

Một MPHF của n=100 khóa trả index từ 0 đến 99 không lặp trong S. Có thể kết luận tất cả cấu trúc chỉ tốn đúng 100 ô nhớ và phát hiện mọi khóa lạ mà không cần so sánh không?

**Đáp án:** Không. Cần lưu **metadata tính hàm** và có thể cần khóa gốc hoặc cấu trúc kiểm tra membership. Chỉ phạm vi index có đúng n vị trí; tổng bộ nhớ và kiểm tra khóa ngoài tập là vấn đề riêng.

### Bài 9 — Thay đổi tập khóa

Hệ thống đã xây perfect hash trên 1.000 mã sản phẩm. Hằng ngày có hàng trăm mã được thêm và xóa. Có nên chèn trực tiếp khóa mới vào bảng hoàn hảo cũ và kỳ vọng không bao giờ va chạm?

**Đáp án:** Không. Tính hoàn hảo được bảo đảm cho **tập khóa cũ**. Hãy cân nhắc bảng băm động, một tầng cập nhật bổ sung hoặc quy trình định kỳ xây lại; quyết định dựa trên tần suất thay đổi và chi phí tiền xử lý.

### Bài 10 — Map hay multimap?

Từ khóa `"array"` gắn với các tài liệu `doc1,doc5,doc9` và `"stack"` gắn với `doc2,doc9`. Nếu xây perfect hash trên tập từ khóa tĩnh, một ô phải chứa gì?

**Gợi ý đáp án:** Perfect hash được xây trên **hai khóa phân biệt** `"array"` và `"stack"`; mỗi ô có thể chứa **danh sách/tập tài liệu** tương ứng. Các giá trị của một từ khóa không phải ba khóa riêng biệt của hàm hoàn hảo.

---

**Ghi nhớ:** **Băm hoàn hảo** loại bỏ va chạm **trên tập khóa tĩnh S**, không loại bỏ khả năng khóa ngoài tập ánh xạ trùng ô. Phương pháp **FKS hai mức** dùng n bucket ở mức một, các bảng phụ `k_i²` ô và chọn hàm băm ngẫu nhiên để có **O(n) bộ nhớ**, **O(n) thời gian xây dựng kỳ vọng** và **O(1) tra cứu trường hợp xấu** theo số khóa sau tiền xử lý. **Băm hoàn hảo tối thiểu** có đúng n chỉ số đích nhưng vẫn có chi phí metadata và xác nhận membership. Chỉ chọn cách biểu diễn này sau khi xác định rõ **tập khóa có thực sự tĩnh**, yêu cầu về khóa ngoài tập, bộ nhớ và số lần tra cứu.
