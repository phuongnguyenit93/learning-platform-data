# Giới hạn trường hợp xấu nhất của các bảo đảm kỳ vọng

Cấu trúc dữ liệu ngẫu nhiên dùng các lựa chọn ngẫu nhiên để đạt hiệu năng tốt **theo kỳ vọng**. Chẳng hạn, treap thường có chiều cao kỳ vọng `O(log n)`, skip list thường tìm kiếm trong `O(log n)`, và bảng băm với hàm băm ngẫu nhiên phù hợp thường có thao tác kỳ vọng gần `O(1)`. Những kết quả này hữu ích, nhưng chúng không khẳng định mọi lần chạy đều nhanh.

Một lần tung đồng xu có thể tạo ra treap lệch thành một đường thẳng; nhiều khóa có thể rơi vào cùng một bucket; quicksort ngẫu nhiên có thể liên tục chọn pivot ở đầu hoặc cuối dãy. Khi đó thời gian thực thi có thể đạt `O(n)` hoặc `O(n²)`, dù kỳ vọng vẫn tốt.

Bài học thuộc chương **Cấu trúc ngẫu nhiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **giới hạn trường hợp xấu nhất của các bảo đảm kỳ vọng**, gồm mô hình xác suất, phân biệt kỳ vọng với bảo đảm xác suất cao và worst-case, ví dụ từ hash table/treap/skip list/quicksort, mô hình đối thủ, chất lượng nguồn ngẫu nhiên và cách thiết kế phương án dự phòng.

Sau bài học, bạn có thể:

- Viết chính xác một bảo đảm thời gian kỳ vọng theo đầu vào và biến ngẫu nhiên.
- Phân biệt kỳ vọng trên lựa chọn ngẫu nhiên với trung bình trên phân phối đầu vào.
- Giải thích vì sao `O(f(n))` kỳ vọng không đồng nghĩa mỗi lần chạy có thời gian `O(f(n))`.
- Phân biệt expected, high-probability và worst-case guarantee.
- Chỉ ra trường hợp xấu của hash table, treap, skip list và randomized quicksort.
- Phân tích vai trò của adversary, seed, tính độc lập và hàm băm.
- Phân biệt kỳ vọng với amortized analysis.
- Chọn fallback hoặc cấu trúc xác định khi cần giới hạn worst-case.

## 1. Một bảo đảm kỳ vọng thực sự nói điều gì?

Một thuật toán ngẫu nhiên có thể nhận đầu vào cố định `x` nhưng vẫn có nhiều đường chạy, tùy các bit ngẫu nhiên được sinh ra. Gọi:

- `x`: đầu vào, có kích thước `n`.
- `R`: các lựa chọn ngẫu nhiên của thuật toán.
- `T(x,R)`: thời gian chạy khi đầu vào là `x` và kết quả ngẫu nhiên là `R`.

Một bảo đảm thời gian kỳ vọng thường có dạng:

```text
Với mọi đầu vào x có kích thước n:

E_R[T(x, R)] <= c * f(n)

Kỳ vọng chỉ lấy trên các lựa chọn ngẫu nhiên R.
```

Nếu cận đúng với mọi đầu vào và cùng một hằng số phù hợp, ta thường gọi đây là **worst-case expected time**: đối thủ được chọn đầu vào bất kỳ, nhưng thời gian được lấy kỳ vọng theo ngẫu nhiên của thuật toán.

Điều này khác với việc lấy trung bình cả trên đầu vào:

```text
E_X,R[T(X, R)]

Trong đó X cũng là một đầu vào ngẫu nhiên theo một phân phối
được giả định trước.
```

Một kết quả trung bình trên dữ liệu ngẫu nhiên có thể rất tốt nhưng không bảo vệ được trước đầu vào do người dùng hoặc đối thủ cố ý chọn.

### 1.1. Kỳ vọng không phải giới hạn cho từng lần chạy

Giả sử một thao tác có thời gian:

- `1` đơn vị với xác suất `1 - 1/n`.
- `n²` đơn vị với xác suất `1/n`.

Kỳ vọng là:

`E[T] = (1 - 1/n) * 1 + (1/n) * n² = Θ(n)`.

Phần lớn lần chạy chỉ tốn một đơn vị, nhưng vẫn có khả năng nhỏ xảy ra lần chạy tốn `n²`. Kỳ vọng không loại bỏ sự kiện hiếm có chi phí rất lớn.

Một ví dụ khác: nếu thời gian là `O(log n)` với xác suất `1 - 1/n` và `O(n)` với xác suất `1/n`, kỳ vọng vẫn là `O(log n + 1)`, nhưng một lần chạy cụ thể vẫn có thể tốn `O(n)`.

Điều cần nhớ:

- **Expected bound:** giới hạn trung bình theo lựa chọn ngẫu nhiên.
- **Worst-case per execution:** giới hạn cho mọi kết quả ngẫu nhiên có thể xảy ra.

Hai mệnh đề này không tương đương.

### 1.2. Ba mức bảo đảm

| Loại bảo đảm | Phát biểu | Ý nghĩa |
| --- | --- | --- |
| Kỳ vọng | `E[T] = O(f(n))` | Thời gian trung bình theo ngẫu nhiên có cận |
| Xác suất cao | `P(T > c f(n)) <= 1/n^k` | Vượt cận chỉ xảy ra với xác suất rất nhỏ |
| Worst-case | `T <= c f(n)` với mọi kết quả ngẫu nhiên | Không lần chạy nào vượt cận |

Xác suất cao mạnh hơn một bảo đảm kỳ vọng đơn thuần về khả năng kiểm soát đuôi phân phối, nhưng vẫn cho phép một số lần chạy vượt cận. Worst-case là cam kết mạnh nhất.

### 1.3. Từ kỳ vọng sang xác suất cao không tự động

Bất đẳng thức Markov cho biến ngẫu nhiên không âm:

`P(T >= a) <= E[T] / a`.

Nếu `E[T] <= c f(n)`, ta suy ra:

`P(T >= n^k * c f(n)) <= 1/n^k`.

Nhưng cận này cho phép thời gian lớn hơn kỳ vọng một hệ số `n^k`. Nó không chứng minh rằng `T <= O(f(n))` với xác suất `1 - 1/n^k`.

Muốn có cận xác suất cao ở cùng thang `f(n)`, thường cần phân tích mạnh hơn như Chernoff, Azuma hoặc một lập luận tail bound phù hợp. Những công cụ đó cần các giả định về độc lập, biến bị chặn hoặc cấu trúc phụ thuộc; không thể áp dụng tùy ý.

## 2. Bảng băm: kỳ vọng ngắn, va chạm vẫn có thể dồn lại

Bảng băm ánh xạ khóa vào bucket bằng hàm băm `h(key)`. Với chaining, mỗi bucket giữ một danh sách hoặc cấu trúc chứa các khóa có cùng giá trị băm.

Gọi:

- `n`: số khóa.
- `m`: số bucket.
- `α = n/m`: hệ số tải (*load factor*).

Nếu hàm băm phân phối khóa tốt và `α` được giữ ở mức hằng số, số phần tử kỳ vọng trong một bucket là `O(1)`. Vì vậy tìm/chèn/xóa thường có thời gian kỳ vọng `O(1)`.

### 2.1. Giả định phía sau cận kỳ vọng

Một phân tích đơn giản có thể giả định **simple uniform hashing**: mỗi khóa được phân phối đều vào một trong `m` bucket, độc lập với các khóa khác.

Với một khóa truy vấn cố định, số khóa khác rơi vào cùng bucket có kỳ vọng xấp xỉ:

`(n-1)/m = O(α)`.

Nếu `α = O(1)`, số phần tử phải xét kỳ vọng là hằng số.

Trong thực tế, ta thường không có một hàm băm lý tưởng tự nhiên. Phân tích có thể dựa trên một họ hàm băm phổ dụng (*universal hashing*), trong đó với hai khóa phân biệt cố định:

`P(h(x) = h(y)) <= 1/m`.

Xác suất được lấy trên việc chọn ngẫu nhiên hàm băm từ họ đó. Điều kiện “khóa cố định” và “hàm băm được chọn độc lập với tập khóa” rất quan trọng.

### 2.2. Trường hợp xấu nhất

Nếu mọi khóa cùng rơi vào một bucket:

```text
Bucket 0: [k1] -> [k2] -> [k3] -> ... -> [kn]
Bucket 1: []
Bucket 2: []
...
```

Khi đó:

- Tìm khóa ở cuối chuỗi: `O(n)`.
- Xóa khóa phải tìm trong chuỗi: `O(n)`.
- Chèn vẫn có thể `O(1)` nếu thêm đầu danh sách, nhưng truy vấn vẫn suy giảm.

Vì vậy cận worst-case của chaining là `O(n)` cho một thao tác, không phải `O(1)`.

### 2.3. Hệ số tải và resizing

Resizing khi `α` vượt ngưỡng giúp giữ độ dài bucket kỳ vọng ở mức thấp. Tuy nhiên:

- Resizing không tự loại bỏ va chạm nếu nhiều khóa có cùng hash.
- Một bucket vẫn có thể chứa `n` khóa.
- Rehash toàn bộ bảng có thể tốn `O(n)` trong một lần resize.
- Cận cập nhật thường phải kết hợp phân tích kỳ vọng và amortized analysis.

Không nên diễn giải “thao tác hash trung bình `O(1)`” thành “mọi request đều hoàn thành trong thời gian hằng số”.

### 2.4. Open addressing

Với open addressing, mọi khóa nằm trực tiếp trong mảng bucket. Khi vị trí ban đầu đã có khóa, thuật toán dò các vị trí khác theo một quy tắc như linear probing, quadratic probing hoặc double hashing.

Hiệu năng phụ thuộc mạnh vào hệ số tải. Khi bảng gần đầy, số lần dò kỳ vọng tăng nhanh; với mô hình uniform hashing, số lần dò thất bại tăng theo cấp `1/(1-α)`. Khi `α` tiến gần `1`, hằng số này rất lớn.

Trong trường hợp xấu, một dãy dài các ô đã chiếm chỗ buộc thao tác phải dò `O(n)` vị trí. Linear probing còn có hiện tượng *primary clustering*: các cụm ô liên tiếp bị chiếm có xu hướng kéo dài thêm.

## 3. Treap: chiều cao kỳ vọng không phải chiều cao được bảo đảm

Treap kết hợp hai thứ tự:

- Khóa tuân theo tính chất Binary Search Tree.
- Priority ngẫu nhiên tuân theo tính chất heap (min-heap hoặc max-heap, tùy quy ước).

Nếu các priority độc lập, phân phối liên tục và độc lập với khóa, thứ tự priority tạo ra hình dạng tương đương một BST được chèn theo thứ tự ngẫu nhiên đối với một tập khóa cố định.

Với giả định đó:

- Chiều cao kỳ vọng: `O(log n)`.
- Tìm/chèn/xóa kỳ vọng: `O(log n)`.

### 3.1. Một cấu hình xấu

Giả sử các khóa đã sắp tăng:

`1 < 2 < 3 < 4 < 5`.

Nếu priority cũng tăng theo khóa và treap dùng min-heap, gốc là khóa `1`, con phải là `2`, rồi `3`, `4`, `5`:

```text
1
 \
  2
   \
    3
     \
      4
       \
        5
```

Đây là một đường thẳng:

- Chiều cao: `Θ(n)`.
- Tìm một khóa ở cuối: `Θ(n)`.
- Chèn/xóa có thể phải đi qua `Θ(n)` nút.

Nếu priority là các giá trị ngẫu nhiên liên tục độc lập, một thứ tự tăng cụ thể trong `n` priority có xác suất `1/n!`. Sự kiện này rất hiếm, nhưng không phải không thể xảy ra. Cận kỳ vọng không loại bỏ cấu hình đó.

### 3.2. Điều kiện để kỳ vọng đúng

Phân tích treap tiêu chuẩn giả định:

- Tập khóa được cố định độc lập với priority.
- Priority được lấy ngẫu nhiên độc lập.
- Phân phối priority không thiên lệch theo thứ tự khóa.
- Khi priority trùng, có quy tắc tie-break nhất quán.

Nếu priority được sinh từ bộ sinh số giả ngẫu nhiên có seed cố định, một lần chạy cụ thể có một cấu trúc xác định. Kết quả kỳ vọng được hiểu trên mô hình seed ngẫu nhiên phù hợp, không phải lời hứa cho mọi seed.

Nếu đối thủ biết priority hoặc có thể chọn khóa sau khi quan sát hình dạng cây, giả định “tập khóa độc lập với priority” có thể không còn đúng. Khi đó không thể áp dụng nguyên xi phân tích cho tập khóa cố định.

## 4. Skip list: đường tìm kiếm kỳ vọng ngắn, vẫn có thể dài tuyến tính

Skip list là danh sách liên kết nhiều tầng. Một nút xuất hiện ở tầng cao hơn nếu nó được “thăng cấp” bằng một phép thử ngẫu nhiên. Tầng trên bỏ qua nhiều nút, giúp tìm vị trí nhanh.

Với xác suất thăng cấp cố định `p` (thường chọn `p=1/2` hoặc `1/4`) và các quyết định độc lập:

- Số tầng kỳ vọng là `O(log n)`.
- Số bước tìm kiếm kỳ vọng là `O(log n)`.
- Chèn/xóa kỳ vọng là `O(log n)`.
- Bộ nhớ kỳ vọng là `O(n)` nút liên kết qua các tầng.

### 4.1. Trường hợp xấu

Nếu không nút nào được thăng lên tầng cao hơn, skip list chỉ còn danh sách liên kết ở tầng đáy:

```text
Head -> 1 -> 2 -> 3 -> 4 -> 5 -> ... -> n
```

Tìm phần tử cuối phải đi qua `Θ(n)` nút. Tình huống này có xác suất nhỏ khi quyết định thăng cấp độc lập, nhưng vẫn có thể xảy ra.

Một nút được thăng lên nhiều tầng bất thường cũng có thể làm tăng chiều cao cấu trúc. Cận xác suất cao thường kiểm soát chiều cao và đường tìm kiếm, nhưng cận worst-case của một lần chạy vẫn là tuyến tính.

### 4.2. Vai trò của tính độc lập

Nếu quyết định thăng cấp của các nút không độc lập hoặc bộ sinh ngẫu nhiên có chu kỳ/tương quan không phù hợp, phân tích số tầng hình học có thể không còn đúng. Một nguồn ngẫu nhiên kém có thể tạo ra cấu trúc quá thấp hoặc quá cao một cách có hệ thống.

## 5. Randomized quicksort: kỳ vọng tốt nhưng vẫn có thể chia lệch

Randomized quicksort chọn pivot ngẫu nhiên rồi phân hoạch dãy thành các phần nhỏ hơn và lớn hơn pivot.

Với các khóa phân biệt và pivot được chọn ngẫu nhiên độc lập ở mỗi lời gọi:

- Số phép so sánh kỳ vọng là `O(n log n)`.
- Một công thức chính xác cho kỳ vọng số phép so sánh là `2(n+1)H_n - 4n`, với `H_n` là số điều hòa.
- Trường hợp xấu nhất vẫn là `O(n²)`.

### 5.1. Chuỗi pivot xấu

Nếu mỗi lần pivot là phần tử nhỏ nhất hoặc lớn nhất của đoạn đang xử lý, hai nhánh có kích thước `0` và `n-1`:

```text
n
|\
0 n-1
  |\
  0 n-2
    |\
    0 n-3
      ...
```

Số phép so sánh gần:

`(n-1) + (n-2) + ... + 1 = n(n-1)/2 = Θ(n²)`.

Random hóa làm chuỗi pivot xấu ít có khả năng xảy ra với đầu vào cố định, nhưng không biến cận worst-case thành `O(n log n)`.

### 5.2. Dữ liệu có khóa trùng

Phân hoạch hai phía có thể suy giảm khi có nhiều khóa bằng pivot. Dùng three-way partition (nhỏ hơn, bằng, lớn hơn) giúp gom các giá trị bằng nhau vào một vùng và tránh xử lý lặp lại chúng qua nhiều mức đệ quy.

Đây là một cải tiến thuật toán quan trọng, nhưng không xóa bỏ mọi trường hợp worst-case của quicksort ngẫu nhiên.

## 6. Mô hình đối thủ ảnh hưởng đến bảo đảm

Một bảo đảm ngẫu nhiên phải nói rõ ai chọn đầu vào và họ biết gì về các lựa chọn ngẫu nhiên.

### 6.1. Oblivious adversary

Đối thủ chọn toàn bộ đầu vào hoặc chuỗi thao tác **trước khi** thuật toán sinh ngẫu nhiên. Đối thủ không được thay đổi đầu vào dựa trên seed hoặc các lựa chọn ngẫu nhiên đã quan sát.

Nhiều phân tích kỳ vọng cổ điển được chứng minh cho từng đầu vào cố định theo mô hình này.

### 6.2. Adaptive adversary

Đối thủ chọn thao tác tiếp theo dựa trên các kết quả đã quan sát từ những thao tác trước. Điều này có thể tạo ra tương quan giữa trạng thái hiện tại và lịch sử ngẫu nhiên.

Không phải mọi thuật toán ngẫu nhiên đều mất bảo đảm trước adaptive adversary. Một số thuật toán có thể chứng minh cận có điều kiện trên toàn bộ lịch sử trước đó. Nhưng không được mặc định cận cho đầu vào cố định vẫn đúng cho mọi chuỗi thao tác thích nghi.

### 6.3. Adversary biết trạng thái ngẫu nhiên

Nếu đối thủ nhìn thấy seed, priority hoặc hàm băm đang dùng, họ có thể chọn đầu vào để khai thác cấu trúc đó:

- Biết hàm băm: tìm nhiều khóa cùng bucket.
- Biết priority của treap: chọn khóa để tạo thứ tự bất lợi.
- Quan sát cấu trúc skip list: nhắm vào các vùng có ít tầng cao.

Đây là mô hình mạnh hơn. Một thiết kế chỉ dựa trên kỳ vọng với seed bí mật có thể không còn bảo vệ được.

### 6.4. Ví dụ hash flooding

Nếu dịch vụ dùng hàm băm công khai, đối thủ có thể chuẩn bị nhiều khóa va chạm. Khi các khóa dồn vào cùng bucket, thao tác hash table có thể suy giảm từ gần `O(1)` xuống `O(n)`.

Một hàm băm có khóa bí mật (keyed hash) khiến việc tìm va chạm trước khó hơn, nhưng bảo vệ này dựa trên giả định mật mã và việc giữ bí mật seed. Nó không biến hash table thành cấu trúc có worst-case `O(1)` toán học cho mọi tập khóa.

## 7. Nguồn ngẫu nhiên, seed và tính tái lập

Phân tích xác suất giả định các bit ngẫu nhiên có phân phối và mức độc lập phù hợp. Cài đặt thực tế thường dùng PRNG (*Pseudo-Random Number Generator*), tạo dãy giả ngẫu nhiên từ seed.

### 7.1. Seed cố định

Seed cố định rất hữu ích để:

- Tái hiện bug.
- Viết test có kết quả ổn định.
- So sánh hai phiên bản trên cùng một chuỗi lựa chọn ngẫu nhiên.

Nhưng với một seed cố định, cấu trúc tạo ra là xác định. Không thể nói lần chạy đó tự nó được bảo đảm kỳ vọng; cận kỳ vọng là phát biểu trên phân phối seed/bit ngẫu nhiên mà phân tích giả định.

### 7.2. Seed công khai và seed bí mật

- Seed công khai hỗ trợ tái lập, nhưng đối thủ biết seed có thể mô phỏng lựa chọn ngẫu nhiên.
- Seed bí mật có thể ngăn đối thủ chuẩn bị trước một số đầu vào khai thác hash/priority.
- Seed bí mật không thay thế được phân tích worst-case và cần được quản lý an toàn.

### 7.3. Độc lập và bias

Một PRNG có chất lượng không phù hợp, modulo bias khi ánh xạ số ngẫu nhiên vào khoảng, hoặc việc tái sử dụng cùng một số ngẫu nhiên cho nhiều nút có thể phá vỡ giả định độc lập/phân phối đều.

Ví dụ, nếu chọn chỉ số ngẫu nhiên bằng `random_value % n`, phép modulo có thể tạo bias khi miền của `random_value` không chia hết cho `n`. Dùng API lấy số nguyên trong khoảng có xử lý rejection sampling thường an toàn hơn.

Với priority treap, nếu priority có miền hữu hạn, trùng priority có thể xảy ra. Cần tie-break bằng ID duy nhất hoặc sinh khóa ngẫu nhiên đủ rộng; khi phân tích, phải nêu rõ quy tắc xử lý trùng.

## 8. Kỳ vọng và amortized analysis là hai khái niệm khác nhau

Hai kỹ thuật thường được nhắc cùng nhau nhưng trả lời hai câu hỏi khác nhau:

- **Expected analysis:** lấy trung bình trên các lựa chọn ngẫu nhiên.
- **Amortized analysis:** phân bổ tổng chi phí của một chuỗi thao tác cho mỗi thao tác; không cần ngẫu nhiên.

Ví dụ mảng động:

- Một lần append có thể tốn `O(n)` khi phải cấp mảng mới và sao chép.
- Với chiến lược tăng capacity theo cấp số nhân, tổng chi phí của `n` lần append là `O(n)`.
- Chi phí amortized mỗi append là `O(1)`, dù một append riêng lẻ vẫn có worst-case `O(n)`.

Hash table có resizing cũng thường kết hợp cả hai:

- Va chạm được phân tích theo kỳ vọng của hàm băm.
- Chi phí resize được phân tích amortized trên chuỗi thao tác.

Do đó, phát biểu “hash insert là expected amortized `O(1)`” có hai lớp giả định. Nó không phải cam kết worst-case `O(1)` cho từng lần chèn.

## 9. Cách giảm rủi ro trường hợp xấu

Nếu hiệu năng trường hợp xấu có ý nghĩa với SLA, dịch vụ công khai hoặc giới hạn tài nguyên, hãy thiết kế thêm cơ chế bảo vệ.

### 9.1. Dùng fallback xác định

- Hash table: nếu bucket quá dài, chuyển bucket sang balanced search tree hoặc cấu trúc có worst-case tìm kiếm `O(log n)`.
- Quicksort: dùng introsort; nếu độ sâu phân hoạch vượt ngưỡng, chuyển sang heapsort để giữ worst-case `O(n log n)`.
- Treap/skip list: theo dõi chiều cao hoặc độ dài đường tìm; khi vượt ngưỡng, rebuild thành cây cân bằng xác định hoặc cấu trúc có giới hạn rõ.

Fallback cần được phân tích cùng chi phí chuyển đổi. Nếu rebuild xảy ra quá thường xuyên, chi phí phụ có thể trở thành vấn đề mới.

### 9.2. Kiểm soát đầu vào và hệ số tải

- Giữ load factor của hash table trong ngưỡng đã đo.
- Giới hạn kích thước request, số khóa và kích thước khóa.
- Rate limit các client có hành vi tạo quá nhiều va chạm hoặc thao tác tốn kém.
- Giám sát bucket dài bất thường, chiều cao cây và latency p95/p99.
- Rehash bằng seed mới khi có dấu hiệu tấn công, nếu mô hình bảo mật cho phép.

### 9.3. Chọn cấu trúc có worst-case rõ ràng

Nếu hợp đồng yêu cầu thời gian giới hạn cho mọi đầu vào:

- Dùng AVL tree hoặc Red-Black tree cho tìm/chèn/xóa `O(log n)` worst-case.
- Dùng heapsort hoặc introsort có fallback để sắp xếp `O(n log n)` worst-case.
- Dùng cấu trúc chuyên biệt có cận worst-case đã chứng minh thay vì dựa hoàn toàn vào phân phối ngẫu nhiên.

Đổi lại, cấu trúc xác định có thể có hằng số lớn hơn, code phức tạp hơn hoặc throughput trung bình thấp hơn. Quyết định cần dựa trên mức độ quan trọng của tail latency và giới hạn tài nguyên.

## 10. Bảng so sánh bảo đảm

| Cấu trúc/thuật toán | Bảo đảm thường dùng | Trường hợp xấu của một lần chạy |
| --- | --- | --- |
| Hash table với chaining và hashing ngẫu nhiên phù hợp | Thao tác kỳ vọng `O(1+α)` | `O(n)` nếu nhiều khóa cùng bucket |
| Open addressing với uniform hashing và load factor thấp | Số lần dò kỳ vọng nhỏ | `O(n)` khi phải dò một dãy dài |
| Treap với priority độc lập ngẫu nhiên | Chiều cao và thao tác kỳ vọng `O(log n)` | `O(n)` nếu cây thành đường thẳng |
| Skip list với thăng cấp độc lập | Tìm/chèn/xóa kỳ vọng `O(log n)` | `O(n)` nếu cấu trúc chỉ còn tầng đáy |
| Randomized quicksort | So sánh kỳ vọng `O(n log n)` | `O(n²)` nếu pivot liên tục cực trị |
| Balanced BST xác định | Tìm/chèn/xóa `O(log n)` worst-case | Vẫn `O(log n)` theo bất biến cân bằng |

Các cận “bảo đảm thường dùng” phụ thuộc giả định xác suất đã nêu. Không nên tách một cận khỏi giả định về đầu vào, seed, phân phối và mô hình đối thủ.

## 11. Checklist khi đọc một tuyên bố hiệu năng kỳ vọng

Trước khi dùng một cấu trúc ngẫu nhiên trong hệ thống, hãy hỏi:

1. Kỳ vọng được lấy trên biến ngẫu nhiên nào: pivot, hash function, priority, seed hay cả đầu vào?
2. Cận đúng cho mọi đầu vào cố định hay chỉ trung bình theo một phân phối dữ liệu?
3. Các lựa chọn ngẫu nhiên có độc lập và phân phối đúng như chứng minh không?
4. Đối thủ có biết seed hoặc quan sát trạng thái nội bộ không?
5. Bảo đảm là expected, high-probability hay worst-case?
6. Xác suất của sự kiện xấu giảm theo `n` như thế nào?
7. Chi phí lớn nhất của một lần chạy là bao nhiêu?
8. Có fallback hoặc giới hạn tài nguyên khi sự kiện xấu xảy ra không?
9. Có benchmark tail latency và dữ liệu đầu vào bất lợi không?
10. Cần expected amortized hay worst-case cho từng thao tác?

## 12. Những lỗi thường gặp

| Sai lầm | Vì sao sai? | Cách tránh |
| --- | --- | --- |
| Đọc `expected O(log n)` thành mọi lần chạy `O(log n)` | Kỳ vọng không chặn từng kết quả ngẫu nhiên | Nêu riêng expected và worst-case |
| Lấy trung bình trên dữ liệu ngẫu nhiên rồi áp dụng cho input đối kháng | Phân phối đầu vào có thể khác giả định | Phân tích cho mọi input cố định hoặc nêu rõ input model |
| Bỏ qua xác suất của đuôi phân phối | Một sự kiện hiếm vẫn có thể gây latency lớn | Tìm tail bound và đo p95/p99 |
| Cho rằng Markov cho xác suất cao ở cùng cận kỳ vọng | Markov chỉ cho cận yếu theo hệ số | Dùng concentration bound khi đủ giả định |
| Tin hash table luôn `O(1)` | Va chạm có thể dồn thành một bucket | Giữ load factor, bảo vệ hash và có fallback |
| Tin treap luôn cân bằng | Priority có thể tạo thứ tự bất lợi | Hiểu giả định độc lập và theo dõi chiều cao |
| Tin skip list không thể thành danh sách dài | Các phép thăng cấp đều có thể thất bại | Dùng tail analysis và giới hạn/fallback |
| Coi randomized quicksort có worst-case `O(n log n)` | Chuỗi pivot cực trị vẫn có thể xảy ra | Dùng introsort nếu cần cận worst-case |
| Dùng seed cố định nhưng tuyên bố mọi lần chạy ngẫu nhiên | Một seed cố định tạo một đường chạy xác định | Phân biệt test reproducibility với xác suất triển khai |
| Nghĩ keyed hash bảo đảm worst-case `O(1)` | Bí mật làm khó dự đoán, không loại bỏ va chạm về mặt toán học | Kết hợp keyed hash với giới hạn và fallback |
| Nhầm expected với amortized | Một bên lấy trung bình theo randomness, một bên theo chuỗi thao tác | Ghi rõ cả hai lớp phân tích |

## 13. Bài tập vận dụng

**Bài 1 — Định nghĩa.** Với thời gian `T(x,R)`, hãy viết phát biểu worst-case expected `O(f(n))` cho mọi đầu vào cố định `x`.

**Bài 2 — Kỳ vọng.** Một thao tác tốn `1` với xác suất `1-1/n` và `n²` với xác suất `1/n`. Tính kỳ vọng và giải thích vì sao vẫn có lần chạy tốn `n²`.

**Bài 3 — Phân biệt bảo đảm.** Nêu khác biệt giữa expected `O(log n)`, high-probability `O(log n)` và worst-case `O(log n)`.

**Bài 4 — Hash table.** Với chaining, điều gì xảy ra nếu cả `n` khóa cùng bucket? Tại sao cận kỳ vọng `O(1)` không mâu thuẫn với trường hợp này?

**Bài 5 — Treap.** Vì sao priority tăng theo thứ tự khóa có thể tạo treap cao `Θ(n)`? Cận kỳ vọng `O(log n)` dựa trên giả định nào?

**Bài 6 — Skip list.** Mô tả trạng thái skip list chỉ còn tầng đáy và chi phí tìm phần tử cuối.

**Bài 7 — Quicksort.** Nếu pivot luôn là phần tử nhỏ nhất, viết tổng số phép so sánh theo `n` và suy ra độ phức tạp.

**Bài 8 — Đối thủ.** Phân biệt oblivious adversary và adaptive adversary. Vì sao seed công khai có thể làm hash table dễ bị tấn công hơn?

**Bài 9 — Markov.** Nếu `E[T] <= 10n`, Markov cho cận nào đối với `P(T >= 100n)`? Cận này có chứng minh `T=O(n)` cho mọi lần chạy không?

**Bài 10 — Kỳ vọng và amortized.** Vì sao append vào dynamic array có thể có worst-case `O(n)` nhưng amortized `O(1)` mà không cần ngẫu nhiên?

**Bài 11 — Fallback.** Đề xuất cách giữ worst-case `O(n log n)` cho một triển khai quicksort ngẫu nhiên.

**Bài 12 — Chọn cấu trúc.** Một dịch vụ công khai cần latency có giới hạn trước input do người dùng tùy ý chọn. Bạn sẽ cân nhắc gì trước khi chọn hash table hoặc treap?

<details>
<summary>Gợi ý đáp án</summary>

1. `max_x E_R[T(x,R)] <= c*f(n)` với mọi đầu vào có kích thước `n` (hoặc tương đương: với mọi `x`, `E_R[T(x,R)] <= c*f(n)`).
2. `E[T]=(1-1/n)*1+(1/n)*n²=Θ(n)`. Sự kiện tốn `n²` vẫn có xác suất `1/n`, nên kỳ vọng không loại bỏ nó.
3. Expected giới hạn trung bình; high-probability giới hạn xác suất vượt một cận; worst-case giới hạn mọi kết quả ngẫu nhiên.
4. Bucket thành danh sách dài `n`, tìm/xóa có thể `O(n)`. Kỳ vọng được lấy trên hàm băm ngẫu nhiên dưới giả định phân phối; nó không khẳng định mọi hàm băm đều tốt.
5. Priority tăng theo khóa làm root là khóa nhỏ nhất rồi các nút nối thành một nhánh. Cận kỳ vọng cần tập khóa cố định độc lập với priority ngẫu nhiên độc lập và không thiên lệch.
6. Mọi nút chỉ có liên kết tầng thấp nhất, tạo danh sách liên kết; tìm phần tử cuối cần `Θ(n)` bước.
7. `(n-1)+(n-2)+...+1=n(n-1)/2=Θ(n²)`.
8. Oblivious chọn toàn bộ input trước khi biết randomness; adaptive chọn thao tác tiếp theo dựa trên lịch sử. Seed công khai cho phép chuẩn bị khóa va chạm với hàm băm đã biết.
9. `P(T>=100n) <= E[T]/(100n) <= 10n/(100n)=0.1`. Đây không phải bảo đảm mọi lần chạy đều tuyến tính; nó vẫn cho phép xác suất 10% vượt ngưỡng.
10. Một lần resize có thể sao chép `n` phần tử, nhưng tăng capacity theo cấp số nhân khiến tổng số lần sao chép qua `n` append là `O(n)`. Chia tổng chi phí cho số thao tác được amortized `O(1)`.
11. Theo dõi độ sâu phân hoạch; nếu vượt ngưỡng tỷ lệ với `log n`, chuyển đoạn còn lại sang heapsort. Đây là ý tưởng của introsort và giữ worst-case `O(n log n)`.
12. Xác định adversary model, tail latency và worst-case SLA; dùng keyed hash nhưng có fallback bucket tree hoặc balanced BST; giữ load factor, giới hạn input, giám sát bucket/height; cân nhắc cấu trúc xác định nếu cần cận cho từng thao tác.

</details>

## 14. Ghi nhớ

**Bảo đảm kỳ vọng là một phát biểu xác suất, không phải lời hứa cho mọi lần chạy.** Cần phân biệt kỳ vọng theo randomness của thuật toán với trung bình trên một phân phối đầu vào; phân biệt expected với high-probability và worst-case; đồng thời nêu rõ giả định về tính độc lập, seed và mô hình đối thủ.

Hash table có thể gặp bucket dài, treap có thể thành đường thẳng, skip list có thể chỉ còn tầng đáy và randomized quicksort có thể chia lệch đến `Θ(n²)`. Những trường hợp đó không phủ nhận cận kỳ vọng, nhưng cho thấy giới hạn của nó. Nếu tail latency hoặc chống input đối kháng là yêu cầu cứng, hãy dùng tail bound phù hợp, kiểm soát đầu vào, giám sát cấu trúc, thêm fallback xác định hoặc chọn cấu trúc có worst-case được chứng minh. Luôn ghi rõ bảo đảm là expected, expected amortized, high-probability hay worst-case.
