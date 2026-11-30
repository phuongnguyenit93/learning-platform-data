# So sánh cây hậu tố với mảng hậu tố theo bộ nhớ và phép truy vấn

Khi cần tìm một mẫu chuỗi bên trong một văn bản lớn, có hai cấu trúc chỉ mục kinh điển: **cây hậu tố** (*suffix tree*) và **mảng hậu tố** (*suffix array*). Cả hai sắp xếp hoặc tổ chức mọi hậu tố của văn bản để biến nhiều truy vấn tìm chuỗi con thành thao tác trên chỉ mục đã xây dựng trước.

Hai cấu trúc có cùng mục tiêu nhưng khác cách biểu diễn. Cây hậu tố là một cây nén, cho phép đi theo các ký tự của mẫu và tìm vùng lá tương ứng. Mảng hậu tố chỉ lưu các vị trí bắt đầu của hậu tố theo thứ tự từ điển; tìm mẫu bằng tìm kiếm nhị phân trên dãy vị trí đó. Mảng hậu tố thường gọn và thân thiện với cache hơn. Cây hậu tố có thể trả lời một số truy vấn trực tiếp và nhanh hơn, nhưng cần nhiều con trỏ, nút và chi phí cấp phát.

Bài học thuộc chương **Trie và chỉ mục chuỗi** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **so sánh cây hậu tố với mảng hậu tố theo bộ nhớ và phép truy vấn**, gồm cách biểu diễn, xây dựng, tìm mẫu, đếm và liệt kê vị trí xuất hiện, LCP, truy vấn lặp lại, giới hạn cập nhật và lựa chọn theo workload.

Sau bài học, bạn có thể:

- Phân biệt suffix trie, suffix tree nén, suffix array và LCP array.
- Giải thích vì sao suffix tree có kích thước tuyến tính nhưng vẫn tốn bộ nhớ thực tế lớn.
- Giải thích mảng hậu tố lưu vị trí bắt đầu của các hậu tố thay vì sao chép toàn bộ hậu tố.
- So sánh thời gian xây dựng và bộ nhớ của hai cấu trúc.
- Phân tích tìm mẫu, đếm số lần xuất hiện và liệt kê vị trí xuất hiện.
- Dùng LCP array để tìm chuỗi con lặp dài nhất và đếm chuỗi con phân biệt.
- Nhận biết vai trò của sentinel, Unicode và đơn vị ký tự.
- Chọn cấu trúc theo số lượng truy vấn, loại truy vấn, bộ nhớ và nhu cầu cập nhật.

## 1. Bài toán chỉ mục chuỗi

Cho văn bản `T` có độ dài `n`. Ta muốn trả lời nhiều truy vấn về một mẫu chuỗi `P` có độ dài `m`:

- `P` có xuất hiện trong `T` không?
- `P` xuất hiện ở những vị trí nào?
- `P` xuất hiện bao nhiêu lần?
- Hai hậu tố của `T` có chung tiền tố dài bao nhiêu?
- Chuỗi con lặp dài nhất trong `T` là gì?
- Có bao nhiêu chuỗi con khác nhau trong `T`?

Nếu quét trực tiếp văn bản cho từng truy vấn, một lần tìm mẫu đơn giản tốn tối đa `O(nm)` trong cách so khớp ngây thơ. Khi có nhiều truy vấn trên cùng một văn bản, ta có thể trả chi phí xây dựng chỉ mục một lần rồi tái sử dụng.

Gọi `n` là độ dài văn bản, `m` là độ dài mẫu, `k` là số lần mẫu xuất hiện. Hai cấu trúc trong bài đều xây dựng chỉ mục trên tập tất cả hậu tố:

```text
T = banana

Các hậu tố:
0: banana
1: anana
2: nana
3: ana
4: na
5: a
```

Mỗi hậu tố là một chuỗi bắt đầu tại một vị trí của văn bản và kéo dài đến cuối văn bản.

## 2. Cây hậu tố (suffix tree)

Cây hậu tố là một **trie nén của tất cả hậu tố** của văn bản. Trie thông thường tạo một cạnh cho mỗi ký tự; suffix tree gộp các đường đi liên tiếp chỉ có một nhánh thành một cạnh mang nhãn là một đoạn con của văn bản.

### 2.1. Vì sao cần nén?

Nếu tạo trie riêng cho mọi hậu tố, số ký tự được lưu có thể là:

`n + (n-1) + ... + 1 = n(n+1)/2 = O(n²)`.

Đây là suffix trie chưa nén, có thể cần bộ nhớ bậc hai.

Suffix tree nén các đường đi một nhánh. Thay vì sao chép chuỗi trên mỗi cạnh, một cạnh thường lưu hai chỉ số `[start, end)` trỏ vào văn bản gốc:

```text
edge.label = T[start:end]

Nhãn cạnh được tham chiếu từ văn bản,
không cần tạo một bản sao chuỗi mới.
```

Với văn bản kết thúc bằng một ký hiệu kết thúc duy nhất không xuất hiện ở nơi khác (sentinel), suffix tree có số nút và cạnh `O(n)`. Có `n+1` lá nếu tính cả hậu tố bắt đầu tại sentinel; số nút trong cũng bị chặn tuyến tính.

### 2.2. Vai trò của sentinel

Một hậu tố có thể là tiền tố của hậu tố khác. Ví dụ trong văn bản `banana`, hậu tố `ana` là tiền tố của `anana`. Thêm một sentinel duy nhất như `$` vào cuối văn bản:

`banana$`

giúp mọi hậu tố kết thúc bằng ký hiệu riêng và mỗi hậu tố tương ứng với một lá riêng trong suffix tree.

Sentinel phải:

- Không xuất hiện trong dữ liệu gốc.
- Có thứ tự nhất quán với bảng chữ cái mà thuật toán dùng.
- Được loại khỏi kết quả khi báo vị trí hoặc chuỗi con của văn bản ban đầu.

Nếu bảng chữ cái cho phép mọi giá trị byte hoặc mọi code point, cần biểu diễn sentinel bằng một giá trị ngoài miền dữ liệu, hoặc chuyển ký tự thành số nguyên và dành riêng một mã kết thúc.

### 2.3. Tìm mẫu trong suffix tree

Để tìm mẫu `P`:

1. Bắt đầu ở gốc.
2. Chọn cạnh bắt đầu bằng ký tự tiếp theo của `P`.
3. So sánh các ký tự của `P` với nhãn cạnh.
4. Nếu có ký tự không khớp hoặc thiếu cạnh, mẫu không xuất hiện.
5. Nếu đọc hết `P`, mẫu xuất hiện; vị trí bắt đầu của các lần xuất hiện nằm ở các lá trong cây con của vị trí khớp.

Mẫu có thể kết thúc **giữa nhãn cạnh**. Không cần mẫu kết thúc đúng tại một nút. Nếu toàn bộ mẫu khớp với một phần đầu của nhãn cạnh, mọi lá bên dưới cạnh đó đều đại diện cho hậu tố bắt đầu bằng mẫu.

Ví dụ:

```text
Mẫu P = "ana"

Đi từ root theo các cạnh có nhãn khớp:
    "a" -> "na..."

Khi đã đọc hết "ana", các hậu tố thuộc vùng này
đều có tiền tố "ana".
```

### 2.4. Chi phí truy vấn

Nếu tra cạnh ở mỗi nút có chi phí `O(1)` trung bình (ví dụ dictionary theo ký tự), tìm một mẫu độ dài `m` tốn `O(m)` thời gian. Nếu danh sách cạnh được lưu có thứ tự và phải tìm nhánh bằng tìm kiếm nhị phân, chi phí chọn cạnh phụ thuộc bậc nút, thường có thêm hệ số `O(log σ)` với bảng chữ cái kích thước `σ`.

Sau khi tìm được vị trí khớp:

- Chỉ kiểm tra tồn tại: `O(m)`.
- Đếm số lần xuất hiện: `O(m)` nếu mỗi nút duy trì sẵn số lá trong cây con; nếu không, phải duyệt các lá hoặc tính số lá.
- Liệt kê `k` vị trí: `O(m+k)` nếu duyệt cây con và xuất mỗi lá một lần.

Các chi phí trên giả định cấu trúc nút đã được xây dựng và các cạnh dùng chỉ số vào văn bản thay vì sao chép chuỗi nhãn.

## 3. Mảng hậu tố (suffix array)

Mảng hậu tố lưu các vị trí bắt đầu của mọi hậu tố, được sắp xếp theo thứ tự từ điển. Nó không lưu bản sao của từng hậu tố.

Với `T = banana`, các hậu tố theo thứ tự từ điển:

| Hạng | Vị trí bắt đầu | Hậu tố |
| ---: | ---: | --- |
| 0 | 5 | `a` |
| 1 | 3 | `ana` |
| 2 | 1 | `anana` |
| 3 | 0 | `banana` |
| 4 | 4 | `na` |
| 5 | 2 | `nana` |

Vì vậy:

`SA = [5, 3, 1, 0, 4, 2]`

### 3.1. Bất biến thứ tự

Với `SA[i]` là vị trí bắt đầu của hậu tố ở hạng `i`, dãy phải thỏa:

`T[SA[0]:] < T[SA[1]:] < ... < T[SA[n-1]:]`

theo thứ tự từ điển.

Điểm quan trọng: mỗi phần tử của SA chỉ là một **chỉ số nguyên**. Khi so sánh hoặc truy vấn, ta truy cập văn bản gốc từ vị trí đó.

### 3.2. Tìm mẫu bằng tìm kiếm nhị phân

Các hậu tố bắt đầu bằng cùng mẫu `P` nằm liên tiếp trong suffix array. Lý do là thứ tự từ điển nhóm mọi chuỗi có cùng tiền tố vào một khoảng liên tục.

Ta tìm:

- `left`: vị trí đầu tiên mà hậu tố không nhỏ hơn `P` theo phép so sánh tiền tố.
- `right`: vị trí đầu tiên mà hậu tố lớn hơn vùng bắt đầu bằng `P`.

Các lần xuất hiện nằm trong đoạn `SA[left:right]`.

Vì tìm hai biên bằng binary search, số bước là `O(log n)`. Mỗi phép so sánh hậu tố với mẫu có thể cần đọc tối đa `m` ký tự, nên cách tìm kiếm cơ bản tốn:

`O(m log n)`.

Đếm số lần xuất hiện chỉ cần lấy:

`k = right - left`.

Liệt kê vị trí xuất hiện cần xuất các giá trị trong `SA[left:right]`, thêm `O(k)` thời gian. Các vị trí này đang theo thứ tự từ điển của hậu tố, không phải thứ tự tăng theo vị trí trong văn bản; nếu cần sắp theo văn bản, phải sắp thêm `k` vị trí.

### 3.3. LCP array

**LCP** (*Longest Common Prefix*) là độ dài tiền tố chung dài nhất của hai chuỗi.

LCP array thường được định nghĩa:

`LCP[i] = LCP(T[SA[i-1]:], T[SA[i]:])`

với `LCP[0] = 0`.

Ví dụ:

| `i` | `SA[i]` | Hậu tố | `LCP[i]` với hậu tố trước |
| ---: | ---: | --- | ---: |
| 0 | 5 | `a` | 0 |
| 1 | 3 | `ana` | 1 |
| 2 | 1 | `anana` | 3 |
| 3 | 0 | `banana` | 0 |
| 4 | 4 | `na` | 0 |
| 5 | 2 | `nana` | 2 |

`LCP = [0, 1, 3, 0, 0, 2]`.

LCP array bổ sung thông tin về mức độ giống nhau giữa các hậu tố kề nhau. Nó giúp trả lời các bài toán chuỗi con lặp và có thể tăng tốc tìm kiếm mẫu khi kết hợp với kỹ thuật LCP-aware binary search.

### 3.4. Tìm kiếm có dùng LCP

Binary search cơ bản có thể so sánh lại nhiều ký tự đầu của mẫu ở mỗi bước. Một cách triển khai nâng cao lưu số ký tự đã khớp giữa mẫu và hai hậu tố ở biên tìm kiếm; LCP giữa các hậu tố giúp suy ra một phần so sánh ở điểm giữa.

Với cách tìm kiếm LCP-aware thích hợp, số ký tự phải kiểm tra có thể giảm xuống mức `O(m + log n)` cho một truy vấn, thay vì lặp lại tối đa `m` ký tự ở mỗi bước. Cần cài đặt đúng việc duy trì LCP tại hai biên; chỉ có một LCP array nhưng vẫn dùng binary search ngây thơ thì không tự động đạt cận này.

LCP array cũng có thể kết hợp với RMQ (*Range Minimum Query*) để lấy LCP của hai hậu tố bất kỳ sau tiền xử lý. Nếu `rank[i]` là hạng của hậu tố bắt đầu tại `i`, thì LCP giữa hai hậu tố là giá trị nhỏ nhất trong một đoạn LCP array nằm giữa hai hạng đó.

## 4. Xây dựng hai cấu trúc

Gọi `n` là độ dài văn bản (chưa tính sentinel).

| Chỉ mục | Cách xây dựng thường gặp | Thời gian xây dựng | Bộ nhớ chỉ mục |
| --- | --- | --- | --- |
| Suffix tree | Ukkonen hoặc thuật toán tuyến tính tương đương | `O(n)` với bảng chữ cái nguyên và cấu trúc chuyển cạnh phù hợp | `O(n)` từ máy |
| Suffix array | Prefix doubling, SA-IS hoặc thuật toán sắp xếp hậu tố khác | Prefix doubling `O(n log n)` với radix/counting sort; `O(n log² n)` với comparison sort; SA-IS `O(n)` cho alphabet nguyên | `O(n)` số nguyên |
| LCP array | Kasai sau khi có SA | `O(n)` | `O(n)` số nguyên |

Các cận tuyến tính phụ thuộc giả định về bảng chữ cái và cách biểu diễn chuyển cạnh. Nếu mỗi nút suffix tree dùng dictionary tổng quát, chi phí băm và cấp phát thực tế vẫn đáng kể.

### 4.1. Prefix doubling cho suffix array

Ý tưởng là sắp các hậu tố theo tiền tố có độ dài tăng gấp đôi:

1. Ban đầu, xếp hạng mỗi vị trí theo ký tự đầu tiên.
2. Ở vòng có độ dài `k`, sắp theo cặp hạng `(rank[i], rank[i+k])`.
3. Gán hạng mới cho các cặp khác nhau.
4. Tăng `k` gấp đôi cho đến khi mọi hậu tố có hạng riêng.

Nếu sắp cặp bằng comparison sort, mỗi vòng tốn `O(n log n)` và có `O(log n)` vòng, cho tổng `O(n log² n)`. Nếu dùng radix/counting sort cho các khóa nguyên, mỗi vòng có thể đạt `O(n)`, tổng `O(n log n)`.

### 4.2. Kasai xây dựng LCP

Sau khi có SA, Kasai xây dựng LCP trong `O(n)`:

- Tạo `rank[position]` là hạng của hậu tố bắt đầu tại vị trí đó.
- Duyệt vị trí văn bản từ trái sang phải.
- So sánh hậu tố hiện tại với hậu tố đứng ngay trước nó trong SA.
- Tận dụng việc LCP ở vị trí kế tiếp giảm nhiều nhất một ký tự sau khi bỏ ký tự đầu.

Thuật toán không so sánh lại từ đầu mọi cặp hậu tố; biến `h` được giữ lại giữa các vòng nên tổng số lần tăng/giảm `h` là tuyến tính.

## 5. Bộ nhớ: vì sao suffix array thường gọn hơn?

Cả suffix tree nén và suffix array đều có kích thước tiệm cận `O(n)`, nhưng số byte thực tế khác nhau đáng kể.

### 5.1. Bộ nhớ của suffix tree

Một suffix tree thường cần:

- Một nút lá cho mỗi hậu tố.
- Các nút trong để phân nhánh.
- Danh sách hoặc map cạnh ở mỗi nút.
- Con trỏ đến cha/con hoặc cấu trúc liên kết tương đương.
- Hai chỉ số `start/end` cho mỗi nhãn cạnh nếu nhãn tham chiếu văn bản.
- Metadata như số lá trong cây con, suffix link hoặc các trường hỗ trợ truy vấn tùy biến thể.

Số nút/cạnh là `O(n)`, nhưng mỗi nút có nhiều trường và con trỏ. Với triển khai dùng đối tượng cấp phát riêng, overhead allocator, alignment và hash map có thể lớn hơn đáng kể so với kích thước ký tự gốc.

Không nên sao chép toàn bộ nhãn cạnh thành chuỗi độc lập: cách làm đó có thể làm mất lợi thế tuyến tính và tiêu tốn bộ nhớ bậc hai. Nên lưu nhãn bằng đoạn `[start,end)` của văn bản.

### 5.2. Bộ nhớ của suffix array

Suffix array cơ bản cần `n` số nguyên chỉ vị trí bắt đầu. Nếu dùng chỉ số 32-bit khi `n` nằm trong miền biểu diễn, riêng SA chiếm xấp xỉ `4n` byte. Nếu chỉ số 64-bit, xấp xỉ `8n` byte.

Nếu lưu thêm LCP array cùng độ rộng chỉ số:

- SA: khoảng `4n` byte với số nguyên 32-bit.
- LCP: khoảng `4n` byte.
- Tổng hai mảng: khoảng `8n` byte, chưa tính văn bản và cấu trúc phụ.

Đây là ước lượng cho mảng số nguyên đóng gói liên tục như typed array hoặc vector trong ngôn ngữ hệ thống. Một `list[int]` của Python có overhead con trỏ và đối tượng số nguyên lớn hơn nhiều.

### 5.3. Bảng so sánh bộ nhớ

| Thành phần | Suffix tree nén | Suffix array |
| --- | --- | --- |
| Đại diện mỗi hậu tố | Lá trong cây | Một số nguyên trong SA |
| Nhãn cạnh | Tham chiếu đoạn văn bản | Không có nhãn cạnh |
| Liên kết cấu trúc | Nhiều con trỏ/map con | Hai mảng liên tục là đủ cho SA + LCP |
| Số nút/giá trị | `O(n)` nhưng hằng số lớn | `O(n)` số nguyên |
| Metadata truy vấn | Có thể lưu số lá, suffix link, depth | Có thể thêm LCP, RMQ, rank |
| Locality | Thường phân tán do nút và con trỏ | Tốt hơn nhờ mảng liên tục |
| Overhead cấp phát | Thường cao | Thường thấp |

### 5.4. Ví dụ ước lượng

Giả sử văn bản có `n = 1.000.000` đơn vị và dùng chỉ số 32-bit:

| Thành phần | Kích thước gần đúng |
| --- | ---: |
| Suffix array | 4 MB |
| LCP array | 4 MB |
| SA + LCP | 8 MB |

Con số này chưa gồm văn bản gốc, rank tạm thời khi xây dựng, RMQ hoặc vùng nhớ của chương trình. Suffix tree cũng chỉ cần `O(n)` từ máy, nhưng nhiều con trỏ và đối tượng cho mỗi nút khiến số byte thực tế phụ thuộc mạnh vào triển khai và thường lớn hơn nhiều.

Đây là lý do suffix array thường được ưu tiên khi văn bản lớn và giới hạn RAM chặt.

## 6. So sánh truy vấn chính

Gọi:

- `n`: độ dài văn bản.
- `m`: độ dài mẫu.
- `k`: số lần xuất hiện của mẫu.
- `σ`: kích thước bảng chữ cái.

Bảng dưới giả định suffix tree có cấu trúc tra cạnh hiệu quả; suffix array dùng binary search cơ bản trừ khi ghi rõ LCP-aware.

| Truy vấn | Suffix tree | Suffix array |
| --- | --- | --- |
| Kiểm tra mẫu có xuất hiện | `O(m)` với tra cạnh `O(1)` | `O(m log n)` cơ bản; có thể `O(m+log n)` với LCP-aware |
| Đếm số lần xuất hiện | `O(m)` nếu lưu số lá mỗi cây con | `O(m log n)` cơ bản qua hai biên; lấy độ rộng khoảng |
| Liệt kê `k` vị trí | `O(m+k)` | `O(m log n+k)` cơ bản |
| Chuỗi con lặp dài nhất | Duyệt nút trong, theo độ sâu | `O(n)` từ max LCP |
| Đếm chuỗi con phân biệt | Có thể suy ra từ độ dài đường đi/nhãn cạnh | `O(n)` từ SA + LCP |
| LCP của hai hậu tố bất kỳ | LCA trong suffix tree sau tiền xử lý | RMQ trên LCP array sau tiền xử lý |

Không có một cột thắng tuyệt đối. Suffix tree có lợi khi cần nhiều loại truy vấn dựa trên cây con và có thể trả lời bằng cách đi theo mẫu. Suffix array có lợi khi muốn lưu chỉ mục nhỏ, quét tuần tự hoặc dùng LCP/RMQ cho truy vấn chuyên biệt.

### 6.1. Tồn tại và đếm số lần xuất hiện

Với suffix tree, sau khi tìm vị trí khớp của `P`, nếu cây con có `k` lá thì `P` xuất hiện `k` lần. Nếu lưu số lá ở mỗi nút, đếm chỉ cần đọc số đó.

Với suffix array, tất cả hậu tố bắt đầu bằng `P` nằm trong khoảng `[left,right)`. Số lần xuất hiện là:

`k = right - left`.

SA vì thế trả lời truy vấn đếm rất thuận tiện sau khi tìm hai biên.

### 6.2. Liệt kê vị trí xuất hiện

Suffix tree duyệt các lá dưới vị trí khớp và lấy chỉ số bắt đầu của mỗi hậu tố. Nếu có `k` lần xuất hiện, chi phí xuất kết quả là `O(k)`.

Suffix array lấy các chỉ số `SA[left:right]`. Chúng được sắp theo thứ tự từ điển của hậu tố, không theo vị trí xuất hiện trong văn bản. Nếu cần danh sách vị trí tăng dần, cần sắp `k` chỉ số, tốn `O(k log k)`.

### 6.3. Chuỗi con lặp dài nhất

Hai hậu tố kề nhau trong SA có LCP lớn nhất sẽ cho một chuỗi con lặp dài nhất:

`longest_repeated_length = max(LCP)`.

Với `banana`, `max(LCP)=3`; một chuỗi con lặp dài nhất là `ana`.

Trong suffix tree, chuỗi con lặp tương ứng với đường từ gốc đến một nút trong có ít nhất hai lá bên dưới. Độ sâu theo ký tự của nút trong sâu nhất cho độ dài chuỗi con lặp dài nhất.

### 6.4. Đếm chuỗi con phân biệt

Văn bản độ dài `n` có tổng cộng `n(n+1)/2` chuỗi con không rỗng nếu tính cả các lần lặp theo vị trí.

Với suffix array và LCP, số chuỗi con phân biệt là:

```text
distinct_substrings
    = n(n+1)/2 - sum(LCP[i], i=0..n-1)
```

Mỗi hậu tố đóng góp các tiền tố không rỗng. Những tiền tố đã xuất hiện ở hậu tố đứng trước được đếm trong LCP, nên trừ tổng LCP sẽ loại các bản sao.

Với `banana`, `n=6` và tổng LCP là `6`:

`6*7/2 - 6 = 15` chuỗi con phân biệt.

## 7. Cài đặt suffix array và LCP bằng Python

Đoạn mã sau dùng **prefix doubling với comparison sort** để minh họa. Nó không phải thuật toán xây dựng nhanh nhất: độ phức tạp là `O(n log² n)`. Trong ứng dụng lớn, nên dùng SA-IS, radix/counting sort hoặc thư viện đã được tối ưu.

### 7.1. Xây dựng suffix array

Ý tưởng là sắp các hậu tố theo tiền tố có độ dài tăng gấp đôi:

1. Ban đầu, xếp hạng mỗi vị trí theo ký tự đầu tiên.
2. Ở vòng có độ dài `k`, sắp theo cặp hạng `(rank[i], rank[i+k])`.
3. Gán hạng mới cho các cặp khác nhau.
4. Tăng `k` gấp đôi cho đến khi mọi hậu tố có hạng riêng.

```python
def build_suffix_array(text: str) -> list[int]:
    n = len(text)
    if n == 0:
        return []

    sa = list(range(n))
    rank = [ord(char) for char in text]
    width = 1

    while width < n:
        def sort_key(start: int):
            second = rank[start + width] if start + width < n else -1
            return (rank[start], second)

        sa.sort(key=sort_key)

        new_rank = [0] * n
        for i in range(1, n):
            previous = sa[i - 1]
            current = sa[i]

            previous_key = (
                rank[previous],
                rank[previous + width] if previous + width < n else -1,
            )
            current_key = (
                rank[current],
                rank[current + width] if current + width < n else -1,
            )
            new_rank[current] = (
                new_rank[previous] + (current_key != previous_key)
            )

        rank = new_rank
        if rank[sa[-1]] == n - 1:
            break
        width *= 2

    return sa
```

Thuật toán không tạo chuỗi con `text[i:]` cho từng hậu tố, nên tránh việc sao chép tổng cộng `O(n²)` ký tự. Nó chỉ sắp các cặp hạng nguyên.

### 7.2. Xây dựng LCP bằng Kasai

```python
def build_lcp(text: str, sa: list[int]) -> list[int]:
    n = len(text)
    if n == 0:
        return []

    rank = [0] * n
    for order, start in enumerate(sa):
        rank[start] = order

    lcp = [0] * n
    matched = 0

    for start in range(n):
        order = rank[start]
        if order == 0:
            matched = 0
            continue

        previous_start = sa[order - 1]
        while (
            start + matched < n
            and previous_start + matched < n
            and text[start + matched] == text[previous_start + matched]
        ):
            matched += 1

        lcp[order] = matched
        if matched:
            matched -= 1

    return lcp
```

Quy ước của hàm là `lcp[i]` so sánh hậu tố ở `sa[i]` với hậu tố ngay trước nó ở `sa[i-1]`; `lcp[0]=0`.

### 7.3. Tìm khoảng hậu tố bắt đầu bằng mẫu

Hàm so sánh trả về:

- `-1` nếu hậu tố nhỏ hơn mẫu theo thứ tự tiền tố.
- `0` nếu hậu tố bắt đầu bằng toàn bộ mẫu.
- `1` nếu hậu tố lớn hơn mẫu.

```python
def compare_suffix_to_pattern(
    text: str,
    suffix_start: int,
    pattern: str,
) -> int:
    offset = 0

    while offset < len(pattern) and suffix_start + offset < len(text):
        a = text[suffix_start + offset]
        b = pattern[offset]
        if a < b:
            return -1
        if a > b:
            return 1
        offset += 1

    if offset == len(pattern):
        return 0  # Mẫu là tiền tố của hậu tố.
    return -1  # Hậu tố kết thúc trước khi khớp hết mẫu.


def suffix_interval(
    text: str,
    sa: list[int],
    pattern: str,
) -> tuple[int, int]:
    n = len(sa)

    # Biên trái: phần tử đầu tiên có compare >= 0.
    low, high = 0, n
    while low < high:
        mid = (low + high) // 2
        if compare_suffix_to_pattern(text, sa[mid], pattern) < 0:
            low = mid + 1
        else:
            high = mid
    left = low

    # Biên phải: phần tử đầu tiên có compare > 0.
    low, high = left, n
    while low < high:
        mid = (low + high) // 2
        if compare_suffix_to_pattern(text, sa[mid], pattern) <= 0:
            low = mid + 1
        else:
            high = mid
    right = low

    return left, right
```

### 7.4. Kiểm tra ví dụ

```python
text = "banana"
sa = build_suffix_array(text)
lcp = build_lcp(text, sa)

assert sa == [5, 3, 1, 0, 4, 2]
assert lcp == [0, 1, 3, 0, 0, 2]

left, right = suffix_interval(text, sa, "ana")
positions = sa[left:right]

assert set(positions) == {1, 3}
assert right - left == 2

longest_repeated_length = max(lcp, default=0)
assert longest_repeated_length == 3
longest_index = lcp.index(longest_repeated_length)
longest_start = sa[longest_index]
assert text[longest_start:longest_start + 3] == "ana"

distinct_count = len(text) * (len(text) + 1) // 2 - sum(lcp)
assert distinct_count == 15
```

Hàm tìm kiếm ở đây là binary search cơ bản, nên chi phí so sánh ký tự là `O(m log n)` trong trường hợp xấu nhất. Nó minh họa cách lấy khoảng xuất hiện; để đạt cận LCP-aware cần lưu và cập nhật LCP giữa mẫu với hai biên trong từng bước tìm kiếm.

## 8. Truy vấn LCP và RMQ

LCP array không chỉ phục vụ tìm chuỗi lặp. Nó còn cho phép lấy độ dài tiền tố chung của hai hậu tố bất kỳ.

Giả sử hai hậu tố có hạng `a < b` trong SA. LCP của chúng bằng:

`min(LCP[a+1], LCP[a+2], ..., LCP[b])`.

Đây là truy vấn minimum trên một đoạn của LCP array.

Có thể tiền xử lý RMQ bằng:

- Segment tree: `O(n)` bộ nhớ, truy vấn `O(log n)`, cập nhật `O(log n)` nếu dữ liệu RMQ thay đổi.
- Sparse table: `O(n log n)` bộ nhớ, truy vấn minimum `O(1)` sau tiền xử lý `O(n log n)`.
- Cấu trúc RMQ tuyến tính nâng cao: `O(n)` tiền xử lý/bộ nhớ và `O(1)` truy vấn với các giả định triển khai phù hợp.

Nếu ứng dụng có nhiều truy vấn LCP nhưng văn bản tĩnh, RMQ có thể làm suffix array mạnh hơn mà vẫn giữ biểu diễn gọn hơn suffix tree.

## 9. Đơn vị ký tự, Unicode và nhiều văn bản

Suffix tree và suffix array chỉ biết các phần tử mà bộ xây dựng nhận được. Một vị trí trong chỉ mục có thể là:

- Offset byte nếu đầu vào là chuỗi byte/UTF-8.
- Offset code point nếu đầu vào là chuỗi Unicode như Python `str`.
- Offset token nếu văn bản đã được tách thành từ hoặc đơn vị khác.

Mọi bước xây dựng, truy vấn và chuyển đổi vị trí phải dùng cùng một hệ quy chiếu. Đoạn mã Python trong bài dùng `len(text)`, `ord(char)` và `text[i]`, nên chỉ số là vị trí code point, không phải byte offset trong UTF-8.

Nếu muốn tìm kiếm không phân biệt dạng Unicode hoặc hoa/thường, hãy chuẩn hóa văn bản trước khi xây chỉ mục và chuẩn hóa mẫu theo đúng quy tắc đó. Chuẩn hóa có thể thay đổi số code point; nếu ứng dụng phải trả vị trí trên văn bản gốc, cần lưu ánh xạ từ vị trí trong văn bản chuẩn hóa về vị trí gốc.

Khi lập chỉ mục nhiều tài liệu bằng một generalized suffix tree hoặc generalized suffix array, hãy chèn dấu phân cách không xuất hiện trong nội dung giữa các tài liệu và giữ lại thông tin ranh giới. Truy vấn không được coi một chuỗi đi xuyên qua dấu phân cách là kết quả hợp lệ trong một tài liệu. Với nhiều tài liệu, có thể cần một mã phân cách riêng cho mỗi tài liệu hoặc kiểm tra độ dài khớp không vượt quá ranh giới tài liệu.

## 10. Cập nhật văn bản và tính tĩnh của chỉ mục

Suffix tree và suffix array thường được xây dựng cho một văn bản cố định.

### 9.1. Thêm ký tự vào cuối

Suffix tree có thuật toán xây dựng online như Ukkonen: xử lý ký tự lần lượt và cập nhật cây trong tổng thời gian tuyến tính dưới các giả định bảng chữ cái phù hợp. Tuy nhiên, triển khai online vẫn phức tạp và không có nghĩa mọi thao tác cập nhật tùy ý đều rẻ.

Suffix array thông thường không hỗ trợ chèn một ký tự vào văn bản rồi cập nhật chỉ vài vị trí. Thứ tự từ điển của nhiều hậu tố có thể thay đổi; cách đơn giản là xây dựng lại chỉ mục.

### 9.2. Chèn/xóa ở giữa văn bản

Chèn hoặc xóa ở giữa có thể làm thay đổi nhiều hậu tố và vị trí bắt đầu. Cả hai cấu trúc tĩnh đều cần cập nhật phức tạp hoặc xây dựng lại.

Nếu văn bản thay đổi liên tục và truy vấn phải được trả lời ngay, hãy cân nhắc chỉ mục động chuyên biệt, cấu trúc rope/piece table kết hợp chỉ mục theo đoạn, hoặc chia văn bản thành các block và xây chỉ mục từng block. Đây là một thiết kế khác với suffix tree/array tĩnh trên toàn văn bản.

## 11. Chọn cấu trúc theo workload

| Nhu cầu | Nên ưu tiên | Lý do |
| --- | --- | --- |
| Văn bản lớn, RAM hạn chế | Suffix array + LCP | Mảng số nguyên liên tục, ít con trỏ |
| Rất nhiều truy vấn tồn tại mẫu | Suffix tree hoặc SA LCP-aware | Cả hai đều tái sử dụng chỉ mục; đo chi phí thực tế |
| Đếm số lần xuất hiện | Suffix array | Tìm khoảng rồi lấy `right-left`; suffix tree cũng nhanh nếu lưu số lá |
| Liệt kê mọi vị trí xuất hiện | Cả hai | SA lấy đoạn chỉ số; suffix tree duyệt lá |
| Chuỗi con lặp dài nhất | Suffix array + LCP | Chỉ cần lấy max LCP |
| Nhiều truy vấn LCP giữa hậu tố | SA + LCP + RMQ hoặc suffix tree + LCA | Có thể trả lời sau tiền xử lý |
| Muốn nhiều truy vấn cây con và cấu trúc trực quan | Suffix tree | Nút/cây con biểu diễn các nhóm hậu tố |
| Muốn cài đặt gọn, dễ lưu trên đĩa | Suffix array | Dãy chỉ số và LCP dễ tuần tự hóa |
| Văn bản cần append online | Suffix tree online phù hợp hơn | Có thuật toán xây dựng online; vẫn cần xét implementation |
| Văn bản chèn/xóa tùy ý thường xuyên | Không chọn mặc định hai cấu trúc tĩnh | Cần chỉ mục động hoặc chia đoạn |

### 10.1. Quy tắc ra quyết định

Trước khi chọn, hãy trả lời bốn câu hỏi:

1. Văn bản có cố định trong suốt vòng đời chỉ mục không?
2. RAM có phải giới hạn chính không?
3. Truy vấn chủ yếu là tìm mẫu, đếm, liệt kê vị trí, LCP hay chuỗi con lặp?
4. Có cần cập nhật văn bản trực tuyến không?

Nếu văn bản tĩnh và RAM quan trọng, suffix array + LCP thường là lựa chọn cân bằng. Nếu cần thao tác trên cây con hậu tố hoặc muốn truy vấn mẫu trực tiếp theo đường cây, suffix tree có thể phù hợp, miễn là chi phí bộ nhớ chấp nhận được.

## 12. Những lỗi thường gặp

| Sai lầm | Vì sao sai? | Cách tránh |
| --- | --- | --- |
| Nhầm suffix trie với suffix tree | Suffix trie có thể có `O(n²)` ký tự; suffix tree nén mới có kích thước tuyến tính | Nói rõ đã nén các đường một nhánh |
| Sao chép toàn bộ nhãn cạnh | Có thể làm bộ nhớ tăng bậc hai | Lưu đoạn `[start,end)` của văn bản |
| Nghĩ suffix array lưu các chuỗi hậu tố | SA chỉ lưu vị trí bắt đầu | Truy cập hậu tố qua `T[SA[i]:]` khi cần |
| Binary search SA nhưng bỏ qua chi phí so sánh | Mỗi bước có thể so sánh đến `m` ký tự | Phân tích `O(m log n)` hoặc dùng LCP-aware |
| Nghĩ chỉ thêm LCP array là binary search tự nhanh | Cần thuật toán tìm kiếm duy trì LCP tại biên | Dùng đúng LCP-aware search |
| Đếm số lần xuất hiện bằng cách quét toàn SA | Bỏ qua tính liên tiếp của hậu tố có cùng tiền tố | Tìm hai biên rồi lấy độ rộng khoảng |
| Coi thứ tự `SA[left:right]` là vị trí văn bản tăng dần | Đây là thứ tự từ điển của hậu tố | Sắp `k` vị trí nếu API yêu cầu thứ tự văn bản |
| Quên sentinel khi xây suffix tree | Hậu tố có thể là tiền tố của hậu tố khác | Thêm ký hiệu kết thúc duy nhất hoặc xử lý kết thúc riêng |
| Đưa sentinel vào kết quả | Vị trí/chuỗi con có thể vượt văn bản gốc | Loại sentinel khi báo kết quả |
| Dùng chỉ số byte ở bước này và code point ở bước khác | Offset không còn cùng hệ quy chiếu | Chọn một đơn vị nhất quán cho xây dựng và truy vấn |
| Kết luận suffix tree luôn nhanh hơn | Con trỏ, allocation và cache miss có thể lấn át | Benchmark với truy vấn và dữ liệu thực |
| Kết luận suffix array luôn đủ | Một số truy vấn cây con cần cấu trúc phụ hoặc thuật toán khác | Xác định chính xác loại truy vấn trước |

## 13. Bài tập vận dụng

**Bài 1 — Liệt kê hậu tố.** Viết tất cả hậu tố của `banana` cùng vị trí bắt đầu.

**Bài 2 — Suffix array.** Từ thứ tự từ điển của các hậu tố `banana`, suy ra mảng hậu tố.

**Bài 3 — LCP.** Tính LCP giữa các hậu tố kề nhau trong SA của `banana`. Kết quả LCP array là gì?

**Bài 4 — Tìm mẫu.** Mẫu `ana` xuất hiện ở những vị trí nào trong `banana`? Khoảng nào của SA chứa các hậu tố bắt đầu bằng `ana`?

**Bài 5 — Đếm xuất hiện.** Vì sao chỉ cần lấy `right-left` để đếm số lần mẫu xuất hiện trong suffix array?

**Bài 6 — Bộ nhớ.** Vì sao suffix tree nén và suffix array đều có kích thước `O(n)` nhưng suffix array thường dùng ít byte hơn?

**Bài 7 — Độ phức tạp.** Binary search trên SA có `O(log n)` bước. Vì sao tìm mẫu cơ bản vẫn có thể tốn `O(m log n)`?

**Bài 8 — LCP-aware.** LCP-aware binary search tránh lặp lại công việc nào? Vì sao chỉ lưu LCP array mà không đổi cách tìm kiếm chưa đủ để có cận tốt hơn?

**Bài 9 — Chuỗi lặp.** Dựa vào LCP array của `banana`, tìm độ dài và một chuỗi con lặp dài nhất.

**Bài 10 — Chuỗi con phân biệt.** Tính số chuỗi con phân biệt của `banana` bằng công thức tổng số chuỗi con trừ tổng LCP.

**Bài 11 — Chọn chỉ mục.** Một ứng dụng lưu văn bản rất lớn, chỉ cần tìm mẫu và đếm số lần xuất hiện, RAM hạn chế. Bạn chọn suffix tree hay suffix array + LCP? Giải thích.

**Bài 12 — Cập nhật.** Vì sao suffix array tĩnh không phù hợp khi ứng dụng thường xuyên chèn ký tự ở giữa văn bản và cần truy vấn ngay?

<details>
<summary>Gợi ý đáp án</summary>

1. `banana` (0), `anana` (1), `nana` (2), `ana` (3), `na` (4), `a` (5).
2. Thứ tự từ điển là `a` (5), `ana` (3), `anana` (1), `banana` (0), `na` (4), `nana` (2); do đó `SA=[5,3,1,0,4,2]`.
3. `LCP=[0,1,3,0,0,2]`.
4. `ana` bắt đầu tại vị trí 1 và 3. Trong SA, các hậu tố tương ứng là `anana` và `ana`, nằm ở khoảng chỉ số `[1,3)`.
5. Tất cả hậu tố có tiền tố `P` nằm liên tiếp trong thứ tự từ điển; mỗi hậu tố tương ứng đúng một vị trí bắt đầu. Độ rộng khoảng chính là số lần xuất hiện.
6. Suffix tree có nhiều nút, con trỏ, map cạnh và metadata. Suffix array chủ yếu là các số nguyên liên tục, dễ đóng gói và có locality tốt.
7. Có `O(log n)` phép so sánh hậu tố; mỗi phép có thể đọc đến `m` ký tự trước khi quyết định, nên cận ngây thơ là `O(m log n)`.
8. Nó tránh so sánh lại các ký tự đầu đã biết khớp ở hai biên. Cần duy trì LCP giữa mẫu và các biên trong từng bước; LCP array đơn lẻ không tự thay đổi binary search ngây thơ.
9. `max(LCP)=3`, một chuỗi con lặp dài nhất là `ana`.
10. Tổng số chuỗi con không rỗng theo vị trí là `6*7/2=21`; tổng LCP là `1+3+0+0+2=6`; kết quả là `15`.
11. Suffix array + LCP thường phù hợp vì lưu các mảng số nguyên liên tục, tìm khoảng mẫu rồi đếm bằng hiệu hai biên. Suffix tree có bộ nhớ thực tế lớn hơn do nhiều con trỏ và đối tượng.
12. Chèn giữa làm thay đổi thứ tự và vị trí của nhiều hậu tố. Cập nhật SA hiệu quả không còn là thay một ô đơn giản; cần xây dựng lại hoặc dùng chỉ mục động/chia đoạn chuyên biệt.

</details>

## 14. Ghi nhớ

**Suffix tree và suffix array đều lập chỉ mục mọi hậu tố, nhưng trả chi phí bộ nhớ theo hai cách khác nhau.** Suffix tree nén các đường đi của suffix trie thành cạnh tham chiếu đoạn văn bản, có số nút tuyến tính và tìm mẫu trong `O(m)` với tra cạnh hiệu quả; đổi lại, cấu trúc nhiều con trỏ, map và đối tượng nên tốn bộ nhớ thực tế lớn.

Suffix array chỉ lưu vị trí bắt đầu của hậu tố theo thứ tự từ điển. Nó thường gọn, liên tục và dễ lưu trữ; tìm mẫu bằng binary search cơ bản tốn `O(m log n)`, còn LCP-aware search có thể giảm số ký tự so sánh. LCP array hỗ trợ đếm chuỗi con phân biệt, tìm chuỗi lặp dài nhất và kết hợp RMQ cho truy vấn LCP. Với văn bản tĩnh và RAM hạn chế, suffix array + LCP thường là lựa chọn cân bằng; hãy chọn suffix tree khi các truy vấn dựa trên cây con đem lại lợi ích đủ lớn để bù chi phí bộ nhớ.
