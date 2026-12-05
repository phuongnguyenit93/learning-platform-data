# Ứng dụng đồng dư vào chu kỳ, kiểm tra và phân bố giá trị

Phép đồng dư cho phép thay một số nguyên bằng phần dư của nó khi chia cho một mô-đun. Hai số được xem là tương đương modulo `m` nếu hiệu của chúng chia hết cho `m`. Nhờ đó, những bài toán có tính lặp như đồng hồ, lịch, vòng đệm dữ liệu và chuỗi trạng thái có thể được mô tả bằng một tập hữu hạn các phần dư.

Đồng dư còn được dùng để kiểm tra dữ liệu bằng checksum, ánh xạ khóa vào bucket của bảng băm và phân tích cách các giá trị được phân bố giữa các lớp phần dư. Trong khoa học máy tính, hiểu đúng phép modulo giúp thiết kế thuật toán chu kỳ, phát hiện một số lỗi truyền dữ liệu và tránh sai lệch khi xử lý số âm hoặc chia ngẫu nhiên vào các nhóm.

## 1. Định nghĩa đồng dư

Cho hai số nguyên `a,b` và mô-đun nguyên dương `m`. Ta nói `a` đồng dư với `b` modulo `m`, ký hiệu:

\[
\boxed{a\equiv b\pmod m}
\]

nếu và chỉ nếu `m` chia hết hiệu `a-b`:

\[
m\mid(a-b).
\]

Ví dụ:

\[
17\equiv2\pmod5,
\]

vì `17-2=15` chia hết cho 5. Tương tự:

\[
-8\equiv2\pmod5,
\]

vì `-8-2=-10` cũng chia hết cho 5.

Đồng dư không có nghĩa hai số bằng nhau. Nó nói rằng hai số thuộc cùng một lớp phần dư khi chia cho `m`.

## 2. Phần dư chuẩn và lớp đồng dư

Với mô-đun `m>0`, mỗi số nguyên `a` có đúng một phần dư chuẩn `r` thỏa:

\[
a=qm+r,\qquad 0\le r<m,
\]

trong đó `q,r` là số nguyên. Phần dư chuẩn nằm trong tập:

\[
\{0,1,\ldots,m-1\}.
\]

Ví dụ modulo 7:

- `23` có phần dư chuẩn 2.
- `-5` có phần dư chuẩn 2 vì `-5=(-1)·7+2`.
- `14` có phần dư chuẩn 0.

Lớp đồng dư của `a` modulo `m` là tập:

\[
[a]_m=\{b\in\mathbb Z\mid b\equiv a\pmod m\}.
\]

Ví dụ:

\[
[2]_5=\{\ldots,-8,-3,2,7,12,17,\ldots\}.
\]

Có đúng `m` lớp đồng dư modulo `m`, được đại diện bởi `0,1,...,m-1`. Vì vậy, khi chỉ quan tâm đến một chu kỳ có `m` trạng thái, ta có thể lưu phần dư thay cho số nguyên có thể rất lớn.

## 3. Các phép toán tương thích với đồng dư

Nếu:

\[
a\equiv b\pmod m,\qquad c\equiv d\pmod m,
\]

thì:

\[
a+c\equiv b+d\pmod m,
\]

\[
a-c\equiv b-d\pmod m,
\]

\[
ac\equiv bd\pmod m.
\]

Ta cũng có thể nâng lũy thừa nguyên không âm:

\[
a^k\equiv b^k\pmod m,\qquad k\ge0.
\]

Các quy tắc này cho phép rút gọn số lớn trong quá trình tính toán. Ví dụ:

\[
38\cdot47\pmod7
\equiv3\cdot5\pmod7
\equiv15\pmod7
\equiv1\pmod7.
\]

### Không được chia tùy ý trong đồng dư

Phép cộng, trừ và nhân bảo toàn đồng dư. Phép chia thì cần điều kiện. Từ:

\[
ac\equiv bc\pmod m
\]

không phải lúc nào cũng suy ra `a ≡ b (mod m)`. Có thể khử `c` khi `gcd(c,m)=1`.

Ví dụ:

\[
2\cdot1\equiv2\cdot4\pmod6
\]

vì `2 ≡ 8 (mod 6)`, nhưng `1` không đồng dư `4` modulo 6. Không thể khử thừa số 2 vì `gcd(2,6)=2`.

Điều kiện này quan trọng khi biến đổi công thức đồng dư hoặc tìm nghịch đảo modulo.

## 4. Đồng dư mô tả chu kỳ

Một đại lượng lặp lại sau mỗi `m` bước có thể được mô tả bằng phần dư modulo `m`. Nếu một trạng thái chỉ phụ thuộc vào vị trí `n` trong chu kỳ, ta thường viết:

\[
state(n)=state(n\bmod m).
\]

Ví dụ, đồng hồ 24 giờ chỉ có các giá trị giờ `0` đến `23`. Nếu thời điểm hiện tại là 21 giờ và sau 8 giờ nữa, giờ hiển thị là:

\[
(21+8)\bmod24=29\bmod24=5.
\]

Kết quả là 5 giờ.

Với chu kỳ 7 ngày, nếu hôm nay được mã hóa bằng chỉ số `d` từ 0 đến 6, ngày sau `k` ngày có chỉ số:

\[
(d+k)\bmod7.
\]

Phần dư giữ lại đúng vị trí trong chu kỳ và bỏ đi số vòng lặp đầy đủ.

## 5. Chu kỳ trong dãy và hệ thống trạng thái hữu hạn

Xét một dãy được tạo bởi quy tắc xác định:

\[
x_{n+1}=F(x_n),
\]

trong đó mọi trạng thái `x_n` thuộc một tập hữu hạn `S`. Sau khi tạo `|S|+1` trạng thái, theo nguyên lý chuồng bồ câu phải có hai trạng thái trùng nhau: `x_i=x_j` với `i<j`.

Vì quy tắc chuyển trạng thái là xác định, hai trạng thái giống nhau sẽ có toàn bộ diễn tiến tương lai giống nhau. Do đó:

\[
x_{i+t}=x_{j+t}\quad\text{với mọi }t\ge0.
\]

Dãy cuối cùng sẽ lặp chu kỳ, có thể có một đoạn đầu chưa lặp (gọi là phần tiền chu kỳ). Chu kỳ có độ dài `j-i`.

Đây là một ứng dụng trực tiếp của nguyên lý chuồng bồ câu vào hệ thống hữu hạn. Nếu trạng thái là phần dư modulo `m`, số trạng thái tối đa là `m`, nên sau không quá `m+1` lần quan sát sẽ có trạng thái lặp.

### Ví dụ dãy truy hồi modulo

Xét:

\[
x_{n+1}=(3x_n+1)\bmod7,\qquad x_0=0.
\]

Ta tính được:

| `n` | `x_n` |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 4 |
| 3 | 6 |
| 4 | 5 |
| 5 | 2 |
| 6 | 0 |
| 7 | 1 |

Trạng thái 0 xuất hiện lại ở `n=6`, nên dãy lặp chu kỳ 6 từ đầu:

\[
0,1,4,6,5,2,0,1,4,6,5,2,\ldots
\]

Vì chu kỳ là 6, chỉ số `n` lớn có thể rút gọn modulo 6 để tìm trạng thái tương ứng.

## 6. Ứng dụng vào vòng đệm (circular buffer)

Vòng đệm có `capacity` vị trí được đánh số từ `0` đến `capacity-1`. Khi chỉ số đi qua vị trí cuối, nó quay lại 0. Nếu vị trí đầu hiện tại là `head` và muốn truy cập phần tử cách đó `offset` bước, chỉ số vật lý là:

\[
index=(head+offset)\bmod capacity.
\]

Ví dụ, vòng đệm có 8 vị trí và `head=6`. Phần tử cách đầu 4 bước nằm tại:

\[
(6+4)\bmod8=2.
\]

Phép modulo giúp chỉ số luôn nằm trong miền hợp lệ. Khi xử lý chỉ số âm hoặc độ lệch có thể âm, cần dùng phần dư chuẩn không âm.

```java
static int physicalIndex(int head, int offset, int capacity) {
    if (capacity <= 0) {
        throw new IllegalArgumentException("capacity must be positive");
    }
    return (int) Math.floorMod((long) head + offset, (long) capacity);
}
```

Chuyển phép cộng sang `long` trước khi cộng giúp tránh tràn `int` ở biểu thức `head + offset`. Hàm yêu cầu `capacity>0`; kết quả luôn thuộc `[0, capacity-1]`.

## 7. Ứng dụng vào checksum và kiểm tra dữ liệu

Checksum là giá trị phụ được tính từ dữ liệu để giúp phát hiện một số thay đổi hoặc lỗi. Một cách đơn giản là tính tổng các chữ số hoặc các phần tử rồi lấy phần dư modulo `m`.

### Kiểm tra tổng chữ số modulo 9

Vì:

\[
10\equiv1\pmod9,
\]

nên một số nguyên không âm có cùng phần dư modulo 9 với tổng các chữ số thập phân của nó.

Ví dụ:

\[
5832\equiv5+8+3+2=18\equiv0\pmod9.
\]

Nếu một chữ số bị thay đổi làm phần dư modulo 9 thay đổi, phép kiểm tra có thể phát hiện lỗi. Nhưng checksum modulo 9 không phát hiện được mọi lỗi: đổi chỗ hai chữ số không làm thay đổi tổng chữ số, và một thay đổi tổng cộng thêm hoặc bớt bội số của 9 cũng không làm thay đổi phần dư.

### Checksum tổng modulo `m`

Với dãy số nguyên `a₁,...,aₙ`, có thể tính:

\[
C=\left(\sum_{i=1}^{n}a_i\right)\bmod m.
\]

Khi nhận dữ liệu, tính lại `C` và so sánh với checksum đã gửi. Nếu khác nhau, dữ liệu chắc chắn đã thay đổi theo cách ảnh hưởng checksum. Nếu bằng nhau, dữ liệu vẫn có thể sai vì nhiều dãy khác nhau có cùng tổng modulo `m`.

### Checksum có trọng số

Một cách kiểm tra mạnh hơn tổng đơn giản là gán trọng số cho từng vị trí:

\[
C=\left(\sum_{i=1}^{n}w_i a_i\right)\bmod m.
\]

Trọng số khác nhau giúp một số lỗi đổi vị trí hoặc thay đổi chữ số làm checksum thay đổi. Ví dụ, tổng luân phiên modulo 11 dùng các trọng số `+1,-1,+1,-1,...`; do `10 ≡ -1 (mod 11)`, nó liên hệ trực tiếp với biểu diễn thập phân. Việc chọn mô-đun và trọng số phụ thuộc loại lỗi cần phát hiện.

Checksum đơn giản hữu ích để phát hiện lỗi ngẫu nhiên, nhưng không phải cơ chế bảo mật. Người cố ý sửa dữ liệu có thể tạo dữ liệu khác có cùng checksum. Khi cần xác thực chống giả mạo, phải dùng mã xác thực thông điệp (MAC) hoặc chữ ký số phù hợp, với khóa và quy trình bảo mật được quản lý đúng.

## 8. Ứng dụng vào phân bố giá trị và bucket của bảng băm

Một hàm ánh xạ giá trị nguyên `h` vào `m` bucket thường dùng:

\[
bucket(h)=h\bmod m,
\]

với phần dư được chuẩn hóa trong `[0,m-1]`. Khi có nhiều khóa hơn số bucket, nguyên lý chuồng bồ câu bảo đảm ít nhất hai khóa rơi vào cùng bucket. Tuy nhiên, số bucket nhiều không tự bảo đảm phân bố đều; điều đó còn phụ thuộc vào dữ liệu và chất lượng hàm băm.

Trong Java, toán tử `%` có thể trả về phần dư âm nếu số bị chia âm. Dùng `Math.floorMod` khi cần chỉ số không âm:

```java
static int bucketIndex(Object key, int bucketCount) {
    if (bucketCount <= 0) {
        throw new IllegalArgumentException("bucketCount must be positive");
    }
    return Math.floorMod(key.hashCode(), bucketCount);
}
```

Nếu `hashCode()` trả về số âm, `Math.floorMod` vẫn đưa kết quả vào khoảng `[0,bucketCount-1]`. Trong ứng dụng thật, cần bảo đảm các khóa bằng nhau theo `equals` có cùng `hashCode`, đồng thời thiết kế cấu trúc xử lý va chạm.

### Phân bố phần dư khi miền đầu vào hữu hạn

Giả sử các số nguyên `0,1,...,N-1` được phân vào `m` lớp phần dư. Viết:

\[
N=qm+r,\qquad 0\le r<m.
\]

Khi đó:

- `r` lớp phần dư đầu tiên có `q+1` giá trị.
- `m-r` lớp còn lại có `q` giá trị.

Ví dụ, ánh xạ 10 giá trị `0..9` vào 4 bucket:

| Bucket | Các giá trị | Số lượng |
|---:|---|---:|
| 0 | 0, 4, 8 | 3 |
| 1 | 1, 5, 9 | 3 |
| 2 | 2, 6 | 2 |
| 3 | 3, 7 | 2 |

Phân bố lệch tối đa một phần tử trong ví dụ này vì đầu vào là một đoạn liên tiếp và mọi giá trị được xem như nhau. Với dữ liệu thực tế không đều, các bucket có thể lệch nhiều hơn.

## 9. Modulo bias khi chọn ngẫu nhiên một bucket

Giả sử bộ sinh số ngẫu nhiên tạo đều một số `X` trong `[0,N-1]`, sau đó ta lấy `X mod m`. Nếu `N` không chia hết cho `m`, các phần dư không có xác suất bằng nhau.

Với `N=10`, `m=4`, các phần dư 0 và 1 có 3 tiền ảnh, còn 2 và 3 có 2 tiền ảnh. Vì vậy:

\[
P(X\bmod4=0)=P(X\bmod4=1)=\frac3{10},
\]

\[
P(X\bmod4=2)=P(X\bmod4=3)=\frac2{10}.
\]

Sự chênh lệch này được gọi là *modulo bias*. Nếu cần chọn đều một trong `m` giá trị, có thể dùng rejection sampling: chỉ nhận các giá trị trong một miền có kích thước là bội số của `m`, rồi mới lấy modulo. Các giá trị ngoài miền đó được lấy lại.

Ví dụ, nếu nguồn tạo đều `0..15` và cần 4 kết quả, miền có 16 giá trị chia hết cho 4 nên phép modulo 4 cho mỗi kết quả đúng 4 tiền ảnh. Nếu miền chỉ có 10 giá trị, cần loại bỏ 2 giá trị để còn 8 giá trị, sau đó lấy modulo 4 để mỗi kết quả có đúng 2 tiền ảnh.

Với hệ thống bảo mật, không nên tự thiết kế bộ sinh số ngẫu nhiên hoặc cách lấy mẫu nếu thư viện mật mã của nền tảng đã cung cấp hàm chọn số nguyên trong khoảng với phân bố không thiên lệch.

## 10. Dãy đồng dư và bộ sinh đồng dư tuyến tính

Một bộ sinh đồng dư tuyến tính (*linear congruential generator*, LCG) tạo dãy theo công thức:

\[
x_{n+1}=(ax_n+c)\bmod m,
\]

trong đó `a,c,m` là các tham số nguyên, `m>0` và trạng thái luôn được chuẩn hóa về `[0,m-1]`.

Vì chỉ có `m` trạng thái, dãy tất định sẽ tuần hoàn sau một đoạn hữu hạn. Tuy nhiên, chu kỳ có thể ngắn hơn `m`; không phải lựa chọn tham số nào cũng tạo ra chu kỳ đầy đủ. Một số điều kiện trên `a,c,m` quyết định khi nào chu kỳ đạt độ dài tối đa.

LCG là ví dụ hữu ích để học về chu kỳ và phép đồng dư, nhưng không nên dùng một LCG tự cài đặt làm bộ sinh số ngẫu nhiên mật mã. Chu kỳ dài không tự bảo đảm tính khó dự đoán hoặc tính an toàn.

## 11. Kết hợp nhiều chu kỳ bằng định lý số dư Trung Hoa

Đôi khi một trạng thái cần thỏa đồng thời nhiều điều kiện chu kỳ. Nếu các mô-đun đôi một nguyên tố cùng nhau, định lý số dư Trung Hoa cho biết hệ đồng dư có nghiệm duy nhất modulo tích các mô-đun.

Ví dụ:

\[
x\equiv2\pmod3,\qquad x\equiv3\pmod5.
\]

Các số đồng dư 2 modulo 3 là `2,5,8,11,...`; trong đó `8` đồng dư 3 modulo 5. Do đó:

\[
x\equiv8\pmod{15}.
\]

Nghiệm này mô tả mọi thời điểm thỏa cả chu kỳ 3 và chu kỳ 5. Có thể dùng cách kết hợp tương tự khi đồng bộ lịch lặp, chu kỳ tác vụ hoặc các điều kiện định kỳ độc lập.

Nếu các mô-đun không nguyên tố cùng nhau, hệ không phải lúc nào cũng có nghiệm. Chẳng hạn `x≡0 (mod 4)` và `x≡1 (mod 2)` mâu thuẫn vì mọi số chia hết cho 4 đều chẵn. Điều kiện tổng quát để hệ hai đồng dư có nghiệm là hai vế phải đồng dư nhau modulo `gcd(m,n)`.

## 12. Cách chọn mô-đun và đánh giá phân bố

Khi thiết kế phép phân nhóm bằng modulo, cần trả lời:

1. **Mô-đun là bao nhiêu?** Số bucket hoặc độ dài chu kỳ cần phù hợp với số trạng thái và yêu cầu của hệ thống.
2. **Đầu vào có phân bố như thế nào?** Các phần dư có thể không đồng đều nếu dữ liệu có cấu trúc.
3. **Có số âm không?** Cần chuẩn hóa phần dư để làm chỉ số hoặc nhãn không âm.
4. **Có yêu cầu chọn ngẫu nhiên đều không?** Nếu có, phải loại bỏ modulo bias khi miền nguồn không chia hết cho số lựa chọn.
5. **Có nhiều chu kỳ cần thỏa đồng thời không?** Có thể dùng định lý số dư Trung Hoa khi điều kiện mô-đun phù hợp.
6. **Có cần bảo mật không?** Checksum và hàm băm thông thường không thay thế MAC, chữ ký số hoặc bộ sinh ngẫu nhiên mật mã.

Để đánh giá phân bố bucket, có thể đếm số phần tử ở mỗi bucket, xem bucket rỗng, tải lớn nhất và độ chênh giữa các bucket. Những số liệu này giúp phát hiện phân bố lệch, nhưng không thay thế phân tích về dữ liệu đầu vào và hàm ánh xạ.

## 13. Những lỗi thường gặp

**Nhầm đồng dư với bằng nhau.** `17 ≡ 2 (mod 5)` không có nghĩa `17=2`; nó có nghĩa hiệu chia hết cho 5.

**Dùng phần dư âm làm chỉ số.** Trong Java, `-1 % 8` cho `-1`, không phải 7. Dùng `Math.floorMod(-1,8)` để nhận chỉ số hợp lệ 7.

**Chia hai vế trong đồng dư mà không kiểm tra gcd.** Chỉ được khử thừa số khi nó nguyên tố cùng nhau với mô-đun.

**Cho rằng modulo luôn phân bố đều.** Phân bố đều chỉ có thể kết luận dưới giả thiết thích hợp về miền đầu vào và cách lấy mẫu. Dữ liệu thực tế có thể tập trung vào một số lớp phần dư.

**Cho rằng nhiều bucket thì không có va chạm.** Nếu số khóa lớn hơn số bucket, va chạm bắt buộc xảy ra. Thiết kế hàm băm nhằm phân bố tốt và xử lý va chạm hiệu quả.

**Dùng checksum như cơ chế bảo mật.** Hai thông điệp khác nhau có thể có cùng checksum. Khi cần chống sửa đổi có chủ ý, dùng MAC hoặc chữ ký số.

**Bỏ qua modulo bias.** Lấy số ngẫu nhiên trong miền có kích thước không chia hết cho `m` rồi lấy `% m` có thể làm một số kết quả xuất hiện thường xuyên hơn.

**Giả định dãy modulo luôn có chu kỳ tối đa.** Hệ trạng thái hữu hạn bảo đảm dãy tất định cuối cùng tuần hoàn, nhưng độ dài chu kỳ phụ thuộc quy tắc và tham số.

## 14. Tự kiểm tra

1. Giải thích vì sao `-8 ≡ 2 (mod 5)`.
2. Tính `38·47 mod 7` bằng cách rút gọn các thừa số trước khi nhân.
3. Một đồng hồ chỉ hiển thị giờ từ 0 đến 23. Sau 17 giờ kể từ 20 giờ, đồng hồ hiển thị mấy giờ?
4. Vì sao một dãy tất định có hữu hạn trạng thái cuối cùng phải lặp lại?
5. Vòng đệm có 10 vị trí, `head=8`, `offset=5`. Chỉ số vật lý là bao nhiêu?
6. Vì sao tổng chữ số modulo 9 không phát hiện được việc đổi chỗ hai chữ số?
7. Có 10 giá trị đồng khả năng từ 0 đến 9, ánh xạ vào 4 bucket bằng modulo. Số lượng phần tử mỗi bucket là bao nhiêu?
8. Vì sao lấy số ngẫu nhiên từ 0 đến 9 rồi `% 4` không tạo phân bố đều?
9. Điều kiện nào cho phép khử thừa số `c` từ `ac ≡ bc (mod m)`?
10. Giải hệ `x ≡ 2 (mod 3)`, `x ≡ 3 (mod 5)`.

**Gợi ý trả lời:**

1. Vì `-8-2=-10` chia hết cho 5.
2. `38≡3`, `47≡5 (mod 7)`, nên tích đồng dư `3·5=15≡1 (mod 7)`.
3. `(20+17) mod 24 = 37 mod 24 = 13`, tức 13 giờ.
4. Sau `|S|+1` lần quan sát có hai trạng thái giống nhau; tính tất định khiến mọi trạng thái tiếp theo lặp theo cùng chu kỳ.
5. `(8+5) mod 10 = 3`.
6. Vì tổng các chữ số không đổi khi đổi chỗ, nên tổng modulo 9 cũng không đổi.
7. `10=2·4+2`: bucket 0 và 1 có 3 phần tử; bucket 2 và 3 có 2 phần tử.
8. Vì hai phần dư đầu có 3 tiền ảnh, hai phần dư còn lại chỉ có 2 tiền ảnh.
9. Khi `gcd(c,m)=1`.
10. `x≡8 (mod 15)`.

## Kết luận

Đồng dư gom các số nguyên thành những lớp phần dư và cung cấp công cụ mô tả chu kỳ bằng một tập trạng thái hữu hạn. Các phép cộng, trừ và nhân tương thích với đồng dư, nhưng phép chia cần điều kiện về ước chung lớn nhất. Trong khoa học máy tính, modulo được dùng để tính chỉ số vòng đệm, mô hình hóa chu kỳ, xây checksum, ánh xạ khóa vào bucket và phân tích phân bố giá trị. Cần chú ý phần dư âm, va chạm và modulo bias; checksum đơn giản chỉ hỗ trợ phát hiện một số lỗi, không bảo đảm tính toàn vẹn chống tấn công. Khi có nhiều chu kỳ, định lý số dư Trung Hoa có thể kết hợp các điều kiện thành một mô-đun chung.
