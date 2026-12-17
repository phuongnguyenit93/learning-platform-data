# Sử dụng sàng Eratosthenes, sàng tuyến tính và sàng phân đoạn

## 1. Chọn sàng từ hình dạng của miền cần xử lý

Ba yêu cầu trông gần nhau nhưng có giới hạn rất khác:

1. Liệt kê mọi số nguyên tố không vượt \(5\cdot10^6\).
2. Phân tích nhiều số không vượt \(5\cdot10^6\) thành thừa số nguyên tố.
3. Liệt kê số nguyên tố trong một đoạn dài \(10^6\), nhưng đầu phải có thể tới \(10^{12}\).

Nếu thử chia riêng từng số, nhiều phép chia giống nhau bị lặp lại. Nếu cấp một mảng tới \(10^{12}\), bộ nhớ không khả thi.

Ba loại sàng phù hợp với ba nhu cầu:

- **Sàng Eratosthenes:** đánh dấu hợp số trong toàn miền \([0,N]\), đơn giản và thường phù hợp khi cần danh sách nguyên tố.
- **Sàng tuyến tính:** tính ước nguyên tố nhỏ nhất của mỗi số, bảo đảm mỗi hợp số được sinh đúng một lần.
- **Sàng phân đoạn:** chỉ giữ các số của đoạn đang xét, dùng những số nguyên tố nhỏ để loại hợp số.

Không chọn thuật toán chỉ từ tên “tìm số nguyên tố”. Cần đọc cả giá trị lớn nhất, độ dài miền, số truy vấn, dữ liệu bổ sung cần trả và giới hạn bộ nhớ.

Ví dụ, sàng phân đoạn giúp xử lý một đoạn ngắn gần \(10^{12}\), nhưng vẫn cần các nguyên tố tới \(\sqrt{10^{12}}=10^6\). Đầu mút rất lớn không biến mất khỏi chi phí chỉ vì đoạn ngắn.

## 2. Định nghĩa và các trường hợp biên

Một số nguyên n là số nguyên tố khi:

- \(n\ge2\).
- Các ước dương của n chỉ là 1 và n.

Hợp số là số nguyên lớn hơn 1 nhưng không nguyên tố.

Vì vậy:

- 0 không nguyên tố.
- 1 không nguyên tố.
- 2 là số nguyên tố chẵn duy nhất.
- Các số âm không phải số nguyên tố theo định nghĩa đang dùng.

Các chương trình trong bài nhận miền không âm. Nếu đề cho đoạn có đầu trái âm, phải xử lý phần dưới 2 riêng hoặc chặn miền cần sàng về các số ít nhất 2.

### 2.1. Miền đóng trong bài

Các miền số học dùng hai đầu đóng:

\[
[0,N],\qquad [L,R].
\]

Số phần tử trong đoạn là:

\[
W=R-L+1.
\]

Đây không phải quy ước nửa mở. Mảng cho \([0,N]\) cần N+1 phần tử; mảng cho \([L,R]\) cần W phần tử.

Trong sàng phân đoạn:

\[
\boxed{\text{chỉ số của số }x\text{ là }x-L}.
\]

Số R được lưu tại chỉ số W-1. Không dùng chính giá trị x làm chỉ số của mảng độ dài W.

### 2.2. Một số nhỏ vẫn cần định nghĩa đúng

| Miền | Danh sách nguyên tố |
|---|---|
| [0,0] | Rỗng |
| [0,1] | Rỗng |
| [0,2] | 2 |
| [1,3] | 2,3 |
| [2,2] | 2 |
| [4,4] | Rỗng |

Đặt mọi ô ban đầu là true chỉ là một bước khởi tạo. Cần sửa 0 và 1 trước khi đọc kết quả, đồng thời không truy cập ô 1 nếu mảng chỉ có một phần tử.

## 3. Tính chất ước nhỏ là nền của mọi phép sàng

Nếu n là hợp số, tồn tại một ước nguyên tố p sao cho:

\[
p\le\sqrt n.
\]

Chứng minh: viết n=ab với \(1<a\le b\). Khi đó \(a^2\le n\), nên \(a\le\sqrt n\). Một ước nguyên tố của a cũng không vượt \(\sqrt n\).

Suy ra:

> Nếu một số n≥2 không chia hết cho nguyên tố nào không vượt \(\sqrt n\), n là nguyên tố.

Sàng thay việc kiểm từng n bằng việc đi theo từng p và loại đồng thời nhiều bội của p.

### 3.1. Vì sao chỉ cần xét nguyên tố làm cơ sở?

Nếu p đã là hợp số, mọi bội của p cũng chia hết cho một ước nguyên tố nhỏ hơn của p. Chúng đã nằm trong những dãy bội cần loại của các nguyên tố nhỏ.

Sàng Eratosthenes chỉ mở vòng đánh dấu khi p chưa bị loại. Sàng phân đoạn cũng dùng danh sách nguyên tố cơ sở, không thử mọi số tới căn.

### 3.2. Chặn căn bằng phép chia

Điều kiện:

\[
p^2\le N
\]

có thể viết:

~~~cpp
p <= N / p
~~~

khi p dương. Cách này tránh việc tính p*p trong một kiểu quá nhỏ.

Nếu muốn dùng p*p, phải nâng kiểu trước phép nhân:

~~~cpp
1LL * p * p <= N
~~~

Gán một tích int đã tràn sang long long không sửa được kết quả. Phép so căn là một phần của thuật toán, nhưng kiểu số của phép so cũng là một phần của tính đúng.

## 4. Sàng Eratosthenes

Tạo mảng isPrime[0..N], ban đầu true, rồi:

1. Đặt 0 và 1 thành false nếu các chỉ số đó tồn tại.
2. Với p từ 2 tới \(\sqrt N\):
   - Nếu isPrime[p] là true, p là nguyên tố.
   - Đánh dấu các bội p², p²+p, p²+2p, ... không vượt N là false.
3. Những số ít nhất 2 còn true là các nguyên tố.

### 4.1. Vì sao bắt đầu từ p²?

Các bội:

\[
2p,3p,\ldots,(p-1)p
\]

đều có một thừa số nhỏ hơn p. Thừa số đó có một ước nguyên tố nhỏ hơn p, nên bội tương ứng đã được loại trước.

Bắt đầu ở 2p vẫn cho kết quả đúng, nhưng làm thêm việc.

Bắt đầu ở p là sai: nó loại chính số nguyên tố đang dùng làm cơ sở.

### 4.2. Ví dụ tới 30

Ban đầu ứng viên là các số 2 đến 30.

- p=2: loại 4,6,8,...,30.
- p=3: loại 9,12,15,...,30; một số đã bị loại bởi 2, không gây vấn đề.
- p=4: đã bị loại, bỏ qua.
- p=5: loại 25,30.
- p=6 không cần xét vì \(6^2>30\).

Kết quả:

~~~text
2 3 5 7 11 13 17 19 23 29
~~~

Một hợp số có thể được đánh dấu nhiều lần. Eratosthenes không cần tính “mỗi hợp số một lần” để đạt cận tốt.

### 4.3. Hàm trả danh sách nguyên tố

~~~cpp
#include <vector>

std::vector<int> eratosthenes(int limit) {
    std::vector<unsigned char> isPrime(limit + 1, 1);

    isPrime[0] = 0;

    if (limit >= 1) {
        isPrime[1] = 0;
    }

    for (int p = 2; p <= limit / p; ++p) {
        if (!isPrime[p]) {
            continue;
        }

        for (
            long long multiple = 1LL * p * p;
            multiple <= limit;
            multiple += p
        ) {
            isPrime[static_cast<int>(multiple)] = 0;
        }
    }

    std::vector<int> primes;

    for (int value = 2; value <= limit; ++value) {
        if (isPrime[value]) {
            primes.push_back(value);
        }
    }

    return primes;
}
~~~

Hợp đồng của hàm:

- limit≥0.
- limit+1 và kích thước mảng vừa miền kiểu/giới hạn bộ nhớ.
- Các số nguyên tố trả về vừa int.

Phần chương trình đầy đủ dùng limit≤5 000 000, nên các phép toán này hợp lệ.

isPrime[0] luôn tồn tại vì mảng có ít nhất một ô, kể cả limit=0. Ô 1 được xử lý có điều kiện.

### 4.4. Chứng minh đúng

Khi gặp p còn true, nếu p là hợp số thì nó có một ước nguyên tố q<p. Vòng của q đã loại p, mâu thuẫn. Vì vậy p còn true là nguyên tố.

Mọi số bị loại là bội của p và ít nhất p², nên là hợp số; không số nguyên tố nào bị loại.

Mọi hợp số x≤N có một ước nguyên tố q≤√x≤√N. Khi xử lý q, x nằm trong các bội từ q² trở đi, vì có thể chọn q là ước nguyên tố nhỏ nhất và x/q≥q. Do đó x được loại.

Kết hợp hai chiều, những số ít nhất 2 còn true chính xác là các nguyên tố.


## 5. Thời gian và bộ nhớ của Eratosthenes

### 5.1. Đếm tổng các lần đánh dấu

Với mỗi nguyên tố p≤√N, số bội được xét có cận O(N/p). Tổng công việc đánh dấu bị chặn bởi:

\[
O\left(
N\sum_{p\le\sqrt N,\ p\text{ nguyên tố}}\frac1p
\right).
\]

Tổng nghịch đảo các nguyên tố tăng như \(\log\log N\). Tính cả khởi tạo mảng và đọc kết quả:

\[
\boxed{O(N\log\log N)}
\]

là cận thường dùng cho N đủ lớn, và có chi phí hằng số cho các miền rất nhỏ.

Không lấy tổng trên mọi số nguyên rồi công bố \(O(N\log N)\) như cận đặc trưng của phiên bản chỉ đánh dấu từ các p nguyên tố. Cận đó là một cận thô hơn, chưa dùng hết cấu trúc của sàng.

### 5.2. Dữ liệu cần giữ phụ thuộc truy vấn

Nếu chỉ cần liệt kê nguyên tố, mảng cờ và danh sách kết quả đủ.

Nếu cần nhiều truy vấn “x có nguyên tố không?” với x≤N, nên giữ mảng cờ để trả O(1), thay vì bỏ cờ rồi tìm kiếm danh sách mỗi lần.

Nếu cần số nguyên tố trong nhiều đoạn thuộc [0,N], có thể xây:

\[
C[0]=0,
\]

\[
C[i]=C[i-1]+[i\text{ nguyên tố}]
\quad(i\ge1).
\]

Khi đó số nguyên tố trong [L,R], với L≥1, là:

\[
C[R]-C[L-1].
\]

Nếu L=0, lấy C[R] theo định nghĩa 0 không nguyên tố, tránh truy cập chỉ số -1.

Mảng đếm tiền tố thêm O(N) thời gian và bộ nhớ; nó không có sẵn chỉ vì đã sàng xong.

### 5.3. Một byte, một bit hay một số nguyên cho mỗi ô?

Hàm ở mục 4 dùng unsigned char, mỗi ô là một byte trong bối cảnh môi trường byte 8 bit thông thường. Cách này dễ đọc/ghi và ước lượng bộ nhớ.

Có thể dùng một cấu trúc bit để tiết kiệm cờ, nhưng cần hiểu giao diện của cấu trúc đã chọn. Chẳng hạn vector<bool> là một chuyên biệt của vector, không có cùng mô hình tham chiếu như vector<char>.

Một mảng int cho cờ 0/1 thường tốn bộ nhớ hơn cần thiết nếu không lưu thêm thông tin.

Với N=5 000 000:

- N+1 cờ một byte cần khoảng 5 triệu byte.
- Nếu mỗi số int chiếm 4 byte, mảng ước nhỏ nhất cùng độ dài cần khoảng 20 triệu byte.
- Danh sách nguyên tố là một phần bộ nhớ bổ sung.

Không chỉ ghi O(N) rồi bỏ qua hệ số khi giới hạn bộ nhớ chặt.

### 5.4. Chỉ lưu số lẻ

Sau khi xử lý 2, chỉ những số lẻ từ 3 trở đi có thể là nguyên tố.

Một phiên bản lưu số lẻ:

- Ánh xạ số lẻ sang chỉ số riêng.
- Duyệt p lẻ.
- Đánh dấu từ p² với bước 2p, vì các bội chẵn đã không được lưu.

Cách này giảm số ô và các lần đánh dấu, nhưng thêm quy tắc ánh xạ. Nếu thay cách lưu, cần kiểm lại số 2 và các đầu mút chẵn/lẻ.

Bản đầy đủ trong bài giữ mọi số để làm rõ tính đúng. Chỉ tối ưu cách lưu sau khi đã xác định bộ nhớ hoặc thời gian cần giảm.

## 6. Sàng tuyến tính và ước nguyên tố nhỏ nhất

Đặt:

\[
lp[x]=\text{ước nguyên tố nhỏ nhất của }x
\quad(x\ge2).
\]

Ví dụ:

\[
lp[12]=2,\qquad lp[15]=3,\qquad lp[17]=17.
\]

Một số x≥2 là nguyên tố khi và chỉ khi lp[x]=x.

Sàng tuyến tính duyệt i tăng dần, duy trì danh sách primes đã biết.

Với mỗi i:

1. Nếu lp[i]=0, i chưa được sinh như hợp số, nên i là nguyên tố:
   - Gán lp[i]=i.
   - Thêm i vào primes.
2. Với các nguyên tố p tăng dần thỏa:

\[
p\le lp[i]
\]

và:

\[
ip\le N,
\]

gán:

\[
lp[ip]=p.
\]

Điều kiện \(p\le lp[i]\) là phần quyết định tính tuyến tính.

### 6.1. Mã sàng tuyến tính

~~~cpp
struct LinearSieveResult {
    std::vector<int> primes;
    std::vector<int> leastPrime;
};

LinearSieveResult linearSieve(int limit) {
    LinearSieveResult result;
    result.leastPrime.assign(limit + 1, 0);

    for (int value = 2; value <= limit; ++value) {
        if (result.leastPrime[value] == 0) {
            result.leastPrime[value] = value;
            result.primes.push_back(value);
        }

        for (int prime : result.primes) {
            if (
                prime > result.leastPrime[value]
                || prime > limit / value
            ) {
                break;
            }

            result.leastPrime[value * prime] = prime;
        }
    }

    return result;
}
~~~

Nhánh prime > limit/value được kiểm **trước** value*prime. Khi phép nhân được thực hiện:

\[
value\cdot prime\le limit,
\]

nên tích vừa kiểu int với limit trong hợp đồng của chương trình.

Không viết điều kiện value*prime > limit bằng int rồi hy vọng nhánh break ngăn tràn; phép nhân trong chính điều kiện đã có thể vượt miền.

Giá trị leastPrime[0] và leastPrime[1] giữ bằng 0, không được dùng như một ước thật.

### 6.2. Ví dụ các cặp sinh hợp số tới 12

| i | Các p được dùng | Các hợp số được sinh |
|---:|---|---|
| 2 | 2 | 4 |
| 3 | 2,3 | 6,9 |
| 4 | 2 | 8 |
| 5 | 2 | 10 |
| 6 | 2 | 12 |

Ở i=4, lp[4]=2 nên chỉ dùng p=2, không dùng p=3 để sinh 12.

12 được sinh tại:

\[
i=6,\quad p=2.
\]

Nếu cho cả i=4,p=3, 12 bị sinh thêm lần nữa và lp[12] có thể bị ghi sai thành 3 nếu không có một quy tắc bảo vệ khác.

Điều kiện dừng không chỉ là một mẹo giảm vòng lặp; nó bảo đảm p thật sự là ước nhỏ nhất của ip.

## 7. Vì sao mỗi hợp số được sinh đúng một lần?

### 7.1. Mỗi cặp được dùng ghi đúng ước nhỏ nhất

Nếu p≤lp[i], không ước nguyên tố nào của i nhỏ hơn p. Trong tích:

\[
x=ip,
\]

p là một thừa số nguyên tố, còn các ước nguyên tố của i đều không nhỏ hơn p.

Vì vậy:

\[
lp[x]=p.
\]

### 7.2. Mọi hợp số đều có một cặp hợp lệ

Lấy hợp số x≤N, đặt:

\[
p=lp[x],\qquad i=x/p.
\]

Vì x hợp số, i≥2 và i<x.

Nếu i có một ước nguyên tố q<p, q cũng chia x, trái với p là ước nhỏ nhất của x. Do đó:

\[
p\le lp[i].
\]

Khi duyệt tới i, p đã nằm trong danh sách nguyên tố: i≥p vì mọi thừa số của x đều ít nhất p, nên \(x\ge p^2\).

Vì ip=x≤N, vòng trong sẽ sinh x.

### 7.3. Không có một cặp khác cũng sinh x

Mọi cặp được dùng sinh x phải có p là ước nguyên tố nhỏ nhất của x theo mục 7.1.

p đã xác định duy nhất, nên:

\[
i=x/p
\]

cũng xác định duy nhất.

Mỗi hợp số được gán lp đúng một lần.

### 7.4. Cận O(N) gồm cả các lần kiểm tra dừng

Các lần chạy thân vòng trong tương ứng một-một với các hợp số không vượt N, nên tổng là O(N).

Mỗi giá trị i có thêm nhiều nhất một lần kiểm tra dẫn tới break; hoặc kết thúc danh sách sau các lần sinh hợp lệ. Tổng phần điều khiển vẫn O(N), ngoài khởi tạo và quét ngoài cũng O(N).

Vì vậy:

\[
\boxed{\text{thời gian}=O(N)}
\]

và:

\[
\boxed{\text{bộ nhớ}=O(N)}
\]

với bảng số nguyên lp và danh sách primes.

Tuyến tính về số bước không có nghĩa luôn nhanh hơn Eratosthenes ở mọi dữ liệu. Sàng tuyến tính ghi số nguyên và duy trì điều kiện vòng trong; Eratosthenes có vòng đánh dấu đơn giản, có thể dùng cờ gọn. Chọn từ dữ liệu cần có, rồi kiểm tra thời gian theo giới hạn thật.

## 8. Dùng lp để phân tích thừa số

Khi 1≤x≤N, lấy p=lp[x] rồi chia x cho p tới khi không còn chia hết. Lặp lại với phần còn lại.

~~~cpp
#include <utility>

std::vector<std::pair<int, int>> factorize(
    int value,
    const std::vector<int>& leastPrime
) {
    std::vector<std::pair<int, int>> factors;

    while (value > 1) {
        int prime = leastPrime[value];
        int exponent = 0;

        do {
            value /= prime;
            ++exponent;
        } while (value > 1 && value % prime == 0);

        factors.push_back({prime, exponent});
    }

    return factors;
}
~~~

Hợp đồng: bảng lp đã được xây đúng và value ban đầu thuộc [1,N].

Ví dụ:

\[
84=2^2\cdot3\cdot7.
\]

Kết quả là các cặp:

~~~text
(2,2), (3,1), (7,1)
~~~

Với x=1, không có thừa số nguyên tố, hàm trả danh sách rỗng.

Không gọi phân tích thừa số nguyên tố của 0 bằng vòng chia này. Không có một phân tích hữu hạn kiểu tích các nguyên tố cho 0, và lp[0]=0 không phải số chia hợp lệ.

### 8.1. Chi phí truy vấn

Mỗi lần chia làm x giảm ít nhất một nửa. Tổng số lần chia có cận:

\[
O(\log x).
\]

Số cặp thừa số khác nhau có thể nhỏ hơn nhiều, nhưng số lần chia vẫn tính cả số mũ.

Sau tiền xử lý, nhiều truy vấn phân tích số trong [1,N] trở nên thuận tiện. Không cần thử lần lượt mọi ước tới căn cho từng truy vấn.

### 8.2. Những đại lượng lấy từ phân tích

Nếu:

\[
x=\prod_jp_j^{e_j},
\]

thì:

- Số ước dương:

\[
\tau(x)=\prod_j(e_j+1).
\]

- Số lượng thừa số nguyên tố phân biệt là số cặp.
- Tổng số thừa số nguyên tố có lặp là \(\sum_j e_j\).
- Euler phi:

\[
\varphi(x)=x\prod_{p\mid x}\left(1-\frac1p\right).
\]

Khi tính phi bằng số nguyên, có thể lần lượt:

~~~text
answer = answer / p * (p - 1)
~~~

với mỗi p phân biệt. Phép chia này là chia hết ở bước phù hợp, không cần số thực.

Nếu cần các hàm số học cho **mọi** số tới N, còn có thể gắn công thức cập nhật vào từng cặp sinh của sàng tuyến tính.

### 8.3. Ví dụ mở rộng tính phi và Möbius

Đặt phi[1]=1, mu[1]=1.

Với nguyên tố p:

\[
\varphi(p)=p-1,\qquad \mu(p)=-1.
\]

Với một cặp hợp lệ sinh x=i·p:

- Nếu p=lp[i], tức p đã chia i:

\[
\varphi(ip)=p\varphi(i),\qquad \mu(ip)=0.
\]

- Nếu p<lp[i], tức p chưa chia i:

\[
\varphi(ip)=(p-1)\varphi(i),\qquad \mu(ip)=-\mu(i).
\]

Việc mỗi hợp số có đúng một cặp sinh cho phép gán các trường này mà không cộng trùng.

Đây là dữ liệu bổ sung, cần mảng và kiểu số riêng. Nếu đề chỉ cần danh sách nguyên tố, không bắt buộc lưu phi, mu và lp cùng lúc.


## 9. Sàng phân đoạn: chỉ lưu phần miền đang hỏi

Cần nguyên tố trong [L,R], nhưng R quá lớn để giữ cờ từ 0 tới R.

Tạo mảng dài:

\[
W=R-L+1.
\]

Ô k biểu diễn số:

\[
L+k.
\]

Dùng một sàng nhỏ để có mọi nguyên tố:

\[
p\le\lfloor\sqrt R\rfloor.
\]

Với từng p, loại các bội của p nằm trong [L,R]. Sau đó loại 0,1 nếu xuất hiện trong đoạn. Những ô còn lại là nguyên tố.

### 9.1. Vì sao nguyên tố tới căn R là đủ?

Mọi hợp số x trong đoạn có ước nguyên tố p≤√x≤√R.

Do đó có một p cơ sở loại x. Không cần các nguyên tố lớn hơn √R để phát hiện hợp số của đoạn.

Nhưng phải có **đủ tất cả** các nguyên tố tới căn R. Một danh sách chỉ tới căn của độ dài W có thể thiếu ước cần thiết.

Ví dụ đoạn [49,49] có W=1, nhưng vẫn cần p=7 để loại 49. Căn W không mô tả độ lớn của các số trong đoạn.

### 9.2. Bội đầu tiên cần loại

Bội đầu của p không nhỏ hơn L là:

\[
\left\lceil\frac Lp\right\rceil p.
\]

Tuy nhiên, nếu p nằm trong đoạn, không được loại chính p.

Dùng:

\[
\boxed{
start=
\max\left(
p^2,\
\left\lceil\frac Lp\right\rceil p
\right)
}.
\]

Từ start, tăng mỗi lần p cho tới R.

Các bội của p nhỏ hơn p² có một ước nguyên tố nhỏ hơn p và đã thuộc trách nhiệm của nguyên tố đó. Việc bắt đầu từ p² giữ nguyên cơ chế của Eratosthenes và tránh loại p.

### 9.3. Tính ceil cho L không âm

Với L≥0, p>0:

\[
\left\lceil\frac Lp\right\rceil
=
\left\lfloor\frac Lp\right\rfloor+[L\bmod p\ne0].
\]

Trong C++:

~~~cpp
long long multiplier = left / prime;

if (left % prime != 0) {
    ++multiplier;
}

long long firstMultiple = multiplier * prime;
~~~

Công thức quen thuộc:

~~~cpp
(left + prime - 1) / prime
~~~

cũng đúng về toán học trên miền không âm, nhưng phép cộng có thể tràn khi left gần giới hạn kiểu. Chia rồi cộng cờ tránh bước cộng left+prime-1.

Tích multiplier*prime vẫn cần được kiểm miền. Theo hợp đồng R≤\(10^{12}\) của chương trình chính, nó không vượt L+p và vừa long long.

Nếu mở rộng tới đầu mút sát LLONG_MAX, chỉ đổi công thức ceil chưa đủ: cần tránh cả bội đầu vượt miền và bước multiple+=prime vượt kiểu sau lần đánh dấu cuối.

### 9.4. Ví dụ đoạn [22,42]

Căn của 42 là 6, nên dùng các nguyên tố cơ sở 2,3,5.

| p | p² | Bội đầu không nhỏ hơn 22 | start |
|---:|---:|---:|---:|
| 2 | 4 | 22 | 22 |
| 3 | 9 | 24 | 24 |
| 5 | 25 | 25 | 25 |

Đánh dấu:

- p=2: 22,24,26,...,42.
- p=3: 24,27,30,33,36,39,42.
- p=5: 25,30,35,40.

Kết quả:

~~~text
23 29 31 37 41
~~~

Ví dụ x=35 được lưu ở chỉ số:

\[
35-22=13.
\]

Không cấp một mảng 43 ô chỉ để truy vấn này, và càng không cần mảng tới một R rất lớn nếu W vẫn nhỏ.

### 9.5. Đoạn chứa 0 và 1

Đánh dấu bội từ p² không loại 0 hoặc 1.

Vì vậy cần xử lý riêng các số trong đoạn nhỏ hơn 2. Với miền không âm, chỉ có thể là 0 và 1.

Không đặt cờ ở chỉ số 0 và 1 một cách vô điều kiện trong mảng phân đoạn:

- Chỉ số 0 biểu diễn L, chưa chắc là số 0.
- Chỉ số 1 biểu diễn L+1, chưa chắc là số 1.
- Đoạn có W=1 không có ô chỉ số 1.

Đặt theo giá trị thật và ánh xạ x-L.

## 10. Tính căn nguyên mà không phụ thuộc làm tròn

Nguyên tố cơ sở cần tới:

\[
B=\lfloor\sqrt R\rfloor.
\]

Nếu dùng sqrt số thực, một giá trị sát bình phương có thể cần bước sửa để bảo đảm căn nguyên chính xác. Bỏ sót đúng một nguyên tố ở đầu trên có thể làm một bình phương nguyên tố bị nhận nhầm.

Một cách đơn giản là tìm kiếm nhị phân bằng phép chia:

~~~cpp
long long integerSquareRoot(long long value) {
    long long low = 0;
    long long high = value;
    long long answer = 0;

    while (low <= high) {
        long long middle = low + (high - low) / 2;

        if (middle == 0 || middle <= value / middle) {
            answer = middle;
            low = middle + 1;
        } else {
            high = middle - 1;
        }
    }

    return answer;
}
~~~

Hợp đồng: value≥0.

Điều kiện middle==0 được xét trước phép chia, tránh chia cho 0.

Khi middle>0, kiểm middle≤value/middle tương đương middle²≤value mà không cần tính bình phương có thể tràn.

Bước low=middle+1 chỉ xảy ra với một middle có bình phương không vượt value; trên miền long long không âm, giá trị như vậy không ở sát giới hạn long long, nên phép tăng vẫn hợp lệ.

Thời gian O(log(value+1)) với các trường hợp rất nhỏ xử lý trong hằng số. Trong chương trình R≤\(10^{12}\), chi phí vài chục phép chia là nhỏ so với việc sàng các nguyên tố cơ sở.

### 10.1. Ca phải thử

Kiểm:

\[
0,\ 1,\ 2,\ 3,\ 4,
\]

và với một k hợp lệ:

\[
k^2-1,\quad k^2,\quad k^2+1.
\]

Kết quả lần lượt quanh bình phương là k-1,k,k, với k≥2.

Khi tạo các ca này, chính phép tính k² trong bộ kiểm cũng phải dùng kiểu đủ lớn. Không tạo một đầu vào sai do tràn rồi dùng nó để đánh giá hàm căn.

## 11. Chi phí thật của sàng phân đoạn

Đặt:

\[
B=\lfloor\sqrt R\rfloor,
\]

và \(\pi(B)\) là số nguyên tố không vượt B.

### 11.1. Tạo nguyên tố cơ sở

Eratosthenes tới B mất:

\[
O(B\log\log B)
\]

theo cận thông thường cho B đủ lớn, cộng khởi tạo tuyến tính.

Nếu nhiều truy vấn dùng chung cận trên, có thể tạo một danh sách tới căn của R lớn nhất rồi tái sử dụng. Với một đoạn riêng, chỉ duyệt các p có p²≤R.

Không công bố toàn bộ chi phí chỉ theo W rồi bỏ bước tạo danh sách này.

### 11.2. Đánh dấu một đoạn

Với mỗi p, có nhiều nhất:

\[
W/p+1
\]

bội trong đoạn. Số +1 phản ánh việc một đoạn ngắn có thể chứa một bội dù W<p.

Cộng trên các nguyên tố cơ sở:

\[
O\left(
\pi(B)+W\sum_{p\le B}\frac1p
\right).
\]

Cộng cả khởi tạo và quét W ô:

\[
\boxed{
O\left(
W+\pi(B)+W\sum_{p\le B}\frac1p
\right)
}.
\]

Với B đủ lớn, có thể viết:

\[
O(W(1+\log\log B)+\pi(B)).
\]

Phần \(\pi(B)\) đáng chú ý khi W rất nhỏ: vẫn phải xét nhiều nguyên tố cơ sở để xác định bội đầu và biết có bội nào trong đoạn không.

### 11.3. Bộ nhớ

Nếu lưu cả cơ sở và đoạn:

\[
O(B+W)
\]

bộ nhớ, cùng danh sách nguyên tố kết quả nếu trả danh sách.

Hàm trả mọi số nguyên tố trong đoạn cần thêm dung lượng theo số kết quả. Một danh sách kiểu long long có hệ số byte khác mảng cờ một byte.

Nếu chỉ cần đếm, không cần giữ danh sách kết quả. Nếu chỉ in từng số theo thứ tự, có thể xử lý khi quét cờ sau đánh dấu.

### 11.4. Đầu mút lớn vẫn có giới hạn

Với R≤\(10^{12}\), B≤\(10^6\), danh sách cơ sở khá nhỏ.

Với R gần \(10^{18}\), B gần \(10^9\). Chỉ riêng việc tạo và giữ dữ liệu cơ sở có thể vượt giới hạn của một bài cụ thể.

Đoạn ngắn không làm chi phí căn R tự biến mất. Nếu chỉ có vài số rất lớn, có thể cần một phương pháp kiểm tra nguyên tố cho từng số thay vì sàng cơ sở tới căn, với điều kiện đúng và kiểu số phù hợp.

Bài này không mở rộng giao diện sàng phân đoạn tới mọi R 64 bit; chương trình nêu một cận cụ thể để mọi bước có chi phí và số học kiểm soát được.

### 11.5. Chia một miền dài thành nhiều khối

Nếu cần sàng [2,R] mà không giữ R ô, có thể:

1. Tạo nguyên tố cơ sở tới √R một lần.
2. Chia miền thành các khối liên tiếp.
3. Sàng từng khối.
4. Đếm, xuất hoặc tích lũy thống kê, rồi tái sử dụng mảng khối.

Bộ nhớ cờ theo kích thước khối, nhưng:

- Tổng số phần tử phải xử lý vẫn theo độ dài toàn miền.
- Mỗi khối có chi phí duyệt nguyên tố cơ sở.
- Nếu cần các cặp nguyên tố liên tiếp qua ranh giới khối, phải giữ số nguyên tố cuối của khối trước.
- Phép cập nhật đầu/cuối khối cũng cần tránh tràn khi ở sát giới hạn kiểu.

Sàng phân đoạn đổi cách dùng bộ nhớ; nó không làm việc liệt kê mọi nguyên tố tới một R cực lớn trở thành một công việc chỉ phụ thuộc √R.


## 12. Chương trình C++17 hoàn chỉnh cho ba kiểu sàng

### 12.1. Đề bài minh họa

Đọc Q truy vấn, mỗi truy vấn thuộc một loại:

~~~text
ERAT N
LINEAR N
SEG L R
~~~

Ý nghĩa:

- ERAT: liệt kê nguyên tố trong [0,N] bằng Eratosthenes.
- LINEAR: xây ước nguyên tố nhỏ nhất bằng sàng tuyến tính và liệt kê các nguyên tố trong [0,N].
- SEG: liệt kê nguyên tố trong [L,R] bằng sàng phân đoạn.

Giới hạn:

\[
0\le Q\le3.
\]

Với ERAT và LINEAR:

\[
0\le N\le5\,000\,000.
\]

Với SEG:

\[
0\le L\le R\le10^{12},
\]

\[
R-L+1\le1\,000\,000.
\]

Mỗi truy vấn in hai dòng:

1. Số nguyên tố tìm được.
2. Danh sách nguyên tố tăng dần, cách nhau bằng một dấu cách. Nếu không có, dòng thứ hai rỗng.

LINEAR có cùng đầu ra danh sách với ERAT; bảng leastPrime được giữ trong kết quả hàm để dùng cho các truy vấn phân tích thừa số nếu một đề khác cần nó.

### 12.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <string>
#include <vector>

using namespace std;

vector<int> eratosthenes(int limit) {
    assert(0 <= limit && limit <= 5'000'000);

    vector<unsigned char> isPrime(limit + 1, 1);
    isPrime[0] = 0;

    if (limit >= 1) {
        isPrime[1] = 0;
    }

    for (int prime = 2; prime <= limit / prime; ++prime) {
        if (!isPrime[prime]) {
            continue;
        }

        for (
            long long multiple = 1LL * prime * prime;
            multiple <= limit;
            multiple += prime
        ) {
            isPrime[static_cast<int>(multiple)] = 0;
        }
    }

    vector<int> primes;

    for (int value = 2; value <= limit; ++value) {
        if (isPrime[value]) {
            primes.push_back(value);
        }
    }

    return primes;
}

struct LinearSieveResult {
    vector<int> primes;
    vector<int> leastPrime;
};

LinearSieveResult linearSieve(int limit) {
    assert(0 <= limit && limit <= 5'000'000);

    LinearSieveResult result;
    result.leastPrime.assign(limit + 1, 0);

    for (int value = 2; value <= limit; ++value) {
        if (result.leastPrime[value] == 0) {
            result.leastPrime[value] = value;
            result.primes.push_back(value);
        }

        for (int prime : result.primes) {
            if (
                prime > result.leastPrime[value]
                || prime > limit / value
            ) {
                break;
            }

            result.leastPrime[value * prime] = prime;
        }
    }

    return result;
}

long long integerSquareRoot(long long value) {
    assert(value >= 0);

    long long low = 0;
    long long high = value;
    long long answer = 0;

    while (low <= high) {
        long long middle = low + (high - low) / 2;

        if (middle == 0 || middle <= value / middle) {
            answer = middle;
            low = middle + 1;
        } else {
            high = middle - 1;
        }
    }

    return answer;
}

vector<long long> segmentedSieve(long long left, long long right) {
    assert(0 <= left && left <= right);
    assert(right <= 1'000'000'000'000LL);
    assert(right - left + 1 <= 1'000'000);

    int root = static_cast<int>(integerSquareRoot(right));
    vector<int> basePrimes = eratosthenes(root);

    size_t width = static_cast<size_t>(right - left + 1);
    vector<unsigned char> isPrime(width, 1);

    for (int prime : basePrimes) {
        long long multiplier = left / prime;

        if (left % prime != 0) {
            ++multiplier;
        }

        long long firstMultiple = multiplier * prime;
        long long square = 1LL * prime * prime;
        long long start = max(square, firstMultiple);

        for (
            long long multiple = start;
            multiple <= right;
            multiple += prime
        ) {
            size_t index = static_cast<size_t>(multiple - left);
            isPrime[index] = 0;
        }
    }

    for (
        long long value = left;
        value <= right && value < 2;
        ++value
    ) {
        isPrime[static_cast<size_t>(value - left)] = 0;
    }

    vector<long long> primes;

    for (size_t index = 0; index < width; ++index) {
        if (isPrime[index]) {
            primes.push_back(left + static_cast<long long>(index));
        }
    }

    return primes;
}

template <typename Integer>
void printPrimes(const vector<Integer>& primes) {
    cout << primes.size() << '\n';

    for (size_t index = 0; index < primes.size(); ++index) {
        if (index > 0) {
            cout << ' ';
        }

        cout << primes[index];
    }

    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;

    if (!(cin >> queryCount)) {
        return 0;
    }

    for (int query = 0; query < queryCount; ++query) {
        string operation;
        cin >> operation;

        if (operation == "ERAT") {
            int limit;
            cin >> limit;

            vector<int> primes = eratosthenes(limit);
            printPrimes(primes);
        } else if (operation == "LINEAR") {
            int limit;
            cin >> limit;

            LinearSieveResult result = linearSieve(limit);
            printPrimes(result.primes);
        } else if (operation == "SEG") {
            long long left, right;
            cin >> left >> right;

            vector<long long> primes = segmentedSieve(left, right);
            printPrimes(primes);
        }
    }

    return 0;
}
~~~

### 12.3. Ví dụ đầu vào

~~~text
3
ERAT 20
LINEAR 10
SEG 47 53
~~~

Đầu ra:

~~~text
8
2 3 5 7 11 13 17 19
4
2 3 5 7
2
47 53
~~~

49=7² phải bị loại trong truy vấn cuối. Nếu danh sách cơ sở thiếu 7 hoặc điều kiện căn dùng dấu nhỏ hơn thay vì nhỏ hơn hoặc bằng, ca này có thể nhận nhầm 49.

### 12.4. Ví dụ các đoạn một phần tử và miền nhỏ

Đầu vào:

~~~text
3
SEG 0 1
SEG 2 2
SEG 49 49
~~~

Đầu ra có các dòng rỗng cho hai danh sách không có phần tử:

~~~text
0

1
2
0

~~~

- 0 và 1 không nguyên tố.
- 2 không bị loại bởi chính nó.
- 49 bị 7 loại dù độ dài đoạn chỉ bằng 1.

### 12.5. Các miền số trong chương trình

Với ERAT/LINEAR, các giá trị trong danh sách vừa int theo cận N.

Với SEG:

- Số trong đoạn có thể lớn hơn int, nên dùng long long.
- Căn R không vượt một triệu, nên danh sách nguyên tố cơ sở vẫn dùng int.
- Độ dài đoạn vừa size_t trong môi trường của chương trình.
- Chỉ số multiple-left nằm trong [0,W-1] khi thân vòng đánh dấu chạy.
- p² được nâng kiểu trước khi nhân.
- Bội đầu và lần tăng sau bội cuối không vượt cỡ \(10^{12}+10^6\), vừa long long.

Các assert biểu diễn điều kiện hàm trong kiểm tra cục bộ. Đầu vào đã được giả sử hợp lệ; assert không tạo một kết quả toán học cho đầu vào ngoài miền.

### 12.6. Vòng đời bộ nhớ

Các biến kết quả nằm trong nhánh của từng truy vấn và được giải phóng khi rời nhánh. Chương trình không giữ mọi danh sách của mọi truy vấn cùng lúc.

Trong Eratosthenes, mảng cờ tạm được hủy khi hàm trả; danh sách primes còn để in.

Trong LINEAR, cả leastPrime và primes tồn tại tới khi in xong. Nếu cần dùng lp sau đó, phải giữ đối tượng result đủ lâu.

Trong SEG, mảng cơ sở, cờ đoạn và danh sách kết quả có thể cùng tồn tại trong hàm. Cận bộ nhớ phải tính theo giai đoạn đó, không chỉ theo vector cuối cùng được trả.

### 12.7. Không chạy lại sàng khi chỉ cần đọc nhiều kết quả cùng miền

Giao diện ba lệnh nhằm minh họa ba cách độc lập. Một bài thật có nhiều truy vấn cùng cận nên tổ chức lại:

- Nhiều lần kiểm nguyên tố ≤N: sàng một lần, giữ cờ.
- Nhiều lần phân tích số ≤N: sàng lp một lần.
- Nhiều đoạn có cùng cận R tối đa: tạo basePrimes một lần.
- Nhiều truy vấn đếm trong [0,N]: giữ thêm đếm tiền tố.

Không gọi lại một tiền xử lý O(N) cho từng truy vấn chỉ vì hàm đã được đóng gói tiện dùng. Tính tổng chi phí của cả tập truy vấn trước khi chọn cấu trúc.


## 13. Kết hợp sàng với nhiều truy vấn

### 13.1. Kiểm tra nguyên tố và đếm trong đoạn

Nếu có Q truy vấn trên [0,N]:

1. Sàng một lần.
2. Tạo prefixCount nếu cần đếm.
3. Trả:
   - isPrime[x] trong O(1).
   - Số nguyên tố [L,R] trong O(1) sau prefixCount.
   - Danh sách trong thời gian theo số phần tử kết quả.

Không xây một sàng tới N cho từng [L,R]. Một tiền xử lý chung thường rẻ hơn nhiều khi Q lớn.

### 13.2. Phân tích hàng loạt

Với nhiều x≤N:

- Sàng Eratosthenes chỉ cho biết x nguyên tố.
- Sàng tuyến tính với lp cho phép lấy thừa số đầu ngay.
- Mỗi truy vấn factorize mất O(log x) lần chia.

Nếu cần phi, số ước hoặc Möbius cho mọi số, có thể lưu thêm trường trong sàng tuyến tính. Tính tổng số trường và byte mỗi trường trước khi chọn cách lưu.

### 13.3. Sàng phân đoạn theo khối cho đếm toàn miền lớn

Muốn đếm số nguyên tố tới R lớn nhưng không muốn lưu toàn miền:

1. Cơ sở tới √R.
2. Chọn kích thước block W.
3. Sàng [L,L+W-1].
4. Cộng số cờ còn true.
5. Chuyển L sang khối kế.

Nếu cần đếm tích lũy tới một truy vấn t, giữ tổng số nguyên tố ở các khối trước. Nếu cần nhiều truy vấn t bất kỳ, việc lưu các tổng theo block giúp truy vấn nhanh hơn nhưng thêm bộ nhớ.

Không gọi “sàng phân đoạn O(W)” cho cả bài mà bỏ chi phí \(\pi(\sqrt R)\) và số khối.

### 13.4. Phân tích thừa số trên đoạn lớn

Một biến thể giữ:

- residual[i]=L+i.
- factors hoặc các trường phi/ước cần trả.

Với mỗi nguyên tố p≤√R, chia các residual tại bội p trong đoạn. Phần residual >1 sau mọi p là một thừa số nguyên tố lớn.

Đây là kỹ thuật khác với chỉ cờ nguyên tố:

- Không đánh dấu hợp số rồi quét.
- Cần cập nhật giá trị dư và thông tin số mũ.
- Phải xử lý residual có thể lớn tới R bằng kiểu rộng.

Nếu chỉ cần danh sách nguyên tố, dùng cờ đơn giản hơn. Không gộp hai bài bằng cách đổi tên mảng.

## 14. Các kiểu số và phép nhân trong sàng

### 14.1. p² và multiple*p

Trong Eratosthenes:

~~~cpp
long long multiple = 1LL * p * p;
~~~

Trong sàng tuyến tính:

~~~cpp
if (p > N / i) break;
int composite = i * p;
~~~

Trong sàng phân đoạn:

~~~cpp
long long square = 1LL * p * p;
long long first = multiplier * p;
~~~

Mỗi phép nhân có cận khác nhau. Không chỉ sửa p² mà quên multiplier*p, hoặc chỉ nhìn kiểu lưu chỉ số rồi bỏ qua kiểu của biểu thức.

### 14.2. Bội đầu trên R lớn

Nếu multiplier = ceil(L/p), first=multiplier*p không vượt L+p-1 về toán học khi L≥0. Nhưng trong một kiểu hữu hạn, phép tính multiplier*p có thể vượt trước khi nhận ra nó lớn hơn R.

Với hợp đồng R≤\(10^{12}\), long long an toàn. Nếu R gần giới hạn 64 bit, có thể:

- Kiểm multiplier > R/p trước khi nhân.
- Nếu đúng, không có bội nào trong [L,R] từ p.
- Nếu không, tính tích.

Không dùng một cận số nhỏ từ bài hiện tại cho một bài R 64 bit khác.

### 14.3. Chỉ số size_t và phép trừ

Trong đoạn [L,R]:

\[
0\le multiple-L<W.
\]

Tính hiệu bằng signed long long trước rồi mới đổi sang size_t là dễ kiểm hơn. Nếu hai toán hạng được ép sang size_t sớm mà multiple<L do một lỗi logic, phép trừ sẽ quấn thành số rất lớn.

Các điều kiện đánh dấu phải bảo đảm multiple≥start≥L trước khi tính chỉ số.

### 14.4. Số nguyên tố cơ sở và căn R

root phải vừa kiểu dùng để truyền vào Eratosthenes. Với R≤\(10^{12}\), root≤\(10^6\), đúng int.

Nếu R rộng hơn, root có thể vượt int. Khi đó cả mảng cờ, danh sách p và phép nhân p² cần một thiết kế khác; không chỉ đổi kiểu return của integerSquareRoot.

## 15. Lựa chọn Eratosthenes hay tuyến tính

| Nhu cầu | Eratosthenes | Tuyến tính |
|---|---|---|
| Chỉ danh sách nguyên tố | Đơn giản, cờ gọn | Được nhưng lưu lp |
| Nhiều factorize | Cần thêm lp hoặc thử chia | Phù hợp |
| Muốn chứng minh mỗi hợp số một lần | Không | Có |
| Bộ nhớ rất chặt | Có thể dùng cờ byte/bit | lp int tốn hơn |
| Tính phi, mu cho mọi số | Có thể gắn thêm nhưng cần thiết kế | Tự nhiên theo cặp sinh |
| Hằng số thời gian đánh dấu | Thường nhỏ | Vòng trong và ghi lp |

Không có lựa chọn luôn tốt hơn. Nếu N vừa và bài chỉ cần danh sách, Eratosthenes thường dễ kiểm tra hơn. Nếu nhiều hàm số học theo từng số, dữ liệu lp và cặp sinh của tuyến tính có giá trị.

## 16. Những lỗi thường gặp

### 16.1. Nhận 0 hoặc 1 là nguyên tố

Khởi tạo true rồi quên sửa 0,1 là lỗi cơ bản. Với sàng phân đoạn, chỉ số 0 không đồng nghĩa giá trị 0.

### 16.2. Bắt đầu đánh dấu từ p thay vì p²

Loại chính p làm mất mọi nguyên tố cơ sở. Bắt đầu từ 2p đúng nhưng chậm; p² là lựa chọn chuẩn.

### 16.3. Dùng p < limit/p thay vì p <= limit/p

Nếu \(p^2=N\), p vẫn cần được xử lý để loại N. Dùng dấu < nhận nhầm bình phương nguyên tố là nguyên tố.

### 16.4. Sàng tuyến tính không giới hạn p theo lp[i]

Cho mọi p tới N/i sẽ sinh trùng hợp số và phá cận tuyến tính. Điều kiện p≤lp[i] là phần đúng của thuật toán.

### 16.5. Kiểm overflow sau i*p

Viết i*p trước rồi so với N đã có thể tràn. Dùng p>N/i để break trước phép nhân.

### 16.6. Sàng phân đoạn dùng căn của độ dài đoạn

Đoạn [10^12,10^12+100] vẫn cần nguyên tố cơ sở tới 10^6, không phải tới căn 100.

### 16.7. Dùng bội đầu là ceil(L/p)*p nhưng quên p²

Nếu L≤p, bội đầu có thể là p, và đánh dấu chính p là sai. Lấy max với p² giữ số nguyên tố p.

### 16.8. Đặt ô 0,1 trong mảng phân đoạn bằng chỉ số cố định

Mảng index 0 biểu diễn L. Chỉ đánh dấu nếu L≤0≤R hoặc L≤1≤R, bằng index value-L.

### 16.9. Bỏ sót đoạn một điểm

R= L cho W=1. Vòng đánh dấu phải hoạt động mà không truy cập index 1. Đoạn [0,0] không có nguyên tố; [2,2] có đúng 2.

### 16.10. Dùng sqrt số thực không sửa biên

sqrt có thể trả thấp hoặc cao hơn căn nguyên thật ở sát bình phương. Chặn bằng phép chia, điều chỉnh, hoặc tìm kiếm nhị phân số nguyên.

### 16.11. Trộn int và long long trong p²

p là int không có nghĩa p*p an toàn tới N lớn. Ép trước phép nhân hoặc dùng phép chia để kiểm.

### 16.12. Công bố cận bỏ chi phí cơ sở

Sàng phân đoạn vẫn cần:

- Tạo nguyên tố tới √R.
- Duyệt cơ sở cho mỗi đoạn/khối.
- Đọc và ghi W ô.
- Xuất số lượng kết quả.

Đoạn ngắn không biến toàn bộ bài thành O(W) nếu căn R lớn.


## 17. Bộ ca kiểm thử theo từng loại sàng

### 17.1. Nguyên tố trên miền nhỏ

Danh sách tới 30 phải là:

~~~text
2 3 5 7 11 13 17 19 23 29
~~~

Kiểm mọi N từ 0 đến 30 giúp thấy:

- Không truy cập isPrime[1] khi N=0.
- 2 được giữ.
- Các hợp số chẵn bị loại.
- Bình phương 4,9,25 bị loại.
- Kích thước mảng bao gồm đúng đầu phải N.

ERAT N và LINEAR N phải trả cùng danh sách cho cùng N, dù dữ liệu phụ và số lần ghi hợp số khác nhau.

### 17.2. Ước nguyên tố nhỏ nhất

Với mỗi x từ 2 đến N, kiểm:

\[
lp[x]\mid x,
\]

\[
lp[x]\text{ là nguyên tố},
\]

và không có nguyên tố nhỏ hơn lp[x] chia x.

Một số ô kiểm tay:

| x | lp[x] | Phân tích |
|---:|---:|---|
| 2 | 2 | 2 |
| 4 | 2 | \(2^2\) |
| 9 | 3 | \(3^2\) |
| 12 | 2 | \(2^2\cdot3\) |
| 25 | 5 | \(5^2\) |
| 49 | 7 | \(7^2\) |
| 84 | 2 | \(2^2\cdot3\cdot7\) |
| 97 | 97 | Nguyên tố |

Chỉ so danh sách primes chưa kiểm đầy đủ bảng lp. Một lỗi ghi lp[12]=3 có thể không đổi việc 12 bị coi là hợp số, nhưng làm sai ý nghĩa “ước nhỏ nhất”.

Khi factorize, nhân lại các thừa số trong kiểu đủ rộng và so với giá trị gốc. Với x=1, tích rỗng là 1 và danh sách thừa số rỗng là đúng.

### 17.3. Đoạn một phần tử

Các truy vấn:

| Đoạn | Kết quả |
|---|---|
| [0,0] | Không có |
| [1,1] | Không có |
| [2,2] | 2 |
| [3,3] | 3 |
| [4,4] | Không có |
| [47,47] | 47 |
| [49,49] | Không có |

Đoạn một điểm hợp số kiểm cơ sở theo giá trị R, không theo độ dài W. Đoạn một điểm nguyên tố p kiểm việc không đánh dấu chính p.

### 17.4. Sát bình phương nguyên tố

Với các p nguyên tố như 7,11,97, thử đoạn:

\[
[p^2-1,p^2+1].
\]

p² phải bị loại. Cơ sở phải có p vì căn của R ít nhất p.

Cũng thử R=p²-1 để kiểm căn nguyên không bị tăng sai khi chưa tới bình phương. Có thêm một p cơ sở quá lớn thường không làm kết quả sai nếu start>R, nhưng nó cho thấy hàm căn và cận đang không đúng định nghĩa.

### 17.5. Bội đầu và đầu trái chia hết

Dùng các đoạn có:

- L chia hết cho p.
- L không chia hết cho p.
- p thuộc đoạn.
- p² thuộc đoạn.
- Bội đầu nằm sau R.

Ví dụ [22,42] kiểm nhiều loại bội đầu. [2,5] kiểm không loại 2,3,5. [14,16] phải không có nguyên tố.

Đối chiếu chỉ số của bội đầu và cuối:

\[
0\le start-L\le W-1
\]

khi start≤R. Nếu start>R, vòng đánh dấu không được chạy.

### 17.6. Các đoạn ghép lại

Với A≤B<C, danh sách nguyên tố trong [A,C] phải bằng phép nối danh sách trong:

\[
[A,B]
\]

và:

\[
[B+1,C].
\]

Không dùng [A,B] và [B,C] để đối chiếu bằng phép nối mà không loại phần trùng B.

Tính chất này kiểm việc đầu phải được lấy đủ, đầu trái không bị bỏ và không có nguyên tố mất ở ranh giới khối.

### 17.7. Đoạn lớn nhưng hẹp

Thử L lớn, W nhỏ, chẳng hạn gần \(10^{12}\), để kiểm:

- Đọc và xuất long long.
- multiplier và firstMultiple không bị ép int.
- Chỉ số dùng x-L thay vì x.
- Cơ sở tới √R.

Không tự coi mọi số lớn còn sót là nguyên tố nếu danh sách cơ sở bị cắt ngắn. Với một ca kiểm biết trước x=pq có p,q nguyên tố và p≤q, đặt đoạn [x,x]; x phải bị loại khi p nằm trong cơ sở hợp lệ.

Khi tạo x=pq cho bộ kiểm thử, dùng kiểu rộng và chọn tích còn trong giới hạn R của chương trình.

## 18. Đối chứng bằng kiểm tra chia thử

### 18.1. Hàm tham chiếu cho số nhỏ

~~~cpp
bool isPrimeByTrialDivision(long long value) {
    if (value < 2) {
        return false;
    }

    for (long long divisor = 2; divisor <= value / divisor; ++divisor) {
        if (value % divisor == 0) {
            return false;
        }
    }

    return true;
}
~~~

Hàm dùng value/divisor để tránh bình phương. Nó có thời gian \(O(\sqrt{value})\), phù hợp làm đáp án tham chiếu trên miền nhỏ.

Không dùng hàm này để thử hàng triệu số gần \(10^{12}\) rồi kết luận sàng phân đoạn chậm. Đó là chi phí của bộ đối chứng, không phải sàng.

### 18.2. So ba kết quả trên miền giao nhau

Chọn một N nhỏ vừa phải:

1. ERAT N cho danh sách A.
2. LINEAR N cho danh sách B.
3. SEG 0 N cho danh sách C.
4. Chia thử từng x∈[0,N] tạo danh sách D.

Cần:

\[
A=B=C=D.
\]

Sau đó chọn nhiều đoạn con [L,R] của [0,N], so SEG L R với phần tương ứng trong A và với chia thử.

Việc các phương pháp dùng khác cấu trúc giúp phát hiện lỗi độc lập. Tuy nhiên, cả ba sàng có thể cùng quên 0,1; vì vậy cần giữ các ca cố định và định nghĩa nguyên tố trong bộ đối chứng.

### 18.3. Đối chứng lp

Với từng x nhỏ:

1. Tìm ước nhỏ nhất d≥2 bằng chia thử.
2. So d với lp[x].
3. Lấy toàn bộ factorize(x).
4. Kiểm các p tăng nghiêm ngặt, số mũ dương.
5. Nhân lại \(p^e\) và so x gốc.

Nếu chỉ kiểm tích cuối, một kết quả có hai cặp cùng p hoặc một thừa số hợp số vẫn có thể nhân ra đúng x. Đầu ra phân tích chuẩn cần cả nguyên tố và quy tắc gộp số mũ.

### 18.4. Các bất biến hỗ trợ

- Mọi số trong danh sách tăng nghiêm ngặt.
- Không số nào nhỏ hơn 2.
- ERAT/LINEAR chỉ trả số ≤N.
- SEG chỉ trả số trong [L,R].
- Với sàng tuyến tính, lp[x]=x khi và chỉ khi x là nguyên tố.
- Tổng các số mũ trong factorize không vượt \(\lfloor\log_2x\rfloor\) với x≥2.
- Tăng N không xóa các nguyên tố đã có ở miền cũ.
- Tái sử dụng danh sách cơ sở lớn hơn cần thiết không đổi kết quả nếu dừng/đánh dấu đúng miền.

Các kiểm tra này bổ sung cho đối chứng giá trị. Một danh sách tăng và trong biên vẫn có thể bỏ sót nguyên tố.

### 18.5. Không dùng chính một danh sách sai làm chứng minh

Nếu sàng phân đoạn nhận danh sách basePrimes tạo sai, nó có thể nhận nhầm hợp số. Dùng một danh sách nguyên tố khác được rút từ cùng sàng lỗi không cho kiểm tra độc lập.

Trên ca nhỏ, đối chiếu basePrimes với chia thử. Trên ca lớn có cấu trúc, dùng các bình phương hoặc tích nguyên tố đã được xác nhận riêng.

## 19. Đọc phản hồi của hệ thống chấm

### 19.1. Wrong Answer ở các số nhỏ

Nếu 0 hoặc 1 bị in, kiểm bước sửa cờ.

Nếu 2 bị mất, kiểm bội bắt đầu từ p thay vì p² hoặc việc tối ưu số lẻ.

Nếu chỉ sai với N là bình phương nguyên tố, kiểm dấu ≤ của điều kiện căn và cách tính căn nguyên.

Nếu sai đầu/cuối đoạn, kiểm miền đóng, W=R-L+1 và chỉ số x-L.

### 19.2. Wrong Answer trong sàng tuyến tính

Kiểm điều kiện p≤lp[i] và việc dừng sau p đã chia i.

Nếu lp nhận một ước không nhỏ nhất, kiểm có ghi lại từ một cặp sinh không hợp lệ hay không.

Nếu danh sách primes bị thiếu, kiểm điều kiện lp[i]==0 được xét ở đúng thời điểm trước vòng sinh hợp số của i.

### 19.3. Wrong Answer trong sàng phân đoạn

Kiểm:

- Cơ sở có đủ tới floor(√R) không.
- start có max với p² không.
- Ceil của L/p có đúng khi L chia hết cho p không.
- 0,1 được sửa bằng giá trị thật hay chỉ số cố định.
- multiple-L được tính bằng kiểu đủ rộng.
- Có bỏ đầu phải R vì dùng dấu < không.

Một đoạn rất ngắn vẫn có thể chứa bình phương của một nguyên tố lớn. Không xem W nhỏ là lý do giảm cận cơ sở.

### 19.4. Runtime Error

Các điểm hay vượt chỉ số hoặc chia 0:

- Truy cập isPrime[1] khi N=0.
- Mảng dài N thay vì N+1.
- Dùng số lớn x làm index thay vì x-L.
- limit/value khi value=0 trong một vòng đã sửa sai miền.
- Factorize(0) bằng lp[0].
- Ép width hoặc root xuống kiểu không đủ.

Kiểm các assert và tiền điều kiện của hàm theo dữ liệu đề. Không chỉ tăng mảng nếu công thức chỉ số vẫn dùng sai đơn vị.

### 19.5. Time Limit Exceeded hoặc Memory Limit Exceeded

Nếu nhiều truy vấn cùng miền, kiểm có sàng lặp lại không.

Nếu cần ít số ở đoạn cao nhưng đang cấp mảng tới R, chuyển sang phân đoạn khi cơ sở tới căn còn khả thi.

Nếu chỉ cần kiểm nguyên tố nhưng dùng nhiều mảng int cho lp, phi, mu không cần thiết, bộ nhớ có thể tăng đáng kể.

Nếu phân đoạn có quá nhiều khối rất nhỏ, chi phí duyệt lại mọi nguyên tố cơ sở mỗi khối có thể lớn. Chọn kích thước khối và cách giữ bội kế tiếp theo cận thật của bài nếu cần tối ưu.

Một sàng tuyến tính đúng không bảo đảm nhanh nhất trên mọi môi trường. Đo đúng phần tiêu tốn và chọn dữ liệu lưu theo truy vấn.

## 20. Bài tập tự thực hành

### 20.1. Đề bài

**Bài 1 — Eratosthenes tới 30.**

1. Liệt kê các nguyên tố cơ sở thực sự mở vòng đánh dấu.
2. Với p=5, bội đầu bị loại là số nào?
3. Vì sao không cần mở vòng từ p=7?
4. Liệt kê toàn bộ nguyên tố không vượt 30.
5. Nếu dùng p<limit/p, số 25 có chắc được xử lý khi limit=25 không?

**Bài 2 — Cặp sinh tuyến tính.**

Xét hợp số 60.

1. Ước nguyên tố nhỏ nhất là gì?
2. Cặp (i,p) nào sinh 60 trong sàng tuyến tính?
3. Vì sao cặp (20,3) bị loại bởi điều kiện p≤lp[i]?
4. Vì sao cặp (12,5) cũng không được dùng?
5. Nếu bỏ điều kiện, điều gì xảy ra với tính duy nhất?

**Bài 3 — Phân tích nhờ lp.**

Cho x=360.

1. Viết các cặp (nguyên tố,số mũ).
2. Tính số ước dương.
3. Tính phi(360).
4. Có bao nhiêu phép chia nguyên tố trong toàn bộ factorize?
5. Kết quả factorize(1) là gì?

**Bài 4 — Sàng đoạn.**

Cần sàng [47,53].

1. Căn nguyên của R là bao nhiêu?
2. Các nguyên tố cơ sở là gì?
3. Tính start cho p=2,3,5,7.
4. Vì sao 47 và 53 còn lại?
5. Nếu chỉ sàng cơ sở tới căn của W=7, hợp số nào có thể bị bỏ lọt?

**Bài 5 — Bội đầu và mảng đoạn.**

Cho [L,R]=[100,120], p=7.

1. Bội đầu không nhỏ hơn L là gì?
2. start sau khi lấy max với p² là gì?
3. Các chỉ số cờ bị đánh dấu bởi p là những chỉ số nào?
4. Với đoạn [2,5], nếu p=2 thì start phải là gì?
5. Vì sao không bắt đầu ở ceil(2/2)·2 trong câu 4?

**Bài 6 — Chọn phương pháp.**

Chọn hướng phù hợp và nêu chi phí cần giữ:

1. Nhiều truy vấn isPrime(x), x≤\(5\cdot10^6\).
2. Nhiều truy vấn factorize(x), x≤\(5\cdot10^6\).
3. Một đoạn dài \(10^6\) gần \(10^{12}\).
4. Một số duy nhất gần \(10^{18}\).
5. Đếm nguyên tố trên nhiều đoạn thuộc [0,N] với N vừa bộ nhớ.
6. Liệt kê toàn bộ nguyên tố tới một R lớn bằng nhiều khối.

### 20.2. Gợi ý

- Bài 1: chỉ p nguyên tố với p²≤30.
- Bài 2: chọn p=lp[60], i=60/p.
- Bài 3: \(360=8\cdot9\cdot5\).
- Bài 4: 49 cần 7, dù W rất nhỏ.
- Bài 5: chỉ số là multiple-L.
- Bài 6: phân biệt đầu mút lớn, số phần tử và loại truy vấn.

### 20.3. Lời giải đối chiếu

**Bài 1.**

Các nguyên tố mở vòng là 2,3,5. Với p=5, bắt đầu từ 25. p=7 không cần vì 49>30.

Danh sách:

~~~text
2 3 5 7 11 13 17 19 23 29
~~~

Với limit=25, p=5 cần thỏa 5≤25/5. Nếu viết dấu <, 5<5 sai và 25 có thể bị bỏ lọt, vì không nguyên tố nhỏ hơn nào chia 25.

**Bài 2.**

\[
lp[60]=2.
\]

Cặp duy nhất:

\[
(i,p)=(30,2).
\]

Ở i=20, lp[20]=2 nên p=3>2 không được dùng. Ở i=12 cũng có lp[12]=2 nên p=5 không hợp lệ.

Nếu bỏ điều kiện, 60 có thể được sinh bởi nhiều cặp. Không còn chứng minh tuyến tính theo mỗi hợp số một lần; nếu ghi p không được kiểm soát còn làm sai ước nhỏ nhất.

**Bài 3.**

\[
360=2^3\cdot3^2\cdot5.
\]

Các cặp:

~~~text
(2,3), (3,2), (5,1)
~~~

Số ước:

\[
\tau(360)=(3+1)(2+1)(1+1)=24.
\]

Phi:

\[
\varphi(360)
=
360\cdot\frac12\cdot\frac23\cdot\frac45
=
96.
\]

Có 3+2+1=6 phép chia nguyên tố. factorize(1) trả danh sách rỗng.

**Bài 4.**

\[
\lfloor\sqrt{53}\rfloor=7.
\]

Cơ sở: 2,3,5,7.

| p | ceil(47/p)·p | p² | start |
|---:|---:|---:|---:|
| 2 | 48 | 4 | 48 |
| 3 | 48 | 9 | 48 |
| 5 | 50 | 25 | 50 |
| 7 | 49 | 49 | 49 |

47 và 53 không bị một nguyên tố cơ sở nào chia. Chúng đều ít nhất 2, nên nguyên tố.

Nếu chỉ có cơ sở tới floor(√7)=2, số 49 không bị 7 loại và có thể được nhận nhầm.

**Bài 5.**

Bội đầu của 7 không nhỏ hơn 100 là 105. Vì 49<105, start=105.

Các bội trong đoạn là 105,112,119, có chỉ số:

\[
5,12,19.
\]

Với [2,5], p=2, cần start=max(4,2)=4. Bắt đầu từ 2 sẽ loại chính nguyên tố 2.

**Bài 6.**

1. Eratosthenes một lần, giữ cờ để trả O(1) mỗi truy vấn.
2. Sàng tuyến tính hoặc một cách xây lp đúng; factorize theo lp.
3. Sàng phân đoạn, tạo cơ sở tới \(10^6\), giữ đoạn \(10^6\) ô.
4. Không mặc định sàng tới \(\sqrt{10^{18}}\); chi phí cơ sở gần \(10^9\) có thể quá lớn. Cần một phương pháp kiểm tra nguyên tố phù hợp một số lớn và bảo đảm theo miền đề.
5. Sàng một lần, tạo đếm tiền tố, trả mỗi đoạn O(1).
6. Tạo cơ sở một lần, sàng các khối, tính cả tổng độ dài miền và chi phí duyệt cơ sở mỗi khối; bộ nhớ theo cơ sở và kích thước khối.

## 21. Quy trình chọn và triển khai sàng

1. Xác định cần danh sách, cờ nguyên tố, phân tích thừa số hay hàm số học.
2. Đọc cả đầu mút lớn nhất, tổng số truy vấn và độ dài miền.
3. Chọn Eratosthenes cho miền đầy đủ đơn giản, tuyến tính khi cần lp, phân đoạn khi đoạn hẹp ở xa.
4. Dành đủ N+1 hoặc R-L+1 ô theo miền đóng.
5. Xử lý 0,1 đúng theo giá trị thật.
6. Nâng kiểu trước p², hoặc dùng phép chia để kiểm cận.
7. Với tuyến tính, giữ p≤lp[i] và kiểm tích trước khi nhân.
8. Với phân đoạn, có đủ nguyên tố tới floor(√R) và dùng start=max(p²,ceil(L/p)·p).
9. Tái sử dụng tiền xử lý theo tập truy vấn.
10. Đối chiếu trên miền nhỏ, bình phương nguyên tố và đoạn một điểm.

Ba công thức cốt lõi là:

\[
\boxed{\text{Eratosthenes đánh dấu từ }p^2}
\]

\[
\boxed{\text{tuyến tính sinh }ip\text{ khi }p\le lp[i]}
\]

\[
\boxed{\text{phân đoạn bắt đầu tại }
\max(p^2,\lceil L/p\rceil p)}.
\]

Tính đúng của ba sàng cùng dựa vào ước nguyên tố nhỏ. Sự khác nhau nằm ở cách tổ chức miền và dữ liệu lưu. Chọn đúng cách tổ chức giúp vừa giới hạn bộ nhớ, tái sử dụng được phép tính và tránh lặp công việc không cần thiết.
