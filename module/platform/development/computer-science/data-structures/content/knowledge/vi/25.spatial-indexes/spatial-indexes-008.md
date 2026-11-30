# Chèn, tách nút và ảnh hưởng của độ chồng lấn trong R-tree

**R-tree** là cấu trúc chỉ mục không gian dùng cây để tìm nhanh các đối tượng có vị trí hoặc hình học gần một vùng truy vấn. Mỗi mục trong cây lưu một **MBR** (*Minimum Bounding Rectangle* – hình chữ nhật bao nhỏ nhất) bao phủ đối tượng hoặc toàn bộ cây con. Khi chèn một đối tượng, R-tree chọn một lá cần mở rộng, cập nhật các MBR trên đường đi và tách nút nếu vượt sức chứa. Chất lượng của việc chọn lá và tách nút ảnh hưởng trực tiếp tới **độ chồng lấn giữa các MBR**: càng nhiều vùng chồng lấn, một truy vấn càng phải đi xuống nhiều nhánh.

Bài thuộc chương **Chỉ mục không gian** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng cấu trúc R-tree từ MBR, theo dõi quy trình chèn và lan truyền tách nút, phân tích các heuristic Linear Split, Quadratic Split và R*-tree, rồi cài đặt các phép đo hình chữ nhật cùng thuật toán Quadratic Split bằng Python. Trọng tâm là hiểu vì sao giảm diện tích mở rộng và độ chồng lấn có thể làm truy vấn nhanh hơn, đồng thời nhận ra R-tree dùng heuristic nên hiệu năng thực tế phụ thuộc phân bố dữ liệu.

## 1. Bài toán chỉ mục không gian

Một cơ sở dữ liệu bản đồ có thể lưu hàng triệu đối tượng:

- Vị trí cửa hàng, trạm xe buýt hoặc ATM.
- Hình học của thửa đất, tòa nhà và khu vực hành chính.
- Đường đi, vùng phủ sóng hoặc vùng ngập lụt.
- Vật thể trong game 2D hoặc hệ thống mô phỏng.

Một truy vấn có thể hỏi:

- Những cửa hàng nào nằm trong một vùng bản đồ?
- Những hình học nào giao với một vùng quy hoạch?
- Có đối tượng nào chứa điểm được nhấp vào không?
- Những vùng nào gần một khu vực quan tâm?

Nếu duyệt tuần tự mọi đối tượng, một truy vấn cần O(N) phép kiểm tra hình học với N đối tượng. R-tree tạo một chỉ mục phân cấp để loại bỏ sớm các nhóm đối tượng nằm ngoài vùng truy vấn.

## 2. MBR – hình chữ nhật bao nhỏ nhất

Trong R-tree 2D, một hình chữ nhật song song với trục tọa độ được biểu diễn bởi:

\[
R=(x_{min},y_{min},x_{max},y_{max}).
\]

MBR của một đối tượng là hình chữ nhật nhỏ nhất song song trục bao phủ toàn bộ đối tượng đó. Đối tượng có thể là điểm, đường gấp khúc, đa giác hoặc một hình học phức tạp.

Ví dụ:

~~~text
Đối tượng đa giác:

       /------\
      /        \
     |          |
      \        /
       \------/

MBR:
   +-------------+
   |  /------\   |
   | /        \  |
   ||          | |
   | \        /  |
   |  \------/   |
   +-------------+
~~~

R-tree kiểm tra MBR trước vì phép giao giữa hai hình chữ nhật rẻ hơn phép giao chính xác giữa hai đa giác phức tạp. MBR là bộ lọc ứng viên; sau khi tìm được đối tượng có MBR giao vùng truy vấn, hệ thống có thể cần kiểm tra hình học thật để loại kết quả dương tính giả.

## 3. Cấu trúc các nút của R-tree

R-tree có hai loại nút:

- **Nút lá (leaf):** chứa các mục trỏ tới đối tượng dữ liệu; mỗi mục lưu MBR của đối tượng.
- **Nút trong (internal):** chứa các mục trỏ tới nút con; mỗi mục lưu MBR bao phủ toàn bộ nút con đó.

~~~text
                       Root
                    /        \
               MBR vùng A   MBR vùng B
                 /   \         /   \
              Leaf  Leaf     Leaf  Leaf
               |     |        |     |
             Obj... Obj...   Obj... Obj...
~~~

Mỗi mục trong nút có thể xem là một cặp (MBR, pointer). Với nút lá, pointer dẫn tới đối tượng. Với nút trong, pointer dẫn tới nút con.

R-tree duy trì các tính chất:

1. Mọi đối tượng dữ liệu xuất hiện trong đúng một mục lá (trong mô hình cơ bản).
2. MBR của mỗi mục trong bao phủ tất cả MBR trong nút con tương ứng.
3. Mọi nút lá nằm ở cùng một độ sâu.
4. Mỗi nút có tối đa M mục; nút không phải root thường có tối thiểu m mục.
5. Root có quy tắc ngoại lệ: root lá có thể có ít mục; root trong thường cần ít nhất hai con.

Điều kiện tối thiểu thường chọn sao cho 2m <= M+1, để một nút tràn có M+1 mục có thể chia thành hai nút mà mỗi nút vẫn đạt tối thiểu m mục.

## 4. Vì sao cần MBR ở mọi mức?

MBR của nút trong là hình chữ nhật nhỏ nhất bao phủ tất cả MBR con:

\[
MBR(parent)=cover(MBR(child_1),\ldots,MBR(child_k)).
\]

Đây không phải hợp hình học chính xác; nó là hình chữ nhật bao nhỏ nhất của các hình chữ nhật con.

Ví dụ:

~~~text
Hai MBR con:

 A: (1, 2) -------- (4, 5)
 B:       (3, 1) -------- (7, 4)

MBR cha:
 (1, 1) ---------------- (7, 5)
~~~

Khi truy vấn, nếu MBR cha không giao vùng tìm kiếm, toàn bộ cây con bên dưới có thể bị bỏ qua. Nếu MBR cha giao vùng tìm kiếm, ta phải kiểm tra các mục con; vì vậy MBR càng rộng hoặc chồng lấn nhiều với MBR anh em thì càng ít nhánh bị loại sớm.

## 5. Diện tích, hợp và độ mở rộng MBR

Với hình chữ nhật 2D:

\[
area(R)=(x_{max}-x_{min})(y_{max}-y_{min}).
\]

MBR bao hai hình chữ nhật A và B có tọa độ:

\[
union(A,B)=
(\min x_{min},\min y_{min},\max x_{max},\max y_{max}).
\]

Khi cân nhắc đưa một mục mới R vào nút có MBR hiện tại E, diện tích mở rộng là:

\[
enlargement(E,R)=area(union(E,R))-area(E).
\]

Đây là lượng diện tích MBR phải tăng thêm để bao phủ R. Nếu R đã nằm trong E, enlargement bằng 0.

Ví dụ:

~~~text
MBR hiện tại E: [0,0] đến [4,4], area = 16
Mục mới R:      [3,3] đến [6,5]

union(E,R):     [0,0] đến [6,5], area = 30
enlargement = 30 - 16 = 14
~~~

Khi chọn lá, heuristic cơ bản ưu tiên nút có enlargement nhỏ nhất. Điều này thường hạn chế sự phình to của MBR.

## 6. Độ chồng lấn giữa hai MBR

Hai hình chữ nhật A và B có phần giao với chiều rộng và chiều cao:

\[
w=\max(0,\min(x^A_{max},x^B_{max})-\max(x^A_{min},x^B_{min}))
\]

\[
h=\max(0,\min(y^A_{max},y^B_{max})-\max(y^A_{min},y^B_{min})).
\]

Diện tích phần giao là:

\[
overlap(A,B)=w\cdot h.
\]

Nếu hai hình chỉ chạm cạnh hoặc góc, diện tích overlap bằng 0. Một số ứng dụng cần phân biệt giao hình học với giao có diện tích dương; hãy dùng quy ước nhất quán cho phép kiểm tra giao.

**Độ chồng lấn** là phần diện tích chung giữa các MBR anh em. Nếu MBR của hai nút con chồng lấn, một truy vấn đi vào vùng giao có thể phải thăm cả hai nhánh.

~~~text
Ít chồng lấn:                Nhiều chồng lấn:

+------+  +------+            +----------+
|  A   |  |  B   |            |  A   +---+|
+------+  +------+            |      | B ||
                              +------+---+
~~~

Diện tích MBR và overlap là hai tiêu chí khác nhau:

- Diện tích nhỏ giúp vùng bao gọn.
- Overlap nhỏ giúp ít nhánh cùng phải được duyệt.
- Hai MBR có thể có diện tích nhỏ nhưng vẫn chồng lấn mạnh nếu đặt gần nhau.

## 7. Quy trình chèn một đối tượng

Giả sử muốn chèn một đối tượng có MBR R. Quy trình cơ bản:

1. **ChooseLeaf:** từ root, chọn một nhánh để đi xuống tới nút lá.
2. **Insert entry:** thêm mục (R, object pointer) vào lá.
3. **Handle overflow:** nếu số mục vượt M, chia nút thành hai nút.
4. **AdjustTree:** cập nhật MBR cha; nếu nút cha tràn, tiếp tục chia lên trên.
5. **Grow root:** nếu root cũ bị chia, tạo root mới có hai mục trỏ tới hai nút kết quả.

~~~text
Chèn MBR mới
     |
     v
 ChooseLeaf
     |
     v
 Thêm vào nút lá
     |
     v
 Vượt capacity?
   /       \
 Không      Có
  |          |
  v          v
Cập nhật   Split node
MBR cha       |
  |           v
  +------> AdjustTree
               |
          Root tràn?
           /     \
         Có      Không
          |        |
       Root mới   Kết thúc
~~~

Việc chèn không chỉ là thêm một mục vào lá. Nó có thể làm MBR của mọi tổ tiên mở rộng và có thể gây ra chuỗi split lan lên root.

## 8. ChooseLeaf: chọn nhánh nào?

Với mỗi mục con có MBR E, ta tính enlargement khi thêm MBR mới R. Heuristic cơ bản:

1. Chọn mục có enlargement nhỏ nhất.
2. Nếu hòa, chọn mục có diện tích hiện tại nhỏ hơn.
3. Nếu vẫn hòa, có thể chọn nút có ít mục hơn hoặc dùng quy tắc ổn định khác.

~~~text
Mục mới R
    |
    +---- Candidate A: enlargement = 12, area = 50
    |
    +---- Candidate B: enlargement =  4, area = 80
    |
    +---- Candidate C: enlargement =  4, area = 30

Chọn C:
enlargement nhỏ nhất, rồi area nhỏ nhất trong nhóm hòa.
~~~

Mục tiêu là chọn cây con mà việc bao phủ đối tượng mới làm tăng diện tích ít nhất. Tuy nhiên, heuristic này chỉ nhìn enlargement của một nhánh tại thời điểm hiện tại; nó không bảo đảm giảm overlap toàn cục.

## 9. Pseudocode ChooseLeaf và cập nhật MBR

~~~python
def choose_leaf(root, new_mbr):
    node = root

    while not node.is_leaf:
        # Mỗi entry có MBR và con trỏ tới child.
        entry = min(
            node.entries,
            key=lambda item: (
                area(union_rect(item.mbr, new_mbr)) - area(item.mbr),
                area(item.mbr),
            ),
        )
        node = entry.child

    return node
~~~

Đây là pseudocode minh họa. Một implementation thực tế cần định nghĩa lớp Node, xử lý root rỗng, kiểm tra capacity, cập nhật MBR sau khi chèn và lan truyền split.

Khi một nút con thay đổi, MBR của mục trỏ tới nó trong cha phải được thay bằng MBR mới của nút con. Nếu MBR mới vẫn nằm trong MBR cũ, có thể giữ MBR cũ nhưng nó sẽ lỏng hơn; cập nhật chính xác thường giúp truy vấn hiệu quả hơn.

## 10. Overflow và mục tiêu của split

Một nút có capacity M bị tràn khi nhận mục thứ M+1. Ta phải phân chia M+1 mục thành hai nhóm:

- Mỗi nhóm có ít nhất m mục.
- Mỗi nhóm có không quá M mục.
- Các MBR nhóm bao phủ đúng những mục được phân vào nhóm.
- Hai nhóm nên có MBR nhỏ và ít chồng lấn.

Hai mục tiêu hình học thường được xem xét:

1. **Dead space / area:** tránh tạo MBR bao quá nhiều vùng trống.
2. **Overlap:** tránh để MBR của hai nút kết quả giao nhau quá nhiều.

Split tốt giúp giảm chi phí truy vấn sau này. Split kém có thể làm một nhánh đại diện cho vùng rất rộng và giao với nhiều vùng truy vấn.

## 11. Linear Split

Linear Split chọn hai seed theo một phép đo phân tách trên từng chiều:

1. Với mỗi chiều x và y, tìm hình chữ nhật có biên thấp nhất lớn nhất và hình có biên cao nhất nhỏ nhất.
2. Đo khoảng cách phân tách giữa hai cực trị đó.
3. Chuẩn hóa theo độ rộng toàn bộ miền trên chiều tương ứng.
4. Chọn chiều có độ phân tách chuẩn hóa lớn nhất.
5. Chọn hai mục cực trị làm seed cho hai nhóm.
6. Phân phối các mục còn lại theo heuristic enlargement/area và bảo đảm min fill.

Ưu điểm của Linear Split là nhanh, thường O(M) cho số mục trong nút khi số chiều cố định. Nhược điểm là seed có thể không tạo được phân hoạch tốt nhất về diện tích hoặc overlap.

## 12. Quadratic Split: chọn cặp seed lãng phí nhất

Quadratic Split tìm cặp mục mà nếu đặt chung vào một nhóm sẽ tạo ra nhiều diện tích bao thừa nhất.

Với hai MBR A và B, định nghĩa waste:

\[
waste(A,B)=area(union(A,B))-area(A)-area(B).
\]

Cặp có waste lớn nhất được chọn làm hai seed ban đầu.

~~~text
Seed A và B:

   +---+                 +---+
   | A |                 | B |
   +---+                 +---+
        \               /
         \             /
          +-----------+
           MBR bao cả A và B

Khoảng trống trong MBR bao là dead space.
~~~

Sau khi chọn seed, thuật toán phân phối từng mục còn lại vào nhóm phù hợp hơn.

## 13. PickNext và quy tắc phân phối của Quadratic Split

Với mỗi mục chưa phân phối E, tính:

- d1: enlargement nếu thêm E vào nhóm 1.
- d2: enlargement nếu thêm E vào nhóm 2.

Chọn mục có độ chênh lớn nhất:

\[
|d1-d2|.
\]

Mục này có quyết định phân nhóm rõ ràng nhất. Sau đó:

1. Gán E vào nhóm có enlargement nhỏ hơn.
2. Nếu hòa, chọn nhóm có MBR diện tích nhỏ hơn.
3. Nếu vẫn hòa, chọn nhóm có ít mục hơn.
4. Nếu vẫn hòa, dùng quy tắc cố định để kết quả tái lập.

Trước mỗi vòng chọn mục, kiểm tra điều kiện min fill. Nếu số mục còn lại vừa đủ để một nhóm đạt m, phải gán tất cả số mục còn lại vào nhóm đó.

## 14. Cài đặt phép đo MBR và Quadratic Split bằng Python

Đoạn mã dưới đây dùng MBR dạng tuple (xmin, ymin, xmax, ymax). Mỗi entry có dạng (mbr, payload). Hàm split trả về hai danh sách entry; nó chưa phải toàn bộ R-tree vì việc tạo node cha và lan truyền split được mô tả ở quy trình chèn.

~~~python
from itertools import combinations


def validate_rect(rect):
    xmin, ymin, xmax, ymax = rect
    if xmin > xmax or ymin > ymax:
        raise ValueError("MBR không hợp lệ")


def area(rect):
    validate_rect(rect)
    xmin, ymin, xmax, ymax = rect
    return (xmax - xmin) * (ymax - ymin)


def union_rect(a, b):
    validate_rect(a)
    validate_rect(b)
    return (
        min(a[0], b[0]),
        min(a[1], b[1]),
        max(a[2], b[2]),
        max(a[3], b[3]),
    )


def cover_rect(rectangles):
    rectangles = list(rectangles)
    if not rectangles:
        raise ValueError("Cần ít nhất một hình chữ nhật")

    result = rectangles[0]
    for rect in rectangles[1:]:
        result = union_rect(result, rect)
    return result


def enlargement(current_mbr, candidate_mbr):
    return area(union_rect(current_mbr, candidate_mbr)) - area(current_mbr)


def overlap_area(a, b):
    validate_rect(a)
    validate_rect(b)
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return width * height


def quadratic_split(entries, min_entries):
    """Chia entries[(mbr, payload), ...] bằng Quadratic Split."""
    entries = list(entries)
    count_entries = len(entries)

    if min_entries < 1:
        raise ValueError("min_entries phải >= 1")
    if count_entries < 2 * min_entries:
        raise ValueError("Không đủ entry để thỏa min fill cho hai nhóm")
    if count_entries < 2:
        raise ValueError("Cần ít nhất hai entry")

    # PickSeeds: chọn cặp có waste lớn nhất.
    best_pair = None
    best_waste = float("-inf")

    for i, j in combinations(range(count_entries), 2):
        rect_i = entries[i][0]
        rect_j = entries[j][0]
        waste = (
            area(union_rect(rect_i, rect_j))
            - area(rect_i)
            - area(rect_j)
        )
        if waste > best_waste:
            best_waste = waste
            best_pair = (i, j)

    first_index, second_index = best_pair
    group_a = [entries[first_index]]
    group_b = [entries[second_index]]
    remaining = [
        entry
        for i, entry in enumerate(entries)
        if i not in best_pair
    ]

    mbr_a = group_a[0][0]
    mbr_b = group_b[0][0]

    while remaining:
        # Nếu một nhóm chỉ có thể đạt min fill bằng cách nhận hết
        # các entry còn lại, bắt buộc phân phối tất cả cho nhóm đó.
        if len(group_a) + len(remaining) == min_entries:
            group_a.extend(remaining)
            break
        if len(group_b) + len(remaining) == min_entries:
            group_b.extend(remaining)
            break

        # PickNext: entry có chênh lệch enlargement lớn nhất.
        best_position = 0
        best_difference = float("-inf")
        best_enlargements = None

        for position, entry in enumerate(remaining):
            rect = entry[0]
            grow_a = enlargement(mbr_a, rect)
            grow_b = enlargement(mbr_b, rect)
            difference = abs(grow_a - grow_b)

            if difference > best_difference:
                best_difference = difference
                best_position = position
                best_enlargements = (grow_a, grow_b)

        entry = remaining.pop(best_position)
        grow_a, grow_b = best_enlargements

        if grow_a < grow_b:
            choose_a = True
        elif grow_b < grow_a:
            choose_a = False
        elif area(mbr_a) < area(mbr_b):
            choose_a = True
        elif area(mbr_b) < area(mbr_a):
            choose_a = False
        elif len(group_a) <= len(group_b):
            choose_a = True
        else:
            choose_a = False

        if choose_a:
            group_a.append(entry)
            mbr_a = union_rect(mbr_a, entry[0])
        else:
            group_b.append(entry)
            mbr_b = union_rect(mbr_b, entry[0])

    return group_a, group_b


rectangles = [
    ((0, 0, 2, 2), "A"),
    ((1, 1, 3, 3), "B"),
    ((8, 0, 10, 2), "C"),
    ((9, 1, 11, 3), "D"),
    ((4, 7, 5, 8), "E"),
]

assert area((0, 0, 2, 3)) == 6
assert enlargement((0, 0, 2, 2), (3, 0, 4, 2)) == 4
assert overlap_area((0, 0, 3, 3), (2, 2, 4, 4)) == 1

left_group, right_group = quadratic_split(rectangles, min_entries=2)
assert len(left_group) >= 2
assert len(right_group) >= 2
assert len(left_group) + len(right_group) == len(rectangles)
assert {entry[1] for entry in left_group + right_group} == {
    "A", "B", "C", "D", "E"
}
~~~

Với K mục trong nút tràn, việc xét mọi cặp seed tốn O(K²). Mỗi vòng PickNext có thể quét các mục còn lại và tính enlargement, nên tổng chi phí vẫn O(K²) khi số chiều cố định. K thường là M+1 và được giới hạn bởi capacity của nút.

## 15. AdjustTree và split lan truyền lên root

Sau khi một lá được chia thành hai nút:

1. Cập nhật MBR của mục cha trỏ tới lá cũ.
2. Thêm mục mới trỏ tới lá vừa tạo.
3. Nếu cha không tràn, tiếp tục cập nhật MBR lên tổ tiên.
4. Nếu cha tràn, split cha thành hai nút và tiếp tục đưa hai mục mới lên cấp trên.
5. Nếu split tới root, tạo root mới có hai mục trỏ tới hai nút kết quả.

~~~text
Trước split:

             Parent
            /      \
        Leaf A    Leaf B

Leaf A tràn và được chia:

             Parent
           /    |     \
      Leaf A1 Leaf A2 Leaf B

Nếu Parent tràn:

              New Root
              /     \
          Parent 1  Parent 2
~~~

R-tree vẫn giữ mọi lá ở cùng độ sâu vì split thay một nút bằng hai nút cùng cấp; khi root bị split, root mới được tạo thêm một mức cho toàn bộ cây.

## 16. R*-tree: tối ưu overlap kỹ hơn

R*-tree là biến thể cải thiện heuristic chèn và split của R-tree. Một số ý tưởng chính:

- Khi chọn nhánh gần lá, xem xét **mức tăng overlap với các anh em**, rồi mới xét enlargement và area.
- Khi split, chọn trục phân chia dựa trên tổng margin của các phân phối hợp lệ.
- Trên trục đã chọn, chọn phân phối có overlap nhỏ nhất; nếu hòa, xét tổng area.
- Có thể dùng **forced reinsertion**: khi một nút không phải root tràn lần đầu ở một mức trong một lần chèn, lấy một số mục xa tâm nút ra và chèn lại từ root. Việc này giúp tái phân bố mục thay vì split ngay.

R*-tree thường tạo chỉ mục có chất lượng truy vấn tốt hơn các heuristic R-tree cơ bản, đặc biệt khi dữ liệu phân bố không đều hoặc có nhiều hình chữ nhật chồng lấn. Đổi lại, chèn phức tạp hơn và có thể phát sinh nhiều công việc tái chèn.

### Overlap enlargement khi chọn nhánh

Với candidate E và MBR mới R, ta so sánh tổng overlap của E với các MBR anh em trước và sau khi mở rộng:

\[
\Delta overlap =
\sum_{S\ne E}overlap(union(E,R),S)
-\sum_{S\ne E}overlap(E,S).
\]

Ở mức gần lá, R*-tree ưu tiên candidate có delta overlap nhỏ; sau đó dùng enlargement và area để phá hòa. Mục tiêu là tránh tạo thêm giao nhau giữa các nhánh lá, nơi một truy vấn vùng có thể phải thăm nhiều cây con.

Ví dụ pseudocode cho tiêu chí này:

~~~python
def overlap_enlargement(candidate_mbr, new_mbr, sibling_mbrs):
    before = sum(
        overlap_area(candidate_mbr, sibling)
        for sibling in sibling_mbrs
    )
    expanded = union_rect(candidate_mbr, new_mbr)
    after = sum(
        overlap_area(expanded, sibling)
        for sibling in sibling_mbrs
    )
    return after - before


def choose_subtree(entries, new_mbr, at_leaf_parent):
    # entries chứa các cặp (mbr, child).
    def score(index):
        candidate_mbr = entries[index][0]
        grow = enlargement(candidate_mbr, new_mbr)
        siblings = [
            entry[0]
            for j, entry in enumerate(entries)
            if j != index
        ]
        if at_leaf_parent:
            return (
                overlap_enlargement(candidate_mbr, new_mbr, siblings),
                grow,
                area(candidate_mbr),
            )
        return (grow, area(candidate_mbr))

    return min(range(len(entries)), key=score)
~~~

Đây là phần minh họa tiêu chí chọn nhánh; một R*-tree hoàn chỉnh còn cần thuật toán split theo margin và overlap, cùng cơ chế forced reinsertion.

## 17. Vì sao overlap ảnh hưởng số nhánh phải tìm?

Truy vấn vùng Q thường đi theo quy tắc:

1. Kiểm tra Q có giao MBR của mục hiện tại không.
2. Nếu không giao, bỏ qua toàn bộ cây con.
3. Nếu giao, đi xuống nút con.
4. Tại lá, kiểm tra MBR đối tượng; sau đó có thể kiểm tra hình học chính xác.

Nếu MBR anh em không chồng lấn, một vùng truy vấn nhỏ thường chỉ giao một hoặc vài nhánh. Nếu MBR chồng lấn mạnh, cùng một Q có thể giao nhiều mục cha và khiến truy vấn thăm nhiều nhánh.

~~~text
Overlap thấp:

      +------+  +------+
      |  A   |  |  B   |
      +------+  +------+
          Q
       +--+
       |Q |
       +--+

Overlap cao:

      +-------------+
      |   A     +---+--+
      |         |  B   |
      +---------+------+
             Q
          +------+
          |  Q   |
          +------+

Q có thể phải đi vào cả A và B.
~~~

Overlap không phải yếu tố duy nhất: diện tích MBR, hình dạng đối tượng, kích thước truy vấn, phân bố dữ liệu và fanout đều ảnh hưởng số nút được thăm. Một heuristic split tốt giảm overlap kỳ vọng, không bảo đảm mọi truy vấn đều chỉ đi một nhánh.

## 18. Độ phức tạp và hiệu năng truy vấn

Gọi N là số đối tượng, M là số mục tối đa mỗi nút, m là số mục tối thiểu và h là chiều cao cây.

| Thao tác | Chi phí điển hình |
| --- | --- |
| Kiểm tra một MBR giao query | O(1) trong số chiều cố định |
| Quét các mục trong một nút | O(M) |
| ChooseLeaf | O(Mh) |
| Linear Split một nút tràn | O(M) với số chiều cố định |
| Quadratic Split một nút tràn | O(M²) |
| Cập nhật MBR dọc đường đi | O(Mh) nếu phải quét lại từng nút |
| Truy vấn vùng | Phụ thuộc số nút có MBR giao query; worst-case O(N) |

Với mức lấp đầy tối thiểu m, chiều cao có xu hướng bị chặn theo O(log_m N) (ngoại lệ root). Chèn đi xuống một đường chọn lá, rồi có thể split lan truyền lên đường đó. Với M cố định, chi phí chèn thường tăng theo chiều cao cây cộng chi phí split tại các mức.

Không nên khẳng định mọi truy vấn R-tree đều O(log N). Do MBR chồng lấn, truy vấn vùng có thể phải đi qua nhiều nhánh và trong trường hợp xấu nhất thăm gần như toàn bộ cây, O(N). Trong thực tế, chất lượng MBR và overlap thường quyết định hiệu năng hơn một công thức log đơn giản.

R-tree được thiết kế cho chỉ mục phân trang: M thường được chọn sao cho một nút vừa một page hoặc block lưu trữ. Fanout lớn làm cây thấp hơn và giảm số lần đọc page, nhưng mục quá lớn hoặc MBR quá rộng làm giảm hiệu quả loại nhánh.

## 19. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Coi MBR là hình học chính xác của đối tượng | Có nhiều kết quả ứng viên giả | Kiểm tra hình học thật ở bước cuối |
| Chỉ tối thiểu diện tích mà bỏ qua overlap | Nhiều nhánh truy vấn cùng được thăm | Theo dõi overlap giữa MBR anh em |
| Chọn lá chỉ dựa vào diện tích hiện tại | MBR mới có thể phải mở rộng rất nhiều | So sánh enlargement trước, area sau |
| Split không bảo đảm min fill | Nút quá thưa, cây tốn page và mất cân bằng dung lượng | Kiểm tra m và điều kiện phân phối phần còn lại |
| Không cập nhật MBR cha sau split | Truy vấn có thể bỏ sót đối tượng | Lan truyền MBR mới lên root |
| Quên xử lý root split | Cây mất cấu trúc hoặc mất một nhánh | Tạo root mới có hai mục con |
| Nhầm overlap với enlargement | Chọn nhánh hoặc split sai mục tiêu | Tính riêng area enlargement và overlap area |
| Dùng Quadratic Split mà không xét min fill | Một nhóm có thể không đủ mục | Bắt buộc phân phối phần còn lại khi cần |
| Giả định R-tree query luôn O(log N) | Ước lượng hiệu năng quá lạc quan | Phân tích overlap và worst case O(N) |
| Dùng tọa độ không cùng hệ quy chiếu | MBR và truy vấn không còn cùng không gian | Chuẩn hóa CRS trước khi index |
| Bỏ qua hình học kéo dài hoặc rất lớn | MBR rộng, overlap cao | Chọn chiến lược dữ liệu/biến thể chỉ mục phù hợp |

### Checklist sau mỗi lần chèn

1. Mọi MBR lá bao phủ đúng đối tượng tương ứng.
2. Mọi MBR trong bao phủ toàn bộ MBR của nút con.
3. Mỗi nút không root có số mục trong [m,M].
4. Mọi lá ở cùng độ sâu.
5. Nếu split root, root mới có hai nhánh hợp lệ.
6. Mỗi mục dữ liệu xuất hiện đúng một lần.
7. Các phép tính area, enlargement và overlap không âm khi áp dụng đúng định nghĩa.
8. Truy vấn vùng được kiểm tra với phép duyệt tuần tự trên tập dữ liệu nhỏ để đối chiếu.

## 20. Quy trình chọn heuristic và câu hỏi tự kiểm tra

Khi triển khai hoặc đánh giá R-tree:

1. **Xác định hình học:** điểm, đoạn, đa giác hay MBR nhiều chiều; thống nhất hệ tọa độ.
2. **Chọn capacity:** chọn M theo kích thước page/node và đặt min fill m hợp lệ.
3. **Định nghĩa MBR:** bảo đảm MBR cha luôn bao phủ mọi mục con.
4. **Chọn nhánh:** bắt đầu bằng minimal enlargement; cân nhắc overlap enlargement ở mức gần lá như R*-tree.
5. **Chọn split:** Linear Split nếu ưu tiên tốc độ; Quadratic Split nếu muốn heuristic dead-space tốt hơn; R*-tree nếu cần giảm overlap kỹ hơn.
6. **Lan truyền thay đổi:** cập nhật MBR cha, split nút tràn và tạo root mới nếu cần.
7. **Đo chất lượng:** theo dõi diện tích MBR, overlap giữa anh em, số nút thăm/query và số lần đọc page.
8. **Kiểm thử dữ liệu khó:** điểm tập trung, hình chữ nhật dài, vùng lớn, dữ liệu phân cụm và truy vấn có kích thước khác nhau.
9. **Đối chiếu baseline:** chạy cùng tập truy vấn bằng quét tuần tự để xác nhận kết quả không bị bỏ sót.

### Câu hỏi tự kiểm tra

1. MBR là gì và vì sao R-tree dùng MBR thay vì kiểm tra hình học thật ở mọi mức?
2. Nút lá và nút trong của R-tree lưu những loại mục nào?
3. Vì sao mọi nút lá phải nằm ở cùng độ sâu?
4. area(R) và enlargement(E,R) được tính như thế nào?
5. Overlap giữa hai MBR khác enlargement ở điểm nào?
6. ChooseLeaf chọn nhánh theo tiêu chí cơ bản nào?
7. Điều gì xảy ra khi một nút nhận mục thứ M+1?
8. PickSeeds của Quadratic Split tối đa hóa đại lượng nào?
9. PickNext chọn mục chưa phân phối dựa trên chênh lệch nào?
10. Vì sao split phải bảo đảm min fill?
11. Linear Split chọn seed dựa trên phân tách theo chiều như thế nào?
12. R*-tree dùng overlap enlargement ở bước nào?
13. Forced reinsertion có mục đích gì?
14. Vì sao overlap cao làm truy vấn vùng phải thăm nhiều nhánh?
15. Vì sao không thể khẳng định mọi truy vấn R-tree là O(log N)?

**Ghi nhớ:** R-tree lưu MBR ở mọi mức để loại bỏ cây con không giao vùng truy vấn. Khi chèn, ChooseLeaf thường tối thiểu hóa **area enlargement**; khi nút tràn, split phải thỏa min fill và cố gắng giảm **dead space/overlap**. Linear Split nhanh, Quadratic Split chọn seed bằng waste và phân phối bằng chênh lệch enlargement, còn R*-tree tối ưu overlap kỹ hơn và có thể forced reinsertion. MBR chồng lấn càng nhiều, truy vấn càng dễ phải đi nhiều nhánh; vì thế chất lượng split là yếu tố quan trọng của hiệu năng R-tree.
