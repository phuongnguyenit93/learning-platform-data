# Nguyên tố cùng nhau và các hệ quả về chia hết

Trong module **Computer Science Mathematical Foundations**, số học và đồng dư cung cấp công cụ để phân tích cấu trúc số nguyên, chứng minh tính đúng của phép tính và xây dựng các thuật toán trên số học mô-đun. Hai số **nguyên tố cùng nhau** khi ước chung lớn nhất của chúng bằng `1`. Dù từng số có thể là hợp số, việc không có ước chung lớn hơn `1` tạo ra nhiều quy tắc chia hết mạnh mẽ: luật khử ước, tính chia hết cho tích, đồng nhất thức Bézout và sự tồn tại của nghịch đảo mô-đun.

## 1. Ước chung lớn nhất và nguyên tố cùng nhau

Với hai số nguyên `a`, `b` không đồng thời bằng `0`, **ước chung lớn nhất** của chúng, ký hiệu `gcd(a, b)` hoặc `ƯCLN(a, b)`, là số nguyên dương lớn nhất chia hết cả `a` và `b`.

Ta nói `a` và `b` **nguyên tố cùng nhau** (coprime, relatively prime) nếu:

```text
gcd(a, b) = 1
```

Điều này có nghĩa `1` là ước chung dương duy nhất của chúng. Mỗi số riêng lẻ không nhất thiết là số nguyên tố.

Ví dụ:

- `gcd(8, 15) = 1`, nên `8` và `15` nguyên tố cùng nhau.
- `gcd(12, 18) = 6`, nên `12` và `18` không nguyên tố cùng nhau.
- `gcd(9, 28) = 1`, dù cả `9` và `28` đều là hợp số.
- Với mọi số nguyên `n`, `gcd(1, n) = 1`.

ƯCLN không thay đổi nếu đổi dấu một trong hai số: `gcd(a, b) = gcd(|a|, |b|)`. Trong các ví dụ chia hết, ta thường xét số nguyên dương để việc diễn đạt thứ tự và bội số đơn giản hơn.

## 2. Nhận biết hai số nguyên tố cùng nhau

### 2.1. Dựa trên phân tích thừa số nguyên tố

Hai số nguyên dương nguyên tố cùng nhau khi và chỉ khi chúng không có thừa số nguyên tố chung.

Ví dụ:

```text
12 = 2² × 3
25 = 5²
```

Hai phân tích không có thừa số nguyên tố chung, nên `gcd(12, 25) = 1`.

Ngược lại:

```text
18 = 2 × 3²
30 = 2 × 3 × 5
```

Cả hai cùng chứa `2` và `3`, nên `gcd(18, 30) = 6`.

Phân tích thừa số hữu ích để hiểu cấu trúc, nhưng với số lớn, việc phân tích hoàn toàn thành thừa số nguyên tố có thể tốn kém. Để tính ƯCLN, thuật toán Euclid thường hiệu quả hơn.

### 2.2. Thuật toán Euclid

Thuật toán Euclid dùng tính chất:

```text
gcd(a, b) = gcd(b, a mod b), với b ≠ 0
```

Lặp phép chia có dư cho đến khi số dư bằng `0`. Số khác `0` cuối cùng là ƯCLN.

Ví dụ tính `gcd(252, 105)`:

```text
252 = 2 × 105 + 42
105 = 2 × 42  + 21
42  = 2 × 21  + 0

gcd(252, 105) = 21
```

Vì kết quả bằng `21`, hai số `252` và `105` không nguyên tố cùng nhau.

Với `gcd(35, 12)`:

```text
35 = 2 × 12 + 11
12 = 1 × 11 + 1
11 = 11 × 1 + 0

gcd(35, 12) = 1
```

Vậy `35` và `12` nguyên tố cùng nhau.

Thuật toán Euclid có thời gian chạy `O(log min(a, b))` phép chia trong mô hình số học chuẩn; số phép chia tăng chậm theo độ lớn của đầu vào. Nếu tính chi phí bit cho số nguyên rất lớn, cần xét thêm chi phí của phép chia số lớn.

## 3. Đồng nhất thức Bézout

Một kết quả nền tảng của số học là **đồng nhất thức Bézout**: với hai số nguyên `a`, `b` không đồng thời bằng `0`, tồn tại các số nguyên `x`, `y` sao cho:

```text
ax + by = gcd(a, b)
```

Đặc biệt, `a` và `b` nguyên tố cùng nhau khi và chỉ khi tồn tại `x`, `y ∈ ℤ` thỏa:

```text
ax + by = 1
```

Ví dụ với `35` và `12`, từ các phép chia của thuật toán Euclid:

```text
1 = 12 - 1 × 11
  = 12 - (35 - 2 × 12)
  = 3 × 12 - 35
```

Do đó:

```text
(-1) × 35 + 3 × 12 = 1
```

Ta đã biểu diễn `1` thành tổ hợp tuyến tính nguyên của `35` và `12`, xác nhận chúng nguyên tố cùng nhau.

Thuật toán Euclid mở rộng tìm được cả `gcd(a, b)` lẫn các hệ số `x`, `y`. Các hệ số này có thể âm; điều đó hoàn toàn hợp lệ vì chúng là số nguyên.

## 4. Bổ đề Euclid tổng quát và luật khử ước

Hệ quả quan trọng nhất của tính nguyên tố cùng nhau là:

**Bổ đề:** Nếu `gcd(a, b) = 1` và `a | bc`, thì `a | c`.

Ở đây `a | z` nghĩa là tồn tại số nguyên `k` sao cho `z = ak`.

### 4.1. Chứng minh bằng Bézout

Vì `gcd(a, b) = 1`, theo Bézout tồn tại `x`, `y ∈ ℤ` sao cho:

```text
ax + by = 1
```

Nhân hai vế với `c`:

```text
acx + bcy = c
```

Ta biết `a | bc`, nên `bc = ak` với một số nguyên `k`. Vì vậy `bcy = aky` chia hết cho `a`; hiển nhiên `acx` cũng chia hết cho `a`. Tổng hai số cùng chia hết cho `a` vẫn chia hết cho `a`, suy ra `a | c`.

Điều kiện `gcd(a, b) = 1` là thiết yếu. Nếu bỏ điều kiện này, kết luận có thể sai. Chẳng hạn `a = 6`, `b = 4`, `c = 3`: `6 | 4 × 3` đúng nhưng `6 | 3` sai.

### 4.2. Luật khử ước

Từ bổ đề, nếu `gcd(a, c) = 1` và `a | bc`, ta có thể khử thừa số `c` để suy ra `a | b`.

Ví dụ, `7 | 5b` và `gcd(7, 5) = 1` thì `7 | b`.

Không được khử một thừa số bất kỳ nếu chưa kiểm tra điều kiện nguyên tố cùng nhau. Ví dụ `6 | 4 × 3` không cho phép kết luận `6 | 3`, vì `gcd(6, 4) ≠ 1`.

### 4.3. Trường hợp ước là số nguyên tố

Nếu `p` là số nguyên tố và `p | ab`, thì:

```text
p | a  hoặc  p | b
```

Đây là dạng quen thuộc của bổ đề Euclid. Vì `p` nguyên tố, nếu `p` không chia hết `a` thì `gcd(p, a) = 1`; áp dụng bổ đề tổng quát với `p | ab`, ta suy ra `p | b`.

## 5. Hai số nguyên tố cùng nhau cùng chia hết một số

Nếu `a` và `b` nguyên tố cùng nhau, đồng thời cả hai đều chia hết `n`, thì tích `ab` cũng chia hết `n`:

```text
gcd(a, b) = 1, a | n, b | n  ⇒  ab | n
```

**Chứng minh:** Vì `a | n`, viết `n = ak`. Do `b | n`, ta có `b | ak`. Mà `gcd(a, b) = 1`, theo bổ đề Euclid suy ra `b | k`. Viết `k = bm`, ta được:

```text
n = ak = a(bm) = abm
```

Vậy `ab | n`.

Ví dụ, nếu một số nguyên `n` chia hết cho cả `8` và `15`, do `gcd(8, 15) = 1`, ta kết luận `120 | n`.

Điều kiện nguyên tố cùng nhau không thể bỏ. Chẳng hạn `6` và `8` cùng chia hết `24`, nhưng tích `48` không chia hết `24`.

### 5.1. Chia hết cho từng thừa số và chia hết cho tích

Với `a`, `b` nguyên tố cùng nhau, ta có tương đương:

```text
ab | n  ⇔  (a | n và b | n)
```

Chiều từ trái sang phải đúng với mọi `a`, `b`: nếu `n = abk`, thì `n` chia hết cho cả `a` và `b`. Chiều ngược cần điều kiện `gcd(a, b) = 1` như chứng minh ở trên.

## 6. Một số hệ quả khác về ƯCLN

### 6.1. Tích với một số nguyên tố cùng nhau

Nếu `gcd(a, b) = 1` và `gcd(a, c) = 1`, thì:

```text
gcd(a, bc) = 1
```

Một cách thấy điều này là: không có số nguyên tố nào chia đồng thời `a` và `b`, cũng không có số nguyên tố nào chia đồng thời `a` và `c`; do đó không có số nguyên tố nào là ước chung của `a` và `bc`.

Ví dụ, `gcd(14, 9) = 1` và `gcd(14, 25) = 1`, nên `gcd(14, 9 × 25) = 1`.

### 6.2. Lũy thừa vẫn nguyên tố cùng nhau

Nếu `gcd(a, b) = 1` và `k ≥ 1`, thì:

```text
gcd(a, b^k) = 1
```

Vì mọi ước nguyên tố của `b^k` cũng là ước nguyên tố của `b`; không thể xuất hiện ước nguyên tố chung mới với `a`.

### 6.3. ƯCLN với một tích

Với các số nguyên dương, ta có công thức:

```text
gcd(a, bc) = gcd(a, b) × gcd(a / gcd(a,b), c)
```

Trong biểu thức này, `a / gcd(a,b)` là số nguyên. Công thức cho thấy khi `a` và `b` đã nguyên tố cùng nhau, nó rút gọn thành `gcd(a, bc) = gcd(a, c)`.

Ví dụ, vì `gcd(7, 10) = 1`, nên `gcd(7, 10 × 9) = gcd(7, 9) = 1`.

## 7. Nghịch đảo mô-đun

Với số nguyên dương `m`, hai số nguyên `a` và `m` nguyên tố cùng nhau khi và chỉ khi tồn tại số nguyên `x` sao cho:

```text
ax ≡ 1 (mod m)
```

`x` được gọi là **nghịch đảo nhân** của `a` modulo `m`.

### 7.1. Vì sao điều kiện là nguyên tố cùng nhau?

Ta có:

```text
ax ≡ 1 (mod m)
⇔ ax - 1 chia hết cho m
⇔ tồn tại y ∈ ℤ sao cho ax - my = 1
```

Đây chính là đồng nhất thức Bézout cho `a` và `m`. Vì vậy nghiệm `x` tồn tại khi và chỉ khi `gcd(a, m) = 1`.

### 7.2. Ví dụ tìm nghịch đảo

Ta đã có:

```text
(-1) × 35 + 3 × 12 = 1
```

Xét modulo `12`, ta được:

```text
(-1) × 35 ≡ 1 (mod 12)
```

Vì `-35 ≡ 1 (mod 12)`, nghịch đảo của `35` modulo `12` là `11`:

```text
35 × 11 = 385 ≡ 1 (mod 12)
```

Thực tế, `35 ≡ 11 (mod 12)` và `11 × 11 = 121 ≡ 1 (mod 12)`.

Nghịch đảo mô-đun được dùng trong giải phương trình đồng dư, thuật toán RSA và các giao thức mật mã. Trong RSA, việc chọn các số nguyên tố khác nhau tạo ra những mô-đun và số mũ thỏa điều kiện nguyên tố cùng nhau để xây dựng phép biến đổi có thể đảo ngược.

## 8. Liên hệ với định lý số dư Trung Hoa

Cho hai mô-đun dương `m`, `n` nguyên tố cùng nhau. Với mọi số nguyên `a`, `b`, hệ đồng dư:

```text
x ≡ a (mod m)
x ≡ b (mod n)
```

có nghiệm và nghiệm là duy nhất theo modulo `mn`.

Điều kiện `gcd(m, n) = 1` bảo đảm hai mô-đun không có ước chung lớn hơn `1`. Định lý số dư Trung Hoa cho phép ghép hai điều kiện đồng dư thành một lớp dư duy nhất modulo tích. Với nhiều mô-đun đôi một nguyên tố cùng nhau, kết quả mở rộng tương tự.

Ví dụ, giải hệ:

```text
x ≡ 2 (mod 3)
x ≡ 3 (mod 5)
```

Các mô-đun `3` và `5` nguyên tố cùng nhau. Các số đồng dư `2` modulo `3` là `2, 5, 8, 11, 14, ...`; trong đó `8 ≡ 3 (mod 5)`. Vậy nghiệm là:

```text
x ≡ 8 (mod 15)
```

Mọi nghiệm nguyên có dạng `x = 8 + 15k` với `k ∈ ℤ`.

## 9. Những mệnh đề dễ nhầm

| Mệnh đề | Đúng khi nào? |
|---|---|
| `gcd(a,b)=1` và `a|bc` suy ra `a|c` | Luôn đúng |
| `a|bc` suy ra `a|b` | Không đúng nói chung; cần thêm `gcd(a,c)=1` |
| `a|n` và `b|n` suy ra `ab|n` | Cần `gcd(a,b)=1` |
| `ab|n` suy ra `a|n` và `b|n` | Luôn đúng |
| `gcd(a,b)=1` nghĩa là `a` hoặc `b` nguyên tố | Sai; ví dụ `8` và `15` |
| `gcd(a,m)=1` bảo đảm `a` có nghịch đảo modulo `m` | Đúng với `m > 0` |

Đặc biệt, “nguyên tố cùng nhau” là quan hệ giữa hai số, không phải khẳng định mỗi số đều là số nguyên tố.

## 10. Ứng dụng trong khoa học máy tính

**Số học mô-đun và mật mã.** Nghịch đảo mô-đun chỉ tồn tại khi số cần đảo nguyên tố cùng nhau với mô-đun. Thuật toán Euclid mở rộng tìm được nghịch đảo mà không cần thử lần lượt mọi giá trị.

**Tính toán phân rã và ghép kết quả.** Khi hai mô-đun nguyên tố cùng nhau, định lý số dư Trung Hoa cho phép biểu diễn một giá trị theo nhiều phần dư nhỏ hơn, sau đó khôi phục lớp dư modulo tích.

**Rút gọn phân số.** Với phân số `a/b`, chia cả tử và mẫu cho `gcd(a,b)` để đưa về dạng tối giản. Tử và mẫu sau rút gọn nguyên tố cùng nhau; đây cũng là điều kiện để biểu diễn phân số tối giản với mẫu dương.

**Kiểm chứng tính chia hết.** Bổ đề Euclid giúp suy luận rằng nếu một thừa số nguyên tố cùng nhau với một hệ số, thì nó phải chia thừa số còn lại. Đây là kỹ thuật thường gặp trong chứng minh thuật toán số học và phân tích tính đúng của các phép biến đổi.

## 11. Quy trình giải bài toán

Khi gặp bài toán về nguyên tố cùng nhau và chia hết, có thể làm theo trình tự:

1. Xác định rõ các số là số nguyên hay số nguyên dương và điều kiện chia hết đang xét.
2. Tính hoặc chứng minh `gcd(a,b)=1`; dùng thuật toán Euclid nếu cần.
3. Nếu cần tìm hệ số Bézout hoặc nghịch đảo mô-đun, dùng Euclid mở rộng.
4. Nếu có dạng `a | bc`, kiểm tra xem `gcd(a,b)=1` hay `gcd(a,c)=1` để áp dụng luật khử đúng thừa số.
5. Nếu nhiều số cùng chia hết một số, chỉ kết luận tích chia hết khi đã chứng minh các thừa số đôi một nguyên tố cùng nhau theo điều kiện phù hợp.
6. Kiểm tra lại kết luận bằng phép chia hoặc đồng dư trên ví dụ cụ thể; ví dụ chỉ dùng để kiểm tra, không thay thế chứng minh tổng quát.

## 12. Những lỗi thường gặp

1. **Đồng nhất hai số nguyên tố cùng nhau với hai số nguyên tố:** `8` và `15` là ví dụ cho thấy hai hợp số vẫn có thể nguyên tố cùng nhau.
2. **Khử ước thiếu điều kiện:** từ `a | bc` không thể tự động suy ra `a | c`; cần `gcd(a,b)=1`.
3. **Ghép các điều kiện chia hết thiếu nguyên tố cùng nhau:** `a|n` và `b|n` chưa đủ để kết luận `ab|n`.
4. **Nhầm chiều kéo theo:** `ab|n` luôn kéo theo `a|n`, `b|n`; chiều ngược cần điều kiện bổ sung.
5. **Dùng Bézout sai hệ số:** phải kiểm tra chính xác `ax + by = gcd(a,b)`; hệ số có thể âm.
6. **Tìm nghịch đảo khi ƯCLN khác 1:** nếu `gcd(a,m) ≠ 1`, không tồn tại nghịch đảo của `a` modulo `m`.
7. **Quên điều kiện mô-đun dương:** cách viết lớp dư và nghịch đảo thường xét `m > 0`.
8. **Dùng phân tích thừa số cho số rất lớn mà không cân nhắc chi phí:** thuật toán Euclid thường là công cụ phù hợp hơn để tính ƯCLN.

## 13. Tự kiểm tra

1. `8` và `15` có nguyên tố cùng nhau không? Có, vì `gcd(8,15)=1`.
2. Nếu `gcd(a,b)=1` và `a|bc`, kết luận nào đúng? `a|c`, theo bổ đề Euclid tổng quát.
3. Nếu `gcd(6,8) ≠ 1`, `6|n` và `8|n` có đủ để suy ra `48|n` không? Không; lấy `n=24` là phản ví dụ.
4. Đồng nhất thức Bézout cho hai số nguyên tố cùng nhau có dạng nào? `ax + by = 1` với `x,y ∈ ℤ`.
5. Khi nào `a` có nghịch đảo modulo `m`? Khi `gcd(a,m)=1` và `m>0`.
6. Vì sao `gcd(a,b)=1` và `gcd(a,c)=1` kéo theo `gcd(a,bc)=1`? Vì không có thừa số nguyên tố nào của `a` xuất hiện trong `b` hoặc `c`.
7. Nếu `a` và `b` nguyên tố cùng nhau, đồng thời cả hai chia hết `n`, kết luận gì? `ab|n`.
8. Hai mô-đun nguyên tố cùng nhau có vai trò gì trong định lý số dư Trung Hoa? Bảo đảm hệ đồng dư có nghiệm duy nhất modulo tích hai mô-đun.

Nguyên tố cùng nhau là điều kiện giúp kiểm soát việc khử và ghép các thừa số trong quan hệ chia hết. Hãy kết hợp ƯCLN, đồng nhất thức Bézout và bổ đề Euclid để suy luận có căn cứ; mỗi khi muốn khử một thừa số hoặc chuyển từ chia hết từng phần sang chia hết tích, hãy kiểm tra điều kiện nguyên tố cùng nhau trước.
