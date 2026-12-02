# Cây B+-tree dưới góc nhìn chỉ mục lưu trên thiết bị

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta lựa chọn cấu trúc dữ liệu dựa trên bất biến, thao tác cần hỗ trợ và chi phí thời gian, bộ nhớ. Ở chương **Dữ liệu ngoài bộ nhớ**, cây B+-tree là cấu trúc quan trọng để xây dựng chỉ mục cho tập dữ liệu lớn hơn RAM. Điểm mấu chốt khi nhìn B+-tree như một chỉ mục trên thiết bị lưu trữ là: ta tổ chức cây theo **trang (page)**, sao cho mỗi lần đọc một nút có thể lấy được nhiều khóa và con trỏ trong cùng một lần truyền dữ liệu.

B+-tree thường xuất hiện trong hệ quản trị cơ sở dữ liệu, hệ thống lưu trữ khóa–giá trị và một số hệ thống tệp. Nó hỗ trợ tìm kiếm theo khóa, tìm khoảng giá trị và duyệt dữ liệu có thứ tự với số lần truy cập thiết bị thấp.

## 1. Vì sao cần cấu trúc dữ liệu ngoài bộ nhớ?

Khi dữ liệu nằm hoàn toàn trong RAM, chi phí thường được mô tả bằng số phép so sánh, phép gán hoặc bước xử lý. Với dữ liệu nằm trên SSD hoặc ổ đĩa, một thao tác có thể phải chờ đọc hoặc ghi cả một trang dữ liệu. Thời gian truyền trang thường lớn hơn nhiều so với thời gian so sánh vài khóa đã nằm trong RAM.

Vì vậy, ta cần phân biệt hai loại chi phí:

- **Chi phí CPU:** so sánh khóa, tìm vị trí trong một nút, tính toán chỉ số và cập nhật con trỏ.
- **Chi phí I/O:** số trang phải đọc từ thiết bị vào RAM hoặc ghi từ RAM trở lại thiết bị.

Mô hình I/O ngoài bộ nhớ thường dùng hai tham số:

- M: dung lượng bộ nhớ trong (RAM) có thể dùng cho thuật toán.
- P: kích thước một trang hoặc khối truyền dữ liệu giữa thiết bị và RAM, tính bằng byte.

Một lần đọc một trang được tính là một I/O, bất kể trang chứa bao nhiêu khóa. Mục tiêu của thiết kế chỉ mục là giảm số trang cần truy cập, đồng thời tận dụng mỗi trang để chứa nhiều thông tin liên quan.

Ví dụ, nếu một nút cây chỉ chứa một khóa và một con trỏ, tìm kiếm hàng triệu bản ghi có thể phải đi qua nhiều tầng. Nếu mỗi trang chứa hàng trăm khóa và con trỏ, một lần đọc trang giúp loại bỏ nhiều nhánh tìm kiếm cùng lúc. Đây là lý do cây tìm kiếm ngoài bộ nhớ thường có độ rộng lớn và chiều cao nhỏ.

## 2. Cấu trúc của B+-tree

B+-tree là cây tìm kiếm cân bằng có thứ tự, gồm hai loại nút:

- **Nút trong (internal node):** chứa các khóa phân cách và con trỏ đến các nút con. Nó hướng tìm kiếm đến đúng nhánh.
- **Nút lá (leaf node):** chứa các mục dữ liệu được sắp theo khóa. Các lá thường được liên kết với nhau theo thứ tự tăng dần để hỗ trợ quét khoảng.

Một số bất biến cốt lõi:

1. Tất cả các nút lá nằm ở cùng một độ sâu. Đường đi từ gốc đến bất kỳ lá nào có cùng số tầng.
2. Các khóa trong mỗi nút được sắp xếp tăng dần.
3. Các khóa phân cách trong nút trong chia miền khóa thành các khoảng không giao nhau, tương ứng với các cây con.
4. Mọi mục dữ liệu của chỉ mục nằm ở tầng lá. Nút trong chỉ giữ thông tin điều hướng.
5. Các nút không phải gốc thường phải duy trì mức sử dụng tối thiểu, thường xấp xỉ một nửa sức chứa theo quy ước của biến thể B+-tree.

Hình dạng khái quát:

~~~text
                       [ 40 | 70 ]             trang gốc
                      /     |     \
                     /      |      \
          [10,20,30] -> [40,50,60] -> [70,80,90]
              lá 1          lá 2          lá 3
                 liên kết lá theo thứ tự khóa
~~~

Trong ví dụ, các khóa phân cách là 40 và 70. Ta dùng quy ước mỗi khóa phân cách là **khóa nhỏ nhất của cây con bên phải**. Vì vậy:

- Con trỏ thứ nhất dẫn đến các khóa nhỏ hơn 40.
- Con trỏ thứ hai dẫn đến các khóa từ 40 đến nhỏ hơn 70.
- Con trỏ thứ ba dẫn đến các khóa từ 70 trở lên.

Quy ước phân cách có thể khác giữa các cách cài đặt, nhưng điều quan trọng là phép tìm kiếm và thao tác tách/gộp phải nhất quán với quy ước đã chọn.

### B+-tree khác B-tree ở điểm nào?

Trong B-tree, khóa và bản ghi có thể xuất hiện ở cả nút trong lẫn nút lá. Trong B+-tree, tầng lá giữ toàn bộ mục dữ liệu; nút trong chỉ lưu khóa phân cách và con trỏ. Vì nút trong không phải dành chỗ cho payload của bản ghi, nó thường chứa được nhiều nhánh hơn. Các lá liên kết với nhau cũng làm cho việc quét một khoảng khóa trở nên tự nhiên.

Với chỉ mục cơ sở dữ liệu, một mục ở lá có thể là cặp `(khóa, vị_trí_bản_ghi)`, hoặc có thể chứa bản ghi nếu đây là chỉ mục phân cụm. Do đó, “dữ liệu chỉ nằm ở lá” nói về các mục dữ liệu của chỉ mục; bản ghi đầy đủ có thể được lưu trực tiếp tại lá hoặc ở trang dữ liệu khác tùy kiểu chỉ mục.

## 3. Một trang B+-tree được bố trí như thế nào?

Thiết bị thường truyền dữ liệu theo trang. Vì vậy, một nút B+-tree thường được thiết kế để vừa một trang hoặc một số ít trang có kích thước cố định. Kích thước trang thực tế tùy hệ thống; 4 KiB hoặc 8 KiB là các ví dụ thường gặp, không phải quy tắc bắt buộc.

Một trang nút trong có thể chứa:

~~~text
+------------------------------------------------------+
| Header | số khóa | K1 | K2 | ... | Kt                |
+------------------------------------------------------+
| Child0 | Child1 | Child2 | ... | Childt              |
+------------------------------------------------------+
~~~

Nếu có t khóa phân cách, nút trong có t + 1 con trỏ con. Các con trỏ dẫn đến trang con, thường được nhận diện bằng page ID hoặc địa chỉ logic do bộ quản lý trang cấp.

Một trang lá có thể chứa:

~~~text
+------------------------------------------------------+
| Header | số mục | mục1 | mục2 | ... | mụcq           |
+------------------------------------------------------+
| previous leaf page ID | next leaf page ID             |
+------------------------------------------------------+
~~~

Mỗi mục lá thường gồm khóa và thông tin tham chiếu đến bản ghi. Trong một chỉ mục phụ (secondary index), tham chiếu có thể là RID (record identifier) hoặc khóa chính của bản ghi. Trong chỉ mục phân cụm (clustered index), dữ liệu hàng có thể được tổ chức trực tiếp theo thứ tự khóa ở tầng lá.

Header có thể chứa loại nút, số khóa hiện tại, mức của nút, page ID, thông tin phiên bản hoặc dữ liệu phục vụ quản lý trang. Chi tiết cụ thể tùy hệ thống. Một số cài đặt dùng mảng slot để hỗ trợ mục có độ dài thay đổi; vì vậy, sức chứa thực tế phụ thuộc cả số byte và cấu trúc quản lý bên trong trang.

### Sức chứa và hệ số phân nhánh

Gọi:

- P là số byte trong một trang.
- Hᵢ là số byte header của nút trong.
- k là số byte trung bình của một khóa phân cách.
- p là số byte của một con trỏ trang.

Nếu một nút trong có tối đa F con trỏ và F - 1 khóa, giới hạn dung lượng gần đúng là:

\[
H_i + Fp + (F-1)k \le P
\]

Suy ra hệ số phân nhánh tối đa:

\[
F \le \left\lfloor \frac{P-H_i+k}{p+k} \right\rfloor
\]

Với trang lá, nếu mỗi mục gồm khóa, tham chiếu bản ghi và chi phí slot trung bình s, sức chứa tối đa L thỏa:

\[
H_l + L(k+r+s) \le P
\]

Trong đó Hₗ là header trang lá và r là kích thước tham chiếu bản ghi. Công thức là mô hình đơn giản; khóa có độ dài thay đổi, nén tiền tố, slot directory và metadata khác sẽ làm sức chứa thực tế thay đổi.

Ta thấy F và L tăng khi trang lớn hơn, khóa ngắn hơn hoặc tham chiếu nhỏ hơn. Khóa càng dài thì mỗi trang chứa được ít mục hơn, fanout giảm và cây có thể cao hơn. Đây là lý do kích thước khóa là quyết định quan trọng khi thiết kế chỉ mục.

## 4. Vì sao cây có chiều cao nhỏ?

Giả sử mỗi nút trong có trung bình F con và mỗi lá chứa trung bình L mục. Nếu cây có N mục dữ liệu, số trang lá xấp xỉ N/L. Mỗi tầng phía trên giảm số trang cần quản lý đi khoảng F lần.

Nếu cây có H tầng trang từ gốc đến lá, ta có quan hệ gần đúng:

\[
N \approx L \cdot F^{H-1}
\]

Do đó:

\[
H \approx 1 + \log_F(N/L)
\]

Đây là ước lượng khi các nút có mức lấp đầy trung bình như giả định. Khi phân tích cận xấu nhất, cần dùng sức chứa tối thiểu được bảo đảm cho các nút không phải gốc.

Ví dụ minh họa với trang 4 KiB:

- Header nút trong: 64 byte.
- Khóa phân cách trung bình: 16 byte.
- Con trỏ trang: 8 byte.

Khi đó, số con trỏ tối đa gần đúng là:

\[
F = \left\lfloor \frac{4096-64+16}{16+8} \right\rfloor = 168
\]

Giả sử mỗi mục lá gồm khóa 16 byte, RID 8 byte và slot 4 byte; header lá cũng là 64 byte:

\[
L = \left\lfloor \frac{4096-64}{16+8+4} \right\rfloor = 144
\]

Với một triệu mục dữ liệu, số trang lá ở mức đầy tối đa vào khoảng 6.945. Nếu các nút trong có thể quản lý khoảng 168 trang con, một tầng nút trong có khoảng 42 trang đã đủ trỏ đến toàn bộ lá; một trang gốc có thể trỏ đến các trang trong đó. Cây minh họa có khoảng ba tầng trang: gốc, tầng trong và lá.

Con số thực tế thường lớn hơn vì trang không phải lúc nào cũng đầy, khóa có thể dài hơn giả định và hệ thống cần chừa chỗ cho cập nhật. Tuy nhiên, ví dụ cho thấy fanout lớn giúp chỉ mục chứa rất nhiều bản ghi với ít lần đọc trang.

## 5. Tìm kiếm một khóa: mỗi tầng là một lần định tuyến trang

Để tìm khóa x, bắt đầu từ trang gốc:

1. Đọc trang gốc nếu trang chưa có trong bộ nhớ đệm.
2. Tìm vị trí của x trong dãy khóa phân cách đã sắp xếp.
3. Chọn con trỏ tương ứng với khoảng chứa x.
4. Đọc trang con và lặp lại cho đến khi đến lá.
5. Tìm x trong các mục của lá. Nếu lá chứa RID, dùng RID để đọc bản ghi tương ứng khi cần.

Với quy ước khóa phân cách là khóa nhỏ nhất ở cây con bên phải, ta chọn con trỏ bằng vị trí đầu tiên của khóa phân cách lớn hơn x, hay tương đương dùng `upper_bound` trên dãy khóa phân cách. Nếu x bằng một khóa phân cách, ta đi sang cây con bên phải.

Nếu nhiều bản ghi có cùng giá trị khóa, chỉ mục cần quy ước cách sắp xếp và định vị chúng. Một cách phổ biến là dùng khóa ghép như `(giá_trị_khóa, RID)`, trong đó RID phân biệt các bản ghi có cùng giá trị. Nhờ vậy, thứ tự trong lá là xác định và phép tìm kiếm có thể định tuyến đến đúng mục. Nếu chỉ mục lưu khóa không duy nhất mà không có thành phần phân biệt, thao tác tìm tất cả bản ghi trùng khóa phải xử lý cả trường hợp các mục cùng giá trị nằm trên nhiều trang lá.

Pseudocode:

~~~text
find_leaf(root_page, x):
    page = read_page(root_page)

    while page is internal:
        i = upper_bound(page.separators, x)
        page = read_page(page.children[i])

    return page


find_record(root_page, x):
    leaf = find_leaf(root_page, x)
    i = lower_bound(leaf.keys, x)

    if i < leaf.entry_count and leaf.keys[i] == x:
        return leaf.entries[i]
    return NOT_FOUND
~~~

Trong một nút, tìm vị trí khóa có thể dùng tìm kiếm nhị phân, tốn O(log F) phép so sánh. Nhưng khi dữ liệu ở thiết bị, số lần đọc trang thường là yếu tố chi phối. Nếu cây có H tầng, một lần tìm kiếm cần tối đa khoảng H lần đọc trang khi không có trang nào được cache. Trang gốc và các trang tầng trên thường được giữ trong buffer pool hoặc page cache, nên truy vấn thực tế có thể chỉ phải đọc trang lá từ thiết bị.

Độ phức tạp I/O cho tìm kiếm khóa là:

\[
O(\log_F N)
\]

Với F lớn, số tầng tăng rất chậm theo N. Nếu chỉ mục phụ dẫn đến RID, việc đọc bản ghi gốc có thể phát sinh thêm một I/O hoặc nhiều I/O ngẫu nhiên. Nếu truy vấn chỉ cần các cột đã có trong chỉ mục (covering index), hệ thống có thể trả kết quả ngay từ lá và tránh đọc trang dữ liệu gốc.

## 6. Truy vấn khoảng tận dụng liên kết giữa các lá

Một ưu điểm lớn của B+-tree là các lá được nối theo thứ tự khóa. Để lấy các khóa trong khoảng [a, b]:

1. Dùng tìm kiếm thông thường để đến lá đầu tiên có thể chứa a.
2. Tìm vị trí đầu tiên có khóa không nhỏ hơn a.
3. Đọc các mục theo thứ tự trong lá.
4. Khi hết lá, đi theo con trỏ `next` sang lá kế tiếp.
5. Dừng khi gặp khóa lớn hơn b hoặc hết chuỗi lá.

Pseudocode:

~~~text
range_scan(root_page, a, b):
    leaf = find_leaf(root_page, a)
    i = lower_bound(leaf.keys, a)

    while leaf exists:
        while i < leaf.entry_count:
            entry = leaf.entries[i]

            if entry.key > b:
                return

            if entry.key >= a:
                emit(entry)

            i = i + 1

        if leaf.next_leaf is null:
            return

        leaf = read_page(leaf.next_leaf)
        i = 0
~~~

Nếu kết quả gồm K mục và mỗi trang lá chứa khoảng L mục, số trang cần đọc xấp xỉ:

\[
O(\log_F N + K/L)
\]

Phần đầu là chi phí tìm lá bắt đầu; phần sau là số trang lá cần quét để lấy kết quả. Đây là ưu thế của B+-tree so với cấu trúc chỉ tối ưu cho phép kiểm tra bằng nhau.

Liên kết lá là liên kết logic theo thứ tự khóa. Hai trang kế tiếp về mặt logic không nhất thiết nằm cạnh nhau trên thiết bị. Nếu các trang được bố trí gần nhau, việc đọc tuần tự có thể hiệu quả hơn; nếu chúng phân tán, hệ thống vẫn phải đọc từng trang nhưng chi phí truy cập vật lý có thể khác nhau.

Với chỉ mục phân cụm, các bản ghi có thứ tự vật lý gần với thứ tự khóa nên truy vấn khoảng thường đọc dữ liệu hiệu quả. Với chỉ mục phụ không phân cụm, các RID trả về có thể trỏ đến nhiều trang dữ liệu rời rạc; chi phí lấy bản ghi có thể lớn hơn đáng kể chi phí quét chính chỉ mục. Bộ thực thi truy vấn đôi khi sắp xếp hoặc gom nhóm RID để giảm số lần đọc ngẫu nhiên.

## 7. Chèn và tách trang

Khi chèn khóa mới, ta tìm lá thích hợp rồi chèn mục vào đúng vị trí để giữ thứ tự.

Nếu trang lá còn chỗ, thao tác có thể hoàn tất bằng cách cập nhật trang. Nếu trang đã đầy, ta phải tách:

1. Chèn mục mới vào dãy có thứ tự tạm thời.
2. Chia các mục thành hai trang lá theo chính sách phân chia.
3. Cập nhật liên kết `next` và `previous` của các lá liên quan.
4. Đưa khóa nhỏ nhất của lá bên phải lên nút cha làm khóa phân cách.
5. Nếu nút cha đầy, tiếp tục tách nút trong và truyền khóa phân cách lên tầng trên.
6. Nếu gốc bị tràn, tạo một gốc mới có hai con trỏ đến hai phần cây vừa tách.

Ví dụ, lá có sức chứa ba mục:

~~~text
Trước khi chèn:
[10, 20, 30]

Chèn 25, trang tạm thời:
[10, 20, 25, 30]

Sau khi tách:
[10, 20]  ->  [25, 30]

Khóa phân cách 25 được thêm vào nút cha.
~~~

Với lá, khóa phân cách được sao chép lên cha và vẫn còn trong lá bên phải vì đó là khóa dữ liệu thực. Khi tách nút trong, một khóa phân cách được đẩy lên cha theo quy tắc phân chia của B+-tree; các con trỏ được chia thành hai nhóm để mỗi nút mới quản lý đúng miền khóa của mình.

Tách trang có thể làm tăng số lần ghi: trang cũ được cập nhật, trang mới được ghi và nút cha cũng phải thay đổi. Nếu tách lan đến gốc, chiều cao cây tăng thêm một tầng. Tuy vậy, nhờ giới hạn sức chứa và cơ chế cân bằng, chiều cao vẫn tăng chậm theo số mục.

## 8. Xóa, mượn mục và gộp trang

Khi xóa một khóa, ta tìm lá chứa khóa đó rồi loại bỏ mục. Nếu trang vẫn có đủ mục theo ngưỡng tối thiểu, chỉ cần ghi lại trang và có thể cập nhật một khóa phân cách nếu giá trị nhỏ nhất của cây con thay đổi.

Nếu trang bị thiếu mục (*underflow*), cây có thể khôi phục bất biến theo hai cách:

- **Mượn hoặc phân phối lại (redistribution):** lấy một hay nhiều mục từ trang anh em cùng cha. Sau đó cập nhật khóa phân cách ở cha.
- **Gộp (merge):** nếu không thể mượn mà vẫn thỏa giới hạn, gộp hai trang kề nhau thành một, cập nhật liên kết lá nếu đó là lá và xóa khóa phân cách cùng con trỏ thừa khỏi cha.

Nếu nút cha cũng thiếu mục sau khi xóa khóa phân cách, việc cân bằng có thể tiếp tục lan lên trên. Nếu gốc chỉ còn một con, có thể bỏ gốc cũ và dùng nút con làm gốc mới, làm chiều cao giảm một tầng.

Ngưỡng tối thiểu thường được đặt xấp xỉ một nửa sức chứa đối với nút không phải gốc. Gốc có quy tắc riêng: nó có thể có ít con hơn ngưỡng của nút trong thông thường, và trong trường hợp cây chỉ còn một lá, chính lá đó là gốc.

Trong một số hệ thống, xóa có thể được thực hiện bằng tombstone hoặc đánh dấu mục không còn hiệu lực rồi dọn dẹp sau. Cách này giảm công việc cập nhật ngay lập tức nhưng làm tăng nhu cầu tái tổ chức và có thể khiến trang chứa nhiều khoảng trống.

## 9. Duy trì chỉ mục bền vững trên thiết bị

Một B+-tree lưu trên thiết bị phải đảm bảo rằng các trang vẫn tạo thành một cây hợp lệ sau khi tiến trình bị dừng hoặc mất điện. Một thao tác tách trang thường liên quan nhiều lần ghi: trang mới, trang cũ, nút cha và có thể cả gốc. Nếu chỉ ghi một phần rồi dừng, cây có thể bị mất liên kết hoặc trỏ đến trang chưa hoàn chỉnh.

Hệ thống lưu trữ thường dùng một cơ chế đảm bảo độ bền như write-ahead logging (WAL), shadow paging hoặc copy-on-write. Ý tưởng chung là ghi đủ thông tin phục hồi trước khi công bố thay đổi cấu trúc, hoặc tạo phiên bản mới rồi chuyển tham chiếu gốc một cách an toàn. Cách cụ thể tùy hệ quản trị dữ liệu.

Ngoài ra, bộ quản lý trang cần quan tâm đến:

- **Buffer pool/page cache:** giữ các trang thường dùng trong RAM, đặc biệt là gốc và tầng trên.
- **Page ID và quản lý trang trống:** định danh trang ổn định, cấp phát trang mới và tái sử dụng trang đã giải phóng.
- **Latch và khóa đồng thời:** bảo vệ trang khi nhiều luồng cùng tìm kiếm hoặc cập nhật; thao tác cập nhật có thể cần khóa ở nhiều tầng.
- **Checksum và kiểm tra trang:** phát hiện trang hỏng hoặc dữ liệu đọc không hợp lệ.
- **Tách/gộp đồng thời:** đảm bảo luồng tìm kiếm vẫn định tuyến đúng khi cấu trúc trang đang thay đổi.

Những cơ chế này không thay đổi bất biến logic của B+-tree, nhưng quyết định liệu chỉ mục có thể được sử dụng an toàn trong một hệ thống lưu trữ thực tế hay không.

## 10. Chọn B+-tree cho loại truy vấn nào?

B+-tree phù hợp khi ứng dụng cần một hoặc nhiều thao tác sau:

- Tìm bản ghi theo khóa bằng phép bằng.
- Tìm tất cả khóa trong một khoảng, chẳng hạn thời gian từ đầu ngày đến cuối ngày.
- Lấy bản ghi theo thứ tự tăng/giảm và hỗ trợ phân trang theo khóa.
- Duy trì một chỉ mục có thể cập nhật khi dữ liệu được chèn hoặc xóa.
- Tìm theo tiền tố của một chỉ mục nhiều cột nếu thứ tự cột và điều kiện truy vấn phù hợp.

B+-tree không phải lựa chọn tối ưu cho mọi loại truy vấn. Nếu chỉ cần kiểm tra bằng nhau và không cần thứ tự, bảng băm có thể phù hợp hơn. Nếu dữ liệu nhỏ và nằm trọn trong RAM, một cấu trúc tìm kiếm trong bộ nhớ có thể đơn giản hơn. Nếu truy vấn tìm kiếm theo nội dung văn bản, tìm kiếm gần đúng hoặc vector, có thể cần cấu trúc chỉ mục chuyên biệt.

Với chỉ mục nhiều cột, thứ tự khóa có ý nghĩa. Ví dụ chỉ mục `(customer_id, created_at)` hỗ trợ tốt việc lọc theo `customer_id`, rồi theo khoảng `created_at` trong từng khách hàng. Một truy vấn chỉ lọc `created_at` mà không ràng buộc `customer_id` có thể không tận dụng được toàn bộ lợi ích của thứ tự khóa đó.

## 11. Các yếu tố ảnh hưởng hiệu năng

**Kích thước trang.** Trang lớn thường tăng fanout và giảm chiều cao, nhưng có thể đọc nhiều byte hơn cho truy vấn chỉ cần một mục nhỏ. Trang quá lớn cũng làm tăng chi phí ghi khi cập nhật một mục.

**Độ dài khóa.** Khóa dài làm giảm số khóa phân cách trong nút trong và số mục trong lá. Có thể cân nhắc khóa thay thế ngắn hoặc nén tiền tố nếu bảo toàn thứ tự so sánh.

**Mức lấp đầy (fill factor).** Trang gần đầy tiết kiệm không gian khi dữ liệu ít thay đổi, nhưng dễ tách khi có chèn mới. Chừa khoảng trống giúp giảm tần suất split trong workload ghi nhiều.

**Phân cụm dữ liệu.** Với chỉ mục phân cụm, quét khoảng có thể đọc các trang bản ghi theo thứ tự gần nhau. Với chỉ mục phụ, việc theo RID đến bản ghi có thể tạo nhiều lần đọc ngẫu nhiên.

**Bộ nhớ đệm.** Nếu gốc và các tầng trên thường nằm trong RAM, chi phí I/O của một lần tìm kiếm chủ yếu là đọc trang lá. Vì vậy, đo riêng số tầng logic chưa đủ; cần đo cache hit, số lần đọc trang và số lần ghi trang.

**Phân bố khóa.** Chèn tuần tự tăng dần thường tập trung vào một phía của cây. Một số hệ thống có chiến lược split và fill factor phù hợp để tránh lãng phí trang hoặc tạo vùng nóng ở phía phải.

## 12. So sánh với các cấu trúc chỉ mục khác

| Tiêu chí | B+-tree | Bảng băm | Mảng đã sắp xếp |
|---|---|---|---|
| Tìm bằng khóa | Tốt, theo số tầng cây | Tốt trung bình cho phép bằng | Tìm nhị phân tốt |
| Truy vấn khoảng | Tốt nhờ thứ tự và liên kết lá | Không phù hợp trực tiếp | Tốt khi quét liên tiếp |
| Duyệt theo thứ tự | Tự nhiên | Không có thứ tự khóa | Tự nhiên |
| Chèn/xóa | Có split, merge hoặc redistribution | Có xử lý va chạm và mở rộng bảng | Có thể phải dịch chuyển nhiều mục |
| Phù hợp với dữ liệu lớn trên thiết bị | Rất phù hợp | Tùy biến thể, khó cho truy vấn khoảng | Tốn chi phí cập nhật và tổ chức |

B+-tree cân bằng giữa tìm kiếm, truy vấn khoảng và cập nhật. Bảng băm có thể giảm chi phí tìm bằng khóa nhưng không cung cấp thứ tự khóa. Mảng đã sắp xếp hỗ trợ tìm kiếm và quét tốt, nhưng chèn/xóa thường tốn kém khi dữ liệu lớn và được lưu thành các trang.

## 13. Nạp dữ liệu ban đầu và kiểm tra chỉ mục

Nếu cần xây dựng chỉ mục từ một tập dữ liệu lớn đã có, việc chèn từng khóa một có thể gây nhiều lần đọc, ghi và tách trang. **Bulk loading** thường hiệu quả hơn:

1. Sắp xếp các mục theo khóa.
2. Gom các mục thành các trang lá theo thứ tự, giữ mức lấp đầy mục tiêu.
3. Nối các trang lá theo thứ tự khóa.
4. Tạo các tầng nút trong từ khóa phân cách và con trỏ đến tầng dưới.
5. Lặp lại cho đến khi còn một trang gốc.

Cách xây dựng từ dưới lên tận dụng thứ tự đã sắp xếp và giảm số lần cập nhật cây trung gian. Sau khi tạo xong, hệ thống cần xác minh các bất biến:

- Khóa trong mỗi trang được sắp đúng thứ tự.
- Các khoảng khóa của những cây con không chồng lấn và đúng với khóa phân cách.
- Mọi đường đi từ gốc đến lá có cùng độ sâu.
- Các trang lá liên kết đúng thứ tự và không bỏ sót trang.
- Mỗi page ID được tham chiếu hợp lệ và không có liên kết đến trang đã giải phóng.
- Số mục và giới hạn sức chứa của từng trang tuân theo quy ước của cài đặt.

Có thể kiểm tra thêm bằng cách quét toàn bộ lá để xác nhận thứ tự toàn cục, rồi so sánh kết quả với truy vấn tìm kiếm trên một tập khóa mẫu.

## Kết luận

Khi được lưu trên thiết bị, B+-tree là một chỉ mục gồm các trang có fanout lớn. Nút trong chứa khóa phân cách và con trỏ trang; nút lá chứa các mục dữ liệu được sắp theo khóa và thường liên kết với nhau. Nhờ cây cân bằng và nhiều nhánh trên mỗi trang, tìm kiếm cần số lần đọc trang theo logarit của số mục; truy vấn khoảng bắt đầu bằng một lần tìm lá rồi quét các lá kế tiếp. Chèn và xóa duy trì cấu trúc bằng tách, mượn, gộp và cập nhật khóa phân cách. Hiệu năng cuối cùng còn phụ thuộc kích thước trang, độ dài khóa, mức lấp đầy, cách bố trí bản ghi, bộ nhớ đệm và cơ chế đảm bảo ghi bền vững.
