# Dãy vô hạn và điều kiện tiêu thụ hữu hạn

Một dãy có thể chứa **vô hạn phần tử** mà chương trình vẫn trả về kết quả **hữu hạn** hay không? Câu trả lời là **có**, nếu chương trình chỉ yêu cầu một lượng dữ liệu có thể tính được trong thời gian hữu hạn và mô hình thực thi hỗ trợ tạo phần tử **theo nhu cầu**. Ví dụ, lấy năm số tự nhiên đầu tiên không đòi hỏi phải xây dựng toàn bộ tập số tự nhiên.

~~~haskell
take 5 [1..]
-- [1,2,3,4,5]
~~~

Đây là một ý tưởng quan trọng của **Functional Programming**: ta có thể mô tả *nguồn dữ liệu không có điểm kết thúc* rồi hợp thành các phép biến đổi thuần, trong khi **phần tiêu thụ (consumer)** quyết định cần đánh giá đến đâu. Tuy nhiên, chỉ viết "lazy" hoặc thêm một hàm "take" **không đủ** để mọi biểu thức trên dãy vô hạn kết thúc. Cần hiểu chính xác sự phụ thuộc giữa nguồn, phép biến đổi và câu hỏi mà người dùng đặt ra.

Bài thuộc chương **Đánh giá và tính lười** của module **FUNCTIONAL_PROGRAMMING**. Sau khi học, bạn có thể:

- Phân biệt **dãy vô hạn về mặt mô tả** với **dãy đã được vật chất hóa trong bộ nhớ**.
- Giải thích cách **lazy evaluation**, **call-by-need** và **iterator/generator** hỗ trợ lấy tiền tố hữu hạn.
- Xác định điều kiện để một consumer kết thúc trên dãy vô hạn, kể cả khi có **map**, **filter**, **takeWhile**, **fold**, **scan** hoặc các phép toán toàn dãy.
- Phát hiện trường hợp *không tạo ra phần tử tiếp theo*, thao tác cần biết cả dãy, hay bị giữ bộ nhớ quá mức.
- Áp dụng mô hình này trong Haskell và ngôn ngữ đa phong cách như Python/TypeScript.

## 1. "Dãy vô hạn" thực sự là gì?

Một **dãy hữu hạn** có số lượng phần tử xác định, chẳng hạn:

~~~text
[1, 2, 3, 4, 5]
~~~

Một **dãy vô hạn** có thể được mô tả bằng quy tắc tạo phần tử tiếp theo mà không cần giới hạn cuối:

~~~text
1, 2, 3, 4, 5, 6, 7, ...
~~~

Để xử lý dãy vô hạn bằng máy có bộ nhớ hữu hạn, không thể tạo sẵn và lưu toàn bộ các phần tử. Thay vào đó, chương trình lưu **mô tả phép sinh** và chỉ tính phần tiếp theo khi có yêu cầu.

Ví dụ, dãy các số lẻ dương có thể được mô tả như sau:

\[
a_n = 2n + 1,\qquad n=0,1,2,\ldots
\]

Một consumer yêu cầu bốn phần tử đầu tiên sẽ nhận **[1, 3, 5, 7]**. Các phần tử phía sau chỉ có tính chất *có thể sinh thêm*; ta không cần tính chúng để trả lời yêu cầu này.

Điểm phân biệt:

| Khái niệm | Ý nghĩa | Có cần giữ toàn bộ dãy? |
| --- | --- | --- |
| **Nguồn vô hạn** | Quy tắc có thể tiếp tục tạo phần tử không giới hạn | Không |
| **Tiền tố hữu hạn** | n phần tử đầu của nguồn | Chỉ n phần tử nếu giữ kết quả |
| **Luồng sinh theo nhu cầu** | Mỗi yêu cầu lấy phần tử sẽ kích hoạt một bước tính toán | Không nhất thiết |
| **Vật chất hóa toàn bộ** | Chuyển tất cả phần tử thành danh sách/mảng đầy đủ | Không khả thi với dãy vô hạn |

Dãy vô hạn có thể xuất hiện ngay cả trong hệ thống có dữ liệu thực tế hữu hạn tại từng thời điểm. Ví dụ, luồng sự kiện từ cảm biến, nhật ký truy cập hoặc tin nhắn có **thời điểm bắt đầu nhưng chưa biết khi nào kết thúc**. Chúng thường được coi như luồng không giới hạn, dù trong một phiên chạy cụ thể số sự kiện đã đến luôn hữu hạn.

## 2. Đánh giá nghiêm ngặt và đánh giá lười

Trong **đánh giá nghiêm ngặt** (*strict/eager evaluation*), các đối số hoặc biểu thức thường được tính trước khi gọi hàm sử dụng chúng. Nếu phải xây dựng xong một danh sách vô hạn trước khi cắt lấy năm phần tử, chương trình sẽ không bao giờ tới bước cắt.

Trong **đánh giá không nghiêm ngặt** (*non-strict evaluation*), chương trình có thể trì hoãn những phần chưa cần thiết. Haskell dùng cơ chế **call-by-need**: một biểu thức trì hoãn được đánh giá khi cần và kết quả thường được **chia sẻ** để tránh tính lại cùng biểu thức.

Mô hình yêu cầu từng phần:

~~~text
consumer: "Tôi cần 3 phần tử"
            |
            v
nguồn: sinh 1 -> sinh 2 -> sinh 3 -> dừng yêu cầu
            |
            +--> 4, 5, 6, ... chưa cần đánh giá
~~~

Điểm mấu chốt là **cần đánh giá bao nhiêu để quan sát được kết quả yêu cầu**, không phải khai báo nguồn dài bao nhiêu.

### 2.1. Haskell và dãy vô hạn

Trong Haskell, danh sách có thể được tạo và tiêu thụ theo nhu cầu:

~~~haskell
take 5 [1..]
-- [1,2,3,4,5]

take 4 (repeat 7)
-- [7,7,7,7]

take 6 (cycle [1,2])
-- [1,2,1,2,1,2]

take 5 (iterate (*2) 1)
-- [1,2,4,8,16]
~~~

- **[1..]** biểu diễn dãy số tăng liên tục từ 1.
- **repeat 7** tạo dòng vô hạn cùng một giá trị.
- **cycle [1,2]** lặp lại các phần tử của một danh sách không rỗng; **cycle []** không tạo được một dãy lặp hợp lệ và gây lỗi khi bị đánh giá.
- **iterate (*2) 1** tạo lần lượt **1, 2, 4, 8, ...**, mỗi phần tử dùng kết quả từ phần tử trước.

Ta cũng có thể định nghĩa đệ quy một dãy vô hạn:

~~~haskell
ones :: [Integer]
ones = 1 : ones

take 5 ones
-- [1,1,1,1,1]
~~~

Toán tử **(:)** tạo một nút danh sách gồm phần tử đầu và phần còn lại. Phần còn lại là một mô tả chưa cần mở hết, nên có thể xây dựng từng nút khi consumer yêu cầu.

### 2.2. "Thuần" và "lười" là hai tính chất khác nhau

**Tính thuần (purity)** nói về việc kết quả phụ thuộc đầu vào và có gây tác dụng phụ quan sát được không. **Tính lười (laziness)** nói về *thời điểm* biểu thức được thực hiện. Hai tính chất không đồng nhất:

- **Haskell** ưu tiên hàm thuần và sử dụng đánh giá không nghiêm ngặt.
- **Elm** thiên về thuần hàm nhưng đánh giá chủ yếu nghiêm ngặt.
- **Python/JavaScript** đa phong cách, các biểu thức thông thường chủ yếu eager, nhưng có thể dùng **generator/iterator** để sinh dữ liệu theo nhu cầu.

Ví dụ, một generator Python có thể đọc tệp hoặc gửi yêu cầu mạng khi được tiêu thụ. Nó vẫn **lazy theo cách sinh phần tử** nhưng thao tác có thể **không thuần**. Ngược lại, một hàm cộng hai số có thể **thuần nhưng eager**.

## 3. Ba điều kiện để tiêu thụ hữu hạn một dãy vô hạn

Với một chuỗi xử lý gồm nguồn, các phép biến đổi và consumer, một kết quả hữu hạn có thể được tạo sau thời gian hữu hạn khi **đồng thời** thỏa các điều kiện sau.

### Điều kiện 1: Nguồn và phép biến đổi hỗ trợ cung cấp dữ liệu từng phần

Thay vì xây dựng toàn bộ dữ liệu trước, các phép xử lý ở đường đi đến consumer phải có khả năng tạo phần cần thiết mà chưa cần duyệt hết nguồn. Các hàm như **map** thường có tính chất này; **sort**, **reverse** trên dãy vô hạn nói chung không.

### Điều kiện 2: Consumer chỉ yêu cầu một lượng thông tin hữu hạn có thể xác định được

Consumer có thể:

- yêu cầu đúng **n** phần tử qua **take n**;
- yêu cầu phần tử thứ **k** với **k hữu hạn**;
- dừng khi đã có một **chứng cứ hữu hạn**, ví dụ tìm thấy số thỏa điều kiện hoặc tìm thấy phần tử vi phạm một mệnh đề.

Nếu consumer muốn **đếm toàn bộ**, **tính tổng toàn bộ**, **lấy phần tử cuối** hoặc **sắp xếp toàn bộ** dãy vô hạn, thông thường sẽ không có thời điểm kết thúc.

### Điều kiện 3: Mỗi kết quả cần thiết được tính sau số bước hữu hạn

Đây là điều kiện thường bị bỏ quên. Một consumer chỉ đòi một phần tử vẫn có thể chờ mãi nếu bộ lọc tìm kiếm một phần tử **không bao giờ xuất hiện**, hoặc phép tính cho phần tử tiếp theo tự đệ quy vô hạn.

Tính chất "để có mỗi phần tử đầu ra, chương trình chỉ cần một lượng công việc hữu hạn" thường được gọi là **tính sản sinh (productivity)**.

~~~haskell
take 3 (filter even [1..])
-- [2,4,6]  -- mỗi số chẵn tiếp theo xuất hiện sau số bước hữu hạn

-- Không chạy biểu thức dưới đây để chờ kết quả:
-- take 1 (filter (<0) [1..])
-- Không có số âm trong nguồn [1..], nên filter không sinh được phần tử đầu.
~~~

Không thể suy ra tính kết thúc chỉ từ việc consumer mang tên **take**: ta phải xem *đường đi để sinh ra từng phần tử mà take cần*.

## 4. Khi các phép biến đổi tạo được tiền tố hữu hạn

Các phép biến đổi như **map**, **zipWith** và **scanl** có thể sản sinh kết quả dần dần khi hàm biến đổi cho mỗi bước kết thúc.

### 4.1. map: biến đổi từng phần tử

~~~haskell
take 5 (map (^2) [1..])
-- [1,4,9,16,25]
~~~

Để tính năm số chính phương đầu tiên, **map** chỉ cần năm số từ nguồn. Mỗi phần tử đầu ra phụ thuộc vào đúng một phần tử đầu vào tương ứng.

Tuy nhiên, nếu hàm được map **không kết thúc** trên một giá trị cần quan sát, phép biến đổi cũng không thể tạo giá trị đó. Việc dựng được *cấu trúc danh sách* chưa đồng nghĩa đã tính xong *giá trị* của từng phần tử.

### 4.2. zipWith: kết hợp các nguồn theo vị trí

~~~haskell
take 5 (zipWith (+) [1..] (repeat 10))
-- [11,12,13,14,15]
~~~

Để có năm giá trị đầu, **zipWith** yêu cầu một lượng hữu hạn từ mỗi nguồn. Nếu một nguồn hữu hạn, kết quả zip sẽ dừng khi không còn cặp phần tử để kết hợp.

### 4.3. scanl: giữ trạng thái tích lũy

~~~haskell
take 5 (scanl (+) 0 [1..])
-- [0,1,3,6,10]
~~~

Khác **fold**, **scanl** tạo ra cả giá trị khởi đầu và trạng thái sau mỗi lần cập nhật:

~~~text
nguồn:             1     2     3     4     5 ...
                   |     |     |     |
scanl (+) 0:    0 -> 1 -> 3 -> 6 -> 10 -> ...
consumer:          lấy 5 trạng thái đầu
~~~

Ở ví dụ trên, **take 5** cần seed và bốn bước cập nhật, không cần biết tổng của toàn bộ dãy. Hàm cập nhật cần tính được từng trạng thái khi được yêu cầu.

### 4.4. Sinh dãy Fibonacci bằng phép đệ quy lười

~~~haskell
fibs :: [Integer]
fibs = 0 : 1 : zipWith (+) fibs (tail fibs)

take 10 fibs
-- [0,1,1,2,3,5,8,13,21,34]
~~~

Ở đây, mỗi phần tử mới được cộng từ hai phần tử trước. **fibs** tự tham chiếu nhưng vẫn sản sinh được từng phần tử vì có **hai giá trị đầu rõ ràng** (0 và 1), còn các bước tiếp theo chỉ phụ thuộc vào các phần tử đã có.

Không phải cứ định nghĩa đệ quy là tạo được dãy vô hạn có thể dùng:

~~~haskell
bad :: [Integer]
bad = bad

-- Không chạy:
-- head bad
-- Biểu thức không thể tạo được phần tử đầu tiên.
~~~

**ones** và **fibs** có cấu trúc bảo đảm tạo phần tử tiếp theo; **bad** chỉ lặp lại chính phép tính chưa hoàn thành. Đây là khác biệt giữa **dãy vô hạn có khả năng sản sinh** và **phép tính không kết thúc**.

## 5. take, takeWhile và "điểm dừng" khác nhau

Một **giới hạn theo số lượng** như **take 5** có yêu cầu rõ ràng: đủ năm phần tử thì dừng. Một **giới hạn theo điều kiện** như **takeWhile p** phải chờ đến lúc gặp giá trị đầu tiên khiến **p** sai.

~~~haskell
take 5 [1..]
-- [1,2,3,4,5]

takeWhile (<6) [1..]
-- [1,2,3,4,5]

take 4 (drop 10 [1..])
-- [11,12,13,14]
~~~

**takeWhile (<6)** có thể kết thúc vì sau các giá trị 1 đến 5, nguồn sinh **6**, làm điều kiện sai. **take 4 (drop 10 [1..])** cần bỏ mười phần tử, rồi lấy bốn phần tử tiếp theo; tổng công việc vẫn hữu hạn.

Một điều kiện có vẻ "đơn giản" không có nghĩa sẽ tìm được điểm dừng:

~~~haskell
-- Không chạy biểu thức này để mong nhận một danh sách hữu hạn:
-- takeWhile (>0) [1..]
-- Mọi phần tử đều > 0, nên kết quả vẫn là dãy vô hạn.
~~~

Điều đó **không có nghĩa** không thể lấy một phần của kết quả trên:

~~~haskell
take 5 (takeWhile (>0) [1..])
-- [1,2,3,4,5]
~~~

Vì consumer ngoài cùng chỉ cần năm phần tử, nó không yêu cầu **takeWhile** chứng minh rằng điều kiện sẽ sai ở một thời điểm nào đó.

Để phát hiện một phép toán có thể dừng hay không, hãy hỏi: **Consumer cần bao nhiêu giá trị? Muốn tạo các giá trị đó, mỗi phép biến đổi phải đọc bao nhiêu phần tử đầu vào?**

## 6. filter: consumer hữu hạn vẫn có thể chờ vô hạn

**filter** chỉ phát ra phần tử thỏa điều kiện. Một lần phát phần tử có thể cần bỏ qua rất nhiều phần tử đầu vào.

~~~haskell
take 4 (filter even [1..])
-- [2,4,6,8]

take 3 (filter (>100) [1..])
-- [101,102,103]
~~~

Hai biểu thức trên kết thúc vì mỗi phần tử cần tìm đều xuất hiện tại một **vị trí hữu hạn** trong nguồn. Ngược lại:

~~~haskell
-- Không chạy để chờ đầu ra:
-- take 1 (filter (<0) [1..])
-- Không có phần tử nào thỏa điều kiện.
~~~

Ở trường hợp cuối, consumer đòi **một** kết quả nhưng filter phải đọc mãi mà không bao giờ gặp số âm. Bộ lọc **không sản sinh được kết quả đầu tiên**. Cơ chế lazy không thể giải quyết sự thiếu vắng dữ liệu.

### 6.1. Thứ tự các phép toán làm đổi ý nghĩa giới hạn

~~~haskell
take 3 (filter even [1..])
-- [2,4,6] -- lấy 3 số chẵn từ nguồn vô hạn

filter even (take 3 [1..])
-- [2]     -- lọc 3 phần tử đầu của nguồn
~~~

**take sau filter** giới hạn *số đầu ra phù hợp*, nhưng có thể phải khảo sát rất nhiều phần tử. **take trước filter** giới hạn *số phần tử nguồn được xem*, nhờ đó bảo đảm không đọc thêm dữ liệu sau ngân sách đã đặt, đổi lại có thể nhận ít hơn số kết quả mong muốn.

~~~haskell
filter (<0) (take 100 [1..])
-- []  -- đã xét hữu hạn 100 phần tử và biết không có kết quả trong phạm vi đó
~~~

Kết quả **[]** chỉ có ý nghĩa **không tìm thấy trong 100 phần tử đầu**, chứ không chứng minh một nguồn khác không bao giờ xuất hiện kết quả về sau. Đây là sự khác nhau giữa **kết luận trên một cửa sổ hữu hạn** và **kết luận toàn cục trên dãy vô hạn**.

## 7. Tìm kiếm và logic đoản mạch: khi nào có bằng chứng hữu hạn?

Một số hàm như **any**, **all**, **find** có thể kết thúc sớm khi gặp phần tử đủ để kết luận.

| Câu hỏi | Bằng chứng giúp dừng sớm | Nếu không có bằng chứng |
| --- | --- | --- |
| **any p**: có ít nhất một phần tử thỏa p? | Một phần tử **p = True** | Có thể phải duyệt mãi |
| **all p**: mọi phần tử thỏa p? | Một phần tử **p = False** để trả **False** | Có thể phải duyệt mãi để chứng minh **True** |
| **find p**: phần tử đầu thỏa p là gì? | Một phần tử thỏa p | Có thể phải duyệt mãi nếu không tìm thấy |
| **takeWhile p** | Một phần tử làm p sai khiến danh sách kết quả kết thúc | Nếu mọi phần tử đều thỏa, kết quả là vô hạn |

~~~haskell
any (>100) [1..]
-- True -- gặp 101 sau hữu hạn bước

all (<100) [1..]
-- False -- gặp 100 sau hữu hạn bước

-- Không chạy để mong kết quả hữu hạn:
-- all (>0) [1..]
-- Trả True đòi xác nhận mọi phần tử; không thể kết thúc bằng cách duyệt.
~~~

**Short-circuit** (đoản mạch) đặc biệt hiệu quả với cấu trúc lười khi phần còn lại của dãy có thể **không được yêu cầu**. Ví dụ:

~~~haskell
foldr (||) False (True : repeat False)
-- True
~~~

Ở bước đầu tiên, phép **True || phần_còn_lại** đã đủ để trả **True**; nhờ biểu thức thứ hai của **(||)** không cần được đánh giá, phần đuôi vô hạn không bị duyệt. Cùng một **foldr** sẽ không trả kết quả nếu phép kết hợp đòi biết toàn bộ đuôi:

~~~haskell
-- Không chạy để chờ kết quả:
-- foldr (+) 0 [1..]
-- Tổng vô hạn không có điểm kết thúc trong kiểu số thông thường.
~~~

Vì vậy, câu trả lời cho "foldr có chạy được trên dãy vô hạn không?" là **phụ thuộc hàm gấp có thể trả kết quả mà không yêu cầu toàn bộ đối số phía sau hay không**, chứ không chỉ phụ thuộc tên foldr.

## 8. Những thao tác cần cả dãy thường không thể kết thúc

Các phép sau không phù hợp nếu yêu cầu **kết quả cuối cùng** trên một dãy vô hạn thông thường:

~~~haskell
-- Các biểu thức dưới đây không trả kết quả trong thời gian hữu hạn:
-- length [1..]
-- last [1..]
-- sum [1..] :: Integer
-- reverse [1..]
-- sort [1..]  -- nếu đã import Data.List (sort)
~~~

Để trả lời **length**, phải xác định điểm cuối; **last** phải tìm phần tử cuối; **sum** cần tổng toàn bộ; **reverse** cần biết đâu là phần tử cuối để tạo phần tử đầu. Với **sort**, để chắc chắn phần tử đầu tiên là nhỏ nhất cũng thường phải xét hết nguồn, vì một phần tử nhỏ hơn có thể xuất hiện bất cứ lúc nào.

So sánh:

~~~haskell
sum (take 5 [1..])
-- 15

last (take 5 [1..])
-- 5

reverse (take 5 [1..])
-- [5,4,3,2,1]
~~~

Trong cả ba ví dụ này, **take** đã thu hẹp dữ liệu vào một danh sách hữu hạn **trước khi** phép toán toàn dãy hoạt động.

Một quy tắc thực hành là: **Nếu thao tác cần biết "toàn bộ", "cuối cùng" hoặc "nhỏ nhất trong mọi phần tử", hãy xác định xem đã có một ranh giới hữu hạn hay chưa.**

## 9. Ngôn ngữ đa phong cách: generator cũng giúp lấy hữu hạn

Haskell hỗ trợ danh sách lười ở cấp ngữ nghĩa ngôn ngữ. **Python** và **JavaScript/TypeScript** thường tính biểu thức eager, nhưng có **generator** phát phần tử khi được yêu cầu. Đây là cách đem cùng mô hình *nguồn không giới hạn, consumer hữu hạn* vào các ngôn ngữ đa phong cách.

### 9.1. Python: itertools.count và islice

~~~python
from itertools import count, islice

def squares():
    for n in count(1):
        yield n * n

first_five = list(islice(squares(), 5))
print(first_five)  # [1, 4, 9, 16, 25]
~~~

**count(1)** có thể tạo số tự nhiên không giới hạn; **yield** cung cấp từng số chính phương; **islice(..., 5)** chỉ yêu cầu năm phần tử. **list** ở ngoài cùng vẫn vật chất hóa kết quả, nhưng kết quả đó chỉ có năm phần tử.

Nếu dùng **list(squares())** trên generator không giới hạn, quá trình sẽ tiếp tục tiêu thụ, cấp phát bộ nhớ và không hoàn thành bình thường.

Generator Python không tự bảo đảm tính thuần: nếu thân generator đọc đồng hồ, sửa dữ liệu dùng chung hoặc gọi API, các hiệu ứng xảy ra khi consumer kéo phần tử. Vì vậy, **thời điểm phát sinh tác dụng phụ** có thể phụ thuộc cách tiêu thụ.

### 9.2. TypeScript: một nguồn vô hạn và consumer có giới hạn

~~~typescript
function* naturals(): Generator<number> {
  let current = 1;
  while (true) {
    yield current;
    current++;
  }
}

function take<T>(source: Iterable<T>, count: number): T[] {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError("count must be a non-negative safe integer");
  }

  const iterator = source[Symbol.iterator]();
  const result: T[] = [];

  try {
    for (let i = 0; i < count; i++) {
      const next = iterator.next();
      if (next.done) break;
      result.push(next.value);
    }
  } finally {
    iterator.return?.();
  }

  return result;
}

console.log(take(naturals(), 5));
// [1, 2, 3, 4, 5]
~~~

Trong ví dụ này:

1. **naturals()** tạo một đối tượng generator. Thân generator chưa cần chạy vô hạn ngay tại thời điểm tạo đối tượng.
2. Mỗi lần consumer gọi **iterator.next()**, generator tiếp tục đến **yield** tiếp theo.
3. **take** gọi tối đa **count** lần để lấy các phần tử mong muốn; nó không đòi sinh phần tử thứ sáu.
4. **iterator.return?.()** cho phép đóng iterator nếu có hỗ trợ. Đây là thao tác cần cân nhắc khi generator dùng tài nguyên; việc đóng có thể kích hoạt các đoạn **finally** trong generator.

Khác với một danh sách Haskell có thể được chia sẻ và đánh giá theo nhu cầu, nhiều generator là **iterator có trạng thái, tiêu thụ một lần**. Nếu cùng một generator đã cung cấp năm phần tử, lần đọc tiếp theo thường bắt đầu ở phần tử thứ sáu. Hãy tạo generator mới khi cần đọc lại từ đầu.

Ngoài ra, **number** của JavaScript chỉ biểu diễn chính xác mọi số nguyên trong một giới hạn an toàn. Nguồn **naturals** ở trên minh họa sự không giới hạn về **số bước sinh theo mô hình**, nhưng sau khi vượt **Number.MAX_SAFE_INTEGER** thì các phép tăng không còn biểu diễn chính xác mọi số nguyên. Nếu ứng dụng cần số nguyên lớn chính xác, hãy dùng **bigint** và kiểm tra các giới hạn tài nguyên thực tế.

## 10. Tiêu thụ hữu hạn chưa chắc dùng ít bộ nhớ

**Không tạo sẵn toàn bộ dãy** thường là lợi thế, nhưng không đồng nghĩa mọi pipeline lazy đều có bộ nhớ hằng số.

Các nguyên nhân phổ biến:

- **Giữ tham chiếu đến phần đầu của dãy** trong khi đã đánh giá sâu vào phần đuôi; các giá trị trước có thể tiếp tục được giữ sống.
- **Tích lũy biểu thức trì hoãn** (*thunks*) mà không ép kết quả số trung gian đúng lúc.
- **Gom mọi phần tử đã phát** vào một danh sách/mảng hoặc cache không có giới hạn.
- **Trạng thái của mỗi bước tăng kích thước**, chẳng hạn liên tục sao chép lịch sử vào trạng thái mới.
- **Nguồn sinh nhanh hơn consumer** trong một pipeline có bộ đệm không giới hạn.

### 10.1. Thunks khi gấp trên danh sách hữu hạn

Haskell dùng đánh giá lười, nên **foldl** với phép tính số học có thể tạo chuỗi biểu thức trì hoãn lớn nếu không được ép đánh giá phù hợp. Với tập hữu hạn lớn, **foldl'** từ **Data.List** thường là lựa chọn thực tế để buộc tính trạng thái tích lũy tới dạng đủ nghiêm ngặt sau mỗi bước:

~~~haskell
import Data.List (foldl')

total :: Integer
total = foldl' (+) 0 (take 1000000 [1..])
-- 500000500000
~~~

**foldl'** giúp kiểm soát thunks của bộ tích lũy trong ví dụ hữu hạn này, nhưng **không khiến một phép fold cần đi hết nguồn vô hạn trở nên có thể kết thúc**:

~~~haskell
-- Không chạy để chờ kết quả:
-- foldl' (+) (0 :: Integer) [1..]
~~~

Muốn nhận **các kết quả trung gian** thay vì một tổng cuối cùng, có thể xem **scanl/scanl'**. Nhưng nếu giữ toàn bộ kết quả scan trong RAM, chi phí lưu lịch sử vẫn tăng theo số trạng thái đã tạo.

### 10.2. Streaming phải gắn với quản lý tốc độ và tài nguyên

Trong hệ thống xử lý sự kiện thực tế, consumer có thể chậm hơn nguồn. Khi đó cần quy định **backpressure**, giới hạn bộ đệm, chính sách bỏ/bù dữ liệu hoặc cách lưu trữ ra ngoài. Generator thuần túy dạng kéo (*pull*) có thể tự nhiên giới hạn tốc độ theo người tiêu thụ; nhưng một nguồn bất đồng bộ dạng đẩy (*push*) cần thêm cơ chế điều tiết.

Với số lượng phần tử cần lấy là **n**, nguồn sinh và hàm biến đổi mỗi bước có chi phí **O(1)**:

| Cách tiêu thụ | Thời gian cho n kết quả | Bộ nhớ giữ kết quả |
| --- | --- | --- |
| **take n** rồi lưu thành danh sách/mảng | O(n), nếu mỗi kết quả tạo được trong O(1) | O(n) |
| Lặp qua n phần tử và xử lý ngay | O(n), nếu mỗi kết quả tạo được trong O(1) | Có thể O(1) bộ nhớ phụ |
| **filter** rồi lấy n kết quả | Phụ thuộc số phần tử phải quét để có n kết quả | Phụ thuộc bộ đệm và cách lưu |
| **sort** toàn bộ nguồn vô hạn | Không có giới hạn thời gian hoàn tất tổng quát | Không phù hợp để vật chất hóa toàn bộ |

Các giá trị O(n) ở đây là giả định cho **trạng thái kích thước cố định** và phép sinh hữu hạn cho từng phần tử. Nếu mỗi bước ngày càng đắt, hoặc phải duyệt hàng triệu phần tử để tìm một kết quả sau bộ lọc, thời gian thực tế có thể lớn hơn nhiều.

## 11. Đệ quy, fold và tính sản sinh: cùng cú pháp nhưng khác khả năng kết thúc

Khi thiết kế dãy vô hạn bằng FP, có hai loại kết quả cần phân biệt:

**Kết quả ở dạng luồng**: có thể liên tục phát phần tử mà không kết thúc toàn bộ quá trình.

~~~haskell
take 5 (scanl (+) 0 [1..])
-- [0,1,3,6,10]
~~~

**Kết quả là một giá trị cuối**: thường đòi xử lý xong toàn bộ dữ liệu để trả lời.

~~~haskell
-- Không chạy để chờ tổng cuối:
-- foldl (+) 0 [1..]
~~~

Ngay cả **foldr** chỉ có thể kết thúc sớm nếu hàm kết hợp không đòi giá trị của toàn bộ phần đuôi trong trường hợp đang xét. Trong khi đó, **scanl** có thể phát từng trạng thái; consumer cần chịu trách nhiệm quyết định bao nhiêu trạng thái là đủ.

Điều này liên hệ trực tiếp với các khái niệm FP:

- **Hàm thuần** giúp mỗi bước sinh có thể được suy luận từ đầu vào và trạng thái đã biết, không phụ thuộc tác dụng phụ ẩn.
- **Dữ liệu bất biến** làm việc chia sẻ tiền tố và trạng thái trung gian dễ dự đoán hơn.
- **Hàm bậc cao** như map/filter/take cho phép ghép pipeline thay vì viết một vòng lặp xử lý mọi mối quan tâm cùng lúc.
- **Đệ quy** mô tả quy tắc tạo phần tử, nhưng cần bảo đảm cấu trúc đệ quy có thể phát đầu ra.
- **Lazy evaluation** quyết định khi nào cần tính phần tiếp theo.
- **Functor/Monad** là các phép trừu tượng về biến đổi và hợp thành phép tính trong ngữ cảnh; bản thân chúng **không tự bảo đảm** việc một pipeline vô hạn sẽ kết thúc. Cách quản lý I/O, lỗi và tác dụng phụ vẫn là vấn đề riêng.

Sử dụng phong cách FP trong một ngôn ngữ đa phong cách có thể đạt được nhiều lợi ích tương tự bằng generator, đối tượng bất biến và lớp biên xử lý I/O, nhưng người viết phải chủ động giữ ranh giới tác dụng phụ và kiểm soát vòng đời iterator.

## 12. Các ngộ nhận thường gặp

| Nhận định | Sửa lại cho chính xác |
| --- | --- |
| "Dãy vô hạn bắt buộc phải chiếm bộ nhớ vô hạn ngay khi khai báo." | Nguồn lazy/iterator có thể chỉ lưu quy tắc sinh và trạng thái hiện tại. |
| "Có take n là biểu thức chắc chắn kết thúc." | Chỉ đúng nếu mỗi phần tử được yêu cầu có thể tạo xong trong hữu hạn bước. |
| "filter chỉ là bỏ phần tử nên không thể chạy mãi." | filter có thể quét vô hạn để tìm một phần tử không tồn tại. |
| "takeWhile luôn trả một danh sách hữu hạn." | Nếu điều kiện không bao giờ sai, kết quả có thể tiếp tục vô hạn. |
| "Lười nghĩa là chương trình không thực hiện phép tính." | Phép tính được **trì hoãn** đến khi cần, không bị xóa bỏ. |
| "Generator JavaScript/Python luôn thuần." | Generator vẫn có thể gây I/O, thay đổi trạng thái hoặc phụ thuộc đồng hồ. |
| "Lazy mặc định tiết kiệm bộ nhớ." | Cache, thunks, giữ tham chiếu đầu dãy và bộ đệm có thể tăng bộ nhớ đáng kể. |
| "foldr luôn xử lý được dãy vô hạn." | Chỉ một số hàm kết hợp có thể trả kết quả mà không cần đánh giá toàn bộ đuôi. |
| "Đã sinh được năm phần tử thì sẽ sinh được mọi phần tử khác." | Một bước sau đó vẫn có thể không kết thúc hoặc phát sinh lỗi. |

## 13. Bài thực hành: xác định biểu thức nào kết thúc

### Bài 1 — Phân loại

Giả sử các phép toán số học trên phần tử cần quan sát đều kết thúc. Hãy cho biết biểu thức nào trả kết quả hữu hạn, biểu thức nào không:

~~~haskell
-- A
take 4 (map (*3) [1..])

-- B
take 2 (filter (>1000) [1..])

-- C
take 2 (filter (<0) [1..])

-- D
sum (take 4 [1..])

-- E
last [1..]

-- F
any (==7) [1..]

-- G
all (>0) [1..]
~~~

**Lời giải:**

| Biểu thức | Kết thúc? | Kết quả / Lý do |
| --- | --- | --- |
| A | Có | **[3,6,9,12]** |
| B | Có | **[1001,1002]**; phải quét hơn 1.000 phần tử nhưng là hữu hạn |
| C | Không | Không có số âm nào trong **[1..]** |
| D | Có | **10**; đã giới hạn nguồn còn bốn phần tử |
| E | Không | Dãy không có phần tử cuối |
| F | Có | **True**; tìm thấy số 7 |
| G | Không | Muốn chứng minh mọi phần tử dương bằng cách duyệt phải kiểm tra mãi |

### Bài 2 — Đổi thứ tự phép toán

Tính và giải thích sự khác biệt:

~~~haskell
take 3 (filter odd [1..])
filter odd (take 3 [1..])
~~~

**Lời giải:** kết quả lần lượt là **[1,3,5]** và **[1,3]**. Biểu thức đầu lấy ba số lẻ; biểu thức sau chỉ kiểm tra ba phần tử đầu của nguồn.

### Bài 3 — Scan trên nguồn vô hạn

Cho **scanl (+) 0 [1..]**. Vì sao **take 6** trả được kết quả? Kết quả là gì, đã tiêu thụ bao nhiêu số từ nguồn?

**Lời giải:** **[0,1,3,6,10,15]**. Có một trạng thái seed **0** và năm trạng thái cập nhật; vì vậy chỉ cần **năm phần tử** đầu vào là **1, 2, 3, 4, 5**.

### Bài 4 — Khắc phục pipeline không kết thúc

Pipeline sau muốn biết có số âm trong **100 số tự nhiên dương đầu tiên** hay không:

~~~haskell
-- Không chạy:
-- any (<0) [1..]
~~~

**Lời giải:** giới hạn phạm vi trước khi tìm kiếm:

~~~haskell
any (<0) (take 100 [1..])
-- False
~~~

Đây là kết luận **trong phạm vi 100 phần tử**, có ý nghĩa kiểm toán và thời gian hoàn tất rõ ràng. Nếu cần kết luận cho mọi số tự nhiên dương, phải dùng **lập luận toán học** về định nghĩa của dãy thay vì cố duyệt vô hạn.

### Bài 5 — Thiết kế consumer có ngân sách

Một ứng dụng đọc luồng sự kiện không có ngày kết thúc. Nó muốn phát cảnh báo nếu gặp giá trị âm, nhưng phải đưa ra trạng thái **"chưa thấy"** sau tối đa 10.000 sự kiện. Nêu cách làm.

**Gợi ý:** dùng một consumer duyệt tối đa 10.000 sự kiện, dừng sớm nếu có một giá trị âm; nếu hết ngân sách, trả kết quả **"không tìm thấy trong 10.000 sự kiện đã xét"**. Không diễn giải trạng thái này thành **"chắc chắn không bao giờ có sự kiện âm"**. Trong môi trường bất đồng bộ, có thể cần bổ sung **timeout**, hủy tác vụ và backpressure để giới hạn thời gian chờ thực tế.

## 14. Checklist khi áp dụng vào thiết kế phần mềm

Trước khi ghép một pipeline với nguồn vô hạn hoặc không biết điểm kết thúc, hãy tự trả lời:

1. **Nguồn sinh thế nào?** Có thực sự tạo phần tử theo nhu cầu, hay đã vật chất hóa trước khi consumer nhận?
2. **Để có một phần tử đầu ra cần đọc bao nhiêu đầu vào?** Có khả năng quét mãi mà không tìm thấy kết quả không?
3. **Điểm dừng của consumer là gì?** Số lượng, thời gian, chứng cứ logic, hay kết thúc luồng?
4. **Thao tác nào đòi cả dãy?** Có reverse, sort, length, last, fold lấy tổng cuối hoặc phép tổng hợp tương đương trước điểm giới hạn không?
5. **Bộ nhớ sẽ bị giữ ở đâu?** Tham chiếu đến đầu luồng, cache, thunks, lịch sử scan và hàng đợi có được giới hạn không?
6. **Hiệu ứng nằm ở đâu?** Nếu generator đọc dữ liệu hoặc gọi API, việc dừng sớm, chạy lại và xử lý lỗi có ý nghĩa gì?
7. **Kết quả được phát biểu đúng phạm vi chưa?** "Không có trong 100 phần tử đầu" khác với "không tồn tại trong toàn bộ dãy".

Dãy vô hạn **không phải phép màu tạo dữ liệu vô hạn trong RAM**: đó là một mô tả có thể mở rộng từng bước. Chương trình kết thúc khi **nhu cầu của consumer hữu hạn** và **mọi phần cần thiết có thể tính xong trong hữu hạn bước**. Hiểu cả hai điều kiện này mới cho phép kết hợp tính lười, hàm thuần, đệ quy và các phép biến đổi dữ liệu một cách an toàn, có thể suy luận và đo lường được.
