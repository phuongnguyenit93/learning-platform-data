# Tập hợp thưa (sparse set) và ánh xạ hai chiều giữa phần tử với vị trí

**Sparse set** lưu một tập con của miền khóa số nguyên đã biết bằng hai mảng có quan hệ ngược nhau: mảng **dense** chứa các phần tử đang hoạt động ở đầu mảng, còn mảng **sparse** ánh xạ mỗi khóa trong miền về vị trí của nó trong dense. Nhờ kiểm tra chéo vị trí sparse với phần tử dense, ta kiểm tra membership chính xác trong O(1). Khi xóa, ta chuyển phần tử cuối dense vào chỗ trống rồi cập nhật ánh xạ, vì vậy thêm, xóa và kiểm tra đều O(1) trong mô hình mảng truy cập trực tiếp.

Bài thuộc chương **Khóa số nguyên** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng sparse set từ miền khóa hữu hạn, giải thích ánh xạ hai chiều và bất biến của hai mảng, chứng minh vì sao kiểm tra chéo không tạo false positive, theo dõi thao tác xóa bằng swap-with-last, rồi cài đặt SparseSet bằng Python. Phần cuối so sánh sparse set với hash set/dict, phân tích bộ nhớ theo kích thước miền U và số phần tử đang có N, cùng các giới hạn về miền khóa và tính ổn định của vị trí.

## 1. Bài toán: tập con của miền số nguyên

Giả sử một hệ thống quản lý các mã số nguyên từ 0 đến 999.999, nhưng tại một thời điểm chỉ có vài nghìn mã đang hoạt động. Ta cần:

- Kiểm tra một mã có đang thuộc tập không.
- Thêm một mã nếu nó chưa có.
- Xóa một mã nếu nó đang có.
- Tìm vị trí của mã trong một mảng đặc.
- Lấy phần tử đang nằm tại một vị trí.

Một hash set xử lý được các thao tác membership, nhưng sparse set có thể cung cấp thêm ánh xạ trực tiếp giữa khóa và vị trí trong mảng dense. Cấu trúc này đặc biệt hữu ích khi khóa là số nguyên thuộc miền hữu hạn và cần thao tác nhanh với một tập con của miền đó.

Gọi:

- U là số khóa có thể có trong miền.
- N là số khóa hiện đang có trong tập, với 0 <= N <= U.

Ví dụ miền [0, 9] có U = 10, còn tập đang chứa {2, 5, 8} có N = 3.

## 2. Hai mảng tạo thành sparse set

Sparse set dùng hai mảng:

- **dense:** lưu các phần tử đang có trong tập ở các vị trí từ 0 đến N-1.
- **sparse:** với mỗi khóa trong miền, lưu vị trí dự kiến của khóa đó trong dense.

~~~text
Tập đang có: {2, 5, 8}

dense:
index:  0  1  2
value:  2  5  8

sparse:
key:    0  1  2  3  4  5  6  7  8  9
value:  -  -  0  -  -  1  -  -  2  -

N = 3
~~~

Ở đây sparse[2] = 0, sparse[5] = 1 và sparse[8] = 2. Dấu - biểu diễn một vị trí chưa có ánh xạ hợp lệ.

Ánh xạ hai chiều:

- Từ phần tử tới vị trí: sparse[key].
- Từ vị trí tới phần tử: dense[index].

Hai mảng không cần lưu hai bản sao của cùng một quan hệ theo cách dư thừa: dense lưu danh sách phần tử đang hoạt động, còn sparse cung cấp đường truy cập trực tiếp từ miền khóa.

## 3. Bất biến cốt lõi

Sparse set duy trì các bất biến:

1. 0 <= N <= U.
2. Các phần tử đang có nằm liên tục trong dense[0:N].
3. Mọi phần tử trong dense[0:N] là duy nhất.
4. Với mọi vị trí i trong [0,N), nếu x = dense[i] thì sparse[x] = i.
5. Một khóa x thuộc tập khi và chỉ khi vị trí i = sparse[x] nằm trong [0,N) và dense[i] == x.

Điều kiện cuối cùng là phép kiểm tra quan trọng:

\[
contains(x)\iff
0\le sparse[x]<N
\land dense[sparse[x]]=x.
\]

Không đủ nếu chỉ kiểm tra sparse[x] < N, vì sparse[x] có thể là giá trị cũ còn sót lại sau khi x bị xóa. Phép so sánh ngược dense[sparse[x]] == x xác nhận rằng vị trí đó hiện thực sự chứa đúng khóa x.

## 4. Vì sao cần kiểm tra chéo?

Giả sử sparse được khởi tạo bằng -1. Sau khi thêm 2, 5, 8:

~~~text
dense  = [2, 5, 8]
sparse = [-1, -1, 0, -1, -1, 1, -1, -1, 2, -1]
N = 3
~~~

Nếu khóa 6 chưa từng được thêm, sparse[6] vẫn là -1 nên kiểm tra thất bại.

Nhưng sau khi xóa một phần tử, một ô sparse có thể giữ vị trí cũ. Vì vậy sparse set không dựa riêng vào giá trị trong sparse; nó kiểm tra:

1. Vị trí có không âm.
2. Vị trí nhỏ hơn N.
3. dense tại vị trí đó có đúng bằng khóa đang hỏi.

Nhờ điều kiện thứ ba, một ánh xạ cũ không thể khiến khóa đã xóa bị nhận nhầm là đang có.

## 5. Membership trong O(1)

Với miền khóa bắt đầu từ 0, kiểm tra x:

~~~python
index = sparse[x]
present = 0 <= index < size and dense[index] == x
~~~

Chỉ có một số phép truy cập mảng và so sánh, không phụ thuộc N. Đây là membership chính xác, không phải xác suất như Bloom filter.

Nếu khóa thuộc miền [L,H] thay vì [0,U), ta đổi khóa thành slot:

\[
slot(x)=x-L,\qquad U=H-L+1.
\]

Sau đó dùng sparse[slot(x)] để tra vị trí. Phần tử trong dense vẫn lưu khóa gốc x, giúp phép kiểm tra chéo dễ hiểu.

## 6. Thêm phần tử

Để thêm x:

1. Kiểm tra x đã có chưa.
2. Nếu đã có, không thay đổi cấu trúc.
3. Nếu chưa có, đặt vị trí mới là N.
4. Ghi dense[N] = x.
5. Ghi sparse[x] = N.
6. Tăng N lên 1.

~~~text
Trước:
dense = [2, 5, 8]
N = 3

Thêm 6:
dense[3] = 6
sparse[6] = 3
N = 4

Sau:
dense = [2, 5, 8, 6]
~~~

Không cần dịch các phần tử cũ. Nếu kiểm tra membership trước khi thêm, thao tác thêm là O(1) và không tạo phần tử trùng.

## 7. Xóa bằng swap-with-last

Xóa phần tử ở giữa dense mà dịch toàn bộ phần tử phía sau sẽ tốn O(N). Sparse set dùng mẹo **swap-with-last**:

1. Tìm vị trí i của x bằng sparse[x].
2. Lấy phần tử cuối y = dense[N-1].
3. Ghi y vào dense[i].
4. Cập nhật sparse[y] = i.
5. Giảm N đi 1.

~~~text
Trước:
index:  0  1  2  3
dense:  2  5  8  6
             ^
             xóa 5 tại i = 1

Chuyển phần tử cuối 6 vào vị trí 1:
dense:  2  6  8  6
sparse[6] = 1
N = 3

Phần đang hoạt động:
dense[0:3] = [2, 6, 8]
~~~

Phần tử 6 xuất hiện ở ô cuối cũ trong hình minh họa nhưng ô đó nằm ngoài vùng hoạt động sau khi N giảm. Không cần xóa hoặc đặt lại ô sparse của khóa 5; kiểm tra chéo sẽ nhận ra ánh xạ cũ không còn hợp lệ.

## 8. Vì sao xóa vẫn O(1)?

Xóa chỉ thực hiện:

- Một lần tra sparse[x].
- Một lần đọc phần tử cuối dense[N-1].
- Một lần ghi vào dense[i].
- Một lần cập nhật sparse[y].
- Một lần giảm N.

Số thao tác không phụ thuộc số phần tử trong tập. Vì vậy xóa là O(1) với mảng truy cập trực tiếp.

Trường hợp xóa phần tử cuối cũng đúng:

- Khi i = N-1, y chính là x.
- Ghi x vào lại vị trí cũ không làm thay đổi nội dung.
- Giảm N khiến vị trí đó nằm ngoài vùng hoạt động.
- sparse[x] có thể vẫn là N-1, nhưng N mới bằng N-1, nên kiểm tra index < N thất bại.

## 9. Ánh xạ hai chiều: phần tử ↔ vị trí

Sparse set cung cấp hai thao tác:

- position_of(x): trả vị trí x trong dense nếu x đang có.
- element_at(i): trả phần tử đang ở vị trí i nếu i thuộc vùng hoạt động.

~~~text
Phần tử -- sparse --> vị trí -- dense --> phần tử

        sparse[8] = 2
8 ------------------------> 2
                              |
                              | dense[2]
                              v
                              8
~~~

Ánh xạ này rất hữu ích cho thuật toán cần duy trì tập phần tử hoạt động và đồng thời truy cập chúng theo vị trí. Tuy nhiên, vị trí không ổn định: khi xóa một phần tử, phần tử cuối có thể chuyển sang vị trí vừa trống.

Nếu một thành phần khác lưu vị trí dense lâu dài, nó phải được cập nhật khi có thao tác xóa làm swap. Sparse set không bảo đảm chỉ số ổn định như ID.

## 10. Miền khóa không bắt đầu từ 0

Nhiều bài toán dùng khóa nguyên âm, khóa bắt đầu từ một số lớn hoặc mã có khoảng giới hạn:

- Mã cảm biến từ 100.000 đến 199.999.
- ID nội bộ từ -500 đến 499.
- Ô lưới được mã hóa thành số nguyên trong một miền đã biết.

Đặt L là khóa nhỏ nhất. Slot của khóa x:

\[
slot=x-L.
\]

Ví dụ miền [-5, 4] có U = 10:

| Khóa x | Slot x - L |
| ---: | ---: |
| -5 | 0 |
| -2 | 3 |
| 0 | 5 |
| 4 | 9 |

Phải kiểm tra 0 <= slot < U trước khi truy cập sparse. Không được dùng khóa âm trực tiếp làm chỉ số Python vì chỉ số âm sẽ truy cập từ cuối mảng.

## 11. Cài đặt SparseSet bằng Python

Lớp dưới đây nhận miền khóa nguyên [min_key, min_key + universe_size - 1]. Mảng sparse có U ô; dense chỉ chứa N phần tử đang hoạt động. Phương thức contains trả False với khóa ngoài miền, còn add báo lỗi để tránh âm thầm bỏ qua dữ liệu sai.

~~~python
class SparseSet:
    def __init__(self, universe_size, min_key=0):
        if type(universe_size) is not int or universe_size <= 0:
            raise ValueError("universe_size phải là số nguyên dương")
        if type(min_key) is not int:
            raise TypeError("min_key phải là số nguyên")

        self.universe_size = universe_size
        self.min_key = min_key
        self.max_key = min_key + universe_size - 1

        # sparse[slot] là vị trí dự kiến của khóa trong dense.
        self.sparse = [-1] * universe_size

        # Chỉ dense[0:len(dense)] chứa phần tử đang hoạt động.
        self.dense = []

    def __len__(self):
        return len(self.dense)

    def _slot(self, key):
        if type(key) is not int:
            raise TypeError("Khóa phải là số nguyên")

        slot = key - self.min_key
        if not 0 <= slot < self.universe_size:
            raise ValueError("Khóa nằm ngoài miền đã khai báo")
        return slot

    def contains(self, key):
        if type(key) is not int:
            return False

        slot = key - self.min_key
        if not 0 <= slot < self.universe_size:
            return False

        index = self.sparse[slot]
        return (
            0 <= index < len(self.dense)
            and self.dense[index] == key
        )

    def add(self, key):
        slot = self._slot(key)
        if self.contains(key):
            return False

        index = len(self.dense)
        self.dense.append(key)
        self.sparse[slot] = index
        return True

    def remove(self, key):
        if not self.contains(key):
            return False

        slot = key - self.min_key
        index = self.sparse[slot]
        last_key = self.dense[-1]

        # Đưa phần tử cuối vào chỗ trống.
        self.dense[index] = last_key
        self.sparse[last_key - self.min_key] = index

        # Ô sparse của key bị xóa được để lại dưới dạng stale.
        # contains() kiểm tra chéo nên stale entry không gây false positive.
        self.dense.pop()
        return True

    def position_of(self, key):
        if not self.contains(key):
            return None
        return self.sparse[key - self.min_key]

    def element_at(self, index):
        if type(index) is not int or not 0 <= index < len(self.dense):
            raise IndexError("Vị trí nằm ngoài vùng dense đang hoạt động")
        return self.dense[index]

    def __contains__(self, key):
        return self.contains(key)

    def __iter__(self):
        return iter(self.dense)


items = SparseSet(universe_size=10, min_key=100)
assert items.add(102)
assert items.add(105)
assert items.add(109)
assert not items.add(105)  # Không thêm trùng.

assert items.contains(105)
assert items.position_of(109) == 2
assert items.element_at(1) == 105

assert items.remove(105)
assert not items.contains(105)
assert items.contains(109)
assert items.position_of(109) == 1
assert items.element_at(1) == 109

assert not items.remove(105)
assert not items.contains(999)  # Ngoài miền.
~~~

Phương thức remove không cần đặt sparse[slot] = -1. Giá trị cũ có thể còn đó, nhưng không vượt qua được phép kiểm tra dense[index] == key trong vùng hoạt động.

## 12. Kiểm tra invariant sau thao tác

Trong lúc phát triển, có thể viết hàm kiểm tra bất biến để phát hiện lỗi cập nhật ngược:

~~~python
def assert_sparse_set_invariants(sparse_set):
    dense = sparse_set.dense
    sparse = sparse_set.sparse

    assert len(dense) <= sparse_set.universe_size
    assert len(set(dense)) == len(dense)

    for index, key in enumerate(dense):
        slot = key - sparse_set.min_key
        assert 0 <= slot < sparse_set.universe_size
        assert sparse[slot] == index
        assert sparse_set.contains(key)


assert_sparse_set_invariants(items)
~~~

Kiểm tra này tốn O(N) do duyệt dense và tạo set tạm, nên chỉ dùng trong test/debug, không gọi sau mỗi thao tác trong đường chạy hiệu năng.

## 13. Chứng minh tính đúng đắn

Ta chứng minh bằng quy nạp theo chuỗi thao tác.

**Trạng thái ban đầu:** dense rỗng, N = 0. Không có index nào thỏa 0 <= index < N, nên mọi khóa đều bị xem là không có. Các bất biến đúng.

**Sau add(x):**

- Nếu x đã có, cấu trúc không đổi.
- Nếu x chưa có, ghi x vào dense[N], ghi sparse[x] = N, rồi tăng N.
- Mọi phần tử cũ giữ nguyên vị trí và ánh xạ.
- Phần tử mới có ánh xạ đúng hai chiều.
- x không trùng phần tử cũ nên dense vẫn duy nhất.

**Sau remove(x):**

- Nếu x không có, cấu trúc không đổi.
- Nếu x có ở vị trí i, lấy phần tử cuối y.
- Ghi y vào dense[i] và cập nhật sparse[y] = i.
- Giảm N, khiến ô cuối cũ ra khỏi vùng hoạt động.
- Mọi phần tử khác ngoài y giữ nguyên vị trí; y có ánh xạ mới đúng.
- Ánh xạ cũ của x không còn hợp lệ: nếu i là vị trí cuối, index cũ nằm ngoài vùng hoạt động; nếu i không phải cuối, dense[i] chứa y khác x.

Do đó, sau mỗi thao tác, các bất biến tiếp tục đúng. Phép kiểm tra chéo nhận đúng mọi phần tử đang có và từ chối mọi phần tử không có.

## 14. Độ phức tạp thời gian

Gọi U là kích thước miền khóa và N là số phần tử hiện tại:

| Thao tác | Độ phức tạp |
| --- | --- |
| Khởi tạo sparse array | O(U) |
| contains(x) | O(1) |
| add(x) | O(1) |
| remove(x) | O(1) |
| position_of(x) | O(1) |
| element_at(i) | O(1) |
| Duyệt toàn bộ tập | O(N) |
| Kiểm tra tất cả invariant | O(U + N) trong bản kiểm tra trên |

Các thao tác chính dùng số lần truy cập mảng cố định. Với Python, list.append có O(1) khấu hao; pop() ở cuối là O(1).

## 15. Độ phức tạp bộ nhớ và ý nghĩa của chữ “thưa”

Sparse set dùng:

- Mảng sparse có U ô để ánh xạ mọi khóa trong miền.
- Mảng dense có N phần tử đang hoạt động (cộng capacity dự phòng của list trong runtime).

Vì vậy bộ nhớ là **O(U + N)**; do N <= U, có thể viết O(U) theo miền khóa. Cấu trúc này làm thao tác nhanh và dense gọn theo số phần tử đang có, nhưng sparse array vẫn tỷ lệ với toàn bộ miền.

Chữ “thưa” nói tới việc chỉ lưu phần tử đang hoạt động trong dense, không có nghĩa mọi biến thể sparse set đều dùng bộ nhớ chỉ O(N). Nếu U cực lớn và N rất nhỏ, mảng sparse U ô có thể quá tốn bộ nhớ.

Ví dụ:

| Miền U | Số phần tử N | Nhận xét |
| ---: | ---: | --- |
| 10.000 | 100 | Sparse set có thể phù hợp |
| 1.000.000 | 5.000 | Có thể phù hợp nếu mảng sparse chấp nhận được |
| 10^12 | 1.000 | Mảng sparse trực tiếp không khả thi |

Với miền cực lớn, cân nhắc hash set/dict, phân trang sparse theo block hoặc nén tọa độ nếu biết trước tập khóa.

## 16. Sparse set so với hash set và dict

| Tiêu chí | Sparse set | Hash set | Dict |
| --- | --- | --- | --- |
| Miền khóa | Số nguyên trong miền hữu hạn đã biết | Khóa hashable tổng quát | Khóa hashable tổng quát |
| Membership | O(1) worst-case theo mô hình mảng | O(1) kỳ vọng | O(1) kỳ vọng |
| Thêm/xóa | O(1) | O(1) kỳ vọng | O(1) kỳ vọng |
| Ánh xạ phần tử → vị trí dense | Trực tiếp qua sparse | Không có sẵn | Có thể tự lưu |
| Ánh xạ vị trí → phần tử | Trực tiếp qua dense | Không có sẵn | Cần cấu trúc phụ |
| Thứ tự phần tử | Không ổn định sau xóa | Không phải thứ tự dense index | Giữ thứ tự chèn trong Python hiện đại |
| Bộ nhớ | O(U + N) | O(N) kỳ vọng | O(N) kỳ vọng |
| Khóa ngoài miền | Không hỗ trợ trực tiếp | Hỗ trợ nếu hashable | Hỗ trợ nếu hashable |

Sparse set hữu ích khi U đủ vừa bộ nhớ và cần ánh xạ hai chiều rất nhanh. Hash set/dict phù hợp hơn khi khóa có miền rộng, thưa thực sự hoặc không phải số nguyên trong một khoảng liên tục.

## 17. Vị trí dense không phải ID ổn định

Sau khi xóa, phần tử cuối có thể được chuyển sang vị trí bị xóa. Ví dụ:

~~~text
Trước: dense = [10, 20, 30, 40]
Xóa 20:
Sau:   dense = [10, 40, 30]

Vị trí của 40 thay đổi từ 3 thành 1.
~~~

Vì vậy:

- Dùng position_of(x) để lấy vị trí hiện tại.
- Không lưu vị trí cũ qua nhiều thao tác xóa/thêm nếu không cập nhật lại.
- Nếu cần ID ổn định cho phần tử, dùng một ID riêng và map ID sang dữ liệu/vị trí.
- Nếu cần giữ thứ tự chèn, sparse set cơ bản không phù hợp vì swap-with-last phá thứ tự.

## 18. Ứng dụng thực tế

Sparse set thường hữu ích trong các bài toán có miền chỉ số hữu hạn:

- **Entity-component systems (ECS):** lưu các entity đang có một component; dense array duyệt nhanh, sparse array ánh xạ entity ID sang vị trí.
- **Đồ thị với đỉnh đánh số liên tục:** lưu tập đỉnh đang hoạt động hoặc tập đỉnh đã thăm trong miền V.
- **Thuật toán tìm kiếm:** quản lý tập trạng thái đang mở/đã phát hiện khi mã trạng thái là số nguyên trong miền hữu hạn.
- **Game và mô phỏng:** quản lý ID đối tượng đang hoạt động trong một không gian ID có giới hạn.
- **Tập phần tử được đánh dấu:** thêm/xóa/kiểm tra nhanh mà không cần khởi tạo hoặc xóa toàn bộ mảng đánh dấu ở mọi vòng.

Với miền lớn nhưng mỗi vòng chỉ có ít phần tử, một biến thể dùng timestamp hoặc phân trang có thể tiết kiệm chi phí reset/khởi tạo; cần chọn đúng cấu trúc theo workload.

## 19. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ kiểm tra sparse[x] < N | Stale index có thể nhận nhầm phần tử đã xóa | Kiểm tra thêm dense[index] == x và index >= 0 |
| Xóa bằng cách dịch dense | Mỗi lần xóa tốn O(N) | Dùng swap-with-last |
| Quên cập nhật sparse của phần tử được chuyển | Ánh xạ hai chiều không còn đúng | Gán sparse[last_key] = removed_index |
| Quên giảm N sau khi xóa | Ô cuối cũ vẫn bị xem là đang hoạt động | Giảm size đúng một lần |
| Dùng khóa âm trực tiếp làm chỉ số | Python truy cập từ cuối mảng | Dùng offset key - min_key |
| Cho miền U quá lớn | Mảng sparse chiếm bộ nhớ không hợp lý | Dùng hash set/dict hoặc phân trang |
| Giả định vị trí dense ổn định | Tham chiếu vị trí cũ trỏ sang phần tử khác | Lấy lại vị trí hoặc dùng ID ổn định |
| Thêm trùng mà vẫn append | Dense chứa phần tử trùng, phá invariant | Kiểm tra contains trước khi thêm |
| Dùng sparse set cho khóa bất kỳ | Không có slot trực tiếp trong miền | Chọn hash set/dict |
| Nghĩ dense luôn giữ thứ tự chèn | Xóa có thể chuyển phần tử cuối lên giữa | Không phụ thuộc thứ tự hoặc dùng cấu trúc khác |

Các trường hợp biên nên kiểm thử:

- Miền có một khóa duy nhất.
- Tập rỗng; thêm phần tử đầu tiên.
- Thêm cùng một khóa nhiều lần.
- Xóa phần tử đầu, giữa và cuối dense.
- Xóa khóa không tồn tại.
- Xóa rồi thêm lại cùng khóa.
- Khóa nhỏ nhất, lớn nhất và ngoài miền.
- Miền có khóa âm.
- Xóa phần tử cuối sau nhiều lần swap liên tiếp.

## 20. Quy trình chọn sparse set và câu hỏi tự kiểm tra

Trước khi dùng sparse set:

1. **Xác định miền khóa:** khóa có phải số nguyên và nằm trong [L,H] đã biết không?
2. **Tính U:** U = H - L + 1; kiểm tra mảng sparse U ô có vừa bộ nhớ không.
3. **Ước lượng N:** số phần tử hoạt động và tỷ lệ N/U.
4. **Xác định yêu cầu vị trí:** vị trí dense có thể thay đổi sau xóa hay phải ổn định?
5. **Duy trì hai chiều:** mỗi dense[i] phải có sparse[slot] = i.
6. **Kiểm tra membership:** luôn xác nhận index nằm trong [0,N) và dense[index] đúng bằng khóa.
7. **Xóa bằng swap:** chuyển phần tử cuối vào chỗ trống, cập nhật sparse rồi giảm N.
8. **Chọn cấu trúc thay thế:** nếu U quá lớn hoặc khóa không nằm trong miền liên tục, cân nhắc hash set/dict.
9. **Kiểm thử invariant:** đối chiếu membership và ánh xạ hai chiều sau chuỗi add/remove ngẫu nhiên.

### Câu hỏi tự kiểm tra

1. Sparse set dùng hai mảng nào và mỗi mảng có vai trò gì?
2. Vì sao sparse array cần có kích thước theo miền U?
3. Điều kiện chính xác để xác nhận x có trong tập là gì?
4. Vì sao chỉ kiểm tra sparse[x] < N là chưa đủ?
5. Khi thêm x, hai mảng được cập nhật theo thứ tự nào?
6. Vì sao xóa bằng swap-with-last giữ được O(1)?
7. Nếu xóa phần tử cuối dense, vì sao không cần xóa ô sparse tương ứng?
8. Làm thế nào hỗ trợ miền khóa [L,H] có khóa âm?
9. Ánh xạ element-to-position và position-to-element được thực hiện ra sao?
10. Vì sao vị trí dense không ổn định sau thao tác xóa?
11. Sparse set tốn O(U+N) bộ nhớ; điều này có ý nghĩa gì khi U rất lớn?
12. Khi nào hash set/dict phù hợp hơn sparse set?
13. Sparse set khác Bloom filter ở bảo đảm membership như thế nào?
14. Những bất biến nào phải được kiểm tra sau swap-with-last?
15. Vì sao sparse set hữu ích trong entity-component system?

**Ghi nhớ:** sparse set kết hợp dense chứa N phần tử đang hoạt động với sparse ánh xạ miền U khóa về vị trí dense. Membership chính xác khi 0 <= sparse[slot] < N và dense[sparse[slot]] == key. Thêm ghi vào cuối dense; xóa chuyển phần tử cuối vào chỗ trống rồi cập nhật ánh xạ ngược. Các thao tác chính O(1), nhưng bộ nhớ O(U + N), nên cấu trúc phù hợp nhất khi miền số nguyên hữu hạn đủ nhỏ và vị trí dense có thể thay đổi sau xóa.
