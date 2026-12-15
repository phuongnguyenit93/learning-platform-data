# Cây B và B+ tree: ý tưởng tổ chức tìm kiếm có thứ tự

Khi bảng chỉ có vài chục hàng, DBMS có thể đọc tuần tự để tìm một giá trị. Nhưng khi bảng có hàng triệu hàng, việc kiểm tra từng hàng sẽ tốn nhiều lần đọc trang dữ liệu. **Chỉ mục (index)** giúp DBMS đi tới vùng chứa khóa cần tìm nhanh hơn.

Một cấu trúc quan trọng phía sau nhiều chỉ mục cơ sở dữ liệu là **cây tìm kiếm cân bằng nhiều nhánh**. Hai tên thường gặp là **B-tree (cây B)** và **B+ tree (cây B cộng)**. Chúng tổ chức khóa theo thứ tự, chia dữ liệu thành các trang/nút và giữ chiều cao cây tương đối nhỏ. Nhờ đó, DBMS có thể tìm khóa, tìm khoảng giá trị và duyệt theo thứ tự mà không phải quét toàn bộ chỉ mục.

Bài thuộc chương **Chỉ mục** của **DATABASE_FUNDAMENTALS**. Người học sẽ hiểu cấu trúc nút trong và nút lá, khóa phân cách, số nhánh, chiều cao cây, cách tìm kiếm, cách tách/gộp nút khi thêm hoặc xóa khóa, cũng như sự khác nhau giữa B-tree và B+ tree. Phần ví dụ dùng bảng quan hệ và PostgreSQL để liên hệ cấu trúc cây với chỉ mục thực tế. Tên gọi và chi tiết triển khai có thể khác giữa các hệ quản trị cơ sở dữ liệu.

## 1. Vì sao cơ sở dữ liệu cần cây tìm kiếm có thứ tự?

Giả sử bảng `products` có vài triệu sản phẩm và ứng dụng thường xuyên hỏi:

- Sản phẩm có mã SKU cụ thể nằm ở đâu?
- Những sản phẩm có giá từ 100.000 đến 200.000 đồng là những hàng nào?
- Lấy 20 sản phẩm rẻ nhất.
- Tìm các sản phẩm trong một danh mục, sắp xếp theo giá.

Nếu không có chỉ mục phù hợp, DBMS có thể phải quét nhiều hàng, kiểm tra điều kiện rồi mới trả kết quả. Khi có chỉ mục được tổ chức theo khóa, DBMS có thể bắt đầu từ nút gốc, đi qua một số nút trung gian và tới vùng lá chứa khóa cần tìm.

### 1.1. Tìm kiếm tuần tự và tìm kiếm bằng cây

Giả sử có các khóa đã sắp xếp:

```text
10, 20, 30, 40, 50, 60, 70, 80, 90, 100, ...
```

- **Quét tuần tự:** lần lượt kiểm tra từng phần tử cho tới khi tìm thấy hoặc hết dữ liệu.
- **Tìm kiếm nhị phân trên một mảng:** liên tục chia đôi phạm vi tìm kiếm, nhưng chèn/xóa trong mảng có thể cần dịch chuyển nhiều phần tử.
- **Cây nhiều nhánh:** mỗi nút chứa nhiều khóa phân cách và nhiều con trỏ, giúp loại bỏ một phần lớn phạm vi sau mỗi lần đi xuống.

Trong cơ sở dữ liệu, dữ liệu được đọc theo **trang (page)**. Một trang có thể chứa nhiều khóa và con trỏ. Vì vậy, một nút cây thường tương ứng với một trang chỉ mục, chứ không nhất thiết là một đối tượng nhỏ nằm riêng trong bộ nhớ như ví dụ cây trong thuật toán cơ bản.

### 1.2. Vì sao cây phải cân bằng?

Nếu cây bị lệch, đường đi tìm kiếm có thể dài gần bằng số khóa. Cây B và B+ tree duy trì các quy tắc phân bố khóa và chiều cao để các đường đi từ gốc tới lá có độ dài tương đương. Nhờ đó, số lần đi qua trang chỉ mục tăng chậm khi số lượng khóa tăng.

## 2. Những thành phần cơ bản của cây B và B+ tree

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Node (nút)** | Một đơn vị trong cây, thường được minh họa bằng một trang chỉ mục |
| **Root (nút gốc)** | Nút bắt đầu mọi đường tìm kiếm |
| **Internal node (nút trong)** | Nút có các con trỏ dẫn xuống các nút con |
| **Leaf (nút lá)** | Nút ở tầng cuối của cây |
| **Key (khóa chỉ mục)** | Giá trị dùng để sắp xếp và định hướng tìm kiếm |
| **Separator key (khóa phân cách)** | Giá trị trong nút trong chia các miền khóa của các nhánh con |
| **Child pointer (con trỏ con)** | Liên kết từ nút cha tới nút con |
| **Record pointer (con trỏ bản ghi)** | Tham chiếu tới bản ghi hoặc vị trí lưu trữ tương ứng, tùy cấu trúc/DBMS |
| **Fanout (số nhánh)** | Số con tối đa hoặc số miền con mà một nút có thể quản lý |
| **Tree height (chiều cao cây)** | Số tầng hoặc số cạnh trên đường từ gốc tới lá; cần nói rõ cách đếm khi so sánh |

### 2.1. Nút trong và nút lá

Một nút trong có thể được hình dung như một bộ điều hướng:

```text
[ 30 | 60 ]
  /    |    \
 <30  30..60  >=60
```

Nếu khóa tìm kiếm nhỏ hơn 30, đi nhánh trái. Nếu nằm từ 30 đến dưới 60, đi nhánh giữa. Nếu từ 60 trở lên, đi nhánh phải. Quy tắc biên cụ thể phụ thuộc cách biểu diễn separator và cách xử lý khóa trùng, nhưng ý tưởng là các khóa phân cách chia không gian tìm kiếm thành các miền.

Nút lá nằm ở cuối đường tìm kiếm. Trong mô hình B+ tree giáo khoa, các mục dữ liệu hoặc con trỏ bản ghi nằm ở nút lá; các nút trong chỉ lưu khóa phân cách và con trỏ con.

### 2.2. Một nút chứa nhiều khóa

Khác với cây nhị phân, mỗi nút B-tree/B+ tree có thể chứa nhiều khóa:

```text
             [ 30 | 60 ]
            /     |     \
 [ 5 | 10 | 20 ] [ 35 | 40 | 50 ] [ 70 | 80 | 90 ]
```

Nút gốc có hai khóa và ba nhánh. Nút lá chứa các khóa theo thứ tự. Ví dụ này chỉ minh họa cách phân chia miền; số khóa tối đa, tối thiểu và cách đặt separator phụ thuộc định nghĩa bậc/order của cây.

### 2.3. Order, số nhánh và sức chứa

Sách và tài liệu có thể dùng từ **order**, **degree**, hoặc **fanout** theo những quy ước khác nhau. Vì vậy, khi nói “cây bậc 4”, cần nêu rõ đang nói tối đa 4 con hay tối đa 4 khóa.

Để tránh nhập nhằng, bài này dùng quy ước minh họa:

- **Max children = 4:** một nút trong có tối đa 4 con trỏ con.
- **Max separator keys = 3:** theo cấu trúc nút trong thông thường, 4 miền con được chia bởi tối đa 3 khóa.
- Với B+ tree minh họa, một lá có tối đa 3 khóa dữ liệu trước khi phải tách.

Đây là quy ước minh họa nhỏ để dễ vẽ. Cấu trúc thật trong DBMS được thiết kế theo kích thước trang, kích thước khóa, con trỏ, metadata và quy tắc cân bằng; không nên suy rằng mọi trang chỉ mục đều có đúng 3 khóa.

### 2.4. Fanout lớn làm cây thấp

Nếu một nút chứa được nhiều khóa và nhiều con trỏ, mỗi tầng có thể dẫn tới rất nhiều trang ở tầng dưới. Cây vì vậy thường có chiều cao nhỏ.

Ví dụ gần đúng: nếu fanout trung bình là 100, ba lần mở rộng theo nhánh có thể bao phủ cỡ một triệu miền khóa (100 × 100 × 100). Đường tìm kiếm khi đó chỉ đi qua một số ít trang chỉ mục. Đây là cách giải thích trực giác, không phải cam kết rằng mọi cây có fanout cố định hay mọi truy vấn luôn đọc đúng ba trang.

**Điểm quan trọng:** DBMS tối ưu cấu trúc trang để một lần đọc trang mang về nhiều khóa và con trỏ. Cây nhiều nhánh giảm số lần truy cập trang so với cây nhị phân có fanout nhỏ.

## 3. B-tree là gì?

**B-tree** là cây tìm kiếm cân bằng nhiều nhánh, trong đó các khóa được sắp xếp trong từng nút và các con trỏ con chia không gian khóa thành các miền. Theo định nghĩa B-tree tổng quát, các mục khóa và dữ liệu/con trỏ bản ghi có thể xuất hiện ở cả nút trong lẫn nút lá.

Mỗi đường đi từ gốc tới lá có độ dài tương đương theo quy tắc cân bằng. Nút trong không vượt quá sức chứa tối đa; các nút không phải gốc cũng phải đáp ứng giới hạn tối thiểu theo biến thể B-tree được chọn.

### 3.1. Ví dụ B-tree nhỏ

Giả sử một B-tree có các khóa:

```text
                  [ 20 | 40 ]
                 /     |     \
        [ 5 | 10 ] [ 25 | 30 ] [ 50 | 60 ]
```

Để tìm khóa 30:

1. Bắt đầu ở gốc [20 | 40].
2. Vì 20 ≤ 30 < 40, chọn nhánh giữa.
3. Tới nút [25 | 30].
4. Tìm thấy 30 ngay trong nút này.

Trong định nghĩa B-tree tổng quát, khóa được tìm thấy ở nút trong có thể là mục dữ liệu cần trả về. Không nhất thiết phải đi tới lá trong mọi trường hợp.

### 3.2. Các tính chất quan trọng

- Khóa trong từng nút được sắp xếp.
- Các con trỏ con chia các miền khóa.
- Cây được cân bằng theo quy tắc của biến thể B-tree.
- Nút có thể chứa nhiều khóa, nên fanout lớn.
- Tìm kiếm, chèn và xóa có chi phí tăng theo chiều cao cây trong mô hình thuật toán.
- Khi nút đầy hoặc thiếu khóa, cây có thể cần tách, phân phối lại hoặc gộp nút.

### 3.3. Không nhầm B-tree với cây nhị phân

| Cây nhị phân tìm kiếm | B-tree |
| --- | --- |
| Một nút có tối đa hai con | Một nút có thể có nhiều con |
| Thường minh họa một khóa mỗi nút | Có nhiều khóa trong một nút |
| Nếu lệch có thể cao gần số phần tử | Quy tắc cân bằng giữ các lá cùng độ sâu |
| Ít khóa trên một nút | Nhiều khóa trên một trang, phù hợp truy cập lưu trữ theo block/page |

## 4. B+ tree là gì?

**B+ tree** là một biến thể cây tìm kiếm cân bằng nhiều nhánh. Điểm khác biệt quan trọng so với B-tree giáo khoa là:

- **Nút trong chủ yếu giữ khóa phân cách và con trỏ tới nút con.**
- **Các mục dữ liệu hoặc con trỏ tới bản ghi nằm ở các nút lá.**
- Các nút lá thường được nối với nhau theo thứ tự khóa, giúp duyệt một khoảng giá trị thuận tiện.

Khóa phân cách có thể lặp lại một giá trị xuất hiện ở lá. Nó giúp định hướng đường tìm kiếm, còn bản ghi thực tế được tìm tại tầng lá.

### 4.1. Cấu trúc B+ tree minh họa

```text
                 [ 30 | 60 ]
                /     |     \
 [ 10 | 20 ] -> [ 30 | 40 | 50 ] -> [ 60 | 70 | 80 ]
     lá                 lá                 lá
```

- Nút trong [30 | 60] chia miền khóa.
- Các khóa dữ liệu nằm trong các lá.
- Mũi tên giữa các lá biểu diễn liên kết tuần tự theo thứ tự khóa.
- Một tìm kiếm đơn lẻ bắt đầu ở gốc rồi đi xuống lá.
- Một truy vấn khoảng có thể tìm lá đầu tiên rồi đi qua các lá kế tiếp.

Trong ví dụ, separator 30 và 60 cũng xuất hiện trong các lá. Đây là bản sao khóa phục vụ điều hướng, không phải hai bản ghi dữ liệu độc lập.

### 4.2. Vì sao các lá được nối với nhau?

Giả sử ứng dụng cần các sản phẩm có giá từ 100.000 đến 150.000 đồng. DBMS tìm điểm bắt đầu ở lá chứa 100.000, sau đó duyệt các mục tiếp theo theo thứ tự cho đến khi vượt quá 150.000.

Nếu các lá được nối tuần tự, DBMS không phải quay lại gốc để tìm từng giá trị kế tiếp. Cách tổ chức này rất hữu ích cho:

- Truy vấn `BETWEEN`.
- So sánh lớn hơn/nhỏ hơn.
- Sắp xếp theo khóa chỉ mục.
- Lấy các giá trị đầu/cuối theo thứ tự.
- Duyệt một phạm vi khóa liên tục.

Liên kết lá thường là hai chiều trong nhiều triển khai, nhưng chi tiết cụ thể tùy hệ thống. Không nên coi sơ đồ giáo khoa là mô tả chính xác mọi con trỏ trên trang chỉ mục của DBMS.

## 5. B-tree và B+ tree khác nhau ở đâu?

| Tiêu chí | B-tree tổng quát | B+ tree giáo khoa |
| --- | --- | --- |
| Vị trí mục dữ liệu | Có thể ở nút trong và nút lá | Các mục dữ liệu/con trỏ bản ghi tập trung ở lá |
| Vai trò nút trong | Có thể chứa khóa và mục dữ liệu, đồng thời điều hướng | Chủ yếu chứa separator và con trỏ con |
| Tìm kiếm khóa | Có thể kết thúc ở nút trong nếu tìm thấy mục | Đi tới lá để tìm mục dữ liệu |
| Số lần xuất hiện khóa | Khóa được lưu theo cấu trúc B-tree; không nhất thiết lặp ở separator như B+ tree | Separator có thể lặp lại khóa phân cách xuất hiện ở lá |
| Duyệt khoảng | Có thể thực hiện nhưng tùy cách liên kết/duyệt | Rất thuận tiện nhờ lá nối theo thứ tự |
| Mật độ khóa ở nút trong | Một phần dung lượng có thể dành cho mục dữ liệu | Nút trong dành nhiều dung lượng cho separator và con trỏ |
| Ứng dụng | Cấu trúc tìm kiếm cân bằng tổng quát | Rất phổ biến trong chỉ mục lưu trữ và hệ thống cần range scan |

### 5.1. Tại sao B+ tree thường phù hợp với chỉ mục database?

Trong mô hình B+ tree:

1. Nút trong chỉ cần giữ khóa phân cách và con trỏ con.
2. Do không chứa toàn bộ mục dữ liệu, một nút trong có thể chứa nhiều separator hơn trong cùng một trang.
3. Fanout có thể lớn, giúp cây thấp.
4. Các mục bản ghi tập trung ở lá, thuận tiện cho duyệt tuần tự và range scan.
5. Nút lá liên kết với nhau giúp đọc liên tục một khoảng khóa.

Đây là lý do B+ tree thường được dùng để giải thích chỉ mục cơ sở dữ liệu. Tuy nhiên, mỗi DBMS có thể dùng biến thể riêng; không nên kết luận chỉ từ tên gọi rằng mọi hệ thống đều triển khai đúng một sơ đồ B+ tree giáo khoa.

### 5.2. Khi nào tìm kiếm B-tree có thể kết thúc sớm?

Trong B-tree tổng quát, nếu khóa cần tìm và mục dữ liệu tương ứng nằm ở nút trong, có thể trả kết quả ngay tại nút đó. Trong B+ tree, khóa phân cách trong nút trong chỉ hướng đường đi; muốn lấy mục dữ liệu cần tới lá.

Dù vậy, chi phí thực tế còn phụ thuộc kích thước trang, cache, cấu trúc dữ liệu và cách DBMS lưu mục chỉ mục. Không nên chỉ đếm số tầng trên sơ đồ để kết luận một triển khai luôn nhanh hơn triển khai khác.

## 6. Tìm kiếm trong B+ tree từng bước

Dùng cây sau:

```text
                   [ 30 | 50 ]
                  /     |     \
        [ 10 | 20 ] [ 30 | 40 ] [ 50 | 60 ]
             lá          lá          lá

Chuỗi lá:
[10 | 20] -> [30 | 40] -> [50 | 60]
```

Các separator 30 và 50 xác định miền khóa của các nhánh. Để đơn giản, giả sử các khóa duy nhất.

### 6.1. Tìm khóa 40

1. Đọc nút gốc [30 | 50].
2. 40 nằm trong miền từ 30 đến dưới 50.
3. Đi tới nút lá ở giữa [30 | 40].
4. Tìm thấy khóa 40 và lấy thông tin bản ghi tương ứng.

### 6.2. Tìm khóa 50

1. Ở gốc, chọn nhánh bắt đầu từ separator 50 theo quy tắc biên của cây.
2. Đi tới lá phải [50 | 60].
3. Tìm thấy mục 50 tại lá.

Khóa 50 có mặt ở nút trong với vai trò separator và ở lá với vai trò mục dữ liệu. Không được nhầm hai lần xuất hiện này thành hai bản ghi.

### 6.3. Tìm khóa không tồn tại

Tìm khóa 45:

1. Ở gốc, chọn nhánh giữa.
2. Ở lá [30 | 40], kiểm tra các khóa.
3. Không có 45, kết luận không tìm thấy.

DBMS không cần đọc mọi lá để chứng minh 45 không tồn tại; đường đi qua separator đã giới hạn phạm vi tìm kiếm.

### 6.4. Tìm theo khoảng giá trị

Tìm các khóa từ 20 đến 55:

1. Tìm vị trí bắt đầu 20 bằng cách đi từ gốc tới lá trái.
2. Đọc 20 trong lá đầu.
3. Tiếp tục qua liên kết lá tới [30 | 40].
4. Tiếp tục tới [50 | 60], lấy 50.
5. Dừng khi gặp khóa 60 vượt quá giới hạn 55.

Kết quả: **20, 30, 40, 50**.

```mermaid
flowchart TD
    R["Root: 30 | 50"] --> L1["Leaf: 10 | 20"]
    R --> L2["Leaf: 30 | 40"]
    R --> L3["Leaf: 50 | 60"]
    L1 -. next .-> L2
    L2 -. next .-> L3
    S["Tìm khoảng 20..55"] --> L1
    L1 --> L2
    L2 --> L3
    L3 --> E["Dừng khi gặp 60 > 55"]
```

Mũi tên từ gốc là đường tìm kiếm; liên kết lá giúp tiếp tục đọc tuần tự sau khi đã tìm được vị trí bắt đầu.
 

## 7. Chèn khóa: vì sao phải tách nút?

Khi chèn một khóa mới, cây cần giữ thứ tự khóa trong nút, giới hạn sức chứa, quy tắc phân chia miền của separator, độ cân bằng của các tầng và liên kết giữa các lá nếu là B+ tree.

Nếu nút còn chỗ, chèn khóa vào vị trí đúng thứ tự. Nếu nút vượt sức chứa, nó cần **split (tách nút)** và đẩy/cập nhật separator lên nút cha.

### 7.1. B+ tree minh họa với tối đa 3 khóa mỗi lá

Bắt đầu bằng cây rỗng và lần lượt chèn các khóa 10, 20, 30.

```text
Sau khi chèn 10, 20, 30:

          [10 | 20 | 30]
             root/leaf
```

Gốc đồng thời là lá vì cây chỉ có một nút.

### 7.2. Chèn 40 làm lá bị tràn

Lá có tối đa 3 khóa. Khi chèn 40, tạm thời có bốn khóa:

```text
[10 | 20 | 30 | 40]  <- overflow
```

Tách thành hai lá:

```text
             [ 30 ]
            /      \
    [10 | 20] -> [30 | 40]
```

Khóa đầu tiên của lá phải được dùng làm separator ở cha trong biến thể B+ tree đang minh họa. Lá phải vẫn giữ khóa 30 làm mục dữ liệu.

### 7.3. Chèn 50

Khóa 50 thuộc lá phải:

```text
             [ 30 ]
            /      \
    [10 | 20] -> [30 | 40 | 50]
```

Lá phải có ba khóa, vừa sức chứa. Không cần tách.

### 7.4. Chèn 60 làm lá phải tràn

Tạm thời lá phải có [30 | 40 | 50 | 60]. Tách thành hai lá và thêm separator mới vào cha:

```text
                   [ 30 | 50 ]
                  /     |     \
        [10 | 20] -> [30 | 40] -> [50 | 60]
```

Cây vẫn cân bằng; tất cả lá nằm cùng độ sâu. Liên kết lá được cập nhật để range scan có thể đi qua thứ tự khóa.

### 7.5. Khi nút cha cũng đầy

Trong ví dụ trên, nút gốc mới có hai separator nên chưa đầy. Nhưng trong cây lớn, một split ở tầng lá có thể làm nút cha vượt sức chứa.

Khi đó:

1. Tách nút cha.
2. Đẩy separator thích hợp lên tầng trên.
3. Nếu nút trên nữa cũng đầy, tiếp tục split.
4. Nếu gốc bị split, tạo một gốc mới với hai nhánh con.

Việc split có thể lan từ lá lên gốc. Đây là cơ chế giữ chiều cao cây cân bằng.

```mermaid
flowchart TD
    A["Chèn khóa vào lá"] --> B{"Lá còn chỗ?"}
    B -->|Có| C["Chèn theo thứ tự"]
    B -->|Không| D["Tách lá và cập nhật liên kết"]
    D --> E["Thêm separator vào cha"]
    E --> F{"Cha còn chỗ?"}
    F -->|Có| G["Hoàn tất"]
    F -->|Không| H["Tách cha và đẩy separator lên"]
    H --> I{"Đã tới gốc?"}
    I -->|Chưa| E
    I -->|Rồi| J["Tạo gốc mới"]
```

Sơ đồ mô tả nguyên lý. Cách chọn separator và số khóa mỗi nửa phụ thuộc quy tắc split của biến thể cây và kích thước trang.

## 8. Xóa khóa: phân phối lại hoặc gộp nút

Xóa một khóa có thể làm nút còn ít khóa hơn mức tối thiểu. Cây cần khôi phục quy tắc cân bằng và sức chứa.

Hai thao tác thường gặp:

- **Redistribution/borrow (phân phối lại/mượn):** lấy một khóa từ nút anh em còn dư, cập nhật separator ở cha.
- **Merge (gộp):** nếu các nút không thể duy trì mức tối thiểu bằng phân phối lại, gộp chúng và điều chỉnh nút cha.

### 8.1. Minh họa phân phối lại

Giả sử hai lá liền kề có:

```text
Parent separator: [30]

Left leaf:  [10 | 20]
Right leaf: [30 | 40 | 50]
```

Nếu xóa 10 và nút trái bị thiếu khóa theo quy tắc tối thiểu, có thể phân phối lại một khóa từ lá phải:

```text
Parent separator: [40]

Left leaf:  [20 | 30]
Right leaf: [40 | 50]
```

Sơ đồ minh họa việc điều chỉnh separator; trong B+ tree, separator ở cha phải phản ánh ranh giới khóa phù hợp sau khi di chuyển. Không phải mọi biến thể đều chọn đúng cùng một hướng mượn hoặc giá trị separator.

### 8.2. Minh họa gộp

Nếu lá trái sau khi xóa chỉ còn [20] và lá phải đang ở mức tối thiểu với [30 | 40], đồng thời không thể phân phối lại, có thể gộp hai lá. Kết quả có ba khóa, vẫn trong giới hạn tối đa ba khóa của ví dụ:

```text
Before:
Parent: [30]
Left:   [20]
Right:  [30 | 40]

After:
Parent: (separator removed)
Leaf:   [20 | 30 | 40]
```

Sau khi gộp, cha mất một separator và một con trỏ con. Nếu cha trở nên thiếu khóa, thao tác có thể tiếp tục lan lên tầng trên. Nếu gốc chỉ còn một con, gốc có thể bị loại bỏ và cây giảm một tầng.

### 8.3. Vì sao xóa phức tạp hơn chỉ bỏ một giá trị?

Xóa khóa không chỉ thay đổi nội dung lá. Nó có thể ảnh hưởng separator ở nút cha, số con trỏ của nút cha, liên kết giữa các lá, quy tắc tối thiểu của nút ở nhiều tầng và chiều cao cây nếu gốc co lại.

Trong DBMS thật, thao tác xóa còn cần xử lý transaction, khóa đồng thời, phiên bản hàng, trang đang được session khác sử dụng và cơ chế phục hồi. Ví dụ giáo khoa chỉ giải thích nguyên lý cân bằng.
 

## 9. Vì sao B+ tree hiệu quả cho tìm kiếm khoảng?

Một chỉ mục chỉ hỗ trợ tìm một giá trị cụ thể chưa đủ cho nhiều truy vấn thực tế. Ứng dụng thường cần tìm một khoảng hoặc trả dữ liệu đã sắp xếp: giá từ 100.000 đến 200.000, ngày tạo trong một tháng, mã đơn lớn hơn một giá trị, hoặc lấy 50 bản ghi mới nhất.

Trong B+ tree:

1. Tìm lá đầu tiên chứa khóa bắt đầu.
2. Đọc các mục theo thứ tự trong lá.
3. Khi hết lá, đi theo liên kết tới lá kế tiếp.
4. Dừng khi vượt giới hạn khoảng hoặc hết kết quả.

### 9.1. Tìm kiếm điểm và tìm kiếm khoảng

| Loại truy vấn | Cách dùng cây |
| --- | --- |
| `WHERE price = 150000` | Đi từ gốc xuống lá chứa khóa |
| `WHERE price < 100000` | Tìm vùng bắt đầu, duyệt các khóa nhỏ hơn giới hạn |
| `WHERE price BETWEEN 100000 AND 200000` | Tìm điểm bắt đầu rồi quét các lá liên tiếp tới điểm kết thúc |
| `ORDER BY price` | Duyệt chỉ mục theo thứ tự tăng hoặc giảm phù hợp |
| `ORDER BY price LIMIT 20` | Có thể đọc phần đầu chỉ mục theo thứ tự và dừng khi đủ hàng, nếu kế hoạch phù hợp |

Một truy vấn range scan vẫn có thể đọc nhiều trang nếu phạm vi rộng. Chỉ mục không làm cho việc trả hàng triệu kết quả trở nên miễn phí.

### 9.2. Độ phức tạp khái quát

Với cây cân bằng có fanout trung bình `f` và `N` khóa, chiều cao thường tăng theo bậc logarit:

```text
h ≈ log_f(N)
```

Một tìm kiếm điểm thường cần đi qua số tầng tỷ lệ với chiều cao cây. Một truy vấn khoảng còn cần đọc thêm các mục/lá chứa kết quả.

Đây là mô hình phân tích thuật toán. Hiệu năng thực tế phụ thuộc cache, số trang vật lý, kích thước khóa, mức đầy trang, số hàng trả về, I/O ngẫu nhiên/tuần tự và kế hoạch truy vấn.

### 9.3. Chỉ mục không phải lúc nào cũng nhanh hơn quét bảng

Nếu bảng nhỏ hoặc truy vấn trả về phần lớn hàng, sequential scan có thể rẻ hơn đi chỉ mục rồi đọc từng hàng trong heap. DBMS dùng thống kê và bộ tối ưu để chọn kế hoạch.

Một chỉ mục tốt là chỉ mục phù hợp với **mẫu truy vấn thực tế**, không phải cứ tạo càng nhiều chỉ mục càng tốt.

## 10. Liên hệ với chỉ mục trong bảng quan hệ

Trong hệ quản trị cơ sở dữ liệu, chỉ mục thường là một cấu trúc riêng hỗ trợ truy cập bảng theo một hoặc nhiều cột.

Ví dụ bảng sản phẩm:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category_id BIGINT NOT NULL,
    price_vnd NUMERIC(14, 2) NOT NULL CHECK (price_vnd >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Tạo chỉ mục B-tree trong PostgreSQL:

```sql
CREATE INDEX idx_products_price
ON products USING btree (price_vnd);
```

Truy vấn theo khoảng giá:

```sql
SELECT product_id, product_name, price_vnd
FROM products
WHERE price_vnd BETWEEN 100000 AND 200000
ORDER BY price_vnd;
```

Chỉ mục được tổ chức theo giá có thể giúp DBMS tìm vùng bắt đầu và duyệt những giá trị trong khoảng. DBMS vẫn có quyền chọn sequential scan nếu cho rằng cách đó rẻ hơn.

### 10.1. Tìm chính xác theo khóa

```sql
SELECT product_id, sku, product_name
FROM products
WHERE sku = 'SKU-10025';
```

Ràng buộc `UNIQUE` trên `sku` thường được PostgreSQL hỗ trợ bằng một chỉ mục duy nhất. Chỉ mục giúp tìm khóa; constraint mới là quy tắc đảm bảo không có hai hàng cùng giá trị khóa duy nhất.

### 10.2. Tìm theo danh mục và sắp xếp giá

Một truy vấn thường gặp:

```sql
SELECT product_id, product_name, price_vnd
FROM products
WHERE category_id = 10
ORDER BY price_vnd;
```

Một chỉ mục ghép có thể phù hợp:

```sql
CREATE INDEX idx_products_category_price
ON products USING btree (category_id, price_vnd);
```

Cột đầu tiên `category_id` hỗ trợ xác định phạm vi của danh mục; trong phạm vi đó, các mục được sắp theo `price_vnd`. Đây là cách liên hệ trực tiếp giữa thứ tự khóa trong cây và cách thiết kế composite index.

### 10.3. Thứ tự cột trong chỉ mục ghép

Chỉ mục `(category_id, price_vnd)` và `(price_vnd, category_id)` không tương đương cho mọi truy vấn.

- `(category_id, price_vnd)` phù hợp với lọc theo danh mục rồi lọc/sắp theo giá.
- `(price_vnd, category_id)` có thể phù hợp hơn khi truy vấn bắt đầu bằng khoảng giá trên toàn bảng.
- DBMS có quy tắc sử dụng tiền tố trái và điều kiện truy vấn; cần xem kế hoạch thực tế.

Không nên chọn thứ tự cột chỉ vì cột nào có nhiều giá trị phân biệt hơn. Hãy bắt đầu từ điều kiện lọc, thứ tự sắp xếp và workload.

## 11. B-tree trong PostgreSQL: tên gọi và triển khai thực tế

PostgreSQL cung cấp access method tên **B-tree** và mặc định dùng nó cho nhiều chỉ mục thông thường. B-tree của PostgreSQL được thiết kế cho tìm kiếm bằng toán tử so sánh và truy vấn có thứ tự.

Cần lưu ý: **B-tree PostgreSQL không nên được đồng nhất máy móc với mọi sơ đồ B-tree hoặc B+ tree trong sách giáo khoa.** Triển khai nội bộ sử dụng biến thể B-link tree dựa trên thuật toán Lehman–Yao, với các đặc điểm hỗ trợ truy cập đồng thời như high key và right-link ở các trang.

### 11.1. Trang trong và trang lá

Ở mức khái quát:

- **Trang trong (internal page):** chứa pivot/separator tuple và thông tin định hướng xuống trang con.
- **Trang lá (leaf page):** chứa index tuple với khóa chỉ mục và TID (tuple identifier) tham chiếu tới hàng trong heap, cùng thông tin bổ sung nếu dùng tính năng phù hợp.
- Các trang có liên kết ngang hỗ trợ di chuyển theo thứ tự và xử lý một số tình huống đồng thời.

TID chỉ ra vị trí phiên bản hàng trong heap. Khi cần trả các cột không có trong chỉ mục, DBMS có thể phải đọc thêm heap. Một số truy vấn có thể dùng index-only scan khi các cột cần thiết có trong chỉ mục và điều kiện visibility cho phép.

### 11.2. High key và right-link

Trong cấu trúc B-link tree, trang có thể lưu **high key** để xác định giới hạn khóa của trang và **right-link** tới trang bên phải cùng tầng. Nếu một thao tác tìm kiếm gặp tình huống trang đã được tách trong lúc cây đang thay đổi, liên kết phải giúp nó tiếp tục tìm đúng vùng khóa.

Ý tưởng này hỗ trợ split và truy cập đồng thời mà không yêu cầu mọi thao tác phải khóa toàn bộ cây. Đây là chi tiết triển khai nâng cao; người mới chỉ cần nhớ rằng cây trong DBMS có thêm cơ chế để duy trì tìm kiếm đúng khi nhiều transaction cùng thay đổi chỉ mục.

### 11.3. Chỉ mục và heap là hai cấu trúc khác nhau

Với bảng heap thông thường trong PostgreSQL:

- Bảng lưu các tuple dữ liệu trong heap.
- Chỉ mục B-tree lưu khóa và TID tham chiếu tới tuple.
- Tìm qua chỉ mục có thể phải truy cập heap để lấy các cột còn thiếu.
- Index-only scan có thể tránh một số lần đọc heap khi điều kiện visibility map cho phép.

Vì vậy, không nên nói rằng B-tree index PostgreSQL luôn lưu toàn bộ hàng dữ liệu bên trong nút lá. Chỉ mục và cách tổ chức bảng có thể khác ở các storage engine khác.

### 11.4. Xem kế hoạch sử dụng chỉ mục

```sql
EXPLAIN
SELECT product_id, product_name, price_vnd
FROM products
WHERE price_vnd BETWEEN 100000 AND 200000
ORDER BY price_vnd;
```

Các node có thể gặp gồm:

- `Index Scan`: đọc chỉ mục rồi lấy tuple từ heap.
- `Index Only Scan`: cố gắng trả kết quả từ chỉ mục khi đủ điều kiện.
- `Bitmap Index Scan` và `Bitmap Heap Scan`: thu thập vị trí phù hợp rồi truy cập heap theo bitmap.
- `Seq Scan`: quét bảng tuần tự.

Không có một node cố định cho mọi dữ liệu. Hãy dùng `EXPLAIN (ANALYZE, BUFFERS)` trên môi trường phù hợp để quan sát thực tế; `ANALYZE` thực thi truy vấn, nên cần cẩn trọng với câu lệnh ghi.
 

## 12. Khóa trùng, khóa ghép và thứ tự sắp xếp

Chỉ mục thực tế thường không chỉ chứa các giá trị duy nhất. Nhiều hàng có thể có cùng giá trị `category_id`, `status` hoặc `price_vnd`.

### 12.1. Khóa trùng

Giả sử nhiều sản phẩm có giá 100.000 đồng. Chỉ mục vẫn phải phân biệt các mục tương ứng với các hàng khác nhau. DBMS dùng thông tin bổ sung như TID hoặc thành phần khóa để xác định từng index tuple.

Khi tìm `price_vnd = 100000`, truy vấn có thể cần trả về nhiều hàng, không chỉ một mục.

### 12.2. Khóa ghép

Với chỉ mục:

```sql
CREATE INDEX idx_orders_customer_date
ON orders (customer_id, created_at);
```

Khóa chỉ mục được sắp theo `customer_id` trước; khi cùng khách hàng, tiếp tục sắp theo `created_at`. Đây là thứ tự từ điển (lexicographic order).

Truy vấn:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY created_at;
```

có thể tận dụng phạm vi liên tục của các khóa bắt đầu bằng `customer_id = 42`, sau đó tìm theo thời gian.

### 12.3. ASC, DESC và NULL

Chỉ mục có thứ tự có thể hỗ trợ sắp xếp tăng hoặc giảm tùy định nghĩa index và cách DBMS duyệt. PostgreSQL có quy tắc mặc định về vị trí `NULL` trong `ORDER BY`, và có thể khai báo hướng cùng vị trí NULL trong chỉ mục khi cần.

```sql
CREATE INDEX idx_products_price_desc
ON products (price_vnd DESC NULLS LAST);
```

Không phải mọi truy vấn đều cần chỉ mục riêng cho hướng ngược lại; nhiều DBMS có thể duyệt chỉ mục theo chiều ngược. Cần kiểm tra khả năng hỗ trợ và kế hoạch của DBMS đang dùng.

## 13. Chi phí và giới hạn của chỉ mục cây

Chỉ mục giúp đọc nhanh hơn trong nhiều truy vấn, nhưng cũng có chi phí.

### 13.1. Chi phí ghi

Khi thêm, sửa hoặc xóa hàng, DBMS có thể phải cập nhật mọi chỉ mục liên quan:

- Chèn khóa vào trang lá.
- Split trang nếu không còn chỗ.
- Cập nhật separator hoặc cấu trúc liên quan.
- Ghi WAL/log và thông tin phục hồi.
- Duy trì chỉ mục duy nhất nếu có constraint.

Một bảng có quá nhiều chỉ mục có thể làm `INSERT`, `UPDATE`, `DELETE` chậm hơn và tốn dung lượng lưu trữ.

### 13.2. Split trang và phân mảnh

Khi một trang lá đầy, chèn khóa có thể làm split trang. Split tạo thêm trang và cập nhật liên kết/cấu trúc cha. Chèn theo thứ tự tăng dần, chèn ngẫu nhiên, kích thước khóa và mức đầy trang có thể tạo ra mẫu phân bố trang khác nhau.

Không nên kết luận mọi split đều là lỗi hoặc chỉ mục phải luôn đầy 100%. DBMS có cơ chế quản lý trang và tái sử dụng không gian; việc bảo trì chỉ mục cần dựa trên chỉ số vận hành.

### 13.3. Chỉ mục có thể không được dùng

Một số tình huống DBMS có thể chọn quét tuần tự:

- Bảng quá nhỏ.
- Truy vấn trả về phần lớn hàng.
- Điều kiện không phù hợp với thứ tự cột của chỉ mục.
- Biểu thức hoặc kiểu so sánh không tương thích với operator class.
- Thống kê không phản ánh tốt phân bố dữ liệu.
- Đọc heap ngẫu nhiên qua chỉ mục đắt hơn quét tuần tự.

Chỉ mục là một lựa chọn truy cập, không phải mệnh lệnh buộc optimizer phải sử dụng.

### 13.4. B-tree không tối ưu cho mọi loại tìm kiếm

B-tree phù hợp với so sánh bằng và phạm vi trên các kiểu dữ liệu có thứ tự. Nhưng tìm kiếm toàn văn, tương đồng chuỗi, dữ liệu không gian hoặc một số phép kiểm tra containment có thể cần access method khác.

Trong PostgreSQL, các loại chỉ mục khác gồm:

- **Hash:** cho phép truy vấn bằng trong các trường hợp hỗ trợ.
- **GIN:** hữu ích cho thành phần như array, JSONB và full-text search.
- **GiST:** khung chỉ mục tổng quát cho nhiều kiểu dữ liệu và phép toán.
- **BRIN:** lưu tóm tắt theo vùng trang, phù hợp một số bảng rất lớn có tương quan vật lý với khóa.

Việc chọn access method phụ thuộc kiểu truy vấn và kiểu dữ liệu, không phải mọi chỉ mục đều là B+ tree.

## 14. Một số quy tắc thực hành khi đọc sơ đồ cây

Khi gặp một sơ đồ B-tree hoặc B+ tree, hãy kiểm tra:

1. Khóa trong mỗi nút đã được sắp xếp chưa?
2. Các separator có chia miền khóa đúng không?
3. Mọi đường đi từ gốc tới lá có cùng độ sâu theo quy tắc cây không?
4. Nút có vượt sức chứa hoặc thiếu số khóa tối thiểu không?
5. Nếu là B+ tree, mục dữ liệu có tập trung ở lá không?
6. Các lá có liên kết theo thứ tự nếu sơ đồ mô tả range scan không?
7. Khóa xuất hiện ở nút trong là mục dữ liệu hay chỉ là separator?
8. Khi split, separator được thêm vào cha có phù hợp với hai miền con mới không?
9. Khi delete, separator và liên kết lá có được cập nhật không?
10. Quy ước order/fanout đang dùng là gì?

Không nên chỉ nhìn hình dạng cây rồi gọi mọi cây nhiều nhánh là B+ tree. Phải xác định vị trí lưu mục dữ liệu và quy tắc nối lá.
 

## 15. Bài tập thực hành kèm đáp án

Các bài tập dùng những quy ước minh họa trong bài. Chúng kiểm tra tư duy cấu trúc; không yêu cầu triển khai thuật toán cân bằng hoàn chỉnh.

### Bài 1 — Nhận diện nút

Trong sơ đồ:

```text
             [30 | 60]
            /    |    \
       [10|20] [40|50] [70|80]
```

Hãy xác định nút gốc, nút trong, nút lá và số nhánh của gốc.

**Đáp án:** [30 | 60] là gốc và cũng là nút trong. Ba nút phía dưới là lá. Gốc có 3 con trỏ con và 2 khóa phân cách.

### Bài 2 — Chọn nhánh tìm kiếm

Với sơ đồ B+ tree ở Bài 1, muốn tìm khóa 50 thì đi nhánh nào?

**Đáp án:** đi nhánh giữa theo miền từ separator 30 tới trước 60, rồi tìm 50 trong lá [40 | 50].

### Bài 3 — Phân biệt khóa separator và mục dữ liệu

Trong B+ tree, khóa 30 xuất hiện ở nút trong và lá. Có phải có hai bản ghi giá trị 30 không?

**Đáp án:** Không. Ở nút trong, 30 là separator dùng điều hướng. Ở lá, 30 là mục khóa dữ liệu gắn với bản ghi hoặc con trỏ bản ghi.

### Bài 4 — Tìm kiếm khoảng

Dùng các lá [10 | 20] -> [30 | 40] -> [50 | 60]. Tìm khóa trong khoảng từ 20 đến 50.

**Đáp án:** bắt đầu tại lá đầu có 20, duyệt tuần tự qua các lá tiếp theo, lấy 20, 30, 40, 50 rồi dừng khi vượt giới hạn.

### Bài 5 — Vì sao fanout lớn có ích?

Một cây có fanout trung bình 100. Vì sao nó thường thấp hơn cây nhị phân có cùng số khóa?

**Đáp án:** mỗi tầng có thể dẫn tới nhiều nhánh hơn; số tầng tăng theo logarit cơ số fanout. Với cùng số khóa, fanout lớn thường giảm chiều cao và số trang chỉ mục cần đi qua.

### Bài 6 — Chèn khóa không gây split

Một lá B+ tree có tối đa 4 khóa và đang chứa [10 | 20]. Chèn 15.

**Đáp án:** lá còn chỗ, chèn theo thứ tự thành [10 | 15 | 20]; chưa cần split.

### Bài 7 — Chèn khóa gây split

Một lá có tối đa 3 khóa, đang chứa [10 | 20 | 30]. Chèn 40. Theo quy ước minh họa của bài, hãy tách lá.

**Đáp án:** sau khi chèn tạm có [10 | 20 | 30 | 40]. Tách thành [10 | 20] và [30 | 40]; thêm separator 30 vào cha và nối hai lá theo thứ tự.

### Bài 8 — Split lan lên gốc

Một lá split nhưng nút cha đã đầy. Điều gì có thể xảy ra?

**Đáp án:** nút cha cũng phải split, separator được đẩy lên tầng trên. Quá trình có thể tiếp tục tới gốc; nếu gốc split, tạo gốc mới và cây tăng thêm một tầng.

### Bài 9 — Xóa khóa và underflow

Một nút lá bị xóa tới mức thấp hơn số khóa tối thiểu. Hai hướng xử lý thường gặp là gì?

**Đáp án:** phân phối lại/mượn khóa từ nút anh em còn dư và cập nhật separator; hoặc gộp với nút anh em rồi điều chỉnh nút cha.

### Bài 10 — Vì sao B+ tree thuận tiện cho range scan?

**Đáp án:** sau khi tìm được lá đầu tiên của phạm vi, có thể duyệt các mục trong lá và tiếp tục qua liên kết lá kế tiếp mà không phải quay về gốc cho từng khóa.

### Bài 11 — B-tree và B+ tree

Nêu một khác biệt quan trọng về vị trí lưu mục dữ liệu.

**Đáp án:** B-tree tổng quát có thể lưu mục dữ liệu ở nút trong và lá; B+ tree giáo khoa tập trung mục dữ liệu/con trỏ bản ghi ở lá, còn nút trong chủ yếu chứa separator và con trỏ.

### Bài 12 — Chọn thứ tự cột chỉ mục ghép

Ứng dụng thường lọc `category_id = 10`, rồi sắp theo `price_vnd`. Chỉ mục nào phù hợp để xem xét?

**Đáp án:** (category_id, price_vnd) là lựa chọn tự nhiên để thử vì khóa được sắp theo danh mục trước rồi giá trong mỗi danh mục. Cần xác nhận bằng kế hoạch truy vấn và workload.

### Bài 13 — Chỉ mục có luôn được sử dụng?

Bảng chỉ có 8 hàng, truy vấn trả về tất cả 8 hàng. DBMS có thể chọn sequential scan dù đã có B-tree index không?

**Đáp án:** Có. Với bảng nhỏ hoặc truy vấn trả về hầu hết hàng, quét tuần tự có thể rẻ hơn. Chỉ mục không bắt buộc phải được dùng.

### Bài 14 — TID trong PostgreSQL

Một B-tree index PostgreSQL có khóa price_vnd. Lá chứa khóa và TID. TID dùng để làm gì?

**Đáp án:** TID tham chiếu tới vị trí tuple trong heap để DBMS có thể lấy hàng dữ liệu. Nếu chỉ mục không chứa đủ cột cần trả, có thể cần đọc heap.

### Bài 15 — Phân biệt cấu trúc giáo khoa và DBMS

PostgreSQL gọi access method là B-tree. Có thể khẳng định nội bộ nó đúng hệt một sơ đồ B-tree trong sách không?

**Đáp án:** Không. PostgreSQL dùng biến thể B-link tree dựa trên Lehman–Yao với high key/right-link và cơ chế phục vụ truy cập đồng thời. Tên access method không có nghĩa mọi chi tiết giống một định nghĩa giáo khoa duy nhất.

## 16. Checklist khi thiết kế và sử dụng chỉ mục cây

Trước khi tạo hoặc đánh giá B-tree index, hãy kiểm tra:

- [ ] Câu truy vấn cần tìm bằng, tìm khoảng hay trả dữ liệu theo thứ tự?
- [ ] Cột khóa có thứ tự so sánh phù hợp với kiểu dữ liệu và operator class không?
- [ ] Nếu là chỉ mục ghép, thứ tự cột có khớp điều kiện lọc/sắp xếp không?
- [ ] Có nhiều khóa trùng và cần trả nhiều bản ghi không?
- [ ] Chỉ mục cần hỗ trợ ASC/DESC hoặc vị trí NULL cụ thể không?
- [ ] DBMS đang dùng triển khai B-tree/B+ tree/B-link tree theo cách nào?
- [ ] Cần đọc heap sau khi tìm TID hay có thể dùng index-only scan?
- [ ] Tỷ lệ hàng được trả về có khiến sequential scan rẻ hơn không?
- [ ] Chi phí INSERT/UPDATE/DELETE và dung lượng chỉ mục đã được tính đến chưa?
- [ ] Có chỉ mục trùng lặp hoặc không được truy vấn sử dụng không?
- [ ] Đã xem EXPLAIN/EXPLAIN ANALYZE trên dữ liệu gần với workload thật chưa?
- [ ] Chỉ mục có thực sự bảo vệ constraint UNIQUE hay chỉ phục vụ truy vấn?
- [ ] Có đang dùng B-tree cho một kiểu tìm kiếm cần GIN, GiST, BRIN hoặc access method khác không?

## 17. Tổng kết

**B-tree** và **B+ tree** là những cấu trúc tìm kiếm cân bằng nhiều nhánh, tổ chức khóa theo thứ tự để giảm số trang cần đọc khi tìm kiếm.

Năm điểm cần nhớ:

1. **Nút chứa nhiều khóa và nhiều nhánh.** Fanout lớn giúp cây có chiều cao nhỏ, phù hợp lưu trữ theo page/block.
2. **B-tree tổng quát có thể đặt mục dữ liệu ở nút trong hoặc lá.** Tìm kiếm có thể kết thúc ở nút trong nếu mục cần tìm nằm tại đó.
3. **B+ tree tập trung mục dữ liệu ở lá.** Nút trong giữ separator để điều hướng; lá nối theo thứ tự nên range scan thuận tiện.
4. **Chèn và xóa có thể làm cây thay đổi cấu trúc.** Split, redistribution, merge và cập nhật separator giữ quy tắc sức chứa và cân bằng.
5. **Chỉ mục là cấu trúc truy cập có chi phí.** Nó có thể tăng tốc đọc nhưng làm ghi tốn thêm công sức; optimizer quyết định có dùng chỉ mục hay không.

Khi đọc một chỉ mục, hãy hình dung đường đi từ gốc tới lá, các separator chia miền khóa và cách các lá được duyệt theo thứ tự. Khi áp dụng vào database, hãy kết hợp hiểu biết cấu trúc với kiểu truy vấn, thứ tự cột, chi phí ghi và kế hoạch thực thi. Nhờ đó, người học có nền tảng để thiết kế và đánh giá chỉ mục, đồng thời tiến tới các chủ đề nâng cao như chỉ mục ghép, index-only scan, phân mảnh trang và tối ưu truy vấn.
