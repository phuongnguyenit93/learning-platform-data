# Hạt giống cố định, tái hiện kết quả và giới hạn của thử nghiệm ngẫu nhiên

Thuật toán ngẫu nhiên có thể chạy khác nhau trên cùng một đầu vào vì nó dùng các lựa chọn ngẫu nhiên như pivot, thứ tự thử hoặc mẫu dữ liệu. Điều này hữu ích cho hiệu năng và xác suất thành công, nhưng gây khó khăn khi kiểm thử: một lỗi có thể xuất hiện ở lần chạy này rồi biến mất ở lần chạy sau.

**Hạt giống ngẫu nhiên (random seed)** cho phép khởi tạo bộ sinh số giả ngẫu nhiên theo một trạng thái xác định. Khi giữ nguyên seed, thuật toán, đầu vào, bộ sinh và thứ tự gọi các phép sinh số, ta có thể tái hiện cùng một chuỗi lựa chọn. Nhờ đó, seed hỗ trợ gỡ lỗi và kiểm thử hồi quy.

Tuy nhiên, một seed cố định chỉ tái hiện một đường thực thi. Nó không chứng minh thuật toán đúng, không đại diện cho mọi lựa chọn ngẫu nhiên và không thay thế phân tích kỳ vọng hoặc trường hợp xấu nhất. Thử nghiệm với nhiều seed giúp quan sát biến động, nhưng kết quả thực nghiệm vẫn chịu giới hạn của cỡ mẫu, bộ sinh giả ngẫu nhiên và môi trường chạy.

## 1. Vì sao cần tái hiện một lần chạy ngẫu nhiên?

Với thuật toán xác định, cùng mã và cùng đầu vào thường tạo cùng đường thực thi theo cùng môi trường. Thuật toán ngẫu nhiên còn phụ thuộc vào các giá trị do bộ sinh ngẫu nhiên cung cấp.

Ví dụ, Quicksort ngẫu nhiên có thể chọn pivot khác nhau trên cùng mảng. Một lần chọn pivot cân bằng tạo các đoạn con gần bằng nhau; một lần khác có thể tạo đoạn rất lệch. Số phép so sánh và độ sâu đệ quy vì thế thay đổi.

Giả sử một lần chạy phát hiện lỗi, chẳng hạn kết quả sắp xếp sai hoặc vượt giới hạn thời gian. Nếu không lưu lại trạng thái ngẫu nhiên, lần chạy sau có thể chọn pivot khác và không tái hiện lỗi. Việc sửa lỗi trở nên khó khăn vì điều kiện gây lỗi đã biến mất.

Tái hiện một lần chạy giúp:

- Lặp lại đúng chuỗi lựa chọn đã dẫn đến lỗi.
- So sánh trước và sau khi sửa mã trên cùng đầu vào và chuỗi lựa chọn.
- Tạo kiểm thử hồi quy ổn định.
- Ghi lại một kết quả benchmark để người khác có thể kiểm tra.
- Phân biệt lỗi do thuật toán với biến động do lựa chọn ngẫu nhiên.

## 2. Bộ sinh số giả ngẫu nhiên và seed

Máy tính thường dùng **bộ sinh số giả ngẫu nhiên** (pseudo-random number generator — PRNG). PRNG là một thuật toán trạng thái: từ trạng thái hiện tại, nó tạo giá trị tiếp theo và cập nhật trạng thái.

Có thể mô hình hóa:

\[
s_{t+1}=F(s_t),
\qquad
r_t=G(s_t),
\]

trong đó \(s_t\) là trạng thái ở bước \(t\), \(F\) là phép chuyển trạng thái và \(G\) tạo giá trị đầu ra.

**Seed** là dữ liệu dùng để khởi tạo trạng thái ban đầu:

\[
s_0=\operatorname{Init}(\text{seed}).
\]

Với cùng PRNG, cùng seed và cùng chuỗi lời gọi, dãy đầu ra sẽ lặp lại. Vì PRNG là tất định, seed không làm cho bộ sinh trở thành nguồn ngẫu nhiên vật lý; nó chọn một chuỗi giả ngẫu nhiên cụ thể trong tập các chuỗi có thể sinh.

Nếu thay seed, trạng thái ban đầu thường thay đổi và dãy đầu ra thường khác. Tuy nhiên, không nên suy luận rằng hai seed bất kỳ luôn tạo ra hai luồng độc lập về mặt toán học. Muốn tạo các luồng độc lập cho mô phỏng song song, cần dùng cơ chế tách luồng hoặc khởi tạo luồng được thư viện thiết kế cho mục đích đó.

## 3. Cố định seed trong Python

Trong Python, có thể tạo một đối tượng bộ sinh riêng:

~~~python
import random

seed = 20261203
rng = random.Random(seed)

print(rng.randrange(100))
print(rng.randrange(100))
~~~

Chạy lại đoạn mã với cùng seed và cùng thứ tự gọi sẽ tạo cùng các giá trị trong cùng môi trường PRNG tương thích.

Nên dùng đối tượng RNG cục bộ thay vì phụ thuộc vào bộ sinh toàn cục:

~~~python
def choose_pivot_index(lo, hi, rng):
    return rng.randrange(lo, hi + 1)
~~~

Cách này giúp kiểm soát nguồn ngẫu nhiên. Một thành phần khác của chương trình có thể gọi bộ sinh toàn cục mà không vô tình làm thay đổi chuỗi pivot của thuật toán đang kiểm thử.

Có thể khởi tạo nhiều lần chạy với các seed được chỉ định:

~~~python
seeds = [17, 29, 41]

for seed in seeds:
    rng = random.Random(seed)
    # Chạy thuật toán với rng này
~~~

Khi lỗi xuất hiện ở seed 29, có thể chạy lại chính seed đó để tái hiện. Danh sách seed nên được lưu cùng kết quả kiểm thử.

## 4. Seed cố định không phải toàn bộ thông tin tái hiện

Một seed đơn lẻ không đủ để bảo đảm tái hiện kết quả ở mọi môi trường. Dãy đầu ra còn phụ thuộc vào PRNG, cách khởi tạo, thứ tự gọi và cách chương trình sử dụng các giá trị ngẫu nhiên.

Một báo cáo có khả năng tái hiện nên lưu ít nhất:

| Thông tin | Vì sao cần |
|---|---|
| Seed | Khởi tạo lại trạng thái ngẫu nhiên |
| Tên và loại PRNG | Xác định thuật toán sinh dãy |
| Phiên bản thư viện/ngôn ngữ | Một số API hoặc cách triển khai có thể thay đổi |
| Mã nguồn hoặc commit | Logic và số lần gọi RNG phải tương ứng |
| Đầu vào chính xác hoặc cách sinh đầu vào | Cùng seed nhưng đầu vào khác sẽ tạo đường chạy khác |
| Tham số thuật toán | Kích thước, ngưỡng, chế độ phân hoạch, số vòng lặp |
| Thứ tự gọi RNG | Một lời gọi thêm hoặc bớt có thể làm lệch toàn bộ dãy sau đó |
| Môi trường chạy | Hữu ích khi thời gian hoặc hành vi phụ thuộc hệ thống |
| Kết quả và chỉ số đo | Cho phép so sánh với lần chạy tái hiện |

Với benchmark, cũng nên ghi đơn vị đo, số lần lặp, cách làm nóng, cách tổng hợp kết quả và các điều kiện phần cứng quan trọng.

Nếu chương trình có nhiều luồng, cần ghi cách gán luồng RNG cho từng tác vụ và cách lập lịch nếu lịch thực thi ảnh hưởng thứ tự lấy số ngẫu nhiên. Cùng seed tổng thể nhưng lịch tác vụ khác có thể khiến các luồng tiêu thụ giá trị theo thứ tự khác nhau.

## 5. Tái hiện lỗi bằng seed và đầu vào cố định

Một quy trình gỡ lỗi thực tế:

1. Khi lỗi xảy ra, ghi seed, đầu vào, tham số và phiên bản chương trình.
2. Tạo một kiểm thử nhỏ nhất vẫn tái hiện lỗi nếu có thể.
3. Khởi tạo RNG bằng seed đã ghi.
4. Chạy lại cùng thuật toán và xác nhận lỗi xuất hiện.
5. Sửa mã.
6. Chạy lại kiểm thử với chính seed đó.
7. Giữ seed và đầu vào thành kiểm thử hồi quy để tránh lỗi quay lại.

Ví dụ, một hàm sắp xếp ngẫu nhiên nhận RNG qua tham số:

~~~python
import random

def randomized_quicksort(values, rng):
    a = list(values)

    def sort(lo, hi):
        if lo >= hi:
            return

        pivot_index = rng.randrange(lo, hi + 1)
        a[pivot_index], a[hi] = a[hi], a[pivot_index]
        pivot = a[hi]

        boundary = lo
        for j in range(lo, hi):
            if a[j] < pivot:
                a[boundary], a[j] = a[j], a[boundary]
                boundary += 1

        a[boundary], a[hi] = a[hi], a[boundary]
        sort(lo, boundary - 1)
        sort(boundary + 1, hi)

    sort(0, len(a) - 1)
    return a


data = [8, 3, 7, 1, 9, 2, 6, 4, 5]
seed = 29

result = randomized_quicksort(data, random.Random(seed))
assert result == sorted(data)
~~~

Đoạn mã dùng khóa phân biệt để minh họa phân hoạch hai phía. Trong một triển khai sản phẩm, cần xử lý khóa trùng và giới hạn độ sâu đệ quy theo yêu cầu cụ thể.

## 6. Seed cố định hữu ích cho kiểm thử hồi quy, nhưng phạm vi hẹp

Kiểm thử hồi quy với seed cố định trả lời câu hỏi: “Với đúng đầu vào và chuỗi lựa chọn này, phiên bản hiện tại có còn mắc lỗi đã biết không?”

Nó không trả lời câu hỏi: “Thuật toán đúng với mọi chuỗi lựa chọn ngẫu nhiên không?”

Một seed cố định chỉ kiểm tra một đường thực thi. Nếu lỗi chỉ xuất hiện khi pivot đầu tiên rơi vào một vị trí hiếm, seed đang dùng có thể không bao giờ kích hoạt tình huống đó.

Vì vậy, nên kết hợp:

- **Kiểm thử tái hiện:** một số seed cố định gắn với lỗi đã phát hiện.
- **Kiểm thử nhiều seed:** chạy cùng bộ đầu vào với nhiều seed khác nhau.
- **Kiểm thử biên:** đầu vào rỗng, một phần tử, đã sắp xếp, đảo ngược, nhiều khóa trùng và kích thước sát ngưỡng.
- **Kiểm thử thuộc tính:** kiểm tra kết quả thỏa đặc tả, chẳng hạn mảng sau sắp xếp có thứ tự và bảo toàn đa tập phần tử.
- **Phân tích lý thuyết:** chứng minh tính đúng và cận chi phí theo mô hình thuật toán.

Kiểm thử nhiều seed làm tăng cơ hội phát hiện lỗi, nhưng không biến kiểm thử thành chứng minh cho mọi trường hợp.

## 7. Kiểm tra tính đúng bằng thuộc tính thay vì chỉ so sánh đầu ra mẫu

Với thuật toán sắp xếp, không nên chỉ kiểm tra một đầu ra cụ thể. Có thể kiểm tra các thuộc tính:

1. Kết quả không giảm.
2. Kết quả có cùng các phần tử với đầu vào.
3. Kết quả có cùng số lần xuất hiện của mỗi giá trị.
4. Chạy lại trên kết quả đã sắp xếp không làm thay đổi kết quả.

Ví dụ:

~~~python
from collections import Counter

def check_sort(sort_fn, data, seed):
    result = sort_fn(data, random.Random(seed))

    assert all(
        result[i] <= result[i + 1]
        for i in range(len(result) - 1)
    )
    assert Counter(result) == Counter(data)
    assert sort_fn(result, random.Random(seed)) == result
~~~

Một kiểm thử như vậy có thể chạy trên nhiều đầu vào và seed. Nó kiểm tra đặc tả của kết quả thay vì yêu cầu thuật toán phải tạo ra một thứ tự pivot cụ thể.

Với thuật toán ngẫu nhiên tạo ra một kết quả theo phân phối, cần kiểm tra cả tính hợp lệ của từng kết quả lẫn tính chất phân phối mà thuật toán tuyên bố. Hai loại kiểm tra này là khác nhau.

## 8. Thử nghiệm một seed và thử nghiệm nhiều seed trả lời câu hỏi khác nhau

Thử nghiệm một seed giúp tái hiện chính xác một đường chạy. Thử nghiệm nhiều seed giúp quan sát sự biến động của thuật toán dưới nhiều chuỗi giả ngẫu nhiên.

Giả sử đo số phép so sánh của Quicksort trên cùng một đầu vào cố định. Với \(r\) seed, thu được:

\[
C_1,C_2,\ldots,C_r.
\]

Ta có trung bình mẫu:

\[
\bar C=\frac1r\sum_{i=1}^{r}C_i.
\]

Phương sai mẫu:

\[
s^2=\frac1{r-1}\sum_{i=1}^{r}(C_i-\bar C)^2.
\]

Độ lệch chuẩn mẫu \(s\) mô tả mức dao động giữa các lần chạy. Sai số chuẩn của trung bình mẫu, dưới giả định các lần chạy được lấy độc lập từ cùng mô hình và có phương sai hữu hạn, là:

\[
SE(\bar C)=\frac{s}{\sqrt r}.
\]

Khi điều kiện xấp xỉ phù hợp, có thể xây dựng khoảng tin cậy gần đúng cho kỳ vọng bằng:

\[
\bar C\ \pm\ t^*\,\frac{s}{\sqrt r},
\]

trong đó \(t^*\) phụ thuộc mức tin cậy và số bậc tự do. Với phân phối lệch mạnh, đuôi dài hoặc cỡ mẫu nhỏ, khoảng tin cậy dựa trên xấp xỉ chuẩn có thể không đáng tin; khi đó cần xem thêm phân vị, biểu đồ phân phối hoặc phương pháp suy luận phù hợp.

Khoảng tin cậy mô tả độ không chắc chắn của ước lượng theo mô hình lấy mẫu. Nó không chứng minh cận lý thuyết và không bảo đảm mọi lần chạy nằm trong khoảng đó.

## 9. Chọn seed thế nào khi benchmark?

Khi đo hiệu năng, seed phải được chọn theo quy tắc xác định trước. Một quy trình có thể là:

- Chọn trước một tập seed đủ đa dạng.
- Dùng cùng đầu vào để cô lập ảnh hưởng của ngẫu nhiên nội bộ.
- Nếu muốn đánh giá cả phân phối đầu vào, tạo một tập đầu vào riêng và ghi cách sinh chúng.
- Không chỉ báo cáo seed cho kết quả tốt nhất.
- Không dừng thử nghiệm ngay khi trung bình đạt kết quả mong muốn.
- Lưu từng kết quả, không chỉ lưu trung bình cuối cùng.
- Báo cáo số lần chạy và cách tổng hợp như trung bình, trung vị, phân vị cao hoặc khoảng tin cậy.

Ví dụ, nếu một thuật toán có thời gian chạy biến động mạnh, chỉ báo cáo trung bình có thể che khuất những lần chạy chậm. Trung vị mô tả lần chạy điển hình theo thứ tự, còn phân vị 95% cho biết ngưỡng mà phần lớn lần chạy không vượt qua. Nên chọn chỉ số phù hợp với mục tiêu vận hành.

Nếu so sánh hai thuật toán, cần dùng cùng bộ đầu vào và quy trình đo tương đương. Có thể ghép các lần chạy theo cùng trường hợp thử nghiệm để giảm nhiễu do dữ liệu, nhưng chỉ dùng cùng số seed không tự động tạo ra các lựa chọn ngẫu nhiên tương ứng giữa hai thuật toán.

## 10. Ví dụ benchmark có ghi lại seed và số phép so sánh

Đoạn mã sau minh họa cách chạy nhiều seed trên cùng một đầu vào và lưu số phép so sánh. Hàm sắp xếp trả về kết quả cùng bộ đếm; mỗi lần chạy tạo một RNG mới.

~~~python
import random
import statistics


def quicksort_count(values, rng):
    a = list(values)
    comparisons = 0

    def sort(lo, hi):
        nonlocal comparisons
        if lo >= hi:
            return

        pivot_index = rng.randrange(lo, hi + 1)
        a[pivot_index], a[hi] = a[hi], a[pivot_index]
        pivot = a[hi]

        boundary = lo
        for j in range(lo, hi):
            comparisons += 1
            if a[j] < pivot:
                a[boundary], a[j] = a[j], a[boundary]
                boundary += 1

        a[boundary], a[hi] = a[hi], a[boundary]
        sort(lo, boundary - 1)
        sort(boundary + 1, hi)

    sort(0, len(a) - 1)
    return a, comparisons


data = list(range(1000, 0, -1))
seeds = [17, 29, 41, 53, 67, 79, 97]
records = []

for seed in seeds:
    result, count = quicksort_count(data, random.Random(seed))
    assert result == sorted(data)
    records.append({"seed": seed, "comparisons": count})

counts = [row["comparisons"] for row in records]

print("records:", records)
print("mean:", statistics.mean(counts))
print("median:", statistics.median(counts))
print("stdev:", statistics.stdev(counts))
~~~

Kết quả records giúp truy ngược một lần chạy cụ thể. Nếu một seed tạo ra số phép so sánh bất thường, có thể chạy riêng seed đó và ghi lại pivot để kiểm tra.

Trong một benchmark thời gian thực, cần thêm phép đo bằng đồng hồ đơn điệu, tách thời gian chuẩn bị dữ liệu khỏi thời gian thuật toán và kiểm soát tải hệ thống. Bộ đếm phép toán thường ổn định hơn thời gian tường (wall-clock) khi mục tiêu là so sánh mô hình thuật toán.

## 11. Giới hạn của PRNG

PRNG có ưu điểm là nhanh, tái hiện được và thường có đặc tính thống kê phù hợp cho mô phỏng. Tuy nhiên, nó vẫn là một thuật toán tất định với trạng thái hữu hạn.

Các giới hạn cần nhớ:

- **Chu kỳ hữu hạn:** sau một số bước, trạng thái có thể lặp lại và dãy đầu ra bắt đầu lặp theo chu kỳ.
- **Phụ thuộc thuật toán sinh:** chất lượng thống kê khác nhau giữa các PRNG.
- **Không phải mọi API đều giống nhau:** cách chọn số trong một khoảng, xáo trộn hoặc lấy mẫu có thể thay đổi theo thư viện và phiên bản.
- **Seed không bảo đảm độc lập:** các seed khác nhau không tự động chứng minh các dãy đầu ra độc lập.
- **Tính tất định:** người biết trạng thái hoặc seed có thể tái tạo dãy của PRNG không bảo mật.
- **Lệch khi ánh xạ sai:** lấy phần dư đơn giản từ số ngẫu nhiên để ánh xạ vào một khoảng có thể tạo phân phối không đều nếu kích thước miền không chia hết cho số khả năng của đầu ra.

Đối với phân tích thuật toán, cần chọn PRNG có đặc tính phù hợp với mô phỏng và ghi rõ loại PRNG. Nếu kết quả phụ thuộc vào phân phối đều, phải bảo đảm cách lấy mẫu từ PRNG không tạo độ lệch đáng kể hoặc phải phân tích độ lệch đó.

## 12. Seed cố định không phù hợp để tạo bí mật

PRNG thông thường phục vụ mô phỏng và thử nghiệm không được thiết kế để chống dự đoán. Một seed cố định, công khai hoặc dễ đoán có thể khiến chuỗi đầu ra dự đoán được.

Nếu ứng dụng cần token bảo mật, khóa, nonce hoặc giá trị bí mật, phải dùng bộ sinh số ngẫu nhiên an toàn mật mã (cryptographically secure pseudorandom number generator — CSPRNG) phù hợp với nền tảng. Không dùng seed cố định của thư viện mô phỏng để tạo dữ liệu bảo mật.

Trong Python:

~~~python
import secrets

token = secrets.token_urlsafe(32)
~~~

secrets phù hợp cho giá trị cần khó đoán. Đổi lại, các giá trị tạo ra không nhằm phục vụ kiểm thử có thể tái hiện bằng seed. Có thể tách hai mục tiêu: dùng RNG có seed trong kiểm thử và CSPRNG trong luồng bảo mật của ứng dụng.

## 13. Thử nghiệm thống kê không chứng minh được tính ngẫu nhiên hoàn hảo

Nếu thuật toán tuyên bố chọn đều một trong \(k\) lựa chọn, có thể chạy nhiều lần và đếm tần suất mỗi lựa chọn. Nếu tần suất lệch rất xa so với kỳ vọng, đó là dấu hiệu cần điều tra.

Tuy nhiên, một kiểm định thống kê không chứng minh bộ sinh hoàn toàn ngẫu nhiên hoặc mọi kết quả đều có xác suất đúng như lý thuyết. Một PRNG yếu có thể vượt qua một số kiểm định đơn giản; một bộ sinh đúng cũng có thể tạo mẫu nhỏ trông không đều do biến động lấy mẫu.

Khi kiểm tra phân phối:

1. Nêu giả thuyết xác suất cần kiểm tra.
2. Chọn trước cỡ mẫu và mức ý nghĩa.
3. Dùng các lần chạy hoặc luồng ngẫu nhiên phù hợp với giả định độc lập.
4. Chọn kiểm định thích hợp với loại dữ liệu.
5. Báo cáo thống kê kiểm định, p-value hoặc khoảng tin cậy nếu dùng.
6. Không diễn giải “không bác bỏ giả thuyết” thành “đã chứng minh giả thuyết đúng”.
7. Lặp lại trên các cấu hình và seed khác nhau khi cần.

Kiểm định thống kê là công cụ phát hiện một số dạng sai lệch, không thay thế đặc tả, chứng minh thuật toán hoặc đánh giá chất lượng PRNG chuyên biệt.

## 14. Nhiều luồng và khả năng tái hiện trong tính toán song song

Trong chương trình song song, nhiều worker có thể cùng yêu cầu số ngẫu nhiên. Nếu tất cả dùng một RNG chung, thứ tự lấy số có thể phụ thuộc lịch chạy. Cùng seed tổng thể nhưng thứ tự tác vụ thay đổi có thể khiến mỗi tác vụ nhận các giá trị khác nhau.

Một thiết kế dễ kiểm soát hơn là cấp RNG riêng cho từng worker hoặc từng tác vụ. Cần xác định seed của mỗi luồng bằng quy tắc ổn định từ seed gốc và mã định danh tác vụ.

Không nên dựa vào hàm hash mặc định của Python để tạo seed tái hiện giữa các tiến trình, vì giá trị hash của một số kiểu dữ liệu có thể được ngẫu nhiên hóa giữa các lần chạy. Có thể dùng cơ chế tách luồng do thư viện thống kê cung cấp, hoặc một hàm băm ổn định để tạo seed con khi mục tiêu chỉ là tái hiện và tránh dùng chung trạng thái.

Dù tạo seed con khác nhau, không nên tự khẳng định các luồng độc lập về mặt thống kê nếu thư viện không cung cấp bảo đảm đó. Với mô phỏng lớn, hãy dùng PRNG hỗ trợ stream/substream hoặc cơ chế nhảy trạng thái (jump-ahead) được thiết kế để chia luồng.

Ngoài ra, để tái hiện chính xác một lỗi song song, có thể cần lưu lịch tác vụ, thứ tự sự kiện hoặc trace đồng bộ bên cạnh seed. Seed chỉ kiểm soát phần ngẫu nhiên; nó không tự kiểm soát lịch CPU.

## 15. Tách kiểm thử đúng đắn, thử nghiệm hiệu năng và kiểm tra phân phối

Ba mục tiêu thử nghiệm thường bị trộn lẫn:

| Mục tiêu | Câu hỏi | Cách làm |
|---|---|---|
| Kiểm thử đúng đắn | Mỗi kết quả có thỏa đặc tả không? | Assertion, kiểm thử thuộc tính, kiểm thử biên |
| Benchmark hiệu năng | Chi phí thay đổi thế nào giữa các lần chạy? | Nhiều seed, đo phép toán/thời gian, thống kê mẫu |
| Kiểm tra phân phối | Các lựa chọn ngẫu nhiên có phù hợp phân phối công bố không? | Tần suất, kiểm định thống kê và kiểm tra PRNG |

Một thuật toán có thể đúng ở mọi lần chạy nhưng có hiệu năng biến động lớn. Một thuật toán có thể chạy nhanh trong benchmark nhưng tạo phân phối kết quả sai. Ngược lại, bộ sinh có tần suất đầu ra trông đều không chứng minh thuật toán sử dụng các giá trị đó đúng cách.

Vì thế, hãy đặt câu hỏi kiểm thử trước khi chọn seed, số lần lặp và chỉ số đo.

## 16. Giới hạn của kết luận từ benchmark

Benchmark chỉ quan sát một tập hữu hạn đầu vào, seed và trạng thái môi trường. Kết quả có thể bị ảnh hưởng bởi:

- Cỡ mẫu quá nhỏ.
- Chọn seed sau khi đã nhìn thấy kết quả.
- Chỉ báo cáo lần chạy nhanh nhất.
- Đầu vào không đại diện cho tình huống sử dụng.
- Nhiễu do cache, bộ lập lịch, tải CPU hoặc cấp phát bộ nhớ.
- PRNG có chất lượng hoặc cách lấy mẫu không phù hợp.
- Thay đổi mã nguồn, thư viện hoặc thứ tự gọi RNG.
- Đo lẫn thời gian chuẩn bị dữ liệu và thời gian thuật toán.

Một benchmark có trách nhiệm nên công bố phương pháp sinh dữ liệu, tập seed, số lần lặp, chỉ số tổng hợp và môi trường. Khi có thể, hãy lưu dữ liệu thô để người khác tính lại trung bình, trung vị và phân vị.

Quan trọng nhất, benchmark không thay thế phân tích tiệm cận. Đo thực nghiệm cho biết hành vi trên các kích thước và môi trường đã thử; phân tích lý thuyết giải thích cách chi phí tăng theo kích thước và các điều kiện bảo đảm.

## 17. Quy trình thiết kế thử nghiệm ngẫu nhiên có thể tái hiện

Có thể áp dụng quy trình sau cho một thuật toán ngẫu nhiên:

1. **Xác định câu hỏi:** kiểm tra đúng đắn, đo hiệu năng hay kiểm tra phân phối?
2. **Cố định đầu vào khi cần:** dùng cùng đầu vào để cô lập ảnh hưởng của lựa chọn nội bộ.
3. **Chọn PRNG:** ghi tên thuật toán và thư viện.
4. **Chọn seed trước:** lưu danh sách seed hoặc quy tắc sinh seed.
5. **Tách RNG:** mỗi lần chạy hoặc worker dùng đối tượng/luồng được xác định rõ.
6. **Ghi cấu hình:** đầu vào, tham số, mã nguồn, phiên bản và môi trường.
7. **Chạy kiểm thử hồi quy:** tái hiện các seed đã từng làm lộ lỗi.
8. **Chạy nhiều seed:** thu thập phân phối chi phí thay vì chỉ một lần chạy.
9. **Tổng hợp đúng:** báo cáo trung bình, độ lệch chuẩn, trung vị, phân vị hoặc khoảng tin cậy tùy câu hỏi.
10. **Lưu dữ liệu thô:** giữ seed và kết quả từng lần để có thể tái phân tích.
11. **Nêu giới hạn:** phân biệt kết quả quan sát, cận kỳ vọng và cận xấu nhất.
12. **Lặp lại độc lập:** kiểm tra trên đầu vào và môi trường khác khi cần đánh giá khả năng khái quát.

Nếu phát hiện lỗi, ưu tiên lưu seed và đầu vào tối thiểu để có thể tái hiện. Nếu đo hiệu năng, tránh lựa chọn seed sau khi đã thấy kết quả và không chỉ công bố lần chạy thuận lợi.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Cùng seed thì mọi môi trường đều cho cùng kết quả. | Cần cùng PRNG, cách khởi tạo, phiên bản/API tương thích, đầu vào và thứ tự gọi RNG. |
| Seed cố định làm thuật toán trở thành ngẫu nhiên thật. | PRNG là tất định; seed chỉ chọn trạng thái và chuỗi đầu ra. |
| Một seed cố định đủ kiểm tra thuật toán ngẫu nhiên. | Nó chỉ kiểm tra một đường chạy; cần thêm nhiều seed và phân tích lý thuyết. |
| Seed khác nhau luôn tạo luồng độc lập. | Khác seed không tự chứng minh độc lập; cần cơ chế tách luồng phù hợp. |
| Kết quả benchmark tốt nhất đại diện cho hiệu năng. | Cần báo cáo phân phối hoặc chỉ số tổng hợp phù hợp, không cherry-pick. |
| Kiểm định thống kê vượt qua chứng minh PRNG đúng. | Kiểm định chỉ phát hiện một số sai lệch trong mẫu hữu hạn. |
| Seed của thư viện mô phỏng phù hợp để tạo token bí mật. | Dùng CSPRNG cho dữ liệu cần khó đoán; PRNG mô phỏng không có bảo đảm bảo mật. |
| Cùng seed tổng thể bảo đảm tái hiện chương trình song song. | Lịch tác vụ và thứ tự tiêu thụ RNG cũng có thể ảnh hưởng kết quả. |
| Benchmark thay thế được phân tích độ phức tạp. | Benchmark đo một phạm vi thực nghiệm; phân tích lý thuyết mô tả tăng trưởng và bảo đảm. |

Seed cố định là công cụ quan trọng để tái hiện một lần chạy ngẫu nhiên và biến lỗi khó lặp thành kiểm thử hồi quy. Để kết quả có thể tái hiện, cần lưu cả seed, PRNG, đầu vào, phiên bản, tham số và thứ tự sử dụng RNG. Để đánh giá hiệu năng, cần chạy nhiều seed được chọn trước, lưu dữ liệu thô và báo cáo phân phối phù hợp. Một seed hay một benchmark không chứng minh thuật toán đúng hoặc bảo đảm hiệu năng cho mọi lần chạy; kết luận phải kết hợp kiểm thử, phân tích xác suất và cận lý thuyết.
