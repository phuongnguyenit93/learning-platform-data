# Lựa chọn biến thể theo tải, cập nhật, bộ nhớ và độ trễ

> **Chương:** Biến thể bảng băm  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Hai hệ thống cùng sử dụng **bảng băm** (*hash table*) để tra cứu theo khóa, nhưng có thể cần hai cách cài đặt rất khác nhau. Một dịch vụ lưu hàng triệu mục nhỏ, chủ yếu đọc, thường chú ý **tính cục bộ bộ nhớ** và chi phí cho mỗi slot. Một bộ nhớ đệm liên tục chèn–xóa lại phải quan tâm **tombstone**, sự ổn định của tham chiếu và các đợt cấp phát lại. Một thành phần nhạy cảm với độ trễ có thể ưu tiên giới hạn số vị trí cần tra cứu hơn là thời gian trung bình thấp nhất.

Vì thế, “tra cứu kỳ vọng `O(1)`” chưa đủ để chọn biến thể bảng băm. Cần trả lời bốn câu hỏi: **Bảng đang tải bao nhiêu? Dữ liệu thay đổi thế nào? Bộ nhớ được sử dụng ra sao? Và hệ thống chịu được độ trễ đột biến ở mức nào?**

Bài học này so sánh *separate chaining*, các dạng *open addressing* (linear probing, Robin Hood), *cuckoo hashing*, nhóm bucket và một số biến thể dành cho tập khóa gần như bất biến hoặc lưu trữ ngoài bộ nhớ. Trọng tâm là **bất biến biểu diễn, hành vi thao tác, thời gian kỳ vọng/khấu hao/xấu nhất và chi phí bộ nhớ**, phù hợp với phạm vi `COMPUTER_SCIENCE_DATA_STRUCTURES` bên cạnh mảng, danh sách liên kết, stack, queue, cây, heap và đồ thị.

## 1. Trước tiên, định nghĩa tải công việc thay vì chọn theo tên biến thể

Một bảng băm dùng để cài **set** hoặc **map**. Set trả lời “khóa này có tồn tại không?”, còn map lưu một giá trị cho mỗi khóa đang có. Các thao tác thường là:

- `lookup(k)` hoặc `contains(k)`: tìm khóa `k`.
- `insert(k,v)`: thêm khóa mới; phải có chính sách khi khóa trùng.
- `update(k,v)`: thay giá trị của khóa đang có.
- `erase(k)`: loại mục theo khóa.
- `iterate()`: duyệt những mục hiện có.

Điều kiện logic không đổi với mọi biến thể: **khóa không được trùng**, cùng quy tắc hash/equality phải được dùng nhất quán, và xóa/chèn không được làm mất đường tìm đến khóa khác.

### 1.1. Các tham số nên đo

Ký hiệu:

- `n`: số khóa **đang sống** trong bảng.
- `m`: số bucket hoặc slot của bảng; ý nghĩa cụ thể tùy biến thể.
- `α=n/m`: **hệ số tải** (*load factor*).
- `q`: số slot chưa thực sự trống, tính cả dấu đã xóa (*tombstone*) nếu có.
- `L`: chiều dài hoặc chi phí xử lý của một khóa.
- `r`: tỷ lệ thao tác đọc so với ghi.
- `p95/p99`: phân vị thứ 95/99 của độ trễ **mỗi thao tác**, không phải trung bình.

Hãy thêm những ràng buộc của ứng dụng: khóa là số nguyên nhỏ hay chuỗi dài; số mục tối đa có biết trước không; thao tác xóa diễn ra thường xuyên không; cần giữ con trỏ/iterator tới mục không; có nhiều luồng cùng truy cập không; cần độ trễ xấu nhất được giới hạn hay chỉ cần thông lượng tốt.

### 1.2. “Tải cao” không có nghĩa giống nhau ở mọi biến thể

Với **separate chaining**, một bucket có thể chứa **nhiều mục**, vì vậy `α>1` vẫn hợp lệ. Với **open addressing** một mục/slot, phải còn chỗ cho mục mới và quy tắc thăm dò; trong phân tích thông thường cần `α<1`.

Ví dụ:

| Biểu diễn | `n` | `m` | `α=n/m` | Ý nghĩa |
|---|---:|---:|---:|---|
| Chaining | 2.000 | 1.000 | 2,0 | Trung bình hai mục/bucket; không phải lỗi tràn |
| Open addressing | 700 | 1.000 | 0,7 | Khoảng 30% slot chưa có khóa sống, trước khi tính tombstone |
| Open addressing | 950 | 1.000 | 0,95 | Bảng rất sát đầy, truy vấn thất bại có thể dò lâu |
| Open addressing đã xóa nhiều | 600 | 1.000 | 0,6 | Có thể vẫn nhiều tombstone; `α` không cho thấy toàn bộ tải thăm dò |

**Nguyên tắc:** đừng chọn một ngưỡng `α` cố định rồi áp dụng cho tất cả. Chaining, linear probing, Robin Hood và cuckoo có những chi phí khác nhau khi tải thay đổi.

## 2. Bốn chiều đánh đổi cần xem đồng thời

### 2.1. Tải và dạng va chạm

Hàm băm quyết định bucket/vị trí ứng viên; biến thể quyết định điều gì xảy ra khi có va chạm. Với nhiều mục trong cùng bucket, chaining phải tìm trong bucket. Với open addressing, chuỗi thăm dò dài hơn và có thể xuất hiện **clustering**.

Nếu hàm băm quá kém trên tập khóa thực, không biến thể nào tự tạo phép màu. Một số cơ chế giảm hậu quả va chạm tốt hơn cơ chế khác, nhưng tính đúng đắn vẫn cần xử lý được mọi khóa khác nhau có chung vị trí ban đầu.

### 2.2. Cập nhật và xóa

Một bảng **chủ yếu đọc** khác hẳn bảng **churn cao** (*chèn và xóa liên tục*). Xóa trong chaining có thể tháo một nút hoặc xóa mục trong container của bucket. Xóa trong open addressing có thể cần **tombstone** hoặc **dịch lại một cụm slot** để tránh cắt đứt đường dò.

Các biến thể còn có thể khác ở **độ ổn định địa chỉ của giá trị**. Nếu mục đang được phần khác của chương trình giữ con trỏ tới, việc dời mục trong mảng hoặc rehash có thể gây vấn đề.

### 2.3. Bộ nhớ

Cần nhìn cả:

- Bộ nhớ dữ liệu khóa–giá trị đang sống.
- Bucket rỗng, slot dự trữ và metadata.
- Con trỏ/nút và overhead cấp phát (nếu có).
- Tombstone, vùng tạm khi rehash, hoặc bảng thứ hai.
- Đối tượng được khóa/giá trị **tham chiếu** tới nhưng lưu ở vùng nhớ khác.

Cùng `O(n)` bộ nhớ không có nghĩa dùng cùng số byte. Với mục nhỏ, chi phí một con trỏ và mỗi lần cấp phát nút có thể chiếm tỷ lệ lớn; với mục rất lớn, việc dời cả giá trị khi resize có thể đắt.

### 2.4. Độ trễ

Phân biệt ba khái niệm:

| Thước đo | Câu hỏi nó trả lời |
|---|---|
| **Trung bình** | Nếu chạy rất nhiều thao tác, chi phí bình quân là bao nhiêu? |
| **Phân vị p95/p99** | 95%/99% thao tác có độ trễ không vượt ngưỡng nào trong tập đo? |
| **Trường hợp xấu nhất** | Trong mô hình xác định, một thao tác có thể tốn nhiều nhất bao nhiêu? |

**Kỳ vọng**, **khấu hao** và **xấu nhất** không thay thế cho nhau. Một bảng có tra cứu kỳ vọng nhanh vẫn có thể gặp bucket dài; một lần insert thỉnh thoảng phải rehash toàn bộ bảng; phép đo `p99` cũng không chứng minh giới hạn lý thuyết cho mọi đầu vào.

## 3. Separate chaining: dễ cập nhật và quản lý nút độc lập

**Separate chaining** gán mỗi khóa vào một bucket. Mỗi bucket giữ một tập mục, có thể là danh sách liên kết, mảng động nhỏ hoặc cấu trúc khác.

```text
bucket 0 → (K1,V1) → (K2,V2)
bucket 1 → ∅
bucket 2 → (K3,V3)
bucket 3 → (K4,V4) → (K5,V5)
```

Với một bucket là danh sách liên kết, tìm khóa cần đi lần lượt qua các mục trong chain và so sánh khóa. Khi phân bố hash phù hợp, số mục kỳ vọng trong bucket là `α=n/m`, nên các phép theo khóa có chi phí kỳ vọng khoảng:

\[
T_{\mathrm{chain}}=O(1+\alpha)
\]

nếu hash và so sánh mỗi khóa có chi phí `O(1)`. Khi chính sách resize giữ `α=O(1)`, suy ra thời gian kỳ vọng `O(1)`. Nhưng **một chain dài `n`** có thể khiến một tra cứu tốn `O(n)`.

### 3.1. Điểm mạnh

- Có thể để nhiều mục trong cùng một bucket; không bắt buộc `n<m`.
- Thường **xóa mục dễ hiểu**: tìm nút/mục rồi tháo khỏi bucket; không có tombstone kiểu open addressing tuyến tính.
- Khi giá trị ở nút cấp phát riêng, việc thay kích thước mảng bucket có thể **không di chuyển bản thân đối tượng mục**, tùy hợp đồng container.
- Thích hợp khi kích thước mục lớn hoặc cần giữ con trỏ/handle qua nhiều lần tăng bucket, nếu triển khai cung cấp bảo đảm ấy.

### 3.2. Điểm yếu

- Mỗi nút có thể cần con trỏ, metadata và chi phí cấp phát.
- Nếu các nút nằm rải rác, nhiều cache miss khi duyệt chain.
- Truy vấn miss ở bucket dài phải kiểm tra nhiều khóa.
- Các đợt rehash vẫn tốn thời gian và có thể làm mất hiệu lực một số iterator dù địa chỉ nút vẫn ổn định.

**Lưu ý:** không phải mọi chaining đều dùng linked list. Nếu bucket lưu một mảng nhỏ liên tiếp, tính cục bộ có thể tốt hơn nhưng xóa giữa hoặc phát triển bucket phải theo quy tắc khác. Cũng không được khẳng định con trỏ luôn ổn định cho mọi container có tên “chaining”; cần đọc hợp đồng cụ thể.

## 4. Open addressing: lưu mục ngay trong bảng, tận dụng cache

Trong **open addressing**, mỗi slot chứa tối đa một mục và khóa được đặt vào một slot thuộc **chuỗi thăm dò** (*probe sequence*) của nó.

```text
Mảng slot vật lý:
index:  0   1   2   3   4   5   6   7
       [·] [·] [A] [B] [C] [·] [·] [·]

A, B, C có thể có cùng vị trí hash ban đầu 2,
nhưng được đặt vào những slot khác nhau khi va chạm.
```

Một số mục được lưu **trong vùng nhớ liên tiếp**, nên kiểu này thường thuận lợi cho locality và giảm chi phí cấp phát từng nút. Đổi lại, cần slot trống, phải duy trì đường thăm dò sau xóa và có thể dời mục khi rehash.

### 4.1. Linear probing

Nếu `h(k)` là vị trí đầu tiên, các slot được thử theo:

\[
h(k,i)=(h(k)+i)\bmod m,\quad i=0,1,2,\ldots
\]

Ví dụ với `m=8`, ba khóa cùng hash vào slot 2:

```text
Chèn A: thử 2 → slot 2
Chèn B: thử 2 (bận), 3 → slot 3
Chèn C: thử 2 (bận), 3 (bận), 4 → slot 4
```

**Ưu điểm:** thuật toán đơn giản, các lần thăm dò gần nhau thường tận dụng cache. **Nhược điểm:** dễ tạo các cụm dài (*primary clustering*). Khi bảng gần đầy hoặc nhiều khóa cùng vùng, số bước thăm dò tăng rõ rệt.

### 4.2. Quadratic probing và double hashing

Hai lựa chọn khác cố gắng thay đổi chuỗi thăm dò:

- **Quadratic probing:** bước lệch phụ thuộc một hàm bậc hai của `i`.
- **Double hashing:** dùng một hàm băm thứ hai để xác định bước nhảy.

Chúng có thể giảm một số dạng clustering của linear probing, nhưng **không tự bảo đảm** đi qua mọi slot với mọi giá trị `m` và hệ số. Cài đặt cần chọn tham số sao cho có quy tắc xử lý khi chuỗi dò không tìm được chỗ trống, và phải dùng cùng quy tắc trong tìm/chèn/xóa.

### 4.3. Tombstone và tải thăm dò hiệu dụng

Nếu xóa một mục bằng cách biến slot thành “chưa từng sử dụng”, tra cứu có thể dừng quá sớm và bỏ sót các khóa được đặt sau slot ấy do va chạm. Vì vậy nhiều biến thể dùng ba trạng thái:

```text
EMPTY      : slot chưa từng có mục trong chuỗi dò hiện hành
OCCUPIED   : đang có khóa
DELETED    : mục đã xóa, nhưng vẫn phải đi xuyên qua khi tra cứu
```

Giả sử `m=1.000`, còn sống `n=600` mục, có `d=250` tombstone:

\[
\alpha_{\mathrm{live}}=\frac{600}{1000}=0{,}60,\qquad
\alpha_{\mathrm{effective}}=\frac{600+250}{1000}=0{,}85.
\]

Mặc dù hệ số tải khóa sống chỉ 60%, một truy vấn miss vẫn có thể đi qua nhiều slot OCCUPIED **và DELETED**. Đây là lý do cần phân biệt **live load** và **effective occupancy** khi đánh giá workload xóa nhiều.

Một số biến thể có thể **backward-shift deletion** (dịch lại các mục sau xóa) để tránh để lại tombstone, nhưng thao tác xóa có thể phải dời nhiều slot và các bất biến chuỗi dò phải được chứng minh.

## 5. Robin Hood hashing: điều chỉnh khoảng dò để giảm chênh lệch

**Robin Hood hashing** là một chiến lược open addressing: khi chèn, một khóa có **khoảng cách tới vị trí hash gốc** lớn hơn có thể chiếm slot của khóa đang ở đó nếu khóa kia có khoảng cách nhỏ hơn. Khóa bị đẩy ra tiếp tục đi tìm chỗ.

Gọi *probe distance* hoặc *displacement* của một mục là số bước thăm dò từ vị trí lý tưởng tới slot hiện tại theo quy tắc đang sử dụng.

Ý tưởng trực quan:

```text
Khóa X đã dò xa, đang tìm slot
Khóa Y tại slot hiện tại nhưng mới dò rất ít

Nếu distance(X) > distance(Y):
    đổi vai trò: đặt X vào slot hiện tại
    tiếp tục chèn Y ở những slot sau
```

Tên “Robin Hood” ám chỉ lấy vị trí từ khóa đang “giàu” (ít dò) để giúp khóa đang “nghèo” (dò nhiều). Mục đích là **giảm độ chênh lệch trong độ dài tra cứu** giữa các khóa, không phải xóa bỏ mọi va chạm.

### 5.1. Đánh đổi khi có nhiều cập nhật

- **Tra cứu:** có thể hưởng lợi từ phân bố khoảng dò ít biến động hơn, và một số triển khai có điều kiện dừng sớm dựa trên probe distance.
- **Chèn:** có thể phải **hoán đổi/dời nhiều mục**, không chỉ tìm một slot trống.
- **Xóa:** có thể dùng tombstone hoặc dồn các mục về sau; cả hai đòi thiết kế bất biến cẩn thận.
- **Tham chiếu:** mục có thể bị dời ngay trong một lần chèn hoặc xóa, nên không tự bảo đảm địa chỉ mục ổn định.

Robin Hood có thể hữu ích khi ưu tiên độ trễ tra cứu khá đều và dữ liệu cho phép dời mục. Nhưng không có nghĩa mọi triển khai Robin Hood có phân vị p99 tốt hơn mọi linear probing: kết quả phụ thuộc hash, load, loại khóa/giá trị, chính sách xóa và thư viện.

## 6. Cuckoo hashing: tra cứu ít vị trí, chèn có thể đắt

**Cuckoo hashing** cổ điển cho mỗi khóa hai vị trí ứng viên, thường do hai hàm băm xác định. Một khóa được lưu ở **một trong hai vị trí**.

```text
Key K:
    candidate 1 = h1(K)
    candidate 2 = h2(K)

Lookup:
    kiểm tra vị trí h1(K)
    nếu không thấy thì kiểm tra h2(K)
```

Trong biến thể cơ bản không có stash và lookup không phải xử lý resize đồng thời, tra cứu chỉ cần kiểm tra **tối đa hai slot ứng viên**; đây là ưu thế về khả năng dự đoán công tìm **vị trí**.

### 6.1. Vì sao chèn phức tạp hơn?

Nếu cả hai vị trí của khóa mới đã bị chiếm, có thể phải **đẩy một khóa cũ ra** để lấy chỗ, rồi tìm vị trí còn lại cho khóa bị đẩy. Quá trình này tiếp tục theo chuỗi đẩy:

```text
K mới muốn vào slot A (đã có X)
→ chuyển X sang vị trí còn lại của X
→ nếu vị trí đó có Y, tiếp tục chuyển Y
→ ...
```

Nếu xuất hiện chu trình hoặc không tìm được chỗ theo giới hạn thao tác, bảng có thể phải **rehash với các hàm mới**, tăng dung lượng, hoặc dùng một vùng phụ (*stash*) tùy biến thể.

**Đánh đổi:** lookup có thể chỉ xét ít vị trí, nhưng **insert có thể có đợt di chuyển/rehash dài**. Do đó không nên coi “lookup hai bước” là “mọi thao tác đều có độ trễ tối đa hai bước”.

### 6.2. Khi nào hợp lý?

Cuckoo đáng cân nhắc trong một bảng **đọc nhiều, ít chèn**, khi việc tra cứu qua một số vị trí ít và cố định quan trọng. Tuy vậy, phải tính:

- Hệ số tải mục tiêu và xác suất phải rehash.
- Bộ nhớ cho bảng hoặc stash.
- Chi phí chèn khi có chuỗi đẩy.
- Chính sách xóa và đồng thời.
- Ảnh hưởng của việc dời mục tới con trỏ/handle hiện có.

Các biến thể cuckoo bucketized hoặc dùng nhiều lựa chọn có tính chất khác với mô hình hai slot cơ bản; không thể suy mọi đặc điểm từ hình minh họa trên.

## 7. Bucket theo nhóm và metadata: tối ưu đọc nhiều phần tử nhỏ

Một số thiết kế open addressing hiện đại lưu **metadata nhỏ** (ví dụ trạng thái slot hoặc vài bit nhận dạng của hash) theo nhóm slot, rồi kiểm tra nhiều metadata liền kề trước khi so sánh khóa thật.

```text
Một nhóm slot:
control: [empty, fpA, fpB, deleted, fpC, ...]
values:  [  ·,   A,   B,      ·,    C, ...]
             │
             └── fp = dấu nhận dạng hash rút gọn
```

Ý tưởng là khai thác **tính liên tiếp của bộ nhớ**, có thể kết hợp thao tác vector/SIMD để xét nhiều metadata, giảm số lần đọc và so sánh khóa đầy đủ.

### 7.1. Dấu hash rút gọn không thay thế equality

Hai khóa khác nhau có thể có cùng dấu nhận dạng ngắn. Vì thế quy trình tra cứu phải kiểm tra **khóa thật** ở các slot ứng viên, không kết luận chỉ từ fingerprint. Đây là bất biến tính đúng đắn giống mọi hash table chính xác.

### 7.2. Điểm mạnh và rủi ro

- Tốt cho **key/value nhỏ**, nhiều phép lookup và workload có locality phù hợp.
- Có thêm chi phí metadata, slot dự trữ và phức tạp khi xử lý xóa.
- Khi phải rehash, mục thường được phân phối lại; ổn định địa chỉ/iterator phụ thuộc cách triển khai.
- Những tên như “Swiss-style”, “flat hash map” hay “group probing” có thể mô tả các họ thiết kế liên quan nhưng **không phải một chuẩn API thống nhất**; cần đo trên thư viện cụ thể.

Đừng suy từ việc dùng SIMD rằng **mọi trường hợp** đều nhanh hơn chaining. Nếu giá trị rất lớn hoặc cần giữ địa chỉ ổn định, chi phí dời mục có thể lấn át lợi thế quét metadata.

## 8. Tập khóa gần như bất biến: perfect hashing và minimal perfect hashing

Nếu **tập khóa được biết trước và hiếm thay đổi**, ta có thể xử lý nhiều công việc tại giai đoạn xây dựng cấu trúc.

**Perfect hashing** tìm cách ánh xạ các khóa thuộc một tập cố định vào những vị trí **không va chạm giữa chính các khóa ấy**. Có các thiết kế hai cấp dựa trên ngẫu nhiên hóa đạt tra cứu `O(1)` xấu nhất và không gian `O(n)` dưới những giả định xây dựng phù hợp.

**Minimal perfect hashing** gán đúng `n` khóa đã biết vào `n` chỉ số phân biệt `0..n-1`. Đây là ánh xạ cho **tập khóa cố định**, không tự cung cấp một map động hỗ trợ chèn/xóa tùy ý.

### 8.1. Chú ý với khóa không thuộc tập

Một minimal perfect hash có thể trả về một chỉ số **cũng nằm trong `0..n-1`** khi đưa vào khóa không thuộc tập thiết kế. Vì vậy nếu cần tra cứu **chính xác về sự hiện diện**, phải có bước xác minh khóa hoặc một cơ chế kiểm tra thành viên riêng.

Không được coi “trả ra một chỉ số hợp lệ” là bằng chứng khóa tồn tại.

### 8.2. Khi nào chọn?

Các bảng ánh xạ cho **từ khóa của ngôn ngữ**, bộ từ điển cố định hoặc danh mục ID chỉ đọc là ví dụ có thể cân nhắc. Lợi thế là tra cứu ít nhánh/không va chạm trên tập thiết kế; đánh đổi là **chi phí xây dựng**, cập nhật khó, và cần thiết kế bước kiểm tra khóa không thuộc tập.

Trong ứng dụng liên tục thêm/xóa, hash map động thông thường hoặc cấu trúc khác thường thuận tiện hơn.

## 9. Dữ liệu lớn hoặc lưu trên đĩa: bucket phân tách động

Khi dữ liệu nằm trong **các trang lưu trữ ngoài RAM**, mô hình chi phí không chỉ là số phép so sánh khóa mà còn là **số lần truy cập trang/I/O**. Một biến thể như **extendible hashing** có thể dùng thư mục tham chiếu tới bucket và **tách bucket** khi cần, thay vì dời toàn bộ bảng theo một lần mở rộng kích thước.

Ý tưởng khái quát:

```text
Hash bits của khóa
        │
        ▼
Thư mục (dùng một số bit prefix)
        │
        ▼
Trang bucket chứa mục

Nếu bucket đầy:
    tách bucket, cập nhật tham chiếu thư mục
    (đôi khi phải mở rộng thư mục)
```

**Ưu điểm:** có thể quản lý tăng trưởng theo bucket/trang, phù hợp một số mô hình truy cập đĩa. **Đánh đổi:** tốn thư mục, có chi phí tách trang và phải bảo đảm tính bền vững, đồng bộ hay khôi phục khi có sự cố.

Đừng nhầm **extendible hashing** (cấu trúc thư mục/bucket cho lưu trữ) với **consistent hashing** (thường được dùng để phân phối khóa giữa các nút trong một hệ phân tán). Hai khái niệm giải quyết những bài toán khác nhau.

Đối với dữ liệu trên đĩa cần **truy vấn theo khoảng**, cây B/B+ có thể phù hợp hơn bảng băm vì tận dụng thứ tự khóa và trang dữ liệu. Cấu trúc “đúng” phụ thuộc dạng truy vấn.

## 10. Bảng so sánh các biến thể theo bốn mục tiêu

Các nhận định sau có tính **định hướng thiết kế**. Chúng không thay thế phép đo trên một thư viện, kích thước khóa/giá trị và tập dữ liệu thực tế.

| Biến thể | Tải phù hợp và va chạm | Thêm/xóa | Bộ nhớ, locality | Rủi ro độ trễ |
|---|---|---|---|---|
| **Chaining kiểu nút** | Cho phép `α>1`; bucket dài gây tra cứu chậm | Xóa nút đơn giản sau khi tìm; thêm thường cấp nút | Overhead nút/con trỏ; locality có thể kém | Truy vấn miss ở chain dài, cấp phát, rehash |
| **Linear probing** | Ưa bảng còn đủ chỗ; clustering tăng khi tải cao | Chèn dễ hiểu; xóa phải tombstone/dồn lại | Slot liên tiếp, cache-friendly; cần headroom | Probe dài, tombstone, resize |
| **Robin Hood** | Kiểm soát độ chênh khoảng dò; vẫn cần tải phù hợp | Chèn/xóa có thể dời nhiều mục | Tương đối gọn; địa chỉ mục dễ thay đổi | Đợt dịch chuyển, rehash, probe dài còn có thể xảy ra |
| **Cuckoo hai lựa chọn** | Lookup kiểm tra ít slot; chèn phụ thuộc đồ thị vị trí | Chèn có thể đẩy dây chuyền/rehash | Một hoặc nhiều bảng, headroom/stash tùy biến thể | **Insert** có thể có spike lớn |
| **Group probing / flat hash** | Hiệu quả khi locality và nhóm metadata được tận dụng | Cập nhật tuân thủ probe/tombstone | Metadata nhóm + vùng slot liên tiếp | Rehash, cụm probe, chi phí dời mục lớn |
| **Perfect / minimal perfect hashing** | Khóa cố định, không va chạm trên tập thiết kế | Không thích hợp cập nhật tùy ý | Có thể rất gọn sau xây dựng | Chi phí xây dựng, kiểm tra khóa ngoài tập |
| **Extendible hashing** | Bucket tách linh hoạt theo trang | Chèn có thể tách bucket/thư mục | Thư mục và trang; tối ưu I/O hơn cache CPU | I/O và đợt tách trang |

Không có “điểm cao nhất” cố định ở mọi cột. Một vài nhận định dùng từ **có thể** vì còn phụ thuộc lựa chọn container trong bucket, chính sách xóa, thuật toán hash và chi tiết phần cứng.

## 11. Tính bộ nhớ thay vì chỉ đọc `O(n)`

Giả sử mỗi mục lưu một khóa và một giá trị chiếm tổng cộng `s` byte ở dạng slot, bỏ qua căn chỉnh trong phép tính minh họa.

### 11.1. Open addressing

Với `n` mục sống và hệ số tải mục tiêu `α`, số slot cần cấp xấp xỉ:

\[
m\approx\left\lceil\frac{n}{\alpha}\right\rceil.
\]

Bộ nhớ vùng slot xấp xỉ:

\[
B_{\mathrm{slots}}\approx m\cdot s.
\]

Ví dụ: `n=70.000`, `s=24` byte/mục, chọn mục tiêu `α=0,7`:

```text
m ≈ 70.000 / 0,7 = 100.000 slot
B_slots ≈ 100.000 × 24 = 2.400.000 byte

Nếu chỉ tính vùng slot của các khóa sống:
70.000 × 24 = 1.680.000 byte

Chênh lệch vùng slot dự trữ ≈ 720.000 byte
```

Đây là **mô hình minh họa**, chưa tính căn chỉnh, metadata điều khiển, tombstone, allocator, hay việc chọn capacity là lũy thừa của hai. Một container thực có thể cấp `m` khác 100.000.

### 11.2. Chaining

Mô hình sơ bộ:

\[
B_{\mathrm{chain}}\approx m\cdot b+n\cdot(s+\ell+a),
\]

trong đó `b` là chi phí tham chiếu bucket, `\ell` là con trỏ/liên kết mỗi mục và `a` là overhead cấp phát/căn chỉnh trung bình. Tất cả tham số này **phụ thuộc triển khai**.

Với giá trị nhỏ và rất nhiều mục, overhead mỗi nút có thể đáng kể. Với giá trị lớn mà cần giữ địa chỉ ổn định, chi phí nút có thể chấp nhận được nếu đổi lại tránh phải di chuyển đối tượng thường xuyên.

### 11.3. Đỉnh bộ nhớ khi rehash

Tại thời điểm tăng bảng, có thể tồn tại **cùng lúc bảng cũ và bảng mới**, hoặc một cấu trúc di chuyển tăng dần. Do đó *peak memory* có thể cao hơn nhiều so với bộ nhớ ở trạng thái ổn định.

Khi kiểm tra giới hạn RAM, phải tính cả đỉnh bộ nhớ và thời gian cấp phát, không chỉ giá trị trung bình sau khi rehash xong.

## 12. Độ trễ trung bình và độ trễ đuôi: lý do quyết định có thể đảo chiều

Một bảng có thể rất nhanh ở đa số thao tác nhưng thỉnh thoảng rất chậm khi:

- Gặp chain/probe dài do va chạm.
- Thêm mục buộc phải **rehash**.
- Xóa nhiều rồi phải dọn tombstone hoặc dồn cụm slot.
- Chèn cuckoo dẫn tới chuỗi di chuyển dài.
- Bộ cấp phát hoặc quản lý bộ nhớ kích hoạt chi phí không đều.
- Nhiều luồng tranh chấp cùng khóa hoặc khóa toàn bảng.

### 12.1. Ví dụ chỉ số đo (không phải benchmark thực)

Giả sử trong một đợt đo minh họa:

```text
99 thao tác tra cứu mất 1 đơn vị thời gian
1 thao tác tra cứu mất 100 đơn vị

Trung bình = (99×1 + 1×100)/100 = 1,99 đơn vị
```

Một trung bình dưới 2 đơn vị **che giấu** một thao tác đắt gấp 100 lần. Khi hệ thống có SLA về độ trễ, cần xem phân phối và các phân vị, không chỉ thời gian trung bình.

Tuy nhiên, `p99` cũng phải được diễn giải đúng: với 100 phép đo, kết quả phụ thuộc định nghĩa phân vị và quy tắc nội suy. Muốn đánh giá đáng tin cậy, cần đủ số lượng phép đo và báo rõ phương pháp thống kê.

### 12.2. Kỳ vọng không phải bảo đảm thời gian thực

- **Kỳ vọng `O(1)`:** chi phí trung bình theo mô hình xác suất của hash/khóa.
- **Khấu hao `O(1)`:** tổng chi phí trên một chuỗi thao tác được phân bổ, dù một thao tác có thể `O(n)`.
- **Xấu nhất `O(log n)` của cây cân bằng:** cận toán học cho thao tác phù hợp khi bất biến cân bằng và so sánh được đảm bảo.

Nếu thành phần **không chấp nhận spike do rehash**, có thể cân nhắc dự trữ dung lượng, xây dựng bảng trước khi vào pha thời gian thực, dùng cấu trúc có cận xấu nhất rõ ràng hoặc thiết kế tái phân phối tăng dần. Những giải pháp đó lại có chi phí bộ nhớ và độ phức tạp cài đặt.

## 13. Ví dụ Python: mô phỏng linear probing, tombstone và rehash

Mã dưới đây cài một **set số nguyên** bằng open addressing/linear probing. Nó cố ý dùng hàm bucket đơn giản `key % capacity` để minh họa va chạm và đường dò. Đây **không** phải một hash set production hoặc một cơ chế chống đầu vào đối kháng.

Hợp đồng:

- Mỗi khóa khác nhau có tối đa một slot OCCUPIED.
- `add(k)` trả `True` nếu tạo mục mới, `False` nếu đã có.
- `discard(k)` xóa nếu có và trả boolean.
- `contains(k)` phải tiếp tục qua tombstone, nhưng dừng khi gặp `EMPTY`.
- Trước khi thêm khóa mới, nếu độ chiếm dụng hiệu dụng cao, bảng **rehash** để dọn tombstone hoặc tăng capacity.

```python
from __future__ import annotations
from typing import Iterator

_EMPTY = object()
_DELETED = object()


class ToyLinearProbingSet:
    def __init__(self, capacity: int = 8) -> None:
        if capacity < 4:
            raise ValueError("capacity must be at least 4")
        self._slots: list[object] = [_EMPTY] * capacity
        self._size = 0
        self._deleted = 0

    def __len__(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._slots)

    @property
    def effective_occupancy(self) -> float:
        return (self._size + self._deleted) / self.capacity

    def _positions(self, key: int):
        start = key % self.capacity
        for step in range(self.capacity):
            yield (start + step) % self.capacity

    def _find(self, key: int) -> int | None:
        for pos in self._positions(key):
            slot = self._slots[pos]
            if slot is _EMPTY:
                return None
            if slot is not _DELETED and slot == key:
                return pos
        return None

    def contains(self, key: int) -> bool:
        return self._find(key) is not None

    def _place_without_resize(self, key: int) -> None:
        # Chỉ gọi với khóa chưa tồn tại; còn ít nhất một slot
        # EMPTY hoặc DELETED.
        first_deleted: int | None = None
        for pos in self._positions(key):
            slot = self._slots[pos]
            if slot is _DELETED and first_deleted is None:
                first_deleted = pos
            if slot is _EMPTY:
                target = pos if first_deleted is None else first_deleted
                if first_deleted is not None:
                    self._deleted -= 1
                self._slots[target] = key
                self._size += 1
                return

        # Phòng trường hợp không còn EMPTY nhưng còn tombstone.
        if first_deleted is not None:
            self._slots[first_deleted] = key
            self._deleted -= 1
            self._size += 1
            return
        raise RuntimeError("no available slot")

    def _rehash(self, new_capacity: int) -> None:
        old_keys = list(self)
        self._slots = [_EMPTY] * new_capacity
        self._size = 0
        self._deleted = 0
        for key in old_keys:
            self._place_without_resize(key)

    def add(self, key: int) -> bool:
        if type(key) is not int:
            raise TypeError("keys must be integers")
        if self.contains(key):
            return False

        # Ngưỡng 70% chỉ phục vụ ví dụ, không phải hằng số chung.
        if 10 * (self._size + self._deleted + 1) >= 7 * self.capacity:
            if 10 * (self._size + 1) >= 7 * self.capacity:
                self._rehash(2 * self.capacity)  # khóa sống quá nhiều
            else:
                self._rehash(self.capacity)      # chủ yếu tombstone

        self._place_without_resize(key)
        return True

    def discard(self, key: int) -> bool:
        pos = self._find(key)
        if pos is None:
            return False
        self._slots[pos] = _DELETED
        self._size -= 1
        self._deleted += 1
        return True

    def __iter__(self) -> Iterator[int]:
        for slot in self._slots:
            if slot is not _EMPTY and slot is not _DELETED:
                yield slot  # type: ignore[misc]


s = ToyLinearProbingSet(8)
for value in (2, 10, 18):
    assert s.add(value)

assert len(s) == 3
assert s.contains(18)
assert not s.add(10)

# Trong bản đồ chơi: 2,10,18 đều có bucket gốc 2.
assert s.discard(10)
assert not s.contains(10)
assert s.contains(18)         # phải dò xuyên qua tombstone

assert s.add(26)              # có thể tái dùng slot đã xóa
assert sorted(s) == [2, 18, 26]
assert len(s) == 3

for value in range(30, 80):
    s.add(value)              # kích hoạt resize ở các ngưỡng
assert all(s.contains(v) for v in range(30, 80))
assert len(s) == 53
```

### 13.1. Bất biến then chốt

| Bất biến | Vì sao cần? |
|---|---|
| `0 ≤ size ≤ capacity` | Không có quá một mục sống/slot |
| `0 ≤ deleted ≤ capacity-size` | Đếm tombstone không âm và không trùng với mục sống |
| `size` bằng số slot chứa khóa thật | `len` và điều kiện tải đúng |
| Trên đường dò tới khóa sống không có slot `EMPTY` trước nó | Tra cứu mới không dừng sai |
| Sau rehash, tất cả khóa sống được đặt lại theo capacity mới | Không mất khóa khi đổi số slot |
| Khóa trùng không tạo thêm slot OCCUPIED | Đảm bảo set có phần tử duy nhất |

**Chi phí:** khi tải được kiểm soát và phân bố hash/thăm dò phù hợp, các thao tác thường có chi phí kỳ vọng thấp. Một lần `_rehash` phải duyệt và tái chèn các khóa sống, có thể tốn `O(n)` hoặc hơn trong một lần thực thi nếu phân bố rất bất lợi. `__iter__` quét toàn bộ vùng slot `O(m)`, không chỉ `O(n)`, bởi các vị trí `EMPTY/DELETED` cũng phải được xem xét.

### 13.2. Giới hạn ví dụ

- Đây là **mã minh họa tuần tự**, không an toàn cho đa luồng và không xử lý mọi trường hợp ứng dụng.
- Hàm `key % capacity` được chọn vì dễ tính tay, **không phải hàm hash đủ tốt cho dữ liệu tùy ý**.
- Kiểu khóa giới hạn số nguyên; phần kiểm tra ở `add` không thay thế kiểm soát API cho mọi đường gọi trong một thư viện tổng quát.
- `_rehash` cấp lại mảng và lưu danh sách khóa tạm, nên **đỉnh bộ nhớ** có thể cao hơn trạng thái thường.
- Để đánh giá một thư viện thật, hãy kiểm thử dữ liệu phân bố thực, các cận độ trễ và luật hiệu lực iterator/con trỏ của chính thư viện.

## 14. Ví dụ C++: thiết lập tải mục tiêu trước khi thêm hàng loạt

Với `std::unordered_map` trong C++, API cho phép cấu hình hệ số tải cực đại và đặt trước dung lượng bucket tương ứng. Ví dụ C++17:

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> score;

    // Đây là chính sách tải, không phải bảo đảm thời gian O(1) xấu nhất.
    score.max_load_factor(0.70f);
    score.reserve(10000);

    score.try_emplace("A", 10);
    score.try_emplace("B", 20);
    score.insert_or_assign("A", 15);

    assert(score.size() == 2);
    assert(score.at("A") == 15);
    assert(score.load_factor() <= score.max_load_factor());

    score.erase("B");
    assert(score.find("B") == score.end());
}
```

**Ý nghĩa:**

- `max_load_factor` điều chỉnh chính sách tải của container; không phải đo tốc độ trực tiếp.
- `reserve` có thể giảm số lần rehash khi biết trước số mục, nhưng **không loại bỏ va chạm** hay mọi chi phí đắt.
- API `std::unordered_map` không yêu cầu cài đặt phải là một chiến lược open addressing cụ thể; không suy ra luật con trỏ/iterator từ ví dụ Python phía trên.
- Với `std::unordered_map`, rehash có thể làm mất hiệu lực **iterator** nhưng không làm mất hiệu lực **tham chiếu/con trỏ tới phần tử hiện có** chỉ do rehash theo quy tắc chuẩn; phần tử bị xóa vẫn hết hiệu lực.
- Nếu cần container dạng flat/Robin Hood/cuckoo, phải chọn thư viện cung cấp API và các bảo đảm tương ứng; không chỉ đổi giá trị `max_load_factor` mà biến `unordered_map` thành biến thể khác.

## 15. Quy trình lựa chọn có thể áp dụng

Hãy ghi yêu cầu thành một **hợp đồng tải công việc**, rồi quyết định theo các bước sau.

### Bước 1 — Xác định loại khóa và tính chính xác

Khóa là số nguyên nhỏ, có miền liên tiếp? Nếu vậy, **mảng trực tiếp hoặc bitset** có thể tránh hash và va chạm. Nếu khóa là chuỗi dài/ID tùy ý, cần xem chi phí hash và equality. Nếu cần duyệt khóa có thứ tự, cân nhắc **cây cân bằng hoặc mảng sắp xếp** thay vì cố ép bảng băm.

### Bước 2 — Ước lượng `n` và phân bố tải

Ước lượng số khóa sống tối đa, kích thước bảng `m`, `α=n/m` và chi phí slot dự trữ. Với open addressing có xóa, đo thêm `(n+d)/m`. Nếu bảng sẽ thường xuyên gần đầy, cần cân nhắc tăng capacity hoặc đổi biến thể.

### Bước 3 — Phân loại thao tác chủ đạo

- **Đọc áp đảo, khóa nhỏ, ít xóa:** flat/group probing có thể hiệu quả nhờ locality.
- **Chèn/xóa nhiều, cần ổn định handle:** chaining kiểu nút có thể thuận tiện nếu container cam kết ổn định địa chỉ phù hợp.
- **Rất quan tâm số slot khi lookup:** cuckoo có thể phù hợp ở pha đọc; phải chấp nhận chi phí chèn bất thường.
- **Tập khóa gần như tĩnh:** perfect/minimal perfect hashing đáng cân nhắc sau khi tính chi phí xây dựng và kiểm tra khóa không thuộc tập.
- **Dữ liệu nằm trên đĩa:** xem mô hình I/O, trang bucket/extendible hashing và truy vấn phạm vi.

### Bước 4 — Định nghĩa yêu cầu độ trễ

Nếu có SLO `p99` hoặc giới hạn xấu nhất, đo cả **miss**, **insert**, **erase**, **rehash** và thời điểm gần ngưỡng tải. Nếu không cho phép spike, cần kế hoạch tránh hoặc giới hạn tác động của cấp lại bảng — có thể phải hy sinh bộ nhớ hoặc dùng cấu trúc có cận xấu nhất rõ hơn.

### Bước 5 — Xem iterator, đồng thời và bảo mật

- Ai giữ tham chiếu đến mục? Việc di chuyển mục có được phép không?
- Có nhiều reader/writer cùng truy cập không? Bản thân hash tốt **không làm cấu trúc thread-safe**.
- Khóa có đến từ nguồn không tin cậy không? Nếu có, kiểm tra phòng vệ trước *hash flooding*.
- Có cần giữ thứ tự chèn không? Một số **ordered hash map** duy trì thứ tự bằng cấu trúc bổ sung, nhưng đó là **hợp đồng khác** và có thêm chi phí.

### Bước 6 — Đo trên tập dữ liệu thật

Đo **trung bình, p95/p99**, số bước probe/độ dài chain, số lần rehash, thời gian peak và bộ nhớ thực (bao gồm peak). Thử cả khóa có cấu trúc, phân bố thưa/dày, chu kỳ thêm–xóa và kích thước mục thực tế.

## 16. Bốn tình huống chọn cấu trúc

### Tình huống A — Cache nhỏ, rất nhiều đọc

Một dịch vụ tra cứu cấu hình có khoảng 50.000 khóa ngắn, hiếm khi xóa và phần lớn truy vấn là lookup. Bộ nhớ cần gọn, dữ liệu phù hợp giữ liên tiếp.

**Hướng cân nhắc:** flat/group probing hoặc một hash map được tối ưu cho cache locality. Dự trữ đủ capacity, đo hit/miss và p99; so sánh với cây/mảng sắp xếp nếu cần thứ tự. Không thể cam kết flat nhanh hơn nếu dữ liệu giá trị rất lớn hoặc workload khác hẳn.

### Tình huống B — Bảng phiên liên tục chèn/xóa

Một dịch vụ tạo rồi hủy hàng chục nghìn phiên mỗi phút. Nếu dùng open addressing có tombstone mà không dọn, hiệu năng miss có thể xấu đi dù số phiên sống ổn định.

**Hướng cân nhắc:** chaining hoặc biến thể open addressing có chính sách dọn tombstone/backward shift được kiểm chứng. Đo số tombstone theo thời gian và độ trễ sau các chu kỳ churn, không chỉ lúc bảng mới tạo.

### Tình huống C — Bảng ánh xạ cần giữ handle đến mục

Các thành phần khác giữ con trỏ ổn định đến mục và thường yêu cầu thêm/xóa khóa khác.

**Hướng cân nhắc:** ưu tiên container có bảo đảm **ổn định con trỏ/tham chiếu** phù hợp (ví dụ một số container node-based); xem rõ trường hợp rehash và xóa chính mục. Open addressing dạng flat/Robin Hood hay dời mục thường không phù hợp nếu caller dùng địa chỉ cũ mà không cập nhật.

### Tình huống D — Danh mục từ khóa cố định

Một bộ phân tích cú pháp cần tra cứu hàng trăm từ khóa đã được xác định khi build ứng dụng, hầu như không thay đổi.

**Hướng cân nhắc:** mảng sắp xếp, perfect hashing hoặc minimal perfect hashing kết hợp kiểm tra thành viên. Trả chi phí xây dựng một lần có thể hợp lý hơn duy trì bảng băm động. Nhưng nếu thường xuyên thêm từ khóa ngoài lúc xây dựng, lợi thế sẽ giảm.

## 17. Sai lầm thường gặp

| Nhận định sai | Cách hiểu chính xác |
|---|---|
| “Hệ số tải 90% luôn tốt vì tiết kiệm RAM.” | Với một số dạng probing, tìm slot trống hoặc tra cứu miss có thể rất đắt khi gần đầy. |
| “Chaining không bao giờ va chạm.” | Chaining **xử lý** va chạm bằng bucket có nhiều mục; chain dài vẫn gây chậm. |
| “Chaining cần `α<1`.” | Một bucket có thể chứa nhiều mục, nên `α>1` vẫn hợp lệ. |
| “Open addressing chỉ cần xem `n/m`.” | Tombstone có thể làm số slot phải dò lớn hơn mức live load gợi ý. |
| “Xóa slot bị chiếm bằng cách đặt EMPTY là luôn đúng.” | Có thể cắt đứt đường dò tới khóa khác; cần tombstone hoặc dồn lại đúng quy tắc. |
| “Robin Hood giúp insert luôn `O(1)` xấu nhất.” | Chèn có thể hoán đổi/dời nhiều mục và resize; không có bảo đảm chung như vậy. |
| “Cuckoo luôn chèn trong hai bước.” | Hai vị trí ứng viên giúp lookup cơ bản; insert có thể có chuỗi đẩy hoặc rehash. |
| “Fingerprint ngắn đủ để kết luận hai khóa giống nhau.” | Vẫn phải kiểm tra equality của khóa thật. |
| “Perfect hashing hỗ trợ thêm/xóa động miễn phí.” | Lợi thế chủ yếu dành cho tập khóa được xác định khi xây dựng. |
| “Minimal perfect hash trả chỉ số hợp lệ nghĩa là khóa có mặt.” | Khóa ngoài tập cũng có thể nhận một chỉ số; cần xác minh thành viên. |
| “`O(1)` kỳ vọng nghĩa là p99 luôn thấp.” | Độ trễ đuôi còn phụ thuộc phân bố, rehash, cấp phát và môi trường chạy. |
| “Dự trữ trước capacity làm mọi insert đều `O(1)`.” | Giảm rehash không xóa va chạm và không loại chi phí của từng khóa. |
| “Mọi hash map đều giữ địa chỉ phần tử ổn định.” | Tùy node-based/flat, thao tác di chuyển và hợp đồng thư viện. |
| “Hash map tự thread-safe nếu hash function tốt.” | Truy cập đồng thời cần cơ chế đồng bộ và giao thức riêng. |
| “Cứ gọi là bảng băm thì bộ nhớ chỉ bằng kích thước các mục sống.” | Còn bucket, slot rỗng, metadata, tombstone, overhead nút và peak rehash. |

## 18. Bài tập tự luyện và gợi ý

**Bài 1 — So sánh tải.** Một bảng chaining có `n=3.000` mục và `m=1.000` bucket. Một bảng open addressing có `n=750` mục và `m=1.000` slot. Tính `α` của mỗi bảng và cho biết trạng thái nào hợp lệ.

*Gợi ý:* Chaining `α=3` vẫn hợp lệ, open addressing `α=0,75` hợp lệ. Không thể so sánh hiệu năng chỉ bằng giá trị `α` mà không biết biến thể.

**Bài 2 — Tải hiệu dụng.** Open addressing có 1.000 slot, 600 mục sống và 250 tombstone. Tính tải sống và tải hiệu dụng. Vì sao tra cứu miss có thể dài hơn dự đoán chỉ từ `α_{\mathrm{live}}`?

*Gợi ý:* Lần lượt 0,60 và 0,85. Phải dò qua tombstone vì không được coi đó là điểm dừng EMPTY.

**Bài 3 — Bảo toàn đường dò.** Với linear probing, `A`, `B`, `C` cùng hash tới slot 2 và được đặt ở slot 2,3,4. Nếu xóa `B` tại slot 3, điều gì sai khi đặt slot 3 thành EMPTY?

*Gợi ý:* Tra cứu `C` từ slot 2 có thể dừng ở slot 3 vì tưởng chưa từng có phần tử đi xa hơn. Dùng tombstone hoặc dồn lại đúng luật.

**Bài 4 — Bộ nhớ minh họa.** Có `n=80.000` mục, mỗi slot 32 byte và muốn `α=0,8`. Ước lượng số slot và vùng nhớ slot, chưa tính metadata/allocator.

*Gợi ý:* `m≈100.000`; vùng slot khoảng 3.200.000 byte. Đây không phải mức cấp phát chính xác của mọi thư viện.

**Bài 5 — Robin Hood.** Trong một slot, khóa mới đã dò 7 bước, khóa đang giữ slot chỉ dò 1 bước. Theo ý tưởng Robin Hood, điều gì có thể xảy ra và lợi ích dự kiến là gì?

*Gợi ý:* Hoán đổi hai khóa, cho khóa bị đẩy tiếp tục tìm vị trí. Ý tưởng giảm độ chênh lệch khoảng dò, đổi lại chèn phức tạp hơn.

**Bài 6 — Cuckoo.** Vì sao lookup trong cuckoo cơ bản có thể kiểm tra ít vị trí, nhưng một lần insert vẫn có thể gây độ trễ lớn?

*Gợi ý:* Lookup xem hai vị trí ứng viên; khi cả hai đã có mục, insert phải đẩy khóa cũ theo chuỗi hoặc rehash.

**Bài 7 — Perfect hash.** Một minimal perfect hash xây trên tập 1.000 từ khóa trả chỉ số 123 với chuỗi lạ không thuộc tập. Có thể kết luận chuỗi ấy đã được lưu không?

*Gợi ý:* Không. Minimal perfect chỉ đảm bảo không va chạm trên **tập đã biết**; khóa ngoài tập cần kiểm tra riêng.

**Bài 8 — Churn.** Hai bảng đều có 5.000 khóa sống. Bảng thứ nhất vừa xây xong, bảng thứ hai trải qua 100.000 lần thêm–xóa và còn nhiều tombstone. Vì sao hiệu năng có thể khác dù `n` bằng nhau?

*Gợi ý:* Số slot DELETED, cấu trúc cụm probe, cache và resize/cleanup khác nhau; cần đo cả effective occupancy.

**Bài 9 — p99.** Một thư viện có lookup trung bình thấp nhưng có một số thao tác rất chậm do probe dài. Với dịch vụ có SLO độ trễ nghiêm ngặt, nên đo thêm gì và cân nhắc đánh đổi nào?

*Gợi ý:* Đo p95/p99, miss/hit, probe length và spike resize; có thể chấp nhận thêm bộ nhớ để giảm tải hoặc chọn cấu trúc có cận xấu nhất rõ hơn.

**Bài 10 — Iterator.** Vì sao một ứng dụng đang giữ con trỏ tới mục của flat hash map có thể gặp lỗi sau khi rehash, trong khi một container node-based có thể có bảo đảm khác?

*Gợi ý:* Flat có thể di chuyển đối tượng khi thay vùng slot; node-based có thể giữ nút ở địa chỉ cũ tùy hợp đồng. Không suy đoán nếu chưa đọc quy tắc container.

**Bài 11 — Mở rộng.** Một map có `n=100.000` mục và phải cấp bảng mới rồi phân phối lại tất cả các mục. Chi phí của riêng thao tác rehash thuộc bậc nào? Vì sao không mâu thuẫn với kết luận insert khấu hao `O(1)`?

*Gợi ý:* Rehash thường tốn ít nhất `\Omega(n)` công việc và thường được mô hình hóa `O(n)` với giả định hash hợp lý. Khấu hao phân bổ chi phí của vài lần rehash qua nhiều lần insert.

**Bài 12 — Chọn cấu trúc theo cập nhật.** Một cache chèn/xóa khóa liên tục, giữ con trỏ tới phần tử và muốn tránh dời đối tượng lớn. Bạn sẽ ưu tiên nghiên cứu nhóm biến thể nào trước?

*Gợi ý:* Chaining/node-based với bảo đảm reference stability phù hợp; so chi phí cấp phát, pointer overhead và cache miss.

**Bài 13 — Khóa nhỏ, ít xóa.** Một bản đồ khóa nguyên nhỏ → giá trị 16 byte, chủ yếu đọc, có thể thay đổi số mục ít lần. Vì sao group probing/flat hashing có thể cạnh tranh tốt với chaining?

*Gợi ý:* Vùng slot liên tiếp, metadata nhóm và ít lần cấp phát nút; nhưng cần đo thực tế và tính headroom.

**Bài 14 — Khóa không tin cậy.** Hệ thống nhận khóa chuỗi tùy ý từ bên ngoài và dùng bảng băm nhanh nhưng không có phòng vệ khác. Khi chọn biến thể, vì sao phải bổ sung yêu cầu về hash flooding và giới hạn tài nguyên?

*Gợi ý:* Va chạm có chủ đích có thể tạo probe/chain dài và tiêu tốn CPU; tải bình thường không phản ánh trường hợp đối kháng.

**Bài 15 — Chọn theo lưu trữ.** Dữ liệu lớn nằm trên ổ lưu trữ, workload tra cứu chính xác theo khóa và thường thêm mục. Vì sao extendible hashing đáng cân nhắc hơn chỉ dùng một mảng hash phẳng trong RAM?

*Gợi ý:* Có thể tách bucket/trang theo nhu cầu và tối ưu số lần I/O; phải xét chi phí thư mục, split, khôi phục. Nếu còn cần truy vấn theo khoảng, B+ tree cũng đáng cân nhắc.

---

**Điểm cần nắm:** Chọn biến thể bảng băm là bài toán **đồng thời tối ưu tải, cập nhật, bộ nhớ và độ trễ**. **Chaining** dễ quản lý nút và xóa; **open addressing/linear probing** tận dụng slot liên tiếp nhưng nhạy với tải cao và tombstone; **Robin Hood** cân bằng khoảng dò bằng di chuyển mục; **cuckoo** ưu tiên số vị trí tra cứu nhưng có thể chèn tốn kém; **group probing** tận dụng metadata và locality; **perfect hashing** hợp với khóa cố định. Hãy tính `α` và độ chiếm dụng hiệu dụng, xem chi phí dời/cấp phát, kiểm tra tính ổn định tham chiếu và đo **p95/p99, peak memory, rehash** trước khi kết luận.
