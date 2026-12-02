# Vector trie và dãy bất biến có truy cập theo vị trí

Dãy bất biến (immutable sequence) giữ nguyên nội dung sau khi được tạo. Khi cần thay một phần tử hoặc thêm phần tử mới, chương trình tạo một phiên bản mới; phiên bản cũ vẫn có thể được đọc. Danh sách liên kết bất biến làm tốt thao tác thêm ở đầu và chia sẻ phần đuôi, nhưng truy cập phần tử theo chỉ số phải đi qua các nút lần lượt. Nếu ứng dụng cần vừa giữ nhiều phiên bản vừa truy cập theo vị trí hiệu quả, **persistent vector** là một lựa chọn phù hợp.

Persistent vector thường được xây dựng bằng **vector trie**: một cây phân nhánh lớn, trong đó các nhóm bit của chỉ số quyết định nhánh cần đi qua. Khi cập nhật, cấu trúc chỉ sao chép các nút trên đường tới phần tử thay đổi và chia sẻ những nhánh còn lại. Nhiều phiên bản vì thế có thể dùng chung phần lớn dữ liệu mà vẫn giữ trạng thái độc lập.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Vector trie kết hợp ý tưởng của mảng, cây và structural sharing để cân bằng giữa truy cập theo vị trí và chi phí tạo phiên bản.

## 1. Vì sao cần dãy bất biến có truy cập theo vị trí?

Một mảng mutable thường cung cấp truy cập theo chỉ số O(1), nhưng nếu cần giữ phiên bản cũ sau mỗi lần cập nhật, cách đơn giản là sao chép toàn bộ mảng. Với n phần tử, một lần thay đổi có thể cần O(n) thời gian và O(n) bộ nhớ mới.

Danh sách liên kết bất biến có chi phí thêm đầu O(1) và chia sẻ phần đuôi rất tốt. Tuy nhiên, để đọc phần tử ở chỉ số i, phải đi qua i liên kết, tốn O(i) thời gian. Nó không phù hợp nếu ứng dụng thường xuyên truy cập hoặc cập nhật vị trí bất kỳ.

Persistent vector tìm cách kết hợp hai đặc điểm:

- Truy cập phần tử theo vị trí trong thời gian O(log_B n), với B là hệ số phân nhánh của cây.
- Cập nhật một vị trí chỉ tạo mới các nút trên đường đi, còn các nhánh không đổi được chia sẻ.
- Thêm phần tử cuối thường có chi phí O(1) khấu hao nhờ vùng đuôi (tail) có kích thước giới hạn.

Với hệ số phân nhánh lớn như 32, chiều cao cây nhỏ trong thực tế. Truy cập không phải O(1) theo định nghĩa tiệm cận, nhưng số tầng thường chỉ là một vài bước.

## 2. Vector trie là gì?

Trie là cây mà đường đi được chọn từ từng phần của khóa. Với vector trie, khóa chính là chỉ số phần tử. Thay vì dùng một bit ở mỗi tầng, cây thường dùng một nhóm bit để chọn một trong B nhánh.

Một thiết kế phổ biến chọn:

~~~text
B = 32
bits_per_level = 5
~~~

Vì 2^5 = 32, mỗi tầng dùng 5 bit của chỉ số để chọn một nhánh trong tối đa 32 nhánh. Nút trong có thể chứa tối đa 32 tham chiếu con; nút lá chứa tối đa 32 giá trị.

Sơ đồ đơn giản:

~~~text
                 root
          /        |        \
       child0    child1    child2 ...
        /           \
    leaf nodes     leaf nodes
      /                 \
 [32 values]         [32 values]
~~~

Đây là cây phân nhánh theo nhóm chỉ số. Một vector có n phần tử được chia thành các khối lá; các nút phía trên định tuyến tới khối chứa vị trí cần truy cập.

### 2.1. Tách chỉ số thành các nhóm bit

Với B = 32, mỗi tầng dùng 5 bit. Ở một tầng có độ dịch shift, chỉ số nhánh được tính khái niệm như sau:

~~~text
child_index = (i >> shift) AND 31
~~~

Khi đi xuống tầng thấp hơn, giảm shift đi 5. Ở lá, 5 bit thấp nhất chọn vị trí trong khối:

~~~text
leaf_offset = i AND 31
~~~

Ví dụ, chỉ số 1.234 được biểu diễn nhị phân rồi chia thành các nhóm 5 bit. Mỗi nhóm chọn một nhánh ở một tầng; nhóm thấp nhất chọn ô trong lá. Không cần so sánh tuần tự với từng phần tử.

### 2.2. Bất biến định tuyến

Ở mỗi tầng, một nút đại diện cho một khoảng chỉ số. Mỗi nhánh con tương ứng với một khối con liên tiếp trong khoảng đó. Khi truy cập chỉ số i, thuật toán phải chọn đúng nhánh có chứa i.

Các bất biến quan trọng:

1. Tất cả phiên bản dùng cùng quy tắc chia chỉ số thành nhóm bit.
2. Một nhánh con chỉ chứa các vị trí thuộc khoảng mà nhánh đó đại diện.
3. Nút lá lưu giá trị theo đúng offset của chỉ số.
4. Những nút đã được phiên bản khác chia sẻ không bị sửa sau khi công bố.
5. Phần tử nằm ngoài kích thước vector không được truy cập dù nhánh hoặc ô vật lý có thể đã được cấp phát.

## 3. Cấu trúc thực tế: trie và tail

Persistent vector thường không đưa mọi phần tử vào trie. Nó giữ một vùng **tail** cho tối đa B phần tử cuối cùng. Tail là một mảng nhỏ chứa phần đuôi của vector hiện tại.

Lý do dùng tail: phần tử mới thường được thêm ở cuối. Nếu tail còn chỗ, thao tác append chỉ cần tạo một tail mới chứa thêm phần tử; không phải thay đổi cây.

Mô hình gồm:

- **count:** tổng số phần tử.
- **shift:** độ cao hoặc mức bit dùng để định tuyến trong trie.
- **root:** gốc của cây chứa các khối trước tail.
- **tail:** mảng nhỏ chứa tối đa B phần tử cuối.

Nếu tail chứa t phần tử, chỉ số đầu tiên của tail là **tail_start = count - t**. Mọi chỉ số từ tail_start đến count - 1 được đọc trong tail; các chỉ số nhỏ hơn được định tuyến qua trie.

~~~text
Vector
  count
  shift
  root
   |
   v
  trie --------> các khối lá trước tail
  tail --------> [phần tử cuối ...]
~~~

Tail có thể rỗng khi vector rỗng hoặc khi các phần tử cuối vừa được đưa vào trie theo quy tắc của triển khai. Các chi tiết biên phụ thuộc cách cài đặt; điều quan trọng là mọi chỉ số hợp lệ phải được phân loại đúng giữa phần trie và tail.

### 3.1. Vì sao tail giúp append nhanh?

Nếu tail có ít hơn B phần tử, append tạo một tail mới bằng cách sao chép tối đa B giá trị và thêm phần tử mới. Vì B cố định, lượng sao chép bị chặn bởi một hằng số.

Khi tail đã đầy, khối tail cũ được đưa vào trie như một nút lá; phần tử mới bắt đầu một tail mới. Việc đưa khối vào cây có thể cần sao chép đường từ gốc tới vị trí khối mới, đôi khi phải tăng chiều cao cây. Những lần này tốn O(log_B n), nhưng chỉ xảy ra sau mỗi B phần tử được thêm. Do đó, append có chi phí O(1) khấu hao với B cố định trong thiết kế vector trie có tail.

## 4. Truy cập phần tử theo chỉ số

Thao tác get(i) kiểm tra chỉ số, sau đó chọn tail hoặc trie:

1. Nếu i nằm trong tail, đọc trực tiếp tail[i - tail_start].
2. Nếu i nằm trước tail, đi từ root xuống các nhánh bằng nhóm bit của i.
3. Tại nút lá, lấy giá trị ở offset i AND (B - 1).

Giả mã khái niệm cho phần trie:

~~~text
array_for(root, shift, i):
    node = root
    while shift > 0:
        slot = (i >> shift) AND (B - 1)
        node = node.children[slot]
        shift = shift - bits_per_level
    return node.values

get(vector, i):
    if i < 0 or i >= vector.count:
        return OUT_OF_RANGE

    if i >= tail_start(vector):
        return vector.tail[i - tail_start(vector)]

    leaf = array_for(vector.root, vector.shift, i)
    return leaf[i AND (B - 1)]
~~~

Với B = 32, bits_per_level = 5. Số nút được đi qua tỷ lệ với chiều cao trie, tức O(log_B n). Nếu phần tử ở tail, thao tác là O(1).

## 5. Cập nhật một vị trí mà không sửa phiên bản cũ

Thao tác thường được gọi là set, assoc hoặc update. Nếu i nằm trong tail, tạo một bản sao tail, thay đúng vị trí rồi trả về vector mới với cùng root. Nếu i nằm trong trie, tạo bản sao các nút trên đường từ root tới lá, thay giá trị trong lá mới và giữ nguyên các nhánh khác.

~~~text
do_set(node, shift, i, value):
    new_node = copy(node)

    if shift == 0:
        new_node.values[i AND (B - 1)] = value
    else:
        slot = (i >> shift) AND (B - 1)
        new_node.children[slot] =
            do_set(node.children[slot], shift - bits_per_level, i, value)

    return new_node

set(vector, i, value):
    require 0 <= i < vector.count

    if i >= tail_start(vector):
        new_tail = copy(vector.tail)
        new_tail[i - tail_start(vector)] = value
        return Vector(vector.count, vector.shift, vector.root, new_tail)

    new_root = do_set(vector.root, vector.shift, i, value)
    return Vector(vector.count, vector.shift, new_root, vector.tail)
~~~

Đây là giả mã mô tả path copying; triển khai thực tế có thể dùng nút mảng, bitmap hiện diện hoặc các tối ưu riêng. Điểm cốt lõi là hàm không sửa node đầu vào.

### 5.1. Ví dụ chia sẻ sau cập nhật

Giả sử vector có bốn khối lá:

~~~text
V0 root
  |
  +-- A
  +-- B
  +-- C
  +-- D
~~~

Ta thay một phần tử trong khối C. Phiên bản mới chỉ cần tạo bản sao của root, nhánh dẫn tới C và lá C:

~~~text
V0 root                 V1 root'
  |                       |
  +-- A                   +-- A
  +-- B                   +-- B
  +-- C                   +-- C'
  +-- D                   +-- D
~~~

A, B và D được chia sẻ. C' chứa giá trị mới; C vẫn được V0 sử dụng. Vì các nút dùng chung không bị sửa, hai phiên bản cho kết quả đọc độc lập.

### 5.2. Chi phí cập nhật

Nếu trie có chiều cao h, một cập nhật trong trie tạo khoảng O(h) nút mới và tốn O(h) thời gian, tức O(log_B n). Nếu chỉ thay một phần tử trong tail, cần sao chép tối đa B phần tử, nên chi phí là O(B), được xem là O(1) khi B cố định.

Không có bản sao đầy đủ của vector. Bộ nhớ mới tỷ lệ với đường đi bị thay đổi và vùng tail nếu thao tác nằm trong tail.

## 6. Thêm phần tử cuối

Thao tác append hoặc conj tạo vector mới với phần tử ở cuối:

~~~text
append(vector, value):
    if tail has fewer than B values:
        new_tail = copy(tail)
        add value to new_tail
        return Vector(count + 1, shift, root, new_tail)

    new_root, new_shift = push_full_tail_into_trie(root, shift, tail)
    return Vector(count + 1, new_shift, new_root, [value])
~~~

push_full_tail_into_trie là bước đưa khối tail đã đầy vào cây. Nó tìm vị trí khối kế tiếp, sao chép đường đi cần thay đổi và có thể tạo root mới nếu cây hiện tại đã hết sức chứa ở độ cao đang có.

### 6.1. Khi nào cây tăng chiều cao?

Một nút ở mỗi tầng có tối đa B nhánh. Khi toàn bộ vị trí mà root hiện tại có thể định tuyến đã được dùng, việc thêm một khối lá mới cần tạo root cao hơn một tầng. Root mới thường có một nhánh trỏ tới cây cũ và một nhánh trỏ tới đường dẫn mới.

Tăng chiều cao không xảy ra ở mỗi lần append. Nó chỉ xảy ra khi số khối vượt sức chứa của mức hiện tại, nên chi phí cao hơn được phân tán trên nhiều lần thêm.

### 6.2. Append có thực sự là O(1)?

Có hai cách diễn đạt cần phân biệt:

- **Chi phí từng lần:** phần lớn lần append chỉ sao chép tail có tối đa B phần tử, nhưng lần tail đầy phải sao chép một đường trong trie, tốn O(log_B n).
- **Chi phí khấu hao:** vì một khối chỉ được đẩy vào trie sau B lần thêm và số lần tăng chiều cao rất hiếm, chi phí trung bình trên một chuỗi append là O(1) với B cố định.

Vì vậy, không nên nói mọi lần append đều có worst-case O(1). Bảo đảm phù hợp là O(1) khấu hao; một số lần thêm có thể tốn O(log_B n).

## 7. Xóa phần tử cuối

Thao tác pop tạo vector mới bỏ phần tử cuối. Nếu tail còn nhiều hơn một phần tử, tạo tail mới bỏ giá trị cuối. Nếu tail chỉ còn một phần tử, triển khai cần lấy khối lá cuối cùng từ trie làm tail mới, đồng thời tạo đường dẫn mới và có thể giảm chiều cao root nếu một tầng không còn cần thiết.

Do phải cập nhật trie khi tail rỗng hoặc sắp rỗng, một số lần pop có thể tốn O(log_B n). Với thiết kế tail và trie chuẩn, chi phí pop thường được mô tả là O(1) khấu hao. Cần kiểm tra riêng quy ước xử lý vector rỗng và trường hợp vector chỉ có một phần tử.

~~~text
pop(vector):
    require vector.count > 0

    if tail has more than one value:
        return Vector(count - 1, shift, root, tail without last value)

    new_tail = rightmost_leaf_before_tail(root)
    new_root = remove_rightmost_leaf_persistently(root)
    new_root, new_shift = shrink_root_if_possible(new_root, shift)
    return Vector(count - 1, new_shift, new_root, new_tail)
~~~

Giả mã tập trung vào ý tưởng. Các triển khai thực tế cần xử lý trường hợp khối cuối rỗng, nhánh trống và root có thể rút gọn.

## 8. Độ phức tạp và bộ nhớ

Gọi n là số phần tử, B là hệ số phân nhánh cố định và h = O(log_B n) là chiều cao trie:

| Thao tác | Chi phí điển hình | Giải thích |
|---|---:|---|
| get(i) | O(log_B n), O(1) nếu ở tail | Đi qua các tầng hoặc đọc tail |
| set(i, value) | O(log_B n) | Sao chép đường tới lá; tail được sao chép với kích thước giới hạn |
| append | O(1) khấu hao; O(log_B n) ở lần đẩy tail | Thêm vào tail hoặc sao chép đường trong trie |
| pop | O(1) khấu hao; O(log_B n) ở lần lấy khối từ trie | Bỏ tail hoặc cập nhật đường cuối |
| Duyệt toàn vector | O(n) | Đọc các khối theo thứ tự |
| Bộ nhớ một vector | O(n) | Lưu giá trị và các nút trie |
| Bộ nhớ mới cho set | O(log_B n) nút | Chỉ tạo đường bị ảnh hưởng |

Nếu giữ u phiên bản và mỗi phiên bản thực hiện một lần set, tổng bộ nhớ tăng thêm thường là O(u log_B n) nút trong mô hình mỗi cập nhật chỉ đổi một vị trí. Nếu các phiên bản append liên tiếp, phần tail và các đường được đẩy vào trie cũng được chia sẻ; tổng số nút phụ thuộc số lần khối được đưa vào cây và số lần root tăng chiều cao.

Đây là mức phân tích theo số nút, chưa tính kích thước cố định của mỗi nút và vùng tail. Với B = 32, mỗi nút có thể chứa tối đa 32 tham chiếu hoặc giá trị. Hệ số phân nhánh lớn làm cây nông hơn nhưng nút rộng hơn.

## 9. So sánh với mảng và danh sách liên kết bất biến

| Tiêu chí | Mảng mutable | Danh sách liên kết bất biến | Persistent vector |
|---|---|---|---|
| Truy cập theo chỉ số | O(1) | O(n) | O(log_B n), thường rất ít tầng |
| Thay một phần tử | O(1) tại chỗ | O(i) nếu giữ phiên bản cũ | O(log_B n) |
| Thêm đầu | O(n) nếu dịch phần tử | O(1) | Không hiệu quả trong vector trie cơ bản; thường cần O(n) hoặc cấu trúc khác |
| Thêm cuối | O(1) khấu hao với mảng động | O(n) nếu không có cấu trúc đuôi riêng | O(1) khấu hao |
| Giữ phiên bản cũ | Cần sao chép hoặc log | Tự nhiên nhờ chia sẻ đuôi | Tự nhiên nhờ chia sẻ nhánh |
| Duyệt tuần tự | Rất tốt về locality | Theo con trỏ | Theo khối, locality tốt hơn danh sách |
| Bộ nhớ bổ sung khi cập nhật | Không nếu sửa tại chỗ; O(n) nếu snapshot | O(1) thêm đầu; O(i) cập nhật giữa | O(log_B n) nút cho set |

Persistent vector phù hợp khi cần truy cập theo vị trí và giữ lịch sử. Danh sách bất biến phù hợp khi thao tác chủ yếu ở đầu và cần chia sẻ đuôi. Mảng mutable vẫn tốt nhất nếu chỉ cần một trạng thái hiện tại, không cần giữ phiên bản và ưu tiên truy cập liên tục nhanh.

## 10. Hệ số phân nhánh B ảnh hưởng thế nào?

Tăng B làm giảm chiều cao vì mỗi tầng định tuyến được tới nhiều nhánh hơn:

~~~text
height ≈ log_B(n)
~~~

Nhưng nút lớn hơn cần nhiều tham chiếu hoặc ô hơn. Điều này có thể tăng chi phí sao chép một nút, bộ nhớ trống trong nút và áp lực cache.

| Hệ số B | Số bit chọn nhánh | Đặc điểm |
|---:|---:|---|
| 4 | 2 | Nút nhỏ, cây sâu hơn |
| 16 | 4 | Nút vừa, ít tầng hơn |
| 32 | 5 | Lựa chọn phổ biến trong persistent vector |
| 64 | 6 | Nút rộng hơn, cây có thể nông hơn |

Không có B tối ưu cho mọi môi trường. Cần cân nhắc kích thước tham chiếu, cache line, kích thước dữ liệu, chi phí sao chép nút và số phần tử. Một triển khai có thể chọn B cố định theo kiến trúc hoặc thư viện.

## 11. Giới hạn của vector trie và các biến thể

### 11.1. Nối hai vector

Nối hai vector không đơn giản như append một phần tử. Nếu chỉ lặp qua vector thứ hai rồi append từng giá trị, thời gian là O(m) cho m phần tử, cộng chi phí khấu hao của các lần append. Cách này đúng nhưng không tận dụng tối đa các khối cây có thể chia sẻ.

**Relaxed Radix Balanced Tree (RRB-tree)** là một biến thể hỗ trợ nối, tách và cắt vector hiệu quả hơn. Nó cho phép các nút lưu thêm kích thước tích lũy hoặc thông tin kích thước nhánh để xử lý cây không hoàn toàn cân theo nhóm bit cố định. Các thao tác concat và split có thể đạt O(log n) hoặc O(log n + chi phí cấu trúc liên quan) trong thiết kế RRB phù hợp, đồng thời vẫn hỗ trợ chia sẻ cấu trúc.

### 11.2. Cập nhật hàng loạt

Nếu cần thay đổi nhiều vị trí rải rác, việc tạo đường mới riêng cho từng vị trí có thể lặp lại nhiều công việc. Một triển khai có thể gom cập nhật theo nhánh chung hoặc dùng builder tạm thời có quyền sửa nút chưa công bố, rồi đóng băng thành vector bất biến. Builder giảm chi phí tạo nút trong một đợt cập nhật nhưng phải bảo đảm không sửa các nút đang được phiên bản khác chia sẻ.

### 11.3. Cấu trúc bất biến và giá trị mutable

Vector trie có thể bất biến ở cấu trúc nhưng vẫn chứa tham chiếu tới đối tượng mutable. Nếu đối tượng đó thay đổi, các phiên bản cùng tham chiếu sẽ quan sát thay đổi. Muốn phiên bản phản ánh snapshot sâu, cần dùng giá trị bất biến hoặc sao chép/quản lý dữ liệu lồng bên trong.

## 12. Ví dụ ứng dụng

### 12.1. Lịch sử trạng thái giao diện

Một trình soạn thảo lưu danh sách các phần tử trên màn hình. Khi người dùng thay đổi một phần tử tại vị trí i, persistent vector tạo phiên bản mới bằng cách sao chép đường tới vị trí đó. Các phần tử không đổi được chia sẻ. Undo chỉ cần quay về gốc của phiên bản trước; redo chọn lại gốc phiên bản sau.

### 12.2. Snapshot cấu hình theo phiên bản

Một dịch vụ giữ vector các quy tắc xử lý theo thứ tự ưu tiên. Khi thay đổi một quy tắc, hệ thống tạo vector mới và tiếp tục phục vụ các tác vụ đọc đang dùng phiên bản cũ. Những tác vụ bắt đầu sau khi phiên bản mới được công bố có thể dùng gốc mới.

### 12.3. Dữ liệu phân tích theo thời điểm

Một hệ thống lưu vector các giá trị theo ngày. Mỗi ngày mới được append; khi sửa một ngày đã có, hệ thống tạo phiên bản mới với path copying. Các báo cáo cũ vẫn có thể đọc snapshot tương ứng mà không cần sao chép toàn bộ chuỗi dữ liệu.

### 12.4. Ngăn xếp và hàng đợi

Persistent vector có thể làm nền cho stack hoặc hàng đợi khi cần truy cập theo vị trí hoặc giữ phiên bản. Tuy nhiên, nếu chỉ cần push/pop ở đầu, danh sách liên kết bất biến đơn giản và tiết kiệm hơn. Nếu cần FIFO với thao tác hai đầu, có thể dùng persistent queue dựa trên hai danh sách hoặc finger tree tùy yêu cầu.

## 13. Bất biến và lỗi triển khai thường gặp

### Không sửa nút đã công bố

Khi một nút trie được nhiều phiên bản tham chiếu, không được sửa mảng con hoặc giá trị bên trong. Cập nhật phải sao chép nút trước khi thay đổi. Có thể dùng builder mutable cho nút mới chưa được chia sẻ, nhưng khi công bố phiên bản thì nút phải trở thành bất biến.

### Tính sai nhánh từ nhóm bit

Sai shift, mask hoặc offset có thể khiến hai chỉ số khác nhau truy cập cùng một vị trí hoặc đọc nhầm khối. Hãy dùng cùng một quy tắc phân nhóm bit cho get, set, append và pop.

### Nhầm kích thước với sức chứa

Trie có thể đã cấp phát một số ô chưa chứa phần tử hợp lệ. count mới là nguồn xác định chỉ số nào được phép đọc. Không được xem mọi ô vật lý tồn tại trong nút là phần tử của vector.

### Xử lý tail không nhất quán

Khi tail đầy, phải đưa đúng khối tail cũ vào trie và tạo tail mới. Nếu tính sai tail_start, một phần tử có thể xuất hiện hai lần hoặc bị bỏ sót giữa tail và trie.

### Không tăng hoặc giảm chiều cao đúng lúc

Khi trie vượt sức chứa, cần tạo root mới; khi pop làm root chỉ còn một nhánh không cần thiết, có thể rút gọn chiều cao. Quên các bước này có thể làm đường định tuyến sai hoặc khiến cây tăng chiều cao không cần thiết.

### Dùng vector cho thao tác không phù hợp

Persistent vector tối ưu truy cập theo vị trí, cập nhật điểm và append cuối. Nếu ứng dụng thường xuyên chèn ở giữa hoặc nối các vector lớn, hãy cân nhắc RRB-tree, rope hoặc cấu trúc khác có thao tác tương ứng hiệu quả hơn.

## 14. Quy trình chọn cấu trúc

Trước khi dùng persistent vector, hãy xác định:

1. Có cần giữ các phiên bản cũ hay chỉ cần trạng thái hiện tại?
2. Tần suất truy cập theo chỉ số so với thêm/bỏ đầu hoặc cuối là bao nhiêu?
3. Cập nhật thường đổi một vị trí hay nhiều vùng?
4. Có cần nối, tách hoặc cắt vector thường xuyên không?
5. Kích thước vector và số phiên bản đồng thời có thể đạt tới mức nào?
6. Giá trị lưu trong vector có bất biến sâu hay chỉ là tham chiếu tới đối tượng mutable?

Nếu cần truy cập theo chỉ số, append cuối và nhiều phiên bản, persistent vector là lựa chọn cân bằng. Nếu chỉ thêm/bỏ đầu, persistent linked list thường đơn giản hơn. Nếu cần nối và split thường xuyên, xem xét RRB-tree hoặc finger tree. Nếu không cần lịch sử, mảng động mutable có thể cho truy cập và locality tốt hơn.

## 15. Ghi nhớ

Vector trie là cây phân nhánh dùng các nhóm bit của chỉ số để định tuyến tới phần tử. Persistent vector thường kết hợp trie với tail chứa tối đa B phần tử cuối. get và set cần O(log_B n) bước trong trường hợp tổng quát; set chỉ sao chép đường tới lá và chia sẻ các nhánh không đổi. Append và pop thường có O(1) khấu hao nhờ tail, dù một số lần phải đẩy hoặc lấy khối từ trie và tốn O(log_B n).

Persistent vector phù hợp với dãy cần truy cập theo vị trí và giữ nhiều phiên bản. Hãy duy trì bất biến của nút, dùng nhất quán các nhóm bit, phân biệt kích thước logic với sức chứa vật lý và quản lý tail đúng. Khi cần nối hoặc tách vector hiệu quả, cân nhắc các biến thể như RRB-tree thay vì giả định vector trie cơ bản tối ưu cho mọi thao tác.
